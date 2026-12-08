"""python -m desk <command>   (run `python -m desk -h`)"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
import time

from . import core as K


def _fmt(x, d=2):
    return f"{x:,.{d}f}"


# ------------------------------------------------------------------ sync journal with exchange reality
def sync(acct: K.Account) -> list[str]:
    """Close journal entries whose position no longer exists (stop/TP hit on exchange)."""
    rows, msgs = K.trades(), []
    live = {p["coin"] for p in acct.positions}
    changed = False
    for r in rows:  # paper trades: simulate stop / TP from candles since entry
        if r["status"] == "open" and r.get("mode") == "dry":
            cs = [x for x in K.candles(r["coin"], "5m", 2000) if x["t"] >= r["opened_ms"] - 300_000]
            long = r["side"] == "long"
            for x in cs:
                hit_sl = x["l"] <= r["stop"] if long else x["h"] >= r["stop"]
                hit_tp = r.get("tp") and (x["h"] >= r["tp"] if long else x["l"] <= r["tp"])
                if hit_sl or hit_tp:
                    px = r["stop"] if hit_sl else r["tp"]  # stop assumed first if both: conservative
                    sign = 1 if long else -1
                    pnl = sign * (px - r["entry"]) * r["size"] - (r["entry"] + px) * r["size"] * K.TAKER_FEE
                    r.update(status="closed", closed=K.now_iso(), exit_px=px, pnl_usd=round(pnl, 4),
                             exit_reason="paper " + ("stop" if hit_sl else "take-profit"))
                    msgs.append(f"SYNC: paper {r['coin']} {r['exit_reason']} pnl ${pnl:+.2f}")
                    changed = True
                    break
    for r in rows:
        if acct.paper:  # no account to read: a live row's position is unknown, never "closed"
            break
        if r["status"] == "open" and r.get("mode") == "live" and r["coin"] not in live:
            fl = K.fills_since(r["opened_ms"], r["coin"])
            closing = [f for f in fl if float(f.get("closedPnl", 0)) != 0 or f["dir"].startswith("Close")]
            pnl = sum(float(f["closedPnl"]) for f in fl) - sum(float(f["fee"]) for f in fl)
            exit_px = float(closing[-1]["px"]) if closing else None
            reason = "exchange stop/TP or liquidation"
            if exit_px and r.get("stop") and abs(exit_px - r["stop"]) / r["stop"] < 0.01:
                reason = "stop hit (exchange)"
            elif exit_px and r.get("tp") and abs(exit_px - r["tp"]) / r["tp"] < 0.01:
                reason = "take-profit hit (exchange)"
            r.update(status="closed", closed=K.now_iso(), exit_px=exit_px, pnl_usd=round(pnl, 4),
                     exit_reason=r.get("exit_reason") or reason)
            msgs.append(f"SYNC: {r['coin']} closed on exchange ({reason}) pnl ${pnl:+.2f}")
            changed = True
    if changed:
        K.write_trades(rows)
    return msgs


# ------------------------------------------------------------------ resting limit entries
def _pending(mode: str | None = None) -> list:
    mode = mode or ("live" if K.is_live() else "dry")
    return [r for r in K.trades() if r["status"] == "pending" and r.get("mode") == mode]


def _fill_row(r: dict, size: float, px: float, ms: int, how: str):
    r.update(status="open", size=size, entry=px, opened_ms=ms, opened=time.strftime("%Y-%m-%dT%H:%M:%SZ",
             time.gmtime(ms / 1000)), filled_from=how)


def reconcile_orders() -> list[str]:
    """Bring resting limit entries in the journal in line with the exchange: fills become open trades, cancelled or
    expired orders are closed out, and expired orders still resting are cancelled (live only)."""
    rows, msgs, changed = K.trades(), [], False
    now = int(time.time() * 1000)
    for r in rows:
        if r["status"] != "pending":
            continue
        if r.get("mode") == "dry":  # paper: filled if price traded through the limit before expiry
            end = min(now, r["expires_ms"])
            n = int((now - r["placed_ms"]) / 300_000) + 3
            cs = [x for x in K.candles(r["coin"], "5m", min(n, 4000)) if r["placed_ms"] <= x["t"] <= end]
            long = r["side"] == "long"
            hit = next((x for x in cs if (x["l"] <= r["limit"] if long else x["h"] >= r["limit"])), None)
            if hit:
                _fill_row(r, r["size"], r["limit"], hit["t"], "paper limit")
                msgs.append(f"ORDER: paper limit {r['coin']} {r['side']} filled @ {r['limit']}")
                changed = True
            elif now >= r["expires_ms"]:
                r.update(status="cancelled", closed=K.now_iso(), exit_reason="expired unfilled")
                msgs.append(f"ORDER: paper limit {r['coin']} expired unfilled")
                changed = True
            continue
        if not K.address():
            continue
        s = K.order_status(r["oid"])
        expired = now >= r["expires_ms"]
        if s["status"] == "unknownOid":  # never drop a tracked order on an unclear read; flag it instead
            msgs.append(f"ORDER: !! {r['coin']} oid {r['oid']} unknown to the exchange; check `desk orders`")
            continue
        if s["status"] == "open" and expired:
            if not K.is_live():
                msgs.append(f"ORDER: {r['coin']} #{r['id']} expired but desk not live: cannot cancel it")
                continue
            K.cancel_oid(r["coin"], r["oid"])
            s = K.order_status(r["oid"])
            if s["status"] == "open":
                msgs.append(f"ORDER: !! cancel of {r['coin']} oid {r['oid']} did not stick, retry `desk cancel`")
                continue
        if s["status"] == "open":
            if s["filled"] > 0:
                msgs.append(f"ORDER: {r['coin']} partially filled {s['filled']}/{s['orig']} (stop via ensure_stops)")
            continue
        if s["filled"] > 0:
            fl = K.oid_fills(r["oid"], r["placed_ms"])
            sz = sum(float(f["sz"]) for f in fl) or s["filled"]
            px = sum(float(f["sz"]) * float(f["px"]) for f in fl) / sz if fl else r["limit"]
            ms = min((int(f["time"]) for f in fl), default=now)
            _fill_row(r, sz, round(px, 6), ms, f"limit ({s['status']})")
            msgs.append(f"ORDER: {r['coin']} limit filled {sz} @ {px:.6g} ({s['status']})")
        else:
            why = "expired unfilled (cancelled by desk)" if expired else f"exchange status {s['status']}"
            r.update(status="cancelled", closed=K.now_iso(), exit_reason=r.get("exit_reason") or why)
            msgs.append(f"ORDER: {r['coin']} limit {why}")
        changed = True
    if changed:
        K.write_trades(rows)
    return msgs


def ensure_stops(acct: K.Account) -> list[str]:
    """Live safety net: any position whose stops do not cover it (e.g. a partially filled limit entry, whose attached
    stop only activates on a full fill) gets one now, from its journal row. A partly filled entry's resting remainder
    is cancelled first: half a fill is a position to protect, not an order to leave hanging. If price is already
    through the stop, the position is closed."""
    if not K.is_live():
        return []
    msgs = []
    orders = K.info({"type": "frontendOpenOrders", "user": K.address(), "dex": K.DEX})
    rows = K.trades()
    for p in acct.positions:
        c = p["coin"]
        if K.has_stop(orders, c, float(p["szi"])):
            continue
        for o in orders:
            if o["coin"] == c and not o.get("reduceOnly") and not o.get("isTrigger"):
                K.cancel_oid(c, o["oid"])
                msgs.append(f"PROTECT: cancelled the unfilled rest of {c} entry oid {o['oid']}")
        if any(m.startswith("PROTECT: cancelled") for m in msgs):
            msgs += reconcile_orders()  # the cancelled entry's filled part becomes an open journal row
            rows = K.trades()
        r = next((x for x in reversed(rows) if x["coin"] == c and x["status"] in ("open", "pending")
                  and x.get("mode") == "live"), None)
        if not r:
            msgs.append(f"!! {c} has NO exchange stop and no journal row: set one now with `desk stop`")
            continue
        try:
            K.move_stop(c, None, None, acct, r.get("tp"), r.get("stop"))
            msgs.append(f"PROTECT: {c} had no full exchange stop; placed stop {r['stop']} tp {r.get('tp')}")
        except K.RiskError as e:
            fill = K.close(c)
            if r["status"] == "open":
                _journal_close(c, f"stop already breached while unprotected ({e})", fill)
            msgs.append(f"PROTECT: {c} unprotected and {e}: closed at market")
    return msgs


def time_stops(acct: K.Account) -> list[str]:
    """Holding-period mandate: flag positions past their horizon or review date; close a theme held past the mandate's
    cap (core.MAX_HOLD_H, 26 weeks). The core index is the book's beta, not a trade: past the cap it is flagged for
    re-underwriting, never closed by the clock."""
    from . import odds
    msgs, now = [], time.time() * 1000
    live = {p["coin"] for p in acct.positions}
    for r in K.trades():
        if r["status"] != "open" or (r.get("mode") == "live" and r["coin"] not in live):
            continue
        held_h = (now - r["opened_ms"]) / 3.6e6
        try:
            hz = odds.parse_hours(r.get("horizon") or "")
        except ValueError:
            hz = None
        cap_h, cap = K.MAX_HOLD_H, K._dur(K.MAX_HOLD_H)
        why = f"time stop: the desk's {cap} holding cap (mandate)"
        if held_h >= cap_h and r.get("role") == "core":
            msgs.append(f"HORIZON: core {r['coin']} held {held_h / 24:.0f}d, past the {cap} cap for themes: re-underwrite "
                        f"the dial (`desk review`)")
        elif held_h >= cap_h:
            if r.get("mode") == "live" and K.is_live():
                fill = K.close(r["coin"])
                _journal_close(r["coin"], why, fill)
                msgs.append(f"TIME STOP: {r['coin']} held {held_h / 24:.1f}d, closed (the {cap} cap)")
            elif r.get("mode") == "dry":
                _journal_close(r["coin"], why, None)
                msgs.append(f"TIME STOP: paper {r['coin']} closed at {cap} (the cap)")
            else:
                msgs.append(f"!! {r['coin']} held {held_h / 24:.1f}d > the {cap} cap: close it (desk not live)")
        elif hz and held_h > hz:
            msgs.append(f"HORIZON: {r['coin']} held {held_h / 24:.1f}d > its {r['horizon']} horizon: re-underwrite it "
                        f"as if new (would we buy it here, today?) and record it (`desk review`), or exit")
        elif r.get("review_ms") and now >= r["review_ms"]:
            msgs.append(f"REVIEW DUE: {r['coin']} (review date {r.get('review')}): re-underwrite the thesis from scratch "
                        f"and record it (`desk review`)")
    return msgs


def enforce_kill(acct, st):
    if K.kill_switch(acct, st) and not st.get("killed"):
        st["killed"] = K.now_iso()
        K.save_state(st)
        if K.is_live():
            K.cancel_all_entries()
            for p in acct.positions:
                try:
                    _journal_close(p["coin"], "kill switch", K.close(p["coin"]))
                except RuntimeError as e:  # keep flattening the rest; the stops on a residual stay in place
                    print(f"!! kill switch: {e}")
        return "KILL SWITCH TRIPPED: NAV <= 60% of start. All positions flattened. Desk is locked."
    return None


def exposure(acct: K.Account) -> tuple[float, float]:
    """(gross, net) notional as multiples of equity: net counts shorts negative."""
    eq = acct.equity or 1
    gross = sum(abs(float(p["positionValue"])) for p in acct.positions)
    net = sum((1 if float(p["szi"]) > 0 else -1) * abs(float(p["positionValue"])) for p in acct.positions)
    return gross / eq, net / eq


def portfolio_line(acct: K.Account) -> str:
    from . import book as B
    return B.portfolio_line(K.usage(acct, _pending()), acct.equity)


def nav_line(acct: K.Account, st: dict) -> str:
    start = st.get("start_equity")
    if not start:
        return f"equity: ${_fmt(acct.equity)}   (not initialised: `desk init`)"
    nv, flows = K.nav(acct, st), K.flows_total(st)
    fl = f", net cash flows ${flows:+.2f} excluded" if flows else ""
    return (f"equity: ${_fmt(acct.equity)}   NAV {nv:.4f} ({(nv - 1) * 100:+.2f}% since {st.get('start_time', '?')[:10]}"
            f"{fl})   kill at: ${_fmt(K.kill_line_usd(st))} (NAV 0.60)")


def book_risk(acct: K.Account) -> str:
    """The whole account at its stops: what we lose from here if every thesis stop fills, the core's disaster stops,
    the exposure, the band, the margin and the mix."""
    u = K.usage(acct, [])
    eq = acct.equity or 1
    gross, net = exposure(acct)
    dis = (f"; the core's disaster stops ${_fmt(u['disaster'])} ({u['disaster'] / eq * 100:.0f}% of NAV, an index crash "
           f"of ~40%+)" if u["disaster"] else "")
    return "\n".join([f"book: net {net:+.2f}x of NAV, gross ${_fmt(gross * eq)} ({gross:.2f}x); loss if every thesis "
                      f"stop fills from here ${_fmt(u['risk'])} ({u['risk'] / eq * 100:.1f}% of NAV, cap "
                      f"{K.MAX_BOOK_RISK_PCT:g}%){dis}", portfolio_line(acct)])


# ------------------------------------------------------------------ commands
def cmd_status(a):
    st = K.load_state()
    for m in reconcile_orders():
        print(m)
    acct = K.account()
    for m in K.sync_flows(acct, st):
        print(m)
    for m in sync(acct):
        print(m)
    k = enforce_kill(acct, st)
    if k:
        print(k)
        acct = K.account()
    for m in ensure_stops(acct):
        print(m)
    tmsgs = time_stops(acct)
    for m in tmsgs:
        print(m)
    if any(m.startswith("TIME STOP") for m in tmsgs):
        acct = K.account()
    start = st.get("start_equity")
    mode = "LIVE" if K.is_live() else ("DRY-RUN (reading real account)" if not acct.paper else "DRY-RUN (paper, no account)")
    print(f"mode: {mode}   time: {K.now_iso()}")
    if K.paused(st):
        pz = K.paused(st)
        print(f"!! PAUSED since {pz.get('since')}: {pz.get('reason')}. A scheduled session stops here; nothing adds "
              f"risk until `desk resume` (João's call). Stops, trims and closes still work.")
    print(nav_line(acct, st))
    if st.get("killed"):
        print(f"!! DESK LOCKED by kill switch at {st['killed']}")
    print(book_risk(acct))
    from . import session
    owned = K.desk_coins()
    print(session.agenda(held=any(p["coin"] in owned for p in acct.positions) or bool(_pending())))
    if start:
        dd, step = K.ladder_step(acct, st)
        print(f"drawdown of NAV from its peak {K.peak_nav(acct, st):.4f}: {dd * 100:.1f}%  ladder: "
              + {None: "normal", "half": "RISK HALVED (<= -15%): cut every holding to half", "core":
                 "CORE ONLY (<= -25%): close everything but the core index"}[step])
    print(f"positions ({len(acct.positions)}/{K.MAX_POSITIONS}):")
    for p in acct.positions:
        w = (1 if float(p["szi"]) > 0 else -1) * abs(float(p["positionValue"])) / (acct.equity or 1)
        print(f"  {p['coin']:<12} sz {p['szi']:>10}  entry {p['entryPx']:>10}  value ${_fmt(float(p['positionValue']))}"
              f" ({w:+.2f}x)  uPnL ${float(p['unrealizedPnl']):+.2f}  lev {K.lev_eff_of(p):.2f}x effective "
              f"({p['leverage']['value']}x {p['leverage']['type']} setting)  liq {p.get('liquidationPx')}  "
              f"[{owned.get(p['coin']) or 'MANUAL'}/{K.kind(p['coin'])}]")
        if not owned.get(p["coin"]):
            print(f"!! {p['coin']} is not the desk's (no open journal row: opened by hand or outside the desk). It "
                  f"counts against the account caps and blocks the coin, but the desk does not own or manage it. "
                  f"Leave it to João unless he hands it over.")
    print("open orders:")
    for o in acct.orders:
        kind = o.get("orderType")
        print(f"  {o['coin']:<12} {o['side']} {o['sz']} {kind} trigger {o.get('triggerPx')} limit {o['limitPx']}"
              f"{' reduceOnly' if o.get('reduceOnly') else ''}")
    opens = [t for t in K.trades() if t["status"] == "open"]
    if opens:
        print("journal open trades:")
        for t in opens:
            print(f"  #{t['id']} {t['coin']} {t['side']} {t.get('role', '')} weight {t.get('weight') or '-'} stop "
                  f"{t['stop']} tp {t.get('tp')} horizon "
                  f"{t.get('horizon')} review {t.get('review', '-')} [{t['mode']}] :: {t['thesis'][:90]}")
    _print_pending()


def _print_pending():
    pend = [t for t in K.trades() if t["status"] == "pending"]
    if not pend:
        return
    now = time.time() * 1000
    print("resting limit entries (journal):")
    for t in pend:
        left = (t["expires_ms"] - now) / 3.6e6
        print(f"  #{t['id']} {t['coin']} {t['side']} {t['size']} @ {t['limit']}  stop {t['stop']} tp {t.get('tp')}  "
              f"oid {t.get('oid')}  expires {t['expires']} ({left:+.1f}h){'  EXPIRED' if left <= 0 else ''} "
              f"[{t['mode']}] :: {t['thesis'][:80]}")


def cmd_markets(a):
    ms = K.markets()
    rows = []
    for name, m in ms.items():
        base = name.split(":")[1]
        if a.all is False and base not in K.ALLOWED:
            continue
        px, prev = float(m["markPx"]), float(m["prevDayPx"] or m["markPx"])
        imp = m.get("impactPxs") or [px, px]
        spr = (float(imp[1]) - float(imp[0])) / px * 1e4 if imp and imp[0] else float("nan")
        rows.append((name, float(m["dayNtlVlm"]) / 1e6, (px / prev - 1) * 100, px, m["maxLeverage"],
                     float(m["funding"]) * 1e4, spr, float(m["openInterest"]) * px / 1e6))
    rows.sort(key=lambda r: -r[1])
    print(f"{'coin':<14}{'vol24h$M':>9}{'chg%':>8}{'px':>11}{'maxLev':>7}{'fund bp/h':>10}{'impSpr bp':>10}{'OI$M':>8}")
    for r in rows[: a.top]:
        print(f"{r[0]:<14}{r[1]:>9.1f}{r[2]:>+8.2f}{r[3]:>11.4g}{r[4]:>7}{r[5]:>10.3f}{r[6]:>10.1f}{r[7]:>8.1f}")


def cmd_quote(a):
    for s in a.coins:
        c = K.coin(s)
        m = K.markets()[c]
        bid, ask, mid, spr = K.book(c)
        prev = float(m["prevDayPx"] or mid)
        print(f"{c}: bid {bid} ask {ask} spread {spr:.2f}bp | mark {m['markPx']} oracle {m['oraclePx']} | "
              f"24h {(mid / prev - 1) * 100:+.2f}% vol ${float(m['dayNtlVlm']) / 1e6:.1f}M | "
              f"funding {float(m['funding']) * 1e4:.3f}bp/h | maxLev {m['maxLeverage']}")


def _stats(cs):
    rets = [math.log(cs[i]["c"] / cs[i - 1]["c"]) for i in range(1, len(cs))]
    trs = [max(c["h"], p["c"]) - min(c["l"], p["c"]) for p, c in zip(cs, cs[1:])]
    return rets, trs


def cmd_candles(a):
    c = K.coin(a.coin)
    cs = K.candles(c, a.interval, a.n)
    if not cs:
        print("no candles")
        return
    rets, trs = _stats(cs)
    sd = statistics.pstdev(rets) if len(rets) > 1 else 0
    atr14 = sum(trs[-14:]) / max(1, len(trs[-14:]))
    hi, lo = max(x["h"] for x in cs), min(x["l"] for x in cs)
    last = cs[-1]["c"]
    print(f"{c} {a.interval} x{len(cs)}  last {last}  range {lo}-{hi}  ATR14 {atr14:.4g} ({atr14 / last * 100:.2f}%)"
          f"  sd/bar {sd * 100:.3f}%  chg {(last / cs[0]['o'] - 1) * 100:+.2f}%")
    for x in cs[-a.show:]:
        print(f"  {time.strftime('%m-%d %H:%M', time.gmtime(x['t'] / 1000))}  o {x['o']:<10g} h {x['h']:<10g} "
              f"l {x['l']:<10g} c {x['c']:<10g} v {x['v']:g}")


def _plan(a, acct, st, entry_px=None):
    """Shared by open and limit: risk engine, then the two judgement gates (each can be overridden with a written
    reason, which is journaled): a TP that pays less than the risk, and a stop the horizon's noise takes."""
    from . import odds
    try:
        hz = odds.parse_hours(a.horizon)
    except ValueError as e:
        sys.exit(f"REJECTED: {e} (the horizon sizes funding and the stop's noise odds: 2w..26w, e.g. 6w)")
    try:
        p = K.plan_trade(a.coin, a.side, a.stop, a.tp, a.risk_pct, a.lev, a.notional, acct, st, entry_px=entry_px,
                         pending=_pending(), horizon_h=hz, weight=getattr(a, "weight", None),
                         role=getattr(a, "role", None))
    except K.RiskError as e:
        sys.exit(f"REJECTED by risk engine: {e}")
    rr = abs(p.tp - p.entry) / abs(p.entry - p.stop) if p.tp else None
    if rr is not None and rr < 1 and not a.low_rr:
        sys.exit(f"REJECTED: TP {p.tp} pays {rr:.2f}R, less than the risk to the stop. Move the TP out (>=1R, ideally"
                 f" 2R), drop it and manage with a trailing stop, or argue it: --low-rr \"<why>\".")
    if p.odds is None:
        print("ODDS: unavailable (candle read failed); noise gate skipped")
    else:
        print(odds.describe(p.odds))
        if p.odds["p_stop"] >= odds.NOISE_REFUSE and not a.noise_ok:
            sys.exit(f"REJECTED: noise alone touches this stop {p.odds['p_stop'] * 100:.0f}% of the time within the "
                     f"{a.horizon} horizon (stop = {p.odds['stop_sd']:.2f} sd). Widen it beyond the liquidity and size "
                     f"down, shorten the horizon, or argue it: --noise-ok \"<why>\".")
    if p.funding_cost > 0.005:
        print(f"FUNDING: we pay ~${p.funding_cost:.2f} over {K._dur(min(hz, K.FUNDING_RISK_MAX_H))} at today's rate "
              f"(included in the risk; the check charges at most {K._dur(K.FUNDING_RISK_MAX_H)}: carry is re-judged at "
              f"every review)")
    top = (f"; {p.leverage}x setting + margin added after the fill" if p.lev_eff < p.leverage - 1e-9 else "")
    print(f"LEVERAGE {p.lev_eff:g}x effective{top}: margin ${p.margin:.2f}, liquidation ~{p.liq_px:.6g}; the stop "
          f"{p.stop} sits {abs(p.entry - p.stop) / abs(p.entry - p.liq_px) * 100:.0f}% of the way there (at most "
          f"{K.LIQ_STOP_FRAC * 100:.0f}%)")
    if p.disaster:
        print(f"DISASTER STOP on the core index: ${p.risk_usd:.2f} ({p.risk_pct:.1f}% of NAV) if it fills, outside the "
              f"{K.MAX_RISK_PCT:g}% and {K.MAX_BOOK_RISK_PCT:g}% caps; the core indices stay <= {K.MAX_CORE_X:g}x of NAV, "
              f"and the drawdown ladder (-15% / -25%) and the kill switch (-40%) act long before it")
    if p.liq:
        q = p.liq
        print(f"LIQUIDITY: spread {q['spread_bp']:.1f}bp, in+out at this size {q['roundtrip_bp']:.1f}bp, "
              f"stop slippage budget {q['stop_slip'] * 1e4:.0f}bp")
    from . import book as B
    try:
        v = B.view(acct, _pending(), {"coin": p.coin, "sign": 1 if p.is_long else -1, "notional": p.notional,
                                      "risk": p.risk_usd, "role": getattr(a, "role", None), "disaster": p.disaster,
                                      "lev": p.lev_eff, "margin": p.margin})
    except Exception as e:  # noqa: BLE001  the book view is advisory except for the same-bet gate below
        print(f"BOOK AFTER: unavailable ({type(e).__name__})")
        return p, rr
    print("BOOK AFTER this order:\n" + "\n".join(v["lines"]))
    same = B.same_bet_risk(v, p.coin)
    if same > acct.equity * B.CLUSTER_MAX_PCT / 100 + 1e-9 and not a.same_bet:
        sys.exit(f"REJECTED: this is the same bet as risk the book already has on (same cluster and direction, or "
                 f"correlation beyond the index >= {B.SAME_BET_CORR}): "
                 f"${same:.2f} = {same / acct.equity * 100:.1f}% of equity > {B.CLUSTER_MAX_PCT:g}% for one bet. "
                 f"Size it down, trade a different bet, hedge it, or argue it: --same-bet \"<why>\".")
    return p, rr


