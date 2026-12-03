"""Scout: systematic breadth scan of every liquid in-mandate xyz market.

One metaAndAssetCtxs call + two candle calls per liquid market: 21 days of hourly bars (the tactical view) and up to
300 daily bars (the portfolio view). The perps trade 24/7, so a daily bar is a calendar day: 1m = 30 bars.
Tactical, per market: trend, momentum (vol-normalised), realised vol, 24h shock z-score, RSI, 21d range position,
relative strength vs XYZ100, funding, liquidity.
Portfolio (multi-week), per market: 1/3/6-month returns, distance from the high, trend vs the 50/100-day averages,
weekly vol, daily beta and correlation to XYZ100 (90 days), funding as % per week, and a multi-week score:
vol-normalised momentum (6m skips the last week: the short-term reversal) + trend + carry.
Pure arithmetic: no opinions, no news. The council does the thinking.
"""
from __future__ import annotations

import math
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

from . import core as K

DAYS = 21
BARS_PER_DAY = 24  # trade.xyz perps trade 24/7
DAILY_BARS = 300   # the portfolio view: ~10 months of daily bars where the market has that much history


def _ema(xs, n):
    a, e = 2 / (n + 1), xs[0]
    for x in xs[1:]:
        e = a * x + (1 - a) * e
    return e


def _rsi(closes, n=14):
    gains = [max(0.0, closes[i] - closes[i - 1]) for i in range(1, len(closes))][-n:]
    losses = [max(0.0, closes[i - 1] - closes[i]) for i in range(1, len(closes))][-n:]
    g, l = sum(gains) / n, sum(losses) / n
    return 100.0 if l == 0 else 100 - 100 / (1 + g / l)


def _ret(cl, bars):
    return cl[-1] / cl[-1 - bars] - 1 if len(cl) > bars else float("nan")


def hourly_returns(cs: list, bars: int = 10 * BARS_PER_DAY) -> dict:
    """{bar time: log return} over the last `bars` hourly bars (keyed by time so two markets align exactly)."""
    cs = cs[-bars - 1:]
    return {cs[i]["t"]: math.log(cs[i]["c"] / cs[i - 1]["c"]) for i in range(1, len(cs)) if cs[i - 1]["c"] > 0}


def beta_corr(a: dict, b: dict, min_n: int = 48) -> tuple[float, float]:
    """(beta of a on b, correlation) over their common bars."""
    ts = [t for t in a if t in b]
    if len(ts) < min_n:
        return float("nan"), float("nan")
    x, y = [b[t] for t in ts], [a[t] for t in ts]
    mx, my = statistics.fmean(x), statistics.fmean(y)
    cov = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y)) / len(ts)
    vx, vy = statistics.pvariance(x), statistics.pvariance(y)
    if not vx or not vy:
        return float("nan"), float("nan")
    return cov / vx, cov / math.sqrt(vx * vy)


