"""Curves for the chart: the crowd rule vs the new rule, whole period and from Aug 2025."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
import layers as Ly
h = H.Hist(max_rank=300)
R = Ly.official(h)
NEW = pd.read_parquet(Path(__file__).resolve().parent / "new_rule_bets.parquet")
out = {"split": H.SPLIT, "last_data_day": H.LAST}
for k, b in (("rule", R), ("new", NEW)):
    a = H.account(h, b, "st"); t = H.account(h, b[b.day >= H.SPLIT], "st", d0=H.SPLIT)
    out[k] = {"whole": [[int(d), round(float(e), 2)] for d, e in zip(a.day, a.equity)],
              "test": [[int(d), round(float(e), 2)] for d, e in zip(t.day, t.equity)],
              "m_whole": H.money(a), "m_test": H.money(t)}
    yrs = {}
    e = a.set_index("day").equity
    for y in (2023, 2024, 2025, 2026):
        d0, d1 = H.day_of(f"{y}-01-01"), min(H.day_of(f"{y + 1}-01-01"), H.TODAY)
        s0 = e[e.index <= d0].iloc[-1] if (e.index <= d0).any() else 100.0
        s1 = e[e.index <= d1].iloc[-1]
        yrs[y] = round(float(s1 / s0 - 1), 4)
    out[k]["years"] = yrs
    out[k]["n"] = int(len(b))
out["new_by_engine"] = NEW.eng.value_counts().to_dict()
json.dump(out, open(Path(__file__).resolve().parent / "chart_data.json", "w"))
print({k: (out[k]["m_whole"], out[k]["m_test"], out[k]["years"]) for k in ("rule", "new")}, out["new_by_engine"])
