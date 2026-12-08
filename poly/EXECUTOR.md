# The executor: set it up once

The council in the cloud never holds a key. In live mode it writes order tickets, and this small program on your
own server or computer places them on Polymarket with a **session key**: a key your wallet authorizes to place and
cancel orders but that **cannot withdraw** (Polymarket's rule). You can end it at any time (`revoke`), and it
expires by itself after 180 days. The code is one file, [`executor.py`](executor.py), short enough to read.

**Where it runs.** Best on an always-on server: [AWS.md](AWS.md) sets one up step by step (Stockholm, free for 6
months), and then nothing depends on your PC being on. The steps below put it on your own Windows computer instead.
On Linux the same steps work with `python3 -m venv .venv-poly` and `.venv-poly/bin/...`: the key goes in
`~/.poly-executor/session.key`, a file only you can read, and `install` sets up a sandboxed systemd timer.

## What you need

- Windows (macOS and Linux work too) with **Python 3.11 or newer** (python.org) and **Git** (git-scm.com). On a
  server, [AWS.md](AWS.md)'s install line puts both there.
- Your Polymarket **wallet address**: the address in polymarket.com's profile menu, the one that holds your cash.
- Your wallet's **owner private key**, used once during setup and never stored:
  - if you signed up with email or Google, export it at reveal.magic.link/polymarket ("Export private key");
  - if you signed up with MetaMask or another wallet, export it from that wallet.
- A **Relayer API key**: polymarket.com > Settings > API Keys > Relayer API Keys (copy the API key and its signer
  address). If that page doesn't open for you, press Enter when setup asks for it: setup then makes a builder key
  with your owner key, uses it once and deletes it again.

## Five steps (Command Prompt)

1. **Get the code and its two libraries**
   ```
   git clone https://github.com/jpcpais01/AGI-Trading-Bot "%USERPROFILE%\AGI-Trading-Bot"
   cd /d "%USERPROFILE%\AGI-Trading-Bot"
   py -m venv .venv-poly
   .venv-poly\Scripts\pip install -r poly\requirements-executor.txt
   ```
2. **Make the session key**: `.venv-poly\Scripts\python poly\executor.py setup`. It asks for the wallet address,
   then for the owner key and the Relayer key (hidden while you type or paste). The session key goes into Windows
   Credential Manager. Nothing saves the owner key, so clear your clipboard afterwards.
3. **Self-test**: `.venv-poly\Scripts\python poly\executor.py check --order`. It rests one $1 bid far below a busy
   market and cancels it at once. It must end with **PASS**.
4. **Tell Claude** in the Polymarket project's chat: "self-test passed", with the wallet address and the cash it
   printed (both are public; never paste a key anywhere). Claude then switches the council to LIVE
   ([MANUAL.md](MANUAL.md), "Going live").
5. **Turn it on**: `.venv-poly\Scripts\python poly\executor.py install`. Every minute while you're logged in,
   it fetches the council's journal and places, checks or cancels orders. On a laptop, untick "Start the task only
   if the computer is on AC power" in Task Scheduler (the install prints where).

## Every day: nothing

The council meets once a day; its orders rest for 8 hours and expire by themselves. If the executor's computer is
off when the council decides, its orders are skipped (never placed late) and the next council decides again: one
more reason for a server.

| Command | What it does |
| --- | --- |
| `executor.py status` | where the key is, the schedule (Linux: next and last run), its limits, open orders and the recent log (no network) |
| `executor.py run` | a dry run: what it would do right now |
| `executor.py check` | the wallet, the key's days left, the cash, close-only mode, and whether Polymarket takes orders from this computer's location |
| `executor.py uninstall` | stops the schedule |
| `executor.py revoke` | ends the session key (asks for the owner key again); Polymarket cancels its orders |
| `executor.py setup` | again after 180 days, or to replace the key |

## Its own limits

They live in `~/.poly-executor/config.json` (Windows: `%USERPROFILE%\.poly-executor\config.json`) on the computer
that runs it. They are yours to change; the council cannot change them.

| Setting | Default | Meaning |
| --- | --- | --- |
| `max_order_usd` | 15 | the largest single buy (the council's own cap is 8% of the account, about $8) |
| `max_day_usd` | 60 | all buys placed in any 24 hours |
| `max_open_orders` | 10 | resting orders at once |
| `max_ticket_age_hours` | 3 | a decision older than this is skipped, never placed late |
| `price_min`, `price_max` | 0.02, 0.98 | no orders at the extremes |
| `max_through_mid` | 0.05 | never buys more than 5 points above the market's mid at that moment (sells: 15 below), so a bad ticket can't sweep a thin book |
| `auto_sell_at` | 0.99 | sells a council bet the minute its side bids this or more, whatever the tickets say (below); `null` turns it off |

## The one sale it makes on its own

Every run it reads what the wallet holds and the public book of each council bet in it (Polymarket's public data, no
key). When a bet's side bids `auto_sell_at` (99c) or more, it sells all of it at once, only into bids at that price
or better (a fill-and-kill order: what those bids cannot take stays held, and is tried again ten minutes later).
João asked for it on 2026-12-08 ("auto sell at 99c"). It sells only sides a council BUY ticket bought, only while
the council is live in this wallet, never in a market where one of the council's own orders is open, and it goes on
during a pause (it is a sale). The council books the sale from the wallet's public trades at its next sync.

## What it never does

- Move or withdraw money: the session key can't, and the code never asks.
- Change its own code: it reads the journal with `git fetch` and `git show` only. New code arrives only when you
  `git pull` yourself (on a server, the install line again). On Linux, systemd's sandbox makes the scheduled runs
  unable to write anything but `~/.poly-executor` and the repository's `.git`.
- Place an order while Polymarket says this computer's location may not trade (it asks
  `polymarket.com/api/geoblock` before placing; checks and cancels go on).
- Buy while the council is paused or in paper mode (selling and cancelling still work in a pause).
- Sell anything the council did not buy, or anything at all on its own except the 99c sale above.
- Trade a market about Anthropic or Claude.
- Send the order heartbeat (that would arm Polymarket's cancel-all on the account).

Its log is `~/.poly-executor/executor.log` (Windows: `%USERPROFILE%\.poly-executor\executor.log`). The cloud never
sees it: the council reads what filled from the wallet's public trades (`python -m poly sync`).
