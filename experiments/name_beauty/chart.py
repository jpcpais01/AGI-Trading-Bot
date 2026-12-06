"""Cumulative total return since Dec 31, 2021: the best- and worst-sounding baskets vs the market (weekly closes)."""
import sys
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

D = Path(__file__).parent / "data"
SERIES = [("Beautiful 10", "#257de0", 1.0), ("Equal-weight top 100", "#f47230", 0.7), ("QQQ", "#00b894", 0.7),
          ("SPY", "#f2a600", 0.7), ("Ugly 10", "#ee7fac", 0.7)]
TEXT, TEXT2, GRID = "#191919", "#666666", "#ececec"


def main(out):
    nav = pd.read_csv(D / "navs.csv", index_col=0, parse_dates=True)
    wk = nav.resample("W-FRI").last()
    wk = pd.concat([nav.iloc[[0]], wk[wk.index > nav.index[0]]])
    wk.index = wk.index.where(wk.index <= nav.index[-1], nav.index[-1])
    ret = (wk / wk.iloc[0] - 1) * 100

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig, ax = plt.subplots(figsize=(8, 5), dpi=200)
    fig.subplots_adjust(left=0.08, right=0.735, top=0.82, bottom=0.15)
    ax.axhline(0, color="#c8c8c8", lw=0.8, zorder=1)
    ends = []
    for name, col, lw in SERIES:
        s = ret[name].dropna()
        ax.plot(s.index, s.values, color=col, lw=lw, zorder=3 if name == "Beautiful 10" else 2,
                solid_joinstyle="round", solid_capstyle="round")
        ends.append([s.values[-1], name, col])

    lo, hi = ax.get_ylim()
    ends.sort(key=lambda e: e[0])
    ys, gap = [e[0] for e in ends], (hi - lo) * 0.05
    for i in range(1, len(ys)):                       # keep labels apart, in the lines' order
        ys[i] = max(ys[i], ys[i - 1] + gap)
    x0 = ret.index[-1] + pd.Timedelta(days=22)
    for (v, name, col), y in zip(ends, ys):
        ax.plot([x0, x0 + pd.Timedelta(days=45)], [y, y], color=col, lw=2.2, clip_on=False, solid_capstyle="round")
        ax.text(x0 + pd.Timedelta(days=62), y, f"{name}  {v:+.0f}%", va="center", ha="left", color=TEXT,
                fontsize=8.5, clip_on=False)

    ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#c8c8c8")
    ax.tick_params(colors=TEXT2, labelsize=8.5, length=0)
    ax.set_xlim(ret.index[0] - pd.Timedelta(days=10), ret.index[-1] + pd.Timedelta(days=5))
    ax.xaxis.set_major_locator(mdates.YearLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:+.0f}%".replace("-", "\u2212") if v else "0%"))

    fig.text(0.08, 0.935, "The 10 best-sounding big US companies vs the market", fontsize=13.5, weight="bold",
             color=TEXT, ha="left")
    fig.text(0.08, 0.88, "Total return since Dec 31, 2021, rebalanced monthly, after fees (weekly closes to Dec 4, 2026)",
             fontsize=9, color=TEXT2, ha="left")
    fig.text(0.08, 0.055, "Each month: the 100 largest US companies by market value. Beautiful 10 / Ugly 10 = the "
             "best- and worst-sounding names among them,", fontsize=7.3, color=TEXT2, ha="left")
    fig.text(0.08, 0.025, "scored by a letters-only model trained on a blind agent's 1,000 beautiful and 1,000 ugly "
             "words. Backtest, not live trading.", fontsize=7.3, color=TEXT2, ha="left")
    fig.savefig(out, dpi=200)


if __name__ == "__main__":
    main(sys.argv[1])
