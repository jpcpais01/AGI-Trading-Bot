"""One pass over the Hugging Face fills dataset (SII-WANGZJ/Polymarket_data, trades.parquet):
keep only the columns the lab needs, typed compactly, partitioned by month. ~5 GB read over HTTP."""
import duckdb, time, sys
URL = 'https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/resolve/main/trades.parquet'
OUT = '/home/user/data/slim/trades'
con = duckdb.connect()
con.execute("install httpfs; load httpfs;")
con.execute("SET threads=12; SET memory_limit='9GB'; SET preserve_insertion_order=false; SET enable_progress_bar=false;")
con.execute("SET http_timeout=120000; SET http_retries=8; SET http_retry_wait_ms=2000;")
t = time.time()
con.execute(f"""
COPY (
  SELECT CAST(timestamp AS UINTEGER) AS ts,
         CAST(market_id AS BIGINT) AS mid,
         CAST(price AS FLOAT) AS px,
         CAST(usd_amount AS FLOAT) AS usd,
         (taker_direction = 'BUY') AS tbuy,
         (nonusdc_side = 'token1') AS tok1,
         strftime(to_timestamp(timestamp), '%Y%m') AS ym
  FROM read_parquet('{URL}')
) TO '{OUT}' (FORMAT PARQUET, PARTITION_BY (ym), COMPRESSION ZSTD, ROW_GROUP_SIZE 1000000, OVERWRITE_OR_IGNORE true)
""")
print('done in', round(time.time() - t), 's', flush=True)
