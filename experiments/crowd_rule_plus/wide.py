"""The crypto volatility model on every "What price will <coin> hit ...?" market, not just the daily top 300.

Markets: gamma's events (fetch_touch_events.py -> touch_events.jsonl). Prices: poly-history's daily_market_v2, with
the engine's timing and costs (hunt.py): decide at 21:00 UTC on the day's early VWAP, fill on that evening's late
VWAP (else the next day's within 3 days), half-spread + taker fee, held to resolution.

Each market's window: daily ("on <date>") 00:00-24:00 ET of that day; weekly ("<Month> d1-d2") from 00:00 ET on the
first day; monthly ("in <Month>") from 00:00 ET on the 1st; yearly and "by/before <date>" from the market's creation.
Never earlier than the market's creation (gamma: "price action before this market's creation will not be
considered"). The window ends at the market's endDate.
"""
from __future__ import annotations

import json
import re
import sys
from math import erfc, sqrt
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H  # noqa: E402
import crypto_model as CM  # noqa: E402

ET = "America/New_York"
COINS = {"bitcoin": "BTCUSDT", "ethereum": "ETHUSDT", "solana": "SOLUSDT", "xrp": "XRPUSDT", "dogecoin": "DOGEUSDT"}
MONTHS = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                          "september", "october", "november", "december"])}
_sf = np.vectorize(lambda x: 0.5 * erfc(x / sqrt(2)))


def kind_of(title: str) -> str:
    t = title.lower()
    if re.search(r" on [a-z]+ \d", t):
        return "daily"
    if re.search(r"[a-z]+ \d+\s*[-–]\s*(?:[a-z]+ )?\d+", t):
        return "weekly"
    if re.search(r"\bin 20\d\d\b", t):
        return "yearly"
    if re.search(r"\bin (" + "|".join(MONTHS) + r")\b", t):
        return "monthly"
    return "other"


def strike(q: str, git: str) -> float | None:
    for s in (q, git or ""):
        m = re.search(r"\$\s?([\d][\d,]*(?:\.\d+)?)\s?([kKmM])?\b", s) or re.search(r"([\d][\d,]*(?:\.\d+)?)\s?([kKmM])?\b", s)
        if m:
            v = float(m.group(1).replace(",", ""))
            return v * {"k": 1e3, "m": 1e6}.get((m.group(2) or "").lower(), 1.0)
    return None


def direction(q: str, git: str) -> str | None:
    s = q.lower()
    if re.search(r"\b(dip|dips|fall|falls|drop|drops|below|crash)\b", s) or "↓" in (git or ""):
        return "touch_down"
    if re.search(r"\b(reach|reaches|hit|hits|above|rise|pump)\b", s) or "↑" in (git or ""):
        return "touch_up"
    return None


def period_start(kind: str, title: str, end_ts: float, created_ts: float) -> float:
    end_l = pd.Timestamp(end_ts, unit="s", tz="UTC").tz_convert(ET)
    last = end_l - pd.Timedelta(hours=12)                                   # inside the window's last day
    t = title.lower()
    try:
        if kind == "daily":
            m = re.search(r" on ([a-z]+) (\d+)", t)
            mo, d = MONTHS[m.group(1)], int(m.group(2))
            y = last.year if mo <= last.month else last.year - 1
            return pd.Timestamp(year=y, month=mo, day=d, tz=ET).timestamp()
        if kind == "weekly":
            m = re.search(r"([a-z]+) (\d+)\s*[-–]", t)
            mo, d = MONTHS[m.group(1)], int(m.group(2))
            y = last.year if mo <= last.month else last.year - 1
            return pd.Timestamp(year=y, month=mo, day=d, tz=ET).timestamp()
        if kind == "monthly":
            mo = MONTHS[re.search(r"\bin (" + "|".join(MONTHS) + r")\b", t).group(1)]
            y = last.year if mo <= last.month else last.year - 1
            return pd.Timestamp(year=y, month=mo, day=1, tz=ET).timestamp()
        if kind == "yearly":
            y = int(re.search(r"\bin (20\d\d)\b", t).group(1))
            return pd.Timestamp(year=y, month=1, day=1, tz=ET).timestamp()
    except (AttributeError, KeyError, ValueError):
        return np.nan
    return created_ts


