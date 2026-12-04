"""Prep for the N family: the liquid universe (markets ever in the daily top 300, from the sibling threads'
gamma pull), their resolution, tags, and hourly / 5-minute bars built from every on-chain fill."""
import json
import duckdb
import numpy as np
import pandas as pd

UNIV = "/mnt/project-files/poly-history/markets.parquet"
OUT = "/home/user/data/n"

def tags(s):
    try:
        return set(json.loads(s))
    except Exception:
        return set()

def universe():
    m = pd.read_parquet(UNIV)
    m["mid"] = pd.to_numeric(m.market_id, errors="coerce").astype("Int64")
    m = m[m.mid.notna()].copy()
    tg = m.tag_slugs.map(tags)
    m["is_sports"] = tg.map(lambda t: "sports" in t or "games" in t or "esports" in t) | m.sports_market_type.notna()
    m["is_mention"] = tg.map(lambda t: "mention-markets" in t) | m.question.str.contains(r"\b(say|mention)\b", case=False, regex=True)
    m["is_geo"] = tg.map(lambda t: "geopolitics" in t)
    m["is_updown"] = tg.map(lambda t: "up-or-down" in t) | m.slug.str.contains("updown|up-or-down", regex=True)
    m["is_cryptoprice"] = tg.map(lambda t: bool({"crypto-prices", "hit-price", "multi-strikes"} & t))
    op = m.outcome_prices.map(lambda s: json.loads(s) if isinstance(s, str) and s.startswith("[") else None)
    m["pay_yes"] = op.map(lambda v: float(v[0]) if v and len(v) == 2 else np.nan)
    m["resolved"] = m.closed & m.pay_yes.isin([0.0, 1.0, 0.5])
    m["t_end"] = pd.to_datetime(m.end_date, errors="coerce", utc=True).map(lambda x: x.timestamp() if pd.notna(x) else np.nan)
    m["t_closed"] = pd.to_datetime(m.closed_time, errors="coerce", utc=True, format="mixed").map(lambda x: x.timestamp() if pd.notna(x) else np.nan)
    m["t_res"] = m.t_closed.fillna(m.t_end)
    m["t_start"] = pd.to_datetime(m.start_date, errors="coerce", utc=True, format="mixed").map(lambda x: x.timestamp() if pd.notna(x) else np.nan)
    keep = ["mid", "question", "slug", "event_id", "neg_risk", "group_item_title", "is_sports", "is_mention", "is_geo",
            "is_updown", "is_cryptoprice", "pay_yes", "resolved", "t_end", "t_closed", "t_res", "t_start", "volume",
            "sports_market_type", "tag_slugs", "event_title", "outcomes"]
    u = m[keep].copy()
    u.to_parquet(f"{OUT}/universe.parquet", index=False)
    return u

def bars():
    import glob, os
    con = duckdb.connect()
    con.execute("SET threads=4; SET memory_limit='10GB'; SET preserve_insertion_order=false; SET temp_directory='/home/user/data/tmp';")
    con.execute(f"create table u as select mid, is_sports from '{OUT}/universe.parquet' where not is_updown")
    months = sorted(os.path.basename(d) for d in glob.glob("/home/user/data/slim/trades/ym=*"))
    for name, width, cond in [("hourly", 3600, "true"), ("min5", 300, "u.is_sports")]:
        os.makedirs(f"{OUT}/{name}", exist_ok=True)
        for ym in months:
            dst = f"{OUT}/{name}/{ym}.parquet"
            if os.path.exists(dst):
                continue
            con.execute(f"""
            COPY (
              with f as (
                select f.mid, f.ts, f.usd, case when f.tok1 then f.px else 1 - f.px end y, (f.tbuy = f.tok1) tb
                from read_parquet('/home/user/data/slim/trades/{ym}/*.parquet') f join u on f.mid = u.mid where {cond})
              select mid, (ts // {width}) * {width} as t, sum(usd) usd, count(*) n,
                sum(y * usd) / sum(usd) vwap, arg_max(y, ts) last_px, max(ts) last_ts, min(ts) first_ts,
                sum(case when tb then usd else 0 end) usd_tbuy, sum(case when not tb then usd else 0 end) usd_tsell,
                sum(case when tb then y * usd end) / nullif(sum(case when tb then usd end), 0) ask_vw,
                sum(case when not tb then y * usd end) / nullif(sum(case when not tb then usd end), 0) bid_vw,
                arg_max(y, ts) filter (where tb) last_ask, arg_max(y, ts) filter (where not tb) last_bid
              from f group by 1, 2
            ) TO '{dst}' (FORMAT PARQUET, COMPRESSION ZSTD)""")
        print(name, con.execute(f"select count(*), count(distinct mid) from '{OUT}/{name}/*.parquet'").fetchall(), flush=True)


if __name__ == "__main__":
    import os
    os.makedirs("/home/user/data/tmp", exist_ok=True)
    u = universe()
    print(len(u), u[["is_sports", "is_mention", "is_geo", "is_updown", "is_cryptoprice", "resolved"]].sum().to_dict())
    bars()
