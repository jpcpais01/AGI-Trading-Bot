"""Round 41 (PREREGISTRATION.md): who sells the lottery tickets? Favourites by the market's average ticket size.

I2 bets (top 300, not sports, not games, favourite 80-99c, 8-30 days), split into thirds by the market's average fill
size in dollars over the 7 days before entry (cut points from the development bets only).

Usage: python -I round41.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from round21 import con3, passes  # noqa: E402


def tickets(w: Path, b: pd.DataFrame) -> pd.Series:
    con = con3()
    con.register("bb", b[["market_id", "xday"]].drop_duplicates().assign(market_id=lambda x: x.market_id.astype(str)))
    t = con.execute(f"""SELECT bb.market_id, bb.xday, SUM(d.usd) / NULLIF(SUM(d.n), 0) AS tk
        FROM bb JOIN read_parquet('{w}/daily_market_v2.parquet') d
        ON d.market_id = bb.market_id AND d.day BETWEEN bb.xday - 7 AND bb.xday - 1
        GROUP BY 1, 2""").df()
    key = b.market_id.astype(str) + "_" + b.xday.astype(int).astype(str)
    return key.map(dict(zip(t.market_id + "_" + t.xday.astype(int).astype(str), t.tk)))


def split(h: Hunt, w: Path, b: pd.DataFrame, lab: str) -> tuple[pd.DataFrame, tuple[float, float]]:
    b = b[b.pnl.notna()].copy()
    b["tk"] = tickets(w, b)
    b = b[b.tk.notna()].copy()
    c1, c2 = np.nanpercentile(b[b.dday <= HOLD].tk, [100 / 3, 200 / 3])
    b["third"] = np.where(b.tk <= c1, "small", np.where(b.tk <= c2, "middle", "large"))
    print(f"{lab}: {len(b):,} bets with a ticket size; development cut points ${c1:,.0f} and ${c2:,.0f}")
    for k in ("small", "middle", "large"):
        print("   " + h.fmt(f"{k} tickets", h.stats(b[b.third == k]), 30))
    return b, (c1, c2)


def gap(b: pd.DataFrame, n: int = 2000, seed: int = 11) -> tuple[float, float, float]:
    s, l = b[b.third == "small"], b[b.third == "large"]
    gs = s.groupby("event_id").pnl.agg(["sum", "size"])
    gl = l.groupby("event_id").pnl.agg(["sum", "size"])
    est = s.pnl.mean() - l.pnl.mean()
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n):
        i = rng.integers(0, len(gs), len(gs))
        j = rng.integers(0, len(gl), len(gl))
        bs.append(gs["sum"].to_numpy()[i].sum() / gs["size"].to_numpy()[i].sum()
                  - gl["sum"].to_numpy()[j].sum() / gl["size"].to_numpy()[j].sum())
    return float(est), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    p = h.p
    win = (p.te >= 8) & (p.te <= 30)
    broad = p.nonsport & ~p.game
    i2 = h.bets(p[broad & (p.p_fav >= 0.80) & (p.p_fav < 0.99) & win].assign(side=lambda c: c.fav_side), label="I2")
    b, _ = split(h, w, i2, "I2 favourites 80-99c")
    res = {}
    for wn, f in (("whole", lambda x: x), ("development", lambda x: x[x.dday <= HOLD]), ("holdout", lambda x: x[x.dday > HOLD])):
        res[wn] = gap(f(b))
        e, lo, hi = res[wn]
        print(f"small minus large tickets, {wn:<12s} {100 * e:+6.2f}c per $1 [{100 * lo:+.2f}, {100 * hi:+.2f}]")
    ok = res["whole"][1] > 0 and res["development"][0] > 0 and res["holdout"][0] > 0
    print(f"theory {'SUPPORTED' if ok else 'not supported'}")
    s = h.stats(b[b.third == "small"])
    print(h.fmt("R41-b I2 in small-ticket markets", s, 34) + f"  -> {'PASS' if passes(s) else 'fail'}")
    print("\nfor the record:")
    i9 = h.bets(p[broad & (p.p_fav >= 0.97) & (p.p_fav < 0.999) & win].assign(side=lambda c: c.fav_side), label="I9")
    split(h, w, i9, "I9 favourites 97-99.9c")
    split(h, w, h.base.copy(), "crowd rule's own bets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
