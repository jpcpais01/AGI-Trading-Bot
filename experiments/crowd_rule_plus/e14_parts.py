"""E14: which parts of the 'more favourites' layer earn their cash on top of the official rule + the crypto model; and
whether letting the engines share a market (each keeps its own first bet) beats one bet per market."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
import layers as Ly
h = H.Hist(max_rank=300)
R = Ly.official(h); c = Ly.candidates(); Bb, touch = Ly.crypto(h); X = Ly.favourites(h, c, touch)
Ly.report(h, "rule", R)
Ly.report(h, "rule + crypto (one bet per market)", Ly.union(R, Bb))
Ly.report(h, "rule + crypto (each engine its own bet)", Ly.union(R, Bb, shared=True))
for p in ["Other yes/no 80-97c", "Multi-outcome 90-97c", "Deadline 80-97c", "97-99.9c top 100", "97-99.9c rank 101-300"]:
    x = X[X.part == p]
    print(f"   {p}: {len(x)} bets, {100*x.pnl.mean():+.1f}c, lost {int(x.lost.sum())}, dev {100*x[x.day < H.SPLIT].pnl.mean():+.1f}c, test {100*x[x.day >= H.SPLIT].pnl.mean():+.1f}c, held {x.hold.mean():.0f}d")
    Ly.report(h, f"   rule + crypto + {p}", Ly.union(R, Bb, x))
Ly.report(h, "rule + crypto + all extras", Ly.union(R, Bb, X))
Ly.report(h, "rule + crypto + all extras (engines share markets)", Ly.union(R, Bb, X, shared=True))
