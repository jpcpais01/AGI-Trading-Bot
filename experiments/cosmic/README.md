# Cosmic patterns vs QQQ

João (2026-12-06 23:12 UTC): find "cosmic", even crazy, patterns (moon, sun, weather, holidays, Google Trends,
primes...) that beat QQQ from 2022 to now, each with a theory behind it, and test hundreds. His design calls: one
window, Jan 2022 to now, no holdout; keep the random-calendar luck test. Research only: nothing in `desk/`, `poly/` or
the journals is touched.

## The answer

**One pattern out of 975 passed the luck filter: stay out of QQQ (in T-bills) in the weeks after US Google searches
for "mercury retrograde" rise above their average of the previous 6 weeks.**

| Jan 3 2022 to Dec 4 2026, 2 bp a side | QQQ always in | Mercury rule (in or out) | Mercury rule, 2x when in |
|---|---|---|---|
| Total return | +69% | **+262%** | +869% |
| Sharpe | 0.40 | **1.66** | 1.65 |
| Max drawdown | -35% | **-11%** | -21% |
| Time in the market | 100% | 43% | 43% |

- **Luck filter:** every signal slid against the market by every offset (1,195 random calendars); the best of all 975
  strategies matched its score (|t| 3.93) on 1.2% of them. It is the only strategy under 5% (the next is 6.6%: the same
  signal on the day leg only).
- **It held up:** t by year 2.81 / -0.33 / 1.87 / 1.42 / 2.71 (2022-2026; it lagged QQQ only in 2023); any lookback
  from 4 to 12 weeks works (8 weeks: t 5.02); fees barely matter (6.7 switches a year); it was out on all 10 of the
  worst days, and t is still 2.57 without the 20 best and 20 worst days.
- **But the older 18 years show only a weaker echo:** 2004-2021 (never used to pick it): t 1.77, Sharpe 0.78 vs 0.73,
  max drawdown -27% vs -53%, yet less money (+605% vs +1,155%, in the market 44% of the time). The astronomical
  calendar itself (retrograde plus shadow): t 3.35 in the window, 1.28 in 1999-2021.
- **What it is:** the searches follow the retrograde calendar (same side on 78% of days) and still add to it (t 2.38
  with the calendar as a control). It is not a disguised trend or volatility rule: its correlation with every plain
  market-state rule tested is at most 0.17 in size.
- **Everything else is luck-sized.** 45 strategies passed a single test at 5%, where luck alone gives about 49. João's
  first idea (buy the open, sell the close on prime days of the month): +12% over the window, t 0.30. The moon: best
  t 1.76 (moon in Scorpio). Owning only the nights would have made +52% before fees but -4% after 2 bp a side.

![The survivor](results/mercury_chart.png)

## Run it

```
python -m experiments.cosmic.run       # 975 strategies + the luck filter, ~10 s once features are cached
python -m experiments.cosmic.stress    # the survivor's stress tests (by year, lookbacks, fees, extreme days, 1999-2021)
python -m experiments.cosmic.chart     # results/mercury_chart.png
```

Iterate fast: `from experiments.cosmic import data, features; m = data.market().loc[data.WINDOW]` gives every QQQ
session with its night and day legs and what cash earned; `features.build()` gives the 300-odd daily features
(prefix `c_` known in advance, `k_` known at the previous close, `o_` known at the open). Add a `Signal` to
`strategies.catalog()` and rerun: the luck filter covers every strategy in the catalog.

## Data

- Yahoo, the only market source the cloud box reaches: QQQ and the 13-week T-bill are committed; the side series
  (SPY, VIX curve, TLT, gold, copper, 10-year yield, yen, Bitcoin, Nikkei, Hang Seng, KOSPI) download on first use.
- Pulled through the built-in browser on João's computer (committed, since the cloud box cannot reach them): NYC
  weather (Open-Meteo), Kp, sunspots and F10.7 (GFZ Potsdam), Google Trends (16 US terms weekly 2021-2026; "mercury
  retrograde" chained weekly 2004-2026), Wikipedia pageviews (20 articles), FRED net liquidity, BLS release dates,
  mega-cap earnings times (SEC EDGAR 8-K filings). FOMC dates are written into `features.py` from federalreserve.gov.
