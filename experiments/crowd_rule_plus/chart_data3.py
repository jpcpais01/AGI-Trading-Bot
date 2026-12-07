"""Curves for the final chart: the crowd rule, the stacked rule (crowd rule + "which one?" favourites + the cash
sleeve) and the stacked rule with recycling at 99c (E28), whole period and from Aug 2025."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
import sleeve as Sv
from recycle import account as racc
HERE = Path(__file__).resolve().parent
h = H.Hist(max_rank=300)
V = pd.read_pickle(HERE / "e15_variants.pkl")
full = V["rule + crypto + multi"]
R = V["rule"]
RM = full[full.eng != "crypto model"].reset_index(drop=True)
c = pd.read_parquet(HERE / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
S = ~c.mtype.isin(["Match winner", "Spread & total"]) & (c.te >= 8) & (c.te <= 30) & (c.pf >= .97) & (c.pf < .999)
sl = H.bets(h, c[S], c.fav[S])
sl = sl[~sl.market_id.isin(set(RM.market_id))].reset_index(drop=True)
out = {"split": H.SPLIT, "last_data_day": H.LAST}
runs = (("rule", R, None, lambda m, s, d0=None: Sv.account(h, m, s, d0=d0)),
        ("new", RM, sl, lambda m, s, d0=None: Sv.account(h, m, s, d0=d0)),
        ("rec", RM, sl, lambda m, s, d0=None: racc(h, m, s, d0=d0, recycle_at=0.99)))
for k, main, sle, acc in runs:
    a = acc(main, sle)
    t = acc(main[main.day >= H.SPLIT], None if sle is None else sle[sle.day >= H.SPLIT], d0=H.SPLIT)
    out[k] = {"whole": [[int(d), round(float(e), 2)] for d, e in zip(a.day, a.equity)],
              "test": [[int(d), round(float(e), 2)] for d, e in zip(t.day, t.equity)],
              "m_whole": H.money(a), "m_test": H.money(t)}
    e = a.set_index("day").equity
    out[k]["years"] = {}
    for y in (2023, 2024, 2025, 2026):
        d0, d1 = H.day_of(f"{y}-01-01"), min(H.day_of(f"{y + 1}-01-01"), H.TODAY)
        s0 = e[e.index <= d0].iloc[-1] if (e.index <= d0).any() else 100.0
        out[k]["years"][y] = round(float(e[e.index <= d1].iloc[-1] / s0 - 1), 4)
    out[k]["n"] = int(len(main) + (0 if sle is None else len(sle)))
    out[k]["peak"] = round(float(e.max()), 2)
json.dump(out, open(HERE / "chart_data3.json", "w"))
print({k: (out[k]["m_whole"], out[k]["m_test"], out[k]["years"], out[k]["peak"]) for k in ("rule", "new", "rec")})
