# Running market view (keep short, rewrite each session)

Fresh start 2026-12-03 ~19:00 UTC: the council's earlier market view, watch lists and lessons were archived (João's
reset). Form your own view from today's material. Only operating facts are kept below.

## Account
- LIVE. Start equity $99.80, QQQ proxy XYZ100 start 27,485.5 (init 2026-12-03 04:18 UTC). Kill at $59.88.
- Account is already `unifiedAccount` (spot USDC = margin); `init`'s set-abstraction "transition not allowed" is harmless.

## Market view (19:47 UTC Dec 3)
- Story of the day: post-quantum encryption scare (NSA-led statement, Cloudflare CEO "do not ignore this"). Council read:
  flow, not information (no broken key; agencies: no immediate threat). Cyber/IBM +8-17% (NET at a 388.88 ATH, no history
  above), BTC -12% to ~51.5k, MSTR/COIN/CRCL -10-17% at 52w lows. Not contagious: NDX +0.7%, VIX 18.7 contango.
- Index risk = 10y 5.07% (+22bp/5d) into payrolls; claims 181K + ISM services 55.8 make a hot print the bigger danger.
  Strategist: +0.4-0.6x net beta into the print.
- After payrolls: core add if XYZ100 sweeps/reclaims 27,378 or retakes 27,776; NET fade only if it FAILS at 388.88 and the
  stop can sit beyond that failure high (breakeven < 40%); MSFT is basing at 465.2 (4 tests), not a short.

## Book (facts only; `desk status` / `desk book` are the truth)
- XYZ100 long 0.0025 @ 27,571 (trade #7, opened 18:58 UTC, horizon 3d), stop 26,880, TP 29,050 (core, ~0.71x).
- Resting: MSTR sell 0.181 @ 71.85, stop 77.0, TP 65.2 (trade #9, 1% risk, 1d), expires 22:47 UTC (cancel before 13:30 UTC
  payrolls if still resting). #8 @72.5 cancelled (no-fill under five lower highs).
- Known scheduled events: US Nov payrolls Fri Dec 4 13:30 UTC (cons 92K; prints before the cash open, thin perp book); FOMC Dec 8-9; AVGO Dec 9 amc.

## Lessons
- A short into price discovery has no pool to hide a stop behind: when nothing trades above the high, the honest stop is the
  ATR fallback (NET 409.8), so price the trade with that stop before arguing the thesis.
- Check the whole day's range before setting a stop: a wick earlier today (NET 332.94) can sit beyond every pool the
  profile shows; a stop inside a range price already traded through is the SKHX mistake.
- (older ones are now rules in code and prompts: stops beyond liquidity and outside the horizon's
  noise, R:R >= 1, the core sized by exposure, re-quote before acting)
