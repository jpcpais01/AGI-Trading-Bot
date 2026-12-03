#!/usr/bin/env bash
# Read-only smoke test against the real Hyperliquid API. Sends no orders (DESK_LIVE unset).
set -euo pipefail
# NEVER trade from the smoke test, even in an environment where the desk is live.
unset DESK_LIVE HL_AGENT_KEY
python -m desk markets --top 15
python -m desk quote NVDA XYZ100
python -m desk candles NVDA --interval 1h --n 48 --show 3
python -m desk levels NVDA
python -m desk levels XYZ100 --side short
python -m desk status
python -m desk brief --coin LLY | head -4
python -m desk scout --top 3 > "${TMPDIR:-/tmp}/scout_smoke.txt" && head -20 "${TMPDIR:-/tmp}/scout_smoke.txt"
PX=$(python -c "from desk import core as K; print(K.book('xyz:NVDA')[2])")
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.98,2))") --tp $(python -c "print(round($PX*1.05,2))") --horizon 2h --thesis "smoke test"
python -m desk open NVDA short --stop $(python -c "print(round($PX*0.98,2))") --horizon 2h --thesis "must be rejected (wrong-side stop)" && exit 1 || echo "OK: wrong-side stop rejected"
python -m desk open BTC long --stop 1 --horizon 2h --thesis "must be rejected (crypto)" && exit 1 || echo "OK: crypto rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.98,2))") --risk-pct 9 --horizon 2h --thesis "must be rejected (risk)" && exit 1 || echo "OK: >5% risk rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.98,2))") --tp $(python -c "print(round($PX*1.01,2))") --horizon 2h --thesis "must be rejected (R:R 0.5)" && exit 1 || echo "OK: TP closer than stop rejected"
python -m desk limit NVDA long --px $(python -c "print(round($PX*0.97,2))") --stop $(python -c "print(round($PX*0.95,2))") --tp $(python -c "print(round($PX*1.03,2))") --expires 6h --horizon 2h --thesis "smoke test limit"
python -m desk book
python -m desk limit NVDA long --px $(python -c "print(round($PX*1.02,2))") --stop $(python -c "print(round($PX*0.95,2))") --horizon 2h --thesis "must be rejected (marketable)" && exit 1 || echo "OK: marketable limit rejected"
python -m desk limit NVDA long --px $(python -c "print(round($PX*0.97,2))") --stop $(python -c "print(round($PX*0.95,2))") --expires 10d --horizon 2h --thesis "must be rejected (expiry)" && exit 1 || echo "OK: >7d expiry rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.995,2))") --tp $(python -c "print(round($PX*1.02,2))") --horizon 5d --thesis "must be rejected (noise takes the stop)" && exit 1 || echo "OK: stop inside the horizon's noise rejected"
python -m desk levels SKHX --side long --horizon 2d | tail -3
python -m desk orders
python tests_unit.py
python watcher/watch.py
