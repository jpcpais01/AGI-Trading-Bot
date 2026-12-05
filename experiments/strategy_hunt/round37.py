"""Round 37 (PREREGISTRATION.md): is disaster insurance overpriced?

Every resolved Yes/No market with $10k+ traded (minus word markets, temperature, prices and thresholds, matches and
elections), decided 14 days before the scheduled end's date and filled that evening (as rounds 21-27). The No side's
return per $1 in disaster markets minus "other" markets, in bands of the No price, weighted by the disaster bets;
good news as the control. R37-b: No on disaster markets at 50-97c.

Usage: python -I round37.py W
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from round21 import daily, decide, markets, passes, settle  # noqa: E402

FEE, LEAD = 0.01, 14
WHERE = (r"answer1 = 'Yes' AND answer2 = 'No' AND closed = 1 AND volume >= 10000 AND end_date >= '2022-12-01' AND NOT "
         r"regexp_matches(lower(question), '\b(say|says|mention|mentions)\b|temperature|up or down|price|above|below|"
         r"between|\$[0-9]| vs\.? | beat |\bwins?\b|\bwinner\b|\belect|\bnominee\b|\bprimary\b|\bseats\b')")
DIS = re.compile(r"\b(?:war|strikes?|attacks?|invade|invasion|bomb|missiles?|nuclear|recession|default|crash|collapse|"
                 r"shutdown|terror\w*|coup|martial law|assassinat\w*|killed|die|dies|dead|deaths?|pandemic|outbreak|"
                 r"earthquake|hurricane|famine|blockade|airstrikes?|troops|military action|hostilities|clash(?:es)?|"
                 r"escalat\w*)\b", re.I)
GOOD = re.compile(r"\b(ceasefire|peace|truce|treaty|deal|agreement|accord|release|released|freed|normaliz\w*|summit|"
                  r"talks|negotiat\w*)\b", re.I)
BANDS = ((0.05, 0.20), (0.20, 0.50), (0.50, 0.80), (0.80, 0.90), (0.90, 0.97), (0.97, 0.995))


def band_of(q: pd.Series) -> pd.Series:
    out = pd.Series(-1, index=q.index)
    for k, (lo, hi) in enumerate(BANDS):
        out[(q >= lo) & (q < hi)] = k
    return out


def mats(b: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Per event x band: sum of pnl and count."""
    ev = pd.factorize(b.event_id)[0]
    s = np.zeros((ev.max() + 1, len(BANDS)))
    c = np.zeros_like(s)
    np.add.at(s, (ev, b.band.to_numpy()), b.pnl.to_numpy())
    np.add.at(c, (ev, b.band.to_numpy()), 1.0)
    return s, c


def diff(a: pd.DataFrame, o: pd.DataFrame, n: int = 2000, seed: int = 7) -> tuple[float, float, float, int]:
    """Weighted (by a's bets) band difference of mean pnl, a minus o, with its range from resampled events."""
    sa, ca = mats(a)
    so, co = mats(o)

    def stat(sa_, ca_, so_, co_):
        na, no = ca_.sum(0), co_.sum(0)
        ok = (na > 0) & (no > 0)
        d = sa_.sum(0)[ok] / na[ok] - so_.sum(0)[ok] / no[ok]
        return float((d * na[ok]).sum() / na[ok].sum()) if ok.any() else np.nan

    est = stat(sa, ca, so, co)
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n):
        ia = rng.integers(0, len(sa), len(sa))
        io = rng.integers(0, len(so), len(so))
        bs.append(stat(sa[ia], ca[ia], so[io], co[io]))
    return est, float(np.nanpercentile(bs, 2.5)), float(np.nanpercentile(bs, 97.5)), int(len(a))


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    m = markets(w, WHERE)
    dis, good = m.question.str.contains(DIS), m.question.str.contains(GOOD)
    m["cls"] = np.where(dis & good, "both", np.where(dis, "disaster", np.where(good, "good news", "other")))
    m = m[m.cls != "both"]
    print(f"resolved Yes/No markets, $10k+ traded, after exclusions: {len(m):,} "
          + ", ".join(f"{k} {v:,}" for k, v in m.cls.value_counts().items()))
    dm = daily(w, m.market_id.tolist(), int(m.target.min()) - LEAD - 4, int(m.target.max()))
    d = decide(m, dm, LEAD)
    d = d[(d.p_dec >= 0.005) & (d.p_dec <= 0.995)]
    b = settle(d.assign(side="NO"), FEE)
    b["q"] = 1 - b.p_dec
    b["band"] = band_of(b.q)
    b = b[b.band >= 0].copy()
    print(f"priced 14 days before the end and filled that evening: {len(b):,} "
          + ", ".join(f"{k} {v:,}" for k, v in b.cls.value_counts().items()))
    print("\nNo side, return per $1 by the No price at the decision (bets):")
    print(f"{'band':>10s} " + " ".join(f"{c:>20s}" for c in ("disaster", "good news", "other")))
    for k, (lo, hi) in enumerate(BANDS):
        cells = []
        for c in ("disaster", "good news", "other"):
            g = b[(b.band == k) & (b.cls == c)]
            cells.append(f"{100 * g.pnl.mean():+7.2f}c ({len(g):>5,})" if len(g) else f"{'-':>20s}")
        print(f"{100 * lo:>4.0f}-{100 * hi:<4.1f}c " + " ".join(f"{x:>20s}" for x in cells))
    dis_b, good_b, oth_b = b[b.cls == "disaster"], b[b.cls == "good news"], b[b.cls == "other"]
    print()
    res = {}
    for lab, a in (("disaster minus other", dis_b), ("good news minus other", good_b)):
        for wn, sel in (("whole", lambda x: x), ("development", lambda x: x[x.dday <= HOLD]),
                        ("holdout", lambda x: x[x.dday > HOLD])):
            e, lo, hi, n = diff(sel(a), sel(oth_b))
            res[(lab, wn)] = (e, lo, hi)
            print(f"{lab:<22s} {wn:<12s} {100 * e:+6.2f}c per $1 [{100 * lo:+.2f}, {100 * hi:+.2f}] ({n:,} bets)")
    p1 = res[("disaster minus other", "whole")][1] > 0 and res[("disaster minus other", "development")][0] > 0 \
        and res[("disaster minus other", "holdout")][0] > 0
    p2 = not (res[("good news minus other", "whole")][1] > 0)
    print(f"\nprediction 1 (disaster premium): {'holds' if p1 else 'fails'}; prediction 2 (no premium on good news): "
          f"{'holds' if p2 else 'fails'} -> theory {'SUPPORTED' if p1 and p2 else 'not supported'}")
    r = dis_b[(dis_b.q >= 0.50) & (dis_b.q <= 0.97)]
    s = h.stats(r)
    print(h.fmt("R37-b No on disasters at 50-97c", s, 34) + f"  -> {'PASS' if passes(s) else 'fail'}")
    for lo, hi in ((0.50, 0.80), (0.80, 0.90), (0.90, 0.97)):
        print("   " + h.fmt(f"paid {100 * lo:.0f}-{100 * hi:.0f}c", h.stats(r[(r.q >= lo) & (r.q < hi)]), 31))
    top = r.assign(word=r.question.str.extract(DIS, expand=False)[0] if False else r.question.str.findall(DIS).str[0])
    print("   most common disaster words: " + ", ".join(f"{k} {v}" for k, v in top.word.str.lower().value_counts().head(10).items()))
    b.to_parquet(w / "round37_bets.parquet")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
