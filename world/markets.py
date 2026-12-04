"""Head 2: invest in the countries the world model says will improve most, with no hindsight.

The test was written down before it was run: world/MARKETS_PLAN.md. In short: each December of T+1 the world
model's backtest forecast (made from what was published by then) ranks the countries; buy the top third of their
stock markets (S&P Global Equity Indices, US dollars, World Bank CM.MKT.INDX.ZG) for the year T+2, against holding
every country. Four signals; the first ("better world") is the main one.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import catalog
from .backtest import OUT, prepare
from .forecast import dimension_scores, total_score
from .score import load_preds

RET_FILE = Path(__file__).parent / "data" / "equity_returns.csv"
WB = ("https://api.worldbank.org/v2/country/all/indicator/CM.MKT.INDX.ZG"
      "?format=json&per_page=20000&date=1990:2030")
SIGNALS = {
    "better": "Better world: the forecast rise in the country's score over the next 3 years",
    "growth1": "Growth, next year: forecast growth of income per person",
    "growth3": "Growth, next 3 years: forecast growth of income per person",
    "naive": "Naive rival: last year's actual growth of income per person",
}
MAIN = "better"
FIRST_ORIGIN, LAST_ORIGIN = 1995, 2023          # investment years 1997-2025
PAGE = OUT / "markets"                           # the results page's data files
SHORT = {"better": "Better world", "growth1": "Growth next year", "growth3": "Growth next 3 years",
         "naive": "Last year's growth"}
PLAIN = {"Egypt, Arab Rep.": "Egypt", "Korea, Rep.": "South Korea", "Hong Kong SAR, China": "Hong Kong",
         "Russian Federation": "Russia", "Slovak Republic": "Slovakia", "Venezuela, RB": "Venezuela",
         "Viet Nam": "Vietnam", "Turkiye": "Türkiye", "Cote d'Ivoire": "Côte d'Ivoire"}


def returns(refresh: bool = False) -> pd.DataFrame:
    """Yearly USD price change of each country's stock market (S&P Global Equity Indices), in %."""
    if RET_FILE.exists() and not refresh:
        return pd.read_csv(RET_FILE)
    import requests
    d = requests.get(WB, timeout=90).json()
    rows = [(r["countryiso3code"], int(r["date"]), float(r["value"])) for r in d[1]
            if r["value"] is not None and r["countryiso3code"]]
    df = pd.DataFrame(rows, columns=["iso3", "year", "ret_pct"]).sort_values(["iso3", "year"])
    df.to_csv(RET_FILE, index=False)
    return df


def _score_change(D, base: np.ndarray, p_from: np.ndarray, p_to: np.ndarray) -> float:
    """Change in the overall score (equal weights) between two forecast horizons, on the same indicators."""
    lv_a, lv_b = {}, {}
    for key in catalog.SCORED:
        k = D.keys.index(key)
        if np.isfinite(base[k]) and np.isfinite(p_from[k]) and np.isfinite(p_to[k]):
            lv_a[key] = float(catalog.inv(key, base[k] + p_from[k]))
            lv_b[key] = float(catalog.inv(key, base[k] + p_to[k]))
    if len(lv_a) < 8:
        return np.nan
    return total_score(dimension_scores(lv_b)) - total_score(dimension_scores(lv_a))


def signals(D, R, P) -> pd.DataFrame:
    """One row per (country, origin): the four signals, as known in December of T+1."""
    kg = D.keys.index("gdp_pc")
    jd1 = R.names.index("d1:gdp_pc")
    out = []
    for i in np.where((R.T >= FIRST_ORIGIN) & (R.T <= LAST_ORIGIN))[0]:
        p = P[i]
        if not np.isfinite(p).any():
            continue
        out.append({"iso3": D.ents[R.ent[i]], "T": int(R.T[i]),
                    "better": _score_change(D, R.base[i], p[0], p[2]),
                    "growth1": float(p[1, kg] - p[0, kg]),
                    "growth3": float(p[2, kg] - p[0, kg]),
                    "naive": float(R.X[i, jd1])})
    return pd.DataFrame(out)


