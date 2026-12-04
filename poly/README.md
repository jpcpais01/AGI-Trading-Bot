# The Polymarket council (paper mode)

An odds-blind forecasting desk for Polymarket. Design, for approval: https://claude.ai/artifact/HTSezkDj5G186S8S3eWGiE

Five seats estimate each market's probability without ever seeing a price, a betting line or anyone's forecast
(phase 1). Only after the council's number is written does the chair reveal the market's price (phase 2), blend the
two in log-odds and bet quarter-Kelly on the gap, at the ask when the edge there clears the bar (else a bid resting
inside the spread), inside hard caps.

**Nothing in the cloud can place an order or holds a key.** In paper mode tickets fill on paper at a conservative
price (a BUY at the mid for a maker, at the ask plus the fee for a taker; a maker SELL above the mid rests until a
later mark's bid reaches its limit, and is never booked under it). In live mode (João, 2026-12-04: "Build it, live once
it works") a ticket is an order: [`executor.py`](executor.py) on João's always-on server places it with a session key
that cannot withdraw ([AWS guide](AWS.md), [any computer](EXECUTOR.md)), and `sync` books the fills from the wallet's public trades.

A council session follows [`MANUAL.md`](MANUAL.md); the meeting itself (seats, oath, research, floor, reveal) is
[`prompts/poly_council.md`](../prompts/poly_council.md), and the members' tool limits are in `.claude/agents/poly-*.md`
(seats have no web; the researcher's reply is a count; the censor writes the only cards the seats read).

## A session

| Step | Command | Prints |
| --- | --- | --- |
| Scan: pick 6–10 markets, seal every price, write blind sheets | `python -m poly scan` | the agenda, no prices |
| The Researcher writes raw notes to `ledger/raw/`; the Censor writes fact cards to `ledger/censor/<session>/cards*.jsonl`; the lint copies the clean ones to `research/<session>/cards.clean.jsonl` | (agents) | a count only |
| Lint the cards: odds words, betting lines, prediction sites, the market's own price in any form | `python -m poly lint` | card ids and hit kinds |
| The council debates from `markets.md` and `cards.clean.jsonl`, then records its sealed finals | `python -m poly forecast --market ID --seats "Actuary=0.31,..."` | our number |
| **Reveal** (phase 2 starts here) | `python -m poly reveal` | the sealed prices next to our numbers |
| What earlier councils found on a market (into the phase 2 brief) | `python -m poly past --market ID` | their numbers, decisions, note files |
| Size each market: blend, edge after costs, quarter-Kelly, caps | `python -m poly size --market ID [--q-informed Q] [--kind catalyst --exit ".."] --record` | TRADE or PASS, and why |
| Held positions: hold, sell as a maker, or exit | `python -m poly review --market ID --record` | the verdict (recorded, HOLD included) |
| Correct an informed number after the fact (no ticket) | `python -m poly correct --market ID --q-informed Q --why ".."` | the old and new number and blend |
| EVENT council: just the held markets the watcher named | `python -m poly scan --markets ID,ID --clarify` | the agenda, no prices |
| Housekeeping (network, counts only) | `python -m poly sync` · `python -m poly mark` · `python -m poly resolve` | counts |
| Live: withdraw a resting order | `python -m poly cancel --ticket ID --why ".."` | the request (the executor cancels it) |
| Live: the switch (after the executor's self-test) | `python -m poly live --wallet 0x..` · `python -m poly paper` | the mode |
| The scorecard | `python -m poly score` | Brier, the blend test, closing-line value, P&L, the dumb baseline |
| The stats card for João (after the painting) | `python -m poly card` | a PNG in `/mnt/project-files/poly-cards/` |

`status` is blind (cash and counts); `status --sighted` shows positions and P&L and belongs to phase 2.
`clock start|lap|stop|done` is the council's own clock and lock (the equity desk's lock is never touched);
`pause --reason` / `resume` is João's switch; `score --blind` is the forecast record phase 1 may read;
`sketch` borrows the equity desk's painter with the council's own folder and branch.

## The move watcher (every 10 minutes, on João's server)

[`watcher/poly_watch.py`](../watcher/poly_watch.py) re-quotes every held bet and wakes an EVENT council
([`MANUAL.md`](MANUAL.md)) when one moved 10 points since the last council saw it, reached our number, or settled: at
most 4 a day, one per market per 6 hours, never during the daily council's hours (12:40 to 15:45 Lisbon), never
while paused. The alert names markets and sides only, so phase 1 stays blind; the numbers are in the run log (on
the server, the Part D line with `status`: [AWS.md](AWS.md)).

It runs on João's AWS server beside the stock desk's watcher ([`watcher/server.py`](../watcher/server.py)), because
GitHub's free scheduler started the workflow once in its first 18 hours. Setup, once (João): [AWS.md](AWS.md) Part D
asks for the **Polymarket event council** task's Fire URL and token and checks the token. Until then the watcher
logs what it would send and wakes nobody.

## The journal (`poly_journal/`, or `$POLY_JOURNAL`)

- `notes/`, `research/`: blind-safe. Theses, our own past estimates, the blind sheets and the clean fact cards.
- `ledger/`: sighted, phase 2 only. Sealed price snapshots (compressed: a stray `cat` or `grep` shows no
  numbers), the Researcher's raw notes, quarantined cards, forecasts, tickets (paper fills, or live orders and their
  synced fills), marks and outcomes.
- `state.json`: the mode (paper or live, and the wallet's public address), the start cash, the pause.

Every number the code uses is in `config.py`, beside the design section it comes from.

## Tests

`python tests_poly.py`: offline (fixtures, no network), about a second.
