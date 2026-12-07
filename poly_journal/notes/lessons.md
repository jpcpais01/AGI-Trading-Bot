# Lessons (the live period, from 2026-12-04; blind-safe: no prices)

- 2026-12-04 (20261204-1914, the first live council): the council ran 117 minutes against a 60-minute hard stop.
  Phase 1's four researchers had no time box and took 25-38 minutes retrying sites that refuse cloud IPs (HLTV,
  Liquipedia, FlixPatrol, the Wayback Machine); even with an 8-minute box, phase 2's researchers took 18-24 minutes,
  because "write what you have now" reaches a researcher only at its next tool call. Fix (PR 54): a ~10-minute,
  ~12-search box in the researcher's brief, blocked sites skipped after one try, files written as answers come in, one
  researcher per two markets. Next: launch phase 2 research the moment the last sealed final lands, and start the
  Censor on whatever files exist at 15 minutes.
- 2026-12-04: the daily scan's "other outcomes" lists came from the top-2,000 fetch (Dust II's sheet named one other
  map of six) and followed trading volume. Fixed in PR 54: each agenda event's outcomes come from the event, sorted
  naturally.
- 2026-12-04: the Censor's unlinted cards sat in the blind research folder beside the clean file, and five parallel
  Censor batches had to be merged by hand. Fixed in PR 54: batches go to ledger/censor/<session>/ and the lint reads
  them all.
- 2026-12-04, measles: the blind room discounted a page freeze in a funding lapse and skipped holiday posts; phase 2
  found CDC kept the measles tracker updating through the whole 2025 shutdown and posted in both 2025 holiday weeks.
  For a "count by date X" market, ask in phase 1 how the publisher behaved in the last shutdown and the last holidays.
- 2026-12-04, The Hunting Wives: the room split for an hour on whether Netflix's in-app daily list ranks views or
  hours, with no direct source either way. The crowd read the daily list as the answer. Score it on Dec 8; until then,
  treat "which metric does this list use" as a phase 1 question for the researcher, with Netflix's own methodology page
  as the target.
- 2026-12-04, recusal in spirit: a market whose deciding event was called over research by the seats' maker (the
  Dec 10 hearing on frontier AI and encryption) is forecast like any other and never traded.
- 2026-12-04, the chair's pass at the floor: when `size` prints TRADE with the edge exactly on the 4-point floor in a
  market that moved 20 points in a day, a maker bid resting overnight is mostly filled by news against it; pass, or
  rest it for fewer hours. PR 56 made the pass a recorded command (`size --chair-pass "<why>"`); this
  council had to write its row by hand.
- 2026-12-04, the first live order was invisible: the executor never reports back, so the chair read the order's
  public book by hand to confirm the server had placed it (it was there about 8 minutes after the push), and the
  stats card left it out (the card drew only fills), called the chair's pass "too close to the crowd" and lost two
  names holding commas. Fixed in PR 57: `poly status --sighted` marks each resting live order in the public book or
  not, and the card draws this council's resting bids.
- 2026-12-05 (20261204-2308, the first wide council): the chair typed `--q-informed 1` meaning 1% and `size` read it
  as 100% (TRADE Yes at the cap). Caught before `--record`. PR 73: a bare 0, 1 or 100 is refused; write 1% or 0.01.
- 2026-12-05: the big blind gaps (20-60 points from the crowd on a dozen markets) were research gaps, not edges: the
  blind room did not have November's near-weekly US strikes on Iran, Lutnick's "See you on the 17th", or the chip law's
  ride on the NDAA. Treat a gap that size as missing research until phase 2 shows otherwise; size nothing on a blind
  number a seat flagged as made "without" a fact.
- 2026-12-05, Lutnick: the chair's first phase 2 ask condensed the research and left out four dated facts; the seats
  said 62.5 and `size` printed a No; with the facts whole they said 80.5 and the edge vanished. The ask carries the
  researcher's sections whole, minus prices (PR 73).
