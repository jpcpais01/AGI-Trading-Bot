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
        W.setdefault("lev", {})[c] = lev
        return {"status": "ok"}

    def update_isolated_margin(self, amount, c):
        self.calls.append(("margin", amount, c))
        pos = next(p for p in W["positions"] if p["coin"] == c)
        pos["leverage"]["rawUsd"] = str(float(pos["leverage"].get("rawUsd") or 0) + amount)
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

    def order(self, c, is_buy, sz, limit_px, order_type, reduce_only=False):
        """IOC fill at the touch; the position follows (adds and trims)."""
        self.calls.append(("order", c, is_buy, sz, reduce_only))
        px = W["ask"] if is_buy else W["bid"]
        pos = next((p for p in W["positions"] if p["coin"] == c), None)
        delta = sz if is_buy else -sz
        if pos:
            new = round(float(pos["szi"]) + delta, 8)
            pos.update(szi=str(new), positionValue=str(abs(new) * px))
        elif not reduce_only:
            lv = W.get("lev", {}).get(c, 5)
            W["positions"].append({"coin": c, "szi": str(delta), "entryPx": str(px), "positionValue": str(sz * px),
                                   "unrealizedPnl": "0", "leverage": {"value": lv, "type": "isolated",
                                                                      "rawUsd": str(-sz * px + sz * px / lv)}})
        return {"status": "ok", "response": {"type": "order", "data": {"statuses": [
            {"filled": {"totalSz": str(sz), "avgPx": str(px), "oid": 4242}}]}}}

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
    if t == "userNonFundingLedgerUpdates" and "ledger" in W:
        return [x for x in W["ledger"] if x["time"] >= body["startTime"]]
    if t == "portfolio" and "pf" in W:
        return [["day", {"accountValueHistory": W["pf"]}]]
    if t == "fundingHistory":
        return W.get("funding_hist", [])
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
from desk import brief as _brief  # noqa: E402
_brief.daily_cached = lambda *a, **k: []  # never reach Yahoo from the tests


