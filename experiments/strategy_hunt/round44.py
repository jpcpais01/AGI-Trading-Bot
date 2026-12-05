"""Round 44 (PREREGISTRATION.md): the answer is already in the envelope (sealed outcomes).

negRisk events whose title names an award or committee decision vs every other negRisk event (minus round 24's
exclusions); the leader the day before the scheduled end at 50-95c, Yes, filled that evening; one bet per event.

Usage: python -I round44.py W
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import HOLD  # noqa: E402
from round21 import daily, decide, markets, settle  # noqa: E402
import round37  # noqa: E402

FEE = 0.01
round37.BANDS = ((0.50, 0.70), (0.70, 0.85), (0.85, 0.95))
SEALED = re.compile(r"\b(?:oscars?|academy awards?|grammys?|emmys?|golden globes?|nobel|ballon d.or|person of the year|"
                    r"game awards|mvp|most valuable player|rookie of the year|cy young|heisman|word of the year|"
                    r"year in search|best picture|best actor|best actress|best director|album of the year|"
                    r"record of the year|song of the year|tony awards?|bafta|sag awards?|critics.? choice|pulitzer|"
                    r"booker|time 100|most streamed)\b", re.I)
WHERE = (r"neg_risk = 1 AND answer1 = 'Yes' AND answer2 = 'No' AND closed = 1 AND volume >= 1000 AND "
         r"end_date >= '2022-12-01' AND NOT regexp_matches(lower(question), '\b(say|says|mention|mentions)\b|"
         r"temperature|up or down|price|above|below|between|\$[0-9]| vs\.? | beat ')")


def main() -> int:
    w = Path(sys.argv[1])
    m = markets(w, WHERE)
    m["sealed"] = m.event_title.fillna("").str.contains(SEALED) | m.question.str.contains(SEALED)
    print(f"negRisk markets $1k+: {len(m):,} ({int(m.sealed.sum()):,} in sealed-outcome events)")
    dm = daily(w, m.market_id.tolist(), int(m.target.min()) - 5, int(m.target.max()))
    d = decide(m, dm, 1)
    d = d[(d.p_dec >= 0.005) & (d.p_dec <= 0.995)]
    lead = d.sort_values("p_dec", ascending=False).groupby("event_id").head(1)
    lead = lead[(lead.p_dec >= 0.50) & (lead.p_dec <= 0.95)]
    b = settle(lead.assign(side="YES"), FEE)
    b["band"] = round37.band_of(b.p_dec)
    b = b[b.band >= 0].copy()
    s, c = b[b.sealed], b[~b.sealed]
    print(f"leaders at 50-95c the day before, filled that evening: sealed {len(s):,}, control {len(c):,}")
    for k, (lo, hi) in enumerate(round37.BANDS):
        a, o = s[s.band == k], c[c.band == k]
        print(f"{100 * lo:.0f}-{100 * hi:.0f}c  sealed {100 * a.pnl.mean():+7.2f}c ({len(a):>4,}, won {100 * a.win.mean():.0f}% "
              f"at {100 * a.p.mean():.0f}c)  control {100 * o.pnl.mean():+7.2f}c ({len(o):>5,}, won {100 * o.win.mean():.0f}% "
              f"at {100 * o.p.mean():.0f}c)")
    res = {}
    for lab, f in (("whole", lambda x: x), ("development", lambda x: x[x.dday <= HOLD]), ("holdout", lambda x: x[x.dday > HOLD])):
        e, lo, hi, n = round37.diff(f(s), f(c))
        own = f(s)
        g = own.groupby("event_id").pnl.agg(["sum", "size"])
        rng = np.random.default_rng(4)
        bs = [g["sum"].to_numpy()[i].sum() / g["size"].to_numpy()[i].sum()
              for i in (rng.integers(0, len(g), len(g)) for _ in range(2000))] if len(g) else [np.nan]
        res[lab] = (e, lo, hi, own.pnl.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5))
        print(f"{lab:<12s} sealed minus control {100 * e:+6.2f}c per $1 [{100 * lo:+.2f}, {100 * hi:+.2f}] ({n:,} sealed); "
              f"sealed leader {100 * own.pnl.mean():+6.2f}c [{100 * res[lab][4]:+.2f}, {100 * res[lab][5]:+.2f}]")
    ok = res["whole"][1] > 0 and all(res[k][0] > 0 and res[k][3] > 0 for k in ("development", "holdout"))
    print(f"theory {'SUPPORTED' if ok else 'not supported'}")
    print("   sealed examples: " + " | ".join(s.sort_values("dday").event_title.fillna("").drop_duplicates().head(8).str.slice(0, 45)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