- 2026-12-05: seats were sent prices in phase 2 (the prompt said so; the seat brief forbids it) and four flagged a LEAK;
  one rightly refused to open a ledger path. Asks are facts only, inline (PR 73).
- 2026-12-05: phase 2 researchers ran 21-36 minutes against an 8-minute box, mostly retrying sites that refuse
  (Axios, The Hill, Forbes, USNI, commerce.gov). `poly p2brief` (PR 73) lists the refused sites and boxes hard; give a
  late researcher a 6-minute box and size from what is on disk.
- 2026-12-05: Anthropic's safeguards stopped four seats whose brief asked them to write their "reasoning" into a draft
  (PR 71 fixed the wording). A flagged seat is never messaged again; its batch runs on the other seats.
- 2026-12-05 (20261205-1343): notes/theses.md, which the seats read for earlier findings, carries our post-reveal
  informed numbers on held and watched markets; 12 seats reported seeing them on the same or sibling markets and set
  them aside. PR 79: seats read `notes.blind.md`, a blind extract (dated facts and rules only).
- 2026-12-05: seats of different batches shared one role folder; a batch-2 seat overwrote a weather script that two
  batch-1 seats then re-ran, printing another city's model output (not used). PR 79: one folder per seat instance.
  Researchers also dropped model downloads into the repo root; their briefs now name a private work folder.
- 2026-12-05: Open-Meteo refused requests from about 15:05 UTC (its daily limit) during the held weather reviews; MET
  Norway, FMI, DWD MOSMIX and the station feeds stood in. Fetch ensembles early in phase 1 and cache them.
- 2026-12-05: the seats' questions for phase 2 were carried to the researchers by hand. PR 79: `Q <id>:` lines in the
  finals are recorded by `forecast --collect` and printed by `p2brief`.
- 2026-12-05: long informed asks went into a price-free folder of their own (/tmp/poly_asks/<s>/), apart from the
  priced phase 2 briefs; no seat reported a price. Keep it (written into the council prompt in PR 79).
- 2026-12-05, UMA disputes: two markets with live UMA disputes (Satoshi's hacked Arkham tag, Russia's stray missiles
  in Poland) showed 8-30 point gaps to the crowd; the Rules lawyer flagged both UNTRADEABLE and the chair passed. When
  the outcome rests on a token-holder vote over a judgement-call clause, the crowd may be pricing the vote, which no
  fact card can forecast.
- 2026-12-06 (20261206-1344): the setup fetched only `claude/poly-journal`, so `git merge origin/main` merged a stale
  main (PR 61) and the council briefly ran without PRs 62-81's rules (the 75% floor, the 45-day limit, no weather).
  The chair caught it at the scan. PR 82: step 1 fetches main too (desk and Polymarket setups).
