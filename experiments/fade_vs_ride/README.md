# Fade or ride the favourite? (Polymarket, 2022–2026)

João's two mirror strategies, tested on one dataset:

- **Fade the extremes**: the crowd overrates favourites (an 80¢ side really wins ~75% of the time), so buy the other
  side.
- **Ride the extremes**: the crowd is too careful (80¢ really means ~85%), so buy the favourite.

Both enter any market whose favourite trades at or above a line (70, 80, 90 or 95¢) and hold to resolution. They are
two bets on one number, the **calibration gap**: how often the favourite won minus the price paid for it. A positive
gap pays the rider, a negative one the fader, and either has to clear the cost of trading first.

## Result (2026-12-04, results page: https://claude.ai/artifact/8S93GaYP49cZgZ2cptLRbe)

**Fading loses everywhere. Riding wins a little, and only weeks before the end.** In the 100 busiest markets each day
(14,469 markets, 9,549 events, resolved December 2022 to October 2026), favourites won slightly *more* often than
their price, never less:

| Favourite | Markets | Price | Won | Gap (points, 95%) |
|---|---|---|---|---|
| 50–60¢ | 3,372 | 54.6¢ | 55.3% | +0.7 (−0.9 to +2.3) |
| 60–70¢ | 2,659 | 64.8¢ | 63.4% | −1.4 (−3.4 to +0.5) |
| 70–80¢ | 2,528 | 74.8¢ | 75.8% | +1.1 (−0.6 to +2.7) |
| 80–90¢ | 2,854 | 85.1¢ | 87.0% | +1.9 (+0.6 to +3.1) |
| 90–95¢ | 2,363 | 92.7¢ | 94.5% | +1.8 (+0.9 to +2.6) |
| 95–99¢ | 3,413 | 97.4¢ | 98.1% | +0.7 (+0.1 to +1.1) |

Return per $1 bet after today's spread and fees (first day at or above the line, one bet per market):

| Line | Ride | Fade | Ride with 1 week to 3 months left |
|---|---|---|---|
| 70¢ | −0.3% | −14.4% | +0.4% |
| 80¢ | +0.5% (+1.1% before costs) | −18.7% | +0.7% |
| 90¢ | +0.6% | −24.1% | **+1.5%** (+0.5 to +2.3), money tied up ~22 days, ~19%/yr |
| 95¢ | +0.7% (+0.2 to +1.2) | −31.0% | **+1.6%** (+1.0 to +2.2), ~20 days, ~22%/yr |

- **Time left is what matters.** Under a week before the scheduled end the favourite is priced right (riding makes
  nothing, every year); with 1 week to 3 months left, 90–95¢ favourites paid +1.5 to +1.7% a bet, positive in
  2023, 2024, 2025 and 2026, though 2026 (+0.7%) could be zero; beyond 3 months the bet pays ~1% a year.
- **Entry moment**: the first day above the line ≈ any day above it; the last close before the end is the worst
  (ride −0.4 to −1.8%); a week or a month before the end the best (+1.4 to +2.6% at 90–95¢).
- **By area/type**: deadline markets ("will X happen by date", 9 in 10 favourites the No side) and economy/tech
  favourites are the most underpriced; politics, crypto and multi-outcome races are priced about right; favourites
  at 60–80¢ in their last week (mostly sports match winners) are 3–4 points overpriced, but fading them made money in
  2024–25 and lost in 2026 (found by looking: not a strategy).
- **Robust** to top 50 / top 300, last fill instead of the CLOB quote, and counting each event once. The day's
  average fill (VWAP) is biased (it lags the end-of-day price) and inflates the gaps by up to 8 points.
- **Next**: the 1 week to 3 months window was picked after seeing the split, so test it on fresh data (fills after
  2026-10-04) or forward on paper before any money.

## How it was tested

- **Markets**: every Polymarket CLOB market from 2022-11-21 to 2026-10-04 (on-chain fills from Hugging Face
  `SII-WANGZJ/Polymarket_data`, built into `/mnt/project-files/poly-history/` by the "nothing ever happens" study),
  labelled from Gamma (the shared market table, our own pull of every closed event, then Gamma's `/markets` by id for
  the rest: all but one of the 40,992 markets the universe ever reaches have a label).
- **Liquid at the time**: on each UTC day, the 100 markets with the most USD traded over the trailing 7 days
  (that day included), among markets that traded that day, were still open at the end of it, and had at least $10k
  in the week. Nothing from after the day decides the universe.
- **Price**: Polymarket's own charted price for the YES token at ~00:00 UTC (the end of the day), from the CLOB's
  `/batch-prices-history` (a quote, not a fill). The day's last fill and the day's average fill are robustness checks.
- **Favourite**: the side priced 50¢ or more that day. Buckets 50–60, 60–70, 70–80, 80–90, 90–95, 95–99¢; above 99¢
  is left out (no room to profit, and the price ticks are too coarse there).
- **Outcome**: the resolved payout (1, 0, or 0.5 for a voided market). Voided and archived markets stay in; markets
  whose scheduled end falls after 2026-10-04 (the fills data end) are left out, as are the few still unresolved.
