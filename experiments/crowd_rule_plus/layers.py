"""The building blocks: the official crowd rule's bets, the extra favourites (tagged by part), the crypto model."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
HERE = Path(__file__).resolve().parent
COLS = ["market_id", "side", "day", "fill_day", "p", "pe", "payout", "resolved", "close_day", "pnl", "lost", "hold", "mtype", "area",
        "event_id", "st", "eng", "p_dec"]
RANK = {"crowd rule": 0, "crypto model": 1, "more favourites": 2}


def official(h):
    ob = pd.read_parquet(HERE / "official_bets.parquet")
    R = pd.DataFrame({"market_id": ob.market_id, "side": ob.side, "day": ob.decide_day.astype(int), "fill_day": ob.day.astype(int),
                      "p": ob.p, "pe": ob.pe, "payout": ob.payout, "resolved": ob.resolved.astype(bool), "close_day": ob.close_day,
                      "pnl": ob.pnl, "lost": ob.resolved.astype(bool) & (ob.payout <= 0.001), "hold": ob.hold_days, "mtype": ob.mtype,
                      "area": ob.area, "event_id": ob.market_id.map(h.lab.event_id), "p_dec": ob.p_dec, "eng": "crowd rule"})
    R["st"] = np.where(R.side == "YES", 0.10, 0.05)
    return R


def candidates():
    c = pd.read_parquet(HERE / "cands300.parquet")
    c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
    return c


def crypto(h, X=0.10, stake=0.02, cr=None):
    cr = pd.read_parquet(HERE / "crypto_cands.parquet") if cr is None else cr
    t = cr[cr.kind.isin(["touch_up", "touch_down"])]
    side = pd.Series(np.where(t.edge > 0, "YES", "NO"), index=t.index)
    m = t.edge.abs() >= X
    b = H.bets(h, t[m], side[m]); b["st"] = stake; b["eng"] = "crypto model"
    return b, t


def favourites(h, c, touch):
    win = (c.te >= 8) & (c.te <= 30)
    nonsport = c.mtype.isin(["Deadline", "Other yes/no", "Multi-outcome"])
    V1 = (c.rk <= 100) & win & (((c.mtype.isin(["Deadline", "Other yes/no"])) & (c.pf >= .80)) | ((c.mtype == "Multi-outcome") & (c.pf >= .90))) & (c.pf < .999)
    S = nonsport & win & (c.pf >= .97) & (c.pf < .999)
    mv = touch.set_index(["market_id", "day"]).p_model
    pm = pd.Series(list(zip(c.market_id, c.day)), index=c.index).map(mv)
    fav_model = np.where(c.fav == "YES", pm, 1 - pm)
    disagree = pm.notna() & (fav_model < c.pf)
    c = c.assign(part=np.select([(c.mtype == "Other yes/no") & (c.rk <= 100) & (c.pf < .97), (c.mtype == "Multi-outcome") & (c.rk <= 100) & (c.pf < .97),
                                 (c.mtype == "Deadline") & (c.rk <= 100) & (c.pf < .97), (c.pf >= .97) & (c.rk <= 100), (c.pf >= .97)],
                                ["Other yes/no 80-97c", "Multi-outcome 90-97c", "Deadline 80-97c", "97-99.9c top 100", "97-99.9c rank 101-300"], "other"))
    m = (V1 | S) & ~disagree
    b = H.bets(h, c[m], c.fav[m]); b["st"] = np.where(b.side == "YES", 0.10, 0.05); b["eng"] = "more favourites"
    return b


def union(*parts, shared=False):
    u = pd.concat([p[COLS + (["part"] if "part" in p else [])] for p in parts], ignore_index=True)
    u["r"] = u.eng.map(RANK)
    key = ["market_id", "eng"] if shared else ["market_id"]
    return u.sort_values(["fill_day", "r"]).groupby(key, sort=False).head(1).drop(columns="r").reset_index(drop=True)


STARTS = {"whole": None, "Jan 2024": H.day_of("2024-01-01"), "Aug 2025": H.SPLIT}


def report(h, lab_, b, width=48):
    out = []
    for sk, d0 in STARTS.items():
        x = b if d0 is None else b[b.day >= d0]
        m = H.money(H.account(h, x, "st", d0=d0)); out.append(f"{sk} ${m['end']} ({100*m['dd']:.0f}%)")
    s = f"{lab_:<{width}s} {len(b):5d} bets {100*b.pnl.mean():+5.1f}c | " + " | ".join(out)
    print(s, flush=True)
    return s
