# AGI-Trading-Bot: the Polymarket council

This repository is the **Polymarket council**: an odds-blind forecasting council that bets real money (João's
wallet, ~$100) on Polymarket. Everything a new session needs is in the repo; there is no history to read elsewhere.

**Which session are you?** Pick by the task's own words, then follow only that file:

| The task names | Follow |
|---|---|
| the Polymarket council, `poly/MANUAL.md`, or the event council (a watcher alert on a held bet) | [`poly/MANUAL.md`](poly/MANUAL.md) and [`prompts/poly_council.md`](prompts/poly_council.md) |
| the equity desk, Hyperliquid, "Claude desk", or `python -m desk` (also a task that says "read CLAUDE.md and follow its session checklist") | [`desk/MANUAL.md`](desk/MANUAL.md): it is the desk's whole manual, checklist and caps included |
| the daily chart or `desk chart` | only that task's steps: read-only, no clock or lock, no council, commit nothing |
| anything else (a fix, a question, a rework) | read [`poly/README.md`](poly/README.md), [`poly/RULES.md`](poly/RULES.md) and [`poly/DESIGN.md`](poly/DESIGN.md) first |

The two are separate: a council session never runs `python -m desk` trading commands, and an equity desk session
never touches `poly/` or `poly_journal/`.

## João's rules (every session)

- **Truth over anyone's words, João's included.** Report outcomes as they are: losses, failures, skipped steps.
- **Secrets.** Never ask for, print, echo, store or commit a key (`HL_AGENT_KEY`, a wallet or session key, a token).
  Never run `env` or `printenv`. Keys only ever go into the executor's setup on João's own server.
- **Money is his.** Only João lifts a pause (`poly resume`, `desk resume`). His money rules (the 75-95c band, the
  stake, the 30 days, selling, the caps) change only on his word. Anything that cannot be undone waits for his go.
- **The blind wall.** Phase 1 never sees a market price; memory and notes never hold one.
- **Never touched:** weather markets; markets about our maker (Anthropic, Claude, its people, benchmarks its models
  compete on). The full list, with dates and his words: [`poly/RULES.md`](poly/RULES.md).
- **Improve the machine.** Every session fixes the small problems it finds (on a `claude/` branch, a PR to `main`,
  merged once CI is green), not only reports them.
- Short replies, headline first. Be bold, and test against reality.

## Where things live

| | |
|---|---|
| The council's code, design, rules, manual | `poly/` |
| The meeting, the painter | `prompts/poly_council.md`, `prompts/painter.md`; the members: `.claude/agents/poly-*.md` |
| The council's journal (ledger, notes, memory per market) | branch `claude/poly-journal`, folder `poly_journal/` |
| The executor and both move watchers (João's AWS server, code from `main`) | `poly/executor.py`, `watcher/`, setup `poly/AWS.md` |
| The equity desk (paused; holds live positions) | `desk/`, journal on `claude/desk-journal` |
| João's market browser (his Vercel site, deployed from `main`) | `market-browser/` |
| Tests | `python tests_poly.py` (offline, seconds); CI runs `tests_smoke.sh` and `node market-browser/test.mjs` |

Old work (strategy backtests, the world model, the doomsday paper strategy, the Polymarket studies cited in
`poly/DESIGN.md`) was removed
from `main` on 2026-12-31; it is all in git history at commit `10e5ad3`
(`git checkout 10e5ad3 -- experiments/` brings it back).
