"""Study 2 (PREREGISTRATION.md): earlier entries under the 60-second average.

  python3 -m strategy_lab.run_study2 dev       development run, Holm across the 80 variants, survivors fixed
  python3 -m strategy_lab.run_study2 holdout   each survivor's single variant on twap_holdA, once
  python3 -m strategy_lab.run_study2 calib     the favourite's price vs how often it won (development; also run by dev)

D1 fade / D2 ride the favourite at T-tau; D3 buy the side the Binance-proxy model says is cheap by more than m.
"""
import os
import sys

import numpy as np
import pandas as pd

from strategy_lab.common import RESULTS, bet_test, bh, fee_rate_crypto, holm, ret_per_dollar, tick_slip
from strategy_lab.crypto_late import MID, connect, states
from strategy_lab.crypto_model import Px, p_up

TAUS = (90, 120, 180, 240)
BANDS = [(0.50, 0.60), (0.60, 0.75), (0.75, 0.90), (0.90, 0.99)]
MS = (0.03, 0.06)
MODEL_ASSETS = ("btc", "eth")
FAMILY = 80
KGRID = np.round(np.arange(0.5, 4.01, 0.05), 2)
DATA = "/home/user/data"


def get_states(period):
    path = f"{DATA}/states2_{period}.parquet"
    if os.path.exists(path):
        return pd.read_parquet(path)
    st = states(period, taus=TAUS, con=connect(), fills=MID, ttl=(85, 275))
    st.to_parquet(path)
    return st


def fade_ride(st, side):
    st = st[st.up_last.notna() & (st.up_last != 0.5)].copy()
    fav_up = st.up_last > 0.5
    st["fav"] = np.where(fav_up, st.up_last, 1 - st.up_last)
    if side == "fade":
        px, win = np.where(fav_up, st.ask_dn, st.ask_up), np.where(fav_up, 1 - st.up_won, st.up_won)
    else:
        px, win = np.where(fav_up, st.ask_up, st.ask_dn), np.where(fav_up, st.up_won, 1 - st.up_won)
    st["px_raw"], st["win"] = px, win
    st = st[st.px_raw.notna()].copy()
    st["px"] = st.px_raw + tick_slip(st.px_raw)
    st["fee_rate"] = [fee_rate_crypto(a, t) for a, t in zip(st.asset, st.tf)]
    st["ret"] = ret_per_dollar(st.px, st.win, st.fee_rate)
    pxc = np.clip(st.px, 0.001, 0.999)
    st["cost"] = pxc + st.fee_rate * pxc * (1 - pxc)
    st["band"] = pd.cut(st.fav, [b[0] for b in BANDS] + [BANDS[-1][1]], right=False,
                        labels=[f"{a:.2f}-{b:.2f}" for a, b in BANDS]).astype(str)
    return st[st.band.notna() & (st.band != "nan")]  # favourites at 0.99+ are in no band


def fit_k(st, px):
    """Vol multiplier per (asset, tf, tau) by log loss on development states (prices not used)."""
    rows = []
    for (a, tf, tau), g in st[st.asset.isin(MODEL_ASSETS)].groupby(["asset", "tf", "tau"]):
        y = g.up_won.values
        best = None
        for k in KGRID:
            p = np.clip(p_up(px[a], g.t0.values, g.t_end.values, tau, "twap", k=k), 1e-6, 1 - 1e-6)
            ll = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
            if best is None or ll < best[1]:
                best = (k, ll)
        rows.append(dict(asset=a, tf=tf, tau=tau, n=len(g), k_fit=best[0], ll_fit=best[1]))
    return pd.DataFrame(rows)


def model_trades(st, px, fit):
    k = fit.set_index(["asset", "tf", "tau"]).k_fit
    out = []
    for (a, tf, tau), g in st[st.asset.isin(MODEL_ASSETS)].groupby(["asset", "tf", "tau"]):
        g = g.copy()
        g["pm"] = p_up(px[a], g.t0.values, g.t_end.values, tau, "twap", k=k[(a, tf, tau)])
        g["fee_rate"] = fee_rate_crypto(a, tf)
        g["buy_up_px"] = g.ask_up + tick_slip(g.ask_up)
        g["buy_dn_px"] = g.ask_dn + tick_slip(g.ask_dn)
        out.append(g)
    allg = pd.concat(out)
    res = []
    for m in MS:
        e_up = allg.pm - allg.buy_up_px
        e_dn = (1 - allg.pm) - allg.buy_dn_px
        up = (e_up >= m) & (e_up.fillna(-1) >= e_dn.fillna(-1))
        dn = (e_dn >= m) & ~up
        t = allg[up | dn].copy()
        t["side_up"] = up[up | dn].values
        t["px"] = np.where(t.side_up, t.buy_up_px, t.buy_dn_px)
        t["win"] = np.where(t.side_up, t.up_won, 1 - t.up_won)
        t["ret"] = ret_per_dollar(t.px, t.win, t.fee_rate)
        pxc = np.clip(t.px, 0.001, 0.999)
        t["cost"] = pxc + t.fee_rate * pxc * (1 - pxc)
        t["band"] = f"m={m}"
        res.append(t)
    return pd.concat(res)


