"""The Polymarket desk's paths and numbers.

Every number is a choice from the design doc (https://claude.ai/artifact/HTSezkDj5G186S8S3eWGiE); the section
it comes from is named beside it. Change a number here, not in the code that uses it.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JOURNAL = Path(os.environ.get("POLY_JOURNAL", ROOT / "poly_journal"))

# Blind-safe: phase 1 (the council before the reveal) may read these.
NOTES = JOURNAL / "notes"          # theses and our own past estimates, never a market price
THESES = NOTES / "theses.md"       # one entry per held market: thesis, invalidation, our last number
STATE = JOURNAL / "state.json"       # mode (paper|live) and the pause switch
RESEARCH = JOURNAL / "research"    # per session: the blind market sheets and the clean fact cards

# Sighted: phase 2 only. Nothing in here is read, printed or grepped before the reveal.
LEDGER = JOURNAL / "ledger"
SEALED = LEDGER / "sealed"         # price snapshots, compressed so a stray cat or grep shows no numbers
RAW = LEDGER / "raw"               # the Researcher's raw notes: they may quote odds
QUARANTINE = LEDGER / "quarantine" # fact cards the lint stopped
FORECASTS = LEDGER / "forecasts.jsonl"
TICKETS = LEDGER / "tickets.jsonl"
MARKS = LEDGER / "marks.jsonl"     # daily prices of every forecast market, for closing-line value
DECISIONS = LEDGER / "decisions.md"  # newest first: our numbers, the market's and the action (after the reveal)
DEBATES = LEDGER / "debates"       # phase 2 transcripts; phase 1's are research/<session>/debate.md
OUTCOMES = LEDGER / "outcomes.jsonl"

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
DATA = "https://data-api.polymarket.com"   # public wallet data: trades, positions (live mode's fills)
TIMEOUT = 20

START_CASH = 100.0       # the paper account; live mode starts from the wallet's cash at go-live (state.json)
ORDER_HOURS = 8.0        # a live order rests this long (GTD), then the next council re-decides (section 8)
PAPER_SELL_THROUGH_MID = 0.15  # the executor never places a sell more than 15 points under the mid (a hollow book),
                               # so paper never books one either: the next council re-decides once the book refills
PAPER_REST_HOURS = 24.0  # a paper maker SELL above the mid rests until the next council's mark (it fills at its limit
                         # only if the market's bid reaches it: paper never books a sale under its limit)

# Sizing (section 8)
BLEND_W = 0.5            # weight on the council's informed estimate, in log-odds; refit after 50 resolved forecasts
KELLY_FRACTION = 0.25    # quarter-Kelly during the trial; half-Kelly only after the win condition (section 10)
MIN_EDGE = 0.04          # expected profit of at least 4 cents a share after costs...
COST_MULTIPLE = 2.0      # ...and a gap at least twice what getting in (and out, for catalysts) costs
WIDE_SPREAD = 0.20       # seats more than 20 points apart: the stake is halved
CAP_MARKET = 0.08        # of NAV, at cost
CAP_GROUP = 0.20         # one event, tournament or person
CAP_DEPLOYED = 0.75
CAP_POSITIONS = 15
CAP_CATALYST = 0.25      # all catalyst trades together
MIN_NOTIONAL = 1.0       # marketable buys under $1 are refused (third-party report; the first live order checks it)
PAUSE_DRAWDOWN = 0.30    # NAV 30% under the start pauses the desk for João

# Selection (section 7)
PRICE_BAND = (0.05, 0.95)
DAYS_BAND = (1.0, 60.0)
MAX_SPREAD_TAKE = 0.03   # an EXIT sells at the bid only in a book this tight; wider, it rests a tick inside
MAX_SPREAD_MAKE = 0.06   # no entry, bought at the ask or rested, in a book wider than this (the scan skips them)
LANES = ("culture", "mentions", "politics", "geopolitics", "esports", "tech", "weather")
RECUSE = r"\b(?:anthropic|claude)\b"   # never trade markets about our own maker (section 2)
