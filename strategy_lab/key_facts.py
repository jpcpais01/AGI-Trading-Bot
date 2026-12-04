"""Facts behind the scoreboard that the variant tables don't hold, written to strategy_lab/results/.

1. underdog_last10s.csv: in the last 10 s, how often a cheap underdog won vs what its price implied (development
   periods only; one observation per market, the latest of T-10 s and T-5 s).
2. live_books.csv: the recorder's live order books at fixed seconds before the end (best bid/ask of the favourite and
   the underdog, the underdog's size at its best ask, who won).
3. live_negrisk_summary.csv / live_negrisk_near.csv: the live scan of every multi-outcome event's books.
4. n4_simultaneity.csv: for the multi-outcome signals, how many were sports games, and how many had every outcome's
   bid above $1.05 within one minute (from n4_simultaneity.py).
"""
import json
import os

import numpy as np
import pandas as pd

DATA = "/home/user/data"
OUT = os.path.join(os.path.dirname(__file__), "results")


def underdog_last10s():
    rows = []
    for per, era in (("spot_dev", "spot price at the end"), ("twap_dev", "60 s average at the end")):
        st = pd.read_parquet(f"{DATA}/states_{per}.parquet")
        st = st[st.tau.isin([5, 10]) & st.up_last.notna() & (st.up_last != 0.5) & st.up_won.notna()]
        fav_up = st.up_last > 0.5
        d = pd.DataFrame(dict(mid=st.mid, tau=st.tau, tf=st.tf,
                              px=np.where(fav_up, st.ask_dn, st.ask_up),
                              win=np.where(fav_up, 1 - st.up_won, st.up_won))).dropna()
        d = d.sort_values("tau").drop_duplicates("mid")  # the latest observation per market
        for lo, hi, label in ((0, 0.0015, "0.1c"), (0.0015, 0.0105, "1c"), (0.0105, 0.05, "2-5c")):
            x = d[(d.px > lo) & (d.px <= hi)]
            rows.append(dict(era=era, price=label, markets=len(x), avg_price=x.px.mean(), implied_wins=x.px.sum(),
                             wins=int(x.win.sum()), win_rate=x.win.mean()))
    pd.DataFrame(rows).to_csv(f"{OUT}/underdog_last10s.csv", index=False)


def live_books():
    from strategy_lab.live_books import all_books, results
    b, r = all_books(), results()
    r = r.drop_duplicates("slug", keep="last")[["slug", "up_won"]]
    b = b.merge(r, on="slug", how="left")
    rows = []
    for _, x in b.iterrows():
        m0, m1 = np.nanmean([x.bid0, x.ask0]), np.nanmean([x.bid1, x.ask1])
        f = 0 if m0 >= m1 else 1
        u = 1 - f
        fav_won = np.nan if pd.isna(x.up_won) else float((f == 0) == (x.up_won == 1))
        rows.append(dict(slug=x.slug, t_end=x.t_end, tau=x.tau, fav_side="Up" if f == 0 else "Down",
                         fav_bid=x[f"bid{f}"], fav_ask=x[f"ask{f}"], fav_ask_size=x[f"asksz{f}"],
                         dog_bid=x[f"bid{u}"], dog_ask=x[f"ask{u}"], dog_ask_size=x[f"asksz{u}"],
                         up_won=x.up_won, fav_won=fav_won))
    pd.DataFrame(rows).to_csv(f"{OUT}/live_books.csv", index=False)


def live_negrisk():
    s = pd.read_csv(f"{DATA}/negrisk_scan.csv")
    summ = []
    for ts, g in s.groupby("ts"):
        if len(g) < 500:  # the first scan paged wrongly and saw 3 events; not a scan of the market
            continue
        yes = g[g.yes_basket_edge > 0]
        no = g[g.no_basket_edge > 0]
        summ.append(dict(ts=int(ts), events=len(g), no_basket_free=len(no), yes_basket_free=len(yes),
                         yes_free_usd=float((yes.yes_basket_size * yes.sum_asks).sum()),
                         no_free_usd=float((no.no_basket_size * (no.n - 1 - no.no_basket_edge)).sum()),
                         best_no_edge=g.no_basket_edge.max(), best_yes_edge=g.yes_basket_edge.max()))
    pd.DataFrame(summ).to_csv(f"{OUT}/live_negrisk_summary.csv", index=False)
    s = s[s.ts.map(s.groupby("ts").size()) >= 500]
    near = s[(s.yes_basket_edge > -0.01) | (s.no_basket_edge > -0.01)]
    near.to_csv(f"{OUT}/live_negrisk_near.csv", index=False)


def n4_simultaneity():
    r = pd.read_parquet(f"{DATA}/n/n4_simultaneity.parquet")
    u = pd.read_parquet(f"{DATA}/n/universe.parquet", columns=["event_id", "is_sports"])
    sports = u.assign(event_id=u.event_id.astype(str)).groupby("event_id").is_sports.max()
    r["sports"] = r.event_id.astype(str).map(sports).fillna(False).astype(bool)
    rows = []
    for per, g in r.groupby("period"):
        rows.append(dict(period={"dev": "development", "hold": "holdout"}[per], signals=len(g), sports=int(g.sports.sum()),
                         simultaneous=int(g.simultaneous.sum()), share=g.simultaneous.mean(),
                         ret_simultaneous=g[g.simultaneous].ret.mean(), ret_other=g[~g.simultaneous].ret.mean()))
    pd.DataFrame(rows).to_csv(f"{OUT}/n4_simultaneity.csv", index=False)


if __name__ == "__main__":
    n4_simultaneity()
    underdog_last10s()
    live_books()
    live_negrisk()
    for f in ("underdog_last10s", "live_negrisk_summary", "n4_simultaneity"):
        print(pd.read_csv(f"{OUT}/{f}.csv").round(4).to_string())
