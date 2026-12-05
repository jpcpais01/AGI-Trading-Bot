"""Round 29 (PREREGISTRATION.md): the "which one?" favourites in the sold sleeve instead of held.

Usage: python -I round29.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402
from round21 import COLS, combined  # noqa: E402

JAN24 = 19723
WINDOWS = (("whole", None), ("from Jan 2024", JAN24), ("holdout", HOLD + 1))


def run(h: Hunt, base: pd.DataFrame, side: pd.DataFrame, frac) -> list[dict]:
    out = []
    for _, t0 in WINDOWS:
        bb = base if t0 is None else base[base.dday >= t0]
        ss = side if t0 is None else side[side.dday >= t0]
        a, st = two_sleeves(h, bb, ss, frac, t0=t0)
        out.append({**h.money(a), **st})
    return out


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    both, i9 = combined(h)
    crowd = set(h.base.market_id)
    base = both[both.market_id.isin(crowd)].copy()
    wo = both[~both.market_id.isin(crowd)].copy()
    side = pd.concat([i9.assign(frac=0.10)[COLS], wo[COLS]], ignore_index=True)
    side = side.sort_values(["xday", "market_id"]).drop_duplicates("market_id")
    print(f"crowd rule bets {len(base)}, which-one bets {len(wo)}, sleeve bets {len(i9)}")
    rows = {"held (today)": run(h, both, i9, 0.10), "in the sold sleeve": run(h, base, side, None)}
    for lab, r in rows.items():
        print(f"{lab:<20s} " + " | ".join(f"{n} ${x['end']:.1f} ({100 * x['max_dd']:+.1f}%, sold {x['sold']})"
                                          for (n, _), x in zip(WINDOWS, r)))
    a, b = rows["held (today)"], rows["in the sold sleeve"]
    ok = all(y["end"] > x["end"] and y["max_dd"] >= x["max_dd"] for x, y in zip(a, b))
    print(f"R29: {'PASS' if ok else 'fail'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
