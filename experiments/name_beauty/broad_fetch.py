"""Round 2 data: every S&P 500 member since 2005 (point in time), monthly total-return prices, names and sectors.

Membership: github.com/fja05680/sp500 (to 2026-08-18), then the current list (github.com/datasets/...).
Prices, names and sectors: Yahoo Finance. Companies that left the market long ago have no Yahoo prices; the
coverage per year is reported by broad_test.py.
"""
import json, time, concurrent.futures as cf
from pathlib import Path
import pandas as pd, requests, yfinance as yf

D = Path(__file__).parent / "data"; B = D / "broad"; B.mkdir(parents=True, exist_ok=True)


def members():
    h = pd.read_csv(D / "sp500_history.csv", parse_dates=["date"]).sort_values("date")
    cur = pd.read_csv(D / "sp500_current.csv")
    me = pd.date_range("2004-12-31", "2026-11-30", freq="ME")
    out = {}
    for d in me:
        if d > pd.Timestamp("2026-08-31"):
            tick = list(cur.Symbol)
        else:
            tick = h[h.date <= d].iloc[-1].tickers.split(",")
        out[str(d.date())] = sorted({t.replace(".", "-") for t in tick})
    json.dump(out, open(B / "members.json", "w"))
    return out


def prices(tickers):
    frames = []
    for i in range(0, len(tickers), 150):
        part = tickers[i:i + 150]
        df = yf.download(part, start="2004-11-01", interval="1mo", auto_adjust=False, group_by="ticker",
                         threads=True, progress=False)
        frames.append(pd.DataFrame({t: df[t]["Adj Close"] for t in part if t in df.columns.get_level_values(0)}))
        time.sleep(2)
    px = pd.concat(frames, axis=1).dropna(axis=1, how="all")
    px.to_csv(B / "monthly_adjclose.csv")
    return list(px.columns)


S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0"


def lookup(t):
    for k in range(4):
        try:
            r = S.get("https://query2.finance.yahoo.com/v1/finance/search",
                      params={"q": t, "quotesCount": 6, "newsCount": 0}, timeout=20)
            if r.status_code == 429:
                time.sleep(10 * (k + 1)); continue
            for q in r.json().get("quotes", []):
                if q.get("symbol") == t:
                    return t, q.get("longname") or q.get("shortname"), q.get("sector") or q.get("sectorDisp")
            return t, None, None
        except Exception:
            time.sleep(5 * (k + 1))
    return t, None, None


if __name__ == "__main__":
    mem = members()
    tick = sorted({t for v in mem.values() for t in v})
    print("members since 2005:", len(tick))
    have = prices(tick)
    print("with Yahoo prices:", len(have))
    with cf.ThreadPoolExecutor(4) as ex:
        rows = list(ex.map(lookup, have))
    pd.DataFrame(rows, columns=["ticker", "name", "sector"]).to_csv(B / "names_yahoo.csv", index=False)
    print("named:", sum(1 for r in rows if r[1]))
