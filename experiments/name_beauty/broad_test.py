"""Round 2 test: does how a company's name sounds line up with its stock returns, or with how investors treat it?

Universe: every S&P 500 member at each month-end, Dec 2021 to Nov 2026 (~485 a month, 554 companies).
Three sound scales, each from blind agents' word lists, each a phoneme-only model (sound.py):
  beauty (beautiful/ugly + pleasant/unpleasant), interest (interesting/boring x2), growth (growth/decline x2).
Returns test, per scale: each month, 5 equal-weight groups by name score, plain and within sectors; the spread is
top fifth minus bottom fifth over the next month. Bar set before running (2026-12-06, in the thread): within
sectors, spread > 0 with Newey-West t >= 2.4 (3 scales tested, so ~1-in-60 luck) and > 0 in both halves.
Investor channel, per scale: share turnover and price-to-sales on the name score, with sector, year and size
controls, standard errors clustered by company.
"""
import json, re, sys
from pathlib import Path
import numpy as np, pandas as pd

H = Path(__file__).parent; D = H / "data"; B = D / "broad"
sys.path.insert(0, str(H))
import sound
from build_universe import clean_shares

SCALES = {"beauty": [("words_beautiful.txt", "words_ugly.txt"), ("broad/words_pleasant.txt", "broad/words_unpleasant.txt")],
          "interest": [("broad/words_interesting_1.txt", "broad/words_boring_1.txt"),
                       ("broad/words_interesting_2.txt", "broad/words_boring_2.txt")],
          "growth": [("broad/words_growth_1.txt", "broad/words_decline_1.txt"),
                     ("broad/words_growth_2.txt", "broad/words_decline_2.txt")],
          # round 3 (João, 2026-12-07 00:09 UTC: "maybe a trustworthy sound matters too")
          "trustworthy": [("broad/words_trustworthy_1.txt", "broad/words_untrustworthy_1.txt"),
                          ("broad/words_trustworthy_2.txt", "broad/words_untrustworthy_2.txt")]}
# The first growth/decline agent never finished (it spent its whole output budget thinking, twice), so a scale
# uses the lists that exist; the run prints which.
SCALES = {k: [p for p in v if (Path(__file__).parent / "data" / p[0]).exists()] for k, v in SCALES.items()}
SCALES = {k: v for k, v in SCALES.items() if v}


def read(p):
    return [w.strip() for w in open(D / p) if re.fullmatch(r"[a-z]+", w.strip())]


