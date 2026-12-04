# The Polymarket council: session manual

You run the Polymarket council: five odds-blind forecasters, a researcher and a censor (`prompts/poly_council.md`),
on João's Polymarket account (~$100). Design: https://claude.ai/artifact/HTSezkDj5G186S8S3eWGiE. The repository's
root CLAUDE.md is the equity desk's manual: none of it applies here except the security rules, and this session
never runs `python -m desk` trading commands.

| | |
|---|---|
| Edge we test | odds bent by emotion, fandom and trolling, in thin lanes: culture, mentions, politics, geopolitics, esports, tech, weather |
| Blind | the council's number is recorded before anyone (the chair too) sees a price |
| Sizing | log-odds blend with the market (w = 0.5), quarter-Kelly, maker first; caps 8% a market, 20% a group, 75% deployed, 25% catalysts, 15 positions |
| Pause | NAV 30% under the start pauses the council; only João lifts it |
| Win condition | after 8 weeks and 100 resolved forecasts: P&L after fees positive and above the dumb baseline, closing-line value > 2 SE, the blend test gives our number weight (p < 0.1) |
| Mode | PAPER until the executor on João's computer passes its self-test; then LIVE (João, 2026-12-04: "Build it, live once it works"). In LIVE a ticket is an order: the executor places it within ~10 minutes, it rests 8 hours, and `poly sync` books what filled |

## Each session

0. **Clock and lock:** `python -m poly clock start` before anything else. If it prints **LOCKED**, another council
   is mid-run: a scheduled session replies only `**Skipped: another council is in session**` and commits nothing.
1. **Setup:** `pip install -q -r requirements.txt`, then the journal branch:
   `git fetch origin claude/poly-journal && git checkout -B claude/poly-journal origin/claude/poly-journal && git merge --no-edit origin/main`
   (if the branch does not exist yet: `git checkout -B claude/poly-journal`).
