# The Polymarket council: the meeting (steps 3 to 6 of poly/MANUAL.md)

You, the main session, are the **chair**. A script picks the markets; researchers bring the facts; tables of three
forecasters estimate each market and argue it out, never seeing a price; then you reveal the prices and decide the
trades one market at a time, inside João's rules (poly/RULES.md), which the tools enforce.

```
scan       the funnel and the agenda (a script, ~1 min): sealed prices, blind sheets, tables of ten     counts only
research   5 markets a researcher, all launched at once: new markets get the five questions,
           known ones only what changed since their memory                                            ~15 min
lint       a script drops every line that carries odds or the market's price -> the clean facts          seconds
round 1    3 members a table, each alone: a number, a reason, questions                                 ~10 min
the talk   `poly table` puts the first numbers on record and writes the transcript; the table reads it
           and talks freely (rounds 2 and 3) on the markets it is split on, with its questions answered   ~10 min
   │       every agenda market has the council's number on record                                     by 60 min
   ▼
REVEAL     `poly shortlist --live`: what is worth buying now, the soonest due first
held       each held market due for review: phase 2, `review --record`
one by one top of the list: what does the market know? -> the table again -> `size --record` -> push
   │       until the money, the caps or the edge run out, or the clock's hard stop                    150 min
remember   `poly remember`: the session's facts and numbers into the council's memory
```

`python -m poly clock lap --stage <name>` as each stage starts (`scan`, `research`, `round1`, `talk`, `held`,
`trades`), and a plain `clock lap` before every market of phase 2.

**You are blind too until the reveal.** Before `poly table` says every agenda market has its number, never open
`poly_journal/ledger/` (sealed prices, the researchers' raw sheets), never read a researcher's file, never run
`shortlist`, `reveal`, `size`, `review`, `status --sighted` or `score` (without `--blind`), never search the web
yourself. The scan, the lint and the table print counts only, and the researchers reply with a count. If a price
reaches you anyway, say so in the transcript and flag the market `LEAKED` in the decision.

## Who is in the room

| Member | Agent type | Reads | Never |
| --- | --- | --- | --- |
| Researcher | `poly-researcher` | the open web (odds included) | writes odds, talks to the tables |
| Historian (outside view) | `poly-member` | the sheets, the clean facts, the memory, the transcript | prices, the web |
| Reporter (inside view) | `poly-member` | the same | prices, the web |
| Skeptic (rules and the other side) | `poly-member` | the same | prices, the web |

Launch every member with the Agent tool (no model override). If those agent types are not listed in this session,
use `general-purpose` and paste the matching `.claude/agents/` file at the top of the brief. Name every instance
(`researcher-3`, `historian-2`, `skeptic-2`) and keep the names and agent ids in `/root/.chair_private/<s>-names.md`:
the talk and phase 2 reach a member again with SendMessage, so it keeps its memory of the markets. Launch independent
agents in one message, in parallel (in waves of about ten if the session caps them).

Why three and not five: the median of three independent numbers already cancels most single-member errors, three
lenses cover the methods five fixed roles did (base rates and models; facts and procedure; rules and the red team),
and the saved agents pay for the talk, which is where a table catches what one member missed.

## Stage 1: the scan

`python -m poly scan --session <s> --clarify` (the session id is `YYYYMMDD-HHMM` UTC; every later command takes it).
The funnel, in João's order: every open market with $10,000+ traded in 7 days → kept topics → the favourite priced
75-95c → due in 1-30 days → a book 6 points wide or less with written rules. Then the agenda: the held markets due
for review, then the survivors, the soonest due first, at most two of one event, up to 50; a market a council
priced in the last few days that has barely moved waits behind the fresh ones. Under $5 free to spend, only the held
markets due for review (`--ignore-cash` overrides). It seals every price, writes the blind sheets
(`research/<s>/markets.md`) and the tables' sheets (`table-<k>.md`, ten markets each), says how many markets are
known to the council's memory, and prints counts last.

## Stage 2: research and the lint

1. `python -m poly brief --session <s>` writes every brief into `/tmp/poly_briefs/<s>/`: `research-<k>.txt` (five
   markets each, in agenda order, so researchers 2k-1 and 2k cover table k) and `member-<name>-<k>.txt`.
2. Launch every researcher at once: "You are researcher-k. Your brief is `/tmp/poly_briefs/<s>/research-<k>.txt`:
   read it first and follow it exactly." A new market gets the five questions (now, scheduled, the base rate, the
   rules, the other side) and the lane's playbook; a market in `poly_journal/memory/` gets only what changed since,
   at half the searches. At the box (~14 minutes) send each one still out "write what you have now".
