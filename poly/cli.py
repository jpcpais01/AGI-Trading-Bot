"""python -m poly <command>: the Polymarket council's tools (design: https://claude.ai/artifact/HTSezkDj5G186S8S3eWGiE).

Phase 1 (blind) commands print no market prices: clock, scan, lint, forecast, status, score --blind.
Phase 2 (after the council's number is written): reveal, past, size, review, correct, status --sighted, score, card.
Housekeeping (network, any time; they print counts only): sync, mark, resolve.
Paper mode: tickets fill on paper at a conservative price. Live mode (`live --wallet`): tickets are orders that the
executor on João's computer places (poly/executor.py); `sync` books their fills from the wallet's public trades.
Nothing in the cloud holds a key or can place an order.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
import time
from pathlib import Path

from . import book as B
from . import config as C
from . import ledger as L
from . import live as LV
from . import scan as S
from . import score as SC
from . import clock, sealed, wall


def _session(args) -> str:
    if getattr(args, "session", None):
        return args.session
    p = sealed.latest()
    if not p:
        sys.exit("no sealed session yet: run `python -m poly scan` first")
    return p.stem


def _snapshot(session: str) -> dict:
    p = sealed.path_for(session)
    if not p.exists():
        sys.exit(f"no sealed snapshot for session {session}")
    return sealed.unseal(p)


def _market(snap: dict, market: str) -> dict:
    m = snap["markets"].get(str(market)) or next((x for x in snap["markets"].values() if x.get("slug") == market), None)
    if not m:
        sys.exit(f"market {market} is not in session {snap.get('session')}'s snapshot")
    return m


def _bound(bid, ask) -> tuple[float, float]:
    """A side of the book nobody quotes is the price's own bound: no bid is 0, no ask is 1. On Dec 10 the held TIME
    Person of the Year No had no Yes bid left (TIME had named someone else), and `reveal --live` crashed on it (None +
    float) halfway down the agenda; `review` would have crashed the same way. The bound keeps a one-sided book honest:
    its spread never clears `size`'s spread rule, and `review` holds or exits against the one side that is real."""
    return (0.0 if bid is None else float(bid)), (1.0 if ask is None else float(ask))


def _quote(m: dict) -> B.Quote:
    bid, ask = _bound(m.get("bid"), m.get("ask"))
    return B.Quote(bid=bid, ask=ask, tick=m.get("tick") or 0.01, min_size=m.get("min_size") or 5.0,
                   fee_rate=m.get("fee_rate") or 0.0, fee_exp=m.get("fee_exp") or 1.0)


def _live(m: dict, q: B.Quote) -> B.Quote:
    """Re-quote the YES token from the live CLOB book (phase 2 only). A book with one side is that side and the
    other's bound (`_bound`); only an empty book (a closed market, or one the CLOB has not loaded) keeps the sealed
    quote."""
    if not m.get("tokens"):
        return q
    try:
        b = S.fetch_book(m["tokens"][0])
    except Exception as e:  # noqa: BLE001  (requests' HTTP and connection errors, a bad JSON body)
        # Dec 10: once TIME had named its pick and a resolution was proposed, the CLOB answered 404 for the held
        # Mamdani market's book, and `review --live` died on it. A book that is gone leaves the sealed quote; the
        # executor reads the live book again before it places anything.
        print(f"  (live book unavailable for {m.get('id')}: {type(e).__name__}; the sealed quote stands)",
              file=sys.stderr)
        return q
    if b["bid"] is None and b["ask"] is None:
        return q
    bid, ask = _bound(b["bid"], b["ask"])
    return B.Quote(bid=bid, ask=ask, tick=b["tick"] or q.tick, min_size=b["min_size"] or q.min_size,
                   fee_rate=q.fee_rate, fee_exp=q.fee_exp)


def _one_sided(q: B.Quote) -> str:
    return (" · one-sided book: no Yes bid" if q.bid <= 0 else "") + (" · one-sided book: no Yes ask" if q.ask >= 1 else "")


def _pct(x) -> str:
    return "-" if x is None else f"{x * 100:.1f}%"


def prob_arg(text) -> float:
    """A council number on the command line, as a fraction in (0, 1). "16.5", "16.5%" and "1%" are percents, "0.165"
    and "0.01" fractions. A bare 0, 1 or 100 is refused: on 2026-12-05 the chair typed 1 for 1% on P vs BQP, the old
    rule read it as 100%, and `size` printed TRADE YES at the 8% cap on a market the room put at 1%."""
    s = str(text).strip().replace(" ", "")
    pct = s.endswith("%")
    try:
        v = float(s.rstrip("%"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {text!r} (write 16.5, 16.5% or 0.165)") from None
    if not math.isfinite(v):
        raise argparse.ArgumentTypeError(f"not a number: {text!r}")
    if not pct and v in (0.0, 1.0, 100.0):
        raise argparse.ArgumentTypeError(
            f"{text!r} is ambiguous or impossible: write a percent with its sign (1%, 99%) or a fraction (0.01)")
    if pct or v > 1:
        v = v / 100
    if not 0 < v < 1:
        raise argparse.ArgumentTypeError(f"{text!r} is not a chance strictly between 0% and 100%")
    return v


def _held() -> dict:
    """The current mode's book: paper from START_CASH, live from the wallet's cash at go-live."""
    st = _state()
    mode = st.get("mode", "paper")
    return L.account(L.tickets(), L.outcomes(), start=L.live_start(st) if mode == "live" else None, mode=mode)


def _group_line(acct: dict, group: str, market: str, question: str, adding: float, nav: float) -> str:
    """What the 20% group cap counts for a bet: each held market in its group at cost, resting buys in it, and the bet,
    plus any held bet that shares a name with it under another group, which the cap does NOT count (Dec 9: the Dec 8
    chair wrote "huang (pardon + removal)", but the pardon's ticket kept its event group, so `size` counted one bet)."""
    held: dict = {}
    for (mk, _side), p in acct["positions"].items():
        if p.get("group") == group and mk != market:
            held[mk] = held.get(mk, 0.0) + p["cost"]
    pend = acct.get("pending_groups", {}).get(group, 0.0)
    parts = [f"{mk} ${v:.2f}" for mk, v in sorted(held.items())] + ([f"resting ${pend:.2f}"] if pend > 1e-9 else [])
    total = sum(held.values()) + pend + adding
    line = (f"Group {group}: {' + '.join(parts) if parts else 'nothing else held'}"
            + (f" + this bet ${adding:.2f}" if adding > 1e-9 else "")
            + f" = ${total:.2f} of the ${C.CAP_GROUP * nav:.2f} cap")
    mine, apart = set(S.names(question or "")), set()
    for (mk, _side), p in acct["positions"].items():
        shared = mine & set(S.names(p.get("question") or ""))
        if mk != market and p.get("group") != group and shared:
            apart.add(f"{mk} (group {p.get('group') or 'none'}: {', '.join(sorted(shared))})")
    apart = sorted(apart)
    if apart:
        line += (f"\nNOT counted, same name under another group: {'; '.join(apart)}. If one piece of news moves "
                 f"them together, size this bet with that group (--group), or say in the decision why they stand apart")
    return line


def _cents_down(shares: float) -> float:
    return math.floor(shares * 100 + 1e-6) / 100


def _busy(market: str) -> list[dict]:
    return [t for t in L.tickets() if str(t.get("market")) == str(market) and L.resting(t) > 0]


# ---- phase 1: blind ----

def _event_agenda(args, keep: set) -> tuple[list[dict], list[dict], dict, dict]:
    """`scan --markets`: the EVENT council's agenda is the named markets (the ones the watcher saw move), each still
    open and still held; nothing else is scanned. Returns (markets, agenda, siblings, counts)."""
    ids = [x for x in re.split(r"[,\s]+", args.markets) if x]
    if args.from_file:
        everything = json.loads(Path(args.from_file).read_text())
        markets = [m for m in everything if str(m.get("id")) in ids]
        sibs = S.siblings_of(everything)
    else:
        markets = S.fetch_markets_by_id(ids)
        sibs = {}
        for ev in {S.event_of(m).get("id") for m in markets} - {None}:
            sibs[ev] = S.fetch_event_outcomes(str(ev))
    found = {str(m.get("id")): m for m in markets}
    agenda, counts = [], {}
    for i in ids:
        m = found.get(i)
        why = ("closed or not found" if m is None or m.get("closed") or not m.get("active") else
               "not held" if i not in keep else
               "a weather market: it rides to its settlement (João, 2026-12-06)" if S.weather(m) else "")
        counts[why or "held"] = counts.get(why or "held", 0) + 1
        if why:
            print(f"  dropped market {i}: {why}" + (" (`poly resolve` books a settled one)" if m is None else ""))
        else:
            agenda.append(m)
    return markets, agenda, sibs, counts


def _session_time(session: str) -> float | None:
    import calendar
    try:
        return float(calendar.timegm(time.strptime(str(session)[:13], "%Y%m%d-%H%M")))
    except (ValueError, OverflowError):
        return None


def _days_since(then: float, now: float) -> int:
    """Whole days, on UTC dates, from the council that priced a market to `now`. The daily council meets at the same
    minute every day, so "3 days" is the third council after, not 72 hours to the second. Dec 8: counted in hours, a
    bet priced by the 13:42 council would come due on Dec 11 only if that day's scan ran after 13:42:00; a scan a
    minute earlier would leave it for a fourth day."""
    return int(now // 86400) - int(then // 86400)


def _held_weather(acct: dict, markets: list[dict]) -> set:
    """The held weather markets: no council re-estimates them, they ride to their settlement (João, 2026-12-06: "from
    now on dont trade weather markets"). Read from the market when the scan has it, else from the position."""
    by_id = {str(m.get("id")): m for m in markets}
    return {mid_id for (mid_id, _side), pos in acct["positions"].items()
            if (S.weather(by_id[mid_id]) if mid_id in by_id else S.weather_row(pos))}


_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                        "dec"), 1)}


def _next_dates(theses: str, now: float) -> dict[str, list[float]]:
    """Each held market's dated catalysts: every "Dec 6"-style date on the `- Next date:` line of its entry in
    notes/theses.md (and that line's indented continuation), as the UTC midnight that opens the day. The year is the
    one that puts the date nearest to `now`. Watched markets (### entries) are left out: only a held bet is reviewed.
    Dec 6: Eisenkot's mandate ran out that day, the theses of both Israeli bets named it, and neither sat on the
    agenda because neither price had moved 5 points yet."""
    import calendar
    out: dict[str, list[float]] = {}
    current, take = None, False
    year = time.gmtime(now).tm_year
    for line in theses.splitlines():
        m = re.match(r"^## (\d+)\b", line)
        if m or line.startswith("#"):
            current, take = (m.group(1) if m else None), False
            continue
        if current is None:
            continue
        if re.match(r"^- Next dates?:", line):
            take = True
        elif not line.startswith(" "):
            take = False
        if not take:
            continue
        for mon, day in re.findall(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2})\b",
                                   line):
            try:
                options = [float(calendar.timegm((y, _MONTHS[mon.lower()], int(day), 0, 0, 0)))
                           for y in (year - 1, year, year + 1)]
            except (ValueError, OverflowError):
                continue
            out.setdefault(current, []).append(min(options, key=lambda t: abs(t - now)))
    return out


def _held_due(acct: dict, markets: list[dict], now: float, theses: str | None = None) -> tuple[set, dict]:
    """The held markets the daily council re-estimates today, and counts by reason (sealed: it reads prices and
    prints only counts). Due: it moved C.REVIEW_MOVE since a council last priced it, no council priced it for
    C.REVIEW_EVERY_DAYS (UTC dates: `_days_since`), it ends within C.REVIEW_ENDING_DAYS, it is a catalyst trade, it
    is missing from the scan, or a date its thesis names as the next one that matters (`- Next date:` in
    notes/theses.md) falls today or tomorrow and the last council priced it before that day ended ("dated"). A
    weather market never is (`_held_weather`)."""
    fc = L.forecasts()
    by_id = {str(m.get("id")): m for m in markets}
    weather = _held_weather(acct, markets)
    if theses is None:
        theses = C.THESES.read_text() if C.THESES.exists() else ""
    dates = _next_dates(theses, now)
    due, why = set(), {}
    for (mid_id, _side), pos in acct["positions"].items():
        if mid_id in weather:
            why["weather"] = why.get("weather", 0) + 1
            continue
        seen = [f for f in fc if str(f.get("market")) == mid_id and f.get("p_reveal") is not None]
        last = max(seen, key=lambda f: str(f.get("session") or "")) if seen else None
        m = by_id.get(mid_id)
        q = S.quote(m) if m else {"mid": None}
        end = S._time(m.get("endDate")) if m else None
        then = _session_time(last.get("session")) if last else None
        reason = ("not in the scan" if m is None else "never priced" if last is None else
                  "catalyst" if pos.get("kind") == "catalyst" else
                  "ending" if end is not None and end - now <= C.REVIEW_ENDING_DAYS * 86400 else
                  "moved" if q["mid"] is not None and abs(q["mid"] - float(last["p_reveal"])) >= C.REVIEW_MOVE - 1e-9
                  else "stale" if then is None or _days_since(then, now) >= C.REVIEW_EVERY_DAYS else
                  "dated" if any(d <= now + 86400 and then < d + 86400 for d in dates.get(mid_id, [])) else "")
        why[reason or "not due"] = why.get(reason or "not due", 0) + 1
        if reason:
            due.add(mid_id)
    return due, why


def _settled(markets: list[dict], now: float) -> set:
    """Markets not held that a council forecast in the last C.REVIEW_EVERY_DAYS days (UTC dates: `_days_since`), whose
    price has moved under C.REVIEW_MOVE since and that end more than C.REVIEW_ENDING_DAYS out: the held markets' review
    rule, for the rest. They wait behind the fresh ones on the agenda (sealed: it reads prices and returns ids only)."""
    last: dict = {}
    for f in L.forecasts():
        if f.get("p_mid") is not None and f.get("session") and str(f.get("session")) >= str(last.get(
                str(f.get("market")), {}).get("session") or ""):
            last[str(f.get("market"))] = f
    out = set()
    for m in markets:
        f, end = last.get(str(m.get("id"))), S._time(m.get("endDate"))
        then = _session_time(f.get("session")) if f else None
        mid = S.quote(m)["mid"]
        if (then is not None and _days_since(then, now) < C.REVIEW_EVERY_DAYS and mid is not None
                and abs(mid - float(f["p_mid"])) < C.REVIEW_MOVE - 1e-9
                and (end is None or end - now > C.REVIEW_ENDING_DAYS * 86400)):
            out.add(str(m.get("id")))
    return out


