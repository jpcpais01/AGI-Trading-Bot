# Running notes (keep short, rewrite each session)

## The mandate (João, 2026-12-04 06:10-06:16 UTC; CLAUDE.md "The design")
Net long 1.5-1.7x of NAV in 2-3 ETFs (the core index among them) + 6-12 stocks, held 2-26 weeks. Leverage follows each
holding's stop (at most 2x); the core index may carry a disaster stop near liquidation. "You'll be competing against
me": the record is NAV vs QQQ, and vs João's own book. Bolder themes: robotics, space, nuclear, quantum, bio, AI compute.
The desk restarted from cash at the re-base below; earlier periods are archived and not to be read.

## Market view (PORTFOLIO QUICK 2026-12-08 18:15 UTC)
Strategist: "Hike priced, dots below market": a 25bp hike ~95% priced (FedWatch Dec 7) and ~4.6% priced by late 2027
(January ~75%); the long end prices the policy error (10y 4.98%, -8bp on 5 days, while the 13w bill rose 4bp);
productivity +4.9% gives the Fed its "done" argument; HY at 0.02 of its range, the dollar at 0.94, bitcoin -11% on 5
days: liquidity still drains, no frontier names before the Fed turns. Core CPI is the risk (cons 0.2%; RBC and
Continuum call 0.3%). His odds: dovish ~25%, hawkish ~20%, muddle 55%. Dec 8: software +3.7% on AI-safety and
post-quantum headlines (IBM +6.1%, CRWD +6.5%, PANW +6.2%, MSFT +4.7%), the Nasdaq-100 +0.7%, semis flat (-9.5% 5d),
TSLA -2.5% (-16.5% 5d), SPCX +4.6% on its unlock day. VIX 22.4, fear/greed 28. XYZ100 ~26,660, under its falling
50-day (~28,540) and the 200-day (28,179). Dated: FOMC Wed Dec 9 19:00 UTC (dots; presser 19:30), AVGO that night; CPI
Thu Dec 10 13:30 UTC (cons -0.1% m/m, core +0.2%), COST that night; ORCL Mon Dec 14; TTWO's Circana mid-December;
MU and BB Thu Dec 17; IBM late January; LLY and TTWO early February.

## Thursday's playbook (QUICK Dec 8; one beta step per council, Risk)
- DOVISH (core CPI <= 0.2% AND a 2027 dots median <= 4.6%, not above the market): sell TLT, buy XYZ100 +4 lots in
  the same session (~1.57x, beta ~0.90).
- HAWKISH (a 10y close > 5.08%, Wed or Thu, whatever the dots): TLT exits; its gross adds no beta: ~1.46x, argued
  until Monday's DEEP (no hedge we can own: XLE and BX trade $0.1M/24h).
- MUDDLE: hold; Friday's review: TLT exits unless it beat XYZ100 over Wed-Thu, refilled with SP500 +2 lots ($14.5).
- Core: -4 lots on a daily close < 24,910, or at an EVENT council on a 50bp hike or a 2027 median >= 5.1%.
- Funding order for a better idea: CRWD (net -0.9%) -> IBM (net -0.5%; first if it closes under 268) -> COST (after
  Friday) -> AAPL. Smallest core trim: 4 lots ($10.65 = 0.11x, beta -0.11).
- Never trade Wed 18:45-20:00 UTC (FOMC), Thu 13:15-14:45 UTC (CPI, the open), COST Thu 21:00 - Fri 14:45 UTC.

## The portfolio (QUICK 18:15 UTC: net 1.60x on fills, beta 0.80, 17.2% at thesis stops, margin 80%, 9/15 slots)
NAV 0.9912 (-0.88%, max DD -3.2%) vs the QQQ proxy -1.11% (max DD -2.0%): alpha +0.23 pts.
- XYZ100 long core 0.50x (0.0018 @ 26,937), disaster stop 15,228 (liq). The dial, held through FOMC/CPI (ladder odds
  over the 2 event sessions 0.16-0.4%, 40 sessions 10.6-13.7%: the Quant). Thursday's playbook above. Review
  2026-12-14. Sponsor Quant.
