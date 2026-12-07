"""Round 9 (PREREGISTRATION.md, N10-f): crypto level markets ending the next day vs the volatility model.

Usage: python -I crypto_daily.py WORKDIR
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
import crypto_levels as CL  # noqa: E402
import crypto_ranges as CR  # noqa: E402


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
    p = h.p[(h.p.area == "Crypto") & (h.p.te == 1) & h.p.open_at_dec & h.p.p_dec.notna()
            & (h.p.f0_day == h.p.day)].copy()
    out = []
    for r in p.itertuples():
        q = r.question or ""
        rg = CR.parse(q)
        lv = None if rg else CL.parse(q)
        if rg is None and lv is None:
            out.append(np.nan)
            continue
        sym = rg[0] if rg else lv[0]
        ts, c, vol = sp[sym]
        t_dec = int(r.day) * 86400 + 75600
        i = np.searchsorted(ts, t_dec, side="right") - 1
        e = end_ts.get(r.market_id)
        if i < 0 or e is None or np.isnan(vol[i]) or t_dec - ts[i] > 7200 or e <= t_dec:
            out.append(np.nan)
            continue
        t = (e - t_dec) / (365.25 * 86400)
        s, v = c[i], vol[i]
        if rg:
            out.append(CL.model_yes("end_above", s, rg[1], v, t) - CL.model_yes("end_above", s, rg[2], v, t))
        else:
            kind = lv[2]
            if kind in ("touch_up", "touch_down"):
                kind = "touch_up" if lv[1] > s else "touch_down"
            out.append(CL.model_yes(kind, s, lv[1], v, t))
    p["m_yes"] = out
    p = p[p.m_yes.notna()]
    print(f"next-day crypto level markets priced: {p.market_id.nunique()}")
    res = p[p.payout_yes.notna()]
    print(f"Brier: crowd {((res.p_dec - res.payout_yes) ** 2).mean():.4f}, model {((res.m_yes - res.payout_yes) ** 2).mean():.4f} "
          f"on {len(res)}")
    e_yes = p.m_yes - p.p_dec
    p["side"] = np.where(e_yes >= 0.10, "YES", np.where(-e_yes >= 0.10, "NO", None))
    q = p[p.side.notna() & (p.p_dec > 0.02) & (p.p_dec < 0.98)]
    b = h.bets(q, label="N10-f")
    print(h.fmt("N10-f next-day levels, edge >= 10c", h.stats(b)))
    for k, g in b.groupby("side"):
        print("   " + h.fmt(f"side {k}", h.stats(g), 31))
    print("   " + h.fmt("double costs", h.stats(h.settle(b, cost=2.0)), 31))
    if len(b):
        ev = b.groupby("event_id").pnl.sum().sort_values()
        if ev.sum() > 0:
            print(f"   the 5 best events hold {ev.tail(5).sum() / ev.sum():.0%} of the profit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