def cmd_scan(args):
    now = time.time()
    session = args.session or sealed.session_id(now)
    acct = _held()
    keep = {m for m, _ in acct["positions"]}
    gate = ""
    if args.markets:
        markets, agenda, sibs, counts = _event_agenda(args, keep)
        if not agenda:
            print("No market left to re-estimate: nothing sealed.")
            return
        pool = agenda
    else:
        markets = json.loads(Path(args.from_file).read_text()) if args.from_file else S.fetch_markets(now=now)
        have = {str(m.get("id")) for m in markets}
        wanted = [i for i in keep if i not in have]
        if wanted and not args.from_file:
            try:              # held markets the volume cut or the day band left out of the fetch
                markets += S.fetch_markets_by_id(wanted)
            except Exception:
                pass
        due, review = _held_due(acct, markets, now)
        weather = _held_weather(acct, markets)
        if getattr(args, "all_held", False):
            due = set(keep) - weather
        # The cash gate (Dec 5-7: three councils researched 50 new markets each with the wallet too empty to buy one):
        # when the money free to spend now cannot buy one bet, only the held markets due for review are researched
        notes: list = []
        st = _state()
        bk = _live_book(acct, st, notes)
        room = min(bk.cash, bk.day_left if bk.day_left is not None else float("inf"))
        n = args.n
        if room < C.CASH_GATE and not getattr(args, "ignore_cash", False):
            n = len(due)
            gate = (f"Cash gate: ${room:.2f} free to spend now (cash less resting orders"
                    + (", within the server's 24-hour limit" if bk.day_left is not None else "")
                    + f"), under the ${C.CASH_GATE:g} one bet needs: today's agenda is the held markets due for review "
                      f"only (--ignore-cash scans new markets anyway)")
        settled = _settled(markets, now)
        agenda, counts = S.pick(markets, n=n, now=now, keep=tuple(due), skip=tuple(keep - due),
                                settled=tuple(settled))
        fields: dict = {}     # event id -> its open outcomes, read once from the event itself
        if not args.from_file:
            # The fetch holds only the busy markets, so an event's quieter outcomes are missing from it and `pick` can
            # miss that a field names our maker (Dec 6: two "best AI model" markets of fields that list Anthropic took
            # research slots they could never trade). Each agenda event's own outcomes are read; a field that names
            # our maker leaves the agenda, and the pick runs again without it.
            recused: set = set()
            for _ in range(3):
                for ev in {S.event_of(m).get("id") for m in agenda} - {None} - set(fields):
                    fields[ev] = S.fetch_event_outcomes(str(ev))
                late = {str(ev) for ev in {S.event_of(m).get("id") for m in agenda} - {None}
                        if str(ev) not in recused and S.names_our_maker(fields.get(ev))}
                if not late:
                    break
                recused |= late
                agenda, counts = S.pick(markets, n=n, now=now, keep=tuple(due), skip=tuple(keep - due),
                                        recused=tuple(recused), settled=tuple(settled))
        if keep:
            print(f"Held {len(keep)}: {len(due)} due for review today ("
                  + ", ".join(f"{k} {v}" for k, v in sorted(review.items()) if k not in ("not due", "weather"))
                  + f"), {len(keep - due - weather)} not due (a council priced it within {C.REVIEW_EVERY_DAYS:g} days "
                    f"and it sits within {C.REVIEW_MOVE * 100:.0f} points of that)"
                  + (f", {len(weather)} weather: no council re-estimates them, they ride to their settlement (João, "
                     f"2026-12-06: no weather trades)" if weather else "")
                  + (" · --all-held: every one" if getattr(args, "all_held", False) else ""))
        pool = [m for m in markets if S.eligible(m, now)[0] or str(m.get("id")) in keep]
        sibs = S.siblings_of(markets)
        if not args.from_file:
            # An event's quieter outcomes are missing from the fetch (Dec 4 19:14: Dust II's sheet named one other map
            # of six). Each agenda event's full list of open outcomes comes from the event itself: names only.
            for ev in {S.event_of(m).get("id") for m in agenda} - {None}:
                got = fields[ev] if ev in fields else S.fetch_event_outcomes(str(ev))
                sibs[ev] = got or sibs.get(ev, [])
    snap = S.snapshot(pool, agenda, session)
    path = sealed.seal(snap, session)
    sheets = []
    for m in agenda:
        me = m.get("groupItemTitle") or m.get("question")
        others = [q for q in sibs.get(S.event_of(m).get("id"), []) if q != me]
        sh = S.sheet(m, others or None, now)
        if args.clarify:
            sh["clarifications"] = S.fetch_clarifications(str(m["id"]))
        sh["held"] = str(m.get("id")) in keep
        sheets.append(sh)
    folder = C.RESEARCH / session
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "markets.md").write_text(S.render(sheets))
    (folder / "markets.jsonl").write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in sheets))
    for old in folder.glob("batch-*.md"):
        old.unlink()
    # Every agenda gets its seat batches, a single batch for ten markets or fewer (Dec 10: the EVENT scan of one market
    # wrote no batch file, so `briefs` wrote no seat brief and `lint` no batch card file, and the chair wrote the three
    # seats' briefs by hand; a daily agenda of ten or fewer, the cash gate's held markets only, had the same hole).
    batches = [sheets[i:i + C.SEAT_BATCH] for i in range(0, len(sheets), C.SEAT_BATCH)]
    for k, b in enumerate(batches, 1):
        (folder / f"batch-{k}.md").write_text(S.render(b).replace("# Blind market sheets", f"# Blind market sheets, "
                                                                  f"batch {k} of {len(batches)}", 1))
    # The EVENT council's three seats (prompts/poly_council.md, "The EVENT council"): `briefs` reads this marker
    event = folder / C.EVENT_MARKER
    if args.markets:
        event.write_text("EVENT: the Beat reporter, the Rules lawyer and the Short-seller re-estimate the named held "
                         "markets (prompts/poly_council.md, \"The EVENT council\")\n")
    else:
        event.unlink(missing_ok=True)
    lanes: dict = {}
    for s in sheets:
        lanes[s["lane"]] = lanes.get(s["lane"], 0) + 1
    mix = ", ".join(f"{k} {v}" for k, v in sorted(lanes.items()))
    # The agenda's lines first and the counts last (Dec 8: the chair read the scan through `tail` and lost the funnel's
    # counts above a 50-line agenda; the decision quotes them, and they were recounted by hand)
    for i, s in enumerate(sheets, 1):
        tag = " · HELD, due for review" if s["held"] else ""
        print(f"  {i}. [{s['lane']}] {s.get('question')} · {s.get('days_to_due', s.get('days_left', '?'))} days · id "
              f"{s.get('id')}{tag}")
    skipped = {k: v for k, v in counts.items() if k not in ("eligible", "held")}
    if skipped and not args.markets:          # an EVENT scan named each dropped market above
        print("Skipped: " + ", ".join(f"{k} {v}" for k, v in sorted(skipped.items(), key=lambda kv: -kv[1])))
    print(f"Sealed: {path} (scripts only)")
    print(f"Sheets: {folder / 'markets.md'}" + (f" · seat batches of {C.SEAT_BATCH}: "
                                                f"{folder}/batch-1..{len(batches)}.md" if batches else ""))
    if args.markets:
        print(f"Session {session} · EVENT · agenda {len(agenda)} of the {sum(counts.values())} named markets ({mix})")
    else:
        held = sum(1 for s in sheets if str(s.get("id")) in keep)
        stages = S.funnel_counts(markets, now)
        print(f"Session {session} · the funnel: read {len(markets)} (open, ending 1+ days out, "
              f"${C.FUNNEL_VOL7:,.0f}+ traded in 7 days, and the held ones) → "
              + " → ".join(f"{c} {name}" for c, name in zip(stages, S.FUNNEL)))
        print(f"Agenda {len(agenda)}: {held} held, {len(agenda) - held} through the funnel"
              + (f" ({sum(1 for m in agenda if m.get('_via') == 'settled')} of them forecast lately and barely moved: "
                 f"the fresh ones went first)" if any(m.get("_via") == "settled" for m in agenda) else "")
              + f" ({mix}), soonest due first")
        if gate:
            print(gate)


def cmd_lint(args):
    session = _session(args)
    r = wall.lint_session(session)
    held = "; ".join(f"card {cid}: {', '.join(k)}" for cid, k in r["held"]) or "none"
    print(f"Lint {session}: {r['cards']} cards, {r['clean']} clean, {len(r['held'])} held ({held})"
          f" · {r['files']} Censor file(s)")
    if not r["files"]:
        print(f"WARNING: no cards: the Censor writes them to {C.LEDGER / 'censor' / session}/cards*.jsonl")
    if r["blind_folder"]:
        print("WARNING: the unlinted cards sit in the blind folder: the Censor writes to ledger/censor/<session>/")
    if not r["sealed"]:
        print("WARNING: no sealed snapshot for this session, so the market's own price was not looked for.")
    print(f"The council reads only {C.RESEARCH / session / 'cards.clean.jsonl'}")


def _parse_seats(text: str) -> dict:
    seats = {}
    for part in text.split(","):
        if "=" not in part:
            continue
        name, value = part.rsplit("=", 1)
        v = float(value.strip().rstrip("%"))
        seats[name.strip()] = v / 100 if v > 1 else v
    if not seats or not all(0 < v < 1 for v in seats.values()):
        sys.exit("--seats takes name=probability pairs, e.g. 'Actuary=0.30,Quant=0.35' (each between 0 and 1)")
    return seats


SEAT_FOLDERS = {"actuary": "Actuary", "beat": "Beat reporter", "rules": "Rules lawyer", "short": "Short-seller",
                "quant": "Quant"}
# `ESTIMATE <id>: <p>% | <why>`, read on the line's core (S.line_core: no markdown), and forgiving of a missing colon,
# "market"/"id"/"#" before the id, "~" before the number, "percent", and any separator before the reason.
ESTIMATE = re.compile(r"^ESTIMATE\b\s*(?:market|id)?\s*#?\s*(\d+)\b(?:\s*[:=\u2014\u2013-]+\s*|\s+)[~\u2248]?\s*"
                      r"(\d+(?:\.\d+)?)\s*(%|percent\b|pct\b)?\s*(?:[|\u2014\u2013:;,.()-]+\s*)?(.*?)\s*\)?$", re.I)


def _record_forecast(session: str, m: dict, seats: dict, why: str, flags: list | None = None,
                     asks: list | None = None) -> tuple[float, float]:
    q_blind = statistics.median(seats.values())
    spread = max(seats.values()) - min(seats.values())
    fid = f"{session}:{m['id']}"
    L.append(C.FORECASTS, {"id": fid, "session": session, "market": m["id"], "question": m.get("question"),
                           "lane": m.get("lane"), "end": m.get("end"), "due": m.get("due"), "seats": seats,
                           "q_blind": q_blind,
                           "spread": spread, "p_mid": m.get("mid"), "why": why, "via": m.get("via"),
                           **({"flags": flags} if flags else {}), **({"asks": asks} if asks else {})})
    L.append(C.NOTES / "estimates.jsonl", {"id": fid, "session": session, "market": m["id"],
                                           "question": m.get("question"), "seats": seats, "q_blind": q_blind,
                                           "spread": spread, "why": why, **({"asks": asks} if asks else {})})
    return q_blind, spread


def _collect(root: Path, session: str) -> tuple[dict, list, dict]:
    """The seats' sealed finals, from their private folders: <root>/seat_<role>/<session>/b<k>/finals-<k>.txt (one
    folder per seat instance; Dec 5: the five batches of one role shared <root>/seat_<role>/<session>/, overwrote one
    another's oath and could see one another's models) or, for older sessions, <root>/seat_<role>/<session>/finals*.txt;
    one line a market: `ESTIMATE <id>: <p>% | <the reason in a line>`, then the seat's questions for phase 2,
    `Q <id>: <the fact it lacked>` (Dec 5: 25 seats asked ~130 questions in their replies and the chair copied them into
    the phase 2 briefs by hand). Returns ({market: {seat: (p, why)}}, unreadable lines,
    {market: ["<seat>: <question>", ...]})."""
    out: dict = {}
    problems = []
    asks: dict = {}
    found = (set(Path(root).glob(f"seat_*/{session}/finals*.txt")) |
             set(Path(root).glob(f"seat_*/{session}/*/finals*.txt")))
    # Dec 12: a seat kept its first round as finals-2.round1.txt beside its rewrite; the glob read both, and the old
    # file's answered questions would have come back. Only finals.txt or finals-<k>.txt count; a copy is named.
    files = sorted(f for f in found if re.fullmatch(r"finals(?:-\d+)?\.txt", f.name))
    for f in sorted(found - set(files)):
        role = next(p for p in reversed(f.parts) if p.startswith("seat_"))
        problems.append(f"{role}/{f.parent.name}/{f.name}: a copy, not read (only finals-<k>.txt counts)")
    for f in files:
        role = next(p for p in reversed(f.parts) if p.startswith("seat_"))[len("seat_"):]
        seat = SEAT_FOLDERS.get(role, role.replace("_", " ").capitalize())
        for line in f.read_text().splitlines():
            core = S.line_core(line)
            qa = re.match(r"Q\s+(\d+)\s*:\s*(.+)", core)
            if qa:
                ask = f"{seat}: {qa.group(2).strip()[:300]}"
                if ask not in asks.setdefault(qa.group(1), []):
                    asks[qa.group(1)].append(ask)
                continue
            mt = ESTIMATE.match(core)
            if not mt:
                if re.match(r"ESTIMATE\b", core, re.I):
                    problems.append(f"seat_{role}/{f.name}: {core[:50]}")
                continue
            v = float(mt.group(2))
            v = v / 100 if mt.group(3) or v > 1 else v
            if not 0 < v < 1:
                problems.append(f"seat_{role}/{f.name}: market {mt.group(1)} (not between 0% and 100%)")
                continue
            out.setdefault(mt.group(1), {})[seat] = (v, (mt.group(4) or "").strip())
    return out, problems, asks


