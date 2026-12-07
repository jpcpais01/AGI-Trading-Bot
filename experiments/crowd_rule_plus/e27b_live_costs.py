"""E27b: the recommended rule at tonight's live spreads (E27): the ask 0.10c over the midpoint at 97-99.9c (the
backtest assumed 0.05c); 0.45-0.50c at 80-97c, as assumed; sleeve sales 0.2c under the mark (tonight's bids sit
0.10c under), as assumed."""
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
sl = H.bets(h, c[S], c.fav[S], )
sl = sl[~sl.market_id.isin(set(RM.market_id))].reset_index(drop=True)
def live(b):
    b = b.copy(); far = (b.p > 0.96) | (b.p < 0.04)
    b.loc[far, "pe"] = b.loc[far, "pe"] + 0.0005
    b["pnl"] = np.where(b.resolved, b.payout.fillna(0) / b.pe - 1.0, b.pnl)
    return b
for lab, main, sle in (("crowd rule, tonight's spreads", live(R), None), ("recommended, tonight's spreads", live(RM), live(sl))):
    out = []
    for sk, d0 in (("whole", None), ("Aug 2025", H.SPLIT)):
        m_ = main if d0 is None else main[main.day >= d0]
        s_ = None if sle is None else (sle if d0 is None else sle[sle.day >= d0])
        mm = H.money(Sv.account(h, m_, s_, sale_cost=0.002, d0=d0))
        out.append(f"{sk} ${mm['end']} ({100 * mm['dd']:.0f}%)")
    print(f"{lab:<44} " + " | ".join(out), flush=True)
