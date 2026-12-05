"""Round 30 (PREREGISTRATION.md): sizing the word-market No for a paper test (a design note, not a test).

Usage: python -I round30.py W     (needs W/wallets/mention_fills.parquet from round23.py --fetch)
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt  # noqa: E402
from round21 import COLS, account_line, combined  # noqa: E402
from round23 import measured, rules  # noqa: E402


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    ra, _ = rules(w)
    f = pd.read_parquet(w / "wallets/mention_fills.parquet")
    f["market_id"] = f.market_id.astype(str)
    rm = measured(ra, f)
    rm["p"] = rm["pe"]                      # marked at cost until the payout
    both, i9 = combined(h)
    print("next to crowd rule + which one + cash sleeve (whole / hunt holdout from Aug 2025), at the tape's prices")
    print("   " + account_line(h, "without word-market bets", both, i9))
    five = rm.sort_values(["xday", "fill_usd"], ascending=[True, False]).groupby("xday").head(5)
    one = rm.sort_values("fill_usd", ascending=False).groupby("event_id").head(1)
    one = one.sort_values(["xday", "fill_usd"], ascending=[True, False]).groupby("xday").head(5)
    print("   " + h.fmt("one per event, per $1", h.stats(one), 31))
    for lab, b, fr in (("(i) 5 a day, 2%", five, 0.02), ("(ii) one per event, 2%", one, 0.02),
                       ("(iii) one per event, 1%", one, 0.01), ("(iv) one per event, 3%", one, 0.03)):
        x = b.copy()
        x["frac"] = fr
        print("   " + account_line(h, f"{lab} ({len(x)} bets)", pd.concat([both, x[COLS]], ignore_index=True), i9))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
