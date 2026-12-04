#!/usr/bin/env python3
"""The Polymarket council's executor: the only code that holds a key. It runs on João's computer, never in the cloud.

    python poly/executor.py setup           once: a new session key, authorized by your wallet, kept in your keychain
    python poly/executor.py check           the wallet, the session key and the cash (places nothing)
    python poly/executor.py check --order   also rests one $1 bid far below a market and cancels it (the self-test)
    python poly/executor.py run             DRY RUN: what it would do with the council's open tickets
    python poly/executor.py run --live      places and cancels the council's orders for real
    python poly/executor.py install         Windows: `run --live` every 10 minutes (Task Scheduler); `uninstall`
    python poly/executor.py status          what it did lately (local only)
    python poly/executor.py revoke          ends the session key (asks for the owner key again)

Why it is safe to leave running:
- The session key can place and cancel orders for your Deposit Wallet but cannot withdraw (Polymarket's rule). Its
  private key lives in your OS keychain. The owner key is typed once at setup and revoke, and never stored.
- It reads the council's tickets from the journal branch with `git fetch` and `git show`. It never pulls code,
  commits or pushes, so the code that holds the key is only ever what you last pulled yourself.
- Its limits live in ~/.poly-executor/config.json on this computer: the council cannot change them.
- It acts only while the council's state says LIVE. A pause stops buys; sells and cancels still go through.
- It never calls the order heartbeat (that would arm a cancel-all on the account) and never moves funds.

Needs Python 3.11+, git, and `pip install polymarket-client keyring`. Guide: poly/EXECUTOR.md.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from decimal import ROUND_DOWN, ROUND_UP, Decimal
from pathlib import Path

HOME = Path(os.environ.get("POLY_EXECUTOR_HOME") or Path.home() / ".poly-executor")
REPO = Path(__file__).resolve().parent.parent
SERVICE = "poly-council-executor"            # the keychain entry; its user name is the session key's address
TASK = "Polymarket council executor"         # the Windows scheduled task
TICKETS = "poly_journal/ledger/tickets.jsonl"
STATE = "poly_journal/state.json"
GAMMA = "https://gamma-api.polymarket.com"
RECUSE = re.compile(r"\b(?:anthropic|claude)\b", re.I)    # never trade markets about our own maker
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
    if RECUSE.search(f"{t.get('question') or ''} {t.get('slug') or ''}"):
        return "a market about our own maker", True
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

    def cancel(self, order_id: str) -> tuple[bool, str]:
        r = self.c.cancel_order(order_id=order_id)
        if order_id in r.canceled:
            return True, ""
        return False, str(r.not_canceled.get(order_id, "not cancelled"))

    def order(self, order_id: str) -> dict:
        o = self.c.get_order(order_id=order_id)
        return {"status": str(o.status).upper(), "matched": float(o.size_matched), "size": float(o.original_size)}


def session_client(cfg: dict):
    if not cfg.get("session_address") or not cfg.get("wallet"):
        sys.exit("No session key yet: run `python poly/executor.py setup` first.")
    import keyring
    from polymarket import SecureClient
    secret = keyring.get_password(SERVICE, cfg["session_address"])
    if not secret:
        sys.exit("The session key is missing from your keychain: run `setup` again.")
    return SecureClient.create(private_key=secret, wallet=cfg["wallet"])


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
        if not work:
            print(f"{utc(now)} nothing to do ({state.get('mode', 'paper')} mode"
                  f"{', paused' if state.get('paused') else ''})")
            save("orders.json", orders)
            return 0
        try:
            ex = Exchange(session_client(cfg))
            closed_only = ex.closed_only()
        except SystemExit:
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
        left = valid_days(cfg)
        if left is not None and left < 14:
            log(f"The session key expires in {left:.0f} days: run `setup` again to renew it.")
        return 0
    finally:
        lock.unlink(missing_ok=True)


def valid_days(cfg: dict) -> float | None:
    end = epoch(cfg.get("valid_until"))
    return None if end is None else (end - time.time()) / 86400


# ---- one-time setup, the self-test, the schedule ----

def _owner(wallet: str):
    """The Deposit Wallet owner's client, from keys typed now and kept only in memory."""
    from polymarket import RelayerApiKey, SecureClient
    owner_key = getpass.getpass("Owner private key (hidden; used now, never stored): ").strip()
    relayer = getpass.getpass("Relayer API key (polymarket.com Settings > API Keys; hidden; Enter to skip): ").strip()
    if relayer:
        address = input("That key's signer address: ").strip()
        return SecureClient.create(private_key=owner_key, wallet=wallet,
                                   api_key=RelayerApiKey(key=relayer, address=address)), None
    plain = SecureClient.create(private_key=owner_key, wallet=wallet)
    builder = plain.create_builder_api_key()       # no relayer key: a builder key works too (revoked at the end)
    plain.close()
    return SecureClient.create(private_key=owner_key, wallet=wallet, api_key=builder), builder


