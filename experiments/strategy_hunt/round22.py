"""Round 22 (PREREGISTRATION.md): word-mention markets ("Will <person> say <word> during <event>?").

Same timing and costs as round 21 (decide at 21:00 UTC the day before the scheduled end's date, fill that evening),
the market undecided at the decision (2-98c), fee rate 0.01.

Usage: python -I round22.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from round21 import COLS, account_line, combined, daily, decide, markets, passes, settle  # noqa: E402

FEE = 0.01


def main() -> int:
    w = Path(sys.argv[1])
    m = markets(w, r"regexp_matches(lower(question), '\b(say|says|mention|mentions)\b')")
    print(f"word-mention markets resolved: {len(m):,} in {m.event_id.nunique():,} events, scheduled ends "
          f"{pd.Timestamp(int(m.target.min()) * 86400, unit='s').date()}..{pd.Timestamp(int(m.target.max()) * 86400, unit='s').date()}")
    dm = daily(w, m.market_id.tolist(), int(m.target.min()) - 6, int(m.target.max()))
    d = decide(m, dm, 1)
    d = d[(d.p_dec >= 0.02) & (d.p_dec <= 0.98)]
    print(f"priced and undecided the day before: {len(d):,}; with an evening fill: {int(d.fill.notna().sum()):,}")
    h = Hunt(w)
    panel_ids = set(h.p.market_id.astype(str))
    rules = {"R22-a No when Yes is 3-30c": d[(d.p_dec >= 0.03) & (d.p_dec <= 0.30)].assign(side="NO"),
             "R22-b Yes when Yes is 70-97c": d[(d.p_dec >= 0.70) & (d.p_dec <= 0.97)].assign(side="YES")}
    res = {}
    for lab, x in rules.items():
        b = settle(x, FEE)
        s = h.stats(b)
        res[lab] = (b, s)
        print(h.fmt(lab, s, 32) + f"  -> {'PASS' if passes(s) else 'fail'}")
        print(f"   won {100 * b.win.mean():.1f}% at {100 * b.p.mean():.1f}c paid (cost {100 * (b.pe - b.p).mean():.2f}c); "
              f"in the panel's markets {int(b.market_id.isin(panel_ids).sum())}")
    print("\nchecks (development = decided up to 2025-07-31)")
    for lab, x in rules.items():
        b = res[lab][0]
        k = lab.split()[0]
        print("   " + h.fmt(f"{k} fresh markets only", h.stats(b[~b.market_id.isin(panel_ids)]), 29))
        print("   " + h.fmt(f"{k} costs x2", h.stats(settle(x, FEE, 2.0)), 29))
        one = b.sort_values("fill_usd", ascending=False).groupby("event_id").head(1)
        print("   " + h.fmt(f"{k} one bet per event", h.stats(one), 29))
        bands = ((0.70, 0.80), (0.80, 0.90), (0.90, 0.95), (0.95, 0.99)) if k == "R22-a" else \
            ((0.65, 0.80), (0.80, 0.90), (0.90, 0.99))
        for lo, hi in bands:
            g = b[(b.p >= lo) & (b.p < hi)]
            print("   " + h.fmt(f"{k} paid {100 * lo:.0f}-{100 * hi:.0f}c", h.stats(g), 29))

    both, i9 = combined(h)
    print("\naccount (crowd rule + which one + cash sleeve; whole / hunt holdout from Aug 2025)")
    print("   " + account_line(h, "without mention bets", both, i9))
    for lab, (b, s) in res.items():
        top = b.sort_values(["xday", "fill_usd"], ascending=[True, False]).groupby("xday").head(5).copy()
        top["frac"] = 0.02
        tag = "PASSED" if passes(s) else "failed, for the record"
        print("   " + account_line(h, f"+ {lab.split()[0]} (5 a day, 2% each; {tag})",
                                   pd.concat([both, top[COLS]], ignore_index=True), i9))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
