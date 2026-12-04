"""Every fill of $1,000+ from the Hugging Face fill tape (quant.parquet: YES perspective, side = the taker's
direction), with both wallets, for round 13 (follow the smart wallets).

Usage: python -I get_big_fills.py OUT.parquet
"""
import sys
import time

import duckdb

REV = "73bc1adc43b05709d2cde3bf41ef4111eda3f4fc"
URL = f"https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/resolve/{REV}/quant.parquet"

t = time.time()
con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs; SET http_retries=8; SET http_retry_wait_ms=2000; SET http_timeout=120000;")
con.execute("SET memory_limit='3GB'; SET threads=3; SET preserve_insertion_order=false;")
con.execute(f"""COPY (SELECT timestamp, market_id, price, usd_amount, token_amount, side, maker, taker
    FROM read_parquet('{URL}') WHERE usd_amount >= 1000) TO '{sys.argv[1]}' (FORMAT parquet, COMPRESSION zstd)""")
print(con.execute(f"SELECT count(*), sum(usd_amount) FROM '{sys.argv[1]}'").fetchall(), round(time.time() - t), "s")
