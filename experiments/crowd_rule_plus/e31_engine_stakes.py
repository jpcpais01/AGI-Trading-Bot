"""E31: stakes per engine, written down first: the "which one?" favourites lost 1 bet in 125, so try them at 1.5x and
2x stakes (15%/7.5%, 20%/10%) with the crowd rule unchanged, and the crowd rule at 0.75x with "which one?" unchanged.
Sleeve and recycling as recommended. Adopt only if both halves (before / from Aug 2025) gain without a deeper drop."""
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
wo = RM.eng != "crowd rule"
for lab, kr, kw in (("as recommended", 1.0, 1.0), ("which-one x1.5", 1.0, 1.5), ("which-one x2", 1.0, 2.0), ("crowd rule x0.75", 0.75, 1.0)):
    m = RM.assign(st=np.where(wo, RM.st * kw, RM.st * kr))
    dev = account(h, m[m.day < H.SPLIT], sl[sl.day < H.SPLIT], recycle_at=0.99)
    md = H.money(dev[dev.day < H.SPLIT])
    mt = H.money(account(h, m[m.day >= H.SPLIT], sl[sl.day >= H.SPLIT], d0=H.SPLIT, recycle_at=0.99))
    mw = H.money(account(h, m, sl, recycle_at=0.99))
    print(f"{lab:<18} before Aug 2025 ${md['end']} ({100*md['dd']:.0f}%) | from Aug 2025 ${mt['end']} ({100*mt['dd']:.0f}%) | whole ${mw['end']} ({100*mw['dd']:.0f}%)", flush=True)
