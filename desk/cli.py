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
    """Holding-period mandate: flag positions past their horizon; close any held longer than 7 days."""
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
        if held_h >= odds.MAX_HORIZON_H:
            if r.get("mode") == "live" and K.is_live():
                fill = K.close(r["coin"])
                _journal_close(r["coin"], "time stop: 7-day holding cap (mandate)", fill)
                msgs.append(f"TIME STOP: {r['coin']} held {held_h / 24:.1f}d, closed (7-day mandate)")
            elif r.get("mode") == "dry":
                _journal_close(r["coin"], "time stop: 7-day holding cap (mandate)", None)
                msgs.append(f"TIME STOP: paper {r['coin']} closed at 7 days")
            else:
                msgs.append(f"!! {r['coin']} held {held_h / 24:.1f}d > 7d: close it (desk not live)")
        elif hz and held_h > hz:
            msgs.append(f"HORIZON: {r['coin']} held {held_h:.1f}h > its {r['horizon']} horizon: re-underwrite or exit")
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
        return "KILL SWITCH TRIPPED: equity <= 60% of start. All positions flattened. Desk is locked."
    return None


def book_risk(acct: K.Account) -> str:
    """The whole book at its stops: what we lose from here if every stop fills, and the net index beta proxy."""
    rows = {t["coin"]: t for t in K.trades() if t["status"] == "open"}
    at_risk, gross = 0.0, 0.0
    for p in acct.positions:
        sz, val = float(p["szi"]), abs(float(p["positionValue"]))
        gross += val
        live = [float(o["triggerPx"]) for o in K.live_stops(acct.orders, p["coin"])]  # the stop that really rests
        st = (max(live) if sz > 0 else min(live)) if live else rows.get(p["coin"], {}).get("stop")
        if st:
            mark = val / abs(sz)
            at_risk += abs(sz) * K.per_unit_loss(mark, st) if (sz > 0 and st < mark or sz < 0 and st > mark) else 0
    eq = acct.equity or 1
    return (f"book: gross ${_fmt(gross)} ({gross / eq:.2f}x equity), loss if every stop fills from here "
            f"${_fmt(at_risk)} ({at_risk / eq * 100:.1f}% of equity)")


