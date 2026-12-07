"""Round 3 charts (models.py output): the sound chart, the model portfolios, the pillars."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

H = Path(__file__).parent; D = H / "data"
TEXT, TEXT2, GRID, AXIS = "#191919", "#666666", "#ececec", "#c8c8c8"
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
M = "−"
fmt = lambda v: f"{v:+.0f}%".replace("-", M)
pct = matplotlib.ticker.FuncFormatter(lambda v, _: fmt(v) if v else "0%")


def style(ax):
    ax.axhline(0, color=AXIS, lw=0.8, zorder=1)
    ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=TEXT2, labelsize=8, length=0)
    ax.yaxis.set_major_formatter(pct)
    ax.xaxis.set_major_locator(mdates.YearLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))


def years(ax, first, last):
    ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(first, last + 1)])


def end_labels(ax, ends, x_end, min_gap_frac=0.055, names=True):
    """ends: [(value, label, color)]; labels at the right edge, pushed apart so they never overlap."""
    lo, hi = ax.get_ylim(); gap = (hi - lo) * min_gap_frac
    ends = sorted(ends, key=lambda e: e[0]); ys = [e[0] for e in ends]
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + gap)
    shift = max(0, ys[-1] - hi + gap / 2); ys = [y - shift for y in ys]
    for (v, name, col), y in zip(ends, ys):
        ax.annotate(f"{name}  {fmt(v)}" if names else fmt(v), (x_end, y), xytext=(6, 0), textcoords="offset points",
                    va="center", ha="left", fontsize=7.8, color=TEXT, annotation_clip=False)
        ax.plot([x_end], [v], marker="o", ms=2.6, color=col, clip_on=False, zorder=4)


def weekly(nav):
    nav = nav.dropna(); wk = nav.resample("W-FRI").last()
    wk = pd.concat([nav.iloc[[0]], wk[wk.index > nav.index[0]]])
    wk.index = wk.index.where(wk.index <= nav.index[-1], nav.index[-1])
    return (wk / wk.iloc[0] - 1) * 100


def fifth_path(f, col):
    idx = [f.index[0] - pd.offsets.MonthEnd(0)] + [m + pd.offsets.MonthEnd(1) for m in f.index]
    return pd.Series(np.r_[0, ((1 + f[col]).cumprod().values - 1) * 100], index=idx)


def header(fig, title, sub, x=0.06):
    fig.text(x, 0.945, title, fontsize=13.5, weight="bold", color=TEXT, ha="left")
    fig.text(x, 0.895, sub, fontsize=8.8, color=TEXT2, ha="left")


def sound_chart(out):
    R = json.load(open(D / "round3.json"))
    F = pd.read_csv(D / "round3_fifths.csv", parse_dates=["month"])
    NAV = pd.read_csv(D / "round3_navs.csv", index_col=0, parse_dates=True)
    key = "Sound: beautiful + interesting (since 2022)"
    f = F[F.model == key].set_index("month")[["q0", "q1", "q2", "q3", "q4"]]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4.9), dpi=200)
    fig.subplots_adjust(left=0.06, right=0.855, top=0.74, bottom=0.15, wspace=0.45)
    st = R[key]["fifths_test"]["fifths"]
    ends = []
    for col, c, lw, lab in [("q4", BLUE, 1.2, "Best fifth"), ("q0", ORANGE, 0.9, "Worst fifth")]:
        p = fifth_path(f, col); a.plot(p.index, p.values, color=c, lw=lw, solid_joinstyle="round")
        ends.append((p.values[-1], lab, c))
    style(a); years(a, 2022, 2026); end_labels(a, ends, f.index[-1] + pd.offsets.MonthEnd(1))
    a.set_title("Within each sector: best vs worst fifth", loc="left", fontsize=10, weight="bold", color=TEXT, pad=22)
    a.text(0, 1.035, f"best {st['q4']['ann']*100:+.1f}%/yr, worst {st['q0']['ann']*100:+.1f}%/yr; max drawdown "
           f"{st['q4']['maxdd']*100:.0f}% vs {st['q0']['maxdd']*100:.0f}%".replace("-", M),
           transform=a.transAxes, fontsize=7.6, color=TEXT2)
    series = [("Sound: beautiful + interesting (since 2022)", "Sound 30", BLUE, 1.2),
              ("RSP from 2021-12-31", "Equal-wt S&P", ORANGE, 0.8), ("QQQ from 2021-12-31", "QQQ", AQUA, 0.8),
              ("SPY from 2021-12-31", "SPY", YELLOW, 0.8)]
    ends = []
    for col, lab, c, lw in series:
        p = weekly(NAV[col]); b.plot(p.index, p.values, color=c, lw=lw, solid_joinstyle="round",
                                     zorder=3 if lab == "Sound 30" else 2)
        ends.append((p.values[-1], lab, c))
    style(b); years(b, 2022, 2026); end_labels(b, ends, p.index[-1])
    ps = R[key]["portfolio"]
    b.set_title("The 30 best-sounding, weighted by rank", loc="left", fontsize=10, weight="bold", color=TEXT, pad=22)
    n1 = lambda v: f"{v*100:+.1f}".replace("-", M)
    b.text(0, 1.035, f"{n1(ps['cagr'])}%/yr after fees; SPY {n1(R['SPY from 2021-12-31']['portfolio']['cagr'])}, "
           f"QQQ {n1(R['QQQ from 2021-12-31']['portfolio']['cagr'])}, equal-weight S&P "
           f"{n1(R['RSP from 2021-12-31']['portfolio']['cagr'])}",
           transform=b.transAxes, fontsize=7.6, color=TEXT2)
    header(fig, "Names that sound both beautiful and interesting",
           "S&P 500 companies as they were, ranked each month on the average of the two sound scores, Dec 31, 2021 to Dec 4, 2026")
    fig.text(0.06, 0.035, "Left: ~95 stocks per fifth, about a fifth of every sector, equal weight, before fees. Right: "
             "30 names, best 6.5% down to 0.2%, kept while in the top 45, 10 bp per trade. Backtest, not live trading.",
             fontsize=6.9, color=TEXT2, ha="left")
    fig.savefig(out, dpi=200); plt.close(fig)


def pillars_chart(out, panels, title, sub, first_year=2023):
    """panels: [(model label in round3.json, panel title)]: best vs worst within-sector fifth each."""
    R = json.load(open(D / "round3.json"))
    F = pd.read_csv(D / "round3_fifths.csv", parse_dates=["month"])
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    n = len(panels); cols = 2 if n == 4 else min(n, 3); rows = int(np.ceil(n / cols))
    head, foot, row_h = 1.55, 0.45, 3.1                       # inches
    H_in = head + foot + rows * row_h
    fig, axes = plt.subplots(rows, cols, figsize=(10, H_in), dpi=200, sharey=True, squeeze=False)
    fig.subplots_adjust(left=0.065, right=0.93, top=1 - (head + 0.05) / H_in, bottom=foot / H_in + 0.04,
                        hspace=0.62, wspace=0.22)
    y = lambda inch_from_top: 1 - inch_from_top / H_in
    for ax, (key, ptitle) in zip(axes.flat, panels):
        f = F[F.model == key].set_index("month")[["q0", "q1", "q2", "q3", "q4"]]
        ends = []
        for col, c, lw, lab in [("q4", BLUE, 1.2, "best"), ("q0", ORANGE, 0.9, "worst")]:
            pth = fifth_path(f, col); ax.plot(pth.index, pth.values, color=c, lw=lw, solid_joinstyle="round")
            ends.append((pth.values[-1], lab, c))
        style(ax); years(ax, first_year + 1, 2026)
        ax.set_xlim(pd.Timestamp(f"{first_year}-03-01"), pd.Timestamp("2027-01-10"))      # one time axis for all
        end_labels(ax, ends, f.index[-1] + pd.offsets.MonthEnd(1), min_gap_frac=0.07, names=False)
        st = R[key]["fifths_test"]; fq = st["fifths"]
        ax.set_title(ptitle, loc="left", fontsize=10, weight="bold", color=TEXT, pad=16)
        ax.text(0, 1.03, (f"best {fq['q4']['ann']*100:+.1f}%/yr vs worst {fq['q0']['ann']*100:+.1f}%/yr · t {st['t_nw']:+.1f}"
                          ).replace("-", M), transform=ax.transAxes, fontsize=7.5, color=TEXT2)
    for ax in axes.flat[n:]:
        ax.set_visible(False)
    fig.text(0.065, y(0.3), title, fontsize=13.5, weight="bold", color=TEXT, ha="left", va="top")
    fig.text(0.065, y(0.68), sub, fontsize=8.8, color=TEXT2, ha="left", va="top")
    for i, (lab, c) in enumerate([("Best fifth", BLUE), ("Worst fifth", ORANGE)]):
        x = 0.065 + i * 0.13
        fig.add_artist(matplotlib.lines.Line2D([x, x + 0.025], [y(1.08), y(1.08)], color=c, lw=2.2, solid_capstyle="round"))
        fig.text(x + 0.032, y(1.08), lab, va="center", fontsize=8.5, color=TEXT)
    fig.text(0.065, 0.2 / H_in, "Each fifth: ~95 stocks, about a fifth of every sector, equal weight, held a month, before "
             "fees. t: Newey-West t of the monthly best-minus-worst gap. Backtest, not live trading.",
             fontsize=6.9, color=TEXT2, ha="left")
    fig.savefig(out, dpi=200); plt.close(fig)


def models_chart(out, series, title, sub, foot, first_year=2023):
    """series: [(column in round3_navs.csv, label, color, linewidth)]; total return since the first date."""
    NAV = pd.read_csv(D / "round3_navs.csv", index_col=0, parse_dates=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    fig, ax = plt.subplots(figsize=(8.6, 5.2 + 0.18 * len(foot)), dpi=200)
    fig.subplots_adjust(left=0.08, right=0.76, top=0.8, bottom=0.08 + 0.035 * len(foot))
    ends = []
    for col, lab, c, lw in series:
        pth = weekly(NAV[col]); ax.plot(pth.index, pth.values, color=c, lw=lw, solid_joinstyle="round",
                                        zorder=3 if lw > 1 else 2)
        ends.append((pth.values[-1], lab, c))
    style(ax); years(ax, first_year + 1, 2026); end_labels(ax, ends, pth.index[-1], min_gap_frac=0.045)
    fig.text(0.08, 0.93, title, fontsize=13.5, weight="bold", color=TEXT, ha="left")
    fig.text(0.08, 0.88, sub, fontsize=8.8, color=TEXT2, ha="left")
    for i, line in enumerate(foot):
        fig.text(0.08, 0.02 + 0.03 * (len(foot) - 1 - i), line, fontsize=7.2, color=TEXT2, ha="left")
    fig.savefig(out, dpi=200); plt.close(fig)


if __name__ == "__main__":
    {"sound": sound_chart}[sys.argv[1]](sys.argv[2])
