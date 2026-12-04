# Desk design: what it does and why

A ~$97 discretionary desk on Hyperliquid equity perps (trade.xyz `xyz:` dex) running **one portfolio with one
council**. Claude is the PM; the code is the risk desk and the tools. Win condition, fixed upfront: beat buy-and-hold
QQQ (proxy `xyz:XYZ100`) after fees, with a smaller max drawdown. Since 2026-12-04 02:21 UTC (João) the whole NAV is
one book of mid-to-long-term holdings (a core and 2–5 themes, held 2 to 26 weeks), net long 1.1–1.3x of NAV, built
and reviewed by one council once a weekday, plus an EVENT council when the watcher sees the market move a lot.

## The split: judgement in prompts, safety in code
| Layer | Owns | Where |
|---|---|---|
| The council (Claude agents, one per role) | views, theses, a real debate | `prompts/council.md` |
| PM/CIO (the session) | the decision, the journal | `CLAUDE.md` |
| Risk engine | caps nobody can argue past | `desk/core.py` (constants at the top, `plan_trade`, `plan_add`, `move_stop`, `usage`, `kill_switch`) |
| NAV accounting | performance net of deposits and withdrawals | `desk/core.py` (`sync_flows`, `nav`, `peak_nav`) |
| Judgement gates | rules that need a *written* reason to break | `desk/cli.py` (`_plan`): `--low-rr`, `--noise-ok`, `--same-bet` |
| Tools | the numbers | `desk/scout.py`, `desk/brief.py`, `desk/levels.py`, `desk/odds.py`, `desk/book.py` |
| Watcher | waking the desk between councils | `watcher/watch.py` (GitHub Actions, ~10 min) |

Rule of thumb: if breaking it could blow up the account, it is a cap in code. If breaking it is sometimes right, it
is a gate that demands a reason (journaled with the trade). Everything else is the firm's judgement.

## Cadence: one council a day, an EVENT council when it matters
One scheduled session a weekday at 12:40 New York time (the morning's open has settled, the afternoon is left to
act). `desk status` prints the AGENDA line that says which council it runs (`desk/session.py` `agenda`), from the
decision headers in `journal/decisions.md`:

