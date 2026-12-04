"""Round 13 (PREREGISTRATION.md): follow the smart wallets.

Score every wallet on its $1,000+ fills in markets that were scheduled to end before 2025-01-01 (mark to the
resolution), then copy the smart ones' $1,000+ fills from 2025-01-01 at the usual fill times.

Usage: python -I wallets.py W     (W/wallets/big_fills.parquet from get_big_fills.py, W/wallets/hf_markets.parquet)
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "nothing_ever_happens"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest as B  # noqa: E402
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402

DAILY = "/mnt/project-files/poly-history/daily_market_v2.parquet"
TRAIN_END = 20089   # 2025-01-01: markets scheduled to end before it score the wallets; signals from it are tested
JAN24 = 19723


def payout_yes(outcome_prices: pd.Series, closed: pd.Series) -> np.ndarray:
    """1 / 0 when the market paid out. The dataset's markets.parquet often keeps a closed market's final book prices
    (['0.0005', '0.9995']) instead of 1 / 0: a closed market whose prices sit at 98c+ / 2c- paid that side."""
    op = outcome_prices.fillna("").str.findall(r"[0-9.]+")
    y = op.map(lambda v: float(v[0]) if len(v) == 2 else np.nan).to_numpy()
    n = op.map(lambda v: float(v[1]) if len(v) == 2 else np.nan).to_numpy()
    c = closed.fillna(0).to_numpy() == 1
    exact_y, exact_n = (y == 1) & (n == 0), (y == 0) & (n == 1)
    near_y, near_n = c & (y >= 0.98) & (n <= 0.02), c & (y <= 0.02) & (n >= 0.98)
    return np.where(exact_y | near_y, 1.0, np.where(exact_n | near_n, 0.0, np.nan))


def outcomes(w: Path) -> pd.DataFrame:
    m = pd.read_parquet(w / "wallets/hf_markets.parquet")
    m["payout_yes"] = payout_yes(m.outcome_prices, m.closed)
    e = pd.to_datetime(m.end_date, utc=True)
    m["end_day"] = np.floor((e - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds() / 86400)
    m["market_id"] = m.market_id.astype(str)
    return m[["market_id", "question", "event_id", "payout_yes", "end_day"]].drop_duplicates("market_id")


def load_fills(w: Path, meta: pd.DataFrame) -> pd.DataFrame:
    """The $1,000+ fills with the market's outcome; wallets as integer codes (the addresses take too much memory)."""
    f = pd.read_parquet(w / "wallets/big_fills.parquet")
    f["market_id"] = f.market_id.astype(str)
    codes, _ = pd.factorize(pd.concat([f.maker, f.taker], ignore_index=True))
    n = len(f)
    f["maker"], f["taker"] = codes[:n], codes[n:]
    return f.merge(meta[["market_id", "payout_yes", "end_day"]], on="market_id", how="left")


def wallet_rows(f: pd.DataFrame) -> pd.DataFrame:
    """One row per wallet and fill: the change in its YES shares (taker BUY = +shares for the taker)."""
    s = np.where(f.side == "BUY", f.token_amount, -f.token_amount)
    t = pd.DataFrame({"wallet": f.taker, "d": s, "role": "taker"})
    m = pd.DataFrame({"wallet": f.maker, "d": -s, "role": "maker"})
    keep = ["timestamp", "market_id", "price", "usd_amount", "payout_yes", "end_day"]
    return pd.concat([pd.concat([t, f[keep].reset_index(drop=True)], axis=1),
                      pd.concat([m, f[keep].reset_index(drop=True)], axis=1)], ignore_index=True)


def score(wr: pd.DataFrame) -> pd.DataFrame:
    tr = wr[(wr.end_day < TRAIN_END) & wr.payout_yes.notna()].copy()
    tr["pnl"] = tr.d * (tr.payout_yes - tr.price)
    per = tr.groupby(["wallet", "market_id"]).agg(pnl=("pnl", "sum"), usd=("usd_amount", "sum")).reset_index()
    g = per.groupby("wallet").agg(n=("pnl", "size"), pnl=("pnl", "sum"), usd=("usd", "sum"), mu=("pnl", "mean"),
                                  sd=("pnl", "std")).reset_index()
    g["ret"] = g.pnl / g.usd
    g["t"] = g.mu / g.sd * np.sqrt(g.n)
    return g


def daily_for(ids: list[str]) -> pd.DataFrame:
    con = duckdb.connect()
    con.register("ids", pd.DataFrame({"market_id": ids}))
    return con.execute(f"""SELECT d.market_id, d.day, d.usd, d.vwap, d.vwap_late, d.usd_late
        FROM read_parquet('{DAILY}') d JOIN ids USING (market_id)""").df()


