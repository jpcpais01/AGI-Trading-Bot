## 2026-12-07 15:17 UTC DAILY — Held four; two sells rest at our number; no cash for 12 near misses
Think time: 94m 22s (session start -> decisions) · Stages: 3m 09s before the first · scouts 15m 29s · scan 1m 08s · research 21m 25s · censors 9m 28s · seats 16m 20s · collect 6m 03s · held 21m 21s · trades 0m 00s · ~2,100 markets read, 301 eligible and not held on the scouts' boards, 5 scouts picked 29 of the 50 on the agenda (plus 6 held and 15 from the scan's soonest, busiest, deadline-favourite and mover lanes); 50 forecast blind by 25 seats; 6 held bets reviewed in phase 2 with 4 researchers; 1 near miss sized (PASS, floor) · lanes geopolitics 14, politics 12, culture 10, tech 6, esports 3, finance 3, science 2 · mode LIVE
| Market | Ours blind → informed | Market | Blend | Action |
|---|---|---|---|---|
| Netanyahu out by Dec 13, 7472925 (held NO) | 45% → 38% (spread 7) | 61.0% | 49.5% | HOLD, edge +11.5 points on our side: no sitting date, no agreements tabled, Eisenkot "holding out for UTJ deal"; the legal last day, Mon Dec 14, falls after this market's 06:59 Israel cutoff |
| Next Israeli government sworn in by Dec 15, 6935423 (held NO) | 78% → 78% (spread 10) | 82.5% | 80.3% | SELL 7.18 NO at 0.200 as a maker, 8 hours: edge +2.2, under the bar; Mon Dec 14 sits inside this window, so only a failed vote makes No |
| NVIDIA files its Q3 FY27 10-Q by Dec 23, 7578113 (held NO) | 45% → 50% (spread 12) | 87.0% | 72.1% | HOLD, edge +14.9: EDGAR at 10:00 AM ET Dec 7 shows no 10-Q and no 8-K since the NT; the room moved up on "no misstatement" and no auditor exit; Wed Dec 9 is the tell |
| Lula names an STF justice by Dec 31, 2423671 (held NO) | 2.5% → 2% (spread 0.5) | 13.0% | 5.2% | HOLD, edge +7.7: Gaspar (Dec 7): the pick stays in 2027, a "guerra de dossiês ... até fevereiro"; the 13% is the midpoint of a 0.081 / 0.178 book |
| P vs BQP solved by Dec 31, 7588117 (held NO) | 0.5% → 0.4% (spread 0.2) | 3.2% | 1.1% | SELL 8.66 NO at 0.989 as a maker, 8 hours: edge +2.1, under the bar; a fill recycles ~$8.56 for the near misses |
| Sánchez out as Spain's PM by Jan 31, 5730984 (held NO) | 57% → 56% (spread 8) | 83.5% | 71.7% | HOLD, edge +11.8: no PP-Vox deal, nothing dated; the PP aims for the 2nd or 3rd week of January; both pact precedents land Jan 26-30 |
| Sánchez out by Jan 15, 5730983 (near miss) | 24% → 23% (spread 6) | 40.5% | 31.1% | PASS: our NO 68.9%, under the 75% floor |
Held: the six reviewed above (four HOLD, two maker sells at our number). The other 11 rode without review (not due):
  the Doomsday cluster (4), chip-export law, NATO x Russia, Huang x2, the Crimean Bridge, and two weather bets from
  before João's rule that settle on Dec 7's readings (Paris 2°C NO, Chicago 42-43°F NO). Three weather bets settled as
  losses (Wellington 19°C YES, Helsinki 5°C NO, Jeddah 30°C NO): nothing to claim.