| AGENDA | When | Depth |
|---|---|---|
| BUILD | the desk holds nothing of its own (no holding, no resting entry) | 8–9 members, floor ~45 min |
| PORTFOLIO DEEP | the week's first council | 8–9 members, floor ~45 min: every holding re-underwritten as if new |
| PORTFOLIO QUICK | the other weekdays | 6 members, floor ~30 min |
| DONE | a PORTFOLIO/BUILD header already carries today's New York date | a scheduled session skips |
| EVENT | the watcher fires it, any hour | 3 members (Risk, Technician, the holding's sponsor), floor ~15 min; the book only |

`clock start` (takes the session lock) -> `status` (reconcile orders, sync closed trades and cash flows, kill switch,
protect naked positions, time stops, review dates, the AGENDA; stop here if PAUSED or DONE) -> scout + brief + book +
levels + one batch of catalyst searches -> opening statements (all members, parallel) -> **the conversation**
(holdings first) -> PM decides -> `clock stop` -> journal + transcript -> re-quote -> act -> mark, notes, push,
`clock done` -> phone summary -> painting. Hard stop 60 min. The lock lives in the project files
(`desk-state/session.lock.json`, 50 min; every `clock lap` and the decision push it forward, and `clock done` releases
it right after the journal push): a scheduled run that finds it held stops at once, a watcher-fired run handles only
the book. Two councils never decide at the same time.
The summary goes out right after trading; the painting follows as its own message. The painter has a hard 15-min
deadline: `desk sketch --wait` files whatever drawing is on disk at that minute, with the title and caption from the
painter's `.desk_sketch.json`, so a slow painting can never delay the summary.

Why one council: the hourly desk (2026-12-03) re-decided the same book every hour and sat ~0.3x net long while
paying fees to stand still; the two-team split that followed (a portfolio half plus a tactical half trading minutes
to days) still spent most of its sessions on short trades with no proven edge. A book held for weeks earns the trend
and the diversification, one council a day is enough to keep it the best book we can defend, and the watcher covers
the moments that cannot wait for tomorrow. João, 2026-12-04: "only one council from now on, only once per day,
unless the market moves a lot ... the objective of the council is to have the best possible portfolio to beat the
market."

## The council is a meeting
Each member is a separate Claude agent with its own persona brief, context and tools, kept alive for the whole
meeting (SendMessage by name; fallback: re-launch with the transcript). The PM chairs one shared transcript
(`journal/debates/`) with an agenda board: every holding, order, challenger and the dial is an item that moves
LIVE -> AGREED | KILLED. Holdings come first; a holding defaults to HOLD and a challenger must name the incumbent it
beats (a clearly higher multi-week score AND a thesis that survives the Short-seller). Each turn, every member sees
what was said since its last turn and answers by name: replies, challenges, questions (ASK), new or modified ideas
(PROPOSE, with role and weight), and a STANCE per item (HOLD / ADD / TRIM / EXIT / TAKE / MODIFY / PASS / BLOCK; a
BLOCK must cite evidence). The meeting ends at consensus, after two turns that change nothing, or when `desk clock
lap` says close. The PM executes the consensus unless he writes why not.

## The book (`desk/core.py`, João 2026-12-04 02:21 UTC)
| | |
|---|---|
| capital | the whole NAV |
| roles | `core` (the index dial, XYZ100 by default), `theme` (a conviction in a different bet) |
| exposure | net long 1.1–1.3x of NAV (`BAND`, advisory: under it needs a written regime argument); gross ≤1.3x after any entry or add (`MAX_GROSS_X`, enforced) |
| leverage | each position on its own isolated margin at 2x by default (`DEFAULT_LEVERAGE`), ≤5x (`MAX_LEVERAGE`) |
| slots | 6, resting entries included (`MAX_POSITIONS`): the core + up to five themes |
| risk at its stops | ≤5% of NAV at any one stop (`MAX_RISK_PCT`), ≤30% at all of them together (`MAX_BOOK_RISK_PCT`) |
| stops | one exchange-side disaster stop per holding, where its thesis is dead, well inside liquidation; no take-profits |
| the guard | the drawdown ladder (−15% from the NAV peak: halve every holding; −25%: the core index only) and the −40% kill line; the watcher wakes an EVENT council at each line |
| horizons | 2 to 26 weeks (`HOLD_H`); a theme is closed at 26 weeks, the core is only flagged for re-underwriting |
| funding in the risk | the horizon's funding at today's rate, at most 4 weeks of it (`FUNDING_RISK_MAX_H`) |

João's "1.1–1.3x leverage" is read as the **book's** exposure. Hyperliquid's leverage setting is a whole number per
position, and 1x could not carry a book above 1.0x of NAV, so the exchange setting only sets each position's margin
(2x leaves cash for the others) and the band is measured across the book: `desk book` and `desk status` print one
PORTFOLIO line (net exposure vs the band, gross vs its cap, risk at the stops vs 30%, slots, open P&L, the record),
and `desk mark` logs NAV vs the QQQ proxy, exposure and P&L (`equity.csv`).
A position with no open journal row is João's (`[MANUAL]`): the desk doesn't manage it, but it uses the account's
slots, exposure and risk room and blocks its coin (Hyperliquid nets one position per coin).

## The portfolio's shape (`desk/book.py`)
- **core** = the beta dial (XYZ100 by default; SP500 or a smaller weight when the regime says so), **theme** = a
  multi-week conviction in a different bet. Every entry carries its role, sponsor, thesis, invalidation and review
  date in the journal.
- **Most of the money invested at all times**: net long 1.1–1.3x of NAV. Under the band needs a written argument (a
  book that owns less than the benchmark cannot beat it in a rising market); flat needs the argument and the
  condition that ends it. Over the band is trimmed at the next council.
- **Sizing by weight** (`--weight`, notional/NAV): the weight sets the size, the stop sets the risk, and the desk
  refuses a weight that would lose more than 5% at its stop or take gross past 1.3x, printing the largest weight that
  fits.
- **Different bets**: a cluster map (`core.CLUSTER`), beta and correlation to XYZ100 on daily returns (90 days, the
  horizon the book holds for), signed co-movement between legs (long A + short B that move together = a hedge). One
  bet carries at most 5% at its stops, however many tickers express it (gate: `--same-bet`).
- `desk book` also prints the book's ex-ante weekly volatility next to XYZ100's (the drawdown half of the win
  condition) and the funding it pays or earns per week.

## Finding holdings (`desk/scout.py`)
Two calls per liquid market: up to 300 daily bars (the PORTFOLIO VIEW; on 24/7 perps a daily bar is a calendar day)
and 21 days of hourly bars (the SHORT-TERM VIEW). Portfolio factors: 1/3/6-month returns, the multi-week score =
vol-normalised momentum (1m 20%, 3m 40%, 6m skipping the last week 40%) + trend (price vs 50-day, 50- vs 100-day) / 4
+ carry (funding a long earns per week, in weekly sds), distance from the high, weekly vol, daily beta and
correlation to XYZ100, funding % per week. Tables: top longs, shorts/hedges, best long per cluster, DIVERSIFIERS
(|corr| < 0.4 with a positive score). The score ranks; the council decides. The SHORT-TERM VIEW keeps the hourly
tape in sight (the benchmark, shocks, funding), and the BOOK review prints each holding's weight, P&L, R, the stop's
noise odds over the time left, review date, carry and today's score (the incumbent's hurdle).

