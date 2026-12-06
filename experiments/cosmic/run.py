"""Run every signal on every leg it may use, over 2022 to now, then the random-calendar luck filter.

    python -m experiments.cosmic.run    # writes results/strategies_window.csv, summary_window.json, luck_best_t_window.npy
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import bench, data, features, strategies

OUT = Path(__file__).resolve().parent / "results"
OUT.mkdir(exist_ok=True)
LEGS_FOR = {"c": ["cc", "on", "id"], "k": ["cc", "on", "id"], "o": ["id"]}
LEG_NAME = {"cc": "all day", "on": "night", "id": "day"}


def main(window=data.WINDOW, tag="window"):
    t0 = time.time()
    m = data.market().loc[window]
    F = features.build().reindex(m.index)
    X = bench.legs(m)
    rf = bench.cash_rate(m)
    qqq = bench.simulate(m, np.ones(len(m)), np.ones(len(m)))
    base = bench.metrics(qqq, rf)
    night = bench.metrics(bench.simulate(m, np.ones(len(m)), np.zeros(len(m))), rf)
    day = bench.metrics(bench.simulate(m, np.zeros(len(m)), np.ones(len(m))), rf)

    rows, mats = [], {"cc": [], "on": [], "id": []}
    for sig in strategies.catalog(F):
        s = sig.s.reindex(m.index)
        s = s.fillna(s.mean())
        n_in = int((s > 0.5).sum())
        if n_in < 5 or len(s) - n_in < 5 or s.std() == 0:
            continue
        for leg in LEGS_FOR[sig.avail]:
            rows.append({"name": sig.name, "family": sig.family, "theory": sig.theory, "avail": sig.avail,
                         "leg": leg, "share_in": float(s.mean())})
            mats[leg].append(s.to_numpy())
    res = pd.DataFrame(rows)
    groups = {leg: np.vstack(v) for leg, v in mats.items() if v}
    order = {leg: np.where(res.leg == leg)[0] for leg in groups}

    tstat = np.zeros(len(res))
    alpha = np.zeros(len(res))
    for leg, S in groups.items():
        t, a, b = bench.alpha_t(S, X[leg])
        tstat[order[leg]] = t
        alpha[order[leg]] = a
    res["t"] = tstat
    res["abs_t"] = np.abs(tstat)
    res["alpha_ann"] = alpha * bench.YEAR

    # the luck filter: every circular slide of the market against all calendars at once
    shifts, best, each = bench.shift_test(groups, X)
    res["p_family"] = [(best >= at).mean() for at in res.abs_t]
    p_single = np.zeros(len(res))
    for leg in groups:
        e = each[leg]
        p_single[order[leg]] = (e >= res.abs_t.to_numpy()[order[leg]][None, :]).mean(axis=0)
    res["p_single"] = p_single

    # trade the favoured direction
    for variant in ("inout", "tilt", "x2"):
        tot, sh, dd = [], [], []
        for i, r in res.iterrows():
            s = groups[r.leg][np.where(order[r.leg] == i)[0][0]]
            s = s if r.t >= 0 else 1 - s
            w_on, w_id = bench.weights(s, r.leg, variant)
            mt = bench.metrics(bench.simulate(m, w_on, w_id), rf)
            tot.append(mt["total"]); sh.append(mt["sharpe"]); dd.append(mt["maxdd"])
        res[f"total_{variant}"] = tot
        res[f"sharpe_{variant}"] = sh
        res[f"maxdd_{variant}"] = dd
    res["direction"] = np.where(res.t >= 0, "as stated", "opposite")
    res["best_total"] = res[["total_inout", "total_tilt", "total_x2"]].max(axis=1)
    res["best_sharpe"] = res[["sharpe_inout", "sharpe_tilt", "sharpe_x2"]].max(axis=1)
    res["beats_raw"] = res.best_total > base["total"]
    res["beats_sharpe"] = res.best_sharpe > base["sharpe"]
    res["leg_name"] = res.leg.map(LEG_NAME)
    res = res.sort_values("abs_t", ascending=False).reset_index(drop=True)
    res.to_csv(OUT / f"strategies_{tag}.csv", index=False)

    summary = {
        "window": [str(m.index[0].date()), str(m.index[-1].date())], "sessions": len(m),
        "n_signals": int(res.name.nunique()), "n_strategies": len(res), "n_shifts": len(shifts),
        "qqq": base, "night_only": night, "day_only": day,
        "luck_best_t_median": float(np.median(best)), "luck_best_t_95": float(np.quantile(best, 0.95)),
        "beats_raw": int(res.beats_raw.sum()), "beats_sharpe": int(res.beats_sharpe.sum()),
        "beats_both": int((res.beats_raw & res.beats_sharpe).sum()),
        "single_p_below_5pct": int((res.p_single < 0.05).sum()),
        "family_p_below_5pct": int((res.p_family < 0.05).sum()),
        "family_p_below_10pct": int((res.p_family < 0.10).sum()),
        "seconds": round(time.time() - t0, 1),
    }
    np.save(OUT / f"luck_best_t_{tag}.npy", best)
    (OUT / f"summary_{tag}.json").write_text(json.dumps(summary, indent=2, default=float))
    return res, summary


if __name__ == "__main__":
    res, summary = main()
    print(json.dumps(summary, indent=2, default=float))
    cols = ["name", "leg_name", "direction", "share_in", "t", "p_single", "p_family", "best_total", "best_sharpe"]
    print(res[cols].head(25).to_string())
