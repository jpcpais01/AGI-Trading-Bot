"""T1's bets (the crowd rule) on the crowd rule's own engine, in both windows: 8-30 days before the end (B, as the
official rule) and 1-30 days (H); and "tails only" (90-99c instead of 80-99c), both windows. The 80-99c, 8-30 set must
equal crowd_rule_plus/official_bets.py's 567 bets.
Usage: python -I t1_bets.py WORKDIR OUTDIR   (WORKDIR as for official_bets.py)"""
import sys
from collections import defaultdict
from pathlib import Path
import duckdb, numpy as np, pandas as pd
REPO = Path(__file__).resolve().parents[1] / "nothing_ever_happens"
sys.path.insert(0, str(REPO))
import backtest as B, crowd_rule as R, crowd_search as S  # noqa: E402
w, out = Path(sys.argv[1]), Path(sys.argv[2])
d = B.Data(w)
uni = duckdb.connect().execute(f"SELECT market_id, day, rk FROM '{w}/universe100.parquet'").df()
d.live_markets = defaultdict(set)
for r in uni.itertuples():
    d.live_markets[int(r.day) + 1].add(r.market_id)
lab = pd.read_parquet(S.LABELS, columns=["market_id", "area", "mtype"]); lab["market_id"] = lab.market_id.astype(str)
c = S.augment(R.candidates(d, "fav_sq"), d, lab, uni)
for name, band, win in (("t1_8_30", (0.80, 0.99), (8, 30)), ("t1_1_30", (0.80, 0.99), (1, 30)),
                        ("t1_tails_8_30", (0.90, 0.99), (8, 30)), ("t1_tails_1_30", (0.90, 0.99), (1, 30))):
    b = S.make_bets(c, d, band, win)
    b["frac"] = np.where(b.side == "YES", 0.10, 0.05)
    b.to_parquet(out / f"{name}.parquet")
    print(name, len(b), "bets", flush=True)
