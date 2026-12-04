"""Round 18 (PREREGISTRATION.md): stress tests of the combined account (R18-a) and a walk-forward check of the cash
sleeve's settings (R18-b).

Usage: python -I round18.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402
from round16 import COLS, line  # noqa: E402


def main() -> int:
    h = Hunt(Path(sys.argv[1]))
    p = h.p
    base = h.base.copy()
    base["half_spread"] = np.where((base.p >= 0.04) & (base.p <= 0.96), 0.005, 0.0005)
    if "fee" not in base:
        base["fee"] = 0.0
    sl_rows = p.nonsport & ~p.game & (p.p_fav >= 0.97) & (p.p_fav < 0.999) & (p.te >= 8) & (p.te <= 30)
    wo_rows = ((p.mtype == "Multi-outcome") & (p.rk <= 100) & (p.vol7 >= 10_000) & (p.p_fav >= 0.90)
               & (p.p_fav < 0.97) & (p.te >= 8) & (p.te <= 30))

    def which(lag=0, cost=1.0):
        b = h.bets(p[wo_rows].assign(side=lambda c: c.fav_side), lag=lag, label="which")
        if cost != 1.0:
            b = h.settle(b, cost=cost)
        b = b[~b.market_id.isin(set(base.market_id))].copy()
        b["frac"] = np.where(b.side == "YES", 0.10, 0.05)
        return b

    def sleeve(lag=0, cost=1.0):
        s = h.bets(p[sl_rows].assign(side=lambda c: c.fav_side), lag=lag, label="I9")
        if cost != 1.0:
            s = h.settle(s, cost=cost)
            s["half_spread"] = s.half_spread * cost
            s["fee"] = s.fee * cost
        return s

    print("R18-a the combined account under stress (crowd rule + which one + cash sleeve)")
    for lab, lag, cost in (("as is", 0, 1.0), ("added parts filled a day late", 1, 1.0),
                           ("added parts' costs doubled", 0, 2.0), ("both", 1, 2.0)):
        both = pd.concat([base[COLS], which(lag, cost)[COLS]], ignore_index=True)
        print("   " + line(h, lab, both, sleeve(lag, cost), 0.10))

    print("\nR18-b walk-forward: 12 sleeves, picked on the development window only")
    dev_base = base[base.dday <= HOLD]
    hold_base = base[base.dday > HOLD]
    rows = []
    for floor in (0.95, 0.96, 0.97, 0.98):
        for lo, hi in ((8, 30), (8, 60), (15, 45)):
            s = h.bets(p[p.nonsport & ~p.game & (p.p_fav >= floor) & (p.p_fav < 0.999) & (p.te >= lo) & (p.te <= hi)]
                       .assign(side=lambda c: c.fav_side), label="s")
            ad, _ = two_sleeves(h, dev_base, s[s.dday <= HOLD], 0.10, t1=HOLD)
            ah, _ = two_sleeves(h, hold_base, s[s.dday > HOLD], 0.10, t0=HOLD + 1)
            md, mh = h.money(ad), h.money(ah)
            rows.append((floor, f"{lo}-{hi}", md["end"], md["max_dd"], mh["end"], mh["max_dd"]))
    r = pd.DataFrame(rows, columns=["floor", "days", "dev_end", "dev_dd", "hold_end", "hold_dd"])
    a0 = h.money(h.account(dev_base, t1=HOLD))
    a1 = h.money(h.account(hold_base, t0=HOLD + 1))
    print(f"   crowd rule alone: development ${a0['end']:.1f} ({100 * a0['max_dd']:+.1f}%), "
          f"holdout ${a1['end']:.1f} ({100 * a1['max_dd']:+.1f}%)")
    print(r.sort_values("dev_end", ascending=False).to_string(index=False))
    best = r.sort_values("dev_end", ascending=False).iloc[0]
    print(f"   picked on development: {best.floor:.2f} floor, {best.days} days -> holdout ${best.hold_end:.1f} "
          f"vs the crowd rule alone ${a1['end']:.1f} and the fixed 97c / 8-30 sleeve "
          f"${float(r[(r.floor == 0.97) & (r.days == '8-30')].hold_end.iloc[0]):.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
