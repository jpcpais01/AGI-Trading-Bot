"""R2-3 / I7: a resting bid instead of buying at the market, on the baseline's bets (and on the I9 sleeve).

For each bet decided at 21:00 UTC on day d at our side's price q, a bid rests at q - 1c on days d+1 .. d+3 (the
evening of day d is skipped: the daily low cannot tell fills before 21:00 from fills after). It fills only if the
market trades through it, so our place in the queue does not matter:
  'low'   the day's lowest print on our side is at least 1c under the bid (stray prints count: optimistic);
  'vwap'  the day's average price on our side is at or under the bid (robust to stray prints: conservative).
A filled bid pays the bid, no spread and no fee (makers pay none). An unfilled bid is no bet.

Usage: python -I maker.py WORKDIR
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402
import round1  # noqa: E402


def maker_fill(h: Hunt, b: pd.DataFrame, under: float = 0.01, days: int = 3, how: str = "low") -> pd.DataFrame:
    out = []
    for r in b.itertuples():
        s = h.px.get(r.market_id)
        q = r.p_dec_side if hasattr(r, "p_dec_side") and not pd.isna(getattr(r, "p_dec_side")) else r.p
        bid = round(q - under, 4)
        got = None
        if s is not None and bid > 0.01:
            for t in range(int(r.dday) + 1, int(r.dday) + days + 1):
                i = np.searchsorted(s["day"], t)
                if i >= len(s["day"]) or s["day"][i] != t:
                    continue
                if r.close_day is not None and not pd.isna(r.close_day) and t >= r.close_day:
                    break
                if r.side == "YES":
                    lo_side, avg_side = s["lo"][i], s["vwap"][i]
                else:
                    lo_side, avg_side = 1.0 - s["hi"][i], 1.0 - s["vwap"][i]
                hit = (lo_side <= bid - 0.01) if how == "low" else (avg_side <= bid)
                if hit:
                    got = t
                    break
        out.append(got)
    m = b.copy()
    m["mday"] = out
    m = m[m.mday.notna()].copy()
    m["xday"] = m.mday.astype(int)
    m["p"] = [round((r.p_dec_side if not pd.isna(r.p_dec_side) else r.p) - under, 4) for r in m.itertuples()]
    return m


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    base = h.base.copy()
    base["p_dec_side"] = base.p_dec
    base["payout_yes"] = np.where(base.side == "YES", base.payout_side, 1 - base.payout_side)
    base["last_yes"] = base.last_yes
    base["fee"] = base.fee_rate
    print(h.fmt("baseline as taker", h.stats(base)))
    for how in ("low", "vwap"):
        for under in (0.005, 0.01, 0.02):
            m = maker_fill(h, base, under=under, how=how)
            m = h.settle(m, maker=True)
            miss = base[~base.market_id.isin(set(m.market_id))]
            print(h.fmt(f"maker {how} {100 * under:.1f}c under: filled", h.stats(m)))
            print(h.fmt(f"   the bets it missed (as taker)", h.stats(miss)))
            mm = m.copy()
            mm["frac"] = np.where(mm.side == "YES", 0.10, 0.05)
            print(h.fmt_money("   $100, maker version alone (10/5)", h.money(h.account(mm))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
