"""E2: inside the top 100, every market type x side x price band x days-left window (dev = before Aug 2025)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
h = H.Hist(max_rank=300)
c = pd.read_parquet(Path(__file__).resolve().parent / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
for top in (100, 300):
    print(f"\nTOP {top}")
    for t in ("Deadline", "Other yes/no", "Multi-outcome", "Match winner", "Spread & total"):
        for band in ((0.80, 0.90), (0.90, 0.97), (0.97, 0.999)):
            for win in ((0, 7), (8, 30), (31, 90)):
                m = (c.rk <= top) & (c.mtype == t) & (c.pf >= band[0]) & (c.pf < band[1]) & (c.te >= win[0]) & (c.te <= win[1])
                if m.sum() < 30: continue
                b = H.bets(h, c[m], c.fav[m])
                if len(b) < 30: continue
                dev, test = b[b.day < H.SPLIT], b[b.day >= H.SPLIT]
                print(f"  {t:14s} {100*band[0]:.0f}-{100*band[1]:.0f}c {win[0]:2d}-{win[1]:2d}d  n {len(b):5d} lost {int(b.lost.sum()):4d} ({100*b.lost.mean():4.1f}%)"
                      f"  all {100*b.pnl.mean():+5.1f}c  dev {100*dev.pnl.mean() if len(dev) else np.nan:+5.1f}c ({len(dev)})  test {100*test.pnl.mean() if len(test) else np.nan:+5.1f}c ({len(test)})  held {b.hold.mean():4.0f}d", flush=True)
