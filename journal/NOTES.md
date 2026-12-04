# Running notes (keep short, rewrite each session)

## The mandate (João, 2026-12-04 06:10-06:16 UTC; CLAUDE.md "The design")
Net long 1.5-1.7x of NAV in 2-3 ETFs (the core index among them) + 6-12 stocks, held 2-26 weeks. Leverage follows each
holding's stop (at most 2x); the core index may carry a disaster stop near liquidation. "You'll be competing against
me": the record is NAV vs QQQ, and vs João's own book. Bolder themes: robotics, space, nuclear, quantum, bio, AI compute.
The desk restarted from cash at the re-base below; earlier periods are archived and not to be read.

## Market view (BUILD 2026-12-04 08:01 UTC)
The Fed is hiking into cracks (Strategist): a Dec 9 hike ~90% priced (range 3.75-4.00% -> 4.00-4.25%), the 10y 5.08%,
the 30y 5.42%, DXY at its 52w high, HYG at 0.04 of its range, bitcoin -40% in 3m. The AI basket broke again on the WSJ
report that OpenAI trails its sales target (NVDA -38% from its high; ORCL at its 2y low). A rotation, not a
capitulation: VIX 18.5 in contango, equal-weight S&P at 0.88 of its range, staples/health care/biotech near highs.
XYZ100 26,94x sits mid-range in a downtrend: the Nov 20/25 double bottom at 24,910 is the line, the 200-day 28,151 the
reclaim. Dated: payrolls Fri Dec 4 13:30 UTC; FOMC Wed Dec 9 19:00 UTC; CPI and COST Thu Dec 10; ORCL Dec 14; MU Dec 17;
SPCX lock-up Dec 8; a Tesla-SpaceX merger announcement targeted "by Christmas" (CNBC sources).

## The portfolio (built 2026-12-04 08:01 UTC; fills 1.54x, 1.65x with the SPCX bid; beta ~1.03 / 1.17)
- XYZ100 long core 0.61x @ 26,937, disaster stop 15,228 (liq). The plug that carries the band; the ladder halves it.
  Thesis line: a daily close < 24,910 re-opens the dial. Review 2026-12-11. Sponsor Quant.
- SP500 long core 0.23x @ 7,317.2, disaster stop 4,091.9 (liq). The breadth leg (~0.8 beta per unit, longs paid).
  Decided 0.30x: lot rounding gave 3 lots; a 4th lot ($7.32) is under the $10 minimum. Review 2026-12-11. Strategist.
- LLY long 0.15x @ 1,415.2, stop 1,068 (past the 1,079 weekly low / 1,109-1,131 shelf / 200d 1,132). GLP-1 compounding
  at ~0 beta; catalyst the early-Feb print + 2027 guide. Dead on a GLP-1 pricing order or a 2027 guide < +15%. 10w.
  Trail: under each new weekly higher low past its round number. Review 2026-12-11. Sponsor Analyst.
- COST long 0.12x @ 1,106.7, stop 944 (past the 960-974 weekly lows, the 976-983 100/200d, 950). Ballast with growth
  (Nov comps +9.7%), beta -0.2. HOLD THROUGH the Dec 10 print (decided). 8w. Review 2026-12-11. Sponsor Risk manager.
- CRWD long 0.11x @ 262.66, stop 206 (past the 213.2 weekly low, 213.7x2, 210). The one cyber name (PANW = same bet).
  Dead if the +20% week gives back through 213. 8w. Review 2026-12-11. Sponsor Execution trader.
- TSLA long 0.11x @ 412.78, stop 330 (past the 338-349 four-low pool under the 414 base breakout). Robotics; the
  SpaceX merger premium is paid on the print; hedges SPCX's merger tail. Target 490. 8w. Review 2026-12-11. Technician.
- AAPL long 0.11x @ 346.17, stop 289 (past the 300 weekly low, the 200d 306.6). Low-beta quality outside AI capex,
  longs paid; trigger the 361 equal highs. 8w. Review 2026-12-11. Sponsor Execution trader.
- TTWO long 0.12x @ 227.8, stop 172 (past the 183.86 52w low, the 177.35 2y low, 175). GTA VI's record launch not yet
  priced; the early-Feb print is the first GTA VI quarter. Dead on a sales-cliff datapoint. 10w. Review 2026-12-11. Analyst.
- SPCX BID 0.10x @ 127.3 (expires 2026-12-09 08:05 UTC), stop 98.5 (past the 104.83 post-listing low, 100). Buys the
  Dec 8 lock-up flush; conviction C. 12w. Sponsor Analyst-frontier. Monday re-decides it if unfilled.

## Challengers (watch list)
- TLT 0.15x when its spread is <=10bp (Strategist): the crash-convex leg; the Short-seller: it fell with QQQ in
  Aug-Oct 2023 at a 5% 10y. Monday's council.
- IBM bid ~264, stop 214 (Technician, Quant): 4-month base breakout; the 2nd post-quantum ticker beside CRWD.
- MRNA (Analyst-frontier): re-bid when the kidney-cancer (RCC) interim is dated or read; $10 = 0.124x (5 lots).
- QNT bid ~46.4-46.45 (100-day / the 5-touch pool), stop ~31.3 (Analyst-frontier), only if gross frees up.
- PANW bid ~405 (gap origin), stop 322 (Analyst, Technician): the same bet as CRWD, only as a swap.
- ORCL short at 116-119 (Short-seller) if an AI-spending long joins the book; not into the Dec 14 print.
- XYZ100 add on a daily close > 28,151 (200d) after FOMC and AVGO/MU (Technician, Strategist).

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
- `--weight` floors to whole lots: on a coarse lot (SP500 $7.32, IBM $2.72, MRNA $2.41) pass a hair more than the
  target or read the PLAN line first. SP500 0.30x came out 3 lots (0.225x), and a 1-lot add is under the $10 minimum.
- A carry argument uses the 7-day average (`desk scout` fnd%wk), never one hour's spot rate: PANW's "paid carry" was
  one hour (-0.98bp/h; 7-day +0.22%/wk) and UNITREE's -2.07%/wk 7-day had already flipped at spot.
- At $97 the -15% ladder is a trapdoor: it closes every stock under ~0.2x whole, so band notional belongs in the core
  indices (the ladder halves them) and the stock sleeve stays low-beta (budget: sum of weight x beta <= ~1.3).
