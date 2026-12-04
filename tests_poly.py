"""Offline tests for the Polymarket council (poly/). No network: the scanner reads fixtures, tickets fill on paper.
Run: python tests_poly.py"""
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

TMP = Path(tempfile.mkdtemp())
os.environ["POLY_JOURNAL"] = str(TMP / "journal")

from poly import book as B  # noqa: E402
from poly import config as C  # noqa: E402
from poly import ledger as L  # noqa: E402
from poly import scan as S  # noqa: E402
from poly import score as SC  # noqa: E402
from poly import sealed, wall  # noqa: E402

NOW = time.time()


def iso(days: float) -> str:
    return datetime.fromtimestamp(NOW + days * 86400, timezone.utc).isoformat().replace("+00:00", "Z")


def mk(i, question, tags, mid=0.4321, spread=0.02, days=10.0, event=None, neg=False,
       desc="This market resolves to Yes if the named event happens by the end date, per the official source.", **kw):
    bid, ask = round(mid - spread / 2, 4), round(mid + spread / 2, 4)
    m = {"id": str(i), "slug": f"m-{i}", "question": question, "description": desc,
         "resolutionSource": "https://example.org/source", "endDate": iso(days), "startDate": iso(-5),
         "createdAt": iso(-5), "outcomes": '["Yes", "No"]',
         "outcomePrices": json.dumps([str(mid), str(round(1 - mid, 4))]),
         "clobTokenIds": json.dumps([f"{i}01", f"{i}02"]), "active": True, "closed": False, "archived": False,
         "enableOrderBook": True, "acceptingOrders": True, "bestBid": bid, "bestAsk": ask, "spread": spread,
         "lastTradePrice": mid, "orderPriceMinTickSize": 0.01, "orderMinSize": 5, "volume24hr": 1000.0 * i,
         "liquidity": 5000.0, "oneDayPriceChange": 0.01 * i, "oneWeekPriceChange": 0.0, "negRisk": neg,
         "feesEnabled": True, "feeSchedule": {"rate": 0.01, "exponent": 1, "takerOnly": True},
         "tags": [{"label": t, "slug": t.lower().replace(" ", "-")} for t in tags],
         "events": [{"id": event or f"e{i}", "title": f"Event {event or i}"}]}
    m.update(kw)
    return m


# ---- the sealed store ----

def test_sealed_round_trip_hides_numbers():
    snap = {"markets": {"1": {"mid": 0.4321, "bid": 0.4221, "ask": 0.4421}}, "agenda": ["1"]}
    p = sealed.seal(snap, "20261204-1400", TMP / "sealed")
    text = p.read_text()
    assert text.startswith(sealed.HEADER)
    for s in ("0.4321", "4321", "0.4221", "mid"):
        assert s not in text, s
    assert sealed.unseal(p) == snap
    assert sealed.latest(TMP / "sealed") == p


# ---- the wall ----

def test_lint_kinds():
    c = wall.check
    assert c("Polymarket gives him 22%") == ["venue"]
    assert c("Shares are trading at 22 cents", [0.215]) == ["sealed-price"]
    assert c("YES last traded at .79", [0.215]) == ["sealed-price"]          # the NO side, as a decimal
    assert c("the market prices this near 21.5%", [0.215]) == ["sealed-price"]
    assert c("48% of voters approve of the deal") == []
    assert c("Navi are the heavy favourite") == ["odds-word"]
    assert c("Lakers -110 tonight") == ["betting-line"]
    assert c("It was 22C in London on Tuesday", [0.22]) == []                # a temperature, not a price
    assert c("The senators were at odds with the CEO") == []
    assert c("They won against all odds in 2019") == []
    assert c("Silver Bulletin gives her a 54% chance") == ["percent-chance", "venue"]
    assert c("Kalshi traders expect a cut") == ["odds-word", "venue"]
    assert c("the vote was 2025-2026 season, scores 16-14") == []
    assert c("source: https://polymarket.com/event/x") == ["venue"]
    assert c("Ｐｏｌｙｍａｒｋｅｔ shows ２２％", [0.22]) == ["sealed-price", "venue"]  # full-width, normalized
    assert c("a 40% chance of rain", source="https://forecast.weather.gov/x") == []   # official forecast: data
    assert c("a 40% chance of rain") == ["chance-word", "percent-chance"]
    assert c("Revenue grew 21% last quarter", [0.215]) == []                 # a number, but no market word near it
    assert c("he reached the pinnacle of his career") == []
    assert c("Pinnacle has them at 1.85") == ["venue"]


