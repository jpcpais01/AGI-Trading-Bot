# Markets

João's personal browser for live Polymarket markets: trending, resolving soon, biggest, new and moving, without
the noise (weather, tweet counts, price ticks, mention markets, bets on other odds, game side bets). Read-only: it
never trades and holds no keys. Not part of the council.

## How it works

- `api/feed.mjs` (a Vercel function) reads ~50 pages of Polymarket's Gamma API (the busiest today, the biggest ever,
  the biggest due within a month, the newest, the busiest game winners; both the old and the new V2 markets) and
  packs them small (~1,500 events, ~360 KB gzipped). Vercel's CDN keeps each answer for a minute and serves it stale
  while the next one builds.
- `core.mjs` holds the rules, shared by the function and the page: topics, the noise flags (ported from
  `poly/scan.py` and `poly/config.py`) and **when a market is really decided**: a game's start plus its usual length
  (not the end date, which is often a week-long buffer), a date the rules name ("scheduled for December 12"), the
  question's own date ("by December 31"), and otherwise the market's end date.
- `index.html` + `app.mjs` are the page: no build step, no framework. Sorting, filters and search run in the browser
  over the feed; search also asks Polymarket's own search, so every open market is reachable. Filters are range
  sliders (the favourite's chance, when it resolves, volume traded) with one-tap presets, plus switches for the
  noise; each active filter shows as a pill above the list that removes it.
- A click opens the market: when it is decided and why, every outcome with the price to buy each side, then the side
  you pick (Yes or No, or each team): its chart and its own live order book. Then the numbers and the rules, with
  Open on Polymarket and Copy link (C).
- Stars (S, or the star on a row) keep markets in this browser's storage; the starred page (`?view=starred`) lists
  them, closed ones included, and copies all their Polymarket links at once, one per line. Opening a market or the
  starred page adds a history step, so Back closes it again. Keys: `/` search, Enter opens the best match, Esc
  closes, J/K step through markets, C copies the link, S stars.
- Installed on a phone (Add to Home screen) it behaves like an app: it opens at once on the last list it saw (the
  browser keeps a copy of the feed for 12 hours) and refreshes behind it while the logo's ring turns; the status bar
  takes the colour of the screen under it; the filter sheet slides up and closes with a drag down. An installed
  Android app paints its bottom bar and launch screen in the manifest's colour, which is dark to match dark mode
  (Android re-reads the manifest about once a day; reinstalling applies a change at once).
- `vercel.json` proxies `/gamma`, `/data` and `/clob` to Polymarket's APIs on the same origin, so the page works
  where those hosts are blocked, and skips builds when nothing in this folder changed.

## Run it locally

```
NODE_USE_ENV_PROXY=1 node market-browser/dev.mjs   # then open http://localhost:8787
```

(`NODE_USE_ENV_PROXY=1` only behind a proxy, as in the cloud sessions.) The rules have offline tests:
`node market-browser/test.mjs` (CI runs them).

## Deploy (Vercel)

Import the repo at vercel.com/new, set **Root Directory** to `market-browser`, keep the framework preset at
**Other** with no build command, and deploy. Every push to `main` that touches this folder redeploys it.
