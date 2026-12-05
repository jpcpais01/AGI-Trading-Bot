"""The market-day panel every idea in this hunt is tested on.

One row per market and day it sits in the daily top 300 by trailing 7-day volume (ranked on volume through day d-1,
traded on day d, like the baseline's top 100). Prices follow the baseline's timing exactly (backtest.py): decide at
21:00 UTC on day d from the VWAP of that day's fills before 21:00 (else an earlier mark, up to 3 days old); fill on
that evening's fills after 21:00 (else the next day's VWAP, up to 3 days on); days with under $100 traded do not
count. Features only use what is known at 21:00 on day d.

Usage: python -I panel.py WORKDIR   (writes WORKDIR/panel.parquet and WORKDIR/prices.npz-style cache prices.pkl)
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "nothing_ever_happens"))
sys.path.insert(0, str(HERE.parent / "fade_vs_ride"))
import backtest as B  # noqa: E402
import categorize as C  # noqa: E402


def load_meta(w: Path) -> pd.DataFrame:
    gm = pd.read_parquet(w / "gamma/markets.parquet")
    em = pd.read_parquet(w / "gamma/event_markets.parquet")
    lab = pd.read_parquet(w / "market_labels.parquet")
    lab["market_id"] = lab.market_id.astype(str)
    gm["market_id"] = gm.market_id.astype(str)
    n_ev = em.groupby("event_id").market_id.nunique()
    n_gm = gm.groupby("event_id").market_id.nunique()
    rows = []
    labd = lab.set_index("market_id")
    for r in gm.itertuples():
        tags = json.loads(r.tag_slugs or "[]")
        sports = r.sports_market_type is not None and not pd.isna(r.sports_market_type)
        try:
            outs = json.loads(r.outcomes) if isinstance(r.outcomes, str) else []
        except ValueError:
            outs = []
        nev = int(n_ev.get(r.event_id, n_gm.get(r.event_id, 1)))
        if r.market_id in labd.index:
            area, mtype = labd.at[r.market_id, "area"], labd.at[r.market_id, "mtype"]
        else:
            tag_text = " ".join(tags) + " " + (r.series_slug if isinstance(r.series_slug, str) else "")
            area = C.area(tag_text, r.question, r.category if isinstance(r.category, str) else None)
            mtype = C.market_type(r.question, nev, bool(r.neg_risk), r.sports_market_type if isinstance(r.sports_market_type, str) else None, outs)
        closed = bool(r.closed)
        rows.append({"market_id": r.market_id, "event_id": str(r.event_id), "question": r.question,
                     "event_title": r.event_title, "outcomes": "|".join(map(str, outs)),
                     "yesno": [o.lower() for o in outs] == ["yes", "no"], "group_item": r.group_item_title,
                     "neg_risk": bool(r.neg_risk), "n_event": nev, "area": area, "mtype": mtype,
                     "fee": B.fee_rate(tags, sports), "end_day": B.to_day(r.end_date),
                     "created_day": B.to_day(r.created_at),
                     "close_ts": B.to_epoch(r.closed_time) if closed else None,
                     "close_day": B.to_day(r.closed_time) if closed else None,
                     "payout_yes": B.payout_yes(closed, r.outcome_prices), "series": r.series_slug,
                     "tags": " ".join(tags)})
    return pd.DataFrame(rows)


def load_prices(w: Path, mids: list[str]) -> dict:
    con = duckdb.connect()
    dm = con.execute(f"""SELECT market_id, day, vwap, usd, vwap_late, usd_late, lo, hi
                         FROM '{w}/daily_market_v2.parquet' WHERE market_id IN (SELECT unnest(?))
                         ORDER BY market_id, day""", [mids]).df()
    dm = dm[dm.usd >= B.MIN_DAY_USD].copy()
    early_usd = dm.usd - dm.usd_late
    dm["early"] = np.where(early_usd >= B.MIN_LATE_USD,
                           (dm.vwap * dm.usd - dm.vwap_late.fillna(0) * dm.usd_late) / early_usd.where(early_usd > 1e-6, 1),
                           np.nan)
    dm["early"] = dm.early.clip(0.0005, 0.9995)
    good = dm.usd_late >= B.MIN_LATE_USD
    dm["late"] = np.where(good, dm.vwap_late, np.nan)
    dm["px"] = np.where(good, dm.vwap_late, dm.vwap)
    px = {}
    for mid, g in dm.groupby("market_id", sort=False):
        px[mid] = {k: g[k].to_numpy(np.float64) for k in ("px", "early", "late", "vwap", "usd", "lo", "hi")}
        px[mid]["day"] = g.day.to_numpy(np.int32)
    return px


def decision_prices(s: dict, days: np.ndarray, stale: int = 3) -> np.ndarray:
    """YES price a 21:00 decision on each day can see (backtest.Data.price_at_decision, vectorised)."""
    dd, early, pxv = s["day"], s["early"], s["px"]
    out = np.full(len(days), np.nan)
    i = np.searchsorted(dd, days, side="left")
    same = (i < len(dd)) & (dd[np.minimum(i, len(dd) - 1)] == days)
    e = np.where(same, early[np.minimum(i, len(dd) - 1)], np.nan)
    out = e.copy()
    # else the latest mark on a day <= d-1, at most `stale` days old
    j = np.searchsorted(dd, days - 1, side="right") - 1
    okj = (j >= 0)
    jj = np.maximum(j, 0)
    prev = np.where(okj & ((days - 1) - dd[jj] <= stale), pxv[jj], np.nan)
    out = np.where(np.isnan(out), prev, out)
    return out


def fills(s: dict, days: np.ndarray, lag: int, wait: int = 3) -> tuple[np.ndarray, np.ndarray]:
    dd, late, vwap = s["day"], s["late"], s["vwap"]
    n = len(dd)
    py, fd = np.full(len(days), np.nan), np.full(len(days), -1, dtype=np.int64)
    if lag == 0:
        i = np.searchsorted(dd, days, side="left")
        ii = np.minimum(i, n - 1)
        same = (i < n) & (dd[ii] == days) & ~np.isnan(late[ii])
        py = np.where(same, late[ii], py)
        fd = np.where(same, days, fd)
    j = np.searchsorted(dd, days + 1, side="left")
    jj = np.minimum(j, n - 1)
    ok = (j < n) & (dd[jj] - days <= wait) & np.isnan(py)
    py = np.where(ok, vwap[jj], py)
    fd = np.where(ok, dd[jj], fd)
    return py, fd


def window_marks(s: dict, days: np.ndarray, back: int) -> tuple[np.ndarray, np.ndarray]:
    """Max and min of the daily marks over days d-back .. d-1 (nan if none)."""
    dd, pxv = s["day"], s["px"]
    hi, lo = np.full(len(days), np.nan), np.full(len(days), np.nan)
    a = np.searchsorted(dd, days - back, side="left")
    b = np.searchsorted(dd, days, side="left")
    for k in range(len(days)):
        if b[k] > a[k]:
            seg = pxv[a[k]:b[k]]
            hi[k], lo[k] = seg.max(), seg.min()
    return hi, lo


def main() -> int:
    w = Path(sys.argv[1])
    con = duckdb.connect()
    top = con.execute(f"SELECT market_id, day + 1 AS day, vol7, rk FROM '{w}/top300.parquet' "
                      f"WHERE day <= {B.LAST_DATA_DAY} AND vol7 >= 5000").df()
    top["market_id"] = top.market_id.astype(str)
    meta = load_meta(w)
    print(f"meta {len(meta):,} markets; universe rows {len(top):,}", flush=True)
    px = load_prices(w, sorted(set(top.market_id)))
    print(f"prices for {len(px):,} markets", flush=True)
    m = meta.set_index("market_id")
    out = []
    for mid, g in top.groupby("market_id", sort=False):
        s = px.get(mid)
        if s is None or mid not in m.index:
            continue
        days = g.day.to_numpy(np.int64)
        pdec = decision_prices(s, days)
        f0, d0 = fills(s, days, 0)
        f1, d1 = fills(s, days, 1)
        p1 = decision_prices(s, days - 1)
        p3 = decision_prices(s, days - 3)
        p7 = decision_prices(s, days - 7)
        hi7, lo7 = window_marks(s, days, 7)
        first_day = int(s["day"][0])
        out.append(pd.DataFrame({"market_id": mid, "day": days, "vol7": g.vol7.to_numpy(), "rk": g.rk.to_numpy(),
                                 "p_dec": pdec, "f0": f0, "f0_day": d0, "f1": f1, "f1_day": d1, "p1": p1, "p3": p3,
                                 "p7": p7, "hi7": hi7, "lo7": lo7, "first_day": first_day}))
    p = pd.concat(out, ignore_index=True)
    p = p.merge(meta, on="market_id", how="left")
    dec_ts = p.day * 86400 + B.DECISION_SECOND
    p["open_at_dec"] = p.close_ts.isna() | (p.close_ts > dec_ts)
    p["te"] = p.end_day - p.day
    p["age"] = p.day - p.first_day
    last = {mid: float(s["px"][-1]) for mid, s in px.items()}
    p["last_yes"] = p.market_id.map(last)
    p.to_parquet(w / "panel.parquet")
    with open(w / "prices.pkl", "wb") as f:
        pickle.dump(px, f)
    print(f"panel {len(p):,} rows, {p.market_id.nunique():,} markets -> {w / 'panel.parquet'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
