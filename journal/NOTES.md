# Running notes (keep short, rewrite each session)

## The mandate (João, 2026-12-04 06:10-06:16 UTC; CLAUDE.md "The design")
Net long 1.5-1.7x of NAV in 2-3 ETFs (the core index among them) + 6-12 stocks, held 2-26 weeks. Leverage follows each
holding's stop (at most 2x); the core index may carry a disaster stop near liquidation. "You'll be competing against
me": the record is NAV vs QQQ, and vs João's own book. Bolder themes: robotics, space, nuclear, quantum, bio, AI compute.
The desk restarted from cash at the re-base below; earlier periods are archived and not to be read.

## Market view (PORTFOLIO QUICK 2026-12-09 18:05 UTC)
Strategist: the 25bp hike is in the price (the 13w bill at 4.25%, FedWatch ~94-95%) and so is the event premium (VIX9D/VIX
1.09); the 10y fell 10bp in 5 days (4.97%), so the dovish read is half spent; the risk is the dots (Warsh called the SEP
ineffective and set up a dots task force: the 2027 median may be unusable) and core CPI (cons +0.2%; Continuum 0.3%).
Liquidity still drains: HY at 0.04 of its range, the dollar 0.94, the Nasdaq-100 under its 50- and 200-day. Dec 9: cyber
flushed in sympathy with a NET-only rumor (NET -9.8% on unverified outage claims on X, one from a parody account; CRWD
-5.4%, PANW -4.5%, MSFT -3.0%), semis +1.5% (MU +9.1% as its buyback restarted), bitcoin +7.4%. VIX 21.5, fear/greed 29.
XYZ100 ~26,720, under its falling 50-day (~28,500) and 200-day (28,179). The Quant: 40-session ladder odds ~18% at
blended vol (12.6-25%), up from 10.6-13.7%; +4.6 pts per +0.1 of beta. Dated: FOMC Wed Dec 9 19:00 UTC (presser 19:30),
AVGO that night; CPI Thu Dec 10 13:30 UTC, the 30y reopening after it, COST that night (EPS ~$5.03, not the brief's
$4.90); Barkin Fri Dec 11; ORCL Mon Dec 14 + the DEEP; PPI Tue Dec 15; MU and BB Thu Dec 17; TTWO's Circana mid/late
December; IBM and AAPL late January; LLY and TTWO early February.

## Thursday's playbook (QUICK Dec 9; ONE beta step per council, Friday included: Risk)
- DOVISH = core CPI <= 0.2% AND (the 2027 dots median <= 4.6%, or with no usable dots the 5y <= 4.72% at the council)
  -> sell TLT; buy XYZ100 +4 lots only if VIX < 20 AND net beta after <= 0.92 (~0.89, core 0.99x); else no refill
  (~1.50x, argued until Monday). AVGO then waits for Monday's DEEP.
- HAWKISH = a 10y close > 5.08% (Wed or Thu, whatever the dots) -> TLT exits; no beta step before the DEEP (~1.50x).
- MUDDLE -> one step at Friday's council (<= 0.92): AVGO per its gate, or TLT's Friday rule (it exits unless it beat
  XYZ100 over Wed-Thu) with the XYZ100 +4-lot refill: never both on one council (together beta 0.98).
- Every refill is XYZ100 +4 lots (core 0.99x of the 1.0x cap); SP500 +2 more lots would be 1.03x: refused. The core:
  -4 lots on a daily close < 24,910, or at an EVENT council on a 50bp hike or a 2027 median >= 5.1%.
