# Crowd rule plus: hunting for strategies that beat the crowd rule

João (2026-12-04, 22:47-22:49 UTC): find strategies that beat the crowd rule, "it can be anything", until 2 AM, as a
friendly battle with the other hunt thread (`experiments/strategy_hunt/`, PR 64). Research only: no orders, nothing
here touches the desk, the Polymarket council or their journals.

## The result

**Recommended: the crowd rule, unchanged, plus "which one?" favourites, plus the other hunt thread's cash sleeve
(PR 64), plus recycling 99c winners: $100 -> $578 (worst drop -18%) against the crowd rule's $310; entries from Aug
2025 only: $209 against $163.** Without the last part (the night's final find, `e28_recycle.py`) it is $487 / $203.
It beats the rule in every calendar year, with the same worst drop.

**Withdrawn: the crypto volatility model.** It was this thread's headline find at midnight ($100 -> $623 with it).
The wide test below says it does not hold: on every crypto price market Polymarket listed, not just the daily top
300, betting where the model and the crowd differ by 10c lost 3.8c per $1 (2,311 bets), and in 2026 it lost 10.4c
(1,341 bets). Priced against the crowd's hourly prices it looks profitable only where those prices are stale; in
markets with $1,000+ traded that day it lost (-5c to -25c per $1). It made money only in 2025's busiest markets. Do
not trade it.

1. **The crowd rule** (`nothing_ever_happens/crowd_search.py`'s best version): the crowd's 80-99c favourite on "will X
   happen by <date>" markets in the top 100, bought once 8-30 days before the deadline, held to the end; 10% of the
   account on a Yes favourite, 5% on a No one. Rebuilt with its own engine (`official_bets.py`): 567 bets, $100 -> $310.
2. **"Which one?" favourites** (this thread). Multi-outcome markets in the top 100: the crowd's favourite at 90-97c,
   8-30 days before the end, 10% Yes / 5% No, held to the end (picked from the dev-period map, `e2_map.py`). 125 bets
   beyond the crowd rule's, 1 lost, +5.5c per $1 (before / after Aug 2025: +5.1c / +7.1c), held ~19 days.
3. **The cash sleeve** (PR 64's idea, rebuilt on this engine in `sleeve.py`). Every evening, with the cash the other
   two leave idle: in a non-sports market of the daily top 300, buy the favourite once at 97-99.9c when it ends in
   8-30 days, 10% of the account a bet, never borrowing from the other two. When a crowd-rule or "which one?" bet
   lacks cash, sell sleeve positions, the highest-priced first, at 0.2c under the market.
4. **Recycling 99c winners** (this thread, the last find of the night). When a crowd-rule or "which one?" bet still
   lacks cash after the sleeve is sold, also sell our own crowd-rule and "which one?" positions that already trade at
   99c or more, the highest-priced first, at 0.2c under the market. The last cent of a near-certain winner is worth
   less than a fresh rule bet (+3.7c per $1 over ~20 days). In the stacked account 150 of 692 main bets went
   unfunded or part-funded for lack of cash; with recycling, 78.

One $100 account (daily marks, cash-limited, as in crowd_search); each engine keeps its own first bet per market and
the sleeve skips the other two's markets.

| $100 account, after spread and fees | Whole period (Jan 2023 - Dec 2026) | Entries from Jan 2024 | Entries from Aug 2025 |
|---|---|---|---|
| Crowd rule | $310 (worst drop -19%) | $265 (-20%) | $163 (-15%) |
| + "which one?" favourites | $392 (-19%) | $335 (-19%) | $177 (-17%) |
| + cash sleeve | $409 (-19%) | $347 (-19%) | $192 (-14%) |
| + both | $487 (-19%) | $413 (-19%) | $203 (-16%) |
| **+ both + recycling 99c winners (recommended)** | **$578 (-18%)** | **$489 (-18%)** | **$209 (-16%)** |
| + both + the crypto model (withdrawn) | $729 (-22%) | $612 (-22%) | $258 (-19%) |
| Crowd rule + recycling alone (for scale) | $382 (-19%) | $326 (-20%) | $165 (-15%) |

Checks (`e21_stack.py`, `e21b_stack_checks.py`, `e21c_costs.py`, `e27b_live_costs.py`; for recycling
`e28b_recycle_checks.py`, `e28c_recycle_luck.py`, `e28d_recycle_costs.py`):

| | Recommended (with recycling) | Stacked rule ($487) | Crowd rule |
|---|---|---|---|
| Calendar years 2023 / 2024 / 2025 / 2026 | +13% / +52% / +167% / +26% | +13% / +46% / +137% / +26% | +12% / +26% / +102% / +9% |
| Each year's entries alone ($100 each 1 January) | $118 / $146 / $273 / $125 | $118 / $139 / $245 / $125 | $117 / $121 / $213 / $108 |
| Luck, 120 resamples of whole events: 5% / median / 95% | $266 / $506 / $841 | $234 / $429 / $733 | $153 / $290 / $482 |
| Sales 0.5c / 1c / 2c under the market | $539 / $478 / $376 | $463 / $424 / $353 | |
| Spread, fees and sale cost all doubled: whole / from Aug 2025 | $460 / $195 | $398 / $190 | $273 / $157 |
| Tonight's live spreads (see below): whole / from Aug 2025 | $566 / $207 | $478 / $202 | $308 / $163 |
| Recycling line at 98.5c / 99.5c instead of 99c (fixed at 99c before the run) | $618 / $542 | | |

Recycling ran ahead of the stacked rule in 100 of the 120 luck resamples (median +19%). It only acts when cash is
short: it changed nothing in 2023 and almost nothing in 2026, and paid in 2024 and 2025, when the rule found more
bets than the account could fund. It is a capital rule, not a new signal, so it needs no edge of its own; it needs a
real bid at 99c+ (sell with a limit at the bid, like the sleeve).

Stakes (`e29_stakes.py`; the bar written first: change them only if a multiplier wins both before and after Aug 2025
without a deeper worst drop). The crowd rule's and "which one?" stakes times 0.5 / 0.75 / 1 / 1.25 / 1.5, with the
sleeve and recycling: $397 (-9%) / $490 (-14%) / $578 (-18%) / $600 (-23%) / $698 (-25%). Bigger stakes buy money
with deeper drops (and 1.25x loses before Aug 2025), so the stakes stay. Half stakes are the risk dial: $397 with a
-9% worst drop, still more than the crowd rule's $310 at full stakes (-19%).

One refinement passed its bar afterwards (`e34_sale_order.py`, the bar written first: both halves gain, no deeper
drop): when a bet lacks cash, sell from one pool, sleeve positions and our own 99c+ winners together, highest price
first (whatever has the least left to give), instead of the sleeve first. $592 (-18%) instead of $578; before Aug 2025
$279 instead of $274, from Aug 2025 $211 instead of $209. A small gain, inside the noise, but it is also the simpler
rule to state, so the paper run can use it.

Independent check of recycling: the other hunt thread ran it on its own engine, pre-registered
(`experiments/strategy_hunt/round33.py`). Crowd rule + "which one?" + its sleeve: $472 / $389 / $195 (whole / from Jan
2024 / after Jul 2025). With recycling after the sleeve (its fee included): $592 / $488 / $205, worst drops -18.5% /
-18.6% / -14.1%; from one pool: $610 / $503 / $206; recycled positions sold 1c under the market: $567 / $467 / $202.
So it holds on both engines.

The sale price is the sleeve's weak point, as PR 64 found: sell with a limit at the bid (97c+ books usually quote
0.1-0.3c wide), never into an empty book. The cash sleeve here is a rebuild, not PR 64's code: on this engine it
takes the crowd rule to $409 where PR 64's own evaluator gets $432.

Live book check (`e27_live_spreads.py`, 2026-12-05 00:11 UTC): on that night's top 300 markets, favourites 8-30
days from the end and outside sports, the ask sat over the midpoint by a median 0.50c at 80-90c (14 markets), 0.45c
at 90-97c (22) and 0.10c at 97-99.9c (23); bids sat as far under. The backtest assumed 0.5c, 0.5c and 0.05c. Charged
0.10c at 97c+ (`e27b_live_costs.py`, `e28b_recycle_checks.py`), the stacked rule ends at $478 instead of $487 ($202
from Aug 2025), the recommended one with recycling at $566 ($207) and the crowd rule at $308. One night's books, but
they agree with the cost model; the doubled-cost row above covers worse.

Independent check: PR 64 ran the "which one?" favourites through its own engine, pre-registered
(`experiments/strategy_hunt/round16.py`): 129 bets, +4.96c per $1 (+3.11 to +6.17), held out +6.19c (21 bets), 1
lost; crowd rule + "which one?" + its sleeve $472 / $389 / $195 (whole / from Jan 2024 / from Aug 2025) against its
crowd rule + sleeve $432 / $356 / $190.5. So the two finds stack on both engines. Its sleeve costs measured on the
tape (sales 0.12c under the day's VWAP, buys 0.14c over) sit between this README's base case (sales 0.2c under, buys
at 0.05c) and the doubled-cost check.

Chart: `/mnt/project-files/crowd-rule/recommended_rule_pnl.png` (built by `chart_data3.py` + `new_chart3.html` +
`shot.js`; the earlier one without recycling, `stacked_rule_pnl.png`, by `chart_data2.py` + `new_chart2.html`).

## Dropped: overnight crypto favourites (it is the spread)

Daily "What price will <coin> hit on <date>?" markets (they run from 2026): at 21:00 UTC buy the side priced
97-99.9c, once per market; it resolves by the next morning, so the cash comes back every day (`e22_night.py`).

- 767 bets, +0.72c per $1 (+0.38 to +1.02), 1 lost, about 4 a night; by quarter of 2026 +0.68c / +0.69c / +0.77c.
  On the hourly prices (`e22b_night_hourly.py`) every month from March to October 2026 is positive (+0.47c to
  +0.93c), and the five weeks after the daily data ends give +0.36c on 1,149 bets (5 lost). It looked like the
  longshot bias again (the 1-3c side of a far strike overpriced); the live books below say otherwise.
- On top of the recommended rule at 5% a bet (selling sleeve positions to fund it when needed): $598 (-19%) instead
  of $487; 2026's entries alone $154 instead of $125.
- The catch is the tail: the busiest night held 12 such bets on correlated crypto strikes. Had they all lost, the
  account would end at $206 (-66%). Capped at 10% of the account a night: $514 (-19%), and $459 (-20%) with that
  crash night.
- A second family of daily crypto markets shows nothing (`fetch_above_events.py`, `e23_above.py`): in Bitcoin's
  "above $K at 12 PM ET on <date>?" markets (448 events; the search API failed after 100 pages, so no other coins),
  the 97-99.9c favourite made -0.07c per $1 on 3,434 bets (37 lost). Their window runs through the busy US morning,
  while the touch markets' last hours (21:00 UTC to midnight ET) are the quiet night: maybe the whole story, maybe
  chance.
- A prediction from that story, written down before running it (`e24_weekend.py`): weekly touch markets (they end
  Monday 00:00 ET) should show the same thing when only the weekend is left. They do, a little: the 97-99.9c side
  bought on Friday or Saturday evening made +0.42c per $1 (1,210 bets, 4 lost; 95% -0.02 to +0.75), against -1.25c
  bought Monday to Thursday (993 bets, 28 lost).
- A second prediction, also written down first (`e25_hours.py`, hourly prices), did NOT hold. If quiet hours were
  the reason, the same 97-99.9c side bought at 12:00-18:00 UTC, with the busy US session still ahead, should make
  nothing. It made money too: +0.5c per $1 (8,824 bets, 55 lost; +0.7c bought an hour later), against +0.7c at
  21:00-02:00 UTC (8,703 bets, 20 lost; +0.9c an hour later). The night is better and loses far less often, but the
  plainer reading was the longshot bias at any hour (and then the live books explained it away).
- The capped account gain is not evidence on its own: the "above" favourites, with no edge per bet, also moved the
  capped account to $519 (path and cash-timing effects). The per-bet record is the evidence.
- **At the real ask it is gone** (`e26_live_books.py`, `e26b_read_books.py`, `e26d_real_ask.py`). The live books of
  the December 4 daily markets, read at 00:09 UTC on 5 December with ~5 hours left, show two kinds of far strike.
  Where the midpoint was 99.2c or more (Bitcoin), the ask sat 0.05-0.15c above it, with $500-$34,000 on offer. Where
  the midpoint was 98-98.6c (Ethereum), the ask was 99.7-99.9c. The recorded prices (midpoints in the hourly history,
  trade VWAPs in the daily one) never see that gap, and the "edge" sits in exactly those thin strikes. Bought at
  tonight's books (0.15c over the recorded price at 99.2c+, at least 99.7c below it):

  | Same bets, filled at | As recorded | Tight books (+0.15c) | Tonight's books |
  |---|---|---|---|
  | E22, daily prices, 21:00 UTC (767 bets) | +0.72c per $1 | +0.70c | +0.07c (95% -0.20 to +0.21) |
  | Hourly prices, 21:00-02:00 UTC (8,267 bets) | +0.93c | +0.86c | -0.00c (95% -0.12 to +0.10) |
  | Hourly prices, 12:00-18:00 UTC (8,407 bets) | +0.67c | +0.59c | -0.37c (95% -0.64 to -0.16) |

- Verdict: dropped. What looked like a steady overnight edge is, on the one night of real books we have, the gap
  between the recorded price and the price you can actually buy at. One snapshot is not proof, and a far strike with
  a tight book (Bitcoin's, tonight) might still pay a little, but nothing here is worth money or a paper run.

## The wide test: the crypto model on every crypto price market

The crypto model (below) was found and checked on the daily top 300, where crypto price markets are few after 2025
(25 bets in 2026). So it was run again on every "What price will Bitcoin / Ethereum / Solana / XRP / Dogecoin hit
...?" event on Polymarket's gamma API (`fetch_touch_events.py`): 1,496 events, 20,148 markets (daily "on <date>",
weekly, monthly "in <month>", yearly and "by <date>"), each with its own window (`wide.py`). 9,551 could be priced on
the shared price data; 586 of them were in the original top-300 set. Same engine (21:00 UTC decision on the day's
early VWAP, fill on that evening's VWAP, costs), same model, same 10c threshold, first such day per market
(`e17_wide.py`).

| Bets where the model and the crowd differ by 10c+ | Bets | Per $1 (95% range, resampling events) |
|---|---|---|
| All | 2,311 | -3.8c (-10.1 to +2.1) |
| Markets in the original top-300 set | 346 | +16.6c (-0.5 to +34.7) |
| Markets outside it | 1,965 | -7.4c (-13.2 to -1.2) |
| By year: 2024 / 2025 / 2026 | 75 / 895 / 1,341 | +4.8c / +5.2c / -10.4c (-17.3 to -2.6) |
| Daily / weekly / monthly markets | 580 / 878 / 671 | -13.6c / -6.7c / -0.6c |
| Monthly markets in 2026 | 275 | -11.2c (-25.0 to +1.5) |
| Yearly and "by <date>" markets | 182 | +29c (only 14 events) |
| Spot = the 21:00-24:00 average (like the fill) | 2,504 | -0.4c; 2026 -3.9c |
| 90-day volatility | 2,370 | +1.4c; 2026 -4.4c |
| Without the 5 best events | 2,244 | -8.4c |
| No model: always Yes / always No on the same markets | 2,320 / 2,313 | -24.7c / -1.2c |

- Where it lost: the model's Yes calls (-12.9c; on daily markets -52c). The evening VWAP is harsh on a Yes bet
  whose strike is touched that evening (it mixes in the post-touch trades near $1), so on short markets the Yes
  numbers overstate the loss; but the No calls, which this fill treats fairly, made only +2.1c (-1.9 to +5.7).
- Volatility by hour of day (the evening and the night are quieter than the 30-day average hour) does not rescue
  it (`e19_seasonal.py`): -3.6c at 10c, 2026 -9.1c.
- With hourly crowd prices for 2026 (Polymarket's price history: `fetch_hist.py`, `e20_intraday.py`) it looks good at
  face value: decided at 21:00 UTC, +12.4c per $1 at 10c (994 bets); at any hour, +26.9c. That is stale prices.
  Split by how much the market traded that day (`e20c_stale.py`), the profit sits in markets with no trades or under
  $100 traded (+26c to +28c), where the hourly "price" is a last trade from hours before that nobody could buy at.
  Where $1,000+ traded that day, the model loses: -24.6c on 433 bets decided at 21:00, -5.4c on 1,183 decided at
  any hour. Decided on the fresh hourly price but filled on that evening's real trades (`e20b_hybrid.py`): -32c (the
  evening VWAP is harsh on Yes bets, but the No bets lost too, -26c).
- What is left: on long-dated markets (yearly and "by <date>", 91+ days left) the model made +35c on 138 bets, but
  they are 11 events, too few to trust.
- The other hunt thread reached the same verdict on next-day crypto markets (its round 9: -2.4c; the model's Yes
  calls -24c).
- Verdict: the top-300 result was 2025's busiest markets (2025's sell-offs, where the crowd underpriced dips), not a
  lasting mispricing. Withdrawn from the rule; not worth a paper run on its own.

## The crypto model in the top 300 (the original find, withdrawn)

Bitcoin, Ethereum, Solana, XRP and Dogecoin markets of the kind "will it reach / hit / dip to $K by <date> / in
<month>?" in the daily top 300. At 21:00 UTC: S = Binance's 21:00 close, σ = the last 30 days of hourly returns,
annualised; a driftless random walk touches K before the deadline with chance 2 x P(Z > |ln(K/S)| / (σ √τ)) (the
reflection principle). Markets already touched are skipped. Where the model and the crowd differ by 10c or more, buy
the side the model favours, 2% of the account, once per market, hold to the end.

| Check (reach/dip markets, model 10c+ off, first such day per market) | Bets | Per $1 (95% range, resampling events) | Before / after Aug 2025 |
|---|---|---|---|
| As built: 30-day volatility, the 21:00 close | 257 (86 lost) | +17.7c (+4.7 to +33.1) | +15.7c / +21.7c |
| dips ("dip to / fall to $K") | 89 | +44.9c (+17.6 to +76.1) | +48.9c / +40.1c |
| reaches | 168 | +3.3c | +2.1c / +6.4c |
| 90-day volatility | 259 | +15.5c (+2.4 to +29.7) | +12.9c / +20.2c |
| 7-day volatility | 299 | +0.1c | -5.3c / +10.8c |
| spot = the day's average before 21:00 (like-for-like with the crowd's price) | 218 | +11.0c | +8.9c / +15.2c |
| spot and price both 21:00-24:00 (like a live run) | 167 | +20.0c (-2.1 to +42.8) | +15.1c / +32.6c |
| the same 239 bets on time / filled a day late | 239 | +20.0c / +29.8c | +18.1c, +11.3c / +23.7c, +66.7c |
| without the 5 biggest wins | 252 | +6.5c | |
| the strategy lab's pre-registered N10 as written (BTC + ETH, "above on date" and "reach by date"), m = 10c | 343 | +11.2c (+1.2 to +22.6) | +8.0c / +19.9c |
| N10, m = 5c | 507 | +5.5c (-6.0 to +21.0) | -1.2c / +23.3c |
| no model: buy Yes on every dip market | 247 | -29.5c | |
| "above / below on a date" markets, same model | 185 | +1.4c | -1.4c / +41.5c (12) |

- Lumpy: 2025 carried it (164 of 257 bets, +23.3c); by quarter 2024Q3 -10.8c, 2025Q1-Q4 +19c to +37c, 2026Q2 -61c
  (6 bets). In 2026 only 25 bets (+3.1c). Biggest win: "Solana dip to $140 by Feb 28 2025", Yes bought at 9c.
- The 10c threshold and "reach/dip only" were chosen after seeing both periods, and it was never a pre-registered
  survivor (the strategy lab's Holm bar across 202 variants is p < 0.00025). The wide test above settles it.

## Stress tests of the withdrawn rule (crowd rule + crypto model + "which one?" favourites)

| | Whole / from Aug 2025 | Crowd rule |
|---|---|---|
| As is | $623 / $226 | $310 / $163 |
| Spread and fees doubled | $514 / $212 | $273 / $157 |
| Crypto model on 90-day volatility | $674 / $228 | |
| Crypto model on the day's average spot | $407 / $195 | |
| Crypto model like a live run (21:00-24:00) | $456 / $216 | |
| Without the crypto model's 5 biggest wins | $429 / $192 | |
| Each year's entries alone ($100 each 1 January): 2023 / 2024 / 2025 / 2026 | $118 / $126 / $364 / $116 | $117 / $121 / $213 / $108 |
| Luck, 200 resamples of whole events: 5% / median / 95% | $283 / $632 / $1,097 | $153 / $290 / $482 |
| One bet per market instead of one per engine | $517 / $211 | |

`results/e16.txt` also prints that rule with every crypto bet filled a day late ($1,089). Ignore it: that version
silently drops the bets whose market resolved overnight (mostly losers for the side it bought), which flatters it.
`e16b_late.py` compares the same 239 bets on time and a day late.

## What did not beat the rule

| Idea | Result |
|---|---|
| The crypto volatility model on every crypto price market | -3.8c per $1 (2,311 bets), 2026 -10.4c; see the wide test |
| The rule on the top 300 instead of the top 100 | +0.9c vs +3.2c per $1, 0.0c after Aug 2025, $68 at the same stakes |
| More favourites on top of rule + crypto (one bet per market: $506) | other yes/no 80-97c $378 (they take crypto markets before the model can), 97c+ top 100 $494, 97c+ rank 101-300 $376 (but the drop since Aug 2025 falls to -11%), all of them $359; brand-new markets 90c+ and multi-outcome No 65-97c 31-90 days out also cost money (`e11_layers.py`). Kept: "which one?" favourites. Left out: "by date" markets the rule's labels missed ($532, no gain after Aug 2025; it would change the rule itself). Bought and held, 97c+ favourites hog cash; as PR 64's sleeve (sold when the rule needs cash) they pay |
| Favourites in crypto price markets (daily, weekly, monthly), 80-99.9c | -0.6c to +0.1c per $1 by price band; only daily markets at 97c+ make anything (+0.5c to +0.9c, 767 bets), and that is the spread: the dropped overnight lead above |
| Cells picked on the dev period from a type x side x price x days-left map | +2.3c after Aug 2025, $114 from Aug 2025 (-21%) |
| A learned model (logistic regression on the dev period: price, side, type, area, days left, liquidity) | +0.3c to -5c per $1 after Aug 2025, worst drops -50% to -68%; games ruin it |
| Momentum (the favourite rose or fell 5-10c+ in a week) | flips sign between periods; the underdog after a 10c+ rise loses 18c in both, but the favourite then makes only +2c |
| Short-dated favourites (`e30_short.py`, `e30b_short_half.py`): "by date" and other yes/no markets in the top 100, the 80-97c favourite 1-7 days before the end, on top of the recommended rule | 300 bets, +2.2c per $1 (95% -2.7 to +8.0), 23 lost; by year -0.1c / +4.2c / +1.4c / +0.5c. The account reads $902 but the worst drop deepens to -25% ($702 and -20% at half stakes), so it fails the bar written first, and its edge per bet is not established |
| Bigger stakes for "which one?" favourites (1 loss in 125), or smaller ones for the crowd rule (`e31_engine_stakes.py`) | which-one x1.5: $622, x2: $685, but the drop since Aug 2025 deepens (-17%, -18% vs -16%); crowd rule x0.75: $544, less money since Aug 2025. Fails the bar written first; 125 bets are too few to trust a bigger stake |
| One event's cap: the main bets' open stakes in one event at most 15% (or 10%) of the account (`e32_event_cap.py`) | 15%: $571, less money since Aug 2025 ($202 vs $209); 10%: $476, though its drop since Aug 2025 halves (-9%). Fails the bar |
| A volume-rank filter on the main bets (`e33_rank.py`) | no stable pattern: the crowd rule's top-25 markets made +0.6c before Aug 2025 and +13.9c after; ranks 51-75 were the steadiest (+6.5c / +6.2c) |
| Deadline ladders: price "by March" off "by June" with a constant hazard | loses both ways (-17c to -30c): the crowd's near-term premium is information |
| News jumps (a 10c+ / 20c+ move in a day, on 3x or on light volume): follow / fade | following makes -13c to +2c; fading loses on heavy volume (-10c to -93c), and the few positive cells on light volume are small and noisy |
| Resolution layer (97c+ in the last 2 days or after the deadline) | +0.4c, 0.0c after Aug 2025 |
| Mention markets, sports match winners | nothing that holds in both periods |
| Quarter-Kelly stakes on the crypto bets | $357, worst drop -42% |
| The rule skipping crypto markets the model disagrees with | the skipped bets still made +1.1c: $553 vs $623 |

## Caveats

- Fills are the evening's VWAP after 21:00 UTC (the experiment's timing); a live run trades the book at one moment.
- Prices end 4 Oct 2026; bets still open count at their last price.
- Taker fees (rate x p x (1-p), 1% on crypto markets) are charged from 30 Mar 2026; spreads always.
- The cash sleeve's sales are modelled at 0.2c under the day's mark; the real cost is the book at that moment.

## Rerun

Data: `/mnt/project-files/poly-history/` (the crowd-rule experiment's shared data), Binance's public hourly prices,
and for the wide test Polymarket's gamma API (events) and CLOB price history (hourly prices).

```
python -I get_klines.py BTCUSDT ETHUSDT SOLUSDT XRPUSDT DOGEUSDT   # klines/ (~2 min)
python -I e1_universe.py      # cands300.parquet: every top-300 (market, day) with the 21:00 decision price and the fill
python -I e4_crypto.py        # crypto_cands.parquet: the model on every crypto price market-day
python -I official_bets.py $W official_bets.parquet   # the crowd rule's 567 bets; W = the crowd-rule work dir
python -I e15_final.py; python -I e16_stress.py       # the parts and the withdrawn rule (e15_variants.pkl)
python -I e21_stack.py; python -I e21b_stack_checks.py; python -I e21c_costs.py; python -I chart_data2.py   # the recommended rule
python -I e22_night.py <dir>/touch_events.jsonl; python -I e22b_night_hourly.py   # the overnight lead (after e17 and e20)
python -I fetch_above_events.py <dir>/above_events.jsonl; python -I e23_above.py <dir>/above_events.jsonl <dir>/touch_events.jsonl
python -I e24_weekend.py <dir>/touch_events.jsonl
python -I e25_hours.py   # after e20
python -I e26_live_books.py <new dir>; python -I e26b_read_books.py <that dir>   # live books, the night you run it
python -I e26d_real_ask.py <dir>/touch_events.jsonl   # after e17 and e20
python -I e27_live_spreads.py <new dir>; python -I e27b_live_costs.py   # live spreads of the top 300; the rule at them
python -I e28_recycle.py; python -I e28b_recycle_checks.py; python -I e28c_recycle_luck.py; python -I e28d_recycle_costs.py
python -I chart_data3.py   # the final chart's curves (then new_chart3.html + shot.js)
python -I e29_stakes.py; python -I e30_short.py; python -I e30b_short_half.py
python -I e31_engine_stakes.py; python -I e32_event_cap.py; python -I e33_rank.py; python -I e34_sale_order.py
python -I fetch_touch_events.py <dir>/touch_events.jsonl          # the wide test: every crypto price event (~10 min)
python -I e17_wide.py <dir>/touch_events.jsonl; python -I e19_seasonal.py <dir>/touch_events.jsonl
python -I fetch_hist.py <dir>/touch_events.jsonl <dir>/hist.jsonl  # hourly prices of the 2026 markets (~12 min)
python -I e20_intraday.py <dir>/touch_events.jsonl <dir>/hist.jsonl
python -I e20b_hybrid.py <dir>/touch_events.jsonl; python -I e20c_stale.py   # fills on real trades; the stale-price split
```

`W` is nothing_ever_happens' work dir: `daily_market_v2.parquet`, `universe100.parquet`, `gamma/{markets,event_markets}.parquet`
(poly-history's `markets.parquet` and `event_markets.parquet`) and `labels/` (poly-history's `neh_labels/*.jsonl`).
Each `e*.py` prints one experiment; its output is in `results/`. `hunt.py` is the engine (same timing and costs as the
crowd rule), `crypto_model.py` the model, `layers.py` the parts of the rule, `sleeve.py` the account with a cash
sleeve (and overnight bets), `recycle.py` the same account with recycling, `wide.py` the wide test's markets and windows.
