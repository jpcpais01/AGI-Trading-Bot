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
JOURNAL = Path(os.environ.get("DESK_JOURNAL") or ROOT / "journal")  # tests and the smoke run point it at a temp dir
STATE_FILE = JOURNAL / "state.json"
TRADES_FILE = JOURNAL / "trades.jsonl"
EQUITY_FILE = JOURNAL / "equity.csv"

DEX = "xyz"            # trade.xyz: by far the deepest equity-perp venue on Hyperliquid
BENCH = "xyz:XYZ100"   # Nasdaq-100 perp, used as the QQQ buy-and-hold proxy

# ---- HARD RISK CAPS (code-enforced, not advisory) ----
MAX_LEVERAGE = 5               # per position and for total notional / equity
MAX_RISK_PCT = 5.0             # max equity lost if the stop is hit (incl. fees + slippage buffer)
MAX_POSITIONS = 8              # the whole account: the portfolio team's 5 + the tactical team's 3 (TEAMS below)
MAX_BOOK_RISK_PCT = 14.0       # every stop and resting entry, both teams: the portfolio's 8% + the tactical's 6%
LADDER = ((0.25, "core"), (0.15, "half"))  # drawdown from the NAV peak: core index only / every new risk % halved
CORE_COINS = {"XYZ100", "SP500"}  # what "core only" allows (role core)
KILL_DRAWDOWN = 0.40           # NAV <= 60% of start (cash flows excluded) -> flatten everything, no new trades
MIN_NOTIONAL = 10.0            # Hyperliquid minimum order value

# ---- TWO TEAMS (João, 2026-12-03 23:14 UTC) ----
# One account, two books. The PORTFOLIO team owns half the equity and keeps it invested at 1.3-2x for 1 week to 2
# months; its council meets once a day. The TACTICAL team trades minutes to a few days with at most 6% of NAV at risk
# at its stops at once (João first asked for 12%, then 23:52 UTC: "keep at 6% always for now"); its council meets
# every hour of the US session. Hyperliquid nets one position per coin, so a coin belongs to one team at a time.
#   capital       share of equity the team trades on (its margin pool)
#   band          portfolio: net exposure as a multiple of its capital ("at least 90% invested, 1.3-2x leverage")
#   max_x         gross notional cap as a multiple of its capital (portfolio 2x; tactical 5x = the leverage cap)
#   risk_pct      $ lost if every stop of the team fills, as % of NAV (the team's book cap)
#   ramp          tactical, optional: (start %, n) runs the start budget until the team's last n closed trades are
#                 net positive, then risk_pct (off: João keeps the team at 6%; e.g. risk_pct 12.0, ramp (6.0, 20))
#   note          why the budget is what it is (printed by `desk book`)
#   horizon_h     the holding period an entry may declare; `desk status` closes a holding at the upper bound
TEAMS = {
    "portfolio": {"roles": ("core", "theme"), "capital": 0.5, "band": (1.3, 2.0), "max_x": 2.0, "max_positions": 5,
                  "risk_pct": 8.0, "horizon_h": (7 * 24, 8 * 7 * 24)},
    "tactical": {"roles": ("tactical",), "capital": 0.5, "max_x": 5.0, "max_positions": 3, "risk_pct": 6.0,
                 "ramp": None, "note": "João's cap for now", "horizon_h": (5 / 60, 3 * 24)},
}
ROLES = ("core", "theme", "tactical")  # core = the index dial, theme = a multi-week conviction, tactical = minutes-days
TEAM_OF = {r: t for t, d in TEAMS.items() for r in d["roles"]}
MAX_HOLD_H = max(d["horizon_h"][1] for d in TEAMS.values())  # the account's longest hold (each team's own: TEAMS)
# ---- LIQUIDITY: a sanity check, not a size limit ----
# Our orders are $10-$500 (João, 2026-12-03: "our volume is so low"). Any market above $0.5M/24h fills that; the
# desk only refuses a book that is wide or empty right now, and budgets the stop slippage the book really has.
MIN_DAY_VOLUME = 500_000       # the universe floor (João, 2026-12-03)
MAX_SPREAD_BPS = 15.0          # top-of-book spread now
MAX_ROUNDTRIP_BPS = 30.0       # spread + walking the book in and out at our size
TAKER_FEE = 0.0002             # per side. Measured on our fills: 0.86-0.90 bp (HIP-3 growth mode); 2 bp keeps headroom
STOP_SLIPPAGE = 0.002          # a market stop fills past its trigger (SKHX: 12.7 bp); budgeted into every risk check
                               # (the floor in US cash hours: a thin book gets 2 x its impact at our size, liquidity())
ENTRY_SLIPPAGE = 0.005         # IOC limit 0.5% through the mid
OFF_HOURS_STOP_SLIPPAGE = 0.004  # outside US cash hours (nights, weekends) the perp's own book is the whole market:
                                 # a stop can slip further. Sizes shrink to fit; nothing is blocked (João, 2026-12-04:
                                 # the tactical team trades every session, "no off hours")
LIQ_SAFETY = 2.0               # liquidation must sit at least this many stop-distances away (else leverage is lowered)

# Scope: equity ETFs, indices and stocks above the $0.5M/24h floor, any sector (João, 2026-12-03). NO crypto, FX or
# commodities.
# CLUSTER = the bet a name really is. Names in one cluster move together: the firm sizes them as one bet, and the
# scout shows the best long and short of each cluster so ideas do not all come from the same corner.
CLUSTER = {
    "index": ["XYZ100", "SP500", "MAGS", "TQQQ"],
    "semis/memory": ["NVDA", "AMD", "AVGO", "MU", "INTC", "TSM", "ASML", "MRVL", "SNDK", "QCOM", "ARM", "AMAT", "LRCX",
                     "WDC", "STX", "SMH", "SOXL", "SOXS", "DRAM", "KIOXIA", "LITE", "MUU", "AAOI"],
    "Korea/Asia": ["SKHX", "SKHY", "SMSN", "EWY", "KORU", "EWT", "EWJ", "JP225", "KR200", "HYUNDAI", "SOFTBANK",
                   "BABA"],
    "AI infra/cloud": ["ORCL", "DELL", "CRWV", "NBIS", "IREN", "IBM", "GEV", "BE"],
    "software/cyber": ["MSFT", "CRWD", "PANW", "NET", "NOW", "SNOW", "PLTR", "ZM", "BB"],
    "platforms/consumer": ["AAPL", "GOOGL", "AMZN", "META", "NFLX", "TSLA", "UBER", "RDDT", "TTWO", "EBAY", "GME",
                           "RIVN", "DKNG"],
    "crypto-beta": ["COIN", "HOOD", "MSTR", "CRCL"],
    "space": ["RKLB", "SPCX"],
    # Outside tech (João, 2026-12-03: "it's a bit all tech stocks"). Thinner on this venue but plenty for our size;
    # their value is that they do NOT move with XYZ100. Names under the $0.5M floor today stay listed: the floor
    # decides each day what is tradable.
    "healthcare": ["LLY", "XBI", "MRNA", "HIMS"],
    "financials": ["BX", "ICE"],
    "energy/materials": ["XLE", "CVX", "URNM", "USAR"],
    "staples/retail": ["COST"],
    "EM/other": ["EWZ", "NIFTY", "NOK"],
    "rates": ["TLT"],
}
ALLOWED = {n for names in CLUSTER.values() for n in names}
CLUSTER_OF = {n: k for k, names in CLUSTER.items() for n in names}
# Deliberately NOT allowed although listed: GOLD/SILVER/CL/BRENTOIL/NATGAS/COPPER/PLATINUM/PALLADIUM/HO
# (commodities) and EUR/JPY/GBP (FX) by mandate; ANT (Anthropic) because Claude trading its maker's stock is a
# conflict of interest; pre-IPO names (ZHIPU, MINIMAX, UNITREE, CXMT, CBRS, SHEIN, JIO, ...); crypto vehicles beyond the
# four crypto-beta stocks (BMNR, PURRDAT, STRC); and listings we could not identify as a stock or equity ETF (SNXX,
# QNT, SHAZ, BOT, ...). Mid caps are in since João widened the universe to every equity above $0.5M/24h
# (2026-12-03). Other HIP-3 dexes (io, para, ...) list only thinner copies of xyz names (checked 2026-12-03).


