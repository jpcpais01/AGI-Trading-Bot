"""Round 8: the central-bank decision rule (R7-a) next to the crowd rule, with and without the cash sleeve.

R7-a bets on markets the crowd rule does not already bet are added as core bets with the crowd rule's stakes (10% on
Yes, 5% on No); the cash sleeve (I9, 10% a bet) fills the idle cash and is sold to fund either.
Added after seeing round 7 (R7-a just missed the development bar), so this is not a pre-registered pass.

Usage: python -I round8.py WORKDIR
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402
from round7 import CB  # noqa: E402

JAN24 = 19723


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    p = h.p
    band = (p.p_fav >= 0.80) & (p.p_fav < 0.99)
    cb = h.bets(p[p.event_title.fillna("").str.contains(CB) & p.nonsport & band & (p.te >= 1) & (p.te <= 30)]
                .assign(side=lambda c: c.fav_side), label="cb")
    base = h.base
    new = cb[~cb.market_id.isin(set(base.market_id))].copy()
    print(h.fmt("central-bank bets the crowd rule does not make", h.stats(new), 46))
    print(h.fmt("central-bank bets it already makes", h.stats(cb[cb.market_id.isin(set(base.market_id))]), 46))
    new["frac"] = np.where(new.side == "YES", 0.10, 0.05)
    new["unit"] = "C:" + new.market_id
    new["fee_rate"] = new.fee
    cols = ["unit", "market_id", "side", "xday", "dday", "p", "pe", "payout_side", "resolved", "close_day", "pnl",
            "frac", "event_id", "sleeve", "half_spread", "fee_rate", "last_yes"]
    b2 = base.copy()
    core = pd.concat([b2[cols], new[cols]], ignore_index=True)
    core["fee"] = core.fee_rate
    i9 = h.bets(p[p.nonsport & ~p.game & (p.p_fav >= 0.97) & (p.p_fav < 0.999) & (p.te >= 8) & (p.te <= 30)]
                .assign(side=lambda c: c.fav_side), label="I9")
    for wname, t0 in (("whole period", None), ("from Jan 2024", JAN24), ("holdout", HOLD + 1)):
        bb = base if t0 is None else base[base.dday >= t0]
        cc = core if t0 is None else core[core.dday >= t0]
        ss = i9 if t0 is None else i9[i9.dday >= t0]
        print(f"\n{wname}")
        print("  " + h.fmt_money("crowd rule", h.money(h.account(bb, t0=t0)), 40))
        print("  " + h.fmt_money("crowd rule + central banks", h.money(h.account(cc, t0=t0)), 40))
        a, _ = two_sleeves(h, bb, ss, 0.10, t0=t0)
        print("  " + h.fmt_money("crowd rule + cash sleeve", h.money(a), 40))
        a, _ = two_sleeves(h, cc, ss, 0.10, t0=t0)
        print("  " + h.fmt_money("crowd rule + central banks + cash sleeve", h.money(a), 40))
    return 0


if __name__ == "__main__":
    sys.exit(main())
