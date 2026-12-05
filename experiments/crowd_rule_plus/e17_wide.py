"""E17: the crypto volatility model on every "What price will <coin> hit ...?" market (daily, weekly, monthly, yearly).
Usage: python -I e17_wide.py <touch_events.jsonl>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402
import wide as W  # noqa: E402

HERE = Path(__file__).resolve().parent


def show(label, b, width=44):
    if len(b) == 0:
        print(f"  {label:<{width}} no bets"); return
    lo, hi = H.ci(b)
    res = b[b.resolved]
    print(f"  {label:<{width}} {len(b):>5} bets  {b.pnl.mean() * 100:+6.1f}c per $1  (95% {lo * 100:+.1f} to {hi * 100:+.1f})  "
          f"lost {int(res.lost.sum())}/{len(res)}  avg price {b.p.mean() * 100:.0f}c", flush=True)


def main():
    mk = W.markets(Path(sys.argv[1]))
    print(f"parsed {len(mk):,} markets in {mk.event_id.nunique():,} events")
    print(mk.groupby(["kind", "dir"]).size().unstack().to_string())
    h = W.hist(mk)
    c = h.candidates()
    info = mk.set_index("market_id")[["asset", "dir", "k1", "w0", "end_ts", "kind", "title"]]
    for col in info.columns:
        c[col] = c.market_id.map(info[col])
    c["p_model"] = W.price(c)
    c["p_model_late"] = W.price(c, spot="late")
    c["p_model_90"] = W.price(c, vol_hours=2160)
    c = c[c.p_model.notna()].copy()
    c["edge"] = c.p_model - c.p_yes
    c["year"] = pd.to_datetime(c.day * 86400, unit="s").dt.year
    top = set(pd.read_parquet(HERE / "crypto_cands.parquet").market_id)
    c["in_top300"] = c.market_id.isin(top)
    c.to_parquet(HERE / "wide_cands.parquet")
    print(f"priced {len(c):,} market-days on {c.market_id.nunique():,} markets ({c[c.in_top300].market_id.nunique():,} also in the top-300 set)")

    f = c.sort_values("day").groupby("market_id").head(1)
    f = f[f.payout_yes.isin([0.0, 1.0])]
    print("\nWHO FORECASTS BETTER (first priced day per market; Brier, lower is better)")
    for k, x in f.groupby("kind"):
        for lab, y in (("dev", x[x.day < H.SPLIT]), ("test", x[x.day >= H.SPLIT])):
            if len(y) >= 20:
                print(f"  {k:<8} {lab:<5} {len(y):>5} markets  crowd {((y.p_yes - y.payout_yes) ** 2).mean():.4f}  model {((y.p_model - y.payout_yes) ** 2).mean():.4f}")

    side = pd.Series(np.where(c.edge > 0, "YES", "NO"), index=c.index)
    print("\nBET THE MODEL'S SIDE WHERE IT DIFFERS FROM THE CROWD BY X (first such day per market)")
    for X in (0.05, 0.10, 0.15, 0.20):
        m = c.edge.abs() >= X
        show(f"|edge| >= {X:.2f}", H.bets(h, c[m], side[m]))
    m = c.edge.abs() >= 0.10
    b = H.bets(h, c[m], side[m])
    b["year"] = pd.to_datetime(b.day * 86400, unit="s").dt.year
    b.to_parquet(HERE / "wide_bets.parquet")
    print("\nAT 10c: BY KIND, DIRECTION, YEAR, PERIOD")
    for k, g in b.groupby("kind"):
        show(k, g)
    for k, g in b.groupby("dir"):
        show(k, g)
    for k, g in b.groupby("side"):
        show(f"bought {k}", g)
    for k, g in b.groupby("year"):
        show(str(k), g)
    show("before Aug 2025", b[b.day < H.SPLIT]); show("from Aug 2025", b[b.day >= H.SPLIT])
    show("markets outside the top-300 set", b[~b.in_top300]); show("markets in the top-300 set", b[b.in_top300])
    for (k, y), g in b.groupby(["kind", "year"]):
        show(f"{k} {y}", g)
    for (k, d), g in b.groupby(["kind", "dir"]):
        show(f"{k} {d}", g)
    print("\nCHECKS AT 10c")
    for col, lab in (("p_model_late", "spot = 21:00-24:00 average (like the fill)"), ("p_model_90", "90-day volatility")):
        e2 = c[col] - c.p_yes
        m2 = c[col].notna() & (e2.abs() >= 0.10)
        s2 = pd.Series(np.where(e2 > 0, "YES", "NO"), index=c.index)
        b2 = H.bets(h, c[m2], s2[m2])
        b2["year"] = pd.to_datetime(b2.day * 86400, unit="s").dt.year
        show(lab, b2)
        for k, g in b2.groupby("kind"):
            show(f"  {k}", g)
        show("  2026", b2[b2.year == 2026])
    keep = H.FEE_START
    H.FEE_START = 0
    show("taker fee charged on every fill (not only from 30 Mar 2026)", H.settle(h, b.drop(columns=["pnl"])))
    H.FEE_START = keep
    show("spread and fees doubled", H.settle(h, b.drop(columns=["pnl"]), cost_mult=2.0))
    ev = b.groupby("event_id").pnl.sum().sort_values(ascending=False)
    show("without the 5 best events", b[~b.event_id.isin(ev.index[:5])])
    show("without the 20 best events", b[~b.event_id.isin(ev.index[:20])])
    print("\nNO MODEL: the same markets, always one side")
    for s in ("YES", "NO"):
        mm = c.edge.abs() >= 0.10
        show(f"always {s} where the model differs 10c+", H.bets(h, c[mm], pd.Series(s, index=c.index)[mm]))


if __name__ == "__main__":
    main()