Passed: 12 near misses at the blind number. Capped by cash ($0.70 free, under each minimum order of $3.30-$4.10):
  shutdown by Dec 12 (6364436) and by Dec 31 (6364437), Vitality wins the PGL Major (6684985), Trump and Xi hug at the
  G20 (7549986), Talarico TIME Person of the Year (2363845), Syrian troops enter Yemen (5426105), GTA VI 48M units
  (7150916), Hasina returns (7506658). Under the 75% floor at the blend: Trump's 100-119 Truth Social posts (7411748,
  our Yes 66.9%), Israeli government by Dec 11 (7643930, our No 61.9%), the NDAA law by Dec 31 (7592464, our No 50%),
  Sánchez by Jan 15 (5730983, above). Never traded: 7107393 (Le Pen's odds on a prediction site) and 7134601 (Huang as
  CEO plus NVDA's market cap) follow another market's price and should not have reached the agenda (the scan is fixed).
  The 44 new markets by reason (the shortlist's counts): our side under the 75% floor 20, edge under the bar 11, under
  the minimum order 9, spread too wide 3, gap under twice the cost 1.
Stopped because: the cash. 100% deployed before the council began ($89.72 of cost in 17 bets, $0.70 free; wallet pUSD
  $0.72), so only a sale could fund a trade; the two maker sells rest at our number for 8 hours and free about $10 if
  they fill, for the next council. 17 of 40 positions; the server's 24-hour limit leaves $150; 2 of its 10 open-order
  slots taken. NAV $86.16 on the wallet (-13.8% since the start).
Process notes:
- LEAK (our own numbers and side, not prices) in notes.blind.md: three theses.md lines wrapped onto a second line and
  slipped past the line-by-line filter: a watched header's "(our blind ... never held: the Dec 5 NO / bid expired
  unfilled)", a decimal of ours in the Netanyahu thesis, and "Related: held / 1090496". About 20 of 25 seats flagged it
  and set it aside; no fact card carried a price. Fixed in PR 87 (wrapped lines joined before filtering, our bare
  decimals dropped, "held <id>" caught); the three lines are reworded.
- Phase 2 asks: the first (Lula) gave the room's blind number and two seats flagged it as a forecaster aggregate; the
  Israel ask's blind reasons carried the Quant's own tree numbers and two seats flagged those. Both were ignored. An ask
  carries the seats' reasons without numbers from now on.
- Scan gap: two markets that follow another market's price reached the agenda (7107393, 7134601) and took research and
  seat time. Fixed in PR 87: in every lane, a market on another market's odds or price and a market-cap question are
  dropped (checked on 2,100 live markets: 15 odds and 28 market-cap markets drop, no false positives).
- `poly resolve` took over two minutes (284 markets one at a time) and outran the shell's timeout. Fixed in PR 87 (8
  threads, order kept). `status --sighted` showed the three settled weather losers as "MANUAL" and "claim it" at $0;
  fixed in PR 87.
- Phase 2 researchers ran 9-13 minutes against the 8-minute box (nudged at 11).
- Cash-starved for the third day: the wide pass (50 markets, 25 seats, ~73 minutes) fed six held reviews and no buys.
  The two maker sells are the first recycling the tools allow; João's call on a smaller pass when the wallet is empty
  is still open.
The sharpest thing said: "this Speaker (Kahana, Yashar) is on Eisenkot's side and can give him the regular Monday sitting, which falls outside the Dec 13 cutoff." (Short-seller, Netanyahu out by Dec 13)

