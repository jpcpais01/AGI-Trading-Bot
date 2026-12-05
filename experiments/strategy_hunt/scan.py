"""For the record: the favourite's return per $1 across the whole top 300, by area x days left x price band
(one bet per market, the first day it qualifies). Nothing is picked from this table; it maps where the edge lives.

Usage: python -I scan.py WORKDIR
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt  # noqa: E402


def main() -> int:
    h = Hunt(Path(sys.argv[1]))
    p = h.p
    for lo, hi in ((0.80, 0.97), (0.97, 0.999)):
        print(f"\nfavourites at {100 * lo:.0f}-{100 * hi:.1f}c")
        for tl, th in ((1, 1), (2, 7), (8, 30), (31, 90)):
            for area in ["Politics", "Geopolitics", "Crypto", "Economy", "Tech & science", "Culture", "Mentions",
                         "Weather", "Sports", "Esports"]:
                c = p[(p.area == area) & (p.p_fav >= lo) & (p.p_fav < hi) & (p.te >= tl) & (p.te <= th)]
                b = h.bets(c.assign(side=c.fav_side))
                s = h.stats(b)
                if s.get("n", 0) >= 25:
                    print(h.fmt(f"{tl}-{th}d {area}", s, 26))
    print("\nbaseline Yes bets: multi-outcome event units?", h.base[h.base.side == "YES"].multi.value_counts().to_dict())
    print(h.base[h.base.side == "YES"].question.str[:80].sample(12, random_state=1).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