class A:  # argparse stand-in
    def __init__(self, **kw):
        base = dict(coin="NVDA", side="long", px=98.0, stop=96.0, tp=104.0, expires="6h", risk_pct=1.0, lev=2,
                    notional=None, thesis="t", invalidation="", horizon="3w", trigger="manual", journal_dry=False,
                    oid=None, all=False, reason="test", low_rr="", noise_ok="", role="theme")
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
        assert ("lev", 2, "xyz:NVDA", False) in EX.calls  # isolated, 2x by default (the book's cap is 1.3x of NAV)
        r = K.trades()[-1]
        assert r["status"] == "pending" and r["oid"] == 777 and r["mode"] == "live"
        W["status"][777] = {"orig": r["size"], "rem": r["size"], "status": "open"}
        # risk: real risk at the stop within cap; pending counts toward caps
        assert r["risk_pct"] <= 1.0 + 1e-9
        assert rejected(cli.cmd_limit, A())                      # same coin already pending
        assert rejected(cli.cmd_open, A())                       # market entry on a coin with a resting entry
        cli.cmd_limit(A(coin="MU", px=90.0, stop=88.0, tp=95.0, risk_pct=1, notional=100))
        rows = K.trades()
        rows[-1]["oid"] = 778
        K.write_trades(rows)
        W["status"][778] = {"orig": rows[-1]["size"], "rem": rows[-1]["size"], "status": "open"}
        W["positions"] = [{"coin": f"xyz:{c}", "szi": "0.1", "positionValue": "10"} for c in ("AMD", "TSM", "AVGO", "QCOM")]
        W["open_orders"] = [{"coin": f"xyz:{c}", "reduceOnly": True, "isTrigger": True, "orderType": "Stop Market",
                             "oid": 5 + i} for i, c in enumerate(("AMD", "TSM", "AVGO", "QCOM"))]
        assert rejected(cli.cmd_limit, A(coin="SMH"))            # 4 positions + 2 pending = the 6 cap (SMH not mocked)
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
    assert watch.r_events(p, st, {"xyz:MU": "104.5"}) == []  # +1.1R: gains wake nobody, the daily review trails
    assert watch.r_events(p, [dict(stop[0], triggerPx="101")], {"xyz:MU": "90"}) == []  # stop past breakeven
    # paused or locked desk (journal state fetched by the workflow): book events only
    d = Path(tempfile.mkdtemp())
    keep = watch.DESK_STATE
    try:
        watch.DESK_STATE = d / "none.json"
        assert watch.desk_hold() is None                       # no state file: watch normally
        watch.DESK_STATE.write_text(json.dumps({"paused": {"since": "2026-12-03T22:13:38Z", "reason": "rebuild"}}))
        assert watch.desk_hold().startswith("PAUSED")
        watch.DESK_STATE.write_text(json.dumps({"killed": "2026-12-03T22:13:38Z"}))
        assert watch.desk_hold().startswith("LOCKED")
        watch.DESK_STATE.write_text("garbage")
        assert watch.desk_hold() is None                       # a broken file never silences the watcher
    finally:
        watch.DESK_STATE = keep
    from datetime import datetime
    from zoneinfo import ZoneInfo
    ny = lambda *a: datetime(*a, tzinfo=ZoneInfo("America/New_York")).timestamp()  # noqa: E731
    # market moves wait while the daily council sits (weekdays 12:40-13:50 New York time)
    assert watch.in_council_window(ny(2026, 12, 7, 12, 45)) and watch.in_council_window(ny(2026, 12, 7, 13, 45))
    assert not watch.in_council_window(ny(2026, 12, 7, 12, 30)) and not watch.in_council_window(ny(2026, 12, 7, 13, 55))
    assert not watch.in_council_window(ny(2026, 12, 7, 10, 0))                      # the rest of the day: alerts fire
    assert not watch.in_council_window(ny(2026, 12, 6, 12, 50))                     # Sunday: no council
    # -0.6R wakes the desk for its own holdings only: João's manual positions are his
    keep = watch.DESK_TRADES
    try:
        watch.DESK_TRADES = d / "trades.jsonl"
        watch.DESK_TRADES.write_text(json.dumps({"coin": "xyz:NVDA", "status": "open", "role": "theme"}) + "\n"
                                     + json.dumps({"coin": "xyz:MU", "status": "closed", "role": "core"}) + "\n")
        assert watch.desk_coins() == {"xyz:NVDA"}
        assert watch.r_events(p, st, {"xyz:MU": "97.5"}, watch.desk_coins()) == []      # MU is not the desk's
        watch.DESK_TRADES = d / "missing.jsonl"
        assert watch.desk_coins() is None
        assert watch.r_events(p, st, {"xyz:MU": "97.5"}, watch.desk_coins())            # no file: every holding alerts
    finally:
        watch.DESK_TRADES = keep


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
    S.SKETCH_SRC = str(d / "painter.svg")  # never the repo root's .desk_sketch.* (a live painter may be using them)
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
    assert row["direction_medium"] in (*S.MEDIA, S.WILDCARD)  # ... and the pool's pick, so its family is skipped
    assert (S.SHARED / "styles.jsonl").exists()  # shared log: the next session sees it at once
    assert S.art_direction() != one  # filing clears the session's direction
    # the painter words its medium its own way: a repeat of the family still counts as used
    assert S._same_medium("Japanese ukiyo-e woodblock print (Hokusai-like waves, flat colour)",
                          "Ukiyo-e musha-e woodblock print (Kuniyoshi warrior-print style) with kirazuri ground")
    assert not S._same_medium("Baroque oil painting with Caravaggio chiaroscuro", "isometric pixel-art diorama")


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
             "_preview_render", "SKETCH_SRC")
    keep = {n: getattr(S, n) for n in names}
    try:
        d = Path(tempfile.mkdtemp())
        S.CLOCK, S.SHARED, S.SKETCHES = d / "clock.json", d / "desk-sketches", d / "sketches"
        S.STYLE_LOG, S.DIRECTION = S.SKETCHES / "styles.jsonl", d / "direction.json"
        S.SKETCH_SRC = str(d / "w.svg")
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
        # 2026-12-04: an earlier session's finished painting (done: true) was filed as today's. A new brief clears
        # the painter's files, and the wait ignores any drawing or done flag older than its brief.
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>')
        svg.with_suffix(".json").write_text(json.dumps({"title": "OLD", "caption": "C", "done": True}))
        S.art_direction()
        assert not svg.exists() and not svg.with_suffix(".json").exists() and not S._good(str(svg)).exists()
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>')
        svg.with_suffix(".json").write_text(json.dumps({"title": "OLD", "caption": "C", "done": True}))
        old = time.time() - 3600
        for f in (svg, svg.with_suffix(".json")):
            os.utime(f, (old, old))
        n = len(list(S.SKETCHES.glob("*.svg")))
        out = S.sketch_wait(str(svg), poll=0.1)
        assert out.startswith("Sketch: none") and "OLD" not in out and len(list(S.SKETCHES.glob("*.svg"))) == n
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
    assert abs(z["size"] * K.per_unit_loss(104.0, s["stop"], slip=K.stop_slippage_floor()) - 3.0) < 1e-9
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
    assert rejected(cli.cmd_open, A(stop=98.0, tp=104.0, horizon="3w"))                    # noise takes the stop
    try:
        cli.cmd_open(A(stop=98.0, tp=104.0, horizon="3w", noise_ok="test: argued"))       # argued: allowed
    except SystemExit as e:
        raise AssertionError(f"argued noise stop refused: {e}")
    assert rejected(cli.cmd_open, A(stop=98.0, tp=104.0, horizon="27w", noise_ok="x"))    # past the 26-week mandate
    assert rejected(cli.cmd_open, A(stop=98.0, tp=104.0, horizon="10d", noise_ok="x"))    # under 2 weeks
    assert rejected(cli.cmd_open, A(stop=98.0, tp=104.0, horizon="soon", noise_ok="x"))   # unparseable
    W["candles"] = []
    acct = K.Account(100.0, [], [], False)
    big = K.Account(1000.0, [], [], False)
    # the stop sets the leverage: the stop sits at most 90% of the way to liquidation (maxLev 10: maintenance 5%)
    wide = K.plan_trade("NVDA", "long", 50.0, None, 3.0, 2, None, big, {}, horizon_h=504, weight=0.08, role="theme")
    assert wide.lev_eff == 1.6 and wide.leverage == 2, (wide.lev_eff, wide.leverage)  # 2x setting + margin added
    assert K.LIQ_STOP_FRAC * K.liq_distance(wide.lev_eff, 10) >= (wide.entry - wide.stop) / wide.entry - 1e-9
    assert abs(wide.margin - wide.notional / 1.6) < 1e-9
    calm = K.plan_trade("NVDA", "long", 70.0, None, 3.0, 2, None, big, {}, horizon_h=504, weight=0.1, role="theme")
    assert calm.lev_eff == 2.0 and calm.leverage == 2  # a 30% stop fits 2x
    try:  # a stop past 90% of the way to liquidation even at 1x: no stop may sit there
        K.plan_trade("NVDA", "long", 8.0, None, 3.0, 2, None, big, {}, horizon_h=504, weight=0.01, role="theme")
        raise AssertionError("a stop beyond liquidation accepted")
    except K.RiskError as e:
        assert "even at 1x" in str(e), e
    tight = K.plan_trade("NVDA", "long", 98.0, 104.0, 3.0, 5, None, acct, {}, horizon_h=504, role="theme")
    assert tight.leverage == 5 and tight.lev_eff == 5
    real = K.markets
    K.markets = lambda: {"xyz:NVDA": {"dayNtlVlm": "5e7", "maxLeverage": 10, "szDecimals": 3, "funding": "0.00002"}}
    try:  # longs pay 0.2 bp/h (0.34%/week): 3 weeks of it is counted as risk -> a smaller size
        paying = K.plan_trade("NVDA", "long", 98.0, 104.0, 3.0, 5, None, acct, {}, horizon_h=504, role="theme")
        assert paying.size < tight.size * 0.85 and paying.funding_cost > 0 and paying.risk_usd <= 3.0 + 1e-9
        # a months-long horizon is charged 4 weeks of funding, not 12: carry is re-judged at every review
        four = K.plan_trade("NVDA", "long", 98.0, 104.0, 3.0, 5, None, acct, {}, horizon_h=4 * 168, role="theme")
        twelve = K.plan_trade("NVDA", "long", 98.0, 104.0, 3.0, 5, None, acct, {}, horizon_h=12 * 168, role="theme")
        assert twelve.size == four.size < paying.size, (twelve.size, four.size, paying.size)
        shorting = K.plan_trade("NVDA", "short", 102.0, 96.0, 3.0, 5, None, acct, {}, horizon_h=504, role="theme")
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
    base = {"mode": "dry", "status": "open", "side": "long", "entry": 100.0, "size": 0.1, "stop": 96.0, "tp": None,
            "thesis": "t", "role": "theme"}
    day = 86_400_000
    K.write_trades([dict(base, id=1, coin="xyz:NVDA", opened_ms=NOW - 22 * day, horizon="3w"),
                    dict(base, id=2, coin="xyz:MU", opened_ms=NOW - 183 * day, horizon="26w"),
                    dict(base, id=3, coin="xyz:AMD", opened_ms=NOW - 9 * day, horizon="8w",
                         review="2026-01-01T00:00:00Z", review_ms=NOW - 1000),
                    dict(base, id=4, coin="xyz:XYZ100", opened_ms=NOW - 190 * day, horizon="26w", role="core")])
    msgs = cli.time_stops(K.Account(100.0, [], [], True))
    assert any(m.startswith("HORIZON: xyz:NVDA") for m in msgs) and any(m.startswith("TIME STOP") for m in msgs), msgs
    assert any(m.startswith("REVIEW DUE: xyz:AMD") for m in msgs), msgs  # 9 days into 8 weeks: held, re-underwritten
    assert any(m.startswith("HORIZON: core xyz:XYZ100") for m in msgs), msgs
    rows = {r["coin"]: r for r in K.trades()}
    assert rows["xyz:MU"]["status"] == "closed" and "26w" in rows["xyz:MU"]["exit_reason"]  # a theme: 26 weeks at most
    assert rows["xyz:AMD"]["status"] == "open" and rows["xyz:NVDA"]["status"] == "open"
    assert rows["xyz:XYZ100"]["status"] == "open"  # the core is the book's beta: flagged, never closed by the clock
    # `desk review` records the re-underwriting: the next review date, a horizon counted from now
    cli.cmd_review(A(coin="AMD", next="1w", horizon="6w", why="thesis intact", thesis="", invalidation=""))
    amd = next(r for r in K.trades() if r["coin"] == "xyz:AMD")
    assert amd["review_ms"] > NOW + 6 * day and amd["horizon"] == "7.3w" and amd["reviews"][0]["why"] == "thesis intact"
    assert not any("xyz:AMD" in m for m in cli.time_stops(K.Account(100.0, [], [], True)))
    assert rejected(cli.cmd_review, A(coin="AMD", next="1w", horizon="26w", why="x", thesis="", invalidation=""))
    assert rejected(cli.cmd_review, A(coin="MU", next="1w", horizon=None, why="x", thesis="", invalidation=""))  # closed
    K.write_trades([])


