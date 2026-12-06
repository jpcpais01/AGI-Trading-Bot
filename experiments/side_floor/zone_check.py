"""Is "buy only a side priced 75%+" a good place to bet? The history check behind João's floor (2026-12-06).

João (01:26-01:36 UTC): only bet "on ones where have big probabilities like 60% and up but we think its even more ...
maybe even 75% and up", so the council never buys a side that is a long shot "even for our thinking". Then (01:42 UTC):
only markets ending within 1.5 months, the soonest first.

What this can and cannot test. The council's own numbers cannot be backtested honestly: the models already know how
past markets ended, so a council "forecast" of a 2025 market is hindsight. And our live forecasts are too young to
score. So the crowd's price stands in for our number, and the question is narrower: on past markets like the
council's, what did $1 on a side at each price earn after costs, and how fast? That is the ground a forecaster with
no skill stands on in each zone; any skill the council has comes on top of (or has to overcome) it.

Universe and timing: the hunt engine (experiments/crowd_rule_plus/hunt.py), unchanged. The daily top 300 markets by
7-day volume, ranked on volume through the day BEFORE the decision (never lifetime volume: upsets draw volume, so
lifetime volume over-holds them), decide at 21:00 UTC on that day's earlier fills, fill on the evening's late VWAP
(else the next day with fills), half the spread plus the taker fee, held to resolution; a bet still open when the
fills end (2026-10-04) is valued at its last mark. Council-like markets: no sports, no weather, no market that follows
a price (config.FINANCE_SKIP on finance and crypto questions), 1-60 days to the scheduled end, Yes 5-95c at the
decision. One decision day per market, drawn at random (seeded), and BOTH sides of it, so every price zone is seen
from both ends of the same markets.

Run: python experiments/side_floor/zone_check.py   (~3 minutes; writes experiments/side_floor/results.json)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent / "crowd_rule_plus"))
sys.path.insert(0, str(ROOT))
import hunt as H  # noqa: E402
from poly import config as C  # noqa: E402

ZONES = [(0.05, 0.25), (0.25, 0.50), (0.50, 0.60), (0.60, 0.75), (0.75, 0.85), (0.85, 0.90), (0.90, 0.951)]
DAYS = [(1, 7), (8, 21), (22, 45), (46, 60)]
SEEDS = (7, 11, 23)


def council_like(c: pd.DataFrame) -> pd.DataFrame:
    """The rows the council could have looked at: its lanes, its days band, its price band."""
    skip = re.compile(C.FINANCE_SKIP, re.I)
    follows = c.area.isin(["Crypto", "Economy"]) & c.question.fillna("").map(lambda q: bool(skip.search(q)))
    keep = (~c.area.isin(["Sports", "Weather"]) & ~follows & c.te.between(1, 60) & c.p_yes.between(0.05, 0.95))
    return c[keep]


def both_sides(h: H.Hist, c: pd.DataFrame, seed: int) -> pd.DataFrame:
    """One random decision day per market, then a bet on each side of it."""
    rng = np.random.default_rng(seed)
    pick = c.assign(_r=rng.random(len(c))).sort_values("_r").groupby("market_id", sort=False).head(1)
    yes = H.bets(h, pick, pd.Series("YES", index=pick.index))
    no = H.bets(h, pick, pd.Series("NO", index=pick.index))
    b = pd.concat([yes, no], ignore_index=True)
    b["zone"] = pd.cut(b.p_dec, [z[0] for z in ZONES] + [ZONES[-1][1]], right=False,
                       labels=[f"{round(a * 100)}-{min(round(z * 100), 95)}c" for a, z in ZONES])
    return b[b.zone.notna()]


def stats(b: pd.DataFrame) -> dict:
    if len(b) < 5:
        return {"n": int(len(b))}
    lo, hi = H.ci(b)
    res = b[b.resolved]
    return {"n": int(len(b)), "events": int(b.event_id.fillna(b.market_id).nunique()),
            "cents_per_dollar": round(100 * b.pnl.mean(), 2), "ci95": [round(100 * lo, 2), round(100 * hi, 2)],
            "won_minus_price_pts": round(100 * (res.win.mean() - res.p_dec.mean()), 2) if len(res) else None,
            "price": round(float(b.p_dec.mean()), 3), "held_days": round(float(b.hold.mean()), 1),
            "cents_per_dollar_per_30_days": round(100 * b.pnl.mean() / b.hold.mean() * 30, 2),
            "lost_share": round(float(b.lost.mean()), 3)}


def fmt(label: str, s: dict) -> str:
    if "cents_per_dollar" not in s:
        return f"  {label:<26s} {s['n']:5d} bets: too few"
    return (f"  {label:<26s} {s['n']:5d} bets {s['events']:5d} events  {s['cents_per_dollar']:+6.2f}c per $1 "
            f"[{s['ci95'][0]:+6.2f},{s['ci95'][1]:+6.2f}]  won-price {s['won_minus_price_pts'] or 0:+5.2f} pts  "
            f"held {s['held_days']:4.1f}d  {s['cents_per_dollar_per_30_days']:+6.2f}c per $1 per 30 days")


def report(b: pd.DataFrame, label: str) -> dict:
    out = {"zones": {}, "groups": {}, "days": {}, "periods": {}}
    print(f"\n== {label}: {len(b)} bets on {b.market_id.nunique()} markets (both sides of each)")
    for z, g in b.groupby("zone", observed=True):
        out["zones"][str(z)] = stats(g)
        print(fmt(f"side at {z}", out["zones"][str(z)]))
    groups = {"every side (5-95c)": b, "sides under 75c": b[b.p_dec < 0.75], "sides 60-75c": b[b.p_dec.between(0.60, 0.75, inclusive="left")],
              "sides 75c+ (the floor)": b[b.p_dec >= 0.75], "sides 75c+, 45 days or less": b[(b.p_dec >= 0.75) & (b.te <= 45)]}
    print("  --")
    for k, g in groups.items():
        out["groups"][k] = stats(g)
        print(fmt(k, out["groups"][k]))
    print("  -- by days to the scheduled end")
    for lo, hi in DAYS:
        for k, g in (("75c+", b[b.p_dec >= 0.75]), ("under 75c", b[b.p_dec < 0.75])):
            s = stats(g[g.te.between(lo, hi)])
            out["days"][f"{k} {lo}-{hi}d"] = s
            print(fmt(f"{k}, {lo}-{hi} days", s))
    print("  -- by period (decision before / from 2025-08-01)")
    for k, g in (("75c+", b[b.p_dec >= 0.75]), ("under 75c", b[b.p_dec < 0.75])):
        for per, x in (("before Aug 2025", g[g.day < H.SPLIT]), ("from Aug 2025", g[g.day >= H.SPLIT])):
            s = stats(x)
            out["periods"][f"{k} {per}"] = s
            print(fmt(f"{k}, {per}", s))
    return out


def main() -> None:
    h = H.Hist(max_rank=300)
    c = council_like(h.candidates())
    print(f"council-like candidate rows: {len(c):,} on {c.market_id.nunique():,} markets")
    results = {"note": __doc__.split("\n\n")[1], "seeds": {}}
    for seed in SEEDS:
        b = both_sides(h, c, seed)
        results["seeds"][str(seed)] = report(b, f"seed {seed}")
    (HERE / "results.json").write_text(json.dumps(results, indent=1) + "\n")
    print(f"\nwrote {HERE / 'results.json'}")


if __name__ == "__main__":
    main()
