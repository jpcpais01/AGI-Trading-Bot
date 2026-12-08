"""The ledger (sighted, phase 2): forecasts, tickets, outcomes and marks, one JSON line each, append-only.

A later row with the same id replaces an earlier one (a ticket's fill, a forecast's informed estimate), so the
files stay append-only and merge cleanly between sessions. Paper tickets fill at once at a conservative price: the
mid for a maker (no credit for the spread), the ask plus the fee for a taker. Live tickets are orders: they fill
only as `python -m poly sync` finds the wallet's trades (`filled_shares`, `fill_price`), and while they rest their
cash is reserved and counts toward the caps.
"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

from . import config as C
from .book import Book


def rows(path: Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    out = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def append(path: Path, row: dict) -> dict:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **row}
    with open(path, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return row


def latest(items: list[dict], key: str = "id") -> list[dict]:
    """The last state of each id, in first-seen order. Later rows override earlier fields, except `ts`: an id keeps
    the time it was first written (a ticket's decision time, which its fills and closing-line value are measured
    from) and `updated` is the time of its last row."""
    merged: dict = {}
    for r in items:
        k = r.get(key)
        first = merged.get(k)
        merged[k] = {**(first or {}), **r}
        if first and first.get("ts") and r.get("ts"):
            merged[k].update(ts=first["ts"], updated=r["ts"])
    return list(merged.values())


def forecasts(path: Path | None = None) -> list[dict]:
    return latest(rows(path or C.FORECASTS))


def tickets(path: Path | None = None) -> list[dict]:
    return latest(rows(path or C.TICKETS))


def outcomes(path: Path | None = None) -> dict:
    return {str(r["market"]): float(r["outcome"]) for r in rows(path or C.OUTCOMES)
            if r.get("outcome") is not None}


def marks(path: Path | None = None) -> dict:
    """Market id -> its marks [(ts, YES mid)], oldest first."""
    out: dict = {}
    for r in rows(path or C.MARKS):
        if r.get("mid") is not None:
            out.setdefault(str(r["market"]), []).append((r["ts"], float(r["mid"])))
    return out


def _epoch(value) -> float | None:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def filled(t: dict) -> float:
    """Shares a ticket has actually traded: all of a filled paper ticket; a live ticket's synced fills."""
    if t.get("mode") == "live":
        if t.get("filled_shares") is not None:
            return float(t["filled_shares"])
        return float(t["shares"]) if t.get("status") == "filled" else 0.0
    return float(t["shares"]) if t.get("status") == "filled" else 0.0


def resting(t: dict, now: float | None = None) -> float:
    """Shares an order may still trade: open or partly filled, not cancelled, not expired. A live order, or a paper
    maker SELL that rests above the mid until a later mark reaches it (`mark` fills it at its limit)."""
    if t.get("status") not in ("open", "partial") or t.get("cancelled_at"):
        return 0.0
    if t.get("mode") != "live" and not t.get("expires"):
        return 0.0                # a paper ticket rests only when it was written as a resting order
    end = _epoch(t.get("expires"))
    if end is not None and end <= (time.time() if now is None else now):
        return 0.0
    return max(0.0, float(t["shares"]) - filled(t))


def live_start(state: dict) -> float:
    """The live book's starting cash: the wallet's cash at go-live plus every deposit, less every withdrawal João
    reported (`poly flow`). Money in or out is neither profit nor loss: it moves the start and the cash together."""
    return (float(state.get("start_cash") or C.START_CASH)
            + sum(float(f.get("usd") or 0.0) for f in state.get("flows") or []))


