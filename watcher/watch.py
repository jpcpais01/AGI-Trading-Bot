"""Cheap event watcher (no keys, no trading). Runs on GitHub Actions every ~5 min.

Fires a Claude trading session (Claude Code routine API trigger) when:
  * a watched market moves > Z_MOVE x its normal 15-min volatility, or
  * an open position moves against us by > ADVERSE_X x its usual 15-min range, or
  * an open position has NO resting exchange stop (e.g. a partially filled limit entry), or
  * a resting limit entry has filled (so the session can journal and review the new position).
Cooldown per coin avoids repeat fires for the same event.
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
WATCH = ["XYZ100", "SP500", "NVDA", "TSLA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "AMD", "MU", "AVGO",
         "SOXL", "SMH", "PLTR", "COIN", "MSTR", "HOOD", "ORCL", "INTC", "TSM", "SNDK", "NFLX", "LLY"]
Z_MOVE = float(os.environ.get("Z_MOVE", 3.0))
ADVERSE_X = float(os.environ.get("ADVERSE_X", 1.5))
COOLDOWN_MIN = 60
LOOKBACK_BARS = 576  # 2 days of 5m bars
STATE = Path(os.environ.get("WATCH_STATE", ".watch_state.json"))


def post(body):
    r = requests.post(API, json=body, timeout=15)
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


def book_events(positions: dict, orders: list, state: dict) -> list:
    """Order-book hygiene alerts. Updates state['entries'] (resting entry oid -> coin) as a side effect."""
    out = []
    for c, p in positions.items():
        protected = any(o["coin"] == c and o.get("reduceOnly") and o.get("isTrigger")
                        and "Stop" in str(o.get("orderType")) for o in orders)
        if not protected:
            out.append({"key": "naked:" + c, "coin": c,
                        "reason": f"NAKED: position {p['szi']} has no exchange stop. Run `desk status` now."})
    entries = {str(o["oid"]): o["coin"] for o in orders if not o.get("reduceOnly") and not o.get("isTrigger")}
    for oid, c in state.get("entries", {}).items():
        if oid not in entries and c in positions:
            out.append({"key": "fill:" + oid, "coin": c,
                        "reason": f"LIMIT ENTRY FILLED (oid {oid}): position {positions[c]['szi']}. Journal + review."})
    state["entries"] = entries
    return out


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
    coins = sorted({f"{DEX}:{c}" for c in WATCH} | set(positions))
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = time.time()
    events = []
    for e in book_events(positions, orders, state):
        if now - state.get(e["key"], 0) > COOLDOWN_MIN * 60:
            events.append({"coin": e["coin"], "mid": mids.get(e["coin"]), "reasons": [e["reason"]]})
            state[e["key"]] = now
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
        reasons = []
        if abs(a["z"]) >= Z_MOVE:
            reasons.append(f"{a['move_pct']:+.2f}% in 15m = {a['z']:+.1f} sigma")
        pos = positions.get(c)
        if pos:
            long = float(pos["szi"]) > 0
            adverse = -a["move_pct"] if long else a["move_pct"]
            if adverse > ADVERSE_X * a["range15_pct"]:
                reasons.append(f"ADVERSE on open {'long' if long else 'short'}: {adverse:.2f}% vs usual 15m range "
                               f"{a['range15_pct']:.2f}% (uPnL {pos['unrealizedPnl']})")
        print(f"{c:<12} {a['move_pct']:+.3f}% z {a['z']:+.2f} {'<-- ' + '; '.join(reasons) if reasons else ''}")
        if reasons and now - state.get(c, 0) > COOLDOWN_MIN * 60:
            events.append({**a, "reasons": reasons})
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
