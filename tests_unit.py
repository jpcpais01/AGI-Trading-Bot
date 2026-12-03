"""Offline unit tests for resting limit entries. Every exchange call is mocked: nothing can reach Hyperliquid's
/exchange endpoint. Run: python tests_unit.py"""
import os
import sys
import tempfile
import time
from pathlib import Path

# Never trade from tests: a throwaway key and a dummy account, and the real exchange() is replaced below.
os.environ.pop("DESK_LIVE", None)
os.environ["HL_AGENT_KEY"] = "0x" + "11" * 32
os.environ["HL_ACCOUNT_ADDRESS"] = "0x" + "00" * 19 + "01"

from desk import cli, core as K  # noqa: E402

TMP = Path(tempfile.mkdtemp())
K.JOURNAL, K.STATE_FILE, K.TRADES_FILE, K.EQUITY_FILE = TMP, TMP / "state.json", TMP / "trades.jsonl", TMP / "eq.csv"
K.save_state({"start_equity": 100.0})

NOW = int(time.time() * 1000)
W = {"bid": 99.9, "ask": 100.1, "positions": [], "open_orders": [], "status": {}, "fills": [], "candles": []}


class FakeEx:
    def __init__(self):
        self.calls = []

    def update_leverage(self, lev, c, is_cross):
        self.calls.append(("lev", lev, c, is_cross))
        return {"status": "ok"}

    def bulk_orders(self, reqs, grouping="na"):
        self.calls.append(("bulk", reqs, grouping))
        n = len(reqs)
        first = {"resting": {"oid": 777}} if reqs[0]["order_type"].get("limit") else {"resting": {"oid": 900}}
        return {"status": "ok", "response": {"type": "order", "data": {"statuses": [first] + ["waitingForFill"] * (n - 1)}}}

    def cancel(self, c, oid):
        self.calls.append(("cancel", c, oid))
        W["status"][oid]["status"] = "canceled"
        W["open_orders"] = [o for o in W["open_orders"] if o["oid"] != oid]
        return {"status": "ok"}

    def market_close(self, c, slippage=0.01):
        self.calls.append(("close", c))
        return None


EX = FakeEx()


def fake_info(body):
    t = body["type"]
    if t == "orderStatus":
        s = W["status"].get(body["oid"])
        if not s:
            return {"status": "unknownOid"}
        return {"status": "order", "order": {"order": {"origSz": str(s["orig"]), "sz": str(s["rem"])}, "status": s["status"]}}
    if t == "frontendOpenOrders":
        return W["open_orders"]
    raise AssertionError(f"unexpected info call {body}")


K.info = fake_info
K.exchange = lambda: EX
K.markets = lambda: {"xyz:NVDA": {"dayNtlVlm": "5e7", "maxLeverage": 10, "szDecimals": 3},
                     "xyz:MU": {"dayNtlVlm": "5e7", "maxLeverage": 10, "szDecimals": 3},
                     "xyz:AMD": {"dayNtlVlm": "5e7", "maxLeverage": 10, "szDecimals": 3}}
K.book = lambda c: (W["bid"], W["ask"], (W["bid"] + W["ask"]) / 2, 2.0)
K.candles = lambda c, i, n: W["candles"]
K.fills_since = lambda ms, c=None: W["fills"]
K.account = lambda: K.Account(100.0, W["positions"], W["open_orders"], False)


class A:  # argparse stand-in
    def __init__(self, **kw):
        base = dict(coin="NVDA", side="long", px=98.0, stop=96.0, tp=104.0, expires="6h", risk_pct=3.0, lev=5,
                    notional=None, thesis="t", invalidation="", horizon="1d", trigger="manual", journal_dry=False,
                    oid=None, all=False, reason="test", low_rr="")
        base.update(kw)
        self.__dict__.update(base)


def rejected(fn, *args):
    try:
        fn(*args)
    except SystemExit as e:
        return "REJECTED" in str(e)
    return False


def test_expiry():
    assert K.parse_expiry("90m", NOW) == NOW + 90 * 60_000
    assert K.parse_expiry("2d", NOW) == NOW + 2 * 86_400_000
    for bad in ("8d", "0m"):
        try:
            K.parse_expiry(bad, NOW)
            raise AssertionError(bad)
        except K.RiskError:
            pass


def test_dry_rejections():
    assert rejected(cli.cmd_limit, A(px=100.2))                 # marketable long
    assert rejected(cli.cmd_limit, A(side="short", px=99.8, stop=103, tp=95))  # marketable short
    assert rejected(cli.cmd_limit, A(stop=98.5))                # stop above limit
    assert rejected(cli.cmd_limit, A(tp=97))                    # tp below limit
    assert rejected(cli.cmd_limit, A(expires="30d"))
    assert not EX.calls


