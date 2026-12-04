"""Find the best version of the crowd rule, and test whether picking its settings helps or only fits luck.

The crowd rule (crowd_rule.py): back the crowd's favourite on "will X happen by <date>" markets and hold it to the
end, one bet per unit on the first day it qualifies while in the top 100. Decisions, fills, costs and the value of
still-open bets are backtest.py's (decide at 21:00 UTC on the fills before it, fill on the fills after it).

1. The map. The rule cut by narrow price steps, days left to the scheduled end, market area and type, the
   favourite's move over the last 7 days, its volume rank, the market's age, and selling early at 97-99c.
2. The honest test (walk-forward). Each January (2024, 2025, 2026) pick the best settings (which markets, price
   band, days-left window, dropping the areas that lost money) using only markets due to end before that January,
   run the pick on that year's entries, and compare it with the fixed rule (fav_sq, 80-99c, 8-90 days). Best = the
   most money for a bankroll that stakes 5% a bet: min(5% x profit per year, profit per dollar-day x 365), or the
   most per trade, or per day. Run twice: over every setting (~4,000), and over a small menu of sensible ones. If
   the picks beat the fixed rule only in the years they were picked on, picking fits luck.
3. Money. A $100 account staking a fixed share of equity (2-15%) on each bet when it has the cash, marked daily,
   for the finalists (chosen after seeing every year, so in-sample).

Usage: python -I crowd_search.py WORKDIR OUT.json [--labels market_labels.parquet]
(the area labels come from the fade-vs-ride experiment: poly-history/fade_vs_ride/market_labels.parquet)
"""
from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest as B  # noqa: E402
import crowd_rule as R  # noqa: E402

LABELS = Path("/mnt/project-files/poly-history/fade_vs_ride/market_labels.parquet")
BASE = ("fav_sq", (0.80, 0.99), (8, 90))
STAKE = 0.05
MIN_TRAIN = 40


