"""Backtest "nothing ever happens" on Polymarket's 100 most liquid markets.

Timing, so that no decision sees the future: on day d the universe is the top 100 markets by trailing 7-day
volume through day d-1 (and at least $10k of it). Decisions are made at 21:00 UTC on day d with what is known
then: the labels (wording only), and for the favorite lines the latest price (the VWAP of day d's fills before
21:00, else an earlier day's mark). The market must still be open at 21:00. The order fills at the VWAP of the
fills after 21:00 that day; if less than $100 traded then, at the next day's VWAP (up to 3 days on). Days with
under $100 traded are ignored, so a stray tiny fill cannot set a price. Every bet is $1, bought at
that price plus half a tick of spread plus Polymarket's taker fee where one applied (from 2026-03-30), and held
to resolution. The lag1 lines fill a full day later (the next day's VWAP) as a robustness check. A bet whose
market is still open when the data ends counts at the market's last mark less half the spread (win rates use
resolved bets only): dropping open bets would keep only the long-dated markets where something already happened.

Strategies (which side to buy):
  haiku      the "nothing happens" outcome Claude Haiku 4.5 picked from the wording (deadline, persistence and
             decision questions; "mention" questions are a separate line)
  rule_sq    the regex labeller (NO on "will X happen", YES on "will X remain", "no change" in events)
  rule_no    the literal meme: NO on every Yes/No market in the universe, games included
  favorite   the side priced above 50c (in an event, the highest-priced outcome) on every unit
  fav_sq     the favorite, but only on the units haiku gave a nothing outcome (same markets, other rule)
  anti       the opposite of haiku: "something happens"
Entry rules: join (the day a unit first enters the top 100), t30 / t7 / t1 (30, 7, 1 days before the
scheduled end, if in the top 100 that day), daily ($1 every day the unit is in the top 100).

Usage: python -I backtest.py WORKDIR OUT.json
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

FEE_START_DAY = 20542          # 2026-03-30, taker fees on most categories
DECISION_SECOND = 75600        # decisions at 21:00 UTC
MIN_DAY_USD = 100.0            # a day with less traded than this is treated as a day without fills
MIN_LATE_USD = 100.0           # an evening (or a pre-21:00 stretch) needs this much traded to set a price
LAST_DATA_DAY = 20730          # 2026-10-04, last day of the fill tape
TODAY_DAY = 20791              # 2026-12-04
CUTOFF_TRAIN_DAY = 20300       # 2025-07-31, end of Haiku 4.5's training data (Jul 2025)
CUTOFF_RELIABLE_DAY = 20120    # 2025-02-01, Haiku 4.5's reliable knowledge runs to Feb 2025
RULES = {"join": None, "t30": 30, "t7": 7, "t1": 1, "daily": None}
SQ_KINDS = {"deadline", "persistence", "decision"}


def to_day(ts) -> int | None:
    if ts is None or (isinstance(ts, float) and math.isnan(ts)):
        return None
    t = pd.Timestamp(ts)
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return int(t.timestamp() // 86400)


def to_epoch(ts) -> float | None:
    if ts is None or (isinstance(ts, float) and math.isnan(ts)):
        return None
    t = pd.Timestamp(ts)
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return t.timestamp()


def payout_yes(closed: bool, prices: str) -> float | None:
    if not closed:
        return None
    try:
        p = [float(x) for x in json.loads(prices)]
    except (TypeError, ValueError):
        return None
    if len(p) != 2:
        return None
    if max(p) >= 0.98 and min(p) <= 0.02:
        return float(round(p[0]))
    if 0.4 <= p[0] <= 0.6 and 0.4 <= p[1] <= 0.6:
        return 0.5
    return None


def fee_rate(tags: list[str], sports: bool) -> float:
    t = set(tags or [])
    if "geopolitics" in t:
        return 0.0
    if sports or t & {"sports", "nba", "nfl", "mlb", "nhl", "soccer", "tennis", "esports", "ufc", "f1", "golf",
                      "cricket", "ncaa", "epl", "boxing", "mma"}:
        return 0.05
    if t & {"elections", "election", "us-election", "world-elections", "primaries"}:
        return 0.05
    if t & {"crypto-prices", "up-or-down"}:
        return 0.05 if "up-or-down" in t else 0.01
    if "crypto" in t:
        return 0.01
    if t & {"fed", "fed-rates", "economy", "economics", "inflation", "mentions", "culture", "pop-culture",
            "movies", "music", "celebrities", "weather", "climate", "politics"}:
        return 0.01
    return 0.05


class Data:
    def __init__(self, w: Path):
        con = duckdb.connect()
        self.units = pd.read_json(w / "labels/units.jsonl", lines=True)
        rules = pd.read_json(w / "labels/labels_rules.jsonl", lines=True)
        hk = w / "labels/labels_haiku.jsonl"
        haiku = pd.read_json(hk, lines=True) if hk.exists() else pd.DataFrame(columns=["unit", "kind", "nothing", "conf"])
        haiku = haiku.drop_duplicates("unit", keep="last")
        self.units = self.units.merge(rules, on="unit", how="left").merge(haiku, on="unit", how="left")
        # market metadata: gamma markets + every outcome market of the multi-outcome events
        gm = con.execute(f"SELECT * FROM '{w}/gamma/markets.parquet'").df()
        em = con.execute(f"SELECT * FROM '{w}/gamma/event_markets.parquet'").df()
        meta = {}
        for r in em.itertuples():
            meta[r.market_id] = {"closed": r.closed, "prices": r.outcome_prices, "closed_time": r.closed_time,
                                 "end_date": r.end_date, "tags": [], "sports": False, "event_id": r.event_id}
        for r in gm.itertuples():
            meta[r.market_id] = {"closed": r.closed, "prices": r.outcome_prices, "closed_time": r.closed_time,
                                 "end_date": r.end_date, "tags": json.loads(r.tag_slugs or "[]"),
                                 "sports": r.sports_market_type is not None and not pd.isna(r.sports_market_type),
                                 "event_id": r.event_id, "question": r.question}
        for mid, x in meta.items():
            x["payout_yes"] = payout_yes(bool(x["closed"]), x["prices"])
            x["close_day"] = to_day(x["closed_time"]) if x["closed"] else None
            x["end_day"] = to_day(x["end_date"])
            x["close_ts"] = to_epoch(x["closed_time"]) if x["closed"] else None
            x["fee"] = fee_rate(x["tags"], x["sports"])
        self.meta = meta
        # universe: unit -> sorted days in the top 100
        uni = con.execute(f"SELECT market_id, day FROM '{w}/universe100.parquet'").df()
        m2u = {}
        for u in self.units.itertuples():
            for mk in u.markets:
                m2u.setdefault(mk["market_id"], set()).add(u.unit)
        udays = defaultdict(set)
        for r in uni.itertuples():
            for u in m2u.get(r.market_id, ()):
                udays[u].add(int(r.day) + 1)      # ranked on volume through day d-1, traded on day d
        self.udays = {u: np.array(sorted(d), dtype=np.int32) for u, d in udays.items()}
        # daily prices for every market a bet could touch
        need = sorted(m2u.keys())
        dm = con.execute(f"""SELECT market_id, day, vwap, usd, vwap_late, usd_late
                             FROM '{w}/daily_market_v2.parquet' WHERE market_id IN (SELECT unnest(?))
                             ORDER BY market_id, day""", [need]).df()
        # the VWAP of the fills before 21:00 (what a 21:00 decision can see) and after it (where the order fills).
        # A handful of dollars can print any price (one 20c fill in a 99.8c market), so a day needs MIN_DAY_USD of
        # trading to count at all, and the evening needs MIN_LATE_USD to set a fill or a mark; else the day's VWAP.
        dm = dm[dm.usd >= MIN_DAY_USD].copy()
        early_usd = dm.usd - dm.usd_late
        dm["early"] = np.where(early_usd >= MIN_LATE_USD, (dm.vwap * dm.usd - dm.vwap_late.fillna(0) * dm.usd_late) / early_usd.where(early_usd > 1e-6, 1), np.nan)
        dm["early"] = dm.early.clip(0.0005, 0.9995)
        good_late = dm.usd_late >= MIN_LATE_USD
        dm["late"] = np.where(good_late, dm.vwap_late, np.nan)
        dm["px"] = np.where(good_late, dm.vwap_late, dm.vwap)
        self.px = {}
        for mid, g in dm.groupby("market_id", sort=False):
            self.px[mid] = (g.day.to_numpy(np.int32), g.px.to_numpy(np.float64), g.early.to_numpy(np.float64),
                            g.late.to_numpy(np.float64), g.vwap.to_numpy(np.float64))
        print(f"loaded {len(self.units):,} units, {len(self.meta):,} markets, prices for {len(self.px):,}", flush=True)

    def price_on(self, mid: str, day: int, stale: int = 3) -> float | None:
        """The day's mark (the evening VWAP, else the day's VWAP), carried forward up to `stale` days."""
        s = self.px.get(mid)
        if s is None:
            return None
        days, px = s[0], s[1]
        i = np.searchsorted(days, day, side="right") - 1
        if i < 0 or day - days[i] > stale:
            return None
        return float(px[i])

    def price_at_decision(self, mid: str, day: int, stale: int = 3) -> float | None:
        """The latest price a 21:00 UTC decision on `day` can see: that day's VWAP before 21:00, else an earlier mark."""
        s = self.px.get(mid)
        if s is None:
            return None
        days, early = s[0], s[2]
        i = np.searchsorted(days, day, side="left")
        if i < len(days) and days[i] == day and not np.isnan(early[i]):
            return float(early[i])
        return self.price_on(mid, day - 1, stale)

    def fill(self, mid: str, day: int, lag: int = 0, wait: int = 3) -> tuple[float, int] | None:
        """(YES price, fill day) for an order placed at 21:00 UTC on `day`: the VWAP of that evening's fills,
        else the VWAP of the next day with fills (up to `wait` days on). lag=1 skips that evening."""
        s = self.px.get(mid)
        if s is None:
            return None
        days, late, vwap = s[0], s[3], s[4]
        i = np.searchsorted(days, day, side="left")
        if lag == 0 and i < len(days) and days[i] == day and not np.isnan(late[i]):
            return float(late[i]), day
        j = np.searchsorted(days, day + 1, side="left")
        if j < len(days) and days[j] - day <= wait:
            return float(vwap[j]), int(days[j])
        return None

    def last_mark(self, mid: str) -> float:
        """The market's last mark in the fill data (YES price): the value of a bet still open when the data ends."""
        s = self.px.get(mid)
        return float(s[1][-1]) if s is not None and len(s[0]) else float("nan")

    def series(self, mid: str, d0: int, d1: int) -> np.ndarray:
        """YES price for each day d0..d1, carried forward (nan before the first fill)."""
        out = np.full(d1 - d0 + 1, np.nan)
        s = self.px.get(mid)
        if s is None:
            return out
        days, px = s[0], s[1]
        idx = np.searchsorted(days, np.arange(d0, d1 + 1), side="right") - 1
        ok = idx >= 0
        out[ok] = px[idx[ok]]
        return out


