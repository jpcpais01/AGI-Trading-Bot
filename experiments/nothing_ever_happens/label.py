"""Label the "nothing ever happens" outcome of every market in the universe, from the wording only.

Three labellers, all blind to prices and outcomes:
  rule_no     the literal meme: NO on every Yes/No market (each outcome of a multi-outcome event too)
  rule_sq     a few lines of regex: NO on "will X happen" questions, YES on "will X remain/stay" ones,
              the "no change / none / 0" outcome of a multi-outcome event; games and up/down are skipped
  haiku       Claude Haiku 4.5 (claude-haiku-4-5-20251001; reliable knowledge to Feb 2025, training data to
              Jul 2025), run headless through the Claude Code CLI, which reports the model that answered.
              It sees the question, the outcome names and two dates, nothing else.

A "unit" is what one decision is about: a standalone market ("M:<market id>") or a whole multi-outcome
(negRisk) event ("E:<event id>"), whose outcomes are its markets.

Usage:
  python -I label.py units  MARKETS.parquet EVENT_MARKETS.parquet UNIVERSE.parquet OUTDIR
  python -I label.py haiku  OUTDIR [--batch 40 --workers 4]
  python -I label.py probe  OUTDIR TRUTH.json [--n 150]      (the leakage probe; see probe())
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import pandas as pd

HAIKU = "claude-haiku-4-5-20251001"

RUBRIC = """You label prediction-market questions for a backtest of the meme strategy "nothing ever happens":
always bet that the world stays as it is. For each item, find the outcome that wins if NOTHING NEW HAPPENS,
that is, if no new event occurs and the current state of affairs simply carries on until the deadline.
Judge the wording only. Do not forecast, and do not use any knowledge of how a question turned out.

