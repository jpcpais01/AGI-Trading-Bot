"""Round 12 (PREREGISTRATION.md): decided outcomes waiting for their payout.
S4 sports after the game (round 10's slug rule, decision day after the slug's date), S5 non-sports markets past
gamma's scheduled end; the favourite at 97-99.9c, first qualifying day, the panel's timing and costs; then each at 10%
a bet in the cash sleeve's sold sleeve, next to the crowd rule.

Usage: python -I round12.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402
import sports  # noqa: E402

JAN24 = 19723


def accounts(h: Hunt, label: str, side: pd.DataFrame) -> None:
    out = [label]
    for wname, t0 in (("whole", None), ("from Jan 2024", JAN24), ("holdout", HOLD + 1)):
        bb = h.base if t0 is None else h.base[h.base.dday >= t0]
        ss = side if t0 is None else side[side.dday >= t0]
        a, st = two_sleeves(h, bb, ss, None, t0=t0)
        m = h.money(a)
        out.append(f"{wname} ${m['end']:.1f} ({100 * m['max_dd']:+.1f}%, sold {st['sold']})")
    print("   " + " | ".join(out))


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    p = h.p
    band97 = (p.p_fav >= 0.97) & (p.p_fav < 0.999)
    win = (p.te >= 8) & (p.te <= 30)
    i9 = h.bets(p[p.nonsport & ~p.game & band97 & win].assign(side=lambda c: c.fav_side), label="I9").assign(frac=0.10)

    gm = sports.games(w)[["market_id", "slug_day", "league", "family"]]
    ps = p.merge(gm, on="market_id")
    s4 = h.bets(ps[(ps.day >= ps.slug_day + 1) & (ps.p_fav >= 0.97) & (ps.p_fav < 0.999)]
                .assign(side=lambda c: c.fav_side), label="S4").assign(frac=0.10)
    s5 = h.bets(p[p.nonsport & (p.te <= -1) & band97].assign(side=lambda c: c.fav_side), label="S5").assign(frac=0.10)
    print(f"sports main match markets in the panel: {ps.market_id.nunique()}")
    for lab, b in (("S4 sports after the game", s4), ("S5 non-sports past the end", s5)):
        print(h.fmt(lab, h.stats(b), 30))
        lost = b[b.resolved & (b.win == 0) & (b.payout_side.sub(0.5).abs() > 1e-9)]
        print(f"   held {b.hold_days.mean():.1f} days on average; {int((~b.resolved).sum())} still open; losses: "
              + "; ".join(f"{r.question[:60]} ({100 * r.p:.1f}c)" for r in lost.head(8).itertuples()))
    print("\naccounts (crowd rule first; the sold sleeve as listed)")
    accounts(h, "crowd rule + cash sleeve", i9)
    for lab, b in (("+ S4 at 10%", s4), ("+ S5 at 10%", s5), ("+ S4 + S5 at 10%", pd.concat([s4, s5]))):
        side = pd.concat([i9, b], ignore_index=True).drop_duplicates("market_id")
        accounts(h, lab, side)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
