# Strategy hunt: pre-registration (committed 2026-12-04 22:54 UTC, before any result of the ideas below)

Each section's time is its commit time (`git log`); an earlier version of this file gave estimated times that were
wrong (they ran up to 90 minutes late).

João (2026-12-04 22:47 UTC): find Polymarket strategies better than the crowd rule, any kind ("by type of market, by
area of market, by anything"), searching until 02:00 UTC.

**Baseline** (experiments/nothing_ever_happens, rebuilt by `export_baseline.py`): by-date units in the daily top 100,
the crowd's favourite at 80-99c, first day it qualifies 8-30 days before the scheduled end, held to the end; 10% of
equity on Yes favourites, 5% on No. 567 bets, +3.74c per $1, $100 -> $309.7 (in-sample), $228.7 at 5% flat.

**Data and timing** (panel.py): the daily top 300 by trailing 7-day volume (ranked through d-1, at least $5k), the
baseline's timing (decide at 21:00 UTC on the pre-21:00 VWAP, fill on the evening's fills else the next day's VWAP,
days under $100 ignored), its costs (half a tick of spread, the taker fee from 2026-03-30) and its handling of open
bets (last mark less half the spread). One bet per market: the first day it qualifies.

**Split.** Development: bets decided up to 2025-07-31. Holdout: decided after 2025-07-31 (to 2026-10-04). Ideas are
judged on development first; only the ideas that pass go to the holdout, once. The baseline's settings were chosen on
all years, so it is in-sample in the holdout too (the comparison favours the baseline).