- **Counting**: each market counts once per bucket however many days it spent there; each strategy takes one bet per
  market. 95% intervals are a Poisson bootstrap over **events** (1,000 draws), so a 20-candidate race or a game's
  10 lines are one draw, not twenty. A cell with fewer than 30 events is marked too few to conclude.
- **Costs** (per share, a taker hitting the book): half the spread, 0.5¢ below 95¢ and 0.15¢ above (the median
  spread on the 300 busiest open markets, measured 2026-12-04: 1¢ and 0.1¢ after the tick narrows), plus today's
  taker fee, rate × p × (1 − p) with the rate by category (sports, tech, elections and anything unlisted 0.05;
  crypto, other politics, economics, culture, weather, mentions 0.01; geopolitics 0). Fees were zero until
  2026-03-30, so today's schedule is harsher than history was. Stressed case: double the spread. No-cost case too.
- **Entry rules**: the first day at or above the line; every day at or above it (a market's days share one bet);
  the first day at or above it with 1 week to 3 months left to the scheduled end; the last close before the
  scheduled end; a week before it; a month before it.
- **Time left** is always to the scheduled end, which is known when you trade. The actual close is not: a "by
  December" market that resolves Yes in June closes early precisely because its favourite lost, so splitting on it
  would peek at the outcome.

## Caveats

- The gap moves year to year (see the year split), 2022–2023 is thin, and 2026 only has markets that ended by
  2026-10-04, so it leans to short-dated ones: compare years within the same time left.
- $1 bets: a real size walks the book past the half-spread, so the edges above are an upper bound at size.
- Many cuts (4 lines × 5 rules × 2 sides, 11 areas, 5 types, 4 years): at 95% about 1 cell in 20 is "clear of zero"
  by luck alone. Trust the overall rows and the patterns that repeat across cuts, not a single bright cell.
- Areas come from Gamma's tags (first match wins) with the question's words as a fallback; types from the question
  and the event's shape. Both are heuristics.

## Forward paper test (from 2026-12-04)

The ride window was found by slicing past data, so `paper.py` tests it on markets the backtest never saw. It reads
public prices only and places no orders. Once a day it saves the 100 busiest open markets (Gamma, by 1-week volume,
traded in the last day) with each favourite's last price, best bid and ask, the size on offer and the days left to
the scheduled end, then takes one paper bet per rule and market on the first day the market qualifies, at the live
best ask plus the market's own taker fee, held to resolution:

| Rule | Bet | Backtest to beat (per $1, after costs) |
|---|---|---|
| `ride90w` | favourite at 90–99c with 7 to 90 days left | +1.45c [+0.54, +2.24], 2,049 bets, ~47 a month; 2026 alone +0.6c |
| `ride95w` | the same from 95c | +1.60c [+0.94, +2.20], 1,616 bets, ~37 a month |

The rules were fixed before the first snapshot and are never edited (a new idea gets a new key). Bets from the first
snapshot are flagged `seed`: those markets may have crossed the line before the test began, so they are not the
backtest's first-day entries, and the headline counts only the fresh ones. Each snapshot keeps the whole top 100, so
another rule (the crowd rule's deadline markets, say) can be scored later on the same days.

How long until a verdict: the backtest's ranges imply a spread of about 20c per $1 bet at 90c and 13c at 95c. For
the backtest's edge to sit two standard errors clear of zero takes about 260 fresh bets at 95c (~7 months at the
backtest's pace) and about 730 at 90c (~15 months). If the edge is now as small as in 2026 (+0.6c), no paper test
confirms it within a year; it can still show the edge turning negative.

Data: `/mnt/project-files/fade-vs-ride-paper/` (`snapshots/<UTC time>.jsonl`, `bets.jsonl`, `outcomes.jsonl`,
`marks.json`, `report.md`). Run: `python -m experiments.fade_vs_ride.paper run` (about 3 seconds; `--dir` or
`PAPER_DIR` to write elsewhere; stdlib only).

## Files

| File | What |
|---|---|
| `paper.py` | the forward paper test: daily snapshot, paper bets at the live ask, scoring, report |
| `fetch_events.py` | every closed Gamma event (keyset pages, gzip JSONL, resumable) |
| `categorize.py` | area, market type and today's fee rate for a market |
| `build_meta.py` | one labelled row per market (shared table + our events pull) |
| `fill_missing.py` | labels the universe's remaining markets from Gamma's `/markets` by id |
| `build_panel.py` | the daily universe and the panel: one row per market-day with its prices and outcome |
| `fetch_prices.py` | the CLOB's daily charted price for every universe market (resumable) |
| `analyze.py` | calibration, the two strategies, the splits and the robustness checks -> `results.json` |
| `page.py`, `page_template.html`, `copy.json` | the results page (`page.html`) |
| `run_all.sh` | the whole pipeline, end to end |

Reproduce: `pip install pandas pyarrow numpy duckdb` (not in the desk's requirements.txt), then
`HIST=/mnt/project-files/poly-history WORK=~/data/poly bash experiments/fade_vs_ride/run_all.sh`
(about 40 minutes, mostly the events pull). Research only: nothing here places an order.
