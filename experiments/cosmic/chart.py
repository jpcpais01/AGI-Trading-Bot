"""The one survivor, drawn: Mercury-retrograde searches vs QQQ, where it sits among the random calendars, and the
older 18 years that were never used to pick it.

    python -m experiments.cosmic.chart      -> results/mercury_chart.png (and prints the numbers it draws)
"""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from . import bench, data  # noqa: E402
from .stress import M, evaluate, trends_signal  # noqa: E402

RESULTS = data.CACHE.parent / "results"
BLUE, ORANGE = "#257de0", "#f47230"                      # series 1 (QQQ), series 2 (the Mercury rule)
INK, INK2, GRID, AXIS, SHADE, LUCK = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#efefef", "#9c9c9c"
OLD = slice("2004-03-01", "2021-12-31")                  # the chained weekly series needs 6 weeks of history


def growth(s: pd.Series, window):
    m = M.loc[window]
    s = s.reindex(m.index)
    s = s.fillna(s.mean())
    w_on, w_id = bench.weights(s.to_numpy(), "cc", "inout")
    rule = (1 + bench.simulate(m, w_on, w_id)).cumprod()
    one = np.ones(len(m))
    qqq = (1 + bench.simulate(m, one, one)).cumprod()
    return qqq, rule, s


def style(ax, title, subtitle):
    ax.set_title(title, loc="left", fontsize=14, color=INK, fontweight="bold", pad=24)
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=10.5, color=INK2, va="bottom")
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=INK2, labelsize=10, length=0)


def end_label(ax, x, y, text, color, dy=0):
    ax.plot([x], [y], "o", color=color, markersize=6, markeredgecolor="white", markeredgewidth=1.5, zorder=5)
    ax.annotate(text, (x, y), xytext=(8, dy), textcoords="offset points", va="center", fontsize=10.5, color=INK)


def out_spans(ax, s):
    out = (s < 0.5).astype(int)
    edges = out.diff().fillna(out.iloc[0])
    starts = out.index[edges == 1]
    ends = out.index[edges == -1]
    if len(ends) < len(starts):
        ends = ends.append(pd.DatetimeIndex([out.index[-1]]))
    for a, b in zip(starts, ends):
        ax.axvspan(a, b, color=SHADE, linewidth=0, zorder=0)


