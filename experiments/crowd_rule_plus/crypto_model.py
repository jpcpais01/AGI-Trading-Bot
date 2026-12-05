"""The crypto volatility model, in one place: a driftless lognormal priced off Binance hourly closes.
Touch ("reach / hit / dip to X by/in ..."): P = 2 * P(Z > |ln(X/S)| / (vol * sqrt(time left))), skipped once already touched.
spot: 'close21' the 21:00 UTC close (the decision), 'avg_day' the 00:00-21:00 average (like-for-like with the crowd's
price before 21:00), 'late' the 21:00-24:00 average (like-for-like with the price we pay)."""
from math import erfc, sqrt
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent
_sf = np.vectorize(lambda x: 0.5 * erfc(x / sqrt(2)))
_KL = {}


def klines(sym):
    if sym not in _KL:
        _KL[sym] = pd.read_parquet(HERE / "klines" / f"{sym}.parquet").sort_values("ts").reset_index(drop=True)
    return _KL[sym]


def price_touch(t: pd.DataFrame, vol_hours: int = 720, spot: str = "close21") -> pd.Series:
    """Model chance for touch rows of crypto_cands (asset, kind, k1, day, end_ts); NaN when it cannot price them."""
    out = pd.Series(np.nan, index=t.index)
    for sym, g in t.groupby("asset"):
        k = klines(sym)
        ts = (k.ts.to_numpy() // 1000).astype(np.int64)
        close, hi, lo = k.close.to_numpy(), k.high.to_numpy(), k.low.to_numpy()
        lr = np.diff(np.log(close), prepend=np.log(close[0]))
        t0 = g.day.to_numpy().astype(np.int64) * 86400 + 21 * 3600
        i = np.searchsorted(ts, t0, side="left") - 1
        ok = (i >= vol_hours) & (i + 3 < len(close))
        i = np.where(ok, i, vol_hours)
        if spot == "close21":
            S, at = close[i], t0
        elif spot == "avg_day":
            S, at = np.array([close[j - 20:j + 1].mean() for j in i]), t0
        else:
            S, at = np.array([close[j + 1:j + 4].mean() for j in i]), t0 + 3 * 3600
        vol = np.array([lr[j - vol_hours + 1:j + 1].std() for j in i]) * np.sqrt(24 * 365.25)
        tau = (g.end_ts.to_numpy() - at) / (365.25 * 86400)
        p = 2 * _sf(np.abs(np.log(g.k1.to_numpy() / S)) / (vol * np.sqrt(np.clip(tau, 1e-12, None))))
        bad = ~ok | (tau <= 0)
        if spot == "late":   # touched between 21:00 and 24:00: no longer a bet on the future
            touched = np.array([(hi[j + 1:j + 4].max() >= kk) if kd == "touch_up" else (lo[j + 1:j + 4].min() <= kk)
                                for j, kk, kd in zip(i, g.k1, g.kind)])
            bad |= touched
        out[g.index] = np.where(bad, np.nan, np.clip(p, 0.001, 0.999))
    return out
