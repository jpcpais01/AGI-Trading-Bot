"""E13: the layers on top of the official crowd rule itself ($100 -> $310), one bet per market (e15 settles on
each engine keeping its own first bet, which is the new rule). The rule's 567 bets come from its own
engine (official_bets.py); the extra layers from the hunt engine; one bet per market, the rule's first."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
HERE = Path(__file__).resolve().parent
h = H.Hist(max_rank=300)
lab = h.lab
ob = pd.read_parquet(HERE / "official_bets.parquet")
R = pd.DataFrame({"market_id": ob.market_id, "side": ob.side, "day": ob.decide_day.astype(int), "fill_day": ob.day.astype(int),
                  "p": ob.p, "pe": ob.pe, "payout": ob.payout, "resolved": ob.resolved.astype(bool), "close_day": ob.close_day,
                  "pnl": ob.pnl, "lost": ob.resolved.astype(bool) & (ob.payout <= 0.001), "hold": ob.hold_days, "mtype": ob.mtype, "area": ob.area,
                  "event_id": ob.market_id.map(lab.event_id), "p_dec": ob.p_dec, "eng": "crowd rule"})
R["st"] = np.where(R.side == "YES", 0.10, 0.05)
c = pd.read_parquet(HERE / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
win = (c.te >= 8) & (c.te <= 30)
nonsport = c.mtype.isin(["Deadline", "Other yes/no", "Multi-outcome"])
V1 = (c.rk <= 100) & win & (((c.mtype.isin(["Deadline", "Other yes/no"])) & (c.pf >= .80)) | ((c.mtype == "Multi-outcome") & (c.pf >= .90))) & (c.pf < .999)
S = nonsport & win & (c.pf >= .97) & (c.pf < .999)
V2 = V1 | S
cr = pd.read_parquet(HERE / "crypto_cands.parquet")
touch = cr[cr.kind.isin(["touch_up", "touch_down"])]
mv = touch.set_index(["market_id", "day"]).p_model
c["p_model"] = pd.Series(list(zip(c.market_id, c.day))).map(mv).to_numpy()
fav_model = np.where(c.fav == "YES", c.p_model, 1 - c.p_model)
disagree = c.p_model.notna() & (fav_model < c.pf)
X = H.bets(h, c[V2 & ~disagree], c.fav[V2 & ~disagree]); X["st"] = np.where(X.side == "YES", 0.10, 0.05); X["eng"] = "more favourites"
side = pd.Series(np.where(touch.edge > 0, "YES", "NO"), index=touch.index)
mB = touch.edge.abs() >= 0.10
Bb = H.bets(h, touch[mB], side[mB]); Bb["st"] = 0.02; Bb["eng"] = "crypto model"
cols = ["market_id", "side", "day", "fill_day", "p", "pe", "payout", "resolved", "close_day", "pnl", "lost", "hold", "mtype", "area", "event_id", "st", "eng", "p_dec"]
rank = {"crowd rule": 0, "crypto model": 1, "more favourites": 2}


def union(*parts):
    u = pd.concat([p[cols] for p in parts], ignore_index=True)
    u["r"] = u.eng.map(rank)
    return u.sort_values(["fill_day", "r"]).groupby("market_id", sort=False).head(1).drop(columns="r").reset_index(drop=True)


starts = {"whole period": None, "from Jan 2024": H.day_of("2024-01-01"), "from Aug 2025": H.SPLIT}
res = {}
for lab_, b in (("crowd rule (official, 567 bets)", R), ("+ more favourites", union(R, X)), ("+ crypto model", union(R, Bb)),
                ("+ both (the new rule)", union(R, X, Bb))):
    out = []
    for sk, d0 in starts.items():
        x = b if d0 is None else b[b.day >= d0]
        a = H.account(h, x, "st", d0=d0)
        m = H.money(a); out.append(f"{sk} ${m['end']} (worst {100*m['dd']:.0f}%)")
        res[(lab_, sk)] = a
    n = b.eng.value_counts().to_dict()
    print(f"{lab_:<34s} {len(b):5d} bets {n} | per $1 {100*b.pnl.mean():+.1f}c | " + " | ".join(out), flush=True)
    yrs = pd.to_datetime(b.day * 86400, unit="s").dt.year
    print(f"{'':<34s} by year (per $1): " + ", ".join(f"{y}: {100*g.pnl.mean():+.1f}c ({len(g)})" for y, g in b.groupby(yrs)))
pd.concat({f"{k[0]}|{k[1]}": v for k, v in res.items()}, names=["key"]).to_parquet(HERE / "e13_curves.parquet")
union(R, X, Bb).to_parquet(HERE / "new_rule_bets.parquet")
