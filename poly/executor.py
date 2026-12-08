#!/usr/bin/env python3
"""The Polymarket council's executor: the only code that holds a key. It runs on João's own server or computer, never
in the cloud where the council meets.

    python poly/executor.py setup           once: a new session key, authorized by your wallet
    python poly/executor.py check           the wallet, the key, the cash, and whether Polymarket takes orders from
                                            this computer's location (places nothing)
    python poly/executor.py check --order   also rests one $1 bid far below a market and cancels it (the self-test)
    python poly/executor.py run             DRY RUN: what it would do with the council's open tickets
    python poly/executor.py run --live      places and cancels the council's orders for real
    python poly/executor.py install         `run --live` every minute (`--every 5`: every 5 minutes): a systemd
                                            timer (Linux) or Task Scheduler (Windows); `uninstall` stops it
    python poly/executor.py status          its key, schedule, limits, open orders and recent log (local only)
    python poly/executor.py revoke          ends the session key (asks for the owner key again)

Why it is safe to leave running:
- The session key can place and cancel orders for your Deposit Wallet but cannot withdraw (Polymarket's rule). Its
  private key lives in your OS keychain (Windows, macOS) or, on Linux, in ~/.poly-executor/session.key, a file only
  your user can read (like an SSH key: a server's scheduled runs have no keychain to unlock). The owner key is typed
  once at setup and revoke, and never stored.
- It reads the council's tickets from the journal branch with `git fetch` and `git show`. It never pulls code,
  commits or pushes, so the code that holds the key is only ever what you last pulled yourself. On Linux each
  scheduled run is sandboxed by systemd: it can write only ~/.poly-executor and the repository's .git.
- Its limits live in ~/.poly-executor/config.json on this computer: the council cannot change them.
- It acts only while the council's state says LIVE. A pause stops buys; sells and cancels still go through.
- One sale it makes on its own, between councils: a council bet whose side bids 99c or more is sold at once, only
  into bids of 99c or more (João, 2026-12-08: "auto sell at 99c"). `auto_sell_at` in config.json moves the line;
  null turns it off. The council books the sale from the wallet's public trades at its next sync.
- It places nothing while Polymarket says this computer's location may not trade (polymarket.com/api/geoblock).
- It never calls the order heartbeat (that would arm a cancel-all on the account) and never moves funds.

Needs Python 3.11+, git, and `pip install -r poly/requirements-executor.txt`. Guides: poly/EXECUTOR.md (any
computer) and poly/AWS.md (an always-on server on AWS).
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from decimal import ROUND_DOWN, ROUND_UP, Decimal
from pathlib import Path

HOME = Path(os.environ.get("POLY_EXECUTOR_HOME") or Path.home() / ".poly-executor")
REPO = Path(__file__).resolve().parent.parent
SERVICE = "poly-council-executor"            # the keychain entry; its user name is the session key's address
KEY_FILE = "session.key"                     # Linux: the session key, in a file only its owner can read
TASK = "Polymarket council executor"         # the Windows scheduled task
UNIT = "poly-executor"                       # Linux: the systemd service (one run) and its timer
UNIT_DIR = Path("/etc/systemd/system")
TICKETS = "poly_journal/ledger/tickets.jsonl"
STATE = "poly_journal/state.json"
GAMMA = "https://gamma-api.polymarket.com"
DATA = "https://data-api.polymarket.com"     # public wallet data: what the wallet holds (no key)
CLOB = "https://clob.polymarket.com"          # public order books (no key)
GEOBLOCK = "https://polymarket.com/api/geoblock"   # Polymarket's answer to "may this IP address place orders?"
# Polygon's public RPCs, first to last: the SDK reads the wallet's approvals and balances through one. Its own
# default (polygon.drpc.org) refused those batched reads from AWS and other cloud addresses on 2026-12-04 ("blocked
# by Cloudflare with status 400"); PublicNode answered every one. A call moves on when one refuses. A list of URLs
# under "rpc" in config.json replaces this one.
RPCS = ("https://polygon-bor-rpc.publicnode.com", "https://polygon.drpc.org", "https://1rpc.io/matic")
# Never trade markets about our own maker or its leaders: a copy of the council's poly/config.py RECUSE, which a
# test holds equal.
RECUSE = re.compile(r"\b(?:anthropic|claude|amodei)\b", re.I)
# Never buy a weather market (João, 2026-12-06: "from now on dont trade weather markets"): a copy of the council's
# poly/config.py WEATHER, which a test holds equal. A held one may still be sold.
WEATHER = re.compile(
    r"temperature|[°º]\s*[cf]\b|\bweather\b|hurricanes?\b|"
    r"(?<!eurofighter )typhoons?\b(?![- ](?:jets?|fighters?))|cyclones?\b|tornado(?:es|s)?\b(?![- ]cash)|"
    r"(?:tropical|named|winter|ice)[- ]storms?\b|storm[- ]surge|blizzards?\b|"
    r"(?<!jon )\bsnow(?:fall|storms?|s|y|ing)?\b(?![- ](?:white|patrol))|\brain(?:fall|s|y|ing)?\b|"
    r"precipitation|heat[- ]?waves?\b|cold[- ]?(?:snaps?|waves?)\b|hottest(?![- ]100)|warmest|coldest|"
    r"\bel[- ]ni[nñ]o\b|\bla[- ]ni[nñ]a\b|sea[- ]ice|white[- ]christmas|monsoons?\b|"
    r"wind[- ]?(?:speeds?|chill|gusts?)\b|humidity", re.I)
# Never buy a side the market prices outside 75-95c, one the council rates under 75%, or in a market due more than 30
# days out (João, 2026-12-07: "first it has to be between 75 and 95, and our prediction must be even bigger", "at
# most 1 month away"): copies of the council's poly/config.py SIDE_PRICE_BAND and DAYS_BAND, which a test holds
# equal. A buy ticket's `mid` is its side's mid when the council decided, `q` the council's number for that side,
# `due` its due date and `market_end` its scheduled end (read when a ticket has no `due`); a ticket without them
# (written before 2026-12-06) is not refused for them, and a sale never is.
SIDE_PRICE_BAND = (0.75, 0.95)
MIN_SIDE_PROB = SIDE_PRICE_BAND[0]
MAX_DAYS = 30.0
# Sell a council bet the minute its side bids 99c or more, between councils and whatever the tickets say (João,
# 2026-12-08 21:08 UTC: "auto sell at 99c and at 98c sell if needed money"; the 98c half is the council's, when a
# new bet lacks cash). A fill-and-kill sale that takes only bids at or above the line: what they cannot take stays
# held and is tried again AUTO_SELL_RETRY later. Only sides a live council BUY ticket bought, only while the council
# is LIVE in this wallet; a pause does not stop it (it is a sale). The council's backtest said it costs money on
# average (poly/DESIGN.md: $313 vs $355 selling 98c+ only to fund a bet); João chose it after seeing that.
# `auto_sell_at` in config.json moves the line, null (or 1) turns it off. DEFAULTS' value is a copy of the
# council's poly/config.py AUTO_SELL_AT, which a test holds equal.
AUTO_SELL_RETRY = 600                         # seconds before the same bet is tried again
AUTO_SELL_REST = 6 * 3600                     # ... after a try that found too few shares to sell, or a closed market
OPEN = {"LIVE", "DELAYED"}                    # an order in any other state is done
CENT = Decimal("0.01")
DEFAULTS = {
    "repo": str(REPO), "branch": "claude/poly-journal",
    "max_order_usd": 15.0,          # one buy, at its limit price
    "max_day_usd": 60.0,            # all buys placed in any 24 hours
    "max_open_orders": 10,
    "max_ticket_age_hours": 3.0,    # a decision older than this is a different trade: skipped, never placed late
    "price_min": 0.02, "price_max": 0.98,
    "max_through_mid": 0.05,        # never buy more than 5 points above the mid now (sell: 15 below)
    "auto_sell_at": 0.99,           # sell a held council bet whose side bids this or more (null: never)
}
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)      # no console flash from pythonw on Windows


# ---- local files: config, orders, log ----

def utc(t: float | None = None) -> str:
    return datetime.fromtimestamp(time.time() if t is None else t, timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def epoch(value) -> float | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def number(value) -> float | None:
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if x == x else None


def load(name: str, default):
    try:
        return json.loads((HOME / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save(name: str, obj) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    tmp = HOME / (name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True), encoding="utf-8")
    os.replace(tmp, HOME / name)


def log(msg: str, quiet: bool = False) -> None:
    line = f"{utc()} {msg}"
    print(line)
    if not quiet:
        HOME.mkdir(parents=True, exist_ok=True)
        with open(HOME / "executor.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")


def config() -> dict:
    return {**DEFAULTS, **load("config.json", {})}


def latest(rows: list[dict]) -> list[dict]:
    """The last state of each ticket id (the journal's merge rule): later rows override fields, but a ticket keeps
    the time it was decided."""
    merged: dict = {}
    for r in rows:
        k = r.get("id")
        first = merged.get(k)
        merged[k] = {**(first or {}), **r}
        if first and first.get("ts"):
            merged[k]["ts"] = first["ts"]
    return list(merged.values())


# ---- the council's journal (read-only) ----

def git(cfg: dict, *args: str) -> str:
    r = subprocess.run(["git", "-C", cfg["repo"], *args], capture_output=True, encoding="utf-8", errors="replace",
                       timeout=90, creationflags=NOWIN)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout or "git failed").strip().splitlines()[-1])
    return r.stdout


def read_journal(cfg: dict) -> tuple[list[dict], dict, str]:
    """The council's tickets and state from origin/<branch>. Fetch only: the working tree is never touched."""
    note = ""
    try:
        git(cfg, "fetch", "--quiet", "origin", cfg["branch"])
    except Exception as e:
        note = f"git fetch failed ({e}); using the journal as last fetched"
    ref = f"origin/{cfg['branch']}"
    rows = []
    try:
        for line in git(cfg, "show", f"{ref}:{TICKETS}").splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    except Exception:
        pass
    try:
        state = json.loads(git(cfg, "show", f"{ref}:{STATE}"))
    except Exception:
        state = {}
    return latest(rows), state, note


# ---- what to do (pure: no network) ----

def refuse(t: dict, state: dict, now: float, cfg: dict, day: float, open_n: int) -> tuple[str, bool]:
    """Why a ticket may not be placed now ('' if it may), and whether that is final."""
    if state.get("mode") != "live":
        return "the council is in paper mode", False
    if str(state.get("wallet") or "").lower() != str(cfg.get("wallet") or "").lower():
        return "the council's wallet is not this executor's wallet", False
    act, side = t.get("action"), t.get("side")
    if act not in ("BUY", "SELL") or side not in ("YES", "NO"):
        return "not a BUY or SELL of YES or NO", True
    if act == "BUY" and state.get("paused"):
        return f"the council is paused ({state['paused']})", False
    words = f"{t.get('question') or ''} {t.get('slug') or ''}"
    if RECUSE.search(words):
        return "a market about our own maker", True
    if act == "BUY" and (t.get("lane") == "weather" or WEATHER.search(words)):
        return "a weather market (João: no weather markets)", True
    q, mid, end = number(t.get("q")), number(t.get("mid")), epoch(t.get("due") or t.get("market_end"))
    lo, hi = SIDE_PRICE_BAND
    if act == "BUY" and mid is not None and not lo - 1e-9 <= mid <= hi + 1e-9:
        return f"this side is priced {mid * 100:.1f}c: outside the {lo * 100:.0f}-{hi * 100:.0f}c band (João)", True
    if act == "BUY" and q is not None and q < MIN_SIDE_PROB - 1e-9:
        return f"the council rates this side {q * 100:.1f}%: under the {MIN_SIDE_PROB * 100:.0f}% floor (João)", True
    if act == "BUY" and end is not None and end - now > MAX_DAYS * 86400:
        return f"the market is due in {(end - now) / 86400:.0f} days: past the {MAX_DAYS:g}-day limit (João)", True
    made, ends = epoch(t.get("ts")), epoch(t.get("expires"))
    if made is None or now - made > float(cfg["max_ticket_age_hours"]) * 3600:
        return f"stale: decided more than {cfg['max_ticket_age_hours']:g} hours ago", True
    if ends is None or ends < now + 240:
        return "it expires before it could rest", True
    price, shares = float(t.get("price") or 0), float(t.get("shares") or 0)
    if not float(cfg["price_min"]) <= price <= float(cfg["price_max"]):
        return f"price {price:g} is outside {cfg['price_min']:g}-{cfg['price_max']:g}", True
    if shares <= 0:
        return "no shares", True
    if act == "BUY":
        notional = price * shares
        if notional > float(cfg["max_order_usd"]) + 1e-9:
            return f"${notional:.2f} is over the ${float(cfg['max_order_usd']):g} order limit", True
        if day + notional > float(cfg["max_day_usd"]) + 1e-9:
            return f"the ${float(cfg['max_day_usd']):g} daily buying limit is used up", False
    if open_n >= int(cfg["max_open_orders"]):
        return f"{open_n} orders already open", False
    return "", False


def plan(tickets: list[dict], state: dict, orders: dict, now: float, cfg: dict) -> list[tuple[str, dict, str]]:
    """Actions, in order: cancels the council asked for, checks of our open orders, new orders, skips."""
    cancels, checks, places, skips = [], [], [], []
    day = sum(o.get("notional", 0.0) for o in orders.values()
              if (o.get("order_id") or o.get("uncertain")) and o.get("action") == "BUY"
              and now - o.get("placed", 0) < 86400)
    open_n = sum(1 for o in orders.values() if o.get("open"))
    for t in tickets:
        tid = str(t.get("id"))
        mine = orders.get(tid)
        if mine:
            if (t.get("status") == "cancel" or t.get("cancelled_at")) and mine.get("open"):
                cancels.append(("cancel", t, t.get("why") or "the council withdrew it"))
            continue
        if t.get("mode") != "live" or t.get("status") != "open" or t.get("cancelled_at"):
            continue
        why, final = refuse(t, state, now, cfg, day, open_n)
        if why:
            skips.append(("skip" if final else "wait", t, why))
            continue
        places.append(("place", t, ""))
        open_n += 1
        if t["action"] == "BUY":
            day += float(t["price"]) * float(t["shares"])
    for tid, o in orders.items():
        if o.get("open"):
            checks.append(("check", {"id": tid}, ""))
    return cancels + checks + places + skips


def auto_line(cfg: dict) -> float | None:
    """The auto-sale line from config.json, or None when it is off (null, 0, 1 or more, or not a number)."""
    at = number(cfg.get("auto_sell_at"))
    return at if at is not None and 0.5 <= at < 1 else None


def bought_sides(tickets: list[dict]) -> dict[tuple[str, int], dict]:
    """(condition id, outcome index: 0 YES, 1 NO) -> the first live council BUY ticket of that side: the sides the
    council bought, the only ones the auto-sale may sell."""
    out: dict = {}
    for t in tickets:
        if (t.get("mode") == "live" and t.get("action") == "BUY" and t.get("condition_id") and t.get("market")
                and t.get("side") in ("YES", "NO")):
            out.setdefault((str(t["condition_id"]).lower(), 0 if t["side"] == "YES" else 1), t)
    return out


def auto_sales(tickets: list[dict], positions: list[dict], bids: dict, at: float, orders: dict,
               now: float) -> list[dict]:
    """The council's bets this wallet holds whose side bids `at` or more now (from the public book), each with the
    council's BUY ticket that names its market. Not a bet tried in the last AUTO_SELL_RETRY seconds, nor one with an
    order of ours open in its market (a ticket's sale goes first). Pure: no network."""
    mine = bought_sides(tickets)
    busy = {str(o.get("market")) for o in orders.values() if o.get("open")}
    tried = {str(o.get("token")) for o in orders.values() if o.get("auto") and now - float(o.get("placed") or 0) < (
        AUTO_SELL_REST if any(w in str(o.get("skipped") or "") for w in ("minimum", "not accepting"))
        else AUTO_SELL_RETRY)}
    out = []
    for p in positions:
        t = mine.get((str(p.get("condition_id") or "").lower(), p.get("outcome_index")))
        bid = bids.get(str(p.get("token")))
        if (t is None or p.get("redeemable") or float(p.get("shares") or 0) <= 0 or bid is None
                or bid < at - 1e-9 or str(t["market"]) in busy or str(p.get("token")) in tried):
            continue
        out.append({"ticket": t, "token": str(p["token"]), "shares": float(p["shares"]), "bid": bid})
    return out


def on_tick(price, tick, action: str) -> Decimal:
    """A price on the tick grid, never worse for us: buys round down, sells round up."""
    t, p = Decimal(str(tick)), Decimal(str(price))
    steps = (p / t).to_integral_value(rounding=ROUND_DOWN if action == "BUY" else ROUND_UP)
    return (steps * t).quantize(t)


# ---- the exchange (the only code that talks to Polymarket with the key) ----

class Exchange:
    """A thin wrapper over the official SDK's SecureClient, signed by the session key."""

    def __init__(self, client):
        self.c = client

    def closed_only(self) -> bool:
        return bool(self.c.get_closed_only_mode())

    def cash(self) -> float:
        return self.c.get_balance_allowance(asset_type="COLLATERAL").balance / 1e6

    def held(self, asset: str, v2: bool) -> float:
        kind = "CONDITIONAL-V2" if v2 else "CONDITIONAL"
        return self.c.get_balance_allowance(asset_type=kind, asset_id=asset).balance / 1e6

    def market(self, market_id: str) -> dict:
        m = self.c.get_market(id=str(market_id))
        v2 = str(getattr(m.version, "value", m.version) or "").lower() == "v2"

        def asset(o):
            return str(o.position_id if v2 else o.token_id)

        return {"condition_id": str(m.condition_id).lower(), "yes": asset(m.outcomes.yes), "no": asset(m.outcomes.no),
                "v2": v2, "question": m.question or "", "slug": m.slug or "",
                "open": m.state.accepting_orders is not False and not m.state.closed,
                "tick": float(m.trading.minimum_tick_size or 0.01), "min_size": float(m.trading.minimum_order_size or 5)}

    def book(self, asset: str) -> dict:
        b = self.c.get_order_book(asset_id=asset)
        bids, asks = [float(x.price) for x in b.bids], [float(x.price) for x in b.asks]
        return {"bid": max(bids) if bids else None, "ask": min(asks) if asks else None,
                "tick": float(b.tick_size), "min_size": float(b.min_order_size)}

    def place(self, asset: str, action: str, price: Decimal, size: Decimal, post_only: bool, expiration: int) -> dict:
        r = self.c.place_limit_order(asset_id=asset, side=action, price=str(price), size=str(size),
                                     post_only=post_only, expiration=expiration)
        if r.ok:
            return {"ok": True, "order_id": r.order_id, "status": str(r.status).upper()}
        return {"ok": False, "code": str(r.code), "message": r.message}

    def sell_now(self, asset: str, size: Decimal, floor: Decimal) -> dict:
        """A market sale that takes only bids at `floor` or better; what they cannot take is cancelled (FAK)."""
        r = self.c.place_market_order(asset_id=asset, side="SELL", shares=str(size), min_price=str(floor),
                                      order_type="FAK")
        if r.ok:
            return {"ok": True, "order_id": r.order_id, "status": str(r.status).upper()}
        return {"ok": False, "code": str(r.code), "message": r.message}

    def cancel(self, order_id: str) -> tuple[bool, str]:
        r = self.c.cancel_order(order_id=order_id)
        if order_id in r.canceled:
            return True, ""
        return False, str(r.not_canceled.get(order_id, "not cancelled"))

    def order(self, order_id: str) -> dict:
        o = self.c.get_order(order_id=order_id)
        return {"status": str(o.status).upper(), "matched": float(o.size_matched), "size": float(o.original_size)}


def geoblock() -> dict | None:
    """Polymarket's own answer for this computer's IP address: may it place orders? None if it doesn't answer (the
    exchange still enforces it). Only the country and region are kept, never the address."""
    try:
        req = urllib.request.Request(GEOBLOCK, headers={"User-Agent": "poly-executor/0.1"})
        with urllib.request.urlopen(req, timeout=15) as r:
            g = json.loads(r.read().decode())
        where = str(g.get("country") or "?") + (f" ({g['region']})" if g.get("region") else "")
        return {"blocked": bool(g.get("blocked")), "where": where}
    except Exception:
        return None


def _public(url: str, body=None):
    """GET (or POST `body` as JSON) one of Polymarket's public endpoints. A browser-like User-Agent: without one the
    CLOB answers 403."""
    data = None if body is None else json.dumps(body).encode()
    headers = {"User-Agent": "poly-executor/0.1", **({"Content-Type": "application/json"} if data else {})}
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=20) as r:
        return json.loads(r.read().decode())


