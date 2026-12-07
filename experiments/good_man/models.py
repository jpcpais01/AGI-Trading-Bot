"""Good Man round 3 (João, 2026-12-07 00:02-00:09 UTC): combine the small edges, and judge every model as a
30-stock portfolio weighted by its ranking ("everything should always be like a portfolio, with like 30 positions,
all weighed by their good man ranking").

Designed after v1's results were known, so every choice here is in-sample: each model tried is logged in
README.md, and the placebo percentiles say how often pure chance does as well.

Pieces, each a percentile within the company's sector that month (S&P 500 members as they were, one row per
company, so GOOG/GOOGL count once):
- Sound: how the spoken name sounds on round 2's phoneme scales: beauty and interest (and João's trustworthy scale
  once its blind word lists exist), averaged, so a name needs all of them to rank high.
- Money v2 (João, 00:08: "the finance of a man is either growing a lot, or already big ... the money quality should
  mostly be defined by what you said there as trust"): four equal parts. Standing = the better of size (revenue)
  and growth (sales vs the year before, once two years are usable); profits backed by cash (low accruals); buybacks
  (a falling share count); low debt.
- Good Man v2: the top half of the sector on Money v2 (the gate), then Sound.
Each model gets within-sector fifths (equal weight, before fees, held a month) and a 30-stock portfolio
(portfolio.py) against SPY, QQQ and RSP (the equal-weight S&P 500).
Usage: python3 models.py
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

H = Path(__file__).parent; D = H / "data"; NBD = H.parent / "name_beauty" / "data"
sys.path.insert(0, str(H))
import portfolio as P
from test import spread_stats, load_accounts, grade_month, FIRST, LAST

SOUND_SCALES = ["beauty", "interest", "trustworthy"]          # the ones present in name_scores_broad.csv are used
BENCH = ["SPY", "QQQ", "RSP"]


def spct(df, col, lower_better=False):
    x = -df[col] if lower_better else df[col]
    return x.groupby([df.month, df.sector]).rank(pct=True)


def wmean(df, w):
    """Weighted mean of the available columns (a missing pillar is skipped, the others keep their ratios)."""
    num = sum(df[c].fillna(0) * k for c, k in w.items()); den = sum(df[c].notna() * k for c, k in w.items())
    return num / den.where(den > 0)


def sound_cols(df, scales):
    for sc in scales:
        df["p_" + sc] = spct(df, sc)
    df["sound2"] = df[["p_beauty", "p_interest"]].mean(axis=1)
    df["sound"] = df[["p_" + s for s in scales]].mean(axis=1)    # every sound scale available
    return df


def broad_table():
    """Every S&P 500 member, Dec 2021 to Nov 2026, with its name's sound scores."""
    U = pd.read_csv(NBD / "broad" / "universe.csv", parse_dates=["month"])
    N = pd.read_csv(NBD / "broad" / "name_scores_broad.csv").set_index("said")
    scales = [s for s in SOUND_SCALES if s in N]
    S = U.rename(columns={"price_ticker": "ticker"}).join(N[scales], on="said")
    S = S.sort_values(["month", "ticker"]).drop_duplicates(["month", "said"])
    return sound_cols(S, scales), scales


