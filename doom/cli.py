"""The doomsday strategy's command line (doom/README.md). Paper only: it never places an order.

  python -m doom scan               read every open market and list the ones no AI pass has judged (the inbox)
  python -m doom rules ID [ID ...]  a market's rules and clarifications, as the AI pass must read them
  python -m doom judge --file F     record the AI pass's verdicts (--rest-not "why": the rest of the inbox is NOT)
  python -m doom pick [--record]    price every DOOM market on its live book; --record books the paper buys
  python -m doom status             mark the paper book, settle what resolved, print NAV and the expected yield
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
import re
import sys
import textwrap
import time
from collections import defaultdict
from pathlib import Path

from doom import core
from poly import scan

ROOT = Path(__file__).resolve().parent.parent
JOURNAL = Path(os.environ.get("DOOM_JOURNAL", ROOT / "doom_journal"))
VERDICTS = JOURNAL / "verdicts.tsv"   # the AI pass's verdicts: every DOOM, and every NOT it gave a reason for
STATE = JOURNAL / "state.json"        # read_through: the scan time of the last pass that read its whole inbox
BOOK = JOURNAL / "book.jsonl"         # the paper book: buys and settlements, append-only
RUNS = JOURNAL / "runs"               # one report per run
CACHE = JOURNAL / "cache"             # the latest scan and its inbox (not in git: `scan` rebuilds them)
SCAN = CACHE / "scan.json.gz"
INBOX = CACHE / "inbox.md"
FIELDS = ("market", "event", "verdict", "doom", "world", "rules", "at", "why", "question")
SLACK = 6 * 3600     # a market opened up to 6 hours before the last pass's scan is read again, in case it was missed
NET = re.compile(r"nuclear|\bnukes?\b|atomic|detonat|invade|invasion|\bwar\b|world war|ww3|civil war|\bcoup\b|"
                 r"insurrection|martial law|annex|military action|clash|\bnato\b|article 5|taiwan|north korea|"
                 r"jesus christ|second coming|rapture|apocalyp|armageddon|doomsday clock|end of the world|extinct|"
                 r"asteroid|meteor|pandemic|outbreak|h5n1|bioweapon|superintelligen|\bagi\b|takeover|\baliens?\b",
                 re.I)                # a reading aid that puts these first in the inbox, never a filter
BACKGROUND = ("sports", "esports", "crypto")    # lanes read last, an event a line


def now_iso(t: float | None = None) -> str:
    return scan.iso(time.time() if t is None else t)


def rules_hash(m: dict) -> str:
    """A fingerprint of a market's rules: a changed rule puts the market back in the inbox."""
    text = f"{m.get('question') or ''}\n{m.get('description') or ''}\n{m.get('resolutionSource') or ''}"
    return hashlib.sha1(text.encode()).hexdigest()[:10]


# ---------------------------------------------------------------- the network (tests replace these three)

def fetch_events() -> list[dict]:
    """Every open event with its markets, through Gamma's keyset pages (offsets stop at ~2,000)."""
    out: list[dict] = []
    cursor = None
    while True:
        params = {"active": "true", "closed": "false", "limit": 100}
        if cursor:
            params["after_cursor"] = cursor
        for attempt in range(5):
            try:
                page = scan._get(f"{scan.C.GAMMA}/events/keyset", params)
                break
            except Exception:
                if attempt == 4:
                    raise
                time.sleep(2 + 3 * attempt)
        events = page.get("events") or []
        out += events
        cursor = page.get("next_cursor")
        if not events or not cursor:
            return out


def _retry(fn, *args, tries: int = 4):
    """A dropped connection is retried with a growing pause (2, 5, 8 s), then raised."""
    for attempt in range(tries):
        try:
            return fn(*args)
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(2 + 3 * attempt)


def fetch_market(market_id: str) -> dict:
    return _retry(scan.fetch_market, market_id)


def fetch_book(token_id: str) -> dict:
    return _retry(scan.fetch_book, token_id)


# ---------------------------------------------------------------- the scan and the inbox

