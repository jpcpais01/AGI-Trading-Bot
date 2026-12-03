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


def enforce_kill(acct, st):
    if K.kill_switch(acct, st) and not st.get("killed"):
        st["killed"] = K.now_iso()
        K.save_state(st)
        if K.is_live():
            for p in acct.positions:
                K.close(p["coin"])
        return "KILL SWITCH TRIPPED: equity <= 60% of start. All positions flattened. Desk is locked."
    return None


# ------------------------------------------------------------------ commands
def cmd_status(a):
    st = K.load_state()
    acct = K.account()
    for m in sync(acct):
        print(m)
    k = enforce_kill(acct, st)
    if k:
        print(k)
        acct = K.account()
    start = st.get("start_equity")
    mode = "LIVE" if K.is_live() else ("DRY-RUN (reading real account)" if not acct.paper else "DRY-RUN (paper, no account)")
    print(f"mode: {mode}   time: {K.now_iso()}")
    dd = f"  vs start {(acct.equity / start - 1) * 100:+.1f}%" if start else ""
    print(f"equity: ${_fmt(acct.equity)}{dd}   kill at: ${_fmt(start * 0.6) if start else 'n/a (run init)'}")
    if st.get("killed"):
        print(f"!! DESK LOCKED by kill switch at {st['killed']}")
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


def cmd_open(a):
    st = K.load_state()
    acct = K.account()
    sync(acct)
    if enforce_kill(acct, st):
        sys.exit("kill switch active")
    try:
        p = K.plan_trade(a.coin, a.side, a.stop, a.tp, a.risk_pct, a.lev, a.notional, acct, st)
    except K.RiskError as e:
        sys.exit(f"REJECTED by risk engine: {e}")
    rr = abs(p.tp - p.entry) / abs(p.entry - p.stop) if p.tp else None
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
    })
    K.write_trades(rows)
    print(f"journaled as trade #{rows[-1]['id']}")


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
        for p in acct.positions:
            fill = K.close(p["coin"])
            _journal_close(p["coin"], "manual kill: " + a.reason, fill)
            print("flattened", p["coin"])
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
    p.add_argument("--invalidation", default="")
    p.add_argument("--horizon", default="")
    p.add_argument("--trigger", default="scheduled", help="scheduled | watcher | manual")
    p.add_argument("--journal-dry", action="store_true", help="journal a dry-run trade as a paper trade")
    p.set_defaults(f=cmd_open)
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
    a = ap.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    main()
