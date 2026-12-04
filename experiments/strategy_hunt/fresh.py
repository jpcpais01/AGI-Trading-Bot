"""Round 15 (PREREGISTRATION.md): follow fresh big money into longshots.

A wallet's first $1,000+ fill anywhere in the tape, if it is $5,000+ and adds shares of a side priced under 30c, is
copied with round 13's timing and costs (mirror: the side priced 70c+).

Usage: python -I fresh.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402
from wallets import JAN24, copy_bets, daily_for, outcomes, wallet_rows  # noqa: E402


def main() -> int:
    w = Path(sys.argv[1])
    meta = outcomes(w)
    f = pd.read_parquet(w / "wallets/big_fills.parquet")
    f["market_id"] = f.market_id.astype(str)
    f = f.merge(meta[["market_id", "payout_yes", "end_day"]], on="market_id", how="left")
    wr = wallet_rows(f).sort_values("timestamp", kind="stable")
    first = wr.groupby("wallet", sort=False).head(1)
    first = first[first.usd_amount >= 5000].copy()
    first["side"] = np.where(first.d > 0, "YES", "NO")
    first["p_side"] = np.where(first.d > 0, first.price, 1 - first.price)
    print(f"wallets {wr.wallet.nunique():,}; first big fills of $5,000+: {len(first):,}")
    h = Hunt(w)
    fees = dict(zip(h.p.market_id, h.p.fee))
    rows = {}
    for lab, sel in (("R15 fresh money into longshots", first.p_side < 0.30),
                     ("mirror: fresh money into favourites", first.p_side >= 0.70)):
        s = first[sel]
        sig = s[["market_id", "timestamp", "side"]].merge(meta[["market_id", "event_id"]], on="market_id", how="left")
        sig["event_id"] = sig.event_id.fillna(sig.market_id)
        dm = daily_for(sig.market_id.unique().tolist())
        b = copy_bets(sig, dm, fees, meta)
        rows[lab] = b
        print(h.fmt(lab, h.stats(b), 36))
        print(f"   signals {len(sig):,}; bets {len(b):,}; won {100 * b.win.mean():.1f}% at {100 * b.p.mean():.1f}c paid; "
              f"still open {int((~b.resolved).sum())}")
        top = b.sort_values("pnl", ascending=False).head(5)
        print("   best: " + "; ".join(f"{str(r.question)[:50]} ({100 * r.p:.0f}c)" for r in top.itertuples()))
    b = rows["R15 fresh money into longshots"]
    out = ["crowd rule + R15 copies at 2%"]
    for wname, t0 in (("whole", None), ("from Jan 2024", JAN24), ("holdout", HOLD + 1)):
        bb = h.base if t0 is None else h.base[h.base.dday >= t0]
        ss = b if t0 is None else b[b.dday >= t0]
        a, _ = two_sleeves(h, bb, ss, 0.02, t0=t0)
        m = h.money(a)
        out.append(f"{wname} ${m['end']:.1f} ({100 * m['max_dd']:+.1f}%)")
    print("   " + " | ".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