def wallet_positions(wallet: str) -> list[dict]:
    """What the wallet holds now, from Polymarket's public data (no key)."""
    out, cursor = [], None
    for _ in range(20):
        q = urllib.parse.urlencode({"user": wallet, "limit": 100, **({"cursor": cursor} if cursor else {})})
        page = _public(f"{DATA}/v2/positions?{q}")
        for r in page.get("data") or []:
            if r.get("outcome_index") is None:
                continue
            out.append({"condition_id": str(r.get("condition_id") or "").lower(), "token": str(r.get("token_id") or ""),
                        "outcome_index": int(r["outcome_index"]), "shares": number(r.get("current_size")) or 0.0,
                        "redeemable": bool(r.get("redeemable"))})
        more = page.get("pagination") or {}
        cursor = more.get("next_cursor")
        if not page.get("data") or not more.get("has_more") or not cursor:
            break
    return [p for p in out if p["shares"] > 1e-9]


def best_bids(tokens: list[str]) -> dict[str, float | None]:
    """Each token's best bid now, from the public order books (one request for all)."""
    out: dict = {}
    for i in range(0, len(tokens), 100):
        for b in _public(f"{CLOB}/books", [{"token_id": t} for t in tokens[i:i + 100]]) or []:
            bids = [x for x in (number(lv.get("price")) for lv in b.get("bids") or []) if x is not None]
            out[str(b.get("asset_id"))] = max(bids) if bids else None
    return out


