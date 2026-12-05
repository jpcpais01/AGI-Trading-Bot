"""Binance hourly closes for BTC, ETH, SOL and XRP (public data-api.binance.vision), Nov 2022 - Oct 2026.

Usage: python -I get_spot.py OUT.parquet
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request

import pandas as pd

URL = "https://data-api.binance.vision/api/v3/klines?symbol={s}&interval=1h&startTime={t}&limit=1000"


def main() -> int:
    out = sys.argv[1]
    rows = []
    for sym in ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"):
        t = int(pd.Timestamp("2022-10-01", tz="UTC").timestamp() * 1000)
        end = int(pd.Timestamp("2026-10-10", tz="UTC").timestamp() * 1000)
        while t < end:
            with urllib.request.urlopen(URL.format(s=sym, t=t), timeout=30) as r:
                k = json.loads(r.read())
            if not k:
                break
            rows += [(sym, int(x[0]) // 1000, float(x[4])) for x in k]
            t = int(k[-1][0]) + 3600 * 1000
            time.sleep(0.05)
        print(sym, len(rows), flush=True)
    pd.DataFrame(rows, columns=["sym", "open_ts", "close"]).to_parquet(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
