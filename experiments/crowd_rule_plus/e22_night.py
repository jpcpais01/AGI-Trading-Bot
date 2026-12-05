"""E22: overnight crypto favourites as a second home for spare cash. Daily "What price will <coin> hit on <date>?"
markets (2026 only): at 21:00 UTC buy the side priced 97-99.9c, once per market; it resolves by the next morning.
On top of the recommended rule (crowd rule + "which one?" favourites + cash sleeve)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402
import sleeve as Sv  # noqa: E402
import wide as W  # noqa: E402

HERE = Path(__file__).resolve().parent
mk = W.markets(Path(sys.argv[1]))
hw = W.hist(mk)
cw = pd.read_parquet(HERE / "wide_cands.parquet")
cw["fav"] = np.where(cw.p_yes >= 0.5, "YES", "NO"); cw["pf"] = np.maximum(cw.p_yes, 1 - cw.p_yes)
m = (cw.kind == "daily") & (cw.pf >= 0.97) & (cw.pf < 0.999)
N = H.bets(hw, cw[m], cw.fav[m])
lo, hi = H.ci(N)
print(f"overnight favourites: {len(N)} bets, {100 * N.pnl.mean():+.2f}c per $1 ({100 * lo:+.2f} to {100 * hi:+.2f}), lost {int(N.lost.sum())}, "
      f"{N.groupby('fill_day').size().mean():.1f} a night, days {H.dstr(N.fill_day.min())} to {H.dstr(N.fill_day.max())}")
for q, g in N.groupby(pd.to_datetime(N.day * 86400, unit="s").dt.to_period("Q").astype(str)):
    print(f"  {q}: {len(g)} bets {100 * g.pnl.mean():+.2f}c lost {int(g.lost.sum())}")
by_n = N.groupby("fill_day").pnl.agg(["sum", "size"])
print(f"  worst night (sum of per-$1 results): {by_n['sum'].min():+.2f} on {by_n['size'][by_n['sum'].idxmin()]} bets")

h = H.Hist(max_rank=300)
h.px.update(hw.px)
V = pd.read_pickle(HERE / "e15_variants.pkl")
full = V["rule + crypto + multi"]
RM = full[full.eng != "crypto model"].reset_index(drop=True)
c = pd.read_parquet(HERE / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
S = ~c.mtype.isin(["Match winner", "Spread & total"]) & (c.te >= 8) & (c.te <= 30) & (c.pf >= .97) & (c.pf < .999)
sl = H.bets(h, c[S], c.fav[S])
sl = sl[~sl.market_id.isin(set(RM.market_id))].reset_index(drop=True)
N = N[~N.market_id.isin(set(RM.market_id) | set(sl.market_id))].reset_index(drop=True)
D26 = H.day_of("2026-01-01")
print("\n$100 ACCOUNT: whole period | entries from 1 Jan 2026 (the overnight markets' only year)")
def run(lab, night, sleeve, **kw):
    out = []
    for d0 in (None, D26):
        mm = RM if d0 is None else RM[RM.day >= d0]
        nn = None if night is None else (night if d0 is None else night[night.day >= d0])
        ss = None if sleeve is None else (sleeve if d0 is None else sleeve[sleeve.day >= d0])
        a = Sv.account3(h, mm, nn, ss, d0=d0, **kw)
        r = H.money(a)
        out.append(f"${r['end']} ({100 * r['dd']:.0f}%)")
    print(f"  {lab:<58} " + " | ".join(out), flush=True)
run("recommended (rule + which-one + cash sleeve)", None, sl)
for st in (0.02, 0.05, 0.10):
    run(f"+ overnight favourites at {100 * st:.0f}%, spare cash only", N, sl, night_st=st)
    run(f"+ overnight favourites at {100 * st:.0f}%, may sell sleeve", N, sl, night_st=st, night_sells=True)
run("rule + which-one + overnight at 5% (no cash sleeve)", N, None, night_st=0.05)
for cap in (0.10, 0.15):
    run(f"+ overnight at 5%, may sell sleeve, a night capped at {100 * cap:.0f}%", N, sl, night_st=0.05, night_sells=True, night_cap=cap)
# a crash night: every overnight bet of the busiest night lost
worst = N.groupby("fill_day").size().idxmax()
Nc = N.copy()
crash = Nc.fill_day == worst
Nc.loc[crash, "payout"] = 0.0; Nc.loc[crash, "pnl"] = -1.0; Nc.loc[crash, "lost"] = True
print(f"\nSTRESS: every overnight bet on the busiest night ({H.dstr(worst)}, {int(crash.sum())} bets) loses")
run("+ overnight at 5%, may sell sleeve, crash night", Nc, sl, night_st=0.05, night_sells=True)
run("+ overnight at 5%, may sell sleeve, cap 10%, crash night", Nc, sl, night_st=0.05, night_sells=True, night_cap=0.10)