def find_auto_sales(tickets: list[dict], state: dict, orders: dict, now: float, cfg: dict) -> list[dict]:
    """The bets to sell now under the auto-sale line: two public reads (the wallet's positions, then the books of the
    council's bets in it), no key. Nothing while the line is off, the council is not live, or its wallet is not this
    executor's."""
    at = auto_line(cfg)
    if (at is None or state.get("mode") != "live"
            or str(state.get("wallet") or "").lower() != str(cfg.get("wallet") or "").lower()):
        return []
    mine = bought_sides(tickets)
    held = [p for p in wallet_positions(cfg["wallet"]) if (p["condition_id"], p["outcome_index"]) in mine
            and not p["redeemable"]]
    if not held:
        return []
    return auto_sales(tickets, held, best_bids([p["token"] for p in held]), at, orders, now)


# ---- the session key: the OS keychain, or a file only you can read ----

def key_store(cfg: dict) -> str:
    """'keychain' on Windows and macOS. 'file' on Linux: a server's scheduled runs (and cron on a desktop) have no
    keychain they can unlock, so the key is a file only its owner can read, in a folder only its owner can open."""
    return cfg.get("key_store") or ("file" if sys.platform.startswith("linux") else "keychain")


def private_home() -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        os.chmod(HOME, 0o700)


def ready_store(store: str) -> str:
    """Where the key will go, checked before the owner key is asked for (never an authorized key with no home)."""
    if store == "file":
        private_home()
        return f"{HOME / KEY_FILE} (only your user can read it)"
    try:
        import keyring
        from keyring.backends import fail
    except ImportError:
        sys.exit("The keychain library is missing: `pip install keyring`, or set \"key_store\": \"file\" in "
                 f"{HOME / 'config.json'}.")
    if isinstance(keyring.get_keyring(), fail.Keyring):
        sys.exit(f"This computer has no keychain the executor can use: set \"key_store\": \"file\" in "
                 f"{HOME / 'config.json'} to keep the key in a file only you can read.")
    return "your OS keychain"


def store_key(store: str, address: str, secret: str) -> None:
    if store == "keychain":
        import keyring
        keyring.set_password(SERVICE, address, secret)
        if keyring.get_password(SERVICE, address) != secret:
            raise RuntimeError("the keychain did not keep the session key")
        return
    private_home()
    path, tmp = HOME / KEY_FILE, HOME / (KEY_FILE + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        if os.name != "nt":
            os.fchmod(fd, 0o600)
        os.write(fd, (secret + "\n").encode())
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, path)


