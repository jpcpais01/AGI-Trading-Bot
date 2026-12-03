import json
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
        W["status"].setdefault(oid, {"orig": 0, "rem": 0})["status"] = "canceled"
        W["open_orders"] = [o for o in W["open_orders"] if o["oid"] != oid]
        return {"status": "ok"}

    def market_close(self, c, slippage=0.01):
        self.calls.append(("close", c))
        if not W.get("stuck"):  # a thin book can leave a residual: W["stuck"] simulates it
            W["positions"] = [p for p in W["positions"] if p["coin"] != c]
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
    if t == "l2Book":
        if body["coin"] in W.get("l2", {}):
            return {"levels": W["l2"][body["coin"]]}
        mid = (W["bid"] + W["ask"]) / 2  # matches the 2 bp spread K.book reports
        deep = [{"px": str(mid * 0.9999), "sz": "1e6"}], [{"px": str(mid * 1.0001), "sz": "1e6"}]
        return {"levels": list(deep)}
    if t == "clearinghouseState":
        return {"assetPositions": [{"position": p} for p in W["positions"]]}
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
                    oid=None, all=False, reason="test", low_rr="", noise_ok="")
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
    stop = [{"coin": "xyz:MU", "reduceOnly": True, "isTrigger": True, "orderType": "Stop Market", "oid": 1, "sz": "0.5"}]
    assert watch.book_events(pos, stop, {}) == []
    # a partial fill: the only stop is the resting parent's attached child, which is not live yet -> NAKED
    parent = {"coin": "xyz:MU", "reduceOnly": False, "isTrigger": False, "oid": 9, "children": [dict(stop[0], oid=10)]}
    assert [e["key"] for e in watch.book_events(pos, [parent, dict(stop[0], oid=10)], {})] == ["naked:xyz:MU"]
    # a stop smaller than the position -> NAKED
    assert [e["key"] for e in watch.book_events(pos, [dict(stop[0], sz="0.2")], {})] == ["naked:xyz:MU"]
    # R alerts against the resting stop
    p = {"xyz:MU": {"szi": "0.5", "entryPx": "100"}}
    st = [dict(stop[0], triggerPx="96")]
    assert watch.r_events(p, st, {"xyz:MU": "97.5"})[0]["key"] == "rdanger:xyz:MU"      # -0.625R
    assert watch.r_events(p, st, {"xyz:MU": "99"}) == []                               # -0.25R: noise
    assert watch.r_events(p, st, {"xyz:MU": "104.5"})[0]["key"] == "rtrail:xyz:MU:1"   # +1.1R
    assert watch.r_events(p, [dict(stop[0], triggerPx="101")], {"xyz:MU": "90"}) == []  # stop past breakeven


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
    S.STYLE_LOG, S.DIRECTION = S.SKETCHES / "styles.jsonl", d / "direction.json"
    assert "MEDIUM:" in S.art_direction(seed=1)
    assert "unknown" in S.clock_stop()
    S.clock_start()
    first = S.clock_stop()
    assert first.startswith("Think time: 0m") and S.clock_stop() == first  # stop is idempotent
    one = S.art_direction()
    assert one == S.art_direction()  # same direction for the whole session, however often it is asked
    S._render_png = lambda svg, out: Path(out).write_bytes(b"img") or True  # no browser in unit tests
    (d / "bad.svg").write_text("not svg")
    assert "failed" in S.file_sketch(str(d / "bad.svg"))  # never raises
    (d / "ok.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>')
    out = S.file_sketch(str(d / "ok.svg"), title="T", caption="C", medium="M")
    assert "Caption: T — C" in out
    assert len(list(S.SKETCHES.glob("*.svg"))) == 1 and not list(S.SKETCHES.glob("*.jpg"))  # no images in git
    assert len(list(S.SHARED.glob("*.jpg"))) == 1 and len(list(S.SHARED.glob("*.svg"))) == 1
    row = json.loads(S.STYLE_LOG.read_text().splitlines()[-1])
    assert row["medium"] == "M" and row["caption"] == "C"  # logs what was actually painted
    assert (S.SHARED / "styles.jsonl").exists()  # shared log: the next session sees it at once
    assert S.art_direction() != one  # filing clears the session's direction


def test_session_lock():
    import tempfile
    from pathlib import Path
    from desk import session as S
    keep = S.CLOCK, S.SHARED
    try:
        d = Path(tempfile.mkdtemp())
        S.SHARED = d / "desk-sketches"  # the lock sits next to it, in the (here: fake) project files
        S.CLOCK = d / "a.json"  # session A's container
        assert "lock held until" in S.clock_start() and S._read_lock()["token"] == S._my_token()
        assert not S.clock_start().startswith("LOCKED")  # A re-running its own start is fine
        S.CLOCK = d / "b.json"  # session B starts while A runs
        assert S.clock_start().startswith("LOCKED") and S.clock_stop().startswith("Think time")  # clock still runs
        assert "no session lock of ours" in S.clock_done()  # B can't release A's lock
        S.CLOCK = d / "a.json"
        assert S.clock_done() == "session lock released"
        S.CLOCK = d / "b.json"
        assert not S.clock_start().startswith("LOCKED")  # free again: B takes it
        held = S._read_lock()
        held["until_ts"] = time.time() - 1  # B crashed and its lock expired
        S._lock_path().write_text(json.dumps(held))
        S.CLOCK = d / "c.json"
        assert not S.clock_start().startswith("LOCKED")
        S._lock_path().write_text("garbage")  # a broken lock file never blocks
        S.CLOCK = d / "e.json"
        assert not S.clock_start().startswith("LOCKED")
        S.SHARED, S.CLOCK = Path("/nonexistent-desk-test/desk-sketches"), d / "f.json"
        assert "no session lock" in S.clock_start()  # CI / laptop: no project files, no lock
    finally:
        S.CLOCK, S.SHARED = keep


def test_painter_deadline_and_lock_heartbeat():
    import tempfile
    from pathlib import Path
    from desk import session as S
    names = ("CLOCK", "SHARED", "SKETCHES", "STYLE_LOG", "DIRECTION", "PAINTER_BUDGET_MIN", "_render_png",
             "_preview_render")
    keep = {n: getattr(S, n) for n in names}
    try:
        d = Path(tempfile.mkdtemp())
        S.CLOCK, S.SHARED, S.SKETCHES = d / "clock.json", d / "desk-sketches", d / "sketches"
        S.STYLE_LOG, S.DIRECTION = S.SKETCHES / "styles.jsonl", d / "direction.json"
        S._render_png = lambda svg, out: Path(out).write_bytes(b"img") or True  # no browser in unit tests
        S._preview_render = lambda src: "Preview: rendered"
        S.clock_start()
        lock = S._read_lock()
        lock["until_ts"] = time.time() + 60  # the session is about to outlive its lock
        S._lock_path().write_text(json.dumps(lock))
        S.clock_stop()  # the decision stretches the lock over acting + painting + posting
        assert S._read_lock()["until_ts"] > time.time() + (S.PAINTER_BUDGET_MIN + 9) * 60
        S.PAINTER_BUDGET_MIN = 0.03  # ~2 s
        svg = d / "w.svg"
        assert "DEADLINE:" in S.art_direction() and "left" in S.sketch_time()
        assert S.sketch_wait(str(svg), poll=0.1).startswith("Sketch: none")  # nothing on disk by the deadline
        assert "TIME UP" in S.sketch_time()
        S.DIRECTION.unlink()  # next painting: the painter previews a good draft, then breaks the file
        S.art_direction()
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="5" height="5"/></svg>')
        assert "min left" in S.preview(str(svg)) and S._good(str(svg)).exists()
        svg.write_text("<svg half-written")
        svg.with_suffix(".json").write_text(json.dumps({"title": "T", "caption": "C", "medium": "M"}))
        out = S.sketch_wait(str(svg), poll=0.1)
        assert "cut off" in out and "Caption: T — C" in out  # filed at the deadline, with the label file
        filed = sorted(S.SKETCHES.glob("*.svg"))[-1].read_text()
        assert "<rect" in filed  # the last good draft, not the broken one
        S.art_direction()  # a third painting that finishes early: no waiting
        svg.with_suffix(".json").write_text(json.dumps({"title": "T2", "caption": "C2", "medium": "M2", "done": True}))
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>')
        t0 = time.time()
        out = S.sketch_wait(str(svg), poll=0.1)
        assert out.startswith("Painter finished in time.") and time.time() - t0 < 1 and "T2" in out
    finally:
        for n, x in keep.items():
            setattr(S, n, x)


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
    # Dec 3 XYZ100: the chain stops 1 ATR past the defended zone (27,035) and the buffered stop (26,978) sat
    # 23 pts in front of the 26,955x5 equal lows; the stop must move past that pool
    xl = [{"edge": e, "touches": n} for e, n in
          [(27514, 1), (27378, 5), (27319, 1), (27192, 6), (27090, 4), (27035, 3), (26955, 5)]]
    xprof = {"hvn": [{"lo": 27173.3, "hi": 27496.7, "peak": 27445.2, "share": 0.51},
                     {"lo": 26967.5, "hi": 27026.3, "peak": 27000.0, "share": 0.07}]}
    xs = LV.stop_beyond("long", 27598.5, 182.6, xl, [], xprof, 1.0)
    assert xs["zone_edge"] == 26955 and abs(xs["stop"] - (26955 - 0.3 * 182.6 - 2.0)) < 1e-6, xs
    assert any("behind the stop" in w for w in xs["why"]), xs["why"]
    assert not [p for p in xl if 0 <= xs["stop"] - p["edge"] <= LV.SWEEP_ATR * 182.6]  # no pool right behind it
    # 20:45 the same day the 27,492-27,514 shelf became a 2-touch pool: the stop walks the whole staircase of pools
    # below it (27,378 / 27,319 / 27,192 / 27,090-27,035 / 26,955) instead of stopping in front of one of them
    xs2 = LV.stop_beyond("long", 27598.5, 182.6, xl + [{"edge": 27492, "touches": 2}], [], xprof, 1.0)
    assert xs2["zone_edge"] == 26955 and abs(xs2["stop"] - xs["stop"]) < 1e-6, xs2
    z = LV.size_at(100.0, 104.0, s["stop"], 3.0)
    assert abs(z["size"] * K.per_unit_loss(104.0, s["stop"]) - 3.0) < 1e-9
    # ATR never shrinks below the window's average (the quiet overnight book must not tighten buffers)
    quiet = [{"h": 100 + (2 if i < 40 else 0.2), "l": 100, "c": 100} for i in range(60)]
    assert LV.atr(quiet) > 0.2 * 1.5
    cs, t = [], 0  # report runs end to end on synthetic bars
    for p in [103, 101, 100, 102, 104, 101.5, 100.05, 102, 103, 100.2, 99.6, 101, 103, 104, 105, 104] * 4:
        cs.append({"t": t, "o": p, "h": p + 0.4, "l": p - 0.4, "c": p, "v": 50 if p <= 101.5 else 10})
        t += 900_000
    out = LV.report("xyz:TEST", 104.0, 1.0, cs, cs, cs, "long", None, 110.0, 100.0)
    assert "BEYOND-LIQUIDITY" in out and "R:R" in out and "POC" in out

def test_odds():
    from desk import odds
    assert abs(odds.touch(1.0, 1.0) - 0.3173) < 1e-3 and odds.touch(0.0, 1.0) == 1.0
    assert odds.parse_hours("90m") == 1.5 and odds.parse_hours("2d") == 48 and odds.parse_hours("1w") == 168
    for bad in ("", "soon", "2 days"):
        try:
            odds.parse_hours(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    v = {"sd_h": 0.01, "sd_d": 0.07}           # SKHX-like: 1h sd 1%, daily sd 7%
    o = odds.assess(1018.3, 989.0, None, 48, v)  # the stop that was run on Dec 3
    assert o["p_stop"] > 0.7, o
    o = odds.assess(100, 95, 110, 24, v, 0.001)
    assert abs(o["p_first"] - 1 / 3) < 1e-9 and abs(o["breakeven"] - 0.051 / 0.15) < 1e-9


def test_noise_gate_leverage_funding():
    os.environ.pop("DESK_LIVE", None)
    W.update(positions=[], open_orders=[], status={}, bid=99.9, ask=100.1)
    t0 = NOW - 300 * 3_600_000
    W["candles"] = [{"t": t0 + i * 3_600_000, "o": 100, "h": 101, "l": 99, "c": 100 * (1.03 if i % 2 else 1.0),
                     "v": 1} for i in range(300)]  # ~3% per bar: very noisy
    assert rejected(cli.cmd_open, A(stop=98.0, tp=104.0, horizon="2d"))                    # noise takes the stop
    try:
        cli.cmd_open(A(stop=98.0, tp=104.0, horizon="2d", noise_ok="test: event scalp"))  # argued: allowed
    except SystemExit as e:
        raise AssertionError(f"argued noise stop refused: {e}")
    assert rejected(cli.cmd_open, A(stop=98.0, tp=104.0, horizon="9d", noise_ok="x"))     # past the 7d mandate
    assert rejected(cli.cmd_open, A(stop=98.0, tp=104.0, horizon="soon", noise_ok="x"))   # unparseable
    W["candles"] = []
    acct = K.Account(100.0, [], [], False)
    wide = K.plan_trade("NVDA", "long", 85.0, 130.0, 3.0, 5, None, acct, {}, horizon_h=24)  # 15% stop
    assert wide.leverage < 5 and K.liq_distance(wide.leverage, 10) >= 2 * 0.15 - 1e-9, wide.leverage
    tight = K.plan_trade("NVDA", "long", 98.0, 104.0, 3.0, 5, None, acct, {}, horizon_h=24)
    assert tight.leverage == 5
    real = K.markets
    K.markets = lambda: {"xyz:NVDA": {"dayNtlVlm": "5e7", "maxLeverage": 10, "szDecimals": 3, "funding": "0.0005"}}
    try:  # longs pay 5 bp/h: 48h = 2.4% of notional, counted as risk -> much smaller size
        paying = K.plan_trade("NVDA", "long", 98.0, 104.0, 3.0, 5, None, acct, {}, horizon_h=48)
        assert paying.size < tight.size * 0.6 and paying.funding_cost > 0 and paying.risk_usd <= 3.0 + 1e-9
        shorting = K.plan_trade("NVDA", "short", 102.0, 96.0, 3.0, 5, None, acct, {}, horizon_h=48)
        assert shorting.funding_cost == 0  # shorts are paid
    finally:
        K.markets = real


def test_stops_never_lifted():
    os.environ["DESK_LIVE"] = "1"
    try:
        W.update(bid=99.9, ask=100.1, status={})
        W["positions"] = [{"coin": "xyz:NVDA", "szi": "0.5", "entryPx": "100", "positionValue": "50", "unrealizedPnl": "0"}]
        sl = {"coin": "xyz:NVDA", "oid": 1, "orderType": "Stop Market", "isTrigger": True, "reduceOnly": True, "sz": "0.5"}
        W["open_orders"] = [sl]
        W["status"] = {1: {"status": "open"}}
        assert K.has_stop(W["open_orders"], "xyz:NVDA", 0.5) and not K.has_stop(W["open_orders"], "xyz:NVDA", 0.8)
        # a resting entry's child stop is listed top-level but protects nothing yet
        parent = {"coin": "xyz:MU", "oid": 7, "isTrigger": False, "reduceOnly": False, "children": [dict(sl, coin="xyz:MU", oid=8)]}
        assert not K.has_stop([parent, dict(sl, coin="xyz:MU", oid=8)], "xyz:MU", 0.1)
        # widening the stop past the 5% cap is refused (0.5 x 100 = $50 notional; a stop at 80 loses $10 = 10%)
        try:
            K.move_stop("xyz:NVDA", 80.0, None, K.account(), None, 96.0)
            raise AssertionError("widened stop past the risk cap")
        except K.RiskError:
            pass
        # a normal move: the new stop is placed BEFORE the old one is cancelled
        EX.calls.clear()
        K.move_stop("xyz:NVDA", 97.0, None, K.account(), None, 96.0)
        kinds = [c[0] for c in EX.calls]
        assert kinds.index("bulk") < kinds.index("cancel") and ("cancel", "xyz:NVDA", 1) in EX.calls, EX.calls
        # a close that leaves a residual keeps the stop and says so
        W["open_orders"], W["stuck"] = [sl], True
        EX.calls.clear()
        try:
            K.close("xyz:NVDA")
            raise AssertionError("residual close passed silently")
        except RuntimeError:
            pass
        assert not [c for c in EX.calls if c[0] == "cancel"], EX.calls
        W["stuck"] = False
        K.close("xyz:NVDA")
        assert ("cancel", "xyz:NVDA", 1) in EX.calls and not W["positions"]
    finally:
        os.environ.pop("DESK_LIVE", None)
        W.update(positions=[], open_orders=[], status={})


def test_partial_fill_gets_protected():
    """A partly filled limit entry: its child stop is listed but not live. ensure_stops cancels the unfilled rest,
    journals the filled part as an open trade, and places a position stop."""
    os.environ["DESK_LIVE"] = "1"
    try:
        K.write_trades([{"id": 1, "mode": "live", "status": "pending", "coin": "xyz:MU", "side": "long", "oid": 50,
                         "limit": 98.0, "size": 1.0, "entry": 98.0, "stop": 95.0, "tp": 104.0, "placed_ms": NOW,
                         "expires_ms": NOW + 3_600_000, "notional": 98.0, "thesis": "t", "horizon": "1d"}])
        child = {"coin": "xyz:MU", "oid": 51, "orderType": "Stop Market", "isTrigger": True, "reduceOnly": True, "sz": "1.0"}
        W["open_orders"] = [{"coin": "xyz:MU", "oid": 50, "isTrigger": False, "reduceOnly": False, "children": [child]}, child]
        W["positions"] = [{"coin": "xyz:MU", "szi": "0.4", "entryPx": "98", "positionValue": "39.2", "unrealizedPnl": "0"}]
        W["status"] = {50: {"orig": 1.0, "rem": 0.6, "status": "open"}}
        W["fills"] = [{"oid": 50, "sz": "0.4", "px": "98.0", "time": NOW + 1, "closedPnl": "0", "fee": "0"}]
        W.update(bid=99.9, ask=100.1)
        EX.calls.clear()
        msgs = cli.ensure_stops(K.account())
        assert ("cancel", "xyz:MU", 50) in EX.calls, (msgs, EX.calls)
        r = K.trades()[0]
        assert r["status"] == "open" and abs(r["size"] - 0.4) < 1e-9, r
        bulk = [c for c in EX.calls if c[0] == "bulk"]
        assert bulk and bulk[0][1][0]["sz"] == 0.4 and bulk[0][1][0]["order_type"]["trigger"]["triggerPx"] == 95.0
    finally:
        os.environ.pop("DESK_LIVE", None)
        W.update(positions=[], open_orders=[], status={}, fills=[])
        K.write_trades([])


def test_time_stops():
    K.write_trades([{"id": 1, "mode": "dry", "status": "open", "coin": "xyz:NVDA", "side": "long", "entry": 100.0,
                     "size": 0.1, "stop": 96.0, "tp": None, "opened_ms": NOW - 30 * 3_600_000, "horizon": "1d",
                     "thesis": "t"},
                    {"id": 2, "mode": "dry", "status": "open", "coin": "xyz:MU", "side": "long", "entry": 100.0,
                     "size": 0.1, "stop": 96.0, "tp": None, "opened_ms": NOW - 8 * 86_400_000, "horizon": "2d",
                     "thesis": "t"}])
    msgs = cli.time_stops(K.Account(100.0, [], [], True))
    assert any(m.startswith("HORIZON: xyz:NVDA") for m in msgs) and any(m.startswith("TIME STOP") for m in msgs), msgs
    assert next(r for r in K.trades() if r["coin"] == "xyz:MU")["status"] == "closed"
    K.write_trades([])


def test_breadth_book_and_same_bet():
    from desk import book as B, scout as S
    assert K.CLUSTER_OF["NVDA"] == "semis/memory" and "ANT" not in K.ALLOWED and "GOLD" not in K.ALLOWED
    a = {i: 0.01 * ((i * 7) % 5 - 2) for i in range(100)}
    b2 = {i: 2 * v for i, v in a.items()}
    beta, corr = S.beta_corr(b2, a)
    assert abs(beta - 2) < 1e-9 and abs(corr - 1) < 1e-9
    # book: one open NVDA long with 4% at its live stop; a new MU long (same cluster) at 3% -> 7% in one bet
    acct = K.Account(100.0, [{"coin": "xyz:NVDA", "szi": "1", "positionValue": "100"}],
                     [{"coin": "xyz:NVDA", "oid": 1, "orderType": "Stop Market", "isTrigger": True, "reduceOnly": True,
                       "sz": "1", "triggerPx": "96.2"}], False)
    rets = {"xyz:NVDA": a, "xyz:MU": b2, "xyz:TSLA": {i: -v for i, v in a.items()}, K.BENCH: a}
    v = B.view(acct, [], {"coin": "xyz:MU", "sign": 1, "notional": 50, "risk": 3.0}, rets)
    assert 3.9 < v["by_cluster"]["semis/memory"] - 3.0 < 4.1, v["by_cluster"]
    assert B.same_bet_risk(v, "xyz:MU") > 5.0
    # short MU against long NVDA (they move together): a pair, i.e. a hedge, not more of the same bet
    v = B.view(acct, [], {"coin": "xyz:MU", "sign": -1, "notional": 50, "risk": 3.0}, rets)
    assert B.same_bet_risk(v, "xyz:MU") == 3.0 and abs(v["beta_x"] - (1.0 - 1.0)) < 1e-9, v["beta_x"]
    # short TSLA, which moves AGAINST the NVDA long: economically the same long bet twice
    v = B.view(acct, [], {"coin": "xyz:TSLA", "sign": -1, "notional": 50, "risk": 3.0}, rets)
    assert B.same_bet_risk(v, "xyz:TSLA") > 5.0 and abs(v["beta_x"] - 1.5) < 1e-9


def test_clock_lap():
    from desk import session as S
    d = Path(tempfile.mkdtemp())
    S.CLOCK = d / "c.json"
    S.CLOCK.write_text('{"start": %f}' % (time.time() - 21 * 60))
    assert "WRAP UP" in S.clock_lap("QUICK") and "GO" in S.clock_lap("DEEP")
    S.CLOCK.write_text('{"start": %f}' % (time.time() - 41 * 60))
    assert "STOP" in S.clock_lap("DEEP")


def test_book_cap_and_ladder():
    os.environ.pop("DESK_LIVE", None)
    W.update(positions=[], open_orders=[], status={}, bid=99.9, ask=100.1, candles=[])
    st = {"start_equity": 100.0}
    acct = K.Account(100.0, [], [], False)
    full = K.plan_trade("NVDA", "long", 96.0, 110.0, 5.0, 5, None, acct, st, horizon_h=24)
    assert full.risk_pct > 4.9
    # 4 resting entries at 1.5% each (6%) + a new 3% trade = 9% > the 8% book cap
    pend = [{"coin": f"xyz:X{i}", "notional": 10, "risk_usd": 1.5} for i in range(4)]
    try:
        K.plan_trade("NVDA", "long", 96.0, 110.0, 3.0, 5, None, acct, st, pending=pend, horizon_h=24)
        raise AssertionError("book cap not enforced")
    except K.RiskError as e:
        assert "Book cap" in str(e), e
    # a position with no live stop counts as a full 5% at risk
    naked = K.Account(100.0, [{"coin": "xyz:MU", "szi": "1", "positionValue": "50"}], [], False)
    assert K.book_risk_usd(naked, []) == 5.0
    # ladder: -16% from a peak of 120 halves risk; -26% allows core index trades only
    hurt = K.Account(100.8, [], [], False)
    half = K.plan_trade("NVDA", "long", 96.0, 110.0, 5.0, 5, None, hurt, {"start_equity": 100.0, "peak_equity": 120.0},
                        horizon_h=24)
    assert 2.4 < half.risk_pct <= 2.5 + 1e-9, half.risk_pct
    deep = K.Account(88.0, [], [], False)
    try:
        K.plan_trade("NVDA", "long", 96.0, 110.0, 3.0, 5, None, deep, {"start_equity": 100.0, "peak_equity": 120.0},
                     horizon_h=24)
        raise AssertionError("core-only not enforced")
    except K.RiskError as e:
        assert "core" in str(e)


def test_liquidity_sanity_and_sectors():
    acct, st = K.Account(100.0, [], [], False), {"start_equity": 100.0}
    mk = K.markets
    K.markets = lambda: dict(mk(), **{"xyz:XLE": {"dayNtlVlm": "6e5", "maxLeverage": 10, "szDecimals": 3},
                                      "xyz:BX": {"dayNtlVlm": "1.5e5", "maxLeverage": 10, "szDecimals": 3}})
    try:
        mid = (W["bid"] + W["ask"]) / 2
        bid, ask = mid * 0.9999, mid * 1.0001

        def lv(*rows):
            return {"px": str(rows[0]), "sz": str(rows[1])}
        # thin but tight: $1,000 quoted at the touch, more 20 bp away -> tradable, slippage budgeted, $ risk unchanged
        W.setdefault("l2", {})["xyz:XLE"] = [[lv(bid, 10), lv(bid * 0.998, 100)], [lv(ask, 10), lv(ask * 1.002, 100)]]
        p = K.plan_trade("XLE", "long", 96.0, 110.0, 3.0, 5, None, acct, st, horizon_h=24)
        assert p.liq["stop_slip"] >= K.STOP_SLIPPAGE and p.risk_usd <= 3.0 + 1e-9
        # a wide book is refused, whatever the volume
        W["l2"]["xyz:XLE"] = [[lv(bid * 0.998, 1000)], [lv(ask * 1.002, 1000)]]
        try:
            K.plan_trade("XLE", "long", 96.0, 110.0, 3.0, 5, None, acct, st, horizon_h=24)
            raise AssertionError("wide spread not refused")
        except K.RiskError as e:
            assert "spread" in str(e), e
        # below the activity floor: refused
        try:
            K.plan_trade("BX", "long", 96.0, 110.0, 3.0, 5, None, acct, st, horizon_h=24)
            raise AssertionError("activity floor not enforced")
        except K.RiskError as e:
            assert "volume" in str(e), e
        # a tight top but nothing behind it: walking the book costs too much -> refused
        W["l2"]["xyz:XLE"] = [[lv(bid, 0.5), lv(bid * 0.99, 1000)], [lv(ask, 0.5), lv(ask * 1.01, 1000)]]
        try:
            K.plan_trade("XLE", "long", 96.0, 110.0, 3.0, 5, None, acct, st, horizon_h=24)
            raise AssertionError("thin book not refused")
        except K.RiskError as e:
            assert "too thin" in str(e) or "minimum" in str(e), e
        assert K.CLUSTER_OF["MRNA"] == "healthcare" and K.CLUSTER_OF["BX"] == "financials"
        assert "ANT" not in K.ALLOWED and "GOLD" not in K.ALLOWED
    finally:
        K.markets = mk
        W.pop("l2", None)


def test_brief_arithmetic():
    from desk import brief as Br
    bars = [{"t": 1767225600 + i * 86400, "c": 100 + i, "h": 101 + i, "l": 99 + i, "v": 10} for i in range(260)]
    s = Br.stats(bars)
    assert abs(s["d1"] - (359 / 358 - 1) * 100) < 1e-9 and s["hi52"] == 360 and s["lo52"] == 99
    assert s["ma50"] > 0 and s["ma200"] > 0 and 0.99 < s["rng"] <= 1
    assert Br.pct_rank([1, 2, 3, 4], 3) == 75
    # a calm, rising tape reads as greed; a crash with VIX in backwardation reads as fear
    geo = [dict(b, c=100 * 1.003 ** i * (1 + 0.01 * (i % 3))) for i, b in enumerate(bars)]
    up = {"^GSPC": Br.stats(geo), "^VIX": {"closes": [30 - i * 0.05 for i in range(260)]},
          "^VIX3M": {"closes": [31 - i * 0.03 for i in range(260)]}}
    down = {"^GSPC": Br.stats([dict(b, c=400 - b["c"]) for b in bars]),
            "^VIX": {"closes": [15 + i * 0.1 for i in range(260)]}, "^VIX3M": {"closes": [20 + i * 0.05 for i in range(260)]}}
    score = lambda d: float(Br.fear_greed(d, [])[0].split()[1].split("/")[0])  # noqa: E731
    assert score(up) > 70 > 30 > score(down), (score(up), score(down))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            EX.calls.clear()
            fn()
            print("ok", name)
    print("all unit tests passed")