**Round 1 ideas** (side = the outcome bought; "favourite" = the side priced 50c+ in a binary market; non-sports =
area not Sports or Esports; windows are days left to the scheduled end):
- I1a Deadline markets (regex "by <date>") in the top 300: favourite 80-99c, 8-30 days.
- I1b The same, only markets ranked 101-300 (outside the baseline's universe).
- I2 Every non-sports market except match winners and spreads: favourite 80-99c, 8-30 days.
- I3 Yes favourites, every non-sports market: Yes priced 80-99c, 8-30 days.
- I4 Sell the field: multi-outcome events (negRisk, 3+ outcomes), No on every outcome priced 1-20c, 8-30 days.
- I5 Rising favourites: I2 when the favourite rose 3c+ over the last 7 days.
- I6 Buy the scare: a non-sports favourite that traded at 90c+ in the last 7 days, now 55-85c, 8-30 days left.
- I7 Maker entry on the baseline's bets: a resting bid 1c under the 21:00 price for 3 days, filled only if the market
  trades through it (1c beyond), paying the bid with no fee or spread; unfilled bids are no bet.
- I8 Short horizon by area: non-sports favourites 80-99c with 2-7 days left, per area.
- I9 Certainty sleeve: non-sports favourites 97-99.9c, 8-30 days (to use the baseline's idle cash).
- I10 Each idea's breakdown by area and type is printed for the record, but no cell is picked from it in round 1.

**Pass bar (development):** at least 50 bets, cents per $1 above zero with a 95% range (resampling whole events)
above zero. **Holdout bar:** cents per $1 above zero on at least 30 bets, and, run as a second sleeve next to the
baseline in one $100 account (5% a bet on the new sleeve), more money at the end than the baseline alone without a
deeper worst drop than baseline at the same total stake. Every result is reported, failures included.

## Round 1 outcome (committed 2026-12-04 22:58 UTC) and round 2 (written before running it)

Round 1: only I9 (non-sports favourites at 97-99.9c, 8-30 days, top 300) passed the development bar (+1.45c, 95%
range +1.05 to +1.74, 822 bets); its holdout was +1.39c (368 bets). Every other idea failed it (I1a +1.26c, I1b
+2.00c, I2 +0.84c, I3 +3.14c, I4 +0.24c, I5 +1.48c, I6 +3.18c, I8 +0.54c on development, all with ranges reaching
below zero). Added next to the baseline, every sleeve lowered the account, I9 included ($295 vs $310): the sleeves took
the cash the baseline's better bets needed. The baseline leaves 59% of the account in cash on average.

Round 2 (portfolio construction; the holdout window is 2025-08-01 on, as before):
- R2-1 Cash sleeve: the baseline first; idle cash buys I9 bets (5% or 10% of equity a bet), and an I9 position is sold
  (at the day's mark less half the spread and the taker fee, highest-priced first) whenever a baseline bet needs the
  cash. Judged on the whole period and the holdout window against the baseline alone, at its worst drop.
- R2-2 The same with I9 replaced by the rising Yes favourites (I5 bets on the Yes side). Picked from round 1's
  printed breakdown, which showed its holdout, so its holdout is not clean; reported for the record only.
- R2-3 I7, the maker entry, on the baseline (pre-registered in round 1).
- R2-4 I9 alone at 10%, 15% and 20% a bet (the steady option, bigger).

## Round 2 outcome (committed 2026-12-04 23:00 UTC) and round 3 (written before running it)

Round 2: R2-1 passed. The baseline plus I9 on its idle cash, sold to fund the baseline's bets: $100 -> $400 at 5% a
sleeve bet, $432 at 10%, $472 at 20% (worst drop -19.0 to -19.2%, baseline alone $310, -19.4%); holdout window $184 /
$190 / $198 vs $163 (worst -14.4 to -14.6% vs -14.9%). Never sold, the same sleeve lowers it ($296). R2-2 (rising Yes
favourites as the sleeve): $322 at 5%, worse at 10-20%. R2-3 (maker entry) failed: the bids fill when the price falls
(adverse selection); filled bids made -0.6 to -2.7c per $1 when a fill needs the day's average through the bid, and
the bets that never dipped (+4.2 to +5.8c) are the ones it misses; the account ends at $87-187. R2-4: I9 alone $170
(5%), $212 (10%), $237 (20%), worst drop -5% to -11%.

Round 3:
- R3-1 Robustness of R2-1, nothing picked from it: the sleeve's costs (entry and sale) x2 and x3; its orders filled a
  day late; the sleeve with sports included, at 96-99.9c, with 2-30 and 8-60 days left, top 100 only; each at 10% a
  sleeve bet next to the baseline, whole period and holdout window.
- R3-2 Short-horizon cash sleeve: non-sports favourites at 97-99.9c with 2-7 days left, at 10%.
- R3-3 Baseline add-on: a second baseline-sized bet on a baseline market 7 days after the first, if its favourite is
  still at 80-99c with 8+ days left (same side), funded like the baseline.
- R3-4 Leaders of non-sports multi-outcome contests (the leading outcome's Yes at 80-99c, 8-30 days) as the sleeve, at
  5% and 10%; for the record (round 1's breakdown showed its numbers).

## Round 3 outcome (committed 2026-12-04 23:03 UTC) and round 4 (written before running it)

Round 3: the cash sleeve held up (costs x2 $417, x3 $404, filled a day late $397, sports included $445, 96-99.9c
$438, 8-60 days $436, top 100 only $357, vs $310; holdout window $169-203 vs $163). With 2-30 days it fell to $338
(worst -28%) and the 2-7-day sleeve lost money in the holdout (-0.15c): 97c+ favourites in their last week are priced
right. R3-3 (a second entry) failed: +2.2c per $1 vs +5.8c for the same markets' first entries, account $312 with a
-32% worst drop. R3-4 (multi-outcome contest leaders as the sleeve): $325-328 vs $310, holdout $180-192 vs $163, on
123 bets whose development range reaches below zero: a lead, not a pass.

Round 4 (N10 in strategy_lab/PREREGISTRATION.md, never run): crypto price-target markets vs a lognormal model.
- Markets: Crypto-area markets in the panel whose question names BTC/Bitcoin, ETH/Ethereum, SOL/Solana or XRP and a
  dollar level, as one of: "reach/hit $X" (touch from below by the end date), "dip/fall/drop to $X" (touch from above),
  "above $X on <date>" or "below $X on <date>" (where it ends). Anything else (ranges, "up or down") is skipped.
- Spot and volatility: Binance hourly closes (data-api.binance.vision): the close at 21:00 UTC on the decision day,
  and the realised volatility of the last 30 days of hourly returns, annualised. Time left: to the market's end date.
- Model (no drift): touch = 2 x (1 - N(|ln(X/S)| / (s sqrt T))); ends above = N((ln(S/X) - s^2 T/2) / (s sqrt T)).
  A market already through its touch level at the decision is skipped.
- N10-a: bet the side whose model probability beats its price by 5c or more (and N10-b: 10c or more), 2-30 days left,
  the first day per market. N10-c: the crowd's favourite at 80-99c with 8-30 days left, split by whether the model
  agrees (model >= price) or not. N10-d: N10-a with the volatility x 1.25 (the market prices implied, not realised,
  volatility).
- Bar: as round 1 (development range above zero on 50+ bets; holdout above zero on 30+), then as a sleeve.

## Round 4 outcome (committed 2026-12-04 23:12 UTC) and round 5 (written before running it)

Round 4: N10-a +8.1c (dev -7.8 to +15.0), N10-b +12.9c (dev +10.8c, -1.5 to +23.8; holdout +19.7c on 82), N10-d
+11.5c; all fail the development bar. N10-c: the crowd's crypto favourites the model agrees with +2.4c vs -2.2c, no
gap in the holdout. N10-b's profit is 68% five events.

Round 5 (an out-of-family test of the model idea): N10-e, the crypto "between $X and $Y on <date>" markets that round 4
skipped, priced by the same model (P(X < S_T < Y) from the end-above formula at both edges), same rules as N10-b: bet
the side the model favours by 10c+, 2-30 days left, first day per market. These markets played no part in forming
the idea, so they are a fresh test of it. Bar: as round 1.

## Round 5 outcome (committed 2026-12-04 23:13 UTC) and round 6 (written before running it)

Round 5 was inconclusive: the range markets almost all end within a day, so 2 bets qualified.

Round 6, two classic betting-market biases on soccer, which no earlier study here split out. Universe: the soccer
markets in fade_vs_ride's labels (selected on pre-game volume: in the top 300 by 7-day volume while still open),
whose gamma end date is the kickoff. Decide at 21:00 UTC on the day before the kickoff's day, fill on that evening's
fills only (21:00-24:00 UTC, at least $100; no next-day fill, which could be in play), the usual spread and fees.
- S-a Draws: buy Yes on "Will A vs. B end in a draw?" at any price from 5c to 60c.
- S-b Unders: buy Under on soccer "O/U 2.5" markets at any price from 5c to 95c.
Reported with the opposite side, by year and development/holdout. Bar: as round 1.

## Round 6 outcome (committed 2026-12-04, see git log) and round 7 (written before running it)

Round 6 is inconclusive: soccer markets on Polymarket only became liquid in 2025, so development has 17 draw bets and
no unders. Draws Yes +11.7c on 234 bets (-13.8 to +40.3), 2025 -8.8c, 2026 +20.0c; unders +1.8c on 139 (-16 to +18).

Round 7 (bar as round 1 unless said):
- R7-a Central-bank decisions: markets of events whose title names a central bank or a rate decision (Fed, FOMC,
  ECB, Bank of England, Bank of Japan, Bank of Canada, RBA, RBI, SNB, "interest rate"), the favourite side at
  80-99c, 1-30 days left.
- R7-b New markets: non-sports, non-game favourites at 80-99c with 8-30 days left, in markets whose first fill was
  at most 14 days before.
- R7-c Twins: two markets with the same question (lower-cased, spaces collapsed) and the same end day, both priced at
  21:00 the same day 4c+ apart: buy Yes in the cheaper and No in the dearer at that evening's fills, held to the end
  (pays 1 per pair if they resolve alike). Judged per pair after costs; no development bar (an arbitrage is judged on
  whether it pays every time).
- R7-d Crypto ladder breaks: in one event, two "reach/hit" levels X1 < X2 with Yes(X2) at least 2c above Yes(X1) at
  21:00 (or "dip" levels X1 > X2 likewise): buy Yes X1 and No X2 at that evening's fills (pays at least 1 per pair);
  judged like R7-c.

## Round 7 outcome and round 8 (committed before running; times in git log)

Round 7: R7-a central-bank decisions +6.6c on 106 bets (2 lost), development +5.0c (-2.2 to +9.7): just misses the
bar; holdout +9.6c. R7-b new markets +0.0c (older markets +1.8c): fails. R7-c twins: no pairs. R7-d ladder breaks:
none once each level's direction is read against the spot (Polymarket phrases levels below the spot as "reach" too;
the first run's 46 "breaks" were that mistake).
Round 8 (after the fact, not a pass): the central-bank bets the crowd rule does not already make add nothing
reliable (+3.5c on 67, -5.0c in 2024; the account falls to $287); the ones it makes earn +11.9c (39, none lost).
The cash sleeve capped at one open bet per event: $408 vs $432 uncapped, holdout $183 vs $190.

Round 9 (N10-f, a fresh test of the volatility model on a different family): crypto level markets that end the next
day (1 day left at the 21:00 UTC decision: "above $X on <date>", "below", "between $X and $Y", "reach/dip"), priced by
the same model (ranges as the difference of two end-above probabilities; touch direction from the level vs the
spot); bet the side the model favours by 10c+ at that evening's fills only (no next-day fill: it would be near the
settlement); the usual costs. Bar as round 1.

Outcome (run 23:20 UTC): fails. 557 next-day markets priced; the model's Brier score is a little better than the
crowd's (0.0756 vs 0.0795), but its 10c+ calls lose: 106 bets, -2.35c [-16.79, +14.87], dev -7.96c. The split by
side repeats round 4's pattern: the model's No calls +8.81c (70 bets, n.s.), its Yes calls -24.04c [-44.20, -5.23]
(36 bets). Where the model says an extreme move is likelier than the crowd thinks, the crowd is right.

## Round 10 and round 11 (written before running either)

Round 10 (pre-game sports favourites; new data). Sports matches only enter the top-300 ranking after their game, so
the panel never saw them before kick-off. New metadata: the Hugging Face dataset's markets.parquet (same revision as
the fills; every market, not just the top 300), so games are not selected on their own game-day volume.
- Markets: the main match market of a game, slug exactly `<league>-<team1>-<team2>-<YYYY-MM-DD>`, two named outcomes
  (not Yes/No, Up/Down, Over/Under), resolved 1/0 (voided games skipped). Families for the report: US pro (nba, nfl,
  mlb, nhl, wnba), US college (cbb, cfb, cwbb), tennis (atp, wta, itf), esports (cs2, lol, dota2, val, ...), other.
- Timing: decide at 21:00 UTC on the day before the slug's date, with the usual decision rule (the VWAP before 21:00
  if $100+ traded, else the last $100+ day's VWAP up to 3 days old); fill on that evening's fills (21:00-24:00 UTC,
  $100+), never the next day (the game). Games whose start (gamma's end date, or end date less 7 days, when its UTC
  date is the slug's) falls before the end of the fill evening are dropped. Paid back the day after the game.
- Costs: half a tick of spread (0.5c; 0.05c beyond 4-96c) and the sports taker fee 0.05 x p x (1-p) from 2026-03-30.
- S1 (main): back the favourite at 70-95c. S2: the favourite at 55-70c. S3: the underdog at 5-30c (S1's mirror).
  Reported by family and year; S1 also decided two days before the game (robustness).
- Bar: as round 1 (development range above zero on 50+ bets, holdout above zero on 30+), then as a sleeve next to
  the crowd rule.

Round 11 (three sleeves): the crowd rule first; on the idle cash, R3-4's contest leaders (leading outcome's Yes at
80-99c, non-sports multi-outcome, 8-30 days, top 300) at 5% a bet and the cash sleeve (I9) at 10%, both sold to fund
the crowd rule, highest-priced first; one bet per market (leaders first). Bar: above the crowd rule + cash sleeve on
the whole period, from Jan 2024 and in the holdout window ($432 / $356 / $190.5), with a worst drop no more than one
point deeper (-19.1% / -14.4% in the holdout).

Outcome of rounds 10 and 11 (run 23:30-23:35 UTC): both fail.
- Round 10: 102,411 two-way games, 9,204 priced the evening before. S1 (favourite 70-95c) +0.20c [-1.67, +2.13] on
  2,792 bets (development +1.52c [-3.61, +6.40] on 401); no family passes; with costs doubled -0.71c. S2 (55-70c)
  -1.25c. S3 (underdogs 5-30c) -11.82c [-19.41, -4.13]: the longshots lose, but backing the favourite only pays the
  costs. As a sleeve it wrecks the account (2%: $211, worst -43%): dozens of games a day tie up the cash.
- Round 11: three sleeves $409.7 / $337.7 / $202.3 (worst -19.0% / -19.2% / -14.2%) vs the crowd rule + cash sleeve
  $431.6 / $356.1 / $190.5. Better in the holdout, worse over the whole period and from 2024: fails.

## Round 12 (written before running it): decided outcomes waiting for resolution

The weather idea (forecasts vs the temperature markets) is dropped untested: the forecast archive (Open-Meteo)
answers 429 from the cloud. Instead, markets whose outcome is already decided but not yet paid out: the cash sleeve
broke in a market's last week before its end (the event can still happen), but after the end only the payout is left.
- S4 sports after the game: the panel's two-way match markets (round 10's slug rule) on a decision day after the
  slug's date, favourite at 97-99.9c, first qualifying day, the panel's usual timing and costs.
- S5 non-sports past the scheduled end: the panel's non-sports markets on a decision day after gamma's scheduled end
  date, favourite at 97-99.9c, first qualifying day.
- Bar: as round 1 for each, then each at 10% a bet added to the cash sleeve's sold sleeve (crowd rule first): above
  the crowd rule + cash sleeve on the whole period, from Jan 2024 and in the holdout ($432 / $356 / $190.5), with a
  worst drop no more than one point deeper.

Outcome of round 12 (run 23:28 UTC): fails. S4 (sports after the game) found 1 bet: by the evening after a game the
match market is closed. S5 (non-sports past the scheduled end, 97-99.9c): 523 bets, +0.55c [+0.09, +0.82], development
+0.53c [-0.17, +0.92] (fails the bar), holdout +0.60c; one loss in 523 (Indian election, BJP majority: decided at
97c+, filled at 93.8c); the payout takes 11 days on average. In the sold sleeve it lowers the account ($412 vs $432):
it takes cash from the better cash-sleeve bets.

## Round 13 (written before running it): follow the smart wallets

The fill tape (quant.parquet) names both wallets of every fill. Idea: some wallets are consistently right; copy their
big trades a few hours later, at the usual fill times.
- Data: every fill of $1,000+ (5.78M fills, $24.2B), YES perspective; `side` is the taker's direction (BUY = the
  taker gains YES shares, the maker loses them). Outcomes from the dataset's markets.parquet (resolved 1/0 only).
- Scoring (training): fills in markets whose scheduled end is before 2025-01-01. Each fill moves a wallet's YES shares
  by +/-s; its mark-to-resolution P&L is s x (payout - price). Per wallet: P&L summed by market, the $ it traded.
  Smart wallet: 20+ markets, P&L per $ traded of +5% or more, and t >= 3 across its markets (mean / sd x sqrt n).
- Copying (test, from 2025-01-01): a smart wallet's fill of $1,000+ that adds YES shares is a signal to buy YES (adds
  NO, i.e. sheds YES: buy NO). Fills before 21:00 UTC are acted on that evening (the fills from 21:00, $100+), else
  the next day's VWAP ($100+); fills after 21:00 wait for the next day's 21:00. One bet per market (the first
  signal). Costs: half a tick of spread (0.5c; 0.05c beyond 4-96c) and the taker fee from 2026-03-30 at the market's
  rate where gamma has it, else 5% (the highest). Open bets at their last price less half the spread.
- Bar: as round 1, with the development window = signals from 2025-01-01 to 2025-07-31 (out of sample for the
  scoring) and the holdout = after; then as a sleeve next to the crowd rule. Also reported: copying the wallets the
  scoring ranks worst (the mirror check).

Round 14 (a cost check, not a strategy; written before running it): the cash sleeve's gain depends on selling within
~1c of the market. From the fill tape's taker side, measure for every cash-sleeve market and day held the gap between
the day's VWAP on our side and the price taker sells of our side got (and taker buys paid). Re-run the account with
the measured haircut if it is above the assumed 0.05c.

Round 15 (written before running it, and before any round 13 result): follow fresh big money into longshots (the
insider pattern: a new wallet's first big bet on an unlikely outcome).
- Data: round 13's $1,000+ fills. A wallet's first $1,000+ fill anywhere in the tape is its "first big fill".
- Signal: a first big fill of $5,000+ that adds shares of a side priced under 30c at that fill (either role).
- Copy: round 13's timing, costs and one-bet-per-market rule; all years (development = signals to 2025-07-31,
  holdout after). Bar as round 1, then as a sleeve next to the crowd rule at 2% a bet.
- Mirror check: the same with the side priced 70c or more (fresh money into favourites).

Outcome of round 14 (run 23:38 UTC): the sleeve holds at the measured costs. Over 15,177 cash-sleeve market-days at
97c+, taker sells of our side got 0.12c under the day's VWAP on average (median 0.06c, 90th percentile 0.31c) and taker
buys paid 0.14c over it; the account assumed 0.05c. At 0.13c each way: $414.4 / $342.7 / $187.7 (worst -19.2% /
-19.3% / -14.5%) vs $431.6 / $356.1 / $190.5 as assumed and $309.7 / $264.9 / $163.1 for the crowd rule alone; at
three times the measured cost $362.7 / $302.3 / $178.6.

Outcome of rounds 13 and 15 (run 23:44-23:50 UTC), and a bug found on the way.
- Bug: the dataset's markets.parquet often stores a closed market's final book prices (['0.0005', '0.9995']) rather
  than 1/0. The first run read those markets as unresolved and valued them at the last day's whole-day VWAP, which for
  a live game can be far from where it ended: round 15's first run showed +262c per $1 from 0.1c bets on games already
  lost (results/round15_fresh_first_run_bug.txt). Fixed (wallets.payout_yes: a closed market at 98c+/2c- paid that
  side; open bets at the last evening VWAP), then rounds 10, 12, 13 and 15 were re-run with nothing else changed
  (round 12: S4 2 bets, S5 unchanged).
- Round 10 re-run (127,472 games now, 11,952 priced): S1 +0.04c [-1.58, +1.65] on 3,583 bets; S2 -1.41c; S3 -12.41c
  [-18.68, -6.30]: the verdict is unchanged (fails).
- Round 13: only 4 wallets meet the smart bar (20+ markets before 2025, +5% per $ or better, t >= 3). Copying them
  from 2025: 106 bets, -31.1c [-48.7, -11.6] per $1 (their longshot buys -85c); copying the 5 worst wallets -29.1c.
  Fails: a few hours later, at our fill times, past winners' trades carry no edge we can take.
- Round 15: fresh wallets' first $5,000+ bets on longshots (under 30c): 3,296 bets, -69.8c [-76.5, -62.4], won 4.5%
  at 5.6c paid; every year negative. Fresh money into favourites -0.5c. Fails: big new money on longshots is mostly
  gamblers, not insiders.

## Round 16 (written before running it)

- R16-a, a cross-check of another hunt thread's finding (PR 66, written there, not tested here before): its "which
  one?" favourites (multi-outcome markets in the daily top 100, the crowd's favourite at 90-97c, 8-30 days, 10% Yes /
  5% No) next to the crowd rule, with and without the cash sleeve, on this engine. PR 66 reports crowd rule + both
  $487 vs $310 on its engine. Bar for "stacks": above the crowd rule + cash sleeve here ($432 / $356 / $190.5), worst
  drop no more than one point deeper.