def read_key(store: str, address: str) -> str:
    """The session key's private key, or exit saying what to do."""
    if store == "keychain":
        import keyring
        secret = keyring.get_password(SERVICE, address)
        if not secret:
            sys.exit("The session key is missing from your keychain: run `setup` again.")
        return secret
    path = HOME / KEY_FILE
    try:
        st = path.stat()
        secret = path.read_text(encoding="utf-8").strip()
    except OSError:
        sys.exit(f"The session key file {path} is missing: run `setup` again.")
    if os.name != "nt" and (st.st_mode & 0o077 or st.st_uid != os.getuid()):
        sys.exit(f"{path} is open to other users of this computer, so it is not used: `chmod 600 {path}`, or run "
                 f"`setup` again for a new key.")
    from eth_account import Account
    try:
        mine = Account.from_key(secret).address
    except Exception:
        mine = ""
    if mine.lower() != address.lower():
        sys.exit(f"{path} does not hold the session key that setup authorized: run `setup` again.")
    return secret


def drop_key(store: str, address: str) -> None:
    try:
        if store == "keychain":
            import keyring
            keyring.delete_password(SERVICE, address)
        else:
            (HOME / KEY_FILE).unlink(missing_ok=True)
    except Exception:
        pass


def rpcs(cfg: dict) -> list[str]:
    mine = cfg.get("rpc")
    urls = [mine] if isinstance(mine, str) else list(mine or ())
    return [u for u in urls if isinstance(u, str) and u.startswith("https://")] or list(RPCS)


class FailoverRpc:
    """The SDK's Polygon RPC transport, over several public RPCs. A call goes to the one that last answered and moves
    on when it refuses (an error status, a rate limit, a dropped connection). A batch it refuses goes again as single
    calls first: some free RPCs take no batches."""

    def __init__(self, urls, make):
        self.urls, self.make, self.open, self.good = list(urls), make, {}, 0

    def _transport(self, i: int):
        if i not in self.open:
            self.open[i] = self.make(self.urls[i])
        return self.open[i]

    def post_json(self, path, *, json, **kw):
        first = None
        for k in range(len(self.urls)):
            i = (self.good + k) % len(self.urls)
            try:
                out = self._send(self._transport(i), path, json, kw)
            except Exception as e:                  # noqa: BLE001 - the next RPC; the first one's error if none answers
                first = e if first is None else first
                continue
            self.good = i
            return out
        raise first

    @staticmethod
    def _send(t, path, payload, kw):
        try:
            return t.post_json(path, json=payload, **kw)
        except Exception:
            if not isinstance(payload, list) or len(payload) < 2:
                raise
            return [t.post_json(path, json=one, **kw) for one in payload]

    def close(self) -> None:
        for t in self.open.values():
            try:
                t.close()
            except Exception:
                pass


def polymarket_client(private_key: str, wallet: str, cfg: dict, **kw):
    """SecureClient.create, reading Polygon through our RPCs (RPCS) instead of the SDK's single default."""
    from polymarket import SecureClient
    env = _environment(cfg)
    client = SecureClient.create(private_key=private_key, wallet=wallet, **({"environment": env} if env else {}), **kw)
    try:
        from polymarket.clients._transport import SyncTransport
        rpc = client._ctx.rpc
        old, rpc._transport = rpc._transport, FailoverRpc(rpcs(cfg), lambda url: SyncTransport(base_url=url))
        old.close()
    except (ImportError, AttributeError):
        pass                                        # another SDK version: the first RPC alone (the environment's)
    return client


def _environment(cfg: dict):
    """Polymarket's production settings with the first of our RPCs; None (the SDK's own) if this SDK can't."""
    try:
        import dataclasses
        from polymarket._internal.environment import PRODUCTION_CONFIG, with_environment_config
        from polymarket.environments import PRODUCTION
        return with_environment_config(PRODUCTION, config=dataclasses.replace(PRODUCTION_CONFIG, rpc_url=rpcs(cfg)[0]))
    except (ImportError, AttributeError, TypeError):
        return None


def session_client(cfg: dict):
    if not cfg.get("session_address") or not cfg.get("wallet"):
        sys.exit("No session key yet: run `python poly/executor.py setup` first.")
    secret = read_key(key_store(cfg), cfg["session_address"])
    return polymarket_client(secret, cfg["wallet"], cfg)


# ---- doing it ----

def cfg_value(key: str):
    return config().get(key, DEFAULTS.get(key))


def place(t: dict, ex: Exchange, orders: dict, live: bool, now: float) -> None:
    tid = str(t["id"])
    m = ex.market(t["market"])
    final = None
    if t.get("condition_id") and m["condition_id"] != str(t["condition_id"]).lower():
        final = "the market's condition id does not match the ticket"
    elif RECUSE.search(f"{m['question']} {m['slug']}"):
        final = "a market about our own maker"
    elif t["action"] == "BUY" and WEATHER.search(f"{m['question']} {m['slug']}"):
        final = "a weather market (João: no weather markets)"
    elif not m["open"]:
        final = "the market is not accepting orders"
    if final:
        orders[tid] = {"skipped": final, "placed": now}
        log(f"SKIP {tid}: {final}")
        return
    action, asset = t["action"], (m["yes"] if t["side"] == "YES" else m["no"])
    b = ex.book(asset)                                  # the book's own tick and minimum are the ones enforced
    tick, minimum = b["tick"] or m["tick"], b["min_size"] or m["min_size"]
    price = on_tick(t["price"], tick, action)
    size = Decimal(str(t["shares"])).quantize(CENT, rounding=ROUND_DOWN)
    if action == "SELL":
        size = min(size, Decimal(str(ex.held(asset, m["v2"]))).quantize(CENT, rounding=ROUND_DOWN))
    why = ""
    if size < Decimal(str(minimum)):
        why = f"{size} shares is under the {minimum:g}-share minimum"
    elif b["bid"] is not None and b["ask"] is not None:
        mid, room = (b["bid"] + b["ask"]) / 2, float(cfg_value("max_through_mid"))
        room = room if action == "BUY" else 3 * room    # an exit may cross a wide spread; a buy may not
        if (action == "BUY" and float(price) > mid + room) or (action == "SELL" and float(price) < mid - room):
            why = f"the limit {price} is more than {room * 100:g} points through the market's mid {mid:.3f} now"
    if why:
        orders[tid] = {"skipped": why, "placed": now}
        log(f"SKIP {tid}: {why}")
        return
    if action == "BUY":
        resting = sum(o["remaining"] for o in orders.values() if o.get("open") and o.get("action") == "BUY")
        cash = ex.cash()
        if float(price * size) + resting > cash + 1e-9:
            log(f"WAIT {tid}: ${float(price * size):.2f} needed, ${cash:.2f} cash with ${resting:.2f} resting",
                quiet=True)
            return
    post_only = bool(t.get("post_only", t.get("maker", True)))
    expiration = int(epoch(t["expires"])) + 60          # Polymarket ends a GTD order one minute early
    what = (f"{action} {size} {t['side']} @ {price} {'post-only ' if post_only else ''}until {t['expires']} · "
            f"{(t.get('question') or m['question'])[:70]}")
    if not live:
        log(f"DRY RUN would place {tid}: {what}", quiet=True)
        return
    orders[tid] = {"uncertain": "the request to place it failed midway", "placed": now, "action": action,
                   "notional": float(price * size), "market": str(t["market"]), "expires": t["expires"]}
    save("orders.json", orders)                         # if the request dies midway, it is never placed twice
    r = ex.place(asset, action, price, size, post_only, expiration)
    if not r["ok"] and post_only and "cross" in r.get("code", ""):
        b = ex.book(asset)                              # the market moved our way: rest one tick inside it
        if action == "BUY" and b["ask"] is not None and b["ask"] - tick > 0:
            better = on_tick(b["ask"] - tick, tick, "BUY")
            if better < price:
                price, r = better, ex.place(asset, action, better, size, post_only, expiration)
        elif action == "SELL" and b["bid"] is not None and b["bid"] + tick < 1:
            better = on_tick(b["bid"] + tick, tick, "SELL")
            if better > price:
                price, r = better, ex.place(asset, action, better, size, post_only, expiration)
    if r["ok"]:
        done = r["status"] == "MATCHED"
        orders[tid] = {"order_id": r["order_id"], "status": r["status"], "open": not done, "placed": now,
                       "action": action, "price": float(price), "size": float(size),
                       "notional": float(price * size), "remaining": 0.0 if done else float(price * size),
                       "market": str(t["market"]), "expires": t["expires"]}
        log(f"PLACED {tid}: {what} -> {r['status'].lower()}")
    else:
        orders[tid] = {"rejected": f"{r.get('code')}: {r.get('message')}", "placed": now}
        log(f"REJECTED {tid}: {r.get('code')} ({r.get('message')})")


