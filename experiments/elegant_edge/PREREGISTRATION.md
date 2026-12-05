# Elegant edge: why is the crowd's favourite cheap? Three theories and the test that tells them apart

Written 2026-12-05 00:55 UTC, before any test below ran, and committed before the first run. João (00:51 UTC): find
"a really elegant edge, something that can be more easily explained with an elegant theory of why the edge works".
Research only: no orders; nothing here touches the desk, the council or their journals.

## The question

The crowd rule works: on "will X happen by <date>" markets the crowd's favourite wins more often than its price says
(PR 53, PR 66). Three theories could explain it. Each leaves a different fingerprint on one map: the price, and the
days left until the deadline.

| | Theory | One number | Fingerprint at a fixed price |
|---|---|---|---|
| T1 | **Long-shot bias.** People overpay for unlikely outcomes, so the crowd squeezes the odds toward 50/50. | β: true log-odds = market log-odds / β | the edge does not depend on days left |
| T2 | **Rent for locked cash.** A favourite ties up a lot of money for a small win, so its holders demand a return per day. | r: the favourite's expected return = r x days left | the edge grows in proportion to days left |
| T3 | **Time-decay neglect.** Every day that X does not happen, "X by the deadline" gets less likely, like an option losing time value. If the crowd marks Yes down too slowly (a lag of L days), No is cheap. | L: No's expected return = λ x L, with the daily hazard λ = -ln(1 - Yes price) / days left | the edge shrinks as days left grow (like 1 / days left); across all markets it rises with λ |

## Data and timing (the hunt engine of PR 66, unchanged)

- Markets: "Deadline" markets (the PR 53 labels: "will X happen by <date>") in the daily top 300 by 7-day volume.
  Decision at 21:00 UTC on the early VWAP, fill on the late VWAP, half-spread and fee costs (`hunt.py`). Days left
  are counted to the scheduled end, never the actual close.
- Dev: decisions before 2025-08-01. Test A: 2025-08-01 to 2026-10-04 (other rules looked at this period tonight; this
  one has not). Test B, the clean one: markets that ended 2026-10-05 to 2026-12-04, pulled fresh from Polymarket's
  public API (gamma markets, CLOB daily prices), never used by anything tonight. Test B's universe and timing are
  cruder (a regex for "by <date>" questions, $50k+ traded, decide on a day's last price and fill at the next day's
  last price plus the half-spread): it is a check of sign and size, not a second backtest.
- The map: one bet per market per days-left bucket (the first day the market sits in it): 4-7, 8-14, 15-28, 29-56,
  57-112 days. Side: No, in markets where Yes is the long shot (Yes price 2-50c), the setting all three theories
  speak to. Yes-price bands: 2-10c, 10-25c, 25-50c. 95% ranges by resampling whole events.
- Reported side by side: event markets, and price-level markets (crypto and commodity "reach / dip / hit"), because
  T3's steady daily hazard fits events better than prices.

## The test (dev only)

Within each Yes-price band, No's return per $1 by days-left bucket; pooled, the slope of the bet's return on
log(days left) with the band as a fixed effect (95% range by event).
- Slope range entirely below 0: T3. Entirely above 0: T2. Containing 0: T1.
- The winner's one number is then fitted on dev (least squares on bet returns, no intercept for T2 and T3).

## The rule that follows (fixed by the winner; no tuned windows)

- T3: buy No on a Deadline market whenever λ x L, less the trade's cost, is at least 2c per $1.
- T1: buy the side whose squeezed-back chance, sigmoid(logit(price) / β), beats its cost by at least 2c per $1.
- T2: buy the favourite whenever r x days left, less the cost, is at least 2c per $1.
- One bet per market (the first day it qualifies), 5% of the account, held to the end. The 2c margin and 5% stake are
  fixed here, not tuned.

## What would kill it

- The winning slope's sign flips in Test A or in Test B.
- The rule loses money per bet in Test B, or Test B's 95% range sits entirely below the dev estimate.

Reported either way, with the crowd rule as the baseline.

## Addendum 1: what ran so far, and one more rule (committed 2026-12-05 01:12 UTC, before it runs and before any Test B result)

What ran (dev and Test A only; Test B untouched):
- E1 (the test above): the slope of No's return on log(days left) is +2.25c per log-unit, 95% -1.77 to +6.47: it contains
  0, so T1 (long-shot bias) is the theory. Test A: -2.37c (-6.10 to +0.84), also containing 0.
- E2: the pre-registered least-squares fit of beta on bet returns ran to the edge of its grid (1.30): a few bets filled
  far from their decision price (No bought at 4-10c after a jump between the 21:00 decision and the late fill) dominate
  squared errors. Deviation: beta is fitted by maximum likelihood on the outcomes, from the decision price only (E3).
- E3: beta = 0.815 (95% 0.72 to 0.905) on dev; refitted on Test A 0.795. True log-odds = market log-odds / 0.8.
- E4, the pre-registered T1 rule: +1.0c per $1 [-2.1, +3.8] on 1,475 bets; $100 -> $141 (worst -28%) against the crowd
  rule's $310. It fails. Its No bets make +4.5c [+1.6, +7.5]; its Yes bets lose 9.2c, almost all in 2024-25 at 50-75c.
