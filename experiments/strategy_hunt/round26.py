"""Round 26 (PREREGISTRATION.md): where does the last-day "it will happen" premium live?

R26-a: the panel's (daily top 300) standalone markets on their last day before the scheduled end, No when Yes is
3-30c, the panel's timing and costs. R26-b: the long tail's multi-outcome legs (neg_risk = 1), as round 24.

Usage: python -I round26.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt  # noqa: E402
from round21 import daily, decide, markets, passes, settle  # noqa: E402
from round24 import FEE, WHERE  # noqa: E402

EXCL = r"\b(?:say|says|mention|mentions)\b|temperature|up or down|price|above|below|between|\$[0-9]| vs\.? | beat "


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    p = h.p
    excl = p.question.fillna("").str.lower().str.contains(EXCL, regex=True)
    yesno = p.yesno.astype(bool) if "yesno" in p else True
    c = p[(p.te == 1) & ~p.neg_risk.astype(bool) & ~p.game & yesno & ~excl & (p.p_dec >= 0.03) & (p.p_dec <= 0.30)]
    a = h.bets(c.assign(side="NO"), label="R26-a")
    sa = h.stats(a)
    print(h.fmt("R26-a top 300, last day", sa, 32) + f"  -> {'PASS' if passes(sa) else 'fail'}")
    if sa.get("n"):
        print(f"   won {100 * a.win.mean():.1f}% at {100 * a.p.mean():.1f}c paid; areas "
              + ", ".join(f"{k} {v}" for k, v in a.area.value_counts().head(6).items()))

    m = markets(w, WHERE.replace("neg_risk = 0", "neg_risk = 1"))
    m = m[~m.market_id.isin(set(p.market_id.astype(str)))]
    dm = daily(w, m.market_id.tolist(), int(m.target.min()) - 6, int(m.target.max()))
    d = decide(m, dm, 1)
    d = d[(d.p_dec >= 0.02) & (d.p_dec <= 0.98)]
    b = settle(d[(d.p_dec >= 0.03) & (d.p_dec <= 0.30)].assign(side="NO"), FEE)
    sb = h.stats(b)
    print(f"\nlong-tail legs of multi-outcome events: {len(m):,} markets, {len(d):,} priced and undecided the day before")
    print(h.fmt("R26-b long-tail legs, last day", sb, 32) + f"  -> {'PASS' if passes(sb) else 'fail'}")
    if sb.get("n"):
        print(f"   won {100 * b.win.mean():.1f}% at {100 * b.p.mean():.1f}c paid")
        one = b.sort_values("fill_usd", ascending=False).groupby("event_id").head(1)
        print("   " + h.fmt("one bet per event", h.stats(one), 29))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
