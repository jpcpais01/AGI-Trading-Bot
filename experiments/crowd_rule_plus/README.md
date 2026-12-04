# Crowd rule plus: hunting for strategies that beat the crowd rule

João (2026-12-04, 22:47-22:49 UTC): find strategies that beat the crowd rule, "it can be anything", until 2 AM, as a
friendly battle with the other hunt thread (`experiments/strategy_hunt/`, PR 64). Research only: no orders, nothing
here touches the desk, the Polymarket council or their journals.

## The result

**The new rule = the crowd rule, unchanged, plus two add-ons.**

1. **The crowd rule** (`nothing_ever_happens/crowd_search.py`'s best version): the crowd's 80-99c favourite on "will X
   happen by <date>" markets in the top 100, bought once 8-30 days before the deadline, held to the end; 10% of the
   account on a Yes favourite, 5% on a No one. Rebuilt with its own engine (`official_bets.py`): 567 bets, $100 -> $310.
2. **The crypto volatility model** (the find). Bitcoin, Ethereum, Solana, XRP and Dogecoin markets of the kind "will
   it reach / hit / dip to $K by <date> / in <month>?" in the daily top 300. At 21:00 UTC: S = Binance's 21:00 close,
   σ = the last 30 days of hourly returns, annualised; a driftless random walk touches K before the deadline with
   chance 2 x P(Z > |ln(K/S)| / (σ √τ)) (the reflection principle). Markets already touched are skipped. Where the
   model and the crowd differ by 10c or more, buy the side the model favours, 2% of the account, once per market,
   hold to the end.
3. **"Which one?" favourites.** Multi-outcome markets in the top 100: the crowd's favourite at 90-97c, 8-30 days
   before the end, 10% Yes / 5% No (picked from the dev-period map, `e2_map.py`).

One $100 account (daily marks, cash-limited, as in crowd_search); each engine keeps its own first bet per market.

| $100 account, after spread and fees | Bets | Whole period (Jan 2023 - Dec 2026) | Entries from Jan 2024 | Entries from Aug 2025 |
|---|---|---|---|---|
| Crowd rule | 567 | $310 (worst drop -19.4%) | $265 (-20%) | $163 (-15%) |
| + crypto model | 824 | $533 (-22%) | $450 (-22%) | $214 (-19%) |
| **+ crypto model + "which one?" favourites (the new rule)** | **949** | **$623 (-22.5%)** | **$527 (-22%)** | **$226 (-22%)** |
| the new rule, crypto bets at 1% | 949 | $465 (-20%) | $396 (-20%) | $202 (-18%) |
| the new rule, crypto bets at 3% | 949 | $880 (-25%) | $740 (-25%) | $261 (-25%) |

Calendar years of the account: crowd rule +12%, +26%, +102%, +9% (2023-2026); new rule +13%, +32%, +262%, +16%.

Chart: `/mnt/project-files/crowd-rule/new_rule_pnl.png` (built by `chart_data.py` + `new_chart.html`).

## The crypto model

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

- Forecasts: the model's Brier score beats the crowd's in both periods (first priced day per market: 0.1410 vs
  0.1424 before Aug 2025, 0.0914 vs 0.0986 after).
- Why it might work: touching a price before a date is about twice as likely as ending beyond it, and the crowd prices
  "dip to $K" closer to the ending chance (crypto bettors lean bullish). The side alone loses: the model picks which.
- Lumpy. 2025 carried it (164 of 257 bets, +23.3c); by quarter 2024Q3 -10.8c, 2025Q1-Q4 +19c to +37c, 2026Q2 -61c
  (6 bets). In 2026 only 25 bets (+3.1c): crypto price markets mostly left the top 300. Biggest win: "Solana dip to
  $140 by Feb 28 2025", Yes bought at 9c.
- The other hunt thread ran the same test independently (N10, its own parser) and got +12.9c at 10c, dips +39.5c,
  and called it a lead because its 5 best events hold 68% of the profit. Same lumpiness here; the checks above say
  it is not one specification or one timing assumption. It is not a pre-registered survivor: the strategy lab's Holm
  bar across 202 variants (p < 0.00025) is far above N10's. A lead to paper-trade, not a proven edge.
- The 10c threshold and "reach/dip only" were chosen after seeing both periods, so Aug 2025 on is a check, not a
  clean out-of-sample test. Every threshold from 10c up works in both periods (15c: +21.6c, 20c: +26.8c).

## "Which one?" favourites

125 bets beyond the crowd rule's, 1 lost, +5.5c per $1 (before / after Aug 2025: +5.1c / +7.1c), held ~19 days.

## Stress tests of the new rule

| | New rule: whole / from Aug 2025 | Crowd rule |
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

`results/e16.txt` also prints the new rule with every crypto bet filled a day late ($1,089). Ignore it: that version
silently drops the bets whose market resolved overnight (mostly losers for the side it bought), which flatters it.
`e16b_late.py` compares the same 239 bets on time and a day late (table above).

## What did not beat the rule

| Idea | Result |
|---|---|
| The rule on the top 300 instead of the top 100 | +0.9c vs +3.2c per $1, 0.0c after Aug 2025, $68 at the same stakes |
| More favourites on top of rule + crypto (one bet per market: $506) | other yes/no 80-97c $378 (they take crypto markets before the model can), 97c+ top 100 $494, 97c+ rank 101-300 $376 (but the drop since Aug 2025 falls to -11%), all of them $359; brand-new markets 90c+ and multi-outcome No 65-97c 31-90 days out also cost money (`e11_layers.py`). Kept: "which one?" favourites ($517). Left out: "by date" markets the rule's labels missed ($532, no gain after Aug 2025; it would change the rule itself) |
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

## Rerun

Data: `/mnt/project-files/poly-history/` (the crowd-rule experiment's shared data) and Binance's public hourly prices.

```
python -I get_klines.py BTCUSDT ETHUSDT SOLUSDT XRPUSDT DOGEUSDT   # klines/ (~2 min)
python -I e1_universe.py      # cands300.parquet: every top-300 (market, day) with the 21:00 decision price and the fill
python -I e4_crypto.py        # crypto_cands.parquet: the model on every crypto price market-day
python -I official_bets.py $W official_bets.parquet   # the crowd rule's 567 bets; W = the crowd-rule work dir
python -I e15_final.py; python -I e16_stress.py; python -I chart_data.py
```

`W` is nothing_ever_happens' work dir: `daily_market_v2.parquet`, `universe100.parquet`, `gamma/{markets,event_markets}.parquet`
(poly-history's `markets.parquet` and `event_markets.parquet`) and `labels/` (poly-history's `neh_labels/*.jsonl`).
Each `e*.py` prints one experiment; its output is in `results/`. `hunt.py` is the engine (same timing and costs as the
crowd rule), `crypto_model.py` the model, `layers.py` the parts of the new rule.
