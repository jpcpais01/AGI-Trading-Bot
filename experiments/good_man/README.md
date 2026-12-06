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