- R16-b, fade the whale's longshot: non-sports, non-game top-300 markets, 8-60 days left; on a day when takers bought
  $10,000+ of the side priced under 30c in $1,000+ fills before 21:00 UTC and that side's pre-21:00 VWAP is above the
  day before's, bet the other side (the favourite) at the usual evening fill; first qualifying day per market; held
  to the end. Bar as round 1, then at 10% in the cash sleeve's sold sleeve.

Outcome of round 16 (run 23:49 UTC).
- R16-a stacks: 129 "which one?" bets, +4.96c [+3.11, +6.17], development +4.72c [+2.61, +6.15], holdout +6.19c
  [+5.21, +7.22] on 21 bets (under the 30 the holdout bar asks for), 1 loss. Crowd rule + which one + cash sleeve:
  $471.7 / $388.8 / $195.4 (worst -18.7% / -18.8% / -14.1%) vs crowd rule + cash sleeve $431.6 / $356.1 / $190.5.
  PR 66 found the rule; this engine confirms it.
- R16-b fails: 1,025 fades, +3.65c [-0.95, +10.62], development range below zero; its 97c+ part is just the cash
  sleeve (+1.34c); in the sold sleeve it wrecks the account ($81): 10% stakes on 54-90c favourites, sold at a loss.

## Round 17 (written before running it): the same liquid-favourite rule on binary markets

R16-a suggests the edge lives in liquid favourites at 90-97c with 8-30 days left, not in multi-outcome markets as
such. R17-a: binary markets (not multi-outcome, not games), non-sports, daily top 100 (vol7 >= $10k), not already
crowd-rule markets, the crowd's favourite at 90-97c, 8-30 days, 10% Yes / 5% No, held next to the crowd rule. Bar:
round 1's per bet, and crowd rule + which one + R17-a + cash sleeve above crowd rule + which one + cash sleeve
($471.7 / $388.8 / $195.4) in all three windows, worst drop no more than one point deeper. R17-b (a check of the
liquidity reading, not a candidate): R16-a's rule on ranks 101-300.

Outcome of round 17 (run 23:51 UTC): fails. R17-a found only 22 binary liquid favourites outside the crowd rule's
markets (+2.28c, range below zero; adding them lowers the whole-period account to $447). R17-b: the "which one?"
rule on ranks 101-300 makes +1.89c [-0.87, +4.10] vs +4.96c in the top 100: the edge is in the most liquid markets.

## Round 18 (written before running it): stress tests, not new strategies

- R18-a, the combined account (crowd rule + "which one?" favourites + cash sleeve): (i) the two added parts filled a
  day late; (ii) their costs doubled (entry and sale); (iii) both. The crowd rule's own bets stay as exported.
- R18-b, a walk-forward check of the cash sleeve's settings: on the development window only (bets decided up to
  2025-07-31), pick the best of 12 sleeves (97c is one of 95, 96, 97, 98c floors; 8-30 days one of 8-30, 8-60,
  15-45) by the development account next to the crowd rule; then report every setting's holdout account. Passes if
  the setting picked on development data also beats the crowd rule alone in the holdout.

Outcome of round 18 (run 23:53 UTC): both pass.
- R18-a: the combined account stays above the crowd rule alone ($310 / $265 / $163) under every stress: day-late
  fills $425.0 / $350.1 / $194.2, doubled costs $447.7 / $369.7 / $191.8, both $403.6 / $333.1 / $190.5, worst drops
  -18.6% to -19.0% (holdout -14.1% to -14.5%).
- R18-b: picked on the development window alone, the best sleeve is 97c / 8-60 days (development $228.6 vs $189.2
  for the crowd rule alone); its holdout account is $190.5 vs $163.1. All 12 settings beat the crowd rule alone in
  the holdout ($178.0 to $202.6): the sleeve does not hang on its exact settings.

## Round 19 (written before running it): a calibration map, learned on development data only

Instead of hand-picked rules, let the development data say where the crowd's favourite is underpriced, then trade
only those cells in the holdout.
- Observations: panel markets (top 300), the favourite bought on the first day in each days-left bucket (2-7, 8-30,
  31-90), the usual timing and costs, held to the end.
- Cells: area group (sports and esports / crypto / politics and geopolitics / everything else) x market type (game /
  multi-outcome / deadline / other) x favourite price (50-70, 70-80, 80-90, 90-95, 95-97c) x days left (3 buckets) x
  rank (top 100 / 101-300): 480 cells. 97c+ is left to the cash sleeve.
- Selection on development bets only (decided up to 2025-07-31): 40+ bets, mean above +1.0c per $1 and the 95% range
  (by event) above zero.
- Test: the holdout bets of the selected cells, minus markets the crowd rule or the "which one?" rule bet. Bar: holdout
  mean above zero with its range above zero on 30+ bets, and crowd rule + which one + map cells (10% Yes / 5% No,
  held) + cash sleeve above the combined account in the holdout ($195.4) with a worst drop no more than one point
  deeper. With 480 cells, a dozen false positives are expected on development data; only the holdout counts.

Outcome of round 19 (run 23:55 UTC): fails. 5,650 observations in 350 cells; 3 cells pass on development data
(crypto deadline 80-90c 8-30d ranks 101-300 +8.3c; politics multi-outcome 90-95c and 95-97c 31-90d ranks 101-300
+5.1c and +3.6c). Their 44 holdout bets lose 9.9c [-22.3, +1.1] (the crypto cell flips to -17.9c; the two politics
cells hold, +7.2c and +3.2c, on 21 bets); adding them sinks the holdout account to $120 (-32%) vs $195. Data-mined
cells do not survive; the economically motivated rules (liquid status-quo favourites, the 97c+ sleeve) do.

## Round 20 (written before running it): front-loaded deadline ladders

