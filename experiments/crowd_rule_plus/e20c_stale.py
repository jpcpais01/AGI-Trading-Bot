"""E20c: is E20's profit real or stale prices? Split E20's any-hour bets (6+ hours after the window opens, filled at
the next hour's price) by how much the market traded that day (poly-history's daily volume)."""
import sys
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402
import e20_intraday as E  # noqa: E402

HERE = Path(__file__).resolve().parent
for name in ("intraday_21", "intraday_hour"):
    c = pd.read_parquet(HERE / f"{name}.parquet")
    if name == "intraday_hour":
        c = c[c.hours_open >= 6]
    c["edge"] = c.p_model - c.p_yes
    c["day"] = (c.t // 86400).astype("int64")
    q = c[c.edge.abs() >= 0.10].sort_values("t").groupby("market_id").head(1).copy()
    q["side"] = np.where(q.edge > 0, "YES", "NO")
    v = duckdb.connect().execute(f"SELECT market_id, day, usd FROM '{H.PH}/daily_market_v2.parquet' WHERE market_id IN (SELECT unnest(?))",
                                 [q.market_id.unique().tolist()]).df()
    v["day"] = v.day.astype("int64")
    q = q.merge(v, on=["market_id", "day"], how="left")
    q["usd"] = q.usd.fillna(0)
    b = E.settle(q, late=True)
    print(f"\n{name}: |edge| >= 0.10, filled at the next hour's price, by that day's traded $ in the market")
    for lab, m in (("no trades that day (or not in the data)", b.usd == 0), ("$1-100", (b.usd > 0) & (b.usd < 100)),
                   ("$100-1,000", (b.usd >= 100) & (b.usd < 1000)), ("$1,000+", b.usd >= 1000)):
        E.show(lab, b[m], width=44)
        for s, g in b[m].groupby("side"):
            E.show(f"   bought {s}", g, width=44)
