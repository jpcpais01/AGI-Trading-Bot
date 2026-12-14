"""Offline tests for the doomsday strategy (doom/). No network: Gamma and the order books are fixtures.
Run: python tests_doom.py"""
import json
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

TMP = Path(tempfile.mkdtemp())
os.environ["DOOM_JOURNAL"] = str(TMP / "journal")

from doom import cli, core  # noqa: E402
from doom.backtest import run as bt  # noqa: E402

NOW = time.time()


def iso(days: float, base: float = NOW) -> str:
    return datetime.fromtimestamp(base + days * 86400, timezone.utc).isoformat().replace("+00:00", "Z")


def close(a, b, tol=1e-9):
    assert abs(a - b) <= tol, (a, b)


# ---------------------------------------------------------------- the rules

close(core.fee(0.99, 0.0), 0.0)
close(core.fee(0.99, 0.05), 0.05 * 0.99 * 0.01)
close(core.cost(0.99, 0.05), 0.99 + 0.05 * 0.99 * 0.01)
close(core.annual_yield(0.99, 23), (1 / 0.99 - 1) * 365 / 25)
for days, rate in ((5, 0.0), (23, 0.0), (23, 0.05), (180, 0.02)):
    p = core.max_price(days, rate)
    close(core.annual_yield(core.cost(p, rate), days), core.HURDLE, 1e-6)       # the max price clears it exactly
    assert core.annual_yield(core.cost(p + 0.001, rate), days) < core.HURDLE
# João: 99.7c is not worth it "unless it's ending soon"
assert not core.check(0.997, 0.997, 60)[0] and core.check(0.997, 0.997, 5)[0]
assert core.check(0.88, 0.88, 30) == (False, "the doom is priced at 12.0%: a live risk, not a tail")
assert not core.check(0.95, 0.95, 0.5)[0] and not core.check(0.95, 0.95, 200)[0]
assert "under the 10% hurdle" in core.check(0.994, 0.994, 23)[1]

asks = [(0.995, 100.0), (0.99, 10.0), (0.991, 20.0)]
w = core.walk(asks, 15.0, 0.993)
close(w["shares"], 10 + (15 - 9.9) / 0.991)
close(w["spent"], 15.0)
assert w["last"] == 0.991
w = core.walk(asks, 1000.0, 0.993)                     # never above the limit: 0.995 is left alone
close(w["spent"], 10 * 0.99 + 20 * 0.991)
w = core.walk(asks, 10.0, 0.993, rate=0.05)            # fees are inside the dollars
close(w["spent"], 10.0)
assert w["fee"] > 0 and w["unit_cost"] > w["avg_price"]

cands = [{"market": "a", "doom": "taiwan", "days": 23, "depth": 1e6},
         {"market": "b", "doom": "taiwan", "days": 20, "depth": 1e6},
         {"market": "c", "doom": "nato", "days": 23, "depth": 8.0},
         {"market": "d", "doom": "korea", "days": 100, "depth": 1e6}]
alloc = {c["market"]: d for c, d in core.allocate(cands, 100.0, 70.0, {}, {})}
assert list(alloc) == ["b", "a", "c", "d"], alloc       # soonest first
close(alloc["b"], 25.0)                                # the market cap
close(alloc["a"], 15.0)                                # the doomsday cap: 40 on Taiwan
close(alloc["c"], 8.0)                                 # what is on offer
close(alloc["d"], 22.0)                                # the cash left
alloc = core.allocate(cands[:1], 100.0, 100.0, {"a": 24.5}, {"taiwan": 24.5})
assert alloc == [], alloc                              # under $1 of room is no order
print("OK: the rules (fee, yield, max price, gates, book walk, caps)")


# ---------------------------------------------------------------- the command line, on fixtures

def market(mid, q, days, created=-30.0, closed=False, desc="Resolves Yes if it happens.", outcome=None):
    m = {"id": mid, "question": q, "description": desc, "endDate": iso(days), "createdAt": iso(created),
         "startDate": iso(created), "active": True, "closed": closed, "acceptingOrders": not closed,
         "outcomes": '["Yes", "No"]', "clobTokenIds": json.dumps([f"{mid}-yes", f"{mid}-no"]),
         "feesEnabled": False, "holdingRewardsEnabled": mid == "1"}
    if outcome is not None:
        m["outcomePrices"] = json.dumps([str(outcome), str(1 - outcome)])
        m["umaResolutionStatuses"] = '["resolved"]'
    return m


