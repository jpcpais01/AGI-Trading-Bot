"""The book as one portfolio: what we really own, and how much more risk it can take.

A desk with 3 positions that are all "long AI hardware" owns one bet three times. This module looks through the
tickers to the bets: cluster (desk/core.py CLUSTER), beta to XYZ100, pairwise correlation, and the dollars lost if
every stop fills. The firm uses it to fill the risk budget with DIFFERENT bets instead of leaving it idle or
stacking the same one.

Risk budget (judgement, inside the hard caps; prompts/council.md):
  CLUSTER_MAX_PCT   one bet (cluster, or |corr| >= 0.7) carries at most the per-trade cap, however many tickers
  BOOK_TARGET_PCT   a normal book with several qualifying, different bets runs this much at its stops (the
                    upper end is the hard book cap, core.MAX_BOOK_RISK_PCT)
"""
from __future__ import annotations

from . import core as K
from . import scout as S

CLUSTER_MAX_PCT = K.MAX_RISK_PCT
SAME_BET_CORR = 0.7
BOOK_TARGET_PCT = (5.0, K.MAX_BOOK_RISK_PCT)


def legs(acct: K.Account, pending: list) -> list:
    """Every open position and resting entry: coin, side sign, notional, $ lost if its stop fills (from now)."""
    rows = {t["coin"]: t for t in K.trades() if t["status"] == "open"}
    out = []
    for p in acct.positions:
        sz, val = float(p["szi"]), abs(float(p["positionValue"]))
        live = [float(o["triggerPx"]) for o in K.live_stops(acct.orders, p["coin"])]
        st = (max(live) if sz > 0 else min(live)) if live else rows.get(p["coin"], {}).get("stop")
        mark = val / abs(sz)
        risk = abs(sz) * K.per_unit_loss(mark, st) if st and (sz > 0 and st < mark or sz < 0 and st > mark) else 0.0
        out.append({"coin": p["coin"], "sign": 1 if sz > 0 else -1, "notional": val, "risk": risk, "kind": "open"})
    for r in pending:
        out.append({"coin": r["coin"], "sign": 1 if r["side"] == "long" else -1, "notional": float(r.get("notional") or 0),
                    "risk": float(r.get("risk_usd") or 0), "kind": "pending"})
    for x in out:
        x["cluster"] = K.CLUSTER_OF.get(x["coin"].split(":")[1], "other")
    return out


def returns(coins: set) -> dict:
    return {c: S.hourly_returns(K.candles(c, "1h", 10 * 24 + 1)) for c in coins | {K.BENCH}}


def view(acct: K.Account, pending: list, new: dict | None = None, rets: dict | None = None) -> dict:
    """Book with an optional candidate leg `new` ({coin, sign, notional, risk}). Returns numbers + text lines."""
    L = legs(acct, pending) + ([dict(new, kind="new", cluster=K.CLUSTER_OF.get(new["coin"].split(":")[1], "other"))]
                               if new else [])
    eq = acct.equity or 1.0
    rets = rets if rets is not None else returns({x["coin"] for x in L})
    for x in L:
        b, _ = S.beta_corr(rets.get(x["coin"], {}), rets[K.BENCH]) if x["coin"] != K.BENCH else (1.0, 1.0)
        x["beta"] = b if b == b else 1.0
    beta_x = sum(x["sign"] * x["notional"] * x["beta"] for x in L) / eq
    risk = sum(x["risk"] for x in L)
    by_cl: dict = {}
    for x in L:
        by_cl[x["cluster"]] = by_cl.get(x["cluster"], 0.0) + x["risk"]
    pairs = []
    for i, a in enumerate(L):
        for b in L[i + 1:]:
            _, c = S.beta_corr(rets.get(a["coin"], {}), rets.get(b["coin"], {}))
            if c == c:
                pairs.append((a["coin"], b["coin"], c * a["sign"] * b["sign"]))  # signed: long/short of correlated = hedge
    lines = [f"BOOK {len({x['coin'] for x in L})}/{K.MAX_POSITIONS} slots  risk at stops ${risk:.2f} = {risk / eq * 100:.1f}% "
             f"of equity (normal target {BOOK_TARGET_PCT[0]:g}-{BOOK_TARGET_PCT[1]:g}% when 2-3 different bets qualify)  "
             f"net index beta {beta_x:+.2f}x equity"]
    for x in L:
        lines.append(f"  {x['kind']:<7} {x['coin'][4:]:<7} {'long ' if x['sign'] > 0 else 'short'} ${x['notional']:7.2f} "
                     f"beta {x['beta']:+.2f}  risk ${x['risk']:.2f} ({x['risk'] / eq * 100:.1f}%)  [{x['cluster']}]")
    lines.append("  by bet: " + ", ".join(f"{k} {v / eq * 100:.1f}%" for k, v in sorted(by_cl.items(), key=lambda kv: -kv[1])))
    if pairs:
        lines.append("  co-movement (signed corr; >= +0.7 = same bet, <= -0.7 = a hedge): "
                     + ", ".join(f"{a[4:]}/{b[4:]} {c:+.2f}" for a, b, c in pairs))
    return {"legs": L, "risk": risk, "risk_pct": risk / eq * 100, "beta_x": beta_x, "by_cluster": by_cl,
            "pairs": pairs, "lines": lines}


def same_bet_risk(v: dict, coin: str) -> float:
    """$ risk in the same bet as `coin`: same-direction legs in its cluster, plus any leg whose SIGNED correlation with
    it is >= SAME_BET_CORR (long A + short B, with A and B moving together, is a pair: a hedge, not the same bet;
    long A + short B with B moving against A is the same bet twice)."""
    me = next(x for x in v["legs"] if x["coin"] == coin and x["kind"] == "new")
    linked = {b if a == coin else a for a, b, c in v["pairs"] if coin in (a, b) and c >= SAME_BET_CORR}
    hedged = {b if a == coin else a for a, b, c in v["pairs"] if coin in (a, b) and c <= -SAME_BET_CORR}
    return sum(x["risk"] for x in v["legs"] if x["coin"] not in hedged and (
        x["coin"] in linked or x is me or (x["cluster"] == me["cluster"] and x["sign"] == me["sign"])))
