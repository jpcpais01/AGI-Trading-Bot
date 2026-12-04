"""The compact set of numbers the results page embeds (every figure on the page comes from here).

Reads WORKDIR/page_data.json, results.json and bets.parquet (and crowd_search.json, when crowd_search.py has run)
and writes OUT.json (a few tens of kB).

Usage: python -I page_numbers.py WORKDIR OUT.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

CUTOFF_TRAIN_DAY = 20300       # 2025-07-31


def day_str(d) -> str:
    return pd.Timestamp(int(d) * 86400, unit="s").strftime("%Y-%m-%d")


def roi_ci(x: pd.DataFrame, seed: int = 3, n: int = 2000) -> dict:
    """Return per $1 on every bet with a value (still-open ones at their last mark), 95% CI resampled by unit;
    win rate and price on the resolved bets."""
    v, r = x[x.pnl.notna()], x[x.resolved]
    if len(v) == 0:
        return {"n": 0}
    g = v.groupby("unit").agg(pl=("pnl", "sum"), k=("pnl", "size"))
    pl, k = g.pl.to_numpy(), g.k.to_numpy()
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n):
        i = rng.integers(0, len(g), len(g))
        bs.append(pl[i].sum() / k[i].sum())
    return {"n": int(len(v)), "open": int(len(v) - len(r)), "units": int(len(g)),
            "win": round(float(r.win.mean()), 4) if len(r) else None, "price": round(float(r.p.mean()), 4) if len(r) else None,
            "roi": round(float(v.pnl.mean()), 4), "lo": round(float(np.percentile(bs, 2.5)), 4),
            "hi": round(float(np.percentile(bs, 97.5)), 4)}


def thin(dates: list, vals: list) -> tuple[list, list]:
    """Weekly closes: the last mark of each ISO week (plus the first and the last mark)."""
    wk = pd.to_datetime(pd.Series(dates)).dt.strftime("%G-%V")
    idx = sorted({0, len(dates) - 1} | set(wk.groupby(wk).tail(1).index.tolist()))
    return [dates[i] for i in idx], [round(vals[i], 2) for i in idx]


def main() -> int:
    w, out = Path(sys.argv[1]), Path(sys.argv[2])
    pd_ = json.loads((w / "page_data.json").read_text())
    res = json.loads((w / "results.json").read_text())
    b = pd.read_parquet(w / "bets.parquet")
    b["resolved"] = b.resolved.astype(bool)
    o: dict = {"data": pd_["data"], "tail": pd_["tail"], "probe": pd_.get("probe")}

    # the $100 accounts
    o["curves"] = {}
    for k in ("fav_sq/join", "favorite/join", "haiku/join", "rule_no/join", "anti/join",
              "haiku/t30", "haiku/t7", "haiku/t1", "haiku/daily", "fav_sq/t30", "fav_sq/t7", "fav_sq/t1", "fav_sq/daily"):
        c = pd_["curves"][k]
        d, e = thin(c["date"], c["equity"])
        o["curves"][k] = {"d": d, "e": e}

    # every line: per-bet numbers
    o["lines"] = {}
    for k, r in res.items():
        s = r["summary"]
        o["lines"][k] = {key: (round(v, 4) if isinstance(v, float) else v) for key, v in s.items()
                         if key in ("bets", "resolved", "win_rate", "avg_price", "roi", "roi_ci", "acct_end", "max_dd",
                                    "avg_hold_days", "ann_return_on_capital", "avg_cost_cents")}
        for cm in ("x0", "x2"):
            if f"summary_cost_{cm}" in r:
                o["lines"][k][f"roi_{cm}"] = round(r[f"summary_cost_{cm}"]["roi"], 4)

    # entry rule x which side the crowd favoured (blind nothing, split by its fill price)
    o["entry"] = {}
    for rule in ("join", "t30", "t7", "t1", "daily"):
        x = b[(b.strategy == "haiku") & (b.rule == rule)]
        o["entry"][rule] = {"all": roi_ci(x), "fav": roi_ci(x[x.p >= 0.5]), "dog": roi_ci(x[x.p < 0.5]),
                            "crowd": roi_ci(b[(b.strategy == "fav_sq") & (b.rule == rule)])}

    # price bands at join: the nothing side vs any favourite at the same price
    bands = [(0, .2, "under 20c"), (.2, .5, "20-50c"), (.5, .8, "50-80c"), (.8, .95, "80-95c"), (.95, 1.01, "95c+")]
    o["bands"] = []
    for lo, hi, lab in bands:
        x = b[(b.strategy == "haiku") & (b.rule == "join") & (b.p >= lo) & (b.p < hi)]
        f = b[(b.strategy == "favorite") & (b.rule == "join") & (b.p >= lo) & (b.p < hi)]
        o["bands"].append({"band": lab, "nothing": roi_ci(x), "favorite": roi_ci(f)})

    # before and after Haiku's training data ends: "before" = markets scheduled to end before the cutoff (not the
    # ones that closed before it, which over-picks long-dated markets where something happened early)
    wf = pd_["walk_forward"]["haiku/daily"]
    o["walk"] = {"band": wf["band"], "train_roi": round(wf["train_roi"], 4), "train_n": wf["train_n"],
                 "test": {k: wf["test_band"][k] for k in ("n", "units", "win", "price", "roi", "roi_ci")}}
    j = b[(b.strategy == "haiku") & (b.rule == "join") & (b.p < 0.5)]
    o["dog_join"] = {"old": roi_ci(j[j.end_day < CUTOFF_TRAIN_DAY]), "new": roi_ci(j[j.day > CUTOFF_TRAIN_DAY])}
    j = b[(b.strategy == "fav_sq") & (b.rule == "join")]
    o["crowd_join"] = {"old": roi_ci(j[j.end_day < CUTOFF_TRAIN_DAY]), "new": roi_ci(j[j.day > CUTOFF_TRAIN_DAY])}
    o["crowd_years"] = [{"year": int(y), **roi_ci(g)} for y, g in
                        j.assign(year=pd.to_datetime(j.day * 86400, unit="s").dt.year).groupby("year") if len(g) > 20]

    # when to enter: days to the scheduled end, before and after the cutoff (blind nothing, daily entries)
    x = b[(b.strategy == "haiku") & (b.rule == "daily")].copy()
    x["te"] = x.end_day - x.day
    o["to_end"] = []
    for lo, hi, lab in [(0, 8, "last week"), (8, 31, "1-4 weeks"), (31, 91, "1-3 months"), (91, 10 ** 6, "3+ months")]:
        y = x[(x.te >= lo) & (x.te < hi)]
        o["to_end"].append({"bucket": lab, "old": roi_ci(y[y.end_day < CUTOFF_TRAIN_DAY]), "new": roi_ci(y[y.day > CUTOFF_TRAIN_DAY])})

    # labels: haiku vs the regex, and the decision (Fed-style) markets
    u = pd.read_json(w / "labels/units.jsonl", lines=True)
    r = pd.read_json(w / "labels/labels_rules.jsonl", lines=True)
    h = pd.read_json(w / "labels/labels_haiku.jsonl", lines=True).drop_duplicates("unit", keep="last")
    m = u.merge(r, on="unit").merge(h, on="unit")
    m = m[m.kind.isin(["deadline", "persistence", "decision"]) & m.nothing.notna() & m.rule_sq.notna()]
    dis = m[m.nothing != m.rule_sq]
    o["labels"] = {"compared": int(len(m)), "agree": round(float((m.nothing == m.rule_sq).mean()), 4),
                   "examples": [{"q": q, "haiku": a, "regex": c} for q, a, c in
                                dis[["question", "nothing", "rule_sq"]].drop_duplicates("question").head(6).itertuples(index=False)],
                   "kinds": h.kind.value_counts().to_dict()}
    o["decision"] = {"nothing": roi_ci(b[(b.strategy == "haiku") & (b.rule == "join") & (b.kind == "decision")]),
                     "crowd": roi_ci(b[(b.strategy == "fav_sq") & (b.rule == "join") & (b.kind == "decision")])}

    # the quakes: every market where the nothing side lost after trading at 90c or more (daily line, its top price)
    q = b[(b.strategy == "haiku") & (b.rule == "daily") & b.resolved & (b.payout.sub(0.5).abs() > 1e-9)]
    top = q.sort_values("p", ascending=False).drop_duplicates("unit")
    lost = top[(top.win == 0) & (top.p >= 0.9)].sort_values("day")
    o["quakes"] = [{"q": r.question, "side": r.side, "p": round(float(r.p), 3), "in": day_str(r.day),
                    "out": day_str(r.close_day)} for r in lost.itertuples()]
    o["quake_base"] = {"units": int(len(top)), "at90": int((top.p >= 0.9).sum()), "lost90": int(len(lost))}

    # the rule it led to and its best version (crowd_search.py), when that has been run
    cs = w / "crowd_search.json"
    if cs.exists():
        s = json.loads(cs.read_text())
        r4 = lambda x: None if x is None else round(float(x), 4)
        wf = s["walk_forward"]
        run = lambda m: {"end": round(m["end"], 2), "dd": r4(m["max_dd"]), "cagr": r4(m["cagr"])}
        o["search"] = {
            "steps": [{"label": x["label"], "n": x["n"], "lost": x["lost"], "roi": r4(x["roi"]), "lo": r4(x["lo"]),
                       "hi": r4(x["hi"]), "years": {y: v[0] for y, v in x["years"].items()}} for x in s["map"]["steps_fav_sq"]],
            "walk": {k: {"picks": r4(wf["every setting"][k]["picks"]["roi"]), "rule": r4(wf["every setting"][k]["rule"]["roi"])}
                     for k in ("money", "per_trade", "per_day")},
            "menu": {"picks": r4(wf["small menu"]["money"]["picks"]["roi"]), "rule": r4(wf["small menu"]["money"]["rule"]["roi"])},
            "runs": {"picks": run(wf["every setting"]["money_runs"]["picks"]), "rule": run(wf["every setting"]["money_runs"]["rule"]),
                     "menu": run(wf["small menu"]["money_runs"]["picks"])},
            "hindsight": [f["oracle"]["pick"] for f in wf["every setting"]["money"]["folds"]],
            "versions": {k: {"n": x["n"], "roi": r4(x["roi"]), "late": r4(x["late"]), "x2": r4(x["cost_x2"]), "lost": x["lost"],
                             "hold": round(x["hold"], 1), "per_month": r4(x["bets_month"]),
                             "years": {y: v[0] for y, v in x["years"].items()},
                             "money": {st: run(m) for st, m in x["money"].items()}}
                         for k, x in s["finalists"].items()},
        }
    out.write_text(json.dumps(o, separators=(",", ":")))
    print(f"wrote {out} ({out.stat().st_size / 1e3:.0f} kB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
