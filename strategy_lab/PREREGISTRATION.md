# Strategy lab: pre-registration

Written 2026-12-04 ~19:15 UTC, **before any strategy result was computed**. Committed to git before the first
backtest ran, so the commit time proves the order. Anything changed after seeing data goes in the deviations log at
the bottom, with the reason. Research only: no orders are placed.

## Why pre-register
Testing ~200 variants guarantees some look great by luck. So every variant is listed here, the family is corrected
as a whole, and a held-out period stays untouched until the survivors are chosen. Failures are reported too.

## Data
- **Fills**: Hugging Face `SII-WANGZJ/Polymarket_data`, `trades.parquet` (every on-chain CLOB fill, 2022-11-21 to
  2026-10-04 23:59 UTC, V2 exchanges included), slimmed to timestamp (block time, seconds), market id, price, USD,
  taker direction, token. `markets.parquet` gives the resolution (`outcome_prices`).
- **Crypto up/down metadata**: gamma `eventMetadata` (Chainlink `priceToBeat`, `finalPrice`), rules and fee
  schedule per market.
- **Underlying**: Binance spot 1-second klines (data.binance.vision) as the proxy for the Chainlink stream; its
  basis is removed by measuring every move from the same source (the market's start), and the proxy is scored
  against the real outcomes.
- **Live**: `recorder.py` keeps the CLOB order book for the last 150 s of every BTC/ETH 5m and 15m market, plus
  Binance and Coinbase spot, from 2026-12-04 19:08 UTC. It measures what a taker really gets in the last seconds.

## Periods (locked)
| Family | Development | Holdout A | Holdout B |
|---|---|---|---|
| Crypto up/down, spot settlement | markets ending 2025-10-09 → 2026-07-06 | 2026-07-07 → 2026-08-06 | none (regime ended) |
| Crypto up/down, 60 s TWAP settlement | markets ending 2026-08-14 → 2026-09-04 (15m from 2026-08-07) | 2026-09-05 → 2026-10-04 | 2026-10-05 → now (API + live recorder), if obtainable |
| Everything else | markets resolved before 2026-07-01 | signals ≥ 2026-07-01 on markets resolved 2026-07-01 → 2026-10-04 | none |

Holdout data are not loaded by any development script (every query filters on the period).

## Costs (current schedule, docs.polymarket.com/trading/fees, 2026-12-04)
- Taker fee per share = feeRate × p × (1 − p). feeRate: BTC 5m/15m up/down 0.05; other crypto 0.01; everything
  non-crypto is charged 0.05 (the highest category rate, conservative) unless it is clearly geopolitics (0).
- Current fees are applied to the whole history (the question is whether it works now).
- **Taker entry price** = the last price a taker paid for that same token in the 10 s (crypto) / 1 h (others)
  before the signal, plus one tick of slippage (1¢; 0.1¢ when the price is below 4¢ or above 96¢ in crypto, where
  the tick is 0.001). No fill evidence on that side in the window → no trade. Prices after the signal are never
  used for entry.
- **Maker entries** (resting bids) count as filled only if a later taker sold through our price (strictly below
  it). No maker rebates are counted.

## Statistics and verdicts
- One trade per market per variant (the first signal), equal $1 stakes. Return per $1 = payout/(price + fee) − 1.
- Standard errors clustered by time (crypto: all markets ending at the same second form one cluster) or by event
  (others). One-sided p-value for mean return > 0.
- **Development survivor**: Holm-adjusted p < 0.05 across *every* variant in this file, mean return > 0, n ≥ 30.
  Benjamini–Hochberg q-values are reported alongside.
- From each surviving strategy, only its best development variant goes to the holdout, once.
- **Confirmed**: holdout one-sided p < 0.05 after Holm across the holdout tests, and mean return > 0 after costs.
- Verdicts: CONFIRMED · FAILED HOLDOUT · NO EDGE (did not survive development) · NEGATIVE (significantly losing) ·
  NOT TESTABLE (data missing) · COVERED ELSEWHERE (a sibling thread's study).

## The strategies

### C. Crypto up/down, 5m and 15m (BTC, ETH, SOL, XRP)
State at T−τ (T = the market's end): the favourite is the side whose last traded price before T−τ (within 20 s)
is above 0.5; its band is that price.

| ID | Rule | Variants |
|---|---|---|
| C1 | **Fade the favourite late** (João's idea): at T−τ buy the underdog as a taker | τ ∈ {5, 10, 30, 60} s × favourite band ∈ {0.60–0.80, 0.80–0.90, 0.90–0.95, 0.95–0.99} × {5m, 15m} × {spot, TWAP} = 64 |
| C2 | **Ride the favourite late** (the mirror): at T−τ buy the favourite | same 64 |
| C3 | **Fair-value model**: P(Up) from the proxy price path (driftless random walk; spot: the price at T, TWAP: the 60 s average), vol = last 5 min realized; buy the side whose taker price is below fair by more than m | τ ∈ {10, 30, 60, 120} × m ∈ {0.03, 0.08} × {5m, 15m} × {spot, TWAP} = 32 |
| C4 | **Cross-asset lag**: at T−τ, when BTC's favourite is ≥ 0.85 and ETH's same-direction side is ≤ 0.60, buy ETH's BTC-direction side | τ ∈ {30, 60} × {5m, 15m} × {spot, TWAP} = 8 |
| C5 | **Late cheap bid (maker)**: rest a bid for the underdog at 2¢ from T−30 s to T | {5m, 15m} × {spot, TWAP} = 4 |

### N. Everything else (markets resolved by 2026-10-04, crypto up/down excluded)
Hourly (or 5-minute for sports in play) VWAP bars per market from the fills.

| ID | Rule | Variants |
|---|---|---|
| N1 | **News shock**: a 1-hour bar moves ≥ θ from the prior 6 hours' VWAP (bar volume ≥ $5k; not sports); next bar, fade it or ride it, hold to resolution | θ ∈ {0.15, 0.25} × {fade, ride} = 4 |
| N2 | **Sports in-play shock**: same on 5-minute bars for sports game markets | θ ∈ {0.15, 0.25} × {fade, ride} = 4 |
| N3 | **Nested deadlines**: same event, "by date1" YES trades above "by date2" YES (date1 < date2) by more than m in the same hour; buy date2 YES + date1 NO (pays ≥ $1 in every outcome) | m ∈ {0.02, 0.05} = 2 |
| N4 | **Multi-outcome sum**: negRisk event, every outcome traded in the hour, sum of YES prices < 1 − m (buy all YES) or > 1 + m (buy all NO) | m ∈ {0.02, 0.05} × {under, over} = 4 |
| N5 | **After the deadline**: the market's end date has passed (event over, awaiting resolution); buy the side trading 0.90–0.99, or fade it | δ ∈ {1 h, 6 h} after the end × {ride, fade} = 4 |
| N6 | **New-market extremes**: in a market's first 24 h of trading, a side trades ≤ 0.15; buy it (fade the extreme) or buy the other side | {fade, ride} = 2 |
| N7 | **Weekend moves**: Friday→Sunday daily close moves ≥ 0.10 (weekday volume ≥ $10k/day); at Sunday close fade or ride | {fade, ride} = 2 |
| N8 | **Mention markets**: "Will X say …" markets, 24 h before the end date, YES between 0.15 and 0.85; buy NO or buy YES | {NO, YES} = 2 |
| N9 | **Order-flow pressure**: net taker buying of one side ≥ $20k (or ≥ $100k) in an hour; next hour ride or fade | 2 thresholds × {ride, fade} = 4 |
| N10 | **Crypto price targets vs a lognormal model**: "Bitcoin/Ethereum above $X on date" and "reach $X by date"; fair value from realized vol; buy the side cheaper than fair by m | m ∈ {0.05, 0.10} = 2 |

Family size: 64 + 64 + 32 + 8 + 4 + 30 = 202 variants. Holm's first threshold is 0.05/202 ≈ 0.00025.

### Covered elsewhere (not re-tested here)
- General calibration and fade/ride the extremes by category: thread "Test if Polymarket odds are too extreme".
- "Nothing ever happens" / status-quo outcome: thread "Backtest the nothing-ever-happens strategy".

## Deviations log
Written before any holdout test ran (committed with the survivor list).
1. **Test statistic for bets.** Clustered sample variance badly understates the risk of near-certain bets with no
   losses in the sample (121 wins out of 121 at 98c gives t = 20). Every bet now uses the larger of the clustered
   sample variance and the break-even binomial variance (each bet wins with probability = its cost) times the
   clustering design effect. Strictly more conservative. Pair trades (N3, N4) keep the clustered sample variance.
2. **N entry price.** The first N run used each bar's VWAP of taker buys as the entry, against the registered
   "last price a taker paid". In trending markets that is optimistic (N5 showed +3.1% on VWAP and -1.8% on the last
   price). Every N result here uses the registered last price; the VWAP run is discarded.
3. **N3 ladders.** The first ladder detector paired markets wrongly (ordered "by date" markets by their end date,
   took "0 bps / 25 bps" and "between" buckets as ladders, and read "reach $X" dip markets as up markets): 31 of
   182 pairs broke the logic at resolution. Fixed before selection (dates parsed from the outcome title, explicit
   direction words or arrows required, buckets excluded); 0 of 84 pairs break now. Threshold ladders ("above $90k"
   implies "above $88k") were included in N3 from the first run, beyond the registered date ladders; same logic.
4. **C3** ran on BTC and ETH only (the SOL/XRP spot data were still downloading). **N10** has not run yet. Both
   count in the family with p = 1, so Holm is unchanged in their favour.
5. **N4 signal** uses raw price sums as registered (sum of last asks < 1 - m; sum of last bids > 1 + m); costs are
   then charged on execution.
6. **Accidental look at a holdout.** While checking the N4 trade list, its holdout aggregates were printed
   (2026-12-04 ~19:27 UTC). The survivor rule below is mechanical and was applied unchanged; read N4's holdout
   result with that caveat.

## Development survivors (Holm across 202, mean > 0, n >= 30) and the single variant each sends to the holdout
| Strategy | Holdout variant (best development z) | Dev n | Dev mean return | Dev z | Holdout |
|---|---|---|---|---|---|
| C2 ride the late favourite | spot settlement, 5m, tau = 5 s, favourite 0.60-0.80 | 12,951 | +3.97% | 6.72 | spot holdout A (2026-07-07 to 08-06) |
| C3 fair-value model | spot settlement, 15m, tau = 10 s, m = 0.08 | 4,557 | +48.6% | 3.49 | spot holdout A |
| N4 multi-outcome sums | sum of YES bids > 1.05: buy every NO | 479 | +2.70% | 8.33 | signals from 2026-07-01, resolved by 2026-10-04 |
Holdout rule: one-sided p < 0.05 after Holm across these 3 tests, and mean return > 0 after costs.

---

# Study 2: earlier entries, while the 60-second average can still move

Written 2026-12-04 ~20:09 UTC, **before any Study 2 result was computed**, and committed before the first run.
João (20:07 UTC): "what if instead of in the last minutes, we try like in a moment where that final average still
moves". Study 1 found the last 5-60 s priced about right (late favourites slightly underpriced, nothing tradable
after costs). Study 2 enters earlier, when most or all of the 60-second average is still unknown.

## Scope and periods (locked)
- Crypto up/down, 60-second-average settlement only: BTC, ETH, SOL, XRP; 5m and 15m.
- Development: Study 1's `twap_dev` (markets ending 2026-08-07 → 2026-09-04; 5m markets starting from
  2026-08-14). Holdout: `twap_holdA` (markets ending 2026-09-05 → 2026-10-04), which Study 1 never loaded (its
  holdout ran only spot-era and non-crypto variants). Holdout data are not loaded until the survivors below are fixed.
- Earlier rows of Study 1 at T-5 s to T-60 s were seen; they motivated the question and are not re-tested here.

## Strategies
State at T-τ exactly as in Study 1: the favourite is the side whose last traded price (within 20 s before T-τ) is
above 0.5; entry is the last price a taker paid for that token within 10 s before T-τ, plus one tick; today's taker
fee; held to settlement; one trade per market per variant; equal $1 stakes.

| ID | Rule | Variants |
|---|---|---|
| D1 | **Fade**: at T-τ buy the underdog | τ ∈ {90, 120, 180, 240} s × favourite band ∈ {0.50-0.60, 0.60-0.75, 0.75-0.90, 0.90-0.99} × {5m, 15m} = 32 |
| D2 | **Ride**: at T-τ buy the favourite | same 32 |
| D3 | **Fair value**: P(Up) from the Binance proxy (Study 1's 60-second-average formula, vol = last 5 min realized, vol multiplier k fitted on development per asset, timeframe and τ), buy the side whose taker price is below fair by more than m (BTC and ETH) | τ ∈ {90, 120, 180, 240} × m ∈ {0.03, 0.06} × {5m, 15m} = 16 |

Family size: 80. Statistics exactly as Study 1 (`bet_test`: clustered by end time, never below the break-even
binomial variance). **Development survivor**: Holm-adjusted p < 0.05 across the 80, mean return > 0, n ≥ 30.
From each surviving strategy only its best development variant (highest z) goes to the holdout, once.
**Confirmed**: holdout one-sided p < 0.05 after Holm across the holdout tests, and mean return > 0 after costs.

## Study 2 deviations log
None.

## Study 2 result (development run, 2026-12-04 ~20:15 UTC)

**No development survivor, so the holdout (`twap_holdA`) was not loaded and stays untouched for a later idea.**

| | D1 fade | D2 ride | D3 fair value |
|---|---|---|---|
| Trades across its variants | 82,823 | 90,154 | 38,866 |
| Mean per $1, trade-weighted | −16.2% | −1.8% | −2.1% |
| Variants with z below −1.96 / above +1.96 | 22 / 0 of 32 | 13 / 0 of 32 | 2 / 0 of 16 |
| Best variant | 15m τ=180 s fav 0.75-0.90: +0.4%, n 1,204, z 0.06 | 15m τ=240 s fav 0.50-0.60: +5.6%, n 632, z 1.58 | 5m τ=90 s m=0.06: +9.0%, n 2,361, z 1.47 |

Holm's first bar for 80 tests is z 3.23; the best of the 80 reached 1.58.

Why (a descriptive table computed after the run, `results/study2_calibration.csv`): with 90-240 s left the
favourite's last traded price matches how often it wins (the four bands together 77.5¢ vs 78.0% won; 0.60-0.75
band 67.4¢ vs 67.7%). Fading buys the underdog above its chance (−22% per $1 at 90 s, −11% at
240 s); riding pays one tick and the fee on a fair price (−0.7% to −2.9% by band); the Binance-proxy model
(fitted k 1.25-2.15) finds nothing the market missed. Tables: `results/study2_dev.csv`, `study2_k_fit.csv`,
`study2_survivors.csv` (empty).