- SP500 long core 0.22x (0.003 @ 7,317.2), disaster stop 4,091.9 (liq). The breadth leg; TLT's Friday refill (+2
  lots). A weekly close under 6,882.66 re-opens the split. Review 2026-12-14. Sponsor Strategist.
- LLY long 0.15x @ 1,415.2, stop 1,068 (past the 1,079 weekly low, the 1,109-1,131 shelf, the 200d 1,138). GLP-1
  compounding at ~0 beta, 4/0 revisions; catalyst the early-Feb print + 2027 guide. Dead on a GLP-1 pricing order or
  a 2027 guide < +15%. 3.9% of NAV at its stop: no add. E[xs] +2%/10w. Review 2026-12-14. Sponsor Analyst.
- COST long 0.12x @ 1,106.7 (1,084 now), stop 944. Ballast, beta -0.2; the scout's #1 score. HOLD THROUGH Thursday's
  print (sales public: Q1 comps +7.7% ex-gas; the test is margin and fees without the fee-hike tailwind; a -8% gap
  ~1.0% of NAV). A Friday close under 981 (the 100/200-day) EXITS at the review; the stop is re-placed Friday from the
  post-print map (944 sits 6 under the 950 round). 8w. Review 2026-12-11. Sponsor Risk manager.
- CRWD long 0.11x @ 262.66 (= entry after +6.5% Dec 8), stop 206. 31/0 revisions; the NSA post-quantum deadline
  (Jan 1). Thesis exit: a weekly close under 213.2. Never widened (Dec 7 BLOCK). Trail to 220 on a weekly close
  above the 278.94x3 short stops. FIRST to fund (net of 0.20%/wk carry ~-0.9%). 8w. Review 2026-12-14. Execution.
- IBM long 0.12x (0.04 @ 268.44; 285 on Dec 8, +6.2% on day one), stop 214. Low-beta quality on a 4-month base
  breakout + the post-quantum bid (Dec 9 PQC briefing, Dec 10 "Quantum Day": unverified). No trail before the DEEP
  (the Quant: 336 such spikes, 8w median +0.7% vs NDX, P(beat) 0.52). Thesis exit: a weekly close under 233. A daily
  close under 268 makes it the FIRST funder; a Dec 11 weekly close >= 280 trails the stop to ~236 and lifts the thesis
  line to a weekly close < 258. 0.12x is the most a January gap fits (-25% from 285 = the stop). Review 2026-12-14.
  Sponsor Technician.
- AAPL long 0.11x @ 346.17, stop 289 (past the 300 weekly low, the 200d 307.9). Low-beta quality, longs paid; trail
  only on a weekly close > 361. Third to fund. 8w. Review 2026-12-14. Sponsor Execution trader.
- TTWO long 0.12x @ 227.8, stop 172 (past the 183.86 52w low, the 177.35 2y low, 175). A record launch ($3.79B day-one
  retail, 32.5M pre-release units) against an un-raised FQ3 ($3.35-3.5B) and FY27 ($8.0-8.2B) guide: the Feb
  beat-and-raise; mid-December Circana is the swap test. E[xs] +3.75%/10w (Analyst). Review 2026-12-14. Analyst.
- TLT long 0.14x (0.17 @ 80.676), stop 75.2. A rates bet, not insurance (the Quant: corr -0.30 on 20 days but beta
  -0.10; event-day corr +0.30). Rule: dovish -> funds XYZ100 +4 lots Thursday; a 10y close > 5.08% -> EXIT Thursday;
  otherwise EXIT at Friday's review unless it beat XYZ100 Wed-Thu (refill SP500 +2 lots); a weekly close under 76.43
  exits. Price-only perp: ~-1.1%/8w of carry. Review 2026-12-11. Sponsor Strategist.
- Closed Dec 7: TSLA 0.025 @ 412.78 -> 365.22 (-$1.19, -0.55R): the 414 breakout failed and the merger premium left.