## Stops for weeks (`desk/levels.py`)
The structure a stop must survive grows with the horizon (`levels.frames`); for 2 weeks and beyond: daily swings, a
90-day 4-hour volume profile and daily ATR, where a single daily swing low counts as structure. Then: past the pool,
past the volume node that defends it, past any second pool behind it, plus a buffer; never just in front of a further
pool. The perps have only ~4 months of history, so the cash index's or the stock's older lows are checked too. The
report prints what 0.25x/0.5x/1x weights lose at that stop and the largest weight inside the 5% cap.

## The market brief (`desk/brief.py`)
One page per session, so the firm argues about the same facts: regime (8 indices, VIX 9d/1m/3m + VVIX + MOVE, the
curve, dollar, gold/oil/copper/bitcoin, credit, 15 sector ETFs ranked by 1m), a fear/greed gauge (mean of 1y
percentiles; each part printed), perp positioning (funding, OI change since the last brief, premium to the
underlying), the week's US macro releases and the universe's earnings for 14 days (a holding that reports inside its
horizon carries a gap its stop cannot stop), Nasdaq analyst data for the names in focus (the book, the multi-week
leaders and laggards, shocks), news in three layers and every name's history from 4h to 1y. Sources: Hyperliquid,
Yahoo Finance charts/headlines, Nasdaq; all public and keyless. A failed source prints "unavailable"; the brief never
blocks a session.

