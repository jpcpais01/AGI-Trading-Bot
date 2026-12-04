# Investing on the world model's forecasts: the test, written before it was run

**Question.** If every December you had bought the stock markets of the countries the world model said would
improve most, using only what was known at the time, would you have beaten simply holding every country?

**Returns.** S&P Global Equity Indices, yearly % change in US dollars (World Bank series CM.MKT.INDX.ZG), price
only, about 80 countries, 1997–2025. Saved in `world/data/equity_returns.csv`.

**Forecasts.** The world model's rolling backtest (the average of the trees and the neural model). The forecast
for origin year T is made in December of T+1 by models trained only on what was published by then.

**Timing.** Buy at the end of December of T+1, hold through December of T+2, rebalance once a year. Origins
1995–2023, so the investment years are 1997–2025 (29 years).

**Signals**, ranked across countries each year (the first is the main test):

1. *Better world* (main): the forecast rise in the country's overall score (nine dimensions, equal weights,
   0–100) over the next three years, from the year in progress to three years beyond it.
2. *Growth, next year*: forecast growth of income per person in the investment year.
3. *Growth, next three years*: forecast growth of income per person over the next three years.
4. *Naive rival*: last year's actual growth of income per person, known at the time (no model).

**Portfolio.** Each year, equal weights in the top third of countries by the signal. Benchmark: equal weights in
every country with a return that year. Also reported: the bottom third. No trading costs and no dividends; both
affect the portfolio and the benchmark alike, roughly.

**Verdict rule.** A signal works if its top third beats the benchmark on average with a t-statistic above 2 over
the 29 years and in at least 60% of the years. Four signals are tested; the main one is the first. Everything is
reported, failures included.

**Reported.** The average yearly return of the top third, the benchmark and the bottom third; the average excess
and its t-statistic; the share of years won; the median excess (robust to a hyperinflation year); the growth of
$100.