def test_lint_session_quarantines_and_reports_kinds_only():
    session = "20261204-1500"
    snap = {"session": session, "markets": {"7": {"id": "7", "slug": "m-7", "mid": 0.31, "bid": 0.30, "ask": 0.32,
                                                   "last": 0.31}}}
    sealed.seal(snap, session, C.SEALED)
    folder = C.RESEARCH / session
    folder.mkdir(parents=True, exist_ok=True)
    cards = [
        {"id": 1, "market": "7", "claim": "The committee scheduled the vote for 12 December.",
         "source": "https://congress.gov/x", "date": "2026-12-03"},
        {"id": 2, "market": "7", "claim": "Contracts on the vote changed hands at 31 cents.",
         "source": "https://news.example/x", "date": "2026-12-03"},
        {"id": 3, "market": "m-7", "claim": "Bettors piled in after the hearing.", "source": "https://x.example",
         "date": "2026-12-03"},
        {"id": 4, "market": "7", "claim": "Two senators said they will vote no.", "source": "", "date": "2026-12-03"},
        {"id": 5, "claim": "General background: the chamber is split 50-50 and trades at .69", "source": "x"},
    ]
    (folder / "cards.jsonl").write_text("".join(json.dumps(c) + "\n" for c in cards) + "not json at all\n")
    r = wall.lint_session(session)
    assert r["cards"] == 6 and r["clean"] == 1 and r["sealed"]
    held = dict(r["held"])
    assert held[2] == ["sealed-price"] and held[3] == ["odds-word"] and held[4] == ["no-source"]
    assert held[5] == ["sealed-price"], held                                   # no market: checked against all
    assert held["line6"] == ["no-source"]                                      # unparseable: linted as text
    assert "31 cents" not in json.dumps(r) and "Bettors" not in json.dumps(r)  # kinds only, never the text
    clean = [json.loads(x) for x in (folder / "cards.clean.jsonl").read_text().splitlines()]
    assert [c["id"] for c in clean] == [1]
    q = (C.LEDGER / "quarantine" / f"{session}.jsonl").read_text()
    assert "31 cents" in q


# ---- the book ----

def test_blend_and_the_design_example():
    assert abs(B.blend(0.30, 0.20) - 0.2466) < 1e-4
    assert abs(B.blend(0.30, 0.30) - 0.30) < 1e-9
    q = B.blend(0.30, 0.20)
    plan = B.plan(q, B.Quote(0.19, 0.21, 0.01, 5, 0.05, 1), B.Book(100, 100), "m1")
    assert plan.ok and plan.side == "YES" and plan.maker and plan.price == 0.20
    assert abs(plan.kelly - 0.0583) < 1e-3 and abs(plan.stake - 1.457) < 0.01 and plan.shares == 7.28
    taker = B.plan(q, B.Quote(0.19, 0.21, 0.01, 5, 0.05, 1), B.Book(100, 100), "m1", taker=True)
    assert not taker.ok and "under the 4-point minimum" in taker.reason      # the ask and the fee eat the edge


