"""Live mode, the cloud's side: what the wallet did, read from Polymarket's public data. No key anywhere.

In live mode the council writes order tickets and the executor on João's computer places them (poly/executor.py).
This module reads back what happened from public sources only: the wallet's trades and positions (data-api) and its
pUSD cash (a public Polygon node). `match` books the trades against the tickets as fills, so the ledger stays the
council's record of which decision bought what, and the wallet stays the truth about how much.
"""
from __future__ import annotations

import hashlib
import time
from datetime import datetime, timezone

from . import config as C

PUSD = "0xC011a7E12a19f7B1f670d46F03B03f3342E82DFB"   # Polymarket's collateral token on Polygon, 6 decimals
# polygon-rpc.com answers "API key disabled" since 2026; drpc takes single calls (not batches) from cloud addresses.
RPCS = ("https://polygon-bor-rpc.publicnode.com", "https://polygon.drpc.org", "https://1rpc.io/matic")
SLACK = 120                                           # seconds of clock skew allowed around a ticket's life
CANCEL_LAG = 20 * 60      # a cancel request reaches the server on its next timer run, within minutes: fills until then count


def ts(value) -> float | None:
    """ISO time (or epoch seconds) -> epoch seconds."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _get(path: str, params: dict) -> dict:
    import requests
    r = requests.get(f"{C.DATA}{path}", params=params, timeout=C.TIMEOUT, headers={"User-Agent": "poly-council/0.1"})
    r.raise_for_status()
    return r.json()


def _paged(path: str, params: dict, cap: int = 3000) -> list[dict]:
    out, cursor = [], None
    while len(out) < cap:
        page = _get(path, {**params, "limit": 100, **({"cursor": cursor} if cursor else {})})
        rows = page.get("data") or []
        out += rows
        more = page.get("pagination") or {}
        cursor = more.get("next_cursor")
        if not rows or not more.get("has_more") or not cursor:
            break
    return out


def trades(wallet: str, since: float) -> list[dict]:
    """The wallet's trades since `since`, oldest first."""
    rows = _paged("/v2/activity", {"user": wallet, "type": "TRADE", "start": int(since), "sort_direction": "ASC"})
    out = []
    for r in rows:
        if r.get("type") != "TRADE" or r.get("outcome_index") is None:
            continue
        out.append({"ts": float(r["timestamp"]), "condition_id": str(r.get("condition_id") or "").lower(),
                    "outcome_index": int(r["outcome_index"]), "token": str(r.get("token_id") or ""),
                    "side": str(r.get("side") or "").upper(), "price": float(r["price"]), "size": float(r["size"]),
                    "tx": r.get("transaction_hash")})
    return sorted(out, key=lambda x: x["ts"])


def positions(wallet: str) -> list[dict]:
    """The wallet's open positions (shares, cost, value at Polymarket's mark, redeemable once resolved)."""
    out = []
    for r in _paged("/v2/positions", {"user": wallet}):
        out.append({"condition_id": str(r.get("condition_id") or "").lower(),
                    "outcome_index": r.get("outcome_index"), "token": str(r.get("token_id") or ""),
                    "shares": float(r.get("current_size") or 0), "cost": float(r.get("total_cost_usdc") or 0),
                    "value": float(r.get("current_value") or 0), "price": float(r.get("current_price") or 0),
                    "redeemable": bool(r.get("redeemable")), "title": r.get("title"), "slug": r.get("slug"),
                    "outcome": r.get("outcome")})
    return [p for p in out if p["shares"] > 1e-9]


