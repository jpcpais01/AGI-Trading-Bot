"""Hourly Yes prices (Polymarket CLOB prices-history, fidelity 60) for every crypto touch market whose window reaches
into 2026, fetched with curl (its own client name). Usage: python -I fetch_hist.py <touch_events.jsonl> <out.jsonl>"""
import json, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import wide as W  # noqa: E402

T0 = 1767225600                                      # 2026-01-01
NOW = int(time.time())


def tokens(path):
    tok = {}
    for line in open(path):
        e = json.loads(line)
        for m in e.get("markets", []):
            try:
                tok[str(m["id"])] = json.loads(m.get("clobTokenIds") or "[]")[0]
            except (ValueError, IndexError):
                pass
    return tok


def get(args):
    mid, tok, s, e = args
    url = f"https://clob.polymarket.com/prices-history?market={tok}&startTs={s}&endTs={e}&fidelity=60"
    for k in range(4):
        out = subprocess.run(["curl", "-s", "-m", "30", url], capture_output=True, text=True).stdout
        try:
            return {"market_id": mid, "h": [(x["t"], x["p"]) for x in json.loads(out).get("history", [])]}
        except (ValueError, AttributeError, KeyError, TypeError):
            time.sleep(2 ** k)
    return {"market_id": mid, "h": None}


def main():
    mk = W.markets(Path(sys.argv[1]))
    tok = tokens(sys.argv[1])
    mk = mk[mk.end_ts >= T0]
    jobs = [(r.market_id, tok[r.market_id], int(max(r.w0, T0) - 3600), int(min(r.end_ts, NOW))) for r in mk.itertuples() if r.market_id in tok]
    print(f"{len(jobs)} markets", flush=True)
    n, t0 = 0, time.time()
    with open(sys.argv[2], "w") as out, ThreadPoolExecutor(8) as ex:
        for res in ex.map(get, jobs):
            out.write(json.dumps(res) + "\n")
            n += 1
            if n % 1000 == 0:
                print(f"{n} done ({time.time() - t0:.0f}s)", flush=True)
    print("finished", n, flush=True)


if __name__ == "__main__":
    main()
