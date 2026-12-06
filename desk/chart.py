"""The daily chart: the desk's NAV since the period's start against index and sector perps on trade.xyz.

João, 2026-12-06: "every day send here the graph pnl of our portfolio, compared with sp500, xyz100, dram, energy etf
and medicine etf (all from hyperliquid)". `python -m desk chart` draws it as a PNG in the project files and prints the
numbers; the daily chart task posts both.

Read-only by construction: it reads journal/state.json and Hyperliquid's public /info endpoint (account value
history, the cash-flow ledger, candles, marks) and nothing else. It never writes the journal and never trades.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import core as K

# What the book is measured against, all perps on trade.xyz. Hyperliquid lists no broad health-care ETF (no XLV on
# any of its dexes, checked 2026-12-06): XBI, the SPDR S&P Biotech ETF, is the closest to "medicine". DRAM is the
# Roundhill Memory ETF; XLE the Energy Select Sector SPDR.
BENCHMARKS = [("XYZ100", "XYZ100", "Nasdaq-100"), ("SP500", "SP500", ""), ("DRAM", "DRAM", "memory ETF"),
              ("XLE", "XLE", "energy ETF"), ("XBI", "XBI", "biotech ETF")]
OUT_DIR = Path(os.environ.get("DESK_CHART_DIR") or "/mnt/project-files/desk-charts")

# The look (the dataviz skill's validated categorical order: adjacent CVD dE >= 11.8 on white; the four light slots
# under 3:1 contrast are relieved by the direct labels).
INK, INK2, GRID, BASE, SHADE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#f4f4f4"
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]  # the portfolio first, then BENCHMARKS
_IV_MS = {"1m": 60_000, "5m": 300_000, "15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}
DAY_MS = 86_400_000


# ---------------------------------------------------------------- the data
def account_samples(user: str) -> dict[int, float]:
    """ms -> account value (USDC) from every view of Hyperliquid's portfolio history: about every 2 h over the last
    week, coarser before it. Each view's last sample is now."""
    pf = dict(K.info({"type": "portfolio", "user": user}) or [])
    out: dict[int, float] = {}
    for view in ("allTime", "month", "week", "day"):
        for t, v in (pf.get(view) or {}).get("accountValueHistory", []):
            out[int(t)] = float(v)
    return out


def unit_steps(st: dict, samples: dict[int, float], pending: list[dict]) -> list[tuple[int, float]]:
    """(ms, units added) per cash flow since the start: the ones the desk has booked (state.json `flows`, priced at
    that moment's NAV), then `pending` ones from the ledger that it has not booked yet, priced the way sync_flows
    prices them (a sample at the flow's time, or up to a second after it, already includes it). So a deposit or a
    withdrawal never shows as P&L, even on a weekend when no council has run."""
    steps = [(int(f["ms"]), float(f["usd"]) / float(f["nav"])) for f in st.get("flows", []) if f.get("nav")]
    units = float(st["start_equity"]) + sum(u for _, u in steps)
    booked = {int(f["ms"]) for f in st.get("flows", [])}
    for f in sorted(pending, key=lambda x: x["ms"]):
        if f["ms"] in booked or f["ms"] <= int(st["start_ms"]):
            continue
        before = [t for t in samples if t <= f["ms"] + 1000]
        if not before or not units:
            continue
        t = max(before)
        eq = samples[t] - f["usd"] if t >= f["ms"] else samples[t]
        if eq <= 0:
            continue
        steps.append((f["ms"], f["usd"] / (eq / units)))
        units += steps[-1][1]
    return sorted(steps)


def nav_series(st: dict, samples: dict[int, float], steps: list[tuple[int, float]]) -> list[tuple[int, float]]:
    """[(ms, NAV)] from the period's start (NAV 1.0): account value / units, the units changing at each cash flow."""
    start, units, i = int(st["start_ms"]), float(st["start_equity"]), 0
    out = [(start, 1.0)]
    for t in sorted(x for x in samples if x > start):
        while i < len(steps) and steps[i][0] <= t:
            units += steps[i][1]
            i += 1
        out.append((t, samples[t] / units))
    return out


