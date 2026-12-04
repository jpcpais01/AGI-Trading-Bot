"""Build the scoreboard page's data from the lab's result files (strategy_lab/results/*.csv).

Writes one JSON file per dataset, {rows, meta}, into strategy_lab/scoreboard/. Returns are per $1 staked, after the
taker fee and one tick of slippage, in percent. "Best" variant = the highest z in development (the rule that picked
the variant each survivor sent to the holdout). Verdicts: "Loses" when at least half of a strategy's variants lose
significantly (z < -1.96) and none wins significantly; "No edge" when it survived nothing otherwise.
"""
import json
import os

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
OUT = os.path.join(HERE, "scoreboard")
CODE = open(os.path.abspath(__file__)).read()

FAMILY = 202  # variants pre-registered
STRATS = [  # id, name, market, the rule in a line
    ("C1", "Fade the late favourite (João's idea)", "Crypto up/down, 5 & 15 min", "Buy the underdog 5–60 s before the end"),
    ("C2", "Ride the late favourite", "Crypto up/down, 5 & 15 min", "Buy the favourite 5–60 s before the end"),
    ("C3", "Fair-value model", "Crypto up/down, 5 & 15 min", "Buy the side a price model says is 3–8¢ too cheap"),
    ("C4", "Cross-asset lag", "Crypto up/down, 5 & 15 min", "BTC's side ≥85¢, ETH's same side ≤60¢: buy ETH's"),
    ("C5", "Late 2¢ bid", "Crypto up/down, 5 & 15 min", "Rest a 2¢ bid on the underdog for the last 30 s"),
    ("N1", "News shock", "Non-sports markets", "After a 15–25¢ move in an hour, fade it or ride it"),
    ("N2", "Sports in-play shock", "Live sports games", "After a 15–25¢ move in 5 min, fade it or ride it"),
    ("N3", "Nested deadlines", "'By date' and price ladders", "When an earlier deadline trades above a later one, buy both sides"),
    ("N4", "Multi-outcome sums", "Multi-outcome events", "When the outcomes' prices add up to ≠ $1, buy the whole set"),
    ("N5", "After the deadline", "Markets awaiting resolution", "Buy or fade the 90–99¢ side after the end date"),
    ("N6", "New-market extremes", "Markets in their first day", "Buy or fade a side trading ≤15¢"),
    ("N7", "Weekend moves", "All non-crypto markets", "Fade or ride a 10¢+ Friday-to-Sunday move"),
    ("N8", "Mention markets", "'Will X say …' markets", "24 h before the end, buy NO or YES at 15–85¢"),
    ("N9", "Order-flow pressure", "All non-crypto markets", "After $20k+ of one-sided buying in an hour, ride or fade"),
    ("N10", "Crypto price targets", "'BTC/ETH above $X' markets", "Buy the side cheaper than a lognormal model"),
]
HOLD_WORDS = {
    "C2": "Buy the favourite 5 s before a 5-minute market ends, when it trades 60–80¢ (spot-settled era)",
    "C3": "Buy the side 8¢+ below the model, 10 s before a 15-minute market ends (spot-settled era)",
    "N4": "Multi-outcome event whose YES bids add up to more than $1.05: buy every NO",
}


def pct(x):
    return None if x is None or pd.isna(x) else round(float(x) * 100, 1)


def write(name, rows, inputs):
    rows = json.loads(pd.DataFrame(rows).to_json(orient="records"))  # NaN -> null
    meta = [{"label": "scoreboard.py", "value": CODE, "type": "code", "lang": "python"},
            {"label": "Input", "value": ", ".join(f"strategy_lab/results/{i}" for i in inputs)}]
    with open(os.path.join(OUT, f"{name}.json"), "w") as f:
        json.dump({"rows": rows, "meta": meta}, f, ensure_ascii=False, separators=(",", ":"))


