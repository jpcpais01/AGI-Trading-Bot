# The House: our best finds as one strategy

João (2026-12-07 01:02 UTC): "yes now test the best things we found in a nice strategy", answering the offer to write
down a version that also buys in the final week before testing it. The strategy, the one change under test and the
bar were committed first (`PREREGISTRATION.md`, f78ccd0, 01:16 UTC). Research only: no orders; nothing here touches
the desk, the Polymarket council or their journals.

## The answer

**The House is the stack we found, written as one set of plain rules with João's two standing rules. It buys the
crowd's favourite 8 to 30 days before the end: $100 became $614 from Jan 2023 to Dec 2026, worst drop 18%** (before
Aug 2025 $298, worst drop 18%; from Aug 2025 a fresh $100 became $205, worst drop 14%). The crowd rule alone made $308
(worst drop 19%) on the same engine.

**Buying in the final week as well fails the bar** (three of its four parts):

- At full stakes it ends higher ($665) but its worst drop doubles to 36%. Cut to the same risk (every stake halved:
  worst drop 16%), it makes less in both halves: $279 vs $298 before Aug 2025, $140 vs $205 after.
- Its extra bets (971 of them, 1 to 7 days before the end) made +1.0¢ per $1 (95% -0.4 to +2.9), +1.6¢ before Aug 2025
  and -0.3¢ after, against +2.3¢ for The House's bets.
- In 120 luck resamples it came out ahead 18 times (the bar was 72).
- Only the fresh markets did not object: final-week favourites made +2.6¢ there (95% -0.2 to +4.8).

**The theory's own prediction failed, and the reason is instructive** (a look after the test, not a tested claim):
the long-shot bias does not depend on the days left, but a favourite that sits in a market for weeks is already bought
8-30 days out. So the final week only adds latecomers: short-lived markets, markets whose volume just arrived, and
markets whose price or rank just moved into range. The last group made nothing (-1.1¢ per $1 on 261 bets), the
others less than The House's bets. The fresh check took every market's first look in its final week: 231 of its 242
bets (on markets observable 8-30 days out) were favourites that had also qualified 8-30 days out, which The House
already owns by then. Its 11 latecomers made +0.2¢ per $1, too few to say anything.

**João's two rules**: soonest-ending first added $24 ($590 to $614, all of it before Aug 2025); skipping weather
markets cost $2 (14 bets).

**João's 90-95¢ question, inside The House**: per bet, favourites at 80-90¢ made +5.0¢ per $1 (247 bets) and at
90-95¢ also +5.0¢ (190), then +2.2¢ at 95-97¢ and +1.3¢ at 97-99.9¢. Buying the crowd rule's tier only from 90¢
("tails only") ended at $352 with a 12% worst drop: less money, and less money per point of worst drop (21.9 against
28.1). Keep the 80¢ floor.

The chart is not in git: it is in the project files as `the-house/the-house.png`, built from `chart_house.json` with
`chart_house.html` by `chart_house.py`.

## The House, in plain rules