def analyse(name: str, m: dict, cs: list, bench_cl: list | None, bench_rets: dict | None = None) -> dict | None:
    # Splits / re-denominations show up as a single >40% hourly jump: only use bars after the last one.
    brk = [i for i in range(1, len(cs)) if abs(math.log(cs[i]["o"] / cs[i - 1]["c"])) > 0.4]
    if brk:
        cs = cs[brk[-1]:]
    if len(cs) < 5 * BARS_PER_DAY:
        return None
    cl = [x["c"] for x in cs]
    px = float(m["markPx"])
    rets = [math.log(cl[i] / cl[i - 1]) for i in range(1, len(cl)) if cl[i - 1] > 0]
    sd_h = statistics.pstdev(rets[-10 * BARS_PER_DAY:]) or 1e-9
    sd_d = sd_h * math.sqrt(BARS_PER_DAY)                  # daily vol (fraction)
    r1h, r4h, r24h = _ret(cl, 1), _ret(cl, 4), _ret(cl, 24)
    r5d, r20d = _ret(cl, 5 * BARS_PER_DAY), _ret(cl, min(20 * BARS_PER_DAY, len(cl) - 1))
    z24 = r24h / sd_d
    z5d = r5d / (sd_d * math.sqrt(5))
    z20d = r20d / (sd_d * math.sqrt(20))
    ema_f, ema_s = _ema(cl[-120:], 20), _ema(cl, 100)    # ~1d and ~4d hourly EMAs
    trend = (1 if px > ema_f else -1) + (1 if ema_f > ema_s else -1)  # -2..+2
    hi20, lo20 = max(x["h"] for x in cs), min(x["l"] for x in cs)
    rng_pos = (px - lo20) / (hi20 - lo20) if hi20 > lo20 else 0.5
    rs5d = None
    if bench_cl and len(bench_cl) > 5 * BARS_PER_DAY:
        rs5d = r5d - _ret(bench_cl, 5 * BARS_PER_DAY)
    rets_h = hourly_returns(cs)
    beta, corr = beta_corr(rets_h, bench_rets) if bench_rets else (float("nan"), float("nan"))
    # Residual (idiosyncratic) 5d move: what the name did beyond its index beta. This is the part of a trade that is
    # NOT another Nasdaq bet, and the part a beta-hedged position (name vs a smaller core) actually earns.
    resid5d = r5d - beta * _ret(bench_cl, 5 * BARS_PER_DAY) if bench_cl and beta == beta else float("nan")
    fund = float(m["funding"]) * 1e4                       # bp per hour, paid by longs when > 0
    imp = m.get("impactPxs") or None
    spr = (float(imp[1]) - float(imp[0])) / px * 1e4 if imp and imp[0] else float("nan")
    # Momentum composite: vol-normalised medium + long trend, a little short-term, plus trend structure.
    mom = 0.5 * z5d + 0.3 * z20d + 0.2 * z24 + 0.25 * trend
    # Carry: funding a long earns per day, in units of daily vol (so it is comparable across names).
    carry_long = -fund * 24 / 1e4 / sd_d
    return {
        "coin": name, "px": px, "vol24_m": float(m["dayNtlVlm"]) / 1e6, "oi_m": float(m["openInterest"]) * px / 1e6,
        "spread_bp": spr, "funding_bph": fund, "max_lev": m["maxLeverage"],
        "r1h": r1h * 100, "r4h": r4h * 100, "r24h": r24h * 100, "r5d": r5d * 100, "r20d": r20d * 100,
        "vol_d": sd_d * 100, "atr_d_pct": sd_d * 100 * 1.25, "z24": z24, "z5d": z5d, "z20d": z20d,
        "trend": trend, "rsi": _rsi(cl), "rng20": rng_pos, "rs5d": rs5d * 100 if rs5d is not None else None,
        "mom": mom, "carry_long": carry_long, "score_long": mom + 0.5 * carry_long,
        "score_short": -mom - 0.5 * carry_long, "data_break": bool(brk), "days": round(len(cs) / BARS_PER_DAY, 1),
        "cluster": K.CLUSTER_OF.get(name.split(":")[1], "other"), "beta": beta, "corr": corr,
        "resid5d": resid5d * 100 if resid5d == resid5d else float("nan"),
        "resid_z": resid5d / (sd_d * math.sqrt(5) * math.sqrt(max(0.0, 1 - corr ** 2)) or 1e-9)
        if resid5d == resid5d and corr == corr else float("nan"),
        "_rets": rets_h,
    }


NAN = float("nan")


def daily_returns(cs: list, bars: int = 90) -> dict:
    """{bar time: log return} over the last `bars` daily bars (keyed by time so two markets align)."""
    cs = cs[-bars - 1:]
    return {cs[i]["t"]: math.log(cs[i]["c"] / cs[i - 1]["c"]) for i in range(1, len(cs)) if cs[i - 1]["c"] > 0}


