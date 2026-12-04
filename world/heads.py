"""Heads: small models that answer one downstream question with the world model's view as input.

Demo head: the Nasdaq Composite 1, 3 and 6 years ahead (from December of the forecast year).
  inputs   what the world model forecast at that origin (world and US income growth, war deaths, the US
           labour market), the mood (world uncertainty), and the market's own state (CAPE, momentum)
  rivals   buy-and-hold expectation (the average past return), valuation alone (CAPE), the world model alone
  test     expanding window: each year the head is refit on the past only, like the world model itself
Few annual points exist (the world model's backtest starts in 1995), so the honest answer may be "noise".
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import aggregate, panel
from . import features as F
from .backtest import OUT, prepare
from .score import load_preds

HORIZONS = (1, 3, 6)


def world_model_features(D, R, P, T):
    """The world model's forecasts at origin T, rolled up: world and US income, war deaths, US unemployment."""
    rows = np.where(R.T == T)[0]
    if len(rows) == 0:
        return None
    ent = R.ent[rows]
    w = D.pop[ent, D.t(T)]
    k_gdp, k_war, k_un = (D.keys.index(k) for k in ("gdp_pc", "conflict_deaths", "unemployment"))
    us = np.where(np.array(D.ents)[ent] == "USA")[0]
    out = {}
    for hi, h in ((1, 2), (2, 4)):
        out[f"world_gdp_h{h}"] = aggregate.rollup_change("gdp_pc", R.base[rows, k_gdp], P[rows, hi, k_gdp], w)
        out[f"world_war_h{h}"] = aggregate.rollup_change("conflict_deaths", R.base[rows, k_war], P[rows, hi, k_war], w)
        if len(us):
            i = rows[us[0]]
            out[f"us_gdp_h{h}"] = float(P[i, hi, k_gdp])
            out[f"us_unemp_h{h}"] = float(P[i, hi, k_un])
    return out


def _with_today(P: np.ndarray, R, model: str) -> np.ndarray:
    """Today's origin is not in the backtest: take the final fit's forecast for it (if `forecast` has run)."""
    import pickle
    from .forecast import FIT, NOW
    if not FIT.exists():
        return P
    with open(FIT, "rb") as f:
        _, fp = pickle.load(f)
    if model == "blend":
        now = 0.5 * (fp["gbm"] + fp["latent"]) if {"gbm", "latent"} <= set(fp) else None
    else:
        now = fp.get(model)
    if now is None or len(now) != int((R.T == NOW).sum()):
        return P
    P = P.copy()
    P[R.T == NOW] = now
    return P


def build_table(model: str = "blend") -> pd.DataFrame:
    D, R = prepare()
    preds = load_preds(R)
    if model not in preds or not np.isfinite(preds[model][np.isin(R.T, range(1995, 2025))]).all((1, 2)).any():
        model = "gbm"
    P = preds.get(model)
    if P is not None:
        P = _with_today(P, R, model)
    ws = panel.load()[3]
    rows = []
    for T in range(1971, panel.LAST_DATA_YEAR + 1):
        y0 = T + 1                                                  # the forecast is made in December of T+1
        if y0 not in ws.index or not np.isfinite(ws.loc[y0, "nasdaq_dec"]):
            continue
        r = {"T": T, "cape": np.log(ws.loc[y0, "cape"]) if np.isfinite(ws.loc[y0, "cape"]) else np.nan,
             "mom": np.log(ws.loc[y0, "nasdaq_oct"] / ws.loc[T, "nasdaq_oct"]) if T in ws.index else np.nan,
             "wui": np.log(ws.loc[y0, "wui_global"]) if np.isfinite(ws.loc[y0, "wui_global"]) else np.nan}
        if P is not None and np.isfinite(P[R.T == T]).any():
            r.update(world_model_features(D, R, P, T) or {})
        for h in HORIZONS:
            y1 = y0 + h
            r[f"ret{h}"] = np.log(ws.loc[y1, "nasdaq_dec"] / ws.loc[y0, "nasdaq_dec"]) if y1 in ws.index else np.nan
        rows.append(r)
    tab = pd.DataFrame(rows).set_index("T")
    tab.attrs["model"] = model
    return tab


def _ridge(X, y, alpha=1.0):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    w = np.linalg.solve(Z.T @ Z + alpha * len(y) * np.eye(Z.shape[1]), Z.T @ (y - y.mean()))
    return lambda Xn: y.mean() + ((Xn - mu) / sd) @ w


HEADS = {
    "Buy and hold (average past return)": [],
    "Valuation (CAPE)": ["cape"],
    "World model": ["world_gdp_h2", "us_gdp_h2", "us_unemp_h2", "world_war_h2", "wui"],
    "World model + valuation": ["cape", "world_gdp_h2", "us_gdp_h2", "us_unemp_h2", "world_war_h2", "wui"],
}


def _heads(tab: pd.DataFrame) -> dict:
    """The heads whose inputs exist (the world-model heads need the backtest's forecasts)."""
    return {n: c for n, c in HEADS.items() if all(x in tab.columns for x in c)}