## One holding's life
1. **Plan** (`plan_trade`): pause and kill switch, mandate scope, the role (core or theme), a horizon of 2–26 weeks,
   one position per coin (João's own positions included), 6 slots (resting entries included), liquidity/spread
   floors, stop/TP on the right side, the drawdown ladder (halves weight and risk; at −25% only the core index).
2. **Size**: loss per unit = stop distance + 2 × fee + stop slippage (20 bp in US cash hours, 40 bp outside) + the
   funding we would pay over the horizon (at most 4 weeks). By weight: size = weight × NAV / price, refused if that
   loses > 5%. Capped by gross 1.3x of NAV and the 30% at all stops.
3. **Leverage**: 2x isolated by default; it only sets margin, but a wide stop can sit past liquidation, so leverage
   steps down until liquidation is ≥2 stop-distances away.
4. **Gates**: R:R < 1 refused without `--low-rr`; a stop that noise touches ≥70% of the time inside the horizon
   refused without `--noise-ok`; > 5% in one bet refused without `--same-bet`. The ODDS line prints the numbers.
5. **Execute**: IOC entry, then exchange-side stop (+TP). If the stop can't be placed, flatten. Limit entries rest
   GTC with the stop/TP attached as children (`normalTpsl`).
6. **Rebalance**: `desk add` checks the whole position after the add at its live stop (5% cap, the book's 30%, gross
   1.3x, liquidation distance; leverage steps down if needed), buys IOC, places the stop for the whole new size, then
   cancels the old one; if the new stop fails, the added part is sold back. `desk trim` sells reduce-only and
   re-places the stop at the smaller size (the old reduce-only stop still covers it if that fails).
7. **Review**: at its review date (default 1 week) `desk status` prints REVIEW DUE; past its horizon, HORIZON. The
   council re-underwrites it as if new (would we buy it here, today, at this weight?) and records it with `desk
   review COIN --next 1w [--horizon 8w] --why ".."`. At 26 weeks a theme is closed; the core is flagged instead.
8. **Manage**: `desk stop` places the new stop *before* cancelling the old (never naked), and the 5% cap applies to
   moved stops too. `desk close` cancels the stop only after the position is confirmed flat.
9. **Safety net** (`status`/`orders`): any position not fully covered by a *live* stop gets one. A partly filled
   entry's remainder is cancelled first.
10. **Watcher** (every ~10 min): NAKED (stop coverage < position), LIMIT FILLED, −0.6R on a desk holding (decide
   before the stop does), and 4-sigma 15-minute moves in a holding or the index (deferred while the daily council
   sits, weekdays 12:40–13:50 ET), and NAV crossing a ladder line (−15% or −25% from its peak, NAV 0.60; NAV =
   equity / the journal's units; once per line, re-armed after a 3-point recovery). Each fires an EVENT council.
   While the desk is paused or locked (it reads `journal/state.json` and `journal/trades.jsonl` from the journal
   branch), market moves wake nobody; book events still do (of the ladder, only the kill line, which `desk status`
   enforces even on a paused desk).

## NAV: deposits and withdrawals are not performance (`core.sync_flows`)
The fund keeps units. At the start units = equity (NAV 1.0). `desk status`/`mark` read Hyperliquid's non-funding
ledger since the last check; each deposit, withdrawal (with its fee) or transfer in/out buys or redeems units at
the NAV of that moment (equity from the portfolio history just before it). Performance, the NAV peak, the drawdown
ladder and the kill switch all run on NAV, so João's withdrawal can never read as a loss (or a deposit as a gain),
and the kill line in dollars moves with the units. A failed ledger read changes nothing and never blocks a session.
`equity.csv` logs equity, units, NAV, flows, the benchmark, alpha, drawdowns, net/gross exposure and P&L.
The desk was re-based flat at 2026-12-04 02:26 UTC (NAV 1.0 = $97.21, XYZ100 27,419.5); earlier periods are kept in
`state.json` `prior_periods`.

## The odds model (`desk/odds.py`)
Null hypothesis: a driftless random walk with the name's own realised vol (max of hourly-scaled and daily-bar vol).
- P(stop touched within H) = 2(1 − Φ(d / σ√H)). Noise-only stops are how small accounts get farmed.
- P(TP before stop | no edge) = d_stop / (d_stop + d_tp); breakeven hit rate adds costs.
Over weeks σ√H is large: the trade-off between a wide stop with a small weight and a tighter stop with a real touch
probability is the firm's to argue, with numbers. Worked, 2026-12-04: XYZ100's 30-day daily sd 2.26% -> ~17% over 8
weeks, so a stop 7% away is touched by noise alone ~68% of the time inside 8 weeks. Holding for months in this regime
means wide stops and the weight that fits them.

## How the design got here
| When | Design | Why it changed |
|---|---|---|
| 2026-12-03 | an hourly desk: trades of minutes to 7 days | re-decided the same book every hour, ~0.3x net long, fees to stand still |
| 2026-12-03 22:07 UTC | the portfolio switch: holdings of 1–8 weeks, one daily review, NAV units, `add`/`trim`, multi-week scout and stops | João then also wanted short trades |
| 2026-12-03 23:14 UTC | two teams: a portfolio half (1.3–2.0x of it) + a tactical half (5 minutes to 3 days, 6% at its stops), hourly + off-hours sessions | João, 2026-12-04 02:21 UTC: one portfolio, one council |
| 2026-12-04 02:21 UTC | **one portfolio, one council**: the whole NAV at net 1.1–1.3x, core + 2–5 themes held 2–26 weeks, one council a weekday + EVENT councils | (current) |

The one-council redesign (2026-12-04):
| Was | Now |
|---|---|
| Two teams (`core.TEAMS`), each with its own capital, notional cap, slots and risk budget | one book: `BAND`, `MAX_GROSS_X`, 6 slots, 5% per stop, 30% at all stops |
| 14% at all stops; stops beyond the weekly structure; a TP optional | 30% (João, 03:02 UTC); one far disaster stop at the thesis break, no take-profits; the watcher wakes an EVENT council at each ladder line |
| Roles `core`, `theme`, `tactical` | `core`, `theme`; `--horizon` 2–26 weeks (João: "few weeks to few months") |
| Portfolio net long 1.3–2.0x of its half; 5x total notional | net long 1.1–1.3x of the whole NAV; gross ≤1.3x enforced; 2x isolated per position |
| Hourly sessions in US hours + three off-hours sessions | one council a weekday at 12:40 ET; EVENT councils from the watcher |
| Holdings closed at 8 weeks | themes closed at 26 weeks; the core only flagged; `desk review` records each re-underwriting |
| Funding charged over the whole horizon | at most 4 weeks of it (holdings are re-underwritten, carry included, more often than that) |
| Scout TACTICAL VIEW (the hourly universe) | SHORT-TERM VIEW: the benchmark, shocks, funding |
| Watcher deferred market moves during the hourly window (9:40–16:40 ET) | during the daily council (12:40–13:50 ET) only |

## Fixed in the 2026-12-03 review (hourly desk)
| Was wrong | Now |
|---|---|
| Safety net counted a resting entry's attached child stop as live: a partial fill stayed naked, and the watcher never alerted | `live_stops` excludes children of open parents and checks size coverage (core + watcher) |
| `desk close` cancelled the stop even when the IOC close filled only partly | stop kept until the position is confirmed flat; retry with more slippage |
| `desk stop` cancelled the old stop, then placed the new one (naked gap; a glitch flattened the position) | new first, old cancelled after; a failure keeps the old stop |
| Moving a stop could breach the 5% loss cap | cap enforced on moved stops |
| A wide stop at 5x could sit beyond liquidation | leverage steps down (liquidation ≥ 2 stop-distances away) |
| Funding ignored in risk (SKHX longs paid ~10 bp/h ≈ 2.4%/day) | funding counted in the loss at the stop |
| Fee model 9 bp/side vs 0.9 bp measured | 2 bp/side + 20 bp stop slippage, from our own fills |
| `desk levels` ATR shrank overnight (last 14 h only), tightening stops when the book is thinnest | ATR floored at the window's average |
| No test of whether a stop survives normal noise (the real SKHX failure) | ODDS line + noise gate; `levels --horizon` |
| Holding period not enforced; horizon free text | `--horizon` required and parsed; time stops |
| Two sessions could trade at once and collide on push | session lock; push-conflict and event-session rules |
| Firm acts on 20-minute-old prices | re-quote and re-level before each order |
| A dry-run `desk close` closed the live journal row; the smoke test ran against the real journal | dry runs only touch paper rows; the smoke test runs on a throwaway journal (`DESK_JOURNAL`) |

## Caps and where they come from
- **João, 2026-12-04 02:21 UTC**: one portfolio of mid-to-long-term holdings ("few weeks to few months": 2–26 weeks
  in code), most of the money invested at all times at 1.1–1.3x (net long 1.1–1.3x of NAV, gross ≤1.3x enforced),
  one council a day plus event councils.
- **João, 2026-12-04 03:02 UTC**: 30% of NAV at all stops ("raise to even more, like 30% or more"; was 14%), and
  stops "only very far": one disaster stop per holding where its thesis is dead, no take-profits. A full stop-out
  (30%, plus gaps) stays clear of the −40% kill line; more would let one bad week lock the desk.
- **João, 2026-12-03**: 5% at any one stop, 5x, isolated margin, the drawdown ladder (from the NAV peak: at −15%
  every new risk % and weight is halved and every holding trimmed to half; at −25% only core index trades, XYZ100 or
  SP500) and the −40% kill switch.
- **The desk's reading of the design** (told to João on 2026-12-04): 6 slots (the core + up to five themes), 2x
  isolated per position, funding charged for at most 4 weeks. With far stops the 5% per position binds before the
  30%: a stop 12% away fits ~0.38x, 20% away ~0.24x, so the band is reached with more holdings, not bigger ones.

## Known limits (honest)
- The watcher can't cancel (no key in CI) and GitHub cron can lag 10+ min: exchange-side stops are the only guard
  that acts by itself. The ladder's trims are made by an EVENT council, so they land 10–30 minutes after the line is
  crossed, at whatever price the market then offers; with far stops, a fast crash can take NAV well past −15% first.
- A stop cannot stop a gap: weekend and earnings gaps on stock perps can fill a stop far through it. Size holdings
  that report inside their horizon for the gap, not the stop.
- Odds assume no drift and no gaps; the multi-week score is a ranking, not a forecast.
- Funding changes every hour; the risk check charges today's rate for at most 4 weeks, and the council re-judges the
  carry at every review.
- Conditional invalidations ("exit on a daily close below X") are only checked at the next council.
- No scheduled council on weekends: the perps trade 24/7, so a weekend shock reaches the book only through the stops
  and the watcher's EVENT council.
- The watcher's council window mirrors the scheduled task by hand (`COUNCIL_ET` in `watcher/watch.py`); keep them in
  sync.
- The perps have only ~4 months of history: daily-bar stats (6-month momentum, 90-day correlations) are short, and
  stops need the cash index's or the stock's older lows.
