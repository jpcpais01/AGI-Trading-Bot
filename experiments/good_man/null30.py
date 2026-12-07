"""How lucky can a 30-stock portfolio get? The same construction as portfolio.py (30 names, rank weights 30..1,
kept while in the top 45, 10 bp per trade) on RANDOM scores: each company draws one random score and keeps it, like
a fixed name sound, so a model's result can be read against what chance alone produces from the same universe.
Usage: python3 null30.py [n=300]   (writes data/null30.json)
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

H = Path(__file__).parent; D = H / "data"
sys.path.insert(0, str(H))
import portfolio as P
from models import broad_table, account_table


def run(T, px, irx, n, seed):
    rng = np.random.default_rng(seed)
    tick = T.ticker.unique(); out = []
    for _ in range(n):
        sc = dict(zip(tick, rng.random(len(tick))))
        S = T[["month", "ticker", "sector"]].assign(score=T.ticker.map(sc))
        nav, _ = P.simulate_w(P.pick(S, px, "score"), px)
        out.append(P.stats(nav, irx))
    return pd.DataFrame(out)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    px, irx = P.load_px()
    B, _ = broad_table(); A, _ = account_table()
    res = {}
    for name, T in [("since 2021-12-31 (broad)", B), ("since 2023-03-31 (accounts)", A)]:
        df = run(T, px, irx, n, 7)
        res[name] = {k: {f"p{q}": float(np.percentile(df[k], q)) for q in (5, 25, 50, 75, 95)} for k in df}
        res[name]["n"] = n
        print(name, {k: {q: round(v, 3) for q, v in d.items()} for k, d in res[name].items() if k != "n"})
    json.dump(res, open(D / "null30.json", "w"), indent=1)


if __name__ == "__main__":
    main()