def nw_se(x, lags=3):
    """Newey-West standard error of the mean (monthly spreads can be autocorrelated)."""
    e = np.asarray(x) - np.mean(x); n = len(e)
    s = (e @ e) / n
    for l in range(1, lags + 1):
        s += 2 * (1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / n
    return np.sqrt(s / n)


def spread_stats(sp):
    sp = np.asarray(sp); n = len(sp)
    se_nw = nw_se(sp)
    t_ols = sp.mean() / (sp.std(ddof=1) / np.sqrt(n))
    h = n // 2
    return dict(mean_pct=sp.mean() * 100, t=t_ols, t_nw=sp.mean() / se_nw, first_half_pct=sp[:h].mean() * 100,
                second_half_pct=sp[h:].mean() * 100, ann_pct=((1 + sp).prod() ** (12 / n) - 1) * 100)


def ols_cluster(y, X, groups):
    X = np.column_stack([np.ones(len(y)), X]); XtX = np.linalg.pinv(X.T @ X)
    b = XtX @ X.T @ y; e = y - X @ b
    meat = np.zeros((X.shape[1], X.shape[1]))
    for g in np.unique(groups):
        i = groups == g; s = X[i].T @ e[i]; meat += np.outer(s, s)
    G = len(np.unique(groups)); k = X.shape[1]; c = G / (G - 1) * (len(y) - 1) / (len(y) - k)
    V = c * XtX @ meat @ XtX
    return b[1], b[1] / np.sqrt(V[1, 1])


def main():
    u = pd.read_csv(B / "universe.csv", parse_dates=["month"])
    px = pd.read_csv(D / "adjclose.csv", index_col=0, parse_dates=True).ffill(limit=5)
    me = px.groupby(px.index.to_period("M")).apply(lambda x: x.index.max())
    mpx = px.loc[me.values]; mpx.index = mpx.index.to_period("M").to_timestamp("M")
    ret = mpx.pct_change().shift(-1)                                   # return over the NEXT month
    u["ret"] = [ret.at[m, t] if m in ret.index and t in ret.columns else np.nan for m, t in zip(u.month, u.price_ticker)]
    u = u[u.month <= "2026-10-31"].dropna(subset=["ret"])            # formation Dec 2021..Oct 2026 -> 59 months

    names = sorted(u.said.unique()); scores = {}; out = {"models": {}, "returns": {}, "investor": {}}
    for sc, pairs in SCALES.items():
        pos = sum((read(a) for a, _ in pairs), []); neg = sum((read(b) for _, b in pairs), [])
        print(f"{sc}:"); m, res, best = sound.fit_scale(pos, neg)
        out["models"][sc] = dict(cv_auc=res, picked=best, n_pos=len(set(pos)), n_neg=len(set(neg)))
        s = {n: sound.score_said(m, n) for n in names}; sound.save_cache()
        z = pd.Series(s); scores[sc] = (z - z.mean()) / z.std()
    S = pd.DataFrame(scores); S.index.name = "said"; S.to_csv(B / "name_scores_broad.csv")
    print("\nscale correlations across names:\n", S.corr().round(2).to_string())
    u = u.join(S, on="said")

    rng = np.random.default_rng(2026)
    tick = sorted(u.price_ticker.unique()); months = sorted(u.month.unique())
    G = [(g.price_ticker.values, g.sector.values, g.ret.values) for _, g in u.groupby("month")]
    def within_t(score):
        sp = []
        for tk, sec, rt in G:
            sv = np.array([score[t] for t in tk])
            pr = pd.Series(sv).groupby(sec).rank(pct=True).values
            o = np.argsort(pr + 1e-9 * np.arange(len(pr))); n = len(o); k = n // 5
            sp.append(rt[o[-k:]].mean() - rt[o[:k]].mean())
        sp = np.array(sp)
        return sp.mean() / nw_se(sp)
    N_PLACEBO = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    placebo = np.array([within_t(dict(zip(tick, rng.random(len(tick))))) for _ in range(N_PLACEBO)])
    np.save(B / "placebo_within_t.npy", placebo)
    print(f"\nplacebo ({N_PLACEBO} random fixed scores): within-sector top-bottom t, 5-95% "
          f"{np.percentile(placebo, 5):.2f}..{np.percentile(placebo, 95):.2f}; 1-in-60 bar t >= {np.percentile(placebo, 100 - 100/60):.2f}")

    # Stricter null: the same pipeline trained on SHUFFLED word labels. Its name scores keep all the structure a
    # sound model imposes (length, acronyms, word count) but no meaning, so it answers "is this scale better than
    # an arbitrary sound model?". Pooled vocabulary of every list, the same list sizes.
    vocab = sorted({w for pairs in SCALES.values() for a, b in pairs for w in read(a) + read(b)})
    N_SHUF = int(sys.argv[2]) if len(sys.argv) > 2 else 150
    said_of = u.drop_duplicates("price_ticker").set_index("price_ticker").said
    shuffled = []
    for k in range(N_SHUF):
        perm = list(np.random.default_rng(k).permutation(vocab)); h = len(perm) // 2
        mk = sound.model("logistic").fit(np.array([sound.phones(w) for w in perm], dtype=object),
                                         np.array([1] * h + [0] * (len(perm) - h)))
        sc_ = {n: sound.score_said(mk, n) for n in names}
        shuffled.append(within_t({t: sc_[said_of[t]] for t in tick}))
    shuffled = np.array(shuffled); np.save(B / "shuffled_within_t.npy", shuffled); sound.save_cache()
    print(f"shuffled-label models ({N_SHUF}): within-sector t, 5-95% {np.percentile(shuffled, 5):.2f}.."
          f"{np.percentile(shuffled, 95):.2f}; 1-in-60 bar t >= {np.percentile(shuffled, 100 - 100/60):.2f}")

    for sc in SCALES:
        rows = []
        for m, g in u.groupby("month"):
            q = pd.qcut(g[sc].rank(method="first"), 5, labels=False)
            pr = g.groupby("sector")[sc].rank(pct=True)
            qs = pd.qcut(pr.rank(method="first"), 5, labels=False)
            ic = g[sc].rank().corr(g["ret"].rank())
            rows.append(dict(month=m, **{f"q{i}": g.ret[q == i].mean() for i in range(5)},
                             **{f"s{i}": g.ret[qs == i].mean() for i in range(5)}, ic=ic))
        r = pd.DataFrame(rows).set_index("month")
        plain, neutral = spread_stats(r.q4 - r.q0), spread_stats(r.s4 - r.s0)
        ann = {f"q{i}": ((1 + r[f"q{i}"]).prod() ** (12 / len(r)) - 1) * 100 for i in range(5)}
        icm = r.ic.mean(); ict = icm / (r.ic.std(ddof=1) / np.sqrt(len(r)))
        beat = float((placebo < neutral["t_nw"]).mean()); beat_s = float((shuffled < neutral["t_nw"]).mean())
        passed = (neutral["t_nw"] >= 2.4 and neutral["first_half_pct"] > 0 and neutral["second_half_pct"] > 0
                  and beat >= 1 - 1 / 60 and beat_s >= 1 - 1 / 60)
        neutral["beats_placebo"] = beat; neutral["beats_shuffled"] = beat_s
        out["returns"][sc] = dict(plain=plain, within_sector=neutral, quintile_cagr_pct=ann, ic=icm, ic_t=ict,
                                  months=len(r), passed=bool(passed))
        r.to_csv(B / f"quintiles_{sc}.csv")
        print(f"\n[{sc}] {len(r)} months. Plain top-bottom: {plain['mean_pct']:+.2f}%/mo t={plain['t']:.2f} "
              f"(NW {plain['t_nw']:.2f}), halves {plain['first_half_pct']:+.2f}/{plain['second_half_pct']:+.2f}")
        print(f"   within sectors: {neutral['mean_pct']:+.2f}%/mo t={neutral['t']:.2f} (NW {neutral['t_nw']:.2f}), "
              f"halves {neutral['first_half_pct']:+.2f}/{neutral['second_half_pct']:+.2f}, {neutral['ann_pct']:+.1f}%/yr, "
              f"beats {beat*100:.1f}% of random scores and {beat_s*100:.1f}% of shuffled-label models -> "
              f"{'PASS' if passed else 'fail'}")
        print("   fifths per year (worst..best):", {k: round(v, 1) for k, v in ann.items()}, f"rank IC {icm:+.3f} t={ict:.2f}")

    # investor channel: turnover and price-to-sales vs the name score
    try:
        vol = pd.read_csv(B / "monthly_volume.csv", index_col=0, parse_dates=True)
        vol.index = vol.index.to_period("M").to_timestamp("M")
        close = pd.read_csv(D / "close.csv", index_col=0, parse_dates=True)
        shm = {}
        for t, s in clean_shares(close).items():
            shm[t] = s
        cl_me = close.loc[me.values]; cl_me.index = cl_me.index.to_period("M").to_timestamp("M")
        uu = pd.read_csv(B / "universe.csv", parse_dates=["month"]).join(S, on="said")
        rows = []
        for r_ in uu.itertuples():
            t = r_.price_ticker
            if t not in shm or t not in vol.columns or r_.month not in vol.index:
                continue
            s = shm[t]; k = s.index.searchsorted(r_.month, side="right") - 1
            sh = s.iloc[max(k, 0)]
            v, c = vol.at[r_.month, t], cl_me.at[r_.month, t] if t in cl_me.columns else np.nan
            if not (v > 0 and c > 0 and sh > 0):
                continue
            rows.append(dict(t=t, year=r_.month.year, sector=r_.sector, turnover=v / sh, mcap=sh * c,
                             **{sc: getattr(r_, sc) for sc in SCALES}))
        T = pd.DataFrame(rows).groupby(["t", "year"]).agg(
            turnover=("turnover", "mean"), mcap=("mcap", "mean"), sector=("sector", "first"),
            **{sc: (sc, "first") for sc in SCALES}).reset_index()
        rev = pd.read_csv(B / "revenue_yearly.csv", parse_dates=["fiscal_end"])
        rev["year"] = rev.fiscal_end.dt.year
        rev = rev.sort_values("fiscal_end").groupby(["ticker", "year"]).revenue.last().reset_index()
        T = T.merge(rev.rename(columns={"ticker": "t"}), on=["t", "year"], how="left")
        T["ps"] = T.mcap / T.revenue
        dummies = pd.get_dummies(T[["sector"]].astype(str).assign(year=T.year.astype(str)), drop_first=True).astype(float)
        for dep in ("turnover", "ps"):
            ok = T[dep].gt(0) & T.mcap.gt(0)
            for sc in SCALES:
                X = np.column_stack([T.loc[ok, sc], np.log(T.loc[ok, "mcap"]), dummies[ok].values])
                b, t = ols_cluster(np.log(T.loc[ok, dep].values), X, T.loc[ok, "t"].values)
                out["investor"].setdefault(dep, {})[sc] = dict(pct_per_sd=(np.exp(b) - 1) * 100, t=t,
                                                                n=int(ok.sum()))
        print("\ninvestor channel (per 1 SD of name score, controls: sector, year, size; clustered by company):")
        for dep, d in out["investor"].items():
            print(f"   {dep}: " + ", ".join(f"{sc} {v['pct_per_sd']:+.1f}% (t={v['t']:.2f})" for sc, v in d.items())
                  + f"  n={list(d.values())[0]['n']}")
    except FileNotFoundError as e:
        print("investor data missing:", e)
    json.dump(out, open(B / "results_broad.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
