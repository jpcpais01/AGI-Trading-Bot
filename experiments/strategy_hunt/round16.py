"""Round 16 (PREREGISTRATION.md).
R16-a: PR 66's "which one?" favourites (multi-outcome, daily top 100, the crowd's favourite at 90-97c, 8-30 days,
10% Yes / 5% No) next to the crowd rule, with and without the cash sleeve, on this engine.
R16-b: fade the whale's longshot (takers bought $10k+ of a sub-30c side before 21:00 and pushed it up): bet the
favourite at the usual evening fill, 8-60 days left, non-sports, non-game.

Usage: python -I round16.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402
from wallets import load_fills, outcomes  # noqa: E402

JAN24 = 19723
WINDOWS = (("whole", None), ("from Jan 2024", JAN24), ("holdout", HOLD + 1))
COLS = ["market_id", "side", "xday", "dday", "p", "pe", "payout_side", "resolved", "close_day", "frac",
        "half_spread", "fee", "event_id", "pnl"]


def line(h: Hunt, label: str, base: pd.DataFrame, side: pd.DataFrame | None, frac) -> str:
    out = [label]
    for wname, t0 in WINDOWS:
        bb = base if t0 is None else base[base.dday >= t0]
        if side is None:
            a = h.account(bb, t0=t0)
        else:
            ss = side if t0 is None else side[side.dday >= t0]
            a, _ = two_sleeves(h, bb, ss, frac, t0=t0)
        m = h.money(a)
        out.append(f"{wname} ${m['end']:.1f} ({100 * m['max_dd']:+.1f}%)")
    return " | ".join(out)


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    p = h.p
    i9 = h.bets(p[p.nonsport & ~p.game & (p.p_fav >= 0.97) & (p.p_fav < 0.999) & (p.te >= 8) & (p.te <= 30)]
                .assign(side=lambda c: c.fav_side), label="I9")
    base = h.base.copy()
    if "half_spread" not in base:
        base["half_spread"] = np.where((base.p >= 0.04) & (base.p <= 0.96), 0.005, 0.0005)
    if "fee" not in base:
        base["fee"] = 0.0

    # R16-a
    wo = h.bets(p[(p.mtype == "Multi-outcome") & (p.rk <= 100) & (p.vol7 >= 10_000) & (p.p_fav >= 0.90)
                  & (p.p_fav < 0.97) & (p.te >= 8) & (p.te <= 30)].assign(side=lambda c: c.fav_side), label="which")
    wo = wo[~wo.market_id.isin(set(base.market_id))].copy()
    wo["frac"] = np.where(wo.side == "YES", 0.10, 0.05)
    print(h.fmt("R16-a 'which one?' favourites", h.stats(wo), 34))
    both = pd.concat([base[COLS], wo[COLS]], ignore_index=True)
    print("   " + line(h, "crowd rule alone", base, None, None))
    print("   " + line(h, "crowd rule + cash sleeve", base, i9, 0.10))
    print("   " + line(h, "crowd rule + which one", both, None, None))
    print("   " + line(h, "crowd rule + which one + cash sleeve", both, i9, 0.10))

    # R16-b
    meta = outcomes(w)
    f = load_fills(w, meta)
    f = f[(f.timestamp % 86400) < 21 * 3600]
    ls_yes = (f.side == "BUY") & (f.price < 0.30)
    ls_no = (f.side == "SELL") & (f.price > 0.70)
    g = f[ls_yes | ls_no].assign(ls=np.where(ls_yes[ls_yes | ls_no], "YES", "NO"),
                                 day=lambda x: (x.timestamp // 86400).astype(int))
    agg = g.groupby(["market_id", "day", "ls"]).usd_amount.sum().reset_index()
    agg = agg[agg.usd_amount >= 10_000]
    c = p[p.nonsport & ~p.game & (p.te >= 8) & (p.te <= 60)].merge(agg, on=["market_id", "day"])
    pushed = np.where(c.ls == "YES", c.p_dec > c.p1, c.p_dec < c.p1)
    c = c[pushed & c.p1.notna()].assign(side=lambda x: np.where(x.ls == "YES", "NO", "YES"))
    fb = h.bets(c, label="fade")
    print(h.fmt("R16-b fade the whale's longshot", h.stats(fb), 34))
    for lo, hi in ((0.0, 0.7), (0.7, 0.9), (0.9, 0.97), (0.97, 1.0)):
        x = fb[(fb.p >= lo) & (fb.p < hi)]
        print("   " + h.fmt(f"favourite paid {100 * lo:.0f}-{100 * hi:.0f}c", h.stats(x), 31))
    side = pd.concat([i9.assign(frac=0.10), fb.assign(frac=0.10)], ignore_index=True).drop_duplicates("market_id")
    print("   " + line(h, "crowd rule + cash sleeve + fades in the sold sleeve", base, side, None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