## 2026-12-06 15:14 UTC DAILY — Held all five reviews; no cash for nine near misses
Think time: 91m 16s (session start -> decisions) · Stages: 2m 20s before the first · scouts 15m 39s · scan 1m 59s · research 23m 58s · censors 9m 34s · seats 15m 43s · check 3m 06s · collect 0m 09s · held 17m 55s · trades 0m 53s · 2,100 markets read, 326 eligible and not held, 5 scouts picked 35 of the 50 on the agenda (plus 3 held, 3 soonest, 3 busiest, 3 deadline favourites, 3 movers); 50 forecast blind by 25 seats, and a side review of 2 held bets with dated catalysts today (5 more seats, session 20261206-1408); 5 held bets reviewed in phase 2; 1 near miss sized (PASS, cash) · lanes geopolitics 15, politics 14, tech 8, culture 4, finance 4, esports 2, science 2, crypto 1 · mode LIVE
| Market | Ours blind → informed | Market | Blend | Action |
|---|---|---|---|---|
| Netanyahu out by Dec 13, 7472925 (held NO) | 24% → 21% (spread 6) | 65.0% | 41.3% | HOLD, edge +23.7 points on our side: the 7-day clock from a Monday plenum notice ends Mon Dec 14, hours after this market's 06:59 Israel cutoff |
| Next Israeli government sworn in by Dec 15, 6935423 (held NO; side review) | 56% → 62% (spread 15) | 71.5% | 66.9% | HOLD, edge +4.6: Ra'am "prepared to vote in favor" closes the tie; the timing (no deadline on the Speaker's plenum notice) is the path to No |
| AI-chip export licensing becomes law in 2026, 1426260 (held NO; side review) | 20% → 15% (spread 9) | 59.0% | 33.5% | HOLD, edge +25.5: no NDAA text five days before the Dec 11 deadline, chip controls one of four open hangups, the stopgap fallback drops the NDAA, and the Senate text has no blocking period |
| Lula names an STF justice by Dec 31, 2423671 (held NO) | 3% → 2.5% (spread 0.5) | 18.7% | 7.1% | HOLD, edge +11.6: Lula's own "não podem ter pressa" (Dec 4) now confirmed; the ~19% is the midpoint of an empty 0.125/0.249 book |
| Military action against the Crimean Bridge by Dec 31, 7337258 (held NO) | 11% → 9% (spread 3) | 21.0% | 14.0% | HOLD, edge +7.0: no strike or even an intercepted attempt since Nov 19; the book is falling toward us |
| US x Iran ceasefire continues through Dec 7, 7489691 | 91% (blind; spread 5) | 83.5% | 87.7% | PASS: the caps leave $0.70, under the $4.15 minimum order (and 3.7 points at the ask, under the bar) |
Held: the five reviewed above HOLD. The other 15 rode without review (not due); 5 of them are weather bets that ride to
  settlement (João, 2026-12-06): Helsinki 5°C and Jeddah 30°C (NO) came in against us today (their markets are
  settling); Wellington, Chicago and Paris settle Dec 7.
