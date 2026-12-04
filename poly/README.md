# The Polymarket council (paper mode)

An odds-blind forecasting desk for Polymarket. Design, for approval: https://claude.ai/artifact/HTSezkDj5G186S8S3eWGiE

Five seats estimate each market's probability without ever seeing a price, a betting line or anyone's forecast
(phase 1). Only after the council's number is written does the chair reveal the market's price (phase 2), blend the
two in log-odds and bet quarter-Kelly on the gap, as a maker whenever it can, inside hard caps.

**Nothing in this package can place an order.** Tickets fill on paper at a conservative price (the mid for a maker,
the ask plus the fee for a taker). Real money waits for João's go and the executor on his computer (design section 11).

A council session follows [`MANUAL.md`](MANUAL.md); the meeting itself (seats, oath, research, floor, reveal) is
[`prompts/poly_council.md`](../prompts/poly_council.md), and the members' tool limits are in `.claude/agents/poly-*.md`
(seats have no web; the researcher's reply is a count; the censor writes the only cards the seats read).

## A session

| Step | Command | Prints |
| --- | --- | --- |
| Scan: pick 6–10 markets, seal every price, write blind sheets | `python -m poly scan` | the agenda, no prices |
| The Researcher writes raw notes to `ledger/raw/`; the Censor writes fact cards to `research/<session>/cards.jsonl` | (agents) | a count only |
| Lint the cards: odds words, betting lines, prediction sites, the market's own price in any form | `python -m poly lint` | card ids and hit kinds |
| The council debates from `markets.md` and `cards.clean.jsonl`, then records its sealed finals | `python -m poly forecast --market ID --seats "Actuary=0.31,..."` | our number |
| **Reveal** (phase 2 starts here) | `python -m poly reveal` | the sealed prices next to our numbers |
| Size each market: blend, edge after costs, quarter-Kelly, caps | `python -m poly size --market ID [--q-informed Q] [--kind catalyst --exit ".."] --record` | TRADE or PASS, and why |
| Held positions: hold, sell as a maker, or exit | `python -m poly review --market ID --record` | the verdict |
| Housekeeping (network, counts only) | `python -m poly mark` · `python -m poly resolve` | counts |
| The scorecard | `python -m poly score` | Brier, the blend test, closing-line value, P&L, the dumb baseline |

`status` is blind (cash and counts); `status --sighted` shows positions and P&L and belongs to phase 2.
`clock start|lap|stop|done` is the council's own clock and lock (the equity desk's lock is never touched);
`pause --reason` / `resume` is João's switch; `score --blind` is the forecast record phase 1 may read;
`sketch` borrows the equity desk's painter with the council's own folder and branch.

## The journal (`poly_journal/`, or `$POLY_JOURNAL`)

- `notes/`, `research/`: blind-safe. Theses, our own past estimates, the blind sheets and the clean fact cards.
- `ledger/`: sighted, phase 2 only. Sealed price snapshots (compressed: a stray `cat` or `grep` shows no
  numbers), the Researcher's raw notes, quarantined cards, forecasts, tickets, marks and outcomes.

Every number the code uses is in `config.py`, beside the design section it comes from.

## Tests

`python tests_poly.py`: offline (fixtures, no network), about a second.
