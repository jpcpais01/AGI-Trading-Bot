"""The rule both Polymarket backtests point to, tested as one strategy.

Back the crowd's favourite on "will X happen by <date>" markets (Haiku's deadline, persistence and decision units,
the same ones as the fav_sq line) when it trades in a price band with a window of days left to the scheduled end,
and hold it to resolution. One bet per unit: the first day it qualifies while in the top 100.

No peeking: the favourite and its price are decided at 21:00 UTC from the VWAP of that day's fills before 21:00
(else an earlier mark), the order fills on the fills after 21:00 (else the next day's VWAP), and days left run to
the market's scheduled end date. Costs, fees and the value of still-open bets are backtest.py's.

The headline version is fav_sq at 80-99c with 8-90 days left. The band and window come from looking at all years
(this experiment's price bands and the fade-vs-ride thread's 1-week-to-3-months split), so the split after Jul 2025
is a consistency check, not an out-of-sample test. Also printed: the favourite split by whether it was Haiku's
"nothing" side, "nothing" bet against the crowd in the same window, ranges resampled by whole events, and the grid
of bands x windows around the rule.

Usage: python -I crowd_rule.py WORKDIR OUT.json
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest as B  # noqa: E402

# the rule as first stated (Haiku's "will X happen by date" units), the same on every market (no model needed),
# and the whole plateau of favourites at 80-99c
RULES = [{"strategy": "fav_sq", "band": (0.80, 0.95), "window": (8, 90)},
         {"strategy": "fav_sq", "band": (0.80, 0.99), "window": (8, 90)},
         {"strategy": "favorite", "band": (0.80, 0.95), "window": (8, 90)},
         {"strategy": "favorite", "band": (0.80, 0.99), "window": (8, 90)}]


def candidates(d: B.Data, strategy: str) -> pd.DataFrame:
    """Every (unit, decision day) in the top 100: the favourite, its price at 21:00 and the days to its scheduled end."""
    rows = []
    for u in d.units.itertuples():
        days = d.udays.get(u.unit)
        if days is None:
            continue
        for day in days:
            day = int(day)
            sides = B.side_for(strategy, u, d, day)
            if not sides:
                continue
            mid, side = sides[0]
            m = d.meta.get(mid)
            py = d.price_at_decision(mid, day)
            if m is None or py is None or m["end_day"] is None:
                continue
            if m["close_ts"] is not None and m["close_ts"] <= day * 86400 + B.DECISION_SECOND:
                continue
            fills = {lag: d.fill(mid, day, lag) for lag in (0, 1)}
            rows.append({"unit": u.unit, "decide_day": day, "market_id": mid, "side": side,
                         "p_dec": py if side == "YES" else 1.0 - py, "te": m["end_day"] - day,
                         "kind": u.kind if isinstance(u.kind, str) else (u.kind_pre or ""), "unit_q": u.question,
                         **{f"fill{lag}": fills[lag] for lag in (0, 1)}})
    return pd.DataFrame(rows)


def bets(c: pd.DataFrame, d: B.Data, band, window, lag: int = 0) -> pd.DataFrame:
    """The first qualifying day that fills, per unit, as backtest.py bets (unsettled)."""
    q = c[(c.p_dec >= band[0]) & (c.p_dec < band[1]) & (c.te >= window[0]) & (c.te <= window[1]) & c[f"fill{lag}"].notna()]
    q = q.sort_values("decide_day").groupby("unit", sort=False).head(1)
    rows = []
    for r in q.itertuples():
        py, xday = getattr(r, f"fill{lag}")
        if xday > B.LAST_DATA_DAY:
            continue
        p = py if r.side == "YES" else 1.0 - py
        if not (0.001 < p < 0.999):
            continue
        m = d.meta[r.market_id]
        py_out = m["payout_yes"]
        rows.append({"unit": r.unit, "market_id": r.market_id, "side": r.side, "day": xday, "p": p, "p_dec": r.p_dec,
                     "te": r.te, "end_day": m["end_day"], "last_yes": d.last_mark(r.market_id),
                     "fee_rate": m["fee"] if xday >= B.FEE_START_DAY else 0.0, "kind": r.kind,
                     "question": m.get("question") or r.unit_q, "unit_q": r.unit_q,
                     "payout": None if py_out is None else (py_out if r.side == "YES" else 1.0 - py_out),
                     "close_day": m["close_day"]})
    b = pd.DataFrame(rows)
    if b.empty:
        return b
    b["half_spread"] = np.where((b.p >= 0.04) & (b.p <= 0.96), 0.005, 0.0005)
    b["fee"] = b.fee_rate * b.p * (1 - b.p)
    return b


def roi_ci(x: pd.DataFrame, seed: int = 3, n: int = 2000) -> dict:
    v, r = x[x.pnl.notna()], x[x.resolved]
    if len(v) == 0:
        return {"n": 0}
    g = v.groupby("unit").agg(pl=("pnl", "sum"), k=("pnl", "size"))
    pl, k = g.pl.to_numpy(), g.k.to_numpy()
    rng = np.random.default_rng(seed)
    bs = [pl[i].sum() / k[i].sum() for i in (rng.integers(0, len(g), len(g)) for _ in range(n))]
    return {"n": int(len(v)), "open": int(len(v) - len(r)), "win": round(float(r.win.mean()), 4) if len(r) else None,
            "price": round(float(r.p.mean()), 4) if len(r) else None, "roi": round(float(v.pnl.mean()), 4),
            "lo": round(float(np.percentile(bs, 2.5)), 4), "hi": round(float(np.percentile(bs, 97.5)), 4)}


def roi_ci_by_event(x: pd.DataFrame, d: B.Data, seed: int = 5, n: int = 4000) -> dict:
    """The same return, with the 95% range from resampling whole events (ladder rungs of one event move together)."""
    v = x[x.pnl.notna()].assign(event=lambda t: [str(d.meta[m].get("event_id") or m) for m in t.market_id])
    g = v.groupby("event").agg(pl=("pnl", "sum"), k=("pnl", "size"))
    pl, k = g.pl.to_numpy(), g.k.to_numpy()
    rng = np.random.default_rng(seed)
    bs = [pl[i].sum() / k[i].sum() for i in (rng.integers(0, len(g), len(g)) for _ in range(n))]
    return {"n": int(len(v)), "events": int(len(g)), "roi": round(float(v.pnl.mean()), 4),
            "lo": round(float(np.percentile(bs, 2.5)), 4), "hi": round(float(np.percentile(bs, 97.5)), 4)}


def favourite_is_nothing(b: pd.DataFrame, d: B.Data) -> np.ndarray:
    """Per bet: is the crowd's favourite the side Haiku labelled "nothing happens"?"""
    units = d.units.set_index("unit")
    out = []
    for r in b.itertuples():
        u = units.loc[r.unit]
        if not isinstance(u.nothing, str) or u.nothing == "__INVALID__":
            out.append(False)
        elif r.unit.startswith("E:"):
            mid = {mk["outcome"]: mk["market_id"] for mk in u.markets}.get(u.nothing)
            out.append(r.market_id == mid and r.side == "YES")
        else:
            out.append(r.side == ("YES" if u.nothing == "Yes" else "NO"))
    return np.array(out, dtype=bool)


