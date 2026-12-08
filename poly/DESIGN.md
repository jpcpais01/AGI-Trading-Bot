# The Polymarket council: design, evidence and open questions

Written 2026-12-04 for João's review, with independent models, of every rule in the council, and reworked on
2026-12-07 (section 7, the last entry: a scripted funnel replaced the scouts and the queues, a price band replaced
the floor, stakes are sized by the price, a month at most). It describes the code on `main` and supersedes the
original design page (https://claude.ai/artifact/HTSezkDj5G186S8S3eWGiE) where they differ. Each rule gives its
number, why it exists, and the evidence for it, or says plainly that it is a prior waiting for data. The session
steps are in [`MANUAL.md`](MANUAL.md), the meeting in [`prompts/poly_council.md`](../prompts/poly_council.md), every
number in [`config.py`](config.py).

**Status, honestly:** the council has traded real money since 2026-12-04 19:08 UTC (~$100). Nothing about its edge
is proven yet. In its first three days its resolved forecasts scored worse than the market's own prices (8 resolved:
Brier 0.190 against the price's 0.166), its 20 trades' closing-line value was -4.6 points a share (t -1.2), and 12
of them ($44 of $99) were sides it rated under 60%: the rework answers that. On João's word (2026-12-07: "completly
erase the history of the councils ... start from 100$ from scratch"), `poly restart` archives the history and starts
over in a new wallet (MANUAL.md, "Restarting"); the win condition then counts from the restart. Earlier periods are
archived and never read, by design (old talk must not anchor new decisions).

## 1. The bet in one paragraph

Prediction-market prices are good forecasts, but not perfect: favourites win a little more often than their price
says (the long-shot bias, section 4), and facts the crowd has not priced yet can bend a price for days. A script sifts
the big markets down to the crowd's favourites priced 75-95c and due within a month (the funnel). A council of five
AI forecasters, each with a different method, then estimates each one's probability **without ever seeing its
price** (so it cannot anchor on the crowd), from fresh research. Where the council rates the favourite higher still,
by more than the costs, and that survives a sighted check ("what does the market know that we don't?"), we buy it,
our number shrunk halfway toward the market's, with a stake that wins 1% of NAV if it is right (never more than
quarter-Kelly), the markets due soonest first (João, 2026-12-06 and 2026-12-07). Many small, independent bets; most of
the money deployed; strict caps. Whether the council actually beats the crowd is the experiment, and it is scored
from day one.

## 2. The pipeline

```
Stage 1, THE FUNNEL (scripted, sealed) poly scan: every open market with $10,000+ traded in 7 days (~1,300 of
                                       ~107,500 open), then kept topics, the favourite priced 75-95c, due in
                                       1-30 days, a book we can trade (Dec 7: 88 passed). The agenda: held
                                       markets due for review, then up to 50 survivors, the soonest due first.
                                       The chair reads counts only.
Stage 2, FORECAST BLIND (phase 1)      10 researchers x 5 markets -> raw notes (sealed) -> 10 censors -> fact cards
                                       -> poly lint -> clean cards. 5 seats x 5 batches of 10 -> sealed estimates.
                                       poly forecast --collect: the median of the seats is the blind number.
Stage 3, TRADE ONE BY ONE (phase 2)    poly shortlist --live: what is worth buying now (sides priced 75-95c that
                                       we rate higher still), the soonest due first. Held reviews first, then
                                       market by market: past findings, a sighted researcher (poly p2brief),
                                       the seats' informed numbers (facts, never the price), poly size --record,
                                       push. Until money, caps or edge run out, or the clock (blind pass by
                                       75 min, hard stop 180).
EVENT council (any hour)               the move watcher wakes 3 seats on one held market: HOLD, SELL or EXIT.
```

