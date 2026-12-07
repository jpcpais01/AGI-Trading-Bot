"""Can the crowd rule cut its losses? Pre-registered tests of loss cutters, and of filtering by market type.

João (2026-12-04): "if we detect we lost more than expected, or like 2 times more than expected in some market area
or market type ... maybe we could stop trading that market area for a bit ... or other ideas."

Fixed before the first run; every result is reported (README, "Cutting the losses"):
  base       the best version (by-date markets, the crowd's favourite at 80-99c, bought 8-30 days before the
             deadline, held to the end) and the plain rule (8-90 days); $100 at 5% a bet, as in crowd_search.py
  A pause    an area (or a market type) whose bets that resolved in the last 60 days hold >= 2 losses and >= K times
             the losses their prices implied (the sum of 1 - price paid) is paused for P days; K in {2, 3}, P in
             {30, 90}. Checked each day a bet in it resolves (known the next day). The record counts every bet the
             rule would have made, taken or not: we can watch the markets we sit out
  B red      an area whose bets that resolved in the last 60 days lost money in total is paused for 30 days
  C streak   3+ losses anywhere in the last 30 days pauses every new bet for 30 days
  D brake    while the account is 10%+ below its peak, stake 2.5% a bet instead of 5%
  E caps     at most 3 (or 5) open bets in one area; at most 1 open bet per event
  F stops    sell when our side's 21:00 price falls below 50c, or 20c below what we paid (at that evening's fills,
             else the next day's, less half the spread and the fee)
  G filters  walk-forward with the version's settings fixed: each January drop the areas (or market types) that lost
             money on the markets that had ended (>= 10 bets), or keep only the side (Yes or No favourite) that did
             better there; trade the next year that way
Judged on cents per $1, the $100 account (end, worst drop), each year, and what the skipped bets made (skipped minus
kept, with a 95% range resampling whole events: below zero means it skipped the worse bets).

Usage: python -I loss_cutters.py WORKDIR OUT.json [--labels market_labels.parquet]
"""
from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest as B  # noqa: E402
import crowd_rule as R  # noqa: E402
import crowd_search as S  # noqa: E402

BASES = {"best version (8-30 days)": ((0.80, 0.99), (8, 30)), "plain rule (8-90 days)": ((0.80, 0.99), (8, 90))}
WINDOW = 60                     # days of resolved bets an area's record looks back over
BRAKE = (0.10, 0.025)           # 10%+ below the peak: stake 2.5% instead of 5%
INF = 10 ** 9


def lost(b: pd.DataFrame) -> pd.Series:
    """Held to the end and lost (a 50-50 resolution and a stop-loss sale are not counted here)."""
    sold = b["sold"] if "sold" in b else False
    return b.resolved & (b.win == 0) & (b.payout.sub(0.5).abs() > 1e-9) & ~sold


def triggers(b: pd.DataFrame, key: str | None, rule: dict) -> dict:
    """Per group, the days a pause starts: the record is re-checked each day one of its bets resolves."""
    out = defaultdict(list)
    r = b[b.resolved].copy()
    r["known"] = r.close_day.astype(int) + 1
    r["lost"] = lost(r).astype(int)
    for g, x in (r.groupby(key) if key else [("all", r)]):
        kn, lo, ex, pl = x.known.to_numpy(), x.lost.to_numpy(), (1.0 - x.p).to_numpy(), x.pnl.to_numpy()
        for k in np.unique(kn):
            w = (kn > k - rule["window"]) & (kn <= k)
            if rule["kind"] == "excess":
                hit = lo[w].sum() >= 2 and lo[w].sum() >= rule["k"] * ex[w].sum()
            elif rule["kind"] == "red":
                hit = pl[w].sum() < 0
            else:
                hit = lo[w].sum() >= rule["n"]
            if hit:
                out[g].append(int(k))
    return out