# ------------------------------------------------------------------ commands
def cmd_status(a):
    st = K.load_state()
    for m in reconcile_orders():
        print(m)
    acct = K.account()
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
    dd = f"  vs start {(acct.equity / start - 1) * 100:+.1f}%" if start else ""
    print(f"equity: ${_fmt(acct.equity)}{dd}   kill at: ${_fmt(start * 0.6) if start else 'n/a (run init)'}")
    if st.get("killed"):
        print(f"!! DESK LOCKED by kill switch at {st['killed']}")
    print(book_risk(acct))
    if start:
        dd, step = K.ladder_step(acct, st)
        print(f"drawdown from peak ${K.peak_equity(acct, st):.2f}: {dd * 100:.1f}%  ladder: "
              + {None: "normal", "half": "RISK HALVED (<= -15%)", "core": "CORE ONLY (<= -25%)"}[step]
              + f"   book cap {K.MAX_BOOK_RISK_PCT:g}% at stops")
    print(f"positions ({len(acct.positions)}/{K.MAX_POSITIONS}):")
    for p in acct.positions:
        print(f"  {p['coin']:<12} sz {p['szi']:>10}  entry {p['entryPx']:>10}  value ${_fmt(float(p['positionValue']))}"
              f"  uPnL ${float(p['unrealizedPnl']):+.2f}  lev {p['leverage']['value']}x {p['leverage']['type']}"
              f"  liq {p.get('liquidationPx')}")
    print("open orders:")
    for o in acct.orders:
        kind = o.get("orderType")
        print(f"  {o['coin']:<12} {o['side']} {o['sz']} {kind} trigger {o.get('triggerPx')} limit {o['limitPx']}"
              f"{' reduceOnly' if o.get('reduceOnly') else ''}")
    opens = [t for t in K.trades() if t["status"] == "open"]
    if opens:
        print("journal open trades:")
        for t in opens:
            print(f"  #{t['id']} {t['coin']} {t['side']} stop {t['stop']} tp {t.get('tp')} [{t['mode']}] :: {t['thesis'][:100]}")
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
        sys.exit(f"REJECTED: {e} (the horizon sizes funding and the stop's noise odds; 5m..7d)")
    try:
        p = K.plan_trade(a.coin, a.side, a.stop, a.tp, a.risk_pct, a.lev, a.notional, acct, st, entry_px=entry_px,
                         pending=_pending(), horizon_h=hz)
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
        print(f"FUNDING: we pay ~${p.funding_cost:.2f} over {a.horizon} at today's rate (included in the risk)")
    print(f"LIQUIDATION ~{p.liq_px:.6g} at {p.leverage}x isolated (stop {p.stop})")
    if p.liq:
        q = p.liq
        print(f"LIQUIDITY: spread {q['spread_bp']:.1f}bp, in+out at this size {q['roundtrip_bp']:.1f}bp, "
              f"stop slippage budget {q['stop_slip'] * 1e4:.0f}bp")
    from . import book as B
    try:
        v = B.view(acct, _pending(), {"coin": p.coin, "sign": 1 if p.is_long else -1, "notional": p.notional,
                                      "risk": p.risk_usd})
    except Exception as e:  # noqa: BLE001  the book view is advisory except for the same-bet gate below
        print(f"BOOK AFTER: unavailable ({type(e).__name__})")
        return p, rr
    print("BOOK AFTER this order:\n" + "\n".join(v["lines"]))
    same = B.same_bet_risk(v, p.coin)
    if same > acct.equity * B.CLUSTER_MAX_PCT / 100 + 1e-9 and not a.same_bet:
        sys.exit(f"REJECTED: this is the same bet as risk already on (cluster or |corr| >= {B.SAME_BET_CORR}): "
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
            "stop_slip_bp": round(p.liq["stop_slip"] * 1e4, 1) if p.liq else None}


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
    print(f"PLAN {p.coin} {'LONG' if p.is_long else 'SHORT'} size {p.size} @ ~{p.entry}  notional ${_fmt(p.notional)} "
          f"({p.notional / acct.equity:.2f}x equity) lev {p.leverage}x isolated")
    print(f"     stop {p.stop}  tp {p.tp}  risk ${p.risk_usd:.2f} = {p.risk_pct:.2f}% equity"
          f"{f'  R:R {rr:.2f}' if rr else ''}")
    mode = "live" if K.is_live() else "dry"
    fill = None
    if mode == "live":
        fill = K.execute(p)
        print(f"FILLED {fill['size']} @ {fill['avg_px']}; exchange-side stop{' + TP' if p.tp else ''} placed.")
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
        **_audit(a, p),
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
    print(f"PLAN LIMIT {p.coin} {'BUY' if p.is_long else 'SELL'} {p.size} @ {p.entry} ({(p.entry / mid - 1) * 100:+.2f}% "
          f"vs mid {mid:.6g})  notional ${_fmt(p.notional)} ({p.notional / acct.equity:.2f}x equity) lev {p.leverage}x isolated")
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
        "horizon": a.horizon, "trigger": a.trigger, **_audit(a, p),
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


def _journal_close(c, reason, fill):
    rows = K.trades()
    for r in reversed(rows):
        if r["coin"] == c and r["status"] == "open":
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
    r = _journal_close(c, a.reason, fill)
    if r:
        print(f"journal #{r['id']} closed, pnl {r.get('pnl_usd')}")


def cmd_stop(a):
    c = K.coin(a.coin)
    acct = K.account()
    rows = K.trades()
    r = next((x for x in reversed(rows) if x["coin"] == c and x["status"] == "open"), None)
    if not K.is_live():
        print(f"DRY-RUN: would move {c} stop->{a.stop} tp->{a.tp}")
        return
    stop, tp = K.move_stop(c, a.stop, a.tp, acct, r.get("tp") if r else None, r.get("stop") if r else None)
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
    st.update(start_equity=round(acct.equity, 4), start_time=K.now_iso(), bench=K.BENCH, bench_start_px=bench,
              account=K.address(), paper=acct.paper)
    K.save_state(st)
    print("initialised:", json.dumps(st))
    if K.is_live() and not a.no_abstraction:
        ex = K.exchange()
        print("unified account (USDC usable on the xyz dex):", ex.agent_set_abstraction("u"))
    cmd_mark(a)


