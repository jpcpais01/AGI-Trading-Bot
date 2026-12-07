"""E6: the Kelly rule of addendum 1. One number (beta = 0.88, the squeeze on dev across non-sports types) and the Kelly
criterion pick the side (the favourite), the stake (a quarter of Kelly) and, through expected log-growth per day,
which bets get the cash. No price bands, no day windows. Non-sports, non-game markets in the daily top 300."""
import sys
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
HUNT = HERE.parent / "crowd_rule_plus"
sys.path.insert(0, str(HUNT))
import hunt as H  # noqa: E402

sig = lambda x: 1 / (1 + np.exp(-x))
logit = lambda p: np.log(p / (1 - p))
NONSPORT = ["Deadline", "Other yes/no", "Multi-outcome"]
JAN24 = H.day_of("2024-01-01")


def candidates(h, c):
    d = c[c.mtype.isin(NONSPORT) & (c.te >= 1)]
    side = pd.Series(np.where(d.p_yes >= 0.5, "YES", "NO"), index=d.index)
    return H.bets(h, d, side, first=False)          # every market-day, settled as if bought that day


def score(b, beta, kf):
    p = b.p_dec.to_numpy()
    q = sig(logit(np.clip(p, 1e-4, 1 - 1e-4)) / beta)
    hs = np.where((p >= 0.04) & (p <= 0.96), 0.005, 0.0005)
    fee = np.where(b.day.to_numpy() >= H.FEE_START, b.fee_rate.fillna(0).to_numpy(), 0.0) * p * (1 - p)
    pe = p + hs + fee
    f = (q - pe) / (1 - pe)
    s = np.clip(kf * f, 0, 0.99)
    with np.errstate(invalid="ignore", divide="ignore"):
        g = q * np.log1p(s * (1 - pe) / pe) + (1 - q) * np.log1p(-s)
    out = b.assign(q=q, f=f, s=s, g=g, gpd=g / b.te.clip(lower=1).to_numpy())
    return out[(out.f > 0) & np.isfinite(out.gpd)]


def path(h, r):
    e = int(r.fill_day)
    l = max(int(r.close_day) if r.resolved else H.TODAY, e)
    days, px = h.px.get(r.market_id, (np.array([], np.int32), np.array([])))
    idx = np.searchsorted(days, np.arange(e, l + 1), side="right") - 1
    ys = np.where(idx >= 0, px[np.clip(idx, 0, None)] if len(px) else np.nan, np.nan)
    sp = pd.Series(ys if r.side == "YES" else 1.0 - ys).ffill().fillna(r.p).to_numpy()
    v = sp / r.pe
    if r.resolved:
        v[-1] = r.payout / r.pe
    return e, l, v, bool(r.resolved)


def simulate(h, sc, start=100.0, d0=None, d1=H.TODAY):
    """Each fill day: settle, value the book, then fund today's candidates best growth-per-day first."""
    sc = sc.sort_values(["fill_day", "gpd"], ascending=[True, False])
    by_day = {d: g for d, g in sc.groupby("fill_day")}
    t0 = int(d0 if d0 is not None else min(by_day))
    cash, held, done, rows, taken = start, {}, set(), [], []
    for t in range(t0, d1 + 1):
        val = 0.0
        for k in list(held):
            st, (e, l, v, res) = held[k]
            if res and t >= l:
                cash += st * v[-1]; held.pop(k); continue
            val += st * v[min(t - e, len(v) - 1)]
        eq = cash + val
        g = by_day.get(t)
        if g is not None:
            for r in g.itertuples():
                if r.market_id in done or cash < 0.01:
                    continue
                st = min(r.s * eq, cash)
                if st < 0.01:
                    continue
                pth = path(h, r)
                cash -= st
                held[r.market_id] = (st, pth)
                done.add(r.market_id)
                taken.append(r.Index)
                val += st * pth[2][0]
        rows.append((t, cash + val))
    return pd.DataFrame(rows, columns=["day", "equity"]), sc.loc[taken]


def summary(lab, h, sc):
    out = []
    for d0 in (None, JAN24, H.SPLIT):
        x = sc if d0 is None else sc[sc.fill_day >= d0]
        a, tk = simulate(h, x, d0=d0)
        out.append((H.money(a), tk))
    (m0, tk0), (m1, _), (m2, tk2) = out
    l, u = H.ci(tk0)
    dev, ta = tk0[tk0.day < H.SPLIT], tk0[tk0.day >= H.SPLIT]
    print(f"  {lab:<34} $100 -> whole ${m0['end']} (worst {m0['dd']*100:.0f}%)  from Jan 2024 ${m1['end']} ({m1['dd']*100:.0f}%)"
          f"  from Aug 2025 ${m2['end']} ({m2['dd']*100:.0f}%)   bets {len(tk0)}: {tk0.pnl.mean()*100:+.2f}c [{l*100:+.2f},{u*100:+.2f}]"
          f"  dev {dev.pnl.mean()*100:+.2f}c ({len(dev)})  test {ta.pnl.mean()*100:+.2f}c ({len(ta)})  median days left {tk0.te.median():.0f}"
          f"  median price {tk0.p_dec.median()*100:.1f}c", flush=True)
    return tk0


if __name__ == "__main__":
    h = H.Hist(max_rank=300)
    c = pd.read_parquet(HUNT / "cands300.parquet")
    allb = candidates(h, c)
    print(f"candidate market-days {len(allb):,}", flush=True)
    print("THE RULE (addendum 1): beta 0.88, a quarter of Kelly")
    sc = score(allb, 0.88, 0.25)
    tk = summary("Kelly rule", h, sc)
    tk.to_parquet(HERE / "kelly_bets.parquet")
    print("\n  its bets by price of the side bought:")
    for a, z in ((0.5, 0.7), (0.7, 0.85), (0.85, 0.95), (0.95, 0.98), (0.98, 0.999)):
        g = tk[(tk.p_dec >= a) & (tk.p_dec < z)]
        if len(g) >= 5:
            l, u = H.ci(g)
            print(f"    {a*100:.0f}-{z*100:.0f}c  {len(g):5d} bets  {g.pnl.mean()*100:+6.2f}c [{l*100:+.2f},{u*100:+.2f}]  stake {g.s.mean()*100:.1f}%  days left {g.te.median():.0f}")
    print("  by days left:")
    for a, z in ((1, 3), (4, 7), (8, 30), (31, 999)):
        g = tk[(tk.te >= a) & (tk.te <= z)]
        if len(g) >= 5:
            l, u = H.ci(g)
            print(f"    {a}-{z} days  {len(g):5d} bets  {g.pnl.mean()*100:+6.2f}c [{l*100:+.2f},{u*100:+.2f}]")
    print("  by type:")
    for t, g in tk.groupby("mtype"):
        l, u = H.ci(g)
        print(f"    {t:<14} {len(g):5d} bets  {g.pnl.mean()*100:+6.2f}c [{l*100:+.2f},{u*100:+.2f}]")
    print("\nROBUSTNESS (reported, not chosen from): beta and Kelly share")
    for beta, kf in ((0.815, 0.25), (0.95, 0.25), (0.88, 0.125), (0.88, 0.5)):  # beta 1 leaves no bet with f > 0
        summary(f"beta {beta}, {kf} Kelly", h, score(allb, beta, kf))