def paused(b: pd.DataFrame, key: str | None, trig: dict, days: int) -> np.ndarray:
    """Skip a bet decided on a day its group is paused (a trigger on day k pauses days k .. k + days - 1)."""
    t = b.decide_day.to_numpy()
    g = b[key].to_numpy() if key else np.array(["all"] * len(b), dtype=object)
    skip = np.zeros(len(b), bool)
    for i in range(len(b)):
        ks = trig.get(g[i])
        if ks:
            ks = np.asarray(ks)
            skip[i] = bool(((ks <= t[i]) & (t[i] < ks + days)).any())
    return skip


def capped(b: pd.DataFrame, key: str, cap: int) -> np.ndarray:
    """Skip a bet when its group already has `cap` bets open (taken and not yet resolved) on its decision day."""
    t, g = b.decide_day.to_numpy(), b[key].to_numpy()
    known = np.where(b.resolved, b.close_day.fillna(INF).to_numpy() + 1, INF)
    open_: dict = defaultdict(list)
    skip = np.zeros(len(b), bool)
    for i in np.lexsort((b.unit.to_numpy(), t)):
        cur = [k for k in open_[g[i]] if k > t[i]]
        if len(cur) >= cap:
            skip[i] = True
        else:
            cur.append(known[i])
        open_[g[i]] = cur
    return skip


def stop_loss(b: pd.DataFrame, d: B.Data, rule: str) -> pd.DataFrame:
    """Sell when our side's 21:00 price falls below the stop (50c, or 20c below the price paid), at that evening's
    fills, else the next day's, less half the spread and the taker fee; otherwise hold to the end."""
    b = b.copy()
    b["sold"], b["would_win"] = False, b.win
    for i, r in enumerate(b.itertuples()):
        x = 0.50 if rule == "50c" else r.p - 0.20
        last = int(r.close_day) if r.resolved else B.LAST_DATA_DAY
        for t in range(int(r.day) + 1, min(last, B.LAST_DATA_DAY)):
            y = d.price_at_decision(r.market_id, t)
            if y is None or (y if r.side == "YES" else 1.0 - y) >= x:
                continue
            f = d.fill(r.market_id, t)
            if f is None or f[1] >= last:
                continue
            sp = f[0] if r.side == "YES" else 1.0 - f[0]
            hs = 0.005 if 0.04 <= sp <= 0.96 else 0.0005
            fee = (d.meta[r.market_id]["fee"] if f[1] >= B.FEE_START_DAY else 0.0) * sp * (1 - sp)
            b.at[i, "payout"], b.at[i, "close_day"], b.at[i, "sold"] = max(sp - hs - fee, 0.0), f[1], True
            break
    return B.settle(b)


def account(b: pd.DataFrame, d: B.Data, frac: float = S.STAKE, brake: tuple | None = None) -> pd.DataFrame:
    """backtest.account_curve's $100 account (daily marks, cash-limited), with an optional brake: while equity is
    brake[0] or more below its peak, stake brake[1] of equity instead of frac. A `frac` column stakes per bet."""
    b = b.sort_values(["day", "unit", "market_id"]).reset_index(drop=True)
    fr = b.frac.to_numpy() if "frac" in b else None
    paths = B.value_paths(b, d)
    by_day = defaultdict(list)
    for i, (e, _, _, _) in enumerate(paths):
        by_day[e].append(i)
    cash, opened, rows, peak = 100.0, {}, [], 100.0
    for t in range(min(by_day), B.TODAY_DAY + 1):
        val = 0.0
        for i in list(opened):
            e, l, v, res = paths[i]
            if res and t >= l:
                cash += opened.pop(i) * v[-1]
                continue
            val += opened[i] * v[min(t - e, len(v) - 1)]
        equity = cash + val
        f = brake[1] if brake and equity < (1.0 - brake[0]) * peak else frac
        for i in by_day.get(t, []):
            stake = min((fr[i] if fr is not None else f) * equity, cash)
            if stake < 0.01:
                continue
            cash -= stake
            opened[i] = stake
            val += stake * paths[i][2][0]
        peak = max(peak, cash + val)
        rows.append((t, cash + val))
    return pd.DataFrame(rows, columns=["day", "equity"])


