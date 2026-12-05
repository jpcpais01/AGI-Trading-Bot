"""Round 7 (PREREGISTRATION.md): central-bank decisions (R7-a), new markets (R7-b), twin markets (R7-c), crypto
ladder breaks (R7-d).

Usage: python -I round7.py WORKDIR
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
import crypto_levels as CL  # noqa: E402

CB = re.compile(r"\b(?:fed|fomc|ecb|bank of england|boe|bank of japan|boj|bank of canada|rba|rbi|snb|"
                r"interest rates?|rate (?:cut|hike|decision)|central bank)\b", re.I)


def pairs_result(h: Hunt, legs: pd.DataFrame, label: str) -> None:
    """legs: panel rows with 'side' and 'pair'; both legs entered the same evening. Per pair: P&L per $1 of cost."""
    if legs.empty:
        print(f"{label}: no pairs")
        return
    legs = legs.copy()
    legs["leg"] = legs.pair.astype(str) + ":" + legs.market_id
    b = h.bets(legs, key="leg")
    ok = b.groupby("pair").market_id.transform("size") == 2
    b = b[ok & (b.xday == b.groupby("pair").xday.transform("min")) & (b.xday == b.groupby("pair").xday.transform("max"))]
    g = b.assign(pl=b.pe * b.pnl).groupby("pair").agg(cost=("pe", "sum"), pl=("pl", "sum"), dday=("dday", "first"),
                                                        resolved=("resolved", "all"), q=("question", "first"))
    g["ret"] = g.pl / g.cost
    print(f"{label}: {len(g)} pairs, {int(g.resolved.sum())} resolved; per $1 {100 * g.ret.mean():+.2f}c, "
          f"positive {100 * (g.ret > 0).mean():.0f}%, worst {100 * g.ret.min():+.1f}c, "
          f"dev {100 * g[g.dday <= HOLD].ret.mean():+.2f}c ({int((g.dday <= HOLD).sum())}), "
          f"holdout {100 * g[g.dday > HOLD].ret.mean():+.2f}c ({int((g.dday > HOLD).sum())})")
    print(g.sort_values("ret").head(4)[["q", "cost", "ret"]].to_string())


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    p = h.p
    band = (p.p_fav >= 0.80) & (p.p_fav < 0.99)
    # R7-a
    cb = p.event_title.fillna("").str.contains(CB) & p.nonsport
    a = h.bets(p[cb & band & (p.te >= 1) & (p.te <= 30)].assign(side=lambda c: c.fav_side), label="R7-a")
    print(h.fmt("R7-a central-bank decisions", h.stats(a)))
    for k, g in a.groupby("side"):
        print("   " + h.fmt(f"side {k}", h.stats(g), 31))
    a2 = a.assign(tl=pd.cut(a.te, [0, 7, 30]))
    for k, g in a2.groupby("tl", observed=True):
        print("   " + h.fmt(f"days left {k}", h.stats(g), 31))
    # R7-b
    nb = h.bets(p[p.nonsport & ~p.game & band & (p.te >= 8) & (p.te <= 30) & (p.age <= 14)]
                .assign(side=lambda c: c.fav_side), label="R7-b")
    print(h.fmt("R7-b new markets (<= 14 days old)", h.stats(nb)))
    ob = h.bets(p[p.nonsport & ~p.game & band & (p.te >= 8) & (p.te <= 30) & (p.age > 14)]
                .assign(side=lambda c: c.fav_side), label="R7-b old")
    print(h.fmt("   older markets (for comparison)", h.stats(ob)))
    # R7-c twins
    p2 = p[p.p_dec.notna() & p.f0.notna() & p.open_at_dec].copy()
    p2["qn"] = p2.question.fillna("").str.lower().str.replace(r"[^a-z0-9$%. ]", " ", regex=True).str.split().str.join(" ")
    grp = p2.groupby(["qn", "end_day", "day"])
    rows = []
    for (qn, ed, day), g in grp:
        if g.market_id.nunique() < 2 or len(qn) < 10:
            continue
        g = g.sort_values("p_dec")
        lo, hi = g.iloc[0], g.iloc[-1]
        if hi.p_dec - lo.p_dec >= 0.04:
            pid = f"{lo.market_id}|{hi.market_id}"
            rows.append({**lo.to_dict(), "side": "YES", "pair": pid})
            rows.append({**hi.to_dict(), "side": "NO", "pair": pid})
    tw = pd.DataFrame(rows)
    if len(tw):
        first = tw.groupby("pair").day.transform("min")
        tw = tw[tw.day == first]
    pairs_result(h, tw, "R7-c twins")
    # R7-d crypto ladder breaks. "Reach $X" levels below the spot are touches from above (Polymarket's "what price will
    # Bitcoin hit" events phrase both directions as "reach"), so the direction comes from the level vs the 21:00 spot.
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        c = CL.model_panel(h, w)
    c = c[c.f0.notna() & c.open_at_dec & c.kind.isin(["touch_up", "touch_down"])].copy()
    c["lvl"] = c.parsed.map(lambda v: v[1])
    c["kind"] = np.where(c.lvl > c.spot, "touch_up", "touch_down")
    rows = []
    for (ev, day, kind), g in c.groupby(["event_id", "day", "kind"]):
        if len(g) < 2:
            continue
        g = g.sort_values("lvl", ascending=(kind == "touch_up"))   # easiest level first
        pr = g.p_dec.to_numpy()
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                if pr[j] >= pr[i] + 0.02:            # a harder level priced above an easier one
                    pid = f"{g.iloc[i].market_id}|{g.iloc[j].market_id}"
                    rows.append({**g.iloc[i].to_dict(), "side": "YES", "pair": pid})
                    rows.append({**g.iloc[j].to_dict(), "side": "NO", "pair": pid})
    ld = pd.DataFrame(rows)
    if len(ld):
        ld = ld[ld.day == ld.groupby("pair").day.transform("min")]
    pairs_result(h, ld, "R7-d crypto ladder breaks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