def day_of(s: str) -> int:
    return int(pd.Timestamp(s, tz="UTC").timestamp() // 86400)


D0 = day_of("2022-11-21")                       # first fill on the tape
FOLDS = [("2024-01-01", "2025-01-01"), ("2025-01-01", "2026-01-01"), ("2026-01-01", "2026-10-05")]
BANDS = [(lo, hi) for lo in (0.70, 0.75, 0.80, 0.85, 0.90, 0.93, 0.95, 0.97)
         for hi in (0.85, 0.90, 0.93, 0.95, 0.97, 0.99, 0.999) if hi > lo + 0.001]
WINDOWS = [(lo, hi) for lo in (1, 4, 8, 15, 31) for hi in (7, 14, 30, 60, 90, 180) if hi > lo + 2]
STEPS = [(0.70, 0.75), (0.75, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.93), (0.93, 0.95), (0.95, 0.97),
         (0.97, 0.99), (0.99, 0.999)]
# rules worth a closer look after the map; chosen after seeing every year, so in-sample (the walk-forward is the
# out-of-sample part)
FINALISTS = [("fav_sq", (0.80, 0.99), (8, 90), ()),                  # the rule as tested in crowd_rule.py
             ("fav_sq", (0.80, 0.99), (8, 30), ()),                  # the best version: buy 1-4 weeks out
             ("fav_sq", (0.97, 0.999), (8, 90), ()),                 # the steady option: 97c and up only
             ("fav_sq", (0.80, 0.99), (8, 90), ("Geopolitics",)),
             ("fav_sq", (0.80, 0.99), (8, 30), ("Geopolitics",))]
STAKES = (0.02, 0.05, 0.10, 0.15)
# the small menu: choices a person would consider without a computer search
MENU_BANDS = [(0.80, 0.99), (0.85, 0.99), (0.90, 0.99), (0.80, 0.95), (0.80, 0.90), (0.95, 0.999)]
MENU_WINDOWS = [(8, 30), (8, 90), (15, 60)]


def augment(c: pd.DataFrame, d: B.Data, lab: pd.DataFrame, uni: pd.DataFrame) -> pd.DataFrame:
    """Per candidate (unit, decision day): area and market type, the favourite's move over 7 days, its volume rank
    on the ranking that day trades on, the market's age and whether the unit is a multi-outcome event."""
    c = c.copy()
    c["area"] = c.market_id.map(dict(zip(lab.market_id, lab.area))).fillna("Other")
    c["mtype"] = c.market_id.map(dict(zip(lab.market_id, lab.mtype))).fillna("Other yes/no")
    prev = []
    for r in c.itertuples():
        y = d.price_on(r.market_id, r.decide_day - 7)
        prev.append(np.nan if y is None else (y if r.side == "YES" else 1.0 - y))
    c["mom7"] = c.p_dec.to_numpy() - np.array(prev)
    rk = dict(zip(zip(uni.market_id, uni.day + 1), uni.rk))
    c["rank"] = [rk.get(k, np.nan) for k in zip(c.market_id, c.decide_day)]
    first = {m: int(s[0][0]) for m, s in d.px.items() if len(s[0])}
    c["age"] = c.decide_day - c.market_id.map(first)
    c["multi"] = c.unit.str.startswith("E:")
    return c


EXTRA = ["decide_day", "area", "mtype", "mom7", "rank", "age", "multi"]


def make_bets(c: pd.DataFrame, d: B.Data, band, window, lag: int = 0) -> pd.DataFrame:
    """crowd_rule.bets, keeping the candidate's features; settled, valued bets only."""
    q = c[(c.p_dec >= band[0]) & (c.p_dec < band[1]) & (c.te >= window[0]) & (c.te <= window[1]) & c[f"fill{lag}"].notna()]
    q = q.sort_values("decide_day").groupby("unit", sort=False).head(1)
    b = R.bets(q, d, (-1.0, 2.0), (-10**6, 10**6), lag)
    if b.empty:
        return b
    b = B.settle(b).merge(q[["unit"] + EXTRA], on="unit", how="left")
    return b[b.pnl.notna()].reset_index(drop=True)


def row(v: pd.DataFrame, d: B.Data, months: float, label) -> dict:
    """One line of a table: bets, how often they won vs the price paid, cents per $1 (95% range resampling whole
    events), days held, return per month on the money tied up, bets a month, and by period and year."""
    if len(v) == 0:
        return {"label": str(label), "n": 0}
    r = v[v.resolved]
    ev = R.roi_ci_by_event(v, d) if len(v) >= 5 else {"events": v.market_id.nunique(), "lo": np.nan, "hi": np.nan}
    pl, hd = float(v.pnl.sum()), float(v.hold_days.sum())
    old, new = v[v.end_day < B.CUTOFF_TRAIN_DAY], v[v.day > B.CUTOFF_TRAIN_DAY]
    yrs = pd.to_datetime(v.day * 86400, unit="s").dt.year
    lost = int((r.win == 0).sum() - (r.payout.sub(0.5).abs() < 1e-9).sum())
    return {"label": str(label), "n": int(len(v)), "events": int(ev["events"]), "lost": lost,
            "won": float(r.win.mean()) if len(r) else None, "paid": float(r.p.mean()) if len(r) else None,
            "roi": pl / len(v), "lo": float(ev["lo"]), "hi": float(ev["hi"]), "hold": float(v.hold_days.mean()),
            "per_month": pl / hd * 30.44 if hd > 0 else None, "bets_month": len(v) / months,
            "old": float(old.pnl.mean()) if len(old) else None, "n_old": int(len(old)),
            "new": float(new.pnl.mean()) if len(new) else None, "n_new": int(len(new)),
            "years": {int(y): [round(float(g.pnl.mean()), 4), int(len(g))] for y, g in v.groupby(yrs)}}


def show(x: dict, width: int = 22) -> str:
    if not x.get("n"):
        return f"  {x['label']:<{width}s} no bets"
    won = (f"won {100 * x['won']:5.1f}% at {100 * x['paid']:5.1f}c, lost {x['lost']:3d}" if x["won"] is not None
           else "won    -                     ")
    f = lambda m, n: f"{100 * m:+5.1f}c ({n})" if m is not None else "   -     "
    yrs = " ".join(f"{y % 100:02d}:{100 * m:+5.1f}" for y, (m, _) in sorted(x["years"].items()))
    return (f"  {x['label']:<{width}s} {x['n']:4d} bets  {won}  {100 * x['roi']:+5.1f}c [{100 * x['lo']:+5.1f},{100 * x['hi']:+5.1f}]"
            f"  held {x['hold']:4.0f}d  {100 * x['per_month']:+5.1f}%/mo  {x['bets_month']:4.1f}/mo"
            f"  | before {f(x['old'], x['n_old'])} after {f(x['new'], x['n_new'])} | {yrs}")


def score(v: pd.DataFrame, years: float, objective: str) -> float:
    if len(v) == 0:
        return -np.inf
    pl, hd = float(v.pnl.sum()), float(v.hold_days.sum())
    if objective == "money":                    # 5% a bet; cash binds once the open bets use the whole bankroll
        return min(STAKE * pl / years, 365.0 * pl / hd)
    if objective == "per_trade":
        return pl / len(v)
    return 365.0 * pl / hd                      # per dollar-day


def ranked(cache: dict, t0: int, objective: str, min_n: int = MIN_TRAIN) -> list:
    """Every setting scored on the markets due to end before t0 (as is, and without the areas that lost there)."""
    years = (t0 - D0) / 365.25
    out = []
    for key, b in cache.items():
        tr = b[b.end_day < t0]
        if len(tr) < min_n:
            continue
        g = tr.groupby("area").pnl.agg(["sum", "size"])
        losers = frozenset(g[(g["size"] >= 10) & (g["sum"] < 0)].index)
        for drop in (frozenset(), losers) if losers else (frozenset(),):
            t = tr[~tr.area.isin(drop)] if drop else tr
            if len(t) >= min_n:
                out.append((score(t, years, objective), key, drop, len(t)))
    out.sort(key=lambda x: -x[0])
    return out


def name(key, drop=()) -> str:
    s, band, win = key
    hi = "99.9" if band[1] > 0.995 else f"{100 * band[1]:.0f}"
    out = f"{'by-date' if s == 'fav_sq' else 'all markets'} {100 * band[0]:.0f}-{hi}c {win[0]}-{win[1]}d"
    return out + (f" minus {'+'.join(sorted(drop))}" if drop else "")


def test_stats(v: pd.DataFrame, years: float) -> dict:
    if len(v) == 0:
        return {"n": 0}
    pl, hd = float(v.pnl.sum()), float(v.hold_days.sum())
    return {"n": int(len(v)), "roi": pl / len(v), "per_month": pl / hd * 30.44, "money": score(v, years, "money"),
            "pnl": pl, "won": float(v[v.resolved].win.mean()) if v.resolved.any() else None}


def fmt_test(x: dict) -> str:
    if not x.get("n"):
        return "no bets"
    return (f"{x['n']:4d} bets {100 * x['roi']:+5.1f}c/trade {100 * x['per_month']:+5.1f}%/mo on money in play,"
            f" 5%-a-bet bankroll {100 * x['money']:+5.1f}%/yr")


def take_profit(b: pd.DataFrame, d: B.Data, x: float) -> pd.DataFrame:
    """Sell when the favourite's 21:00 price reaches x (on that evening's fills, else the next day's), less half the
    spread and the taker fee; otherwise hold to the end. Modelled as a resolution at the net sale price."""
    b = b.copy()
    for i, r in enumerate(b.itertuples()):
        last = int(r.close_day) if r.resolved else B.LAST_DATA_DAY
        for t in range(int(r.day) + 1, min(last, B.LAST_DATA_DAY)):
            y = d.price_at_decision(r.market_id, t)
            if y is None or (y if r.side == "YES" else 1.0 - y) < x:
                continue
            f = d.fill(r.market_id, t)
            if f is None or f[1] >= last:
                continue
            sp = f[0] if r.side == "YES" else 1.0 - f[0]
            hs = 0.005 if 0.04 <= sp <= 0.96 else 0.0005
            fee = (d.meta[r.market_id]["fee"] if f[1] >= B.FEE_START_DAY else 0.0) * sp * (1 - sp)
            b.at[i, "payout"], b.at[i, "close_day"] = max(sp - hs - fee, 0.0), f[1]
            b.at[i, "sold"] = True
            break
    b["sold"] = b.get("sold", pd.Series(False, index=b.index)).fillna(False).astype(bool)
    return B.settle(b)


def money_run(b: pd.DataFrame, d: B.Data, stake: float = STAKE) -> dict:
    acct = B.account_curve(b, d, start=100.0, frac=stake)
    sm = B.summarize(b, acct)
    eq = pd.Series(acct.equity.to_numpy(), index=pd.to_datetime(acct.day * 86400, unit="s"))
    return {"stake": stake, "end": sm.get("acct_end"), "cagr": sm.get("cagr"), "max_dd": sm.get("max_dd"),
            "max_open": sm.get("max_open"), "skipped": sm.get("skipped_for_cash"), "start": int(acct.day.iloc[0]),
            "year_end": {int(y): round(float(e), 1) for y, e in eq.groupby(eq.index.year).last().items()},
            "curve": {"day": acct.day.tolist()[::7], "equity": [round(float(e), 2) for e in acct.equity.tolist()[::7]]}}


def fmt_money(m: dict) -> str:
    yrs = (B.TODAY_DAY - m["start"]) / 365.25
    return (f"{100 * m['stake']:.0f}% a bet: $100 -> ${m['end']:.0f} over {yrs:.1f} years ({100 * (m['cagr'] or 0):+.0f}%/yr), worst drop "
            f"{100 * m['max_dd']:.1f}%, up to {m['max_open']} bets open, {m['skipped']} skipped for cash")


def walk(pool: dict, rule: pd.DataFrame, objectives, d: B.Data) -> dict:
    """Each January pick the best setting in `pool` on the markets due to end before it, run it on that year's
    entries, and compare with the fixed rule on the same entries."""
    res = {}
    span = (day_of(FOLDS[-1][1]) - day_of(FOLDS[0][0])) / 365.25
    for objective in objectives:
        folds, picked, based = [], [], []
        print(f"\n  picking the most {'money for a 5%-a-bet bankroll' if objective == 'money' else objective.replace('_', ' ')}:")
        for f0, f1 in FOLDS:
            t0, t9 = day_of(f0), day_of(f1)
            yrs = (t9 - t0) / 365.25
            rk = ranked(pool, t0, objective)
            sc, key, drop, ntr = rk[0]
            base_train = score(rule[rule.end_day < t0], (t0 - D0) / 365.25, objective)
            v = pool[key]
            te = v[(v.day >= t0) & (v.day < t9) & ~v.area.isin(drop)]
            tb = rule[(rule.day >= t0) & (rule.day < t9)]
            oracle = max(((score(c2[(c2.day >= t0) & (c2.day < t9)], yrs, "money"), k2) for k2, c2 in pool.items()
                          if ((c2.day >= t0) & (c2.day < t9)).sum() >= 20), key=lambda z: z[0])
            folds.append({"year": f0[:4], "pick": name(key, drop), "train_n": ntr, "train_score": sc, "base_train_score": base_train,
                          "test": test_stats(te, yrs), "base_test": test_stats(tb, yrs),
                          "runners_up": [name(k, dr) for _, k, dr, _ in rk[1:6]],
                          "oracle": {"pick": name(oracle[1]), "money": oracle[0]}})
            picked.append(te)
            based.append(tb)
            x = folds[-1]
            print(f"   {f0[:4]}: picked {x['pick']} on {ntr} older bets (score {100 * sc:+.1f} vs the rule's {100 * base_train:+.1f})")
            print(f"         pick  {fmt_test(x['test'])}")
            print(f"         rule  {fmt_test(x['base_test'])}")
            print(f"         runners-up: {'; '.join(x['runners_up'][:3])}; best in hindsight: {x['oracle']['pick']} ({100 * oracle[0]:+.0f}%/yr)")
        P, Q = pd.concat(picked), pd.concat(based)
        res[objective] = {"folds": folds, "picks": test_stats(P, span), "rule": test_stats(Q, span)}
        print(f"   2024-2026 together: picks {fmt_test(test_stats(P, span))}")
        print(f"                       rule  {fmt_test(test_stats(Q, span))}")
        if objective == "money":
            res["money_runs"] = {"picks": money_run(P, d), "rule": money_run(Q, d)}
            print(f"   bankroll from Jan 2024: picks {fmt_money(res['money_runs']['picks'])}")
            print(f"                           rule  {fmt_money(res['money_runs']['rule'])}")
    return res


def main() -> int:
    t_start = time.time()
    w, out_path = Path(sys.argv[1]), Path(sys.argv[2])
    labels = Path(sys.argv[sys.argv.index("--labels") + 1]) if "--labels" in sys.argv else LABELS
    d = B.Data(w)
    uni = duckdb.connect().execute(f"SELECT market_id, day, rk FROM '{w}/universe100.parquet'").df()
    d.live_markets = defaultdict(set)
    for r in uni.itertuples():
        d.live_markets[int(r.day) + 1].add(r.market_id)
    lab = pd.read_parquet(labels, columns=["market_id", "area", "mtype"])
    lab["market_id"] = lab.market_id.astype(str)
    cands = {s: augment(R.candidates(d, s), d, lab, uni) for s in ("fav_sq", "favorite")}
    out: dict = {"stake": STAKE, "folds": FOLDS}
    base = make_bets(cands["fav_sq"], d, BASE[1], BASE[2])
    months = (base.day.max() - base.day.min()) / 30.44
    print(f"candidates: {', '.join(f'{s} {len(c):,}' for s, c in cands.items())}; the rule: {len(base)} bets over "
          f"{months:.0f} months ({time.time() - t_start:.0f}s)", flush=True)

    # ---- 1. the map ---------------------------------------------------------------------------------------------
    out["map"] = {}

    def table(title: str, key: str, rows: list[dict]):
        out["map"][key] = rows
        print(f"\n{title}")
        for x in rows:
            print(show(x))

    for s in ("fav_sq", "favorite"):
        rows = []
        for band in STEPS:
            v = make_bets(cands[s], d, band, (8, 90))
            hi = "99.9" if band[1] > 0.995 else f"{100 * band[1]:.0f}"
            rows.append(row(v, d, months, f"{100 * band[0]:.0f}-{hi}c"))
        table(f"PRICE STEPS, {'by-date markets' if s == 'fav_sq' else 'all markets'}, 8-90 days left "
              "(each step is its own rule: buy the first day the favourite is in it)", f"steps_{s}", rows)
    rows = []
    for band in ((0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 0.99), (0.80, 0.90), (0.90, 0.99), (0.80, 0.99)):
        for win in ((1, 7), (8, 30), (31, 90)):
            v = make_bets(cands["fav_sq"], d, band, win)
            rows.append(row(v, d, months, f"{100 * band[0]:.0f}-{100 * band[1]:.0f}c {win[0]}-{win[1]}d"))
    table("PRICE x DAYS LEFT, by-date markets", "price_x_days", rows)

    b = base.copy()
    b["mom"] = pd.cut(b.mom7, [-1, -0.03, 0.03, 1], labels=["fell 3c+ in a week", "within 3c", "rose 3c+ in a week"])
    b["rk"] = pd.cut(b["rank"], [0, 20, 50, 100], labels=["volume rank 1-20", "rank 21-50", "rank 51-100"])
    b["agebin"] = pd.cut(b.age, [-1, 13, 60, 10**5], labels=["market < 2 weeks old", "2 weeks-2 months", "older"])
    b["mult"] = np.where(b.multi, "multi-outcome event", "yes/no market")
    b["side_"] = np.where(b.side == "YES", "favourite = Yes", "favourite = No")
    for col, title in (("area", "AREA"), ("mtype", "MARKET TYPE"), ("kind", "KIND (Haiku)"), ("mom", "PRICE TREND"),
                       ("rk", "LIQUIDITY"), ("agebin", "MARKET AGE"), ("mult", "STRUCTURE"), ("side_", "SIDE")):
        rows = [row(g, d, months, k) for k, g in b.groupby(col, observed=True)]
        miss = b[b[col].isna()] if b[col].dtype.name == "category" else b.iloc[0:0]
        if len(miss):
            rows.append(row(miss, d, months, "unknown"))
        table(f"{title}, the rule (by-date, 80-99c, 8-90 days)", f"by_{col}", rows)

    # are the area gaps bigger than luck? shuffle areas across whole events, keeping each event's bets together
    rng = np.random.default_rng(11)
    ev = base.assign(event=[str(d.meta[m].get("event_id") or m) for m in base.market_id]).groupby("event").agg(
        pl=("pnl", "sum"), k=("pnl", "size"), area=("area", "first"))
    keep = ev.groupby("area").k.sum()
    ev = ev[ev.area.isin(keep[keep >= 20].index)]

    def spread(e):
        m = e.groupby("area").pl.sum() / e.groupby("area").k.sum()
        return float(m.max() - m.min())

    obs = spread(ev)
    sims = np.array([spread(ev.assign(area=rng.permutation(ev.area.to_numpy()))) for _ in range(2000)])
    luck = {"spread": obs, "luck": float(np.mean(sims >= obs))}
    for a in ("Economy", "Geopolitics", "Politics", "Crypto"):
        x = (ev.area == a).to_numpy()
        if x.sum() < 5:
            continue
        gap = ev[x].pl.sum() / ev[x].k.sum() - ev[~x].pl.sum() / ev[~x].k.sum()
        s = []
        for _ in range(4000):
            p = rng.permutation(x)
            s.append(ev[p].pl.sum() / ev[p].k.sum() - ev[~p].pl.sum() / ev[~p].k.sum())
        luck[a] = {"gap": float(gap), "luck": float(np.mean(np.abs(s) >= abs(gap)))}
    eco = base[(base.area == "Economy") & base.resolved]
    luck["economy_all_won_no_edge"] = float(np.prod(eco.p.to_numpy())) if len(eco) and eco.win.all() else None
    out["area_luck"] = luck
    print(f"\nbest minus worst area {100 * obs:.1f}c: luck alone gives that or more {luck['luck']:.0%} of the time; "
          + "; ".join(f"{a} vs the rest {100 * v['gap']:+.1f}c (luck {v['luck']:.0%})" for a, v in luck.items() if isinstance(v, dict))
          + (f"; Economy won all {len(eco)}: {luck['economy_all_won_no_edge']:.0%} chance with no edge" if luck["economy_all_won_no_edge"] else ""))

    # selling early: frees the money sooner, gives up the last cents
    out["take_profit"] = {}
    short = make_bets(cands["fav_sq"], d, BASE[1], (8, 30))
    for label, rule_bets in (("the rule (8-90 days)", base), ("1-4 weeks out (8-30 days)", short)):
        print(f"\nSELL EARLY, {label}: sell when the favourite reaches the price (else hold to the end)")
        out["take_profit"][label] = {}
        for x in (None, 0.97, 0.98, 0.99):
            v = rule_bets.copy() if x is None else take_profit(rule_bets, d, x)
            st = test_stats(v, months / 12)
            mr = money_run(v, d)
            out["take_profit"][label][str(x)] = {**st, "sold": int(v.get("sold", pd.Series(dtype=bool)).sum()),
                                                 "hold": float(v.hold_days.mean()), "money": mr, "years": row(v, d, months, x)["years"]}
            print(f"  {'hold to the end' if x is None else f'sell at {100 * x:.0f}c':16s} sold {out['take_profit'][label][str(x)]['sold']:3d}, "
                  f"held {v.hold_days.mean():4.1f}d: {fmt_test(st)} | {fmt_money(mr)}", flush=True)

    # ---- 2. the honest test -------------------------------------------------------------------------------------
    t1 = time.time()
    cache = {}
    for s, c in cands.items():
        for band in BANDS:
            for win in WINDOWS:
                v = make_bets(c, d, band, win)
                if len(v):
                    cache[(s, band, win)] = v
    menu = {k: v for k, v in cache.items() if k[0] == "fav_sq" and k[1] in MENU_BANDS and k[2] in MENU_WINDOWS}
    out["walk_forward"] = {}
    for label, pool, objectives in (("every setting", cache, ("money", "per_trade", "per_day")),
                                    ("small menu", menu, ("money",))):
        print(f"\nWALK-FORWARD over {label}: {len(pool):,} settings x (as is, minus the areas that lost)"
              f" ({time.time() - t1:.0f}s so far)", flush=True)
        out["walk_forward"][label] = walk(pool, cache[BASE], objectives, d)

    # ---- 3. the finalists, in sample ----------------------------------------------------------------------------
    out["finalists"] = {}
    print("\nFINALISTS (chosen after seeing every year, so in-sample), with a 1-day-late fill and double costs:")
    for s, band, win, drop in FINALISTS:
        v = make_bets(cands[s], d, band, win)
        v = v[~v.area.isin(drop)]
        late = make_bets(cands[s], d, band, win, lag=1)
        late = late[~late.area.isin(drop)]
        x = row(v, d, months, name((s, band, win), frozenset(drop)))
        x2 = B.settle(v, 2.0)
        x.update({"late": float(late.pnl.mean()), "cost_x2": float(x2.pnl.mean()),
                  "money": {f"{st:.2f}": money_run(v, d, st) for st in STAKES}})
        out["finalists"][x["label"]] = x
        print(show(x, 44))
        print(f"  {'':44s} late fill {100 * x['late']:+.1f}c, double costs {100 * x['cost_x2']:+.1f}c")
        for m in x["money"].values():
            print(f"  {'':44s} {fmt_money(m)} | year-end ${', $'.join(f'{e:.0f}' for e in m['year_end'].values())}")

    out_path.write_text(json.dumps(out, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    print(f"\nwrote {out_path} ({time.time() - t_start:.0f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
