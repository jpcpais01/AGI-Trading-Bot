"""Chart data: how often the favourite won vs its decision price, by price band, in three samples:
- before Aug 2025 (dev, where beta was fitted) and Aug 2025 - Oct 4 2026 (Test A): E5's looks (non-sports, one look
  per market per days-left bucket 4-112, the dataset's top 300);
- fresh markets that ended Oct 5 - Dec 4 2026 (Test B', look-ahead-free): markets that had traded $10k+ by Oct 4,
  decisions from Oct 5, CLOB daily points (E14's $10k floor, the larger of its two samples);
plus the squeeze curve for the dev beta, and each sample pooled at 90-98c (the tail) and 50-90c (the middle). Decision price and outcome only (no fills). Writes chart_tails.json.
Usage: python -I chart_tails.py FRESHDIR FRESHEVDIR"""
import json, sys
from pathlib import Path
import duckdb, numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "crowd_rule_plus"))
import hunt as H  # noqa: E402
import e3_mle as E3  # noqa: E402

BANDS = [(0.50, 0.65), (0.65, 0.80), (0.80, 0.90), (0.90, 0.95), (0.95, 0.98)]
DM = "/mnt/project-files/poly-history/daily_market_v2.parquet"
CUT = 20730  # 2026-10-04


def cell(x, n=2000, seed=1):
    g = x.assign(ev=x.ev.astype(str)).groupby("ev").agg(w=("won", "sum"), p=("pf", "sum"), k=("won", "size"))
    w, p, k = g.w.to_numpy(), g.p.to_numpy(), g.k.to_numpy()
    rng = np.random.default_rng(seed)
    bs = [(w[i].sum() - p[i].sum()) / k[i].sum() for i in (rng.integers(0, len(g), len(g)) for _ in range(n))]
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return {"n": int(len(x)), "events": int(len(g)), "price": float(x.pf.mean()), "won": float(x.won.mean()),
            "gap": float(x.won.mean() - x.pf.mean()), "lo": float(lo), "hi": float(hi)}


def fresh_looks(dl, ev):
    src = (HERE / "e9_testb.py").read_text().split('if __name__ == "__main__":')[0]
    sys.argv = ["e9", dl, ev]
    E = {"__file__": str(HERE / "e9_testb.py"), "__name__": "e9"}
    exec(compile(src, "e9", "exec"), E)
    d = E["load"]()
    con = duckdb.connect(); con.execute("SET memory_limit='3GB'; SET threads=3")
    con.register("ids", pd.DataFrame({"market_id": d.market_id.unique()}))
    v = con.execute(f"SELECT market_id, sum(usd) AS usd FROM '{DM}' JOIN ids USING (market_id) WHERE day <= {CUT} GROUP BY 1").df()
    keep = set(v[v.usd >= 10_000].market_id)
    x = d[d.market_id.isin(keep) & (d.day > CUT) & d.kind.notna()]
    b = E["bet"](E["first_in_buckets"](x, 0.02, 0.98), np.where(E["first_in_buckets"](x, 0.02, 0.98).p_yes >= 0.5, "YES", "NO"))
    return pd.DataFrame({"pf": b.p_dec.to_numpy(), "won": b.payout.to_numpy(), "ev": b.event_id.fillna(b.market_id).to_numpy()})


if __name__ == "__main__":
    a = pd.read_parquet(HERE / "types_bets.parquet")
    a = a[a.mtype != "Match winner"].copy()
    a["won"] = np.where(a.side == "YES", a.o_yes, 1 - a.o_yes)
    a["ev"] = a.event_id.fillna(a.market_id)
    dev, tst = a[a.day < H.SPLIT], a[a.day >= H.SPLIT]
    beta = float(E3.fit_beta(dev))
    samples = {"dev": dev[["pf", "won", "ev"]], "testA": tst[["pf", "won", "ev"]]}
    if len(sys.argv) >= 3:
        samples["fresh"] = fresh_looks(sys.argv[1], sys.argv[2])
    out = {"beta_dev": beta, "beta_testA": float(E3.fit_beta(tst)), "periods": {}}
    for lab, x in samples.items():
        rows = [{"band": [lo, hi], **cell(x[(x.pf >= lo) & (x.pf < hi)])} for lo, hi in BANDS]
        out["periods"][lab] = {"n": int(len(x)), "events": int(x.ev.nunique()), "bands": rows,
                               "tail": cell(x[(x.pf >= 0.90) & (x.pf < 0.98)]), "middle": cell(x[(x.pf >= 0.50) & (x.pf < 0.90)])}
    ps = np.round(np.arange(0.50, 0.9801, 0.005), 3)
    out["curve"] = [[float(p), float(E3.q_yes(np.array([p]), beta)[0] - p)] for p in ps]
    (HERE / "chart_tails.json").write_text(json.dumps(out, indent=1))
    print(f"beta dev {beta:.3f}, Test A {out['beta_testA']:.3f}")
    for lab, v in out["periods"].items():
        print(lab, v["n"], "looks", v["events"], "events")
        for r in v["bands"]:
            th = (E3.q_yes(np.array([r["price"]]), beta)[0] - r["price"]) * 100
            print(f"  {r['band'][0]*100:.0f}-{r['band'][1]*100:.0f}c  {r['n']:5d} looks {r['events']:4d} events  price {r['price']*100:5.1f}c"
                  f"  won {r['won']*100:5.1f}%  gap {r['gap']*100:+5.1f} [{r['lo']*100:+.1f},{r['hi']*100:+.1f}]  theory {th:+.1f}")
        for k in ("tail", "middle"):
            r = v[k]
            print(f"  {k:<7} {r['n']:5d} looks {r['events']:4d} events  price {r['price']*100:5.1f}c  won {r['won']*100:5.1f}%"
                  f"  gap {r['gap']*100:+5.2f} [{r['lo']*100:+.2f},{r['hi']*100:+.2f}]")
