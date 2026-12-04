"""The honest odds of a trade: what pure noise does to a stop and a target over the holding horizon.

No opinions. Price is modelled as a driftless random walk with the market's own realised volatility, which is the
right null hypothesis: whatever edge a thesis has must show up as a better hit rate than these numbers.

  touch(d, H)   P(price touches a level d away (fraction) at some point within H hours) = 2 * (1 - Phi(d / sigma_H))
                (reflection principle). A stop with touch >= ~60% inside its own horizon is a stop the noise takes.
  p_first       P(target before stop) with no edge = d_stop / (d_stop + d_target).
  breakeven     the hit rate the thesis must beat to make money after costs: (d_stop + cost) / (d_stop + d_target).

sigma_H uses the larger of the hourly and the daily realised vol scaled to H: hourly bars understate multi-day risk
when moves trend within the day (daily-bar vol on these perps runs ~1.2-1.4x sqrt(24) x hourly vol). For a week or
more it blends the perp's 30-day daily vol with the underlying's 1-year vol where Yahoo has it (core.vol()).
"""
from __future__ import annotations

import math
import re
import statistics

MIN_HORIZON_H = 5 / 60          # the model's range: 5 min (a `desk levels` look at an entry) ..
MAX_HORIZON_H = 26 * 7 * 24     # .. 26 weeks (João, 2026-12-04: holdings of a few weeks to a few months; core.HOLD_H)
NOISE_REFUSE = 0.70             # refuse a stop that noise alone touches this often within the horizon (overridable)
NOISE_WARN = 0.50


def phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def parse_hours(s: str) -> float:
    """'45m' | '6h' | '2d' | '3w' -> hours. Raises ValueError on anything else."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([mhdw])\s*", (s or "").lower())
    if not m:
        raise ValueError(f"horizon {s!r}: use a duration like 45m, 6h, 2d, 3w")
    return float(m.group(1)) * {"m": 1 / 60, "h": 1, "d": 24, "w": 168}[m.group(2)]


def realised_vol(h1: list, d1: list) -> dict:
    """h1: 1h candles (~10 days), d1: daily candles (~30 days) -> per-hour and per-day log-return sd (fractions)."""
    def sd(cs):
        r = [math.log(cs[i]["c"] / cs[i - 1]["c"]) for i in range(1, len(cs)) if cs[i - 1]["c"] > 0]
        return statistics.pstdev(r) if len(r) > 2 else 0.0
    return {"sd_h": sd(h1), "sd_d": sd(d1)}


def sigma(vol: dict, hours: float) -> float:
    """1 sd of the move over `hours`. Over a week or more, when the underlying's 1-year daily vol is known (sd_1y), the
    daily vol is a blend of the last 30 days and the year (variance-weighted half and half): vol mean-reverts over a
    holding of weeks, and pricing a stop off a nervous month alone pushes every stop out and shrinks every size."""
    if hours >= 7 * 24 and vol.get("sd_1y"):
        return math.sqrt(0.5 * vol["sd_d"] ** 2 + 0.5 * vol["sd_1y"] ** 2) * math.sqrt(hours / 24)
    return max(vol["sd_h"] * math.sqrt(hours), vol["sd_d"] * math.sqrt(hours / 24))


def touch(dist: float, sig: float) -> float:
    if sig <= 0:
        return 0.0
    return min(1.0, 2 * (1 - phi(abs(dist) / sig)))


def assess(entry: float, stop: float, tp: float | None, hours: float, vol: dict, cost_frac: float = 0.0) -> dict:
    """Odds for one plan. cost_frac = fees + slippage + expected funding, as a fraction of entry."""
    sig = sigma(vol, hours)
    ds = abs(entry - stop) / entry
    out = {"hours": hours, "sigma": sig, "stop_dist": ds, "stop_sd": ds / sig if sig else float("inf"),
           "p_stop": touch(ds, sig), "cost": cost_frac}
    if tp:
        dt = abs(tp - entry) / entry
        out.update(tp_dist=dt, p_tp=touch(dt, sig), p_first=ds / (ds + dt),
                   breakeven=min(1.0, (ds + cost_frac) / (ds + dt)))
    return out


def describe(o: dict) -> str:
    s = (f"ODDS over {o['hours']:g}h (1 sd = {o['sigma'] * 100:.2f}%): stop {o['stop_dist'] * 100:.2f}% away = "
         f"{o['stop_sd']:.2f} sd, noise touches it {o['p_stop'] * 100:.0f}% of the time")
    if "p_tp" in o:
        s += (f"; TP {o['tp_dist'] * 100:.2f}% away, touched {o['p_tp'] * 100:.0f}%. No-edge P(TP before stop) "
              f"{o['p_first'] * 100:.0f}%; the thesis must win > {o['breakeven'] * 100:.0f}% to pay "
              f"(costs {o['cost'] * 1e4:.0f} bp)")
    else:
        s += f"; no TP (trail it). Costs {o['cost'] * 1e4:.0f} bp"
    if o["p_stop"] >= NOISE_WARN:
        s += ".  !! stop sits inside the horizon's noise"
    return s
