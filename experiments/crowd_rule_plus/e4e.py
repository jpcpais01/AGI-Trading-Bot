"""E4e: like-for-like at the fill. The model on the average spot of 21:00-24:00 against the price we pay (the VWAP of
the same three hours). Closest to a live run that compares the model with the book at the moment it trades."""
import sys
from math import erfc, sqrt
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
HERE = Path(__file__).resolve().parent
h = H.Hist(max_rank=300)
cr = pd.read_parquet(HERE / "crypto_cands.parquet")
t = cr[cr.kind.isin(["touch_up", "touch_down"]) & cr.fill_yes.notna() & (cr.fill_day == cr.day)].copy()   # filled that evening
sf = np.vectorize(lambda x: 0.5 * erfc(x / sqrt(2)))
out = pd.Series(np.nan, index=t.index)
for sym, g in t.groupby("asset"):
    k = pd.read_parquet(HERE / "klines" / f"{sym}.parquet").sort_values("ts")
    ts = (k.ts.to_numpy() // 1000).astype(np.int64); close = k.close.to_numpy(); hi = k.high.to_numpy(); lo = k.low.to_numpy()
    lr = np.diff(np.log(close), prepend=np.log(close[0]))
    t0 = g.day.to_numpy().astype(np.int64) * 86400 + 21 * 3600
    i = np.searchsorted(ts, t0, side="left") - 1                 # hour closing at 21:00
    ok = i + 3 < len(close)
    S = np.array([close[j + 1:j + 4].mean() if j + 3 < len(close) else np.nan for j in i])
    vol = np.array([lr[j - 719:j + 1].std() for j in i]) * np.sqrt(24 * 365.25)
    tau = (g.end_ts.to_numpy() - (t0 + 3 * 3600)) / (365.25 * 86400)
    b = np.abs(np.log(g.k1.to_numpy() / S))
    p = 2 * sf(b / (vol * np.sqrt(np.clip(tau, 1e-9, None))))
    # touched during 21:00-24:00? then it is no longer a bet on the future
    touched = np.array([(hi[j + 1:j + 4].max() >= kk) if kd == "touch_up" else (lo[j + 1:j + 4].min() <= kk) for j, kk, kd in zip(i, g.k1, g.kind)])
    p = np.where(touched | (tau <= 0) | ~ok, np.nan, p)
    out[g.index] = np.clip(p, 0.001, 0.999)
t["pm_late"] = out
t = t[t.pm_late.notna()]
t["e"] = t.pm_late - t.fill_yes
side = pd.Series(np.where(t.e > 0, "YES", "NO"), index=t.index)
W = 44
for X in (0.05, 0.10, 0.15, 0.20):
    m = t.e.abs() >= X
    x = H.bets(h, t[m], side[m])
    print(H.line(f"like-for-like at the fill, gap >= {X:.2f}", x, width=W))
    print(H.line("   dips", x[x.kind == "touch_down"], width=W))
    print(H.line("   reaches", x[x.kind == "touch_up"], width=W))
