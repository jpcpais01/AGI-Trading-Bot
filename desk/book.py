"""The book as one portfolio: what we really own, and how much more risk it can take.

A desk with 3 positions that are all "long AI hardware" owns one bet three times. This module looks through the
tickers to the bets: cluster (desk/core.py CLUSTER), beta to XYZ100, pairwise correlation (daily returns, 90 days:
the horizon the portfolio holds for), the dollars lost if every stop fills, the net exposure against the band, the
book's own weekly volatility next to the index's, and the funding it pays or earns per week. The firm uses it to
fill the risk budget with DIFFERENT bets instead of leaving it idle or stacking the same one.

Two teams share the account (core.TEAMS): the portfolio team (half the equity, 1.3-2x of it, weeks) and the tactical
team (minutes to days, its own risk budget). Each is shown on its own line: exposure against its capital, risk at its
stops against its budget, slots, and its record.

Risk budget (judgement, inside the hard caps; prompts/council.md):
  CLUSTER_MAX_PCT   one bet (cluster, or |corr| >= 0.7) carries at most the per-trade cap inside a team, however
                    many tickers express it
"""
from __future__ import annotations

import math

from . import core as K
from . import scout as S

CLUSTER_MAX_PCT = K.MAX_RISK_PCT
SAME_BET_CORR = 0.7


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
        out.append({"coin": p["coin"], "sign": 1 if sz > 0 else -1, "notional": val, "risk": risk, "kind": "open",
                    "role": rows.get(p["coin"], {}).get("role"), "upnl": float(p.get("unrealizedPnl") or 0)})
    for r in pending:
        out.append({"coin": r["coin"], "sign": 1 if r["side"] == "long" else -1, "notional": float(r.get("notional") or 0),
                    "risk": float(r.get("risk_usd") or 0), "kind": "pending", "role": r.get("role")})
    for x in out:
        x["cluster"] = K.CLUSTER_OF.get(x["coin"].split(":")[1], "other")
    return out


def returns(coins: set) -> dict:
    """Daily log returns, 90 days (the holding horizon is weeks: hourly co-movement overstates what a stop sees)."""
    return {c: S.daily_returns(K.candles(c, "1d", 92)) for c in coins | {K.BENCH}}


def _weekly_vol(L: list, rets: dict, eq: float) -> tuple[float, float]:
    """(the book's weekly vol, XYZ100's weekly vol), as % of equity, from the daily covariance of the legs."""
    ts = sorted(set.intersection(*[set(rets.get(x["coin"], {})) for x in L] + [set(rets[K.BENCH])])) if L else []
    if len(ts) < 20:
        return float("nan"), float("nan")
    pnl = [sum(x["sign"] * x["notional"] / eq * rets[x["coin"]][t] for x in L) for t in ts]
    mean = sum(pnl) / len(pnl)
    sd_book = math.sqrt(sum((v - mean) ** 2 for v in pnl) / len(pnl))
    b = [rets[K.BENCH][t] for t in ts]
    mb = sum(b) / len(b)
    sd_b = math.sqrt(sum((v - mb) ** 2 for v in b) / len(b))
    return sd_book * math.sqrt(7) * 100, sd_b * math.sqrt(7) * 100


def team_lines(use: dict, eq: float, rows: list | None = None) -> list[str]:
    """One line per team from K.team_usage-shaped numbers: exposure vs its capital, risk at stops vs its budget,
    slots, open P&L and the closed-trade record."""
    rows = K.trades() if rows is None else rows
    eq = eq or 1.0
    out = []
    for team, T in K.TEAMS.items():
        u, rec = use[team], K.team_record(team, rows)
        cap = T["capital"] * eq
        record = (f"closed {rec['n']} ({rec['wins']} won, avg {rec['avg_r']:+.2f}R, net ${rec['net']:+.2f})"
                  if rec["n"] else "no closed trades yet")
        if team == "portfolio":
            lo, hi = T["band"]
            x = u["net"] / cap if cap else 0.0
            band = ("UNDER the band: the team stays >= 90% invested, so fill it or write the regime argument"
                    if x < lo - 1e-9 else ("OVER the band" if x > hi + 1e-9 else "in the band"))
            head = (f"PORTFOLIO team: net ${u['net']:+.2f} = {x:.2f}x of its ${cap:.2f} half ({band}, {lo:g}-{hi:g}x)"
                    f" · at its stops ${u['risk']:.2f} = {u['risk'] / eq * 100:.1f}% of NAV (cap {T['risk_pct']:g}%)")
        else:
            budget, why = K.tactical_budget_pct(rows)
            head = (f"TACTICAL team: at its stops ${u['risk']:.2f} = {u['risk'] / eq * 100:.1f}% of NAV (budget "
                    f"{budget:g}%: {why}) · gross ${u['gross']:.2f} = {u['gross'] / cap if cap else 0:.2f}x of its "
                    f"half (cap {T['max_x']:g}x)")
        out.append(f"  {head} · {u['n']}/{T['max_positions']} slots · open P&L ${u.get('upnl', 0.0):+.2f} · {record}")
    return out