EVENTS = [
    {"id": "10", "title": "Will China invade Taiwan by...?", "volume1wk": 5e5, "liquidity": 1e5,
     "tags": [{"slug": "geopolitics", "label": "Geopolitics"}],
     "markets": [market("1", "Will China invade Taiwan by end of 2026?", 23),
                 market("2", "Will China invade Taiwan by December 31, 2027?", 388)]},
    {"id": "20", "title": "NATO x Russia military clash by...?", "volume1wk": 2e5, "liquidity": 5e4,
     "tags": [{"slug": "geopolitics", "label": "Geopolitics"}],
     "markets": [market("3", "NATO x Russia military clash by December 31, 2026?", 23)]},
    {"id": "30", "title": "Lakers vs. Celtics", "volume1wk": 1e6, "liquidity": 2e5,
     "tags": [{"slug": "sports", "label": "Sports"}, {"slug": "nba", "label": "NBA"}],
     "markets": [market("4", "Lakers vs. Celtics", 2)]},
    {"id": "40", "title": "Highest temperature in NYC on December 12?", "volume1wk": 1e5, "liquidity": 1e4,
     "tags": [{"slug": "weather", "label": "Weather"}],
     "markets": [market("5", "Will the highest temperature in NYC be 40°F or higher on December 12?", 3)]},
]
MARKETS = {m["id"]: m for e in EVENTS for m in e["markets"]}
BOOKS = {"1-no": {"bid": 0.990, "ask": 0.991, "bids": [{"price": "0.990", "size": "500"}],
                  "asks": [{"price": "0.991", "size": "20"}, {"price": "0.992", "size": "5000"},
                           {"price": "0.996", "size": "9999"}]}}
cli.fetch_events = lambda: json.loads(json.dumps(EVENTS))
cli.fetch_market = lambda mid: json.loads(json.dumps(MARKETS[str(mid)]))
cli.fetch_book = lambda tok: BOOKS[tok]

cli.main(["scan"])
snap = cli.load_scan()
ids = {r["market"] for r in snap["rows"]}
assert ids == {"1", "3", "4"}, ids                     # 2 is past the horizon, 5 is weather
inbox = cli.INBOX.read_text()
assert "M1 (E10)" in inbox and "M3 (E20)" in inbox     # catastrophe words first
assert "Lakers vs. Celtics" in inbox

tsv = TMP / "verdicts.tsv"
tsv.write_text("# a comment\n1\tDOOM\ttaiwan\tNo\t(b) the invasion that starts a US-China war\n"
               "2\tDOOM\ttaiwan\tNo\t(b) the same, by 2027\n"
               "3\tNOT\t\t\ta clash pays on any exchange of fire\n")
cli.main(["judge", "--file", str(tsv), "--rest-not", "games and prices"])
v = cli.load_verdicts()
assert set(v) == {"1", "2", "3"} and v["1"]["verdict"] == "DOOM" and v["2"]["rules"], v
assert "4" not in v                                    # the rest is not stored, only the read-through time
assert json.loads(cli.STATE.read_text())["read_through"] == snap["at"]
bad = TMP / "bad.tsv"
bad.write_text("1\tDOOM\t\tNo\tno key\n")
try:
    cli.main(["judge", "--file", str(bad)])
    raise AssertionError("a DOOM without its doomsday key must be refused")
except SystemExit:
    pass

# a new market, a market that came inside the horizon, and a changed rule come back; nothing else does
EVENTS[2]["markets"].append(market("6", "Lakers vs. Celtics: total points O/U 220.5", 2, created=0.1))
EVENTS[1]["markets"][0]["description"] = "Resolves Yes on any exchange of fire. Clarified."
cli.main(["scan"])
todo = {r["market"] for r in cli.inbox_rows(cli.load_scan()["rows"], cli.load_verdicts(), cli.read_through())}
assert todo == {"6", "3"}, todo
through = cli.read_through()
row = {"market": "9", "event": "90", "rules": "x", "fresh": iso(-100), "due": iso(150, through)}
assert cli.inbox_rows([row], {}, through) == []
row["due"] = iso(190, through)                         # was past the horizon at the last pass
assert len(cli.inbox_rows([row], {}, through)) == 1
print("OK: scan, inbox, verdicts and the read-through time")

cli.main(["pick", "--record"])
book = cli.read_book()
assert len(book) == 1 and book[0]["market"] == "1", book
b = book[0]
close(b["spent"], 25.0, 1e-3)                          # the market cap of a $100 book
assert b["ask"] == 0.991 and b["limit"] < 0.996        # never above the max price the hurdle allows
close(b["shares"], 20 + (25 - 20 * 0.991) / 0.992, 1e-3)
assert b["holding_rewards"] is True
report = (cli.RUNS / f"{cli.now_iso()[:10]}.md").read_text()
assert f"Marked at the bid: NAV ${75 + b['shares'] * 0.990:.2f} (" in report, report
assert "### Judged before (1 market)\n\n- NATO x Russia military clash by December 31, 2026?: a clash pays on any " \
       "exchange of fire\n" in report, report
