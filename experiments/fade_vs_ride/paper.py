"""Forward paper test of the ride edge. It reads public prices only and never places an order.

The backtest in this folder found one edge: buying the favourite at 90c or more when 1 week to 3 months remain to
the scheduled end made +1.45c per $1 after costs (+1.60c from 95c), every year, but only +0.6c in 2026. The window
was picked after seeing the data split by time left, so it has to prove itself on markets the backtest never saw.
Once a day this logs, from the live order book:

  snap    the 100 busiest open markets (Gamma, ranked by 1-week volume, traded in the last day, $10k+ that week), each
          with its favourite, last price, the favourite's best bid and ask and the size there, its area and type and
          the days left to its scheduled end; then the paper bets the rules below take that day
  score   which markets with bets have resolved (Gamma) and how; open bets marked at their last price
  report  per rule: bets, how often the favourite won vs the price paid, P&L per $1 vs the backtest
  run     all three (the daily job)

The rules were fixed on 2026-12-04, before any forward data. Never edit one: add a new key instead.
  ride90w  the favourite's last price is 90-99c and 7 to 90 days remain to the scheduled end: buy it once, on the
           first snapshot it qualifies in, at the best ask plus the taker fee, and hold it to resolution
  ride95w  the same from 95c
Bets taken in the very first snapshot are flagged seed: those markets may have qualified before the test began, so
they are not the backtest's first-day entries. The headline counts only the fresh ones.

Each snapshot keeps the whole top 100, so another rule (the crowd rule's deadline markets, say) can be scored later
on the same forward data without touching the logged bets.

    python -m experiments.fade_vs_ride.paper run [--dir DIR]      # DIR defaults to /mnt/project-files/fade-vs-ride-paper/
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from .categorize import area, fee_rate, market_type

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
HEAD = {"User-Agent": "research-paper-test/0.1", "Accept": "application/json", "Accept-Encoding": "gzip"}
SHARED = Path("/mnt/project-files/")

TOP = 100            # the busiest open markets by 1-week volume (the backtest: top 100 by trailing 7-day volume)
MIN_VOL7 = 10_000    # with at least this much traded that week (USD), as in the backtest
MIN_EVENTS = 30      # fewer resolved events than this: no range is printed
RULES = {
    "ride90w": {"label": "favourite at 90-99c, 1 week to 3 months left", "min": 0.90, "max": 0.99, "days": (7, 90),
                "backtest": {"roi": 0.0145, "lo": 0.0054, "hi": 0.0224, "n": 2049, "per_month": 47, "y2026": 0.006}},
    "ride95w": {"label": "favourite at 95-99c, 1 week to 3 months left", "min": 0.95, "max": 0.99, "days": (7, 90),
                "backtest": {"roi": 0.0160, "lo": 0.0094, "hi": 0.0220, "n": 1616, "per_month": 37, "y2026": 0.006}},
}


# ----------------------------------------------------------------------------------------------- io
def _http(url: str, body=None, tries: int = 6):
    data = None if body is None else json.dumps(body).encode()
    head = dict(HEAD, **({"Content-Type": "application/json"} if data is not None else {}))
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=head, method="GET" if data is None else "POST")
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    b = gzip.decompress(b)
                return json.loads(b)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < tries - 1:
                time.sleep(min(30, 2 ** i))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if i < tries - 1:
                time.sleep(min(30, 2 ** i))
                continue
            raise


def gamma(path: str, params) -> list:
    return _http(f"{GAMMA}/{path}?{urllib.parse.urlencode(params)}") or []


def read_jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def write_atomic(p: Path, text: str) -> None:
    """The shared folder is a network mount: write a whole new file, then swap it in."""
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    tmp.write_text(text)
    os.replace(tmp, p)


def append_jsonl(p: Path, rows: list[dict]) -> None:
    if rows:
        old = p.read_text() if p.exists() else ""
        if old and not old.endswith("\n"):
            old += "\n"
        write_atomic(p, old + "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


# ----------------------------------------------------------------------------------------------- parsing
def _f(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x


def _list(v) -> list:
    if isinstance(v, list):
        return v
    if isinstance(v, str) and v.strip().startswith("["):
        try:
            return json.loads(v)
        except json.JSONDecodeError:
            return []
    return []


def _when(v) -> datetime | None:
    if not v:
        return None
    s = str(v).strip().replace(" ", "T", 1).replace("Z", "+00:00")
    if s.endswith("+00"):
        s += ":00"
    try:
        t = datetime.fromisoformat(s)
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def payout_yes(m: dict) -> float | None:
    """The first outcome's payout once resolved: 1, 0, or 0.5 for a voided market (build_meta.payout_yes's rule)."""
    p = [_f(x) for x in _list(m.get("outcomePrices"))]
    if len(p) != 2 or p[0] is None or p[1] is None:
        return None
    if abs(p[0] - 0.5) < 1e-9:
        return 0.5
    if p[0] >= 0.99:
        return 1.0
    if p[0] <= 0.01:
        return 0.0
    return None


def taker_fee(m: dict, area_name: str, q: str) -> tuple[float, float]:
    """(rate, exponent): a taker pays rate * (p * (1 - p)) ** exponent per share. The market's own fee schedule when
    Gamma gives one, else today's rate for its type or area (categorize.fee_rate)."""
    fs = m.get("feeSchedule")
    if isinstance(fs, dict) and _f(fs.get("rate")) is not None:
        return (0.0 if m.get("feesEnabled") is False else float(fs["rate"])), float(_f(fs.get("exponent")) or 1.0)
    return fee_rate(m.get("feeType"), area_name, q), 1.0


