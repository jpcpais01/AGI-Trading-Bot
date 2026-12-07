"""Pull every closed Polymarket event (CLOB era) with its tags and its markets from Gamma.

Gamma's /events/keyset pages 100 events at a time. We keep the fields the study needs: the event's tags, series and
category (for the by-category cut), and per market the question, dates, outcome, fee category and token ids.

    python -m experiments.fade_vs_ride.fetch_events --out /path/gamma_events_closed.jsonl.gz

Resumable: the cursor is saved next to the output after every page.
"""
from __future__ import annotations

import argparse
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

GAMMA = "https://gamma-api.polymarket.com"
UA = {"User-Agent": "research-backtest/0.1", "Accept-Encoding": "gzip"}

EVENT_KEYS = ("id", "slug", "title", "category", "seriesSlug", "enableNegRisk", "negRisk", "negRiskAugmented",
              "startDate", "endDate", "closedTime", "createdAt", "creationDate", "volume", "archived", "cyom")
MARKET_KEYS = ("id", "question", "conditionId", "slug", "groupItemTitle", "feeType", "feesEnabled", "volumeNum",
               "startDate", "endDate", "closedTime", "createdAt", "outcomes", "outcomePrices", "umaResolutionStatus",
               "umaResolutionStatuses", "archived", "negRisk", "negRiskOther", "clobTokenIds", "category",
               "sportsMarketType", "marketType", "automaticallyResolved", "fallbackResolutionType", "version")


def get(url: str, tries: int = 8) -> dict:
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return json.loads(body)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < tries - 1:
                time.sleep(min(60, 2 ** i))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if i < tries - 1:
                time.sleep(min(60, 2 ** i))
                continue
            raise
    raise RuntimeError("unreachable")


def slim(e: dict) -> dict:
    out = {k: e.get(k) for k in EVENT_KEYS}
    out["tags"] = [{"slug": t.get("slug"), "label": t.get("label")} for t in (e.get("tags") or []) if isinstance(t, dict)]
    out["series"] = [{"slug": s.get("slug"), "title": s.get("title")} for s in (e.get("series") or []) if isinstance(s, dict)]
    out["markets"] = [{k: m.get(k) for k in MARKET_KEYS} for m in (e.get("markets") or []) if isinstance(m, dict)]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--volume-min", type=float, default=1000.0)
    ap.add_argument("--end-date-min", default="2022-09-01T00:00:00Z")
    a = ap.parse_args()
    out = Path(a.out)
    cur_file = out.with_suffix(".cursor")
    cursor = cur_file.read_text().strip() if cur_file.exists() else None
    mode = "ab" if cursor else "wb"
    n = pages = 0
    t0 = time.time()
    with gzip.open(out, mode) as f:
        while True:
            q = {"limit": 100, "closed": "true", "volume_min": a.volume_min, "end_date_min": a.end_date_min}
            if cursor:
                q["after_cursor"] = cursor
            d = get(f"{GAMMA}/events/keyset?{urllib.parse.urlencode(q)}")
            evs = d.get("events") or []
            for e in evs:
                f.write((json.dumps(slim(e), separators=(",", ":")) + "\n").encode())
            n += len(evs)
            pages += 1
            cursor = d.get("next_cursor")
            if cursor:
                cur_file.write_text(cursor)
            if pages % 50 == 0:
                print(f"{pages} pages, {n} events, {time.time() - t0:.0f}s", flush=True)
            if not cursor or not evs:
                break
    cur_file.unlink(missing_ok=True)
    print(f"done: {pages} pages, {n} events, {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