def test_watcher_ladder():
    """With far stops the drawdown ladder is the guard: the watcher wakes the desk at each line, once."""
    sys.path.insert(0, str(Path(__file__).parent / "watcher"))
    import watch
    assert watch.LADDER == K.LADDER and watch.KILL_DRAWDOWN == K.KILL_DRAWDOWN  # the watcher mirrors the desk
    desk = {"start_equity": 100.0, "units": 100.0, "peak_nav": 1.2}
    st = {}
    assert watch.ladder_level(1.2, 1.2) == 0 and watch.ladder_level(1.01, 1.2) == 1 and watch.ladder_level(0.89, 1.2) == 2
    assert watch.ladder_level(0.6, 1.0) == 3
    assert watch.ladder_event(110.0, desk, st) is None and st == {}            # -8%: nothing
    e = watch.ladder_event(101.0, desk, st)                                    # -15.8% from the 1.2 peak
    assert e and e["key"] == "ladder:1" and "halve every holding" in e["reason"] and st["ladder_lvl"] == 1, e
    assert watch.ladder_event(100.5, desk, st) is None                         # still there: once per line
    assert watch.ladder_event(103.0, desk, st) is None and st["ladder_lvl"] == 1   # -14.2%: inside the 3-pt band
    assert watch.ladder_event(106.0, desk, st) is None and st["ladder_lvl"] == 0   # -11.7%: re-armed
    assert watch.ladder_event(101.0, desk, st)["key"] == "ladder:1"            # a new breach fires again
    assert watch.ladder_event(88.0, desk, st)["key"] == "ladder:2"             # -26.7%: core only
    assert watch.ladder_event(59.0, desk, st)["key"] == "ladder:3"             # NAV 0.59: the kill line
    # a new high in NAV (not yet in the journal) is its own peak: no drawdown
    assert watch.ladder_event(130.0, desk, {}) is None
    # paused: only the kill line wakes the desk; the deeper lines wait for the resume
    paused, st = dict(desk, paused={"since": "x", "reason": "y"}), {}
    assert watch.ladder_event(88.0, paused, st) is None and st == {}
    assert watch.ladder_event(59.0, paused, st)["key"] == "ladder:3"
    # locked (already flat), no units or no equity read: silence
    assert watch.ladder_event(50.0, dict(desk, killed="x"), {}) is None
    assert watch.ladder_event(50.0, {}, {}) is None and watch.ladder_event(None, desk, {}) is None


def test_one_book_manual_positions_and_agenda():
    from desk import book as B, session as S
    os.environ.pop("DESK_LIVE", None)
    W.update(positions=[], open_orders=[], status={}, bid=99.9, ask=100.1, candles=[])
    st = {"start_equity": 100.0}
    # the desk holds MU (core); João holds NVDA by hand (no journal row)
    K.write_trades([{"id": 1, "mode": "live", "status": "open", "coin": "xyz:MU", "side": "long", "entry": 100.0,
                     "size": 0.5, "stop": 94.0, "role": "core", "opened_ms": NOW, "horizon": "3w", "thesis": "t"}])
    pos = [{"coin": "xyz:MU", "szi": "0.5", "entryPx": "100", "positionValue": "50", "unrealizedPnl": "1.5",
            "leverage": {"value": 2, "type": "isolated"}},
           {"coin": "xyz:NVDA", "szi": "0.2", "entryPx": "100", "positionValue": "20", "unrealizedPnl": "0",
            "leverage": {"value": 2, "type": "isolated"}}]
    sl = [{"coin": c, "oid": i, "orderType": "Stop Market", "isTrigger": True, "reduceOnly": True, "sz": sz,
           "triggerPx": px} for i, (c, sz, px) in enumerate((("xyz:MU", "0.5", "94"), ("xyz:NVDA", "0.2", "90")))]
    acct = K.Account(100.0, pos, sl, False)
    for role in ("tactical", None):  # one portfolio: core or theme
        try:
            K.plan_trade("AMD", "long", 90.0, None, 1.0, 2, None, acct, st, horizon_h=504, role=role)
            raise AssertionError(f"role {role} accepted")
        except K.RiskError as e:
            assert "--role must be one of core, theme" in str(e), e
    try:  # João's own position blocks its coin, and the desk says whose it is
        K.plan_trade("NVDA", "long", 90.0, None, 1.0, 2, None, acct, st, horizon_h=504, role="theme")
        raise AssertionError("stacked on a manual position")
    except K.RiskError as e:
        assert "João's own position" in str(e), e
    assert K.desk_coins() == {"xyz:MU": "core"}
    use = K.usage(acct, [])  # manual positions use the account's room too
    assert use["n"] == 2 and abs(use["gross"] - 70) < 1e-9 and abs(use["net"] - 70) < 1e-9 and use["upnl"] == 1.5
    assert 5.0 < use["risk"] < 5.4, use
    line = B.portfolio_line(use, 100.0, [])
    assert "net +0.70x of NAV (UNDER the 1.5-1.7x band" in line and "2/15 slots" in line and "cap 30%" in line, line
    assert "0 ETFs + 2 stocks (aim 2-3 + 6-12" in line and "margin 35% of NAV" in line, line
    assert K.band_state(1.6).startswith("in the") and K.band_state(1.75).startswith("OVER")
    assert K.band_state(1.3).startswith("UNDER")
    try:  # the gross cap: 1.7x of NAV after any add
        K.plan_add("MU", 110.0, acct, st, [], 21 * 24, role="core")
        raise AssertionError("add past 1.7x gross")
    except K.RiskError as e:
        assert "Gross exposure would be 1.80x" in str(e), e
    try:  # ... and after any entry
        K.plan_trade("AMD", "long", 90.0, None, 1.0, 2, None, acct, st, horizon_h=504, weight=1.05, role="theme")
        raise AssertionError("entry past 1.7x gross")
    except K.RiskError as e:
        assert "room 1.00x" in str(e), e
    K.write_trades([])
    # the agenda: one council a day; BUILD from flat; the week's first is DEEP; DONE once it has met today
    from datetime import datetime
    from zoneinfo import ZoneInfo
    ny = lambda *a: datetime(*a, tzinfo=ZoneInfo("America/New_York")).timestamp()  # noqa: E731
    d = Path(tempfile.mkdtemp()) / "decisions.md"
    d.write_text("# Decision log (newest at top)\n")
    assert S.agenda(ny(2026, 12, 4, 12, 40), held=False, path=d).startswith("AGENDA: BUILD")
    assert S.agenda(ny(2026, 12, 4, 22, 0), held=False, path=d).startswith("AGENDA: BUILD")  # João's "run it now"
    assert S.agenda(ny(2026, 12, 4, 12, 40), path=d).startswith("AGENDA: PORTFOLIO DEEP")
    d.write_text("## 2026-12-04 20:10 UTC EVENT — trimmed\n## 2026-12-04 17:50 UTC PORTFOLIO DEEP — held\n")
    assert S.agenda(ny(2026, 12, 4, 15, 40), path=d).startswith("AGENDA: DONE")               # met today
    assert S.agenda(ny(2026, 12, 4, 15, 40), held=False, path=d).startswith("AGENDA: DONE")   # even if flat now
    assert S.agenda(ny(2026, 12, 5, 12, 40), path=d).startswith("AGENDA: PORTFOLIO QUICK")    # Saturday, asked for
    assert S.agenda(ny(2026, 12, 7, 12, 40), path=d).startswith("AGENDA: PORTFOLIO DEEP")     # Monday: the week's first
    d.write_text("## 2026-12-08 15:10 UTC EVENT — cut\n## 2026-12-07 17:50 UTC PORTFOLIO DEEP — held\n")
    assert S.agenda(ny(2026, 12, 8, 12, 40), path=d).startswith("AGENDA: PORTFOLIO QUICK")    # an EVENT is not the day's
    d.write_text("## 2026-12-09 17:45 UTC BUILD — built\n")
    assert S.agenda(ny(2026, 12, 9, 13, 40), path=d).startswith("AGENDA: DONE")               # a BUILD is