def check(tid: str, ex: Exchange, orders: dict) -> None:
    o = orders[tid]
    try:
        info = ex.order(o["order_id"])
    except Exception as e:
        if "404" in str(e):
            info = {"status": "GONE", "matched": o.get("matched", 0.0), "size": o.get("size", 0.0)}
        else:
            raise
    o["status"], o["matched"] = info["status"], info["matched"]
    o["remaining"] = max(0.0, (o.get("size", 0.0) - info["matched"]) * o.get("price", 0.0))
    if info["status"] not in OPEN:
        o["open"], o["remaining"] = False, 0.0
        log(f"DONE {tid}: {info['status'].lower()}, {info['matched']:g} of {o.get('size', 0):g} shares traded")


def cancel(t: dict, ex: Exchange, orders: dict, live: bool, why: str) -> None:
    tid = str(t["id"])
    o = orders[tid]
    if not live:
        log(f"DRY RUN would cancel {tid} ({why})", quiet=True)
        return
    ok, reason = ex.cancel(o["order_id"])
    if ok or "matched" in reason.lower() or "not found" in reason.lower():
        o["open"], o["remaining"], o["status"] = False, 0.0, "CANCELED" if ok else reason.upper()
    log(f"CANCEL {tid}: {'done' if ok else reason} ({why})")


def auto_sell(sale: dict, ex: Exchange, orders: dict, live: bool, now: float, at: float) -> None:
    """Sell one bet the auto-sale found, after checking the market and the book again with the key's client: all
    the shares held, only into bids at `at` or better (a fill-and-kill sale). Every attempt is noted in orders.json
    (`auto`), so the same bet waits AUTO_SELL_RETRY before the next one."""
    t, token = sale["ticket"], sale["token"]
    key = f"auto:{token}:{int(now)}"
    note = {"auto": True, "token": token, "market": str(t["market"]), "placed": now}
    m = ex.market(t["market"])
    name = (t.get("question") or m["question"])[:70]
    why, quiet = "", False
    if m["condition_id"] != str(t["condition_id"]).lower():
        why = "the market's condition id does not match the council's ticket"
    elif RECUSE.search(f"{m['question']} {m['slug']}"):
        why = "a market about our own maker"
    elif not m["open"]:
        why, quiet = "the market is not accepting orders", True
    if not why:
        asset = m["yes"] if t["side"] == "YES" else m["no"]
        b = ex.book(asset)
        tick, minimum = b["tick"] or m["tick"], b["min_size"] or m["min_size"]
        floor = min(on_tick(at, tick, "SELL"), Decimal(1) - Decimal(str(tick)))
        size = Decimal(str(ex.held(asset, m["v2"]))).quantize(CENT, rounding=ROUND_DOWN)
        if b["bid"] is None or b["bid"] < at - 1e-9:
            why, quiet = f"its bid is back under {at:g} ({b['bid']})", True
        elif size < Decimal(str(minimum)):
            why, quiet = f"{size} shares held is under the {minimum:g}-share minimum", True
    if why:
        if live:
            orders[key] = {**note, "skipped": why}
        log(f"AUTOSELL SKIP {t['side']} · {name}: {why}", quiet=quiet or not live)
        return
    what = f"SELL {size} {t['side']} at {floor} or better (bid {b['bid']:g}) · {name}"
    if not live:
        log(f"DRY RUN would auto-sell: {what}", quiet=True)
        return
    orders[key] = {**note, "uncertain": "the request to sell failed midway", "action": "SELL"}
    save("orders.json", orders)
    r = ex.sell_now(asset, size, floor)
    if r["ok"]:
        orders[key] = {**note, "order_id": r["order_id"], "status": r["status"], "open": False, "action": "SELL",
                       "price": float(floor), "size": float(size), "notional": float(floor * size), "remaining": 0.0}
        log(f"AUTOSELL {what} -> {r['status'].lower()}")
    else:
        orders[key] = {**note, "rejected": f"{r.get('code')}: {r.get('message')}"}
        log(f"AUTOSELL REJECTED {t['side']} · {name}: {r.get('code')} ({r.get('message')})")


def run(args) -> int:
    cfg = config()
    now = time.time()
    lock = HOME / "run.lock"
    if lock.exists() and now - lock.stat().st_mtime < 600:
        print("another run is in progress")
        return 0
    HOME.mkdir(parents=True, exist_ok=True)
    lock.write_text(utc())
    try:
        orders = load("orders.json", {})
        tickets, state, note = read_journal(cfg)
        if note:
            log(note, quiet=True)
        acts = plan(tickets, state, orders, now, cfg)
        live = bool(args.live)
        save("last_run.json", {"at": utc(now), "live": live, "mode": state.get("mode", "paper"),
                               "paused": state.get("paused"), "actions": len(acts)})
        for kind, t, why in acts:
            if kind == "skip" and str(t["id"]) not in orders:
                if live:
                    orders[str(t["id"])] = {"skipped": why, "placed": now}
                log(f"SKIP {t['id']}: {why}", quiet=not live)
            elif kind == "wait":
                log(f"WAIT {t['id']}: {why}", quiet=True)
        work = [a for a in acts if a[0] in ("place", "check", "cancel")]
        try:
            sales = find_auto_sales(tickets, state, orders, now, cfg)
        except Exception as e:                          # a public read failed: the next run tries again
            sales = []
            log(f"AUTOSELL could not read the wallet or the books: {type(e).__name__}: {e}", quiet=True)
        blocked = None
        if live and (sales or any(a[0] == "place" for a in work)):
            g = geoblock()
            if g and g["blocked"]:                      # never an order from a place Polymarket refuses
                blocked = g["where"]
                log(f"BLOCKED: Polymarket says this computer's location, {blocked}, may not place orders, so none "
                    f"is placed (checks and cancels go on). Move the executor to a country it allows "
                    f"(poly/AWS.md).")
                work, sales = [a for a in work if a[0] != "place"], []
        if not work and not sales:
            print(f"{utc(now)} nothing to do ({state.get('mode', 'paper')} mode"
                  f"{', paused' if state.get('paused') else ''})")
            save("orders.json", orders)
            return 1 if blocked else 0
        try:
            ex = Exchange(session_client(cfg))
            closed_only = ex.closed_only()
        except SystemExit as e:
            log(f"ERROR {e}")                           # into the log too: `status` shows why runs stopped
            raise
        except Exception as e:
            log(f"ERROR could not reach Polymarket: {type(e).__name__}: {e}")
            return 1
        for kind, t, why in work:
            try:
                if kind == "cancel":
                    cancel(t, ex, orders, live, why)
                elif kind == "check":
                    check(str(t["id"]), ex, orders)
                elif closed_only and t["action"] == "BUY":
                    log(f"WAIT {t['id']}: the account is in close-only mode", quiet=True)
                else:
                    place(t, ex, orders, live, now)
            except Exception as e:                      # one bad ticket never stops the others
                maybe = (" The order may have reached Polymarket, so it is not retried: check polymarket.com (it "
                         "expires by itself)." if orders.get(str(t["id"]), {}).get("uncertain") else "")
                log(f"ERROR {t['id']}: {type(e).__name__}: {e}{maybe}")
            finally:
                save("orders.json", orders)
        for sale in sales:                              # after the tickets: a ticket's own sale goes first
            try:
                if not any(o.get("open") and str(o.get("market")) == str(sale["ticket"]["market"])
                           for o in orders.values()):
                    auto_sell(sale, ex, orders, live, now, auto_line(cfg))
            except Exception as e:                      # one bad sale never stops the others
                log(f"ERROR auto-sale of {sale['ticket'].get('question', sale['token'])}: {type(e).__name__}: {e}")
            finally:
                save("orders.json", orders)
        left = valid_days(cfg)
        if left is not None and left < 14:
            log(f"The session key expires in {left:.0f} days: run `setup` again to renew it.")
        return 1 if blocked else 0
    finally:
        lock.unlink(missing_ok=True)


def valid_days(cfg: dict) -> float | None:
    end = epoch(cfg.get("valid_until"))
    return None if end is None else (end - time.time()) / 86400


# ---- one-time setup, the self-test, the schedule ----

SECRETS: set[str] = set()      # what was typed into a hidden prompt: main() blanks it out of any error it prints
QUOTES = "'\"`\u2018\u2019\u201c\u201d"
PASTE = " Paste with a right-click (in Command Prompt Ctrl+V can type ^V instead), then press Enter."


