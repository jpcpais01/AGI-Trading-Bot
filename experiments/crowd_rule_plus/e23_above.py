"""E23: does the overnight favourite's edge show up in a second family of daily crypto markets? "<Coin> above ___ on
<date>?" (the price at 12 PM ET that day above $K; gamma events from fetch_above_events.py). Same engine: decide at
21:00 UTC on the day's early VWAP, fill on the evening's VWAP; buy the favourite once per market, hold to the end.
Usage: python -I e23_above.py <above_events.jsonl> <touch_events.jsonl>"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402
import sleeve as Sv  # noqa: E402
import wide as W  # noqa: E402

HERE = Path(__file__).resolve().parent


def markets(path):
    rows = []
    for line in open(path):
        e = json.loads(line)
        for m in e.get("markets", []):
            end_ts, created_ts = W.ts_of(m.get("endDate") or e.get("endDate")), W.ts_of(m.get("createdAt"))
            if np.isnan(end_ts) or np.isnan(created_ts):
                continue
            try:
                op = [float(x) for x in json.loads(m.get("outcomePrices") or "[]")]
            except (ValueError, TypeError):
                op = []
            pay = op[0] if (m.get("closed") and len(op) == 2 and op[0] in (0.0, 1.0, 0.5)) else np.nan
            fs = m.get("feeSchedule") or {}
            rows.append(dict(market_id=str(m["id"]), event_id=str(e["id"]), title=e["title"], question=m.get("question") or "",
                             kind="above daily", end_ts=end_ts, created_ts=created_ts, w0=created_ts,
                             close_ts=W.ts_of(m.get("closedTime")) if m.get("closed") else np.nan, payout_yes=pay,
                             fee_rate=float(fs.get("rate", 0.0)) if m.get("feesEnabled") else 0.0))
    return pd.DataFrame(rows).drop_duplicates("market_id").reset_index(drop=True)


def show(label, b, width=40):
    if len(b) == 0:
        print(f"  {label:<{width}} no bets"); return
    lo, hi = H.ci(b)
    print(f"  {label:<{width}} {len(b):>5} bets {100 * b.pnl.mean():+6.2f}c (95% {100 * lo:+.2f} to {100 * hi:+.2f})  lost {int(b.lost.sum())}  avg {100 * b.p.mean():.1f}c  held {b.hold.mean():.1f}d", flush=True)


def main():
    mk = markets(sys.argv[1])
    print(f"{len(mk):,} markets in {mk.event_id.nunique():,} events; closed with an outcome: {int(mk.payout_yes.notna().sum()):,}")
    ha = W.hist(mk)
    c = ha.candidates()
    c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
    c["q"] = pd.to_datetime(c.day * 86400, unit="s").dt.to_period("Q").astype(str)
    print("FAVOURITE, FIRST DAY PER MARKET IN THE BAND (decided at 21:00 UTC, held to 12 PM ET)")
    keep = {}
    for lo_, hi_ in ((0.80, 0.90), (0.90, 0.95), (0.95, 0.97), (0.97, 0.99), (0.99, 0.999)):
        m = (c.pf >= lo_) & (c.pf < hi_)
        b = H.bets(ha, c[m], c.fav[m])
        show(f"{lo_:.2f}-{hi_:.2f}", b)
        if lo_ >= 0.97:
            keep[lo_] = b
            for k, g in b.groupby("q"):
                show(f"    {k}", g)
            show("    held under 1 day", b[b.te <= 1])
    A = pd.concat(keep.values(), ignore_index=True)
    show("97-99.9c together", A)
    # the account: the touch markets' overnight favourites (E22) plus these, 5% a bet, a night capped at 10%
    mw = W.markets(Path(sys.argv[2]))
    hw = W.hist(mw)
    cw = pd.read_parquet(HERE / "wide_cands.parquet")
    cw["fav"] = np.where(cw.p_yes >= 0.5, "YES", "NO"); cw["pf"] = np.maximum(cw.p_yes, 1 - cw.p_yes)
    mm = (cw.kind == "daily") & (cw.pf >= 0.97) & (cw.pf < 0.999)
    N = H.bets(hw, cw[mm], cw.fav[mm])
    h = H.Hist(max_rank=300)
    h.px.update(hw.px); h.px.update(ha.px)
    V = pd.read_pickle(HERE / "e15_variants.pkl")
    full = V["rule + crypto + multi"]
    RM = full[full.eng != "crypto model"].reset_index(drop=True)
    cc = pd.read_parquet(HERE / "cands300.parquet")
    cc["fav"] = np.where(cc.p_yes >= 0.5, "YES", "NO"); cc["pf"] = np.maximum(cc.p_yes, 1 - cc.p_yes)
    S = ~cc.mtype.isin(["Match winner", "Spread & total"]) & (cc.te >= 8) & (cc.te <= 30) & (cc.pf >= .97) & (cc.pf < .999)
    sl = H.bets(h, cc[S], cc.fav[S])
    sl = sl[~sl.market_id.isin(set(RM.market_id))].reset_index(drop=True)
    used = set(RM.market_id) | set(sl.market_id)
    NA = pd.concat([N, A], ignore_index=True)
    NA = NA[~NA.market_id.isin(used)].reset_index(drop=True)
    N2 = N[~N.market_id.isin(used)].reset_index(drop=True)
    A2 = A[~A.market_id.isin(used)].reset_index(drop=True)
    D26 = H.day_of("2026-01-01")
    print("\n$100 ACCOUNT on top of the recommended rule: whole period | entries from 1 Jan 2026")
    for lab, night, kw in (("recommended", None, {}),
                           ("+ touch overnight, 5%, cap 10% a night", N2, dict(night_st=0.05, night_sells=True, night_cap=0.10)),
                           ("+ above overnight, 5%, cap 10% a night", A2, dict(night_st=0.05, night_sells=True, night_cap=0.10)),
                           ("+ both, 5%, cap 10% a night", NA, dict(night_st=0.05, night_sells=True, night_cap=0.10)),
                           ("+ both, 5%, cap 15% a night", NA, dict(night_st=0.05, night_sells=True, night_cap=0.15)),
                           ("+ both, 2%, cap 10% a night", NA, dict(night_st=0.02, night_sells=True, night_cap=0.10))):
        out = []
        for d0 in (None, D26):
            m_ = RM if d0 is None else RM[RM.day >= d0]
            n_ = None if night is None else (night if d0 is None else night[night.day >= d0])
            s_ = sl if d0 is None else sl[sl.day >= d0]
            r = H.money(Sv.account3(h, m_, n_, s_, d0=d0, **kw))
            out.append(f"${r['end']} ({100 * r['dd']:.0f}%)")
        print(f"  {lab:<44} " + " | ".join(out), flush=True)


if __name__ == "__main__":
    main()
