"""Round 28 (PREREGISTRATION.md): crypto longshot levels the day before (a price rule, no model).

Usage: python -I round28.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "nothing_ever_happens"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest as B  # noqa: E402
from hunt import Hunt  # noqa: E402
from round21 import daily, decide, markets, passes, settle  # noqa: E402

FEE = 0.01
ASSETS = (r"\b(bitcoin|btc|ethereum|eth|solana|sol|xrp|dogecoin|doge|bnb|cardano|ada|litecoin|ltc|avalanche|avax|"
          r"polkadot|chainlink|link|sui|pepe|shib|hyperliquid|hype)\b")
LEVEL = r"\b(above|below|reach|hit|dip|between)\b|\$[0-9]"
WHERE = (f"answer1 = 'Yes' AND answer2 = 'No' AND regexp_matches(lower(question), '{ASSETS}') AND "
         f"regexp_matches(lower(question), '{LEVEL}') AND NOT regexp_matches(lower(question), 'up or down')")


def at_cost(b, cost: float):
    b = b.copy()
    feec = np.where(b.xday >= B.FEE_START_DAY, b.fee, 0.0) * b.p * (1 - b.p)
    b["pe"] = b.p + cost + feec
    b["pnl"] = b.payout_side / b.pe - 1
    return b


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    m = markets(w, WHERE)
    print(f"crypto level markets resolved: {len(m):,} in {m.event_id.nunique():,} events")
    dm = daily(w, m.market_id.tolist(), int(m.target.min()) - 6, int(m.target.max()))
    d = decide(m, dm, 1)
    d = d[(d.p_dec >= 0.02) & (d.p_dec <= 0.98)]
    print(f"priced and undecided the day before: {len(d):,}; with an evening fill: {int(d.fill.notna().sum()):,}")
    panel_ids = set(h.p.market_id.astype(str))
    rules = {"R28-a No when Yes is 3-30c": d[(d.p_dec >= 0.03) & (d.p_dec <= 0.30)].assign(side="NO"),
             "R28-b Yes when Yes is 70-97c": d[(d.p_dec >= 0.70) & (d.p_dec <= 0.97)].assign(side="YES")}
    for lab, x in rules.items():
        b = settle(x, FEE)
        s = h.stats(b)
        k = lab.split()[0]
        print(h.fmt(lab, s, 32) + f"  -> {'PASS' if passes(s) else 'fail'}")
        print(f"   won {100 * b.win.mean():.1f}% at {100 * b.p.mean():.1f}c paid")
        print("   " + h.fmt(f"{k} at the 1.5c cost", h.stats(at_cost(b, 0.015)), 29))
        one = b.sort_values("fill_usd", ascending=False).groupby("event_id").head(1)
        print("   " + h.fmt(f"{k} one bet per event", h.stats(one), 29))
        print("   " + h.fmt(f"{k} without the panel's", h.stats(b[~b.market_id.isin(panel_ids)]), 29))
        bands = ((0.70, 0.80), (0.80, 0.90), (0.90, 0.95), (0.95, 0.99)) if k == "R28-a" else \
            ((0.65, 0.80), (0.80, 0.90), (0.90, 0.99))
        for lo, hi in bands:
            print("   " + h.fmt(f"{k} paid {100 * lo:.0f}-{100 * hi:.0f}c", h.stats(b[(b.p >= lo) & (b.p < hi)]), 29))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