def clean_paste(raw: str) -> tuple[str, bool]:
    """A pasted value without what terminals and copying add around it: the bracketed-paste markers, control and
    invisible characters, spaces and quotes. Also whether a ^V arrived: in Command Prompt Ctrl+V can type ^V instead
    of pasting, and a hidden prompt shows nothing either way."""
    for mark in ("\x1b[200~", "\x1b[201~"):
        raw = raw.replace(mark, "")
    ctrl_v = "\x16" in raw
    text = "".join(ch if ch.isprintable() else " " for ch in raw)
    while (tidy := text.strip().strip(QUOTES).strip()) != text:
        text = tidy
    return text, ctrl_v


def as_private_key(text: str, ctrl_v: bool = False) -> tuple[str | None, str]:
    """The key as 0x and 64 hex characters, or None and what is wrong in plain words (never the input itself)."""
    compact = re.sub(r"\s+", "", text)
    m = re.fullmatch(r"(?:0[xX])?([0-9a-fA-F]{64})", compact)
    if m:
        return "0x" + m.group(1).lower(), ""
    words, hexish = text.split(), re.fullmatch(r"(?:0[xX])?([0-9a-fA-F]+)", compact)
    if not compact:
        return None, ("Nothing arrived: Ctrl+V typed ^V instead of pasting." if ctrl_v else "Nothing arrived.") + PASTE
    if len(words) >= 12 and all(w.isalpha() for w in words):
        why = (f"That is a {len(words)}-word recovery phrase, not the private key: setup never needs the phrase. "
               f"Export the private key (signed up with email or Google: reveal.magic.link/polymarket).")
    elif len(words) > 1:
        why = f"That is {len(words)} separate pieces, not one private key."
    elif hexish and len(hexish.group(1)) == 40:
        why = "That is an address (40 characters), not a private key."
    elif hexish:
        why = f"That has {len(hexish.group(1))} hex characters; a private key has exactly 64."
    else:
        why = "That has characters a private key never has."
    return None, why + " A private key is 64 characters of 0-9 and a-f, with or without 0x in front." + PASTE


def owner_of(signer: str, wallet: str) -> str | None:
    """What this signer is to this wallet by Polymarket's address rules: "EOA" (the very same address), the wallet's
    type when the signer owns it, None when it doesn't, or "unknown" when this SDK can't tell."""
    try:
        from polymarket._internal.environment import PRODUCTION_CONFIG
        from polymarket._internal.wallet import try_classify_wallet_type
    except ImportError:
        return "unknown"
    return try_classify_wallet_type(signer=signer, wallet=wallet, config=PRODUCTION_CONFIG.wallet_derivation)


def ask_owner_key(wallet: str) -> str:
    """The wallet owner's private key, typed now and kept only in memory: cleaned of what pasting adds and checked
    before anything is sent. Three tries, each saying what was wrong."""
    from eth_account import Account
    for left in (2, 1, 0):
        raw = getpass.getpass("Owner private key (hidden; used now, never stored): ")
        SECRETS.add(raw)
        key, why = as_private_key(*clean_paste(raw))
        if key:
            SECRETS.add(key)
            try:
                signer = Account.from_key(key).address
            except Exception:                       # noqa: BLE001 - 64 hex characters, yet not a key
                why = "Those 64 characters are not a valid private key." + PASTE
            else:
                kind = owner_of(signer, wallet)
                if kind == "EOA":
                    sys.exit(f"{wallet} is the address of that key itself, not your Polymarket wallet. Run setup "
                             f"again with the wallet address from polymarket.com's profile menu.")
                if kind is None:
                    print(f"Note: that key's address is {signer}, and by Polymarket's address rules it doesn't own "
                          f"{wallet}. If a step below fails, the key or the wallet address is the wrong one.")
                return key
        print(why + (f" Try again ({left} left)." if left else ""))
    sys.exit("No key accepted, so nothing was changed.")


def ask_address(prompt: str) -> str:
    for left in (2, 1, 0):
        text, _ = clean_paste(input(prompt))
        if re.fullmatch(r"0x[0-9a-fA-F]{40}", text):
            return text
        print("That is not an address (0x and 40 hex characters)." + (f" Try again ({left} left)." if left else ""))
    sys.exit("No address accepted, so nothing was changed.")


def _owner(wallet: str, cfg: dict | None = None):
    """The Deposit Wallet owner's client, from keys typed now and kept only in memory."""
    from polymarket import RelayerApiKey
    cfg = config() if cfg is None else cfg
    owner_key = ask_owner_key(wallet)
    raw = getpass.getpass("Relayer API key (polymarket.com Settings > API Keys; hidden; Enter to skip): ")
    SECRETS.add(raw)
    relayer, ctrl_v = clean_paste(raw)
    if ctrl_v and not relayer:
        print("Ctrl+V typed ^V there, so no Relayer key: skipped (setup makes its own builder key instead).")
    if relayer:
        SECRETS.add(relayer)
        address = ask_address("That key's signer address: ")
        return polymarket_client(owner_key, wallet, cfg, api_key=RelayerApiKey(key=relayer, address=address)), None
    plain = polymarket_client(owner_key, wallet, cfg)
    builder = plain.create_builder_api_key()       # no relayer key: a builder key works too (revoked at the end)
    plain.close()
    return polymarket_client(owner_key, wallet, cfg, api_key=builder), builder


def not_root() -> None:
    """The key, the log and the timer belong to your normal user (on AWS: ubuntu), never to root."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        sys.exit("Run this as your normal user (on AWS: ubuntu), without sudo: the session key and the schedule belong "
                 "to that user. `install` asks for sudo itself where it needs it.")


def setup(args) -> int:
    from eth_account import Account
    from polymarket import SessionKeyKnownScope
    not_root()
    cfg = config()
    store = key_store(cfg)
    where = ready_store(store)                      # before the owner key is typed, not after
    wallet = clean_paste(args.wallet)[0] if args.wallet else ask_address(
        "Your Polymarket wallet address (profile menu, 0x...): ")
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", wallet):
        sys.exit("That is not a wallet address (0x and 40 hex characters).")
    prior = str(cfg.get("wallet") or "")
    if cfg.get("session_address") and prior and prior.lower() != wallet.lower():    # before any key is typed
        sys.exit(f"This server's session key trades {prior}. First `.venv-poly/bin/python poly/executor.py revoke` "
                 f"(it asks for that wallet's owner key; Polymarket cancels the key's orders), then setup again.")
    owner, builder = _owner(wallet, cfg)
    try:
        if owner.wallet_type != "DEPOSIT_WALLET":
            sys.exit(f"{owner.wallet} is a {owner.wallet_type} wallet. Session keys need a Deposit Wallet, so nothing "
                     f"was changed: tell Claude.")
        old = cfg.get("session_address")
        if old:
            try:
                owner.revoke_session_key(address=old)
                print(f"Revoked the old session key {old}.")
            except Exception as e:
                print(f"Could not revoke the old session key {old}: {e}")
            drop_key(key_store(cfg), old)
        if not owner.get_trading_approvals_state().is_fully_approved:
            print("Setting up the wallet's trading approvals (a gasless transaction)...")
            owner.setup_trading_approvals()
        account = Account.create()
        secret = "0x" + account.key.hex().removeprefix("0x")
        store_key(store, account.address, secret)      # kept first: a key is never authorized and then lost
        try:
            result = owner.authorize_session_key(address=account.address, scopes=(SessionKeyKnownScope.CLOB,))
        except BaseException:
            drop_key(store, account.address)
            raise
        until = result.session_key.valid_until
        save("config.json", {**cfg, "wallet": owner.wallet, "session_address": account.address, "key_store": store,
                             "valid_until": until.isoformat() if hasattr(until, "isoformat") else str(until)})
        if prior and prior.lower() != str(owner.wallet).lower() and (HOME / "orders.json").exists():
            # A new wallet starts with no orders: the old one's are not checked with a key that cannot see them, and
            # count neither against the orders resting nor against the day's buying limit.
            aside = HOME / f"orders-{prior.lower()}.json"
            os.replace(HOME / "orders.json", aside)
            print(f"A new wallet: the order log of {prior} is kept in {aside}.")
        print(f"Session key {account.address} authorized for trading (CLOB only, no withdrawals) until {until}.")
        print(f"It is in {where}. Next: `python poly/executor.py check --order` (the self-test).")
    finally:
        if builder is not None:
            try:
                owner.revoke_builder_api_key()
            except Exception:
                pass
        owner.close()
    return 0


def revoke(args) -> int:
    cfg = config()
    if not cfg.get("session_address"):
        sys.exit("No session key to revoke.")
    owner, builder = _owner(cfg["wallet"], cfg)
    try:
        owner.revoke_session_key(address=cfg["session_address"])
    finally:
        if builder is not None:
            try:
                owner.revoke_builder_api_key()
            except Exception:
                pass
        owner.close()
    drop_key(key_store(cfg), cfg["session_address"])
    print(f"Revoked {cfg['session_address']}: its open orders are being cancelled by Polymarket.")
    save("config.json", {k: v for k, v in load("config.json", {}).items()
                         if k not in ("session_address", "valid_until")})
    return 0


def _liquid_market() -> str:
    """A busy market priced 30-70 cents, for the self-test's far-away bid."""
    req = urllib.request.Request(f"{GAMMA}/markets?active=true&closed=false&order=volume24hr&ascending=false&limit=50",
                                 headers={"User-Agent": "poly-executor/0.1"})
    with urllib.request.urlopen(req, timeout=20) as r:
        rows = json.loads(r.read().decode())
    for m in rows:
        try:
            bid, ask = float(m.get("bestBid") or 0), float(m.get("bestAsk") or 1)
        except ValueError:
            continue
        if m.get("enableOrderBook") and 0.3 <= bid and ask <= 0.7 and not RECUSE.search(m.get("question") or ""):
            return str(m["id"])
    sys.exit("No suitable market for the self-test right now; pass --market <id>.")


