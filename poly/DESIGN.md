# The Polymarket council: design, evidence and open questions

Written 2026-12-04 for João's review, with independent models, of every rule in the council. It describes the code
on `main` (PR 62, the wide council, and PR 65, the audit fixes) and supersedes the original design page
(https://claude.ai/artifact/HTSezkDj5G186S8S3eWGiE) where they differ. Each rule gives its number, why it exists, and
the evidence for it, or says plainly that it is a prior waiting for data. The session steps are in
[`MANUAL.md`](MANUAL.md), the meeting in [`prompts/poly_council.md`](../prompts/poly_council.md), every number in
[`config.py`](config.py).

**Status, honestly:** the council has traded real money since 2026-12-04 19:08 UTC (~$100). Nothing about its edge
is proven yet. The paper period before that is archived and never read, by design (João reset the history so old
talk does not anchor new decisions). The win condition below needs 8 weeks and 100 resolved forecasts.

## 1. The bet in one paragraph

Prediction-market prices are good forecasts, but not perfect: they are bent by emotion, fandom, trolling, thin books,
and facts the crowd has not priced yet. A council of five AI forecasters, each with a different method, can estimate
a market's probability **without ever seeing its price** (so it cannot anchor on the crowd), from fresh research.
Where the council's number and the price disagree by more than the costs, and the disagreement survives a sighted
check ("what does the market know that we don't?"), we bet a small, Kelly-sized amount, shrunk halfway toward the
market, and only on a side we then rate 75% or more, in a market that ends within 1.5 months, working from the
soonest-ending (João, 2026-12-06). Many small, independent bets; most of the money deployed; strict caps. Whether the council actually beats
the crowd is the experiment, and it is scored from day one.

## 2. The pipeline

```
Stage 1, SCROLL (sighted, sealed)      poly scout: every eligible market (~460 of ~2,100 open), with its price,
                                       dealt into 5 boards. 5 scouts pick up to 8 each: PICK <id>: <why>.
                                       Their reply to the chair is a count, so the chair stays blind.
Stage 2, FORECAST BLIND (phase 1)      poly scan: an agenda of 50 (held markets due, scout picks, four queues),
                                       soonest-ending first.
                                       10 researchers x 5 markets -> raw notes (sealed) -> 5 censors -> fact cards
                                       -> poly lint -> clean cards. 5 seats x 5 batches of 10 -> sealed estimates.
                                       poly forecast --collect: the median of the seats is the blind number.
Stage 3, TRADE ONE BY ONE (phase 2)    poly shortlist --live: what is worth buying now (sides we rate 75%+),
                                       soonest-ending first. Held reviews
                                       first, then market by market: past findings, a sighted researcher
                                       (poly p2brief), the seats' informed numbers (facts, never the price),
                                       poly size --record, push. Until money, caps or edge run out, or the
                                       clock (blind pass by 75 min, hard stop 180).
EVENT council (any hour)               the move watcher wakes 3 seats on one held market: HOLD, SELL or EXIT.
```

**Depth goes where the money goes.** The scroll is wide and shallow (every market, a glance and at most 15 searches
per scout); the blind pass is broad and even (50 markets, about 4 searches each, the five standard questions, five
seats); phase 2 is deep and narrow (only the markets whose blind number clears the bar against the live price get a
free, sighted researcher, the seats again, and the chair's full attention). A market earns more depth by surviving
the cheaper stage before it.

Orders are tickets in the journal (`claude/poly-journal`). Nothing in the cloud holds a key: the executor on João's
AWS server (Stockholm) places each pushed ticket within a minute with a session key that cannot withdraw, under its
own limits, and refuses tickets older than 3 hours. `poly sync` books fills from the wallet's public trades.

## 3. Every rule, why, and the evidence

### 3.1 The universe (`scan.eligible`)

| Rule | Why | Evidence / status |
|---|---|---|
| Lanes: culture, mentions, politics, geopolitics, esports, tech, science (disease counts), finance and crypto events. Never sports | Where emotion, fandom and unpriced facts bend prices and research can help; sports books are efficient and insiders move first | A prior. Lanes are scored apart (`score`), so a losing lane shows |
| Never a weather market (`scan.weather`: temperature, rain, snow, storms, heat or cold, climate records), held or new. `size` and the executor on João's server refuse to buy one; a held one rides to its settlement: no review, no MOVE alert | João, 2026-12-06: "from now on dont trade weather markets" | His call. The first five weather bets (temperature buckets, Dec 4-5) were all open when it was made. On Dec 6's list of 2,100 markets, 131 of the 468 that passed every other rule were weather (nearly all daily temperature buckets): 28% of the universe, gone. Polymarket's weather fee category also holds disease counts (measles, a pandemic): those are not weather and stay in, as the science lane |
| Finance and crypto: events only; prices, rates, central banks, up-or-down out (`FINANCE_SKIP`) | A market that follows another market (rate futures, the coin itself) is priced by professionals with better tools | João asked (22:32 UTC) why finance was out; events came in, price-followers stay out |
| Binary, order book on, written rules (40+ characters), 1-45 days left (`DAYS_BAND`; `size` refuses a market further out, a held one is still reviewed) | We hold to resolution or sell; long-dated money is locked too long (João, 2026-12-06: "only bet in markets whose resolution is at most in 1.5months away"; it was 60 days); no rules means the Rules lawyer cannot work | His call. The history check (`experiments/side_floor/`, section 4): favourites at 75c+ paid +3.8 to +4.4c per $1 over their last 1-7 days (22-26c a month on the money locked), +0.2 to +4.4c over 22-45 days, -1.1 to +3.0c over 46-60: the far end was the weakest and slowest. Wide ranges: 120-470 bets a cell |
| Price 5-95% at the scan | Outside it the edge after costs and the tick is tiny, and resolution risk dominates | A prior |
| Spread at most 6 points | A wider book is not a price: a blend toward its mid is noise, and a fill is adverse | A prior (`MAX_SPREAD_MAKE`) |
| Markets about Anthropic or Claude are never traded, nor any outcome of an event that lists them | We cannot be neutral about our own maker, nor about the field it competes in | A rule, not a number |

### 3.2 Stage 1: the scouts (`poly scout`, `.claude/agents/poly-scout.md`)

| Rule | Why | Evidence / status |
|---|---|---|
| Every eligible market is read, with its price, by one of 5 scouts | João (22:32 UTC): "like if a person ... would scroll through the entire thing, see the odds of each market and decide". A blind pass on 50 random markets would waste most of its depth | Dry run on the live list: 2,100 read, 462 eligible, boards ~50 KB each |
| Up to 8 picks a scout, each with its reason (a fact the price ignores, nothing-ever-happens, the deadline favourite, a rules trap, a model beats a vibe) | Names the kind of edge, so phase 2 can test the scout's claim | The deadline-favourite reason comes from the crowd-rule study (section 4) |
| Scouts reply with a count; their boards and picks stay in the sealed ledger | The chair and the seats must stay blind until every blind number is recorded | The blind seats never see a scout's reason; the phase 2 researcher reads it first |
| Skip: markets that follow another market, coin flips, insider-known awards, books under ~4 points wide, more than 2 of one event, "interest is not edge" | The scout's job is edge, not attention | A prior; scored by the way-in record (3.9) |
| A hard box: 12 minutes and 15 searches, the picks file written after about 8 searches; the scan runs at 15 minutes with whatever picks exist | The whole blind pass waits on the slowest scout | Dec 5: scouts ran 19-21 minutes against a 12-minute box (PR 73) |
| Boards dealt and listed soonest-ending first ("start at the top"); a long shot is a bad pick however mispriced | João, 2026-12-06: "when analyzing start from the closest to end markets, and if we find edge there, we take position there"; only a side we rate 75%+ can be bought, so a pick must have its edge on the likely side | His call; the floor's evidence is in 3.6 |

### 3.3 The agenda of 50 (`scan.pick`)

Order: held markets **due** for review → scout picks, interleaved (each scout's best first) → four queues in
turn: the **soonest** to end (João, 2026-12-06), the **busiest** (cheap to trade), the **deadline favourites** (a
"by <date>" market whose favourite is 80-95% with 7-30 days left), the **movers** (the day's biggest moves). At most 2
markets of one event; a queue may not add a market to a lane that already holds a quarter of the agenda (scout picks
count toward it but are never refused). The agenda is then ordered soonest-ending first, so the first researchers and
seat batches take the markets that end first (João: "when analyzing start from the closest to end markets").

| Rule | Why | Evidence / status |
|---|---|---|
| 50 a day (100 once the blind pass fits in an hour) | João (22:28 UTC): "8 is too few ... It needs to be literally like 50. But it can't lose focus on each one" | Batches of 10 per seat keep each seat's focus; five-market research briefs |
| A held market joins only when due: moved 5 points since a council priced it, not priced for 3 days, ending within 3 days, a catalyst, missing from the scan, or a date its thesis names as the next one that matters (`- Next date:` in notes/theses.md) falls today or tomorrow ("dated") | At 40 positions, re-estimating every one daily would fill the agenda; the move watcher covers big moves in between. A dated catalyst is when the facts change, before the price may have moved | `REVIEW_*` numbers are priors. Dec 6: Eisenkot's mandate ran out that day and the AI-chip law's defense-bill text was due, both named in their theses, and neither held bet was due by the price rules |
| The queues keep a share (17 of 50 in the dry run) | A control group: scout picks are chosen for disagreement, so they are at risk of the winner's curse (section 5). The queues are not | Each forecast records its way in (held, scout, soonest, busiest, deadline favourite, mover); `poly score` prints the Brier of each against the market's |
| At most 2 per event | One event's outcomes share one story: the 20% group cap binds anyway | |

A market the council recused itself from (`config.RECUSED_IDS`) never reaches the agenda again (Dec 5: a recused
market came back through a queue, PR 73), nor does any outcome of an event whose field lists our maker
(`scan.maker_events`; the scan also reads each agenda event's own outcome list and picks again without such a field:
Dec 6, two "best AI model" markets took ten seats' work they could never trade).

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
| `shortlist` lists the trades soonest-ending first (by whole days left), the best expected return per day the money is locked first within a day (until 2026-12-06: by expected profit, or by return per day once the money bound) | João, 2026-12-06: "when analyzing start from the closest to end markets, and if we find edge there, we take position there". The money goes to the quickest edges and comes back soonest, ready for the next council | History check (section 4): favourites at 75c+ in their last 1-7 days paid about 4c per $1 in ~5 days, the best return on the money locked of any horizon |
| Near misses (ours 8+ points from the market, no trade at the blind number) never include a wide book or a market past 45 days, and one under the floor only when the room itself rates the side 75%+ | A near miss is one a phase 2 fact could still turn into a trade; the blend's pull toward the market can be overcome, a long shot the room rates 30% cannot | |
| Per market, in order: `past` (earlier councils' findings), a sighted researcher ("why does the market sit at X while we sit at Y?"), the five seats' informed numbers, `size --record`, push | The market knows things; the sighted step catches what the blind pass missed, before money moves | Informed numbers are scored apart from blind ones (`score`: blind, informed, blend, market), so whether this step helps is measured |
| The sighted researcher's brief comes from `poly p2brief`: the blind numbers and reasons, the shortlist's price with its time, the files to read first, the sites that already refused, and a hard 8 minutes | A fixed brief keeps the box and stops retries; the timestamp stops a moved book being read as a swapped side | Dec 5: researchers ran 21-36 minutes against 8, mostly retrying sites that refuse (PR 73) |
| The seats' informed ask carries the researcher's facts and rules point **whole**, with every price, odd and crowd reference taken out, plus the five blind reasons; never the price, the book or a ledger path. Ask: `INFORMED <id>: <p>% — <the new fact, or "no change">` | The seats never see a price, in phase 2 either: the blend in `size` already weighs the market, so a seat that saw it would count it twice. Whole, because the chair's summary drops facts | Dec 5: seats sent the price flagged it as a LEAK; a condensed ask that dropped four dated facts gave 62.5% and a No trade, the facts whole gave 80.5% and no edge (PR 73) |
| A council number on the command line is a percent with its sign or a fraction (16.5, 16.5%, 1%, 0.01); a bare 0, 1 or 100 is refused | One typo should not place a bet | Dec 5: the chair typed 1 for 1%, it was read as 100%, and `size` printed TRADE YES at the cap; caught before `--record` (PR 73) |
| Push the journal after every order | The server never places a ticket more than 3 hours old | |
| Stop when `size` passes for a full cap, when nothing left clears the bar, or at the clock's hard stop | João: "until the entire wallet is used up ... or until it exhausts everything and there is no more edge" | |

### 3.6 The sizing math (`book.py`), exactly

1. **Blend** our number with the market's, in log-odds: `logit(q) = w·logit(q_informed) + (1−w)·logit(mid)`,
   `w = 0.5`. The side is YES if `q > mid`, else NO (the NO book is the mirror: NO bid = 1 − YES ask).
   **The floor** (João, 2026-12-06): the blend must give that side at least **75%** (`MIN_SIDE_PROB`), or nothing is
   bought, an add to a held bet included. Because the blend sits between the council's number and the market's, the
   council then rates the side higher still and the market lower: with the market at 60% the council needs about
   86%, at 40% about 93%. **The days:** the market must end within **45 days** (`DAYS_BAND`). Each live buy ticket
   carries the side's number (`q`) and the market's end (`market_end`), and the executor on João's server refuses a buy
   under the floor or past the limit too, the last line (a ticket written before 2026-12-06 has neither field).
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
5. **The stake.** Full Kelly for a binary share: f* = net / (1 − basis). We bet **a quarter** of it, of NAV at cost,
   halved when the seats were more than 20 points apart.
6. **The caps** (the smallest binds): 8% of NAV in one market; 20% in one group (an event, or a topic the chair names
   with `--group`); 25% in catalyst trades; 100% deployed; 40 positions; the cash the wallet actually holds, less
   resting orders; the server's 24-hour buying limit ($150 since 22:57 UTC), its single-order limit ($15) and its
   open-order slots (10; a resting bid may not take the last one).
7. **The minimum order** (Polymarket's minimum shares): rounded up to it only if that stays within half-Kelly and
   the caps; otherwise pass.
8. **Held positions** (`review`): edge on our side ≥ 4 points: HOLD; between −4 and +4: SELL as a maker at our
   number (the market came to us: recycle the cash); ≤ −4: EXIT (at the bid in a book 3 points or tighter, else a
   tick inside).

| Number | Why | Evidence / status |
|---|---|---|
| `w = 0.5` | A forecaster that has not yet beaten the market should not get full weight against it; half is the neutral prior | **A prior.** The blend test (outcomes regressed on both log-odds) refits it after 50 resolved forecasts |
| The floor: our blend rates the side 75%+ | João, 2026-12-06: "we only bet on like ones where have big probabilities like 60% and up but we think its even more ... so we dont bet in ones that are very low chance, even for our thinking", then "maybe even 75% and up". Long shots are where the crowd is most wrong in our disfavour (section 4), and where a model's overconfidence costs most | **Our own numbers cannot be backtested** (the models know how past markets ended) and are too young to score, so the history check uses the crowd's price as our number: on 1,870 council-like markets (2022 to Oct 2026, both sides, three draws of the decision day), sides at 75c+ made +2.3 to +2.8c per $1 after costs and won 2.6-3.8 points more often than their price; sides under 75c lost 19-22c per $1; 60-75c lost 2-5c; every side together lost 12-14c. That is the ground a forecaster with no skill stands on; the council's skill must come on top. Judged forward by `score`'s bands (3.9). When it was set, 13 of the 19 live bets (about $50 of $94) were sides our blend rated under 75%, 12 of them under 60% |
| Quarter-Kelly | Kelly on an uncertain edge overbets; a quarter keeps most of the growth with a fraction of the variance, and the edge itself is unproven | Standard practice; changes only if João asks (half-Kelly after the win condition) |
| 4-point bar, 2x costs | Model error is at least a few points; a smaller edge is noise | A prior |
| 8% a market, 20% a group, 25% catalysts | No single resolution or piece of news can sink the account | Backtest (crowd-rule study, June 2026): one piece of news hit three Iran bets bought together |
| 100% deployed, 40 positions | João (22:28 UTC): "until the entire wallet is used up in positions", and "I'm not saying it should have 50 things open". At quarter-Kelly a bet is ~2-8% of NAV, so 15 positions would leave a third idle; 40 is a ceiling | Derived |
| Pause at NAV −30% | The experiment stops for João's judgement before it can lose most of the money | His switch; only he lifts it. Checked at the reveal and before every `size` (until 2026-12-05 only by the end-of-council status, after the trades), on the wallet's NAV; a wallet read showing under half the ledger's positions is treated as a data hiccup and the ledger's marks are used |

### 3.7 Orders, the server and the wallet

| Rule | Why |
|---|---|
| No key in the cloud. The executor on João's server places tickets with a session key that can trade but not withdraw (expires 2027-06-02) | A compromised repo or session cannot take the money |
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
- **By how sure we were** (since 2026-12-06, to judge the 75% floor on real results): every resolved forecast, bet or
  not, on the side our blend favours, in bands of our number (under 60%, 60-75%, 75-90%, 90%+): how often it
  happened against what we and the crowd said, the Brier of each, and $1 a call at the crowd's price; and every bet
  by the band it was bought in: P&L per $1, wins against what we and the crowd expected, closing-line value of the
  open ones. The bands under the floor keep being scored from the forecasts, so we see what the floor gives up.
- **Win condition** (set before the first council): after 8 weeks and 100 resolved forecasts, P&L after fees
  positive and above the baseline, closing-line value more than 2 standard errors above zero, and the blend test
  giving our number weight with p < 0.1.

## 4. What the evidence says about the crowd (our own studies, 2022-2026 fills)

| Study | Finding | Use in the council |
|---|---|---|
| Fade or ride (`experiments/fade_vs_ride/`, 14,469 markets) | Favourites win slightly **more** often than their price: 80-90¢ +1.9 points, 90-95¢ +1.8, 95-99¢ +0.7. Fading the favourite loses 14-31¢ per $1; riding 90¢+ favourites 1 week to 3 months out makes about +1.5¢ (2026 alone +0.6¢) | The crowd is a strong prior; betting long shots against it starts deep underwater |
| Nothing ever happens and the crowd rule (`experiments/nothing_ever_happens/`) | Backing the crowd's 80-99¢ favourite on "will X happen by <date>" markets, 8-90 days out: +3.3¢ per $1, positive every year but 2026 (0.0¢). "Nothing" bought as a 1-20¢ underdog against the crowd: −78¢ per $1 | The scouts' "deadline favourite" reason and the agenda's deadline-favourite queue |
| Strategy lab and hunt (`strategy_lab/`, `experiments/strategy_hunt/`) | The lab's 202 pre-registered variants found nothing tradable; the hunt found nothing that beats the crowd rule per bet | No mechanical rule replaces judgement here; the council must earn its edge |
| The floor's zone check (`experiments/side_floor/`, 2026-12-06) | The crowd's price as our number (our own forecasts cannot be backtested), council-like markets (no sports, weather or price-followers, 1-60 days, top 300 by volume BEFORE the decision), both sides, after costs: 75c+ sides +2.3 to +2.8c per $1, under 75c -19 to -22c, 5-25c -35 to -46c. 75c+ in the last 1-7 days +3.8 to +4.4c in ~5 days | The 75% floor, the 45-day limit and the soonest-first order (3.1, 3.5, 3.6) |

## 5. Known risks, ranked, with the guard and what is left

1. **Shared-model bias (the biggest).** The scouts, researchers and seats are the same model family. A scout picks a
   market because it disagrees with the crowd; blind seats with the same training lean may then disagree the same
   way, and the gap looks like edge. That is the winner's curse: selecting on disagreement inflates it. *Guards:*
   the seats never see the scout's reason or the price; five methods; the sighted "what does the market know"
   step; the blend halves every gap; the queues are a control group, and the score by way in shows whether scout
   picks beat the market more often than the queues' markets. *Left:* real until 50+ resolved forecasts per way in.
   If scout picks score worse than the queues, their share of the agenda shrinks.
2. **Long shots.** Section 4: buying a 1-20¢ side against the crowd has lost heavily for years. The council's
   judgement may beat the base rate, but the base rate is brutal. *Guards:* since 2026-12-06 the floor: no side our
   blend rates under 75% is bought (before it, 13 of 19 live bets were); the Actuary's base rate first, the
   Short-seller, the blend, quarter-Kelly. *Left:* a long shot the council rates near-certain (the market at 30%, the
   council at 95%+) still clears the floor; the market's price is used raw in the blend (section 6).
3. **The wall leaks.** A fact card can carry the crowd's view in words ("widely expected to win"). *Guards:* the
   censor's brief, the lint's phrase lists and sealed-price search, the quarantine. *Left:* paraphrase.
4. **Anchoring in phase 2.** The seats never see the price (PR 73), but the sighted researcher does, and its
   framing of "why the market sits at X" can carry the crowd's view into the facts it reports. *Guards:* prices,
   odds and crowd references are taken out of the seats' ask; its facts go whole, not condensed by the chair; "no new
   fact, no change"; the blend does the shrinking. *Measured:* informed vs blind Brier.
5. **Linked bets.** Bets in different events can ride on one piece of news. *Guards:* the event cap is automatic;
   the shortlist flags `linked?` names shared with held bets, resting bids and other trades; the chair sets
   `--group`. *Left:* the chair's judgement.
6. **Fills.** Thin books, partial fills, adverse selection on resting bids. *Guards:* the spread cap, buying at the
   ask when the edge there clears the bar, makers credited no spread, 8-hour bids, one order per market.
7. **Resolution risk.** Ambiguous rules, disputes, a source going dark. *Guards:* the Rules lawyer prices the gap
   between "it happens" and "it resolves Yes" and flags UNTRADEABLE markets.
8. **Operations.** The executor's server (AWS Free plan ends ~2027-06-04; the session key expires 2027-06-02), the
   Polygon RPCs, the 3-hour ticket age, unclaimed winnings. *Guards:* `status --sighted` checks every order against
   the public book; sizing reads the wallet; warn João in May 2027.
9. **Sample size.** At ~$100 and ~10-20 bets a day, luck dominates for weeks. *Guard:* the win condition waits for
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

## 8. Questions for an independent reviewer

1. Is selecting markets for disagreement (the scouts) and then forecasting them blind with the same model family a
   sound design, or does it manufacture edge? What would you measure first?
2. Is a fixed log-odds blend at w = 0.5 the right shrinkage before any data, and is 50 resolved forecasts enough to
   refit it?
3. Is the edge bar (4 points net, 2x costs) consistent with quarter-Kelly, or does one make the other redundant?
4. Should the market's price be calibrated for the favourite-longshot effect before the blend (section 6)?
5. Is the maker rule (no credit for the spread, measured from the mid) conservative enough for adverse selection?
6. Are the caps (8% a market, 20% a group, 100% deployed, 40 positions) consistent with quarter-Kelly stakes on a
   ~$100 account with $15 orders?
7. Is the median of five seats the right aggregate, or would a trimmed mean or extremizing do better for LLM seats?
8. What could leak the crowd's view through the wall that the lint would not catch?
9. Is the win condition (section 3.9) strict enough to tell skill from luck at 100 resolved forecasts?