A "by <date>" market often has siblings with later dates in the same event. With a roughly constant hazard, the near
market's Yes should be about (days left near / days left far) of the far market's. When the crowd prices the near date
at twice that ratio or more, it is front-loading the event (impatience).
- Near markets: panel deadline markets (top 300) with 8-30 days left, not bet by the crowd rule or "which one?"; the
  far sibling: the same event's market with the latest scheduled end, 30+ days after the near one's (any rank; prices
  from the daily fills: that day's VWAP before 21:00 if $100+, else the last $100+ day up to 3 days old).
- R20-a: near Yes at 5c+ and near Yes / far Yes >= max(0.6, 2 x days-left ratio): buy No on the near market at the
  usual fill, first qualifying day, held to the end. R20-b (the mirror, a check): near Yes / far Yes <= half the
  days-left ratio: buy Yes on the near market.
- Bar as round 1.

Outcome of round 20 (run 23:57 UTC): fails on too little: only 108 near deadline markets outside the crowd rule's
have a priced later sibling; R20-a 23 bets, -34.0c; R20-b 17 bets, all lost (Yes at 1.2c). Ladders mostly live in
the crowd rule's own markets.

## Round 21 (written before running it, 00:07 UTC): daily temperature markets

New data: "Highest/lowest temperature in <city> on <date>?" events (one market per temperature bucket), almost all
from Dec 2025 on, so they played no part in anything above; prices from the daily fills, markets from the dataset's
metadata (every market, not only the top 300).
- Markets: question names a highest or lowest temperature and a date, the event has 3+ buckets, the market resolved
  1/0 (closed and 98c/2c counts as paid). Target day = the UTC date of the scheduled end (checked against the
  question's month and day; mismatches dropped).
- Timing as everywhere: decide at 21:00 UTC the day before the target day on that day's VWAP before 21:00 ($100+),
  else the last $100+ day up to 3 days back; fill on that evening's VWAP after 21:00 ($100+), else no bet. Costs: half
  a tick (0.5c, 0.05c beyond 4-96c) and the taker fee from 2026-03-30 at the weather rate (0.01 x p x (1-p)).
- R21-a: Yes on the event's favourite bucket (the highest decision price among its priced buckets) if priced 25-95c.
- R21-b: No on every bucket whose Yes is priced 3-15c (the longshot buckets).
- Development = target days up to 2026-03-31, holdout = after (the hunt's usual split leaves under 300 events in
  development). Bar as round 1 (development 50+ bets, mean and range by event above zero; holdout mean above zero).
- Checks (not the verdict): by price band; costs doubled; fee rate 0.05; cities east of UTC+8 (where the evening fill
  runs into the local afternoon) left out.
- If one passes: at most 5 such bets a day (the most-traded events that evening), 2% a bet, held next to the crowd
  rule + "which one?" + cash sleeve account; passes if the account beats $472 / $195 (whole / holdout) with a worst
  drop no more than one point deeper.

## Round 22 (written before running it, 00:07 UTC): word-mention markets

"Will <person> say <word> during <event>?" markets (question says say / says / mention), all of them from the
dataset's metadata (19,471; the panel saw only the most-traded ones in the top 300).
- Target day = the UTC date of the scheduled end; decide the day before at 21:00 UTC, fill that evening, exactly as
  round 21, the market undecided at the decision (2-98c). Fee rate 0.01 (mentions).
- R22-a: No when Yes is priced 3-30c (bet against the word). R22-b (the mirror): Yes when Yes is priced 70-97c.
- Development = decided up to 2025-07-31, holdout = after. Bar as round 1.
- Checks: without the markets the panel ever held (fresh markets only); costs doubled; by price band; one bet per
  event.

Outcome of round 21 (run 00:09 UTC): fails. 14,653 temperature events, 12,607 priced the day before. R21-a
(favourite bucket, 25-95c): 6,058 bets, -0.64c [-3.54, +2.07], development +2.91c [-5.13, +11.16], holdout -1.21c.
R21-b (No on 3-15c buckets): 7,285 bets, +0.04c [-0.62, +0.73], development -0.59c. Temperature markets are priced
right the day before; at 5 a day and 2% each the account falls to $98 (R21-a) and $382 (R21-b) vs $472.

Outcome of round 22 (run 00:10 UTC): R22-a fails the bar narrowly, R22-b fails. R22-a (No when Yes is 3-30c the day
before): 561 bets in 235 events, +5.38c [+1.81, +8.82], 57 lost; development +3.17c [-1.79, +7.94] on 316 (the range
touches zero: fail), holdout +8.22c [+3.07, +13.19] on 245; by year 2024 +6.3c, 2025 -0.7c, 2026 +9.7c. Fresh markets
only +6.53c, costs x2 +4.77c, one bet per event +8.12c [+3.20, +12.61]. R22-b (Yes when Yes is 70-97c): -5.19c
[-10.87, +0.08]: the Yes side of a word market is overpriced at both ends. The round-21-style account (5 a day, 2%
each, added to crowd rule + which one + cash sleeve; not pre-registered for this round): $714 / $275.5 vs $472 / $195,
worst drop -19.1% vs -18.7%. A lead, not a pass: round 23 checks it.

## Round 23 (written before running it, 00:11 UTC): is the word-market No real?

R22-a missed the development bar and its costs assume half a tick in thin markets. Checks, fixed before running:
- R23-a, costs from the tape: every fill in R22-a's markets (the dataset's quant.parquet). For each bet, the price
  takers paid for No on the fill evening (taker sells of Yes after 21:00 UTC on the decision day, volume-weighted),
  plus the fee, replaces VWAP + half a tick; where no such fill exists, VWAP + 1c. Passes if the mean stays above
  +2c with its range above zero.
- R23-b, a second decision point: the same rule decided two days before the scheduled end's date (fill that evening),
  markets not bet in R22-a only. Bar as round 1 on its own bets (development range above zero, or, if under 50
  development bets, the whole range above zero on 50+ bets).
- R23-c, the account at the measured costs: crowd rule + which one + cash sleeve + R22-a (at most 5 a day, the most
  traded first, 2% a bet, held). Passes if it beats $472 / $195 (whole / holdout) with a worst drop no more than one
  point deeper.
- Verdict: R22-a becomes a recommended sleeve only if R23-a and R23-c pass and R23-b's mean is positive; otherwise it
  stays a lead for the paper test.

Outcome of round 23 (run 00:15 UTC): the word-market No stays a lead, not a pass.
- R23-a passes: 514 of 561 bets had taker No buys that evening; takers paid 1.49c over the evening VWAP on average
  (median 1.0c, 90% under 4.1c), three times the half tick assumed. At those prices: +4.16c [+0.70, +7.67];
  development +2.31c [-2.55, +7.02], holdout +6.54c [+1.45, +11.80].
- R23-b fails: decided two days before, on markets R22-a did not bet: 94 bets, -6.48c [-17.91, +3.36].
- R23-c: $650 / $256 vs $472 / $195, worst drop -19.4% vs -18.7% over the whole period but -19.4% vs -14.1% in the
  holdout window: fails on the holdout drop. The first run printed $643 / $253 with a -32.7% drop, an artifact of
  marking each position at the evening VWAP while it cost the tape's price (6 bets were bought 5c+ under the VWAP
  when the word was said that evening, so they showed a paper gain of several times their cost for a day); marked at
  cost, as above. Both lines are in results/round23_word_check.txt.
- Verdict, as fixed before the run: R23-b's mean is negative, so betting against the word stays a lead for the paper
  test (with 2025's first half negative and the measured cost at 1.5c), not a recommended sleeve.

## Round 24 (written before running it, 00:13 UTC): "nothing ever happens" on the long tail's last day

If the word markets' Yes is overpriced because a crowd likes to bet that something will happen, the same should
show in other small, short-lived "will X happen" markets. This round looks where nothing so far has looked: markets
never in the daily top 300.
- Markets: binary Yes/No markets that are not legs of a multi-outcome event (neg_risk = 0), closed, scheduled to end
  from 2022-12-01, never in the panel; word markets, temperature, asset prices (above / below / between / price /
  up or down / a $ amount) and match markets (" vs ", "beat") left out.
- Timing, costs (fee rate 0.01) and the undecided filter exactly as rounds 21-22: decide at 21:00 UTC the day before
  the scheduled end's date, fill that evening.
- R24-a: No when Yes is 3-30c. R24-b (the mirror): Yes when Yes is 70-97c.
- Development = decided up to 2025-07-31, holdout = after. Bar as round 1. Checks: costs x2; fee rate 0.05; one bet
  per event; by price band.

Outcome of round 24 (run 00:16 UTC): R24-a fails the bar narrowly, R24-b fails; the same pattern as the word markets.
226,285 standalone markets outside the panel, 9,622 priced and undecided the day before, 2,898 with an evening fill.
R24-a (No when Yes is 3-30c): 1,058 bets in 635 events, +3.38c [+1.05, +5.71], 105 lost; development +4.07c [-1.02,
+8.48] on 159 (range below zero: fail), holdout +3.26c [+0.44, +5.95] on 899; costs x2 +2.82c; one bet per event
+1.52c [-1.46, +4.57]. R24-b (Yes when Yes is 70-97c): -2.50c [-8.07, +3.25]. Outside the top 300, the crowd
overprices "it will happen" on the last day, in word markets and elsewhere, but development samples are thin.

## Round 25 (written before running it, 00:16 UTC): is the long tail's last-day No real?

The same checks as round 23, for R24-a, then the two together.
- R25-a: R24-a at the tape's prices (taker No buys that evening, volume-weighted, plus the fee; VWAP + 1c where none).
  Passes if the mean stays above +2c with its range above zero.
- R25-b: R24-a's rule decided two days before the scheduled end's date, on markets R24-a did not bet. Bar as round
  23-b (round 1's, or the whole range above zero on 50+ bets if under 50 in development).
- R25-c: the account: crowd rule + "which one?" + cash sleeve + the last-day No in word markets and the long tail
  (R22-a and R24-a at the tape's prices, at most 5 a day together, the most traded first, 2% a bet, marked at cost
  until the payout). Passes if it beats $472 / $195 (whole / holdout) with worst drops in both windows no more than
  one point deeper.
- Verdict: the last-day No becomes a recommended sleeve only if R25-a, R25-b and R25-c all pass; otherwise it stays a
  lead for the paper test, and R25-c's account is the size of the prize if it holds.

Outcome of round 25 (run 00:20 UTC): fails; the last-day No stays a lead for the paper test.
- R25-a fails: takers paid 1.67c over the evening VWAP for No (median 0.74c); at the tape's prices R24-a makes +1.91c
  [-0.41, +4.22] (development +2.88c, holdout +1.74c).
- R25-b fails: two days before, on markets R24-a did not bet: 365 bets, +1.08c [-2.70, +5.16].
- R25-c fails: word markets and the long tail together at the tape's prices make +2.69c [+0.74, +4.70] on 1,619 bets
  (development +2.50c [-0.95, +5.82], holdout +2.77c [+0.38, +4.97]); in the account (1,134 bets at 2%, at most 5 a
  day) $661 / $275 vs $472 / $195, but the worst drop deepens to -20.2% from -18.7% (whole) and -14.1% (holdout).

## Round 26 (written before running it, 00:17 UTC): where does the last-day "it will happen" premium live?

Rounds 22 and 24 found it in small markets. Two more places, same timing and rule (decide at 21:00 UTC the day before
the scheduled end's date, fill that evening, No when Yes is 3-30c), same exclusions (word, temperature, asset-price
and match markets):
- R26-a, the most liquid markets: the panel's (daily top 300) standalone markets (not legs of a multi-outcome event,
  not match winners or spreads) on their last day before the scheduled end, the panel's own timing and costs.
- R26-b, the long tail's multi-outcome legs: markets outside the panel that are legs of a multi-outcome event
  (neg_risk = 1), as round 24 otherwise.
- Bar as round 1, per rule. Reported as a map whatever the outcome: no account test unless one passes.

Outcome of round 26 (run 00:20 UTC): both fail; the premium lives in small standalone markets only. R26-a (top 300
standalone markets on their last day): 201 bets, -4.38c [-9.86, +0.87]: in liquid markets the crowd is right on the
last day, as the fade-vs-ride study found. R26-b (the long tail's multi-outcome legs): 5,623 bets, +1.00c [+0.02,
+2.04], development +2.83c [-0.42, +5.82], holdout +0.80c: under the 1.5-1.7c that takers really pay in thin books.

## Round 27 (written before running it, 00:21 UTC): the crowd rule's bet in the long tail

Can the crowd rule's own bet (the favourite at 80-99c, a few weeks before the scheduled end) be widened to the
markets outside the daily top 300, where most markets live?
- Markets: round 24's (standalone Yes/No markets never in the panel, same exclusions).
- Each day with 8-30 days left to the scheduled end's date: the decision price as in rounds 21-25 (the VWAP before
  21:00 UTC, $100+, else the last $100+ day up to 3 days back); the favourite at 80-99c qualifies; the first
  qualifying day with a fill becomes the bet (that evening's VWAP after 21:00, $100+, else the next day's VWAP,
  $100+). Held to the end.
