"""Claude's trading desk: Hyperliquid HIP-3 equity perps, with hard risk caps in code.

Env:
  HL_ACCOUNT_ADDRESS  the trading wallet (public address). Reads use ONLY this address.
  HL_AGENT_KEY        API agent wallet private key (trade-only, cannot withdraw). Never printed.
  DESK_LIVE=1         required (together with HL_AGENT_KEY) to send real orders. Otherwise dry run.
"""
from __future__ import annotations

import json
import math
import os
import time
from dataclasses import dataclass
from pathlib import Path

import requests

API = "https://api.hyperliquid.xyz"
ROOT = Path(__file__).resolve().parent.parent
JOURNAL = ROOT / "journal"
STATE_FILE = JOURNAL / "state.json"
TRADES_FILE = JOURNAL / "trades.jsonl"
EQUITY_FILE = JOURNAL / "equity.csv"

DEX = "xyz"            # trade.xyz: by far the deepest equity-perp venue on Hyperliquid
BENCH = "xyz:XYZ100"   # Nasdaq-100 perp, used as the QQQ buy-and-hold proxy

# ---- HARD RISK CAPS (code-enforced, not advisory) ----
MAX_LEVERAGE = 5               # per position and for total notional / equity
MAX_RISK_PCT = 5.0             # max equity lost if the stop is hit (incl. fees + slippage buffer)
MAX_POSITIONS = 3
KILL_DRAWDOWN = 0.40           # equity <= 60% of start equity -> flatten everything, no new trades
MIN_NOTIONAL = 10.0            # Hyperliquid minimum order value
MIN_DAY_VOLUME = 2_000_000     # refuse illiquid markets
MAX_SPREAD_BPS = 10.0
TAKER_FEE = 0.0009             # conservative upper bound per side (actual HIP-3 growth-mode fee is lower)
ENTRY_SLIPPAGE = 0.005         # IOC limit 0.5% through the mid

# Scope: ETFs, indices and high-cap US stocks (+ a few mega-cap Asian chip names). NO crypto, FX or commodities.
ALLOWED = {
    # indices / ETFs
    "XYZ100", "SP500", "SMH", "SOXL", "SOXS", "TQQQ", "MAGS", "EWY", "EWZ", "EWT", "EWJ", "TLT", "XBI", "XLE",
    # high-cap stocks
    "NVDA", "TSLA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "AMD", "AVGO", "MU", "INTC", "ORCL", "PLTR",
    "NFLX", "COIN", "HOOD", "MSTR", "TSM", "ASML", "LLY", "COST", "MRVL", "SNDK", "QCOM", "ARM", "DELL",
    "IBM", "CRWD", "PANW", "NET", "NOW", "AMAT", "LRCX", "WDC", "STX", "LITE", "CRWV", "NBIS", "CRCL",
    "BABA", "SKHX", "SMSN", "GEV", "CVX", "RKLB", "IREN", "SNOW", "RDDT", "UBER",
}


class RiskError(Exception):
    pass


# ---------------------------------------------------------------- info (public, no key)
def info(body: dict):
    for attempt in range(4):
        try:
            r = requests.post(f"{API}/info", json=body, timeout=15)
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if attempt == 3:
                raise
            time.sleep(1.5 * (attempt + 1))


def coin(sym: str) -> str:
    sym = sym.strip()
    if ":" in sym:
        dex, name = sym.split(":", 1)
        return f"{dex.lower()}:{name.upper()}"
    return f"{DEX}:{sym.upper()}"


def check_scope(c: str):
    dex, name = c.split(":", 1)
    if dex != DEX or name not in ALLOWED:
        raise RiskError(f"{c} is outside the mandate (only {DEX}: ETFs/indices/high-cap stocks; no crypto).")


def markets() -> dict:
    """name -> dict(meta + ctx) for the xyz dex."""
    meta, ctxs = info({"type": "metaAndAssetCtxs", "dex": DEX})
    out = {}
    for u, c in zip(meta["universe"], ctxs):
        if u.get("isDelisted"):
            continue
        d = dict(u)
        d.update(c)
        out[u["name"]] = d
    return out


