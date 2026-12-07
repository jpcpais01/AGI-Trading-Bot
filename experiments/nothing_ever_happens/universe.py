"""The daily universe: the markets ranked by trailing 7-day traded volume.

For every market and day d, vol7 = USD traded on days d-6..d (from fetch_daily.py's output). Writes the top 300
per day (rank 1 = most liquid) and the backtest's universe: the top 100 with at least $10k of vol7, up to the
last day of the fill tape. The backtest trades day d on the ranking of day d-1, so no decision sees that day's
volume.

Usage: python -I universe.py DAILY.parquet OUTDIR
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb

LAST_DATA_DAY = 20730   # 2026-10-04
FLOOR_USD = 10_000


def main() -> int:
    daily, outdir = sys.argv[1], Path(sys.argv[2])
    outdir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"CREATE TABLE dm AS SELECT market_id, day, usd FROM '{daily}'")
    con.execute("""CREATE TABLE tv AS
                   SELECT m.market_id, m.day + r.k AS day, sum(m.usd) AS vol7
                   FROM dm m, range(0, 7) r(k) GROUP BY 1, 2""")
    con.execute("""CREATE TABLE top300 AS
                   SELECT * FROM (SELECT market_id, day, vol7,
                                         row_number() OVER (PARTITION BY day ORDER BY vol7 DESC) AS rk FROM tv)
                   WHERE rk <= 300""")
    con.execute(f"COPY top300 TO '{outdir}/top300.parquet' (FORMAT parquet)")
    con.execute(f"""COPY (SELECT * FROM top300 WHERE rk <= 100 AND vol7 >= {FLOOR_USD} AND day <= {LAST_DATA_DAY})
                    TO '{outdir}/universe100.parquet' (FORMAT parquet)""")
    n = con.execute(f"SELECT count(*), count(DISTINCT market_id) FROM '{outdir}/universe100.parquet'").fetchone()
    print(f"universe100: {n[0]:,} market-days, {n[1]:,} markets", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
