"""The N family (everything except the crypto up/down markets), on hourly and 5-minute bars built from fills.

Every function returns a trade list: one row per (variant, market) with the signal time, the side, the entry price
(the last price a taker paid for that side in the signal bar + 1 cent), the fee rate, the payout and the period
('dev', 'hold' or None). Statistics are computed elsewhere, on 'dev' only until the holdout step.
"""
import json
import re

import numpy as np
import pandas as pd

from strategy_lab.common import OTHER_DEV_END, OTHER_HOLD_END

N = "/home/user/data/n"
H = 3600


def load():
    u = pd.read_parquet(f"{N}/universe.parquet")
    u = u[u.resolved & ~u.is_updown].copy()
    hb = pd.read_parquet(f"{N}/hourly")
    hb = hb[hb.mid.isin(u.mid)]
    return u, hb


def period(sig_t, t_res):
    sig_t, t_res = np.asarray(sig_t, float), np.asarray(t_res, float)
    return np.where(t_res < OTHER_DEV_END, "dev",
                    np.where((sig_t >= OTHER_DEV_END) & (t_res < OTHER_HOLD_END), "hold", None))


def finish(tr, u, strategy, variant):
    """tr has mid, t (signal bar start), side ('yes'/'no'), ask_vw, bid_vw of the signal bar."""
    if not len(tr):
        return pd.DataFrame()
    tr = tr.merge(u[["mid", "event_id", "pay_yes", "t_res", "is_geo"]], on="mid")
    raw = np.where(tr.side == "yes", tr.last_ask, 1 - tr.last_bid)
    tr = tr[~pd.isna(raw)].copy()
    raw = raw[~pd.isna(raw)].astype(float)
    tr["px"] = np.clip(raw + 0.01, 0.001, 0.999)
    tr["fee_rate"] = np.where(tr.is_geo, 0.0, 0.05)
    tr["payout"] = np.where(tr.side == "yes", tr.pay_yes, 1 - tr.pay_yes)
    tr["cost"] = tr.px + tr.fee_rate * tr.px * (1 - tr.px)
    tr["ret"] = tr.payout / tr.cost - 1
    tr["period"] = period(tr.t + H, tr.t_res)
    tr["strategy"], tr["variant"] = strategy, variant
    tr["cluster"] = tr.event_id.astype(str)
    return tr[tr.period.notna()]


def first_per_market(df):
    return df.sort_values("t").groupby("mid", as_index=False).head(1)


def prior_vwap(b, window):
    """Volume-weighted price over the window strictly before each bar (per market)."""
    b = b.sort_values(["mid", "t"]).copy()
    b["dt"] = pd.to_datetime(b.t, unit="s")
    b["pv"] = b.vwap * b.usd
    out = []
    for mid, g in b.groupby("mid", sort=False):
        gi = g.set_index("dt")
        pv = gi.pv.rolling(window, closed="left").sum()
        v = gi.usd.rolling(window, closed="left").sum()
        out.append(pd.Series((pv / v).values, index=g.index))
    b["prior"] = pd.concat(out)
    return b


def n1_shock(u, hb, sports=False, bars=None, window="6h", tag="N1"):
    keep = u[u.is_sports].mid if sports else u[~u.is_sports].mid
    b = (bars if bars is not None else hb)
    b = b[b.mid.isin(keep) & (b.usd >= 5000)]
    # prior needs all bars (not only big ones): recompute on the full set of that market's bars
    full = (bars if bars is not None else hb)
    full = full[full.mid.isin(b.mid.unique())]
    full = prior_vwap(full, window)
    full = full[(full.usd >= 5000) & full.prior.notna()]
    out = []
    for theta in (0.15, 0.25):
        s = full[(full.vwap - full.prior).abs() >= theta].copy()
        s = first_per_market(s)
        up = s.vwap > s.prior
        for mode in ("fade", "ride"):
            tr = s[["mid", "t", "last_ask", "last_bid"]].copy()
            tr["side"] = np.where(up == (mode == "ride"), "yes", "no")
            out.append(finish(tr, u, tag, f"theta={theta} {mode}"))
    return pd.concat(out, ignore_index=True)


# ---------- N3: nested deadlines and threshold ladders ----------
NUM = re.compile(r"([0-9][0-9,]*\.?[0-9]*)\s*([kKmMbB]?)")


def parse_threshold(title):
    if not isinstance(title, str):
        return None
    m = NUM.search(title.replace("$", ""))
    if not m:
        return None
    v = float(m.group(1).replace(",", ""))
    mult = {"k": 1e3, "m": 1e6, "b": 1e9}.get(m.group(2).lower(), 1)
    return v * mult


MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"


DATE_T = re.compile(rf"^({MONTHS})\s+(\d{{1,2}})(?:,?\s*(20\d\d))?$", re.I)
DOWN = re.compile(r"\b(?:dip|dips|below|under|less than|lower than|fall|falls)\b|\(low\)", re.I)
UP = re.compile(r"\b(?:above|over|greater than|more than|exceed|exceeds|at least|or more|or higher)\b|\(high\)", re.I)
EXCL = re.compile(r"\b(?:between|bps|range|exactly)\b", re.I)


def title_date(title, t_end):
    m = DATE_T.match(title.strip()) if isinstance(title, str) else None
    if not m:
        return None
    ref = pd.Timestamp(t_end, unit="s") if t_end == t_end else pd.Timestamp("2026-01-01")
    year = int(m.group(3)) if m.group(3) else ref.year
    try:
        d = pd.Timestamp(f"{year}-{m.group(1)}-{m.group(2)}")
    except Exception:
        return None
    if not m.group(3):
        if d > ref + pd.Timedelta(days=180):
            d = d - pd.DateOffset(years=1)
        elif d < ref - pd.Timedelta(days=180):
            d = d + pd.DateOffset(years=1)
    return d


def ladders(u):
    """Pairs (sub, sup) within an event where sub implies sup, so P(sub) <= P(sup).
    Date ladders: "... by <date>?" with the date as the outcome title. Threshold ladders: the same question with only
    the number changed and an explicit direction (above/over/at least or below/dip/under, or an arrow in the title);
    "reach"/"hit" questions without a direction are skipped (they can be dip markets)."""
    pairs = []
    cand = u[~u.neg_risk & ~u.is_sports]
    for ev, g in cand.groupby("event_id"):
        if len(g) < 2:
            continue
        # date ladders
        d = g.apply(lambda r: title_date(r.group_item_title, r.t_end), axis=1)
        ok = d.notna() & g.apply(lambda r: isinstance(r.group_item_title, str) and bool(re.search(
            r"\b(by|before)\s+" + re.escape(r.group_item_title.strip()), r.question, re.I)), axis=1)
        dl = g[ok].assign(d=d[ok]).sort_values("d")
        if len(dl) >= 2:
            tmpl = dl.apply(lambda r: r.question.replace(r.group_item_title.strip(), "#"), axis=1)
            for _, p2 in dl.groupby(tmpl):
                mids = p2.sort_values("d").mid.values
                for a, b in zip(mids[:-1], mids[1:]):
                    pairs.append((ev, a, b, "date"))
        # threshold ladders
        th = g.group_item_title.map(parse_threshold)
        ok = th.notna() & ~g.group_item_title.str.lower().str.contains(MONTHS, na=False) & \
            ~g.question.str.contains(EXCL)
        if ok.sum() < 2:
            continue
        gg = g[ok].assign(th=th[ok])
        is_down = gg.group_item_title.str.contains("↓", na=False) | gg.question.str.contains(DOWN)
        is_up = gg.group_item_title.str.contains("↑", na=False) | gg.question.str.contains(UP)
        for direction, part in (("up", gg[is_up & ~is_down]), ("down", gg[is_down & ~is_up])):
            if len(part) < 2:
                continue
            tmpl = part.question.str.replace(r"[0-9][0-9,\.]*\s*[kKmMbB]?", "#", regex=True)
            for _, p2 in part.groupby(tmpl):
                if len(p2) < 2:
                    continue
                mids = p2.sort_values("th").mid.values
                for a, b in zip(mids[:-1], mids[1:]):
                    sub, sup = (b, a) if direction == "up" else (a, b)
                    pairs.append((ev, sub, sup, "threshold"))
    return pd.DataFrame(pairs, columns=["event_id", "sub", "sup", "kind"])


