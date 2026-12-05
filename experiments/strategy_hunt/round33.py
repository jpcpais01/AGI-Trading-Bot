"""Round 33 (PREREGISTRATION.md): PR 66's recycling, cross-checked on this engine.

portfolio.two_sleeves plus one step: when a held bet (crowd rule or "which one?") still lacks cash after the sleeve
is sold, sell held positions marked at 99c+ on our side, highest first, at the mark less `haircut` and the fee
(R33-a); or sell from one pool, sleeve and 99c+ held positions together, highest price first (R33-b).

Usage: python -I round33.py W
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "nothing_ever_happens"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest as B  # noqa: E402
from hunt import Hunt, HOLD  # noqa: E402
from round21 import combined  # noqa: E402

JAN24 = 19723
WINDOWS = (("whole", None), ("from Jan 2024", JAN24), ("holdout", HOLD + 1))


def account(h: Hunt, base: pd.DataFrame, side: pd.DataFrame, side_frac: float, t0: int | None = None,
            mode: str = "none", haircut: float = 0.002, floor: float = 0.99) -> tuple[pd.DataFrame, dict]:
    """mode: 'none' (= portfolio.two_sleeves), 'after' (R33-a), 'pool' (R33-b)."""
    base = base.copy()
    base["prio"] = 0
    s = side[~side.market_id.isin(set(base.market_id))].copy()
    s["frac"] = side_frac
    s["prio"] = 1
    for x in (base, s):
        if "fee" not in x:
            x["fee"] = 0.0
        if "half_spread" not in x:
            x["half_spread"] = np.where((x.p >= 0.04) & (x.p <= 0.96), 0.005, 0.0005)
    cols = ["market_id", "side", "xday", "p", "pe", "payout_side", "resolved", "close_day", "frac", "prio",
            "half_spread", "fee"]
    b = pd.concat([base[cols], s[cols]], ignore_index=True).sort_values(["xday", "prio", "market_id"]).reset_index(drop=True)
    P = h.paths(b)
    pe, hs, feer = b.pe.to_numpy(), b.half_spread.to_numpy(), b.fee.fillna(0).to_numpy()
    fr, prio = b.frac.to_numpy(), b.prio.to_numpy()
    by_day = defaultdict(list)
    for i, (e, _, _, _) in enumerate(P):
        by_day[e].append(i)
    cash, opened, rows = 100.0, {}, []
    sold = recycled = 0
    start = t0 if t0 is not None else min(by_day)

    def mark(j: int, t: int) -> float:
        return P[j][2][min(t - P[j][0], len(P[j][2]) - 1)]

    def sell(j: int, t: int, cut: float) -> float:
        v = mark(j, t)
        px = v * pe[j]
        fee = (feer[j] if t >= B.FEE_START_DAY else 0.0) * px * (1 - px)
        return opened.pop(j) * v * max(0.0, 1.0 - (cut + fee) / max(px, 1e-6))

    for t in range(start, B.TODAY_DAY + 1):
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
            if prio[i] == 0 and cash < want:
                sleeve = [(mark(j, t) * pe[j], j, hs[j]) for j in opened if prio[j] == 1 and P[j][0] != t]
                own = [(mark(j, t) * pe[j], j, haircut) for j in opened if prio[j] == 0 and P[j][0] != t]
                own = [c for c in own if c[0] >= floor]
                if mode == "pool":
                    queues = [sorted(sleeve + own, reverse=True)]
                elif mode == "after":
                    queues = [sorted(sleeve, reverse=True), sorted(own, reverse=True)]
                else:
                    queues = [sorted(sleeve, reverse=True)]
                for q in queues:
                    for _, j, cut in q:
                        if cash >= want:
                            break
                        if prio[j] == 0:
                            recycled += 1
                        else:
                            sold += 1
                        cash += sell(j, t, cut)
                val = sum(opened[k] * mark(k, t) for k in opened)
            stake = min(want, cash)
            if stake < 0.01:
                continue
            cash -= stake
            opened[i] = stake
            val += stake * P[i][2][0]
        rows.append((t, cash + val, cash, len(opened)))
    return pd.DataFrame(rows, columns=["day", "equity", "cash", "open"]), {"sold": sold, "recycled": recycled}


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    both, i9 = combined(h)
    res = {}
    for lab, mode, cut in (("today (no recycling)", "none", 0.002), ("R33-a recycle after the sleeve", "after", 0.002),
                           ("R33-b one pool", "pool", 0.002), ("R33-a, held sold 1c under", "after", 0.01),
                           ("R33-b, held sold 1c under", "pool", 0.01)):
        out = []
        for _, t0 in WINDOWS:
            bb = both if t0 is None else both[both.dday >= t0]
            ss = i9 if t0 is None else i9[i9.dday >= t0]
            a, st = account(h, bb, ss, 0.10, t0=t0, mode=mode, haircut=cut)
            out.append({**h.money(a), **st})
        res[lab] = out
        print(f"{lab:<32s} " + " | ".join(f"{n} ${x['end']:.1f} ({100 * x['max_dd']:+.1f}%; sold {x['sold']}, "
                                            f"recycled {x['recycled']})" for (n, _), x in zip(WINDOWS, out)))
    ref = res["today (no recycling)"]
    for lab in ("R33-a recycle after the sleeve", "R33-b one pool"):
        ok = all(y["end"] > x["end"] and y["max_dd"] >= x["max_dd"] - 0.01 for x, y in zip(ref, res[lab]))
        print(f"{lab}: {'PASS' if ok else 'fail'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
