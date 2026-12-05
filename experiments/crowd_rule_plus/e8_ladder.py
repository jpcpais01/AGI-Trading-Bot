"""E8: deadline ladders. The same question with several deadlines ("by March 31", "by June 30", ...). A constant hazard
read off the neighbouring deadline's price gives a fair price for this one; bet where the crowd strays from it.
Also the outright inversions (a near deadline priced above a later one)."""
import re, sys
from pathlib import Path
import duckdb, numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H

HERE = Path(__file__).resolve().parent
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
MON = "|".join(MONTHS + ["jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec"])
MIDX = {m: i + 1 for i, m in enumerate(MONTHS)} | {m[:3]: i + 1 for i, m in enumerate(MONTHS)} | {"sept": 9}
INV = re.compile(r"\b(continue|continues|through|remain|remains|stay|stays|still|survive|survives|last)\b")


def norm(q):
    s = q.lower()
    s = re.sub(r"\b(" + MON + r")\b", " ", s)
    s = re.sub(r"\b(by|before|end of|in|on|the|of|q[1-4]|through|until)\b", " ", s)
    s = re.sub(r"[\d,.$%?!'\"()\-/]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def deadline(q, created, end):
    """Deadline (unix seconds, end of that day) parsed from the question; the market's end date as a fallback."""
    s = q.lower()
    m = re.search(r"\b(?:by|before|through|until|end of|in)\s+(?:the\s+)?(" + MON + r")\.?\s*(\d{1,2})?(?:st|nd|rd|th)?,?\s*(\d{4})?", s)
    c = pd.Timestamp(created, unit="s", tz="UTC")
    if m:
        mo = MIDX[m.group(1)]
        y = int(m.group(3)) if m.group(3) else None
        if y is None:
            y = c.year if mo >= c.month else c.year + 1
        day = int(m.group(2)) if m.group(2) else pd.Timestamp(year=y, month=mo, day=1).days_in_month
        try:
            return pd.Timestamp(year=y, month=mo, day=min(day, 31), tz="UTC").timestamp() + 86399
        except ValueError:
            return end
    m = re.search(r"\b(before|by end of|by the end of|in|by)\s+(20\d\d)\b", s)
    if m:
        y = int(m.group(2)) - (1 if m.group(1) == "before" else 0)
        return pd.Timestamp(year=y, month=12, day=31, tz="UTC").timestamp() + 86399
    return end


lab = pd.read_parquet(H.PH / "fade_vs_ride/market_labels.parquet")
lab = lab[lab.mtype.isin(["Deadline", "Other yes/no"]) & lab.created_at.notna() & lab.end_date.notna()].copy()
lab["nq"] = lab.question.map(norm)
lab["created_ts"] = lab.created_at.astype("int64") // 10**6
lab["end_ts"] = lab.end_date.astype("int64") // 10**6
lab["T"] = [deadline(q, c, e) for q, c, e in zip(lab.question, lab.created_ts, lab.end_ts)]
lab["inv"] = lab.question.str.lower().str.contains(INV)
g = lab.groupby(["event_id", "nq"]).T.transform("nunique")
lad = lab[g >= 2].copy()
lad["lid"] = lad.event_id.astype(str) + "|" + lad.nq
print(f"{lad.lid.nunique()} ladders, {len(lad)} markets ({lad.inv.sum()} 'continues' style)", flush=True)

# decision prices of every ladder market (same rule as the engine: early VWAP >= $100, else the last mark within 3 days)
con = duckdb.connect()
dm = con.execute(f"""SELECT market_id, day, vwap, usd, vwap_late, usd_late FROM '{H.PH}/daily_market_v2.parquet'
                     WHERE market_id IN (SELECT unnest(?)) AND usd >= {H.MINUSD}""", [lad.market_id.tolist()]).df()
dm["day"] = dm.day.astype("int64")
eu = dm.usd - dm.usd_late.fillna(0)
dm["early"] = np.where(eu >= H.MINUSD, (dm.vwap * dm.usd - dm.vwap_late.fillna(0) * dm.usd_late.fillna(0)) / eu.where(eu > 1e-6, 1), np.nan)
dm["px"] = np.where(dm.usd_late.fillna(0) >= H.MINUSD, dm.vwap_late, dm.vwap)
# price on day d = early on d, else px of the last day in [d-3, d-1]
rows = []
for mid, gg in dm.groupby("market_id"):
    gg = gg.sort_values("day")
    days = gg.day.to_numpy(); early = gg.early.to_numpy(); px = gg.px.to_numpy()
    for d in range(days[0], days[-1] + 2):
        j = np.searchsorted(days, d)
        if j < len(days) and days[j] == d and not np.isnan(early[j]):
            rows.append((mid, d, early[j])); continue
        k = np.searchsorted(days, d) - 1
        if k >= 0 and d - days[k] <= 3:
            rows.append((mid, d, px[k]))
P = pd.DataFrame(rows, columns=["market_id", "day", "p"]).merge(lad[["market_id", "lid", "T", "inv", "close_ts" if "close_ts" in lad else "closed_time"]], on="market_id")
P["close_ts"] = (P.closed_time.astype("int64") // 10**6).where(P.closed_time.notna())
P["t"] = P.day * 86400 + 21 * 3600
P = P[(P["T"] > P.t) & ~(P.close_ts.notna() & (P.close_ts <= P.t))]
P["q"] = np.where(P.inv, 1 - P.p, P.p).clip(0.001, 0.999)            # probability the thing happens by T
P["yrs"] = (P["T"] - P.t) / 86400.0
P["lam"] = -np.log(1 - P.q) / P.yrs
print(f"ladder price days {len(P):,}", flush=True)

# for every (market, day): the nearest later sibling and the nearest earlier sibling priced that day
P = P.sort_values(["lid", "day", "T"]).reset_index(drop=True)
P["n_sib"] = P.groupby(["lid", "day"]).market_id.transform("size")
P = P[P.n_sib >= 2].copy()
for nm, sh in (("nxt", -1), ("prv", 1)):
    for col in ("q", "yrs", "lam", "T"):
        P[f"{nm}_{col}"] = P.groupby(["lid", "day"])[col].shift(sh)
P.loc[P.nxt_T == P["T"], [c for c in P if c.startswith("nxt_")]] = np.nan
P.loc[P.prv_T == P["T"], [c for c in P if c.startswith("prv_")]] = np.nan
P["fair_from_later"] = 1 - np.exp(-P.nxt_lam * P.yrs)
P["fair_from_earlier"] = 1 - np.exp(-P.prv_lam * P.yrs)
P["inverted_vs_later"] = P.q - P.nxt_q                                  # > 0: a later deadline is priced below this one
P["inverted_vs_earlier"] = P.prv_q - P.q                                # > 0: an earlier deadline priced above this one
P.to_parquet(HERE / "ladder_prices.parquet")

h = H.Hist(max_rank=300)
c = pd.read_parquet(HERE / "cands300.parquet")
c = c.merge(P[["market_id", "day", "inv", "q", "nxt_q", "prv_q", "fair_from_later", "fair_from_earlier", "inverted_vs_later", "inverted_vs_earlier", "yrs"]],
            on=["market_id", "day"], how="inner")
c = c[c.te >= 1]
print(f"tradeable ladder rows {len(c):,} on {c.market_id.nunique()} markets", flush=True)
W = 46


def side_from_q(c, buy_happen):
    """'happens' side -> YES unless the market is the 'continues' style."""
    happen_is_yes = ~c.inv
    return pd.Series(np.where(buy_happen == happen_is_yes, "YES", "NO"), index=c.index)


print("\nHAZARD GAP vs the nearest LATER deadline (fair = 1-(1-q_later)^(t/t_later)); trade this market")
for X in (0.03, 0.05, 0.10):
    e = c.fair_from_later - c.q
    for lab_, m, happen in (("crowd too high: buy 'not by then'", e <= -X, False), ("crowd too low: buy 'by then'", e >= X, True)):
        x = c[m]
        print(H.line(f"gap >= {X:.2f} {lab_}", H.bets(h, x, side_from_q(x, happen)), width=W))
print("\nHAZARD GAP vs the nearest EARLIER deadline; trade this market")
for X in (0.03, 0.05, 0.10):
    e = c.fair_from_earlier - c.q
    for lab_, m, happen in (("crowd too high: buy 'not by then'", e <= -X, False), ("crowd too low: buy 'by then'", e >= X, True)):
        x = c[m]
        print(H.line(f"gap >= {X:.2f} {lab_}", H.bets(h, x, side_from_q(x, happen)), width=W))
print("\nINVERSIONS (a later deadline priced below an earlier one)")
for X in (0.0, 0.02, 0.05):
    x = c[c.inverted_vs_later > X]
    print(H.line(f"near leg, inverted by > {X:.2f}: buy 'not by then'", H.bets(h, x, side_from_q(x, False)), width=W))
    x = c[c.inverted_vs_earlier > X]
    print(H.line(f"far leg, inverted by > {X:.2f}: buy 'by then'", H.bets(h, x, side_from_q(x, True)), width=W))
