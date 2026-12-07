"""E28: recycle near-certain winners. When a crowd-rule or "which one?" bet lacks cash after the sleeve is sold, also
sell the main bets already priced 99c+ (highest first, at 0.2c under the mark): the last 1c of a winner is worth
less than a fresh rule bet (+3.7c over ~20 days). Written down before running: 99c is the line; 98.5c and 99.5c are
the sensitivity check. Also counts how often a main bet is short of cash (if rarely, this cannot matter)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
import sleeve as Sv
HERE = Path(__file__).resolve().parent


from recycle import account  # noqa: E402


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
for lab, main, sle in (("crowd rule", R, None), ("rule + which-one", RM, None), ("recommended (+ sleeve)", RM, sl)):
    for ra in (None, 0.99, 0.985, 0.995):
        out = []
        for sk, d0 in (("whole", None), ("Jan 2024", H.day_of("2024-01-01")), ("Aug 2025", H.SPLIT)):
            m_ = main if d0 is None else main[main.day >= d0]
            s_ = None if sle is None else (sle if d0 is None else sle[sle.day >= d0])
            a = account(h, m_, s_, d0=d0, recycle_at=ra)
            mm = H.money(a)
            out.append(f"{sk} ${mm['end']} ({100 * mm['dd']:.0f}%)")
            if sk == "whole":
                at = a.attrs
        tag = "no recycling" if ra is None else f"recycle at {ra*100:.1f}c"
        print(f"{lab:<24} {tag:<18} " + " | ".join(out) + f"  [main bets {at['main_bets']}, short of cash {at['short']}, still short {at['short_after']}, winners sold {at['recycled']}]", flush=True)
