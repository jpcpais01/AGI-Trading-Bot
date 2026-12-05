"""Round 27 (PREREGISTRATION.md): the crowd rule's bet in the long tail.

Round 24's markets (standalone Yes/No markets never in the daily top 300). Every day with 8-30 days left to the
scheduled end's date: the decision price (VWAP before 21:00 UTC, $100+, else the last $100+ day up to 3 days back);
the favourite at 80-99c qualifies; the first qualifying day with a fill (that evening's VWAP, $100+, else the next
day's VWAP, $100+) is the bet, held to the end. Cost: 1.5c over the VWAP (measured in thin books, rounds 23 and 25)
plus the fee.

Usage: python -I round27.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "nothing_ever_happens"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest as B  # noqa: E402
from hunt import Hunt  # noqa: E402
from round21 import COLS, account_line, combined, daily, markets, passes  # noqa: E402
from round24 import FEE, WHERE  # noqa: E402

COST = 0.015


def candidates(m: pd.DataFrame, dm: pd.DataFrame) -> pd.DataFrame:
    dm = dm.copy()
    dm["usd_late"] = dm.usd_late.fillna(0.0)
    dm["usd_e"] = dm.usd - dm.usd_late
    dm["vwap_e"] = (dm.vwap * dm.usd - dm.vwap_late.fillna(0) * dm.usd_late) / dm.usd_e.where(dm.usd_e > 0)
    active = set(dm.market_id)
    m = m[m.market_id.isin(active)]
    cal = m[["market_id", "target"]].loc[m.index.repeat(23)].copy()
    cal["day"] = cal.target - 30 + cal.groupby(level=0).cumcount().to_numpy()
    cal = cal.reset_index(drop=True)
    same = dm[["market_id", "day", "usd_e", "vwap_e", "usd_late", "vwap_late"]]
    x = cal.merge(same, on=["market_id", "day"], how="left")
    good = dm.loc[dm.usd >= 100, ["market_id", "day", "vwap"]]
    x["prev"] = np.nan
    for k in (1, 2, 3):        # nearest first: d-1, then d-2, then d-3
        g = good.assign(day=good.day + k).rename(columns={"vwap": f"v{k}"})
        x = x.merge(g, on=["market_id", "day"], how="left")
        x["prev"] = x.prev.fillna(x[f"v{k}"])
    nxt = good.assign(day=good.day - 1).rename(columns={"vwap": "next_vwap"})
    x = x.merge(nxt, on=["market_id", "day"], how="left")
    x["p_dec"] = np.where(x.usd_e >= 100, x.vwap_e, x.prev)
    late_ok = x.usd_late >= 100
    x["fill"] = np.where(late_ok, x.vwap_late, x.next_vwap)
    x["xday"] = np.where(late_ok, x.day, x.day + 1)
    x = x[x.p_dec.notna() & x.fill.notna()]
    x["p_fav"] = np.maximum(x.p_dec, 1 - x.p_dec)
    x = x[(x.p_fav >= 0.80) & (x.p_fav < 0.99)]
    x = x.sort_values(["market_id", "day"]).groupby("market_id", sort=False).head(1)
    x["side"] = np.where(x.p_dec >= 0.5, "YES", "NO")
    return x.merge(m.drop(columns=["target"]), on="market_id")


def settle(b: pd.DataFrame, cost: float) -> pd.DataFrame:
    b = b.copy()
    b["p"] = np.where(b.side == "YES", b.fill, 1 - b.fill)
    b = b[(b.p > 0.005) & (b.p < 0.995)].copy()
    b["dday"] = b.day
    b["half_spread"] = np.where((b.p >= 0.04) & (b.p <= 0.96), 0.005, 0.0005)
    b["fee"] = FEE
    feec = np.where(b.xday >= B.FEE_START_DAY, b.fee, 0.0) * b.p * (1 - b.p)
    b["pe"] = b.p + (b.half_spread if cost is None else cost) + feec
    b["payout_side"] = np.where(b.side == "YES", b.payout_yes, 1 - b.payout_yes)
    b["resolved"] = True
    b["close_day"] = b.target + 1
    b["pnl"] = b.payout_side / b.pe - 1
    b["win"] = (b.payout_side >= 0.999).astype(float)
    b["hold_days"] = (b.close_day - b.xday).clip(lower=1)
    return b


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    m = markets(w, WHERE)
    m = m[~m.market_id.isin(set(h.p.market_id.astype(str)))].reset_index(drop=True)
    dm = daily(w, m.market_id.tolist(), int(m.target.min()) - 34, int(m.target.max()))
    c = candidates(m, dm)
    print(f"long-tail standalone markets {len(m):,}; with a qualifying favourite 8-30 days out and a fill: {len(c):,}")
    a = settle(c, COST)
    s = h.stats(a)
    print(h.fmt("R27-a long-tail favourites (1.5c)", s, 34) + f"  -> {'PASS' if passes(s) else 'fail'}")
    print(f"   won {100 * a.win.mean():.1f}% at {100 * a.p.mean():.1f}c paid; days left at the decision "
          f"{(a.target - a.dday).mean():.1f}")
    print("   " + h.fmt("at half a tick (reference)", h.stats(settle(c, None)), 31))
    print("   " + h.fmt("Yes favourites", h.stats(a[a.side == "YES"]), 31))
    print("   " + h.fmt("No favourites", h.stats(a[a.side == "NO"]), 31))
    for lo, hi in ((0.80, 0.90), (0.90, 0.95), (0.95, 0.99)):
        print("   " + h.fmt(f"paid {100 * lo:.0f}-{100 * hi:.0f}c", h.stats(a[(a.p >= lo) & (a.p < hi)]), 31))
    one = a.sort_values("dday").groupby("event_id").head(1)
    print("   " + h.fmt("one bet per event", h.stats(one), 31))
    print("   " + h.fmt("15-30 days left", h.stats(a[(a.target - a.dday) >= 15]), 31))
    if passes(s):
        both, i9 = combined(h)
        top = a.sort_values(["xday", "market_id"]).groupby("xday").head(5).copy()
        top["frac"] = 0.02
        top["p"] = top["pe"]
        print("\naccount (crowd rule + which one + cash sleeve; whole / hunt holdout from Aug 2025)")
        print("   " + account_line(h, "without long-tail favourites", both, i9))
        print("   " + account_line(h, f"+ R27-a ({len(top)} bets, 2% each)",
                                   pd.concat([both, top[COLS]], ignore_index=True), i9))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
