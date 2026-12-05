"""Strategy hunt engine: Polymarket daily history -> candidate (market, day) rows -> settled bets -> $100 account.

Same timing and costs as experiments/nothing_ever_happens (the crowd rule):
- universe: the daily top N by trailing 7-day volume (ranked on volume through day d-1, traded on day d)
- decide at 21:00 UTC on day d on the VWAP of that day's fills before 21:00 (>= $100 traded), else the last mark
  of the previous 3 days; fill on the VWAP of that evening's fills after 21:00 (>= $100), else the next day with
  fills (within 3 days)
- costs: half the spread (0.5c; 0.05c outside 4-96c) + the taker fee (rate x p x (1-p)) from 2026-03-30
- held to resolution (gamma's outcome); bets still open when the fills end (2026-10-04) at their last mark
"""
from __future__ import annotations

import time
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

PH = Path("/mnt/project-files/poly-history")
LAST = 20730            # 2026-10-04, last day of fills
TODAY = 20791           # 2026-12-04
FEE_START = 20542       # 2026-03-30
SPLIT = 20301           # 2025-08-01: entries from here on are the test period
MINUSD = 100.0


def day_of(s: str) -> int:
    return int(pd.Timestamp(s, tz="UTC").timestamp() // 86400)


def dstr(d) -> str:
    return pd.Timestamp(int(d) * 86400, unit="s").strftime("%Y-%m-%d")


class Hist:
    def __init__(self, max_rank: int = 300, min_vol7: float = 10_000.0):
        t0 = time.time()
        con = duckdb.connect()
        self.uni = con.execute(f"""SELECT market_id, day + 1 AS day, vol7, rk FROM '{PH}/top300.parquet'
                                   WHERE rk <= {max_rank} AND vol7 >= {min_vol7} AND day < {LAST}""").df()
        lab = pd.read_parquet(PH / "fade_vs_ride/market_labels.parquet")
        lab["end_day"] = (lab.end_date.astype("int64") // 10**6 // 86400).where(lab.end_date.notna())
        lab["close_day"] = (lab.closed_time.astype("int64") // 10**6 // 86400).where(lab.closed_time.notna())
        lab["close_ts"] = (lab.closed_time.astype("int64") // 10**6).where(lab.closed_time.notna())
        lab["created_day"] = (lab.created_at.astype("int64") // 10**6 // 86400).where(lab.created_at.notna())
        self.lab = lab.set_index("market_id")
        mids = sorted(set(self.uni.market_id) & set(self.lab.index))
        self.uni = self.uni[self.uni.market_id.isin(mids)]
        dm = con.execute(f"""SELECT market_id, day, vwap, usd, vwap_late, usd_late FROM '{PH}/daily_market_v2.parquet'
                             WHERE market_id IN (SELECT unnest(?)) ORDER BY market_id, day""", [mids]).df()
        dm = dm[dm.usd >= MINUSD].copy()
        dm["day"] = dm.day.astype("int64")
        self.uni["day"] = self.uni.day.astype("int64")
        eu = dm.usd - dm.usd_late.fillna(0)
        dm["early"] = np.where(eu >= MINUSD, (dm.vwap * dm.usd - dm.vwap_late.fillna(0) * dm.usd_late.fillna(0)) / eu.where(eu > 1e-6, 1), np.nan)
        dm["early"] = dm.early.clip(0.0005, 0.9995)
        good = dm.usd_late.fillna(0) >= MINUSD
        dm["late"] = np.where(good, dm.vwap_late, np.nan)
        dm["px"] = np.where(good, dm.vwap_late, dm.vwap)
        self.dm = dm
        self.px = {m: (g.day.to_numpy(np.int32), g.px.to_numpy(np.float64)) for m, g in dm.groupby("market_id", sort=False)}
        print(f"universe {len(self.uni):,} market-days, {len(mids):,} markets, {len(dm):,} price days ({time.time() - t0:.0f}s)", flush=True)

    def candidates(self) -> pd.DataFrame:
        """One row per universe (market, day): the YES price a 21:00 decision sees, the fill, features."""
        t0 = time.time()
        u = self.uni.sort_values("day").reset_index(drop=True)
        dm = self.dm.sort_values("day")
        today = dm[["market_id", "day", "early", "late"]]
        c = u.merge(today, on=["market_id", "day"], how="left")
        prev = dm[["market_id", "day", "px"]].rename(columns={"day": "pday", "px": "prev"})
        c = pd.merge_asof(c.sort_values("day"), prev.sort_values("pday"), left_on="day", right_on="pday", by="market_id",
                          allow_exact_matches=False, direction="backward")
        c.loc[(c.day - c.pday) > 3, "prev"] = np.nan
        c["p_yes"] = c.early.where(c.early.notna(), c.prev)
        # fill: that evening's late VWAP, else the next day with fills within 3 days (its whole-day VWAP)
        nxt = dm[["market_id", "day", "vwap"]].rename(columns={"day": "nday", "vwap": "nvwap"})
        c["d1"] = c.day + 1
        c = pd.merge_asof(c.sort_values("d1"), nxt.sort_values("nday"), left_on="d1", right_on="nday", by="market_id",
                          direction="forward")
        c.loc[(c.nday - c.day) > 3, ["nvwap", "nday"]] = np.nan
        c["fill_yes"] = c.late.where(c.late.notna(), c.nvwap)
        c["fill_day"] = np.where(c.late.notna(), c.day, c.nday)
        # 7 days earlier
        wk = dm[["market_id", "day", "px"]].rename(columns={"day": "wday", "px": "p7"})
        c["d7"] = c.day - 7
        c = pd.merge_asof(c.sort_values("d7"), wk.sort_values("wday"), left_on="d7", right_on="wday", by="market_id",
                          direction="backward")
        c.loc[(c.d7 - c.wday) > 3, "p7"] = np.nan
        L = self.lab
        for col in ("area", "mtype", "neg_risk", "event_id", "question", "end_day", "close_day", "close_ts", "created_day",
                    "payout_yes", "fee_rate", "n_event_markets"):
            c[col] = c.market_id.map(L[col])
        c = c[c.p_yes.notna() & c.end_day.notna()]
        c = c[~(c.close_ts.notna() & (c.close_ts <= c.day * 86400 + 75600))]   # already closed at the decision
        c["te"] = c.end_day - c.day
        c["age"] = c.day - c.created_day
        c = c.drop(columns=["pday", "d1", "nday", "nvwap", "d7", "wday", "early", "late", "prev"]).reset_index(drop=True)
        print(f"candidates {len(c):,} ({time.time() - t0:.0f}s)", flush=True)
        return c

    def last_mark(self, mid: str) -> float:
        s = self.px.get(mid)
        return float(s[1][-1]) if s is not None and len(s[0]) else np.nan


def bets(h: Hist, c: pd.DataFrame, side: pd.Series, key: str = "market_id", first: bool = True) -> pd.DataFrame:
    """Settled bets: for each key, the first row (by day) of c that fills, buying `side` (YES/NO per row)."""
    q = c.assign(side=side)
    q = q[q.side.isin(["YES", "NO"]) & q.fill_yes.notna()]
    q = q.sort_values(["day", "market_id"])
    if first:
        q = q.groupby(key, sort=False).head(1)
    q = q.copy()
    q["p"] = np.where(q.side == "YES", q.fill_yes, 1.0 - q.fill_yes)
    q["p_dec"] = np.where(q.side == "YES", q.p_yes, 1.0 - q.p_yes)
    q = q[(q.p > 0.001) & (q.p < 0.999) & (q.fill_day <= LAST)]
    return settle(h, q)


def settle(h: Hist, q: pd.DataFrame, cost_mult: float = 1.0) -> pd.DataFrame:
    q = q.copy()
    q["hs"] = np.where((q.p >= 0.04) & (q.p <= 0.96), 0.005, 0.0005)
    q["fee"] = np.where(q.fill_day >= FEE_START, q.fee_rate.fillna(0), 0.0) * q.p * (1 - q.p)
    q["pe"] = q.p + cost_mult * (q.hs + q.fee)
    q["resolved"] = q.payout_yes.notna() & q.close_day.notna()
    q["payout"] = np.where(q.side == "YES", q.payout_yes, 1.0 - q.payout_yes)
    if len(q) == 0:
        return q
    last = pd.to_numeric(q.market_id.map(h.last_mark) if "last_yes" not in q else q.last_yes, errors="coerce").astype(float)
    q["last_yes"] = last
    sell = (np.where(q.side == "YES", last, 1.0 - last) - q.hs).clip(lower=0.0)
    q["pnl"] = np.where(q.resolved, q.payout.fillna(0) / q.pe - 1.0, sell / q.pe - 1.0)
    q["win"] = np.where(q.resolved, (q.payout.fillna(0) >= 0.999).astype(float), np.nan)
    q["lost"] = q.resolved & (q.payout.fillna(1) <= 0.001)
    q["hold"] = np.where(q.resolved, (q.close_day - q.fill_day).clip(lower=1), (TODAY - q.fill_day).clip(lower=1))
    return q[q.pnl.notna()].reset_index(drop=True)


def account(h: Hist, b: pd.DataFrame, frac=0.05, start: float = 100.0, d0: int | None = None) -> pd.DataFrame:
    """$100 staking frac (a number or a per-bet column name) of equity on each bet when it has the cash; marked daily
    at the market's mark carried forward; a resolved bet pays out on its close day."""
    b = b.sort_values(["fill_day", "market_id"]).reset_index(drop=True)
    fr = b[frac].to_numpy() if isinstance(frac, str) else np.full(len(b), frac)
    paths = []
    for r in b.itertuples():
        e = int(r.fill_day)
        l = int(r.close_day) if r.resolved else TODAY
        l = max(l, e)
        days, px = h.px.get(r.market_id, (np.array([], np.int32), np.array([])))
        idx = np.searchsorted(days, np.arange(e, l + 1), side="right") - 1
        ys = np.where(idx >= 0, px[np.clip(idx, 0, None)] if len(px) else np.nan, np.nan)
        sp = ys if r.side == "YES" else 1.0 - ys
        sp = pd.Series(sp).ffill().fillna(r.p).to_numpy()
        v = sp / r.pe
        if r.resolved:
            v[-1] = r.payout / r.pe
        paths.append((e, l, v, bool(r.resolved)))
    by_day = defaultdict(list)
    for i, (e, _, _, _) in enumerate(paths):
        by_day[e].append(i)
    if not by_day:
        return pd.DataFrame({"day": [], "equity": []})
    cash, opened, rows = start, {}, []
    for t in range(d0 if d0 is not None else min(by_day), TODAY + 1):
        val = 0.0
        for i in list(opened):
            e, l, v, res = paths[i]
            if res and t >= l:
                cash += opened.pop(i) * v[-1]
                continue
            val += opened[i] * v[min(t - e, len(v) - 1)]
        eq = cash + val
        for i in by_day.get(t, []):
            st = min(fr[i] * eq, cash)
            if st < 0.01:
                continue
            cash -= st
            opened[i] = st
            val += st * paths[i][2][0]
        rows.append((t, cash + val))
    return pd.DataFrame(rows, columns=["day", "equity"])


def money(a: pd.DataFrame) -> dict:
    if not len(a):
        return {"end": None}
    e = a.equity.to_numpy()
    dd = e / np.maximum.accumulate(e) - 1
    return {"end": round(float(e[-1]), 1), "dd": round(float(dd.min()), 3)}


def ci(b: pd.DataFrame, key: str = "event_id", n: int = 1000, seed: int = 1) -> tuple[float, float]:
    if len(b) < 5:
        return (np.nan, np.nan)
    g = b.groupby(b[key].fillna(b.market_id)).pnl.agg(["sum", "size"])
    s, k = g["sum"].to_numpy(), g["size"].to_numpy()
    rng = np.random.default_rng(seed)
    bs = [s[i].sum() / k[i].sum() for i in (rng.integers(0, len(g), len(g)) for _ in range(n))]
    return float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def line(label: str, b: pd.DataFrame, h: Hist | None = None, frac=0.05, width: int = 40) -> str:
    """Bets, lost, cents per $1 [95% by event] for dev (before Aug 2025) and test (from Aug 2025), by year."""
    if len(b) == 0:
        return f"  {label:<{width}s} no bets"
    dev, test = b[b.day < SPLIT], b[b.day >= SPLIT]
    lo, hi = ci(b)
    yrs = pd.to_datetime(b.day * 86400, unit="s").dt.year
    ys = " ".join(f"{y % 100:02d}:{100 * g.pnl.mean():+5.1f}({len(g)})" for y, g in b.groupby(yrs))
    tl, th = ci(test) if len(test) >= 5 else (np.nan, np.nan)
    s = (f"  {label:<{width}s} {len(b):5d} bets lost {int(b.lost.sum()):4d}  all {100 * b.pnl.mean():+5.1f}c [{100 * lo:+5.1f},{100 * hi:+5.1f}]"
         f"  dev {100 * dev.pnl.mean() if len(dev) else np.nan:+5.1f}c ({len(dev)})  TEST {100 * test.pnl.mean() if len(test) else np.nan:+5.1f}c"
         f" [{100 * tl:+5.1f},{100 * th:+5.1f}] ({len(test)})  held {b.hold.mean():4.0f}d | {ys}")
    if h is not None:
        m = money(account(h, b, frac))
        mt = money(account(h, test, frac, d0=SPLIT)) if len(test) else {"end": None}
        s += f"\n  {'':<{width}s} $100 at {frac if isinstance(frac, str) else f'{100 * frac:.0f}%'}: ${m['end']} (worst {100 * m['dd']:.0f}%); from Aug 2025 only: ${mt.get('end')} (worst {100 * (mt.get('dd') or 0):.0f}%)"
    return s
