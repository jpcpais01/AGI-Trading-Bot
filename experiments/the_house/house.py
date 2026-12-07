"""The House (PREREGISTRATION.md): our best finds as one strategy. The baseline B (every tier 8-30 days before the
end) against H (1-30 days: the final week too): the engine check, the rebuild from the old stack to B, the bar's
parts 1 and 2, and the checks reported beside them. Part 3 (luck) is luck.py, part 4 (fresh markets) fresh.py.
Usage: python -I house.py HUNTDIR HOUSEDIR
  HUNTDIR: PR 66's inputs (cands300.parquet, e15_variants.pkl); HOUSEDIR: t1_bets.py's output. Writes the two
  strategies' bets, their curves and k* there (house_bets.parquet, house_curves.parquet, house_meta.json)."""
import importlib.util, json, re, sys, time
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "crowd_rule_plus"))
import hunt as H  # noqa: E402
import sleeve as Sv  # noqa: E402
_spec = importlib.util.spec_from_file_location("pconf", HERE.parents[1] / "poly" / "config.py")
PC = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(PC)

COLS = ["market_id", "side", "day", "fill_day", "p", "pe", "payout", "resolved", "close_day", "pnl", "lost", "hold",
        "mtype", "area", "event_id", "p_dec", "end_day", "te"]
GRID = (1.0, 0.9, 0.8, 0.7, 0.6, 0.5)
WX, HEALTH = re.compile(PC.WEATHER, re.I), re.compile(PC.HEALTH, re.I)


def weather_ids(lab):
    """Rule 1: the question or the event's title has a WEATHER word, or the area label is Weather and the question
    is not a disease count."""
    q, t = lab.question.fillna("").astype(str), lab.event_title.fillna("").astype(str)
    words = np.array([bool(WX.search(a) or WX.search(b)) for a, b in zip(q, t)])
    area = (lab.area == "Weather").to_numpy() & ~np.array([bool(HEALTH.search(a)) for a in q])
    return set(lab.index[words | area])


def t1(h, house, name):
    """The crowd rule's own bets (t1_bets.py), in the hunt engine's columns."""
    ob = pd.read_parquet(house / f"{name}.parquet")
    return pd.DataFrame({"market_id": ob.market_id, "side": ob.side, "day": ob.decide_day.astype(int),
                         "fill_day": ob.day.astype(int), "p": ob.p, "pe": ob.pe, "payout": ob.payout,
                         "resolved": ob.resolved.astype(bool), "close_day": ob.close_day, "pnl": ob.pnl,
                         "lost": ob.resolved.astype(bool) & (ob.payout <= 0.001), "hold": ob.hold_days,
                         "mtype": ob.mtype, "area": ob.area, "event_id": ob.market_id.map(h.lab.event_id),
                         "p_dec": ob.p_dec, "end_day": ob.end_day, "te": ob.te})


def house(t1b, t2b, t3b, skip=frozenset()):
    """Rules 2-4: once per market, on the first day any tier qualifies it (T1 before T2 before T3 on a tie)."""
    u = pd.concat([t1b[COLS].assign(tier=1), t2b[COLS].assign(tier=2), t3b[COLS].assign(tier=3)], ignore_index=True)
    u = u[~u.market_id.isin(skip)]
    u = u.sort_values(["day", "tier", "market_id"]).groupby("market_id", sort=False).head(1).reset_index(drop=True)
    u["st"] = np.where(u.tier == 3, 0.10, np.where(u.side == "YES", 0.10, 0.05))
    return u


def account(h, b, k=1.0, sale_cost=0.002, d0=None, order="soon", recycle_at=0.99, cost_mult=1.0, until=None):
    """PR 70 E34's $100 account (one pool) on one bet list: tiers 1-2 are main bets (stake st x k of NAV), tier 3
    the sleeve (st x k, spare cash only). A main bet short of cash sells the sleeve and our own 99c+ positions,
    highest mark first, sale_cost under the mark. order: 'soon' (rule 5) or 'id' (the old order, by market id)."""
    b = b.sort_values(["fill_day", "market_id"]).reset_index(drop=True)
    if cost_mult != 1.0:
        b = b.assign(pe=b.p + cost_mult * (b.pe - b.p))
    P = Sv.paths(h, b)
    main = (b.tier < 3).to_numpy()
    st = b.st.to_numpy() * k
    key = b.end_day.to_numpy() if order == "soon" else np.zeros(len(b))
    mid = b.market_id.astype(str).to_numpy()
    by_day = defaultdict(list)
    for i, p in enumerate(P):
        by_day[p[0]].append(i)
    cash, opened, rows = 100.0, {}, []
    stats = dict(sales=0, recycled=0, short_after=0)
    mark = lambda j, t: P[j][4][min(t - P[j][0], len(P[j][4]) - 1)]
    for t in range(d0 if d0 is not None else min(by_day), H.TODAY + 1):
        for i in list(opened):
            e, l, v, res, sp, pe = P[i]
            if res and t >= l:
                cash += opened.pop(i) * v[-1]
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
                    e, l, v, res, sp, pe = P[j]
                    cash += opened.pop(j) * max(mark(j, t) - sale_cost, 0) / pe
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


