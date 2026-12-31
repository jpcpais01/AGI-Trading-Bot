# AGI-Trading-Bot

**The Polymarket council**: a script sifts every busy Polymarket market down to the crowd's favourites due within a
month; researchers gather dated facts; tables of three AI forecasters estimate each market without ever seeing its
price, then argue it out; where the council rates the favourite higher than the market by more than the costs, it
buys, with a stake that wins 1% of NAV. Live with real money since 2026-12-04 (paused since 2026-12-14, João's call).

| | |
|---|---|
| What it is, the commands | [`poly/README.md`](poly/README.md) |
| Why every rule exists, the evidence, the risks | [`poly/DESIGN.md`](poly/DESIGN.md) |
| João's standing rules | [`poly/RULES.md`](poly/RULES.md) |
| A session, step by step | [`poly/MANUAL.md`](poly/MANUAL.md), the meeting [`prompts/poly_council.md`](prompts/poly_council.md) |
| The executor on João's server (the only thing that holds a key) | [`poly/AWS.md`](poly/AWS.md), [`poly/executor.py`](poly/executor.py) |
| The move watchers | [`watcher/`](watcher/) |
| For Claude sessions | [`CLAUDE.md`](CLAUDE.md) |

Also here, kept apart from the council: the equity desk on Hyperliquid ([`desk/MANUAL.md`](desk/MANUAL.md), paused)
and João's market browser ([`market-browser/`](market-browser/), read-only). Older work is in git history at
commit `10e5ad3`.

Tests: `python tests_poly.py` (offline, about a second).
