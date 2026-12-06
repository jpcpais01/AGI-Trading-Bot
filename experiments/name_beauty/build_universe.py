"""Monthly point-in-time market caps -> the top 100 US companies at every month-end since Dec 2021.

cap(t) = shares outstanding known at t (Yahoo share-count history, put on today's split basis and cleaned of
outliers) x split-adjusted close at t. Duplicate share classes keep one line (GOOGL for Alphabet, BRK-B, ...).
"""
from pathlib import Path
import numpy as np, pandas as pd

D = Path(__file__).parent / "data"
DUP_CLASSES = {"GOOG", "FOX", "NWS", "UA"}          # second share class of a company already counted
REUSED = {"FB"}                                      # old ticker now names another security (Meta is META)
RENAMED_OK = {"META", "ELV", "MRSH"}                 # ticker changes: same company, share count barely moved
ELIGIBLE_FROM = {"TEAM": "2022-10-01"}               # Atlassian moved its domicile from the UK to the US in 2022
# Every S&P 500 member counts as a US company (S&P's own domicile rule); outside the index only US companies.


def month_ends(close):
    me = close.groupby(close.index.to_period("M")).apply(lambda x: x.index.max())
    return pd.DatetimeIndex(me.values)


def clean_shares(close):
    sh = pd.read_csv(D / "shares.csv", parse_dates=["date"])
    sp = pd.read_csv(D / "splits.csv", parse_dates=["date"])
    out = {}
    for t, g in sh.groupby("ticker"):
        g = g.groupby("date")["shares"].median().sort_index()
        g = g[g > 0]
        s = sp[sp.ticker == t]
        f = pd.Series(1.0, index=g.index)
        for d, r in zip(s.date, s.ratio):
            if r > 0 and r != 1:
                f[g.index < d] *= r                       # counts reported before a split -> today's basis
        g = g * f
        med = g.rolling(9, center=True, min_periods=1).median()
        g = g[(g / med).between(0.7, 1.43)]               # drop glitches (wrong-basis prints, typos)
        out[t] = g
    return out


def caps():
    close = pd.read_csv(D / "close.csv", index_col=0, parse_dates=True)
    close = close.drop(columns=[c for c in close.columns if c in DUP_CLASSES | REUSED | {"QQQ", "SPY", "RSP"}])
    me = month_ends(close.loc["2021-12-01":])
    sh = clean_shares(close)
    cap = pd.DataFrame(index=me, columns=close.columns, dtype=float)
    for t in close.columns:
        if t not in sh or sh[t].empty:
            continue
        s = sh[t]
        known = s.reindex(s.index.union(me)).ffill().reindex(me)
        first_px = close[t].first_valid_index()
        if t in RENAMED_OK or s.index[0] <= first_px + pd.Timedelta(days=180):
            known = known.fillna(s.iloc[0])               # before the first print: the first print
        # else: no share count for those months (e.g. a ticker that inherited an older company's prices) -> no cap
        px = close[t].reindex(me, method="ffill", limit=3)  # a delisted name's last price lingers <= 3 days
        last = close[t].last_valid_index()
        px[me > last + pd.Timedelta(days=5)] = np.nan       # gone after delisting
        cap[t] = known.values * px.values
        if t in ELIGIBLE_FROM:
            cap.loc[cap.index < ELIGIBLE_FROM[t], t] = np.nan
    return cap


if __name__ == "__main__":
    cap = caps()
    cap.to_csv(D / "monthly_caps.csv")
    rank = cap.rank(axis=1, ascending=False)
    top = {d.strftime("%Y-%m-%d"): list(rank.loc[d][rank.loc[d] <= 100].sort_values().index) for d in cap.index}
    pd.Series(top).to_json(D / "top100.json")
    ever = sorted({t for v in top.values() for t in v})
    print("month-ends", len(cap.index), cap.index[0].date(), cap.index[-1].date(), "| ever top-100:", len(ever))
    for d in [cap.index[0], cap.index[12], cap.index[24], cap.index[36], cap.index[48], cap.index[-1]]:
        r = cap.loc[d].dropna().sort_values(ascending=False)
        print(d.date(), "top5", [(t, round(v / 1e9)) for t, v in r.head(5).items()],
              "| #100 $%.0fB #120 $%.0fB" % (r.iloc[99] / 1e9, r.iloc[119] / 1e9))
