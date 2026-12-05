"""Score the backtest: every model against "nothing changes", for countries, regions, the world, and the IMF.

Skill = 1 - (model's squared error) / (squared error of "nothing changes"), per indicator and horizon,
then averaged over indicators (each floored at -100%, so one blow-up cannot hide the rest). 0 means no better than assuming the world stands still; 0.2 means 20% less
squared error; negative means worse. Errors are measured on the model scale (logs for income, log-odds for
shares) for countries, and on the aggregate scale for regions and the world.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import aggregate, catalog
from . import features as F
from .backtest import BT, OUT, prepare
from .regions import REGION_NAMES

NAMES = {"persist": "Nothing changes", "trend": "Trend (own 5-year slope)", "ridge": "Linear panel (ridge)",
         "gbm": "Boosted trees", "latent": "Neural latent state", "blend": "Trees + neural (average)",
         "reg_ridge": "Region-only, linear", "reg_gbm": "Region-only, trees",
         "gbm-nomood": "Boosted trees, no mood/news", "latent-nomood": "Neural latent, no mood/news",
         "gbm-nonews": "Boosted trees, no news", "gbm-nonew": "Boosted trees, no sector/market data",
         "gbm-nosectors": "Boosted trees, no sector data", "gbm-nomarkets": "Boosted trees, no market data",
         "latent-nonew": "Neural latent, no sector/market data"}


def load_preds(R: F.Rows, region_level: bool = False) -> dict:
    """{model: (n, H, K) predictions aligned to the rows of R} for every saved backtest."""
    key = {(int(t), int(e)): i for i, (t, e) in enumerate(zip(R.T, R.ent))}
    out = {}
    for f in sorted(BT.glob("*.npz")):
        name = f.stem.split("@")[0]                       # model@1995-2009.npz: one part of a split run
        if name.startswith("reg_") != region_level:
            continue
        z = np.load(f)
        P = out.setdefault(name, np.full(R.Y.shape, np.nan, dtype=np.float32))
        pk = z["pred"].shape[-1]          # older runs had fewer indicators: new ones are appended at the end
        for j, (t, e) in enumerate(zip(z["T"], z["ent"])):
            i = key.get((int(t), int(e)))
            if i is not None:
                P[i, :, :pk] = z["pred"][j]
    if "gbm" in out and "latent" in out:
        out["blend"] = np.where(np.isfinite(out["latent"]), 0.5 * (out["gbm"] + out["latent"]), np.nan)
    return out


def country_skill(R, D, preds, origins):
    sel = np.isin(R.T, origins)
    Y = R.Y[sel]
    tg = D.targets
    res = {}
    for m, P in preds.items():
        P = P[sel]
        ok = np.isfinite(Y) & np.isfinite(P)
        e_m = np.where(ok, (np.nan_to_num(P) - np.nan_to_num(Y)) ** 2, 0).sum(0)
        e_0 = np.where(ok, np.nan_to_num(Y) ** 2, 0).sum(0)
        n = ok.sum(0)
        sk = np.where(n[:, tg] >= 20, 1 - e_m[:, tg] / np.maximum(e_0[:, tg], 1e-12), np.nan)
        res[m] = sk                                                      # (H, len(tg)); NaN = too few to score
    return res


def _gchange(D, B, d):
    """Change on the aggregate scale, per row and (horizon, indicator): g(inv(base + d)) - g(inv(base))."""
    out = np.full(d.shape, np.nan)
    for k in D.targets:
        key = D.keys[k]
        g0 = aggregate.g_scale(key, catalog.inv(key, B[:, k]))
        out[:, :, k] = aggregate.g_scale(key, catalog.inv(key, B[:, None, k] + d[:, :, k])) - g0[:, None]
    return out


def region_rollups(R, D, preds, origins, regions=None):
    """{model: array (n_origins, n_regions, H, K) of forecast changes}, plus the truth, on common sets.

    A region's change is the population-weighted mean of its countries' changes on the aggregate scale,
    over the countries with a base and a known outcome (they must hold 30% of its people); a model is
    scored there only if it forecast every one of them."""
    regions = regions or REGION_NAMES + ["World"]
    mem = {r: aggregate.members(D, r) for r in regions}
    shape = (len(origins), len(regions), len(F.H), len(D.keys))
    truth = np.full(shape, np.nan)
    fc = {m: np.full(shape, np.nan) for m in preds}
    with np.errstate(all="ignore"):
        for oi, T in enumerate(origins):
            rows = np.where(R.T == T)[0]
            ent = R.ent[rows]
            w = D.pop[ent, D.t(min(T, D.years[-1]))]
            B, Y = R.base[rows], R.Y[rows]
            gT = _gchange(D, B, Y)
            gM = {m: _gchange(D, B, P[rows].astype(float)) for m, P in preds.items()}
            known = np.isfinite(B)[:, None, :] & np.isfinite(gT) & (w > 0)[:, None, None]
            for ri, r in enumerate(regions):
                inr = np.isin(ent, mem[r])
                if not inr.any():
                    continue
                s = known & inr[:, None, None]
                ws = np.where(s, w[:, None, None], 0.0)
                tot = ws.sum(0)
                ok = (s.sum(0) > 0) & (tot >= 0.3 * w[inr].sum())
                truth[oi, ri] = np.where(ok, (ws * np.nan_to_num(gT)).sum(0) / np.maximum(tot, 1e-12), np.nan)
                for m, g in gM.items():
                    full = ~(s & ~np.isfinite(g)).any(0)
                    fc[m][oi, ri] = np.where(ok & full, (ws * np.nan_to_num(g)).sum(0) / np.maximum(tot, 1e-12),
                                             np.nan)
    tg = np.zeros(len(D.keys), dtype=bool)
    tg[D.targets] = True
    truth[..., ~tg] = np.nan
    for m in fc:
        fc[m][..., ~tg] = np.nan
    return truth, fc


def region_model_rollups(Rr, Dr, preds_r, origins, truth_regions):
    """Forecast changes of the region-only models on the aggregate scale, (n_origins, 17, H, K)."""
    out = {}
    for m, P in preds_r.items():
        arr = np.full((len(origins), len(REGION_NAMES), len(F.H), len(Dr.keys)), np.nan)
        for oi, T in enumerate(origins):
            rows = np.where(Rr.T == T)[0]
            for i in rows:
                ri = Rr.ent[i]
                for hi in range(len(F.H)):
                    for k in Dr.targets:
                        b, p = Rr.base[i, k], P[i, hi, k]
                        if np.isfinite(b) and np.isfinite(p):
                            key = Dr.keys[k]
                            g0 = aggregate.g_scale(key, catalog.inv(key, b))
                            g1 = aggregate.g_scale(key, catalog.inv(key, b + p))
                            arr[oi, ri, hi, k] = g1 - g0
        out[m] = arr
    return out


def agg_skill(truth, fc, tg):
    """Skill per (H, target) pooled over origins and regions."""
    res = {}
    for m, f in fc.items():
        ok = np.isfinite(truth) & np.isfinite(f)
        e_m = np.where(ok, (np.nan_to_num(f) - np.nan_to_num(truth)) ** 2, 0).sum((0, 1))
        e_0 = np.where(ok, np.nan_to_num(truth) ** 2, 0).sum((0, 1))
        n = ok.sum((0, 1))
        res[m] = np.where(n[:, tg] >= 3, 1 - e_m[:, tg] / np.maximum(e_0[:, tg], 1e-12), np.nan)
    return res


def _avg(sk: np.ndarray) -> list:
    """Mean skill over indicators, each floored at -100% so one blow-up cannot hide the rest."""
    return np.nanmean(np.maximum(sk, -1.0), 1).round(4).tolist()


def ablation(R, D, preds, origins):
    """Does a block of inputs help? Trees with and without it (the sector and market data, or the news and mood),
    on the rows every variant was run on."""
    names = [m for m in ("gbm", "gbm-nonew", "gbm-nonews", "gbm-nomood") if m in preds]
    if len(names) < 2:
        return None
    sel = np.isin(R.T, origins)
    for m in names:
        sel &= np.isfinite(preds[m]).all((1, 2))
    if sel.sum() == 0:
        return None
    sub = {m: preds[m] for m in names}
    Rs = np.where(sel)[0]
    cs = country_skill(R, D, sub, sorted(set(R.T[Rs].tolist())))
    label = {"gbm": "All inputs", "gbm-nonew": "No sector or market data", "gbm-nonews": "No news",
             "gbm-nomood": "No news, no mood"}
    block = {"gbm-nonew": "the sector and market data", "gbm-nonews": "the news", "gbm-nomood": "the news and mood"}
    tg = D.targets
    # which indicators gain most from the two blocks (mean over horizons)
    gain = np.nanmean(cs["gbm"] - cs[names[-1]], 0)
    top = sorted(((D.keys[k], float(gain[i])) for i, k in enumerate(tg) if np.isfinite(gain[i])), key=lambda x: -x[1])
    lab = lambda k: catalog.BY_KEY[k].label
    org = sorted(set(int(t) for t in R.T[Rs]))
    note = (f"Same {len(org)} origin years ({org[0]}-{org[-1]}), same countries. {block[names[-1]].capitalize()} "
            f"helped most: " + ", ".join(f"{lab(k)} ({g * 100:+.0f} pts)" for k, g in top[:4])
            + ". Hurt most: " + ", ".join(f"{lab(k)} ({g * 100:+.0f} pts)" for k, g in top[-2:][::-1]) + ".")
    return {"origins": org,
            "rows": [{"model": m, "name": label[m], "skill": _avg(cs[m])} for m in names],
            "helped": [[k, round(g, 3)] for k, g in top[:5]],
            "hurt": [[k, round(g, 3)] for k, g in top[-3:][::-1]], "note": note}


# --------------------------------------------------------------------------------------------- the IMF
def imf_compare(R, D, preds, origins):
    """Our forecasts vs the IMF's October forecasts made at the same moment (vintage of year T+1).

    Real GDP growth (made per person with the population growth that actually happened: generous to the
    IMF), inflation and the current account; horizons the IMF covers (the 2026 nowcast, +1y, +3y).
    """
    from .fetch import RAW
    path = RAW / "imf_weo_history.xlsx"
    if not path.exists():
        return {}
    sheets = {"gdp_pc": "ngdp_rpch", "inflation": "pcpi_pch", "current_account": "bca_gdp_bp6"}
    xl = pd.ExcelFile(path)
    p, pop, cs, ws = __import__("world.panel", fromlist=["load"]).load()
    popg = p["pop_growth"]
    out = {}
    for key, sh in sheets.items():
        d = xl.parse(sh)
        d = d[d["ISOAlpha_3Code"].isin(D.ents)]
        d = d.set_index(["ISOAlpha_3Code", "year"])
        k = D.keys.index(key)
        rows = []
        for T in origins:
            col = f"F{T + 1}{sh}"
            if col not in d.columns:
                continue
            v = pd.to_numeric(d[col], errors="coerce")
            ri = np.where(R.T == T)[0]
            for i in ri:
                iso = D.ents[R.ent[i]]
                b = R.base[i, k]
                if not np.isfinite(b) or R.age[i, k] != 0:
                    continue
                for hi, h in enumerate(F.H):
                    if h == 7:
                        continue
                    y = R.Y[i, hi, k]
                    if not np.isfinite(y):
                        continue
                    if key == "gdp_pc":
                        gs = [v.get((iso, T + j), np.nan) for j in range(1, h + 1)]
                        ps = [popg.get((iso, T + j), np.nan) for j in range(1, h + 1)]
                        if not (np.all(np.isfinite(gs)) and np.all(np.isfinite(ps))):
                            continue
                        imf = float(np.sum(np.log1p(np.array(gs) / 100)) - np.sum(np.log1p(np.array(ps) / 100)))
                    else:
                        x = v.get((iso, T + h), np.nan)
                        if not np.isfinite(x):
                            continue
                        imf = float(catalog.fwd(key, x) - b)
                    row = {"T": T, "iso": iso, "h": h, "actual": float(y), "imf": imf}
                    for m, P in preds.items():
                        row[m] = float(P[i, hi, k])
                    rows.append(row)
        df = pd.DataFrame(rows).dropna()
        if df.empty:
            continue
        res = {}
        for h, g in df.groupby("h"):
            e0 = np.mean(g["actual"] ** 2)
            res[int(h)] = {"n": int(len(g)), "origins": f"{g['T'].min()}-{g['T'].max()}",
                           "rmse": {m: float(np.sqrt(np.mean((g[m] - g["actual"]) ** 2)))
                                    for m in ["imf"] + list(preds)},
                           "skill": {m: float(1 - np.mean((g[m] - g["actual"]) ** 2) / e0)
                                     for m in ["imf"] + list(preds)}}
        out[key] = res
    return out


def run(first: int = 1995, last: int = 2024):
    D, R = prepare()
    preds = load_preds(R)
    origins = [T for T in range(first, last + 1) if np.isin(T, R.T)]
    tg = D.targets
    card = {"horizons": [F.H_LABEL[h] for h in F.H], "targets": [D.keys[k] for k in tg],
            "origins": [origins[0], origins[-1]], "models": {}}
    cs = country_skill(R, D, preds, origins)
    truth, fc = region_rollups(R, D, preds, origins)
    rs = agg_skill(truth[:, :-1], {m: f[:, :-1] for m, f in fc.items()}, tg)
    wsk = agg_skill(truth[:, -1:], {m: f[:, -1:] for m, f in fc.items()}, tg)
    # region-only rivals, on the same truth
    try:
        Dr, Rr = prepare(region_level=True)
        pr = load_preds(Rr, region_level=True)
        fr = region_model_rollups(Rr, Dr, pr, origins, truth)
        rs.update(agg_skill(truth[:, :-1], fr, tg))
    except Exception as e:  # the region rivals are optional
        print("region-only models skipped:", e)
    for m in sorted(set(cs) | set(rs)):
        card["models"][m] = {
            "name": NAMES.get(m, m),
            "country": _avg(cs[m]) if m in cs else None,
            "region": _avg(rs[m]) if m in rs else None,
            "world": _avg(wsk[m]) if m in wsk else None,
            "country_median": np.nanmedian(cs[m], 1).round(4).tolist() if m in cs else None,
            "world_median": np.nanmedian(wsk[m], 1).round(4).tolist() if m in wsk else None,
            "country_wins": (np.nanmean(cs[m] > 0, 1)).round(3).tolist() if m in cs else None,
            "country_by_target": {D.keys[k]: cs[m][:, i].round(3).tolist() for i, k in enumerate(tg)} if m in cs else None,
            "region_by_target": {D.keys[k]: rs[m][:, i].round(3).tolist() for i, k in enumerate(tg)} if m in rs else None,
        }
    card["ablation"] = ablation(R, D, preds, origins)
    card["imf"] = imf_compare(R, D, {m: preds[m] for m in preds if m in ("persist", "gbm", "latent", "blend")},
                              [T for T in origins if T <= 2021])
    OUT.mkdir(exist_ok=True)
    (OUT / "scorecard.json").write_text(json.dumps(card, indent=1).replace("NaN", "null"))
    np.savez_compressed(OUT / "agg_backtest.npz", truth=truth, origins=np.array(origins),
                        **{f"fc_{m}": f for m, f in fc.items()})
    print(f"\nSkill vs 'nothing changes' (mean over {len(tg)} indicators), origins {origins[0]}-{origins[-1]}")
    print(f"{'model':32s} " + " ".join(f"{F.H_LABEL[h]:>14s}" for h in F.H))
    for lvl in ("country", "region", "world"):
        print(f"-- {lvl}")
        for m, v in card["models"].items():
            if v[lvl] is not None:
                print(f"{v['name']:32s} " + " ".join(f"{x:14.3f}" for x in v[lvl]))
    if card["ablation"]:
        print("-- ablation (origins %s)" % card["ablation"]["origins"])
        for r in card["ablation"]["rows"]:
            print(f"{r['name']:32s} " + " ".join(f"{x:14.3f}" for x in r["skill"]))
        print("   helped most:", card["ablation"]["helped"], " hurt most:", card["ablation"]["hurt"])
    for key, res in card["imf"].items():
        print(f"-- vs IMF: {key}")
        for h, r in res.items():
            print(f"   h={h} n={r['n']} " + " ".join(f"{m}={r['skill'][m]:.3f}" for m in r["skill"]))
    return card
