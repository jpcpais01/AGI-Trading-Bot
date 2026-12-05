"""E6: a wider map, now split by the favourite's side and including markets past their scheduled end (awaiting the
result). Cells picked on the dev period only (n >= 30, mean >= +1.5c, event-clustered 95% low > 0); the union is then
scored on the test period it never saw."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
h = H.Hist(max_rank=300)
c = pd.read_parquet(Path(__file__).resolve().parent / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
c["tier"] = np.where(c.rk <= 100, "top100", "101-300")
bands = ((0.65, 0.80), (0.80, 0.90), (0.90, 0.97), (0.97, 0.995))
wins = ((-30, 0), (1, 7), (8, 30), (31, 90))
cells, picked = [], []
for t in ("Deadline", "Other yes/no", "Multi-outcome", "Match winner", "Spread & total"):
    for tier in ("top100", "101-300"):
        for s in ("YES", "NO"):
            for lo, hi in bands:
                for w0, w1 in wins:
                    m = (c.mtype == t) & (c.tier == tier) & (c.fav == s) & (c.pf >= lo) & (c.pf < hi) & (c.te >= w0) & (c.te <= w1)
                    if m.sum() < 30:
                        continue
                    b = H.bets(h, c[m], c.fav[m])
                    dev, test = b[b.day < H.SPLIT], b[b.day >= H.SPLIT]
                    if len(dev) < 30:
                        continue
                    lo95, _ = H.ci(dev)
                    row = dict(cell=f"{t}|{tier}|{s}|{100*lo:.0f}-{100*hi:.0f}c|{w0}..{w1}d", n_dev=len(dev), dev=dev.pnl.mean(), lo95=lo95,
                               n_test=len(test), test=test.pnl.mean() if len(test) else np.nan)
                    cells.append(row)
                    if len(dev) >= 30 and dev.pnl.mean() >= 0.015 and lo95 > 0:
                        picked.append((row["cell"], m))
df = pd.DataFrame(cells).sort_values("dev", ascending=False)
pd.set_option("display.width", 200)
print(df.to_string(index=False, float_format=lambda v: f"{v:+.3f}"))
print(f"\nPICKED ON DEV: {len(picked)} cells")
for k, _ in picked:
    print("  ", k)
mask = np.zeros(len(c), bool)
for _, m in picked:
    mask |= m.to_numpy()
b = H.bets(h, c[mask], c.fav[mask])
b["st"] = np.where(b.side == "YES", 0.10, 0.05)
print(H.line("union of the picked cells", b, h, frac="st", width=30))
pd.to_pickle([k for k, _ in picked], Path(__file__).resolve().parent / "e6_picked.pkl")
