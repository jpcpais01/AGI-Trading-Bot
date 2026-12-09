"""João, 2026-12-08 23:29 UTC: "imagine we ... think that yes is like 90% and we buy it at 80, and ... 1 or 2 days
after it actually gets to 90% ... Basically now the edge disappeared. Do we keep it or do we sell when it equalizes?
Or do we only sell if it actually even passes a little bit?"
Written before the run. The council's own numbers can't be replayed (an AI has read how these markets ended), so "our
number" is the buy price + E points (E = 3, 5, 8, 10, 15; at the live 4-point bar the blend sits ~4-8 points over the
price at a buy). The bets of sell98.py: (B) live-like, the 80-95c main bets; (A) The House B. Two looks:
  1. per bet (resolved bets only): the first day after the buy that the price reached buy + E, that price against what
     holding to the end paid, in cents per share, with a 95% interval resampled by event, and the days left;
  2. the account: rec98 (the live rule: hold, sell 98c+ only to fund a bet) against rec98 + selling on the first day
     the mark reaches buy + E, at the mark less half a spread (0.5c; 0.2c from 96c).
Selling at our number wins if it ends above rec98 in both halves (before / from Aug 2025) on the live-like list.
Usage: python -I edge_gone.py HUNTDIR HOUSEDIR (as sell98.py). Output: results/edge_gone.txt.
"""
import sys, time
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sell98 as S98  # noqa: E402
HS, H, Sv = S98.HS, S98.H, S98.Sv
ES = (3, 5, 8, 10, 15)


def cost(m):
    return 0.002 if m >= 0.96 else 0.005


def account(h, b, k=1.0, d0=None, recycle_at=0.98, target=None, until=None):
    """S98.account with `target`: sell a main position the first day its mark reaches its buy price + target."""
    b = b.sort_values(["fill_day", "market_id"]).reset_index(drop=True)
    P = Sv.paths(h, b)
    main = (b.tier < 3).to_numpy()
    st = b.st.to_numpy() * k
    key = b.end_day.to_numpy()
    mid = b.market_id.astype(str).to_numpy()
    entry = b.p.to_numpy()
    by_day = defaultdict(list)
    for i, p in enumerate(P):
        by_day[p[0]].append(i)
    cash, opened, rows = 100.0, {}, []
    stats = dict(sales=0, recycled=0, early=0, short_after=0)
    mark = lambda j, t: P[j][4][min(t - P[j][0], len(P[j][4]) - 1)]
    for t in range(d0 if d0 is not None else min(by_day), H.TODAY + 1):
        for i in list(opened):
            e, l, v, res, sp, pe = P[i]
            if res and t >= l:
                cash += opened.pop(i) * v[-1]
        if target is not None:
            for j in list(opened):
                if main[j] and t > P[j][0] and t < P[j][1] and mark(j, t) >= entry[j] + target / 100 - 1e-9:
                    m = mark(j, t)
                    cash += opened.pop(j) * max(m - cost(m), 0) / P[j][5]
                    stats["early"] += 1
        val = sum(opened[i] * P[i][2][min(t - P[i][0], len(P[i][2]) - 1)] for i in opened)
        eq = cash + val
        for i in sorted(by_day.get(t, []), key=lambda j: (not main[j], key[j], mid[j])):
            want = st[i] * eq
            if main[i] and cash < want:
                pool = [j for j in opened if not main[j]]
                if recycle_at is not None:
                    pool += [j for j in opened if main[j] and mark(j, t) >= recycle_at and t < P[j][1]]
                for j in sorted(pool, key=lambda j: -mark(j, t)):
                    if cash >= want:
                        break
                    m = mark(j, t)
                    cash += opened.pop(j) * max(m - cost(m), 0) / P[j][5]
                    stats["sales"] += 1
                    stats["recycled"] += bool(main[j])
                if cash < want - 0.01:
                    stats["short_after"] += 1
            s_ = min(want, cash)
            if s_ < 0.01:
                continue
            cash -= s_
            opened[i] = s_
        val = sum(opened[i] * P[i][2][min(t - P[i][0], len(P[i][2]) - 1)] for i in opened)
        rows.append((t, cash + val, val))
        if until is not None and t >= until:
            break
    a = pd.DataFrame(rows, columns=["day", "equity", "invested"])
    a.attrs.update(stats)
    return a


def halves(h, b, d0, **kw):
    w = account(h, b, d0=d0, **kw)
    pre = account(h, b[b.day < H.SPLIT], d0=d0, until=H.SPLIT - 1, **kw)
    post = account(h, b[b.day >= H.SPLIT], d0=H.SPLIT, **kw)
    return w, pre[pre.day < H.SPLIT], post


def per_bet(h, b, e):
    P = Sv.paths(h, b)
    rows = []
    for r, p in zip(b.itertuples(), P):
        _, _, _, res, sp, _ = p
        if not res:
            continue
        for k in range(1, len(sp) - 1):
            if sp[k] >= r.p + e / 100 - 1e-9:
                rows.append((sp[k], float(r.payout), len(sp) - 1 - k, r.event_id if pd.notna(r.event_id) else r.market_id,
                             r.day))
                break
    return pd.DataFrame(rows, columns=["px", "paid", "left", "event", "day"])


def interval(d, n=1000, seed=1):
    g = d.assign(x=d.paid - d.px).groupby("event").x.agg(["sum", "size"])
    s, k = g["sum"].to_numpy(), g["size"].to_numpy()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), (n, len(s)))
    v = s[idx].sum(1) / k[idx].sum(1)
    return np.percentile(v, 2.5) * 100, np.percentile(v, 97.5) * 100


if __name__ == "__main__":
    t0 = time.time()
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
    print(f"loaded in {time.time() - t0:.0f}s; live-like {len(live)} bets, The House B {len(B)}", flush=True)
    for name, b in (("(B) live-like: 80-95c main bets", live), ("(A) The House B main bets", B[B.tier < 3])):
        print(f"\n== per bet, {name}: the first day the price reached buy + E; holding paid vs that price")
        for e in ES:
            d = per_bet(h, b, e)
            if not len(d):
                continue
            lo, hi = interval(d)
            x = (d.paid - d.px).mean() * 100
            pre, post = d[d.day < H.SPLIT], d[d.day >= H.SPLIT]
            print(f"E {e:2d}: {len(d):4d} bets reached it ({len(d) / len(b) * 100:3.0f}%), price then {d.px.mean() * 100:5.1f}c,"
                  f" won {d.paid.mean() * 100:5.1f}% | holding paid {x:+5.2f}c a share (95% {lo:+.2f} to {hi:+.2f})"
                  f" | before Aug 2025 {(pre.paid - pre.px).mean() * 100:+5.2f}c ({len(pre)}), after"
                  f" {(post.paid - post.px).mean() * 100:+5.2f}c ({len(post)}) | {d.left.median():.0f} days left (median)",
                  flush=True)
    for name, b in (("(B) live-like: 80-95c main bets", live), ("(A) The House B as published", B)):
        print(f"\n== the account, {name}")
        print(S98.line("rec98", *halves(h, b, D0)), flush=True)
        for e in ES:
            print(S98.line(f"+sell@+{e}", *halves(h, b, D0, target=e)), flush=True)
    print(f"\ndone in {time.time() - t0:.0f}s")