def halves(h, b, **kw):
    """Whole, before Aug 2025 (bets decided before it, marked to it), from Aug 2025 (a fresh $100 then)."""
    d0 = kw.pop("d0", None)
    w = account(h, b, d0=d0, **kw)
    pre = account(h, b[b.day < H.SPLIT], d0=d0, until=H.SPLIT - 1, **kw)
    post = account(h, b[b.day >= H.SPLIT], d0=H.SPLIT, **kw)
    return w, pre[pre.day < H.SPLIT], post


def stats(a):
    m = H.money(a)
    r = a.equity.pct_change().dropna()
    live = a[a.day <= H.LAST]
    return dict(end=m["end"], dd=m["dd"], sharpe=float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else np.nan,
                per_dd=(m["end"] - 100) / (100 * abs(m["dd"])) if m["dd"] else np.nan,
                invested=float((live.invested / live.equity).mean()))


def fmt(lab, w, pre, post, width=44):
    s = stats(w)
    p0, p1 = H.money(pre), H.money(post)
    return (f"{lab:<{width}s} whole ${s['end']:7.1f} ({100 * s['dd']:4.0f}%) | before Aug 2025 ${p0['end']:6.1f} "
            f"({100 * p0['dd']:3.0f}%) | from Aug 2025 ${p1['end']:6.1f} ({100 * p1['dd']:3.0f}%) | Sharpe {s['sharpe']:.2f}"
            f" | gain per point of drop {s['per_dd']:.1f} | invested {100 * s['invested']:.0f}%")


def per_bet(lab, b, width=34):
    if len(b) == 0:
        return f"  {lab:<{width}s}    0 bets"
    lo, hi = H.ci(b)
    pre, post = b[b.day < H.SPLIT], b[b.day >= H.SPLIT]
    f = lambda x: f"{100 * x.pnl.mean():+5.1f}c ({len(x)})" if len(x) else "   -     "
    return (f"  {lab:<{width}s} {len(b):4d} bets {100 * b.pnl.mean():+5.1f}c [{100 * lo:+5.1f},{100 * hi:+5.1f}]"
            f" lost {int(b.lost.sum()):3d} (prices said {float((1 - b.p_dec).sum()):5.1f}) held {b.hold.mean():4.1f}d"
            f" | before Aug 2025 {f(pre)} | from Aug 2025 {f(post)}")


