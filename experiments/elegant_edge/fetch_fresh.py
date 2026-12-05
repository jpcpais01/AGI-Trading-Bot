"""Test B data: every market that ended 2026-10-05 to 2026-12-04 with $50k+ traded (gamma), then the daily price
history of each "by <date>"-style market's Yes token (CLOB prices-history, fidelity 1440: the point stamped 00:00 UTC
of day d+1 is day d's last fill). Usage: python -I fetch_fresh.py OUTDIR"""
import json, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
out = Path(sys.argv[1])


def get(url, tries=5):
    for k in range(tries):
        r = subprocess.run(["curl", "-s", "-m", "60", "--compressed", url], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip()[:1] in "[{":
            try:
                return json.loads(r.stdout)
            except json.JSONDecodeError:
                pass
        time.sleep(1.5 * 2 ** k)
    return None


# 1) the markets, in 3-day windows of end date (gamma's offsets stop working past ~2,000)
mk_path = out / "markets.jsonl"
if not mk_path.exists():
    seen, rows = set(), []
    t = datetime(2026, 10, 5, tzinfo=timezone.utc)
    end = datetime(2026, 12, 5, tzinfo=timezone.utc)
    while t < end:
        t2 = min(t + timedelta(days=3), end)
        off = 0
        while True:
            url = ("https://gamma-api.polymarket.com/markets?closed=true&volume_num_min=50000&limit=100"
                   f"&end_date_min={t:%Y-%m-%dT%H:%M:%SZ}&end_date_max={t2:%Y-%m-%dT%H:%M:%SZ}&offset={off}")
            d = get(url)
            if d is None:
                print("FAILED", url, flush=True); break
            for m in d:
                if m["id"] not in seen:
                    seen.add(m["id"]); rows.append(m)
            print(f"{t:%m-%d} off {off}: {len(d)} (total {len(rows)})", flush=True)
            if len(d) < 100:
                break
            off += 100
            time.sleep(0.2)
        t = t2
    with open(mk_path, "w") as f:
        for m in rows:
            f.write(json.dumps(m) + "\n")
mk = [json.loads(l) for l in open(mk_path)]
print("markets", len(mk), flush=True)

# 2) "by <date>"-style questions (the PR 53 "Deadline" type, approximated by a regex); games and up/down excluded
MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
DEAD = re.compile(rf"\b(by|before)\b|\bin ({MONTHS})\b|\bin 20\d\d\b|\bby (the )?end of\b|\bthis (week|month|year)\b|\beoy\b", re.I)
GAME = re.compile(r"\bvs\.?\b|\bup or down\b|\bO/U\b|\bspread\b|\bwin on\b|\bhigher or lower\b", re.I)
sel = [m for m in mk if DEAD.search(m.get("question", "")) and not GAME.search(m.get("question", ""))]
print("deadline-style", len(sel), flush=True)
(out / "deadline_markets.json").write_text(json.dumps(sel))


def hist(m):
    toks = json.loads(m["clobTokenIds"]) if isinstance(m.get("clobTokenIds"), str) else m.get("clobTokenIds")
    if not toks:
        return None
    try:
        e = datetime.fromisoformat(m["endDate"].replace("Z", "+00:00"))
    except Exception:
        return None
    s, t2 = int((e - timedelta(days=130)).timestamp()), int((e + timedelta(days=2)).timestamp())
    d = get(f"https://clob.polymarket.com/prices-history?market={toks[0]}&startTs={s}&endTs={t2}&fidelity=1440")
    return {"market_id": m["id"], "h": (d or {}).get("history", [])}


hp = out / "hist.jsonl"
done = set()
if hp.exists():
    done = {json.loads(l)["market_id"] for l in open(hp)}
todo = [m for m in sel if m["id"] not in done]
with open(hp, "a") as f, ThreadPoolExecutor(6) as ex:
    for i, r in enumerate(ex.map(hist, todo)):
        if r is not None:
            f.write(json.dumps(r) + "\n")
        if i % 200 == 0:
            print("hist", i, len(todo), flush=True)
print("done", flush=True)
