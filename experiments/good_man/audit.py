"""Hindsight audit of the best model (João, 2026-12-07 03:17 UTC: "are we sure the data we use for the rankings isn't
future hindsight on our trades?").

1. Delay: the trade at month m uses the score from month m-1 or m-3, so every input is 1 or 3 months older than in
   the backtest (accounts then count 120 or 180 days after the fiscal year ends, not 90). A result built on data that
   arrived later than we assumed would fade here.
2. Rebuild SPY: every member we have, weighted by its market value at the time (shares known then x price then),
   rebalanced monthly. It should track the real SPY if our sizes and prices are right.
3. Capped S&P: the same rebuild with the 5% limit per stock, the fair no-score baseline for the capped best fifth.
4. The limit itself: 3%, 4%, 5%, 7.5%, 10% and none, so 5% is not a lucky pick.
5. The S&P minus its worst names (03:25 UTC, after seeing 1-4): year by year the size-weighted best fifth trailed SPY
   in 2023-24, while the worst fifth lagged every year, so the steady skill may be spotting the bad ones. Each sector
   minus its worst fifth (a holding stays while above the bottom 10%, a new name needs to be above the bottom 20%),
   and minus its worst two fifths; size-weighted, 5% limit.
Usage: python3 audit.py   (writes data/audit.json)
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

H = Path(__file__).parent; D = H / "data"
sys.path.insert(0, str(H))
import portfolio as P
from models import account_table, broad_table
from test import spread_stats, LAST

KEY = "money2"


def delayed(A, key, k):
    """The score each company had k months earlier (NaN where it had none), on this month's members."""
    if k == 0:
        return A
    piv = A.pivot_table(index="month", columns="ticker", values=key).shift(k)
    s = piv.stack().rename(key + "_d")
    out = A.drop(columns=[key]).join(s, on=["month", "ticker"]).rename(columns={key + "_d": key})
    return out


def run(T, px, irx, key, start, **kw):
    hist = P.pick_fifth(T, px, key, **kw)
    nav, turn = P.simulate_w(hist, px)
    st = P.stats(nav.loc[start:], irx)
    reb = sorted(hist)
    st["holdings"] = float(np.mean([len(hist[d]) for d in reb]))
    st["names_changed_per_month"] = float(np.mean([len(set(hist[b].index) - set(hist[a].index))
                                                   for a, b in zip(reb, reb[1:])]))
    st["turnover_one_way_per_year"] = float(np.mean(turn[1:]) / 2 * 12)
    st["max_weight_now"] = float(hist[reb[-1]].max())
    return {k: round(float(v), 4) for k, v in st.items()}, nav


