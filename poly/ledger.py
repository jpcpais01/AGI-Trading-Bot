"""The ledger (sighted, phase 2): forecasts, tickets, outcomes and marks, one JSON line each, append-only.

A later row with the same id replaces an earlier one (a ticket's fill, a forecast's informed estimate), so the
files stay append-only and merge cleanly between sessions. Paper tickets fill at once at a conservative price: the
mid for a maker (no credit for the spread), the ask plus the fee for a taker.
"""
from __future__ import annotations

import json
import time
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
    """The last state of each id, in first-seen order; fields of later rows override earlier ones."""
    merged: dict = {}
    for r in items:
        k = r.get(key)
        merged[k] = {**merged.get(k, {}), **r}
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


def account(tix: list[dict], outs: dict, start: float | None = None) -> dict:
    """Cash, open positions at cost, and realized P&L from the filled tickets and the resolutions."""
    cash = C.START_CASH if start is None else start
    pos: dict = {}
    realized = 0.0
    for t in tix:
        if t.get("status") != "filled":
            continue
        key = (str(t["market"]), t["side"])
        p = pos.setdefault(key, {"market": key[0], "side": key[1], "shares": 0.0, "cost": 0.0,
                                 "group": t.get("group"), "kind": t.get("kind", "hold"), "lane": t.get("lane"),
                                 "exit": t.get("exit")})
        shares, price, fee = float(t["shares"]), float(t["fill_price"]), float(t.get("fee") or 0.0)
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
    return {"cash": cash, "positions": open_, "realized": realized,
            "nav_at_cost": cash + sum(p["cost"] for p in open_.values())}


def sizing_book(acct: dict) -> Book:
    exposure, groups, catalyst = {}, {}, 0.0
    for (market, _side), p in acct["positions"].items():
        exposure[market] = exposure.get(market, 0.0) + p["cost"]
        if p.get("group"):
            groups[p["group"]] = groups.get(p["group"], 0.0) + p["cost"]
        if p.get("kind") == "catalyst":
            catalyst += p["cost"]
    return Book(nav=acct["nav_at_cost"], cash=acct["cash"], exposure=exposure, groups=groups, catalyst=catalyst,
                positions=len({m for m, _ in acct["positions"]}))
