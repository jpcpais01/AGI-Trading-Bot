# Hyperliquid equity perps: reality check (2026-12-03 ~03:45 UTC, live API)

**Bottom line:** trade.xyz (`xyz:` HIP-3 dex) is the only venue that matters; it has 98% of HIP-3 equity volume.
Liquidity on the big names is excellent for a $100–$500 account: top-of-book spread 0.1–0.7 bp, $10M–$400M daily
volume. Other HIP-3 dexes (`io`, `para`, `flx`, `km`, `cash`) are thin, with 3–180 bp impact spreads, so we skip them.

| market | 24h vol $M | max lev | top spread bp | note |
|---|---:|---:|---:|---|
| xyz:XYZ100 (Nasdaq-100) | 410 | 30 | 0.36 | QQQ benchmark proxy |
| xyz:SP500 | 260 | 50 | 0.14 | |
| xyz:SOXL | 192 | 10 | 0.23 | 3x semis ETF, isolated only |
| xyz:NVDA | 180 | 10 | 0.66 | |
| xyz:AMZN | 129 | 20 | ~2 (impact) | |
| xyz:MU | 105 | 10 | 0.54 | |
| xyz:SNDK | 97 | 10 | ~2 (impact) | |
| xyz:GOOGL | 67 | 20 | 0.68 | |
| xyz:TSLA | 24 | 20 | 0.47 | |
| xyz:INTC | 23 | 10 | ~1.4 (impact) | |
| xyz:AAPL | 19 | 20 | 0.28 | |
| xyz:AMD / META / MSFT | 9–15 | 10–20 | 1.5–1.8 (impact) | |
| xyz:SMH / TQQQ / TLT | <1 | 10–20 | 8–18 (impact) | thin, but fine for our size; the desk checks spread and impact per order (floor $0.5M/24h) |

Facts that shape the design:
- **Collateral:** USDC. HIP-3 dexes keep separate margin; `desk init` switches the account to *unified* mode so
  USDC is usable on `xyz` without manual transfers.
- **Fees:** base taker 4.5 bp / maker 1.5 bp; HIP-3 is 2x base, and growth mode cuts it 90%, so ~0.9 bp taker.
  Confirmed on our first five live fills: 0.86–0.90 bp.
- **Hours:** 24/7. Volume at 03:40 UTC was still ~1.8k trades/hour on XYZ100. Outside US cash hours the price
  comes from the perp's own book, so expect gaps at the 9:30 ET open.
- **Funding:** hourly, currently tiny (≈0.06 bp/h on most names), multiplier 0.5.
- **Min order:** $10 notional. Size decimals vary (NVDA 0.001).
- **Max leverage** 10–50x by market; our code caps it at 5x.
- **Low-volume edge, honestly:** a small account doesn't move the price, so we pay ~1 bp to get in and out
  where funds pay much more. That's real but small. The returns have to come from directional skill, sizing and
  speed of reaction, not from being small.
