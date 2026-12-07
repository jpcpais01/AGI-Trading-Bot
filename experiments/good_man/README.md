# Good Man Theory

João's idea (2026-12-06): rank a stock the way people choose a partner, a car or a restaurant. Money first, as a
"good enough" gate, then trust, wisdom, vision and looks. The rules of version 1 were fixed in `PREREG.md` before
anything ran.

Files: `fetch_accounts.py` (Yahoo yearly accounts for every S&P 500 member since Dec 2021), `test.py` (grades,
fifths within sectors, placebo, the story portfolio), `chart.py` (the two charts).
Run: `python3 fetch_accounts.py && python3 test.py 1000 && python3 chart.py a.png b.png`.

## The bar
The win condition in `PREREG.md` is a basic goal, not a gate (João, 2026-12-06 23:40 UTC): a version that misses it
is worth pushing further. Every version tried is logged below, because each extra try makes a lucky pass more
likely.

## Version log

### v1, pre-registered (run 2026-12-06 23:45 UTC): no edge
April 2023 to November 2026, 44 months, 391 to 503 companies a month (552 of 554 with accounts).

| Score | Best fifth %/yr | Worst fifth %/yr | Spread %/month | Newey-West t |
|---|---|---|---|---|
| Good Man | 14.2 | 16.5 | -0.19 | -0.89 |
| Rich Man (= Money) | 13.6 | 16.4 | -0.24 | -1.04 |
| All five averaged, no gate | 13.0 | 18.9 | -0.46 | -2.22 |
| Trust | 15.6 | 10.5 | +0.36 | +1.88 (both halves positive) |
| Wisdom | 11.9 | 17.8 | -0.45 | -1.53 |
| Vision | 13.7 | 14.3 | -0.04 | -0.10 |
| Looks | 15.1 | 13.2 | +0.12 | +0.80 |

Checks: t >= 2 no; both halves positive no; beats 95% of placebos no (19%); beats Rich Man yes (+62.7% vs +59.4%
total). Equal weight of all ranked companies: +60.6% total.

The 10 best men among the 100 largest, from 2023-03-31: +13.6%/yr (total +60%), vs QQQ +22.0%/yr (+108%), SPY
+18.3%/yr (+86%) and the equal-weight top 100 +17.7%/yr (+82%). It beat QQQ through 2024 and fell behind from
mid-2025. Held at the 2026-11-30 rebalance: GOOGL, META, NVDA, KLAC, PM, LLY, V, AMZN, UBER, APP.

Reading: within sectors, the more profitable companies lagged the less profitable ones in 2023-26 (Wisdom and Money
are both mostly profitability). Trust (cash-backed profits, buybacks, low debt) is the one quality that paid. João's
critique after the run: Wisdom and Vision as built here are money by another name; they should come from outside the
accounts (how the company is seen, and where it stands in the fastest-growing areas).

### Round 3 (2026-12-07, 00:00 to 00:50 UTC): João's three pillars, combined; best model = Financials
João's direction: every result as a portfolio (00:02: 30 names weighted by rank; 00:29: "forget the 30 names and do
how you think is best"); Financials = "mostly the trust" plus "growing a lot, or already big" (00:08); Name = the
beauty, trust and interest of the name's sound (00:09, 00:13); Vision = "how it correlates to the world of the
fastest growing market areas" (00:13). Everything here was designed after v1's results, so it is in-sample.
Code: `models.py` (all scores and portfolios), `vision.py`, `portfolio.py`, `null30.py`, `robust.py`, `charts3.py`.
Run: `python3 vision.py && python3 models.py && python3 null30.py && python3 robust.py`.

Pieces, each a percentile within the company's sector that month (one row per company, so GOOG/GOOGL count once):
- **Financials** (`money2`): four equal parts: standing = the better of revenue size and sales growth (growth needs
  two usable years, so before March 2024 it is size alone); low accruals; a falling share count; low debt/assets.
