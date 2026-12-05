"""E25: a second prediction from the quiet-hours story, written before running: in the daily crypto touch markets
(they end at midnight ET = 04:00/05:00 UTC), the 97-99.9c side bought while the busy US hours are still ahead
(decided 12:00-18:00 UTC) should make nothing or lose; bought when only the quiet night is left (21:00-02:00 UTC) it
should make money. Hourly prices (E20's intraday_hour.parquet); each market's first decision in the band within each
time slot; bought at that hour's price, and at the next hour's (against stale prices)."""
from pathlib import Path
import numpy as np, pandas as pd
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402
import e20_intraday as E  # noqa: E402
HERE = Path(__file__).resolve().parent
c = pd.read_parquet(HERE / "intraday_hour.parquet")
c = c[(c.kind == "daily") & (c.hours_open >= 6)].copy()
pf = np.maximum(c.p_yes, 1 - c.p_yes)
c = c[(pf >= 0.97) & (pf < 0.999)].copy()
c["hour"] = (c.t // 3600) % 24
slots = {"12:00-18:00 UTC (US session ahead)": range(12, 19), "21:00-02:00 UTC (only the night ahead)": [21, 22, 23, 0, 1, 2]}
for late in (False, True):
    print(f"-- bought at {'the next hour' + chr(39) + 's price' if late else 'that hour' + chr(39) + 's price'}")
    for lab, hrs in slots.items():
        q = c[c.hour.isin(list(hrs))].sort_values("t").groupby("market_id").head(1).copy()
        q["side"] = np.where(q.p_yes >= 0.5, "YES", "NO")
        b = E.settle(q, late)
        E.show(lab, b, width=44)
        for s, g in b.groupby("dir"):
            E.show(f"    {s}", g, width=44)
