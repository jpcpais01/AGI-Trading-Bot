"""E15: the candidate final rules, built from parts that each earned their cash in E14.
  rule       the official crowd rule, untouched (567 bets)
  crypto     the volatility model on crypto reach/dip markets (|model - crowd| >= 10c), 2% a bet
  multi      'which one?' markets: the crowd's 90-97c favourite, 8-30 days out, top 100, 10% Yes / 5% No
Variants: one bet per market vs each engine its own; the rule skipping crypto markets the model disagrees with."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
import layers as Ly
h = H.Hist(max_rank=300)
R = Ly.official(h); c = Ly.candidates(); Bb, touch = Ly.crypto(h); X = Ly.favourites(h, c, touch)
M = X[X.part == "Multi-outcome 90-97c"]
# the rule's bets on crypto reach/dip markets the model disagreed with at the decision
mv = touch.set_index(["market_id", "day"]).p_model
pm = pd.Series(list(zip(R.market_id, R.day)), index=R.index).map(mv)
side_model = np.where(R.side == "YES", pm, 1 - pm)
R["model_disagrees"] = pm.notna() & (side_model < R.p_dec)
print(f"rule bets the model could price: {int(pm.notna().sum())}; it disagreed on {int(R.model_disagrees.sum())}: "
      f"those made {100*R[R.model_disagrees].pnl.mean():+.1f}c vs {100*R[pm.notna() & ~R.model_disagrees].pnl.mean():+.1f}c where it agreed")
Rf = R[~R.model_disagrees]
V = {}
V["rule"] = R
V["rule + crypto"] = Ly.union(R, Bb, shared=True)
V["rule + crypto + multi"] = Ly.union(R, Bb, M, shared=True)
V["rule + crypto + multi (one bet per market)"] = Ly.union(R, Bb, M)
V["rule (model filter) + crypto + multi"] = Ly.union(Rf, Bb, M, shared=True)
for st in (0.01, 0.03):
    b2 = Bb.assign(st=st)
    V[f"rule + crypto at {100*st:.0f}% + multi"] = Ly.union(R, b2, M, shared=True)
for k, b in V.items():
    Ly.report(h, k, b, width=46)
pd.to_pickle(V, Path(__file__).resolve().parent / "e15_variants.pkl")
