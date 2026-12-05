"""Round 46 (PREREGISTRATION.md): the favourite at 80-97c on round 45's fresh listing.

Usage: python -I round46.py OUTDIR   (reads OUTDIR/fresh_sleeve_markets.json from fresh_sleeve.py)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
_argv, sys.argv = sys.argv, sys.argv[:2]
from fresh_deadline import line  # noqa: E402
sys.argv = _argv

FEE, HALF = 0.01, 0.005


def main() -> int:
    m = pd.read_json(Path(sys.argv[1]) / "fresh_sleeve_markets.json", dtype={"market_id": str, "event_id": str})
    d = m[m.p_dec.notna() & m.fill.notna()]
    b = d[((d.p_dec >= 0.80) & (d.p_dec < 0.97)) | ((d.p_dec > 0.03) & (d.p_dec <= 0.20))].copy()
    b["side"] = np.where(b.p_dec >= 0.5, "YES", "NO")
    b["p"] = np.where(b.side == "YES", b.fill, 1 - b.fill)
    b = b[(b.p > 0.005) & (b.p < 0.995)].copy()
    b["pe"] = b.p + HALF + FEE * b.p * (1 - b.p)
    b["payout_side"] = np.where(b.side == "YES", b.payout_yes, 1 - b.payout_yes)
    b["pnl"] = b.payout_side / b.pe - 1
    q = np.where(b.side == "YES", b.p_dec, 1 - b.p_dec)
    print(line("R46 favourites at 80-97c, 14 days out (fresh)", b))
    print("   " + line("80-90c at the decision", b[q < 0.90]))
    print("   " + line("90-97c at the decision", b[q >= 0.90]))
    for k in ("YES", "NO"):
        print("   " + line(f"{k} favourites", b[b.side == k]))
    print("   " + line("one bet per event", b.sort_values("volume", ascending=False).groupby("event_id").head(1)))
    print(f"   won {100 * (b.payout_side > 0.5).mean():.1f}% at {100 * b.p.mean():.1f}c paid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
