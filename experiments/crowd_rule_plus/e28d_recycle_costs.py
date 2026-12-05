"""E28d: recycling at 99c with every cost doubled (spread, fees, and sales 0.4c under the mark), as E21c did for the
stacked rule, and with sales 2c under the mark."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
from recycle import account
HERE = Path(__file__).resolve().parent
h = H.Hist(max_rank=300)
V = pd.read_pickle(HERE / "e15_variants.pkl")
full = V["rule + crypto + multi"]
RM = full[full.eng != "crypto model"].reset_index(drop=True).copy()
c = pd.read_parquet(HERE / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
S = ~c.mtype.isin(["Match winner", "Spread & total"]) & (c.te >= 8) & (c.te <= 30) & (c.pf >= .97) & (c.pf < .999)
sl = H.bets(h, c[S], c.fav[S], )
sl = sl[~sl.market_id.isin(set(RM.market_id))].reset_index(drop=True)
def dbl(b):
    b = b.copy(); b["pe"] = b.p + 2 * (b.pe - b.p)
    return b
for ra in (None, 0.99):
    tag = "no recycling" if ra is None else "recycle at 99c"
    out = []
    for sk, d0 in (("whole", None), ("Aug 2025", H.SPLIT)):
        m_ = dbl(RM) if d0 is None else dbl(RM)[RM.day >= d0]
        s_ = dbl(sl) if d0 is None else dbl(sl)[sl.day >= d0]
        mm = H.money(account(h, m_, s_, sale_cost=0.004, d0=d0, recycle_at=ra))
        out.append(f"{sk} ${mm['end']} ({100 * mm['dd']:.0f}%)")
    two = H.money(account(h, RM, sl, sale_cost=0.02, recycle_at=ra))
    print(f"{tag:<16} costs doubled: " + " | ".join(out) + f"   sales 2c under: ${two['end']} ({100 * two['dd']:.0f}%)", flush=True)
