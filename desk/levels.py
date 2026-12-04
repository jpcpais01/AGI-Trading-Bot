"""Liquidity map: where the stops (and the real volume) are, so ours are not.

The execution trader's tool. For one market it builds, from the perp's own candles:
  - a volume profile (volume spread across each bar's range): POC, value area, high-volume nodes (HVN: price the
    market accepted and will defend) and low-volume gaps (LVN: price it skips through);
  - swing highs/lows (fractal pivots), clustered: equal lows / highs are liquidity pools where the crowd's stops sit,
    and the first place a sweep goes;
  - the prior UTC day's (or, on daily bars, the prior bar's) high/low and nearby round numbers (more stop magnets);
  - for a side + entry: the OBVIOUS stop (just past the nearest pool, where everyone puts it) and a stop BEYOND the
    liquidity: past the pool, past any volume node defending it, past any second pool just behind it, plus a buffer
    of ATR and spread. Then the size that keeps the loss at the chosen risk %.

Pure arithmetic; the human-style judgement (is this zone real? is today different?) stays with the council.
"""
from __future__ import annotations

import math
import time

TOL_ATR = 0.30      # swing points within this many ATRs are one pool
SWEEP_ATR = 0.60    # a second pool this close behind the first gets swept in the same move
BUFFER_ATR = 0.30   # distance beyond the swept zone (beyond where the wick usually turns)
HVN_RATIO = 1.25    # bin volume / mean bin volume to count as a high-volume node
BINS = 80


def atr(cs: list, n: int = 14) -> float:
    """max(ATR over the last n bars, ATR over the whole window). The perp trades 24/7 and the cash-closed hours are
    quieter (XYZ100: ~0.35% vs ~0.95% per hour at the US open), so a plain ATR14 read before the open shrinks every
    buffer just when the book is thinnest and the wicks are longest. Buffers must not shrink at night."""
    trs = [max(c["h"], p["c"]) - min(c["l"], p["c"]) for p, c in zip(cs, cs[1:])]
    if not trs:
        return 0.0
    return max(sum(trs[-n:]) / len(trs[-n:]), sum(trs) / len(trs))


def profile(cs: list, bins: int = BINS) -> dict:
    lo, hi = min(c["l"] for c in cs), max(c["h"] for c in cs)
    if hi <= lo:
        return {"lo": lo, "hi": hi, "step": 0, "vol": [], "poc": lo, "val": lo, "vah": hi, "hvn": [], "lvn": []}
    step = (hi - lo) / bins
    vol = [0.0] * bins
    for c in cs:
        a, b = int((c["l"] - lo) / step), int((c["h"] - lo) / step)
        a, b = max(0, min(bins - 1, a)), max(0, min(bins - 1, b))
        share = c["v"] / (b - a + 1)
        for i in range(a, b + 1):
            vol[i] += share
    mid = lambda i: lo + (i + 0.5) * step  # noqa: E731
    poc_i = max(range(bins), key=lambda i: vol[i])
    # value area: grow from the POC until 70% of the volume is inside
    tot, inside, a, b = sum(vol), vol[poc_i], poc_i, poc_i
    while tot and inside < 0.7 * tot and (a > 0 or b < bins - 1):
        up = vol[b + 1] if b < bins - 1 else -1
        dn = vol[a - 1] if a > 0 else -1
        if up >= dn:
            b += 1
            inside += up
        else:
            a -= 1
            inside += dn
    mean = tot / bins if tot else 0
    sm = [sum(vol[max(0, i - 1):i + 2]) / len(vol[max(0, i - 1):i + 2]) for i in range(bins)]  # light smoothing
    hvn, i = [], 0
    while i < bins:  # contiguous runs above the threshold = one node
        if mean and sm[i] >= HVN_RATIO * mean:
            j = i
            while j + 1 < bins and sm[j + 1] >= HVN_RATIO * mean:
                j += 1
            pk = max(range(i, j + 1), key=lambda k: vol[k])
            hvn.append({"lo": lo + i * step, "hi": lo + (j + 1) * step, "peak": mid(pk),
                        "share": sum(vol[i:j + 1]) / tot})
            i = j + 1
        else:
            i += 1
    lvn = [mid(i) for i in range(1, bins - 1) if mean and sm[i] < 0.35 * mean and sm[i] <= sm[i - 1]
           and sm[i] <= sm[i + 1]]
    return {"lo": lo, "hi": hi, "step": step, "vol": vol, "poc": mid(poc_i), "val": lo + a * step,
            "vah": lo + (b + 1) * step, "hvn": hvn, "lvn": lvn}


