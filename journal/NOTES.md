# Running notes (keep short, rewrite each session)

## The mandate (João, 2026-12-04 06:10-06:16 UTC; CLAUDE.md "The design")
Net long 1.5-1.7x of NAV in 2-3 ETFs (the core index among them) + 6-12 stocks, held 2-26 weeks. Leverage follows each
holding's stop (at most 2x); the core index may carry a disaster stop near liquidation. "You'll be competing against
me": the record is NAV vs QQQ, and vs João's own book. Bolder themes: robotics, space, nuclear, quantum, bio, AI compute.
The desk restarted from cash at the re-base below; earlier periods are archived and not to be read.

## Market view
(none yet: the first BUILD council writes it)

## The portfolio
(flat: the first BUILD council builds it)

## Challengers (watch list)
(none yet)

## Lessons (mechanics that still apply; carried over from the archived periods)
- A stop goes beyond where the last breakdowns WENT, not only beyond where the lows sit: check the underlying's
  sweep paths (`desk levels` THESIS-BREAK LEVELS) and put the stop past the shelf they ran to.
- A bid on a hedge fills only when it isn't hedging: buy diversifiers at market while the risk is live; rest bids
  only on names we would not chase, at a level the tape is likely to revisit (a deep bid after a news spike fills ~1
  time in 3).
- Hyperliquid 429s: the egress IP's budget is shared by every desk command and the members' scripts. Nothing is sent
  when a 429 hits the handshake: check the exchange's open orders before any retry (never re-send blind), then wait
  ~60 s. Keep members' scripts light.
- The $10 minimum shapes a $97 book: a trim must sell >= $10, and coarse lots round small weights down (IBM trades in
  0.01 lots, $2.7 each): check the rounded order value before arguing a 0.10x weight.
- A perp younger than ~30 days: its stop comes from the listed stock's history, never the perp's own lowest print,
  and the desk's correlation check is blind to it.
