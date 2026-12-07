"""Collect every development variant, apply Holm and BH across the whole family, pick survivors."""
import numpy as np, pandas as pd
from strategy_lab.common import holm, bh, RESULTS

def collect():
    c12 = pd.read_csv("/home/user/data/c12_dev.csv")
    c12["variant"] = c12.regime + " " + c12.tf + " tau=" + c12.tau.astype(str) + "s fav " + c12.band
    c3 = pd.read_csv("/home/user/data/c3_dev.csv")
    c3["variant"] = c3.regime + " " + c3.tf + " tau=" + c3.tau.astype(str) + "s " + c3.band
    c45 = pd.read_csv("/home/user/data/c45_dev.csv")
    c45["variant"] = c45.regime + " " + c45.tf + " tau=" + c45.tau.astype(str) + "s " + c45.band
    cc = pd.concat([c12, c3, c45])[["strategy", "variant", "n", "mean_ret", "z", "p"]]
    nn = []
    for f in ["n5_n6_n8_n9", "n3", "n3_n7_n1_n2", "n4"]:
        try:
            nn.append(pd.read_csv(f"/home/user/data/n_dev_{f}.csv"))
        except FileNotFoundError:
            pass
    nn = pd.concat(nn)
    # N3 from the fixed-ladder run supersedes the one in the slow batch
    nn = nn.drop_duplicates(["strategy", "variant"], keep="last") if False else nn
    n3_fixed = pd.read_csv("/home/user/data/n_dev_n3.csv")
    nn = pd.concat([nn[nn.strategy != "N3"], n3_fixed])
    allv = pd.concat([cc, nn[["strategy", "variant", "n", "mean_ret", "z", "p"]]], ignore_index=True)
    return allv

if __name__ == "__main__":
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
    a = collect()
    FAMILY = 202  # pre-registered; variants not run (N10, C3 for SOL/XRP) count as p = 1
    p = np.concatenate([a.p.fillna(1).values, np.ones(max(0, FAMILY - len(a)))])
    a["holm"] = holm(p)[:len(a)]
    a["bh_q"] = bh(p)[:len(a)]
    a["dev_survivor"] = (a.holm < 0.05) & (a.mean_ret > 0) & (a.n >= 30)
    a.to_csv("/home/user/data/family_dev.csv", index=False)
    a.to_csv(f"{RESULTS}/dev_family.csv", index=False)
    print(len(a), "variants run of", FAMILY)
    print(a.sort_values("p").head(25).round(5).to_string())
    print("\nsurvivors per strategy:")
    s = a[a.dev_survivor].sort_values("z", ascending=False)
    print(s.groupby("strategy").head(1).round(5).to_string())
