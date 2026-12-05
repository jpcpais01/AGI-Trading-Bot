"""E26d: the overnight lead at the real ask. Tonight's live books (E26: 2026-12-05 00:15 UTC, the December 4 daily
markets, ~5 hours left) show two kinds of far strike: where the midpoint is 99.2c+ the ask sits 0.05-0.15c above it
(Bitcoin, with $500-$34,000 there); where the midpoint is 98-98.6c the ask is 99.7-99.9c (Ethereum). Recorded prices
(the midpoint in the hourly history, trade VWAPs in the daily one) never see that. Three fills for the same bets:
  as recorded (+0.05c, the backtest's cost) | tight books: recorded +0.15c | tonight's books: +0.15c where the
  recorded price is 99.2c+, else at least 99.7c. Never above 99.9c, the highest price allowed.
Usage: python -I e26d_real_ask.py <dir>/touch_events.jsonl"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402
import wide as W  # noqa: E402
import e20_intraday as E  # noqa: E402
HERE = Path(__file__).resolve().parent


def scen(b, label):
    p, extra = b["p"], b["pe"] - b["p"]   # extra = the backtest's half-spread + fee
    fills = {
        "as recorded": b["pe"],
        "tight books (+0.15c)": np.minimum(p + 0.0015, 0.999) + (extra - b["hs"]),
        "tonight's books": np.minimum(np.where(p >= 0.992, p + 0.0015, np.maximum(p + 0.0015, 0.997)), 0.999) + (extra - b["hs"]),
    }
    print(f"{label}: {len(b)} bets, lost {int(b['lost'].sum())}, average recorded price {p.mean()*100:.2f}c")
    for k, pe in fills.items():
        r = b["payout"] / pe - 1
        x = b.assign(pnl=r)
        lo, hi = H.ci(x)
        print(f"  {k:<22} {r.mean()*100:+.2f}c per $1 (95% {lo*100:+.2f} to {hi*100:+.2f})")


mk = W.markets(Path(sys.argv[1]))
hw = W.hist(mk)
cw = pd.read_parquet(HERE / "wide_cands.parquet")
cw["fav"] = np.where(cw.p_yes >= 0.5, "YES", "NO"); cw["pf"] = np.maximum(cw.p_yes, 1 - cw.p_yes)
m = (cw.kind == "daily") & (cw.pf >= 0.97) & (cw.pf < 0.999)
N = H.bets(hw, cw[m], cw.fav[m])
N = N[N.resolved].copy()
scen(N, "E22, daily prices (trade VWAPs), decided 21:00 UTC")
c = pd.read_parquet(HERE / "intraday_hour.parquet")
c = c[(c.kind == "daily") & (c.hours_open >= 6)].copy()
pf = np.maximum(c.p_yes, 1 - c.p_yes)
c = c[(pf >= 0.97) & (pf < 0.999)].copy()
c["hour"] = (c.t // 3600) % 24
for lab, hrs in (("hourly prices, 21:00-02:00 UTC, bought an hour later", [21, 22, 23, 0, 1, 2]),
                 ("hourly prices, 12:00-18:00 UTC, bought an hour later", list(range(12, 19)))):
    q = c[c.hour.isin(hrs)].sort_values("t").groupby("market_id").head(1).copy()
    q["side"] = np.where(q.p_yes >= 0.5, "YES", "NO")
    b = E.settle(q, True)
    scen(b, lab)
    if "21:00" in lab:
        for a, g in b.groupby("asset"):
            scen(g, f"  {a}")
