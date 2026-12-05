"""Every daily "<Coin> above ___ on <date>?" event on Polymarket (gamma's public search), with its markets; the
intraday ones ("on <date>, 9PM ET") are skipped. Usage: python -I fetch_above_events.py OUT.jsonl"""
import json, re, sys, time, urllib.parse, urllib.request
out = open(sys.argv[1], "w")
seen = set()
for coin in ("bitcoin", "ethereum", "solana", "xrp"):
    for status in ("closed", "active"):
        page = 1
        while True:
            q = urllib.parse.urlencode({"q": f"{coin} above on", "events_status": status, "limit_per_type": 50, "page": page})
            for k in range(4):
                try:
                    d = json.loads(urllib.request.urlopen(f"https://gamma-api.polymarket.com/public-search?{q}", timeout=60).read())
                    break
                except Exception:
                    time.sleep(2 ** k)
            else:
                raise SystemExit(f"failed {coin} {status} {page}")
            ev = d.get("events") or []
            for e in ev:
                t = e.get("title", "")
                if e["id"] in seen or not re.match(rf"^{coin} above ___ on [a-z]+ \d+\?$", t.lower()):
                    continue
                seen.add(e["id"])
                out.write(json.dumps(e) + "\n")
            if page % 20 == 0:
                print(coin, status, page, len(seen), flush=True)
            if not (d.get("pagination") or {}).get("hasMore") or not ev:
                break
            page += 1
            time.sleep(0.2)
print("events", len(seen), flush=True)
