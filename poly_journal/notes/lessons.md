# Council lessons (blind-safe: no prices; read in phase 1, keep to the ~10 that still matter)

From the first council (2026-12-04, 05:01 UTC start, think time 105 min against a 60-minute hard stop):

1. **Research is the clock.** Four researchers took 22 to 50 minutes against a 12-minute ask, and the council ran 45
   minutes past the hard stop. Give each researcher at most two markets and six questions, and a hard line in its
   brief: "file what you have at minute 12, mark the rest open". Start sealed estimates on the markets whose cards
   are in while the rest of the research runs.
2. **Ask for the last 48 hours on every market**, in phase 1, as its own question ("what changed since <date>?").
   The first council's blind room missed a planned December Starship flight; only the phase-2 check found it.
3. **`size` without `--record` first.** Record a ticket only after that market's phase-2 checks (what the market
   knows, the news since the cards). The first council recorded THE ONE before its check (the check found nothing
   new, so it held).
4. **Parallel censors overwrite each other**: they only have Write. Give each its own file (`cards_b.jsonl` with ids
   from 1001, `cards_c.jsonl` from 2001), merge them into `cards.jsonl` by script, then lint.
5. **Address seats and researchers by agent ID** (SendMessage): the Agent tool in project threads has no `name`.
   Keep the ID list in the scratchpad.
6. **A held market's book can move a lot between the reveal and sizing** (a live match, a news break). `size --live`
   re-quotes; say in the decision when the price it used differs from the reveal's.
7. **Paper maker fills book at the mid** when it sits above our limit, so a position's cost is a little above shares
   times the limit. Report costs from `status --sighted`.