class RiskError(Exception):
    pass


# ---------------------------------------------------------------- info (public, no key)
def info(body: dict):
    # Several council agents may read market data at once: back off harder on 429 (IP weight limit, 1-min window).
    for attempt in range(7):
        try:
            r = requests.post(f"{API}/info", json=body, timeout=15)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            if attempt == 6:
                raise
            limited = getattr(getattr(e, "response", None), "status_code", None) == 429
            time.sleep(min(30, 3 * 2 ** attempt) if limited else 1.5 * (attempt + 1))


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


def us_cash_open(now: float | None = None) -> bool:
    """The US cash session: 9:30-16:00 New York time, Monday to Friday (exchange holidays are not modelled)."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    et = datetime.fromtimestamp(now or time.time(), ZoneInfo("America/New_York"))
    return et.weekday() < 5 and (9, 30) <= (et.hour, et.minute) < (16, 0)


def stop_slippage_floor(now: float | None = None) -> float:
    """The least stop slippage every risk check budgets: 20 bp in US cash hours, 40 bp outside them."""
    return STOP_SLIPPAGE if us_cash_open(now) else OFF_HOURS_STOP_SLIPPAGE


def liquidity(c: str, notional: float) -> dict:
    """What our size costs in this market right now, from the live book (one l2Book read).
    impact_bp = average fill vs mid for `notional` on that side (includes the half spread)."""
    b = info({"type": "l2Book", "coin": c})
    bids, asks = b["levels"]
    bid, ask = float(bids[0]["px"]), float(asks[0]["px"])
    mid = (bid + ask) / 2

    def impact(levels) -> float:
        got = qty = 0.0
        for lv in levels:
            px, sz = float(lv["px"]), float(lv["sz"])
            take = min(px * sz, notional - got)
            got, qty = got + take, qty + take / px
            if got >= notional - 1e-9:
                break
        if got < notional - 1e-9:
            return float("inf")
        return abs(got / qty - mid) / mid * 1e4

    spread = (ask - bid) / mid * 1e4
    imp_buy, imp_sell = impact(asks), impact(bids)
    roundtrip = imp_buy + imp_sell  # each impact already includes the half spread
    slip = max(stop_slippage_floor(), 2 * max(imp_buy, imp_sell) / 1e4)
    return {"bid": bid, "ask": ask, "mid": mid, "spread_bp": spread, "impact_buy_bp": imp_buy,
            "impact_sell_bp": imp_sell, "roundtrip_bp": roundtrip, "stop_slip": slip}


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
    odds: dict | None = None        # desk/odds.py assess(): noise vs stop/TP over the horizon
    funding_cost: float = 0.0       # expected funding paid over the horizon, $ (0 when funding pays us)
    liq_px: float | None = None     # estimated isolated liquidation price
    liq: dict | None = None         # liquidity(): spread, impact, the market's size cap, stop slippage used
    team: str = ""                  # portfolio | tactical (TEAMS)


# ---------------------------------------------------------------- NAV: performance net of deposits and withdrawals
# The fund keeps units. At the start, units = start equity (NAV 1.0). A deposit or withdrawal buys or redeems units at
# the NAV of that moment, so it never reads as a gain or a loss, and never moves the peak, the ladder or the kill line.
_FLOWS = {"ok": False}  # flows synced in this process (the peak is only raised once they are)


def flow_usd(d: dict, me: str) -> float | None:
    """USDC moved into (+) or out of (-) the account by one ledger update; None for internal moves (spot <-> perp,
    between our own dexes) and anything that is not a cash flow."""
    t, me = d.get("type"), (me or "").lower()
    if t == "deposit":
        return float(d.get("usdc") or 0)
    if t == "withdraw":
        return -(float(d.get("usdc") or 0) + float(d.get("fee") or 0))
    if t in ("send", "spotTransfer", "internalTransfer", "subAccountTransfer"):
        amt = float(d.get("usdcValue") or d.get("usdc") or d.get("amount") or 0)
        src, dst = str(d.get("user") or "").lower(), str(d.get("destination") or "").lower()
        if dst == me and src != me:
            return amt
        if src == me and dst != me:
            return -(amt + float(d.get("fee") or 0))
    return None


def ledger_flows(start_ms: int) -> list[dict]:
    a = address()
    if not a:
        return []
    out = []
    for x in info({"type": "userNonFundingLedgerUpdates", "user": a, "startTime": int(start_ms)}) or []:
        f = flow_usd(dict(x.get("delta") or {}), a)
        if f:
            ms = int(x["time"])
            out.append({"ms": ms, "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ms / 1000)),
                        "usd": round(f, 6), "type": x["delta"].get("type"), "hash": x.get("hash")})
    return sorted(out, key=lambda f: f["ms"])


def equity_before(ms: int, usd: float = 0.0, after_ms: int = 0) -> float | None:
    """Account value just before a cash flow of `usd` at ms, from the portfolio history (a sample every ~2 h on the
    day view). Hyperliquid also samples the account AT a ledger event, after it: João's $8.92 send at 23:15:50.411 on
    2026-12-03 has a sample at that very millisecond that already includes it. So a sample at the flow's time (or up
    to a second later) is taken as after the flow, which is backed out; the last sample before it is used as is. A
    sample older than `after_ms` (the start, or the previous flow) says nothing about this moment: None."""
    pf = dict(info({"type": "portfolio", "user": address()}) or [])
    best = None
    for k in ("day", "week", "month", "allTime"):
        for t, v in (pf.get(k) or {}).get("accountValueHistory", []):
            if int(t) <= ms + 1000 and (best is None or int(t) > best[0]):
                best = (int(t), float(v))
    if not best or best[0] < after_ms:
        return None
    return best[1] - usd if best[0] >= ms else best[1]


def sync_flows(acct: Account, st: dict) -> list[str]:
    """Book deposits/withdrawals made since the last check as units at that moment's NAV. Never raises: a failed
    ledger read leaves the units as they are (and the peak is not raised in this process)."""
    if acct.paper or not address() or not st.get("start_equity"):
        return []
    try:
        since = int(st.get("flows_checked_ms") or st.get("start_ms") or 0)
        seen = {(f.get("ms"), f.get("usd")) for f in st.get("flows", [])}
        new = [f for f in ledger_flows(since + 1) if f["ms"] > since and (f["ms"], f["usd"]) not in seen]
    except Exception:  # noqa: BLE001  accounting must never block protecting or trading the book
        return ["FLOW: ledger unavailable; cash flows not checked this run"]
    msgs, changed = [], "units" not in st
    st.setdefault("units", float(st["start_equity"]))
    booked = [int(x.get("ms") or 0) for x in st.get("flows", [])]
    for i, f in enumerate(new):
        after = max([int(st.get("start_ms") or 0)] + booked + [x["ms"] for x in new[:i]])
        try:
            eb = equity_before(f["ms"], f["usd"], after)
        except Exception:  # noqa: BLE001
            eb = None
        if not eb or eb <= 0:  # no usable sample: assume no P&L since the flow
            eb = acct.equity - sum(x["usd"] for x in new[i:])
        nav_t = eb / st["units"] if st["units"] else 1.0
        st["units"] = st["units"] + f["usd"] / nav_t
        st.setdefault("flows", []).append({**f, "nav": round(nav_t, 6), "equity_before": round(eb, 4)})
        msgs.append(f"FLOW: {f['type']} {f['usd']:+.2f} USDC at {f['time']} booked at NAV {nav_t:.4f} "
                    f"(units now {st['units']:.4f}): a cash flow, not P&L")
        changed = True
    if new:
        st["flows_checked_ms"] = new[-1]["ms"]
    if changed:
        save_state(st)
    _FLOWS["ok"] = True
    return msgs


def nav(acct: Account, st: dict) -> float:
    units = st.get("units") or st.get("start_equity")
    return acct.equity / float(units) if units else 1.0


def flows_total(st: dict) -> float:
    return sum(float(f.get("usd") or 0) for f in st.get("flows", []))


def peak_nav(acct: Account, st: dict) -> float:
    """Highest NAV seen (state.json peak_nav; 1.0 = the start is the floor). Raised only once this process has
    synced the cash flows, so a fresh deposit can never pose as a new high."""
    start = st.get("start_equity")
    legacy = float(st.get("peak_equity") or 0) / float(start) if start else 0.0  # states from before NAV units
    peak = max(float(st.get("peak_nav") or 0), legacy, 1.0 if start else 0.0, nav(acct, st))
    if start and peak > float(st.get("peak_nav") or 0) + 1e-12 and (_FLOWS["ok"] or acct.paper or not address()):
        st["peak_nav"] = round(peak, 6)
        save_state(st)
    return peak


def ladder_step(acct: Account, st: dict) -> tuple[float, str | None]:
    """(drawdown of NAV from its peak, step) where step is None, 'half' or 'core' (LADDER)."""
    peak = peak_nav(acct, st)
    dd = 1 - nav(acct, st) / peak if peak else 0.0
    return dd, next((step for lvl, step in LADDER if dd >= lvl), None)


def position_risk_usd(acct: Account, p: dict) -> float:
    """$ lost if the position's live exchange stop fills from the current mark (no live stop: the 5% worst case)."""
    sz, val = float(p["szi"]), abs(float(p["positionValue"]))
    st = [float(o["triggerPx"]) for o in live_stops(acct.orders, p["coin"])]
    if not st:
        return acct.equity * MAX_RISK_PCT / 100
    stop, mark = (max(st) if sz > 0 else min(st)), val / abs(sz)
    return abs(sz) * per_unit_loss(mark, stop) if (sz > 0 and stop < mark or sz < 0 and stop > mark) else 0.0