def backtest(tab: pd.DataFrame, first_eval: int = 2000) -> dict:
    """Expanding-window test of every head; all heads are scored on the same years (where all could run)."""
    res = {}
    heads = _heads(tab)
    for h in HORIZONS:
        y = tab[f"ret{h}"]
        preds = {name: {} for name in heads}
        means = {}
        for T in tab.index:
            if T < first_eval or not np.isfinite(y.get(T, np.nan)):
                continue
            train = tab[tab.index <= T - h]                     # returns known by December of T+1
            for name, cols in heads.items():
                tr = train[cols + [f"ret{h}"]].dropna()
                x_now = tab.loc[T, cols] if cols else None
                if len(tr) < 8 or (cols and not np.all(np.isfinite(x_now.values.astype(float)))):
                    continue
                if cols:
                    f = _ridge(tr[cols].values.astype(float), tr[f"ret{h}"].values.astype(float), alpha=0.5)
                    preds[name][T] = float(f(x_now.values.astype(float)[None, :])[0])
                else:
                    preds[name][T] = float(tr[f"ret{h}"].mean())
            means[T] = float(train[f"ret{h}"].dropna().mean())
        common = sorted(set.intersection(*(set(p) for p in preds.values()))) if all(preds.values()) else []
        out = {}
        for name, p in preds.items():
            if not common:
                continue
            e = np.array([(p[T] - y[T]) ** 2 for T in common])
            e0 = np.array([(means[T] - y[T]) ** 2 for T in common])
            out[name] = {"n": len(common), "years": f"{common[0]}-{common[-1]}",
                         "oos_r2": float(1 - e.sum() / e0.sum()), "rmse": float(np.sqrt(e.mean())),
                         "points": [[int(T), round(p[T], 4), round(float(y[T]), 4)] for T in common]}
        res[h] = out
    return res


def _lc(name: str) -> str:
    return name[:1].lower() + name[1:]


def _sg(x: float, fmt: str = "+.2f") -> str:
    """A signed number with a real minus sign."""
    return format(x, fmt).replace("-", "\u2212")


def verdict(bt: dict, now: dict) -> str:
    """One honest paragraph from the numbers: did any head beat buy-and-hold, and what do they say now."""
    wins, best_all = [], None
    for h in HORIZONS:
        r = bt.get(h) or {}
        rivals = {n: v for n, v in r.items() if HEADS[n]}
        if not rivals:
            continue
        best = max(rivals, key=lambda n: rivals[n]["oos_r2"])
        v = rivals[best]
        if best_all is None or v["oos_r2"] > best_all[2]:
            best_all = (h, best, v["oos_r2"], v["n"], v["years"])
        if v["oos_r2"] > 0.05 and v["n"] / h >= 6:          # overlapping returns: fewer independent years
            wins.append(f"{_lc(best)} at {h} year{'s' if h > 1 else ''} (R\u00b2 {_sg(v['oos_r2'])}, "
                        f"{v['n']} test years)")
    if best_all is None:
        return "Not enough history to test the heads."
    yrs = best_all[4].replace("-", "\u2013")
    if not wins:
        bh = (now.get(1) or {}).get("Buy and hold (average past return)")
        avg = ""
        if bh:
            lo, hi = np.expm1(bh["log_return"] - np.log1p(bh["spread_pct"] / 100)), np.expm1(bh["log_return"] + np.log1p(bh["spread_pct"] / 100))
            avg = (f", about {_sg(bh['pct'], '+.0f')}% a year, with a wide spread (two years in three between "
                   f"{_sg(lo * 100, '+.0f')}% and {_sg(hi * 100, '+.0f')}%)")
        return (f"Tested year by year ({yrs}) on what each head could have known, nothing beat buy-and-hold "
                f"at 1, 3 or 6 years; the closest was {_lc(best_all[1])} at {best_all[0]} year"
                f"{'s' if best_all[0] > 1 else ''} (R\u00b2 {_sg(best_all[2])}). So the honest Nasdaq forecast is the "
                f"long-run average{avg}: the world model describes the world, but it gives no "
                "market-timing edge on its own.")
    return (f"Tested year by year ({yrs}) on what each head could have known: " + "; ".join(wins) +
            " beat buy-and-hold. Few independent years, so treat it as a hint, not an edge.")


def forecast_now(tab: pd.DataFrame) -> dict:
    """Each head's forecast from December 2026, fitted on every known year."""
    T = panel.LAST_DATA_YEAR
    out = {}
    for h in HORIZONS:
        y = tab[f"ret{h}"]
        out[h] = {}
        for name, cols in _heads(tab).items():
            tr = tab[cols + [f"ret{h}"]].dropna()
            if len(tr) < 8:
                continue
            if cols:
                if not np.all(np.isfinite(tab.loc[T, cols].values.astype(float))):
                    continue
                f = _ridge(tr[cols].values.astype(float), tr[f"ret{h}"].values.astype(float), alpha=0.5)
                p = float(f(tab.loc[T, cols].values.astype(float)[None, :])[0])
            else:
                p = float(tr[f"ret{h}"].mean())
            resid = tr[f"ret{h}"].std()
            out[h][name] = {"log_return": p, "pct": float(np.expm1(p) * 100), "pct_annual": float(np.expm1(p / h) * 100),
                            "spread_pct": float(np.expm1(resid) * 100), "n_years": int(len(tr))}
    return out


def run():
    tab = build_table()
    bt = backtest(tab)
    now = forecast_now(tab)
    res = {"backtest": {str(h): v for h, v in bt.items()}, "now": {str(h): v for h, v in now.items()},
           "start_level": float(panel.load()[3].loc[panel.LAST_DATA_YEAR + 1, "nasdaq_dec"]),
           "verdict": verdict(bt, now), "model": tab.attrs.get("model", "gbm")}
    (OUT / "head_nasdaq.json").write_text(json.dumps(res, indent=1))
    for h in HORIZONS:
        print(f"Nasdaq {h}y: " + "  ".join(f"{n}: R2 {v['oos_r2']:+.2f} (n={v['n']})" for n, v in bt[h].items()))
        print("   now: " + "  ".join(f"{n}: {v['pct_annual']:+.1f}%/yr" for n, v in now[h].items()))
    return res
