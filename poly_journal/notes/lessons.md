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
- Open (for João's review, needs evidence): when phase 2 finds the blind cards missed the deciding fact, informed
  numbers may stay anchored near the blind number (Iran Dec 22: 84.5 -> 44 against a crowd near 25). Idea: mark such
  markets `gap`, ask for a fresh number from the full dated facts, and score gap markets' informed numbers separately
  before changing the blend. Also open: a `data` lane for counts (measles, earthquakes) and generators for the phase 1
  research and seat briefs.