def swings(cs: list, k: int = 3) -> tuple[list, list]:
    """Fractal pivots: a low lower than the k bars on each side (and the mirror for highs)."""
    lows, highs = [], []
    for i in range(k, len(cs) - k):
        win = cs[i - k:i + k + 1]
        if cs[i]["l"] == min(c["l"] for c in win):
            lows.append((cs[i]["l"], cs[i]["t"]))
        if cs[i]["h"] == max(c["h"] for c in win):
            highs.append((cs[i]["h"], cs[i]["t"]))
    return lows, highs


def pools(points: list, tol: float, lows: bool) -> list:
    """Cluster swing points within tol into pools. A pool's edge is its extreme (lowest low / highest high):
    that is where the stops under it sit. touches >= 2 = equal lows/highs = a real liquidity pool."""
    pts = sorted(points, key=lambda x: x[0])
    out = []
    for px, t in pts:
        if out and px - out[-1]["px"][0] <= tol:  # a pool spans at most tol (no chaining across a range)
            p = out[-1]
            p["px"].append(px)
            p["t"] = max(p["t"], t)
            p["_last"] = px
        else:
            out.append({"px": [px], "t": t, "_last": px})
    res = []
    for p in out:
        res.append({"edge": min(p["px"]) if lows else max(p["px"]), "touches": len(p["px"]),
                    "mean": sum(p["px"]) / len(p["px"]), "last_t": p["t"]})
    return res


def round_levels(px: float, span: float) -> list:
    """Round numbers within span of px at the most natural granularity (crowds cluster orders there)."""
    mag = 10 ** math.floor(math.log10(px))
    for unit in (mag / 2, mag / 4, mag / 10, mag / 20, mag / 40, mag / 100):
        lv = [round(x * unit, 10) for x in range(math.floor((px - span) / unit), math.ceil((px + span) / unit) + 1)]
        lv = [x for x in lv if abs(x - px) <= span]
        if len(lv) >= 2:
            return lv
    return []


