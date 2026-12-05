"""E16b: a clean day-late check for the crypto model. Same bets both ways: the ones that could still be bought the next
evening (market open at 21:00 the next day). On time vs a day late, so dropping the bets that resolved overnight does
not flatter the late version."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
import layers as Ly
h = H.Hist(max_rank=300)
Bb, touch = Ly.crypto(h)
c = pd.read_parquet(Path(__file__).resolve().parent / "cands300.parquet")[["market_id", "day", "fill_yes", "fill_day"]]
nxt = c.assign(day=c.day - 1).rename(columns={"fill_yes": "f2", "fill_day": "fd2"})
b = Bb.merge(nxt, on=["market_id", "day"], how="left")
ok = b.f2.notna()
print(f"{len(b)} bets; {int(ok.sum())} could still be bought the next evening; {int((~ok).sum())} resolved or stopped trading overnight "
      f"(those made {100*b[~ok].pnl.mean():+.1f}c on time)")
on = b[ok].copy()
late = on.copy()
late["p"] = np.where(late.side == "YES", late.f2, 1 - late.f2); late["fill_day"] = late.fd2
late = H.settle(h, late.drop(columns=["pnl", "win", "lost", "hold", "pe", "hs", "fee", "resolved", "payout", "last_yes"]))
late = late[(late.p > 0.001) & (late.p < 0.999)]
on = on[on.market_id.isin(late.market_id)]
print(H.line("on time (same bets)", on, width=30))
print(H.line("a day late (same bets)", late, width=30))
