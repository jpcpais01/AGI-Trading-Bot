"""The book as one portfolio: what we really own, and how much more risk it can take.

A desk with 3 positions that are all "long AI hardware" owns one bet three times. This module looks through the
tickers to the bets: cluster (desk/core.py CLUSTER), beta to the Nasdaq-100, pairwise correlation of what each name
does BEYOND the index (residual daily returns, a year of the underlying's closes where Yahoo has them: the perps have
only a few months), the dollars lost if every thesis stop fills, the core's disaster stops, the margin the book ties
up, the net exposure against the band, the ETF / stock mix, the book's own weekly volatility next to the index's, and
the funding it pays or earns per week. The firm uses it to fill the risk budget with DIFFERENT bets instead of leaving
it idle or stacking the same one.

One portfolio owns the whole account (João, 2026-12-04): net long 1.5-1.7x of NAV, 2-3 ETFs and 6-12 stocks, held for
weeks to months. The PORTFOLIO line shows the exposure against that band, the gross against its cap, the risk at the
thesis stops against the book cap, the disaster stops, the margin, the mix, the slots and the record.

Risk budget (judgement, inside the hard caps; prompts/council.md):
  CLUSTER_MAX_PCT   one bet (same cluster and direction, or residual corr >= SAME_BET_CORR) carries at most this % of
                    NAV at its stops, however many tickers express it. The core index is the book's beta, not a bet:
                    it never counts toward one (judging "same bet" on raw correlation made every tech name the core's
                    twin: audit of 2026-12-04).
"""
from __future__ import annotations

import math
import statistics

from . import core as K
from . import scout as S

CLUSTER_MAX_PCT = 8.0      # one bet at its stops, % of NAV (a theme can be two or three names of one story)
SAME_BET_CORR = 0.6        # signed correlation of residual daily returns (beyond the index) that makes two names one bet
MIN_CASH_BARS = 60         # a year of the underlying's closes is used when it has at least this many


def legs(acct: K.Account, pending: list) -> list:
    """Every open position and resting entry: coin, side sign, notional, $ lost if its stop fills (from now), whether
    that stop is a disaster stop, its effective leverage and kind."""
    rows = {t["coin"]: t for t in K.trades() if t["status"] == "open"}
    out = []
    for p in acct.positions:
        sz, val = float(p["szi"]), abs(float(p["positionValue"]))
        loss, dis = K.position_loss_usd(acct, p)
        if not K.live_stops(acct.orders, p["coin"]):  # no live stop: the journal's stop (status re-places it)
            st = rows.get(p["coin"], {}).get("stop")
            mark = val / abs(sz)
            loss = abs(sz) * K.per_unit_loss(mark, st) if st and (sz > 0 and st < mark or sz < 0 and st > mark) else 0.0
        out.append({"coin": p["coin"], "sign": 1 if sz > 0 else -1, "notional": val, "risk": loss, "disaster": dis,
                    "kind": "open", "role": rows.get(p["coin"], {}).get("role"), "upnl": float(p.get("unrealizedPnl") or 0),
                    "lev": K.lev_eff_of(p), "margin": K.margin_of(p)})
    for r in pending:
        nv = float(r.get("notional") or 0)
        lev = float(r.get("lev_eff") or r.get("leverage") or K.DEFAULT_LEVERAGE)
        out.append({"coin": r["coin"], "sign": 1 if r["side"] == "long" else -1, "notional": nv,
                    "risk": float(r.get("risk_usd") or 0), "disaster": bool(r.get("disaster")), "kind": "pending",
                    "role": r.get("role"), "lev": lev, "margin": nv / lev if lev else nv})
    for x in out:
        x["cluster"] = K.CLUSTER_OF.get(x["coin"].split(":")[1], "other")
        x["type"] = K.kind(x["coin"])
    return out


def _by_date(bars: list) -> dict:
    """{YYYY-MM-DD: log return} from bars with epoch-second (Yahoo) or epoch-ms (Hyperliquid) times."""
    import time as _t
    out = {}
    for i in range(1, len(bars)):
        a, b = bars[i - 1]["c"], bars[i]["c"]
        if a and b and a > 0:
            t = bars[i]["t"] / (1000 if bars[i]["t"] > 1e11 else 1)
            out[_t.strftime("%Y-%m-%d", _t.gmtime(t))] = math.log(b / a)
    return out


