"""The council's market brief: the whole tape on one page, layered by horizon.

    REGIME      indices, volatility and its term structure, rates, dollar, cross-asset, breadth, sector rotation,
                and a fear/greed gauge built from those (each part shown, so nobody has to trust a black box)
    POSITIONING the perp market's own intent: funding, open interest and its change since the last brief, the perp's
                premium to the underlying (what traders pay to be in when cash is closed)
    HISTORY     every name in the universe on four horizons: 4h on 15m bars, 1d/5d on the perp, 1m/3m/1y on the
                underlying's daily bars, plus its 52-week range and 50/200-day trend
    CALENDAR    US macro releases for the week ahead and earnings in the universe for the next 14 days
    COMPANIES   the names in focus (book, multi-week leaders, shocks): forward P/E, analyst consensus and target, EPS
                revisions, recent upgrades and downgrades
    NEWS        breaking (<6h), today per sector (so no corner goes dark), and the focus names

Sources: Hyperliquid (the perps), Yahoo Finance charts and headlines (underlyings, indices, VIX, rates, FX), Nasdaq
(calendars, analysts). All public, no keys. Any source that fails leaves its section marked "unavailable": the brief
never blocks a session. Pure data: no opinions. The council does the thinking.
"""
from __future__ import annotations

import json
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import requests

from . import core as K

UA = {"User-Agent": "Mozilla/5.0 (desk brief)"}
STATE = K.JOURNAL / "brief_state.json"   # last brief's open interest, for the change column

# xyz name -> Yahoo symbol of the underlying, where it differs (None: no clean underlying series)
YH = {"XYZ100": "^NDX", "SP500": "^GSPC", "SKHX": "000660.KS", "SMSN": "005930.KS", "JP225": "^N225",
      "HYUNDAI": "005380.KS", "SOFTBANK": "9984.T", "KIOXIA": "285A.T", "NIFTY": "^NSEI", "KR200": None,
      "SKHY": None, "ZHIPU": "2513.HK", "MINIMAX": "0100.HK", "UNITREE": "688836.SS", "CAMBRICON": "688256.SS",
      "GIGADEV": "603986.SS", "CXMT": None, "RELIANCE": "RELIANCE.NS"}

INDICES = [("S&P 500", "^GSPC"), ("Nasdaq-100", "^NDX"), ("Russell 2000", "^RUT"), ("Dow", "^DJI"),
           ("Equal-wt S&P", "RSP"), ("Nikkei", "^N225"), ("KOSPI", "^KS11"), ("Euro Stoxx 50", "^STOXX50E")]
VOL = [("VIX 9d", "^VIX9D"), ("VIX", "^VIX"), ("VIX 3m", "^VIX3M"), ("VVIX", "^VVIX"), ("MOVE (bond vol)", "^MOVE")]
RATES = [("13w bill", "^IRX"), ("2y (futures yield)", "2YY=F"), ("5y", "^FVX"), ("10y", "^TNX"), ("30y", "^TYX")]
CROSS = [("Dollar (DXY)", "DX-Y.NYB"), ("USD/JPY", "JPY=X"), ("Gold", "GC=F"), ("Oil WTI", "CL=F"),
         ("Copper", "HG=F"), ("Bitcoin", "BTC-USD"), ("Long bonds TLT", "TLT"), ("High yield HYG", "HYG"),
         ("IG credit LQD", "LQD")]
SECTORS = [("Tech", "XLK"), ("Semis", "SMH"), ("Software", "IGV"), ("Comm svcs", "XLC"), ("Discretionary", "XLY"),
           ("Financials", "XLF"), ("Regional banks", "KRE"), ("Health care", "XLV"), ("Biotech", "XBI"),
           ("Industrials", "XLI"), ("Energy", "XLE"), ("Materials", "XLB"), ("Staples", "XLP"),
           ("Utilities", "XLU"), ("Real estate", "XLRE")]