def backtest(sig: pd.DataFrame, ret: pd.DataFrame) -> dict:
    """Each year: top third vs every country vs bottom third, equal weights."""
    from scipy.stats import t as student_t
    r = ret.set_index(["iso3", "year"])["ret_pct"]
    res = {}
    for s in SIGNALS:
        years = []
        for T, g in sig.groupby("T"):
            Y = T + 2
            g = g.assign(ret=[r.get((c, Y), np.nan) for c in g.iso3]).dropna(subset=[s, "ret"])
            if len(g) < 15:
                continue
            g = g.sort_values(s, ascending=False)
            q = len(g) // 3
            years.append({"year": int(Y), "n": int(len(g)), "top": float(g.ret.iloc[:q].mean()),
                          "all": float(g.ret.mean()), "bottom": float(g.ret.iloc[-q:].mean()),
                          "picks": list(g.iso3.iloc[:q])})
        ex = np.array([y["top"] - y["all"] for y in years])
        sp = np.array([y["top"] - y["bottom"] for y in years])
        n = len(ex)
        se = float(ex.std(ddof=1) / np.sqrt(n)) if n > 2 else np.nan
        tq = float(student_t.ppf(0.975, n - 1)) if n > 2 else np.nan
        grow = lambda col: float(100 * np.prod([1 + y[col] / 100 for y in years]))
        res[s] = {
            "label": SIGNALS[s], "years": years, "n_years": n,
            "first": years[0]["year"] if years else None, "last": years[-1]["year"] if years else None,
            "avg_top": float(np.mean([y["top"] for y in years])), "avg_all": float(np.mean([y["all"] for y in years])),
            "avg_bottom": float(np.mean([y["bottom"] for y in years])),
            "excess": float(ex.mean()), "excess_t": float(ex.mean() / se) if n > 2 else np.nan,
            "excess_lo": float(ex.mean() - tq * se), "excess_hi": float(ex.mean() + tq * se),   # 95% range
            "edge_needed": 2 * se,      # the average edge that would have reached t = 2, given how much years vary
            "excess_median": float(np.median(ex)), "hit": float((ex > 0).mean()), "won_years": int((ex > 0).sum()),
            "spread": float(sp.mean()), "spread_t": float(sp.mean() / (sp.std(ddof=1) / np.sqrt(n))) if n > 2 else np.nan,
            "grow_top": grow("top"), "grow_all": grow("all"), "grow_bottom": grow("bottom"),
            "works": bool(n > 2 and ex.mean() / (ex.std(ddof=1) / np.sqrt(n)) > 2 and (ex > 0).mean() >= 0.6),
        }
    return res


def picks_now(D) -> dict:
    """What the main signal would buy for the coming year, from today's forecast (if it has been made)."""
    import pickle
    from .forecast import FIT, NOW
    if not FIT.exists():
        return {}
    _, fp = pickle.load(open(FIT, "rb"))
    _, R = prepare()
    m = R.T == NOW
    P = 0.5 * (fp["gbm"] + fp["latent"])
    rows = np.where(m)[0]
    vals = [(D.ents[R.ent[i]], _score_change(D, R.base[i], P[j, 0], P[j, 2])) for j, i in enumerate(rows)]
    ret = returns()
    listed = set(ret[ret.year == ret.year.max()].iso3)
    vals = sorted([v for v in vals if np.isfinite(v[1]) and v[0] in listed], key=lambda v: -v[1])
    q = len(vals) // 3
    return {"year": NOW + 2, "top": [[c, round(v, 2)] for c, v in vals[:q]], "n": len(vals), "q": q,
            "ranked": [[c, round(v, 2)] for c, v in vals]}