def test_paper_fill_and_expiry():
    cli.cmd_limit(A(journal_dry=True))
    r = K.trades()[-1]
    assert r["status"] == "pending" and r["mode"] == "dry" and r["limit"] == 98.0 and r["oid"] is None
    W["candles"] = [{"t": r["placed_ms"], "o": 99, "h": 99.5, "l": 97.9, "c": 98.5, "v": 1}]
    cli.reconcile_orders()
    r = K.trades()[-1]
    assert r["status"] == "open" and r["entry"] == 98.0
    # a second paper order that never trades through and expires
    cli.cmd_limit(A(coin="MU", px=90.0, stop=88.0, tp=95.0, journal_dry=True))
    rows = K.trades()
    rows[-1]["expires_ms"] = NOW - 1
    K.write_trades(rows)
    W["candles"] = []
    cli.reconcile_orders()
    assert K.trades()[-1]["status"] == "cancelled"
    assert not EX.calls


def test_live_place_cap_fill_expire():
    K.write_trades([])
    os.environ["DESK_LIVE"] = "1"
    try:
        cli.cmd_limit(A())
        bulk = [c for c in EX.calls if c[0] == "bulk"][0]
        reqs, grouping = bulk[1], bulk[2]
        assert grouping == "normalTpsl" and len(reqs) == 3
        assert reqs[0]["order_type"] == {"limit": {"tif": "Gtc"}} and reqs[0]["is_buy"] and not reqs[0]["reduce_only"]
        assert reqs[0]["limit_px"] == 98.0
        assert reqs[1]["order_type"]["trigger"]["tpsl"] == "sl" and reqs[1]["order_type"]["trigger"]["triggerPx"] == 96.0
        assert reqs[2]["order_type"]["trigger"]["tpsl"] == "tp" and all(r["reduce_only"] for r in reqs[1:])
        assert ("lev", 5, "xyz:NVDA", False) in EX.calls  # isolated
        r = K.trades()[-1]
        assert r["status"] == "pending" and r["oid"] == 777 and r["mode"] == "live"
        W["status"][777] = {"orig": r["size"], "rem": r["size"], "status": "open"}
        # risk: real risk at the stop within cap; pending counts toward caps
        assert r["risk_pct"] <= 3.0 + 1e-9
        assert rejected(cli.cmd_limit, A())                      # same coin already pending
        assert rejected(cli.cmd_open, A())                       # market entry on a coin with a resting entry
        cli.cmd_limit(A(coin="MU", px=90.0, stop=88.0, tp=95.0, risk_pct=1, notional=100))
        rows = K.trades()
        rows[-1]["oid"] = 778
        K.write_trades(rows)
        W["status"][778] = {"orig": rows[-1]["size"], "rem": rows[-1]["size"], "status": "open"}
        W["positions"] = [{"coin": "xyz:AMD", "szi": "0.1", "positionValue": "10"}]
        W["open_orders"] = [{"coin": "xyz:AMD", "reduceOnly": True, "isTrigger": True, "orderType": "Stop Market", "oid": 5}]
        assert rejected(cli.cmd_limit, A(coin="SMH"))            # 1 position + 2 pending = 3 cap (SMH not mocked: cap hits first)
        # NVDA fills fully -> becomes an open trade at the fill price
        W["status"][777] = {"orig": r["size"], "rem": 0, "status": "filled"}
        W["fills"] = [{"oid": 777, "sz": str(r["size"]), "px": "97.99", "time": NOW + 5, "closedPnl": "0", "fee": "0.01"}]
        cli.reconcile_orders()
        nv = next(x for x in K.trades() if x["coin"] == "xyz:NVDA")
        assert nv["status"] == "open" and nv["entry"] == 97.99 and nv["opened_ms"] == NOW + 5
        # MU expires while resting with a partial fill -> desk cancels it, journals the filled part
        rows = K.trades()
        mu = rows[-1]
        mu["expires_ms"] = NOW - 1
        K.write_trades(rows)
        W["status"][778] = {"orig": mu["size"], "rem": mu["size"] / 2, "status": "open"}
        W["fills"] = [{"oid": 778, "sz": str(mu["size"] / 2), "px": "90.0", "time": NOW + 9, "closedPnl": "0", "fee": "0.01"}]
        cli.reconcile_orders()
        mu = next(x for x in K.trades() if x["coin"] == "xyz:MU")
        assert ("cancel", "xyz:MU", 778) in EX.calls
        assert mu["status"] == "open" and abs(mu["size"] - W["status"][778]["orig"] / 2) < 1e-9
        # ...and its now-naked position gets an exchange stop from ensure_stops
        W["positions"] = [{"coin": "xyz:MU", "szi": str(mu["size"]), "positionValue": "45"}]
        W["open_orders"] = []
        EX.calls.clear()
        msgs = cli.ensure_stops(K.account())
        bulk = [c for c in EX.calls if c[0] == "bulk"]
        assert bulk and bulk[0][2] == "positionTpsl" and bulk[0][1][0]["order_type"]["trigger"]["triggerPx"] == 88.0, msgs
        # stop already breached while unprotected -> close
        W["bid"], W["ask"] = 87.0, 87.2
        EX.calls.clear()
        cli.ensure_stops(K.account())
        assert ("close", "xyz:MU") in EX.calls
    finally:
        os.environ.pop("DESK_LIVE", None)


