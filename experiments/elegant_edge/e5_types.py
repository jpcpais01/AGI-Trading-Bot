"""E5 (exploratory): is the squeeze general? The same map as E3 part 2 (one bet per market per days-left bucket,
4-112 days, the favourite, Yes at 2-98c) for every market type in the hunt engine, top 300. beta by maximum
likelihood on the outcomes (decision price only), 95% range by resampling events, dev and Test A apart; and the
favourite's return per $1 after costs."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
HUNT = HERE.parent / "crowd_rule_plus"
sys.path.insert(0, str(HUNT)); sys.path.insert(0, str(HERE))
import hunt as H  # noqa: E402
import e1_map as E1  # noqa: E402
import e3_mle as E3  # noqa: E402


def fav_bets(h, d):
    out = []
    for lo, hi in E1.BUCKETS:
        m = (d.te >= lo) & (d.te <= hi) & (d.p_yes >= 0.02) & (d.p_yes < 0.98)
        x = d[m]
        if not len(x):
            continue
        b = H.bets(h, x, pd.Series(np.where(x.p_yes >= 0.5, "YES", "NO"), index=x.index))
        b["bucket"] = f"{lo}-{hi}"
        out.append(b)
    b = pd.concat(out, ignore_index=True)
    b = b[b.resolved].copy()
    b["y"] = b.p_yes
    b["o_yes"] = b.payout_yes.astype(float)
    b["pf"] = np.where(b.side == "YES", b.y, 1 - b.y)
    return b


def show(lab, b):
    for per, x in (("dev", b[b.day < H.SPLIT]), ("TEST A", b[b.day >= H.SPLIT])):
        if len(x) < 30:
            print(f"  {lab:<28} {per:<7} {len(x)} bets (too few)"); continue
        be = E3.fit_beta(x); lo, hi = E3.boot(x, E3.fit_beta, n=200)
        l, u = H.ci(x)
        cells = []
        for a, z in ((0.5, 0.7), (0.7, 0.85), (0.85, 0.95), (0.95, 0.98)):
            g = x[(x.pf >= a) & (x.pf < z)]
            cells.append(f"{int(a*100)}-{int(z*100)}c {g.pnl.mean()*100:+5.1f}c({len(g)})" if len(g) >= 10 else f"{int(a*100)}-{int(z*100)}c   —   ")
        print(f"  {lab:<28} {per:<7} {len(x):5d} bets {x.event_id.fillna(x.market_id).nunique():5d} events  beta {be:.3f} [{lo:.3f},{hi:.3f}]"
              f"  favourite {x.pnl.mean()*100:+5.1f}c [{l*100:+.1f},{u*100:+.1f}]   " + "  ".join(cells))


if __name__ == "__main__":
    h = H.Hist(max_rank=300)
    c = pd.read_parquet(HUNT / "cands300.parquet")
    c = c[c.te >= 1]
    allb = []
    for t in ["Deadline", "Other yes/no", "Multi-outcome", "Match winner"]:
        b = fav_bets(h, c[c.mtype == t])
        b["mtype"] = t
        allb.append(b)
        show(t, b)
        if t in ("Deadline", "Other yes/no"):
            show(t + ", Yes favourite", b[b.side == "YES"])
            show(t + ", No favourite", b[b.side == "NO"])
    pd.concat(allb, ignore_index=True).to_parquet(HERE / "types_bets.parquet")
    a = pd.concat(allb, ignore_index=True)
    ns = a[a.mtype != "Match winner"]
    show("all non-sports types", ns)
    sp = a[a.area == "Sports"]
    show("sports area (all types)", sp)
