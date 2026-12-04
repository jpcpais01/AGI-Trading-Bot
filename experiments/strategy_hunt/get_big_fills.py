"""Every fill of $1,000+ from the Hugging Face fill tape (quant.parquet: YES perspective, side = the taker's
direction), with both wallets, for rounds 13, 15 and 16; and every market's outcome (markets.parquet) next to it.

Usage: python -I get_big_fills.py OUT.parquet
"""
import sys
import time
from pathlib import Path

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
# every market's outcome and end date (wallets.py, fresh.py, round16.py read it from the same folder)
meta = Path(sys.argv[1]).parent / "hf_markets.parquet"
if not meta.exists():
    murl = URL.replace("quant.parquet", "markets.parquet")
    con.execute(f"""COPY (SELECT id AS market_id, question, slug, answer1, answer2, outcome_prices, event_id,
        event_title, end_date, closed, volume, neg_risk FROM read_parquet('{murl}')) TO '{meta}' (FORMAT parquet)""")