def book_risk_usd(acct: Account, pending: list, team: str | None = None, teams: dict | None = None) -> float:
    """$ lost if every open stop fills from the current mark, plus the risk of every resting entry; with `team`,
    only that team's (coin -> team from the journal, `coin_teams`)."""
    if team is not None and teams is None:
        teams = coin_teams()
    risk = sum(position_risk_usd(acct, p) for p in acct.positions if team is None or teams.get(p["coin"]) == team)
    return risk + sum(float(r.get("risk_usd") or 0) for r in pending
                      if team is None or team_of(r.get("role")) == team)


# ---------------------------------------------------------------- the two teams
def team_of(role: str | None) -> str | None:
    """core/theme -> portfolio, tactical -> tactical (a pre-split 'sleeve' row counts as tactical), else None."""
    return TEAM_OF.get(role or "") or ("tactical" if role == "sleeve" else None)


def coin_teams(rows: list | None = None) -> dict:
    """coin -> the team that owns it: from the journal's open positions and resting entries (the latest row wins)."""
    rows = trades() if rows is None else rows
    return {r["coin"]: team_of(r.get("role")) for r in rows if r["status"] in ("open", "pending")}


def team_usage(acct: Account, pending: list, teams: dict | None = None) -> dict:
    """Per team: slots used (positions + resting entries), gross and net notional $, $ at risk at the stops, and the
    open positions' unrealized P&L."""
    teams = coin_teams() if teams is None else teams
    out = {t: {"n": 0, "gross": 0.0, "net": 0.0, "risk": 0.0, "upnl": 0.0} for t in TEAMS}
    for p in acct.positions:
        u = out.get(teams.get(p["coin"]))
        if u is None:
            continue
        val = abs(float(p["positionValue"]))
        u.update(n=u["n"] + 1, gross=u["gross"] + val, risk=u["risk"] + position_risk_usd(acct, p),
                 net=u["net"] + (val if float(p["szi"]) > 0 else -val),
                 upnl=u["upnl"] + float(p.get("unrealizedPnl") or 0))
    for r in pending:
        u = out.get(team_of(r.get("role")))
        if u is None:
            continue
        nv = float(r.get("notional") or 0)
        u.update(n=u["n"] + 1, gross=u["gross"] + nv, risk=u["risk"] + float(r.get("risk_usd") or 0),
                 net=u["net"] + (-nv if r.get("side") == "short" else nv))
    return out


def tactical_budget_pct(rows: list | None = None) -> tuple[float, str]:
    """The tactical team's risk budget now (% of NAV at its stops) and why. With a ramp (start %, n) it runs the start
    budget until its last n closed trades are net positive, and drops back after a losing run of n."""
    d = TEAMS["tactical"]
    if not d.get("ramp"):
        return d["risk_pct"], d.get("note") or "the full budget"
    start, n = d["ramp"]
    rows = trades() if rows is None else rows
    closed = [r for r in rows if r["status"] == "closed" and team_of(r.get("role")) == "tactical"
              and r.get("pnl_usd") is not None]
    last = closed[-n:]
    net = sum(float(r["pnl_usd"]) for r in last)
    if len(last) >= n and net > 0:
        return d["risk_pct"], f"the full budget: the last {n} trades made ${net:+.2f}"
    return start, (f"ramp: {len(last)}/{n} closed trades, net ${net:+.2f}; the full {d['risk_pct']:g}% unlocks when "
                   f"the last {n} are net positive")


