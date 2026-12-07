"""E26: what does the 97-99.9c side of a daily crypto touch market really cost? Reads today's live books.
For every active daily "What price will <coin> hit on <date>?" market, the favourite side's best ask and the
depth there, against the midpoint (what the hourly price history records).
Usage: python -I e26_live_books.py OUTDIR"""
import json, subprocess, sys, time, urllib.parse
from pathlib import Path
out = Path(sys.argv[1])

def get(url):
    for k in range(4):
        r = subprocess.run(["curl", "-s", "-m", "30", url], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip().startswith(("{", "[")):
            return json.loads(r.stdout)
        time.sleep(2 ** k)
    raise SystemExit(f"failed {url}")

evs = []
for coin in ("bitcoin", "ethereum", "solana", "xrp"):
    q = urllib.parse.urlencode({"q": f"what price will {coin} hit on december", "events_status": "active", "limit_per_type": 50})
    d = get(f"https://gamma-api.polymarket.com/public-search?{q}")
    for e in d.get("events") or []:
        t = e.get("title", "")
        if t.lower().startswith(f"what price will {coin} hit on december"):
            evs.append(e)
(out / "events.json").write_text(json.dumps(evs))
rows = []
for e in evs:
    full = get(f"https://gamma-api.polymarket.com/events/{e['id']}")
    for m in full.get("markets", []):
        if m.get("closed") or not m.get("active"):
            continue
        toks = json.loads(m["clobTokenIds"]) if isinstance(m.get("clobTokenIds"), str) else m.get("clobTokenIds")
        bk = [get(f"https://clob.polymarket.com/book?token_id={t}") for t in toks]
        rows.append({"event": full["title"], "end": full.get("endDate"), "q": m["question"], "books": bk, "tick": m.get("orderPriceMinTickSize")})
        time.sleep(0.1)
(out / "books.json").write_text(json.dumps(rows))
print(len(evs), "events", len(rows), "markets")