def summarize(t, strategy, keys):
    rows = []
    for key, g in t.groupby(keys):
        tf, tau, band = key
        s = bet_test(g.ret.values, g.cost.values, g.t_end.values)
        rows.append(dict(strategy=strategy, variant=f"{tf} tau={tau}s {'fav ' if strategy != 'D3' else ''}{band}",
                         tf=tf, tau=int(tau), band=band, n=s["n"], hit=g.win.mean(), avg_px=g.px.mean(),
                         mean_ret=s["mean"], z=s["z"], p=s["p"]))
    return rows


def calibration(st):
    """The favourite's last traded price, its taker price, the price paid with slippage and how often it won, by
    seconds left (all bands) and by price band (all taus): why fading and riding lose here."""
    r = fade_ride(st, "ride")
    rows = []
    for by in ("tau", "band"):
        for key, g in r.groupby(by):
            rows.append(dict(by=by, key=str(key), n=len(g), last_price=g.fav.mean(), ask=g.px_raw.mean(),
                             paid=g.px.mean(), won=g.win.mean()))
    return pd.DataFrame(rows)


def calib():
    c = calibration(get_states("twap_dev"))
    c.to_csv(f"{RESULTS}/study2_calibration.csv", index=False)
    print(c.round(4).to_string())


def all_trades(st, px, fit):
    return {"D1": fade_ride(st, "fade"), "D2": fade_ride(st, "ride"), "D3": model_trades(st, px, fit)}


def dev():
    st = get_states("twap_dev")
    print("states", len(st), "markets", st.mid.nunique())
    px = {a: Px(a.upper() + "USDT") for a in MODEL_ASSETS}
    fit = fit_k(st, px)
    fit.to_csv(f"{RESULTS}/study2_k_fit.csv", index=False)
    calibration(st).to_csv(f"{RESULTS}/study2_calibration.csv", index=False)
    rows = []
    for sid, t in all_trades(st, px, fit).items():
        rows += summarize(t, sid, ["tf", "tau", "band"])
    a = pd.DataFrame(rows)
    p = np.concatenate([a.p.fillna(1).values, np.ones(max(0, FAMILY - len(a)))])
    a["holm"] = holm(p)[:len(a)]
    a["bh_q"] = bh(p)[:len(a)]
    a["dev_survivor"] = (a.holm < 0.05) & (a.mean_ret > 0) & (a.n >= 30)
    a.to_csv(f"{RESULTS}/study2_dev.csv", index=False)
    surv = a[a.dev_survivor].sort_values("z", ascending=False).groupby("strategy").head(1)
    surv.to_csv(f"{RESULTS}/study2_survivors.csv", index=False)
    pd.set_option("display.width", 250)
    print(len(a), "variants run of", FAMILY)
    print(a.sort_values("z", ascending=False).head(15).round(4).to_string())
    print("\nsurvivors sent to the holdout:\n", surv.round(4).to_string())


def holdout():
    surv = pd.read_csv(f"{RESULTS}/study2_survivors.csv")
    if surv.empty:
        print("no development survivors: nothing to hold out")
        return
    st = get_states("twap_holdA")
    px = {a: Px(a.upper() + "USDT") for a in MODEL_ASSETS}
    fit = pd.read_csv(f"{RESULTS}/study2_k_fit.csv")
    tr = all_trades(st, px, fit)
    rows = []
    for s in surv.itertuples():
        t = tr[s.strategy]
        g = t[(t.tf == s.tf) & (t.tau == s.tau) & (t.band == s.band)]
        b = bet_test(g.ret.values, g.cost.values, g.t_end.values)
        rows.append(dict(strategy=s.strategy, variant=s.variant, n=b["n"], mean_ret=b["mean"], z=b["z"], p=b["p"],
                         hit=g.win.mean(), avg_px=g.px.mean()))
    res = pd.DataFrame(rows)
    res["holm"] = holm(res.p.values)
    res["confirmed"] = (res.holm < 0.05) & (res.mean_ret > 0)
    res.to_csv(f"{RESULTS}/study2_holdout.csv", index=False)
    print(res.round(5).to_string())


if __name__ == "__main__":
    {"dev": dev, "holdout": holdout, "calib": calib}[sys.argv[1]]()
