"""E8b: the mirror of E8's loser. When a near deadline sits above the constant-hazard price implied by the later one,
follow the crowd's front-loading: buy 'by then' on the near market."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
HERE = Path(__file__).resolve().parent
P = pd.read_parquet(HERE / "ladder_prices.parquet")
h = H.Hist(max_rank=300)
c = pd.read_parquet(HERE / "cands300.parquet").merge(P[["market_id", "day", "inv", "q", "fair_from_later"]], on=["market_id", "day"])
c = c[c.te >= 1]
e = c.fair_from_later - c.q
for X in (0.03, 0.05, 0.10, 0.20):
    x = c[e <= -X]
    side = pd.Series(np.where(~x.inv, "YES", "NO"), index=x.index)
    print(H.line(f"near above hazard-fair by >= {X:.2f}: buy 'by then'", H.bets(h, x, side), width=50))
    pb = np.where(side == "YES", x.p_yes, 1 - x.p_yes)
    for lo, hi in ((0, .3), (.3, .7), (.7, 1)):
        m = (pb >= lo) & (pb < hi)
        print(H.line(f"    'by then' priced {100*lo:.0f}-{100*hi:.0f}c", H.bets(h, x[m], side[m]), width=50))