def book(c: str):
    b = info({"type": "l2Book", "coin": c})
    bid, ask = float(b["levels"][0][0]["px"]), float(b["levels"][1][0]["px"])
    mid = (bid + ask) / 2
    return bid, ask, mid, (ask - bid) / mid * 1e4


def candles(c: str, interval: str = "1h", n: int = 200):
    secs = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400}[interval]
    end = int(time.time() * 1000)
    rows = info({"type": "candleSnapshot",
                 "req": {"coin": c, "interval": interval, "startTime": end - n * secs * 1000, "endTime": end}})
    return [{"t": r["t"], "o": float(r["o"]), "h": float(r["h"]), "l": float(r["l"]), "c": float(r["c"]),
             "v": float(r["v"])} for r in rows]


# ---------------------------------------------------------------- account (reads ONLY HL_ACCOUNT_ADDRESS)
def address() -> str | None:
    a = os.environ.get("HL_ACCOUNT_ADDRESS", "").strip().strip("<>").strip()
    return a or None


def is_live() -> bool:
    return os.environ.get("DESK_LIVE") == "1" and bool(os.environ.get("HL_AGENT_KEY")) and bool(address())


@dataclass
class Account:
    equity: float
    positions: list   # dicts: coin, szi, entryPx, positionValue, unrealizedPnl, leverage, liquidationPx
    orders: list
    paper: bool


def account() -> Account:
    a = address()
    if not a:
        st = load_state()
        realized = sum(t.get("pnl_usd") or 0 for t in trades() if t.get("mode") == "dry" and t["status"] == "closed")
        return Account(st.get("paper_equity", 100.0) + realized, [], [], True)
    pf = info({"type": "portfolio", "user": a})
    day = dict(pf)["day"]["accountValueHistory"]
    equity = float(day[-1][1]) if day else 0.0
    ch = info({"type": "clearinghouseState", "user": a, "dex": DEX})
    pos = [p["position"] for p in ch["assetPositions"] if float(p["position"]["szi"]) != 0]
    if not day:  # fallback
        spot = info({"type": "spotClearinghouseState", "user": a})
        usdc = sum(float(b["total"]) for b in spot["balances"] if b["coin"] == "USDC")
        equity = float(ch["marginSummary"]["accountValue"]) + usdc
    orders = info({"type": "frontendOpenOrders", "user": a, "dex": DEX})
    return Account(equity, pos, orders, False)


def fills_since(ms: int, c: str | None = None):
    a = address()
    if not a:
        return []
    f = info({"type": "userFillsByTime", "user": a, "startTime": ms, "aggregateByTime": True})
    return [x for x in f if c is None or x["coin"] == c]


# ---------------------------------------------------------------- state + journal
def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {}


def save_state(st: dict):
    STATE_FILE.write_text(json.dumps(st, indent=2) + "\n")


def trades() -> list:
    if not TRADES_FILE.exists():
        return []
    return [json.loads(l) for l in TRADES_FILE.read_text().splitlines() if l.strip()]


def write_trades(rows: list):
    TRADES_FILE.write_text("".join(json.dumps(r) + "\n" for r in rows))


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ---------------------------------------------------------------- rounding
def round_px(px: float, sz_decimals: int) -> float:
    return round(float(f"{px:.5g}"), max(0, 6 - sz_decimals))


def floor_sz(sz: float, sz_decimals: int) -> float:
    q = 10 ** sz_decimals
    return math.floor(sz * q) / q


# ---------------------------------------------------------------- risk engine
@dataclass
class Plan:
    coin: str
    is_long: bool
    size: float
    entry: float
    stop: float
    tp: float | None
    leverage: int
    notional: float
    risk_usd: float
    risk_pct: float
    isolated: bool
    sz_decimals: int


def kill_switch(acct: Account, st: dict) -> bool:
    start = st.get("start_equity")
    return bool(st.get("killed")) or (start is not None and acct.equity <= start * (1 - KILL_DRAWDOWN))


