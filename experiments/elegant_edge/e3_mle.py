"""E3: T1's one number, fitted by maximum likelihood on the outcomes (deviation from the pre-registered least squares on
returns, which a few bets filled far from their decision price dominate: E2 found the squared error falling all the
way to the edge of the grid). The likelihood uses only the decision price and the outcome, so fills cannot steer it.

Part 1 (the pre-registered sample: No bets, Yes at 2-50c, one per market per days-left bucket):
  beta by maximum likelihood on dev, 95% range by resampling events; predicted vs actual return by band, dev and Test A.
Part 2 (exploratory, both sides): every Deadline market-bucket with Yes at 2-98c, betting the favourite. T1 is
  symmetric (the favourite is cheap whichever side it is); time-decay neglect (T3) says a Yes favourite is dear.
  Calibration by band, beta refitted on both sides, and a two-number version (log-odds squeezed by beta and shifted
  toward Yes by delta) for the record."""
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
GRID = np.round(np.arange(0.40, 1.60001, 0.005), 3)


def q_yes(y, beta, delta=0.0):
    """True chance of Yes when the crowd prices it at y: logit(y) = beta * logit(q) + delta."""
    return sig((logit(np.clip(y, 1e-4, 1 - 1e-4)) - delta) / beta)


def ll(o_yes, y, beta, delta=0.0):
    q = np.clip(q_yes(y, beta, delta), 1e-6, 1 - 1e-6)
    return float((o_yes * np.log(q) + (1 - o_yes) * np.log(1 - q)).sum())


def fit_beta(b):
    o, y = b.o_yes.to_numpy(), b.y.to_numpy()
    return GRID[int(np.argmax([ll(o, y, g) for g in GRID]))]


def fit_two(b):
    o, y = b.o_yes.to_numpy(), b.y.to_numpy()
    best = (-np.inf, None, None)
    for g in np.arange(0.5, 1.5001, 0.01):
        for dl in np.arange(-0.8, 0.8001, 0.02):
            v = ll(o, y, g, dl)
            if v > best[0]:
                best = (v, round(g, 3), round(dl, 3))
    return best


def boot(b, f, n=300, seed=3):
    ev = b.event_id.fillna(b.market_id)
    groups = {k: g for k, g in b.groupby(ev)}
    keys = list(groups); rng = np.random.default_rng(seed)
    return np.percentile([f(pd.concat([groups[keys[i]] for i in rng.integers(0, len(keys), len(keys))])) for _ in range(n)], [2.5, 97.5])


def side_ret(b, beta, delta=0.0):
    """Expected return per $1 at the bet's own entry price (with costs) if the crowd's prices are squeezed this way."""
    q = q_yes(b.y, beta, delta)
    return np.where(b.side == "YES", q, 1 - q) / b.pe - 1


def report(x, beta, lab, delta=0.0):
    print(f"\n{lab}: {len(x)} bets; actual vs predicted (beta {beta}{', delta %s' % delta if delta else ''}) vs no bias (beta 1)")
    print(f"  {'Yes band':<10}{'bets':>6}  {'Yes price':>9} {'Yes won':>8}   {'actual':>22}  {'predicted':>9}  {'no bias':>8}")
    for band, g in x.groupby("band", observed=True):
        if len(g) < 5:
            continue
        l, u = H.ci(g)
        print(f"  {band:<10}{len(g):6d}  {g.y.mean()*100:8.1f}c {g.o_yes.mean()*100:7.1f}%   {g.pnl.mean()*100:+6.1f}c [{l*100:+5.1f},{u*100:+5.1f}]"
              f"  {side_ret(g, beta, delta).mean()*100:+8.1f}c  {side_ret(g, 1.0).mean()*100:+7.1f}c")
    l, u = H.ci(x)
    print(f"  {'all':<10}{len(x):6d}  {x.y.mean()*100:8.1f}c {x.o_yes.mean()*100:7.1f}%   {x.pnl.mean()*100:+6.1f}c [{l*100:+5.1f},{u*100:+5.1f}]"
          f"  {side_ret(x, beta, delta).mean()*100:+8.1f}c  {side_ret(x, 1.0).mean()*100:+7.1f}c")


