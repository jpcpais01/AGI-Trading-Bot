"""Bar part 3: luck. 120 resamples of whole events (seed 11, paired, as PR 66 E28c): the same resampled events run
through B and through H at k* (house.py's house_meta.json). Usage: python -I luck.py HOUSEDIR"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "crowd_rule_plus"))
import hunt as H  # noqa: E402
import house as Ho  # noqa: E402
HOUSE = Path(sys.argv[1])
meta = json.loads((HOUSE / "house_meta.json").read_text())
k = meta["kstar"] if meta["kstar"] is not None else 1.0
h = H.Hist(max_rank=300)
allb = pd.read_parquet(HOUSE / "house_bets.parquet")
allb["market_id"] = allb.market_id.astype(str)
ev = allb.event_id.fillna(allb.market_id).astype(str)
ids = ev.unique()
groups = {e: g for e, g in allb.groupby(ev)}
rng = np.random.default_rng(11)
eB, eH, dB, dH = [], [], [], []
for it in range(120):
    pick = pd.Series(rng.choice(ids, len(ids))).value_counts()
    parts = []
    for e, n in pick.items():
        g = groups[e]
        for j in range(n):
            parts.append(g.assign(market_id=g.market_id + f"#{j}"))
    x = pd.concat(parts, ignore_index=True)
    h.px.update({m: h.px[m.split("#")[0]] for m in x.market_id.unique() if m.split("#")[0] in h.px})
    mb = H.money(Ho.account(h, x[x.strategy == "B"], d0=meta["d0"]))
    mh = H.money(Ho.account(h, x[x.strategy == "H"], k=k, d0=meta["d0"]))
    eB.append(mb["end"]); eH.append(mh["end"]); dB.append(mb["dd"]); dH.append(mh["dd"])
    if it % 20 == 19:
        print(f"  {it + 1} resamples done", flush=True)
eB, eH, dB, dH = map(np.array, (eB, eH, dB, dH))
print(f"LUCK (120 resamples of whole events, seed 11): $100 became, 5% / median / 95%")
print(f"  B          {np.percentile(eB, [5, 50, 95]).round(0)}  worst drop median {100 * np.median(dB):.0f}%")
print(f"  H at x{k:.1f}   {np.percentile(eH, [5, 50, 95]).round(0)}  worst drop median {100 * np.median(dH):.0f}%")
n = int((eH > eB).sum())
print(f"  H ahead in {n} of 120 (the bar: 72+): part 3 {'PASSES' if n >= 72 else 'FAILS'}; median H / B {np.median(eH / eB):.2f}")
