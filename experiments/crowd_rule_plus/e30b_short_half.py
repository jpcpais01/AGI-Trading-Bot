"""E30b (after seeing E30, so a lead at best): the short-dated engine at half stakes (5% Yes / 2.5% No), to see if
its gain survives without the deeper drop; and its bets by year."""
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
m = c.mtype.isin(["Deadline", "Other yes/no"]) & (c.rk <= 100) & (c.te >= 1) & (c.te <= 7) & (c.pf >= 0.80) & (c.pf < 0.97)
SB = H.bets(h, c[m], c.fav[m])
SB = SB[~SB.market_id.isin(set(RM.market_id))].reset_index(drop=True)
yrs = pd.to_datetime(SB.day * 86400, unit="s").dt.year
for y, g in SB.groupby(yrs):
    lo, hi = H.ci(g)
    print(f"  {y}: {len(g)} bets {g.pnl.mean()*100:+.1f}c (95% {lo*100:+.1f} to {hi*100:+.1f}) lost {int(g.lost.sum())}")
sl2 = sl[~sl.market_id.isin(set(SB.market_id))]
for k in (0.5,):
    SBk = SB.assign(st=np.where(SB.side == "YES", 0.10, 0.05) * k, eng="short-dated")
    main = pd.concat([RM, SBk], ignore_index=True)
    dev = account(h, main[main.day < H.SPLIT], sl2[sl2.day < H.SPLIT], recycle_at=0.99)
    md = H.money(dev[dev.day < H.SPLIT])
    mt = H.money(account(h, main[main.day >= H.SPLIT], sl2[sl2.day >= H.SPLIT], d0=H.SPLIT, recycle_at=0.99))
    mw = H.money(account(h, main, sl2, recycle_at=0.99))
    print(f"+ short-dated at x{k} stakes   before Aug 2025 ${md['end']} ({100*md['dd']:.0f}%) | from Aug 2025 ${mt['end']} ({100*mt['dd']:.0f}%) | whole ${mw['end']} ({100*mw['dd']:.0f}%)", flush=True)