- AVGO GATE (Friday's council, muddle only, 0.11x funded by SP500 -2 lots): non-GAAP EPS >= $3.82 AND AI semis >=
  $22.0B; an FQ1 AI-semis guide >= $25B; Thursday's 21:00 close > 318 and <= 340, holding >= half the print gap; and
  the room's FORECAST must beat index lots net of carry (Quant: lots ~-0.15% net vs AVGO ~-1.3%). Else Monday's DEEP or
  killed.
- Funding order for a better idea: SP500 -2 lots (CRWD's parked slot) -> IBM (a daily close < 268) -> TTWO (a daily
  close < 220 after Circana, or a unit cliff) -> COST (after Friday) -> AAPL. Smallest XYZ100 trim: 4 lots (~$10.7).
- Never trade Wed 18:45-20:00 UTC (FOMC), Thu 13:15-14:45 UTC (CPI, the open), COST Thu 21:00 - Fri 14:45 UTC; AVGO
  never on the overnight book.

## The portfolio (QUICK Dec 9 18:05 UTC: net 1.65x on fills, beta 0.79, 14.9% at thesis stops, margin 82%, 8/15 slots)
NAV 0.9867 (-1.33%, max DD -3.2%) vs the QQQ proxy -0.90% (max DD -2.0%): alpha -0.43 pts. 3 ETFs + 5 stocks: argued
until Monday's DEEP (CRWD's slot sits in index lots because no candidate beat them; AVGO Friday under its gate; UNITREE,
META, MRNA at the DEEP).
- XYZ100 long core 0.50x (0.0018 @ 26,937), disaster stop 15,228 (liq). The dial, held through FOMC/CPI; it takes TLT's
  +4-lot refill. Review 2026-12-14. Sponsor Quant.
- SP500 long core 0.38x (0.005 @ ~7,285.7; +2 lots @ 7,238.6 on Dec 9 for CRWD's slot), disaster stop 4,091.9 (liq).
  The breadth leg plus CRWD's parked beta (0.15x x 0.6 = 0.09); those 2 lots fund the next idea. A weekly close under
  6,882.66 re-opens the split. E[xs] +0.5%/8w. Review 2026-12-14. Sponsor Strategist.
- LLY long 0.15x @ 1,415.2, stop 1,068 (past the 1,079 weekly low, the 1,109-1,131 shelf, the 200d 1,138). GLP-1
  compounding at ~0 beta, 4/0 revisions; catalyst the early-Feb print + 2027 guide. Dead on a GLP-1 pricing order or
  a 2027 guide < +15%. Tail written (Short-seller): a pricing order gaps it through 1,068: -20% = 3.0% of NAV. 3.8% of
  NAV at its stop: no add. E[xs] +2%/9w. Review 2026-12-14. Sponsor Analyst.
- COST long 0.12x @ 1,106.7 (1,082 now), stop 944. Ballast, beta -0.2; the scout's #1 score. HOLD THROUGH Thursday's
  print (decided three times; the bar is EPS ~$5.03; options price +/-2.6-4.4%; a -8% gap ~1.0% of NAV). A Friday close
  under 981 (the 100/200-day) EXITS at the review; the 944 stop (6 under the 950 round) is re-mapped Friday after 14:45
  UTC from the post-print map. 8w. Review 2026-12-11. Sponsor Risk manager.
- IBM long 0.12x (0.04 @ 268.44; ~285 Dec 9, holding the Dec 8 spike while cyber fell), stop 214. Low-beta quality on a
  4-month base breakout + the post-quantum bid. Thesis exit: a weekly close under 233. A daily close under 268 (under
  the 267.21 breakout low) makes it the FIRST stock to fund; a Dec 11 weekly close >= 280 trails the stop at the DEEP to
  ~229 (past the 233.36 weekly low and the 232.4 value-area low: 236 sat inside that sweep) and lifts the thesis line to
  a weekly close under 258. E[xs] +0.65%/8w. Review 2026-12-14. Sponsor Technician.
- AAPL long 0.11x @ 346.17, stop 289 (past the 300 weekly low, the 200d ~308, above the 273.75 swing low; noise 2%).
  Low-beta quality, longs paid; trail only on a weekly close > 361, then to ~322 past the 325.3-325.8 weekly lows. 8w.
  E[xs] +1.2%/7w. Review 2026-12-14. Sponsor Execution trader.
- TTWO long 0.12x @ 227.8 (239 now), stop 172 (past the 183.86 52w low, the 177.35 2y low, 175). A record launch against
  an un-raised FQ3 ($3.35-3.5B) and FY27 ($8.0-8.2B) guide: the Feb beat-and-raise. NEW: a daily close < 220 (the
  100/200-day and weekly-low cluster) after Circana, or a Circana showing a post-launch unit cliff, makes it the first
  stock to fund. E[xs] +3.75%/9w (Analyst), +0.5% (Short-seller). Review 2026-12-14. Sponsor Analyst.
- TLT long 0.14x (0.17 @ 80.676), stop 75.2. A rates bet, not insurance (event-day beta to the Nasdaq-100 +0.15 on
  2022-23 FOMC/CPI days: it adds a little variance). Rule: Thursday's playbook above; a weekly close under 76.43 exits.
  Price-only perp: ~-1.1%/8w of carry. E[xs] -0.75%/7w. Review 2026-12-11. Sponsor Strategist.
- Closed Dec 9: CRWD 0.04 @ 262.66 -> 247.83 (-$0.59, -0.26R): E[xs] -1.9% net of carry into the Fed, no dated catalyst
  (7/7; sold above the 243.7-245.6 stop cluster). Closed Dec 7: TSLA 0.025 @ 412.78 -> 365.22 (-$1.19, -0.55R).

## Challengers (watch list)
- AVGO: Friday's gate above (muddle only); otherwise Monday's DEEP, against index lots, not against a holding.
- UNITREE (Analyst): Monday's DEEP with `desk levels UNITREE --side long --horizon 8w` (stop from the listed stock's
  history); score +1.09, corr 0.30, beta 0.9, weekly vol 14%; longs PAID ~0.43%/wk on the 7-day average (spot -1.5bp/h).
