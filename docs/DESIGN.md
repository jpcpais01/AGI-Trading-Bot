# Desk design: what it does and why

A ~$97 discretionary desk on Hyperliquid equity perps (trade.xyz `xyz:` dex) running **one portfolio with one
council**. Claude is the PM; the code is the risk desk and the tools. Win condition, fixed upfront: beat buy-and-hold
QQQ (proxy `xyz:XYZ100`) after fees, with a smaller max drawdown (and João's own book: "You'll be competing against
me"). Since 2026-12-04 (João) the whole NAV is one book of mid-to-long-term holdings (2–3 ETFs, the core index among
them, and 6–12 stocks, held 2 to 26 weeks), net long 1.5–1.7x of NAV, each holding's leverage set by its stop, built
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
| Forecast record | every member's base/bear cases vs QQQ, scored when they mature | `desk/forecast.py` (`journal/forecasts.jsonl`) |
| Watcher | waking the desk between councils | `watcher/watch.py` (every 10 min on João's server, `watcher/server.py`) |

Rule of thumb: if breaking it could blow up the account, it is a cap in code. If breaking it is sometimes right, it
is a gate that demands a reason (journaled with the trade). Everything else is the firm's judgement.

## Cadence: one council a day, an EVENT council when it matters
One scheduled session a weekday at 12:40 New York time (the morning's open has settled, the afternoon is left to
act). `desk status` prints the AGENDA line that says which council it runs (`desk/session.py` `agenda`), from the
decision headers in `journal/decisions.md`:

| AGENDA | When | Depth |
|---|---|---|
| BUILD | the desk holds nothing of its own (no holding, no resting entry) | 9 members + the Researcher, floor ~45 min |
| PORTFOLIO DEEP | the week's first council | 9 members + the Researcher, floor ~45 min: every holding re-underwritten as if new, the forecasts scored |
| PORTFOLIO QUICK | the other weekdays | 7 members + the Researcher, floor ~30 min: fills free slots, swaps at most one incumbent |
| DONE | a PORTFOLIO/BUILD header already carries today's New York date | a scheduled session skips |
| EVENT | the watcher fires it, any hour | 3 members (Risk, Technician, the holding's sponsor), floor ~15 min; the book only |

`clock start` (takes the session lock) -> `status` (reconcile orders, sync closed trades and cash flows, kill switch,
protect naked positions, time stops, review dates, the AGENDA; stop here if PAUSED or DONE) -> scout + brief + book +
levels + forecast score -> the Researcher's fact cards -> blind opening statements (all members, parallel) -> the
reveal (scout + levels) -> **the conversation** (holdings first; duels and red-team turns) -> closing round (STANCE
and FORECAST) -> PM decides -> `clock stop` -> journal + transcript -> forecasts logged -> re-quote -> act -> mark,
notes, push,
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
meeting (SendMessage by name; fallback: re-launch with the transcript). Every brief opens with the creed (top of
`prompts/council.md`). The PM chairs one shared transcript (`journal/debates/`) with an agenda board: every holding,
order, challenger and the dial is an item that moves LIVE -> AGREED | KILLED, with the room's expected excess return
vs QQQ (E[xs], from the FORECAST lines). Holdings come first; a holding defaults to HOLD; a challenger names the
incumbent it beats or the free slot it fills. Each turn, every member sees what was said since its last turn and
answers by name: replies, challenges, questions (ASK), new or modified ideas (PROPOSE, with role, weight and stop),
a FORECAST per name it argues, and a STANCE per item (HOLD / ADD / TRIM / EXIT / TAKE / MODIFY / PASS / BLOCK; a
BLOCK must cite evidence). The PM executes the consensus unless he writes why not, ranks new ideas by E[xs] per unit
of risk, and quotes every overruled member's best line word for word.

What makes it a real debate, not a pipeline (learned on 2026-12-04, when every name discussed came off the scout's
printout and every member, the Short-seller included, wanted the same two names from the first statement):
- **A Research desk first.** The Researcher (not a voting member) turns ~12 searches into sourced, dated fact cards:
  the holdings, the shocks, one name per frontier cluster, the Fed and the week's macro. The room argues from the
  same facts, and a wrong fact is visible.
- **Blind openings.** Members first say what THEY think is worth owning, from the facts, the book and their own
  knowledge; the scout's ranking and the levels are revealed only after, to test them.
- **Duels and red teams.** A contested item becomes a duel (the two members who disagree most answer each other
  until one concedes, a third member's fact settles it, or the chair rules after three exchanges); an item everyone
  agrees on gets one red-team turn. The floor never closes on an unanswered objection.
- **Forecasts on the record.** The closing round's FORECAST lines (base and bear cases vs QQQ, with probabilities)
  are logged with the prices of the day (`desk forecast add`) and scored when they mature (`desk forecast score`):
  the Reviewer reports whose judgement has been right, so the desk can weigh it.

## The book (`desk/core.py`, João 2026-12-04)
| | |
|---|---|
| capital | the whole NAV |
| roles | `core` (the index dial, XYZ100 by default), `theme` (everything else: sector or country ETFs and stocks, each a different bet) |
| shape | 2–3 ETFs (the core among them) + 6–12 stocks (`COMPOSITION`, advisory: a miss is argued in writing; `desk book` prints the mix) |
| exposure | net long 1.5–1.7x of NAV (`BAND`, advisory: under it needs a written regime argument); gross ≤1.7x after any entry or add (`MAX_GROSS_X`, enforced) |
| leverage | follows the stop: the highest, up to 2x (`DEFAULT_LEVERAGE`, `--lev`, ≤5x `MAX_LEVERAGE`), at which the stop sits ≤90% of the way to liquidation (`LIQ_STOP_FRAC`, `lev_for_stop`) |
| margin | ≤95% of NAV, positions and resting entries (`MARGIN_MAX`) |
| slots | 15, resting entries included (`MAX_POSITIONS`) |
| risk at thesis stops | ≤5% of NAV at any one (`MAX_RISK_PCT`), ≤30% at all of them together (`MAX_BOOK_RISK_PCT`) |
| disaster stops | the core indices (XYZ100, SP500; `CORE_COINS`) may carry one near liquidation (`--stop liq`; ≥75% of the way there counts, `DISASTER_FRAC`), outside the 5% and 30% caps; together ≤1.0x of NAV (`MAX_CORE_X`) |
| one bet | ≤8% of NAV at its stops, however many tickers express it (`book.CLUSTER_MAX_PCT`; gate `--same-bet`) |
| the guard | the drawdown ladder (−15% from the NAV peak: halve every holding; −25%: the core index only) and the −40% kill line; the watcher wakes an EVENT council at each line |
| horizons | 2 to 26 weeks (`HOLD_H`); a theme is closed at 26 weeks, the core is only flagged for re-underwriting |
| funding in the risk | the 7-day average rate (`funding_avg`, from `fundingHistory`), for the horizon, at most 4 weeks of it (`FUNDING_RISK_MAX_H`) |

**Why the leverage follows the stop.** Hyperliquid's leverage setting is a whole number per position, on isolated
margin. With an exchange-side stop on every position, what a holding can lose is set by its stop and its size, not
by its leverage; the leverage only sets how much margin it ties up and where the exchange would liquidate it. Lower
leverage never makes a holding safer, it only makes the book smaller: at 1.6x of NAV with every stock at a flat 1.3x,
the margin alone would tie up about all of the account's equity. So each holding runs at the highest leverage (0.1 steps, at most
2x) at which its stop sits at most 90% of the way from entry to liquidation: liquidation is always beyond the stop,
with room for the stop's slippage. `desk open` sets the exchange leverage to the next whole number, buys, places the
stop, then adds isolated margin (`update_isolated_margin`) until the position sits at that leverage; if the top-up
fails, the position is closed at once (at the whole number its liquidation could sit inside the stop). A limit entry
rests at the whole number below (more margin, no top-up). A stop 30% away runs at 2x, 45% at ~1.8x, 55% at ~1.5x,
85% at 1x; further than that is refused. This is João's "ETFs at 2x, Moderna at 1.3x" in one rule: the index's stop
can sit far at 2x, a volatile stock's far stop forces its leverage down.

**Why disaster stops only on the core index.** João (06:12 UTC): stops "almost just near the liquidation". For the
Nasdaq-100 or the S&P 500 a stop ~43% below entry is a stop for the end of the world; the ladder (−15% NAV: halve
everything) and the kill line (NAV 0.60) act long before it, so the core is sized by the dial, not by a stop, and its
stop sits outside the 5% and 30% caps. `MAX_CORE_X` (1.0x of NAV) bounds what that can cost. A stock or a sector ETF
can lose 40% on its own story with the market flat: they keep thesis stops, inside the caps (`--stop liq` on a stock
places its stop near liquidation, but it counts in full in the 5% and 30% caps).

`desk book` and `desk status` print one PORTFOLIO line (net exposure vs the band, gross vs its cap, risk at the
thesis stops vs 30%, the disaster stops, margin vs 95%, the ETF/stock mix, slots, open P&L, the record), and
`desk mark` logs NAV vs the QQQ proxy, exposure and P&L (`equity.csv`). `desk chart` (read-only) draws NAV since the
start against the XYZ100, SP500, DRAM (memory), XLE (energy) and XBI (biotech: Hyperliquid lists no broad health-care
ETF) perps, from Hyperliquid's account-value history with every cash flow taken out; a daily task posts it.
A position with no open journal row is João's (`[MANUAL]`): the desk doesn't manage it, but it uses the account's
slots, exposure, margin and risk room and blocks its coin (Hyperliquid nets one position per coin).

## The portfolio's shape (`desk/book.py`)
- **core** = the beta dial (XYZ100 by default; SP500 or a smaller weight when the regime says so; ~0.5–0.9x of NAV),
  **theme** = a multi-week conviction in a different bet (a sector or country ETF ~0.1–0.25x, a stock 0.06–0.2x).
  Every entry carries its role, sponsor, thesis, invalidation and review date in the journal.
- **Most of the money invested at all times**: net long 1.5–1.7x of NAV, counted on fills. Under the band needs a
  written argument (a book that owns less than the benchmark cannot beat it in a rising market); flat needs the
  argument and the condition that ends it. Over the band is trimmed at the next council.
- **Sizing by weight** (`--weight`, notional/NAV): the weight sets the size, the stop sets the risk and the
  leverage, and the desk refuses a weight that would lose more than 5% at a thesis stop, take gross past 1.7x, the
  thesis stops past 30% or the margin past 95%, printing the largest weight that fits. A typical book: XYZ100 0.70x
  (disaster stop) + one sector ETF 0.15x + 8 stocks at ~0.10x = 1.65x of NAV, ~27% at the thesis stops, ~85% margin.
- **Different bets**: a cluster map (`core.CLUSTER`, the frontier clusters included: robotics/autonomy, space,
  quantum, power/nuclear, biotech, AI compute, China AI), beta to XYZ100 and correlations on daily returns. The
  correlations use the underlying's 1-year daily closes (Yahoo) when both names and the index have them, the perps'
  own short history otherwise. Two names are one bet when they share a cluster and a direction, or when their
  residual correlation (beyond the index: each name's daily return minus its beta times the index's) is ≥0.6: raw
  correlation calls every tech name the same bet because they all move with the Nasdaq. Long A + short B that move
  together is a hedge. One bet carries at most 8% at its stops (gate: `--same-bet`); the core index is the dial, never
  a bet.
- `desk book` also prints the book's ex-ante weekly volatility next to XYZ100's (the drawdown half of the win
  condition), the net index beta, and the funding it pays or earns per week (7-day average).

## Finding holdings (`desk/scout.py`)
Two calls per liquid market: up to 300 daily bars (the PORTFOLIO VIEW; on 24/7 perps a daily bar is a calendar day)
and 21 days of hourly bars (the SHORT-TERM VIEW). Portfolio factors: 1/3/6-month returns, the multi-week score =
vol-normalised momentum (1m 20%, 3m 40%, 6m skipping the last week 40%) + trend (price vs 50-day, 50- vs 100-day) / 4
+ carry (funding a long earns per week, in weekly sds), distance from the high, weekly vol, daily beta and
correlation to XYZ100, funding % per week (the 7-day average, `core.funding_avg`, not the hour's print). Tables: top longs, shorts/hedges, best long per cluster, DIVERSIFIERS
(|corr| < 0.4 with a positive score). The score ranks; the council decides. The SHORT-TERM VIEW keeps the hourly
tape in sight (the benchmark, shocks, funding), and the BOOK review prints each holding's weight, P&L, R, the stop's
noise odds over the time left, review date, carry and today's score (the incumbent's hurdle).

## Stops for weeks (`desk/levels.py`)
The structure a stop must survive grows with the horizon (`levels.frames`); for 2 weeks and beyond: daily swings, a
90-day 4-hour volume profile and daily ATR, where a single daily swing low counts as structure. Then: past the pool,
past the volume node that defends it, past any second pool behind it, plus a buffer; never just in front of a further
pool. The perps have only a few months of history, so `levels.cash_levels` adds the THESIS-BREAK LEVELS from the
underlying's 2-year daily history (Yahoo): the 52-week and 2-year lows, the 100- and 200-day averages and up to four
weekly swing lows below the price, plus the core's disaster stop, each with its distance, the leverage a stop there
needs and the largest weight the 5% cap allows there. The report also prints what 0.25x/0.5x/1x weights lose at the
suggested stop and the largest weight inside the 5% cap.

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
   one position per coin (João's own positions included), 15 slots (resting entries included), liquidity/spread
   floors, stop/TP on the right side, the drawdown ladder (halves weight and risk; at −25% only the core index).
2. **Leverage**: from the stop (`lev_for_stop`): the highest, in 0.1 steps up to `--lev` (2 by default), at which the
   stop sits ≤90% of the way to liquidation; refused if even 1x cannot hold it. `--stop liq` (the core index only)
   puts the stop 90% of the way to liquidation at that leverage: a disaster stop.
3. **Size**: loss per unit = stop distance + 2 × fee + stop slippage (20 bp in US cash hours, 40 bp outside) + the
   funding we would pay over the horizon (the 7-day average rate, at most 4 weeks). By weight: size = weight × NAV /
   price, refused if a thesis stop would lose > 5%. Capped by gross 1.7x of NAV, the 30% at all thesis stops, the
   core indices' 1.0x of NAV and margin at 95% of NAV (each position's margin = notional / its leverage).
4. **Gates**: R:R < 1 refused without `--low-rr`; a stop that noise touches ≥70% of the time inside the horizon
   refused without `--noise-ok`; > 8% in one bet refused without `--same-bet`. The ODDS line prints the numbers, the
   LEVERAGE line the leverage, the margin and the liquidation price.
5. **Execute**: the exchange leverage is set to the next whole number, then the IOC entry, then the exchange-side
   stop (+TP), then the isolated margin top-up to the planned leverage. If the stop or the top-up fails, flatten.
   Limit entries rest GTC at the whole number below the planned leverage, with the stop/TP attached as children
   (`normalTpsl`).
6. **Rebalance**: `desk add` checks the whole position after the add at its live stop (5% cap, the book's 30%, gross
   1.7x, margin, the stop's place vs liquidation; the leverage only ever comes down), buys IOC, places the stop for
   the whole new size, cancels the old one, then tops up the margin; if the new stop fails, the added part is sold
   back. `desk trim` sells reduce-only and re-places the stop at the smaller size (the old reduce-only stop still
   covers it if that fails).
7. **Review**: at its review date (default 1 week) `desk status` prints REVIEW DUE; past its horizon, HORIZON. The
   council re-underwrites it as if new (would we buy it here, today, at this weight?) and records it with `desk
   review COIN --next 1w [--horizon 8w] --why ".."`. At 26 weeks a theme is closed; the core is flagged instead.
8. **Manage**: `desk stop` places the new stop *before* cancelling the old (never naked), the 5% cap applies to
   moved thesis stops too, and a stop may never move past 90% of the way to the position's liquidation price
   (`--stop liq` moves the core's to exactly there). `desk close` cancels the stop only after the position is confirmed flat.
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
When João resets the desk it is re-based flat (`desk init --force`: NAV 1.0, the equity and XYZ100 at that moment,
in `state.json`); earlier periods are summarised in `state.json` `prior_periods` and their files archived under
`journal/archive/`.

## The odds model (`desk/odds.py`)
Null hypothesis: a driftless random walk with the name's own realised vol: the max of hourly-scaled and 30-day
daily-bar vol for horizons under a week; for a week or more, the 30-day daily vol blended with the underlying's 1-year
daily vol (`sqrt(0.5 sd_30d^2 + 0.5 sd_1y^2)`, the 1-year sd from Yahoo's trading days scaled to calendar days). Vol
mean-reverts: on 2026-12-04 the 30-day vol ran ~2x the year's (XYZ100 2.27% vs 1.23% a day, NVDA 5.8% vs 2.6%), and
pricing an 8-week stop off that month alone pushed every stop out and shrank every size.
- P(stop touched within H) = 2(1 − Φ(d / σ√H)). Noise-only stops are how small accounts get farmed.
- P(TP before stop | no edge) = d_stop / (d_stop + d_tp); breakeven hit rate adds costs.
Over weeks σ√H is large: the trade-off between a wide stop with a small weight and a tighter stop with a real touch
probability is the firm's to argue, with numbers. Worked, 2026-12-04: XYZ100's blended daily sd ~1.8% -> ~14% over
8 weeks, so a stop 7% away is touched by noise alone ~60% of the time inside 8 weeks. Holding for months means wide
stops and the weight that fits them.

## How the design got here
| When | Design | Why it changed |
|---|---|---|
| 2026-12-03 | an hourly desk: trades of minutes to 7 days | re-decided the same book every hour, ~0.3x net long, fees to stand still |
| 2026-12-03 22:07 UTC | the portfolio switch: holdings of 1–8 weeks, one daily review, NAV units, `add`/`trim`, multi-week scout and stops | João then also wanted short trades |
| 2026-12-03 23:14 UTC | two teams: a portfolio half (1.3–2.0x of it) + a tactical half (5 minutes to 3 days, 6% at its stops), hourly + off-hours sessions | João, 2026-12-04 02:21 UTC: one portfolio, one council |
| 2026-12-04 02:21 UTC | one portfolio, one council: the whole NAV at net 1.1–1.3x, core + 4–5 themes held 2–26 weeks, one council a weekday + EVENT councils | João (06:10–06:16 UTC): bolder, broader, more exposure, leverage by type, "You'll be competing against me" |
| 2026-12-04 06:16 UTC | **the same council, a bolder book**: net 1.5–1.7x, 2–3 ETFs + 6–12 stocks, leverage follows the stop, disaster stops on the core index, the frontier Analyst, a Research desk, blind openings and scored forecasts | (current) |

The bolder book (2026-12-04 06:16 UTC; the desk was re-based from cash after it):
| Was | Now |
|---|---|
| net long 1.1–1.3x; gross ≤1.3x | net long 1.5–1.7x; gross ≤1.7x |
| core + 4–5 themes; 6 slots | 2–3 ETFs + 6–12 stocks; 15 slots |
| 2x isolated on every position, stepped down until liquidation was ≥2 stop-distances away | leverage follows the stop: the highest up to 2x at which the stop sits ≤90% of the way to liquidation (margin topped up after the fill) |
| every stop a thesis stop inside the 5% and 30% caps | the core index may carry a disaster stop near liquidation, outside those caps (≤1.0x of NAV); margin ≤95% of NAV |
| one bet ≤5% at its stops, judged on raw correlation of the perps' ~4 months | one bet ≤8%, judged on residual correlation (beyond the index) of the underlyings' 1-year closes |
| funding at the hour's rate; noise odds from the last 30 days' vol | the 7-day average funding; 30-day vol blended with the 1-year vol for holds of a week or more |
| members opened from the scout's ranking; QUICK: 6 members, one change of holding | a Research desk's sourced fact cards, blind openings, the reveal, duels and red-team turns, a closing round; QUICK: 7 members (the Quant), fills free slots, swaps at most one incumbent; DEEP/BUILD: 9 (the frontier Analyst) |
| no record of who was right | every member's FORECAST vs QQQ logged and scored (`desk forecast`) |
| `desk levels` from the perp's history only | THESIS-BREAK LEVELS from the underlying's 2-year history |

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
- **João, 2026-12-04 06:10–06:16 UTC**: "Aim for 2-3 ETFs and 6-12 stocks", "Let's use 1.5x-1.7x" (net long
  1.5–1.7x of NAV, gross ≤1.7x enforced), stops "almost just near the liquidation", "ETFs can be 2x xyz100 for
  example, but moderna maybe should be 1.3x", and "You'll be competing against me". He asked the desk to check the 5%
  and 30% caps and report its choice: see "The desk's reading" below.
- **João, 2026-12-04 02:21 UTC**: one portfolio of mid-to-long-term holdings ("few weeks to few months": 2–26 weeks
  in code), most of the money invested at all times, one council a day plus event councils.
- **João, 2026-12-04 03:02 UTC**: 30% of NAV at all stops ("raise to even more, like 30% or more"; was 14%), and
  stops "only very far": one disaster stop per holding where its thesis is dead, no take-profits. A full stop-out
  (30%, plus gaps) stays clear of the −40% kill line; more would let one bad week lock the desk.
- **João, 2026-12-03**: 5% at any one stop, 5x, isolated margin, the drawdown ladder (from the NAV peak: at −15%
  every new risk % and weight is halved and every holding trimmed to half; at −25% only core index trades, XYZ100 or
  SP500) and the −40% kill switch.
- **The desk's reading of the design** (reported to João on 2026-12-04):
  - **5% per thesis stop and 30% at all of them: kept.** At 1.6x, 9 stocks at ~0.10x with stops 30–45% away put
    ~4–5% each and ~27% together at the stops: the caps fit the book João asked for. A full stop-out (~30%, plus
    gaps) still stays clear of the −40% kill line; more would let one bad month lock the desk.
  - **The core index's disaster stop sits outside them**, bounded instead by `MAX_CORE_X` (1.0x of NAV), the ladder
    and the kill line: counting a 43% stop on 0.7x of the Nasdaq as 30% of NAV "at risk" would leave no room for any
    stock, while the ladder halves the book at a ~9–10% index fall, long before that stop.
  - **Margin ≤95% of NAV**: the physical limit (isolated margin comes out of the account's equity), with a 5% buffer
    for fees and funding.
  - **One bet ≤8%** (was 5%): a frontier theme can be two names of one story at ~4% each; three is one too many.
  - 15 slots (2–3 ETFs + 6–12 stocks), funding charged for at most 4 weeks.

## Known limits (honest)
- The watcher can't cancel (no key in CI) and GitHub cron can lag 10+ min: exchange-side stops are the only guard
  that acts by itself. The ladder's trims are made by an EVENT council, so they land 10–30 minutes after the line is
  crossed, at whatever price the market then offers; with far stops, a fast crash can take NAV well past −15% first.
- A stop cannot stop a gap: weekend and earnings gaps on stock perps can fill a stop far through it. Size holdings
  that report inside their horizon for the gap, not the stop.
- Odds assume no drift and no gaps; the multi-week score is a ranking, not a forecast.
- Funding changes every hour; the risk check charges the 7-day average rate for at most 4 weeks, and the council
  re-judges the carry at every review.
- **The ladder sits closer at 1.6x.** −15% of NAV is a ~9–10% fall in the index for a book at 1.6x (it was ~12% at
  1.2x): a normal correction can halve the book. The ladder's lines are João's (hard caps); the desk flagged it to
  him with a suggestion (−20%/−30%), and until he decides, the council sizes so that the book it holds is the book it
  would want to halve there.
- **The leverage top-up is a second call.** A position opens at the whole-number leverage above the planned one and
  gets its margin topped up right after the stop is placed; if the top-up fails, the position is closed at once
  (at the whole number its liquidation could sit inside the stop). A limit entry avoids it by resting at the whole
  number below.
- **The names that listed in 2026** (SpaceX, Cerebras, Quantinuum, Unitree, Zhipu, MiniMax, CXMT) have months of
  history, not years: the 1-year vol, the residual correlations and the thesis-break levels fall back to the perp's
  own short history for them, and the council should treat their numbers as rough.
- Conditional invalidations ("exit on a daily close below X") are only checked at the next council.
- No scheduled council on weekends: the perps trade 24/7, so a weekend shock reaches the book only through the stops
  and the watcher's EVENT council.
- The watcher's council window mirrors the scheduled task by hand (`COUNCIL_ET` in `watcher/watch.py`); keep them in
  sync.
- The perps have only ~4 months of history: daily-bar stats (6-month momentum, 90-day correlations) are short; the
  book's correlations, the odds' 1-year vol and the thesis-break levels use the underlying's own history (Yahoo)
  where it exists.
- **Forecasts need time.** The forecast record starts empty and scores a forecast only at its horizon (2–26 weeks):
  for the first weeks there is nothing to weigh, and a few dozen matured forecasts are still noise.
