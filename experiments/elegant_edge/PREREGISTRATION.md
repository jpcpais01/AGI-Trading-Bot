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
