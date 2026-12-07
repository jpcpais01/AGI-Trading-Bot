# Strategy hunt: can anything beat the crowd rule?

João (2026-12-04 22:47 UTC): find Polymarket strategies better than the crowd rule, of any kind, searching until
02:00 UTC. Research only: no orders, nothing in `desk/`, `poly/` or the journals is touched.

## The answer

**After 47 pre-registered rounds, no new idea earns more per bet than the crowd rule, but one change to how the money
is used beats it as an account, and it stacks with the other hunt thread's "which one?" favourites:** keep the crowd
rule exactly as it is, and put the cash it leaves idle (59% of the account on average) into favourites priced
97-99.9c that end in 8-30 days, selling them whenever the crowd rule needs the cash.

| $100 account, same costs | Crowd rule alone | + cash sleeve (10% a bet) | + "which one?" favourites (PR 66) + cash sleeve |
|---|---|---|---|
| Whole period, Dec 2022 - Dec 2026 (in-sample for the crowd rule) | $310, worst drop -19.4% | **$432, -19.1%** | **$472, -18.7%** |
| From Jan 2024 (the crowd thread's honest window) | $265, -19.5% | **$356, -19.2%** | **$389, -18.8%** |
| Held out: bets decided after 31 Jul 2025 | $163, -14.9% | **$190, -14.4%** | **$195, -14.1%** |
| The same three windows at the costs measured on the tape | $307 / $263 / $163 | $411 / $340 / $187 | $451 / $373 / $192 |

**Plus recycling (the other thread's idea, PR 66; confirmed here in round 33):** when the crowd rule or a "which one?"
bet still lacks cash after the sleeve is sold, also sell our own positions already at 99c+, from one pool with the
sleeve, highest price first. On this engine: **$610 / $503 / $206** (worst drops -18.4% / -18.5% / -14.2%); at the
costs measured on the tape $582 / $481 / $202; with those sales 1c under the mark, $567 / $468 / $202. It only acts
when cash binds. This is now the best account found by either hunt thread.

- **Measured costs** (round 14, `spread.py`): selling a 97c+ position as a taker got 0.12c under the day's VWAP on
  average (median 0.06c), buying paid 0.14c over it; the top rows assume 0.05c. At three times the measured cost the
  cash sleeve still ends at $363 / $302 / $179.
- **Sleeve size:** 5% a bet gives $400 / $336 / $184, 20% gives $472 / $378 / $198, with the same worst drops; 10% is
  the recommendation (one rare 97c+ loss costs a whole stake).
- **"Which one?" favourites** are the other hunt thread's rule (PR 66): multi-outcome markets in the daily top 100,
  the crowd's favourite at 90-97c, 8-30 days left, 10% Yes / 5% No, held like the crowd rule. Round 16 confirms it on
  this engine: +5.0c per $1 on 129 bets with 1 loss, development range above zero, 21 held-out bets at +6.2c. On the
  next 200 ranks it makes only +1.9c: the edge is in the most liquid markets.

Chart: `final.py` draws it to `results/cash_sleeve.png` (kept out of git like every image here; a copy is in the
project files, `strategy-hunt/cash_sleeve.png`).

**The word-market lead (rounds 21-32) did not survive another venue (round 36).** It was: the evening before a
word market's scheduled end, when its Yes trades at 3-30c, buy No: +5.4c per $1 on 561 bets (held out +8.2c), and
+4.2c [+0.7, +7.7] at the prices takers really paid on the tape, which are 1.5c over the day's average in these thin
books, not the half tick assumed elsewhere. The mirror (Yes when Yes is 70-97c) loses 5.2c: the crowd overprices the
word being said. It is not a pass: development (to Jul 2025) is +2.3c with its range below zero, Jan-Jun 2025 lost,
and the same rule two days before the end lost 6.5c on other word markets. Taken one bet per event at 2% next to the
recommended account, it would have made $610 vs $472 (held out $242 vs $195), same whole-period worst drop. The same
last-day No in other small markets fades to +1.9c at real costs, and in the top 300 it loses: model-priced markets
(temperatures, crypto levels) and liquid ones are priced right on their last day. On word markets that ended
after the dataset (Oct-Dec 2026, round 32) it kept working on the few that qualified (7 of 7 won; 92 bets at +9c
with a looser volume filter). But on Kalshi, at the price a taker really pays (its own bid and ask), the same rule lost
3.2c per $1 on 1,455 bets [-5.5, -0.8] (round 36), and the cheap No on a word the crowd expects lost 42c on the fresh
Polymarket data (round 35). Drop it from the paper test.

**The crypto lead is withdrawn.** Round 4 found +12.9c per $1 betting crypto price-level markets where a volatility
model disagreed with the price by 10c+, but 68% of it came from 5 events. Round 9 (next-day markets) lost -2.4c, and
the other thread's wider test (PR 66: 20,148 "what price will it hit" markets) loses 3.8c at a 10c gap, profitable
only where prices were stale. Where the model sees an extreme move the crowd doesn't, the crowd is right.

## Battle round 2 (from 00:51 UTC): an edge with an elegant reason

João: "find a really elegant edge, something that can be more easily explained with an elegant theory of why the edge
works, than simply saying it is overfitting." Each theory below was written down with its predictions, including
where it must find nothing, and committed before its test ran.

| Round | Theory | What it predicts | Result |
|---|---|---|---|
| 37 | Disaster insurance is overpriced, like index puts and catastrophe bonds | No on disasters beats No on other events at the same price | -0.8c per $1 [-11.5, +11.9]: no sign of it |
| 38 | Favourites are most underpriced in the middle, where correcting them is risky (probability weighting + limits to arbitrage) | 55-80c favourites beat 80-99c ones | +0.5c vs +1.1c: no |
| 39 | Certainty pays rent for the capital it locks up | 97-99.9c favourites earn more with more time left, nothing in the last week | a rent of roughly 25-50% a year exists, but it does not grow with time: no |
| 40 | The planning fallacy: launches, bills and approvals come late | No on planned deliveries beats other markets | -2.9c on 116 bets: too few to tell |
| 41 | The bias is a lottery premium paid by casual money | favourites pay more where the average ticket is small | +0.9c [-2.5, +4.1], development negative: no |
| 42 | The deadline effect: decisions come at the last moment | on fresh data (deadlines Oct-Dec 2026) favourites pay, Yes more than No | the favourite lost 3.9c [-11.5, +2.6] on 75 bets; 3 Yes favourites: no test |
| 43 | Nobody roots for the draw (fans back teams) | soccer draws beat teams at the same price | +2.6c [-8.4, +13.7]; both priced right before costs: no |
| 44 | The answer is already in the envelope (awards, committee decisions) | the day before, sealed favourites beat other favourites | 69 bets, +3.7c [-12, +18]: too few to tell |
| 45 | The survivor, near-certain outcomes pay rent, on fresh data | 97-99.9c favourites 14 days out, markets that ended Oct-Dec 2026 | **+1.07c per $1 [+0.88, +1.28] on 94 bets, none lost: holds** |
| 46 | The other pillar, the long-shot premium, on the same fresh markets | 80-97c favourites 14 days out pay | -4.5c per $1 [-11.3, +1.6] on 188 bets, but the sample over-holds upsets (markets picked by lifetime volume, see below): no test |
| 47 | The rent is a law of locked capital, so it shows on another venue | Kalshi's 97-99c favourites 14 days out, at its own ask + fee | -0.7c per $1 [-2.3, +0.8] on 355 bets: no. At the mid +0.5c; Kalshi's 1c tick and ~2c spreads cost more than the rent |
| 36 | (the word-market lead on another venue) | Kalshi's mention markets at their real bid and ask | -3.2c per $1 on 1,455 bets: no |

**What it says.** Only the plain theory survives: people overpay for long shots, so the crowd's favourite earns a
little, most reliably in the tails, where near-certain outcomes trade about a cent cheap. Calling that cent a rent for
locked capital does not fit the details: it does not grow with the time locked up (round 39) and does not show on
Kalshi at its ask (round 47); it reads better as the same long-shot bias at the far tail (the other run's conclusion
too, experiments/elegant_edge/). Every sharper theory
of where that bias should be bigger failed its own prediction. It still explains the current system: the crowd rule
and "which one?" collect the long-shot premium where it is largest (liquid markets, weeks before the end, never the
last week); the cash sleeve and recycling move idle or nearly spent capital to where the rent is, which is why they add
money without any new forecasting. On the two months after the dataset (markets nobody had seen), the rent held at
its historical rate (round 45: +1.07c per $1, 94 bets, none lost). Favourites at 80-97c seemed not to pay (round 42:
-3.9c, round 46: -4.5c), but both picked closed markets by their lifetime volume, which counts the trading after the
bet, and an upset draws heavy trading, so those samples over-hold upsets (in round 46 the $1M+ markets' 80-97c
favourites lost 8 where their prices expected 3.8). The other run caught it (experiments/elegant_edge/): picked by the
volume traded before the bet, the crowd rule's look-alike on the same two months made +4.3c [+0.8, +8.3] on 160
bets. The same bias works against the sleeve, so round 45 is if anything conservative. The most robust piece of the
system is still the most elegant one, the cash sleeve, with one limit found on Kalshi (round 47): the rent is about
a cent, so it pays only where buying costs less than that. Polymarket quotes 96c+ in 0.1c ticks; Kalshi's 1c tick
and ~2c spreads at 97-99c ate it (-0.7c at the ask, +0.5c at the mid).

## The cash sleeve, in plain words

1. Run the crowd rule unchanged (by-date markets in the top 100, the favourite at 80-99c, bought 8-30 days before
   the deadline, 10% of the account on Yes favourites, 5% on No, held to the end).
2. Every evening, with the cash left over: in any non-sports market in the daily top 300 by volume (not match
   winners or spreads), buy the favourite once if it trades at 97-99.9c with 8-30 days to its scheduled end. Stake
   10% of the account per bet (5-20% all work; it is the dial).
3. When the crowd rule wants to bet and the cash is short, sell sleeve positions, the highest-priced first, at the
   market (it costs about 0.1-0.2c: half a 0.1c tick plus the fee). Otherwise hold them to the end.

Why it works: 97c+ favourites are slightly underpriced almost everywhere (+1.4c per $1 over ~19 days, 3 losses in
1,190 bets), so idle cash earns ~2%/month instead of nothing, and because the positions are near-certain and close
to $1 they can be sold almost for free when the main rule needs the money. Bought and never sold, the same sleeve
*lowers* the account ($296): it locks up the cash the crowd rule's better bets need.

The sleeve on its own (10% a bet): $100 -> $213, worst drop -9.8% (whole period); $132, -1.5% (held out).

**Robustness** (10% a sleeve bet next to the crowd rule; nothing below was picked, all were fixed before running):

| Variant | Sleeve bets | Per $1 | $100 -> (worst drop) | Held out |
|---|---|---|---|---|
| As above | 1,190 | +1.43c (+1.08 to +1.69) | $432 (-19.1%) | $190 |
| Costs x2 on entry and sale | 1,190 | +1.36c | $417 (-19.2%) | $188 |
| Costs x3 | 1,190 | +1.30c | $404 (-19.2%) | $186 |
| Orders filled a day late | 1,185 | +1.42c | $397 (-19.0%) | $188 |
| Sports included | 1,338 | +1.39c | $445 (-19.1%) | $193 |
| 96-99.9c | 1,323 | +1.74c | $438 (-19.9%) | $203 |
| 8-60 days left | 1,353 | +1.30c | $436 (-18.7%) | $190 |
| Top 100 only | 553 | +1.65c | $357 (-19.0%) | $169 |
| Sleeve may also buy the crowd rule's own markets | 1,190 | +1.43c | $459 (-18.1%) | |
| Sales 1c under the market (entries as above) | 1,190 | +1.43c | $360 (-19.8%) | $180 |
| Sales 2c under the market | 1,190 | +1.43c | $297 (-20.5%) | $168 |
| 2-30 days left | 1,883 | +1.02c | $338 (-28.4%) | $144 |
| 2-7 days left only | 1,361 | +0.74c | $331 (-29.5%) | $136 |

**The sale price matters most.** About 240 sales happen over the period; at 1c under the market the sleeve still wins
($360 vs $310), at 2c the gain is gone ($297). Measured on the tape (round 14), taker sales of 97c+ positions got
0.12c under the day's VWAP on average (90% of days under 0.31c), so the real cost is far from the danger zone: sell
with a limit order at the bid, never into an empty book. The other thing that breaks it is the last week: 97c+
favourites with under 7 days left are priced right (held out: -0.15c per $1), as the fade-vs-ride study found for
every favourite. Keep the sleeve at 8+ days.

Its losses (3 of 1,190): Solana to hit $275 by 31 Jan 2025 (No at 96.9c), xAI top AI model on 28 Feb (No at 95.5c),
Khamenei out by 28 Feb 2026 (No at 97.0c). Each cost its whole stake: at 10% a bet, a loss is up to 10% of the
account, which is why the stake is the dial.

## Everything tried, in order (pre-registered in PREREGISTRATION.md, each round committed before it ran)

Setup (`panel.py`, `hunt.py`): the daily top 300 by trailing 7-day volume (ranked on days up to d-1, at least $5k),
the crowd rule's exact timing (decide at 21:00 UTC on the pre-21:00 VWAP, fill on the evening's fills else the next
day's VWAP, days under $100 ignored), its costs (half a tick plus the taker fee from 2026-03-30) and its treatment of
open bets (last mark). One bet per market, the first day it qualifies. Development = decided up to 31 Jul 2025;
holdout = after. The evaluator reproduces the crowd rule exactly ($309.7, -19.4%; 5% flat $228.7) from
`export_baseline.py`. Ranges are 95%, resampling whole events.

**Round 1** (the bar: development above zero with its range above zero, 50+ bets):

| Idea | Bets | Per $1 | Development | Holdout | Verdict |
|---|---|---|---|---|---|
| Crowd rule (for reference) | 567 | +3.74c (+1.6 to +5.7) | +3.39c (+0.9 to +5.8) | +4.66c | |
| I1a Deadline markets in the top 300 | 1,140 | +0.82c | +1.26c (-1.0 to +3.4) | +0.03c | fail |
| I1b The same, ranks 101-300 only | 940 | +0.81c | +2.00c (-0.5 to +4.2) | -1.06c | fail |
| I2 Every non-sports favourite at 80-99c | 1,818 | +1.06c | +0.84c (-1.0 to +2.5) | +1.61c | fail |
| I3 Yes favourites at 80-99c, non-sports | 359 | +2.95c | +3.14c (-0.5 to +6.5) | +2.34c | fail (just) |
| I4 Sell the field (No on 1-20c outcomes) | 506 | +1.09c | +0.24c (-2.3 to +2.5) | +4.76c | fail |
| I5 Favourites that rose 3c+ in a week | 1,103 | +1.86c | +1.48c (-1.0 to +3.8) | +2.69c | fail |
| I6 Buy the scare (was 90c+, now 55-85c) | 233 | +4.48c | +3.18c (-7.4 to +13.4) | +6.41c | fail |
| I8 Favourites with 2-7 days left | 1,686 | +0.73c | +0.54c (-1.1 to +2.1) | +1.41c | fail |
| I9 Favourites at 97-99.9c, 8-30 days | 1,190 | +1.43c | +1.45c (+1.05 to +1.74) | +1.39c | **pass** |

The crowd rule's +3.7c is special to its own markets (Haiku's "will X happen by date" units in the top 100): the same
idea on the regex's deadline markets of the top 300 makes +0.8c, and adding any of these sleeves at 5% next to it,
never sold, ended below it ($92-$295 vs $310).

**Round 2** (portfolio and execution):
- R2-1 the cash sleeve: **pass** (the table at the top).
- R2-2 rising Yes favourites as the sleeve: $322 at 5% a bet (worse at 10-20%); its holdout had been seen in round 1's
  breakdown, so it proves nothing.
- R2-3 a resting bid 0.5-2c under the price for 3 days instead of buying at the market: **fails**. Bids fill when
  the price falls, and those are the worse bets. When a fill needs the day's average price through the bid, the
  filled bets lost 0.6-2.7c per $1; the bets that never dipped (+4.2 to +5.8c) are exactly the ones it misses. The
  account ends at $87-187 vs $310. Buy at the market.

**Round 3**:
- R3-1 robustness of the cash sleeve: the table above.
- R3-2 a 2-7-day cash sleeve: fails (held out -0.15c per $1).
- R3-3 a second bet on a crowd-rule market a week after the first: fails. The second entries made +2.2c per $1 vs
  +5.8c for the same markets' first entries; the account ends at $312 with a -32% worst drop.
- R3-4 leaders of non-sports multi-outcome contests (elections, awards, Fed decisions; the leading outcome at 80-99c,
  8-30 days) as the sleeve: +5.1c per $1 on 123 bets (6 lost), $325-328 vs $310 and $180-192 held out vs $163. Its
  development range reaches below zero (+3.0c, -3.0 to +8.3): a lead for the paper test, not a pass.

**Round 4** (`crypto_levels.py`, strategy_lab's N10, never run before): crypto price-level markets vs a lognormal
model. Spot and volatility from Binance hourly closes (the close at 21:00 UTC; 30-day realised volatility); touch
probability 2 x (1 - N(|ln(X/S)| / (s sqrt T))), end-above N((ln(S/X) - s^2T/2)/(s sqrt T)). 1,085 markets priced.

| Rule | Bets | Per $1 | Development | Holdout |
|---|---|---|---|---|
| N10-a model beats the price by 5c+ | 530 | +8.1c (-3.9 to +23.1) | +3.0c (-7.8 to +15.0) | +25.2c |
| N10-b by 10c+ | 351 | +12.9c (+1.6 to +24.7) | +10.8c (-1.5 to +23.8) | +19.7c (-9 to +48) |
| N10-d 5c+, volatility x1.25 | 555 | +11.5c (-8.0 to +34.5) | +8.9c (-11.2 to +33.9) | +18.9c |
| N10-c the crowd's 80-99c favourites the model agrees with / not | 305 / 106 | +2.4c / -2.2c | +4.8c / -2.6c | -1.0c / -1.3c |

Checks on N10-b, added after seeing it: filled a day late +11.7c; double costs +11.6c; one bet per event +16.1c;
**without its 5 best events +4.4c (-5.3 to +14.5)**: 68% of the profit is 5 events (Solana, Bitcoin and XRP
level markets between Dec 2024 and Nov 2025). The No side alone (betting against moves the model calls too
pricey) made +15.3c on 217 bets (+4.2 to +27.2), held out +31.5c on 45, and survives a day-late fill; it was picked
after the fact. Overall the crowd prices
these markets as well as the model does (Brier 0.1180 vs 0.1187); the money is in the big disagreements, and there
are few of them. Verdict: fails the pre-registered bar. Later withdrawn as a lead: round 9 and the other hunt
thread's wider test (PR 66, 20,148 markets: -3.8c at a 10c gap) both find the model loses where it disagrees.

**Round 5** (`crypto_ranges.py`): the same model on the "between $X and $Y on <date>" markets round 4 skipped, as a
test on markets that played no part in the idea. Inconclusive: those markets almost all end within a day, so only 46
were priced 2+ days out and 2 bets qualified (the crowd's Brier 0.140 vs the model's 0.143 on 28 of them).

**Round 6** (`soccer.py`): soccer draws and unders bought the evening before the match, priced from the daily fills
(the panel never sees a game before it is played; the games are those ever in the top 300). Inconclusive: draws
+11.7c on 234 bets but only 17 before Aug 2025 (development -23.7c), unders +1.8c on 139, all in the holdout.

**Round 7** (`round7.py`): central-bank decisions (Fed, ECB, BoE... the crowd's favourite at 80-99c, 8-30 days):
+6.6c (+2.0 to +10.0) on 106 bets with 2 losses, development +5.0c (-2.2 to +9.7): just misses the bar, held out
+9.6c. Markets 14 days old or less: +0.0c (older markets +1.8c), fails. Twin markets (the same question twice) and
crypto ladders that break their own order: none found.

**Round 8** (`round8.py`): is round 7 new money? No. The central-bank bets the crowd rule already makes earn +11.9c
(39 bets, no loss); the ones it doesn't make earn +3.5c (67 bets) and lower the account ($287 vs $310 alone, $384 vs
$432 with the cash sleeve), though they help in the holdout ($201 vs $190).

**Round 9** (`crypto_daily.py`): the volatility model on crypto level markets that end the next day, a fresh test of
round 4. Fails: 106 bets, -2.4c; the model's Yes calls -24.0c (-44.2 to -5.2), its No calls +8.8c (n.s.). Where the
model says an extreme move is likelier than the crowd thinks, the crowd is right, here as in round 4.

**Round 10** (`sports.py`, new data: every market's metadata from the dataset, so games are not picked by their
game-day volume): backing the favourite the evening before the game. 127,472 two-way games, 11,952 priced: favourites
at 70-95c +0.0c (-1.6 to +1.7) on 3,583 bets, 55-70c -1.4c; underdogs at 5-30c -12.4c. Sports prices are right
after costs; only the longshots are overpriced, and backing the favourite does not beat the costs. (Numbers from the
re-run after round 15's bug fix, which added 25,000 games: see below.)

**Round 11** (`round11.py`): three sleeves (crowd rule, contest leaders at 5%, cash sleeve at 10%): $410 / $338 /
$202 vs $432 / $356 / $190. Better held out, worse over the whole period and from 2024: fails.

**Round 12** (`round12.py`): outcomes already decided, waiting to be paid. Sports matches are closed by the evening
after the game (2 bets after the fix below). Non-sports markets past their scheduled end at 97-99.9c: +0.55c on 523
bets (one loss) over 11 days; development range touches zero; in the sold sleeve it lowers the account to $412 (it
takes cash from the better cash-sleeve bets).

**Round 13** (`get_big_fills.py`, `wallets.py`; new data: every $1,000+ fill on the tape with both wallets, 5.8M
fills, $24B): follow the smart wallets. Wallets scored on markets that ended before 2025 (each fill marked to the
outcome); only 4 pass the bar (20+ markets, +5% per $ or better, t >= 3). Copying their $1,000+ trades from 2025 at
our fill times: 106 bets, -31c per $1 (-49 to -12), mostly their longshot buys. Copying the worst wallets: -29c.
Fails.

**Round 14** (`spread.py`, `round14_account.py`): the real cost of selling a cash-sleeve position, from the tape's
taker side. 0.12c under the day's VWAP on average at 97c+ (median 0.06c); buying paid 0.14c over it. The account at
those costs: $414 / $343 / $188 (vs $432 / $356 / $190 as assumed, $310 / $265 / $163 for the crowd rule alone).

**Round 15** (`fresh.py`): the insider pattern, a new wallet's first big bet ($5,000+) on an outcome under 30c.
3,296 bets, -70c per $1 (-77 to -62), every year negative; won 4.5% at 5.6c paid. New money on longshots is mostly
gamblers. A bug surfaced on the way and was fixed before the verdict: the dataset's metadata often keeps a closed
market's final book prices (0.9995 / 0.0005) instead of 1 / 0, and the first run valued those games at a stale
price (+262c, kept in `results/round15_fresh_first_run_bug.txt`); rounds 10, 13 and 15 were re-run after the fix.

**Round 16** (`round16.py`): a cross-check of the other hunt thread's "which one?" favourites (PR 66) on this
engine: +5.0c per $1 on 129 bets, 1 loss; with the cash sleeve $472 / $389 / $195. It stacks. Fading the whale
(betting the favourite after takers pushed a longshot up with $10k+) fails: +3.7c, development range below zero.

**Round 17** (`round17.py`): the same liquid-favourite rule on binary markets finds only 22 bets outside the crowd
rule's own (fails); on ranks 101-300 the "which one?" rule makes +1.9c (vs +5.0c in the top 100).

**Round 18** (`round18.py`, stress tests): the combined account with the added parts filled a day late is $425 /
$350 / $194, with their costs doubled $448 / $370 / $192, with both $404 / $333 / $190.5, all above the crowd rule
alone. A walk-forward check of the sleeve: picked on the development window alone among 12 settings (95-98c floors,
8-30 / 8-60 / 15-45 days), the best is 97c and 8-60 days, which makes $190.5 in the holdout vs $163.1 for the crowd
rule alone; all 12 settings beat it in the holdout ($178-203).

**Round 19** (`round19.py`): a calibration map learned on development data only (480 cells: area x market type x
price x days left x rank); 3 cells passed, and their 44 holdout bets lost 9.9c per $1 (one cell flipped from +8.3c
to -17.9c). Data-mined cells don't survive; the economically motivated rules do.

**Round 20** (`round20.py`): deadline ladders where the near date is priced as if the event were front-loaded. Too
few cases outside the crowd rule's own markets (23 bets, -34c): fails.

**Round 21** (`round21.py`, new data: 14,653 daily temperature events, Jan 2025 - Oct 2026, every market from the
dataset's metadata): backing the favourite bucket the evening before (25-95c) loses 0.6c per $1 on 6,058 bets; No on
the 3-15c longshot buckets makes +0.0c on 7,285. Temperature markets are priced right the day before: fails.

**Round 22** (`round22.py`): word markets ("Will Trump say X during Y?", 19,288 resolved). Betting No the evening
before the scheduled end when Yes is at 3-30c: +5.4c per $1 [+1.8, +8.8] on 561 bets in 235 events, held out +8.2c
[+3.1, +13.2], but development +3.2c with its range touching zero: misses the bar. The mirror (Yes when Yes is 70-97c)
loses 5.2c: a word market's Yes is overpriced at both ends.

**Round 23** (`round23.py`, the tape of these markets: 400,702 fills): at the price takers really paid for No that
evening (1.5c over the VWAP on average, three times the half tick assumed) it still makes +4.2c [+0.7, +7.7]. But
decided two days before, on other word markets, it lost 6.5c (94 bets), and Jan-Jun 2025 was negative. In the account
(at most 5 a day, 2% a bet): $650 / $256 vs $472 / $195, with the holdout window's worst drop at -19.4% vs -14.1%.
A lead, not a pass.

**Round 24** (`round24.py`): the same last-day No on 226,285 standalone Yes/No markets never in the daily top 300
(not word, temperature, asset-price or match markets): +3.4c [+1.1, +5.7] on 1,058 bets, held out +3.3c [+0.4, +6.0];
development +4.1c on 159 bets with its range below zero: misses the bar again. The mirror loses 2.5c.

**Round 25** (`round25.py`, the tape of these markets: 2.5M fills): at the prices takers really paid (1.7c over the
VWAP on average), the long tail's last-day No falls to +1.9c [-0.4, +4.2]; decided two days before, on other markets,
+1.1c (n.s.). Word markets and the long tail together, at the tape's prices: +2.7c [+0.7, +4.7] on 1,619 bets; in the
account (at most 5 a day, 2% a bet) $661 / $275 vs $472 / $195, but the worst drop deepens to -20.2% (from -18.7%
over the whole period and -14.1% in the holdout window). Fails as pre-registered; it stays a lead.

**Round 26** (`round26.py`): where the last-day premium lives. In the top 300's standalone markets the same No loses
4.4c (201 bets): liquid markets are priced right on their last day. In the long tail's multi-outcome legs it makes
+1.0c on 5,623 bets, less than takers pay in those books. So it is a small-market effect, strongest in word markets.

**Round 27** (`round27.py`): the crowd rule's own bet (the favourite at 80-99c, 8-30 days out) on the 226,285 small
standalone markets, at the 1.5c cost measured in thin books: +0.8c per $1 on 6,151 bets, development +3.0c but held
out +0.2c; No favourites +1.9c, Yes favourites -3.0c. Held in the account it lowers it to $274 (vs $472): small bets
held for three weeks take the cash the crowd rule and the sleeve need. Fails.

**Round 28** (`round28.py`): the same last-day No on 204,317 crypto level markets (a price rule, no model): +0.2c on
4,701 bets, -1.2c at the 1.5c cost. Crypto levels, like temperatures, are priced right the day before: fails.

**Round 29** (`round29.py`): the "which one?" favourites in the sold sleeve instead of held: $460 / $380 / $196 vs
$472 / $389 / $195. Keep them held: fails.

**Round 30** (`round30.py`, a design note for a paper test, not a verdict: the data had been seen): the word-market
drawdown came from several words of one speech losing together. One bet per event (the most traded) at the tape's
prices makes +6.9c per $1 on 235 bets (held out +9.1c), and in the account $610 / $242 at 2% a bet with worst drops
-18.7% / -15.4% (vs $472 / $195 and -18.7% / -14.1% without), $539 / $219 at 1%.

**Round 31** (`round31.py`): a fresh sample of word markets round 22's filter missed ("Will "Crypto" be said during
the next All-In Podcast?", 2,229 resolved): too thin to test, 4 bets qualified. Inconclusive.

**Round 32** (`fresh_words.py`, new data: Polymarket's public API, word markets that ended after the dataset, from
2026-10-05 to 2026-12-04): the pre-registered filter ($10k+ traded) leaves 7 bets in 3 events: all won, +7.8c per $1
at the 1.5c cost. With $1k+ traded (a check, not pre-registered): 92 bets in 32 events, +9.1c [-0.4, +16.9]. Too few
to pass, but data nobody had seen points the same way.

**Round 33** (`round33.py`): a cross-check of the other thread's recycling (PR 66): when a crowd-rule or "which one?"
bet still lacks cash after the sleeve is sold, also sell our own held positions already at 99c+, highest first, at
the mark less 0.2c. It holds here: $592 / $488 / $205, and selling from one pool (sleeve and 99c+ winners together,
highest price first) $610 / $503 / $206, worst drops unchanged (-18.4% / -18.5% / -14.2%). Sold 1c under the mark
instead: $567 / $468 / $202-204.

**Round 34** (`round34.py`): the one pool holds when its settings move (recycling floor 98c $674, 99.5c $559; sleeve
at 5% $569, 20% $649; held out $200-213, all with the same worst drops). A design note on top: adding the word-market
No (one bet per event, at the tape's prices) would take it to $716 at 1% a bet and $843 at 2% (held out $231 / $258,
worst drop -14.7% / -15.4%), if that lead survives a paper test.

**Round 35** (`round35.py`, the fresh data): the cheap No on a word the crowd expects (Yes at 70-97c the day before)
loses 42c per $1 on 72 bets [-71, -11]; Yes paid on 83% at an 81c price. The word-market edge is only on the No of a
word the crowd doubts.

**Rounds 36-47** (battle round 2, theory first): see the table at the top. Kalshi's public API (`kalshi_list.py`,
`round36.py`) gives every market's hourly bid and ask; its historical endpoint serves one market per request, so round
36 used the 8k markets the live endpoint still serves (closed Apr-Dec 2026). Round 42 (`fresh_deadline.py`) searched
the public API for closed "by" events, as round 32 did for "say". Rounds 45-46 (`fresh_sleeve.py`, `round46.py`) list
every closed $100k+ market that ended 2026-10-05 to 12-04 from gamma's /markets. Races decided on one night are one
bet: the US midterms (3 Nov 2026) flipped seats priced 80-97c Republican, and TN-04's Republican lost at 96.8c, 0.2c
below the sleeve's floor; the sleeve held 5 midterm-night bets (none lost).

**The map** (`scan.py`, for the record, nothing picked from it): 97-99.9c favourites are positive in every area
8-30 days out (politics +1.4c with no loss in 454, crypto +1.6c, geopolitics +1.5c, sports +1.1c); 80-97c
favourites swing by area and year (geopolitics and crypto near zero, politics -0.8c in development and +12c held
out); in the last week, economy, mentions and sports favourites at 80-97c look positive on small samples, and economy
and sports lost in the holdout.

## What it means

- The crowd rule is still the best single rule found: its +3.7c per bet comes from its specific markets (liquid
  "will X happen by date" markets), and nothing broader matched it. The one rule that comes close, PR 66's "which
  one?" favourites, is the same idea in multi-outcome markets: the liquid crowd's 90-97c favourite, a few weeks out.
- The crowd rule plus the cash sleeve is the better way to run it: same bets, same worst drop, more money in every
  window tested (+34% over the whole period at the measured costs, +29% from Jan 2024, +15% over the 14 held-out
  months). It needs no new judgement, only the sell-to-fund step; adding the "which one?" favourites lifts it again.
- What failed, in one line each: pre-game sports favourites (priced right after costs), copying the best wallets
  (-31c), fresh wallets' big longshot bets (-70c: gamblers, not insiders), whale fades, resting bids (adverse
  selection), central banks as extra bets, crypto vs a volatility model, decided markets waiting for payout,
  temperature markets, crypto levels the day before, the crowd rule's bet in the 226,000 small markets (+0.8c at real
  costs; held, it starves the account), "which one?" bets in the sold sleeve.
- A pattern across the rounds: longshots, and the Yes side of small markets, are overpriced (sports underdogs -12c,
  fresh wallets' longshot bets -70c, the word markets' Yes -5c, small markets' Yes favourites -3c), while liquid
  favourites at 80-99c, either side, are slightly underpriced (the crowd rule, "which one?", the 97c+ sleeve).
- Caveats: the 97c threshold and the 8-30-day window were suggested by the crowd thread's in-sample findings; the
  holdout is the fairest test available (fills end on 2026-10-04) and the "which one?" rule has only 21 held-out
  bets. A rare 97c+ loss costs a whole stake (3 in 1,190 sleeve bets), and several races decided on one night are one
  bet, not several (round 46).
- Next: paper-test the crowd rule + "which one?" favourites + cash sleeve + recycling on the shared daily snapshots
  (`fade_vs_ride/paper.py`), each part's bets tagged, before any money. Watch the crowd rule's own bets most closely:
  rounds 42 and 46 said its proxy did not pay on the two months after the dataset, but both samples were picked by
  lifetime volume and over-hold upsets; picked by earlier volume it paid (the other run). Never select backtest
  markets by lifetime volume. The word-market No is dropped (round 36).

## Rerun

```
W=/path/to/workdir   # daily_market_v2.parquet, top300.parquet, universe100.parquet, market_labels.parquet,
                     # gamma/{markets,event_markets}.parquet, labels/ (all in /mnt/project-files/poly-history/,
                     # labels in poly-history/neh_labels/)
python -I export_baseline.py $W $W/baseline_bets.parquet   # the crowd rule's bets (~1 min)
python -I panel.py $W                                      # the top-300 panel (~40 s)
python -I round1.py $W $W/round1.json; python -I round2.py $W; python -I maker.py $W; python -I round3.py $W
python -I scan.py $W
python -I get_spot.py $W/binance/spot_1h.parquet; python -I crypto_levels.py $W   # Binance hourly, ~4 min
python -I crypto_ranges.py $W
python -I soccer.py $W; python -I round7.py $W; python -I round8.py $W; python -I crypto_daily.py $W
python -I sports.py $W --fetch                             # every dated market's metadata from the dataset (~10 s)
python -I round11.py $W; python -I round12.py $W
python -I get_big_fills.py $W/wallets/big_fills.parquet    # $1,000+ fills with wallets + outcomes (~5 min; 3 GB cap)
python -I wallets.py $W; python -I spread.py $W; python -I round14_account.py $W; python -I fresh.py $W
python -I round16.py $W; python -I round17.py $W; python -I round18.py $W
python -I round19.py $W; python -I round20.py $W
python -I round21.py $W; python -I round22.py $W              # temperature and word markets (metadata + daily fills)
python -I round23.py $W --fetch; python -I round23.py $W      # the word markets' tape (~3 min)
python -I round24.py $W; python -I round25.py $W --fetch; python -I round25.py $W
python -I round26.py $W; python -I round27.py $W; python -I round28.py $W; python -I round29.py $W
python -I round30.py $W; python -I round31.py $W --fetch; python -I round31.py $W
python -I fresh_words.py $W/fresh; python -I fresh_words.py $W/fresh1k 1000   # public API, after the dataset
python -I round33.py $W                                     # recycling (PR 66's idea) on this engine
python -I round34.py $W
python -I round35.py $W/fresh1k   # after fresh_words.py $W/fresh1k 1000
python -I kalshi_list.py $W/kalshi; python -I round36.py $W/kalshi --live-only   # Kalshi public API
python -I round37.py $W; python -I round38.py $W; python -I round39.py $W; python -I round40.py $W
python -I round41.py $W; python -I fresh_deadline.py $W/fresh_deadline   # public API, after the dataset
python -I round43.py $W; python -I round44.py $W; python -I fresh_sleeve.py $W/fresh_sleeve
python -I round46.py $W/fresh_sleeve   # after fresh_sleeve.py
python -I round47.py $W/kalshi47 series; python -I round47.py $W/kalshi47 run   # Kalshi public API, ~1 hour
python -I final.py $W results                              # the table at the top and the chart
```
Outputs of every run are in `results/`.