def check_cmd(args) -> int:
    cfg = config()
    c = session_client(cfg)
    ex = Exchange(c)
    print(f"Wallet {c.wallet} ({c.wallet_type}) · session key {c.signer}")
    left = valid_days(cfg)
    print(f"Session key valid for {left:.0f} more days" if left is not None else "Session key validity unknown")
    print(f"Close-only mode: {'YES (buys are refused)' if ex.closed_only() else 'no'} · cash ${ex.cash():.2f}")
    g = geoblock()
    if g is None:
        print("Location: polymarket.com/api/geoblock did not answer.")
    else:
        print(f"Location: {g['where']} · Polymarket "
              f"{'BLOCKS orders from here' if g['blocked'] else 'takes orders from here'}")
    if not args.order:
        print("No order placed (add --order for the self-test).")
        return 0
    if g and g["blocked"]:
        print(f"FAIL: Polymarket refuses orders from {g['where']}, so the self-test places none. Run the executor "
              f"in a country it allows (poly/AWS.md picks one).")
        return 1
    m = ex.market(args.market or _liquid_market())
    b = ex.book(m["yes"])
    if b["bid"] is None:
        sys.exit("That market has no bids; pass another --market.")
    tick = b["tick"] or m["tick"]
    price = max(on_tick(b["bid"] * 0.2, tick, "BUY"), Decimal(str(tick)))
    size = max(Decimal(str(b["min_size"] or m["min_size"])), (Decimal(1) / price).quantize(CENT, rounding=ROUND_UP))
    print(f"Self-test on '{m['question'][:70]}': a post-only bid of {size} YES @ {price} "
          f"(${float(price * size):.2f}) while the best bid is {b['bid']}; it is cancelled at once.")
    r = ex.place(m["yes"], "BUY", price, size, True, int(time.time()) + 60 + 600)
    if not r["ok"]:
        print(f"FAIL: the order was refused: {r['code']} ({r['message']})")
        return 1
    time.sleep(2)
    ok, reason = ex.cancel(r["order_id"])

    def status() -> dict:
        try:
            return ex.order(r["order_id"])
        except Exception as e:
            if "404" in str(e):                       # gone from the exchange: cancelled
                return {"status": "GONE", "matched": 0.0}
            raise

    after = status()
    for _ in range(20):         # an order's status trails its cancel by seconds (live, 2026-12-04: still LIVE at once)
        if not ok or after["status"] not in OPEN:
            break
        time.sleep(1)
        after = status()
    if ok and after["status"] not in OPEN:
        print(f"PASS: placed order {r['order_id'][:14]}... and cancelled it ({after['status'].lower()}, "
              f"{after['matched']:g} shares traded). The executor works.")
        return 0
    why = (f"Polymarket accepted the cancel but still lists the order as {after['status']} 20 seconds later" if ok
           else f"Polymarket refused the cancel: {reason}")
    print(f"FAIL: {why}. Cancel it on polymarket.com if it is still there; it expires by itself within 10 minutes.")
    return 1


def status_cmd(args) -> int:
    cfg = config()
    print(f"Wallet {cfg.get('wallet', '-')} · session key {cfg.get('session_address', '-')}")
    left = valid_days(cfg)
    if left is not None:
        where = "your OS keychain" if key_store(cfg) == "keychain" else str(HOME / KEY_FILE)
        print(f"Session key valid for {left:.0f} more days · kept in {where}")
    line = schedule_line()
    if line:
        print(line)
    print("Limits: " + ", ".join(f"{k} {cfg[k]}" for k in ("max_order_usd", "max_day_usd", "max_open_orders",
                                                          "max_ticket_age_hours", "price_min", "price_max")))
    at = auto_line(cfg)
    print(f"Auto-sale: a council bet whose side bids {at * 100:g}c or more is sold at once" if at else
          "Auto-sale: off (auto_sell_at in config.json)")
    last = load("last_run.json", {})
    print(f"Last run: {last.get('at', 'never')} ({'live' if last.get('live') else 'dry run'}, council "
          f"{last.get('mode', '?')}{', paused' if last.get('paused') else ''})")
    orders = load("orders.json", {})
    for tid, o in orders.items():
        if o.get("open"):
            print(f"  open: {tid} {o['action']} {o['size']:g} @ {o['price']:g} until {o.get('expires')}")
        elif o.get("uncertain") and (epoch(o.get("expires")) or 0) > time.time():
            print(f"  unsure: {tid} {o['action']} (the request failed midway; check polymarket.com) until "
                  f"{o.get('expires')}")
    try:
        lines = (HOME / "executor.log").read_text(encoding="utf-8").splitlines()[-args.lines:]
    except OSError:
        lines = []
    print("\n".join(lines) or "(no log yet)")
    return 0


def systemd() -> bool:
    """A Linux computer run by systemd: every current server image (Ubuntu, Debian, Amazon Linux)."""
    return sys.platform.startswith("linux") and Path("/run/systemd/system").is_dir() and bool(shutil.which("systemctl"))


def sudo(*cmd: str, input: str | None = None, timeout: float = 120) -> subprocess.CompletedProcess:
    """A command as root, for install and uninstall only (sudo asks for your password if it needs one)."""
    return subprocess.run(["sudo", *cmd], input=input, capture_output=True, text=True, timeout=timeout)


def _word(text) -> str:
    """One quoted word of a unit file, with systemd's % specifiers escaped."""
    return '"' + str(text).replace("%", "%%") + '"'


def every_text(every: int) -> str:
    return "every minute" if every == 1 else f"every {every} minutes"


def units(every: int) -> dict[str, str]:
    """The systemd service (one sandboxed run, as you, not root) and the timer that starts it."""
    import pwd
    head = "# Written by `python poly/executor.py install`; `uninstall` removes it.\n"
    service = head + "\n".join([
        "[Unit]",
        "Description=Polymarket council executor: one run (places, checks and cancels the council's orders)",
        "Wants=network-online.target",
        "After=network-online.target",
        "",
        "[Service]",
        "Type=oneshot",
        f"User={pwd.getpwuid(os.geteuid()).pw_name}",
        f"Environment={_word(f'POLY_EXECUTOR_HOME={HOME}')}",
        f"ExecStart={_word(sys.executable)} {_word(Path(__file__).resolve())} run --live",
        "# Runs never overlap: the timer starts none while one is going, and stops a stuck one after 9 minutes.",
        "TimeoutStartSec=9min",
        "# The sandbox: a run may write only its own folder and the repository's .git (git fetch), never the code.",
        "ProtectSystem=strict",
        "ProtectHome=read-only",
        f"ReadWritePaths={_word(HOME)} {_word(Path(config()['repo']) / '.git')}",
        "PrivateTmp=yes",
        "PrivateDevices=yes",
        "NoNewPrivileges=yes",
        "CapabilityBoundingSet=",
        "ProtectClock=yes",
        "ProtectHostname=yes",
        "ProtectKernelLogs=yes",
        "ProtectKernelTunables=yes",
        "ProtectKernelModules=yes",
        "ProtectControlGroups=yes",
        "RestrictNamespaces=yes",
        "RestrictRealtime=yes",
        "RestrictSUIDSGID=yes",
        "LockPersonality=yes",
        "SystemCallArchitectures=native",
        "UMask=0077",
        ""])
    timer = head + "\n".join([
        "[Unit]",
        f"Description=Run the Polymarket council executor {every_text(every)}",
        "",
        "[Timer]",
        f"OnCalendar=*:0/{every}",
        "AccuracySec=15s",
        "",
        "[Install]",
        "WantedBy=timers.target",
        ""])
    return {f"{UNIT}.service": service, f"{UNIT}.timer": timer}