def _audit(a, p) -> dict:
    """What the journal keeps about the decision's arithmetic and any override."""
    o = p.odds or {}
    return {"p_stop_noise": round(o["p_stop"], 3) if o else None,
            "breakeven_winrate": round(o["breakeven"], 3) if o.get("breakeven") is not None else None,
            "low_rr_reason": a.low_rr or None, "noise_ok_reason": a.noise_ok or None,
            "same_bet_reason": getattr(a, "same_bet", "") or None,
            "stop_slip_bp": round(p.liq["stop_slip"] * 1e4, 1) if p.liq else None,
            "lev_eff": p.lev_eff, "margin": round(p.margin, 4), "disaster": p.disaster, "kind": p.kind,
            "stop_kind": p.stop_kind}


def when_ms(s: str) -> int:
    """'3d' | '2w' | ISO date or time (UTC) -> epoch ms."""
    from . import odds
    try:
        return int(time.time() * 1000 + odds.parse_hours(s) * 3.6e6)
    except ValueError:
        from datetime import datetime, timezone
        try:
            d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except ValueError:
            sys.exit(f"REJECTED: review date {s!r}: use a duration (3d, 2w) or a date (2026-12-18)")
        return int((d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp() * 1000)


def _portfolio_fields(a) -> dict:
    """Role (core: the index dial; theme: a conviction in a different bet), the member who owns the thesis, the weight
    asked for, and the review date: the day the thesis is re-underwritten from scratch (default: one week out, the
    week's DEEP council)."""
    from . import odds
    out = {"role": getattr(a, "role", None) or None, "sponsor": getattr(a, "sponsor", None) or None,
           "weight": getattr(a, "weight", None)}
    rv = getattr(a, "review", None)
    if rv:
        ms = when_ms(rv)
    else:
        ms = int(time.time() * 1000 + min(odds.parse_hours(a.horizon), 7 * 24) * 3.6e6)
    out.update(review=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ms / 1000)), review_ms=ms)
    return out