def candidates(events: list[dict], now: float) -> tuple[list[dict], dict]:
    """The open markets due within the horizon, weather left out (João, 2026-12-06), one row each."""
    rows, counts = [], {"events": len(events), "markets": 0, "weather": 0, "outside": 0}
    for e in events:
        head = {k: v for k, v in e.items() if k != "markets"}
        for m in e.get("markets") or []:
            if m.get("closed") or not m.get("active", True):
                continue
            counts["markets"] += 1
            m = dict(m, events=[head])
            if scan.weather(m):
                counts["weather"] += 1
                continue
            d = scan.due(m, now)
            days = (d - now) / 86400 if d else None
            if days is None or not core.HORIZON[0] <= days <= core.HORIZON[1]:
                counts["outside"] += 1
                continue
            text = f"{m.get('question') or ''} {e.get('title') or ''}"
            fresh = max([t for t in (scan._time(m.get(k)) for k in ("createdAt", "startDate",
                                                                    "acceptingOrdersTimestamp")) if t] or [now])
            rows.append({"market": str(m.get("id")), "event": str(e.get("id")), "title": e.get("title") or "",
                         "fresh": scan.iso(fresh),
                         "question": m.get("question") or "", "item": m.get("groupItemTitle") or "",
                         "due": scan.iso(d), "days": round(days, 2), "lane": scan.lane(m),
                         "vol7": float(e.get("volume1wk") or 0), "liq": float(e.get("liquidity") or 0),
                         "rules": rules_hash(m), "net": bool(NET.search(text))})
    return rows, counts


def load_scan() -> dict:
    if not SCAN.exists():
        sys.exit("No scan yet: run `python -m doom scan` first.")
    return json.load(gzip.open(SCAN, "rt"))


def load_verdicts() -> dict[str, dict]:
    if not VERDICTS.exists():
        return {}
    return {r["market"]: r for r in csv.DictReader(open(VERDICTS, newline=""), delimiter="\t")}