def page_files(res: dict) -> Path:
    """The results page's data: three JSON files of {rows, meta}, numbers in the units the page shows."""
    here = Path(__file__)
    c = pd.read_csv(here.parent / "data" / "countries.csv")
    name = {i: PLAIN.get(n, n) for i, n in zip(c.iso3, c.name)}
    region = dict(zip(c.iso3, c.region))
    meta = [{"label": "world/markets.py", "value": here.read_text(), "type": "code", "lang": "python"},
            {"label": "Plan, written before the run", "value": (here.parent / "MARKETS_PLAN.md").read_text()},
            {"label": "Returns", "value": "World Bank CM.MKT.INDX.ZG: S&P Global Equity Indices, yearly price "
                                          "change in US dollars (world/data/equity_returns.csv)"},
            {"label": "Forecasts", "value": "The world model's rolling backtest, the average of the trees and the "
                                            "neural model; each year's made only from what was published by then"},
            {"label": "Run", "value": "python -m world markets", "type": "code", "lang": "bash"}]
    r2 = lambda x: round(float(x), 2)
    summary, yearly = [], []
    for s, v in res["signals"].items():
        summary.append({
            "signal": s, "name": SHORT[s], "label": v["label"], "main": "Yes" if s == res["main"] else "No",
            "first": v["first"], "last": v["last"], "years": v["n_years"],
            "picks_pct": r2(v["avg_top"]), "all_pct": r2(v["avg_all"]), "bottom_pct": r2(v["avg_bottom"]),
            "edge": r2(v["excess"]), "edge_lo": r2(v["excess_lo"]), "edge_hi": r2(v["excess_hi"]),
            "edge_t": r2(v["excess_t"]), "edge_median": r2(v["excess_median"]), "edge_needed": r2(v["edge_needed"]),
            "won_years": v["won_years"], "won_pct": round(100 * v["hit"], 1),
            "spread": r2(v["spread"]), "spread_t": r2(v["spread_t"]),
            "grow_picks": round(v["grow_top"]), "grow_all": round(v["grow_all"]), "grow_bottom": round(v["grow_bottom"]),
            "passes": "Yes" if v["works"] else "No"})
        g = {"top": 100.0, "all": 100.0, "bottom": 100.0}
        for y in v["years"]:
            for k in g:
                g[k] *= 1 + y[k] / 100
            yearly.append({
                "signal": s, "year": y["year"], "countries": y["n"],
                "picks_pct": r2(y["top"]), "all_pct": r2(y["all"]), "bottom_pct": r2(y["bottom"]),
                "edge": r2(y["top"] - y["all"]), "won": "Yes" if y["top"] > y["all"] else "No",
                "grow_picks": round(g["top"], 1), "grow_all": round(g["all"], 1), "grow_bottom": round(g["bottom"], 1),
                "bought": ", ".join(name.get(x, x) for x in y["picks"])})
    now = res["now"]
    picks = [{"rank": i + 1, "iso3": x, "country": name.get(x, x), "region": region.get(x, ""),
              "score_rise": round(float(v), 2), "bought": "Yes" if i < now["q"] else "No",
              "year": now["year"], "from_year": now["year"] - 1, "to_year": now["year"] + 2}
             for i, (x, v) in enumerate(now.get("ranked", []))]
    PAGE.mkdir(parents=True, exist_ok=True)
    for f, rows in (("summary", summary), ("yearly", yearly), ("picks", picks)):
        (PAGE / f"{f}.json").write_text(json.dumps({"rows": rows, "meta": meta}, ensure_ascii=False,
                                                   allow_nan=False, indent=1))
    return PAGE


def run(refresh: bool = False) -> dict:
    D, R = prepare()
    preds = load_preds(R)
    P = preds["blend"]
    sig = signals(D, R, P)
    ret = returns(refresh)
    res = {"plan": "world/MARKETS_PLAN.md", "main": MAIN, "signals": backtest(sig, ret), "now": picks_now(D),
           "names": dict(zip(D.ents, [str(x) for x in D.names])) if hasattr(D, "names") else {}}
    (OUT / "markets.json").write_text(json.dumps(res, indent=1, default=float))
    for s, v in res["signals"].items():
        print(f"{s:8s} {v['first']}-{v['last']} top {v['avg_top']:+6.1f}%  all {v['avg_all']:+6.1f}%  bottom "
              f"{v['avg_bottom']:+6.1f}%  excess {v['excess']:+5.1f} (t {v['excess_t']:+.2f}, median {v['excess_median']:+.1f}, "
              f"won {v['hit']:.0%})  spread {v['spread']:+5.1f} (t {v['spread_t']:+.2f})  $100 -> {v['grow_top']:,.0f} vs "
              f"{v['grow_all']:,.0f}  works: {v['works']}")
    print(f"page data: {page_files(res)}")
    return res
