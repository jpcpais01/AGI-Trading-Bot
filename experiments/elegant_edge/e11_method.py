"""E11: does Test B's method (gamma's closed markets with $50k+ traded, Haiku labels, CLOB daily points, next-day
fill) reproduce what the dataset says on a window the dataset covers? Markets whose scheduled end fell 2026-08-05 to
2026-10-04: the same checks as Test B on the API data, next to the hunt engine's own numbers for markets ending then.
Usage: python -I e11_method.py CHECKDIR"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "crowd_rule_plus"))
chk = Path(sys.argv[1])
(chk / "ev").mkdir(exist_ok=True)
(chk / "ev" / "event_sizes.jsonl").touch()
sys.argv = ["e9", str(chk), str(chk / "ev")]
src = (HERE / "e9_testb.py").read_text().split('if __name__ == "__main__":')[0]
E9 = {"__file__": str(HERE / "e9_testb.py"), "__name__": "e9"}
exec(compile(src, "e9", "exec"), E9)
import hunt as H  # noqa: E402
import e3_mle as E3  # noqa: E402

W0, W1 = H.day_of("2026-08-05"), H.day_of("2026-10-05")


def crowd(dd, lab):
    pf = np.maximum(dd.p_yes, 1 - dd.p_yes)
    q = dd[(pf >= 0.80) & (pf < 0.99) & (dd.te >= 8) & (dd.te <= 30)].sort_values("day").groupby("market_id").head(1)
    bc = E9["bet"](q, np.where(q.p_yes >= 0.5, "YES", "NO"))
    l, u = E9["ci"](bc)
    print(f"  {lab:<40} {len(bc):4d} bets  {bc.pnl.mean()*100:+6.2f}c [{l*100:+.2f},{u*100:+.2f}]  lost {int(bc.lost.sum())} (prices say {(1 - bc.p_dec).sum():.0f})")


if __name__ == "__main__":
    d = E9["load"]()
    print(f"API method, markets ending 2026-08-05..10-04: {d.market_id.nunique()} markets, labels "
          f"{d.drop_duplicates('market_id').kind.value_counts().to_dict()}")
    lab = d[d.kind.notna()]
    E9["fav_map"]("API: all labelled non-sports", lab)
    E9["fav_map"]("API: Deadline", lab[lab.kind == "deadline"])
    crowd(lab[lab.kind == "deadline"], "API: crowd rule approximation")

    print("\nDataset (hunt engine, top 300 by 7-day volume, VWAP fills), markets ending in the same window")
    t = pd.read_parquet(HERE / "types_bets.parquet")
    t = t[(t.mtype != "Match winner") & (t.end_day >= W0) & (t.end_day < W1)]
    be = E3.fit_beta(t); lo, hi = E3.boot(t, E3.fit_beta, n=300)
    l, u = H.ci(t)
    print(f"  dataset favourite map: {len(t)} looks  beta {be:.3f} [{lo:.3f},{hi:.3f}]  favourite {t.pnl.mean()*100:+.2f}c [{l*100:+.2f},{u*100:+.2f}]")
    o = pd.read_parquet(HERE.parent / "crowd_rule_plus" / "official_bets.parquet")
    o = o[(o.end_day >= W0) & (o.end_day < W1)]
    print(f"  official crowd rule bets ending in the window: {len(o)}  {o.pnl.mean()*100:+.2f}c  lost {int((o.payout <= 0.001).sum())}")

    print("\nSame markets both ways (API markets that the dataset's top-300 map also looked at)")
    common = set(t.market_id.astype(str)) & set(lab.market_id.astype(str))
    print(f"  {len(common)} markets in both")
    E9["fav_map"]("API method on the common markets", lab[lab.market_id.astype(str).isin(common)])
    tc = t[t.market_id.astype(str).isin(common)]
    if len(tc) >= 30:
        be = E3.fit_beta(tc); lo, hi = E3.boot(tc, E3.fit_beta, n=300)
        print(f"  dataset method on the common markets: {len(tc)} looks  beta {be:.3f} [{lo:.3f},{hi:.3f}]  favourite {tc.pnl.mean()*100:+.2f}c")
    E9["fav_map"]("API method, markets the dataset never looked at", lab[~lab.market_id.astype(str).isin(common)])
