"""Every "What price will <coin> hit ...?" event on Polymarket (gamma's public search), with its markets.
Usage: python -I fetch_touch_events.py OUT.jsonl"""
import json, sys, time, urllib.parse, urllib.request
out = open(sys.argv[1], "w")
seen = set()
for coin in ("bitcoin", "ethereum", "solana", "xrp", "dogecoin"):
    for status in ("closed", "active"):
        page = 1
        while True:
            q = urllib.parse.urlencode({"q": f"what price will {coin} hit", "events_status": status, "limit_per_type": 50, "page": page})
            for k in range(4):
                try:
                    d = json.loads(urllib.request.urlopen(f"https://gamma-api.polymarket.com/public-search?{q}", timeout=60).read())
                    break
                except Exception as e:
                    time.sleep(2 ** k)
            else:
                raise SystemExit(f"failed {coin} {status} {page}")
            ev = d.get("events") or []
            for e in ev:
                if e["id"] in seen or not e.get("title", "").lower().startswith(f"what price will {coin} hit"):
                    continue
                seen.add(e["id"])
                out.write(json.dumps(e) + "\n")
            print(coin, status, page, len(ev), d.get("pagination"), flush=True)
            if not (d.get("pagination") or {}).get("hasMore") or not ev:
                break
            page += 1
            time.sleep(0.3)
print("events", len(seen))
