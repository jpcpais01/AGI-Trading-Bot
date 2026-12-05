"""The $100 account of sleeve.py, plus recycling (E28): when a main bet lacks cash after the sleeve is sold, also sell
main bets already priced at `recycle_at` or more (highest first, at `sale_cost` under the mark)."""
from collections import defaultdict

import numpy as np
import pandas as pd

import hunt as H
import sleeve as Sv


def account(h, main, sleeve=None, sleeve_st=0.10, sale_cost=0.002, start=100.0, d0=None, recycle_at=None):
    main = main.sort_values(["fill_day", "market_id"]).reset_index(drop=True)
    sleeve = (sleeve if sleeve is not None else main.iloc[:0]).sort_values(["fill_day", "market_id"]).reset_index(drop=True)
    P = Sv.paths(h, main) + Sv.paths(h, sleeve)
    nm = len(main)
    st = np.concatenate([main.st.to_numpy(), np.full(len(sleeve), sleeve_st)])
    by_day = defaultdict(list)
    for i, p in enumerate(P):
        by_day[p[0]].append(i)
    cash, opened, rows = start, {}, []
    stats = dict(short=0, short_after=0, recycled=0, main_bets=0)
    for t in range(d0 if d0 is not None else min(by_day), H.TODAY + 1):
        for i in list(opened):
            e, l, v, res, sp, pe = P[i]
            if res and t >= l:
                cash += opened.pop(i) * v[-1]
        val = sum(opened[i] * P[i][2][min(t - P[i][0], len(P[i][2]) - 1)] for i in opened)
        eq = cash + val
        todays = by_day.get(t, [])
        for i in [j for j in todays if j < nm] + [j for j in todays if j >= nm]:
            want = st[i] * eq
            if i < nm:
                stats["main_bets"] += 1
                if cash < want:
                    stats["short"] += 1
                    mark = lambda j: P[j][4][min(t - P[j][0], len(P[j][4]) - 1)]
                    pools = [sorted((j for j in opened if j >= nm), key=lambda j: -mark(j))]
                    if recycle_at is not None:
                        pools.append(sorted((j for j in opened if j < nm and mark(j) >= recycle_at and t < P[j][1]), key=lambda j: -mark(j)))
                    for k_, pool in enumerate(pools):
                        for j in pool:
                            if cash >= want:
                                break
                            e, l, v, res, sp, pe = P[j]
                            k = min(t - e, len(v) - 1)
                            cash += opened.pop(j) * max(sp[k] - sale_cost, 0) / pe
                            stats["recycled"] += k_ == 1
                    if cash < want - 0.01:
                        stats["short_after"] += 1
            s_ = min(want, cash)
            if s_ < 0.01:
                continue
            cash -= s_
            opened[i] = s_
        val = sum(opened[i] * P[i][2][min(t - P[i][0], len(P[i][2]) - 1)] for i in opened)
        rows.append((t, cash + val))
    a = pd.DataFrame(rows, columns=["day", "equity"])
    a.attrs.update(stats)
    return a