def returns(coins: set) -> dict:
    """Daily log returns by date, for each coin and the benchmark: {"cash": {coin: {date: r}}, "perp": {...}}.
    cash = the underlying's last year (Yahoo; trading days), perp = the perp's own 92 calendar days. A pair is judged
    on the cash series when both names have one, else on the perps' (the holding horizon is weeks: daily, not hourly)."""
    from concurrent.futures import ThreadPoolExecutor
    from . import brief
    names = sorted(coins | {K.BENCH})

    def one(c):
        try:
            cash = _by_date(brief.daily_cached(brief.yahoo_symbol(c), "1y"))
        except Exception:  # noqa: BLE001  the perp's own history always stands
            cash = {}
        try:
            perp = _by_date(K.candles(c, "1d", 92))
        except Exception:  # noqa: BLE001
            perp = {}
        return c, (cash if len(cash) >= MIN_CASH_BARS else {}), perp

    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(one, names))
    return {"cash": {c: a for c, a, _ in got if a}, "perp": {c: b for c, _, b in got}}


def _series(rets: dict, a: str, b: str) -> tuple[dict, dict, dict]:
    """(a's returns, b's returns, the benchmark's) from one source: cash when a, b and the index all have it."""
    cash = rets.get("cash", {})
    src = cash if a in cash and b in cash and K.BENCH in cash else rets.get("perp", {})
    return src.get(a, {}), src.get(b, {}), src.get(K.BENCH, {})


def _residual(x: dict, bench: dict) -> dict:
    """What a name did beyond its beta to the index, day by day."""
    beta, _ = S.beta_corr(x, bench, min_n=30)
    if beta != beta:
        return {}
    res = {t: x[t] - beta * bench[t] for t in x if t in bench}
    vx = statistics.pvariance([x[t] for t in res]) if len(res) > 1 else 0.0
    # a name that is only the index (times its beta) has no story of its own: nothing to correlate beyond the index
    return res if vx > 0 and statistics.pvariance(list(res.values())) > 1e-9 * vx else {}


def pair_corr(rets: dict, a: str, b: str) -> tuple[float, float]:
    """(raw daily correlation, residual correlation beyond the index) of two names; NaN when the history is short."""
    ra, rb, bench = _series(rets, a, b)
    _, raw = S.beta_corr(ra, rb, min_n=30)
    if a == K.BENCH or b == K.BENCH:
        return raw, float("nan")
    _, res = S.beta_corr(_residual(ra, bench), _residual(rb, bench), min_n=30)
    return raw, res


def _beta(rets: dict, c: str) -> float:
    if c == K.BENCH:
        return 1.0
    x, _, bench = _series(rets, c, c)
    b, _ = S.beta_corr(x, bench, min_n=30)
    return b if b == b else 1.0


def _weekly_vol(L: list, rets: dict, eq: float) -> tuple[float, float]:
    """(the book's weekly vol, the index's weekly vol), as % of equity, from the daily covariance of the legs (the perps'
    calendar days: the book is held 24/7)."""
    perp = rets.get("perp", {})
    ts = sorted(set.intersection(*[set(perp.get(x["coin"], {})) for x in L] + [set(perp.get(K.BENCH, {}))])) if L else []
    if len(ts) < 20:
        return float("nan"), float("nan")
    pnl = [sum(x["sign"] * x["notional"] / eq * perp[x["coin"]][t] for x in L) for t in ts]
    mean = sum(pnl) / len(pnl)
    sd_book = math.sqrt(sum((v - mean) ** 2 for v in pnl) / len(pnl))
    b = [perp[K.BENCH][t] for t in ts]
    mb = sum(b) / len(b)
    sd_b = math.sqrt(sum((v - mb) ** 2 for v in b) / len(b))
    return sd_book * math.sqrt(7) * 100, sd_b * math.sqrt(7) * 100


