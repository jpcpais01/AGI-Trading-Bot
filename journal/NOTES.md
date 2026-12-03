# Running market view (keep short, rewrite each session)

Fresh start 2026-12-03 ~19:00 UTC: the council's earlier market view, watch lists and lessons were archived (João's
reset). Form your own view from today's material. Only operating facts are kept below.

## Account
- LIVE. Start equity $99.80, QQQ proxy XYZ100 start 27,485.5 (init 2026-12-03 04:18 UTC). Kill at $59.88.
- Account is already `unifiedAccount` (spot USDC = margin); `init`'s set-abstraction "transition not allowed" is harmless.

## Market view (18:58 UTC Dec 3)
- Risk-on but rotational: cyber (CRWD/PANW/NET +15-16%, post-CRWD-earnings drift), memory/Korea and IBM bid; megacaps lag
  (MSFT RSI 27, META 20); crypto-beta liquidating (MSTR -16.6%, COIN -10%; BTC -23% in November). Strategist: ~+0.6x net
  beta into payrolls. After payrolls: re-look NET if it holds 357 (honest stop is beyond the 332.94 wick), re-bid MRVL if
  159-160 holds, consider adding core if XYZ100 holds 27,378.

## Book (facts only; `desk status` / `desk book` are the truth)
- XYZ100 long 0.0025 @ 27,571 (trade #7, opened 18:58 UTC, horizon 3d), stop 26,880, TP 29,050 (core, ~0.71x).
- Resting: MSTR sell 0.237 @ 72.5, stop 76.4, TP 65.2 (trade #8, 1% risk, 1d), expires 20:57 UTC.
- Known scheduled events: US Nov payrolls Fri Dec 4 13:30 UTC (prints before the cash open, on the thin perp book); FOMC Dec 8-9.

## Lessons
- Check the whole day's range before setting a stop: a wick earlier today (NET 332.94) can sit beyond every pool the
  profile shows; a stop inside a range price already traded through is the SKHX mistake.
- (older ones are now rules in code and prompts: stops beyond liquidity and outside the horizon's
  noise, R:R >= 1, the core sized by exposure, re-quote before acting)
