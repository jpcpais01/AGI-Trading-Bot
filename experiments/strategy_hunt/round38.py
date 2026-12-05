"""Round 38 (PREREGISTRATION.md): the favourite in the middle (probability weighting + limits to arbitrage).

Round 1's I2 universe and window (daily top 300, not sports, not games, 8-30 days left) with the favourite at 55-80c;
the same in sports and games; bands and the underdog for the record.

Usage: python -I round38.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt  # noqa: E402
from round21 import passes  # noqa: E402


def main() -> int:
    h = Hunt(Path(sys.argv[1]))
    p = h.p
    win = (p.te >= 8) & (p.te <= 30)
    broad = p.nonsport & ~p.game
    mid = (p.p_fav >= 0.55) & (p.p_fav < 0.80)
    rows = {
        "I2 (reference): favourite 80-99c": (broad & (p.p_fav >= 0.80) & (p.p_fav < 0.99) & win, "fav"),
        "R38-a favourite 55-80c": (broad & mid & win, "fav"),
        "R38-b same, sports and games": (~broad & mid & win, "fav"),
        "  band 55-65c": (broad & (p.p_fav >= 0.55) & (p.p_fav < 0.65) & win, "fav"),
        "  band 65-80c": (broad & (p.p_fav >= 0.65) & (p.p_fav < 0.80) & win, "fav"),
        "  underdog 20-45c": (broad & (p.p_fav > 0.55) & (p.p_fav <= 0.80) & win, "dog"),
    }
    for lab, (sel, kind) in rows.items():
        c = p[sel]
        c = c.assign(side=c.fav_side) if kind == "fav" else c.assign(side=c.fav_side.map({"YES": "NO", "NO": "YES"}))
        b = h.bets(c, label=lab)
        s = h.stats(b)
        tag = f"  -> {'PASS' if passes(s) else 'fail'}" if lab.startswith("R38-a") else ""
        print(h.fmt(lab, s, 36) + tag)
        if lab.startswith(("R38-a", "R38-b")) and len(b):
            for k, g in b.groupby("side"):
                print("     " + h.fmt(f"side {k}", h.stats(g), 31))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
