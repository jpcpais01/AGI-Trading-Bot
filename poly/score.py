"""The scorecard (design section 10): forecasts and money scored apart, against the market and a dumb baseline.

Win condition, set before the first council: after 8 weeks and at least 100 resolved forecasts, (1) P&L after fees
is positive and beats the dumb baseline, (2) average closing-line value is at least two standard errors above zero,
(3) the blend test gives our log-odds a positive weight with p below 0.1. Pure Python: no numpy on the desk.
"""
from __future__ import annotations

import math
from statistics import mean

from .book import clamp, logit, taker_fee


def brier(qs, ys) -> float:
    return mean((q - y) ** 2 for q, y in zip(qs, ys))


def logloss(qs, ys) -> float:
    return mean(-(y * math.log(clamp(q)) + (1 - y) * math.log(1 - clamp(q))) for q, y in zip(qs, ys))


def calibration(qs, ys, buckets: int = 10) -> list[tuple[str, int, float, float]]:
    """(bucket, n, mean forecast, observed frequency) for each non-empty bucket."""
    rows = []
    for b in range(buckets):
        lo, hi = b / buckets, (b + 1) / buckets
        pairs = [(q, y) for q, y in zip(qs, ys) if lo <= q < hi or (b == buckets - 1 and q == 1.0)]
        if pairs:
            rows.append((f"{lo:.0%}-{hi:.0%}", len(pairs), mean(q for q, _ in pairs), mean(y for _, y in pairs)))
    return rows


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gauss-Jordan with partial pivoting; tiny systems only."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[piv][c]) < 1e-12:
            raise ValueError("singular system")
        m[c], m[piv] = m[piv], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def _inverse(a: list[list[float]]) -> list[list[float]]:
    n = len(a)
    cols = [_solve(a, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)]
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def logistic(xs: list[list[float]], ys: list[float], iters: int = 50) -> tuple[list[float], list[float]]:
    """Logistic regression by Newton-Raphson, an intercept added: (coefficients, standard errors)."""
    rows = [[1.0] + list(x) for x in xs]
    k = len(rows[0])
    beta = [0.0] * k
    for _ in range(iters):
        grad = [0.0] * k
        hess = [[0.0] * k for _ in range(k)]
        for x, y in zip(rows, ys):
            z = max(-30.0, min(30.0, sum(b * v for b, v in zip(beta, x))))
            p = 1 / (1 + math.exp(-z))
            w = p * (1 - p)
            for i in range(k):
                grad[i] += (y - p) * x[i]
                for j in range(k):
                    hess[i][j] += w * x[i] * x[j]
        step = _solve(hess, grad)
        beta = [b + s for b, s in zip(beta, step)]
        if max(abs(s) for s in step) < 1e-10:
            break
    cov = _inverse(hess)
    return beta, [math.sqrt(max(cov[i][i], 0.0)) for i in range(k)]


def blend_test(q_blind, p_market, ys) -> dict:
    """Outcomes regressed on our log-odds and the market's. A positive weight on ours with a small one-sided p
    means our number carries information the price lacks (the real test). Coin-flip resolutions are left out."""
    data = [(q, p, y) for q, p, y in zip(q_blind, p_market, ys) if y in (0, 1)]
    if len(data) < 10:
        return {"n": len(data), "ok": False, "why": "fewer than 10 resolved forecasts"}
    try:
        beta, se = logistic([[logit(q), logit(p)] for q, p, _ in data], [y for _, _, y in data])
    except ValueError:
        return {"n": len(data), "ok": False, "why": "the fit is singular (too little variety yet)"}
    z = beta[1] / se[1] if se[1] > 0 else 0.0
    return {"n": len(data), "ok": True, "w_ours": beta[1], "se": se[1], "w_market": beta[2],
            "p_one_sided": 0.5 * math.erfc(z / math.sqrt(2)), "w_share": beta[1] / (beta[1] + beta[2])
            if beta[1] + beta[2] else float("nan")}


def clv(trades: list[tuple[float, float]]) -> dict:
    """Closing-line value: (entry basis, closing mid) per trade, both on the side we bought."""
    gains = [close - entry for entry, close in trades]
    if not gains:
        return {"n": 0}
    m = mean(gains)
    se = (math.sqrt(sum((g - m) ** 2 for g in gains) / (len(gains) - 1)) / math.sqrt(len(gains))
          if len(gains) > 1 else float("nan"))
    return {"n": len(gains), "mean": m, "se": se, "t": m / se if se and se == se and se > 0 else float("nan")}


