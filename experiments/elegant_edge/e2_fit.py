"""E2: E1's slope range contains 0, so by the pre-registration T1 (long-shot bias) is the theory. Fit its one number
on dev: true log-odds = market log-odds / beta, least squares on the No bets' returns; 95% range by resampling events.
Then: predicted vs actual by band (dev and Test A), and the slope test again on Test A (T1 says it stays near 0)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "crowd_rule_plus")); sys.path.insert(0, str(HERE))
import hunt as H  # noqa: E402
import e1_map as E1  # noqa: E402

sig = lambda x: 1 / (1 + np.exp(-x))
logit = lambda p: np.log(p / (1 - p))
GRID = np.round(np.arange(0.60, 1.40001, 0.005), 3)


def pred(b, beta):
    q_no = 1 - sig(logit(b.y.clip(1e-4, 1 - 1e-4)) / beta)
    return q_no / b.pe - 1


def fit(b):
    sse = [((b.pnl - pred(b, g)) ** 2).sum() for g in GRID]
    return GRID[int(np.argmin(sse))]


def boot(b, n=300, seed=3):
    ev = b.event_id.fillna(b.market_id)
    groups = {k: g for k, g in b.groupby(ev)}
    keys = list(groups); rng = np.random.default_rng(seed)
    return np.percentile([fit(pd.concat([groups[keys[i]] for i in rng.integers(0, len(keys), len(keys))])) for _ in range(n)], [2.5, 97.5])


b = pd.read_parquet(HERE / "map_bets.parquet")
dev, ta = b[b.day < H.SPLIT], b[b.day >= H.SPLIT]
beta = fit(dev); lo, hi = boot(dev)
print(f"beta fitted on dev: {beta:.3f} (95% {lo:.3f} to {hi:.3f}); beta < 1 means the crowd squeezes the odds", flush=True)
for lab, x in (("DEV", dev), ("TEST A", ta)):
    print(f"\n{lab}: No's return per $1, actual vs predicted by T1 with beta {beta:.3f}")
    for band, g in x.groupby("band", observed=True):
        l, u = H.ci(g)
        print(f"  Yes {band:<8} {len(g):5d} bets  actual {g.pnl.mean()*100:+5.1f}c [{l*100:+5.1f},{u*100:+5.1f}]  predicted {pred(g, beta).mean()*100:+5.1f}c  (no-bias prediction {pred(g, 1.0).mean()*100:+5.1f}c)")
    l, u = H.ci(x)
    print(f"  all        {len(x):5d} bets  actual {x.pnl.mean()*100:+5.1f}c [{l*100:+5.1f},{u*100:+5.1f}]  predicted {pred(x, beta).mean()*100:+5.1f}c")
s, sl, sh = E1.slope(ta)
print(f"\nTEST A slope on log(days left): {s*100:+.2f}c (95% {sl*100:+.2f} to {sh*100:+.2f})  [T1 says: contains 0]")
print(f"TEST A beta refitted (for the record, not used): {fit(ta):.3f}")