def account_table():
    """Members with usable accounts, Mar 2023 to Nov 2026: v1's grades re-ranked after de-duplication, plus v2."""
    G = pd.read_csv(D / "grades.csv", parse_dates=["month", "fiscal_end"])
    acc = load_accounts()
    G["revenue"] = [acc[t].at[fe, "TotalRevenue"] if t in acc and fe in acc[t].index else np.nan
                    for t, fe in zip(G.ticker, G.fiscal_end)]
    N = pd.read_csv(NBD / "broad" / "name_scores_broad.csv").set_index("said")
    scales = [s for s in SOUND_SCALES if s in N]
    keep = ["month", "ticker", "name", "sector", "said", "fiscal_end", "revenue", "pretax_margin", "fcf_margin",
            "net_cash", "accruals", "dilution", "leverage", "gross_prof", "roa", "reinvest", "sales_growth"]
    A = G[keep].join(N[scales], on="said").sort_values(["month", "ticker"]).drop_duplicates(["month", "said"])
    A = pd.concat([grade_month(g) for _, g in A.groupby("month")])           # v1 grades, re-ranked
    A = A.rename(columns={"good_man": "good_man_v1"})
    A = sound_cols(A, scales)
    A["p_revenue"] = spct(A, "revenue")
    A["standing"] = A[["p_revenue", "p_sales_growth"]].max(axis=1)           # big, or growing a lot
    A["money2"] = A[["standing", "p_accruals", "p_dilution", "p_leverage"]].mean(axis=1)
    A["gate2"] = (A.money2.groupby([A.month, A.sector]).rank(pct=True) >= 0.5).astype(float)
    A["good_man2"] = A.gate2 + A.sound
    A["good_man2_nogate"] = A[["money2", "sound"]].mean(axis=1)              # diagnostic: no gate
    # v3 (João, 00:13): three pillars, Financials (mostly trust) + Name (sound) + Vision (vision.py), each a
    # within-sector percentile, averaged; a missing pillar is skipped
    V = pd.read_csv(D / "vision.csv", parse_dates=["month"])
    A = A.merge(V, on=["month", "ticker"], how="left")
    A["p_vision_rev"], A["p_vision_mkt"] = spct(A, "vision_rev"), spct(A, "vision_mkt")
    A["p_fin"], A["p_name"] = spct(A, "money2"), spct(A, "sound")
    A["good_man3"] = A[["p_fin", "p_name", "p_vision_rev"]].mean(axis=1)
    A["good_man3_mkt"] = A[["p_fin", "p_name", "p_vision_mkt"]].mean(axis=1)
    A["good_man3_gate"] = (A.p_fin >= 0.5).astype(float) + A[["p_name", "p_vision_rev"]].mean(axis=1)
    # money-led (João's first framing, 2026-12-06: money "is the main one"): Financials counts twice
    A["good_man3_led"] = wmean(A, {"p_fin": 2, "p_name": 1, "p_vision_rev": 1})
    return A, scales


def evaluate(T, key, px, ret, irx, rf_m, label):
    """Within-sector fifths + the 30-stock portfolio for one score."""
    T = T.dropna(subset=[key])
    f = P.fifths(T[T.month <= LAST], ret, key).dropna(how="all")
    sp = spread_stats((f.q4 - f.q0).values)
    sp["fifths"] = {q: P.monthly_stats(f[q], rf_m) for q in f}
    hist = P.pick(T, px, key)
    nav, turn = P.simulate_w(hist, px)
    reb = sorted(hist)
    navs = {"30": nav}
    for name, kw in [("best fifth, equal", {}), ("worst fifth, equal", {"worst": True}),
                     ("best fifth, cap", {"caps": CAPS}), ("worst fifth, cap", {"caps": CAPS, "worst": True}),
                     ("best fifth, cap 5%", {"caps": CAPS, "max_w": 0.05}),
                     ("worst fifth, cap 5%", {"caps": CAPS, "worst": True, "max_w": 0.05})]:
        navs[name], _ = P.simulate_w(P.pick_fifth(T, px, key, **kw), px)
    out = dict(label=label, key=key, first=str(reb[0].date()), fifths_test=sp, portfolio=P.stats(nav, irx),
               fifth_portfolios={k: P.stats(v, irx) for k, v in navs.items() if k != "30"},
               names_changed_per_month=float(np.mean([len(set(hist[b].index) - set(hist[a].index))
                                                      for a, b in zip(reb, reb[1:])])),
               turnover_one_way_per_month=float(np.mean(turn[1:]) / 2),
               holdings_now={t: round(float(w), 4) for t, w in hist[reb[-1]].sort_values(ascending=False).items()})
    return out, f, navs


CAPS = P.load_caps()


