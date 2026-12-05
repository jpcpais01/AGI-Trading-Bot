"""Round 47 (PREREGISTRATION.md): the certainty rent on Kalshi, at its own hourly bid and ask.

Usage: python -I round47.py KDIR series (the test's categories, series by series: KDIR/events.jsonl)
       python -I round47.py KDIR list   (every settled event with its markets: the same file, far slower)
       python -I round47.py KDIR run    (candles at the decision, the bets and the report)
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
_argv, sys.argv = sys.argv, sys.argv[:2]
from round36 import B, get, quote, ts  # noqa: E402
from fresh_words import line  # noqa: E402
sys.argv = _argv

KEEP = {"Politics", "Elections", "World", "Entertainment", "Science and Technology", "Companies", "Health", "Social",
        "Transportation", "Culture", "Education", "Business"}
LO, HI = ts(pd.Series(["2026-04-15T00:00:00Z"]))[0], ts(pd.Series(["2026-12-05T00:00:00Z"]))[0]
LEAD, MIN_VOL, GAP = 14, 10_000, 0.12


def listing(k: Path) -> None:
    out = open(k / "events.jsonl", "w")
    cur, n, kept = None, 0, 0
    while True:
        d = get(f"{B}/events?status=settled&limit=200&with_nested_markets=true" + (f"&cursor={cur}" if cur else ""))
        if d is None:
            print("FAILED at page", n, file=sys.stderr)
            break
        for e in d.get("events") or []:
            for m in e.get("markets") or []:
                if m.get("market_type") != "binary" or m.get("result") not in ("yes", "no"):
                    continue
                if float(m.get("volume_fp") or 0) < MIN_VOL:
                    continue
                out.write(json.dumps({"ticker": m["ticker"], "event": e.get("event_ticker"), "cat": e.get("category"),
                                      "title": e.get("title"), "sub": m.get("yes_sub_title"),
                                      "open": m.get("open_time"), "close": m.get("close_time"),
                                      "result": m.get("result"), "volume": float(m.get("volume_fp") or 0)}) + "\n")
                kept += 1
        n += 1
        if n % 200 == 0:
            print(f"  page {n:,}, kept {kept:,}", flush=True)
            out.flush()
        cur = d.get("cursor")
        if not cur or not d.get("events"):
            break
    out.close()
    print(f"pages {n:,}, markets kept {kept:,}")


def by_series(k: Path, start: int = 0) -> None:
    """The same markets by another route: each series of the test's categories, settled markets closed in the window
    (the full /events listing serves 15,000+ settled markets a day: too slow for one night)."""
    import round36
    d = get(f"{B}/series?limit=1000") or {}
    ser = [(x["ticker"], x.get("category")) for x in d.get("series") or [] if x.get("category") in KEEP]
    print(f"{len(ser):,} series in the test's categories, from {start:,}", flush=True)
    ser = ser[start:]   # resume after a stopped run (the file is appended to; tickers are de-duplicated on reading)

    def one(sc):
        s, cat = sc
        rows, cur = [], None
        for _ in range(50):
            r = round36.get(f"{B}/markets?series_ticker={s}&status=settled&min_close_ts={int(LO)}&max_close_ts={int(HI)}"
                            f"&limit=1000" + (f"&cursor={cur}" if cur else ""), gap=GAP)
            if r is None:
                print("FAILED", s, flush=True)
                break
            for m in r.get("markets") or []:
                if m.get("market_type") == "binary" and m.get("result") in ("yes", "no") \
                        and float(m.get("volume_fp") or 0) >= MIN_VOL:
                    rows.append({"ticker": m["ticker"], "event": m.get("event_ticker"), "cat": cat,
                                 "title": m.get("title"), "sub": m.get("yes_sub_title"), "open": m.get("open_time"),
                                 "close": m.get("close_time"), "result": m.get("result"),
                                 "volume": float(m.get("volume_fp") or 0)})
            cur = r.get("cursor")
            if not cur or not r.get("markets"):
                break
        return rows

    n = 0
    with open(k / "events.jsonl", "a" if start else "w") as out, ThreadPoolExecutor(6) as ex:
        for i, rows in enumerate(ex.map(one, ser), 1):
            for x in rows:
                out.write(json.dumps(x) + "\n")
            n += len(rows)
            if i % 500 == 0:
                print(f"  series {start + i:,}, markets {n:,} in this run", flush=True)
    print(f"series done: {len(ser):,}, markets kept {n:,}", flush=True)


def candles(e: pd.DataFrame, k: Path) -> pd.DataFrame:
    cache = k / "candles.json"
    got = json.load(open(cache)) if cache.exists() else {}
    todo = e[~e.ticker.isin(got)]
    jobs = []
    for dec, g in todo.groupby("decision"):
        t = list(g.ticker)
        jobs += [(t[i:i + 50], dec) for i in range(0, len(t), 50)]
    print(f"candle requests: {len(jobs):,}", flush=True)

    def run(job):
        tick, dec = job
        d = get(f"{B}/markets/candlesticks?market_tickers={','.join(tick)}&start_ts={int(dec - 6 * 3600)}"
                f"&end_ts={int(dec)}&period_interval=60")
        return {x["market_ticker"]: x.get("candlesticks") or [] for x in (d or {}).get("markets") or []}

    with ThreadPoolExecutor(4) as ex:
        for i, r in enumerate(ex.map(run, jobs), 1):
            got.update(r)
            if i % 200 == 0:
                json.dump(got, open(cache, "w"))
                print(f"  {i:,} / {len(jobs):,}", flush=True)
    json.dump(got, open(cache, "w"))
    q = [quote(got.get(t), d) for t, d in zip(e.ticker, e.decision)]
    e = e.copy()
    e["bid"], e["ask"] = [x[0] for x in q], [x[1] for x in q]
    return e


def bets(e: pd.DataFrame, rounded: bool = False) -> pd.DataFrame:
    b = e[(e.bid > 0) & (e.ask < 1) & (e.ask >= e.bid) & (e.ask - e.bid <= 0.10 + 1e-9)].copy()
    yes = (b.ask >= 0.97 - 1e-9) & (b.ask <= 0.99 + 1e-9)
    no = (1 - b.bid >= 0.97 - 1e-9) & (1 - b.bid <= 0.99 + 1e-9)
    b = b[yes | no].copy()
    b["side"] = np.where(yes[yes | no], "YES", "NO")
    b["p"] = np.where(b.side == "YES", b.ask, 1 - b.bid)
    fee = 0.07 * b.p * (1 - b.p)
    b["pe"] = b.p + (np.ceil(fee * 100 - 1e-9) / 100 if rounded else fee)
    b["payout_side"] = np.where(b.side == "YES", b.result == "yes", b.result == "no").astype(float)
    b["pnl"] = b.payout_side / b.pe - 1
    b["event_id"] = b.event
    return b


def main() -> int:
    k = Path(sys.argv[1])
    if sys.argv[2] == "list":
        listing(k)
        return 0
    if sys.argv[2] == "series":
        by_series(k, int(sys.argv[3]) if len(sys.argv) > 3 else 0)
        return 0
    m = pd.read_json(k / "events.jsonl", lines=True, dtype={"ticker": str, "event": str}).drop_duplicates("ticker")
    m = m[m.open.notna() & m.close.notna()].copy()
    m["open_ts"], m["close_ts"] = ts(m.open), ts(m.close)
    m = m[(m.close_ts >= LO) & (m.close_ts < HI)].copy()
    m["decision"] = (np.floor(m.close_ts / 86400) - LEAD) * 86400 + 21 * 3600
    e = m[(m.open_ts <= m.decision - 3600) & (m.close_ts > m.decision)].copy()
    print(f"binary, settled, closed 2026-04-15..12-04, {MIN_VOL:,}+ contracts: {len(m):,}; open at the decision: "
          f"{len(e):,} ({e[e.cat.isin(KEEP)].shape[0]:,} in the test's categories)")
    part = sys.argv[3] if len(sys.argv) > 3 else "keep"
    e = e[e.cat.isin(KEEP)] if part == "keep" else e
    e = candles(e, k)
    print(f"quoted at the decision: {int(e.bid.notna().sum()):,}")
    b = bets(e)
    b.to_csv(k / f"bets_{part}.csv", index=False)
    t = b[b.cat.isin(KEEP)]
    print(line("R47 Kalshi favourites at 97-99c, 14 days out, at the ask + fee", t))
    t2 = t.copy()
    t2["event_id"] = pd.to_datetime(t2.close_ts, unit="s").dt.date.astype(str)
    print("   " + line("ranges by close date (one night = one bet)", t2).replace(" events,", " dates,"))
    print("   " + line("100,000+ contracts", t[t.volume >= 100_000]))
    print("   " + line("fee rounded up to a cent", bets(e[e.cat.isin(KEEP)], rounded=True)))
    for s in ("YES", "NO"):
        print("   " + line(f"{s} favourites", t[t.side == s]))
    for p in (0.97, 0.98, 0.99):
        print("   " + line(f"paid {round(100 * p)}c", t[np.isclose(t.p, p)]))
    print("   " + line("one bet per event", t.sort_values("volume", ascending=False).groupby("event_id").head(1)))
    print("   by category: " + "; ".join(f"{c} {len(g)} ({100 * g.pnl.mean():+.2f}c, lost {int((g.payout_side < .5).sum())})"
                                         for c, g in sorted(t.groupby("cat"), key=lambda x: -len(x[1]))))
    if part != "keep":
        for c, g in sorted(b[~b.cat.isin(KEEP)].groupby("cat"), key=lambda x: -len(x[1])):
            print("   apart, not the test: " + line(c, g))
    lost = t[t.payout_side < 0.5]
    if len(lost):
        print("   lost: " + "; ".join(f"{r.title} / {r.sub} ({r.side} {100 * r.p:.0f}c)" for r in lost.head(25).itertuples()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
