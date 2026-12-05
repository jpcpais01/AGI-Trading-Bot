"""E32: one event's cap, written down first: the crowd rule's and "which one?" open stakes (at cost) in any one event
are capped at 15% of the account (a 5%/10% bet is trimmed or skipped to fit). Adopt only if the worst drop improves
in both halves (before / from Aug 2025) and the money does not fall in either. Recycling at 99c, sleeve as
recommended."""
import sys
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
import sleeve as Sv
HERE = Path(__file__).resolve().parent


def account(h, main, sleeve=None, sleeve_st=0.10, sale_cost=0.002, start=100.0, d0=None, recycle_at=None, event_cap=None):
    main = main.sort_values(["fill_day", "market_id"]).reset_index(drop=True)
    sleeve = (sleeve if sleeve is not None else main.iloc[:0]).sort_values(["fill_day", "market_id"]).reset_index(drop=True)
    P = Sv.paths(h, main) + Sv.paths(h, sleeve)
    nm = len(main)
    evs = list(main.event_id.fillna(main.market_id).astype(str))
    st = np.concatenate([main.st.to_numpy(), np.full(len(sleeve), sleeve_st)])
    by_day = defaultdict(list)
    for i, p in enumerate(P):
        by_day[p[0]].append(i)
    cash, opened, rows = start, {}, []
    stats = dict(short=0, short_after=0, recycled=0, main_bets=0, capped=0)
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
            if event_cap is not None and i < nm:
                used = sum(opened[j] for j in opened if j < nm and evs[j] == evs[i])
                want = min(want, event_cap * eq - used)
                if want < 0.01:
                    stats["capped"] += 1
                    continue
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


h = H.Hist(max_rank=300)
V = pd.read_pickle(HERE / "e15_variants.pkl")
full = V["rule + crypto + multi"]
RM = full[full.eng != "crypto model"].reset_index(drop=True).copy()
c = pd.read_parquet(HERE / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
S = ~c.mtype.isin(["Match winner", "Spread & total"]) & (c.te >= 8) & (c.te <= 30) & (c.pf >= .97) & (c.pf < .999)
sl = H.bets(h, c[S], c.fav[S], )
sl = sl[~sl.market_id.isin(set(RM.market_id))].reset_index(drop=True)
ev = RM.event_id.fillna(RM.market_id)
print(f"main bets {len(RM)} in {ev.nunique()} events; events with 2+ bets: {int((ev.value_counts() >= 2).sum())}, 3+: {int((ev.value_counts() >= 3).sum())}")
for cap in (None, 0.15, 0.10):
    dev = account(h, RM[RM.day < H.SPLIT], sl[sl.day < H.SPLIT], recycle_at=0.99, event_cap=cap)
    md = H.money(dev[dev.day < H.SPLIT])
    mt = H.money(account(h, RM[RM.day >= H.SPLIT], sl[sl.day >= H.SPLIT], d0=H.SPLIT, recycle_at=0.99, event_cap=cap))
    a = account(h, RM, sl, recycle_at=0.99, event_cap=cap)
    mw = H.money(a)
    lab = "no cap" if cap is None else f"event cap {cap*100:.0f}%"
    print(f"{lab:<14} before Aug 2025 ${md['end']} ({100*md['dd']:.0f}%) | from Aug 2025 ${mt['end']} ({100*mt['dd']:.0f}%) | whole ${mw['end']} ({100*mw['dd']:.0f}%)  [bets capped out: {a.attrs['capped']}]", flush=True)