BANDS6 = [0.02, 0.10, 0.25, 0.50, 0.75, 0.90, 0.98]


def both_sides(h, c):
    d = c[c.mtype == "Deadline"]
    out = []
    for lo, hi in E1.BUCKETS:
        m = (d.te >= lo) & (d.te <= hi) & (d.p_yes >= 0.02) & (d.p_yes < 0.98)
        x = d[m]
        b = H.bets(h, x, pd.Series(np.where(x.p_yes >= 0.5, "YES", "NO"), index=x.index))
        b["bucket"] = f"{lo}-{hi}"
        out.append(b)
    b = pd.concat(out, ignore_index=True)
    b["y"] = b.p_yes
    b["band"] = pd.cut(b.y, BANDS6, right=False, labels=[f"{int(a*100)}-{int(z*100)}c" for a, z in zip(BANDS6, BANDS6[1:])])
    return b


if __name__ == "__main__":
    b = pd.read_parquet(HERE / "map_bets.parquet")
    b = b[b.resolved].copy()
    b["o_yes"] = b.payout_yes.astype(float)
    dev, ta = b[b.day < H.SPLIT], b[b.day >= H.SPLIT]
    beta = fit_beta(dev); lo, hi = boot(dev, fit_beta)
    print(f"PART 1 (pre-registered sample, No bets at Yes 2-50c, resolved {len(dev)} dev / {len(ta)} Test A)")
    print(f"beta by maximum likelihood on dev: {beta:.3f} (95% {lo:.3f} to {hi:.3f}); below 1 = the crowd squeezes the odds toward 50/50")
    print(f"  log-likelihood dev: beta {beta}: {ll(dev.o_yes, dev.y, beta):.1f}  beta 1: {ll(dev.o_yes, dev.y, 1.0):.1f}")
    print(f"  Test A refit (record only): {fit_beta(ta):.3f}; Test A log-lik at dev beta {ll(ta.o_yes, ta.y, beta):.1f} vs beta 1 {ll(ta.o_yes, ta.y, 1.0):.1f}")
    report(dev, beta, "DEV")
    report(ta, beta, "TEST A")

    print("\n\nPART 2 (exploratory): both sides, the favourite, Yes 2-98c, one bet per market per days-left bucket")
    h = H.Hist(max_rank=300)
    c = pd.read_parquet(HUNT / "cands300.parquet")
    a = both_sides(h, c)
    a = a[a.resolved].copy()
    a["o_yes"] = a.payout_yes.astype(float)
    a.to_parquet(HERE / "both_bets.parquet")
    adev, ata = a[a.day < H.SPLIT], a[a.day >= H.SPLIT]
    b2 = fit_beta(adev); l2, h2 = boot(adev, fit_beta, n=200)
    print(f"beta on both sides, dev: {b2:.3f} (95% {l2:.3f} to {h2:.3f})")
    v, g2, d2 = fit_two(adev)
    print(f"two numbers on dev: beta {g2}, delta {d2} (delta > 0 = Yes priced too high everywhere); log-lik {v:.1f} vs one number {ll(adev.o_yes, adev.y, b2):.1f}")
    report(adev, b2, "DEV both sides")
    report(ata, b2, "TEST A both sides")
    report(adev, g2, "DEV both sides, two numbers", d2)
    report(ata, g2, "TEST A both sides, two numbers", d2)
    for lab, x in (("DEV", adev), ("TEST A", ata)):
        yes, no = x[x.side == "YES"], x[x.side == "NO"]
        print(f"  {lab}: Yes favourites {len(yes)} bets {yes.pnl.mean()*100:+.1f}c [{H.ci(yes)[0]*100:+.1f},{H.ci(yes)[1]*100:+.1f}];"
              f"  No favourites {len(no)} bets {no.pnl.mean()*100:+.1f}c [{H.ci(no)[0]*100:+.1f},{H.ci(no)[1]*100:+.1f}]")
