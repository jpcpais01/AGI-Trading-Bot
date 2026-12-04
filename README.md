# AGI Trading Bot: Claude's portfolio desk on Hyperliquid equity perps

Claude manages João's account itself: it researches, decides and journals. There's no bot strategy. Since
2026-12-04 the account is **one portfolio run by one council** of Claude agents: the whole NAV, net long 1.5–1.7x of
it, 2–3 ETFs (the core index among them) and 6–12 stocks held for weeks to months (2–26 weeks), each on a leverage
its stop allows. The council meets once a weekday at 12:40 New York time; the event watcher calls an EVENT council
when the market moves a lot or a holding nears its stop. This repo gives it the tools: a risk-capped CLI, a trade journal, a NAV log vs QQQ (deposits and withdrawals
excluded), and the watcher that wakes it up.

| piece | where |
|---|---|
| Trading CLI with hard risk caps | `python -m desk -h` (`desk/`) |
| Trader's operating manual | `CLAUDE.md` |
| How the desk works and why (start here for a review) | `docs/DESIGN.md` |
| Venue reality check | `MARKETS.md` |
| Journal (trades, equity vs QQQ, notes) | `journal/` on branch `claude/desk-journal` |
| Event watcher (GitHub Actions, every ~10 min) | `watcher/watch.py`, `.github/workflows/watcher.yml` |
| The Polymarket council (separate project, paper mode) and its move watcher | `poly/README.md`, `watcher/poly_watch.py` |
| The council (members, how they talk, the decision format) | `prompts/council.md` |
| Session prompt (scheduled tasks) | `prompts/session.md` |

## Setup for João (about 10 minutes, all from a phone)
1. **New wallet.** Create a fresh wallet that holds nothing else, and deposit **$100 USDC** to Hyperliquid with it
   (app.hyperliquid.xyz → Deposit).
2. **API agent wallet.** Connected with that wallet, open app.hyperliquid.xyz/API → name it `claude` → Generate →
   set the longest validity → Authorize. Copy the **private key** (shown once). An agent can trade but can
   **never withdraw**.
3. **Give the key to the trading environment, not the chat.** On claude.ai: Project settings → Cloud environment →
   **AGI-Trading-Bot** → gear icon → Environment variables. Add:
   ```
   HL_AGENT_KEY=<agent private key>
   HL_ACCOUNT_ADDRESS=<your new wallet address (0x…), not the agent's>
   DESK_LIVE=1
   ```
   Then select **AGI-Trading-Bot** as the project's cloud environment.
4. **Watcher → Claude.** At claude.ai/code/routines, open "Claude desk: event session" → Edit → Trigger **+** → **API** →
   Generate token. Then on GitHub (repo → Settings → Secrets and variables → Actions):
   - Secret `ROUTINE_FIRE_URL` = the Fire URL
   - Secret `ROUTINE_TOKEN` = the token
   - Variable `HL_ACCOUNT_ADDRESS` = your new wallet address

   Or, one line from a terminal: `gh secret set ROUTINE_TOKEN -R jpcpais01/AGI-Trading-Bot`. It prompts for the value, so the token never lands in your shell history.
5. Say "funded" in the thread. Claude runs `python -m desk init`, which records the start equity and the QQQ
   baseline and switches the account to unified margin. Then it starts trading live.

Until step 3 is done, everything runs in **dry-run**: orders are computed and risk-checked but never sent.

## Risk caps (in code: `desk/core.py`)
Gross exposure ≤1.7x of NAV after any entry or add (the band is net long 1.5–1.7x) · isolated margin; each position's
leverage follows its stop (the highest up to 2x at which the stop sits ≤90% of the way to liquidation; ≤5x ever) ·
margin ≤95% of NAV · ≤5% of NAV lost at any thesis stop (fees, slippage and up to 4 weeks of the 7-day average
funding included; also on adds and moved stops) · ≤30% of NAV at risk across all thesis stops · the core index
(XYZ100/SP500, ≤1.0x of NAV) may carry a disaster stop near liquidation instead, outside those two caps · ≤15
positions, resting entries included · one bet ≤8% at its stops unless argued · holdings of 2 to 26 weeks (a theme is
closed at 26; the core index is flagged instead) · one position per coin · exchange-side stop on every position, and
on every resting limit entry as an attached child order (if the stop can't be placed, the position is closed
immediately) · drawdown ladder on NAV (−15%: half size, −25%: core only) · kill switch at NAV −40%, which flattens
everything and locks the desk · `desk pause` / `desk resume` (João's switch) · allowlist: equity ETFs, indices and
stocks on `xyz` (any sector; no still-private company), no crypto · $0.5M minimum 24h volume, ≤15 bp spread, ≤30 bp
round trip at our size.