def test_breadth_book_and_same_bet():
    from desk import book as B, scout as S
    assert K.CLUSTER_OF["NVDA"] == "semis/memory" and "ANT" not in K.ALLOWED and "GOLD" not in K.ALLOWED
    a = {i: 0.01 * ((i * 7) % 5 - 2) for i in range(100)}
    b2 = {i: 2 * v for i, v in a.items()}
    beta, corr = S.beta_corr(b2, a)
    assert abs(beta - 2) < 1e-9 and abs(corr - 1) < 1e-9
    # the index factor m and a story factor e that has nothing to do with it (zero sample covariance)
    m = {i: 0.01 * (1 if i % 2 else -1) for i in range(120)}
    e = {i: 0.01 * (1 if i % 4 < 2 else -1) for i in range(120)}
    nvda = {i: m[i] + e[i] for i in m}          # beta 1 + the story
    mu = {i: 2 * m[i] + e[i] for i in m}        # beta 2 + the same story
    tsla = {i: m[i] - e[i] for i in m}          # beta 1 + the story, inverted
    amd = {i: 1.5 * m[i] for i in m}            # pure index beta: no story of its own
    rets = {"xyz:NVDA": nvda, "xyz:MU": mu, "xyz:TSLA": tsla, "xyz:AMD": amd, K.BENCH: m}
    raw, res = B.pair_corr({"cash": {}, "perp": rets}, "xyz:NVDA", "xyz:MU")
    assert 0.6 < raw < 1 and abs(res - 1) < 1e-9, (raw, res)
    # book: one open NVDA long with 4% at its live stop; a new MU long (same cluster, same story) at 3% -> 7%
    acct = K.Account(100.0, [{"coin": "xyz:NVDA", "szi": "1", "positionValue": "100"}],
                     [{"coin": "xyz:NVDA", "oid": 1, "orderType": "Stop Market", "isTrigger": True, "reduceOnly": True,
                       "sz": "1", "triggerPx": "96.2"}], False)
    v = B.view(acct, [], {"coin": "xyz:MU", "sign": 1, "notional": 50, "risk": 3.0}, rets)
    assert 3.9 < v["by_cluster"]["semis/memory"] - 3.0 < 4.1, v["by_cluster"]
    assert B.same_bet_risk(v, "xyz:MU") > 5.0
    # short MU against long NVDA (the same story): a pair, i.e. a hedge, not more of the same bet
    v = B.view(acct, [], {"coin": "xyz:MU", "sign": -1, "notional": 50, "risk": 3.0}, rets)
    assert B.same_bet_risk(v, "xyz:MU") == 3.0 and abs(v["beta_x"] - (1.0 - 1.0)) < 1e-9, v["beta_x"]
    # short TSLA, whose own story runs AGAINST NVDA's (another cluster): economically the same long bet twice
    v = B.view(acct, [], {"coin": "xyz:TSLA", "sign": -1, "notional": 50, "risk": 3.0}, rets)
    assert B.same_bet_risk(v, "xyz:TSLA") > 5.0 and abs(v["beta_x"] - 0.5) < 1e-9, v["beta_x"]
    # a long that only moves with the index is not NVDA's bet: raw correlation would have said so (corr ~0.7)
    v = B.view(acct, [], {"coin": "xyz:AMD", "sign": 1, "notional": 50, "risk": 3.0}, rets)
    _, res = B.pair_corr({"cash": {}, "perp": rets}, "xyz:NVDA", "xyz:AMD")
    assert res != res  # no story of its own: nothing to correlate beyond the index
    assert 7.0 < B.same_bet_risk(v, "xyz:AMD") < 7.1  # ... but AMD and NVDA share a cluster: same direction = one bet
    # the core index is the beta dial, never a bet: a core long beside NVDA is not refused as "the same"
    core = K.Account(100.0, [{"coin": K.BENCH, "szi": "0.004", "positionValue": "100"}],
                     [{"coin": K.BENCH, "oid": 2, "orderType": "Stop Market", "isTrigger": True, "reduceOnly": True,
                       "sz": "0.004", "triggerPx": "24000"}], False)
    v = B.view(core, [], {"coin": "xyz:NVDA", "sign": 1, "notional": 50, "risk": 3.0}, rets)
    assert B.same_bet_risk(v, "xyz:NVDA") == 3.0
    v = B.view(acct, [], {"coin": K.BENCH, "sign": 1, "notional": 60, "risk": 0.0, "disaster": True}, rets)
    assert B.same_bet_risk(v, K.BENCH) == 0.0


def test_stop_sets_leverage_disaster_stops_and_margin():
    os.environ.pop("DESK_LIVE", None)
    W.update(positions=[], open_orders=[], status={}, bid=99.9, ask=100.1, candles=[])
    st = {"start_equity": 100.0}
    acct = K.Account(100.0, [], [], False)
    assert K.lev_for_stop(0.30, 10) == 2.0 and K.lev_for_stop(0.55, 10) == 1.5 and K.lev_for_stop(0.85, 10) == 1.0
    assert K.lev_for_stop(0.90, 10) == 0.0 and K.lev_for_stop(0.04, 10, 5) == 5.0
    mk = K.markets
    K.markets = lambda: {**mk(), "xyz:XYZ100": {"dayNtlVlm": "1e9", "maxLeverage": 30, "szDecimals": 4},
                         "xyz:SMH": {"dayNtlVlm": "5e6", "maxLeverage": 20, "szDecimals": 2}}
    try:
        # the core index with its disaster stop: 90% of the way to liquidation at 2x, outside the 5% / 30% caps
        core = K.plan_trade("XYZ100", "long", "liq", None, 3.0, 2, None, acct, st, horizon_h=12 * 168, weight=0.8,
                            role="core")
        d = (core.entry - core.stop) / core.entry
        assert core.disaster and core.stop_kind == "liq" and core.lev_eff == 2.0 and core.kind == "etf"
        assert 0.42 < d < K.LIQ_STOP_FRAC * K.liq_distance(2, 30) and core.risk_pct > 30, (d, core.risk_pct)
        try:  # the core indices together at most 1.0x of NAV
            K.plan_trade("XYZ100", "long", "liq", None, 3.0, 2, None, acct, st, horizon_h=12 * 168, weight=1.05,
                         role="core")
            raise AssertionError("core past 1.0x accepted")
        except K.RiskError as e:
            assert "core indices would hold 1.05x" in str(e), e
        # a sector ETF or a stock with the same 'liq' stop is a thesis stop: the 5% cap applies
        try:
            K.plan_trade("SMH", "long", "liq", None, 3.0, 2, None, acct, st, horizon_h=12 * 168, weight=0.3,
                         role="theme")
            raise AssertionError("a sector ETF's far stop escaped the 5% cap")
        except K.RiskError as e:
            assert "largest weight" in str(e), e
        smh = K.plan_trade("SMH", "long", "liq", None, 3.0, 2, None, acct, st, horizon_h=12 * 168, weight=0.11,
                           role="theme")
        assert not smh.disaster and smh.kind == "etf" and smh.risk_pct <= 5
        # disaster stops are reported, not counted: a live XYZ100 position with its stop near liquidation
        pos = [{"coin": K.BENCH, "szi": "0.003", "entryPx": "26000", "positionValue": "78", "unrealizedPnl": "0",
                "liquidationPx": "13500", "leverage": {"value": 2, "type": "isolated", "rawUsd": "-39"}}]
        stp = [{"coin": K.BENCH, "oid": 9, "orderType": "Stop Market", "isTrigger": True, "reduceOnly": True,
                "sz": "0.003", "triggerPx": "14800"}]
        u = K.usage(K.Account(100.0, pos, stp, False), [])
        assert u["risk"] == 0 and 30 < u["disaster"] < 35 and u["etf"] == 1 and abs(u["margin"] - 39) < 1e-9, u
        assert abs(K.lev_eff_of(pos[0]) - 2.0) < 1e-9
        # a thesis stop on the core (24,000) counts like any other
        stp[0]["triggerPx"] = "24000"
        u = K.usage(K.Account(100.0, pos, stp, False), [])
        assert 5 < u["risk"] < 7 and u["disaster"] == 0, u
    finally:
        K.markets = mk
    # margin: the book's isolated margin <= 95% of NAV (a resting entry at 1x ties up its whole notional)
    pend = [{"coin": "xyz:MU", "notional": 90, "lev_eff": 1.0, "risk_usd": 1.0, "side": "long"}]
    try:
        K.plan_trade("NVDA", "long", 90.0, None, 3.0, 2, None, acct, st, pending=pend, horizon_h=504, weight=0.2,
                     role="theme")
        raise AssertionError("margin cap not enforced")
    except K.RiskError as e:
        assert "Margin" in str(e) and "> 95%" in str(e), e
    # a resting entry fills unwatched: it rests at the whole-number leverage its stop already fits (no top-up later)
    lim = K.plan_trade("NVDA", "long", 50.0, None, 3.0, 2, None, K.Account(1000.0, [], [], False), st, entry_px=99.0,
                       horizon_h=504, weight=0.08, role="theme")
    assert lim.lev_eff == 1.0 and lim.leverage == 1, (lim.lev_eff, lim.leverage)
    # a market entry with a far stop: 2x setting, then margin added to run at the stop's leverage
    os.environ["DESK_LIVE"] = "1"
    try:
        W["positions"], W["open_orders"] = [], []
        p = K.plan_trade("NVDA", "long", 50.0, None, 3.0, 2, None, K.Account(1000.0, [], [], False), st,
                         horizon_h=504, weight=0.08, role="theme")
        EX.calls.clear()
        res = K.execute(p)
        top = [c for c in EX.calls if c[0] == "margin"]
        assert ("lev", 2, "xyz:NVDA", False) in EX.calls and len(top) == 1, EX.calls
        pos = W["positions"][0]
        assert abs(K.lev_eff_of(pos) - 1.6) < 0.01 and res["margin_added"] == top[0][1], (K.lev_eff_of(pos), res)
    finally:
        os.environ.pop("DESK_LIVE", None)
        W["positions"] = []