def test_no_side_spread_and_caps():
    quote = B.Quote(0.59, 0.61)
    plan = B.plan(0.30, quote, B.Book(100, 100), "m1")
    assert plan.ok and plan.side == "NO" and abs(plan.price - 0.40) < 1e-9 and abs(plan.q - 0.70) < 1e-9
    assert plan.notional <= 8.0 + 1e-9 and "8% in one market" in plan.reason   # Kelly wants more: the cap binds
    wide = B.plan(0.45, B.Quote(0.55, 0.65), B.Book(100, 100), "m1")
    assert not wide.ok and "spread" in wide.reason
    take = B.plan(0.45, B.Quote(0.58, 0.62), B.Book(100, 100), "m1", taker=True)
    assert not take.ok and "spread" in take.reason                              # 4 points: too wide to take
    full = B.Book(100, 100, exposure={str(i): 1.0 for i in range(15)}, positions=15)
    assert not B.plan(0.45, quote, full, "new").ok
    assert B.plan(0.45, quote, full, "3").ok                                   # adding to a held market is fine
    group = B.Book(100, 100, exposure={"a": 8, "b": 8}, groups={"g": 19.5}, positions=2)
    assert not B.plan(0.45, quote, group, "c", group="g").ok                   # $0.50 left in the group
    p = B.plan(0.45, quote, B.Book(100, 100, catalyst=22.0), "m1", kind="catalyst")
    assert p.ok and p.notional <= 3.0 + 1e-9 and "catalyst" in p.reason        # 25% of NAV in catalysts
    assert p.cost > 0                                                           # a catalyst pays to get out
    assert not B.plan(0.45, quote, B.Book(100, 100, catalyst=24.0), "m1", kind="catalyst").ok   # $1 < 5 shares


def test_minimum_order_rounding():
    quote = B.Quote(0.19, 0.21, min_size=5)                                    # 5 shares at 0.20 = $1.00
    up = B.plan(0.245, quote, B.Book(50, 50), "m1")                            # quarter-Kelly $0.70: round up
    assert up.ok and up.shares == 5 and abs(up.notional - 1.0) < 1e-9, up.as_dict()
    small = B.plan(0.245, quote, B.Book(30, 30), "m1")                         # $0.42: $1 would pass half-Kelly
    assert not small.ok and "minimum" in small.reason
    capped = B.plan(0.95, B.Quote(0.89, 0.91), B.Book(40, 40), "m1")           # 8% of $40 < 5 shares at 90c
    assert not capped.ok and "8% in one market" in capped.reason
    split = B.plan(0.30, quote, B.Book(100, 100), "m1", seat_spread=0.25)
    whole = B.plan(0.30, quote, B.Book(100, 100), "m1")
    assert split.ok and whole.ok and abs(split.stake - whole.stake / 2) < 1e-9


def test_review_verdicts():
    quote = B.Quote(0.19, 0.21)
    assert B.review(0.30, quote, "YES")[0] == "HOLD"
    verdict, price, _ = B.review(0.22, quote, "YES")
    assert verdict == "SELL" and price >= 0.22
    assert B.review(0.10, quote, "YES")[0] == "EXIT"
    assert B.review(0.10, quote, "NO")[0] == "HOLD"


def test_fee_formula():
    assert abs(B.taker_fee(0.5, 0.05) - 0.0125) < 1e-12
    assert B.taker_fee(0.5, 0.0) == 0.0
    assert abs(B.taker_fee(0.2, 0.01, 2) - 0.01 * 0.16 ** 2) < 1e-12


# ---- the scorecard ----