def portfolio_factors(ds: list, px: float, fund_bph: float, bench_d: dict | None) -> dict:
    """Multi-week factors from daily bars (calendar days). NaN where the history is too short."""
    brk = [i for i in range(1, len(ds)) if ds[i - 1]["c"] > 0 and abs(math.log(ds[i]["o"] / ds[i - 1]["c"])) > 0.4]
    if brk:
        ds = ds[brk[-1]:]
    out = {"d_days": len(ds), "r1m": NAN, "r3m": NAN, "r6m": NAN, "from_hi": NAN, "vol_w": NAN, "trend_d": 0,
           "beta_d": NAN, "corr_d": NAN, "fund_wk": fund_bph * 168 / 100, "pmom": NAN, "score_port": NAN,
           "vs50": NAN}
    if len(ds) < 35:
        return out
    cl = [x["c"] for x in ds[:-1]] + [px]  # the last bar is today's, still forming: the live price closes it
    lr = [math.log(cl[i] / cl[i - 1]) for i in range(1, len(cl)) if cl[i - 1] > 0]
    sd = statistics.pstdev(lr[-60:]) or 1e-9                     # daily (calendar) vol, last 60 days

    def ret(n, skip=0):
        return cl[-1 - skip] / cl[-1 - n] - 1 if len(cl) > n else NAN

    def z(n, skip=0):
        r = ret(n, skip)
        return math.log(1 + r) / (sd * math.sqrt(n - skip)) if r == r else NAN

    r1m, r3m, r6m = ret(30), ret(90), ret(180)
    parts = [(0.2, z(30)), (0.4, z(90)), (0.4, z(180, 7))]        # 6m skips the last week (short-term reversal)
    got = [(w, v) for w, v in parts if v == v]
    pmom = sum(w * v for w, v in got) / sum(w for w, _ in got) if got else NAN
    ma50 = statistics.fmean(cl[-50:]) if len(cl) >= 50 else NAN
    ma100 = statistics.fmean(cl[-100:]) if len(cl) >= 100 else NAN
    trend = 0
    if ma50 == ma50:
        trend += 1 if px > ma50 else -1
    if ma100 == ma100:
        trend += 1 if ma50 > ma100 else -1
    hi = max(x["h"] for x in ds[-365:])
    vol_w = sd * math.sqrt(7)
    carry_w = -out["fund_wk"] / 100 / vol_w                       # what a long earns per week, in weekly sds
    beta, corr = beta_corr(daily_returns(ds), bench_d, min_n=40) if bench_d else (NAN, NAN)
    out.update(r1m=r1m * 100, r3m=r3m * 100, r6m=r6m * 100, from_hi=(px / hi - 1) * 100, vol_w=vol_w * 100,
               trend_d=trend, beta_d=beta, corr_d=corr, pmom=pmom, carry_w=carry_w,
               vs50=(px / ma50 - 1) * 100 if ma50 == ma50 else NAN,
               score_port=pmom + 0.25 * trend + carry_w if pmom == pmom else NAN)
    return out


def flags(r: dict) -> list[str]:
    f = []
    if abs(r["z24"]) >= 2:
        f.append(f"SHOCK {r['z24']:+.1f}sd/24h")
    if abs(r["funding_bph"]) >= 0.5:
        f.append(f"FUND {r['funding_bph']:+.2f}bp/h ({'longs pay' if r['funding_bph'] > 0 else 'shorts pay'})")
    if r["rsi"] >= 75 or r["rsi"] <= 25:
        f.append(f"RSI {r['rsi']:.0f}")
    if r["rng20"] >= 0.97:
        f.append("AT 20D HIGH")
    elif r["rng20"] <= 0.03:
        f.append("AT 20D LOW")
    if r["data_break"]:
        f.append(f"SPLIT? only {r['days']}d of clean history")
    if r["spread_bp"] == r["spread_bp"] and r["spread_bp"] > 6:
        f.append(f"WIDE {r['spread_bp']:.0f}bp")
    if abs(r.get("fund_wk", 0)) >= 0.5:
        f.append(f"CARRY {r['fund_wk']:+.1f}%/wk ({'longs pay' if r['fund_wk'] > 0 else 'shorts pay'})")
    if r.get("d_days", 999) < 120:
        f.append(f"YOUNG {r['d_days']}d of daily history")
    return f


def scan(min_vol: float = K.MIN_DAY_VOLUME, workers: int = 4) -> dict:
    t0 = time.time()
    ms = K.markets()
    liquid = {n: m for n, m in ms.items()
              if n.split(":")[1] in K.ALLOWED and float(m["dayNtlVlm"]) >= min_vol}
    skipped = sorted(n for n, m in ms.items() if n.split(":")[1] in K.ALLOWED and n not in liquid)

    def fetch(n):
        out = []
        for iv, bars in (("1h", DAYS * BARS_PER_DAY), ("1d", DAILY_BARS)):
            try:
                out.append(K.candles(n, iv, bars))
            except Exception:  # noqa: BLE001  one market's bad read never kills the scan
                out.append([])
        return n, out

    with ThreadPoolExecutor(workers) as ex:
        got = dict(ex.map(fetch, list(liquid)))
    cs = {n: v[0] for n, v in got.items()}
    dcs = {n: v[1] for n, v in got.items()}
    bench_cs = cs.get(K.BENCH) or K.candles(K.BENCH, "1h", DAYS * BARS_PER_DAY)
    bench_cl = [x["c"] for x in bench_cs]
    bench_rets = hourly_returns(bench_cs)
    bench_d = daily_returns(dcs.get(K.BENCH) or K.candles(K.BENCH, "1d", DAILY_BARS))
    rows = [r for n, m in liquid.items() if (r := analyse(n, m, cs.get(n, []), bench_cl, bench_rets))]
    for r in rows:
        r.update(portfolio_factors(dcs.get(r["coin"], []), r["px"], r["funding_bph"], bench_d))
        r["flags"] = flags(r)
    return {"time": K.now_iso(), "secs": round(time.time() - t0, 1), "n_scanned": len(rows),
            "skipped_illiquid": skipped, "rows": rows}


