"""Good Man charts: (1) the 10 best men among the 100 largest vs the market, (2) best vs worst fifth per quality."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

H = Path(__file__).parent; D = H / "data"
sys.path.insert(0, str(H))
from test import fifths, LAST
TEXT, TEXT2, GRID, AXIS = "#191919", "#666666", "#ececec", "#c8c8c8"
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
pct = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:+.0f}%".replace("-", "−") if v else "0%")


def style(ax, years=True):
    ax.axhline(0, color=AXIS, lw=0.8, zorder=1)
    ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=TEXT2, labelsize=8, length=0)
    ax.yaxis.set_major_formatter(pct)
    if years:
        ax.xaxis.set_major_locator(mdates.YearLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))


def story(out):
    nav = pd.read_csv(D / "story_navs.csv", index_col=0, parse_dates=True).dropna(how="all")
    wk = nav.resample("W-FRI").last()
    wk = pd.concat([nav.iloc[[0]], wk[wk.index > nav.index[0]]])
    wk.index = wk.index.where(wk.index <= nav.index[-1], nav.index[-1])
    ret = (wk / wk.iloc[0] - 1) * 100
    series = [("Good Man 10", BLUE, 1.1), ("Equal-weight top 100", ORANGE, 0.7), ("QQQ", AQUA, 0.7), ("SPY", YELLOW, 0.7)]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig, ax = plt.subplots(figsize=(8, 5), dpi=200)
    fig.subplots_adjust(left=0.08, right=0.72, top=0.82, bottom=0.15)
    ends = []
    for name, col, lw in series:
        s = ret[name].dropna()
        ax.plot(s.index, s.values, color=col, lw=lw, zorder=3 if name == "Good Man 10" else 2,
                solid_joinstyle="round", solid_capstyle="round")
        ends.append([s.values[-1], name, col])
    lo, hi = ax.get_ylim(); ends.sort(key=lambda e: e[0])
    ys, gap = [e[0] for e in ends], (hi - lo) * 0.05
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + gap)
    x0 = ret.index[-1] + pd.Timedelta(days=18)
    for (v, name, col), y in zip(ends, ys):
        ax.plot([x0, x0 + pd.Timedelta(days=35)], [y, y], color=col, lw=2.2, clip_on=False, solid_capstyle="round")
        ax.text(x0 + pd.Timedelta(days=48), y, f"{name}  {v:+.0f}%".replace("-", "−"), va="center", ha="left",
                color=TEXT, fontsize=8.5, clip_on=False)
    style(ax)
    ax.set_xlim(ret.index[0] - pd.Timedelta(days=8), ret.index[-1] + pd.Timedelta(days=4))
    fig.text(0.08, 0.935, "The 10 best “Good Men” among the 100 largest US companies", fontsize=13.5,
             weight="bold", color=TEXT, ha="left")
    fig.text(0.08, 0.88, "Total return since Mar 31, 2023, rebalanced monthly, after fees (weekly closes to Dec 4, 2026)",
             fontsize=9, color=TEXT2, ha="left")
    fig.text(0.08, 0.055, "Good Man: top half of its sector on money (profit and cash margins, net cash), then ranked "
             "by the average of trust, wisdom,", fontsize=7.3, color=TEXT2, ha="left")
    fig.text(0.08, 0.025, "vision and looks (name sound). Rules fixed before the run. Backtest, not live trading.",
             fontsize=7.3, color=TEXT2, ha="left")
    fig.savefig(out, dpi=200); plt.close(fig)


def pillars(out):
    G = pd.read_csv(D / "grades.csv", parse_dates=["month"])
    T = G[G.month <= LAST]
    keys = [("good_man", "Good Man"), ("money", "Money (the gate)"), ("trust", "Trust"),
            ("wisdom", "Wisdom"), ("vision", "Vision"), ("looks", "Looks (name sound)")]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    fig, axes = plt.subplots(2, 3, figsize=(10, 6.2), dpi=200, sharey=True)
    fig.subplots_adjust(left=0.065, right=0.975, top=0.80, bottom=0.12, hspace=0.42, wspace=0.12)
    for ax, (k, title) in zip(axes.flat, keys):
        f = fifths(T, k)
        idx = [f.index[0] - pd.offsets.MonthEnd(0)] + [m + pd.offsets.MonthEnd(1) for m in f.index]
        ends = []
        for col, c, lw in [("q4", BLUE, 1.1), ("q0", ORANGE, 0.8)]:
            path = np.r_[0, ((1 + f[col]).cumprod().values - 1) * 100]
            ax.plot(idx, path, color=c, lw=lw, solid_joinstyle="round")
            ends.append(path[-1])
        lo_, hi_ = sorted(ends); mid = (lo_ + hi_) / 2; half = max((hi_ - lo_) / 2, 3.2)   # keep labels apart
        for v in ends:
            y = mid + half if v == hi_ else mid - half
            ax.annotate(f"{v:+.0f}%".replace("-", "−"), (idx[-1], y), xytext=(4, 0),
                        textcoords="offset points", va="center", fontsize=7.5, color=TEXT, annotation_clip=False)
        sp = (f.q4 - f.q0)
        ann = lambda s: ((1 + s).prod() ** (12 / len(s)) - 1) * 100
        ax.set_title(title, loc="left", fontsize=10, weight="bold", color=TEXT, pad=14)
        ax.text(0, 1.02, f"best {ann(f.q4):+.1f}%/yr vs worst {ann(f.q0):+.1f}%/yr".replace("-", "−"),
                transform=ax.transAxes, fontsize=7.5, color=TEXT2)
        style(ax)
        ax.set_xticks(pd.to_datetime(["2024-01-01", "2025-01-01", "2026-01-01"]))
        ax.set_xlim(idx[0] - pd.Timedelta(days=10), idx[-1] + pd.Timedelta(days=110))
    fig.text(0.065, 0.945, "Good Man qualities: the best fifth vs the worst fifth", fontsize=13.5, weight="bold",
             color=TEXT, ha="left")
    fig.text(0.065, 0.905, "S&P 500 companies ranked within their own sector each month, equal weight, total return "
             "since Mar 31, 2023 (to Nov 30, 2026)", fontsize=8.8, color=TEXT2, ha="left")
    # legend (two series): short line keys
    for i, (lab, c) in enumerate([("Best fifth", BLUE), ("Worst fifth", ORANGE)]):
        x = 0.065 + i * 0.13
        fig.add_artist(matplotlib.lines.Line2D([x, x + 0.025], [0.868, 0.868], color=c, lw=2.2, solid_capstyle="round"))
        fig.text(x + 0.032, 0.868, lab, va="center", fontsize=8.5, color=TEXT)
    fig.text(0.065, 0.035, "Before fees. Each fifth holds ~95 stocks, about a fifth of every sector. Rules fixed before "
             "the run. Backtest, not live trading.", fontsize=7.3, color=TEXT2, ha="left")
    fig.savefig(out, dpi=200); plt.close(fig)


if __name__ == "__main__":
    story(sys.argv[1]); pillars(sys.argv[2])
