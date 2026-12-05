"""Round 17 (PREREGISTRATION.md): the liquid-favourite rule (top 100, 90-97c, 8-30 days, 10% Yes / 5% No) on binary
markets (R17-a), and R16-a's multi-outcome rule on ranks 101-300 (R17-b, a check).

Usage: python -I round17.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt  # noqa: E402
from round16 import COLS, line  # noqa: E402


def main() -> int:
    h = Hunt(Path(sys.argv[1]))
    p = h.p
    i9 = h.bets(p[p.nonsport & ~p.game & (p.p_fav >= 0.97) & (p.p_fav < 0.999) & (p.te >= 8) & (p.te <= 30)]
                .assign(side=lambda c: c.fav_side), label="I9")
    base = h.base.copy()
    base["half_spread"] = np.where((base.p >= 0.04) & (base.p <= 0.96), 0.005, 0.0005)
    if "fee" not in base:
        base["fee"] = 0.0
    fav = (p.p_fav >= 0.90) & (p.p_fav < 0.97) & (p.te >= 8) & (p.te <= 30)
    top = (p.rk <= 100) & (p.vol7 >= 10_000)

    def rule(c, label):
        b = h.bets(c.assign(side=lambda x: x.fav_side), label=label)
        b = b[~b.market_id.isin(set(base.market_id))].copy()
        b["frac"] = np.where(b.side == "YES", 0.10, 0.05)
        return b

    wo = rule(p[(p.mtype == "Multi-outcome") & top & fav], "which")
    bi = rule(p[(p.mtype != "Multi-outcome") & ~p.game & p.nonsport & top & fav], "binary")
    bi = bi[~bi.market_id.isin(set(wo.market_id))]
    w3 = rule(p[(p.mtype == "Multi-outcome") & (p.rk > 100) & fav], "which 101-300")
    print(h.fmt("R17-a binary liquid favourites", h.stats(bi), 34))
    for a, g in bi.groupby("area"):
        print("   " + h.fmt(a, h.stats(g), 31))
    print(h.fmt("R17-b which one? ranks 101-300", h.stats(w3), 34))
    print(h.fmt("(R16-a which one?, top 100)", h.stats(wo), 34))
    b2 = pd.concat([base[COLS], wo[COLS]], ignore_index=True)
    b3 = pd.concat([base[COLS], wo[COLS], bi[COLS]], ignore_index=True)
    print("   " + line(h, "crowd rule + which one + cash sleeve", b2, i9, 0.10))
    print("   " + line(h, "+ binary liquid favourites", b3, i9, 0.10))
    print("   " + line(h, "crowd rule + binary liquid favourites + cash sleeve",
                       pd.concat([base[COLS], bi[COLS]], ignore_index=True), i9, 0.10))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