def cash(wallet: str) -> float | None:
    """The wallet's pUSD from a public Polygon node (balanceOf), or None when no node answers."""
    import requests
    data = "0x70a08231" + wallet.lower().removeprefix("0x").rjust(64, "0")
    for url in RPCS:
        try:
            r = requests.post(url, timeout=10, json={"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                                                    "params": [{"to": PUSD, "data": data}, "latest"]})
            result = r.json().get("result")
            if isinstance(result, str) and result.startswith("0x") and len(result) > 2:
                return int(result, 16) / 1e6
        except Exception:
            continue
    return None


def needs_sync(t: dict, now: float, days: float = 2.0) -> bool:
    """Live tickets whose fills can still change: open ones, and finished ones for two days (late reports). A sale
    booked from the wallet (`trade`: the server's own) is a fact, not an order: it never changes."""
    if t.get("mode") != "live" or t.get("trade"):
        return False
    end = ts(t.get("expires")) or now
    return t.get("status") in ("open", "partial", "cancel") or now - end < days * 86400


def trade_keys(fills: list[dict]) -> list[str]:
    """A key per trade, the same on every read: its transaction, outcome, side, price and size (and a count when one
    transaction holds two identical trades)."""
    out, seen = [], {}
    for f in fills:
        k = (f"{f.get('tx') or int(f['ts'])}:{f['outcome_index']}:{f['side']}:{float(f['price']):.6f}:"
             f"{float(f['size']):.6f}")
        seen[k] = seen.get(k, 0) + 1
        out.append(k if seen[k] == 1 else f"{k}#{seen[k]}")
    return out


def match(tickets: list[dict], fills: list[dict], now: float | None = None, used: dict | None = None,
          days: float = 2.0) -> list[dict]:
    """Fill rows for the live tickets, from the wallet's public trades.

    A trade fills a ticket when it is the same market (condition id), outcome and side, inside the ticket's life,
    at its limit or better. Oldest ticket first; each trade's shares are used once. A row is returned only when a
    ticket's state changed: `filled` (all of it, or what filled by the time it expired or was cancelled),
    `partial` (still resting), `expired` / `canceled` (nothing filled). A cancel request (`cancelled_at`) ends a
    ticket's life like an expiry, CANCEL_LAG later (the server withdraws it on its next run), or sooner when a
    replacement on the same market and side is written after the request: from then on the fills are the
    replacement's (Dec 5: P vs BQP's cancelled bid, never placed, took its replacement's fill).

    A trade already booked as a sale of the server's own (a ticket with its `trade` key) fills no ticket. `used`, when
    given, collects each trade's shares the tickets took (index -> shares); `days` widens which finished tickets are
    replayed (`needs_sync`)."""
    now = time.time() if now is None else now
    used = {} if used is None else used
    booked = {t["trade"] for t in tickets if t.get("trade")}
    for i, k in enumerate(trade_keys(fills)):
        if k in booked:
            used[i] = float(fills[i]["size"])
    out = []
    for t in sorted((t for t in tickets if needs_sync(t, now, days)), key=lambda t: ts(t.get("ts")) or 0):
        cond = str(t.get("condition_id") or "").lower()
        if not cond:
            continue
        side_index = 0 if t.get("side") == "YES" else 1
        start = (ts(t.get("ts")) or 0) - SLACK
        end = (ts(t.get("expires")) or now) + SLACK
        cut = ts(t.get("cancelled_at"))
        if cut is not None:
            after = [ts(u.get("ts")) for u in tickets
                     if u is not t and str(u.get("condition_id") or "").lower() == cond and u.get("side") == t.get("side")
                     and u.get("action") == t.get("action") and (ts(u.get("ts")) or 0) >= cut]
            end = min([end, cut + CANCEL_LAG] + [x for x in after if x is not None])
        want, limit, act = float(t["shares"]), float(t["price"]), t.get("action")
        got = paid = 0.0
        for i, f in enumerate(fills):
            if got >= want - 1e-9:
                break
            if (f["condition_id"] != cond or f["outcome_index"] != side_index or f["side"] != act
                    or not start <= f["ts"] <= end):
                continue
            if (act == "BUY" and f["price"] > limit + 1e-6) or (act == "SELL" and f["price"] < limit - 1e-6):
                continue
            take = min(f["size"] - used.get(i, 0.0), want - got)
            if take <= 1e-9:
                continue
            used[i] = used.get(i, 0.0) + take
            got += take
            paid += take * f["price"]
        over = now > (ts(t.get("expires")) or float("inf"))
        if got >= want - 0.01:
            status = "filled"
        elif over or t.get("cancelled_at"):
            status = "filled" if got > 1e-9 else ("canceled" if t.get("cancelled_at") else "expired")
        else:
            status = "partial" if got > 1e-9 else "open"
        price = paid / got if got > 1e-9 else None
        fee = 0.0
        if price is not None and not t.get("post_only", t.get("maker", True)):
            rate, exp = float(t.get("fee_rate") or 0), float(t.get("fee_exp") or 1)
            fee = rate * (price * (1 - price)) ** exp
        row = {"id": t["id"], "status": status, "filled_shares": round(got, 6)}
        if price is not None:
            row["fill_price"] = round(price, 6)
            row["fee"] = round(fee, 6)
        before = (t.get("status"), round(float(t.get("filled_shares") or 0), 6))
        if before != (status, row["filled_shares"]):
            out.append(row)
    return out


def unbooked_sales(tickets: list[dict], fills: list[dict], used: dict, held: dict, auto_at: float) -> list[dict]:
    """The wallet's sales of our bets that no ticket booked, as filled SELL tickets marked with their trade's key
    (`trade`), so each is booked once. João's server sells a bet on its own the minute its side bids `auto_at` or more
    (poly/executor.py `auto_sell_at`): those are `why` AUTOSELL. Any other unticketed sale (by hand on polymarket.com)
    is booked too, as UNTICKETED, so the ledger keeps to what the wallet holds.

    `used`: the shares of each trade (by index) the tickets took (`match`); `held`: (condition id, outcome index) ->
    {"market", "side", "shares", "buy"} for the bets the ledger holds, `buy` one of its BUY tickets. A sale never
    books more shares than the ledger holds."""
    booked = {t["trade"] for t in tickets if t.get("trade")}
    left = {k: float(v["shares"]) for k, v in held.items()}
    out = []
    for i, (f, key) in enumerate(zip(fills, trade_keys(fills))):
        where = (f["condition_id"], f["outcome_index"])
        size = float(f["size"]) - used.get(i, 0.0)
        if f["side"] != "SELL" or where not in held or key in booked or size <= 1e-6 or left[where] <= 1e-6:
            continue
        take = min(size, left[where])
        left[where] -= take
        h, price = held[where], float(f["price"])
        buy = h["buy"]
        rate, exp = float(buy.get("fee_rate") or 0.0), float(buy.get("fee_exp") or 1.0)
        out.append({"id": "auto-" + hashlib.sha1(key.encode()).hexdigest()[:12], "ts": iso(f["ts"]),
                    "market": h["market"], "question": buy.get("question"), "slug": buy.get("slug"),
                    "condition_id": f["condition_id"], "token": buy.get("token"), "side": h["side"],
                    "group": buy.get("group"), "kind": buy.get("kind"), "lane": buy.get("lane"),
                    "action": "SELL", "price": round(price, 6), "shares": round(take, 6), "post_only": False,
                    "maker": False, "expires": iso(f["ts"]), "mode": "live", "status": "filled",
                    "filled_shares": round(take, 6), "fill_price": round(price, 6),
                    "fee": round(rate * (price * (1 - price)) ** exp, 6), "fee_rate": rate, "fee_exp": exp,
                    "why": "AUTOSELL" if price >= auto_at - 1e-6 else "UNTICKETED", "trade": key})
    return out
