# AGI Trading Bot: Claude's conviction portfolio on Hyperliquid equity perps

Claude manages João's account itself: it researches, decides and journals. There's no bot strategy. Since
2026-12-03 it runs a conviction portfolio (3–6 different bets held 1–8 weeks, ~1.0–1.5x net long, a small tactical
sleeve), reviewed every weekday by a council of Claude agents. This repo gives it the tools: a risk-capped CLI, a
trade journal, a NAV log vs QQQ (deposits and withdrawals excluded), and an event watcher that wakes it up.

| piece | where |
|---|---|
| Trading CLI with hard risk caps | `python -m desk -h` (`desk/`) |
| Trader's operating manual | `CLAUDE.md` |
| How the desk works and why (start here for a review) | `docs/DESIGN.md` |
| Venue reality check | `MARKETS.md` |
| Journal (trades, equity vs QQQ, notes) | `journal/` on branch `claude/desk-journal` |
| Event watcher (GitHub Actions, every ~10 min) | `watcher/watch.py`, `.github/workflows/watcher.yml` |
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
≤5x leverage · ≤5% equity lost at a position's stop (fees, slippage and funding included; also on adds and moved
stops) · ≤5 positions · ≤8% of equity at risk across all stops · isolated margin · exchange-side stop on every
position, and on every resting limit entry as an attached child order (if the stop can't be placed, the position is
closed immediately) · holding period 5 min to 8 weeks · drawdown ladder on NAV (−15%: half size, −25%: core only) ·
kill switch at NAV −40%, which flattens everything and locks the desk · `desk pause` / `desk resume` (João's switch)
· allowlist: equity ETFs, indices and stocks on `xyz` (any sector), no crypto · $0.5M minimum 24h volume, ≤15 bp
spread, ≤30 bp round trip at our size.
