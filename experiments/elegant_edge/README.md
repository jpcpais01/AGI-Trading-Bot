# Elegant edge: why is the crowd's favourite cheap?

João (2026-12-05, 00:51 UTC): find "a really elegant edge, something that can be more easily explained with an elegant
theory of why the edge works, than simply saying it is overfitting", and "do you think our current one has a nice
explanation behind?" Run overnight as a friendly battle with the other hunt thread (`experiments/strategy_hunt/`).
Every theory and its test were written into `PREREGISTRATION.md` (six addenda) and committed before they ran;
exploratory checks are labelled as such. Research only: no orders; nothing here touches the desk, the Polymarket
council or their journals.

## The answer

**No new edge. One elegant theory survives every test, and it is the reason the edges we already have work: the
crowd overpays for long shots** (the favourite-longshot bias, known on racetracks since the 1940s). In one number,
the true log-odds are the market's divided by beta, with beta about 0.8 to 0.88: the crowd's odds are 12-20% too
timid, so favourites are cheap and long shots dear.

- **Where it is dependable: the tails.** Favourites at 90-98c won 2.2 to 2.7 points more often than their price in
  all three samples (before Aug 2025, Aug 2025 to Oct 2026, and markets that ended Oct 5 to Dec 4 2026, never seen
  before). Seen from the other side, a long shot priced about 7c came true about 4% of the time and one priced about
  3c 1 to 2% of the time: roughly half as often as priced. From 50c to 90c prices were about right on average, and
  the three samples disagree.
- **It explains the whole stack.** The crowd rule (favourites at 80-99c), the cash sleeve (97-99.9c), "which one?"
  favourites (the leading outcome of a multi-outcome event: +7.7c per $1 before Aug 2025, +10.1c after) and recycling
  99c winners all sell overpriced long shots.
- **It explains the crowd rule's price band, without fitting it.** Under the squeeze, a favourite's edge per $1 is
  largest at 70-85c, but its edge per unit of risk (the edge divided by the bet's own coin-flip noise, which decides how
  fast a book of such bets can grow) rises to a plateau at 85-98c and falls past 99c (`why_band.py`). The crowd rule's
  80-99c sits on that plateau.
- **Three rival theories fail their own tests**: rent for locked cash, time-decay neglect, and anchoring on 1/N.
- **Rules built from the theory alone lose to the crowd rule**: $100 -> $141 and $108, against $310. The squeeze is
  real but small next to the noise of a single mid-priced bet, so a rule that trades it everywhere loses to one that
  trades it where it is strong.
- **A trap caught on the way**: picking fresh markets by how much they traded over their life looks ahead (upsets
  draw volume) and faked a reversal of the whole theory. Picking them by volume traded before the bet removed it.

### What it means for the crowd rule and the paper run

- Keep the crowd rule as it is: nothing tonight argues for a change, and the theory says why it works.
- In the paper run, track its 80-90c and 90-99c bets apart. The tails held in every sample; 80-90c favourites were
  about fair in all three (+0.8, +0.6 and -2.0 points). This split was seen after the fact, so it is a thing to watch,
  not a rule change.
- The rule's flat first half of 2026 (+0.35c per $1 on 77 bets) has a precedent (2024 H1: -0.03c on 93 bets), and the
  broader favourite map stayed positive in every 2026 quarter (+2.2c, +5.0c, +9.9c, beta 0.95, 0.89, 0.77).
- The other thread's "rent for locked capital" at 97-99.9c is better read as the same long-shot bias: the return there
  does not grow with the days the cash is locked (E8 here, round 39 there), which a rent would. The sleeve stays; its
  reason changes.

The chart (favourite won minus price, by price, in the three samples) is not in git: it is in the project files as
`elegant-edge/long-shot-bias-tails.png`, built from `chart_tails.json` with `chart_tails.html`.

## The four theories

| | Theory | Fingerprint | Test | Result |
|---|---|---|---|---|
| T1 | **Long-shot bias**: the crowd squeezes odds toward 50/50 | the edge does not depend on days left | E1: No's return on log(days left), band fixed effects, slope range contains 0 | **dev +2.25c per log-unit (-1.77 to +6.47); Test A -2.37c (-6.10 to +0.84): holds** |
| T2 | **Rent for locked cash**: favourites must pay a return per day | the edge grows in proportion to days left | E8 (addendum 3): at 97-99.9c, slope of the return on days left above 0 | dev -0.006c a day (-0.019 to +0.0025): **fails**. Returns are +0.7 to +1.5c per $1 at any horizon, so 0.37c a day at 1-3 days and 0.008c at 57-112 |
| T3 | **Time-decay neglect**: the crowd marks "X by date" down too slowly | the edge shrinks as days left grow | E1 slope range below 0 | **fails** (same slope) |
| T4 | **Ignorance prior**: in an N-outcome event the crowd anchors on 1/N | legs between 1/N and 50c are cheap | E7 (addendum 2): likelihood vs T1; buying Yes on those legs | T4 minus T1 log-likelihood -2.7 dev, -9.1 Test A (-21.2 to -3.0); those legs lose 15.2c (dev) and 48.6c (Test A) per $1: **fails** |