def prior_day(cs: list) -> tuple[float, float] | None:
    if not cs:
        return None
    day = lambda t: int(t // 86_400_000)  # noqa: E731
    today = day(cs[-1]["t"])
    prev = [c for c in cs if day(c["t"]) == today - 1]
    return (max(c["h"] for c in prev), min(c["l"] for c in prev)) if prev else None


def stop_beyond(side: str, entry: float, a: float, lowpools: list, highpools: list, prof: dict,
                spread_px: float = 0.0, lone_ok: bool = False) -> dict:
    """The obvious stop and the stop beyond the liquidity, for a long (below) or a short (above).
    lone_ok: a single swing point counts as structure (daily bars: one daily swing low IS the weekly structure);
    intraday, a lone pivot is noise and the nearest equal lows/highs are the structure."""
    long = side.lower() in ("long", "buy", "l")
    sgn = 1 if long else -1
    pls = lowpools if long else highpools
    # nearest pool on the stop side, at least 0.25 ATR away (closer than that is noise inside the entry bar)
    cand = [p for p in pls if sgn * (entry - p["edge"]) >= 0.25 * a]
    if not cand:
        far = entry - sgn * 1.5 * a
        return {"obvious": None, "zone_edge": far, "stop": far - sgn * (BUFFER_ATR * a + 2 * spread_px),
                "why": ["no swing pool on this side in the window: 1.5 ATR + buffer fallback"]}
    # structure = the nearest pool the market has tested twice (equal lows/highs); a lone pivot only if none
    multi = [p for p in cand if p["touches"] >= 2]
    near = max(cand if lone_ok else (multi or cand), key=lambda p: sgn * p["edge"])
    why = [f"nearest pool {near['edge']:.6g} ({near['touches']} touch{'es' if near['touches'] > 1 else ''})"]
    edge = near["edge"]
    # a volume node sitting on/just behind the pool defends it: the real zone ends at the node's far edge
    for h in prof.get("hvn", []):
        far_edge = h["lo"] if long else h["hi"]
        near_edge = h["hi"] if long else h["lo"]
        overlaps = sgn * (near_edge - edge) >= -SWEEP_ATR * a  # touches the pool (entry may sit inside the node)
        behind = sgn * (edge - far_edge) > 0 and sgn * (edge - far_edge) <= 1.5 * a
        if overlaps and behind:
            edge = far_edge
            why.append(f"volume node {h['lo']:.6g}-{h['hi']:.6g} ({h['share'] * 100:.0f}% of volume) defends it")
    # a second pool just behind gets swept in the same flush
    # (chained at most 1 ATR past the defended zone: beyond that it is a different, bigger move)
    zone, changed = edge, True
    while changed:
        changed = False
        for p in pls:
            gap = sgn * (edge - p["edge"])
            if 0 < gap <= SWEEP_ATR * a and sgn * (zone - p["edge"]) <= 1.0 * a:
                edge = p["edge"]
                why.append(f"second pool {p['edge']:.6g} within {SWEEP_ATR} ATR behind: same sweep")
                changed = True
    stop = edge - sgn * (BUFFER_ATR * a + 2 * spread_px)
    # a stop must never sit just in front of a further pool: a sweep of that pool takes the stop with it
    # (Dec 3: the chain stopped at XYZ100's 27,035 and printed 26,978, 23 pts above the 26,955x5 equal lows)
    # (walks a staircase of pools to its end: each step moves to a strictly farther pool, so it terminates)
    for _ in range(len(pls)):
        trap = [p for p in pls if 0 <= sgn * (stop - p["edge"]) <= SWEEP_ATR * a]
        if not trap:
            break
        p = min(trap, key=lambda q: sgn * q["edge"])  # the farthest pool inside the window
        why.append(f"pool {p['edge']:.6g} sat {abs(stop - p['edge']) / a:.2f} ATR behind the stop: moved past it")
        edge = p["edge"]
        stop = edge - sgn * (BUFFER_ATR * a + 2 * spread_px)
    why.append(f"+{BUFFER_ATR} ATR + 2x spread buffer")
    obvious = near["edge"] - sgn * 0.05 * a
    return {"obvious": obvious, "zone_edge": edge, "stop": stop, "why": why}


def frames(horizon_h: float) -> dict:
    """The structure a stop must survive grows with the holding: a 2-hour trade hides behind 15-minute swings, a
    three-week holding behind the daily swings and the weekly lows. (interval, bars) for the volume profile, the
    swing points and the ATR that sets every buffer."""
    if horizon_h <= 24:
        return {"prof": ("15m", 480), "swing": ("15m", 288), "atr": ("1h", 120), "label": "intraday (15m swings)",
                "lone_ok": False}
    if horizon_h <= 5 * 24:
        return {"prof": ("1h", 480), "swing": ("1h", 240), "atr": ("4h", 90), "label": "multi-day (1h swings)",
                "lone_ok": False}
    return {"prof": ("4h", 540), "swing": ("1d", 150), "atr": ("1d", 60),
            "label": "multi-week (daily swings; the perp's own history is ~4 months: check the cash index's older lows)",
            "lone_ok": True}


def weights_line(equity: float, entry: float, stop: float) -> str:
    """Portfolio sizing at this stop: what a weight (notional / equity) loses if the stop fills, and the largest
    weight the 5% cap allows (funding over the horizon comes on top: `desk open` adds it)."""
    from .core import MAX_GROSS_X, MAX_RISK_PCT, per_unit_loss, stop_slippage_floor
    per_w = per_unit_loss(entry, stop, slip=stop_slippage_floor()) / entry  # equity lost per 1.0x of weight
    if per_w <= 0:
        return "weights: n/a"
    mx = min(MAX_GROSS_X, MAX_RISK_PCT / 100 / per_w)
    return ("weights: " + "  ".join(f"{w:g}x loses {w * per_w * 100:.1f}%" for w in (0.25, 0.5, 1.0))
            + f"   largest weight inside the {MAX_RISK_PCT:g}% cap: {mx:.2f}x")


def size_at(equity: float, entry: float, stop: float, risk_pct: float) -> dict:
    """Same per-unit loss model as core.plan_trade (fees both sides + stop slippage; funding is added there)."""
    from .core import per_unit_loss, stop_slippage_floor
    per_unit = per_unit_loss(entry, stop, slip=stop_slippage_floor())
    size = equity * risk_pct / 100 / per_unit if per_unit else 0
    notional = size * entry
    return {"size": size, "notional": notional, "lev": notional / equity if equity else 0}


def report(c: str, px: float, spread_bp: float, cs_prof: list, cs_swing: list, cs_atr: list, side: str | None,
           entry: float | None, tp: float | None, equity: float, risk_pcts=(2.0, 3.0, 5.0),
           vol: dict | None = None, horizon_h: float | None = None, atr_label: str = "1h", frame: str = "",
           lone_ok: bool = False) -> str:
    a = atr(cs_atr)
    prof = profile(cs_prof)
    lows, highs = swings(cs_swing)
    lp, hp = pools(lows, TOL_ATR * a, True), pools(highs, TOL_ATR * a, False)
    span = 4 * a
    L = [f"{c} px {px:.6g}  ATR({atr_label}) {a:.4g} ({a / px * 100:.2f}%)  spread {spread_bp:.1f}bp  "
         f"profile {len(cs_prof)} bars, swings {len(cs_swing)} bars{f'  [{frame}]' if frame else ''}"]
    L.append(f"  POC {prof['poc']:.6g}  value area {prof['val']:.6g}-{prof['vah']:.6g}  "
             f"range {prof['lo']:.6g}-{prof['hi']:.6g}")
    near_h = [h for h in prof["hvn"] if h["lo"] - span <= px <= h["hi"] + span]
    if near_h:
        L.append("  volume nodes (HVN, defended):  " + "  ".join(
            f"{h['lo']:.6g}-{h['hi']:.6g} ({h['share'] * 100:.0f}%)" for h in near_h))
    near_l = [x for x in prof["lvn"] if abs(x - px) <= span]
    gaps = []  # merge neighbouring gap bins into ranges
    for x in near_l:
        if gaps and x - gaps[-1][1] <= 1.5 * prof["step"]:
            gaps[-1][1] = x
        else:
            gaps.append([x, x])
    if gaps:
        L.append("  volume gaps (LVN, fast):       " + "  ".join(
            f"{g[0]:.6g}" if g[0] == g[1] else f"{g[0]:.6g}-{g[1]:.6g}" for g in gaps))
    fmt = lambda p: f"{p['edge']:.6g}{'x' + str(p['touches']) if p['touches'] > 1 else ''}"  # noqa: E731
    L.append("  pools above (stops of shorts): " + ("  ".join(fmt(p) for p in sorted(
        [p for p in hp if px < p["edge"] <= px + span], key=lambda p: p["edge"])) or "none within 4 ATR"))
    L.append("  pools below (stops of longs):  " + ("  ".join(fmt(p) for p in sorted(
        [p for p in lp if px - span <= p["edge"] < px], key=lambda p: -p["edge"])) or "none within 4 ATR"))
    pd = prior_day(cs_swing)
    rl = round_levels(px, 2 * a)
    L.append(f"  prior UTC day H/L: {f'{pd[0]:.6g} / {pd[1]:.6g}' if pd else 'n/a'}   round numbers: "
             + " ".join(f"{x:g}" for x in rl))
    sides = [side] if side else ["long", "short"]
    for sd in sides:
        e = entry or px
        s = stop_beyond(sd, e, a, lp, hp, prof, spread_bp / 1e4 * px, lone_ok=lone_ok)
        dist = abs(e - s["stop"])
        L.append(f"  {sd.upper()} from {e:.6g}: obvious stop {s['obvious']:.6g}" if s["obvious"] is not None
                 else f"  {sd.upper()} from {e:.6g}: no obvious stop")
        L.append(f"     BEYOND-LIQUIDITY stop {s['stop']:.6g}  ({dist / e * 100:.2f}% / {dist / a:.1f} ATR away)  "
                 + "; ".join(s["why"]))
        sizes = []
        for rp in risk_pcts:
            z = size_at(equity, e, s["stop"], rp)
            sizes.append(f"{rp:g}% -> ${z['notional']:.0f} ({z['lev']:.1f}x)")
        from .core import MAX_GROSS_X
        L.append(f"     size on ${equity:.0f}: " + "  ".join(sizes) + f"   (the book's cap {MAX_GROSS_X:g}x of NAV; min "
                 f"order $10)")
        L.append("     " + weights_line(equity, e, s["stop"]))
        if tp:
            L.append(f"     R:R to TP {tp:g}: {abs(tp - e) / dist:.2f}")
        if vol and horizon_h:
            from . import odds
            if s["obvious"] is not None:
                ob = odds.assess(e, s["obvious"], None, horizon_h, vol)
                L.append(f"     obvious stop: noise touches it {ob['p_stop'] * 100:.0f}% within {horizon_h:g}h "
                         f"({ob['stop_sd']:.2f} sd)")
            from .core import TAKER_FEE, stop_slippage_floor
            L.append("     " + odds.describe(odds.assess(e, s["stop"], tp, horizon_h, vol,
                                                         2 * TAKER_FEE + stop_slippage_floor())))
    return "\n".join(L)


def weekly(bars: list) -> list:
    """Daily bars ({t, h, l, c}, t in epoch seconds or ms) -> weekly bars (ISO weeks), oldest first."""
    out: dict = {}
    for b in bars:
        t = b["t"] / (1000 if b["t"] > 1e11 else 1)
        wk = time.strftime("%G-%V", time.gmtime(t))
        w = out.setdefault(wk, {"t": b["t"], "h": b["h"], "l": b["l"], "c": b["c"]})
        w.update(h=max(w["h"], b["h"]), l=min(w["l"], b["l"]), c=b["c"])
    return [out[k] for k in sorted(out)]


def cash_levels(name: str, px: float, bars: list, max_lev: int, equity: float, fund_frac: float = 0.0) -> list[str]:
    """Where a thesis breaks, from the underlying's own long history (the perps have a few months): the 52-week and
    2-year lows, the 200- and 100-day averages, the weekly swing lows below the price, and the disaster stop near
    liquidation. For each candidate: its distance, the effective leverage it needs (the stop at most 90% of the way to
    liquidation) and the largest weight the 5% cap allows there (fees, 20 bp slippage and funding included)."""
    from . import core as K
    if len(bars) < 60:
        return [f"THESIS-BREAK LEVELS: no long history for {name} (the perp's own swings above are all there is)"]
    note = ""
    k = px / bars[-1]["c"] if bars[-1].get("c") else 1.0
    if not 0.8 <= k <= 1.25:  # listed in another currency (KRW, HKD, CNY, JPY, INR...): read the levels in the perp's terms
        bars = [dict(b, h=b["h"] * k, l=b["l"] * k, c=b["c"] * k) for b in bars]
        note = (f"; the listing trades in another currency: its history is scaled by the perp's price over its last "
                f"close ({k:.4g}), so each level keeps its distance from today's price")
    cl = [b["c"] for b in bars]
    lows = [b["l"] for b in bars if b.get("l")]
    cands = []
    lo52 = min(lows[-252:])
    cands.append(("52-week low", lo52))
    if len(lows) > 260:
        cands.append(("2-year low", min(lows)))
    for n in (200, 100):
        if len(cl) >= n:
            cands.append((f"{n}-day average", sum(cl[-n:]) / n))
    wk = weekly(bars)
    sw = [wk[i]["l"] for i in range(2, len(wk) - 2)
          if wk[i]["l"] <= min(wk[j]["l"] for j in range(i - 2, i + 3))]
    below = sorted({round(x, 6) for x in sw if x < px}, reverse=True)[:4]
    cands += [("weekly swing low", x) for x in below]
    dis = K.liq_stop(px, True, K.DEFAULT_LEVERAGE, max_lev)
    core = name.split(":")[-1] in K.CORE_COINS
    cands.append(((f"disaster stop ({K.LIQ_STOP_FRAC * 100:.0f}% of the way to liquidation at {K.DEFAULT_LEVERAGE:g}x)"
                   if core else f"near liquidation at {K.DEFAULT_LEVERAGE:g}x (--stop liq; counts in the caps)"), dis))
    L = [f"THESIS-BREAK LEVELS for a long ({name}'s underlying, {len(bars)} daily closes; the stop goes a little "
         f"beyond the level that kills the thesis{note}):"]
    for label, lv in sorted(cands, key=lambda kv: -kv[1]):
        if not lv or lv >= px:
            L.append(f"  {label:<44} {lv:.6g}  (above the price)")
            continue
        d = (px - lv) / px
        lev = K.lev_for_stop(d, max_lev)
        loss_w = d + 2 * K.TAKER_FEE + K.STOP_SLIPPAGE * (1 - d) + fund_frac
        w = K.MAX_RISK_PCT / 100 / loss_w if loss_w > 0 else float("nan")
        L.append(f"  {label:<44} {lv:.6g}  {d * 100:5.1f}% below  needs {lev:.1f}x or less  "
                 f"5% cap -> weight <= {w:.2f}x" + ("  (too far: past liquidation even at 1x)" if lev < 1 else ""))
    return L


def now_ms() -> int:
    return int(time.time() * 1000)
