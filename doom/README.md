# The doomsday strategy: bet that the world goes on

In a market whose losing outcome for us can only happen in a world-scale catastrophe, buy the side that pays if the
world goes on, and hold it to the end. João, 2026-12-08: "if the position loses, then the world is absolutely,
completely fucked."

**Paper only**, from $100 on 2026-12-09 (`doom_journal/`). The tool never places an order; going live is João's
call. It is separate from the daily Polymarket council: it never reads or writes `poly_journal/`, the council's
wallet or its executor.

## Why it should pay

1. **The long-shot bias.** People overpay for small, vivid probabilities; on Polymarket the tails are measured at
   about 1.2x too timid in log-odds, dependable at 90-98c (PR 77). A doomsday Yes is the most vivid tail there is.
2. **A doomsday Yes can barely be collected.** In the world where it pays, money is worth little and the venue may
   not exist, so its buyers are lottery players, hedgers of the unhedgeable and headline traders.
3. **Nobody leans on the price.** The world side pays a few cents a dollar and locks the money until the end, so
   the capital that would correct the price has better uses.
4. **The loss lands where it matters least.** If the world side loses, money is the least of our problems.

What the history says (`backtest/`, pre-registered before any outcome was loaded): 24 doomsday markets in
2022-2026, the rule bet 19 of them, **none lost**: +4.3c per $1 after costs on the 16 resolved, **14.8% a year on
the money deployed** (the bar was 10%: passed). The worst scare marked a bet down 7% (Taiwan, July 2025) before it
paid. Two honest caveats. The prices implied 0.6 doomsdays across the 11 resolved clusters and none happened, which
cannot prove the prices too high (p = 0.55): the theory carries that part. And markets that only look like
doomsdays (nuclear tests, "military clashes", Article 5) paid as well; only regional wars lost (Israel into Lebanon
and Syria). So the yield is the long-shot bias of the tails, the same as the House's; what the doomsday rule adds
is **where the losses can land**, and it keeps out the rules that pay on less.

## Near-doom markets: tested, not traded (2026-12-09)

João asked whether accepting "very near world ending" markets (military clashes between nuclear powers, strikes on
NATO soil, nuclear tests, pandemics, a Taiwan blockade) due within 3 months could make 30-50% a year or even 100%.
Pre-registered test (`backtest/PREREGISTRATION_NEAR.md`, `near_labels.tsv`, `near.py`, `near_results.md`): 71
such markets in 2022-2026; the tier (due in 1-90 days, 90c+, 30%+ a year after costs) bet 31 of them and lost one
(India's strike on Pakistan, May 2025): **19.5% a year on the money deployed** (90% interval -26% to +46%; the bar
was 30%: **failed**). The prices were fair (they implied 0.96 near-dooms, 1 happened). The bigger the headline
yield, the worse: the 100%+ bets lost half their money, and horizons under 30 days lost money. On the whole $100
the tier changed little: a book of doomsdays plus the tier grew 4.1% a year against 3.9% for doomsdays alone,
because such markets are few and short and the cash waits between them. Regional wars under the same rule lost
2.8c per $1. Today's 110-120% headlines ("Russia military action against an EU country", "NATO x Russia military
clash") can be lost on incidents their rules count: a Russian drone that lands in an EU country, a Russian
reconnaissance drone shot down. So the weekly run keeps judging DOOM only.

## What counts (the AI pass's definition)

A market is DOOM only if **the side we would buy can lose only in a world-scale catastrophe, by its rules** (read
the rules, not the headline):

- (a) a nuclear weapon used in war (not a test, not a dirty bomb);
- (b) a great-power war, or the invasion that would start one: China invades Taiwan; Russia invades a NATO member or
  the US; North Korea invades South Korea; direct war between the US, China, Russia or NATO;
- (c) civil war in the US, Russia or China;
- (d) the end of the world itself: the Second Coming, an extinction-level impact or pandemic, an AI takeover.

