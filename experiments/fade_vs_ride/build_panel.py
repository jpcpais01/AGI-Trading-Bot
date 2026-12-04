"""Daily market data + market labels -> the study's panel: one row per (market, UTC day) in the liquid universe.

The universe on day d is the TOP markets by USD volume over the 7 days to d (d included), among markets that traded
on d and were still open at the end of d (closed after 24:00 UTC), with at least FLOOR dollars in that week. That is
liquidity as it was known at the time: no lifetime volume, nothing from after d. Each row carries three prices for
the end of d: the CLOB's charted price at ~00:00 UTC (the base case: a quote, not a trade), the day's last fill and
the day's USD-weighted average fill, plus the resolved payout and the time left to the scheduled end and the close.

    python -m experiments.fade_vs_ride.build_panel --daily daily_market.parquet --meta markets_meta.parquet \
        --clob clob_daily.parquet --out panel.parquet [--top 300] [--floor 10000] [--data-end 2026-10-04]
"""
from __future__ import annotations

import argparse

import duckdb
import pandas as pd


def universe(con, daily: str, meta: str, top: int, floor: float, data_end: str) -> None:
    """Creates the temp table `ranked`: (market_id, day, usd, n, close, vwap, vol7, liq_rank)."""
    con.execute(f"""
        CREATE OR REPLACE TEMP VIEW daily AS
        SELECT CAST(market_id AS VARCHAR) AS market_id, DATE '1970-01-01' + CAST(day AS INTEGER) AS day,
               CAST(n AS BIGINT) AS n, CAST(usd AS DOUBLE) AS usd, CAST(close AS DOUBLE) AS close,
               CAST(vwap AS DOUBLE) AS vwap
        FROM read_parquet('{daily}') WHERE n > 0
    """)
    con.execute(f"CREATE OR REPLACE TEMP VIEW meta AS SELECT * FROM read_parquet('{meta}')")
    con.execute("""
        CREATE OR REPLACE TEMP TABLE liq AS
        SELECT d.*, SUM(usd) OVER (PARTITION BY market_id ORDER BY day
                    RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW) AS vol7
        FROM daily d
    """)
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE ranked AS
        SELECT * FROM (
            SELECT l.*, ROW_NUMBER() OVER (PARTITION BY l.day ORDER BY l.vol7 DESC, l.market_id) AS liq_rank
            FROM liq l LEFT JOIN meta m USING (market_id)
            WHERE (m.closed_time IS NULL OR m.closed_time > CAST(l.day AS TIMESTAMPTZ) + INTERVAL 1 DAY)
              AND l.day <= DATE '{data_end}')
        WHERE liq_rank <= {top} AND vol7 >= {floor}
    """)


def clob_eod(clob: str) -> pd.DataFrame:
    """CLOB daily points stamped 00:00-03:00 UTC, mapped to the day they close (the day before)."""
    c = pd.read_parquet(clob, columns=["market_id", "t", "p"])
    c = c[(c["t"] % 86400) < 3 * 3600]
    c["day"] = pd.to_datetime((c["t"] // 86400 - 1) * 86400, unit="s").dt.date
    return (c.sort_values("t").groupby(["market_id", "day"], as_index=False).first()
             .rename(columns={"p": "p_clob"})[["market_id", "day", "p_clob"]])


def build(daily: str, meta: str, clob: str | None, top: int, floor: float, data_end: str) -> pd.DataFrame:
    con = duckdb.connect()
    universe(con, daily, meta, top, floor, data_end)
    df = con.execute("""
        SELECT r.market_id, r.day, r.usd, r.vol7, r.liq_rank, r.n, r.close, r.vwap,
               m.event_id, m.question, m.event_title, m.area, m.mtype, m.fee_rate, m.neg_risk,
               m.end_date, m.closed_time, m.created_at, m.payout_yes, m.archived, m.volume AS lifetime_volume
        FROM ranked r JOIN meta m USING (market_id)
    """).df()
    df["day"] = pd.to_datetime(df["day"]).dt.date
    if clob:
        df = df.merge(clob_eod(clob), on=["market_id", "day"], how="left")
    else:
        df["p_clob"] = float("nan")
    eod = pd.to_datetime(df["day"]).dt.tz_localize("UTC") + pd.Timedelta(days=1)
    df["days_to_close"] = (df["closed_time"] - eod).dt.total_seconds() / 86400
    df["days_to_end"] = (df["end_date"] - eod).dt.total_seconds() / 86400
    return df


def universe_markets(daily: str, meta: str, top: int, floor: float, data_end: str) -> pd.DataFrame:
    """Every market that is ever in the universe, with its YES token where the labels have one (for build_meta's
    --universe and for fetch_prices, which skips the rows without a token)."""
    con = duckdb.connect()
    universe(con, daily, meta, top, floor, data_end)
    return con.execute("""
        SELECT r.market_id, ANY_VALUE(m.token_yes) AS token FROM ranked r LEFT JOIN meta m USING (market_id)
        GROUP BY r.market_id ORDER BY r.market_id
    """).df()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--daily", required=True)
    ap.add_argument("--meta", required=True)
    ap.add_argument("--clob")
    ap.add_argument("--out", required=True)
    ap.add_argument("--top", type=int, default=300)
    ap.add_argument("--floor", type=float, default=10000.0)
    ap.add_argument("--data-end", default="2026-10-04")
    ap.add_argument("--tokens-only", action="store_true", help="write the universe's market_id,token csv and stop")
    a = ap.parse_args()
    if a.tokens_only:
        t = universe_markets(a.daily, a.meta, a.top, a.floor, a.data_end)
        t.to_csv(a.out, index=False)
        print(f"{len(t)} markets ({t['token'].notna().sum()} with a YES token) -> {a.out}")
        return
    df = build(a.daily, a.meta, a.clob, a.top, a.floor, a.data_end)
    df.to_parquet(a.out, index=False)
    print(f"{len(df)} market-days, {df['market_id'].nunique()} markets, {df['event_id'].nunique()} events, "
          f"days {df['day'].min()} .. {df['day'].max()}, CLOB price on {df['p_clob'].notna().mean():.1%} of rows")


if __name__ == "__main__":
    main()
