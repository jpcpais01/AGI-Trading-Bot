"""João, 2026-12-08 20:34 UTC, after picking sell-to-fund at 98c: "But also add a full auto sell at 99c then".
Written before the run: rec98 (sell 98c+ only to fund a bet) against rec98 + always-sell at 99c, and at 99.5c, on the
same two bet lists as sell98.py. The 99c sale wins if it beats rec98 alone in both halves.
Usage: python -I combo99.py HUNTDIR HOUSEDIR (as sell98.py). Output: results/sell98.txt. Verdict: it lost in both
halves on both lists (13 vs 55 live-like; 81 vs 40 with the sleeve); 99.5c lost less (36, 20)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sell98 as S98  # noqa: E402
HS, H = S98.HS, S98.H

if __name__ == "__main__":
    HUNT, HOUSE = Path(sys.argv[1]), Path(sys.argv[2])
    h = H.Hist(max_rank=300)
    WX = HS.weather_ids(h.lab)
    c = pd.read_parquet(HUNT / "cands300.parquet")
    c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
    nonsport = ~c.mtype.isin(["Match winner", "Spread & total"])
    win = lambda lo: (c.te >= lo) & (c.te <= 30)
    hb = lambda m: H.bets(h, c[m], c.fav[m])[HS.COLS]
    T2 = hb((c.mtype == "Multi-outcome") & (c.rk <= 100) & win(8) & (c.pf >= .90) & (c.pf < .97))
    T3 = hb(nonsport & win(8) & (c.pf >= .97) & (c.pf < .999))
    B = HS.house(HS.t1(h, HOUSE, "t1_8_30"), T2, T3, WX)
    D0 = int(B.fill_day.min())
    live = B[(B.tier < 3) & (B.p >= 0.80) & (B.p < 0.95)].reset_index(drop=True)
    V = {"hold": dict(recycle_at=None), "rec98": dict(recycle_at=0.98),
         "rec98+a99": dict(recycle_at=0.98, always_at=0.99), "rec98+a995": dict(recycle_at=0.98, always_at=0.995)}
    for name, b in (("(A) The House B as published", B), ("(B) live-like: 80-95c main bets, no sleeve", live)):
        print(f"\n== {name}")
        for lab, kw in V.items():
            print(S98.line(lab, *S98.halves(h, b, D0, **kw)), flush=True)
