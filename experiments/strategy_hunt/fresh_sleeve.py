"""Round 45 (PREREGISTRATION.md): the certainty rent on fresh data (end dates 2026-10-05 to 2026-12-04).

Gamma's /markets listing of closed markets with $100k+ traded, week by week; Yes/No, resolved, not matches, prices,
thresholds or sports words; decision 14 days before the scheduled end's date (last price-history point before 21:00
UTC), fill = the mean of that evening's points; the favourite at 97-99.9c, held to resolution.

Usage: python -I fresh_sleeve.py OUTDIR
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
from fresh_words import D0, D1, ci, day_of, get  # noqa: E402
from fresh_deadline import line, prices  # noqa: E402
sys.argv = _argv

LIST = ("https://gamma-api.polymarket.com/markets?closed=true&end_date_min={}&end_date_max={}&volume_num_min=100000"
        "&limit=100&offset={}")
EXCL = re.compile(r"\b(say|says|mention|mentions)\b|temperature|up or down|price|above|below|between|\$[0-9]| vs\.? |"
                  r" beat |\bwin on\b|o/u|spread|\bgame\b|\bmatch\b|\bvs\b", re.I)
HALF, FEE = 0.0005, 0.01


def listing() -> pd.DataFrame:
    rows = []
    for d in range(D0, D1 + 1, 7):
        a = pd.Timestamp(d * 86400, unit="s").strftime("%Y-%m-%dT00:00:00Z")
        b = pd.Timestamp(min(d + 7, D1 + 1) * 86400, unit="s").strftime("%Y-%m-%dT00:00:00Z")
        for off in range(0, 2000, 100):
            page = get(LIST.format(a, b, off)) or []
            if not isinstance(page, list):
                break
            rows += page
            if len(page) < 100:
                break
    out = []
    for m in rows:
        q = m.get("question") or ""
        try:
            tok = json.loads(m.get("clobTokenIds") or "[]")
            px = [float(x) for x in json.loads(m.get("outcomePrices") or "[]")]
            outs = json.loads(m.get("outcomes") or "[]")
        except (json.JSONDecodeError, ValueError):
            continue
        if len(tok) != 2 or len(px) != 2 or outs != ["Yes", "No"] or not m.get("endDate") or EXCL.search(q) \
                or m.get("eventStartTime"):
            continue
        ev = (m.get("events") or [{}])[0]
        out.append({"market_id": str(m.get("id")), "event_id": str(ev.get("id") or m.get("id")), "question": q,
                    "end_date": m.get("endDate"), "closed": bool(m.get("closed")),
                    "volume": float(m.get("volumeNum") or 0), "yes_token": tok[0], "y": px[0], "n": px[1]})
    m = pd.DataFrame(out).drop_duplicates("market_id")
    m["target"] = m.end_date.map(day_of)
    paid_y = (m.y >= 0.98) & (m.n <= 0.02) & m.closed
    paid_n = (m.y <= 0.02) & (m.n >= 0.98) & m.closed
    m["payout_yes"] = np.where(paid_y, 1.0, np.where(paid_n, 0.0, np.nan))
    print(f"listed {len(rows):,} closed $100k+ markets; Yes/No, not sports or prices: {len(m):,}")
    return m[(m.target >= D0) & (m.target <= D1) & m.payout_yes.notna()].reset_index(drop=True)


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    m = listing()
    print(f"resolved, ends 2026-10-05..2026-12-04: {len(m):,} in {m.event_id.nunique():,} events")
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(prices, m.itertuples()))
    m["p_dec"], m["fill"] = [r[0] for r in res], [r[1] for r in res]
    m.to_json(out / "fresh_sleeve_markets.json", orient="records")
    d = m[m.p_dec.notna() & m.fill.notna()]
    print(f"priced 14 days before the end (a point before 21:00 and points that evening): {len(d):,}")
    b = d[((d.p_dec >= 0.97) & (d.p_dec < 0.999)) | ((d.p_dec > 0.001) & (d.p_dec <= 0.03))].copy()
    b["side"] = np.where(b.p_dec >= 0.5, "YES", "NO")
    b["p"] = np.where(b.side == "YES", b.fill, 1 - b.fill)
    b = b[(b.p > 0.005) & (b.p < 0.9995)].copy()
    b["pe"] = b.p + HALF + FEE * b.p * (1 - b.p)
    b["payout_side"] = np.where(b.side == "YES", b.payout_yes, 1 - b.payout_yes)
    b["pnl"] = b.payout_side / b.pe - 1
    b.to_csv(out / "fresh_sleeve_bets.csv", index=False)
    s = line("R45 favourites at 97-99.9c, 14 days out", b)
    if len(b) >= 30:
        lo, _ = ci(b)
        s += "  -> holds" if (b.pnl.mean() > 0 and lo > 0) else "  -> fails"
    else:
        s += "  (under 30 bets: as is)"
    print(s)
    one = b.sort_values("volume", ascending=False).groupby("event_id").head(1)
    print("   " + line("one bet per event", one))
    for k in ("YES", "NO"):
        print("   " + line(f"{k} favourites", b[b.side == k]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
