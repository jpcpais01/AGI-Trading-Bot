"""The neural latent-state model: a hidden "state" per country, how it moves, and what it means.

  encoder   the country's own indicators (levels, recent slopes, data age) -> state s (8 numbers)
  decoder   s -> every indicator (the state must explain the country as it is today)
  dynamics  s, plus the world and the region around it, plus the horizon -> s after h years
  forecast  change = decoder(s after h) - decoder(s)                      (the state's move)
                     - (1 - rho[h,k]) * (indicator today - decoder(s))    (an indicator far from what its
                                                                           state implies drifts back)
                     + a[h,k] * own 5-year slope * years ahead            (its own momentum, damped as
                     + c[h,k] * own 1-year slope                           learned per indicator)
            8 numbers cannot carry 34 indicators' own trends; the momentum terms carry them, so the state
            only has to explain how indicators move together.
The loss weighs every (indicator, horizon) by how hard "nothing changes" finds it, so the model optimises
the same skill score the backtest reports.
"""
from __future__ import annotations

import os

import numpy as np
import torch
from torch import nn

from .features import H, Data, Rows
from .models import Base, Scaler

torch.set_num_threads(int(os.environ.get("WORLD_THREADS", "4")))


def split_cols(names: list, K: int):
    """Column indices of the state inputs (the country's own data) and the context inputs."""
    state, ctx = [], []
    for i, n in enumerate(names):
        kind = n.split(":")[0]
        if kind in ("b", "d1", "d5", "age") or n == "log_pop":
            state.append(i)
        else:
            ctx.append(i)
    return np.array(state), np.array(ctx)


