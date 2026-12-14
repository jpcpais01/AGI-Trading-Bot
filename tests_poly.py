"""Offline tests for the Polymarket council (poly/). No network: the scanner reads fixtures, tickets fill on paper.
Run: python tests_poly.py"""
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

TMP = Path(tempfile.mkdtemp())
os.environ["POLY_JOURNAL"] = str(TMP / "journal")
os.environ["POLY_OFFLINE"] = "1"        # `size` and `shortlist` never ask a Polygon node or sync in the tests

from poly import book as B  # noqa: E402
from poly import config as C  # noqa: E402
from poly import ledger as L  # noqa: E402
from poly import scan as S  # noqa: E402
from poly import score as SC  # noqa: E402
from poly import sealed, wall  # noqa: E402

NOW = time.time()


def iso(days: float) -> str:
    return datetime.fromtimestamp(NOW + days * 86400, timezone.utc).isoformat().replace("+00:00", "Z")


def on(days: float, year: bool = False) -> str:
    """The date `days` from NOW as a question names it ("December 22", or "December 22, 2026" with the year). Dec 12:
    two recusal tests named "by December 12" and failed on that day, once the date fell due; fixtures name dates
    relative to NOW."""
    t = time.gmtime(NOW + days * 86400)
    return f"{time.strftime('%B', t)} {t.tm_mday}" + (f", {t.tm_year}" if year else "")


# The deadline a fixture's question names ("by <DEADLINE>?"): 25 days out, past mk's 10-day end, so the market stays
# due in 1-30 days on any run date (a "by December 31" fixture fell due on Dec 31 itself and six tests failed that day).
DEADLINE, DEADLINE_Y = on(25), on(25, year=True)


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
         "volume1wk": C.FUNNEL_VOL7 * 2 + 1000.0 * i,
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


def test_lint_writes_one_clean_file_per_seat_batch():
    """Dec 8: lint rewrote the whole-session cards.clean.jsonl three times while batch 2's seats read it, and two seats'
    keyword scans printed other batches' cards. Each batch now reads its own cards.clean-<k>.jsonl, rewritten only
    when its cards change."""
    import os
    session = "20261204-0200"   # sorts before the live-mode test's session, which reads the latest one
    sealed.seal({"session": session, "markets": {"21": {"id": "21", "mid": 0.8}, "22": {"id": "22", "mid": 0.9}}},
                session, C.SEALED)
    folder = C.RESEARCH / session
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "batch-1.md").write_text("# Blind market sheets, batch 1 of 2\n\n## 1. A\n\n- id 21 · lane politics\n")
    (folder / "batch-2.md").write_text("# Blind market sheets, batch 2 of 2\n\n## 1. B\n\n- id 22 · lane tech\n")
    censor = C.LEDGER / "censor" / session
    censor.mkdir(parents=True, exist_ok=True)
    (censor / "cards-1.jsonl").write_text(json.dumps({"id": 1000, "market": "21", "claim": "The vote is on Dec 9.",
                                                      "source": "https://a.example", "date": "2026-12-07"}) + "\n")
    wall.lint_session(session)
    one = [json.loads(x)["id"] for x in (folder / "cards.clean-1.jsonl").read_text().splitlines()]
    assert one == [1000] and (folder / "cards.clean-2.jsonl").read_text() == "", one
    before = (folder / "cards.clean-1.jsonl").stat().st_mtime_ns
    (censor / "cards-2.jsonl").write_text(json.dumps({"id": 2000, "market": "22", "claim": "The launch is Dec 15.",
                                                      "source": "https://b.example", "date": "2026-12-07"}) + "\n")
    os.utime(folder / "cards.clean-1.jsonl", ns=(before - 10**9, before - 10**9))
    wall.lint_session(session)
    two = [json.loads(x)["id"] for x in (folder / "cards.clean-2.jsonl").read_text().splitlines()]
    assert two == [2000], two
    assert (folder / "cards.clean-1.jsonl").stat().st_mtime_ns == before - 10**9     # unchanged: not rewritten
    whole = [json.loads(x)["id"] for x in (folder / "cards.clean.jsonl").read_text().splitlines()]
    assert sorted(whole) == [1000, 2000], whole
    assert not list(folder.glob(".*.tmp")), list(folder.glob(".*.tmp"))


def test_lint_reads_every_censor_batch_on_the_sealed_side():
    """Dec 4: five Censors wrote cards-a..e.jsonl into the blind folder and the chair merged them by hand; a seat saw
    the unlinted files beside the clean one. Batches now live in ledger/censor/<session>/ and the lint reads them all."""
    session = "20261204-1600"
    sealed.seal({"session": session, "markets": {"8": {"id": "8", "slug": "m-8", "mid": 0.42}}}, session, C.SEALED)
    folder = C.LEDGER / "censor" / session
    folder.mkdir(parents=True, exist_ok=True)
    card = lambda i, claim: json.dumps({"id": i, "market": "8", "claim": claim, "source": "https://x.example/a",
                                        "date": "2026-12-04"}) + "\n"
    (folder / "cards-a.jsonl").write_text(card(1, "The hearing is set for 10 December."))
    (folder / "cards-b.jsonl").write_text(card(200, "Shares changed hands at 42 cents.") + card(201, "Two votes."))
    stray = C.RESEARCH / session
    stray.mkdir(parents=True, exist_ok=True)
    (stray / "cards.jsonl").write_text(card(999, "An old unlinted card."))
    assert wall.censor_files(session) == [folder / "cards-a.jsonl", folder / "cards-b.jsonl"]
    r = wall.lint_session(session)
    assert r["cards"] == 3 and r["clean"] == 2 and r["files"] == 2 and not r["blind_folder"]
    assert dict(r["held"]) == {200: ["sealed-price"]}
    clean = [json.loads(x)["id"] for x in (stray / "cards.clean.jsonl").read_text().splitlines()]
    assert clean == [1, 201]                                                  # the stray file is never read
    (folder / "cards-a.jsonl").unlink(); (folder / "cards-b.jsonl").unlink()
    r = wall.lint_session(session)                                            # an older session: the old path
    assert r["cards"] == 1 and r["blind_folder"]


# ---- the book ----

class band_off:
    """The sizing arithmetic alone: the 75-95c band off and the stake left at quarter-Kelly (the stake to win off).
    The design's examples are long shots, which the band (João, 2026-12-07) refuses before any arithmetic;
    test_the_band_the_stake_and_the_day_limit covers the band and the stake themselves."""

    def __enter__(self):
        self.saved = C.SIDE_PRICE_BAND, C.TO_WIN
        C.SIDE_PRICE_BAND, C.TO_WIN = (0.0, 1.0), float("inf")

    def __exit__(self, *exc):
        C.SIDE_PRICE_BAND, C.TO_WIN = self.saved


def test_blend_and_the_design_example():
    assert abs(B.blend(0.30, 0.20) - 0.2466) < 1e-4
    assert abs(B.blend(0.30, 0.30) - 0.30) < 1e-9
    q = B.blend(0.30, 0.20)
    no = B.plan(q, B.Quote(0.19, 0.21, 0.01, 5, 0.05, 1), B.Book(100, 100), "m1")
    assert not no.ok and no.reason == "our YES is priced 20.0c: outside the 75-95c band" and no.side == "YES", \
        no.reason
    with band_off():
        plan = B.plan(q, B.Quote(0.19, 0.21, 0.01, 5, 0.05, 1), B.Book(100, 100), "m1")
        assert plan.ok and plan.side == "YES" and plan.maker and plan.price == 0.20
        assert abs(plan.kelly - 0.0583) < 1e-3 and abs(plan.stake - 1.457) < 0.01 and plan.shares == 7.28
        taker = B.plan(q, B.Quote(0.19, 0.21, 0.01, 5, 0.05, 1), B.Book(100, 100), "m1", taker=True)
        assert not taker.ok and "under the 4-point minimum" in taker.reason      # the ask and the fee eat the edge


def test_the_band_the_stake_and_the_day_limit():
    """João, 2026-12-07: "first it has to be between 75 and 95, and our prediction must be even bigger ... imagine the
    market is 80-20, but we think the real odds are 90-10. So we go to the one that is 80", in a market at most a
    month away, and "the allocation should be like relative to the odd on the market, so that the profit, it's always
    like similar"."""
    assert C.SIDE_PRICE_BAND == (0.75, 0.95) and C.DAYS_BAND == (1.0, 30.0) and C.TO_WIN == 0.01
    quote = B.Quote(0.79, 0.81)
    eighty = B.plan(B.blend(0.90, 0.80), quote, B.Book(100, 100), "m1")         # his example: we buy the 80
    assert eighty.ok and eighty.side == "YES" and eighty.q > eighty.mid == 0.80, eighty.reason
    # The stake wins 1% of NAV: $4 at 80c, $5.67 at 85c, so each pays about $1 if it is right
    assert abs(eighty.notional - 4.0) < 0.01 and abs(eighty.wins - 1.0) < 0.01, eighty.as_dict()
    dearer = B.plan(B.blend(0.95, 0.85), B.Quote(0.84, 0.86), B.Book(100, 100), "m1")
    assert dearer.ok and abs(dearer.notional - 5.66) < 0.01 and abs(dearer.wins - 1.0) < 0.01, dearer.as_dict()
    # A long shot is never bought: the market at 80-20 and we at 70-30 favours the 20c side
    short = B.plan(B.blend(0.70, 0.80), quote, B.Book(100, 100), "m1")
    assert not short.ok and short.reason == "our NO is priced 20.0c: outside the 75-95c band", short.reason
    assert "outside the 75-95c band" in B.plan(0.999, B.Quote(0.96, 0.98), B.Book(100, 100), "m1").reason
    edge = B.plan(B.blend(0.92, 0.75), B.Quote(0.74, 0.76), B.Book(100, 100), "m1")   # exactly 75c: in the band
    assert edge.ok and abs(edge.mid - 0.75) < 1e-9, edge.reason
    # In the band, our number must still clear the bar: the market at 80, we at 83 after the blend, no trade
    assert "under the 4-point minimum" in B.plan(0.83, quote, B.Book(100, 100), "m1").reason
    # Every way in obeys it: the ask, a resting bid, an add to a held market, a catalyst
    for how in ("best", "take", "make"):
        assert "band" in B.entry(0.70, quote, B.Book(100, 100), "m1", how=how).reason
    held = B.Book(100, 90, exposure={"m1": 5.0}, positions=1)
    assert "band" in B.plan(0.70, quote, held, "m1").reason
    assert "band" in B.plan(0.70, quote, B.Book(100, 100), "m1", kind="catalyst").reason
    # Quarter-Kelly still caps the stake when the bar is lower than the edge the stake to win assumes
    saved = C.MIN_EDGE
    try:
        C.MIN_EDGE = 0.0
        thin = B.plan(0.82, quote, B.Book(1000, 1000), "m1")                   # 2 points: quarter-Kelly $25, not $40
        assert thin.ok and abs(thin.stake - 25.0) < 1e-6, thin.as_dict()
    finally:
        C.MIN_EDGE = saved
    # A month at most to the due date (João, 2026-12-07); unknown days are not checked here (the scan is)
    q = B.blend(0.90, 0.80)
    far = B.entry(q, quote, B.Book(100, 100), "m1", days=31)
    assert not far.ok and far.reason == "due in 31 days: past the 30-day limit", far.reason
    assert B.entry(q, quote, B.Book(100, 100), "m1", days=30).ok and B.entry(q, quote, B.Book(100, 100), "m1").ok
    # The shortlist's count line buckets them
    from poly import cli
    assert cli._why_not(short.reason) == "our side priced outside 75-95c" == cli.BAND_WHY
    assert cli._why_not(far.reason) == "due past 30 days" == cli.DAYS_WHY


def test_no_side_spread_and_caps():
    plan = B.plan(0.02, B.Quote(0.09, 0.11), B.Book(100, 100), "m1")         # a No favourite at 90c, we say 98%
    assert plan.ok and plan.side == "NO" and abs(plan.price - 0.90) < 1e-9 and abs(plan.q - 0.98) < 1e-9
    assert plan.notional <= 8.0 + 1e-9 and "8% in one market" in plan.reason   # to win 1% wants $9: the cap binds
    with band_off():
        _caps_and_books(B.Quote(0.59, 0.61))


def _caps_and_books(quote):
    """The spread limit, the ask in a tight book and every cap, on a NO the floor would refuse (our 55%)."""
    wide = B.plan(0.45, B.Quote(0.55, 0.65), B.Book(100, 100), "m1")
    assert not wide.ok and "spread" in wide.reason
    take = B.plan(0.45, B.Quote(0.58, 0.62), B.Book(100, 100), "m1", taker=True)
    assert take.ok and not take.maker and abs(take.price - 0.42) < 1e-9       # a 4-point book: buy NO at the ask
    assert "spread" in B.plan(0.45, B.Quote(0.565, 0.635), B.Book(100, 100), "m1", taker=True).reason   # 7: no
    full = B.Book(100, 100, exposure={str(i): 1.0 for i in range(C.CAP_POSITIONS)}, positions=C.CAP_POSITIONS)
    assert not B.plan(0.45, quote, full, "new").ok and C.CAP_POSITIONS == 40 and C.CAP_DEPLOYED == 1.0
    assert B.plan(0.45, quote, full, "3").ok                                   # adding to a held market is fine
    group = B.Book(100, 100, exposure={"a": 8, "b": 8}, groups={"g": 19.5}, positions=2)
    assert not B.plan(0.45, quote, group, "c", group="g").ok                   # $0.50 left in the group
    p = B.plan(0.45, quote, B.Book(100, 100, catalyst=22.0), "m1", kind="catalyst")
    assert p.ok and p.notional <= 3.0 + 1e-9 and "catalyst" in p.reason        # 25% of NAV in catalysts
    assert p.cost > 0                                                           # a catalyst pays to get out
    assert not B.plan(0.45, quote, B.Book(100, 100, catalyst=24.0), "m1", kind="catalyst").ok   # $1 < 5 shares
    # The server's own 24-hour buying limit (João's max_day_usd): a ticket past it would wait there and go stale
    day = B.plan(0.45, quote, B.Book(100, 100, day_left=2.0), "m1")
    assert day.ok and day.shares == 5 and "server's 24-hour buying limit" in day.reason, day.reason
    day = B.plan(0.45, quote, B.Book(100, 100, day_left=1.0), "m1")
    assert not day.ok and "server's 24-hour buying limit" in day.reason, day.reason
    assert B.plan(0.45, quote, B.Book(100, 100, exposure={"x": 99.0}, positions=1), "m1").ok is False   # 100% deployed


def test_entry_buys_at_the_ask_when_the_edge_there_clears():
    # João, 2026-12-04: "stop waiting for things to fill": the ask first, a resting bid only as the fallback
    lula = B.entry(B.blend(0.03, 0.1735), B.Quote(0.15, 0.197, 0.001, 5, 0.01, 1), B.Book(100, 100), "m1")
    assert lula.ok and not lula.maker and lula.side == "NO" and abs(lula.price - 0.85) < 1e-9 and not lula.take_why
    assert lula.net > C.MIN_EDGE and abs(lula.wins - 1.0) < 0.02, lula.as_dict()   # sized to win 1% of NAV
    q, quote = B.blend(0.30, 0.20), B.Quote(0.19, 0.21, 0.01, 5, 0.05, 1)      # the design example: the fee eats it
    with band_off():
        rest = B.entry(q, quote, B.Book(100, 100), "m1")
        assert rest.ok and rest.maker and rest.price == 0.20 and "under the 4-point minimum" in rest.take_why
        assert not B.entry(q, quote, B.Book(100, 100), "m1", how="take").ok       # --taker: the ask or nothing
    made = B.entry(B.blend(0.03, 0.1735), B.Quote(0.15, 0.197, 0.001, 5, 0.01, 1), B.Book(100, 100), "m1",
                   how="make")
    assert made.ok and made.maker and abs(made.price - 0.804) < 1e-9          # --maker: a tick over the bid


def test_minimum_order_rounding():
    with band_off():
        _minimum_order_rounding()


def _minimum_order_rounding():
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
    """João, 2026-12-08: a held bet rides to the end once the market catches up with our number; it is sold only when a
    fresh look puts the market SELL_GAP or more over our number."""
    quote = B.Quote(0.19, 0.21)
    assert B.review(0.30, quote, "YES")[0] == "HOLD"
    assert B.review(0.22, quote, "YES")[:2] == ("HOLD", 0.0)         # the market came to us: no sale at our number
    assert B.review(0.17, quote, "YES")[:2] == ("HOLD", 0.0)         # 3 points over our number: still held
    verdict, price, edge = B.review(0.16, quote, "YES")             # 4 points over: sold at the bid
    assert verdict == "EXIT" and price == 0.19 and abs(edge + 0.04) < 1e-9
    assert B.review(0.10, quote, "YES")[0] == "EXIT"
    assert B.review(0.10, quote, "NO")[0] == "HOLD"
    gap = C.SELL_GAP
    try:
        C.SELL_GAP = 0.02
        assert B.review(0.17, quote, "YES")[0] == "EXIT" and B.review(0.185, quote, "YES")[0] == "HOLD"
    finally:
        C.SELL_GAP = gap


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
    assert s["leans"]["No"]["n"] == 1 and s["leans"]["Yes"]["n"] == 1             # Dec 5: No and Yes leans apart
    assert s["leans"]["No"]["brier_ours"] < s["leans"]["No"]["brier_market"]


def test_score_by_how_sure_we_were():
    """João, 2026-12-06: the 75% floor is judged on real results. Forecasts (bet or not) and bets, by our number for
    the side (the blend), against the crowd's."""
    fc = [{"market": "1", "q_blind": 0.10, "p_mid": 0.30},                       # blend 18%: our No 82%
          {"market": "2", "q_blind": 0.90, "q_informed": 0.97, "q_blend": 0.95, "p_mid": 0.70, "p_reveal": 0.80},
          {"market": "3", "q_blind": 0.30, "q_informed": 0.40, "p_mid": 0.20},   # blend 29%: our Yes 29%
          {"market": "4", "q_blind": 0.10, "p_mid": 0.30},                       # a 50/50 resolution: no side
          {"market": "5", "q_blind": 0.10, "p_mid": 0.30}]                       # not resolved
    outs = {"1": 0.0, "2": 1.0, "3": 0.0, "4": 0.5}
    fb = SC.forecast_bands(fc, outs)
    assert set(fb) == {"75-90%", "90%+", "under 60%"}, fb
    assert fb["75-90%"]["n"] == 1 and fb["75-90%"]["happened"] == 1 and abs(fb["75-90%"]["crowd"] - 0.70) < 1e-9
    assert abs(fb["75-90%"]["ours"] - (1 - B.blend(0.10, 0.30))) < 1e-9
    assert abs(fb["75-90%"]["paper"] - (1 / 0.70 - 1)) < 1e-9 and fb["under 60%"]["paper"] == -1
    assert abs(fb["90%+"]["ours"] - 0.95) < 1e-9 and abs(fb["90%+"]["crowd"] - 0.80) < 1e-9   # the price it was sized at
    assert fb["90%+"]["brier_ours"] < fb["90%+"]["brier_crowd"]
    assert SC.band_order() == ["under 60%", "60-75%", "75-90%", "90%+"] and SC.band_of(0.75) == "75-90%"
    tix = [{"id": "a", "ts": "2026-12-05T10:00:00Z", "market": "1", "side": "NO", "action": "BUY", "mode": "live",
            "status": "filled", "shares": 10, "fill_price": 0.70, "fee": 0.0, "q": 0.82, "mid": 0.70},
           {"id": "b", "ts": "2026-12-05T10:00:00Z", "market": "3", "side": "YES", "action": "BUY", "mode": "live",
            "status": "filled", "shares": 10, "fill_price": 0.20, "fee": 0.0, "q": 0.29, "mid": 0.20},
           {"id": "c", "ts": "2026-12-05T10:00:00Z", "market": "6", "side": "YES", "action": "BUY", "mode": "live",
            "status": "filled", "shares": 5, "fill_price": 0.80, "fee": 0.0, "q": 0.92, "mid": 0.80},
           {"id": "d", "ts": "2026-12-05T10:00:00Z", "market": "7", "side": "YES", "action": "BUY", "mode": "live",
            "status": "filled", "shares": 4, "fill_price": 0.75, "fee": 0.0, "q": 0.80, "mid": 0.75},
           {"id": "e", "ts": "2026-12-05T11:00:00Z", "market": "7", "side": "YES", "action": "SELL", "mode": "live",
            "status": "filled", "shares": 4, "fill_price": 0.85, "fee": 0.0},
           {"id": "f", "ts": "2026-12-05T10:00:00Z", "market": "8", "side": "YES", "action": "BUY", "mode": "paper",
            "status": "filled", "shares": 4, "fill_price": 0.75, "fee": 0.0, "q": 0.80, "mid": 0.75},
           {"id": "g", "ts": "2026-12-05T10:00:00Z", "market": "9", "side": "YES", "action": "BUY", "mode": "live",
            "status": "filled", "shares": 4, "fill_price": 0.75, "fee": 0.0},
           {"id": "h", "ts": "2026-12-05T10:00:00Z", "market": "10", "side": "YES", "action": "BUY", "mode": "live",
            "status": "open", "shares": 4, "price": 0.75, "fee": 0.0, "q": 0.80, "mid": 0.75}]
    marks = {"6": [("2026-12-05T09:00:00Z", 0.70), ("2026-12-05T12:00:00Z", 0.85)]}
    bb = SC.bet_bands(tix, outs, marks, mode="live")
    assert set(bb) == {"75-90%", "under 60%", "90%+"}, bb                       # no paper, no unfilled, no q: no band
    hi = bb["75-90%"]                                                           # market 1 resolved, market 7 sold
    assert hi["bets"] == 2 and hi["settled"] == 2 and hi["resolved"] == 1 and hi["won"] == 1 and hi["open"] == 0
    assert abs(hi["pnl"] - (3.0 + 0.4)) < 1e-9 and abs(hi["staked"] - 10.0) < 1e-9
    assert abs(hi["we_expected"] - 0.82) < 1e-9 and abs(hi["crowd_expected"] - 0.70) < 1e-9
    assert abs(bb["under 60%"]["pnl"] + 2.0) < 1e-9 and bb["under 60%"]["pnl_per_dollar"] == -1
    top = bb["90%+"]
    assert top["open"] == 1 and top["clv_n"] == 1 and abs(top["clv"] - 0.05) < 1e-9 and top["pnl_per_dollar"] is None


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
    fav = dict(mid=0.85)                                # the funnel keeps a market whose favourite is at 75-95c
    assert S.eligible(mk(1, "Will X win?", ["Politics"], **fav), NOW) == (True, "")
    assert S.eligible(mk(1, "Lakers vs Celtics", ["NBA"], **fav), NOW)[1] == "lane sports"
    assert S.eligible(mk(1, "Will Anthropic release a model?", ["Tech"], **fav), NOW)[1] == "recused (our maker)"
    # Dec 7: a politics market that resolves on an odds site's hourly odds follows those markets (any lane).
    odds = mk(1, "Le Pen's French presidential odds dip to 40% by December 31?", ["Politics"],
              desc="Resolves Yes if Marine Le Pen's hourly odds value on PredictionMarketOdds.com is 40% or below.")
    assert S.eligible(odds, NOW)[1] == "a market on another market's odds or price", S.eligible(odds, NOW)
    cap = mk(1, "Will Jensen Huang be named NVIDIA's next CEO and Nvidia's market cap be above $4T at the end of 2026?",
             ["Tech"])
    assert S.eligible(cap, NOW)[1] == "a market on another market's odds or price", S.eligible(cap, NOW)
    assert S.eligible(mk(1, "Will Le Pen win the 2027 French presidential election?", ["Politics"], **fav),
                      NOW) == (True, "")
    # João, 2026-12-07: the strange markets go (Bitcoin, counts of tweets, sports); politics, tech, society stay
    assert S.eligible(mk(1, "q", ["Esports"], **fav), NOW)[1] == "lane esports"
    assert S.eligible(mk(1, "q", ["Mentions"], feeType="mentions_fees", **fav), NOW)[1] == "lane mentions"
    for q, tags in (("Will Elon Musk post 400-424 tweets from December 5 to December 12, 2026?", ["Tech", "Elon"]),
                    ("Will Donald Trump post 150+ Truth Social posts this week?", ["Politics"]),
                    ("Will Trump post <40 times on Truth Social?", ["Politics"]),
                    ("Who will be the #1 searched person on Google this year?", ["Culture"])):
        assert S.eligible(mk(1, q, tags, **fav), NOW)[1] == "a count of posts or searches", q
    assert S.eligible(mk(1, "Will Trump post a video of the parade?", ["Politics"], **fav), NOW) == (True, "")
    # The big markets: $10,000 traded in the last 7 days
    assert S.eligible(mk(1, "q", ["Politics"], volume1wk=9999.0, **fav), NOW)[1] == "under $10,000 traded in 7 days"
    # The favourite at 75-95c, either side: Yes at 85 or No at 85 (Yes at 15); not a coin flip, not a near-certainty
    assert S.eligible(mk(1, "q", ["Politics"], mid=0.15), NOW) == (True, "")
    for mid in (0.5, 0.7, 0.97, 0.03):
        assert S.eligible(mk(1, "q", ["Politics"], mid=mid), NOW)[1] == "favourite outside 75-95c", mid
    # Due within a month: its scheduled end, or the earlier date its question names
    assert S.eligible(mk(1, "q", ["Politics"], days=31, **fav), NOW)[1] == "due outside 1-30 days"
    assert S.eligible(mk(1, "q", ["Politics"], days=0.5, **fav), NOW)[1] == "due outside 1-30 days"
    assert S.eligible(mk(1, "q", ["Politics"], days=29, **fav), NOW) == (True, "")
    soon = datetime.fromtimestamp(NOW + 20 * 86400, timezone.utc)
    formed = mk(1, f"Next government formed by {soon:%B} {soon.day}, {soon.year}?", ["Politics"], days=200, **fav)
    assert S.eligible(formed, NOW) == (True, "") and 19 < (S.due(formed, NOW) - NOW) / 86400 < 21, S.due(formed, NOW)
    assert S.due(mk(1, f"Will it pass by {soon:%B} {soon.day}?", ["Politics"], days=5), NOW) == S._time(iso(5))
    assert S.eligible(mk(1, "q", ["Politics"], spread=0.08, **fav), NOW)[1] == "spread too wide"
    assert S.eligible(mk(1, "q", ["Politics"], desc="short", **fav), NOW)[1] == "no written rules"
    assert S.eligible(mk(1, "q", ["Politics"], closed=True), NOW)[1] == "not open"
    # Finance events are in (João, Dec 4: "why are finance out?"); anything that follows a price is not; crypto is out
    fin, cry = dict(feeType="finance_fees", **fav), dict(feeType="crypto_fees", **fav)
    assert S.eligible(mk(1, f"Will Apple announce a stock split by {DEADLINE}?", ["Finance"], **fin), NOW) == (True, "")
    assert S.eligible(mk(1, "Will Coinbase list Monad by December 31?", ["Crypto"], **cry), NOW)[1] == "lane crypto"
    assert S.eligible(mk(1, "Will November 2026 CPI MoM be 0.0%?", ["Economy"], **fin), NOW) == (True, "")   # data
    for q, kw in (("Will NVIDIA close above $200 on December 31?", fin), ("Fed decision in December?", fin),
                  ("Will the Fed cut rates by 25 bps?", fin), ("Bitcoin above 120,000 on December 5?", cry),
                  ("Will Bitcoin hit $150k by December 31?", cry), ("Bitcoin Up or Down on December 5?", cry),
                  ("Will Tesla reach a $2T market cap?", fin),
                  ("Will the Swiss National Bank make no change to the SNB policy rate at the December meeting?", fin),
                  ("Will the Bank of Brazil make no change to the target for the Selic rate?", fin)):
        why = "finance that follows another market" if kw is fin else "lane crypto"
        assert S.eligible(mk(1, q, ["Finance"], **kw), NOW)[1] == why, q
    # The funnel's stages count what each one keeps, in João's order
    ms = [mk(1, "q", ["Politics"], **fav), mk(2, "q", ["NBA"], **fav), mk(3, "q", ["Politics"], volume1wk=10.0, **fav),
          mk(4, "q", ["Politics"], mid=0.5), mk(5, "q", ["Politics"], days=60, **fav),
          mk(6, "q", ["Politics"], spread=0.1, **fav), mk(7, "q", ["Politics"], closed=True)]
    assert S.funnel_counts(ms, NOW) == [6, 5, 4, 3, 2, 1] and len(S.FUNNEL) == 6


