# Decision log (newest at top)

## 2026-12-04 00:22 UTC REBASE — flat, no orders; NAV 1.00 = $97.49 (XYZ100 27,536.5); still paused
João closed his own XYZ100 long at 00:20:57 UTC (27,629 -> 27,530, -$1.69 with fees) and asked if we are ready. The
account was verified flat on both dexes with no open orders, so the two-team desk starts here: equity $97.4891 = NAV
1.0 (units 97.489113), XYZ100 27,536.5, kill line NAV 0.60 = $58.49. The paused period since 22:13 UTC (no desk trades;
his trade and his $8.92 transfer) is in state.json prior_periods; its equity curve is archived. The desk stays paused
until João says go; the first run is the BUILD session.

## 2026-12-03 23:47 UTC REDESIGN — two teams in one account (PR #24); still paused until João says to run
João (23:14 UTC): a portfolio team on half the NAV (net long 1.3-2.0x of it, always >= 90% invested, holds 1 week to
2 months, its council once a weekday) and a tactical team on the other half (minutes to 3 days, up to 12% of NAV at
its stops; at 23:52 UTC João set it to 6% "always for now", PR #26). Account caps: 8 positions, 14% at all stops
(8% + 6%), 5x, 5% per position; ladder and kill switch unchanged. Sessions: hourly on weekdays 9:40-15:40 ET;
the AGENDA line in `desk status` picks the council (BUILD from flat, PORTFOLIO once a day after 12:30 ET, TACTICAL
otherwise). Not the desk's: João's own XYZ100 long (0.0163 @ 27,629, opened 22:56 UTC from the app) and his $8.92
transfer in at 23:15 UTC (a cash flow). The first run re-bases NAV once the account holds only the desk's positions.

## 2026-12-03 ~23:00 UTC REBUILD — the desk is now a conviction portfolio (PR #22); paused until João says to run
Flat since 22:09 UTC. Baseline at the portfolio start: equity $90.263 (after João's $7.00 withdrawal, booked as a
cash flow), NAV 1.0, XYZ100 27,629.5 (NDX 27,610.99, QQQ 672.16), kill line NAV 0.60 = $54.16. The first run is the
BUILD session (DEEP): construct 3-6 different bets for 1-8 weeks at ~1.0-1.5x net long, plus a small sleeve.
