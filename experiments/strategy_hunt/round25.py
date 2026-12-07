"""Round 25 (PREREGISTRATION.md): is the long tail's last-day No real? Round 23's checks for round 24's R24-a.

R25-a: R24-a's bets at the price takers paid for No on the fill evening (the tape), plus the fee.
R25-b: R24-a's rule decided two days before the scheduled end's date, on markets R24-a did not bet.
R25-c: the account with the last-day No in word markets and the long tail together, at the tape's prices.

Usage: python -I round25.py W --fetch   (pulls these markets' fills: W/wallets/longtail_fills.parquet, ~3 min)
       python -I round25.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt  # noqa: E402
from round21 import COLS, account_line, combined, daily, decide, markets, passes, settle  # noqa: E402
from round23 import URL, measured  # noqa: E402
from round23 import rules as word_rules  # noqa: E402
from round24 import FEE, WHERE  # noqa: E402


def rules(w: Path, panel_ids: set) -> tuple[pd.DataFrame, pd.DataFrame]:
    m = markets(w, WHERE)
    m = m[~m.market_id.isin(panel_ids)]
    dm = daily(w, m.market_id.tolist(), int(m.target.min()) - 6, int(m.target.max()))
    out = []
    for lead in (1, 2):
        d = decide(m, dm, lead)
        d = d[(d.p_dec >= 0.02) & (d.p_dec <= 0.98)]
        out.append(d[(d.p_dec >= 0.03) & (d.p_dec <= 0.30)].assign(side="NO"))
    a = settle(out[0], FEE)
    return a, out[1][~out[1].market_id.isin(set(a.market_id))]


def fetch(w: Path, ids: list[str]) -> None:
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; SET http_retries=8; SET http_retry_wait_ms=2000;")
    con.execute("SET memory_limit='3GB'; SET threads=3;")
    con.register("ids", pd.DataFrame({"market_id": ids}))
    con.execute(f"""COPY (SELECT q.timestamp, q.market_id, q.price, q.usd_amount, q.side
        FROM read_parquet('{URL}') q JOIN ids USING (market_id)) TO '{w}/wallets/longtail_fills.parquet' (FORMAT parquet)""")


def fills(path: Path) -> pd.DataFrame:
    f = pd.read_parquet(path)
    f["market_id"] = f.market_id.astype(str)
    return f


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    a, b2 = rules(w, set(h.p.market_id.astype(str)))
    if "--fetch" in sys.argv:
        fetch(w, sorted(set(a.market_id) | set(b2.market_id)))
        return 0
    f = fills(w / "wallets/longtail_fills.parquet")
    print(f"fills in the {f.market_id.nunique():,} markets: {len(f):,}")
    print(h.fmt("R24-a as assumed (VWAP + 0.5c)", h.stats(a), 34))

    am = measured(a, f)
    prem = 100 * (am.paid_no - am.p)[am.measured]
    print(f"\nR25-a: {int(am.measured.sum())} of {len(am)} bets have taker No buys that evening; paid over the evening VWAP: "
          f"mean {prem.mean():+.2f}c, median {prem.median():+.2f}c, p90 {prem.quantile(0.9):+.2f}c")
    sa = h.stats(am)
    ok_a = sa["roi"] > 0.02 and sa["lo"] > 0
    print(h.fmt("R25-a at the tape's prices", sa, 34) + f"  -> {'PASS' if ok_a else 'fail'}")
    print("   " + h.fmt("measured bets only", h.stats(am[am.measured]), 31))

    sb = h.stats(settle(b2, FEE))
    ok_b = passes(sb) if sb.get("dev_n", 0) >= 50 else bool(sb.get("n", 0) >= 50 and sb["lo"] > 0)
    print("\n" + h.fmt("R25-b two days before, new markets", sb, 34) + f"  -> {'PASS' if ok_b else 'fail'}")

    wa, _ = word_rules(w)
    wm = measured(wa, fills(w / "wallets/mention_fills.parquet"))
    both_no = pd.concat([wm.assign(fam="word"), am.assign(fam="long tail")], ignore_index=True)
    print("\n" + h.fmt("word + long tail at the tape's prices", h.stats(both_no), 34))
    top = both_no.sort_values(["xday", "fill_usd"], ascending=[True, False]).groupby("xday").head(5).copy()
    top["frac"] = 0.02
    top["half_spread"] = 0.0
    top["p"] = top["pe"]            # marked at cost until the payout (round 23)
    cnt = top.fam.value_counts().to_dict()
    both, i9 = combined(h)
    print("\nR25-c account (crowd rule + which one + cash sleeve; whole / hunt holdout from Aug 2025)")
    print("   " + account_line(h, "without last-day No bets", both, i9))
    print("   " + account_line(h, f"+ last-day No ({len(top)} bets: {cnt}; 2% each)",
                               pd.concat([both, top[COLS]], ignore_index=True), i9))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