def cmd_open(a):
    st = K.load_state()
    reconcile_orders()
    acct = K.account()
    sync(acct)
    if enforce_kill(acct, st):
        sys.exit("kill switch active")
    for m in ensure_stops(acct):
        print(m)
    p, rr = _plan(a, acct, st)
    print(f"PLAN {p.role.upper()} {p.coin} {'LONG' if p.is_long else 'SHORT'} size {p.size} @ ~{p.entry}  notional "
          f"${_fmt(p.notional)} ({p.notional / acct.equity:.2f}x equity) lev {p.lev_eff:g}x isolated [{p.kind}]")
    print(f"     stop {p.stop} ({p.stop_kind})  tp {p.tp}  risk ${p.risk_usd:.2f} = {p.risk_pct:.2f}% equity"
          f"{' (disaster stop)' if p.disaster else ''}{f'  R:R {rr:.2f}' if rr else ''}")
    mode = "live" if K.is_live() else "dry"
    fill = None
    if mode == "live":
        fill = K.execute(p)
        print(f"FILLED {fill['size']} @ {fill['avg_px']}; exchange-side stop{' + TP' if p.tp else ''} placed"
              + (f"; margin +${fill['margin_added']:.2f} to run at {p.lev_eff:g}x." if fill.get("margin_added") else "."))
    else:
        print("DRY-RUN: nothing sent. (live needs DESK_LIVE=1 + HL_AGENT_KEY + HL_ACCOUNT_ADDRESS)")
        if not a.journal_dry:
            return
    rows = K.trades()
    rows.append({
        "id": (max([r["id"] for r in rows]) + 1) if rows else 1, "mode": mode, "status": "open",
        "coin": p.coin, "side": "long" if p.is_long else "short", "opened": K.now_iso(),
        "opened_ms": int(time.time() * 1000), "size": fill["size"] if fill else p.size,
        "entry": fill["avg_px"] if fill else p.entry, "stop": p.stop, "tp": p.tp, "leverage": p.leverage,
        "risk_usd": round(p.risk_usd, 4), "risk_pct": round(p.risk_pct, 3), "equity_at_entry": round(acct.equity, 4),
        "thesis": a.thesis, "invalidation": a.invalidation, "horizon": a.horizon, "trigger": a.trigger,
        **_portfolio_fields(a), **_audit(a, p),
    })
    K.write_trades(rows)
    print(f"journaled as trade #{rows[-1]['id']}")


