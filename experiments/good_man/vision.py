"""Vision (João, 2026-12-07 00:13 UTC): "how it correlates to the world of the fastest growing market areas".

Market areas are GICS sub-industries (today's S&P 500 list: a company that left the index has no label, so it does
not define an area, but it still gets a Vision score). At each month-end:
1. Area growth: the area's total revenue in its members' latest usable fiscal year over the same members' previous
   year (accounts count 90 days after the year end), so a big member weighs more than a small one.
2. The growth world: the fastest-growing areas that together hold a fifth of the ranked companies.
3. Vision: the correlation, over the past 252 trading days, between the company's daily return beyond the market
   (the equal-weight average of the members) and the growth world's daily return beyond the market.
Revenue growth needs two usable fiscal years, which Yahoo's accounts give from early 2024, so this Vision starts
then. A second definition covers the whole period (reported as a variant): area growth = the 12-month change in the
area's total market value.
Usage: python3 vision.py   (writes data/vision.csv)
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd

H = Path(__file__).parent; D = H / "data"; NBD = H.parent / "name_beauty" / "data"
sys.path.insert(0, str(H))
import portfolio as P

WINDOW, MIN_OBS, SHARE = 252, 150, 0.2


def labels():
    cur = pd.read_csv(NBD / "sp500_current.csv")
    return dict(zip(cur.Symbol.str.replace(".", "-", regex=False), cur["GICS Sub-Industry"]))


def growth_world(growth, members):
    """The fastest-growing areas that together hold SHARE of the labelled companies."""
    total = sum(len(members[a]) for a in growth.index); picked = []
    for a in growth.sort_values(ascending=False).index:
        if len(picked) >= SHARE * total:
            break
        picked += members[a]
    return picked


def vision_scores(r, d, tickers, world):
    """Correlation of each company's return beyond the market with the growth world's, past WINDOW days to d."""
    win = r.loc[:d].iloc[-WINDOW:]
    mkt = win[tickers].mean(axis=1)
    y = win[world].mean(axis=1) - mkt
    x = win[tickers].sub(mkt, axis=0)
    c = x.corrwith(y)
    return c.where(x.notna().sum() >= MIN_OBS)


def main():
    px, _ = P.load_px()
    r = px.pct_change(fill_method=None)
    lab = labels()
    G = pd.read_csv(D / "grades.csv", parse_dates=["month", "fiscal_end"])
    acc = pd.read_csv(D / "accounts.csv", parse_dates=["fiscal_end"])
    rev = acc[acc.field == "TotalRevenue"].set_index(["ticker", "fiscal_end"]).value
    G["revenue"] = [rev.get((t, fe), np.nan) for t, fe in zip(G.ticker, G.fiscal_end)]
    caps = pd.read_csv(NBD / "monthly_caps.csv", index_col=0, parse_dates=True)
    rows, worlds = [], {}
    for m, g in G.groupby("month"):
        d = P.trade_day(px, m)
        tickers = [t for t in g.ticker.unique() if t in r.columns]
        g = g.assign(area=g.ticker.map(lab))
        out = pd.DataFrame(index=tickers)
        # (1) revenue-defined growth world
        k = g.dropna(subset=["area", "sales_growth"])
        k = k[k.revenue.gt(0) & k.sales_growth.gt(-1)]
        if len(k) >= 0.5 * len(g):
            prev = k.revenue / (1 + k.sales_growth)
            growth = k.revenue.groupby(k.area).sum() / prev.groupby(k.area).sum() - 1
            members = k.groupby("area").ticker.apply(lambda s: [t for t in s if t in r.columns])
            world = growth_world(growth, members)
            out["vision_rev"] = vision_scores(r, d, tickers, world)
            worlds[str(m.date())] = sorted(growth.sort_values(ascending=False).index[:8])
        # (2) market-value-defined growth world
        cd = caps.index[caps.index.searchsorted(d, side="right") - 1]
        c0 = caps.index[caps.index.searchsorted(cd - pd.DateOffset(months=12), side="right") - 1]
        kk = g.dropna(subset=["area"]).drop_duplicates("ticker")
        kk = kk[[t in caps.columns and caps.at[cd, t] > 0 and caps.at[c0, t] > 0 for t in kk.ticker]]
        if c0 < cd and len(kk):
            now = pd.Series([caps.at[cd, t] for t in kk.ticker], index=kk.index)
            then = pd.Series([caps.at[c0, t] for t in kk.ticker], index=kk.index)
            growth_m = now.groupby(kk.area).sum() / then.groupby(kk.area).sum() - 1
            members_m = kk.groupby("area").ticker.apply(lambda s: [t for t in s if t in r.columns])
            out["vision_mkt"] = vision_scores(r, d, tickers, growth_world(growth_m, members_m))
        out["month"] = m
        rows.append(out.rename_axis("ticker").reset_index())
    V = pd.concat(rows)
    V.to_csv(D / "vision.csv", index=False)
    cov = V.groupby("month")[["vision_rev", "vision_mkt"]].apply(lambda x: x.notna().mean()).round(2)
    print(cov.iloc[::4].to_string())
    for m in list(worlds)[::6] + [list(worlds)[-1]]:
        print(m, "fastest areas:", worlds[m])


if __name__ == "__main__":
    main()
