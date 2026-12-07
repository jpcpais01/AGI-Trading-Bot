"""Fit on everything published by late 2026 and forecast 2026 (nowcast), 2027, 2029 and 2032.

Outputs (world/out/):
  forecast_country.csv.gz   every country's forecast of every indicator (natural units)
  forecast.json             regions and the world: history, forecasts with bands, scores, the latent map
The bands replay the model's own past mistakes: for each region and horizon, the backtest errors of the
same procedure (standardised by each region's typical move) are added to today's forecast.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import aggregate, catalog, panel
from . import features as F
from .backtest import OUT, prepare
from .latent import Latent
from .models import GBM
from .regions import REGION_CODE, REGION_NAMES

NOW = panel.LAST_DATA_YEAR          # origin: the last full data year (forecasts made in late 2026)
QS = (0.1, 0.25, 0.5, 0.75, 0.9)
HIST_FROM = 1990
N_SAMPLES = 120


def _sub(R, m):
    return F.Rows(R.X[m], R.names, R.ent[m], R.T[m], R.base[m], R.age[m], R.d5[m], R.Y[m], R.region[m])


FIT = OUT / "final_fit.pkl"


def _natural_bounds(D, k: int) -> tuple:
    """The range an indicator can take in natural units: rates and counts never go below 0, and shares measured
    in % never pass 100 (bands added to a forecast near a bound must not cross it)."""
    key = D.keys[k]
    nat = catalog.inv(key, D.V[:, :, k])
    lo = 0.0 if np.nanmin(nat) >= 0 else -np.inf
    unit = catalog.BY_KEY[key].unit
    hi = 100.0 if unit.startswith("%") and np.nanmax(nat) <= 100 else np.inf
    return lo, hi


def fit_final(D, R, model_names=("gbm", "latent"), refit: bool = False):
    """Fit on everything published by late 2026; cached in world/out/final_fit.pkl (refit=True to redo)."""
    import os
    import pickle
    tr = R.T < NOW
    te = R.T == NOW
    Rte = _sub(R, te)
    if FIT.exists() and not refit:
        with open(FIT, "rb") as f:
            fitted, preds = pickle.load(f)
        print("  reusing the final fit in", FIT.name, flush=True)
        return fitted, preds, Rte
    M = F.label_mask(R, D, NOW)
    Rtr = _sub(R, tr)
    fitted, preds = {}, {}
    threads = int(os.environ.get("WORLD_THREADS", "4"))
    for m in model_names:
        mdl = GBM(threads=threads) if m == "gbm" else Latent(seeds=6)
        mdl.fit(Rtr, M[tr], D)
        fitted[m] = mdl
        preds[m] = mdl.predict(Rte, D)
        print(f"  fitted {m}", flush=True)
    with open(FIT, "wb") as f:
        pickle.dump((fitted, preds), f)
    return fitted, preds, Rte


def dimension_scores(levels: dict) -> dict:
    """{dimension: 0..100} from {indicator: natural value}; a dimension needs one of its indicators."""
    out = {}
    for d in catalog.DIMS:
        vals = [float(catalog.score(k, levels[k])) for k in catalog.SCORED
                if catalog.BY_KEY[k].dim == d and k in levels and np.isfinite(levels[k])]
        out[d] = float(np.mean(vals)) if vals else np.nan
    return out


def total_score(dims: dict, weights: dict | None = None) -> float:
    w = weights or {d: 1.0 for d in catalog.DIMS}
    v = [(w[d], x) for d, x in dims.items() if np.isfinite(x) and w.get(d, 0) > 0]
    return float(sum(a * x for a, x in v) / sum(a for a, _ in v)) if v else np.nan


def pick_model() -> str:
    """The forecaster with the best backtest skill for countries (mean over horizons): blend, trees or neural."""
    try:
        card = json.loads((OUT / "scorecard.json").read_text())
        sk = {m: float(np.mean(card["models"][m]["country"])) for m in ("blend", "gbm", "latent")
              if m in card["models"] and card["models"][m]["country"]}
        return max(sk, key=sk.get) if sk else "blend"
    except FileNotFoundError:
        return "blend"


def run(model: str | None = None, refit: bool = False, fit_only: bool = False):
    D, R = prepare()
    fitted, preds, Rte = fit_final(D, R, refit=refit)
    if fit_only:
        return None
    model = model or pick_model()
    print(f"  forecasting with: {model}", flush=True)
    P = 0.5 * (preds["gbm"] + preds["latent"]) if model == "blend" else preds[model]
    tg = D.targets
    years_f = [NOW + h for h in F.H]

    # --- countries
    rows = []
    for i in range(len(Rte.ent)):
        iso = D.ents[Rte.ent[i]]
        for k in tg:
            b = Rte.base[i, k]
            if not np.isfinite(b):
                continue
            key = D.keys[k]
            rec = {"iso3": iso, "key": key, "base": float(catalog.inv(key, b)),
                   "base_year": int(NOW - Rte.age[i, k])}
            for hi, y in enumerate(years_f):
                rec[str(y)] = float(catalog.inv(key, b + P[i, hi, k]))
            rows.append(rec)
    cf = pd.DataFrame(rows)
    OUT.mkdir(exist_ok=True)
    cf.to_csv(OUT / "forecast_country.csv.gz", index=False, float_format="%.5g")

    # --- regions and the world: history (chain-linked) and forecasts (rolled up)
    hist = aggregate.region_series(D)
    regions = REGION_NAMES + ["World"]
    w_now = D.pop[Rte.ent, D.t(NOW)]
    bt = np.load(OUT / "agg_backtest.npz")
    bt_truth = bt["truth"]                                                  # (O, regions + world, H, K)
    bt_fc = bt[f"fc_{model}"] if f"fc_{model}" in bt.files else bt["fc_gbm"]
    resid = bt_truth - bt_fc                                                # what happened minus what we said
    scale = np.sqrt(np.nanmean(bt_truth ** 2, axis=0))                      # (regions + world, H, K) typical move
    z = resid / np.where(scale > 0, scale, np.nan)[None]
    with np.errstate(all="ignore"):                                         # spread, not past bias: the bands
        z = z - np.nanmedian(z, axis=(0, 1), keepdims=True)                 # centre on today's forecast
    rng = np.random.default_rng(0)
    # joint scenarios: each draw replays one past (origin, region) error vector across every indicator (and
    # the same draw for every region), so a bad year hits income, jobs and poverty together, as it does
    picks = []
    for hi in range(len(F.H)):
        ok = np.argwhere(np.isfinite(z[:, :, hi, :]).sum(-1) >= 5)          # (origin, region) pairs with data
        picks.append(ok[rng.integers(len(ok), size=N_SAMPLES)] if len(ok) else None)
    out = {"now": NOW, "years": years_f, "horizon_labels": [F.H_LABEL[h] for h in F.H], "regions": {},
           "indicators": {}, "dims": catalog.DIMS, "model": model}
    for k in tg:
        c = catalog.BY_KEY[D.keys[k]]
        out["indicators"][c.key] = {"label": c.label, "unit": c.unit, "dim": c.dim, "good": c.good,
                                    "blurb": c.blurb, "lag": int(D.lag[k]), "lo": c.lo, "hi": c.hi}
    yrs = D.years
    hsel = (yrs >= HIST_FROM) & (yrs <= NOW)
    for ri, r in enumerate(regions):
        mem = aggregate.members(D, r)
        inr = np.isin(Rte.ent, mem)
        reg = {"code": REGION_CODE[r], "name": r, "pop": float(D.pop[mem, D.t(NOW)].sum()),
               "countries": [D.ents[e] for e in mem], "ind": {}}
        samples = {}            # indicator -> (N_SAMPLES, H) natural-unit forecast samples
        for k in tg:
            key = D.keys[k]
            h_series = hist[r][:, k]
            last_i = np.where(np.isfinite(h_series) & (yrs <= NOW))[0]
            if len(last_i) == 0:
                continue
            li = last_i[-1]
            base_level = h_series[li]
            g_base = aggregate.g_scale(key, np.array([base_level]))[0]
            lo_b, hi_b = _natural_bounds(D, k)
            med, bands, samp = [], [], []
            for hi in range(len(F.H)):
                ch = aggregate.rollup_change(key, Rte.base[inr, k], P[inr, hi, k], w_now[inr])
                if not np.isfinite(ch):
                    med.append(None); bands.append(None); samp.append(np.full(N_SAMPLES, np.nan))
                    continue
                zz = z[:, :, hi, k].ravel()
                zz = zz[np.isfinite(zz)]
                s = scale[ri, hi, k] if np.isfinite(scale[ri, hi, k]) else np.nanmedian(scale[:, hi, k])
                if len(zz) < 10 or not np.isfinite(s):
                    zz = np.zeros(1)
                    s = 0.0
                qz = np.quantile(zz, QS)
                lv = np.clip(aggregate.g_inv(key, g_base + ch + qz * s), lo_b, hi_b)   # no band below 0 or past 100%
                center = float(aggregate.g_inv(key, np.array([g_base + ch]))[0])
                med.append(center)
                bands.append([float(x) for x in lv])
                if picks[hi] is not None and len(zz) >= 10:
                    zs = z[picks[hi][:, 0], picks[hi][:, 1], hi, k]
                    zs = np.where(np.isfinite(zs), zs, rng.choice(zz, N_SAMPLES))
                else:
                    zs = rng.choice(zz, N_SAMPLES)
                samp.append(np.clip(aggregate.g_inv(key, g_base + ch + zs * s), lo_b, hi_b))
            reg["ind"][key] = {
                "hist": [[int(y), float(v)] for y, v in zip(yrs[hsel], h_series[hsel]) if np.isfinite(v)],
                "base_year": int(yrs[li]), "base": float(base_level), "fc": med, "bands": bands}
            samples[key] = np.array(samp).T
        # scores: history and forecast samples (joint across indicators: each draw is one replayed past error)
        sh = []
        filled = _fill(hist[r])            # every indicator present every year: no kinks when one starts
        for t in np.where(hsel)[0]:
            lv = {D.keys[k]: filled[t, k] for k in tg}
            dims = dimension_scores(lv)
            sh.append([int(yrs[t]), round(total_score(dims), 2)] + [round(dims[d], 2) for d in catalog.DIMS])
        reg["score_hist"] = sh
        first = {D.keys[k]: (int(yrs[np.where(np.isfinite(hist[r][:, k]))[0][0]])
                             if np.isfinite(hist[r][:, k]).any() else None) for k in tg}
        reg["dim_from"] = [min((first[k] for k in catalog.SCORED if catalog.BY_KEY[k].dim == d
                                and first.get(k) is not None), default=None) for d in catalog.DIMS]
        dim_samples, dim_center = [], []
        for hi in range(len(F.H)):
            per = []
            for n in range(N_SAMPLES):
                lv = {}
                for key, arr in samples.items():
                    x = arr[n, hi]
                    if np.isfinite(x):
                        lv[key] = x
                    else:   # no forecast for this indicator: hold its last level
                        lv[key] = reg["ind"][key]["base"]
                per.append(list(dimension_scores(lv).values()))
            # re-centre each dimension on the score of the central forecast: the draws carry the spread, but
            # a nonlinear score (inflation: distance from 2%) must not drag the middle down just because
            # the future is uncertain
            per = np.array(per, dtype=float)
            lv_c = {key: (reg["ind"][key]["fc"][hi] if reg["ind"][key]["fc"][hi] is not None
                          else reg["ind"][key]["base"]) for key in samples}
            centre = np.array(list(dimension_scores(lv_c).values()), dtype=float)
            dim_center.append([None if not np.isfinite(v) else round(float(v), 2) for v in centre])
            with np.errstate(all="ignore"):
                per = np.clip(per - np.nanmedian(per, 0) + centre, 0, 100)
            dim_samples.append([[None if not np.isfinite(v) else round(float(v), 2) for v in row] for row in per])
        reg["dim_samples"] = dim_samples                                     # (H, N, dims)
        reg["dim_center"] = dim_center                                       # (H, dims): the central forecast
        nn = lambda row: {d: (np.nan if v is None else v) for d, v in zip(catalog.DIMS, row)}
        tot = np.array([[total_score(nn(s)) for s in per] for per in dim_samples])
        cen = np.array([total_score(nn(c)) for c in dim_center])
        # the middle is the central forecast's score; the spread comes from the joint draws
        reg["score_fc"] = [[round(float(np.nanquantile(tot[hi], q) - np.nanmedian(tot[hi]) + cen[hi]), 2)
                            for q in QS] for hi in range(len(F.H))]
        out["regions"][REGION_CODE[r]] = reg
        print(f"  {r:28s} score {sh[-1][1] if sh else '-'} -> " +
              " ".join(f"{years_f[hi]}: {reg['score_fc'][hi][2]}" for hi in range(len(F.H))), flush=True)
    out["latent"] = latent_map(D, R, fitted["latent"])
    (OUT / "forecast.json").write_text(json.dumps(_clean(out), separators=(",", ":"), allow_nan=False))
    return out


def _fill(h: np.ndarray) -> np.ndarray:
    """(years, K) aggregate levels with gaps held: forward from the last value, and before an indicator's
    first year its first value (so the score's mix of indicators never changes, e.g. when happiness
    surveys start in 2011)."""
    out = h.copy()
    for k in range(h.shape[1]):
        col = out[:, k]
        idx = np.where(np.isfinite(col))[0]
        if len(idx) == 0:
            continue
        col[:idx[0]] = col[idx[0]]
        last = col[idx[0]]
        for t in range(idx[0], len(col)):
            if np.isfinite(col[t]):
                last = col[t]
            else:
                col[t] = last
    return out


def _clean(x):
    """JSON-safe: NaN and infinities become null, numpy scalars and arrays become plain Python."""
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, np.ndarray):
        return _clean(x.tolist())
    if isinstance(x, (np.floating, float)):
        return float(x) if np.isfinite(x) else None
    if isinstance(x, np.integer):
        return int(x)
    return x


def latent_map(D, R, lat: Latent) -> dict:
    """Where every region sits in the learned state space, 1990 to 2032, and what the axes mean."""
    import torch
    from sklearn.decomposition import PCA
    rows_all = np.where(R.T >= 1980)[0]
    Rall = _sub(R, np.isin(np.arange(len(R.T)), rows_all))
    S = lat.encode(Rall, D, member=0)                                      # (n, d)
    pca = PCA(n_components=min(4, S.shape[1])).fit(S)
    P2 = pca.transform(S)
    # what each axis means: correlation with every indicator across country-years
    meaning = []
    for a in range(P2.shape[1]):
        cors = {}
        for k in D.targets:
            b = Rall.base[:, k]
            ok = np.isfinite(b) & (Rall.age[:, k] <= 2)
            if ok.sum() > 300:
                cors[D.keys[k]] = float(np.corrcoef(P2[ok, a], b[ok])[0, 1])
        top = sorted(cors.items(), key=lambda kv: -abs(kv[1]))[:6]
        meaning.append({"var": float(pca.explained_variance_ratio_[a]), "top": top})
    # forecast states for 2026..2032 (member 0's dynamics)
    net = lat.nets[0]
    te = R.T == NOW
    Rte = _sub(R, te)
    xs, xc, has, b_std, d5n, d1n, gap = lat._prep(Rte, D, fit=False)
    with torch.no_grad():
        s0 = net.encode(xs, has)
        fut = []
        for hi in range(len(F.H)):
            e = torch.zeros(xs.shape[0], len(F.H)); e[:, hi] = 1
            fut.append((s0 + net.dyn(torch.cat([s0, xc, e], 1))).numpy())
    regions = REGION_NAMES + ["World"]
    traj = {}
    for r in regions:
        mem = aggregate.members(D, r)
        pts = []
        for T in range(1990, NOW + 1, 1):
            sel = (Rall.T == T) & np.isin(Rall.ent, mem)
            if sel.sum() == 0:
                continue
            w = D.pop[Rall.ent[sel], D.t(T)]
            pts.append([T] + [round(float(x), 3) for x in (P2[sel, :2] * w[:, None]).sum(0) / w.sum()])
        inr = np.isin(Rte.ent, mem)
        w = D.pop[Rte.ent[inr], D.t(NOW)]
        for hi, h in enumerate(F.H):
            p = pca.transform(fut[hi][inr])[:, :2]
            pts.append([NOW + h] + [round(float(x), 3) for x in (p * w[:, None]).sum(0) / w.sum()])
        traj[REGION_CODE[r]] = pts
    # every country today, for the scatter
    now_sel = Rall.T == NOW
    countries = [[D.ents[e], round(float(x), 3), round(float(y), 3)]
                 for e, (x, y) in zip(Rall.ent[now_sel], P2[now_sel, :2])]
    return {"axes": meaning, "traj": traj, "countries": countries}