def book_summary(b: dict | None) -> dict:
    """Best bid and ask of one token's book, the size at the ask, and the dollars on offer within 1c of the ask."""
    if not b:
        return {"bid": None, "ask": None, "ask_size": None, "ask_usd_1c": None, "book_last": None, "tick": None}
    bids = [(float(x["price"]), float(x["size"])) for x in b.get("bids") or []]
    asks = [(float(x["price"]), float(x["size"])) for x in b.get("asks") or []]
    bid = max((p for p, _ in bids), default=None)
    ask = min((p for p, _ in asks), default=None)
    return {"bid": bid, "ask": ask,
            "ask_size": None if ask is None else round(sum(s for p, s in asks if abs(p - ask) < 1e-9), 2),
            "ask_usd_1c": None if ask is None else round(sum(p * s for p, s in asks if p <= ask + 0.01 + 1e-9), 2),
            "book_last": _f(b.get("last_trade_price")), "tick": _f(b.get("tick_size"))}


# ----------------------------------------------------------------------------------------------- snapshot
def top_markets() -> list[dict]:
    """The TOP busiest open order-book markets by 1-week volume that traded in the last day."""
    out, seen = [], set()
    for offset in range(0, 1000, 100):
        page = gamma("markets", {"active": "true", "closed": "false", "order": "volume1wk", "ascending": "false",
                                 "limit": 100, "offset": offset, "include_tag": "true"})
        for m in page:
            mid = str(m.get("id"))
            if mid in seen:
                continue
            seen.add(mid)
            if (_f(m.get("volume1wk")) or 0.0) < MIN_VOL7:
                return out
            if (_f(m.get("volume24hr")) or 0.0) <= 0 or m.get("enableOrderBook") is False:
                continue
            out.append(m)
            if len(out) == TOP:
                return out
        if len(page) < 100:
            break
    return out


def event_sizes(ids) -> dict[str, int]:
    """How many markets each event has (a market type needs it: one of several outcomes or a lone yes/no)."""
    ids, sizes = sorted({i for i in ids if i}), {}
    for k in range(0, len(ids), 20):
        for e in gamma("events", [("id", i) for i in ids[k:k + 20]] + [("limit", "20")]):
            sizes[str(e.get("id"))] = len(e.get("markets") or [])
    return sizes


def books(tokens: list[str]) -> dict[str, dict]:
    out = {}
    for k in range(0, len(tokens), 200):
        for b in _http(f"{CLOB}/books", [{"token_id": t} for t in tokens[k:k + 200]]) or []:
            out[str(b.get("asset_id"))] = b
    return out


def _event(m: dict) -> dict:
    return (m.get("events") or [{}])[0]