near = {"a": {"market": "a", "event": "7", "verdict": "NOT", "why": "one ship pays", "at": iso(1), "question": "Ship hit "
              "on December 10?"},
        "b": {"market": "b", "event": "7", "verdict": "NOT", "why": "one ship pays", "at": iso(1), "question": "Ship hit "
              "on December 9?"},
        "c": {"market": "c", "event": "", "verdict": "NOT", "why": "a test", "at": iso(-9), "question": "Will X test?"},
        "d": {"market": "d", "event": "9", "verdict": "DOOM", "why": "(b)", "at": iso(1), "question": "Will Y invade?"},
        "e": {"market": "e", "event": "9", "verdict": "NOT", "why": "", "at": iso(1), "question": "No reason given"}}
assert cli.near_misses(near, NOW) == [                 # a ladder is one line, this run's first, nothing cut
    "### Judged this run (2 markets)", "", "- Ship hit on December 9? (and 1 more like it): one ship pays", "",
    "### Judged before (1 market)", "", "- Will X test?: a test", ""], cli.near_misses(near, NOW)
cli.main(["pick", "--record"])                         # the cap is full: nothing more
assert len(cli.read_book()) == 1
MARKETS["1"]["description"] = "New rules."
p = cli.price_market(cli.load_verdicts()["1"], NOW)
assert not p["ok"] and "rules changed" in p["why"]
MARKETS["1"]["description"] = EVENTS[0]["markets"][0]["description"]

MARKETS["1"].update(closed=True, outcomePrices='["0", "1"]', umaResolutionStatuses='["resolved"]')
cli.main(["status"])
pos, cash = cli.positions(cli.read_book())
assert pos == {} and abs(cash - (75 + b["shares"])) < 1e-6, (pos, cash)
print("OK: pick, the paper book, settlement")


# ---------------------------------------------------------------- the backtest's rule, on a made-up market

D0 = 20000                                               # a day index (2024-10-04)
end = (D0 + 30) * 86400 + 12 * 3600
meta = {"end": end, "payout": 0.0, "closed_time": end + 3600, "fee_rate": 0.0}
rows = [(D0 - 200, 500.0, 0.5, 0.5, 100.0),             # 230 days out: past the horizon
        (D0, 1000.0, 0.15, 0.15, 400.0),                # the doom at 15%: not a tail
        (D0 + 1, 1000.0, 0.03, 0.06, 50.0),             # passes, but under $100 after 21:00: no fill
        (D0 + 2, 1000.0, 0.03, 0.04, 300.0),            # passes: fills at the evening's price
        (D0 + 10, 1000.0, 0.09, 0.09, 300.0)]           # a scare while held
r = bt.simulate("x", meta, rows, D0 + 40)
assert r["bet"] and r["day"] == bt.day_str(D0 + 2), r
early = (0.03 * 1000 - 0.04 * 300) / 700
close(r["world_dec"], 1 - early)
close(r["world_fill"], 0.96 + 0.001)
close(r["ret"], 1 / 0.961 - 1)
close(r["worst"], 0.91 / 0.961 - 1)
assert r["status"] == "won"
assert not bt.simulate("x", dict(meta, end=(D0 + 1) * 86400), rows, D0 + 40)["bet"]
print("OK: the backtest's rule (decide before 21:00, fill after, the gates, the pain)")

# ---------------------------------------------------------------- the near-doom tier test (failed its bar: not live)

from doom.backtest import near                                       # noqa: E402

mk = {"market_id": "n", "question": "NATO x Russia military clash by Friday?", "category": "clash",
      "cluster": "russia-nato-2025", "world_side": "no", "end": (D0 + 30) * 86400 + 12 * 3600, "closed_time": None,
      "fee_rate": 0.0, "paid": 0.0}
mk["days"] = near.prepare(mk, {"end": mk["end"], "fee_rate": 0.0}, rows, flip=False)
x = mk["days"][D0 + 2]
assert near.qualifies(x, near.TIER) and not near.qualifies(x, {**near.TIER, "horizon": (1, 20)})
close(near.fill_price(x, near.TIER), 0.961)                          # the evening's VWAP plus a tick
close(near.fill_price(x, near.TIER, "worse"), max(0.961, min(1 - early + 0.001, 0.999)))
b = near.first_bet(mk, near.TIER, D0 + 40)
assert b and b["status"] == "LOST" and b["ret"] == -1.0, b
assert near.first_bet({**mk, "world_side": "yes", "days": near.prepare(mk, {"end": mk["end"]}, rows, flip=True)},
                      near.TIER, D0 + 40) is None                    # the first outcome at 3-15c is no world side
print("OK: the near-doom tier's backtest (due date, gates, fills, a loss)")