def portfolio_line(use: dict, eq: float, rows: list | None = None) -> str:
    """The book in one line from K.usage-shaped numbers: net exposure vs the band, gross vs its cap, risk at the thesis
    stops vs the book cap, the core's disaster stops, margin, the ETF / stock mix, slots, open P&L and the record."""
    rows = K.trades() if rows is None else rows
    eq = eq or 1.0
    rec = K.record(rows)
    record = (f"closed {rec['n']} ({rec['wins']} won, avg {rec['avg_r']:+.2f}R, net ${rec['net']:+.2f})"
              if rec["n"] else "no closed trades yet")
    x = use["net"] / eq
    dis = (f" · disaster stops (core index) ${use['disaster']:.2f} = {use['disaster'] / eq * 100:.0f}% of NAV"
           if use.get("disaster") else "")
    mix = f" · {K.composition_state(use.get('etf', 0), use.get('stock', 0))}" if "etf" in use else ""
    margin = (f" · margin {use['margin'] / eq * 100:.0f}% of NAV (cap {K.MARGIN_MAX * 100:.0f}%)"
              if "margin" in use else "")
    return (f"  PORTFOLIO: net {x:+.2f}x of NAV ({K.band_state(x)}) · gross {use['gross'] / eq:.2f}x (cap "
            f"{K.MAX_GROSS_X:g}x) · at thesis stops ${use['risk']:.2f} = {use['risk'] / eq * 100:.1f}% of NAV (cap "
            f"{K.MAX_BOOK_RISK_PCT:g}%){dis}{margin}{mix} · {use['n']}/{K.MAX_POSITIONS} slots · open P&L "
            f"${use.get('upnl', 0.0):+.2f} · {record}")


def _usage_from_legs(L: list) -> dict:
    use = {"n": 0, "gross": 0.0, "net": 0.0, "risk": 0.0, "disaster": 0.0, "upnl": 0.0, "etf": 0, "stock": 0,
           "margin": 0.0}
    for x in L:
        use.update(n=use["n"] + 1, gross=use["gross"] + x["notional"], net=use["net"] + x["sign"] * x["notional"],
                   risk=use["risk"] + (0.0 if x.get("disaster") else x["risk"]),
                   disaster=use["disaster"] + (x["risk"] if x.get("disaster") else 0.0),
                   upnl=use["upnl"] + x.get("upnl", 0.0), margin=use["margin"] + x.get("margin", 0.0))
        use[x.get("type") or K.kind(x["coin"])] += 1
    return use


