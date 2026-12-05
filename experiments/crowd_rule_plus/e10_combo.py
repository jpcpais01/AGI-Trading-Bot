"""E10: put the winners in one $100 account and compare with the crowd rule on the same engine (this engine's
replica of the rule, $234; e13-e16 use the official rule's own 567 bets instead).
A = V2 (crowd favourites: Deadline/Other 80-99.9c + Multi 90-99.9c in the top 100, plus the 97c+ steady layer in the
top 300, 8-30 days before the end), minus crypto reach/dip markets the volatility model disagrees with.
B = the crypto volatility model (reach/dip markets, 30-day volatility, |model - crowd| >= 10c at 21:00 UTC).
One bet per market (the first). Stakes: A 10% if the side is Yes / 5% if No (the crowd rule's); B 2% (or quarter Kelly)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt as H
HERE = Path(__file__).resolve().parent
h = H.Hist(max_rank=300)
c = pd.read_parquet(HERE / "cands300.parquet")
c["fav"] = np.where(c.p_yes >= 0.5, "YES", "NO"); c["pf"] = np.maximum(c.p_yes, 1 - c.p_yes)
cr = pd.read_parquet(HERE / "crypto_cands.parquet")
touch = cr[cr.kind.isin(["touch_up", "touch_down"])]
nonsport = c.mtype.isin(["Deadline", "Other yes/no", "Multi-outcome"])
win = (c.te >= 8) & (c.te <= 30)
V0 = (c.rk <= 100) & (c.mtype == "Deadline") & (c.pf >= .80) & (c.pf < .99) & win
V1 = (c.rk <= 100) & win & (((c.mtype.isin(["Deadline", "Other yes/no"])) & (c.pf >= .80)) | ((c.mtype == "Multi-outcome") & (c.pf >= .90))) & (c.pf < .999)
S = nonsport & win & (c.pf >= .97) & (c.pf < .999)
V2 = V1 | S
# the model's view of each (touch market, day)
mv = touch.set_index(["market_id", "day"]).p_model
c["p_model"] = pd.Series(list(zip(c.market_id, c.day))).map(mv).to_numpy()
fav_model = np.where(c.fav == "YES", c.p_model, 1 - c.p_model)
disagree = c.p_model.notna() & (fav_model < c.pf)
A_mask = V2 & ~disagree


def stake_ab(b, kind):
    if kind == "A":
        return np.where(b.side == "YES", 0.10, 0.05)
    return np.full(len(b), 0.02)


b0 = H.bets(h, c[V0], c.fav[V0]); b0["st"] = np.where(b0.side == "YES", 0.10, 0.05); b0["eng"] = "crowd rule"
bA = H.bets(h, c[A_mask], c.fav[A_mask]); bA["st"] = stake_ab(bA, "A"); bA["eng"] = "A favourites+"
bV2 = H.bets(h, c[V2], c.fav[V2]); bV2["st"] = stake_ab(bV2, "A"); bV2["eng"] = "V2"
side = pd.Series(np.where(touch.edge > 0, "YES", "NO"), index=touch.index)
mB = touch.edge.abs() >= 0.10
bB = H.bets(h, touch[mB], side[mB]); bB["st"] = 0.02; bB["eng"] = "B crypto model"
q_side = np.where(bB.side == "YES", bB.p_model, 1 - bB.p_model)
bB["kelly4"] = np.clip(0.25 * (q_side - bB.p_dec) / (1 - bB.p_dec), 0.005, 0.05)
# one account: one bet per market, the first
AB = pd.concat([bA, bB], ignore_index=True).sort_values(["fill_day", "eng"]).groupby("market_id", sort=False).head(1)
AB_k = AB.copy(); AB_k["st"] = np.where(AB_k.eng == "B crypto model", AB_k.kelly4, AB_k.st)
AB.to_parquet(HERE / "combo_bets.parquet")
W = 44
for lab, b in (("crowd rule (replica)", b0), ("V2", bV2), ("A favourites+ (V2, model filter)", bA), ("B crypto model", bB),
               ("A + B (B at 2%)", AB), ("A + B (B at quarter Kelly)", AB_k)):
    print(H.line(lab, b, h, frac="st", width=W), flush=True)


def daily_stats(a):
    e = a.equity.to_numpy(); r = np.diff(np.log(e))
    return f"daily Sharpe x sqrt(365) {r.mean() / r.std() * np.sqrt(365):.2f}" if r.std() > 0 else ""


print("\nRISK-ADJUSTED (whole period and from Aug 2025)")
curves = {}
for lab, b in (("crowd rule (replica)", b0), ("V2", bV2), ("A + B (B at 2%)", AB), ("A + B (B at quarter Kelly)", AB_k)):
    a = H.account(h, b, "st"); t = H.account(h, b[b.day >= H.SPLIT], "st", d0=H.SPLIT)
    curves[lab] = a
    print(f"  {lab:<30s} ${H.money(a)['end']} worst {100*H.money(a)['dd']:.0f}% {daily_stats(a)} | from Aug 2025 ${H.money(t)['end']} worst {100*H.money(t)['dd']:.0f}% {daily_stats(t)}")
pd.concat({k: v for k, v in curves.items()}, names=["strategy"]).to_parquet(HERE / "combo_curves.parquet")
print("\nCOSTS DOUBLED (half-spread and fee x2)")
for lab, b in (("crowd rule (replica)", b0), ("A + B (B at 2%)", AB)):
    q = b.drop(columns=["pnl", "win", "lost", "hold", "pe", "hs", "fee", "resolved", "payout"])
    s2 = H.settle(h, q, cost_mult=2.0); s2["st"] = b.st.to_numpy() if len(s2) == len(b) else np.where(s2.side == "YES", .1, .05)
    print(H.line(lab, s2, h, frac="st", width=W))