def cmd_mark(a):
    """Append equity vs QQQ (Nasdaq-100 perp) buy-and-hold to journal/equity.csv."""
    st = K.load_state()
    if not st.get("start_equity"):
        print("not initialised; skip mark")
        return
    acct = K.account()
    px = K.book(K.BENCH)[2]
    bench_eq = st["start_equity"] * px / st["bench_start_px"]
    new = not K.EQUITY_FILE.exists()
    rows = list(csv.DictReader(K.EQUITY_FILE.open())) if not new else []
    peak = max([float(r["equity"]) for r in rows] + [acct.equity])
    bpeak = max([float(r["bench_equity"]) for r in rows] + [bench_eq])
    with K.EQUITY_FILE.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "equity", "bench_px", "bench_equity", "ret_pct", "bench_ret_pct", "dd_pct", "bench_dd_pct"])
        w.writerow([K.now_iso(), round(acct.equity, 4), px, round(bench_eq, 4),
                    round((acct.equity / st["start_equity"] - 1) * 100, 3),
                    round((px / st["bench_start_px"] - 1) * 100, 3),
                    round((acct.equity / peak - 1) * 100, 3), round((bench_eq / bpeak - 1) * 100, 3)])
    allrows = list(csv.DictReader(K.EQUITY_FILE.open()))
    mdd = min(float(r["dd_pct"]) for r in allrows)
    bmdd = min(float(r["bench_dd_pct"]) for r in allrows)
    last = allrows[-1]
    print(f"desk {float(last['ret_pct']):+.2f}% (maxDD {mdd:.1f}%) vs QQQ-proxy {float(last['bench_ret_pct']):+.2f}% "
          f"(maxDD {bmdd:.1f}%)  -> alpha {float(last['ret_pct']) - float(last['bench_ret_pct']):+.2f} pts")


def cmd_brief(a):
    from . import brief
    if a.coin:
        print(brief.single(a.coin))
        return
    txt = brief.build([x for x in (a.focus or "").split(",") if x])
    print(txt)
    if a.save:
        (K.JOURNAL / "brief_latest.txt").write_text(txt + "\n")


def cmd_scout(a):
    from . import scout
    res = scout.scan()
    txt = scout.report(res, a.top)
    by = {r["coin"]: r for r in res["rows"]}
    acct = K.account()
    opens = {t["coin"]: t for t in K.trades() if t["status"] == "open"}
    lines = ["", f"BOOK ({len(acct.positions)}/{K.MAX_POSITIONS})  equity ${_fmt(acct.equity)}"]
    for p in acct.positions:
        c, szi, entry = p["coin"], float(p["szi"]), float(p["entryPx"])
        t, r = opens.get(c, {}), by.get(c)
        px = r["px"] if r else K.book(c)[2]
        sign = 1 if szi > 0 else -1
        risk = abs(entry - t["stop"]) if t.get("stop") else None
        rmult = sign * (px - entry) / risk if risk else float("nan")
        held = (time.time() * 1000 - t["opened_ms"]) / 3.6e6 if t.get("opened_ms") else float("nan")
        to_stop = abs(px - t["stop"]) / px * 100 if t.get("stop") else float("nan")
        to_tp = abs(t["tp"] - px) / px * 100 if t.get("tp") else float("nan")
        carry = -sign * float(r["funding_bph"]) * 24 if r else float("nan")
        lines.append(f"  {c[4:]} {'LONG' if sign > 0 else 'SHORT'} {abs(szi)} @ {entry} now {px:.5g}  {rmult:+.2f}R  "
                     f"uPnL ${float(p['unrealizedPnl']):+.2f}  held {held:.1f}h/{t.get('horizon', '?')}  "
                     f"stop {t.get('stop')} ({to_stop:.1f}% away)  tp {t.get('tp')} ({to_tp:.1f}% away)  "
                     f"carry {carry:+.1f}bp/day  vol/d {r['vol_d'] if r else float('nan'):.1f}%")
        if t.get("invalidation"):
            lines.append(f"     invalidation: {t['invalidation']}")
    txt += "\n".join(lines)
    print(txt)
    if a.save:
        (K.JOURNAL / "scout_latest.txt").write_text(txt + "\n")


def cmd_book(a):
    """The book as one portfolio: slots, risk at stops vs the budget, bets (clusters), beta, co-movement."""
    from . import book as B
    acct = K.account()
    print("\n".join(B.view(acct, _pending())["lines"]))


