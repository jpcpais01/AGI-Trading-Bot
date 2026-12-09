#!/usr/bin/env bash
# Read-only smoke test against the real Hyperliquid API. Sends no orders (DESK_LIVE unset).
set -euo pipefail
# NEVER trade from the smoke test, even in an environment where the desk is live.
unset DESK_LIVE HL_AGENT_KEY HL_ACCOUNT_ADDRESS  # and paper, so a live account's positions never change the result
# A throwaway journal: the smoke run never reads or writes the desk's real one (which may be paused or locked).
DESK_JOURNAL="$(mktemp -d)"
export DESK_JOURNAL
echo '{"paper_equity": 100.0}' > "$DESK_JOURNAL/state.json"
python -m desk markets --top 15
python -m desk quote NVDA XYZ100
python -m desk candles NVDA --interval 1h --n 48 --show 3
python -m desk levels NVDA --horizon 1d
python -m desk levels XYZ100 --side short --horizon 2d
python -m desk levels XYZ100 --side long --horizon 3w | tail -4
python -m desk status
python -m desk status | grep -q "AGENDA: BUILD"
python -m desk brief --coin LLY | head -4
python -m desk scout --top 3 > "${TMPDIR:-/tmp}/scout_smoke.txt" && head -24 "${TMPDIR:-/tmp}/scout_smoke.txt"
grep -q "TOP 8 PORTFOLIO LONGS" "${TMPDIR:-/tmp}/scout_smoke.txt"
PX=$(python -c "from desk import core as K; print(K.book('xyz:NVDA')[2])")
IX=$(python -c "from desk import core as K; print(K.book('xyz:XYZ100')[2])")
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.85,2))") --weight 0.2 --horizon 6w --role theme --noise-ok "smoke" --thesis "smoke test: a theme sized by weight"
python -m desk open XYZ100 long --stop liq --weight 0.6 --role core --horizon 8w --journal-dry --thesis "smoke test: the core with a disaster stop" | tee "${TMPDIR:-/tmp}/core_smoke.txt"
grep -q "DISASTER STOP" "${TMPDIR:-/tmp}/core_smoke.txt"
python -m desk open SNDK long --stop $(python -c "from desk import core as K; print(round(K.book('xyz:SNDK')[2]*0.55,2))") --weight 0.105 --role theme --horizon 8w --noise-ok "smoke" --journal-dry --thesis "smoke test: a wide stop runs below 2x" | grep "LEVERAGE 1.8x"
python -m desk review XYZ100 --next 1w --horizon 10w --why "smoke: re-underwritten"
python -m desk close XYZ100 --reason "smoke"
python -m desk open XYZ100 long --stop $(python -c "print(round($IX*0.93))") --weight 0.9 --role core --horizon 8w --noise-ok "smoke" --thesis "must be rejected (0.9x at a 7% stop loses > 5%)" && exit 1 || echo "OK: weight past the 5% cap rejected"
python -m desk open SP500 long --stop liq --weight 1.2 --role core --horizon 8w --thesis "must be rejected (the core indices past 1.0x of NAV)" && exit 1 || echo "OK: core past 1.0x of NAV rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.99,2))") --weight 1.8 --role theme --horizon 3w --noise-ok "smoke" --thesis "must be rejected (past the book's 1.7x)" && exit 1 || echo "OK: weight past 1.7x of NAV rejected"
python -m desk open IREN long --stop liq --weight 0.12 --role theme --horizon 6w --noise-ok "smoke" --journal-dry --thesis "smoke: a stock's stop near liquidation is a thesis stop, inside the caps" > "${TMPDIR:-/tmp}/liq_smoke.txt"
grep -q "(liq)" "${TMPDIR:-/tmp}/liq_smoke.txt" && ! grep -q "DISASTER STOP" "${TMPDIR:-/tmp}/liq_smoke.txt" && echo "OK: a stock's liq stop counts in the caps"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.05,2))") --weight 0.05 --role theme --horizon 6w --thesis "must be rejected (no leverage can hold a 95% stop)" && exit 1 || echo "OK: a stop past liquidation even at 1x rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.85,2))") --weight 0.2 --horizon 10d --role theme --noise-ok "smoke" --thesis "must be rejected (holdings run 2 weeks at least)" && exit 1 || echo "OK: horizon under 2 weeks rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.85,2))") --weight 0.2 --horizon 27w --role theme --noise-ok "smoke" --thesis "must be rejected (past 26 weeks)" && exit 1 || echo "OK: horizon past 26 weeks rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.98,2))") --horizon 3w --role tactical --thesis "must be rejected (no tactical team)" 2>/dev/null && exit 1 || echo "OK: tactical role rejected"
python -m desk open NVDA short --stop $(python -c "print(round($PX*0.98,2))") --weight 0.2 --horizon 3w --role theme --thesis "must be rejected (wrong-side stop)" && exit 1 || echo "OK: wrong-side stop rejected"
python -m desk open BTC long --stop 1 --weight 0.2 --horizon 3w --role theme --thesis "must be rejected (crypto)" && exit 1 || echo "OK: crypto rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.85,2))") --risk-pct 9 --horizon 6w --role theme --thesis "must be rejected (risk)" && exit 1 || echo "OK: >5% risk rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.90,2))") --tp $(python -c "print(round($PX*1.05,2))") --weight 0.2 --horizon 6w --role theme --thesis "must be rejected (R:R 0.5)" && exit 1 || echo "OK: TP closer than stop rejected"
python -m desk limit NVDA long --px $(python -c "print(round($PX*0.97,2))") --stop $(python -c "print(round($PX*0.85,2))") --weight 0.15 --expires 2d --horizon 6w --role theme --noise-ok "smoke" --thesis "smoke test limit"
python -m desk book
python -m desk book | grep -q "ETFs +"
python -m desk forecast add --line "Quant: FORECAST: NVDA 8w base +4% p0.6 bear -12% p0.4 — smoke"
python -m desk forecast score | grep -q "NVDA"
python -m desk levels NVDA --side long --horizon 8w | grep -q "THESIS-BREAK LEVELS"
python -m desk limit NVDA long --px $(python -c "print(round($PX*1.02,2))") --stop $(python -c "print(round($PX*0.85,2))") --weight 0.15 --horizon 6w --role theme --thesis "must be rejected (marketable)" && exit 1 || echo "OK: marketable limit rejected"
python -m desk limit NVDA long --px $(python -c "print(round($PX*0.97,2))") --stop $(python -c "print(round($PX*0.85,2))") --weight 0.15 --expires 10d --horizon 6w --role theme --thesis "must be rejected (expiry)" && exit 1 || echo "OK: >7d expiry rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.995,2))") --tp $(python -c "print(round($PX*1.02,2))") --weight 0.2 --horizon 3w --role theme --thesis "must be rejected (noise takes the stop)" && exit 1 || echo "OK: stop inside the horizon's noise rejected"
python -m desk add NVDA --notional 20 --why "must be rejected (no position)" && exit 1 || echo "OK: add without a position rejected"
python -m desk pause --reason "smoke"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.85,2))") --weight 0.2 --horizon 6w --role theme --noise-ok "smoke" --thesis "must be rejected (paused)" && exit 1 || echo "OK: paused desk takes no risk"
python -m desk resume
python -m desk levels SKHX --side long --horizon 6w | tail -3
python -m desk orders
python tests_unit.py
python watcher/watch.py
POLY_JOURNAL="$(mktemp -d)" POLY_WATCH_STATE="$(mktemp -u)" python watcher/poly_watch.py   # the Polymarket move watcher, on an empty book
python tests_poly.py
python tests_doom.py      # the doomsday strategy (doom/): offline
python tests_watchers.py   # the watchers on João's server (watcher/server.py): offline