def _usage_from_legs(L: list) -> dict:
    use = {t: {"n": 0, "gross": 0.0, "net": 0.0, "risk": 0.0, "upnl": 0.0} for t in K.TEAMS}
    for x in L:
        u = use.get(K.team_of(x.get("role")))
        if u is not None:
            u.update(n=u["n"] + 1, gross=u["gross"] + x["notional"], net=u["net"] + x["sign"] * x["notional"],
                     risk=u["risk"] + x["risk"], upnl=u["upnl"] + x.get("upnl", 0.0))
    return use


def view(acct: K.Account, pending: list, new: dict | None = None, rets: dict | None = None) -> dict:
    """Book with an optional candidate leg `new` ({coin, sign, notional, risk}). Returns numbers + text lines."""
    L = legs(acct, pending) + ([dict(new, kind="new", cluster=K.CLUSTER_OF.get(new["coin"].split(":")[1], "other"))]
                               if new else [])
    eq = acct.equity or 1.0
    rets = rets if rets is not None else returns({x["coin"] for x in L})
    for x in L:
        b, _ = S.beta_corr(rets.get(x["coin"], {}), rets[K.BENCH], min_n=30) if x["coin"] != K.BENCH else (1.0, 1.0)
        x["beta"] = b if b == b else 1.0
    beta_x = sum(x["sign"] * x["notional"] * x["beta"] for x in L) / eq
    risk = sum(x["risk"] for x in L)
    by_cl: dict = {}
    for x in L:
        by_cl[x["cluster"]] = by_cl.get(x["cluster"], 0.0) + x["risk"]
    pairs = []
    for i, a in enumerate(L):
        for b in L[i + 1:]:
            _, c = S.beta_corr(rets.get(a["coin"], {}), rets.get(b["coin"], {}), min_n=30)
            if c == c:
                pairs.append((a["coin"], b["coin"], c * a["sign"] * b["sign"]))  # signed: long/short of correlated = hedge
    net = sum(x["sign"] * x["notional"] for x in L) / eq
    gross = sum(x["notional"] for x in L) / eq
    try:
        fund = {n: float(m.get("funding") or 0) for n, m in K.markets().items()}
    except Exception:  # noqa: BLE001  advisory
        fund = {}
    carry = sum(-x["sign"] * x["notional"] * fund.get(x["coin"], 0.0) * 168 for x in L)  # $/week, + = we earn
    vol_b, vol_x = _weekly_vol(L, rets, eq)
    lines = [f"BOOK {len({x['coin'] for x in L})}/{K.MAX_POSITIONS} slots  net {net:+.2f}x of NAV  gross {gross:.2f}x  "
             f"net index beta {beta_x:+.2f}x",
             f"  risk at stops ${risk:.2f} = {risk / eq * 100:.1f}% of NAV (account cap {K.MAX_BOOK_RISK_PCT:g}%)  "
             + (f"weekly vol {vol_b:.1f}% of NAV vs XYZ100 {vol_x:.1f}%  " if vol_b == vol_b else "")
             + f"funding {carry:+.2f} $/week "
             f"({'we earn' if carry >= 0 else 'we pay'})"]
    lines += team_lines(_usage_from_legs(L), eq)
    for x in L:
        lines.append(f"  {x['kind']:<7} {x['coin'][4:]:<7} {'long ' if x['sign'] > 0 else 'short'} [{x.get('role') or '-'}] "
                     f"${x['notional']:7.2f} ({x['sign'] * x['notional'] / eq:+.2f}x)  beta {x['beta']:+.2f}  "
                     f"risk ${x['risk']:.2f} ({x['risk'] / eq * 100:.1f}%)  [{x['cluster']}]")
    lines.append("  by bet: " + ", ".join(f"{k} {v / eq * 100:.1f}%" for k, v in sorted(by_cl.items(), key=lambda kv: -kv[1])))
    if pairs:
        lines.append("  co-movement (signed daily corr; >= +0.7 = same bet, <= -0.7 = a hedge): "
                     + ", ".join(f"{a[4:]}/{b[4:]} {c:+.2f}" for a, b, c in pairs))
    return {"legs": L, "risk": risk, "risk_pct": risk / eq * 100, "beta_x": beta_x, "by_cluster": by_cl,
            "pairs": pairs, "lines": lines, "net": net, "gross": gross, "carry_wk": carry, "vol_w": vol_b}


def same_bet_risk(v: dict, coin: str) -> float:
    """$ risk in the same bet as `coin` inside its team: same-direction legs in its cluster, plus any leg whose SIGNED
    correlation with it is >= SAME_BET_CORR (long A + short B, with A and B moving together, is a pair: a hedge, not
    the same bet; long A + short B with B moving against A is the same bet twice). Each team diversifies its own book:
    a tactical trade in the index is not the portfolio's core bought twice for weeks."""
    me = next(x for x in v["legs"] if x["coin"] == coin and x["kind"] == "new")
    team = K.team_of(me.get("role"))
    linked = {b if a == coin else a for a, b, c in v["pairs"] if coin in (a, b) and c >= SAME_BET_CORR}
    hedged = {b if a == coin else a for a, b, c in v["pairs"] if coin in (a, b) and c <= -SAME_BET_CORR}
    return sum(x["risk"] for x in v["legs"] if x["coin"] not in hedged and K.team_of(x.get("role")) == team and (
        x["coin"] in linked or x is me or (x["cluster"] == me["cluster"] and x["sign"] == me["sign"])))
