# The Polymarket council: design, evidence and open questions

Every rule of the council, why it exists, and the evidence for it, or a plain note that it is a prior waiting for
data. The session steps are in [`MANUAL.md`](MANUAL.md), the meeting in
[`prompts/poly_council.md`](../prompts/poly_council.md), João's own rules in [`RULES.md`](RULES.md), every number in
[`config.py`](config.py). The studies cited below were removed from `main` in the 2026-12-31 clean-up and live in git history at commit
`10e5ad3`: `git checkout 10e5ad3 -- experiments/` brings any of them back.

**Status, honestly.** Live with real money since 2026-12-04 (restarted from $100 in a new wallet on 2026-12-08).
Nothing about the council's edge is proven yet: from the restart to João's stop on Dec 14 the account went from
$100.00 to about $102 with 16 bets held, which is noise at this size. The win condition (section 6) counts from the
restart. Paused since 2026-12-14 ("STOP EVERYTHING"); only João resumes it.

## 1. The bet in one paragraph

Prediction-market prices are good forecasts, but not perfect: favourites win a little more often than their price
says (the long-shot bias, section 7), and facts the crowd has not priced yet can bend a price for days. A script
sifts the big markets down to the crowd's favourites priced 75-95c and due within a month. Tables of three AI
forecasters estimate each one **without ever seeing its price** (so they cannot anchor on the crowd), from fresh
research and the council's memory of the market, and argue it out among themselves. Where the council rates the
favourite higher still, by more than the costs, and that survives a sighted check ("what does the market know that
we don't?"), we buy it, our number shrunk halfway toward the market's, with a stake that wins 1% of NAV if right.
Many small, independent bets; most of the money deployed; strict caps. Whether the council beats the crowd is the
experiment, scored from day one.

## 2. The pipeline

```
THE FUNNEL (script, sealed)     every open market with $10k+ traded in 7 days (Gamma, read 8 pages at a time:
                                ~1.5 s), then kept topics, the favourite at 75-95c, due in 1-30 days, a book we can
                                trade. The agenda: held markets due for review, then up to 50 survivors, the soonest
                                due first. Each tagged NEW or KNOWN (a fresh memory). The chair reads counts only.
RESEARCH (blind output)         one researcher per 5 markets, all at once. NEW: the five questions. KNOWN: what
                                changed since the memory's date, half the searches. Fact lines, dated and sourced.
THE LINT (script)               every line with odds, a betting line, a prediction site or the market's own sealed
                                price is dropped. The rest are the clean facts.
THE TABLES (blind, free)        ten markets a table, three members (Historian, Reporter, Skeptic). Round 1 alone:
                                the median is the council's first number, on record. Then the talk: the transcript,
                                the questions answered, rounds 2-3 on the markets the table is split on. The final
                                median is the council's number.
THE TRADES (sighted, one by one) shortlist -> per market: past + memory, a phase 2 researcher, the table again
                                (facts only, never the price), size --record, push.
MEMORY                          poly remember: each market's facts and the tables' reasons, for every later council.
EVENT (any hour)                the watcher wakes one table on a held market that moved: HOLD or EXIT.
```

Depth goes where the money goes: the funnel is free and exhaustive, the blind pass broad and even, phase 2 deep and
narrow (only markets whose number clears the bar against the live price get a sighted researcher and the table's
second look). A market earns more depth by surviving the cheaper stage before it.

## 3. The council's design, and why (the 2026-12-31 rework)

João, 2026-12-31: "I want it to be efficient, dynamic, free. And the council should be free itself. It should be
free to talk however they want, the free dynamics ... when we need to analyze some markets, like you remember the
things". What changed from the council of Dec 7-14, and why:

| Change | Why | Evidence / status |
|---|---|---|
| **The fetch reads Gamma 8 pages at a time**, and the per-market reads (clarifications, each event's outcomes) in parallel too | The funnel is a script; its only cost was waiting on one request after another | Dec 31: 8.0 s one page at a time for 700 markets, 1.6 s in parallel, same markets |
| **A memory per market** (`poly_journal/memory/<id>.md`): dated facts, the tables' numbers and reasons, the questions asked | Until now a market forecast on Monday was researched from zero on Wednesday (the old notes held only held and watched markets), and the most common miss was a fact an earlier council already had (Dec 4: an FAA slide the morning's ledger had; Dec 8: three of ten trades missed the latest case) | A KNOWN market is researched for what changed since, at half the searches; the table reads the memory. Every line passes the odds check on the way in, and `status` checks the folder for prices like the notes |
| **No censor agents**: researchers write fact lines in a fixed format and a script drops any line that carries odds or the price | Ten censors took 10-39 minutes of every blind pass (Dec 8: one wrote nothing for 33 minutes, one hit the output limit) to turn notes into cards; the lint was always the real gate | The lint's patterns are the ones that guarded the cards (venues, odds words, betting lines, a % next to a chance word, the market's own sealed price in any form). A slip costs one fact line, never the wall |
| **Tables of three that talk** (Historian: outside view; Reporter: inside view; Skeptic: the rules and the other side) instead of five fixed seats that never spoke | The five seats' errors were never independent (one model family), so their median bought less than five draws would; and they could not catch each other's misses, which phase 2 then found one by one. A table that talks catches a member's missed fact or misread rule before the reveal | Round 1 is alone and its median is kept on record (`q_first`) beside the table's final number (`q_blind`), so the scorecard measures whether the talk helps (Brier of each) instead of assuming it |
| **Free talk** | João's word. Members address each other by name, ask, challenge, concede, and may argue any market, not only the ones the chair names; the chair only says which markets need settling (10+ points apart, a question asked, a rules flag) | Herding is the risk: the first numbers are sealed before anyone talks, a member is told never to fold to a louder voice, and members still 20+ apart halve the stake |
| **Questions answered before the talk** | A member who lacks a fact asks (`Q <id>:`); one researcher answers the table's questions while round 1 goes on record | Dec 11-13: question rounds by hand took ~25 minutes; now `poly table` writes the brief |
| **The clock**: the blind pass by 60 minutes (was 75), the hard stop at 150 (was 180) | Fewer agents, less waiting | A prior; `clock stop` prints every stage's length |