NOT, whatever the headline: rules that also pay on a lesser event (a nuclear test, any "military clash", one drone,
a blockade, Article 5 for a terror attack, a WHO pandemic declaration, a weapon placed in space, a coup attempt),
regional wars and small invasions, markets about odds, words, polls or announcements, and any market where the
world side can lose without a catastrophe (the "before GTA VI" pair resolved 50-50 when the game slipped). Weather
markets are never traded (João, 2026-12-06).

Each DOOM verdict names its **doomsday** (`taiwan`, `russia-nato`, `korea`, `second-coming`, ...): markets one
event would settle together share it, and the caps count them together.

## The rules (`core.py`)

| | |
|---|---|
| Horizon | due in 1 to 183 days (the question's own date counts), soonest first, then the deepest book |
| Tail | the world side costs 90c or more: the doom priced at 10% or less |
| Worth it | **10% a year after costs**: `(1/cost - 1) x 365 / (days to due + 2)`. So 99.7c is worth it 5 days out and not 60 (João: "unless it's ending soon"); `max_price` gives the most a share may cost |
| Buy | at the live asks, walking the book, never above the max price; fees included (geopolitics pays none) |
| Size | at most 25% of NAV in one market (what a misread rule or an oracle accident can cost) and 40% on one doomsday; the rest waits in cash |
| Hold | to the end; settled at the market's resolution |

Holding rewards (4% a year on some markets, such as Taiwan) are a bonus, never in the gate.

## A run

```
python -m doom scan                  # every open event (~80 s): the inbox, doom_journal/cache/inbox.md
python -m doom rules 567621          # a market's rules and clarifications
python -m doom judge --file v.tsv --rest-not "games, prices, elections, words"
python -m doom pick                  # the doomsday markets on their live books; --record books the paper buys
python -m doom status                # mark the book at the bid, settle what resolved, NAV, the expected yield
```

1. **Scan.** The inbox lists what no pass has read: everything the first time, then only the markets opened since
   the last complete pass, the ones that came inside the horizon, and DOOM or explained verdicts whose rules changed.
   Catastrophe words come first (a market a line; a reading aid, never a filter), then every event, soonest due
   first; sports, esports and crypto last, an event a line.
2. **Judge.** One AI pass reads the whole inbox and, where it needs to, the rules and the web. It writes a TSV:
   `market id (or E<event id>)`, `DOOM|NOT`, the doomsday, the world side (`No` unless the market is phrased the
   other way), and why. Record every DOOM and every near-miss NOT with its reason; `--rest-not` then marks the rest
   of the inbox read (only after reading all of it).
3. **Pick** prices every DOOM market on its live order book; `--record` books the paper buys and writes
   `doom_journal/runs/<date>.md`. **Status** settles and marks.
4. Commit `doom_journal/` (verdicts, state, book, runs) on the journal branch and push: `git fetch origin
   claude/doom-journal main && git checkout -B claude/doom-journal origin/claude/doom-journal && git merge --no-edit
   origin/main` before the run (the first time: `git checkout -B claude/doom-journal origin/main`). If the push is
   rejected, `git pull --no-rebase origin claude/doom-journal`, keep both sides, push again. Then report: what the
   book holds, what was bought or settled and at what yield, NAV against the $100 start, any new doomsday market.

## Files

| | |
|---|---|
| `core.py` | the rules: fee, cost, yield, max price, the gate, the book walk, the caps |
| `cli.py` | scan, rules, judge, pick, status |
| `backtest/` | `PREREGISTRATION.md`, `labels.tsv` (blind), `run.py`, `results.md`; the near-doom test: `PREREGISTRATION_NEAR.md`, `near_labels.tsv`, `near.py`, `near_results.md` |
| `doom_journal/verdicts.tsv` | every DOOM verdict and every NOT with a reason |
| `doom_journal/state.json` | `read_through`: when the whole universe was last read |
| `doom_journal/book.jsonl` | the paper book: buys and settlements |
| `doom_journal/runs/` | one report a run |