def test_scores():
    assert SC.brier([1.0, 0.0], [1, 0]) == 0 and abs(SC.brier([0.5], [1]) - 0.25) < 1e-12
    assert abs(SC.logloss([0.5, 0.5], [1, 0]) - 0.6931) < 1e-3
    rng = random.Random(7)
    ours, mkt, ys = [], [], []
    for _ in range(600):
        truth = rng.random()
        noisy = min(0.97, max(0.03, truth + rng.gauss(0, 0.15)))
        info = min(0.97, max(0.03, truth + rng.gauss(0, 0.15)))
        ys.append(1 if rng.random() < truth else 0)
        ours.append(info)
        mkt.append(noisy)
    bt = SC.blend_test(ours, mkt, ys)
    assert bt["ok"] and bt["w_ours"] > 0 and bt["p_one_sided"] < 0.1, bt
    junk = SC.blend_test([rng.random() for _ in ys], mkt, ys)
    assert junk["ok"] and junk["w_ours"] < bt["w_ours"]
    c = SC.clv([(0.40, 0.45), (0.30, 0.33), (0.50, 0.49)])
    assert c["n"] == 3 and abs(c["mean"] - 0.0233) < 1e-3
    base = SC.baseline([{"id": "1", "mid": 0.10, "bid": 0.09}, {"id": "1", "mid": 0.10, "bid": 0.09},
                        {"id": "2", "mid": 0.12, "bid": 0.11}, {"id": "3", "mid": 0.40, "bid": 0.39}],
                       {"1": 0.0, "2": 1.0})
    assert base["bets"] == 2 and abs(base["pnl"] - (2 / 0.91 - 2 - 2)) < 1e-9
    fc = [{"market": "1", "q_blind": 0.2, "p_mid": 0.3, "lane": "politics", "seats": {"A": 0.2, "B": 0.25}},
          {"market": "2", "q_blind": 0.8, "p_mid": 0.6, "lane": "esports", "seats": {"A": 0.7, "B": 0.9}}]
    s = SC.summary(fc, {"1": 0.0, "2": 1.0})
    assert s["resolved"] == 2 and s["skill_vs_market"] > 0 and set(s["seats"]) == {"A", "B"}


# ---- the scanner ----

def test_lanes_and_eligibility():
    assert S.lane(mk(1, "q", ["Counter-Strike 2", "Esports", "Sports"])) == "esports"
    assert S.lane(mk(1, "q", ["Ukraine"])) == "geopolitics"
    assert S.lane(mk(1, "q", ["NBA", "Sports"])) == "sports"
    # Polymarket's fee category decides first; esports hide inside the sports category
    assert S.lane(mk(1, "Fed cut?", ["Fed", "Trump"], feeType="economics_fees")) == "finance"
    assert S.lane(mk(1, "q", ["Esports", "counter strike 2"], feeType="sports_fees_v3")) == "esports"
    assert S.lane(mk(1, "Hegseth out?", ["Geopolitics", "Politics"], feeType="politics_fees")) == "politics"
    assert S.lane(mk(1, "Iran?", ["Geopolitics", "Politics", "Economy"], feeType=None)) == "geopolitics"
    assert S.lane(mk(1, "q", ["Mentions", "Tech"], feeType="mentions_fees")) == "mentions"
    assert S.eligible(mk(1, "Will X win?", ["Politics"]), NOW) == (True, "")
    assert S.eligible(mk(1, "Lakers vs Celtics", ["NBA"]), NOW)[1] == "lane sports"
    assert S.eligible(mk(1, "Will Anthropic release a model?", ["Tech"]), NOW)[1] == "recused (our maker)"
    assert S.eligible(mk(1, "q", ["Politics"], days=90), NOW)[1] == "outside 1-60 days"
    assert S.eligible(mk(1, "q", ["Politics"], mid=0.97), NOW)[1] == "price outside 5-95"
    assert S.eligible(mk(1, "q", ["Politics"], spread=0.08), NOW)[1] == "spread too wide"
    assert S.eligible(mk(1, "q", ["Politics"], desc="short"), NOW)[1] == "no written rules"
    assert S.eligible(mk(1, "q", ["Politics"], closed=True), NOW)[1] == "not open"