def test_cancel():
    K.write_trades([])
    W.update(bid=99.9, ask=100.1, positions=[], open_orders=[], fills=[])
    os.environ["DESK_LIVE"] = "1"
    try:
        W["status"][777] = {"orig": 1, "rem": 1, "status": "open"}
        cli.cmd_limit(A())
        W["open_orders"] = [{"coin": "xyz:NVDA", "reduceOnly": False, "isTrigger": False, "oid": 777}]
        cli.cmd_cancel(A(coin="NVDA"))
        r = K.trades()[-1]
        assert r["status"] == "cancelled" and r["exit_reason"].startswith("cancelled"), r
    finally:
        os.environ.pop("DESK_LIVE", None)


def test_watcher_book_events():
    sys.path.insert(0, str(Path(__file__).parent / "watcher"))
    import watch
    pos = {"xyz:MU": {"szi": "0.5"}}
    st = {"entries": {"777": "xyz:MU", "778": "xyz:NVDA"}}
    ev = watch.book_events(pos, [], st)
    keys = {e["key"] for e in ev}
    assert keys == {"naked:xyz:MU", "fill:777"}, keys
    stop = [{"coin": "xyz:MU", "reduceOnly": True, "isTrigger": True, "orderType": "Stop Market", "oid": 1}]
    assert watch.book_events(pos, stop, {}) == []


def test_sdk_wire():
    """The real SDK builds a normalTpsl action for an xyz: coin (signing is local; posting is intercepted)."""
    try:
        from eth_account import Account
        from hyperliquid.exchange import Exchange
        ex = Exchange(Account.create(), K.API, account_address=os.environ["HL_ACCOUNT_ADDRESS"], perp_dexs=["", K.DEX])
    except Exception as e:  # no network: skip
        print("skip sdk wire test:", e)
        return
    sent = []
    ex._post_action = lambda action, sig, nonce: sent.append(action) or {"status": "ok", "response": {"data": {"statuses": [{"resting": {"oid": 1}}]}}}
    real = K.exchange
    os.environ["DESK_LIVE"] = "1"
    try:
        K.exchange = lambda: type("E", (), {"update_leverage": lambda *a, **k: {"status": "ok"},
                                            "bulk_orders": ex.bulk_orders})()
        K.place_limit(K.Plan("xyz:NVDA", True, 0.1, 98.0, 96.0, 104.0, 5, 9.8, 0.3, 0.3, True, 3))
    finally:
        K.exchange = real
        os.environ.pop("DESK_LIVE", None)
    a = sent[0]
    assert a["type"] == "order" and a["grouping"] == "normalTpsl" and len(a["orders"]) == 3
    assert a["orders"][0]["t"] == {"limit": {"tif": "Gtc"}} and a["orders"][0]["r"] is False
    assert a["orders"][1]["t"]["trigger"]["tpsl"] == "sl" and a["orders"][1]["r"] is True
    assert a["orders"][0]["a"] >= 100000  # HIP-3 asset id (builder dex), not a main-dex id