def side_for(strategy: str, u, d: Data, day: int) -> list[tuple[str, str]]:
    """[(market_id, 'YES'|'NO')] the strategy buys on this unit, decided with what is known on `day`."""
    is_event = u.unit.startswith("E:")
    out_mid = {mk["outcome"]: mk["market_id"] for mk in u.markets}
    if strategy in ("haiku", "haiku_mention", "anti"):
        kinds = SQ_KINDS if strategy != "haiku_mention" else {"mention"}
        if u.kind not in kinds or u.nothing in (None, "__INVALID__") or (isinstance(u.nothing, float)):
            return []
        if is_event:
            mid = out_mid.get(u.nothing)
            if mid is None:
                return []
            return [(mid, "NO")] if strategy == "anti" else [(mid, "YES")]
        mid = u.markets[0]["market_id"]
        side = "YES" if u.nothing == "Yes" else "NO"
        if strategy == "anti":
            side = "NO" if side == "YES" else "YES"
        return [(mid, side)]
    if strategy == "rule_sq":
        if u.rule_sq is None or (isinstance(u.rule_sq, float)):
            return []
        if is_event:
            mid = out_mid.get(u.rule_sq)
            return [(mid, "YES")] if mid else []
        return [(u.markets[0]["market_id"], "YES" if u.rule_sq == "Yes" else "NO")]
    if strategy == "rule_no":
        if is_event:
            # every outcome market of the event that is itself in the top 100 that day
            return [(mk["market_id"], "NO") for mk in u.markets if mk["market_id"] in d.live_markets.get(day, ())]
        if list(u.outcomes) == ["Yes", "No"]:
            return [(u.markets[0]["market_id"], "NO")]
        return []
    if strategy in ("favorite", "fav_sq"):
        if strategy == "fav_sq" and (u.kind not in SQ_KINDS or u.nothing in (None, "__INVALID__") or isinstance(u.nothing, float)):
            return []
        if is_event:
            best, bp = None, -1.0
            for mk in u.markets:
                p = d.price_at_decision(mk["market_id"], day)
                if p is not None and p > bp:
                    best, bp = mk["market_id"], p
            return [(best, "YES")] if best else []
        mid = u.markets[0]["market_id"]
        p = d.price_at_decision(mid, day)
        if p is None:
            return []
        return [(mid, "YES" if p >= 0.5 else "NO")]
    raise ValueError(strategy)


