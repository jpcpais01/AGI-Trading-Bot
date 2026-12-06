"""QQQ daily candles (and a few side series) cached on disk, so a test is one line.

    from experiments.cosmic import data
    m = data.market()            # every QQQ session since 1999, with the day split into two legs
    m.loc[data.WINDOW]           # the test window, 2022 to now
    data.refresh()               # pull fresh prices from Yahoo (only Yahoo is reachable from the cloud box)

Columns of market():
    open high low close volume div   raw Yahoo bars (split-adjusted, not dividend-adjusted), div on its ex-date
    r_on   overnight leg: previous close -> this open, dividend included (the price drops by it at the open)
    r_id   intraday leg: this open -> this close
    r_cc   whole day: previous close -> this close, dividend included ((1+r_on)*(1+r_id)-1, to 1e-6)
    rf_on, rf_id   what idle cash earns over each leg (13-week T-bill, ^IRX, known at the previous close),
                   split by the hours each leg lasts (a weekend sits in the overnight leg)
    gap_days       calendar days since the previous session

Periods (by session date):
    WINDOW 2022-01-03 .. today     the test window (João, 2026-12-06: one window, no holdout; the
                                   random-calendar test is the luck filter)
    PAST   1999-03-10 .. 2021-12-31  older history, for an optional second look at anything that survives
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CACHE = HERE / "data"
CACHE.mkdir(exist_ok=True)

WINDOW = slice("2022-01-01", "2099-12-31")
PAST = slice("1999-01-01", "2021-12-31")

YAHOO = {
    "QQQ": "qqq",
    "^IRX": "irx",      # 13-week T-bill yield, percent
    "SPY": "spy",
    "^VIX": "vix",
    "^VIX9D": "vix9d",
    "^VIX3M": "vix3m",
    "BTC-USD": "btc",   # daily bars close at 00:00 UTC
    "TLT": "tlt",
    "GLD": "gld",
    "^N225": "n225",    # Tokyo closes 01:00-02:00 New York time, before the US open
    "^HSI": "hsi",      # Hong Kong closes 03:00-04:00 New York time
    "^KS11": "kospi",   # Seoul closes 01:30-02:30 New York time
    "JPY=X": "usdjpy",
    "HG=F": "copper",
    "GC=F": "gold",
    "^TNX": "tnx",
}


def _fetch(ticker: str, start: str = "1999-01-01") -> pd.DataFrame:
    import yfinance as yf  # imported lazily: loading the cache needs no network

    for attempt in range(4):
        try:
            h = yf.Ticker(ticker).history(start=start, auto_adjust=False, actions=True)
            if len(h):
                break
        except Exception as e:  # Yahoo rate-limits now and then
            print(f"{ticker}: {e}; retrying")
        time.sleep(10 * (attempt + 1))
    else:
        raise RuntimeError(f"no data for {ticker}")
    h.index = pd.to_datetime(h.index.date)
    h.index.name = "date"
    h.columns = [c.lower().replace(" ", "_") for c in h.columns]
    keep = [c for c in ["open", "high", "low", "close", "adj_close", "volume", "dividends", "stock_splits"] if c in h]
    return h[keep]


def refresh(tickers=None) -> None:
    """Download every series again and overwrite the cache."""
    for t in tickers or YAHOO:
        df = _fetch(t)
        df.to_csv(CACHE / f"{YAHOO[t]}.csv")
        print(f"{t}: {len(df)} rows, {df.index[0].date()} .. {df.index[-1].date()}")


def series(name: str) -> pd.DataFrame:
    """One cached Yahoo series by its short name (qqq, irx, spy, vix, btc, tlt, gld)."""
    path = CACHE / f"{name}.csv"
    if not path.exists():
        ticker = {v: k for k, v in YAHOO.items()}[name]
        refresh([ticker])
    return pd.read_csv(path, index_col="date", parse_dates=True)


def market() -> pd.DataFrame:
    """QQQ sessions with both legs, their returns and what cash earned meanwhile."""
    q = series("qqq")
    m = pd.DataFrame(index=q.index)
    for c in ["open", "high", "low", "close", "volume"]:
        m[c] = q[c]
    m["div"] = q["dividends"].fillna(0.0)
    prev_close = m["close"].shift(1)
    m["r_on"] = (m["open"] + m["div"]) / prev_close - 1
    m["r_id"] = m["close"] / m["open"] - 1
    m["r_cc"] = (m["close"] + m["div"]) / prev_close - 1
    m["gap_days"] = (m.index.to_series().diff().dt.days).astype("float")

    irx = series("irx")["close"].reindex(m.index).ffill()
    rate = irx.shift(1).ffill() / 100.0                     # known at the previous close
    hours_on = m["gap_days"] * 24 - 6.5                      # 16:00 -> 09:30, weekends included
    m["rf_on"] = rate * hours_on / 24 / 360
    m["rf_id"] = rate * 6.5 / 24 / 360
    m = m.iloc[1:].copy()                                    # the first row has no previous close
    m["year"] = m.index.year
    return m


def period(df: pd.DataFrame, name: str = "WINDOW") -> pd.DataFrame:
    """Rows of a period: 'WINDOW' (2022 to now) or 'PAST' (1999-2021)."""
    return df.loc[{"WINDOW": WINDOW, "PAST": PAST}[name]]


if __name__ == "__main__":
    refresh()
    m = market()
    print(m.tail())
