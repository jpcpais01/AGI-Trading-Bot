"""Round 42 (PREREGISTRATION.md): the deadline effect on fresh data (deadlines 2026-10-05 to 2026-12-04).

Polymarket's public search for closed events matching "by"; Yes/No markets with "by"/"before" in the question, $100k+
traded, not matches, prices or thresholds; decision 14 days before the scheduled end's date at the last point before
21:00 UTC, fill = the mean of that evening's points; the favourite at 80-99c.

Usage: python -I fresh_deadline.py OUTDIR
"""
from __future__ import annotations

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
_argv, sys.argv = sys.argv, sys.argv[:2]
from fresh_words import D0, D1, HIST, ci, day_of, get  # noqa: E402
sys.argv = _argv

SEARCH = ("https://gamma-api.polymarket.com/public-search?q=by&events_status=closed&limit_per_type=50&page={}"
          "&sort=end_date&ascending=false")
DEADLINE = re.compile(r"\b(by|before)\b", re.I)
EXCL = re.compile(r"\b(say|says|mention|mentions)\b|temperature|up or down|price|above|below|between|\$[0-9]| vs\.? |"
                  r" beat ", re.I)
LEAD, MIN_VOL, FEE, HALF = 14, 100_000, 0.01, 0.005


def markets() -> pd.DataFrame:
    rows, page = [], 1
    while page < 150:
        d = get(SEARCH.format(page))
        ev = (d or {}).get("events") or []
        if not ev:
            break
        for e in ev:
            for m in e.get("markets") or []:
                q = m.get("question") or ""
                if not DEADLINE.search(q) or EXCL.search(q):
                    continue
                try:
                    tok = json.loads(m.get("clobTokenIds") or "[]")
                    px = [float(x) for x in json.loads(m.get("outcomePrices") or "[]")]
                    outs = json.loads(m.get("outcomes") or "[]")
                except (json.JSONDecodeError, ValueError):
                    continue
                if len(tok) != 2 or len(px) != 2 or outs != ["Yes", "No"] or not m.get("endDate"):
                    continue
                rows.append({"market_id": str(m.get("id")), "event_id": str(e.get("id")), "question": q,
                             "end_date": m.get("endDate"), "closed": bool(m.get("closed")),
                             "volume": float(m.get("volumeNum") or m.get("volume") or 0), "yes_token": tok[0],
                             "y": px[0], "n": px[1]})
        ends = [day_of(e["endDate"]) for e in ev if e.get("endDate")]
        if ends and max(ends) < D0:
            break
        page += 1
    m = pd.DataFrame(rows).drop_duplicates("market_id")
    m["target"] = m.end_date.map(day_of)
    paid_y = (m.y >= 0.98) & (m.n <= 0.02) & m.closed
    paid_n = (m.y <= 0.02) & (m.n >= 0.98) & m.closed
    m["payout_yes"] = np.where(paid_y, 1.0, np.where(paid_n, 0.0, np.nan))
    print(f"search pages read {page}; deadline markets found {len(m):,}")
    return m[(m.target >= D0) & (m.target <= D1) & m.payout_yes.notna() & (m.volume >= MIN_VOL)].reset_index(drop=True)


def prices(r) -> tuple[float, float]:
    dday = int(r.target) - LEAD
    h = get(HIST.format(r.yes_token, (dday - 1) * 86400, (dday + 1) * 86400)) or {}
    pts = pd.DataFrame(h.get("history") or [], columns=["t", "p"])
    if pts.empty:
        return np.nan, np.nan
    cut = dday * 86400 + 21 * 3600
    before = pts[pts.t < cut]
    evening = pts[(pts.t >= cut) & (pts.t < (dday + 1) * 86400)]
    return (float(before.p.iloc[-1]) if len(before) else np.nan,
            float(evening.p.mean()) if len(evening) else np.nan)


def line(label: str, b: pd.DataFrame) -> str:
    if b.empty:
        return f"{label}: no bets"
    lo, hi = ci(b)
    return (f"{label}: {len(b)} bets in {b.event_id.nunique()} events, lost {int((b.payout_side < 0.5).sum())}, "
            f"paid {100 * b.p.mean():.1f}c, {100 * b.pnl.mean():+.2f}c per $1 [{100 * lo:+.2f}, {100 * hi:+.2f}]")


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    m = markets()
    print(f"resolved, deadline 2026-10-05..2026-12-04, ${MIN_VOL:,.0f}+ traded: {len(m):,} in {m.event_id.nunique():,} events")
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(prices, m.itertuples()))
    m["p_dec"], m["fill"] = [r[0] for r in res], [r[1] for r in res]
    m.to_json(out / "fresh_deadline_markets.json", orient="records")
    d = m[m.p_dec.notna() & m.fill.notna()]
    print(f"priced {LEAD} days before the deadline (a point before 21:00 and points that evening): {len(d):,}")
    b = d[((d.p_dec >= 0.80) & (d.p_dec <= 0.99)) | ((d.p_dec >= 0.01) & (d.p_dec <= 0.20))].copy()
    b["side"] = np.where(b.p_dec >= 0.5, "YES", "NO")
    b["p"] = np.where(b.side == "YES", b.fill, 1 - b.fill)
    b = b[(b.p > 0.005) & (b.p < 0.995)].copy()
    b["pe"] = b.p + HALF + FEE * b.p * (1 - b.p)
    b["payout_side"] = np.where(b.side == "YES", b.payout_yes, 1 - b.payout_yes)
    b["pnl"] = b.payout_side / b.pe - 1
    b.to_csv(out / "fresh_deadline_bets.csv", index=False)
    print(line("R42 the favourite at 80-99c, 14 days out", b))
    for k in ("YES", "NO"):
        print("   " + line(f"{k} favourites", b[b.side == k]))
    y, n = b[b.side == "YES"], b[b.side == "NO"]
    if len(y) and len(n):
        print(f"   Yes minus No favourites: {100 * (y.pnl.mean() - n.pnl.mean()):+.2f}c per $1")
    one = b.sort_values("volume", ascending=False).groupby("event_id").head(1)
    print("   " + line("one bet per event", one))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