def cmd_limit(a):
    """Resting limit entry: GTC limit with exchange-side stop (+TP) attached, cancelled by the desk at expiry."""
    st = K.load_state()
    for m in reconcile_orders():
        print(m)
    acct = K.account()
    sync(acct)
    if enforce_kill(acct, st):
        sys.exit("kill switch active")
    for m in ensure_stops(acct):
        print(m)
    try:
        exp = K.parse_expiry(a.expires)
    except K.RiskError as e:
        sys.exit(f"REJECTED by risk engine: {e}")
    p, rr = _plan(a, acct, st, entry_px=a.px)
    mid = K.book(p.coin)[2]
    exp_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(exp / 1000))
    print(f"PLAN LIMIT {p.role.upper()} {p.coin} {'BUY' if p.is_long else 'SELL'} {p.size} @ {p.entry} ({(p.entry / mid - 1) * 100:+.2f}% "
          f"vs mid {mid:.6g})  notional ${_fmt(p.notional)} ({p.notional / acct.equity:.2f}x equity) lev {p.lev_eff:g}x "
          f"isolated [{p.kind}]")
    print(f"     stop {p.stop}  tp {p.tp}  risk ${p.risk_usd:.2f} = {p.risk_pct:.2f}% equity"
          f"{f'  R:R {rr:.2f}' if rr else ''}  expires {exp_iso}")
    mode = "live" if K.is_live() else "dry"
    res = None
    if mode == "live":
        res = K.place_limit(p)
        print(f"RESTING oid {res['oid']}; stop{' + TP' if p.tp else ''} attached (live once fully filled).")
    else:
        print("DRY-RUN: nothing sent. (live needs DESK_LIVE=1 + HL_AGENT_KEY + HL_ACCOUNT_ADDRESS)")
        if not a.journal_dry:
            return
    rows = K.trades()
    now = int(time.time() * 1000)
    row = {
        "id": (max([r["id"] for r in rows]) + 1) if rows else 1, "mode": mode, "status": "pending",
        "coin": p.coin, "side": "long" if p.is_long else "short", "placed": K.now_iso(), "placed_ms": now,
        "oid": res["oid"] if res else None, "limit": p.entry, "expires": exp_iso, "expires_ms": exp,
        "size": p.size, "entry": p.entry, "notional": round(p.notional, 4), "stop": p.stop, "tp": p.tp,
        "leverage": p.leverage, "risk_usd": round(p.risk_usd, 4), "risk_pct": round(p.risk_pct, 3),
        "equity_at_entry": round(acct.equity, 4), "thesis": a.thesis, "invalidation": a.invalidation,
        "horizon": a.horizon, "trigger": a.trigger, **_portfolio_fields(a), **_audit(a, p),
    }
    if res and res["filled"]:  # crossed while in flight: it is a position already
        f = res["filled"]
        _fill_row(row, float(f["totalSz"]), float(f["avgPx"]), now, "limit (immediate)")
        print(f"FILLED immediately {f['totalSz']} @ {f['avgPx']}")
    rows.append(row)
    K.write_trades(rows)
    print(f"journaled as #{row['id']} ({row['status']})")


def cmd_orders(a):
    """Reconcile resting entries (fills -> trades, expiry -> cancel), protect naked positions, list everything."""
    for m in reconcile_orders():
        print(m)
    acct = K.account()
    for m in sync(acct):
        print(m)
    for m in ensure_stops(acct):
        print(m)
    _print_pending()
    tracked = {t.get("oid") for t in K.trades() if t["status"] == "pending"}
    entries = [o for o in acct.orders if not o.get("reduceOnly") and not o.get("isTrigger")]
    if entries:
        print("exchange entry orders:")
        for o in entries:
            flag = "" if o["oid"] in tracked else "  UNTRACKED (not in journal: cancel it or journal it)"
            print(f"  {o['coin']:<12} {o['side']} {o['sz']}/{o.get('origSz')} @ {o['limitPx']} oid {o['oid']} "
                  f"children {len(o.get('children') or [])}{flag}")
    if not entries and not any(t["status"] == "pending" for t in K.trades()):
        print("no resting entries")


def cmd_cancel(a):
    """Cancel resting limit entries: by coin, --oid, or --all."""
    for m in reconcile_orders():
        print(m)
    rows = K.trades()
    c = K.coin(a.coin) if a.coin else None
    targets = [r for r in rows if r["status"] == "pending" and (a.all or (c and r["coin"] == c) or
                                                                 (a.oid and r.get("oid") == a.oid))]
    extra = []
    if K.is_live() and (a.all or a.oid):  # untracked exchange entry orders too
        known = {r.get("oid") for r in targets}
        for o in K.info({"type": "frontendOpenOrders", "user": K.address(), "dex": K.DEX}):
            if not o.get("reduceOnly") and not o.get("isTrigger") and o["oid"] not in known and \
                    (a.all or o["oid"] == a.oid):
                extra.append(o)
    if not targets and not extra:
        sys.exit("nothing to cancel")
    for r in targets:
        if r["mode"] == "live":
            if not K.is_live():
                sys.exit("desk not live: cannot cancel live orders")
            print(f"cancel {r['coin']} oid {r['oid']}:", K.cancel_oid(r["coin"], r["oid"]).get("status"))
            r["exit_reason"] = "cancelled: " + a.reason
        else:
            r.update(status="cancelled", closed=K.now_iso(), exit_reason="cancelled: " + a.reason)
            print(f"paper limit #{r['id']} {r['coin']} cancelled")
    for o in extra:
        print(f"cancel untracked {o['coin']} oid {o['oid']}:", K.cancel_oid(o["coin"], o["oid"]).get("status"))
    K.write_trades(rows)
    for m in reconcile_orders():  # live rows: records any partial fill, marks the rest cancelled
        print(m)
    if K.is_live():
        for m in ensure_stops(K.account()):
            print(m)


