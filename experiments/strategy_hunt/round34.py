"""Round 34 (PREREGISTRATION.md): the recycling floor and the sleeve's stake (R34-a); the one-pool account plus the
word-market No, one bet per event (R34-b, a design note).

Usage: python -I round34.py W     (needs W/wallets/mention_fills.parquet from round23.py --fetch)
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hunt import Hunt  # noqa: E402
from round21 import COLS, combined  # noqa: E402
from round23 import measured, rules  # noqa: E402
from round33 import WINDOWS, account  # noqa: E402


def run(h, both, i9, frac=0.10, floor=0.99) -> list[dict]:
    out = []
    for _, t0 in WINDOWS:
        bb = both if t0 is None else both[both.dday >= t0]
        ss = i9 if t0 is None else i9[i9.dday >= t0]
        a, st = account(h, bb, ss, frac, t0=t0, mode="pool", floor=floor)
        out.append(h.money(a))
    return out


def show(label: str, r: list[dict]) -> str:
    return f"{label:<44s} " + " | ".join(f"{n} ${x['end']:.1f} ({100 * x['max_dd']:+.1f}%)" for (n, _), x in zip(WINDOWS, r))


def main() -> int:
    w = Path(sys.argv[1])
    h = Hunt(w)
    both, i9 = combined(h)
    ref = [{"end": 471.7, "max_dd": -0.187}, {"end": 388.8, "max_dd": -0.188}, {"end": 195.4, "max_dd": -0.141}]
    print("R34-a (one pool; reference without recycling $471.7 / $388.8 / $195.4)")
    print("   " + show("floor 99c, sleeve 10% (round 33)", run(h, both, i9)))
    ok = True
    for lab, kw in (("floor 98c", {"floor": 0.98}), ("floor 99.5c", {"floor": 0.995}),
                    ("sleeve 5%", {"frac": 0.05}), ("sleeve 20%", {"frac": 0.20})):
        r = run(h, both, i9, **kw)
        ok &= all(y["end"] > x["end"] and y["max_dd"] >= x["max_dd"] - 0.01 for x, y in zip(ref, r))
        print("   " + show(lab, r))
    print(f"R34-a: {'PASS' if ok else 'fail'}")

    ra, _ = rules(w)
    f = pd.read_parquet(w / "wallets/mention_fills.parquet")
    f["market_id"] = f.market_id.astype(str)
    rm = measured(ra, f)
    rm["p"] = rm["pe"]
    one = rm.sort_values("fill_usd", ascending=False).groupby("event_id").head(1)
    one = one.sort_values(["xday", "fill_usd"], ascending=[True, False]).groupby("xday").head(5)
    print("\nR34-b (design note): one pool + word-market No, one bet per event, at the tape's prices")
    for fr in (0.02, 0.01):
        x = one.copy()
        x["frac"] = fr
        print("   " + show(f"+ word-market No at {100 * fr:.0f}% ({len(x)} bets)",
                           run(h, pd.concat([both, x[COLS]], ignore_index=True), i9)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
