"""E29: is the recommended rule over- or under-betting? The crowd rule's and "which one?" stakes (10% Yes / 5% No)
times 0.5, 0.75, 1.25 and 1.5, the sleeve at 10% and recycling at 99c as recommended. Written down first: keep the
stakes unless one multiplier wins both before Aug 2025 (entries Jan 2023 - Jul 2025, ending 31 Jul 2025) and after it
(entries from Aug 2025) without a deeper worst drop."""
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
for k in (0.5, 0.75, 1.0, 1.25, 1.5):
    m = RM.assign(st=RM.st * k)
    dev = account(h, m[m.day < H.SPLIT], sl[sl.day < H.SPLIT], recycle_at=0.99)
    dev = dev[dev.day < H.SPLIT]
    md = H.money(dev)
    mt = H.money(account(h, m[m.day >= H.SPLIT], sl[sl.day >= H.SPLIT], d0=H.SPLIT, recycle_at=0.99))
    mw = H.money(account(h, m, sl, recycle_at=0.99))
    print(f"stakes x{k:<4} before Aug 2025 ${md['end']} ({100*md['dd']:.0f}%) | from Aug 2025 ${mt['end']} ({100*mt['dd']:.0f}%) | whole ${mw['end']} ({100*mw['dd']:.0f}%)", flush=True)