def _journal_close(c, reason, fill, modes=("live", "dry")):
    rows = K.trades()
    for r in reversed(rows):
        if r["coin"] == c and r["status"] == "open" and r.get("mode", "live") in modes:
            fl = K.fills_since(r["opened_ms"], c) if r["mode"] == "live" else []
            pnl = sum(float(f["closedPnl"]) for f in fl) - sum(float(f["fee"]) for f in fl) if fl else None
            exit_px = float(fill["avgPx"]) if fill else None
            if r["mode"] == "dry":  # paper trade: mark at current mid, minus fees
                exit_px = K.book(c)[2]
                sign = 1 if r["side"] == "long" else -1
                pnl = sign * (exit_px - r["entry"]) * r["size"] - (r["entry"] + exit_px) * r["size"] * K.TAKER_FEE
            r.update(status="closed", closed=K.now_iso(), exit_reason=reason,
                     exit_px=exit_px, pnl_usd=round(pnl, 4) if pnl is not None else None)
            K.write_trades(rows)
            return r
    return None


def cmd_close(a):
    c = K.coin(a.coin)
    fill = None
    if K.is_live():
        fill = K.close(c)
        print(f"closed {c}: {fill}")
    else:
        print("DRY-RUN: would market-close", c)
    r = _journal_close(c, a.reason, fill, modes=("live", "dry") if K.is_live() else ("dry",))
    if r:
        print(f"journal #{r['id']} closed, pnl {r.get('pnl_usd')}")


def _adjust_row(c: str, action: str, size_delta: float, px: float, why: str):
    """Record an add or a trim on the holding's open journal row (size and average entry follow)."""
    rows = K.trades()
    r = next((x for x in reversed(rows) if x["coin"] == c and x["status"] == "open"), None)
    if not r:
        return None
    old = float(r.get("size") or 0)
    new = old + size_delta
    if size_delta > 0 and new > 0:
        r["entry"] = round((old * float(r["entry"]) + size_delta * px) / new, 6)
    r["size"] = round(new, 8)
    r.setdefault("adjustments", []).append({"t": K.now_iso(), "action": action, "size": round(size_delta, 8),
                                            "px": px, "why": why})
    K.write_trades(rows)
    return r


def _position(acct: K.Account, c: str) -> dict:
    pos = next((p for p in acct.positions if p["coin"] == c), None)
    if not pos:
        sys.exit(f"REJECTED: no open position in {c}.")
    return pos


def cmd_add(a):
    """Add to a holding at its current exchange stop (risk-checked as one position), then re-protect all of it."""
    from . import odds
    st = K.load_state()
    reconcile_orders()
    acct = K.account()
    K.sync_flows(acct, st)
    sync(acct)
    if enforce_kill(acct, st):
        sys.exit("kill switch active")
    for m in ensure_stops(acct):
        print(m)
    acct = K.account()
    c = K.coin(a.coin)
    pos = _position(acct, c)
    have = abs(float(pos["positionValue"]))
    notional = a.to_weight * acct.equity - have if a.to_weight is not None else a.notional
    if not notional or notional <= 0:
        sys.exit(f"REJECTED: {c} is already at {have / acct.equity:.2f}x: nothing to add (use `desk trim`).")
    row = next((t for t in reversed(K.trades()) if t["coin"] == c and t["status"] == "open"), {})
    try:
        hz = odds.parse_hours(a.horizon or row.get("horizon") or "1w")
        plan = K.plan_add(c, notional, acct, st, _pending(), hz, role=row.get("role"))
    except (K.RiskError, ValueError) as e:
        sys.exit(f"REJECTED by risk engine: {e}")
    print(f"PLAN ADD {(plan['role'] or '?').upper()} {c} {'LONG' if plan['is_long'] else 'SHORT'} +{plan['add_sz']} @ ~{plan['px']} "
          f"(${plan['add_sz'] * plan['px']:.2f}) -> {plan['new_sz']} = {plan['weight_after']:.2f}x equity, "
          f"avg entry ~{plan['avg']:.6g}")
    lev = (f"; margin added after the fill to run at {plan['lev_eff']:g}x (the stop needs liquidation further away)"
           if plan["lev_change"] else "")
    print(f"     at the live stop {plan['stop']}: whole position loses ${plan['loss']:.2f} = {plan['loss_pct']:.2f}% "
          f"of equity{' (a disaster stop: outside the caps)' if plan.get('disaster') else ''}; book at its thesis stops "
          f"{plan['book_pct']:.1f}% (cap {K.MAX_BOOK_RISK_PCT:g}%){lev}")
    if not K.is_live():
        print("DRY-RUN: nothing sent.")
        return
    res = K.execute_add(plan)
    print(f"ADDED {res['size']} @ {res['avg_px']}; stop {plan['stop']}{' + TP' if plan['tp'] else ''} now covers "
          f"{res['position']}.")
    _adjust_row(c, "add", res["size"], res["avg_px"], a.why)


def cmd_trim(a):
    """Sell part of a holding (reduce-only); its stop is re-placed at the smaller size."""
    acct = K.account()
    c = K.coin(a.coin)
    pos = _position(acct, c)
    sz, have = abs(float(pos["szi"])), abs(float(pos["positionValue"]))
    px = have / sz
    if a.pct is not None:
        cut = sz * a.pct / 100
    elif a.to_weight is not None:
        cut = (have - a.to_weight * acct.equity) / px
    else:
        cut = (a.notional or 0) / px
    if cut <= 0:
        sys.exit(f"REJECTED: {c} is at {have / acct.equity:.2f}x already: nothing to trim.")
    print(f"PLAN TRIM {c}: sell {cut:.6g} of {sz} (~${cut * px:.2f}) -> ~{(have - cut * px) / acct.equity:.2f}x equity")
    if not K.is_live():
        print("DRY-RUN: nothing sent.")
        return
    try:
        res = K.trim(c, cut)
    except K.RiskError as e:
        sys.exit(f"REJECTED: {e}")
    print(f"TRIMMED {res['size']} @ {res['avg_px']}; {res['left']} left, stop re-placed at that size.")
    _adjust_row(c, "trim", -res["size"], res["avg_px"], a.why)


def cmd_review(a):
    """Record a holding's re-underwriting (a REVIEW DUE or HORIZON line, or the week's DEEP council): the next review
    date, and optionally a new horizon counted from now, a new thesis or invalidation. Journal only: nothing is sent to
    the exchange (move the stop with `desk stop`, the weight with `desk add` / `desk trim`)."""
    from . import odds
    c = K.coin(a.coin)
    rows = K.trades()
    r = next((x for x in reversed(rows) if x["coin"] == c and x["status"] == "open"), None)
    if not r:
        sys.exit(f"REJECTED: no open journal row for {c} (a manual position is João's, not the desk's).")
    now = time.time() * 1000
    ms = when_ms(a.next)
    if ms <= now:
        sys.exit("REJECTED: the next review must be in the future.")
    note = {"t": K.now_iso(), "why": a.why, "next": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ms / 1000))}
    if a.horizon:
        try:
            more_h = odds.parse_hours(a.horizon)
        except ValueError as e:
            sys.exit(f"REJECTED: {e}")
        held_h = (now - r["opened_ms"]) / 3.6e6
        if r.get("role") != "core" and held_h + more_h > K.MAX_HOLD_H + 1e-9:
            sys.exit(f"REJECTED: held {held_h / 24:.0f}d + {a.horizon} passes the {K._dur(K.MAX_HOLD_H)} cap on a "
                     f"theme: at most {max(0.0, K.MAX_HOLD_H - held_h) / 24:.0f}d more.")
        r["horizon"] = f"{(held_h + more_h) / 168:.1f}w"
        note["horizon"] = r["horizon"]
    for k in ("thesis", "invalidation"):
        if getattr(a, k):
            r[k] = getattr(a, k)
            note[k] = getattr(a, k)
    r.update(review=note["next"], review_ms=ms)
    r.setdefault("reviews", []).append(note)
    K.write_trades(rows)
    print(f"REVIEWED #{r['id']} {c}: next review {note['next'][:10]}, horizon {r.get('horizon')} (from the open on "
          f"{r.get('opened', '?')[:10]}) :: {a.why}")


def cmd_pause(a):
    st = K.load_state()
    st["paused"] = {"since": K.now_iso(), "reason": a.reason}
    K.save_state(st)
    print(f"desk PAUSED: {a.reason}. Nothing adds risk until `python -m desk resume`; stops, trims and closes work.")


def cmd_resume(a):
    st = K.load_state()
    was = st.pop("paused", None)
    K.save_state(st)
    print(f"desk resumed (was paused since {was.get('since')}: {was.get('reason')})" if was else "desk was not paused")


def cmd_stop(a):
    c = K.coin(a.coin)
    acct = K.account()
    rows = K.trades()
    r = next((x for x in reversed(rows) if x["coin"] == c and x["status"] == "open"), None)
    if not K.is_live():
        print(f"DRY-RUN: would move {c} stop->{a.stop} tp->{a.tp}")
        return
    try:
        stop, tp = K.move_stop(c, a.stop, a.tp, acct, r.get("tp") if r else None, r.get("stop") if r else None)
    except K.RiskError as e:
        sys.exit(f"REJECTED: {e}")
    if r:
        r.setdefault("adjustments", []).append({"t": K.now_iso(), "stop": stop, "tp": tp, "why": a.why})
        r["stop"], r["tp"] = stop, tp
        K.write_trades(rows)
    print(f"{c}: stop {stop} tp {tp} placed on exchange")