def plan_trade(sym: str, side: str, stop: float, tp: float | None, risk_pct: float, leverage: int,
               notional: float | None, acct: Account, st: dict) -> Plan:
    c = coin(sym)
    check_scope(c)
    if kill_switch(acct, st):
        raise RiskError("KILL SWITCH active (drawdown >= 40% from start). No new trades.")
    if risk_pct <= 0 or risk_pct > MAX_RISK_PCT:
        raise RiskError(f"risk_pct must be in (0, {MAX_RISK_PCT}].")
    if leverage < 1 or leverage > MAX_LEVERAGE:
        raise RiskError(f"leverage must be 1..{MAX_LEVERAGE}.")
    open_coins = {p["coin"] for p in acct.positions}
    if c in open_coins:
        raise RiskError(f"Already in {c}. Close or manage it instead of stacking.")
    if len(open_coins) >= MAX_POSITIONS:
        raise RiskError(f"Max {MAX_POSITIONS} concurrent positions.")

    m = markets().get(c)
    if not m:
        raise RiskError(f"{c} not listed.")
    if float(m["dayNtlVlm"]) < MIN_DAY_VOLUME:
        raise RiskError(f"{c} 24h volume ${float(m['dayNtlVlm']):,.0f} < ${MIN_DAY_VOLUME:,} minimum.")
    bid, ask, mid, spread = book(c)
    if spread > MAX_SPREAD_BPS:
        raise RiskError(f"{c} spread {spread:.1f} bps > {MAX_SPREAD_BPS} bps.")
    leverage = min(leverage, int(m["maxLeverage"]))
    is_long = side.lower() in ("long", "buy", "l")
    entry = ask if is_long else bid
    if is_long and not stop < entry or (not is_long) and not stop > entry:
        raise RiskError(f"Stop {stop} is on the wrong side of entry {entry}.")
    if tp is not None and (is_long and not tp > entry or (not is_long) and not tp < entry):
        raise RiskError(f"Take-profit {tp} is on the wrong side of entry {entry}.")

    equity = acct.equity
    per_unit_loss = abs(entry - stop) + entry * (2 * TAKER_FEE) + stop * 0.002  # fees + stop slippage buffer
    risk_usd = equity * risk_pct / 100
    size_by_risk = risk_usd / per_unit_loss
    used_notional = sum(abs(float(p["positionValue"])) for p in acct.positions)
    max_notional = max(0.0, MAX_LEVERAGE * equity - used_notional)
    max_notional = min(max_notional, leverage * equity)
    if notional is not None:
        max_notional = min(max_notional, notional)
    size = min(size_by_risk, max_notional / entry)
    sz_dec = int(m["szDecimals"])
    size = floor_sz(size, sz_dec)
    final_notional = size * entry
    if final_notional < MIN_NOTIONAL:
        raise RiskError(f"Order value ${final_notional:.2f} < ${MIN_NOTIONAL} minimum (stop too wide or caps hit).")
    real_risk = size * per_unit_loss
    if real_risk > equity * MAX_RISK_PCT / 100 + 1e-9:
        raise RiskError("Risk check failed after rounding.")
    isolated = True  # always isolated: a blown position can never eat the rest of the account
    return Plan(c, is_long, size, entry, round_px(stop, sz_dec), round_px(tp, sz_dec) if tp else None, leverage,
                final_notional, real_risk, real_risk / equity * 100 if equity else 0, isolated, sz_dec)


# ---------------------------------------------------------------- execution
def exchange():
    if not is_live():
        raise RiskError("Not live: needs DESK_LIVE=1, HL_AGENT_KEY and HL_ACCOUNT_ADDRESS.")
    from eth_account import Account as EthAccount
    from hyperliquid.exchange import Exchange
    wallet = EthAccount.from_key(os.environ["HL_AGENT_KEY"].strip().strip("<>").strip())
    return Exchange(wallet, API, account_address=address(), perp_dexs=["", DEX])