def main():
    tr = pd.read_csv(data.CACHE / "trends_us.csv", index_col="week", parse_dates=True)["mercury retrograde"]
    ch = pd.read_csv(data.CACHE / "trends_mercury_retrograde_2004.csv", index_col="week",
                     parse_dates=True)["mercury retrograde"]
    summary = json.loads((RESULTS / "summary_window.json").read_text())
    luck = np.load(RESULTS / "luck_best_t_window.npy")

    s_new = trends_signal(tr, 6)
    s_old = trends_signal(ch, 6)
    new = evaluate(s_new, data.WINDOW, label="2022-2026")
    old = evaluate(s_old, OLD, label="2004-2021")
    obs = abs(new["t"])
    p_family = float((luck >= obs).mean())
    numbers = {"new": new, "old": old, "p_family": p_family, "luck_95": float(np.quantile(luck, 0.95))}
    print(json.dumps(numbers, indent=1, default=float))

    fig, axes = plt.subplots(3, 1, figsize=(8, 12.5), gridspec_kw={"height_ratios": [1.15, 0.8, 1.0]})
    fig.patch.set_facecolor("white")

    # 1. the window
    ax = axes[0]
    qqq, rule, s = growth(s_new, data.WINDOW)
    out_spans(ax, s)
    ax.plot(qqq.index, qqq, color=BLUE, linewidth=2, label=f"QQQ, always in (max drawdown {new['qqq_maxdd']:.0%})")
    ax.plot(rule.index, rule, color=ORANGE, linewidth=2,
            label=f"Mercury rule, in QQQ or T-bills (max drawdown {new['inout_maxdd']:.0%})")
    end_label(ax, rule.index[-1], rule.iloc[-1], f"${rule.iloc[-1]:.2f}", ORANGE)
    end_label(ax, qqq.index[-1], qqq.iloc[-1], f"${qqq.iloc[-1]:.2f}", BLUE)
    ax.axhline(1, color=AXIS, linewidth=1, zorder=1)
    ax.set_xlim(pd.Timestamp("2021-12-20"), qqq.index[-1] + pd.Timedelta(days=150))
    ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(2022, 2027)])
    ax.set_xticklabels([str(y) for y in range(2022, 2027)])
    ax.set_ylabel("growth of $1", color=INK2, fontsize=10)
    style(ax, "Out of QQQ while 'mercury retrograde' searches rise",
          f"Jan 2022 to Dec 4 2026, after 2 bp fees. Gray = out, in T-bills ({1 - new['share_in']:.0%} of days)")
    ax.legend(loc="upper left", frameon=False, fontsize=10, labelcolor=INK)

    # 2. the luck test
    ax = axes[1]
    bins = np.arange(np.floor(luck.min() * 4) / 4, max(luck.max(), obs) + 0.25, 0.1)
    ax.hist(luck, bins=bins, color=LUCK, edgecolor="white", linewidth=1)
    ax.axvline(obs, color=ORANGE, linewidth=2)
    ax.annotate(f"Mercury rule {obs:.2f}:\nluck matched it in\n{p_family:.1%} of calendars", (obs, 0.97),
                xycoords=("data", "axes fraction"), xytext=(8, 0), textcoords="offset points",
                ha="left", va="top", fontsize=10.5, color=INK)
    q95 = numbers["luck_95"]
    ax.axvline(q95, color=INK2, linewidth=1, linestyle=(0, (3, 3)))
    ax.annotate(f"95% of luck\nbelow {q95:.2f}", (q95, 0.55), xycoords=("data", "axes fraction"),
                xytext=(-8, 0), textcoords="offset points", ha="right", va="center", fontsize=10, color=INK2)
    ax.set_xlabel("best |t| of all 975 strategies on one random calendar", color=INK2, fontsize=10)
    ax.set_ylabel("calendars", color=INK2, fontsize=10)
    style(ax, "The luck test: 1,195 random calendars",
          "Every signal slid against the market by every offset; the best of all 975 strategies each time")

    # 3. the older years, never used to pick it
    ax = axes[2]
    qqq, rule, s = growth(s_old, OLD)
    ax.plot(qqq.index, qqq, color=BLUE, linewidth=2, label="QQQ, always in")
    ax.plot(rule.index, rule, color=ORANGE, linewidth=2, label="Mercury rule (in QQQ or T-bills)")
    end_label(ax, qqq.index[-1], qqq.iloc[-1], f"${qqq.iloc[-1]:.1f}", BLUE)
    end_label(ax, rule.index[-1], rule.iloc[-1], f"${rule.iloc[-1]:.1f}", ORANGE)
    ax.set_yscale("log")
    ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_yticks([0.5, 1, 2, 4, 8, 16])
    ax.set_yticklabels(["0.5", "1", "2", "4", "8", "16"])
    ax.set_xlim(qqq.index[0], qqq.index[-1] + pd.Timedelta(days=700))
    ax.set_ylabel("growth of $1 (log)", color=INK2, fontsize=10)
    style(ax, "2004 to 2021, never searched: a weaker echo",
          f"Same rule: t {old['t']:.2f}, Sharpe {old['inout_sharpe']:.2f} vs QQQ {old['qqq_sharpe']:.2f}, "
          f"max drawdown {old['inout_maxdd']:.0%} vs {old['qqq_maxdd']:.0%}, but less money (in {old['share_in']:.0%})")
    ax.legend(loc="upper left", frameon=False, fontsize=10, labelcolor=INK)

    fig.tight_layout(h_pad=3.2)
    out = RESULTS / "mercury_chart.png"
    fig.savefig(out, dpi=200, facecolor="white")
    print("wrote", out, "| luck median %.2f" % summary["luck_best_t_median"])


if __name__ == "__main__":
    main()
