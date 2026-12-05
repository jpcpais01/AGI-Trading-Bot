"""E19: fix the crypto model for short windows: volatility by hour of day.
The 30-day hourly volatility counts the US session's big hours; a 21:00 UTC decision on a daily market only faces the
quiet evening and night. Here the variance still to come is the sum, over the hours left, of each hour-of-day's mean
squared return over the previous 30 days. Bets: the model's side where it differs from the crowd by X, first such day
per market. Periods: daily markets only exist from 2026, so the check is H1 2026 (made) vs H2 2026 (after)."""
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
H2 = H.day_of("2026-07-01")


def seasonal(c: pd.DataFrame, days: int = 30) -> pd.Series:
    out = pd.Series(np.nan, index=c.index)
    for sym, g in c.groupby("asset"):
        k0 = CM.klines(sym)
        t_raw = (k0.ts.to_numpy() // 1000).astype(np.int64)
        grid = np.arange(t_raw[0] - t_raw[0] % 86400, t_raw[-1] - t_raw[-1] % 86400, 3600)   # whole days, gaps filled
        k = pd.DataFrame({"close": pd.Series(k0.close.to_numpy(), index=t_raw).reindex(grid).ffill().bfill().to_numpy()})
        ts = grid
        lr = np.diff(np.log(k.close.to_numpy()), prepend=np.log(k.close.to_numpy()[0]))
        R = (lr * lr).reshape(-1, 24)                                      # [day, hour of day]
        cs = np.vstack([np.zeros((1, 24)), np.cumsum(R, axis=0)])
        D = (g.day.to_numpy() - ts[0] // 86400).astype(np.int64)            # row of the decision day
        ok = (D >= days) & (D < len(R))
        D = np.where(ok, D, days)
        m = (cs[D] - cs[D - days]) / days                                  # mean squared return by hour, last 30 full days
        hrs = (g.end_ts.to_numpy() - (g.day.to_numpy() * 86400 + 75600)) / 3600.0
        full, rem = np.floor(hrs / 24), hrs - 24 * np.floor(hrs / 24)
        order = (21 + np.arange(24)) % 24                                  # hours from 21:00 UTC on
        mo = m[:, order]
        cum = np.hstack([np.zeros((len(g), 1)), np.cumsum(mo, axis=1)])
        ri = np.floor(rem).astype(int)
        part = cum[np.arange(len(g)), ri] + (rem - ri) * mo[np.arange(len(g)), np.minimum(ri, 23)]
        var = full * m.sum(axis=1) + part
        close = k.close.to_numpy()
        S = close[(g.day.to_numpy() * 86400 + 72000 - ts[0]) // 3600]      # the hour 20:00-21:00's close
        p = 2 * _sf(np.abs(np.log(g.k1.to_numpy() / S)) / np.sqrt(np.clip(var, 1e-12, None)))
        out[g.index] = np.where(ok & (hrs > 0), np.clip(p, 0.001, 0.999), np.nan)
    return out


def show(label, b, width=46):
    if len(b) == 0:
        print(f"  {label:<{width}} no bets"); return
    lo, hi = H.ci(b)
    res = b[b.resolved]
    print(f"  {label:<{width}} {len(b):>5} bets {b.pnl.mean() * 100:+6.1f}c (95% {lo * 100:+.1f} to {hi * 100:+.1f})  lost {int(res.lost.sum())}/{len(res)}  avg price {b.p.mean() * 100:.0f}c", flush=True)


def main():
    mk = W.markets(Path(sys.argv[1]))
    h = W.hist(mk)
    c = pd.read_parquet(HERE / "wide_cands.parquet")
    c["p_seas"] = seasonal(c)
    c = c[c.p_seas.notna()].copy()
    c["e_seas"] = c.p_seas - c.p_yes
    f = c.sort_values("day").groupby("market_id").head(1)
    f = f[f.payout_yes.isin([0.0, 1.0])]
    print("BRIER (first priced day per market): crowd / 30-day model / hour-of-day model")
    for k, x in f.groupby("kind"):
        for lab, y in (("before Jul 2026", x[x.day < H2]), ("from Jul 2026", x[x.day >= H2])):
            if len(y) >= 20:
                print(f"  {k:<8} {lab:<16} {len(y):>5}  {((y.p_yes - y.payout_yes) ** 2).mean():.4f} / {((y.p_model - y.payout_yes) ** 2).mean():.4f} / {((y.p_seas - y.payout_yes) ** 2).mean():.4f}")
    side = pd.Series(np.where(c.e_seas > 0, "YES", "NO"), index=c.index)
    print("\nBET THE HOUR-OF-DAY MODEL'S SIDE WHERE IT DIFFERS BY X")
    for X in (0.05, 0.10, 0.15):
        m = c.e_seas.abs() >= X
        b = H.bets(h, c[m], side[m])
        show(f"|edge| >= {X:.2f} all", b)
        for k, g in b.groupby("kind"):
            show(f"  {k}", g)
            if k in ("daily", "weekly"):
                show(f"    {k} before Jul 2026", g[g.day < H2]); show(f"    {k} from Jul 2026", g[g.day >= H2])
                for s, gg in g.groupby("side"):
                    show(f"    {k} bought {s}", gg)
        show("  2026", b[b.day >= H.day_of("2026-01-01")])
    c.to_parquet(HERE / "wide_cands_seas.parquet")


if __name__ == "__main__":
    main()
