"""C4 (cross-asset lag) and C5 (late cheap maker bid) on development periods."""
import numpy as np, pandas as pd, duckdb
from strategy_lab.common import ret_per_dollar, tick_slip, bet_test, fee_rate_crypto, crypto_period_sql, RESULTS

def c4(per, reg):
    st = pd.read_parquet(f"/home/user/data/states_{per}.parquet")
    st = st[st.tau.isin([30, 60])]
    b = st[st.asset == "btc"][["tf", "tau", "t_end", "up_last"]].rename(columns={"up_last": "btc_up"})
    e = st[st.asset == "eth"].merge(b, on=["tf", "tau", "t_end"])
    e = e[e.btc_up.notna() & e.up_last.notna()]
    up = (e.btc_up >= 0.85) & (e.up_last <= 0.60)
    dn = (e.btc_up <= 0.15) & (e.up_last >= 0.40)
    t = e[up | dn].copy()
    t["side_up"] = up[up | dn].values
    raw = np.where(t.side_up, t.ask_up, t.ask_dn)
    t = t[~np.isnan(raw)]
    raw = raw[~np.isnan(raw)]
    t["px"] = raw + tick_slip(raw)
    t["win"] = np.where(t.side_up, t.up_won, 1 - t.up_won)
    t["ret"] = ret_per_dollar(t.px, t.win, 0.01)
    pxc = np.clip(t.px, 0.001, 0.999)
    t["cost"] = pxc + 0.01 * pxc * (1 - pxc)
    rows = []
    for (tf, tau), g in t.groupby(["tf", "tau"]):
        s = bet_test(g.ret.values, g.cost.values, g.t_end.values)
        rows.append(dict(strategy="C4", regime=reg, tf=tf, tau=tau, band="btc>=.85, eth<=.60", n=s["n"], hit=g.win.mean(),
                         avg_px=g.px.mean(), mean_ret=s["mean"], z=s["z"], p=s["p"]))
    return rows

def c5(per, reg, bid=0.02):
    st = pd.read_parquet(f"/home/user/data/states_{per}.parquet")
    st = st[(st.tau == 30) & st.up_last.notna() & (st.up_last != 0.5)][["mid", "asset", "tf", "t_end", "up_won", "up_last"]]
    con = duckdb.connect()
    con.register("st", st)
    filled = con.execute(f"""
      select st.mid,
        max(case when st.up_last < 0.5 and not f.taker_buys_up and f.up_px < {bid} then 1 else 0 end) fill_up,
        max(case when st.up_last > 0.5 and f.taker_buys_up and f.up_px > {1-bid} then 1 else 0 end) fill_dn
      from st join '/home/user/data/late_fills.parquet' f on f.mid = st.mid
      where f.ttl >= 0 and f.ttl < 30 group by 1""").fetchdf()
    t = st.merge(filled, on="mid", how="left").fillna({"fill_up": 0, "fill_dn": 0})
    t["filled"] = np.where(t.up_last < 0.5, t.fill_up, t.fill_dn) > 0
    t = t[t.filled].copy()
    t["win"] = np.where(t.up_last < 0.5, t.up_won, 1 - t.up_won)
    t["ret"] = t.win / bid - 1
    t["cost"] = bid
    rows = []
    for tf, g in t.groupby("tf"):
        s = bet_test(g.ret.values, g.cost.values, g.t_end.values)
        rows.append(dict(strategy="C5", regime=reg, tf=tf, tau=30, band=f"maker bid {bid}", n=s["n"], hit=g.win.mean(),
                         avg_px=bid, mean_ret=s["mean"], z=s["z"], p=s["p"], fill_rate=len(g) / max(1, (st.tf == tf).sum())))
    return rows

if __name__ == "__main__":
    pd.set_option("display.width", 250)
    rows = []
    for per, reg in [("spot_dev", "spot"), ("twap_dev", "twap")]:
        rows += c4(per, reg) + c5(per, reg)
    res = pd.DataFrame(rows)
    res.to_csv("/home/user/data/c45_dev.csv", index=False)
    res.to_csv(f"{RESULTS}/c45_dev.csv", index=False)
    print(res.round(4).to_string())
