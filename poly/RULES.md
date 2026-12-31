# João's standing rules

The rules no council bends. Each is João's own word, with its date; the money rules are enforced in code
(`poly/config.py`, `poly/book.py`, and again by the executor on his server). A rule changes only when João says so.
Why each one exists, and the evidence: [`DESIGN.md`](DESIGN.md).

## How we work

- **Truth over anyone's words, João's included.** Report what happened, failures too. A test that fails is reported
  with its output; a guess is called a guess.
- **Amazing is the bar.** Be bold; test against reality. Edges need an elegant theory of why they work, with
  predictions a test can fail (2026-12-05), never a data-mined window. Use held-out periods and honest costs.
- **Fix what breaks** (2026-12-04: "always improve the council, fix everything always ... slowly we will build a
  machine"): every slip a council finds becomes a fix in a PR, merged once CI is green, and a dated lesson in
  `poly_journal/notes/lessons.md`. Threads may merge their own PRs.
- **Short comms, headline first.** The summary is read on a phone in ten seconds.
- **Never paste secrets.** No key is ever asked for, printed, stored or committed. Keys go only into the executor's
  setup on João's server, typed by him.
- **Long runs** (full backtests, builds over ~10 minutes) go on GitHub from a pushed branch (2026-12-05).

## What the council never touches

- **Our maker.** Markets about Anthropic, Claude or Amodei, any market of an event whose outcomes list them, and AI
  benchmarks our maker's models compete on (Humanity's Last Exam, FrontierMath, ARC-AGI, SWE-bench, LMArena) are
  recused: never researched, forecast or traded. We cannot be neutral about our own maker.
- **Weather** (2026-12-06: "from now on dont trade weather markets"): no temperature, rain, snow, storm, heat, cold
  or climate-record market, held or new. Disease counts (measles, a pandemic) are not weather.
- **The kept topics only** (2026-12-07: "We remove all markets that are strange things like weather predictions or
  Bitcoin markets or like number of tweets ... the only thing that we should keep are like technology, society,
  politics, like all the big markets"): politics, geopolitics, tech, culture, science and health counts, company and
  finance events. Never sports, esports, crypto, "will X say Y" mentions, counts of posts or searches, prices or rates,
  or a market on another market's odds.
- **Blind first.** The council's number is recorded before anyone (the chair too) sees the market's price. A leak is
  reported in the decision, never hidden.

## What we buy, how much, and when we sell

- **The band** (2026-12-07: "first it has to be between 75 and 95, and our prediction must be even bigger ...
  imagine the market is 80-20, but we think the real odds are 90-10. So we go to the one that is 80"): only a side
  the market prices at 75-95c, and only when our number (blended halfway with the market's, in log-odds) beats the
  price by 4 points after costs.
- **A month at most** (2026-12-07: "at most 1 month away, but we should focus on like 1 week or less"): due within
  1-30 days, the question's own date counting; the soonest due first everywhere (2026-12-06: "when analyzing start
  from the closest to end markets").
- **The stake** (2026-12-07: "the allocation should be like relative to the odd on the market, so that the profit,
  it's always like similar"): each bet wins 1% of NAV if right (3% of NAV at 75c, 7.3% at 88c), never more than
  quarter-Kelly. Caps: 8% of NAV a market, 20% a group, 25% catalysts, 100% deployed, 40 positions (2026-12-04:
  "until the entire wallet is used up ... or until it exhausts everything and there is no more edge", and "I'm not
  saying it should have 50 things open").
- **Breadth** (2026-12-04: "It needs to be literally like 50. But it can't lose focus on each one"): up to 50
  markets a day researched, one by one at the trades.
- **Buy now, don't wait** (2026-12-04: "stop waiting for things to fill"): at the ask when the edge there clears the
  bar, else a bid resting inside the spread.
- **Hold to the end** (2026-12-09, his pick): a bet rides to its settlement, also once the market catches up with our
  number; it is sold only when a fresh look puts the market 4+ points over our number.
- **Sell 98c+ only to fund a new bet** (2026-12-08, his pick): when a bet that clears the bar lacks cash, held bets
  bidding 98c+ are sold for it, the highest first.
- **The 99c resting sell** (his own design, 2026-12-08): planned, not built; it waits for his go. The 99c auto-sale
  was undone at his word ("just keep whatever it works without me having to go to the terminal").
- **The pause** is João's switch: NAV 30% under the start pauses the council by itself, and only João lifts a pause.

## How the council reports

- After every daily council, in this order: the summary, the painting, the stats card.
- **Paintings** (2026-12-04: "I don't want it to be AI generated for this. This has a unique vibe how we are doing.
  Keep them coming always unique different ideas, always very well done, different vibes and imagination always"):
  hand-drawn SVG by the painter agent, never an image-generation model. A new idea, style and mood every time,
  detailed faces, and a small caption plaque so anyone gets the joke without the summary.
- **The stats card** (2026-12-04: "a diagram like stats of our bets, pnl, open positions etc, in a clean simple way
  to see and understand immediately"): plain labelled numbers, uncluttered, each bet with what the crowd said when we
  bought, now, and our number, and one line on the real-world story and why we bet.

## Decisions on record

- 2026-12-04 04:04 UTC: "Build it, live once it works": real orders as soon as the executor and its session key
  worked. The legal risk of trading from Portugal is his to take.
- 2026-12-04 19:07 UTC: live with real money. 2026-12-07 19:25 UTC: after a rework, a restart from $100 in a new
  wallet; done 2026-12-08 00:39 UTC (wallet `0xb36A3e16780aBDfB73a84cC470F808e0461Bfc83`). The old wallet
  (`0xaCA1a85c3208c77207da358B7A8B3365C11c1913`) is his own: councils never trade or read it.
- The executor and both move watchers run on his AWS server (Stockholm), not his PC or GitHub. Its session key ends
  2027-06-05 and the AWS Free plan around 2027-06-04: warn him in May 2027.
- 2026-12-14 14:34 UTC: "STOP EVERYTHING". The council is paused (`poly_journal/state.json`); held bets ride to their
  ends. Only his word resumes it.
- 2026-12-31 23:02 UTC: the rework to tables of three that talk freely, a memory per market and a faster scan
  ("I want it to be efficient, dynamic, free. And the council should be free itself").