def ts_of(s) -> float:
    if not s:
        return np.nan
    try:
        return pd.Timestamp(s).tz_localize("UTC").timestamp() if pd.Timestamp(s).tzinfo is None else pd.Timestamp(s).timestamp()
    except (ValueError, TypeError):
        return np.nan


def markets(path: Path) -> pd.DataFrame:
    rows = []
    for line in open(path):
        e = json.loads(line)
        coin = next((c for c in COINS if e["title"].lower().startswith(f"what price will {c} hit")), None)
        if coin is None:
            continue
        kind = kind_of(e["title"])
        for m in e.get("markets", []):
            q, git = m.get("question") or "", m.get("groupItemTitle") or ""
            k, dr = strike(q, git), direction(q, git)
            end_ts, created_ts = ts_of(m.get("endDate") or e.get("endDate")), ts_of(m.get("createdAt"))
            if k is None or dr is None or np.isnan(end_ts) or np.isnan(created_ts):
                continue
            ps = period_start(kind, e["title"], end_ts, created_ts)
            try:
                op = [float(x) for x in json.loads(m.get("outcomePrices") or "[]")]
            except (ValueError, TypeError):
                op = []
            pay = op[0] if (m.get("closed") and len(op) == 2 and op[0] in (0.0, 1.0, 0.5)) else np.nan
            fs = m.get("feeSchedule") or {}
            rows.append(dict(market_id=str(m["id"]), event_id=str(e["id"]), title=e["title"], question=q, kind=kind,
                             asset=COINS[coin], dir=dr, k1=k, end_ts=end_ts, created_ts=created_ts,
                             w0=max(created_ts, ps) if not np.isnan(ps) else np.nan,
                             close_ts=ts_of(m.get("closedTime")) if m.get("closed") else np.nan, payout_yes=pay,
                             fee_rate=float(fs.get("rate", 0.0)) if m.get("feesEnabled") else 0.0))
    df = pd.DataFrame(rows).drop_duplicates("market_id")
    return df[df.w0.notna() & (df.end_ts > df.w0)].reset_index(drop=True)


