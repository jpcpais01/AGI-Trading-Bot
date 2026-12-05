"""Round 20 (PREREGISTRATION.md): front-loaded deadline ladders. Near "by <date>" markets (top 300, 8-30 days) whose
Yes is priced at 2x+ the constant-hazard share of the same event's latest-dated sibling: buy No (R20-a); the mirror,
priced at half or less: buy Yes (R20-b).

Usage: python -I round20.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt  # noqa: E402
from wallets import daily_for  # noqa: E402


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    p = h.p
    wo = h.bets(p[(p.mtype == "Multi-outcome") & (p.rk <= 100) & (p.vol7 >= 10_000) & (p.p_fav >= 0.90)
                  & (p.p_fav < 0.97) & (p.te >= 8) & (p.te <= 30)].assign(side=lambda c: c.fav_side), label="which")
    skip = set(h.base.market_id) | set(wo.market_id)
    near = p[(p.mtype == "Deadline") & (p.te >= 8) & (p.te <= 30) & ~p.market_id.isin(skip) & p.p_dec.notna()].copy()
    m = pd.read_parquet(w / "wallets/hf_markets.parquet", columns=["market_id", "event_id", "end_date"])
    m["market_id"], m["event_id"] = m.market_id.astype(str), m.event_id.astype(str)
    e = pd.to_datetime(m.end_date, utc=True)
    m["end_day_f"] = np.floor((e - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds() / 86400)
    near["event_id"] = near.event_id.astype(str)
    sib = near[["market_id", "event_id", "end_day"]].drop_duplicates("market_id").merge(
        m.rename(columns={"market_id": "far_id"})[["far_id", "event_id", "end_day_f"]], on="event_id")
    sib = sib[(sib.far_id != sib.market_id) & (sib.end_day_f >= sib.end_day + 30)]
    far = sib.sort_values("end_day_f").groupby("market_id").tail(1)[["market_id", "far_id", "end_day_f"]]
    near = near.merge(far, on="market_id")
    print(f"near deadline markets with a later sibling 30+ days out: {near.market_id.nunique()}")
    dm = daily_for(far.far_id.unique().tolist())
    dm["usd_late"] = dm.usd_late.fillna(0.0)
    dm["usd_e"] = dm.usd - dm.usd_late
    dm["vwap_e"] = (dm.vwap * dm.usd - dm.vwap_late.fillna(0) * dm.usd_late) / dm.usd_e.where(dm.usd_e > 0)
    x = near[["market_id", "far_id", "day"]].merge(dm.rename(columns={"market_id": "far_id", "day": "fday"}), on="far_id")
    same = x[(x.fday == x.day) & (x.usd_e >= 100)].groupby(["market_id", "day"]).vwap_e.first()
    prev = (x[(x.fday < x.day) & (x.fday >= x.day - 3) & (x.usd >= 100)].sort_values("fday")
            .groupby(["market_id", "day"]).vwap.last())
    pf = same.combine_first(prev).rename("p_far").reset_index()
    near = near.merge(pf, on=["market_id", "day"])
    near["tr"] = near.te / (near.end_day_f - near.day)
    near["ratio"] = near.p_dec / near.p_far.where(near.p_far > 0)
    print(f"near market-days with a far price: {len(near):,} ({near.market_id.nunique()} markets)")
    a = near[(near.p_dec >= 0.05) & (near.ratio >= np.maximum(0.6, 2 * near.tr))]
    b = near[near.ratio <= near.tr / 2]
    ra = h.bets(a.assign(side="NO"), label="R20-a")
    rb = h.bets(b.assign(side="YES"), label="R20-b")
    print(h.fmt("R20-a front-loaded: No on near", h.stats(ra), 34))
    for lo, hi in ((0.0, 0.5), (0.5, 0.8), (0.8, 1.0)):
        g = ra[(ra.p >= lo) & (ra.p < hi)]
        print("   " + h.fmt(f"No paid {100 * lo:.0f}-{100 * hi:.0f}c", h.stats(g), 31))
    print(h.fmt("R20-b back-loaded: Yes on near", h.stats(rb), 34))
    print(h.fmt("(all near: No on near, for scale)", h.stats(h.bets(near.assign(side="NO"), label="all")), 34))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
