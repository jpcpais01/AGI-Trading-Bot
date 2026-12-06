"""Round 2 chart: best- vs worst-sounding fifth within sectors, per sound scale, Dec 2021 -> Nov 2026."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

B = Path(__file__).parent / "data" / "broad"
TEXT, TEXT2, GRID, AXIS, BLUE, ORANGE = "#191919", "#666666", "#ececec", "#c8c8c8", "#257de0", "#f47230"
M = "−"
pct = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:+.0f}%".replace("-", M) if v else "0%")


def main(out):
    scales = [("beauty", "Beautiful vs ugly", "best = most beautiful"), ("interest", "Interesting vs boring",
              "best = most interesting"), ("growth", "Growth vs decline", "best = most growth-sounding")]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    fig, axes = plt.subplots(1, 3, figsize=(10, 4.3), dpi=200, sharey=True)
    fig.subplots_adjust(left=0.065, right=0.965, top=0.70, bottom=0.17, wspace=0.14)
    for ax, (k, title, note) in zip(axes, scales):
        q = pd.read_csv(B / f"quintiles_{k}.csv", index_col=0, parse_dates=True)
        idx = [q.index[0]] + [m + pd.offsets.MonthEnd(1) for m in q.index]
        ends = []
        for col, c, lw in [("s4", BLUE, 1.1), ("s0", ORANGE, 0.8)]:
            path = np.r_[0, ((1 + q[col]).cumprod().values - 1) * 100]
            ax.plot(idx, path, color=c, lw=lw, solid_joinstyle="round"); ends.append(path[-1])
        lo, hi = sorted(ends); mid = (lo + hi) / 2; half = max((hi - lo) / 2, 3.0)
        for v in ends:
            ax.annotate(f"{v:+.0f}%".replace("-", M), (idx[-1], mid + half if v == hi else mid - half), xytext=(4, 0),
                        textcoords="offset points", va="center", fontsize=7.5, color=TEXT, annotation_clip=False)
        ann = lambda s: ((1 + s).prod() ** (12 / len(s)) - 1) * 100
        ax.set_title(title, loc="left", fontsize=10, weight="bold", color=TEXT, pad=14)
        ax.text(0, 1.02, f"best {ann(q.s4):+.1f}%/yr vs worst {ann(q.s0):+.1f}%/yr".replace("-", M),
                transform=ax.transAxes, fontsize=7.5, color=TEXT2)
        ax.axhline(0, color=AXIS, lw=0.8, zorder=1); ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
        for s in ["top", "right", "left"]:
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color(AXIS); ax.tick_params(colors=TEXT2, labelsize=8, length=0)
        ax.yaxis.set_major_formatter(pct)
        ax.set_xticks(pd.to_datetime(["2022-01-01", "2023-01-01", "2024-01-01", "2025-01-01", "2026-01-01"]))
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
        ax.set_xlim(idx[0] - pd.Timedelta(days=15), idx[-1] + pd.Timedelta(days=150))
    fig.text(0.065, 0.93, "Name sound: the best-sounding fifth vs the worst-sounding fifth", fontsize=13.5,
             weight="bold", color=TEXT, ha="left")
    fig.text(0.065, 0.875, "S&P 500 companies ranked within their own sector each month by how their name sounds, "
             "equal weight, total return since Dec 31, 2021", fontsize=8.6, color=TEXT2, ha="left")
    for i, (lab, c) in enumerate([("Best-sounding fifth", BLUE), ("Worst-sounding fifth", ORANGE)]):
        x = 0.065 + i * 0.19
        fig.add_artist(matplotlib.lines.Line2D([x, x + 0.025], [0.818, 0.818], color=c, lw=2.2, solid_capstyle="round"))
        fig.text(x + 0.032, 0.818, lab, va="center", fontsize=8.5, color=TEXT)
    fig.text(0.065, 0.045, "Sound scores from sound-only models trained on blind agents' word lists (2 agents for "
             "beauty and interest, 1 for growth). Before fees. Backtest.", fontsize=7.3, color=TEXT2, ha="left")
    fig.savefig(out, dpi=200); plt.close(fig)


if __name__ == "__main__":
    main(sys.argv[1])