def _line(r):
    rs = f"{r['rs5d']:+6.1f}" if r["rs5d"] is not None else "   n/a"
    return (f"{r['coin'][4:]:<7}{r['px']:>10.4g}{r['vol24_m']:>7.1f}{r['r24h']:>+7.1f}{r['r5d']:>+7.1f}{r['r20d']:>+7.1f}"
            f"{rs}{r['vol_d']:>6.1f}{r['z24']:>+6.1f}{r['trend']:>+4d}{r['rsi']:>5.0f}{r['rng20']:>5.2f}"
            f"{r['funding_bph']:>+7.2f}{r['spread_bp']:>5.1f}{r['mom']:>+6.2f}{r['beta']:>5.1f}{r['corr']:>5.2f}"
            f"{r['resid5d']:>+7.1f}  {' | '.join(r['flags'])}")


HEADER = (f"{'coin':<7}{'px':>10}{'vol$M':>7}{'24h%':>7}{'5d%':>7}{'20d%':>7}{'rs5d':>6}{'vol/d':>6}{'z24':>6}"
          f"{'trd':>4}{'rsi':>5}{'rng':>5}{'fund':>7}{'spr':>5}{'mom':>6}{'beta':>5}{'corr':>5}{'res5d':>7}  flags")


def _f(x, spec):
    return format(x, spec) if x == x else format("n/a", ">" + spec.split(".")[0].lstrip("+"))


def _pline(r):
    return (f"{r['coin'][4:]:<7}{r['px']:>10.6g}{r['vol24_m']:>7.1f}{_f(r['r1m'], '+7.1f')}{_f(r['r3m'], '+7.1f')}"
            f"{_f(r['r6m'], '+7.1f')}{_f(r['from_hi'], '+7.1f')}{_f(r['vs50'], '+6.1f')}{_f(r['vol_w'], '6.1f')}"
            f"{r['trend_d']:>+4d}{_f(r['beta_d'], '+6.1f')}{_f(r['corr_d'], '+6.2f')}{r['fund_wk']:>+7.2f}"
            f"{_f(r['pmom'], '+6.2f')}{_f(r['score_port'], '+6.2f')}  [{r['cluster']}] {' | '.join(r['flags'])}")


PHEADER = (f"{'coin':<7}{'px':>10}{'vol$M':>7}{'1m%':>7}{'3m%':>7}{'6m%':>7}{'fromHi':>7}{'vs50':>6}{'vol/w':>6}"
           f"{'trd':>4}{'beta':>6}{'corr':>6}{'fnd%wk':>7}{'pmom':>6}{'score':>6}  cluster, flags")


def portfolio_report(rows: list, top: int = 8) -> list[str]:
    ok = [r for r in rows if r.get("score_port") == r.get("score_port") and "score_port" in r]
    out = ["PORTFOLIO VIEW (multi-week; daily bars = calendar days, the perps trade 24/7)",
           "legend: 1m/3m/6m = returns %, fromHi = % below the high of the last year (or the history we have), vs50 = %",
           "        vs the 50-day average, vol/w = weekly realised vol %, trd = -2..+2 (price vs 50d, 50d vs 100d),",
           "        beta/corr = to XYZ100 on daily returns (90d), fnd%wk = funding % per week (+ = longs pay),",
           "        pmom = vol-normalised 1m/3m/6m momentum (6m skips the last week), score = pmom + trend/4 + carry",
           "        (carry = funding a long earns per week in weekly sds). A challenger must beat an incumbent's score",
           "        by a clear margin AND bring a thesis: the score ranks, the council decides.", ""]
    bench = next((r for r in ok if r["coin"] == K.BENCH), None)
    if bench:
        out += ["BENCHMARK (the core)", PHEADER, _pline(bench), ""]
    out += [f"TOP {top} PORTFOLIO LONGS (multi-week momentum + trend + carry)", PHEADER]
    out += [_pline(r) for r in sorted(ok, key=lambda r: -r["score_port"])[:top]]
    out += ["", f"TOP {top} PORTFOLIO SHORTS / HEDGES (weakest multi-week: shorts, hedges, pair legs)", PHEADER]
    out += [_pline(r) for r in sorted(ok, key=lambda r: r["score_port"])[:top]]
    out += ["", "BEST LONG PER CLUSTER (multi-week; one cluster = one bet)"]
    by_cl: dict = {}
    for r in ok:
        by_cl.setdefault(r["cluster"], []).append(r)
    for cl in sorted(by_cl, key=lambda k: -max(r["score_port"] for r in by_cl[k])):
        b = max(by_cl[cl], key=lambda r: r["score_port"])
        out.append(f"  [{cl}] {b['coin'][4:]} score {b['score_port']:+.2f}  3m {_f(b['r3m'], '+.1f')}%  "
                   f"corr {_f(b['corr_d'], '.2f')}  fund {b['fund_wk']:+.2f}%/wk")
    div = sorted((r for r in ok if r["corr_d"] == r["corr_d"] and abs(r["corr_d"]) < 0.4 and r["score_port"] > 0),
                 key=lambda r: -r["score_port"])
    out += ["", "DIVERSIFIERS (|daily corr to XYZ100| < 0.4 and a positive multi-week score: a different bet)", PHEADER]
    out += [_pline(r) for r in div[:top]] or ["  none"]
    return out


