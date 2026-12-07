"""Round 14 (a cost check, not a strategy): what does selling a cash-sleeve position really cost?

The account sells sleeve positions at the day's VWAP on our side less half a tick (0.05c beyond 96c) and the fee.
The fill tape says who took liquidity (`side` = the taker's direction, YES perspective), so for every cash-sleeve
market and day it was held we compare the price that taker sells of our side got (what we would get selling now)
and that taker buys paid (what we paid entering) with the day's VWAP.

Usage: python -I spread.py W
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
from hunt import Hunt  # noqa: E402

REV = "73bc1adc43b05709d2cde3bf41ef4111eda3f4fc"
URL = f"https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/resolve/{REV}/quant.parquet"


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    p = h.p
    i9 = h.bets(p[p.nonsport & ~p.game & (p.p_fav >= 0.97) & (p.p_fav < 0.999) & (p.te >= 8) & (p.te <= 30)]
                .assign(side=lambda c: c.fav_side), label="I9")
    ids = i9.market_id.astype(str).unique().tolist()
    out = w / "wallets/i9_fills.parquet"
    if not out.exists():
        con = duckdb.connect()
        con.execute("INSTALL httpfs; LOAD httpfs; SET http_retries=8; SET http_retry_wait_ms=2000;")
        con.register("ids", pd.DataFrame({"market_id": ids}))
        con.execute(f"""COPY (SELECT q.timestamp, q.market_id, q.price, q.usd_amount, q.side
            FROM read_parquet('{URL}') q JOIN ids USING (market_id)) TO '{out}' (FORMAT parquet)""")
    f = pd.read_parquet(out)
    f["day"] = (f.timestamp // 86400).astype(int)
    held = i9[["market_id", "side", "xday", "close_day", "resolved"]].copy()
    held["last"] = np.where(held.resolved, held.close_day, B.LAST_DATA_DAY).astype(int)
    f = f.merge(held, on="market_id")
    f = f[(f.day >= f.xday) & (f.day < f["last"])]
    f = f.rename(columns={"side_x": "taker", "side_y": "ours"})
    f["ps"] = np.where(f.ours == "YES", f.price, 1 - f.price)
    # a taker selling our side: YES bets -> taker SELL of YES; NO bets -> taker BUY of YES (= selling NO)
    f["seller"] = np.where(f.ours == "YES", f.taker == "SELL", f.taker == "BUY")
    f["pu"] = f.ps * f.usd_amount
    g = f.groupby(["market_id", "day", "seller"]).agg(pu=("pu", "sum"), usd=("usd_amount", "sum")).unstack("seller")
    g = g.dropna()
    vw_s = g[("pu", True)] / g[("usd", True)]
    vw_b = g[("pu", False)] / g[("usd", False)]
    vw = (g[("pu", True)] + g[("pu", False)]) / (g[("usd", True)] + g[("usd", False)])
    tot = g[("usd", True)] + g[("usd", False)]
    d = pd.DataFrame({"vw": vw, "sell": vw_s, "buy": vw_b, "usd": tot})
    d = d[d.usd >= 100]
    print(f"cash-sleeve markets {len(ids)}, market-days held with both taker buys and sells ($100+): {len(d):,}")
    for lab, x in (("all", d), ("our side at 97c+ that day", d[d.vw >= 0.97]), ("below 97c that day", d[d.vw < 0.97])):
        hs = 100 * (x.vw - x.sell)
        hb = 100 * (x.buy - x.vw)
        print(f"   {lab:<28s} n={len(x):6d}  sell haircut vs the VWAP: mean {hs.mean():.2f}c median {hs.median():.2f}c "
              f"p90 {hs.quantile(0.9):.2f}c | buy premium: mean {hb.mean():.2f}c median {hb.median():.2f}c")
    print("   the account assumes a 0.05c haircut at 96c+ (0.5c below); the robustness runs: 1c -> $360, 2c -> $297")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