## Challengers (watch list)
- AVGO: not Thursday's beta step (0.11x at beta 1.6 = +0.18 beta, ~-1.15% net of 0.20%/wk carry; the Quant's base rate
  after beat-type jumps: 8w median -1.4% vs NDX). Only as CRWD's like-for-like swap after its Dec 9 print, on EPS >=
  $3.45 + an FQ1 AI guide >= the Street + a close > 318 after CPI; stop past the 278 low's sweep (246-256) (Analyst).
- META: buy the sweep of the 626.25 and 608.11x3 pools (608-628), stop ~515 past the 520.26 low (29-34% touch, ~1.8%
  of NAV), only into a freed slot (Technician, Strategist); platforms/consumer would go to ~7.6% of NAV at stops.
- SPCX: a daily close over 143 (the 141.71x3 short stops, the 140.24 100-day) proves the unlock absorbed; stop ~102
  past the 104.83 low; thesis exit a weekly close < 120.39 (Technician). Beta 1.4.
- SP500 +2 lots: TLT's refill. PANW only as CRWD's swap (at its 52-week high, OI +37% Dec 8). MRNA: the filing is
  dated (end-December) but the FDA's mRNA-standards review is a gap; ~-2% net of funding (Analyst). UNITREE: spot
  funding turned on longs. ORCL short only if an AI long joins, never into the Dec 14 print.

## Lessons (mechanics that still apply)
- A stop goes beyond where the last breakdowns WENT, not only beyond where the lows sit: check the underlying's
  sweep paths (`desk levels` THESIS-BREAK LEVELS) and put the stop past the shelf they ran to.
- A holding whose thesis is a dated event: the event itself is the invalidation, never "the event AND a price break"
  (TSLA, Dec 7: the stop guarded the chart while the deal decided the price). A holding the room scores at E[xs] ~0
  net of carry is exited BEFORE its dated binary, not after.
- An analog or a correlation must match the regime: ask "under which Fed?". None of the Quant's 13 negative-payroll
  prints came with a hiking Fed; TLT's first test (0.0% on a -1.8% NDX day) matched the hiking-cycle corr (-0.04),
  not the whole history's (-0.36); QQQ/TLT corr was +0.30 on 2022-23 FOMC+CPI days, +0.44 on 2026 FOMC days. Size a
  hedge on the regime's number.
- A bid on a hedge fills only when it isn't hedging: buy diversifiers at market while the risk is live; rest bids only
  on names we would not chase, at a level the tape is likely to revisit.
- Hyperliquid 429s: the egress IP's budget is shared by every desk command and the members' scripts. Nothing is sent
  when a 429 hits the handshake: check the exchange's open orders before any retry (never re-send blind), then wait
  ~60 s. Keep members' scripts light.
- Lots and the $10 minimum (it binds trims and remainders too): `--weight`/`--to-weight` floor to whole lots; pass a
  hair MORE on an open or add, a hair LESS on a trim. At $97 the smallest XYZ100 trim is 4 lots ($10.65 = 0.11x, beta
  -0.11); SP500 (3 x $7.2), TLT and every stock are hold-or-close, so a free slot costs 0.11x of index exposure. Compare
  a single-name beta step with index lots at weight x beta, net of carry (AVGO 0.11x = +0.18 beta at 0.20%/wk).
- A perp younger than ~30 days: its stop comes from the listed stock's history, never the perp's own lowest print,
  and the desk's correlation check is blind to it.
- A carry argument uses the 7-day average (`desk scout` fnd%wk), never one hour's spot rate (PANW, MINIMAX).
- At $97 the -15% ladder is a trapdoor: it closes every stock under ~0.2x whole, so band notional belongs in the core
  indices (the ladder halves them) and the stock sleeve stays low-beta (budget: sum of weight x beta <= ~1.3).
- A bond-ETF perp is price-only: TLT's perp gets no distribution (~0.38% per monthly ex-date), so its forecast carries
  the missed yield plus funding (~-1.1% per 8 weeks).