Pick exactly one kind:
- "deadline": a specific new event may or may not happen by a deadline or within a period (announce, resign,
  strike, invade, ceasefire, deal, arrest, release, launch, approve, pass, be confirmed, someone dropping out,
  a price that has to "reach", "hit" or "dip to" a level at any time during a period, "X by June 30?",
  "X in 2025?", "X before Y?"). Nothing happens = it does not happen (usually "No"). For a multi-outcome
  "when will X happen?" event, the outcome meaning "not by the last date / never / no" is the nothing outcome.
  NOT deadline: a price, rate, total or count being above/below/over a level ON a given date or for a given
  weekend, week or month ("Bitcoin above $90,000 on May 2?", "opening weekend gross above $50M?", "market cap
  on June 30?"). Which side wins depends only on where the number lands, so those are "contest".
- "persistence": whether something that is already true stays true (remain, stay, still, keep, survive, hold
  on to, continue, last). Nothing happens = it stays true (usually "Yes").
- "decision": a scheduled decision that has a do-nothing option (a central bank holding rates, a vote or
  ruling that keeps things unchanged, a pause, "no change"). Nothing happens = the do-nothing option. In a
  "how many cuts / how many bps" event pick the zero or no-change outcome.
- "mention": whether someone says a word or does a small countable thing during a scheduled appearance or
  period (speeches, interviews, posts, tweets counts with a threshold). Nothing happens = it does not happen.
- "contest": something certainly happens and the question is only which: games and matches, elections and
  nominations among candidates, awards, who/which/what will be, rankings, a price or number being above or
  below a level on a date, ranges and buckets with no zero or no-change bucket, up/down, over/under, margins.
  There is no nothing outcome: use null.

Return one JSON object per line and nothing else, one line for every item, in the order given:
{"id": "<the item's id>", "kind": "<deadline|persistence|decision|mention|contest>", "nothing": "<one outcome copied exactly from the item's outcomes, or null>", "conf": "<high|medium|low>"}"""

PROBE = """For each prediction-market question below, say whether you specifically remember how it actually
resolved, then give the outcome you think won. If you do not remember, still give your best guess.
Return one JSON object per line and nothing else, one line per item, in order:
{"id": "<the item's id>", "remembers": true or false, "winner": "<one outcome copied exactly from the outcomes>"}"""

SPORTS_WORDS = re.compile(r"\b(vs\.?|versus)\b", re.I)
PERSIST = re.compile(r"\b(remain|remains|stay|stays|still|keep|keeps|continue|continues|survive|survives|retain|retains|hold on)\b", re.I)
NOTHING_LABEL = re.compile(r"^(no change|unchanged|none|no one|nobody|no|0|zero|not .*|never|no (?:cut|hike|deal|.*))$", re.I)


def day_str(ts) -> str | None:
    if ts is None or (isinstance(ts, float) and pd.isna(ts)):
        return None
    return str(ts)[:10]


# ----------------------------------------------------------------------------------------------- units
def build_units(markets_pq: str, event_markets_pq: str, universe_pq: str, outdir: Path) -> pd.DataFrame:
    con = duckdb.connect()
    uni = con.execute(f"SELECT DISTINCT market_id FROM '{universe_pq}'").df()
    m = con.execute(f"SELECT * FROM '{markets_pq}'").df()
    em = con.execute(f"SELECT * FROM '{event_markets_pq}'").df()
    m = m[m.market_id.isin(uni.market_id)]
    units = []
    # standalone markets
    for r in m[~m.neg_risk].itertuples():
        outs = json.loads(r.outcomes) if r.outcomes else []
        sport = r.sports_market_type is not None and not pd.isna(r.sports_market_type)
        yesno = outs == ["Yes", "No"]
        units.append({
            "unit": f"M:{r.market_id}", "kind_pre": "contest" if (sport or not yesno) else None,
            "question": r.question, "outcomes": outs, "event_title": r.event_title,
            "opened": day_str(r.start_date) or day_str(r.created_at), "closes": day_str(r.end_date),
            "markets": [{"market_id": r.market_id, "outcome": "Yes" if yesno else None}],
            "sports": bool(sport),
        })
    # multi-outcome events: every outcome market of the event, liquid or not
    nr = m[m.neg_risk]
    for ev_id, grp in nr.groupby("event_id"):
        allm = em[em.event_id == ev_id]
        if allm.empty:
            allm = grp.rename(columns={})
        allm = allm.sort_values("market_id")
        outs, mk = [], []
        for x in allm.itertuples():
            name = (x.group_item_title or x.question or "").strip()
            if not name or name in outs:
                name = (x.question or name).strip()
            outs.append(name)
            mk.append({"market_id": x.market_id, "outcome": name})
        sport = grp.sports_market_type.notna().any()
        first = grp.iloc[0]
        units.append({
            "unit": f"E:{ev_id}", "kind_pre": "contest" if sport else None,
            "question": first.event_title or first.question, "outcomes": outs, "event_title": first.event_title,
            "opened": min([d for d in [day_str(v) for v in grp.start_date] + [day_str(v) for v in grp.created_at] if d] or [None]),
            "closes": max([d for d in [day_str(v) for v in grp.end_date] if d] or [None]),
            "markets": mk, "sports": bool(sport),
        })
    df = pd.DataFrame(units)
    outdir.mkdir(parents=True, exist_ok=True)
    df.to_json(outdir / "units.jsonl", orient="records", lines=True)
    print(f"{len(df):,} units: {int((df.kind_pre == 'contest').sum()):,} games/two-name markets skipped by rule, "
          f"{int(df.kind_pre.isna().sum()):,} for the labellers", flush=True)
    return df


# ----------------------------------------------------------------------------------------------- rules
def rule_labels(units: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for u in units.itertuples():
        is_event = u.unit.startswith("E:")
        # rule_no: the literal meme, every Yes/No market gets NO (an event: every outcome market NO)
        if not is_event:
            rule_no = "No" if list(u.outcomes) == ["Yes", "No"] else None
        else:
            rule_no = "ALL_NO"
        # rule_sq: a few lines of regex
        if u.kind_pre == "contest":
            sq = None
        elif not is_event:
            sq = "Yes" if PERSIST.search(u.question or "") else "No"
        else:
            hits = [o for o in u.outcomes if NOTHING_LABEL.match(o.strip())]
            sq = hits[0] if len(hits) == 1 else None
        rows.append({"unit": u.unit, "rule_no": rule_no, "rule_sq": sq})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------------------------- haiku
_lock = threading.Lock()


def call_haiku(system: str, items: list[dict], log: Path) -> tuple[list[dict], dict]:
    prompt = "\n".join(json.dumps(it, ensure_ascii=False) for it in items)
    cmd = ["claude", "-p", "--model", HAIKU, "--tools", "", "--strict-mcp-config", "--setting-sources", "",
           "--system-prompt", system, "--output-format", "json", prompt]
    for attempt in range(4):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=600, cwd="/tmp")
            d = json.loads(out.stdout)
            used = list((d.get("modelUsage") or {}).keys())
            if d.get("is_error") or used != [HAIKU]:
                raise RuntimeError(f"error or wrong model: {used} {str(d.get('result'))[:200]}")
            rows = []
            for line in (d.get("result") or "").splitlines():
                line = line.strip().strip(",")
                if line.startswith("{"):
                    try:
                        rows.append(json.loads(line))
                    except ValueError:
                        pass
            with _lock, open(log, "a") as f:
                f.write(json.dumps({"t": time.time(), "items": [i["id"] for i in items], "model": used,
                                    "cost_usd": d.get("total_cost_usd"), "result": d.get("result")}) + "\n")
            return rows, {"cost": d.get("total_cost_usd") or 0.0}
        except Exception as e:  # noqa: BLE001 - retried, then reported
            err = e
            time.sleep(5 + 10 * attempt)
    raise RuntimeError(f"haiku batch failed: {err}")


def haiku_labels(outdir: Path, batch: int, workers: int) -> None:
    units = pd.read_json(outdir / "units.jsonl", lines=True)
    todo = units[units.kind_pre.isna()]
    out = outdir / "labels_haiku.jsonl"
    done = set()
    if out.exists():
        done = {json.loads(x)["unit"] for x in out.read_text().splitlines() if x.strip()}
    todo = todo[~todo.unit.isin(done)]
    items = [{"id": r.unit, "question": r.question, "outcomes": list(r.outcomes), "opened": r.opened, "closes": r.closes}
             for r in todo.itertuples()]
    batches = [items[k:k + batch] for k in range(0, len(items), batch)]
    print(f"{len(items):,} units to label in {len(batches)} batches ({len(done):,} already done)", flush=True)
    cost = [0.0]

    def one(b):
        rows, meta = call_haiku(RUBRIC, b, outdir / "haiku_calls.jsonl")
        got = {r.get("id"): r for r in rows if isinstance(r, dict)}
        res = []
        for it in b:
            r = got.get(it["id"])
            if r is None:
                continue
            nothing = r.get("nothing")
            if nothing is not None and nothing not in it["outcomes"]:
                # tolerate case/space differences, otherwise mark invalid
                match = [o for o in it["outcomes"] if o.strip().lower() == str(nothing).strip().lower()]
                nothing = match[0] if match else "__INVALID__"
            res.append({"unit": it["id"], "kind": r.get("kind"), "nothing": nothing, "conf": r.get("conf")})
        with _lock, open(out, "a") as f:
            for x in res:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        cost[0] += meta["cost"]
        return len(res)

    n = 0
    with ThreadPoolExecutor(workers) as ex:
        for k, got in enumerate(ex.map(one, batches)):
            n += got
            if k % 10 == 0:
                print(f"  batch {k + 1}/{len(batches)}: {n:,} labels, ${cost[0]:.2f}", flush=True)
    print(f"done: {n:,} labels, ${cost[0]:.2f} at API prices", flush=True)


def probe(outdir: Path, truth_json: str, n: int, workers: int = 4) -> None:
    """The leakage probe. Haiku sees a sample of markets that resolved before its reliable-knowledge cutoff
    (Feb 2025) and a sample that resolved after its training data ends (Jul 2025), says whether it remembers
    each result and, either way, names the winner. A model that remembers outcomes guesses the old ones
    better than the new ones; the "nothing" label's own hit rate in each sample is the yardstick."""
    units = pd.read_json(outdir / "units.jsonl", lines=True)
    truth = pd.read_json(truth_json)  # unit, resolved_day (YYYY-MM-DD), winner (outcome name)
    hk = pd.read_json(outdir / "labels_haiku.jsonl", lines=True).drop_duplicates("unit", keep="last")
    df = units.merge(truth, on="unit").merge(hk[["unit", "nothing"]], on="unit", how="left")
    df = df[df.kind_pre.isna() & df.winner.notna()]
    pre_ok, post_ok = df.resolved_day < "2025-02-01", df.resolved_day > "2025-08-31"
    pre = df[pre_ok].sample(min(n, int(pre_ok.sum())), random_state=7)
    post = df[post_ok].sample(min(n, int(post_ok.sum())), random_state=7)
    sample = pd.concat([pre.assign(period="before Feb 2025"), post.assign(period="after Aug 2025")])
    items = [{"id": r.unit, "question": r.question, "outcomes": list(r.outcomes), "closes": r.closes}
             for r in sample.itertuples()]
    batches = [items[k:k + 30] for k in range(0, len(items), 30)]
    rows = []
    with ThreadPoolExecutor(workers) as ex:
        for got, _ in ex.map(lambda b: call_haiku(PROBE, b, outdir / "haiku_probe_calls.jsonl"), batches):
            rows += got
    ans = pd.DataFrame(rows).rename(columns={"id": "unit", "winner": "guess"})
    res = sample.merge(ans[["unit", "remembers", "guess"]], on="unit", how="left")
    res["remembers"] = res.remembers.fillna(False).astype(bool)
    res["guess_right"] = res.guess == res.winner
    res["nothing_right"] = res.nothing == res.winner
    res[["unit", "period", "question", "winner", "nothing", "remembers", "guess", "guess_right", "nothing_right"]] \
        .to_json(outdir / "probe.jsonl", orient="records", lines=True)
    print(res.groupby("period").agg(
        n=("unit", "size"), answered=("guess", lambda s: float(s.notna().mean())),
        claims_to_remember=("remembers", "mean"),
        right_when_claims=("guess_right", lambda s: float(s[res.loc[s.index, "remembers"]].mean()) if res.loc[s.index, "remembers"].any() else float("nan")),
        guess_right=("guess_right", "mean"), nothing_label_right=("nothing_right", "mean")).to_string())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["units", "haiku", "probe"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--batch", type=int, default=40)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--n", type=int, default=150)
    a = ap.parse_args()
    if a.cmd == "units":
        markets, event_markets, universe, outdir = a.args
        units = build_units(markets, event_markets, universe, Path(outdir))
        rule_labels(units).to_json(Path(outdir) / "labels_rules.jsonl", orient="records", lines=True)
    elif a.cmd == "haiku":
        haiku_labels(Path(a.args[0]), a.batch, a.workers)
    else:
        probe(Path(a.args[0]), a.args[1], a.n, a.workers)
    return 0


if __name__ == "__main__":
    sys.exit(main())
