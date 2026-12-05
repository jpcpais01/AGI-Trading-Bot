"""Round 24 (PREREGISTRATION.md): "nothing ever happens" on the long tail's last day.

Standalone binary Yes/No markets never in the daily top 300 (not word markets, temperature, asset prices or matches),
decided at 21:00 UTC the day before the scheduled end's date and filled that evening, as rounds 21-22.

Usage: python -I round24.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt  # noqa: E402
from round21 import daily, decide, markets, passes, settle  # noqa: E402

FEE = 0.01
WHERE = (r"answer1 = 'Yes' AND answer2 = 'No' AND neg_risk = 0 AND closed = 1 AND end_date >= '2022-12-01' AND NOT "
         r"regexp_matches(lower(question), '\b(say|says|mention|mentions)\b|temperature|up or down|price|above|below|"
         r"between|\$[0-9]| vs\.? | beat ')")


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    m = markets(w, WHERE)
    panel_ids = set(h.p.market_id.astype(str))
    m = m[~m.market_id.isin(panel_ids)]
    print(f"standalone Yes/No markets outside the panel, resolved: {len(m):,} in {m.event_id.nunique():,} events")
    dm = daily(w, m.market_id.tolist(), int(m.target.min()) - 6, int(m.target.max()))
    d = decide(m, dm, 1)
    d = d[(d.p_dec >= 0.02) & (d.p_dec <= 0.98)]
    print(f"priced and undecided the day before: {len(d):,}; with an evening fill: {int(d.fill.notna().sum()):,}")
    rules = {"R24-a No when Yes is 3-30c": d[(d.p_dec >= 0.03) & (d.p_dec <= 0.30)].assign(side="NO"),
             "R24-b Yes when Yes is 70-97c": d[(d.p_dec >= 0.70) & (d.p_dec <= 0.97)].assign(side="YES")}
    for lab, x in rules.items():
        b = settle(x, FEE)
        s = h.stats(b)
        print(h.fmt(lab, s, 32) + f"  -> {'PASS' if passes(s) else 'fail'}")
        print(f"   won {100 * b.win.mean():.1f}% at {100 * b.p.mean():.1f}c paid (cost {100 * (b.pe - b.p).mean():.2f}c)")
        k = lab.split()[0]
        print("   " + h.fmt(f"{k} costs x2", h.stats(settle(x, FEE, 2.0)), 29))
        print("   " + h.fmt(f"{k} fee rate 0.05", h.stats(settle(x, 0.05)), 29))
        one = b.sort_values("fill_usd", ascending=False).groupby("event_id").head(1)
        print("   " + h.fmt(f"{k} one bet per event", h.stats(one), 29))
        bands = ((0.70, 0.80), (0.80, 0.90), (0.90, 0.95), (0.95, 0.99)) if k == "R24-a" else \
            ((0.65, 0.80), (0.80, 0.90), (0.90, 0.99))
        for lo, hi in bands:
            g = b[(b.p >= lo) & (b.p < hi)]
            print("   " + h.fmt(f"{k} paid {100 * lo:.0f}-{100 * hi:.0f}c", h.stats(g), 29))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