def baseline(markets: list[dict], outcomes: dict, stake: float = 2.0, band: tuple = (0.05, 0.15)) -> dict:
    """The dumb baseline: buy NO as a taker on every long shot (YES mid inside `band`) the scans saw in our lanes,
    `stake` dollars each, once per market, held to resolution. `markets` are sealed snapshot entries."""
    seen, pnl, n, open_ = set(), 0.0, 0, 0
    for m in markets:
        mid, mid_id = m.get("mid"), str(m.get("id"))
        if mid_id in seen or mid is None or not band[0] <= mid <= band[1] or m.get("bid") is None:
            continue
        seen.add(mid_id)
        price = 1 - m["bid"]                                   # NO ask
        unit = price + taker_fee(price, m.get("fee_rate", 0.0), m.get("fee_exp", 1.0))
        y = outcomes.get(mid_id)
        if y is None:
            open_ += 1
            continue
        shares = stake / unit
        pnl += shares * (1 - y) - stake
        n += 1
    return {"bets": n, "open": open_, "pnl": pnl, "staked": n * stake}


def summary(forecasts: list[dict], outcomes: dict) -> dict:
    """The forecast scorecard over resolved markets: each market's latest forecast before it resolved."""
    latest: dict = {}
    for f in forecasts:
        if str(f.get("market")) in outcomes:
            latest[str(f["market"])] = f
    rows = list(latest.values())
    ys = [outcomes[str(r["market"])] for r in rows]
    out = {"resolved": len(rows)}
    if not rows:
        return out
    for key in ("q_blind", "q_informed", "q_blend", "p_mid"):
        pairs = [(r[key], y) for r, y in zip(rows, ys) if r.get(key) is not None]
        if pairs:
            out[key] = {"n": len(pairs), "brier": brier(*zip(*pairs)), "logloss": logloss(*zip(*pairs))}
    if "q_blind" in out and "p_mid" in out:
        out["skill_vs_market"] = 1 - out["q_blind"]["brier"] / out["p_mid"]["brier"] if out["p_mid"]["brier"] else 0
    seats: dict = {}
    for r, y in zip(rows, ys):
        for seat, q in (r.get("seats") or {}).items():
            seats.setdefault(seat, []).append((q, y))
    out["seats"] = {s: {"n": len(v), "brier": brier(*zip(*v))} for s, v in seats.items()}
    lanes: dict = {}
    for r, y in zip(rows, ys):
        if r.get("q_blind") is not None and r.get("p_mid") is not None:
            lanes.setdefault(r.get("lane", "?"), []).append((r["q_blind"], r["p_mid"], y))
    out["lanes"] = {lane: {"n": len(v), "brier_ours": brier([a for a, _, _ in v], [c for _, _, c in v]),
                           "brier_market": brier([b for _, b, _ in v], [c for _, _, c in v])}
                    for lane, v in lanes.items()}
    vias: dict = {}                       # how the market reached the agenda: scout, busiest, deadline favourite, ...
    for r, y in zip(rows, ys):
        if r.get("q_blind") is not None and r.get("p_mid") is not None and r.get("via"):
            vias.setdefault(r["via"], []).append((r["q_blind"], r["p_mid"], y))
    out["vias"] = {via: {"n": len(v), "brier_ours": brier([a for a, _, _ in v], [c for _, _, c in v]),
                         "brier_market": brier([b for _, b, _ in v], [c for _, _, c in v])}
                   for via, v in vias.items()}
    leans: dict = {}     # Dec 5: 24 of 29 blind edges leaned No. Skill, or a blind room's status-quo bias? Score apart.
    for r, y in zip(rows, ys):
        if r.get("q_blind") is not None and r.get("p_mid") is not None and r["q_blind"] != r["p_mid"]:
            leans.setdefault("No" if r["q_blind"] < r["p_mid"] else "Yes", []).append((r["q_blind"], r["p_mid"], y))
    out["leans"] = {k: {"n": len(v), "brier_ours": brier([a for a, _, _ in v], [c for _, _, c in v]),
                        "brier_market": brier([b for _, b, _ in v], [c for _, _, c in v])}
                    for k, v in leans.items()}
    with_both = [(r["q_blind"], r["p_mid"], y) for r, y in zip(rows, ys)
                 if r.get("q_blind") is not None and r.get("p_mid") is not None]
    out["blend_test"] = blend_test(*zip(*with_both)) if with_both else {"n": 0, "ok": False}
    blind = [(r["q_blind"], y) for r, y in zip(rows, ys) if r.get("q_blind") is not None]
    out["calibration"] = calibration(*zip(*blind)) if blind else []
    return out
