"""E5: quick probes — momentum in the middle prices, mention markets, sports favourites, brand-new markets."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
h = H.Hist(max_rank=300)
c = pd.read_parquet(Path(__file__).resolve().parent / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
c["dog"] = np.where(c.fav == "YES", "NO", "YES")
c["mom"] = np.where(c.fav == "YES", c.p_yes - c.p7, c.p7 - c.p_yes)
ns = c.mtype.isin(["Deadline", "Other yes/no", "Multi-outcome"])
W = 24
print("MOMENTUM, non-sports, favourite at 50-80c (the crowd rule never buys these)")
for lo, hi in ((0.5, 0.65), (0.65, 0.8)):
    for mlab, mm in (("rose 10c+ in a week", c.mom >= 0.10), ("rose 5-10c", (c.mom >= 0.05) & (c.mom < 0.10)), ("flat", c.mom.abs() < 0.05), ("fell 5c+", c.mom <= -0.05)):
        m = ns & (c.pf >= lo) & (c.pf < hi) & (c.te >= 8) & (c.te <= 60) & mm
        print(H.line(f"fav {100*lo:.0f}-{100*hi:.0f}c {mlab}", H.bets(h, c[m], c.fav[m]), width=W))
    m = ns & (c.pf >= lo) & (c.pf < hi) & (c.te >= 8) & (c.te <= 60) & (c.mom >= 0.10)
    print(H.line(f"  underdog after fav rose 10c+", H.bets(h, c[m], c.dog[m]), width=W))
print("\nMENTION MARKETS (any days left)")
for lo, hi in ((0.5, 0.7), (0.7, 0.85), (0.85, 0.95), (0.95, 0.999)):
    for s in ("YES", "NO"):
        m = (c.area == "Mentions") & (c.pf >= lo) & (c.pf < hi) & (c.fav == s)
        print(H.line(f"fav={s} {100*lo:.0f}-{100*hi:.0f}c", H.bets(h, c[m], c.fav[m]), width=W))
print("\nSPORTS MATCH WINNERS, favourite, 0-2 days left")
for lo, hi in ((0.5, 0.65), (0.65, 0.8), (0.8, 0.9), (0.9, 0.999)):
    m = (c.mtype == "Match winner") & (c.pf >= lo) & (c.pf < hi) & (c.te <= 2)
    print(H.line(f"fav {100*lo:.0f}-{100*hi:.0f}c", H.bets(h, c[m], c.fav[m]), width=W))
print("\nBRAND-NEW MARKETS (created <= 3 days before), non-sports, favourite")
for lo, hi in ((0.6, 0.8), (0.8, 0.9), (0.9, 0.999)):
    m = ns & (c.age <= 3) & (c.pf >= lo) & (c.pf < hi) & (c.te >= 3)
    print(H.line(f"fav {100*lo:.0f}-{100*hi:.0f}c", H.bets(h, c[m], c.fav[m]), width=W))
