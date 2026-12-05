# World outlook: a forecaster of how the world moves over 1, 3 and 6 years

A self-contained model of the state of the world, country by country: 187 countries, 32 yearly
indicators in nine dimensions (plus 18 input-only series on mood, news, industry and money), forecast
for 2026 (a nowcast: its data are not out yet), 2027, 2029 and 2032, rolled up into 26 regions of
similar societies and the world, with uncertainty bands, a swappable "how good is the world" score, and
a scorecard that says how much better than "nothing changes" each model was in 30 years of honest
backtests. Nothing here touches the trading desks (`desk/`, `poly/`, `journal/`).

```
python -m world fetch       # download the raw yearly panels (~1 GB into world/data/raw, git-ignored)
python -m world panel       # build world/data/panel.csv.gz (committed: the rest runs from it)
python -m world backtest    # rolling-origin backtests, world/out/bt/*.npz   (--models gbm,latent --part ...)
python -m world score       # world/out/scorecard.json: skill vs "nothing changes", the IMF, the ablation
python -m world forecast    # fit on everything; world/out/forecast.json + forecast_country.csv.gz
python -m world heads       # downstream heads (demo: the Nasdaq at 1, 3 and 6 years)
python -m world markets     # invest in the countries it rates best, no hindsight (world/MARKETS_PLAN.md)
python -m world eras        # does a booming industry signal a new era of growth? world/out/eras.json
python -m world page        # world/out/page/index.html + data.json (the phone page)
python -m world infographic # world/out/infographic.png: one static image of the forecast
```

Long runs go to GitHub (João, 2026-12-05): the `world backtest` workflow (`.github/workflows/world-backtest.yml`)
splits each model's origin years over parallel runners from the committed panel snapshot and uploads the backtests
and a scorecard. Start it from the Actions tab, or edit `world/backtest-request.json` (models, origin years) on a
`claude/` branch and push: the push starts the run.

Requirements: `pip install -r world/requirements.txt` (numpy, pandas, scikit-learn, lightgbm, torch
CPU, requests, openpyxl, xlrd). A full backtest takes about an hour on 4 cores.

## The data (all free, all yearly, natural units)

