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
RESEARCH = JOURNAL / "research"    # per session: the blind market sheets, the clean facts, the tables' talk
MEMORY = JOURNAL / "memory"        # one file a market: what the council knows about it, dated (never a price)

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
# What we buy (João, 2026-12-07: "first it has to be between 75 and 95, and our prediction must be even bigger ...
# imagine the market is 80-20, but we think the real odds are 90-10. So we go to the one that is 80"): only a side the
# market prices at 75-95c, and only when our number (the blend) is higher still, by the edge bar below. A long shot
# is never bought however much we like it (Dec 4-7: 62% of the live money went to sides priced under 75c; in the
# history check, experiments/side_floor/, sides under 75c lost 19-22c per $1). Since the blend sits
# above the price, it also clears the old 75% floor on our own number (2026-12-06), which this rule replaces. Adds to a
# held bet obey it; a bet held from before is reviewed as always (HOLD or EXIT), never sold because of it.
SIDE_PRICE_BAND = (0.75, 0.95)
# When a held bet is sold (João, 2026-12-08: "if the market advances ... the odds surpasses our predicted one ... we
# should sell"; the gap is his pick on the card): only when a fresh look puts the market SELL_GAP or more over our
# number (the blend). Until then it rides to the end, whatever the edge left, save the 98c+ sales that fund a new bet
# (RECYCLE_AT). Until 2026-12-08 a review rested a sale at our number once the edge fell under MIN_EDGE: in the
# history check (experiments/the_house/edge_gone.py) favourites like ours that rose 3 points then won 97.6% while
# priced 93.7c, and selling where our number would sit ended at $135-332 from $100 against $355 for holding.
SELL_GAP = 0.04
# The stake (João, 2026-12-07: "the allocation should be like relative to the odd on the market, so that the profit,
# it's always like similar, so we put more or less depending on the odd"): every bet is sized to win TO_WIN of NAV,
# so a side at 75c stakes 3% of NAV and one at 88c 7.3%, never more than quarter-Kelly and inside the caps (the 8% a
# market cap holds the sides above ~89c: a 95c bet sized to win 1% would stake 19% of NAV on one market). On The
# House's 438 favourites at 80-95c (2024-2026), stakes to win the same made about what flat stakes made ($320 vs $322
# from $100) with a smaller worst drop (-14% vs -19%).
TO_WIN = 0.01
WIDE_SPREAD = 0.20       # seats more than 20 points apart: the stake is halved
CAP_MARKET = 0.08        # of NAV, at cost
CAP_GROUP = 0.20         # one event, tournament or person
CAP_DEPLOYED = 1.0       # João, 2026-12-04: "go one by one until the entire wallet is used up in positions"
CAP_POSITIONS = 40       # a ceiling, not a target ("I'm not saying it should have 50 things open")
CAP_CATALYST = 0.25      # all catalyst trades together
# Selling held bets to fund new ones (João, 2026-12-08: "sell automatically when it gets to 98c ... it frees money for
# other bets", then his pick "Sell 98c+ only to fund a new bet"). When a bet that clears the bar is short of cash (or
# of the deployed cap), the council sells held bets whose side bids RECYCLE_AT or more, the highest bid first, whole,
# until the bet is funded; otherwise they ride to the end. Backtest (experiments/the_house/sell98.py: 80-95c favourite
# bets, 2023-2026, from $100): $355 selling only to fund a bet, $336 holding every bet to the end, $290 selling every
# bet at 98c and $313 at 99c (a 98c favourite wins more often than 98%: the long-shot bias the strategy harvests).
RECYCLE_AT = 0.98
# João's server refuses what its own limits forbid (~/.poly-executor/config.json; his to change): a refused ticket
# waits there and goes stale unplaced. Live sizing stays inside them; `poly server` records his values in state.json.
EXECUTOR_DAY_USD = 60.0      # max_day_usd: all BUYs placed in any 24 hours
EXECUTOR_ORDER_USD = 15.0    # max_order_usd: one BUY, at its limit price
EXECUTOR_OPEN_ORDERS = 10    # max_open_orders: orders resting on the book at once
EXECUTOR_PRICE_MAX = 0.98    # price_max: no order above it, buy or sell; a sale limited there fills at higher bids
MIN_NOTIONAL = 1.0       # marketable buys under $1 are refused (third-party report; the first live order checks it)
PAUSE_DRAWDOWN = 0.30    # NAV 30% under the start pauses the desk for João