def cmd_kill(a):
    st = K.load_state()
    acct = K.account()
    if K.is_live():
        print("cancelled resting entries:", K.cancel_all_entries())
        for p in acct.positions:
            try:
                _journal_close(p["coin"], "manual kill: " + a.reason, K.close(p["coin"]))
                print("flattened", p["coin"])
            except RuntimeError as e:
                print(f"!! {e}")
    st["killed"] = K.now_iso()
    st["kill_reason"] = a.reason
    K.save_state(st)
    print("desk locked. `python -m desk unlock` (João only) to resume.")


def cmd_unlock(a):
    st = K.load_state()
    st.pop("killed", None)
    K.save_state(st)
    print("unlocked")


def cmd_init(a):
    """Record the starting equity + benchmark price. Run once, right after funding (live account)."""
    st = K.load_state()
    if st.get("start_equity") and not a.force:
        sys.exit(f"already initialised: {st}")
    acct = K.account()
    bench = K.book(K.BENCH)[2]
    now_ms = int(time.time() * 1000)
    st.update(start_equity=round(acct.equity, 4), start_time=K.now_iso(), start_ms=now_ms, bench=K.BENCH,
              bench_start_px=bench, account=K.address(), paper=acct.paper, units=round(acct.equity, 6), peak_nav=1.0,
              flows=[], flows_checked_ms=now_ms)
    st.pop("peak_equity", None)
    K.save_state(st)
    print("initialised:", json.dumps(st))
    if K.is_live() and not a.no_abstraction:
        ex = K.exchange()
        print("unified account (USDC usable on the xyz dex):", ex.agent_set_abstraction("u"))
    cmd_mark(a)


MARK_COLS = ["time", "equity", "units", "nav", "flows_usd", "bench_px", "ret_pct", "bench_ret_pct", "alpha_pts",
             "dd_pct", "bench_dd_pct", "net_x", "gross_x", "pnl_closed_usd", "pnl_open_usd"]


def cmd_mark(a):
    """Append NAV (performance net of deposits/withdrawals) vs QQQ (Nasdaq-100 perp) buy-and-hold to equity.csv."""
    st = K.load_state()
    if not st.get("start_equity"):
        print("not initialised; skip mark")
        return
    acct = K.account()
    for m in K.sync_flows(acct, st):
        print(m)
    px = K.book(K.BENCH)[2]
    nv = K.nav(acct, st)
    if K.EQUITY_FILE.exists() and K.EQUITY_FILE.read_text().split("\n", 1)[0].split(",") != MARK_COLS:
        K.EQUITY_FILE.rename(K.EQUITY_FILE.with_name("equity.legacy.csv"))  # older format: keep it, start clean
    rows = list(csv.DictReader(K.EQUITY_FILE.open())) if K.EQUITY_FILE.exists() else []
    peak = max([float(r["nav"]) for r in rows] + [nv, 1.0])
    bpeak = max([float(r["bench_px"]) for r in rows] + [px, float(st["bench_start_px"])])
    gross, net = exposure(acct)
    ret, bret = (nv - 1) * 100, (px / st["bench_start_px"] - 1) * 100
    closed, upnl = K.record()["net"], K.usage(acct, _pending())["upnl"]
    new = not rows
    with K.EQUITY_FILE.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(MARK_COLS)
        w.writerow([K.now_iso(), round(acct.equity, 4), round(float(st.get("units") or st["start_equity"]), 6),
                    round(nv, 6), round(K.flows_total(st), 4), px, round(ret, 3), round(bret, 3), round(ret - bret, 3),
                    round((nv / peak - 1) * 100, 3), round((px / bpeak - 1) * 100, 3), round(net, 3), round(gross, 3),
                    round(closed, 4), round(upnl, 4)])
    allrows = list(csv.DictReader(K.EQUITY_FILE.open()))
    mdd = min(float(r["dd_pct"]) for r in allrows)
    bmdd = min(float(r["bench_dd_pct"]) for r in allrows)
    print(f"desk NAV {nv:.4f} ({ret:+.2f}%, maxDD {mdd:.1f}%) vs QQQ-proxy {bret:+.2f}% (maxDD {bmdd:.1f}%) -> alpha "
          f"{ret - bret:+.2f} pts · net {net:+.2f}x, gross {gross:.2f}x · equity ${acct.equity:.2f}")
    print(f"P&L since the start: closed trades ${closed:+.2f} (net of fees) · open positions ${upnl:+.2f}")


def cmd_chart(a):
    """The daily chart (read-only): the PNG to the project files, the numbers to stdout."""
    from pathlib import Path
    from . import chart
    _, lines = chart.run(Path(a.out) if a.out else None)
    print("\n".join(lines))


def cmd_brief(a):
    from . import brief
    if a.coin:
        print(brief.single(a.coin))
        return
    txt = brief.build([x for x in (a.focus or "").split(",") if x])
    print(txt)
    if a.save:
        (K.JOURNAL / "brief_latest.txt").write_text(txt + "\n")


def holding_lines(acct: K.Account, by: dict | None = None) -> list[str]:
    """One block per holding: role, weight, P&L, R against the live stop, the stop's distance in noise terms over the
    time left, the holding clock and review date, carry, and today's multi-week score (the incumbent's hurdle)."""
    from . import odds
    by = by or {}
    opens = {t["coin"]: t for t in K.trades() if t["status"] == "open"}
    eq = acct.equity or 1
    out = []
    now = time.time() * 1000
    for p in acct.positions:
        c, szi, entry = p["coin"], float(p["szi"]), float(p["entryPx"])
        t, r = opens.get(c, {}), by.get(c)
        px = r["px"] if r else K.book(c)[2]
        sign = 1 if szi > 0 else -1
        stops = [float(o["triggerPx"]) for o in K.live_stops(acct.orders, c)]
        stop = (max(stops) if sign > 0 else min(stops)) if stops else t.get("stop")
        risk = abs(entry - stop) if stop else None
        rmult = sign * (px - entry) / risk if risk else float("nan")
        held_d = (now - t["opened_ms"]) / 8.64e7 if t.get("opened_ms") else float("nan")
        try:
            hz_h = odds.parse_hours(t.get("horizon") or "")
        except ValueError:
            hz_h = None
        left_h = max(1.0, hz_h - held_d * 24) if hz_h and held_d == held_d else 7 * 24
        noise = ""
        if stop:
            try:
                o = odds.assess(px, stop, None, left_h, K.vol(c))
                noise = f", noise touches it {o['p_stop'] * 100:.0f}% in the {left_h / 24:.0f}d left"
            except Exception:  # noqa: BLE001
                pass
        w = sign * abs(float(p["positionValue"])) / eq
        fund_wk = float(r["fund_wk"]) if r else float("nan")
        score = r.get("score_port", float("nan")) if r else float("nan")
        out.append(f"  {c[4:]} {'LONG' if sign > 0 else 'SHORT'} [{t.get('role') or '?'}] weight {w:+.2f}x  "
                   f"{entry:.6g} -> {px:.6g} ({sign * (px / entry - 1) * 100:+.1f}%, {rmult:+.2f}R, "
                   f"uPnL ${float(p['unrealizedPnl']):+.2f})  held {held_d:.1f}d of {t.get('horizon', '?')}, "
                   f"review {(t.get('review') or '-')[:10]}")
        out.append(f"     stop {stop} ({abs(px - stop) / px * 100:.1f}% away{noise})  tp {t.get('tp')}  carry "
                   f"{-sign * fund_wk:+.2f}%/wk  multi-week score now {score:+.2f}  sponsor {t.get('sponsor') or '-'}"
                   if stop else f"     !! NO STOP on record  tp {t.get('tp')}")
        if t.get("invalidation"):
            out.append(f"     invalidation: {t['invalidation']}")
    return out


def cmd_scout(a):
    from . import scout
    res = scout.scan()
    txt = scout.report(res, a.top)
    by = {r["coin"]: r for r in res["rows"]}
    acct = K.account()
    gross, net = exposure(acct)
    lines = ["", f"BOOK ({len(acct.positions)}/{K.MAX_POSITIONS})  equity ${_fmt(acct.equity)}  net {net:+.2f}x of NAV, "
                 f"gross {gross:.2f}x", portfolio_line(acct)]
    lines += holding_lines(acct, by) or ["  flat"]
    txt += "\n".join(lines)
    print(txt)
    if a.save:
        (K.JOURNAL / "scout_latest.txt").write_text(txt + "\n")


def cmd_book(a):
    """The book as one portfolio: NAV, exposure vs the band, risk at stops, weekly vol vs the index, funding, bets
    (clusters), beta, co-movement, then each holding."""
    from . import book as B
    st = K.load_state()
    acct = K.account()
    if st.get("start_equity"):
        print(nav_line(acct, st))
    print("\n".join(B.view(acct, _pending())["lines"]))
    if acct.positions:
        ms = K.markets()
        # carry on the 7-day average (as the header and the risk check), never one hour's live rate
        by = {c: {"px": float(ms[c]["markPx"]), "fund_wk": K.funding_rate(c, ms[c]) * 168 * 100,
                  "score_port": float("nan")} for c in {p["coin"] for p in acct.positions} if c in ms}
        print("HOLDINGS (multi-week scores: `desk scout`)")
        print("\n".join(holding_lines(acct, by)))