def main():
    px, irx = P.load_px()
    ret = P.next_month_returns(px)
    rf_m = (irx.resample("ME").last() / 100 / 12)
    rf_m.index = rf_m.index.to_period("M").to_timestamp("M")
    B, scales_b = broad_table()
    A, scales_a = account_table()
    assert B.month.isin(ret.index).all() and A.month.isin(ret.index).all()
    print("sound scales:", scales_b, "| broad rows", len(B), "| account rows", len(A))

    runs = [  # (table, key, label, start)
        (B, "sound2", "Sound: beautiful + interesting (since 2022)", None),
        (B, "sound", "Sound: every scale (since 2022)", None),
        (A, "good_man_v1", "Good Man v1", None),
        (A, "trust", "Trust (accounts)", None),
        (A, "money2", "Money v2 (big or growing + trust)", None),
        (A, "standing", "Standing alone (big or growing)", None),
        (A, "sound", "Sound (since Mar 2023)", None),
        (A, "good_man2", "Good Man v2 (Money v2 gate, then sound)", None),
        (A, "good_man2_nogate", "Money v2 + sound, no gate", None),
        (A, "vision_rev", "Vision (revenue growth world)", None),
        (A, "vision_mkt", "Vision (market-value growth world)", None),
        (A, "good_man3", "Good Man v3 (financials + name + vision)", None),
        (A, "good_man3_mkt", "Good Man v3, market-value vision", None),
        (A, "good_man3_gate", "Good Man v3, financials gate", None),
        (A, "good_man3_led", "Good Man v3, financials count twice", None),
    ]
    if scales_b == ["beauty", "interest"]:
        runs = [r for r in runs if r[1] != "sound" or r[0] is A]        # 'sound' == 'sound2' until a 3rd scale
    res, F, NAV = {}, {}, {}
    for T, key, label, _ in runs:
        tag = label
        r, f, navs = evaluate(T, key, px, ret, irx, rf_m, label)
        res[tag], F[tag], NAV[tag] = r, f, navs["30"]
        for k, v in navs.items():
            if k != "30":
                NAV[f"{tag} | {k}"] = v
        s, p = r["fifths_test"], r["portfolio"]
        fe, fc, fw = (r["fifth_portfolios"][k] for k in ("best fifth, equal", "best fifth, cap", "worst fifth, cap"))
        print(f"{label:44s} fifths best {s['fifths']['q4']['ann']*100:+5.1f}%/yr worst {s['fifths']['q0']['ann']*100:+5.1f}"
              f"  spread {s['mean_pct']:+.2f}%/mo t {s['t_nw']:+.2f} halves {s['first_half_pct']:+.2f}/"
              f"{s['second_half_pct']:+.2f} | 30-stock from {r['first']}: {p['cagr']*100:+.1f}%/yr "
              f"vol {p['vol']*100:.1f} sharpe {p['sharpe']:.2f} maxdd {p['maxdd']*100:.1f}")
        print(f"{'':44s} best fifth equal {fe['cagr']*100:+.1f}%/yr sh {fe['sharpe']:.2f} dd {fe['maxdd']*100:.1f} | "
              f"best fifth cap {fc['cagr']*100:+.1f}%/yr sh {fc['sharpe']:.2f} dd {fc['maxdd']*100:.1f} | "
              f"worst fifth cap {fw['cagr']*100:+.1f}%/yr")
    for start in sorted({r["first"] for r in res.values()}):
        d0 = pd.Timestamp(start)
        for b in BENCH:
            nav = px[b].loc[d0:].dropna(); nav = nav / nav.iloc[0]
            st = P.stats(nav, irx); res[f"{b} from {start}"] = dict(label=b, first=start, portfolio=st)
            NAV[f"{b} from {start}"] = nav
            print(f"{b + ' from ' + start:44s} {st['cagr']*100:+.1f}%/yr vol {st['vol']*100:.1f} sharpe "
                  f"{st['sharpe']:.2f} maxdd {st['maxdd']*100:.1f}")
    pd.DataFrame(NAV).to_csv(D / "round3_navs.csv")
    pd.concat(F, names=["model", "month"]).to_csv(D / "round3_fifths.csv")
    json.dump(res, open(D / "round3.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
