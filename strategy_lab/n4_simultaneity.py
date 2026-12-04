"""Robustness check for N4 (multi-outcome sums): were the bids that summed above 1.05 there at the same time?
For each signal (event, hour), every outcome's last taker-sell price (its bid) is taken within the same 60 s
window, minute by minute; the signal is 'simultaneous' if some minute has a bid for every outcome summing > 1.05."""
import duckdb, numpy as np, pandas as pd

n4 = pd.read_parquet("/home/user/data/n/trades_n4.parquet")
sig = n4[n4.variant == "m=0.05 over: buy all NO"][["event_id", "t", "n", "s_bid", "ret", "period"]].copy()
em = pd.read_parquet("/home/user/data/n/event_markets.parquet")[["event_id", "mid"]].dropna()
em["mid"] = em.mid.astype("int64")
legs = sig.merge(em, on="event_id")
con = duckdb.connect()
con.execute("SET threads=4; SET memory_limit='10GB';")
con.register("legs", legs[["event_id", "t", "mid"]])
f = con.execute("""
  select l.event_id, l.t, f.mid, f.ts, case when f.tok1 then f.px else 1 - f.px end y
  from read_parquet('/home/user/data/slim/trades/*/*.parquet', hive_partitioning=true) f
  join legs l on f.mid = l.mid and f.ts >= l.t and f.ts < l.t + 3600
  where (f.tbuy <> f.tok1)""").fetchdf()
out = []
for (ev, t), g in f.groupby(["event_id", "t"]):
    n = int(sig[(sig.event_id == ev) & (sig.t == t)].n.iloc[0])
    best = np.nan
    for m in range(t + 60, t + 3601, 60):
        w = g[(g.ts > m - 60) & (g.ts <= m)]
        last = w.sort_values("ts").groupby("mid").y.last()
        if len(last) == n:
            best = np.nanmax([best, last.sum()])
    out.append((ev, t, best))
r = sig.merge(pd.DataFrame(out, columns=["event_id", "t", "best_simultaneous_sum"]), on=["event_id", "t"], how="left")
r["simultaneous"] = r.best_simultaneous_sum > 1.05
r.to_parquet("/home/user/data/n/n4_simultaneity.parquet")
print(r.groupby("period").agg(n=("ret", "size"), any_minute_all_outcomes=("best_simultaneous_sum", lambda s: s.notna().mean()),
                              simultaneous=("simultaneous", "mean"), mean_ret=("ret", "mean")).round(3))
print("mean return when simultaneous:", r[r.simultaneous].groupby("period").ret.agg(["size", "mean"]).round(4).to_dict())
