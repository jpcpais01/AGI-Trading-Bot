"""E13: the checks run between E9 and E12, in one place.
1. The squeeze and the favourite's return quarter by quarter (dataset; E5's looks).
2. Do favourite returns share a month-to-month factor? (variance of monthly means vs shuffled; CIs by whole months)
3. Do the CLOB daily points match the dataset's traded prices on the days both cover?
4. Test B sliced: by lifetime volume, price-level / elections / the rest, one market per event, $1M+ markets.
5. The crowd rule's look-alike on the dataset (Deadline, top 300, 80-99c, 8-30 days) for markets ending in recent
   two-month windows.
Usage: python -I e13_checks.py FRESHDIR FRESHEVDIR"""
import json, re, sys
from pathlib import Path
import duckdb, numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
HUNT = HERE.parent / "crowd_rule_plus"
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HUNT))
import hunt as H  # noqa: E402
import e3_mle as E3  # noqa: E402

fresh, fresh_ev = sys.argv[1], sys.argv[2]
sys.argv = ["e9", fresh, fresh_ev]
E9 = {"__file__": str(HERE / "e9_testb.py"), "__name__": "e9"}
exec(compile((HERE / "e9_testb.py").read_text().split('if __name__ == "__main__":')[0], "e9", "exec"), E9)


def block_ci(b, key, n=4000, seed=3):
    g = b.groupby(key).pnl.agg(["sum", "size"])
    s, k = g["sum"].to_numpy(), g["size"].to_numpy()
    rng = np.random.default_rng(seed)
    return np.percentile([s[i].sum() / k[i].sum() for i in (rng.integers(0, len(g), len(g)) for _ in range(n))], [2.5, 97.5])


def var_ratio(b, n=2000, seed=4):
    rng = np.random.default_rng(seed)
    def stat(x, m):
        g = pd.DataFrame({"x": x, "m": m}).groupby("m").x.agg(["mean", "size"])
        return float((g["size"] * (g["mean"] - x.mean()) ** 2).sum() / (len(g) - 1))
    x, m = b.pnl.to_numpy(), b.m.to_numpy()
    s0 = stat(x, m)
    null = np.array([stat(rng.permutation(x), m) for _ in range(n)])
    return s0 / null.mean(), float((null >= s0).mean())