def n3(u, hb):
    pr = ladders(u)
    out = []
    hb2 = hb[["mid", "t", "vwap", "last_ask", "last_bid"]]
    j = pr.merge(hb2.rename(columns={"mid": "sub", "vwap": "v_sub", "last_ask": "a_sub", "last_bid": "b_sub"}), on="sub") \
          .merge(hb2.rename(columns={"mid": "sup", "vwap": "v_sup", "last_ask": "a_sup", "last_bid": "b_sup"}), on=["sup", "t"])
    meta = u.set_index("mid")
    for m in (0.02, 0.05):
        s = j[(j.v_sub - j.v_sup) > m].sort_values("t").groupby(["sub", "sup"], as_index=False).head(1)
        s = s[s.a_sup.notna() & s.b_sub.notna()].copy()
        px_sup = np.clip(s.a_sup + 0.01, 0.001, 0.999)
        px_subno = np.clip(1 - s.b_sub + 0.01, 0.001, 0.999)
        geo = meta.loc[s["sup"].values, "is_geo"].values
        fr = np.where(geo, 0.0, 0.05)
        s["cost"] = px_sup + fr * px_sup * (1 - px_sup) + px_subno + fr * px_subno * (1 - px_subno)
        pay_sup = meta.loc[s["sup"].values, "pay_yes"].values
        pay_sub = meta.loc[s["sub"].values, "pay_yes"].values
        s["payout"] = pay_sup + (1 - pay_sub)
        s["ret"] = s.payout / s.cost - 1
        t_res = np.maximum(meta.loc[s["sup"].values, "t_res"].values, meta.loc[s["sub"].values, "t_res"].values)
        s["t_res"] = t_res
        s["period"] = period(s.t + H, t_res)
        s["strategy"], s["variant"] = "N3", f"m={m}"
        s["cluster"] = s.event_id.astype(str)
        s["mid"] = s["sup"]
        out.append(s[s.period.notna()])
    return pd.concat(out, ignore_index=True), pr


def n5(u, hb):
    b = hb.merge(u[["mid", "t_end", "t_res"]], on="mid")
    out = []
    for d_h in (1, 6):
        s = b[(b.t >= b.t_end + d_h * H) & (b.t + H <= b.t_res)]
        fav_yes = s.vwap.between(0.90, 0.99)
        fav_no = (1 - s.vwap).between(0.90, 0.99)
        s = s[fav_yes | fav_no].copy()
        s["fav_side"] = np.where(s.vwap >= 0.5, "yes", "no")
        s = first_per_market(s)
        for mode in ("ride", "fade"):
            tr = s[["mid", "t", "last_ask", "last_bid"]].copy()
            tr["side"] = np.where(mode == "ride", s.fav_side, np.where(s.fav_side == "yes", "no", "yes"))
            out.append(finish(tr, u, "N5", f"delta={d_h}h {mode}"))
    return pd.concat(out, ignore_index=True)


def n6(u, hb):
    first = hb.groupby("mid").t.min().rename("t_first")
    b = hb.join(first, on="mid")
    s = b[(b.t < b.t_first + 24 * H) & ((b.vwap <= 0.15) | (b.vwap >= 0.85))].copy()
    s = first_per_market(s)
    cheap_yes = s.vwap <= 0.15
    out = []
    for mode in ("fade", "ride"):
        tr = s[["mid", "t", "last_ask", "last_bid"]].copy()
        tr["side"] = np.where(cheap_yes == (mode == "fade"), "yes", "no")
        out.append(finish(tr, u, "N6", mode))
    return pd.concat(out, ignore_index=True)


def n7(u, hb):
    b = hb.copy()
    b["day"] = b.t // 86400
    b["dow"] = pd.to_datetime(b.day * 86400, unit="s").dt.dayofweek  # Mon=0 .. Sun=6
    last = b.sort_values("t").groupby(["mid", "day"]).tail(1)
    vol = b.groupby(["mid", "day"]).usd.sum().rename("dvol").reset_index()
    last = last.merge(vol, on=["mid", "day"])
    fri = last[last.dow == 4][["mid", "day", "last_px", "dvol"]].rename(columns={"last_px": "fri_px"})
    sun = last[last.dow == 6][["mid", "day", "last_px", "t", "last_ask", "last_bid"]].rename(columns={"last_px": "sun_px"})
    sun["fday"] = sun.day - 2
    j = sun.merge(fri.rename(columns={"day": "fday"}), on=["mid", "fday"])
    # weekday volume Mon..Fri of that week
    wk = vol.copy()
    wk["dow"] = pd.to_datetime(wk.day * 86400, unit="s").dt.dayofweek
    wk = wk[wk.dow <= 4]
    wk["fday"] = wk.day + (4 - wk.dow)
    wkv = wk.groupby(["mid", "fday"]).dvol.sum().rename("wkvol").reset_index()
    j = j.merge(wkv, on=["mid", "fday"])
    j = j[(j.wkvol / 5 >= 10000) & ((j.sun_px - j.fri_px).abs() >= 0.10)]
    j = first_per_market(j)
    up = j.sun_px > j.fri_px
    out = []
    for mode in ("fade", "ride"):
        tr = j[["mid", "t", "last_ask", "last_bid"]].copy()
        tr["side"] = np.where(up == (mode == "ride"), "yes", "no")
        out.append(finish(tr, u, "N7", mode))
    return pd.concat(out, ignore_index=True)


