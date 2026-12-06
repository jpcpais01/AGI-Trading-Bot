"""Stress tests for the survivors: year by year, without the extreme days, other lookbacks, fees, and older history.

    python -m experiments.cosmic.stress
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import bench, data, features

M = data.market()
F = features.build()


def trends_signal(levels: pd.Series, n: int) -> pd.Series:
    """1 = in: searches did NOT rise vs the mean of the previous n weeks (week known the Sunday after it ends)."""
    known = levels.copy()
    known.index = levels.index + pd.Timedelta(days=7)
    d = known - known.shift(1).rolling(n).mean()
    prv = pd.Series(M.index.to_series().shift(1).values, index=M.index)
    v = d.reindex(prv.dropna().values, method="ffill")
    s = pd.Series((v.values <= 0).astype(float), index=prv.dropna().index).where(~np.isnan(v.values))
    return s.reindex(M.index)


def evaluate(s: pd.Series, window, leg="cc", cost=bench.COST, label=""):
    m = M.loc[window]
    s = s.reindex(m.index)
    s = s.fillna(s.mean())
    X = bench.legs(m)
    t, a, _ = bench.alpha_t(s.to_numpy()[None, :], X[leg])
    rf = bench.cash_rate(m)
    out = {"label": label, "sessions": len(m), "share_in": s.mean(), "t": t[0], "alpha_ann": a[0] * bench.YEAR}
    for variant in ("inout", "x2"):
        w_on, w_id = bench.weights(s.to_numpy(), leg, variant)
        mt = bench.metrics(bench.simulate(m, w_on, w_id, cost), rf)
        out[f"{variant}_total"] = mt["total"]
        out[f"{variant}_sharpe"] = mt["sharpe"]
        out[f"{variant}_maxdd"] = mt["maxdd"]
    q = bench.metrics(bench.simulate(m, np.ones(len(m)), np.ones(len(m)), cost), rf)
    out["qqq_total"], out["qqq_sharpe"], out["qqq_maxdd"] = q["total"], q["sharpe"], q["maxdd"]
    out["switches_per_year"] = float(np.abs(np.diff(s.round().to_numpy())).sum() / (len(m) / 252))
    return out


def by_year(s, years, leg="cc"):
    return pd.DataFrame([evaluate(s, slice(f"{y}-01-01", f"{y}-12-31"), leg, label=str(y)) for y in years])


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    tr = pd.read_csv(data.CACHE / "trends_us.csv", index_col="week", parse_dates=True)["mercury retrograde"]
    W = data.WINDOW
    s6 = trends_signal(tr, 6)
    cols = ["label", "share_in", "t", "inout_total", "inout_sharpe", "x2_total", "x2_sharpe", "qqq_total", "qqq_sharpe"]
    print("Mercury-retrograde searches, 6-week base, all day: by year")
    print(by_year(s6, range(2022, 2027))[cols].round(3).to_string())
    print("\nlookbacks (weeks):")
    print(pd.DataFrame([evaluate(trends_signal(tr, n), W, label=f"{n}w") for n in (1, 2, 3, 4, 5, 6, 8, 10, 12, 16)])[cols + ["switches_per_year"]].round(3).to_string())
    print("\nfees per side:")
    print(pd.DataFrame([evaluate(s6, W, cost=c, label=f"{c * 1e4:.1f}bp") for c in (0.0, 0.5e-4, 2e-4, 5e-4, 10e-4)])[cols].round(3).to_string())
    # without the most extreme sessions
    m = M.loc[W]
    for k in (5, 10, 20):
        worst = m.r_cc.nsmallest(k).index
        best = m.r_cc.nlargest(k).index
        keep = m.index.difference(worst.union(best))
        r = evaluate(s6.loc[keep], keep, label=f"drop {k} best+{k} worst days")
        print(r["label"], "t=%.2f" % r["t"], "share_in on dropped worst days: %.2f" % s6.loc[worst].mean())
    print("\nastronomical Mercury retrograde + shadow, all day:")
    astro = (1 - F.c_retro_mercury_shadow).astype(float)
    print(by_year(astro, range(2022, 2027))[cols].round(3).to_string())
    print("\n...and in older history (1999-2021):")
    print(pd.DataFrame([evaluate(astro, data.PAST, label="1999-2021"),
                        evaluate(astro, slice("1999-01-01", "2010-12-31"), label="1999-2010"),
                        evaluate(astro, slice("2011-01-01", "2021-12-31"), label="2011-2021")])[cols].round(3).to_string())