**Depth goes where the money goes.** The funnel is free and exhaustive (every big market, by rules a script checks,
in under a minute); the blind pass is broad and even (up to 50 markets, about 4 searches each, the five standard
questions, five seats); phase 2 is deep and narrow (only the markets whose blind number clears the bar against the
live price get a free, sighted researcher, the seats again, and the chair's full attention). A market earns more
depth by surviving the cheaper stage before it.

Orders are tickets in the journal (`claude/poly-journal`). Nothing in the cloud holds a key: the executor on João's
AWS server (Stockholm) places each pushed ticket within a minute with a session key that cannot withdraw, under its
own limits, and refuses tickets older than 3 hours. `poly sync` books fills from the wallet's public trades.

## 3. Every rule, why, and the evidence

### 3.1 The funnel (`scan.screen`, `scan.fetch_markets`)

João, 2026-12-07: "first non-AI bot, like just a scrapper, like gets the current markets ... order them by liquidity.
We remove all markets that are strange things ... filter for the ones that have probability, like the odds between 75
and 95 cents ... at most 1 month away". The stages run in his order; `poly scan` prints how many markets each keeps.
The Dec 7 counts are from a live run at 20:10 UTC.

| Rule | Why | Evidence / status |
|---|---|---|
| Read every open market with $10,000+ traded in the last 7 days (`FUNNEL_VOL7`): Gamma's list sorted by 7-day volume, read until a page ends under the line; if Gamma's paging limit comes first, a second pass reads the markets due within 30 days | "Order them by liquidity ... all the big markets". A busy market has a book we can trade and a price worth disagreeing with | Dec 7: 1,502 of the 107,514 open markets had $10,000+ that week; the read took 16 seconds. Before, the fetch read only markets scheduled to end inside the day band, so one whose question names a date inside it but whose scheduled end lies further out was never seen |
| Kept topics: politics, geopolitics, tech, culture, science (disease counts), company and finance events. Never sports, esports, crypto, "will X say Y" mentions, counts of posts or searches (`COUNTS_SKIP`), a market on another market's odds or price | "We remove all markets that are strange things like weather predictions or Bitcoin markets or like number of tweets ... the only thing that we should keep are like technology, society, politics". Research can find the facts these turn on; a count of posts is one person's whim, crypto follows a price, sports books are efficient | His call. Dec 7: 603 of 1,300 kept (196 crypto, 264 that follow a market's price, 137 sports, 45 counts of posts or searches, 10 esports) |
| Never a weather market (`scan.weather`: temperature, rain, snow, storms, heat or cold, climate records), held or new. `size` and the executor on João's server refuse to buy one; a held one rides to its settlement: no review, no MOVE alert | João, 2026-12-06: "from now on dont trade weather markets" | His call. Polymarket's weather fee category also holds disease counts (measles, a pandemic): those are not weather and stay in, as the science lane |
| Markets about Anthropic or Claude are never traded, nor any outcome of an event that lists them | We cannot be neutral about our own maker, nor about the field it competes in | A rule, not a number. Dec 7: 36 recused |
| The favourite priced 75-95c (`SIDE_PRICE_BAND`), at the scan's price | Only that side can be bought (3.6), so a market without one cannot be traded whatever the council says | Dec 7: 198 of 556 |
| Due in 1-30 days (`DAYS_BAND`). Due = the scheduled end, or the latest date still ahead that the question names, when that comes first ("by December 31", "in 2026", "before 2027": `scan.due`) | "At most 1 month away" (it was 45 days, and 60 before that). "Some markets don't really end that close to when the resolution will probably happen": a question's own date is when it resolves in fact | Dec 7: 90 of 198. Of 2,072 resolved "by <date>" markets in kept topics that resolved No, 94% did not close a week or more before their scheduled end, so the end date is honest for the favourites we buy (a Yes favourite that happens early only frees the money sooner). Of the 111 favourites scheduled past 30 days, 3 named a date inside it ("Next Israeli government formed by December 31, 2026?" was scheduled for July). A question's date is read as the end of that day in UTC: a few hours before a deadline in US time, which moves no market across the line |
| A book we can trade: spread at most 6 points, binary, order book on, written rules (40+ characters) | A wider book is not a price: a blend toward its mid is noise, and a fill is adverse; no rules means the Rules lawyer cannot work | Dec 7: 88 of 90. `MAX_SPREAD_MAKE` is a prior |

**The week João wanted to focus on** ("we should focus on like 1 week or less to end"): the order is the soonest due
first, everywhere, so the final week is read first, but it is not a filter. Two reasons. Only 2 of the 88 markets
through the funnel on Dec 7 were due in the next 7 days (10 in 8-14 days, 76 in 15-30, 75 of them on Dec 31, New York
time): in its last week a market has mostly settled outside 75-95c. And The House's backtest (PR 86) found that buying
in the final week earned nothing on its pre-registered test, while 8-30 days out made the money; an older check
(`experiments/side_floor/`) found 75c+ favourites in their last 1-7 days paid about 4c per $1. The two disagree, so
the soonest-first order keeps the week in without betting the design on it.

### 3.2 No smaller council in front, no scouts

| Rule | Why | Evidence / status |
|---|---|---|
| No triage pass: every market through the funnel can reach the full council | 88 passed on Dec 7 and new ones arrive a few a day (7 of the 88 were listed that week), in a wave as each month's end comes inside 30 days; at 50 a day the council reads them all every two days. A cheaper first look would save little and drop markets on a glance | Counted, not assumed: `poly scan` prints the funnel every day |
| No scouts (until 2026-12-07 five agents read every eligible market with its price and picked the ones to research) | A pick for disagreement with the crowd is a pick for the winner's curse (section 5); their picks could not be checked apart from their reasons; they took about 15 minutes of every council; and a market the price band excludes cannot be bought, however good the pick | The scorecard's way-in record had one resolved scout pick when they were dropped |

### 3.3 The agenda (`scan.pick`)

Order: the held markets **due** for review → the funnel's survivors, the soonest due first (by whole days) and the
busiest first within a day, at most 2 of one event, up to 50. A market a council forecast in the last 3 days that has
moved less than 5 points since waits behind the fresh ones (`settled`), so the funnel is read whole before any market
is read twice. The agenda runs soonest due first, so the first researchers and seat batches take the markets due
first (João: "when analyzing start from the closest to end markets").

| Rule | Why | Evidence / status |
|---|---|---|
| 50 a day (100 once the blind pass fits in an hour) | João (2026-12-04): "8 is too few ... It needs to be literally like 50. But it can't lose focus on each one" | Batches of 10 per seat keep each seat's focus; five-market research briefs |
| **The cash gate**: with less than $5 free to spend (the wallet's pUSD less its resting orders, within the server's 24-hour limit), the agenda is the held markets due for review only; `--ignore-cash` overrides it | No bet can be bought below $3.75-4.75 (5 shares at 75-95c): research on markets we cannot buy is wasted | Dec 5-7: three councils researched 50 new markets each with too little cash to buy one |
| A held market joins only when due: moved 5 points since a council priced it, not priced for 3 days (UTC dates: the third daily council after), ending within 3 days, a catalyst, missing from the scan, or a date its thesis names as the next one that matters (`- Next date:` in notes/theses.md) falls today or tomorrow ("dated") | At 40 positions, re-estimating every one daily would fill the agenda; the move watcher covers big moves in between. A dated catalyst is when the facts change, before the price may have moved | `REVIEW_*` numbers are priors. Dec 6: Eisenkot's mandate ran out that day and the AI-chip law's defense-bill text was due, both named in their theses, and neither held bet was due by the price rules. Dec 8: counted in hours, a bet priced by the 13:42 council came due three days later only if that day's scan ran after 13:42:00 |
| At most 2 per event | One event's outcomes share one story: the 20% group cap binds anyway | Dec 7: 9 third markets of an event left out |
| Each forecast records its way in (held, funnel, settled) | `poly score` prints the Brier of each against the market's | |

A market the council recused itself from (`config.RECUSED_IDS`) never reaches the agenda again, nor does any outcome
of an event whose field lists our maker (`scan.maker_events`; the scan also reads each agenda event's own outcome list
and picks again without such a field: Dec 6, two "best AI model" markets took ten seats' work they could never trade).

### 3.4 Stage 2: research, the wall, the seats

| Rule | Why | Evidence / status |
|---|---|---|
| 5 standard questions per market: today's dated facts, what is scheduled before the deadline, the base rate with named cases, the rules and the resolution source now, the strongest evidence against the obvious answer; plus the lane's playbook | Uniform depth across 50 markets; the base rate and the other side are the questions forecasters skip | Dec 4: a researcher missed an FAA slide the morning's ledger had, and the room went 9 points too high; `poly past` now feeds earlier findings forward |
| Researchers search the open web (odds included) and write raw notes into the sealed ledger | Odds pages hold facts too; the censor removes the odds | |
| The censor turns raw notes into fact cards with a source and a date; `poly lint` quarantines any card with a venue name, odds vocabulary, a betting line, a "% chance", or the market's own sealed price in any form (37%, 37¢, 0.37) | The wall: the seats must not see anybody's probability, or the blind number is just the crowd's | `poly/wall.py`; the lint reports kinds, never text, so running it leaks nothing. Residual risk: paraphrased crowd sentiment ("widely expected") is linted as a phrase list, not understood |
| Five seats, each a method: Actuary (base rates, hazard rates), Beat reporter (domain facts), Rules lawyer (resolution wording), Short-seller (red team), Quant (models, linked-market sums, our calibration record) | Diverse methods make errors less correlated, so the median beats each seat | The seats are scored apart (`score`); weights per seat are a later upgrade once each has 50+ resolved |
| Each seat writes privately (`/tmp/seat_<role>/<s>/b<k>/`, one folder per seat instance), no floor in the wide pass | Independence: a median of independent estimates cancels errors; a debate before the numbers herds them | Dec 4: seats sharing a scratchpad read each other's drafts; private folders since. Dec 5: the five batches of one role shared a folder (oath overwritten, other batches' models in view, not opened); one folder per batch since |
| Briefs ask for a number and one line of evidence, never for thinking written out | The API's safeguards stop an agent asked to write out its internal reasoning (`[reasoning_extraction]`), and the flag stays on that conversation | Dec 5: 4 of 25 seats cut off when the brief asked them to work each market through in writing; reworded, a test fails on those phrases, a flagged seat is replaced by a fresh one |
| The oath (the bias I could bring, how I guard against it, "identity, ideology, fandom and a good story are not evidence") | LLM seats carry training-time leans; naming them is the cheapest guard | A prior |
| The blind number is the median of at least 3 seats; seats more than 20 points apart halve the stake | The median resists one wild seat; a split room is less sure than its median | `WIDE_SPREAD` is a prior |

### 3.5 Stage 3: the reveal and the trades

| Rule | Why | Evidence / status |
|---|---|---|
| Nothing is revealed until `forecast --collect` has recorded every agenda market's blind number | The record of blind numbers is what the scorecard tests; a price seen first would contaminate it | Enforced by the chair's procedure; a leak is flagged `LEAKED` in the decision |
| `shortlist` lists the trades soonest due first (by whole days left), the best expected return per day the money is locked first within a day | João, 2026-12-06: "when analyzing start from the closest to end markets, and if we find edge there, we take position there". The money goes to the quickest edges and comes back soonest, ready for the next council | His call |
| Near misses (ours 8+ points from the market, no trade at the blind number) never include a wide book, a market due past 30 days or a side priced outside 75-95c | A near miss is one a phase 2 fact could still turn into a trade; the blend's pull toward the market can be overcome, a price outside the band cannot | |
| Per market, in order: `past` (earlier councils' findings), a sighted researcher ("why does the market sit at X while we sit at Y?"), the five seats' informed numbers, `size --record`, push | The market knows things; the sighted step catches what the blind pass missed, before money moves | Informed numbers are scored apart from blind ones (`score`: blind, informed, blend, market), so whether this step helps is measured |
| The sighted researcher's brief comes from `poly p2brief`: the blind numbers and reasons, the shortlist's price with its time, the files to read first, the sites that already refused, and a hard 8 minutes | A fixed brief keeps the box and stops retries; the timestamp stops a moved book being read as a swapped side | Dec 5: researchers ran 21-36 minutes against 8, mostly retrying sites that refuse (PR 73) |
| The seats' informed ask carries the researcher's facts and rules point **whole**, with every price, odd and crowd reference taken out, plus the five blind reasons; never the price, the book or a ledger path. Ask: `INFORMED <id>: <p>% — <the new fact, or "no change">` | The seats never see a price, in phase 2 either: the blend in `size` already weighs the market, so a seat that saw it would count it twice. Whole, because the chair's summary drops facts | Dec 5: seats sent the price flagged it as a LEAK; a condensed ask that dropped four dated facts gave 62.5% and a No trade, the facts whole gave 80.5% and no edge (PR 73) |
| A council number on the command line is a percent with its sign or a fraction (16.5, 16.5%, 1%, 0.01); a bare 0, 1 or 100 is refused | One typo should not place a bet | Dec 5: the chair typed 1 for 1%, it was read as 100%, and `size` printed TRADE YES at the cap; caught before `--record` (PR 73) |
| Push the journal after every order | The server never places a ticket more than 3 hours old | |
| Stop when `size` passes for a full cap, when nothing left clears the bar, or at the clock's hard stop | João: "until the entire wallet is used up ... or until it exhausts everything and there is no more edge" | |

### 3.6 The sizing math (`book.py`), exactly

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
8. **Held positions** (`review`): edge on our side ≥ 4 points: HOLD; between −4 and +4: SELL as a maker at our
   number (the market came to us: recycle the cash); ≤ −4: EXIT (at the bid in a book 3 points or tighter, else a
   tick inside).
   João's server places no ticket's order over 98c (`price_max`): a SELL at our number over it is a HOLD instead, and an EXIT
   over it is limited at 98c, where it fills at the bids above. **Selling 98c+ bets to fund a new one** (`size`):
   when a bet that clears the bar is cut by cash (or the deployed cap) by $1 or more, the held bets bidding 98c+ are
   sold for it, the highest bid first, whole, before it is bought; otherwise they ride to the end. **The server's
   99c sale**: between councils, João's server sells any council bet whose side bids 99c or more (`auto_sell_at`,
   a fill-and-kill sale that takes only bids at 99c or better; not a ticket, so the 98c ceiling does not apply to
   it), and `sync` books it from the wallet's trades (`why` AUTOSELL).

| Number | Why | Evidence / status |
|---|---|---|
| `w = 0.5` | A forecaster that has not yet beaten the market should not get full weight against it; half is the neutral prior | **A prior.** The blend test (outcomes regressed on both log-odds) refits it after 50 resolved forecasts |
| The band: the side priced 75-95c, our blend higher still | João, 2026-12-07: "imagine the market is 80-20, but we think the real odds are 90-10. So we go to the one that is 80". It replaced the 2026-12-06 floor on our own number (75%+), which still let the council buy a side priced at 40c when it rated it 93%. Long shots are where the crowd is most wrong in our disfavour (section 4), and where a model's overconfidence costs most | **Our own numbers cannot be backtested** (the models know how past markets ended), so the history check uses the crowd's price as our number: on 1,870 council-like markets (2022 to Oct 2026, both sides, three draws of the decision day), sides at 75c+ made +2.3 to +2.8c per $1 after costs and won 2.6-3.8 points more often than their price; sides under 75c lost 19-22c per $1; 60-75c lost 2-5c. That is the ground a forecaster with no skill stands on; the council's skill must come on top. Live, Dec 4-7: the bets on sides our blend rated 75%+ had closing-line value of +3 to +15 points, those under 60% -3.5 (small samples) |
| The stake: to win 1% of NAV, at most quarter-Kelly | João's rule: every win pays about the same, so a dear favourite gets more money and a cheap one less. Kelly on an uncertain edge overbets; the quarter-Kelly cap keeps a thin edge small | On The House's own bets (tier 1-2 favourites priced 80-95c when decided, 8-30 days out, 2024-2026), every scheme spending the same on average: stakes to win the same ended at $320 from $100, flat stakes at $322, with a smaller worst drop (-14% against -19%). The cost: one loss at 88c takes 7.3 wins to repay, so the bar and the caps carry the risk |
| 4-point bar, 2x costs | Model error is at least a few points; a smaller edge is noise | A prior |
| 8% a market, 20% a group, 25% catalysts | No single resolution or piece of news can sink the account | Backtest (crowd-rule study, June 2026): one piece of news hit three Iran bets bought together |
| Sell 98c+ bets only to fund a new bet (`RECYCLE_AT`) | João, 2026-12-08: "sell automatically when it gets to 98c ... it frees money for other bets"; then, shown the test, he picked "Sell 98c+ only to fund a new bet". A 98c favourite still wins more often than 98% (the long-shot bias, section 4), so a sale pays only when the money goes straight into a bet with an edge; most days the council stops for want of edge, not of cash (Dec 8: $57, then $35 left) | Backtest (`experiments/the_house/sell98.py`, The House's 80-95c favourite bets, 2023-2026, from $100): selling 98c+ only to fund a bet $355 (-17% worst drop), holding to the end $336, selling every bet at 98c $290, adding a sale of every bet at 99c $313 (worse before and after Aug 2025); with The House's 97c+ sleeve $640 / $538 / $538 / $581. Selling at 98c rather than 99c (PR 66's line): +$3 / +$26 |
| The server sells every bet bidding 99c+ (`AUTO_SELL_AT`, executor `auto_sell_at`) | João, 2026-12-08 21:08 UTC, after the test below and a card recommending against it: "auto sell at 99c and at 98c sell if needed money". His call on his money; the 98c sale to fund a bet stays as it was | **Against the backtest**: with the 98c sale to fund bets, adding it made $313 against $355 (The House's 80-95c bets, 2023-2026; worse before and after Aug 2025; with the 97c+ sleeve $581 against $640), because a 99c favourite still wins more often than 99% and the freed cash mostly waits for a bet. The backtest sold at daily marks; the server sells the first minute the bid touches 99c, so it will sell more often. `poly status` (sighted) and the card keep its score live: what the sales got against what holding paid, once the markets resolve. Turn it off with `auto_sell_at: null` in the server's config.json if that score keeps losing |
| 100% deployed, 40 positions | João (2026-12-04): "until the entire wallet is used up in positions", and "I'm not saying it should have 50 things open". A bet is 3-8% of NAV, so 12-33 bets fill the wallet; 40 is a ceiling | Derived |
| Pause at NAV −30% | The experiment stops for João's judgement before it can lose most of the money | His switch; only he lifts it. Checked at the reveal and before every `size` (until 2026-12-05 only by the end-of-council status, after the trades), on the wallet's NAV; a wallet read showing under half the ledger's positions is treated as a data hiccup and the ledger's marks are used |

### 3.7 Orders, the server and the wallet

| Rule | Why |
|---|---|
| No key in the cloud. The executor on João's server places tickets with a session key that can trade but not withdraw (it lasts 180 days from `setup`) | A compromised repo or session cannot take the money |
| The server keeps its own limits (`~/.poly-executor/config.json`, João's to change), and `size` mirrors them (`poly server`), so it never writes a ticket the server would refuse | A refused ticket waits on the server and goes stale unplaced, which silently drops a decided trade |
| A ticket older than 3 hours is never placed | A decision is a price at a moment: a late fill is a different trade |
| Live sizing books the latest fills first and spends only the wallet's own cash, less resting orders | The ledger books a resolved win at once; the wallet holds it only after João claims it on polymarket.com. The summary's Account row asks him to claim |
| The executor checks Polymarket's geoblock answer and places nothing from a blocked place | Portugal and Sweden are allowed; the server is in Stockholm |
| João's deposits and withdrawals are recorded as flows (`poly flow`): they move the start and the cash together | Money moved in or out is neither profit nor loss; untracked, a withdrawal would read as a loss and could trip the pause |

### 3.8 The event council and the watcher

Every 10 minutes on João's server, `watcher/poly_watch.py` re-quotes each held bet and wakes a 3-seat EVENT council
when one moved 10 points since a council last saw it, reached our number, or settled: at most 4 a day, one per market
per 6 hours, 45 minutes apart, never 12:40-17:15 Lisbon (the daily council's hours), never while paused. Its alert
names markets and sides only, so the seats start blind. An event council only holds, sells or exits.

### 3.9 Scoring and the win condition (`score.py`)

- Forecasts and money are scored apart. Brier and log loss for the blind, informed and blended numbers and the
  market's own price; by lane, by seat, and by way in.
- **The blend test:** outcomes regressed on our log-odds and the market's. A positive weight on ours with a small p
  means our number carries information the price lacks. This is the real test, and it refits `w`.
- **Closing-line value:** did the price move toward our side after we bought (the market agreeing with us later)?
- **The dumb baseline:** NO on every long shot (YES 5-15%) the scans saw, $2 each, held to the end. If the council
  cannot beat that, it has no edge worth its cost.
- **By how sure we were** (since 2026-12-06, to judge the floor, then the band, on real results): every resolved
  forecast, bet or not, on the side our blend favours, in bands of our number (under 60%, 60-75%, 75-90%, 90%+): how
  often it
  happened against what we and the crowd said, the Brier of each, and $1 a call at the crowd's price; and every bet
  by the band it was bought in: P&L per $1, wins against what we and the crowd expected, closing-line value of the
  open ones. The bands under 75% keep being scored from the forecasts, so we see what the band gives up.
- **Win condition** (set before the first council): after 8 weeks and 100 resolved forecasts, P&L after fees
  positive and above the baseline, closing-line value more than 2 standard errors above zero, and the blend test
  giving our number weight with p < 0.1.

## 4. What the evidence says about the crowd (our own studies, 2022-2026 fills)

| Study | Finding | Use in the council |
|---|---|---|
| Fade or ride (`experiments/fade_vs_ride/`, 14,469 markets) | Favourites win slightly **more** often than their price: 80-90¢ +1.9 points, 90-95¢ +1.8, 95-99¢ +0.7. Fading the favourite loses 14-31¢ per $1; riding 90¢+ favourites 1 week to 3 months out makes about +1.5¢ (2026 alone +0.6¢) | The crowd is a strong prior; betting long shots against it starts deep underwater |
| Nothing ever happens and the crowd rule (`experiments/nothing_ever_happens/`) | Backing the crowd's 80-99¢ favourite on "will X happen by <date>" markets, 8-90 days out: +3.3¢ per $1, positive every year but 2026 (0.0¢). "Nothing" bought as a 1-20¢ underdog against the crowd: −78¢ per $1 | The price band: the council buys only the favourite |
| The House (`experiments/the_house/`, PR 86) | The favourite stack as one plain rule, bought 8-30 days out: $100 -> $614 (worst drop -18%). Buying in the final week too failed its pre-registered bar: latecomers earned nothing | The month limit; the reason the final week is ordered first but not a filter (3.1) |
| Strategy lab and hunt (`strategy_lab/`, `experiments/strategy_hunt/`) | The lab's 202 pre-registered variants found nothing tradable; the hunt found nothing that beats the crowd rule per bet | No mechanical rule replaces judgement here; the council must earn its edge |
| The floor's zone check (`experiments/side_floor/`, 2026-12-06) | The crowd's price as our number (our own forecasts cannot be backtested), council-like markets (no sports, weather or price-followers, 1-60 days, top 300 by volume BEFORE the decision), both sides, after costs: 75c+ sides +2.3 to +2.8c per $1, under 75c -19 to -22c, 5-25c -35 to -46c. 75c+ in the last 1-7 days +3.8 to +4.4c in ~5 days | The price band and the soonest-first order (3.1, 3.5, 3.6) |

## 5. Known risks, ranked, with the guard and what is left

1. **Shared-model bias (the biggest).** The researchers and seats are the same model family: their errors are
   correlated, and a lean they share looks like edge. *Guards:* since 2026-12-07 no agent picks the markets (the
   funnel is a script, so nothing is selected for disagreement: the scouts' winner's curse is gone); five methods; the
   sighted "what does the market know" step; the blend halves every gap. *Left:* the shared lean itself, measured by
   the blend test and closing-line value once 50+ forecasts resolve.
2. **The dear favourite's loss.** Every bet is on a favourite at 75-95c, sized to win 1% of NAV, so one loss costs
   3-8% of NAV: one loss at 88c takes 7.3 wins to repay. Favourites lose in clusters when one piece of news moves
   several (a war, a resignation). *Guards:* the 4-point bar asks the council for 88%+ at 80c and 96%+ at 90c; the 8%
   market cap; the 20% group cap and the `linked?` flags; quarter-Kelly. *Left:* a correlated shock across groups.
3. **Long shots** (section 4: buying a 1-20¢ side against the crowd has lost heavily for years). *Guard:* since
   2026-12-07 no side priced under 75c is bought, whatever the council says (before it, most of the live money went
   to such sides). *Left:* the band gives up any long shot the council truly gets right; `score` keeps scoring those
   forecasts, so we see what it costs.
4. **Selection on price.** Every new market on the agenda has a favourite at 75-95c. A seat that knew it could guess
   the price's range. *Guards:* the seats never hear of the funnel or the band; their sheets and briefs show no price.
   *Left:* a seat could infer it from the mix of markets.
5. **The wall leaks.** A fact card can carry the crowd's view in words ("widely expected to win"). *Guards:* the
   censor's brief, the lint's phrase lists and sealed-price search, the quarantine. *Left:* paraphrase.
6. **Anchoring in phase 2.** The seats never see the price (PR 73), but the sighted researcher does, and its
   framing of "why the market sits at X" can carry the crowd's view into the facts it reports. *Guards:* prices,
   odds and crowd references are taken out of the seats' ask; its facts go whole, not condensed by the chair; "no new
   fact, no change"; the blend does the shrinking. *Measured:* informed vs blind Brier.
7. **Linked bets.** Bets in different events can ride on one piece of news. *Guards:* the event cap is automatic;
   the shortlist flags `linked?` names shared with held bets, resting bids and other trades; the chair sets
   `--group`. *Left:* the chair's judgement.
8. **Fills.** Thin books, partial fills, adverse selection on resting bids. *Guards:* the spread cap, buying at the
   ask when the edge there clears the bar, makers credited no spread, 8-hour bids, one order per market.
9. **Resolution risk.** Ambiguous rules, disputes, a source going dark. *Guards:* the Rules lawyer prices the gap
   between "it happens" and "it resolves Yes" and flags UNTRADEABLE markets.
10. **Operations.** The executor's server (AWS Free plan ends ~2027-06-04; the session key lasts 180 days from
   `setup`), the Polygon RPCs, the 3-hour ticket age, unclaimed winnings. *Guards:* `status --sighted` checks every
   order against the public book; sizing reads the wallet; the cash gate; warn João in May 2027.
11. **Sample size.** At ~$100 and ~10-20 bets a day, luck dominates for weeks. *Guard:* the win condition waits for
   100 resolved forecasts before calling anything.

## 6. Considered and not adopted (yet)

| Idea | Why not now | What would change it |
|---|---|---|
| **Calibrate the market's price** before the blend (shift favourites up by the measured gap) | The gap is 1-2 points historically and ~0.6 in 2026, shrinking; after the 0.5 blend it moves our number by under a point, a quarter of the 4-point bar, so it flips only marginal trades | The forward paper test (`experiments/fade_vs_ride/paper.py`) confirming the gap on fresh markets, or the blend test giving the market's log-odds a weight above 1 |
| **Refit `w`** (more or less trust in our number) | No resolved live forecasts yet | 50 resolved: the blend test |
| **Per-seat or per-way-in weights** | Too few resolved forecasts per seat | 50+ resolved per seat or way in |
| **100 markets a day** | The blind pass must first fit inside an hour at 50 | A council that finishes stage 2 in under 60 minutes |
| **A floor debate in the blind pass** | Debate before numbers herds them; independence is what the median needs | Evidence that debated numbers score better (they are not recorded apart yet) |
| **More open-order slots on the server** | 10 is João's setting; with buying at the ask first, few bids rest | If `size` refuses trades for lack of slots, ask João to raise `max_open_orders` |
| **Only the final week** (João: "we should focus on like 1 week or less") | On Dec 7 only 2 of 88 markets through the funnel were due within 7 days, and The House found buying there earned nothing (3.1). The soonest-first order reads the week first anyway | The scorecard showing our bets due within a week beat the rest |
| **A smaller triage council before the full one** | About 90 markets pass the funnel and a few a day join: the full council reads them all every two days (3.2) | A funnel that keeps several hundred a day |
| **A lower bar for dear favourites** | Past 92c the 4-point bar needs the council at 98%+, so the top of João's band will rarely trade; the long-shot bias there is worth +2.2 to +2.7 points (PR 77), under the bar, so a structural edge alone does not clear it and the council must add its own | João's call: e.g. the smaller of 4 points and a third of what the favourite can still win (3.3 points at 90c, 1.7 at 95c), once the scorecard shows our 90%+ numbers are calibrated |
| **Research only fresh or moved markets** (the agenda shorter than 50 when the funnel is short) | João asked for 50 a day; a market forecast two days ago and quiet since waits behind the fresh ones, so it costs only the slots nothing fresh wanted | The scorecard showing re-forecasts of settled markets never change a trade |

## 7. What changed in this audit

- PR 62 (merged 2026-12-04 23:05 UTC): the wide council (scouts, the agenda of 50, batches of 10, `forecast
  --collect`, the shortlist, one-by-one trading), held markets only when due, finance and crypto events in, the
  server's day limit mirrored, the clock at 75/180 minutes.
- PR 65: sizing on the wallet's own cash (unclaimed winnings are not cash), the server's order and open-order limits
  mirrored, every open order counted against the slots, the linked-bet flags, each market's way in recorded and
  scored, scout boards out of git.
- PR 67: the seats' and scouts' lines are read through their markdown (bold, numbered and quoted lines count).
- PR 68: the 30% drawdown pause is checked before anything is sized, and a data hiccup never trips it; a seat's
  UNTRADEABLE flag reaches the shortlist and `size`; `poly flow` records João's deposits and withdrawals (not P&L);
  the clock times each stage.
- PR 71 (from the first wide council, Dec 5): briefs ask for numbers and evidence, never for written-out thinking
  (the API's safeguards had stopped 4 of 25 seats); a test guards the wording.
- PR 73 (the council's own fixes, Dec 5): facts-only informed asks, `poly p2brief` with a hard 8 minutes, the
  percent guard on council numbers, recusal by id, the scouts' hard box, sighting a post-only bid the book has
  crossed, and sync stops booking fills on a cancelled ticket.
- PR 80 (João, 2026-12-06): no weather markets.
- João's three rules on what we buy (2026-12-06): only a side our blend rates 75%+ (`size` and `shortlist` refuse the
  rest, adds included), only markets ending within 45 days (the scan's band; `size` refuses past it), and the
  soonest-ending first (scout boards, a "soonest" queue first, the agenda and the shortlist). `score` prints results
  by how sure we were, so the floor is judged on real outcomes; `experiments/side_floor/` is the history check.
- The rework (João, 2026-12-07 19:16-19:25 UTC; the PR after 89): a scripted funnel (`scan.screen`: big markets,
  kept topics, the favourite priced 75-95c, due in 1-30 days, a tradable book) replaced the five scouts and the four
  queues; the due date reads the question's own date (`scan.due`); the price band replaced the floor on our number
  (`size`, `shortlist` and the executor); the stake wins 1% of NAV (`TO_WIN`), at most quarter-Kelly; 30 days, not
  45; the cash gate; settled markets wait behind fresh ones; counts of posts, mentions, esports and crypto out of
  the topics; `poly restart` archives the history and starts over in a new wallet; the executor sets an old wallet's
  orders aside when `setup` moves it to a new one.

## 8. Questions for an independent reviewer

1. The funnel selects only favourites at 75-95c and the council can only agree with the crowd's side, more strongly.
   Is that a sound place for a forecaster to add skill, or does it reduce the council to a long-shot-bias bet with
   extra steps? What would you measure first?
2. Is a fixed log-odds blend at w = 0.5 the right shrinkage before any data, and is 50 resolved forecasts enough to
   refit it?
3. Is the edge bar (4 points net, 2x costs) consistent with quarter-Kelly, or does one make the other redundant?
4. Should the market's price be calibrated for the favourite-longshot effect before the blend (section 6)?
5. Is the maker rule (no credit for the spread, measured from the mid) conservative enough for adverse selection?
6. Are the caps (8% a market, 20% a group, 100% deployed, 40 positions) consistent with stakes that win 1% of NAV
   (3-8% of NAV a bet) on a ~$100 account with $15 orders?
7. Is the median of five seats the right aggregate, or would a trimmed mean or extremizing do better for LLM seats?
8. What could leak the crowd's view through the wall that the lint would not catch?
9. Is the win condition (section 3.9) strict enough to tell skill from luck at 100 resolved forecasts?