def team_budget_pct(team: str, rows: list | None = None) -> float:
    return tactical_budget_pct(rows)[0] if team == "tactical" else TEAMS[team]["risk_pct"]


def team_record(team: str, rows: list | None = None) -> dict:
    """The team's closed trades: count, wins, net $, average R (P&L over the $ risked at entry)."""
    rows = trades() if rows is None else rows
    closed = [r for r in rows if r["status"] == "closed" and team_of(r.get("role")) == team
              and r.get("pnl_usd") is not None]
    rs = [float(r["pnl_usd"]) / float(r["risk_usd"]) for r in closed if r.get("risk_usd")]
    return {"n": len(closed), "wins": sum(1 for r in closed if float(r["pnl_usd"]) > 0),
            "net": sum(float(r["pnl_usd"]) for r in closed), "avg_r": sum(rs) / len(rs) if rs else float("nan")}


def _dur(h: float) -> str:
    return f"{h * 60:g}m" if h < 1 else (f"{h:g}h" if h < 48 else (f"{h / 24:g}d" if h < 7 * 24 else f"{h / 168:g}w"))


def kill_switch(acct: Account, st: dict) -> bool:
    start = st.get("start_equity")
    return bool(st.get("killed")) or (start is not None and nav(acct, st) <= 1 - KILL_DRAWDOWN)


def kill_line_usd(st: dict) -> float | None:
    """Equity at which the kill switch trips today (NAV 0.6 x units)."""
    units = st.get("units") or st.get("start_equity")
    return float(units) * (1 - KILL_DRAWDOWN) if units else None


def paused(st: dict) -> dict | None:
    """João's pause switch (`desk pause` / `desk resume`): while set, nothing adds risk. Closing, trimming and moving
    stops always work."""
    p = st.get("paused")
    return p if p else None


def liq_distance(leverage: int, max_leverage: int) -> float:
    """Isolated position: liquidation when the loss eats the initial margin down to maintenance
    (maintenance = half the initial margin at the market's max leverage)."""
    return 1 / leverage - 1 / (2 * max_leverage)


def vol(c: str) -> dict:
    from . import odds
    return odds.realised_vol(candles(c, "1h", 240), candles(c, "1d", 30))


def per_unit_loss(entry: float, stop: float, funding_frac: float = 0.0, slip: float = STOP_SLIPPAGE) -> float:
    """$ lost per unit if the stop fills: distance + taker fees both sides + stop slippage + funding we pay."""
    return abs(entry - stop) + entry * 2 * TAKER_FEE + stop * slip + entry * funding_frac


