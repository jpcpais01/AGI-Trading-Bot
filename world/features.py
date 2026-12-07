"""As-of features: what a forecaster standing in late year T+1 could have known.

Timeline. "Origin T" is the last full year of fast data (GDP, inflation, population): a forecast made in
December 2026 has origin T = 2025. Each indicator k is published with a lag L_k (computed from today's
coverage: life expectancy 1 year, homicide 2, renewables 4...), so at origin T it is known up to year
T - L_k. Real-time text and market indices (uncertainty, geopolitical risk, VIX) have L = -1: by December
of T+1 their Jan-Oct average for T+1 is known. Targets are years T+h, h in H = (1, 2, 4, 7): the 2026
nowcast and +1/+3/+6 years from now (2027, 2029, 2032).

The backtest replays this: at each past origin every input is cut to what was published by then, and a
model is trained only on targets that were themselves published by then.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import catalog
from .panel import FIRST_YEAR, LAST_DATA_YEAR, LAST_YEAR
from .regions import REGION_NAMES, REGION_OF

H = (1, 2, 4, 7)
H_LABEL = {1: "2026 nowcast", 2: "+1 year", 4: "+3 years", 7: "+6 years"}
MAX_AGE = 8          # an observation older than this is treated as unknown
WORLD_COLS = list(catalog.WORLD_SERIES)


@dataclass
class Data:
    """A panel as arrays. Entities are countries (or regions, for the region-only model)."""
    ents: list            # entity ids
    region: np.ndarray    # region index per entity (0..25), -1 for none
    years: np.ndarray     # FIRST_YEAR..LAST_YEAR
    keys: list            # indicator keys
    V: np.ndarray         # (E, Y, K) model-scale values, NaN = unpublished
    pop: np.ndarray       # (E, Y) population (forward-filled)
    world: np.ndarray     # (Y, M) world mood series, model scale
    lag: np.ndarray       # (K,) publication lag in years (-1 = real time)

    @property
    def targets(self):
        """Indices of the forecast targets (everything except the real-time mood inputs and the input-only
        sector and market data)."""
        return [i for i, k in enumerate(self.keys) if not catalog.BY_KEY[k].realtime and catalog.BY_KEY[k].target]

    def t(self, year: int) -> int:
        return int(year - self.years[0])


def _world_matrix(ws: pd.DataFrame, years: np.ndarray) -> np.ndarray:
    w = ws.reindex(years).reindex(columns=WORLD_COLS).astype(float)
    out = np.empty(w.shape)
    for j, c in enumerate(WORLD_COLS):
        tf = catalog.WORLD_SERIES[c][2]
        out[:, j] = np.log(np.maximum(w[c].values, 1e-3)) if tf == "log" else w[c].values
    return out


def publication_lags(V: np.ndarray, years: np.ndarray, keys: list) -> np.ndarray:
    """Years between the last full data year and the last year with at least half of the best coverage."""
    lag = np.zeros(len(keys), dtype=int)
    for j, k in enumerate(keys):
        if catalog.BY_KEY[k].realtime:
            lag[j] = -1
            continue
        cov = np.isfinite(V[:, :, j]).sum(0)
        ok = np.where((cov >= 0.5 * cov.max()) & (years <= LAST_DATA_YEAR))[0]
        lag[j] = int(LAST_DATA_YEAR - years[ok[-1]])
    return lag


def make_data(panel: pd.DataFrame, pop: pd.Series, cs: pd.DataFrame, ws: pd.DataFrame) -> Data:
    ents = sorted(cs["iso3"])
    years = np.arange(FIRST_YEAR, LAST_YEAR + 1)
    keys = catalog.KEYS
    idx = pd.MultiIndex.from_product([ents, years], names=["iso3", "year"])
    P = panel.reindex(idx)
    V = np.stack([catalog.fwd(k, P[k].values).reshape(len(ents), len(years)) for k in keys], axis=-1)
    V[~np.isfinite(V)] = np.nan
    pp = pop.reindex(idx).values.reshape(len(ents), len(years))
    pp = pd.DataFrame(pp).ffill(axis=1).bfill(axis=1).values
    region = np.array([REGION_NAMES.index(REGION_OF[e]) if e in REGION_OF else -1 for e in ents])
    lag = publication_lags(V, years, keys)
    return Data(ents, region, years, keys, V, pp, _world_matrix(ws, years), lag)


# ------------------------------------------------------------------------------------------------ as-of
def _last_obs(V: np.ndarray):
    """For every (entity, year, k): the last observed value at or before that year, and its year index."""
    E, Y, K = V.shape
    have = np.isfinite(V)
    ti = np.where(have, np.arange(Y)[None, :, None], -1)
    last_t = np.maximum.accumulate(ti, axis=1)
    e_idx = np.arange(E)[:, None, None]
    k_idx = np.arange(K)[None, None, :]
    val = np.where(last_t >= 0, V[e_idx, np.maximum(last_t, 0), k_idx], np.nan)
    return val, last_t


class AsOf:
    """Feature construction at any origin, with the per-indicator publication lags."""

    def __init__(self, D: Data):
        self.D = D
        self.val, self.last_t = _last_obs(D.V)

    def base(self, T: int):
        """(base value, age in years, d1 slope, d5 slope), each (E, K), as known at origin T."""
        D = self.D
        E, Y, K = D.V.shape
        cut = np.clip(D.t(T) - D.lag, 0, Y - 1)            # last allowed year index per k
        kk = np.arange(K)
        b = self.val[:, cut, kk]
        bt = self.last_t[:, cut, kk]
        age = np.where(bt >= 0, D.t(T) - bt, 99)
        b = np.where(age <= MAX_AGE, b, np.nan)

        ei, ki = np.arange(E)[:, None], kk[None, :]

        def slope(back: int, max_gap: int):
            tt = np.clip(bt - back, 0, Y - 1)
            v0 = self.val[ei, tt, ki]
            t0 = self.last_t[ei, tt, ki]
            gap = bt - t0
            ok = (bt - back >= 0) & (t0 >= 0) & (gap >= 1) & (gap <= max_gap) & np.isfinite(b)
            return np.where(ok, (b - v0) / np.maximum(gap, 1), np.nan)

        d1 = slope(1, 3)
        d5 = slope(5, 8)
        return b, np.minimum(age, MAX_AGE + 1).astype(float), d1, d5

    def target(self, T: int, h: int, b: np.ndarray) -> np.ndarray:
        """Change from the base to the value in year T+h (NaN when unknown or out of range)."""
        D = self.D
        tt = D.t(T + h)
        if tt >= len(D.years):
            return np.full_like(b, np.nan)
        return D.V[:, tt, :] - b


def _wmean(x: np.ndarray, w: np.ndarray, axis=0):
    """Weighted mean ignoring NaN; x (E, K), w (E,)."""
    m = np.isfinite(x)
    ww = np.where(m, w[:, None], 0.0)
    s = ww.sum(axis)
    return np.where(s > 0, np.nansum(np.where(m, x, 0.0) * ww, axis) / np.maximum(s, 1e-12), np.nan)


@dataclass
class Rows:
    """A design matrix: one row per (entity, origin)."""
    X: np.ndarray          # (n, F) features (NaN = missing)
    names: list
    ent: np.ndarray        # (n,) entity index
    T: np.ndarray          # (n,) origin year
    base: np.ndarray       # (n, K) base values
    age: np.ndarray        # (n, K)
    d5: np.ndarray         # (n, K)
    Y: np.ndarray          # (n, len(H), K) targets (change from base), NaN = unknown
    region: np.ndarray     # (n,)


def build_rows(D: Data, origins, blocks=catalog.ALL_BLOCKS, use_world: bool = True) -> Rows:
    """Features and targets for every entity at every origin. `blocks`: optional input blocks to keep."""
    A = AsOf(D)
    K = len(D.keys)
    off = [i for i, k in enumerate(D.keys) if catalog.BY_KEY[k].block and catalog.BY_KEY[k].block not in blocks]
    world_on = np.array([catalog.WORLD_SERIES[c][1] in blocks for c in WORLD_COLS])
    Xs, ents, Ts, bases, ages, d5s, Ys = [], [], [], [], [], [], []
    names = None
    nreg = len(REGION_NAMES)
    for T in origins:
        b, age, d1, d5 = A.base(T)
        for i in off:
            b[:, i] = np.nan; d1[:, i] = np.nan; d5[:, i] = np.nan; age[:, i] = MAX_AGE + 1
        E = b.shape[0]
        w = D.pop[:, min(D.t(T), D.pop.shape[1] - 1)]
        wm = _wmean(b, w)                        # where the world is
        wd5 = _wmean(d5, w)                      # how fast it moves
        rel = b - wm[None, :]
        reg_m = np.full((E, K), np.nan)
        reg_d5 = np.full((E, K), np.nan)
        for r in range(nreg):
            sel = D.region == r
            if sel.any():
                reg_m[sel] = _wmean(b[sel], w[sel])[None, :]
                reg_d5[sel] = _wmean(d5[sel], w[sel])[None, :]
        cols = [b, rel, b - reg_m, d1, d5, age, reg_d5]
        nm = ["b", "rel", "relreg", "d1", "d5", "age", "regd5"]
        if use_world:
            cols.append(np.repeat(wd5[None, :], E, 0))
            nm.append("wd5")
        feats = np.concatenate(cols, axis=1)
        extra = [np.log(np.maximum(w, 1.0))[:, None]]
        en = ["log_pop"]
        if use_world and world_on.any():
            ti = min(D.t(T + 1), D.world.shape[0] - 1)   # real-time world mood for the year the forecast is made
            wv = np.where(world_on, D.world[ti], np.nan)
            extra.append(np.repeat(wv[None, :], E, 0))
            en += [f"world_{c}" for c in WORLD_COLS]
        onehot = np.zeros((E, nreg))
        onehot[np.arange(E)[D.region >= 0], D.region[D.region >= 0]] = 1
        extra.append(onehot)
        en += [f"region_{r}" for r in range(nreg)]
        X = np.concatenate([feats] + extra, axis=1)
        if names is None:
            names = [f"{n}:{k}" for n in nm for k in D.keys] + en
        Y = np.stack([A.target(T, h, b) for h in H], axis=1)
        has_any = np.isfinite(b).sum(1) >= 5
        Xs.append(X[has_any]); ents.append(np.arange(E)[has_any]); Ts.append(np.full(has_any.sum(), T))
        bases.append(b[has_any]); ages.append(age[has_any]); d5s.append(d5[has_any]); Ys.append(Y[has_any])
    ent = np.concatenate(ents)
    return Rows(np.concatenate(Xs), names, ent, np.concatenate(Ts), np.concatenate(bases),
                np.concatenate(ages), np.concatenate(d5s), np.concatenate(Ys), D.region[ent])


def label_mask(R: Rows, D: Data, now: int) -> np.ndarray:
    """(n, len(H), K): which targets had been published by origin `now` (usable for training then)."""
    pub_until = now - D.lag                                  # last published year per k at `now`
    ty = R.T[:, None] + np.array(H)[None, :]                 # target year per row and horizon
    ok = ty[:, :, None] <= pub_until[None, None, :]
    return ok & np.isfinite(R.Y)