def money(acct: pd.DataFrame) -> dict:
    e = acct.equity.to_numpy()
    dd = e / np.maximum.accumulate(e) - 1
    eq = pd.Series(e, index=pd.to_datetime(acct.day * 86400, unit="s"))
    return {"end": round(float(e[-1]), 2), "max_dd": round(float(dd.min()), 4),
            "year_end": {int(y): round(float(x), 1) for y, x in eq.groupby(eq.index.year).last().items()}}


def gap(b: pd.DataFrame, skip: np.ndarray, seed: int = 7, n: int = 2000) -> dict:
    """What the skipped bets made per $1 minus what the kept ones made, with a 95% range resampling whole events."""
    if skip.sum() == 0:
        return {"skipped": 0}
    x = pd.DataFrame({"ev": b.event.to_numpy(), "s": skip, "pl": b.pnl.to_numpy()})
    g = x.groupby(["ev", "s"]).pl.agg(["sum", "size"]).unstack(fill_value=0)
    ss, sn = g[("sum", True)].to_numpy(), g[("size", True)].to_numpy()
    ks, kn = g[("sum", False)].to_numpy(), g[("size", False)].to_numpy()
    obs = ss.sum() / sn.sum() - ks.sum() / kn.sum()
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n):
        i = rng.integers(0, len(g), len(g))
        if sn[i].sum() and kn[i].sum():
            bs.append(ss[i].sum() / sn[i].sum() - ks[i].sum() / kn[i].sum())
    sk = b[skip]
    return {"skipped": int(skip.sum()), "skipped_lost": int(lost(sk).sum()), "skipped_roi": round(float(sk.pnl.mean()), 4),
            "gap": round(float(obs), 4), "lo": round(float(np.percentile(bs, 2.5)), 4), "hi": round(float(np.percentile(bs, 97.5)), 4)}


def stats(v: pd.DataFrame, acct: pd.DataFrame) -> dict:
    yrs = pd.to_datetime(v.day * 86400, unit="s").dt.year
    out = {"n": int(len(v)), "lost": int(lost(v).sum()), "roi": round(float(v.pnl.mean()), 4),
           "years": {int(y): [round(float(g.pnl.mean()), 4), int(len(g))] for y, g in v.groupby(yrs)}, **money(acct)}
    if "sold" in v and v.sold.any():
        s = v[v.sold]
        out.update({"sold": int(len(s)), "sold_would_lose": int((s.would_win == 0).sum()),
                    "sold_would_win": int((s.would_win == 1).sum()), "sold_open": int(s.would_win.isna().sum())})
    return out


def show(label: str, x: dict, base: dict) -> str:
    yrs = " ".join(f"{y % 100:02d}:{100 * m:+5.1f}" for y, (m, _) in sorted(x["years"].items()))
    s = (f"  {label:<38s} {x['n']:4d} bets, lost {x['lost']:3d}  {100 * x['roi']:+5.1f}c/$1  $100->${x['end']:6.1f}"
         f" (worst {100 * x['max_dd']:+5.1f}%)  {x['end'] - base['end']:+6.1f} vs as is | {yrs}")
    if x.get("skipped"):
        s += (f"\n  {'':38s} skipped {x['skipped']} (of them lost {x['skipped_lost']}): they made {100 * x['skipped_roi']:+5.1f}c/$1,"
              f" {100 * x['gap']:+5.1f}c vs the kept [{100 * x['lo']:+5.1f},{100 * x['hi']:+5.1f}]")
    if x.get("sold"):
        s += (f"\n  {'':38s} sold {x['sold']}: {x['sold_would_lose']} would have lost, {x['sold_would_win']} would have won,"
              f" {x['sold_open']} still open")
    return s


