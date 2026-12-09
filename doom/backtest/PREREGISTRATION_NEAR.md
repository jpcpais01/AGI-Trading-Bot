# Near-doom tier backtest: pre-registration

Written 2026-12-09 ~03:40 UTC, before any price under this rule was computed and before the prices or recorded
outcomes of the 26 new near-doom markets were loaded. Committed before `near.py` first runs. Nothing below changes
after that; addenda go at the end, dated.

## The question

João, 2026-12-09 03:01 Lisbon: "im sure we can get 30-50% yearly yield or even 100% by accepting some "very near
world ending" options. but they should all be at most 3 months horizon, preferebly much less."

Today's prices say the yields are there on paper: 23 days before Dec 31, No on "Russia military action against an
EU country" costs 92.4c (120% a year if it wins), "NATO x Russia military clash" 93.0c (110%), "India strike on
Pakistan" 95.9c (63%). This test asks what such bets earned once the ones that lost are counted, and what they do
for the whole $100.

## The theory, and what it predicts

1. **The headline yield is not a return.** `(1/cost - 1) x 365 / (days + 2)` is what a bet pays if it wins. A
   near-doom event priced at 7% happens about 7% of the time if the price is fair, and then the stake is gone. At a
   fair price the expected return is zero minus costs, whatever the yield says.
2. **The edge, if any, is the long-shot bias** (PR 77: 90-98c favourites win 2.2 to 2.7 points more often than
   their price). A near-doom Yes at 4-10% is a vivid tail, so its No side should be cheap by about that much. At
   93c that is ~2.7c per $1 per bet; on bets held about a month, roughly 20-40% a year on the money deployed. So the
   theory predicts 30% a year on deployed money is reachable, and 100% is not: that needs the bias to be ~3x its
   measured size.
3. **Losses will come.** Unlike doomsdays, near-doom events happen (India and Pakistan struck each other in May
   2025). Priced at 4-10%, a fair set of ~30 independent bets loses 1-3 of them. The test is whether the premium
   pays for them.
4. **The whole $100 earns far less than the yield on deployed money.** Near-doom markets due within 90 days that
   clear 30% are few and short; between them the cash sits idle. Stated now: the $100 book will grow well under 30%
   a year (my guess: under 10%), because supply binds, not edge.

## What counts as near-doom

`NEAR`: the world side loses on a step toward a world-scale catastrophe that is not yet one. By its rules:

- **strike / war**: bombs, missiles or drones of one side landing on the other's soil, or a declaration of war or an
  invasion, between nuclear-armed rivals or between Russia and NATO/EU states (India-Pakistan; Russia on Poland or
  an EU state; Poland on Russia or Belarus);
- **clash**: a "military clash" between nuclear-armed rivals or their allies (NATO-Russia, US-Russia, China with
  Taiwan, Japan or the Philippines, the two Koreas, India-Pakistan, Israel-Turkey). Their rules also count incidents
  (a downed reconnaissance drone, a ramming that holes a hull): reported as its own group;
- **troops**: NATO/EU troops officially in combat against Russia;
- **blockade**: an enforced blockade of Taiwan (24 hours or more; drills do not count);
- **nuclear**: a nuclear explosion of any kind (tests count) or a nuclear weapon in orbit;
- **article5**: NATO invokes Article 5;
- **pandemic**: the WHO declares a pandemic;
- **coup**: a coup or civil war in a nuclear-armed great power (the Wagner mutiny 2023, China 2025, the UK 2024).

`REGIONAL` (a contrast, not the tier): wars where at most one side is nuclear-armed (Israel, Iran, Yemen, Lebanon,
Syria, Venezuela, the Gulf), strikes inside the Russia-Ukraine war, coups elsewhere, and incidents that are not
strikes (airspace incursions, Article 4, missile tests, downed drones).

## The labels

`near_labels.tsv`: 24 DOOM (the first labels, unchanged), 71 NEAR, 344 REGIONAL, each NEAR with a category and a
cluster (theme and year: the markets one event would settle together). 45 NEAR markets come from the first labels
(41 from its contrast groups, plus 2 India-Pakistan war markets and an India-Pakistan clash from its regional or
NOT rows, plus the UK civil war market); 26 are new, found with a broad net over the history's 53,301 markets and
labelled from the question and, where it left the matter open, the rules. Prices and outcomes were not loaded.