def main():
    px, irx = P.load_px()
    ret = P.next_month_returns(px)
    caps = P.load_caps()
    A, _ = account_table()
    B, _ = broad_table()
    out = {}
    common = "2023-06-30"                                          # every variant has a score by then

    print("1. Delay test (Financials, best fifth vs worst fifth; size-weighted, 5% limit; from", common, ")")
    out["delay"] = {}
    for k in [0, 1, 3]:
        T = delayed(A, KEY, k).dropna(subset=[KEY])
        f = P.fifths(T[T.month <= LAST], ret, KEY).dropna(how="all")
        sp = spread_stats((f.q4 - f.q0).values)
        best, _ = run(T, px, irx, KEY, common, caps=caps, max_w=0.05)
        worst, _ = run(T, px, irx, KEY, common, caps=caps, max_w=0.05, worst=True)
        out["delay"][k] = dict(fifths_t=round(sp["t_nw"], 2), spread_pct_month=round(sp["mean_pct"], 3),
                               best=best, worst=worst)
        print(f"  {k} month(s) older: fifths t {sp['t_nw']:+.2f} | best {best['cagr']*100:+.1f}%/yr sh "
              f"{best['sharpe']:.2f} dd {best['maxdd']*100:.1f} | worst {worst['cagr']*100:+.1f}%/yr")

    print("2-3. Rebuilt S&P from our own data (every member with a size, monthly), from 2023-03-31")
    out["rebuild"] = {}
    for tname, T, key in [("all members", B.assign(one=1.0), "one"), ("members with accounts", A.assign(one=1.0), "one")]:
        for lim in [None, 0.05]:
            st, _ = run(T, px, irx, key, "2023-03-31", caps=caps, top=1.0, keep=1.0, max_w=lim)
            name = f"{tname}, {'5% limit' if lim else 'no limit'}"
            out["rebuild"][name] = st
            print(f"  {name:36s} {st['cagr']*100:+.1f}%/yr vol {st['vol']*100:.1f} sh {st['sharpe']:.2f} "
                  f"dd {st['maxdd']*100:.1f}  ({st['holdings']:.0f} names, largest now {st['max_weight_now']*100:.1f}%)")
    for b in ["SPY", "QQQ", "RSP"]:
        nav = px[b].loc["2023-03-31":].dropna()
        st = {k: round(float(v), 4) for k, v in P.stats(nav, irx).items()}
        out["rebuild"][b] = st
        print(f"  {b:36s} {st['cagr']*100:+.1f}%/yr vol {st['vol']*100:.1f} sh {st['sharpe']:.2f} dd {st['maxdd']*100:.1f}")

    print("4. The per-stock limit (Financials best fifth, size-weighted), from 2023-03-31")
    out["limit"] = {}
    T = A.dropna(subset=[KEY])
    for lim in [0.03, 0.04, 0.05, 0.075, 0.10, None]:
        best, _ = run(T, px, irx, KEY, "2023-03-31", caps=caps, max_w=lim)
        worst, _ = run(T, px, irx, KEY, "2023-03-31", caps=caps, max_w=lim, worst=True)
        out["limit"][str(lim)] = dict(best=best, worst=worst)
        print(f"  limit {str(lim):5s} best {best['cagr']*100:+.1f}%/yr sh {best['sharpe']:.2f} dd {best['maxdd']*100:.1f} "
              f"({best['holdings']:.0f} names, {best['names_changed_per_month']:.1f} new a month, turnover "
              f"{best['turnover_one_way_per_year']*100:.0f}%/yr) | worst {worst['cagr']*100:+.1f}%/yr")

    print("5. The S&P minus its worst names (Financials; size-weighted, 5% limit), from 2023-03-31; year by year")
    out["minus_worst"] = {}
    navs = {}
    for name, kw in [("best fifth", dict(top=0.2, keep=0.3)), ("minus worst fifth", dict(top=0.8, keep=0.9)),
                     ("minus worst two fifths", dict(top=0.6, keep=0.7)), ("worst fifth", dict(worst=True))]:
        st, navs[name] = run(T, px, irx, KEY, "2023-03-31", caps=caps, max_w=0.05, **kw)
        out["minus_worst"][name] = st
        print(f"  {name:24s} {st['cagr']*100:+.1f}%/yr vol {st['vol']*100:.1f} sh {st['sharpe']:.2f} dd "
              f"{st['maxdd']*100:.1f} ({st['holdings']:.0f} names, turnover {st['turnover_one_way_per_year']*100:.0f}%/yr)")
    st, navs["S&P, 5% limit (no score)"] = run(A.assign(one=1.0), px, irx, "one", "2023-03-31", caps=caps, top=1.0,
                                               keep=1.0, max_w=0.05)
    navs["SPY"] = px["SPY"]
    X = pd.DataFrame(navs).loc["2023-03-31":].dropna(); X = X / X.iloc[0]
    ye = X.groupby(X.index.year).last(); prev = pd.concat([X.iloc[[0]], ye.iloc[:-1]]); prev.index = ye.index
    yr = (ye / prev - 1) * 100
    out["by_year_pct"] = yr.round(2).to_dict()
    print(yr.round(1).T.to_string())
    rel = X["minus worst fifth"] / X["SPY"]
    print(f"  minus worst fifth ahead of SPY on {(rel > 1).mean()*100:.0f}% of days; best fifth on "
          f"{(X['best fifth'] / X['SPY'] > 1).mean()*100:.0f}%")
    json.dump(out, open(D / "audit.json", "w"), indent=1)


if __name__ == "__main__":
    main()
