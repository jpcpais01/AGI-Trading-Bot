# Running notes (keep short, rewrite each session)

## Market view
None yet: the first council writes it.

## The portfolio (one council, the whole NAV, net long 1.1-1.3x, holdings of weeks to months)
Flat. João redesigned the desk on 2026-12-04 02:21 UTC: one portfolio council, once a day plus watcher events,
most of the money invested at all times at 1.1-1.3x. The desk is paused until he says to run; the first run is the
BUILD council.
One line per holding: coin side role weight · thesis · catalyst path · invalidation · target or trail plan · review
date · sponsor.

## Challengers (watch list)
None yet.

## Lessons
- Check a stop against the cash index's long history, not only the perp's ~4 months: `desk levels` saw no pools under
  the 24,926 double bottom, but NDX's 2025-26 lows (24,604/24,618/24,648) and its busiest shelf sat on the room's
  24,650 stop (the first BUILD, 2026-12-04).
- Off-hours entries cost more at the stop (40 bp slippage budget), and the risk engine charges the live funding rate:
  a one-night funding spike (COST, 0.6-1.1 bp/h) can push a good holding past the cap; wait a session.
