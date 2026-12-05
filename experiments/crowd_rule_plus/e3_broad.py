"""E3: a broader crowd rule built from the map (choices made on the dev period's cells)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
h = H.Hist(max_rank=300)
c = pd.read_parquet(Path(__file__).resolve().parent / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
nonsport = c.mtype.isin(["Deadline", "Other yes/no", "Multi-outcome"])
def win(lo, hi): return (c.te >= lo) & (c.te <= hi)
V = {
 "V0 crowd rule replica: top100 Deadline 80-99c 8-30d": (c.rk <= 100) & (c.mtype == "Deadline") & (c.pf >= .80) & (c.pf < .99) & win(8, 30),
 "V1 top100: Deadline/Other 80-99.9c + Multi 90-99.9c, 8-30d": (c.rk <= 100) & win(8, 30) & (((c.mtype.isin(["Deadline", "Other yes/no"])) & (c.pf >= .80)) | ((c.mtype == "Multi-outcome") & (c.pf >= .90))) & (c.pf < .999),
 "V2 V1 + top300 97-99.9c non-sports, 8-30d": ((c.rk <= 100) & win(8, 30) & (((c.mtype.isin(["Deadline", "Other yes/no"])) & (c.pf >= .80)) | ((c.mtype == "Multi-outcome") & (c.pf >= .90))) & (c.pf < .999)) | (nonsport & win(8, 30) & (c.pf >= .97) & (c.pf < .999)),
 "V3 V1 with 8-90d": (c.rk <= 100) & win(8, 90) & (((c.mtype.isin(["Deadline", "Other yes/no"])) & (c.pf >= .80)) | ((c.mtype == "Multi-outcome") & (c.pf >= .90))) & (c.pf < .999),
 "S  top300 97-99.9c non-sports 8-30d (steady)": nonsport & win(8, 30) & (c.pf >= .97) & (c.pf < .999),
}
out = {}
for k, m in V.items():
    b = H.bets(h, c[m], c.fav[m])
    b["yes10"] = np.where(b.side == "YES", 0.10, 0.05)
    out[k] = b
    print(H.line(k, b, h, frac=0.05, width=58))
    print(H.line("   same bets, 10% Yes / 5% No", b, h, frac="yes10", width=58))
    for s in ("YES", "NO"):
        x = b[b.side == s]; d, t = x[x.day < H.SPLIT], x[x.day >= H.SPLIT]
        print(f"     {s:3s}: {len(x):4d} bets {100*x.pnl.mean():+5.1f}c | dev {100*d.pnl.mean():+5.1f}c ({len(d)}) test {100*t.pnl.mean() if len(t) else np.nan:+5.1f}c ({len(t)})")
    print(flush=True)
pd.concat({k: v for k, v in out.items()}, names=["variant"]).to_parquet(Path(__file__).resolve().parent / "e3_bets.parquet")