The theory: **the crowd overpays for long shots** (PR 77: true log-odds are the market's divided by about 0.85), so
the favourite is cheap. Be the house: sell the crowd its lottery tickets by buying the favourite.

1. **Markets**: Polymarket's daily top 100 by 7-day volume (top 300 for tier 3). No sports. No weather
   (`poly/config.py` WEATHER, as `poly.scan.weather` reads it).
2. **Buy the crowd's favourite, either side, and hold it to the end**, in three tiers:
   - **Tier 1, "will X happen by a date"** (the crowd rule): favourite at 80-99¢. 10% of NAV on a Yes favourite, 5%
     on a No one.
   - **Tier 2, "which one?"**: a leg of an event with 3+ outcomes, favourite at 90-97¢. 10% Yes / 5% No.
   - **Tier 3, the cash sleeve**: any market left by rule 1, favourite at 97-99.9¢, 10% of NAV from spare cash only.
3. **When**: 8 to 30 days before the scheduled end, on the first day a market qualifies; once per market (tier 1
   before 2 before 3 on the same day).
4. **Order**: each day tiers 1-2 first, soonest-ending first, then tier 3, soonest-ending first.
5. **Cash**: when a tier 1-2 bet lacks cash, sell tier 3 positions and our own positions at 99¢+, highest first.

It placed 1,535 bets (about 35 a month, held 19 days on average), kept about 69% of NAV invested, and sold 326
positions to fund new bets (96 of them our own 99¢+ winners).

## The bar

| Part (decided before the test) | Final week (H) vs The House (B) | |
|---|---|---|
| 1. More money at the same risk, both halves | stakes x0.5 (worst drop 16% vs 18%): $279 vs $298 before Aug 2025, $140 vs $205 after | **fails** |
| 2. The final-week bets make money in both halves | +1.6¢ before Aug 2025, -0.3¢ after | **fails** |
| 3. Ahead in 72+ of 120 luck resamples | 18 of 120 (median H / B 0.74) | **fails** |
| 4. Fresh final-week favourites' 95% range not wholly below 0 | +2.6¢ (-0.2 to +4.8), 254 bets, $10k+ traded before Oct 5 | passes |

## Everything measured (`results/house.txt`, `results/luck.txt`, `results/fresh.txt`)

**From the old stack to The House, one rule at a time** (none chosen by its result):

| Step | Whole (worst drop) | Before Aug 2025 | From Aug 2025 |
|---|---|---|---|
| Old stack, its saved bets (PR 70 E34: $591.7, reproduced exactly) | $591.7 (18%) | $278.5 | $210.8 |
| Tier 2 without the withdrawn crypto model's filter | $592.4 (18%) | $277.2 | $211.9 |
| Once per market, no look-ahead (the old sleeve was dropped when a market later became a main bet) | $591.3 (18%) | $286.6 | $204.7 |
| No weather | $590.1 (18%) | $286.0 | $204.7 |
| Soonest-ending first = **The House** | **$613.9 (18%)** | **$297.6** | **$204.7 (14%)** |

**Both versions** (Sharpe of daily returns, annualised; gain per point of worst drop = % gained / % worst drop):

| | Whole | Before Aug 2025 | From Aug 2025 | Sharpe | Gain per point of drop | Bets | Held |
|---|---|---|---|---|---|---|---|
| The House (8-30 days) | $614 (18%) | $298 (18%) | $205 (14%) | 2.34 | 28.1 | 1,535 | 19.3 d |
| + final week, same stakes | $665 (36%) | $430 (36%) | $153 (33%) | 1.22 | 15.8 | 2,506 | 13.3 d |
| + final week, stakes x0.5 | $393 (16%) | $279 (14%) | $140 (16%) | 1.57 | 18.6 | 2,506 | 13.3 d |
| The House, stakes x0.5 (reference) | $326 (9%) | $206 (9%) | $158 (7%) | 2.74 | 24.9 | 1,535 | 19.3 d |
| The crowd rule alone | $308 (19%) | $188 (19%) | $163 (15%) | 1.63 | 10.7 | 567 | 20 d |

The final week's stakes grid (whole period): x1.0 $665 (36%), x0.9 $657 (31%), x0.8 $608 (27%), x0.7 $543 (24%),
x0.6 $451 (19%), x0.5 $393 (16%).

**Per bet, after costs** (95% range resampling whole events; "lost" against what the prices implied):

| Bets | Count | Per $1 | Lost (prices said) |
|---|---|---|---|
| The House, tier 1 | 476 | +4.0¢ (+1.4 to +6.3) | 29 (49.9) |
| The House, tier 2 | 109 | +5.2¢ (+3.1 to +6.6) | 1 (7.2) |
| The House, tier 3 | 950 | +1.2¢ (+0.8 to +1.5) | 2 (13.9) |
| Final week, tier 1 | 208 | +3.3¢ (-2.7 to +11.4) | 14 (18.6) |
| Final week, tier 2 | 66 | -0.9¢ (-8.6 to +5.1) | 4 (4.5) |
| Final week, tier 3 | 697 | +0.5¢ (-0.1 to +1.0) | 4 (9.9) |

By days left (the final-week version's bets): 1-3 days +0.6¢ (602 bets), 4-7 days +1.7¢ (369), 8-14 days +3.5¢ (411),
15-30 days +1.9¢ (1,124). The House's favourites were upset 32 times where the prices implied 71: the long-shot bias
at work. The final week's were upset 22 times where the prices implied 33.

**Robustness of The House**:
- Costs doubled (spread, fee, sales 0.4¢ under the mark): $492 (19%); from Aug 2025 $191 (14%).
- Each year's entries alone ($100 on 1 January): 2023 $118 (13%), 2024 $161 (18%), 2025 $269 (9%), 2026 $121 (14%).
- Luck (120 resamples of whole events): 5% $260, median $484, 95% $970. **The median resample's worst drop was 31%,
  not 18%**: plan for drops like that.
- Fresh markets (ended Oct 5 to Dec 4 2026, never in the dataset's outcomes), 8-30 days out: +1.0¢ per $1 (-2.8 to
  +4.6) on 276 bets that had traded $10k+ before Oct 5; +5.2¢ (+2.3 to +8.2) on 101 bets at $50k+.

**Reported, not deciding**: the final week for tiers 1-2 only (tier 3 keeps 8-30 days) $742 (33%), before Aug 2025
$410, after $180; tails only (tier 1 from 90¢) $352 (12%) at 8-30 days, $334 (23%) at 1-30; The House with weather
kept $616; in the old same-day order $590.

## Why the final week adds the wrong bets (`why_final_week.py`, exploratory, after the results)

| H's final-week bets, by why they only qualified then | Bets | Per $1 |
|---|---|---|
| In view earlier; the price or the volume rank moved into range late | 261 | -1.1¢ (-4.4 to +2.1) |
| Joined the top 300 only in its last week | 415 | +2.3¢ (-0.2 to +6.5); after Aug 2025 -0.5¢ |
| Short-lived (listed within 8 days of its end) | 295 | +1.0¢ (-0.2 to +2.0), mostly 97¢+ sleeve bets |

On the fresh markets (`fresh.py`, the exploratory block), the final-week favourites that had also qualified 8-30 days
out made +2.6¢ per $1 (231 bets, $10k+ before Oct 5) and +3.9¢ (79 bets, $50k+); the latecomers were too few (11 and
3). A favourite the crowd has held for weeks carries the long-shot premium; a favourite that just arrived is news being
priced in, where the crowd is not yet overpaying for the other side. A forward test could check it: buy only final-week
favourites that were already favourites (in range) a week earlier.

## Selling a held bet early (`sell98.py`, `combo99.py`, `edge_gone.py`, João, 2026-12-08)

Each written before its run, on The House's engine; the live-like list is the 80-95¢ main bets (no sleeve).

- **98¢+ bets** (`sell98.py`, `combo99.py`; sales at the mark less 0.2¢): selling them only to fund a new bet made
  $355 against $336 holding (The House: $640 against $538), the live rule since PR 94. Always selling at 98¢ made
  $290; adding a sale at 99¢ to the 98¢ rule $313 (at 99.5¢ $336).
- **When the market catches up with our number** (`edge_gone.py`; sales at the mark less half a spread, 0.5¢, 0.2¢
  from 96¢). The council's own numbers can't be replayed (an AI has read how these markets ended), so our number is
  the buy price + E points. Live-like bets that rose 3 points were then priced 93.7¢ on average and won 97.6%:
  holding paid +3.9¢ a share (95% +2.3 to +5.4; +4.1¢ before Aug 2025, +3.4¢ after). Up 5 points, +2.7¢ (+0.8 to
  +4.1); up 8 to 15 points, +1.4 to +1.7¢, the intervals reaching zero. Selling on the first mark at buy + E ended at
  $135 (E 3), $196, $271, $296 and $332 (E 15) against $355 holding, behind in both halves but for E 8-10 from Aug
  2025 (level, $141). The long-shot bias does not stop at our number, and our number is half the market's. Hence
  `SELL_GAP` (poly/config.py): a held bet is sold only when a fresh look puts the market 4+ points over our number.

## What this cannot settle

- Every sample here was looked at before: the stack's parts were chosen before Aug 2025 and checked after; the
  90-95¢ split was seen in all three samples. Only a forward paper run is out of sample.
- The fresh check is two months, markets fetched with $50k+ lifetime volume (at the $10k pre-cut floor that leftover
  filter favours upsets, so it works against favourites), with no volume rank (the pre-cut floor stands in for it).
- 1 of The House's 1,535 bets was still open at the end (marked to market).

## Files

| File | What it does |
|---|---|
| `PREREGISTRATION.md` | the strategy, the baseline, the bar, committed before any test |
| `t1_bets.py` | tier 1 (the crowd rule) on its own engine, 8-30 and 1-30 days, 80¢ and 90¢ floors; the 8-30, 80¢ set equals the official 567 bets |
| `house.py` | the engine check, the rebuild to The House, bar parts 1-2, the reported checks; writes the bets and curves |
| `luck.py` | bar part 3: 120 resamples of whole events, paired |
| `fresh.py` | bar part 4: the fresh look-ahead-free markets (PR 77's Test B download, E14's method) |
| `why_final_week.py` | exploratory: why the final-week bets earn less |
| `sell98.py`, `combo99.py` | selling 98¢+ and 99¢+ bets: always, or only to fund a new bet |
| `edge_gone.py` | holding against selling once the market reaches our number |
| `chart_house.py`, `chart_house.html`, `chart_house.json` | the chart |
| `results/` | every script's output |

Inputs are not in git; they are in the project files under `the-house/inputs/`: `hunt/` (PR 66's `cands300.parquet`
and `e15_variants.pkl`), `house/` (the tier 1 bets and house.py's outputs), `fresh_dl/` and `fresh_ev/` (PR 77's fresh
download). The crowd rule's work dir for `t1_bets.py` is `official_bets.py`'s (symlinks into `poly-history/`). Run order:
`t1_bets.py WORKDIR HOUSEDIR`, `house.py HUNTDIR HOUSEDIR`, `luck.py HOUSEDIR`, `fresh.py FRESHDIR FRESHEVDIR`,
`why_final_week.py HUNTDIR HOUSEDIR`, `chart_house.py HOUSEDIR OUT.png`. `house.py` and `fresh.py` were re-run from the
project-file copies and reproduce `results/` exactly.
