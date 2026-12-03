# Running market view (keep short, rewrite each session)

Fresh start 2026-12-03 ~19:00 UTC: the council's earlier market view, watch lists and lessons were archived (João's
reset). Form your own view from today's material. Only operating facts are kept below.

## Account
- LIVE. Start equity $99.80, QQQ proxy XYZ100 start 27,485.5 (init 2026-12-03 04:18 UTC). Kill at $59.88.
- Account is already `unifiedAccount` (spot USDC = margin); `init`'s set-abstraction "transition not allowed" is harmless.

## Book (facts only; `desk status` / `desk book` are the truth)
- XYZ100 long 0.0017 @ 27,607 (trade #3, opened 16:17 UTC, horizon 3d), stop 26,880, TP 29,050.
- Resting: MRVL buy 0.11 @ 159.6, stop 151.2, TP 172 (trade #6), expires 19:14 UTC.
- Known scheduled events: US Nov payrolls Fri Dec 4 13:30 UTC; FOMC Dec 8-9.

## Lessons
- (none yet: the old ones are now rules in code and prompts: stops beyond liquidity and outside the horizon's
  noise, R:R >= 1, the core sized by exposure, re-quote before acting)