# Selection (section 7): the funnel (João, 2026-12-07: "first non-AI bot, like just a scrapper ... order them by
# liquidity. We remove all markets that are strange things like weather predictions or Bitcoin markets or like number
# of tweets ... the only thing that we should keep are like technology, society, politics, like all the big markets
# ... filter for the ones that have probability, like the odds between 75 and 95 cents ... at most 1 month away").
# `scan.screen` runs the stages in that order and `poly scan` prints how many markets each one keeps.
# Days to the market's due date, the earlier of its scheduled end and the date its question names ("by December 31",
# `scan.due`): at most a month (it was 45 days). Dec 7: of 2,072 resolved "by <date>" markets in kept topics that
# resolved No, 94% did not close a week or more before their scheduled end: the end date is honest for the
# favourites we buy (a Yes favourite often closes early, which only frees the money sooner); of the 111 big kept
# favourites open that day that were scheduled past 30 days, 3 named a date inside it ("Next Israeli government formed
# by December 31, 2026?" was scheduled for July). The final week stays in (João: "focus on like 1 week or less"),
# though only 2 of the 88 markets through the funnel that day were due in it, and The House found buying there earned
# nothing in the backtest (PR 86): the soonest first.
DAYS_BAND = (1.0, 30.0)
FUNNEL_VOL7 = 10_000.0   # "all the big markets": dollars traded in the last 7 days (Dec 7: 1,502 of 107,514 open)
CASH_GATE = 5.0          # dollars free (the wallet less resting orders): under it no bet can be bought (5 shares at
                         # 75-95c cost $3.75-4.75), so the scan researches the held markets due for review only
MAX_SPREAD_TAKE = 0.03   # an EXIT sells at the bid only in a book this tight; wider, it rests a tick inside
MAX_SPREAD_MAKE = 0.06   # no entry, bought at the ask or rested, in a book wider than this (the scan skips them)
LANES = ("politics", "geopolitics", "tech", "culture", "science", "finance")   # sports, esports, crypto, mentions
                                                                                # and "other" are not kept topics
# No weather markets (João, 2026-12-06: "from now on dont trade weather markets"). A weather market asks about the
# weather itself: a temperature, rain or snow, a storm, heat or cold, a climate record (the hottest year, El Niño, sea
# ice). It is never put on an agenda, researched, forecast or bought (`scan.weather`, `size`, and the executor on
# João's server), and one held from before rides to its settlement: no council re-estimates it and the watcher wakes
# none for its moves. Polymarket's weather fee category also holds disease counts (measles, a pandemic): not weather, so
# they stay in, as the science lane. WEATHER is matched against the question, the event's title, the slug and the
# specific tags; the executor keeps a copy (a test holds the two equal). Its exceptions are names: Snow White, Jon
# Snow, Snow Patrol, Tornado Cash, the Eurofighter Typhoon, triple j's Hottest 100.
WEATHER = (r"temperature|[°º]\s*[cf]\b|\bweather\b|hurricanes?\b|"
           r"(?<!eurofighter )typhoons?\b(?![- ](?:jets?|fighters?))|cyclones?\b|tornado(?:es|s)?\b(?![- ]cash)|"
           r"(?:tropical|named|winter|ice)[- ]storms?\b|storm[- ]surge|blizzards?\b|"
           r"(?<!jon )\bsnow(?:fall|storms?|s|y|ing)?\b(?![- ](?:white|patrol))|\brain(?:fall|s|y|ing)?\b|"
           r"precipitation|heat[- ]?waves?\b|cold[- ]?(?:snaps?|waves?)\b|hottest(?![- ]100)|warmest|coldest|"
           r"\bel[- ]ni[nñ]o\b|\bla[- ]ni[nñ]a\b|sea[- ]ice|white[- ]christmas|monsoons?\b|"
           r"wind[- ]?(?:speeds?|chill|gusts?)\b|humidity")
# Where weather markets resolve (temperature buckets: the airport's METAR on aviationweather.gov, the NWS, Wunderground)
WEATHER_SOURCES = (r"weather\.(?:gov|com)|wunderground|noaa\.gov|metoffice|meteo(?!r)|jma\.go\.jp|bom\.gov\.au|"
                   r"weather\.gc\.ca|hko\.gov\.hk|knmi\.nl|dwd\.de|aemet\.es|smhi\.se|met\.no|imd\.gov\.in")
# Polymarket's own broad tags, on weather and disease markets alike (and on a few tech ones): their words never decide.
WEATHER_GENERIC_TAGS = frozenset({"weather", "weather-&-science", "weather-science", "climate-&-science",
                                  "climate-science", "science"})
# Polymarket's weather tags: on a market with no fee category they decide as the weather fee category does.
WEATHER_CATEGORY_TAGS = frozenset({"weather", "weather-&-science", "weather-science"})
# A market in the weather fee category is weather unless it is a disease count: the science lane.
HEALTH = (r"pandemic|epidemic|measles|virus|disease|outbreak|vaccin|\bflu\b|h5n1|covid|mpox|monkeypox|ebola|polio|"
          r"cholera|dengue")
# Finance and crypto markets that follow a professional market stay out: Fed decisions track rate futures, and price
# targets (stocks, indices, coins, GPU rental prices, market caps) track their own market. Company events, listings,
# approvals and data releases stay in.
FOLLOWS_A_MARKET = ("finance", "crypto")
FINANCE_SKIP = (r"\bfed\b|federal reserve|\bfomc\b|interest rates?|\bbps\b|rate (?:cut|hike)s?|\babove\b|\bbelow\b|"
                r"\bprice\b|market cap|\$\d|up or down|\bhit\b|\breach(?:es)?\b|\bdip\b|all[- ]time high|\bath\b|"
                r"\bflip(?:s|pen)?\b|\bhigher\b|\blower\b|central bank|reserve bank|national bank|bank of [a-z]+ make|"
                r"monetary policy|policy rate|repo rate|selic|cash rate|bank rate")
