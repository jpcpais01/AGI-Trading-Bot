"""The rival models. Each predicts, for every row, the change of every target indicator at every horizon.

  persist  nothing changes (the bar every model must clear)
  trend    each country's own 5-year slope, extended over the gap (the classic drift forecast)
  ridge    one regularised linear model per (indicator, horizon) on the shared features
  gbm      one gradient-boosted tree model per (indicator, horizon)
The neural latent-state model lives in latent.py and follows the same interface.
"""
from __future__ import annotations

import os

import warnings

import numpy as np

from .features import H, Data, Rows

warnings.filterwarnings("ignore", category=UserWarning)


class Base:
    name = "base"

    def fit(self, R: Rows, M: np.ndarray, D: Data, quick: bool = False):
        return self

    def predict(self, R: Rows, D: Data) -> np.ndarray:
        raise NotImplementedError


class Persist(Base):
    name = "persist"

    def predict(self, R, D):
        return np.zeros(R.Y.shape)


class Trend(Base):
    """Each country's own 5-year slope, extended over the gap, and capped at the largest moves seen in
    training (an uncapped log-slope run for 7+ years can reach absurd levels, e.g. hyperinflation)."""
    name = "trend"

    def fit(self, R, M, D, quick=False):
        Y = np.where(M, R.Y, np.nan)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            self.lo = np.nan_to_num(np.nanquantile(Y, 0.005, axis=0), nan=0.0)      # (H, K)
            self.hi = np.nan_to_num(np.nanquantile(Y, 0.995, axis=0), nan=0.0)
        return self

    def predict(self, R, D):
        gap = np.array(H)[None, :, None] + R.age[:, None, :]
        slope = np.nan_to_num(R.d5, nan=0.0)[:, None, :]
        out = slope * gap
        return np.clip(out, self.lo[None], self.hi[None]) if hasattr(self, "lo") else out


class Scaler:
    """Standardise features on the training rows; missing -> 0 (the training mean)."""

    def fit(self, X):
        self.mu = np.nanmean(X, 0)
        sd = np.nanstd(X, 0)
        self.sd = np.where(np.isfinite(sd) & (sd > 1e-9), sd, 1.0)
        self.mu = np.where(np.isfinite(self.mu), self.mu, 0.0)
        return self

    def __call__(self, X):
        Z = (X - self.mu) / self.sd
        Z = np.nan_to_num(Z, nan=0.0)
        return np.clip(Z, -8, 8)


def _val_split(R: Rows, n_last: int = 4):
    """The last `n_last` origin years of the training window, for picking hyper-parameters."""
    cut = R.T.max() - n_last
    return R.T <= cut, R.T > cut


class Ridge(Base):
    name = "ridge"
    alphas = (3.0, 30.0, 300.0, 3000.0)

    @staticmethod
    def _solve(G, c, alpha):
        A = G + alpha * np.eye(G.shape[0])
        A[-1, -1] -= alpha              # do not shrink the intercept
        return np.linalg.solve(A, c)

    def fit(self, R, M, D, quick=False):
        self.sc = Scaler().fit(R.X)
        Z = np.c_[self.sc(R.X), np.ones(len(R.X))]
        tr, va = _val_split(R)
        self.W = {}
        self.alpha = {}
        for hi in range(len(H)):
            for k in D.targets:
                m = M[:, hi, k]
                if m.sum() < 50:
                    continue
                y = R.Y[:, hi, k]
                mtr, mva = m & tr, m & va
                Ztr, Zva = Z[mtr], Z[mva]
                Gtr, ctr = Ztr.T @ Ztr, Ztr.T @ y[mtr]     # one pass per subset; alphas reuse the Gram
                Gva, cva = Zva.T @ Zva, Zva.T @ y[mva]
                best, best_a = np.inf, self.alphas[1]
                if mtr.sum() > 50 and mva.sum() > 20:
                    for a in self.alphas:
                        w = self._solve(Gtr, ctr, a)
                        e = np.mean((Zva @ w - y[mva]) ** 2)
                        if e < best:
                            best, best_a = e, a
                self.alpha[(hi, k)] = best_a
                self.W[(hi, k)] = self._solve(Gtr + Gva, ctr + cva, best_a)
        return self

    def predict(self, R, D):
        Z = np.c_[self.sc(R.X), np.ones(len(R.X))]
        out = np.zeros(R.Y.shape)
        for (hi, k), w in self.W.items():
            out[:, hi, k] = Z @ w
        return out


class GBM(Base):
    name = "gbm"

    def __init__(self, rounds: int = 300, lr: float = 0.04, leaves: int = 15, threads: int | None = None):
        threads = threads or int(os.environ.get("WORLD_THREADS", "2"))
        self.p = dict(objective="l2", learning_rate=lr, num_leaves=leaves, min_data_in_leaf=30,
                      feature_fraction=0.5, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0,
                      verbose=-1, num_threads=threads, max_bin=63)
        self.rounds = rounds

    def fit(self, R, M, D, quick=False):
        import lightgbm as lgb
        self.models = {}
        rounds = self.rounds // 2 if quick else self.rounds
        for hi in range(len(H)):
            for k in D.targets:
                m = M[:, hi, k]
                if m.sum() < 50:
                    continue
                ds = lgb.Dataset(R.X[m], R.Y[m, hi, k], free_raw_data=True)
                self.models[(hi, k)] = lgb.train(self.p, ds, num_boost_round=rounds)
        return self

    def predict(self, R, D):
        out = np.zeros(R.Y.shape)
        for (hi, k), mdl in self.models.items():
            out[:, hi, k] = mdl.predict(R.X)
        return out


REGISTRY = {"persist": Persist, "trend": Trend, "ridge": Ridge, "gbm": GBM}
