"""Round 40 (PREREGISTRATION.md): things take longer than planned (the planning fallacy).

The daily top 300's yes/no markets (not sports, not games; Deadline and Other yes/no), 8-30 days left, first such day,
the No side. Plan markets (a launch, release, bill, approval, signing...) vs the rest, at matched No prices.

Usage: python -I round40.py W
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from round21 import passes  # noqa: E402
from round37 import BANDS, band_of, diff  # noqa: E402

PLAN = re.compile(r"\b(?:launch(?:es|ed)?|release[sd]?|ship(?:s|ped)?|deliver(?:s|ed)?|complete[sd]?|finish(?:es|ed)?|"
                  r"open(?:s|ed)?|unveil(?:s|ed)?|debut(?:s|ed)?|announce[sd]?|approve[sd]?|approval|pass(?:es|ed)?|"
                  r"sign(?:s|ed)?|enact(?:s|ed)?|confirm(?:s|ed)?|ipo|list(?:s|ed|ing)?|go public|available|"
                  r"roll ?out|introduce[sd]?)\b", re.I)


def main() -> int:
    h = Hunt(Path(sys.argv[1]))
    p = h.p
    sel = p.yesno.astype(bool) & p.nonsport & ~p.game & p.mtype.isin(["Deadline", "Other yes/no"]) \
        & (p.te >= 8) & (p.te <= 30) & (p.p_dec >= 0.005) & (p.p_dec <= 0.95)
    b = h.bets(p[sel].assign(side="NO"), label="no")
    b = b[b.pnl.notna()].copy()
    b["q"] = 1 - b.p_dec
    b["band"] = band_of(b.q)
    b = b[b.band >= 0].copy()
    b["plan"] = b.question.str.contains(PLAN)
    pl, ot = b[b.plan], b[~b.plan]
    print(f"top-300 yes/no markets, 8-30 days left, No side: {len(b):,} ({len(pl):,} plan, {len(ot):,} other)")
    print(f"{'No price':>11s} {'plan':>20s} {'other':>20s}")
    for k, (lo, hi) in enumerate(BANDS):
        a, o = pl[pl.band == k], ot[ot.band == k]
        print(f"{100 * lo:>4.0f}-{100 * hi:<5.1f}c {100 * a.pnl.mean():+9.2f}c ({len(a):>5,}) {100 * o.pnl.mean():+9.2f}c ({len(o):>5,})")
    res = {}
    for wn, f in (("whole", lambda x: x), ("development", lambda x: x[x.dday <= HOLD]), ("holdout", lambda x: x[x.dday > HOLD])):
        e, lo, hi, n = diff(f(pl), f(ot))
        res[wn] = (e, lo, hi)
        print(f"plan minus other, {wn:<12s} {100 * e:+6.2f}c per $1 [{100 * lo:+.2f}, {100 * hi:+.2f}] ({n:,} plan bets)")
    ok = res["whole"][1] > 0 and res["development"][0] > 0 and res["holdout"][0] > 0
    print(f"theory {'SUPPORTED' if ok else 'not supported'}")
    r = pl[(pl.q >= 0.50) & (pl.q <= 0.97)]
    s = h.stats(r)
    print(h.fmt("R40-b No on plan markets at 50-97c", s, 34) + f"  -> {'PASS' if passes(s) else 'fail'}")
    print("   examples: " + " | ".join(r.sort_values("dday").question.head(6).str.slice(0, 60)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
