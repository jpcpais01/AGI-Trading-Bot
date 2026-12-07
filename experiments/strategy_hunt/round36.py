"""Round 36 (PREREGISTRATION.md): the word-market No on Kalshi's Mentions markets, at the real quotes.

Every settled binary market in Kalshi's Mentions series (live and historical endpoints of the public API). An event's
end = the latest close among its markets; decision at 21:00 UTC the day before that end's UTC date, at the last hourly
quote at or before it (within 6 hours); only markets open by then and closing after it, in events where no market had
closed by then. Rule: Yes mid 3-30c, a bid above zero, spread 10c or less: buy No at the No ask (1 - the Yes bid) plus
the taker fee 0.07 p (1 - p).

Usage: python -I round36.py KDIR [--live-only]   (KDIR holds mention_markets.json from kalshi_list.py; the candles are
       cached there. --live-only: only the markets the live endpoint still serves, closed 2026-04-11 to 2026-12-04)
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
_argv, sys.argv = sys.argv, sys.argv[:2]   # fresh_words reads argv[2] as its volume filter on import
from fresh_words import ci, line  # noqa: E402
sys.argv = _argv

B = "https://api.elections.kalshi.com/trade-api/v2"
LIVE_ONLY = "--live-only" in sys.argv   # the historical endpoint serves one market per request: too slow for 81k
_lock, _last = threading.Lock(), [0.0]


def get(url: str, gap: float = 0.22) -> dict | None:
    for k in range(8):
        with _lock:
            w = _last[0] + gap - time.time()
            if w > 0:
                time.sleep(w)
            _last[0] = time.time()
        r = subprocess.run(["curl", "-s", "-m", "40", "--compressed", url], capture_output=True, text=True)
        try:
            d = json.loads(r.stdout)
        except json.JSONDecodeError:
            time.sleep(1 + k)
            continue
        if isinstance(d, dict) and "error" in d:
            time.sleep(1.5 * (k + 1))
            continue
        return d
    return None


def ts(s: pd.Series) -> pd.Series:
    return (pd.to_datetime(s, utc=True, format="ISO8601") - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()


def eligible(k: Path) -> pd.DataFrame:
    raw = json.load(open(k / "mention_markets.json"))
    m = pd.DataFrame([{"ticker": x["ticker"], "event": x["event_ticker"], "series": x["event_ticker"].split("-")[0],
                       "word": (x.get("custom_strike") or {}).get("Word") or x.get("yes_sub_title"),
                       "open": x.get("open_time"), "close": x.get("close_time"), "result": x.get("result"),
                       "volume": float(x.get("volume_fp") or x.get("volume") or 0), "hist": bool(x.get("_hist")),
                       "type": x.get("market_type")} for x in raw]).drop_duplicates("ticker")
    m = m[(m.type == "binary") & m.result.isin(["yes", "no"]) & m.open.notna() & m.close.notna()].copy()
    m["open_ts"], m["close_ts"] = ts(m.open), ts(m.close)
    g = m.groupby("event").close_ts.agg(["max", "min"])
    m["end_ts"] = m.event.map(g["max"])
    m["first_close"] = m.event.map(g["min"])
    m["n_event"] = m.event.map(m.groupby("event").size())
    m["decision"] = (np.floor(m.end_ts / 86400) - 1) * 86400 + 21 * 3600
    print(f"settled binary mention markets: {len(m):,} in {m.event.nunique():,} events "
          f"({pd.to_datetime(m.close_ts.min(), unit='s'):%Y-%m-%d} to {pd.to_datetime(m.close_ts.max(), unit='s'):%Y-%m-%d})")
    e = m[(m.first_close > m.decision) & (m.open_ts <= m.decision - 3600) & (m.close_ts > m.decision)].copy()
    print(f"open by 21:00 UTC the day before, the event not begun: {len(e):,} in {e.event.nunique():,} events")
    return e.reset_index(drop=True)


def quote(c: list, dec: float) -> tuple[float, float]:
    best = None
    for x in c or []:
        t = x.get("end_period_ts")
        if t is not None and dec - 6 * 3600 < t <= dec and (best is None or t > best["end_period_ts"]):
            best = x
    if best is None:
        return np.nan, np.nan
    yb, ya = best.get("yes_bid") or {}, best.get("yes_ask") or {}
    b = yb.get("close_dollars", yb.get("close"))
    a = ya.get("close_dollars", ya.get("close"))
    return (float(b) if b is not None else np.nan), (float(a) if a is not None else np.nan)


def candles(e: pd.DataFrame, k: Path) -> pd.DataFrame:
    cache = k / "candles.json"
    got = json.load(open(cache)) if cache.exists() else {}
    todo = e[~e.ticker.isin(got)]
    live, hist = todo[~todo["hist"]], todo[todo["hist"]]
    if LIVE_ONLY:
        hist = hist.iloc[:0]
    jobs = []
    for dec, g in live.groupby("decision"):
        t = list(g.ticker)
        for i in range(0, len(t), 50):
            jobs.append(("live", t[i:i + 50], dec))
    jobs += [("hist", [r.ticker], r.decision) for r in hist.itertuples()]
    print(f"candle requests: {len(jobs):,} ({len(live):,} live markets, {len(hist):,} historical)")

    def run(job):
        kind, tick, dec = job
        a, b = int(dec - 6 * 3600), int(dec)
        if kind == "live":
            d = get(f"{B}/markets/candlesticks?market_tickers={','.join(tick)}&start_ts={a}&end_ts={b}&period_interval=60")
            return {x["market_ticker"]: x.get("candlesticks") or [] for x in (d or {}).get("markets") or []}
        d = get(f"{B}/historical/markets/{tick[0]}/candlesticks?start_ts={a}&end_ts={b}&period_interval=60")
        return {tick[0]: (d or {}).get("candlesticks") or []} if d is not None else {}

    done = 0
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(run, jobs):
            got.update(r)
            done += 1
            if done % 500 == 0:
                json.dump(got, open(cache, "w"))
                print(f"  {done:,} / {len(jobs):,}", flush=True)
    json.dump(got, open(cache, "w"))
    q = [quote(got.get(t), d) for t, d in zip(e.ticker, e.decision)]
    e = e.copy()
    e["bid"], e["ask"] = [x[0] for x in q], [x[1] for x in q]
    return e


def bets(e: pd.DataFrame, spread: float | None = 0.10, rounded: bool = False) -> pd.DataFrame:
    b = e[(e.bid > 0) & (e.ask < 1) & (e.ask >= e.bid)].copy()
    b["mid"] = (b.bid + b.ask) / 2
    b = b[(b.mid >= 0.03) & (b.mid <= 0.30)]
    if spread is not None:
        b = b[b.ask - b.bid <= spread + 1e-9]
    b = b.copy()
    b["p"] = 1.0 - b.bid
    fee = 0.07 * b.p * (1 - b.p)
    b["pe"] = b.p + (np.ceil(fee * 100 - 1e-9) / 100 if rounded else fee)
    b["payout_side"] = (b.result == "no").astype(float)
    b["pnl"] = b.payout_side / b.pe - 1
    b["event_id"] = b.event
    b["half"] = pd.to_datetime(b.decision, unit="s").dt.year.astype(str) + np.where(
        pd.to_datetime(b.decision, unit="s").dt.month <= 6, " H1", " H2")
    return b


def main() -> int:
    k = Path(sys.argv[1])
    e = eligible(k)
    if LIVE_ONLY:
        e = e[~e["hist"]].reset_index(drop=True)
        print(f"live endpoint's markets only: {len(e):,} in {e.event.nunique():,} events")
    e = candles(e, k)
    print(f"quoted at the decision: {int(e.bid.notna().sum()):,}")
    b = bets(e)
    s = line("R36 Kalshi word No, Yes mid 3-30c, at the No ask + fee", b)
    if len(b) >= 100:
        lo, _ = ci(b)
        s += "  -> PASS" if (b.pnl.mean() > 0 and lo > 0) else "  -> fail"
    else:
        s += "  (under 100 bets: as is)"
    print(s)
    one = b.sort_values("volume", ascending=False).groupby("event_id").head(1)
    print("   " + line("one bet per event", one))
    for h, g in b.groupby("half"):
        print("   " + line(h, g))
    print("   " + line("check: no spread limit", bets(e, spread=None)))
    print("   " + line("check: 1,000+ contracts traded", b[b.volume >= 1000]))
    print("   " + line("check: fee rounded up to a cent", bets(e, rounded=True)))
    said_later = set(e[(e.result == "yes") & (e.close_ts > e.decision)].event)
    print("   " + line("check added after pre-registration (conservative): events where a word was said after the "
                       "decision", b[b.event.isin(said_later)]))
    top = b.groupby("series").agg(n=("pnl", "size"), pnl=("pnl", "mean")).sort_values("n", ascending=False).head(8)
    print("   most bets by series: " + "; ".join(f"{i} {r.n} ({100 * r.pnl:+.1f}c)" for i, r in top.iterrows()))
    b.to_csv(k / "round36_bets.csv", index=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
