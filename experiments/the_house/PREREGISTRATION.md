# The House: our best finds as one strategy (pre-registration)

Written 2026-12-07 01:15 UTC and committed (f78ccd0, 01:16 UTC) before any test below runs. João (2026-12-07 01:02 UTC): "yes now test the
best things we found in a nice strategy", answering the offer to write down a version that also buys in the final
week before testing it. Research only: no orders; nothing here touches the desk, the Polymarket council or their
journals.

## The theory, in one sentence

The crowd overpays for long shots (PR 77: true log-odds = the market's log-odds / beta, beta about 0.8 to 0.88), so
the favourite is cheap. **Be the house**: sell the crowd its lottery tickets by buying the favourite. The overpayment
does not depend on the days left (PR 77, E1), so a bet in the last week earns it as well as a bet a month out, and
frees the money sooner.

## The strategy, "The House" (H)

Everything the stack found (PRs 53, 59, 64, 66, 69, 70: the crowd rule, "which one?" favourites, the cash sleeve,
recycling winners), João's standing rules (no weather; soonest-ending first), one engine, one set of plain rules:

1. **Markets.** Polymarket's daily top 100 by trailing 7-day volume (top 300 for tier 3). No sports ("Match winner",
   "Spread & total"). No weather: the question or the event's title matches `poly/config.py` WEATHER, or the market's
   area label is "Weather" and its question is not a disease count (`config.HEALTH`), as `poly.scan.weather` reads it.
2. **Buy the crowd's favourite, either side, and hold it to the end**, in three tiers:
   - **T1, "will X happen by a date"** (the crowd rule): the Haiku kinds deadline, persistence and decision (PR 53),
     favourite at 80-99c. 10% of NAV on a Yes favourite, 5% on a No one.
   - **T2, "which one?"**: a leg of a multi-outcome event (neg-risk, 3+ markets: the hunt's "Multi-outcome"),
     favourite at 90-97c. 10% Yes / 5% No.
   - **T3, the cash sleeve**: any market left by rule 1, favourite at 97-99.9c, 10% of NAV from spare cash only.
3. **When: 1 to 30 days before the scheduled end**, on the first day a market qualifies. The crowd rule's 8-day
   floor goes: the theory gives no reason for it (PR 77: it came from the search).
4. **Once per market**: a market is bet on the first day any tier qualifies it; on the same day T1 comes before T2
   before T3. (The stack let T1 and T2 both bet one market, and dropped a sleeve bet when the market became a main
   bet later, which knows the future. Both go.)
5. **Order**: each day, T1 and T2 together, soonest-ending first, then T3, soonest-ending first.
6. **Cash**: when a T1 or T2 bet lacks cash, sell from one pool (T3 positions and our own positions marked 99c or
   more), highest-priced first, 0.2c under the mark (PR 70, E34).

The crowd-model filter on T2 (skip a market PR 66's crypto volatility model disagreed with) goes too: that model
was withdrawn (PR 66).

## The baseline (B)

The same rules with the old window: **8 to 30 days** for every tier. Since days left only fall, B's bets are exactly
H's bets taken 8+ days before the end, and H adds the final-week bets (1-7 days). That one difference is the test.

Before B, the old stack ($591.7, worst drop 18%, PR 70 E34) is reproduced from its saved bets as an engine check,
then rebuilt step by step to B: plain T2 (no model filter), once per market, no weather, soonest-ending first. Each
step's effect is reported; none of them is chosen by its result.

## Data, engine, periods

- PR 66's engine (`crowd_rule_plus/hunt.py`): decide at 21:00 UTC on the early VWAP; fill on the late VWAP, else the
  next day with fills (within 3 days); half-spread 0.5c at 4-96c (else 0.05c) plus the taker fee from 2026-03-30;
  held to resolution. T1's bets come from the crowd rule's own engine (`nothing_ever_happens`, as
  `crowd_rule_plus/official_bets.py` builds them) with the window (1, 30) and (8, 30).
- The $100 account of PR 70 E34 (one pool), with the order of rule 5 and per-tier stakes.
- Periods: whole (fills to 2026-10-04, marks to 2026-12-04); before Aug 2025 (bets decided before 2025-08-01, the
  account marked to that day); from Aug 2025 (a fresh $100 on 2025-08-01).

## The bar, decided now

H replaces B only if all four hold:

1. **More money at the same risk, in both halves.** Every stake of H times k, k in 1.0, 0.9, 0.8, 0.7, 0.6, 0.5;
   k* = the largest k whose whole-period worst drop (rounded to the whole percent) is no deeper than B's. H at k*
   must end above B before Aug 2025 and from Aug 2025. No such k: H fails.
2. **The final-week bets make money on their own**: H's bets taken 1-7 days before the end make money per $1
   (after costs) before Aug 2025 and from Aug 2025.
3. **Not luck**: in 120 resamples of whole events (seed 11, paired, as PR 66 E28c), H at k* ends above B in at least
   72.
4. **Fresh markets agree, or at least do not object**: markets that ended 2026-10-05 to 2026-12-04, never in the
   dataset's outcomes, chosen look-ahead-free (traded $10k+ before 2026-10-05 in the dataset's own trades), decisions
   from 2026-10-05 on the CLOB daily points, next-day fills plus the same costs (PR 77 E14's method). The final-week
   look-alike (the three tiers' favourites, the first look per market 1-7 days before the end, once per market, no
   weather) must not have a 95% range (by event) wholly below zero.

If any fails, B stays the recommendation, and the verdict says which part failed.

**Prediction from the theory**: H wins at matched risk (the same edge, turned over faster). **Against it**: PR 66
E30 tried a final week of its own (Deadline and Other yes/no, 80-97c, 1-7 days): +2.4c per $1 before Aug 2025 and
+1.1c after, under the crowd rule's +3.7c, and at full stakes it took the worst drop from 18% to 25%; the other
hunt thread found its sleeve "breaks under 7 days left".

## Reported, not deciding

- Costs doubled (spread, fee, sales 0.4c under the mark), H at k* vs B.
- Each year's entries alone; per-tier bets, per $1 and losses, final week vs 8-30 days.
- The final week for T1 and T2 only (T3 keeps 8-30 days), the other thread's warning.
- João's 90-95c question: "tails only" (T1 from 90c instead of 80c), in both windows.
- What João's rules cost or add: B with weather kept; B in the old same-day order.
- The crowd rule alone, for scale. Daily-return Sharpe (annualised) and money per point of worst drop.
- How busy the money is: bets a month, days held, the average share of NAV invested.

## What this cannot settle

- Every backtest sample here has been looked at before: the stack's parts were chosen before Aug 2025 and checked
  after; the 90-95c split was seen in all three samples. Only a forward paper run is out of sample.
- The fresh check is small (two months) and its source pulled markets with $50k+ traded over their whole life; at
  the $10k pre-cut floor that leftover filter favours upsets (they draw volume), so it works against favourites.
  The $50k+ pre-cut universe, clean of it, is reported beside.
