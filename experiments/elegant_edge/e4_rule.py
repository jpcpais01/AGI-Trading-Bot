"""E4: the pre-registered T1 rule. On Deadline markets in the daily top 300, buy the side whose squeezed-back chance,
sigmoid(logit(price) / beta), beats its cost by at least 2c per $1; one bet per market (the first day it qualifies),
5% of the account, held to the end. beta = 0.815 (E3: maximum likelihood on dev). Days left >= 1, no other window.
Per bet by period and year, and $100 accounts, next to the official crowd rule. Then a few exploratory cuts (labelled)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
HUNT = HERE.parent / "crowd_rule_plus"
sys.path.insert(0, str(HUNT))
import hunt as H  # noqa: E402

BETA = 0.815
MARGIN = 0.02
sig = lambda x: 1 / (1 + np.exp(-x))
logit = lambda p: np.log(p / (1 - p))
JAN24 = H.day_of("2024-01-01")


def edge(p, beta, fee_rate, day):
    """Expected return per $1 on a side priced p at the decision, after the half-spread and the fee."""
    q = sig(logit(np.clip(p, 1e-4, 1 - 1e-4)) / beta)
    hs = np.where((p >= 0.04) & (p <= 0.96), 0.005, 0.0005)
    fee = np.where(day >= H.FEE_START, fee_rate, 0.0) * p * (1 - p)
    return q / (p + hs + fee) - 1


def rule(h, c, beta=BETA, margin=MARGIN):
    d = c[(c.mtype == "Deadline") & (c.te >= 1)].copy()
    fr = d.fee_rate.fillna(0).to_numpy()
    ey = edge(d.p_yes.to_numpy(), beta, fr, d.day.to_numpy())
    en = edge(1 - d.p_yes.to_numpy(), beta, fr, d.day.to_numpy())
    side = np.where(ey >= margin, "YES", np.where(en >= margin, "NO", ""))
    d["edge_dec"] = np.where(side == "YES", ey, np.where(side == "NO", en, np.nan))
    b = H.bets(h, d, pd.Series(side, index=d.index))
    return b


def per_bet(lab, b):
    if not len(b):
        print(f"  {lab:<44} no bets"); return
    dev, ta = b[b.day < H.SPLIT], b[b.day >= H.SPLIT]
    l, u = H.ci(b)
    dl, du = H.ci(dev) if len(dev) >= 5 else (np.nan, np.nan)
    tl, tu = H.ci(ta) if len(ta) >= 5 else (np.nan, np.nan)
    yrs = pd.to_datetime(b.day * 86400, unit="s").dt.year
    ys = " ".join(f"{y % 100:02d}:{100 * g.pnl.mean():+.1f}({len(g)})" for y, g in b.groupby(yrs))
    print(f"  {lab:<44} {len(b):5d} bets  all {b.pnl.mean()*100:+5.1f}c [{l*100:+.1f},{u*100:+.1f}]"
          f"  dev {dev.pnl.mean()*100:+5.1f}c [{dl*100:+.1f},{du*100:+.1f}] ({len(dev)})"
          f"  TEST A {ta.pnl.mean()*100:+5.1f}c [{tl*100:+.1f},{tu*100:+.1f}] ({len(ta)})   {ys}")


def accounts(lab, h, b, frac=0.05):
    if not len(b):
        return
    r = [H.money(H.account(h, b, frac=frac))]
    r.append(H.money(H.account(h, b[b.day >= JAN24], frac=frac, d0=JAN24)))
    r.append(H.money(H.account(h, b[b.day >= H.SPLIT], frac=frac, d0=H.SPLIT)))
    print(f"  {lab:<44} $100 -> whole ${r[0]['end']} (worst {r[0]['dd']*100:.0f}%)  from Jan 2024 ${r[1]['end']} ({r[1]['dd']*100:.0f}%)"
          f"  from Aug 2025 ${r[2]['end']} ({r[2]['dd']*100:.0f}%)")


if __name__ == "__main__":
    h = H.Hist(max_rank=300)
    c = pd.read_parquet(HUNT / "cands300.parquet")
    b = rule(h, c)
    b.to_parquet(HERE / "t1_rule_bets.parquet")
    o = pd.read_parquet(HUNT / "official_bets.parquet")
    o["event_id"] = o.get("unit", o.market_id)
    print(f"T1 rule, beta {BETA}, margin {MARGIN*100:.0f}c, 5% a bet, Deadline markets top 300, days left >= 1")
    print("\nPER BET (cents per $1 after costs, 95% by event)")
    per_bet("T1 rule (pre-registered)", b)
    per_bet("  of which Yes bets", b[b.side == "YES"])
    per_bet("  of which No bets", b[b.side == "NO"])
    per_bet("official crowd rule (its own engine, top 100)", o)
    print("\n  T1 bets by entry price of the side bought:")
    for lo, hi in ((0.5, 0.65), (0.65, 0.8), (0.8, 0.9), (0.9, 0.97)):
        per_bet(f"    {lo*100:.0f}-{hi*100:.0f}c", b[(b.p_dec >= lo) & (b.p_dec < hi)])
    print("\n  T1 bets by days left at entry:")
    for lo, hi in ((1, 7), (8, 30), (31, 90), (91, 999)):
        per_bet(f"    {lo}-{hi} days", b[(b.te >= lo) & (b.te <= hi)])
    print("\nACCOUNTS ($100, staking as stated)")
    accounts("T1 rule, 5% a bet (pre-registered)", h, b)
    oc = pd.read_parquet(HUNT / "official_curve.parquet")
    print(f"  {'official crowd rule (10% Yes / 5% No)':<44} $100 -> whole ${oc.equity.iloc[-1]:.0f} (worst {(oc.equity/oc.equity.cummax()-1).min()*100:.0f}%)")
    print("\nEXPLORATORY (not pre-registered; for the Test B addendum only)")
    nb = b[b.side == "NO"]
    accounts("T1 rule, No bets only", h, nb)
    for lo, hi in ((4, 112), (8, 30)):
        x = b[(b.te >= lo) & (b.te <= hi)]
        per_bet(f"T1 rule, entries {lo}-{hi} days left", x)
