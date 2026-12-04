"""Daily volume and price for every Polymarket market, from the on-chain fill tape.

Source: Hugging Face dataset SII-WANGZJ/Polymarket_data (MIT), file quant.parquet: one row per
matched fill from the CLOB launch (2022-11-21) to 2026-10-04 23:59:59 UTC, V1 and V2 exchanges,
every price restated as the YES (token1) price. DuckDB reads only the four columns we need over
HTTP range requests (~5 GB of the 45 GB file), so nothing large lands on disk.

Output (one row per market and UTC day):
    market_id, day (days since 1970-01-01, UTC), n (fills), usd (traded USD),
    vwap (USD-weighted YES price), open, close (first / last fill's YES price), lo, hi,
    vwap_late (USD-weighted YES price of the fills from 21:00 UTC on; null if none), usd_late,
    last_ts (epoch seconds of the day's last fill)

Usage: python -I fetch_daily.py OUT.parquet [--revision <hf commit sha>]
"""
from __future__ import annotations

import argparse
import sys
import time

import duckdb

REPO = "SII-WANGZJ/Polymarket_data"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--revision", default="main", help="pin a dataset commit for reproducibility")
    ap.add_argument("--memory", default="9GB")
    ap.add_argument("--tmp", default="/tmp/neh_duckdb")
    a = ap.parse_args()

    url = f"https://huggingface.co/datasets/{REPO}/resolve/{a.revision}/quant.parquet"
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute(f"SET memory_limit='{a.memory}'; SET temp_directory='{a.tmp}'; SET preserve_insertion_order=false;")
    con.execute("SET http_retries=8; SET http_retry_wait_ms=2000; SET http_timeout=120000;")
    t = time.time()
    con.execute(f"""
        COPY (
            SELECT market_id,
                   CAST(timestamp // 86400 AS INTEGER)               AS day,
                   count(*)                                           AS n,
                   sum(usd_amount)                                    AS usd,
                   sum(price * usd_amount) / nullif(sum(usd_amount), 0) AS vwap,
                   arg_min(price, timestamp)                          AS open,
                   arg_max(price, timestamp)                          AS close,
                   min(price)                                         AS lo,
                   max(price)                                         AS hi,
                   sum(price * usd_amount) FILTER (WHERE timestamp % 86400 >= 75600)
                     / nullif(sum(usd_amount) FILTER (WHERE timestamp % 86400 >= 75600), 0) AS vwap_late,
                   coalesce(sum(usd_amount) FILTER (WHERE timestamp % 86400 >= 75600), 0) AS usd_late,
                   max(timestamp)                                     AS last_ts
            FROM read_parquet('{url}')
            WHERE usd_amount > 0 AND price > 0 AND price < 1
            GROUP BY 1, 2
        ) TO '{a.out}' (FORMAT parquet, COMPRESSION zstd)
    """)
    rows = con.execute(f"SELECT count(*), count(DISTINCT market_id), min(day), max(day), sum(usd) FROM '{a.out}'").fetchone()
    print(f"done in {time.time() - t:.0f}s: {rows[0]:,} market-days, {rows[1]:,} markets, "
          f"days {rows[2]}..{rows[3]}, ${rows[4] / 1e9:.1f}B traded", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
