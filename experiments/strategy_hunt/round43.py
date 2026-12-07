"""Round 43 (PREREGISTRATION.md): nobody roots for the draw.

Every resolved soccer event with a "Will A vs. B end in a draw?" market: the draw and the team markets ("Will A win
...?"), $1k+ traded each, decided at 21:00 UTC the day before the kickoff's UTC date (the end date), filled on that
evening's VWAP after 21:00 ($100+); half a tick plus a fee at rate 0.05. Draw Yes vs team Yes at matched prices.

Usage: python -I round43.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from round21 import con3, daily, decide, markets, settle  # noqa: E402
import round37  # noqa: E402

FEE = 0.05
round37.BANDS = ((0.15, 0.25), (0.25, 0.35), (0.35, 0.45))


def main() -> int:
    w = Path(sys.argv[1])
    ev = con3().execute(f"""SELECT DISTINCT event_id FROM read_parquet('{w}/wallets/hf_markets.parquet')
        WHERE regexp_matches(lower(question), 'end in a draw') AND closed = 1""").df()
    ids = "', '".join(ev.event_id.astype(str))
    m = markets(w, f"event_id IN ('{ids}') AND closed = 1 AND volume >= 1000 AND answer1 = 'Yes' AND answer2 = 'No'")
    q = m.question.str.lower()
    m["kind"] = np.where(q.str.contains("end in a draw"), "draw", np.where(q.str.match(r"^will .+ win\b"), "team", None))
    m = m[m.kind.notna()].copy()
    print(f"soccer events with a draw market: {len(ev):,}; markets $1k+: {m.kind.value_counts().to_dict()}")
    dm = daily(w, m.market_id.tolist(), int(m.target.min()) - 2, int(m.target.max()))
    d = decide(m, dm, 1)
    d = d[d.fill.notna()]
    b = settle(d.assign(side="YES"), FEE)
    b["band"] = round37.band_of(b.p)
    b = b[b.band >= 0].copy()
    b["year"] = pd.to_datetime(b.dday * 86400, unit="s").dt.year
    dr, tm = b[b.kind == "draw"], b[b.kind == "team"]
    print(f"filled the evening before at 15-45c: draws {len(dr):,} in {dr.event_id.nunique():,} events, "
          f"teams {len(tm):,}")
    print(f"{'price':>9s} {'draw Yes':>22s} {'team Yes':>22s}")
    for k, (lo, hi) in enumerate(round37.BANDS):
        a, o = dr[dr.band == k], tm[tm.band == k]
        print(f"{100 * lo:.0f}-{100 * hi:.0f}c   {100 * a.pnl.mean():+8.2c} ({len(a):>5,})   ".replace("c}", "f}")
              if False else f"{100 * lo:.0f}-{100 * hi:.0f}c   {100 * a.pnl.mean():+8.2f}c ({len(a):>5,})   "
              f"{100 * o.pnl.mean():+8.2f}c ({len(o):>5,})")
    res = {}
    for lab, f in (("all", lambda x: x), ("2025", lambda x: x[x.year == 2025]), ("2026", lambda x: x[x.year == 2026])):
        e, lo, hi, n = round37.diff(f(dr), f(tm))
        own = f(dr)
        g = own.groupby("event_id").pnl.agg(["sum", "size"])
        rng = np.random.default_rng(3)
        bs = [g["sum"].to_numpy()[i].sum() / g["size"].to_numpy()[i].sum()
              for i in (rng.integers(0, len(g), len(g)) for _ in range(2000))] if len(g) else [np.nan]
        res[lab] = (e, lo, hi, own.pnl.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5))
        print(f"{lab:>4s}: draw minus team {100 * e:+6.2f}c per $1 [{100 * lo:+.2f}, {100 * hi:+.2f}] ({n:,} draws); "
              f"the draw itself {100 * own.pnl.mean():+6.2f}c [{100 * res[lab][4]:+.2f}, {100 * res[lab][5]:+.2f}]")
    ok = all(res[y][1] > 0 for y in ("all",)) and all(res[y][0] > 0 and res[y][3] > 0 for y in ("2025", "2026")) \
        and res["all"][4] > 0
    print(f"theory {'SUPPORTED' if ok else 'not supported'}")
    print(f"   draw won {100 * dr.win.mean():.1f}% at {100 * dr.p.mean():.1f}c paid; teams at the same prices won "
          f"{100 * tm.win.mean():.1f}% at {100 * tm.p.mean():.1f}c")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
