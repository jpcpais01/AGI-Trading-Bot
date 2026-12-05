"""E11: candidate third layers on top of A + B (pre-registered list; each judged by what it adds to one account).
L1 resolution layer: any type, from 2 days before the scheduled end to 30 days after it, favourite 97-99.9c.
L2 brand-new markets: non-sports, created <= 3 days before, favourite 90-99.9c, >= 3 days left.
L3 far longshots: Multi-outcome, the No side at 65-97c, 31-90 days left (the E6 map's most consistent region)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
HERE = Path(__file__).resolve().parent
h = H.Hist(max_rank=300)
c = pd.read_parquet(HERE / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
AB = pd.read_parquet(HERE / "combo_bets.parquet")
nonsport = c.mtype.isin(["Deadline", "Other yes/no", "Multi-outcome"])
L = {
    "L1 resolution 97-99.9c, -30..+2d": (c.te >= -30) & (c.te <= 2) & (c.pf >= .97) & (c.pf < .999),
    "L1b same, non-sports only": nonsport & (c.te >= -30) & (c.te <= 2) & (c.pf >= .97) & (c.pf < .999),
    "L2 new markets 90-99.9c": nonsport & (c.age <= 3) & (c.pf >= .90) & (c.pf < .999) & (c.te >= 3),
    "L3 Multi No 65-97c, 31-90d": (c.mtype == "Multi-outcome") & (c.fav == "NO") & (c.pf >= .65) & (c.pf < .97) & (c.te >= 31) & (c.te <= 90),
}
W = 40
print(H.line("A + B (reference)", AB, h, frac="st", width=W))
for k, m in L.items():
    b = H.bets(h, c[m], c.fav[m])
    b["per_day"] = b.pnl / b.hold
    for st in (0.05, 0.10):
        b["st"] = st
        print(H.line(f"{k} alone, {100*st:.0f}%", b, h, frac="st", width=W))
        b["eng"] = k
        x = pd.concat([AB, b], ignore_index=True).sort_values(["fill_day", "eng"]).groupby("market_id", sort=False).head(1)
        a = H.money(H.account(h, x, "st")); t = H.money(H.account(h, x[x.day >= H.SPLIT], "st", d0=H.SPLIT))
        print(f"  {'':<{W}s} A + B + this at {100*st:.0f}%: ${a['end']} (worst {100*a['dd']:.0f}%); from Aug 2025 ${t['end']} (worst {100*t['dd']:.0f}%); new bets {(x.eng == k).sum()}")
    print(f"  {'':<{W}s} median hold {b.hold.median():.0f}d, mean pnl per day held {100*b.per_day.mean():.2f}c", flush=True)
