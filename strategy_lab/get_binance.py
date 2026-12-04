"""Binance spot 1-second klines (data.binance.vision, public) -> parquet (ts seconds, open, high, low, close, volume).
Used as the proxy for the Chainlink BTC/USD and ETH/USD streams the up/down markets settle on."""
import io, os, sys, zipfile, datetime as dt
import requests, pandas as pd
OUT = '/home/user/data/binance'
UA = {'User-Agent': 'Mozilla/5.0 strategy-lab'}
cols = ['open_time', 'open', 'high', 'low', 'close', 'volume', 'close_time', 'qvol', 'trades', 'tbb', 'tbq', 'ignore']

def fetch(url, out):
    if os.path.exists(out):
        return 'skip'
    r = requests.get(url, headers=UA, timeout=300)
    if r.status_code != 200:
        return f'HTTP {r.status_code}'
    z = zipfile.ZipFile(io.BytesIO(r.content))
    df = pd.read_csv(z.open(z.namelist()[0]), header=None, names=cols)
    t = df.open_time.astype('int64')
    t = (t // 1_000_000) if t.iloc[0] > 1e14 else (t // 1000)  # microseconds since 2025, else ms
    pd.DataFrame({'ts': t.astype('int64'), 'open': df.open, 'high': df.high, 'low': df.low,
                  'close': df.close, 'volume': df.volume}).to_parquet(out, index=False)
    return len(df)

for sym in sys.argv[1].split(','):
    months = pd.period_range('2025-10', '2026-11', freq='M')
    for m in months:
        url = f'https://data.binance.vision/data/spot/monthly/klines/{sym}/1s/{sym}-1s-{m}.zip'
        r = fetch(url, f'{OUT}/{sym}-{m}.parquet')
        print(sym, m, r, flush=True)
        if isinstance(r, str) and r.startswith('HTTP'):  # month not published yet: daily files
            for d in pd.date_range(m.start_time, m.end_time.normalize()):
                ds = d.strftime('%Y-%m-%d')
                url = f'https://data.binance.vision/data/spot/daily/klines/{sym}/1s/{sym}-1s-{ds}.zip'
                print(sym, ds, fetch(url, f'{OUT}/{sym}-{ds}.parquet'), flush=True)
    for d in pd.date_range('2026-12-01', dt.date.today() - dt.timedelta(days=1)):
        ds = d.strftime('%Y-%m-%d')
        url = f'https://data.binance.vision/data/spot/daily/klines/{sym}/1s/{sym}-1s-{ds}.zip'
        print(sym, ds, fetch(url, f'{OUT}/{sym}-{ds}.parquet'), flush=True)
