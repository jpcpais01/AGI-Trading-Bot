"""E14 (addendum 5): the look-ahead-free fresh test. Markets chosen by what they had traded BEFORE the window (the
dataset's daily trades up to the cut), decisions only after the cut, CLOB daily points, next-day fills.
Test B': cut 2026-10-04 (decisions from Oct 5). Check window: cut 2026-08-04 (decisions from Aug 5), read twice:
CLOB points and the dataset's day VWAPs on the same market-days, to validate the points.
Usage: python -I e14_clean.py FRESHDIR FRESHEVDIR CHECKDIR"""
import sys
from pathlib import Path
import duckdb, numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "crowd_rule_plus"))
import e3_mle as E3  # noqa: E402

fresh, fresh_ev, chk = sys.argv[1], sys.argv[2], sys.argv[3]
src = (HERE / "e9_testb.py").read_text().split('if __name__ == "__main__":')[0]
DM = "/mnt/project-files/poly-history/daily_market_v2.parquet"
con = duckdb.connect(); con.execute("SET memory_limit='3GB'; SET threads=3")


def module(dl, ev):
    sys.argv = ["e9", dl, ev]
    g = {"__file__": str(HERE / "e9_testb.py"), "__name__": "e9"}
    exec(compile(src, "e9", "exec"), g)
    return g


def traded_before(ids, cut):
    con.register("ids", pd.DataFrame({"market_id": list(ids)}))
    return con.execute(f"SELECT market_id, sum(usd) AS usd FROM '{DM}' JOIN ids USING (market_id) WHERE day <= {cut} GROUP BY 1").df()


def crowd(E, d):
    dd = d[d.kind == "deadline"]
    pf = np.maximum(dd.p_yes, 1 - dd.p_yes)
    q = dd[(pf >= 0.80) & (pf < 0.99) & (dd.te >= 8) & (dd.te <= 30)].sort_values("day").groupby("market_id").head(1)
    b = E["bet"](q, np.where(q.p_yes >= 0.5, "YES", "NO"))
    if len(b) >= 5:
        l, u = E["ci"](b)
        print(f"    crowd rule look-alike: {len(b)} bets {b.pnl.mean()*100:+.2f}c [{l*100:+.2f},{u*100:+.2f}]  lost {int(b.lost.sum())} (prices say {(1 - b.p_dec).sum():.1f})")
    else:
        print(f"    crowd rule look-alike: {len(b)} bets")


def run(lab, dl, ev, cut):
    E = module(dl, ev)
    d = E["load"]()
    v = traded_before(d.market_id.unique(), cut)
    print(f"\n{lab}: decisions after day {cut}")
    out = {}
    for floor in (50_000, 10_000):
        keep = set(v[v.usd >= floor].market_id)
        x = d[d.market_id.isin(keep) & (d.day > cut) & d.kind.notna()]
        print(f"  traded ${floor/1e3:.0f}k+ before the cut: {x.market_id.nunique()} markets with looks")
        b = E["fav_map"](f"all labelled, ${floor/1e3:.0f}k+ before", x)
        E["fav_map"](f"Deadline, ${floor/1e3:.0f}k+ before", x[x.kind == "deadline"])
        crowd(E, x)
        out[floor] = (x, b)
    return E, d, out


if __name__ == "__main__":
    run("TEST B' (markets ending Oct 5 - Dec 4 2026)", fresh, fresh_ev, 20730)
    E, d, out = run("CHECK WINDOW (markets ending Aug 5 - Oct 4 2026)", chk, str(Path(chk) / "ev"), 20669)
    print("\n  Same check-window market-days read with the dataset's day VWAPs instead of the CLOB points")
    for floor in (50_000, 10_000):
        x, b = out[floor]
        con.register("md", b[["market_id", "day"]].drop_duplicates())
        dm = con.execute(f"SELECT m.market_id, m.day, m.vwap, m.usd FROM '{DM}' m JOIN md USING (market_id, day)").df()
        j = b.merge(dm, on=["market_id", "day"])
        j = j[j.usd >= 100].copy()
        j["y"] = j.vwap
        if len(j) >= 30:
            be = E3.fit_beta(j); lo, hi = E3.boot(j, E3.fit_beta, n=300)
            bc = E3.fit_beta(b[b.set_index(["market_id", "day"]).index.isin(j.set_index(["market_id", "day"]).index)])
            print(f"    ${floor/1e3:.0f}k+: {len(j)} looks with $100+ traded that day: beta from VWAPs {be:.3f} [{lo:.3f},{hi:.3f}]  from CLOB points {bc:.3f}")
