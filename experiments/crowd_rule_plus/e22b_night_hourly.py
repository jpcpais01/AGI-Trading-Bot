"""E22b: the overnight favourites on hourly prices (E20's intraday_21.parquet), month by month, including the five
weeks after the daily price data ends (5 Oct - 8 Nov 2026)."""
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
c = pd.read_parquet(HERE / "intraday_21.parquet")
pf = np.maximum(c.p_yes, 1 - c.p_yes)
q = c[(c.kind == "daily") & (pf >= 0.97) & (pf < 0.999)].sort_values("t").groupby("market_id").head(1).copy()
q = q[q.payout_yes.isin([0.0, 1.0])]
q["side"] = np.where(q.p_yes >= 0.5, "YES", "NO")
q["p"] = np.where(q.side == "YES", q.p_yes, 1 - q.p_yes)
q["hs"] = np.where((q.p >= .04) & (q.p <= .96), .005, .0005)
q["pe"] = q.p + q.hs + q.fee_rate * q.p * (1 - q.p)
q["pnl"] = np.where(q.side == "YES", q.payout_yes, 1 - q.payout_yes) / q.pe - 1
q["m"] = pd.to_datetime(q.t, unit="s").dt.strftime("%Y-%m")
print("HOURLY PRICES, daily markets, the 97-99.9c favourite at 21:00 UTC, by month (per $1, bets, lost)")
for m_, g in q.groupby("m"):
    print(f"  {m_}: {100 * g.pnl.mean():+.2f}c  {len(g)} bets  lost {int((g.pnl < -0.5).sum())}")
oos = q[q.t >= 1791158400]                                   # 2026-10-05
print(f"after the daily price data ends (5 Oct - 8 Nov 2026): {len(oos)} bets {100 * oos.pnl.mean():+.2f}c lost {int((oos.pnl < -0.5).sum())}")