if __name__ == "__main__":
    a = pd.read_parquet(HERE / "types_bets.parquet")
    a = a[a.mtype != "Match winner"].copy()
    print("1. Quarter by quarter (dataset, non-sports, favourite, one look per market per days-left bucket 4-112)")
    a["q"] = pd.to_datetime(a.day * 86400, unit="s").dt.to_period("Q")
    rows = []
    for q, g in a.groupby("q"):
        if len(g) < 80:
            continue
        be = E3.fit_beta(g); lo, hi = E3.boot(g, E3.fit_beta, n=150)
        l, u = H.ci(g)
        rows.append((str(q), len(g), be, lo, hi, g.pnl.mean(), l, u))
        print(f"  {q}  {len(g):5d} looks  beta {be:.3f} [{lo:.3f},{hi:.3f}]  favourite {g.pnl.mean()*100:+6.2f}c [{l*100:+.2f},{u*100:+.2f}]")
    pd.DataFrame(rows, columns=["q", "looks", "beta", "beta_lo", "beta_hi", "fav", "fav_lo", "fav_hi"]).to_csv(HERE / "quarters.csv", index=False)

    print("\n2. A shared month-to-month factor?")
    o = pd.read_parquet(HUNT / "official_bets.parquet")
    o["event_id"] = o["unit"]
    for lab, b in (("official crowd rule", o), ("favourite map, non-sports", a)):
        b = b.assign(m=pd.to_datetime(b.day * 86400, unit="s").dt.to_period("M").astype(str), ev=b.event_id.fillna(b.market_id).astype(str))
        lo, hi = block_ci(b, "ev"); mlo, mhi = block_ci(b, "m")
        r, p = var_ratio(b)
        print(f"  {lab}: {len(b)} bets, {b.m.nunique()} months, {b.pnl.mean()*100:+.2f}c; 95% by event [{lo*100:+.2f},{hi*100:+.2f}],"
              f" by whole months [{mlo*100:+.2f},{mhi*100:+.2f}]; monthly variance {r:.2f}x independent (p {p:.3f})")

    print("\n3. CLOB daily points vs the dataset's traded prices (Test B markets, days both cover, $100+ traded that day)")
    d = E9["load"]()
    con = duckdb.connect(); con.execute("SET memory_limit='3GB'; SET threads=3")
    con.register("ids", pd.DataFrame({"market_id": d.market_id.unique()}))
    x = con.execute("SELECT m.market_id, m.day, m.usd, m.vwap, m.close FROM '/mnt/project-files/poly-history/daily_market_v2.parquet' m "
                    "JOIN ids USING (market_id) WHERE m.day >= 20600").df()
    j = d.merge(x, on=["market_id", "day"])
    j = j[j.usd >= 100]
    print(f"  {len(j):,} market-days; CLOB minus last trade: median {(j.p_yes - j.close).median()*100:+.2f}c, mean {(j.p_yes - j.close).mean()*100:+.2f}c")
    for lab, g in j.groupby(pd.cut(j.p_yes, [0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0]), observed=True):
        print(f"    CLOB {str(lab):<13} {len(g):6d}  minus last trade {(g.p_yes - g.close).mean()*100:+.2f}c  minus VWAP {(g.p_yes - g.vwap).mean()*100:+.2f}c")

    print("\n4. Test B sliced")
    cand = {m["id"]: m for m in json.load(open(Path(fresh) / "cand.json"))}
    d["vol"] = d.market_id.map(lambda i: float(cand[i].get("volumeNum") or 0))
    PRICE = re.compile(r"\b(reach|dip|hit|above|below|close)\b", re.I); DOLLAR = re.compile(r"\$\s?[\d,.]+[kmb]?\b", re.I)
    ELEC = re.compile(r"\belection|\bwin the\b.*\b(race|seat|governor|senate|house|mayor|presiden)|\bmidterm|\bvotes?\b|\bprimary\b|\bgovernor\b", re.I)
    d["is_price"] = d.question.map(lambda q: bool(PRICE.search(q) and DOLLAR.search(q)))
    d["is_elec"] = d.question.map(lambda q: bool(ELEC.search(q)))
    lab = d[d.kind.notna()]
    for lo, hi in ((0, 2e5), (2e5, 1e6), (1e6, 1e12)):
        E9["fav_map"](f"lifetime volume ${lo/1e3:.0f}k-{'' if hi > 1e11 else f'${hi/1e3:.0f}k'}", lab[(lab.vol >= lo) & (lab.vol < hi)])
    E9["fav_map"]("price-level (reach/dip/hit)", lab[lab.is_price])
    E9["fav_map"]("elections", lab[~lab.is_price & lab.is_elec])
    E9["fav_map"]("everything else", lab[~lab.is_price & ~lab.is_elec])
    top = lab.sort_values("vol", ascending=False).drop_duplicates("event_id")
    E9["fav_map"]("one market per event (most traded)", lab[lab.market_id.isin(top.market_id)])

    print("\n5. The crowd rule's look-alike on the dataset, markets ending in two-month windows")
    h = H.Hist(max_rank=300)
    c = pd.read_parquet(HUNT / "cands300.parquet")
    for w0, w1 in (("2025-10-05", "2025-12-05"), ("2025-12-05", "2026-02-05"), ("2026-02-05", "2026-04-05"),
                   ("2026-04-05", "2026-06-05"), ("2026-06-05", "2026-08-05"), ("2026-08-05", "2026-10-05")):
        a0, a1 = H.day_of(w0), H.day_of(w1)
        dd = c[(c.mtype == "Deadline") & (c.end_day >= a0) & (c.end_day < a1)]
        pf = np.maximum(dd.p_yes, 1 - dd.p_yes)
        x = dd[(pf >= 0.80) & (pf < 0.99) & (dd.te >= 8) & (dd.te <= 30)]
        b = H.bets(h, x, pd.Series(np.where(x.p_yes >= 0.5, "YES", "NO"), index=x.index))
        l, u = H.ci(b)
        print(f"  ending {w0}..{w1}: {len(b):3d} bets {b.pnl.mean()*100:+6.2f}c [{l*100:+.2f},{u*100:+.2f}]  lost {int(b.lost.sum())} (prices say {(1 - b.p_dec).sum():.0f})")
