"""C3: a fair probability for the up/down markets from the underlying, vs the market.

Proxy: Binance spot 1-second klines. The market settles on Chainlink (the price at the end vs at the start until
2026-08-06; the 60-second TWAP at the end vs at the start since). Every quantity is measured on the proxy itself
(start, now, path), so the Binance/Chainlink basis cancels; what remains is noise, scored on development data.

P(Up) at T-tau, driftless Brownian motion in log price with sigma = realized 1 s vol over the last 300 s:
  spot:  Phi( ln(S/K) / (k * sigma * sqrt(tau)) )
  TWAP:  the final average = known part + unknown part; the unknown part is the average of a Brownian path,
         whose variance has a closed form (sum of min(i, j) over the unknown seconds).
k (a vol multiplier) is fitted on development data only.
"""
import glob
import math

import numpy as np
import pandas as pd
from scipy.stats import norm

BIN = "/home/user/data/binance"


class Px:
    """Per-second close prices, forward-filled, for one symbol."""

    def __init__(self, sym):
        files = sorted(glob.glob(f"{BIN}/{sym}-*.parquet"))
        df = pd.concat([pd.read_parquet(f, columns=["ts", "close"]) for f in files]).drop_duplicates("ts").sort_values("ts")
        self.t0 = int(df.ts.iloc[0])
        n = int(df.ts.iloc[-1]) - self.t0 + 1
        arr = np.full(n, np.nan)
        arr[df.ts.values - self.t0] = df.close.values
        # forward fill gaps
        idx = np.where(~np.isnan(arr), np.arange(n), 0)
        np.maximum.accumulate(idx, out=idx)
        self.c = arr[idx]
        self.lr = np.concatenate([[0.0], np.diff(np.log(self.c))])
        cs = np.concatenate([[0.0], np.cumsum(self.c)])
        self.cs = cs
        cs2 = np.concatenate([[0.0], np.cumsum(self.lr ** 2)])
        self.cs2 = cs2

    def close(self, t):  # close of the 1 s kline that opened at t (price just before t+1)
        return self.c[np.asarray(t) - self.t0]

    def mean(self, a, b):  # mean close over kline open times [a, b)
        a = np.asarray(a) - self.t0
        b = np.asarray(b) - self.t0
        return (self.cs[b] - self.cs[a]) / (b - a)

    def rvol(self, t, win=300):  # realized per-second log vol over (t-win, t]
        t = np.asarray(t) - self.t0
        v = (self.cs2[t + 1] - self.cs2[t + 1 - win]) / win
        return np.sqrt(np.maximum(v, 1e-12))


def _avg_bm_var(j0, n):
    """Var of the average of W at times j0+1..j0+n (seconds ahead), per unit variance: sum min(i,j) / n^2."""
    i = np.arange(j0 + 1, j0 + n + 1, dtype=float)
    # sum over i,j of min(i,j) = sum_i i*(2*(n_after_i)+1) arrangement; do it directly (n <= 60)
    m = np.minimum.outer(i, i)
    return m.sum() / n ** 2


_VAR_CACHE = {}


def twap_unknown_var(tau, L=60):
    """For TWAP over the last L seconds before T, at T-tau: returns (known_weight, var_factor) where
    final = known_weight*known_mean + (1-known_weight)*S + noise, noise var = var_factor * sigma^2 * S^2."""
    key = (tau, L)
    if key in _VAR_CACHE:
        return _VAR_CACHE[key]
    if tau <= L:
        kw = (L - tau) / L
        # unknown seconds: the last tau closes, at 1..tau seconds ahead; their sum/L
        i = np.arange(1, tau + 1, dtype=float)
        vf = np.minimum.outer(i, i).sum() / L ** 2
    else:
        kw = 0.0
        i = np.arange(tau - L + 1, tau + 1, dtype=float)
        vf = np.minimum.outer(i, i).sum() / L ** 2
    _VAR_CACHE[key] = (kw, vf)
    return kw, vf


def p_up(px, t0, t_end, tau, regime, k=1.0, L=60):
    """Model P(Up) for arrays of markets at T-tau."""
    t0 = np.asarray(t0, dtype=np.int64)
    t_end = np.asarray(t_end, dtype=np.int64)
    now = t_end - tau                       # decision time; the last complete second opened at now-1
    S = px.close(now - 1)
    sig = px.rvol(now - 1) * k
    if regime == "spot":
        K = px.close(t0 - 1)
        z = np.log(S / K) / (sig * math.sqrt(tau))
        return norm.cdf(z)
    K = px.mean(t0 - L, t0)
    kw, vf = twap_unknown_var(tau, L)
    if kw > 0:
        known = px.mean(t_end - L, now)  # closes with open time in [T-L, now)
        mu = kw * known + (1 - kw) * S
    else:
        mu = S
    sd = sig * S * math.sqrt(vf)
    return norm.cdf((mu - K) / sd)
