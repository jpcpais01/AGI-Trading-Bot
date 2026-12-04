"""Gamma metadata for every market that was ever in the daily top-N by trailing 7-day volume.

Reads the universe (market ids) from a parquet with a `market_id` column, asks gamma for those
markets (closed and still-open ones; voided and archived included), then fetches the full event
of every multi-outcome (negRisk) market so the labeller can see all of an event's outcomes.

Writes, under OUTDIR:
    markets_raw.jsonl.gz   gamma's market objects, verbatim
    events_raw.jsonl.gz    gamma's event objects for the negRisk events, verbatim
    markets.parquet        one flat row per market (the columns the backtest and the labeller use)
    event_markets.parquet  one row per market of each fetched event (all outcomes, not only the liquid ones)

Usage: python -I fetch_markets.py UNIVERSE.parquet OUTDIR
"""
from __future__ import annotations

import gzip
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import pandas as pd
import requests

GAMMA = "https://gamma-api.polymarket.com"
S = requests.Session()
S.headers["User-Agent"] = "neh-backtest/0.1"


def get(path: str, params) -> list:
    for attempt in range(8):
        try:
            r = S.get(f"{GAMMA}{path}", params=params, timeout=90)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 + 3 * attempt)
                continue
            raise RuntimeError(f"{path} -> HTTP {r.status_code}: {r.text[:200]}")
        except requests.RequestException:
            time.sleep(2 + 3 * attempt)
    raise RuntimeError(f"{path}: gave up")


def by_ids(path: str, ids: list[str], extra: list) -> list[dict]:
    """Fetch objects by id in batches of 100, closed ones first, then the rest."""
    found: dict[str, dict] = {}
    for closed in ("true", "false"):
        todo = [i for i in ids if i not in found]
        batches = [todo[k:k + 100] for k in range(0, len(todo), 100)]

        def one(batch):
            return get(path, [("id", i) for i in batch] + extra + [("limit", "100"), ("closed", closed)])

        with ThreadPoolExecutor(6) as ex:
            for rows in ex.map(one, batches):
                for o in rows:
                    found[str(o["id"])] = o
        print(f"  {path} closed={closed}: {len(found):,}/{len(ids):,}", flush=True)
    return list(found.values())


def jl(v):
    """Gamma returns some lists as JSON strings."""
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def flat_market(m: dict) -> dict:
    ev = (m.get("events") or [{}])[0]
    tags = m.get("tags") or []
    return {
        "market_id": str(m["id"]),
        "question": m.get("question"),
        "description": (m.get("description") or "")[:1500],
        "outcomes": json.dumps(jl(m.get("outcomes"))),
        "outcome_prices": json.dumps(jl(m.get("outcomePrices"))),
        "clob_token_ids": json.dumps(jl(m.get("clobTokenIds"))),
        "condition_id": m.get("conditionId"),
        "slug": m.get("slug"),
        "group_item_title": m.get("groupItemTitle"),
        "group_item_threshold": m.get("groupItemThreshold"),
        "neg_risk": bool(m.get("negRisk")),
        "neg_risk_market_id": m.get("negRiskMarketID"),
        "event_id": str(ev.get("id")) if ev.get("id") else None,
        "event_title": ev.get("title"),
        "event_slug": ev.get("slug"),
        "series_slug": m.get("seriesSlug") or ev.get("seriesSlug"),
        "category": m.get("category") or ev.get("category"),
        "tag_slugs": json.dumps([t.get("slug") for t in tags]),
        "tag_labels": json.dumps([t.get("label") for t in tags]),
        "volume": m.get("volumeNum"),
        "created_at": m.get("createdAt"),
        "start_date": m.get("startDate"),
        "end_date": m.get("endDate"),
        "closed_time": m.get("closedTime"),
        "uma_end_date": m.get("umaEndDate"),
        "closed": bool(m.get("closed")),
        "active": bool(m.get("active")),
        "archived": bool(m.get("archived")),
        "uma_resolution_status": m.get("umaResolutionStatus"),
        "automatically_resolved": m.get("automaticallyResolved"),
        "market_type": m.get("marketType"),
        "sports_market_type": m.get("sportsMarketType"),
        "fees_enabled": m.get("feesEnabled"),
        "fee_type": m.get("feeType"),
        "maker_base_fee": m.get("makerBaseFee"),
        "taker_base_fee": m.get("takerBaseFee"),
    }


def main() -> int:
    universe, outdir = sys.argv[1], Path(sys.argv[2])
    outdir.mkdir(parents=True, exist_ok=True)
    ids = [r[0] for r in duckdb.sql(f"SELECT DISTINCT market_id FROM '{universe}' ORDER BY 1").fetchall()]
    print(f"{len(ids):,} markets in the universe", flush=True)

    markets = by_ids("/markets", ids, [("include_tag", "true")])
    with gzip.open(outdir / "markets_raw.jsonl.gz", "wt") as f:
        for m in markets:
            f.write(json.dumps(m) + "\n")
    flat = pd.DataFrame([flat_market(m) for m in markets])
    flat.to_parquet(outdir / "markets.parquet", index=False)
    print(f"markets.parquet: {len(flat):,} rows; missing from gamma: {len(set(ids) - set(flat.market_id)):,}", flush=True)

    ev_ids = sorted({e for e in flat.loc[flat.neg_risk, "event_id"].dropna()})
    print(f"{len(ev_ids):,} negRisk events to fetch in full", flush=True)
    events = by_ids("/events", ev_ids, [])
    with gzip.open(outdir / "events_raw.jsonl.gz", "wt") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")
    rows = []
    for e in events:
        for m in e.get("markets") or []:
            rows.append({
                "event_id": str(e["id"]), "event_title": e.get("title"), "event_end_date": e.get("endDate"),
                "market_id": str(m["id"]), "question": m.get("question"),
                "group_item_title": m.get("groupItemTitle"), "group_item_threshold": m.get("groupItemThreshold"),
                "outcome_prices": json.dumps(jl(m.get("outcomePrices"))), "volume": m.get("volumeNum"),
                "created_at": m.get("createdAt"), "end_date": m.get("endDate"), "closed_time": m.get("closedTime"),
                "closed": bool(m.get("closed")), "active": bool(m.get("active")), "archived": bool(m.get("archived")),
                "clob_token_ids": json.dumps(jl(m.get("clobTokenIds"))),
            })
    pd.DataFrame(rows).to_parquet(outdir / "event_markets.parquet", index=False)
    print(f"event_markets.parquet: {len(rows):,} rows over {len(events):,} events", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