def cmd_levels(a):
    """Liquidity map + stop beyond the liquidity for one market (read-only)."""
    from . import levels as LV
    c = K.coin(a.coin)
    bid, ask, mid, spr = K.book(c)
    cs_prof = K.candles(c, "15m", int(a.days * 96))
    cs_swing = K.candles(c, a.interval, a.n)
    cs_atr = K.candles(c, "1h", 120)
    try:
        equity = a.equity or K.account().equity
    except Exception:  # noqa: BLE001
        equity = 100.0
    from . import odds
    try:
        hz = odds.parse_hours(a.horizon)
    except ValueError as e:
        sys.exit(str(e))
    print(LV.report(c, mid, spr, cs_prof, cs_swing, cs_atr, a.side, a.entry, a.tp, equity, vol=K.vol(c), horizon_h=hz))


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
        print(session.art_direction())
    elif a.time:
        print(session.sketch_time())
    elif a.wait:
        print(session.sketch_wait(a.svg))
    elif a.preview:
        print(session.preview(a.svg))
    else:
        print(session.file_sketch(a.svg, title=a.title, caption=a.caption, medium=a.medium))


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
    p.add_argument("--interval", default="15m", help="swing-point bars (default 15m)")
    p.add_argument("--n", type=int, default=288, help="swing-point bar count (default 288 = 3 days of 15m)")
    p.add_argument("--days", type=float, default=5, help="volume-profile lookback in days (15m bars)")
    p.add_argument("--equity", type=float)
    p.add_argument("--horizon", default="1d", help="holding horizon for the noise odds (default 1d)")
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
    p.add_argument("--stop", type=float, required=True)
    p.add_argument("--tp", type=float)
    p.add_argument("--risk-pct", type=float, default=3.0, help=f"equity at risk if stopped (max {K.MAX_RISK_PCT})")
    p.add_argument("--lev", type=int, default=K.MAX_LEVERAGE)
    p.add_argument("--notional", type=float, help="optional cap on position value in $")
    p.add_argument("--thesis", required=True)
    p.add_argument("--low-rr", dest="low_rr", default="", help="reason for a TP closer than the stop (R:R < 1)")
    p.add_argument("--noise-ok", dest="noise_ok", default="", help="reason for a stop the horizon's noise likely takes")
    p.add_argument("--same-bet", dest="same_bet", default="", help="reason to put >5%% equity at risk in one bet")
    p.add_argument("--invalidation", default="")
    p.add_argument("--horizon", required=True, help="holding horizon, 5m..7d (e.g. 90m, 6h, 2d)")
    p.add_argument("--trigger", default="scheduled", help="scheduled | watcher | manual")
    p.add_argument("--journal-dry", action="store_true", help="journal a dry-run trade as a paper trade")
    p.set_defaults(f=cmd_open)
    p = sp.add_parser("limit", help="resting limit entry with exchange-side stop (+TP) attached, expires")
    p.add_argument("coin")
    p.add_argument("side", choices=["long", "short"])
    p.add_argument("--px", type=float, required=True, help="limit price (must rest: below ask for longs, above bid for shorts)")
    p.add_argument("--stop", type=float, required=True)
    p.add_argument("--tp", type=float)
    p.add_argument("--expires", default="8h", help="90m | 6h | 2d | ISO UTC time; desk cancels it after (max 7d)")
    p.add_argument("--risk-pct", type=float, default=3.0, help=f"equity at risk if stopped (max {K.MAX_RISK_PCT})")
    p.add_argument("--lev", type=int, default=K.MAX_LEVERAGE)
    p.add_argument("--notional", type=float, help="optional cap on position value in $")
    p.add_argument("--thesis", required=True)
    p.add_argument("--low-rr", dest="low_rr", default="", help="reason for a TP closer than the stop (R:R < 1)")
    p.add_argument("--noise-ok", dest="noise_ok", default="", help="reason for a stop the horizon's noise likely takes")
    p.add_argument("--same-bet", dest="same_bet", default="", help="reason to put >5%% equity at risk in one bet")
    p.add_argument("--invalidation", default="")
    p.add_argument("--horizon", required=True, help="holding horizon, 5m..7d (e.g. 90m, 6h, 2d)")
    p.add_argument("--trigger", default="scheduled", help="scheduled | watcher | manual")
    p.add_argument("--journal-dry", action="store_true", help="journal a dry-run order as a paper limit")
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
    p = sp.add_parser("stop", help="move stop and/or TP on an open position")
    p.add_argument("coin")
    p.add_argument("--stop", type=float)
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
    p.add_argument("--depth", default="QUICK", choices=["QUICK", "DEEP", "quick", "deep"], help="for lap")
    p.set_defaults(f=cmd_clock)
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
