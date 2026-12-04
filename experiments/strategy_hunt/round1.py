"""Round 1: the pre-registered ideas I1-I9 (PREREGISTRATION.md), development and holdout side by side.

Usage: python -I round1.py WORKDIR OUT.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402


def fav(c: pd.DataFrame) -> pd.DataFrame:
    return c.assign(side=c.fav_side)


def ideas(h: Hunt) -> dict:
    p = h.p
    band = (p.p_fav >= 0.80) & (p.p_fav < 0.99)
    win = (p.te >= 8) & (p.te <= 30)
    broad = p.nonsport & ~p.game
    out = {
        "I1a deadline top300": fav(p[(p.mtype == "Deadline") & band & win]),
        "I1b deadline rank 101-300": fav(p[(p.mtype == "Deadline") & band & win & (p.rk > 100)]),
        "I2 every non-sports fav": fav(p[broad & band & win]),
        "I3 yes favourites": p[broad & (p.p_dec >= 0.80) & (p.p_dec < 0.99) & win].assign(side="YES"),
        "I4 sell the field": p[(p.mtype == "Multi-outcome") & (p.p_dec >= 0.01) & (p.p_dec < 0.20) & win].assign(side="NO"),
        "I5 rising favourites": fav(p[broad & band & win & (p.mom7 >= 0.03)]),
        "I6 buy the scare": fav(p[broad & (p.hi7_fav >= 0.90) & (p.p_fav >= 0.55) & (p.p_fav <= 0.85) & win]),
        "I8 short horizon 2-7d": fav(p[broad & band & (p.te >= 2) & (p.te <= 7)]),
        "I9 certainty 97-99.9c": fav(p[broad & (p.p_fav >= 0.97) & (p.p_fav < 0.999) & win]),
    }
    return out


def main() -> int:
    w, out_path = Path(sys.argv[1]), Path(sys.argv[2])
    h = Hunt(w)
    res = {}
    print(h.fmt("BASELINE (crowd rule)", h.stats(h.base)))
    bm = h.money(h.account(h.base))
    print(h.fmt_money("BASELINE 10%/5%", bm))
    hb = h.money(h.account(h.base[h.base.dday > HOLD], t0=HOLD + 1))
    print(h.fmt_money("BASELINE holdout only", hb))
    for name, c in ideas(h).items():
        b = h.bets(c, label=name)
        s = h.stats(b)
        res[name] = {"stats": s}
        print("\n" + h.fmt(name, s))
        if not s.get("n"):
            continue
        # breakdowns for the record (I10): area, type, side
        for col in ("area", "mtype", "side"):
            for k, g in b.groupby(col):
                if len(g) >= 20:
                    print("   " + h.fmt(f"{col}={k}", h.stats(g), 31))
        # its own account at 5% a bet, and as a second sleeve next to the baseline
        m = h.money(h.account(b, frac=0.05))
        comb = h.combine(b, frac=0.05)
        mc = h.money(h.account(comb, sort=("xday", "sleeve", "unit", "market_id")))
        res[name].update({"alone_5pct": m, "with_baseline": mc})
        print("   " + h.fmt_money("alone at 5% a bet", m, 31))
        print("   " + h.fmt_money("baseline + this at 5%", mc, 31) + f"  (baseline alone ${bm['end']:.0f}, {100 * bm['max_dd']:.1f}%)")
    out_path.write_text(json.dumps(res, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
