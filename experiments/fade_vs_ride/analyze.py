"""Calibration of Polymarket favourites, and the two mirror strategies on top of it.

  RIDE the extremes: when one side trades at or above T, buy that side and hold to resolution.
  FADE the extremes: same trigger, buy the other side.

Every number is computed on the panel from build_panel.py (the top-N markets by trailing 7-day volume each day).
Confidence intervals are a Poisson bootstrap over EVENTS (markets of one event move together: the candidates of one
election, the lines of one game), so a 20-candidate race counts as one draw, not twenty.

    python -m experiments.fade_vs_ride.analyze --panel panel.parquet --out results.json
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

EDGES = [0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99]
LABELS = ["50–60", "60–70", "70–80", "80–90", "90–95", "95–99"]
THRESHOLDS = [0.70, 0.80, 0.90, 0.95]
P_CAP = 0.99
RULES = {
    "first": "First day at or above the line",
    "daily": "Every day above the line (each market counted once)",
    "end0": "Last close before the scheduled end",
    "end7": "A week before the scheduled end",
    "end30": "A month before the scheduled end",
    "window": "First day above the line with 1 week to 3 months left",
}
# Time left to the SCHEDULED end (known when you trade; the actual close is not: a "by December" market that
# resolves Yes in June closes early, and only because it lost for its favourite). Past-due markets go in the first.
HORIZONS = [(-1e9, 1, "< 1 day"), (1, 7, "1–7 days"), (7, 30, "1–4 weeks"), (30, 90, "1–3 months"),
            (90, 1e9, "> 3 months")]
TIME_GROUPS = [(-1e9, 7, "Under a week"), (7, 90, "1 week to 3 months"), (90, 1e9, "Over 3 months")]
WINDOW = (7, 90)         # the "window" entry rule: only enter with this many days left to the scheduled end
DATA_START = "2022-11-21"
MIN_DAY_USD = 100        # fill-based prices (robustness only) need this much traded that day
MIN_EVENTS = 30          # fewer independent events than this in a cell: too few to conclude
B = 1000                 # bootstrap draws
RNG = np.random.default_rng(20261204)


# ----------------------------------------------------------------------------------------------- costs
def half_spread(p_fav: np.ndarray, scale: float) -> np.ndarray:
    """Half the bid-ask spread a taker pays, by the favourite's price. Measured 2026-12-04 on the 300 busiest open
    markets: median spread 1c between 50c and 95c, 0.1c above 95c (finer tick); means 1.1-2.0c and 0.4c."""
    return scale * np.where(p_fav < 0.95, 0.005, 0.0015)


def trade_returns(p_fav, fav_payout, fee_rate, side: str, spread_scale: float, fees: bool):
    """Return per $1 staked, and the edge in cents per share, for buying the favourite (ride) or the other side."""
    h = half_spread(p_fav, spread_scale)
    if side == "ride":
        q = np.minimum(p_fav + h, 0.9999)
        payoff = fav_payout
    else:
        q = np.minimum(1 - p_fav + h, 0.9999)
        payoff = 1 - fav_payout
    fee = fee_rate * q * (1 - q) if fees else 0.0
    cost = q + fee
    return payoff / cost - 1, (payoff - cost) * 100, q


COSTS = {"base": (1.0, True), "zero": (0.0, False), "stressed": (2.0, True)}


# ----------------------------------------------------------------------------------------------- bootstrap
def _poisson(n_events: int, b: int = B) -> np.ndarray:
    return RNG.poisson(1.0, size=(b, n_events)).astype(np.float32)


def ratio_ci(num_e: np.ndarray, den_e: np.ndarray, sub_e: np.ndarray | None = None, b: int = B):
    """CI of sum(num)/sum(den) (minus sum(sub)/sum(den)) under a Poisson bootstrap over events."""
    if len(den_e) == 0:
        return np.nan, np.nan
    out = []
    for start in range(0, b, 250):
        k = _poisson(len(den_e), min(250, b - start))
        d = k @ den_e
        r = (k @ num_e) / np.where(d > 0, d, np.nan)
        if sub_e is not None:
            r = r - (k @ sub_e) / np.where(d > 0, d, np.nan)
        out.append(r)
    r = np.concatenate(out)
    r = r[np.isfinite(r)]
    return (float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))) if len(r) else (np.nan, np.nan)


# ----------------------------------------------------------------------------------------------- sample
def sample(panel: pd.DataFrame, data_end: str, top: int = 100, price: str = "p_clob") -> pd.DataFrame:
    """The observations: market-days in the top-`top` universe, priced by `price` (p_clob = the CLOB's charted price
    at the end of the day; close = the day's last fill; vwap = the day's USD-weighted fill)."""
    df = panel[panel["liq_rank"] <= top].copy()
    df["p_yes"] = df[price].clip(0, 1)
    df["fav_yes"] = df["p_yes"] >= 0.5
    df["p_fav"] = df["p_yes"].where(df["fav_yes"], 1 - df["p_yes"])
    df["fav_payout"] = df["payout_yes"].where(df["fav_yes"], 1 - df["payout_yes"])
    sched = df["end_date"].fillna(df["closed_time"])
    end = pd.Timestamp(data_end, tz="UTC") + pd.Timedelta(days=1)
    keep = (df["payout_yes"].notna() & df["p_yes"].notna() & (sched < end) & (sched >= pd.Timestamp(DATA_START, tz="UTC"))
            & (df["p_yes"] > 0) & (df["p_yes"] < 1) & (df["days_to_close"] > 0))
    if price in ("close", "vwap"):
        keep &= df["usd"] >= MIN_DAY_USD     # a day with a few dollars of fills can print any price
    df = df[keep].copy()
    df["bucket"] = pd.cut(df["p_fav"], EDGES, labels=LABELS, right=False, include_lowest=True)
    df.loc[df["p_fav"] == P_CAP, "bucket"] = LABELS[-1]
    df["year"] = pd.to_datetime(df["day"]).dt.year
    df["time_left"] = df["days_to_end"].fillna(df["days_to_close"])
    df["horizon"] = horizon(df["time_left"], HORIZONS)
    return df


def horizon(days: pd.Series, groups) -> pd.Series:
    h = pd.Series(pd.NA, index=days.index, dtype="object")
    for lo, hi, lab in groups:
        h[(days >= lo) & (days < hi)] = lab
    return h


# ----------------------------------------------------------------------------------------------- calibration
def calibration(df: pd.DataFrame, by: str | None = None, per_event: bool = False) -> list[dict]:
    """Per bucket (and group): how often the favourite won vs the price paid, each market counted once per bucket
    (per_event: each event counted once per bucket, its markets sharing that weight)."""
    d = df[df["bucket"].notna()].copy()
    keys = ["bucket"] + ([by] if by else [])
    d["w"] = 1.0 / d.groupby(keys + ["market_id"], observed=True)["market_id"].transform("size")
    if per_event:
        d["w"] = d["w"] / d.groupby(keys + ["event_id"], observed=True)["market_id"].transform("nunique")
    d["wr"] = d["w"] * d["fav_payout"]
    d["wp"] = d["w"] * d["p_fav"]
    pf = d["p_fav"].to_numpy()
    d["wc"] = d["w"] * (half_spread(pf, 1.0) + d["fee_rate"].to_numpy() * pf * (1 - pf))
    rows = []
    for key, g in d.groupby(keys, observed=True):
        key = key if isinstance(key, tuple) else (key,)
        ev = g.groupby("event_id")[["w", "wr", "wp", "wc"]].sum()
        W = ev["w"].sum()
        realized, implied = ev["wr"].sum() / W, ev["wp"].sum() / W
        lo, hi = ratio_ci(ev["wr"].to_numpy(np.float32), ev["w"].to_numpy(np.float32), ev["wp"].to_numpy(np.float32))
        n_ev = int(len(ev))
        row = {"bucket": key[0], "n_markets": int(g["market_id"].nunique()), "n_events": n_ev,
               "n_days": int(len(g)), "implied": round(implied, 4), "realized": round(realized, 4),
               "diff": round(realized - implied, 4), "lo": round(lo, 4), "hi": round(hi, 4),
               "cost": round(ev["wc"].sum() / W, 4),
               "enough": n_ev >= MIN_EVENTS,
               # every favourite won (or every one lost): the bootstrap has nothing to resample, the interval is void
               "all_same": bool(g["fav_payout"].min() == g["fav_payout"].max())}
        if by:
            row[by] = key[1] if not isinstance(key[1], (np.integer,)) else int(key[1])
        rows.append(row)
    return rows


# ----------------------------------------------------------------------------------------------- strategies
def entries(df: pd.DataFrame, T: float, rule: str) -> pd.DataFrame:
    """The trades a rule takes at threshold T: one per market (the daily rule weights a market's days equally)."""
    q = df[(df["p_fav"] >= T) & (df["p_fav"] <= P_CAP)]
    if rule == "first":
        t = q.sort_values(["market_id", "day"]).groupby("market_id", sort=False).head(1).copy()
        t["w"] = 1.0
    elif rule == "daily":
        t = q.copy()
        t["w"] = 1.0 / t.groupby("market_id")["market_id"].transform("size")
    elif rule == "window":
        q = q[(q["time_left"] >= WINDOW[0]) & (q["time_left"] < WINDOW[1])]
        t = q.sort_values(["market_id", "day"]).groupby("market_id", sort=False).head(1).copy()
        t["w"] = 1.0
    elif rule.startswith("end"):
        D = int(rule[3:])
        t = q[(q["days_to_end"] >= D) & (q["days_to_end"] < D + 1)]
        t = t.sort_values(["market_id", "day"]).groupby("market_id", sort=False).tail(1).copy()
        t["w"] = 1.0
    else:
        raise ValueError(rule)
    return t


def run(t: pd.DataFrame, side: str, cost: str) -> pd.DataFrame:
    scale, fees = COSTS[cost]
    ret, edge, q = trade_returns(t["p_fav"].to_numpy(), t["fav_payout"].to_numpy(), t["fee_rate"].to_numpy(),
                                 side, scale, fees)
    t = t.assign(ret=ret, edge=edge, paid=q, held=t["days_to_close"].clip(lower=0),
                 win=(t["fav_payout"] if side == "ride" else 1 - t["fav_payout"]).to_numpy())
    # one row per market: the daily rule averages its days
    g = t.sort_values("day").assign(wret=t["w"] * t["ret"], wedge=t["w"] * t["edge"], wwin=t["w"] * t["win"],
                                    wpaid=t["w"] * t["paid"], wp=t["w"] * t["p_fav"], wheld=t["w"] * t["held"])
    m = g.groupby("market_id").agg(event_id=("event_id", "first"), area=("area", "first"), mtype=("mtype", "first"),
                                   closed_time=("closed_time", "first"), day=("day", "min"), w=("w", "sum"),
                                   time_left=("time_left", "first"), ret=("wret", "sum"), edge=("wedge", "sum"),
                                   win=("wwin", "sum"), paid=("wpaid", "sum"), p_fav=("wp", "sum"),
                                   held=("wheld", "sum"))
    for c in ("ret", "edge", "win", "paid", "p_fav", "held"):
        m[c] = m[c] / m["w"]
    m["horizon"] = horizon(m["time_left"], HORIZONS)            # time left to the scheduled end at the first entry
    m["time_group"] = horizon(m["time_left"], TIME_GROUPS)
    m["year"] = pd.to_datetime(m["day"]).dt.year
    return m.reset_index()


def summarize(m: pd.DataFrame) -> dict:
    if m.empty:
        return {"n": 0, "n_events": 0}
    ev = m.groupby("event_id").agg(r=("ret", "sum"), n=("ret", "size"))
    lo, hi = ratio_ci(ev["r"].to_numpy(np.float32), ev["n"].to_numpy(np.float32))
    s = m.sort_values("closed_time")
    cum = s["ret"].cumsum().to_numpy()
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    held = m["held"].to_numpy() if "held" in m else np.full(len(m), np.nan)
    days = float(np.nansum(np.maximum(held, 1.0)))                # capital-days, a day at least per bet
    return {"n": int(len(m)), "n_events": int(len(ev)), "hit": round(float(m["win"].mean()), 4),
            "avg_price": round(float(m["paid"].mean()), 4), "roi": round(float(m["ret"].mean()), 4),
            "lo": round(lo, 4), "hi": round(hi, 4), "pnl": round(float(cum[-1]), 2),
            "maxdd": round(float((peak - cum).max()), 2), "edge_c": round(float(m["edge"].mean()), 3),
            "days_held": round(float(np.nanmedian(held)), 1) if np.isfinite(held).any() else None,
            # profit per dollar-year with the money tied up from the entry to the close (simple, not compounded)
            "roi_yr": round(float(m["ret"].sum()) / days * 365, 4) if days > 0 else None,
            "enough": int(len(ev)) >= MIN_EVENTS,
            "all_same": bool(m["win"].min() == m["win"].max())}


def curve(m: pd.DataFrame, points: int = 90) -> dict:
    """Cumulative profit with $1 on every bet, in order of resolution: {t0, d (days after t0), y}."""
    if m.empty:
        return {"t0": None, "d": [], "y": []}
    s = m.sort_values("closed_time")
    t = s["closed_time"].dt.tz_convert(None).dt.normalize()
    cum = s["ret"].cumsum().to_numpy()
    idx = np.unique(np.linspace(0, len(s) - 1, min(points, len(s))).astype(int))
    t0 = t.iloc[0]
    return {"t0": t0.strftime("%Y-%m-%d"), "d": [int((t.iloc[i] - t0).days) for i in idx],
            "y": [round(float(cum[i]), 1) for i in idx]}


# ----------------------------------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data-end", default="2026-10-04")
    a = ap.parse_args()
    panel = pd.read_parquet(a.panel)
    df = sample(panel, a.data_end)
    print(f"sample: {len(df)} market-days, {df['market_id'].nunique()} markets, {df['event_id'].nunique()} events")

    res: dict = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    res["sample"] = {
        "market_days": int(len(df)), "markets": int(df["market_id"].nunique()), "events": int(df["event_id"].nunique()),
        "first_day": str(df["day"].min()), "last_day": str(df["day"].max()),
        "voided_markets": int(df.loc[~df["payout_yes"].isin([0.0, 1.0]), "market_id"].nunique()),
        "archived_markets": int(df.loc[df["archived"], "market_id"].nunique()),
        "areas": df.groupby("area")["market_id"].nunique().sort_values(ascending=False).to_dict(),
        "types": df.groupby("mtype")["market_id"].nunique().sort_values(ascending=False).to_dict(),
        "years": {int(k): int(v) for k, v in df.groupby("year")["market_id"].nunique().items()},
    }
    print("calibration ...", flush=True)
    res["calibration"] = {"overall": calibration(df)}
    for by in ("area", "mtype", "horizon", "year"):
        res["calibration"][by] = calibration(df[df[by].notna()], by)

    print("strategies ...", flush=True)
    strat, curves, by_area, by_type, by_year, by_time, by_time_year = [], {}, [], [], [], [], []
    for T in THRESHOLDS:
        for rule in RULES:
            t = entries(df, T, rule)
            for side in ("ride", "fade"):
                for cost in COSTS:
                    m = run(t, side, cost)
                    s = summarize(m)
                    strat.append({"T": T, "rule": rule, "side": side, "cost": cost, **s})
                    curves[f"{side}|{T:.2f}|{rule}|{cost}"] = curve(m)
                    if cost == "base":
                        if rule in ("first", "window"):
                            for col, sink in (("area", by_area), ("mtype", by_type), ("horizon", by_time)):
                                for k, g in m.groupby(col):
                                    sink.append({"T": T, "rule": rule, "side": side, col: k, **summarize(g)})
                            for k, g in m.groupby("year"):
                                by_year.append({"T": T, "rule": rule, "side": side, "year": int(k), **summarize(g)})
                            if rule == "first":
                                for (tg, y), g in m.groupby(["time_group", "year"]):
                                    by_time_year.append({"T": T, "side": side, "time_group": tg, "year": int(y),
                                                         **summarize(g)})
                                for tg, g in m.groupby("time_group"):
                                    by_time_year.append({"T": T, "side": side, "time_group": tg, "year": "All",
                                                         **summarize(g)})
        print(f"  T={T}", flush=True)
    res["strategies"], res["curves"] = strat, curves
    res["by_area"], res["by_type"], res["by_year"] = by_area, by_type, by_year
    res["by_time"], res["by_time_year"] = by_time, by_time_year

    print("robustness ...", flush=True)
    rob = []
    variants = [("Base: top 100, CLOB price at day end", dict(top=100, price="p_clob")),
                ("Top 50 only", dict(top=50, price="p_clob")),
                ("Top 300", dict(top=300, price="p_clob")),
                ("Last fill of the day instead of the CLOB price", dict(top=100, price="close")),
                ("Day's average fill (VWAP) instead: biased, see the note", dict(top=100, price="vwap", warn=True))]
    variants.append(("Each event counted once, not each market", dict(top=100, price="p_clob", per_event=True)))
    for name, kw in variants:
        per_event = kw.pop("per_event", False)
        warn = kw.pop("warn", False)
        if kw["top"] > int(panel["liq_rank"].max()) or panel[kw["price"]].isna().all():
            continue
        d2 = sample(panel, a.data_end, **kw)
        cal = {r["bucket"]: r for r in calibration(d2, per_event=per_event)}
        row = {"variant": name, "markets": int(d2["market_id"].nunique()), "warn": warn,
               "diff": {b: cal[b]["diff"] for b in cal}, "lo": {b: cal[b]["lo"] for b in cal},
               "hi": {b: cal[b]["hi"] for b in cal}}
        for T, rule in [(T, "first") for T in THRESHOLDS] + [(0.9, "window"), (0.95, "window")]:
            for side in ("ride", "fade"):
                m2 = run(entries(d2, T, rule), side, "base")
                if per_event:   # each event's markets share one bet
                    m2 = m2.groupby("event_id", as_index=False).agg(ret=("ret", "mean"), win=("win", "mean"),
                                                                    paid=("paid", "mean"), edge=("edge", "mean"),
                                                                    closed_time=("closed_time", "max"))
                s = summarize(m2)
                row[f"{side}{int(T * 100)}{'w' if rule == 'window' else ''}"] = {
                    k: s.get(k) for k in ("n", "roi", "lo", "hi", "all_same")}
        rob.append(row)
    res["robustness"] = rob
    res["rules"], res["thresholds"], res["labels"] = RULES, THRESHOLDS, LABELS
    res["horizons"] = [h[2] for h in HORIZONS]
    res["time_groups"] = [h[2] for h in TIME_GROUPS]
    res["sample"]["horizons"] = {h: int(n) for h, n in df.groupby("horizon")["market_id"].nunique().items()}
    with open(a.out, "w") as f:
        json.dump(res, f, default=str)
    print(f"-> {a.out}")


if __name__ == "__main__":
    main()
