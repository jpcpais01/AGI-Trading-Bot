"""E8 (addendum 3): is the 97-99.9c favourite's return a rent for locked cash (rising with days left) or a squeeze that
ignores the clock? Non-sports, non-game, top 300, one look per market per days-left bucket."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
HUNT = HERE.parent / "crowd_rule_plus"
sys.path.insert(0, str(HUNT))
import hunt as H  # noqa: E402

NONSPORT = ["Deadline", "Other yes/no", "Multi-outcome"]
BK = [(1, 3), (4, 7), (8, 14), (15, 28), (29, 56), (57, 112)]


def looks(h, c):
    d = c[c.mtype.isin(NONSPORT)]
    pf = np.maximum(d.p_yes, 1 - d.p_yes)
    d = d[(pf >= 0.97) & (pf < 0.999)]
    out = []
    for lo, hi in BK:
        x = d[(d.te >= lo) & (d.te <= hi)]
        b = H.bets(h, x, pd.Series(np.where(x.p_yes >= 0.5, "YES", "NO"), index=x.index))
        b["bucket"] = f"{lo}-{hi}"
        out.append(b)
    return pd.concat(out, ignore_index=True)


def slopes(b, n=400, seed=9):
    def f(x):
        t, y = x.te.to_numpy(float), x.pnl.to_numpy()
        r = float((t * y).sum() / (t * t).sum())                     # no intercept: y = r t
        A = np.c_[np.ones_like(t), t]
        a, s = np.linalg.lstsq(A, y, rcond=None)[0]                  # with intercept: y = a + s t
        return r, s, a
    base = f(b)
    groups = {k: g for k, g in b.groupby(b.event_id.fillna(b.market_id))}
    keys = list(groups); rng = np.random.default_rng(seed)
    bs = np.array([f(pd.concat([groups[keys[i]] for i in rng.integers(0, len(keys), len(keys))])) for _ in range(n)])
    return base, np.percentile(bs, 2.5, axis=0), np.percentile(bs, 97.5, axis=0)


if __name__ == "__main__":
    h = H.Hist(max_rank=300)
    c = pd.read_parquet(HUNT / "cands300.parquet")
    b = looks(h, c)
    b.to_parquet(HERE / "rent_looks.parquet")
    for lab, x in (("DEV", b[b.day < H.SPLIT]), ("TEST A", b[b.day >= H.SPLIT])):
        print(f"\n{lab}: {len(x)} looks, {x.event_id.fillna(x.market_id).nunique()} events, lost {int(x.lost.sum())}")
        print(f"  {'days left':<10}{'looks':>6} {'price':>7} {'discount':>9} {'return per $1':>24} {'per day':>9} {'lost':>5}")
        for lo, hi in BK:
            g = x[x.bucket == f"{lo}-{hi}"]
            if len(g) < 5:
                continue
            l, u = H.ci(g)
            print(f"  {lo:>3}-{hi:<6}{len(g):6d} {g.p_dec.mean()*100:6.2f}c {(1-g.p_dec).mean()*100:8.2f}c"
                  f" {g.pnl.mean()*100:+7.2f}c [{l*100:+6.2f},{u*100:+6.2f}] {g.pnl.mean()/g.te.mean()*100:+8.3f}c {int(g.lost.sum()):5d}")
        (r, s, a), lo, hi = slopes(x)
        print(f"  T2's r (no intercept): {r*100:+.4f}c per day (95% {lo[0]*100:+.4f} to {hi[0]*100:+.4f})")
        print(f"  with an intercept: {a*100:+.3f}c + {s*100:+.4f}c per day (slope 95% {lo[1]*100:+.4f} to {hi[1]*100:+.4f})")
