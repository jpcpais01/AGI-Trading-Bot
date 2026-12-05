"""E33: is there a volume-rank pattern in the main bets (a filter on the crowd rule)? Per-bet results by the market's
7-day volume rank at the decision, before and after Aug 2025."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
HERE = Path(__file__).resolve().parent
V = pd.read_pickle(HERE / "e15_variants.pkl")
full = V["rule + crypto + multi"]
RM = full[full.eng != "crypto model"].reset_index(drop=True).copy()
c = pd.read_parquet(HERE / "cands300.parquet")[["market_id", "day", "rk", "vol7"]]
x = RM.merge(c, on=["market_id", "day"], how="left")
print("missing rank:", int(x.rk.isna().sum()), "of", len(x))
x["per"] = np.where(x.day < H.SPLIT, "before Aug 2025", "after")
x["rb"] = pd.cut(x.rk, [0, 25, 50, 75, 100, 300], labels=["1-25", "26-50", "51-75", "76-100", "101+"])
for eng, g0 in x.groupby("eng"):
    print(eng)
    for (rb, per), g in g0.groupby(["rb", "per"], observed=True):
        lo, hi = H.ci(g)
        print(f"  rank {rb:<7} {per:<16} {len(g):4d} bets {g.pnl.mean()*100:+5.1f}c (95% {lo*100:+.1f} to {hi*100:+.1f}) lost {int(g.lost.sum())}")
