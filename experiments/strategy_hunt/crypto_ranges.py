"""Round 5 (PREREGISTRATION.md, N10-e): crypto "between $X and $Y on <date>" markets vs the same lognormal model.

P(X < S_T < Y) = P(S_T > X) - P(S_T > Y), each from crypto_levels' end-above formula (realised 30-day volatility,
no drift). Bet the side the model favours by 10c or more, 2-30 days left, the first day per market.

Usage: python -I crypto_ranges.py WORKDIR
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
import crypto_levels as CL  # noqa: E402

TWO = re.compile(r"between \$\s?([\d,]+(?:\.\d+)?)\s?([kK])?\s+and\s+\$\s?([\d,]+(?:\.\d+)?)\s?([kK])?", re.I)


def parse(q: str):
    ql = q.lower()
    sym = next((s for s, rx in CL.ASSETS if re.search(rx, ql)), None)
    m = TWO.search(q)
    if sym is None or m is None:
        return None
    lo = float(m.group(1).replace(",", "")) * (1e3 if m.group(2) else 1)
    hi = float(m.group(3).replace(",", "")) * (1e3 if m.group(4) else 1)
    return (sym, lo, hi) if hi > lo else None


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    spot = pd.read_parquet(w / "binance/spot_1h.parquet")
    sp = {}
    for sym, g in spot.groupby("sym"):
        g = g.sort_values("open_ts")
        c = g.close.to_numpy()
        r = np.diff(np.log(c), prepend=np.nan)
        sp[sym] = (g.open_ts.to_numpy() + 3600, c,
                   pd.Series(r).rolling(720, min_periods=600).std().to_numpy() * np.sqrt(24 * 365))
    gm = pd.read_parquet(w / "gamma/markets.parquet", columns=["market_id", "end_date"])
    gm["market_id"] = gm.market_id.astype(str)
    end_ts = dict(zip(gm.market_id, (pd.to_datetime(gm.end_date, utc=True, format="ISO8601")
                                     - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()))
    p = h.p[h.p.area == "Crypto"].copy()
    parsed = {m: parse(q) for m, q in p.drop_duplicates("market_id")[["market_id", "question"]].itertuples(index=False)}
    p["parsed"] = p.market_id.map(parsed)
    p = p[p.parsed.notna()].copy()
    m_yes = []
    for r in p.itertuples():
        sym, lo, hi = r.parsed
        ts, c, vol = sp[sym]
        t_dec = int(r.day) * 86400 + 75600
        i = np.searchsorted(ts, t_dec, side="right") - 1
        e = end_ts.get(r.market_id)
        if i < 0 or e is None or np.isnan(vol[i]) or t_dec - ts[i] > 7200 or e <= t_dec:
            m_yes.append(np.nan)
            continue
        t = (e - t_dec) / (365.25 * 86400)
        m_yes.append(CL.model_yes("end_above", c[i], lo, vol[i], t) - CL.model_yes("end_above", c[i], hi, vol[i], t))
    p["m_yes"] = m_yes
    p = p[p.m_yes.notna() & p.p_dec.notna()]
    print(f"range markets priced: {p.market_id.nunique()} ({len(p):,} market-days)")
    first = p[(p.te >= 2) & (p.te <= 30)].sort_values("day").groupby("market_id").head(1)
    first = first[first.payout_yes.notna()]
    print(f"Brier on {len(first)} markets: crowd {((first.p_dec - first.payout_yes) ** 2).mean():.4f}, "
          f"model {((first.m_yes - first.payout_yes) ** 2).mean():.4f}")
    q = p[(p.te >= 2) & (p.te <= 30)].copy()
    e_yes = q.m_yes - q.p_dec
    q["side"] = np.where(e_yes >= 0.10, "YES", np.where(-e_yes >= 0.10, "NO", None))
    q = q[q.side.notna() & (q.p_dec > 0.02) & (q.p_dec < 0.98)]
    b = h.bets(q, label="N10-e")
    print(h.fmt("N10-e ranges, edge >= 10c", h.stats(b)))
    for k, g in b.groupby("side"):
        print("   " + h.fmt(f"side {k}", h.stats(g), 31))
    print("   " + h.fmt("filled a day late", h.stats(h.bets(q, lag=1)), 31))
    if len(b):
        ev = b.groupby("event_id").pnl.sum().sort_values()
        print(f"   the 5 best events hold {ev.tail(5).sum() / ev.sum():.0%} of the profit" if ev.sum() > 0 else "   lost money")
    return 0


if __name__ == "__main__":
    sys.exit(main())
