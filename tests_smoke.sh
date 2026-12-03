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
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.98,2))") --tp $(python -c "print(round($PX*1.05,2))") --horizon 2h --role tactical --thesis "smoke test"
python -m desk open XYZ100 long --stop $(python -c "print(round($IX*0.93))") --weight 0.5 --role core --horizon 3w --noise-ok "smoke" --thesis "smoke test: weight sizing, multi-week"
python -m desk open XYZ100 long --stop $(python -c "print(round($IX*0.93))") --weight 0.9 --role core --horizon 3w --noise-ok "smoke" --thesis "must be rejected (0.9x at a 7% stop loses > 5%)" && exit 1 || echo "OK: weight past the 5% cap rejected"
python -m desk open XYZ100 long --stop $(python -c "print(round($IX*0.97))") --weight 1.2 --role core --horizon 3w --noise-ok "smoke" --thesis "must be rejected (past 2x of the portfolio's half)" && exit 1 || echo "OK: portfolio team past 2x of its half rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.98,2))") --horizon 4d --role tactical --thesis "must be rejected (tactical holds 3 days at most)" && exit 1 || echo "OK: tactical horizon past 3 days rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.9,2))") --horizon 3d --role theme --thesis "must be rejected (portfolio holds a week or more)" && exit 1 || echo "OK: portfolio horizon under a week rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.98,2))") --horizon 9w --role theme --thesis "must be rejected (past 8 weeks)" && exit 1 || echo "OK: horizon past 8 weeks rejected"
python -m desk open NVDA short --stop $(python -c "print(round($PX*0.98,2))") --horizon 2h --role tactical --thesis "must be rejected (wrong-side stop)" && exit 1 || echo "OK: wrong-side stop rejected"
python -m desk open BTC long --stop 1 --horizon 2h --role tactical --thesis "must be rejected (crypto)" && exit 1 || echo "OK: crypto rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.98,2))") --risk-pct 9 --horizon 2h --role tactical --thesis "must be rejected (risk)" && exit 1 || echo "OK: >5% risk rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.98,2))") --tp $(python -c "print(round($PX*1.01,2))") --horizon 2h --role tactical --thesis "must be rejected (R:R 0.5)" && exit 1 || echo "OK: TP closer than stop rejected"
python -m desk limit NVDA long --px $(python -c "print(round($PX*0.97,2))") --stop $(python -c "print(round($PX*0.95,2))") --tp $(python -c "print(round($PX*1.03,2))") --expires 6h --horizon 2h --role tactical --thesis "smoke test limit"
python -m desk book
python -m desk limit NVDA long --px $(python -c "print(round($PX*1.02,2))") --stop $(python -c "print(round($PX*0.95,2))") --horizon 2h --role tactical --thesis "must be rejected (marketable)" && exit 1 || echo "OK: marketable limit rejected"
python -m desk limit NVDA long --px $(python -c "print(round($PX*0.97,2))") --stop $(python -c "print(round($PX*0.95,2))") --expires 10d --horizon 2h --role tactical --thesis "must be rejected (expiry)" && exit 1 || echo "OK: >7d expiry rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.995,2))") --tp $(python -c "print(round($PX*1.02,2))") --horizon 2w --role theme --thesis "must be rejected (noise takes the stop)" && exit 1 || echo "OK: stop inside the horizon's noise rejected"
python -m desk add NVDA --notional 20 --why "must be rejected (no position)" && exit 1 || echo "OK: add without a position rejected"
python -m desk pause --reason "smoke"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.98,2))") --horizon 2h --role tactical --thesis "must be rejected (paused)" && exit 1 || echo "OK: paused desk takes no risk"
python -m desk resume
python -m desk levels SKHX --side long --horizon 2d | tail -3
python -m desk orders
python tests_unit.py
python watcher/watch.py
