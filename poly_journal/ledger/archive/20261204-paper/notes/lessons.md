# Council lessons (blind-safe: no prices; read in phase 1, keep to the ~10 that still matter)

From the first council (2026-12-04, 05:01 UTC start, think time 105 min against a 60-minute hard stop) and the second
(2026-12-04, 13:42 UTC start, think time 65.5 min):

1. **Research is the clock.** Four researchers took 22 to 50 minutes against a 12-minute ask at the first council, 13
   to 17 at the second. Give each researcher at most two markets and six questions, and a hard line in its brief:
   "file what you have at minute 12, mark the rest open". Start sealed estimates on the markets whose cards are in
   while the rest runs. When the clock says CLOSE, one compressed floor round on the widest markets, with the sealed
   finals in the same reply, fits (the second council had its finals 47.5 minutes in).
2. **Ask for the last 48 hours on every market**, in phase 1, as its own question ("what changed since <date>?").
   The first council's blind room missed a planned December Starship flight; only the phase-2 check found it.
3. **`size` without `--record` first.** Record a ticket only after that market's phase-2 checks (what the market
   knows, the news since the cards). The first council recorded THE ONE before its check (the check found nothing
   new, so it held).
4. **Parallel censors overwrite each other**: they only have Write. Give each its own file (`cards_b.jsonl` with ids
   from 1001, `cards_c.jsonl` from 2001), merge them into `cards.jsonl` by script, then lint.
5. **Address seats and researchers by agent ID** (SendMessage): the Agent tool in project threads has no `name`.
   Keep the ID list in a private chair folder, not in the session scratchpad.
6. **A held market's book can move a lot between the reveal and sizing** (a live match, a news break). `size --live`
   re-quotes; say in the decision when the price it used differs from the reveal's. A match being played during the
   council makes every number pre-result: a small-edge SELL at the mid of a wide in-play book is not a trade to force.
7. **Paper maker fills book at the mid, on both sides**: a buy whose limit sits under the mid books at the mid (cost a
   little above shares times the limit), and a sell whose limit sits above the mid books at the mid (the second
   council's Mario sale booked a cent under its limit). A real resting order fills at its limit or not at all, so paper
   P&L reads slightly pessimistic. Report costs from `status --sighted`.
8. **Every seat gets its own scratch folder, and the chair's files never sit in the shared one.** At the second
   council the seats shared the session scratchpad: one seat read another's draft, a seat's priors sat there for half
   an hour, and the chair's sealed tallies for a minute. Name `/tmp/seat_<role>/` in every seat brief, keep the chair's
   tallies and agent IDs in a private folder, and keep PRIOR lines out of questions.md and the debate.
9. **Phase 2 starts from the last council's phase 2 ledger.** The second council's Starship researcher wrote that the
   Dec 10 date was "in no FAA document" and missed the FAA slide (NET Dec 16) and the Coast Guard reentry notice that
   the morning's ledger already had; the chair relayed it, and the room's informed number went 9 points too high (the
   8% cap saved the size). Before briefing a phase 2 researcher on a market a past council saw, read that ledger
   (`ledger/debates/`, `ledger/raw/`) and put its dated findings in the brief: "confirm, update, what changed since?".
10. **Look at every face up close before the painting is posted.** The second council's painter drew all eight heads
   as profiles with a second eye (nose and mouth on the outline, the ear mid-cheek) and João saw it at once; at 1-2x a
   face is a few dozen pixels and the preview never showed one large. Tag each head `class="face"`: the preview now
   puts every face on a 4x sheet, and the brief carries a one-view rule for side faces. Paintings stay hand-drawn SVG,
   never an image model (João).
