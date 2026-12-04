# Strategy lab

Pre-registered backtests of Polymarket trading ideas, with honest costs, a correction for every test and held-out
months. **Research only: nothing here places orders.** It is separate from the equity desk and from `poly/`.

Scoreboard page (private, shareable from its menu): https://claude.ai/artifact/D2ZFTik7LQm2p9JWzDs2Af

## Result, 2026-12-04

**No strategy left an edge we could trade after costs.**

| | |
|---|---|
| Plan | 15 strategies, 202 variants, periods and costs committed in `PREREGISTRATION.md` before the first backtest |
| Development | 200 variants run; 10 (from 3 strategies) survived Holm's correction across all 202 |
| Held out | C2 ride the late favourite **failed** (−3.1% per $1, 2,282 trades); C3 fair-value model **failed** (−23.3%, 443); N4 multi-outcome sums **passed on paper** (+5.0%, 16 events, corrected p 0.016) |
| Why N4 is not a trade | 15 of its 16 held-out events were football matches, priced in the scramble after goals; only about half of all its signals had every outcome's bid above $1.05 within the same minute; a live scan of 3,011 multi-outcome events found no set of NOs paying more than it costs |
| João's idea (C1) | Betting against the favourite in the last 5–60 s loses in 56 of 64 variants (−34.5% per $1 on average). Late favourites are **underpriced**: in the last 10 s, 1¢ underdogs won 198 of 80,095 times where their price implied 778 (spot settlement), and 2 of 9,465 where it implied 94 (60 s average settlement) |
| Live books | From 10 s before the end the favourite has no sellers at all; the underdog sits at 1¢ with ~25,000 shares offered |
| Study 2 (earlier entries) | Entering 90–240 s before the end, while the 60 s average still moves: fade −16.2% per $1, ride −1.8%, fair-value model −2.1%; best of 80 variants z 1.58 against Holm's bar of 3.23, so nothing went to the holdout. The price is right there: favourites at 77.5¢ won 78.0% |

Every row of the scoreboard, with the numbers behind it, is in `results/` and on the page.

## Settlement of the crypto up/down markets

Until 2026-08-06 they settled on the Chainlink price at the end vs the start. From 2026-08-07 they settle on the
average of the last 60 s (5-minute markets used 30 s until 2026-08-13), so the last seconds barely move the result.
Taker fee per share: feeRate × p × (1 − p), feeRate 0.05 on BTC 5m/15m, 0.01 on other crypto.

## Files

| File | What it does |
|---|---|
| `PREREGISTRATION.md` | The plan, committed before any result; the deviations log; the survivors sent to the holdout |
| `common.py` | Periods, fees, slippage, returns, clustered tests (`bet_test`), Holm and Benjamini–Hochberg |
| `extract_slim.py`, `get_binance.py`, `n_prep.py`, `n_prep_events.py` | Build the slim fills, Binance 1 s prices and hourly bars (data lives in `/home/user/data`, not in git) |
| `crypto_late.py`, `run_c12.py` | Market state at T−τ; C1 fade and C2 ride the late favourite |
| `extract_mid.py`, `run_study2.py` | Study 2: fills 85–275 s before the end; D1 fade, D2 ride, D3 fair value at T−90 to T−240 s |
| `crypto_model.py`, `run_c3.py` | C3 fair-value model from the underlying (spot and 60 s average settlement) |
| `run_c45.py` | C4 cross-asset lag, C5 late 2¢ maker bid |
| `n_strategies.py`, `run_n.py` | N1–N9 on every other market |
| `family.py`, `run_holdout.py` | Holm across the 202 variants; the single held-out run |
| `n4_simultaneity.py`, `live_negrisk_scan.py` | Checks on the N4 pass: same-minute prices, and today's live books |
| `recorder.py`, `live_books.py` | Live order books for the last 150 s of every BTC/ETH 5m/15m market, and their reader |
| `key_facts.py`, `scoreboard.py` | Facts the variant tables don't hold; the page's data (`scoreboard/*.json`) |
| `results/` | The result tables everything above reads or writes |

Rerun order: `run_c12`, `run_c3`, `run_c45`, `run_n`, `family`, `run_holdout`, `n4_simultaneity`, `key_facts`,
`scoreboard` (each `python3 -m strategy_lab.<name>`). Study 2: `extract_mid`, then `run_study2 dev` (and
`run_study2 holdout` only if development leaves a survivor).

## Not done yet

- N10 (crypto price targets vs a lognormal model) and C3 on SOL/XRP: not run, so they count as failures in the
  correction.
- Holdout B for the 60 s average era (2026-10-05 onwards, from the API and the live recorder).
- Holdout A of the 60 s average era (markets ending 2026-09-05 → 10-04) is still unseen: Study 2 had no survivor to
  send there, so the next pre-registered crypto idea can use it.
- How long multi-outcome windows stay open during live football, measured from recorded books.