def plan_trade(sym: str, side: str, stop: float, tp: float | None, risk_pct: float, leverage: int,
               notional: float | None, acct: Account, st: dict, entry_px: float | None = None,
               pending: list | None = None, horizon_h: float = 24.0, weight: float | None = None,
               role: str | None = None) -> Plan:
    """Risk-check a new entry for one team (role core/theme = the portfolio team, tactical = the tactical team).
    entry_px=None: marketable entry now. entry_px=x: resting limit entry at x. pending = journal rows of resting limit
    entries; they count toward the slots, notional and risk caps because they can fill at any time. horizon_h sizes the
    funding cost and the noise odds, and must sit in the team's holding period.
    Sizing: by `weight` (notional as a fraction of equity: the portfolio's way) or else by `risk_pct` at the stop.
    Either way the loss at the stop is capped at MAX_RISK_PCT, the team at its notional cap and risk budget (TEAMS), and
    the whole account at MAX_POSITIONS, MAX_LEVERAGE and MAX_BOOK_RISK_PCT."""
    from . import odds
    c = coin(sym)
    check_scope(c)
    pending = pending or []
    team = team_of(role)
    if team is None:
        raise RiskError(f"--role must be one of {', '.join(ROLES)} (core/theme: the portfolio team; tactical: the "
                        f"tactical team).")
    T = TEAMS[team]
    if paused(st):
        p = paused(st)
        raise RiskError(f"PAUSED since {p.get('since', '?')} ({p.get('reason', '')}). No new risk until "
                        f"`desk resume` (João's call).")
    if kill_switch(acct, st):
        raise RiskError("KILL SWITCH active (NAV down >= 40% from start). No new trades.")
    if weight is None and (risk_pct <= 0 or risk_pct > MAX_RISK_PCT):
        raise RiskError(f"risk_pct must be in (0, {MAX_RISK_PCT}].")
    if weight is not None and not 0 < weight <= MAX_LEVERAGE:
        raise RiskError(f"weight must be in (0, {MAX_LEVERAGE}] (notional as a multiple of equity).")
    dd, step = ladder_step(acct, st)
    if step == "core" and (role != "core" or c.split(":")[1] not in CORE_COINS):
        raise RiskError(f"Drawdown ladder: NAV {dd * 100:.1f}% below peak (>= 25%): only the core index (role core) "
                        f"may be opened.")
    if step in ("half", "core"):
        risk_pct = risk_pct / 2  # the ladder halves every trade's risk (and size) below -15% from peak
        weight = weight / 2 if weight is not None else None
    if leverage < 1 or leverage > MAX_LEVERAGE:
        raise RiskError(f"leverage must be 1..{MAX_LEVERAGE}.")
    lo_h, hi_h = T["horizon_h"]
    if not max(lo_h, odds.MIN_HORIZON_H) - 1e-9 <= horizon_h <= min(hi_h, odds.MAX_HORIZON_H) + 1e-9:
        raise RiskError(f"The {team} team holds {_dur(lo_h)}..{_dur(hi_h)}; this horizon is {_dur(horizon_h)}. "
                        + ("Weeks-long ideas belong to the portfolio team (role core/theme)." if team == "tactical"
                           else "Shorter trades belong to the tactical team (role tactical)."))
    teams = coin_teams()
    open_coins = {p["coin"] for p in acct.positions}
    if c in open_coins:
        owner = teams.get(c)
        raise RiskError(f"Already in {c}{f' (the {owner} team holds it)' if owner else ''}. Hyperliquid nets one "
                        f"position per coin: manage it (add, trim, stop) instead of stacking.")
    pending_coins = {r["coin"] for r in pending}
    if c in pending_coins:
        raise RiskError(f"A resting limit entry on {c} already exists. `desk cancel {c[len(DEX) + 1:]}` first.")
    use = team_usage(acct, pending, teams)
    if use[team]["n"] >= T["max_positions"]:
        raise RiskError(f"The {team} team has {use[team]['n']}/{T['max_positions']} slots in use (positions + resting "
                        f"entries).")
    if len(open_coins | pending_coins) >= MAX_POSITIONS:
        raise RiskError(f"Max {MAX_POSITIONS} concurrent positions (open positions + resting limit entries).")

    m = markets().get(c)
    if not m:
        raise RiskError(f"{c} not listed.")
    if float(m["dayNtlVlm"]) < MIN_DAY_VOLUME:
        raise RiskError(f"{c} 24h volume ${float(m['dayNtlVlm']):,.0f} < ${MIN_DAY_VOLUME:,} minimum.")
    bid, ask, mid, _ = book(c)
    max_lev = int(m["maxLeverage"])
    leverage = min(leverage, max_lev)
    is_long = side.lower() in ("long", "buy", "l")
    entry = ask if is_long else bid
    if entry_px is not None:
        entry_px = round_px(entry_px, int(m["szDecimals"]))
        if is_long and entry_px >= ask or (not is_long) and entry_px <= bid:
            raise RiskError(f"Limit {entry_px} is marketable (bid {bid} / ask {ask}): it would fill now. "
                            f"Use `desk open` for an immediate entry.")
        entry = entry_px
    if is_long and not stop < entry or (not is_long) and not stop > entry:
        raise RiskError(f"Stop {stop} is on the wrong side of entry {entry}.")
    if tp is not None and (is_long and not tp > entry or (not is_long) and not tp < entry):
        raise RiskError(f"Take-profit {tp} is on the wrong side of entry {entry}.")

    # Leverage only sets the margin, but at high leverage a wide stop can sit beyond the liquidation price, where
    # the stop never fires. Step leverage down until liquidation is LIQ_SAFETY stop-distances away.
    stop_frac = abs(entry - stop) / entry
    while leverage > 1 and liq_distance(leverage, max_lev) < LIQ_SAFETY * stop_frac:
        leverage -= 1
    if liq_distance(leverage, max_lev) < LIQ_SAFETY * stop_frac:
        raise RiskError(f"Stop {stop_frac * 100:.1f}% away is too close to liquidation even at 1x.")

    # Funding is a cost of holding: hourly rate x horizon, counted only when we pay it (longs pay when > 0).
    fund_h = float(m.get("funding") or 0) * (1 if is_long else -1)
    funding_frac = max(0.0, fund_h) * horizon_h

    equity = acct.equity
    unit_loss = per_unit_loss(entry, stop, funding_frac)
    risk_usd = equity * risk_pct / 100
    size_by_risk = risk_usd / unit_loss
    if weight is not None:  # portfolio sizing: the weight sets the size, the stop sets the risk (checked below)
        size_by_risk = weight * equity / entry
    used_notional = sum(abs(float(p["positionValue"])) for p in acct.positions)
    used_notional += sum(float(r.get("notional") or 0) for r in pending)
    max_notional = max(0.0, MAX_LEVERAGE * equity - used_notional)
    max_notional = min(max_notional, leverage * equity)
    team_room = max(0.0, T["max_x"] * T["capital"] * equity - use[team]["gross"])
    if weight is not None and weight * equity > team_room + 1e-9:
        raise RiskError(f"A {weight:.2f}x weight takes the {team} team past {T['max_x']:g}x of its "
                        f"{T['capital'] * 100:g}% of equity: room {team_room / equity:.2f}x. Trim a holding first.")
    max_notional = min(max_notional, team_room)
    if notional is not None:
        max_notional = min(max_notional, notional)
    # Liquidity, read at the largest size this trade could reach: spread and impact sanity gates, and the stop slippage a thin book really has (it feeds the size, so dollars at risk stay honest).
    liq = liquidity(c, max(MIN_NOTIONAL, min(max_notional, size_by_risk * entry)))
    if liq["spread_bp"] > MAX_SPREAD_BPS:
        raise RiskError(f"{c} spread {liq['spread_bp']:.1f} bps > {MAX_SPREAD_BPS:g} bps.")
    if liq["roundtrip_bp"] > MAX_ROUNDTRIP_BPS:
        raise RiskError(f"{c}: entering and exiting this size costs {liq['roundtrip_bp']:.1f} bps > "
                        f"{MAX_ROUNDTRIP_BPS:g} bps (book too thin). Size down or skip.")
    if liq["stop_slip"] > STOP_SLIPPAGE:
        unit_loss = per_unit_loss(entry, stop, funding_frac, liq["stop_slip"])
        if weight is None:
            size_by_risk = risk_usd / unit_loss
    if weight is not None and size_by_risk * unit_loss > equity * MAX_RISK_PCT / 100 + 1e-9:
        max_w = equity * MAX_RISK_PCT / 100 / unit_loss * entry / equity
        raise RiskError(f"A {weight:.2f}x weight with the stop at {stop} loses {size_by_risk * unit_loss / equity * 100:.1f}% "
                        f"of equity (fees, slippage and {horizon_h:g}h of funding included) > {MAX_RISK_PCT:g}%. At this "
                        f"stop the largest weight is {max_w:.2f}x: size down, or pick a calmer name. Never pull the "
                        f"stop inside the liquidity to fit the size.")
    size = min(size_by_risk, max_notional / entry)
    sz_dec = int(m["szDecimals"])
    size = floor_sz(size, sz_dec)
    final_notional = size * entry
    if final_notional < MIN_NOTIONAL:
        raise RiskError(f"Order value ${final_notional:.2f} < ${MIN_NOTIONAL} minimum (stop too wide or caps hit).")
    real_risk = size * unit_loss
    if real_risk > equity * MAX_RISK_PCT / 100 + 1e-9:
        raise RiskError("Risk check failed after rounding.")
    budget = team_budget_pct(team)
    if use[team]["risk"] + real_risk > equity * budget / 100 + 1e-9:
        raise RiskError(f"{team.capitalize()} team budget: ${use[team]['risk']:.2f} already at its stops + "
                        f"${real_risk:.2f} new = {(use[team]['risk'] + real_risk) / equity * 100:.1f}% of NAV > "
                        f"{budget:g}%. Size down (room ${max(0.0, equity * budget / 100 - use[team]['risk']):.2f}) "
                        f"or cut risk elsewhere in the team.")
    on_book = book_risk_usd(acct, pending)
    if on_book + real_risk > equity * MAX_BOOK_RISK_PCT / 100 + 1e-9:
        raise RiskError(f"Book cap: ${on_book:.2f} already at risk across the book + ${real_risk:.2f} new = "
                        f"{(on_book + real_risk) / equity * 100:.1f}% of equity > {MAX_BOOK_RISK_PCT:g}%. "
                        f"Size down (room ${max(0.0, equity * MAX_BOOK_RISK_PCT / 100 - on_book):.2f}) or cut risk "
                        f"elsewhere.")
    isolated = True  # always isolated: a blown position can never eat the rest of the account
    cost = 2 * TAKER_FEE + liq["stop_slip"] * stop / entry + funding_frac
    try:
        v = vol(c)
        o = odds.assess(entry, stop, tp, horizon_h, v, cost) if odds.sigma(v, horizon_h) > 0 else None
    except Exception:  # noqa: BLE001  odds are advisory; never block a plan on a candle read
        o = None
    ld = liq_distance(leverage, max_lev)
    return Plan(c, is_long, size, entry, round_px(stop, sz_dec), round_px(tp, sz_dec) if tp else None, leverage,
                final_notional, real_risk, real_risk / equity * 100 if equity else 0, isolated, sz_dec, o,
                size * entry * funding_frac, entry * (1 - ld if is_long else 1 + ld), liq, team)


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


# ---------------------------------------------------------------- resting limit entries
MAX_ORDER_LIFE_H = 7 * 24      # a resting entry can live at most 7 days (re-decided at every review anyway)


