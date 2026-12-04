# Decision log (newest at top)

## 2026-12-04 02:26 UTC REBASE — flat, no orders; NAV 1.00 = $97.21 (XYZ100 27,419.5); paused
João (02:21 UTC) redesigned the desk again: one portfolio council of mid-to-long-term holdings (a few weeks to a few
months), most of the money invested at all times at 1.1-1.3x, meeting once a day plus whenever the event watcher
fires; the tactical team and the hourly and off-hours sessions are gone. The desk paused at 02:24 UTC, closed XYZ100
(27,426) and LLY (1,390.51) at 02:24 UTC (net -$0.27 for the two-team period, after fees) and was verified flat on
both dexes with no orders. Re-based at 02:26 UTC: equity $97.2111 = NAV 1.0, XYZ100 27,419.5, kill line NAV 0.60. The
two-team period is archived (journal/archive/2026-12-04-two-teams/, state.json prior_periods). All three scheduled
tasks are off. The desk stays paused until João says go; the first run is the BUILD council.