def test_forecasts_log_and_score():
    from desk import forecast as F
    text = """**Strategist**: FORECAST: XYZ100 8w base +0% p0.6 bear -3% p0.25 bull +2% p0.15 — the core is QQQ
Analyst-2: FORECAST: RKLB 12w base +12% p0.5 bear -25% p0.35 bull +40% p0.15 — the first Neutron launch
Quant: FORECAST: NVDA 8w base 5% p0.5 bear -10% p0.4 — p's add up to 0.9: not logged"""
    got = F.parse(text)
    assert [g["member"] for g in got] == ["Strategist", "Analyst-2"] and abs(got[1]["exp"] - 3.25) < 1e-9, got
    # A Unicode minus (2026-12-04: six Execution trader lines were silently skipped) reads as "-".
    uni = F.parse("Execution trader: FORECAST: TLT 8w base −3.7% p0.50 bear −10.7% p0.25 bull +9.3% p0.25"
                  " — the price-only perp")
    assert len(uni) == 1 and uni[0]["cases"]["bear"] == [-10.7, 0.25] and abs(uni[0]["exp"] + 2.2) < 1e-9, uni
    assert uni[0]["why"] == "the price-only perp", uni
    mk = K.markets
    K.markets = lambda: {"xyz:XYZ100": {"markPx": "27000"}, "xyz:RKLB": {"markPx": "50"}}
    try:
        F._file().unlink(missing_ok=True)
        assert len(F.add(text, session="t")) == 2
        later = int(time.time() * 1000) + 13 * 168 * 3_600_000  # past both horizons
        res = F.score(later, {"xyz:XYZ100": 27000 * 1.05, "xyz:RKLB": 50 * 1.20})
        rk = next(r for r in res["rows"] if r["coin"] == "xyz:RKLB")
        assert rk["matured"] and abs(rk["realised"] - 15.0) < 1e-6 and abs(rk["err"] - 11.75) < 1e-6, rk
        assert res["members"]["Analyst-2"]["n"] == 1 and res["members"]["Analyst-2"]["hit"] == 1.0
        assert "Analyst-2" in F.report(res)
    finally:
        K.markets = mk
        F._file().unlink(missing_ok=True)


def test_clock_lap():
    from desk import session as S
    d = Path(tempfile.mkdtemp())
    S.CLOCK = d / "c.json"
    S.CLOCK.write_text('{"start": %f}' % (time.time() - 26 * 60))
    assert "WRAP UP" in S.clock_lap("QUICK") and "GO" in S.clock_lap("DEEP")
    S.CLOCK.write_text('{"start": %f}' % (time.time() - 46 * 60))
    assert "CLOSE" in S.clock_lap("DEEP") and "CLOSE" in S.clock_lap("QUICK") and "CLOSE" in S.clock_lap("BUILD")
    S.CLOCK.write_text('{"start": %f}' % (time.time() - 61 * 60))
    assert "STOP" in S.clock_lap("DEEP")
    S.CLOCK.write_text('{"start": %f}' % (time.time() - 16 * 60))
    assert "CLOSE" in S.clock_lap("EVENT") and "GO" in S.clock_lap("QUICK")


def test_book_cap_and_ladder():
    os.environ.pop("DESK_LIVE", None)
    W.update(positions=[], open_orders=[], status={}, bid=99.9, ask=100.1, candles=[])
    st = {"start_equity": 100.0}
    acct = K.Account(100.0, [], [], False)
    full = K.plan_trade("NVDA", "long", 90.0, 120.0, 5.0, 2, None, acct, st, horizon_h=504, role="theme")
    assert full.risk_pct > 4.9 and full.role == "theme"
    # fifteen slots (2-3 ETFs + 6-12 stocks), positions and resting entries together
    full15 = [{"coin": f"xyz:X{i}", "notional": 10, "risk_usd": 0.1, "role": "theme", "side": "long"}
              for i in range(K.MAX_POSITIONS)]
    try:
        K.plan_trade("NVDA", "long", 90.0, 120.0, 0.5, 2, None, acct, st, pending=full15, horizon_h=504, role="theme")
        raise AssertionError("slots not enforced")
    except K.RiskError as e:
        assert "Max 15" in str(e), e
    # the book cap (30%: João, 2026-12-04): five holdings at 5.8% each (open gains carried them past 5%, their stops
    # stayed far) = 29%, + a 3% entry = 32% > 30%
    assert K.MAX_BOOK_RISK_PCT == 30.0
    loose = [{"coin": f"xyz:X{i}", "notional": 10, "risk_usd": 5.8} for i in range(5)]
    try:
        K.plan_trade("NVDA", "long", 90.0, 120.0, 3.0, 2, None, acct, st, pending=loose, horizon_h=504, role="theme")
        raise AssertionError("book cap not enforced")
    except K.RiskError as e:
        assert "Book cap" in str(e), e
    # holdings run 2 weeks to 26 weeks, core or theme
    for role, hz in (("theme", 13 * 24), ("core", 27 * 168), ("theme", 72)):
        try:
            K.plan_trade("NVDA", "long", 90.0, None, 2.0, 2, None, acct, st, horizon_h=hz, role=role)
            raise AssertionError(f"{role} {hz}h accepted")
        except K.RiskError as e:
            assert "The desk holds 2w..26w" in str(e), e
    # a position with no live stop counts as a full 5% at risk
    naked = K.Account(100.0, [{"coin": "xyz:MU", "szi": "1", "positionValue": "50"}], [], False)
    assert K.book_risk_usd(naked, []) == 5.0
    # ladder: -16% from a peak of 120 halves risk; -26% allows core index trades only
    hurt = K.Account(100.8, [], [], False)
    half = K.plan_trade("NVDA", "long", 90.0, 120.0, 5.0, 2, None, hurt, {"start_equity": 100.0, "peak_equity": 120.0},
                        horizon_h=504, role="theme")
    assert 2.4 < half.risk_pct <= 2.5 + 1e-9, half.risk_pct
    deep = K.Account(88.0, [], [], False)
    try:
        K.plan_trade("NVDA", "long", 90.0, 120.0, 3.0, 2, None, deep, {"start_equity": 100.0, "peak_equity": 120.0},
                     horizon_h=504, role="theme")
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
        p = K.plan_trade("XLE", "long", 96.0, 110.0, 3.0, 5, None, acct, st, horizon_h=504, role="theme")
        assert p.liq["stop_slip"] >= K.STOP_SLIPPAGE and p.risk_usd <= 3.0 + 1e-9
        # a wide book is refused, whatever the volume
        W["l2"]["xyz:XLE"] = [[lv(bid * 0.998, 1000)], [lv(ask * 1.002, 1000)]]
        try:
            K.plan_trade("XLE", "long", 96.0, 110.0, 3.0, 5, None, acct, st, horizon_h=504, role="theme")
            raise AssertionError("wide spread not refused")
        except K.RiskError as e:
            assert "spread" in str(e), e
        # below the activity floor: refused
        try:
            K.plan_trade("BX", "long", 96.0, 110.0, 3.0, 5, None, acct, st, horizon_h=504, role="theme")
            raise AssertionError("activity floor not enforced")
        except K.RiskError as e:
            assert "volume" in str(e), e
        # a tight top but nothing behind it: walking the book costs too much -> refused
        W["l2"]["xyz:XLE"] = [[lv(bid, 0.5), lv(bid * 0.99, 1000)], [lv(ask, 0.5), lv(ask * 1.01, 1000)]]
        try:
            K.plan_trade("XLE", "long", 96.0, 110.0, 3.0, 5, None, acct, st, horizon_h=504, role="theme")
            raise AssertionError("thin book not refused")
        except K.RiskError as e:
            assert "too thin" in str(e) or "minimum" in str(e), e
        assert K.CLUSTER_OF["MRNA"] == "biotech" and K.CLUSTER_OF["BX"] == "financials"
        assert K.CLUSTER_OF["QNT"] == "quantum" and K.CLUSTER_OF["SPCX"] == "space" and "JIO" not in K.ALLOWED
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


