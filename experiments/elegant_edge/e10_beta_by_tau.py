"""E10 (exploratory, descriptive): beta by days left, non-sports types, top 300, one look per market per bucket,
favourite side, Yes 2-98c; dev and Test A apart. Does the squeeze fade near the deadline?"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
HUNT = HERE.parent / "crowd_rule_plus"
sys.path.insert(0, str(HUNT)); sys.path.insert(0, str(HERE))
import hunt as H  # noqa: E402
import e3_mle as E3  # noqa: E402
BK = [(1, 3), (4, 7), (8, 14), (15, 30), (31, 60), (61, 120), (121, 400)]
h = H.Hist(max_rank=300)
c = pd.read_parquet(HUNT / "cands300.parquet")
c = c[c.mtype.isin(["Deadline", "Other yes/no", "Multi-outcome"])]
out = []
for lo, hi in BK:
    x = c[(c.te >= lo) & (c.te <= hi) & (c.p_yes >= 0.02) & (c.p_yes < 0.98)]
    b = H.bets(h, x, pd.Series(np.where(x.p_yes >= 0.5, "YES", "NO"), index=x.index))
    out.append(b.assign(bucket=f"{lo}-{hi}", lo=lo))
b = pd.concat(out, ignore_index=True)
b = b[b.resolved].assign(y=lambda z: z.p_yes, o_yes=lambda z: z.payout_yes.astype(float))
b.to_parquet(HERE / "tau_looks.parquet")
for per, x in (("DEV", b[b.day < H.SPLIT]), ("TEST A", b[b.day >= H.SPLIT])):
    print(per)
    for (lo, bk), g in x.groupby(["lo", "bucket"]):
        be = E3.fit_beta(g); l, u = E3.boot(g, E3.fit_beta, n=200)
        cl, cu = H.ci(g)
        mid = g[(np.maximum(g.y, 1 - g.y) < 0.85)]
        print(f"  {bk:<8} {len(g):5d} looks  beta {be:.3f} [{l:.3f},{u:.3f}]  favourite {g.pnl.mean()*100:+5.2f}c [{cl*100:+.2f},{cu*100:+.2f}]"
              f"   favourite 50-85c {mid.pnl.mean()*100:+6.2f}c ({len(mid)})")
