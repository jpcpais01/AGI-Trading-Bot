"""Round 36's market list: every settled market in Kalshi's Mentions series, from the public API.

Reads the series list (GET /series, category Mentions), then each series' settled markets from the live endpoint
(/markets?status=settled) and the historical one (/historical/markets), which holds the older ones.

Usage: python -I kalshi_list.py KDIR   (writes KDIR/mention_series.json and KDIR/mention_markets.json)
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from round36 import B, get  # noqa: E402


def series_markets(s: str) -> list[dict]:
    out = []
    for base in (f"{B}/markets?series_ticker={s}&status=settled&limit=1000",
                 f"{B}/historical/markets?series_ticker={s}&limit=1000"):
        cur, n = None, 0
        while n < 200:
            d = get(base + (f"&cursor={cur}" if cur else ""))
            if d is None:
                print("FAILED", s, file=sys.stderr)
                break
            for m in d.get("markets") or []:
                m["_hist"] = "historical" in base
                out.append(m)
            cur = d.get("cursor")
            n += 1
            if not cur or not d.get("markets"):
                break
    return out


def main() -> int:
    k = Path(sys.argv[1])
    k.mkdir(parents=True, exist_ok=True)
    d = get(f"{B}/series?limit=1000") or {}
    ser = sorted(x["ticker"] for x in d.get("series") or [] if x.get("category") == "Mentions")
    json.dump(ser, open(k / "mention_series.json", "w"))
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(series_markets, ser))
    allm = [m for r in res for m in r]
    json.dump(allm, open(k / "mention_markets.json", "w"))
    print(f"{len(ser)} series, {len(allm):,} markets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