def test_nav_flows_and_kill_line():
    """A withdrawal is a cash flow, not a loss: it redeems units at that moment's NAV, and never moves the peak,
    the drawdown ladder or the kill switch."""
    me = os.environ["HL_ACCOUNT_ADDRESS"]
    assert K.flow_usd({"type": "deposit", "usdc": "25"}, me) == 25.0
    assert K.flow_usd({"type": "withdraw", "usdc": "6.0", "fee": "1.0"}, me) == -7.0
    assert K.flow_usd({"type": "send", "user": "0xabc", "destination": me, "usdcValue": "5"}, me) == 5.0
    assert K.flow_usd({"type": "send", "user": me, "destination": "0xabc", "usdcValue": "5"}, me) == -5.0
    assert K.flow_usd({"type": "accountClassTransfer", "usdc": "40"}, me) is None  # spot <-> perp: ours both sides
    t0 = NOW - 3 * 3_600_000
    st = {"start_equity": 100.0, "start_ms": t0, "units": 100.0, "peak_nav": 1.0}
    W["ledger"] = [{"time": t0 + 3_600_000, "hash": "0x1", "delta": {"type": "withdraw", "usdc": "6.0", "fee": "1.0"}}]
    W["pf"] = [[t0, "100"], [t0 + 1_800_000, "101.0"], [t0 + 7_200_000, "94.0"]]  # +1% before the withdrawal
    try:
        acct = K.Account(94.0, [], [], False)
        msgs = K.sync_flows(acct, st)
        assert msgs and "not P&L" in msgs[0], msgs
        assert abs(st["units"] - (100 - 7 / 1.01)) < 1e-9, st["units"]
        assert abs(K.nav(acct, st) - 94.0 / st["units"]) < 1e-12 and K.nav(acct, st) > 1.0  # still up ~1%, not -6%
        assert K.sync_flows(acct, st) == [] and len(st["flows"]) == 1  # booked once
        assert abs(K.kill_line_usd(st) - st["units"] * 0.6) < 1e-9 and not K.kill_switch(acct, st)
        assert K.ladder_step(acct, st)[1] is None and abs(K.flows_total(st) + 7.0) < 1e-12
        # NAV drives the kill switch: equity at 59% of the units trips it, whatever the start equity was
        assert K.kill_switch(K.Account(st["units"] * 0.59, [], [], False), st)
        # Hyperliquid samples the account AT a ledger event, after it (João's $8.92 send, 2026-12-03 23:15:50.411, has a
        # sample at that very ms): the flow is backed out of it, so the deposit buys units at the NAV just before it
        t1, start = t0 + 5_400_000, t0 + 600_000
        W["ledger"] = [{"time": t1, "hash": "0x2", "delta": {"type": "send", "user": "0xabc", "destination": me,
                                                             "usdcValue": "9.0"}}]
        W["pf"] = [[t0, "97.0"], [t1, "98.1"], [t1 + 600_000, "98.0"]]  # t0: before the start (a withdrawal since)
        st3 = {"start_equity": 90.0, "start_ms": start, "units": 90.0, "peak_nav": 1.0}
        assert "booked at NAV 0.9900" in K.sync_flows(K.Account(98.0, [], [], False), st3)[0]
        assert abs(st3["units"] - (90 + 9 / 0.99)) < 1e-9, st3
        # a lone sample from before the start says nothing about the flow: assume no P&L since it
        W["pf"] = [[t0, "97.0"]]
        st4 = {"start_equity": 90.0, "start_ms": start, "units": 90.0, "peak_nav": 1.0}
        K.sync_flows(K.Account(98.0, [], [], False), st4)
        assert abs(st4["flows"][0]["equity_before"] - 89.0) < 1e-9, st4
    finally:
        W.pop("ledger", None)
        W.pop("pf", None)
    st2 = {"start_equity": 100.0, "start_ms": NOW, "units": 100.0}  # ledger unreadable: nothing changes, no crash
    assert K.sync_flows(K.Account(100.0, [], [], False), st2)[0].startswith("FLOW: ledger unavailable")
    assert st2["units"] == 100.0


def test_pause_weight_sizing_and_fields():
    os.environ.pop("DESK_LIVE", None)
    W.update(positions=[], open_orders=[], status={}, bid=99.9, ask=100.1, candles=[])
    acct, st = K.Account(100.0, [], [], False), {"start_equity": 100.0}
    try:
        K.plan_trade("NVDA", "long", 96.0, None, 3.0, 5, None, acct, dict(st, paused={"since": "x", "reason": "rebuild"}),
                     horizon_h=504, role="theme")
        raise AssertionError("paused desk took risk")
    except K.RiskError as e:
        assert "PAUSED" in str(e)
    w = K.plan_trade("NVDA", "long", 96.0, None, 3.0, 5, None, acct, st, horizon_h=21 * 24, weight=0.5, role="theme")
    assert abs(w.notional - 50) < 0.2 and 2.0 < w.risk_pct < 2.5, (w.notional, w.risk_pct)  # the weight sets the size
    try:
        K.plan_trade("NVDA", "long", 94.0, None, 3.0, 5, None, acct, st, horizon_h=21 * 24, weight=0.95, role="theme")
        raise AssertionError("a weight losing > 5% at its stop was accepted")
    except K.RiskError as e:
        assert "largest weight" in str(e), e
    held = K.Account(100.0, [{"coin": "xyz:MU", "szi": "0.5", "entryPx": "100", "positionValue": "50",
                              "unrealizedPnl": "0"}], [], False)
    try:  # the book runs at most 1.7x of NAV gross (João: 1.5-1.7x)
        K.plan_trade("NVDA", "long", 96.0, None, 3.0, 5, None, held, st, horizon_h=21 * 24, weight=1.3, role="core")
        raise AssertionError("the book went past 1.7x")
    except K.RiskError as e:
        assert "room 1.20x" in str(e), e
    try:
        K.plan_trade("NVDA", "long", 96.0, None, 3.0, 5, None, acct, st, horizon_h=21 * 24, weight=1.8, role="core")
        raise AssertionError("a weight past 1.7x accepted")
    except K.RiskError as e:
        assert "weight must be in (0, 1.7]" in str(e), e
    # the CLI pause switch and the fields every portfolio row carries
    saved = K.load_state()
    try:
        K.save_state({"start_equity": 100.0})
        cli.cmd_pause(A(reason="João: rebuild"))
        assert K.paused(K.load_state())["reason"] == "João: rebuild"
        assert rejected(cli.cmd_open, A(stop=96.0, tp=None, horizon="3w", role="theme", noise_ok="x"))
        cli.cmd_resume(A())
        assert not K.paused(K.load_state())
    finally:
        K.save_state(saved)
    f = cli._portfolio_fields(A(horizon="3w", role="theme", sponsor="Analyst", weight=0.4, review=None))
    assert f["role"] == "theme" and 6.9 < (f["review_ms"] - time.time() * 1000) / 8.64e7 <= 7.0  # weekly at most
    f = cli._portfolio_fields(A(horizon="2d", review=None))
    assert 1.9 < (f["review_ms"] - time.time() * 1000) / 8.64e7 <= 2.0                          # or the horizon
    f = cli._portfolio_fields(A(horizon="3w", review="2w"))
    assert 13.9 < (f["review_ms"] - time.time() * 1000) / 8.64e7 <= 14.0
    assert cli._portfolio_fields(A(horizon="3w", review="2027-01-15"))["review"] == "2027-01-15T00:00:00Z"


