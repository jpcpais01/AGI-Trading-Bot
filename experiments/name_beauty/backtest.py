"""Backtest: hold the 10 best-sounding names among the 100 most valuable US companies, Jan 2022 -> now.

Monthly at each month-end close: rank the top 100 by market cap (point in time), rank them by name beauty, hold 10
equal-weight. Buffer: a holding stays while it is still in the top 120 by market cap AND still in the top 15 by
beauty among the top 100; empty slots go to the best-sounding names not held. Fees: 10 bp on every dollar traded.
Baselines: equal-weight top 100 (same universe, same fees: isolates the name), QQQ and SPY (total return).
Placebo: the same rules with random name scores (1,000 draws), to see where real beauty lands.
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

H = Path(__file__).parent
D = H / "data"
COST = 10 / 1e4


def load():
    px = pd.read_csv(D / "adjclose.csv", index_col=0, parse_dates=True).sort_index()
    cap = pd.read_csv(D / "monthly_caps.csv", index_col=0, parse_dates=True)
    names = pd.read_csv(D / "name_scores.csv")
    irx = pd.read_csv(D / "irx.csv", index_col=0, parse_dates=True).iloc[:, 0] if (D / "irx.csv").exists() else None
    return px, cap, names, irx


def score_table(names, col="score"):
    """ticker -> [(valid_until or None, score)], so a renamed company is scored by the name it had at the time."""
    tab = {}
    for r in names.itertuples():
        tab.setdefault(r.ticker, []).append((pd.Timestamp(r.valid_until) if isinstance(r.valid_until, str) else None,
                                             getattr(r, col)))
    for t in tab:
        tab[t].sort(key=lambda x: (x[0] is None, x[0]))
    def f(t, d):
        for until, s in tab[t]:
            if until is None or d <= until:
                return s
    return f


def select(cap, score, n=10, keep_beauty=15, top=100, keep_cap=120, worst=False):
    hold, out = [], {}
    sign = -1 if worst else 1
    for d in cap.index:
        r = cap.loc[d].dropna().rank(ascending=False, method="first")
        u = sorted(r[r <= top].index)
        sc = {t: sign * score(t, d) for t in u}
        order = sorted(u, key=lambda t: (-sc[t], t))
        keep = []
        for t in hold:
            if r.get(t, 1e9) > keep_cap:
                continue
            s = sign * score(t, d)
            if sum(sc[x] > s for x in u if x != t) + 1 <= keep_beauty:
                keep.append(t)
        out[d] = keep + [t for t in order if t not in keep][: n - len(keep)]
        hold = out[d]
    return out


def simulate(hist, px):
    """Daily NAV: equal weight at each rebalance, weights drift in between, fees on every dollar traded."""
    reb = sorted(hist)
    px = px.ffill(limit=5)
    nav, w, parts, turn = 1.0, pd.Series(dtype=float), [], []
    for i, d in enumerate(reb):
        tgt = pd.Series(1 / len(hist[d]), index=hist[d])
        t = tgt.subtract(w, fill_value=0).abs().sum()
        turn.append(t)
        nav *= 1 - COST * t
        end = reb[i + 1] if i + 1 < len(reb) else px.index[-1]
        seg = px.loc[d:end, tgt.index]
        rel = seg / seg.iloc[0]
        port = (rel * tgt).sum(axis=1)
        parts.append(nav * port.iloc[(1 if i else 0):])
        nav *= port.iloc[-1]
        w = rel.iloc[-1] * tgt / port.iloc[-1]
    s = pd.concat(parts)
    return s[~s.index.duplicated()], np.array(turn)


def bench(px, t, start):
    s = px[t].loc[start:].dropna()
    return s / s.iloc[0]


def stats(nav, irx=None):
    r = nav.pct_change().dropna()
    yrs = (nav.index[-1] - nav.index[0]).days / 365.25
    rf = 0.0 if irx is None else (irx.reindex(r.index).ffill().bfill() / 100 / 252)
    ex = r - rf
    return dict(cagr=(nav.iloc[-1] / nav.iloc[0]) ** (1 / yrs) - 1, total=nav.iloc[-1] / nav.iloc[0] - 1,
                vol=r.std() * np.sqrt(252), sharpe=ex.mean() / r.std() * np.sqrt(252),
                maxdd=(nav / nav.cummax() - 1).min())


def paths_monthly(h, reb, R):
    """Month-end NAV path (same NAV as simulate() at every month-end), fast enough for 1,000 placebo runs."""
    nav, w, path = 1.0, {}, [1.0]
    for i, d in enumerate(reb):
        hh = h[d]; tgt = {t: 1 / len(hh) for t in hh}
        nav *= 1 - COST * sum(abs(tgt.get(t, 0) - w.get(t, 0)) for t in set(tgt) | set(w))
        g = {t: 1 + R[i].get(t, 0.0) for t in hh}
        mm = sum(tgt[t] * g[t] for t in hh); nav *= mm
        w = {t: tgt[t] * g[t] / mm for t in hh}
        path.append(nav)
    return np.array(path)


if __name__ == "__main__":
    px, cap, names, irx = load()
    last = px.index[-1]
    reb = [d for d in cap.index if d != last]          # rebalance at month-ends; the last close only marks to market
    capr = cap.loc[reb]
    yrs = (last - reb[0]).days / 365.25
    res, navs, holds = {}, {}, {}
    for key, col, kw in [("Beautiful 10", "score", {}), ("Ugly 10", "score", {"worst": True}),
                         ("Beautiful 10 (listed names)", "score_listed", {}),
                         ("Beautiful 20", "score", {"n": 20, "keep_beauty": 30})]:
        h = select(capr, score_table(names, col), **kw)
        nav, turn = simulate(h, px)
        res[key] = {**stats(nav, irx), "turnover_yr": turn[1:].sum() / yrs / 2,
                    "changes_per_month": np.mean([len(set(h[b]) - set(h[a])) for a, b in zip(reb, reb[1:])])}
        navs[key], holds[key] = nav, h
    ew = {d: list(cap.loc[d].dropna().sort_values(ascending=False).index[:100]) for d in reb}
    nav, turn = simulate(ew, px)
    res["Equal-weight top 100"] = {**stats(nav, irx), "turnover_yr": turn[1:].sum() / yrs / 2}
    navs["Equal-weight top 100"] = nav
    for b in ["QQQ", "SPY"]:
        navs[b] = bench(px, b, reb[0]); res[b] = stats(navs[b], irx)
    N = pd.DataFrame(navs)
    N.to_csv(D / "navs.csv")
    today = select(cap, score_table(names, "score"))
    json.dump({"dates": [str(d.date()) for d in reb], **{k: [h[d] for d in reb] for k, h in holds.items()},
               "today": {str(d.date()): today[d] for d in list(today)[-2:]}}, open(D / "holdings.json", "w"), indent=0)
    tab = pd.DataFrame(res).T
    print(tab.to_string(float_format=lambda x: f"{x:.3f}"))

    me = N.loc[reb[1:] + [last]]
    mr = me.pct_change().dropna()
    for k in ["Beautiful 10", "Ugly 10"]:
        ex = mr[k] - mr["Equal-weight top 100"]
        print(f"{k}: monthly excess vs EW100 mean {ex.mean()*100:+.2f}%  t={ex.mean()/ex.std()*np.sqrt(len(ex)):.2f}  "
              f"beat it in {int((ex>0).sum())}/{len(ex)} months")

    # placebo: the same rules with a random, fixed score per company
    px2 = px.ffill(limit=5)
    R = [((px2.loc[b] / px2.loc[a]) - 1).dropna().to_dict() for a, b in zip(reb, reb[1:] + [last])]
    real = paths_monthly(holds["Beautiful 10"], reb, R)
    ugly = paths_monthly(holds["Ugly 10"], reb, R)
    tick = sorted(cap.columns)
    rng = np.random.default_rng(7)
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    sims = []
    for k in range(n):
        rs = dict(zip(tick, rng.random(len(tick))))
        sims.append(paths_monthly(select(capr, lambda t, d: rs[t]), reb, R))
    sims = np.array(sims)
    np.save(D / "placebo_paths.npy", sims)
    cg = sims[:, -1] ** (1 / yrs) - 1
    for k, p in [("Beautiful 10", real), ("Ugly 10", ugly)]:
        c = p[-1] ** (1 / yrs) - 1
        print(f"placebo ({n} random-name baskets): CAGR median {np.median(cg)*100:.1f}%, 5-95% "
              f"{np.percentile(cg,5)*100:.1f}%..{np.percentile(cg,95)*100:.1f}%; {k} {c*100:.1f}% beats "
              f"{(cg < c).mean()*100:.0f}% of them")
