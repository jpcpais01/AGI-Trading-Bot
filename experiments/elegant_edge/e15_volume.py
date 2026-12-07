"""E15 (addendum 6): where the squeeze lives. M1 (limits to arbitrage) says beta is closest to 1 in the busiest
markets; M2 (recreational demand) says beta is lowest there. E5's looks (non-sports, favourite, one look per market
per days-left bucket 4-112, Yes 2-98c), three equal-count groups by volume rank at the decision (primary) and by
7-day dollar volume (secondary). Beta by maximum likelihood; busiest minus quietest, 95% by resampling events."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
HUNT = HERE.parent / "crowd_rule_plus"
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HUNT))
import hunt as H  # noqa: E402
import e3_mle as E3  # noqa: E402

N_BOOT = 400


def groups(b, col):
    """Three equal-count groups; for rank, group 0 is the busiest (rank 1 = most traded)."""
    r = b[col].rank(method="first", ascending=(col == "rk"))
    return pd.cut(r, 3, labels=["busiest", "middle", "quietest"]).astype(str)


def diff_ci(b, g, seed=7):
    ev = b.event_id.fillna(b.market_id).astype(str).to_numpy()
    keys, inv = np.unique(ev, return_inverse=True)
    idx = [np.flatnonzero(inv == k) for k in range(len(keys))]
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(N_BOOT):
        take = np.concatenate([idx[i] for i in rng.integers(0, len(keys), len(keys))])
        x, gx = b.iloc[take], g.iloc[take]
        out.append(E3.fit_beta(x[(gx == "busiest").to_numpy()]) - E3.fit_beta(x[(gx == "quietest").to_numpy()]))
    return np.percentile(out, [2.5, 97.5])


def show(lab, b, col):
    g = groups(b, col)
    cells = []
    for k in ("busiest", "middle", "quietest"):
        x = b[g == k]
        be = E3.fit_beta(x); lo, hi = E3.boot(x, E3.fit_beta, n=200)
        rng_txt = f"rank {int(x.rk.min())}-{int(x.rk.max())}" if col == "rk" else f"${x.vol7.min()/1e3:,.0f}k-${x.vol7.max()/1e3:,.0f}k"
        cells.append(f"{k} ({rng_txt}, {len(x)} looks) beta {be:.3f} [{lo:.3f},{hi:.3f}] favourite {x.pnl.mean()*100:+.2f}c")
    d0 = E3.fit_beta(b[g == "busiest"]) - E3.fit_beta(b[g == "quietest"])
    l, u = diff_ci(b, g)
    verdict = "M1 (limits to arbitrage)" if l > 0 else ("M2 (recreational demand)" if u < 0 else "neither (contains 0)")
    print(f"  {lab}")
    for c in cells:
        print(f"      {c}")
    print(f"      busiest minus quietest: beta {d0:+.3f} [{l:+.3f},{u:+.3f}]  -> {verdict}")


if __name__ == "__main__":
    a = pd.read_parquet(HERE / "types_bets.parquet")
    a = a[a.mtype != "Match winner"].copy()
    print(f"{len(a)} looks, {a.event_id.fillna(a.market_id).nunique()} events (non-sports, E5)")
    print("\nPRIMARY: three equal-count groups by volume rank at the decision")
    show("pooled, dev and Test A (the verdict)", a, "rk")
    show("dev", a[a.day < H.SPLIT], "rk")
    show("Test A", a[a.day >= H.SPLIT], "rk")
    show("Deadline only, pooled", a[a.mtype == "Deadline"], "rk")
    show("Multi-outcome only, pooled", a[a.mtype == "Multi-outcome"], "rk")
    print("\nSECONDARY: three equal-count groups by 7-day dollar volume")
    show("pooled", a, "vol7")
