"""Round 6 (PREREGISTRATION.md): soccer draws (S-a) and unders (S-b), bought the evening before the kickoff's day.

Usage: python -I soccer.py WORKDIR
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "nothing_ever_happens"))
import backtest as B  # noqa: E402


def main() -> int:
    w = Path(sys.argv[1])
    lab = pd.read_parquet(w / "market_labels.parquet")
    lab["market_id"] = lab.market_id.astype(str)
    s = lab[lab.area == "Sports"].copy()
    q = s.question.str.lower()
    s["kind"] = np.where(q.str.contains(r"end in a draw"), "draw",
                         np.where(q.str.contains(r"o/u 2\.5") & s.tags.str.contains("soccer"), "ou25", None))
    s = s[s.kind.notna()].copy()
    s["kick_ts"] = (s.end_date - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()
    s["kick_day"] = (s.kick_ts // 86400).astype(int)
    s["gap_h"] = (s.closed_time - s.end_date).dt.total_seconds() / 3600
    s = s[(s.gap_h > 0) & (s.gap_h < 12)]          # the end date is the kickoff: closed a few hours after it
    con = duckdb.connect()
    dm = con.execute(f"""SELECT market_id, day, usd, vwap, vwap_late, usd_late FROM '{w}/daily_market_v2.parquet'
                         WHERE market_id IN (SELECT unnest(?))""", [s.market_id.tolist()]).df()
    dm["market_id"] = dm.market_id.astype(str)
    s["dday"] = s.kick_day - 1
    x = s.merge(dm, left_on=["market_id", "dday"], right_on=["market_id", "day"], how="inner")
    x = x[(x.usd_late >= 100) & x.vwap_late.notna() & (x.kick_ts >= (x.dday + 1) * 86400)]
    print(f"draw markets {int((s.kind == 'draw').sum())}, O/U 2.5 {int((s.kind == 'ou25').sum())}; "
          f"with an evening fill the day before: {x.kind.value_counts().to_dict()}")
    h = Hunt(w)
    rows = []
    for r in x.itertuples():
        for side in ("YES", "NO"):
            p = r.vwap_late if side == "YES" else 1 - r.vwap_late
            rows.append({"market_id": r.market_id, "event_id": r.event_id, "kind": r.kind, "side": side,
                         "p": p, "dday": r.dday, "xday": r.dday, "fee": r.fee_rate if r.fee_rate == r.fee_rate else 0.05,
                         "payout_yes": r.payout_yes, "close_day": r.kick_day, "last_yes": r.payout_yes,
                         "question": r.question})
    b = h.settle(pd.DataFrame(rows))
    for label, m in (("S-a draws: Yes", (b.kind == "draw") & (b.side == "YES") & (b.p >= 0.05) & (b.p <= 0.60)),
                     ("   draws: No (the other side)", (b.kind == "draw") & (b.side == "NO")),
                     ("S-b O/U 2.5: Under", (b.kind == "ou25") & (b.side == "NO") & (b.p >= 0.05) & (b.p <= 0.95)),
                     ("   O/U 2.5: Over (the other side)", (b.kind == "ou25") & (b.side == "YES"))):
        v = b[m]
        print(h.fmt(label, h.stats(v)))
        if len(v):
            r = v[v.resolved]
            print(f"      won {r.win.mean():.1%} of {len(r)} at an average {r.p.mean():.1%} paid")
    # calibration of draw prices by band
    d = b[(b.kind == "draw") & (b.side == "YES") & b.resolved]
    d["band"] = pd.cut(d.p, [0, 0.2, 0.25, 0.3, 0.35, 1.0])
    print(d.groupby("band", observed=True).agg(n=("win", "size"), won=("win", "mean"), paid=("p", "mean")).round(3))
    return 0


if __name__ == "__main__":
    sys.exit(main())
