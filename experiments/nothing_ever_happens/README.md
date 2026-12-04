# Nothing ever happens: a Polymarket backtest

João's question (2026-12-04): on Polymarket's 100 most liquid markets, at every moment, does it pay to always
bet that nothing happens? How do we pick the "nothing" side without hindsight, and does it matter when we enter?

This is a separate experiment. It does not touch the desk, the Polymarket council or their journals, and it
places no orders. Results page: https://claude.ai/artifact/251XekbMzKnb6JV9TmwzJe (a snapshot is in
`results_page.html`).

## Results (fills Dec 2022 to 4 Oct 2026, $1 per bet after spread and fees, 95% ranges resampled by market)

| Bet, entered the day a market joins the top 100 | Bets | Won | Paid | Per $1 | $100 at 1% a bet |
|---|---|---|---|---|---|
| "Nothing happens", blind (Haiku's label) | 1,516 | 70.8% | 69.5c | -6.6c (-14.5 to +5.3) | $31 |
| "Nothing happens", only when it is priced 50c or more | 1,123 | 90.4% | 87.8c | +3.3c (+1.0 to +5.5) | |
| "Nothing happens" when it is the underdog (under 50c) | 393 | 15.8% | 18.0c | -35.1c | |
| Back the crowd's favourite on the same markets | 1,511 | 87.5% | 85.1c | +2.6c (+0.3 to +5.0) | $146 |
| Any favourite, every market (games included) | 2,368 | 81.4% | 80.4c | 0.0c | $89 |
| NO on everything (the literal meme) | 2,322 | 67.2% | 65.5c | -3.8c | $35 |
| "Something happens" (the opposite of Haiku) | 1,534 | 27.8% | 29.4c | -37.3c | $1 |

"Won" and "Paid" are over the resolved bets. "Per $1" counts every bet: the ones still open when the data ends
(22 of the blind bets, mostly "by end of 2026" questions) at their market's last traded price.

- Blind, the meme loses; all of the loss comes from "nothing" tickets under 20c (the market already gave
  something 80%+, and was right 97% of the time). From 80c up, "nothing" earns what any favourite earns at that
  price: the favourite-longshot effect, not a nothing effect.
- Backing the crowd on "will X happen by date" markets is positive in every year (2023 +1.1c, 2024 +1.5c,
  2025 +4.2c, 2026 +2.5c), in both halves around Haiku's cutoff, with a next-day fill (+2.7c) and at double costs
  (+2.1c). Small and only just clear of zero.
- The bold version (bet nothing even when the crowd is scared, nothing at 10-50c) was the best band on markets
  due to end before Aug 2025 (+56c per $1, in-sample) and lost 43c per $1 after Jul 2025 (431 bets, 77 markets). The
  regex shows the same flip, so it is not Haiku's memory.
- Timing: the last week before a deadline is the worst time to bet on nothing (-9c before Aug 2025, -13c after).
  Entering 3+ months early made +42c before Aug 2025 (95% range -7c to +106c) and -7c after (-24c to +8c).
- Correction (2026-12-04): the first version of the page dropped the bets whose markets were still open and said
  months-early bets "lost after" Jul 2025 (-21c). A long-dated "by <date>" market only closes early when something
  happens, so dropping the open ones kept the losers. Counted at their last price, it is -7c, within noise of zero.
  The headline lines moved by half a cent or less, and the other before/after splits by up to 5c, none enough to
  change what they say.
- Labels: Haiku and a five-line regex pick the same side on 98.8% of 2,038 markets. The probe: Haiku says it
  remembers 43% of outcomes resolved before Feb 2025 (right 77% of those times) and 0% after Aug 2025.

## The rule both Polymarket studies point to (`crowd_rule.py`, 2026-12-04)

Back the crowd's favourite on "will X happen by <date>" markets (and Fed-style decisions, "will X stay"): when it
trades at 80-99c with 1 week to 3 months to the scheduled end, buy it once and hold it to resolution. Decided at
21:00 UTC on prices known then, the first qualifying day per market, same costs as above.

| | Bets | Won | Per $1 |
|---|---|---|---|
| The rule (80-99c, 8-90 days left) | 691, ~16 a month, held ~29 days | 94.0% | +3.3c (+1.1 to +5.2, resampling whole events) |
| Double costs / filled a day late | | | +2.8c / +3.0c |
| Entered after Jul 2025 | 189 | 95.2% | +4.2c (+0.6 to +7.3) |
| By year | 2023 +3.1c, 2024 +1.7c, 2025 +6.2c, 2026 +0.0c | | |
| The favourite was "nothing" (84%) / "something" | 578 / 113 | 93.9% / 94.7% | +2.7c / +6.0c |
| "Nothing" against the crowd (priced 1-20c), same window | 119 | 4.2% | -78c |
| Any favourite in the band and window, games included | 844 | 93.2% | +2.5c (games and other contests -0.4c) |

- "Nothing ever happens" picks the markets, not the side: the crowd's favourite pays whichever side it is.
- The band and window were picked after seeing all years (the price bands above and the fade-vs-ride thread's
  split), so even "after Jul 2025" is not out of sample. The plateau is broad: every cell of 80-99c x 1 week to 3
  months makes +2c to +5c; in the last week 95c+ favourites are priced right (+0.2c) and 50-80c ones lose (-10c).
- 2026 is flat. Its losses are Iran and Ukraine ceasefire and peace-deal markets that came true, and ladder rungs of
  one event lose together (holding one bet per event at a time cuts the return to +2.5c instead of helping).

## Finding the best version (`crowd_search.py`, 2026-12-04)

João asked whether an 85c favourite behaves like a 99c one, and for the best markets, prices and timing. The rule
cut into narrow price steps ("by date" markets, 8-90 days left; each step is its own rule, bought on the first day
the favourite trades in it):

| Favourite's price | Bets | Lost | Per $1 | By year: 2023 / 2024 / 2025 / 2026 | Per month on the money in play |
|---|---|---|---|---|---|
| 70-75c | 203 | 54 | +0.7c | +7.3 / +0.1 / +4.7 / -14.1 | +0.9% |
| 75-80c | 213 | 40 | +2.9c | -3.0 / +0.4 / +7.7 / +0.6 | +3.4% |
| 80-85c | 243 | 29 | +4.8c | +14.5 / +0.3 / +7.8 / +1.8 | +5.8% |
| 85-90c | 287 | 26 | +3.9c | -3.0 / -2.0 / +13.0 / -0.3 | +4.1% |
| 90-93c | 273 | 14 | +3.2c | -3.5 / +3.1 / +8.1 / -2.8 | +3.2% |
| 93-95c | 261 | 8 | +2.4c | +5.8 / +2.7 / +4.5 / -4.8 | +2.7% |
| 95-97c | 295 | 4 | +2.5c | +4.0 / +2.3 / +3.7 / -0.5 | +2.7% |
| 97-99c | 334 | 0 | +2.1c | +2.0 / +2.1 / +2.1 / +2.3 | +2.8% |
| 99-99.9c | 212 | 0 | +0.7c | +1.1 / +0.8 / +0.6 / +0.6 | +1.6% |

- Cheaper favourites earn more per trade on average and swing from year to year (85-90c lost a little in three of
  four years and made +13c in 2025). From 97c up the favourite never lost: 0 of 412 bets on 315 events, where the
  prices implied about 7 losses. The four losses at 95-97c (Khamenei out by 28 Feb 2026, a Russia-Ukraine ceasefire
  by 31 May 2026, a Bitcoin all-time high by 31 Mar 2024, the TikTok ban by 30 Apr 2024) each spent only 1-4 days
  in the band.
- Other cuts of the rule (per $1, bets): area: economy +9.2c (25, all won; 11% chance of that with no edge),
  politics +5.0c (188), crypto +3.1c (242), geopolitics +1.0c (200); gaps this large between areas come from luck
  26% of the time. The favourite is Yes +6.8c (152) vs No +2.3c (539), ahead in every year; it rose 3c+ in the
  past week +5.0c (268) vs moved less than 3c +0.8c (178); volume rank 51-100 +3.9c (476) vs the top 50 +1.5c;
  markets under two weeks old +4.2c (321) vs older +2.5c. All are cuts after seeing the data, none tested out of
  sample.
- Selling when the favourite reaches 97-99c frees the money sooner but gives up the last cents: it helps the
  8-90-day rule at 5% a bet ($215 vs $186 at 99c) and not the 1-4-week version ($224 vs $229).

**The honest test (walk-forward).** Each January from 2024 the script picks the best of ~3,900 settings ("by date"
or all markets x 41 price bands x 24 days-left windows x as is or without the areas that lost money) using only
the markets due to end before that January, runs the pick on that year's entries and compares it with the fixed
rule on the same entries:

| Picked for | 2024-2026 per $1, picks / rule | $100 at 5% a bet from Jan 2024, picks / rule |
|---|---|---|
| the most money (5% a bet) | +2.0c / +3.3c | $153 (worst drop -27%) / $180 (-15%) |
| the most per trade | +1.2c / +3.3c | |
| the most per day | +1.9c / +3.3c | |
| the most money, from a small menu (6 bands x 3 windows x areas) | +3.3c / +3.3c | $167 / $180 |

The best setting in hindsight changes every year (2024: "by date" 70-99.9c 1-30 days; 2025: all markets 85-99c
1-90 days; 2026: all markets 70-85c 4-14 days). Tuning to the narrow cells fits luck; the small menu picks the
plain rule, or the plain rule minus whichever area lost last, and gains nothing.

**The versions worth running** (in-sample; $100 staking a share of its equity on each bet when it has the cash,
marked daily, Jan 2023 to Dec 2026, open bets at their last price):

| | Bets | Per $1 (late fill / double costs) | 2% a bet | 5% a bet | 10% a bet |
|---|---|---|---|---|---|
| The rule: 80-99c, 8-90 days | 691 | +3.3c (+3.0 / +2.8) | $154, worst drop -7% | $186, -15% | $128, -43% |
| Best version: 80-99c, 8-30 days | 567 | +3.7c (+3.4 / +3.3) | $151, -7% | $229, -16% | $209, -35% |
| Steady: 97-99.9c, 8-90 days | 412 | +1.8c (+1.8 / +1.7) | $116, -1% | $143, -2.5% | $178, -5% |

- Buying 1-4 weeks out is a judgement: the money comes back in ~20 days instead of ~29, so fewer bets wait for
  cash (31 skipped vs 134), but year by year it is mixed (+1.8c, +3.1c, +6.0c, +1.0c vs the rule's +3.1c, +1.7c,
  +6.2c, +0.0c). 5% a bet is the sweet spot; at 10% the losing streaks of 2023-24 took the account down 35-43%.
- The steady version has never seen a loss. One would cost ~10% of the account at 10% a bet, and its smooth curve
  says nothing about how often that happens.

Rerun: `python -I crowd_search.py $W $W/crowd_search.json` (~2.5 minutes; reads the fade-vs-ride area labels,
`poly-history/fade_vs_ride/market_labels.parquet`, or `--labels PATH`).

## Pipeline

| Step | Script | Output |
|---|---|---|
| 1. Every fill since the CLOB launch, rolled up per market and UTC day | `fetch_daily.py` | `daily_market_v2.parquet` (7.1M market-days, 2.44M markets, $45.0B traded) |
| 2. The daily ranking by trailing 7-day volume | `universe.py` | `top300.parquet`, `universe100.parquet` (top 100, at least $10k of 7-day volume: 102,596 market-days, 11,016 markets) |
| 3. Wording, outcomes and multi-outcome events from Polymarket's gamma API | `fetch_markets.py` | `markets.parquet`, `event_markets.parquet` |
| 4. Units and the "nothing happens" labels | `label.py units`, `label.py haiku` | `units.jsonl`, `labels_rules.jsonl`, `labels_haiku.jsonl` |
| 5. The leakage probe | `label.py probe` | `probe.jsonl` |
| 6. The backtest | `backtest.py` | `results.json`, `bets.parquet` |
| 7. The numbers on the results page | `analyze.py` | `page_data.json` |

```
python -I fetch_daily.py   $W/daily_market_v2.parquet --revision 73bc1adc43b05709d2cde3bf41ef4111eda3f4fc
python -I universe.py      $W/daily_market_v2.parquet $W
python -I fetch_markets.py $W/top300.parquet $W/gamma
python -I label.py units   $W/gamma/markets.parquet $W/gamma/event_markets.parquet $W/universe100.parquet $W/labels
python -I label.py haiku   $W/labels --batch 40 --workers 6
python -I backtest.py      $W $W/labels/truth.json          # writes the resolved outcomes the probe needs
python -I label.py probe   $W/labels $W/labels/truth.json --n 150
python -I backtest.py      $W $W/results.json
python -I analyze.py       $W $W/page_data.json
```

The shared copies of the data (daily rollup, ranking, gamma metadata) are in the project files under
`poly-history/`.

## Design

- **Data.** Fills: Hugging Face `SII-WANGZJ/Polymarket_data` (MIT), `quant.parquet`, every on-chain fill from
  2022-11-21 to 2026-10-04 23:59:59 UTC, V1 and V2 exchanges, prices restated as the YES price. DuckDB reads only
  the needed columns over HTTP. Metadata and outcomes: gamma, pulled 2026-12-04 (closed, open, archived and
  voided markets alike, so the dead ones are in).
- **Universe, without hindsight.** On day d the universe is the top 100 markets by 7-day volume through day d-1
  (and at least $10k of it). A multi-outcome event counts as one unit; its outcomes are all its markets.
- **Timing.** Decisions at 21:00 UTC on day d with what is known then (the wording, and for the favorite lines the
  latest price: the VWAP of the fills before 21:00). The market must be open at 21:00. The order fills at the VWAP
  of that evening's fills after 21:00 (at least $100 of them), else the next day's VWAP (up to 3 days on). The
  `lag1` lines fill a full day later. An earlier version decided on the same evening's VWAP it filled at; for fast
  markets (games) that peeked at the evening's price path and made "buy the favorite" look several times better
  than it is.
- **Prices you can trust.** A day with under $100 traded is treated as a day without fills, and an evening needs
  $100 traded to set a fill or a mark (else the day's VWAP). Without this, single stray fills (a 20c print in a
  99.8c market) marked $1 lottery tickets at 250x for a day and put fake spikes in the account curves.
- **Costs.** Half a tick of spread (0.5c; 0.05c below 4c or above 96c) plus Polymarket's taker fee from 2026-03-30:
  shares x rate x p x (1-p), rate 0 to 0.05 by category (geopolitics free). Shown at x0, x1 and x2.
- **Labels (which side is "nothing").** Three labellers, all blind to prices and outcomes:
  - `rule_no`: the literal meme. NO on every Yes/No market, and NO on every outcome of a multi-outcome event.
  - `rule_sq`: a few lines of regex. NO on "will X happen", YES on "will X remain / stay / still", the "no change /
    none / 0" outcome of an event; games skipped.
  - `haiku`: Claude Haiku 4.5 (`claude-haiku-4-5-20251001`; reliable knowledge to Feb 2025, training data to
    Jul 2025), the oldest model still served here, run headless through the Claude Code CLI, which reports the
    model that answered. It sees the question, the outcome names and two dates. It sorts each unit into
    deadline / persistence / decision (has a nothing side), mention (a separate line) or contest (no nothing side:
    games, elections, price-on-a-date).
  - Benchmarks: `favorite` (the side priced above 50c, or an event's top outcome), `fav_sq` (the favorite on the
    same units as haiku), `anti` (the opposite of haiku: "something happens").
- **Entry rules.** `join` (the day a unit enters the top 100), `t30` / `t7` / `t1` (that many days before the
  scheduled end, if it is in the top 100 then), `daily` ($1 every day it is in the top 100).
- **Leakage.** Labels come from the wording, but a model that remembers outcomes could still lean. Two checks: the
  probe (does Haiku say it remembers, and does it guess old results better than new ones?), and every number split
  around Haiku's cutoff: markets due to end before Aug 2025 against bets entered after Jul 2025 (Haiku cannot know
  those outcomes).
- **Metrics.** ROI per $1 bet with 95% intervals resampled by unit (bets on one market move together); the edge
  (win rate minus price) by entry price; a $100 account that stakes 1% of equity per signal, marked daily; the
  biggest losses.
- **Open markets.** A bet whose market is still open when the data ends counts at that market's last traded price
  less half the spread (win rates use resolved bets only). "Before the cutoff" means scheduled to end before it, not
  closed before it. Both choices avoid the same trap: a long-dated market that closes early is usually one where
  something happened, so selecting on the close, or dropping the still-open ones, keeps the losers of "nothing".

## Caveats

- No fills after 2026-10-04, so nothing is entered after that; outcomes of markets that resolved later come from
  gamma (pulled 2026-12-04). Markets still open then are valued at their last traded price.
- End dates are gamma's final ones; a market whose end date was moved is anchored to the moved date.
- Prices are traded prices (VWAPs), not quotes. Our $1 bets would not move these markets; a large account would.
- Not modelled: liquidity rewards, holding rewards, interest on idle cash, UMA disputes beyond their final result.