def parse_expiry(s: str, now_ms: int | None = None) -> int:
    """'90m' | '6h' | '2d' | ISO UTC time ('2026-12-04T14:30Z') -> expiry in epoch ms."""
    now_ms = now_ms or int(time.time() * 1000)
    s = s.strip()
    units = {"m": 60_000, "h": 3_600_000, "d": 86_400_000}
    if s[-1:].lower() in units and s[:-1].replace(".", "", 1).isdigit():
        exp = now_ms + int(float(s[:-1]) * units[s[-1].lower()])
    else:
        from datetime import datetime, timezone
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        exp = int(d.timestamp() * 1000)
    if exp <= now_ms + 60_000:
        raise RiskError(f"Expiry {s} is in the past or under a minute away.")
    if exp > now_ms + MAX_ORDER_LIFE_H * 3_600_000:
        raise RiskError(f"Expiry {s} is more than {MAX_ORDER_LIFE_H // 24} days away.")
    return exp


def place_limit(plan: Plan) -> dict:
    """Resting GTC limit entry with exchange-side SL (+TP) attached as children (grouping normalTpsl).
    Hyperliquid activates the children when the parent fills completely. A PARTIAL fill leaves the filled part
    without a stop until the parent finishes or is cancelled: `desk status` / `desk orders` (ensure_stops) and the
    watcher's NAKED alert cover that gap."""
    ex = exchange()
    lev = ex.update_leverage(plan.leverage, plan.coin, is_cross=not plan.isolated)
    if lev.get("status") != "ok":
        raise RuntimeError(f"leverage error: {lev}")
    reqs = [{"coin": plan.coin, "is_buy": plan.is_long, "sz": plan.size, "limit_px": plan.entry,
             "order_type": {"limit": {"tif": "Gtc"}}, "reduce_only": False}]
    reqs.append({"coin": plan.coin, "is_buy": not plan.is_long, "sz": plan.size, "reduce_only": True,
                 "limit_px": round_px(plan.stop * (0.9 if plan.is_long else 1.1), plan.sz_decimals),
                 "order_type": {"trigger": {"triggerPx": plan.stop, "isMarket": True, "tpsl": "sl"}}})
    if plan.tp is not None:
        reqs.append({"coin": plan.coin, "is_buy": not plan.is_long, "sz": plan.size, "reduce_only": True,
                     "limit_px": round_px(plan.tp * (0.95 if plan.is_long else 1.05), plan.sz_decimals),
                     "order_type": {"trigger": {"triggerPx": plan.tp, "isMarket": True, "tpsl": "tp"}}})
    st = _ok(ex.bulk_orders(reqs, grouping="normalTpsl"))
    first = st[0] if st else {}
    if "resting" in first:
        return {"oid": first["resting"]["oid"], "filled": None}
    if "filled" in first:  # price moved through the limit while we sent it: children go live with the fill
        return {"oid": first["filled"]["oid"], "filled": first["filled"]}
    raise RuntimeError(f"unexpected order status: {st}")


def order_status(oid: int) -> dict:
    """-> {status: open|filled|canceled|marginCanceled|..., orig, remaining, filled} for one of our orders."""
    r = info({"type": "orderStatus", "user": address(), "oid": oid})
    if r.get("status") != "order":
        return {"status": "unknownOid", "orig": 0.0, "remaining": 0.0, "filled": 0.0}
    o = r["order"]["order"]
    orig, rem = float(o["origSz"]), float(o["sz"])
    if r["order"]["status"] == "filled":
        rem = 0.0
    return {"status": r["order"]["status"], "orig": orig, "remaining": rem, "filled": orig - rem}


def oid_fills(oid: int, since_ms: int) -> list:
    return [f for f in fills_since(since_ms - 60_000) if f.get("oid") == oid]


def cancel_oid(c: str, oid: int):
    return exchange().cancel(c, oid)


def live_stops(orders: list, c: str) -> list:
    """Reduce-only stop triggers that protect an OPEN position in c right now.
    frontendOpenOrders lists a resting entry's attached children (normalTpsl) twice: inside the parent and again at
    the top level. Those children only go live when the parent fills completely, so they protect nothing yet (a
    partial fill is naked). Exclude them."""
    pending_children = {ch["oid"] for o in orders if not o.get("isTrigger") for ch in (o.get("children") or [])}
    return [o for o in orders if o["coin"] == c and o.get("reduceOnly") and o.get("isTrigger")
            and "stop" in str(o.get("orderType", "")).lower() and o["oid"] not in pending_children]


def has_stop(orders: list, c: str, size: float | None = None) -> bool:
    """True if live stops on c exist and (when size is given) cover the whole position."""
    st = live_stops(orders, c)
    if not st:
        return False
    if size is None:
        return True
    return max(float(o.get("sz") or 0) for o in st) >= abs(size) * (1 - 1e-6)


def cancel_all_entries() -> int:
    """Cancel every resting (non-reduce-only) entry order on the dex. Used by the kill switch."""
    ex, n = exchange(), 0
    for o in info({"type": "frontendOpenOrders", "user": address(), "dex": DEX}):
        if not o.get("reduceOnly") and not o.get("isTrigger"):
            ex.cancel(o["coin"], o["oid"])
            n += 1
    return n


def cancel_coin_orders(ex, c: str, only_triggers: bool = False, kind: str | None = None):
    """kind='tp' cancels only take-profit triggers, kind='sl' only stops (by the order type's name)."""
    a = address()
    for o in info({"type": "frontendOpenOrders", "user": a, "dex": DEX}):
        if o["coin"] == c and (not only_triggers or o.get("isTrigger")):
            ot = str(o.get("orderType", "")).lower()
            if kind == "tp" and "take profit" not in ot or kind == "sl" and "stop" not in ot:
                continue
            ex.cancel(c, o["oid"])


def _retry(fn, tries: int = 5):
    """Retry an exchange call through rate limits and network blips (an order *error* is not retried)."""
    for i in range(tries):
        try:
            return fn()
        except RuntimeError:
            raise
        except Exception:  # noqa: BLE001  (429 / timeouts from the SDK)
            if i == tries - 1:
                raise
            time.sleep(min(20, 2 * 2 ** i))


def position(c: str) -> dict | None:
    ch = info({"type": "clearinghouseState", "user": address(), "dex": DEX})
    return next((p["position"] for p in ch["assetPositions"]
                 if p["position"]["coin"] == c and float(p["position"]["szi"]) != 0), None)


def close(c: str) -> dict | None:
    """Market-close c, then cancel its orders, but only once the position is really gone: an IOC close can fill
    partly in a thin book, and cancelling the stop first would leave the rest naked."""
    ex = exchange()
    filled = None
    for slip in (0.01, 0.03):
        resp = _retry(lambda: ex.market_close(c, slippage=slip))
        if resp is not None:
            st = _ok(resp)
            filled = (st[0].get("filled") if st else None) or filled
        if position(c) is None:
            cancel_coin_orders(ex, c)
            return filled
    raise RuntimeError(f"{c} close left a residual position; its stop orders were kept. Retry `desk close`.")