def entry_days(rule: str, u, d: Data, mid_for_end: str | None) -> list[int]:
    days = d.udays.get(u.unit)
    if days is None or len(days) == 0:
        return []
    if rule == "daily":
        return [int(x) for x in days]
    if rule == "join":
        return [int(x) for x in days]          # first feasible one is taken by the caller
    k = RULES[rule]
    end = d.meta.get(mid_for_end, {}).get("end_day") if mid_for_end else None
    if end is None:
        return []
    e = end - k
    return [e] if e in set(days.tolist()) else []


def make_bets(strategy: str, rule: str, d: Data, lag: int = 0) -> pd.DataFrame:
    """One $1 bet per (unit, side, entry day). lag=1 fills at the next day's VWAP instead of that evening's."""
    rows = []
    for u in d.units.itertuples():
        if strategy not in ("rule_no", "favorite") and u.kind_pre == "contest":
            continue
        # which market's scheduled end anchors t-k: the bet market (or for favorites, the unit's first market)
        probe_day = None
        anchor = None
        if rule in ("t30", "t7", "t1"):
            base = side_for(strategy, u, d, d.udays[u.unit][-1]) if u.unit in d.udays else []
            anchor = base[0][0] if base else u.markets[0]["market_id"]
        cand = entry_days(rule, u, d, anchor)
        taken = False
        for day in cand:
            if rule == "join" and taken:
                break
            for mid, side in side_for(strategy, u, d, day):
                m = d.meta.get(mid)
                if m is None:
                    continue
                if m["close_ts"] is not None and m["close_ts"] <= day * 86400 + DECISION_SECOND:
                    continue                      # already closed when the decision is made
                f = d.fill(mid, day, lag)
                if f is None:
                    continue                      # no fills after the decision: no trade
                py, xday = f
                if xday > LAST_DATA_DAY:
                    continue
                p = py if side == "YES" else 1.0 - py
                if not (0.001 < p < 0.999):
                    continue
                rows.append({"unit": u.unit, "market_id": mid, "side": side, "day": xday, "p": p,
                             "end_day": m["end_day"], "last_yes": d.last_mark(mid),
                             "fee_rate": m["fee"] if xday >= FEE_START_DAY else 0.0,
                             "kind": u.kind if isinstance(u.kind, str) else (u.kind_pre or ""),
                             "question": m.get("question") or u.question, "unit_q": u.question})
                taken = True
    b = pd.DataFrame(rows)
    if b.empty:
        return b
    b["half_spread"] = np.where((b.p >= 0.04) & (b.p <= 0.96), 0.005, 0.0005)
    b["fee"] = b.fee_rate * b.p * (1 - b.p)
    pay, cday = [], []
    for r in b.itertuples():
        m = d.meta[r.market_id]
        py = m["payout_yes"]
        pay.append(None if py is None else (py if r.side == "YES" else 1.0 - py))
        cday.append(m["close_day"])
    b["payout"] = pay
    b["close_day"] = cday
    return b


