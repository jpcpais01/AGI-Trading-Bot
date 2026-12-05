"""E16: stress the final rule (the official crowd rule + the crypto model at 2% + 'which one?' favourites at 90-97c).
Costs doubled; the crypto bets filled a day late; three other specs of the crypto model; the 5 biggest crypto wins
removed; each year's entries alone; luck (whole events resampled)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
import layers as Ly
import crypto_model as CM
HERE = Path(__file__).resolve().parent
h = H.Hist(max_rank=300)
R = Ly.official(h); c = Ly.candidates(); Bb, touch = Ly.crypto(h); X = Ly.favourites(h, c, touch)
M = X[X.part == "Multi-outcome 90-97c"]
NEW = Ly.union(R, Bb, M, shared=True)
NEW.to_parquet(HERE / "new_rule_bets.parquet")
W = 50
Ly.report(h, "the rule", R, W)
Ly.report(h, "the new rule", NEW, W)

print("\nCOSTS DOUBLED (spread and fee x2 on every bet)")
def double_costs(b):
    b = b.copy()
    extra = (b.pe - b.p)                     # the costs paid once
    pe2 = b.p + 2 * extra
    b["pnl"] = np.where(b.resolved, b.payout / pe2 - 1, (b.pnl + 1) * b.pe / pe2 - 1)
    b["pe"] = pe2
    return b
Ly.report(h, "the rule, costs x2", double_costs(R), W)
Ly.report(h, "the new rule, costs x2", double_costs(NEW), W)

print("\nCRYPTO BETS FILLED A DAY LATE (decided on day d, bought at day d+1's fill)")
t = touch.copy()
nxt = t[["market_id", "day", "fill_yes", "fill_day"]].assign(day=t.day - 1).rename(columns={"fill_yes": "f2", "fill_day": "fd2"})
t = t.merge(nxt, on=["market_id", "day"], how="left")
t["fill_yes"], t["fill_day"] = t.f2, t.fd2
side = pd.Series(np.where(t.edge > 0, "YES", "NO"), index=t.index)
m = (t.edge.abs() >= 0.10) & t.fill_yes.notna()
Bl = H.bets(h, t[m], side[m]); Bl["st"] = 0.02; Bl["eng"] = "crypto model"
print(H.line("crypto model, a day late", Bl, width=W))
Ly.report(h, "the new rule, crypto a day late", Ly.union(R, Bl, M, shared=True), W)

print("\nOTHER SPECS OF THE CRYPTO MODEL (decided like-for-like, same 10c gap, 2%)")
for vh, sp, lab_ in ((2160, "close21", "90-day volatility"), (720, "avg_day", "spot = the day's average before 21:00"),
                     (720, "late", "spot and price both 21:00-24:00 (like a live run)")):
    tt = touch.copy()
    tt["p_model"] = CM.price_touch(tt, vh, sp)
    tt = tt[tt.p_model.notna()]
    ref = tt.fill_yes if sp == "late" else tt.p_yes
    if sp == "late":
        tt = tt[tt.fill_day == tt.day]; ref = tt.fill_yes
    tt["edge"] = tt.p_model - ref
    b, _ = Ly.crypto(h, cr=tt.assign(kind=tt.kind))
    print(H.line(f"crypto: {lab_}", b, width=W))
    Ly.report(h, f"the new rule with it", Ly.union(R, b, M, shared=True), W)

print("\nTHE 5 BIGGEST CRYPTO WINS REMOVED")
top5 = Bb.sort_values("pnl", ascending=False).head(5).market_id
Ly.report(h, "the new rule without them", NEW[~((NEW.eng == "crypto model") & NEW.market_id.isin(top5))], W)

print("\nEACH YEAR'S ENTRIES ALONE ($100 on 1 January, that year's bets, held to the end)")
for y in (2023, 2024, 2025, 2026):
    d0, d1 = H.day_of(f"{y}-01-01"), H.day_of(f"{y + 1}-01-01")
    row = []
    for lab_, b in (("rule", R), ("new", NEW)):
        x = b[(b.day >= d0) & (b.day < d1)]
        mm = H.money(H.account(h, x, "st", d0=d0)) if len(x) else {"end": None, "dd": 0}
        row.append(f"{lab_} ${mm['end']} ({100*mm['dd']:.0f}%)")
    print(f"  {y}: " + " | ".join(row), flush=True)

print("\nLUCK: 200 resamples of whole events (the $100 account's end)")
rng = np.random.default_rng(7)
for lab_, b in (("the rule", R), ("the new rule", NEW)):
    ev = b.event_id.fillna(b.market_id).astype(str)
    keys = ev.unique()
    idx = {k: np.flatnonzero(ev.to_numpy() == k) for k in keys}
    ends = []
    for _ in range(200):
        pick = rng.choice(keys, len(keys))
        rows = np.concatenate([idx[k] for k in pick])
        x = b.iloc[rows].reset_index(drop=True)
        x["market_id"] = x.market_id + "#" + pd.Series(range(len(x))).astype(str)   # duplicates are separate bets
        ends.append(H.money(H.account(h, x, "st"))["end"])
    e = np.array(ends)
    print(f"  {lab_:<14s} 5% ${np.percentile(e, 5):.0f}, median ${np.median(e):.0f}, 95% ${np.percentile(e, 95):.0f}; below $100 in {100*(e < 100).mean():.0f}% of resamples", flush=True)
