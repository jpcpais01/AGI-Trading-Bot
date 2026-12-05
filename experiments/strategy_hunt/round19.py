"""Round 19 (PREREGISTRATION.md): a calibration map of the crowd's favourites, learned on development bets only and
traded in the holdout.

Usage: python -I round19.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from round16 import COLS, line  # noqa: E402


def main() -> int:
    h = Hunt(Path(sys.argv[1]))
    p = h.p.copy()
    p["agrp"] = np.select([p.area.isin(["Sports", "Esports"]), p.area == "Crypto",
                           p.area.isin(["Politics", "Geopolitics"])], ["sports", "crypto", "politics"], "other")
    p["tgrp"] = np.select([p.game, p.mtype == "Multi-outcome", p.mtype == "Deadline"], ["game", "multi", "deadline"], "other")
    p["pb"] = pd.cut(p.p_fav, [0.50, 0.70, 0.80, 0.90, 0.95, 0.97], right=False, labels=["50-70", "70-80", "80-90", "90-95", "95-97"])
    p["tb"] = pd.cut(p.te, [2, 8, 31, 91], right=False, labels=["2-7", "8-30", "31-90"])
    p["rb"] = np.where(p.rk <= 100, "top100", "101-300")
    p = p[p.pb.notna() & p.tb.notna()].copy()
    p["key"] = p.market_id + "|" + p.tb.astype(str)
    b = h.bets(p.assign(side=lambda c: c.fav_side), key="key", label="map")
    b["cell"] = (b.agrp + " " + b.tgrp + " " + b.pb.astype(str) + "c " + b.tb.astype(str) + "d " + b.rb)
    dev = b[b.dday <= HOLD]
    sel = []
    for cell, g in dev.groupby("cell"):
        if len(g) >= 40 and g.pnl.mean() > 0.01:
            lo, hi = h.ci(g)
            if lo > 0:
                sel.append(cell)
    print(f"observations {len(b):,} in {b.cell.nunique()} cells; development cells selected: {len(sel)}")
    for cell in sel:
        print("   " + h.fmt(cell, h.stats(b[b.cell == cell]), 46))
    base = h.base.copy()
    base["half_spread"] = np.where((base.p >= 0.04) & (base.p <= 0.96), 0.005, 0.0005)
    if "fee" not in base:
        base["fee"] = 0.0
    wo = h.bets(h.p[(h.p.mtype == "Multi-outcome") & (h.p.rk <= 100) & (h.p.vol7 >= 10_000) & (h.p.p_fav >= 0.90)
                    & (h.p.p_fav < 0.97) & (h.p.te >= 8) & (h.p.te <= 30)].assign(side=lambda c: c.fav_side), label="which")
    wo = wo[~wo.market_id.isin(set(base.market_id))].copy()
    wo["frac"] = np.where(wo.side == "YES", 0.10, 0.05)
    test = b[(b.dday > HOLD) & b.cell.isin(sel) & ~b.market_id.isin(set(base.market_id) | set(wo.market_id))]
    test = test.sort_values("xday").drop_duplicates("market_id").copy()
    test["frac"] = np.where(test.side == "YES", 0.10, 0.05)
    print(h.fmt("R19 holdout bets of the selected cells", h.stats(test), 46))
    i9 = h.bets(h.p[h.p.nonsport & ~h.p.game & (h.p.p_fav >= 0.97) & (h.p.p_fav < 0.999) & (h.p.te >= 8)
                    & (h.p.te <= 30)].assign(side=lambda c: c.fav_side), label="I9")
    hb = base[base.dday > HOLD]
    b2 = pd.concat([hb[COLS], wo[wo.dday > HOLD][COLS]], ignore_index=True)
    b3 = pd.concat([b2, test[COLS]], ignore_index=True)
    i9h = i9[i9.dday > HOLD]
    for lab, bb in (("crowd rule + which one + cash sleeve", b2), ("+ the map's cells", b3)):
        a = __import__("portfolio").two_sleeves(h, bb, i9h, 0.10, t0=HOLD + 1)[0]
        m = h.money(a)
        print(f"   holdout: {lab:<40s} ${m['end']:.1f} ({100 * m['max_dd']:+.1f}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
