"""The test bench: trade a signal on QQQ, score it against buy-and-hold, and ask how often luck alone does as well.

A signal is a 0/1 series over sessions: 1 = be in QQQ on that session's leg, 0 = sit in cash.
Legs: "cc" the whole session (previous close -> close), "on" the night (close -> open), "id" the day (open -> close).

Two separate questions:
1. Does the signal know anything? alpha t-stat of y = s * x regressed on x, where x is the leg's return over cash.
   It is 0 for "always in" and flips sign for the opposite signal, so |t| is the evidence either way.
2. Does trading it beat QQQ? simulate() with fees (2 bp a side), idle cash earning T-bills, borrowing at T-bills.

The luck filter (random calendars): slide the market's returns against every signal by every offset k (circular
shift). Each slide is a world where the calendars are unrelated to returns, yet keep their own rhythm. The family-wise
p-value of a strategy is the share of slides in which the BEST of all strategies scored at least its |t|.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

COST = 2e-4          # per side, of traded notional
YEAR = 252


def legs(m: pd.DataFrame) -> dict[str, np.ndarray]:
    return {
        "on": (m.r_on - m.rf_on).to_numpy(),
        "id": (m.r_id - m.rf_id).to_numpy(),
        "cc": ((1 + m.r_on) * (1 + m.r_id) - (1 + m.rf_on) * (1 + m.rf_id)).to_numpy(),
    }


def alpha_t(S: np.ndarray, x: np.ndarray):
    """S (n, T) signals, x (T,) excess returns. Returns t-stat, alpha (per session) and beta of y = S*x on x."""
    S = np.atleast_2d(S)
    T = x.shape[0]
    xm = x.mean()
    xc = x - xm
    sxx = xc @ xc
    Y = S * x
    ym = Y.mean(axis=1)
    Yc = Y - ym[:, None]
    sxy = Yc @ xc
    b = sxy / sxx
    a = ym - b * xm
    rss = np.einsum("ij,ij->i", Yc, Yc) - b * sxy
    se = np.sqrt(np.maximum(rss, 1e-30) / (T - 2) * (1.0 / T + xm * xm / sxx))
    return a / se, a, b


def shift_test(groups: dict[str, np.ndarray], X: dict[str, np.ndarray], min_shift: int = 21):
    """groups: leg -> (n_leg, T) signal matrix. Returns (shifts, max|t| per shift, per-strategy |t| per shift)."""
    T = next(iter(X.values())).shape[0]
    shifts = np.arange(min_shift, T - min_shift + 1)
    best = np.zeros(len(shifts))
    each = {leg: np.zeros((len(shifts), S.shape[0]), dtype=np.float32) for leg, S in groups.items()}
    for j, k in enumerate(shifts):
        for leg, S in groups.items():
            t, _, _ = alpha_t(S, np.roll(X[leg], k))
            at = np.abs(t)
            each[leg][j] = at
            best[j] = max(best[j], np.nanmax(at))
    return shifts, best, each


def simulate(m: pd.DataFrame, w_on, w_id, cost: float = COST) -> pd.Series:
    """Daily returns of holding w_on of QQQ overnight and w_id in the day; cash (1 - w) earns or pays T-bills."""
    w_on = np.asarray(w_on, dtype=float)
    w_id = np.asarray(w_id, dtype=float)
    g_on = 1 + w_on * m.r_on.to_numpy() + (1 - w_on) * m.rf_on.to_numpy()
    g_id = 1 + w_id * m.r_id.to_numpy() + (1 - w_id) * m.rf_id.to_numpy()
    nxt_on = np.append(w_on[1:], w_on[-1])
    trade = np.abs(w_id - w_on) + np.abs(nxt_on - w_id)
    trade[0] += abs(w_on[0])
    return pd.Series(g_on * g_id - 1 - cost * trade, index=m.index)


def weights(s, leg: str, variant: str):
    """Exposure per leg for a 0/1 signal. inout: 1x or cash; x2: 2x or cash; tilt: 1.5x or 0.5x (always invested)."""
    s = np.asarray(s, dtype=float)
    on_sig = {"inout": s, "x2": 2 * s, "tilt": 0.5 + s}[variant]
    rest = {"inout": 0.0, "x2": 0.0, "tilt": 1.0}[variant]
    one = np.ones_like(s)
    if leg == "cc":
        return on_sig, on_sig
    if leg == "on":
        return on_sig, rest * one
    return rest * one, on_sig


def metrics(r: pd.Series, rf: pd.Series) -> dict:
    eq = (1 + r).cumprod()
    yrs = len(r) / YEAR
    ex = r - rf
    sd = ex.std()
    return {
        "total": eq.iloc[-1] - 1,
        "cagr": eq.iloc[-1] ** (1 / yrs) - 1,
        "vol": r.std() * np.sqrt(YEAR),
        "sharpe": ex.mean() / sd * np.sqrt(YEAR) if sd > 0 else np.nan,
        "maxdd": (eq / eq.cummax() - 1).min(),
    }


def cash_rate(m: pd.DataFrame) -> pd.Series:
    return (1 + m.rf_on) * (1 + m.rf_id) - 1
