"""E20: the crypto volatility model against the crowd at the same moment, on every crypto touch market of 2026.
The daily-VWAP engine can't price a short market fairly (the evening VWAP mixes trades from after a touch), so here
both sides use the same hour: the crowd's hourly Yes price from Polymarket's price history (fetch_hist.py) and
Binance's close of the same hour. Buy at that price + half the spread (0.5c; 0.05c outside 4-96c) + the taker fee.
Decision at 21:00 UTC each day (as the engine), or at any hour (first qualifying hour per market).
Usage: python -I e20_intraday.py <touch_events.jsonl> <hist.jsonl>"""
import json
import sys
from math import erfc, sqrt
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402
import crypto_model as CM  # noqa: E402
import wide as W  # noqa: E402

HERE = Path(__file__).resolve().parent
_sf = np.vectorize(lambda x: 0.5 * erfc(x / sqrt(2)))


def grid(sym):
    k0 = CM.klines(sym)
    t_raw = (k0.ts.to_numpy() // 1000).astype(np.int64)
    g = np.arange(t_raw[0] - t_raw[0] % 86400, t_raw[-1] + 3600, 3600)
    close = pd.Series(k0.close.to_numpy(), index=t_raw).reindex(g).ffill().bfill().to_numpy()
    hi = pd.Series(k0.high.to_numpy(), index=t_raw).reindex(g).fillna(-np.inf).to_numpy()
    lo = pd.Series(k0.low.to_numpy(), index=t_raw).reindex(g).fillna(np.inf).to_numpy()
    lr = np.diff(np.log(close), prepend=np.log(close[0]))
    return g, close, hi, lo, lr


def rows(mk: pd.DataFrame, hist: dict, every_hour: bool) -> pd.DataFrame:
    out = []
    for sym, gm in mk.groupby("asset"):
        ts, close, hi, lo, lr = grid(sym)
        r2 = lr * lr
        c1, c2 = np.concatenate([[0], np.cumsum(lr)]), np.concatenate([[0], np.cumsum(r2)])
        n = 720
        for r in gm.itertuples():
            h = hist.get(r.market_id)
            if not h:
                continue
            ht = np.array([x[0] for x in h], dtype=np.int64); hp = np.array([x[1] for x in h], dtype=float)
            start = int(np.ceil(r.w0 / 3600) * 3600)
            if every_hour:
                times = np.arange(start, int(r.end_ts), 3600)
            else:
                d0 = int(np.ceil((r.w0 - 75600) / 86400))
                times = np.arange(d0, int((r.end_ts - 75600 - 1) // 86400) + 1) * 86400 + 75600
            times = times[(times >= r.w0) & (times < r.end_ts) & (times <= ts[-1])]
            if np.isfinite(r.close_ts):
                times = times[times < r.close_ts]
            if len(times) == 0:
                continue
            j0 = np.searchsorted(ts, r.w0 - 900, side="left")
            up = r.dir == "touch_up"
            for t in times:
                i = np.searchsorted(ts, t, side="left") - 1          # the hour that closed at t
                if i < n or i < j0 or ts[i] + 3600 != t:
                    continue
                if up and hi[j0:i + 1].max() >= r.k1 or (not up) and lo[j0:i + 1].min() <= r.k1:
                    break                                           # touched: the market is decided
                k = np.searchsorted(ht, t + 300, side="right") - 1    # the crowd's last price by t (+5 min of stamp lag)
                if k < 0 or ht[k] < t - 3600:
                    continue
                S = close[i]
                mu = (c1[i + 1] - c1[i + 1 - n]) / n
                vol = sqrt(max((c2[i + 1] - c2[i + 1 - n]) / n - mu * mu, 0) * n / (n - 1)) * sqrt(24 * 365.25)
                tau = (r.end_ts - t) / (365.25 * 86400)
                p = 2 * 0.5 * erfc(abs(np.log(r.k1 / S)) / (vol * sqrt(tau)) / sqrt(2))
                kn = np.searchsorted(ht, t + 1800, side="right")     # the next hour's price (fill an hour later)
                if kn < len(ht) and ht[kn] <= t + 5400:
                    pn = hp[kn]
                elif np.isfinite(r.close_ts) and r.close_ts <= t + 5400:
                    pn = r.payout_yes                               # resolved within the hour: bought at the outcome
                else:
                    pn = np.nan
                out.append((r.market_id, r.event_id, r.kind, r.asset, r.dir, int(t), hp[k], min(max(p, 0.001), 0.999),
                            r.payout_yes, r.fee_rate, (r.end_ts - t) / 86400, pn, (t - r.w0) / 3600))
    return pd.DataFrame(out, columns=["market_id", "event_id", "kind", "asset", "dir", "t", "p_yes", "p_model", "payout_yes",
                                      "fee_rate", "days_left", "p_next", "hours_open"])


def settle(q: pd.DataFrame, late: bool = False) -> pd.DataFrame:
    q = q[q.payout_yes.isin([0.0, 1.0])].copy()
    px = q.p_next if late else q.p_yes
    q = q[px.notna()].copy(); px = px[q.index]
    q["p"] = np.where(q.side == "YES", px, 1 - px).clip(0.0005, 0.9995)
    if not late:
        q = q[(q.p > 0.001) & (q.p < 0.999)]
    q["hs"] = np.where((q.p >= 0.04) & (q.p <= 0.96), 0.005, 0.0005)
    q["pe"] = q.p + q.hs + q.fee_rate * q.p * (1 - q.p)
    q["payout"] = np.where(q.side == "YES", q.payout_yes, 1 - q.payout_yes)
    q["pnl"] = q.payout / q.pe - 1
    q["lost"] = q.payout < 0.5
    return q


def show(label, b, width=46):
    if len(b) == 0:
        print(f"  {label:<{width}} no bets"); return
    lo, hi = H.ci(b)
    print(f"  {label:<{width}} {len(b):>5} bets {b.pnl.mean() * 100:+6.1f}c (95% {lo * 100:+.1f} to {hi * 100:+.1f})  lost {int(b.lost.sum())}  avg price {b.p.mean() * 100:.0f}c", flush=True)


def main():
    mk = W.markets(Path(sys.argv[1]))
    hist = {}
    for line in open(sys.argv[2]):
        d = json.loads(line)
        if d["h"]:
            hist[d["market_id"]] = d["h"]
    mk = mk[mk.market_id.isin(hist)]
    print(f"{len(mk):,} markets with hourly prices", flush=True)
    for every_hour in (False, True):
        c = rows(mk, hist, every_hour)
        c["edge"] = c.p_model - c.p_yes
        c["month"] = pd.to_datetime(c.t, unit="s").dt.strftime("%Y-%m")
        c.to_parquet(HERE / f"intraday_{'hour' if every_hour else '21'}.parquet")
        name = "ANY HOUR, 6+ HOURS AFTER THE WINDOW OPENS" if every_hour else "21:00 UTC"
        if every_hour:
            c = c[c.hours_open >= 6]
        print(f"\n===== DECISION AT {name}: {len(c):,} market-hours on {c.market_id.nunique():,} markets", flush=True)
        f = c.sort_values("t").groupby("market_id").head(1)
        f = f[f.payout_yes.isin([0.0, 1.0])]
        print("  Brier (first decision per market): crowd / model")
        for k, x in f.groupby("kind"):
            print(f"    {k:<8} {len(x):>5}  {((x.p_yes - x.payout_yes) ** 2).mean():.4f} / {((x.p_model - x.payout_yes) ** 2).mean():.4f}")
        for late in (False, True):
            print(f"  -- filled at {'the next hour' + chr(39) + 's price' if late else 'the decision price'}")
            for X in (0.05, 0.10, 0.20):
                q = c[c.edge.abs() >= X].sort_values("t").groupby("market_id").head(1).copy()
                q["side"] = np.where(q.edge > 0, "YES", "NO")
                b = settle(q, late)
                show(f"|model - crowd| >= {X:.2f}", b)
                if X == 0.10:
                    for k, g in b.groupby("kind"):
                        show(f"  {k}", g)
                    for k, g in b.groupby("side"):
                        show(f"  bought {k}", g)
                    show("  Jan-Jun 2026", b[b.month < "2026-07"]); show("  Jul-Nov 2026", b[b.month >= "2026-07"])
        print("  favourites (first decision per market with the favourite in the band, filled at the decision price):")
        pf = np.maximum(c.p_yes, 1 - c.p_yes)
        for lo_, hi_ in ((0.90, 0.97), (0.97, 0.99), (0.99, 0.999)):
            q = c[(pf >= lo_) & (pf < hi_)].sort_values("t").groupby("market_id").head(1).copy()
            q["side"] = np.where(q.p_yes >= 0.5, "YES", "NO")
            b = settle(q)
            for k, g in b.groupby("kind"):
                show(f"  {lo_:.2f}-{hi_:.2f} {k}", g)


if __name__ == "__main__":
    main()
