#!/usr/bin/env bash
# Rebuild the fade-vs-ride study end to end. Needs the shared history in $HIST (daily_market.parquet, markets.parquet,
# event_markets.parquet: built by the "nothing ever happens" study) and writes its own working files to $WORK.
#   HIST=/mnt/project-files/poly-history WORK=~/data/poly bash experiments/fade_vs_ride/run_all.sh
set -euo pipefail
HIST=${HIST:-/mnt/project-files/poly-history}
WORK=${WORK:-$HOME/data/poly}
mkdir -p "$WORK"
cd "$(dirname "$0")/../.."
M=experiments.fade_vs_ride

# 1. Every closed event since the CLOB launch, with its tags and markets (~25 min for ~600k events; only events
#    created before the data end matter, so it can be stopped once it passes it: it is resumable and the reader
#    tolerates a half-written file).
[ -f "$WORK/gamma_events_closed.jsonl.gz" ] || python -m $M.fetch_events --out "$WORK/gamma_events_closed.jsonl.gz"

# 2. Labels (area, type, today's fee rate, dates, resolved payout, YES token): the shared market table, with our
#    events' tags; intraday markets from our events pull carry their close time so the universe can drop them.
python -m $M.build_meta --shared "$HIST" --events "$WORK/gamma_events_closed.jsonl.gz" --out "$WORK/markets_meta.parquet"

# 3. The universe (top 300 a day by trailing 7-day volume, $10k floor, open at the end of the day), then a label for
#    every market in it: from our events pull, then Gamma's /markets by id for the rest. Learning a market's close
#    time can drop it from a day's top 300 and let another in, so repeat until nothing is missing.
python -m $M.build_panel --daily "$HIST/daily_market.parquet" --meta "$WORK/markets_meta.parquet" --tokens-only \
  --out "$WORK/universe_ids.csv"
python -m $M.build_meta --shared "$HIST" --events "$WORK/gamma_events_closed.jsonl.gz" \
  --universe "$WORK/universe_ids.csv" --out "$WORK/markets_meta.parquet"
for _ in $(seq 10); do
  python -m $M.build_panel --daily "$HIST/daily_market.parquet" --meta "$WORK/markets_meta.parquet" --tokens-only \
    --out "$WORK/universe_ids.csv"
  python -m $M.fill_missing --meta "$WORK/markets_meta.parquet" --universe "$WORK/universe_ids.csv" | tee "$WORK/fill.log"
  grep -Eq "^[0-9]+ universe markets, [01] without labels" "$WORK/fill.log" && break
done

# 4. Their daily CLOB price at ~00:00 UTC (~5 min per 20k markets; resumable).
python -m $M.fetch_prices --tokens "$WORK/universe_ids.csv" --out "$WORK/clob_daily.parquet" --workers 6

# 5. The panel, the study, the page.
python -m $M.build_panel --daily "$HIST/daily_market.parquet" --meta "$WORK/markets_meta.parquet" \
  --clob "$WORK/clob_daily.parquet" --out "$WORK/panel.parquet"
python -m $M.analyze --panel "$WORK/panel.parquet" --out experiments/fade_vs_ride/results.json
python -m $M.page --results experiments/fade_vs_ride/results.json --copy experiments/fade_vs_ride/copy.json \
  --out experiments/fade_vs_ride/page.html
