"""The official crowd rule (PR 59's bets, rebuilt by ../crowd_rule_plus/official_bets.py) by half-year of the decision:
bets and the mean return per $1 after costs. Usage: python -I halves.py"""
from pathlib import Path
import numpy as np, pandas as pd

if __name__ == "__main__":
    o = pd.read_parquet(Path(__file__).resolve().parent.parent / "crowd_rule_plus" / "official_bets.parquet")
    dt = pd.to_datetime(o.day * 86400, unit="s")
    o["half"] = dt.dt.year.astype(str) + np.where(dt.dt.month <= 6, " H1", " H2")
    for h, g in o.groupby("half"):
        print(f"  {h}: {len(g):4d} bets  {g.pnl.mean()*100:+6.2f}c per $1  lost {int((g.payout <= 0.001).sum())}")