| Dimension | Indicators |
|---|---|
| Economy | income per person (PPP, spliced to constant-dollar growth before 1990), extreme poverty ($3/day, PIP), unemployment, inflation, government debt, current account, trade, investment |
| Health | life expectancy, child mortality, undernourishment |
| Knowledge | years of schooling (UNDP), internet use, electricity access, scientific articles per person |
| Happiness | life satisfaction (World Happiness Report, Gallup) |
| Safety | homicide rate, conflict deaths per person (UCDP via OWID), refugees per person by origin |
| Freedom / Governance | electoral democracy, civil liberties, rule of law, corruption (V-Dem via OWID) |
| Equality | gender inequality index, women in the labour force |
| Planet | CO2 per person, renewables share |
| Context (not scored) | military spending, fertility, population growth, old-age share, urbanisation |
| Mood (real time) | World Uncertainty Index, Geopolitical Risk (country), plus world VIX, credit spreads, CAPE |
| News (real time) | GDELT: each country's share of world news attention, and of its coverage the share about armed conflict, protest and cooperation, plus the average tone; weighted by how many articles covered each event *at the time* |
| What the economy makes (input only, v2) | manufacturing and services shares of GDP, high-tech share of manufacturing (UNIDO), tech goods share of exports (UNCTAD), R&D spending, resident patent filings |
| Money and markets (input only, v2) | stock market return (S&P country index, US$), stock market size, private credit, real interest rate, foreign direct investment |
| What is booming (world, v2) | each industry's share of the US stock market every September since 1926 (Kenneth French's 49 industries, CRSP): tech, chips, health, industrials, energy, finance, plus three boom signals (tech's 3-year change, the largest 3-year gain of any industry, how much the mix moved); US 10-year yield, the 10y-2y spread, oil and copper price changes |

Sources are World Bank WDI, IMF WEO (and its historical forecast vintages, for the IMF comparison),
UNDP HDR, World Bank PIP, Our World in Data (V-Dem, UCDP, UNODC, Gallup, energy), FRED, Baker-Bloom-Davis
and Caldara-Iacoviello indices, Shiller's CAPE and the GDELT 1.0 event files. `world/data/sources.json`
counts every value by source.

## How it works

* **The timeline is honest.** A forecast made in December of year T+1 stands on year T (the last full
  data year); each indicator carries its real publication lag, and only the mood and news blocks are
  allowed to see January–October of T+1 (they are published in real time). Every backtest origin sees
  only what was published by then (`features.label_mask`).
* **Relative and absolute.** Each country is described by its level, its 1- and 5-year slopes, the
  data's age, its distance from the world and from its region, and the momentum of its region and of
  the world. Targets are changes over 1, 2, 4 and 7 years from the last full year (2026, 2027, 2029, 2032).
* **One shared model** learns from every country at once; missing data stays missing (trees route it,
  the neural model sees a mask).
* **Models.** "Nothing changes" (persistence), the country's own trend, a linear panel (ridge),
  boosted trees (LightGBM, one per indicator and horizon), and a neural latent-state model: an encoder
  squeezes each country into 8 numbers, a decoder must rebuild every indicator from them, dynamics move
  the state 1–7 years ahead given the world and the region around it, and per-indicator pull-back and
  momentum terms carry what 8 numbers cannot. Its loss is the same skill score the backtest reports.
  The forecast is the average of the trees and the neural model.
* **Regions** (26, each a group of similar societies: Türkiye with the Balkans, the Gulf states apart from
  Yemen, Iraq, Syria and Iran) are population-weighted roll-ups of the country forecasts, chain-linked
  when coverage changes: each year's change is measured on the countries present in both years, each year
  with its own population weights; the scorecard can also train models on the regions directly, to test
  whether countries add anything.
* **Uncertainty** replays the model's own past mistakes: for each region and horizon, the backtest
  errors (standardised by the region's typical move) are added to today's forecast; 120 joint draws per
  region carry into the dimension scores, so the page can re-weight the score with live bands.
* **The score** is each indicator mapped to 0–100 between fixed goalposts (`catalog.py`), averaged into
  nine dimensions, then weighted (equal by default; the page lets you move the weights).
* **Heads** answer downstream questions from the world model's forecasts. The demo head forecasts the
  Nasdaq Composite from December of the forecast year, tested year by year against buy-and-hold.

## Version 2 (2026-12-05): sector and market inputs, 26 regions

The full backtest (every year 1995–2024, run on GitHub in 20 minutes) is sobering. Version 2 (trees + neural)
ties version 1 for single countries, is about even for the 26 regions, and forecasts the world clearly better.
Skill vs "nothing changes":

| | nowcast | +1 yr | +3 yrs | +6 yrs |
|---|---|---|---|---|
| Countries, v1 → v2 | 19.6 → 19.7% | 20.7 → 20.8% | 22.6 → 22.6% | 22.5 → 22.4% |
| Regions (26), v1 → v2 | 26.2 → 26.3% | 26.4 → 26.5% | 25.3 → 26.1% | 17.0 → 18.6% |
| World, v1 → v2 | 28.4 → 31.3% | 25.3 → 29.2% | 17.6 → 24.6% | 8.9 → 14.9% |
| Countries, trees without → with the new inputs | 17.7 → 18.4% | 18.5 → 19.0% | 18.8 → 20.0% | 16.3 → 17.5% |
| Countries, neural without → with the new inputs | 12.9 → 12.2% | 14.3 → 13.8% | 15.8 → 15.1% | 15.6 → 15.1% |

* Countries: v2 beat v1 in 20 of 30 years, +0.2 points on average (t 0.7: chance). The first comparison, on six
  of those years (1995, 2000, ..., 2020), had shown +0.9: a kind sample.
* The new inputs help the trees in 27 of 30 years (+0.9 points, t 5.7), most on trade, civil liberties,
  unemployment and democracy, but the neural model (8 numbers per country) does slightly better without them.
  Trees with all inputs averaged with a neural model without them was no better (+0.1, 18 of 30 years), so the
  forecast keeps one input set for both.
* Regions: v2 better in 12 of 26 (most in the Caribbean, the Pacific Islands, China, Russia & Eastern Europe;
  worst in North Africa, the Balkans & Türkiye, the Gulf). World: +3 to +7 points, one series, 30 overlapping
  years: a hint that the world-wide inputs (sector shares, yields, oil, copper) carry the global cycle.
* Is a booming industry a new era (`eras.py`)? Not on its own: in 1929–2024 the biggest booms in one
  industry's share of the US market were followed by slower US growth for one to three years (0.0% vs 2.6%
  the next year, t −1.9) and no change in world growth. Tech booms came before slightly faster productivity
  six years later (0.81% vs 0.57% a year, t 2.9, one of 27 tests). The 2026 AI chip boom (+8.3 points of the
  market in three years) is the largest on record, ahead of software in 2000 (+7.9).
* Fixed: chain-linking weighted each year's change by the year before's populations, so a spike while a
  population collapsed did not cancel (world war deaths before 1994 came out negative); rates and shares
  are floored at zero, and forecast bands stay inside each indicator's natural range.
* The forecast: the world score goes from 59.7 (2025) to 62.4 in 2032 (8 in 10: 60.4 to 64.9), led by safety
  (+8.5: war deaths falling) and knowledge (+8.2: internet, schooling); freedom (−1.4) and the planet (−1.4) slip.
* Known lean of the world forecasts (30-year backtest, v1 and v2 alike): war deaths came in too low 8 times in
  10, by about 0.9 per 100,000 at 3 and 6 years (each country's most likely path is peace, but new wars start
  somewhere every few years; without that bias the 2032 world score reads ~62.1); democracy was too hopeful
  almost every time; poverty fell faster than forecast every time. Next fix: forecast each country's expected
  war deaths, the chance of a new war included, not its most likely path.

## What the backtest says, version 1 (origins 1995–2024, 17 regions)

Skill is how much smaller the squared error is than "nothing changes", averaged over 32 indicators
(each floored at −100%). Columns: the nowcast, then 1, 3 and 6 years beyond it.

| | nowcast | +1 yr | +3 yrs | +6 yrs |
|---|---|---|---|---|
| Countries: trees + neural (the forecast) | +20% | +21% | +23% | +23% |
| Countries: boosted trees | +18% | +18% | +19% | +17% |
| Countries: neural latent state | +12% | +14% | +16% | +16% |
| Countries: linear panel | +15% | +13% | +4% | −13% |
| Countries: own trend | −11% | −22% | −41% | −48% |
| Regions: trees + neural, rolled up | +28% | +27% | +26% | +17% |
| Regions: trained on the 17 regions directly (trees) | +19% | +17% | +13% | −1% |
| World: trees + neural | +28% | +25% | +18% | +9% |

* Averaging the trees and the neural model beats both, at every level and horizon; the neural model alone
  roughly ties the trees at six years.
* Countries add information: the country model rolled up beats models trained on the regions themselves.
* The news and mood inputs help the nowcast (+18% vs +17%) and conflict deaths most (+9 points), and are a
  wash at longer horizons.
* The IMF's October forecasts beat it on income and inflation (they already hold three quarters of the
  year's data); the model beats the IMF on the current account at the nowcast and at 3 years.
* Nasdaq head: nothing beat buy-and-hold at 1, 3 or 6 years, out of sample. The world model describes the
  world; it gives no market-timing edge on its own.
* Country markets (`markets.py`, plan written before the run in `MARKETS_PLAN.md`): each December, buy the
  stock markets of the third of countries the backtest forecast expected to improve most over the next three
  years, hold a year, 1997–2025 (29 years, ~80 markets, S&P country indices in US dollars, price only). The
  picks returned 9.3% a year, the same as every country (9.3%): edge +0.0 points (95% range −2.5 to +2.5),
  ahead in 12 of 29 years. None of the four signals passed the pre-registered bar (t above 2 and 60% of
  years); the closest, next year's forecast growth, made +1.1 points a year (t 0.9, 62% of years). Page:
  https://claude.ai/artifact/47K1UU3SeHdcRaj2H8rbG9

## Files

| | |
|---|---|
| `catalog.py` | the indicators: source, transform, goalposts, dimension |
| `regions.py` | the 26 regions |
| `fetch.py`, `news.py`, `panel.py` | download, the GDELT news block, the panel |
| `features.py` | the as-of feature builder and publication lags |
| `models.py`, `latent.py` | baselines, ridge, trees; the neural latent-state model |
| `aggregate.py` | region and world roll-ups |
| `backtest.py`, `score.py` | rolling-origin backtests and the scorecard |
| `forecast.py`, `heads.py` | the final forecast, bands, scores and latent map; the Nasdaq head |
| `markets.py`, `MARKETS_PLAN.md` | the country stock-market test and its plan, written before it ran |
| `eras.py` | the direct test: does a booming industry signal faster growth? |
| `mapgen.py`, `page.py`, `page/index.html` | the world map (Equal Earth) and the page |
| `infographic.py` | one static image of the forecast (rendered with Playwright for Node) |

## Not in v1

A sub-national layer (US states, cities), more heads, and an experiment that ranks each year's most
important news with a language model (kept aside: a model trained after the fact knows which events
turned out to matter, which would leak hindsight into the backtest).