def _ok(resp) -> list:
    if not isinstance(resp, dict) or resp.get("status") != "ok":
        raise RuntimeError(f"exchange error: {resp}")
    statuses = resp["response"]["data"].get("statuses", []) if isinstance(resp["response"], dict) else []
    errs = [s["error"] for s in statuses if isinstance(s, dict) and "error" in s]
    if errs:
        raise RuntimeError(f"order error: {errs}")
    return statuses


def place_tpsl(ex, c: str, is_long: bool, size: float, stop: float | None, tp: float | None, sz_dec: int):
    reqs = []
    if stop is not None:
        reqs.append({"coin": c, "is_buy": not is_long, "sz": size, "reduce_only": True,
                     "limit_px": round_px(stop * (0.9 if is_long else 1.1), sz_dec),
                     "order_type": {"trigger": {"triggerPx": stop, "isMarket": True, "tpsl": "sl"}}})
    if tp is not None:
        reqs.append({"coin": c, "is_buy": not is_long, "sz": size, "reduce_only": True,
                     "limit_px": round_px(tp * (0.95 if is_long else 1.05), sz_dec),
                     "order_type": {"trigger": {"triggerPx": tp, "isMarket": True, "tpsl": "tp"}}})
    return _ok(ex.bulk_orders(reqs, grouping="positionTpsl"))


def execute(plan: Plan) -> dict:
    ex = exchange()
    _ok_lev = ex.update_leverage(plan.leverage, plan.coin, is_cross=not plan.isolated)
    if _ok_lev.get("status") != "ok":
        raise RuntimeError(f"leverage error: {_ok_lev}")
    limit = round_px(plan.entry * (1 + ENTRY_SLIPPAGE if plan.is_long else 1 - ENTRY_SLIPPAGE), plan.sz_decimals)
    st = _ok(ex.order(plan.coin, plan.is_long, plan.size, limit, {"limit": {"tif": "Ioc"}}))
    filled = st[0].get("filled") if st else None
    if not filled:
        raise RuntimeError(f"entry not filled: {st}")
    fsz, fpx = float(filled["totalSz"]), float(filled["avgPx"])
    try:
        place_tpsl(ex, plan.coin, plan.is_long, fsz, plan.stop, plan.tp, plan.sz_decimals)
    except Exception as e:  # never hold a naked position
        ex.market_close(plan.coin)
        raise RuntimeError(f"stop placement failed, position flattened: {e}")
    return {"size": fsz, "avg_px": fpx}


def cancel_coin_orders(ex, c: str, only_triggers: bool = False):
    a = address()
    for o in info({"type": "frontendOpenOrders", "user": a, "dex": DEX}):
        if o["coin"] == c and (not only_triggers or o.get("isTrigger")):
            ex.cancel(c, o["oid"])


def close(c: str) -> dict | None:
    ex = exchange()
    resp = ex.market_close(c, slippage=0.01)
    cancel_coin_orders(ex, c)
    if resp is None:
        return None
    st = _ok(resp)
    return st[0].get("filled") if st else None


def move_stop(c: str, new_stop: float | None, new_tp: float | None, acct: Account, keep_tp: float | None,
              keep_stop: float | None):
    pos = next((p for p in acct.positions if p["coin"] == c), None)
    if not pos:
        raise RiskError(f"No open position in {c}.")
    m = markets()[c]
    sz_dec = int(m["szDecimals"])
    szi = float(pos["szi"])
    is_long = szi > 0
    mid = book(c)[2]
    stop = new_stop if new_stop is not None else keep_stop
    tp = new_tp if new_tp is not None else keep_tp
    if stop is not None and (is_long and stop >= mid or (not is_long) and stop <= mid):
        raise RiskError("New stop would trigger immediately.")
    if stop is None:
        raise RiskError("Every position must keep a stop.")
    ex = exchange()
    cancel_coin_orders(ex, c, only_triggers=True)
    try:
        place_tpsl(ex, c, is_long, abs(szi), round_px(stop, sz_dec), round_px(tp, sz_dec) if tp else None, sz_dec)
    except Exception as e:
        ex.market_close(c)
        raise RuntimeError(f"re-placing stop failed, position flattened: {e}")
    return stop, tp
