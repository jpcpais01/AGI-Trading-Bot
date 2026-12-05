"""Round 31 (PREREGISTRATION.md): word markets round 22 never saw ("Will "X" be said during ...?").

Rule exactly as R22-a (No when Yes is 3-30c the day before), at the tape's prices as R23-a.

Usage: python -I round31.py W --fetch   (pulls these markets' fills: W/wallets/said_fills.parquet, ~3 min)
       python -I round31.py W
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt  # noqa: E402
from round21 import daily, decide, markets, settle  # noqa: E402
from round23 import URL, measured  # noqa: E402

FEE = 0.01
WHERE = ("answer1 = 'Yes' AND answer2 = 'No' AND regexp_matches(question, '[\"“]') AND "
         r"regexp_matches(lower(question), '\b(said|mentioned)\b') AND "
         r"NOT regexp_matches(lower(question), '\b(say|says|mention|mentions)\b')")


def rules(w: Path) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    m = markets(w, WHERE)
    dm = daily(w, m.market_id.tolist(), int(m.target.min()) - 6, int(m.target.max()))
    d = decide(m, dm, 1)
    d = d[(d.p_dec >= 0.02) & (d.p_dec <= 0.98)]
    a = settle(d[(d.p_dec >= 0.03) & (d.p_dec <= 0.30)].assign(side="NO"), FEE)
    b = settle(d[(d.p_dec >= 0.70) & (d.p_dec <= 0.97)].assign(side="YES"), FEE)
    return a, b, len(m)


def main() -> int:
    w = Path(sys.argv[1])
    a, b, n = rules(w)
    out = w / "wallets/said_fills.parquet"
    if "--fetch" in sys.argv:
        con = duckdb.connect()
        con.execute("INSTALL httpfs; LOAD httpfs; SET http_retries=8; SET http_retry_wait_ms=2000;")
        con.execute("SET memory_limit='3GB'; SET threads=3;")
        con.register("ids", pd.DataFrame({"market_id": sorted(set(a.market_id) | set(b.market_id))}))
        con.execute(f"""COPY (SELECT q.timestamp, q.market_id, q.price, q.usd_amount, q.side
            FROM read_parquet('{URL}') q JOIN ids USING (market_id)) TO '{out}' (FORMAT parquet)""")
        return 0
    h = Hunt(w)
    print(f"'be said' word markets resolved: {n:,}; R31 bets: {len(a)} (No), mirror {len(b)} (Yes)")
    f = pd.read_parquet(out)
    f["market_id"] = f.market_id.astype(str)
    print(h.fmt("R31 as assumed (VWAP + 0.5c)", h.stats(a), 34))
    am = measured(a, f)
    s = h.stats(am)
    ok = s.get("n", 0) >= 50 and s["lo"] > 0
    verdict = "PASS" if ok else ("inconclusive (under 50 bets)" if s.get("n", 0) < 50 else "fail")
    prem = 100 * (am.paid_no - am.p)[am.measured]
    print(f"   {int(am.measured.sum())} of {len(am)} measured; paid over the VWAP: mean {prem.mean():+.2f}c, "
          f"median {prem.median():+.2f}c")
    print(h.fmt("R31 at the tape's prices", s, 34) + f"  -> {verdict}")
    if s.get("n"):
        print(f"   won {100 * am.win.mean():.1f}% at {100 * am.p.mean():.1f}c paid")
        one = am.sort_values("fill_usd", ascending=False).groupby("event_id").head(1)
        print("   " + h.fmt("one bet per event", h.stats(one), 31))
    print(h.fmt("mirror: Yes when Yes is 70-97c", h.stats(b), 34))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
