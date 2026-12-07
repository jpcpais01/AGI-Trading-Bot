"""E12: a learned calibration. Logistic regression fitted on the dev period only (markets that resolved before Aug
2025): does the favourite win, given its price, side, market type, area, days left and liquidity tier? Then bet the
favourite wherever the fitted chance beats the price by X, on the test period it never saw."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
HERE = Path(__file__).resolve().parent
h = H.Hist(max_rank=300)
c = pd.read_parquet(HERE / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
c = c[(c.te >= 1) & (c.pf >= 0.55) & (c.pf < 0.999)].copy()
c["teb"] = pd.cut(c.te, [0, 7, 30, 90, 10_000], labels=["1-7", "8-30", "31-90", "91+"]).astype(str)
c["tier"] = np.where(c.rk <= 100, "t100", "t300")
lp = np.log(c.pf / (1 - c.pf))
X = pd.DataFrame({"lp": lp, "lp2": lp ** 2, "yes": (c.fav == "YES").astype(float)}, index=c.index)
for col in ("mtype", "area", "teb", "tier"):
    X = X.join(pd.get_dummies(c[col], prefix=col, dtype=float).iloc[:, 1:])
for t in c.mtype.unique():                                      # price slope per market type
    X[f"lp_x_{t}"] = lp * (c.mtype == t)
X.insert(0, "const", 1.0)
y = np.where(c.payout_yes.notna(), np.where(c.fav == "YES", c.payout_yes, 1 - c.payout_yes), np.nan)
# training rows: dev, resolved before the split, one row per market per days-left bucket (its first day there)
tr = c[(c.day < H.SPLIT) & (c.close_day < H.SPLIT) & pd.notna(y)].sort_values("day").groupby(["market_id", "teb"]).head(1).index
Xt, yt = X.loc[tr].to_numpy(), y[c.index.get_indexer(tr)]
w = np.zeros(Xt.shape[1]); lam = 1.0
for _ in range(50):                                              # ridge-penalised IRLS
    z = Xt @ w; p = 1 / (1 + np.exp(-z)); W_ = p * (1 - p)
    g = Xt.T @ (yt - p) - lam * np.r_[0, w[1:]]
    Hs = Xt.T @ (Xt * W_[:, None]) + lam * np.diag(np.r_[0, np.ones(len(w) - 1)])
    step = np.linalg.solve(Hs, g); w += step
    if np.abs(step).max() < 1e-8:
        break
print(f"fitted on {len(tr):,} dev rows ({int(yt.sum())} favourite wins)")
c["q"] = 1 / (1 + np.exp(-(X.to_numpy() @ w)))
c["gap"] = c.q - c.pf
W = 44
for E in (0.01, 0.02, 0.03, 0.05):
    m = c.gap >= E
    b = H.bets(h, c[m], c.fav[m]); b["st"] = np.where(b.side == "YES", 0.10, 0.05)
    print(H.line(f"fitted chance beats the price by >= {100*E:.0f}c", b, h, frac="st", width=W))
    t = b[b.day >= H.SPLIT]
    print(f"  {'':<{W}s} test by type: " + ", ".join(f"{k} {100*g.pnl.mean():+.1f}c ({len(g)})" for k, g in t.groupby("mtype")), flush=True)
for E in (0.02, 0.05):
    m = c.gap <= -E
    dog = pd.Series(np.where(c.fav == "YES", "NO", "YES"), index=c.index)
    print(H.line(f"price beats the fitted chance by >= {100*E:.0f}c: underdog", H.bets(h, c[m], dog[m]), width=W))