Kept, because they still serve their reason: the blind wall (the council's number is on record before anyone sees
a price), the five standard questions, the lane playbooks, the oath, the sighted phase 2 one market at a time, and
every money rule.

## 4. The funnel and the agenda

| Rule | Why | Evidence / status |
|---|---|---|
| $10,000+ traded in 7 days (`FUNNEL_VOL7`); if Gamma's ~2,000 offset cap comes first, a second read of the markets due within 30 days | "Order them by liquidity ... all the big markets" (João, 2026-12-07). A busy market has a book we can trade and a price worth disagreeing with | Dec 7: 1,502 of 107,514 open markets |
| Kept topics only, never weather, our maker recused | João's rules (RULES.md) | Dec 7: 603 of 1,300 kept |
| The favourite priced 75-95c; due in 1-30 days (the scheduled end, or the date the question names when that comes first) | Only that side can be bought (section 5); a question's own date is when it resolves in fact | Of 2,072 resolved "by <date>" markets that resolved No, 94% did not close a week or more before their end |
| A book 6 points wide or less, written rules | A wider book is not a price | |
| The agenda: held markets due for review, then up to 50 survivors, the soonest due first, at most 2 of one event | João: "start from the closest to end markets"; one event's outcomes share one story | |
| A held market joins only when due: moved 5 points, not priced for 3 days, ending within 3 days, a catalyst, or a date its thesis names | At 40 positions, re-estimating every one daily would fill the agenda; the watcher covers big moves in between | Priors |
| The cash gate: under $5 free, the held reviews only | No bet can be bought below ~$4 | Dec 5-7: three councils researched 50 markets each with no cash to buy one |

The final week (João: "focus on like 1 week or less") is read first by the soonest-first order, but is not a filter:
on Dec 7 only 2 of 88 survivors were due within 7 days, and The House found buying there earned nothing.

## 5. The sizing math (`book.py`), exactly

