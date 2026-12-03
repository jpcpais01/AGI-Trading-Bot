# Running market view (keep short, rewrite each session)

Real start 2026-12-03 ~20:10 UTC (João): flat book, fresh baseline. The test day (its views, watch lists, lessons and
trades) is archived and is not to be read. Form your own view from today's material.

## Account
- LIVE. Start equity $96.94 (2026-12-03 20:07 UTC). Benchmark: XYZ100 perp 27,559.5 (Nasdaq-100 27,565, QQQ 671.09).
- Kill switch at $58.16 (-40%). Drawdown ladder from peak: risk halved at -15%, core index only at -25%.
- Account is already `unifiedAccount` (spot USDC = margin); `init`'s set-abstraction "transition not allowed" is harmless.

## Market view (2026-12-03 20:35 UTC, QUICK)
- Regime: financial conditions tighten under a bouncing tape. 10y 5.08% (+23 bp in 5d, led by the 5y: cuts priced out
  before the Dec 9 FOMC), DXY at its 52w high, HYG near its lows, bitcoin −40% YTD at a 52w low. The Nasdaq's +6% week
  (semis +10.8%) is "a bounce to rent, not to own" (Strategist). Fear/greed 36.
- Payrolls Fri 13:30 UTC (cons 92K, UR 4.1%): claims 181K and ISM new orders 61.9 lean hot, ISM employment 48.9 soft.
  Plan: net beta +0.5x into the print (band 0.4–0.6x). Soft and 10y < 5.00% → +0.9x (add US semis, drop the shorts);
  hot and 10y > 5.15% → +0.2x or less.
- Post-quantum scare (NSA warning + Cloudflare CEO tweet): cyber +14% (NET/CRWD/PANW), IBM +9%, bitcoin −10%, MSTR −15%.
  Read: cyber/IBM = flow on a slow catalyst (deadlines 2029–31, no estimate revisions, targets below price); crypto =
  information hitting a broken trend. A cyber long and a crypto short are ONE headline: never hold both.
- Levels: XYZ100 equal lows 26,955x5 (Dec 3 low), node 26,967–27,026, POC 27,445, shelf 27,492–27,514, range top
  27,776x2. NET double top 388.88/388.95 (52w high), sweep low 374.64. MSTR swept 68.03; pools 69.33x2, 73.82, 75.43.
  COIN lows 95.29x2 / 94.88 unswept. IBM day high 277.38, pools below 270.42 / 264.32.
- Next (13:40 UTC session, after payrolls): re-set beta per the plan above; MSFT short (rest ~472.9, stop 479.7, TP
  458.5) if it stays weak; a NET fade only on a 1h close < 373.4 or a failed sweep of 388.88 (sell ≥ 391).

## Book (facts only; `desk status` / `desk book` are the truth)
- XYZ100 long 0.0023 @ 27,610 (core, 1.9% at stop): stop 26,870, no TP, 3d; trail to 27,300 on a 1h close > 27,840.
- IBM short 0.12 @ 277.0 (1%): stop 284, TP 265, 2d.
- MSTR short 0.157 @ 73.55 (1%, the limit filled after the cash close on a bounce): stop 79.5, TP 65.5, 2d.
- At 21:26 UTC: 3/5 slots, 4.1% at stops, net beta +0.28x (below the Strategist's 0.4–0.6x band because the MSTR rip
  filled; acceptable into payrolls, re-set at the 13:40 UTC session).

## Desk issues
- Fixed (PR #20, merged 20:42 UTC Dec 3): `desk levels` printed beyond-liquidity stops just in front of a further pool
  (XYZ100's 26,978 sat 23 pts above the 26,955x5 equal lows). The stop now walks past any pool within 0.6 ATR behind
  it. Still judge the printed stop: the IBM tool stop 278.87 had 72% noise over 2d (the council used 284).

## Lessons
- None yet (no trade has closed).
