"""E9: news jumps. On a day the price jumps (vs the previous day's close) on heavy volume, does the move keep going
(the crowd under-reacts: follow it) or snap back (over-reaction: fade it)? Non-sports, top 300, first jump per market."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
h = H.Hist(max_rank=300)
c = pd.read_parquet(Path(__file__).resolve().parent / "cands300.parquet")
dm = h.dm[["market_id", "day", "px", "usd", "usd_late"]].copy()
dm["usd_early"] = dm.usd - dm.usd_late.fillna(0)
dm = dm.sort_values(["market_id", "day"])
g = dm.groupby("market_id")
dm["prev_px"] = g.px.shift(1); dm["prev_day"] = g.day.shift(1)
dm["avg_usd7"] = g.usd.transform(lambda s: s.shift(1).rolling(7, min_periods=3).mean())
c = c.merge(dm[["market_id", "day", "prev_px", "prev_day", "usd_early", "avg_usd7"]], on=["market_id", "day"], how="left")
c = c[(c.day - c.prev_day) <= 2]
c["jump"] = c.p_yes - c.prev_px                      # today's early VWAP vs yesterday's close
c["vr"] = c.usd_early / c.avg_usd7
c["up_side"] = np.where(c.jump > 0, "YES", "NO")
c["dn_side"] = np.where(c.jump > 0, "NO", "YES")
c["p_up"] = np.where(c.jump > 0, c.p_yes, 1 - c.p_yes)  # the price of the side that just rose
ns = c.mtype.isin(["Deadline", "Other yes/no", "Multi-outcome"]) & (c.te >= 1)
W = 44
for J in (0.10, 0.20):
    for vlab, vm in (("volume >= 3x", c.vr >= 3), ("volume < 1.5x", c.vr < 1.5)):
        for lo, hi in ((0.3, 0.6), (0.6, 0.85), (0.85, 0.97)):
            m = ns & (c.jump.abs() >= J) & vm & (c.p_up >= lo) & (c.p_up < hi)
            print(H.line(f"jump {100*J:.0f}c+ {vlab}, riser at {100*lo:.0f}-{100*hi:.0f}c: FOLLOW", H.bets(h, c[m], c.up_side[m]), width=W))
            print(H.line(f"   ... FADE", H.bets(h, c[m], c.dn_side[m]), width=W))
