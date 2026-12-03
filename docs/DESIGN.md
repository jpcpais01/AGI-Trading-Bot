# Desk design: what it does and why

A one-month, ~$100 discretionary desk on Hyperliquid equity perps (trade.xyz `xyz:` dex). Claude is the trader;
the code is the risk desk and the tools. Win condition, fixed upfront: beat buy-and-hold QQQ (proxy `xyz:XYZ100`)
after fees, with a smaller max drawdown.

## The split: judgement in prompts, safety in code
| Layer | Owns | Where |
|---|---|---|
| The firm (Opus subagents) | ideas, views, debate | `prompts/council.md` |
| PM/CIO (the session) | the decision, the journal | `CLAUDE.md` |
| Risk engine | caps nobody can argue past | `desk/core.py` (`plan_trade`, `move_stop`, `kill_switch`) |
| Judgement gates | rules that need a *written* reason to break | `desk/cli.py` (`_plan`): `--low-rr`, `--noise-ok` |
| Tools | the numbers | `desk/scout.py`, `desk/levels.py`, `desk/odds.py` |
| Watcher | waking the desk between sessions | `watcher/watch.py` (GitHub Actions, ~5 min) |

Rule of thumb: if breaking it could blow up the account, it is a cap in code. If breaking it is sometimes right, it
is a gate that demands a reason (journaled with the trade). Everything else is the firm's judgement.

## Session pipeline
`clock start` -> `status` (reconcile orders, sync closed trades, kill switch, protect naked positions, time stops)
-> scout + levels + one batch of catalyst searches -> Round 1 research floor (parallel) -> PM shortlist ->
Round 2 committee: Short-seller, Risk, Execution (parallel) -> Round 3 rebuttal (optional) -> PM decides ->
`clock stop` -> journal -> re-quote -> act -> mark, notes, push -> phone summary.
QUICK (hourly, US hours) ~20 min; DEEP (every ~6 h + first US session) ~30 min.

## One trade's life
1. **Plan** (`plan_trade`): mandate scope, kill switch, ≤3 positions incl. resting entries, liquidity/spread
   floors, stop/TP on the right side, horizon 5m..7d.
2. **Size**: loss per unit = stop distance + 2 × fee + stop slippage + funding we would pay over the horizon.
   Size = risk % × equity / that, then capped by 5x total notional. The loss at the stop is ≤5% of equity.
3. **Leverage**: only sets isolated margin, but a wide stop can sit past liquidation. Leverage steps down until
   liquidation is ≥2 stop-distances away.
4. **Gates**: R:R < 1 refused without `--low-rr`; a stop that noise touches ≥70% of the time inside the horizon
   refused without `--noise-ok`. The ODDS line prints both numbers on every plan.
5. **Execute**: IOC entry, then exchange-side stop (+TP). If the stop can't be placed, flatten. Limit entries rest
   GTC with the stop/TP attached as children (`normalTpsl`).
6. **Manage**: `desk stop` places the new stop *before* cancelling the old (never naked), and the 5% cap applies to
   moved stops too. `desk close` cancels the stop only after the position is confirmed flat.
7. **Safety net** (`status`/`orders`): any position not fully covered by a *live* stop gets one. A partly filled
   entry's remainder is cancelled first. Past its horizon: flagged. At 7 days: closed.
8. **Watcher**: NAKED (stop coverage < position), LIMIT FILLED, -0.6R (decide before the stop does), +1R (trail),
   and 3-sigma moves (deferred while a scheduled session runs, so two PMs never trade one book).

## The odds model (`desk/odds.py`)
Null hypothesis: a driftless random walk with the name's own realised vol (max of hourly-scaled and daily-bar vol).
- P(stop touched within H) = 2(1 − Φ(d / σ√H)). Noise-only stops are how small accounts get farmed.
- P(TP before stop | no edge) = d_stop / (d_stop + d_tp); breakeven hit rate adds costs.
The thesis is only worth taking if the sponsor can say why its hit rate beats breakeven.
Worked: SKHX on Dec 3 (stop 989 from 1018, 2d, daily sd ~7%) -> noise touch ~77%. It was stopped and reversed.

## Fixed in the 2026-12-03 review
| Was wrong | Now |
|---|---|
| Safety net counted a resting entry's attached child stop as live: a partial fill stayed naked, and the watcher never alerted | `live_stops` excludes children of open parents and checks size coverage (core + watcher) |
| `desk close` cancelled the stop even when the IOC close filled only partly | stop kept until the position is confirmed flat; retry with more slippage |
| `desk stop` cancelled the old stop, then placed the new one (naked gap; a glitch flattened the position) | new first, old cancelled after; a failure keeps the old stop |
| Moving a stop could breach the 5% loss cap | cap enforced on moved stops |
| A wide stop at 5x could sit beyond liquidation | leverage steps down (liquidation ≥ 2 stop-distances away) |
| Funding ignored in risk (SKHX longs paid ~10 bp/h ≈ 2.4%/day) | funding × horizon counted in the loss at the stop |
| Fee model 9 bp/side vs 0.9 bp measured | 2 bp/side + 20 bp stop slippage, from our own fills |
| `desk levels` ATR shrank overnight (last 14 h only), tightening stops when the book is thinnest | ATR floored at the 5-day average |
| No test of whether a stop survives normal noise (the real SKHX failure) | ODDS line + noise gate; `levels --horizon` |
| Holding period 5m..7d not enforced; horizon free text | `--horizon` required and parsed; time stops at 7d |
| Watcher's "adverse" alert = 1.5x a 15-min range (fires on noise) | R-based alerts against the stop actually resting |
| Two sessions could trade at once (watcher during a scheduled run) and collide on push | watcher defers move alerts during session windows; push-conflict and event-session rules |
| Core position sized off a tight stop (0.48x exposure vs a 1x benchmark) | core sized by exposure, 0.5–1.0x, stop ≥ ~1 sd of horizon |
| Firm acts on 20-minute-old prices | re-quote and re-level before each order |

## Proposals for João (caps change only with your OK)
1. **Book-level loss cap 8%.** Today three positions × 5% = 15% can be lost in one move; for "smaller drawdown
   than QQQ", cap the sum of losses at all stops at ~8% of equity.
2. **Drawdown ladder before the −40% kill.** At −15% from peak, halve every risk %; at −25%, core only. The kill
   switch stays as the last line.
3. **Keep** 5x, 3 positions, 5% per trade: they are not what has hurt us; stop placement and sizing were.

## Known limits (honest)
- The watcher can't cancel (no key in CI) and GitHub cron can lag 10+ min: exchange-side stops are the real guard.
- Conditional invalidations ("cancel on a 15m close below X") are only checked at the next session.
- Odds assume no drift and no gaps; cash-open gaps on stock perps make real stop-outs worse than the model.
- Schedule windows in the watcher mirror the scheduled tasks by hand; keep them in sync.