1. **Blend** our number with the market's, in log-odds: `logit(q) = w·logit(q_informed) + (1−w)·logit(mid)`,
   `w = 0.5`. The side is YES if `q > mid`, else NO (the NO book is the mirror: NO bid = 1 − YES ask).
   **The band** (João, 2026-12-07: "first it has to be between 75 and 95, and our prediction must be even bigger"):
   the side's mid must sit at **75-95c** (`SIDE_PRICE_BAND`), or nothing is bought, an add to a held bet included.
   The side is the one our blend rates above its price, so it is always the favourite, and the bar (3) then asks our
   blend to beat the price by 4 points after costs: at 80c the council must say about 88%, at 90c about 96.5%, and
   past 92c about 98%. **The days:** the market must be due within **30 days** (`DAYS_BAND`, `scan.due`). Each live
   buy ticket carries the side's mid when decided (`mid`), our number (`q`) and the due date (`due`), and the executor
   on João's server refuses a buy outside the band, under 75% or past the limit too, the last line (a ticket written
   before 2026-12-06 has none of them).
2. **Price and cost.** At the ask (taker): price = ask, fee = rate·(p(1−p))^exp (Polymarket's taker fee by category),
   basis = ask + fee. As a resting bid (maker): price one tick inside the spread, fee 0, basis = max(price, mid): a
   maker gets no credit for the spread, because its fills come when the price moves against it. A catalyst trade
   (bought for a move around a dated event, sold before resolution) also pays its way out: half the spread plus the
   taker fee.
3. **The bar.** Net edge = q − basis (− the exit cost) must be at least **4 points**, and the gap to the mid at
   least **twice** the cost of getting in (and out).
4. **The order.** Buy at the ask when the edge there clears the bar (João, 2026-12-04: "stop waiting for things to
   fill"); otherwise rest a bid inside the spread for 8 hours if that clears it; otherwise pass. One order per
   market at a time.
5. **The stake** (João, 2026-12-07: "the allocation should be like relative to the odd on the market, so that the
   profit, it's always like similar"): what wins **1% of NAV** if the side wins (`TO_WIN`): a share bought at
   `basis` wins `1 − basis`, so the stake is `0.01 · NAV · basis / (1 − basis)`: 3% of NAV at 75c, 5.7% at 85c,
   7.3% at 88c, 9% at 90c (where the 8% market cap binds). Never more than **a quarter** of full Kelly
   (f* = net / (1 − basis)), which past the 4-point bar it always sits under; halved when the seats were more than
   20 points apart.
6. **The caps** (the smallest binds): 8% of NAV in one market; 20% in one group (an event, or a topic the chair names
   with `--group`); 25% in catalyst trades; 100% deployed; 40 positions; the cash the wallet actually holds, less
   resting orders; the server's 24-hour buying limit ($150 since 22:57 UTC), its single-order limit ($15) and its
   open-order slots (10; a resting bid may not take the last one).
7. **The minimum order** (Polymarket's minimum shares): rounded up to it only if that stays within half-Kelly and
   the caps; otherwise pass.
8. **Held positions** (`review`): HOLD to the end while the market sits under our number, at it, or over it by
   less than `SELL_GAP` (4 points); the market `SELL_GAP` or more over our number: EXIT (at the bid in a book 3
   points or tighter, else a tick inside). João, 2026-12-08, asked whether a bet should be sold once the market
   catches up with our number; until then a review rested a sale at our number once the edge fell under 4 points.
   In the history check (`experiments/the_house/edge_gone.py`, at commit `10e5ad3`) favourites like ours that rose 3 points then won
   97.6% while priced 93.7c (holding paid +3.9c a share, 95% +2.3 to +5.4, in both halves), and selling where our
   number would sit ended at $135-332 from $100 against $355 for holding: the long-shot bias does not stop at our
   number, and our number is half the market's. The council's own numbers can't be replayed, so the scorecard
   judges the gap live.
   João's server places no order over 98c (`price_max`): an EXIT over it is limited at 98c, where it fills at the
   bids above. **Selling 98c+ bets to fund a new one** (`size`):
   when a bet that clears the bar is cut by cash (or the deployed cap) by $1 or more, the held bets bidding 98c+ are
   sold for it, the highest bid first, whole, before it is bought; otherwise they ride to the end.

| Number | Why | Evidence / status |
|---|---|---|
| `w = 0.5` | A forecaster that has not yet beaten the market should not get full weight against it; half is the neutral prior | **A prior.** The blend test (outcomes regressed on both log-odds) refits it after 50 resolved forecasts |
| The band: the side priced 75-95c, our blend higher still | João, 2026-12-07: "imagine the market is 80-20, but we think the real odds are 90-10. So we go to the one that is 80". It replaced the 2026-12-06 floor on our own number (75%+), which still let the council buy a side priced at 40c when it rated it 93%. Long shots are where the crowd is most wrong in our disfavour (section 4), and where a model's overconfidence costs most | **Our own numbers cannot be backtested** (the models know how past markets ended), so the history check uses the crowd's price as our number: on 1,870 council-like markets (2022 to Oct 2026, both sides, three draws of the decision day), sides at 75c+ made +2.3 to +2.8c per $1 after costs and won 2.6-3.8 points more often than their price; sides under 75c lost 19-22c per $1; 60-75c lost 2-5c. That is the ground a forecaster with no skill stands on; the council's skill must come on top. Live, Dec 4-7: the bets on sides our blend rated 75%+ had closing-line value of +3 to +15 points, those under 60% -3.5 (small samples) |
| The stake: to win 1% of NAV, at most quarter-Kelly | João's rule: every win pays about the same, so a dear favourite gets more money and a cheap one less. Kelly on an uncertain edge overbets; the quarter-Kelly cap keeps a thin edge small | On The House's own bets (tier 1-2 favourites priced 80-95c when decided, 8-30 days out, 2024-2026), every scheme spending the same on average: stakes to win the same ended at $320 from $100, flat stakes at $322, with a smaller worst drop (-14% against -19%). The cost: one loss at 88c takes 7.3 wins to repay, so the bar and the caps carry the risk |
| 4-point bar, 2x costs | Model error is at least a few points; a smaller edge is noise | A prior |
| 8% a market, 20% a group, 25% catalysts | No single resolution or piece of news can sink the account | Backtest (crowd-rule study, June 2026): one piece of news hit three Iran bets bought together |
| Sell 98c+ bets only to fund a new bet (`RECYCLE_AT`) | João, 2026-12-08: "sell automatically when it gets to 98c ... it frees money for other bets"; then, shown the test, he picked "Sell 98c+ only to fund a new bet". A 98c favourite still wins more often than 98% (the long-shot bias, section 4), so a sale pays only when the money goes straight into a bet with an edge; most days the council stops for want of edge, not of cash (Dec 8: $57, then $35 left) | Backtest (`experiments/the_house/sell98.py` at `10e5ad3`, The House's 80-95c favourite bets, 2023-2026, from $100): selling 98c+ only to fund a bet $355 (-17% worst drop), holding to the end $336, selling every bet at 98c $290, adding a sale of every bet at 99c $313 (worse before and after Aug 2025); with The House's 97c+ sleeve $640 / $538 / $538 / $581. Selling at 98c rather than 99c (PR 66's line): +$3 / +$26 |
| 100% deployed, 40 positions | João (2026-12-04): "until the entire wallet is used up in positions", and "I'm not saying it should have 50 things open". A bet is 3-8% of NAV, so 12-33 bets fill the wallet; 40 is a ceiling | Derived |
| Pause at NAV −30% | The experiment stops for João's judgement before it can lose most of the money | His switch; only he lifts it. Checked at the reveal and before every `size` (until 2026-12-05 only by the end-of-council status, after the trades), on the wallet's NAV; a wallet read showing under half the ledger's positions is treated as a data hiccup and the ledger's marks are used |


## 6. Scoring and the win condition (`score.py`)

- Forecasts and money are scored apart: Brier and log loss for the first, table, informed and blended numbers and
  the market's own price; by lane, by member, and by way in (held, funnel, known).
- **The blend test:** outcomes regressed on our log-odds and the market's. A positive weight on ours with a small p
  means our number carries information the price lacks. This is the real test, and it refits `w`.
- **Closing-line value:** did the price move toward our side after we bought?
- **The dumb baseline:** No on every long shot the scans saw, $2 each, held to the end.
- **By how sure we were:** every resolved forecast and every bet by the band of our number.
- **Win condition** (set before the first council): after 8 weeks and 100 resolved forecasts, P&L after fees
  positive and above the baseline, closing-line value more than 2 standard errors above zero, and the blend test
  giving our number weight with p < 0.1.

## 7. What the evidence says about the crowd (our own studies, 2022-2026 fills; at `10e5ad3`)

| Study | Finding | Use in the council |
|---|---|---|
| Fade or ride (`experiments/fade_vs_ride/`, 14,469 markets) | Favourites win slightly more often than their price: 80-90c +1.9 points, 90-95c +1.8. Fading the favourite loses 14-31c per $1 | The crowd is a strong prior; long shots against it start deep underwater |
| The crowd rule (`experiments/nothing_ever_happens/`) | Backing the crowd's 80-99c favourite on "will X happen by <date>" markets, 8-90 days out: +3.3c per $1 | The price band |
| The House (`experiments/the_house/`) | The favourite stack as one plain rule, bought 8-30 days out: $100 -> $614 (worst drop -18%); the final week earned nothing | The month limit; the soonest-first order |
| The long-shot bias in the tails (`experiments/elegant_edge/`) | Odds ~12-20% too timid in the tails: 90-98c favourites +2.2 to +2.7 points over their price in all three samples; 50-90c about fair | The theory under the band, the 98c recycling and holding to the end |
| Strategy lab and hunt (`strategy_lab/`, `experiments/strategy_hunt/`) | 202 pre-registered variants found nothing tradable; nothing beat the crowd rule per bet | No mechanical rule replaces judgement; the council must earn its edge |
| The side floor (`experiments/side_floor/`) | After costs, 75c+ sides +2.3 to +2.8c per $1, under 75c -19 to -22c | The 75c floor of the band |

## 8. Known risks, with the guard and what is left

1. **Shared-model bias.** Every member is the same model family: a lean they share looks like edge, and the talk
   can amplify it. *Guards:* a script picks the markets (no winner's curse from a pick for disagreement); round 1 is
   sealed before the talk; three lenses; the sighted phase 2; the blend halves every gap. *Measured:* `q_first` vs
   the table's number vs informed, by Brier; the blend test.
2. **The dear favourite's loss.** One loss at 88c takes 7.3 wins to repay, and favourites lose in clusters when one
   piece of news moves several. *Guards:* the 4-point bar, the 8% market and 20% group caps, `--group` for linked
   bets, quarter-Kelly.
3. **The wall leaks.** A fact line can carry the crowd's view in words ("widely expected"). *Guards:* the
   researcher's rules, the lint's phrase lists and sealed-price search, the memory re-check. *Left:* paraphrase.
4. **Selection on price.** Every new market has a favourite at 75-95c; a member could guess the range. *Guard:* no
   member hears of the funnel or the band.
5. **Anchoring in phase 2.** The sighted researcher's framing can carry the crowd's view into the facts. *Guards:*
   prices and crowd references out of the ask; the facts whole; "no new fact, no change".
6. **Resolution risk.** *Guard:* the Skeptic prices the gap between "it happens" and "it resolves Yes" and flags
   UNTRADEABLE markets.
7. **Operations.** The server (AWS Free plan ends ~2027-06-04; the session key ends 2027-06-05), the 3-hour ticket
   age, unclaimed wins. *Guards:* `status --sighted` checks every order against the public book; sizing reads the
   wallet.
8. **Sample size.** At ~$100, luck dominates for weeks. *Guard:* the win condition waits for 100 resolved forecasts.

## 9. Open questions

| Question | What would settle it |
|---|---|
| Does the talk help or herd? | 50 resolved forecasts: Brier of `q_first` against the table's number |
| Refit `w` (more or less trust in our number)? | 50 resolved: the blend test |
| A lower bar for dear favourites (past 92c the 4-point bar needs the council at 98%+)? | João's call, once our 90%+ numbers prove calibrated |
| 100 markets a day? | A blind pass that fits in 45 minutes at 50 |
| His 99c resting sell (RULES.md)? | His go |
