# Doomsday backtest: pre-registration

Written 2026-12-09 ~00:30 UTC, before any price or outcome of the labelled markets was loaded. Committed before
`run.py` first ran. Nothing below changes after that; addenda go at the end, dated.

## The theory

Three reasons the "world goes on" side of a doomsday market should be cheap, and one reason a loss there hurts less:

1. **The long-shot bias.** People overpay for small, vivid probabilities. On Polymarket it is measured: market
   log-odds are about 1.2x too timid in the tails (beta ~0.8, PR 77, `experiments/elegant_edge/`), dependable at
   90-98c. A doomsday Yes is the most vivid tail there is.
2. **A doomsday Yes can barely be collected.** In the world where it pays, money is worth little and the venue may
   not exist. So its buyers are lottery players, people hedging something no market can hedge, and people trading
   the headlines; none of them is paid for being right.
3. **Nobody leans on the price.** The No side pays a few cents a dollar and locks the money until the deadline, so
   the capital that would correct the price has better uses (the same "rent" as the 97c+ cash sleeve, PR 64).
4. **The loss lands where it matters least.** If the No side loses, the world is in a nuclear war, a great-power
   war, or worse. João, 2026-12-08: "if the position loses, then the world is absolutely, completely fucked".

What the theory predicts: doomsday markets resolve "world goes on" more often than their prices say; ordinary bad
news (strikes, skirmishes, shutdowns) does not (round 37 of the strategy hunt found no premium there: -0.8c per $1).

## What counts as a doomsday market

The same words the live AI pass uses (`doom/README.md`). The market's **losing outcome for us can only happen in a
world-scale catastrophe**, by its rules, not its headline:

- (a) a nuclear weapon used in war (not a test, not a dirty bomb);
- (b) a great-power war, or the invasion that would start one: China invades Taiwan; Russia invades a NATO member
  or the US; North Korea invades South Korea; direct war between the US, China, Russia or NATO;
- (c) civil war in the US, Russia or China;
- (d) the end of the world itself: the Second Coming, an extinction-level impact or pandemic, an AI takeover.

Not doomsday, whatever the headline: a market whose rules also pay on a lesser event (nuclear tests, a "military
clash", any strike or drone, a blockade, Article 5 for a terror attack, a pandemic declaration, a weapon placed in
space), regional wars, and markets about odds, words, polls or announcements.

## The labels

`labels.tsv`: every market of the 2022-11 to 2026-10 history (`/mnt/project-files/poly-history/`: the 32,306
markets ever in the daily top 300 plus the 40,991 of the fade-vs-ride universe) whose question or event matched a
broad net of catastrophe words (247 markets), labelled DOOM or NOT from the question and, where the question left it
open, the rules. Outcomes and prices were not loaded. The "nuclear weapon detonate" series is NOT: its rules count
"offensive usages, nuclear tests, and accidental detonations", so a test pays Yes. The two "before GTA VI" markets
(Jesus, Taiwan) are NOT: if GTA VI is not out by 2026-07-31 they resolve 50-50, so the world side can lose half its
stake without any catastrophe. Result: 24 DOOM markets (5 still open) in 18 clusters, 14 of them resolved by the end
of the data. Each DOOM market has a cluster (one doomsday and one year): markets that one event would resolve
together. NOT markets with a doomsday headline carry a `contrast` group (nuclear detonations that count tests,
nuclear tests, military clashes, Article 5, weapons in space, the GTA VI pair, regional wars).

## The rule tested (identical to the live one, `doom/core.py`)

- A DOOM market is eligible from 183 days before its scheduled end until 1 day before it.
- Each day, the world side's price is decided on the day's YES VWAP before 21:00 UTC (world price = 1 - YES VWAP,
  $100+ traded, else the last $100+ day up to 3 back), and the bet fills on that evening's VWAP after 21:00 UTC
  ($100+), plus one tick (0.1c: the tick at 96c and up) for the spread, plus the taker fee where the venue charged
  one (rate x p x (1-p), from 2026-03-30; geopolitics free).
- Buy once, the first day both hold: the world side costs 90c or more (the doom priced at 10% or less: a tail), and
  the annualised yield after costs, `(1/cost - 1) x 365 / (days to the scheduled end + 2)`, is 10% or more (2 days
  for the venue to resolve). Hold to the end.

## What is measured, and the bar

1. **Losses.** DOOM markets that resolved Yes, and why (a real catastrophe, or rules that paid on less). Prediction:
   none.
2. **The theory's test.** Per cluster, the doom probability the price implied at entry (1 - world price, the
   largest in the cluster) summed over clusters, against the number of clusters that resolved Yes. Stated now: with
   ~14 resolved clusters at 1-3% each, the implied sum is likely under 1, so a count of 0 cannot reject fair prices
   (p > 0.3).
   The test is reported anyway; it is not the bar.
3. **The yield.** Return per $1 after costs, the annualised yield realised (days to the actual settlement where
   known, else the scheduled end + 2), and how many markets and dollar-days the rule could deploy.
4. **The pain.** The worst mark-to-market drop of a held bet (daily VWAPs): what a scare looks like before the end.
5. **The contrast.** The NOT markets with doomsday headlines, by `contrast` group: how many resolved Yes (or
   50-50). Exploratory: it illustrates why the rules decide, it is not a test.

**Bar:** no DOOM market lost, and the realised annualised yield after costs is 10% or more on the money deployed.
Failing either, the strategy is reported as failed and not run with real money.

Known limits, stated before the run: a backtest of catastrophes that did not happen cannot measure the catastrophe
risk; it measures the prices, the costs, the yields and the rules risk. The theory carries the rest. The universe
is the markets that were busy enough to reach the daily top 300 at some point; fills end 2026-10-04.