# A market in any lane that resolves on another market's odds or price follows that market (Dec 7: "Le Pen's French
# presidential odds dip to 40% by December 31?" resolves on PredictionMarketOdds.com's hourly odds and reached a
# politics agenda, where a blind seat could only ask for the price's distance from the line; "Will Jensen Huang be
# named NVIDIA's next CEO and Nvidia's market cap be above $4T" reached a tech agenda on NVDA's market cap).
ODDS_SKIP = (r"\bodds\b.{0,40}\b(?:dip|drop|fall|rise|hit|reach|climb|above|below)|\bodds (?:value|of happening)\b|"
             r"predictionmarketodds|\b(?:polymarket|kalshi)(?:'s)? (?:odds|price|midpoint|probability)")
CAP_SKIP = r"\bmarket cap(?:italization)?\b"       # in the question only: rules mention caps in passing
# Counts of posts and searches ("number of tweets", João, 2026-12-07): how many times someone posts, or a search
# ranking. Matched against the question. Dec 7: 45 of the busy markets in otherwise kept topics.
COUNTS_SKIP = (r"\b(?:tweets?|truth social posts?|x posts?)\b|\bpost\s+[<>]?\s*\d|searched (?:person|people|term)|"
               r"google (?:year in search|trends)")

# The wide council (João, 2026-12-04: "it should at least investigate deeply 50 or even like 100 markets"). The funnel
# picks them; at 50 a day the council reads every survivor within two days, with no smaller council in front.
AGENDA_N = 50            # markets researched a day
TABLE_SIZE = 10          # markets a table of three talks through (five tables for 50 markets)
PER_RESEARCHER = 5       # markets a researcher takes: researchers 2k-1 and 2k cover table k
TABLE_ROOT = "/tmp/table"  # the members' private folders: /tmp/table/<session>/t<k>/<member>/r<round>.txt
TALK_SPREAD = 0.10       # members this far apart after round 1: the chair asks the table to settle the market
# The council's memory (João, 2026-12-31: "when we need to analyze some markets, like you remember the things"): a
# market seen within MEMORY_FRESH_DAYS is researched for what changed since, at half the searches of a new one
MEMORY_FRESH_DAYS = 14
MEMORY_FACTS = 60        # fact lines a memory keeps, newest first
MEMORY_TALKS = 6         # council entries a memory keeps, newest first
# An EVENT scan (`scan --markets`) leaves this file in research/<session>/: `brief` then writes the EVENT table
EVENT_MARKER = "EVENT"
# A held market joins the daily agenda only when it is due: it moved REVIEW_MOVE since a council last priced it, no
# council priced it for REVIEW_EVERY_DAYS (counted on UTC dates, so the third daily council after: cli._days_since),
# it ends within REVIEW_ENDING_DAYS, it is a catalyst trade (its exit plan), or a date on its thesis's `- Next date:`
# line falls today or tomorrow (cli._next_dates). Otherwise 40 positions would fill the 50 slots; the move watcher
# covers big moves between councils.
REVIEW_MOVE = 0.05
REVIEW_EVERY_DAYS = 3.0
REVIEW_ENDING_DAYS = 3.0
NEAR_GAP = 0.08          # shortlist: ours this far from the market with no trade at the blind number is a near miss
# Never trade markets about our own maker (section 2), nor its leaders: Dec 8, "Will Dario Amodei be TIME Person of
# the Year 2026?" reached the agenda because the pattern named only the company and the model, and the whole TIME
# field that lists him (Pope Leo XIV, Mamdani) passed with it. The executor keeps a copy, which a test holds equal.
RECUSE = r"\b(?:anthropic|claude|amodei)\b"
# Markets recused by id: about our maker in substance though the text never names it. 7562199 (a Congress hearing on
# AI and encryption risk, called over Anthropic research, Dec 10) came back onto the Dec 5 agenda and took a research
# slot it could never trade.
RECUSED_IDS = frozenset({"7562199"})
# AI benchmarks our maker's models compete on: the outcome turns on how a lab's model, ours among them, scores (Dec 9
# and Dec 12: "Will the highest score achieved on Humanity's Last Exam in 2026 be 70% or higher?" twice took a
# researcher, a censor and five seats, and the chair recused it both times). The scan recuses them like our maker.
RECUSE_BENCH = (r"humanity.?s\s+last\s+exam|\bfrontier\s?math\b|\barc[\s-]?agi\b|\bswe[\s-]?bench\b|"
                r"\blm\s?arena\b|\bchatbot\s+arena\b|\bgpqa\b|\bmmlu\b")
# Sites that refused automated fetches on every try (Dec 4-6): a phase 2 brief lists them so no researcher retries.
REFUSED_HOSTS = ("hltv.org", "liquipedia.net", "flixpatrol.com", "web.archive.org", "axios.com", "thehill.com",
                 "forbes.com", "commerce.gov", "news.usni.org", "arena.ai")   # arena.ai: HTTP 403, Dec 6
