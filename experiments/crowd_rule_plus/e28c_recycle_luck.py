"""E28c: luck check of recycling at 99c: the same 120 resamples of whole events as E21b (seed 11), each run with and
without recycling (paired)."""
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
rng = np.random.default_rng(11)
allb = pd.concat([RM.assign(_k="m"), sl.assign(_k="s")], ignore_index=True)
ev = allb.event_id.fillna(allb.market_id)
ids = ev.unique()
groups = {k: g for k, g in allb.groupby(ev)}
e0, e1 = [], []
for it in range(120):
    pick = pd.Series(rng.choice(ids, len(ids))).value_counts()
    parts = []
    for k, n in pick.items():
        g = groups[k]
        for j in range(n):
            parts.append(g.assign(market_id=g.market_id + f"#{j}"))
    x = pd.concat(parts, ignore_index=True)
    xm, xs = x[x._k == "m"].drop(columns="_k"), x[x._k == "s"].drop(columns="_k")
    h.px.update({m: h.px[m.split("#")[0]] for m in x.market_id if m.split("#")[0] in h.px})
    e0.append(H.money(account(h, xm, xs))["end"]); e1.append(H.money(account(h, xm, xs, recycle_at=0.99))["end"])
e0, e1 = np.array(e0), np.array(e1)
print("LUCK (120 resamples of whole events): 5% / median / 95%")
print("  no recycling   ", np.percentile(e0, [5, 50, 95]).round(0))
print("  recycle at 99c ", np.percentile(e1, [5, 50, 95]).round(0))
print(f"  recycling ahead in {int((e1 >= e0).sum())} of 120; median gain {np.median(e1 / e0 - 1) * 100:+.0f}%")
