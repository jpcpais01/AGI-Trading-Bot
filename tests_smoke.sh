#!/usr/bin/env bash
# Read-only smoke test against the real Hyperliquid API. Sends no orders (DESK_LIVE unset).
set -euo pipefail
# NEVER trade from the smoke test, even in an environment where the desk is live.
unset DESK_LIVE HL_AGENT_KEY
python -m desk markets --top 15
python -m desk quote NVDA XYZ100
python -m desk candles NVDA --interval 1h --n 48 --show 3
python -m desk status
python -m desk scout --top 3 | head -20
PX=$(python -c "from desk import core as K; print(K.book('xyz:NVDA')[2])")
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.98,2))") --tp $(python -c "print(round($PX*1.05,2))") --thesis "smoke test"
python -m desk open NVDA short --stop $(python -c "print(round($PX*0.98,2))") --thesis "must be rejected (wrong-side stop)" && exit 1 || echo "OK: wrong-side stop rejected"
python -m desk open BTC long --stop 1 --thesis "must be rejected (crypto)" && exit 1 || echo "OK: crypto rejected"
python -m desk open NVDA long --stop $(python -c "print(round($PX*0.98,2))") --risk-pct 9 --thesis "must be rejected (risk)" && exit 1 || echo "OK: >5% risk rejected"
python watcher/watch.py