Dev is decisions before 2025-08-01, Test A is 2025-08-01 to 2026-10-04 (the hunt engine of PR 66: the daily top 300
markets by 7-day volume, decide at 21:00 UTC, fill on the late VWAP, half-spread and fee costs).

## The one number

Beta by maximum likelihood on the outcomes from the decision price (fills cannot steer it), 95% ranges by resampling
whole events. Below 1 means the crowd's odds are too timid.

| Sample | Beta | Source |
|---|---|---|
| Deadline markets, No bets at Yes 2-50c (the pre-registered sample), dev | 0.815 (0.72 to 0.905); Test A refit 0.795 | E3 |
| Every non-sports type, the favourite, Yes 2-98c, dev / Test A | 0.88 (0.815 to 0.95) / 0.775 (0.66 to 0.865) | E5 |
| Deadline / Multi-outcome / Other yes-no, dev | 0.855 / 0.86 / 0.985 | E5 |
| By days left (1-3 to 121-400), dev / Test A | 0.845 to 0.925 / 0.695 to 0.91 | E10 |
| By quarter, 2023 Q4 to 2026 Q3 | 0.625 to 1.03, below 1 in 11 of 12; favourite positive in 11 of 12 | E13 |
| By volume rank: busiest, middle, quietest third of the top 300 | 0.85, 0.83, 0.885 (difference -0.035, -0.135 to +0.085) | E15 |
| Fresh markets ended Oct 5 - Dec 4 2026, traded $50k+ / $10k+ before Oct 5 | 0.715 (0.43 to 1.06) / 0.94 (0.75 to 1.15) | E14 |

A two-number version (squeeze plus a shift toward Yes, E3) fits dev slightly better but its shift does not hold on
Test A. The month-to-month factor is small: the crowd rule's 95% range resampling whole months is +1.4c to +5.8c,
almost the same as by event (E13).

## Rules built from the theory

| Rule | Bets | Per $1 after costs | $100 became (worst drop) |
|---|---|---|---|
| T1 rule (pre-registered): buy the side whose squeezed-back chance beats its cost by 2c, 5% a bet, Deadline markets | 1,475 | +1.0c (-2.1 to +3.8); No bets +4.5c, Yes bets -9.2c | $141 (-28%) |
| Kelly rule (addendum 1): every non-sports favourite, beta 0.88, a quarter of Kelly, cash to the best growth per day | 1,542 | +0.1c (-1.9 to +2.0) | $108 (-48%); variants $132 to $155 |
| The official crowd rule (baseline) | 567 | +3.7c (+1.6 to +5.6) | $310 (-19%) |

The Kelly rule's bets at 50-85c lose; its 95-98c bets make +1.8c (+0.5 to +2.7). A rule that trusts the squeeze
everywhere pays for the noisy middle.

## The fresh test, and the trap

Test B was the clean test: markets that ended Oct 5 to Dec 4 2026, after the dataset ends, pulled from Polymarket's
public API (gamma's closed markets, the CLOB's daily prices), labelled by Haiku with PR 53's rubric like the dev data.

1. **As first run (E9) it said the theory was dead**: beta 1.30 (1.12 to 1.46), favourites -6.6c per $1, the crowd
   rule's look-alike -9.5c on 477 bets (86 lost where the prices expected 50).
2. **The universe looked ahead.** It kept markets with $50k+ traded over their life, which includes trading after
   the bet, and a market where the long shot comes in draws much more trading. Keeping only each event's most-traded
   market pushed beta to 1.53. The same pipeline on Aug 5 to Oct 4 2026, which the dataset also covers, gave beta 1.19
   where the dataset's own looks at those markets gave 0.81 (E11). The CLOB daily prices themselves were fine: they
   match the dataset's trades on 20,862 market-days (median difference 0).
