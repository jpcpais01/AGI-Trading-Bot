"""Round 35 (PREREGISTRATION.md): the No longshot on an expected word, on round 32's fresh data.

The day before a word market's scheduled end, the market undecided (2-98c), Yes at 70-97c: buy No at the evening fill
(1 - the mean of the evening's Yes points), plus 1.5c and the fee (rate 0.01). Markets and prices are round 32's with
the $1k+ traded filter (fresh_words.py OUTDIR 1000).

Usage: python -I round35.py OUTDIR   (reads OUTDIR/fresh_words_markets.json)
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fresh_words import COST, FEE, line  # noqa: E402


def main() -> int:
    m = pd.read_json(Path(sys.argv[1]) / "fresh_words_markets.json", dtype={"market_id": str, "event_id": str})
    d = m[m.p_dec.notna() & m.fill.notna() & (m.p_dec >= 0.02) & (m.p_dec <= 0.98)]
    print(f"fresh word markets, $1k+ traded, priced the day before: {len(d):,} in {d.event_id.nunique():,} events")
    b = d[(d.p_dec >= 0.70) & (d.p_dec <= 0.97)].copy()
    b["p"] = 1.0 - b.fill
    b = b[(b.p > 0.005) & (b.p < 0.995)].copy()
    b["pe"] = b.p + COST + FEE * b.p * (1 - b.p)
    b["payout_side"] = 1.0 - b.payout_yes
    b["pnl"] = b.payout_side / b.pe - 1
    s = line("R35 No when Yes is 70-97c, Oct-Dec 2026 (1.5c cost)", b)
    if len(b) >= 30:
        from fresh_words import ci
        lo, _ = ci(b)
        s += "  -> PASS" if lo > 0 else "  -> fail"
    else:
        s += "  (under 30 bets: as is)"
    print(s)
    one = b.sort_values("volume", ascending=False).groupby("event_id").head(1)
    print("   " + line("one bet per event", one))
    print(f"   Yes paid on {int((b.payout_yes > 0.5).sum())} of {len(b)}; the crowd's Yes at the fill averaged "
          f"{100 * b.fill.mean():.1f}c, so No should win {100 * (1 - b.fill.mean()):.1f}% if priced right; it won "
          f"{100 * (b.payout_side > 0.5).mean():.1f}%")
    for lo_, hi_ in ((0.70, 0.80), (0.80, 0.90), (0.90, 0.97)):
        print("   " + line(f"Yes at {100 * lo_:.0f}-{100 * hi_:.0f}c the day before", b[(b.p_dec >= lo_) & (b.p_dec < hi_)]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