def settle(b: pd.DataFrame, cost_mult: float = 1.0) -> pd.DataFrame:
    b = b.copy()
    b["pe"] = b.p + cost_mult * (b.half_spread + b.fee)
    b["shares"] = 1.0 / b.pe
    b["resolved"] = b.payout.notna() & b.close_day.notna()
    # A bet still open when the data ends is valued at its market's last mark, less half the spread to sell.
    # Dropping open bets instead is not neutral: a long-dated "by <date>" market is only resolved early if
    # something happened, so the resolved ones are the losers for the "nothing" side.
    last = pd.to_numeric(b.last_yes, errors="coerce")
    sell = (np.where(b.side == "YES", last, 1.0 - last) - b.half_spread).clip(lower=0.0)
    b["pnl"] = np.where(b.resolved, b.shares * b.payout.fillna(0) - 1.0, b.shares * sell - 1.0)
    b["win"] = np.where(b.resolved, (b.payout.fillna(0) >= 0.999).astype(float), np.nan)
    b["hold_days"] = np.where(b.resolved, (b.close_day - b.day).clip(lower=1), (TODAY_DAY - b.day).clip(lower=1))
    return b


def value_paths(b: pd.DataFrame, d: Data) -> list[tuple[int, int, np.ndarray, bool]]:
    """For each bet: (entry day, last day, value of $1 staked on each day entry..last, resolved?).
    Marked at the day's mark (carried forward); the last value of a resolved bet is its payout."""
    out = []
    for r in b.itertuples():
        last = int(r.close_day) if r.resolved else TODAY_DAY
        last = max(last, r.day)
        ys = d.series(r.market_id, r.day, last)
        sp = ys if r.side == "YES" else 1.0 - ys
        sp = pd.Series(sp).ffill().fillna(r.p).to_numpy()
        v = sp / r.pe
        if r.resolved:
            v[-1] = r.payout / r.pe
        out.append((int(r.day), last, v, bool(r.resolved)))
    return out


