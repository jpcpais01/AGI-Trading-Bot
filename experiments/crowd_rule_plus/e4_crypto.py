"""E4: price the crypto price markets with a volatility model and bet where the crowd disagrees with it.

Model (decided at 21:00 UTC on prices known then): spot = Binance close of the hour to 21:00 UTC; volatility = the
annualised standard deviation of the previous 30 days of hourly log returns; driftless lognormal. Touch markets
("reach / hit / dip to ... by / in"): 2 x P(Z > distance / (vol x sqrt(time left))), skipped once already touched
since the window opened. Close markets ("above / below / between ... on <date>"): the lognormal probability at the
market's end time.
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from math import erfc, sqrt


class norm:
    @staticmethod
    def sf(x): return 0.5 * erfc(x / sqrt(2))

    @staticmethod
    def cdf(x): return 0.5 * erfc(-x / sqrt(2))

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS = [(r"\b(bitcoin|btc)\b", "BTCUSDT"), (r"\b(ethereum|eth|ether)\b", "ETHUSDT"), (r"\b(solana|sol)\b", "SOLUSDT"),
          (r"\b(xrp|ripple)\b", "XRPUSDT"), (r"\b(dogecoin|doge)\b", "DOGEUSDT")]
MONTHS = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                          "september", "october", "november", "december"])}


def amounts(q: str) -> list[float]:
    out = []
    for a, unit in re.findall(r"\$\s?([\d][\d,]*(?:\.\d+)?)\s?([kKmMbB])?\b", q):
        v = float(a.replace(",", ""))
        out.append(v * {"k": 1e3, "m": 1e6, "b": 1e9}.get(unit.lower(), 1) if unit else v)
    if not out:
        for a, unit in re.findall(r"\b([\d][\d,]*(?:\.\d+)?)\s?([kK])\b", q):
            out.append(float(a.replace(",", "")) * 1e3)
    return out


def parse(q: str):
    s = q.lower()
    asset = next((sym for pat, sym in ASSETS if re.search(pat, s)), None)
    if asset is None or "up or down" in s or "market cap" in s or "fdv" in s or "etf" in s or "flipp" in s:
        return None
    k = amounts(q)
    if not k:
        return None
    if "between" in s and len(k) >= 2:
        return asset, "range", min(k[:2]), max(k[:2])
    down = bool(re.search(r"\b(dip|dips|fall|falls|drop|drops|crash|below|less than|lower than|under)\b", s))
    if re.search(r"\b(reach|hit|hits|dip to|fall to|drop to|touch)\b", s) or (re.search(r"\b(by|before|in)\b", s) and "dips below" in s):
        return asset, "touch_down" if down else "touch_up", k[0], None
    if re.search(r"\b(above|greater than|higher than|over)\b", s):
        return asset, "above", k[0], None
    if re.search(r"\b(below|less than|lower than|under)\b", s):
        return asset, "below", k[0], None
    return None


def month_start(q: str, created_ts: float) -> float:
    m = re.search(r"\bin (" + "|".join(MONTHS) + r")\b", q.lower())
    if not m:
        return created_ts
    c = pd.Timestamp(created_ts, unit="s", tz="UTC")
    y = c.year if MONTHS[m.group(1)] >= c.month else c.year + 1
    return max(created_ts, pd.Timestamp(year=y, month=MONTHS[m.group(1)], day=1, tz="UTC").timestamp())


def main():
    h = H.Hist(max_rank=300)
    c = pd.read_parquet(HERE / "cands300.parquet")
    c = c[c.area == "Crypto"].copy()
    lab = h.lab
    c["end_ts"] = c.market_id.map(lab.end_date.astype("int64") // 10**6)
    c["created_ts"] = c.market_id.map(lab.created_at.astype("int64") // 10**6)
    parsed = {m: parse(q) for m, q in c.drop_duplicates("market_id")[["market_id", "question"]].itertuples(index=False)}
    c["parsed"] = c.market_id.map(parsed)
    c = c[c.parsed.notna()].copy()
    c["asset"], c["kind"] = c.parsed.str[0], c.parsed.str[1]
    c["k1"], c["k2"] = c.parsed.str[2].astype(float), c.parsed.str[3].astype(float)
    print(f"parsed {c.market_id.nunique():,} crypto price markets: " + str(c.drop_duplicates('market_id').kind.value_counts().to_dict()), flush=True)
    kl = {s: pd.read_parquet(HERE / "klines" / f"{s}.parquet") for s in c.asset.unique()}
    rows = []
    for sym, g in c.groupby("asset"):
        k = kl[sym].sort_values("ts")
        ts = (k.ts.to_numpy() // 1000).astype(np.int64)            # hour open, seconds
        close, hi, lo = k.close.to_numpy(), k.high.to_numpy(), k.low.to_numpy()
        lr = np.diff(np.log(close), prepend=np.log(close[0]))
        for r in g.itertuples():
            t = int(r.day) * 86400 + 21 * 3600                       # decision time
            i = np.searchsorted(ts, t, side="left") - 1              # the hour that closed at t
            if i < 720 or ts[i] + 3600 != t:
                rows.append(np.nan); continue
            S = close[i]
            vol = lr[i - 719:i + 1].std() * np.sqrt(24 * 365.25)
            tau = (r.end_ts - t) / (365.25 * 86400)
            if not (tau > 0 and vol > 0):
                rows.append(np.nan); continue
            sd = vol * np.sqrt(tau)
            if r.kind in ("touch_up", "touch_down"):
                w0 = month_start(r.question, r.created_ts)
                j0 = np.searchsorted(ts, w0, side="left")
                seen_hi = hi[j0:i + 1].max() if i >= j0 else S
                seen_lo = lo[j0:i + 1].min() if i >= j0 else S
                if (r.kind == "touch_up" and seen_hi >= r.k1) or (r.kind == "touch_down" and seen_lo <= r.k1):
                    rows.append(np.nan); continue                    # already touched: resolving, not a bet
                b = abs(np.log(r.k1 / S))
                p = 2 * norm.sf(b / sd)
            else:
                d = lambda K: (np.log(S / K) - 0.5 * sd * sd) / sd
                if r.kind == "above":
                    p = norm.cdf(d(r.k1))
                elif r.kind == "below":
                    p = 1 - norm.cdf(d(r.k1))
                else:
                    p = norm.cdf(d(r.k1)) - norm.cdf(d(r.k2))
            rows.append(float(np.clip(p, 0.001, 0.999)))
        c.loc[g.index, "p_model"] = rows[-len(g):]
    c = c[c.p_model.notna() & (c.te >= 1)].copy()
    c["edge"] = c.p_model - c.p_yes
    c.drop(columns=["parsed"]).to_parquet(HERE / "crypto_cands.parquet")
    print(f"priced {len(c):,} market-days on {c.market_id.nunique():,} markets", flush=True)

    # 1. who forecasts better: the crowd or the model (one row per market: its first priced day)
    f = c.sort_values("day").groupby("market_id").head(1)
    f = f[f.payout_yes.isin([0.0, 1.0])]
    for lab_, x in (("dev", f[f.day < H.SPLIT]), ("test", f[f.day >= H.SPLIT])):
        print(f"  {lab_}: {len(x)} markets, Brier crowd {((x.p_yes - x.payout_yes) ** 2).mean():.4f}, model {((x.p_model - x.payout_yes) ** 2).mean():.4f}, "
              f"average {(((x.p_yes + x.p_model) / 2 - x.payout_yes) ** 2).mean():.4f}")
    # 2. bet the side the model favours when it disagrees by at least X (first such day per market)
    print("\nBET WHERE THE MODEL DISAGREES (first day per market with |model - crowd| >= X, side the model favours)")
    for X in (0.03, 0.05, 0.10, 0.15, 0.20):
        for kinds, lab_ in ((("touch_up", "touch_down"), "touch"), (("above", "below", "range"), "close"), (None, "all")):
            m = (c.edge.abs() >= X) & (c.kind.isin(kinds) if kinds else True)
            side = pd.Series(np.where(c.edge > 0, "YES", "NO"), index=c.index)
            b = H.bets(h, c[m], side[m])
            print(H.line(f"|edge| >= {X:.2f} {lab_}", b, width=26), flush=True)
    # 3. by the side's price: does the model add to the favourite rule?
    print("\nTHE FAVOURITE AT 80-99c, 8-30 days, split by whether the model agrees")
    c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
    c["fav_model"] = np.where(c.fav == "YES", c.p_model, 1 - c.p_model)
    base = (c.pf >= 0.80) & (c.pf < 0.99) & (c.te >= 8) & (c.te <= 30)
    for lab_, m in (("all", base), ("model >= crowd", base & (c.fav_model >= c.pf)), ("model < crowd", base & (c.fav_model < c.pf)),
                    ("model < crowd - 5c", base & (c.fav_model < c.pf - 0.05))):
        print(H.line(lab_, H.bets(h, c[m], c.fav[m]), width=26))


if __name__ == "__main__":
    main()