# one headline query per cluster (desk/core.py CLUSTER), so every corner of the universe gets its news read
CLUSTER_NEWS = {"index": "SPY", "semis/memory": "SMH", "Korea/Asia": "EWY", "China AI": "BABA",
                "AI compute/cloud": "CRWV", "software/cyber": "IGV", "platforms/consumer": "XLY", "crypto-beta": "COIN",
                "robotics/autonomy": "humanoid robots", "space": "RKLB", "quantum": "quantum computing stocks",
                "power/nuclear": "nuclear power stocks", "biotech": "XBI", "pharma/GLP-1": "LLY",
                "financials": "XLF", "energy/materials": "XLE", "staples/retail": "XLP", "EM/other": "EEM",
                "rates": "TLT"}


# ---------------------------------------------------------------- sources
def _get(url: str, **kw):
    for attempt in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=12, **kw)
            if r.status_code == 429:
                time.sleep(2 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        except Exception:  # noqa: BLE001  every source is optional
            if attempt == 2:
                return None
            time.sleep(1)
    return None


def daily(sym: str, rng: str = "1y") -> list[dict]:
    """Yahoo daily bars: [{t, c, h, l, v}] oldest first (nulls dropped)."""
    j = _get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval=1d")
    try:
        res = j["chart"]["result"][0]
        q = res["indicators"]["quote"][0]
        return [{"t": t, "c": c, "h": h, "l": l, "v": v or 0}
                for t, c, h, l, v in zip(res["timestamp"], q["close"], q["high"], q["low"], q["volume"]) if c]
    except Exception:  # noqa: BLE001
        return []


_DAILY: dict = {}


def daily_cached(sym: str | None, rng: str = "1y") -> list[dict]:
    """daily(), memoised for the process (the book view and the odds read the same series several times)."""
    if not sym:
        return []
    if (sym, rng) not in _DAILY:
        _DAILY[(sym, rng)] = daily(sym, rng)
    return _DAILY[(sym, rng)]


def yahoo_symbol(name: str) -> str | None:
    """The Yahoo symbol of an xyz market's underlying ('xyz:NVDA' or 'NVDA' -> 'NVDA', 'XYZ100' -> '^NDX')."""
    n = name.split(":")[-1]
    return YH.get(n, n)


def headlines(query: str, n: int = 5) -> list[dict]:
    j = _get("https://query1.finance.yahoo.com/v1/finance/search", params={"q": query, "newsCount": n, "quotesCount": 0})
    out = []
    for x in (j or {}).get("news", []):
        out.append({"id": x.get("uuid"), "title": x.get("title", "").strip(), "pub": x.get("publisher", ""),
                    "age_h": (time.time() - x.get("providerPublishTime", 0)) / 3600, "tickers": x.get("relatedTickers", [])})
    return out


def nasdaq(path: str):
    j = _get(f"https://api.nasdaq.com/api/{path}")
    return (j or {}).get("data")


# ---------------------------------------------------------------- arithmetic
def _pct(a, b):
    return (a / b - 1) * 100 if a and b else float("nan")


def stats(bars: list[dict]) -> dict:
    """Multi-horizon view of one daily series."""
    if len(bars) < 2:
        return {}
    cl = [b["c"] for b in bars]
    last = cl[-1]
    ago = lambda n: cl[-1 - n] if len(cl) > n else float("nan")  # noqa: E731
    hi, lo = max(b["h"] or b["c"] for b in bars), min(b["l"] or b["c"] for b in bars)
    ma = lambda n: statistics.fmean(cl[-n:]) if len(cl) >= n else float("nan")  # noqa: E731
    year0 = next((b["c"] for b in bars if datetime.fromtimestamp(b["t"], timezone.utc).year ==
                  datetime.now(timezone.utc).year), cl[0])
    vols = [b["v"] for b in bars[-21:-1] if b["v"]]
    return {"last": last, "d1": _pct(last, ago(1)), "d5": _pct(last, ago(5)), "m1": _pct(last, ago(21)),
            "m3": _pct(last, ago(63)), "y1": _pct(last, cl[0]), "ytd": _pct(last, year0),
            "hi52": hi, "lo52": lo, "from_hi": _pct(last, hi), "rng": (last - lo) / (hi - lo) if hi > lo else float("nan"),
            "ma50": _pct(last, ma(50)), "ma200": _pct(last, ma(200)),
            "vol_x": bars[-1]["v"] / statistics.fmean(vols) if vols and bars[-1]["v"] else float("nan"),
            "chg1_abs": last - ago(1), "chg5_abs": last - ago(5), "closes": cl}


def pct_rank(xs: list[float], x: float) -> float:
    xs = [v for v in xs if v == v]
    return sum(v <= x for v in xs) / len(xs) * 100 if xs else float("nan")


def _f(x, fmt="+.1f", na="  n/a"):
    return na if x is None or x != x else format(x, fmt)


# ---------------------------------------------------------------- sections
def regime(data: dict) -> list[str]:
    L = ["REGIME (underlying markets; d1/d5/m1/m3/ytd %, vs 50d/200d average %, rng = place in the 52w range)"]
    hdr = f"  {'':<16}{'last':>10}{'d1':>7}{'d5':>7}{'m1':>7}{'m3':>7}{'ytd':>7}{'50d':>7}{'200d':>7}{'rng':>6}{'vol×':>6}"
    for title, group in (("Indices", INDICES), ("Cross-asset", CROSS), ("Sectors (rotation: by 1m)", SECTORS)):
        rows = [(n, data.get(s, {})) for n, s in group]
        if group is SECTORS:
            rows.sort(key=lambda r: -(r[1].get("m1") if r[1].get("m1") == r[1].get("m1") else -99))
        L += [f" {title}", hdr]
        for n, s in rows:
            if not s:
                L.append(f"  {n:<16}{'unavailable':>10}")
                continue
            L.append(f"  {n:<16}{s['last']:>10.5g}{_f(s['d1']):>7}{_f(s['d5']):>7}{_f(s['m1']):>7}{_f(s['m3']):>7}"
                     f"{_f(s['ytd']):>7}{_f(s['ma50']):>7}{_f(s['ma200']):>7}{_f(s['rng'], '.2f'):>6}"
                     f"{_f(s['vol_x'], '.1f', '   -'):>6}")
    v = {n: data.get(s, {}) for n, s in VOL}
    L.append(" Volatility  " + "  ".join(f"{n} {s['last']:.1f} ({_f(s['chg1_abs'], '+.1f')})" for n, s in v.items() if s))
    vix, v3, v9 = v.get("VIX", {}).get("last"), v.get("VIX 3m", {}).get("last"), v.get("VIX 9d", {}).get("last")
    if vix and v3:
        shape = "CONTANGO (calm: near-term vol below 3m)" if v3 > vix else "BACKWARDATION (stress: near-term vol above 3m)"
        L.append(f"   term structure VIX3M/VIX {v3 / vix:.2f} -> {shape}" + (f"; VIX9D/VIX {v9 / vix:.2f}" if v9 else ""))
        hist = v.get("VIX", {}).get("closes", [])
        L.append(f"   VIX 1y percentile {pct_rank(hist, vix):.0f}  (1y range {min(hist):.1f}-{max(hist):.1f})" if hist else "")
    r = {n: data.get(s, {}) for n, s in RATES}
    if any(r.values()):
        L.append(" Rates       " + "  ".join(f"{n} {s['last']:.2f}% ({s['chg1_abs'] * 100:+.0f}bp 1d, "
                                             f"{s['chg5_abs'] * 100:+.0f}bp 5d)" for n, s in r.items() if s))
        if r.get("10y") and r.get("13w bill"):
            L.append(f"   curve 10y - 13w {(r['10y']['last'] - r['13w bill']['last']) * 100:+.0f}bp")
    spx, rsp, iwm = data.get("^GSPC", {}), data.get("RSP", {}), data.get("^RUT", {})
    if spx and rsp:
        L.append(f" Breadth     equal-weight minus cap-weight S&P, 1m: {rsp['m1'] - spx['m1']:+.1f} pts "
                 f"({'broad' if rsp['m1'] > spx['m1'] else 'narrow, led by the megacaps'}); small caps minus S&P 1m: "
                 f"{_f(iwm.get('m1', float('nan')) - spx['m1'])} pts; sector ETFs above their 50d: "
                 f"{sum(1 for _, s in SECTORS if data.get(s, {}).get('ma50', -1) > 0)}/{len(SECTORS)}")
    return L


def fear_greed(data: dict, universe_rows: list) -> list[str]:
    """0 = extreme fear, 100 = extreme greed. Each part is a 1y percentile (or a share), shown with its reading."""
    parts = []
    spx = data.get("^GSPC", {}).get("closes", [])
    if len(spx) > 130:
        ratio = [spx[i] / statistics.fmean(spx[i - 125:i]) for i in range(125, len(spx))]
        parts.append(("momentum: S&P vs its 125d average", pct_rank(ratio, ratio[-1]), f"{(ratio[-1] - 1) * 100:+.1f}%"))
    vix = data.get("^VIX", {}).get("closes", [])
    if vix:
        parts.append(("volatility: VIX (inverted)", 100 - pct_rank(vix, vix[-1]), f"{vix[-1]:.1f}"))
    v3 = data.get("^VIX3M", {}).get("closes", [])
    if vix and v3:
        n = min(len(vix), len(v3))
        ts = [a / b for a, b in zip(v3[-n:], vix[-n:])]
        parts.append(("term structure: VIX3M/VIX", pct_rank(ts, ts[-1]), f"{ts[-1]:.2f}"))

    def rel(a, b, n=20):
        x, y = data.get(a, {}).get("closes", []), data.get(b, {}).get("closes", [])
        m = min(len(x), len(y))
        if m <= n + 1:
            return None
        x, y = x[-m:], y[-m:]
        s = [(x[i] / x[i - n]) - (y[i] / y[i - n]) for i in range(n, m)]
        return pct_rank(s, s[-1]), f"{s[-1] * 100:+.1f} pts"
    for label, a, b in (("safe haven: stocks vs bonds 20d (SPY-ish vs TLT)", "^GSPC", "TLT"),
                        ("junk demand: high yield vs IG 20d", "HYG", "LQD"),
                        ("breadth: equal-weight vs cap-weight 20d", "RSP", "^GSPC")):
        r = rel(a, b)
        if r:
            parts.append((label, r[0], r[1]))
    secs = [data.get(s, {}).get("ma50") for _, s in SECTORS if data.get(s)]
    if secs:
        share = sum(1 for x in secs if x > 0) / len(secs) * 100
        parts.append(("participation: sectors above 50d", share, f"{share:.0f}%"))
    if universe_rows:
        up = sum(1 for r in universe_rows if r.get("ma50", float("nan")) > 0) / len(universe_rows) * 100
        parts.append(("our universe above its 50d", up, f"{up:.0f}%"))
    if not parts:
        return ["FEAR/GREED unavailable"]
    score = statistics.fmean(p[1] for p in parts)
    label = ("EXTREME FEAR" if score < 25 else "FEAR" if score < 45 else "NEUTRAL" if score <= 55 else
             "GREED" if score <= 75 else "EXTREME GREED")
    return [f"FEAR/GREED {score:.0f}/100 {label}  (mean of the parts; 0 = fear)"] + \
           [f"  {n:<52}{v:>5.0f}   reading {r}" for n, v, r in parts]


def positioning(ms: dict, coins: list[str]) -> list[str]:
    """Perp positioning: funding, open interest (and change since the last brief), premium to the oracle."""
    prev = {}
    try:
        prev = json.loads(STATE.read_text())
    except Exception:  # noqa: BLE001
        pass
    rows, now = [], {}
    for c in coins:
        m = ms.get(c)
        if not m:
            continue
        mark, orc = float(m["markPx"]), float(m.get("oraclePx") or m["markPx"])
        oi = float(m["openInterest"]) * mark
        now[c] = oi
        p = prev.get("oi", {}).get(c)
        rows.append({"c": c[4:], "oi": oi, "doi": _pct(oi, p) if p else float("nan"),
                     "fund": float(m["funding"]) * 1e4, "prem": (mark / orc - 1) * 1e4,
                     "vol": float(m["dayNtlVlm"]), "chg": _pct(mark, float(m.get("prevDayPx") or 0))})
    since = (time.time() - prev.get("t", 0)) / 3600 if prev.get("t") else None
    try:
        STATE.write_text(json.dumps({"t": time.time(), "oi": now}))
    except Exception:  # noqa: BLE001
        pass
    tot = sum(r["oi"] for r in rows)
    L = [f"POSITIONING (perps): open interest ${tot / 1e6:,.0f}M across {len(rows)} names"
         + (f"; OI change since the last brief {since:.1f}h ago" if since else "; OI change from the next brief on"),
         "  fund = bp/h (+ = longs pay shorts), prem = perp vs underlying oracle in bp (+ = paying up to be long)"]

    def show(title, key, n=6, rev=True, filt=lambda r: True):
        sel = sorted((r for r in rows if filt(r) and r[key] == r[key]), key=lambda r: -abs(r[key]) if rev else r[key])[:n]
        L.append(f"  {title}: " + (", ".join(f"{r['c']} {r[key]:+.1f}" + (f" (px {r['chg']:+.1f}%)" if key == "doi" else "")
                                            for r in sel) or "none"))
    show("OI change % (new money in, or leaving)", "doi")
    show("funding extremes bp/h", "fund")
    show("premium/discount to underlying bp", "prem")
    crowd = [r for r in rows if r["doi"] == r["doi"] and abs(r["doi"]) > 5]
    if crowd:
        L.append("  read: price up + OI up = new longs; price up + OI down = short covering; price down + OI up = "
                 "new shorts; price down + OI down = longs leaving")
    return L


def history(scan_rows: list, under: dict, intraday: dict) -> tuple[list[str], list[dict]]:
    L = ["HISTORY by cluster: perp 4h (15m bars) / 1d / 5d, underlying 1m / 3m / 1y, from 52w high, vs 50d/200d, "
         "rng = place in 52w range",
         f"  {'coin':<9}{'4h':>6}{'1d':>6}{'5d':>6}{'1m':>7}{'3m':>7}{'1y':>7}{'frHi':>6}{'50d':>6}{'200d':>6}"
         f"{'rng':>5}  52w lo-hi"]
    out = []
    by_cl: dict = {}
    for r in scan_rows:
        by_cl.setdefault(r["cluster"], []).append(r)
    for cl in sorted(by_cl):
        L.append(f" [{cl}]")
        for r in sorted(by_cl[cl], key=lambda r: -r["vol24_m"]):
            n = r["coin"][4:]
            s = under.get(n, {})
            i4 = intraday.get(r["coin"], float("nan"))
            row = {"coin": n, **{k: s.get(k, float("nan")) for k in ("m1", "m3", "y1", "from_hi", "ma50", "ma200", "rng")}}
            out.append(row)
            lohi = f"{s['lo52']:.5g}-{s['hi52']:.5g}" if s else "no underlying history"
            L.append(f"  {n:<9}{_f(i4):>6}{_f(r['r24h']):>6}{_f(r['r5d']):>6}{_f(row['m1']):>7}{_f(row['m3']):>7}"
                     f"{_f(row['y1'], '+.0f'):>7}{_f(row['from_hi'], '+.0f'):>6}{_f(row['ma50'], '+.0f'):>6}"
                     f"{_f(row['ma200'], '+.0f'):>6}{_f(row['rng'], '.2f'):>5}  {lohi}")
    return L, out


MACRO_KEYS = ("Nonfarm", "Unemployment Rate", "Average Hourly", "CPI", "PPI", "PCE", "GDP", "ISM", "Retail Sales",
              "Initial Jobless", "JOLTS", "ADP", "FOMC", "Fed Interest", "Powell", "Michigan", "Durable Goods Orders",
              "S&P Global Composite", "Crude Oil Inventories", "Housing Starts", "New Home Sales", "Existing Home",
              "Industrial Production", "Consumer Confidence", "Treasury", "Fed Chair", "Beige Book", "Trade Balance")


def calendar(names: set[str], days: int = 7) -> list[str]:
    L = ["CALENDAR"]
    today = datetime.now(timezone.utc).date()
    dates = [today + timedelta(d) for d in range(days + 1)]
    dates = [d for d in dates if d.weekday() < 5]

    def econ(d):
        # Nasdaq's economic calendar answers date=D with the releases of the day before D (checked 2026-12-03)
        rows = (nasdaq(f"calendar/economicevents?date={d + timedelta(1)}") or {}).get("rows") or []
        return d, [x for x in rows if x.get("country") == "United States" and any(k in x["eventName"] for k in MACRO_KEYS)]

    def earn(d):
        rows = (nasdaq(f"calendar/earnings?date={d}") or {}).get("rows") or []
        return d, [x for x in rows if x.get("symbol") in names]
    with ThreadPoolExecutor(6) as ex:
        ec = list(ex.map(econ, dates[:5]))  # the week ahead: a portfolio is held through these
        ea = list(ex.map(earn, dates))
    L.append(" US macro, market-moving releases only (ET; consensus / previous; actual once out)")
    any_ec = False
    for d, rows in ec:
        seen = set()
        for x in rows:
            k = x["eventName"]
            if k in seen:
                continue
            seen.add(k)
            any_ec = True
            act = (x.get("actual") or "").replace("&nbsp;", "").strip()
            L.append(f"  {d:%a %d} {x['gmt']:>5} {k[:44]:<44} cons {(x.get('consensus') or '').strip() or '-':>8} "
                     f"prev {(x.get('previous') or '').strip() or '-':>8}" + (f"  ACTUAL {act}" if act else ""))
    if not any_ec:
        L.append("  unavailable or none")
    L.append(f" Earnings in our universe, next {days} days (bmo = before the open, amc = after the close): a holding "
             f"that reports inside its horizon carries a gap its stop cannot stop")
    any_ea = False
    for d, rows in ea:
        for x in rows:
            any_ea = True
            when = {"time-pre-market": "bmo", "time-after-hours": "amc"}.get(x.get("time"), "?")
            L.append(f"  {d:%a %d} {when} {x['symbol']:<6} EPS est {x.get('epsForecast') or '-'} "
                     f"(last yr {x.get('lastYearEPS') or '-'}, {x.get('noOfEsts') or '?'} ests)")
    if not any_ea:
        L.append("  none in the universe (or calendar unavailable)")
    return L


def company(n: str, px: float | None) -> list[str]:
    """One focus name: valuation, consensus, target, revisions, recent rating changes (stocks only)."""
    summ = (nasdaq(f"quote/{n}/summary?assetclass=stocks") or {}).get("summaryData") or {}
    if not summ.get("Sector"):
        return []
    tgt = (nasdaq(f"analyst/{n}/targetprice") or {}).get("consensusOverview") or {}
    fc = nasdaq(f"analyst/{n}/earnings-forecast") or {}
    rat = nasdaq(f"analyst/{n}/ratings") or {}
    v = {k: (x or {}).get("value") for k, x in summ.items()}
    try:
        mcap = float(v.get("MarketCap", "0").replace(",", "")) / 1e9
    except ValueError:
        mcap = float("nan")
    yrs = (fc.get("yearlyForecast") or {}).get("rows") or []
    fpe = ""
    if px and yrs:
        eps = [y.get("consensusEPSForecast") for y in yrs[:2]]
        fpe = "  fwd P/E " + " / ".join((f"{px / e:.0f}x" if px / e < 200 else ">200x") + f" ({y['fiscalEnd']})"
                                         for e, y in zip(eps, yrs) if e and e > 0)
    rev = ""
    if yrs:
        up, dn = sum(y.get("up") or 0 for y in yrs[:2]), sum(y.get("down") or 0 for y in yrs[:2])
        rev = f"  EPS revisions 4w: {up} up / {dn} down"
    t = ""
    if tgt.get("priceTarget") and px:
        t = (f"  target {tgt['priceTarget']:.5g} ({_pct(tgt['priceTarget'], px):+.0f}%, range {tgt.get('lowPriceTarget')}"
             f"-{tgt.get('highPriceTarget')})  buy/hold/sell {tgt.get('buy')}/{tgt.get('hold')}/{tgt.get('sell')}")
    L = [f"  {n:<6} {v.get('Sector', '')} / {(v.get('Industry') or '')[:40]}  mcap ${mcap:,.0f}B{fpe}{rev}{t}"]
    for u in (rat.get("upgradesDowngrades") or [])[:3]:
        L.append(f"         {u.get('date', '')} {u.get('brokerName', u.get('firm', ''))}: {u.get('action', '')} "
                 f"{u.get('rating', u.get('toGrade', ''))} {u.get('priceTarget', '')}".rstrip())
    return L


def news(focus: list[str], clusters: list[str], market: bool = True) -> list[str]:
    queries = ([("market", "stock market today")] if market else []) + [(c, CLUSTER_NEWS[c]) for c in clusters if c in CLUSTER_NEWS] + \
              [(f"focus {n}", YH.get(n) or n) for n in focus]
    with ThreadPoolExecutor(6) as ex:
        res = dict(zip([q[0] for q in queries], ex.map(lambda q: headlines(q[1], 6), queries)))
    seen, L = set(), ["NEWS (age in hours, publisher). Headlines only: read the story before trading on it."]

    def fresh(x):  # one line per story: same title from several wires counts once; bare wire stubs carry nothing
        key = x["title"].lower()[:60]
        if key in seen or x["title"].startswith("Sector Update:") and len(x["title"]) < 40:
            return False
        seen.add(key)
        return True

    def fmt(x):
        return f"    {x['age_h']:>4.0f}h  {x['title'][:110]}  ({x['pub']})"
    L.append("  BREAKING (< 6h, newest first, up to 15)")
    brk = [x for x in sorted((x for v in res.values() for x in v if x["age_h"] < 6), key=lambda x: x["age_h"]) if fresh(x)]
    L += [fmt(x) for x in brk[:15]] or ["    none"]
    for k, v in res.items():
        rest = [x for x in v if x["age_h"] < 7 * 24 and fresh(x)][:3]
        if rest:
            L.append(f"  {k}")
            L += [fmt(x) for x in rest]
    return L


# ---------------------------------------------------------------- the brief
def build(focus_extra: list[str] | None = None, workers: int = 8) -> str:
    from . import scout as S
    t0 = time.time()
    res = S.scan()
    rows = res["rows"]
    ms = K.markets()
    names = [r["coin"][4:] for r in rows]
    syms = {n: (YH.get(n, n)) for n in names if YH.get(n, n)}
    macro = {s for g in (INDICES, VOL, RATES, CROSS, SECTORS) for _, s in g}

    def load(s):
        return s, stats(daily(s))
    with ThreadPoolExecutor(workers) as ex:
        data = dict(ex.map(load, sorted(macro | set(syms.values()))))
        intr = dict(ex.map(lambda r: (r["coin"], _intraday(r["coin"])), rows))
    under = {n: data.get(s, {}) for n, s in syms.items()}

    # focus: the book, resting entries, the scout's leaders both ways, shocks, and anything asked for
    focus: list[str] = []
    try:
        acct = K.account()
        focus += [p["coin"][4:] for p in acct.positions]
    except Exception:  # noqa: BLE001
        pass
    focus += [t["coin"][4:] for t in K.trades() if t.get("status") == "pending"]
    port = [r for r in rows if r.get("score_port") == r.get("score_port") and "score_port" in r]
    focus += [r["coin"][4:] for r in sorted(port, key=lambda r: -r["score_port"])[:5]]  # multi-week challengers
    focus += [r["coin"][4:] for r in sorted(port, key=lambda r: r["score_port"])[:2]]   # weakest: shorts / hedges
    focus += [r["coin"][4:] for r in sorted(rows, key=lambda r: -r["score_long"])[:2]]  # the hourly tape's leaders
    focus += [r["coin"][4:] for r in sorted(rows, key=lambda r: -abs(r["z24"])) if abs(r["z24"]) >= 2][:3]
    focus += [f.upper() for f in (focus_extra or [])]
    focus = list(dict.fromkeys(f for f in focus if f in syms))[:14]

    hist_lines, hist_rows = history(rows, under, intr)
    px = {r["coin"][4:]: r["px"] for r in rows}
    stock_focus = [n for n in focus if n == YH.get(n, n) and not n.startswith("^")]
    with ThreadPoolExecutor(4) as ex:
        comp = list(ex.map(lambda n: company(n, under.get(n, {}).get("last") or px.get(n)), stock_focus))
    L = [f"MARKET BRIEF {K.now_iso()}  ({len(rows)} perps, {len(macro)} macro series)", ""]
    L += regime(data) + [""] + fear_greed(data, hist_rows) + [""]
    L += positioning(ms, [r["coin"] for r in rows]) + [""]
    L += calendar(set(names), days=14) + [""]
    L += ["COMPANIES IN FOCUS (book, multi-week leaders and laggards, the hourly tape's leaders, shocks): Nasdaq consensus data"] + \
         ([x for c in comp for x in c] or ["  unavailable"]) + [""]
    L += news(focus, sorted({r["cluster"] for r in rows})) + [""]
    L += hist_lines
    L += ["", f"brief built in {time.time() - t0:.0f}s"]
    return "\n".join(x for x in L if x is not None)


def _intraday(c: str) -> float:
    try:
        cs = K.candles(c, "15m", 17)
        return _pct(cs[-1]["c"], cs[-17]["c"]) if len(cs) >= 17 else float("nan")
    except Exception:  # noqa: BLE001
        return float("nan")


def single(n: str) -> str:
    """Deep dive on one name: every horizon, the company, its news."""
    n = n.upper()
    sym = YH.get(n, n)
    c = K.coin(n)
    L = [f"BRIEF {n} ({sym}) {K.now_iso()}"]
    s = stats(daily(sym, "2y")) if sym else {}
    if s:
        L.append(f"  underlying {s['last']:.5g}: d1 {_f(s['d1'])}% d5 {_f(s['d5'])}% 1m {_f(s['m1'])}% 3m {_f(s['m3'])}% "
                 f"ytd {_f(s['ytd'])}% 2y {_f(s['y1'])}%  vs 50d {_f(s['ma50'])}% vs 200d {_f(s['ma200'])}%  "
                 f"range {s['lo52']:.5g}-{s['hi52']:.5g} (from high {_f(s['from_hi'])}%)")
    try:
        m = K.markets()[c]
        L.append(f"  perp {m['markPx']} (oracle {m.get('oraclePx')})  24h vol ${float(m['dayNtlVlm']) / 1e6:.1f}M  "
                 f"OI ${float(m['openInterest']) * float(m['markPx']) / 1e6:.1f}M  funding {float(m['funding']) * 1e4:+.2f}bp/h"
                 f"  4h {_f(_intraday(c))}%")
    except Exception:  # noqa: BLE001
        pass
    L += company(n, s.get("last") if s else None)
    L += news([n], [], market=False)[1:]
    return "\n".join(L)
