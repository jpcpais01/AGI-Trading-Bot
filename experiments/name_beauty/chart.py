"""Growth of $1 since Dec 31, 2021: beautiful-name basket vs baselines, with the random-name placebo band."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

H = Path(__file__).parent; D = H / "data"
SERIES = [("Beautiful 10", "#257de0", 2.6), ("Equal-weight top 100", "#f47230", 1.8), ("QQQ", "#00b894", 1.8),
          ("SPY", "#f2a600", 1.8), ("Ugly 10", "#ee7fac", 1.8)]
TEXT, TEXT2, GRID, BAND = "#191919", "#666666", "#e6e6e6", "#d9d9d9"


def main(out, title, subtitle):
    nav = pd.read_csv(D / "navs.csv", index_col=0, parse_dates=True)
    hold = json.load(open(D / "holdings.json"))
    reb = pd.to_datetime(hold["dates"])
    sims = np.load(D / "placebo_paths.npy")
    x_band = list(reb) + [nav.index[-1]]
    lo, hi = np.percentile(sims, 5, axis=0), np.percentile(sims, 95, axis=0)

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig, ax = plt.subplots(figsize=(8, 5), dpi=200)
    fig.subplots_adjust(left=0.08, right=0.74, top=0.83, bottom=0.14)
    ax.fill_between(x_band, lo, hi, color=BAND, lw=0, label="Random names, 90% band (1,000 runs)", zorder=1)
    ends = []
    for name, col, lw in SERIES:
        s = nav[name].dropna()
        ax.plot(s.index, s.values, color=col, lw=lw, label=name, zorder=3 if name.startswith("Beautiful") else 2,
                solid_capstyle="round")
        ends.append([s.values[-1], name, col])
    ends.sort(key=lambda e: e[0])
    ymin, ymax = ax.get_ylim(); gap = (ymax - ymin) * 0.045
    ys = [e[0] for e in ends]
    for i in range(1, len(ys)):                      # nudge labels apart, keep their order
        ys[i] = max(ys[i], ys[i - 1] + gap)
    xr = nav.index[-1] + pd.Timedelta(days=25)
    for (v, name, col), y in zip(ends, ys):
        ax.plot([nav.index[-1], xr], [v, y], color=col, lw=0.8, clip_on=False)
        ax.plot([xr], [y], "o", color=col, ms=5, clip_on=False)
        ax.text(xr + pd.Timedelta(days=18), y, f"{name}  ${v:.2f}", va="center", ha="left", color=TEXT,
                fontsize=9, clip_on=False)
    ax.axhline(1, color="#bdbdbd", lw=0.8, zorder=0)
    ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    for s in ["left", "bottom"]:
        ax.spines[s].set_color("#bdbdbd")
    ax.tick_params(colors=TEXT2, labelsize=9)
    ax.set_xlim(nav.index[0] - pd.Timedelta(days=20), nav.index[-1] + pd.Timedelta(days=10))
    ax.xaxis.set_major_locator(mdates.YearLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v:.2f}"))
    ax.set_ylabel("Value of $1 invested on Dec 31, 2021", color=TEXT2, fontsize=9)
    ax.legend(loc="upper left", frameon=False, fontsize=8, ncol=2, labelcolor=TEXT)
    fig.text(0.08, 0.94, title, fontsize=13, weight="bold", color=TEXT, ha="left")
    fig.text(0.08, 0.885, subtitle, fontsize=9, color=TEXT2, ha="left")
    fig.text(0.08, 0.03, "Top 100 US companies by market cap each month; 10 bp per dollar traded; total returns "
             "(Yahoo Finance). Backtest, not live trading.", fontsize=7.5, color=TEXT2, ha="left")
    fig.savefig(out, dpi=200)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
