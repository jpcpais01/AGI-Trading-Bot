"""From countries to regions and the world.

Aggregates are population-weighted: "the average person in the region". Shares and rates (life expectancy,
internet use, war deaths per 100k) average in natural units; income and CO2 average in logs (the typical
person's income, not the mean dollar). Countries enter and leave the data over time (a survey starts, a
war stops reporting), so history is chain-linked: each year's change is measured on the countries present
in both years, and the changes are stacked from the year with the best coverage. Without this, the
"world" would jump every time a country joins the data.
"""
from __future__ import annotations

import numpy as np

from . import catalog
from .features import Data
from .regions import REGION_NAMES

MIN_COV = 0.5     # a year's aggregate needs countries holding half the population


def g_scale(key: str, nat: np.ndarray) -> np.ndarray:
    """Natural units -> the scale aggregates are averaged on."""
    agg = catalog.BY_KEY[key].agg
    if agg == "gmean":
        return np.log(np.maximum(nat, 1e-6))
    if agg == "model":                      # the model's own scale (inflation: a hyperinflation must not
        return catalog.fwd(key, nat)        # turn a whole region's "typical inflation" into thousands of %)
    return nat


def g_inv(key: str, g: np.ndarray) -> np.ndarray:
    agg = catalog.BY_KEY[key].agg
    if agg == "gmean":
        return np.exp(g)
    if agg == "model":
        return catalog.inv(key, g)
    return g


def members(D: Data, region: str) -> np.ndarray:
    if region == "World":
        return np.arange(len(D.ents))
    return np.where(D.region == REGION_NAMES.index(region))[0]


def chain_link(D: Data, k: int, mem: np.ndarray, min_cov: float = MIN_COV) -> np.ndarray:
    """Chain-linked population-weighted aggregate of indicator k over `mem`, natural units, (Y,)."""
    key = D.keys[k]
    nat = catalog.inv(key, D.V[mem, :, k])
    g = g_scale(key, nat)
    pop = D.pop[mem]
    have = np.isfinite(g)
    tot = pop.sum(0)
    cov = (pop * have).sum(0) / np.maximum(tot, 1)
    Y = g.shape[1]
    lvl = np.where(have.any(0), np.nansum(np.where(have, g, 0) * pop, 0) / np.maximum((pop * have).sum(0), 1e-9),
                   np.nan)
    chg = np.full(Y, np.nan)
    for t in range(1, Y):
        s = have[:, t] & have[:, t - 1]
        if s.any():
            # the same countries, each year with its own population weights: a spike that comes and goes
            # cancels even when the country's population changes in between (Rwanda 1994: with last year's
            # weights the way up and the way down did not cancel, and world war deaths before 1994 went
            # negative), and a shift of people between countries counts, as it does in the plain average
            w0, w1 = pop[s, t - 1], pop[s, t]
            chg[t] = np.sum(w1 * g[s, t]) / w1.sum() - np.sum(w0 * g[s, t - 1]) / w0.sum()
    ok = cov >= min_cov
    out = np.full(Y, np.nan)
    if not ok.any():
        return out
    cand = np.where(ok)[0]
    t0 = cand[np.argmax(cov[cand] + 1e-6 * cand)]          # best coverage, latest on ties
    out[t0] = lvl[t0]
    for t in range(t0 + 1, Y):
        if not ok[t] or not np.isfinite(chg[t]):
            break
        out[t] = out[t - 1] + chg[t]
    for t in range(t0 - 1, -1, -1):
        if not ok[t] or not np.isfinite(chg[t + 1]):
            break
        out[t] = out[t + 1] - chg[t + 1]
    if catalog.BY_KEY[key].agg == "mean" and np.nanmin(nat) >= 0:     # rates and shares cannot go below 0
        out = np.where(np.isfinite(out), np.maximum(out, 0.0), np.nan)
    return g_inv(key, out)


def region_series(D: Data) -> dict:
    """{region or 'World': (Y, K) chain-linked natural-unit aggregates}."""
    out = {}
    for r in REGION_NAMES + ["World"]:
        mem = members(D, r)
        out[r] = np.stack([chain_link(D, k, mem) for k in range(len(D.keys))], axis=1)
    return out


def rollup_change(key: str, base_model: np.ndarray, delta_model: np.ndarray, w: np.ndarray) -> float:
    """Population-weighted change of an aggregate, given each country's base and change (model scale)."""
    ok = np.isfinite(base_model) & np.isfinite(delta_model) & (w > 0)
    if not ok.any():
        return np.nan
    b = g_scale(key, catalog.inv(key, base_model[ok]))
    e = g_scale(key, catalog.inv(key, base_model[ok] + delta_model[ok]))
    return float(np.sum(w[ok] * (e - b)) / np.sum(w[ok]))


def region_data(D: Data) -> Data:
    """The same panel with the 17 regions as the entities (for the region-only rival model)."""
    rs = region_series(D)
    names = REGION_NAMES
    V = np.stack([np.stack([catalog.fwd(k, rs[r][:, j]) for j, k in enumerate(D.keys)], axis=1) for r in names])
    V[~np.isfinite(V)] = np.nan
    pop = np.stack([D.pop[members(D, r)].sum(0) for r in names])
    return Data(list(names), np.arange(len(names)), D.years, D.keys, V, pop, D.world, D.lag)
