"""Cheap event watcher (no keys, no trading). Runs on GitHub Actions every ~10 min.

One portfolio, one council a day (João, 2026-12-04): holdings of weeks to months, reviewed by the daily council at
12:40 New York time on weekdays. "Unless the market moves a lot": the watcher wakes the desk (an EVENT council) when
the book needs a decision before the next daily council. It fires a Claude session (Claude Code routine API trigger)
when:
  * an open position is not fully covered by a LIVE exchange stop (e.g. a partially filled limit entry: its attached
    stop is not live until the parent fills completely), or
  * a resting limit entry has filled (so the session can journal and review the new position), or
  * a holding of the desk reaches -0.6R (most of the way to its stop, measured against the stop actually resting on
    the exchange): hold, cut or re-underwrite before the stop decides (journal/trades.jsonl, fetched into DESK_TRADES,
    says which positions are the desk's: João's own are his), or
  * a holding or the index (XYZ100, SP500) moves > Z_MOVE x its normal 15-min volatility: news or a regime break
    (deferred while the daily council sits: it is looking at the tape already).
While the desk is PAUSED or LOCKED (journal/state.json on the journal branch, fetched by the workflow into
DESK_STATE), only the book events fire: market moves wake nobody when nothing may be traded.
Cooldown per event key avoids repeat fires for the same event.
"""
import json
import math
import os
import statistics
import sys
import time
from pathlib import Path

import requests

API = "https://api.hyperliquid.xyz/info"
DEX = "xyz"
WATCH = ["XYZ100", "SP500"]  # the regime; every holding is watched too
Z_MOVE = float(os.environ.get("Z_MOVE", 4.0))  # a multi-week book ignores the ordinary 3-sigma quarter hour
R_DANGER = -0.6   # position P&L in R (multiples of the entry-to-stop distance) that wakes the desk
COOLDOWN_MIN = 180
R_COOLDOWN_MIN = 360
LOOKBACK_BARS = 576  # 2 days of 5m bars
STATE = Path(os.environ.get("WATCH_STATE", ".watch_state.json"))
DESK_STATE = Path(os.environ.get("DESK_STATE", "desk_state.json"))
DESK_TRADES = Path(os.environ.get("DESK_TRADES", "desk_trades.jsonl"))


def post(body):
    # Hyperliquid rate-limits per IP and GitHub runners share IPs: back off on 429 instead of dying (a crashed watcher
    # wakes nobody). Same policy as desk/core.py info().
    for attempt in range(6):
        r = requests.post(API, json=body, timeout=15)
        if r.status_code == 429 and attempt < 5:
            time.sleep(min(30, 3 * 2 ** attempt))
            continue
        r.raise_for_status()
        return r.json()


def bars(coin):
    end = int(time.time() * 1000)
    return post({"type": "candleSnapshot", "req": {"coin": coin, "interval": "5m",
                                                     "startTime": end - LOOKBACK_BARS * 300_000, "endTime": end}})


def analyse(coin, mid):
    cs = bars(coin)
    if len(cs) < 60:
        return None
    closes = [float(c["c"]) for c in cs[:-1]]
    # 15-min (3-bar) returns, ignoring flat bars (closed market periods) so vol isn't diluted
    r15 = [math.log(closes[i] / closes[i - 3]) for i in range(3, len(closes)) if closes[i] != closes[i - 3]]
    if len(r15) < 30:
        return None
    sd15 = statistics.pstdev(r15)
    rng15 = statistics.mean(
        (max(float(c["h"]) for c in cs[i - 3:i]) - min(float(c["l"]) for c in cs[i - 3:i])) / float(cs[i - 1]["c"])
        for i in range(3, len(cs) - 1))
    ref = float(cs[-4]["c"])  # price ~15 min ago
    move = math.log(mid / ref)
    return {"coin": coin, "mid": mid, "ref15": ref, "move_pct": move * 100, "z": move / sd15 if sd15 else 0,
            "sd15_pct": sd15 * 100, "range15_pct": rng15 * 100}


def live_stops(orders: list, c: str) -> list:
    """Stops protecting an open position now. A resting entry's attached children are listed at the top level too,
    but they only go live when the parent fills completely, so they do not count. (Mirror of desk.core.live_stops.)"""
    pending_children = {ch["oid"] for o in orders if not o.get("isTrigger") for ch in (o.get("children") or [])}
    return [o for o in orders if o["coin"] == c and o.get("reduceOnly") and o.get("isTrigger")
            and "stop" in str(o.get("orderType", "")).lower() and o["oid"] not in pending_children]


def book_events(positions: dict, orders: list, state: dict) -> list:
    """Order-book hygiene alerts. Updates state['entries'] (resting entry oid -> coin) as a side effect."""
    out = []
    for c, p in positions.items():
        stops = live_stops(orders, c)
        covered = max((float(o.get("sz") or 0) for o in stops), default=0.0)
        if covered < abs(float(p["szi"])) * (1 - 1e-6):
            out.append({"key": "naked:" + c, "coin": c,
                        "reason": f"NAKED: position {p['szi']} has live exchange stops for only {covered}. "
                                  f"Run `desk status` now."})
    entries = {str(o["oid"]): o["coin"] for o in orders if not o.get("reduceOnly") and not o.get("isTrigger")}
    for oid, c in state.get("entries", {}).items():
        if oid not in entries and c in positions:
            out.append({"key": "fill:" + oid, "coin": c,
                        "reason": f"LIMIT ENTRY FILLED (oid {oid}): position {positions[c]['szi']}. Journal + review."})
    state["entries"] = entries
    return out


