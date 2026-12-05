"""E4d: the crypto model by quarter, and selected the way a live run would (on the price we would actually pay)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
HERE = Path(__file__).resolve().parent
h = H.Hist(max_rank=300)
cr = pd.read_parquet(HERE / "crypto_cands.parquet")
t = cr[cr.kind.isin(["touch_up", "touch_down"]) & cr.fill_yes.notna()].copy()
side = pd.Series(np.where(t.edge > 0, "YES", "NO"), index=t.index)
b = H.bets(h, t[t.edge.abs() >= 0.10], side[t.edge.abs() >= 0.10])
b["q"] = pd.PeriodIndex(pd.to_datetime(b.day * 86400, unit="s"), freq="Q").astype(str)
print(b.groupby("q").agg(bets=("pnl", "size"), cents=("pnl", lambda s: round(100 * s.mean(), 1)), lost=("lost", "sum"),
                         dips=("kind", lambda s: int((s == "touch_down").sum()))).to_string())
W = 44
t["edge_fill"] = t.p_model - t.fill_yes
sf = pd.Series(np.where(t.edge_fill > 0, "YES", "NO"), index=t.index)
for X in (0.05, 0.10, 0.15):
    m = t.edge_fill.abs() >= X
    x = H.bets(h, t[m], sf[m])
    print(H.line(f"chosen on the fill price, gap >= {X:.2f}", x, width=W))
    print(H.line("   dips only", x[x.kind == "touch_down"], width=W))