def test_question_dates():
    """The date a question names, read the way its deadline reads ("by December 31", "before 2027", "in January")."""
    import calendar
    now = float(calendar.timegm((2026, 12, 7, 19, 0, 0)))
    day = lambda y, m, d: float(calendar.timegm((y, m, d, 23, 59, 59)))
    cases = {"Next Israeli government formed by December 31, 2026?": [day(2026, 12, 31)],
             "Taylor Swift pregnant before 2027?": [day(2026, 12, 31)],
             "Will X happen by January 15?": [day(2027, 1, 15)],          # the year nearest to now
             "Will it happen on 14th of December?": [day(2026, 12, 14)],
             "Will Kast win the runoff on Dec. 14?": [day(2026, 12, 14)],
             "Will the Dec 1 vote be certified by Dec 20?": [day(2026, 12, 1), day(2026, 12, 20)],
             "Will Y be confirmed before March?": [day(2027, 2, 28)],
             "Will Z resign before January?": [day(2026, 12, 31)],
             "Will A happen by the end of January 2027?": [day(2027, 1, 31)],
             "Will there be 10000 measles cases in the U.S. in 2026?": [day(2026, 12, 31)],
             "Will the court issue a decision by Friday?": [],              # "decision" is not December
             "Will May release a new album?": [], "Who will win in 2028?": [day(2028, 12, 31)]}
    for q, want in cases.items():
        assert S.named_dates(q, now) == want, (q, S.named_dates(q, now))
    end = "2027-07-01T00:00:00Z"
    assert S.due({"endDate": end, "question": "Next Israeli government formed by December 31, 2026?"}, now) == \
        day(2026, 12, 31)
    # A past date never brings it in; a question date within a month past the scheduled end leaves the end standing
    assert S.due({"endDate": end, "question": "Will the Dec 1 vote stand?"}, now) == S._time(end)
    assert S.due({"endDate": "2026-12-20T00:00:00Z", "question": "Will it pass by Dec 24?"}, now) == \
        S._time("2026-12-20T00:00:00Z")
    # Dec 8: a question date more than a month past the scheduled end decides (the end is a placeholder the venue
    # extends: a No cannot settle before the question's own deadline), so the market falls out of the 30-day funnel
    aoc = {"endDate": "2026-12-31T12:00:00Z", "question": "Will Alexandria Ocasio-Cortez announce a Presidential run "
                                                           "before 2028?"}
    assert S.due(aoc, now) == day(2027, 12, 31), S.due(aoc, now)
    assert S.due({"endDate": "2026-12-20T00:00:00Z", "question": "Will it pass by Jan 10?"}, now) == \
        S._time("2026-12-20T00:00:00Z")
    assert S.due({"endDate": "2026-12-20T00:00:00Z", "question": "Will it pass by Feb 28?"}, now) == day(2027, 2, 28)
    assert S.eligible({**mk(1, aoc["question"], ["Politics"], mid=0.85), "endDate": aoc["endDate"]}, now)[1] == \
        "due outside 1-30 days"
    assert S.due({"question": "by Dec 20"}, now) is None
    # The blind sheet gives the seats the question's own date when it comes first: their clock for a hazard rate
    far = {"id": "1", "endDate": end, "question": "Next Israeli government formed by December 31, 2026?"}
    sh = S.sheet(far, None, now)
    assert sh["due"] == "2026-12-31" and sh["days_to_due"] == 24.2 and sh["days_left"] == 205.2, sh
    assert "resolves 2027-07-01 (205.2 days) · the question's own date: 2026-12-31 (24.2 days)" in S.render([sh])
    assert "due" not in S.sheet({**far, "endDate": "2027-01-01T05:00:00Z"}, None, now)     # a time zone apart: no


def test_no_weather_market_is_put_on_an_agenda_forecast_or_bought():
    """João, 2026-12-06: "from now on dont trade weather markets". Weather is the weather itself (temperature, rain,
    snow, storms, heat or cold, climate records), read from the words, the resolution source or Polymarket's weather
    fee category; the disease counts in that category are not weather. Names that only sound like it stay in."""
    wx = dict(feeType="weather_fees")
    temp = mk(1, "Will the highest temperature in Paris be 2°C on December 7?", ["Weather", "Daily Temperature"], **wx)
    weather = [
        temp,
        mk(2, "Will it snow in Chicago on New Year's Eve 2026?", ["Weather", "Snow", "Precipitation"], **wx),
        mk(3, "42-43°F", ["Weather"], **wx),                                        # a bucket's own title
        mk(4, "Will a Category 4 hurricane make landfall in Florida by December 31?", ["Politics"]),
        mk(5, "Will 2026 be the hottest year on record?", ["Climate"]),
        mk(6, "Will NOAA declare La Niña conditions by January 15?", ["Science"]),
        mk(7, "Will the Thames freeze over by January 31?", ["Weather & Science"], **wx),   # the category decides
        mk(8, "Will the Thames freeze over by January 31?", ["Weather"]),                   # no fee: its tag does
        mk(9, "Will London see 2 inches by Friday?", ["Politics"],
           resolutionSource="https://aviationweather.gov/api/data/metar?ids=EGLL"),          # the source decides
        mk(10, "Will it happen in Tokyo?", ["Tokyo Daily Weather"]),
        mk(11, "Will Typhoon Hagupit make landfall in the Philippines?", ["Geopolitics"]),
    ]
    for m in weather:
        assert S.weather(m), m["question"]
        assert S.lane(m) == "weather" and S.eligible(m, NOW) == (False, S.WEATHER_WHY), m["question"]
    fav = dict(mid=0.85)
    not_weather = [
        mk(20, f"Will there be at least 9000 measles cases in the U.S. by {DEADLINE}?",
           ["Weather", "Pandemics", "Measles"], **wx, **fav),
        mk(21, f"Hantavirus pandemic by {DEADLINE}?", ["Weather", "Pandemics"], **wx, **fav),
        mk(22, f"AI data center in space by {DEADLINE_Y}?", ["Tech", "Weather", "SpaceX"], feeType="tech_fees",
           **fav),
        mk(23, f"Will Russia and Ukraine sign a ceasefire by {DEADLINE}?", ["Ukraine"], **fav),
        mk(24, f"Will 'Snow White' gross $100m domestic by {DEADLINE}?", ["Movies"], **fav),
        mk(25, f"Will Roman Storm of Tornado Cash be pardoned by {DEADLINE}?", ["Politics"], **fav),
        mk(26, f"Will Turkey sign for Eurofighter Typhoon jets by {DEADLINE}?", ["Geopolitics"], **fav),
        mk(27, f"Will Snowflake announce a stock buyback by {DEADLINE}?", ["Earnings"], feeType="finance_fees", **fav),
        mk(28, "Will Taylor Swift top triple j's Hottest 100?", ["Music"], **fav),
        mk(29, "Will the brain-computer bill pass the Senate?", ["Politics"], **fav),
    ]
    for m in not_weather:
        assert not S.weather(m), m["question"]
        assert S.eligible(m, NOW) == (True, ""), (m["question"], S.eligible(m, NOW))
    assert S.lane(not_weather[0]) == S.lane(not_weather[1]) == "science" and S.lane(not_weather[2]) == "tech"
    assert "science" in C.LANES and "weather" not in C.LANES
    hurricanes = mk(30, "Will Miami Hurricanes win the 2027 CFP National Championship?", ["NCAA"],
                    feeType="sports_fees_v3")
    assert S.lane(hurricanes) == "sports" and S.eligible(hurricanes, NOW)[1] == "lane sports"
    # Never on an agenda, held or not: a held weather market rides to its settlement (no review, no new money)
    politics = [mk(40 + i, f"Will bill {i} pass by {DEADLINE}?", ["Politics"], **fav) for i in range(3)]
    agenda, counts = S.pick(politics + weather, n=10, now=NOW, keep=("1", "40"), skip=("2",))
    assert "40" in [m["id"] for m in agenda] and not {m["id"] for m in agenda} & {m["id"] for m in weather}
    assert counts[S.WEATHER_WHY] == len(weather) and counts["held"] == 1, counts
    # The snapshot records the flag; a row sealed before it (no flag) is read from its lane and words
    snap = S.snapshot(politics + weather + not_weather, agenda, "s")
    assert snap["markets"]["1"]["weather"] is True and snap["markets"]["20"]["weather"] is False
    assert S.weather_row(snap["markets"]["1"]) and not S.weather_row(snap["markets"]["20"])
    assert S.weather_row({"lane": "weather", "question": "Will there be at least 9000 measles cases?"})
    assert S.weather_row({"lane": "culture", "question": "Will the highest temperature in Paris be 2°C?"})
    assert not S.weather_row({"lane": "politics", "question": "Will the bill pass?", "slug": "bill"})


