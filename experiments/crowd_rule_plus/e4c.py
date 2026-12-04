"""E4c: robustness of the crypto touch edge. Model-free baselines, the volatility window, and a decision that
compares like with like (the model on the day's average spot vs the crowd's average price before 21:00)."""
import sys
from math import erfc, sqrt
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
from e4_crypto import month_start

HERE = Path(__file__).resolve().parent
h = H.Hist(max_rank=300)
c0 = pd.read_parquet(HERE / "crypto_cands.parquet")          # touch rows already filtered: priced, not yet touched
c0 = c0[c0.kind.isin(["touch_up", "touch_down"])].copy()
kl = {s: pd.read_parquet(HERE / "klines" / f"{s}.parquet").sort_values("ts") for s in c0.asset.unique()}
sf = np.vectorize(lambda x: 0.5 * erfc(x / sqrt(2)))


def price(c, vol_hours=720, spot="close21"):
    out = pd.Series(np.nan, index=c.index)
    for sym, g in c.groupby("asset"):
        k = kl[sym]
        ts = (k.ts.to_numpy() // 1000).astype(np.int64)
        close = k.close.to_numpy()
        lr = np.diff(np.log(close), prepend=np.log(close[0]))
        t = (g.day.to_numpy().astype(np.int64) * 86400 + 21 * 3600)
        i = np.searchsorted(ts, t, side="left") - 1
        S = close[i] if spot == "close21" else np.array([close[j - 20:j + 1].mean() for j in i])   # 00:00-21:00 average
        vol = np.array([lr[j - vol_hours + 1:j + 1].std() for j in i]) * np.sqrt(24 * 365.25)
        tau = (g.end_ts.to_numpy() - t) / (365.25 * 86400)
        b = np.abs(np.log(g.k1.to_numpy() / S))
        out[g.index] = np.clip(2 * sf(b / (vol * np.sqrt(tau))), 0.001, 0.999)
    return out


W = 40
print("MODEL-FREE: the side alone (first priced day per market, touch markets not yet touched)")
for k, s in (("touch_down", "YES"), ("touch_down", "NO"), ("touch_up", "YES"), ("touch_up", "NO")):
    m = c0.kind == k
    print(H.line(f"{k} buy {s}", H.bets(h, c0[m], pd.Series(s, index=c0[m].index)), width=W))
for k, s in (("touch_down", "YES"), ("touch_up", "NO")):
    for lo, hi in ((0.05, 0.2), (0.2, 0.5), (0.5, 0.8)):
        pside = c0.p_yes if s == "YES" else 1 - c0.p_yes
        m = (c0.kind == k) & (pside >= lo) & (pside < hi)
        print(H.line(f"{k} buy {s} at {100*lo:.0f}-{100*hi:.0f}c", H.bets(h, c0[m], pd.Series(s, index=c0[m].index)), width=W))

print("\nTHE MODEL, edge >= 10c, by volatility window and spot definition")
for vh in (168, 720, 2160):
    for sp in ("close21", "avg_day"):
        c = c0.copy()
        c["pm"] = price(c, vh, sp)
        c["e"] = c.pm - c.p_yes
        m = c.e.abs() >= 0.10
        side = pd.Series(np.where(c.e > 0, "YES", "NO"), index=c.index)
        b = H.bets(h, c[m], side[m])
        print(H.line(f"vol {vh // 24}d, spot {sp}", b, width=W))
        for k in ("touch_up", "touch_down"):
            print(H.line(f"   {k}", b[b.kind == k], width=W))