- Costs: the measured cost in thin books, 1.5c over the VWAP (rounds 23 and 25), plus the fee (rate 0.01) from
  2026-03-30. The half-tick version is printed for reference.
- R27-a: all such favourites. Checks: Yes and No favourites apart; by price band; one bet per event; 15-30 days left.
- Bar as round 1 at the 1.5c cost. If it passes: added to crowd rule + "which one?" + cash sleeve at 2% a bet, at
  most 5 new a day, held; passes if the account beats $472 / $195 with worst drops no more than one point deeper.

Outcome of round 27 (run 00:22 UTC): passes per bet, fails as an account, so it fails. R27-a: 6,151 bets in 3,251
events at the 1.5c cost, +0.82c [-0.13, +1.74]; development +2.99c [+1.62, +4.37] on 1,351, holdout +0.21c [-0.92,
+1.35] on 4,800 (above zero, barely). At half a tick +2.09c. Yes favourites lose 3.0c, No favourites make +1.9c
[+0.9, +2.9] (holdout +1.3c). In the account (2,776 bets at 2%, at most 5 a day, held ~22 days) $274 / $113 vs
$472 / $195: the held long-tail bets lock up the cash the crowd rule and the sleeve earn more on.

## Round 28 (written before running it, 00:23 UTC): crypto longshot levels the day before