def copy_bets(sig: pd.DataFrame, dm: pd.DataFrame, fees: dict, meta: pd.DataFrame) -> pd.DataFrame:
    """sig: market_id, timestamp, side (YES/NO), event_id. First fillable signal per market."""
    sig = sig.sort_values("timestamp").copy()
    sod = sig.timestamp % 86400
    sig["dday"] = (sig.timestamp // 86400 + (sod >= 21 * 3600)).astype(int)
    dm = dm.copy()
    late = dm[dm.usd_late.fillna(0) >= B.MIN_LATE_USD].set_index(["market_id", "day"]).vwap_late
    full = dm[dm.usd >= 100].set_index(["market_id", "day"]).vwap
    k0 = list(zip(sig.market_id, sig.dday))
    k1 = list(zip(sig.market_id, sig.dday + 1))
    f0 = late.reindex(k0).to_numpy()
    f1 = full.reindex(k1).to_numpy()
    sig["fill"] = np.where(~np.isnan(f0), f0, f1)
    sig["xday"] = np.where(~np.isnan(f0), sig.dday, sig.dday + 1)
    sig = sig[~np.isnan(sig.fill)]
    b = sig.groupby("market_id", sort=False).head(1).copy()
    b["p"] = np.where(b.side == "YES", b.fill, 1 - b.fill)
    b = b[(b.p > 0.001) & (b.p < 0.999)].copy()
    b = b.merge(meta[["market_id", "payout_yes", "question"]], on="market_id", how="left")
    # the latest price: the last $100+ day's evening VWAP if it had $100+ from 21:00, else that day's VWAP
    lastd = dm[dm.usd >= 100].sort_values("day").groupby("market_id").tail(1).set_index("market_id")
    late_ok = lastd.usd_late.fillna(0) >= B.MIN_LATE_USD
    last = pd.DataFrame({"last_day": lastd.day, "last_yes": np.where(late_ok, lastd.vwap_late, lastd.vwap)})
    b = b.merge(last, left_on="market_id", right_index=True, how="left")
    b["fee"] = b.market_id.map(fees).fillna(0.05)
    b["half_spread"] = np.where((b.p >= 0.04) & (b.p <= 0.96), 0.005, 0.0005)
    b["pe"] = b.p + b.half_spread + np.where(b.xday >= B.FEE_START_DAY, b.fee, 0.0) * b.p * (1 - b.p)
    b["payout_side"] = np.where(b.side == "YES", b.payout_yes, 1 - b.payout_yes)
    b["resolved"] = b.payout_yes.notna()
    sell = np.clip(np.where(b.side == "YES", b.last_yes, 1 - b.last_yes) - b.half_spread, 0, None)
    b["pnl"] = np.where(b.resolved, b.payout_side / b.pe - 1, sell / b.pe - 1)
    b["win"] = np.where(b.resolved, (b.payout_side >= 0.999).astype(float), np.nan)
    b["close_day"] = np.where(b.resolved, np.maximum(b.last_day.fillna(b.xday), b.xday) + 1, np.nan)
    b["hold_days"] = np.where(b.resolved, (b.close_day - b.xday).clip(lower=1), (B.TODAY_DAY - b.xday).clip(lower=1))
    return b


def main() -> int:
    w = Path(sys.argv[1])
    meta = outcomes(w)
    f = load_fills(w, meta)
    print(f"big fills {len(f):,} (${f.usd_amount.sum() / 1e9:.1f}B) in {f.market_id.nunique():,} markets")
    # check of the side's meaning: within a market and hour, taker buys should print above taker sells
    f["hour"] = f.timestamp // 3600
    x = f.groupby(["market_id", "hour", "side"]).price.mean().unstack()
    x = x.dropna()
    print(f"taker BUY minus taker SELL price, same market and hour: {100 * (x.BUY - x.SELL).mean():+.2f}c "
          f"(median {100 * (x.BUY - x.SELL).median():+.2f}c) on {len(x):,} market-hours")
    wr = wallet_rows(f)
    g = score(wr)
    smart = g[(g.n >= 20) & (g.ret >= 0.05) & (g.t >= 3)]
    worst = g[(g.n >= 20) & (g.ret <= -0.05) & (g.t <= -3)]
    print(f"wallets scored {len(g):,}; with 20+ markets {int((g.n >= 20).sum()):,}; smart {len(smart)}; worst {len(worst)}")
    print(smart.sort_values("pnl", ascending=False).head(10)[["wallet", "n", "pnl", "usd", "ret", "t"]].to_string(index=False))

    h = Hunt(w)
    fees = dict(zip(h.p.market_id, h.p.fee))
    test = wr[(wr.timestamp >= TRAIN_END * 86400) & ~(wr.end_day < TRAIN_END)]  # no market that scored a wallet
    rows = {}
    for lab, ws in (("R13 copy the smart wallets", smart), ("mirror: copy the worst wallets", worst)):
        s = test[test.wallet.isin(set(ws.wallet))]
        sig = pd.DataFrame({"market_id": s.market_id, "timestamp": s.timestamp,
                            "side": np.where(s.d > 0, "YES", "NO")})
        sig = sig.merge(meta[["market_id", "event_id"]], on="market_id", how="left")
        sig["event_id"] = sig.event_id.fillna(sig.market_id)
        dm = daily_for(sig.market_id.unique().tolist())
        b = copy_bets(sig, dm, fees, meta)
        rows[lab] = b
        print(h.fmt(lab, h.stats(b), 32))
        print(f"   signals {len(sig):,} in {sig.market_id.nunique():,} markets; bets {len(b):,}; still open {int((~b.resolved).sum())}")
        for lo, hi in ((0.0, 0.2), (0.2, 0.5), (0.5, 0.8), (0.8, 0.95), (0.95, 1.0)):
            gg = b[(b.p >= lo) & (b.p < hi)]
            print("   " + h.fmt(f"paid {100 * lo:.0f}-{100 * hi:.0f}c", h.stats(gg), 29))
    b = rows["R13 copy the smart wallets"]
    print("\nas a sleeve next to the crowd rule (sold to fund it)")
    for fr in (0.02, 0.05):
        out = [f"crowd rule + copies at {100 * fr:.0f}%"]
        for wname, t0 in (("whole", None), ("from Jan 2024", JAN24), ("holdout", HOLD + 1)):
            bb = h.base if t0 is None else h.base[h.base.dday >= t0]
            ss = b if t0 is None else b[b.dday >= t0]
            a, st = two_sleeves(h, bb, ss, fr, t0=t0)
            m = h.money(a)
            out.append(f"{wname} ${m['end']:.1f} ({100 * m['max_dd']:+.1f}%)")
        print("   " + " | ".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