def view(acct: K.Account, pending: list, new: dict | None = None, rets: dict | None = None) -> dict:
    """Book with an optional candidate leg `new` ({coin, sign, notional, risk, disaster?, lev?, margin?}). Returns
    numbers + text lines."""
    L = legs(acct, pending)
    if new:
        L.append(dict(new, kind="new", cluster=K.CLUSTER_OF.get(new["coin"].split(":")[1], "other"),
                      type=K.kind(new["coin"])))
    eq = acct.equity or 1.0
    rets = rets if rets is not None else returns({x["coin"] for x in L})
    if "perp" not in rets and "cash" not in rets:  # a flat {coin: {t: r}} map: one source
        rets = {"cash": {}, "perp": rets}
    for x in L:
        x["beta"] = _beta(rets, x["coin"])
    beta_x = sum(x["sign"] * x["notional"] * x["beta"] for x in L) / eq
    risk = sum(x["risk"] for x in L if not x.get("disaster"))
    dis = sum(x["risk"] for x in L if x.get("disaster"))
    by_cl: dict = {}
    for x in L:
        if not x.get("disaster"):
            by_cl[x["cluster"]] = by_cl.get(x["cluster"], 0.0) + x["risk"]
    pairs = []
    for i, a in enumerate(L):
        for b in L[i + 1:]:
            raw, res = pair_corr(rets, a["coin"], b["coin"])
            s = a["sign"] * b["sign"]  # signed: long/short of correlated names = a hedge
            if raw == raw:
                pairs.append((a["coin"], b["coin"], raw * s, res * s if res == res else float("nan")))
    net = sum(x["sign"] * x["notional"] for x in L) / eq
    gross = sum(x["notional"] for x in L) / eq
    try:
        ms = K.markets()
        fund = {}
        for x in L:
            fa = K.funding_avg(x["coin"])
            fund[x["coin"]] = fa if fa is not None else float(ms.get(x["coin"], {}).get("funding") or 0)
    except Exception:  # noqa: BLE001  advisory
        fund = {}
    carry = sum(-x["sign"] * x["notional"] * fund.get(x["coin"], 0.0) * 168 for x in L)  # $/week, + = we earn
    vol_b, vol_x = _weekly_vol(L, rets, eq)
    use = _usage_from_legs(L)
    lines = [f"BOOK {len({x['coin'] for x in L})}/{K.MAX_POSITIONS} slots  net {net:+.2f}x of NAV  gross {gross:.2f}x  "
             f"net index beta {beta_x:+.2f}x  {K.composition_state(use['etf'], use['stock'])}",
             f"  risk at thesis stops ${risk:.2f} = {risk / eq * 100:.1f}% of NAV (cap {K.MAX_BOOK_RISK_PCT:g}%)  "
             + (f"disaster stops ${dis:.2f} = {dis / eq * 100:.0f}% of NAV (the core index, ~40%+ crash)  " if dis else "")
             + f"margin ${use['margin']:.2f} = {use['margin'] / eq * 100:.0f}% of NAV (cap {K.MARGIN_MAX * 100:.0f}%)",
             "  " + (f"weekly vol {vol_b:.1f}% of NAV vs XYZ100 {vol_x:.1f}%  " if vol_b == vol_b else "")
             + f"funding (7-day average) {carry:+.2f} $/week ({'we earn' if carry >= 0 else 'we pay'})"]
    lines.append(portfolio_line(use, eq))
    for x in L:
        stop = "disaster" if x.get("disaster") else "thesis"
        lines.append(f"  {x['kind']:<7} {x['coin'][4:]:<8} {'long ' if x['sign'] > 0 else 'short'} [{x.get('role') or '-'}"
                     f"/{x['type']}] ${x['notional']:7.2f} ({x['sign'] * x['notional'] / eq:+.2f}x)  beta "
                     f"{x['beta']:+.2f}  lev {x.get('lev') or 0:.1f}x  {stop} stop ${x['risk']:.2f} "
                     f"({x['risk'] / eq * 100:.1f}%)  [{x['cluster']}]")
    lines.append("  by bet (thesis stops): " + ", ".join(f"{k} {v / eq * 100:.1f}%"
                                                        for k, v in sorted(by_cl.items(), key=lambda kv: -kv[1])))
    if pairs:
        lines.append(f"  co-movement (signed daily corr, then beyond the index; residual >= +{SAME_BET_CORR} = same bet, "
                     f"<= -{SAME_BET_CORR} = a hedge): "
                     + ", ".join(f"{a[4:]}/{b[4:]} {c:+.2f}" + (f" ({r:+.2f})" if r == r else "")
                                 for a, b, c, r in pairs))
    return {"legs": L, "risk": risk, "risk_pct": risk / eq * 100, "disaster": dis, "beta_x": beta_x,
            "by_cluster": by_cl, "pairs": pairs, "lines": lines, "net": net, "gross": gross, "carry_wk": carry,
            "vol_w": vol_b, "margin": use["margin"]}


def same_bet_risk(v: dict, coin: str) -> float:
    """$ risk in the same bet as `coin`: same-direction legs in its cluster, plus any leg whose SIGNED residual
    correlation with it (beyond the index) is >= SAME_BET_CORR (long A + short B, with A and B moving together, is a
    pair: a hedge, not the same bet). The core index is the book's beta dial, not a bet: it is never counted, and a
    core index candidate is never refused as one."""
    me = next(x for x in v["legs"] if x["coin"] == coin and x["kind"] == "new")
    core = {x["coin"] for x in v["legs"] if x["coin"].split(":")[1] in K.CORE_COINS}
    if coin in core:
        return 0.0
    linked = {b if a == coin else a for a, b, _, r in v["pairs"] if coin in (a, b) and r == r and r >= SAME_BET_CORR}
    hedged = {b if a == coin else a for a, b, _, r in v["pairs"] if coin in (a, b) and r == r and r <= -SAME_BET_CORR}
    return sum(x["risk"] for x in v["legs"] if x["coin"] not in hedged and x["coin"] not in core and (
        x["coin"] in linked or x is me or (x["cluster"] == me["cluster"] and x["sign"] == me["sign"])))