def account(tix: list[dict], outs: dict, start: float | None = None, mode: str = "paper",
            now: float | None = None) -> dict:
    """Cash, open positions at cost, realized P&L and cash reserved by resting orders, from one mode's tickets
    (paper or live: the two books never mix) and the resolutions."""
    cash = C.START_CASH if start is None else start
    pos: dict = {}
    realized = reserved = pending_catalyst = 0.0
    pending: dict = {}
    pending_groups: dict = {}
    for t in tix:
        if (t.get("mode") or "paper") != mode:
            continue
        if t.get("action") == "BUY" and resting(t, now) > 0:
            amount = resting(t, now) * (float(t["price"]) + float(t.get("fee") or 0.0))
            reserved += amount
            pending[str(t["market"])] = pending.get(str(t["market"]), 0.0) + amount
            if t.get("group"):
                pending_groups[t["group"]] = pending_groups.get(t["group"], 0.0) + amount
            if t.get("kind") == "catalyst":
                pending_catalyst += amount
        shares = filled(t)
        if shares <= 1e-9:
            continue
        key = (str(t["market"]), t["side"])
        p = pos.setdefault(key, {"market": key[0], "side": key[1], "shares": 0.0, "cost": 0.0,
                                 "group": t.get("group"), "kind": t.get("kind", "hold"), "lane": t.get("lane"),
                                 "exit": t.get("exit"), "condition_id": t.get("condition_id"),
                                 "question": t.get("question")})
        price, fee = float(t.get("fill_price") or t["price"]), float(t.get("fee") or 0.0)
        if t["action"] == "BUY":
            cash -= shares * (price + fee)
            p["shares"] += shares
            p["cost"] += shares * (price + fee)
        else:
            sold = min(shares, p["shares"])
            basis = p["cost"] * sold / p["shares"] if p["shares"] else 0.0
            proceeds = sold * (price - fee)
            cash += proceeds
            realized += proceeds - basis
            p["shares"] -= sold
            p["cost"] -= basis
    open_ = {}
    for key, p in pos.items():
        y = outs.get(key[0])
        if p["shares"] <= 1e-9:
            continue
        if y is not None:
            payout = p["shares"] * (y if key[1] == "YES" else 1 - y)
            cash += payout
            realized += payout - p["cost"]
            continue
        open_[key] = p
    return {"cash": cash, "positions": open_, "realized": realized, "reserved": reserved, "pending": pending,
            "pending_groups": pending_groups, "pending_catalyst": pending_catalyst,
            "nav_at_cost": cash + sum(p["cost"] for p in open_.values())}


def auto_sold(tix: list[dict], outs: dict) -> dict:
    """The score of the server's 99c sales (`why` AUTOSELL; poly/config.py AUTO_SELL_AT): how many, what they got,
    and over those whose market has resolved, what the sales got against what holding to the end paid."""
    sales = [t for t in tix if t.get("why") == "AUTOSELL" and filled(t) > 0]

    def got(t):
        return filled(t) * (float(t.get("fill_price") or t["price"]) - float(t.get("fee") or 0.0))
    done = [t for t in sales if outs.get(str(t["market"])) is not None]
    held = sum(filled(t) * (outs[str(t["market"])] if t["side"] == "YES" else 1 - outs[str(t["market"])])
               for t in done)
    return {"n": len(sales), "got": sum(got(t) for t in sales), "resolved": len(done),
            "sold": sum(got(t) for t in done), "held": held}


def sizing_book(acct: dict) -> Book:
    """The caps' view: positions at cost plus resting orders (a pending entry counts as if it filled)."""
    exposure, groups, catalyst = {}, {}, acct.get("pending_catalyst", 0.0)
    for (market, _side), p in acct["positions"].items():
        exposure[market] = exposure.get(market, 0.0) + p["cost"]
        if p.get("group"):
            groups[p["group"]] = groups.get(p["group"], 0.0) + p["cost"]
        if p.get("kind") == "catalyst":
            catalyst += p["cost"]
    for market, amount in acct.get("pending", {}).items():
        exposure[market] = exposure.get(market, 0.0) + amount
    for group, amount in acct.get("pending_groups", {}).items():
        groups[group] = groups.get(group, 0.0) + amount
    markets = {m for m, _ in acct["positions"]} | set(acct.get("pending", {}))
    return Book(nav=acct["nav_at_cost"], cash=acct["cash"] - acct.get("reserved", 0.0), exposure=exposure,
                groups=groups, catalyst=catalyst, positions=len(markets))
