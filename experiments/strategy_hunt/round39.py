"""Round 39 (PREREGISTRATION.md): does certainty pay rent? I9's bets (top 300, not sports, not games, favourite at
97-99.9c) by days left at entry: 2-7, 8-30, 31-90; return per $1 and per day held.

Usage: python -I round39.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt  # noqa: E402


def main() -> int:
    h = Hunt(Path(sys.argv[1]))
    p = h.p
    sure = p.nonsport & ~p.game & (p.p_fav >= 0.97) & (p.p_fav < 0.999)
    out = {}
    for lo, hi in ((2, 7), (8, 30), (31, 90)):
        c = p[sure & (p.te >= lo) & (p.te <= hi)]
        b = h.bets(c.assign(side=c.fav_side), label=f"{lo}-{hi}")
        s = h.stats(b)
        held = b.hold_days.clip(lower=1)
        per_day = float((b.pnl / held).mean())
        out[(lo, hi)] = (s, per_day, float(held.mean()))
        print(h.fmt(f"97-99.9c, {lo}-{hi} days left", s, 30) + f" | per day held {100 * per_day:+.4f}c "
              f"(mean hold {held.mean():.0f}d, ~{100 * 365 * per_day:.1f}% a year)")
    s7, s30, s90 = out[(2, 7)][0], out[(8, 30)][0], out[(31, 90)][0]
    c1 = s7["lo"] <= 0 and s30["lo"] > 0 and s90["lo"] > 0 and s90["roi"] > s30["roi"]
    c2 = out[(31, 90)][1] >= 0.5 * out[(8, 30)][1]
    print(f"prediction 1 (rises with time, zero at the end): {'holds' if c1 else 'fails'}; prediction 2 (rent per day "
          f"holds up): {'holds' if c2 else 'fails'} -> theory {'SUPPORTED' if c1 and c2 else 'not supported'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