3. `python -m poly lint --session <s>` as researchers reply (it rebuilds everything each time, so a rerun loses
   nothing): every line with odds, a betting line, a prediction site or the market's own sealed price is dropped
   into the quarantine; the rest becomes `research/<s>/facts/<id>.md`, the only facts the tables read.

## Stage 3: the tables (blind, free)

1. **Round 1, alone.** As soon as researchers 2k-1 and 2k have replied and the lint has run, launch table k's three
   members: "You are the Historian at table k. Your brief is `/tmp/poly_briefs/<s>/member-historian-<k>.txt`: read
   it first and follow it exactly." Each writes `r1.txt` in its own folder: `ESTIMATE <id>: <p>% | <reason>`, plus
   `Q <id>: <a fact I lack>` and `SAY <id> to <name>: ...` lines. Nobody sees anyone's work in round 1: the first
   numbers must be independent, which is what makes their median worth more than any one of them.
2. **On record.** `python -m poly table <k> --round 1` once the three have replied. It records the council's first
   number for every market of the table (the median), writes the transcript `research/<s>/talk-<k>.md` (every
   number and reason, no price), and names the markets to settle: members 10+ points apart, a question asked, or a
   rules flag (UNTRADEABLE). If the table asked questions it writes `questions-<k>.txt`: launch `researcher-q<k>`
   with it (eight minutes, hard), and lint when it replies.
3. **The talk.** Send each of the three members the message in `/tmp/poly_briefs/<s>/talk-<k>-r2.txt` (SendMessage,
   by name). They read the transcript, the answers to the questions, and talk: answer each other by name, challenge,
   concede, ask, and write `r2.txt` (SAY lines, then an ESTIMATE for every market they discussed). Then
   `python -m poly table <k> --round 2`. A market still 20+ points apart may get a round 3 the same way
   (`talk-<k>-r3.txt`, then `--round 3`); after that the median stands, the spread is kept, and members more than
   20 points apart halve the stake. No market needs the talk if the three agree and nobody asked anything: their
   first number is the council's number. The table is free to argue any market it likes, not only the ones the
   chair names.
4. **The reveal may start** when `poly table` prints "Every agenda market has the council's number". A market with
   fewer than two members' numbers stays unrevealed and is named in the decision.

Briefs ask for numbers and a reason in a sentence or two, never for thinking written out: the API's safeguards stop
an agent asked to write out its internal reasoning, and a member stopped that way is replaced by a fresh one with the
same brief, never messaged again.

## Stage 4: the reveal and the trades (phase 2)

1. `python -m poly shortlist --live`: every new agenda market our number would buy now, re-quoted from the live book
   with `size`'s own arithmetic (the blend, the 75-95c band, 30 days, the fee, the stake, the caps), the soonest due
   first, then the near misses (ours 8+ points from the market). Saved to `ledger/debates/<s>-shortlist.txt`. Write
   the phase 2 transcript to `ledger/debates/<s>.md` (it holds prices: never in research/).
2. **Held markets due for review** first, with the steps below, then
   `python -m poly review --market <id> --q-informed <q> --live --record`: HOLD (the bet rides to the end, also once
   the market has caught up with our number) or EXIT (a fresh look puts the market 4+ points over our number).
