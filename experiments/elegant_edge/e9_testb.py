"""E9: Test B, the clean one. Markets that ended 2026-10-05 to 2026-12-04 ($50k+ traded, non-sports), never used by
anything before tonight. Decide on a day's last price (the CLOB daily point), fill at the next day's point plus the
half-spread and the taker fee, held to the end. Labels: Haiku with PR 53's rubric (as dev); the pre-registered regex
universe is reported too. Checks B1-B4 (addendum 1), T4 vs T1 (addendum 2) and rent at the top (addendum 3).
Usage: python -I e9_testb.py DLDIR EVDIR"""
import json, re, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "crowd_rule_plus"))
import e3_mle as E3  # noqa: E402
import e7_partition as E7  # noqa: E402

dl, evd = Path(sys.argv[1]), Path(sys.argv[2])
sig = lambda x: 1 / (1 + np.exp(-x))
logit = lambda p: np.log(p / (1 - p))
BUCKETS = [(4, 7), (8, 14), (15, 28), (29, 56), (57, 112)]
def day(s):
    s = s.strip().replace(" ", "T")
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    elif s.endswith("+00"):
        s = s + ":00"
    return int(datetime.fromisoformat(s).timestamp() // 86400)


def load():
    cand = {m["id"]: m for m in json.load(open(dl / "cand.json"))}
    lab = {}
    for l in open(dl / "labels_b.jsonl"):
        r = json.loads(l); lab[r["id"]] = r.get("kind")
    regex_ids = {m["id"] for m in json.load(open(dl / "deadline_markets.json"))}
    sizes = {}
    for l in open(evd / "event_sizes.jsonl"):
        r = json.loads(l); sizes[r["event_id"]] = r.get("n")
    rows = []
    for l in open(dl / "hist2.jsonl"):
        r = json.loads(l)
        m = cand.get(r["market_id"])
        if m is None or not r.get("h"):
            continue
        op = [float(x) for x in json.loads(m["outcomePrices"])]
        o_yes = 1.0 if op[0] >= 0.98 else 0.0 if op[0] <= 0.02 else (0.5 if abs(op[0] - 0.5) < 0.02 else np.nan)
        if np.isnan(o_yes):
            continue
        end = day(m["endDate"])
        closed = day(m["closedTime"]) if m.get("closedTime") else end
        fs = m.get("feeSchedule") or {}
        rate = float(fs.get("rate") or 0) if m.get("feesEnabled") else 0.0
        ev = (m.get("events") or [{}])[0].get("id") or m["id"]
        pts = {}
        for p in r["h"]:
            pts[int(p["t"]) // 86400] = float(p["p"])           # the last point of each UTC day
        ds = sorted(pts)
        for i, d in enumerate(ds[:-1]):
            d2 = ds[i + 1]
            if d2 - d > 2 or d2 > closed or d >= closed:
                continue
            rows.append((m["id"], ev, d, pts[d], d2, pts[d2], end - d, o_yes, rate, lab.get(m["id"]), m["id"] in regex_ids,
                         bool(m.get("negRisk")), sizes.get(ev), m["question"]))
    return pd.DataFrame(rows, columns=["market_id", "event_id", "day", "p_yes", "fill_day", "fill_yes", "te", "o_yes", "fee_rate",
                                       "kind", "regex", "neg_risk", "n", "question"])


def bet(x, side):
    """Return per $1 buying `side` at the next day's point plus the half-spread and the fee, held to the end."""
    x = x.assign(side=side)
    p = np.where(x.side == "YES", x.fill_yes, 1 - x.fill_yes)
    x = x.assign(p=p, p_dec=np.where(x.side == "YES", x.p_yes, 1 - x.p_yes))
    x = x[(x.p > 0.001) & (x.p < 0.999)]
    hs = np.where((x.p >= 0.04) & (x.p <= 0.96), 0.005, 0.0005)
    pe = x.p + hs + x.fee_rate * x.p * (1 - x.p)
    pay = np.where(x.side == "YES", x.o_yes, 1 - x.o_yes)
    return x.assign(pe=pe, payout=pay, pnl=pay / pe - 1, lost=pay <= 0.001, resolved=True)


def ci(b, n=1000, seed=1):
    if len(b) < 5:
        return (np.nan, np.nan)
    g = b.groupby("event_id").pnl.agg(["sum", "size"])
    s, k = g["sum"].to_numpy(), g["size"].to_numpy()
    rng = np.random.default_rng(seed)
    bs = [s[i].sum() / k[i].sum() for i in (rng.integers(0, len(g), len(g)) for _ in range(n))]
    return float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def first_in_buckets(d, lo_p, hi_p):
    out = []
    for lo, hi in BUCKETS:
        x = d[(d.te >= lo) & (d.te <= hi) & (d.p_yes >= lo_p) & (d.p_yes < hi_p)].sort_values("day").groupby("market_id").head(1)
        out.append(x.assign(bucket=f"{lo}-{hi}"))
    return pd.concat(out, ignore_index=True)


def fav_map(lab, d):
    x = first_in_buckets(d, 0.02, 0.98)
    b = bet(x, np.where(x.p_yes >= 0.5, "YES", "NO"))
    b = b.assign(y=b.p_yes)
    if len(b) < 20:
        print(f"  {lab}: {len(b)} looks (too few)"); return b
    be = E3.fit_beta(b); lo, hi = E3.boot(b, E3.fit_beta, n=300)
    l, u = ci(b)
    print(f"  {lab:<36} {len(b):5d} looks {b.event_id.nunique():4d} events  beta {be:.3f} [{lo:.3f},{hi:.3f}]  "
          f"log-lik {E3.ll(b.o_yes, b.y, be):.1f} vs beta 1 {E3.ll(b.o_yes, b.y, 1.0):.1f}   favourite {b.pnl.mean()*100:+.2f}c [{l*100:+.2f},{u*100:+.2f}]")
    for a, z in ((0.02, 0.10), (0.10, 0.25), (0.25, 0.50), (0.50, 0.75), (0.75, 0.90), (0.90, 0.98)):
        g = b[(b.y >= a) & (b.y < z)]
        if len(g) >= 5:
            gl, gu = ci(g)
            print(f"      Yes {a*100:>4.0f}-{z*100:<3.0f}c {len(g):5d}  price {g.y.mean()*100:5.1f}c  Yes won {g.o_yes.mean()*100:5.1f}%"
                  f"  favourite {g.pnl.mean()*100:+6.2f}c [{gl*100:+.2f},{gu*100:+.2f}]")
    return b


if __name__ == "__main__":
    d = load()
    print(f"Test B market-days {len(d):,}, markets {d.market_id.nunique():,}; labels: {d.drop_duplicates('market_id').kind.value_counts().to_dict()}")
    dd = d[d.kind == "deadline"]
    print("\nB1/B2: the squeeze and the favourite's return (one look per market per days-left bucket, Yes 2-98c)")
    fav_map("all labelled non-sports", d[d.kind.notna()])
    fav_map("Deadline (Haiku, as dev)", dd)
    fav_map("not Deadline", d[d.kind.notna() & (d.kind != "deadline")])
    fav_map("regex universe (pre-registered)", d[d.regex])

    print("\nB3: E1's slope (Deadline, No, Yes 2-50c)")
    x = first_in_buckets(dd, 0.02, 0.50)
    b3 = bet(x, "NO").assign(y=lambda z: z.p_yes, tau=lambda z: z.te.astype(float))
    b3["band"] = pd.cut(b3.y, [0.02, 0.10, 0.25, 0.50], right=False, labels=["2-10c", "10-25c", "25-50c"])
    import e1_map as E1
    b3 = b3.assign(event_id=b3.event_id.astype(str))
    s, lo, hi = E1.slope(b3)
    l, u = ci(b3)
    print(f"  {len(b3)} looks, No {b3.pnl.mean()*100:+.2f}c [{l*100:+.2f},{u*100:+.2f}]; slope on log(days left) {s*100:+.2f}c (95% {lo*100:+.2f} to {hi*100:+.2f})  [T1: contains 0]")
    for band, g in b3.groupby("band", observed=True):
        gl, gu = ci(g)
        print(f"    Yes {band:<7} {len(g):4d}  No {g.pnl.mean()*100:+6.2f}c [{gl*100:+.2f},{gu*100:+.2f}]  Yes won {g.o_yes.mean()*100:.1f}% at {g.y.mean()*100:.1f}c")

    print("\nB4: the pre-registered T1 rule (beta 0.815, 2c margin, first day it qualifies) on Deadline markets")
    q = dd[dd.te >= 1].copy()
    def edge(p, rate):
        qq = sig(logit(np.clip(p, 1e-4, 1 - 1e-4)) / 0.815)
        hs = np.where((p >= 0.04) & (p <= 0.96), 0.005, 0.0005)
        return qq / (p + hs + rate * p * (1 - p)) - 1
    ey, en = edge(q.p_yes.to_numpy(), q.fee_rate.to_numpy()), edge(1 - q.p_yes.to_numpy(), q.fee_rate.to_numpy())
    q["side"] = np.where(ey >= 0.02, "YES", np.where(en >= 0.02, "NO", ""))
    q = q[q.side != ""].sort_values("day").groupby("market_id").head(1)
    b4 = bet(q, q.side.to_numpy())
    for lab, g in (("all", b4), ("Yes bets", b4[b4.side == "YES"]), ("No bets", b4[b4.side == "NO"])):
        gl, gu = ci(g)
        print(f"  {lab:<9} {len(g):4d} bets  {g.pnl.mean()*100:+6.2f}c [{gl*100:+.2f},{gu*100:+.2f}]  lost {int(g.lost.sum())}")
    print("\nBaseline: the crowd rule (Deadline, favourite 80-99c, 8-30 days, first day it qualifies)")
    pf = np.maximum(dd.p_yes, 1 - dd.p_yes)
    q = dd[(pf >= 0.80) & (pf < 0.99) & (dd.te >= 8) & (dd.te <= 30)].sort_values("day").groupby("market_id").head(1)
    bc = bet(q, np.where(q.p_yes >= 0.5, "YES", "NO"))
    for lab, g in (("all", bc), ("Yes bets", bc[bc.side == "YES"]), ("No bets", bc[bc.side == "NO"])):
        gl, gu = ci(g)
        print(f"  {lab:<9} {len(g):4d} bets  {g.pnl.mean()*100:+6.2f}c [{gl*100:+.2f},{gu*100:+.2f}]  lost {int(g.lost.sum())}")

    print("\nAddendum 2 on Test B: T1 (1/2) vs T4 (1/N), negRisk events with N >= 3, Yes looks at 2-98c")
    mo = d[d.neg_risk & (d.n >= 3)]
    x = first_in_buckets(mo, 0.02, 0.98)
    b7 = bet(x, "YES").assign(y=lambda z: z.p_yes, n=lambda z: z.n.astype(float))
    if len(b7) >= 30:
        b1, l1 = E7.fit(b7, "half"); b4_, l4 = E7.fit(b7, "n")
        print(f"  {len(b7)} looks {b7.event_id.nunique()} events  T1 beta {b1} log-lik {l1:.1f}   T4 beta {b4_} log-lik {l4:.1f}   T4 - T1 {l4 - l1:+.1f}")
        inv = 1 / b7.n
        for zl, m in (("below 1/N", b7.y < inv), ("1/N to 50c", (b7.y >= inv) & (b7.y < 0.5)), ("50c and up", b7.y >= 0.5)):
            g = b7[m]
            if len(g) >= 5:
                gl, gu = ci(g)
                print(f"    {zl:<11} {len(g):4d}  Yes {g.y.mean()*100:5.1f}c won {g.o_yes.mean()*100:5.1f}%  buy Yes {g.pnl.mean()*100:+6.2f}c [{gl*100:+.2f},{gu*100:+.2f}]")
    else:
        print(f"  {len(b7)} looks (too few)")

    print("\nAddendum 3 on Test B: favourites at 97-99.9c by days left (all labelled)")
    lab_ = d[d.kind.notna()]
    pf = np.maximum(lab_.p_yes, 1 - lab_.p_yes)
    top = lab_[(pf >= 0.97) & (pf < 0.999)]
    out = []
    for lo, hi in [(1, 3)] + BUCKETS:
        x = top[(top.te >= lo) & (top.te <= hi)].sort_values("day").groupby("market_id").head(1)
        out.append(bet(x, np.where(x.p_yes >= 0.5, "YES", "NO")).assign(bucket=f"{lo}-{hi}", lo=lo))
    b8 = pd.concat(out, ignore_index=True)
    for (lo, bk), g in b8.groupby(["lo", "bucket"]):
        gl, gu = ci(g)
        print(f"    {bk:<7} {len(g):4d}  price {g.p_dec.mean()*100:.2f}c  return {g.pnl.mean()*100:+.2f}c [{gl*100:+.2f},{gu*100:+.2f}]  lost {int(g.lost.sum())}")
    t, yv = b8.te.to_numpy(float), b8.pnl.to_numpy()
    a, s = np.linalg.lstsq(np.c_[np.ones_like(t), t], yv, rcond=None)[0]
    print(f"    with an intercept: {a*100:+.3f}c + {s*100:+.4f}c per day")
    d.to_parquet(HERE / "testb_days.parquet")