def fmt(r: dict) -> str:
    if not r or r.get("n", 0) == 0:
        return "n=0"
    w = f" won {100 * r['win']:.1f}% at {100 * r['price']:.1f}c" if r.get("win") is not None else ""
    return f"{100 * r['roi']:+6.2f}c [{100 * r['lo']:+6.2f},{100 * r['hi']:+6.2f}] n={r['n']:5d}{w}"


def main() -> int:
    w, out_path = Path(sys.argv[1]), Path(sys.argv[2])
    d = B.Data(w)
    uni = duckdb.connect().execute(f"SELECT market_id, day FROM '{w}/universe100.parquet'").df()
    d.live_markets = defaultdict(set)
    for r in uni.itertuples():
        d.live_markets[int(r.day) + 1].add(r.market_id)
    out: dict = {"grid": {}}
    cands = {s: candidates(d, s) for s in ("fav_sq", "favorite")}
    for s, c in cands.items():
        print(f"{s}: {len(c):,} candidate unit-days, {c.unit.nunique():,} units", flush=True)

    out["rules"] = {}
    for rule in RULES:
        c = cands[rule["strategy"]]
        b = B.settle(bets(c, d, rule["band"], rule["window"]))
        acct = B.account_curve(b, d)
        sm = B.summarize(b, acct)
        yrs = pd.to_datetime(b.day * 86400, unit="s").dt.year
        res = {"rule": rule, "summary": sm, "all": roi_ci(b),
               "cost_x0": roi_ci(B.settle(b, 0.0)), "cost_x2": roi_ci(B.settle(b, 2.0)),
               "lag1": roi_ci(B.settle(bets(c, d, rule["band"], rule["window"], lag=1))),
               "old": roi_ci(b[b.end_day < B.CUTOFF_TRAIN_DAY]), "new": roi_ci(b[b.day > B.CUTOFF_TRAIN_DAY]),
               "years": {int(y): roi_ci(g) for y, g in b.groupby(yrs)},
               "kinds": {k: roi_ci(g) for k, g in b.groupby("kind")},
               "by_event": roi_ci_by_event(b, d), "new_by_event": roi_ci_by_event(b[b.day > B.CUTOFF_TRAIN_DAY], d),
               "bets_per_month": round(len(b) / ((b.day.max() - b.day.min()) / 30.44), 1),
               "losses": [{"q": r.question, "p": round(float(r.p), 3), "in": pd.Timestamp(int(r.day) * 86400, unit="s").strftime("%Y-%m-%d"),
                           "out": pd.Timestamp(int(r.close_day) * 86400, unit="s").strftime("%Y-%m-%d")}
                          for r in b[b.resolved & (b.win == 0) & (b.payout.sub(0.5).abs() > 1e-9)].sort_values("day").itertuples()],
               "curve": {"day": acct.day.tolist()[::7], "equity": [round(float(x), 2) for x in acct.equity.tolist()[::7]]}}
        key = f"{rule['strategy']} {rule['band'][0]:.2f}-{rule['band'][1]:.2f} {rule['window'][0]}-{rule['window'][1]}d"
        out["rules"][key] = res
        print(f"\nRULE {key}: {fmt(res['all'])}")
        print(f"  $100 at 1% a bet -> ${sm.get('acct_end', 0):.0f}, worst drawdown {100 * sm.get('max_dd', 0):.1f}%, "
              f"held {sm.get('avg_hold_days', 0):.0f} days on average, {100 * (sm.get('ann_return_on_capital') or 0):.1f}%/yr "
              f"on capital while invested, {res['bets_per_month']} bets a month, {len(res['losses'])} lost")
        for k in ("cost_x0", "cost_x2", "lag1", "old", "new"):
            print(f"  {k:8s} {fmt(res[k])}")
        for y, r in res["years"].items():
            print(f"  {y}     {fmt(r)}")
        for k, r in res["kinds"].items():
            print(f"  {k:12s} {fmt(r)}")
        for k in ("by_event", "new_by_event"):
            r = res[k]
            print(f"  {k:12s} {100 * r['roi']:+.2f}c [{100 * r['lo']:+.2f},{100 * r['hi']:+.2f}] resampling {r['events']} events")
        if rule["strategy"] == "fav_sq":
            nb = favourite_is_nothing(b, d)
            res["favourite_is_nothing"] = {"share": round(float(nb.mean()), 4), "nothing": roi_ci(b[nb]), "something": roi_ci(b[~nb])}
            print(f"  the favourite was the nothing side in {nb.mean():.1%} of bets: nothing {fmt(roi_ci(b[nb]))} | something {fmt(roi_ci(b[~nb]))}")

    # the other side of the same markets: bet "nothing" when the crowd expects something (same window)
    h = candidates(d, "haiku")
    out["nothing_against_crowd"] = {}
    for band in ((0.01, 0.20), (0.20, 0.50)):
        bb = B.settle(bets(h, d, band, (8, 90)))
        out["nothing_against_crowd"][f"{band[0]:.2f}-{band[1]:.2f}"] = roi_ci(bb)
        print(f"\nnothing priced {band[0]:.2f}-{band[1]:.2f}, 8-90 days left: {fmt(roi_ci(bb))}")

    # the neighbourhood: is the main cell a peak or a plateau?
    bands = [(0.5, 0.8), (0.8, 0.9), (0.9, 0.95), (0.95, 0.99), (0.8, 0.95), (0.85, 0.97)]
    windows = [(0, 7), (8, 30), (31, 90), (8, 90), (91, 365)]
    for s, c in cands.items():
        print(f"\n{s}: cents per $1 (95% range) by price band x days to the scheduled end, one bet per unit")
        for band in bands:
            for win in windows:
                bb = bets(c, d, band, win)
                if bb.empty:
                    continue
                bb = B.settle(bb)
                r = {"all": roi_ci(bb), "new": roi_ci(bb[bb.day > B.CUTOFF_TRAIN_DAY])}
                out["grid"][f"{s} {band[0]:.2f}-{band[1]:.2f} {win[0]}-{win[1]}d"] = r
                print(f"  {band[0]:.2f}-{band[1]:.2f} {win[0]:>3d}-{win[1]:<3d}d  all {fmt(r['all'])}  | after Jul 2025 {fmt(r['new'])}", flush=True)
    out_path.write_text(json.dumps(out, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
