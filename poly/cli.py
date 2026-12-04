"""python -m poly <command>: the Polymarket council's tools (design: https://claude.ai/artifact/HTSezkDj5G186S8S3eWGiE).

Phase 1 (blind) commands print no market prices: clock, scan, lint, forecast, status, score --blind.
Phase 2 (after the council's number is written): reveal, past, size, review, correct, status --sighted, score, card.
Housekeeping (network, any time; they print counts only): sync, mark, resolve.
Paper mode: tickets fill on paper at a conservative price. Live mode (`live --wallet`): tickets are orders that the
executor on João's computer places (poly/executor.py); `sync` books their fills from the wallet's public trades.
Nothing in the cloud holds a key or can place an order.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
import time
from pathlib import Path

from . import book as B
from . import config as C
from . import ledger as L
from . import live as LV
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
    """The current mode's book: paper from START_CASH, live from the wallet's cash at go-live."""
    st = _state()
    mode = st.get("mode", "paper")
    return L.account(L.tickets(), L.outcomes(), start=st.get("start_cash") if mode == "live" else None, mode=mode)


def _cents_down(shares: float) -> float:
    return math.floor(shares * 100 + 1e-6) / 100


def _busy(market: str) -> list[dict]:
    return [t for t in L.tickets() if str(t.get("market")) == str(market) and L.resting(t) > 0]


# ---- phase 1: blind ----

def _event_agenda(args, keep: set) -> tuple[list[dict], list[dict], dict, dict]:
    """`scan --markets`: the EVENT council's agenda is the named markets (the ones the watcher saw move), each still
    open and still held; nothing else is scanned. Returns (markets, agenda, siblings, counts)."""
    ids = [x for x in re.split(r"[,\s]+", args.markets) if x]
    if args.from_file:
        everything = json.loads(Path(args.from_file).read_text())
        markets = [m for m in everything if str(m.get("id")) in ids]
        sibs = S.siblings_of(everything)
    else:
        markets = S.fetch_markets_by_id(ids)
        sibs = {}
        for ev in {S.event_of(m).get("id") for m in markets} - {None}:
            sibs[ev] = S.fetch_event_outcomes(str(ev))
    found = {str(m.get("id")): m for m in markets}
    agenda, counts = [], {}
    for i in ids:
        m = found.get(i)
        why = ("closed or not found" if m is None or m.get("closed") or not m.get("active") else
               "not held" if i not in keep else "")
        counts[why or "held"] = counts.get(why or "held", 0) + 1
        if why:
            print(f"  dropped market {i}: {why}" + (" (`poly resolve` books a settled one)" if m is None else ""))
        else:
            agenda.append(m)
    return markets, agenda, sibs, counts


def cmd_scan(args):
    now = time.time()
    session = args.session or sealed.session_id(now)
    keep = {m for m, _ in _held()["positions"]}
    if args.markets:
        markets, agenda, sibs, counts = _event_agenda(args, keep)
        if not agenda:
            print("No market left to re-estimate: nothing sealed.")
            return
        pool = agenda
    else:
        markets = json.loads(Path(args.from_file).read_text()) if args.from_file else S.fetch_markets(now=now)
        agenda, counts = S.pick(markets, n=args.n, now=now, keep=tuple(keep))
        pool = [m for m in markets if S.eligible(m, now)[0] or str(m.get("id")) in keep]
        sibs = S.siblings_of(markets)
        if not args.from_file:
            # The fetch holds only the busiest ~2,000 markets, so an event's quieter outcomes were missing from the
            # sheets (Dec 4 19:14: Dust II's sheet named one other map of six, NiP's five other teams of eleven).
            # Each agenda event's full list of open outcomes comes from the event itself: names only, no prices.
            for ev in {S.event_of(m).get("id") for m in agenda} - {None}:
                sibs[ev] = S.fetch_event_outcomes(str(ev)) or sibs.get(ev, [])
    snap = S.snapshot(pool, agenda, session)
    path = sealed.seal(snap, session)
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
    mix = ", ".join(f"{k} {v}" for k, v in sorted(lanes.items()))
    if args.markets:
        print(f"Session {session} · EVENT · agenda {len(agenda)} of the {sum(counts.values())} named markets ({mix})")
    else:
        print(f"Session {session} · read {len(markets)} markets · eligible {counts.get('eligible', 0)}"
              f" · agenda {len(agenda)} ({mix})")
    print(f"Sealed: {path} (scripts only)")
    print(f"Sheets: {folder / 'markets.md'}")
    for i, s in enumerate(sheets, 1):
        tag = " · HELD, due for review" if s["held"] else ""
        print(f"  {i}. [{s['lane']}] {s.get('question')} · {s.get('days_left', '?')} days · id {s.get('id')}{tag}")
    skipped = {k: v for k, v in counts.items() if k not in ("eligible", "held")}
    if skipped and not args.markets:          # an EVENT scan named each dropped market above
        print("Skipped: " + ", ".join(f"{k} {v}" for k, v in sorted(skipped.items(), key=lambda kv: -kv[1])))


def cmd_lint(args):
    session = _session(args)
    r = wall.lint_session(session)
    held = "; ".join(f"card {cid}: {', '.join(k)}" for cid, k in r["held"]) or "none"
    print(f"Lint {session}: {r['cards']} cards, {r['clean']} clean, {len(r['held'])} held ({held})"
          f" · {r['files']} Censor file(s)")
    if not r["files"]:
        print(f"WARNING: no cards: the Censor writes them to {C.LEDGER / 'censor' / session}/cards*.jsonl")
    if r["blind_folder"]:
        print("WARNING: the unlinted cards sit in the blind folder: the Censor writes to ledger/censor/<session>/")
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
    live = st.get("mode") == "live"
    if st.get("paused"):
        print(f"PAUSED: {st['paused']}")
    print(f"Mode: {st.get('mode', 'paper').upper()}" + (f" · wallet {st.get('wallet')}" if live else ""))
    acct = _held()
    fc = L.forecasts()
    outs = L.outcomes()
    resting = [t for t in L.tickets() if L.resting(t) > 0]
    if not args.sighted:
        print(f"{'Live account (ledger)' if live else 'Paper account'}: cash ${acct['cash']:.2f} · "
              f"{len(acct['positions'])} open positions · {len(resting)} orders resting · {len(fc)} forecasts, "
              f"{sum(1 for f in fc if str(f['market']) in outs)} resolved")
        for (market, side), p in acct["positions"].items():
            last = next((f for f in reversed(fc) if str(f["market"]) == market), {})
            print(f"  held: {last.get('question', market)} ({side}) · our last blind number {_pct(last.get('q_blind'))}")
        return
    mk = L.marks()
    nav = acct["cash"]
    start = float(st.get("start_cash") or C.START_CASH) if live else C.START_CASH
    print(f"{'Live' if live else 'Paper'} account (sighted): cash ${acct['cash']:.2f} · realized P&L "
          f"${acct['realized']:+.2f} · ${acct['reserved']:.2f} reserved by {len(resting)} resting orders")
    for (market, side), p in acct["positions"].items():
        mid = mk.get(market, [(None, None)])[-1][1]
        value = p["shares"] * (mid if side == "YES" else 1 - mid) if mid is not None else p["cost"]
        nav += value
        print(f"  {market} {side} {p['shares']:g} sh · cost ${p['cost']:.2f} · now ${value:.2f} "
              f"({value - p['cost']:+.2f}) · {p['kind']}")
    for t in resting:
        print(f"  resting: {t['id']} {t['action']} {L.resting(t):g} {t['side']} @ {float(t['price']):.3f} until "
              f"{t.get('expires')}{_book_check(t)}")
    if live and st.get("wallet"):
        nav = _wallet_view(st["wallet"], acct, nav)
    print(f"NAV ${nav:.2f} ({(nav / start - 1) * 100:+.1f}% since start)")
    if nav < start * (1 - C.PAUSE_DRAWDOWN) and not st.get("paused"):
        st["paused"] = f"NAV ${nav:.2f} is more than {C.PAUSE_DRAWDOWN:.0%} under the start"
        _save_state(st)
        print(f"PAUSED: {st['paused']}. João decides what happens next.")


PLACE_MINUTES = 20   # the server places a ticket on its next timer run after the journal push (1-10 min)


def _book_check(t: dict, now: float | None = None) -> str:
    """Whether a live order shows in the public book: a level at its price, on its side, holding at least the shares
    it still rests. The executor never reports back, so this is how a cloud session sees that the server placed it.
    The book merges every maker at a price, so it is evidence, not proof."""
    if t.get("mode") != "live" or not t.get("token"):
        return ""
    now = time.time() if now is None else now
    try:
        b = S.fetch_book(str(t["token"]))
    except Exception as e:
        return f" · public book unreadable ({type(e).__name__})"
    px, left = float(t["price"]), L.resting(t, now)
    sizes = [float(x["size"]) for x in (b["bids"] if t.get("action") == "BUY" else b["asks"])
             if abs(float(x["price"]) - px) < 1e-6]
    if sizes and max(sizes) >= left - 1e-6:
        return " · in the public book"
    if sizes:
        return (f" · the public book holds only {max(sizes):g} of its {left:g} at its price: part may have filled "
                f"(`poly sync` books it)")
    if t.get("post_only") is False:          # bought at the ask: it fills at once and leaves nothing in the book
        return (" · bought at the ask: once the server places it, it fills at once and shows in the wallet below, "
                "not in the book (`poly sync` books it)")
    age = (now - (LV.ts(t.get("ts")) or now)) / 60
    if age < PLACE_MINUTES:
        return f" · not in the public book yet ({age:.0f} min old: the server places it after the journal push)"
    return (" · NOT in the public book: it filled (`poly sync` books it), was taken down, or the server never placed "
            "it (was the journal pushed? is the server's timer running?)")


def _wallet_view(wallet: str, acct: dict, ledger_nav: float) -> float:
    """The wallet's own truth next to the ledger: cash, every position, João's manual ones, claimable winnings."""
    try:
        cash, held = LV.cash(wallet), LV.positions(wallet)
    except Exception as e:
        print(f"Wallet: unreadable right now ({type(e).__name__}); NAV from the ledger")
        return ledger_nav
    mine = {(str(p.get("condition_id") or "").lower(), 0 if side == "YES" else 1): p
            for (_m, side), p in acct["positions"].items()}
    value = sum(w["value"] for w in held)
    print(f"Wallet: cash ${cash:.2f} pUSD · {len(held)} positions worth ${value:.2f}" if cash is not None else
          f"Wallet: cash unreadable (no Polygon node answered) · {len(held)} positions worth ${value:.2f}")
    for w in held:
        p = mine.get((w["condition_id"], w["outcome_index"]))
        tag = "" if p else " [MANUAL: not the council's]"
        if p and abs(p["shares"] - w["shares"]) > 0.05:
            tag = f" [the ledger has {p['shares']:g} sh]"
        if w["redeemable"]:
            tag += " [resolved: claim it on polymarket.com]"
        print(f"  wallet: {(w['title'] or '')[:60]} · {w['outcome']} {w['shares']:g} sh · value ${w['value']:.2f}{tag}")
    return cash + value if cash is not None else ledger_nav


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
    st = _state()
    live = st.get("mode") == "live"
    if st.get("paused"):
        sys.exit(f"PAUSED ({st['paused']}): nothing new is sized until João lifts it")
    if live and _busy(m["id"]):
        sys.exit(f"order {_busy(m['id'])[0]['id']} is still resting on this market: cancel it first "
                 f"(python -m poly cancel --ticket ID)")
    if live and args.record and (not m.get("condition_id") or len(m.get("tokens") or []) < 2):
        sys.exit("this market's snapshot has no condition id or tokens, so its fills could not be found: rescan")
    acct = _held()
    bk = L.sizing_book(acct)
    group = args.group or m.get("event") or None
    how = "make" if args.maker else "take" if args.taker else "best"
    plan = B.entry(q, quote, bk, str(m["id"]), group=group, kind=args.kind, seat_spread=f.get("spread", 0.0),
                   how=how)
    print(f"{m.get('question')}: blind {_pct(f['q_blind'])} · informed {_pct(q_inf)} · market {_pct(quote.mid)} "
          f"· blend {_pct(q)}")
    if plan.take_why:
        print(f"At the ask: {plan.take_why}; a bid resting inside the spread is tried instead")
    if plan.ok:
        print(f"TRADE {plan.reason} · ${plan.notional:.2f} ({plan.notional / bk.nav:.1%} of NAV) · edge "
              f"{plan.net * 100:.1f} points after costs · full Kelly {plan.kelly:.1%}")
    else:
        print(f"PASS: {plan.reason}")
    if args.chair_pass and not args.chair_pass.strip():
        sys.exit("--chair-pass needs the reason, in words")
    chair = args.chair_pass.strip() if args.chair_pass else ""
    if chair:
        print(f"PASS (chair): {chair}" + ("" if plan.ok else " (the tool passed too)"))
    if args.record:
        decision = (f"PASS (chair): {chair}" + (f" [the tool: TRADE {plan.reason}]" if plan.ok else
                                                 f" [the tool: PASS: {plan.reason}]") if chair
                    else plan.reason if plan.ok else f"PASS: {plan.reason}")
        L.append(C.FORECASTS, {"id": f["id"], "q_informed": q_inf, "q_blend": q, "p_reveal": quote.mid,
                               "decision": decision, "kind": args.kind})
        if plan.ok and not chair:
            n = sum(1 for t in L.tickets() if str(t.get("market")) == str(m["id"])) + 1
            base = {"id": f"{session}:{m['id']}:{n}", "session": session, "market": str(m["id"]),
                    "question": m.get("question"), "group": group, "lane": m.get("lane"), "side": plan.side,
                    "action": "BUY", "kind": args.kind, "price": plan.price, "fee": plan.fee, "maker": plan.maker,
                    "exit": args.exit, "q": plan.q, "mid": plan.mid}
            if live:
                t = L.append(C.TICKETS, {**base, **_order_fields(m, plan.side, plan.maker, quote, args.hours),
                                         "shares": _cents_down(plan.shares)})
                how_long = (f"a bid resting for {args.hours:g} hours" if plan.maker else
                            f"bought at the ask (any part the ask no longer covers rests for {args.hours:g} hours)")
                print(f"Recorded LIVE order {t['id']}: BUY {t['shares']:g} {plan.side} @ {plan.price:.3f}"
                      f"{' post-only' if plan.maker else ''}, {how_long}. The executor on João's server places it "
                      f"once the journal is pushed; `python -m poly sync` books what fills.")
            else:
                fill = max(plan.price, plan.mid) if plan.maker else plan.price
                t = L.append(C.TICKETS, {**base, "shares": plan.shares, "mode": "paper", "status": "filled",
                                         "fill_price": fill})
                print(f"Recorded paper ticket {t['id']}: filled at {fill:.3f} (paper fills at the mid for a maker)")
        else:
            print("Recorded the informed estimate and the pass." + (" No ticket written." if chair else ""))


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
    if args.record:               # every verdict keeps the council's informed number for the scorecard
        L.append(C.FORECASTS, {"id": f["id"], "q_informed": q_inf, "q_blend": q, "p_reveal": quote.mid,
                               "decision": f"{verdict} {side}" + (f" at {price:.3f}" if price else "") +
                                           f" (edge {edge * 100:+.1f} points)"})
    if args.record and verdict in ("SELL", "EXIT"):
        bid, ask = quote.of(side)
        mid = (bid + ask) / 2
        if _state().get("mode") != "live" and price < mid - C.PAPER_SELL_THROUGH_MID - 1e-9:
            print(f"Not booked: a {verdict} at {price:.3f} is more than {C.PAPER_SELL_THROUGH_MID * 100:.0f} points under "
                  f"the mid {mid:.3f}, a hollow book the executor would not sell into either. The number is recorded; "
                  f"the next council re-decides once the book refills.")
            return
        taker = verdict == "EXIT" and price <= bid + 1e-9
        fee = B.taker_fee(price, quote.fee_rate, quote.fee_exp) if taker else 0.0
        n = sum(1 for t in L.tickets() if str(t.get("market")) == str(m["id"])) + 1
        base = {"id": f"{session}:{m['id']}:{n}", "session": session, "market": str(m["id"]),
                "question": m.get("question"), "side": side, "action": "SELL", "kind": pos["kind"],
                "price": price, "fee": fee, "maker": not taker, "why": verdict}
        if _state().get("mode") == "live":
            if _busy(m["id"]):
                sys.exit(f"order {_busy(m['id'])[0]['id']} is still resting on this market: cancel it first")
            t = L.append(C.TICKETS, {**base, **_order_fields(m, side, not taker, quote, args.hours),
                                     "shares": _cents_down(pos["shares"])})
            print(f"Recorded LIVE {verdict} order {t['id']}: SELL {t['shares']:g} {side} @ {price:.3f}, good for "
                  f"{args.hours:g} hours. The executor places it; `python -m poly sync` books what fills.")
        elif not taker and price > mid + 1e-9:
            # A maker offer above the mid cannot fill now. On paper it rests until a later mark shows a bid at its
            # limit (`mark` fills it there) or it expires: never booked under its limit (the Dec 4 Mario sale was).
            if _busy(m["id"]):
                sys.exit(f"order {_busy(m['id'])[0]['id']} is still resting on this market: cancel it first")
            t = L.append(C.TICKETS, {**base, "shares": pos["shares"], "mode": "paper", "status": "open",
                                     "expires": LV.iso(time.time() + C.PAPER_REST_HOURS * 3600)})
            print(f"Recorded a paper {verdict} of {pos['shares']:g} shares at {price:.3f}, resting above the mid "
                  f"({mid:.3f}) until {t['expires']}: it fills at {price:.3f} only if a later mark's bid reaches it.")
        else:
            fill = price if taker else min(price, mid)
            L.append(C.TICKETS, {**base, "shares": pos["shares"], "mode": "paper", "status": "filled",
                                 "fill_price": fill})
            print(f"Recorded a paper {verdict} of {pos['shares']:g} shares at {fill:.3f}.")


def cmd_correct(args):
    """PHASE 2: correct a recorded informed number (a fact the research missed) without a new ticket. The first
    number is kept as `q_informed_first`; the decision and any ticket stand, and the chair says so in the decision."""
    session = _session(args)
    f = _forecast_row(session, args.market)
    p = args.p_reveal if args.p_reveal is not None else f.get("p_reveal")
    if p is None:
        p = _quote(_market(_snapshot(session), args.market)).mid
    q = B.blend(args.q_informed, p)
    row = {"id": f["id"], "q_informed": args.q_informed, "q_blend": q, "p_reveal": p, "correction": args.why}
    if f.get("q_informed") is not None and f.get("q_informed_first") is None:
        row["q_informed_first"] = f["q_informed"]
    L.append(C.FORECASTS, row)
    was = f.get("q_informed", f.get("q_blind"))
    print(f"{f.get('question')}: informed {_pct(was)} -> {_pct(args.q_informed)} · blend {_pct(f.get('q_blend'))} -> "
          f"{_pct(q)} at the reveal's {_pct(p)}. No ticket written: re-run `size`/`review` without --record to see "
          f"whether the trade still stands, and say so in the decision.")


def cmd_past(args):
    """PHASE 2: what earlier councils found on this market (their numbers, decisions and phase 2 notes), so a phase 2
    researcher starts from them instead of re-discovering or missing them (Dec 4: the FAA slide the morning had)."""
    session = _session(args)
    market = str(args.market)
    rows = [f for f in L.forecasts() if str(f.get("market")) == market and f.get("session") != session]
    if not rows:
        print(f"No earlier council saw market {market}.")
        return
    for f in rows:
        line = (f"- {f.get('session')}: blind {_pct(f.get('q_blind'))} · informed {_pct(f.get('q_informed'))} · "
                f"market at the reveal {_pct(f.get('p_reveal', f.get('p_mid')))}")
        print(line + (f" · {f['decision']}" if f.get("decision") else ""))
        if f.get("correction"):
            print(f"    correction: {f['correction']}")
        for path in (C.RAW / str(f.get("session")) / f"phase2-{market}.md", C.RAW / str(f.get("session")) / f"{market}.md"):
            if path.exists():
                print(f"    notes: {path.relative_to(C.JOURNAL)}")
        deb = C.DEBATES / f"{f.get('session')}.md"
        if deb.exists():
            hits = [ln.strip() for ln in deb.read_text().splitlines() if market in ln]
            if hits:
                print(f"    debate ({deb.relative_to(C.JOURNAL)}): {len(hits)} lines name it; read the market's section")
    print("Brief the phase 2 researcher with these dated findings: confirm or update each one, then what changed since.")


def _order_fields(m: dict, side: str, maker: bool, quote: B.Quote, hours: float) -> dict:
    """What the executor needs to place a live order, and what `sync` needs to find its fills."""
    if not m.get("condition_id") or len(m.get("tokens") or []) < 2:
        sys.exit("this market's snapshot has no condition id or tokens, so its fills could not be found: rescan")
    return {"mode": "live", "status": "open", "post_only": bool(maker), "expires": LV.iso(time.time() + hours * 3600),
            "condition_id": str(m["condition_id"]).lower(), "slug": m.get("slug"),
            "token": m["tokens"][0 if side == "YES" else 1], "fee_rate": quote.fee_rate, "fee_exp": quote.fee_exp}


def cmd_cancel(args):
    t = next((t for t in L.tickets() if t.get("id") == args.ticket), None)
    if not t:
        sys.exit(f"no ticket {args.ticket}")
    if L.resting(t) <= 0:
        sys.exit(f"ticket {args.ticket} is not resting (status {t.get('status')})")
    if t.get("mode") != "live":
        L.append(C.TICKETS, {"id": t["id"], "status": "cancelled", "cancelled_at": LV.iso(time.time()),
                             "why": args.why})
        print(f"Cancelled paper order {t['id']}.")
        return
    L.append(C.TICKETS, {"id": t["id"], "status": "cancel", "cancelled_at": LV.iso(time.time()), "why": args.why})
    print(f"Cancel requested for {t['id']}: the executor withdraws it on its next run (within minutes). "
          f"Whatever fills before that still counts.")


def cmd_live(args):
    """Switch to LIVE (after the executor's self-test passed on João's computer)."""
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", args.wallet or ""):
        sys.exit("--wallet takes the Polymarket wallet address (0x and 40 hex characters)")
    cash = args.start_cash if args.start_cash is not None else LV.cash(args.wallet)
    if cash is None:
        sys.exit("no public Polygon node answered for the wallet's cash: pass --start-cash")
    held = LV.positions(args.wallet) if args.start_cash is None else []
    st = _state()
    st.update({"mode": "live", "wallet": args.wallet, "start_cash": round(float(cash), 6),
               "live_since": LV.iso(time.time())})
    _save_state(st)
    note = f" · {len(held)} positions already there stay João's ([MANUAL])" if held else ""
    print(f"LIVE: wallet {args.wallet} · starting cash ${cash:.2f}{note}. From now on `size --record` writes orders "
          f"that the executor on João's computer places.")


def cmd_paper(args):
    st = _state()
    st["mode"] = "paper"
    _save_state(st)
    print("PAPER: tickets fill on paper again. Live orders still resting expire by themselves; `sync` keeps booking "
          "their fills.")


def cmd_sync(args):
    """Book the live orders' fills from the wallet's public trades. Prints counts only (safe before phase 1)."""
    st = _state()
    tix = L.tickets()
    now = time.time()
    todo = [t for t in tix if LV.needs_sync(t, now)]
    if not todo:
        print("Synced: no live orders to check")
        return
    if not st.get("wallet"):
        sys.exit("live tickets but no wallet in state.json: run `python -m poly live --wallet 0x...`")
    since = min(LV.ts(t.get("ts")) or now for t in todo) - LV.SLACK
    fills = LV.trades(st["wallet"], since)
    rows = LV.match(tix, fills, now)
    for r in rows:
        L.append(C.TICKETS, {**r, "synced": LV.iso(now)})
    counts: dict = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print(f"Synced {len(todo)} live orders against {len(fills)} wallet trades: "
          + (", ".join(f"{v} {k}" for k, v in sorted(counts.items())) or "no change"))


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
    acct = _held()
    mk = L.marks()
    trades = []
    for t in tix:
        if L.filled(t) <= 0 or t.get("action") != "BUY" or str(t["market"]) not in mk:
            continue
        later = [mid for ts, mid in mk[str(t["market"])] if ts > t["ts"]]
        if later:
            close = later[-1] if t["side"] == "YES" else 1 - later[-1]
            trades.append((float(t.get("fill_price") or t["price"]) + float(t.get("fee") or 0), close))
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
    print(f"Marked {n} markets" + _paper_fills())


def _paper_fills(now: float | None = None) -> str:
    """Paper maker SELLs resting above the mid: filled at their limit once a later mark's bid on their side reaches
    it, expired at their deadline, cancelled when the market resolved. Returns a count line (no prices)."""
    now = time.time() if now is None else now
    outs = L.outcomes()
    last = {}
    for r in L.rows(C.MARKS):
        if r.get("bid") is not None and r.get("ask") is not None:
            last.setdefault(str(r["market"]), []).append((r["ts"], float(r["bid"]), float(r["ask"])))
    counts: dict = {}
    for t in L.tickets():
        if t.get("mode") == "live" or L.resting(t, now) <= 0:
            if (t.get("mode") != "live" and t.get("status") == "open" and not t.get("cancelled_at")
                    and L.resting(t, now) <= 0):
                L.append(C.TICKETS, {"id": t["id"], "status": "expired"})
                counts["expired"] = counts.get("expired", 0) + 1
            continue
        market = str(t["market"])
        if market in outs:
            L.append(C.TICKETS, {"id": t["id"], "status": "cancelled", "why": "the market resolved"})
            counts["cancelled"] = counts.get("cancelled", 0) + 1
            continue
        price = float(t["price"])
        for ts, bid, ask in last.get(market, []):
            side_bid = bid if t["side"] == "YES" else 1 - ask
            if ts >= t["ts"] and side_bid >= price - 1e-9:
                L.append(C.TICKETS, {"id": t["id"], "status": "filled", "fill_price": price, "filled_at": ts})
                counts["filled"] = counts.get("filled", 0) + 1
                break
    return ("; paper orders: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items()))) if counts else ""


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


def cmd_card(args):
    """PHASE 2: the stats card (NAV, P&L, open positions ours vs the crowd, today's moves, the record) as a PNG."""
    from . import card as K
    if not args.no_mark:
        acct = _held()
        n = 0
        for mid_id in sorted({m for m, _ in acct["positions"]} - set(L.outcomes())):
            try:
                q = S.quote(S.fetch_market(mid_id))
            except Exception:
                continue
            if q["mid"] is not None:
                L.append(C.MARKS, {"market": mid_id, "mid": q["mid"], "bid": q["bid"], "ask": q["ask"]})
                n += 1
        print(f"Marked {n} held markets" + _paper_fills())
    out = K.make(_state(), Path(args.out) if args.out else None, record=not args.dry)
    d = out["data"]
    print(f"Card: NAV ${d['nav']:.2f} ({(d['nav'] / d['start'] - 1) * 100:+.1f}% since the start) · "
          f"{len(d['positions'])} positions · {len(d['moves'])} moves today")
    print(f"Card image: {out['png']}" if out["png"] else f"Card: no browser to render it; HTML at {out['html']}")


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
    p.add_argument("--markets", help="EVENT council: only these held markets (ids, comma-separated), as the watcher "
                                     "named them")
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
        p.add_argument("--record", action="store_true", help="write the decision and the ticket")
        p.add_argument("--hours", type=float, default=C.ORDER_HOURS, help="live: how long the order rests")
        if name == "size":
            p.add_argument("--kind", choices=("hold", "catalyst"), default="hold")
            how = p.add_mutually_exclusive_group()
            how.add_argument("--taker", action="store_true", help="buy at the ask or pass, never rest (default: buy "
                             "at the ask when the edge there clears the bar, else rest a bid inside the spread)")
            how.add_argument("--maker", action="store_true", help="only rest a bid inside the spread, never buy at "
                             "the ask (the design before 2026-12-04)")
            p.add_argument("--group", help="the linked group for the 20%% cap (default: the event)")
            p.add_argument("--exit", default="", help="a catalyst's exit plan, written before entry")
            p.add_argument("--chair-pass", metavar="WHY", help="the chair passes on this market, with the reason: "
                           "records the informed number and the pass, never a ticket, whatever the tool prints")
        p.set_defaults(fn=fn)

    p = sub.add_parser("correct", help="PHASE 2: correct a recorded informed number (no ticket)")
    p.add_argument("--session")
    p.add_argument("--market", required=True)
    p.add_argument("--q-informed", type=float, required=True)
    p.add_argument("--why", required=True, help="what the research missed, dated")
    p.add_argument("--p-reveal", type=float, help="the price the decision used (default: the recorded one)")
    p.set_defaults(fn=cmd_correct)
    p = sub.add_parser("past", help="PHASE 2: earlier councils' numbers, decisions and notes on a market")
    p.add_argument("--session")
    p.add_argument("--market", required=True)
    p.set_defaults(fn=cmd_past)

    p = sub.add_parser("clock", help="the council's clock and lock: start | lap | stop | done")
    p.add_argument("action", choices=("start", "lap", "stop", "done"))
    p.add_argument("--depth", default="DAILY", choices=("DAILY", "EVENT"))
    p.set_defaults(fn=cmd_clock)
    p = sub.add_parser("pause", help="João's switch: nothing new is sized")
    p.add_argument("--reason", required=True)
    p.set_defaults(fn=cmd_pause)
    p = sub.add_parser("resume", help="lift the pause (João only)")
    p.set_defaults(fn=cmd_resume)

    p = sub.add_parser("cancel", help="live: withdraw a resting order (the executor cancels it)")
    p.add_argument("--ticket", required=True)
    p.add_argument("--why", default="")
    p.set_defaults(fn=cmd_cancel)
    p = sub.add_parser("live", help="go LIVE after the executor's self-test passed (João's go: 2026-12-04)")
    p.add_argument("--wallet", required=True, help="the Polymarket wallet address (public)")
    p.add_argument("--start-cash", type=float, help="the wallet's cash, if no public Polygon node answers")
    p.set_defaults(fn=cmd_live)
    p = sub.add_parser("paper", help="back to paper mode")
    p.set_defaults(fn=cmd_paper)
    p = sub.add_parser("sync", help="network: book the live orders' fills from the wallet's public trades")
    p.set_defaults(fn=cmd_sync)

    p = sub.add_parser("score", help="the scorecard: forecasts, money, closing-line value, the dumb baseline")
    p.add_argument("--blind", action="store_true", help="the forecast record only (phase 1 may read it)")
    p.set_defaults(fn=cmd_score)
    p = sub.add_parser("card", help="PHASE 2: the stats card for João (PNG): NAV, P&L, positions, moves, record")
    p.add_argument("--no-mark", action="store_true", help="skip re-marking the held markets (no network)")
    p.add_argument("--out", help="the folder for the PNG (default: /mnt/project-files/poly-cards)")
    p.add_argument("--dry", action="store_true", help="do not append the NAV row to ledger/nav.jsonl")
    p.set_defaults(fn=cmd_card)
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
