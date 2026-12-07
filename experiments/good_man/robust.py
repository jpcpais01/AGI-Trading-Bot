"""Does a model's portfolio result survive other reasonable constructions? (a robustness check, not a new model)
For each score: 30 names weighted by rank (João's portfolio), 30 equal weight, 50 weighted by rank, 95 equal weight.
All after 10 bp per dollar traded, kept while in the top 1.5x of the size, since Mar 31, 2023.
Usage: python3 robust.py   (writes data/robust.json)
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

H = Path(__file__).parent; D = H / "data"
sys.path.insert(0, str(H))
import portfolio as P
from models import account_table

KEYS = {"money2": "Financials", "good_man3": "Good Man, equal pillars", "good_man3_led": "Good Man, financials x2",
        "trust": "Trust", "sound": "Name", "vision_rev": "Vision"}


def build(T, px, key, n, equal):
    hist = P.pick(T, px, key, n=n, keep=int(n * 1.5))
    if equal:
        hist = {d: pd.Series(1 / len(w), index=w.index) for d, w in hist.items()}
    nav, _ = P.simulate_w(hist, px)
    return nav


def main():
    px, irx = P.load_px()
    A, _ = account_table()
    out = {}
    for key, label in KEYS.items():
        T = A.dropna(subset=[key])
        row = {}
        for name, n, eq in [("30 rank", 30, False), ("30 equal", 30, True), ("50 rank", 50, False), ("95 equal", 95, True)]:
            st = P.stats(build(T, px, key, n, eq).loc["2023-03-31":], irx)
            row[name] = {k: round(float(v), 4) for k, v in st.items()}
        out[label] = row
        print(f"{label:26s} " + "  ".join(f"{k}: {v['cagr']*100:+.1f}%/yr sh {v['sharpe']:.2f}" for k, v in row.items()))
    json.dump(out, open(D / "robust.json", "w"), indent=1)


if __name__ == "__main__":
    main()