def setup(args) -> int:
    import keyring
    from eth_account import Account
    from polymarket import SessionKeyKnownScope
    cfg = config()
    wallet = (args.wallet or input("Your Polymarket wallet address (profile menu, 0x...): ")).strip()
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", wallet):
        sys.exit("That is not a wallet address (0x and 40 hex characters).")
    owner, builder = _owner(wallet)
    try:
        if owner.wallet_type != "DEPOSIT_WALLET":
            sys.exit(f"This account is a {owner.wallet_type} wallet. Session keys need a Deposit Wallet, so nothing "
                     f"was changed: tell Claude.")
        old = cfg.get("session_address")
        if old:
            try:
                owner.revoke_session_key(address=old)
                print(f"Revoked the old session key {old}.")
            except Exception as e:
                print(f"Could not revoke the old session key {old}: {e}")
            try:
                keyring.delete_password(SERVICE, old)
            except Exception:
                pass
        if not owner.get_trading_approvals_state().is_fully_approved:
            print("Setting up the wallet's trading approvals (a gasless transaction)...")
            owner.setup_trading_approvals()
        account = Account.create()
        secret = "0x" + account.key.hex().removeprefix("0x")
        result = owner.authorize_session_key(address=account.address, scopes=(SessionKeyKnownScope.CLOB,))
        keyring.set_password(SERVICE, account.address, secret)
        until = result.session_key.valid_until
        save("config.json", {**cfg, "wallet": owner.wallet, "session_address": account.address,
                             "valid_until": until.isoformat() if hasattr(until, "isoformat") else str(until)})
        print(f"Session key {account.address} authorized for trading (CLOB only, no withdrawals) until {until}.")
        print("It is in your OS keychain. Next: `python poly/executor.py check --order` (the self-test).")
    finally:
        if builder is not None:
            try:
                owner.revoke_builder_api_key()
            except Exception:
                pass
        owner.close()
    return 0


def revoke(args) -> int:
    import keyring
    cfg = config()
    if not cfg.get("session_address"):
        sys.exit("No session key to revoke.")
    owner, builder = _owner(cfg["wallet"])
    try:
        owner.revoke_session_key(address=cfg["session_address"])
    finally:
        if builder is not None:
            try:
                owner.revoke_builder_api_key()
            except Exception:
                pass
        owner.close()
    try:
        keyring.delete_password(SERVICE, cfg["session_address"])
    except Exception:
        pass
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
    if not args.order:
        print("No order placed (add --order for the self-test).")
        return 0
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
    after = ex.order(r["order_id"])
    if ok and after["status"] not in OPEN:
        print(f"PASS: placed order {r['order_id'][:14]}... and cancelled it ({after['status'].lower()}, "
              f"{after['matched']:g} shares traded). The executor works.")
        return 0
    print(f"FAIL: could not confirm the cancel ({reason or after['status']}). Cancel it on polymarket.com; it expires "
          f"by itself within 10 minutes anyway.")
    return 1


def status_cmd(args) -> int:
    cfg = config()
    print(f"Wallet {cfg.get('wallet', '-')} · session key {cfg.get('session_address', '-')}")
    left = valid_days(cfg)
    if left is not None:
        print(f"Session key valid for {left:.0f} more days")
    print("Limits: " + ", ".join(f"{k} {cfg[k]}" for k in ("max_order_usd", "max_day_usd", "max_open_orders",
                                                          "max_ticket_age_hours", "price_min", "price_max")))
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


def install(args) -> int:
    me = Path(__file__).resolve()
    if os.name != "nt":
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
        print(f"Every {args.every} minutes while you are logged in. On a laptop, open Task Scheduler > '{TASK}' > "
              f"Conditions and untick 'Start the task only if the computer is on AC power'.")
    return r.returncode


def uninstall(args) -> int:
    if os.name != "nt":
        print("Remove the line from `crontab -e`.")
        return 0
    r = subprocess.run(["schtasks", "/Delete", "/TN", TASK, "/F"], capture_output=True, text=True)
    print((r.stdout or r.stderr).strip())
    return r.returncode


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):           # a market's name never crashes a Windows console
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="python poly/executor.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("setup", help="once: a session key authorized by your wallet, kept in your keychain")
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
    p = sub.add_parser("install", help="run `run --live` on a schedule")
    p.add_argument("--every", type=int, default=10, help="minutes between runs")
    p.set_defaults(fn=install)
    p = sub.add_parser("uninstall", help="stop the schedule")
    p.set_defaults(fn=uninstall)
    p = sub.add_parser("revoke", help="end the session key")
    p.set_defaults(fn=revoke)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
