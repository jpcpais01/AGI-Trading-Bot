"""A $100 account with a cash sleeve (the other hunt thread's idea, PR 64): the main bets as usual; idle cash goes into
sleeve bets (97-99.9c favourites, 8-30 days left, non-sports, top 300, 10% a bet, from spare cash only); when a main
bet lacks cash, sleeve positions are sold at their mark less `sale_cost` (highest-priced first)."""
from collections import defaultdict

import numpy as np
import pandas as pd

import hunt as H


def paths(h, b):
    out = []
    for r in b.itertuples():
        e = int(r.fill_day)
        l = max(int(r.close_day) if r.resolved else H.TODAY, e)
        days, px = h.px.get(r.market_id, (np.array([], np.int32), np.array([])))
        idx = np.searchsorted(days, np.arange(e, l + 1), side="right") - 1
        ys = np.where(idx >= 0, px[np.clip(idx, 0, None)] if len(px) else np.nan, np.nan)
        sp = pd.Series(ys if r.side == "YES" else 1.0 - ys).ffill().fillna(r.p).to_numpy()
        v = sp / r.pe
        if r.resolved:
            v[-1] = r.payout / r.pe
        out.append((e, l, v, bool(r.resolved), sp, r.pe))
    return out


def account(h, main: pd.DataFrame, sleeve: pd.DataFrame | None = None, sleeve_st: float = 0.10, sale_cost: float = 0.002,
            start: float = 100.0, d0: int | None = None) -> pd.DataFrame:
    main = main.sort_values(["fill_day", "market_id"]).reset_index(drop=True)
    sleeve = (sleeve if sleeve is not None else main.iloc[:0]).sort_values(["fill_day", "market_id"]).reset_index(drop=True)
    P = paths(h, main) + paths(h, sleeve)
    nm = len(main)
    st = np.concatenate([main.st.to_numpy(), np.full(len(sleeve), sleeve_st)])
    by_day = defaultdict(list)
    for i, p in enumerate(P):
        by_day[p[0]].append(i)
    if not by_day:
        return pd.DataFrame({"day": [], "equity": []})
    cash, opened, rows, sales = start, {}, [], 0
    for t in range(d0 if d0 is not None else min(by_day), H.TODAY + 1):
        val = 0.0
        for i in list(opened):
            e, l, v, res, sp, pe = P[i]
            if res and t >= l:
                cash += opened.pop(i) * v[-1]
                continue
            val += opened[i] * v[min(t - e, len(v) - 1)]
        eq = cash + val
        todays = by_day.get(t, [])
        for i in [j for j in todays if j < nm] + [j for j in todays if j >= nm]:   # main bets first
            want = st[i] * eq
            if i < nm and cash < want:
                held = sorted((j for j in opened if j >= nm), key=lambda j: -P[j][4][min(t - P[j][0], len(P[j][4]) - 1)])
                for j in held:
                    if cash >= want:
                        break
                    e, l, v, res, sp, pe = P[j]
                    k = min(t - e, len(v) - 1)
                    cash += opened.pop(j) * max(sp[k] - sale_cost, 0) / pe
                    sales += 1
            s_ = min(want, cash)
            if s_ < 0.01:
                continue
            cash -= s_
            opened[i] = s_
        val = sum(opened[i] * P[i][2][min(t - P[i][0], len(P[i][2]) - 1)] for i in opened)
        rows.append((t, cash + val))
    a = pd.DataFrame(rows, columns=["day", "equity"])
    a.attrs["sales"] = sales
    return a
