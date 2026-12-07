"""Score-weighted 30-stock portfolios and within-sector fifths for any monthly score (João, 2026-12-07 00:03 UTC:
"everything should always be like a portfolio, with like 30 positions, all weighed by their good man ranking").

Each month-end: rank the S&P 500 members by the score, hold 30. A holding stays while it ranks in the top 45; the
free slots go to the best names not held. Weights follow the rank inside the 30: the best gets 30 parts, the 30th
gets 1 part (6.5% down to 0.2%). Rebalanced on the month's last trading day, 10 bp per dollar traded.
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd

H = Path(__file__).parent; D = H / "data"; NBD = H.parent / "name_beauty" / "data"
sys.path.insert(0, str(H.parent / "name_beauty"))
from backtest import stats

N, KEEP, COST = 30, 45, 10 / 1e4


def load_px():
    px = pd.read_csv(NBD / "adjclose.csv", index_col=0, parse_dates=True).sort_index().ffill(limit=5)
    irx = pd.read_csv(NBD / "irx.csv", index_col=0, parse_dates=True).iloc[:, 0]
    return px, irx


def next_month_returns(px):
    me = px.groupby(px.index.to_period("M")).apply(lambda x: x.index.max())
    mpx = px.loc[me.values]; mpx.index = mpx.index.to_period("M").to_timestamp("M")
    return mpx.pct_change().shift(-1)


def trade_day(px, month):
    """The last trading day on or before a calendar month-end."""
    return px.index[px.index.searchsorted(month, side="right") - 1]


def pick(S, px, key="score", n=N, keep=KEEP):
    """S: rows (month, ticker, score). Returns {trade_day: weights}."""
    hist, hold = {}, []
    for m, g in S.dropna(subset=[key]).groupby("month"):
        d = trade_day(px, m)
        g = g[[t in px.columns and pd.notna(px.at[d, t]) for t in g.ticker]]
        s = g.drop_duplicates("ticker").set_index("ticker")[key].sort_values(ascending=False, kind="stable")
        rank = pd.Series(np.arange(1, len(s) + 1), index=s.index)
        kept = [t for t in hold if rank.get(t, 1e9) <= keep]
        sel = kept + [t for t in s.index if t not in kept][: n - len(kept)]
        r = s[sel].rank(method="first")                      # worst of the 30 -> 1, best -> 30
        hist[d] = r / r.sum(); hold = sel
    return hist


def load_caps():
    return pd.read_csv(NBD / "monthly_caps.csv", index_col=0, parse_dates=True)


def cap_weights(w, max_w):
    """Limit every weight to max_w, handing the excess to the others in proportion (a capped index)."""
    w = w / w.sum()
    for _ in range(100):
        over = w > max_w + 1e-12
        if not over.any():
            break
        excess = (w[over] - max_w).sum(); w[over] = max_w
        free = w < max_w - 1e-12
        w[free] += excess * w[free] / w[free].sum()
    return w


def pick_fifth(S, px, key="score", caps=None, top=0.2, keep=0.3, worst=False, max_w=None):
    """The best fifth of every sector each month (João, 2026-12-07 00:29 UTC: "forget the 30 names and do how you
    think is best"). A holding stays while it ranks in its sector's top 30%, which cuts trading. Weights: equal
    (caps None), or market cap within each sector with every sector at its share of all members' market cap, so the
    portfolio looks like the S&P 500 minus the companies that fail the score. worst=True takes the bottom fifth.
    max_w limits any one stock (2026-12-07 03:12 UTC: uncapped, MSFT alone was 23% of the cap-weighted fifth)."""
    hist, hold = {}, set()
    for m, g in S.dropna(subset=[key]).groupby("month"):
        d = trade_day(px, m)
        g = g[[t in px.columns and pd.notna(px.at[d, t]) for t in g.ticker]].drop_duplicates("ticker")
        pr = g.groupby("sector")[key].rank(pct=True, ascending=not worst, method="first")    # 1 = best
        sel = g[(pr > 1 - top) | (g.ticker.isin(hold) & (pr > 1 - keep))]
        if caps is None:
            w = pd.Series(1.0, index=sel.ticker.values)
        else:
            cd = caps.index[caps.index.searchsorted(d, side="right") - 1]
            cap = caps.loc[cd]
            gc = g.assign(cap=g.ticker.map(cap)).dropna(subset=["cap"])
            sc = gc.groupby("sector").cap.sum() / gc.cap.sum()                    # sector weights, S&P-like
            sel = sel.assign(cap=sel.ticker.map(cap)).dropna(subset=["cap"])
            w = sel.cap / sel.groupby("sector").cap.transform("sum") * sel.sector.map(sc)
            w.index = sel.ticker.values
        w = w / w.sum()
        hist[d] = cap_weights(w.copy(), max_w) if max_w else w
        hold = set(sel.ticker)
    return hist


def simulate_w(hist, px):
    """Daily NAV: target weights at each rebalance, drift in between, fees on every dollar traded."""
    reb = sorted(hist); nav, w, parts, turn = 1.0, pd.Series(dtype=float), [], []
    for i, d in enumerate(reb):
        tgt = hist[d]
        t = tgt.subtract(w, fill_value=0).abs().sum(); turn.append(t); nav *= 1 - COST * t
        end = reb[i + 1] if i + 1 < len(reb) else px.index[-1]
        seg = px.loc[d:end, tgt.index].ffill()
        rel = seg / seg.iloc[0]
        port = (rel * tgt).sum(axis=1)
        parts.append(nav * port.iloc[(1 if i else 0):])
        nav *= port.iloc[-1]; w = rel.iloc[-1] * tgt / port.iloc[-1]
    s = pd.concat(parts)
    return s[~s.index.duplicated()], np.array(turn)


def fifths(S, ret, key="score"):
    """Within-sector fifths by score; equal-weight next-month return of each fifth across sectors."""
    S = S.copy()
    S["ret"] = [ret.at[m, t] if (m in ret.index and t in ret.columns) else np.nan for m, t in zip(S.month, S.ticker)]
    rows = {}
    for m, g in S.dropna(subset=[key, "ret"]).groupby("month"):
        q = g.groupby("sector")[key].transform(
            lambda x: pd.qcut(x.rank(method="first"), 5, labels=False) if len(x) >= 5 else np.nan)
        rows[m] = {f"q{i}": g.ret[q == i].mean() for i in range(5)}
    return pd.DataFrame(rows).T


def monthly_stats(r, rf=None):
    """Annual return, volatility, Sharpe and max drawdown of a monthly return series."""
    r = r.dropna(); nav = (1 + r).cumprod()
    ann = nav.iloc[-1] ** (12 / len(r)) - 1; vol = r.std() * np.sqrt(12)
    ex = r - (0 if rf is None else rf.reindex(r.index).fillna(0))
    return dict(ann=ann, vol=vol, sharpe=ex.mean() / r.std() * np.sqrt(12),
                maxdd=(nav / nav.cummax() - 1).min() if len(nav) else np.nan)
