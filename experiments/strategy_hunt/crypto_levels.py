"""Round 4 (PREREGISTRATION.md, strategy_lab's N10): crypto price-level markets vs a lognormal model.

Usage: python -I crypto_levels.py WORKDIR
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402

ASSETS = (("BTCUSDT", r"bitcoin|\bbtc\b"), ("ETHUSDT", r"ethereum|\beth\b"), ("SOLUSDT", r"solana|\bsol\b"),
          ("XRPUSDT", r"\bxrp\b"))
LEVEL = re.compile(r"\$\s?([\d,]+(?:\.\d+)?)\s?([kKmM])?\b")


def parse(q: str):
    ql = q.lower()
    if "between" in ql or " or $" in ql or "up or down" in ql:
        return None
    sym = next((s for s, rx in ASSETS if re.search(rx, ql)), None)
    m = LEVEL.search(q)
    if sym is None or m is None:
        return None
    x = float(m.group(1).replace(",", ""))
    if m.group(2) in ("k", "K"):
        x *= 1e3
    elif m.group(2) in ("m", "M"):
        x *= 1e6
    if re.search(r"\b(reach|hit)\b", ql) and not re.search(r"\b(dip|fall|drop)\b", ql):
        kind = "touch_up"
    elif re.search(r"\b(dip|fall|drop)\b", ql):
        kind = "touch_down"
    elif re.search(r"\b(above|greater than|higher than)\b", ql):
        kind = "end_above"
    elif re.search(r"\b(below|less than|lower than)\b", ql):
        kind = "end_below"
    else:
        return None
    return sym, x, kind


def model_yes(kind: str, s: float, x: float, vol: float, t: float) -> float:
    if t <= 0 or vol <= 0:
        return np.nan
    sd = vol * np.sqrt(t)
    if kind == "touch_up":
        return np.nan if s >= x else float(min(1.0, 2 * (1 - norm.cdf(np.log(x / s) / sd))))
    if kind == "touch_down":
        return np.nan if s <= x else float(min(1.0, 2 * norm.cdf(np.log(x / s) / sd)))
    d2 = (np.log(s / x) - sd * sd / 2) / sd
    return float(norm.cdf(d2)) if kind == "end_above" else float(1 - norm.cdf(d2))


def model_panel(h: Hunt, w: Path) -> pd.DataFrame:
    """The crypto level markets of the panel with the model's Yes probability (realised vol, and vol x1.25)."""
    spot = pd.read_parquet(w / "binance/spot_1h.parquet")
    sp = {}
    for sym, g in spot.groupby("sym"):
        g = g.sort_values("open_ts")
        ts = g.open_ts.to_numpy() + 3600          # the close's time
        c = g.close.to_numpy()
        r = np.diff(np.log(c), prepend=np.nan)
        vol = pd.Series(r).rolling(720, min_periods=600).std().to_numpy() * np.sqrt(24 * 365)
        sp[sym] = (ts, c, vol)
    gm = pd.read_parquet(w / "gamma/markets.parquet", columns=["market_id", "end_date"])
    gm["market_id"] = gm.market_id.astype(str)
    end_ts = dict(zip(gm.market_id, (pd.to_datetime(gm.end_date, utc=True, format="ISO8601") - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()))
    p = h.p[(h.p.area == "Crypto")].copy()
    parsed = {m: parse(q) for m, q in p.drop_duplicates("market_id")[["market_id", "question"]].itertuples(index=False)}
    p["parsed"] = p.market_id.map(parsed)
    p = p[p.parsed.notna()].copy()
    print(f"parsed {p.market_id.nunique()} markets: " +
          str(pd.Series([v[2] for v in parsed.values() if v]).value_counts().to_dict()), flush=True)
    rows = []
    for r in p.itertuples():
        sym, x, kind = r.parsed
        ts, c, vol = sp[sym]
        t_dec = int(r.day) * 86400 + 75600
        i = np.searchsorted(ts, t_dec, side="right") - 1
        e = end_ts.get(r.market_id)
        if i < 0 or e is None or np.isnan(vol[i]) or t_dec - ts[i] > 7200:
            rows.append((np.nan, np.nan, np.nan))
            continue
        t = (e - t_dec) / (365.25 * 86400)
        rows.append((model_yes(kind, c[i], x, vol[i], t), model_yes(kind, c[i], x, 1.25 * vol[i], t), c[i]))
    p[["m_yes", "m_yes_hv", "spot"]] = np.array(rows)
    p = p[p.m_yes.notna() & p.p_dec.notna()]
    p["kind"] = p.parsed.map(lambda v: v[2])
    return p


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    p = model_panel(h, w)
    print(f"model priced {len(p):,} market-days on {p.market_id.nunique()} markets", flush=True)
    # calibration of the crowd and the model where both exist (resolved markets, first day 2-30 days out)
    first = p[(p.te >= 2) & (p.te <= 30)].sort_values("day").groupby("market_id").head(1)
    first = first[first.payout_yes.notna()]
    for name, col in (("crowd", "p_dec"), ("model", "m_yes"), ("model, vol x1.25", "m_yes_hv")):
        bs = ((first[col] - first.payout_yes) ** 2).mean()
        print(f"  Brier on {len(first)} markets ({name}): {bs:.4f}")

    def edge_bets(col: str, thr: float, label: str) -> pd.DataFrame:
        q = p[(p.te >= 2) & (p.te <= 30)].copy()
        e_yes = q[col] - q.p_dec
        q["side"] = np.where(e_yes >= thr, "YES", np.where(-e_yes >= thr, "NO", None))
        q = q[q.side.notna() & (q.p_dec > 0.02) & (q.p_dec < 0.98)]
        return h.bets(q, label=label)

    res = {}
    for label, col, thr in (("N10-a edge >= 5c", "m_yes", 0.05), ("N10-b edge >= 10c", "m_yes", 0.10),
                            ("N10-d edge >= 5c, vol x1.25", "m_yes_hv", 0.05)):
        b = edge_bets(col, thr, label)
        res[label] = b
        print("\n" + h.fmt(label, h.stats(b)))
        for k, g in b.groupby("kind"):
            print("   " + h.fmt(f"{k}", h.stats(g), 31))
        for k, g in b.groupby("side"):
            print("   " + h.fmt(f"side {k}", h.stats(g), 31))
        bp = b.assign(band=pd.cut(np.where(b.side == "YES", b.p_dec, 1 - b.p_dec), [0, 0.2, 0.5, 0.8, 1.0]))
        for k, g in bp.groupby("band", observed=True):
            print("   " + h.fmt(f"side price {k}", h.stats(g), 31))
    print("\nN10-c the crowd's favourite 80-99c, 8-30 days, split by the model")
    q = p[(p.p_fav >= 0.80) & (p.p_fav < 0.99) & (p.te >= 8) & (p.te <= 30)].copy()
    q["side"] = q.fav_side
    q["m_side"] = np.where(q.side == "YES", q.m_yes, 1 - q.m_yes)
    q["agree"] = q.m_side >= q.p_fav
    fb = h.bets(q, label="fav")
    print(h.fmt("all crypto level favourites", h.stats(fb)))
    for k, g in fb.groupby("agree"):
        print(h.fmt(f"model agrees = {k}", h.stats(g)))
    # as a sleeve next to the baseline (5% and 10%)
    for label in ("N10-a edge >= 5c", "N10-b edge >= 10c"):
        b = res[label]
        for f in (0.05, 0.10):
            a, st = two_sleeves(h, h.base, b, f)
            ah, _ = two_sleeves(h, h.base[h.base.dday > HOLD], b[b.dday > HOLD], f, t0=HOLD + 1)
            print(h.fmt_money(f"baseline + {label} at {100 * f:.0f}%", h.money(a), 44) + " | holdout "
                  + h.fmt_money("", h.money(ah), 0))
    print("\nChecks on N10-b (added after seeing round 4, so not pre-registered)")
    b0 = res["N10-b edge >= 10c"]
    q = p[(p.te >= 2) & (p.te <= 30)].copy()
    e_yes = q.m_yes - q.p_dec
    q["side"] = np.where(e_yes >= 0.10, "YES", np.where(-e_yes >= 0.10, "NO", None))
    q = q[q.side.notna() & (q.p_dec > 0.02) & (q.p_dec < 0.98)]
    b1 = h.bets(q, lag=1)
    print(h.fmt("filled a day late", h.stats(b1)))
    print(h.fmt("double costs", h.stats(h.settle(b0, cost=2.0))))
    print(h.fmt("one bet per event", h.stats(b0.sort_values("dday").groupby("event_id").head(1))))
    ev = b0.groupby("event_id").pnl.sum().sort_values()
    print(f"the 5 best events hold {ev.tail(5).sum() / ev.sum():.0%} of the profit")
    print(h.fmt("without the 5 best events", h.stats(b0[~b0.event_id.isin(ev.tail(5).index)])))
    print(h.fmt("No side only", h.stats(b0[b0.side == "NO"])))
    print(h.fmt("No side only, a day late", h.stats(b1[b1.side == "NO"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())