def account_curve(b: pd.DataFrame, d: Data, start: float = 100.0, frac: float = 0.01, attribute: bool = False) -> pd.DataFrame:
    """A $100 account that stakes 1% of its equity on every signal (if it has the cash), holds each bet to
    resolution and is marked to market daily. Also the flat '$1 on every bet' cumulative P&L, and (attribute)
    which unit moved the flat book most on each day."""
    b = b.sort_values(["day", "unit", "market_id"]).reset_index(drop=True)
    paths = value_paths(b, d)
    by_day = defaultdict(list)
    for i, (e, _, _, _) in enumerate(paths):
        by_day[e].append(i)
    flat = defaultdict(float)  # flat $1 per bet: daily change in marked value
    per_unit = defaultdict(lambda: defaultdict(float)) if attribute else None
    units = b.unit.to_numpy()
    for i, (e, l, v, res) in enumerate(paths):
        prev = 1.0
        for k, x in enumerate(v):
            flat[e + k] += x - prev
            if attribute and x != prev:
                per_unit[e + k][units[i]] += x - prev
            prev = x
    d0, d1 = min(by_day), TODAY_DAY
    cash, opened, rows, skipped = start, {}, [], 0
    flat_cum = 0.0
    for t in range(d0, d1 + 1):
        val = 0.0
        for i in list(opened):
            e, l, v, res = paths[i]
            if res and t >= l:
                cash += opened.pop(i) * v[-1]
                continue
            val += opened[i] * v[min(t - e, len(v) - 1)]
        equity = cash + val
        for i in by_day.get(t, []):
            stake = min(frac * equity, cash)
            if stake < 0.01:
                skipped += 1
                continue
            cash -= stake
            opened[i] = stake
            val += stake * paths[i][2][0]
        flat_cum += flat.get(t, 0.0)
        rows.append((t, cash + val, cash, len(opened), flat_cum))
    df = pd.DataFrame(rows, columns=["day", "equity", "cash", "open", "flat_pnl"])
    df.attrs["skipped"] = skipped
    if attribute:
        df.attrs["flat_change"] = {int(t): float(flat.get(t, 0.0)) for t in range(d0, d1 + 1)}
        df.attrs["top_unit"] = {int(t): max(per_unit[t].items(), key=lambda kv: abs(kv[1])) for t in per_unit if per_unit[t]}
    return df