def snapshot(now: datetime) -> list[dict]:
    ms = top_markets()
    ev = _event
    sizes = event_sizes(str(ev(m).get("id")) for m in ms if ev(m).get("id"))
    rows = []
    for rank, m in enumerate(ms, 1):
        e, q = ev(m), m.get("question") or ""
        tag_text = " ".join(t.get("slug") or "" for t in m.get("tags") or [])
        series = " ".join(s.get("slug") or "" for s in e.get("series") or []) or (e.get("seriesSlug") or "")
        a = area(f"{tag_text} {series}".strip(), q)
        neg = bool(m.get("negRisk") or e.get("negRisk") or e.get("enableNegRisk"))
        outs = _list(m.get("outcomes"))
        toks = [str(t) for t in _list(m.get("clobTokenIds"))]
        p_yes = _f(m.get("lastTradePrice"))
        if not p_yes:                      # no trade printed yet: Gamma's displayed price
            p_yes = (_f((_list(m.get("outcomePrices")) or [None])[0]))
        fav_yes = p_yes is None or p_yes >= 0.5
        end = _when(m.get("endDate"))
        rate, expo = taker_fee(m, a, q)
        rows.append({
            "ts": now.isoformat(timespec="seconds"), "day": now.strftime("%Y-%m-%d"), "rank": rank,
            "market_id": str(m.get("id")), "event_id": str(e.get("id")) if e.get("id") else None,
            "question": q, "event_title": e.get("title"), "slug": m.get("slug"), "event_slug": e.get("slug"),
            "area": a, "mtype": market_type(q, sizes.get(str(e.get("id")), 1), neg, m.get("sportsMarketType"), outs),
            "neg_risk": neg, "n_event_markets": sizes.get(str(e.get("id"))), "outcomes": outs,
            "end_date": end.isoformat(timespec="seconds") if end else None,
            "days_left": None if end is None else round((end - now).total_seconds() / 86400, 3),
            "vol1wk": round(_f(m.get("volume1wk")) or 0.0, 2), "vol24h": round(_f(m.get("volume24hr")) or 0.0, 2),
            "accepting": bool(m.get("acceptingOrders")), "p_yes": p_yes,
            "fav_side": "YES" if fav_yes else "NO", "p_fav": None if p_yes is None else round(p_yes if fav_yes else 1 - p_yes, 4),
            "token": (toks[0] if fav_yes else toks[1]) if len(toks) == 2 else None,
            "fee_rate": rate, "fee_exp": expo,
        })
    bk = books([r["token"] for r in rows if r["token"]])
    for r in rows:
        r.update(book_summary(bk.get(r["token"])))
    return rows


def qualifies(r: dict, rule: dict) -> bool:
    return (r["p_fav"] is not None and rule["min"] <= r["p_fav"] <= rule["max"]
            and r["days_left"] is not None and rule["days"][0] <= r["days_left"] < rule["days"][1])


def take_bets(rows: list[dict], prior: list[dict], first_run: bool) -> list[dict]:
    """One bet per rule and market: the first snapshot where it qualifies and can be bought (an ask under $1)."""
    have = {(b["rule"], b["market_id"]) for b in prior}
    out = []
    for name, rule in RULES.items():
        for r in rows:
            if (name, r["market_id"]) in have or not qualifies(r, rule):
                continue
            if not r["accepting"] or r["ask"] is None or r["ask"] >= 1:
                continue
            fee = r["fee_rate"] * (r["ask"] * (1 - r["ask"])) ** r["fee_exp"]
            out.append({"rule": name, "seed": first_run, "ts": r["ts"], "day": r["day"], "market_id": r["market_id"],
                        "event_id": r["event_id"], "question": r["question"], "event_title": r["event_title"],
                        "area": r["area"], "mtype": r["mtype"], "side": r["fav_side"], "token": r["token"],
                        "p_last": r["p_fav"], "bid": r["bid"], "ask": r["ask"], "ask_size": r["ask_size"],
                        "ask_usd_1c": r["ask_usd_1c"], "fee": round(fee, 6), "cost": round(r["ask"] + fee, 6),
                        "days_left": r["days_left"], "end_date": r["end_date"], "rank": r["rank"], "vol1wk": r["vol1wk"]})
    return out


