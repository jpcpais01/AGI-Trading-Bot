"""E28b: checks of recycling at 99c (E28) on the recommended rule: calendar years, each year's entries alone, the
sale price (0.5c and 1c under the mark, for sleeve and recycled sales alike), and tonight's live spreads (E27b)."""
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


def live(b):
    b = b.copy(); far = (b.p > 0.96) | (b.p < 0.04)
    b.loc[far, "pe"] = b.loc[far, "pe"] + 0.0005
    b["pnl"] = np.where(b.resolved, b.payout.fillna(0) / b.pe - 1.0, b.pnl)
    return b


years = {y: (H.day_of(f"{y}-01-01"), H.day_of(f"{y + 1}-01-01")) for y in (2023, 2024, 2025, 2026)}
for ra in (None, 0.99):
    tag = "no recycling" if ra is None else "recycle at 99c"
    a = account(h, RM, sl, recycle_at=ra)
    eq = a.set_index("day").equity
    cal = []
    for y, (d0, d1) in years.items():
        e0 = eq[eq.index < d0].iloc[-1] if (eq.index < d0).any() else 100.0
        e1 = eq[eq.index < d1].iloc[-1]
        cal.append(f"{y} {100 * (e1 / e0 - 1):+.0f}%")
    alone = []
    for y, (d0, d1) in years.items():
        m_ = RM[(RM.day >= d0) & (RM.day < d1)]; s_ = sl[(sl.day >= d0) & (sl.day < d1)]
        alone.append(f"{y} ${H.money(account(h, m_, s_, d0=d0, recycle_at=ra))['end']}")
    print(f"{tag:<16} calendar years: {' / '.join(cal)} | each year alone: {' / '.join(alone)}", flush=True)
for cost in (0.005, 0.01):
    out = []
    for ra in (None, 0.99):
        out.append(f"{'no recycling' if ra is None else 'recycle at 99c'} ${H.money(account(h, RM, sl, sale_cost=cost, recycle_at=ra))['end']}")
    print(f"sales {cost * 100:.1f}c under the mark: " + " | ".join(out), flush=True)
out = []
for ra in (None, 0.99):
    o2 = []
    for sk, d0 in (("whole", None), ("Aug 2025", H.SPLIT)):
        m_ = live(RM) if d0 is None else live(RM)[RM.day >= d0]
        s_ = live(sl) if d0 is None else live(sl)[sl.day >= d0]
        mm = H.money(account(h, m_, s_, d0=d0, recycle_at=ra))
        o2.append(f"{sk} ${mm['end']} ({100 * mm['dd']:.0f}%)")
    out.append(f"{'no recycling' if ra is None else 'recycle at 99c'}: " + ", ".join(o2))
print("tonight's live spreads: " + " | ".join(out), flush=True)