def schedule_line() -> str:
    """The schedule in one line (Linux: the systemd timer and its last run); '' where there is none to read."""
    if not systemd():
        return ""

    def show(unit: str, props: str) -> dict:
        r = subprocess.run(["systemctl", "show", unit, f"--property={props}"], capture_output=True, text=True)
        return dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)

    t = show(f"{UNIT}.timer", "LoadState,ActiveState,NextElapseUSecRealtime")
    if t.get("LoadState") != "loaded":
        return "Schedule: not installed (`install` turns it on)"
    s = show(f"{UNIT}.service", "Result,ExecMainExitTimestamp")
    last = s.get("ExecMainExitTimestamp") or "not yet"
    how = f" ({s.get('Result') or '?'})" if s.get("ExecMainExitTimestamp") else ""
    return (f"Schedule: systemd timer {t.get('ActiveState') or '?'}, next run {t.get('NextElapseUSecRealtime') or '-'}"
            f" · last run {last}{how}")


def install_systemd(every: int) -> int:
    not_root()
    cfg = config()
    if not cfg.get("session_address"):
        sys.exit("No session key yet: run `setup` and the self-test (`check --order`) first.")
    if not (Path(cfg["repo"]) / ".git").is_dir():
        sys.exit(f"{cfg['repo']} is not a git clone, so the executor could not read the council's journal: clone the "
                 f"repository with git (poly/AWS.md).")
    if not 1 <= every <= 60:
        sys.exit("--every takes 1 to 60 minutes.")
    private_home()
    for name, text in units(every).items():
        r = sudo("tee", str(UNIT_DIR / name), input=text)
        if r.returncode or sudo("chmod", "644", str(UNIT_DIR / name)).returncode:
            sys.exit(f"Could not write {UNIT_DIR / name}: {(r.stderr or r.stdout).strip()}")
    for cmd in (("systemctl", "daemon-reload"), ("systemctl", "enable", "--now", f"{UNIT}.timer")):
        r = sudo(*cmd)
        if r.returncode:
            sys.exit(f"`sudo {' '.join(cmd)}` failed: {(r.stderr or r.stdout).strip()}")
    print(f"Installed the {UNIT} timer: `run --live` {every_text(every)}, sandboxed, as you. One run now, through "
          f"systemd, to prove it works...")
    since = int(time.time()) - 1
    r = sudo("systemctl", "start", f"{UNIT}.service", timeout=600)
    out = sudo("journalctl", "-u", f"{UNIT}.service", "--since", f"@{since}", "-o", "cat", "--no-pager").stdout
    lines = [ln for ln in out.splitlines()
             if ln.strip() and not ln.startswith(("Starting ", "Finished ", "Started ", f"{UNIT}.service: "))]
    print("\n".join(f"  | {ln}" for ln in lines[-12:]) or "  | (no output)")
    print(schedule_line())
    if r.returncode or any(("ERROR" in ln or "fetch failed" in ln or "BLOCKED" in ln) for ln in lines):
        print("FAIL: that run did not go through cleanly (above). Fix what it says, then run `install` again.")
        return 1
    print("PASS: the schedule is on. `python poly/executor.py status` shows it any time.")
    return 0


def install(args) -> int:
    me = Path(__file__).resolve()
    if os.name != "nt":
        if systemd():
            return install_systemd(args.every)
        print(f"Add this line with `crontab -e`:\n*/{args.every} * * * * {sys.executable} {me} run --live "
              f">/dev/null 2>&1")
        return 0
    exe = Path(sys.executable)
    quiet = exe.with_name("pythonw.exe")
    command = f'"{quiet if quiet.exists() else exe}" "{me}" run --live'
    r = subprocess.run(["schtasks", "/Create", "/TN", TASK, "/SC", "MINUTE", "/MO", str(args.every), "/TR", command,
                        "/F"], capture_output=True, text=True)
    print((r.stdout or r.stderr).strip())
    if r.returncode == 0:
        print(f"{every_text(args.every).capitalize()} while you are logged in. On a laptop, open Task Scheduler > '{TASK}' > "
              f"Conditions and untick 'Start the task only if the computer is on AC power'.")
    return r.returncode


def uninstall(args) -> int:
    if os.name != "nt":
        if not systemd():
            print("Remove the line from `crontab -e`.")
            return 0
        sudo("systemctl", "disable", "--now", f"{UNIT}.timer")
        sudo("rm", "-f", str(UNIT_DIR / f"{UNIT}.timer"), str(UNIT_DIR / f"{UNIT}.service"))
        sudo("systemctl", "daemon-reload")
        print(f"Stopped: the {UNIT} timer is gone. The session key stays where it is (`revoke` ends it).")
        return 0
    r = subprocess.run(["schtasks", "/Delete", "/TN", TASK, "/F"], capture_output=True, text=True)
    print((r.stdout or r.stderr).strip())
    return r.returncode


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):           # a market's name never crashes a Windows console
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    if os.name != "nt":
        os.umask(0o077)                                 # everything it writes (limits, orders, log) is yours alone
    ap = argparse.ArgumentParser(prog="python poly/executor.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("setup", help="once: a session key authorized by your wallet (keychain, or a 0600 file on "
                                     "Linux)")
    p.add_argument("--wallet", help="your Polymarket wallet address")
    p.set_defaults(fn=setup)
    p = sub.add_parser("check", help="wallet, key, cash; --order adds the self-test")
    p.add_argument("--order", action="store_true", help="rest one far-off $1 bid and cancel it")
    p.add_argument("--market", help="a market id for the self-test (default: a busy one)")
    p.set_defaults(fn=check_cmd)
    p = sub.add_parser("run", help="act on the council's tickets (a dry run unless --live)")
    p.add_argument("--live", action="store_true", help="place and cancel orders for real")
    p.set_defaults(fn=run)
    p = sub.add_parser("status", help="limits, the last run, open orders and the log (local only)")
    p.add_argument("--lines", type=int, default=20)
    p.set_defaults(fn=status_cmd)
    p = sub.add_parser("install", help="`run --live` on a schedule (Linux: a sandboxed systemd timer; Windows: Task "
                                       "Scheduler)")
    p.add_argument("--every", type=int, default=1,
                   help="minutes between runs (default 1: a run with nothing to do only reads the journal)")
    p.set_defaults(fn=install)
    p = sub.add_parser("uninstall", help="stop the schedule")
    p.set_defaults(fn=uninstall)
    p = sub.add_parser("revoke", help="end the session key")
    p.set_defaults(fn=revoke)
    args = ap.parse_args(argv)
    if args.cmd == "run" or os.environ.get("POLY_DEBUG"):
        return args.fn(args)                          # the schedule's journal keeps the whole trace
    try:
        return args.fn(args)
    except KeyboardInterrupt:
        print("\nStopped.")
        return 130
    except Exception as e:                            # noqa: BLE001 - one plain line, never a trace near a key
        print(f"\nStopped: {plain_error(e)}", file=sys.stderr)
        return 1


def plain_error(e: BaseException) -> str:
    """One readable line for an error, with anything typed into a hidden prompt blanked out of it."""
    text = f"{type(e).__name__}: {e}"
    for secret in sorted(SECRETS, key=len, reverse=True):
        if len(secret) >= 8:
            text = text.replace(secret, "<hidden>")
    retry = (" A network call failed: run the same command again in a minute." if isinstance(e, OSError) or
             type(e).__name__ in ("RequestRejectedError", "RateLimitError", "TransportError", "TimeoutException",
                                  "ConnectError", "ReadTimeout") else "")
    return (text + retry + " No key is in this message: paste it in the project chat if it isn't clear "
            "(POLY_DEBUG=1 shows the full trace).")


if __name__ == "__main__":
    sys.exit(main())