def cmd_levels(a):
    """Liquidity map + stop beyond the liquidity for one market (read-only)."""
    from . import levels as LV
    from . import odds
    try:
        hz = odds.parse_hours(a.horizon)
    except ValueError as e:
        sys.exit(str(e))
    c = K.coin(a.coin)
    bid, ask, mid, spr = K.book(c)
    fr = LV.frames(hz)  # the structure the stop must survive grows with the horizon
    prof_iv, prof_n = ("15m", int(a.days * 96)) if a.days else fr["prof"]
    swing_iv, swing_n = (a.interval or fr["swing"][0], a.n or fr["swing"][1])
    cs_prof = K.candles(c, prof_iv, prof_n)
    cs_swing = K.candles(c, swing_iv, swing_n)
    cs_atr = K.candles(c, *fr["atr"])
    try:
        equity = a.equity or K.account().equity
    except Exception:  # noqa: BLE001
        equity = 100.0
    print(LV.report(c, mid, spr, cs_prof, cs_swing, cs_atr, a.side, a.entry, a.tp, equity, vol=K.vol(c), horizon_h=hz,
                    atr_label=fr["atr"][0], frame=f"{fr['label']} for a {a.horizon} horizon",
                    lone_ok=fr["lone_ok"] and swing_iv == "1d"))
    if a.side != "short":
        from . import brief
        try:
            m = K.markets().get(c, {})
            fr_ = max(0.0, K.funding_rate(c, m)) * min(hz, K.FUNDING_RISK_MAX_H)
            bars = brief.daily_cached(brief.yahoo_symbol(c), "2y")
            print("\n".join(LV.cash_levels(c[4:], mid, bars, int(m.get("maxLeverage") or 10), equity, fr_)))
        except Exception as e:  # noqa: BLE001  advisory
            print(f"THESIS-BREAK LEVELS: unavailable ({type(e).__name__})")


def cmd_forecast(a):
    """Log the council's FORECAST lines (base / bear cases vs QQQ) or score them against what happened."""
    from . import forecast as F
    if a.action == "add":
        text = "\n".join(a.line or [])
        if a.file:
            text += "\n" + open(a.file).read()
        new = F.add(text, session=a.session or "")
        print(f"logged {len(new)} forecast(s) to {F._file()}")
        for r in new:
            print(f"  {r['member']}: {r['coin'][4:]} {r['horizon']} E {r['exp']:+.1f}% vs QQQ (px {r['px0']:g}, "
                  f"XYZ100 {r['bench0']:g})")
        skipped = [x for x in text.splitlines() if "FORECAST:" in x and not F.parse(x)]
        for x in skipped:
            print(f"  !! not logged (needs base and bear, p's adding to 1): {x.strip()[:120]}")
    else:
        print(F.report(F.score()))


def cmd_journal(a):
    rows = K.trades()
    closed = [r for r in rows if r["status"] == "closed" and r.get("pnl_usd") is not None]
    wins = [r for r in closed if r["pnl_usd"] > 0]
    for r in rows[-a.n:]:
        print(f"#{r['id']} [{r['mode']}] {r['status']:<6} {r['coin']:<12} {r['side']:<5} entry {r['entry']} stop {r['stop']} "
              f"tp {r.get('tp')} pnl {r.get('pnl_usd')} exit: {r.get('exit_reason', '')}\n     thesis: {r['thesis']}")
    if closed:
        print(f"closed {len(closed)}  win rate {len(wins) / len(closed) * 100:.0f}%  total pnl "
              f"${sum(r['pnl_usd'] for r in closed):+.2f}")


def cmd_clock(a):
    from . import session
    out = {"start": session.clock_start, "stop": session.clock_stop, "done": session.clock_done}.get(
        a.action, lambda: session.clock_lap(a.depth))()
    print(out)
    if out.startswith("LOCKED"):
        sys.exit(3)


def cmd_sketch(a):
    from . import session
    if a.brief:
        print(session.art_direction(src=a.svg))
    elif a.time:
        print(session.sketch_time())
    elif a.wait:
        print(session.sketch_wait(a.svg))
    elif a.preview:
        print(session.preview(a.svg))
    else:
        print(session.file_sketch(a.svg, title=a.title, caption=a.caption, medium=a.medium))


def _stop_arg(v: str):
    """--stop takes a price or 'liq' (the disaster stop near liquidation)."""
    if v.strip().lower() == "liq":
        return "liq"
    try:
        return float(v)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{v!r}: a price, or 'liq'")