def test_session_clock_and_sketch():
    import tempfile
    from pathlib import Path
    from desk import session as S
    d = Path(tempfile.mkdtemp())
    S.CLOCK, S.SKETCHES, S.SHARED = d / "clock.json", d / "sketches", d / "shared"
    S.STYLE_LOG = S.SKETCHES / "styles.jsonl"
    assert "MEDIUM:" in S.art_direction(seed=1)
    assert "unknown" in S.clock_stop()
    S.clock_start()
    first = S.clock_stop()
    assert first.startswith("Think time: 0m") and S.clock_stop() == first  # stop is idempotent
    S._render_png = lambda svg, png: False  # no browser in unit tests
    (d / "bad.svg").write_text("not svg")
    assert "failed" in S.file_sketch(str(d / "bad.svg"))  # never raises
    (d / "ok.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>')
    out = S.file_sketch(str(d / "ok.svg"))
    assert len(list(S.SKETCHES.glob("*.svg"))) == 1 and len(list(S.SHARED.glob("*.svg"))) == 1
    assert S.STYLE_LOG.exists()  # the style is logged so the next sketch avoids it


def test_low_rr_gate_and_tp_only_move():
    os.environ.pop("DESK_LIVE", None)
    W["positions"], W["open_orders"], W["status"] = [], [], {}
    assert rejected(cli.cmd_limit, A(px=98.0, stop=96.0, tp=99.0))           # 0.5R: refused
    try:
        cli.cmd_limit(A(px=98.0, stop=96.0, tp=99.0, low_rr="test reason"))  # argued: allowed (dry)
    except SystemExit as e:
        raise AssertionError(f"argued low R:R was refused: {e}")
    # TP-only change cancels only the TP trigger; the stop order is never cancelled
    W["positions"] = [{"coin": "xyz:NVDA", "szi": "0.5", "entryPx": "100", "positionValue": "50", "unrealizedPnl": "0"}]
    W["open_orders"] = [{"coin": "xyz:NVDA", "oid": 1, "orderType": "Stop Market", "isTrigger": True},
                        {"coin": "xyz:NVDA", "oid": 2, "orderType": "Take Profit Market", "isTrigger": True}]
    W["status"] = {1: {"status": "open"}, 2: {"status": "open"}}
    EX.calls.clear()
    stop, tp = K.move_stop("xyz:NVDA", None, 110.0, K.account(), 104.0, 96.0)
    assert (stop, tp) == (96.0, 110.0)
    assert [c for c in EX.calls if c[0] == "cancel"] == [("cancel", "xyz:NVDA", 2)], EX.calls
    bulk = [c for c in EX.calls if c[0] == "bulk"][0]
    assert len(bulk[1]) == 1 and bulk[1][0]["order_type"]["trigger"]["tpsl"] == "tp"
    W["positions"], W["open_orders"], W["status"] = [], [], {}


def test_levels_stop_beyond_liquidity():
    from desk import levels as LV
    # pools: equal lows at 100.0/100.1 (one pool), a second pool 0.3 behind at 99.7, a lone pivot at 103 (noise)
    lp = LV.pools([(100.1, 1), (100.0, 2), (99.7, 3), (103.0, 4)], tol=0.15, lows=True)
    assert [p["touches"] for p in lp] == [1, 2, 1] and lp[1]["edge"] == 100.0
    hp = LV.pools([(108.0, 5)], tol=0.15, lows=False)
    prof = {"hvn": [{"lo": 99.9, "hi": 100.8, "peak": 100.3, "share": 0.4}]}
    s = LV.stop_beyond("long", 104.0, 1.0, lp, hp, prof)
    assert abs(s["obvious"] - 99.95) < 1e-9          # the crowd's stop: just under the equal lows
    assert s["zone_edge"] == 99.7 and abs(s["stop"] - 99.4) < 1e-9, s  # past node + second pool + 0.3 ATR
    sh = LV.stop_beyond("short", 104.0, 1.0, lp, hp, prof)
    assert abs(sh["stop"] - 108.3) < 1e-9, sh
    none = LV.stop_beyond("short", 110.0, 1.0, lp, hp, prof)
    assert none["obvious"] is None and none["stop"] > 111.5
    z = LV.size_at(100.0, 104.0, s["stop"], 3.0)
    assert abs(z["size"] * (abs(104 - s["stop"]) + 104 * 0.0018 + s["stop"] * 0.002) - 3.0) < 1e-9
    cs, t = [], 0  # report runs end to end on synthetic bars
    for p in [103, 101, 100, 102, 104, 101.5, 100.05, 102, 103, 100.2, 99.6, 101, 103, 104, 105, 104] * 4:
        cs.append({"t": t, "o": p, "h": p + 0.4, "l": p - 0.4, "c": p, "v": 50 if p <= 101.5 else 10})
        t += 900_000
    out = LV.report("xyz:TEST", 104.0, 1.0, cs, cs, cs, "long", None, 110.0, 100.0)
    assert "BEYOND-LIQUIDITY" in out and "R:R" in out and "POC" in out

if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            EX.calls.clear()
            fn()
            print("ok", name)
    print("all unit tests passed")
