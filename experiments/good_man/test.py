"""Good Man Theory: the pre-registered test (rules in PREREG.md, fixed before any run).

Each month-end from 2023-03-31 to 2026-10-31, every S&P 500 member with usable yearly accounts gets five grades,
each a within-sector percentile: Money (the gate), Trust, Wisdom, Vision, Looks. Good Man = gate passers (top half
of the sector on Money) above everyone else, then the mean of Trust, Wisdom, Vision and Looks. Rich Man = Money
alone. Fifths within sectors, held one month; the spread is the best fifth minus the worst fifth.
Usage: python3 test.py [n_placebo=1000]
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

H = Path(__file__).parent; D = H / "data"
NB = H.parent / "name_beauty"; NBD = NB / "data"
sys.path.insert(0, str(NB))
from build_universe import clean_shares          # Yahoo share counts on today's split basis, glitches removed
from backtest import select, simulate, stats, bench

LAG = pd.Timedelta(days=90)                      # a fiscal year's accounts count 90 days after its year end
FIRST, LAST = pd.Timestamp("2023-03-31"), pd.Timestamp("2026-10-31")
GRADES = {"money": ["pretax_margin", "fcf_margin", "net_cash"],
          "trust": ["accruals", "dilution", "leverage"],
          "wisdom": ["gross_prof", "roa"],
          "vision": ["reinvest", "sales_growth"],
          "looks": ["beauty"]}
LOWER_BETTER = {"accruals", "dilution", "leverage"}


def nw_se(x, lags=3):
    e = np.asarray(x) - np.mean(x); n = len(e); s = (e @ e) / n
    for l in range(1, lags + 1):
        s += 2 * (1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / n
    return np.sqrt(s / n)


def spread_stats(sp):
    sp = np.asarray(sp); n = len(sp); h = n // 2
    return dict(mean_pct=sp.mean() * 100, t_nw=sp.mean() / nw_se(sp), first_half_pct=sp[:h].mean() * 100,
                second_half_pct=sp[h:].mean() * 100, ann_pct=((1 + sp).prod() ** (12 / n) - 1) * 100,
                months=n, positive_months=int((sp > 0).sum()))


def load_accounts():
    a = pd.read_csv(D / "accounts.csv", parse_dates=["fiscal_end"])
    w = a.pivot_table(index=["ticker", "fiscal_end"], columns="field", values="value", aggfunc="last")
    return {t: g.droplevel(0).sort_index() for t, g in w.groupby(level=0)}


def measures(acc, t, m, shares, splits):
    """Raw measures for ticker t at month-end m from its latest usable fiscal year (None if none usable)."""
    g = acc.get(t)
    if g is None or "TotalRevenue" not in g:
        return None
    ok = g[(g.index + LAG <= m) & g.TotalRevenue.notna()]
    if ok.empty:
        return None
    F = ok.index[-1]; r = ok.iloc[-1]
    v = lambda f: r.get(f, np.nan)
    rev, ta = v("TotalRevenue"), v("TotalAssets")
    rev = rev if rev > 0 else np.nan
    ta = ta if ta > 0 else np.nan
    fcf = v("FreeCashFlow")
    if np.isnan(fcf):
        fcf = v("OperatingCashFlow") + v("CapitalExpenditure")
    cash = v("CashCashEquivalentsAndShortTermInvestments")
    if np.isnan(cash):
        cash = v("CashAndCashEquivalents")
    rd = v("ResearchAndDevelopment"); rd = 0.0 if np.isnan(rd) else rd
    capex = v("CapitalExpenditure")
    prev = ok[(ok.index <= F - pd.Timedelta(days=300)) & (ok.index >= F - pd.Timedelta(days=430))]
    growth = v("TotalRevenue") / prev.TotalRevenue.iloc[-1] - 1 if len(prev) and prev.TotalRevenue.iloc[-1] > 0 else np.nan
    # dilution: 12-month change in split-adjusted shares outstanding (point in time)
    dil = np.nan
    s = shares.get(t)
    if s is not None and len(s):
        now = s[s.index <= m]; then = s[s.index <= m - pd.DateOffset(months=12)]
        if len(now) and len(then) and (m - now.index[-1]).days <= 120 and (m - pd.DateOffset(months=12) - then.index[-1]).days <= 120:
            dil = now.iloc[-1] / then.iloc[-1] - 1
    if np.isnan(dil) and len(prev) and "OrdinarySharesNumber" in g:     # fallback: balance-sheet share counts
        n1, n0 = v("OrdinarySharesNumber"), g.OrdinarySharesNumber.get(prev.index[-1], np.nan)
        sp = splits[(splits.ticker == t) & (splits.date > prev.index[-1]) & (splits.date <= F)]
        n0 = n0 * sp.ratio.prod() if len(sp) else n0
        if n1 > 0 and n0 > 0:
            dil = n1 / n0 - 1
    return dict(fiscal_end=F, pretax_margin=v("PretaxIncome") / rev, fcf_margin=fcf / rev,
                net_cash=(cash - v("TotalDebt")) / ta, accruals=(v("NetIncome") - v("OperatingCashFlow")) / ta,
                dilution=dil, leverage=v("TotalDebt") / ta, gross_prof=v("GrossProfit") / ta,
                roa=v("PretaxIncome") / ta, reinvest=(rd + abs(capex)) / rev if not np.isnan(capex) else np.nan,
                sales_growth=growth)


def grade_month(df):
    """Within-sector percentiles -> five grades -> Good Man and Rich Man keys (df: one month's members)."""
    out = df.copy()
    for col in sum(GRADES.values(), []):
        x = -df[col] if col in LOWER_BETTER else df[col]
        out["p_" + col] = x.groupby(df.sector).rank(pct=True)          # NaN stays NaN (skipped)
    for gname, cols in GRADES.items():
        out[gname] = out[["p_" + c for c in cols]].mean(axis=1, skipna=True)
    out["money_pct"] = out.money.groupby(out.sector).rank(pct=True)
    out["gate"] = (out.money_pct >= 0.5).astype(float)
    out["soft"] = out[["trust", "wisdom", "vision", "looks"]].mean(axis=1, skipna=True)
    out["good_man"] = out.gate + out.soft
    out["rich_man"] = out.money
    out["no_gate"] = out[list(GRADES)].mean(axis=1, skipna=True)
    return out


def fifths(G, key):
    """Within-sector fifths by `key`; returns a DataFrame month x q0..q4 of equal-weight next-month returns."""
    rows = {}
    for m, g in G.groupby("month"):
        g = g.dropna(subset=[key, "ret"])
        q = g.groupby("sector")[key].transform(
            lambda x: pd.qcut(x.rank(method="first"), 5, labels=False) if len(x) >= 5 else np.nan)
        rows[m] = {f"q{i}": g.ret[q == i].mean() for i in range(5)}
    return pd.DataFrame(rows).T


def main():
    n_placebo = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    u = pd.read_csv(NBD / "broad" / "universe.csv", parse_dates=["month"])
    looks = pd.read_csv(NBD / "broad" / "name_scores_broad.csv").set_index("said").beauty
    px = pd.read_csv(NBD / "adjclose.csv", index_col=0, parse_dates=True).sort_index()
    pxf = px.ffill(limit=5)
    me = pxf.groupby(pxf.index.to_period("M")).apply(lambda x: x.index.max())
    mpx = pxf.loc[me.values]; mpx.index = mpx.index.to_period("M").to_timestamp("M")
    ret = mpx.pct_change().shift(-1)
    close = pd.read_csv(NBD / "close.csv", index_col=0, parse_dates=True)
    shares = clean_shares(close)
    splits = pd.read_csv(NBD / "splits.csv", parse_dates=["date"])
    acc = load_accounts()

    months = [m for m in sorted(u.month.unique()) if FIRST <= m]
    rows, coverage = [], {}
    for m in months:
        g = u[u.month == m]
        n_ok = 0
        for r in g.itertuples():
            ms = measures(acc, r.price_ticker, m, shares, splits)
            if ms is None:
                continue
            n_ok += 1
            rt = ret.at[m, r.price_ticker] if (m in ret.index and r.price_ticker in ret.columns) else np.nan
            rows.append(dict(month=m, ticker=r.price_ticker, name=r.name, sector=r.sector, said=r.said,
                             beauty=looks.get(r.said, np.nan), ret=rt, **ms))
        coverage[str(m.date())] = (n_ok, len(g))
    A = pd.DataFrame(rows)
    G = pd.concat([grade_month(g) for _, g in A.groupby("month")])
    G.to_csv(D / "grades.csv", index=False)
    T = G[G.month <= LAST]                                               # formation months with a full next month
    print("coverage (ranked / members):", {k: v for i, (k, v) in enumerate(coverage.items()) if i % 6 == 0})
    print("measure availability (% of ranked rows):",
          {c: round(T[c].notna().mean() * 100) for c in sum(GRADES.values(), [])})

    res = {"coverage": coverage, "scores": {}}
    F = {}
    for key in ["good_man", "rich_man", "no_gate", *GRADES]:
        f = fifths(T, key); F[key] = f
        st = spread_stats((f.q4 - f.q0).values)
        st["fifth_ann_pct"] = {c: ((1 + f[c]).prod() ** (12 / len(f)) - 1) * 100 for c in f}
        res["scores"][key] = st
        print(f"{key:9s} best-worst {st['mean_pct']:+.2f}%/mo  NW t {st['t_nw']:+.2f}  halves "
              f"{st['first_half_pct']:+.2f}/{st['second_half_pct']:+.2f}  fifths %/yr worst..best "
              + " ".join(f"{v:+.1f}" for v in st["fifth_ann_pct"].values()))
    ew = T.groupby("month").ret.mean()
    res["ew_ann_pct"] = ((1 + ew).prod() ** (12 / len(ew)) - 1) * 100

    # placebo: Good Man ranks shuffled within each sector every month
    rng = np.random.default_rng(2026)
    per = []
    for m, g in T.dropna(subset=["good_man", "ret"]).groupby("month"):
        per.append([(grp.ret.values) for _, grp in g.groupby("sector") if len(grp) >= 5])
    ts, QC = [], {}
    for _ in range(n_placebo):
        sp = []
        for secs in per:
            hi, lo = [], []
            for rv in secs:
                q = QC.get(len(rv))
                if q is None:                                         # the same bins as fifths()
                    q = QC[len(rv)] = pd.qcut(np.arange(1, len(rv) + 1), 5, labels=False)
                o = rng.permutation(len(rv)); hi.append(rv[o][q == 4]); lo.append(rv[o][q == 0])
            sp.append(np.concatenate(hi).mean() - np.concatenate(lo).mean())
        ts.append(np.mean(sp) / nw_se(sp))
    ts = np.array(ts); np.save(D / "placebo_t.npy", ts)
    gm = res["scores"]["good_man"]
    beat = float((ts < gm["t_nw"]).mean())
    gm_best = (1 + F["good_man"].q4).prod() - 1; rich_best = (1 + F["rich_man"].q4).prod() - 1
    checks = {"1_t_at_least_2": gm["t_nw"] >= 2.0,
              "2_both_halves_positive": gm["first_half_pct"] > 0 and gm["second_half_pct"] > 0,
              "3_beats_95pct_of_placebo": beat >= 0.95,
              "4_beats_rich_man": gm_best > rich_best}
    res["win"] = dict(placebo_beaten=beat, placebo_t_95=float(np.percentile(ts, 95)),
                      good_man_best_total_pct=gm_best * 100, rich_man_best_total_pct=rich_best * 100,
                      checks={k: bool(v) for k, v in checks.items()}, passed=bool(all(checks.values())))
    print(f"\nplacebo 95th pct t {np.percentile(ts, 95):.2f}; Good Man beats {beat*100:.1f}% of placebos")
    print(f"best fifth total: Good Man {gm_best*100:+.1f}% vs Rich Man {rich_best*100:+.1f}%  (EW all "
          f"{((1+ew).prod()-1)*100:+.1f}%)")
    print("checks:", checks, "->", "PASS" if res["win"]["passed"] else "no edge")

    # the story portfolio: 10 best men among the 100 largest, round 1's buffer, from 2023-03-31
    cap = pd.read_csv(NBD / "monthly_caps.csv", index_col=0, parse_dates=True)
    last = px.index[-1]
    reb = [d for d in cap.index if FIRST <= d and d != last]
    key = G.set_index(["month", "ticker"]).good_man
    key = key[~key.index.duplicated()]
    def score(t, d):                      # d is a trading day; the grades are keyed by calendar month-end
        v = key.get((d + pd.offsets.MonthEnd(0), t), np.nan)
        return -1e9 if pd.isna(v) else v
    h = select(cap.loc[reb], score)
    nav, turn = simulate(h, px)
    irx = pd.read_csv(NBD / "irx.csv", index_col=0, parse_dates=True).iloc[:, 0]
    navs = {"Good Man 10": nav}
    ew100 = {d: list(cap.loc[d].dropna().sort_values(ascending=False).index[:100]) for d in reb}
    navs["Equal-weight top 100"], _ = simulate(ew100, px)
    for b in ["QQQ", "SPY"]:
        navs[b] = bench(px, b, reb[0])
    N = pd.DataFrame(navs); N.to_csv(D / "story_navs.csv")
    res["story"] = {k: stats(v.dropna(), irx) for k, v in navs.items()}
    res["story_holdings_now"] = {str(reb[-1].date()): h[reb[-1]]}
    res["story_changes_per_month"] = float(np.mean([len(set(h[b]) - set(h[a])) for a, b in zip(reb, reb[1:])]))
    print("\nstory portfolio (from", reb[0].date(), "):")
    print(pd.DataFrame(res["story"]).T.to_string(float_format=lambda x: f"{x:.3f}"))
    print("held now:", h[reb[-1]])
    json.dump(res, open(D / "results.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