def test_sheet_is_a_whitelist_and_pick_spreads_lanes():
    m = mk(3, "Will the bill pass the Senate?", ["Politics"], extraPriceField=0.4321)
    sh = S.sheet(m, ["Other outcome"], NOW)
    blob = json.dumps(sh)
    for bad in ("0.4321", "0.4221", "0.4421", "bestBid", "outcomePrices", "volume", "liquidity", "extraPriceField",
                "oneDayPriceChange", "lastTradePrice"):
        assert bad not in blob, bad
    assert sh["lane"] == "politics" and sh["other_outcomes"] == ["Other outcome"] and sh["outcomes"] == ["Yes", "No"]
    ms = [mk(i, f"Politics {i}", ["Politics"], event="ev") for i in range(1, 6)]
    ms += [mk(10 + i, f"Esports {i}", ["Esports"]) for i in range(3)]
    ms += [mk(20, "Culture", ["Pop Culture"]), mk(30, "Sports", ["NBA"])]
    agenda, counts = S.pick(ms, n=6, now=NOW)
    lanes = [S.lane(m) for m in agenda]
    assert len(agenda) == 6 and lanes.count("politics") == 2                   # two per event at most
    assert {"politics", "esports", "culture"} <= set(lanes) and counts["lane sports"] == 1
    held, _ = S.pick(ms, n=3, now=NOW, keep=("30",))
    assert held[0]["id"] == "30"                                                # held markets come first
    snap = S.snapshot(ms, agenda, "s")
    assert snap["markets"]["1"]["mid"] == 0.4321 and snap["markets"]["1"]["fee_rate"] == 0.01
    resolved = mk(5, "q", ["Politics"], closed=True, outcomePrices='["0", "1"]')
    assert S.outcome(resolved) == 0.0 and S.outcome(mk(6, "q", ["Politics"])) is None
    assert S.outcome(mk(7, "q", ["Politics"], closed=True, outcomePrices='["0.5", "0.5"]')) == 0.5


# ---- the ledger ----

def test_paper_account():
    tix = [{"id": "a", "market": "1", "side": "YES", "action": "BUY", "status": "filled", "shares": 10,
            "fill_price": 0.40, "fee": 0.0, "group": "g", "kind": "hold"},
           {"id": "b", "market": "2", "side": "NO", "action": "BUY", "status": "filled", "shares": 5,
            "fill_price": 0.80, "fee": 0.01, "kind": "catalyst"},
           {"id": "c", "market": "2", "side": "NO", "action": "SELL", "status": "filled", "shares": 5,
            "fill_price": 0.90, "fee": 0.0},
           {"id": "d", "market": "3", "side": "YES", "action": "BUY", "status": "open", "shares": 5, "fill_price": 0.5}]
    acct = L.account(tix, {}, start=100)
    assert abs(acct["cash"] - (100 - 4 - 4.05 + 4.5)) < 1e-9 and abs(acct["realized"] - 0.45) < 1e-9
    assert list(acct["positions"]) == [("1", "YES")]
    settled = L.account(tix, {"1": 1.0}, start=100)
    assert abs(settled["realized"] - (0.45 + 6.0)) < 1e-9 and not settled["positions"]
    bk = L.sizing_book(acct)
    assert bk.positions == 1 and abs(bk.exposure["1"] - 4.0) < 1e-9 and abs(bk.groups["g"] - 4.0) < 1e-9
    assert abs(bk.nav - 100.45) < 1e-9
    assert L.latest([{"id": 1, "a": 1}, {"id": 2}, {"id": 1, "b": 2}]) == [{"id": 1, "a": 1, "b": 2}, {"id": 2}]


# ---- the clock and its lock ----

