"""A $100 account with two sleeves: the baseline first, a second sleeve on the idle cash that is sold to fund the
baseline's bets when cash runs short (round 2, R2-1 and R2-2).

Same marks and rules as hunt.Hunt.account; a sale happens at that day's mark on our side less half the spread and the
taker fee (from 2026-03-30), highest-priced position first (least left to gain).
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "nothing_ever_happens"))
import backtest as B  # noqa: E402


def two_sleeves(h, base: pd.DataFrame, side: pd.DataFrame, side_frac: float | None, t0: int | None = None,
                t1: int = B.TODAY_DAY, base_scale: float = 1.0, sell: bool = True) -> tuple[pd.DataFrame, dict]:
    base = base.copy()
    base["frac"] = base.frac * base_scale
    base["prio"] = 0
    s = side[~side.market_id.isin(set(base.market_id))].copy()
    s["frac"] = side_frac if side_frac is not None else s.frac  # None: each side bet keeps its own frac
    s["prio"] = 1
    if "fee" not in s:
        s["fee"] = 0.0
    if "fee" not in base:
        base["fee"] = 0.0
    if "half_spread" not in base:
        base["half_spread"] = np.where((base.p >= 0.04) & (base.p <= 0.96), 0.005, 0.0005)
    cols = ["market_id", "side", "xday", "p", "pe", "payout_side", "resolved", "close_day", "frac", "prio",
            "half_spread", "fee"]
    b = pd.concat([base[cols], s[cols]], ignore_index=True).sort_values(["xday", "prio", "market_id"]).reset_index(drop=True)
    P = h.paths(b)
    pe = b.pe.to_numpy()
    hs = b.half_spread.to_numpy()
    feer = b.fee.fillna(0).to_numpy()
    fr = b.frac.to_numpy()
    prio = b.prio.to_numpy()
    by_day = defaultdict(list)
    for i, (e, _, _, _) in enumerate(P):
        by_day[e].append(i)
    cash, opened, rows = 100.0, {}, []
    sold = skipped = 0
    start = t0 if t0 is not None else min(by_day)
    for t in range(start, t1 + 1):
        val = 0.0
        for i in list(opened):
            e, l, v, res = P[i]
            if res and t >= l:
                cash += opened.pop(i) * v[-1]
                continue
            val += opened[i] * v[min(t - e, len(v) - 1)]
        eq = cash + val
        for i in by_day.get(t, []):
            want = fr[i] * eq
            if prio[i] == 0 and cash < want and sell:
                # sell side-sleeve positions, highest-priced first, until the baseline bet is funded
                cands = [(P[j][2][min(t - P[j][0], len(P[j][2]) - 1)] * pe[j], j) for j in opened if prio[j] == 1]
                for px_side, j in sorted(cands, reverse=True):
                    if cash >= want:
                        break
                    if P[j][0] == t:
                        continue
                    v_now = P[j][2][min(t - P[j][0], len(P[j][2]) - 1)]
                    fee = (feer[j] if t >= B.FEE_START_DAY else 0.0) * px_side * (1 - px_side)
                    proceeds = opened.pop(j) * v_now * max(0.0, 1.0 - (hs[j] + fee) / max(px_side, 1e-6))
                    val -= opened.get(j, 0.0)  # no-op, kept for clarity
                    cash += proceeds
                    sold += 1
                # recompute the marked value of what is still open
                val = sum(opened[k] * P[k][2][min(t - P[k][0], len(P[k][2]) - 1)] for k in opened)
            stake = min(want, cash)
            if stake < 0.01:
                skipped += 1
                continue
            cash -= stake
            opened[i] = stake
            val += stake * P[i][2][0]
        rows.append((t, cash + val, cash, len(opened)))
    return pd.DataFrame(rows, columns=["day", "equity", "cash", "open"]), {"sold": sold, "skipped": skipped}
