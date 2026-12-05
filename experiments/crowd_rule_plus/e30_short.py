"""E30: a short-dated engine, because the account is short of cash (E28) and short bets turn the cash over faster.
Written down first, from the dev-period map (E2, entries before Aug 2025): "Deadline" and "Other yes/no" markets in
the top 100, the crowd's favourite at 80-97c, 1-7 days before the end, 10% Yes / 5% No, once per market, after the
crowd rule and "which one?" bets and before the sleeve (recyclable like them). Kept only if it adds money both before
and after Aug 2025 without a deeper worst drop."""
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
SB["st"] = np.where(SB.side == "YES", 0.10, 0.05); SB["eng"] = "short-dated"
lo, hi = H.ci(SB)
pre, post = SB[SB.day < H.SPLIT], SB[SB.day >= H.SPLIT]
print(f"short-dated bets: {len(SB)}, {SB.pnl.mean()*100:+.1f}c per $1 (95% {lo*100:+.1f} to {hi*100:+.1f}), lost {int(SB.lost.sum())}, "
      f"held {SB.hold.mean():.0f}d; before Aug 2025 {pre.pnl.mean()*100:+.1f}c ({len(pre)}), after {post.pnl.mean()*100:+.1f}c ({len(post)})")
sl2 = sl[~sl.market_id.isin(set(SB.market_id))]
main2 = pd.concat([RM, SB], ignore_index=True)
for lab, main, sle in (("recommended", RM, sl), ("recommended + short-dated", main2, sl2)):
    dev = account(h, main[main.day < H.SPLIT], sle[sle.day < H.SPLIT], recycle_at=0.99)
    md = H.money(dev[dev.day < H.SPLIT])
    mt = H.money(account(h, main[main.day >= H.SPLIT], sle[sle.day >= H.SPLIT], d0=H.SPLIT, recycle_at=0.99))
    mw = H.money(account(h, main, sle, recycle_at=0.99))
    print(f"{lab:<28} before Aug 2025 ${md['end']} ({100*md['dd']:.0f}%) | from Aug 2025 ${mt['end']} ({100*mt['dd']:.0f}%) | whole ${mw['end']} ({100*mw['dd']:.0f}%)", flush=True)
