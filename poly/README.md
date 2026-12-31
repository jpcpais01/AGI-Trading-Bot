# The Polymarket council (live since 2026-12-04)

An odds-blind forecasting council for Polymarket. Why every rule exists, the evidence and the open questions:
[`DESIGN.md`](DESIGN.md). João's standing rules: [`RULES.md`](RULES.md). A session: [`MANUAL.md`](MANUAL.md). The
meeting: [`prompts/poly_council.md`](../prompts/poly_council.md).

A script picks the markets (`poly scan`, the funnel). Researchers write dated, sourced facts, and a lint drops any
line with a price in it. Tables of three members (Historian, Reporter, Skeptic) estimate each market without ever
seeing a price, first alone, then talking freely with each other. Every number goes on record before the chair
reveals the market's price (phase 2), blends the two in log-odds and bets on the gap inside hard caps. It buys only a
side the market prices at 75-95c and the blend rates higher still, in a market due within 30 days, with a stake that
wins 1% of NAV if the side wins (never more than quarter-Kelly), the soonest due first. What the council learns about
a market is kept in its memory (`poly_journal/memory/`), so a later council starts from it.

**Nothing in the cloud can place an order or holds a key.** A ticket is an order that
[`executor.py`](executor.py) on João's always-on server places with a session key that cannot withdraw
([AWS guide](AWS.md), [any computer](EXECUTOR.md)); `sync` books the fills from the wallet's public trades. (Paper
mode fills tickets on paper at a conservative price.) The members' tool limits are in `.claude/agents/poly-*.md`
(members have no web; researchers reply with a count).

## A session

| Step | Command | Prints |
| --- | --- | --- |
| Scan: the funnel (every market with $10,000+ traded in 7 days → kept topics → the favourite priced 75-95c → due in 1-30 days → a book we can trade), then the agenda (held markets due for review, then up to 50 survivors, the soonest first; held ones only when less than $5 is free), seal every price, write the blind sheets and the tables | `python -m poly scan --session S --clarify [--ignore-cash]` | the funnel's counts, the agenda (KNOWN or new), no prices |
| The briefs: one researcher per 5 markets (a known market is asked only what changed), one per table member | `python -m poly brief` | counts |
| The researchers write fact sheets to `ledger/raw/<S>/`; the lint keeps the clean lines in `research/<S>/facts/` | (agents) · `python -m poly lint` | counts and the kinds of lines dropped |
| A table's round on record (1 alone, 2-3 the talk); writes the transcript, the questions brief and the next round's message | `python -m poly table K --round N` · `--all` | counts, open markets |
| One market's number by hand | `python -m poly forecast --market ID --seats "Historian=0.31,..."` | our number |
| **Shortlist** (phase 2 starts here): new markets worth buying now, the soonest due first | `python -m poly shortlist --live` | prices, our numbers, the plan for each |
| The sealed prices next to our numbers | `python -m poly reveal [--market ID] --live` | prices and our numbers |
| What earlier councils found on a market, and its memory | `python -m poly past --market ID` | their numbers, decisions, the memory's date |
| The phase 2 researcher's brief (the table's questions and reasons, no prices) | `python -m poly p2brief --market ID` | the brief |
| The table's second look, price-free (`--check` flags a pasted line that may carry a price) | `python -m poly asks --market ID ...` · `--check` | the files |
| Size: blend, the band, edge after costs, the stake, the caps | `python -m poly size --market ID [--q-informed Q] --record` | TRADE or PASS, and why |
| Held positions: hold, sell as a maker, or exit | `python -m poly review --market ID --record` | the verdict |
| Correct an informed number after the fact (no ticket) | `python -m poly correct --market ID --q-informed Q --why ".."` | old and new |
| Remember: the session's facts and the tables' numbers and reasons into each market's memory | `python -m poly remember` · `--market ID --facts F` | counts |
| EVENT council: just the held markets the watcher named (one table) | `python -m poly scan --markets ID,ID --clarify` | the agenda |
| Housekeeping (network, counts only) | `python -m poly sync` · `mark` · `resolve` | counts |
| Live: withdraw a resting order | `python -m poly cancel --ticket ID --why ".."` | the request |
| Live: the switch, a restart in a new wallet (on João's word), his deposits, the server's limits | `poly live --wallet 0x..` · `paper` · `restart --wallet 0x.. --why ".."` · `flow` · `server` | the state |
| The scorecard | `python -m poly score` | Brier (first round, table, informed, blend, the crowd; by lane, member, way in), the blend test, closing-line value, P&L, the dumb baseline, by how sure we were |
| The stats card for João (after the painting) | `python -m poly card` | a PNG in `/mnt/project-files/poly-cards/` |

`status` is blind (cash and counts); `status --sighted` shows positions and P&L and belongs to phase 2.
`clock start|lap|stop|done` is the council's own clock and lock (the equity desk's lock is never touched; `lap --stage <name>` marks a stage, and `stop` prints each stage's length);
`pause --reason` / `resume` is João's switch; `score --blind` is the forecast record phase 1 may read;
`sketch` is the council's painter ([`paint.py`](paint.py), [`prompts/painter.md`](../prompts/painter.md)).

## The move watcher (every 10 minutes, on João's server)

[`watcher/poly_watch.py`](../watcher/poly_watch.py) re-quotes every held bet and wakes an EVENT council
([`MANUAL.md`](MANUAL.md)) when one moved 10 points since the last council saw it, reached our number, or settled: at
most 4 a day, one per market per 6 hours, never during the daily council's hours (12:40 to 17:15 Lisbon), never
while paused. The alert names markets and sides only, so phase 1 stays blind; the numbers are in the run log (on
the server, the Part D line with `status`: [AWS.md](AWS.md)).

It runs on João's AWS server beside the stock desk's watcher ([`watcher/server.py`](../watcher/server.py)), because
GitHub's free scheduler started the workflow once in its first 18 hours. Setup, once (João): [AWS.md](AWS.md) Part D
asks for the **Polymarket event council** task's Fire URL and token and checks the token. Until then the watcher
logs what it would send and wakes nobody.

## The journal (`poly_journal/`, or `$POLY_JOURNAL`)

- `notes/`, `research/`, `memory/`: blind-safe. Theses, our own past estimates, the blind sheets, the clean facts,
  the tables' transcripts, and each market's memory (facts and reasons, never a price).
- `ledger/`: sighted, phase 2 only. Sealed price snapshots (compressed: a stray `cat` or `grep` shows no
  numbers), the researchers' raw fact sheets, quarantined lines, forecasts, tickets (paper fills, or live orders and their
  synced fills), marks and outcomes.
- `state.json`: the mode (paper or live, and the wallet's public address), the start cash, the pause.

Every number the code uses is in `config.py`, beside the design section it comes from.

## Tests

`python tests_poly.py`: offline (fixtures, no network), about a second. It sets `POLY_OFFLINE=1`, which keeps `size` and `shortlist` from reading the wallet or syncing fills; never set it in a council.
