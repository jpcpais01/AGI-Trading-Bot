# Good Man Theory: the pre-registered test

Fixed on 2026-12-06 at about 23:45 UTC, before any score or return was computed. The rules below are not changed
after the run; anything added later is labelled as an extra.

## The idea (João, 2026-12-06)
People choose a partner, a car or a restaurant the same way: first "can I afford it?" (money, a gate), then is it
trustworthy, smart, forward-looking and good-looking. Once the money is good enough, the rest decides ("90% of women
would pick a handsome smart man with 5M dollars than a 10M dollars ugly strange man"). If investors choose stocks
like that, ranking stocks by how good a "man" they are should show up in returns. In decision science this is
satisficing (Herbert Simon, 1956): a "good enough" cutoff on the must-have, then a choice on everything else.
Nothing is fitted to returns: the measures and the equal weights are chosen here, from the idea alone.

## Universe and dates
- Point-in-time S&P 500 members with their GICS sectors: `../name_beauty/data/broad/universe.csv`.
- Formation at each month-end from 2023-03-31 to 2026-10-31; each ranking is held for the next month, April 2023
  to November 2026 (44 months). Returns are total returns from Yahoo's adjusted closes at month-ends.
- Point in time: a fiscal year's accounts are used from 90 days after its fiscal year end. A company with no usable
  accounts that month is left out of that month's ranking (and of its equal-weight benchmark).
- Why not 2022: Yahoo's accounts start with fiscal 2022, published in early 2023. Using them earlier would mean
  knowing a year of results in advance.

## The five grades
Each measure is a percentile (0 to 1) within the company's GICS sector that month, among the ranked members. A grade
is the mean of its measures' percentiles; a missing measure is skipped. Only the company's own accounts and its name
go in, never its share price.

| Grade | Question | Measures (direction) |
|---|---|---|
| Money (the gate) | Can he afford it? | pretax margin = PretaxIncome / TotalRevenue (higher); free cash flow margin = FreeCashFlow / TotalRevenue (higher; OperatingCashFlow + CapitalExpenditure if FreeCashFlow is missing); net cash = (cash and short-term investments, else cash, minus TotalDebt) / TotalAssets (higher) |
| Trust | Is he safe? | accruals = (NetIncome - OperatingCashFlow) / TotalAssets (lower); dilution = 12-month change in split-adjusted shares outstanding (lower: buybacks rank best); leverage = TotalDebt / TotalAssets (lower) |
| Wisdom | Does he do a lot with a little? | gross profitability = GrossProfit / TotalAssets (higher); return on assets = PretaxIncome / TotalAssets (higher) |
| Vision | Is he building the future? | reinvestment = (ResearchAndDevelopment, 0 if not reported, + abs(CapitalExpenditure)) / TotalRevenue (higher); sales growth = TotalRevenue / the previous fiscal year's - 1, once two years are usable (higher) |
| Looks | How does he sound? | the round-2 beauty score: the phoneme model trained on the blind beautiful/ugly and pleasant/unpleasant word lists, applied to the company's spoken name as it was then (`../name_beauty/broad_test.py`, scale "beauty"), whatever round 2 finds (higher) |

## The scores
- **Good Man**: the gate is Money >= 0.5 (the top half of its sector). Every company that passes ranks above every
  company that fails; within each group the order is the plain mean of Trust, Wisdom, Vision and Looks.
- **Rich Man** (the control for João's 5M-vs-10M claim): the order is Money alone.
- Diagnostics only, not judged: the no-gate mean of all five grades, and each grade alone.

## Portfolios
- **Fifths within sectors**: each month, in each sector, the ranked members are split into five equal groups by
  the score. A fifth's return is the equal-weight mean of its members across all sectors. The spread is the best
  fifth minus the worst fifth.
- **The story portfolio** (reported, not judged): the 10 best men among the 100 largest US companies
  (`../name_beauty/data/top100.json`), equal weight, rebalanced monthly; a holding is kept while it stays in the top
  15 by Good Man and the top 120 by size; 10 bp per dollar traded. Compared with QQQ, SPY and the equal-weight top
  100 from April 2023.

## Win condition: all four must hold
1. The within-sector Good Man spread averages above zero with a Newey-West t (3 lags) of at least 2.0 over the 44
   months.
2. The spread is positive in both halves: April 2023 to January 2025, and February 2025 to November 2026 (22 months
   each).
3. The spread beats at least 95% of 1,000 placebo runs in which the Good Man ranks are shuffled within each sector
   every month.
4. The Good Man best fifth returns more than the Rich Man best fifth over the 44 months.

Anything less is reported as no edge.

## Known in advance
- 44 months is short: a real but modest edge (a few percent a year) may well fail t >= 2.
- Sectors are today's GICS sectors, not the ones each company had at the time.
- Members that left the index without usable Yahoo data are missing; the count is reported.
- The closest published cousin is AQR's Quality Minus Junk (Asness, Frazzini and Pedersen, 2019: profitability,
  growth, safety and payout). Good Man's new parts are the money gate and the looks.
