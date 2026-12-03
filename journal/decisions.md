# Decision log (newest at top)

## 2026-12-03 04:50 UTC DEEP session (first council) — HOLD SKHX, no new trade; two conditional setups for the US open
Scout: 35 scanned. Top long SKHX, EWY, LITE, RKLB, MRVL. Top short MSFT, SOXS, AAPL, COIN. Shocks LITE +2.3sd, MRVL +2.1sd.
Funding: SKHX -1.0 bp/h (longs earn), SMSN +0.7 bp/h (longs pay).
Book: SKHX long 1018.3 — HOLD, stop stays 989 (only 0.67 daily sd away; tightening invites a noise stop at the KRX
close / US open). Trail to 1020 (breakeven + fees) once >= 1048 (+1R), before Fri 13:30 UTC payrolls. Hard exit by
Fri ~20:00 UTC: no weekend carry into FOMC (Dec 9, ~85-90% hike priced) + Broadcom (Dec 9 after close).
Taken: nothing. Net beta is already ~1.85x XYZ100 (SKHX beta 2.0), all one memory/Korea factor, into claims + ISM
today and payrolls Fri.
Rejected:
- A MRVL long @158.7: chase (z+2.1, RSI71, thin overnight book), 0.81 corr to SKHX, merger-arb funds short MRVL vs
  LITE (4.5x ratio, ~15% spread), guide beat unverified. Revisit 153-155 after the cash open ONLY if SKHX is at
  breakeven or closed.
- B MSFT short @474.4: shorting at 0.10 of its 21d range near 468 lows, R:R ~1.6. Best diversifier (corr 0.39) though:
  short a bounce to 480-482, stop 486, TP 455-462 (R:R ~3-4), 2% risk.
- C SMSN short as SKHX hedge: real carry (+40 bp/day on notional, ~2 cents/day in $), but it converts the thesis to
  pure RV, legs stop independently, and the engine would book ~5.5% risk for ~2% true risk. Not now.
- D NVDA short: down 40% from peak, probe is old news (Nov 20), basing; no catalyst. Killed.
- E EWY long: 0.90 corr with SKHX, pays funding instead of earning it. Killed.
Council: Bull — hold SKHX (A-), MRVL only on retest of 155, nothing else. Contrarian — SKHX survives but entry was
extended; C is the only survivor; A and B weakened, D and E killed. Risk — hold SKHX, max 5% total risk, one
low-correlation add at most, keep the third slot for post-payrolls.
Corrections to the prior session's notes: Broadcom reports Dec 9, not Dec 2; MRVL "$3.90B guide" could not be verified.
Ops: a live NVDA long (0.818 @152.61) was opened by accident at 04:34 by tests_smoke.sh running with DESK_LIVE=1;
closed at 04:35 flat, cost $0.02 in fees (journal #2). Smoke test fixed to unset the live env.
