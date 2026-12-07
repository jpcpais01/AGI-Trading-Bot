"""Run the N family; save every trade (dev and holdout) but print development statistics only."""
import time, sys
import numpy as np, pandas as pd
from strategy_lab import n_strategies as ns
from strategy_lab.common import bet_test, clustered_mean

def dev_stats(tr):
    rows = []
    for (s, v), g in tr[tr.period == "dev"].groupby(["strategy", "variant"]):
        if s in ("N3", "N4"):
            st = clustered_mean(g.ret.values, g.cluster.values); z = st["t"]
        else:
            st = bet_test(g.ret.values, g.cost.values, g.cluster.values); z = st["z"]
        rows.append(dict(strategy=s, variant=v, n=st["n"], mean_ret=st["mean"], z=z, p=st["p"],
                         avg_px=g.px.mean() if "px" in g else np.nan, hit=(g.payout > 0.5).mean() if s != "N3" else (g.payout >= 1).mean()))
    return pd.DataFrame(rows)

if __name__ == "__main__":
    which = sys.argv[1:] or ["n1", "n2", "n3", "n5", "n6", "n7", "n8", "n9"]
    t = time.time()
    u, hb = ns.load()
    print("loaded", len(u), "markets", len(hb), "bars", round(time.time() - t), "s", flush=True)
    res = []
    for w in which:
        t = time.time()
        if w == "n1":
            tr = ns.n1_shock(u, hb)
        elif w == "n2":
            m5 = pd.read_parquet("/home/user/data/n/min5")
            tr = ns.n1_shock(u, hb, sports=True, bars=m5, window="30min", tag="N2")
        elif w == "n3":
            tr, pr = ns.n3(u, hb)
            pr.to_parquet("/home/user/data/n/ladder_pairs.parquet")
            print("ladder pairs", pr.kind.value_counts().to_dict())
        elif w == "n4":
            tr = ns.n4(u)
        else:
            tr = getattr(ns, w)(u, hb)
        tr.to_parquet(f"/home/user/data/n/trades_{w}.parquet")
        ds = dev_stats(tr)
        res.append(ds)
        print(w, len(tr), "trades,", round(time.time() - t), "s", flush=True)
        print(ds.round(4).to_string(), flush=True)
    pd.concat(res).to_csv("/home/user/data/n_dev_" + "_".join(which) + ".csv", index=False)