def move_stop(c: str, new_stop: float | None, new_tp: float | None, acct: Account, keep_tp: float | None,
              keep_stop: float | None):
    """Re-place the stop and/or TP of an open position. New orders go in BEFORE the old ones are cancelled, so the
    position is never without a stop, and a failed placement leaves the old protection in place."""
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
    if stop is None:
        raise RiskError("Every position must keep a stop.")
    if is_long and stop >= mid or (not is_long) and stop <= mid:
        raise RiskError("New stop would trigger immediately.")
    if tp is not None and (is_long and tp <= mid or (not is_long) and tp >= mid):
        if new_tp is not None:
            raise RiskError("New TP would trigger immediately.")
        tp = None  # a kept TP that price already passed: protect with the stop alone, manage the exit by hand
    entry = float(pos.get("entryPx") or mid)
    try:
        slip = liquidity(c, abs(szi) * mid)["stop_slip"]
    except Exception:  # noqa: BLE001  a book read must never stop us protecting a position
        slip = stop_slippage_floor()
    loss = abs(szi) * per_unit_loss(entry, stop, 0.0, slip) if (is_long and stop < entry or not is_long and stop > entry) else 0
    if new_stop is not None and loss > acct.equity * MAX_RISK_PCT / 100:
        raise RiskError(f"Stop {stop} would lose ${loss:.2f} > {MAX_RISK_PCT}% of equity from entry {entry}: the "
                        f"risk cap also applies to moved stops. Trim the position first.")
    ex = exchange()
    stop_r, tp_r = round_px(stop, sz_dec), round_px(tp, sz_dec) if tp else None
    orders = info({"type": "frontendOpenOrders", "user": address(), "dex": DEX})
    pend = {ch["oid"] for o in orders if not o.get("isTrigger") for ch in (o.get("children") or [])}
    mine = [o for o in orders if o["coin"] == c and o.get("isTrigger") and o["oid"] not in pend]
    old_tp = [o["oid"] for o in mine if "take profit" in str(o.get("orderType", "")).lower()]
    old_sl = [o["oid"] for o in mine if "stop" in str(o.get("orderType", "")).lower()]
    if new_stop is None and new_tp is not None:  # TP-only: the stop is never touched
        _retry(lambda: place_tpsl(ex, c, is_long, abs(szi), None, tp_r, sz_dec))
        for oid in old_tp:
            ex.cancel(c, oid)
        return stop, tp
    _retry(lambda: place_tpsl(ex, c, is_long, abs(szi), stop_r, tp_r, sz_dec))
    for oid in old_sl + old_tp:
        ex.cancel(c, oid)
    return stop, tp


# ---------------------------------------------------------------- portfolio: add to and trim a holding
def _current_stop(orders: list, c: str, is_long: bool) -> float | None:
    st = [float(o["triggerPx"]) for o in live_stops(orders, c)]
    return (max(st) if is_long else min(st)) if st else None


def plan_add(sym: str, notional: float, acct: Account, st: dict, pending: list | None = None,
             horizon_h: float = 24.0 * 7, role: str | None = None) -> dict:
    """Risk-check adding `notional` $ to an open position, at its current exchange stop. The caps apply to the whole
    position after the add, from the price now: the loss if the stop fills <= MAX_RISK_PCT, its team's notional cap
    and risk budget (TEAMS; the team is the holding's role, else the journal's owner of the coin), the book at its
    stops <= MAX_BOOK_RISK_PCT, total notional <= MAX_LEVERAGE x equity, liquidation >= LIQ_SAFETY stop-distances."""
    c = coin(sym)
    check_scope(c)
    pending = pending or []
    if paused(st):
        raise RiskError(f"PAUSED since {paused(st).get('since', '?')}: no new risk until `desk resume`.")
    if kill_switch(acct, st):
        raise RiskError("KILL SWITCH active. No new risk.")
    teams = coin_teams()
    team = team_of(role) or teams.get(c)
    dd, step = ladder_step(acct, st)
    if step == "core" and (c.split(":")[1] not in CORE_COINS or role not in (None, "core")):
        raise RiskError(f"Drawdown ladder: NAV {dd * 100:.1f}% below peak (>= 25%): core index only.")
    if step in ("half", "core"):
        notional = notional / 2
    pos = next((p for p in acct.positions if p["coin"] == c), None)
    if not pos:
        raise RiskError(f"No open position in {c}: use `desk open`.")
    szi = float(pos["szi"])
    is_long = szi > 0
    stop = _current_stop(acct.orders, c, is_long)
    if stop is None:
        raise RiskError(f"{c} has no live exchange stop: protect it (`desk status`) before adding.")
    m = markets()[c]
    sz_dec, max_lev = int(m["szDecimals"]), int(m["maxLeverage"])
    bid, ask, mid, _ = book(c)
    px = ask if is_long else bid
    if is_long and stop >= px or (not is_long) and stop <= px:
        raise RiskError(f"Price {px} is through the stop {stop}.")
    add_sz = floor_sz(notional / px, sz_dec)
    if add_sz * px < MIN_NOTIONAL:
        raise RiskError(f"Add of ${add_sz * px:.2f} < ${MIN_NOTIONAL} minimum order.")
    equity = acct.equity
    used = sum(abs(float(p["positionValue"])) for p in acct.positions) + sum(float(r.get("notional") or 0) for r in pending)
    if used + add_sz * px > MAX_LEVERAGE * equity + 1e-9:
        raise RiskError(f"Total notional would be {(used + add_sz * px) / equity:.2f}x equity > {MAX_LEVERAGE}x.")
    use = team_usage(acct, pending, teams) if team else {}
    if team:
        T = TEAMS[team]
        cap = T["max_x"] * T["capital"] * equity
        if use[team]["gross"] + add_sz * px > cap + 1e-9:
            raise RiskError(f"The {team} team would hold ${use[team]['gross'] + add_sz * px:.2f} = "
                            f"{(use[team]['gross'] + add_sz * px) / (T['capital'] * equity):.2f}x of its "
                            f"{T['capital'] * 100:g}% of equity > {T['max_x']:g}x (room ${max(0.0, cap - use[team]['gross']):.2f}).")
    liq = liquidity(c, add_sz * px)
    if liq["spread_bp"] > MAX_SPREAD_BPS or liq["roundtrip_bp"] > MAX_ROUNDTRIP_BPS:
        raise RiskError(f"{c} book too thin right now (spread {liq['spread_bp']:.1f} bp, round trip "
                        f"{liq['roundtrip_bp']:.1f} bp).")
    fund_h = float(m.get("funding") or 0) * (1 if is_long else -1)
    funding_frac = max(0.0, fund_h) * horizon_h
    new_sz = abs(szi) + add_sz
    loss = new_sz * per_unit_loss(px, stop, funding_frac, liq["stop_slip"])
    if loss > equity * MAX_RISK_PCT / 100 + 1e-9:
        room = equity * MAX_RISK_PCT / 100 / per_unit_loss(px, stop, funding_frac, liq["stop_slip"]) - abs(szi)
        raise RiskError(f"After the add, the stop at {stop} loses ${loss:.2f} = {loss / equity * 100:.1f}% of equity > "
                        f"{MAX_RISK_PCT:g}% (max add here ~${max(0.0, room) * px:.0f}).")
    rest = Account(equity, [p for p in acct.positions if p["coin"] != c], acct.orders, acct.paper)
    if team:
        mates = book_risk_usd(rest, pending, team, teams)
        budget = team_budget_pct(team)
        if mates + loss > equity * budget / 100 + 1e-9:
            raise RiskError(f"{team.capitalize()} team budget: ${mates:.2f} at risk elsewhere in the team + ${loss:.2f} "
                            f"in {c} = {(mates + loss) / equity * 100:.1f}% of NAV > {budget:g}%.")
    others = book_risk_usd(rest, pending)
    if others + loss > equity * MAX_BOOK_RISK_PCT / 100 + 1e-9:
        raise RiskError(f"Book cap: ${others:.2f} at risk elsewhere + ${loss:.2f} in {c} = "
                        f"{(others + loss) / equity * 100:.1f}% of equity > {MAX_BOOK_RISK_PCT:g}%.")
    entry = float(pos.get("entryPx") or px)
    avg = (abs(szi) * entry + add_sz * px) / new_sz
    lev = int((pos.get("leverage") or {}).get("value") or MAX_LEVERAGE)
    stop_frac = abs(avg - stop) / avg
    new_lev = min(lev, max_lev)
    while new_lev > 1 and liq_distance(new_lev, max_lev) < LIQ_SAFETY * stop_frac:
        new_lev -= 1
    if liq_distance(new_lev, max_lev) < LIQ_SAFETY * stop_frac:
        raise RiskError(f"The stop {stop_frac * 100:.1f}% from the new average entry is too close to liquidation even at 1x.")
    tps = [float(o["triggerPx"]) for o in acct.orders if o["coin"] == c and o.get("isTrigger")
           and "take profit" in str(o.get("orderType", "")).lower()]
    tp = (min(tps) if is_long else max(tps)) if tps else None
    return {"coin": c, "is_long": is_long, "add_sz": add_sz, "px": px, "stop": stop, "tp": tp, "new_sz": new_sz,
            "avg": avg, "loss": loss, "loss_pct": loss / equity * 100, "book_pct": (others + loss) / equity * 100,
            "leverage": new_lev, "lev_change": new_lev < lev, "sz_dec": sz_dec, "liq": liq,
            "weight_after": new_sz * mid / equity, "team": team}


