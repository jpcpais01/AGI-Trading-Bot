# The Polymarket council (live since 2026-12-04)

An odds-blind forecasting desk for Polymarket. Design: [`DESIGN.md`](DESIGN.md) (every rule, why, the evidence, the risks and the open questions; the first design page, for approval: https://claude.ai/artifact/HTSezkDj5G186S8S3eWGiE)

Five seats estimate each market's probability without ever seeing a price, a betting line or anyone's forecast
(phase 1). Only after the council's number is written does the chair reveal the market's price (phase 2), blend the
two in log-odds and bet on the gap, at the ask when the edge there clears the bar (else a bid resting inside the
spread), inside hard caps. It buys only a side the market prices at 75-95c and the blend rates higher still, in a
market due within 30 days, with a stake that wins 1% of NAV if the side wins (never more than quarter-Kelly), and
looks at the markets due soonest first (João, 2026-12-06 and 2026-12-07). A script, not an agent, picks the markets
(`poly scan`, the funnel).

**Nothing in the cloud can place an order or holds a key.** In paper mode tickets fill on paper at a conservative
price (a BUY at the mid for a maker, at the ask plus the fee for a taker; a maker SELL above the mid rests until a
later mark's bid reaches its limit, and is never booked under it). In live mode (João, 2026-12-04: "Build it, live once
it works") a ticket is an order: [`executor.py`](executor.py) on João's always-on server places it with a session key
that cannot withdraw ([AWS guide](AWS.md), [any computer](EXECUTOR.md)), and `sync` books the fills from the wallet's public trades.

A council session follows [`MANUAL.md`](MANUAL.md); the meeting itself (the funnel, research, seats, reveal, the
trades one by one) is [`prompts/poly_council.md`](../prompts/poly_council.md), and the members' tool limits are in
`.claude/agents/poly-*.md` (seats have no web; researchers reply with a count; the censor writes the only cards the
seats read).

## A session

| Step | Command | Prints |
| --- | --- | --- |
| Scan: the funnel (every market with $10,000+ traded in 7 days → kept topics → the favourite priced 75-95c → due in 1-30 days → a book we can trade), then the agenda (the held markets due for review, then up to 50 survivors, the soonest due first; the held ones only when less than $5 is free to spend), seal every price, write blind sheets and seat batches | `python -m poly scan --session S --clarify [--ignore-cash]` | the funnel's counts and the agenda, no prices |
| The Researcher writes raw notes to `ledger/raw/`; the Censor writes fact cards to `ledger/censor/<session>/cards*.jsonl`; the lint copies the clean ones to `research/<session>/cards.clean.jsonl` | (agents) | a count only |
| Lint the cards: odds words, betting lines, prediction sites, the market's own price in any form | `python -m poly lint` | card ids and hit kinds |
| Record the seats' sealed finals: every agenda market from the seats' files, or one market | `python -m poly forecast --collect` · `python -m poly forecast --market ID --seats "Actuary=0.31,..."` | counts · our number |
| **Shortlist** (phase 2 starts here): the new markets worth buying now (sides priced 75-95c that our blend rates higher still, due within 30 days), the soonest due first | `python -m poly shortlist --live` | prices, our numbers, the plan for each |
| The sealed prices next to our numbers, one market or all | `python -m poly reveal [--market ID] --live` | prices and our numbers |
| What earlier councils found on a market (into the phase 2 brief) | `python -m poly past --market ID` | their numbers, decisions, note files |
| Size each market: blend, the band, edge after costs, the stake (to win 1% of NAV, at most quarter-Kelly), caps | `python -m poly size --market ID [--q-informed Q] [--kind catalyst --exit ".."] --record` | TRADE or PASS, and why |
| Held positions: hold, sell as a maker, or exit | `python -m poly review --market ID --record` | the verdict (recorded, HOLD included) |
| Correct an informed number after the fact (no ticket) | `python -m poly correct --market ID --q-informed Q --why ".."` | the old and new number and blend |
| EVENT council: just the held markets the watcher named | `python -m poly scan --markets ID,ID --clarify` | the agenda, no prices |
| Housekeeping (network, counts only) | `python -m poly sync` · `python -m poly mark` · `python -m poly resolve` | counts |
| Live: withdraw a resting order | `python -m poly cancel --ticket ID --why ".."` | the request (the executor cancels it) |
| Live: the switch (after the executor's self-test) | `python -m poly live --wallet 0x..` · `python -m poly paper` | the mode |
| Live: a restart in a new wallet, on João's word (the history goes to `ledger/archive/`, never read) | `python -m poly restart --wallet 0x.. --why ".."` | what moved, and the new start |
| Live: João's deposit (+) or withdrawal (-), once he says he made it (the start and the cash move together) | `python -m poly flow [--usd X --why ".."]` | the flows and the start |
| Live: the server's limits (24-hour buys, one order, orders resting), or João's new one | `python -m poly server [--day-usd X] [--order-usd X] [--open-orders N] [--why ".."]` | the limits and what is left |
| The scorecard | `python -m poly score` | Brier (by lane, by seat, and by way in: held, funnel, settled), the blend test, closing-line value, P&L, the dumb baseline, and forecasts and bets by how sure we were (under 60%, 60-75%, 75-90%, 90%+) |
| The stats card for João (after the painting) | `python -m poly card` | a PNG in `/mnt/project-files/poly-cards/` |

`status` is blind (cash and counts); `status --sighted` shows positions and P&L and belongs to phase 2.
`clock start|lap|stop|done` is the council's own clock and lock (the equity desk's lock is never touched; `lap --stage <name>` marks a stage, and `stop` prints each stage's length);
`pause --reason` / `resume` is João's switch; `score --blind` is the forecast record phase 1 may read;
`sketch` borrows the equity desk's painter with the council's own folder and branch.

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

- `notes/`, `research/`: blind-safe. Theses, our own past estimates, the blind sheets and the clean fact cards.
- `ledger/`: sighted, phase 2 only. Sealed price snapshots (compressed: a stray `cat` or `grep` shows no
  numbers), the Researcher's raw notes, quarantined cards, forecasts, tickets (paper fills, or live orders and their
  synced fills), marks and outcomes.
- `state.json`: the mode (paper or live, and the wallet's public address), the start cash, the pause.

Every number the code uses is in `config.py`, beside the design section it comes from.

## Tests

`python tests_poly.py`: offline (fixtures, no network), about a second. It sets `POLY_OFFLINE=1`, which keeps `size` and `shortlist` from reading the wallet or syncing fills; never set it in a council.
