"""C1/C2/C5: the last seconds of the 5- and 15-minute crypto up/down markets, from on-chain fills.

State at T-tau (T = the market's end), using only fills whose block time is at or before T-tau:
  up_last  the Up price of the last second with any fill (VWAP of that second), within 20 s
  ask_up   the Up price takers last paid to buy Up, within 10 s          (execution price for buying Up)
  ask_dn   1 - the Up price takers last received selling Up (= buying Down), within 10 s
Block time trails the off-chain match by a few seconds, so this state was known to the market even earlier.
"""
import duckdb
import numpy as np
import pandas as pd

from strategy_lab.common import crypto_period_sql

LATE = "/home/user/data/late_fills.parquet"
MID = "/home/user/data/mid_fills.parquet"  # study 2: fills 85-275 s before the end, 60 s average era
MKTS = "/home/user/data/crypto_markets.parquet"


def connect():
    con = duckdb.connect()
    con.execute("SET threads=4; SET memory_limit='12GB'; SET preserve_insertion_order=false;")
    return con


def states(period, taus=(5, 10, 30, 60, 120), assets=("btc", "eth", "sol", "xrp"), con=None, fills=LATE, ttl=(0, 150)):
    con = con or connect()
    al = ",".join(f"'{a}'" for a in assets)
    where = crypto_period_sql(period)
    con.execute(f"""
      create or replace temp table m as
      select mid, asset, tf, t0, t_end, up_won from '{MKTS}'
      where tf in ('5m','15m') and asset in ({al}) and up_won is not null and {where}""")
    con.execute(f"""
      create or replace temp table sec as
      select f.mid, f.ts,
        sum(f.up_px*f.usd)/nullif(sum(f.usd),0) vw_all, sum(f.usd) usd_all,
        sum(case when f.taker_buys_up then f.up_px*f.usd end)/nullif(sum(case when f.taker_buys_up then f.usd end),0) vw_tb,
        sum(case when f.taker_buys_up then f.usd else 0 end) usd_tb,
        sum(case when not f.taker_buys_up then f.up_px*f.usd end)/nullif(sum(case when not f.taker_buys_up then f.usd end),0) vw_ts,
        sum(case when not f.taker_buys_up then f.usd else 0 end) usd_ts
      from '{fills}' f join m on f.mid = m.mid
      where f.ttl between {ttl[0]} and {ttl[1]}
      group by 1,2""")
    q = " union all ".join(f"select mid, asset, tf, t0, t_end, up_won, {t} tau, t_end-{t} q from m" for t in taus)
    con.execute(f"create or replace temp table qq as {q}")
    df = con.execute("""
      with a as (select qq.*, s.ts ts_all, s.vw_all from qq asof left join sec s on qq.mid = s.mid and s.ts <= qq.q),
           b as (select qq.mid, qq.tau, s.ts ts_tb, s.vw_tb from qq asof left join (select * from sec where usd_tb > 0) s
                 on qq.mid = s.mid and s.ts <= qq.q),
           c as (select qq.mid, qq.tau, s.ts ts_ts, s.vw_ts from qq asof left join (select * from sec where usd_ts > 0) s
                 on qq.mid = s.mid and s.ts <= qq.q)
      select a.*, b.ts_tb, b.vw_tb, c.ts_ts, c.vw_ts
      from a join b using (mid, tau) join c using (mid, tau)""").fetchdf()
    for c in ["q", "ts_all", "vw_all", "ts_tb", "vw_tb", "ts_ts", "vw_ts", "t_end", "t0", "up_won"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    df["up_last"] = np.where(df.q - df.ts_all <= 20, df.vw_all, np.nan)
    df["ask_up"] = np.where(df.q - df.ts_tb <= 10, df.vw_tb, np.nan)
    df["ask_dn"] = np.where(df.q - df.ts_ts <= 10, 1 - df.vw_ts, np.nan)
    df["period"] = period
    return df.drop(columns=["vw_all", "vw_tb", "vw_ts"])
