"""João, 2026-12-08 20:26 UTC: "sell automatically when it gets to 98c always ... it frees money for other bets".
Written before any run. On The House's engine (PR 86, experiments/the_house/house.py), the same bets, five ways:
  hold      : never sell early (no recycling)
  rec99     : sell own 99c+ positions only when a new bet lacks cash (PR 86's rule, the published $614)
  rec98     : the same at 98c+
  always98  : sell every position the first day it marks 98c+ (João), whatever the cash
  always99  : the same at 99c+
Sales at the mark less 0.2c (PR 86's cost). Always-sell touches only positions bought below the line.
Two bet lists: (A) The House B as published (tiers 1-2 + the 97-99.9c sleeve); (B) live-like: tiers 1-2 only, bought
at 80-95c, no sleeve (the live council buys 75-95c and has no sleeve). Report: $ from $100, worst drop, and the two
halves (before Aug 2025; a fresh $100 from Aug 2025). João's rule wins if it beats rec98 in both halves.
Usage (13 s; pip install duckdb pyarrow): python -I sell98.py HUNTDIR HOUSEDIR, the two input folders of house.py
(/mnt/project-files/the-house/inputs/hunt and .../house). Output: results/sell98.txt. Verdict: always98 lost to rec98
in both halves on both lists; João picked "Sell 98c+ only to fund a new bet" (poly/config.py RECYCLE_AT)."""
import sys, time
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import house as HS  # noqa: E402
H, Sv = HS.H, HS.Sv


def account(h, b, k=1.0, sale_cost=0.002, d0=None, recycle_at=0.99, always_at=None, until=None):
    """HS.account plus `always_at`: sell a main position the first day it marks at or over the line (bought under it)."""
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
        if always_at is not None:
            for j in list(opened):
                if main[j] and entry[j] < always_at and t > P[j][0] and t < P[j][1] and mark(j, t) >= always_at:
                    cash += opened.pop(j) * max(mark(j, t) - sale_cost, 0) / P[j][5]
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
                    cash += opened.pop(j) * max(mark(j, t) - sale_cost, 0) / P[j][5]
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


def line(lab, w, pre, post):
    m, a, z = H.money(w), H.money(pre), H.money(post)
    live = w[w.day <= H.LAST]
    inv = float((live.invested / live.equity).mean())
    return (f"{lab:10s} ${m['end']:7.1f} ({m['dd'] * 100:+4.0f}%) | before Aug 2025 ${a['end']:6.1f} ({a['dd'] * 100:+4.0f}%)"
            f" | from Aug 2025 ${z['end']:6.1f} ({z['dd'] * 100:+4.0f}%) | invested {inv * 100:3.0f}%"
            f" | early sales {w.attrs['early']:4d}, recycled {w.attrs['recycled']:4d}, short after {w.attrs['short_after']:4d}")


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
    T1 = HS.t1(h, HOUSE, "t1_8_30")
    B = HS.house(T1, T2, T3, WX)
    D0 = int(B.fill_day.min())
    live = B[(B.tier < 3) & (B.p >= 0.80) & (B.p < 0.95)].reset_index(drop=True)
    print(f"loaded in {time.time() - t0:.0f}s; B {len(B)} bets ({int((B.tier < 3).sum())} main); live-like {len(live)}",
          flush=True)
    V = {"hold": dict(recycle_at=None), "rec99": dict(recycle_at=0.99), "rec98": dict(recycle_at=0.98),
         "always98": dict(recycle_at=0.99, always_at=0.98), "always99": dict(recycle_at=0.99, always_at=0.99)}
    for name, b in (("(A) The House B as published", B), ("(B) live-like: 80-95c main bets, no sleeve", live)):
        print(f"\n== {name}")
        for lab, kw in V.items():
            print(line(lab, *halves(h, b, D0, **kw)), flush=True)
    print(f"\ndone in {time.time() - t0:.0f}s")
