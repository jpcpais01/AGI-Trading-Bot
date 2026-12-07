"""Round 2: run Claude's own uncommon cosmic ideas over 2022 to now, with the same random-calendar luck filter, twice:
among round 2's strategies alone, and pooled with round 1's 975 (the honest bar: everything tried so far). Then the
older years (1999-2021, where the data reach back), which picked nothing.

    python -m experiments.cosmic.run2       # writes results/strategies_round2.csv and results/summary_round2.json
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import bench, data, features, features2, strategies, strategies2

OUT = Path(__file__).resolve().parent / "results"
LEGS_FOR = {"c": ["cc", "on", "id"], "k": ["cc", "on", "id"], "o": ["id"]}
LEG_NAME = {"cc": "all day", "on": "night", "id": "day"}


def matrices(signals, m):
    rows, mats = [], {"cc": [], "on": [], "id": []}
    for sig in signals:
        s = sig.s.reindex(m.index)
        if s.notna().sum() < 50:
            continue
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
    return res, groups, order


def tstats(res, groups, order, X):
    t = np.zeros(len(res))
    for leg, S in groups.items():
        t[order[leg]] = bench.alpha_t(S, X[leg])[0]
    return t


def main():
    t0 = time.time()
    M = data.market()
    m = M.loc[data.WINDOW]
    F = features.build()
    G = features2.build()
    X = bench.legs(m)
    rf = bench.cash_rate(m)
    base = bench.metrics(bench.simulate(m, np.ones(len(m)), np.ones(len(m))), rf)

    new = strategies2.catalog2(G.reindex(M.index))
    old = strategies.catalog(F.reindex(M.index))
    res, groups, order = matrices(new, m)
    res_old, groups_old, order_old = matrices(old, m)
    res["t"] = tstats(res, groups, order, X)
    res["abs_t"] = res.t.abs()

    # luck filter: round 2 alone, and pooled with round 1
    shifts, best_new, each_new = bench.shift_test(groups, X)
    pooled = {leg: np.vstack([groups[leg], groups_old[leg]]) if leg in groups_old else groups[leg] for leg in groups}
    _, best_all, _ = bench.shift_test(pooled, X)
    res["p_family_round2"] = [(best_new >= a).mean() for a in res.abs_t]
    res["p_family_all"] = [(best_all >= a).mean() for a in res.abs_t]
    p_single = np.zeros(len(res))
    for leg in groups:
        p_single[order[leg]] = (each_new[leg] >= res.abs_t.to_numpy()[order[leg]][None, :]).mean(axis=0)
    res["p_single"] = p_single

    # trade the favoured direction, 2022 to now
    for variant in ("inout", "tilt", "x2"):
        tot, sh, dd = [], [], []
        for i, r in res.iterrows():
            s = groups[r.leg][np.where(order[r.leg] == i)[0][0]]
            s = s if r.t >= 0 else 1 - s
            w_on, w_id = bench.weights(s, r.leg, variant)
            mt = bench.metrics(bench.simulate(m, w_on, w_id), rf)
            tot.append(mt["total"]); sh.append(mt["sharpe"]); dd.append(mt["maxdd"])
        res[f"total_{variant}"], res[f"sharpe_{variant}"], res[f"maxdd_{variant}"] = tot, sh, dd
    res["direction"] = np.where(res.t >= 0, "as stated", "opposite")

    # the older years, 1999-2021: same rule, same direction (t > 0 = it held up)
    mp = M.loc[data.PAST]
    Xp = bench.legs(mp)
    sig_by_name = {s.name: s for s in new}
    old_t, old_n = [], []
    for _, r in res.iterrows():
        s = sig_by_name[r["name"]].s.reindex(mp.index)
        n = int(s.notna().sum())
        if n < 750:
            old_t.append(np.nan); old_n.append(n); continue
        s = s.fillna(s.mean()).to_numpy()
        tt = bench.alpha_t(s[None, :], Xp[r.leg])[0][0]
        old_t.append(tt * np.sign(r.t)); old_n.append(n)
    res["t_1999_2021_same_way"] = old_t
    res["sessions_1999_2021"] = old_n
    res["leg_name"] = res.leg.map(LEG_NAME)
    res = res.sort_values("abs_t", ascending=False).reset_index(drop=True)
    OUT.mkdir(exist_ok=True)
    res.to_csv(OUT / "strategies_round2.csv", index=False)
    np.save(OUT / "luck_best_t_round2.npy", best_new)
    np.save(OUT / "luck_best_t_all.npy", best_all)
    summary = {
        "window": [str(m.index[0].date()), str(m.index[-1].date())], "n_signals": int(res.name.nunique()),
        "n_strategies": len(res), "n_strategies_pooled": len(res) + len(res_old), "n_shifts": len(shifts),
        "qqq": base,
        "luck_round2_median": float(np.median(best_new)), "luck_round2_95": float(np.quantile(best_new, 0.95)),
        "luck_all_median": float(np.median(best_all)), "luck_all_95": float(np.quantile(best_all, 0.95)),
        "family_round2_p_below_5pct": int((res.p_family_round2 < 0.05).sum()),
        "family_all_p_below_5pct": int((res.p_family_all < 0.05).sum()),
        "single_p_below_5pct": int((res.p_single < 0.05).sum()),
        "seconds": round(time.time() - t0, 1),
    }
    (OUT / "summary_round2.json").write_text(json.dumps(summary, indent=2, default=float))
    return res, summary


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 70)
    res, summary = main()
    print(json.dumps(summary, indent=2, default=float))
    cols = ["name", "leg_name", "direction", "share_in", "t", "p_single", "p_family_round2", "p_family_all",
            "total_inout", "sharpe_inout", "maxdd_inout", "t_1999_2021_same_way"]
    print(res[cols].head(40).round(3).to_string())
