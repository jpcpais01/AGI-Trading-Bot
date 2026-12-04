"""python -m poly <command>: the Polymarket council's tools (design: https://claude.ai/artifact/HTSezkDj5G186S8S3eWGiE).

Phase 1 (blind) commands print no market prices: clock, scan, lint, forecast, status, score --blind.
Phase 2 (after the council's number is written): reveal, size, review, status --sighted, score.
Housekeeping (network, any time; they print counts only): mark, resolve.
Paper mode only: tickets fill on paper at a conservative price. Nothing here can place an order.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

from . import book as B
from . import config as C
from . import ledger as L
from . import scan as S
from . import score as SC
from . import clock, sealed, wall


def _session(args) -> str:
    if getattr(args, "session", None):
        return args.session
    p = sealed.latest()
    if not p:
        sys.exit("no sealed session yet: run `python -m poly scan` first")
    return p.stem


def _snapshot(session: str) -> dict:
    p = sealed.path_for(session)
    if not p.exists():
        sys.exit(f"no sealed snapshot for session {session}")
    return sealed.unseal(p)


def _market(snap: dict, market: str) -> dict:
    m = snap["markets"].get(str(market)) or next((x for x in snap["markets"].values() if x.get("slug") == market), None)
    if not m:
        sys.exit(f"market {market} is not in session {snap.get('session')}'s snapshot")
    return m


def _quote(m: dict) -> B.Quote:
    return B.Quote(bid=m["bid"], ask=m["ask"], tick=m.get("tick") or 0.01, min_size=m.get("min_size") or 5.0,
                   fee_rate=m.get("fee_rate") or 0.0, fee_exp=m.get("fee_exp") or 1.0)


def _live(m: dict, q: B.Quote) -> B.Quote:
    """Re-quote the YES token from the live CLOB book (phase 2 only)."""
    if not m.get("tokens"):
        return q
    b = S.fetch_book(m["tokens"][0])
    if b["bid"] is None or b["ask"] is None:
        return q
    return B.Quote(bid=b["bid"], ask=b["ask"], tick=b["tick"] or q.tick, min_size=b["min_size"] or q.min_size,
                   fee_rate=q.fee_rate, fee_exp=q.fee_exp)


def _pct(x) -> str:
    return "-" if x is None else f"{x * 100:.1f}%"


def _held() -> dict:
    acct = L.account(L.tickets(), L.outcomes())
    return acct


# ---- phase 1: blind ----

def cmd_scan(args):
    now = time.time()
    markets = json.loads(Path(args.from_file).read_text()) if args.from_file else S.fetch_markets(now=now)
    session = args.session or sealed.session_id(now)
    keep = {m for m, _ in _held()["positions"]}
    agenda, counts = S.pick(markets, n=args.n, now=now, keep=tuple(keep))
    pool = [m for m in markets if S.eligible(m, now)[0] or str(m.get("id")) in keep]
    snap = S.snapshot(pool, agenda, session)
    path = sealed.seal(snap, session)
    sibs = S.siblings_of(markets)
    sheets = []
    for m in agenda:
        me = m.get("groupItemTitle") or m.get("question")
        others = [q for q in sibs.get(S.event_of(m).get("id"), []) if q != me]
        sh = S.sheet(m, others or None, now)
        if args.clarify:
            sh["clarifications"] = S.fetch_clarifications(str(m["id"]))
        sh["held"] = str(m.get("id")) in keep
        sheets.append(sh)
    folder = C.RESEARCH / session
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "markets.md").write_text(S.render(sheets))
    (folder / "markets.jsonl").write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in sheets))
    lanes: dict = {}
    for s in sheets:
        lanes[s["lane"]] = lanes.get(s["lane"], 0) + 1
    print(f"Session {session} · read {len(markets)} markets · eligible {counts.get('eligible', 0)}"
          f" · agenda {len(agenda)} ({', '.join(f'{k} {v}' for k, v in sorted(lanes.items()))})")
    print(f"Sealed: {path} (scripts only)")
    print(f"Sheets: {folder / 'markets.md'}")
    for i, s in enumerate(sheets, 1):
        tag = " · HELD, due for review" if s["held"] else ""
        print(f"  {i}. [{s['lane']}] {s.get('question')} · {s.get('days_left', '?')} days · id {s.get('id')}{tag}")
    skipped = {k: v for k, v in counts.items() if k not in ("eligible", "held")}
    if skipped:
        print("Skipped: " + ", ".join(f"{k} {v}" for k, v in sorted(skipped.items(), key=lambda kv: -kv[1])))


def cmd_lint(args):
    session = _session(args)
    r = wall.lint_session(session)
    held = "; ".join(f"card {cid}: {', '.join(k)}" for cid, k in r["held"]) or "none"
    print(f"Lint {session}: {r['cards']} cards, {r['clean']} clean, {len(r['held'])} held ({held})")
    if not r["sealed"]:
        print("WARNING: no sealed snapshot for this session, so the market's own price was not looked for.")
    print(f"The council reads only {C.RESEARCH / session / 'cards.clean.jsonl'}")


def _parse_seats(text: str) -> dict:
    seats = {}
    for part in text.split(","):
        if "=" not in part:
            continue
        name, value = part.rsplit("=", 1)
        v = float(value.strip().rstrip("%"))
        seats[name.strip()] = v / 100 if v > 1 else v
    if not seats or not all(0 < v < 1 for v in seats.values()):
        sys.exit("--seats takes name=probability pairs, e.g. 'Actuary=0.30,Quant=0.35' (each between 0 and 1)")
    return seats


def cmd_forecast(args):
    session = _session(args)
    snap = _snapshot(session)
    m = _market(snap, args.market)
    seats = _parse_seats(args.seats)
    q_blind = statistics.median(seats.values())
    spread = max(seats.values()) - min(seats.values())
    fid = f"{session}:{m['id']}"
    L.append(C.FORECASTS, {"id": fid, "session": session, "market": m["id"], "question": m.get("question"),
                           "lane": m.get("lane"), "end": m.get("end"), "seats": seats, "q_blind": q_blind,
                           "spread": spread, "p_mid": m.get("mid"), "why": args.why})
    L.append(C.NOTES / "estimates.jsonl", {"id": fid, "session": session, "market": m["id"],
                                           "question": m.get("question"), "seats": seats, "q_blind": q_blind,
                                           "spread": spread, "why": args.why})
    print(f"Recorded the blind number for {m.get('question')}: {_pct(q_blind)} "
          f"(seats {_pct(min(seats.values()))} to {_pct(max(seats.values()))}, spread {spread * 100:.0f} points)")


def _state() -> dict:
    try:
        return json.loads(C.STATE.read_text())
    except (OSError, ValueError):
        return {}


def _save_state(state: dict) -> None:
    C.STATE.parent.mkdir(parents=True, exist_ok=True)
    C.STATE.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")


def cmd_pause(args):
    st = _state()
    st["paused"] = args.reason
    _save_state(st)
    print(f"PAUSED: {args.reason}. Nothing new is sized until João lifts it (`python -m poly resume`).")


def cmd_resume(args):
    st = _state()
    st.pop("paused", None)
    _save_state(st)
    print("Resumed.")


def cmd_clock(args):
    print({"start": clock.start, "stop": clock.stop, "done": clock.done}.get(args.action, lambda: clock.lap(args.depth))())


def cmd_status(args):
    st = _state()
    if st.get("paused"):
        print(f"PAUSED: {st['paused']}")
    print(f"Mode: {st.get('mode', 'paper').upper()}")
    acct = _held()
    fc = L.forecasts()
    outs = L.outcomes()
    open_tix = [t for t in L.tickets() if t.get("status") == "open"]
    if not args.sighted:
        print(f"Paper account: cash ${acct['cash']:.2f} · {len(acct['positions'])} open positions · "
              f"{len(open_tix)} resting orders · {len(fc)} forecasts, {sum(1 for f in fc if str(f['market']) in outs)}"
              f" resolved")
        for (market, side), p in acct["positions"].items():
            last = next((f for f in reversed(fc) if str(f["market"]) == market), {})
            print(f"  held: {last.get('question', market)} ({side}) · our last blind number {_pct(last.get('q_blind'))}")
        return
    mk = L.marks()
    nav = acct["cash"]
    print(f"Paper account (sighted): cash ${acct['cash']:.2f} · realized P&L ${acct['realized']:+.2f}")
    for (market, side), p in acct["positions"].items():
        mid = mk.get(market, [(None, None)])[-1][1]
        value = p["shares"] * (mid if side == "YES" else 1 - mid) if mid is not None else p["cost"]
        nav += value
        print(f"  {market} {side} {p['shares']:g} sh · cost ${p['cost']:.2f} · now ${value:.2f} "
              f"({value - p['cost']:+.2f}) · {p['kind']}")
    print(f"NAV ${nav:.2f} ({(nav / C.START_CASH - 1) * 100:+.1f}% since start)")
    if nav < C.START_CASH * (1 - C.PAUSE_DRAWDOWN) and not st.get("paused"):
        st["paused"] = f"NAV ${nav:.2f} is more than {C.PAUSE_DRAWDOWN:.0%} under the start"
        _save_state(st)
        print(f"PAUSED: {st['paused']}. João decides what happens next.")


# ---- phase 2: sighted ----

def cmd_reveal(args):
    session = _session(args)
    snap = _snapshot(session)
    ids = [args.market] if args.market else snap.get("agenda", [])
    fc = {str(f["market"]): f for f in L.forecasts() if f.get("session") == session}
    print(f"REVEAL {session} (sealed {snap.get('taken')}). Phase 2: the council's blind numbers are already written.")
    for mid_id in ids:
        m = _market(snap, mid_id)
        q = _quote(m)
        if args.live:
            q = _live(m, q)
        f = fc.get(str(m["id"]), {})
        ours = f.get("q_blind")
        gap = f" · ours {_pct(ours)} · gap {(ours - q.mid) * 100:+.1f} points" if ours is not None else ""
        print(f"- {m.get('question')} [{m.get('lane')}] id {m['id']}")
        print(f"    YES bid {q.bid:.3f} / ask {q.ask:.3f} (mid {q.mid:.3f}, last {m.get('last')}) · spread "
              f"{q.spread * 100:.1f} · fee {q.fee_rate:g} · min {q.min_size:g} sh · tick {q.tick:g}{gap}")
        print(f"    moved {(m.get('move1d') or 0) * 100:+.1f} points in a day, {(m.get('move1w') or 0) * 100:+.1f} "
              f"in a week · 24h volume ${m.get('volume24h') or 0:,.0f} · liquidity ${m.get('liquidity') or 0:,.0f}")


def _forecast_row(session: str, market: str) -> dict:
    rows = [f for f in L.forecasts() if f.get("id") == f"{session}:{market}"]
    if not rows:
        sys.exit(f"no blind forecast for market {market} in session {session}: phase 1 comes first")
    return rows[-1]


def cmd_size(args):
    session = _session(args)
    snap = _snapshot(session)
    m = _market(snap, args.market)
    quote = _live(m, _quote(m)) if args.live else _quote(m)
    f = _forecast_row(session, m["id"])
    q_inf = args.q_informed if args.q_informed is not None else f["q_blind"]
    q_inf = q_inf / 100 if q_inf > 1 else q_inf
    q = B.blend(q_inf, quote.mid)
    if _state().get("paused"):
        sys.exit(f"PAUSED ({_state()['paused']}): nothing new is sized until João lifts it")
    acct = _held()
    bk = L.sizing_book(acct)
    group = args.group or m.get("event") or None
    plan = B.plan(q, quote, bk, str(m["id"]), group=group, kind=args.kind, seat_spread=f.get("spread", 0.0),
                  taker=args.taker)
    print(f"{m.get('question')}: blind {_pct(f['q_blind'])} · informed {_pct(q_inf)} · market {_pct(quote.mid)} "
          f"· blend {_pct(q)}")
    if plan.ok:
        print(f"TRADE {plan.reason} · ${plan.notional:.2f} ({plan.notional / bk.nav:.1%} of NAV) · edge "
              f"{plan.net * 100:.1f} points after costs · full Kelly {plan.kelly:.1%}")
    else:
        print(f"PASS: {plan.reason}")
    if args.record:
        L.append(C.FORECASTS, {"id": f["id"], "q_informed": q_inf, "q_blend": q, "p_reveal": quote.mid,
                               "decision": plan.reason if plan.ok else f"PASS: {plan.reason}",
                               "kind": args.kind})
        if plan.ok:
            n = sum(1 for t in L.tickets() if str(t.get("market")) == str(m["id"])) + 1
            fill = max(plan.price, plan.mid) if plan.maker else plan.price
            t = L.append(C.TICKETS, {"id": f"{session}:{m['id']}:{n}", "session": session, "market": str(m["id"]),
                                     "question": m.get("question"), "group": group, "lane": m.get("lane"),
                                     "side": plan.side, "action": "BUY", "kind": args.kind, "price": plan.price,
                                     "shares": plan.shares, "fee": plan.fee, "maker": plan.maker, "mode": "paper",
                                     "status": "filled", "fill_price": fill, "exit": args.exit,
                                     "q": plan.q, "mid": plan.mid})
            print(f"Recorded paper ticket {t['id']}: filled at {fill:.3f} (paper fills at the mid for a maker)")
        else:
            print("Recorded the informed estimate and the pass.")


def cmd_review(args):
    """A held position after the blind re-estimate: HOLD, SELL as a maker, or EXIT (design section 8)."""
    session = _session(args)
    snap = _snapshot(session)
    m = _market(snap, args.market)
    quote = _live(m, _quote(m)) if args.live else _quote(m)
    acct = _held()
    sides = [side for (mk, side) in acct["positions"] if mk == str(m["id"])]
    if not sides:
        sys.exit(f"no open position in market {m['id']}")
    side = sides[0]
    pos = acct["positions"][(str(m["id"]), side)]
    f = _forecast_row(session, m["id"])
    q_inf = args.q_informed if args.q_informed is not None else f.get("q_informed", f["q_blind"])
    q = B.blend(q_inf, quote.mid)
    verdict, price, edge = B.review(q, quote, side)
    print(f"{m.get('question')} ({side}, {pos['shares']:g} sh): blend {_pct(q)} vs market {_pct(quote.mid)} · "
          f"edge {edge * 100:+.1f} points on our side · {verdict}" + (f" at {price:.3f}" if price else ""))
    if pos.get("kind") == "catalyst" and pos.get("exit"):
        print(f"  catalyst exit plan: {pos['exit']}")
    if args.record and verdict in ("SELL", "EXIT"):
        bid, ask = quote.of(side)
        mid = (bid + ask) / 2
        taker = verdict == "EXIT" and price <= bid + 1e-9
        fee = B.taker_fee(price, quote.fee_rate, quote.fee_exp) if taker else 0.0
        fill = price if taker else min(price, mid)
        n = sum(1 for t in L.tickets() if str(t.get("market")) == str(m["id"])) + 1
        L.append(C.TICKETS, {"id": f"{session}:{m['id']}:{n}", "session": session, "market": str(m["id"]),
                             "question": m.get("question"), "side": side, "action": "SELL", "kind": pos["kind"],
                             "price": price, "shares": pos["shares"], "fee": fee, "maker": not taker,
                             "mode": "paper", "status": "filled", "fill_price": fill, "why": verdict})
        print(f"Recorded a paper {verdict} of {pos['shares']:g} shares at {fill:.3f}.")


def cmd_score(args):
    fc = L.forecasts()
    outs = L.outcomes()
    s = SC.summary(fc, outs)
    print(f"Forecasts: {len(fc)} · resolved {s['resolved']}")
    for key, label in (("q_blind", "blind"), ("q_informed", "informed"), ("q_blend", "blend"), ("p_mid", "market")):
        if key in s:
            print(f"  {label:9s} Brier {s[key]['brier']:.4f} · log loss {s[key]['logloss']:.4f} (n {s[key]['n']})")
    if "skill_vs_market" in s:
        print(f"  skill vs the market: {s['skill_vs_market']:+.1%} (positive: our blind number beat the price)")
    for lane, v in sorted(s.get("lanes", {}).items()):
        print(f"  lane {lane}: n {v['n']} · ours {v['brier_ours']:.4f} vs market {v['brier_market']:.4f}")
    for seat, v in sorted(s.get("seats", {}).items(), key=lambda kv: kv[1]["brier"]):
        print(f"  seat {seat}: Brier {v['brier']:.4f} (n {v['n']})")
    bt = s.get("blend_test", {})
    if bt.get("ok"):
        print(f"  blend test: our weight {bt['w_ours']:+.2f} (se {bt['se']:.2f}, one-sided p {bt['p_one_sided']:.3f})"
              f" · market weight {bt['w_market']:+.2f}")
    elif s["resolved"]:
        print(f"  blend test: not yet ({bt.get('why', 'too few')})")
    for b, n, q, y in s.get("calibration", []):
        print(f"  calibration {b}: n {n} · said {q:.0%} · happened {y:.0%}")
    if args.blind:
        return                    # phase 1 may see our calibration record, never money or prices
    tix = L.tickets()
    acct = L.account(tix, outs)
    mk = L.marks()
    trades = []
    for t in tix:
        if t.get("status") != "filled" or t.get("action") != "BUY" or str(t["market"]) not in mk:
            continue
        later = [mid for ts, mid in mk[str(t["market"])] if ts > t["ts"]]
        if later:
            close = later[-1] if t["side"] == "YES" else 1 - later[-1]
            trades.append((float(t["fill_price"]) + float(t.get("fee") or 0), close))
    c = SC.clv(trades)
    print(f"Money: cash ${acct['cash']:.2f} · realized ${acct['realized']:+.2f} · {len(acct['positions'])} open")
    if c.get("n"):
        print(f"  closing-line value: {c['mean'] * 100:+.2f} points per share over {c['n']} trades (t {c['t']:.2f})")
    pool = []
    for p in sorted(C.SEALED.glob("*.sealed")) if C.SEALED.exists() else []:
        pool += list(sealed.unseal(p).get("markets", {}).values())
    base = SC.baseline(pool, outs)
    print(f"  dumb baseline (No on every 5-15c long shot, $2 each): {base['bets']} settled, {base['open']} open, "
          f"P&L ${base['pnl']:+.2f}")


# ---- housekeeping: network, counts only ----

def cmd_mark(args):
    acct = _held()
    ids = {m for m, _ in acct["positions"]} | {str(f["market"]) for f in L.forecasts()}
    outs = L.outcomes()
    n = 0
    for mid_id in sorted(ids - set(outs)):
        try:
            m = S.fetch_market(mid_id)
        except Exception:
            continue
        q = S.quote(m)
        if q["mid"] is not None:
            L.append(C.MARKS, {"market": mid_id, "mid": q["mid"], "bid": q["bid"], "ask": q["ask"]})
            n += 1
    print(f"Marked {n} markets")


def cmd_resolve(args):
    outs = L.outcomes()
    now = time.time()
    ids = {str(f["market"]) for f in L.forecasts()} | {str(t["market"]) for t in L.tickets()}
    for p in sorted(C.SEALED.glob("*.sealed")) if C.SEALED.exists() else []:
        for m in sealed.unseal(p).get("markets", {}).values():
            end = S._time(m.get("end"))
            if end is not None and end < now:
                ids.add(str(m["id"]))
    todo = sorted(ids - set(outs))[: args.limit]
    found = 0
    for mid_id in todo:
        try:
            y = S.outcome(S.fetch_market(mid_id))
        except Exception:
            continue
        if y is not None:
            L.append(C.OUTCOMES, {"market": mid_id, "outcome": y})
            found += 1
    print(f"Checked {len(todo)} markets, {found} newly resolved")


def sketch(rest: list[str]) -> int:
    """The equity desk's painter, pointed at the council's own journal, folder and branch."""
    import os
    import subprocess
    env = {**os.environ, "DESK_JOURNAL": str(C.JOURNAL), "DESK_SKETCH_SHARED": "/mnt/project-files/poly-sketches",
           "DESK_SKETCH_REPO": "https://github.com/jpcpais01/AGI-Trading-Bot/blob/claude/poly-journal"}
    return subprocess.run([sys.executable, "-m", "desk", "sketch", *rest], env=env, cwd=C.ROOT).returncode


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m poly", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("scan", help="pick the agenda, seal the prices, write blind sheets (no prices printed)")
    p.add_argument("--from", dest="from_file", help="a saved Gamma /markets JSON list instead of the network")
    p.add_argument("--session")
    p.add_argument("--n", type=int, default=8, help="markets on the agenda (design: 6-10)")
    p.add_argument("--clarify", action="store_true", help="fetch each agenda market's clarifications")
    p.set_defaults(fn=cmd_scan)

    p = sub.add_parser("lint", help="the odds lint over the Censor's fact cards")
    p.add_argument("--session")
    p.set_defaults(fn=cmd_lint)

    p = sub.add_parser("forecast", help="record the council's sealed finals (phase 1's last step)")
    p.add_argument("--session")
    p.add_argument("--market", required=True)
    p.add_argument("--seats", required=True, help="'Actuary=0.30,Beat reporter=0.35,...'")
    p.add_argument("--why", default="", help="the council's reasons in a line (blind-safe notes)")
    p.set_defaults(fn=cmd_forecast)

    p = sub.add_parser("status", help="blind: cash and counts; --sighted: positions and P&L (phase 2)")
    p.add_argument("--sighted", action="store_true")
    p.set_defaults(fn=cmd_status)

    p = sub.add_parser("reveal", help="PHASE 2: show the sealed prices next to our blind numbers")
    p.add_argument("--session")
    p.add_argument("--market")
    p.add_argument("--live", action="store_true", help="re-quote from the live order book")
    p.set_defaults(fn=cmd_reveal)

    for name, fn, helptext in (("size", cmd_size, "PHASE 2: blend, edge, quarter-Kelly inside the caps"),
                               ("review", cmd_review, "PHASE 2: a held position: HOLD, SELL or EXIT")):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("--session")
        p.add_argument("--market", required=True)
        p.add_argument("--q-informed", type=float, help="the council's number after phase 2's research")
        p.add_argument("--live", action="store_true")
        p.add_argument("--record", action="store_true", help="write the decision and the paper ticket")
        if name == "size":
            p.add_argument("--kind", choices=("hold", "catalyst"), default="hold")
            p.add_argument("--taker", action="store_true", help="cross the spread (default: rest as a maker)")
            p.add_argument("--group", help="the linked group for the 20%% cap (default: the event)")
            p.add_argument("--exit", default="", help="a catalyst's exit plan, written before entry")
        p.set_defaults(fn=fn)

    p = sub.add_parser("clock", help="the council's clock and lock: start | lap | stop | done")
    p.add_argument("action", choices=("start", "lap", "stop", "done"))
    p.add_argument("--depth", default="DAILY", choices=("DAILY", "EVENT"))
    p.set_defaults(fn=cmd_clock)
    p = sub.add_parser("pause", help="João's switch: nothing new is sized")
    p.add_argument("--reason", required=True)
    p.set_defaults(fn=cmd_pause)
    p = sub.add_parser("resume", help="lift the pause (João only)")
    p.set_defaults(fn=cmd_resume)

    p = sub.add_parser("score", help="the scorecard: forecasts, money, closing-line value, the dumb baseline")
    p.add_argument("--blind", action="store_true", help="the forecast record only (phase 1 may read it)")
    p.set_defaults(fn=cmd_score)
    sub.add_parser("sketch", help="the painter: --brief | --wait | --preview | FILE (as `desk sketch`)")
    p = sub.add_parser("mark", help="network: record today's mid of every forecast market")
    p.set_defaults(fn=cmd_mark)
    p = sub.add_parser("resolve", help="network: record outcomes of ended markets")
    p.add_argument("--limit", type=int, default=400)
    p.set_defaults(fn=cmd_resolve)

    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["sketch"]:
        sys.exit(sketch(argv[1:]))
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
