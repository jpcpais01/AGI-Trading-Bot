"""Round 14 follow-up: the crowd rule + cash sleeve with the measured costs at 97c+ (0.13c each way instead of
0.05c: taker sells got 0.12c under the day's VWAP, taker buys paid 0.14c over it; spread.py).

Usage: python -I round14_account.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "nothing_ever_happens"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest as B  # noqa: E402
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402

JAN24 = 19723


def main() -> int:
    h = Hunt(Path(sys.argv[1]))
    p = h.p
    i9 = h.bets(p[p.nonsport & ~p.game & (p.p_fav >= 0.97) & (p.p_fav < 0.999) & (p.te >= 8) & (p.te <= 30)]
                .assign(side=lambda c: c.fav_side), label="I9")
    for lab, hs in (("as assumed (0.05c)", None), ("measured (0.13c)", 0.0013), ("3x measured (0.39c)", 0.0039)):
        b = i9.copy()
        if hs is not None:
            b["half_spread"] = np.where(b.p > 0.96, hs, b.half_spread)
            fee = np.where(b.xday >= B.FEE_START_DAY, b.fee, 0.0) * b.p * (1 - b.p)
            b["pe"] = b.p + b.half_spread + fee
            b["pnl"] = np.where(b.resolved, b.payout_side.fillna(0) / b.pe - 1, b.pnl)
        out = [f"cash sleeve costs {lab}: {100 * b.pnl.mean():+.2f}c a bet"]
        for wname, t0 in (("whole", None), ("from Jan 2024", JAN24), ("holdout", HOLD + 1)):
            bb = h.base if t0 is None else h.base[h.base.dday >= t0]
            ss = b if t0 is None else b[b.dday >= t0]
            a, st = two_sleeves(h, bb, ss, 0.10, t0=t0)
            m = h.money(a)
            out.append(f"{wname} ${m['end']:.1f} ({100 * m['max_dd']:+.1f}%)")
        print(" | ".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