def n8(u, hb):
    mm = u[u.is_mention][["mid", "t_end"]]
    b = hb.merge(mm, on="mid")
    s = b[(b.t + H <= b.t_end - 24 * H) & (b.t + H >= b.t_end - 30 * H)]
    s = s.sort_values("t").groupby("mid").tail(1)
    s = s[s.vwap.between(0.15, 0.85)]
    out = []
    for side in ("no", "yes"):
        tr = s[["mid", "t", "last_ask", "last_bid"]].copy()
        tr["side"] = side
        out.append(finish(tr, u, "N8", f"buy {side}"))
    return pd.concat(out, ignore_index=True)


def n9(u, hb):
    b = hb.copy()
    b["net"] = b.usd_tbuy - b.usd_tsell
    out = []
    for th in (20000, 100000):
        s = first_per_market(b[b.net.abs() >= th])
        up = s.net > 0
        for mode in ("ride", "fade"):
            tr = s[["mid", "t", "last_ask", "last_bid"]].copy()
            tr["side"] = np.where(up == (mode == "ride"), "yes", "no")
            out.append(finish(tr, u, "N9", f"flow>={th // 1000}k {mode}"))
    return pd.concat(out, ignore_index=True)


def n4(u):
    """Multi-outcome sums in negRisk events: every outcome traded in the same hour."""
    em = pd.read_parquet(f"{N}/event_markets.parquet")
    em = em[em.mid.notna()].copy()
    em["mid"] = em.mid.astype("int64")
    op = em.outcome_prices.map(lambda s: json.loads(s) if isinstance(s, str) and s.startswith("[") else None)
    em["pay_yes"] = op.map(lambda v: float(v[0]) if v and len(v) == 2 else np.nan)
    em["t_res"] = pd.to_datetime(em.closed_time, errors="coerce", utc=True, format="mixed").map(
        lambda x: x.timestamp() if pd.notna(x) else np.nan)
    ev = em.groupby("event_id").agg(n_out=("mid", "size"), pay_sum=("pay_yes", "sum"), all_closed=("closed", "all"),
                                     t_res=("t_res", "max"))
    ev = ev[ev.all_closed & np.isclose(ev.pay_sum, 1.0) & (ev.n_out >= 2)]
    em = em[em.event_id.isin(ev.index)]
    bars = pd.read_parquet(f"{N}/ev_hourly")
    bars = bars.merge(em[["mid", "event_id"]], on="mid")
    cnt = bars.groupby(["event_id", "t"]).mid.transform("size")
    bars = bars[cnt.values == bars.event_id.map(ev.n_out).values]
    geo = set(u[u.is_geo].event_id.astype(str))
    out = []
    g = bars.groupby(["event_id", "t"]).agg(n=("mid", "size"), s_ask=("last_ask", lambda x: x.sum(min_count=len(x))),
                                             s_bid=("last_bid", lambda x: x.sum(min_count=len(x))),
                                             fee_yes=("last_ask", lambda x: (0.05 * (x + .01) * (1 - x - .01)).sum()),
                                             fee_no=("last_bid", lambda x: (0.05 * (x - .01) * (1 - x + .01)).sum())).reset_index()
    g["fr"] = np.where(g.event_id.astype(str).isin(geo), 0.0, 1.0)
    g["t_res"] = g.event_id.map(ev.t_res)
    for m in (0.02, 0.05):
        # buy every YES at its last ask + 1c
        a = g[g.s_ask.notna()].copy()
        a["cost"] = a.s_ask + 0.01 * a.n + a.fr * a.fee_yes
        a = a[a.s_ask < 1 - m].sort_values("t").groupby("event_id", as_index=False).head(1)
        a["payout"] = 1.0
        # buy every NO at 1 - last bid + 1c
        b = g[g.s_bid.notna()].copy()
        b["cost"] = (b.n - b.s_bid) + 0.01 * b.n + b.fr * b.fee_no
        b = b[b.s_bid > 1 + m].sort_values("t").groupby("event_id", as_index=False).head(1)
        b["payout"] = b.n - 1.0
        for side, d in (("under: buy all YES", a), ("over: buy all NO", b)):
            d = d.copy()
            d["ret"] = d.payout / d.cost - 1
            d["period"] = period(d.t + H, d.t_res)
            d["strategy"], d["variant"] = "N4", f"m={m} {side}"
            d["cluster"] = d.event_id.astype(str)
            d["px"] = d.cost
            out.append(d[d.period.notna()])
    return pd.concat(out, ignore_index=True)