def report(res: dict, top: int = 6) -> str:
    rows = res["rows"]
    out = [f"SCOUT {res['time']}  scanned {res['n_scanned']} in-mandate markets in {res['secs']}s (skipped "
           f"{len(res['skipped_illiquid'])} below ${K.MIN_DAY_VOLUME / 1e6:g}M/24h today)", ""]
    out += portfolio_report(rows, max(top, 8))
    out += ["", "TACTICAL VIEW (minutes to days: the tactical team, and entries and exits for the portfolio)",
            "legend: r=returns %, rs5d=5d return minus XYZ100, vol/d=daily realised vol %, z24=24h move in daily sds,",
            "        trd=-2..+2 trend structure, rng=position in 21d range, fund=bp/h (+ = longs pay), mom=vol-adj momentum,",
            "        beta/corr = to XYZ100 (hourly, 10d), res5d = 5d return beyond beta x XYZ100 (the non-index part)", ""]
    bench = next((r for r in rows if r["coin"] == K.BENCH), None)
    if bench:
        out += ["BENCHMARK", HEADER, _line(bench), ""]
    out += [f"TOP {top} LONG candidates (momentum + carry)", HEADER]
    out += [_line(r) for r in sorted(rows, key=lambda r: -r["score_long"])[:top]]
    out += ["", f"TOP {top} SHORT candidates", HEADER]
    out += [_line(r) for r in sorted(rows, key=lambda r: -r["score_short"])[:top]]
    out += ["", "BREADTH: best long and best short in every cluster (same cluster = same bet; |corr| < 0.5 = a"
            " different bet from the index). res-z = residual 5d move in sds: the non-index edge", HEADER]
    by_cl: dict = {}
    for r in rows:
        by_cl.setdefault(r["cluster"], []).append(r)
    for cl in sorted(by_cl):
        grp = by_cl[cl]
        lo, sh = max(grp, key=lambda r: r["score_long"]), max(grp, key=lambda r: r["score_short"])
        out.append(f"[{cl}] long {lo['coin'][4:]} (score {lo['score_long']:+.2f}, res-z {lo['resid_z']:+.1f})  "
                   f"short {sh['coin'][4:]} (score {sh['score_short']:+.2f}, res-z {sh['resid_z']:+.1f})")
    low = sorted((r for r in rows if r["corr"] == r["corr"] and abs(r["corr"]) < 0.5), key=lambda r: -abs(r["mom"]))
    out += ["", "LOW-CORRELATION movers (|corr to XYZ100| < 0.5, strongest momentum either way)", HEADER]
    out += [_line(r) for r in low[:top]] or ["  none"]
    movers = [r for r in rows if abs(r["z24"]) >= 1.5]
    out += ["", "SHOCKS (|z24| >= 1.5: event / gap candidates, fade or follow)", HEADER]
    out += [_line(r) for r in sorted(movers, key=lambda r: -abs(r["z24"]))] or ["  none"]
    carry = [r for r in rows if abs(r["funding_bph"]) >= 0.3]
    out += ["", "FUNDING (|fund| >= 0.3 bp/h)", HEADER]
    out += [_line(r) for r in sorted(carry, key=lambda r: -abs(r["funding_bph"]))] or ["  none"]
    out += ["", "FULL UNIVERSE, tactical (by 24h volume)", HEADER]
    out += [_line(r) for r in sorted(rows, key=lambda r: -r["vol24_m"])]
    out += ["", "FULL UNIVERSE, multi-week (by score)", PHEADER]
    out += [_pline(r) for r in sorted(rows, key=lambda r: -(r["score_port"] if r.get("score_port") == r.get(
        "score_port") and "score_port" in r else -99))]
    return "\n".join(out)