class Net(nn.Module):
    def __init__(self, n_state: int, n_ctx: int, K: int, n_h: int, d: int = 8, width: int = 128,
                 drop: float = 0.2):
        super().__init__()
        act = nn.GELU
        self.enc = nn.Sequential(nn.Linear(n_state + K, width), act(), nn.Dropout(drop),
                                 nn.Linear(width, width // 2), act(), nn.Linear(width // 2, d))
        self.dec = nn.Sequential(nn.Linear(d, width // 2), act(), nn.Linear(width // 2, K))
        self.dyn = nn.Sequential(nn.Linear(d + n_ctx + n_h, width), act(), nn.Dropout(drop),
                                 nn.Linear(width, width), act(), nn.Linear(width, d))
        nn.init.zeros_(self.dyn[-1].weight)
        nn.init.zeros_(self.dyn[-1].bias)
        self.rho = nn.Parameter(torch.full((n_h, K), 4.0))        # sigmoid(4) = 0.98: no pull at the start
        self.a5 = nn.Parameter(torch.zeros(n_h, K))               # own 5-year momentum, per horizon
        self.a1 = nn.Parameter(torch.zeros(n_h, K))               # own 1-year momentum
        self.n_h = n_h

    def encode(self, xs, has):
        return self.enc(torch.cat([xs, has], 1))

    def forward(self, xs, xc, has, b_std, d5n, d1n, gap):
        s = self.encode(xs, has)
        rec = self.dec(s)
        resid = torch.where(has > 0, b_std - rec, torch.zeros_like(rec))
        outs = []
        for hi in range(self.n_h):
            e = torch.zeros(xs.shape[0], self.n_h, device=xs.device)
            e[:, hi] = 1
            s_h = s + self.dyn(torch.cat([s, xc, e], 1))
            move = self.dec(s_h) - rec
            pull = (1 - torch.sigmoid(self.rho[hi]))[None, :] * resid
            mom = self.a5[hi][None, :] * d5n * gap[:, hi, :] + self.a1[hi][None, :] * d1n
            outs.append(move - pull + mom)
        return torch.stack(outs, 1), rec, s


class Latent(Base):
    name = "latent"

    def __init__(self, d: int = 8, seeds: int = 4, epochs: int = 40, lr: float = 1.5e-3, wd: float = 1e-3,
                 rec_w: float = 0.5, width: int = 128, batch: int = 256, drop: float = 0.2, shrink: bool = True):
        self.d, self.seeds, self.epochs, self.lr, self.wd = d, seeds, epochs, lr, wd
        self.rec_w, self.width, self.batch, self.drop = rec_w, width, batch, drop
        self.shrink = shrink

    # -------------------------------------------------------------------------------------------- data
    def _prep(self, R: Rows, D: Data, fit: bool):
        K = len(D.keys)
        if fit:
            self.si, self.ci = split_cols(R.names, K)
            self.sc_s = Scaler().fit(R.X[:, self.si])
            self.sc_c = Scaler().fit(R.X[:, self.ci])
            mu = np.nanmean(R.base, 0)
            sd = np.nanstd(R.base, 0)
            self.bmu = np.where(np.isfinite(mu), mu, 0.0)
            self.bsd = np.where(np.isfinite(sd) & (sd > 1e-9), sd, 1.0)
        xs = self.sc_s(R.X[:, self.si])
        xc = self.sc_c(R.X[:, self.ci])
        has = (np.isfinite(R.base) & (R.age <= 3)).astype(np.float32)
        b_std = np.nan_to_num((R.base - self.bmu) / self.bsd, nan=0.0)
        d5n = np.clip(np.nan_to_num(R.d5 / self.bsd, nan=0.0), -1, 1)
        d1 = R.X[:, [R.names.index(f"d1:{k}") for k in D.keys]]
        d1n = np.clip(np.nan_to_num(d1 / self.bsd, nan=0.0), -1, 1)
        gap = np.array(H)[None, :, None] + np.clip(R.age, -1, 8)[:, None, :]
        t = lambda a: torch.tensor(a, dtype=torch.float32)
        return t(xs), t(xc), t(has), t(b_std), t(d5n), t(d1n), t(gap)

    # --------------------------------------------------------------------------------------------- fit
    def fit(self, R: Rows, M: np.ndarray, D: Data, quick: bool = False):
        self.c = np.ones((len(H), len(D.keys)))
        if self.shrink and not quick:
            self.c = self._shrink_factors(R, M, D)
        return self._fit(R, M, D, quick)

    def _shrink_factors(self, R: Rows, M: np.ndarray, D: Data, years: int = 4) -> np.ndarray:
        """How far to trust each (horizon, indicator): refit as if `years` earlier, forecast the labels that
        were published since, and take the least-squares scale of those forecasts, clipped to [0, 1].
        Where the network has no skill (slow institutional scores, trade) its forecasts shrink to
        "nothing changes"; where it has skill they stay whole."""
        from .features import label_mask
        now = int(R.T.max()) + 1
        early_rows = R.T < now - years
        Me = M & label_mask(R, D, now - years) & early_rows[:, None, None]
        Mv = M & ~Me
        c = np.ones((len(H), len(D.keys)))
        if early_rows.sum() < 500 or Mv.sum() < 100:
            return c
        sub = lambda m: Rows(R.X[m], R.names, R.ent[m], R.T[m], R.base[m], R.age[m], R.d5[m], R.Y[m], R.region[m])
        early = Latent(self.d, max(1, self.seeds // 2), self.epochs, self.lr, self.wd, self.rec_w, self.width,
                       self.batch, self.drop, shrink=False)._fit(sub(early_rows), Me[early_rows], D)
        vrows = Mv.any((1, 2))
        P = early.predict(sub(vrows), D)
        Y, Mvv = R.Y[vrows], Mv[vrows]
        for hi in range(len(H)):
            for k in D.targets:
                m = Mvv[:, hi, k]
                if m.sum() < 30:
                    continue
                p, y = P[m, hi, k], Y[m, hi, k]
                c[hi, k] = float(np.clip((p * y).sum() / max((p * p).sum(), 1e-12), 0.0, 1.0))
        return c

    def _fit(self, R: Rows, M: np.ndarray, D: Data, quick: bool = False):
        if not hasattr(self, "c"):
            self.c = np.ones((len(H), len(D.keys)))
        xs, xc, has, b_std, d5n, d1n, gap = self._prep(R, D, fit=True)
        K = len(D.keys)
        tmask = np.zeros(M.shape, dtype=bool)
        tmask[:, :, D.targets] = M[:, :, D.targets]
        y = np.where(tmask, R.Y / self.bsd[None, None, :], 0.0)
        y = np.clip(y, -10, 10)
        # weight each (horizon, indicator) by 1 / the "nothing changes" error: the loss is the mean of
        # (model MSE / persistence MSE), i.e. one minus the skill score
        msq = (y ** 2 * tmask).sum(0) / np.maximum(tmask.sum(0), 1)
        w = np.where(tmask.sum(0) > 30, 1.0 / np.maximum(msq, 1e-4), 0.0)
        w = w / w.sum() * (w > 0).sum()
        Y, Mk, Wt = (torch.tensor(a, dtype=torch.float32) for a in (y, tmask.astype(np.float32), w))
        self.nets = []
        seeds = max(1, self.seeds // 2) if quick else self.seeds
        n = len(R.X)
        for seed in range(seeds):
            torch.manual_seed(seed)
            rng = np.random.default_rng(seed)
            net = Net(xs.shape[1], xc.shape[1], K, len(H), self.d, self.width, self.drop)
            opt = torch.optim.AdamW(net.parameters(), lr=self.lr, weight_decay=self.wd)
            sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=self.lr, total_steps=self.epochs *
                                                        int(np.ceil(n / self.batch)))
            net.train()
            for ep in range(self.epochs):
                perm = rng.permutation(n)
                for i in range(0, n, self.batch):
                    j = torch.tensor(perm[i:i + self.batch])
                    out, rec, _ = net(xs[j], xc[j], has[j], b_std[j], d5n[j], d1n[j], gap[j])
                    err = ((out - Y[j]) ** 2 * Mk[j] * Wt[None]).sum() / Mk[j].sum().clamp(min=1)
                    rerr = ((rec - b_std[j]) ** 2 * has[j]).sum() / has[j].sum().clamp(min=1)
                    loss = err + self.rec_w * rerr
                    opt.zero_grad()
                    loss.backward()
                    nn.utils.clip_grad_norm_(net.parameters(), 1.0)
                    opt.step()
                    sched.step()
            net.eval()
            self.nets.append(net)
        return self

    # ----------------------------------------------------------------------------------------- predict
    @torch.no_grad()
    def predict(self, R: Rows, D: Data) -> np.ndarray:
        xs, xc, has, b_std, d5n, d1n, gap = self._prep(R, D, fit=False)
        outs = [net(xs, xc, has, b_std, d5n, d1n, gap)[0].numpy() for net in self.nets]
        return np.mean(outs, 0) * self.bsd[None, None, :] * self.c[None]

    @torch.no_grad()
    def encode(self, R: Rows, D: Data, member: int = 0) -> np.ndarray:
        """The latent state of every row, from one ensemble member (states of different members are not aligned)."""
        xs, xc, has, b_std, d5n, d1n, gap = self._prep(R, D, fit=False)
        return self.nets[member].encode(xs, has).numpy()

    @torch.no_grad()
    def decode(self, s: np.ndarray, member: int = 0) -> np.ndarray:
        """Indicators (model scale) implied by a latent state."""
        out = self.nets[member].dec(torch.tensor(s, dtype=torch.float32)).numpy()
        return out * self.bsd[None, :] + self.bmu[None, :]
