"""The Polymarket council's move watcher (no keys, no trading). Every 10 min on João's server (server.py).

João, 2026-12-04 15:53 Lisbon: "is there any triger like if a positions moves a lot, to triger a council meeting?",
then "Build it". The watcher reads the council's ledger from its journal branch (claude/poly-journal, fetched by
server.py into POLY_JOURNAL), re-quotes every held market on Polymarket's public Gamma API, and wakes the council (a
fresh EVENT council session, through the "Polymarket event council" scheduled task's API trigger) when:
  * MOVE: the crowd's price moved MOVE_POINTS (10 points) or more, either way, since the last council saw it (the
    price at its reveal, recorded by `size` / `review --record`), or
  * PASSED: the crowd reached our own number on our side (the edge the bet was made on is gone: find out what the
    crowd knows; the fresh look sells only if the market is now SELL_GAP over our number, else the bet rides on), or
  * SETTLED: the market resolved (the session books it with `poly resolve` and tells João the result).
A held weather market wakes a council only when it settles: no council re-estimates or trades one (João, 2026-12-06:
"from now on dont trade weather markets"), so its moves are logged and nothing more.
The alert is blind-safe: an EVENT council's phase 1 never sees a price (poly/MANUAL.md), so the alert names the
market, our side and MOVE (both MOVE and PASSED) or SETTLED: never a price, a direction or our number. The numbers
go to the run log only.

Limits: one alert per market per COOLDOWN_H (6 hours); at most MAX_FIRES_A_DAY (4) a Lisbon day; FIRE_GAP_MIN (45
minutes) between alerts, since a second event council would find the first one's lock; nothing between 12:40 and
17:15 Lisbon (QUIET_LISBON): the daily council at 13:41 (up to three hours) re-checks every held market that has moved
5 points since a council priced it (poly/cli.py `_held_due`), so a MOVE that still stands at its scan is on its agenda,
and an event council fired in the hour before it would hold the lock and make it skip; a move that still stands when
the window closes fires then. Nothing while the council is paused. An alert that was not delivered uses up nothing:
the next run tries again.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from poly import book as B  # noqa: E402
from poly import config as C  # noqa: E402  (POLY_JOURNAL is read at import: server.py sets it)
from poly import ledger as L  # noqa: E402
from poly import scan as S  # noqa: E402

MOVE_POINTS = 0.10
HOLLOW_BOOK = 0.10   # a spread wider than this is not a price: makers pulled out (Dec 4: THE ONE mid-match, 19-79c)
COOLDOWN_H = 6.0
MAX_FIRES_A_DAY = 4
FIRE_GAP_MIN = 45
LISBON = ZoneInfo("Europe/Lisbon")
QUIET_LISBON = ((12, 40), (17, 15))  # the daily council (13:41 Lisbon, every day): the hour before it, and its three hours
STATE = Path(os.environ.get("POLY_WATCH_STATE", ".poly_watch_state.json"))
EPS = 1e-9


def reference(forecasts: list[dict], market: str) -> dict | None:
    """What the last council that priced this market saw: the crowd at its reveal (`p`, YES side), our number then
    (`q`: its informed number, else its blind one) and the blend it sized and reviewed on. None when no council
    revealed it."""
    rows = [f for f in forecasts if str(f.get("market")) == str(market) and f.get("p_reveal") is not None]
    if not rows:
        return None
    f = max(rows, key=lambda r: (str(r.get("session") or ""), str(r.get("updated") or r.get("ts") or "")))
    p, q = float(f["p_reveal"]), f.get("q_informed", f.get("q_blind"))
    q = None if q is None else float(q)
    blend = f.get("q_blend")
    if blend is None and q is not None and 0 < q < 1 and 0 < p < 1:
        blend = B.blend(q, p)
    return {"session": f.get("session"), "p": p, "q": q, "blend": None if blend is None else float(blend)}


def due(side: str, ref: dict | None, m: dict) -> list[tuple[str, str]]:
    """The rules one held market trips now: [(rule, the run log's reason)], rule in move / passed / settled."""
    y = S.outcome(m)
    if y is not None:
        return [("settled", f"resolved, YES paid {y:g}")]
    if m.get("closed") or not m.get("active", True):
        return []                 # trading is over and the resolution is pending: nothing to decide yet
    q = S.quote(m)
    mid = q["mid"]
    if mid is None or ref is None:
        return []
    if q["spread"] is not None and q["spread"] > HOLLOW_BOOK + EPS:
        return []                 # a hollow book: no council can read or trade it; wait for the makers to return
    ours = (lambda x: x) if side == "YES" else (lambda x: 1 - x)
    out = []
    if abs(mid - ref["p"]) >= MOVE_POINTS - EPS:
        out.append(("move", f"the crowd {ref['p']:.1%} -> {mid:.1%} since the {ref['session']} council "
                            f"({(mid - ref['p']) * 100:+.1f} points)"))
    q, blend = ref.get("q"), ref.get("blend")
    # Only a bet the council held or bought on an edge can have its edge run out: the fresh look decides whether
    # the market is now SELL_GAP over our number (EXIT) or the bet rides on. One the council already saw near our
    # number waits for a MOVE or the daily re-check (REVIEW_MOVE).
    held_on_edge = blend is not None and ours(blend) - ours(ref["p"]) >= C.MIN_EDGE - EPS
    if q is not None and held_on_edge and ours(mid) >= ours(q) - EPS:
        out.append(("passed", f"the crowd on our {side} side reached our number: {ours(mid):.1%} vs ours "
                              f"{ours(q):.1%} (it was {ours(ref['p']):.1%} at the {ref['session']} reveal)"))
    return out


def scan_book(state: dict, fetch=None) -> list[dict]:
    """Every held market of the current mode that trips a rule: [{market, side, question, kind, why}]."""
    fetch = fetch or S.fetch_market
    mode = state.get("mode", "paper")
    acct = L.account(L.tickets(), L.outcomes(), start=L.live_start(state) if mode == "live" else None, mode=mode)
    fc = L.forecasts()
    found = []
    for (market, side), p in sorted(acct["positions"].items()):
        try:
            m = fetch(market)
        except Exception as e:  # noqa: BLE001  one market never kills the run
            print(f"{market}: not fetched ({type(e).__name__}: {e})")
            continue
        ref = reference(fc, market)
        hits = due(side, ref, m)
        weather = S.weather(m) or S.weather_row(p)
        if weather:            # it rides to its settlement: only SETTLED wakes a council for it
            hits = [h for h in hits if h[0] == "settled"]
        quote = S.quote(m)
        q = quote["mid"] if not m.get("closed") else None
        hollow = q is not None and quote["spread"] is not None and quote["spread"] > HOLLOW_BOOK + EPS
        print(f"{market} {side:<3} crowd {'-' if q is None else f'{q:.1%}'}"
              + (f" · book too thin to read (spread {quote['spread'] * 100:.0f} points): waiting for it to refill"
                 if hollow else "")
              + (" · no council revealed it yet" if ref is None else f" · at the {ref['session']} reveal {ref['p']:.1%}")
              + (" · weather: it rides to its settlement, no MOVE alert" if weather else "")
              + "".join(f" · {rule.upper()}: {why}" for rule, why in hits))
        if hits:
            found.append({"market": str(market), "side": side, "question": p.get("question") or m.get("question"),
                          "kind": "SETTLED" if hits[0][0] == "settled" else "MOVE",
                          "why": "; ".join(why for _, why in hits)})
    return found


def quiet(now: float) -> bool:
    d = datetime.fromtimestamp(now, LISBON)
    m = d.hour * 60 + d.minute
    (h0, m0), (h1, m1) = QUIET_LISBON
    return h0 * 60 + m0 <= m < h1 * 60 + m1


def select(found: list[dict], ws: dict, now: float) -> tuple[list[dict], str]:
    """The events that fire now under the limits, and why the rest wait ("" when nothing waits)."""
    fresh = [e for e in found
             if (e["kind"] == "SETTLED" and e["market"] not in ws.get("settled", []))
             or (e["kind"] == "MOVE" and now - float(ws.get("moved", {}).get(e["market"], 0)) >= COOLDOWN_H * 3600)]
    if not fresh:
        return [], ("cooling down: " + ", ".join(e["market"] for e in found)) if found else ""
    if quiet(now):
        return [], "deferred: the daily council's hours (it reviews every held market itself)"
    if now - float(ws.get("last_fire", 0)) < FIRE_GAP_MIN * 60:
        return [], f"waiting: the last alert was under {FIRE_GAP_MIN} minutes ago"
    day = datetime.fromtimestamp(now, LISBON).date().isoformat()
    if ws.get("day") == day and int(ws.get("fires", 0)) >= MAX_FIRES_A_DAY:
        return [], f"waiting: {MAX_FIRES_A_DAY} alerts already today (Lisbon)"
    return fresh, ""


def record(events: list[dict], ws: dict, now: float) -> None:
    day = datetime.fromtimestamp(now, LISBON).date().isoformat()
    ws["fires"] = (int(ws.get("fires", 0)) if ws.get("day") == day else 0) + 1
    ws["day"], ws["last_fire"] = day, now
    for e in events:
        if e["kind"] == "SETTLED":
            ws["settled"] = sorted(set(ws.get("settled", [])) | {e["market"]})[-200:]
        else:
            ws.setdefault("moved", {})[e["market"]] = now


def alert(events: list[dict], now: float) -> str:
    """The text the event council wakes to. Blind-safe: no price, no direction, no number of ours."""
    lines = [f"POLYMARKET WATCHER ALERT {time.strftime('%Y-%m-%d %H:%M', time.gmtime(now))} UTC"]
    for e in events:
        q = " ".join(str(e.get("question") or "").split())
        q = q if len(q) <= 120 else q[:117] + "..."
        lines.append(f"- {e['kind']} · market {e['market']} · {q} · we hold {e['side']}")
    lines.append("Blind-safe on purpose: no price, no direction, no number of ours. MOVE: re-estimate it in an "
                 "EVENT council (poly/MANUAL.md, \"The EVENT council\"). SETTLED: book it with "
                 "`python -m poly resolve`.")
    return "\n".join(lines)


def deliver(text: str) -> int | None:
    """POST the alert to the event council's API trigger. None when the secrets are not set."""
    url, token = os.environ.get("POLY_ROUTINE_FIRE_URL"), os.environ.get("POLY_ROUTINE_TOKEN")
    if not (url and token):
        return None
    import requests
    r = requests.post(url, timeout=20, json={"text": text}, headers={
        "Authorization": f"Bearer {token}", "anthropic-version": "2023-06-01",
        "anthropic-beta": "experimental-cc-routine-2026-04-01", "Content-Type": "application/json"})
    print("fired the event council:", r.status_code, r.text[:300])
    return r.status_code


def main(fetch=None, fire=deliver, now: float | None = None) -> int:
    now = time.time() if now is None else now
    try:
        state = json.loads(C.STATE.read_text())
    except (OSError, ValueError):
        state = {}                # no state.json yet: paper mode, not paused
    ready = bool(os.environ.get("POLY_ROUTINE_FIRE_URL") and os.environ.get("POLY_ROUTINE_TOKEN"))
    print("delivery: the event council's trigger is set" if ready else
          "delivery: POLY_ROUTINE_FIRE_URL / POLY_ROUTINE_TOKEN not set (alerts are logged, not sent)")
    if state.get("paused"):
        print(f"the council is paused ({state['paused']}): nothing fires")
        return 0
    try:
        ws = json.loads(STATE.read_text())
    except (OSError, ValueError):
        ws = {}
    ws["moved"] = {k: v for k, v in ws.get("moved", {}).items() if now - float(v) < COOLDOWN_H * 3600}
    found = scan_book(state, fetch)
    events, wait = select(found, ws, now)
    code = 0
    if not events:
        print(wait or "no events")
    else:
        text = alert(events, now)
        print(text)
        status = fire(text)
        if status is None:
            print("POLY_ROUTINE_FIRE_URL/POLY_ROUTINE_TOKEN not set: alert not delivered")
        elif status >= 400:
            code = 1              # nothing recorded: the next run tries again
        else:
            record(events, ws, now)
    STATE.write_text(json.dumps(ws))
    return code


if __name__ == "__main__":
    sys.exit(main())