**What was already known when the categories were drawn**, disclosed because it could bias them:

- The first backtest (`results.md` section 5) showed how its contrast groups resolved: of the 41 NEAR markets they
  carry over, one resolved Yes (China x Philippines military clash before 2027), and its 183-day, 10% rule made
  money on the clash, detonation, test, Article 5 and space groups. Their prices under this rule were not computed.
- General knowledge: India struck Pakistan on 2025-05-07 and Pakistan struck back on 2025-05-08 to 10, so several
  India-Pakistan markets resolved Yes; Prigozhin stood down on 2023-06-24; to my knowledge there was no WHO pandemic
  declaration, nuclear test, Article 5, Taiwan blockade or NATO/EU combat deployment in Ukraine through mid-2026.
  India-Pakistan, the known loss, is in the tier, so the line does not flatter it.
- The live prices above (2026-12-09) were seen; those markets have no fills in the history.

## The rule tested

- **The tier** (NEAR markets): eligible when due in 1 to 90 days, the world side at 90c or more, and the yield after
  costs `(1/cost - 1) x 365 / (days + 2)` at 30% a year or more (João's low end).
- **DOOM markets** keep the live rule (`doom/core.py`): due in 1 to 183 days, 90c or more, 10% a year or more.
- "Due" is the scheduled end or the question's own date, whichever comes first (`poly.scan.due`, as live).
- Prices, fills and costs as the first backtest: decide on the day's YES VWAP before 21:00 UTC ($100+ traded, else
  the last $100+ day up to 3 back); fill on the VWAP after 21:00 UTC ($100+), plus one tick (0.1c at 96c and up,
  else 1c), plus the taker fee from 2026-03-30. Settle at the recorded outcome (1, 0, or 0.5 for 50-50) when the
  market closed (else the due date + 2 days); a market still open when the data ends is marked at its last price.

## What is measured

1. **Per bet** ($1 in each, the first evening it qualifies, held to the end): bets, losses, return per $1, and the
   yield realised a year on the money deployed (profit / dollar-years), for the tier and by category, with a 90%
   interval from resampling clusters (2,000 draws).
2. **The theory's test**: the clusters that lost against the losses the prices implied (per cluster, the largest
   `1 - world price` at entry, summed), with the Poisson odds of a count that low or that high.
3. **The whole $100**: books from $100 on the first data day (2022-11-21) to the last (2026-10-04). Every evening
   each book buys what qualifies, soonest due first, up to 25% of NAV in a market and 40% in a cluster (the live
   caps, held at cost, topped up while it still qualifies), with the cash it has (no leverage), at most half the
   evening's traded dollars; cash comes back at settlement. Three books: DOOM only (the live rule), DOOM + the tier,
   the tier only. Reported: the final NAV, the growth a year, the share of money invested on an average day, the
   worst drop (marked daily at the world side's VWAP), the losses. Also with weekly decisions (Mondays, the live
   cadence).
4. **Sensitivity** (exploratory; the rule stays): hurdles 10%, 50%, 100%; horizons 30 and 60 days; the floor at
   85c and 95c; caps 10% a market and 20% a cluster.
5. **Contrast** (exploratory): the REGIONAL group under the tier's rule: what accepting any war risk would have done.

## The bar

The tier goes into the live doom tool (on paper) only if both hold:

- (a) its bets realise **30% a year or more after costs on the money deployed**, losses included (measure 1, the
  point estimate), and
- (b) the $100 book with the tier **ends above the DOOM-only book** (measure 3, evening decisions).

Failing either, the tier is reported as failed and nothing is added. Passing, it is added with these exact rules,
and the report says what the $100 book earned, not only the yield on deployed money.

Known limits, stated before the run: about 30 clusters, so a single loss moves the yield by many points (the
interval shows it); the universe is the markets that reached the daily top 300 at some point; fills end
2026-10-04, so the live 2026 markets that interest João today are not in it.
