"""Hourly bars for every outcome of the negRisk events (N4 needs all of an event's outcomes, liquid or not)."""
import glob, os
import duckdb, pandas as pd
OUT = "/home/user/data/n"
em = pd.read_parquet("/mnt/project-files/poly-history/event_markets.parquet")
em["mid"] = pd.to_numeric(em.market_id, errors="coerce")
em[["event_id", "mid", "question", "group_item_title", "outcome_prices", "end_date", "closed_time", "closed"]].to_parquet(f"{OUT}/event_markets.parquet", index=False)
con = duckdb.connect()
con.execute("SET threads=4; SET memory_limit='10GB'; SET preserve_insertion_order=false; SET temp_directory='/home/user/data/tmp';")
con.execute(f"create table u as select distinct cast(mid as bigint) mid from '{OUT}/event_markets.parquet' where mid is not null")
os.makedirs(f"{OUT}/ev_hourly", exist_ok=True)
for d in sorted(glob.glob("/home/user/data/slim/trades/ym=*")):
    ym = os.path.basename(d)
    dst = f"{OUT}/ev_hourly/{ym}.parquet"
    if os.path.exists(dst):
        continue
    con.execute(f"""
    COPY (
      with f as (select f.mid, f.ts, f.usd, case when f.tok1 then f.px else 1 - f.px end y, (f.tbuy = f.tok1) tb
                 from read_parquet('{d}/*.parquet') f join u on f.mid = u.mid)
      select mid, (ts // 3600) * 3600 t, sum(usd) usd, count(*) n, sum(y * usd) / sum(usd) vwap,
        sum(case when tb then y * usd end) / nullif(sum(case when tb then usd end), 0) ask_vw,
        sum(case when not tb then y * usd end) / nullif(sum(case when not tb then usd end), 0) bid_vw,
        arg_max(y, ts) filter (where tb) last_ask, arg_max(y, ts) filter (where not tb) last_bid
      from f group by 1, 2) TO '{dst}' (FORMAT PARQUET)""")
print(con.execute(f"select count(*), count(distinct mid) from '{OUT}/ev_hourly/*.parquet'").fetchall())
