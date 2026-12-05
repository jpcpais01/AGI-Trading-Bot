"""E1 (dev only, as pre-registered): No's return per $1 on Deadline markets where Yes is the long shot (2-50c), by
Yes-price band and days-left bucket; the slope of the return on log(days left) with band fixed effects, 95% range by
resampling events. Event markets and price-level markets side by side."""
import re, sys
from pathlib import Path
import numpy as np, pandas as pd
HUNT = Path(__file__).resolve().parent.parent / "crowd_rule_plus"
sys.path.insert(0, str(HUNT))
import hunt as H  # noqa: E402

BUCKETS = [(4, 7), (8, 14), (15, 28), (29, 56), (57, 112)]
BANDS = [(0.02, 0.10), (0.10, 0.25), (0.25, 0.50)]
PRICE = re.compile(r"\b(reach|dip|hit|above|below|close)\b", re.I)
DOLLAR = re.compile(r"\$\s?[\d,.]+[kmb]?\b", re.I)


def build(h, c):
    d = c[c.mtype == "Deadline"].copy()
    d["is_price"] = d.question.fillna("").map(lambda q: bool(PRICE.search(q) and DOLLAR.search(q)))
    out = []
    for lo, hi in BUCKETS:
        m = (d.te >= lo) & (d.te <= hi) & (d.p_yes >= 0.02) & (d.p_yes < 0.50)
        b = H.bets(h, d[m], pd.Series("NO", index=d[m].index))
        b["bucket"] = f"{lo}-{hi}"
        out.append(b)
    b = pd.concat(out, ignore_index=True)
    b["y"] = 1 - b.p_dec            # Yes price at the decision
    b["tau"] = b.te.astype(float)
    b["lam"] = -np.log(1 - b.y) / b.tau
    b["band"] = pd.cut(b.y, [x[0] for x in BANDS] + [BANDS[-1][1]], right=False, labels=[f"{int(a*100)}-{int(z*100)}c" for a, z in BANDS])
    return b


def slope(b, n=500, seed=7):
    """pnl ~ band FE + s * log(tau); 95% range by resampling events."""
    def fit(x):
        X = pd.get_dummies(x.band, drop_first=False).astype(float)
        X["lt"] = np.log(x.tau)
        beta, *_ = np.linalg.lstsq(X.to_numpy(), x.pnl.to_numpy(), rcond=None)
        return beta[-1]
    s0 = fit(b)
    ev = b.event_id.fillna(b.market_id)
    groups = {k: g for k, g in b.groupby(ev)}
    keys = list(groups)
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n):
        pick = rng.integers(0, len(keys), len(keys))
        x = pd.concat([groups[keys[i]] for i in pick], ignore_index=True)
        bs.append(fit(x))
    return s0, np.percentile(bs, 2.5), np.percentile(bs, 97.5)


def table(b, label):
    print(f"\n== {label}: {len(b)} bets, {b.event_id.fillna(b.market_id).nunique()} events, No return per $1 (95% by event)")
    print(f"  {'Yes band':<10}" + "".join(f"{bk[0]}-{bk[1]}d".rjust(24) for bk in BUCKETS))
    for band, g in b.groupby("band", observed=True):
        cells = []
        for lo, hi in BUCKETS:
            x = g[g.bucket == f"{lo}-{hi}"]
            if len(x) < 5:
                cells.append("—".rjust(24)); continue
            l, u = H.ci(x)
            cells.append(f"{x.pnl.mean()*100:+5.1f}c [{l*100:+5.1f},{u*100:+5.1f}] {len(x):4d}".rjust(24))
        print(f"  {band:<10}" + "".join(cells))
    s, lo, hi = slope(b)
    print(f"  slope of the return on log(days left), band fixed effects: {s*100:+.2f}c per log-unit (95% {lo*100:+.2f} to {hi*100:+.2f})")


if __name__ == "__main__":
    h = H.Hist(max_rank=300)
    c = pd.read_parquet(HUNT / "cands300.parquet")
    b = build(h, c)
    b.to_parquet(Path(__file__).resolve().parent / "map_bets.parquet")
    dev = b[b.day < H.SPLIT]
    table(dev, "DEV (before Aug 2025), all Deadline markets")
    table(dev[~dev.is_price], "DEV, event markets")
    table(dev[dev.is_price], "DEV, price-level markets")