def desk_coins() -> set | None:
    """Coins the desk holds now (open rows of journal/trades.jsonl on the journal branch); None if unreadable."""
    try:
        rows = [json.loads(ln) for ln in DESK_TRADES.read_text().splitlines() if ln.strip()]
    except (OSError, ValueError):
        return None
    return {r.get("coin") for r in rows if r.get("status") == "open"}


def r_events(positions: dict, orders: list, mids: dict, only: set | None = None) -> list:
    """P&L in R against the stop that is actually resting on the exchange (with `only`, just those coins)."""
    out = []
    for c, p in positions.items():
        stops = live_stops(orders, c)
        if not stops or c not in mids or (only is not None and c not in only):
            continue
        long, entry, mid = float(p["szi"]) > 0, float(p["entryPx"]), float(mids[c])
        stop = max(float(o["triggerPx"]) for o in stops) if long else min(float(o["triggerPx"]) for o in stops)
        risk = (entry - stop) if long else (stop - entry)
        if risk <= 0:  # stop already at/through breakeven: nothing left to lose
            continue
        r = ((mid - entry) if long else (entry - mid)) / risk
        if r <= R_DANGER:
            out.append({"key": f"rdanger:{c}", "coin": c, "reason": f"{r:+.2f}R on the {'long' if long else 'short'} "
                        f"(entry {entry}, stop {stop}, now {mid}): decide hold / cut before the stop decides"})
    return out


COUNCIL_ET = (12, 40)  # the daily council's scheduled start (weekdays, New York time): keep in sync with the task
COUNCIL_MIN = 70       # it sits up to an hour; market-move alerts wait for it to finish


def in_council_window(t: float | None = None) -> bool:
    """True while the scheduled daily council sits: weekdays 12:40-13:50 New York time."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    d = datetime.fromtimestamp(t or time.time(), ZoneInfo("America/New_York"))
    m, start = d.hour * 60 + d.minute, COUNCIL_ET[0] * 60 + COUNCIL_ET[1]
    return d.weekday() < 5 and start <= m < start + COUNCIL_MIN


def desk_hold() -> str | None:
    """Why the desk takes no new risk now (paused by João, or locked by the kill switch), else None."""
    try:
        st = json.loads(DESK_STATE.read_text())
    except (OSError, ValueError):
        return None
    if st.get("killed"):
        return f"LOCKED since {st['killed']}"
    p = st.get("paused")
    return f"PAUSED since {p.get('since', '?')}: {p.get('reason', '')}" if p else None


def main():
    acct = os.environ.get("HL_ACCOUNT_ADDRESS", "").strip()
    mids = post({"type": "allMids", "dex": DEX})
    positions, orders = {}, []
    if acct:
        ch = post({"type": "clearinghouseState", "user": acct, "dex": DEX})
        for p in ch["assetPositions"]:
            szi = float(p["position"]["szi"])
            if szi:
                positions[p["position"]["coin"]] = p["position"]
        orders = post({"type": "frontendOpenOrders", "user": acct, "dex": DEX})
    hold = desk_hold()
    coins = [] if hold else sorted({f"{DEX}:{c}" for c in WATCH} | set(positions))
    if hold:
        print(f"desk {hold}: watching the book only (no market-move alerts)")
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = time.time()
    events = []
    for e in book_events(positions, orders, state):
        if now - state.get(e["key"], 0) > COOLDOWN_MIN * 60:
            events.append({"coin": e["coin"], "mid": mids.get(e["coin"]), "reasons": [e["reason"]]})
            state[e["key"]] = now
    for e in r_events(positions, orders, mids, desk_coins()):
        if now - state.get(e["key"], 0) > R_COOLDOWN_MIN * 60:
            events.append({"coin": e["coin"], "mid": mids.get(e["coin"]), "reasons": [e["reason"]]})
            state[e["key"]] = now
    busy = in_council_window(now)
    for c in coins:
        if c not in mids:
            continue
        try:
            a = analyse(c, float(mids[c]))
        except Exception as e:  # never let one market kill the run
            print("skip", c, e)
            continue
        if not a:
            continue
        hit = abs(a["z"]) >= Z_MOVE
        print(f"{c:<12} {a['move_pct']:+.3f}% z {a['z']:+.2f} {'<-- move' if hit else ''}")
        if not hit:
            continue
        if busy:
            print("   deferred: the daily council is sitting")
            continue
        if now - state.get(c, 0) > COOLDOWN_MIN * 60:
            events.append({**a, "reasons": [f"{a['move_pct']:+.2f}% in 15m = {a['z']:+.1f} sigma"
                                            + (" (a holding: re-underwrite it)" if c in positions
                                               else " (the index: regime check)")]})
            state[c] = now
    STATE.write_text(json.dumps(state))
    if not events:
        print("no events")
        return
    text = "EVENT WATCHER ALERT " + time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "\n" + "\n".join(
        f"- {e['coin']} @ {e['mid']}: " + "; ".join(e["reasons"]) for e in events)
    print(text)
    url, token = os.environ.get("ROUTINE_FIRE_URL"), os.environ.get("ROUTINE_TOKEN")
    if not (url and token):
        print("ROUTINE_FIRE_URL/ROUTINE_TOKEN not set: alert not delivered")
        return
    r = requests.post(url, timeout=20, json={"text": text}, headers={
        "Authorization": f"Bearer {token}", "anthropic-version": "2023-06-01",
        "anthropic-beta": "experimental-cc-routine-2026-04-01", "Content-Type": "application/json"})
    print("fired routine:", r.status_code, r.text[:300])
    if r.status_code >= 400:
        sys.exit(1)


if __name__ == "__main__":
    main()
