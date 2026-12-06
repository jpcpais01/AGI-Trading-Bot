# Do beautiful company names beat the market? (backtest, 2026-12-06)

João's idea: hold the 10 best-sounding companies among the 100 most valuable US companies, since 2022, with a
small buffer so names don't flip in and out. Backtest only; nothing here trades.

## Method
1. **Blind word lists.** A fresh agent with no project files in its context (checked: it saw no CLAUDE.md) and told
   nothing about stocks wrote the 1,000 most beautiful-sounding and 1,000 ugliest-sounding words in the world,
   "judged by sound alone" (`data/words_beautiful.txt`, `data/words_ugly.txt`).
2. **Sound model** (`beauty.py`). Letters only, never meanings: character 1-4 grams with word edges plus simple
   sound features (vowels, liquids, nasals, plosives, clusters, syllables), logistic regression. 10-fold
   cross-validated AUC on unseen words: **0.938** (letters alone 0.936, sound features alone 0.895, a small neural
   net 0.933). It tells the agent's beautiful words from its ugly ones 86% of the time.
3. **Names** (`names.csv`). The name a company goes by (Eli Lilly, Palantir, Meta), acronyms said as letters
   (AMD = "ay em dee"), renamed companies scored by the name they had at the time (Anthem, Raytheon, General
   Electric, Schlumberger, MicroStrategy). Score = letter-weighted mean of each spoken word's log-odds.
4. **Universe** (`fetch_data.py`, `build_universe.py`). Every S&P 500 member since Nov 2021 (point-in-time list) plus
   big US companies outside the index (SpaceX, Anthropic, Strategy, Snowflake, Cloudflare...). Market cap = the share
   count known at the time x price, every month-end; the top 100 is ranked point in time (155 companies qualify at
   some point). Delisted names (Activision, Pioneer, Hess, Twitter...) have no Yahoo data, but none was ever large
   enough for the top 100, and none would have ranked in the top 10 by sound.
5. **Rules** (`backtest.py`). Each month-end: the 10 best-sounding of the top 100, equal weight. Buffer: a holding
   stays while it is in the top 15 by sound and the top 120 by size. 10 bp on every dollar traded. Total returns.
6. **Placebo.** The same rules with a random, fixed score per company, 1,000 times.

## Results, Dec 31, 2021 to Dec 4, 2026

| | Total | CAGR | Max drawdown | Sharpe (vs T-bills) |
|---|---|---|---|---|
| Beautiful 10 | +96% | 14.7% | -25.8% | 0.57 |
| Equal-weight top 100 | +64% | 10.6% | -24.3% | 0.46 |
| QQQ | +69% | 11.3% | -34.8% | 0.40 |
| SPY | +63% | 10.5% | -24.5% | 0.43 |
| Ugly 10 | +24% | 4.5% | -26.6% | 0.11 |
| Beautiful 10, formal names | +72% | 11.6% | -20.9% | 0.48 |
| Beautiful 20 | +60% | 10.0% | -27.6% | 0.40 |

- vs the equal-weight top 100: +0.41%/month, t = 0.95, ahead in 30 of 59 months.
- Placebo: random-name baskets beat it 14% of the time (90% of them land between 2.4% and 17.0% a year).
- Across the whole top 100, sound has no link to next month's return: rank correlation +0.001 (t = 0.08).
- Two stocks did the work: AMD and Eli Lilly. Without them the same rules make 8.4% a year, below the market.
- The basket barely trades (2 swaps in 5 years: Palantir for American Tower in Sep 2025, Arista for ServiceNow in
  Apr 2026), so this is one 10-stock draw, which is why luck dominates.

**Verdict: no edge.** The beautiful basket won, but by luck of the draw (Eli Lilly and AMD), not by sound.

Holdings now (Nov 30 rebalance, unchanged at Dec 4): Eli Lilly, Danaher, Salesforce, Amazon, AMD, Visa, IBM, Deere,
Palantir, Arista.

## Reproduce
```
pip install yfinance scikit-learn matplotlib
python fetch_data.py && python build_universe.py && python beauty.py && python backtest.py 1000
python chart.py chart.png "<title>" "<subtitle>"
```