3. **Redone look-ahead-free (E14, addendum 5)**: markets chosen by the volume they had traded by Oct 4 (the dataset's
   daily trades), decisions from Oct 5 only. Beta 0.715 (0.43 to 1.06) at $50k+, 0.94 (0.75 to 1.15) at $10k+;
   favourites +6.0c; the crowd rule's look-alike +4.9c on 54 bets (2 lost where prices expected 4.6) and +4.3c (+0.8 to
   +8.3) on 160 bets (8 lost where prices expected 14.2). By addendum 5's strict line the fresh data do not confirm the
   theory (beta's range includes 1; the sample is small), but they no longer contradict it.
4. The same cut on Aug 5 to Oct 4 2026 gives beta 0.925 and 1.02 and a look-alike of -2.1c and -5.6c: two months on
   the other side of zero. The dataset's own crowd rule in 2026 is flat to slightly positive. The theory is a
   long-run average, not a promise for any two months.

Lesson for every fresh test: never choose a fresh universe on volume traded after the decision.

## Where the squeeze lives (E15, addendum 6)

Two mechanisms could keep it alive: informed money too thin to sell long shots back to fair (then it would fade in the
busiest markets), or people who bet for fun crowding into popular markets (then it would be strongest there). Neither:
beta is 0.85, 0.83 and 0.885 in the busiest, middle and quietest thirds of the top 300 by volume rank (busiest minus
quietest -0.035, 95% -0.135 to +0.085), and 0.82, 0.865, 0.875 by 7-day dollar volume. The overpayment is the same in
markets trading $10k a week and $100M a week: a market-wide price for lottery tickets (or, from the seller's side, a
premium for insuring against upsets), not something pros fail to reach.

## The tails (chart_tails.py, after the fact)

Favourite won minus its price, points, pooled bands, 95% by event:

| Favourite's price | Before Aug 2025 | Aug 2025 - Oct 2026 | Fresh, ended Oct 5 - Dec 4 2026 |
|---|---|---|---|
| 90-98c | +2.6 (+1.8 to +3.4) | +2.7 (+1.3 to +3.9) | +2.2 (-0.9 to +4.4) |
| 80-90c | +0.8 (-2.3 to +3.7) | +0.6 (-4.3 to +5.2) | -2.0 (-12.0 to +6.0) |
| 50-90c | +0.3 (-2.0 to +2.5) | +6.1 (+3.4 to +8.9) | -0.6 (-7.7 to +6.0) |

## Deviations from the pre-registration

- Beta was fitted by maximum likelihood on outcomes (E3), not by least squares on returns (E2), which a few bets filled
  far from their decision price dominate (it ran to the edge of its grid). Addendum 1.
- Test B used Haiku labels (as dev) instead of the regex, which caught contests such as "win the Senate race"; the
  regex universe is reported next to it (E9). Addendum 1.
- Test B's universe looked ahead; Test B' (addendum 5) replaced it. Addendum 4 records the method check first.
- The addenda headers were first written with guessed times; commit 54e7d10 replaced them with the commit times.
- Exploratory, not pre-registered: E5 (beta by type), E10 (by days left), E13 (quarters, months, slices), the price
  split in `chart_tails.py`, `halves.py` and `why_band.py`.

## Files

| File | What it does |
|---|---|
| `PREREGISTRATION.md` | the theories, the tests and six addenda, each committed before it ran |
| `e1_map.py` | E1: No's return by Yes-price band and days left; the slope test (T1 / T2 / T3) |
| `e2_fit.py`, `e3_mle.py` | beta by least squares (failed) and by maximum likelihood; predicted vs actual by band |
| `e4_rule.py`, `e6_kelly.py` | the T1 rule and the Kelly rule, with $100 accounts |
| `e5_types.py`, `e10_beta_by_tau.py` | beta by market type and by days left |
| `e7_partition.py`, `e8_rent.py` | T4 (anchoring on 1/N) and T2 (rent at 97-99.9c) |
| `fetch_fresh.py`, `prep_b.py`, `fetch_events.py` | fresh markets (gamma, CLOB daily prices, Haiku labels, event sizes) |
| `e9_testb.py` | Test B as first run (the universe that looked ahead) |
| `fetch_check.py`, `e11_method.py`, `e12_diff.py` | the same pipeline on Aug 5 - Oct 4 2026, and Test B against it |
| `e13_checks.py` | quarters, a month factor, CLOB vs trades, Test B sliced, the look-alike by two-month window |
| `e14_clean.py` | Test B' (look-ahead-free) and the check window, same cut |
| `e15_volume.py` | where the squeeze lives (addendum 6) |
| `why_band.py`, `halves.py`, `chart_tails.py`, `chart_tails.html` | the band derivation, the crowd rule by half-year, the chart |
| `results/` | every run's output |

## Rerun

Data: `/mnt/project-files/poly-history/` (the hunt engine's shared data) and Polymarket's public APIs. The engine and
its inputs live in `../crowd_rule_plus/` (its README's Rerun: `e1_universe.py` for `cands300.parquet`,
`official_bets.py` for `official_bets.parquet`). Downloads go into new, empty folders; Python runs with `-I`.

```
python -I e1_map.py; python -I e2_fit.py; python -I e3_mle.py; python -I e4_rule.py; python -I e5_types.py
python -I e6_kelly.py; python -I e7_partition.py; python -I e8_rent.py; python -I e10_beta_by_tau.py
python -I e15_volume.py; python -I why_band.py; python -I halves.py
# fresh markets (labels call the claude CLI with Haiku: about $2.50 for Test B, $1.70 for the check window)
python -I fetch_fresh.py $FRESH; python -I prep_b.py $FRESH; python -I fetch_events.py $FRESH $FRESH_EV
python -I e9_testb.py $FRESH $FRESH_EV
python -I fetch_check.py $CHECK 2026-08-05 2026-10-05; python -I e11_method.py $CHECK
python -I e12_diff.py $FRESH $FRESH_EV $CHECK; python -I e13_checks.py $FRESH $FRESH_EV
python -I e14_clean.py $FRESH $FRESH_EV $CHECK
python -I chart_tails.py $FRESH $FRESH_EV   # then put chart_tails.json into chart_tails.html's __DATA__ and screenshot it
```
