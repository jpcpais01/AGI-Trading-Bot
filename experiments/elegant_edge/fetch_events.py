"""Test B: the size N (number of markets) of each negRisk event among the fresh candidates (gamma /events/{id}).
Usage: python -I fetch_events.py DLDIR OUTDIR"""
import json, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
dl, out = Path(sys.argv[1]), Path(sys.argv[2])
cand = json.load(open(dl / "cand.json"))
ids = sorted({(m.get("events") or [{}])[0].get("id") for m in cand if m.get("negRisk")} - {None})


def get(eid):
    for k in range(5):
        r = subprocess.run(["curl", "-s", "-m", "60", "--compressed", f"https://gamma-api.polymarket.com/events/{eid}"], capture_output=True, text=True)
        try:
            d = json.loads(r.stdout)
            ms = d.get("markets") or []
            return {"event_id": eid, "n": len(ms), "n_active_at_end": None, "neg_risk": d.get("negRisk"), "title": d.get("title"),
                    "market_ids": [m.get("id") for m in ms]}
        except Exception:  # noqa: BLE001
            time.sleep(1.5 * 2 ** k)
    return {"event_id": eid, "n": None}


with open(out / "event_sizes.jsonl", "w") as f, ThreadPoolExecutor(6) as ex:
    for r in ex.map(get, ids):
        f.write(json.dumps(r) + "\n")
print("done", len(ids))
