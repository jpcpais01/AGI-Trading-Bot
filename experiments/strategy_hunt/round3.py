"""Round 3 (PREREGISTRATION.md): robustness of the cash sleeve (R3-1), a short-horizon cash sleeve (R3-2), a second
entry on the baseline's own markets (R3-3), and multi-outcome contest leaders as the sleeve (R3-4).

Usage: python -I round3.py WORKDIR
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402


def run(h: Hunt, label: str, sleeve: pd.DataFrame, frac: float = 0.10, base: pd.DataFrame | None = None,
        sale_mult: float = 1.0) -> None:
    base = h.base if base is None else base
    s = sleeve.copy()
    s["half_spread"] = s.half_spread * sale_mult
    s["fee"] = s.fee * sale_mult
    a, st = two_sleeves(h, base, s, frac)
    ah, sth = two_sleeves(h, base[base.dday > HOLD], s[s.dday > HOLD], frac, t0=HOLD + 1)
    print(h.fmt(f"{label}: sleeve bets", h.stats(sleeve), 44))
    print("   " + h.fmt_money(f"with the baseline (sold {st['sold']})", h.money(a), 41)
          + " | holdout " + h.fmt_money("", h.money(ah), 0))


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    p = h.p
    broad = p.nonsport & ~p.game
    band97 = (p.p_fav >= 0.97) & (p.p_fav < 0.999)
    win = (p.te >= 8) & (p.te <= 30)
    fav = lambda c: c.assign(side=c.fav_side)  # noqa: E731
    i9 = h.bets(fav(p[broad & band97 & win]), label="I9")
    print("BASELINE alone: " + h.fmt_money("", h.money(h.account(h.base)), 0) + " | holdout "
          + h.fmt_money("", h.money(h.account(h.base[h.base.dday > HOLD], t0=HOLD + 1)), 0))
    print("\nR3-1 robustness of the cash sleeve (10% a sleeve bet)")
    run(h, "I9 as is", i9)
    run(h, "I9 costs x2 (entry and sale)", h.settle(i9, cost=2.0), sale_mult=2.0)
    run(h, "I9 costs x3 (entry and sale)", h.settle(i9, cost=3.0), sale_mult=3.0)
    run(h, "I9 filled a day late", h.bets(fav(p[broad & band97 & win]), lag=1, label="I9 lag1"))
    run(h, "sports included", h.bets(fav(p[band97 & win]), label="I9 sports"))
    run(h, "96-99.9c", h.bets(fav(p[broad & (p.p_fav >= 0.96) & (p.p_fav < 0.999) & win]), label="I9 96"))
    run(h, "2-30 days", h.bets(fav(p[broad & band97 & (p.te >= 2) & (p.te <= 30)]), label="I9 2-30"))
    run(h, "8-60 days", h.bets(fav(p[broad & band97 & (p.te >= 8) & (p.te <= 60)]), label="I9 8-60"))
    run(h, "top 100 only", h.bets(fav(p[broad & band97 & win & (p.rk <= 100)]), label="I9 top100"))
    print("\nR3-2 short-horizon cash sleeve")
    run(h, "97-99.9c, 2-7 days", h.bets(fav(p[broad & band97 & (p.te >= 2) & (p.te <= 7)]), label="short"))

    print("\nR3-3 a second entry on the baseline's markets 7 days after the first")
    pi = p.set_index(["market_id", "day"])
    rows = []
    for r in h.base.itertuples():
        k = (r.market_id, int(r.dday) + 7)
        if k not in pi.index:
            continue
        x = pi.loc[k]
        q = x.p_dec if r.side == "YES" else 1 - x.p_dec
        if not (0.80 <= q < 0.99) or x.te < 8 or not x.open_at_dec or pd.isna(x.f0) or x.f0_day < 0 or x.f0_day > 20730:
            continue
        rows.append({**x.to_dict(), "market_id": r.market_id, "day": int(r.dday) + 7, "side": r.side,
                     "frac_base": r.frac})
    add = pd.DataFrame(rows)
    addb = h.bets(add, label="addon")
    addb["frac"] = addb.frac_base
    print(h.fmt("add-on bets", h.stats(addb), 44))
    print(h.fmt("their first entries", h.stats(h.base[h.base.market_id.isin(set(addb.market_id))]), 44))
    cols = ["unit", "market_id", "side", "xday", "dday", "p", "pe", "payout_side", "resolved", "close_day", "pnl",
            "frac", "event_id", "sleeve", "half_spread", "fee"]
    bb = h.base.copy()
    bb["fee"] = bb.fee_rate
    addb["unit"] = "A:" + addb.market_id
    both = pd.concat([bb[cols], addb[cols]], ignore_index=True)
    print("   " + h.fmt_money("baseline + add-ons", h.money(h.account(both)), 41) + " | holdout "
          + h.fmt_money("", h.money(h.account(both[both.dday > HOLD], t0=HOLD + 1)), 0))
    a, st = two_sleeves(h, both, i9, 0.10)
    ah, _ = two_sleeves(h, both[both.dday > HOLD], i9[i9.dday > HOLD], 0.10, t0=HOLD + 1)
    print("   " + h.fmt_money(f"baseline + add-ons + I9 10% (sold {st['sold']})", h.money(a), 41) + " | holdout "
          + h.fmt_money("", h.money(ah), 0))

    print("\nR3-4 leaders of non-sports multi-outcome contests as the sleeve")
    lead = h.bets(p[(p.mtype == "Multi-outcome") & p.nonsport & (p.p_dec >= 0.80) & (p.p_dec < 0.99) & win]
                  .assign(side="YES"), label="leaders")
    for f in (0.05, 0.10):
        run(h, f"leaders at {100 * f:.0f}%", lead, frac=f)

    print("\nI9's losses")
    v = i9[i9.resolved & (i9.win == 0) & (i9.payout_side.sub(0.5).abs() > 1e-9)]
    for r in v.itertuples():
        print(f"   {r.question[:90]} | {r.side} at {100 * r.p:.1f}c on day {pd.Timestamp(int(r.xday) * 86400, unit='s').date()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
