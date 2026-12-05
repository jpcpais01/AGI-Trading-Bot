"""E21c: the recommended rule with every cost doubled: spread and fee on entry (pe = p + 2 x (pe - p)) and the
sleeve's sale (0.4c under the market instead of 0.2c)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
import sleeve as Sv
HERE = Path(__file__).resolve().parent
h = H.Hist(max_rank=300)
V = pd.read_pickle(HERE / "e15_variants.pkl")
full = V["rule + crypto + multi"]
R = V["rule"].copy()
RM = full[full.eng != "crypto model"].reset_index(drop=True).copy()
c = pd.read_parquet(HERE / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
S = ~c.mtype.isin(["Match winner", "Spread & total"]) & (c.te >= 8) & (c.te <= 30) & (c.pf >= .97) & (c.pf < .999)
sl = H.bets(h, c[S], c.fav[S])
sl = sl[~sl.market_id.isin(set(RM.market_id))].reset_index(drop=True)
def dbl(b):
    b = b.copy(); b["pe"] = b.p + 2 * (b.pe - b.p)
    return b
for lab, main, sle, cost in (("crowd rule, costs x2", dbl(R), None, 0.004), ("recommended, costs x2 (sales 0.4c under)", dbl(RM), dbl(sl), 0.004)):
    out = []
    for sk, d0 in (("whole", None), ("Aug 2025", H.SPLIT)):
        m_ = main if d0 is None else main[main.day >= d0]
        s_ = None if sle is None else (sle if d0 is None else sle[sle.day >= d0])
        mm = H.money(Sv.account(h, m_, s_, sale_cost=cost, d0=d0))
        out.append(f"{sk} ${mm['end']} ({100 * mm['dd']:.0f}%)")
    print(f"{lab:<44} " + " | ".join(out), flush=True)
