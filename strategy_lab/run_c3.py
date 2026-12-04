"""C3: trade where the fair-value model (Binance proxy) disagrees with the market by more than m."""
import numpy as np, pandas as pd
from strategy_lab.crypto_model import Px, p_up
from strategy_lab.common import ret_per_dollar, tick_slip, bet_test, fee_rate_crypto, RESULTS

def run(periods=(("spot_dev", "spot"), ("twap_dev", "twap")), assets=("btc", "eth"), fit_file="/home/user/data/c3_fit.csv"):
    fit = pd.read_csv(fit_file).set_index(["regime", "asset", "tf", "tau"]).k_fit
    PX = {a: Px(a.upper() + "USDT") for a in assets}
    rows, trades = [], []
    for per, reg in periods:
        st = pd.read_parquet(f"/home/user/data/states_{per}.parquet")
        st = st[st.asset.isin(assets) & st.tau.isin([10, 30, 60, 120])]
        for (a, tf, tau), g in st.groupby(["asset", "tf", "tau"]):
            g = g.copy()
            g["pm"] = p_up(PX[a], g.t0.values, g.t_end.values, tau, reg, k=fit[(reg, a, tf, tau)])
            g["fee_rate"] = fee_rate_crypto(a, tf)
            g["buy_up_px"] = g.ask_up + tick_slip(g.ask_up)
            g["buy_dn_px"] = g.ask_dn + tick_slip(g.ask_dn)
            trades.append(g)
    allg = pd.concat(trades)
    for m in (0.03, 0.08):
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
        t["regime"] = np.where(t.period.str.startswith("spot"), "spot", "twap")
        for (reg, tf, tau), g in t.groupby(["regime", "tf", "tau"]):
            s = bet_test(g.ret.values, g.cost.values, g.t_end.values)
            rows.append(dict(strategy="C3", regime=reg, tf=tf, tau=tau, band=f"m={m}", n=s["n"], hit=g.win.mean(),
                             avg_px=g.px.mean(), model_edge=np.where(g.side_up, g.pm - g.px, 1 - g.pm - g.px).mean(),
                             mean_ret=s["mean"], z=s["z"], p=s["p"]))
    return pd.DataFrame(rows)

if __name__ == "__main__":
    pd.set_option("display.width", 250)
    res = run()
    res.to_csv("/home/user/data/c3_dev.csv", index=False)
    res.to_csv(f"{RESULTS}/c3_dev.csv", index=False)
    print(res.round(4).to_string())
