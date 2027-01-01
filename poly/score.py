"""The scorecard (design section 10): forecasts and money scored apart, against the market and a dumb baseline.

Win condition, set before the first council: after 8 weeks and at least 100 resolved forecasts, (1) P&L after fees
is positive and beats the dumb baseline, (2) average closing-line value is at least two standard errors above zero,
(3) the blend test gives our log-odds a positive weight with p below 0.1. Pure Python: no numpy on the desk.
"""
from __future__ import annotations

import math
import time
from statistics import mean

from . import scan as S
from .book import blend, clamp, logit, taker_fee
from .ledger import filled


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


def deadline(r: dict) -> float | None:
    """A forecast's deadline: the due date the scan recorded with it, else the one the scan's rule gives from its
    scheduled end and its question's own date ("by December 31"), as of the forecast's time. None when unknown."""
    if r.get("due"):
        t = S._time(str(r["due"]))
        if t is not None:
            return t
    at = S._time(str(r.get("ts") or "")) or time.time()
    return S.due({"endDate": r.get("end"), "question": r.get("question")}, now=at)


def matured(r: dict, now: float) -> bool:
    """Whether a resolved forecast counts in the calibration record yet: its deadline has passed (unknown: it counts).
    A by-date market settles Yes the day the thing happens but No only at its deadline, so a record read before the
    deadlines counts the Yes outcomes early and the No outcomes late (Dec 13-14: on the first 25 resolved, the 0-10%
    bucket said 4% and 5 of 8 happened, while most of that bucket's No outcomes were still open until Dec 31; the
    Quant's brief read it as a lean of 43 points a call toward No). Held back until its deadline, an early Yes counts
    together with the No outcomes it was drawn from."""
    t = deadline(r)
    return t is None or t <= now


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


def summary(forecasts: list[dict], outcomes: dict, now: float | None = None) -> dict:
    """The forecast scorecard over resolved markets: each market's latest forecast before it resolved. The
    calibration buckets count only the matured ones (`matured`: the deadline has passed); `calibration_early` counts
    the rest, which wait for their deadlines."""
    latest: dict = {}
    for f in forecasts:
        if str(f.get("market")) in outcomes:
            latest[str(f["market"])] = f
    rows = list(latest.values())
    ys = [outcomes[str(r["market"])] for r in rows]
    out = {"resolved": len(rows)}
    if not rows:
        return out
    for key in ("q_first", "q_blind", "q_informed", "q_blend", "p_mid"):
        pairs = [(r[key], y) for r, y in zip(rows, ys) if r.get(key) is not None]
        if pairs:
            out[key] = {"n": len(pairs), "brier": brier(*zip(*pairs)), "logloss": logloss(*zip(*pairs))}
    if "q_blind" in out and "p_mid" in out:
        out["skill_vs_market"] = 1 - out["q_blind"]["brier"] / out["p_mid"]["brier"] if out["p_mid"]["brier"] else 0
    # Ours vs the crowd on the same markets, each scored on our last number for it: the blend we bet on when phase 2
    # sized it, else the informed number, else the blind one (Dec 6: the card printed "our Brier nan" because the one
    # resolved market never reached phase 2, so it had no blend).
    pairs = []
    for r, y in zip(rows, ys):
        ours = next((r[k] for k in ("q_blend", "q_informed", "q_blind") if r.get(k) is not None), None)
        if ours is not None and r.get("p_mid") is not None:
            pairs.append((ours, r["p_mid"], y))
    if pairs:
        qs, ps, ys2 = zip(*pairs)
        out["ours_vs_crowd"] = {"n": len(pairs), "ours": brier(qs, ys2), "crowd": brier(ps, ys2)}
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
    vias: dict = {}                       # how the market reached the agenda: held, funnel, settled (older: scout, ...)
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
    now = time.time() if now is None else now
    blind = [(r["q_blind"], y, matured(r, now)) for r, y in zip(rows, ys) if r.get("q_blind") is not None]
    ripe = [(q, y) for q, y, ok in blind if ok]
    early = [y for _, y, ok in blind if not ok]
    out["calibration"] = calibration(*zip(*ripe)) if ripe else []
    out["calibration_early"] = {"n": len(early), "yes": sum(1 for y in early if y >= 0.5)}
    both = [(r["q_blind"], r["p_mid"], y) for r, y in zip(rows, ys)
            if r.get("q_blind") is not None and r.get("p_mid") is not None and matured(r, now)]
    if both:                      # ours vs the crowd on the same matured markets: the early Yes outcomes left out
        out["matured"] = {"n": len(both), "brier_ours": brier([a for a, _, _ in both], [c for _, _, c in both]),
                          "brier_market": brier([b for _, b, _ in both], [c for _, _, c in both])}
    return out


# ---- by how sure we were (João, 2026-12-06: the 75% floor is judged on real results, not on a backtest) ----

SIDE_BANDS = (0.60, 0.75, 0.90)   # under 60%, 60-75%, 75-90%, 90%+: 75% is the bottom of the price band we buy


def band_of(p: float, edges: tuple = SIDE_BANDS) -> str:
    """The band of our number for a side: 'under 60%', '60-75%', '75-90%' or '90%+'."""
    if p < edges[0] - 1e-9:
        return f"under {edges[0] * 100:.0f}%"
    for lo, hi in zip(edges, edges[1:]):
        if p < hi - 1e-9:
            return f"{lo * 100:.0f}-{hi * 100:.0f}%"
    return f"{edges[-1] * 100:.0f}%+"


