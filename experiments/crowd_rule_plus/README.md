# Crowd rule plus: hunting for strategies that beat the crowd rule

João (2026-12-04, 22:47-22:49 UTC): find strategies that beat the crowd rule, "it can be anything", until 2 AM, as a
friendly battle with the other hunt thread (`experiments/strategy_hunt/`, PR 64). Research only: no orders, nothing
here touches the desk, the Polymarket council or their journals.

## The result

**Recommended: the crowd rule, unchanged, plus "which one?" favourites, plus the other hunt thread's cash sleeve
(PR 64): $100 -> $487 (worst drop -19%) against the crowd rule's $310; entries from Aug 2025 only: $203 against
$163.** It beats the rule in every calendar year, with the same worst drop.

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

One $100 account (daily marks, cash-limited, as in crowd_search); each engine keeps its own first bet per market and
the sleeve skips the other two's markets.

| $100 account, after spread and fees | Whole period (Jan 2023 - Dec 2026) | Entries from Jan 2024 | Entries from Aug 2025 |
|---|---|---|---|
| Crowd rule | $310 (worst drop -19%) | $265 (-20%) | $163 (-15%) |
| + "which one?" favourites | $392 (-19%) | $335 (-19%) | $177 (-17%) |
| + cash sleeve | $409 (-19%) | $347 (-19%) | $192 (-14%) |
| **+ both (recommended)** | **$487 (-19%)** | **$413 (-19%)** | **$203 (-16%)** |
| + both + the crypto model (withdrawn) | $729 (-22%) | $612 (-22%) | $258 (-19%) |

Checks of the recommended rule (`e21_stack.py`, `e21b_stack_checks.py`, `e21c_costs.py`):

| | Recommended | Crowd rule |
|---|---|---|
| Calendar years 2023 / 2024 / 2025 / 2026 | +13% / +46% / +137% / +26% | +12% / +26% / +102% / +9% |
| Each year's entries alone ($100 each 1 January) | $118 / $139 / $245 / $125 | $117 / $121 / $213 / $108 |
| Luck, 120 resamples of whole events: 5% / median / 95% | $234 / $429 / $733 | $153 / $290 / $482 |
| Sleeve sales 1c / 2c under the market | $424 / $353 | |
| Spread, fees and sale cost all doubled: whole / from Aug 2025 | $398 / $190 | $273 / $157 |

The sale price is the sleeve's weak point, as PR 64 found: sell with a limit at the bid (97c+ books usually quote
0.1-0.3c wide), never into an empty book. The cash sleeve here is a rebuild, not PR 64's code: on this engine it
takes the crowd rule to $409 where PR 64's own evaluator gets $432.

Independent check: PR 64 ran the "which one?" favourites through its own engine, pre-registered
(`experiments/strategy_hunt/round16.py`): 129 bets, +4.96c per $1 (+3.11 to +6.17), held out +6.19c (21 bets), 1
lost; crowd rule + "which one?" + its sleeve $472 / $389 / $195 (whole / from Jan 2024 / from Aug 2025) against its
crowd rule + sleeve $432 / $356 / $190.5. So the two finds stack on both engines. Its sleeve costs measured on the
tape (sales 0.12c under the day's VWAP, buys 0.14c over) sit between this README's base case (sales 0.2c under, buys
at 0.05c) and the doubled-cost check.

Chart: `/mnt/project-files/crowd-rule/stacked_rule_pnl.png` (built by `chart_data2.py` + `new_chart2.html` +
`shot.js`).

## A lead, not added: overnight crypto favourites

Daily "What price will <coin> hit on <date>?" markets (they run from 2026): at 21:00 UTC buy the side priced
97-99.9c, once per market; it resolves by the next morning, so the cash comes back every day (`e22_night.py`).

- 767 bets, +0.72c per $1 (+0.38 to +1.02), 1 lost, about 4 a night; by quarter of 2026 +0.68c / +0.69c / +0.77c.
  On the hourly prices (`e22b_night_hourly.py`) every month from March to October 2026 is positive (+0.47c to
  +0.93c), and the five weeks after the daily data ends give +0.36c on 1,149 bets (5 lost). It is the longshot
  bias again: the 1-3c side of a far strike is overpriced.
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
- The capped account gain is not evidence on its own: the "above" favourites, with no edge per bet, also moved the
  capped account to $519 (path and cash-timing effects). The per-bet record is the evidence.
- Verdict: a possible story (the crowd may price a far strike as if every hour were a busy weekday, so when only
  quiet hours are left the 97c+ side is underpriced), steady per bet, and the one prediction written down first came
  out the right way, if weakly. But it is nine months of data with a fat crash tail. Paper-trade it with a 10%
  nightly cap before any money.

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
| Favourites in crypto price markets (daily, weekly, monthly), 80-99.9c | -0.6c to +0.1c per $1 by price band; only daily markets at 97c+ make anything (+0.5c to +0.9c, 767 bets): the overnight lead above |
| Cells picked on the dev period from a type x side x price x days-left map | +2.3c after Aug 2025, $114 from Aug 2025 (-21%) |
| A learned model (logistic regression on the dev period: price, side, type, area, days left, liquidity) | +0.3c to -5c per $1 after Aug 2025, worst drops -50% to -68%; games ruin it |
| Momentum (the favourite rose or fell 5-10c+ in a week) | flips sign between periods; the underdog after a 10c+ rise loses 18c in both, but the favourite then makes only +2c |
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
sleeve (and overnight bets), `wide.py` the wide test's markets and windows.