- **Name** (`sound`): the average of the beauty and interest sound percentiles (round 2's phoneme models). The
  trustworthy scale is still missing: one blind agent was stopped by a safety filter, one ran out of output
  thinking, a third (shorter prompt, inoffensive words only) is running.
- **Vision** (`vision_rev`): the 252-day correlation between the stock's daily return beyond the equal-weight
  market and that of the "growth world": the GICS sub-industries (today's list) with the fastest revenue growth
  that together hold a fifth of the companies. From March 2024 (revenue growth needs two years). Variant
  `vision_mkt`: the growth world by 12-month market-value growth, from March 2023.

Every score tried (fifths: ~95 stocks each, before fees; best fifth portfolio: best fifth of every sector, equal
weight, kept while in the sector's top 30%, after 10 bp fees; 30 names: rank weights 30..1, kept while top 45):

| Score | Fifths best / worst %/yr | t | Halves %/mo | Best fifth portfolio %/yr (Sharpe) / worst | 30 names %/yr (Sharpe) |
|---|---|---|---|---|---|
| Sound: beautiful + interesting (Dec 2021 on) | +10.4 / +7.7 | +1.34 | +0.31 / +0.10 | +9.6 (0.39) / +8.1 | +7.9 (0.29) |
| Good Man v1 | +13.9 / +16.6 | -1.03 | -0.07 / -0.37 | +12.8 (0.62) / +15.4 | +12.4 (0.55) |
| Trust (accounts) | +15.5 / +10.6 | +1.82 | +0.09 / +0.61 | +16.1 (0.81) / +11.1 | +20.3 (0.96) |
| **Financials (big or growing + trust)** | +16.9 / +9.1 | **+2.66** | +0.42 / +0.68 | **+17.5 (0.93)** / +10.7 | +20.4 (1.06) |
| Standing alone (big or growing) | +17.3 / +9.4 | +1.87 | +0.89 / +0.24 | +18.0 (0.94) / +10.0 | +14.8 (0.69) |
| Sound (Mar 2023 on) | +15.0 / +13.3 | +0.59 | -0.04 / +0.26 | +14.3 (0.70) / +13.1 | +12.3 (0.50) |
| Good Man v2 (Financials gate, then sound) | +13.5 / +11.0 | +0.79 | -0.00 / +0.33 | +15.3 (0.77) / +10.6 | +6.8 (0.22) |
| Financials + sound, no gate | +16.5 / +12.2 | +1.42 | +0.21 / +0.39 | +17.5 (0.89) / +11.6 | +11.4 (0.47) |
| Vision (revenue growth world, Mar 2024 on) | +12.7 / +9.2 | +0.28 | +0.22 / +0.34 | +12.6 (0.48) / +8.7 | +16.7 (0.48) |
| Vision (market-value growth world) | +12.7 / +11.5 | +0.17 | +0.04 / +0.22 | +12.9 (0.51) / +11.5 | +10.7 (0.34) |
| Good Man v3: Financials + Name + Vision | +18.2 / +10.5 | +1.11 | +0.42 / +0.68 | +16.1 (0.72) / +10.6 | +21.4 (0.82) |
| v3 with market-value vision | +16.6 / +12.9 | +0.58 | +0.21 / +0.35 | +14.9 (0.67) / +12.5 | +17.2 (0.65) |
| v3 with a Financials gate | +16.6 / +11.1 | +0.81 | +0.08 / +0.71 | +15.8 (0.73) / +11.1 | +16.8 (0.60) |
| v3 with Financials counted twice | +17.1 / +10.6 | +1.08 | +0.34 / +0.57 | +16.8 (0.79) / +12.1 | +24.8 (1.01) |

Benchmarks from 2023-03-31: SPY +18.3%/yr (Sharpe 0.89, max drawdown -18.8%), QQQ +22.0% (0.85, -22.8%), equal-weight
S&P (RSP) +13.8% (0.69, -17.8%). From 2021-12-31: SPY +10.5, QQQ +11.3, RSP +8.0.

Checks:
- **Luck in 30 names** (`null30.py`, 300 random fixed scores, same construction): 90% of random 30-name portfolios
  made +8.5% to +19.7%/yr from March 2023 (+2.6% to +13.5% from Dec 2021). 30-name results are mostly noise, which
  is why João dropped them.
- **Size**: revenue size alone within sectors: best fifth +20.0%/yr vs worst +9.0%, t 2.90. Fama-MacBeth slopes
  with a size control: Financials +0.41%/month (t 0.8, from +1.28, t 2.6), Trust +0.49 (t 1.0), Name +0.07 (t 0.3),
  Vision +0.38 (t 0.3). Most of Financials' edge is "already big": the 2023-26 mega-cap era (SPY beat RSP by 4.5
  points a year). Trust adds on top and is the part with decades of outside evidence (accruals, net issuance).
- **Construction** (`robust.py`): Financials 30 equal +19.7%/yr, 50 by rank +18.6%, 95 equal +16.6%; the best fifth
  weighted by market cap (sectors at S&P weights) +19.4%/yr vs SPY +18.3%, but MSFT alone was 23% of it, so it is
  not trusted; S&P cap weights tilted 0x..2x by Financials +18.4%/yr vs +17.7% untilted.
- **Matched risk**: Financials 30 levered to QQQ's volatility (1.45x): +27.5%/yr, max drawdown -21.0% (QQQ +22.0%,
  -22.8%); beta to QQQ 0.41.
- Name and Vision added a little return before fees in some versions but made the best fifth bumpier (Sharpe 0.72
  to 0.79 vs 0.88 to 0.93 with or without the buffer), so they are out of the best model until they earn a place.

**Best model so far (v4): Financials alone, the best fifth of every sector, equal weight.** +17.5%/yr after fees
(Sharpe 0.93, max drawdown -17.9%) vs the worst fifth +10.7%, the equal-weight S&P +13.8%, SPY +18.3%, QQQ +22.0%.
It picks better companies within sectors; it does not beat the cap-weighted indices of 2023-26, which a handful of
giants carried. Variants tried this round: 14 scores x 3 to 6 constructions, all above.