The word markets' and the long tail's Yes is overpriced on the last day; round 9 saw a hint of the same in next-day
crypto levels (the model's No calls +8.8c, n.s., on 70 bets of 557 markets). This round takes every crypto level
market in the dataset's metadata, with a price rule and no model.
- Markets: binary Yes/No, resolved, the question names a crypto asset (bitcoin, btc, ethereum, eth, solana, sol, xrp,
  dogecoin, doge, bnb, cardano, ada, litecoin, ltc, avalanche, avax, polkadot, chainlink, link, sui, pepe, shib,
  hyperliquid, hype) and a level (above, below, reach, hit, dip, between, or a $ amount); "up or down" left out.
- Timing as rounds 21-25 (decide at 21:00 UTC the day before the scheduled end's date, fill that evening, 2-98c),
  half a tick plus the fee at the crypto rate (0.01).
- R28-a: No when Yes is 3-30c (against the move). R28-b (the mirror): Yes when Yes is 70-97c.
- Bar as round 1. Checks: at the 1.5c cost; one bet per event; by price band; markets round 9 could see (the panel's)
  left out.

## Round 29 (written before running it, 00:23 UTC): the "which one?" favourites in the sold sleeve

Account mechanics, no new bets. Today the "which one?" favourites are held like the crowd rule's (they make the cash
sleeve sell to fund them). Variant: put them in the sleeve instead (10% Yes / 5% No a bet, bought only with idle
cash, sold highest-priced first with the 97c+ positions when the crowd rule needs cash, at the engine's sale price).
Passes if it beats crowd rule + which one + cash sleeve ($472 / $389 / $195: whole, from Jan 2024, holdout) in all
three windows with no deeper worst drop.

Outcome of round 28 (run 00:23 UTC): fails. 204,317 crypto level markets, 9,914 priced with an evening fill the day
before. R28-a (No when Yes is 3-30c): 4,701 bets, +0.16c [-0.88, +1.22], development -2.21c; at the 1.5c cost
-1.15c. R28-b (Yes when Yes is 70-97c): -0.79c. Crypto levels are priced right the day before, like temperatures.

Outcome of round 29 (run 00:23 UTC): fails. "Which one?" favourites in the sold sleeve: $460.2 / $379.5 / $196.1
(worst -18.9% / -19.0% / -14.4%) vs held $471.7 / $388.8 / $195.4 (-18.7% / -18.8% / -14.1%). Keep them held.

## Round 30 (written before running it, 00:24 UTC): sizing the word-market No for a paper test (a design note)

Not a test (all of this data has been seen): how should a paper test size round 22's No bets? Round 23's account
deepened the holdout drop, plausibly from losses that come together (several words in one speech). At the tape's
prices, marked at cost, next to crowd rule + which one + cash sleeve: (i) round 23's (at most 5 a day, 2% a bet);
(ii) at most one bet per event (the most traded), 2%; (iii) one per event, 1%; (iv) one per event, 3%. Reported as
the whole / holdout accounts with their worst drops, for the paper test's design only.

Outcome of round 30 (run 00:24 UTC; a design note, not a verdict): one bet per event (the most traded) at the tape's
prices makes +6.94c [+1.99, +11.69] on 235 bets (development +4.48c [-2.53, +10.76], holdout +9.06c). In the account:
2% a bet $609.7 / $242.2 with worst drops -18.7% / -15.4% (vs $471.7 / $195.4, -18.7% / -14.1% without); 1% $539.2 /
$218.8 (-18.7% / -14.7%); 3% $678.6 / $268.2 (-18.7% / -16.2%); round 23's five a day at 2% $650.2 / $256.2 (-19.4% /
-19.4%). A paper test should take one bet per event at 1-2%.

## Round 31 (written before running it, 00:26 UTC): word markets round 22 never saw

Round 22's filter took questions with say / says / mention / mentions, so it missed the passive form: "Will "Crypto"
be said during the next episode of the All-In Podcast?" (podcasts, esports finals, streams; 2,509 markets, mostly
2026). They are a fresh sample of word markets that played no part in rounds 22-30.
- Markets: binary Yes/No, resolved, the question quotes a word ("..." or “...”) and says "said" or "mentioned",
  and does not match round 22's filter.
- Rule exactly as R22-a: decide at 21:00 UTC the day before the scheduled end's date, fill that evening, the market
  undecided (2-98c), No when Yes is 3-30c; fee rate 0.01. The mirror (Yes when Yes is 70-97c) as a check.
- Costs: the tape's prices as in R23-a (taker No buys that evening plus the fee; VWAP + 1c where none).
- Bar (almost all of it falls after Jul 2025, so no development split): 50+ bets with the whole range by event above
  zero at the tape's prices. Under 50 bets: inconclusive.

Outcome of round 31 (run 00:28 UTC): inconclusive. 2,229 such markets resolved, but they are tiny (podcasts, streams,
esports finals): only 4 qualified with $100+ traded the evening before (2 lost); the mirror had 7.

## Round 32 (written before running it, 00:32 UTC): the word-market No on data nobody has seen

The dataset ends on 2026-10-04. Polymarket's public API still has the word markets that ended since: a test on
data that played no part in anything above (and no outcome of it has been looked at).
- Markets: from the public search ("say", closed events), events whose title or questions match round 22's filter
  (say / says / mention / mentions), binary markets with a scheduled end from 2026-10-05 to 2026-12-04, resolved 1/0
  (98c/2c when closed), total volume $10k+ (the public API gives no daily volumes, so this stands in for round 22's
  $100 a day filters).
- Prices: the CLOB's price history of the Yes token (10-minute points). Decision price = the last point before
  21:00 UTC the day before the scheduled end's date; fill = the mean of the points from 21:00 to 24:00 that evening.
- Rule as R22-a: the market undecided (2-98c), No when Yes is 3-30c. Cost: 1.5c over the fill (measured in round 23)
  plus the fee (rate 0.01).
- Bar: mean above zero on 30+ bets, reported with its range by event; under 30 bets, reported as is. One bet per
  event (the most traded) as a check.

Outcome of round 32 (run 00:33 UTC): too few bets to pass, and all of them point the same way. The public search
found 1,800 word markets that ended between 2026-10-05 and 2026-12-04, all resolved; 39 had $10k+ traded, 26 had
prices on both sides of 21:00 the day before, and 7 qualified (3 events): all 7 won, +7.77c per $1 at the 1.5c cost.
A check that was not pre-registered, $1k+ traded instead of $10k+: 92 bets in 32 events, 9 lost, +9.12c [-0.39,
+16.91]; one bet per event +11.34c on 32 [-0.90, +21.36]. CLOB price points are not trade prices, so thin books may
cost more than the 1.5c assumed.

## Round 33 (written before running it, 00:34 UTC): the other thread's recycling, on this engine

PR 66 reports that selling our own positions already at 99c+ when a bet still lacks cash after the sleeve is sold
("recycling") takes its account from $487 to $578, and selling from one pool (sleeve and 99c+ winners together,
highest price first) to $592. A cross-check on this engine, as round 16 was for "which one?":
- R33-a: crowd rule + which one + cash sleeve; when a crowd-rule or "which one?" bet still lacks cash after every
  sleeve position is sold, sell held positions marked at 99c+ on our side, highest first, at the mark less 0.2c and
  the fee (never one bought that day).
- R33-b: one pool: sleeve positions and held positions at 99c+ sold together, highest price first (the sleeve at its
  usual price, the held ones at the mark less 0.2c and the fee).
- Check: the held positions sold 1c under the mark.
- Passes if it beats $472 / $389 / $195 (whole / from Jan 2024 / holdout) in all three windows with worst drops no
  more than one point deeper.

Outcome of round 33 (run 00:35 UTC): both pass; PR 66's recycling holds on this engine. Engine first (no recycling):
$471.7 / $388.8 / $195.4, as before. R33-a (recycle after the sleeve): $592.2 / $488.1 / $205.0, worst drops -18.5% /
-18.6% / -14.1%, 92 held positions recycled over the whole period. R33-b (one pool): $609.9 / $502.9 / $205.7, worst
drops -18.4% / -18.5% / -14.2%. With the held positions sold 1c under the mark: $566.9 / $467.2 / $204.1 (R33-a) and
$566.9 / $467.8 / $202.4 (R33-b).

## Round 34 (written before running it, 00:36 UTC): the recycling floor, and the whole system with the word-market No

- R34-a, robustness of round 33's one pool: the recycling floor at 98c and at 99.5c instead of 99c; the sleeve's
  stake at 5% and 20%. Passes if every variant still beats $472 / $389 / $195 with worst drops no more than one
  point deeper.
- R34-b, a design note (the word-market data has been seen): the one-pool account plus round 30's word-market No (one
  bet per event, the most traded, 2% and 1% a bet, held, at the tape's prices, marked at cost), to size a paper test.

Outcome of round 34 (run 00:36 UTC):
- R34-a passes: every variant of the one pool beats $472 / $389 / $195 with no deeper drop: floor 98c $673.5 /
  $556.2 / $206.0; floor 99.5c $558.8 / $461.0 / $204.2; sleeve 5% $569.3 / $477.6 / $200.0; sleeve 20% $648.7 /
  $519.1 / $212.6 (99c and 10% as fixed: $609.9 / $502.9 / $205.7).
- R34-b (design note): plus the word-market No, one bet per event, at the tape's prices: at 2% $843.0 / $695.0 /
  $257.9 (worst -18.4% / -18.5% / -15.4%); at 1% $715.8 / $590.2 / $231.1 (-18.4% / -18.5% / -14.7%). Only worth
  anything if the word-market lead survives a paper test.

## Round 35 (written before running it, 00:38 UTC): the other side of the word, on the fresh data

Round 22's mirror (Yes when Yes is 70-97c) lost 5.2c per $1: the crowd overprices a word it expects. Then the cheap
No on such a word is underpriced, a longshot that should pay. Testing that on round 22's data would only restate
R22-b, so this round tests it on round 32's fresh markets (ended 2026-10-05 to 2026-12-04), whose outcomes for this
rule nobody has looked at.
- Markets and prices: round 32's, with the $1k+ traded filter (the $10k filter left only 26 priced markets in all).
- Rule: the day before the scheduled end, the market undecided (2-98c), Yes at 70-97c: buy No at the evening fill
  (1 - the mean of the evening's Yes points), plus 1.5c and the fee (rate 0.01).
- Reported with its range by event, one bet per event as a check. A pass needs 30+ bets and the whole range above
  zero; otherwise reported as is.

Outcome of round 35 (run 00:40 UTC): fail. 72 bets in 29 events (of 402 priced fresh markets), lost 60, paid 19.3c:
-42.3c per $1 [-70.9, -11.1]; one bet per event -33.3c [-81.4, +25.5]. Yes paid on 83% of them against the 80.7c it
cost: on the fresh data the crowd's expected word was, if anything, under-priced. Only Yes at 70-80c broke even
(+1.4c on 35 bets, range -48 to +47); 80-90c lost 75c, 90-97c lost every bet. The edge on word markets lives only on
the No of the word the crowd doubts (Yes 3-30c), not on the No of the word it expects.

## Round 36 (written before running it, 00:44 UTC): the word-market No on another venue (Kalshi), at its real quotes

The lead from rounds 22-23 (No on a word the crowd doubts, the evening before) has only been seen on Polymarket,
priced from VWAPs plus an estimated 1.5c. Kalshi lists the same kind of market (its Mentions category: speeches,
earnings calls, broadcasts), and its public API gives every market's Yes bid and ask by the hour, so the rule can be
tested on another crowd at the price a taker really pays. The same events often trade on both venues, so the
outcomes are shared; the crowd and the prices are not.
- Markets: every settled binary market in Kalshi's 502 Mentions series (live and historical endpoints), all dates.
- Timing, as on Polymarket: an event's end = the latest close among its markets; the decision is at 21:00 UTC on
  the day before that end's UTC date, at the last hourly quote at or before it (within 6 hours). Only markets open
  by then and closing after it, in events where no market had closed by then (the event had not begun).
- Rule: the Yes mid (bid and ask) at 3-30c, a bid above zero and a spread of 10c or less: buy No at the No ask
  (1 - the Yes bid), plus Kalshi's taker fee 0.07 x p x (1 - p).
- Pass: 100+ bets and the mean per $1 above zero with its whole range by event (2,000 resamples) above zero.
  Reported with one bet per event (the most traded) and by half-year. Checks: no spread limit; 1,000+ contracts
  traded; the fee rounded up to a whole cent per contract (the worst case for small orders).

Outcome of round 36 (run 00:56 UTC): fail. One change from the plan, made before any result was seen: Kalshi's
historical endpoint (markets closed before about April 2026: 81k of the 89k) serves candles one market per request,
too slow for tonight, so the run used every market the live endpoint still serves (closed 2026-04-11 to 2026-12-04).
Of 6,019 eligible markets (327 events), 5,852 had a quote: 1,455 bets in 285 events, lost 221, paid 86.7c: -3.19c
per $1 [-5.53, -0.81]. One bet per event -7.59c [-13.2, -2.4]; no spread limit -3.17c; 1,000+ contracts -6.01c [-9.0,
-3.1]; the fee rounded up -3.80c. At the price a taker really pays on Kalshi, the doubted word's No is priced right
or a little rich: the Polymarket lead does not carry to another venue.

## Round 37 (written before running it, 00:59 UTC): is disaster insurance overpriced?

João's new ask (00:51 UTC): an edge with an elegant reason. This theory comes from finance, not from our data:
people overpay for insurance against disasters. Index puts are overpriced (the variance risk premium) and catastrophe
bonds pay several times their expected loss, because people hedge what they fear and overweight vivid, dreadful
outcomes. "Will <disaster> happen by <date>?" is a catastrophe contract, so its Yes should be overpriced by more than
other "will X happen" markets at the same price, and the seller of the insurance (the No) should earn the premium.
- Markets: every resolved Yes/No market with $10k+ traded (the dataset's metadata), minus word markets,
  temperature, asset prices and thresholds, matches (round 24's exclusions) and elections (win, winner, elect-,
  nominee, primary, seats).
- Classes by regex on the question: disaster (war, strike, attack, invade, invasion, bomb, missile, nuclear,
  recession, default, crash, collapse, shutdown, terror, coup, martial law, assassinat-, killed, die, dies, dead,
  death, pandemic, outbreak, earthquake, hurricane, famine, blockade, airstrike, troops, military action,
  hostilities, clash, escalat-); good news (ceasefire, peace, truce, treaty, deal, agreement, accord, release,
  released, freed, normaliz-, summit, talks, negotiat-); other (neither). Markets in both are dropped.
- Timing: decided 14 days before the scheduled end's date on that day's VWAP before 21:00 UTC ($100+, else the
  last $100+ day up to 3 back), filled on that evening's VWAP after 21:00 ($100+), as in rounds 21-27; half a tick
  and the fee (rate 0.01 from 2026-03-30) on the fill.
- The test: the No side's return per $1 in disaster markets minus that in "other" markets, in bands of the No
  price at the decision (5-20c, 20-50c, 50-80c, 80-90c, 90-97c, 97-99.5c), weighted by the disaster bets in each
  band; its range from 2,000 resamples of events. Both classes pay the same costs at the same price.
- The theory's predictions: (1) that difference is above zero with its range above zero, and above zero in both
  development (to 2025-07-31) and the holdout; (2) good news carries no such premium: its difference with "other"
  is not above zero with its range above zero (an attention or "something happens" bias would make it so).
- The trade it implies (R37-b): No on disaster markets when the No costs 50-97c at the decision, 14 days out. The
  usual bar: 50+ development bets, development above zero with its range above zero, holdout above zero.

## Round 38 (written before running it, 01:01 UTC): the favourite in the middle

Theory: people overweight small probabilities and underweight large ones (Kahneman and Tversky's inverse S;
Snowberg and Wolfers found such misperceived probabilities, not a love of risk, explain the favourite-longshot bias
at the racetrack), so every favourite is underpriced, not only the 80-99c ones. Arbitrage capital corrects the
mispricing where correcting it is nearly riskless (97c+: round 1's sleeve earns only +1.4c) but not where it is risky
(a 65c favourite loses a third of the time), so the gap should be widest in the middle.
- R38-a: round 1's I2 universe and window (the daily top 300, not sports, not games, 8-30 days left), with the
  favourite at 55-80c instead of 80-99c, entered and held like I2. Prediction: above zero and more per $1 than I2
  (+1.06c). The usual bar (50+ development bets, development above zero with its range above zero, holdout above
  zero).
- R38-b: the theory is universal, so the same in sports and games. Reported as is.
- For the record: the bands 55-65c and 65-80c, and the underdog at 20-45c in R38-a's universe (the theory says it
  loses).

Outcome of round 37 (run 01:02 UTC): the theory is not supported. 35,894 markets, but only 1,805 priced 14 days
before the end with an evening fill (223 disaster, 169 good news, 1,413 other). Disaster minus other: -0.82c per $1
[-11.5, +11.9] (development -5.3c, holdout +0.5c); good news minus other -7.6c [-19.7, +5.0]. R37-b (No on disasters
at 50-97c) fails: -2.71c on 146 bets. Too few bets to rule out a modest premium, but nothing points to one.

Outcome of round 38 (run 01:07 UTC): fail. R38-a (favourite at 55-80c) +0.54c per $1 [-4.1, +5.0] on 965 bets,
development -0.48c, holdout +3.31c: less than I2's +1.06c, not more. 55-65c -0.56c, 65-80c +2.62c; sports and games
+1.16c [-7.4, +9.2]; the underdog at 20-45c -5.91c (holdout -28.4c). In the liquid top 300 the middle is priced about
right: the "widest in the middle" prediction fails.

## Round 39 (written before running it, 01:02 UTC): does certainty pay rent?

Theory: Polymarket pays no interest, and a near-certain contract ties up a dollar to earn a cent or two, so the people
who could correct its price ask a return on the capital they lock up: a rent. A rent grows with the time the capital
is locked, and is zero when no time is left. Predictions for round 1's I9 bets (top 300, not sports, not games, the
favourite at 97-99.9c), by days left at entry, each entered and held like I9:
- the return per $1 is not above zero at 2-7 days (range reaching zero or below), above zero with its range above
  zero at 8-30 and at 31-90 days, and larger at 31-90 than at 8-30;
- the 31-90 bets earn at least half the 8-30 bets' return per day held.
All three must hold for the theory to stand; development and holdout reported.

Outcome of round 39 (run 01:03 UTC): the theory is not supported. 97-99.9c favourites: 2-7 days left +0.74c per $1
[+0.19, +1.34] (development +1.19c, holdout -0.15c), 8-30 days +1.43c [+1.08, +1.69], 31-90 days +1.10c [+0.26,
+1.72]. Not zero at the end over the whole period, and not larger at 31-90 days than at 8-30. Per day held: 0.07c,
0.13c and 0.08c (26%, 48% and 28% a year): a rough "rent" of that size exists, but it does not grow with the time
left, so a pure capital-cost story does not explain it.

## Round 40 (written before running it, 01:04 UTC): things take longer than planned

Theory: the planning fallacy (Kahneman and Tversky; Hofstadter's law: it always takes longer than you expect, even
when you take Hofstadter's law into account). People judge "will it be done by the deadline?" from the plan, not from
how often plans slip. So in markets on a planned delivery (a launch, a release, a bill passing, an approval, a
signing), Yes should be overpriced compared with other "will X happen" markets at the same price, and the No earns the
gap. Markets where nobody plans the outcome (accidents, prices, wars) have no such bias.
- Markets: the daily top 300's yes/no markets, not sports, not games, types Deadline and Other yes/no, 8-30 days
  left, each market's first such day (h.bets, as round 1), the No side.
- Plan markets by regex on the question: launch, release, ship, deliver, complete, finish, open, unveil, debut,
  announce, approve, approval, pass, sign, enact, confirm, IPO, list/listing, go public, available, roll out,
  introduce (with their -s/-ed forms). The rest are "other".
- The test: the No side's return per $1 in plan markets minus other markets, in bands of the No price at the
  decision (5-20c, 20-50c, 50-80c, 80-90c, 90-97c, 97-99.5c), weighted by the plan bets; range from 2,000 resamples
  of events. The theory stands if it is above zero with its range above zero, and above zero in both development
  and the holdout. Rounds 37's "good news" class shares a few words (release, deal-like signings) on other data; the
  overlap is small and this universe is different.
- The trade (R40-b): No on plan markets when the No costs 50-97c. The usual bar.

Outcome of round 40 (run 01:04 UTC): too few plan markets to tell; not supported. 1,635 No bets (116 plan): plan
minus other -2.92c per $1 [-21.9, +17.4] (development -8.9c, holdout +4.1c). R40-b (No on plan markets at 50-97c)
+6.23c on 57 bets, development -0.58c: fail. The regex also caught some non-plans ("announce bankruptcy", "release
hostages").

## Round 41 (written before running it, 01:05 UTC): who sells the lottery tickets?

Theory: the favourite-longshot bias is a lottery premium: small, casual bettors buy long shots for the thrill, and the
favourite's holder collects it. Then the premium should be largest where the casual bettors are, which is the
opposite of "inefficiency hides in obscure corners": it would explain why the edge is bigger in the most popular
markets (top 100 vs ranks 101-300) and absent in the long tail and on Kalshi's mention markets. A direct measure of
casual money is the ticket size: the average fill in dollars (the day's volume over its fill count).
- Bets: round 1's I2 (top 300, not sports, not games, favourite at 80-99c, 8-30 days left), as built there.
- Ticket size: the market's dollar volume over its fills in the 7 days before entry (daily table).
- Prediction: the bets in the smallest-ticket third earn more per $1 than those in the largest-ticket third (the
  difference above zero with its range above zero, from 2,000 resamples of events), in both development and the
  holdout; the middle third in between. The thirds' cut points are set on the development bets only.
- The trade (R41-b): I2 bets in the smallest-ticket third (development cut point). The usual bar.
- Reported for the record: the same split for I9 (97-99.9c) and for the crowd rule's own bets.

Outcome of round 41 (run 01:05 UTC): not supported. I2 by ticket size (development cut points $91 and $171):
small +1.67c, middle +0.74c, large +0.79c per $1; small minus large +0.88c [-2.5, +4.1], development -0.62c,
holdout +5.06c. R41-b fails (development +0.70c, range below zero). For the record: I9 small +1.36c / large +1.81c;
the crowd rule's own bets small +2.84c, middle +5.95c, large +2.59c. Ticket size does not sort the edge.

## Round 42 (written before running it, 01:06 UTC): the deadline effect, on data nobody has seen

Theory: deals, votes and decisions happen at the deadline (the "deadline effect" of bargaining: Roth, Murnighan and
Schoumaker found agreements pile up in the last moments). A crowd that watches nothing happen for weeks, and prices a
steady chance per day, underprices an outcome that is on track but due late. So weeks before a deadline the Yes
favourite should be underpriced more than the No favourite; this would explain why the crowd rule's Yes favourites
made +9.1c per $1 and its No favourites +2.3c. Tested on markets whose deadlines fell after the dataset ended.
- Markets: Polymarket's public search for closed events matching "by" (as round 32 did for "say"), Yes/No markets
  with "by" or "before" in the question, $100k+ traded, not matches, prices or thresholds (round 24's exclusions),
  resolved, with the scheduled end's UTC date from 2026-10-05 to 2026-12-04.
- Decision 14 days before the scheduled end's date, at the last price-history point before 21:00 UTC; fill = the
  mean of that evening's points (21:00-24:00); half a tick and the fee (rate 0.01) on the fill. The crowd's
  favourite at 80-99c (Yes when Yes is 80-99c, No when Yes is 1-20c).
- Reported as is, with ranges by event: (1) the favourite's return per $1 (the crowd rule's edge on fresh data);
  (2) Yes favourites minus No favourites (the deadline effect predicts above zero).

Outcome of round 42 (run 01:07 UTC): reported as is; it does not support the theory, and it is a warning for the crowd
rule. 13,026 deadline markets found; 199 resolved with $100k+ traded and deadlines in the window (104 events); 128
priced 14 days out. The favourite at 80-99c: 75 bets in 50 events, lost 7, paid 93.6c: -3.94c per $1 [-11.5, +2.6];
one bet per event -4.92c [-14.4, +3.1]. Only 3 were Yes favourites (+4.2c, all won); the 72 No favourites made
-4.27c. Too few Yes favourites to test the deadline effect. Over the two months after the dataset, the crowd's
favourite in big deadline markets did not pay (a proxy for the crowd rule: one entry 14 days out, $100k+ traded
instead of the daily top 100, prices from the public price history).

## Round 43 (written before running it, 01:13 UTC): nobody roots for the draw

Theory: sports bettors back the team they like; nobody is a fan of the draw. A draw has no fan money behind it, so it
should be cheap next to a team priced the same (the "draw bias" reported in European football betting). Round 6 tried
draws on the few games in the daily top 300 (inconclusive: 234 bets, range -14 to +40); this round uses every game in
the dataset's metadata and compares the draw with the teams at the same price, which no earlier round did.
- Universe: every resolved soccer event with a "Will A vs. B end in a draw?" market, its draw market and its team
  markets ("Will A win ...?"), each with $1k+ traded; decided at 21:00 UTC the day before the kickoff's UTC date (the
  end date), filled on that evening's VWAP after 21:00 ($100+), as round 6; half a tick plus a fee at rate 0.05.
- Predictions: (1) Yes on the draw earns more per $1 than Yes on a team at the same price (draw minus team in price
  bands 15-25c, 25-35c and 35-45c, weighted by the draw bets; range from 2,000 resamples of events above zero);
  (2) the draw's own return per $1 is above zero after costs. Both must hold in 2025 and in 2026 separately.

Outcome of round 43 (run 01:13 UTC): not supported. 22,125 soccer events with a draw market; filled the evening
before at 15-45c: 1,524 draws, 3,467 team bets. Draw minus team +2.62c per $1 [-8.4, +13.7] (2025 +2.0c, 2026
+4.0c); the draw itself -4.92c [-13.4, +3.9] after the 0.05 fee. The draw won 25.3% at 25.5c paid; teams at the same
prices won 30.6% at 30.8c: both priced right before costs. Polymarket's soccer bettors show no draw bias.

## Round 44 (written before running it, 01:14 UTC): the answer is already in the envelope

Theory: for awards and committee decisions, the answer exists before the announcement (votes are counted, the
envelope is sealed), and a few people know it. Informed traders trade carefully (Kyle's model), so the price leans
toward the answer but stops short of it. The day before the announcement, the favourite of a sealed outcome should be
underpriced, more than the favourite of an outcome nobody can know yet (a vote or a game still to happen).
- Universe: multi-outcome (negRisk) events whose title names a sealed outcome (Oscars, Academy Awards, Grammys,
  Emmys, Golden Globes, Nobel, Ballon d'Or, Person of the Year, Game Awards, MVP, Rookie of the Year, Cy Young,
  Heisman, Word of the Year, Year in Search, Best Picture/Actor/Actress/Director, Album/Record/Song of the Year, Tony,
  BAFTA, SAG, Critics Choice, Pulitzer, Booker, Time 100, most streamed); control: every other negRisk event, minus
  word markets, temperature, prices and thresholds, matches (round 24's exclusions). Yes/No markets, $1k+ traded.
- Decided at 21:00 UTC the day before the scheduled end's date (as rounds 21-22), the event's leader = the highest
  decision price among its priced markets; Yes on the leader when it is at 50-95c, filled that evening ($100+); half
  a tick and the fee (rate 0.01 from 2026-03-30). One bet per event.
- Predictions: (1) sealed minus control, in bands 50-70c, 70-85c and 85-95c weighted by the sealed bets, above zero
  with its range above zero (2,000 resamples of events); (2) the sealed leader's own return above zero; both above
  zero in development (to 2025-07-31) and the holdout.

Outcome of round 44 (run 01:14 UTC): not supported, too few sealed events priced the day before. Leaders at 50-95c:
69 sealed, 3,692 control. Sealed minus control +3.66c per $1 [-12.0, +17.9] (development -7.5c, holdout +18.5c);
the sealed leader +2.04c [-13.4, +16.4]. For the record, the control (every other multi-outcome event) shows the
leader the day before is priced right or a little rich: 50-70c -2.1c (won 60% at 60c), 70-85c -3.2c, 85-95c +1.0c.

For the record (descriptive, round 42's data split by price after seeing it, not a test): the fresh favourites at
97-99.9c made +1.43c per $1 on 21 bets with no loss, the sleeve's historical rate; 90-97c -3.73c (44 bets, 4 lost);
80-90c -20.7c (9 bets, 3 lost).

## Round 45 (written before running it, 01:15 UTC): the certainty rent on data nobody has seen

The one theory that survives tonight: near-certain outcomes pay a rent for the capital they lock (round 39: about
1.1-1.4c per $1 at 8-90 days, rarely a loss). This tests it on markets that ended after the dataset, with a wider net
than round 42's "by" search.
- Markets: Polymarket's gamma /markets listing of closed markets with $100k+ traded and end dates 2026-10-05 to
  2026-12-04 (fetched week by week), Yes/No, resolved, not matches, prices or thresholds (round 24's exclusions) and
  not sports by the usual words (win on, O/U, spread, game, match, vs).
- Decision 14 days before the scheduled end's date at the last price-history point before 21:00 UTC; fill = the mean
  of that evening's points; the favourite at 97-99.9c; half a tick (0.05c at these prices) and the fee (rate 0.01).
- Prediction: the return per $1 is above zero with its range (2,000 resamples of events) above zero. Reported as
  is if fewer than 30 bets.

Outcome of round 45 (run 01:18 UTC): holds. 12,987 closed $100k+ markets listed; 1,287 Yes/No, not sports or
prices, resolved, ending in the window (384 events); 510 priced 14 days out. Favourites at 97-99.9c: 94 bets in 59
events, none lost, paid 98.9c: +1.07c per $1 [+0.88, +1.28]; one bet per event +1.30c [+1.06, +1.53]; Yes favourites
+1.81c (10), No +0.98c (84). The certainty rent held on two months nobody had seen, at its historical rate. Its risk
is the rare total loss (3 in 1,190 historically), which a 94-bet sample cannot show.

## Round 46 (written before running it, 01:20 UTC): the long-shot premium on the same fresh listing

The other pillar of tonight's explanation: people overpay for long shots, so the favourite at 80-97c earns a premium
(the crowd rule's zone). Round 42 hinted it did not pay on fresh "by" markets. This checks it on round 45's wider
fresh listing (already fetched; only its 97c+ favourites have been looked at).
- Same markets, prices and costs as round 45 (half a tick of 0.5c at these prices), the favourite at 80-97c 14 days
  before the end.
- Prediction (the favourite-longshot bias): above zero. Reported with its range by event, 80-90c and 90-97c apart,
  Yes and No favourites apart.

Outcome of round 46 (run 01:21 UTC): fails. Favourites at 80-97c 14 days out: 188 bets in 130 events, lost 25,
paid 90.1c: -4.54c per $1 [-11.34, +1.58]; 80-90c -10.96c (73), 90-97c -0.46c (115); Yes favourites -3.39c (66), No
-5.16c (122); one bet per event -6.18c [-13.26, +0.36]. No long-shot premium in these two months. Looked at after the
fact (not a test): 18 of the 25 losses were elections, mostly two nights (the US midterms' Democratic wave on 3 Nov,
which flipped the South Carolina Senate seat and TN-04, and Brazil's runoff). Election wording: -6.94c on 111 bets;
everything else -1.06c [-9.51, +5.64] on 77 bets, about fair. Races decided on one night are one bet, so the event
ranges above are too narrow. TN-04's Republican lost at 96.8c, 0.2c below the cash sleeve's floor; the sleeve held 5
midterm-night bets (none lost) and 40 with election wording.

## Round 47 (written before running it, 01:33 UTC): the certainty rent on another venue (Kalshi)

If near-certain outcomes pay a rent because they lock capital up, the rent is not a Polymarket quirk: it should show
wherever traders' money is limited, including Kalshi, a regulated venue with other traders, a 1c tick and a fee.
(Kalshi pays some interest on balances, so the theory allows a smaller rent there, not none.) Round 36 is the model:
Kalshi's own hourly bid and ask, no Polymarket data at all.
- Markets: every settled event from Kalshi's public API (/events?status=settled, nested markets), categories
  Politics, Elections, World, Entertainment, Science and Technology, Companies, Health, Social, Transportation,
  Culture, Education, Business (the analogue of round 45's "not sports or prices"; Sports, Financials, Crypto,
  Commodities, Climate and Weather, Economics, Mentions and Exotics are reported apart, not part of the test).
  Binary, settled yes or no, closed 2026-04-15 to 2026-12-04, 10,000+ contracts traded.
- Decision 14 days before the close date, 21:00 UTC, at the last hourly candle in the 6 hours before it (the market
  open by then). A market that closed early is anchored on its actual close (conservative: losers are sampled just
  before their surprise).
- The favourite: buy Yes when the Yes ask is 97-99c, or No when 1 - Yes bid is 97-99c, at that ask plus the fee
  0.07p(1-p) (a check rounds it up to the cent); spread at most 10c.
- Prediction: the return per $1 is above zero with its range (2,000 resamples of events) above zero. Also reported:
  the range resampling close dates instead of events (round 46: one night is one bet), 100,000+ contracts, and the
  excluded categories one by one. Fewer than 30 bets: reported as is.

Addendum to rounds 42, 45 and 46 (01:55 UTC, after the other run's note): all three picked closed markets by their
lifetime volume ($100k+), which counts trading after the decision; an upset draws heavy trading, so the samples
over-hold upsets. In round 46's listing, the 80-97c favourites lost 10 where their prices expected 7.0 at
$100-250k lifetime, 7 vs 7.7 at $250k-1M, 8 vs 3.8 at $1M+. Rounds 42 and 46 are therefore biased against the
favourite and are no test of the long-shot premium; the other run's look-ahead-free version (markets chosen by volume
before 2026-10-04, decisions from 10-05) found the crowd rule's look-alike +4.3c [+0.8, +8.3] on 160 bets. Round 45's
+1.07c is biased the same way, against the favourite, so it stands. Round 47 uses lifetime volume too (10,000+
contracts): for a favourite it can only understate the rent.

Outcome of round 47 (run 02:24 UTC): fails. Listing by series (the full /events listing serves 15,000+ settled
markets a day; the series route covers the same markets: 8,953 series, 7 requests failed after retries) gave 4,131
markets with 10,000+ contracts (the live endpoint holds markets closed from 2026-09-28), 2,573 open at the decision,
2,272 quoted. Favourites at 97-99c at the ask + fee: 355 bets in 214 events, lost 8 (6.1 expected at the prices),
paid 98.3c: -0.67c per $1 [-2.32, +0.76]; by close date [-2.96, +0.92]; fee rounded up -1.55c; 100,000+ contracts
-1.50c (64); Yes favourites +0.84c (126), No -1.50c (229); one bet per event +0.31c. Looked at after the fact, not
tradable: at the mid + fee +0.45c [-1.19, +1.89]; the spread at the decision averaged 2.4c (median 1c, Kalshi's
tick). So on Kalshi the rent, if any, is smaller than the cost of crossing a 1c-tick spread; Polymarket quotes these
prices in 0.1c ticks. The listing ran in two parts (a time limit stopped the first at series 5,500; resumed there).
