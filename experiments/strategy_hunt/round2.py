"""Round 2 (PREREGISTRATION.md): the cash sleeve (R2-1), rising Yes favourites as the sleeve (R2-2), the maker entry
(R2-3), and the steady sleeve alone at bigger stakes (R2-4).

Usage: python -I round2.py WORKDIR
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402
import round1  # noqa: E402


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    I = round1.ideas(h)
    i9 = h.bets(I["I9 certainty 97-99.9c"], label="I9")
    i5 = h.bets(I["I5 rising favourites"], label="I5")
    i5y = i5[i5.side == "YES"]
    base = h.base
    bm, bh = h.money(h.account(base)), h.money(h.account(base[base.dday > HOLD], t0=HOLD + 1))
    print(h.fmt_money("baseline alone (whole period)", bm, 44))
    print(h.fmt_money("baseline alone (holdout window)", bh, 44))
    a, _ = two_sleeves(h, base, i9.iloc[:0], 0.05)
    print(h.fmt_money("check: two_sleeves with an empty sleeve", h.money(a), 44))
    for name, sl in (("R2-1 I9", i9), ("R2-2 rising Yes favs", i5y)):
        for f in (0.05, 0.10, 0.20):
            a, st = two_sleeves(h, base, sl, f)
            ah, sth = two_sleeves(h, base[base.dday > HOLD], sl[sl.dday > HOLD], f, t0=HOLD + 1)
            print(h.fmt_money(f"{name} at {100 * f:.0f}% (sold {st['sold']})", h.money(a), 44))
            print(h.fmt_money(f"   holdout window (sold {sth['sold']})", h.money(ah), 44))
        a, st = two_sleeves(h, base, sl, 0.05, sell=False)
        print(h.fmt_money(f"{name} at 5%, never sold", h.money(a), 44))
    print("\nR2-4 the steady sleeve alone")
    for f in (0.05, 0.10, 0.15, 0.20, 0.30):
        print(h.fmt_money(f"I9 alone at {100 * f:.0f}%", h.money(h.account(i9, frac=f)), 44)
              + " | holdout " + h.fmt_money("", h.money(h.account(i9[i9.dday > HOLD], frac=f, t0=HOLD + 1)), 0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
