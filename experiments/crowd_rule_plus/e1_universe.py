"""E1: the crowd rule on a wider universe and on other market types (same engine for the baseline)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402

h = H.Hist(max_rank=300)
c = h.candidates()
c.to_parquet(Path(__file__).resolve().parent / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO")
c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
rule = (c.pf >= 0.80) & (c.pf < 0.99) & (c.te >= 8) & (c.te <= 30)
print("\nTHE RULE (favourite 80-99c, 8-30 days to the scheduled end, first day per market)")
for lab, m in (("top 100, Deadline", rule & (c.rk <= 100) & (c.mtype == "Deadline")),
               ("top 300, Deadline", rule & (c.mtype == "Deadline")),
               ("rank 101-200, Deadline", rule & (c.rk > 100) & (c.rk <= 200) & (c.mtype == "Deadline")),
               ("rank 201-300, Deadline", rule & (c.rk > 200) & (c.mtype == "Deadline"))):
    b = H.bets(h, c[m], c.fav[m])
    b["stake"] = np.where(b.side == "YES", 0.10, 0.05)
    print(H.line(lab, b, h))
    print(H.line(lab + " (10% Yes / 5% No)", b, h, frac="stake"))
print("\nBY MARKET TYPE, top 300 (the rule)")
for t in ("Deadline", "Other yes/no", "Multi-outcome", "Match winner", "Spread & total"):
    m = rule & (c.mtype == t)
    print(H.line(t, H.bets(h, c[m], c.fav[m])))
print("\nBY AREA, top 300, Deadline + Other yes/no")
for a, g in c[rule & c.mtype.isin(["Deadline", "Other yes/no"])].groupby("area"):
    print(H.line(a, H.bets(h, g, g.fav)))
print("\nSIDE, top 300 Deadline")
for s in ("YES", "NO"):
    m = rule & (c.mtype == "Deadline") & (c.fav == s)
    print(H.line(f"favourite = {s}", H.bets(h, c[m], c.fav[m])))
