"""Hourly Binance klines (data-api.binance.vision, public) for the crypto price markets.
Usage: python -I get_klines.py BTCUSDT ETHUSDT SOLUSDT XRPUSDT DOGEUSDT   (writes klines/<SYM>.parquet next to it)"""
import json, sys, time, urllib.request
from pathlib import Path
import pandas as pd
out = Path(__file__).resolve().parent / "klines"
out.mkdir(exist_ok=True)
start = int(pd.Timestamp("2022-10-01", tz="UTC").timestamp() * 1000)
end = int(pd.Timestamp("2026-10-06", tz="UTC").timestamp() * 1000)
for sym in sys.argv[1:]:
    rows, t = [], start
    while t < end:
        url = f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval=1h&startTime={t}&limit=1000"
        for k in range(4):
            try:
                data = json.loads(urllib.request.urlopen(url, timeout=30).read())
                break
            except Exception as e:
                time.sleep(2 ** k)
        else:
            raise SystemExit(f"failed {url}")
        if not data:
            break
        rows += [(r[0], float(r[1]), float(r[2]), float(r[3]), float(r[4])) for r in data]
        t = data[-1][0] + 3600_000
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close"]).drop_duplicates("ts")
    df.to_parquet(out / f"{sym}.parquet")
    print(sym, len(df), pd.Timestamp(df.ts.min(), unit="ms"), pd.Timestamp(df.ts.max(), unit="ms"), flush=True)
