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
# The floor (João, 2026-12-06: only bet "on ones where have big probabilities like 60% and up but we think its even
# more ... so we dont bet in ones that are very low chance, even for our thinking", then "maybe even 75% and up"): a
# side is bought only when our final number for it, the blend, gives it at least 75%. The blend sits between the
# council's number and the market's, so the council then rates the side higher still and the market lower: with the
# market at 60% the council needs about 86%. Adds to a held bet obey it too; a bet held from before is reviewed as
# always (HOLD, SELL, EXIT on its edge), never sold because of it. History (experiments/side_floor/, the crowd's price
# standing in for our number): sides at 75c+ made +2.3 to +2.8c per $1 after costs, sides under 75c lost 19-22c.
MIN_SIDE_PROB = 0.75
WIDE_SPREAD = 0.20       # seats more than 20 points apart: the stake is halved
CAP_MARKET = 0.08        # of NAV, at cost
CAP_GROUP = 0.20         # one event, tournament or person
CAP_DEPLOYED = 1.0       # João, 2026-12-04: "go one by one until the entire wallet is used up in positions"
CAP_POSITIONS = 40       # a ceiling, not a target ("I'm not saying it should have 50 things open")
CAP_CATALYST = 0.25      # all catalyst trades together
# João's server refuses what its own limits forbid (~/.poly-executor/config.json; his to change): a refused ticket
# waits there and goes stale unplaced. Live sizing stays inside them; `poly server` records his values in state.json.
EXECUTOR_DAY_USD = 60.0      # max_day_usd: all BUYs placed in any 24 hours
EXECUTOR_ORDER_USD = 15.0    # max_order_usd: one BUY, at its limit price
EXECUTOR_OPEN_ORDERS = 10    # max_open_orders: orders resting on the book at once
MIN_NOTIONAL = 1.0       # marketable buys under $1 are refused (third-party report; the first live order checks it)
PAUSE_DRAWDOWN = 0.30    # NAV 30% under the start pauses the desk for João

# Selection (section 7)
PRICE_BAND = (0.05, 0.95)
# Days to the scheduled end: at most 1.5 months (João, 2026-12-06: "only bet in markets whose resolution is at most in
# 1.5months away"; it was 60). The scan reads only this band, and `size` refuses to buy past it (a held bet past it
# is still reviewed). History: favourites at 75c+ paid about +4c per $1 in 1-7 days (22-26c a month on the money locked),
# +0.2 to +4.4c over 22-45 days, -1 to +3c over 46-60 (experiments/side_floor/).
DAYS_BAND = (1.0, 45.0)
MAX_SPREAD_TAKE = 0.03   # an EXIT sells at the bid only in a book this tight; wider, it rests a tick inside
MAX_SPREAD_MAKE = 0.06   # no entry, bought at the ask or rested, in a book wider than this (the scan skips them)
LANES = ("culture", "mentions", "politics", "geopolitics", "esports", "tech", "science", "finance", "crypto")
# No weather markets (João, 2026-12-06: "from now on dont trade weather markets"). A weather market asks about the
# weather itself: a temperature, rain or snow, a storm, heat or cold, a climate record (the hottest year, El Niño, sea
# ice). It is never scouted, researched, forecast or bought (`scan.weather`, `size`, and the executor on João's
# server), and one held from before rides to its settlement: no council re-estimates it and the watcher wakes none
# for its moves. Polymarket's weather fee category also holds disease counts (measles, a pandemic): not weather, so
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

# The wide council (João, 2026-12-04: "it should at least investigate deeply 50 or even like 100 markets ... like if
# a person was saying like it would scroll through the entire thing, see the odds of each market and decide")
AGENDA_N = 50            # markets researched in depth a day; 100 once a day fits in about three hours
SCOUTS = 5               # scouts skim every eligible market, prices in view, on the sealed side
SCOUT_PICKS = 8          # each scout's picks for the deep, blind pass; the four queues fill the rest of the 50
SEAT_BATCH = 10          # markets per seat instance in the blind pass, so no forecaster juggles 50 at once
# A held market joins the daily agenda only when it is due: it moved REVIEW_MOVE since a council last priced it, no
# council priced it for REVIEW_EVERY_DAYS, it ends within REVIEW_ENDING_DAYS, it is a catalyst trade (its exit
# plan), or a date on its thesis's `- Next date:` line falls today or tomorrow (cli._next_dates). Otherwise 40
# positions would fill the 50 slots; the move watcher covers big moves between councils.
REVIEW_MOVE = 0.05
REVIEW_EVERY_DAYS = 3.0
REVIEW_ENDING_DAYS = 3.0
NEAR_GAP = 0.08          # shortlist: ours this far from the market with no trade at the blind number is a near miss
RECUSE = r"\b(?:anthropic|claude)\b"   # never trade markets about our own maker (section 2)
# Markets recused by id: about our maker in substance though the text never names it. 7562199 (a Congress hearing on
# AI and encryption risk, called over Anthropic research, Dec 10) came back onto the Dec 5 agenda and took a research
# slot it could never trade.
RECUSED_IDS = frozenset({"7562199"})
# Sites that refused automated fetches on every try (Dec 4-6): a phase 2 brief lists them so no researcher retries.
REFUSED_HOSTS = ("hltv.org", "liquipedia.net", "flixpatrol.com", "web.archive.org", "axios.com", "thehill.com",
                 "forbes.com", "commerce.gov", "news.usni.org", "arena.ai")   # arena.ai: HTTP 403, Dec 6
