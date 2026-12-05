"""The Test B pipeline for another end-date window (a method check on a period the dataset also covers): gamma's
closed markets with $50k+ traded, the same filter, Haiku labels (PR 53's rubric) and CLOB daily prices.
Usage: python -I fetch_check.py OUTDIR START END   (dates YYYY-MM-DD; markets whose end date falls in [START, END))"""
import ast, json, re, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
out = Path(sys.argv[1])
dl = out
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
    t = datetime.fromisoformat(sys.argv[2]).replace(tzinfo=timezone.utc)
    end = datetime.fromisoformat(sys.argv[3]).replace(tzinfo=timezone.utc)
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


REPO = Path(__file__).resolve().parent.parent / "nothing_ever_happens" / "label.py"
consts = {n.targets[0].id: ast.literal_eval(n.value) for n in ast.parse(REPO.read_text()).body
          if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("RUBRIC", "HAIKU")}
RUBRIC, HAIKU = consts["RUBRIC"], consts["HAIKU"]

SKIP = re.compile(r"\bvs\.?\b|\bversus\b|\bup or down\b|\bO/U\b|\bover/under\b|\bspread\b|\bhigher or lower\b|"
                  r"\b(above|below|over|under|between)\b.*\bon (january|february|march|april|may|june|july|august|september|october|november|december)\b|"
                  r"\bpost \d+[-–]\d+ (tweets|posts)\b|\bpost \d+\+ (tweets|posts)\b|\bhighest temperature\b|\blowest temperature\b|"
                  r"\btemperature in\b", re.I)
mk = [json.loads(l) for l in open(dl / "markets.jsonl")]
cand = [m for m in mk if not m.get("sportsMarketType") and not m.get("gameStartTime") and not SKIP.search(m.get("question", ""))
        and m.get("clobTokenIds") and json.loads(m.get("outcomes") or "[]") == ["Yes", "No"]]
print("markets", len(mk), "candidates", len(cand), flush=True)
(dl / "cand.json").write_text(json.dumps([{k: m.get(k) for k in ("id", "question", "slug", "endDate", "startDate", "closedTime",
    "outcomePrices", "clobTokenIds", "negRisk", "volumeNum", "events", "umaResolutionStatus", "feesEnabled", "feeSchedule")} for m in cand]))
# the pre-registered regex universe, as fetch_fresh.py builds it (e9_testb.py reports it next to the Haiku labels)
MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
DEAD = re.compile(rf"\b(by|before)\b|\bin ({MONTHS})\b|\bin 20\d\d\b|\bby (the )?end of\b|\bthis (week|month|year)\b|\beoy\b", re.I)
GAME = re.compile(r"\bvs\.?\b|\bup or down\b|\bO/U\b|\bspread\b|\bwin on\b|\bhigher or lower\b", re.I)
(dl / "deadline_markets.json").write_text(json.dumps(
    [m for m in mk if DEAD.search(m.get("question", "")) and not GAME.search(m.get("question", ""))]))


def _unused_get(url, tries=5):
    for k in range(tries):
        r = subprocess.run(["curl", "-s", "-m", "60", "--compressed", url], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip()[:1] in "[{":
            try:
                return json.loads(r.stdout)
            except json.JSONDecodeError:
                pass
        time.sleep(1.5 * 2 ** k)
    return None


def hist(m):
    tok = json.loads(m["clobTokenIds"])[0]
    d = get(f"https://clob.polymarket.com/prices-history?market={tok}&interval=max&fidelity=1440")
    return {"market_id": m["id"], "h": (d or {}).get("history"), "ok": d is not None}


def run_hist():
    hp = dl / "hist2.jsonl"
    done = {json.loads(l)["market_id"] for l in open(hp)} if hp.exists() else set()
    todo = [m for m in cand if m["id"] not in done]
    with open(hp, "a") as f, ThreadPoolExecutor(6) as ex:
        for i, r in enumerate(ex.map(hist, todo)):
            f.write(json.dumps(r) + "\n")
            if i % 500 == 0:
                print("hist", i, len(todo), flush=True)
    print("hist done", flush=True)


_lock = threading.Lock()


def call(items):
    prompt = "\n".join(json.dumps(it, ensure_ascii=False) for it in items)
    cmd = ["claude", "-p", "--model", HAIKU, "--tools", "", "--strict-mcp-config", "--setting-sources", "",
           "--system-prompt", RUBRIC, "--output-format", "json", prompt]
    for attempt in range(4):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=600, cwd="/tmp")
            d = json.loads(out.stdout)
            used = list((d.get("modelUsage") or {}).keys())
            if d.get("is_error") or used != [HAIKU]:
                raise RuntimeError(f"error or wrong model: {used}")
            rows = []
            for line in (d.get("result") or "").splitlines():
                line = line.strip().strip(",")
                if line.startswith("{"):
                    try:
                        rows.append(json.loads(line))
                    except ValueError:
                        pass
            return rows, d.get("total_cost_usd") or 0.0
        except Exception as e:  # noqa: BLE001
            print("retry", attempt, str(e)[:120], flush=True)
            time.sleep(5 + 10 * attempt)
    return [], 0.0


def run_labels():
    out = dl / "labels_b.jsonl"
    done = {json.loads(l)["id"] for l in open(out)} if out.exists() else set()
    items = [{"id": m["id"], "question": m["question"], "outcomes": ["Yes", "No"], "opened": (m.get("startDate") or "")[:10],
              "closes": (m.get("endDate") or "")[:10]} for m in cand if m["id"] not in done]
    batches = [items[k:k + 40] for k in range(0, len(items), 40)]
    cost = [0.0]

    def one(b):
        rows, c = call(b)
        ids = {it["id"] for it in b}
        with _lock, open(out, "a") as f:
            for r in rows:
                if isinstance(r, dict) and r.get("id") in ids:
                    f.write(json.dumps({"id": r["id"], "kind": r.get("kind"), "nothing": r.get("nothing"), "conf": r.get("conf")}) + "\n")
            cost[0] += c
        return len(rows)

    n = 0
    with ThreadPoolExecutor(4) as ex:
        for k, got in enumerate(ex.map(one, batches)):
            n += got
            if k % 10 == 0:
                print(f"labels batch {k + 1}/{len(batches)}: {n} (${cost[0]:.2f})", flush=True)
    print(f"labels done {n} (${cost[0]:.2f})", flush=True)


t = threading.Thread(target=run_hist)
t.start()
run_labels()
t.join()
print("all done", flush=True)
