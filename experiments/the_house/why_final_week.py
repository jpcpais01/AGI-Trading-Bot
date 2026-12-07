"""Exploratory, written after the bar's results (not pre-registered): why do the final-week bets earn less? Since days
left only fall, every market that qualifies 8-30 days out was already bought then; H's final-week bets are only the
markets that qualified LATE. Split them by why: a short-lived market (listed within 8 days of its end), a market that
only joined the top 300 in its last week (volume came late), or one in view earlier whose price or rank moved into
the tier late. Usage: python -I why_final_week.py HUNTDIR HOUSEDIR"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "crowd_rule_plus"))
import hunt as H  # noqa: E402
import house as Ho  # noqa: E402
HUNT, HOUSE = Path(sys.argv[1]), Path(sys.argv[2])
h = H.Hist(max_rank=300)
b = pd.read_parquet(HOUSE / "house_bets.parquet")
fw = b[(b.strategy == "H") & (b.te <= 7)].copy()
c = pd.read_parquet(HUNT / "cands300.parquet", columns=["market_id", "day", "te", "p_yes", "rk"])
early = c[(c.te >= 8) & (c.te <= 30)]
seen = set(early.market_id)
created = fw.market_id.map(h.lab.created_day)
end = fw.market_id.map(h.lab.end_day)
fw["why"] = np.select([(end - created) <= 7, ~fw.market_id.isin(seen)],
                      ["short-lived (listed within 8 days of its end)", "joined the top 300 only in its last week"],
                      "in view earlier; price or rank moved in late")
ex = early.sort_values("day").groupby("market_id").tail(1).set_index("market_id")
pf_then = np.maximum(ex.p_yes, 1 - ex.p_yes)
fw["pf_then"] = fw.market_id.map(pf_then)
print(f"H's final-week bets: {len(fw)}")
for why, g in fw.groupby("why"):
    print(Ho.per_bet(why, g, width=46))
    for t in (1, 2, 3):
        if (g.tier == t).sum():
            print(Ho.per_bet(f"   T{t}", g[g.tier == t], width=46))
g = fw[fw.why.str.startswith("in view")]
moved = g.pf_then < np.where(g.tier == 1, 0.80, np.where(g.tier == 2, 0.90, 0.97))
print(Ho.per_bet("in view earlier, favourite's price rose into the band", g[moved], width=46))
print(Ho.per_bet("in view earlier, price already in the band (rank/fill)", g[~moved], width=46))
print("\nFor scale, the 8-30 day bets (B):")
print(Ho.per_bet("B, all", b[b.strategy == "B"], width=46))
