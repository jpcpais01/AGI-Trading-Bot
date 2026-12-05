"""E21: do the two threads' finds stack? The crowd rule, + "which one?" favourites (this thread), + the cash sleeve
(PR 64's idea, rebuilt here on this engine), + both. Same $100 account, same costs."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402
import layers as Ly  # noqa: E402
import sleeve as Sv  # noqa: E402

h = H.Hist(max_rank=300)
V = pd.read_pickle(Path(__file__).resolve().parent / "e15_variants.pkl")
full = V["rule + crypto + multi"]
R = V["rule"]
RM = full[full.eng != "crypto model"].reset_index(drop=True)
c = pd.read_parquet(Path(__file__).resolve().parent / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
S = ~c.mtype.isin(["Match winner", "Spread & total"]) & (c.te >= 8) & (c.te <= 30) & (c.pf >= .97) & (c.pf < .999)
sl = H.bets(h, c[S], c.fav[S])
print(f"sleeve candidates: {len(sl)} bets, {100 * sl.pnl.mean():+.2f}c per $1, lost {int(sl.lost.sum())}")
for lab, main in (("crowd rule", R), ("rule + which-one", RM), ("rule + crypto + which-one", full)):
    sle = sl[~sl.market_id.isin(set(main.market_id))]
    for name, s_ in ((lab, None), (lab + " + cash sleeve", sle)):
        out = []
        for sk, d0 in Ly.STARTS.items():
            m_ = main if d0 is None else main[main.day >= d0]
            s2 = None if s_ is None else (s_ if d0 is None else s_[s_.day >= d0])
            a = Sv.account(h, m_, s2, d0=d0)
            mm = H.money(a)
            out.append(f"{sk} ${mm['end']} ({100 * mm['dd']:.0f}%)")
        print(f"{name:<44} " + " | ".join(out), flush=True)
for cost in (0.01, 0.02):
    sle = sl[~sl.market_id.isin(set(RM.market_id))]
    a = Sv.account(h, RM, sle, sale_cost=cost); mm = H.money(a)
    print(f"rule + which-one + cash sleeve, sales {100 * cost:.0f}c under the mark: ${mm['end']} ({100 * mm['dd']:.0f}%)")