def save_verdicts(verdicts: dict[str, dict]) -> None:
    """DOOM first, then the NOTs with their reasons. The rest of what a pass read is not stored: `read_through`
    (state.json) says up to when the whole universe was read."""
    keep = sorted(verdicts.values(), key=lambda r: (r["verdict"] != "DOOM", r.get("doom") or "", r.get("question")
                                                    or "", int(r["market"])))
    JOURNAL.mkdir(parents=True, exist_ok=True)
    with open(VERDICTS, "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in keep:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def read_through() -> float | None:
    if not STATE.exists():
        return None
    return scan._time(json.loads(STATE.read_text()).get("read_through"))


def inbox_rows(rows: list[dict], verdicts: dict[str, dict], through: float | None) -> list[dict]:
    """The markets the AI pass still has to read: everything until a first pass has read the whole universe; then
    only the markets opened since (6 hours of slack), the ones that came inside the six-month horizon since, and
    the ones whose verdict was given under rules that have changed."""
    out = []
    for r in rows:
        v = verdicts.get(r["market"])
        if v is not None:
            if v.get("rules") and v["rules"] != r["rules"]:
                out.append(dict(r, changed=True))
            continue
        due = scan._time(r["due"])
        if (through is None or scan._time(r["fresh"]) > through - SLACK
                or (due - through) / 86400 > core.HORIZON[1]):
            out.append(dict(r, changed=False))
    return out


def write_inbox(todo: list[dict], at: str) -> str:
    """The reading list: catastrophe words first (a market a line), then every other event, soonest due first and
    the busiest first within a day, the sports, esports and crypto lanes last (an event a line)."""
    by_event: dict[str, list[dict]] = defaultdict(list)
    for r in todo:
        by_event[r["event"]].append(r)

    def key(rs: list[dict]) -> tuple:
        return (rs[0]["lane"] in BACKGROUND, min(r["days"] for r in rs) // 1, -rs[0]["vol7"])

    lines = [f"# Doom inbox: {len(todo)} markets in {len(by_event)} events to read (scan {at})", "",
             "Read every line. A market is DOOM only if the side we would buy can lose only in a world-scale "
             "catastrophe, by its rules (doom/README.md, \"What counts\"). `python -m doom rules <id>` prints a "
             "market's rules. Then `python -m doom judge --file <verdicts.tsv> --rest-not \"<why>\"`.", ""]
    flagged = [r for r in todo if r["net"]]
    lines += [f"## Catastrophe words first ({len(flagged)} markets)", ""]
    for r in sorted(flagged, key=lambda r: (r["days"], -r["vol7"])):
        mark = " RULES CHANGED" if r["changed"] else ""
        lines.append(f"- M{r['market']} (E{r['event']}) due {r['due'][:10]} ({r['days']:.0f}d) "
                     f"[{r['lane']}] {r['question']}{mark}")
    lines += ["", f"## Every event, soonest due first ({len(by_event)} events)", ""]
    for ev, rs in sorted(by_event.items(), key=lambda kv: key(kv[1])):
        rs.sort(key=lambda r: (r["days"], scan.natural(r["item"] or r["question"])))
        head = (f"- E{ev} [{rs[0]['lane']}] {rs[0]['title']} · {len(rs)} due {rs[0]['due'][:10]}"
                + (f" to {rs[-1]['due'][:10]}" if rs[-1]["due"][:10] != rs[0]["due"][:10] else "")
                + f" · vol7 ${rs[0]['vol7']:,.0f}")
        if rs[0]["lane"] in BACKGROUND:
            pass                                             # a game, a match or a price: its title is enough
        elif len(rs) == 1 and rs[0]["question"] != rs[0]["title"]:
            head += f" · M{rs[0]['market']} {rs[0]['question']}"
        elif len(rs) > 1:
            items = " · ".join(f"M{r['market']} {r['item'] or r['question']}" for r in rs)
            head += "\n" + textwrap.indent(textwrap.fill(items, 150), "    ")
        else:
            head += f" · M{rs[0]['market']}"
        if any(r["changed"] for r in rs):
            head += "  (RULES CHANGED)"
        lines.append(head)
    CACHE.mkdir(parents=True, exist_ok=True)
    INBOX.write_text("\n".join(lines) + "\n")
    return str(INBOX)


def cmd_scan(args) -> None:
    now = time.time()
    t0 = time.time()
    events = fetch_events()
    rows, counts = candidates(events, now)
    CACHE.mkdir(parents=True, exist_ok=True)
    with gzip.open(SCAN, "wt") as f:
        json.dump({"at": now_iso(now), "counts": counts, "rows": rows}, f)
    verdicts = load_verdicts()
    todo = inbox_rows(rows, verdicts, read_through())
    path = write_inbox(todo, now_iso(now))
    doom = [r for r in rows if verdicts.get(r["market"], {}).get("verdict") == "DOOM"]
    print(f"Scanned {counts['events']:,} open events, {counts['markets']:,} open markets in {time.time() - t0:.0f}s: "
          f"{len(rows):,} due in {core.HORIZON[0]}-{core.HORIZON[1]} days ({counts['weather']:,} weather left out, "
          f"{counts['outside']:,} outside the horizon).")
    print(f"Read before: {len(rows) - len(todo):,} ({len(doom)} DOOM). To read: {len(todo):,} markets "
          f"({sum(r['changed'] for r in todo)} with changed rules), {sum(r['net'] for r in todo)} with catastrophe "
          f"words. Inbox: {path}")


def cmd_rules(args) -> None:
    for mid in args.ids:
        mid = mid.lstrip("Mm")
        m = fetch_market(mid)
        d = scan.due(m)
        print("=" * 100)
        print(f"M{m.get('id')} {m.get('question')}")
        print(f"outcomes {m.get('outcomes')} · end {m.get('endDate')} · due {scan.iso(d) if d else None} · "
              f"fee {m.get('feeType') or 'none'} · closed {m.get('closed')}")
        print(f"resolution source: {m.get('resolutionSource') or '-'}")
        print(textwrap.fill(m.get("description") or "", 120))
        for c in scan.fetch_clarifications(mid):
            print(f"CLARIFICATION {c}")


def cmd_judge(args) -> None:
    verdicts = load_verdicts()
    snap = load_scan() if (args.rest_not or args.file) else {"rows": []}
    rows = {r["market"]: r for r in snap["rows"]}
    by_event: dict[str, list[str]] = defaultdict(list)
    for r in snap["rows"]:
        by_event[r["event"]].append(r["market"])
    at = now_iso()
    n = {"DOOM": 0, "NOT": 0}
    for line in (open(args.file).read().splitlines() if args.file else []):
        if not line.strip() or line.startswith("#"):
            continue
        parts = (line.split("\t") + [""] * 5)[:5]
        ident, verdict, doom_key, world, why = (p.strip() for p in parts)
        verdict = verdict.upper()
        if verdict not in ("DOOM", "NOT"):
            sys.exit(f"Bad verdict {verdict!r} in: {line}")
        if not why or (verdict == "DOOM" and not doom_key):
            sys.exit(f"Every verdict needs its reason, and a DOOM its doomsday key: {line}")
        world = world or "No"
        if world not in ("Yes", "No"):
            sys.exit(f"The world side is Yes or No: {line}")
        ids = by_event.get(ident[1:], []) if ident.upper().startswith("E") else [ident.lstrip("Mm")]
        if not ids:
            sys.exit(f"No market of {ident} in the latest scan: {line}")
        for mid in ids:
            r = rows.get(mid)
            if r is None and verdict == "DOOM":
                m = fetch_market(mid)
                r = {"event": "", "rules": rules_hash(m), "question": m.get("question") or ""}
            r = r or {"event": "", "rules": "", "question": ""}
            verdicts[mid] = {"market": mid, "event": r["event"], "verdict": verdict,
                             "doom": doom_key if verdict == "DOOM" else "", "world": world, "rules": r["rules"],
                             "at": at, "why": why, "question": r["question"]}
            n[verdict] += 1
    save_verdicts(verdicts)
    rest = 0
    if args.rest_not:
        rest = len(inbox_rows(snap["rows"], verdicts, read_through()))
        JOURNAL.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps({"read_through": snap["at"], "why": args.rest_not, "at": at}, indent=1) + "\n")
    print(f"Recorded {n['DOOM']} DOOM and {n['NOT']} NOT verdicts" + (f"; the other {rest:,} markets of the inbox "
          f"are NOT ({args.rest_not}): the universe is read through {snap['at']}" if args.rest_not else "")
          + f". {VERDICTS}")


# ---------------------------------------------------------------- the paper book

def read_book() -> list[dict]:
    if not BOOK.exists():
        return []
    return [json.loads(x) for x in BOOK.read_text().splitlines() if x.strip()]


def append_book(rows: list[dict]) -> None:
    JOURNAL.mkdir(parents=True, exist_ok=True)
    with open(BOOK, "a") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def positions(book: list[dict]) -> tuple[dict[str, dict], float]:
    """Open positions by market (shares, dollars at cost) and the cash left."""
    pos: dict[str, dict] = {}
    cash = core.NAV0
    for r in book:
        if r["kind"] == "buy":
            p = pos.setdefault(r["market"], {"market": r["market"], "question": r["question"], "doom": r["doom"],
                                             "side": r["side"], "token": r["token"], "due": r["due"], "shares": 0.0,
                                             "spent": 0.0, "first": r["at"]})
            p["shares"] += r["shares"]
            p["spent"] += r["spent"]
            p["due"] = r["due"]
            cash -= r["spent"]
        elif r["kind"] == "settle":
            cash += r["proceeds"]
            pos.pop(r["market"], None)
    return pos, cash


def world_token(m: dict, side: str) -> str | None:
    outs = [str(o).strip().lower() for o in scan._json_list(m.get("outcomes"))]
    toks = scan.tokens(m)
    if side.lower() in outs and len(toks) == len(outs):
        return toks[outs.index(side.lower())]
    return None


def price_market(v: dict, now: float) -> dict:
    """One DOOM market on its live book: the world side's ask, the most the hurdle lets us pay, what is on offer
    under it, and the gate's verdict."""
    m = fetch_market(v["market"])
    out = {"market": v["market"], "question": m.get("question") or v.get("question"), "doom": v["doom"],
           "side": v.get("world") or "No", "m": m}
    if m.get("closed") or not m.get("active", True):
        return dict(out, ok=False, why="closed")
    if rules_hash(m) != v.get("rules") and v.get("rules"):
        return dict(out, ok=False, why="its rules changed since the verdict: read them again (doom rules)")
    if not m.get("acceptingOrders", True):
        return dict(out, ok=False, why="not accepting orders")
    d = scan.due(m, now)
    if d is None:
        return dict(out, ok=False, why="no end date")
    days = (d - now) / 86400
    out.update(due=scan.iso(d), days=days)
    if not core.HORIZON[0] <= days <= core.HORIZON[1]:
        return dict(out, ok=False, why=core.check(1.0, 1.0, days)[1])     # no book to read: not ours yet, or too late
    tok = world_token(m, out["side"])
    if tok is None:
        return dict(out, ok=False, why=f"no {out['side']} token")
    q = scan.quote(m)
    rate, exp = q["fee_rate"], q["fee_exp"]
    book = fetch_book(tok)
    asks = sorted((float(a["price"]), float(a["size"])) for a in book["asks"])
    bids = sorted(((float(b["price"]), float(b["size"])) for b in book["bids"]), reverse=True)
    limit = core.max_price(days, rate, exp)
    out.update(token=tok, fee_rate=rate, fee_exp=exp, asks=asks,
               bid=bids[0][0] if bids else None, limit=limit, holding_rewards=bool(m.get("holdingRewardsEnabled")))
    if not asks:
        return dict(out, ok=False, ask=None, depth=0.0, why="no one is selling")
    ask = asks[0][0]
    unit = core.cost(ask, rate, exp)
    ok, why = core.check(ask, unit, days)
    depth = core.walk(asks, float("inf"), limit, rate, exp)["spent"]
    return dict(out, ok=ok and depth >= core.MIN_ORDER, why=why if depth >= core.MIN_ORDER or not ok else
                f"{why}, but under $1 on offer at or below {limit:.4f}", ask=ask, unit=unit,
                yield_=core.annual_yield(unit, days), depth=depth)


def cmd_pick(args) -> None:
    now = time.time()
    verdicts = [v for v in load_verdicts().values() if v["verdict"] == "DOOM"]
    if not verdicts:
        sys.exit("No DOOM verdicts yet: run `doom scan`, read the inbox, then `doom judge`.")
    book = read_book()
    pos, cash = positions(book)
    held = {k: p["spent"] for k, p in pos.items()}
    held_doom: dict[str, float] = defaultdict(float)
    for p in pos.values():
        held_doom[p["doom"]] += p["spent"]
    nav = cash + sum(p["spent"] for p in pos.values())          # at cost: the caps are on what we paid
    priced = [price_market(v, now) for v in verdicts]
    live = [p for p in priced if p.get("days") is not None and p["days"] <= core.HORIZON[1]]
    later = [p for p in priced if p not in live]
    alloc = core.allocate([p for p in live if p["ok"]], nav, cash, held, held_doom)
    stake = {c["market"]: dollars for c, dollars in alloc}
    buys = []
    print(f"Doomsday picks {now_iso(now)} · NAV ${nav:.2f} at cost · cash ${cash:.2f} · hurdle {core.HURDLE:.0%} a year "
          f"after costs · world side at {core.WORLD_MIN:.0%}+ · due in {core.HORIZON[0]}-{core.HORIZON[1]} days")
    print(f"{'market':58} {'side':4} {'ask':>6} {'max':>7} {'days':>5} {'yield':>7} {'on offer':>9} {'stake':>7}  verdict")
    for p in sorted(live, key=lambda p: (p["days"], -p.get("depth", 0))):
        dollars = stake.get(p["market"], 0.0)
        fill = core.walk(p["asks"], dollars, p["limit"], p["fee_rate"], p["fee_exp"]) if dollars else None
        verdict = ("BUY" if fill and fill["shares"] else "hold: at the caps" if p["ok"] else p["why"])
        if p["market"] in pos and not dollars:
            verdict = f"held ({pos[p['market']]['shares']:.1f} sh)" + ("" if p["ok"] else f"; now {p['why']}")
        print(f"{p['question'][:58]:58} {p['side']:4} {p.get('ask') or 0:6.3f} {p['limit']:7.4f} {p['days']:5.0f} "
              f"{p.get('yield_', 0):7.1%} {p.get('depth', 0):9,.0f} {dollars:7.2f}  {verdict}")
        if fill and fill["shares"]:
            buys.append({"kind": "buy", "at": now_iso(now), "market": p["market"], "question": p["question"],
                         "doom": p["doom"], "side": p["side"], "token": p["token"], "shares": round(fill["shares"], 4),
                         "spent": round(fill["spent"], 4), "unit_cost": round(fill["unit_cost"], 6),
                         "avg_price": round(fill["avg_price"], 6), "fee": round(fill["fee"], 6), "ask": p["ask"],
                         "limit": round(p["limit"], 6), "due": p["due"], "days": round(p["days"], 2),
                         "yield": round(core.annual_yield(fill["unit_cost"], p["days"]), 4),
                         "holding_rewards": p["holding_rewards"]})
    for p in later:
        print(f"{p['question'][:58]:58} {p['side']:4} {'':>6} {'':>7} {p.get('days') or 0:5.0f} {'':>7} {'':>9} "
              f"{0:7.2f}  {p['why']}")
    if not buys:
        print("Nothing to buy.")
    if args.record:
        append_book(buys)
        report(now, priced, buys)
    elif buys:
        print(f"Paper only: --record books these {len(buys)} buys.")


def near_misses(verdicts: dict[str, dict], since: float | None) -> list[str]:
    """The report's near-misses: every NOT verdict with a reason, a line per event and reason (a ladder of dates is
    one line), those judged after `since` (this run's scan) first. Nothing is cut: the list once stopped at 60 lines,
    alphabetically, and a ladder of 17 days hid every question starting with "Will"."""
    groups: dict[tuple[bool, str, str], list[str]] = defaultdict(list)
    for v in verdicts.values():
        if v["verdict"] == "NOT" and v.get("why"):
            new = since is not None and (scan._time(v.get("at")) or 0) > since
            groups[(new, v.get("event") or v["market"], v["why"])].append(v.get("question") or f"M{v['market']}")
    lines = []
    for new, head in ((True, "Judged this run"), (False, "Judged before")):
        rows = sorted(((sorted(qs, key=scan.natural), why) for (n, _, why), qs in groups.items() if n == new),
                      key=lambda r: scan.natural(r[0][0]))
        if rows:
            n = sum(len(qs) for qs, _ in rows)
            lines += [f"### {head} ({n} market{'' if n == 1 else 's'})", ""]
            lines += [f"- {qs[0]}" + (f" (and {len(qs) - 1} more like it)" if len(qs) > 1 else "") + f": {why}"
                      for qs, why in rows] + [""]
    return lines


def report(now: float, priced: list[dict], buys: list[dict]) -> None:
    """The run's report (doom_journal/runs/<date>.md): the picks, the doomsday markets passed over and why, the book."""
    book = read_book()
    pos, cash = positions(book)
    snap = json.load(gzip.open(SCAN, "rt")) if SCAN.exists() else {}
    verdicts = load_verdicts()
    near = near_misses(verdicts, scan._time(snap.get("at")))
    lines = [f"# Doomsday run {now_iso(now)[:16].replace('T', ' ')} UTC", ""]
    if snap:
        c = snap["counts"]
        lines += [f"Read {c['events']:,} open events ({c['markets']:,} markets); {len(snap['rows']):,} markets due in "
                  f"{core.HORIZON[0]}-{core.HORIZON[1]} days; {sum(v['verdict'] == 'DOOM' for v in verdicts.values())}"
                  f" judged DOOM. Scan {snap['at']}.", ""]
    lines += ["## The doomsday markets", "",
              "| market | world side | ask | max price | days to due | yield after costs | verdict |",
              "|---|---|---|---|---|---|---|"]
    for p in sorted(priced, key=lambda p: p.get("days") or 1e9):
        bought = next((b for b in buys if b["market"] == p["market"]), None)
        verdict = (f"BUY ${bought['spent']:.2f}: {bought['shares']:.1f} shares at {bought['unit_cost']:.4f}"
                   if bought else ("held" if p["market"] in pos else p["why"]))
        lines.append(f"| {p['question']} | {p['side']} | {p.get('ask') or '-'} | "
                     f"{p['limit']:.4f} | {p.get('days') or 0:.0f} | {p.get('yield_', 0):.1%} | {verdict} |"
                     if "limit" in p else f"| {p['question']} | {p['side']} | - | - | - | - | {p['why']} |")
    lines += ["", "## The book (paper, from $100)", "", "| market | shares | cost | pays if the world goes on | due |",
              "|---|---|---|---|---|"]
    for p in pos.values():
        lines.append(f"| {p['question']} | {p['shares']:.2f} | ${p['spent']:.2f} | ${p['shares']:.2f} | "
                     f"{p['due'][:10]} |")
    spent = sum(p["spent"] for p in pos.values())
    profit = sum(p["shares"] - p["spent"] for p in pos.values())
    lines += ["", f"Cash ${cash:.2f} · at cost ${spent:.2f} · if the world goes on: +${profit:.2f} "
              f"({profit / spent:.2%} on the money in, {book_yield(pos, now):.1%} a year)" if spent else
              f"Cash ${cash:.2f}, nothing held.", ""]
    if pos:                                                     # marked at the bids this pick just read
        bids = {p["market"]: p.get("bid") for p in priced}
        nav = cash + sum(p["shares"] * (bids.get(k) or p["spent"] / p["shares"]) for k, p in pos.items())
        lines += [f"Marked at the bid: NAV ${nav:.2f} ({nav / core.NAV0 - 1:+.2%} since the ${core.NAV0:.0f} start)"
                  + ("" if all(bids.get(k) for k in pos) else "; a market without a bid counts at cost") + ".", ""]
    if near:
        lines += ["## Looked like doomsdays, judged NOT", ""] + near
    RUNS.mkdir(parents=True, exist_ok=True)
    path = RUNS / f"{now_iso(now)[:10]}.md"
    path.write_text("\n".join(lines) + "\n")
    print(f"Report: {path}")


def book_yield(pos: dict[str, dict], now: float) -> float:
    """The book's annualised yield to its due dates if the world goes on, weighted by dollar-years."""
    profit = sum(p["shares"] - p["spent"] for p in pos.values())
    years = sum(p["spent"] * (max((scan._time(p["due"]) - now) / 86400, 0) + core.LAG_DAYS) / 365
                for p in pos.values())
    return profit / years if years else 0.0


def cmd_status(args) -> None:
    now = time.time()
    book = read_book()
    pos, cash = positions(book)
    settles = []
    print(f"Doomsday paper book {now_iso(now)}")
    print(f"{'market':58} {'side':4} {'shares':>8} {'cost':>8} {'bid':>6} {'mark':>8} {'due':>11}")
    marks = 0.0
    for p in list(pos.values()):
        m = fetch_market(p["market"])
        yes = scan.outcome(m)
        if yes is not None:
            paid = yes if p["side"] == "Yes" else 1 - yes
            settles.append({"kind": "settle", "at": now_iso(now), "market": p["market"], "question": p["question"],
                            "payout": paid, "proceeds": round(p["shares"] * paid, 4)})
            print(f"{p['question'][:58]:58} {p['side']:4} {p['shares']:8.2f} {p['spent']:8.2f} settled at {paid:.2f}"
                  f": ${p['shares'] * paid:.2f}")
            continue
        tok = p["token"]
        bid = fetch_book(tok)["bid"]
        mark = p["shares"] * (bid or 0.0)
        marks += mark
        print(f"{p['question'][:58]:58} {p['side']:4} {p['shares']:8.2f} {p['spent']:8.2f} {bid or 0:6.3f} "
              f"{mark:8.2f} {p['due'][:10]:>11}")
    if settles:
        append_book(settles)
        pos, cash = positions(read_book())
    spent = sum(p["spent"] for p in pos.values())
    profit = sum(p["shares"] - p["spent"] for p in pos.values())
    nav = cash + marks
    print(f"Cash ${cash:.2f} · held at cost ${spent:.2f}, at the bid ${marks:.2f} · NAV ${nav:.2f} "
          f"({nav / core.NAV0 - 1:+.2%} since the $100 start)")
    if spent:
        print(f"If the world goes on: +${profit:.2f} by the due dates ({profit / spent:.2%} on the money in, "
              f"{book_yield(pos, now):.1%} a year; {(cash + spent + profit) / core.NAV0 - 1:+.2%} on the $100)")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m doom", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan").set_defaults(fn=cmd_scan)
    r = sub.add_parser("rules")
    r.add_argument("ids", nargs="+")
    r.set_defaults(fn=cmd_rules)
    j = sub.add_parser("judge")
    j.add_argument("--file", help="TSV: market id (or E<event id>), DOOM|NOT, doomsday key, world side, why")
    j.add_argument("--rest-not", help="after reading the whole inbox: every market still in it is NOT, for this reason")
    j.set_defaults(fn=cmd_judge)
    p = sub.add_parser("pick")
    p.add_argument("--record", action="store_true", help="book the paper buys and write the run's report")
    p.set_defaults(fn=cmd_pick)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    args = ap.parse_args(argv)
    args.fn(args)