def test_weather_markets_are_dropped_and_refused_from_the_command_line():
    """The agenda leaves weather out; `size` and `forecast` refuse one; an EVENT scan drops a held one; the daily scan
    says the held ones ride to their settlement."""
    journal = TMP / "noweather"
    session = "20261206-1341"
    env = {**os.environ, "POLY_JOURNAL": str(journal)}

    def sh(*args, ok=True):
        r = subprocess.run([sys.executable, "-m", "poly", *args], capture_output=True, text=True, env=env,
                           cwd=Path(__file__).parent)
        if ok and r.returncode != 0:
            raise AssertionError(f"poly {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
        return r.returncode, r.stdout + r.stderr

    (journal / "ledger").mkdir(parents=True, exist_ok=True)
    (journal / "ledger" / "tickets.jsonl").write_text(json.dumps(
        {"id": "20261205-1343:7596470:1", "session": "20261205-1343", "market": "7596470", "lane": "weather",
         "question": "Will the highest temperature in Paris be 2°C on December 7?", "side": "NO", "action": "BUY",
         "status": "filled", "shares": 10, "price": 0.70, "fill_price": 0.70, "mode": "paper"}) + "\n")
    wx = dict(feeType="weather_fees")
    ms = [mk(300 + i, f"Will thing {i} happen by {DEADLINE}?", [lane], event=f"b{i}", mid=0.85)
          for i, lane in enumerate(("Politics", "Pop Culture", "Tech", "Ukraine"))]
    ms += [mk(7596470, "Will the highest temperature in Paris be 2°C on December 7?", ["Weather"], mid=0.3, **wx),
           mk(7596471, "Will the highest temperature in Paris be 3°C on December 7?", ["Weather"], mid=0.3, **wx),
           mk(7598262, "Will it snow in Chicago on New Year's Eve 2026?", ["Weather", "Snow"], mid=0.4, **wx)]
    fixture = TMP / "gamma-noweather.json"
    fixture.write_text(json.dumps(ms))
    _, out = sh("scan", "--from", str(fixture), "--session", session, "--n", "10", "--all-held")
    assert "Agenda 4: 0 held, 4 through the funnel" in out and f"{S.WEATHER_WHY} 3" in out, out   # the held one too
    sheets = (journal / "research" / session / "markets.md").read_text()
    assert "temperature" not in sheets and "snow" not in sheets
    assert "1 weather: no council re-estimates them, they ride to their settlement" in out, out
    snap = sealed.unseal(journal / "ledger" / "sealed" / f"{session}.sealed")
    assert sorted(snap["agenda"]) == ["300", "301", "302", "303"] and snap["markets"]["7596470"]["weather"] is True
    code, out = sh("size", "--market", "7596470", ok=False)
    assert code != 0 and "a weather market. Nothing is sized or bought" in out, out
    code, out = sh("forecast", "--market", "7596470", "--seats", "Actuary=0.2,Quant=0.25", ok=False)
    assert code != 0 and "never forecast or traded" in out, out
    assert not (journal / "ledger" / "forecasts.jsonl").exists()
    _, out = sh("scan", "--from", str(fixture), "--markets", "7596470", "--session", "20261206-2000")
    assert "dropped market 7596470: a weather market: it rides to its settlement" in out, out
    assert "No market left to re-estimate" in out


def test_sheet_is_a_whitelist_and_pick_takes_the_funnel_soonest_due_first():
    m = mk(3, "Will the bill pass the Senate?", ["Politics"], extraPriceField=0.4321)
    sh = S.sheet(m, ["Other outcome"], NOW)
    blob = json.dumps(sh)
    for bad in ("0.4321", "0.4221", "0.4421", "bestBid", "outcomePrices", "volume", "liquidity", "extraPriceField",
                "oneDayPriceChange", "lastTradePrice"):
        assert bad not in blob, bad
    assert sh["lane"] == "politics" and sh["other_outcomes"] == ["Other outcome"] and sh["outcomes"] == ["Yes", "No"]
    # Rules often count only what happens "between market creation and the date" (Dec 4: three seats asked for it)
    assert f"created {iso(-5)[:10]} · resolves {iso(10)[:10]}" in S.render([sh]), S.render([sh])
    fav = dict(mid=0.85)
    ms = [mk(i, f"Politics {i}", ["Politics"], event="ev", **fav) for i in range(1, 6)]
    ms += [mk(10 + i, f"Esports {i}", ["Esports"], **fav) for i in range(3)]
    ms += [mk(20, "Culture", ["Pop Culture"], **fav), mk(30, "Sports", ["NBA"], **fav)]
    agenda, counts = S.pick(ms, n=6, now=NOW)
    lanes = [S.lane(m) for m in agenda]
    assert len(agenda) == 3 and lanes.count("politics") == 2 and "culture" in lanes   # two per event at most
    assert counts["lane esports"] == 3 and counts["lane sports"] == 1 and counts["a third market of one event"] == 3
    assert all(m["_via"] == "funnel" for m in agenda)
    held, _ = S.pick(ms, n=1, now=NOW, keep=("30",))
    assert [m["id"] for m in held] == ["30"] and held[0]["_via"] == "held"      # held markets due come first
    agenda, counts = S.pick(ms, n=4, now=NOW, skip=("20",))                      # a held market not due never joins
    assert "20" not in [m["id"] for m in agenda] and counts["held, not due for review"] == 1
    # João, 2026-12-06: "when analyzing start from the closest to end markets": the soonest due first, the busiest
    # (7-day volume) first among those due the same day, and the agenda comes back in that order
    soon = [mk(60 + i, f"Will vote {i} pass?", ["Politics"], days=d, **fav)     # no question date: due at the end
            for i, d in enumerate((29, 3, 12))]
    agenda, counts = S.pick(soon, n=1, now=NOW)
    assert [m["id"] for m in agenda] == ["61"] and counts["past the agenda's size"] == 2, counts
    agenda, _ = S.pick(soon, n=3, now=NOW, keep=("60",))
    assert [m["id"] for m in agenda] == ["61", "62", "60"], [m["id"] for m in agenda]
    quiet, busy = (mk(70 + k, f"Will motion {k} pass?", ["Politics"], days=8.2, volume1wk=v, **fav)
                   for k, v in ((0, 20_000.0), (1, 90_000.0)))
    assert [m["id"] for m in S.pick([quiet, busy], n=2, now=NOW)[0]] == ["71", "70"]
    # A market a council forecast lately that has barely moved waits behind the fresh ones
    agenda, _ = S.pick(soon, n=2, now=NOW, settled=("61",))
    assert [m["id"] for m in agenda] == ["62", "60"], [m["id"] for m in agenda]
    agenda, _ = S.pick(soon, n=3, now=NOW, settled=("61",))
    assert agenda[0]["id"] == "61" and agenda[0]["_via"] == "settled"
    # A market whose question names an earlier date than its scheduled end is due on that date
    day = datetime.fromtimestamp(NOW + 2 * 86400, timezone.utc)
    early = mk(80, f"Will the cabinet be sworn in by {day:%B} {day.day}, {day.year}?", ["Politics"], days=90, **fav)
    assert [m["id"] for m in S.pick(soon + [early], n=2, now=NOW)[0]] == ["80", "61"]
    snap = S.snapshot(ms + [early], agenda, "s", now=NOW)
    assert snap["markets"]["1"]["mid"] == 0.85 and snap["markets"]["1"]["fee_rate"] == 0.01
    assert snap["markets"]["80"]["due"] < snap["markets"]["80"]["end"] and snap["markets"]["1"]["volume7d"] > 0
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


def test_paper_sell_above_the_mid_rests_then_fills_at_its_limit():
    """Dec 4: a paper maker SELL at 0.09 was booked at the mid 0.08. Now it rests and fills only at its limit."""
    from poly import cli
    for path in (C.TICKETS, C.MARKS):
        if path.exists():
            path.unlink()
    L.append(C.TICKETS, {"id": "s1", "market": "9", "side": "NO", "action": "BUY", "status": "filled", "shares": 10,
                         "fill_price": 0.06, "mode": "paper"})
    t0 = time.time()
    L.append(C.TICKETS, {"id": "s2", "market": "9", "side": "NO", "action": "SELL", "status": "open", "shares": 10,
                         "price": 0.09, "mode": "paper", "maker": True,
                         "expires": datetime.fromtimestamp(t0 + 3600, timezone.utc).isoformat().replace("+00:00", "Z")})
    assert L.resting(L.tickets()[-1]) == 10 and "9" in {m for m, _ in L.account(L.tickets(), {})["positions"]}
    time.sleep(1.1)
    L.append(C.MARKS, {"market": "9", "mid": 0.915, "bid": 0.90, "ask": 0.93})     # NO bid 0.07: not yet
    assert cli._paper_fills() == "" and L.tickets()[-1]["status"] == "open"
    L.append(C.MARKS, {"market": "9", "mid": 0.905, "bid": 0.90, "ask": 0.91})     # NO bid 0.09: filled
    assert "1 filled" in cli._paper_fills()
    t = L.tickets()[-1]
    assert t["status"] == "filled" and t["fill_price"] == 0.09
    acct = L.account(L.tickets(), {})
    assert not acct["positions"] and abs(acct["realized"] - 10 * (0.09 - 0.06)) < 1e-9
    L.append(C.TICKETS, {"id": "s3", "market": "8", "side": "YES", "action": "SELL", "status": "open", "shares": 5,
                         "price": 0.5, "mode": "paper",
                         "expires": datetime.fromtimestamp(t0 - 60, timezone.utc).isoformat().replace("+00:00", "Z")})
    assert "1 expired" in cli._paper_fills() and L.tickets()[-1]["status"] == "expired"


def test_the_scorecard_scores_our_last_number_against_the_crowd_on_the_same_markets():
    """Dec 6: the card printed "our Brier score nan": the one resolved market never reached phase 2, so it had a blind
    number and no blend. Each resolved market is scored on our last number for it (blend, else informed, else blind)
    beside the crowd's price on the same markets."""
    from poly import score as SC
    fc = [{"market": "1", "q_blind": 0.7, "p_mid": 0.6},                                   # blind only: resolved Yes
          {"market": "2", "q_blind": 0.2, "q_informed": 0.3, "q_blend": 0.35, "p_mid": 0.4},  # sized: resolved No
          {"market": "3", "q_blind": 0.5, "p_mid": 0.5}]                                   # still open
    s = SC.summary(fc, {"1": 1, "2": 0})
    v = s["ours_vs_crowd"]
    assert v["n"] == 2, v
    assert abs(v["ours"] - ((0.7 - 1) ** 2 + 0.35 ** 2) / 2) < 1e-9, v
    assert abs(v["crowd"] - ((0.6 - 1) ** 2 + 0.4 ** 2) / 2) < 1e-9, v


def test_stats_card():
    from poly import card as K
    for path in (C.TICKETS, C.MARKS, C.FORECASTS, K.NAV):
        if path.exists():
            path.unlink()
    L.append(C.FORECASTS, {"id": "s9:1", "session": "s9", "market": "1", "question": "Will the bill pass the Senate?",
                           "q_blind": 0.30, "q_informed": 0.35, "end": iso(10)})
    L.append(C.FORECASTS, {"id": "s9:2", "session": "s9", "market": "2", "question": "Will Vitality win?",
                           "q_blind": 0.50, "decision": "PASS: edge 2.0 points after costs"})
    L.append(C.TICKETS, {"id": "s9:1:1", "session": "s9", "market": "1", "side": "YES", "action": "BUY",
                         "status": "filled", "shares": 10, "price": 0.24, "fill_price": 0.25, "mode": "paper",
                         "question": "Will the bill pass the Senate?"})
    time.sleep(1.1)
    L.append(C.MARKS, {"market": "1", "mid": 0.30, "bid": 0.29, "ask": 0.31})
    out = K.make({"mode": "paper"}, TMP / "cards", record=True)
    d = out["data"]
    assert abs(d["nav"] - (100 - 2.5 + 3.0)) < 1e-9 and abs(d["open_pnl"] - 0.5) < 1e-9
    assert [m["verb"] for m in d["moves"]] == ["Bought", "Passed"] and d["positions"][0]["ours"] == 0.35
    page = out["html"].read_text()
    assert "Open bets" in page and "Us <b>35%</b>" in page and "+$0.50" in page, page
    assert "Crowd <b>25%</b> at buy → <b>30%</b> now" in page, page      # the crowd when we bought, and now
    assert L.rows(K.NAV)[-1]["nav"] == round(d["nav"], 4)
    # The NAV line: the start, then each Lisbon day's last NAV; nothing is drawn on day 1.
    assert "NAV at the end of each day" not in page
    noon = datetime.now(K.LOCAL).replace(hour=12, minute=0, second=0, microsecond=0)
    for minute, v in ((0, 99.0), (1, 98.0)):                              # two cards on day 2: the later one counts
        t = (noon + timedelta(days=1, minutes=minute)).astimezone(timezone.utc)
        L.append(K.NAV, {"ts": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "nav": v, "mode": "paper"})
    d3 = K.build({"mode": "paper"}, (noon + timedelta(days=2)).timestamp())
    assert [round(v, 2) for _, v in d3["navs"]] == [100.0, 100.5, 98.0, 100.5], d3["navs"]
    assert "NAV at the end of each day since" in K.page(d3)
    assert [K._pct(x) for x in (0.075, 0.06, 0.93, 0.9997)] == ["7.5%", "6%", "93%", ">99.9%"]
    # A later council revises our number: the card shows the one the bet was sized on, then the new one.
    L.append(C.FORECASTS, {"id": "s10:1", "session": "s10", "market": "1", "q_blind": 0.38, "q_informed": 0.40})
    assert "Us <b>35%</b> → <b>40%</b>" in K.page(K.build({"mode": "paper"}))
    # A correction inside the buying council counts too: the bet was sized on the first number.
    L.append(C.FORECASTS, {"id": "s9:1", "q_informed": 0.31, "q_informed_first": 0.35})
    L.append(C.FORECASTS, {"id": "s10:1", "q_informed": 0.35})
    assert "Us <b>35%</b></span>" in K.page(K.build({"mode": "paper"}))   # back where it was sized: one number
    # Dec 4: the first live card left out the order resting on the exchange, called the chair's pass "too close to the
    # crowd", and lost the names that hold a comma ("1,000+"), so two passes fell back to their raw questions.
    for path in (C.TICKETS, C.FORECASTS):
        path.unlink()
    C.DECISIONS.parent.mkdir(parents=True, exist_ok=True)
    keep = C.DECISIONS.read_text() if C.DECISIONS.exists() else None
    C.DECISIONS.write_text("| Market | Ours |\n| Exchange of 1,000+ by Dec 15, 7373957 | 25% |\n"
                           "| Lula names a justice by Dec 31, 2423671 | 5% |\n")
    later = (datetime.now(timezone.utc) + timedelta(hours=8)).strftime("%Y-%m-%dT%H:%M:%SZ")
    L.append(C.TICKETS, {"id": "s11:2423671:1", "session": "s11", "market": "2423671", "side": "NO", "action": "BUY",
                         "status": "open", "shares": 9.96, "price": 0.803, "mode": "live", "expires": later,
                         "question": "Will Lula announce a nominee?"})
    L.append(C.FORECASTS, {"id": "s11:7373957", "session": "s11", "market": "7373957", "q_blind": 0.25,
                           "question": "Russia x Ukraine major prisoner exchange?",
                           "decision": "PASS (chair): the edge sits on the floor [the tool: TRADE maker NO]"})
    d = K.build({"mode": "live", "start_cash": 100})
    assert [(m["verb"], m["name"]) for m in d["moves"]] == [("Bid", "Lula names a justice by Dec 31"),
                                                            ("Passed", "Exchange of 1,000+ by Dec 15")], d["moves"]
    assert d["moves"][0]["why"] == f"$8.00 resting until {later[11:16]} UTC" and d["moves"][1]["why"] == "the chair passed"
    page = K.page(d)
    assert "$8.00 resting until" in page and "the chair passed" in page and "too close" not in page
    # Dec 7: a review's SELL rested at our number and the card drew nothing; a pass under the floor read "passed".
    L.append(C.TICKETS, {"id": "s11:7588117:3", "session": "s11", "market": "7588117", "side": "NO", "action": "SELL",
                         "status": "open", "shares": 8.66, "price": 0.989, "mode": "live", "expires": later,
                         "question": "Will P vs BQP be solved by December 31, 2026?"})
    L.append(C.FORECASTS, {"id": "s11:5730983", "session": "s11", "market": "5730983", "q_blind": 0.24,
                           "question": "Pedro Sánchez out as PM of Spain by January 15, 2027?",
                           "decision": "PASS: our NO 68.9%: under the 75% floor"})
    d = K.build({"mode": "live", "start_cash": 100})
    sell = [m for m in d["moves"] if m["verb"] == "Selling"]
    assert len(sell) == 1 and sell[0]["why"] == f"8.66 sh at 98.9¢ until {later[11:16]} UTC", d["moves"]
    assert [m["why"] for m in d["moves"] if m["verb"] == "Passed"][-1] == "under the 75% floor", d["moves"]
    assert "8.66 sh at 98.9¢" in K.page(d)
    if keep is None:
        C.DECISIONS.unlink()
    else:
        C.DECISIONS.write_text(keep)
    # Leave no live order resting behind: the end-to-end live test counts the orders resting in this same journal.
    for path in (C.TICKETS, C.FORECASTS):
        path.unlink()


def test_card_lists_each_held_bet_a_council_re_checked():
    """Dec 8: João asked whether the council reviews the open bets. The card showed a review only where our number
    moved (the Huang pardon, 98.5% → 98.8%); the measles bet, re-checked to the same 94%, showed nothing. A held bet a
    council re-checked and kept is listed under Today, its number moved or not; one it did not re-check is not."""
    from poly import card as K
    for path in (C.TICKETS, C.MARKS, C.FORECASTS, K.NAV):
        if path.exists():
            path.unlink()
    for i in (1, 2, 3):
        q = f"Will thing {i} happen by {DEADLINE}?"
        L.append(C.FORECASTS, {"id": f"20261208-0046:{i}", "session": "20261208-0046", "market": str(i), "question": q,
                               "q_blind": 0.02, "q_informed": 0.015 if i == 1 else 0.06, "end": iso(20)})
        L.append(C.TICKETS, {"id": f"20261208-0046:{i}:1", "session": "20261208-0046", "market": str(i), "side": "NO",
                             "action": "BUY", "status": "filled", "shares": 10, "price": 0.9, "fill_price": 0.9,
                             "mode": "paper", "question": q})
    for i, q_inf in ((1, 0.012), (2, 0.06)):          # the next council re-checks two of the three and keeps both
        L.append(C.FORECASTS, {"id": f"20261208-1342:{i}", "session": "20261208-1342", "market": str(i),
                               "q_blind": 0.013, "q_informed": q_inf, "decision": "HOLD NO (edge +4.6 points)"})
    d = K.build({"mode": "paper"})
    assert [(m["verb"], m["why"]) for m in d["moves"]] == [("Reviewed", "kept · ours 98.5% → 98.8%"),
                                                           ("Reviewed", "kept · ours still 94%")], d["moves"]
    page = K.page(d)
    assert "kept · ours 98.5% → 98.8%" in page and "only when a council re-checks the bet" in page, page
    for path in (C.TICKETS, C.FORECASTS):
        path.unlink()


def test_card_shows_a_bet_that_settled_since_the_last_card():
    """Dec 10: the Mamdani No settled won mid-council and simply left the open bets: the card had no line to say where
    it went, and no record of bets won and lost. A bet settled since the previous council's card is listed under
    Today with what it made (this council's own earlier card does not hide it); one settled before that card counts
    only in the record."""
    from poly import card as K
    for path in (C.TICKETS, C.MARKS, C.FORECASTS, C.OUTCOMES, K.NAV):
        if path.exists():
            path.unlink()
    assert K._record_line({}) == "No bet has settled yet."
    for i, q in ((21, "Will A be named by December 31?"), (22, "Will B happen by December 31?"),
                 (23, "Will C happen by December 31?")):
        L.append(C.FORECASTS, {"id": f"20261208-0046:{i}", "session": "20261208-0046", "market": str(i), "question": q,
                               "q_blind": 0.03, "q_informed": 0.03, "end": iso(20)})
        L.append(C.TICKETS, {"id": f"20261208-0046:{i}:1", "session": "20261208-0046", "market": str(i), "side": "NO",
                             "action": "BUY", "status": "filled", "shares": 10, "price": 0.9, "fill_price": 0.9,
                             "mode": "paper", "question": q})
    L.append(C.OUTCOMES, {"market": "22", "outcome": 1.0, "ts": "2026-12-09T10:00:00Z"})     # lost, before the last card
    card = {"nav": 100.0, "cash": 73.0, "invested": 27.0, "realized": 0.0, "mode": "paper"}
    L.append(K.NAV, {**card, "session": "20261209-1341", "ts": "2026-12-09T15:00:00Z"})
    L.append(C.FORECASTS, {"id": "20261210-1342:21", "session": "20261210-1342", "market": "21", "q_blind": 0.01,
                           "q_informed": 0.01, "decision": "HOLD NO (edge +4.0 points)"})
    L.append(K.NAV, {**card, "session": "20261210-1342", "ts": "2026-12-10T15:00:00Z"})      # this council's first card
    L.append(C.OUTCOMES, {"market": "21", "outcome": 0.0, "ts": "2026-12-10T15:01:08Z"})     # won, mid-council
    d = K.build({"mode": "paper"})
    assert [(m["verb"], m["name"], m["side"], round(m["amount"], 2)) for m in d["moves"]] == [
        ("Won", "A be named by December 31", "NO", 1.0)], d["moves"]
    assert [p["market"] for p in d["positions"]] == ["23"], d["positions"]
    page = K.page(d)
    assert "Bets settled: 1 won, 1 lost (−$8.00)." in page and ">Won<" in page and "+$1.00" in page, page
    assert "Blind first pass (every market the council forecast, bets or not)" in page, page   # the screen...
    assert "bets resolved" not in page, page                                                     # ...not the bets
    assert K._record_line({**d["record"], "sold": 2, "sold_pnl": 0.3}).endswith("Sold before the end: 2 (+$0.30).")
    for path in (C.TICKETS, C.FORECASTS, C.OUTCOMES, K.NAV):
        path.unlink()


def test_selling_98c_bets_to_fund_a_bet_short_of_cash():
    """João, 2026-12-08: "sell automatically when it gets to 98c ... it frees money for other bets", then his pick
    "Sell 98c+ only to fund a new bet". The planner says what cash alone blocks; held bets bidding 98c+ are sold for it,
    the highest bid first, whole, at the server's 98c ceiling (filling at the bids over it); the rest ride to the end."""
    from poly import cli
    quote = B.Quote(0.14, 0.16, fee_rate=0.0)                # our NO side bids 84c, asks 86c
    roomy = B.Book(nav=100.0, cash=100.0)
    rich = B.plan(0.05, quote, roomy, "9", taker=True)
    assert rich.ok and rich.binding != "cash" and abs(rich.want - rich.stake) < 1e-9 and rich.room >= rich.stake
    poor = B.plan(0.05, quote, B.Book(nav=100.0, cash=5.0), "9", taker=True)
    assert poor.ok and poor.binding == "cash" and abs(poor.room - 5.0) < 1e-9, poor
    assert abs(poor.want - rich.stake) < 1e-9 and "(capped by cash)" in poor.reason   # $5 now; the full stake wanted
    broke = B.plan(0.05, quote, B.Book(nav=100.0, cash=2.0), "9", taker=True)         # under the minimum order
    assert not broke.ok and broke.binding == "cash" and abs(broke.want - rich.stake) < 1e-9, broke
    # The held bets: two bid 98c+ (the dearer sold first), one does not, one has an order resting on it.
    acct = {"positions": {("1", "NO"): {"shares": 10.0, "kind": "hold", "question": "Will A happen?"},
                          ("2", "NO"): {"shares": 8.0, "kind": "hold", "question": "Will B happen?"},
                          ("3", "YES"): {"shares": 9.0, "kind": "hold", "question": "Will C happen?"},
                          ("4", "NO"): {"shares": 7.0, "kind": "hold", "question": "Will D happen?"}}}
    tix = [{"id": f"s:{i}:1", "market": str(i), "side": side, "action": "BUY", "token": f"t{i}", "condition_id": f"0x{i}",
            "slug": f"m-{i}", "question": f"Will {c} happen?", "fee_rate": 0.0, "fee_exp": 1.0}
           for i, side, c in ((1, "NO", "A"), (2, "NO", "B"), (3, "YES", "C"), (4, "NO", "D"))]
    books = {"t1": [("0.981", "4"), ("0.98", "100")], "t2": [("0.99", "3"), ("0.97", "50")],
             "t3": [("0.95", "100")], "t4": [("0.995", "100")]}
    saved = L.tickets, S.fetch_book, cli._busy
    L.tickets = lambda path=None: tix
    S.fetch_book = lambda token: {"bid": max(float(p) for p, _ in books[token]),
                                  "bids": [{"price": p, "size": z} for p, z in books[token]]}
    cli._busy = lambda market: [{"id": "x"}] if str(market) == "4" else []
    try:
        cands = cli._recyclable(acct, "9")
    finally:
        L.tickets, S.fetch_book, cli._busy = saved
    assert [(c["market"], c["bid"]) for c in cands] == [("2", 0.99), ("1", 0.981)], cands
    assert abs(cands[0]["now"] - 3 * 0.99) < 1e-9 and abs(cands[0]["rests"] - 5) < 1e-9   # 5 rest for want of bids
    assert abs(cands[1]["now"] - (4 * 0.981 + 6 * 0.98)) < 1e-9 and cands[1]["rests"] == 0
    # Recorded: whole bets, the dearer first, until the need is met; limits at the server's 98c ceiling.
    for path in (C.TICKETS,):
        if path.exists():
            path.unlink()
    got = cli._recycle("20261209-1341", 5.0, "9", cands, True, True, 8.0)
    sold = [t for t in L.tickets() if t.get("why") == "RECYCLE"]
    assert len(sold) == 1 and sold[0]["market"] == "2" and sold[0]["price"] == C.EXECUTOR_PRICE_MAX == 0.98, sold
    assert sold[0]["shares"] == 8.0 and sold[0]["action"] == "SELL" and sold[0]["post_only"] is False
    assert sold[0]["token"] == "t2" and sold[0]["fund"] == "9" and abs(got - (2.97 + 5 * 0.98)) < 1e-9
    assert cli._recycling() == sold                      # resting: `size` waits for it before buying
    got = cli._recycle("20261209-1341", 20.0, "9", cands, True, False, 8.0)       # paper: filled at the bid
    paper = [t for t in L.tickets() if t.get("why") == "RECYCLE" and t.get("mode") == "paper"]
    assert [(t["market"], t["fill_price"]) for t in paper] == [("2", 0.99), ("1", 0.981)], paper
    C.TICKETS.unlink()


def test_review_sales_stay_inside_the_servers_ceiling():
    """João's server places no order over 98c (EXECUTOR.md price_max): an exit is limited at 98c, where it fills at the
    bids over it. A bet the market has caught up with is held (sold first when a new bet needs the cash)."""
    from poly import cli
    from poly import executor as X
    assert C.EXECUTOR_PRICE_MAX == X.DEFAULTS["price_max"] and C.RECYCLE_AT >= C.EXECUTOR_PRICE_MAX
    assert B.review(0.012, B.Quote(0.013, 0.017, tick=0.001), "NO")[:2] == ("HOLD", 0.0)  # our NO 98.8%, the market's 98.5%
    assert cli._ceiling("EXIT", 0.985)[:2] == ("EXIT", 0.98) and "fills at the bids over it" in cli._ceiling("EXIT", 0.985)[2]
    assert cli._ceiling("EXIT", 0.93) == ("EXIT", 0.93, "") and cli._ceiling("HOLD", 0.0) == ("HOLD", 0.0, "")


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
    d0 = json.loads(clock.CLOCK.read_text())
    clock.CLOCK.write_text(json.dumps({**d0, "start": time.time() - 600}))
    clock.lap(stage="scan")
    d1 = json.loads(clock.CLOCK.read_text())
    d1["stages"][0][1] -= 300                                          # the scan started 5 minutes ago
    clock.CLOCK.write_text(json.dumps(d1))
    clock.lap(stage="research")
    assert clock.stop().startswith("Think time:") and clock.stop() == clock.stop()
    out = clock.stop()
    assert "Stages: 5m 00s before the first · scan 5m 00s · research 0m 00s" in out, out
    assert clock.done() == "council lock released"
    assert "lock held until" in clock.start()                           # a released lock is free again
    assert held["token"] != json.loads((clock.STATE / "session.lock.json").read_text())["token"]
    # The wide daily council: the blind pass by 75 minutes, then phase 2 one market at a time until 180
    d = json.loads(clock.CLOCK.read_text())
    assert json.loads((clock.STATE / "session.lock.json").read_text())["until_ts"] > time.time() + 190 * 60
    clock.CLOCK.write_text(json.dumps({**d, "start": time.time() - 80 * 60}))
    assert "PHASE 2" in clock.lap() and "forecast --collect" in clock.lap()
    clock.CLOCK.write_text(json.dumps({**d, "start": time.time() - 181 * 60}))
    assert "No new market" in clock.lap()
    clock.CLOCK.write_text(json.dumps({**d, "start": time.time() - 16 * 60, "depth": "EVENT"}))
    assert "CLOSE: sealed finals" in clock.lap()                         # an EVENT council keeps its short floor
    assert clock.done() == "council lock released"
    assert "lock held until" in clock.start("EVENT")                    # an EVENT council's lock lapses sooner
    until = json.loads((clock.STATE / "session.lock.json").read_text())["until_ts"]
    assert time.time() + 45 * 60 < until < time.time() + 55 * 60 and clock.done() == "council lock released"


# ---- the command line, end to end, offline ----

def run(*args, ok=True):
    r = subprocess.run([sys.executable, "-m", "poly", *args], capture_output=True, text=True,
                       env={**os.environ, "POLY_JOURNAL": str(TMP / "cli")}, cwd=Path(__file__).parent)
    if ok and r.returncode != 0:
        raise AssertionError(f"poly {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
    return r.stdout + r.stderr


def test_cli_session_end_to_end():
    ms = [mk(1, "Will the bill pass the Senate?", ["Politics"], mid=0.8321),
          mk(2, f"Will the minister resign by {DEADLINE}?", ["Politics"], mid=0.2468, spread=0.02),
          mk(3, "Will the album top the chart?", ["Pop Culture"], mid=0.8543),
          mk(4, "Lakers vs Celtics", ["NBA"], mid=0.5)]
    fixture = TMP / "gamma.json"
    fixture.write_text(json.dumps(ms))
    out = run("scan", "--from", str(fixture), "--session", "20261204-1400", "--n", "3")
    sheets = (TMP / "cli" / "research" / "20261204-1400" / "markets.md").read_text()
    for price in ("0.8321", "83.2", "0.2468", "24.7", "0.7532", "75.3", "0.8543", "85.4", "0.8221", "0.8421"):
        assert price not in out and price not in sheets, price                  # phase 1 sees no price
    assert "Agenda 3: 0 held, 3 through the funnel" in out and "lane sports 1" in out, out
    assert "→ 3 kept topics" in out and "→ 3 the favourite priced 75-95c" in out, out   # the funnel, stage by stage
    cards = TMP / "cli" / "ledger" / "censor" / "20261204-1400" / "cards.jsonl"
    cards.parent.mkdir(parents=True, exist_ok=True)
    cards.write_text(json.dumps({"id": 1, "market": "2", "claim": "The minister survived a confidence vote on 1 "
                                 "December.", "source": "https://news.example/x", "date": "2026-12-01"}) + "\n" +
                     json.dumps({"id": 2, "market": "2", "claim": "It trades around 25c after the vote.",
                                 "source": "https://x.example", "date": "2026-12-01"}) + "\n")
    out = run("lint")
    assert "2 cards, 1 clean, 1 held (card 2: sealed-price)" in out and "25c" not in out
    assert "blind folder" not in out and (TMP / "cli" / "research" / "20261204-1400" / "cards.clean.jsonl").exists()
    out = run("forecast", "--market", "2", "--seats", "Actuary=0.05,Beat reporter=4,Rules lawyer=0.06,"
              "Short-seller=0.03,Quant=0.05", "--why", "form and map pool")
    assert f"Will the minister resign by {DEADLINE}?: 5.0%" in out and "0.2468" not in out, out
    out = run("status")
    assert "cash $100.00" in out and "0.24" not in out
    out = run("reveal", "--market", "2")
    assert "mid 0.247" in out and "ours 5.0%" in out
    # Our 5% on Yes is a No we rate 88% after the blend, priced 75c: in the band (a Yes we rated 37% is the 25c side)
    assert "TRADE maker NO" in run("size", "--market", "2", "--maker"), "--maker rests a bid"
    assert "outside the 75-95c band" in run("size", "--market", "2", "--q-informed", "0.37")
    out = run("size", "--market", "2", "--record")
    assert "TRADE taker NO" in out, out                     # the edge clears at the ask: bought now
    run("forecast", "--market", "3", "--seats", "Actuary=0.97,Beat reporter=0.97,Rules lawyer=0.96,Short-seller=0.97,"
        "Quant=0.97", "--why", "chart data")
    out = run("size", "--market", "3", "--record", "--chair-pass", "a rules flag the tool cannot see")
    assert "TRADE" in out and "PASS (chair): a rules flag the tool cannot see" in out, out   # the chair overrides
    assert "No ticket written" in out, out
    assert '"market": "3"' not in (TMP / "cli" / "ledger" / "tickets.jsonl").read_text()
    rows = [json.loads(x) for x in (TMP / "cli" / "ledger" / "forecasts.jsonl").read_text().splitlines()]
    assert any(str(r.get("decision", "")).startswith("PASS (chair): a rules flag") for r in rows)
    assert "needs the reason" in run("size", "--market", "3", "--chair-pass", " ", ok=False)
    out = run("status", "--sighted")
    assert "2 NO" in out, out
    out = run("review", "--market", "2", "--q-informed", "0.24")
    assert "HOLD" in out and "SELL" not in out, out         # the market came to our number: the bet rides on
    out = run("review", "--market", "2", "--q-informed", "0.40")
    assert "EXIT" in out, out                               # the market 4+ points over our number: sold
    out = run("review", "--market", "2", "--q-informed", "0.02", "--record")
    assert "HOLD" in out, out
    out = run("correct", "--market", "2", "--q-informed", "0.10", "--why", "a fact the research missed")
    assert "informed 2.0% -> 10.0%" in out and "No ticket written" in out, out
    out = run("past", "--market", "2")
    assert "No earlier council saw market 2" in out, out
    out = run("size", "--market", "1", ok=False)
    assert "phase 1 comes first" in out
    out = run("score")                                      # markets 2 and 3 (the chair's pass is still scored)
    assert "Forecasts: 2" in out and "dumb baseline" in out, out
    assert "By how sure we were" in out and "bets 75-90%: 1 for $" in out and "1 open" in out, out
    out = run("score", "--blind")
    assert "Forecasts: 2" in out and "Money" not in out and "baseline" not in out
    run("pause", "--reason", "test")
    assert "PAUSED: test" in run("status") and "PAUSED" in run("size", "--market", "2", ok=False)
    run("resume")
    assert "PAUSED" not in run("status")


# ---- live mode: the executor (João's computer) and the cloud's fills ----

from poly import executor as X  # noqa: E402
from poly import live as LV  # noqa: E402

X.HOME = TMP / "executor-home"          # never the real ~/.poly-executor


def at(hours: float) -> str:
    return LV.iso(NOW + hours * 3600)


def ticket(tid, action="BUY", side="YES", price=0.40, shares=10.0, made=-0.5, ends=7.5, **kw):
    t = {"id": tid, "ts": at(made), "market": "77", "question": "Will the bill pass?", "slug": "bill",
         "condition_id": "0xc1", "side": side, "action": action, "price": price, "shares": shares,
         "post_only": True, "maker": True, "expires": at(ends), "mode": "live", "status": "open"}
    t.update(kw)
    return t


def trade(hours, size, price, outcome=0, side="BUY", cond="0xc1"):
    return {"ts": NOW + hours * 3600, "condition_id": cond, "outcome_index": outcome, "token": "",
            "side": side, "price": price, "size": size}


def test_live_match_books_fills_from_public_trades():
    a = ticket("A")
    fills = [trade(-0.4, 4, 0.40), trade(-0.3, 9, 0.40, outcome=1), trade(-0.3, 9, 0.40, side="SELL"),
             trade(-0.3, 9, 0.45), trade(-2, 9, 0.39), trade(-0.3, 9, 0.39, cond="0xother")]
    rows = LV.match([a], fills, NOW)
    assert rows == [{"id": "A", "status": "partial", "filled_shares": 4.0, "fill_price": 0.4, "fee": 0.0}], rows
    fills.append(trade(-0.2, 6, 0.39))
    rows = LV.match([a], fills, NOW)
    assert rows[0]["status"] == "filled" and abs(rows[0]["fill_price"] - 0.394) < 1e-9
    assert LV.match([{**a, **rows[0]}], fills, NOW) == []                       # nothing changed: no row
    b = ticket("B", made=-10, ends=-2)
    assert LV.match([b], [], NOW) == [{"id": "B", "status": "expired", "filled_shares": 0.0}]
    c = ticket("C", cancelled_at=at(-0.1), status="cancel")
    assert LV.match([c], [trade(-0.4, 2, 0.40)], NOW)[0]["status"] == "filled"
    d = ticket("D", post_only=False, maker=False, fee_rate=0.05, fee_exp=1.0)
    row = LV.match([d], [trade(-0.4, 10, 0.40)], NOW)[0]
    assert abs(row["fee"] - 0.05 * 0.4 * 0.6) < 1e-9
    gone = ticket("gone", made=-1.0, shares=8.69, cancelled_at=at(-0.30), status="cancel")      # Dec 5, P vs BQP
    again = ticket("again", made=-0.29, shares=8.66)
    rows = {r["id"]: r for r in LV.match([gone, again], [trade(-0.28, 8.66, 0.40)], NOW)}
    assert rows["gone"]["status"] == "canceled" and rows["again"]["status"] == "filled", rows
    late = ticket("late", made=-1.0, cancelled_at=at(-0.9), status="cancel")      # no replacement: 20 minutes
    assert LV.match([late], [trade(-0.5, 10, 0.40)], NOW)[0]["status"] == "canceled"
    assert LV.match([late], [trade(-0.85, 10, 0.40)], NOW)[0]["status"] == "filled"
    old, new = ticket("old", made=-1.0, shares=5), ticket("new", made=-0.5, shares=5)
    rows = {r["id"]: r for r in LV.match([new, old], [trade(-0.2, 5, 0.40)], NOW)}
    assert rows["old"]["filled_shares"] == 5 and "new" not in rows             # one trade fills one ticket
    s = ticket("S", action="SELL", side="NO", price=0.60)
    rows = LV.match([s], [trade(-0.2, 3, 0.59, outcome=1, side="SELL"), trade(-0.2, 3, 0.61, outcome=1,
                                                                                side="SELL")], NOW)
    assert rows[0]["filled_shares"] == 3 and rows[0]["fill_price"] == 0.61     # a sell fills at its limit or above
    synced = L.latest([a, {"id": "A", "ts": at(-0.1), "status": "partial", "filled_shares": 4.0}])[0]
    assert synced["ts"] == a["ts"] and synced["updated"] == at(-0.1)           # a ticket keeps its decision time
    assert LV.match([synced], fills, NOW)[0]["filled_shares"] == 10            # so earlier fills still count


def test_live_account_reserves_resting_orders():
    tix = [ticket("open"), ticket("part", status="partial", filled_shares=4.0, fill_price=0.40),
           ticket("gone", made=-10, ends=-1), ticket("cut", cancelled_at=at(-0.1), status="cancel"),
           {**ticket("paper"), "mode": "paper", "status": "filled", "fill_price": 0.40}]
    acct = L.account(tix, {}, start=50.0, mode="live", now=NOW)
    assert abs(acct["cash"] - (50 - 1.6)) < 1e-9 and acct["positions"][("77", "YES")]["shares"] == 4.0
    assert abs(acct["reserved"] - (10 + 6) * 0.40) < 1e-9                       # open 10 + the partial's 6 left
    bk = L.sizing_book(acct)
    assert abs(bk.cash - (48.4 - 6.4)) < 1e-9 and abs(bk.exposure["77"] - (1.6 + 6.4)) < 1e-9
    assert L.account(tix, {}, mode="paper")["positions"][("77", "YES")]["shares"] == 10.0   # books never mix


def test_status_finds_a_live_order_in_the_public_book():
    from poly import cli
    real = S.fetch_book
    S.fetch_book = lambda token: {"bids": [{"price": "0.4", "size": "25"}, {"price": "0.39", "size": "3"}],
                                  "asks": [{"price": "0.42", "size": "4"}]}
    try:
        assert cli._book_check(ticket("in", token="501"), NOW) == " · in the public book"
        assert "holds only 4 of its 10" in cli._book_check(ticket("ask", "SELL", price=0.42, token="501"), NOW)
        assert "not in the public book yet (" in cli._book_check(ticket("new", price=0.41, made=-0.1, token="5"), NOW)
        assert "NOT in the public book" in cli._book_check(ticket("old", price=0.41, token="501"), NOW)
        crossed = cli._book_check(ticket("cross", price=0.42, made=-0.1, token="501"), NOW)  # Dec 5, P vs BQP
        assert "would cross" in crossed and "re-run `size --live`" in crossed, crossed
        assert cli._book_check({**ticket("paper", token="501"), "mode": "paper"}, NOW) == ""
        taken = ticket("take", price=0.43, token="501", post_only=False, maker=False)
        assert "bought at the ask" in cli._book_check(taken, NOW)               # filled at once: look in the wallet

        def down(token):
            raise TimeoutError
        S.fetch_book = down
        assert "unreadable (TimeoutError)" in cli._book_check(ticket("x", token="501"), NOW)
    finally:
        S.fetch_book = real


def test_executor_plan_rules():
    cfg = {**X.DEFAULTS, "wallet": "0xW"}
    live = {"mode": "live", "wallet": "0xw"}
    good, stale = ticket("good"), ticket("stale", made=-4)
    late, big = ticket("late", ends=0.05), ticket("big", price=0.90, shares=20)
    band, ours = ticket("band", price=0.99), ticket("ours", question="Will Anthropic ship Claude 6?")
    sell = ticket("sell", action="SELL")
    acts = {t["id"]: (k, why) for k, t, why in X.plan([good, stale, late, big, band, ours, sell], live, {}, NOW, cfg)}
    assert acts["good"][0] == "place" and acts["sell"][0] == "place"
    for tid in ("stale", "late", "big", "band", "ours"):
        assert acts[tid][0] == "skip", (tid, acts[tid])
    acts = {t["id"]: k for k, t, _ in X.plan([good, sell], {**live, "paused": "test"}, {}, NOW, cfg)}
    assert acts == {"good": "wait", "sell": "place"}                            # a pause stops buys only
    assert [k for k, _, _ in X.plan([good], {"mode": "paper"}, {}, NOW, cfg)] == ["wait"]
    assert "not this executor's wallet" in X.plan([good], {**live, "wallet": "0xother"}, {}, NOW, cfg)[0][2]
    spent = {"x": {"order_id": "1", "action": "BUY", "notional": 57.0, "placed": NOW - 3600}}
    assert [k for k, _, _ in X.plan([good], live, spent, NOW, cfg)] == ["wait"]  # the daily limit
    mine = {"good": {"order_id": "9", "open": True}}
    acts = X.plan([{**good, "status": "cancel", "cancelled_at": at(0)}], live, mine, NOW, cfg)
    assert [k for k, _, _ in acts] == ["cancel", "check"]
    assert X.on_tick(0.4567, 0.01, "BUY") == X.Decimal("0.45") and X.on_tick(0.4567, 0.001, "SELL") == X.Decimal("0.457")


def test_executor_never_buys_a_weather_market():
    """The last line: João's server refuses to buy a weather market whatever the ticket says (its lane, its words, or
    the exchange's own question), and still sells a held one. Its pattern is the council's."""
    assert X.WEATHER.pattern == C.WEATHER and X.WEATHER.flags & re.I
    cfg = {**X.DEFAULTS, "wallet": "0xW"}
    live = {"mode": "live", "wallet": "0xw"}
    temp = ticket("temp", question="Will the highest temperature in Paris be 2°C on December 7?")
    lane = ticket("lane", lane="weather")
    sell = ticket("sell", action="SELL", side="NO", question="Will the highest temperature in Paris be 2°C on Dec 7?")
    acts = {t["id"]: (k, why) for k, t, why in X.plan([temp, lane, sell, ticket("good")], live, {}, NOW, cfg)}
    assert acts["temp"] == ("skip", "a weather market (João: no weather markets)") and acts["lane"][0] == "skip"
    assert acts["sell"][0] == "place" and acts["good"][0] == "place", acts

    class Rainy(FakeExchange):
        def market(self, market_id):
            return {**super().market(market_id), "question": "Will it rain in London on December 8?", "slug": "rain"}
    ex, orders = Rainy(), {}
    X.place(ticket("liar"), ex, orders, live=True, now=NOW)                    # the ticket's words look harmless
    assert ex.placed == [] and "weather" in orders["liar"]["skipped"]
    X.place(ticket("out", action="SELL", side="NO", price=0.55, shares=6), ex, orders, live=True, now=NOW)
    assert ex.placed and ex.placed[-1][1] == "SELL"                             # a held one may still be sold
    (X.HOME / "orders.json").unlink(missing_ok=True)


def test_executor_keeps_the_band_the_floor_and_the_day_limit():
    """The last line for João's rules (2026-12-06/07): his server never buys a side priced outside 75-95c, one the
    council rated under 75%, nor in a market due more than 30 days out. A sale always passes, and so does an older
    ticket without the fields."""
    assert X.SIDE_PRICE_BAND == C.SIDE_PRICE_BAND and X.MIN_SIDE_PROB == C.SIDE_PRICE_BAND[0]
    assert X.MAX_DAYS == C.DAYS_BAND[1]
    cfg = {**X.DEFAULTS, "wallet": "0xW"}
    live = {"mode": "live", "wallet": "0xw"}
    day = 24                                            # hours; `due` is the market's due date, `market_end` its end
    tix = [ticket("low", q=0.60), ticket("sure", q=0.80), ticket("edge", q=0.75), ticket("old"),
           ticket("junk", q="n/a"), ticket("cheap", q=0.9, mid=0.15), ticket("dear", q=0.99, mid=0.97),
           ticket("fav", q=0.9, mid=0.85), ticket("lo", q=0.8, mid=0.75),
           {**ticket("far", q=0.9), "market_end": at(31 * day)}, {**ticket("near", q=0.9), "market_end": at(29 * day)},
           {**ticket("soon", q=0.9, mid=0.8), "market_end": at(200 * day), "due": at(20 * day)},
           {**ticket("out", action="SELL", side="NO", q=0.30, mid=0.2), "market_end": at(46 * day)}]
    acts = {t["id"]: (k, why) for k, t, why in X.plan(tix, live, {}, NOW, cfg)}
    assert acts["low"] == ("skip", "the council rates this side 60.0%: under the 75% floor (João)"), acts["low"]
    assert acts["cheap"] == ("skip", "this side is priced 15.0c: outside the 75-95c band (João)"), acts["cheap"]
    assert acts["dear"][0] == "skip" and "97.0c" in acts["dear"][1], acts["dear"]
    assert acts["far"] == ("skip", "the market is due in 31 days: past the 30-day limit (João)"), acts["far"]
    assert all(acts[k][0] == "place" for k in ("sure", "edge", "old", "junk", "fav", "lo", "near", "soon", "out")), acts


class FakeExchange:
    def __init__(self, held=6.666, cash=50.0, cross=False, book=(0.44, 0.47)):
        self.placed, self.cancelled, self.held_, self.cash_, self.cross = [], [], held, cash, cross
        self.bid, self.ask = book

    def closed_only(self):
        return False

    def cash(self):
        return self.cash_

    def held(self, asset, v2):
        return self.held_

    def market(self, market_id):
        return {"condition_id": "0xc1", "yes": "Y", "no": "N", "v2": False, "question": "Will the bill pass?",
                "slug": "bill", "open": True, "tick": 0.01, "min_size": 5.0}

    def book(self, asset):
        return {"bid": self.bid, "ask": self.ask, "tick": 0.01, "min_size": 5.0}

    def place(self, asset, action, price, size, post_only, expiration):
        self.placed.append((asset, action, str(price), str(size), post_only, expiration))
        if self.cross and len(self.placed) == 1:
            return {"ok": False, "code": "post_only_would_cross", "message": "would cross"}
        return {"ok": True, "order_id": f"o{len(self.placed)}", "status": "LIVE"}

    def cancel(self, order_id):
        self.cancelled.append(order_id)
        return True, ""

    def order(self, order_id):
        return {"status": "MATCHED", "matched": 10.0, "size": 10.0}


def test_executor_places_cancels_and_checks():
    ex, orders = FakeExchange(), {}
    X.place(ticket("b", price=0.4567, shares=10.129), ex, orders, live=False, now=NOW)
    assert ex.placed == [] and orders == {}                                      # a dry run places nothing
    X.place(ticket("b", price=0.4567, shares=10.129), ex, orders, live=True, now=NOW)
    asset, action, price, size, post_only, expiration = ex.placed[-1]
    assert (asset, action, price, size, post_only) == ("Y", "BUY", "0.45", "10.12", True)
    assert expiration == int(LV.ts(ticket("b")["expires"])) + 60 and orders["b"]["open"]
    X.place(ticket("s", action="SELL", side="NO", price=0.555, shares=8), ex, orders, live=True, now=NOW)
    assert ex.placed[-1][:4] == ("N", "SELL", "0.56", "6.66")                    # never sells more than held
    X.place(ticket("tiny", shares=4), ex, orders, live=True, now=NOW)
    assert "minimum" in orders["tiny"]["skipped"]
    X.place(ticket("poor", price=0.50, shares=29), FakeExchange(cash=10.0), orders, live=True, now=NOW)
    assert "poor" not in orders                                                  # no cash: waits, not recorded
    ex2 = FakeExchange(cross=True, book=(0.30, 0.38))
    X.place(ticket("x", price=0.385), ex2, orders, live=True, now=NOW)
    assert ex2.placed[-1][2] == "0.37" and orders["x"]["price"] == 0.37          # moved our way: one tick inside
    X.place(ticket("far", price=0.60, post_only=False), ex, orders, live=True, now=NOW)
    assert "through the market's mid" in orders["far"]["skipped"]                # no sweeping a thin book
    X.check("b", ex, orders)
    assert orders["b"]["open"] is False and orders["b"]["status"] == "MATCHED"
    X.cancel({"id": "s"}, ex, orders, live=True, why="test")
    assert ex.cancelled == ["o2"] and orders["s"]["open"] is False

    class Dies(FakeExchange):
        def place(self, *a):
            raise TimeoutError("the connection dropped")
    try:
        X.place(ticket("lost"), Dies(), orders, live=True, now=NOW)
        raise AssertionError("the error must reach run(), which logs it")
    except TimeoutError:
        pass
    assert orders["lost"]["uncertain"] and X.load("orders.json", {})["lost"]["uncertain"]
    acts = X.plan([ticket("lost")], {"mode": "live", "wallet": "0xw"}, orders, NOW, {**X.DEFAULTS, "wallet": "0xW"})
    assert [k for k, _t, _w in acts if k == "place"] == []                      # never placed twice
    (X.HOME / "orders.json").unlink(missing_ok=True)


def test_executor_reads_the_journal_with_git_only():
    def g(*a, cwd):
        subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)
    origin, work, clone = TMP / "origin.git", TMP / "work", TMP / "clone"
    g("init", "--bare", "-q", str(origin), cwd=TMP)
    g("init", "-q", str(work), cwd=TMP)
    for k, v in (("user.email", "t@example.org"), ("user.name", "t")):
        g("config", k, v, cwd=work)
    (work / "README").write_text("main\n")
    g("add", ".", cwd=work)
    g("commit", "-qm", "main", cwd=work)
    g("branch", "-M", "main", cwd=work)
    g("remote", "add", "origin", str(origin), cwd=work)
    g("push", "-q", "origin", "main", cwd=work)
    g("clone", "-q", str(origin), str(clone), cwd=TMP)
    cfg = {**X.DEFAULTS, "repo": str(clone)}
    (X.HOME / "orders.json").unlink(missing_ok=True)
    assert X.read_journal(cfg)[:2] == ([], {})                                   # no journal branch yet
    g("checkout", "-qb", "claude/poly-journal", cwd=work)
    ledger = work / "poly_journal" / "ledger"
    ledger.mkdir(parents=True)
    (ledger / "tickets.jsonl").write_text(json.dumps(ticket("t1")) + "\n" + json.dumps({"id": "t1", "status": "cancel"})
                                          + "\n")
    (work / "poly_journal" / "state.json").write_text(json.dumps({"mode": "live", "wallet": "0xw"}))
    g("add", ".", cwd=work)
    g("commit", "-qm", "journal", cwd=work)
    g("push", "-q", "origin", "claude/poly-journal", cwd=work)
    tickets, state, note = X.read_journal(cfg)
    assert note == "" and state["mode"] == "live" and tickets[0]["status"] == "cancel" and tickets[0]["price"] == 0.4
    assert not (clone / "poly_journal").exists()                                 # the working tree is untouched
    tickets, state, note = X.read_journal({**cfg, "branch": "nope"})
    assert "fetch failed" in note
    with open(ledger / "tickets.jsonl", "a") as f:                               # a run, end to end, on a fake exchange
        f.write(json.dumps(ticket("t2")) + "\n")
    g("commit", "-qam", "t2", cwd=work)
    g("push", "-q", "origin", "claude/poly-journal", cwd=work)
    X.save("config.json", {"repo": str(clone), "wallet": "0xW", "session_address": "0x" + "cd" * 20})
    fake = FakeExchange()
    real = X.session_client, X.Exchange, X.geoblock
    X.session_client, X.Exchange = (lambda cfg: None), (lambda client: fake)
    X.geoblock = lambda: {"blocked": False, "where": "SE (AB)"}                 # no network in tests
    try:
        X.main(["run"])
        assert fake.placed == [] and "t2" not in X.load("orders.json", {})
        X.main(["run", "--live"])
        assert len(fake.placed) == 1 and X.load("orders.json", {})["t2"]["open"]
        X.main(["run", "--live"])
        assert X.load("orders.json", {})["t2"]["status"] == "MATCHED" and len(fake.placed) == 1
        with open(ledger / "tickets.jsonl", "a") as f:                           # Polymarket refuses this location:
            f.write(json.dumps(ticket("t3")) + "\n")                             # nothing placed, the run fails loudly
        g("commit", "-qam", "t3", cwd=work)
        g("push", "-q", "origin", "claude/poly-journal", cwd=work)
        X.geoblock = lambda: {"blocked": True, "where": "US (IA)"}
        assert X.main(["run", "--live"]) == 1 and len(fake.placed) == 1 and "t3" not in X.load("orders.json", {})
        assert "BLOCKED" in (X.HOME / "executor.log").read_text()
        X.geoblock = lambda: None                                                # no answer: the exchange decides
        assert X.main(["run", "--live"]) == 0 and len(fake.placed) == 2 and X.load("orders.json", {})["t3"]["open"]
    finally:
        X.session_client, X.Exchange, X.geoblock = real


def test_executor_keeps_a_linux_key_in_a_private_file():
    from eth_account import Account
    assert X.key_store({}) == ("file" if sys.platform.startswith("linux") else "keychain")
    assert X.key_store({"key_store": "keychain"}) == "keychain"
    acct, other = Account.create(), Account.create()
    secret = "0x" + acct.key.hex().removeprefix("0x")
    X.store_key("file", acct.address, secret)
    path = X.HOME / X.KEY_FILE
    assert oct(path.stat().st_mode & 0o777) == "0o600" and oct(X.HOME.stat().st_mode & 0o777) == "0o700"
    assert X.read_key("file", acct.address) == secret and X.read_key("file", acct.address.lower()) == secret

    def refused(address):
        try:
            X.read_key("file", address)
        except SystemExit as e:
            return str(e)
        raise AssertionError("read_key must refuse")
    assert "does not hold" in refused(other.address)                            # a swapped file is never used
    os.chmod(path, 0o644)
    assert "open to other users" in refused(acct.address)                       # like ssh: a readable key is refused
    os.chmod(path, 0o600)
    X.drop_key("file", acct.address)
    assert not path.exists() and "missing" in refused(acct.address)


def test_executor_setup_stores_the_key_before_it_is_authorized():
    import types
    from eth_account import Account
    seen = {}

    class Owner:
        wallet, wallet_type, fail = "0x" + "ab" * 20, "DEPOSIT_WALLET", True

        def get_trading_approvals_state(self):
            return types.SimpleNamespace(is_fully_approved=True)

        def authorize_session_key(self, address, scopes):
            path = X.HOME / X.KEY_FILE
            seen["stored"] = path.exists() and Account.from_key(path.read_text().strip()).address == address
            if Owner.fail:
                raise ConnectionError("the relayer dropped the request")
            return types.SimpleNamespace(session_key=types.SimpleNamespace(valid_until="2027-06-02T00:00:00Z"))

        def revoke_session_key(self, address):
            seen["revoked"] = address

        def close(self):
            pass

    real = X._owner, X.not_root, sys.modules.get("polymarket")
    sys.modules["polymarket"] = types.SimpleNamespace(SessionKeyKnownScope=types.SimpleNamespace(CLOB="clob"))
    X._owner, X.not_root = (lambda wallet, cfg=None: (Owner(), None)), (lambda: None)
    (X.HOME / "config.json").unlink(missing_ok=True)
    args = types.SimpleNamespace(wallet=Owner.wallet)
    try:
        try:
            X.setup(args)
            raise AssertionError("the failed authorization must reach the user")
        except ConnectionError:
            pass
        assert seen["stored"] and not (X.HOME / X.KEY_FILE).exists()             # stored first, dropped on failure
        assert "session_address" not in X.load("config.json", {})
        Owner.fail = False
        X.setup(args)
        cfg = X.config()
        assert seen["stored"] and cfg["key_store"] == X.key_store({}) and cfg["wallet"] == Owner.wallet
        if cfg["key_store"] == "file":
            assert Account.from_key(X.read_key("file", cfg["session_address"])).address == cfg["session_address"]
        X.setup(args)                                                             # a new key replaces the old one
        assert seen["revoked"] == cfg["session_address"] and X.config()["session_address"] != cfg["session_address"]
        # A new wallet: the old key is revoked first (on the old wallet), and the old wallet's orders are set aside.
        old, Owner.wallet = Owner.wallet, "0x" + "cd" * 20
        try:
            X.setup(types.SimpleNamespace(wallet=Owner.wallet))
            raise AssertionError("a key that trades another wallet must be revoked first")
        except SystemExit as e:
            assert "revoke" in str(e) and old in str(e)
        X.save("config.json", {k: v for k, v in X.load("config.json", {}).items()
                               if k not in ("session_address", "valid_until")})               # what `revoke` leaves
        X.save("orders.json", {"t1": {"open": True, "order_id": "0x1"}})
        X.setup(types.SimpleNamespace(wallet=Owner.wallet))
        assert X.config()["wallet"] == Owner.wallet and X.load("orders.json", None) is None
        assert X.load(f"orders-{old}.json", {})["t1"]["open"]
    finally:
        for f in X.HOME.glob("orders*.json"):
            f.unlink()
        X._owner, X.not_root = real[0], real[1]
        if real[2] is None:
            sys.modules.pop("polymarket", None)
        else:
            sys.modules["polymarket"] = real[2]
        (X.HOME / "config.json").unlink(missing_ok=True)
        (X.HOME / X.KEY_FILE).unlink(missing_ok=True)


def test_executor_cleans_a_pasted_key():
    key = "ab" * 32
    for raw in ("0x" + key, key, "  0x" + key + "  ", '"0x' + key + '"', "\x1b[200~0x" + key + "\x1b[201~",
                "\u200b0x" + key + "\r", "0x" + key.upper(), "\u201c" + key + "\u201d", "'" + key + "'\t"):
        assert X.as_private_key(*X.clean_paste(raw)) == ("0x" + key, ""), repr(raw)
    cases = {"\x16": "Ctrl+V typed ^V", "": "Nothing arrived.", " ".join(["abandon"] * 11 + ["about"]): "12-word",
             "0x" + "cd" * 20: "an address", "0x" + "cd" * 31: "62 hex characters", "0x" + "zz" * 32: "never has",
             "0x" + key[:30] + " " + key[30:] + " extra": "pieces"}
    for raw, said in cases.items():
        got, why = X.as_private_key(*X.clean_paste(raw))
        assert got is None and said in why and "right-click" in why, (raw, why)
        assert not raw.strip() or raw.strip() not in why                      # never the input itself
    assert X.clean_paste("\x16")[1] and not X.clean_paste("0x" + key)[1]


def test_executor_asks_for_the_owner_key_until_it_is_one():
    from eth_account import Account
    key = "0x" + "ab" * 32
    me = Account.from_key(key).address
    answers, said = [], []
    real = X.getpass.getpass, X.owner_of, print
    X.getpass.getpass = lambda prompt="": answers.pop(0)
    X.owner_of = lambda signer, wallet: "DEPOSIT_WALLET" if signer == me and wallet == "0xw" else (
        "EOA" if signer == wallet else None)
    import builtins
    builtins.print = lambda *a, **k: said.append(" ".join(map(str, a)))
    try:
        answers[:] = ["\x16", "seven words that are not a key at all", " " + key[2:] + "\r"]
        assert X.ask_owner_key("0xw") == key
        assert "^V" in said[0] and "2 left" in said[0] and "1 left" in said[1] and len(said) == 2
        answers[:] = ["nope"] * 3
        try:
            X.ask_owner_key("0xw")
            raise AssertionError("three bad keys must stop setup")
        except SystemExit as e:
            assert "nothing was changed" in str(e)
        answers[:] = [key]
        try:
            X.ask_owner_key(me)                                                 # the key's own address as the wallet
            raise AssertionError("the sign-in address is not a Polymarket wallet")
        except SystemExit as e:
            assert "not your Polymarket wallet" in str(e)
        said.clear()
        answers[:] = [key]
        assert X.ask_owner_key("0xsomeone-else") == key and me in said[0]       # not its owner: said, not refused
        assert key in X.SECRETS
        line = X.plain_error(ValueError(f"signer {key} refused"))
        assert key not in line and "<hidden>" in line and "No key is in this message" in line
    finally:
        X.getpass.getpass, X.owner_of, builtins.print = real
        X.SECRETS.clear()


def test_executor_rpc_fails_over():
    class Refuses(Exception):
        pass

    calls = []

    def transport(url, batches=True, up=True):
        def post_json(path, *, json):
            calls.append((url, "batch" if isinstance(json, list) else json["id"]))
            if not up or (isinstance(json, list) and not batches):
                raise Refuses(f"{url} refused")
            return [{"id": e["id"], "result": url} for e in json] if isinstance(json, list) else \
                {"id": json["id"], "result": url}
        return type("T", (), {"post_json": staticmethod(post_json), "close": staticmethod(lambda: None)})()

    kinds = {"down": dict(up=False), "nobatch": dict(batches=False), "ok": {}}
    rpc = X.FailoverRpc(["down", "nobatch", "ok"], lambda u: transport(u, **kinds[u]))
    batch = [{"id": 1}, {"id": 2}]
    assert rpc.post_json("", json=batch) == [{"id": 1, "result": "nobatch"}, {"id": 2, "result": "nobatch"}]
    assert calls == [("down", "batch"), ("down", 1), ("nobatch", "batch"), ("nobatch", 1), ("nobatch", 2)]
    calls.clear()
    assert rpc.post_json("", json={"id": 3})["result"] == "nobatch" and calls == [("nobatch", 3)]   # stays put
    rpc = X.FailoverRpc(["down", "down"], lambda u: transport(u, up=False))
    try:
        rpc.post_json("", json={"id": 4})
        raise AssertionError("every RPC refused: the error must reach the user")
    except Refuses:
        pass
    assert X.rpcs({}) == list(X.RPCS) and X.RPCS[0].startswith("https://polygon-bor-rpc.publicnode.com")
    assert X.rpcs({"rpc": "https://mine"}) == ["https://mine"] and X.rpcs({"rpc": ["http://plain"]}) == list(X.RPCS)
    import importlib.util
    if importlib.util.find_spec("polymarket") is None:     # the SDK lives only where the executor runs
        return
    from eth_account import Account
    from polymarket._internal.environment import PRODUCTION_CONFIG, get_environment_config
    from polymarket._internal.wallet import derive_beacon_deposit_wallet_address
    assert get_environment_config(X._environment({})).rpc_url == X.RPCS[0]
    me = Account.create().address
    assert X.owner_of(me, derive_beacon_deposit_wallet_address(me, PRODUCTION_CONFIG.wallet_derivation)) == \
        "DEPOSIT_WALLET"
    assert X.owner_of(me, me) == "EOA" and X.owner_of(me, Account.create().address) is None


def test_executor_self_test_waits_for_the_cancel_to_show():
    import types
    states = []

    class Ex:
        def __init__(self, client):
            pass

        def closed_only(self):
            return False

        def cash(self):
            return 100.0

        def market(self, mid):
            return {"yes": "Y", "tick": 0.001, "min_size": 5, "question": "Will it?"}

        def book(self, asset):
            return {"bid": 0.58, "tick": 0.001, "min_size": 5}

        def place(self, *a):
            return {"ok": True, "order_id": "0xabc0000000000000000", "status": "LIVE"}

        def cancel(self, oid):
            return True, ""

        def order(self, oid):
            return {"status": states.pop(0) if len(states) > 1 else states[0], "matched": 0.0, "size": 8.63}

    real = X.session_client, X.Exchange, X.geoblock, X.time.sleep
    X.session_client = lambda cfg: types.SimpleNamespace(wallet="0xw", wallet_type="DEPOSIT_WALLET", signer="0xs")
    X.Exchange, X.geoblock = Ex, (lambda: {"blocked": False, "where": "SE (AB)"})
    X.time.sleep = lambda s: None
    args = types.SimpleNamespace(order=True, market="1")
    try:
        states[:] = ["LIVE", "LIVE", "LIVE", "CANCELED"]            # what Polymarket showed live: LIVE right after
        assert X.check_cmd(args) == 0
        states[:] = ["LIVE"]                                          # never shows the cancel: FAIL, said plainly
        assert X.check_cmd(args) == 1
    finally:
        X.session_client, X.Exchange, X.geoblock, X.time.sleep = real


def test_executor_systemd_units():
    if os.name == "nt":
        return
    service, timer = X.units(10).values()
    for line in ("Type=oneshot", "ProtectSystem=strict", "ProtectHome=read-only", "NoNewPrivileges=yes",
                 "TimeoutStartSec=9min", f'ReadWritePaths="{X.HOME}" "{Path(X.config()["repo"]) / ".git"}"',
                 f'ExecStart="{sys.executable}" "{Path(X.__file__).resolve()}" run --live'):
        assert line in service.splitlines(), line
    import pwd
    assert f"\nUser={pwd.getpwuid(os.geteuid()).pw_name}\n" in service             # whoever ran install, never sudo
    assert "OnCalendar=*:0/10" in timer and "WantedBy=timers.target" in timer


def test_executor_runs_every_minute_by_default():
    assert X.every_text(1) == "every minute" and X.every_text(10) == "every 10 minutes"
    seen = []

    def stub(args):
        seen.append(args.every)
        return 0

    real, mask = X.install, os.umask(0o022)
    os.umask(mask)                                   # main() tightens it for the executor: put it back after
    X.install = stub
    try:
        assert X.main(["install"]) == 0 and X.main(["install", "--every", "5"]) == 0
    finally:
        X.install = real
        os.umask(mask)
    assert seen == [1, 5]
    if os.name != "nt":
        timer = X.units(1)[f"{X.UNIT}.timer"]
        assert "OnCalendar=*:0/1\n" in timer and "executor every minute\n" in timer


def test_scan_cash_gate_and_settled_markets():
    """Dec 5-7: three councils researched 50 new markets each with the wallet too empty to buy one. With less free cash
    than one bet needs, the daily scan takes the held markets due for review only. And a market a council forecast in
    the last 3 days that has barely moved since waits behind the fresh ones."""
    from poly import cli
    journal = TMP / "cashgate"
    env = {**os.environ, "POLY_JOURNAL": str(journal)}

    def sh(*args):
        r = subprocess.run([sys.executable, "-m", "poly", *args], capture_output=True, text=True, env=env,
                           cwd=Path(__file__).parent)
        assert r.returncode == 0, r.stdout + r.stderr
        return r.stdout + r.stderr

    (journal / "ledger").mkdir(parents=True, exist_ok=True)
    (journal / "ledger" / "tickets.jsonl").write_text(json.dumps(
        {"id": "20261206-1341:500:1", "session": "20261206-1341", "market": "500", "lane": "politics",
         "question": f"Will the held bill pass by {DEADLINE}?", "side": "YES", "action": "BUY", "status": "filled",
         "shares": 113.0, "price": 0.86, "fill_price": 0.86, "mode": "paper"}) + "\n")      # $97.18 of $100 in it
    ms = [mk(500, f"Will the held bill pass by {DEADLINE}?", ["Politics"], mid=0.86)]
    ms += [mk(501 + i, f"Will motion {i} pass by {DEADLINE}?", ["Politics"], mid=0.85) for i in range(3)]
    fixture = TMP / "gamma-cashgate.json"
    fixture.write_text(json.dumps(ms))
    out = sh("scan", "--from", str(fixture), "--session", "20261207-1341")
    assert "Cash gate: $2.82 free to spend now" in out and "Agenda 1: 1 held, 0 through the funnel" in out, out
    out = sh("scan", "--from", str(fixture), "--session", "20261207-1342", "--ignore-cash")
    assert "Cash gate" not in out and "Agenda 4: 1 held, 3 through the funnel" in out, out
    now = time.time()
    fc = [{"market": "501", "session": sealed.session_id(now - 86400), "p_mid": 0.85},           # yesterday, same price
          {"market": "502", "session": sealed.session_id(now - 86400), "p_mid": 0.78},           # moved 7 points since
          {"market": "503", "session": sealed.session_id(now - 4 * 86400), "p_mid": 0.85},       # 4 days ago
          {"market": "504", "session": sealed.session_id(now - 86400), "p_mid": 0.85}]            # ends within 3 days
    markets = ms[1:] + [mk(504, "Will it pass by Friday?", ["Politics"], mid=0.85, days=2)]
    saved = L.forecasts
    L.forecasts = lambda path=None: fc
    try:
        assert cli._settled(markets, now) == {"501"}
    finally:
        L.forecasts = saved


def test_restart_archives_the_history_and_starts_over():
    """João, 2026-12-07: "completly erase the history of the councils and i will even provide you wiht a new wallet to
    start from 100$ from scratch". Everything the councils wrote moves to ledger/archive/<date>-<label>/ (never read,
    sighted side); state.json starts over live in the new wallet; his server's limits and the sketches stay."""
    journal = TMP / "restart"
    env = {**os.environ, "POLY_JOURNAL": str(journal)}

    def sh(*args, ok=True):
        r = subprocess.run([sys.executable, "-m", "poly", *args], capture_output=True, text=True, env=env,
                           cwd=Path(__file__).parent)
        if ok and r.returncode != 0:
            raise AssertionError(f"poly {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
        return r.returncode, r.stdout + r.stderr

    old, new = "0x" + "aa" * 20, "0x" + "bb" * 20
    files = {"ledger/forecasts.jsonl": "{}\n", "ledger/tickets.jsonl": "{}\n", "ledger/decisions.md": "# d\n",
             "ledger/sealed/20261207-1341.sealed": "x", "ledger/archive/20261204-paper/README.md": "paper\n",
             "notes/theses.md": "# t\n", "notes/lessons.md": "# l\n", "research/20261207-1341/markets.md": "# m\n",
             "sketches/styles.jsonl": "{}\n"}
    for name, text in files.items():
        (journal / name).parent.mkdir(parents=True, exist_ok=True)
        (journal / name).write_text(text)
    (journal / "state.json").write_text(json.dumps({"mode": "live", "wallet": old, "start_cash": 100.0,
                                                    "live_since": "2026-12-04T19:08:54Z", "server_day_usd": 150.0,
                                                    "server_day_usd_why": "João", "paused": "x",
                                                    "flows": [{"usd": 5}]}))
    why = "João, 2026-12-07 19:25 UTC: start from $100 from scratch"
    code, out = sh("restart", "--wallet", old, "--why", why, "--start-cash", "100", ok=False)
    assert code != 0 and "the wallet the council uses now" in out, out
    code, out = sh("restart", "--wallet", new, "--why", " ", "--start-cash", "100", ok=False)
    assert code != 0 and "--why" in out, out
    _, out = sh("restart", "--wallet", new, "--why", why, "--start-cash", "100")
    day = time.strftime("%Y%m%d", time.gmtime())
    dest = journal / "ledger" / "archive" / f"{day}-live"
    assert "RESTARTED: 7 files and folders archived" in out and f"LIVE in wallet {new} from $100.00" in out, out
    assert sorted(x.name for x in (journal / "ledger").iterdir()) == ["archive"]
    assert sorted(x.name for x in (journal / "ledger" / "archive").iterdir()) == ["20261204-paper", f"{day}-live"]
    assert not list((journal / "notes").iterdir()) and not list((journal / "research").iterdir())
    assert (dest / "ledger" / "sealed" / "20261207-1341.sealed").exists() and (dest / "notes" / "lessons.md").exists()
    assert (dest / "research" / "20261207-1341" / "markets.md").exists()
    assert (journal / "sketches" / "styles.jsonl").exists()                   # the painter's styles stay
    readme = (dest / "README.md").read_text()
    assert why in readme and "never read" in readme and "2026-12-04T19:08:54Z" in readme, readme
    st = json.loads((journal / "state.json").read_text())
    assert (st["mode"], st["wallet"], st["start_cash"], st["server_day_usd"]) == ("live", new, 100.0, 150.0), st
    assert "paused" not in st and "flows" not in st and st["restarted"]["archive"] == f"ledger/archive/{day}-live"
    code, out = sh("restart", "--wallet", "0x" + "cc" * 20, "--why", why, "--start-cash", "100", ok=False)
    assert code != 0 and "exists already" in out, out


def test_cli_live_mode_end_to_end():
    import contextlib
    import io
    from poly import cli
    journal = {**os.environ, "POLY_JOURNAL": str(C.JOURNAL)}

    def sh(*args, ok=True):
        r = subprocess.run([sys.executable, "-m", "poly", *args], capture_output=True, text=True, env=journal,
                           cwd=Path(__file__).parent)
        if ok and r.returncode != 0:
            raise AssertionError(f"poly {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
        return r.stdout + r.stderr

    fixture = TMP / "gamma-live.json"
    fixture.write_text(json.dumps([mk(5, f"Will the minister resign by {DEADLINE}?", ["Politics"], mid=0.80,
                                      conditionId="0xC5")]))
    sh("scan", "--from", str(fixture), "--session", "20261205-1341", "--n", "1")
    sh("forecast", "--market", "5", "--seats", "Actuary=0.97,Beat reporter=0.98,Rules lawyer=0.96,"
       "Short-seller=0.95,Quant=0.97")                    # Yes at 80c, the blend says 92%: bought at the ask
    assert "LIVE: wallet 0x" in sh("live", "--wallet", "0x" + "ab" * 20, "--start-cash", "100")
    out = sh("size", "--market", "5", "--record")
    assert "Recorded LIVE order 20261205-1341:5:1" in out and "bought at the ask" in out, out
    t = L.tickets()[-1]
    assert (t["mode"], t["status"], t["post_only"], t["condition_id"], t["token"]) == ("live", "open", False, "0xc5",
                                                                                      "501")
    assert 7.9 < (LV.ts(t["expires"]) - time.time()) / 3600 < 8.1 and t["shares"] == round(t["shares"], 2)
    lo, hi = C.SIDE_PRICE_BAND                            # what the server's copy of the rules reads
    assert t["q"] >= lo and lo <= t["mid"] <= hi and time.time() < LV.ts(t["due"]) <= LV.ts(t["market_end"]), t
    assert "Mode: LIVE" in sh("status") and "1 orders resting" in sh("status")
    assert "still resting" in sh("size", "--market", "5", "--record", ok=False)
    LV.trades = lambda wallet, since: [{"ts": time.time() - 5, "condition_id": "0xc5", "outcome_index": 0,
                                        "token": "501", "side": "BUY", "price": t["price"], "size": 3.0}]
    LV.cash, LV.positions = (lambda w: 98.5), (lambda w: [])
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cli.main(["sync"])
    assert "1 partial" in buf.getvalue(), buf.getvalue()
    assert L.tickets()[-1]["filled_shares"] == 3.0
    assert "cancel requested" in sh("cancel", "--ticket", t["id"]).lower()
    assert "0 orders resting" in sh("status")
    with contextlib.redirect_stdout(buf):
        cli.main(["status", "--sighted"])
    assert "Wallet: cash $98.50" in buf.getvalue() and "5 YES 3 sh" in buf.getvalue(), buf.getvalue()
    assert "PAPER" in sh("paper")


# ---- the move watcher (watcher/poly_watch.py) and the EVENT council's scan ----

def test_move_watcher_rules_limits_and_a_blind_alert():
    """João, Dec 4: "is there any triger like if a positions moves a lot, to triger a council meeting?" A 10-point move,
    the crowd reaching our number on a bet held on an edge, or a settlement wakes an EVENT council, within limits, and
    its alert carries no price, no direction and no number of ours (phase 1 stays blind)."""
    import contextlib
    import io
    import re
    from zoneinfo import ZoneInfo
    sys.path.insert(0, str(Path(__file__).parent / "watcher"))
    import poly_watch as W
    W.STATE = TMP / "poly_watch_state.json"

    def at(h, mi=0, day=5):
        return datetime(2026, 12, day, h, mi, tzinfo=ZoneInfo("Europe/Lisbon")).timestamp()

    ref = {"session": "s1", "p": 0.30, "q": 0.39, "blend": B.blend(0.39, 0.30)}    # held on a 4.4-point edge

    def rules(side, mid, r=ref, **kw):
        return [x for x, _ in W.due(side, r, mk(901, "q", ["Politics"], mid=mid, **kw))]

    assert rules("YES", 0.385) == []                 # 8.5 points our way, short of our number: nothing
    assert rules("YES", 0.39) == ["passed"]          # the crowd reached our number (9 points: no MOVE)
    assert rules("YES", 0.20) == ["move"]            # 10 points against us
    assert rules("YES", 0.45) == ["move", "passed"]
    mirror = {"session": "s1", "p": 0.70, "q": 0.61, "blend": B.blend(0.61, 0.70)}  # the same bet on the NO side
    assert rules("NO", 0.61, mirror) == ["passed"] and rules("NO", 0.66, mirror) == []
    sell_zone = {"session": "s1", "p": 0.30, "q": 0.33, "blend": B.blend(0.33, 0.30)}  # a maker sell is the plan
    assert rules("YES", 0.34, sell_zone) == []
    assert rules("YES", 0.90, None) == []            # no council revealed it: nothing to compare with
    assert rules("YES", 0.486, spread=0.60) == []    # a hollow book (Dec 4: THE ONE mid-match, 19-79c) is not a price
    assert rules("YES", 0.5, closed=True, outcomePrices='["1", "0"]') == ["settled"]
    assert rules("YES", 0.5, closed=True, outcomePrices='["0.6", "0.4"]') == []   # closed, the resolution pending
    fc = [{"id": "a:901", "session": "20261204-1342", "market": "901", "q_blind": 0.35, "q_informed": 0.39,
           "p_reveal": 0.30},
          {"id": "b:901", "session": "20261205-1341", "market": "901", "q_blind": 0.37}]   # sealed, not revealed yet
    r = W.reference(fc, "901")
    assert (r["session"], r["p"], r["q"]) == ("20261204-1342", 0.30, 0.39) and abs(r["blend"] - ref["blend"]) < 1e-9

    # The limits.
    found = [{"market": "901", "side": "YES", "question": "Will the bill pass the Senate?", "kind": "MOVE", "why": ""}]
    ws: dict = {}
    assert W.select(found, ws, at(13))[0] == [] and "daily council" in W.select(found, ws, at(13))[1]
    assert W.select(found, ws, at(12, 39))[0] == found and W.select(found, ws, at(17, 15))[0] == found
    assert W.select(found, ws, at(16, 40))[0] == []                         # the wide council sits up to three hours
    W.record(found, ws, at(18))
    assert "cooling down" in W.select(found, ws, at(23, 59))[1]            # one alert per market per 6 hours
    assert W.select(found, ws, at(0, 1, day=6))[0] == found
    other = [dict(found[0], market="902")]
    assert "45 minutes" in W.select(other, ws, at(18, 30))[1] and W.select(other, ws, at(18, 45))[0] == other
    ws["fires"] = W.MAX_FIRES_A_DAY
    assert "4 alerts already today" in W.select(other, ws, at(19))[1]
    assert W.select(other, ws, at(0, 5, day=6))[0] == other               # a new Lisbon day
    settled = [dict(found[0], market="903", kind="SETTLED")]
    W.record(settled, ws, at(0, 5, day=6))
    assert W.select(settled, ws, at(23, day=7))[0] == []                  # a settlement is told once

    # The alert: the market, our side and MOVE or SETTLED; never a price, a direction or our number.
    text = W.alert(found + settled, at(18))
    assert "- MOVE · market 901 · Will the bill pass the Senate? · we hold YES" in text and "SETTLED · market 903" in text
    assert "%" not in text and not re.search(r"\b0\.\d", text) and not re.search(r"\b(up|down|rose|fell)\b", text)

    # End to end on a paper book: one alert for both, nothing again an hour later, nothing used up by an alert that
    # was not delivered, nothing while paused.
    for path in (C.TICKETS, C.FORECASTS, C.OUTCOMES):
        if path.exists():
            path.unlink()
    saved = C.STATE.read_text() if C.STATE.exists() else None
    try:
        C.STATE.parent.mkdir(parents=True, exist_ok=True)
        C.STATE.write_text(json.dumps({"mode": "paper"}))
        for n, side, q in (("901", "YES", "Will the bill pass the Senate?"), ("903", "NO", "Will the album top the chart?")):
            L.append(C.TICKETS, {"id": f"w:{n}:1", "session": "20261204-1342", "market": n, "side": side,
                                 "action": "BUY", "status": "filled", "shares": 10, "price": 0.30, "fill_price": 0.30,
                                 "mode": "paper", "question": q})
        L.append(C.FORECASTS, {"id": "20261204-1342:901", "session": "20261204-1342", "market": "901",
                               "q_blind": 0.39, "q_informed": 0.39, "q_blend": B.blend(0.39, 0.30), "p_reveal": 0.30})
        books = {"901": mk(901, "Will the bill pass the Senate?", ["Politics"], mid=0.4321),
                 "903": mk(903, "Will the album top the chart?", ["Pop Culture"], mid=0.5, closed=True,
                           outcomePrices='["0", "1"]')}
        sent: list = []

        def deliver(text):
            sent.append(text)
            return 200

        W.STATE.unlink(missing_ok=True)
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            assert W.main(fetch=books.__getitem__, fire=lambda text: None, now=at(18)) == 0   # no secrets: not sent
            assert W.main(fetch=books.__getitem__, fire=lambda text: 500, now=at(18)) == 1    # refused: tried again
            assert "fires" not in json.loads(W.STATE.read_text())
            assert W.main(fetch=books.__getitem__, fire=deliver, now=at(18)) == 0 and len(sent) == 1
            assert W.main(fetch=books.__getitem__, fire=deliver, now=at(19)) == 0 and len(sent) == 1
            C.STATE.write_text(json.dumps({"mode": "paper", "paused": "João's switch"}))
            W.STATE.unlink()
            assert W.main(fetch=books.__getitem__, fire=deliver, now=at(20)) == 0 and len(sent) == 1
        assert "MOVE · market 901" in sent[0] and "SETTLED · market 903" in sent[0] and "we hold NO" in sent[0]
        for number in ("43", "0.4", "39", "30"):
            assert number not in sent[0].split("UTC", 1)[1], number
        assert "+13.2 points" in log.getvalue() and "not delivered" in log.getvalue()   # the numbers: the run log only
        assert "cooling down: 901, 903" in log.getvalue() and "paused" in log.getvalue()
        assert "delivery: POLY_ROUTINE_FIRE_URL / POLY_ROUTINE_TOKEN not set" in log.getvalue()   # the setup, checkable
    finally:
        if saved is None:
            C.STATE.unlink(missing_ok=True)
        else:
            C.STATE.write_text(saved)


def test_move_watcher_wakes_no_council_for_a_weather_move():
    """A held weather market rides to its settlement (João, 2026-12-06): its moves are logged, never alerted; its
    settlement still is. A held politics market that moved as much still wakes a council."""
    sys.path.insert(0, str(Path(__file__).parent / "watcher"))
    import contextlib
    import io
    import poly_watch as W
    saved = {p: (p.read_text() if p.exists() else None) for p in (C.TICKETS, C.FORECASTS, C.OUTCOMES, C.STATE)}
    try:
        for p in saved:
            p.unlink(missing_ok=True)
        C.STATE.parent.mkdir(parents=True, exist_ok=True)
        C.STATE.write_text(json.dumps({"mode": "paper"}))
        for n, q, lane in (("905", "Will the highest temperature in Paris be 2°C on December 7?", "weather"),
                           ("906", "Will the bill pass the Senate?", "politics")):
            L.append(C.TICKETS, {"id": f"w:{n}:1", "session": "20261205-1343", "market": n, "side": "NO",
                                 "action": "BUY", "status": "filled", "shares": 10, "price": 0.70, "fill_price": 0.70,
                                 "mode": "paper", "question": q, "lane": lane})
            L.append(C.FORECASTS, {"id": f"20261205-1343:{n}", "session": "20261205-1343", "market": n,
                                   "q_blind": 0.2, "q_informed": 0.2, "p_reveal": 0.30})
        books = {"905": mk(905, "Will the highest temperature in Paris be 2°C on December 7?", ["Weather"], mid=0.55,
                           feeType="weather_fees"),
                 "906": mk(906, "Will the bill pass the Senate?", ["Politics"], mid=0.55)}
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            found = W.scan_book({"mode": "paper"}, fetch=books.__getitem__)
        assert [(e["market"], e["kind"]) for e in found] == [("906", "MOVE")], found
        assert "905 NO" in log.getvalue() and "weather: it rides to its settlement, no MOVE alert" in log.getvalue()
        books["905"] = mk(905, "Will the highest temperature in Paris be 2°C on December 7?", ["Weather"], mid=0.5,
                          feeType="weather_fees", closed=True, outcomePrices='["0", "1"]')
        with contextlib.redirect_stdout(io.StringIO()):
            found = W.scan_book({"mode": "paper"}, fetch=books.__getitem__)
        assert ("905", "SETTLED") in [(e["market"], e["kind"]) for e in found], found
    finally:
        for p, text in saved.items():
            if text is None:
                p.unlink(missing_ok=True)
            else:
                p.write_text(text)


def test_event_scan_seals_only_the_named_held_markets():
    """`scan --markets`: the EVENT council's agenda is the markets the watcher named, still open and still held, with
    the event's other outcomes on the sheet; then the usual blind forecast, reveal and review run on it."""
    journal = TMP / "event"
    (journal / "ledger").mkdir(parents=True, exist_ok=True)
    (journal / "ledger" / "tickets.jsonl").write_text("".join(
        json.dumps({"id": f"e:{n}:1", "session": "20261204-1342", "market": n, "side": "YES", "action": "BUY",
                    "status": "filled", "shares": 10, "price": 0.30, "fill_price": 0.30, "mode": "paper"}) + "\n"
        for n in ("901", "903", "904")))
    fixture = TMP / "gamma-event.json"
    fixture.write_text(json.dumps([
        mk(901, "Will the bill pass the Senate?", ["Politics"], mid=0.4321, event="ev9"),
        mk(902, "Will the bill pass the House?", ["Politics"], mid=0.6, event="ev9"),      # its sibling, not held
        mk(903, "Will the album top the chart?", ["Pop Culture"], mid=0.5, closed=True),   # held, closed
        mk(904, "Will THE ONE reach the playoffs?", ["Esports"], mid=0.486, spread=0.60)]))  # held, a hollow book

    def sh(*args):
        r = subprocess.run([sys.executable, "-m", "poly", *args], capture_output=True, text=True,
                           env={**os.environ, "POLY_JOURNAL": str(journal)}, cwd=Path(__file__).parent)
        assert r.returncode == 0, f"poly {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}"
        return r.stdout + r.stderr

    out = sh("scan", "--from", str(fixture), "--markets", "901, 902,903", "--session", "20261205-2010")
    assert "EVENT · agenda 1 of the 3 named markets" in out, out
    assert "dropped market 902: not held" in out and "dropped market 903: closed or not found" in out
    snap = sealed.unseal(journal / "ledger" / "sealed" / "20261205-2010.sealed")
    assert snap["agenda"] == ["901"] and list(snap["markets"]) == ["901"]
    sheets = (journal / "research" / "20261205-2010" / "markets.md").read_text()
    assert "the event's other outcomes: Will the bill pass the House?" in sheets
    for price in ("0.4321", "43.2", "0.4221"):
        assert price not in out and price not in sheets, price
    # Dec 10: the EVENT scan of one market wrote no seat batch, so `briefs` wrote no seat brief and the chair wrote
    # three by hand. Now it writes batch 1 and a marker, and `briefs` seats the EVENT council's three.
    research = journal / "research" / "20261205-2010"
    assert (research / "batch-1.md").exists() and (research / "EVENT").exists()
    briefs = TMP / "event-briefs"
    out = sh("briefs", "--session", "20261205-2010", "--out", str(briefs))
    assert "1 researchers, 1 censors, 3 seats" in out, out
    names = sorted(f.name for f in briefs.glob("seat-*.txt"))
    assert names == ["seat-beat-1.txt", "seat-rules-1.txt", "seat-short-1.txt"], names
    beat = (briefs / "seat-beat-1.txt").read_text()
    assert "This is an EVENT review" in beat and "Your first question: what happened since" in beat, beat
    assert "batch-1.md` (1 market:" in beat and "cards.clean-1.jsonl" in beat, beat
    rules = (briefs / "seat-rules-1.txt").read_text()
    assert "This is an EVENT review" in rules and "Your first question" not in rules
    for text in (beat, rules):
        assert "0.4321" not in text and "43.2" not in text
    sh("forecast", "--market", "901", "--seats", "Beat reporter=0.50,Rules lawyer=0.48,Short-seller=0.45")
    out = sh("review", "--market", "901", "--record")
    assert any(v in out for v in ("HOLD", "SELL", "EXIT")), out
    row = [json.loads(x) for x in (journal / "ledger" / "forecasts.jsonl").read_text().splitlines()][-1]
    assert row["id"] == "20261205-2010:901" and abs(row["p_reveal"] - 0.4321) < 1e-9
    assert "No market left" in sh("scan", "--from", str(fixture), "--markets", "903", "--session", "20261205-2011")
    # An EXIT into a hollow book: the executor would never sell 29 points under the mid, so paper does not book it.
    sh("scan", "--from", str(fixture), "--markets", "904", "--session", "20261205-2012")
    sh("forecast", "--market", "904", "--seats", "Beat reporter=0.10,Rules lawyer=0.12,Short-seller=0.08")
    out = sh("review", "--market", "904", "--record")
    assert "EXIT" in out and "Not booked" in out, out
    tix = [json.loads(x) for x in (journal / "ledger" / "tickets.jsonl").read_text().splitlines()]
    assert not [t for t in tix if t["market"] == "904" and t.get("action") == "SELL"]
    assert not (journal / "ledger" / "sealed" / "20261205-2011.sealed").exists()


def test_daily_scan_lists_every_open_outcome_of_an_agenda_event():
    """Dec 4 19:14: the scan's busiest-2,000 fetch held one of Dust II's six sibling maps, so its sheet named one. The
    daily scan now asks each agenda event for its open outcomes (names only) and falls back to the fetch."""
    import argparse
    from poly import cli
    markets = [mk(951, "Will Kast win the runoff?", ["Politics"], event="ev95", groupItemTitle="Kast", mid=0.85),
               mk(952, "Will Jara win the runoff?", ["Politics"], event="ev95", groupItemTitle="Jara", mid=0.15),
               mk(953, "Will the bill pass?", ["Politics"], event="ev96", mid=0.85)]
    asked = []

    def outcomes(ev):
        asked.append(ev)
        return ["Blank", "Kast", "Jara", "Null"] if ev == "ev95" else []

    saved = S.fetch_markets, S.fetch_event_outcomes, S.fetch_markets_by_id
    S.fetch_markets, S.fetch_event_outcomes = (lambda now=None: markets), outcomes
    S.fetch_markets_by_id = lambda ids: []             # held markets outside the fetch: none here, and no network
    try:
        cli.cmd_scan(argparse.Namespace(from_file=None, session="20261205-0900", n=3, clarify=False, markets=None))
    finally:
        S.fetch_markets, S.fetch_event_outcomes, S.fetch_markets_by_id = saved
    assert sorted(asked) == ["ev95", "ev96"], asked
    rows = [json.loads(x) for x in (C.RESEARCH / "20261205-0900" / "markets.jsonl").read_text().splitlines()]
    by_id = {r["id"]: r for r in rows}
    assert by_id["951"]["other_outcomes"] == ["Blank", "Jara", "Null"], by_id["951"]
    # The API lists an event's outcomes in volume order, a hint at where the money is: sheets sort them (Dec 4 20:08)
    assert S.sheet(mk(954, "q", ["Politics"]), ["↑12.5k", "↑7k", "↑10k", "↑6.5k", "beta", "Alpha"], NOW)[
        "other_outcomes"] == ["Alpha", "beta", "↑6.5k", "↑7k", "↑10k", "↑12.5k"]
    assert by_id["952"]["other_outcomes"] == ["Blank", "Kast", "Null"], by_id["952"]
    assert "other_outcomes" not in by_id["953"]        # an event that answers nothing keeps the fetch's (none)
    sheets = (C.RESEARCH / "20261205-0900" / "markets.md").read_text()
    assert "the event's other outcomes: Blank, Jara, Null" in sheets and "0.85" not in sheets and "0.15" not in sheets


# ---- the wide council (João, 2026-12-04: "investigate deeply 50 or even like 100 markets ... one by one") ----

def test_held_markets_join_the_agenda_only_when_due():
    """With 40 positions allowed, reviewing every held market every day would fill the 50 slots."""
    from poly import cli
    now = time.time()
    fresh, old = sealed.session_id(now - 86400), sealed.session_id(now - 4 * 86400)
    fc = [{"market": "1", "session": fresh, "p_reveal": 0.40}, {"market": "2", "session": fresh, "p_reveal": 0.40},
          {"market": "3", "session": old, "p_reveal": 0.40}, {"market": "4", "session": fresh, "p_reveal": 0.40},
          {"market": "6", "session": fresh, "p_reveal": 0.40}, {"market": "7", "session": fresh}]
    markets = [mk(1, "q", ["Politics"], mid=0.42), mk(2, "q", ["Politics"], mid=0.47), mk(3, "q", ["Politics"], mid=0.4),
               mk(4, "q", ["Politics"], mid=0.4, days=2), mk(6, "q", ["Politics"], mid=0.4), mk(7, "q", ["Politics"])]
    acct = {"positions": {(str(i), "YES"): {"kind": "catalyst" if i == 6 else "hold"} for i in range(1, 8)}}
    saved = L.forecasts
    L.forecasts = lambda path=None: fc
    try:
        due, why = cli._held_due(acct, markets, now)
    finally:
        L.forecasts = saved
    assert due == {"2", "3", "4", "5", "6", "7"}, due
    assert why == {"not due": 1, "moved": 1, "stale": 1, "ending": 1, "not in the scan": 1, "catalyst": 1,
                   "never priced": 1}, why


def test_the_three_day_check_counts_days_not_hours():
    """Dec 8: counted in hours, a bet priced by the 13:42 council came due three days later only if that day's scan
    ran after 13:42:00, and a scan a minute early left it for a fourth day. Days count on UTC dates: the third daily
    council after. A market not held follows the same count back onto the fresh side of the agenda."""
    import calendar
    from poly import cli
    at = lambda d, h, m, s=0: float(calendar.timegm((2026, 12, d, h, m, s)))     # noqa: E731
    fc = [{"market": "1", "session": "20261208-1342", "p_reveal": 0.40, "p_mid": 0.40}]
    markets = [mk(1, "q", ["Politics"], mid=0.41, endDate="2026-12-31T12:00:00Z")]
    acct = {"positions": {("1", "NO"): {"kind": "hold"}}}
    assert cli._days_since(at(8, 13, 42), at(11, 13, 41, 50)) == 3
    saved = L.forecasts
    L.forecasts = lambda path=None: fc
    try:
        assert cli._held_due(acct, markets, at(11, 13, 41, 50), theses="") == ({"1"}, {"stale": 1})
        assert cli._held_due(acct, markets, at(10, 23, 59), theses="") == (set(), {"not due": 1})
        assert cli._settled(markets, at(10, 23, 59)) == {"1"}          # forecast two days ago: waits behind fresh ones
        assert cli._settled(markets, at(11, 13, 41, 50)) == set()      # the third day: fresh again
    finally:
        L.forecasts = saved


def test_a_held_bet_is_due_on_the_dates_its_thesis_names():
    """Dec 6: Eisenkot's mandate ran out that day and the AI-chip law's text was due, both on their theses' `- Next
    date:` lines, and neither held bet reached the agenda: neither price had moved 5 points yet."""
    import calendar
    from poly import cli
    now = float(calendar.timegm((2026, 12, 6, 14, 0, 0)))
    theses = ("# Theses\n\n## 11 Israel by Dec 15: we hold NO\n- Thesis: the mandate.\n"
              "- Next date: Saturday night (UTJ), Sun Dec 6 (mandate ends), Mon Dec 7 (his target).\n"
              "- Card: x.\n\n## 12 a law: we hold NO\n- Next date: the text; votes the week of Dec 7;\n"
              "  recess Dec 18.\n\n## 13 a film: we hold YES\n- Next date: reviews Dec 15; opens Dec 18.\n\n"
              "## 14 no date: we hold NO\n- Next date: none scheduled.\n\n## Watched (not held)\n\n"
              "### 15 watched\n- Next date: Dec 6.\n")
    dates = cli._next_dates(theses, now)
    day = lambda d: float(calendar.timegm((2026, 12, d, 0, 0, 0)))
    assert dates == {"11": [day(6), day(7)], "12": [day(7), day(18)], "13": [day(15), day(18)]}, dates
    assert cli._next_dates("## 16 x: we hold NO\n- Next date: Jan 4.\n", now) == {
        "16": [float(calendar.timegm((2027, 1, 4, 0, 0, 0)))]}               # the year nearest to now
    priced = sealed.session_id(now - 20 * 3600)                              # Dec 5, 18:00 UTC
    fc = [{"market": str(i), "session": priced, "p_reveal": 0.40} for i in (11, 12, 13, 14)]
    fc.append({"market": "17", "session": sealed.session_id(now - 3600), "p_reveal": 0.40})   # priced today
    markets = [mk(i, "q", ["Politics"], mid=0.41) for i in (11, 12, 13, 14, 17)]
    acct = {"positions": {(str(i), "NO"): {"kind": "hold"} for i in (11, 12, 13, 14, 17)}}
    saved = L.forecasts
    L.forecasts = lambda path=None: fc
    try:
        due, why = cli._held_due(acct, markets, now, theses=theses + "## 17 again: we hold NO\n- Next date: Dec 5.\n")
    finally:
        L.forecasts = saved
    assert due == {"11", "12"}, due                  # today and tomorrow; Dec 15 waits; priced after Dec 5 ended
    assert why == {"dated": 2, "not due": 3}, why


def test_wide_council_end_to_end():
    """The funnel's scan of the agenda → the seats' files → forecast --collect → shortlist → size one by one."""
    journal = TMP / "wide"
    seats_root = TMP / "wide-seats"
    session = "20261205-0100"
    env = {**os.environ, "POLY_JOURNAL": str(journal)}

    def sh(*args, ok=True):
        r = subprocess.run([sys.executable, "-m", "poly", *args], capture_output=True, text=True, env=env,
                           cwd=Path(__file__).parent)
        if ok and r.returncode != 0:
            raise AssertionError(f"poly {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
        return r.stdout + r.stderr

    lanes = (["Politics"], ["Pop Culture"], ["Ukraine"], ["Tech"], ["Measles"], ["Esports"])
    ms = [mk(100 + i, f"Will thing {i} happen by {DEADLINE}?", lanes[i % 6], mid=0.75 + i * 0.015, event=f"w{i}",
             conditionId=f"0xc{i}", days=20 if i == 4 else 5 if i == 7 else 10) for i in range(14)]
    ms += [mk(200, "Lakers vs Celtics", ["NBA"], mid=0.85),
           mk(201, "Will Elon Musk post 400-424 tweets from December 5 to December 12?", ["Tech"], mid=0.85),
           mk(202, "Will the quiet bill pass by December 31?", ["Politics"], mid=0.85, volume1wk=500.0),
           mk(203, "Will the close race be called by December 31?", ["Politics"], mid=0.5),
           mk(204, "Will the far treaty be signed?", ["Geopolitics"], mid=0.85, days=40)]
    fixture = TMP / "gamma-wide.json"
    fixture.write_text(json.dumps(ms))
    out = sh("scan", "--from", str(fixture), "--session", session, "--n", "12")
    # The funnel (João, 2026-12-07), stage by stage: the esports, the sports and the count of tweets leave as topics,
    # then the quiet market, the coin flip and the market due past a month
    assert ("the funnel: read 19" in out and "→ 15 kept topics" in out
            and "→ 14 $10,000+ traded in 7 days" in out), out
    assert "→ 13 the favourite priced 75-95c → 12 due in 1-30 days → 12 a book" in out, out
    assert "Agenda 12: 0 held, 12 through the funnel" in out and "lane sports 1" in out, out
    assert "a count of posts or searches 1" in out and "favourite outside 75-95c 1" in out, out
    # Dec 8: the counts print last, below the agenda, so `tail` keeps them (the chair lost them above 50 lines)
    tail = out.strip().splitlines()[-2:]
    assert "the funnel: read 19" in tail[0] and tail[1].startswith("Agenda 12:"), tail
    for price in ("0.8100", "81.0%", "0.855", "85.5%"):
        assert price not in out, price                                 # the chair reads counts only
    snap = sealed.unseal(journal / "ledger" / "sealed" / f"{session}.sealed")
    # Soonest due first (João, 2026-12-06): 107 ends in 5 days, 104 in 20, the rest in 10
    assert snap["agenda"][0] == "107" and snap["agenda"][-1] == "104" and len(snap["agenda"]) == 12, snap["agenda"]
    research = journal / "research" / session
    assert (research / "batch-1.md").exists() and (research / "batch-2.md").exists()
    assert not (research / "EVENT").exists()                    # a daily scan seats the five, not the EVENT three
    assert (research / "batch-1.md").read_text().count("\n## ") == 10
    assert "0.8100" not in (research / "batch-2.md").read_text()
    # The phase 1 briefs, written from the blind sheets: every agenda market dealt once, every batch has its censor
    # and five seats, each seat in its own folder; no price, and no ask for thinking written out.
    briefs = TMP / "wide-briefs"
    out = sh("briefs", "--session", session, "--out", str(briefs))
    assert "3 researchers, 3 censors, 10 seats" in out, out                    # a censor a researcher (Dec 8)
    texts = {f.name: f.read_text() for f in briefs.glob("*.txt")}
    dealt = [i for k in (1, 2, 3) for i in re.search(r"Your markets: ([\d, ]+)\.", texts[f"research-{k}.txt"]).group(1).split(", ")]
    assert dealt == snap["agenda"], (dealt, snap["agenda"])
    assert "/tmp/seat_quant/" + session + "/b2/finals-2.txt" in texts["seat-quant-2.txt"]
    assert "calibration record" in texts["seat-quant-1.txt"] and "calibration record" not in texts["seat-rules-1.txt"]
    assert "cards-2-<market id>.jsonl" in texts["censor-2.txt"] and "from 2000" in texts["censor-2.txt"]
    for k in (1, 2, 3):                                     # each censor takes exactly its researcher's markets
        mine = re.search(r"Your markets: ([\d, ]+)\.", texts[f"research-{k}.txt"]).group(1)
        assert f"for {mine} (a file" in texts[f"censor-{k}.txt"], (k, mine)
    banned = re.compile(r"think (it|this|each \w+) through|out loud|private draft|(your|its|their) (reasoning|thinking)\b"
                        r"|chain[- ]of[- ]thought|thought process|<thinking>|scratchpad section|show your work", re.I)
    for name, text in texts.items():
        assert not banned.search(text), name
        for price in ("0.8100", "81%", "81.0%", "0.855"):
            assert price not in text, (name, price)
    # The seats: one line a market in their own folders. Market 104 sits at 81%, the seats say 95% (the blend 90%:
    # bought at the ask); 107 sits at 85.5%, they say 94% (the blend 90.6%: a bid rests a tick over the bid).
    agenda = snap["agenda"]
    roles = ("actuary", "beat", "rules", "short", "quant")
    for n, role in enumerate(roles):
        folder = seats_root / f"seat_{role}" / session                    # the old layout: one folder a role...
        if role in ("short", "quant"):
            folder = folder / "b1"                                        # ...and one folder a seat instance
        folder.mkdir(parents=True, exist_ok=True)
        lines = []
        for i in agenda:
            if i == "110" and role in ("rules", "short", "quant"):
                continue                                                  # three seats have not done 110 yet
            p = 0.93 + n / 100 if i == "104" else 0.92 + n / 100 if i == "107" else snap["markets"][i]["mid"]
            if role == "beat":                                            # models write markdown: it still reads
                lines.append(f"**ESTIMATE {i}: {p * 100:.1f}%** \u2014 {role} reason for {i}")
            elif role == "rules":
                flag = " UNTRADEABLE: the venue decides what counts" if i == "104" else ""
                lines.append(f"{len(lines) + 1}. ESTIMATE {i}: ~{p * 100:.1f} %. {role} reason for {i}.{flag}")
            else:
                lines.append(f"ESTIMATE {i}: {p * 100:.1f}% | {role} reason for {i}")
        lines.append("ESTIMATE 104: lots")                                # unreadable: reported, not recorded
        if role in ("actuary", "quant"):                                  # a seat's questions for phase 2
            lines.append(f"Q 104: when is the vote? ({role})")
        (folder / "finals-1.txt").write_text("\n".join(lines) + "\n")
    out = sh("forecast", "--collect", str(seats_root))
    assert "11 markets recorded now" in out and "MISSING: market 110: 2 seats (Actuary, Beat reporter)" in out, out
    assert "1 agenda markets have no blind number yet" in out and "unreadable" in out, out
    bare = out.replace(str(TMP), "")                                      # the random temp dir can hold digits
    assert "95" not in bare and "94" not in bare and "81" not in bare    # counts only, no numbers
    with open(seats_root / "seat_quant" / session / "b1" / "finals-1.txt", "a") as f:
        f.write("ESTIMATE 110: 40% | quant reason\n")
    out = sh("forecast", "--collect", str(seats_root))
    assert "1 markets recorded now, 11 already on record" in out and "Every agenda market has its blind number" in out
    rows = {r["market"]: r for r in L.latest(L.rows(journal / "ledger" / "forecasts.jsonl"))}
    assert abs(rows["104"]["q_blind"] - 0.95) < 1e-9 and rows["110"]["seats"].keys() == {"Actuary", "Beat reporter",
                                                                                            "Quant"}
    assert "Actuary: actuary reason for 104" in rows["104"]["why"] and "Beat reporter: beat reason for 104" in \
        rows["104"]["why"] and "Rules lawyer: rules reason for 104" in rows["104"]["why"], rows["104"]["why"]
    assert rows["104"]["asks"] == ["Actuary: when is the vote? (actuary)", "Quant: when is the vote? (quant)"], rows["104"]
    assert "asks" not in rows["106"]
    # Phase 2: the shortlist lists what is worth buying now, the soonest due first: 107 (5 days), then 104 (20)
    assert "LIVE" in sh("live", "--wallet", "0x" + "cd" * 20, "--start-cash", "100")
    out = sh("shortlist")
    assert "2 trade at our blind number" in out and "worth $+" in out and "Ranked soonest due first" in out, out
    assert out.index("  1. Will thing 7 happen") < out.index("  2. Will thing 4 happen"), out
    assert "FLAG UNTRADEABLE (Rules lawyer): rules reason for 104. UNTRADEABLE: the venue decides" in out, out
    assert (journal / "ledger" / "debates" / f"{session}-shortlist.txt").exists()
    sh("p2brief", "--name", "thing", "--market", "104", "--out", str(TMP / "p2-thing.md"))
    brief = (TMP / "p2-thing.md").read_text()                             # the seats' questions reach the researcher
    assert "The blind seats asked for" in brief and "Quant: when is the vote? (quant)" in brief, brief
    assert "the server's 24-hour limit leaves $60.00" in out, out
    assert "buys at most $60" in sh("server") and "One order at most $15" in sh("server")
    assert "--why" in sh("server", "--day-usd", "5", ok=False)
    # João's deposits and withdrawals move the start and the cash together: neither is profit
    cash_before = sh("status")
    assert "--why" in sh("flow", "--usd", "25", ok=False)
    out = sh("flow", "--usd", "25", "--why", "a test deposit")
    assert "+$25.00 (a test deposit)" in out and "$100.00 at go-live, $125.00 with 1 deposits" in out, out
    assert L.live_start({"start_cash": 100, "flows": [{"usd": 25}, {"usd": -40}]}) == 85
    before = float(cash_before.split("cash $")[1].split()[0])
    after = float(sh("status").split("cash $")[1].split()[0])
    assert abs(after - before - 25) < 1e-6, (before, after)
    sh("flow", "--usd", "-25", "--why", "the test deposit taken back")
    sh("server", "--day-usd", "4.5", "--why", "a test")                  # to win $1 at 82c needs $4.60
    out = sh("size", "--market", "104", "--record")
    assert "capped by the server's 24-hour buying limit" in out and "Recorded LIVE order" in out, out
    assert "FLAG UNTRADEABLE (Rules lawyer)" in out and "wins $" in out, out
    assert "buys at most $4.5 in any 24 hours (a test); $0.0" in sh("server"), sh("server")
    out = sh("shortlist")
    assert "1 already decided" in out and "0 trade at our blind number" in out, out


def test_live_sizing_uses_the_wallet_and_the_servers_limits():
    """The ledger books a resolved bet's payout at once; the wallet gets it only when João claims it. The server
    refuses an order over its own limits. Sizing uses whichever is smaller."""
    from poly import cli
    acct = {"cash": 90.0, "positions": {}, "reserved": 10.0, "pending": {}, "nav_at_cost": 100.0}
    st = {"mode": "live", "wallet": "0x" + "ef" * 20}
    saved = LV.cash, os.environ.pop("POLY_OFFLINE")
    try:
        LV.cash = lambda w: 40.0                                     # $50 of winnings not claimed yet
        notes: list = []
        bk = cli._live_book(acct, st, notes)
        assert abs(bk.cash - 30.0) < 1e-9 and "not claimed" in notes[0], (bk.cash, notes)
        assert bk.order_max == C.EXECUTOR_ORDER_USD and bk.day_left is not None
        LV.cash = lambda w: 500.0                                    # the wallet holds more: the ledger binds
        assert abs(cli._live_book(acct, st, []).cash - 80.0) < 1e-9
        LV.cash = lambda w: None                                     # no node answered: the ledger, said so
        notes = []
        assert abs(cli._live_book(acct, st, notes).cash - 80.0) < 1e-9 and "unreadable" in notes[0]
    finally:
        LV.cash = saved[0]
        os.environ["POLY_OFFLINE"] = saved[1]
    assert cli._live_book(acct, {"mode": "paper"}, []).order_max is None          # paper: the ledger only
    # The drawdown pause is checked before sizing, and a wallet hiccup never trips it
    saved = LV.cash, LV.positions, cli._save_state, os.environ.pop("POLY_OFFLINE")
    held = {("m1", "YES"): {"shares": 50.0, "cost": 20.0}, ("m2", "NO"): {"shares": 50.0, "cost": 20.0}}
    acct2 = {**acct, "cash": 40.0, "positions": held}
    try:
        cli._save_state = lambda s: None
        LV.cash, LV.positions = (lambda w: 40.0), (lambda w: [])             # the data API lost the positions
        live = {"mode": "live", "wallet": "0x" + "ef" * 20, "start_cash": 100.0}
        assert cli._nav_now(acct2, live)[1] == "the ledger's marks" and not cli._drawdown_pause(acct2, dict(live))
        LV.positions = lambda w: [{"value": 5.0}, {"value": 10.0}]          # both held, worth $15: NAV $55
        st2 = dict(live)
        assert "NAV $55.00 (the wallet) is more than 30% under the start" in cli._drawdown_pause(acct2, st2)
        assert st2["paused"]
        LV.positions = lambda w: [{"value": 25.0}, {"value": 20.0}]         # NAV $85: no pause
        assert cli._drawdown_pause(acct2, dict(live)) == ""
    finally:
        LV.cash, LV.positions, cli._save_state = saved[0], saved[1], saved[2]
        os.environ["POLY_OFFLINE"] = saved[3]
    big = B.plan(0.05, B.Quote(0.14, 0.16), B.Book(1000, 1000, order_max=15.0), "m1")   # to win $10 needs $56.67
    assert big.ok and big.notional <= 15.0 + 1e-9 and "server's order limit" in big.reason, big.reason


def test_linked_names_and_the_servers_open_order_slots():
    """The shortlist flags a trade that rides on a name a held bet, a resting bid or another trade shares; the
    server's open-order slots bind every kind of order, and a bid that would rest may not take the last one."""
    from poly import cli
    assert S.names("Will Iran strike Israel by December 31?") == {"Iran", "Israel"}
    assert S.names("Will Trump's tariff on China be lifted before March?") == {"Trump", "China"}
    assert S.names("Will the Fed cut rates in January?") == {"Fed"}
    assert S.names("Spirit vs. Vitality: who wins the BLAST Premier World Final?") == {"Spirit", "Vitality", "BLAST"}
    lim = cli._limits()["open"]
    assert cli._no_slot(False, resting=lim) and cli._no_slot(True, resting=lim)
    assert cli._no_slot(True, resting=lim - 1) and not cli._no_slot(False, resting=lim - 1)
    assert not cli._no_slot(True, resting=lim - 2)


def test_briefs_never_ask_for_written_out_thinking():
    """Dec 5: the API's safeguards cut off 4 seats ([reasoning_extraction]) when their brief asked them to work each
    market through in writing in their folder. Every brief asks for numbers and evidence, never for thinking written
    out, in a file or in a reply."""
    import re
    root = Path(__file__).resolve().parent
    files = sorted((root / ".claude" / "agents").glob("*.md")) + sorted((root / "prompts").glob("*.md"))
    assert len(files) >= 5, files
    banned = re.compile(r"think (it|this|each \w+) through|out loud|private draft|(your|its|their) (reasoning|thinking)\b"
                        r"|chain[- ]of[- ]thought|thought process|<thinking>|scratchpad section|show your work", re.I)
    hits = [f"{f.relative_to(root)}:{i}: {line.strip()[:90]}" for f in files
            for i, line in enumerate(f.read_text().splitlines(), 1) if banned.search(line)]
    assert not hits, hits


def test_q_informed_is_never_read_as_100_percent():
    """Dec 5: the chair typed `--q-informed 1` for 1% on P vs BQP; the old rule (q > 1 is a percent) read it as 100%
    and `size` printed TRADE YES at the 8% cap. A bare 0, 1 or 100 is refused; 1% and 0.01 both mean one percent."""
    import argparse
    from poly.cli import prob_arg
    assert prob_arg("1%") == prob_arg("0.01") == 0.01
    assert prob_arg("16.5") == prob_arg("16.5%") == prob_arg("0.165") == 0.165
    for bad in ("1", "0", "100", "100%", "0%", "150", "-2", "abc", "nan"):
        try:
            prob_arg(bad)
        except argparse.ArgumentTypeError:
            continue
        raise AssertionError(f"{bad!r} was accepted")
    r = subprocess.run([sys.executable, "-m", "poly", "size", "--market", "1", "--q-informed", "1"],
                       capture_output=True, text=True)
    assert r.returncode != 0 and "ambiguous" in r.stderr, (r.returncode, r.stderr[-300:])


def test_recused_ids_never_reach_the_agenda():
    """Dec 5: 7562199 (a hearing called over our maker's research; its text never names it) came back onto the
    agenda and took a research slot it could never trade."""
    ok, why = S.eligible(mk(7562199, "Will Congress hold a hearing on AI and encryption risk by January 31?",
                            ["Politics"]))
    assert not ok and "recused" in why, (ok, why)


def test_a_field_that_names_our_maker_is_recused_whole():
    """Dec 6: "Will Google have the best AI model on December 15?" and its end-of-year twin took two research slots and
    ten seats' work; each is one outcome of an event whose field lists Anthropic, so neither could ever be traded. A
    market whose event's outcomes name our maker is recused like one whose own text names it, also when only the
    event's own outcome list (read after the pick) shows it."""
    google = mk(31, f"Will Google have the best AI model on {on(3, year=True)}?", ["Tech"], event="ai15",
                groupItemTitle="Google", mid=0.85)
    ours = mk(32, f"Will Anthropic have the best AI model on {on(3, year=True)}?", ["Tech"], event="ai15",
              groupItemTitle="Anthropic", mid=0.85)
    other = mk(33, f"Will the Senate pass the stopgap by {on(5)}?", ["Politics"], mid=0.85)
    late = mk(34, f"Will OpenAI have the best AI model on {on(20, year=True)}?", ["Tech"], event="ai31",
              groupItemTitle="OpenAI", mid=0.85)
    assert S.maker_events([google, ours, other, late]) == {"ai15"}
    assert S.names_our_maker(["Google", "Anthropic"]) and not S.names_our_maker(["Google", "OpenAI", None])
    agenda, counts = S.pick([google, ours, other, late], n=10, now=NOW)
    assert {m["id"] for m in agenda} == {"33", "34"}, [m["id"] for m in agenda]
    assert counts.get("recused (our maker)") == 2, counts
    # The fetch held only the busiest markets: "ai31"'s Anthropic outcome shows only in the event's own list.
    agenda, counts = S.pick([google, ours, other, late], n=10, now=NOW, recused=("ai31",))
    assert {m["id"] for m in agenda} == {"33"}, [m["id"] for m in agenda]
    # A held market in such a field still gets its review (it was bought before the rule; it is never added to).
    agenda, _ = S.pick([google, ours, other], n=10, now=NOW, keep=("31",))
    assert "31" in {m["id"] for m in agenda}


def test_our_makers_leaders_are_recused_with_their_field():
    """Dec 8: "Will Dario Amodei be TIME Person of the Year 2026?" reached the agenda (the pattern named only the
    company and the model), and with it the rest of TIME's field that lists him. A market naming Anthropic's CEO is about
    our maker; the field that lists him is recused whole; the executor's copy of the pattern stays equal."""
    assert X.RECUSE.pattern == C.RECUSE and X.RECUSE.flags & re.I
    fav = dict(mid=0.85)
    dario = mk(41, "Will Dario Amodei be TIME Person of the Year 2026?", ["Culture"], event="poy",
               groupItemTitle="Dario Amodei", **fav)
    pope = mk(42, "Will Pope Leo XIV be TIME Person of the Year 2026?", ["Culture"], event="poy",
              groupItemTitle="Pope Leo XIV", **fav)
    held = mk(43, "Will Zohran Mamdani be TIME Person of the Year 2026?", ["Culture"], event="poy",
              groupItemTitle="Zohran Mamdani", **fav)
    other = mk(44, f"Will the Senate pass the stopgap by {on(5)}?", ["Politics"], **fav)
    assert S.eligible(dario, NOW)[1] == "recused (our maker)"
    assert S.maker_events([dario, pope, held, other]) == {"poy"}
    agenda, counts = S.pick([dario, pope, held, other], n=10, now=NOW, keep=("43",))
    assert {m["id"] for m in agenda} == {"43", "44"}, [m["id"] for m in agenda]   # the held one keeps its review
    assert X.RECUSE.search("will-dario-amodei-be-time-person-of-the-year-2026")
    assert not X.RECUSE.search("Will Pope Leo XIV be TIME Person of the Year 2026?")


def test_phase2_asks_carry_no_price_and_no_ledger_path():
    """Dec 5: the prompt told the chair to send seats "the market's price and book" in phase 2, which the seat brief
    forbids; four seats flagged a LEAK. The ask carries the researcher's facts whole, never a price or a ledger path."""
    text = (Path(__file__).resolve().parent / "prompts" / "poly_council.md").read_text()
    step = text[text.index("c. **The seats' informed numbers.**"):text.index("d. **Size**")]
    assert "price and book," not in step and "Never the" in step and "never a ledger path" in step, step[:400]

def test_p2brief_prints_the_price_time_refused_sites_and_a_hard_box():
    """Dec 5: phase 2 briefs were hand-written; researchers overran an 8-minute box by 13-28 minutes on refused
    sites, and one read a moved book as a swapped side. The brief carries the shortlist's time beside the price."""
    s = "20991231-0000"
    (C.DEBATES).mkdir(parents=True, exist_ok=True)
    (C.DEBATES / f"{s}-shortlist.txt").write_text(
        f"SHORTLIST {s}\n  1. Will it rain? (id 424242, weather)\n"
        "     ours 30.0% (seats 4 points apart) · market 60.0% (bid 0.590 / ask 0.610) · blend 45%\n")
    C.NOTES.mkdir(parents=True, exist_ok=True)
    with open(C.NOTES / "estimates.jsonl", "a") as fh:
        fh.write(json.dumps({"id": f"{s}:424242", "session": s, "market": "424242", "question": "Will it rain?",
                             "seats": {"Actuary": 0.3}, "q_blind": 0.3, "why": "Actuary: dry week"}) + "\n")
    out = TMP / "p2.md"
    r = subprocess.run([sys.executable, "-m", "poly", "p2brief", "--session", s, "--name", "rain", "--market",
                        "424242", "--refused", "example.com", "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-400:]
    text = out.read_text()
    assert "at the shortlist (" in text and "Yes was 60.0%" in text, text[:600]
    assert "8 minutes, hard" in text and "example.com" in text and "hltv.org" in text, text[-700:]
    assert 'mode: "extended"' in text, text          # Dec 10: the standard index lagged a day on same-day news


def test_p2brief_without_a_shortlist_takes_the_reveal_and_the_last_councils_price():
    """Dec 13: an EVENT council runs no shortlist, so its phase 2 brief said only "not on the shortlist: read the live
    book" (no price, no move, no time) and the chair typed the reveal's quote in by hand. `reveal` now keeps its quotes
    and `p2brief` falls back to the latest one, with the last earlier council's reveal price: the move to explain."""
    s, prev = "20991231-0001", "20991230-1342"
    C.DEBATES.mkdir(parents=True, exist_ok=True)
    (C.DEBATES / f"{s}-reveal.txt").write_text(
        f"== reveal at 2099-12-31 08:15 UTC (live book) ==\nREVEAL {s} (sealed x).\n"
        "- Will it snow? [culture] id 535353\n    YES bid 0.200 / ask 0.220 (mid 0.210, last 0.2) · spread 2.0\n"
        "    moved -3.0 points in a day, -5.0 in a week · 24h volume $1 · liquidity $1\n"
        f"== reveal at 2099-12-31 09:00 UTC (live book) ==\nREVEAL {s} (sealed x).\n"
        "- Will it snow? [culture] id 535353\n    YES bid 0.150 / ask 0.160 (mid 0.155, last 0.18) · spread 1.0\n"
        "    moved -7.0 points in a day, -10.5 in a week · 24h volume $1 · liquidity $1\n")
    L.append(C.FORECASTS, {"id": f"{prev}:535353", "session": prev, "market": "535353", "question": "Will it snow?",
                           "q_blind": 0.05, "q_informed": 0.07, "p_reveal": 0.295})
    out = TMP / "p2-event.md"
    r = subprocess.run([sys.executable, "-m", "poly", "p2brief", "--session", s, "--name", "snow", "--market",
                        "535353", "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-400:]
    assert "the reveal (or the scan seal)" in r.stdout, r.stdout
    text = out.read_text()
    assert "at the reveal (09:00 UTC) the market's Yes was 15.5% (bid 0.150 / ask 0.160)" in text, text[:900]
    assert f"at the last council's reveal ({prev}) it was 29.5%: find what moved it" in text, text[:900]
    assert "not on the shortlist" not in text and "read the live book before you call a side swapped" in text

def test_card_reads_the_whole_wrapped_story():
    """Dec 5: the theses file wraps a long `- Card:` line, and the card showed only its first line, cutting every
    story before "We bet ..."."""
    from poly import card as K
    C.NOTES.mkdir(parents=True, exist_ok=True)
    keep = C.THESES.read_text() if C.THESES.exists() else None
    try:
        C.THESES.write_text("# Theses\n\n## 515151 Will it snow: we hold NO\n- Card: A long story that the file\n"
                            "  wraps onto a second line. We bet No.\n- Next date: none.\n\n## Watched (not held)\n")
        assert K._stories()["515151"] == "A long story that the file wraps onto a second line. We bet No."
    finally:
        if keep is None:
            C.THESES.unlink()
        else:
            C.THESES.write_text(keep)


def test_clarifications_render_as_date_and_words():
    """Dec 5: the sheets printed each clarification as Gamma's whole row (adapter address, tx hash, queue times)."""
    row = {"adapterAddress": "0x157C", "content": "This market's language has been updated for clarity.",
           "createdAt": "2026-03-18T23:56:30Z", "scheduledFor": "2026-03-18T23:56:00Z", "txHash": "0xeb35"}
    assert S.clarification_text(row) == "2026-03-18: This market's language has been updated for clarity."
    assert S.clarification_text({"txHash": "0x1"}) == ""
    assert S.clarification_text("plain words") == "plain words"


def test_blind_notes_drop_our_side_and_numbers():
    """Dec 5: two seats flagged theses.md as a leak: a held market's side plus our informed number bounds the price we
    bet against. The seats read research/<s>/notes.blind.md: the dated facts and rules, no side, no numbers of ours."""
    from poly import briefs as BR
    theses = ("# Theses (blind-safe: no price, no P&L, no entry level)\n\n"
              "## 515151 Thing happens by Dec 31: we hold NO\n"
              "- Status: bought at the ask Dec 5.\n- Thesis: the vote is set for Jan 9 (Reuters, Dec 3).\n"
              "- Rules: Yes needs a signed law by Dec 31 ET.\n- Exit if: the vote moves before Dec 31.\n"
              "- Our latest number: 12% (blind 15%, informed 12%; Dec 5).\n- Next date: Jan 9.\n"
              "- Card: A law needs a vote that is set for January,\n  so we bet No.\n\n## Watched (not held)\n\n"
              "### 626262 Other thing by Dec 15 (our latest 40% blind, Dec 5)\n- Dated facts: the summit is Dec 20.\n\n"
              "### Also passed on Dec 5 (our latest)\n- 717171 A count above 9 (42.5%): the data post on Fridays.\n"
              "- 818181 London exactly 8 on Dec 7 (35%; chair pass, just over the bar on the night-split weight).\n"
              "## 919191 A filing by Dec 23: we hold NO\n- Thesis: the NT 10-Q cites an inquiry. Seats: ~31-35% by "
              "Dec 9 plus ~12% for Dec 10-23. Anchors: ADM 2024.\n"
              "## 939393 A bridge hit by Dec 31: we hold NO\n- Thesis: no strike since Nov 19. Against us: the rail "
              "span still runs.\n"
              "## 929292 Helsinki high exactly 5°C on Dec 6: we hold NO\n- Thesis: pooled ensembles give 5°C about "
              "56%.\n- Rules: the highest whole-degree reading.\n"
              "## 949494 A CEO out by Dec 31\n- Thesis: the board reinstated him on Nov 23. The 10-Q NO is the other "
              "side of the story.\n- Next date: the 10-Q.\n"
              "### 959595 Film A the year's top grosser\n- Dated facts: Film A $959.1M; only Film B can pass it.\n"
              "  it; see the Film B theses above. Not traded: it would double the film bet.\n"
              "### 969696 A leader out by Dec 20\n- Not traded (chair, Dec 5 15:21 UTC): the deciding fact lands\n"
              "  within hours.\n- Rules: Yes if he leaves office by Dec 20.\n")
    out = BR.blind_notes(theses)
    for gone in ("we hold", "Status", "Exit if", "Our latest", "Card", "we bet", "12%", "15%", "40%", "42.5%",
                 "our latest", "35%", "chair pass", "31-35%", "Seats:", "929292", "56%", "whole-degree",
                 "Against us", "10-Q NO", "other side", "Not traded", "film bet",
                 "within hours"):
        assert gone not in out, (gone, out)
    for kept in ("## 515151 Thing happens by Dec 31", "the vote is set for Jan 9", "Yes needs a signed law",
                 "Next date: Jan 9", "### 626262 Other thing by Dec 15", "the summit is Dec 20",
                 "717171 A count above 9: the data post on Fridays", "818181 London exactly 8 on Dec 7.",
                 "the NT 10-Q cites an inquiry. Anchors: ADM 2024.", "Against this reading: the rail span still runs",
                 "- Thesis: the board reinstated him on Nov 23.", "Film A $959.1M; only Film B can pass it.",
                 "pass it. it; see the Film B theses above.", "### 969696 A leader out by Dec 20",
                 "- Rules: Yes if he leaves office by Dec 20."):
        assert kept in out, (kept, out)

def test_seat_brief_names_no_empty_notes_file():
    """Dec 8, the first council after the restart: every seat brief pointed at notes.blind.md, an empty file. With no
    held or watched market the brief says so instead."""
    from poly import briefs as BR
    full = BR.seat_brief("20261208-0046", "quant", 1, ["11", "12"], set(), "none")
    assert "notes.blind.md" in full and "none yet" not in full, full
    empty = BR.seat_brief("20261208-0046", "quant", 1, ["11", "12"], set(), "none", notes=False)
    assert "notes.blind.md" not in empty and "Earlier councils' dated facts: none yet" in empty, empty


def test_blind_notes_join_wrapped_lines_before_filtering():
    """Dec 7: three seats flagged notes.blind.md. A header's bracket of our numbers wrapped onto the next line ('(our
    blind 16% / 13%, Dec 6; never held: the Dec 5 NO' + '  bid expired unfilled)'), a thesis carried our decimal
    probability ('likely to pass (~0.87)'), and 'Related: held' + '  1090496.' named a position across the wrap."""
    from poly import briefs as BR
    theses = ("# Theses (blind-safe: no price, no P&L, no entry level)\n\n"
              "## 373737 Leader out by Dec 13: we hold NO\n"
              "- Thesis: a Sunday sitting is rare. Ra'am keeps a held\n  vote likely to pass (~0.87). A scheduled vote is"
              "\n  not a removal.\n- Next date: Dec 13.\n\n## Watched (not held)\n\n"
              "### 363636 / 363637 A shutdown by Dec 31 / by Dec 12 (our blind 16% / 13%, Dec 6; never held: the Dec 5 NO"
              "\n  bid expired unfilled)\n- Dated facts (Dec 5): funding ends Fri Dec 11.\n\n"
              "### 383838 Strike on an EU country (our latest 13%, Dec 5; UNTRADEABLE)\n"
              "- Rules: a stray counts only on a consensus. Related: held\n  1090496.\n")
    out = BR.blind_notes(theses)
    for gone in ("16%", "13%", "NO bid", "bid expired", "0.87", "1090496", "Related: held", "we hold"):
        assert gone not in out, (gone, out)
    for kept in ("## 373737 Leader out by Dec 13", "Ra'am keeps a held vote likely to pass. A scheduled vote is not a "
                 "removal.", "Next date: Dec 13", "### 363636 / 363637 A shutdown by Dec 31 / by Dec 12\n",
                 "funding ends Fri Dec 11", "### 383838 Strike on an EU country", "a stray counts only on a consensus."):
        assert kept in out, (kept, out)


def test_blind_notes_drop_a_heading_bracket_that_names_our_side():
    """Dec 9: two seats flagged notes.blind.md: a watched heading read '(passed Dec 8: our side was YES)'. The bracket
    began with 'passed', so the '(our ...)' rule missed it. Any heading bracket naming our side or a pass goes."""
    from poly import briefs as BR
    theses = ("# Theses\n\n## Watched (not held)\n\n"
              "### 6992295 Next meeting by Dec 31 (passed Dec 8: our side was YES)\n- Facts: a round on Nov 10-11.\n"
              "### 7549986 Two leaders hug at the G20 (Doral, Dec 14-15)\n- Facts: an embrace on Nov 18.\n"
              "### 1234567 A vote by Dec 20 (sold Dec 7)\n- Facts: the vote is set.\n"
              "### 7654321 A count by Dec 31 (NO bid expired)\n- Facts: the post is weekly.\n")
    out = BR.blind_notes(theses)
    for gone in ("passed Dec 8", "our side", "YES", "sold Dec 7", "NO bid"):
        assert gone not in out, (gone, out)
    for kept in ("### 6992295 Next meeting by Dec 31\n", "### 7549986 Two leaders hug at the G20 (Doral, Dec 14-15)",
                 "### 1234567 A vote by Dec 20\n", "### 7654321 A count by Dec 31\n", "a round on Nov 10-11"):
        assert kept in out, (kept, out)


def test_research_brief_points_at_the_blind_notes_not_theses():
    """Dec 10: researchers read a held market's entry in notes/theses.md and cited that file as their facts' source;
    the censors passed it on, and four cards told the seats which file holds our side (they flagged them). The
    research brief names the seats' copy instead, and the censor brief bars a file of ours as a card's source."""
    from poly import briefs
    notes = briefs.blind_notes("# Theses\n\n### 777 Will X happen by December 31?: we hold NO\n- Facts: X said no on "
                               "Dec 8 (https://news.example/x, 2026-12-08).\n")
    text = briefs.research_brief("20261210-1342", 1, [{"id": "777", "held": True}, {"id": "778"}], notes)
    assert "research/20261210-1342/notes.blind.md" in text and "theses.md" not in text, text
    assert "- 777 is HELD" in text and "- 778 " not in text, text
    assert "Re-check at its own source only the fact the market turns on" in text, text
    assert "do not copy its facts into your file" in text, text   # Dec 13: the seats read the notes themselves
    assert "no more searches on it than on a new market" in text, text
    assert "find that page's own\n   figure" in text, text   # Dec 13: a press peak of another scope (Twitch + YouTube)
    assert 'mode: "extended"' in text, text          # the last two days: the extended index (Dec 10)
    censor = briefs.censor_brief("20261210-1342", 1, ["777"])
    assert "a file of ours (anything under poly_journal/) is never a card's source" in censor, censor


def test_reveal_and_review_survive_a_one_sided_book():
    """Dec 10: the held TIME Person of the Year No had no Yes bid left once TIME had named someone else, and `reveal
    --live` crashed on it (None + float) halfway down the agenda; `review` would have crashed too. A side nobody
    quotes is the price's bound (no bid 0, no ask 1), and the line says the book is one-sided."""
    from poly import cli
    q = cli._quote({"bid": None, "ask": 0.004})
    assert (q.bid, q.ask) == (0.0, 0.004) and abs(q.mid - 0.002) < 1e-12, q
    assert "no Yes bid" in cli._one_sided(q) and cli._one_sided(cli._quote({"bid": 0.4, "ask": 0.42})) == ""
    assert cli._quote({"bid": 0.97, "ask": None}).ask == 1.0
    real = S.fetch_book
    try:
        S.fetch_book = lambda t: {"bid": None, "ask": 0.003, "tick": 0.001, "min_size": 5.0, "bids": [], "asks": []}
        live = cli._live({"tokens": ["1"]}, cli._quote({"bid": 0.30, "ask": 0.32}))
        assert (live.bid, live.ask, live.tick) == (0.0, 0.003, 0.001), live     # the live side, not the stale seal
        S.fetch_book = lambda t: {"bid": None, "ask": None, "tick": None, "min_size": None, "bids": [], "asks": []}
        kept = cli._quote({"bid": 0.30, "ask": 0.32})
        assert cli._live({"tokens": ["1"]}, kept) is kept                        # an empty book keeps the seal

        def gone(t):                                                             # Dec 10: the CLOB's 404 for a
            raise RuntimeError("404 Client Error: Not Found")                    # resolving market's book
        S.fetch_book = gone
        assert cli._live({"tokens": ["1"], "id": "9"}, kept) is kept             # a book that is gone keeps the seal
    finally:
        S.fetch_book = real
    # End to end: a held No whose Yes book lost its bid, sealed, revealed and reviewed
    journal = TMP / "onesided"
    env = {**os.environ, "POLY_JOURNAL": str(journal)}

    def sh(*args):
        r = subprocess.run([sys.executable, "-m", "poly", *args], capture_output=True, text=True, env=env,
                           cwd=Path(__file__).parent)
        assert r.returncode == 0, r.stdout + r.stderr
        return r.stdout + r.stderr

    (journal / "ledger").mkdir(parents=True, exist_ok=True)
    (journal / "ledger" / "tickets.jsonl").write_text(json.dumps(
        {"id": "20261208-0046:950:1", "session": "20261208-0046", "market": "950", "lane": "culture",
         "question": "Will the mayor be named Person of the Year?", "side": "NO", "action": "BUY",
         "status": "filled", "shares": 10, "price": 0.93, "fill_price": 0.93, "mode": "paper"}) + "\n")
    fixture = TMP / "onesided.json"
    fixture.write_text(json.dumps([mk(950, "Will the mayor be named Person of the Year?", ["Culture"], mid=0.003,
                                      bestBid=None, bestAsk=0.004)]))
    sh("scan", "--from", str(fixture), "--markets", "950", "--session", "20261210-1342")
    sh("forecast", "--market", "950", "--seats", "Beat reporter=0.02,Rules lawyer=0.01,Short-seller=0.02")
    out = sh("reveal", "--market", "950")
    assert "YES bid 0.000 / ask 0.004" in out and "one-sided book: no Yes bid" in out, out
    kept = (journal / "ledger" / "debates" / "20261210-1342-reveal.txt").read_text()   # for p2brief (Dec 13)
    assert kept.startswith("== reveal at ") and "id 950\n    YES bid 0.000 / ask 0.004" in kept, kept
    sh("p2brief", "--name", "mayor", "--market", "950", "--out", str(TMP / "p2-mayor.md"))
    assert "at the reveal (" in (TMP / "p2-mayor.md").read_text()
    out = sh("review", "--market", "950", "--record")
    assert "HOLD" in out and "one-sided book: no Yes bid" in out, out


def test_size_names_what_the_group_cap_counts_and_a_linked_bet_it_does_not():
    # Dec 9: the Dec 8 chair grouped the Huang pardon with the removal bet, but the pardon's ticket kept its event
    # group, so the 20% cap counted the removal alone. `size` now prints what the group holds and what it leaves out.
    from poly import cli
    acct = {"positions": {
        ("7287077", "NO"): {"group": "huang", "cost": 7.96,
                            "question": "Jensen Huang announced resignation or removal again by December 31, 2026?"},
        ("6992277", "NO"): {"group": "83804", "cost": 7.99, "question": "Will Trump pardon Jensen Huang before 2027?"},
        ("2252540", "NO"): {"group": "2252540", "cost": 8.0,
                            "question": "Tesla and SpaceX merger officially announced by December 31?"}},
        "pending_groups": {"huang": 1.5}}
    out = cli._group_line(acct, "huang", "9999", "Will Jensen Huang testify to Congress by December 31?", 5.96, 100.0)
    assert "Group huang: 7287077 $7.96 + resting $1.50 + this bet $5.96 = $15.42 of the $20.00 cap" in out
    assert "NOT counted" in out and "6992277 (group 83804: Huang, Jensen)" in out
    assert "2252540" not in out
    alone = cli._group_line({"positions": {}, "pending_groups": {}}, "x", "1", "Will it rain?", 3.0, 100.0)
    assert alone == "Group x: nothing else held + this bet $3.00 = $3.00 of the $20.00 cap"


def test_resolve_fetches_in_parallel_in_order():
    """Dec 7: `resolve` fetched 284 markets one at a time and ran past two minutes. It now fetches a few at a time,
    keeps the given order, and a failed fetch counts as unresolved instead of stopping the run."""
    from poly import cli
    calls = []

    def fake(mid_id):
        calls.append(mid_id)
        if mid_id == "3":
            raise RuntimeError("gamma refused")
        time.sleep(0.05)
        closed = mid_id in ("1", "4")
        return mk(int(mid_id), "q", ["Politics"], closed=closed, outcomePrices='["1", "0"]' if closed else '["0.4", "0.6"]')

    real = S.fetch_market
    S.fetch_market = fake
    try:
        t0 = time.time()
        got = cli._outcomes_of([str(i) for i in range(1, 9)], workers=8)
        took = time.time() - t0
    finally:
        S.fetch_market = real
    assert [m for m, _ in got] == [str(i) for i in range(1, 9)], got
    assert dict(got) == {"1": 1.0, "2": None, "3": None, "4": 1.0, "5": None, "6": None, "7": None, "8": None}, got
    assert sorted(calls) == [str(i) for i in range(1, 9)] and took < 0.3, (calls, took)


def test_wallet_tag_settled_losers_are_not_manual_or_claimable():
    """Dec 7: lost weather bets the ledger had settled showed as MANUAL and "claim it", worth $0."""
    from poly import cli
    mine = {("0xopen", 1): {"shares": 9.39}}
    council = {("0xopen", 1), ("0xlost", 0), ("0xwon", 1)}
    w = lambda cid, i, value, redeem, sh=9.39: {"condition_id": cid, "outcome_index": i, "value": value,
                                                 "redeemable": redeem, "shares": sh}
    assert cli._wallet_tag(w("0xopen", 1, 8.17, False), mine, council) == ""
    assert cli._wallet_tag(w("0xopen", 1, 8.17, False, sh=5.0), mine, council) == " [the ledger has 9.39 sh]"
    assert cli._wallet_tag(w("0xlost", 0, 0.0, True), mine, council) == \
        " [settled in the ledger] [resolved: lost, nothing to claim]"
    assert cli._wallet_tag(w("0xwon", 1, 6.83, True), mine, council) == \
        " [settled in the ledger] [resolved: claim it on polymarket.com]"
    assert cli._wallet_tag(w("0xjoao", 0, 3.0, False), mine, council) == " [MANUAL: not the council's]"
    # Dec 8: a buy at the ask filled before `sync` booked it; the ledger still had the order resting
    council = {("0xopen", 1): False, ("0xlost", 0): False, ("0xnew", 1): True}
    assert cli._wallet_tag(w("0xnew", 1, 6.07, False, sh=7.14), mine, council) == \
        " [an order that filled: `poly sync` books it]"
    assert cli._wallet_tag(w("0xlost", 0, 0.0, True), mine, council) == \
        " [settled in the ledger] [resolved: lost, nothing to claim]"


def test_card_keeps_the_spread_apart_from_the_crowds_move():
    """Dec 8: on the day of the buys the card said the crowd had moved against us by 0.7 points a bet, when no price had
    moved: the 0.7 was the half-spread and fee of buying at the ask. The line now says each part for what it is."""
    from poly import card as CD
    assert CD._moved_line({"n": 0}) == ""
    same_day = CD._moved_line({"n": 7, "mean": -0.007, "move": 0.0004, "paid": 0.0074})
    assert same_day == ("Since we bought, the crowd has not moved; buying at once cost 0.7 points a bet over its "
                        "price (the spread and fee) (7 buys)."), same_day
    later = CD._moved_line({"n": 2, "mean": -0.03, "move": -0.02, "paid": 0.01})
    assert "the crowd moved against us by 2.0 points a bet" in later and "cost 1.0 points" in later, later
    old = CD._moved_line({"n": 3, "mean": 0.012})                    # tickets from before the mid was kept
    assert old == "Since we bought, the crowd moved our way by 1.2 points a bet on average (3 buys).", old
    t = {"market": "9", "side": "NO", "action": "BUY", "price": 0.8, "fill_price": 0.8, "fee": 0.001, "mid": 0.795,
         "ts": "2026-12-08T02:00:00Z", "shares": 5, "filled": 5, "status": "filled"}
    marks = {"9": [("2026-12-08T02:10:00Z", 0.205)]}                 # YES mid: our NO sits at 0.795, unmoved
    got = CD._clv([t], marks)
    assert got["n"] == 1 and abs(got["move"]) < 1e-9 and abs(got["paid"] - 0.006) < 1e-9, got



def test_notes_price_check_flags_crowd_moves_not_our_numbers():
    """Dec 11: three Dec 10 lessons carried crowd moves on held markets, and every chair reads the notes before its
    blind scan. `status` names the priced lines (numbers only); our own numbers and plain facts pass."""
    text = "\n".join([
        "- 2026-12-10: the crowd chases thin books. Zubrowka Yes +9 points in a day on ~$8k traded, the Atlantis 4,000 rung",
        "  15c → 70c in a week on a $3k book, both with the deciding source unmoved.",
        "  the room went to 27%, above the crowd.",
        "- Our latest number: blind 6.0% -> informed 5.0% (Dec 10: HOLD).",
        "- Facts: CDC counter 5,182 (Nov 5 cut-off), 6,943 (Dec 3; 9-day window, 43 outbreaks in 2026).",
        "  The Fredonia Yes ran 20% → 75% the day before the reveal.",
        "- Exit if: the market goes 4+ points over our number; the seats gave it 3% while the chart went unread.",
    ])
    assert wall.priced_lines(text) == [1, 2, 3, 6], wall.priced_lines(text)
    # Dec 12: a crowd move with no number ("the rung ran up") is a crowd move too; a fact's rise or fall is not
    drift = "\n".join([
        "- 2026-12-10: the Atlantis 4,000 rung ran up in a week on a thin book.",
        "  The Zubrowka Yes jumped the day before the reveal.",
        "  Wisconsin's cases jumped ~525 in a week; al-Turbah fell ~Oct 4.",
        "  A move on no news is invisible to the blind room; an abrupt no-news jump got no extra weight.",
        "- Exit if: the Dec 10 cut-off's post adds 1,000+ cases or the CDC count dropped in a revision.",
    ])
    assert wall.priced_lines(drift) == [1, 2], wall.priced_lines(drift)
    folder = TMP / "notes_check"
    folder.mkdir(exist_ok=True)
    (folder / "lessons.md").write_text(text)
    (folder / "theses.md").write_text("## 1 A market: we hold NO\n- Our latest number: blind 4.5% -> informed 18.0%.\n")
    assert wall.priced_notes(folder) == [("lessons.md", [1, 2, 3, 6])], wall.priced_notes(folder)


def test_ask_reasons_lose_the_seats_numbers_keep_the_facts():
    """Dec 11: a hand-scrubbed phase 2 ask kept "Changed from 7" (a seat's earlier number, no % sign) and three seats
    flagged a LEAK. `asks` strips every forecaster's number from the blind reasons; a fact's own number stays."""
    s = wall.strip_own_numbers
    assert s("Changed from 7: ISW's Dec 10 map has now been read") == "Changed from [n]: ISW's Dec 10 map has now been read"
    assert s("Unchanged at 5 while the print is unread") == "Unchanged at [n] while the print is unread"
    assert s("moved from 4 to 6 after the card") == "moved from [n] to [n] after the card"
    assert s("my model gives 10-40% (central ~24%); P(figure) ~0.9; a 1 in 20 shot") == \
        "my model gives [n] (central [n]); P(figure) ~[n]; a [n] shot"
    # Dec 12: "Changed (was 5)" kept three seats' earlier numbers in an ask; four seats flagged a LEAK
    assert s("Changed (was 5). No forces move") == "Changed (was [n]). No forces move"
    assert s("Changed (was 6.5) on cards 11002 and 11012") == "Changed (was [n]) on cards 11002 and 11012"
    assert s("Changed (from 4; the precedent is read)") == "Changed (from [n]; the precedent is read)"
    # Dec 13: "plus ~0.5pt for a definitive credible-media consensus" survived; a number in points is a seat's own
    assert s("~20% plus ~0.5pt for a definitive credible-media consensus") == \
        "[n] plus [n] for a definitive credible-media consensus"
    assert s("adds 2-3 pts for the rules; edge +14.4 points") == "adds [n] for the rules; edge +[n]"
    for fact in ("went from 1,143 (Dec 1) to 1,666 (Dec 8)", "hospitalizations rose from 26 to 43",
                 "Johns Hopkins was only 34 above the CDC", "the advance edge moved 2.46 km", "up from 2.5 km",
                 "the count (was 1,143 a week ago) rose", "a range (from 26 to 43) of cases",
                 "a 10-point lead in the polls", "3.5 points of GDP"):
        assert s(fact) == fact, (fact, s(fact))
    ask = "\n".join(["# Phase 2 ask: 1 A market", "## The facts (dated, sourced)",
                      "- Polymarket's book sits at 23% and the crowd moved +5 points", "<!-- the schedule -->",
                      "## The five blind reasons (numbers taken out)", "- Actuary: Changed from 7: no new fact",
                      "- Quant: Changed from [n]: Wisconsin went from 1,143 to 1,666", "## The ask"])
    hits = dict(wall.ask_hits(ask))
    assert set(hits) == {3, 4, 6}, hits
    assert "unfilled" in hits[4] and "seat-number" in hits[6] and "venue" in hits[3], hits
    left = "## The five blind reasons (numbers taken out)\n- Beat reporter: Changed (was 5). No order is confirmed."
    assert dict(wall.ask_hits(left)) == {2: ["seat-number"]}, wall.ask_hits(left)


def test_briefs_write_the_calibration_line_from_the_record():
    """Dec 11: the chair's hand-written calibration line first said our numbers ran "too far from certainty at both
    ends"; the record said too low (toward No) at both. `briefs` now writes the line from the record."""
    from poly import briefs as BR
    rows = [("0%-10%", 4, 0.03, 0.5), ("10%-20%", 2, 0.13, 0.0), ("30%-40%", 2, 0.37, 0.5), ("50%-60%", 1, 0.55, 1.0),
            ("60%-70%", 1, 0.68, 1.0), ("80%-90%", 8, 0.83, 1.0), ("90%-100%", 1, 0.90, 1.0)]
    line = BR.calibration_line(rows)
    assert line.startswith("19 resolved blind numbers whose deadlines have passed: 0%-10%: we said 3% on 4, 2 happened;"), line
    assert "too low (toward No) under 50% (8 calls, 24 points a call)" in line, line
    assert "too low (toward No) from 50% up (11 calls, 20 points a call)" in line and "Small sample" in line, line
    over = BR.calibration_line([("80%-90%", 40, 0.85, 0.70)], note="watch the tails")
    assert "too high (toward Yes) from 50% up" in over and "Small sample" not in over, over
    assert over.endswith("Chair's note: watch the tails"), over
    assert BR.calibration_line([]) == BR.NO_RECORD


def test_calibration_waits_for_the_deadline():
    """Dec 14: a by-date market settles Yes the day the thing happens but No only at its deadline, so the first 25
    resolved counted the early Yes outcomes while their No-side peers were still open (we said 4% on 8, 5 happened) and
    the Quant's brief read a 43-point lean toward No. The buckets now count a resolved forecast once its deadline has
    passed; the rest are counted as held back."""
    from poly import briefs as BR
    past, ahead = iso(-2), iso(17)
    fc = [{"market": "1", "q_blind": 0.04, "end": ahead, "due": ahead, "ts": iso(-6)},       # early Yes: held back
          {"market": "2", "q_blind": 0.05, "end": past, "due": past, "ts": iso(-9)},         # deadline passed: counts
          {"market": "3", "q_blind": 0.03, "end": iso(200), "ts": iso(-6),                   # no due recorded: the
           "question": f"Will it happen by {DEADLINE}?"},                                     # question's date decides
          {"market": "4", "q_blind": 0.85, "ts": iso(-6)}]                                    # no deadline known: counts
    s = SC.summary(fc, {"1": 1.0, "2": 0.0, "3": 1.0, "4": 1.0}, now=NOW)
    assert s["calibration_early"] == {"n": 2, "yes": 2}, s["calibration_early"]
    assert sum(n for _, n, _, _ in s["calibration"]) == 2, s["calibration"]
    assert "matured" not in s, "no matured market has a crowd price in this fixture"
    later = SC.summary(fc, {"1": 1.0, "2": 0.0, "3": 1.0, "4": 1.0}, now=NOW + 40 * 86400)
    assert later["calibration_early"]["n"] == 0 and sum(n for _, n, _, _ in later["calibration"]) == 4
    line = BR.calibration_line(s["calibration"], early=s["calibration_early"])
    assert "whose deadlines have passed" in line and "Held back until their deadlines: 2 markets" in line, line
    assert "(2 Yes)" in line and "over-count Yes" in line, line
    assert BR.calibration_line([], early={"n": 3, "yes": 3}).startswith(BR.NO_RECORD + " Held back"), "no buckets yet"


def test_collect_reads_only_the_finals_not_a_seats_copy():
    """Dec 12: a seat kept its first round as finals-2.round1.txt beside its rewritten finals-2.txt; the glob read
    both, and the old file's answered questions would have come back. Only finals-<k>.txt counts; the copy is named."""
    from poly import cli
    root = TMP / "collect_copy"
    folder = root / "seat_actuary" / "s1" / "b2"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "finals-2.round1.txt").write_text("ESTIMATE 11: 9% | first round\nQ 11: an answered question\n")
    (folder / "finals-2.txt").write_text("ESTIMATE 11: 4% | after the question round\n")
    found, problems, asks = cli._collect(root, "s1")
    assert found["11"]["Actuary"][1] == "after the question round", found
    assert "11" not in asks, asks
    assert any("finals-2.round1.txt" in p and "a copy, not read" in p for p in problems), problems


def test_ai_benchmarks_our_makers_models_compete_on_are_recused():
    """Dec 9 and Dec 12: a market on 2026's top score on Humanity's Last Exam twice took a researcher, a censor and
    five seats, and the chair recused it both times: our maker's models compete on it. The scan recuses such
    benchmark markets like one that names our maker."""
    fav = dict(mid=0.8)
    for q in ("Will a model score 60% or more on Humanity\u2019s Last Exam by June 30?",
              "Will any AI solve 50% of FrontierMath tier 4 by March?", "Top score on ARC-AGI-3 above 40% in 2027?",
              "Will an AI reach 90% on SWE-bench Verified by May?"):
        assert S.eligible(mk(1, q, ["Tech"], **fav), NOW)[1] == "recused (our maker's models compete)", q
    for q in ("Will the Last Exam film open above $50M?", "Will Congress pass the exam reform bill?"):
        assert S.eligible(mk(1, q, ["Politics"], **fav), NOW) == (True, ""), q


def test_a_venue_ruling_card_may_cite_the_venue_and_nothing_else_passes():
    """Dec 12: the seats asked how an "invade" market with this wording resolved after a raid that seized a leader;
    the censor dropped the answer because its only source was the venue. A "venue-ruling" card may cite the venue's
    own page and say how a market resolved; every other check still runs on it."""
    ruling = {"id": 1, "market": "77", "kind": "venue-ruling", "date": "2026-02-01",
              "claim": "The venue resolved its \"Will the US invade Atlantis by January 31?\" market No (closed Feb 1) "
                       "after the raid that seized its leader.",
              "source": "https://polymarket.com/event/will-the-us-invade-atlantis-by-january-31"}
    plain = {**ruling, "id": 2, "kind": None}
    priced = {**ruling, "id": 3, "claim": ruling["claim"] + " Bettors had it at long odds."}
    elsewhere = {**ruling, "id": 4, "source": "https://kalshi.com/markets/atlantis"}
    no_outcome = {**ruling, "id": 5, "claim": "The venue lists a market on Atlantis."}
    clean, held = wall.lint_cards([ruling, plain, priced, elsewhere, no_outcome], {"markets": {}})
    assert [c["id"] for c in clean] == [1], (clean, held)
    assert {c["id"]: c["hits"] for c in held}[2] == ["venue"], held
    assert "odds-word" in {c["id"]: c["hits"] for c in held}[3], held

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


def test_question_round_briefs_and_reask_come_from_the_seats_files():
    """Dec 11-13: the chair copied each batch's `Q <id>:` lines by hand into a researcher's brief and a censor's,
    then wrote the seats' re-ask with the answer cards' ids (five rounds on Dec 13). `poly qround` writes all three:
    the questions whole, the soonest due market first, card ids from the batch's own range, and the re-ask naming
    only the round's cards in that batch's file."""
    import argparse
    from poly import cli
    session = "20261213-0042"
    res = C.RESEARCH / session
    res.mkdir(parents=True, exist_ok=True)
    (res / "batch-2.md").write_text("# Batch 2\n- id 31 Will A happen?\n- id 32 Will B happen?\n- id 33 Will C?\n")
    (res / "markets.jsonl").write_text("".join(json.dumps(r) + "\n" for r in (
        {"id": "31", "question": "Will A happen by December 30?", "days_left": 17.4},
        {"id": "32", "question": "Will B happen by December 20?", "days_left": 6.6},
        {"id": "33", "question": "Will C happen by December 25?", "days_left": 11.0})))
    root = TMP / "qround_seats"
    for role, lines in (("actuary", "ESTIMATE 31: 9% | a base rate\nQ 31: When is the hearing set?\n"
                                    "ESTIMATE 32: 20% | a count\nQ 32: What did the Dec 12 count say?\n"),
                        ("quant", "ESTIMATE 31: 7% | a model\nQ 31: Was the hearing moved?\nESTIMATE 32: 15% | x\n")):
        folder = root / f"seat_{role}" / session / "b2"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "finals-2.txt").write_text(lines)
    out = TMP / "qround_out"
    base = dict(session=session, batch=2, market=None, round=1, minutes=9, searches=14, reask=False,
                root=str(root), out=str(out))
    cli.cmd_qround(argparse.Namespace(**base))
    brief = (out / "qround-2.txt").read_text()
    assert brief.index("32 (Will B happen by December 20?; due in 7 days)") < brief.index("31 (Will A"), brief
    assert "- Actuary: When is the hearing set?" in brief and "- Quant: Was the hearing moved?" in brief, brief
    assert "33 (" not in brief, brief                                   # nobody asked on 33
    assert f"/ledger/raw/{session}/q2-<market id>.md" in brief and "9 minutes hard" in brief, brief
    censor = (out / "censor-q2.txt").read_text()
    assert "Card ids from 3500 (3500, 3501, ...)" in censor and "cards-q2-<market id>.jsonl" in censor, censor
    assert "venue-ruling" in censor and "never a card's source" in censor, censor
    # the re-ask: only the round's cards in batch 2's own file, as spans
    (res / "cards.clean-2.jsonl").write_text("".join(json.dumps({"id": i, "market": "31", "claim": "x"}) + "\n"
                                                     for i in (3000, 3001, 3500, 3501, 3502, 3507)))
    cli.cmd_qround(argparse.Namespace(**{**base, "reask": True}))
    reask = (out / "reask-q2.txt").read_text()
    assert "cards 3500-3502, 3507 in your batch file" in reask and "3000" not in reask, reask
    assert "finals-2.txt" in reask and "Keep no copy beside it" in reask, reask
    from poly import briefs as BR
    assert BR.qround_first_id(2, 2) == 4500 and BR.qround_tag(2, 2) == "q2r2"