def _portfolio_args(p):
    p.add_argument("--role", required=True, choices=K.ROLES,
                   help="core (the index dial: the book's beta) or theme (a conviction in a different bet)")
    p.add_argument("--weight", type=float,
                   help="size as notional / equity (e.g. 0.35). The stop still caps the loss at 5%%; without it the "
                        "size comes from --risk-pct")
    p.add_argument("--sponsor", default="", help="the council member who owns the thesis")
    p.add_argument("--review", help="re-underwrite date: 5d, 2w or 2026-12-18 (default: 1w, the next DEEP council)")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="desk", description="Claude's Hyperliquid equity-perp desk")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("status", help="equity, positions, orders, kill switch (also syncs journal)").set_defaults(f=cmd_status)
    p = sp.add_parser("markets", help="tradable universe ranked by volume")
    p.add_argument("--top", type=int, default=40)
    p.add_argument("--all", action="store_true", help="include out-of-mandate markets (view only)")
    p.set_defaults(f=cmd_markets)
    p = sp.add_parser("scout", help="breadth scan of every liquid in-mandate market + book review")
    p.add_argument("--top", type=int, default=6)
    p.add_argument("--save", action="store_true", help="also write journal/scout_latest.txt")
    p.set_defaults(f=cmd_scout)
    p = sp.add_parser("brief", help="market brief: regime, fear/greed, positioning, history, calendar, companies, news")
    p.add_argument("--coin", help="deep dive on one name instead of the whole brief")
    p.add_argument("--focus", help="extra names for the company/news sections, comma-separated")
    p.add_argument("--save", action="store_true", help="also write journal/brief_latest.txt")
    p.set_defaults(f=cmd_brief)
    sp.add_parser("book", help="the book as one portfolio: risk budget used, bets, beta, correlation") \
        .set_defaults(f=cmd_book)
    p = sp.add_parser("levels", help="liquidity map: volume nodes, stop pools, stop BEYOND the liquidity + sizing")
    p.add_argument("coin")
    p.add_argument("--side", choices=["long", "short"])
    p.add_argument("--entry", type=float, help="planned entry (default: mid now)")
    p.add_argument("--tp", type=float)
    p.add_argument("--interval", choices=["5m", "15m", "30m", "1h", "4h", "1d"],
                   help="swing-point bars (default: set by --horizon: 15m to 1d, 1h to 5d, daily beyond)")
    p.add_argument("--n", type=int, help="swing-point bar count (default: set by --horizon)")
    p.add_argument("--days", type=float, help="volume profile on 15m bars over this many days (default: by horizon)")
    p.add_argument("--equity", type=float)
    p.add_argument("--horizon", default="6w", help="holding horizon: sets the timeframes and the noise odds "
                                                   "(default 6w; 1d to time an entry on the hourly structure)")
    p.set_defaults(f=cmd_levels)
    p = sp.add_parser("quote")
    p.add_argument("coins", nargs="+")
    p.set_defaults(f=cmd_quote)
    p = sp.add_parser("candles")
    p.add_argument("coin")
    p.add_argument("--interval", default="1h", choices=["1m", "5m", "15m", "30m", "1h", "4h", "1d"])
    p.add_argument("--n", type=int, default=120)
    p.add_argument("--show", type=int, default=12)
    p.set_defaults(f=cmd_candles)
    p = sp.add_parser("open", help="risk-checked entry with exchange-side stop (+TP)")
    p.add_argument("coin")
    p.add_argument("side", choices=["long", "short"])
    p.add_argument("--stop", type=_stop_arg, required=True,
                   help="the stop price, or 'liq': the disaster stop 90%% of the way to liquidation (the core index)")
    p.add_argument("--tp", type=float)
    p.add_argument("--risk-pct", type=float, default=3.0, help=f"equity at risk if stopped (max {K.MAX_RISK_PCT})")
    p.add_argument("--lev", type=float, default=K.DEFAULT_LEVERAGE,
                   help=f"the most effective leverage this holding may run at (default {K.DEFAULT_LEVERAGE:g}x). The "
                        f"stop sets the real one: liquidation must sit beyond it (the stop at most "
                        f"{K.LIQ_STOP_FRAC * 100:.0f}%% of the way there), so a far stop runs lower; the book's exposure "
                        f"cap is {K.MAX_GROSS_X:g}x of NAV whatever this says")
    p.add_argument("--notional", type=float, help="optional cap on position value in $")
    p.add_argument("--thesis", required=True)
    p.add_argument("--low-rr", dest="low_rr", default="", help="reason for a TP closer than the stop (R:R < 1)")
    p.add_argument("--noise-ok", dest="noise_ok", default="", help="reason for a stop the horizon's noise likely takes")
    p.add_argument("--same-bet", dest="same_bet", default="", help="reason to put >8%% of NAV at risk in one bet")
    p.add_argument("--invalidation", default="")
    p.add_argument("--horizon", required=True, help="holding horizon: 2w..26w (e.g. 6w, 12w)")
    p.add_argument("--trigger", default="scheduled", help="scheduled | watcher | manual")
    p.add_argument("--journal-dry", action="store_true", help="journal a dry-run trade as a paper trade")
    _portfolio_args(p)
    p.set_defaults(f=cmd_open)
    p = sp.add_parser("limit", help="resting limit entry with exchange-side stop (+TP) attached, expires")
    p.add_argument("coin")
    p.add_argument("side", choices=["long", "short"])
    p.add_argument("--px", type=float, required=True, help="limit price (must rest: below ask for longs, above bid for shorts)")
    p.add_argument("--stop", type=_stop_arg, required=True,
                   help="the stop price, or 'liq': the disaster stop 90%% of the way to liquidation (the core index)")
    p.add_argument("--tp", type=float)
    p.add_argument("--expires", default="8h", help="90m | 6h | 2d | ISO UTC time; desk cancels it after (max 7d)")
    p.add_argument("--risk-pct", type=float, default=3.0, help=f"equity at risk if stopped (max {K.MAX_RISK_PCT})")
    p.add_argument("--lev", type=float, default=K.DEFAULT_LEVERAGE,
                   help=f"the most effective leverage this holding may run at (default {K.DEFAULT_LEVERAGE:g}x). The "
                        f"stop sets the real one: liquidation must sit beyond it (the stop at most "
                        f"{K.LIQ_STOP_FRAC * 100:.0f}%% of the way there), so a far stop runs lower; the book's exposure "
                        f"cap is {K.MAX_GROSS_X:g}x of NAV whatever this says")
    p.add_argument("--notional", type=float, help="optional cap on position value in $")
    p.add_argument("--thesis", required=True)
    p.add_argument("--low-rr", dest="low_rr", default="", help="reason for a TP closer than the stop (R:R < 1)")
    p.add_argument("--noise-ok", dest="noise_ok", default="", help="reason for a stop the horizon's noise likely takes")
    p.add_argument("--same-bet", dest="same_bet", default="", help="reason to put >8%% of NAV at risk in one bet")
    p.add_argument("--invalidation", default="")
    p.add_argument("--horizon", required=True, help="holding horizon: 2w..26w (e.g. 6w, 12w)")
    p.add_argument("--trigger", default="scheduled", help="scheduled | watcher | manual")
    p.add_argument("--journal-dry", action="store_true", help="journal a dry-run order as a paper limit")
    _portfolio_args(p)
    p.set_defaults(f=cmd_limit)
    sp.add_parser("orders", help="reconcile + list resting limit entries (fills, expiries, naked positions)") \
        .set_defaults(f=cmd_orders)
    p = sp.add_parser("cancel", help="cancel resting limit entries")
    p.add_argument("coin", nargs="?")
    p.add_argument("--oid", type=int)
    p.add_argument("--all", action="store_true")
    p.add_argument("--reason", default="manual")
    p.set_defaults(f=cmd_cancel)
    p = sp.add_parser("close")
    p.add_argument("coin")
    p.add_argument("--reason", required=True)
    p.set_defaults(f=cmd_close)
    p = sp.add_parser("add", help="add to a holding at its live stop (caps checked on the whole position); the stop "
                                  "is re-placed for all of it")
    p.add_argument("coin")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--notional", type=float, help="$ to add")
    g.add_argument("--to-weight", dest="to_weight", type=float, help="weight after the add (notional / equity)")
    p.add_argument("--horizon", help="time left in the holding, for the funding we pay (default: the holding's)")
    p.add_argument("--why", required=True)
    p.set_defaults(f=cmd_add)
    p = sp.add_parser("trim", help="sell part of a holding (reduce-only); its stop is re-placed at the new size")
    p.add_argument("coin")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--pct", type=float, help="percent of the position to sell")
    g.add_argument("--to-weight", dest="to_weight", type=float, help="weight after the trim (notional / equity)")
    g.add_argument("--notional", type=float, help="$ to sell")
    p.add_argument("--why", required=True)
    p.set_defaults(f=cmd_trim)
    p = sp.add_parser("review", help="record a holding's re-underwriting: next review date, optional new horizon "
                                     "(from now), thesis or invalidation (journal only)")
    p.add_argument("coin")
    p.add_argument("--next", required=True, help="next review: 1w, 2w or a date (2026-12-18)")
    p.add_argument("--horizon", help="time the holding still has from now, e.g. 6w (a theme stays inside 26w from "
                                     "its open)")
    p.add_argument("--thesis", default="", help="the re-written thesis, if it changed")
    p.add_argument("--invalidation", default="", help="the new invalidation, if it changed")
    p.add_argument("--why", required=True)
    p.set_defaults(f=cmd_review)
    p = sp.add_parser("pause", help="João's pause: nothing adds risk until `desk resume` (stops, trims, closes work)")
    p.add_argument("--reason", required=True)
    p.set_defaults(f=cmd_pause)
    sp.add_parser("resume", help="lift the pause (João's call)").set_defaults(f=cmd_resume)
    p = sp.add_parser("forecast", help="log the council's FORECAST lines, or score them vs QQQ")
    p.add_argument("action", choices=["add", "score"])
    p.add_argument("--file", help="a file of '<Member>: FORECAST: ...' lines (the closing round's)")
    p.add_argument("--line", action="append", help="one '<Member>: FORECAST: ...' line (repeatable)")
    p.add_argument("--session", help="the council's transcript name, e.g. 20261204-0935")
    p.set_defaults(f=cmd_forecast)
    p = sp.add_parser("stop", help="move stop and/or TP on an open position")
    p.add_argument("coin")
    p.add_argument("--stop", type=_stop_arg, help="a price, or 'liq' (90%% of the way to the liquidation price)")
    p.add_argument("--tp", type=float)
    p.add_argument("--why", default="")
    p.set_defaults(f=cmd_stop)
    p = sp.add_parser("kill", help="flatten everything and lock the desk")
    p.add_argument("--reason", default="manual")
    p.set_defaults(f=cmd_kill)
    sp.add_parser("unlock").set_defaults(f=cmd_unlock)
    p = sp.add_parser("init", help="record start equity + benchmark (run once after funding)")
    p.add_argument("--force", action="store_true")
    p.add_argument("--no-abstraction", action="store_true")
    p.set_defaults(f=cmd_init)
    sp.add_parser("mark", help="log equity vs QQQ-proxy").set_defaults(f=cmd_mark)
    p = sp.add_parser("journal")
    p.add_argument("--n", type=int, default=20)
    p.set_defaults(f=cmd_journal)
    p = sp.add_parser("clock", help="session clock + lock: start (takes the session lock), lap, stop (think time), "
                                    "done (releases the lock, last command of a session)")
    p.add_argument("action", choices=["start", "lap", "stop", "done"])
    p.add_argument("--depth", default="QUICK", type=str.upper, choices=["QUICK", "DEEP", "BUILD", "EVENT"],
                   help="for lap: the council in session (QUICK / DEEP / BUILD: the daily council; EVENT: a watcher "
                        "event)")
    p.set_defaults(f=cmd_clock)
    p = sp.add_parser("chart", help="the daily chart: NAV since the start vs the XYZ100 and SP500 perps (read-only; "
                                    "PNG to the project files)")
    p.add_argument("--out", help="folder for the PNG (default: /mnt/project-files/desk-charts, or DESK_CHART_DIR)")
    p.set_defaults(f=cmd_chart)
    p = sp.add_parser("sketch", help="file the artist's SVG (SVG to journal/sketches, JPEG to the project files), or --brief / --preview")
    p.add_argument("svg", nargs="?", default=".desk_sketch.svg")
    p.add_argument("--brief", action="store_true", help="print a fresh art direction for the artist (never repeats recent ones)")
    p.add_argument("--preview", action="store_true", help="render the SVG to a PNG the painter can look at, without filing it")
    p.add_argument("--time", action="store_true", help="how long the painter has left before its deadline")
    p.add_argument("--wait", action="store_true",
                   help="wait for the painter (done flag in .desk_sketch.json, or its deadline), then file the drawing")
    p.add_argument("--title", help="the painting's title (default: from .desk_sketch.json)")
    p.add_argument("--caption", help="one plain sentence: the scene and the joke (default: from .desk_sketch.json)")
    p.add_argument("--medium", help="the medium actually used (default: from .desk_sketch.json)")
    p.set_defaults(f=cmd_sketch)
    a = ap.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    main()