def hist(mk: pd.DataFrame) -> H.Hist:
    """A Hist over these markets: every day whose 21:00 UTC decision falls inside the market's window."""
    h = H.Hist.__new__(H.Hist)
    lab = mk.set_index("market_id").copy()
    lab["area"], lab["mtype"], lab["neg_risk"] = "Crypto", lab.kind, False
    lab["n_event_markets"] = mk.groupby("event_id").market_id.transform("size").to_numpy()
    lab["end_day"] = (lab.end_ts // 86400).astype("int64")
    lab["close_day"] = (lab.close_ts // 86400).where(lab.close_ts.notna())
    lab["created_day"] = (lab.created_ts // 86400).astype("int64")
    h.lab = lab
    uni = []
    for r in mk.itertuples():
        d0, d1 = int((r.w0 - 75600) // 86400) + 1 if (r.w0 - 75600) % 86400 else int((r.w0 - 75600) // 86400), int((r.end_ts - 75600 - 1) // 86400)
        for d in range(max(d0, 0), min(d1, H.LAST) + 1):
            uni.append((r.market_id, d))
    h.uni = pd.DataFrame(uni, columns=["market_id", "day"])
    h.uni["day"] = h.uni.day.astype("int64")
    h.uni["vol7"], h.uni["rk"] = np.nan, np.nan
    mids = sorted(set(h.uni.market_id))
    dm = duckdb.connect().execute(f"""SELECT market_id, day, vwap, usd, vwap_late, usd_late FROM '{H.PH}/daily_market_v2.parquet'
                                      WHERE market_id IN (SELECT unnest(?)) ORDER BY market_id, day""", [mids]).df()
    dm = dm[dm.usd >= H.MINUSD].copy()
    dm["day"] = dm.day.astype("int64")
    eu = dm.usd - dm.usd_late.fillna(0)
    dm["early"] = np.where(eu >= H.MINUSD, (dm.vwap * dm.usd - dm.vwap_late.fillna(0) * dm.usd_late.fillna(0)) / eu.where(eu > 1e-6, 1), np.nan)
    dm["early"] = dm.early.clip(0.0005, 0.9995)
    good = dm.usd_late.fillna(0) >= H.MINUSD
    dm["late"] = np.where(good, dm.vwap_late, np.nan)
    dm["px"] = np.where(good, dm.vwap_late, dm.vwap)
    h.dm = dm
    h.px = {m: (g.day.to_numpy(np.int32), g.px.to_numpy(np.float64)) for m, g in dm.groupby("market_id", sort=False)}
    print(f"wide universe: {len(mk):,} markets, {len(h.uni):,} market-days, {dm.market_id.nunique():,} markets with $100+ days", flush=True)
    return h


def price(c: pd.DataFrame, vol_hours: int = 720, spot: str = "close21") -> pd.Series:
    """Model chance of a touch for candidate rows (asset, dir, k1, day, w0, end_ts); NaN if already touched or unpriceable."""
    out = pd.Series(np.nan, index=c.index)
    for sym, g in c.groupby("asset"):
        k = CM.klines(sym)
        ts = (k.ts.to_numpy() // 1000).astype(np.int64)
        close, hi, lo = k.close.to_numpy(), k.high.to_numpy(), k.low.to_numpy()
        lr = np.diff(np.log(close), prepend=np.log(close[0]))
        cs = np.concatenate([[0.0], np.cumsum(lr)]); cs2 = np.concatenate([[0.0], np.cumsum(lr * lr)])
        t0 = g.day.to_numpy().astype(np.int64) * 86400 + 75600
        i = np.searchsorted(ts, t0, side="left") - 1                        # the hour that closed at 21:00
        ok = (i >= vol_hours) & (i + 3 < len(close)) & (ts[np.clip(i, 0, len(ts) - 1)] + 3600 == t0)
        i = np.where(ok, i, vol_hours)
        n = vol_hours
        mu = (cs[i + 1] - cs[i + 1 - n]) / n
        vol = np.sqrt(np.maximum((cs2[i + 1] - cs2[i + 1 - n]) / n - mu * mu, 0) * n / (n - 1)) * np.sqrt(24 * 365.25)
        j0 = np.searchsorted(ts, g.w0.to_numpy() - 900, side="left")
        up = (g.dir == "touch_up").to_numpy()
        K = g.k1.to_numpy()
        touched = np.zeros(len(g), bool)
        last = i if spot != "late" else i            # touched before the decision (never look past 21:00)
        for n_, (a, b, u, kk) in enumerate(zip(j0, last, up, K)):
            if b >= a:
                touched[n_] = hi[a:b + 1].max() >= kk if u else lo[a:b + 1].min() <= kk
        if spot == "close21":
            S, at = close[i], t0
        else:                                        # 'late': the 21:00-24:00 average, like the late VWAP we pay
            S, at = np.array([close[j + 1:j + 4].mean() for j in i]), t0 + 3 * 3600
        tau = (g.end_ts.to_numpy() - at) / (365.25 * 86400)
        p = 2 * _sf(np.abs(np.log(K / S)) / (vol * np.sqrt(np.clip(tau, 1e-12, None))))
        # a strike already beyond spot on the wrong side counts as touched (the window's high/low says so too)
        bad = ~ok | (tau <= 0) | touched | (up & (S >= K)) | (~up & (S <= K))
        out[g.index] = np.where(bad, np.nan, np.clip(p, 0.001, 0.999))
    return out