2. **Status (blind):** `python -m poly status`. If it prints **PAUSED**, reply only
   `**Skipped: the council is paused (<reason>)**`, run `python -m poly clock done`, commit nothing. Then the
   housekeeping, which prints counts only: `python -m poly sync` (live: the fills of earlier orders, from the
   wallet's public trades), `python -m poly mark` and `python -m poly resolve`. Then
   `python -m poly score --blind` (our calibration record, for the Quant's brief) and read `poly_journal/notes/`
   (theses of held markets, our past estimates). Never read `poly_journal/ledger/` before the reveal.
3. **Scan:** `python -m poly scan --clarify`. It seals every price and prints the agenda (held markets first, then
   new candidates across lanes) without one number but the days left. The council's sheets are
   `poly_journal/research/<session>/markets.md`.
4. **The council, phase 1** (`prompts/poly_council.md`): the oath, questions, researchers, the censor, the lint,
   sealed estimates, the open floor, sealed finals, and `python -m poly forecast` for every agenda market.
5. **The reveal, phase 2** (`prompts/poly_council.md` "The reveal"): `reveal --live`, `past` (what earlier councils
   found on each market, into the phase 2 briefs), what the market knows, informed numbers, `size` for new markets and
   `review` for held ones, each with `--record`; `correct` records a fixed informed number without a ticket. In LIVE mode these
   write orders, not fills: one resting order per market at a time, good for 8 hours (`--hours`); withdraw one with
   `python -m poly cancel --ticket <id> --why ".."`. A ticket fills only when `sync` finds the wallet's trade.
6. **Decide:** `python -m poly clock stop` the moment the decisions are made; its "Think time" line goes into the
   decision. Write the decision block at the top of `poly_journal/ledger/decisions.md` and update
   `poly_journal/notes/theses.md` (no prices there: held markets, each with its plain-words `- Card:` story for the
   stats card, and the dated facts of watched ones). Then `python -m poly sketch --brief` and launch the painter in
   the background (`prompts/poly_council.md`, "The painter": hand-drawn SVG, never an image-generation model).
7. **Record:** `python -m poly status --sighted` (cash, positions, NAV), then commit and push to
   `claude/poly-journal` with the message `council <UTC time>: <n> markets, <n> bets` (commit messages never carry a
   price or a probability). If the push is rejected, `git pull --no-rebase origin claude/poly-journal`, keep both
   sides of any conflict (decisions newest first; JSONL files keep every row), push again. Then
   `python -m poly clock done`.
8. **The summary** (your reply; the coordinator relays it to João). Read on a phone in ten seconds: the verdict
   first, plain words, one line a row, empty rows left out:
   ```
   **<Verdict in under 10 words, e.g. "Two bets: THE ONE to the playoffs, a Hegseth No">**

   | | |
   |---|---|
   | Bets | <each: the market in plain words, side, shares @ price, $ (ours vs the market)>, or "None: <why>" |
   | Held | <each held market: HOLD / SELL / EXIT, ours vs the market now> |
   | Passed | <the closest call we did not take, and why> |
   | Account | PAPER|LIVE · cash $<x> · <n> positions · <k> orders resting · NAV $<y> (<±%> since the start) |
   | Record | <n> resolved · Brier ours <a> vs the market <b> · closing-line value <c> (or "too early") |
   | Council | <n> markets (<lanes>) · 5 seats, a researcher, a censor · think time <t> |
   | Sketch | coming by <HH:MM> UTC, or "none (<reason>)" |

   > <the sharpest thing said in the room today, and who said it>
   ```
9. **The painting**, as its own message after the summary: `python -m poly sketch --wait` (returns when the painter
   is done or at its deadline and files the drawing: the SVG under `poly_journal/sketches/`, the JPEG into the
   project files). Look at it first, faces up close (`python -m poly sketch --preview` shows every tagged face of the
   painter's drawing at 4x): fix a misdrawn face before posting. Post `**Sketch: "<TITLE>"**`, the caption and the
   GitHub SVG link, with the JPEG attached, or "No sketch this session: <reason>". Commit and push the SVG
   (`council <UTC time>: sketch`).
10. **The stats card**, as its own message right after the painting (João, 2026-12-04: "send a diagram like stats of
   our bets, pnl, open positions etc, in a clean simple way to see and understand immediately"):
   `python -m poly card` (marks the held markets, writes the PNG to `/mnt/project-files/poly-cards/` and a NAV row to
   `ledger/nav.jsonl`). Post `**Stats card: NAV $<y>, <up|down> <x>% since the start**` and one line, with the PNG
   attached. Look at it before posting. Commit and push the journal (`council <UTC time>: card`).
11. **Fix what broke** (João, 2026-12-04: "always improve the council, fix everything always ... slowly we will build
   a machine"): every slip the session found (a wall breach, a research miss, a tool that booked something wrong)
   becomes a fix on a `claude/` branch with a PR to main, merged once the smoke check is green, plus a lesson in
   `notes/lessons.md`. Name the fixes in one line in the thread.

## Rules that never bend

- Phase 1 never sees a price: not the chair, not a seat. A leak is reported in the decision, never hidden.
- Nothing here places an order. In live mode `size --record` writes a ticket; the executor on João's computer places
  it with a session key that cannot withdraw. Never ask for, print or store a key.
- Markets about Anthropic or Claude are never traded (the scan drops them).
- The caps, the quarter-Kelly fraction and the pause change only if João asks.

## Going live (once)

1. João sets up the executor on his computer and runs its self-test (`poly/EXECUTOR.md`). It must print PASS.
2. When he reports it, run on the journal branch: `python -m poly live --wallet <his wallet address>` (it reads the
   wallet's cash from a public Polygon node; `--start-cash <x>` if none answers), then commit and push. Only João's
   word starts this; a council never switches the mode by itself. `python -m poly paper` switches back.
3. From then on each council's `size`/`review --record` writes orders, the executor places them, and `sync` books
   the fills. `status --sighted` shows the wallet next to the ledger: a position the council never bought is João's
   (`[MANUAL]`, left alone); a resolved one says "claim it" until it is redeemed.

## João's decisions

- 2026-12-04 04:04 UTC: "Build it, live once it works": real orders at quarter-Kelly as soon as the executor and its
  session key work; paper councils until then. The legal risk of trading from Portugal is his to take.
- Councils run every day, weekends included, at 13:41 Lisbon, in their own project whose default environment is the
  keyless "AGI-Trading-Bot Polymarket" (full network). Never in the equity desk's environment: it holds a live key.
- The painter paints these councils too. The caps, the quarter-Kelly fraction and the pause change only if he asks.
