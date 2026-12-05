"""Round 21 (PREREGISTRATION.md): daily temperature markets ("Highest temperature in <city> on <date>?").

Every bucket market from the dataset's metadata, priced from the daily fills: decide at 21:00 UTC the day before the
target day on that day's VWAP before 21:00 ($100+, else the last $100+ day up to 3 days back), fill on that evening's
VWAP after 21:00 ($100+), else no bet; half a tick plus the taker fee from 2026-03-30.

Usage: python -I round21.py W     (W/wallets/hf_markets.parquet from get_big_fills.py, W/daily_market_v2.parquet)
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "nothing_ever_happens"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest as B  # noqa: E402
import hunt  # noqa: E402
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402
from wallets import payout_yes  # noqa: E402

WX_HOLD = 20543                       # 2026-03-31: temperature markets' development = target days up to it
EAST = {"Tokyo", "Seoul", "Seoul (Incheon)", "Busan", "Wellington"}   # UTC+9 and beyond
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                      "September", "October", "November", "December"], start=1)}
COLS = ["market_id", "side", "xday", "dday", "p", "pe", "payout_side", "resolved", "close_day", "frac",
        "half_spread", "fee", "event_id", "pnl"]


def con3() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'; SET threads=3;")
    return con


def markets(w: Path, where: str) -> pd.DataFrame:
    m = con3().execute(f"""SELECT market_id, question, event_id, event_title, end_date, closed, outcome_prices, volume
        FROM read_parquet('{w}/wallets/hf_markets.parquet') WHERE {where}""").df()
    m["market_id"] = m.market_id.astype(str)
    m["event_id"] = m.event_id.astype(str)
    m["payout_yes"] = payout_yes(m.outcome_prices, m.closed)
    e = pd.to_datetime(m.end_date, utc=True)
    m["target"] = np.floor((e - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds() / 86400)
    m = m[m.payout_yes.notna() & m.target.notna()].copy()
    m["target"] = m.target.astype(int)
    m["end_month"], m["end_dom"] = e.dt.month[m.index], e.dt.day[m.index]
    return m.drop_duplicates("market_id").reset_index(drop=True)


def daily(w: Path, ids: list[str], d0: int, d1: int) -> pd.DataFrame:
    con = con3()
    con.register("ids", pd.DataFrame({"market_id": ids}))
    return con.execute(f"""SELECT d.market_id, d.day, d.usd, d.vwap, d.vwap_late, d.usd_late
        FROM read_parquet('{w}/daily_market_v2.parquet') d JOIN ids USING (market_id)
        WHERE d.day BETWEEN {d0} AND {d1}""").df()


def decide(m: pd.DataFrame, dm: pd.DataFrame, lead: int = 1) -> pd.DataFrame:
    """p_dec (before 21:00 on the decision day, else the last $100+ day up to 3 back) and the evening fill (may be
    missing) for every market priced on the decision day = target - lead."""
    m = m.assign(dday=m.target - lead)
    dm = dm.copy()
    dm["usd_late"] = dm.usd_late.fillna(0.0)
    dm["usd_e"] = dm.usd - dm.usd_late
    dm["vwap_e"] = (dm.vwap * dm.usd - dm.vwap_late.fillna(0) * dm.usd_late) / dm.usd_e.where(dm.usd_e > 0)
    x = m[["market_id", "dday"]].merge(dm, on="market_id")
    same = x[x.day == x.dday].set_index("market_id")
    prev = x[(x.day < x.dday) & (x.day >= x.dday - 3) & (x.usd >= 100)].sort_values("day").groupby("market_id").last()
    out = m.set_index("market_id")
    p_dec = same.vwap_e.where(same.usd_e >= 100).reindex(out.index)
    out["p_dec"] = p_dec.fillna(prev.vwap.reindex(out.index))
    out["fill"] = same.vwap_late.where(same.usd_late >= 100).reindex(out.index)
    out["fill_usd"] = same.usd_late.reindex(out.index)
    return out[out.p_dec.notna()].reset_index()


def settle(b: pd.DataFrame, fee_rate: float, cost: float = 1.0) -> pd.DataFrame:
    b = b[b.fill.notna()].copy()
    b["p"] = np.where(b.side == "YES", b.fill, 1 - b.fill)
    b = b[(b.p > 0.005) & (b.p < 0.995)].copy()
    b["xday"] = b.dday
    b["half_spread"] = np.where((b.p >= 0.04) & (b.p <= 0.96), 0.005, 0.0005)
    b["fee"] = fee_rate
    feec = np.where(b.xday >= B.FEE_START_DAY, b.fee, 0.0) * b.p * (1 - b.p)
    b["pe"] = b.p + cost * (b.half_spread + feec)
    b["payout_side"] = np.where(b.side == "YES", b.payout_yes, 1 - b.payout_yes)
    b["resolved"] = True
    b["close_day"] = b.target + 1
    b["pnl"] = b.payout_side / b.pe - 1
    b["win"] = (b.payout_side >= 0.999).astype(float)
    b["hold_days"] = (b.close_day - b.xday).clip(lower=1)
    return b


def stats_split(h: Hunt, b: pd.DataFrame, split: int) -> dict:
    old = hunt.HOLD
    hunt.HOLD = split
    try:
        return h.stats(b)
    finally:
        hunt.HOLD = old


def passes(s: dict) -> bool:
    return bool(s.get("dev_n", 0) >= 50 and s["dev"] > 0 and s["dev_lo"] > 0 and s["hold_"] > 0)


def combined(h: Hunt) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The crowd rule + "which one?" favourites (held), and the cash sleeve (sold to fund), as in final.py."""
    p = h.p
    i9 = h.bets(p[p.nonsport & ~p.game & (p.p_fav >= 0.97) & (p.p_fav < 0.999) & (p.te >= 8) & (p.te <= 30)]
                .assign(side=lambda c: c.fav_side), label="I9").assign(frac=0.10)
    base = h.base.copy()
    base["half_spread"] = np.where((base.p >= 0.04) & (base.p <= 0.96), 0.005, 0.0005)
    if "fee" not in base:
        base["fee"] = 0.0
    wo = h.bets(p[(p.mtype == "Multi-outcome") & (p.rk <= 100) & (p.vol7 >= 10_000) & (p.p_fav >= 0.90)
                  & (p.p_fav < 0.97) & (p.te >= 8) & (p.te <= 30)].assign(side=lambda c: c.fav_side), label="which")
    wo = wo[~wo.market_id.isin(set(base.market_id))].copy()
    wo["frac"] = np.where(wo.side == "YES", 0.10, 0.05)
    return pd.concat([base[COLS], wo[COLS]], ignore_index=True), i9


