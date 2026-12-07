"""The holdout: each development survivor's single pre-chosen variant, run once."""
import numpy as np, pandas as pd
from strategy_lab.crypto_late import states, connect
from strategy_lab import run_c12, run_c3
from strategy_lab.common import bet_test, clustered_mean, holm, RESULTS

rows = []
st = states("spot_holdA", con=connect())
st.to_parquet("/home/user/data/states_spot_holdA.parquet")
# C2: spot 5m, tau 5 s, favourite 0.60-0.80
tr = run_c12.trades(st, "ride")
g = tr[(tr.tf == "5m") & (tr.tau == 5) & (tr.band.astype(str) == "0.60-0.80")]
s = bet_test(g.ret.values, g.cost.values, g.t_end.values)
rows.append(dict(strategy="C2", variant="spot 5m tau=5s fav 0.60-0.80", n=s["n"], mean_ret=s["mean"], z=s["z"], p=s["p"],
                 hit=g.win.mean(), avg_px=g.px.mean()))
# C3: spot 15m, tau 10 s, m = 0.08 (k fitted on development)
c3 = run_c3.run(periods=(("spot_holdA", "spot"),))
r = c3[(c3.tf == "15m") & (c3.tau == 10) & (c3.band == "m=0.08")].iloc[0]
rows.append(dict(strategy="C3", variant="spot 15m tau=10s m=0.08", n=r.n, mean_ret=r.mean_ret, z=r.z, p=r.p, hit=r.hit, avg_px=r.avg_px))
# N4: m = 0.05, buy every NO
n4 = pd.read_parquet("/home/user/data/n/trades_n4.parquet")
g = n4[(n4.period == "hold") & (n4.variant == "m=0.05 over: buy all NO")]
s = clustered_mean(g.ret.values, g.cluster.values)
rows.append(dict(strategy="N4", variant="m=0.05 over: buy all NO", n=s["n"], mean_ret=s["mean"], z=s["t"], p=s["p"],
                 hit=(g.payout >= g.cost).mean(), avg_px=g.cost.mean()))
res = pd.DataFrame(rows)
res["holm"] = holm(res.p.values)
res["confirmed"] = (res.holm < 0.05) & (res.mean_ret > 0)
res.to_csv("/home/user/data/holdout.csv", index=False)
res.to_csv(f"{RESULTS}/holdout.csv", index=False)
pd.set_option("display.width", 250)
print(res.round(5).to_string())
