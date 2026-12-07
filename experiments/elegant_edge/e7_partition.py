"""E7 (addendum 2): T1 (the crowd squeezes toward 1/2) against T4 (toward the ignorance prior 1/N) on multi-outcome
events with N >= 3 markets. One look per market per days-left bucket (4-112 days), legs at 2-98c, top 300; maximum
likelihood on outcomes from the decision price; then the legs priced between 1/N and 50c, buying Yes."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
HUNT = HERE.parent / "crowd_rule_plus"
sys.path.insert(0, str(HUNT)); sys.path.insert(0, str(HERE))
import hunt as H  # noqa: E402
import e1_map as E1  # noqa: E402

sig = lambda x: 1 / (1 + np.exp(-x))
logit = lambda p: np.log(p / (1 - p))
GRID = np.round(np.arange(0.40, 1.80001, 0.005), 3)


def q_of(y, n, beta, anchor):
    a = logit(np.full_like(y, 0.5)) if anchor == "half" else logit(1.0 / n)
    return sig(a + (logit(np.clip(y, 1e-4, 1 - 1e-4)) - a) / beta)


def ll(b, beta, anchor):
    q = np.clip(q_of(b.y.to_numpy(), b.n.to_numpy(), beta, anchor), 1e-6, 1 - 1e-6)
    o = b.o_yes.to_numpy()
    return float((o * np.log(q) + (1 - o) * np.log(1 - q)).sum())


def fit(b, anchor):
    v = [ll(b, g, anchor) for g in GRID]
    k = int(np.argmax(v))
    return GRID[k], v[k]


def boot_diff(b, n=300, seed=5):
    """95% range of (T4 - T1) best log-likelihood, resampling events."""
    groups = {k: g for k, g in b.groupby(b.event_id.fillna(b.market_id))}
    keys = list(groups); rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        x = pd.concat([groups[keys[i]] for i in rng.integers(0, len(keys), len(keys))])
        out.append(fit(x, "n")[1] - fit(x, "half")[1])
    return np.percentile(out, [2.5, 97.5])


def looks(h, c):
    d = c[(c.mtype == "Multi-outcome") & (c.n_event_markets >= 3)]
    out = []
    for lo, hi in E1.BUCKETS:
        x = d[(d.te >= lo) & (d.te <= hi) & (d.p_yes >= 0.02) & (d.p_yes < 0.98)]
        b = H.bets(h, x, pd.Series("YES", index=x.index))
        b["bucket"] = f"{lo}-{hi}"
        out.append(b)
    b = pd.concat(out, ignore_index=True)
    b = b[b.resolved].copy()
    b["y"], b["n"], b["o_yes"] = b.p_yes, b.n_event_markets.astype(float), b.payout_yes.astype(float)
    return b


if __name__ == "__main__":
    h = H.Hist(max_rank=300)
    c = pd.read_parquet(HUNT / "cands300.parquet")
    b = looks(h, c)
    b.to_parquet(HERE / "partition_looks.parquet")
    print(f"looks {len(b)} (events {b.event_id.nunique()}), N median {b.n.median():.0f}, N >= 10: {(b.n >= 10).mean()*100:.0f}%")
    for lab, x in (("DEV", b[b.day < H.SPLIT]), ("TEST A", b[b.day >= H.SPLIT])):
        b1, l1 = fit(x, "half"); b4, l4 = fit(x, "n")
        lo, hi = boot_diff(x)
        print(f"\n{lab}: {len(x)} looks, {x.event_id.nunique()} events")
        print(f"  T1 (anchor 1/2): beta {b1}, log-lik {l1:.1f}    T4 (anchor 1/N): beta {b4}, log-lik {l4:.1f}    no bias: {ll(x, 1.0, 'half'):.1f}")
        print(f"  T4 - T1: {l4 - l1:+.1f} (95% by event {lo:+.1f} to {hi:+.1f})")
        x = x.assign(inv=1.0 / x.n)
        zones = (("below 1/N", x.y < x.inv), ("1/N to 50c", (x.y >= x.inv) & (x.y < 0.5)), ("50c and up", x.y >= 0.5))
        for zl, m in zones:
            g = x[m]
            if len(g) < 5:
                print(f"  {zl:<12} {len(g)} looks"); continue
            l, u = H.ci(g)
            print(f"  {zl:<12} {len(g):5d} looks  Yes price {g.y.mean()*100:5.1f}c  Yes won {g.o_yes.mean()*100:5.1f}%  "
                  f"buy Yes {g.pnl.mean()*100:+6.1f}c [{l*100:+.1f},{u*100:+.1f}]  T1 says {np.mean(q_of(g.y.to_numpy(), g.n.to_numpy(), b1, 'half'))*100:5.1f}%"
                  f"  T4 says {np.mean(q_of(g.y.to_numpy(), g.n.to_numpy(), b4, 'n'))*100:5.1f}%")
        g = x[(x.y >= x.inv) & (x.y < 0.5)]
        for nl, m in (("N 3-5", g.n <= 5), ("N 6-12", (g.n > 5) & (g.n <= 12)), ("N 13+", g.n > 12)):
            z = g[m]
            if len(z) >= 5:
                l, u = H.ci(z)
                print(f"    in-between, {nl:<7} {len(z):5d} looks  Yes {z.y.mean()*100:5.1f}c won {z.o_yes.mean()*100:5.1f}%  buy Yes {z.pnl.mean()*100:+6.1f}c [{l*100:+.1f},{u*100:+.1f}]")
