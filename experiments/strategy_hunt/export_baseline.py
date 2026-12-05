"""Export the baseline's bets (the crowd rule, best version) so every new idea is scored against the same list.

The baseline (experiments/nothing_ever_happens, PRs 53/55/59): by-date units in the daily top 100, the crowd's
favourite at 80-99c, bought on the first day it qualifies 8-30 days before the scheduled end, held to the end;
10% of equity on Yes favourites, 5% on No. Rebuilt with that experiment's own code, so the numbers match it.

Usage: python -I export_baseline.py WORKDIR OUT.parquet
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "nothing_ever_happens"))
import backtest as B  # noqa: E402
import crowd_rule as R  # noqa: E402
import crowd_search as S  # noqa: E402
import loss_cutters as L  # noqa: E402


def main() -> int:
    w, out = Path(sys.argv[1]), Path(sys.argv[2])
    d = B.Data(w)
    uni = duckdb.connect().execute(f"SELECT market_id, day, rk FROM '{w}/universe100.parquet'").df()
    d.live_markets = defaultdict(set)
    for r in uni.itertuples():
        d.live_markets[int(r.day) + 1].add(r.market_id)
    lab = pd.read_parquet(w / "market_labels.parquet", columns=["market_id", "area", "mtype"])
    lab["market_id"] = lab.market_id.astype(str)
    c = S.augment(R.candidates(d, "fav_sq"), d, lab, uni)
    b = S.make_bets(c, d, (0.80, 0.99), (8, 30))
    b["event"] = [str(d.meta[m].get("event_id") or m) for m in b.market_id]
    b["frac"] = np.where(b.side == "YES", 0.10, 0.05)
    acct = L.account(b, d)
    flat = L.account(b.drop(columns="frac"), d, frac=0.05)
    print(f"baseline: {len(b)} bets, {100 * b.pnl.mean():+.2f}c per $1; 10%/5%: ${acct.equity.iloc[-1]:.1f}; "
          f"5% flat: ${flat.equity.iloc[-1]:.1f}")
    keep = ["unit", "market_id", "side", "day", "p", "p_dec", "te", "end_day", "last_yes", "fee_rate", "kind",
            "question", "payout", "close_day", "half_spread", "fee", "pe", "shares", "resolved", "pnl", "win",
            "hold_days", "decide_day", "area", "mtype", "mom7", "rank", "age", "multi", "event", "frac"]
    b[keep].to_parquet(out)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
