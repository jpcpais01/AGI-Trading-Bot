"""E21b: checks on the stacked rule (crowd rule + "which one?" favourites + cash sleeve): each year's entries alone,
and luck (whole events resampled)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402
import sleeve as Sv  # noqa: E402

h = H.Hist(max_rank=300)
V = pd.read_pickle(Path(__file__).resolve().parent / "e15_variants.pkl")
full = V["rule + crypto + multi"]
R = V["rule"]
RM = full[full.eng != "crypto model"].reset_index(drop=True)
c = pd.read_parquet(Path(__file__).resolve().parent / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
S = ~c.mtype.isin(["Match winner", "Spread & total"]) & (c.te >= 8) & (c.te <= 30) & (c.pf >= .97) & (c.pf < .999)
sl = H.bets(h, c[S], c.fav[S])
sl = sl[~sl.market_id.isin(set(RM.market_id))].reset_index(drop=True)
sl0 = sl[~sl.market_id.isin(set(R.market_id))].reset_index(drop=True)
print("EACH YEAR'S ENTRIES ALONE ($100 on 1 January): stacked / crowd rule")
for y in (2023, 2024, 2025, 2026):
    d0, d1 = H.day_of(f"{y}-01-01"), H.day_of(f"{y + 1}-01-01")
    a = Sv.account(h, RM[(RM.day >= d0) & (RM.day < d1)], sl[(sl.day >= d0) & (sl.day < d1)], d0=d0)
    b = Sv.account(h, R[(R.day >= d0) & (R.day < d1)], None, d0=d0)
    print(f"  {y}: ${H.money(a)['end']} ({100 * H.money(a)['dd']:.0f}%) / ${H.money(b)['end']} ({100 * H.money(b)['dd']:.0f}%)", flush=True)
rng = np.random.default_rng(11)
allb = pd.concat([RM.assign(_k="m"), sl.assign(_k="s")], ignore_index=True)
ev = allb.event_id.fillna(allb.market_id)
ids = ev.unique()
groups = {k: g for k, g in allb.groupby(ev)}
ends = []
for it in range(120):
    pick = pd.Series(rng.choice(ids, len(ids))).value_counts()
    parts = []
    for k, n in pick.items():
        g = groups[k]
        for j in range(n):
            parts.append(g.assign(market_id=g.market_id + f"#{j}"))
    x = pd.concat(parts, ignore_index=True)
    for col in ("market_id",):
        pass
    xm, xs = x[x._k == "m"].drop(columns="_k"), x[x._k == "s"].drop(columns="_k")
    # price paths are keyed by market id: point the copies at the original's path
    h.px.update({m: h.px[m.split("#")[0]] for m in x.market_id if m.split("#")[0] in h.px})
    ends.append(H.money(Sv.account(h, xm, xs))["end"])
print("LUCK (120 resamples of whole events): 5% / median / 95%:", np.percentile(ends, [5, 50, 95]).round(0))
