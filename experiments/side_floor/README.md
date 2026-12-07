# Only buy a side rated 75%+? The history check (2026-12-06)

João (2026-12-06): bet only "on ones where have big probabilities like 60% and up but we think its even more ...
maybe even 75% and up", and only in markets that end within 1.5 months, looking at the soonest-ending first. Those
three rules are now in code (`poly/config.py` `MIN_SIDE_PROB`, `DAYS_BAND`; `poly/book.py` `plan`). This folder is the
history check behind them.

## What can be tested, and what cannot

The rule is about **our** number: buy a side only when the council's blend rates it 75% or more. That number cannot
be backtested honestly. The models already know how past markets ended, so a council "forecast" of a 2025 market is
hindsight, and our live forecasts are too young to score: few have settled yet. So the crowd's price stands in
for our number, and the question becomes narrower: **on past markets like the council's, what did $1 on a side at
each price earn after costs?** That is the ground a forecaster with no skill stands on in each zone. The council's
skill, if it has any, comes on top of it or has to overcome it. Whether it does is judged forward: `python -m poly
score` now reports our calls and bets by how sure we were (under 60%, 60-75%, 75-90%, 90%+), ours against the crowd.

## Method

`zone_check.py`, on the hunt engine of `experiments/crowd_rule_plus/hunt.py`, unchanged:

- Universe: the daily top 300 markets by 7-day volume, ranked on volume through the day **before** the decision
  (never lifetime volume: upsets draw volume, so lifetime volume over-holds them). 2022 to Oct 2026.
- Council-like: no sports, no weather, no market that follows a price; 1-60 days to the scheduled end; Yes 5-95c.
- One decision day per market, drawn at random, and **both sides** of it, so every zone is seen from both ends of the
  same ~1,870 markets (~1,275 events). Three draws (seeds 7, 11, 23).
- Decide at 21:00 UTC on that day's fills, fill at the evening's late average price, pay half the spread plus the
  taker fee, hold to resolution. Confidence ranges resample whole events.

Run: `python experiments/side_floor/zone_check.py` (about 3 minutes; writes `results.json`).

## Results (cents per $1 after costs; the range over the three draws)

| The side's price | Bets a draw | Per $1 | Won minus price | Lost |
| --- | --- | --- | --- | --- |
| 5-25c | ~1,200 | -35 to -46c | -2.6 to -3.9 pts | 91-92% |
| 25-50c | ~670 | -5 to +3c | -1.0 to +0.6 | 62-63% |
| 50-60c | ~250 | -7 to 0c | -0.8 to +1.7 | 43-45% |
| 60-75c | ~420 | -5 to -2c | -1.5 to +0.5 | 32-33% |
| 75-85c | ~340 | -0.5 to +3.8c | +0.6 to +3.7 | 16-19% |
| 85-90c | ~270 | +0.2 to +4.5c | +2.2 to +4.5 | 8-10% |
| 90-95c | ~590 | +2.8 to +3.0c | +3.6 to +3.9 | 3% |
| **Every side** | ~3,740 | **-12 to -14c** | 0 | 50% |
| **Under 75c** | ~2,540 | **-19 to -22c** | -1.3 to -1.9 | 69-70% |
| **75c+ (the floor)** | ~1,200 | **+2.3 to +2.8c** | +2.6 to +3.8 | 8-9% |
| **75c+, 45 days or less** | ~1,070 | **+2.2 to +3.3c** | +2.4 to +4.2 | 8-9% |

By days to the end, for sides at 75c+: 1-7 days +3.8 to +4.4c in about 5 days (22-26c a month on the money locked),
8-21 days +0.2 to +2.6c, 22-45 days +0.2 to +4.4c, 46-60 days -1.1 to +3.0c over about 44 days. Sides under 75c lost
in every band. By period, sides at 75c+ made +1.1 to +2.4c before Aug 2025 and +3.6 to +6.0c after; sides under 75c
lost 16-18c before and 28-34c after.

## What it says

- **Where a no-skill bettor stands is very different on the two sides of 75c.** Above it, the long-shot bias works
  for the buyer: favourites won 2.6-3.8 points more often than their price, enough to pay the costs and leave about
  +2.5c per $1. Below it, the same bias and the costs work against the buyer: every $1 lost 19-22c. A council that is
  wrong as often as the crowd is loses money under 75% and makes a little above it; to win under 75% it must beat the
  crowd by enough to overcome both the costs and the crowd's habit of overpricing long shots.
- **Part of the loss on cheap sides is cost, not only mispricing.** Half a spread plus a fee is a much bigger share of
  a 10c price than of a 90c one, so $1 on long shots pays several times the costs of $1 on favourites.
- **The 45-day limit and the soonest-first order cost nothing here and help the turnover.** The last week before the
  end was the fastest money; 46-60 days was the weakest band.
- **The edge above 75c is modest and noisy.** In one draw of three the 95% range of the 75c+ group touches zero (-0.3
  to +5.0c). It is a base rate to stand on, not a strategy by itself. The council still needs its own 4-point edge
  after costs on every bet (`MIN_EDGE`).

## Caveats

- The crowd's price is not our number. The floor applies to the council's blend, which moves only part of the way
  from the market to the council's own estimate. A council that rates a 60c side at 86% gets a blend of 75%; this
  check cannot say whether such calls are right. `poly score`'s bands will.
- Markets picked by volume before the decision, as the council would see them; the council's own picks are not a
  random sample of these.
- When the rule was set, 13 of the 19 live bets (about $50 of $94) were sides our blend rated under 75%, 12 of them
  under 60%. They are not sold because of the rule: each is reviewed as usual and settles or is sold on its own merits;
  an add obeys the floor.
