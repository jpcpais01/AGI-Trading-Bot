"""E4b: where does the crypto model's edge come from? side, price, strike distance, edge vs the fill, stakes."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
h = H.Hist(max_rank=300)
c = pd.read_parquet(Path(__file__).resolve().parent / "crypto_cands.parquet")
touch = c.kind.isin(["touch_up", "touch_down"])
side = pd.Series(np.where(c.edge > 0, "YES", "NO"), index=c.index)
W = 34
for X in (0.10, 0.15):
    m = touch & (c.edge.abs() >= X)
    b = H.bets(h, c[m], side[m])
    b["edge_fill"] = np.where(b.side == "YES", b.p_model - b.fill_yes, b.fill_yes - b.p_model)
    b["p_side_model"] = np.where(b.side == "YES", b.p_model, 1 - b.p_model)
    print(f"\n|edge| >= {X}: {len(b)} bets; mean edge at the decision {100*b.edge.abs().mean():.1f}c, vs the fill {100*b.edge_fill.mean():.1f}c")
    for s in ("YES", "NO"):
        x = b[b.side == s]
        print(H.line(f"bought {s}", x, width=W))
    for lo, hi in ((0, .2), (.2, .5), (.5, .8), (.8, 1.0)):
        x = b[(b.p >= lo) & (b.p < hi)]
        print(H.line(f"side price {100*lo:.0f}-{100*hi:.0f}c", x, width=W))
    for k in ("touch_up", "touch_down"):
        print(H.line(k, b[b.kind == k], width=W))
    for a, x in b.groupby("asset"):
        print(H.line(a, x, width=W))
    b["mult"] = b.pnl + 1
    print("  biggest single wins (x stake):", b.sort_values("pnl", ascending=False).head(8)[["day", "question", "side", "p", "pnl"]].to_string(index=False)[:2000])
    print(f"  without the top 5 wins: {100*b.sort_values('pnl').iloc[:-5].pnl.mean():+.1f}c; median {100*b.pnl.median():+.1f}c; win rate {b.win.mean():.2f} vs model {b.p_side_model.mean():.2f} vs price {b.p.mean():.2f}")
    for f in (0.01, 0.02, 0.03, 0.05):
        a = H.money(H.account(h, b, f)); t = H.money(H.account(h, b[b.day >= H.SPLIT], f, d0=H.SPLIT))
        print(f"  $100 at {100*f:.0f}% a bet: ${a['end']} (worst {100*a['dd']:.0f}%); from Aug 2025: ${t['end']} (worst {100*t['dd']:.0f}%)")