def test_clock_and_lock():
    from poly import clock
    clock.CLOCK, clock.STATE = TMP / "clock.json", TMP / "pf" / "poly-state"
    (TMP / "pf").mkdir(exist_ok=True)
    assert "lock held until" in clock.start()
    assert "GO:" in clock.lap()
    held = json.loads((clock.STATE / "session.lock.json").read_text())
    other = clock.CLOCK.read_text()
    clock.CLOCK.write_text(json.dumps({"start": time.time()}))         # another session: no token
    assert clock.start().startswith("LOCKED")
    clock.CLOCK.write_text(other)
    assert clock.stop().startswith("Think time:") and clock.stop() == clock.stop()
    assert clock.done() == "council lock released"
    assert "lock held until" in clock.start()                           # a released lock is free again
    assert held["token"] != json.loads((clock.STATE / "session.lock.json").read_text())["token"]


# ---- the command line, end to end, offline ----

def run(*args, ok=True):
    r = subprocess.run([sys.executable, "-m", "poly", *args], capture_output=True, text=True,
                       env={**os.environ, "POLY_JOURNAL": str(TMP / "cli")}, cwd=Path(__file__).parent)
    if ok and r.returncode != 0:
        raise AssertionError(f"poly {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
    return r.stdout + r.stderr


def test_cli_session_end_to_end():
    ms = [mk(1, "Will the bill pass the Senate?", ["Politics"], mid=0.4321),
          mk(2, "Will Vitality win the Major?", ["Esports"], mid=0.2468, spread=0.02),
          mk(3, "Will the album top the chart?", ["Pop Culture"], mid=0.6543),
          mk(4, "Lakers vs Celtics", ["NBA"], mid=0.5)]
    fixture = TMP / "gamma.json"
    fixture.write_text(json.dumps(ms))
    out = run("scan", "--from", str(fixture), "--session", "20261204-1400", "--n", "3")
    sheets = (TMP / "cli" / "research" / "20261204-1400" / "markets.md").read_text()
    for price in ("0.4321", "43.2", "0.2468", "24.7", "0.6543", "65.4", "0.4221", "0.4421"):
        assert price not in out and price not in sheets, price                  # phase 1 sees no price
    assert "agenda 3" in out and "lane sports 1" in out
    cards = TMP / "cli" / "research" / "20261204-1400" / "cards.jsonl"
    cards.write_text(json.dumps({"id": 1, "market": "2", "claim": "Vitality beat MOUZ 2-0 on 1 December.",
                                 "source": "https://liquipedia.net/x", "date": "2026-12-01"}) + "\n" +
                     json.dumps({"id": 2, "market": "2", "claim": "They trade around 25c after the win.",
                                 "source": "https://x.example", "date": "2026-12-01"}) + "\n")
    out = run("lint")
    assert "2 cards, 1 clean, 1 held (card 2: sealed-price)" in out and "25c" not in out
    out = run("forecast", "--market", "2", "--seats", "Actuary=0.38,Beat reporter=40,Rules lawyer=0.36,"
              "Short-seller=0.33,Quant=0.37", "--why", "form and map pool")
    assert "37.0%" in out and "0.2468" not in out
    out = run("status")
    assert "cash $100.00" in out and "0.24" not in out
    out = run("reveal", "--market", "2")
    assert "mid 0.247" in out and "ours 37.0%" in out
    out = run("size", "--market", "2", "--record")
    assert "TRADE maker YES" in out, out
    out = run("status", "--sighted")
    assert "2 YES" in out
    out = run("review", "--market", "2", "--q-informed", "0.24")
    assert "SELL" in out or "EXIT" in out, out
    out = run("size", "--market", "1", ok=False)
    assert "phase 1 comes first" in out
    out = run("score")
    assert "Forecasts: 1" in out and "dumb baseline" in out
    out = run("score", "--blind")
    assert "Forecasts: 1" in out and "Money" not in out and "baseline" not in out
    run("pause", "--reason", "test")
    assert "PAUSED: test" in run("status") and "PAUSED" in run("size", "--market", "2", ok=False)
    run("resume")
    assert "PAUSED" not in run("status")


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS {name}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"FAIL {name}: {type(e).__name__}: {e}")
    print(f"{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