def walk_filter(b: pd.DataFrame, col: str) -> tuple[pd.DataFrame, pd.DataFrame, list]:
    """Each January (crowd_search.FOLDS) learn the filter on the markets that had ended, trade the next year with it."""
    picked, based, notes = [], [], []
    for f0, f1 in S.FOLDS:
        t0, t9 = S.day_of(f0), S.day_of(f1)
        tr, te = b[b.end_day < t0], b[(b.day >= t0) & (b.day < t9)]
        if col == "side":
            m = tr.groupby("side").pnl.mean()
            keep = te[te.side == m.idxmax()]
            notes.append({"year": f0[:4], "kept": str(m.idxmax()), "train": {k: round(float(x), 4) for k, x in m.items()}})
        else:
            g = tr.groupby(col).pnl.agg(["sum", "size"])
            drop = sorted(g[(g["size"] >= 10) & (g["sum"] < 0)].index)
            keep = te[~te[col].isin(drop)]
            notes.append({"year": f0[:4], "dropped": drop})
        picked.append(keep)
        based.append(te)
    return pd.concat(picked), pd.concat(based), notes


def main() -> int:
    t_start = time.time()
    w, out_path = Path(sys.argv[1]), Path(sys.argv[2])
    labels = Path(sys.argv[sys.argv.index("--labels") + 1]) if "--labels" in sys.argv else S.LABELS
    d = B.Data(w)
    uni = duckdb.connect().execute(f"SELECT market_id, day, rk FROM '{w}/universe100.parquet'").df()
    d.live_markets = defaultdict(set)
    for r in uni.itertuples():
        d.live_markets[int(r.day) + 1].add(r.market_id)
    lab = pd.read_parquet(labels, columns=["market_id", "area", "mtype"])
    lab["market_id"] = lab.market_id.astype(str)
    c = S.augment(R.candidates(d, "fav_sq"), d, lab, uni)
    print(f"candidates {len(c):,} ({time.time() - t_start:.0f}s)", flush=True)
    out: dict = {"window": WINDOW, "brake": BRAKE}

    for bname, (band, win) in BASES.items():
        b = S.make_bets(c, d, band, win)
        b["event"] = [str(d.meta[m].get("event_id") or m) for m in b.market_id]
        b["sold"] = False
        ref = B.account_curve(b, d, start=100.0, frac=S.STAKE)
        mine = account(b, d)
        assert abs(ref.equity.iloc[-1] - mine.equity.iloc[-1]) < 1e-6, "account() must match backtest.account_curve"
        base = stats(b, mine)
        res = {"as is": base}
        print(f"\n{bname.upper()}: {len(b)} bets, {b.event.nunique()} events; areas "
              + ", ".join(f"{k} {n}" for k, n in b.area.value_counts().items()), flush=True)
        print(show("as is", base, base))

        def add(label: str, skip: np.ndarray):
            v = b[~skip]
            res[label] = {**stats(v, account(v, d)), **gap(b, skip)}
            print(show(label, res[label], base), flush=True)

        print(" A. pause an area (or market type) after more losses than its prices implied (last 60 days)")
        for key in ("area", "mtype"):
            for k in (2, 3):
                trig = triggers(b, key, {"kind": "excess", "k": k, "window": WINDOW})
                for days in (30, 90):
                    add(f"A {'area' if key == 'area' else 'type'} {k}x the implied losses, {days}d", paused(b, key, trig, days))
        print(" B/C. pause after money lost in an area / a losing streak anywhere")
        add("B area lost money in 60d, pause 30d", paused(b, "area", triggers(b, "area", {"kind": "red", "window": WINDOW}), 30))
        add("C 3+ losses in 30d, pause all 30d", paused(b, None, triggers(b, None, {"kind": "streak", "n": 3, "window": 30}), 30))
        print(" D. smaller bets in a drawdown")
        res["D brake: 2.5% a bet while 10%+ down"] = stats(b, account(b, d, brake=BRAKE))
        print(show("D brake: 2.5% a bet while 10%+ down", res["D brake: 2.5% a bet while 10%+ down"], base))
        res["stake dial"] = {f"{f:.2f}": money(account(b, d, frac=f)) for f in (0.02, 0.03, 0.04)}
        print("  for comparison, a smaller stake on every bet: " + ", ".join(
            f"{100 * float(f):.0f}% ${m['end']:.0f} (worst {100 * m['max_dd']:+.1f}%)" for f, m in res["stake dial"].items()))
        print(" E. caps on how much rides on one area or event")
        for cap in (3, 5):
            add(f"E at most {cap} open bets per area", capped(b, "area", cap))
        add("E at most 1 open bet per event", capped(b, "event", 1))
        print(" F. stop-losses")
        for rule in ("50c", "20c below"):
            v = stop_loss(b, d, rule)
            label = f"F sell below {'50c' if rule == '50c' else 'entry - 20c'}"
            res[label] = stats(v, account(v, d))
            print(show(label, res[label], base), flush=True)

        print(" G. filters learnt on past years only (walk-forward, entries from Jan 2024)")
        res["G"] = {}
        for col in ("area", "mtype", "side"):
            P, Q, notes = walk_filter(b, col)
            sp, sq = stats(P, account(P, d)), stats(Q, account(Q, d))
            res["G"][col] = {"filtered": sp, "all": sq, "folds": notes}
            print(f"  {col:5s} filtered {sp['n']:4d} bets {100 * sp['roi']:+5.1f}c/$1 $100->${sp['end']:6.1f} (worst {100 * sp['max_dd']:+5.1f}%)"
                  f" | unfiltered {sq['n']:4d} bets {100 * sq['roi']:+5.1f}c/$1 $100->${sq['end']:6.1f} (worst {100 * sq['max_dd']:+5.1f}%)"
                  f" | {'; '.join(str({k: v for k, v in n.items() if k != 'train'}) for n in notes)}", flush=True)
        # H was added after seeing G (Yes favourites kept their lead out of sample), so it is not pre-registered:
        # instead of dropping the No favourites, stake more on the side that did better on the ended markets
        print(" H. (added after G) a bigger stake on the side that did better before, entries from Jan 2024")
        res["H"] = {}
        for hi in (0.075, 0.10):
            parts = []
            for f0, f1 in S.FOLDS:
                t0, t9 = S.day_of(f0), S.day_of(f1)
                side = b[b.end_day < t0].groupby("side").pnl.mean().idxmax()
                te = b[(b.day >= t0) & (b.day < t9)].copy()
                te["frac"] = np.where(te.side == side, hi, S.STAKE)
                parts.append(te)
            v = pd.concat(parts)
            res["H"][f"{hi:.3f}"] = x = stats(v, account(v, d))
            q = res["G"]["side"]["all"]
            full = money(account(b.assign(frac=np.where(b.side == "YES", hi, S.STAKE)), d))
            res["H"][f"{hi:.3f} full period"] = full
            print(f"  {100 * hi:.1f}% on that side, 5% on the other: $100->${x['end']:6.1f} (worst {100 * x['max_dd']:+5.1f}%)"
                  f" | 5% on every bet: ${q['end']:6.1f} (worst {100 * q['max_dd']:+5.1f}%)"
                  f" | Yes at {100 * hi:.1f}% over the whole period, in sample: ${full['end']:.0f} (worst {100 * full['max_dd']:+.1f}%)", flush=True)
        yr = pd.to_datetime(b.day * 86400, unit="s").dt.year
        res["by_side"] = {s_: {int(y): [round(float(g.pnl.mean()), 4), int(len(g)), int(lost(g).sum())] for y, g in x_.groupby(yr[x_.index])}
                          for s_, x_ in b.groupby("side")}
        print("  per year by side (c/$1, bets, lost): " + " | ".join(
            f"{s_}: " + ", ".join(f"{y}: {100 * m:+.1f} ({n}, {k})" for y, (m, n, k) in v_.items()) for s_, v_ in res["by_side"].items()))
        out[bname] = res

    out_path.write_text(json.dumps(out, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    print(f"\nwrote {out_path} ({time.time() - t_start:.0f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