Passed: nine near misses at the blind number, every one capped by cash ($0.70 free): 7489691 (above), Grok 4.8+ by
  Dec 9 (7319585), shutdown by Dec 12 (6364436) and by Dec 31 (6364437), Trump and Xi hug at the G20 (7549986), Russia
  military action against an EU country (4713962, the Rules lawyer's UNTRADEABLE flag: a live UMA vote), Satoshi's
  identity revealed (1927582), Kimberly Powell out (6975336), Sánchez out by Jan 15 (5730983, our No under the 75%
  floor). Two "best AI model" markets (6949183 Dec 15, 2431412 end of December) were forecast blind and are never
  traded: Anthropic is one of their events' outcomes (recused; the scan now drops such fields). The 47 new markets by
  reason (the shortlist's counts): our side under the 75% floor 21, edge under the bar 14, under the minimum order 9,
  spread too wide 3.
Stopped because: the cash. 100% deployed before the council began ($99.30 of $100 cost in 20 bets, $0.70 free), so
  only an EXIT or a SELL could have funded a trade, and all five reviews held. 20 of 40 positions; the server's 24-hour
  limit leaves $120.62; 0 of its 10 open-order slots taken. NAV $89.09 (-10.9% since the start; the two weather bets
  that lost today cost $7.25).
Process notes:
- LEAK (our own numbers and side, not prices) in notes.blind.md: (a) "(35%; chair pass ...)" and "(26%; spread too
  wide)" on two passed weather markets; (b) a thesis's "Seats:" line with earlier seats' percentages (7578113); (c) our
  side in prose ("The NVIDIA 10-Q NO is the other side of the story", "it would double the doomsday bet", "Against
  us"); (d) a weather model's 56% in a weather thesis. Seats in every batch flagged them and every one set them aside. Fixed on
  this session's branch: blind_notes drops each form, weather entries whole.
- Stale main: the setup fetched only the journal branch, so `git merge origin/main` merged PR 61's main and the council
  started without PRs 62-81's rules until the chair fetched main (2 minutes). Fixed: step 1 fetches main too.
- Two held bets had catalysts dated today (Eisenkot's deadline tonight for 6935423; the NDAA/stopgap path for 1426260)
  but were "not due" by the scan's rules (moved 5 points, 3 days unpriced, ending in 3 days). A side review (EVENT
  path, session 20261206-1408, its own researcher, censor and five seats) ran them. Fixed: a held bet whose thesis's
  `- Next date:` falls within a day is due ("dated").
- Two "best AI model" markets took two research slots and ten seats' work although they could never be traded. Fixed:
  an event whose outcomes name our maker is recused at the scout boards and the scan.
- arena.ai refused every fetch (HTTP 403): added to the refused sites. Phase 1 research ran 24 minutes against the
  15-minute box (one researcher wrote nothing for 22 minutes until "write what you have now").
- Cash-starved: the wide pass (50 markets, 25 seats, ~70 minutes) could only feed the five held reviews. Cash frees as
  bets settle (three weather bets on Dec 7, the two Israel bets Dec 13-15, the Doomsday opening bets after Dec 20)
  or with a deposit.
The sharpest thing said: "28% needs a reason the vote comes by Sunday Dec 13 (a special session), and I have not seen one." (Quant, Netanyahu out by Dec 13)

## 2026-12-05 15:27 UTC DAILY — Seven bets; the cash ran out before the edges did
Think time: 104m 48s (session start -> decisions) · Stages: 1m 14s before the first · scouts 15m 43s · scan 1m 18s · research 24m 05s · censors 14m 24s · seats 24m 12s · collect 0m 13s · held 13m 07s · trades 10m 31s · 2,100 markets read, 395 eligible and not held, 5 scouts picked 36 of the 50 on the agenda (plus 4 held, 4 busiest, 3 deadline favourites, 3 movers); 50 forecast blind by 25 seats; 18 taken to phase 2 (4 held reviews) and sized one by one · mode LIVE
| Market | Ours blind → informed | Market | Blend | Action |
|---|---|---|---|---|
| Wellington high exactly 19°C on Dec 7, 7596530 | 31% → 36% | 5% | 14.7% | BUY YES 37.89 @ 0.06 at the ask ($2.29), edge 8.6 points after costs |
| Chicago high 42-43°F on Dec 7, 7598262 | 25% → 24.5% | 47% | 34.9% | BUY NO 9.94 @ 0.55 at the ask ($5.49), edge 9.8 |
| Paris high exactly 2°C on Dec 7, 7596470 | 13% → 17% | 33% | 24.1% | BUY NO 7.83 @ 0.69 at the ask ($5.42), edge 6.7 |
| Avengers: Doomsday opens under $400M, 7491736 | 65% → 61% | 15% | 34.4% | BUY YES 27.42 @ 0.18 at the ask ($4.98), edge 16.3 (group doomsday) |
| Spider-Man: Brand New Day keeps 2026's best opening, 678445 | 55% → 50% | 9.5% | 24.5% | BUY YES 39.63 @ 0.10 at the ask ($4.00), edge 14.4 (group doomsday, now $19.71 of its ~$19.8 cap) |
| NVIDIA files its Q3 FY27 10-Q by Dec 23, 7578113 | 58% → 54% | 91% | 77.5% | BUY NO 16.09 @ 0.10 at the ask ($1.68), edge 12.0 (hedges the held Huang line) |
| Jensen Huang resigns or is removed again by Dec 31, 7287077 | 7.5% → 7.5% | 15.4% | 10.8% | BUY NO 6.81 @ 0.842 post-only, resting 8h ($5.73, capped by cash), edge 4.6 (3.4 at the ask; group huang) |
| Helsinki high exactly 5°C on Dec 6, 7570822 (held NO) | 49% → 47% | 70% | 59.0% | HOLD, edge +11.0 on our side |
| Jeddah high exactly 30°C on Dec 6, 7570844 (held NO) | 38% → 34% | 52% | 42.8% | HOLD, edge +9.2 |
| Lula names an STF justice by Dec 31, 2423671 (held NO) | 4% → 4% | 30.9% | 12.0% | HOLD, edge +18.9: the ~31% is the midpoint of an empty 0.135/0.485 book, not news |
| Netanyahu out by Dec 13, 7472925 (held NO) | 41% → 42% | 59.5% | 50.8% | HOLD, edge +8.7 |
| Netanyahu out by Dec 20, 7472924 | 58% → 62% | 86% | 76.0% | PASS (chair) on a TRADE NO ($2.65, edge 9.0): Shabbat ends ~15:30 UTC and the deciding fact (a notice to Herzog Sunday, or an extension) lands within hours; Hebrew-press insiders sit on the other side; the group holds $6.06 on the same Sunday outcome |
| Netanyahu the next leader out before 2027, 2750302 | 58% → 59% | 83% | 72.6% | PASS (chair) on a TRADE NO ($2.86, edge 9.4): the same reason |
| London high exactly 8°C on Dec 7, 7596455 | 29% → 35% | 47.5% | 41.1% | PASS (chair) on a TRADE NO ($2.70, edge 4.6): just over the bar, it rests on the night-split weight; day-before temperature markets backtest as priced right; three Dec 7 city bets already in |
| Amsterdam high exactly 6°C on Dec 7, 7596788 | 22% → 26% | 46.5% | 35.6% | PASS: spread 7 points (limit 6) |
| OpenRouter under 260T tokens, week of Nov 30, 7308354 | 57% → 95% | 94.5% | 94.8% | PASS: no edge; the settled weeks (Nov 16 210-220T, Nov 23 250-260T) and the Dec 5 slump moved the room to the book |
| Satoshi moves Bitcoin in 2026, 1144471 | 0.5% → 15% | 18.3% | 16.6% | PASS (chair), UNTRADEABLE: a hacked Arkham "Satoshi" tag on a 2009 wallet that moved coins Dec 5; Yes proposals disputed on UMA; a vote on a hacked label is not a forecast |
| Russia military action against an EU country by Dec 31, 4713962 | 5% → 13% | 34.7% | 22.0% | PASS (chair), UNTRADEABLE: a live UMA dispute (7 rounds) over whether the Nov 19-20 Kh-101s were "directed at a target within" Poland; the cash was gone too |
Passed:
- The doomsday group's cap kept out 678447 (Doomsday best opening, the mirror of 678445), 7512268 (<$1B domestic) and
  6439063 ($360-400M): the cap, not the edge.
- Ten near misses wait with no cash (Bieber, measles 8,500 and 10,000, Lutnick testifies, Sánchez Jan 15, OpenAI
  Millennium, the Doomsday trio above, the Iran ceasefire Dec 7). 7489691 and 6831497 (US x Iran ceasefire) carry the
  Rules lawyer's UNTRADEABLE flag (a live dispute and venue discretion over how strikes are dated) and were not taken
  to phase 2.
- The other 22 of the 50: 20 showed no edge at the blind numbers (17 under the bar, 2 gaps under twice the cost, 1
  spread too wide) and 2 small blind edges found no cash. None is sized on a blind number.
Stopped because: the cash. 100% deployed, $0.00 free, 20 of 40 positions, 5 of the server's 10 open-order slots; the
  server's 24-hour limit has $29.62 left. NAV $100.00.
Process notes:
- LEAK (structural): notes/theses.md's held and watched entries carry our post-reveal informed numbers; 12 seats
  reported seeing them on the same or sibling markets and set them aside. Fix on this session's branch: seats read
  notes.blind.md (dated facts and rules only).
- Two batch-1 seats re-ran a weather script in their shared role folder that a batch-2 seat had overwritten; it
  printed KORD/EHAM output (batch 2's markets). Not used. Fix: per-seat folders /tmp/seat_<role>/<s>/b<k>/.
- The seats' questions for phase 2 (Q lines) were carried by hand; `forecast --collect` now records them and
  `p2brief` prints them for the researcher.
- Open-Meteo refused requests from ~15:05 UTC (its daily limit), so the held weather reviews ran without a fresh
  ensemble (MET Norway, FMI, DWD MOSMIX and the station feeds stood in).
- Informed asks lived in a price-free folder (/tmp/poly_asks) apart from the priced researcher briefs; no seat
  reported a price in an ask.
The sharpest thing said: "Ticking Part II is how a filer gets the extension at all, so nearly every late filer does it." (Short-seller, NVIDIA 10-Q)

## 2026-12-05 01:20 UTC DAILY — Thirteen No bets; twelve passes after a second look
Think time: 130m 47s (session start -> decisions; inside the 3-hour box) · Stages: 48m 11s before the first · research 15m 27s · seats 18m 47s · collect 2m 10s · reveal 46m 11s · 2,100 markets read, 441 eligible, 5 scouts picked 34 of the 50 on the agenda; 50 forecast blind by 25 seats; 25 taken to phase 2 and sized one by one · mode LIVE (the first wide council)
| Market | Ours blind → informed | Market | Blend | Action |
|---|---|---|---|---|
| Helsinki high exactly 5°C on Dec 6, 7570822 | 37% → 47.5% | 71.5% | 60.1% | BUY NO 11.48 @ 0.30 at the ask ($3.47), edge 9.7 points after costs; filled |
| Jeddah high exactly 30°C on Dec 6, 7570844 | 27% → 32% | 49.5% | 40.4% | BUY NO 7.31 @ 0.52 at the ask ($3.82), edge 7.3; filled |
| Sánchez out as Spain's PM by Jan 31, 5730984 | 25% → 55% | 75% | 65.7% | BUY NO 5.39 @ 0.26 at the ask ($1.40), edge 8.3; filled |
| Next Israeli government sworn in by Dec 15, 6935423 | 42% → 54.5% | 69% | 61.7% | BUY NO 7.18 @ 0.32 at the ask ($2.30), edge 6.3; filled (group israel-government) |
| Netanyahu out by Dec 13, 7472925 | 22% → 44.5% | 65.5% | 55.2% | BUY NO 10.73 @ 0.35 at the ask ($3.76), edge 9.8; filled (group israel-government, $6.06 on one question) |
| Avengers: Doomsday opens at $400M+, 6439064 | 27% → 45.5% | 86.5% | 69.8% | BUY NO 33.11 @ 0.14 at the ask ($4.68), edge 16.1; filled (group doomsday) |
| Doomsday $1B domestic by Jan 15, 7371825 | 23.5% → 34% | 85.5% | 63.5% | BUY NO 41.53 @ 0.15 at the ask ($6.28), edge 21.3; part filled, the rest rests (group doomsday, $10.96) |
| AI-chip export licensing becomes law in 2026, 1426260 | 3% → 29% | 58.5% | 43.1% | BUY NO 13.86 @ 0.43 at the ask ($5.99), edge 13.6; part filled |
| NATO x Russia military clash by Dec 31, 1090496 | 4.5% → 4% | 12.5% | 7.2% | BUY NO 9.09 @ 0.88 at the ask ($8.00, the 8% cap), edge 4.8 |
| P vs BQP solved by Dec 31, 7588117 | 1% → 1% | 7.5% | 2.8% | BUY NO 8.69 @ 0.92 post-only ($7.99), edge 4.7 (3.9 at the ask); never reached the book (the ask fell to 0.92), cancelled 01:31 and bought 8.66 @ 0.92 at the ask ($8.00, edge 4.7) |
| Jensen Huang arrested by Dec 31, 6977084 | 1% → 1% | 7.8% | 2.8% | BUY NO 8.62 @ 0.927 at the ask ($8.00, the cap), edge 4.4 (group huang) |
| US government shutdown by Dec 31, 6364437 | 15% → 17.5% | 26% | 21.4% | BUY NO 5.91 @ 0.74 post-only, resting 8h ($4.37), edge 4.6 (3.4 at the ask; group shutdown) |
| Military action against the Crimean Bridge by Dec 31, 7337258 | 15% → 11.5% | 28.5% | 18.5% | BUY NO 9.69 @ 0.74 at the ask ($7.17), edge 7.5 |
| Warsaw high exactly 1°C on Dec 6, 7570321 | 35% → 52% | 62% | 57.1% | PASS (chair): 4.7 only at a resting NO bid, 2.9 at the ask; a bid in a 36-hour market fills when new runs firm up 1°C |
| UMich December final in 53.0-55.9, 7359730 | 17.5% → 42.5% | 51.5% | 47.0% | PASS (chair): on the 4-point floor only at a resting bid (1.3 at the ask), on revision figures read from snippets |
| Lutnick out as Commerce Secretary by Dec 31, 1796706 | 8% → 12% | 15.5% | 13.7% | PASS: edge 1.2 at the ask, 1.8 at a bid |
| US x Iran ceasefire through Dec 7, 7489691 | 93% → 54.5% | 52% | 53.5% | PASS: spread 10 points (limit 6); the blend sits on the crowd |
| Netanyahu out by end of 2026, 567688 | 55% → 76.5% | 84% | 80.5% | PASS: edge 2.5 at the ask, 3.5 at a bid |
| US x Iran ceasefire through Dec 22, 7503886 | 84.5% → 44% | 25.5% | 34.1% | PASS: spread 7 points (limit 6) |
| Exactly 2 carriers in CENTCOM on Dec 31, 7343731 | 72% → 89% | 93.8% | 91.8% | PASS: edge 2.0 at the ask, 2.1 at a bid |
| Lutnick testifies publicly by Dec 17, 7547386 | 11% → 80.5% | 81.5% | 81.0% | PASS: edge 0.5 at a bid (a first ask that left out four facts gave 62.5 and a TRADE NO; caught) |
| Spider-Man: Brand New Day 2026's top domestic grosser, 678414 | 90.5% → 85% | 76% | 80.9% | PASS (chair) on a TRADE (maker YES $5.10): 4.9 only at a resting bid; it would double the doomsday bet |
| Delcy Rodríguez Venezuela's leader at the end of 2026, 1105742 | 22% → 13% | 5.5% | 8.5% | PASS: edge 2.5 at the ask, 3.0 at a bid |
| Jensen Huang out as Nvidia CEO again by Dec 31, 7287077 | 6.5% → 11% | 18% | 14.1% | PASS: edge 2.6 at the ask, 3.9 at a bid |
| US government shutdown by Dec 12, 6364436 | 13.5% → 16.5% | 22% | 19.1% | PASS: edge 1.7 at the ask, 2.9 at a bid |
Held: Lula names no STF justice by Dec 31 (2423671): HOLD, not due for review (priced Dec 4, within 5 points since).
Passed:
- The other 25 of the 50: 21 showed no edge even at the blind numbers; 4 with a blind edge were not taken to phase 2
  for the clock (7402971 measles, 2252540 Tesla-SpaceX, 7288071 NiP, 7105278 Germany GDP) and 916715 (Starship
  launches) had no phase-2 research. None is sized on a blind number.
- The big blind gaps were research gaps: the room's 93% and 84.5% on the Iran ceasefire lacked November's near-weekly
  US strikes; its 11% on Lutnick lacked the Dec 2 "See you on the 17th"; its 3% on the chip law lacked the NDAA ride.
  Phase 2 moved every one toward the crowd and sized only what survived.
- Lutnick testifies: the chair's first ask carried a condensed version of the research and left out four dated facts;
  the seats' 62.5 printed a TRADE NO; with the full facts they gave 80.5 and the edge vanished. Fix filed: the ask
  carries the researcher's sections whole.
Stopped because: the clock (130 minutes): phase 2 sized every shortlisted market it had researched, and the rest had
  the smallest worth. After the orders: wallet cash $41.36, $16.36 of it reserved by 4 resting orders; NAV $99.76.
Process notes: Anthropic's safeguards stopped four seats (beat-1, beat-2, quant-4, rules-5) mid-brief on wording that
asked for "reasoning" in a draft file; their batches ran with four seats. PR 71 fixed the seat wording mid-session.
The chair's first `size` on P vs BQP passed `--q-informed 1` (read as 100%) and printed TRADE YES $8; nothing was
recorded; the parser fix is in this session's PR.
The sharpest thing said: "Putin has banned military equipment and munitions from crossing the bridge, which takes away much of Ukraine's reason to come back." (Short-seller, Crimean Bridge)

## 2026-12-04 22:05 UTC ORDER — Lula: the waiting bid swapped for a buy at the ask (João's instruction)
João, 21:57 UTC: "stop waiting for things to fill. If the market order possible right now still has a very good edge
from what we think the real odd is, then just put it." The council's numbers stand; only the order changed.
| Market | Ours informed | Market | Blend | Action |
|---|---|---|---|---|
| Lula announces an STF nominee by Dec 31, 2423671 | 3% | 17.3% | 7.5% | CANCEL the resting bid (ticket :1, nothing filled); BUY NO 9.39 @ 0.85 at the ask ($7.99, 8% of NAV, the cap), edge 7.4 points after costs |
- News check right before the order (22:00 UTC): Brazilian outlets (Brasil de Fato, Dec 2; O Tempo, DGABC, O Liberal,
  Dec 4) report Lula left the nomination to 2027 and asked supporters for patience; nothing points the other way.
- The rule changed with it (PR 60): `size` buys at the ask when the edge there clears the bar, and rests a bid inside
  the spread only as the fallback.

## 2026-12-04 21:11 UTC DAILY — One bet: Lula names no STF justice this year
Think time: 116m 49s (session start -> decisions; 57 minutes over the hard stop, see Lessons) · 8 markets · lanes politics 2, esports 2, culture, tech, geopolitics, weather · mode LIVE (first live council)
| Market | Ours blind → informed | Market | Blend | Action |
|---|---|---|---|---|
| Lula announces an STF nominee by Dec 31, 2423671 | 5% → 3% (spread 2) | 17.4% | 7.5% | BUY NO 9.96 @ 0.803 maker ($8.00, capped at 8% of NAV), resting 8h |
| Tesla-SpaceX merger officially announced by Dec 31, 2252540 | 42% → 44% (spread 4) | 52.0% | 48.0% | PASS (chair): `size` printed TRADE NO 5 @ 0.47 at exactly the 4-point floor |
| US measles at least 8,000 in 2026, 7402971 | 72% → 80% (spread 6) | 86.5% | 83.5% | PASS: edge 3.0 points after costs |
| Russia-Ukraine exchange of 1,000+ by Dec 15, 7373957 | 25% → 22% (spread 4) | 17.5% | 19.7% | PASS: edge 2.2 points |
| NiP to the playoffs, PGL Major, 7288071 | 65% → 60% (spread 5) | 58.5% | 59.3% | PASS: edge 0.8 points |
| The Hunting Wives S2 the top US Netflix show this week, 7547023 | 44% → 47% (spread 24) | 94.0% | 78.8% | PASS: spread 8 points, over the 6-point limit to make |
| Dust II most played map, PGL Major, 7323575 | 89% → 89% (spread 2) | 90.5% | 89.8% | PASS: edge 0.7 points |
| Congress AI or quantum encryption hearing by Jan 31, 7562199 | 92% → 92% (spread 3) | 93.5% | 92.8% | PASS: edge 0.7 points; recused in spirit in any case |
Held: none (the first council of the live period).
Passed:
- Tesla-SpaceX (the chair's pass on a TRADE): the edge sat exactly on the 4-point floor in a market that moved 20 points in a day; a NO bid resting 8 hours overnight fills mostly when news moves Yes up, a cost the floor does not price. The room's 44 against the crowd's 52 is within one night's news.
- Measles: phase 2 found that CDC kept updating the measles tracker through the whole 2025 shutdown and posted in both 2025 holiday weeks; every seat moved up (72 → 80) and the edge fell under the floor. The blind room had priced a page freeze and skipped holiday posts that history says do not happen.
- The Hunting Wives: the widest gap of the day (47 against 94). The crowd reads the in-app daily list (#1 on Nov 30, Dec 1, Dec 3 and Dec 4; Karen Read #4; Pride and Prejudice on no list) as the weekly answer; the room split on whether that list ranks views or pooled hours, and it ranks the whole series. The 8-point book is over the limit to make, so no trade either way; the Dec 8 list will score the split.
- Exchange and NiP: phase 2 moved the room toward the crowd (Russia calls the swap "deadlocked", no date by Dec 4; NiP near 21% to beat Vitality in the match markets), and the edges vanished.
- Congress hearing (7562199): the deciding hearing (Dec 10, House Homeland Security cyber subcommittee) was called over research by Anthropic, the seats' maker; three seats disclosed it. Forecast like any other, never traded (design section 2, recusal in spirit). It was a PASS on the edge anyway.
- No LEAK: 222 cards, none held by the lint; the Short-seller and the Quant found none in the round-2 cards.
The sharpest thing said: "The veto can take away its comfort maps" (Short-seller, on NiP: Vitality plays neither Ancient nor Nuke; the match markets later priced NiP near 21% against Vitality)

