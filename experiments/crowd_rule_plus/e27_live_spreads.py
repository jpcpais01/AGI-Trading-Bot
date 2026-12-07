"""E27: is the recommended rule's cost model real? Tonight's top 300 active markets by 24h volume (gamma), the
favourite side's best ask and best bid against the midpoint, by price band, for markets 8-30 days from the end
(the rule's, the which-one favourites' and the sleeve's window) and for all. The backtest assumes the ask is 0.5c over
the midpoint between 4c and 96c, 0.05c outside, and sleeve sales 0.2c under the mark.
Usage: python -I e27_live_spreads.py OUTDIR  (downloads into OUTDIR, prints the table)"""
import json, subprocess, sys, time, statistics as st
from datetime import datetime, timezone
from pathlib import Path
out = Path(sys.argv[1])
rows = []
for off in range(0, 300, 100):
    url = f"https://gamma-api.polymarket.com/markets?active=true&closed=false&order=volume24hr&ascending=false&limit=100&offset={off}"
    for k in range(4):
        r = subprocess.run(["curl", "-s", "-m", "60", url], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip().startswith("["):
            rows += json.loads(r.stdout); break
        time.sleep(2 ** k)
(out / "top300.json").write_text(json.dumps(rows))
now = datetime.now(timezone.utc)
res = []
for m in rows:
    try:
        bb, ba = float(m["bestBid"]), float(m["bestAsk"])
        end = datetime.fromisoformat(m["endDate"].replace("Z", "+00:00"))
    except (KeyError, TypeError, ValueError):
        continue
    if not (0 < bb < ba < 1):
        continue
    mid = (bb + ba) / 2
    fav_mid, ask, bid = (mid, ba, bb) if mid >= 0.5 else (1 - mid, 1 - bb, 1 - ba)
    days = (end - now).total_seconds() / 86400
    q = m.get("question", "")
    sport = (" vs. " in q) or (" vs " in q) or ("O/U" in q) or ("Spread" in q)
    res.append(dict(q=q, fav=fav_mid, ask_over=ask - fav_mid, bid_under=fav_mid - bid, days=days, sport=sport, vol=float(m.get("volume24hr") or 0)))
print(f"{len(rows)} markets read, {len(res)} with a two-sided book")
bands = ((0.80, 0.90), (0.90, 0.97), (0.97, 0.999))
for lab, f in (("8-30 days to the end, not sports", lambda x: 8 <= x["days"] <= 30 and not x["sport"]),
               ("8-30 days to the end, all", lambda x: 8 <= x["days"] <= 30),
               ("any time to the end, all", lambda x: True)):
    print(f"-- {lab}")
    for lo, hi in bands:
        g = [x for x in res if f(x) and lo <= x["fav"] < hi]
        if not g:
            print(f"  {lo*100:.0f}-{hi*100:.1f}c: none"); continue
        a = [x["ask_over"] * 100 for x in g]; b = [x["bid_under"] * 100 for x in g]
        print(f"  {lo*100:.0f}-{hi*100:.1f}c: {len(g):3d} markets  ask over mid: median {st.median(a):.2f}c mean {st.mean(a):.2f}c max {max(a):.2f}c"
              f" | bid under mid: median {st.median(b):.2f}c")
