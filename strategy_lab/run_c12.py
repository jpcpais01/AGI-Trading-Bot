"""C1 (fade the favourite late) and C2 (ride it) on a period's states."""
import sys
import numpy as np, pandas as pd
from strategy_lab.common import ret_per_dollar, tick_slip, bet_test, fee_rate_crypto, RESULTS

BANDS = [(0.60, 0.80), (0.80, 0.90), (0.90, 0.95), (0.95, 0.99)]
TAUS = (5, 10, 30, 60)

def trades(st, side):
    st = st[st.tau.isin(TAUS) & st.up_last.notna() & (st.up_last != 0.5)].copy()
    fav_up = st.up_last > 0.5
    st["fav"] = np.where(fav_up, st.up_last, 1 - st.up_last)
    if side == "fade":
        px = np.where(fav_up, st.ask_dn, st.ask_up); win = np.where(fav_up, 1 - st.up_won, st.up_won)
    else:
        px = np.where(fav_up, st.ask_up, st.ask_dn); win = np.where(fav_up, st.up_won, 1 - st.up_won)
    st["px_raw"] = px
    st["px"] = px + tick_slip(px)
    st["win"] = win
    st["fee_rate"] = [fee_rate_crypto(a, t) for a, t in zip(st.asset, st.tf)]
    st = st[st.px_raw.notna()]
    st["ret"] = ret_per_dollar(st.px, st.win, st.fee_rate)
    pxc = np.clip(st.px, 0.001, 0.999)
    st["cost"] = pxc + st.fee_rate * pxc * (1 - pxc)
    st["band"] = pd.cut(st.fav, [b[0] for b in BANDS] + [BANDS[-1][1]], right=False, labels=[f"{a:.2f}-{b:.2f}" for a, b in BANDS])
    return st[st.band.notna()]

def table(st, regime):
    rows = []
    for side in ("fade", "ride"):
        tr = trades(st, side)
        for (tf, tau, band), g in tr.groupby(["tf", "tau", "band"], observed=True):
            s = bet_test(g.ret.values, g.cost.values, g.t_end.values)
            rows.append(dict(strategy="C1" if side == "fade" else "C2", regime=regime, tf=tf, tau=tau, band=str(band),
                             n=s["n"], clusters=s.get("clusters"), hit=g.win.mean(), avg_px=g.px.mean(), avg_fav=g.fav.mean(),
                             mean_ret=s["mean"], se=s.get("se"), z=s["z"], p=s["p"], deff=s["deff"]))
    return pd.DataFrame(rows)

if __name__ == "__main__":
    out = []
    for per, reg in [("spot_dev", "spot"), ("twap_dev", "twap")]:
        st = pd.read_parquet(f"/home/user/data/states_{per}.parquet")
        out.append(table(st, reg))
    res = pd.concat(out, ignore_index=True)
    res.to_csv("/home/user/data/c12_dev.csv", index=False)
    res.to_csv(f"{RESULTS}/c12_dev.csv", index=False)
    res = res[(res.p < 0.01) | (res.mean_ret > 0)]
    pd.set_option("display.width", 250)
    print(res.round(4).to_string())
