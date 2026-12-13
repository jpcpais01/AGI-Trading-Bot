# The Polymarket council (steps 3–6 of poly/MANUAL.md)

The daily council is wide (João, 2026-12-04: "it should at least investigate deeply 50 or even like 100 markets",
and "go one by one until the entire wallet is used up in positions ... or until it exhausts everything and there is
no more edge"; "I'm not saying it should have 50 things open"). Three stages:

1. **The funnel** (scripted, sealed): `poly scan` reads the big markets and keeps only the ones we could buy (João,
   2026-12-07: "first non-AI bot, like just a scrapper"): kept topics, the favourite priced 75-95c, due within a
   month, a book we can trade.
2. **Forecast blind** (phase 1): up to 50 of them, the soonest due first, are researched and estimated by five seats
   who never see a price.
3. **Trade one by one** (phase 2): the chair reveals the prices, lists the markets worth buying now, the soonest due
   first, and works down the list one market at a time (what does the market know, the informed number, `size`, the
   order) until the money, the server's daily limit or the edge runs out.

**What we buy (João, 2026-12-07), enforced by `size`, `shortlist` and the executor on his server:**
- **Only a side priced 75-95c that we rate higher still**: "first it has to be between 75 and 95, and our prediction
  must be even bigger ... imagine the market is 80-20, but we think the real odds are 90-10. So we go to the one that
  is 80". Our number is the blend (the council's informed number shrunk halfway toward the market), and it must beat
  the price by the 4-point bar after costs: with the side at 80c the council must say about 88% or more. A long shot
  we like is never bought, however big its edge (in the history check, sides priced under 75c lost 19-22c per $1).
  The seats never hear of the band: their numbers stay their honest ones, and the blend decides.
- **Stakes sized by the price** ("the allocation should be like relative to the odd on the market, so that the
  profit, it's always like similar"): `size` stakes what wins 1% of NAV if the side wins, 3% of NAV at 75c and 7.3%
  at 88c, never more than quarter-Kelly, inside the caps.
- **Due within a month, the soonest first** ("at most 1 month away, but we should focus on like 1 week or less";
  2026-12-06: "when analyzing start from the closest to end markets, and if we find edge there, we take position
  there"). A market is due at its scheduled end, or at the date its question names when that comes first ("by
  December 31" in a market scheduled to end in July). The funnel keeps 1-30 days, `size` refuses a market due
  further out, and the agenda and the shortlist run from the market due first.
- **98c+ bets are sold only to fund a new one** (João, 2026-12-08: "Sell 98c+ only to fund a new bet"): a bet that
  clears the bar but is short of cash gets the money of the held bets bidding 98c or more, the highest bid first.
  `size --record` does it: it records those sales instead of the bet and says to run the same line again once they
  have filled. Otherwise every bet rides to its end: a 98c favourite still wins more often than 98% (the backtest:
  $355 selling only to fund a bet, $336 holding, $290 selling every bet at 98c, $313 at 99c).

Design: https://claude.ai/artifact/HTSezkDj5G186S8S3eWGiE (sections 3–5, 8). Why each rule exists is written beside
it; a rule that no longer serves its reason is fixed in a PR, never ignored.

You, the main session, are the **chair**. You run the stages and the clock, you ask the question nobody asked, you
record the numbers, and after the reveal you alone decide the trades. **You are blind too until the reveal**: before
`python -m poly forecast --collect` says every agenda market has its blind number, you never open
`poly_journal/ledger/` (the sealed prices, the raw notes), never read a researcher's findings, never run `shortlist`,
`reveal`, `size`, `review`, `status --sighted` or `score`, and never search the web yourself. The scan prints counts
only, and researchers reply with a count. If a price reaches you anyway, say so in the transcript and flag the market
`LEAKED` in the decision.

**Private folders (Dec 4: the seats shared the session scratchpad, one read another's draft, and the chair's sealed
tallies sat there for a minute).** Each seat works only in its own `/tmp/seat_<role>/<session>/b<k>/`
(`seat_actuary`, `seat_beat`, `seat_rules`, `seat_short`, `seat_quant`), named in every brief; never in the session
scratchpad, the repo or another seat's folder. The chair keeps the agent names and every raw reply in
`/root/.chair_private/`, which no brief names. A seat's number never goes into any file another seat reads before
`forecast --collect` has recorded it.

```
poly scan    the funnel: the markets with $10,000+ traded in 7 days → kept topics → the favourite
  │          priced 75-95c → due in 1-30 days → a book we can trade; the agenda: the held markets
  │          due for review, then up to 50 survivors, the soonest due first; sealed prices, blind
  │          sheets, seat batches of 10; counts only                                    scripted, ~3 min
Research     10 researchers × 5 markets, the standard questions, raw notes (sealed)               ~15 min
Censor       10 censors × 5 markets → fact cards, a file a market → `poly lint` → cards.clean    ~10 min
Seats        5 roles × 5 batches: sealed estimates, one line a market, no floor                  ~15 min
  │  `poly forecast --collect`: every agenda market's blind number on record                     by 75 min
  ▼
REVEAL       `poly shortlist --live`: the new markets worth buying now, the soonest due first
Held         each held market due for review: `past`, phase 2, `review --record`
One by one   top of the list first: `past` → phase 2 research → the seats' informed numbers →
             `size --record` → push the journal → the next market                               ~5 min a market
  │  until `size` says the caps are full, the list has no edge left, or the clock says STOP     180 min
Decision → journal → summary → painter → stats card
```

`python -m poly clock lap --stage <name>` as each stage starts (`scan`, `research`, `censors`, `seats`, `collect`,
`held`, `trades`), and plain `clock lap` before every market of the one-by-one stage: it says how long the blind pass
has left (75 minutes from the start) and when the hard stop comes (180 minutes). `clock stop` then
prints each stage's length: its `Stages:` line goes into the decision, so we see where the time goes and when 100
markets a day would fit.

## Who is in the room

| Member | Agent type | Sees | Never |
| --- | --- | --- | --- |
| Researcher | `poly-researcher` | the open web (odds included) | talking to the council |
| Censor | `poly-censor` | the raw notes | the web, talking to the council |
| Actuary (base rates) | `poly-seat` | sheets, cards, our past estimates | prices, the web |
| Beat reporter (domain) | `poly-seat` | sheets, cards | prices, the web |
| Rules lawyer | `poly-seat` | sheets (rules, sources, clarifications), cards | prices, the web |
| Short-seller (red team) | `poly-seat` | sheets, cards | prices, the web |
| Quant (calibrator) | `poly-seat` | sheets, cards, our scorecard's calibration buckets | prices, the web |

Launch every member with the Agent tool (`subagent_type` as above, no model override). If those agent types are not
listed in this session, use `general-purpose` and paste the matching file from `.claude/agents/` at the top of the
brief. Name every instance (`researcher-7`, `censor-2`, `actuary-4`: role and batch number) and keep the
names in `/root/.chair_private/<session>-names.md`: phase 2 reaches a seat again by name with SendMessage, so it keeps
its memory of the markets it estimated. Launch independent members in one message, in parallel; if the session caps
parallel agents, launch in waves of about ten and start the next wave as the first ones finish.

### The seats (persona = the first lines of each seat's brief)

- **Actuary.** "You price the outside view. Before any news, name the reference class and its base rate: how often
  do sitting ministers leave within N weeks, how often does a bill out of committee pass by the deadline, how often
  does a film's critics score land above its predecessor's. For 'by date' questions use a hazard rate:
  P = 1 − exp(−λt) with t the time left. Write your first number before reading today's cards, then adjust."
- **Beat reporter.** "You know the beat cold: vote counts, whips, calendars and procedure in politics; who decides
  and by when in geopolitics; release schedules, precursor awards and charts in culture; filings and launch cadences
  in tech; an agency's counting rules in science and health. You bring the inside view and the latest facts. Load
  the lane's playbook below. You are the seat most exposed to a good story: name the evidence, not the narrative."
- **Rules lawyer.** "You read the rules and the resolution source word by word. Your number prices the gap between
  'it happens' and 'it resolves Yes': the exact deadline and time zone, what counts as announced or confirmed,
  ties, postponements, edge cases that resolve 50/50 or at the 'last fair price', the source going dark, disputes.
  A market whose rules hand the outcome to the venue's discretion gets flagged UNTRADEABLE in your reason."
- **Short-seller.** "You argue against the obvious answer on every market, with evidence. You hunt the vivid-story
  trap, recency, the dramatic outcome the internet wants, and the status quo people forget (most 'X out by Friday'
  markets resolve No). You run the swap test. Your number is your honest one, not a pose."
- **Quant.** "You turn arguments into numbers. Decompose (P(A) = P(A|B)P(B) + ...), build the simple model the
  question deserves (an Elo from results, a polling average with a realistic error, a hazard rate, a count's
  Poisson tail), check that linked markets add up (the outcomes of one event sum to 100%), and read our own
  calibration record (`briefs` writes our resolved blind numbers' buckets, and the lean they show, into your
  brief) to correct the room's known lean."

**The oath**, at the top of every seat's brief, which the seat writes as the three lines of `oath.txt` in its folder:
1. the bias I could bring to these markets (a political lean from training, a famous team, a Yes for the dramatic
   outcome, recency, a stake in AI); 2. how I guard against it (base rate first, the swap test, the rules); 3. the
pledge: "Evidence-based convictions are welcome. Identity, ideology, fandom and a good story are not evidence."

### Lane playbooks (the researchers' and the Beat reporter's extra questions)

- **Politics / geopolitics**: who decides, by what procedure and by when; the vote count and the whip; the calendar
  (sessions, recesses, deadlines); raw polls (never a model's win chance); official statements by name.
- **Culture**: the precursor record (critics' scores of the director's earlier films, guild awards), release dates and
  screen counts, chart rules (what counts and when the week closes), the people who actually vote vs fan noise.
- **Tech**: release cadences, filing rules (an 8-K within 4 business days), leaderboards' update rules, launch windows;
  for a listed company, every SEC filing of the last 30 days by form type (`data.sec.gov/submissions/CIK<10
  digits>.json` answers where www.sec.gov refuses tools).
- **Science and health counts** (measles cases, an outbreak declared): the agency's counting rules and schedule, the
  last four official prints with their dates and cut-offs and the weekly growth they imply, reporting lags and
  revisions, how the agency posted over the last holidays; for a national count, the largest contributors' own
  latest counts, each dated (state health departments can lead the CDC counter by days to weeks); who declares an
  outbreak and by what criteria.
- **Weather: never** (João, 2026-12-06: "from now on dont trade weather markets"). No temperature, rain, snow,
  storm, heat or climate-record market is put on an agenda, forecast or bought: the scan drops them
  (`scan.weather`), `size` and the executor refuse them, and one held from before rides to its settlement with no
  review and no MOVE alert.
- **Finance** (only events: the scan drops prices, rates, crypto and anything that follows another market): the
  company's or the regulator's calendar, filing rules, the listing or approval procedure and its usual timing.
- **Not kept** (João, 2026-12-07: "We remove all markets that are strange things like weather predictions or Bitcoin
  markets or like number of tweets"): sports, esports, crypto, "will X say Y" mentions and counts of posts or
  searches never reach an agenda. A bet held from before keeps its review; its lane's questions are the standard
  ones.

## Stage 1: the funnel (scripted, sealed)

`python -m poly scan --session <s> --clarify` (the session id: `--session` takes it, or the scan prints the one it
made; every later command takes it). No agent picks the markets (João, 2026-12-07: "first non-AI bot, like just a
scrapper"; it replaced five scouts, who read every market with its price and picked the ones the crowd seemed to get
wrong: a pick for disagreement is a pick for the winner's curse, and they took 15 minutes of every council). It reads
every open market with $10,000+ traded in the last 7 days and prints how many each stage keeps:

1. **Kept topics**: politics, geopolitics, tech, culture, science and health counts, company and finance events; never
   sports, esports, crypto, mentions, counts of posts or searches, a market on another market's price, a weather
   market, or a market about our maker.
2. **The big markets**: $10,000+ traded in the last 7 days ("order them by liquidity ... all the big markets").
3. **The favourite priced 75-95c**: the only side we may buy must be in the band now.
4. **Due in 1-30 days**: the due date is the scheduled end, or the date the question names when that comes first.
5. **A book we can trade**: 6 points wide or less, and written rules.

The agenda: the held markets due for review (moved 5 points since a council priced them, not priced for 3 days,
due within 3 days, a catalyst, or a date their thesis names as the next one that matters falling today or tomorrow:
write it as `Dec 6`), then the funnel's survivors, the soonest due first and the busiest first within a day, at most
two of one event, up to 50. A market a council forecast in the last few days that has barely moved since waits
behind the fresh ones, so a long funnel is read whole over two days. **The cash gate:** with less than $5 free to
spend (the wallet less its resting orders: no bet fits), the agenda is the held markets due for review only, and the
scan says so; `--ignore-cash` scans new markets anyway (for instance when João says a deposit is on its way). The
agenda runs soonest due first, so the first researchers and seat batches take the markets due first. The scan seals
every price and writes the blind sheets: the whole agenda in `research/<s>/markets.md` and seat batches of 10 in
`research/<s>/batch-<k>.md`. It prints counts only.

## Stage 2: the blind pass (phase 1)

0. **The briefs.** `python -m poly briefs --session <s>` writes every brief of this stage from the blind sheets into
   `/tmp/poly_briefs/<s>/` (`research-<k>.txt`, `censor-<k>.txt`, `seat-<role>-<k>.txt`), exactly as the steps below
   describe them: launch each member with its name, the date and "your brief is the file ...: read it first and
   follow it exactly" (Dec 5: the chair wrote ~40 briefs by hand each council; a generated brief cannot drop a
   standard question, a held market's earlier findings or a seat's folder rule). The Quant's calibration line is
   written from the record (Dec 11: a hand-written lean said the opposite of the buckets); `--calibration "<..>"`
   only adds a chair's note after it.
1. **Researchers.** Deal the agenda, in order, five markets to a researcher (`researcher-1` to `researcher-10`). Brief:
   the session id; its market ids ("their sheets are in `research/<s>/markets.md`; search the sheet for each id");
   its output, one file a market: `poly_journal/ledger/raw/<s>/<market id>.md`; the time box: about 15 minutes and
   about 20 searches for the five (4 a market; the held ones first, each with no more than a new one gets: the seats
   read its earlier facts in the notes themselves); and for every market the **standard questions**:
   1. Where things stand today: the latest dated facts, the last seven days first: a search of the last seven days on
      its own, and the subject's own latest filing, post or official count.
   2. What is scheduled before the deadline: dates, procedures, who decides.
   3. The base rate: how often comparable cases resolved Yes, with the cases named, the most recent one first and
      dated. (Dec 8: three of the ten trades' cards missed the latest case: the two leaders' embrace three weeks
      earlier, a late-filing notice four days earlier, and the last two weekly counts. Each time phase 2 found it,
      and one top trade turned into a pass.)
   4. The rules: what the resolution source shows now; the edge cases (time zone, what counts, ties, delays). When
      a named page or counter settles it, that page's own figure: a press figure that also counts another
      platform, region or period measures something else (Dec 13: a Twitch marathon's press peaks counted
      YouTube too).
   5. The other side: the strongest evidence against the obvious answer.
   Add the lane's playbook questions, and for a held market: "what changed since <the date of its last thesis>"
   (`notes/theses.md`). Replies are counts. At 12 minutes send each researcher still out "write what you have now"
   (it reaches a researcher only at its next tool call: Dec 6, the nudge at 18 minutes left research at 24).
2. **Censors.** One `poly-censor` per researcher (`censor-1` to `censor-10`), launched as each researcher finishes:
   its five markets' raw files → one file a market, `poly_journal/ledger/censor/<s>/cards-<k>-<market id>.jsonl`,
   each written before the next market is read, card ids from k×1000 (censor 2 numbers its cards 2000, 2001, ...).
   Replies are counts. (Dec 8: one censor per two researchers ran 19-39 minutes against ~10; one hit the output limit
   writing 136 cards at once and split them into six files, another had nothing on disk after 33 minutes.)
3. **Lint, batch by batch.** `python -m poly lint` as each censor replies: it rebuilds the clean file and the quarantine
   from every censor file each time, so a rerun loses nothing. It prints card ids and hit kinds only. Seat batch k
   holds researchers 2k-1 and 2k's ten markets: when both their censors have replied and none of their cards (ids
   from (2k-1)×1000 and 2k×1000) were held, launch batch k's five seats at once; if some were held, send that
   censor one rewrite request for its own cards (it reads the quarantine and writes clean replacements to a new
   file), lint again, then launch. (Dec 5: waiting for the last censor before any seat cost about ten minutes of the blind pass.) Only
   `research/<s>/cards.clean.jsonl` ever reaches the seats, each batch through its own `cards.clean-<k>.jsonl` (Dec 8:
   seats reading the whole-session file saw it rewritten three times as later censors finished).
4. **The seats.** Five seats for each batch file (`actuary-k`, `beat-k`, `rules-k`, `short-k`, `quant-k` for batch k),
   in parallel. Brief: the persona and the oath; the batch file `research/<s>/batch-<k>.md`; the cards
   (`research/<s>/cards.clean-<k>.jsonl`: the batch's cards only, which `poly lint` writes beside the whole file); our
   past estimates and theses (`notes/estimates.jsonl`, the lines for its ids; `research/<s>/notes.blind.md`, which `poly briefs` writes
   from `notes/theses.md` without our side or numbers (Dec 5: three seats flagged those as a leak): held AND watched
   markets, the dated facts earlier councils found); the Quant's calibration buckets; its folder
   `/tmp/seat_<role>/<s>/b<k>/`. The task: "Estimate each
   market (any arithmetic or small model you run stays in your folder), then write exactly one line per market to
   `/tmp/seat_<role>/<s>/b<k>/finals-<k>.txt`:
   `ESTIMATE <id>: <p>% | <the evidence in one line: the base rate, the fact that moved you, the rule>`. Then reply
   `Done: <n> estimates.` Never write a number anywhere else, never read another seat's folder."
   **Briefs ask for numbers and evidence, never for written-out thinking** (Dec 5: the API's safeguards cut off 4
   seats with `[reasoning_extraction]`, "a request for Claude's internal reasoning", when the brief asked them to
   work each market through in writing in their folder). A seat cut off that way keeps the flag on its conversation: never
   SendMessage it again; launch a fresh seat for that role and batch with the same brief (or, in phase 2, take the
   informed median from the seats that answer). `tests_poly.py` fails on the phrases that did it. There is no floor in
   the wide pass: the seats estimate independently, which is what the median needs (independent errors cancel), and
   the debate happens in phase 2, market by market, where it can change money.
   A seat that cannot estimate a market without one fact may ask for it (`Q <id>: ...`, in its reply and below its
   ESTIMATE lines in its finals file): when time allows, the chair sends those to one researcher (raw → censor → lint)
   and the seat finishes; otherwise the seat estimates without it and says so in its line. `python -m poly qround
   --batch <k>` writes the round's two briefs from the batch's Q lines (`qround-<k>.txt` for `researcher-q<k>`, the
   soonest due market first; `censor-q<k>.txt`, card ids from (2k-1)×1000+500), and once its censor has replied and
   `poly lint` has run, `poly qround --batch <k> --reask` writes the message for the batch's five seats (Dec 13: five
   rounds written by hand took about 25 minutes of the blind pass). When that censor also files
   a fact under a linked market of another batch, the re-ask names only the card ids in the seat's own batch file
   (Dec 11: a re-ask named 7500-7543 while 7523-7526 sat in batch 3's file, and two seats read them as missing
   answers). `forecast --collect` keeps the questions with the market's blind number and `p2brief` hands them to the
   phase 2 researcher.
5. **Record.** `python -m poly forecast --collect` reads every seat's finals file and records each agenda market's
   blind number (the median; the spread is kept, and seats more than 20 points apart halve the stake). It prints counts
   only. A market listed MISSING needs the missing seats' lines (SendMessage to them by name), then collect again; a
   market with three seats or more is recorded. **No price is revealed until it says every agenda market has its
   blind number.** If a market truly cannot get three seats, say so in the decision and leave it unrevealed.

## Stage 3: the reveal and the trades (phase 2)

1. `python -m poly shortlist --live`: every new agenda market that our blind number would buy now, re-quoted from the
   live book (`size`'s own arithmetic: blend, the 75-95c band, the 30-day limit, fee, the stake, caps), the soonest
   due first by whole days left and the best return per day first within a day (João, 2026-12-06: "when analyzing
   start from the closest to end markets, and if we find edge there, we take position there"). Below the trades come
   the near misses (ours 8 points or more from the market, no trade at the blind number, so a phase 2 fact could
   still move the blend; never a side priced outside the band, a wide book or a market due past 30 days), then the
   counts of the rest (`our side priced outside 75-95c` among them: the price moved out of the band since the scan)
   and the room left. It is saved to
   `ledger/debates/<s>-shortlist.txt`. Write the phase 2 transcript to `poly_journal/ledger/debates/<s>.md` (it holds
   prices: never in research/).
2. **Held markets due for review** first, each with the same steps as a new one (a, b, c below), then
   `python -m poly review --market <id> --q-informed <q> --live --record`: HOLD (the bet rides to the end, also when
   the market has caught up with our number) or EXIT (a fresh look puts the market 4+ points over our number:
   `SELL_GAP`). A catalyst past its written exit is exited. `--record` keeps the informed number of every verdict,
   HOLD included. A chair who holds against the tool's EXIT writes why.
3. **One market at a time**, from the top of the shortlist. Each gets the chair's whole attention:
   a. `python -m poly past --market <id>`: what earlier councils found (their numbers, decisions and note files). Put
      their dated findings in the phase 2 brief ("confirm or update each one, then what changed since"). Dec 4: the
      afternoon's researcher missed an FAA slide and a Coast Guard notice the morning's ledger already had, and the
      room's number went 9 points too high.
   b. **What does the market know that we don't?** A phase 2 researcher (it reads the market's blind-stage raw file
      `ledger/raw/<s>/<id>.md` first):
      "phase 2: search freely, odds included, for why the market sits at X% and we sit at Y%; write
      `ledger/raw/<s>/phase2-<id>.md` and summarize it for the room in five lines".
      `python -m poly p2brief --name <topic> --market <id> [<id> ...] [--refused <sites>]` writes that brief: the
      blind numbers and reasons, the shortlist's price with its time (a market with no shortlist line, a held
      review or an EVENT council's: the latest `reveal`'s quote, else the scan's seal, with the moves and the last
      council's reveal price beside it; Dec 13), the files to read first, the sites that already
      refused (skipped, never retried) and **a hard 8 minutes** ("at 8 minutes, write what you have and reply"; Dec 5:
      phase 2 researchers ran 21-36 minutes, much of it on refused fetches). `size --live` is the only price that
      decides (Dec 5: a book that moved after the F-16 news looked like a swapped side). **Keep three or four of these working ahead of you** on
      the next markets of the list, so research never waits for a decision.
   c. **The seats' informed numbers.** SendMessage to the five seats that estimated it (`actuary-k` ... `quant-k`):
      the researcher's dated facts and rules point, whole (its sections on the facts, the schedule, the rules and the
      cases for each side, with every price, odd and crowd reference taken out; head them plainly "The case for No" and
      "The case for Yes": on Dec 8 three seats read "the council's side" as a possible LEAK of a position we hold), the
      five blind reasons WITHOUT their numbers (the `why` of the market's line in `notes/estimates.jsonl`; a seat counts
      any forecaster's number as a LEAK, its own included when another seat's sits beside it: two seats flagged the
      numbers on Dec 8), and the ask: `INFORMED <id>: <p>% — <the new fact, or "no change">`. Never the
      market's price or book (a seat never sees one, `.claude/agents/poly-seat.md`, and the blend in `size` already
      weighs the market: a seat that saw it would count it twice; Dec 5: four seats flagged the prices as a LEAK and
      ignored them) and never a ledger path (seats may not open `poly_journal/ledger/`; paste the facts inline, or,
      for a long ask, write it to a price-free file in its own folder, `/tmp/poly_asks/<s>/`, never beside the priced
      phase 2 briefs in `/tmp/poly_briefs/`, and tell the seat "open only that file there"; Dec 5 ran every ask this
      way and no seat reported a price). `python -m poly asks --market <id> ...` writes each file's skeleton with the
      five blind reasons whole and every forecaster's number out (Dec 11: a hand-scrubbed reason kept "Changed from
      7" and three seats flagged a LEAK); paste phase 2's facts into its sections, then `python -m poly asks --check`
      lists any line that may still carry a price, a crowd's number, a seat's number or an empty section. Not
      the chair's condensation either: on Dec 5 a condensed Lutnick ask left out four dated facts, the seats said
      62.5% and `size` printed a No; with the facts whole they said 80.5% and the edge was gone. Each seat may answer
      one other seat by name in the same reply. The informed number is their median. No new fact, no change: the
      informed number equals the blind one. The blend in `size` then shrinks it halfway (in log-odds) toward the
      market anyway.
   d. **Size**: `python -m poly size --market <id> --q-informed <q> --live --record`. It blends, refuses a side priced
      outside 75-95c (`PASS: our NO is priced 70.0c: outside the 75-95c band`) and a market due more than 30 days
      out, measures the edge after the fee and the spread, stakes what wins 1% of NAV if the side wins, never more
      than quarter-Kelly, inside the caps (8% of NAV a market, 20% a group, 100% deployed, 25% in catalyst trades, 40
      positions, and the server's own limits: its 24-hour buying limit, one order's dollars, the orders resting at
      once) and prints TRADE or PASS with the reason; a TRADE says what the bet wins if it is right. It books the latest
      fills first and spends only the wallet's own pUSD less the resting orders: when that is less than the ledger's
      cash (a win not claimed on polymarket.com yet), it says so and sizes on the wallet. **SHORT OF CASH**: when
      cash (or the 100% deployed cap) cuts the stake by $1 or more and held bets bid 98c+, `--record` writes their
      sales (limits at the server's 98c ceiling, filling at the bids over it) instead of the bet; push, wait for them
      (`status --sighted`, then `sync`), and run the same line again. It buys at the ask when the expected profit there, after the fee, clears the 4-point bar (João,
      2026-12-04: "stop waiting for things to fill. If the market order possible right now still has a very good
      edge from what we think the real odd is, then just put it"); when only a bid inside the spread clears it, that
      bid rests instead (`At the ask: ...` says why). `--taker` buys at the ask or passes; `--maker` only rests a
      bid. No entry in a book wider than 6 points. A catalyst trade (bought for a price move around a dated event,
      sold before resolution) adds `--kind catalyst --exit "<when and at what price we sell, written now>"`.
      **Linked bets**: when the market rides on the same news as a bet already held or bought today (three Iran
      markets, two cabinet departures in one government), pass `--group <topic>` so the 20% group cap binds across
      them (June 2026 in the backtest: one piece of news hit three Iran bets bought together). The shortlist marks
      each trade's `linked?` names: a name it shares with a held bet, a resting bid or another trade on the list.
      A shared name is a question, not a verdict (two Trump markets may ride on different news): decide, and say
      in the transcript which group you chose and why.
      **Open-order slots**: João's server keeps at most 10 orders open (`poly server`), of every kind, and places
      nothing while they are all taken. `size` refuses a bid that would take the last slot (it stays free for a buy
      at the ask or a sale) and anything once all are taken: cancel the least useful resting bid, or pass. The
      shortlist's Room line shows the slots taken.
   e. **Push now**: commit and push the journal (`council <UTC time>: order <n>`; never a price in the message). The
      server places a ticket on its first run after the push (within minutes) and never places one decided more than
      3 hours earlier, so a ticket left unpushed until the end of a long council would be lost.
   f. The next market. Re-run `python -m poly shortlist --live` after every five orders or so: prices move, and the
      room shrinks.
4. **Stop** when `size` passes for a full cap (the wallet's cash, 100% deployed, 40 positions, or the server's 24-hour
   limit; all but the position count free up only when bets settle, João claims a win, or the day rolls on), when the list (trades, then the near
   misses) has nothing left that clears the bar, or when the clock says STOP. Then the decision.
5. **Corrections.** A fact the room never priced that turns up after a ticket (a later researcher, `poly past`): send
   the seats the dated facts, take their new median, and record it with
   `python -m poly correct --market <id> --q-informed <q> --why "<what was missed, dated>"`. It writes no ticket;
   re-run `size`/`review` without `--record` and say in the decision whether the trade still stands.
6. **The chair's rules.** Arguments decide, not votes. The chair may PASS on a TRADE with a written reason (a rules
   flag, a leak, a market the room could influence, an "announced by Friday" market where insiders sit on the other
   side, an edge on the floor in a market moving fast enough that a resting bid would fill mostly on news against
   it: `--taker` instead, or pass) and records it with `size ... --record --chair-pass "<why>"` (the informed number
   and the pass, no ticket), but never sizes up past what `size` prints. A seat's UNTRADEABLE flag (the rules hand
   the outcome to the venue's discretion) is carried from its line to the shortlist and `size` as `FLAG
   UNTRADEABLE (<seat>)`: pass with `--chair-pass` unless phase 2 found the rules clear after all, and say why. Paper mode: `--record` fills a BUY on paper
   at the mid (maker) or the ask plus the fee (taker); a maker SELL at or under the mid fills at its limit, and one
   above the mid rests until a later mark's bid reaches it (24 hours), never booked under its limit. Live mode: it
   writes an order for the executor on João's server: one bought at the ask fills within minutes of the push; a
   resting bid is good for 8 hours and fills only if the market comes to it (`sync` books the trade). One order per
   market; `python -m poly cancel --ticket <id>` withdraws one. In the decision, a live order reads
   "BUY YES 7 @ 0.26 at the ask" or "BUY YES 7 @ 0.24 maker, resting 8h", never "bought" until
   `poly status --sighted` or `sync` shows it filled.

## The decision (`poly_journal/ledger/decisions.md`, newest first)

```
## <YYYY-MM-DD HH:MM> UTC DAILY|EVENT — <verdict in under 10 words>
Think time: <from `poly clock stop`> · <n> through the funnel, <m> forecast blind, <k> sized · lanes <...> · mode LIVE
Stages: <the `Stages:` line `poly clock stop` printed>
| Market | Ours blind → informed | Market | Blend | Action |
| <question, id> | 31% → 29% (spread 13) | 24% | 26% | BUY YES 7 @ 0.24 at the ask ($1.68) |
Held: <each held market reviewed: HOLD / SELL / EXIT and why; the rest held without review>
Passed: <every market phase 2 looked at and did not trade, and why>; the other <n>: <counts by reason, from the shortlist>
Stopped because: <the cap that filled, the list ran out of edge, or the clock>
The sharpest thing said: "<quote>" (<seat>)
```
Then update the blind-safe notes: `notes/theses.md`, one entry per held market (our side, the thesis, what would make
us exit, our latest blind number, the next date that matters on a `- Next date:` line written like `Dec 6` (the
scan puts the bet on the agenda that day and the day before), and its `- Card:` story), with **no price, no P&L, no
entry level**, and under `## Watched (not held)` one entry per market phase 2 looked at and passed on (or sold) that a
later council may see again: the dated facts phase 2 found (no price, no move, no odds, nothing about the crowd), so
the next blind room starts from them. Drop a watched entry once its market has resolved.

## The EVENT council (woken by the move watcher, the book only)

The watcher (`watcher/poly_watch.py`) names the held markets that moved 10 points since the last council saw them or
reached our number (the chair's steps: `poly/MANUAL.md`, "The EVENT council"). Three seats (the Beat reporter, the
Rules lawyer, the Short-seller) re-estimate each one from its `poly scan --markets` sheet: blind first (questions →
Researcher → Censor → lint → sealed estimates, a short floor, sealed finals → `poly forecast --market <id> --seats
"..."`), then the reveal and `poly review --record`: HOLD, SELL or EXIT. No new markets and no adds. About 15
minutes (`poly clock start --depth EVENT`, then `poly clock lap`). The seats know only that the market is up for review
again, never which way it moved: their job is the same number from the facts, and the Beat reporter's first question
is what happened since the last council's date.

## The painter (after the decision is written)

`python -m poly sketch --brief` prints a fresh art direction and the painter's deadline. Launch one
`general-purpose` agent in the background with that direction, the decision block and the phase 2 transcript, and
this brief: "You are the court painter of a prediction-market council: a machine that sifts every big market down to
the crowd's favourites, five forecasters who estimate them blind, then a chair who sees the crowd's odds and bets one
market at a time.
Paint today's story (what the room believed, what the crowd said at the reveal, what we bet and passed on), with the
bets visible in the scene ('THE ONE to the playoffs: bought Yes at 24¢') and a wall label with the title, one plain
sentence and the UTC time." Then follow the craft and construction rules of the equity desk's painter
(`prompts/council.md`, "The Sketch artist", from STORY on), writing `.desk_sketch.svg` and `.desk_sketch.json` at the
repo root. Nothing waits for it until the summary is posted.

The painting is drawn by hand, in SVG, by the painter itself: never with an image-generation model or service
(João, 2026-12-04: "I don't want it to be AI generated for this. This has a unique vibe how we are doing. Keep them
coming always unique different ideas, always very well done, different vibes and imagination always"). Every
council gets a new idea, a new style and a new mood: the brief's direction already avoids the recent media
(`poly_journal/sketches/styles.jsonl`), and the painter also avoids the recent ideas (the titles there).

## The stats card (after the painting)

`python -m poly card` marks the held markets and draws one image João reads in ten seconds, in plain labelled numbers
(no dots or bars to decode): NAV and its change since the start, cash, money in bets, every open bet (the crowd's
chance when we bought → now, our own number and, when a council revised it, the one the bet was sized on, the money in
it, its P&L) with a two-line story under it, today's moves (bought, sold, resting, each held bet re-checked and kept
with our number before → after, passed) and the track record (resolved forecasts toward 100, the trial day toward 56,
how far the crowd moved our way since we bought). The story is the market's `- Card:` line in
`poly_journal/notes/theses.md`: write one for every held market when you update the theses, in plain words a newcomer
gets (what is happening in the world, then "We bet ..."), blind-safe like the rest of the file (no price, no P&L, no
entry level). It writes the PNG to `/mnt/project-files/poly-cards/` and a NAV row to `ledger/nav.jsonl` (later cards
draw the NAV line from it). Post it as its own message right after the painting, under a one-line headline (NAV and
its change), with the PNG attached.

In LIVE mode, check the orders first: the executor on João's server never reports back, so `python -m poly status
--sighted` reads each resting order's public book and prints `in the public book` or `NOT in the public book` beside
it (`not ... yet` within 20 minutes of the ticket: the server places it on its first timer run after the push; a buy
at the ask fills at once and shows in the wallet instead). The card's one line names any order the server has not
placed; the card itself draws every order this council left resting.