3. **One market at a time**, from the top. Keep three or four phase 2 researchers working ahead of you.
   a. `python -m poly past --market <id>`: earlier councils' numbers and decisions, and its memory file.
   b. **What does the market know that we don't?** `python -m poly p2brief --name <topic> --market <id> [...]` writes
      the brief (our number and reasons, the price with its time, the table's questions, the sites that refused, a
      hard 8 minutes); launch a `poly-researcher` with it: phase 2 searches freely, odds included, and replies in
      five lines a market.
   c. **The table again.** `python -m poly asks --market <id>` writes `/tmp/poly_asks/<s>/<id>.md` with the table's
      talk on it; paste the researcher's facts into its sections whole, every price, odd and crowd reference taken
      out, the sides headed plainly "The case for No" and "The case for Yes"; `python -m poly asks --check`; then send
      it to the table's three members ("open only that file"). They talk it through and each ends with
      `INFORMED <id>: <p>% | <the fact that moved me, or "no change">`. The informed number is their median. Never
      give them the price or the book, and never a ledger path: `size` already weighs the market, so a member who
      saw it would count it twice.
   d. **Size.** `python -m poly size --market <id> --q-informed <q> --live --record`: TRADE or PASS and why. It buys
      at the ask when the edge there clears the bar, else rests a bid inside the spread for 8 hours. Linked bets
      (one piece of news moves them both): `--group <topic>` so the 20% group cap binds across them; the shortlist
      marks shared names. SHORT OF CASH: `--record` wrote sales of held bets bidding 98c+ instead; push, wait for
      them (`status --sighted`, then `sync`), run the same line again. You may pass on a TRADE with a written reason
      (`--chair-pass "<why>"`: a rules flag, a leak, an insider market, a fast book), never size up past it.
   e. **Push now** (`council <UTC time>: order <n>`; never a price in a commit message): the server never places a
      ticket decided more than 3 hours earlier.
   f. Re-run the shortlist after every five orders or so.
4. **Stop** when `size` passes for a full cap, when nothing left clears the bar, or at the clock's STOP.
5. **Corrections.** A fact the room never priced that turns up after a ticket: the table's new median via
   `python -m poly correct --market <id> --q-informed <q> --why "<what was missed, dated>"` (no ticket), then say in
   the decision whether the trade still stands.
6. Arguments decide, not votes. Truth over anyone's words, João's included.

## Stage 5: remember

`python -m poly remember --session <s>` folds every agenda market's clean facts and its table's numbers and reasons
into `poly_journal/memory/<id>.md`. For each market phase 2 researched, also
`python -m poly remember --session <s> --market <id> --facts /tmp/poly_asks/<s>/<id>.md` (the ask file's price-free
fact lines). Every line passes the odds check again on the way in: a memory is read blind by every later council.

## The decision (`poly_journal/ledger/decisions.md`, newest first)

```
## <YYYY-MM-DD HH:MM> UTC DAILY|EVENT — <verdict in under 10 words>
Think time: <from `poly clock stop`> · <n> through the funnel, <m> forecast (<k> known), <j> sized · mode LIVE
Stages: <the `Stages:` line `poly clock stop` printed>
| Market | First → table → informed | Market | Blend | Action |
| <question, id> | 31% → 29% → 27% (spread 13) | 24% | 26% | BUY YES 7 @ 0.24 at the ask ($1.68) |
Held: <each held market reviewed: HOLD / EXIT and why>
Passed: <every market phase 2 looked at and did not trade, and why>; the other <n>: <counts by reason>
Stopped because: <the cap that filled, no edge left, or the clock>
The sharpest thing said: "<quote>" (<member>)
```
A live order reads "BUY YES 7 @ 0.24 at the ask" or "resting 8h", never "bought" until `sync` shows it filled. Then
update `notes/theses.md`: one entry per held market (the thesis, what would make us exit, a `- Next date:` line
written like `Dec 6`, and its `- Card:` story in plain words for the stats card), with no price, no P&L and no entry
level; under `## Watched (not held)` the dated facts of markets phase 2 passed on.

## The EVENT council (woken by the move watcher, the book only)

The watcher names the held markets that moved 10 points since a council last saw them or reached our number. One
table of three re-estimates them: `poly scan --markets <ids> --clarify` (one table, the EVENT marker), `poly brief`
(its members are told it is a review, never which way anything moved), one researcher (what changed since the
memory's last date), `poly lint`, round 1, `poly table 1 --round 1`, a round 2 only if they are split. Then the
reveal (`reveal --live`), the phase 2 steps a to c, and `review --record`: HOLD or EXIT. No new markets, no adds.
About 20 minutes (`poly clock start --depth EVENT`). Then `poly remember`.

## After the decision

The painter (`prompts/painter.md`) starts in the background the moment the decision is written; the summary, the
painting and the stats card follow in poly/MANUAL.md steps 8 and 9.
