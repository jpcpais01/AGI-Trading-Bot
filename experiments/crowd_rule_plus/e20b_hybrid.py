"""E20b: decide on the fresh hourly price at 21:00 UTC (E20), but fill on real trades: that evening's VWAP after 21:00
($100+ traded, the engine's fill). The hourly price history can be stale on thin strikes (a last trade from hours
ago), which flatters any bet against it; real trades can't be stale.
Usage: python -I e20b_hybrid.py <touch_events.jsonl>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402
import wide as W  # noqa: E402

HERE = Path(__file__).resolve().parent


def show(label, b, width=46):
    if len(b) == 0:
        print(f"  {label:<{width}} no bets"); return
    lo, hi = H.ci(b)
    print(f"  {label:<{width}} {len(b):>5} bets {b.pnl.mean() * 100:+6.1f}c (95% {lo * 100:+.1f} to {hi * 100:+.1f})  lost {int(b.lost.sum())}  avg price {b.p.mean() * 100:.0f}c", flush=True)


def main():
    mk = W.markets(Path(sys.argv[1]))
    h = W.hist(mk)
    c = pd.read_parquet(HERE / "intraday_21.parquet")
    c["day"] = ((c.t - 75600) // 86400).astype("int64")
    late = h.dm[["market_id", "day", "late"]].dropna()
    c = c.merge(late, on=["market_id", "day"], how="left")
    L = h.lab
    for col in ("close_day", "payout_yes", "fee_rate"):
        c[col + "_l"] = c.market_id.map(L[col])
    c["edge"] = c.p_model - c.p_yes
    print(f"{len(c):,} decisions at 21:00 UTC, {int(c.late.notna().sum()):,} with an evening fill ($100+ traded after 21:00)")
    for X in (0.05, 0.10, 0.15, 0.20):
        q = c[(c.edge.abs() >= X) & c.late.notna() & (c.day <= H.LAST)].sort_values("t").groupby("market_id").head(1).copy()
        q["side"] = np.where(q.edge > 0, "YES", "NO")
        q = q[q.payout_yes.isin([0.0, 1.0])]
        for fill, lab in (("late", "evening VWAP (real trades)"), ("p_yes", "the hourly price (as E20)")):
            b = q.copy()
            px = b[fill]
            b["p"] = np.where(b.side == "YES", px, 1 - px)
            b = b[(b.p > 0.001) & (b.p < 0.999)].copy()
            b["hs"] = np.where((b.p >= 0.04) & (b.p <= 0.96), 0.005, 0.0005)
            b["pe"] = b.p + b.hs + np.where(b.day >= H.FEE_START, b.fee_rate_l.fillna(0), 0) * b.p * (1 - b.p)
            b["payout"] = np.where(b.side == "YES", b.payout_yes, 1 - b.payout_yes)
            b["pnl"] = b.payout / b.pe - 1
            b["lost"] = b.payout < 0.5
            show(f"|edge| >= {X:.2f}, filled at {lab}", b, width=56)
            if X in (0.10, 0.20) and fill == "late":
                for k, g in b.groupby("kind"):
                    show(f"    {k}", g, width=56)
                for k, g in b.groupby("side"):
                    show(f"    bought {k}", g, width=56)
                show("    Jan-Jun 2026", b[b.day < H.day_of("2026-07-01")], width=56)
                show("    Jul-Oct 2026", b[b.day >= H.day_of("2026-07-01")], width=56)
        gap = (q.late - q.p_yes)
        print(f"    hourly price vs the evening's trades on these bets: median gap {100 * gap.median():+.1f}c, "
              f"in the model's direction {100 * (np.sign(gap) == np.sign(q.edge)).mean():.0f}% of the time")


if __name__ == "__main__":
    main()
