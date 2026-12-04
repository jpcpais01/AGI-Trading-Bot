# Desk design: what it does and why

A ~$90 discretionary desk on Hyperliquid equity perps (trade.xyz `xyz:` dex) with **two teams in one account**.
Claude is the PM; the code is the risk desk and the tools. Win condition, fixed upfront: beat buy-and-hold QQQ
(proxy `xyz:XYZ100`) after fees, with a smaller max drawdown. Since 2026-12-03 23:14 UTC (João) the **portfolio
team** holds a core and 2–4 different bets for 1–8 weeks on half the NAV (net long 1.3–2.0x of it) and is reviewed
once a weekday, and the **tactical team** trades minutes to 3 days on the other half inside its own risk budget.

## The split: judgement in prompts, safety in code
| Layer | Owns | Where |
|---|---|---|
| The councils (Claude agents, one per role; one council per team) | views, theses, a real debate | `prompts/council.md` |
| PM/CIO (the session) | the decision, the journal | `CLAUDE.md` |
| Risk engine | caps nobody can argue past, per team and for the account | `desk/core.py` (`TEAMS`, `plan_trade`, `plan_add`, `move_stop`, `kill_switch`) |
| NAV accounting | performance net of deposits and withdrawals | `desk/core.py` (`sync_flows`, `nav`, `peak_nav`) |
| Judgement gates | rules that need a *written* reason to break | `desk/cli.py` (`_plan`): `--low-rr`, `--noise-ok`, `--same-bet` |
| Tools | the numbers | `desk/scout.py`, `desk/brief.py`, `desk/levels.py`, `desk/odds.py`, `desk/book.py` |
| Watcher | waking the desk between reviews | `watcher/watch.py` (GitHub Actions, ~10 min) |

Rule of thumb: if breaking it could blow up the account, it is a cap in code. If breaking it is sometimes right, it
is a gate that demands a reason (journaled with the trade). Everything else is the firm's judgement.

## Session cadence and pipeline
One scheduled session an hour on weekdays, 9:40–15:40 ET, and three off-hours sessions a day (20:40, 02:40 and 08:40
ET, weekends included: João, 2026-12-04, "no off hours" for the tactical team); `desk status` prints the AGENDA line that says which
council it runs (`desk/session.py` `agenda`), from the decision headers in `journal/decisions.md`:

| Session | When | Depth |
|---|---|---|
| Portfolio review | the first session at or after 12:30 ET with no PORTFOLIO/BUILD decision yet that New York day | PORTFOLIO QUICK: 6 members, floor ~30 min |
| Weekly rebalance | the week's first portfolio review | PORTFOLIO DEEP: 8–9 members, floor ~45 min |
| Build | the portfolio team holds nothing and hasn't met today | BUILD (DEEP) |
| Tactical | every other session, off-hours and weekends included | TACTICAL: 4 members (Technician, Analyst, Short-seller, Risk), floor ~12 min |
| Event | the watcher fires it | EVENT: 3 members (Risk, Technician, the position's sponsor), floor ~10 min; the book only |

`clock start` -> `status` (reconcile orders, sync closed trades and cash flows, kill switch, protect naked
positions, time stops per team, review dates, the AGENDA; stop here if PAUSED) -> scout + brief + book + levels +
one batch of catalyst searches -> opening statements (all members, parallel) -> **the conversation** (positions
first) -> PM decides -> `clock stop` -> journal + transcript -> re-quote -> act -> mark, notes, push, `clock done`
-> phone summary -> painting. Hard stop 60 min. `clock start` also takes a session lock in the project files
(`desk-state/session.lock.json`, 50 min; every `clock lap` and the decision push it forward, and `clock done`
releases it right after the journal push, so the next hourly session can start while the painter works): a
scheduled run that finds it held stops at once, a watcher-fired run handles only the book. Two councils never
decide at the same time.
The summary goes out right after trading; the painting follows as its own message. The painter has a hard 15-min
deadline: `desk sketch --wait` files whatever drawing is on disk at that minute, with the title and caption from the
painter's `.desk_sketch.json`, so a slow painting can never delay the summary.

Why two teams: the hourly desk (20:07–22:09 UTC on 2026-12-03) spent its sessions re-deciding the same book, sat
~0.3x net long while trying to fill slots with "different bets", and paid fees to stand still. A portfolio held for
weeks earns the trend and the diversification, and a daily review is enough for it. João also wants short trades
(23:14 UTC: "minutes to hours to maximum a few days"). Mixing both in one book is what failed: so the short-term
work gets its own half, its own council, its own budget and its own scoreboard, and it can't touch the portfolio's
holdings or stop it from being invested. If the tactical team can't beat its costs, its record shows it, and its
budget shrinks on its own.

## The council is a meeting
Each member is a separate Claude agent with its own persona brief, context and tools, kept alive for the whole
meeting (SendMessage by name; fallback: re-launch with the transcript). The PM chairs one shared transcript
(`journal/debates/`) with an agenda board: every position, order, challenger and setup is an item that moves
LIVE -> AGREED | KILLED. Positions come first; a holding defaults to HOLD and a challenger must name the incumbent it
beats; a tactical setup defaults to PASS unless someone argues its edge.
Each turn, every member sees what was said since its last turn and answers by name: replies, challenges, questions
(ASK), new or modified ideas (PROPOSE, with role and weight), and a STANCE per item (HOLD / ADD / TRIM / EXIT / TAKE
/ MODIFY / PASS / BLOCK; a BLOCK must cite evidence). The meeting ends at consensus, after two turns that change
nothing, or when `desk clock lap` says close. The PM executes the consensus unless he writes why not.

## The two teams (`core.TEAMS`, João 2026-12-03 23:14 UTC)
| | portfolio | tactical |
|---|---|---|
| roles | `core`, `theme` | `tactical` (old `sleeve` rows count as tactical) |
| capital | 50% of NAV | 50% of NAV |
| notional cap | 2x of its half (1x of NAV); band: net long 1.3–2.0x of its half | 5x of its half (2.5x of NAV) |
| slots | 5 | 3 |
| risk at its stops | 8% of NAV | 6% of NAV (João, 23:52 UTC: "keep at 6% always for now"; a ramp to 12% exists in code, off) |
| horizons | 1 week to 8 weeks (closed at 8 weeks) | 5 minutes to 3 days (closed at 3 days) |

The account caps sit on top: 8 positions, 5x total notional, 5% of NAV at any one stop, 14% at all stops, the ladder
and the kill switch. A coin belongs to one team at a time (Hyperliquid nets one position per coin), so the journal
row that opened it says whose it is (`core.coin_teams`). A position with no open journal row is João's
(`[MANUAL]`): it uses account room but no team's. Every check names the team that binds ("The tactical team has 3/3
slots in use", "takes the portfolio team past 2x of its half: room 0.35x", "Tactical team budget: ...").
`desk book` and `desk status` print one line per team (exposure vs its capital, risk at stops vs its budget, slots,
open P&L, record), and `desk mark` logs each team's P&L since the start (`equity.csv`), so each team is judged on
its own.

## The portfolio's shape (`core.TEAMS`, `desk/book.py`)
- **core** = the beta dial (XYZ100 by default), **theme** = a multi-week conviction in a different bet. Every entry
  carries its role, sponsor and review date in the journal.
- **Net exposure 1.3–2.0x of its half** (0.65–1.0x of NAV; `desk book` and `desk status` say UNDER / in / OVER the
  band). Under the band needs a written argument: a portfolio that owns less than the benchmark cannot beat it in a
  rising market.
- **Sizing by weight** (`--weight`, notional/NAV) for core and themes: the weight sets the size, the stop sets the
  risk, and the desk refuses a weight that would lose more than 5% at its stop or take the team past its notional
  cap, printing the largest weight that fits. The tactical team sizes by risk %.
- **Different bets**: a cluster map (`core.CLUSTER`), beta and correlation to XYZ100 on daily returns (90 days, the
  horizon the portfolio holds for), signed co-movement between legs (long A + short B that move together = a hedge).
  One bet carries at most 5% at its stops inside a team, however many tickers express it (gate: `--same-bet`).
- `desk book` also prints the book's ex-ante weekly volatility next to XYZ100's (the drawdown half of the win
  condition) and the funding it pays or earns per week.

## Finding holdings (`desk/scout.py`)
Two calls per liquid market: 21 days of hourly bars (the tactical view) and up to 300 daily bars (the portfolio
view; on 24/7 perps a daily bar is a calendar day). Portfolio factors: 1/3/6-month returns, the multi-week score =
vol-normalised momentum (1m 20%, 3m 40%, 6m skipping the last week 40%) + trend (price vs 50-day, 50- vs 100-day) / 4
+ carry (funding a long earns per week, in weekly sds), distance from the high, weekly vol, daily beta and
correlation to XYZ100, funding % per week. Tables: top longs, shorts/hedges, best long per cluster, DIVERSIFIERS
(|corr| < 0.4 with a positive score). The score ranks; the council decides. Then the tactical view as before and a
BOOK review of each holding (weight, P&L, R, the stop's noise odds over the time left, review date, carry, today's
score: the incumbent's hurdle).

## Stops for weeks (`desk/levels.py`)
The structure a stop must survive grows with the horizon (`levels.frames`): up to 1 day: 15-minute swings, hourly
ATR; up to 5 days: hourly swings, 4-hour ATR; beyond: daily swings, a 90-day 4-hour volume profile and daily ATR,
where a single daily swing low counts as structure (intraday only equal lows do). Then: past the pool, past the
volume node that defends it, past any second pool behind it, plus a buffer; never just in front of a further pool.
The report prints what 0.25x/0.5x/1x weights lose at that stop and the largest weight inside the 5% cap.
Worked, 2026-12-03 22:40 UTC: XYZ100 long for 3 weeks -> stop 26,039 (−5.7%, below the 26,254 swing low and the
26.6k–27.7k node); 1x loses ~6%, largest weight 0.84x; noise touches it ~58% in 3 weeks (a volatile regime).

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
1. **Plan** (`plan_trade`): pause and kill switch, mandate scope, the role and its team, the team's horizon range,
   one team per coin, the team's slots and the account's 8 (resting entries included), liquidity/spread floors,
   stop/TP on the right side, the drawdown ladder (halves weight and risk; at −25% only the core index).
2. **Size**: loss per unit = stop distance + 2 × fee + stop slippage + funding we would pay over the horizon. By
   weight: size = weight × equity / price, refused if that loses > 5%. By risk: size = risk % × equity / loss per
   unit. Either way capped by the team's notional cap, 5x total notional, the team's risk budget and the account's
   14% book cap.
3. **Leverage**: only sets isolated margin, but a wide stop can sit past liquidation. Leverage steps down until
   liquidation is ≥2 stop-distances away.
4. **Gates**: R:R < 1 refused without `--low-rr`; a stop that noise touches ≥70% of the time inside the horizon
   refused without `--noise-ok`; > 5% in one bet refused without `--same-bet`. The ODDS line prints the numbers.
5. **Execute**: IOC entry, then exchange-side stop (+TP). If the stop can't be placed, flatten. Limit entries rest
   GTC with the stop/TP attached as children (`normalTpsl`).
6. **Rebalance**: `desk add` checks the whole position after the add at its live stop (5% cap, book cap, 5x,
   liquidation distance; leverage steps down if needed), buys IOC, places the stop for the whole new size, then
   cancels the old one; if the new stop fails, the added part is sold back. `desk trim` sells reduce-only and
   re-places the stop at the smaller size (the old reduce-only stop still covers it if that fails).
7. **Manage**: `desk stop` places the new stop *before* cancelling the old (never naked), and the 5% cap applies to
   moved stops too. `desk close` cancels the stop only after the position is confirmed flat.
8. **Safety net** (`status`/`orders`): any position not fully covered by a *live* stop gets one. A partly filled
   entry's remainder is cancelled first. At its review date (default: the horizon, at most a week): REVIEW DUE.
   Past its horizon: flagged. At its team's cap: closed (portfolio 8 weeks, tactical 3 days).
9. **Watcher**: NAKED (stop coverage < position), LIMIT FILLED, −0.6R on a portfolio holding (decide before the
   stop does; tactical trades are skipped: their stops are close by design and the hourly council reviews them),
   and 4-sigma 15-minute moves in a position or the index (deferred during the scheduled sessions' window, weekdays
   9:40–16:40 ET). While the desk is paused or locked (it reads `journal/state.json` and `journal/trades.jsonl` from
   the journal branch), market moves wake nobody; book events still do.

## NAV: deposits and withdrawals are not performance (`core.sync_flows`)
The fund keeps units. At the start units = equity (NAV 1.0). `desk status`/`mark` read Hyperliquid's non-funding
ledger since the last check; each deposit, withdrawal (with its fee) or transfer in/out buys or redeems units at
the NAV of that moment (equity from the portfolio history just before it). Performance, the NAV peak, the drawdown
ladder and the kill switch all run on NAV, so João's withdrawal can never read as a loss (or a deposit as a gain),
and the kill line in dollars moves with the units. A failed ledger read changes nothing and never blocks a session.
`equity.csv` logs equity, units, NAV, flows, the benchmark, alpha, drawdowns and net/gross exposure.

## The odds model (`desk/odds.py`)
Null hypothesis: a driftless random walk with the name's own realised vol (max of hourly-scaled and daily-bar vol).
- P(stop touched within H) = 2(1 − Φ(d / σ√H)). Noise-only stops are how small accounts get farmed.
- P(TP before stop | no edge) = d_stop / (d_stop + d_tp); breakeven hit rate adds costs.
Over weeks σ√H is large: the trade-off between a wide stop with a small weight and a tighter stop with a real
touch probability is the firm's to argue, with numbers. Worked: SKHX on Dec 3 (stop 989 from 1018, 2d, daily sd
~7%) -> noise touch ~77%. It was stopped and reversed.

## The portfolio switch (2026-12-03 22:07 UTC)
| Was | Now |
|---|---|
| Hourly sessions in US hours + every ~6 h outside | one daily review on weekdays (Monday DEEP), the watcher in between |
| Holding period 5m..7d, closed at 7 days | 5m..8w (João: "1 week to a few months"), closed at 8 weeks; review dates |
| Size by risk % only | size by weight for core/themes (refused if > 5% at the stop), risk % for the sleeve |
| No way to rebalance a holding | `desk add` / `desk trim`, stop always covering the whole position |
| Peak, ladder and kill switch on raw equity: a withdrawal read as a loss | NAV units: cash flows excluded |
| Stops from 15-minute swings and hourly ATR whatever the horizon | timeframes scale with the horizon (daily swings for weeks) |
| Scout ranked 1h-bar momentum over 21 days | + a multi-week portfolio view on daily bars (momentum, trend, carry, correlation) |
| `desk book`: risk and beta from 10 days of hourly returns | net exposure vs the band, weekly vol vs XYZ100, funding $/week, daily correlations |
| The watcher's workflow file was invalid YAML: it never ran once (0 scheduled runs) | fixed; watches the index and the holdings only; respects the pause |
| A dry-run `desk close` closed the live journal row; `sync()` in paper mode closed live rows | dry runs only touch paper rows |
| No pause short of the kill switch | `desk pause` / `desk resume` (João's switch) |
| The smoke test ran against the real journal (a paused desk would fail CI) | it runs on a throwaway journal (`DESK_JOURNAL`) |

## Fixed in the 2026-12-03 review (hourly desk)
| Was wrong | Now |
|---|---|
| Safety net counted a resting entry's attached child stop as live: a partial fill stayed naked, and the watcher never alerted | `live_stops` excludes children of open parents and checks size coverage (core + watcher) |
| `desk close` cancelled the stop even when the IOC close filled only partly | stop kept until the position is confirmed flat; retry with more slippage |
| `desk stop` cancelled the old stop, then placed the new one (naked gap; a glitch flattened the position) | new first, old cancelled after; a failure keeps the old stop |
| Moving a stop could breach the 5% loss cap | cap enforced on moved stops |
| A wide stop at 5x could sit beyond liquidation | leverage steps down (liquidation ≥ 2 stop-distances away) |
| Funding ignored in risk (SKHX longs paid ~10 bp/h ≈ 2.4%/day) | funding × horizon counted in the loss at the stop |
| Fee model 9 bp/side vs 0.9 bp measured | 2 bp/side + 20 bp stop slippage, from our own fills |
| `desk levels` ATR shrank overnight (last 14 h only), tightening stops when the book is thinnest | ATR floored at the window's average |
| No test of whether a stop survives normal noise (the real SKHX failure) | ODDS line + noise gate; `levels --horizon` |
| Holding period not enforced; horizon free text | `--horizon` required and parsed; time stops |
| Two sessions could trade at once and collide on push | session lock; push-conflict and event-session rules |
| Firm acts on 20-minute-old prices | re-quote and re-level before each order |

## Caps João approved (2026-12-03)
- **Two teams** (23:14 UTC): the portfolio team on 50% of the NAV at 1.3–2x, held 1 week to 2 months, ≥90% invested;
  the tactical team trading minutes to days. In code: the portfolio's 2x of its half, 5 slots and 8% at its stops;
  the tactical team's 5x of its half, 3 slots and 6% at its stops (João asked for 12%, then at 23:52 UTC: "keep at
  6% always for now").
- **8 positions and a 14% book cap** for the account (was 5 and 8%): the two teams' slots and budgets added up. A
  full stop-out of both books at once (~14%) stays above the −15% ladder line.
- **Drawdown ladder** (from the NAV peak): at −15% every risk % and weight is halved; at −25% only core index
  trades (XYZ100, SP500). The −40% kill switch stays as the last line.
- **Holding periods**: portfolio up to 8 weeks (João, 22:05 UTC: "1 week to a few months"), tactical up to 3 days.
- Unchanged: 5x, 5% per position, isolated margin.

## Known limits (honest)
- The watcher can't cancel (no key in CI) and GitHub cron can lag 10+ min: exchange-side stops are the real guard.
- A stop cannot stop a gap: weekend and earnings gaps on stock perps can fill a stop far through it. Size holdings
  that report inside their horizon for the gap, not the stop.
- Odds assume no drift and no gaps; the multi-week score is a ranking, not a forecast.
- Funding changes every hour; the risk check uses today's rate over the horizon.
- Conditional invalidations ("exit on a daily close below X") are only checked at the next review.
- The watcher's session window mirrors the scheduled task by hand; keep them in sync.
- One coin, one team: the tactical team can't trade a coin the portfolio holds, even in the other direction.
- The tactical team's edge is unproven: it is a hypothesis with a budget, judged on its own record.