def test_add_and_trim_keep_the_position_protected():
    os.environ["DESK_LIVE"] = "1"
    try:
        W.update(bid=99.9, ask=100.1, status={}, candles=[])
        W["positions"] = [{"coin": "xyz:NVDA", "szi": "0.5", "entryPx": "100", "positionValue": "50",
                           "unrealizedPnl": "0", "leverage": {"value": 5, "type": "isolated"}}]
        sl = {"coin": "xyz:NVDA", "oid": 1, "orderType": "Stop Market", "isTrigger": True, "reduceOnly": True,
              "sz": "0.5", "triggerPx": "96"}
        W["open_orders"] = [sl]
        st = {"start_equity": 100.0}
        plan = K.plan_add("NVDA", 25.0, K.account(), st, [], 21 * 24)
        assert plan["stop"] == 96.0 and abs(plan["new_sz"] - 0.749) < 1e-9 and plan["loss_pct"] < 5, plan
        try:  # the cap applies to the whole position after the add (inside the 1.3x gross: 1.25x)
            K.plan_add("NVDA", 75.0, K.account(), st, [], 21 * 24)
            raise AssertionError("add past the 5% cap accepted")
        except K.RiskError as e:
            assert "max add" in str(e), e
        try:  # and the book stays inside 1.3x of NAV gross
            K.plan_add("NVDA", 150.0, K.account(), st, [], 21 * 24)
            raise AssertionError("add past 1.3x gross accepted")
        except K.RiskError as e:
            assert "Gross exposure" in str(e), e
        try:
            K.plan_add("NVDA", 25.0, K.account(), dict(st, paused={"since": "x"}), [], 24)
            raise AssertionError("paused desk added risk")
        except K.RiskError:
            pass
        EX.calls.clear()
        res = K.execute_add(plan)
        kinds = [c[0] for c in EX.calls]
        bulk = next(c for c in EX.calls if c[0] == "bulk")
        assert kinds.index("order") < kinds.index("bulk") < kinds.index("cancel"), EX.calls  # new stop before old goes
        assert bulk[1][0]["sz"] == 0.749 and bulk[1][0]["order_type"]["trigger"]["triggerPx"] == 96.0
        assert ("cancel", "xyz:NVDA", 1) in EX.calls and res["position"] == 0.749
        # trim: reduce-only, and the stop follows the smaller size
        W["open_orders"] = [dict(sl, oid=2, sz="0.749")]
        EX.calls.clear()
        out = K.trim("xyz:NVDA", 0.3)
        order = next(c for c in EX.calls if c[0] == "order")
        bulk = next(c for c in EX.calls if c[0] == "bulk")
        assert order[4] is True and abs(out["left"] - 0.449) < 1e-9, (order, out)
        assert bulk[1][0]["sz"] == 0.449 and ("cancel", "xyz:NVDA", 2) in EX.calls
        try:
            K.trim("xyz:NVDA", 0.449)
            raise AssertionError("trim of the whole position")
        except K.RiskError as e:
            assert "desk close" in str(e)
    finally:
        os.environ.pop("DESK_LIVE", None)
        W.update(positions=[], open_orders=[], status={})


def test_dry_close_never_closes_a_live_row():
    os.environ.pop("DESK_LIVE", None)
    K.write_trades([{"id": 1, "mode": "live", "status": "open", "coin": "xyz:NVDA", "side": "long", "entry": 100.0,
                     "size": 0.5, "stop": 96.0, "opened_ms": NOW, "thesis": "t", "horizon": "3w"}])
    cli.cmd_close(A(coin="NVDA", reason="dry run"))
    assert K.trades()[0]["status"] == "open"
    K.write_trades([])


def test_levels_frames_and_scout_factors():
    from desk import levels as LV, scout as S
    assert LV.frames(2)["swing"] == ("15m", 288) and LV.frames(72)["swing"][0] == "1h"
    wk = LV.frames(21 * 24)
    assert wk["swing"][0] == "1d" and wk["atr"][0] == "1d" and wk["lone_ok"]
    lp = [{"edge": 98.0, "touches": 1}, {"edge": 95.0, "touches": 2}]
    assert LV.stop_beyond("long", 100.0, 1.0, lp, [], {})["zone_edge"] == 95.0   # intraday: equal lows are structure
    assert LV.stop_beyond("long", 100.0, 1.0, lp, [], {}, lone_ok=True)["zone_edge"] == 98.0  # daily: one swing is
    assert "largest weight" in LV.weights_line(100.0, 100.0, 95.0)
    day = 86_400_000
    up = [{"t": i * day, "o": 100 * 1.004 ** i, "h": 100 * 1.004 ** i * 1.01, "l": 100 * 1.004 ** i * 0.99,
           "c": 100 * 1.004 ** i * (1.002 if i % 2 else 0.998)} for i in range(200)]
    f = S.portfolio_factors(up, up[-1]["c"], 0.1, None)
    assert f["pmom"] > 1 and f["trend_d"] == 2 and f["r1m"] > 0 and f["r6m"] > f["r3m"] > 0 and f["from_hi"] <= 0
    assert abs(f["fund_wk"] - 0.1 * 168 / 100) < 1e-12 and f["score_port"] < f["pmom"] + 0.5 + 1e-9  # carry costs
    split = up[:150] + [dict(b, o=b["o"] / 10, h=b["h"] / 10, l=b["l"] / 10, c=b["c"] / 10) for b in up[150:]]
    g = S.portfolio_factors(split, split[-1]["c"], 0.0, None)
    assert g["d_days"] == 50 and g["r6m"] != g["r6m"]                               # history cut at the split
    assert S.portfolio_factors(up[:20], 100.0, 0.0, None)["score_port"] != S.portfolio_factors(up[:20], 100.0, 0.0,
                                                                                               None)["score_port"]  # NaN


def test_mark_nav_columns():
    saved = K.load_state()
    try:
        K.save_state({"start_equity": 100.0, "start_ms": NOW, "units": 100.0, "bench_start_px": 100.0})
        if K.EQUITY_FILE.exists():
            K.EQUITY_FILE.unlink()
        K.EQUITY_FILE.write_text("time,equity,bench_px\nx,1,2\n")  # an older format is kept aside, not mixed in
        cli.cmd_mark(A())
        rows = K.EQUITY_FILE.read_text().splitlines()
        assert rows[0].split(",") == cli.MARK_COLS and len(rows) == 2
        assert K.EQUITY_FILE.with_name("equity.legacy.csv").exists()
    finally:
        K.save_state(saved)



