"""E26b: read the books E26 downloaded: for each market, the favourite side (by midpoint), its mid, best ask,
the ask's distance from the mid, and the $ available up to 0.5c over the best ask.
Usage: python -I e26b_read_books.py OUTDIR"""
import json, sys
from pathlib import Path
rows = json.loads((Path(sys.argv[1]) / "books.json").read_text())
print(f"{'event':42s} {'market':48s} side  mid    ask    ask-mid  $ at ask  $ within 0.5c  bid")
res = []
for r in rows:
    yes, no = r["books"]
    def best(b):
        bids = sorted(((float(x["price"]), float(x["size"])) for x in b.get("bids", [])), reverse=True)
        asks = sorted((float(x["price"]), float(x["size"])) for x in b.get("asks", []))
        return bids, asks
    yb, ya = best(yes)
    if not yb or not ya:
        print(f"{r['event'][:42]:42s} {r['q'][:48]:48s} (one side empty)")
        continue
    mid_yes = (yb[0][0] + ya[0][0]) / 2
    side, (bids, asks) = ("YES", (yb, ya)) if mid_yes >= 0.5 else ("NO", best(no))
    if not bids or not asks:
        continue
    mid = (bids[0][0] + asks[0][0]) / 2
    a0 = asks[0][0]
    d_at = asks[0][0] * asks[0][1]
    d_in = sum(p * s for p, s in asks if p <= a0 + 0.005)
    res.append((r["event"], r["q"], side, mid, a0, a0 - mid, d_at, d_in, bids[0][0]))
for e, q, side, mid, a0, dd, d_at, d_in, b0 in sorted(res, key=lambda x: (x[0], -x[3])):
    print(f"{e[:42]:42s} {q[:48]:48s} {side:4s} {mid*100:5.2f}c {a0*100:5.2f}c {dd*100:+6.2f}c {d_at:9.0f} {d_in:12.0f}  {b0*100:5.2f}c")
band = [x for x in res if 0.97 <= x[3] < 0.999]
print()
print(f"favourites at 97-99.9c by mid: {len(band)}")
if band:
    import statistics as st
    print(f"  ask over mid: median {st.median(x[5] for x in band)*100:.2f}c, mean {st.mean(x[5] for x in band)*100:.2f}c, max {max(x[5] for x in band)*100:.2f}c")
    print(f"  $ at the best ask: median {st.median(x[6] for x in band):.0f}; within 0.5c: median {st.median(x[7] for x in band):.0f}")
