"""Does a booming industry signal a new era of growth? A direct test of the idea on 100 years of data.

The idea: when one group of companies grows much faster than the rest of the stock market (railways, cars,
oil, computers, the internet, AI chips), a breakthrough may be under way, and the economy should grow
faster in the years after. If that is true, a big jump in an industry's share of the market should be
followed by faster growth.

Signals (US stock market by industry, Kenneth French's 49 industries, September of each year, from 1926):
  top_boom   the largest 3-year gain in market share of any one industry (points)
  tech_boom  the 3-year change in tech's share (computers, software, chips, lab equipment)
  rotation   how much the whole industry mix changed in 3 years
Outcomes, from the year of the signal to h = 1, 3 and 6 years later (% a year):
  US income per person (real GDP / population, from 1929), world income per person (this model's
  chain-linked panel, from 1960) and US productivity (total factor productivity, Penn World Table, 1954-2019).

Overlapping windows share years, so the t statistics use Newey-West errors with h lags.

python -m world eras      ->  world/out/eras.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .fetch import RAW
from .panel import SECTORS, french_shares

OUT_NAME = "eras.json"
HS = (1, 3, 6)


def _fred_annual(sid: str) -> pd.Series:
    f = pd.read_csv(RAW / "fred" / f"{sid}.csv")
    f.columns = ["date", "v"]
    f["date"] = pd.to_datetime(f["date"])
    f["v"] = pd.to_numeric(f["v"], errors="coerce")
    return f.dropna().groupby(f["date"].dt.year)["v"].mean()


def outcomes() -> dict:
    """{name: annual level series} for the growth outcomes."""
    out = {"US income per person": _fred_annual("GDPCA") / _fred_annual("B230RC0A052NBEA")}
    try:
        out["US productivity (TFP)"] = _fred_annual("RTFPNAUSA632NRUG")
    except FileNotFoundError:
        pass
    from . import aggregate, features, panel
    p, pop, cs, ws = panel.load()
    D = features.make_data(p, pop, cs, ws)
    k = D.keys.index("gdp_pc")
    w = aggregate.chain_link(D, k, aggregate.members(D, "World"))
    out["World income per person"] = pd.Series(w, index=D.years).dropna()
    return out


def signals() -> pd.DataFrame:
    sh = french_shares()
    d3 = (sh - sh.shift(3)).iloc[3:]
    sh = sh.iloc[3:]
    tech = sh[SECTORS["tech"]].sum(1)
    s = pd.DataFrame({"top_boom": d3.max(1), "leader": d3.idxmax(1), "tech_boom": tech - tech.shift(3),
                      "rotation": d3.abs().sum(1) / 2, "tech_share": tech})
    return s.dropna(subset=["top_boom"])


def _nw_t(x: np.ndarray, y: np.ndarray, lags: int):
    """OLS slope of y on x with a Newey-West t statistic."""
    X = np.c_[np.ones(len(x)), x]
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ b
    XtX_inv = np.linalg.inv(X.T @ X)
    S = (X * e[:, None]).T @ (X * e[:, None])
    for L in range(1, lags + 1):
        w = 1 - L / (lags + 1)
        G = (X[L:] * e[L:, None]).T @ (X[:-L] * e[:-L, None])
        S += w * (G + G.T)
    V = XtX_inv @ S @ XtX_inv
    return float(b[1]), float(b[1] / np.sqrt(max(V[1, 1], 1e-18)))


def test(sig: pd.DataFrame, outs: dict) -> list:
    rows = []
    for oname, lvl in outs.items():
        lg = np.log(lvl)
        for h in HS:
            fwd = (lg.shift(-h) - lg) / h * 100            # % a year, from the signal's year to h years later
            for sname in ("top_boom", "tech_boom", "rotation"):
                d = pd.concat([sig[sname], fwd], axis=1, keys=["s", "g"]).dropna()
                if len(d) < 15:
                    continue
                z = (d["s"] - d["s"].mean()) / d["s"].std()
                slope, t = _nw_t(z.values, d["g"].values, h)
                hi = d["s"] >= d["s"].quantile(0.8)
                rows.append({"outcome": oname, "h": h, "signal": sname, "n": int(len(d)),
                             "years": f"{d.index.min()}-{d.index.max()}",
                             "slope_per_sd": round(slope, 2), "t": round(t, 2),
                             "corr": round(float(np.corrcoef(d['s'], d['g'])[0, 1]), 2),
                             "after_big": round(float(d.loc[hi, "g"].mean()), 2),
                             "after_rest": round(float(d.loc[~hi, "g"].mean()), 2)})
    return rows


def booms(sig: pd.DataFrame, outs: dict, min_gain: float = 4.0) -> list:
    """The biggest booms: a year where one industry gained at least `min_gain` points of the market in three
    years, keeping the peak year of each episode, with what happened over the 6 years after."""
    s = sig[sig["top_boom"] >= min_gain]
    peaks, last = [], None
    for y, r in s.iterrows():
        if last is not None and y - last <= 3 and peaks and peaks[-1]["leader"] == r["leader"]:
            if r["top_boom"] > peaks[-1]["gain"]:
                peaks[-1].update(year=int(y), gain=float(r["top_boom"]))
            last = y
            continue
        peaks.append({"year": int(y), "leader": r["leader"], "gain": float(r["top_boom"])})
        last = y
    us = np.log(outs["US income per person"])
    avg6 = float(((us.shift(-6) - us) / 6 * 100).mean())
    for p in peaks:
        y = p["year"]
        g = (us.get(y + 6, np.nan) - us.get(y, np.nan)) / 6 * 100
        p["us_growth_next6"] = None if not np.isfinite(g) else round(float(g), 2)
        p["us_growth_avg6"] = round(avg6, 2)
        p["gain"] = round(p["gain"], 2)
    return peaks


def run() -> dict:
    from .backtest import OUT
    sig = signals()
    outs = outcomes()
    res = {"tests": test(sig, outs), "booms": booms(sig, outs),
           "now": {k: (round(float(v), 2) if isinstance(v, (int, float, np.floating)) else v)
                   for k, v in sig.iloc[-1].items()} | {"year": int(sig.index[-1])},
           "record": {"top_boom_max_before_now": round(float(sig["top_boom"].iloc[:-1].max()), 2),
                      "year_of_max_before_now": int(sig["top_boom"].iloc[:-1].idxmax())},
           "series": {"year": [int(y) for y in sig.index], "top_boom": sig["top_boom"].round(2).tolist(),
                      "leader": sig["leader"].tolist(), "tech_share": sig["tech_share"].round(2).tolist()}}
    OUT.mkdir(exist_ok=True)
    (OUT / OUT_NAME).write_text(json.dumps(res, indent=1))
    print(f"{'outcome':26s} {'h':>2s} {'signal':10s} {'n':>4s} {'per sd':>7s} {'t':>6s} {'after big':>9s} {'rest':>6s}")
    for r in res["tests"]:
        print(f"{r['outcome']:26s} {r['h']:2d} {r['signal']:10s} {r['n']:4d} {r['slope_per_sd']:7.2f} {r['t']:6.2f} "
              f"{r['after_big']:9.2f} {r['after_rest']:6.2f}")
    print("booms:", res["booms"])
    print("now:", res["now"], res["record"])
    return res