def _candles(c: str, iv: str, start: int, end: int) -> list[dict]:
    return K.info({"type": "candleSnapshot", "req": {"coin": c, "interval": iv, "startTime": start,
                                                     "endTime": end}}) or []


def price_at(c: str, ms: int) -> float | None:
    """The perp's price at ms: the open of the finest candle that covers it (1-minute bars reach back ~3 days,
    hourly ones ~7 months)."""
    for iv, step in _IV_MS.items():
        hit = [r for r in _candles(c, iv, ms - step, ms + step) if int(r["t"]) <= ms < int(r["t"]) + step]
        if hit:
            return float(hit[0]["o"])
    return None


def price_series(c: str, start: int, now: int, mark: float | None) -> list[tuple[int, float]]:
    """[(ms, price)]: candle closes from the start (hourly up to 3 weeks, 4-hourly to 4 months, then daily), the live
    mark last."""
    span = now - start
    iv = "1h" if span <= 21 * DAY_MS else "4h" if span <= 120 * DAY_MS else "1d"
    pts = [(int(r["T"]), float(r["c"])) for r in _candles(c, iv, start, now) if start < int(r["T"]) <= now]
    return pts + [(now, mark)] if mark else pts


def collect(st: dict, now: int | None = None) -> dict:
    """Everything the chart shows: the portfolio's and each benchmark's % return since the period's start."""
    now = now or int(time.time() * 1000)
    start = int(st["start_ms"])
    user = K.address() or st.get("account")
    if not user:
        raise SystemExit("no account: set HL_ACCOUNT_ADDRESS or run from a journal with `account` in state.json")
    samples = account_samples(user)
    try:  # cash flows the desk has not booked yet (the ledger is read with the env's address only)
        pending = K.ledger_flows(int(st.get("flows_checked_ms") or start) + 1) if K.address() else []
    except Exception:  # noqa: BLE001  a chart without them is still right unless money just moved
        pending = []
    navs = nav_series(st, samples, unit_steps(st, samples, pending))
    meta, ctxs = K.info({"type": "metaAndAssetCtxs", "dex": K.DEX})
    marks = {u["name"]: float(x["markPx"]) for u, x in zip(meta["universe"], ctxs) if x.get("markPx")}
    series = [{"name": "Portfolio", "what": "", "color": COLORS[0],
               "pts": [(t, (v - 1) * 100) for t, v in navs]}]
    for (sym, name, what), color in zip(BENCHMARKS, COLORS[1:]):
        c = K.coin(sym)
        base = float(st["bench_start_px"]) if c == st.get("bench") and st.get("bench_start_px") else price_at(c, start)
        if not base:
            continue
        pts = price_series(c, start, now, marks.get(c))
        series.append({"name": name, "what": what, "color": color,
                       "pts": [(start, 0.0)] + [(t, (p / base - 1) * 100) for t, p in pts]})
    return {"start": start, "now": now, "nav": navs[-1][1], "equity": samples[max(samples)] if samples else None,
            "series": series}


# ---------------------------------------------------------------- the picture
def _pct(v: float, d: int = 2) -> str:
    return f"{v:+.{d}f}%".replace("-", "−")


def spread(ys: list[float], gap: float) -> list[float]:
    """Label heights at least `gap` apart, each as close to its own line's end as the others allow."""
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    pos = [ys[i] for i in order]
    for _ in range(200):
        moved = False
        for k in range(1, len(pos)):
            if pos[k] - pos[k - 1] < gap - 1e-12:
                mid = (pos[k] + pos[k - 1]) / 2
                pos[k - 1], pos[k] = mid - gap / 2, mid + gap / 2
                moved = True
        if not moved:
            break
    out = [0.0] * len(ys)
    for k, i in enumerate(order):
        out[i] = pos[k]
    return out


