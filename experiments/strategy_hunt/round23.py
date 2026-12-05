"""Round 23 (PREREGISTRATION.md): is round 22's word-market No real?

R23-a: R22-a's bets at the price takers actually paid for No on the fill evening (the tape), plus the fee.
R23-b: the same rule decided two days before the scheduled end's date, on markets R22-a did not bet.
R23-c: the account (crowd rule + "which one?" + cash sleeve + R22-a at the measured costs, at most 5 a day, 2% each).

Usage: python -I round23.py W --fetch   (pulls the fills of these markets: W/wallets/mention_fills.parquet, ~5 min)
       python -I round23.py W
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
from round21 import COLS, account_line, combined, daily, decide, markets, passes, settle  # noqa: E402

REV = "73bc1adc43b05709d2cde3bf41ef4111eda3f4fc"
URL = f"https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/resolve/{REV}/quant.parquet"
FEE = 0.01


def rules(w: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    m = markets(w, r"regexp_matches(lower(question), '\b(say|says|mention|mentions)\b')")
    dm = daily(w, m.market_id.tolist(), int(m.target.min()) - 6, int(m.target.max()))
    out = []
    for lead in (1, 2):
        d = decide(m, dm, lead)
        d = d[(d.p_dec >= 0.02) & (d.p_dec <= 0.98)]
        out.append(d[(d.p_dec >= 0.03) & (d.p_dec <= 0.30)].assign(side="NO"))
    ra = settle(out[0], FEE)
    rb = out[1][~out[1].market_id.isin(set(ra.market_id))]
    return ra, rb


def fetch(w: Path, ids: list[str]) -> None:
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; SET http_retries=8; SET http_retry_wait_ms=2000;")
    con.execute("SET memory_limit='3GB'; SET threads=3;")
    con.register("ids", pd.DataFrame({"market_id": ids}))
    con.execute(f"""COPY (SELECT q.timestamp, q.market_id, q.price, q.usd_amount, q.side
        FROM read_parquet('{URL}') q JOIN ids USING (market_id)) TO '{w}/wallets/mention_fills.parquet' (FORMAT parquet)""")


def measured(b: pd.DataFrame, f: pd.DataFrame) -> pd.DataFrame:
    """Replace VWAP + half a tick by what takers paid for No that evening (VWAP + 1c where nobody bought No)."""
    x = f.merge(b[["market_id", "dday"]], on="market_id")
    lo = x.dday * 86400 + 21 * 3600
    x = x[(x.timestamp >= lo) & (x.timestamp < (x.dday + 1) * 86400)]
    x = x.assign(no=1.0 - x.price, nu=(1.0 - x.price) * x.usd_amount)
    buy_no = x[x.side == "SELL"].groupby("market_id").agg(nu=("nu", "sum"), usd=("usd_amount", "sum"))
    paid = (buy_no.nu / buy_no.usd).rename("paid_no")
    b = b.merge(paid, left_on="market_id", right_index=True, how="left")
    fee = np.where(b.xday >= B.FEE_START_DAY, b.fee, 0.0) * b.p * (1 - b.p)
    b["measured"] = b.paid_no.notna()
    b["pe"] = np.where(b.measured, b.paid_no, b.p + 0.01) + fee
    b["pnl"] = b.payout_side / b.pe - 1
    return b


def main() -> int:
    w = Path(sys.argv[1])
    ra, rb = rules(w)
    if "--fetch" in sys.argv:
        fetch(w, sorted(set(ra.market_id) | set(rb.market_id)))
        return 0
    h = Hunt(w)
    f = pd.read_parquet(w / "wallets/mention_fills.parquet")
    f["market_id"] = f.market_id.astype(str)
    print(f"fills in the {f.market_id.nunique():,} markets: {len(f):,}")
    print(h.fmt("R22-a as assumed (VWAP + 0.5c)", h.stats(ra), 34))

    # R23-a
    rm = measured(ra, f)
    prem = 100 * (rm.paid_no - rm.p)[rm.measured]
    print(f"\nR23-a: {int(rm.measured.sum())} of {len(rm)} bets have taker No buys that evening; paid over the evening VWAP: "
          f"mean {prem.mean():+.2f}c, median {prem.median():+.2f}c, p90 {prem.quantile(0.9):+.2f}c")
    sa = h.stats(rm)
    ok_a = sa["roi"] > 0.02 and sa["lo"] > 0
    print(h.fmt("R23-a at the tape's prices", sa, 34) + f"  -> {'PASS' if ok_a else 'fail'}")
    print("   " + h.fmt("measured bets only", h.stats(rm[rm.measured]), 31))

    # R23-b
    b2 = settle(rb, FEE)
    sb = h.stats(b2)
    ok_b = passes(sb) if sb.get("dev_n", 0) >= 50 else bool(sb.get("n", 0) >= 50 and sb["lo"] > 0)
    print("\n" + h.fmt("R23-b two days before, new markets", sb, 34) + f"  -> {'PASS' if ok_b else 'fail'}"
          f" (mean {'positive' if sb.get('roi', 0) > 0 else 'not positive'})")

    # R23-c
    both, i9 = combined(h)
    top = rm.sort_values(["xday", "fill_usd"], ascending=[True, False]).groupby("xday").head(5).copy()
    top["frac"] = 0.02
    top["half_spread"] = 0.0
    print("\nR23-c account (crowd rule + which one + cash sleeve; whole / hunt holdout from Aug 2025)")
    print("   " + account_line(h, "without word-market bets", both, i9))
    print("   " + account_line(h, f"+ R22-a at the tape's prices ({len(top)} bets, 2% each), as first run",
                               pd.concat([both, top[COLS]], ignore_index=True), i9))
    # The first run marked each position at the evening VWAP until its payout. Where takers bought No far under that
    # VWAP (the word was said during the evening), the position showed a paper gain of several times its cost for a
    # day before paying 0: false peaks and false drops. Marked at cost until the payout instead:
    low = rm[rm.measured & (rm.paid_no < rm.p - 0.05)]
    print(f"   ({len(low)} bets paid 5c+ under the evening VWAP; paid minus VWAP ranges "
          f"{100 * (rm.paid_no - rm.p).min():+.1f}c to {100 * (rm.paid_no - rm.p).max():+.1f}c)")
    top["p"] = top["pe"]
    print("   " + account_line(h, f"+ R22-a at the tape's prices ({len(top)} bets, 2% each), marked at cost",
                               pd.concat([both, top[COLS]], ignore_index=True), i9))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