def summarize(b: pd.DataFrame, nav: pd.DataFrame | None) -> dict:
    """Win rate and price on the resolved bets; returns on every bet with a value (open ones at their last mark)."""
    res, val = b[b.resolved], b[b.pnl.notna()]
    out = {"bets": int(len(b)), "resolved": int(len(res)), "open": int((~b.resolved).sum()), "valued": int(len(val))}
    if len(val) == 0:
        return out
    cap_days = float((val.hold_days).sum())
    out.update({
        "win_rate": float(res.win.mean()) if len(res) else None,
        "avg_price": float(res.p.mean()) if len(res) else None,
        "avg_cost_cents": float(100 * (val.pe - val.p).mean()),
        "roi": float(val.pnl.sum() / len(val)),
        "pnl": float(val.pnl.sum()),
        "avg_hold_days": float(val.hold_days.mean()),
        "ann_return_on_capital": float(val.pnl.sum() / cap_days * 365) if cap_days > 0 else None,
        "worst": float(val.pnl.min()),
        "losers": int((val.pnl < -0.5).sum()),
    })
    # unit-clustered bootstrap of the ROI
    g = val.groupby("unit").agg(p=("pnl", "sum"), n=("pnl", "size"))
    rng = np.random.default_rng(1)
    pv, nv = g.p.to_numpy(), g.n.to_numpy()
    boots = []
    for _ in range(400):
        i = rng.integers(0, len(g), len(g))
        boots.append(pv[i].sum() / nv[i].sum())
    out["roi_ci"] = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
    if nav is not None and len(nav):
        n = nav.equity.to_numpy() / 100.0
        peak = np.maximum.accumulate(n)
        dd = n / peak - 1
        yrs = len(n) / 365.25
        out.update({"acct_end": float(100 * n[-1]), "cagr": float(n[-1] ** (1 / yrs) - 1) if yrs > 0.2 and n[-1] > 0 else None,
                    "max_dd": float(dd.min()), "max_dd_day": int(nav.day.iloc[int(dd.argmin())]),
                    "max_open": int(nav.open.max()), "skipped_for_cash": int(nav.attrs.get("skipped", 0)),
                    "flat_pnl": float(nav.flat_pnl.iloc[-1])})
    return out


def calib(b: pd.DataFrame, edges=(0, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95, .99, 1.0)) -> list[dict]:
    res = b[b.resolved]
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        x = res[(res.p >= lo) & (res.p < hi)]
        if len(x) == 0:
            continue
        g = x.groupby("unit").agg(w=("win", "sum"), p=("p", "sum"), n=("win", "size"), pl=("pnl", "sum"))
        rng = np.random.default_rng(2)
        bw = []
        for _ in range(300):
            i = rng.integers(0, len(g), len(g))
            bw.append((g.w.to_numpy()[i].sum() - g.p.to_numpy()[i].sum()) / g.n.to_numpy()[i].sum())
        out.append({"lo": lo, "hi": hi, "n": int(len(x)), "units": int(len(g)), "avg_price": float(x.p.mean()),
                    "win_rate": float(x.win.mean()), "edge": float(x.win.mean() - x.p.mean()),
                    "edge_ci": [float(np.percentile(bw, 2.5)), float(np.percentile(bw, 97.5))],
                    "roi": float(x.pnl.mean())})
    return out


def truth(d: Data) -> pd.DataFrame:
    """unit -> the outcome that won and the day it resolved (voids and open markets left out)."""
    rows = []
    for u in d.units.itertuples():
        if u.unit.startswith("M:"):
            m = d.meta.get(u.markets[0]["market_id"])
            if not m or m["payout_yes"] not in (0.0, 1.0) or list(u.outcomes) != ["Yes", "No"]:
                continue
            rows.append({"unit": u.unit, "winner": "Yes" if m["payout_yes"] == 1.0 else "No", "close_day": m["close_day"]})
        else:
            wins = [(mk["outcome"], d.meta[mk["market_id"]]["close_day"]) for mk in u.markets
                    if d.meta.get(mk["market_id"], {}).get("payout_yes") == 1.0]
            if len(wins) == 1:
                rows.append({"unit": u.unit, "winner": wins[0][0], "close_day": wins[0][1]})
    t = pd.DataFrame(rows).dropna()
    t["resolved_day"] = pd.to_datetime(t.close_day.astype(int) * 86400, unit="s").dt.strftime("%Y-%m-%d")
    return t