- META: buy the sweep of the 626.25 and 608.11x3 pools (608-628), stop ~515 past the 520.26 low, only into a freed
  slot; platforms/consumer would go to ~7.6% of NAV at stops (5.6% now, cap 8%).
- SPCX: a daily close over 143 proves the unlock absorbed; stop ~102 past the 104.83 low; thesis exit a weekly close <
  120.39 (Technician). Beta 1.4.
- MRNA: the scout's best out-of-cluster score (+1.27); the FDA mRNA-standards review is a gap; ~-2% net of funding.
- Killed: TSM (Dec 9: corr 0.89, beta 1.6, "a levered index"). The cyber cluster (PANW, BB, NET) needs a dated,
  non-headline catalyst to come back. ORCL short only if an AI long joins, never into the Dec 14 print.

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
- Data hygiene: a carry argument uses the 7-day average (`desk scout` fnd%wk), never one hour's spot rate; a perp
  younger than ~30 days takes its stop from the listed stock's history (the correlation check is blind to it); check a
  consensus figure's basis before writing a test on it (Dec 9: the brief's AVGO $3.45 vs the Street's $3.82 non-GAAP,
  COST $4.90 vs ~$5.03).
- A swap rule ("sell X for Y if Y passes its tests") must also ask whether Y beats index lots net of carry: on Dec 9
  neither CRWD (-1.9% net) nor AVGO (-1.3%) beat SP500/XYZ100 lots (~0), so CRWD's slot went to index lots.
- At $97 the -15% ladder is a trapdoor: it closes every stock under ~0.2x whole, so band notional belongs in the core
  indices (the ladder halves them) and the stock sleeve stays low-beta (budget: sum of weight x beta <= ~1.3).
- A bond-ETF perp is price-only: TLT's perp gets no distribution (~0.38% per monthly ex-date), so its forecast carries
  the missed yield plus funding (~-1.1% per 8 weeks).