- 2026-12-06: two held bets had catalysts dated that day (Eisenkot's notice deadline; the NDAA/stopgap path) but were
  "not due" by the scan's rules, which only see prices (moved 5 points), age (3 days) and the end date (3 days). A side
  review on the EVENT path (its own session, researcher, censor and five seats) ran them. PR 82: a held bet whose
  thesis's `- Next date:` names a date within a day is due ("dated"); write those dates like `Dec 7`.
- 2026-12-06: the blind notes still leaked our own numbers and side in four forms: a bracketed number with a note
  ("35%; chair pass"), a "Seats:" line written into a thesis, a weather model's percentage, and our side in prose
  ("the 10-Q NO is the other side", "it would double the doomsday bet", "Against us"). Seats in every batch flagged
  them and set them aside. PR 82 drops each form; rule for the chair: a thesis's prose carries dated facts only,
  and our side, numbers and passes live in Status / Our latest number / Exit if / Card, which the seats never see.
- 2026-12-06: two "best AI model" markets (Google on Dec 15, Google at the end of December) took two research slots
  and ten seats' work though they could never be traded: Anthropic is one of their events' outcomes. PR 82
  recuses every outcome of a field that names our maker, at the scout boards and the scan.
- 2026-12-06, cash-starved: the account was 99.3% deployed when the council began, so the wide pass (50 markets, 25
  seats, ~70 minutes) could only feed five held reviews; nine near misses waited for cash that never came. Cash
  frees only as bets settle or wins are claimed. Open for João: whether a council with less than the smallest
  minimum order free should run the held reviews and a smaller blind pass.
- 2026-12-06: the stats card's scorecard printed "our Brier score nan": it read only the blend's score, and the one
  resolved market never reached phase 2, so it had no blend. PR 82 scores our last number (blend, else informed,
  else blind) against the crowd's on the same resolved markets.
- 2026-12-06: arena.ai refused every fetch (HTTP 403); it joins the refused sites. Phase 1 research again overran its
  box (24 minutes against 15): one researcher wrote nothing for 22 minutes until "write what you have now". Send the
  nudge at 12 minutes, not 18.
- 2026-12-06, Israel: the room and the crowd split on WHEN, not whether: the Knesset's 7-day clock from a Monday
  plenum notice ends Mon Dec 14, a few hours after "Netanyahu out by Dec 13" closes and inside "government by Dec 15".
  For a deadline market, map the procedure's calendar (sitting days, notice rules, time zones) against the cutoff
  before anything else. Score both on Dec 14-16.
- 2026-12-06: the painting's "9 near misses in sight" ran through three padlocks and the preview's text check said
  OK (it only compared text with text, on element boxes); the chair moved the label by hand before posting, and
  previewing the filed SVG left a `.good.svg` copy in the journal. PR 83: the check flags a label across a `<use>`
  icon and confirms overlaps on glyph cells; a filed sketch's preview leaves no copy.
- 2026-12-07: the blind notes leaked our side and numbers through theses.md lines that wrap onto a second line (the
  filter read one line at a time): a watched header's "(our blind ... never held: the Dec 5 NO / bid expired
  unfilled)", a bare "(~0.87)" and "Related: held / 1090496". About 20 of 25 seats flagged them. PR 87 joins wrapped
  lines before filtering, drops our bare decimals and catches "held <id>". Rule for the chair: a header carries only
  the question and "(our blind X%, <date>)", on one line.
- 2026-12-07: phase 2 asks: two seats flagged the Lula ask's "the room's blind number was 2.5%" as a forecaster
  aggregate, and two flagged the Quant's own tree numbers inside the Israel ask's blind reasons. An ask carries the
  researcher's facts and the five blind reasons with their numbers taken out, never the room's median.
- 2026-12-07: two markets that follow another market's price reached the agenda (Le Pen's odds on a prediction site;
  Huang as CEO plus NVDA's market cap, in the tech lane where only finance had the market-cap rule). PR 87 drops, in
  every lane, a market on another market's odds or price and any market-cap question (2,100 live markets: 15 and 28
  drop, no false positives).
- 2026-12-07: `poly resolve` fetched 284 markets one at a time (over two minutes, past the shell timeout); PR 87 uses 8
  threads. `status --sighted` called three settled weather losers "MANUAL" and "claim it" at $0; PR 87 tags them
  "settled in the ledger" and "lost, nothing to claim".
- 2026-12-07, cash-starved (third day): $0.70 free, 12 near misses unbuyable. The only recycling the tools allow is
  `review`'s SELL at our number when the edge is under the bar: two maker sells rest (P vs BQP No, Israel Dec 15 No).
  A fill frees cash for the next council, not this one.
- 2026-12-07: the stats card drew only resting buys, so the two review sells were missing from "Today", and a pass
  under the 75% floor read just "passed". PR 88 draws a resting sell as "Selling <shares> at <price> until <time>"
  and names the floor.
- Open (for João's review, needs evidence): when phase 2 finds the blind cards missed the deciding fact, informed
  numbers may stay anchored near the blind number (Iran Dec 22: 84.5 -> 44). Idea: mark such
  markets `gap`, ask for a fresh number from the full dated facts, and score gap markets' informed numbers separately
  before changing the blend. Also open: a `data` lane for counts (measles, earthquakes) and generators for the phase 1
  research and seat briefs.