def test_off_hours_stop_slippage():
    """Outside US cash hours (nights, weekends) every risk check budgets 40 bp of stop slippage instead of 20: sizes
    shrink, nothing is refused for the hour alone (an EVENT council may have to act at night)."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    def ny(*a):
        return datetime(*a, tzinfo=ZoneInfo("America/New_York")).timestamp()
    assert K.us_cash_open(ny(2026, 12, 4, 10, 0)) and K.us_cash_open(ny(2026, 12, 4, 9, 30))
    assert not K.us_cash_open(ny(2026, 12, 4, 9, 29)) and not K.us_cash_open(ny(2026, 12, 4, 16, 0))
    assert not K.us_cash_open(ny(2026, 12, 5, 12, 0))  # Saturday
    assert K.stop_slippage_floor(ny(2026, 12, 4, 10, 0)) == K.STOP_SLIPPAGE
    assert K.stop_slippage_floor(ny(2026, 12, 3, 19, 40)) == K.OFF_HOURS_STOP_SLIPPAGE == 2 * K.STOP_SLIPPAGE
    # the same trade, sized by risk, is smaller off-hours and loses the same dollars at its stop
    acct, st = K.Account(100.0, [], [], False), {"start_equity": 100.0}
    real = K.us_cash_open
    try:
        sizes = {}
        for hours in (True, False):
            K.us_cash_open = lambda now=None, h=hours: h
            p = K.plan_trade("NVDA", "long", 96.0, 110.0, 2.0, 5, None, acct, st, horizon_h=504, role="theme")
            sizes[hours] = p.size
            assert p.risk_usd <= 2.0 + 1e-9 and p.liq["stop_slip"] >= K.stop_slippage_floor()
        assert sizes[False] < sizes[True], sizes
    finally:
        K.us_cash_open = real


def test_preview_shows_tagged_faces_up_close():
    import tempfile
    from pathlib import Path
    from desk import session as S
    svg = Path(tempfile.mkdtemp()) / "f.svg"
    sheet = Path(tempfile.gettempdir()) / "desk_sketch_preview-faces.png"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1000" viewBox="0 0 1600 1000">'
                   '<rect width="1600" height="1000" fill="#333"/><g class="face" data-face="the Chair">'
                   '<circle cx="400" cy="300" r="40" fill="#dba679"/></g></svg>')
    out = S._preview_render(str(svg))
    if "no headless browser" in out:
        return  # CI has no browser: the render path cannot run there
    assert "faces (1 at 4x)" in out and sheet.exists(), out
    svg.write_text(svg.read_text().replace(' class="face" data-face="the Chair"', ""))
    out = S._preview_render(str(svg))
    assert "none tagged" in out and not sheet.exists(), out  # never an earlier draft's faces


def test_preview_text_check_flags_a_label_across_an_icon_but_not_under_an_arc():
    # Dec 6: "9 near misses in sight" ran through three padlocks (<use> stamps) and the check said OK; a ring
    # inscription (text on a path) has a box as big as its arc, so box overlaps flagged labels it never touched.
    import tempfile
    from pathlib import Path
    from desk import session as S
    svg = Path(tempfile.mkdtemp()) / "t.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1600" height="1000"'
        ' viewBox="0 0 1600 1000" font-family="Georgia, serif"><defs>'
        '<g id="lock"><rect x="-7" y="-2" width="14" height="11" fill="#ee0"/></g>'
        '<g id="banner"><rect x="-100" y="-30" width="200" height="60" fill="#eee"/></g>'
        '<path id="arc" d="M500,400 A300,300 0 0 1 1100,400"/></defs>'
        '<rect width="1600" height="1000" fill="#222"/>'
        '<use xlink:href="#lock" x="800" y="200"/>'
        '<text x="800" y="205" font-size="14" text-anchor="middle" fill="#fff">nine near misses in sight</text>'
        '<text font-size="12" fill="#fff"><textPath xlink:href="#arc" startOffset="50%" text-anchor="middle">'
        'A RING INSCRIPTION ALONG THE ARC</textPath></text>'
        '<text x="800" y="128" font-size="13" text-anchor="middle" fill="#fff">a label under the arc</text>'
        '<use xlink:href="#banner" x="400" y="800"/>'
        '<text x="400" y="805" font-size="14" text-anchor="middle">a flag on its banner</text>'
        '<text x="1200" y="700" font-size="14">overlap one</text><text x="1210" y="703" font-size="14">overlap two</text>'
        '</svg>')
    out = S._preview_render(str(svg))
    if "no headless browser" in out:
        return  # CI has no browser: the render path cannot run there
    assert 'text "nine near misses in sight" runs across a drawn icon (lock' in out, out
    assert 'text "overlap one" overlaps text "overlap two"' in out, out
    assert "a label under the arc" not in out and "a flag on its banner" not in out, out


def test_preview_of_a_filed_sketch_leaves_no_copy_in_the_journal():
    # Dec 6: the chair previewed the filed painting (sketches/<stamp>.svg) to look at its faces, and the preview's
    # fallback copy (<stamp>.good.svg) landed next to it in the journal, one `git add` away from being committed.
    import tempfile
    from pathlib import Path
    from desk import session as S
    keep = S.SKETCHES, S._preview_render
    try:
        d = Path(tempfile.mkdtemp())
        S.SKETCHES = d / "sketches"
        S.SKETCHES.mkdir()
        S._preview_render = lambda src: "Preview: rendered"
        filed = S.SKETCHES / "20261206-1526.svg"
        filed.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>')
        assert "Preview: rendered" in S.preview(str(filed)) and not S._good(str(filed)).exists()
        draft = d / "w.svg"  # the painter's draft still keeps its fallback copy
        draft.write_text(filed.read_text())
        S.preview(str(draft))
        assert S._good(str(draft)).exists()
    finally:
        S.SKETCHES, S._preview_render = keep



def test_daily_chart_nav_and_labels():
    """The daily chart: a deposit is a cash flow, never P&L, whether the desk has booked it or not; the labels never
    overlap; and the PNG renders (when matplotlib is installed)."""
    from desk import chart
    st = {"start_ms": 1000, "start_equity": 100.0, "flows": [{"ms": 5000, "usd": 50.0, "nav": 1.1}]}
    samples = {500: 99.0, 2000: 110.0, 5000: 160.0, 6000: 165.0, 9000: 315.0}
    pending = [{"ms": 9000, "usd": 150.0}]  # not booked yet; the sample at its very ms already includes it
    navs = dict(chart.nav_series(st, samples, chart.unit_steps(st, samples, pending)))
    assert navs[1000] == 1.0 and 500 not in navs  # the period starts at NAV 1.0; earlier samples are not ours
    assert abs(navs[2000] - 1.1) < 1e-9 and abs(navs[5000] - 1.1) < 1e-9  # the booked $50 is not a gain
    assert abs(navs[6000] - 1.134375) < 1e-9 and abs(navs[9000] - 1.134375) < 1e-9  # nor the unbooked $150
    ys = chart.spread([0.0, 0.05, 0.1, 3.0], 0.2)
    assert all(b - a >= 0.2 - 1e-9 for a, b in zip(sorted(ys), sorted(ys)[1:])) and ys[3] == 3.0
    try:
        import matplotlib  # noqa: F401
    except ImportError:
        return
    pts = [(i * 3_600_000, 0.1 * i) for i in range(60)]
    data = {"start": 1796369085645, "now": 1796369085645 + 60 * 3_600_000, "nav": 1.006, "equity": 98.0,
            "series": [{"name": n, "what": w, "color": c, "pts": [(1796369085645 + t, v * k) for t, v in pts]}
                       for k, (n, w, c) in enumerate(zip(["Portfolio", "XYZ100", "SP500"], ["", "Nasdaq-100", ""],
                                                         chart.COLORS), 1)]}
    out = chart.render(data, TMP / "charts" / "pnl-test.png")
    assert out.exists() and out.stat().st_size > 10_000

if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            EX.calls.clear()
            fn()
            print("ok", name)
    print("all unit tests passed")