def main():
    os.makedirs(OUT, exist_ok=True)
    fam = pd.read_csv(f"{RES}/dev_family.csv")
    hold = pd.read_csv(f"{RES}/holdout.csv")
    c12 = pd.read_csv(f"{RES}/c12_dev.csv")
    dog = pd.read_csv(f"{RES}/underdog_last10s.csv")
    books = pd.read_csv(f"{RES}/live_books.csv")
    nr = pd.read_csv(f"{RES}/live_negrisk_summary.csv").iloc[-1]

    d1 = dog[dog.price == "1c"].set_index("era")
    spot1, twap1 = d1.loc["spot price at the end"], d1.loc["60 s average at the end"]
    notes = {
        "C1": f"Late favourites are underpriced, not overpriced: in the last 10 s, 1¢ underdogs won {int(spot1.wins)} of "
              f"{int(spot1.markets):,} times where their price implied {spot1.implied_wins:.0f}",
        "C2": "Survived development, then lost money in the held-out month",
        "C3": "The market beats the model; its one surviving variant lost in the held-out month",
        "C4": "ETH's 'lag' is its own price path: buying it loses",
        "C5": "The 2¢ bids fill often (a third to over half the time), almost only on losers",
        "N1": "Riding loses; fading doesn't pay either",
        "N2": "Fading in-play swings loses badly; riding loses less",
        "N3": "Rare and not significant",
        "N4": f"Paid in the held-out months, but half the signals never existed at one moment, and "
              f"{int(nr.events):,} live events had {int(nr.no_basket_free)} free baskets",
        "N5": "The 90–99¢ side is slightly overpriced after costs; the cheap side far more",
        "N6": "Both sides lose after costs",
        "N7": "Fading weekend moves loses; riding doesn't pay",
        "N8": "Buying YES loses; NO is about fair after costs",
        "N9": "Both lose after costs; riding loses most",
        "N10": "Not run yet; counted as a failure in the correction",
    }

    board = []
    for sid, name, market, rule in STRATS:
        g = fam[fam.strategy == sid]
        h = hold[hold.strategy == sid]
        row = dict(id=sid, strategy=name, market=market, rule=rule, variants=len(g), losing=int((g.z < -1.96).sum()),
                   survived=int(g.dev_survivor.sum()), best_variant=None, best_n=None, best_ret=None, best_z=None,
                   holdout_ret=None, holdout_n=None, verdict=None, tradable="No", note=notes[sid])
        if len(g):
            b = g.sort_values("z", ascending=False).iloc[0]
            row.update(best_variant=b.variant, best_n=int(b.n), best_ret=pct(b.mean_ret), best_z=round(float(b.z), 1))
        if len(h):
            h = h.iloc[0]
            row.update(holdout_ret=pct(h.mean_ret), holdout_n=int(h.n))
            row["verdict"] = "Passed holdout, not tradable" if h.confirmed else "Failed holdout"
        elif not len(g):
            row["verdict"] = "Not run"
        elif (g.z > 1.96).sum() == 0 and (g.z < -1.96).mean() >= 0.5:  # most variants lose significantly, none wins
            row["verdict"] = "Loses"
        else:
            row["verdict"] = "No edge"
        board.append(row)
    write("scoreboard", board, ["dev_family.csv", "holdout.csv", "underdog_last10s.csv", "live_negrisk_summary.csv"])

    c1 = fam[fam.strategy == "C1"]
    summary = dict(registered=FAMILY, run=len(fam), strategies=len(STRATS), dev_survivors=int(fam.dev_survivor.sum()),
                   dev_strategies=int(fam[fam.dev_survivor].strategy.nunique()), holdout_tested=len(hold),
                   holdout_passed=int(hold.confirmed.sum()), tradable=0, c1_variants=len(c1),
                   c1_losing=int((c1.z < -1.96).sum()),
                   c1_mean=pct((c1.n * c1.mean_ret).sum() / c1.n.sum()),
                   holm_first_z=round(float(norm.isf(0.05 / FAMILY)), 2))
    write("summary", [summary], ["dev_family.csv", "holdout.csv"])

    curve = []
    era = {"spot": "Spot price at the end (to Aug 6)", "twap": "60 s average at the end (from Aug 7)"}
    for (reg, tau), g in c12.groupby(["regime", "tau"]):
        f, r = g[g.strategy == "C1"], g[g.strategy == "C2"]
        curve.append(dict(era=era[reg], seconds_left=int(tau), fade_trades=int(f.n.sum()),
                          fade_ret=pct((f.n * f.mean_ret).sum() / f.n.sum()),
                          fav_trades=int(r.n.sum()), fav_price=pct((r.n * r.avg_fav).sum() / r.n.sum()),
                          fav_paid=pct((r.n * r.avg_px).sum() / r.n.sum()),
                          fav_won=pct((r.n * r.hit).sum() / r.n.sum())))
    write("fade_curve", curve, ["c12_dev.csv"])

    dog_era = {"spot price at the end": era["spot"], "60 s average at the end": era["twap"]}
    dog_px = {"0.1c": "0.1¢", "1c": "1¢", "2-5c": "2–5¢"}
    dog_rows = [dict(key=f"{r.era} {r.price}", era=dog_era[r.era], price=dog_px[r.price], markets=int(r.markets),
                     avg_price=round(float(r.avg_price) * 100, 2), implied_wins=round(float(r.implied_wins), 1),
                     wins=int(r.wins), win_rate=round(float(r.win_rate) * 100, 2)) for r in dog.itertuples()]
    write("underdog", dog_rows, ["underdog_last10s.csv"])

    hrows = []
    for h in hold.itertuples():
        b = fam[(fam.strategy == h.strategy) & (fam.variant == h.variant)].iloc[0]
        hrows.append(dict(id=h.strategy, test=HOLD_WORDS[h.strategy], dev_n=int(b.n), dev_ret=pct(b.mean_ret),
                          dev_z=round(float(b.z), 1), holdout_n=int(h.n), holdout_ret=pct(h.mean_ret),
                          holdout_z=round(float(h.z), 2), holm_p=round(float(h.holm), 3),
                          result="Passed (paper)" if h.confirmed else "Failed"))
    write("holdout", hrows, ["dev_family.csv", "holdout.csv"])

    lb = []
    for tau, g in books.groupby("tau"):
        res = g.dropna(subset=["fav_won"])
        lb.append(dict(seconds_left=int(tau), markets=int(g.slug.nunique()),
                       fav_no_sellers=pct(g.fav_ask.isna().mean()), dog_ask=round(float(g.dog_ask.median()) * 100, 1),
                       dog_shares=int(round(g.dog_ask_size.median())), resolved=len(res),
                       fav_won=pct(res.fav_won.mean())))
    lb.sort(key=lambda r: -r["seconds_left"])
    write("live_books", lb, ["live_books.csv"])

    sim = pd.read_csv(f"{RES}/n4_simultaneity.csv")
    write("n4_check", [dict(period=r.period, signals=int(r.signals), sports=int(r.sports), simultaneous=int(r.simultaneous),
                            share=pct(r.share),
                            ret_simultaneous=pct(r.ret_simultaneous), ret_other=pct(r.ret_other)) for r in sim.itertuples()],
          ["n4_simultaneity.csv"])

    write("negrisk_live", [dict(scanned_utc=pd.Timestamp(int(nr.ts), unit="s").strftime("%Y-%m-%d %H:%M"),
                                events=int(nr.events), no_free=int(nr.no_basket_free), yes_free=int(nr.yes_basket_free),
                                yes_free_usd=round(float(nr.yes_free_usd), 0),
                                best_no_edge=pct(nr.best_no_edge), best_yes_edge=pct(nr.best_yes_edge))],
          ["live_negrisk_summary.csv"])

    v = fam.copy()
    v["key"] = v.strategy + " · " + v.variant
    v["group"] = np.where(v.strategy.str.startswith("C"), "Crypto up/down", "Everything else")
    vrows = [dict(key=r.key, id=r.strategy, variant=r.variant, group=r.group, n=int(r.n), ret=pct(r.mean_ret),
                  z=round(float(r.z), 2), holm_p=round(float(r.holm), 4), survived="Yes" if r.dev_survivor else "No")
             for r in v.itertuples()]
    write("variants", vrows, ["dev_family.csv"])

    # Study 2: entries 90-240 s before the end, under the 60 s average (its own family of 80)
    s2 = pd.read_csv(f"{RES}/study2_dev.csv")
    cal = pd.read_csv(f"{RES}/study2_calibration.csv")
    names = {"D1": "fade", "D2": "ride", "D3": "model"}

    def wmean(g, col):
        return (g.n * g[col]).sum() / g.n.sum()

    ctau = cal[cal.by == "tau"].assign(tau=lambda d: d.key.astype(int)).set_index("tau")
    s2c = []
    for tau, g in s2.groupby("tau"):
        row = dict(seconds_left=int(tau), fav_price=pct(ctau.loc[tau, "last_price"]), fav_paid=pct(ctau.loc[tau, "paid"]),
                   fav_won=pct(ctau.loc[tau, "won"]))
        for sid, nm in names.items():
            h = g[g.strategy == sid]
            row[f"{nm}_trades"], row[f"{nm}_ret"] = int(h.n.sum()), pct(wmean(h, "mean_ret"))
        s2c.append(row)
    s2c.sort(key=lambda r: -r["seconds_left"])
    write("study2_curve", s2c, ["study2_dev.csv", "study2_calibration.csv"])

    cb = cal[cal.by == "band"]
    write("study2_calib", [dict(band="–".join(str(round(float(x) * 100)) for x in r.key.split("-")) + "¢",
                                trades=int(r.n), last_price=pct(r.last_price),
                                paid=pct(r.paid), won=pct(r.won)) for r in cb.itertuples()],
          ["study2_calibration.csv"])

    best = s2.sort_values("z", ascending=False).iloc[0]
    allc = cal[cal.by == "band"]
    s2s = dict(variants=len(s2), survivors=int(s2.dev_survivor.sum()), best_z=round(float(best.z), 2),
               best_variant=f"{best.strategy} {best.variant}", best_ret=pct(best.mean_ret),
               holm_first_z=round(float(norm.isf(0.05 / len(s2))), 2),
               fav_price=pct((allc.n * allc.last_price).sum() / allc.n.sum()),
               fav_won=pct((allc.n * allc.won).sum() / allc.n.sum()))
    for sid, nm in names.items():
        g = s2[s2.strategy == sid]
        s2s.update({f"{nm}_variants": len(g), f"{nm}_losing": int((g.z < -1.96).sum()),
                    f"{nm}_winning": int((g.z > 1.96).sum()), f"{nm}_ret": pct(wmean(g, "mean_ret")),
                    f"{nm}_trades": int(g.n.sum())})
    write("study2_summary", [s2s], ["study2_dev.csv", "study2_calibration.csv"])

    s2v = s2.assign(key=s2.strategy + " · " + s2.variant)
    write("study2_variants", [dict(key=r.key, id=r.strategy, variant=r.variant, n=int(r.n), ret=pct(r.mean_ret),
                                   z=round(float(r.z), 2), holm_p=round(float(r.holm), 4),
                                   survived="Yes" if r.dev_survivor else "No") for r in s2v.itertuples()],
          ["study2_dev.csv"])


if __name__ == "__main__":
    main()
    for f in sorted(os.listdir(OUT)):
        print(f, os.path.getsize(os.path.join(OUT, f)))
