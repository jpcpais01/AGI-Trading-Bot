"""Round 11: three sleeves (PREREGISTRATION.md, round 11): the crowd rule first; on the idle cash, R3-4's contest
leaders at 5% a bet and the cash sleeve (I9) at 10%, both sold to fund the crowd rule, highest-priced first; one bet
per market (leaders first).

Usage: python -I round11.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402

JAN24 = 19723  # 2024-01-01
from portfolio import two_sleeves  # noqa: E402


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    p = h.p
    broad = p.nonsport & ~p.game
    band97 = (p.p_fav >= 0.97) & (p.p_fav < 0.999)
    win = (p.te >= 8) & (p.te <= 30)
    i9 = h.bets(p[broad & band97 & win].assign(side=lambda c: c.fav_side), label="I9").assign(frac=0.10, k=1)
    lead = h.bets(p[(p.mtype == "Multi-outcome") & p.nonsport & (p.p_dec >= 0.80) & (p.p_dec < 0.99) & win]
                  .assign(side="YES"), label="leaders").assign(frac=0.05, k=0)
    both = (pd.concat([lead, i9], ignore_index=True).sort_values(["k", "xday"])
            .drop_duplicates("market_id").reset_index(drop=True))
    print(f"leaders {len(lead)}, I9 {len(i9)}, both after one bet per market {len(both)} "
          f"({int((both.k == 0).sum())} leaders, {int((both.k == 1).sum())} I9)")
    base = h.base
    for lab, side, frac in (("crowd rule + cash sleeve", i9, 0.10), ("crowd rule + leaders 5% + cash sleeve 10%", both, None)):
        out = [lab]
        for wname, t0 in (("whole", None), ("from Jan 2024", JAN24), ("holdout", HOLD + 1)):
            bb = base if t0 is None else base[base.dday >= t0]
            ss = side if t0 is None else side[side.dday >= t0]
            a, st = two_sleeves(h, bb, ss, frac, t0=t0)
            m = h.money(a)
            out.append(f"{wname} ${m['end']:.1f} ({100 * m['max_dd']:+.1f}%, sold {st['sold']}, skipped {st['skipped']})")
        print(" | ".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