- E5 (exploratory): the squeeze is not special to "by <date>" markets. On every non-sports type, one look per market
  per days-left bucket, beta = 0.88 (0.815 to 0.95) on dev and 0.775 (0.66 to 0.865) on Test A.

One more rule, from the same one number and the Kelly criterion, with no price bands and no day windows:
- Markets: every non-sports, non-game market in the daily top 300 (the hunt engine; sports games are left out because
  their prices are tied to bookmakers' lines, and the hunt found their favourites priced right: +0.0c on 3,583 bets).
- Each day at the 21:00 UTC decision, for the favourite of every market not yet bet: its chance q =
  sigmoid(logit(price) / 0.88), its cost-loaded price pe (hunt.py's half-spread and fee), the Kelly fraction
  f = (q - pe) / (1 - pe), and a quarter of it, s = f / 4, as the stake (a share of the account). Only f > 0.
- Cash goes to the bets with the highest expected log-growth per day, [q ln(1 + s(1 - pe)/pe) + (1 - q) ln(1 - s)] / days
  left, best first, until the cash runs out. One bet per market, held to the end, filled at the late VWAP as always.
- Reported against the crowd rule ($310) and the recommended stack ($578), whole period, from Jan 2024, from Aug 2025.

Test B, checked once the fresh data are labelled (Haiku with PR 53's rubric, the same labels as dev, instead of the
regex, which catches contests such as "...win the Senate race in 2026?"; the regex's universe is reported too):
- B1: beta by maximum likelihood on every labelled non-sports market (one look per market per days-left bucket, Yes at
  2-98c), and on Deadline markets alone. T1 predicts below 1 with its range excluding 1.
- B2: the favourite's return per $1 after costs (decide on a day's last price, fill at the next day's plus the
  half-spread). T1 predicts above 0.
- B3: E1's slope on Test B. T1 predicts its range contains 0.
- B4: the pre-registered T1 rule's bets on Test B's Deadline markets (first day the 2c margin is met).
Kill: beta's range on Test B includes 1 or sits above it, or the favourite loses money per bet there.

## Addendum 2: a fourth theory, the ignorance prior (committed 2026-12-05 01:15 UTC, before it runs anywhere)

E6 ran first (after addendum 1, before this): the Kelly rule fails, $100 -> $108.5 (worst -48%), +0.1c per bet on 1,542
bets; its 50-85c bets lose. The one-number squeeze toward 50/50 does not trade.

- T4 (partition dependence; Fox and Clemen 2005): in an event with N outcomes, people start from "all equally likely",
  1/N, and adjust too little. True log-odds = logit(1/N) + (logit(price) - logit(1/N)) / beta. For N = 2 it is T1.
- Data: multi-outcome events (N >= 3 markets in the event), top 300, one look per market per days-left bucket (4-112
  days), legs at 2-98c, decision price and outcome only.
- Test: maximum likelihood of T1 (anchor 1/2) against T4 (anchor 1/N), each with its one beta, on dev, then Test A.
- The sharp split: legs priced between 1/N and 50c. T1 says they are dear, T4 says they are cheap. The return per $1 of
  buying Yes on those legs, after costs, dev and Test A (Test B too if the events' sizes can be fetched).
- T4 wins only if its likelihood beats T1's on dev and on Test A and the in-between legs' Yes return is above 0 on Test
  A; otherwise T1 stands.

## Addendum 3: rent at the top (committed 2026-12-05 01:17 UTC, before it runs)

E7 ran first: T4 loses to T1 on dev (log-likelihood -2.7) and on Test A (-9.1, 95% -21.2 to -3.0); buying Yes on legs
priced between 1/N and 50c loses (-15.2c dev, -48.6c Test A). The squeeze is toward 50/50, not toward 1/N. T1 stands.

E1 tested time only in the middle (No at 50-98c). T2, the rent for locked cash, has its natural home at the top, where
an outcome is all but settled and the only reason left for a discount is the wait.
- Data: non-sports, non-game favourites at 97-99.9c (decision price), top 300, one look per market per days-left
  bucket: 1-3, 4-7, 8-14, 15-28, 29-56, 57-112 days.
- T2 predicts the favourite's return per $1 rises with days left, close to in proportion (r x days), so the return per
  day is about flat. T1 predicts the return does not depend on days left.
- Test: slope of the return on days left (no intercept for T2's r; with an intercept for the shape), 95% by event, dev,
  then Test A; the return per day by bucket.
- T2 holds at the top if the slope's range sits above 0 on dev and on Test A.

## Addendum 4: Test B's universe looks ahead; how it is judged now (committed before the method check's numbers are seen)

Test B ran as written (E9): beta 1.30 (95% 1.12 to 1.46), favourites -6.6c per $1, the crowd rule's look-alike -9.5c on
477 bets, in every slice. By addendum 1's kill line, T1 dies. But the universe has a flaw found after the run: it
picks markets by lifetime volume ($50k+ traded), which includes trading after the decision, and a market where a long
shot comes in draws more trading. A sign: keeping only each event's most-traded market moves beta from 1.30 to 1.53.
The look-ahead-free universe (markets in the dataset's daily top 300 before Oct 4) holds only 24 non-sports markets
that end in Test B's window: too few. The CLOB daily points themselves match the dataset's traded prices (median
difference 0 on 20,862 market-days).

So the same pipeline runs on markets that ended 2026-08-05 to 2026-10-04 (the check window: same listing, $50k+, the
same filter, Haiku labels, CLOB points, next-day fills), where the dataset gives the look-ahead-free answer too.
- If the pipeline's beta on the check window is above 1 while the dataset's is below 1, the pipeline is biased, and
  Test B is read as a change against the check window: T1 dies only if Test B's beta is above the check window's (95%
  range of the difference, resampling events in each window, above 0) or its favourites lose more (range below 0).
- If the pipeline agrees with the dataset on the check window (beta below 1 there), the pipeline is sound and the
  reversal on Test B stands as measured.

## Addendum 5: a look-ahead-free fresh test (committed before it runs)

What ran after addendum 4: on the check window the pipeline gives beta 1.19 (1.03 to 1.39) and favourites -1.6c, while
the dataset's own looks at markets ending then give beta 0.81 (0.40 to 1.51, only 78 looks): the pipeline leans toward
surprises, as feared. Test B against the check window, same pipeline: beta +0.11 (-0.12 to +0.37), favourites -5.0c
(-9.9 to -0.4). By addendum 4's line T1 dies (the favourites' range sits below 0).

A cleaner universe exists after all: the dataset's daily trades give each market's volume up to its last day, so
"traded $50k+ by Oct 4" is known before any Test B decision. Test B': Test B's markets (same prices, labels, timing)
that had traded $50k+ by 2026-10-04 (312 markets), decisions from Oct 5 only; secondary floor $10k (683 markets).
The same cut on the check window: $50k+ by 2026-08-04 (229 markets), decisions from Aug 5, where the dataset's day
VWAPs give a second reading of the same market-days to validate the CLOB points.
- Checks as B1 and B2 (beta by maximum likelihood, the favourite's return per $1 after costs) and the crowd rule's
  look-alike, on Test B' and on the check window.
- Kill (addendum 1's line, now on Test B'): beta's range includes 1 or sits above it, or the favourite loses money.

## Addendum 6: where the squeeze lives (committed before it runs)

What ran after addendum 5 (E14): on Test B' ($50k+ traded by Oct 4, 312 markets, 385 looks, 73 events) beta = 0.715
(95% 0.43 to 1.06), favourites +6.0c per $1 (-5.6 to +15.7), Deadline beta 0.65 (0.40 to 0.965), the crowd rule's
look-alike +4.9c on 54 bets; at the $10k floor beta 0.94 (0.75 to 1.15), the look-alike +4.3c (+0.8 to +8.3) on 160 bets.
By addendum 5's line T1 is not confirmed on fresh data (beta's range includes 1; the sample is small), and the reversal
of addendum 4 is gone: it came from choosing markets by volume traded after the bet. The check window, same cut:
beta 0.925 / 1.02, the look-alike -2.1c / -5.6c.

Two mechanisms could keep the squeeze alive, and they disagree about busy markets:
- M1, limits to arbitrage: informed money sells long shots back toward fair until its capital runs out, so the squeeze
  survives where little money trades. Beta is closest to 1 in the busiest markets.
- M2, recreational demand: the long-shot buying comes from people who bet for fun, and they crowd into the popular
  markets, so the squeeze is strongest where the most money trades. Beta is lowest in the busiest markets.
Seen before this test: the crowd rule's return by volume rank on PR 66's engine (Deadline, favourite 80-99c, 8-30 days):
+3.2c in the top 100, +1.9c at ranks 101-200, +0.4c at 201-300, with overlapping ranges. That leans M2, so this test is
not blind to it; it is a broader statistic (every price from 2c to 98c, every non-sports type).
- Data: E5's looks (types_bets: non-sports, one look per market per days-left bucket 4-112, Yes at 2-98c, dev and Test
  A), split into three equal-count groups by the market's volume rank at the decision (rk, the previous day's top-300
  list by 7-day volume, so it is known before the decision). Secondary: three equal-count groups by the 7-day dollar
  volume (vol7), which mixes in Polymarket's growth over time.
- Beta by maximum likelihood in each group, 95% by event. The busiest group's beta minus the quietest group's, 95%
  range by resampling events (all of an event's looks together, then split by group). Pooled (dev and Test A), then
  each apart; Deadline and Multi-outcome alone as a check on the mix of types.
- Verdict on the pooled rank split: M1 if the difference's range sits above 0, M2 if it sits below 0, neither if it
  contains 0. No rule is built from it tonight.
