"""Rebuild the official crowd rule's bets (crowd_search's best version: by-date markets, 80-99c, 8-30 days, 10% on a
Yes favourite / 5% on a No one) with the experiment's own engine, and export them for the hunt engine."""
import sys
from collections import defaultdict
from pathlib import Path
import duckdb, numpy as np, pandas as pd
REPO = Path(__file__).resolve().parents[1] / "nothing_ever_happens"
sys.path.insert(0, str(REPO))
import backtest as B, crowd_rule as R, crowd_search as S, loss_cutters as L  # noqa: E402
w = Path(sys.argv[1])
d = B.Data(w)
uni = duckdb.connect().execute(f"SELECT market_id, day, rk FROM '{w}/universe100.parquet'").df()
d.live_markets = defaultdict(set)
for r in uni.itertuples():
    d.live_markets[int(r.day) + 1].add(r.market_id)
lab = pd.read_parquet(S.LABELS, columns=["market_id", "area", "mtype"]); lab["market_id"] = lab.market_id.astype(str)
c = S.augment(R.candidates(d, "fav_sq"), d, lab, uni)
b = S.make_bets(c, d, (0.80, 0.99), (8, 30))
b["frac"] = np.where(b.side == "YES", 0.10, 0.05)
a = L.account(b, d)
print(len(b), "bets; $100 ->", round(a.equity.iloc[-1], 1), "worst", round(float((a.equity / a.equity.cummax() - 1).min()), 3))
print(b.columns.tolist())
b.to_parquet(Path(sys.argv[2]))
a.to_parquet(Path(sys.argv[2]).with_name("official_curve.parquet"))
