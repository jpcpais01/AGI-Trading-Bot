"""Download the price and share-count history the name-beauty backtest needs (Yahoo Finance via yfinance).

Universe = every S&P 500 member since Nov 2021 (point-in-time list from github.com/fja05680/sp500, through
2026-08-18, plus the current list from github.com/datasets/s-and-p-500-companies) and the big US-listed US
companies outside the index (Strategy, Snowflake, the 2026 IPOs such as SpaceX and Anthropic, ...). Market cap is
computed per month from Yahoo's share-count history times the price, so the top 100 is ranked point in time.
"""
import io, json, sys, time, concurrent.futures as cf
from pathlib import Path
import pandas as pd, requests, yfinance as yf

D = Path(__file__).parent / "data"; D.mkdir(exist_ok=True)
RAW = "https://raw.githubusercontent.com"
EXTRA = ["SPCX", "ANT", "CBRS", "QNT", "MDLN", "CRWV", "SNOW", "RBLX", "NET", "RIVN", "TEAM", "LNG", "MSTR", "FIG",
         "CRCL", "CHYM"]
BENCH = ["QQQ", "SPY", "RSP"]


def universe():
    hist = pd.read_csv(io.StringIO(requests.get(
        f"{RAW}/fja05680/sp500/master/S%26P%20500%20Historical%20Components%20%26%20Changes%20(Updated).csv",
        timeout=60).text))
    hist["date"] = pd.to_datetime(hist["date"])
    hist.to_csv(D / "sp500_history.csv", index=False)
    cur = pd.read_csv(io.StringIO(requests.get(
        f"{RAW}/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=60).text))
    cur.to_csv(D / "sp500_current.csv", index=False)
    tick = set()
    for s in hist.loc[hist["date"] >= "2021-11-01", "tickers"]:
        tick.update(s.split(","))
    tick |= set(cur["Symbol"]) | set(EXTRA)
    return sorted(t.replace(".", "-") for t in tick)


def prices(tickers):
    df = yf.download(tickers + BENCH, start="2021-10-01", auto_adjust=False, group_by="ticker", threads=True,
                     progress=False)
    close = pd.DataFrame({t: df[t]["Close"] for t in tickers + BENCH if t in df.columns.get_level_values(0)})
    adj = pd.DataFrame({t: df[t]["Adj Close"] for t in tickers + BENCH if t in df.columns.get_level_values(0)})
    close.dropna(axis=1, how="all").to_csv(D / "close.csv")
    adj.dropna(axis=1, how="all").to_csv(D / "adjclose.csv")
    return [t for t in tickers if t in close.columns and close[t].notna().any()]


def shares_one(t):
    for attempt in range(4):
        try:
            tk = yf.Ticker(t)
            s = tk.get_shares_full(start="2021-01-01")
            sp = tk.splits
            return t, (None if s is None else s), sp
        except Exception as e:  # rate limits: back off
            time.sleep(5 * (attempt + 1))
    return t, None, None


def shares(tickers):
    rows, splits = [], []
    with cf.ThreadPoolExecutor(6) as ex:
        for t, s, sp in ex.map(shares_one, tickers):
            if s is not None and len(s):
                ix = pd.to_datetime(s.index, utc=True).tz_convert(None).normalize()
                rows.append(pd.DataFrame({"ticker": t, "date": ix, "shares": s.values}))
            if sp is not None and len(sp):
                ix = pd.to_datetime(sp.index, utc=True).tz_convert(None).normalize()
                splits.append(pd.DataFrame({"ticker": t, "date": ix, "ratio": sp.values}))
    pd.concat(rows).to_csv(D / "shares.csv", index=False)
    pd.concat(splits).to_csv(D / "splits.csv", index=False)


if __name__ == "__main__":
    tk = universe()
    print("candidates", len(tk))
    ok = prices(tk)
    print("with prices", len(ok), "missing", sorted(set(tk) - set(ok)))
    json.dump(ok, open(D / "tickers_with_prices.json", "w"))
    shares(ok)
    print("done")
