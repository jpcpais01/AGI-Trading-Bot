"""E4f: the strategy lab's pre-registered N10, run as written (BTC and ETH; 'above $X on date' and 'reach $X by date';
fair value from realized volatility; buy the side cheaper than fair by m, m in {0.05, 0.10}), on this engine."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
h = H.Hist(max_rank=300)
cr = pd.read_parquet(Path(__file__).resolve().parent / "crypto_cands.parquet")
t = cr[cr.asset.isin(["BTCUSDT", "ETHUSDT"]) & cr.kind.isin(["above", "below", "touch_up", "touch_down"])]
side = pd.Series(np.where(t.edge > 0, "YES", "NO"), index=t.index)
for m_ in (0.05, 0.10):
    m = t.edge.abs() >= m_
    b = H.bets(h, t[m], side[m])
    print(H.line(f"N10 as registered, m = {m_:.2f}", b, h, frac=0.02, width=36))
    for k, g in b.groupby(np.where(b.kind.str.startswith("touch"), "reach/dip by date", "above/below on date")):
        print(H.line(f"   {k}", g, width=36))
