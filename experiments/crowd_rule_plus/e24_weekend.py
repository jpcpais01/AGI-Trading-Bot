"""E24: if the overnight lead is "the crowd ignores quiet hours", weekly crypto touch markets should show it when only
the weekend is left (crypto trades thinly on weekends). Weekly markets end Monday 00:00 ET; buy the 97-99.9c side at
21:00 UTC on Friday or Saturday vs Monday-Thursday, first such day per market."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402
import wide as W  # noqa: E402
HERE = Path(__file__).resolve().parent
mk = W.markets(Path(sys.argv[1]))
hw = W.hist(mk)
c = pd.read_parquet(HERE / "wide_cands.parquet")
c = c[c.kind == "weekly"].copy()
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
c["dow"] = pd.to_datetime(c.day * 86400, unit="s").dt.dayofweek          # 0 = Monday
def show(l, g):
    if len(g) < 5:
        print(f"  {l:<40} {len(g)} bets"); return
    lo, hi = H.ci(g)
    print(f"  {l:<40} {len(g):>5} bets {100 * g.pnl.mean():+.2f}c ({100 * lo:+.2f} to {100 * hi:+.2f}) lost {int(g.lost.sum())} avg {100 * g.p.mean():.1f}c held {g.hold.mean():.1f}d")
for lo_, hi_ in ((0.90, 0.97), (0.97, 0.999)):
    band = (c.pf >= lo_) & (c.pf < hi_)
    for lab, m in (("Friday or Saturday (only the weekend left)", c.dow.isin([4, 5])), ("Monday to Thursday", c.dow.isin([0, 1, 2, 3]))):
        b = H.bets(hw, c[band & m], c.fav[band & m])
        show(f"{lo_:.2f}-{hi_:.3f} {lab}", b)
        for s, g in b.groupby("dir"):
            show(f"    {s}", g)
