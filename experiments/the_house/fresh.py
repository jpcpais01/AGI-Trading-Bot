"""Bar part 4: fresh markets. Markets that ended 2026-10-05 to 2026-12-04 (PR 77's Test B download), chosen
look-ahead-free: traded $10k+ (and, clean of the download's lifetime $50k filter, $50k+) in the dataset's own trades
up to 2026-10-04; decisions from 2026-10-05 on the CLOB daily points, next-day fills plus the half-spread and fee,
held to the end (PR 77 E14's method). The House's tiers as look-alikes (no volume rank exists here; the pre-cut
volume floor stands in for the top 100/300), once per market, no weather, in the final week and 8-30 days out.
Usage: python -I fresh.py FRESHDIR FRESHEVDIR"""
import importlib.util, json, re, sys
from pathlib import Path
import duckdb, numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
EE = HERE.parent / "elegant_edge"
sys.path.insert(0, str(EE)); sys.path.insert(0, str(HERE.parent / "crowd_rule_plus"))
_spec = importlib.util.spec_from_file_location("pconf", HERE.parents[1] / "poly" / "config.py")
PC = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(PC)
fresh, fresh_ev = sys.argv[1], sys.argv[2]
CUT = 20730
DM = "/mnt/project-files/poly-history/daily_market_v2.parquet"
SQ = {"deadline", "persistence", "decision"}
sys.argv = ["e9", fresh, fresh_ev]
E = {"__file__": str(EE / "e9_testb.py"), "__name__": "e9"}
exec(compile((EE / "e9_testb.py").read_text().split('if __name__ == "__main__":')[0], "e9", "exec"), E)
d = E["load"]()
cand = {m["id"]: m for m in json.load(open(Path(fresh) / "cand.json"))}
title = {k: str(((m.get("events") or [{}])[0] or {}).get("title") or "") for k, m in cand.items()}
WX, HEALTH = re.compile(PC.WEATHER, re.I), re.compile(PC.HEALTH, re.I)
wx = {k for k, m in cand.items() if WX.search(str(m.get("question") or "")) or WX.search(title[k])}
con = duckdb.connect(); con.execute("SET memory_limit='3GB'; SET threads=3")
con.register("ids", pd.DataFrame({"market_id": list(d.market_id.unique())}))
vol = con.execute(f"SELECT market_id, sum(usd) AS usd FROM '{DM}' JOIN ids USING (market_id) WHERE day <= {CUT} GROUP BY 1").df()
d["pf"] = np.maximum(d.p_yes, 1 - d.p_yes)
d["tier"] = np.select([d.kind.isin(SQ) & (d.pf >= .80) & (d.pf < .99), d.neg_risk & (d.n.fillna(0) >= 3) & (d.pf >= .90) & (d.pf < .97),
                       (d.pf >= .97) & (d.pf < .999)], [1, 2, 3], 0)
print(f"fresh market-days {len(d):,}, markets {d.market_id.nunique():,}; weather markets dropped {len(wx & set(d.market_id))}")


def show(lab, b):
    if len(b) < 5:
        print(f"    {lab:<30} {len(b):4d} bets"); return
    l, u = E["ci"](b)
    print(f"    {lab:<30} {len(b):4d} bets {b.event_id.nunique():4d} events  {100 * b.pnl.mean():+5.2f}c [{100 * l:+5.2f},{100 * u:+5.2f}]"
          f"  lost {int(b.lost.sum())} (prices said {float((1 - b.p_dec).sum()):.1f})")
    return u


for floor in (10_000, 50_000):
    keep = set(vol[vol.usd >= floor].market_id) - wx
    x = d[d.market_id.isin(keep) & (d.day > CUT) & (d.tier > 0)]
    print(f"\ntraded ${floor / 1e3:.0f}k+ before Oct 5 ({x.market_id.nunique()} markets with a look in some tier)")
    for lab, lo, hi in (("final week (1-7 days)", 1, 7), ("8-30 days", 8, 30)):
        q = x[(x.te >= lo) & (x.te <= hi)].sort_values(["day", "tier", "market_id"]).groupby("market_id").head(1)
        b = E["bet"](q, np.where(q.p_yes >= 0.5, "YES", "NO"))
        print(f"  {lab}")
        u = show("all tiers, once per market", b)
        for t in (1, 2, 3):
            show(f"T{t}", b[b.tier == t])
        if floor == 10_000 and lo == 1 and u is not None:
            print(f"  part 4 (the final week's 95% range not wholly below zero): {'PASSES' if u >= 0 else 'FAILS'}")

# Exploratory, added after the results (not pre-registered): part 4's look-alike takes every market's first look in
# its final week, so it is mostly the same favourites a week later; H only adds latecomers (no qualifying look 8-30
# days out). Split the final-week bets that way, on markets with at least one observable 8-30 day look (ending day
# >= CUT + 9; for those ending before CUT + 31 the 8-30 window is only partly observed).
print("\nExploratory: the fresh final-week bets split by whether the market also qualified 8-30 days out")
for floor in (10_000, 50_000):
    keep = set(vol[vol.usd >= floor].market_id) - wx
    x = d[d.market_id.isin(keep) & (d.day > CUT) & (d.tier > 0)]
    end = x.day + x.te
    x = x[end >= CUT + 9]
    early = set(x[(x.te >= 8) & (x.te <= 30)].market_id)
    q = x[(x.te >= 1) & (x.te <= 7)].sort_values(["day", "tier", "market_id"]).groupby("market_id").head(1)
    b = E["bet"](q, np.where(q.p_yes >= 0.5, "YES", "NO"))
    print(f"  traded ${floor / 1e3:.0f}k+ before Oct 5")
    show("also qualified 8-30 days out", b[b.market_id.isin(early)])
    show("latecomers (what H adds)", b[~b.market_id.isin(early)])
