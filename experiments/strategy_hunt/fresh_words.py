"""Round 32 (PREREGISTRATION.md): the word-market No on data after the dataset ends (2026-10-05 to 2026-12-04).

Markets from Polymarket's public search (closed events found by "say"), prices from the CLOB's price history of the
Yes token. Decision price = the last point before 21:00 UTC the day before the scheduled end's date; fill = the mean
of that evening's points (21:00-24:00); No when Yes is 3-30c; cost 1.5c over the fill plus the fee (rate 0.01).

Usage: python -I fresh_words.py OUTDIR [MIN_VOL]   (writes OUTDIR/fresh_words_markets.json and fresh_words_bets.csv;
       MIN_VOL defaults to the pre-registered $10,000)
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

WORD = re.compile(r"\b(say|says|mention|mentions)\b", re.I)
D0, D1 = 20731, 20791                     # 2026-10-05 .. 2026-12-04 (scheduled end's UTC date)
SEARCH = ("https://gamma-api.polymarket.com/public-search?q=say&events_status=closed&limit_per_type=50&page={}"
          "&sort=end_date&ascending=false")
HIST = "https://clob.polymarket.com/prices-history?market={}&startTs={}&endTs={}&fidelity=10"
COST, FEE = 0.015, 0.01
MIN_VOL = float(sys.argv[2]) if len(sys.argv) > 2 else 10_000   # pre-registered $10k; a second run at $1k is a check


def get(url: str) -> dict | list | None:
    for _ in range(3):
        r = subprocess.run(["curl", "-s", "-m", "30", "--compressed", "-H", "Accept-Encoding: gzip", url],
                           capture_output=True, text=True)
        try:
            return json.loads(r.stdout)
        except json.JSONDecodeError:
            continue
    return None


def day_of(ts: str) -> float:
    t = pd.Timestamp(ts)
    t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
    return float(np.floor((t - pd.Timestamp("1970-01-01", tz="UTC")).total_seconds() / 86400))


def markets() -> pd.DataFrame:
    rows, page = [], 1
    while page < 60:
        d = get(SEARCH.format(page))
        ev = (d or {}).get("events") or []
        if not ev:
            break
        for e in ev:
            title = e.get("title") or ""
            for m in e.get("markets") or []:
                q = m.get("question") or ""
                if not (WORD.search(q) or WORD.search(title)):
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
    print(f"search pages read {page}; word markets found {len(m):,}")
    print(f"  in the window: {int(((m.target >= D0) & (m.target <= D1)).sum()):,}; resolved there: "
          f"{int(((m.target >= D0) & (m.target <= D1) & m.payout_yes.notna()).sum()):,}")
    return m[(m.target >= D0) & (m.target <= D1) & m.payout_yes.notna() & (m.volume >= MIN_VOL)].reset_index(drop=True)


def prices(r) -> tuple[float, float]:
    dday = int(r.target) - 1
    h = get(HIST.format(r.yes_token, (dday - 1) * 86400, (dday + 1) * 86400)) or {}
    pts = pd.DataFrame(h.get("history") or [], columns=["t", "p"])
    if pts.empty:
        return np.nan, np.nan
    cut = dday * 86400 + 21 * 3600
    before = pts[pts.t < cut]
    evening = pts[(pts.t >= cut) & (pts.t < (dday + 1) * 86400)]
    return (float(before.p.iloc[-1]) if len(before) else np.nan,
            float(evening.p.mean()) if len(evening) else np.nan)


def ci(b: pd.DataFrame, n: int = 2000, seed: int = 5) -> tuple[float, float]:
    g = b.groupby("event_id").agg(pl=("pnl", "sum"), k=("pnl", "size"))
    if len(g) < 3:
        return np.nan, np.nan
    idx = np.random.default_rng(seed).integers(0, len(g), (n, len(g)))
    bs = g.pl.to_numpy()[idx].sum(1) / g.k.to_numpy()[idx].sum(1)
    return float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def line(label: str, b: pd.DataFrame) -> str:
    if b.empty:
        return f"{label}: no bets"
    lo, hi = ci(b)
    lost = int((b.payout_side < 0.5).sum())
    return (f"{label}: {len(b)} bets in {b.event_id.nunique()} events, lost {lost}, paid {100 * b.p.mean():.1f}c, "
            f"{100 * b.pnl.mean():+.2f}c per $1 [{100 * lo:+.2f}, {100 * hi:+.2f}]")


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    m = markets()
    print(f"resolved, scheduled to end 2026-10-05..2026-12-04, ${MIN_VOL:,.0f}+ traded: {len(m):,} in {m.event_id.nunique():,} events")
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(prices, m.itertuples()))
    m["p_dec"], m["fill"] = [r[0] for r in res], [r[1] for r in res]
    m.to_json(out / "fresh_words_markets.json", orient="records")
    d = m[m.p_dec.notna() & m.fill.notna() & (m.p_dec >= 0.02) & (m.p_dec <= 0.98)]
    print(f"priced the day before (a point before 21:00 and points that evening): {len(d):,}")
    b = d[(d.p_dec >= 0.03) & (d.p_dec <= 0.30)].copy()
    b["p"] = 1.0 - b.fill
    b = b[(b.p > 0.005) & (b.p < 0.995)].copy()
    b["pe"] = b.p + COST + FEE * b.p * (1 - b.p)
    b["payout_side"] = 1.0 - b.payout_yes
    b["pnl"] = b.payout_side / b.pe - 1
    b.to_csv(out / "fresh_words_bets.csv", index=False)
    s = line("R32 word-market No, Oct-Dec 2026 (1.5c cost)", b)
    ok = len(b) >= 30 and b.pnl.mean() > 0
    print(s + ("  -> PASS" if ok else ("  -> fail" if len(b) >= 30 else "  (under 30 bets: as is)")))
    one = b.sort_values("volume", ascending=False).groupby("event_id").head(1)
    print("   " + line("one bet per event", one))
    for lo, hi in ((0.70, 0.80), (0.80, 0.90), (0.90, 0.95), (0.95, 0.99)):
        print("   " + line(f"paid {100 * lo:.0f}-{100 * hi:.0f}c", b[(b.p >= lo) & (b.p < hi)]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