def execute_add(plan: dict) -> dict:
    """IOC add, then a stop (+TP) for the WHOLE position placed before the old ones are cancelled, so the position is
    never under-protected. If the new stop cannot be placed, the added part is sold back at once."""
    ex = exchange()
    c, is_long, sz_dec = plan["coin"], plan["is_long"], plan["sz_dec"]
    if plan["lev_change"]:
        r = ex.update_leverage(plan["leverage"], c, is_cross=False)
        if r.get("status") != "ok":
            raise RuntimeError(f"leverage error: {r}")
    limit = round_px(plan["px"] * (1 + ENTRY_SLIPPAGE if is_long else 1 - ENTRY_SLIPPAGE), sz_dec)
    st = _ok(ex.order(c, is_long, plan["add_sz"], limit, {"limit": {"tif": "Ioc"}}))
    filled = st[0].get("filled") if st else None
    if not filled:
        raise RuntimeError(f"add not filled: {st}")
    fsz, fpx = float(filled["totalSz"]), float(filled["avgPx"])
    orders = info({"type": "frontendOpenOrders", "user": address(), "dex": DEX})
    pend = {ch["oid"] for o in orders if not o.get("isTrigger") for ch in (o.get("children") or [])}
    old = [o["oid"] for o in orders if o["coin"] == c and o.get("isTrigger") and o["oid"] not in pend]
    pos = position(c)
    full = abs(float(pos["szi"])) if pos else plan["new_sz"]
    try:
        _retry(lambda: place_tpsl(ex, c, is_long, full, round_px(plan["stop"], sz_dec),
                                  round_px(plan["tp"], sz_dec) if plan["tp"] else None, sz_dec))
    except Exception as e:  # noqa: BLE001  never hold an under-protected position
        back = round_px(plan["px"] * (0.97 if is_long else 1.03), sz_dec)
        ex.order(c, not is_long, fsz, back, {"limit": {"tif": "Ioc"}}, reduce_only=True)
        raise RuntimeError(f"stop for the enlarged position failed, the add was sold back: {e}")
    for oid in old:
        ex.cancel(c, oid)
    return {"size": fsz, "avg_px": fpx, "position": full}


def trim(c: str, cut_sz: float) -> dict:
    """Reduce-only IOC for part of a position, then its stop (+TP) re-placed at the new size (new first, old
    cancelled after). The old reduce-only stops already cover the smaller position, so a failed re-place is safe."""
    ex = exchange()
    pos = position(c)
    if not pos:
        raise RiskError(f"No open position in {c}.")
    szi = float(pos["szi"])
    is_long = szi > 0
    m = markets()[c]
    sz_dec = int(m["szDecimals"])
    cut = floor_sz(min(cut_sz, abs(szi)), sz_dec)
    bid, ask, mid, _ = book(c)
    if cut >= abs(szi) - 10 ** -sz_dec / 2:
        raise RiskError("That is the whole position: use `desk close`.")
    if cut * mid < MIN_NOTIONAL:
        raise RiskError(f"Trim of ${cut * mid:.2f} < ${MIN_NOTIONAL} minimum order.")
    if (abs(szi) - cut) * mid < MIN_NOTIONAL:
        raise RiskError(f"What is left (${(abs(szi) - cut) * mid:.2f}) would be under the ${MIN_NOTIONAL} minimum: "
                        f"close it instead.")
    limit = round_px((bid if is_long else ask) * (0.99 if is_long else 1.01), sz_dec)
    st = _ok(_retry(lambda: ex.order(c, not is_long, cut, limit, {"limit": {"tif": "Ioc"}}, reduce_only=True)))
    filled = st[0].get("filled") if st else None
    if not filled:
        raise RuntimeError(f"trim not filled: {st}")
    left = position(c)
    rest = abs(float(left["szi"])) if left else 0.0
    if rest > 0:
        orders = info({"type": "frontendOpenOrders", "user": address(), "dex": DEX})
        pend = {ch["oid"] for o in orders if not o.get("isTrigger") for ch in (o.get("children") or [])}
        mine = [o for o in orders if o["coin"] == c and o.get("isTrigger") and o["oid"] not in pend]
        stop = _current_stop(orders, c, is_long)
        tps = [float(o["triggerPx"]) for o in mine if "take profit" in str(o.get("orderType", "")).lower()]
        tp = (min(tps) if is_long else max(tps)) if tps else None
        if stop is not None:
            try:
                _retry(lambda: place_tpsl(ex, c, is_long, rest, round_px(stop, sz_dec),
                                          round_px(tp, sz_dec) if tp else None, sz_dec))
                for o in mine:
                    ex.cancel(c, o["oid"])
            except Exception:  # noqa: BLE001  the old reduce-only stop still covers the smaller position
                pass
    return {"size": float(filled["totalSz"]), "avg_px": float(filled["avgPx"]), "left": rest}