def snap(d: Path, now: datetime) -> dict:
    first_run = not any((d / "snapshots").glob("*.jsonl")) if (d / "snapshots").is_dir() else True
    rows = snapshot(now)
    stamp = now.strftime("%Y-%m-%dT%H%MZ")
    write_atomic(d / "snapshots" / f"{stamp}.jsonl", "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    prior = read_jsonl(d / "bets.jsonl")
    new = take_bets(rows, prior, first_run)
    append_jsonl(d / "bets.jsonl", new)
    return {"markets": len(rows), "new_bets": {k: sum(b["rule"] == k for b in new) for k in RULES},
            "qualifying": {k: sum(qualifies(r, RULES[k]) for r in rows) for k in RULES}, "first_run": first_run,
            "snapshot": f"snapshots/{stamp}.jsonl"}


# ----------------------------------------------------------------------------------------------- score
def lookup(ids: list[str], batch: int = 40) -> list[dict]:
    out = []
    for k in range(0, len(ids), batch):
        chunk = ids[k:k + batch]
        for closed in ("true", "false"):
            out += gamma("markets", [("closed", closed), ("limit", str(batch))] + [("id", i) for i in chunk])
    return out


def score(d: Path, now: datetime) -> dict:
    bets = read_jsonl(d / "bets.jsonl")
    done = {o["market_id"] for o in read_jsonl(d / "outcomes.jsonl")}
    todo = sorted({b["market_id"] for b in bets} - done)
    new, marks = [], {}
    for m in lookup(todo):
        mid = str(m.get("id"))
        py = payout_yes(m) if m.get("closed") else None
        if py is not None:
            new.append({"market_id": mid, "payout_yes": py, "closed_time": m.get("closedTime"),
                        "uma": m.get("umaResolutionStatus"), "scored_at": now.isoformat(timespec="seconds")})
        else:
            marks[mid] = {"p_yes": _f(m.get("lastTradePrice")), "bid_yes": _f(m.get("bestBid")),
                          "ask_yes": _f(m.get("bestAsk")), "closed": bool(m.get("closed"))}
    append_jsonl(d / "outcomes.jsonl", new)
    write_atomic(d / "marks.json", json.dumps({"at": now.isoformat(timespec="seconds"), "marks": marks}, indent=1))
    return {"resolved_now": len(new), "open": len(marks)}


# ----------------------------------------------------------------------------------------------- report
def _range_by_event(rows: list[tuple[str, float]], draws: int = 2000, seed: int = 20261204):
    """95% range of the mean return, resampling whole events (rungs of one event resolve together)."""
    ev: dict[str, list[float]] = {}
    for e, x in rows:
        ev.setdefault(e, []).append(x)
    if len(ev) < MIN_EVENTS:
        return None
    sums, ns = [sum(v) for v in ev.values()], [len(v) for v in ev.values()]
    rng, k, means = random.Random(seed), len(sums), []
    for _ in range(draws):
        idx = [rng.randrange(k) for _ in range(k)]
        means.append(sum(sums[i] for i in idx) / sum(ns[i] for i in idx))
    means.sort()
    return means[int(0.025 * draws)], means[int(0.975 * draws) - 1]


def summarize(bets: list[dict], outs: dict, marks: dict) -> dict:
    res, opn = [], []
    for b in bets:
        o = outs.get(b["market_id"])
        if o is not None:
            pay = o["payout_yes"] if b["side"] == "YES" else 1 - o["payout_yes"]
            res.append((b, pay, pay / b["cost"] - 1))
        else:
            m = marks.get(b["market_id"]) or {}
            p = m.get("p_yes")
            p_fav = None if p is None else (p if b["side"] == "YES" else 1 - p)
            opn.append((b, p_fav, None if p_fav is None else p_fav / b["cost"] - 1))
    s = {"bets": len(bets), "resolved": len(res), "open": len(opn),
         "won": sum(1 for _, pay, _ in res if pay == 1), "lost": sum(1 for _, pay, _ in res if pay == 0),
         "avg_cost": round(sum(b["cost"] for b in bets) / len(bets), 4) if bets else None,
         "avg_ask_minus_last": round(sum(b["ask"] - b["p_last"] for b in bets) / len(bets), 4) if bets else None}
    if res:
        s["roi"] = round(sum(r for _, _, r in res) / len(res), 4)
        s["win_rate"] = round(sum(pay for _, pay, _ in res) / len(res), 4)
        s["price_paid"] = round(sum(b["cost"] for b, _, _ in res) / len(res), 4)
        rr = _range_by_event([(b["event_id"] or b["market_id"], r) for b, _, r in res])
        s["range"] = None if rr is None else [round(rr[0], 4), round(rr[1], 4)]
        s["events"] = len({b["event_id"] or b["market_id"] for b, _, _ in res})
    marked = [r for _, _, r in opn if r is not None]
    if marked:
        s["open_marked_roi"] = round(sum(marked) / len(marked), 4)
    allr = [r for _, _, r in res] + marked
    if allr:
        s["roi_incl_open"] = round(sum(allr) / len(allr), 4)
    return s


def report(d: Path, now: datetime) -> dict:
    bets = read_jsonl(d / "bets.jsonl")
    outs = {o["market_id"]: o for o in read_jsonl(d / "outcomes.jsonl")}
    mk = d / "marks.json"
    marks = json.loads(mk.read_text())["marks"] if mk.exists() else {}
    snaps = sorted(p.name for p in (d / "snapshots").glob("*.jsonl")) if (d / "snapshots").is_dir() else []
    out = {"as_of": now.isoformat(timespec="seconds"), "snapshots": len(snaps),
           "first": snaps[0][:10] if snaps else None, "rules": {}}
    # fresh bets start with the second snapshot: the pace runs from the first snapshot's day to the last one's
    span = (datetime.fromisoformat(snaps[-1][:10]) - datetime.fromisoformat(snaps[0][:10])).days if snaps else 0
    months = span / 30.44 if span > 0 else None
    for name, rule in RULES.items():
        bs = [b for b in bets if b["rule"] == name]
        fresh = [b for b in bs if not b["seed"]]
        out["rules"][name] = {"label": rule["label"], "backtest": rule["backtest"],
                              "fresh": summarize(fresh, outs, marks), "seed": summarize([b for b in bs if b["seed"]], outs, marks),
                              "fresh_per_month": None if months is None else round(len(fresh) / months, 1)}
    write_atomic(d / "report.json", json.dumps(out, indent=1))
    write_atomic(d / "report.md", text(out))
    return out


def _c(x) -> str:
    return "n/a" if x is None else f"{100 * x:+.2f}c"


def text(r: dict) -> str:
    n = r["snapshots"]
    lines = [(f"Paper test of the ride edge (no orders), {r['as_of'][:16].replace('T', ' ')} UTC: "
              f"{n} daily snapshot{'' if n == 1 else 's'} since {r['first']}"), ""]
    for name, x in r["rules"].items():
        bt, f, s = x["backtest"], x["fresh"], x["seed"]
        lines.append(f"{name}: {x['label']}")
        lines.append(f"  backtest   {_c(bt['roi'])} per $1 [{_c(bt['lo'])}, {_c(bt['hi'])}] on {bt['n']:,} bets, "
                     f"~{bt['per_month']} a month; 2026 alone {_c(bt['y2026'])}")
        for tag, v in (("fresh", f), ("seed", s)):
            if not v["bets"]:
                lines.append(f"  {tag:10s} no bets yet")
                continue
            msg = f"  {tag:10s} {v['bets']} bets ({v['resolved']} resolved: {v['won']} won, {v['lost']} lost"
            if v["resolved"]:
                rng = f" [{_c(v['range'][0])}, {_c(v['range'][1])}]" if v.get("range") else ""
                msg += f"; won {100 * v['win_rate']:.1f}% at {100 * v['price_paid']:.1f}c paid, {_c(v['roi'])} per $1{rng}"
            msg += ")"
            if v.get("open_marked_roi") is not None:
                msg += f"; open bets marked at the last price {_c(v['open_marked_roi'])}"
            msg += f"; ask over last price {_c(v['avg_ask_minus_last'])}"
            lines.append(msg)
        if x["fresh_per_month"] is not None:
            lines.append(f"  pace       {x['fresh_per_month']} fresh bets a month")
        lines.append("")
    return "\n".join(lines)


# ----------------------------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["snap", "score", "report", "run"])
    default = SHARED / "fade-vs-ride-paper" if SHARED.is_dir() else Path(__file__).resolve().parent / "paper_data"
    ap.add_argument("--dir", type=Path, default=Path(os.environ.get("PAPER_DIR", default)))
    a = ap.parse_args()
    now = datetime.now(timezone.utc)
    if a.cmd in ("snap", "run"):
        s = snap(a.dir, now)
        print(f"snapshot: {s['markets']} markets -> {a.dir / s['snapshot']}"
              + (" (first run: today's bets are flagged seed)" if s["first_run"] else ""))
        for k in RULES:
            print(f"  {k}: {s['qualifying'][k]} qualify today, {s['new_bets'][k]} new bets")
    if a.cmd in ("score", "run"):
        s = score(a.dir, now)
        print(f"score: {s['resolved_now']} newly resolved, {s['open']} still open")
    if a.cmd in ("report", "run"):
        print(text(report(a.dir, now)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