def _weekends(start: int, now: int) -> list[tuple[datetime, datetime]]:
    """US weekend closes inside the window: Friday 16:00 to Monday 09:30 New York time."""
    ny = ZoneInfo("America/New_York")
    d = datetime.fromtimestamp(start / 1000, ny).date() - timedelta(days=7)
    end = datetime.fromtimestamp(now / 1000, ny).date()
    out = []
    while d <= end:
        if d.weekday() == 4:
            a = datetime(d.year, d.month, d.day, 16, 0, tzinfo=ny)
            m = d + timedelta(days=3)
            b = datetime(m.year, m.month, m.day, 9, 30, tzinfo=ny)
            out.append((a.astimezone(timezone.utc), b.astimezone(timezone.utc)))
        d += timedelta(days=1)
    return out


def render(data: dict, path: Path) -> Path:
    """The PNG, sized for a phone: 8 x 5 in at 200 dpi, every line named at its end."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter, MaxNLocator

    plt.rcParams.update({"font.family": ["Inter", "DejaVu Sans"], "font.size": 10, "axes.unicode_minus": True})
    utc, dpi, fs = timezone.utc, 200, 10  # fs: the labels' size
    t0, t1 = (datetime.fromtimestamp(x / 1000, utc) for x in (data["start"], data["now"]))
    series = data["series"]
    fig = plt.figure(figsize=(8, 5), dpi=dpi, facecolor="white")
    ax = fig.add_axes((0.075, 0.15, 0.58, 0.65))

    for a, b in _weekends(data["start"], data["now"]):
        if b > t0 and a < t1:
            ax.axvspan(max(a, t0), min(b, t1), color=SHADE, lw=0, zorder=0)
    ax.axhline(0, color=BASE, lw=1.0, zorder=1)
    for i, s in reversed(list(enumerate(series))):  # the portfolio drawn last, on top
        xs = [datetime.fromtimestamp(t / 1000, utc) for t, _ in s["pts"]]
        ax.plot(xs, [v for _, v in s["pts"]], color=s["color"], lw=2.4 if i == 0 else 1.3, solid_capstyle="round",
                solid_joinstyle="round", zorder=4 if i == 0 else 3)
        ax.scatter([xs[-1]], [s["pts"][-1][1]], s=40 if i == 0 else 24, color=s["color"], edgecolors="white",
                   linewidths=1.2, zorder=5, clip_on=False)

    vals = [v for s in series for _, v in s["pts"]]
    lo, hi = min(vals + [0.0]), max(vals + [0.0])
    pad = max((hi - lo) * 0.06, 0.1)
    ax.set_ylim(lo - pad, hi + pad)
    ax.set_xlim(t0, t1)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=7, steps=[1, 2, 2.5, 5, 10]))
    ax.yaxis.set_major_formatter(FuncFormatter(
        lambda v, _: "0%" if abs(v) < 1e-9 else _pct(v, 0 if abs(v - round(v)) < 1e-9 else 1)))
    days = (data["now"] - data["start"]) / DAY_MS
    if days <= 12:
        loc, fmt = mdates.DayLocator(tz=utc), "%a %-d"
    elif days <= 80:
        loc, fmt = mdates.WeekdayLocator(byweekday=mdates.MO, tz=utc), "%b %-d"
    else:
        loc, fmt = mdates.MonthLocator(tz=utc), "%b"
    ax.xaxis.set_major_locator(loc)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: mdates.num2date(x, utc).strftime(fmt)))
    ax.grid(axis="y", color=GRID, lw=0.7, zorder=0)
    ax.tick_params(length=0, labelsize=9, colors=INK2, pad=5)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(BASE)

    # Direct labels at the right edge: every line's return and name, spread so none overlap.
    fig.canvas.draw()
    box = ax.get_window_extent()
    y0, y1 = ax.get_ylim()
    gap = 1.7 * fs / 72 * dpi * (y1 - y0) / box.height
    ends = [s["pts"][-1][1] for s in series]
    ys = spread(ends, gap)
    ax.set_ylim(min(y0, min(ys) - gap / 2), max(y1, max(ys) + gap / 2))
    lab = ax.get_yaxis_transform()  # x in axes fraction, y in data

    def frac(pt: float) -> float:  # points to the right of the axes, as an axes fraction
        return 1 + pt / 72 * dpi / box.width

    renderer = fig.canvas.get_renderer()
    for i, (s, y_end, y) in enumerate(zip(series, ends, ys)):
        ax.plot([1.0, frac(10)], [y_end, y], transform=lab, color=s["color"], lw=0.9, clip_on=False, zorder=2)
        weight = "bold" if i == 0 else "normal"
        ax.text(frac(54), y, _pct(y_end), transform=lab, ha="right", va="center", fontsize=fs, color=INK,
                fontweight=weight)
        name = ax.text(frac(60), y, s["name"], transform=lab, ha="left", va="center", fontsize=fs, color=INK,
                       fontweight=weight)
        if s.get("what"):  # the descriptor in the secondary ink, right after the name
            x = ax.transAxes.inverted().transform((name.get_window_extent(renderer).x1 + 0.05 * dpi, 0))[0]
            ax.text(x, y, f"\u00b7 {s['what']}", transform=lab, ha="left", va="center", fontsize=fs - 1.5,
                    color=INK2)

    port = series[0]["pts"][-1][1]
    bench = {s["name"]: s["pts"][-1][1] for s in series[1:]}
    title = f"Portfolio {_pct(port)} since {t0:%b} {t0.day}"
    if "XYZ100" in bench:
        diff = port - bench["XYZ100"]
        title += f", {abs(diff):.2f} pts {'ahead of' if diff >= 0 else 'behind'} the Nasdaq-100"
    left = 0.075
    fig.text(left, 0.93, title, fontsize=14, fontweight="bold", color=INK, ha="left", va="baseline")
    eq = f" \u00b7 NAV {data['nav']:.4f} (${data['equity']:,.2f})" if data.get("equity") else ""
    fig.text(left, 0.882, f"Since the book started, {t0:%a %b} {t0.day} {t0:%H:%M} UTC, to {t1:%a %b} {t1.day} "
                          f"{t1:%H:%M} UTC{eq}", fontsize=9, color=INK2, ha="left", va="baseline")
    fig.text(left, 0.845, "Every price is a Hyperliquid trade.xyz perp \u00b7 shaded: US market closed for the "
                          "weekend", fontsize=9, color=INK2, ha="left", va="baseline")
    fig.text(left, 0.05, "Portfolio = the desk's NAV: account value net of deposits and withdrawals, after fees and "
                         "funding.", fontsize=7, color=INK2, ha="left", va="baseline")
    fig.text(left, 0.022, "DRAM = Roundhill Memory ETF \u00b7 XLE = Energy Select Sector SPDR \u00b7 XBI = SPDR S&P "
                          "Biotech (Hyperliquid lists no broad health-care ETF)", fontsize=7, color=INK2, ha="left",
             va="baseline")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=dpi, facecolor="white")
    plt.close(fig)
    return path


def run(out_dir: Path | None = None) -> tuple[Path, list[str]]:
    """Draw today's chart; returns its path and the lines `desk chart` prints."""
    st = K.load_state()
    if not st.get("start_ms") or not st.get("start_equity"):
        raise SystemExit("the journal has no period start (journal/state.json start_ms): nothing to chart")
    data = collect(st)
    t1 = datetime.fromtimestamp(data["now"] / 1000, timezone.utc)
    path = render(data, (out_dir or OUT_DIR) / f"pnl-{t1:%Y%m%d-%H%M}.png")
    t0 = datetime.fromtimestamp(data["start"] / 1000, timezone.utc)
    port = data["series"][0]["pts"][-1][1]
    lines = [f"CHART {path}",
             f"since {t0:%Y-%m-%d %H:%M} UTC ({(data['now'] - data['start']) / DAY_MS:.1f} days), to {t1:%Y-%m-%d %H:%M}"
             f" UTC · NAV {data['nav']:.4f}" + (f" (${data['equity']:.2f})" if data.get("equity") else "")]
    for s in data["series"]:
        v = s["pts"][-1][1]
        lines.append(f"  {s['name']:<10} {v:+6.2f}%" + ("" if s is data["series"][0] else
                                                         f"   portfolio vs it {port - v:+.2f} pts"))
    return path, lines