def main() -> int:
    w, out_path = Path(sys.argv[1]), Path(sys.argv[2])
    d = Data(w)
    if out_path.name == "truth.json":
        truth(d).to_json(out_path, orient="records")
        return 0
    uni = duckdb.connect().execute(f"SELECT market_id, day FROM '{w}/universe100.parquet'").df()
    d.live_markets = defaultdict(set)
    for r in uni.itertuples():
        d.live_markets[int(r.day) + 1].add(r.market_id)
    strategies = ["haiku", "haiku_mention", "anti", "rule_sq", "rule_no", "favorite", "fav_sq"]
    results, bets_all = {}, {}
    for s in strategies:
        for rule in RULES:
            b = make_bets(s, rule, d)
            if b.empty:
                continue
            b = settle(b)
            bets_all[(s, rule)] = b
            seismo = (s, rule) in (("haiku", "daily"), ("haiku", "join"), ("rule_no", "daily"))
            acct = account_curve(b, d, attribute=seismo)
            res = {"summary": summarize(b, acct)}
            for cm in (0.0, 2.0):
                res[f"summary_cost_x{cm:g}"] = summarize(settle(b, cm), None)
            step = max(1, len(acct) // 500)
            idx = list(range(0, len(acct), step)) + [len(acct) - 1]
            res["curve"] = {"day": acct.day.iloc[idx].tolist(),
                            "equity": [round(float(x), 3) for x in acct.equity.iloc[idx]],
                            "flat_pnl": [round(float(x), 3) for x in acct.flat_pnl.iloc[idx]],
                            "open": acct.open.iloc[idx].tolist()}
            res["calibration"] = calib(b)
            if seismo:
                fc, tu = acct.attrs["flat_change"], acct.attrs["top_unit"]
                qs = dict(zip(b.unit, b.unit_q))
                days = sorted(fc)
                res["seismo"] = {"day": days, "chg": [round(fc[t], 4) for t in days],
                                 "top": {str(t): {"unit": tu[t][0], "chg": round(tu[t][1], 4), "q": qs.get(tu[t][0])}
                                         for t in days if t in tu and abs(fc[t]) >= 1.0}}
            results[f"{s}/{rule}"] = res
            sm = res["summary"]
            print(f"{s:14s} {rule:6s} bets {sm['bets']:6d} res {sm.get('resolved', 0):6d} win {sm.get('win_rate') or 0:.3f} "
                  f"avg p {sm.get('avg_price') or 0:.3f} roi {sm.get('roi', 0):+.4f} "
                  f"[{sm.get('roi_ci', [0, 0])[0]:+.3f},{sm.get('roi_ci', [0, 0])[1]:+.3f}] "
                  f"ann {sm.get('ann_return_on_capital') or 0:+.3f} $100->{sm.get('acct_end', 0):.1f} "
                  f"maxDD {sm.get('max_dd', 0):+.3f} flat {sm.get('flat_pnl', 0):+.1f}", flush=True)
    # robustness: the same decisions, filled a day later (the next day's VWAP)
    for s in ("haiku", "rule_sq", "favorite", "fav_sq"):
        for rule in ("join", "daily", "t7"):
            b = make_bets(s, rule, d, lag=1)
            if b.empty:
                continue
            b = settle(b)
            results[f"{s}/{rule}/lag1"] = {"summary": summarize(b, None)}
            sm = results[f"{s}/{rule}/lag1"]["summary"]
            print(f"{s:14s} {rule:6s} lag1 bets {sm['bets']:6d} win {sm.get('win_rate') or 0:.3f} avg p {sm.get('avg_price') or 0:.3f} "
                  f"roi {sm.get('roi', 0):+.4f} [{sm.get('roi_ci', [0, 0])[0]:+.3f},{sm.get('roi_ci', [0, 0])[1]:+.3f}]", flush=True)
    # save the bets for the page and for audits
    allb = pd.concat([b.assign(strategy=s, rule=r) for (s, r), b in bets_all.items()], ignore_index=True)
    allb.to_parquet(w / "bets.parquet", index=False)
    out_path.write_text(json.dumps(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
