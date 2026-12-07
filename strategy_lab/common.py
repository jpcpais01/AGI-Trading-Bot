"""Shared pieces: periods, the fee schedule, returns and clustered statistics."""
import datetime as dt
import math
import os

import numpy as np
import pandas as pd

RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")  # result tables kept in git


def epoch(s):
    return int(dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp())


# Locked in PREREGISTRATION.md. Crypto periods are by the market's end time (t_end), start time (t0) for regime.
PERIODS = {
    # spot settlement (Chainlink price at the end vs at the start)
    "spot_dev": dict(end_from=epoch("2025-10-09 00:00"), end_to=epoch("2026-07-07 00:00")),
    "spot_holdA": dict(end_from=epoch("2026-07-07 00:00"), end_to=epoch("2026-08-07 00:00")),
    # 60-second TWAP settlement (15m from 2026-08-07, 5m from 2026-08-14; 5m ran a 30 s TWAP in between)
    "twap_dev": dict(end_from=epoch("2026-08-07 00:00"), end_to=epoch("2026-09-05 00:00")),
    "twap_holdA": dict(end_from=epoch("2026-09-05 00:00"), end_to=epoch("2026-10-05 00:00")),
}
TWAP60_START = {"15m": epoch("2026-08-07 00:00"), "5m": epoch("2026-08-14 00:00")}
SPOT_END = epoch("2026-08-07 00:00")
OTHER_DEV_END = epoch("2026-07-01 00:00")      # non-crypto: resolved before this = development
OTHER_HOLD_END = epoch("2026-10-05 00:00")


def crypto_period_sql(period, tf_col="tf", t0_col="t0", tend_col="t_end"):
    p = PERIODS[period]
    s = f"{tend_col} >= {p['end_from']} and {tend_col} < {p['end_to']}"
    if period.startswith("twap"):
        s += (f" and (({tf_col}='15m' and {t0_col} >= {TWAP60_START['15m']}) or "
              f"({tf_col}='5m' and {t0_col} >= {TWAP60_START['5m']}))")
    return s


def fee_rate_crypto(asset, tf):
    # docs.polymarket.com/trading/fees (2026-12-04): BTC 5m/15m 0.05, all other crypto 0.01
    return 0.05 if (asset == "btc" and tf in ("5m", "15m")) else 0.01


def tick_slip(p):
    """One tick of slippage: 0.001 near the extremes (crypto books tick at 0.001 there), else 0.01."""
    p = np.asarray(p, dtype=float)
    return np.where((p < 0.04) | (p > 0.96), 0.001, 0.01)


def ret_per_dollar(price, win, fee_rate):
    """Buy one side at `price` (slippage already in), pay the taker fee, hold to resolution."""
    price = np.clip(np.asarray(price, dtype=float), 0.001, 0.999)
    cost = price + fee_rate * price * (1 - price)
    return np.asarray(win, dtype=float) / cost - 1.0


def clustered_mean(x, clusters):
    """Mean, cluster-robust standard error, t, one-sided p (mean > 0), number of clusters."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n < 2:
        return dict(n=n, mean=float(x.mean()) if n else float("nan"), se=float("nan"), t=float("nan"),
                    p=float("nan"), clusters=n)
    m = x.mean()
    df = pd.DataFrame({"e": x - m, "c": clusters})
    s = df.groupby("c").e.sum().values
    C = len(s)
    var = (s ** 2).sum() / n ** 2 * (C / max(C - 1, 1))
    se = math.sqrt(var) if var > 0 else float("nan")
    t = m / se if se and se == se else float("nan")
    from scipy.stats import norm
    p = float(norm.sf(t)) if t == t else float("nan")
    return dict(n=n, mean=float(m), se=se, t=t, p=p, clusters=C)


def holm(pvals):
    p = np.asarray(pvals, dtype=float)
    order = np.argsort(np.where(np.isnan(p), 1.0, p))
    m = len(p)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        v = 1.0 if np.isnan(p[i]) else min(1.0, (m - rank) * p[i])
        running = max(running, v)
        adj[i] = running
    return adj


def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    p = np.where(np.isnan(p), 1.0, p)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        prev = min(prev, p[i] * m / (rank + 1))
        q[i] = prev
    return q


def bet_test(ret, cost, clusters):
    """One-sided test that binary bets beat break-even.

    Under H0 each bet wins with probability equal to its break-even cost (price + fee per share), so return
    r = win/cost - 1 has mean 0 and variance (1 - cost)/cost. A lucky sample with no losses has a tiny sample
    variance, so the test uses the larger of (H0 variance x design effect from clustering) and the clustered
    sample variance."""
    from scipy.stats import norm
    r = np.asarray(ret, dtype=float)
    b = np.clip(np.asarray(cost, dtype=float), 1e-6, 1 - 1e-9)
    n = len(r)
    if n < 2:
        return dict(n=n, mean=float(r.mean()) if n else float("nan"), z=float("nan"), p=float("nan"), deff=float("nan"))
    m = r.mean()
    df = pd.DataFrame({"e": r - m, "c": clusters})
    s = df.groupby("c").e.sum().values
    C = len(s)
    v_cl = (s ** 2).sum() * (C / max(C - 1, 1))              # variance of the sum, clustered sample
    v_iid = ((r - m) ** 2).sum()
    deff = max(1.0, v_cl / v_iid) if v_iid > 0 else 1.0
    v_h0 = ((1 - b) / b).sum() * deff
    v = max(v_h0, v_cl)
    z = r.sum() / math.sqrt(v) if v > 0 else float("nan")
    return dict(n=n, mean=float(m), z=float(z), p=float(norm.sf(z)), deff=float(deff), clusters=C,
                se=math.sqrt(v) / n)