def band_order(edges: tuple = SIDE_BANDS) -> list[str]:
    return ([f"under {edges[0] * 100:.0f}%"] + [f"{lo * 100:.0f}-{hi * 100:.0f}%" for lo, hi in zip(edges, edges[1:])]
            + [f"{edges[-1] * 100:.0f}%+"])


def forecast_bands(forecasts: list[dict], outcomes: dict, edges: tuple = SIDE_BANDS) -> dict:
    """Every resolved forecast (each market's latest before it resolved), on the side our final number favours
    against the crowd's price, in the band of our number for that side. Our final number is the blend: recorded by
    `size` or `review`, else the informed (or blind) number blended with the price the council saw. Per band: how
    often the side happened against what we and the crowd said, each one's Brier, and $1 a call on our side at the
    crowd's price, before costs. Bets or not, so the bands under the floor keep being scored after it."""
    latest: dict = {}
    for f in forecasts:
        if str(f.get("market")) in outcomes:
            latest[str(f["market"])] = f
    rows: dict = {}
    for r in latest.values():
        y = outcomes[str(r["market"])]
        p = r.get("p_reveal") if r.get("p_reveal") is not None else r.get("p_mid")
        ours = r.get("q_informed") if r.get("q_informed") is not None else r.get("q_blind")
        if y not in (0.0, 1.0) or p is None or ours is None:
            continue                  # a 50/50 resolution says nothing about a side
        q = float(r["q_blend"]) if r.get("q_blend") is not None else blend(float(ours), float(p))
        p = float(p)
        if abs(q - p) < 1e-9:
            continue
        q_s, p_s, hit = (q, p, y) if q > p else (1 - q, 1 - p, 1 - y)
        rows.setdefault(band_of(q_s, edges), []).append((q_s, p_s, hit))
    return {b: {"n": len(v), "ours": mean(q for q, _, _ in v), "crowd": mean(p for _, p, _ in v),
                "happened": mean(h for _, _, h in v), "brier_ours": brier([q for q, _, _ in v], [h for _, _, h in v]),
                "brier_crowd": brier([p for _, p, _ in v], [h for _, _, h in v]),
                "paper": mean(h / max(p, 0.01) - 1 for _, p, h in v)}
            for b, v in rows.items()}


def bet_bands(tickets: list[dict], outcomes: dict, marks: dict | None = None, mode: str | None = None,
              edges: tuple = SIDE_BANDS) -> dict:
    """Our bets by how sure we were when we bought. A bet is a position (market and side) of one mode's filled
    tickets, in the band of its buys' share-weighted blend for that side (each BUY ticket's `q`); the crowd's number
    is the side's mid at those buys. Per band: the bets and the dollars in; the settled ones (resolved, or sold out)
    with their P&L after fees, and the resolved ones' wins against what we and the crowd expected; the open ones'
    closing-line value (the side's latest mark since the first buy, minus what we paid a share)."""
    pos: dict = {}
    for t in tickets:
        if mode is not None and (t.get("mode") or "paper") != mode:
            continue
        n = filled(t)
        if n <= 1e-9:
            continue
        p = pos.setdefault((str(t["market"]), t["side"]), {"bought": 0.0, "cost": 0.0, "sold": 0.0, "proceeds": 0.0,
                                                            "qw": 0.0, "mw": 0.0, "qn": 0.0, "ts": None})
        price, fee = float(t.get("fill_price") or t["price"]), float(t.get("fee") or 0.0)
        if t.get("action") == "BUY":
            p["bought"] += n
            p["cost"] += n * (price + fee)
            p["ts"] = min(p["ts"] or str(t.get("ts")), str(t.get("ts")))
            if t.get("q") is not None:
                p["qw"] += n * float(t["q"])
                p["mw"] += n * float(t["mid"] if t.get("mid") is not None else price)
                p["qn"] += n
        else:
            p["sold"] += n
            p["proceeds"] += n * (price - fee)
    out: dict = {}
    for (market, side), p in pos.items():
        if p["qn"] <= 0 or p["bought"] <= 0:
            continue                  # bought without a recorded number: no band
        q, crowd = p["qw"] / p["qn"], p["mw"] / p["qn"]
        b = out.setdefault(band_of(q, edges), {"bets": 0, "staked": 0.0, "settled": 0, "settled_staked": 0.0,
                                               "pnl": 0.0, "resolved": 0, "won": 0.0, "we_expected": 0.0,
                                               "crowd_expected": 0.0, "open": 0, "clv": []})
        b["bets"] += 1
        b["staked"] += p["cost"]
        y = outcomes.get(market)
        left = max(0.0, p["bought"] - p["sold"])
        if y is not None or left <= 1e-9:
            pay = (y if side == "YES" else 1 - y) if y is not None else 0.0
            b["settled"] += 1
            b["settled_staked"] += p["cost"]
            b["pnl"] += p["proceeds"] + left * pay - p["cost"]
            if y is not None and left > 1e-9:
                b["resolved"] += 1
                b["won"] += pay
                b["we_expected"] += q
                b["crowd_expected"] += crowd
            continue
        b["open"] += 1
        later = [mid for ts, mid in (marks or {}).get(market, []) if p["ts"] is None or str(ts) > p["ts"]]
        if later:
            b["clv"].append((later[-1] if side == "YES" else 1 - later[-1]) - p["cost"] / p["bought"])
    for b in out.values():
        clv = b.pop("clv")
        b["clv_n"], b["clv"] = len(clv), (mean(clv) if clv else None)
        b["pnl_per_dollar"] = b["pnl"] / b["settled_staked"] if b["settled_staked"] > 0 else None
    return out