def _clip(text: str, n: int) -> str:
    """`text` cut to about n characters at a word boundary, with an ellipsis when it was cut."""
    text = text.strip()
    if len(text) <= n:
        return text
    return text[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _forecast_collect(args, session: str, snap: dict) -> None:
    """The wide council's blind pass: every agenda market's seats, in one go. Prints counts, never a number."""
    found, problems, asks = _collect(Path(args.collect), session)
    agenda = [str(i) for i in snap.get("agenda", [])]
    done = {str(f["market"]) for f in L.forecasts() if f.get("session") == session}
    recorded, short = [], []
    for mid_id in agenda:
        got = found.get(mid_id, {})
        if mid_id in done:
            continue
        if len(got) < args.min_seats:
            short.append((mid_id, sorted(got)))
            continue
        # Dec 13: a cut at 110 characters left later councils' seats half-sentences in notes/estimates.jsonl
        why = "; ".join(f"{k}: {_clip(w, 260)}" for k, (_, w) in sorted(got.items()) if w)
        flags = [f"UNTRADEABLE ({k}): {w[:160]}" for k, (_, w) in sorted(got.items()) if re.search(r"\buntradeable\b", w, re.I)]
        _record_forecast(session, snap["markets"][mid_id], {k: v for k, (v, _) in got.items()}, why, flags,
                         asks.get(mid_id))
        recorded.append(mid_id)
    print(f"Collected the seats' sealed finals ({args.collect}/seat_*/{session}/finals*.txt): {len(recorded)} markets "
          f"recorded now, {len(done & set(agenda))} already on record, {len(agenda)} on the agenda")
    for mid_id, seats in short:
        print(f"  MISSING: market {mid_id}: {len(seats)} seats ({', '.join(seats) or 'none'}), at least "
              f"{args.min_seats} needed: ask the missing seats for its ESTIMATE line, then collect again")
    stray = sorted(set(found) - set(agenda), key=int)
    if stray:
        print(f"  not on the agenda, ignored: {', '.join(stray)}")
    for line in problems:
        print(f"  unreadable: {line}")
    left = [i for i in agenda if i not in done and i not in recorded]
    print("Every agenda market has its blind number: the reveal may start." if not left else
          f"{len(left)} agenda markets have no blind number yet: no reveal until they do.")


def cmd_forecast(args):
    session = _session(args)
    snap = _snapshot(session)
    if args.collect:
        return _forecast_collect(args, session, snap)
    if not args.market or not args.seats:
        sys.exit("forecast takes --market and --seats (one market), or --collect (the seats' files, every market)")
    m = _market(snap, args.market)
    if S.weather_row(m):
        sys.exit(f"{m.get('question')}: a weather market, never forecast or traded (João, 2026-12-06: \"from now on "
                 f"dont trade weather markets\"). A held one rides to its settlement.")
    seats = _parse_seats(args.seats)
    q_blind, spread = _record_forecast(session, m, seats, args.why)
    print(f"Recorded the blind number for {m.get('question')}: {_pct(q_blind)} "
          f"(seats {_pct(min(seats.values()))} to {_pct(max(seats.values()))}, spread {spread * 100:.0f} points)")


def _state() -> dict:
    try:
        return json.loads(C.STATE.read_text())
    except (OSError, ValueError):
        return {}


def _save_state(state: dict) -> None:
    C.STATE.parent.mkdir(parents=True, exist_ok=True)
    C.STATE.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")


def cmd_pause(args):
    st = _state()
    st["paused"] = args.reason
    _save_state(st)
    print(f"PAUSED: {args.reason}. Nothing new is sized until João lifts it (`python -m poly resume`).")


def cmd_resume(args):
    st = _state()
    st.pop("paused", None)
    _save_state(st)
    print("Resumed.")


def cmd_clock(args):
    print({"start": lambda: clock.start(args.depth or "DAILY"), "stop": clock.stop, "done": clock.done,
           "lap": lambda: clock.lap(args.depth, args.stage or "")}[args.action]())


def cmd_status(args):
    st = _state()
    live = st.get("mode") == "live"
    if st.get("paused"):
        print(f"PAUSED: {st['paused']}")
    print(f"Mode: {st.get('mode', 'paper').upper()}" + (f" · wallet {st.get('wallet')}" if live else ""))
    # Every chair reads the notes before its blind scan (Dec 11: three lessons carried crowd moves on held markets)
    priced = wall.priced_notes(C.NOTES)
    if priced:
        print("NOTES LOOK PRICED: " + "; ".join(f"{n} lines {', '.join(map(str, ls))}" for n, ls in priced)
              + ": a blind chair skips those lines; rewrite them price-free after the reveal")
    acct = _held()
    fc = L.forecasts()
    outs = L.outcomes()
    resting = [t for t in L.tickets() if L.resting(t) > 0]
    if not args.sighted:
        print(f"{'Live account (ledger)' if live else 'Paper account'}: cash ${acct['cash']:.2f} · "
              f"{len(acct['positions'])} open positions · {len(resting)} orders resting · {len(fc)} forecasts, "
              f"{sum(1 for f in fc if str(f['market']) in outs)} resolved")
        for (market, side), p in acct["positions"].items():
            last = next((f for f in reversed(fc) if str(f["market"]) == market), {})
            print(f"  held: {last.get('question', market)} ({side}) · our last blind number {_pct(last.get('q_blind'))}")
        return
    mk = L.marks()
    nav = acct["cash"]
    start = L.live_start(st) if live else C.START_CASH
    print(f"{'Live' if live else 'Paper'} account (sighted): cash ${acct['cash']:.2f} · realized P&L "
          f"${acct['realized']:+.2f} · ${acct['reserved']:.2f} reserved by {len(resting)} resting orders")
    for (market, side), p in acct["positions"].items():
        mid = mk.get(market, [(None, None)])[-1][1]
        value = p["shares"] * (mid if side == "YES" else 1 - mid) if mid is not None else p["cost"]
        nav += value
        print(f"  {market} {side} {p['shares']:g} sh · cost ${p['cost']:.2f} · now ${value:.2f} "
              f"({value - p['cost']:+.2f}) · {p['kind']}")
    for t in resting:
        print(f"  resting: {t['id']} {t['action']} {L.resting(t):g} {t['side']} @ {float(t['price']):.3f} until "
              f"{t.get('expires')}{_book_check(t)}")
    if live and st.get("wallet"):
        nav = _wallet_view(st["wallet"], acct, nav)
    print(f"NAV ${nav:.2f} ({(nav / start - 1) * 100:+.1f}% since start)")
    if nav < start * (1 - C.PAUSE_DRAWDOWN) and not st.get("paused"):
        why = _drawdown_pause(acct, st)          # a second read, with the guard against a wallet data hiccup
        print(f"PAUSED: {why}. João decides what happens next." if why else
              "NAV reads under the pause line here, but not on a second read (a wallet data hiccup?): not paused")


PLACE_MINUTES = 20   # the server places a ticket on its next timer run after the journal push (1-10 min)


def _book_check(t: dict, now: float | None = None) -> str:
    """Whether a live order shows in the public book: a level at its price, on its side, holding at least the shares
    it still rests. The executor never reports back, so this is how a cloud session sees that the server placed it.
    The book merges every maker at a price, so it is evidence, not proof."""
    if t.get("mode") != "live" or not t.get("token"):
        return ""
    now = time.time() if now is None else now
    try:
        b = S.fetch_book(str(t["token"]))
    except Exception as e:
        return f" · public book unreadable ({type(e).__name__})"
    px, left = float(t["price"]), L.resting(t, now)
    sizes = [float(x["size"]) for x in (b["bids"] if t.get("action") == "BUY" else b["asks"])
             if abs(float(x["price"]) - px) < 1e-6]
    if sizes and max(sizes) >= left - 1e-6:
        return " · in the public book"
    if sizes:
        return (f" · the public book holds only {max(sizes):g} of its {left:g} at its price: part may have filled "
                f"(`poly sync` books it)")
    if t.get("post_only") is False:          # bought at the ask: it fills at once and leaves nothing in the book
        return (" · bought at the ask: once the server places it, it fills at once and shows in the wallet below, "
                "not in the book (`poly sync` books it)")
    other = b["asks"] if t.get("action") == "BUY" else b["bids"]
    crossed = [float(x["price"]) for x in other
               if (float(x["price"]) <= px + 1e-9 if t.get("action") == "BUY" else float(x["price"]) >= px - 1e-9)]
    if crossed:      # Dec 5: P vs BQP's NO ask fell to our 0.92 bid; a post-only order there is refused, never placed
        return (f" · NOT in the public book, and the other side now sits at {crossed[0]:.3f}, at or through its price: "
                "a post-only order there would cross and the exchange refuses it. Cancel it and re-run `size --live`")
    age = (now - (LV.ts(t.get("ts")) or now)) / 60
    if age < PLACE_MINUTES:
        return f" · not in the public book yet ({age:.0f} min old: the server places it after the journal push)"
    return (" · NOT in the public book: it filled (`poly sync` books it), was taken down, or the server never placed "
            "it (was the journal pushed? is the server's timer running?)")


def _wallet_view(wallet: str, acct: dict, ledger_nav: float) -> float:
    """The wallet's own truth next to the ledger: cash, every position, João's manual ones, claimable winnings."""
    try:
        cash, held = LV.cash(wallet), LV.positions(wallet)
    except Exception as e:
        print(f"Wallet: unreadable right now ({type(e).__name__}); NAV from the ledger")
        return ledger_nav
    mine = {(str(p.get("condition_id") or "").lower(), 0 if side == "YES" else 1): p
            for (_m, side), p in acct["positions"].items()}
    value = sum(w["value"] for w in held)
    print(f"Wallet: cash ${cash:.2f} pUSD · {len(held)} positions worth ${value:.2f}" if cash is not None else
          f"Wallet: cash unreadable (no Polygon node answered) · {len(held)} positions worth ${value:.2f}")
    for w in held:
        print(f"  wallet: {(w['title'] or '')[:60]} · {w['outcome']} {w['shares']:g} sh · value ${w['value']:.2f}"
              f"{_wallet_tag(w, mine, _council_tokens())}")
    return cash + value if cash is not None else ledger_nav


def _council_tokens() -> dict:
    """Every (condition id, outcome index) the council ever traded live (open, sold or settled) -> whether one of its
    orders there still rests in the ledger."""
    out: dict = {}
    for t in L.tickets():
        if (t.get("mode") or "paper") == "live" and t.get("condition_id"):
            key = (str(t["condition_id"]).lower(), 0 if t.get("side") == "YES" else 1)
            out[key] = out.get(key, False) or L.resting(t) > 0
    return out


def _wallet_tag(w: dict, mine: dict, council: dict) -> str:
    """The note beside one wallet position. Dec 7: three lost weather bets the ledger had already settled showed as
    "[MANUAL: not the council's] [resolved: claim it on polymarket.com]", worth $0 and nothing to claim. Dec 8: a buy
    at the ask that filled before `sync` booked it showed as "[settled in the ledger]": the ledger still had it
    resting."""
    key = (w["condition_id"], w["outcome_index"])
    p = mine.get(key)
    if p:
        tag = f" [the ledger has {p['shares']:g} sh]" if abs(p["shares"] - w["shares"]) > 0.05 else ""
    elif key in council:
        tag = (" [an order that filled: `poly sync` books it]" if isinstance(council, dict) and council[key]
               else " [settled in the ledger]")
    else:
        tag = " [MANUAL: not the council's]"
    if w["redeemable"]:
        tag += (" [resolved: claim it on polymarket.com]" if w["value"] >= 0.005 else
                " [resolved: lost, nothing to claim]")
    return tag


# ---- phase 2: sighted ----

def cmd_reveal(args):
    session = _session(args)
    snap = _snapshot(session)
    ids = [args.market] if args.market else snap.get("agenda", [])
    fc = {str(f["market"]): f for f in L.forecasts() if f.get("session") == session}
    lines = [f"REVEAL {session} (sealed {snap.get('taken')}). Phase 2: the council's blind numbers are already written."]
    for mid_id in ids:
        m = _market(snap, mid_id)
        q = _quote(m)
        if args.live:
            q = _live(m, q)
        f = fc.get(str(m["id"]), {})
        ours = f.get("q_blind")
        gap = f" · ours {_pct(ours)} · gap {(ours - q.mid) * 100:+.1f} points" if ours is not None else ""
        lines.append(f"- {m.get('question')} [{m.get('lane')}] id {m['id']}")
        lines.append(f"    YES bid {q.bid:.3f} / ask {q.ask:.3f} (mid {q.mid:.3f}, last {m.get('last')}) · spread "
                     f"{q.spread * 100:.1f} · fee {q.fee_rate:g} · min {q.min_size:g} sh · tick {q.tick:g}{gap}"
                     f"{_one_sided(q)}")
        lines.append(f"    moved {(m.get('move1d') or 0) * 100:+.1f} points in a day, "
                     f"{(m.get('move1w') or 0) * 100:+.1f} in a week · 24h volume ${m.get('volume24h') or 0:,.0f} · "
                     f"liquidity ${m.get('liquidity') or 0:,.0f}")
    print("\n".join(lines))
    # Kept for `p2brief` (Dec 13: an EVENT council has no shortlist, so its phase 2 brief carried no price, no move and
    # no time, and the chair typed the reveal's quote in by hand). Appended, so a later `--market` reveal adds to it.
    C.DEBATES.mkdir(parents=True, exist_ok=True)
    with open(C.DEBATES / f"{session}-reveal.txt", "a") as fh:
        fh.write(f"== reveal at {time.strftime('%Y-%m-%d %H:%M', time.gmtime())} UTC "
                 f"({'live book' if args.live else 'sealed quote'}) ==\n" + "\n".join(lines) + "\n")


def _forecast_row(session: str, market: str) -> dict:
    rows = [f for f in L.forecasts() if f.get("id") == f"{session}:{market}"]
    if not rows:
        sys.exit(f"no blind forecast for market {market} in session {session}: phase 1 comes first")
    return rows[-1]


def _offline() -> bool:
    """POLY_OFFLINE=1: no wallet or sync calls from `size` and `shortlist` (offline runs and the tests)."""
    import os
    return bool(os.environ.get("POLY_OFFLINE"))


def _limits() -> dict:
    """João's server's own limits, as he last reported them (`poly server`), else its defaults."""
    st = _state()
    return {"day": float(st.get("server_day_usd") or C.EXECUTOR_DAY_USD),
            "order": float(st.get("server_order_usd") or C.EXECUTOR_ORDER_USD),
            "open": int(st.get("server_open_orders") or C.EXECUTOR_OPEN_ORDERS)}


def _resting_orders() -> int:
    """Live orders the ledger still counts as open: bids and offers resting, a bought-at-the-ask order whose rest
    still sits in the book, and tickets the server has not placed yet (sync books the fills first)."""
    return sum(1 for t in L.tickets() if t.get("mode") == "live" and L.resting(t) > 0)


def _no_slot(maker: bool, resting: int | None = None) -> str:
    """Why João's server could not take one more order now ('' if it could). It keeps at most max_open_orders open,
    of every kind, and places nothing while they are all taken: a ticket that waits goes stale after 3 hours. A bid
    that would rest may not take the last slot, which stays free for a buy at the ask or a sale."""
    lim = _limits()["open"]
    n = _resting_orders() if resting is None else resting
    fix = "cancel the least useful resting bid (`python -m poly cancel --ticket ID`), or pass"
    if n >= lim:
        return f"the server keeps at most {lim} orders open and {n} are open now, so it would place nothing: {fix}"
    if maker and n >= lim - 1:
        return (f"{n} of the server's {lim} open-order slots are taken and the last stays free for a buy at the ask "
                f"or a sale: {fix}")
    return ""


def _live_book(acct: dict, st: dict, notes: list) -> B.Book:
    """The caps' view for a live decision: the ledger, then what João's server and wallet can actually do. The
    ledger books a resolved bet's payout at once, but the wallet holds it only once João claims it on
    polymarket.com; the server can spend only the wallet's pUSD, less the orders still resting."""
    bk = L.sizing_book(acct)
    if st.get("mode") != "live":
        return bk
    bk.day_left, bk.order_max = _server_day_left(), _limits()["order"]
    if _offline():
        return bk
    try:
        wallet = LV.cash(st["wallet"]) if st.get("wallet") else None
    except Exception:
        wallet = None
    if wallet is None:
        notes.append("Wallet: unreadable right now (no Polygon node answered); sized on the ledger's cash")
        return bk
    spend = max(0.0, wallet - acct.get("reserved", 0.0))
    if spend < bk.cash - 0.005:
        notes.append(f"Wallet: ${wallet:.2f} pUSD, ${spend:.2f} once the resting orders are paid: less than the "
                     f"ledger's ${bk.cash:.2f} (winnings not claimed on polymarket.com yet, or fills not synced), so "
                     f"sizing uses the wallet")
        bk.cash = spend
    return bk


def _nav_now(acct: dict, st: dict) -> tuple[float, str]:
    """Marked NAV, quietly, and where it came from: the wallet's cash and positions when live and readable, else
    the ledger at its marks. A wallet read that shows under half the ledger's open positions is a data hiccup, not
    a loss: the ledger's marks are used then, so a glitch never pauses the council."""
    if st.get("mode") == "live" and st.get("wallet") and not _offline():
        try:
            cash, held = LV.cash(st["wallet"]), LV.positions(st["wallet"])
            mine = len(acct["positions"])
            if cash is not None and not (mine >= 2 and len(held) < mine / 2):
                return cash + sum(float(w.get("value") or 0.0) for w in held), "the wallet"
        except Exception:   # noqa: BLE001  (no node or no data API: the ledger's marks)
            pass
    mk = L.marks()
    nav = acct["cash"]
    for (market, side), p in acct["positions"].items():
        mid = mk.get(market, [(None, None)])[-1][1]
        nav += p["shares"] * (mid if side == "YES" else 1 - mid) if mid is not None else p["cost"]
    return nav, "the ledger's marks"


def _drawdown_pause(acct: dict, st: dict) -> str:
    """The pause line, checked before anything new is sized (not only at the end-of-council status): NAV more than
    PAUSE_DRAWDOWN under the start pauses the council for João. Returns the pause reason, or '' if not paused."""
    if st.get("paused"):
        return st["paused"]
    start = L.live_start(st) if st.get("mode") == "live" else C.START_CASH
    nav, source = _nav_now(acct, st)
    if nav < start * (1 - C.PAUSE_DRAWDOWN):
        st["paused"] = f"NAV ${nav:.2f} ({source}) is more than {C.PAUSE_DRAWDOWN:.0%} under the start"
        _save_state(st)
        return st["paused"]
    return ""


def _fresh_account(st: dict, notes: list) -> dict:
    """Live: book the latest fills first, so a filled order no longer counts as resting."""
    if st.get("mode") == "live" and not _offline():
        try:
            notes.append(_sync())
        except (SystemExit, Exception) as e:   # noqa: BLE001
            notes.append(f"Sync failed ({type(e).__name__}): an order that filled may still count as resting")
    return _held()


def _server_day_left(now: float | None = None) -> float:
    """What João's server will still buy in its rolling 24 hours (C.EXECUTOR_DAY_USD, its max_day_usd): every live
    BUY ticket written in the last 24 hours counts in full, as the server counts every buy it placed, cancelled
    ones too. A ticket over the limit would wait on the server and go stale unplaced."""
    now = time.time() if now is None else now
    spent = sum(float(t.get("price") or 0) * float(t.get("shares") or 0) for t in L.tickets()
                if t.get("mode") == "live" and t.get("action") == "BUY" and now - (LV.ts(t.get("ts")) or 0) < 86400)
    return max(0.0, _limits()["day"] - spent)


def cmd_server(args):
    """Record the server's daily buying limit after João changed it on his server (only his word sets it)."""
    st = _state()
    changes = {"server_day_usd": args.day_usd, "server_order_usd": args.order_usd,
               "server_open_orders": args.open_orders}
    if any(v is not None for v in changes.values()):
        if not args.why.strip():
            sys.exit("--why: what João said, and when")
        for k, v in changes.items():
            if v is not None:
                st[k] = v
                st[f"{k}_why"] = args.why.strip()
        _save_state(st)
    lim = _limits()
    print(f"The server buys at most ${lim['day']:g} in any 24 hours ({st.get('server_day_usd_why') or 'the default'}); "
          f"${_server_day_left():.2f} of it is left now.")
    print(f"One order at most ${lim['order']:g} ({st.get('server_order_usd_why') or 'the default'}); at most "
          f"{lim['open']} orders resting at once ({st.get('server_open_orders_why') or 'the default'}), "
          f"{_resting_orders()} are open now.")


BAND_WHY = f"our side priced outside {C.SIDE_PRICE_BAND[0] * 100:.0f}-{C.SIDE_PRICE_BAND[1] * 100:.0f}c"
DAYS_WHY = f"due past {C.DAYS_BAND[1]:g} days"


def _days_left(m: dict, now: float | None = None) -> float | None:
    """Days to a snapshot market's due date (`scan.due`; its scheduled end in a snapshot older than Dec 7), or None
    when it has none."""
    end = S._time(m.get("due") or m.get("end"))
    return (end - (time.time() if now is None else now)) / 86400 if end else None


def _why_not(reason: str) -> str:
    """A PASS reason, bucketed for the shortlist's count line."""
    for key, label in (("c band", BAND_WHY), ("-day limit", DAYS_WHY),
                       ("edge", "edge under the bar"), ("gap", "gap under twice the cost"), ("spread", "spread too wide"),
                       ("no gap", "no gap"), ("no two-sided", "no two-sided book"), ("positions", "positions cap"),
                       ("minimum", "under the minimum order")):
        if key in reason:
            return label
    return reason


def cmd_shortlist(args):
    """PHASE 2: the agenda's new markets that are worth buying now at the council's blind number (`size`'s own
    arithmetic: blend, the 75-95c band, the 30-day limit, fee, the stake, caps), the soonest due first (João,
    2026-12-06: "when analyzing start from the closest to end markets, and if we find edge there, we take position
    there"). The chair works down it one market at a time; re-run it after every few orders, since the prices and the
    room move."""
    session = _session(args)
    snap = _snapshot(session)
    fc = {str(f["market"]): f for f in L.forecasts() if f.get("session") == session}
    st = _state()
    notes: list = []
    acct = _fresh_account(st, notes) if args.live else _held()
    paused = _drawdown_pause(acct, st)
    if paused:
        notes.insert(0, f"PAUSED ({paused}): nothing new is sized until João lifts it; review the held markets only")
    bk = _live_book(acct, st, notes)
    held = {m for m, _ in acct["positions"]}
    decided = {str(f["market"]) for f in L.forecasts() if f.get("session") == session and f.get("decision")}
    agenda = [str(i) for i in snap.get("agenda", [])]
    trades, near, passes, missing, stale = [], [], {}, [], 0
    now = time.time()
    for mid_id in agenda:
        if mid_id in held or mid_id in decided:
            continue
        m = snap["markets"][mid_id]
        if S.weather_row(m):          # never on an agenda since 2026-12-06; an older snapshot may still hold one
            passes[S.WEATHER_WHY] = passes.get(S.WEATHER_WHY, 0) + 1
            continue
        f = fc.get(mid_id)
        if f is None:
            missing.append(mid_id)
            continue
        quote = _quote(m)
        if args.live:
            try:
                quote = _live(m, quote)
            except Exception:
                stale += 1
        if not (0 < quote.bid < quote.ask < 1):
            passes["no two-sided book"] = passes.get("no two-sided book", 0) + 1
            continue
        q = B.blend(f["q_blind"], quote.mid)
        plan = B.entry(q, quote, bk, mid_id, group=m.get("event") or None, seat_spread=f.get("spread", 0.0),
                       days=_days_left(m, now))
        row = (m, f, quote, q, plan)
        if plan.ok:
            trades.append(row)
        else:
            why = _why_not(plan.reason)
            passes[why] = passes.get(why, 0) + 1
            # A near miss is one a phase 2 fact could still turn into a trade: never a wide book, a market due past
            # the 30 days, or a side the market prices outside the band (a long shot stays a long shot)
            fixable = why not in ("spread too wide", DAYS_WHY, BAND_WHY)
            if abs(f["q_blind"] - quote.mid) >= C.NEAR_GAP and fixable:
                near.append(row)

    def days(m: dict) -> float:
        left = _days_left(m, now)
        return max(1.0, left) if left is not None else 30.0

    def per_day(r) -> float:          # expected profit per dollar per day the money is locked
        plan = r[4]
        return plan.net / (plan.price + plan.fee) / days(r[0])

    room_left = min(bk.cash, C.CAP_DEPLOYED * bk.nav - bk.deployed,
                    bk.day_left if bk.day_left is not None else float("inf"))
    binds = sum(r[4].notional for r in trades) > room_left + 1e-9
    # The soonest-ending first, by whole days left (João, 2026-12-06), and within a day the best return per day the
    # money is locked: the money goes to the quickest edges, and it comes back soonest
    trades.sort(key=lambda r: (math.floor(days(r[0])), -per_day(r)))
    near.sort(key=lambda r: (math.floor(days(r[0])), -abs(r[1]["q_blind"] - r[2].mid)))
    # Linked bets: a name this market rides on that a held bet, a resting bid or another trade on the list shares
    # (three Iran markets, two ministers of one government: one piece of news can move them all).
    owned: dict = {}
    for (mk, _side), p in acct["positions"].items():
        for nm in S.names(p.get("question") or ""):
            owned.setdefault(nm, []).append(f"held {mk}")
    for t in L.tickets():
        if ((t.get("mode") or "paper") == st.get("mode", "paper") and t.get("action") == "BUY"
                and L.resting(t) > 0 and str(t.get("market")) not in held):
            for nm in S.names(t.get("question") or ""):
                owned.setdefault(nm, []).append(f"bid {t.get('market')}")
    listed: dict = {}
    for i, r in enumerate(trades, 1):
        for nm in S.names(r[0].get("question") or ""):
            listed.setdefault(nm, []).append(f"#{i}")

    def linked(i: int, m: dict) -> str:
        hits = []
        for nm in sorted(S.names(m.get("question") or "")):
            others = owned.get(nm, []) + [x for x in listed.get(nm, []) if x != f"#{i}"]
            if others:
                hits.append(f"{nm} ({', '.join(others[:4])}{' ...' if len(others) > 4 else ''})")
        return (f"\n     linked? {'; '.join(hits)}: if one piece of news moves them together, size them with "
                f"--group <topic>") if hits else ""
    lines = [f"SHORTLIST {session} · {len(agenda)} agenda markets: {len(held & set(agenda))} held (review them "
             f"first), {len(decided & set(agenda) - held)} already decided, {len(trades)} trade at our blind number, "
             f"{len(near)} near misses, {sum(passes.values()) - len(near)} no trade",
             f"Ranked soonest due first (João, 2026-12-06), the best return per day first within a day; only sides "
             f"priced {C.SIDE_PRICE_BAND[0] * 100:.0f}-{C.SIDE_PRICE_BAND[1] * 100:.0f}c that our blend rates higher "
             f"still, in markets due within {C.DAYS_BAND[1]:g} days: "
             + (f"these trades need ${sum(r[4].notional for r in trades):.2f} and the room is ${room_left:.2f}, so "
                f"the money runs out before the list does" if binds else
                f"the room (${room_left:.2f}) holds every trade on the list")]

    def show(i, r, tag=""):
        m, f, quote, q, plan = r
        worth = (f" · worth ${plan.shares * plan.net:+.2f}, {per_day(r) * 100:.2f}% a day for {days(m):.0f} days"
                 if plan.ok else f" · {plan.reason}")
        return (f"{i:>3}. {str(m.get('question'))[:78]} (id {m['id']}, {m.get('lane')}){tag}\n"
                f"     ours {_pct(f['q_blind'])} (seats {f.get('spread', 0) * 100:.0f} points apart) · market "
                f"{_pct(quote.mid)} (bid {quote.bid:.3f} / ask {quote.ask:.3f}) · blend {_pct(q)}"
                + (f" · {plan.reason} · ${plan.notional:.2f}" if plan.ok else "") + worth
                + (linked(i, m) if plan.ok else "")
                + "".join(f"\n     FLAG {x}: the chair passes unless the rules are clear after all" for x in f.get("flags") or []))

    lines += [show(i, r) for i, r in enumerate(trades, 1)]
    if near:
        lines.append(f"Near misses (ours {C.NEAR_GAP * 100:.0f}+ points from the market, no trade at the blind number: "
                     f"after the trades, only if phase 2 finds a fact that moves us further from the market):")
        lines += [show(i, r) for i, r in enumerate(near, len(trades) + 1)]
    if passes:
        lines.append("No trade: " + ", ".join(f"{k} {v}" for k, v in sorted(passes.items(), key=lambda kv: -kv[1])))
    if missing:
        lines.append(f"NO BLIND NUMBER (never sized): {', '.join(missing)}")
    if stale:
        lines.append(f"{stale} live books unreadable: the scan's sealed price was used for them")
    deployed = bk.deployed
    room = f"Room: ${bk.cash:.2f} cash free · ${deployed:.2f} deployed of the {C.CAP_DEPLOYED:.0%} cap (NAV ${bk.nav:.2f})"
    room += f" · {bk.positions} of {C.CAP_POSITIONS} positions"
    if bk.day_left is not None:
        room += f" · the server's 24-hour limit leaves ${bk.day_left:.2f}"
    if st.get("mode") == "live":
        room += f" · {_resting_orders()} of the server's {_limits()['open']} open-order slots taken"
    lines.append(room)
    lines += notes
    text = "\n".join(lines)
    print(text)
    out = C.DEBATES / f"{session}-shortlist.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + "\n")


def _recyclable(acct: dict, skip: str) -> list[dict]:
    """Held bets whose side bids C.RECYCLE_AT or more now, the highest bid first: what `size` sells to fund a bet
    that lacks cash (João, 2026-12-08: "Sell 98c+ only to fund a new bet"). Never the market being sized, one with an
    order resting on it, or a weather market (it rides to its settlement). Live bids come from the CLOB book of the
    token the bet was bought with; `now` is what selling at the server's price ceiling fills at once (the bids at or
    over it), the rest resting there."""
    weather = _held_weather(acct, [])
    tix = L.tickets()
    out = []
    for (mid_id, side), pos in acct["positions"].items():
        if mid_id == str(skip) or mid_id in weather or _busy(mid_id) or pos.get("shares", 0) <= 0:
            continue
        buy = next((t for t in reversed(tix) if str(t.get("market")) == mid_id and t.get("side") == side
                    and t.get("action") == "BUY"), {})
        try:
            if buy.get("token"):
                b = S.fetch_book(str(buy["token"]))
                bids = sorted(((float(x["price"]), float(x["size"])) for x in b["bids"]), reverse=True)
                bid, rate, exp = b["bid"], float(buy.get("fee_rate") or 0.0), float(buy.get("fee_exp") or 1.0)
            else:                                            # paper: the public quote of the market
                q = S.quote(S.fetch_market(mid_id))
                bid = q["bid"] if side == "YES" else (None if q["ask"] is None else 1 - q["ask"])
                bids, rate, exp = [(bid, pos["shares"])] if bid is not None else [], q["fee_rate"], q["fee_exp"]
        except Exception:
            continue
        if bid is None or bid < C.RECYCLE_AT - 1e-9:
            continue
        left, now = float(pos["shares"]), 0.0
        for price, size in bids:
            if price < C.EXECUTOR_PRICE_MAX - 1e-9 or left <= 0:
                break
            take = min(size, left)
            now, left = now + take * price, left - take
        out.append({"market": mid_id, "side": side, "shares": float(pos["shares"]), "bid": float(bid), "now": now,
                    "rests": max(left, 0.0), "kind": pos.get("kind"), "buy": buy, "fee_rate": rate, "fee_exp": exp,
                    "question": buy.get("question") or pos.get("question") or mid_id})
    return sorted(out, key=lambda r: (-r["bid"], r["market"]))


def _recycle(session: str, need: float, fund: str, cands: list[dict], record: bool, live: bool, hours: float) -> float:
    """Sell held bets from `cands` (highest bid first, whole) until about `need` dollars are freed: limits at the
    server's price ceiling, filling at the bids over it. Prints each sale; with `record`, writes the SELL tickets
    (paper: filled at the bid). Returns the dollars the sales should bring."""
    got = 0.0
    for c in cands:
        if got >= need - 1e-9:
            break
        value = c["now"] + c["rests"] * C.EXECUTOR_PRICE_MAX
        got += value
        print(f"  SELL {c['shares']:g} {c['side']} of {c['question']} ({c['market']}): bid {c['bid']:.3f}, about "
              f"${value:.2f}" + (f" ({c['rests']:g} shares rest at {C.EXECUTOR_PRICE_MAX:g} for want of bids)"
                                if c["rests"] > 1e-9 else ""))
        if not record:
            continue
        n = sum(1 for t in L.tickets() if str(t.get("market")) == c["market"]) + 1
        fee = B.taker_fee(c["bid"], c["fee_rate"], c["fee_exp"])
        base = {"id": f"{session}:{c['market']}:{n}", "session": session, "market": c["market"],
                "question": c["question"], "side": c["side"], "action": "SELL", "kind": c["kind"], "fee": fee,
                "maker": False, "why": "RECYCLE", "fund": str(fund)}
        if live:
            b = c["buy"]
            if not b.get("condition_id") or not b.get("token"):
                print(f"    not recorded: its buy ticket has no token to sell with")
                continue
            L.append(C.TICKETS, {**base, "price": C.EXECUTOR_PRICE_MAX, "shares": _cents_down(c["shares"]),
                                 "mode": "live", "status": "open", "post_only": False,
                                 "expires": LV.iso(time.time() + hours * 3600),
                                 "condition_id": str(b["condition_id"]).lower(), "slug": b.get("slug"),
                                 "token": b["token"], "fee_rate": c["fee_rate"], "fee_exp": c["fee_exp"]})
        else:
            L.append(C.TICKETS, {**base, "price": c["bid"], "shares": c["shares"], "mode": "paper",
                                 "status": "filled", "fill_price": c["bid"]})
    return got


def _recycling() -> list[dict]:
    """Sales `size` recorded to fund a bet that are still resting (or not yet booked by `poly sync`)."""
    return [t for t in L.tickets() if t.get("why") == "RECYCLE" and L.resting(t) > 0]


def cmd_size(args):
    session = _session(args)
    snap = _snapshot(session)
    m = _market(snap, args.market)
    if S.weather_row(m):
        sys.exit(f"{m.get('question')}: a weather market. Nothing is sized or bought in one (João, 2026-12-06: \"from "
                 f"now on dont trade weather markets\").")
    quote = _live(m, _quote(m)) if args.live else _quote(m)
    f = _forecast_row(session, m["id"])
    q_inf = args.q_informed if args.q_informed is not None else f["q_blind"]   # a fraction: prob_arg parsed it
    q = B.blend(q_inf, quote.mid)
    st = _state()
    live = st.get("mode") == "live"
    if st.get("paused"):
        sys.exit(f"PAUSED ({st['paused']}): nothing new is sized until João lifts it")
    if live and _busy(m["id"]):
        sys.exit(f"order {_busy(m['id'])[0]['id']} is still resting on this market: cancel it first "
                 f"(python -m poly cancel --ticket ID)")
    if live and args.record and (not m.get("condition_id") or len(m.get("tokens") or []) < 2):
        sys.exit("this market's snapshot has no condition id or tokens, so its fills could not be found: rescan")
    notes: list = []
    acct = _fresh_account(st, notes) if args.record or args.live else _held()
    if (args.record or args.live) and _drawdown_pause(acct, st):
        sys.exit(f"PAUSED ({st['paused']}): nothing new is sized until João lifts it")
    bk = _live_book(acct, st, notes)
    for line in notes:
        print(line)
    group = args.group or m.get("event") or None
    how = "make" if args.maker else "take" if args.taker else "best"
    plan = B.entry(q, quote, bk, str(m["id"]), group=group, kind=args.kind, seat_spread=f.get("spread", 0.0),
                   how=how, days=_days_left(m))
    if live and plan.ok and _no_slot(plan.maker):
        plan = B.Plan(False, _no_slot(plan.maker), side=plan.side, take_why=plan.take_why)
    print(f"{m.get('question')}: blind {_pct(f['q_blind'])} · informed {_pct(q_inf)} · market {_pct(quote.mid)} "
          f"· blend {_pct(q)}")
    for x in f.get("flags") or []:
        print(f"FLAG {x}: pass with --chair-pass unless phase 2 found the rules clear after all")
    if plan.take_why:
        print(f"At the ask: {plan.take_why}; a bid resting inside the spread is tried instead")
    if plan.ok:
        print(f"TRADE {plan.reason} · ${plan.notional:.2f} ({plan.notional / bk.nav:.1%} of NAV) · wins "
              f"${plan.wins:.2f} if it is right · edge {plan.net * 100:.1f} points after costs · full Kelly "
              f"{plan.kelly:.1%}")
    else:
        print(f"PASS: {plan.reason}")
    if group and (args.group or plan.ok):
        print(_group_line(acct, group, str(m["id"]), m.get("question") or "", plan.notional if plan.ok else 0.0,
                          bk.nav))
    short = plan.want - plan.room
    if (plan.ok or plan.stake > 0) and not args.chair_pass and plan.binding in B.RECYCLABLE and short >= 1.0 - 1e-9:
        waiting = _recycling()
        if waiting:
            sys.exit(f"SHORT OF CASH: ${short:.2f} more would fund this bet in full, and {len(waiting)} sale(s) to fund "
                     f"a bet are still resting or unbooked ({', '.join(t['id'] for t in waiting)}). Wait for them "
                     f"(`python -m poly status --sighted`, then `python -m poly sync`) and run this line again, or "
                     f"cancel them (`python -m poly cancel --ticket ID --why ..`).")
        cands = _recyclable(acct, str(m["id"]))
        if cands:
            print(f"SHORT OF CASH: the bet wants ${plan.want:.2f}; {plan.binding} leaves ${plan.room:.2f}. Held bets "
                  f"bidding {C.RECYCLE_AT * 100:.0f}c+ are sold to fund it, the highest bid first (João, 2026-12-08: "
                  f"\"Sell 98c+ only to fund a new bet\"):")
            got = _recycle(session, short, str(m["id"]), cands, bool(args.record), live, args.hours)
            if not args.record:
                print(f"With --record these sales are recorded instead of the bet (about ${got:.2f}); then the same "
                      f"line again once they have filled.")
                return
            print(f"Recorded the sales (about ${got:.2f}), not the bet. " + (
                "Push the journal; once they fill (`python -m poly status --sighted`, then `python -m poly sync`), "
                "run this same size line again." if live else "Sold on paper: run this same size line again."))
            return
    if args.chair_pass and not args.chair_pass.strip():
        sys.exit("--chair-pass needs the reason, in words")
    chair = args.chair_pass.strip() if args.chair_pass else ""
    if chair:
        print(f"PASS (chair): {chair}" + ("" if plan.ok else " (the tool passed too)"))
    if args.record:
        decision = (f"PASS (chair): {chair}" + (f" [the tool: TRADE {plan.reason}]" if plan.ok else
                                                 f" [the tool: PASS: {plan.reason}]") if chair
                    else plan.reason if plan.ok else f"PASS: {plan.reason}")
        L.append(C.FORECASTS, {"id": f["id"], "q_informed": q_inf, "q_blend": q, "p_reveal": quote.mid,
                               "decision": decision, "kind": args.kind})
        if plan.ok and not chair:
            n = sum(1 for t in L.tickets() if str(t.get("market")) == str(m["id"])) + 1
            base = {"id": f"{session}:{m['id']}:{n}", "session": session, "market": str(m["id"]),
                    "question": m.get("question"), "group": group, "lane": m.get("lane"), "side": plan.side,
                    "action": "BUY", "kind": args.kind, "price": plan.price, "fee": plan.fee, "maker": plan.maker,
                    "exit": args.exit, "q": plan.q, "mid": plan.mid, "market_end": m.get("end"), "due": m.get("due")}
            if live:
                t = L.append(C.TICKETS, {**base, **_order_fields(m, plan.side, plan.maker, quote, args.hours),
                                         "shares": _cents_down(plan.shares)})
                how_long = (f"a bid resting for {args.hours:g} hours" if plan.maker else
                            f"bought at the ask (any part the ask no longer covers rests for {args.hours:g} hours)")
                print(f"Recorded LIVE order {t['id']}: BUY {t['shares']:g} {plan.side} @ {plan.price:.3f}"
                      f"{' post-only' if plan.maker else ''}, {how_long}. The executor on João's server places it "
                      f"once the journal is pushed; `python -m poly sync` books what fills.")
            else:
                fill = max(plan.price, plan.mid) if plan.maker else plan.price
                t = L.append(C.TICKETS, {**base, "shares": plan.shares, "mode": "paper", "status": "filled",
                                         "fill_price": fill})
                print(f"Recorded paper ticket {t['id']}: filled at {fill:.3f} (paper fills at the mid for a maker)")
        else:
            print("Recorded the informed estimate and the pass." + (" No ticket written." if chair else ""))


def _ceiling(verdict: str, price: float) -> tuple[str, float, str]:
    """A review's verdict inside João's server's price ceiling (EXECUTOR.md `price_max`: no order over 98c, buy or
    sell; a ticket over it is skipped unplaced). An EXIT is limited at the ceiling, where it fills at the bids over
    it. Returns (verdict, price, a note for the decision)."""
    top = C.EXECUTOR_PRICE_MAX
    if verdict == "EXIT" and price > top + 1e-9:
        return verdict, top, f"; limited at the server's {top * 100:.0f}c ceiling, it fills at the bids over it"
    return verdict, price, ""


def cmd_review(args):
    """A held position after the blind re-estimate: HOLD, or EXIT once the market is SELL_GAP over our number
    (design section 8)."""
    session = _session(args)
    snap = _snapshot(session)
    m = _market(snap, args.market)
    quote = _live(m, _quote(m)) if args.live else _quote(m)
    acct = _held()
    sides = [side for (mk, side) in acct["positions"] if mk == str(m["id"])]
    if not sides:
        sys.exit(f"no open position in market {m['id']}")
    side = sides[0]
    pos = acct["positions"][(str(m["id"]), side)]
    f = _forecast_row(session, m["id"])
    q_inf = args.q_informed if args.q_informed is not None else f.get("q_informed", f["q_blind"])
    q = B.blend(q_inf, quote.mid)
    verdict, price, edge = B.review(q, quote, side)
    verdict, price, ceiling = _ceiling(verdict, price)
    print(f"{m.get('question')} ({side}, {pos['shares']:g} sh): blend {_pct(q)} vs market {_pct(quote.mid)} · "
          f"edge {edge * 100:+.1f} points on our side · {verdict}" + (f" at {price:.3f}" if price else "") + ceiling
          + _one_sided(quote))
    if pos.get("kind") == "catalyst" and pos.get("exit"):
        print(f"  catalyst exit plan: {pos['exit']}")
    if args.record and verdict in ("SELL", "EXIT") and _state().get("mode") == "live" and _no_slot(False):
        sys.exit(f"Not recorded: {_no_slot(False)}. Then record the {verdict} again.")
    if args.record:               # every verdict keeps the council's informed number for the scorecard
        L.append(C.FORECASTS, {"id": f["id"], "q_informed": q_inf, "q_blend": q, "p_reveal": quote.mid,
                               "decision": f"{verdict} {side}" + (f" at {price:.3f}" if price else "") +
                                           f" (edge {edge * 100:+.1f} points{ceiling})"})
    if args.record and verdict in ("SELL", "EXIT"):
        bid, ask = quote.of(side)
        mid = (bid + ask) / 2
        if _state().get("mode") != "live" and price < mid - C.PAPER_SELL_THROUGH_MID - 1e-9:
            print(f"Not booked: a {verdict} at {price:.3f} is more than {C.PAPER_SELL_THROUGH_MID * 100:.0f} points under "
                  f"the mid {mid:.3f}, a hollow book the executor would not sell into either. The number is recorded; "
                  f"the next council re-decides once the book refills.")
            return
        taker = verdict == "EXIT" and price <= bid + 1e-9
        fee = B.taker_fee(price, quote.fee_rate, quote.fee_exp) if taker else 0.0
        n = sum(1 for t in L.tickets() if str(t.get("market")) == str(m["id"])) + 1
        base = {"id": f"{session}:{m['id']}:{n}", "session": session, "market": str(m["id"]),
                "question": m.get("question"), "side": side, "action": "SELL", "kind": pos["kind"],
                "price": price, "fee": fee, "maker": not taker, "why": verdict}
        if _state().get("mode") == "live":
            if _busy(m["id"]):
                sys.exit(f"order {_busy(m['id'])[0]['id']} is still resting on this market: cancel it first")
            t = L.append(C.TICKETS, {**base, **_order_fields(m, side, not taker, quote, args.hours),
                                     "shares": _cents_down(pos["shares"])})
            print(f"Recorded LIVE {verdict} order {t['id']}: SELL {t['shares']:g} {side} @ {price:.3f}, good for "
                  f"{args.hours:g} hours. The executor places it; `python -m poly sync` books what fills.")
        elif not taker and price > mid + 1e-9:
            # A maker offer above the mid cannot fill now. On paper it rests until a later mark shows a bid at its
            # limit (`mark` fills it there) or it expires: never booked under its limit (the Dec 4 Mario sale was).
            if _busy(m["id"]):
                sys.exit(f"order {_busy(m['id'])[0]['id']} is still resting on this market: cancel it first")
            t = L.append(C.TICKETS, {**base, "shares": pos["shares"], "mode": "paper", "status": "open",
                                     "expires": LV.iso(time.time() + C.PAPER_REST_HOURS * 3600)})
            print(f"Recorded a paper {verdict} of {pos['shares']:g} shares at {price:.3f}, resting above the mid "
                  f"({mid:.3f}) until {t['expires']}: it fills at {price:.3f} only if a later mark's bid reaches it.")
        else:
            fill = max(price, bid) if taker else min(price, mid)   # a limit under the bid fills at the bid
            L.append(C.TICKETS, {**base, "shares": pos["shares"], "mode": "paper", "status": "filled",
                                 "fill_price": fill})
            print(f"Recorded a paper {verdict} of {pos['shares']:g} shares at {fill:.3f}.")


def cmd_correct(args):
    """PHASE 2: correct a recorded informed number (a fact the research missed) without a new ticket. The first
    number is kept as `q_informed_first`; the decision and any ticket stand, and the chair says so in the decision."""
    session = _session(args)
    f = _forecast_row(session, args.market)
    p = args.p_reveal if args.p_reveal is not None else f.get("p_reveal")
    if p is None:
        p = _quote(_market(_snapshot(session), args.market)).mid
    q = B.blend(args.q_informed, p)
    row = {"id": f["id"], "q_informed": args.q_informed, "q_blend": q, "p_reveal": p, "correction": args.why}
    if f.get("q_informed") is not None and f.get("q_informed_first") is None:
        row["q_informed_first"] = f["q_informed"]
    L.append(C.FORECASTS, row)
    was = f.get("q_informed", f.get("q_blind"))
    print(f"{f.get('question')}: informed {_pct(was)} -> {_pct(args.q_informed)} · blend {_pct(f.get('q_blend'))} -> "
          f"{_pct(q)} at the reveal's {_pct(p)}. No ticket written: re-run `size`/`review` without --record to see "
          f"whether the trade still stands, and say so in the decision.")


def cmd_briefs(args):
    """Phase 1: write every researcher's, censor's and seat's brief from the blind sheets (blind-safe: it reads no
    price and prints counts and a path only). Dec 5: the chair wrote ~40 briefs by hand each council."""
    from . import briefs as BR
    session = _session(args)
    out = Path(args.out) if args.out else Path("/tmp/poly_briefs") / session
    # The record writes the Quant's line (Dec 11: a hand-written lean misread it); --calibration only adds a note
    record = SC.summary(L.forecasts(), L.outcomes())
    calibration = BR.calibration_line(record.get("calibration", []), args.calibration, record.get("calibration_early"))
    n = BR.write_all(session, out, calibration)
    print(f"Briefs for {session}: {n['research']} researchers, {n['censor']} censors, {n['seat']} seats -> {out}/")


def cmd_qround(args):
    """Phase 1: a seat batch's question round (prompts/poly_council.md, Stage 2 step 4), blind-safe (the seats' own
    questions; it prints counts and paths only). Without --reask: the round's researcher and censor briefs from batch
    k's `Q <id>:` lines, the soonest due first. With --reask, after the censor and `poly lint`: the message for the
    batch's five seats, naming the round's card ids in their own batch file. Dec 11-13: the chair wrote both briefs
    and the message by hand for every batch (five rounds on Dec 13)."""
    from . import briefs as BR
    session = _session(args)
    batches = BR._batches(session)
    if args.batch not in batches:
        sys.exit(f"no batch {args.batch} in research/{session}/ (batches: {', '.join(map(str, batches)) or 'none'})")
    ids = batches[args.batch]
    out = Path(args.out) if args.out else Path("/tmp/poly_briefs") / session
    out.mkdir(parents=True, exist_ok=True)
    try:
        tag, first = BR.qround_tag(args.batch, args.round), BR.qround_first_id(args.batch, args.round)
    except ValueError as e:
        sys.exit(str(e))
    if args.reask:
        clean = C.RESEARCH / session / f"cards.clean-{args.batch}.jsonl"
        got = []
        for card in (wall.read_cards(clean) if clean.exists() else []):
            try:
                if first <= int(card.get("id")) < first + 500:
                    got.append(int(card["id"]))
            except (TypeError, ValueError):
                continue
        if not got:
            sys.exit(f"no card of round {tag} (ids from {first}) in {clean.name} yet: wait for censor-{tag}'s reply, "
                     "run `poly lint`, then again")
        (out / f"reask-{tag}.txt").write_text(BR.qround_reask(session, args.batch, got, args.round) + "\n")
        print(f"Round {tag}: {len(got)} cards in {clean.name}. The re-ask for batch {args.batch}'s five seats (send it "
              f"to each by name) -> {out}/reask-{tag}.txt")
        return
    _, _, asks = _collect(Path(args.root), session)
    rows = {str(r["id"]): r for r in BR._rows(session)}
    want = [str(m) for m in args.market] if args.market else ids
    stray = [m for m in want if m not in ids]
    if stray:
        sys.exit(f"not in batch {args.batch}: {', '.join(stray)}")
    chosen = sorted((m for m in want if asks.get(m)),
                    key=lambda m: (rows.get(m, {}).get("days_left", 999), ids.index(m)))
    if not chosen:
        sys.exit(f"batch {args.batch}'s seats asked nothing (no `Q <id>:` line in their finals files)")
    (out / f"qround-{args.batch}{'' if args.round == 1 else f'r{args.round}'}.txt").write_text(
        BR.qround_brief(session, args.batch, chosen, asks, rows, args.round, args.minutes, args.searches) + "\n")
    (out / f"censor-{tag}.txt").write_text(BR.qround_censor_brief(session, args.batch, chosen, args.round) + "\n")
    print(f"Round {tag}: {sum(len(asks[m]) for m in chosen)} questions on {len(chosen)} markets (soonest due first; "
          f"cards from {first}) -> {out}/qround-{args.batch}{'' if args.round == 1 else f'r{args.round}'}.txt and "
          f"censor-{tag}.txt. Launch researcher-{tag}, then censor-{tag} when it replies, `poly lint`, then "
          f"`poly qround --batch {args.batch} --reask`.")


ASK_ORDER = ("Actuary", "Beat reporter", "Rules lawyer", "Short-seller", "Quant")


def cmd_asks(args):
    """PHASE 2: the seats' asks, price-free, one file a market in /tmp/poly_asks/<s>/ (never beside the priced phase 2
    briefs). `--market`: write each market's skeleton with the five blind reasons whole, every forecaster's number out
    (Dec 11: a hand-scrubbed reason kept "Changed from 7" and three seats flagged a LEAK); the chair pastes phase 2's
    facts into its sections. `--check`: before sending, each file's lines that may carry a price, a crowd's number, a
    seat's number or an unfilled section (line numbers and kinds only)."""
    session = _session(args)
    folder = Path(args.out or f"/tmp/poly_asks/{session}")
    if args.check:
        files = sorted(folder.glob("*.md"))
        flagged = 0
        for f in files:
            hits = wall.ask_hits(f.read_text())
            if hits:
                flagged += 1
                print(f"{f.name}: " + "; ".join(f"line {i} {','.join(k)}" for i, k in hits))
        print(f"Checked {len(files)} ask files in {folder}/: "
              + (f"{flagged} with lines to look at (a fact's own number may stand; a price, a crowd's or a seat's "
                 "number may not)" if flagged else "nothing flagged"))
        return
    if not args.market:
        sys.exit("give --market <id> ... to write the ask skeletons, or --check to look them over")
    found, _, _ = _collect(Path(args.root), session)
    questions = {}
    est_path = C.NOTES / "estimates.jsonl"
    if est_path.exists():
        for line in est_path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                if r.get("session") == session:
                    questions[str(r.get("market"))] = r.get("question")
    folder.mkdir(parents=True, exist_ok=True)
    for mid in args.market:
        seats = found.get(str(mid), {})
        order = sorted(seats, key=lambda s: ASK_ORDER.index(s) if s in ASK_ORDER else 9)
        reasons = "\n".join(f"- {s}: {wall.strip_own_numbers(seats[s][1]) or '(no reason given)'}" for s in order)
        text = (f"# Phase 2 ask: {mid} {questions.get(str(mid), '?')}\n\n"
                "Phase 2's researcher (<!-- when it searched -->).\n\n"
                "## The facts (dated, sourced)\n<!-- phase 2's dated facts, whole, with every price, odd and crowd "
                "reference taken out -->\n\n"
                "## The schedule before the deadline\n<!-- what is scheduled -->\n\n"
                "## The rules point\n<!-- the rules as they stand today -->\n\n"
                "## The case for No\n<!-- -->\n\n## The case for Yes\n<!-- -->\n\n"
                f"## The five blind reasons (numbers taken out)\n{reasons or '- (no seat lines found)'}\n\n"
                f"## The ask\nReply with one line: `INFORMED {mid}: <p>% — <the new fact, or \"no change\">`. "
                "You may answer one other seat by name.\n")
        (folder / f"{mid}.md").write_text(text)
        print(f"{folder}/{mid}.md: {len(seats)} blind reasons; paste the facts into its sections, then `asks --check`")


def cmd_p2brief(args):
    """PHASE 2: write one phase 2 researcher's brief for a few markets (Dec 5: the chair wrote these by hand, the
    researchers ran 21-36 minutes against an 8-minute box, mostly on sites that had already refused, and one read a
    book that had moved since the shortlist as a swapped side). The brief prints the shortlist's time beside every
    price, lists the sites that refused this session, and boxes the work hard."""
    session = _session(args)
    short_path = C.DEBATES / f"{session}-shortlist.txt"
    short = short_path.read_text() if short_path.exists() else ""
    at = time.strftime("%H:%M UTC", time.gmtime(short_path.stat().st_mtime)) if short else "?"
    try:
        snap = _snapshot(session)
    except SystemExit:                       # no sealed scan (a brief written by hand for another session)
        snap = {}
    est = {}
    est_path = C.NOTES / "estimates.jsonl"
    if est_path.exists():
        for line in est_path.read_text().splitlines():
            r = json.loads(line)
            if r.get("session") == session:
                est[str(r.get("market"))] = r
    refused = sorted({h.strip() for h in (args.refused or "").split(",") if h.strip()} | set(C.REFUSED_HOSTS))
    parts = []
    for mid in args.market:
        r = est.get(str(mid), {})
        price = _p2_price(session, str(mid), short, at, snap)
        seats = ", ".join(f"{k} {v * 100:.0f}%" for k, v in (r.get("seats") or {}).items())
        files = [C.RAW / session / f"{mid}.md", C.RAW / session / f"{mid}-q.md"]
        parts.append(f"## {mid}: {r.get('question', '?')}\n"
                     f"- The council's blind number: {_pct(r.get('q_blind'))} Yes ({seats or 'seats not found'}); "
                     f"{price}.\n"
                     f"- The seats' blind reasons: {r.get('why', '-')}\n"
                     f"- Earlier councils: run `python -m poly past --market {mid}` and confirm or update each "
                     "finding, then what changed since.\n"
                     + ("- The blind seats asked for (answer these first, dated and sourced):\n"
                        + "".join(f"  - {a}\n" for a in r["asks"]) if r.get("asks") else "") +
                     f"- Read first: {', '.join(str(f) for f in files if f.exists()) or 'no blind-stage notes'}.\n"
                     f"- Write: {C.RAW / session}/phase2-{mid}.md\n")
    brief = (f"# Phase 2 research: {args.name} (session {session})\n\n"
             "This is PHASE 2: the council's blind numbers are on record and the prices are revealed. Search freely, "
             "odds and prices included. For each market, find why the market sits where it does and we sit where we "
             "do: the facts the crowd has that the council lacked (dated, the last 72 hours first), anything that "
             "makes the crowd wrong, and the exact rules and resolution source as they stand today. Search the last "
             "two days with the search tool's extended mode (`mode: \"extended\"`): on Dec 10 the standard index had "
             "nothing from that day (Putin's press conference, TIME's pick); one extended search found the press "
             "conference's headlines.\n\n"
             + "\n".join(parts) +
             f"\nTime box: {args.minutes:g} minutes, hard, and about 10 searches in all. At {args.minutes:g} minutes "
             "write what you have and reply. Write each market's file as you go, every fact with its URL and date. "
             "Sites that already refused this session (skip them, never retry, never chase them through mirrors): "
             f"{', '.join(refused) or 'none yet'}. A site that refuses you once is skipped.\n\n"
             "Your reply (phase 2, so reply normally), for each market in five lines for the room: (1) the fact(s) "
             "that explain the gap, dated and sourced; (2) what is scheduled before the deadline; (3) the rules point "
             "that matters; (4) the strongest case for the council's side; (5) which side the facts favour and how "
             "strongly. Under 120 words a market.\n")
    out = Path(args.out or f"/tmp/poly_briefs/{session}/p2-{args.name}.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(brief)
    print(f"{out} · {len(args.market)} markets · prices as of "
          f"{'the shortlist ' + at if short else 'the reveal (or the scan seal)'} · {len(refused)} refused sites listed")


def _p2_price(session: str, mid: str, short: str, at: str, snap: dict) -> str:
    """Where the market sat, for a phase 2 brief: the shortlist's quote; else the session's latest `reveal` (an EVENT
    council and the held reviews have no shortlist line); else the scan's sealed quote. Then the moves the scan saw
    and the last earlier council's reveal price, so the researcher knows which move to explain (Dec 13: an EVENT
    brief said only "not on the shortlist: read the live book", and the chair typed the reveal's quote in by hand)."""
    tail = "it may have moved since: read the live book before you call a side swapped"
    m = re.search(rf"\(id {mid},.*?\n\s+ours .*?market ([\d.]+)% \(bid ([\d.]+) / ask ([\d.]+)\)", short)
    if m:
        return (f"at the shortlist ({at}) the market's Yes was {m.group(1)}% (bid {m.group(2)} / ask {m.group(3)}); "
                + tail)
    where = None
    rev = C.DEBATES / f"{session}-reveal.txt"
    if rev.exists():
        for block in re.split(r"(?m)^(?=== reveal at )", rev.read_text()):
            hit = re.search(rf"\bid {re.escape(mid)}\n\s+YES bid ([\d.]+) / ask ([\d.]+) \(mid ([\d.]+)", block)
            if hit:                          # the latest reveal of this market wins
                head = re.match(r"== reveal at \S+ (\d\d:\d\d) UTC", block)
                where = (f"at the reveal ({head.group(1) if head else '?'} UTC)", float(hit.group(3)),
                         hit.group(1), hit.group(2))
    sm = (snap.get("markets") or {}).get(mid) if snap else None
    if where is None and sm:
        q = _quote(sm)
        where = (f"at the scan's seal ({str(snap.get('taken') or '?')[11:16]} UTC)", q.mid, f"{q.bid:.3f}",
                 f"{q.ask:.3f}")
    if where is None:
        return "not on the shortlist: read the live book"
    text = f"{where[0]} the market's Yes was {where[1] * 100:.1f}% (bid {where[2]} / ask {where[3]})"
    if sm and (sm.get("move1d") is not None or sm.get("move1w") is not None):
        text += (f"; by the scan it had moved {(sm.get('move1d') or 0) * 100:+.1f} points in a day and "
                 f"{(sm.get('move1w') or 0) * 100:+.1f} in a week")
    prior = sorted((f for f in L.forecasts() if str(f.get("market")) == mid and f.get("session") != session
                    and f.get("p_reveal") is not None), key=lambda f: str(f.get("session")))
    if prior:
        text += (f"; at the last council's reveal ({prior[-1]['session']}) it was {prior[-1]['p_reveal'] * 100:.1f}%: "
                 "find what moved it")
    return text + "; " + tail


def cmd_past(args):
    """PHASE 2: what earlier councils found on this market (their numbers, decisions and phase 2 notes), so a phase 2
    researcher starts from them instead of re-discovering or missing them (Dec 4: the FAA slide the morning had)."""
    session = _session(args)
    market = str(args.market)
    rows = [f for f in L.forecasts() if str(f.get("market")) == market and f.get("session") != session]
    if not rows:
        print(f"No earlier council saw market {market}.")
        return
    for f in rows:
        line = (f"- {f.get('session')}: blind {_pct(f.get('q_blind'))} · informed {_pct(f.get('q_informed'))} · "
                f"market at the reveal {_pct(f.get('p_reveal', f.get('p_mid')))}")
        print(line + (f" · {f['decision']}" if f.get("decision") else ""))
        if f.get("correction"):
            print(f"    correction: {f['correction']}")
        for path in (C.RAW / str(f.get("session")) / f"phase2-{market}.md", C.RAW / str(f.get("session")) / f"{market}.md"):
            if path.exists():
                print(f"    notes: {path.relative_to(C.JOURNAL)}")
        deb = C.DEBATES / f"{f.get('session')}.md"
        if deb.exists():
            hits = [ln.strip() for ln in deb.read_text().splitlines() if market in ln]
            if hits:
                print(f"    debate ({deb.relative_to(C.JOURNAL)}): {len(hits)} lines name it; read the market's section")
    print("Brief the phase 2 researcher with these dated findings: confirm or update each one, then what changed since.")


def _order_fields(m: dict, side: str, maker: bool, quote: B.Quote, hours: float) -> dict:
    """What the executor needs to place a live order, and what `sync` needs to find its fills."""
    if not m.get("condition_id") or len(m.get("tokens") or []) < 2:
        sys.exit("this market's snapshot has no condition id or tokens, so its fills could not be found: rescan")
    return {"mode": "live", "status": "open", "post_only": bool(maker), "expires": LV.iso(time.time() + hours * 3600),
            "condition_id": str(m["condition_id"]).lower(), "slug": m.get("slug"),
            "token": m["tokens"][0 if side == "YES" else 1], "fee_rate": quote.fee_rate, "fee_exp": quote.fee_exp}


def cmd_cancel(args):
    t = next((t for t in L.tickets() if t.get("id") == args.ticket), None)
    if not t:
        sys.exit(f"no ticket {args.ticket}")
    if L.resting(t) <= 0:
        sys.exit(f"ticket {args.ticket} is not resting (status {t.get('status')})")
    if t.get("mode") != "live":
        L.append(C.TICKETS, {"id": t["id"], "status": "cancelled", "cancelled_at": LV.iso(time.time()),
                             "why": args.why})
        print(f"Cancelled paper order {t['id']}.")
        return
    L.append(C.TICKETS, {"id": t["id"], "status": "cancel", "cancelled_at": LV.iso(time.time()), "why": args.why})
    print(f"Cancel requested for {t['id']}: the executor withdraws it on its next run (within minutes). "
          f"Whatever fills before that still counts.")


def cmd_live(args):
    """Switch to LIVE (after the executor's self-test passed on João's computer)."""
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", args.wallet or ""):
        sys.exit("--wallet takes the Polymarket wallet address (0x and 40 hex characters)")
    cash = args.start_cash if args.start_cash is not None else LV.cash(args.wallet)
    if cash is None:
        sys.exit("no public Polygon node answered for the wallet's cash: pass --start-cash")
    held = LV.positions(args.wallet) if args.start_cash is None else []
    st = _state()
    st.update({"mode": "live", "wallet": args.wallet, "start_cash": round(float(cash), 6),
               "live_since": LV.iso(time.time())})
    _save_state(st)
    note = f" · {len(held)} positions already there stay João's ([MANUAL])" if held else ""
    print(f"LIVE: wallet {args.wallet} · starting cash ${cash:.2f}{note}. From now on `size --record` writes orders "
          f"that the executor on João's computer places.")


def cmd_restart(args):
    """Archive the councils' whole history and start again, live, in a new wallet (João, 2026-12-07: "completly erase
    the history of the councils ... start from 100$ from scratch"), the way the paper period was archived on
    2026-12-04. Everything the councils wrote, the ledger, the notes and the research, moves to
    ledger/archive/<date>-<label>/: no council, seat or tool reads it again, and it sits inside the sighted ledger so
    phase 1 never sees it. state.json starts over in the new wallet from its cash; João's server limits carry over.
    The sketches stay (the painter's memory of styles, never of markets). Run it on the journal branch, once João's
    server runs the executor with the new wallet."""
    import shutil
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", args.wallet or ""):
        sys.exit("--wallet takes the new Polymarket wallet address (0x and 40 hex characters)")
    if not args.why.strip():
        sys.exit("--why: what João said, and when")
    st = _state()
    if str(st.get("wallet") or "").lower() == args.wallet.lower():
        sys.exit("that is the wallet the council uses now: a restart takes the new one")
    if not re.fullmatch(r"[a-z0-9-]+", args.label or ""):
        sys.exit("--label: lower-case letters, digits and dashes")
    cash = args.start_cash if args.start_cash is not None else LV.cash(args.wallet)
    if cash is None:
        sys.exit("no public Polygon node answered for the wallet's cash: pass --start-cash")
    held = LV.positions(args.wallet) if args.start_cash is None else []
    dest = C.LEDGER / "archive" / f"{time.strftime('%Y%m%d', time.gmtime())}-{args.label}"
    if dest.exists():
        sys.exit(f"{dest} exists already: pick another --label")
    moved = []
    for src, part in ((C.LEDGER, "ledger"), (C.NOTES, "notes"), (C.RESEARCH, "research")):
        for item in sorted(src.iterdir()) if src.exists() else []:
            if src == C.LEDGER and item.name == "archive":
                continue
            (dest / part).mkdir(parents=True, exist_ok=True)
            shutil.move(str(item), str(dest / part / item.name))
            moved.append(f"{part}/{item.name}")
    dest.mkdir(parents=True, exist_ok=True)
    since = st.get("live_since") or "?"
    (dest / "README.md").write_text(
        f"# The councils before the restart of {time.strftime('%Y-%m-%d', time.gmtime())}, archived\n\n"
        f"{args.why.strip()}\n\n"
        f"Everything the councils wrote from {since} until the restart (ledger, notes, research) is kept here only for "
        f"the record. It is never read: no council, seat or tool uses it, and none of it counts toward the new "
        f"ledger, the forecast scores or the stats card. It sits inside `ledger/`, so phase 1 never sees it either "
        f"(it holds prices).\n")
    new = {k: v for k, v in st.items() if k.startswith("server_")}
    new.update({"mode": "live", "wallet": args.wallet, "start_cash": round(float(cash), 6),
                "live_since": LV.iso(time.time()), "restarted": {"ts": LV.iso(time.time()), "why": args.why.strip(),
                                                                 "archive": str(dest.relative_to(C.JOURNAL))}})
    _save_state(new)
    note = f" · {len(held)} positions already in the new wallet stay outside the council ([MANUAL])" if held else ""
    print(f"RESTARTED: {len(moved)} files and folders archived in {dest} · LIVE in wallet {args.wallet} from "
          f"${cash:.2f}{note}. Commit and push the journal: the server places only tickets for the wallet in "
          f"state.json, so it waits until its executor runs with this one.")


def cmd_flow(args):
    """Record João's deposit (+) or withdrawal (-) once he says he made it: the start and the cash move together,
    so NAV since the start, the pause line and the P&L stay true (only his word sets it)."""
    st = _state()
    if args.usd is not None:
        if not args.why.strip():
            sys.exit("--why: what João said, and when")
        if st.get("mode") != "live":
            sys.exit("flows are for the live wallet (paper starts from a fixed $100)")
        st.setdefault("flows", []).append({"ts": LV.iso(time.time()), "usd": round(float(args.usd), 6),
                                           "why": args.why.strip()})
        _save_state(st)
    for f in st.get("flows") or []:
        print(f"  {f['ts']}: {'+' if f['usd'] >= 0 else '-'}${abs(f['usd']):.2f} ({f['why']})")
    print(f"Start: ${float(st.get('start_cash') or C.START_CASH):.2f} at go-live, ${L.live_start(st):.2f} with "
          f"{len(st.get('flows') or [])} deposits and withdrawals")


def cmd_paper(args):
    st = _state()
    st["mode"] = "paper"
    _save_state(st)
    print("PAPER: tickets fill on paper again. Live orders still resting expire by themselves; `sync` keeps booking "
          "their fills.")


def _sync() -> str:
    """Book the live orders' fills from the wallet's public trades; returns a line of counts."""
    st = _state()
    tix = L.tickets()
    now = time.time()
    todo = [t for t in tix if LV.needs_sync(t, now)]
    if not todo:
        return "Synced: no live orders to check"
    if not st.get("wallet"):
        sys.exit("live tickets but no wallet in state.json: run `python -m poly live --wallet 0x...`")
    since = min(LV.ts(t.get("ts")) or now for t in todo) - LV.SLACK
    fills = LV.trades(st["wallet"], since)
    rows = LV.match(tix, fills, now)
    for r in rows:
        L.append(C.TICKETS, {**r, "synced": LV.iso(now)})
    counts: dict = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    return (f"Synced {len(todo)} live orders against {len(fills)} wallet trades: "
            + (", ".join(f"{v} {k}" for k, v in sorted(counts.items())) or "no change"))


def cmd_sync(args):
    """Book the live orders' fills from the wallet's public trades. Prints counts only (safe before phase 1)."""
    print(_sync())


def cmd_score(args):
    fc = L.forecasts()
    outs = L.outcomes()
    s = SC.summary(fc, outs)
    print(f"Forecasts: {len(fc)} · resolved {s['resolved']}")
    for key, label in (("q_blind", "blind"), ("q_informed", "informed"), ("q_blend", "blend"), ("p_mid", "market")):
        if key in s:
            print(f"  {label:9s} Brier {s[key]['brier']:.4f} · log loss {s[key]['logloss']:.4f} (n {s[key]['n']})")
    if "skill_vs_market" in s:
        print(f"  skill vs the market: {s['skill_vs_market']:+.1%} (positive: our blind number beat the price)")
    if s.get("matured"):
        m = s["matured"]
        print(f"  matured (deadline passed, the early Yes outcomes left out): n {m['n']} · ours {m['brier_ours']:.4f} "
              f"vs market {m['brier_market']:.4f}")
    for lane, v in sorted(s.get("lanes", {}).items()):
        print(f"  lane {lane}: n {v['n']} · ours {v['brier_ours']:.4f} vs market {v['brier_market']:.4f}")
    for via, v in sorted(s.get("vias", {}).items()):
        print(f"  way in {via}: n {v['n']} · ours {v['brier_ours']:.4f} vs market {v['brier_market']:.4f}")
    for lean, v in sorted(s.get("leans", {}).items()):
        print(f"  leaning {lean} (ours {'below' if lean == 'No' else 'above'} the market): n {v['n']} · ours "
              f"{v['brier_ours']:.4f} vs market {v['brier_market']:.4f}")
    for seat, v in sorted(s.get("seats", {}).items(), key=lambda kv: kv[1]["brier"]):
        print(f"  seat {seat}: Brier {v['brier']:.4f} (n {v['n']})")
    bt = s.get("blend_test", {})
    if bt.get("ok"):
        print(f"  blend test: our weight {bt['w_ours']:+.2f} (se {bt['se']:.2f}, one-sided p {bt['p_one_sided']:.3f})"
              f" · market weight {bt['w_market']:+.2f}")
    elif s["resolved"]:
        print(f"  blend test: not yet ({bt.get('why', 'too few')})")
    for b, n, q, y in s.get("calibration", []):
        print(f"  calibration {b}: n {n} · said {q:.0%} · happened {y:.0%}")
    early = s.get("calibration_early") or {}
    if early.get("n"):
        print(f"  calibration held back: {early['n']} settled before their deadlines ({early['yes']} Yes), counted once "
              "the deadline passes (a by-date market settles Yes early and No only at its deadline)")
    if args.blind:
        return                    # phase 1 may see our calibration record, never money or prices
    tix = L.tickets()
    acct = _held()
    mk = L.marks()
    trades = []
    for t in tix:
        if L.filled(t) <= 0 or t.get("action") != "BUY" or str(t["market"]) not in mk:
            continue
        later = [mid for ts, mid in mk[str(t["market"])] if ts > t["ts"]]
        if later:
            close = later[-1] if t["side"] == "YES" else 1 - later[-1]
            trades.append(((float(t.get("fill_price") or t["price"]) + float(t.get("fee") or 0), close), t["side"]))
    c = SC.clv([x for x, _ in trades])
    print(f"Money: cash ${acct['cash']:.2f} · realized ${acct['realized']:+.2f} · {len(acct['positions'])} open")
    if c.get("n"):
        print(f"  closing-line value: {c['mean'] * 100:+.2f} points per share over {c['n']} trades (t {c['t']:.2f})")
    for side in ("YES", "NO"):
        cs = SC.clv([x for x, sd in trades if sd == side])
        if cs.get("n"):
            print(f"  closing-line value on {side} bets: {cs['mean'] * 100:+.2f} points per share over {cs['n']}")
    pool = []
    for p in sorted(C.SEALED.glob("*.sealed")) if C.SEALED.exists() else []:
        pool += list(sealed.unseal(p).get("markets", {}).values())
    base = SC.baseline(pool, outs)
    print(f"  dumb baseline (No on every 5-15c long shot, $2 each): {base['bets']} settled, {base['open']} open, "
          f"P&L ${base['pnl']:+.2f}")
    # By how sure we were (João, 2026-12-06: the 75% floor is judged on real results): our number for the side, the
    # blend, in bands; forecasts bet or not, so the bands under 75% keep being scored though nothing there is bought
    print(f"By how sure we were (our number for the side, the blend; since 2026-12-07 only sides priced "
          f"{C.SIDE_PRICE_BAND[0] * 100:.0f}-{C.SIDE_PRICE_BAND[1] * 100:.0f}c that we rate higher still are bought):")
    fb = SC.forecast_bands(fc, outs)
    for b in SC.band_order():
        v = fb.get(b)
        if v:
            print(f"  forecasts {b}: n {v['n']} · we said {v['ours']:.0%} · the crowd {v['crowd']:.0%} · happened "
                  f"{v['happened']:.0%} · Brier ours {v['brier_ours']:.3f} vs the crowd {v['brier_crowd']:.3f} · $1 a "
                  f"call on our side at the crowd's price {v['paper'] * 100:+.1f}c (before costs)")
    bb = SC.bet_bands(tix, outs, mk, mode=_state().get("mode", "paper"))
    for b in SC.band_order():
        v = bb.get(b)
        if not v:
            continue
        line = f"  bets {b}: {v['bets']} for ${v['staked']:.2f}"
        if v["settled"]:
            line += f" · {v['settled']} settled, P&L ${v['pnl']:+.2f} ({v['pnl_per_dollar'] * 100:+.0f}c per $1)"
        if v["resolved"]:
            line += (f" · won {v['won']:g} of {v['resolved']} (we expected {v['we_expected']:.1f}, the crowd "
                     f"{v['crowd_expected']:.1f})")
        if v["open"]:
            line += f" · {v['open']} open" + (f", closing-line value {v['clv'] * 100:+.1f} points ({v['clv_n']} "
                                              f"marked)" if v["clv_n"] else "")
        print(line)
    if not fb and not bb:
        print("  nothing resolved or bought yet")


# ---- housekeeping: network, counts only ----

def cmd_mark(args):
    acct = _held()
    ids = {m for m, _ in acct["positions"]} | {str(f["market"]) for f in L.forecasts()}
    outs = L.outcomes()
    n = 0
    for mid_id in sorted(ids - set(outs)):
        try:
            m = S.fetch_market(mid_id)
        except Exception:
            continue
        q = S.quote(m)
        if q["mid"] is not None:
            L.append(C.MARKS, {"market": mid_id, "mid": q["mid"], "bid": q["bid"], "ask": q["ask"]})
            n += 1
    print(f"Marked {n} markets" + _paper_fills())


def _paper_fills(now: float | None = None) -> str:
    """Paper maker SELLs resting above the mid: filled at their limit once a later mark's bid on their side reaches
    it, expired at their deadline, cancelled when the market resolved. Returns a count line (no prices)."""
    now = time.time() if now is None else now
    outs = L.outcomes()
    last = {}
    for r in L.rows(C.MARKS):
        if r.get("bid") is not None and r.get("ask") is not None:
            last.setdefault(str(r["market"]), []).append((r["ts"], float(r["bid"]), float(r["ask"])))
    counts: dict = {}
    for t in L.tickets():
        if t.get("mode") == "live" or L.resting(t, now) <= 0:
            if (t.get("mode") != "live" and t.get("status") == "open" and not t.get("cancelled_at")
                    and L.resting(t, now) <= 0):
                L.append(C.TICKETS, {"id": t["id"], "status": "expired"})
                counts["expired"] = counts.get("expired", 0) + 1
            continue
        market = str(t["market"])
        if market in outs:
            L.append(C.TICKETS, {"id": t["id"], "status": "cancelled", "why": "the market resolved"})
            counts["cancelled"] = counts.get("cancelled", 0) + 1
            continue
        price = float(t["price"])
        for ts, bid, ask in last.get(market, []):
            side_bid = bid if t["side"] == "YES" else 1 - ask
            if ts >= t["ts"] and side_bid >= price - 1e-9:
                L.append(C.TICKETS, {"id": t["id"], "status": "filled", "fill_price": price, "filled_at": ts})
                counts["filled"] = counts.get("filled", 0) + 1
                break
    return ("; paper orders: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items()))) if counts else ""


def cmd_resolve(args):
    outs = L.outcomes()
    now = time.time()
    ids = {str(f["market"]) for f in L.forecasts()} | {str(t["market"]) for t in L.tickets()}
    for p in sorted(C.SEALED.glob("*.sealed")) if C.SEALED.exists() else []:
        for m in sealed.unseal(p).get("markets", {}).values():
            end = S._time(m.get("end"))
            if end is not None and end < now:
                ids.add(str(m["id"]))
    todo = sorted(ids - set(outs))[: args.limit]
    found = 0
    for mid_id, y in _outcomes_of(todo):
        if y is not None:
            L.append(C.OUTCOMES, {"market": mid_id, "outcome": y})
            found += 1
    print(f"Checked {len(todo)} markets, {found} newly resolved")


def _outcomes_of(ids: list[str], workers: int = 8) -> list[tuple[str, float | None]]:
    """Each market's outcome (None while open or when the fetch fails), fetched a few at a time, in the given order.
    Dec 7: one at a time, 284 markets took over two minutes and the session's command timed out mid-housekeeping."""
    from concurrent.futures import ThreadPoolExecutor

    def one(mid_id: str) -> tuple[str, float | None]:
        try:
            return mid_id, S.outcome(S.fetch_market(mid_id))
        except Exception:
            return mid_id, None

    if len(ids) < 2:
        return [one(i) for i in ids]
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return list(pool.map(one, ids))


def cmd_card(args):
    """PHASE 2: the stats card (NAV, P&L, open positions ours vs the crowd, today's moves, the record) as a PNG."""
    from . import card as K
    if not args.no_mark:
        acct = _held()
        n = 0
        for mid_id in sorted({m for m, _ in acct["positions"]} - set(L.outcomes())):
            try:
                q = S.quote(S.fetch_market(mid_id))
            except Exception:
                continue
            if q["mid"] is not None:
                L.append(C.MARKS, {"market": mid_id, "mid": q["mid"], "bid": q["bid"], "ask": q["ask"]})
                n += 1
        print(f"Marked {n} held markets" + _paper_fills())
    out = K.make(_state(), Path(args.out) if args.out else None, record=not args.dry)
    d = out["data"]
    print(f"Card: NAV ${d['nav']:.2f} ({(d['nav'] / d['start'] - 1) * 100:+.1f}% since the start) · "
          f"{len(d['positions'])} positions · {len(d['moves'])} moves today")
    print(f"Card image: {out['png']}" if out["png"] else f"Card: no browser to render it; HTML at {out['html']}")


def sketch(rest: list[str]) -> int:
    """The equity desk's painter, pointed at the council's own journal, folder and branch."""
    import os
    import subprocess
    env = {**os.environ, "DESK_JOURNAL": str(C.JOURNAL), "DESK_SKETCH_SHARED": "/mnt/project-files/poly-sketches",
           "DESK_SKETCH_REPO": "https://github.com/jpcpais01/AGI-Trading-Bot/blob/claude/poly-journal"}
    return subprocess.run([sys.executable, "-m", "desk", "sketch", *rest], env=env, cwd=C.ROOT).returncode


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m poly", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("scan", help="the funnel: pick the agenda, seal the prices, write blind sheets (no prices "
                                    "printed)")
    p.add_argument("--from", dest="from_file", help="a saved Gamma /markets JSON list instead of the network")
    p.add_argument("--session", help="the session id (default: now)")
    p.add_argument("--n", type=int, default=C.AGENDA_N, help=f"markets on the agenda (default {C.AGENDA_N})")
    p.add_argument("--clarify", action="store_true", help="fetch each agenda market's clarifications")
    p.add_argument("--all-held", action="store_true", help="review every held market, due or not")
    p.add_argument("--ignore-cash", action="store_true", help="scan new markets even when the cash cannot buy a bet")
    p.add_argument("--markets", help="EVENT council: only these held markets (ids, comma-separated), as the watcher "
                                     "named them")
    p.set_defaults(fn=cmd_scan)

    p = sub.add_parser("lint", help="the odds lint over the Censor's fact cards")
    p.add_argument("--session")
    p.set_defaults(fn=cmd_lint)

    p = sub.add_parser("forecast", help="record the council's sealed finals (phase 1's last step)")
    p.add_argument("--session")
    p.add_argument("--market")
    p.add_argument("--seats", help="'Actuary=0.30,Beat reporter=0.35,...'")
    p.add_argument("--why", default="", help="the council's reasons in a line (blind-safe notes)")
    p.add_argument("--collect", nargs="?", const="/tmp", metavar="ROOT", help="every agenda market at once, from the "
                   "seats' files ROOT/seat_<role>/<session>/finals*.txt (default ROOT /tmp); prints counts only")
    p.add_argument("--min-seats", type=int, default=3, help="--collect: seats a market needs (default 3)")
    p.set_defaults(fn=cmd_forecast)

    p = sub.add_parser("status", help="blind: cash and counts; --sighted: positions and P&L (phase 2)")
    p.add_argument("--sighted", action="store_true")
    p.set_defaults(fn=cmd_status)

    p = sub.add_parser("shortlist", help="PHASE 2: the new markets worth buying now at our number, soonest-ending first")
    p.add_argument("--session")
    p.add_argument("--live", action="store_true", help="re-quote every market from the live order book")
    p.set_defaults(fn=cmd_shortlist)

    p = sub.add_parser("reveal", help="PHASE 2: show the sealed prices next to our blind numbers")
    p.add_argument("--session")
    p.add_argument("--market")
    p.add_argument("--live", action="store_true", help="re-quote from the live order book")
    p.set_defaults(fn=cmd_reveal)

    for name, fn, helptext in (("size", cmd_size, "PHASE 2: blend, edge, quarter-Kelly inside the caps"),
                               ("review", cmd_review, "PHASE 2: a held position: HOLD, SELL or EXIT")):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("--session")
        p.add_argument("--market", required=True)
        p.add_argument("--q-informed", type=prob_arg, help="the council's number after phase 2's research: "
                       "16.5, 16.5%%, 1%% or 0.01 (a bare 1 is refused as ambiguous)")
        p.add_argument("--live", action="store_true")
        p.add_argument("--record", action="store_true", help="write the decision and the ticket")
        p.add_argument("--hours", type=float, default=C.ORDER_HOURS, help="live: how long the order rests")
        if name == "size":
            p.add_argument("--kind", choices=("hold", "catalyst"), default="hold")
            how = p.add_mutually_exclusive_group()
            how.add_argument("--taker", action="store_true", help="buy at the ask or pass, never rest (default: buy "
                             "at the ask when the edge there clears the bar, else rest a bid inside the spread)")
            how.add_argument("--maker", action="store_true", help="only rest a bid inside the spread, never buy at "
                             "the ask (the design before 2026-12-04)")
            p.add_argument("--group", help="the linked group for the 20%% cap (default: the event)")
            p.add_argument("--exit", default="", help="a catalyst's exit plan, written before entry")
            p.add_argument("--chair-pass", metavar="WHY", help="the chair passes on this market, with the reason: "
                           "records the informed number and the pass, never a ticket, whatever the tool prints")
        p.set_defaults(fn=fn)

    p = sub.add_parser("correct", help="PHASE 2: correct a recorded informed number (no ticket)")
    p.add_argument("--session")
    p.add_argument("--market", required=True)
    p.add_argument("--q-informed", type=prob_arg, required=True, help="16.5, 16.5%%, 1%% or 0.01")
    p.add_argument("--why", required=True, help="what the research missed, dated")
    p.add_argument("--p-reveal", type=prob_arg, help="the price the decision used (default: the recorded one)")
    p.set_defaults(fn=cmd_correct)
    p = sub.add_parser("briefs", help="phase 1: write the researchers', censors' and seats' briefs from the blind "
                       "sheets (counts only)")
    p.add_argument("--session")
    p.add_argument("--out", help="where to write them (default /tmp/poly_briefs/<s>/, beside the phase 2 briefs)")
    p.add_argument("--calibration", help="a chair's note after the Quant's calibration line (the line itself is "
                   "written from the record: our resolved blind numbers)")
    p.set_defaults(fn=cmd_briefs)
    p = sub.add_parser("qround", help="phase 1: a seat batch's question round: the researcher's and censor's briefs "
                       "from the seats' Q lines, then (--reask) the seats' message naming the answer cards")
    p.add_argument("--session")
    p.add_argument("--batch", type=int, required=True, help="the seat batch (k of batch-<k>.md)")
    p.add_argument("--market", nargs="+", help="only these markets of the batch (default: every one a seat asked on)")
    p.add_argument("--round", type=int, default=1, help="the batch's first (1, cards from (2k-1)x1000+500) or second "
                   "(2, from 2kx1000+500) round")
    p.add_argument("--minutes", type=int, default=9, help="the researcher's hard box (default 9)")
    p.add_argument("--searches", type=int, default=14, help="searches or fetches in all (default 14)")
    p.add_argument("--reask", action="store_true", help="after the censor and `poly lint`: the seats' message")
    p.add_argument("--root", default="/tmp", help="where the seats' folders are (default /tmp)")
    p.add_argument("--out", help="where to write (default /tmp/poly_briefs/<s>/)")
    p.set_defaults(fn=cmd_qround)
    p = sub.add_parser("p2brief", help="PHASE 2: write a phase 2 researcher's brief (prices with their time, refused "
                       "sites, a hard box)")
    p.add_argument("--session")
    p.add_argument("--name", required=True, help="the researcher's topic, e.g. iran")
    p.add_argument("--market", required=True, nargs="+", help="the market ids it covers")
    p.add_argument("--refused", help="sites that refused this session, comma-separated (added to config's list)")
    p.add_argument("--minutes", type=float, default=8.0)
    p.add_argument("--out", help="where to write it (default /tmp/poly_briefs/<s>/p2-<name>.md)")
    p.set_defaults(fn=cmd_p2brief)
    p = sub.add_parser("asks", help="PHASE 2: write the seats' price-free ask files (the blind reasons, numbers "
                       "out) or check them before sending")
    p.add_argument("--session")
    p.add_argument("--market", nargs="+", help="write a skeleton per market with its five blind reasons")
    p.add_argument("--check", action="store_true", help="list each ask file's lines that may carry a price or a "
                   "forecaster's number")
    p.add_argument("--root", default="/tmp", help="where the seats' folders are (ROOT/seat_<role>/<s>/)")
    p.add_argument("--out", help="the asks folder (default /tmp/poly_asks/<s>/)")
    p.set_defaults(fn=cmd_asks)
    p = sub.add_parser("past", help="PHASE 2: earlier councils' numbers, decisions and notes on a market")
    p.add_argument("--session")
    p.add_argument("--market", required=True)
    p.set_defaults(fn=cmd_past)

    p = sub.add_parser("clock", help="the council's clock and lock: start | lap | stop | done")
    p.add_argument("action", choices=("start", "lap", "stop", "done"))
    p.add_argument("--depth", choices=("DAILY", "EVENT"), help="start: the council's kind (default DAILY); lap: "
                   "defaults to the one start was given")
    p.add_argument("--stage", help="lap: the stage starting now (scan, research, censors, seats, collect, held, "
                   "trades); `stop` prints each stage's length")
    p.set_defaults(fn=cmd_clock)
    p = sub.add_parser("pause", help="João's switch: nothing new is sized")
    p.add_argument("--reason", required=True)
    p.set_defaults(fn=cmd_pause)
    p = sub.add_parser("resume", help="lift the pause (João only)")
    p.set_defaults(fn=cmd_resume)

    p = sub.add_parser("cancel", help="live: withdraw a resting order (the executor cancels it)")
    p.add_argument("--ticket", required=True)
    p.add_argument("--why", default="")
    p.set_defaults(fn=cmd_cancel)
    p = sub.add_parser("flow", help="João's deposit (+) or withdrawal (-) to the live wallet: show them, or record one")
    p.add_argument("--usd", type=float, help="dollars in (+) or out (-), once João says he moved them")
    p.add_argument("--why", default="", help="what João said, and when")
    p.set_defaults(fn=cmd_flow)
    p = sub.add_parser("server", help="the server's 24-hour buying limit: show it, or record João's new one")
    p.add_argument("--day-usd", type=float, help="the max_day_usd João set on his server")
    p.add_argument("--order-usd", type=float, help="the max_order_usd João set on his server")
    p.add_argument("--open-orders", type=int, help="the max_open_orders João set on his server")
    p.add_argument("--why", default="", help="what João said, and when")
    p.set_defaults(fn=cmd_server)
    p = sub.add_parser("live", help="go LIVE after the executor's self-test passed (João's go: 2026-12-04)")
    p.add_argument("--wallet", required=True, help="the Polymarket wallet address (public)")
    p.add_argument("--start-cash", type=float, help="the wallet's cash, if no public Polygon node answers")
    p.set_defaults(fn=cmd_live)
    p = sub.add_parser("restart", help="archive the councils' history and start again, live, in a new wallet "
                                       "(João's word only)")
    p.add_argument("--wallet", required=True, help="the new Polymarket wallet address (public)")
    p.add_argument("--why", required=True, help="what João said, and when")
    p.add_argument("--label", default="live", help="the archive folder's name after the date (default: live)")
    p.add_argument("--start-cash", type=float, help="the wallet's cash, if no public Polygon node answers")
    p.set_defaults(fn=cmd_restart)
    p = sub.add_parser("paper", help="back to paper mode")
    p.set_defaults(fn=cmd_paper)
    p = sub.add_parser("sync", help="network: book the live orders' fills from the wallet's public trades")
    p.set_defaults(fn=cmd_sync)

    p = sub.add_parser("score", help="the scorecard: forecasts, money, closing-line value, the dumb baseline")
    p.add_argument("--blind", action="store_true", help="the forecast record only (phase 1 may read it)")
    p.set_defaults(fn=cmd_score)
    p = sub.add_parser("card", help="PHASE 2: the stats card for João (PNG): NAV, P&L, positions, moves, record")
    p.add_argument("--no-mark", action="store_true", help="skip re-marking the held markets (no network)")
    p.add_argument("--out", help="the folder for the PNG (default: /mnt/project-files/poly-cards)")
    p.add_argument("--dry", action="store_true", help="do not append the NAV row to ledger/nav.jsonl")
    p.set_defaults(fn=cmd_card)
    sub.add_parser("sketch", help="the painter: --brief | --wait | --preview | FILE (as `desk sketch`)")
    p = sub.add_parser("mark", help="network: record today's mid of every forecast market")
    p.set_defaults(fn=cmd_mark)
    p = sub.add_parser("resolve", help="network: record outcomes of ended markets")
    p.add_argument("--limit", type=int, default=400)
    p.set_defaults(fn=cmd_resolve)

    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["sketch"]:
        sys.exit(sketch(argv[1:]))
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
