"""Investor-channel data for round 2: monthly trading volume and yearly revenue per company (Yahoo Finance)."""
import time, concurrent.futures as cf
from pathlib import Path
import pandas as pd, yfinance as yf

B = Path(__file__).parent / "data" / "broad"


def volume(tickers):
    frames = []
    for i in range(0, len(tickers), 150):
        part = tickers[i:i + 150]
        df = yf.download(part, start="2021-11-01", interval="1mo", auto_adjust=False, group_by="ticker",
                         threads=True, progress=False)
        frames.append(pd.DataFrame({t: df[t]["Volume"] for t in part if t in df.columns.get_level_values(0)}))
        time.sleep(2)
    pd.concat(frames, axis=1).to_csv(B / "monthly_volume.csv")


def revenue_one(t):
    for k in range(3):
        try:
            inc = yf.Ticker(t).get_income_stmt(freq="yearly")
            if inc is None or inc.empty or "TotalRevenue" not in inc.index:
                return t, {}
            r = inc.loc["TotalRevenue"].dropna()
            return t, {str(pd.Timestamp(d).date()): float(v) for d, v in r.items()}
        except Exception:
            time.sleep(4 * (k + 1))
    return t, {}


if __name__ == "__main__":
    u = pd.read_csv(B / "universe.csv")
    tick = sorted(u.price_ticker.unique())
    volume(tick)
    rows = []
    with cf.ThreadPoolExecutor(5) as ex:
        for t, rv in ex.map(revenue_one, tick):
            rows += [dict(ticker=t, fiscal_end=d, revenue=v) for d, v in rv.items()]
    pd.DataFrame(rows).to_csv(B / "revenue_yearly.csv", index=False)
    print("volume + revenue for", len(tick), "tickers;", pd.DataFrame(rows).ticker.nunique(), "with revenue")