def account_line(h: Hunt, label: str, base: pd.DataFrame, i9: pd.DataFrame) -> str:
    out = [label]
    for wname, t0 in (("whole", None), ("holdout", HOLD + 1)):
        bb = base if t0 is None else base[base.dday >= t0]
        ss = i9 if t0 is None else i9[i9.dday >= t0]
        a, _ = two_sleeves(h, bb, ss, 0.10, t0=t0)
        m = h.money(a)
        out.append(f"{wname} ${m['end']:.1f} ({100 * m['max_dd']:+.1f}%)")
    return " | ".join(out)


def main() -> int:
    w = Path(sys.argv[1])
    m = markets(w, "regexp_matches(lower(question), '(highest|lowest) temperature in ')")
    q = m.question.str.extract(r" on ([A-Z][a-z]+) (\d{1,2})\??\s*$")
    ok = (q[0].map(MONTHS) == m.end_month) & (pd.to_numeric(q[1], errors="coerce") == m.end_dom)
    print(f"temperature bucket markets resolved: {len(m):,}; date in the question = scheduled end: {int(ok.sum()):,}")
    m = m[ok].copy()
    m["city"] = m.event_title.str.extract(r"(?i)temperature in (.+?) on ")[0]
    nb = m.groupby("event_id").market_id.transform("size")
    m = m[nb >= 3].copy()
    print(f"events with 3+ buckets: {m.event_id.nunique():,} ({len(m):,} buckets), target days "
          f"{pd.Timestamp(int(m.target.min()) * 86400, unit='s').date()}..{pd.Timestamp(int(m.target.max()) * 86400, unit='s').date()}")
    dm = daily(w, m.market_id.tolist(), int(m.target.min()) - 6, int(m.target.max()))
    d = decide(m, dm, 1)
    print(f"buckets priced the day before: {len(d):,} in {d.event_id.nunique():,} events; with an evening fill: "
          f"{int(d.fill.notna().sum()):,}")
    h = Hunt(w)
    fee = 0.01

    # R21-a: the favourite bucket
    fav = d.loc[d.groupby("event_id").p_dec.idxmax()].copy()
    fav = fav[(fav.p_dec >= 0.25) & (fav.p_dec <= 0.95)].assign(side="YES")
    a = settle(fav, fee)
    # R21-b: No on the longshot buckets
    ls = d[(d.p_dec >= 0.03) & (d.p_dec <= 0.15)].assign(side="NO")
    b = settle(ls, fee)
    res = {}
    for lab, x in (("R21-a favourite bucket 25-95c", a), ("R21-b No on 3-15c buckets", b)):
        s = stats_split(h, x, WX_HOLD)
        res[lab] = (x, s)
        print(h.fmt(lab, s, 32) + f"  -> {'PASS' if passes(s) else 'fail'}")
        print(f"   won {100 * x.win.mean():.1f}% at {100 * x.p.mean():.1f}c paid (cost {100 * (x.pe - x.p).mean():.2f}c)")
    print("\nchecks (development = target days up to 2026-03-31)")
    for lab, x, side in (("R21-a", fav, "YES"), ("R21-b", ls, "NO")):
        base = settle(x, fee)
        bands = ((0.25, 0.4), (0.4, 0.55), (0.55, 0.7), (0.7, 0.85), (0.85, 0.96)) if side == "YES" else \
            ((0.85, 0.9), (0.9, 0.94), (0.94, 0.98))
        for lo, hi in bands:
            g = base[(base.p >= lo) & (base.p < hi)]
            print("   " + h.fmt(f"{lab} paid {100 * lo:.0f}-{100 * hi:.0f}c", stats_split(h, g, WX_HOLD), 29))
        print("   " + h.fmt(f"{lab} costs x2", stats_split(h, settle(x, fee, 2.0), WX_HOLD), 29))
        print("   " + h.fmt(f"{lab} fee rate 0.05", stats_split(h, settle(x, 0.05), WX_HOLD), 29))
        print("   " + h.fmt(f"{lab} without UTC+9 and beyond", stats_split(h, base[~base.city.isin(EAST)], WX_HOLD), 29))

    # the pre-registered account test, reported whether or not a rule passed
    both, i9 = combined(h)
    print("\naccount (crowd rule + which one + cash sleeve; whole / hunt holdout from Aug 2025)")
    print("   " + account_line(h, "without temperature bets", both, i9))
    for lab, (x, s) in res.items():
        top = x.sort_values(["xday", "fill_usd"], ascending=[True, False]).groupby("xday").head(5).copy()
        top["frac"] = 0.02
        top["event_id"] = top.event_id.astype(str)
        tag = "PASSED" if passes(s) else "failed, for the record"
        print("   " + account_line(h, f"+ {lab.split()[0]} (5 a day, 2% each; {tag})",
                                   pd.concat([both, top[COLS]], ignore_index=True), i9))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