if __name__ == "__main__":
    t00 = time.time()
    HUNT, HOUSE = Path(sys.argv[1]), Path(sys.argv[2])
    h = H.Hist(max_rank=300)
    WXIDS = weather_ids(h.lab)
    c = pd.read_parquet(HUNT / "cands300.parquet")
    c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
    nonsport = ~c.mtype.isin(["Match winner", "Spread & total"])
    win = lambda lo: (c.te >= lo) & (c.te <= 30)
    hb = lambda m: H.bets(h, c[m], c.fav[m])[COLS]
    T2 = {lo: hb((c.mtype == "Multi-outcome") & (c.rk <= 100) & win(lo) & (c.pf >= .90) & (c.pf < .97)) for lo in (8, 1)}
    T3 = {lo: hb(nonsport & win(lo) & (c.pf >= .97) & (c.pf < .999)) for lo in (8, 1)}
    T1 = {8: t1(h, HOUSE, "t1_8_30"), 1: t1(h, HOUSE, "t1_1_30")}
    T1t = {8: t1(h, HOUSE, "t1_tails_8_30"), 1: t1(h, HOUSE, "t1_tails_1_30")}
    print(f"weather markets in the labels: {len(WXIDS)}", flush=True)

    print("\n== 1. Engine check: the old stack from its saved bets (PR 70 E34, one pool: $591.7 (-18%), "
          "before $278.5, from Aug $210.8)")
    V = pd.read_pickle(HUNT / "e15_variants.pkl")
    RM = V["rule + crypto + multi"]; RM = RM[RM.eng != "crypto model"].reset_index(drop=True)
    S = nonsport & win(8) & (c.pf >= .97) & (c.pf < .999)
    sl0 = H.bets(h, c[S], c.fav[S]); sl0 = sl0[~sl0.market_id.isin(set(RM.market_id))]
    old = pd.concat([RM.assign(tier=1), sl0.assign(tier=3, st=0.10)], ignore_index=True)
    old["end_day"] = old.market_id.map(h.lab.end_day)
    print(fmt("old stack, this account", *halves(h, old, order="id")), flush=True)

    print("\n== 2. From the old stack to B, one rule at a time (none chosen by its result)")
    s1m = pd.concat([T1[8][COLS].assign(tier=1), T2[8].assign(tier=2)], ignore_index=True)
    s1m["st"] = np.where(s1m.side == "YES", 0.10, 0.05)
    s1s = T3[8][~T3[8].market_id.isin(set(s1m.market_id))].assign(tier=3, st=0.10)
    print(fmt("plain T2 (no crypto-model filter)", *halves(h, pd.concat([s1m, s1s], ignore_index=True), order="id")), flush=True)
    s2 = house(T1[8], T2[8], T3[8])
    print(fmt("+ once per market, no look-ahead", *halves(h, s2, order="id")), flush=True)
    s3 = house(T1[8], T2[8], T3[8], WXIDS)
    print(fmt("+ no weather", *halves(h, s3, order="id")), flush=True)
    B = house(T1[8], T2[8], T3[8], WXIDS)
    print(fmt("+ soonest-ending first = B", *halves(h, B)), flush=True)
    print(f"  weather bets dropped: {len(s2) - len(s3)}", flush=True)

    Hh = house(T1[1], T2[1], T3[1], WXIDS)
    assert set(map(tuple, B[["market_id", "day", "side"]].values)) == set(map(tuple, Hh[Hh.te >= 8][["market_id", "day", "side"]].values)), \
        "H's bets 8+ days out should be exactly B's"
    D0 = int(min(B.fill_day.min(), Hh.fill_day.min()))
    print("\n== 3. B and H as written (every stake x1)")
    rB = halves(h, B, d0=D0); rH = halves(h, Hh, d0=D0)
    print(fmt("B (8-30 days)", *rB)); print(fmt("H (1-30 days)", *rH), flush=True)
    for lab, b, r in (("B", B, rB), ("H", Hh, rH)):
        months = (H.LAST - D0) / 30.44
        print(f"  {lab}: {len(b)} bets, {len(b) / months:.1f} a month, held {b.hold.mean():.1f} days on average; "
              f"sales {r[0].attrs['sales']} (of them our own 99c+ winners {r[0].attrs['recycled']}), "
              f"main bets still short of cash after selling {r[0].attrs['short_after']}", flush=True)

    print("\n== 4. Bar part 1: more money at the same risk, in both halves")
    ddB = round(100 * H.money(rB[0])["dd"])
    kstar = None
    for k in GRID:
        a = account(h, Hh, k=k, d0=D0)
        m = H.money(a)
        ok = round(100 * m["dd"]) >= ddB
        print(f"  H, stakes x{k:.1f}: whole ${m['end']:7.1f} (worst drop {100 * m['dd']:.1f}%)  {'<= B' if ok else 'deeper than B'}"
              f" ({ddB}%)", flush=True)
        if ok and kstar is None:
            kstar = k
    if kstar is None:
        print("  no k on the grid matches B's worst drop: part 1 FAILS", flush=True)
        rK = rH
    else:
        rK = halves(h, Hh, k=kstar, d0=D0)
        p0B, p1B, p0K, p1K = H.money(rB[1]), H.money(rB[2]), H.money(rK[1]), H.money(rK[2])
        print(fmt(f"H at k* = {kstar:.1f}", *rK))
        ok1 = p0K["end"] > p0B["end"] and p1K["end"] > p1B["end"]
        print(f"  before Aug 2025 ${p0K['end']} vs B ${p0B['end']}; from Aug 2025 ${p1K['end']} vs B ${p1B['end']}: "
              f"part 1 {'PASSES' if ok1 else 'FAILS'}", flush=True)
        print(f"  B scaled the same (x{kstar:.1f}), for reference:")
        print(fmt(f"B at x{kstar:.1f}", *halves(h, B, k=kstar, d0=D0)), flush=True)

    print("\n== 5. Bar part 2: H's final-week bets (1-7 days before the end) on their own, per $1 after costs")
    fw = Hh[Hh.te <= 7]
    print(per_bet("final week, all tiers", fw))
    pre, post = fw[fw.day < H.SPLIT], fw[fw.day >= H.SPLIT]
    print(f"  part 2 {'PASSES' if pre.pnl.mean() > 0 and post.pnl.mean() > 0 else 'FAILS'}", flush=True)
    for t_ in (1, 2, 3):
        print(per_bet(f"final week, T{t_}", fw[fw.tier == t_]))
    print("  for comparison, the same strategy's bets 8-30 days out:")
    for t_ in (1, 2, 3):
        print(per_bet(f"8-30 days, T{t_}", B[B.tier == t_]))
    for lo_, hi_ in ((1, 3), (4, 7), (8, 14), (15, 30)):
        print(per_bet(f"H, {lo_}-{hi_} days left", Hh[(Hh.te >= lo_) & (Hh.te <= hi_)]))
    for lo_, hi_ in ((.80, .90), (.90, .95), (.95, .97), (.97, .999)):
        x = fw[(fw.p_dec >= lo_) & (fw.p_dec < hi_)]
        print(per_bet(f"final week, favourite {100 * lo_:.0f}-{100 * hi_:.0f}c", x))
    sys.stdout.flush()

    k_ = kstar or 1.0
    print(f"\n== 6. Reported: costs doubled (spread, fee; sales 0.4c under the mark), H at x{k_:.1f} vs B")
    print(fmt("B, costs x2", *halves(h, B, d0=D0, cost_mult=2.0, sale_cost=0.004)))
    print(fmt(f"H x{k_:.1f}, costs x2", *halves(h, Hh, k=k_, d0=D0, cost_mult=2.0, sale_cost=0.004)), flush=True)

    print(f"\n== 7. Reported: each year's entries alone ($100 on 1 January, marked to Dec 4 2026), B / H at x{k_:.1f}")
    yr = lambda b: pd.to_datetime(b.day * 86400, unit="s").dt.year
    for y in sorted(set(yr(Hh))):
        d0 = H.day_of(f"{y}-01-01")
        mb = H.money(account(h, B[yr(B) == y], d0=d0)); mh = H.money(account(h, Hh[yr(Hh) == y], k=k_, d0=d0))
        print(f"  {y}: B ${mb['end']} ({100 * mb['dd']:.0f}%) / H ${mh['end']} ({100 * mh['dd']:.0f}%)", flush=True)

    print("\n== 8. Reported, not deciding")
    v = house(T1[1], T2[1], T3[8], WXIDS)
    print(fmt("final week for T1-T2 only (T3 keeps 8-30)", *halves(h, v, d0=D0)))
    print(fmt("tails only (T1 from 90c), 8-30 days", *halves(h, house(T1t[8], T2[8], T3[8], WXIDS), d0=D0)))
    print(fmt("tails only (T1 from 90c), 1-30 days", *halves(h, house(T1t[1], T2[1], T3[1], WXIDS), d0=D0)))
    print(fmt("B with weather kept", *halves(h, house(T1[8], T2[8], T3[8]), d0=D0)))
    print(fmt("B in the old same-day order", *halves(h, B, d0=D0, order="id")))
    cr = T1[8][COLS].assign(tier=1); cr["st"] = np.where(cr.side == "YES", 0.10, 0.05)
    print(fmt("the crowd rule alone (no sleeve, no recycling)", *halves(h, cr, d0=D0, recycle_at=None)), flush=True)

    Bb = B.assign(strategy="B"); Hb = Hh.assign(strategy="H")
    pd.concat([Bb, Hb], ignore_index=True).to_parquet(HOUSE / "house_bets.parquet")
    curves = pd.concat([rB[0].assign(strategy="B"), rK[0].assign(strategy=f"H x{k_:.1f}"), rH[0].assign(strategy="H x1.0"),
                        account(h, cr, d0=D0, recycle_at=None).assign(strategy="crowd rule")], ignore_index=True)
    curves.to_parquet(HOUSE / "house_curves.parquet")
    (HOUSE / "house_meta.json").write_text(json.dumps({"kstar": kstar, "d0": D0, "ddB": ddB}))
    print(f"\ndone in {time.time() - t00:.0f}s", flush=True)
