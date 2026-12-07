"""Study 2 data: crypto up/down fills 85-275 s before the end, for markets ending in the 60 s average era."""
import duckdb

from strategy_lab.common import epoch

con = duckdb.connect()
con.execute("SET threads=4; SET memory_limit='10GB'; SET preserve_insertion_order=false;")
lo, hi = epoch("2026-08-06 23:00"), epoch("2026-10-05 00:00")
con.execute(f"""
  copy (select asset, tf, mid, ts, ttl, up_px, usd, taker_buys_up, tok1
        from read_parquet('/home/user/data/cfills/*/*/*.parquet', hive_partitioning=true)
        where asset in ('btc','eth','sol','xrp') and tf in ('5m','15m') and ttl between 85 and 275
          and ts >= {lo} and ts < {hi})
  to '/home/user/data/mid_fills.parquet' (format parquet)""")
print(con.execute("select asset, tf, count(*), count(distinct mid) from '/home/user/data/mid_fills.parquet' group by 1,2 order by 1,2").fetchall())
