"""The final comparison and the charts: the crowd rule alone vs the crowd rule with the cash sleeve.

Windows: the whole period (Dec 2022 - Dec 2026, in-sample for the baseline), from Jan 2024 (the crowd thread's honest
window), and the holdout window (decided after 2025-07-31). Also: the sleeve without skipping the baseline's markets.

Usage: python -I final.py WORKDIR OUTDIR
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
import portfolio  # noqa: E402

JAN24 = 19723  # 2024-01-01


def main() -> int:
    w, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    h = Hunt(w)
    p = h.p
    broad = p.nonsport & ~p.game
    band97 = (p.p_fav >= 0.97) & (p.p_fav < 0.999)
    win = (p.te >= 8) & (p.te <= 30)
    i9 = h.bets(p[broad & band97 & win].assign(side=lambda c: c.fav_side), label="cash sleeve")
    base = h.base
    res, curves = {}, {}
    for wname, t0 in (("whole period", None), ("from Jan 2024", JAN24), ("holdout (after Jul 2025)", HOLD + 1)):
        bb = base if t0 is None else base[base.dday >= t0]
        ss = i9 if t0 is None else i9[i9.dday >= t0]
        a0 = h.account(bb, t0=t0)
        r = {"crowd rule alone": h.money(a0)}
        curves[(wname, "crowd rule alone")] = a0
        for f in (0.05, 0.10, 0.20):
            a, st = portfolio.two_sleeves(h, bb, ss, f, t0=t0)
            r[f"+ cash sleeve {int(100 * f)}%"] = {**h.money(a), "sold": st["sold"]}
            curves[(wname, f"+ cash sleeve {int(100 * f)}%")] = a
        a = h.account(ss, frac=0.10, t0=t0)
        r["cash sleeve alone 10%"] = h.money(a)
        curves[(wname, "cash sleeve alone 10%")] = a
        res[wname] = r
        print(f"\n{wname}")
        for k, m in r.items():
            print("  " + h.fmt_money(k, m, 28) + (f" (sold {m['sold']})" if "sold" in m else ""))
    # sensitivity: let the sleeve also bet the baseline's markets (no skipping, no peeking at later baseline bets)
    s2 = i9.copy()
    s2["market_id"] = s2.market_id + "#s"   # a different key, so nothing is skipped
    h.px.update({m + "#s": h.px[m] for m in i9.market_id.unique() if m in h.px})
    a, st = portfolio.two_sleeves(h, base, s2, 0.10)
    res["no skipping"] = h.money(a)
    print("\n  " + h.fmt_money("+ cash sleeve 10%, no skip", h.money(a), 28))
    (out / "final.json").write_text(json.dumps(res, indent=1))

    # chart: whole period and holdout window
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), gridspec_kw={"width_ratios": [1.6, 1]})
    colors = {"crowd rule alone": "#888888", "+ cash sleeve 10%": "#1f6feb", "cash sleeve alone 10%": "#2da44e"}
    for ax, wname in zip(axes, ("whole period", "holdout (after Jul 2025)")):
        for k, c in colors.items():
            a = curves[(wname, k)]
            x = pd.to_datetime(a.day * 86400, unit="s")
            lab = {"crowd rule alone": "Crowd rule (today's best)", "+ cash sleeve 10%": "Crowd rule + 97c+ cash sleeve",
                   "cash sleeve alone 10%": "97c+ cash sleeve alone"}[k]
            ax.plot(x, a.equity, color=c, lw=2.2 if "+" in k else 1.6, label=f"{lab}: ${a.equity.iloc[-1]:.0f}")
        ax.axhline(100, color="#cccccc", lw=0.8)
        ax.set_title({"whole period": "$100 from Dec 2022 (in-sample for the crowd rule)",
                      "holdout (after Jul 2025)": "$100 from Aug 2025 (held out)"}[wname], fontsize=11)
        ax.set_ylabel("account ($)")
        ax.grid(alpha=0.25)
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 7) if wname == "whole period" else (1, 4, 7, 10)))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
        ax.legend(fontsize=9, loc="upper left", frameon=False)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.suptitle("Polymarket: the crowd rule plus a cash sleeve of 97c+ favourites, sold whenever the rule needs the cash",
                 fontsize=12, y=1.0)
    fig.tight_layout()
    fig.savefig(out / "cash_sleeve.png", dpi=160, bbox_inches="tight")
    print(f"wrote {out / 'cash_sleeve.png'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
