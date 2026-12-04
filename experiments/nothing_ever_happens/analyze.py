"""Turn the backtest's bets into the numbers the results page shows (page_data.json).

Reads WORKDIR/results.json and WORKDIR/bets.parquet (backtest.py), WORKDIR/labels/probe.jsonl (label.py probe)
and the universe, and writes one JSON file with: the table of every strategy and entry rule, the $100 account
curves, edge by entry price (the nothing side vs the favorite at the same price), edge by days to the scheduled
end, by entry year, by question kind, by resolution period around Haiku's training cutoff, the biggest
blowups, and the leakage probe.

Usage: python -I analyze.py WORKDIR OUT.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

CUTOFF_TRAIN_DAY = 20300       # 2025-07-31
CUTOFF_RELIABLE_DAY = 20120    # 2025-02-01
RULE_LABEL = {"join": "the day it joins the top 100", "t30": "30 days before the end", "t7": "7 days before the end",
              "t1": "1 day before the end", "daily": "every day it is in the top 100"}


def day_str(d) -> str:
    return pd.Timestamp(int(d) * 86400, unit="s").strftime("%Y-%m-%d")


def clustered(x: pd.DataFrame, seed: int = 3, n: int = 400) -> dict:
    """ROI with its 95% CI resampled by unit, on every bet with a value (still-open ones at their last mark);
    win rate, avg price and the edge (win - price) on the resolved ones."""
    v, r = x[x.pnl.notna()], x[x.resolved]
    if len(v) == 0:
        return {"n": 0}
    g = v.groupby("unit").agg(pl=("pnl", "sum"), k=("pnl", "size"))
    gr = r.groupby("unit").agg(w=("win", "sum"), p=("p", "sum"), kr=("win", "size")).reindex(g.index, fill_value=0)
    pl, k = g.pl.to_numpy(), g.k.to_numpy()
    w, p, kr = gr.w.to_numpy(), gr.p.to_numpy(), gr.kr.to_numpy()
    rng = np.random.default_rng(seed)
    roi_b, edge_b = [], []
    for _ in range(n):
        i = rng.integers(0, len(g), len(g))
        roi_b.append(pl[i].sum() / k[i].sum())
        if kr[i].sum():
            edge_b.append((w[i].sum() - p[i].sum()) / kr[i].sum())
    out = {"n": int(len(v)), "resolved": int(len(r)), "units": int(len(g)),
           "roi": float(v.pnl.mean()), "roi_ci": [float(np.percentile(roi_b, 2.5)), float(np.percentile(roi_b, 97.5))],
           "pnl": float(v.pnl.sum())}
    if len(r):
        out.update({"win": float(r.win.mean()), "price": float(r.p.mean()), "edge": float(r.win.mean() - r.p.mean()),
                    "edge_ci": [float(np.percentile(edge_b, 2.5)), float(np.percentile(edge_b, 97.5))] if edge_b else None})
    return out


def by_bucket(b: pd.DataFrame, col: str, edges: list[float], labels: list[str]) -> list[dict]:
    out = []
    for lo, hi, lab in zip(edges[:-1], edges[1:], labels):
        x = b[(b[col] >= lo) & (b[col] < hi)]
        r = clustered(x)
        if r.get("n", 0) >= 20:
            out.append({"bucket": lab, "lo": lo, "hi": hi, **r})
    return out


def main() -> int:
    w, out = Path(sys.argv[1]), Path(sys.argv[2])
    res = json.loads((w / "results.json").read_text())
    bets = pd.read_parquet(w / "bets.parquet")
    bets["resolved"] = bets.resolved.astype(bool)
    bets["void"] = bets.resolved & (bets.payout.sub(0.5).abs() < 1e-9)
    bets["year"] = pd.to_datetime(bets.day * 86400, unit="s").dt.year
    bets["to_end"] = bets.end_day - bets.day
    page: dict = {"generated": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC")}

    # ------------------------------------------------------------------ data
    con = duckdb.connect()
    uni = con.execute(f"SELECT count(DISTINCT market_id), min(day), max(day), count(*) FROM '{w}/universe100.parquet'").fetchall()[0]
    units = pd.read_json(w / "labels/units.jsonl", lines=True)
    hk = pd.read_json(w / "labels/labels_haiku.jsonl", lines=True).drop_duplicates("unit", keep="last")
    page["data"] = {"markets_in_universe": int(uni[0]), "first_day": day_str(uni[1]), "last_day": day_str(uni[2]),
                    "market_days": int(uni[3]), "units": int(len(units)),
                    "units_games_skipped": int((units.kind_pre == "contest").sum()),
                    "haiku_labelled": int(len(hk)), "haiku_kinds": hk.kind.value_counts().to_dict(),
                    "haiku_has_nothing": int(hk.nothing.notna().sum())}

    # ------------------------------------------------------------------ the table
    rows = []
    for key, r in res.items():
        parts = key.split("/")
        s = r["summary"]
        row = {"key": key, "strategy": parts[0], "rule": parts[1], "lag": len(parts) > 2, **s}
        for cm in ("x0", "x2"):
            if f"summary_cost_{cm}" in r:
                row[f"roi_cost_{cm}"] = r[f"summary_cost_{cm}"].get("roi")
        rows.append(row)
    page["table"] = rows

    # ------------------------------------------------------------------ curves ($100 account, 1% per bet)
    page["curves"] = {}
    for key, r in res.items():
        if "curve" in r:
            c = r["curve"]
            page["curves"][key] = {"date": [day_str(d) for d in c["day"]], "equity": c["equity"], "flat_pnl": c["flat_pnl"]}

    # ------------------------------------------------------------------ the seismograph: the flat book's daily swing
    page["seismo"] = {}
    for key, r in res.items():
        if "seismo" in r:
            z = r["seismo"]
            page["seismo"][key] = {"date": [day_str(t) for t in z["day"]], "chg": z["chg"],
                                   "top": {day_str(int(t)): v for t, v in z["top"].items()}}

    # ------------------------------------------------------------------ edge by entry price
    edges = [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95, .99, 1.0001]
    labs = ["0-10", "10-20", "20-30", "30-40", "40-50", "50-60", "60-70", "70-80", "80-90", "90-95", "95-99", "99+"]
    page["calibration"] = {}
    for s in ("haiku", "rule_sq", "rule_no", "favorite", "anti"):
        for rule in ("join", "daily"):
            b = bets[(bets.strategy == s) & (bets.rule == rule)]
            if len(b):
                page["calibration"][f"{s}/{rule}"] = by_bucket(b, "p", edges, labs)
    # the favorite at the same price, on every unit (not only the ones with a nothing outcome)
    bands = [0, .2, .5, .8, .95, 1.0001]
    blabs = ["under 20c", "20-50c", "50-80c", "80-95c", "95c+"]
    page["bands"] = {}
    for s in ("haiku", "rule_sq", "favorite"):
        for rule in ("join", "daily", "t7"):
            b = bets[(bets.strategy == s) & (bets.rule == rule)]
            if len(b):
                page["bands"][f"{s}/{rule}"] = by_bucket(b, "p", bands, blabs)

    # ------------------------------------------------------------------ when to enter: days to the scheduled end
    tedges = [0, 2, 8, 31, 91, 100000]
    tlabs = ["0-1 days", "2-7 days", "8-30 days", "31-90 days", "91+ days"]
    page["to_end"] = {}
    for s in ("haiku", "rule_sq", "favorite"):
        b = bets[(bets.strategy == s) & (bets.rule == "daily") & bets.to_end.notna()]
        if len(b):
            page["to_end"][s] = by_bucket(b, "to_end", tedges, tlabs)

    # ------------------------------------------------------------------ years, kinds, periods
    page["years"], page["kinds"], page["periods"] = {}, {}, {}
    for s in ("haiku", "rule_sq", "rule_no", "favorite", "fav_sq"):
        for rule in ("join", "daily", "t7"):
            b = bets[(bets.strategy == s) & (bets.rule == rule)]
            if not len(b):
                continue
            page["years"][f"{s}/{rule}"] = [{"year": int(y), **clustered(g)} for y, g in b.groupby("year")]
            if s in ("haiku", "fav_sq"):
                page["kinds"][f"{s}/{rule}"] = [{"kind": k, **clustered(g)} for k, g in b.groupby("kind")]
            cd = b.close_day.fillna(np.inf)            # still open: it resolves after the cutoff
            per = np.select([cd < CUTOFF_RELIABLE_DAY, cd <= CUTOFF_TRAIN_DAY, cd > CUTOFF_TRAIN_DAY],
                            ["resolved before Feb 2025", "resolved Feb-Jul 2025", "resolved after Jul 2025 or open"], "")
            page["periods"][f"{s}/{rule}"] = [{"period": p, **clustered(b[per == p])} for p in
                                              ("resolved before Feb 2025", "resolved Feb-Jul 2025", "resolved after Jul 2025 or open")]

    # ------------------------------------------------------------------ the underdog test: nothing priced under 50c
    page["underdog"] = {}
    for s in ("haiku", "rule_sq"):
        for rule in ("join", "daily", "t7"):
            b = bets[(bets.strategy == s) & (bets.rule == rule)]
            if len(b):
                page["underdog"][f"{s}/{rule}"] = {"under_50": clustered(b[b.p < 0.5]), "over_50": clustered(b[b.p >= 0.5])}

    # ------------------------------------------------------------------ blowups: something DID happen
    b = bets[(bets.strategy == "haiku") & (bets.rule == "daily") & bets.resolved & (bets.win == 0) & ~bets.void]
    worst = (b.sort_values("p", ascending=False).drop_duplicates("unit").head(25))
    page["blowups"] = [{"question": r.question, "event": r.unit_q if r.unit.startswith("E:") else None,
                        "side": r.side, "price": round(float(r.p), 3), "entered": day_str(r.day),
                        "resolved": day_str(r.close_day), "unit": r.unit, "market_id": r.market_id}
                       for r in worst.itertuples()]
    # how often the nothing side lost at 90c or more, per unit (the daily line's highest-priced entry)
    hb = bets[(bets.strategy == "haiku") & (bets.rule == "daily") & bets.resolved & ~bets.void]
    top = hb.sort_values("p", ascending=False).drop_duplicates("unit")
    page["tail"] = {"units": int(len(top)), "units_lost": int((top.win == 0).sum()),
                    "units_lost_at_90c_plus": int(((top.win == 0) & (top.p >= 0.9)).sum()),
                    "units_entered_at_90c_plus": int((top.p >= 0.9).sum())}

    # ------------------------------------------------------------------ walk forward: pick a price band on the old
    # bets, test it on the bets entered after Haiku's training data ends (no tuning on the test years). The old bets
    # are the markets scheduled to end before the cutoff: selecting on the actual close would keep the long-dated
    # markets that closed early, and those are the ones where something happened.
    page["walk_forward"] = {}
    los, his = (0.0, 0.05, 0.1, 0.2, 0.3), (0.5, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0001)
    for s in ("haiku", "rule_sq"):
        for rule in ("join", "daily", "t7"):
            b = bets[(bets.strategy == s) & (bets.rule == rule) & bets.pnl.notna()]
            train, test = b[b.end_day < CUTOFF_TRAIN_DAY], b[b.day > CUTOFF_TRAIN_DAY]
            grid = []
            for lo in los:
                for hi in his:
                    if hi - lo < 0.2:
                        continue
                    x = train[(train.p >= lo) & (train.p < hi)]
                    if len(x) >= 50:
                        grid.append((float(x.pnl.mean()), lo, hi, len(x)))
            if not grid or not len(test):
                continue
            roi, lo, hi, n = max(grid)
            page["walk_forward"][f"{s}/{rule}"] = {
                "band": [lo, min(hi, 1.0)], "train_roi": roi, "train_n": n,
                "test_all": clustered(test), "test_band": clustered(test[(test.p >= lo) & (test.p < hi)]),
                "train_all": clustered(train)}

    # ------------------------------------------------------------------ the leakage probe
    pf = w / "labels/probe.jsonl"
    if pf.exists():
        pr = pd.read_json(pf, lines=True)
        page["probe"] = [{"period": p, "n": int(len(g)), "claims_to_remember": float(g.remembers.mean()),
                          "right_when_claims": float(g[g.remembers].guess_right.mean()) if g.remembers.any() else None,
                          "guess_right": float(g.guess_right.mean()), "nothing_label_right": float(g.nothing_right.mean())}
                         for p, g in pr.groupby("period")]
    # ------------------------------------------------------------------ voids and open bets
    page["survivorship"] = {k: {"bets": int(len(g)), "voided": int(g.void.sum()), "unresolved": int((~g.resolved).sum())}
                            for k, g in bets.groupby(bets.strategy + "/" + bets.rule)}
    out.write_text(json.dumps(page, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    print(f"wrote {out} ({out.stat().st_size / 1e3:.0f} kB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
