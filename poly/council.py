"""The council's blind pass: memory, research, the tables and their talk (poly/DESIGN.md, sections 3 and 4).

Everything here is blind-safe: it reads the scan's blind sheets, the clean facts, the council's memory and the
members' own files, never a price, and the commands that call it print counts and paths only.

The flow, for one session:
  scan      -> research/<s>/markets.jsonl (the agenda's blind sheets) and table-<k>.md (ten markets a table)
  brief     -> /tmp/poly_briefs/<s>/research-<k>.txt and member-<name>-<k>.txt (this module writes them)
  research  -> ledger/raw/<s>/<id>.md (a researcher's fact sheet, sealed side: it may slip and quote odds)
  lint      -> research/<s>/facts/<id>.md (the same sheet with every line that carries odds or a price dropped)
  round 1   -> /tmp/table/<s>/t<k>/<member>/r1.txt (each member alone: ESTIMATE, Q and SAY lines)
  table 1   -> forecasts on record (the council's first number) + research/<s>/talk-<k>.md, the table's transcript
  round 2+  -> r2.txt, r3.txt (the members read the transcript and talk: free, by name, any market)
  table 2   -> the table's final number on record, the talk appended
  remember  -> memory/<id>.md (what we know about the market, dated, for every later council)
"""
from __future__ import annotations

import json
import re
import statistics
import time
from pathlib import Path

from . import config as C
from . import wall

# ---------------------------------------------------------------- the people

# The three voices at every table. Each starts from a different method so their errors differ (a median of
# independent errors cancels), but none is a role to play: every member may use any method, change its mind, and
# say anything to anyone (João, 2026-12-31: "the council should be free itself ... free to talk however they want").
MEMBERS = {
    "historian": ("Historian",
                  "You start from the outside view. Before the news, name the reference class and its base rate, with "
                  "named cases, the most recent first: how often a minister leaves within N weeks, a bill out of "
                  "committee passes by the deadline, a count grows this fast. For 'by date' questions think in hazard "
                  "rates over the time left. Then let the facts move you, and say how far."),
    "reporter": ("Reporter",
                 "You start from the inside view: who decides, by what procedure, by when; what was said on the "
                 "record and what is scheduled before the deadline. You know the beat. You are the member most "
                 "exposed to a good story: name the evidence, not the narrative."),
    "skeptic": ("Skeptic",
                "You start from how the market can resolve against the obvious answer: the rules word by word (the "
                "deadline and its time zone, what counts, the resolution source, edge cases, the venue's own past "
                "rulings), and the facts against the story the internet wants (the status quo people forget: most "
                "'X out by Friday' markets resolve No). A market whose rules hand the outcome to the venue's "
                "discretion gets the word UNTRADEABLE in your reason. Your number is your honest one, not a pose."),
}
EVENT_MEMBERS = tuple(MEMBERS)          # an EVENT council seats the same table of three

OATH = ("Before your first number, write two lines to `{folder}oath.txt`: the bias you could bring to these markets "
        "(a political lean from training, a famous name, a Yes for the dramatic outcome, recency, a stake in AI), and "
        "how you guard against it. Evidence-based convictions are welcome; identity, ideology, fandom and a good "
        "story are not evidence.")

STANDARD = """For every market, under these five headings:
1. Now: the latest dated facts, the last seven days first (one search of the last seven days on its own, and one
   with the search tool's extended mode for the last two days), and the subject's own latest filing, post or count.
2. Scheduled: what happens before the deadline (dates, procedures, who decides).
3. Base rate: how often comparable cases resolved Yes, the cases named and dated, the most recent first.
4. Rules: what the resolution source shows now; the edge cases (time zone, what counts, ties, delays). When a named
   page or counter settles it, that page's own figure (a press figure that also counts another platform, region or
   period measures something else). The venue's own ruling on an earlier market with the same wording is a rules
   fact: write it on a line that starts `- RULING:` (how it resolved, the date, the event), with nothing else from
   that page.
5. Against: the strongest evidence against the obvious answer."""

PLAYBOOK = {
    "politics": "who decides, by what procedure and by when; the vote count and the whip; the calendar (sessions, "
                "recesses, deadlines); raw polls (never a model's win chance); official statements by name.",
    "geopolitics": "who decides and by when; the calendar; official statements by name; what exactly happened on "
                   "which date, from primary or wire sources.",
    "culture": "the precursor record (critics' scores of earlier work, guild awards), release dates and screen "
               "counts, chart rules (what counts and when the week closes), who actually votes.",
    "tech": "release cadences, filing rules (an 8-K within 4 business days), leaderboards' update rules, launch "
            "windows; for a listed company, its SEC filings of the last 30 days (data.sec.gov/submissions/"
            "CIK<10 digits>.json answers where www.sec.gov refuses tools).",
    "science": "the agency's counting rules and schedule, its last four prints with dates and cut-offs and the growth "
               "they imply, reporting lags, how it posted over the last holidays; for a national count, the largest "
               "contributors' own latest counts, dated (states lead the national counter by days).",
    "finance": "the company's or the regulator's calendar, filing rules, the listing or approval procedure and its "
               "usual timing.",
}

FACT_RULES = ("Write facts, never anybody's odds: no market price, betting line, prediction site or bookmaker name, "
              "'favourite', 'expected to win', 'traders see', or a percent that is someone's chance of the event (a "
              "vote share or an inflation print is a fact and stays). A script drops every line that breaks this "
              "before the council reads your file, so a slip costs the fact. Every fact on its own line: "
              "`- <YYYY-MM-DD> · <the fact, in your own words> · <source URL>`.")

# ---------------------------------------------------------------- paths


def facts_dir(session: str) -> Path:
    return C.RESEARCH / session / "facts"


def table_dir(session: str, k: int, root: str = C.TABLE_ROOT) -> Path:
    return Path(root) / session / f"t{k}"


def member_dir(session: str, k: int, member: str, root: str = C.TABLE_ROOT) -> Path:
    return table_dir(session, k, root) / member


def rows(session: str) -> list[dict]:
    path = C.RESEARCH / session / "markets.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def tables(session: str) -> dict[int, list[str]]:
    """{k: the market ids of table k}, from the scan's table sheets."""
    out = {}
    for path in sorted((C.RESEARCH / session).glob("table-*.md")):
        k = re.search(r"table-(\d+)\.md$", path.name)
        if k:
            out[int(k.group(1))] = re.findall(r"^- id (\d+) ", path.read_text(), re.M)
    return dict(sorted(out.items()))


def is_event(session: str) -> bool:
    return (C.RESEARCH / session / C.EVENT_MARKER).exists()


# ---------------------------------------------------------------- memory

MEMORY_HEAD = "## What we know"
MEMORY_TALK = "## What the council said"


def memory_path(market: str) -> Path:
    return C.MEMORY / f"{market}.md"


def memory_date(market: str) -> str | None:
    """The date of the latest entry in a market's memory (YYYY-MM-DD), or None when the council never saw it."""
    p = memory_path(market)
    if not p.exists():
        return None
    days = re.findall(r"^### (\d{4}-\d{2}-\d{2})", p.read_text(), re.M)
    return max(days) if days else None


def known(market: str, now: float | None = None) -> bool:
    """A market the council has a fresh memory of: research asks only what changed since."""
    day = memory_date(market)
    if not day:
        return False
    then = time.mktime(time.strptime(day, "%Y-%m-%d"))
    return ((now or time.time()) - then) / 86400 <= C.MEMORY_FRESH_DAYS


def _fact_lines(text: str) -> list[str]:
    return [ln.rstrip() for ln in text.splitlines() if re.match(r"\s*- ", ln)]


def remember(session: str, market: str, sheet: dict, forecast: dict | None, extra: list[str] = (),
             now: float | None = None) -> Path:
    """Fold this session's clean facts and the table's reasons into memory/<market>.md: newest first, deduplicated,
    at most MEMORY_FACTS fact lines and MEMORY_TALKS council entries. Every line passes the odds check again (a
    memory is read blind by every later council), so a priced line never gets in."""
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    path = memory_path(market)
    old = path.read_text() if path.exists() else ""
    old_facts, old_talk = _split_memory(old)
    new_facts = []
    f = facts_dir(session) / f"{market}.md"
    if f.exists():
        new_facts += _fact_lines(f.read_text())
    new_facts += [ln if ln.lstrip().startswith("- ") else f"- {ln.strip()}" for ln in extra if ln.strip()]
    seen, facts = set(), []
    for ln in new_facts + old_facts:
        key = re.sub(r"\W+", " ", ln.lower()).strip()
        if key and key not in seen and not wall.check(ln) and not wall.priced_lines(ln):
            seen.add(key)
            facts.append(ln.strip())
    talk = list(old_talk)
    if forecast:
        entry = [f"### {day} (session {session})",
                 f"- The council: {forecast['q_blind'] * 100:.1f}% Yes"
                 + (f" (first round {forecast['q_first'] * 100:.1f}%)" if forecast.get("q_first") is not None
                    and abs(forecast["q_first"] - forecast["q_blind"]) > 0.0005 else "")]
        entry += [f"- {name}: {why}" for name, why in (forecast.get("reasons") or {}).items() if why]
        entry += [f"- Asked: {a}" for a in forecast.get("asks") or []]
        talk = [e for e in talk if not e.startswith(f"### {day} (session {session})")]
        talk.insert(0, "\n".join(entry))
    head = [f"# {sheet.get('question') or market} (id {market})", "",
            f"Lane {sheet.get('lane', '?')} · resolves {str(sheet.get('endDate') or '?')[:10]}"
            + (f" · the question's own date {sheet['due']}" if sheet.get("due") else "")
            + f" · event: {sheet.get('event') or '-'}", "",
            "Blind-safe: facts and the council's own numbers and reasons, never a market price.", ""]
    body = head + [MEMORY_HEAD, ""] + facts[:C.MEMORY_FACTS] + ["", MEMORY_TALK, ""] + talk[:C.MEMORY_TALKS]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(body).rstrip() + "\n")
    return path


def _split_memory(text: str) -> tuple[list[str], list[str]]:
    if not text:
        return [], []
    facts_part = text.split(MEMORY_HEAD, 1)[1] if MEMORY_HEAD in text else ""
    facts_part, _, talk_part = facts_part.partition(MEMORY_TALK)
    facts = _fact_lines(facts_part)
    talk = [("### " + chunk).strip() for chunk in talk_part.split("### ")[1:]]
    return facts, talk


# ---------------------------------------------------------------- the blind notes of held bets

DROP_FIELDS = ("status", "our latest number", "card", "exit if")
SIDE_CAPS = re.compile(r"\b(?:YES|NO)\b")
SIDE_WORDS = re.compile(r"\bnot traded\b|\bbet(?:s|ting)?\b|\bwe (?:hold|held|bid|bought|sold|own)\b"
                        r"|\bheld\s+\d{5,}\b", re.I)
OUR_DECIMAL = re.compile(r"\s*\((?:p\s*=?\s*)?~?\s*0?\.\d+\)")
SIDE_BRACKET = re.compile(r"\s*\((?=[^)]*(?:(?i:\b(?:our|side|passed|sold|bought|held|bet|traded)\b)"
                          r"|\b(?:YES|NO)\b))[^)]*\)")


def _logical_lines(text: str) -> list[str]:
    out: list[str] = []
    for line in text.splitlines():
        if line.startswith(" ") and line.strip() and out and out[-1].strip():
            out[-1] = out[-1].rstrip() + " " + line.strip()
        else:
            out.append(line)
    return out


def blind_notes(theses: str) -> str:
    """The members' copy of notes/theses.md: the dated facts of held and watched markets without our side, our
    numbers or the card. A member who knows which side we hold could bound the price we bet against."""
    out, skip, weather = [], False, False
    for line in _logical_lines(theses):
        if line.startswith("#"):
            weather = bool(re.match(r"#{2,3}\s+\d+\b", line)) and bool(re.search(C.WEATHER, line, re.I))
            if weather:
                continue
            skip = False
            line = re.sub(r":\s*we (?:hold|bid|held|sold)\b.*$", "", line, flags=re.I)
            line = re.sub(r"\s*\((?:our|blind|informed)[^)]*\)", "", line, flags=re.I)
            line = SIDE_BRACKET.sub("", line)
            if re.match(r"#+\s*Theses\b", line):
                line = "# Earlier councils' dated facts (no side, no numbers of ours)"
            out.append(line)
            continue
        if weather:
            continue
        m = re.match(r"^- ([A-Za-z' ]+):", line)
        if m:
            skip = m.group(1).strip().lower() in DROP_FIELDS
        elif not line.startswith(" "):
            skip = False
        if skip:
            continue
        line = re.sub(r"\s*\((?:our|blind|informed)[^)]*\)", "", line, flags=re.I)
        line = re.sub(r"\s*\(~?\d+(?:\.\d+)?%[^)]*\)", "", line)
        line = OUR_DECIMAL.sub("", line)
        line = re.sub(r"\b(?:against|for) us\b", lambda m: m.group(0).split()[0] + " this reading", line, flags=re.I)
        line = re.sub(r"\bour (side|bet|position)\b", r"this \1", line, flags=re.I)
        line = re.sub(r"\s*\b(?:Seats?|The room|Council|Ours?)\b(?:[^.;:]*):[^.;]*\d+(?:\.\d+)?%[^.;]*[.;]?", "",
                      line, flags=re.I)
        lead, body = re.match(r"^(\s*(?:- [A-Za-z' ]+:\s*)?)(.*)$", line).groups()
        kept = [s for s in re.split(r"(?<=[.;])\s+", body) if not SIDE_WORDS.search(s) and not SIDE_CAPS.search(s)]
        if body and not kept:
            skip = line.startswith("-") or skip
            continue
        out.append(lead + " ".join(kept))
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- the calibration record

NO_RECORD = ("no resolved forecasts yet: lean against the known leans of model forecasters (overconfident "
             "extremes, a Yes for the dramatic outcome).")


def _early_line(early: dict | None) -> str:
    if not early or not early.get("n"):
        return ""
    n, yes = early["n"], early.get("yes", 0)
    return (f" Held back until their deadlines: {n} market{'' if n == 1 else 's'} that settled early ({yes} Yes): a "
            "by-date market settles Yes the day the thing happens and No only at its deadline, so counting them now "
            "would over-count Yes.")


def calibration_line(rows_: list, note: str | None = None, early: dict | None = None) -> str:
    """Our record, in plain words, from `score.calibration`'s (bucket, n, mean number, how often it happened) rows."""
    if not rows_:
        return NO_RECORD + _early_line(early) + (f" Chair's note: {note}" if note else "")
    n = sum(r[1] for r in rows_)
    buckets = "; ".join(f"{b}: we said {q:.0%} on {k}, {round(y * k)} happened" for b, k, q, y in rows_)

    def lean(sel: list, end: str) -> str | None:
        k = sum(r[1] for r in sel)
        if not k:
            return None
        tilt = sum(r[1] * (r[3] - r[2]) for r in sel) / k
        if abs(tilt) < 0.05:
            return f"about right {end} ({k} calls)"
        way = "too low (toward No)" if tilt > 0 else "too high (toward Yes)"
        return f"{way} {end} ({k} calls, {abs(tilt) * 100:.0f} points a call)"

    parts = [x for x in (lean([r for r in rows_ if r[2] < 0.5], "under 50%"),
                         lean([r for r in rows_ if r[2] >= 0.5], "from 50% up")) if x]
    small = " Small sample: correct only where the evidence is thin." if n < 30 else ""
    return (f"{n} resolved numbers whose deadlines have passed: {buckets}. Lean: {'; '.join(parts)}.{small}"
            + _early_line(early) + (f" Chair's note: {note}" if note else ""))


# ---------------------------------------------------------------- briefs


def research_brief(session: str, k: int, markets: list[dict], minutes: int = 14, now: float | None = None) -> str:
    ids = [str(m["id"]) for m in markets]
    new = [i for i in ids if not known(i, now)]
    old = [i for i in ids if i not in new]
    searches = 4 * len(new) + 2 * len(old)
    lines = [f"You are researcher-{k} of the Polymarket council. Session {session}.", "",
             f"Your markets: {', '.join(ids)}. Their sheets (question, rules, dates; no prices) are in "
             f"`{C.RESEARCH / session / 'markets.md'}`: search the sheet for each id.",
             f"Write one file a market, `{C.RAW / session}/<market id>.md`, as you go (a stop at any moment leaves a "
             f"useful file). Downloads and scripts only in `/tmp/research_{k}/{session}/`.",
             f"Time box: about {minutes} minutes and about {searches} searches or fetches in all. A site that refuses "
             f"is noted once and skipped; these refused before: {', '.join(C.REFUSED_HOSTS)}. When the chair writes "
             "\"write what you have now\", finish the files and reply.", "", FACT_RULES, ""]
    if new:
        lines += [f"New to the council: {', '.join(new)}.", STANDARD, ""]
    if old:
        lines += [f"Known to the council: {', '.join(old)}. Read `{C.MEMORY}/<id>.md` first: what we already know, "
                  "dated. Do not copy it. Re-check at its own source only the fact the market turns on (the latest "
                  "count, filing or date), then search what changed since the memory's last date, and anything the "
                  "memory lists as asked and unanswered. Two or three searches each; write only what is new or "
                  "corrected, under the same five headings (an empty heading says `- nothing new`).", ""]
    books = sorted({str(m.get("lane")) for m in markets if PLAYBOOK.get(str(m.get("lane")))})
    if books:
        lines += ["Add the lane's questions:"] + [f"- {b}: {PLAYBOOK[b]}" for b in books] + [""]
    lines.append("Your reply to the chair is ONE line: `Done: <n> markets, <m> sources, <k> questions unanswered.` "
                 "Never quote a finding or mention a price.")
    return "\n".join(lines)


def member_brief(session: str, member: str, k: int, ids: list[str], calibration: str, notes: bool,
                 root: str = C.TABLE_ROOT, event: bool = False) -> str:
    name, lens = MEMBERS[member]
    folder = f"{member_dir(session, k, member, root)}/"
    others = [MEMBERS[m][0] for m in MEMBERS if m != member]
    known_ids = [i for i in ids if memory_path(i).exists()]
    lines = [f"You are the {name} at table {k} of the Polymarket council ({member}-{k}). Session {session}. With you "
             f"sit the {others[0]} and the {others[1]}.", "", lens, ""]
    if event:
        lines += ["This is an EVENT review: a market we hold is up for review between daily councils. Nobody here "
                  "knows why or which way anything moved; the job is the same honest number from the facts.", ""]
    lines += [OATH.format(folder=folder), "",
              "Your material (read nothing else; never the web, never anything under poly_journal/ledger/):",
              f"- The table's sheets: `{C.RESEARCH / session}/table-{k}.md` (question, rules, dates; no prices).",
              f"- Today's facts: `{facts_dir(session)}/<id>.md` for each market.",
              (f"- What the council already knows: `{C.MEMORY}/<id>.md` for {', '.join(known_ids)} (dated facts and "
               "what earlier tables said)." if known_ids else "- What the council already knows: nothing yet."),
              (f"- Earlier councils' notes on held and watched markets: `{C.RESEARCH / session}/notes.blind.md` "
               "(search each id)." if notes else "- Earlier councils' notes: none."),
              f"- Our calibration record: {calibration}", "",
              f"Your folder: `{folder}` (create it). Work and write only there.", "",
              "Round 1 is alone: no member sees another's work until every first number is in. Estimate each market "
              f"(any arithmetic or model you run stays in your folder), then write `{folder}r1.txt` with one line "
              "per market:",
              "`ESTIMATE <id>: <p>% | <your reason in one or two sentences: the base rate, the fact that moved you, "
              "the rule>`",
              "and, where you need it, `Q <id>: <a fact you lack>` (a researcher will look; at most 3 a market) or "
              "`SAY <id> to <Historian|Reporter|Skeptic|all>: <what you want the table to weigh>`.",
              "Then reply `Done: <n> estimates.`",
              "After round 1 the chair opens the table: you will read everyone's numbers and reasons and talk freely, "
              "as long as it helps. Prices stay out of the room the whole time: if anything you read states a market "
              "price, odds, a betting line or \"the favourite\", ignore it and add `LEAK <file>` to your reply.",
              "Avoid 0% and 100%; one decimal at most. Every number is scored (Brier) against what happens."]
    return "\n".join(lines)


def question_brief(session: str, k: int, asks: dict[str, list[str]], sheets: dict[str, dict],
                   minutes: int = 8) -> str:
    """The researcher's brief for table k's questions (`Q <id>:` lines of round 1), the soonest due first."""
    order = sorted(asks, key=lambda m: float(sheets.get(m, {}).get("days_to_due",
                                             sheets.get(m, {}).get("days_left", 999)) or 999))
    lines = [f"You are researcher-q{k} of the Polymarket council (table {k}'s questions). Session {session}.", "",
             f"The table asked for facts it lacks. Write one file a market, `{C.RAW / session}/q-<market id>.md`, "
             f"each answer as you find it. Sheets: `{C.RESEARCH / session / 'markets.md'}`. Downloads only in "
             f"`/tmp/research_q{k}/{session}/`.",
             f"Time box: {minutes} minutes, hard, in the order below. Answer each fact once and name the other ids "
             "it serves. A question you could not answer gets one line saying what you searched and did not find. "
             f"Sites that refused before: {', '.join(C.REFUSED_HOSTS)}.", "", FACT_RULES, ""]
    for mid in order:
        s = sheets.get(mid, {})
        lines.append(f"{mid} ({s.get('question') or 'see its sheet'}):")
        lines += [f"- {a}" for a in asks[mid]] + [""]
    lines.append("Your reply is ONE line: `Done: <n> answered, <k> not found.`")
    return "\n".join(lines)


def talk_message(session: str, k: int, rnd: int, open_ids: list[str], answered: list[str]) -> str:
    """What the chair sends each member of table k to open round `rnd` (2 or 3)."""
    talk = C.RESEARCH / session / f"talk-{k}.md"
    lines = [f"Chair: round {rnd} at table {k} is open. Read `{talk}`: every member's numbers and reasons so far."]
    if answered:
        lines.append(f"New facts answering the table's questions: `{facts_dir(session)}/q-<id>.md` for "
                     f"{', '.join(answered)}.")
    lines += [f"Talk freely. The chair asks the table to settle these (the members are far apart, a question was "
              f"answered, or someone flagged the rules): {', '.join(open_ids) or 'none'}; any other market is open "
              "too if you want to argue it.",
              f"Write `{member_dir(session, k, '<you>')}/r{rnd}.txt` (your own folder): as many `SAY <id> to "
              "<name|all>: ...` lines as you like (answer the others by name, challenge, concede, ask), then an "
              "`ESTIMATE <id>: <p>% | <reason>` line for every market you discussed, changed or not. A market you "
              "leave out keeps your last number.",
              "Reply `Done: <n> estimates.`"]
    return "\n".join(lines)


def write_briefs(session: str, out: Path, calibration: str, per_researcher: int = C.PER_RESEARCHER,
                 now: float | None = None) -> dict:
    sheets = rows(session)
    theses = C.THESES.read_text() if C.THESES.exists() else ""
    blind = blind_notes(theses)
    (C.RESEARCH / session / "notes.blind.md").write_text(blind)
    out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("research-*.txt")) + list(out.glob("member-*.txt")):
        old.unlink()
    n = {"research": 0, "members": 0, "known": 0}
    for i in range(0, len(sheets), per_researcher):
        k = i // per_researcher + 1
        chunk = sheets[i:i + per_researcher]
        (out / f"research-{k}.txt").write_text(research_brief(session, k, chunk, now=now) + "\n")
        n["research"] += 1
        n["known"] += sum(1 for m in chunk if known(str(m["id"]), now))
    event = is_event(session)
    for k, ids in tables(session).items():
        for member in (EVENT_MEMBERS if event else MEMBERS):
            (out / f"member-{member}-{k}.txt").write_text(
                member_brief(session, member, k, ids, calibration, bool(blind.strip()), event=event) + "\n")
            n["members"] += 1
    return n


# ---------------------------------------------------------------- the lint: raw sheets -> clean facts


def lint_session(session: str) -> dict:
    """Every raw fact sheet of the session (ledger/raw/<s>/<id>.md and q-<id>.md) -> research/<s>/facts/, each line
    checked for odds and for the market's own sealed price; a line with any hit is dropped (and kept in the
    quarantine, on the sealed side). Counts and kinds only."""
    from . import sealed
    raw = C.RAW / session
    snap_path = sealed.path_for(session)
    snap = sealed.unseal(snap_path) if snap_path.exists() else {"markets": {}}
    out = facts_dir(session)
    out.mkdir(parents=True, exist_ok=True)
    dropped, kinds, files, kept = [], {}, 0, 0
    for path in sorted(raw.glob("*.md")) if raw.exists() else []:
        m = re.fullmatch(r"(q-)?(\d+)\.md", path.name)
        if not m:
            continue
        market = m.group(2)
        prices = wall.snapshot_prices(snap, market)
        clean = []
        for n_line, line in enumerate(path.read_text().splitlines(), 1):
            hits = wall.check(line, prices, _source(line))
            if hits and line.lstrip().startswith("- RULING:"):
                hits = [h for h in hits if h != "venue"]
            if hits:
                dropped.append({"file": path.name, "line": n_line, "hits": hits, "text": line})
                for h in hits:
                    kinds[h] = kinds.get(h, 0) + 1
                continue
            clean.append(line)
            kept += line.lstrip().startswith("- ")
        files += 1
        _swap(out / path.name, "\n".join(clean).rstrip() + "\n")
    q = C.LEDGER / "quarantine"
    q.mkdir(parents=True, exist_ok=True)
    (q / f"{session}.jsonl").write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in dropped))
    return {"files": files, "facts": kept, "dropped": len(dropped), "kinds": kinds, "sealed": snap_path.exists()}


def _source(line: str) -> str:
    m = re.search(r"https?://\S+", line)
    return m.group(0) if m else ""


def _swap(path: Path, text: str) -> None:
    import os
    if path.exists() and path.read_text() == text:
        return
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


# ---------------------------------------------------------------- the table: rounds, transcripts, numbers

ESTIMATE = re.compile(r"^ESTIMATE\b\s*(?:market|id)?\s*#?\s*(\d+)\b(?:\s*[:=\u2014\u2013-]+\s*|\s+)[~\u2248]?\s*"
                      r"(\d+(?:\.\d+)?)\s*(%|percent\b|pct\b)?\s*(?:[|\u2014\u2013:;,.()-]+\s*)?(.*?)\s*\)?$", re.I)
QLINE = re.compile(r"^Q\s+(\d+)\s*:\s*(.+)$")
SAYLINE = re.compile(r"^SAY\s+(\d+)(?:\s+to\s+([A-Za-z]+))?\s*:\s*(.+)$", re.I)


def _core(line: str) -> str:
    from .scan import line_core
    return line_core(line)


def read_round(session: str, k: int, rnd: int, root: str = C.TABLE_ROOT) -> dict:
    """{member: {"est": {id: (p, why)}, "q": [(id, text)], "say": [(id, to, text)]}} for one round of table k."""
    out = {}
    for member in MEMBERS:
        path = member_dir(session, k, member, root) / f"r{rnd}.txt"
        if not path.exists():
            continue
        got = {"est": {}, "q": [], "say": [], "bad": []}
        for line in path.read_text().splitlines():
            core = _core(line)
            if not core:
                continue
            if (mq := QLINE.match(core)):
                got["q"].append((mq.group(1), mq.group(2).strip()[:300]))
            elif (ms := SAYLINE.match(core)):
                got["say"].append((ms.group(1), (ms.group(2) or "all").capitalize(), ms.group(3).strip()))
            elif (me := ESTIMATE.match(core)):
                v = float(me.group(2))
                v = v / 100 if me.group(3) or v > 1 else v
                if 0 < v < 1:
                    got["est"][me.group(1)] = (v, (me.group(4) or "").strip())
                else:
                    got["bad"].append(core[:60])
            elif re.match(r"ESTIMATE\b", core, re.I):
                got["bad"].append(core[:60])
        out[member] = got
    return out


def last_round(session: str, k: int, root: str = C.TABLE_ROOT) -> int:
    """The latest round any member of table k has written."""
    found = [int(m.group(1)) for p in table_dir(session, k, root).glob("*/r*.txt")
             if (m := re.fullmatch(r"r(\d)\.txt", p.name))]
    return max(found, default=1)


def standing(session: str, k: int, upto: int, root: str = C.TABLE_ROOT) -> dict:
    """{id: {member: (p, why, round)}}: each member's latest number on each market, rounds 1..upto."""
    out: dict = {}
    for rnd in range(1, upto + 1):
        for member, got in read_round(session, k, rnd, root).items():
            for mid, (p, why) in got["est"].items():
                out.setdefault(mid, {})[member] = (p, why, rnd)
    return out


def open_items(nums: dict, asks: dict, ids: list[str]) -> list[str]:
    """The markets the chair asks the table to settle: members far apart, a question asked, or a rules flag."""
    out = []
    for mid in ids:
        ps = [p for p, _, _ in nums.get(mid, {}).values()]
        flagged = any(re.search(r"\buntradeable\b", w, re.I) for _, w, _ in nums.get(mid, {}).values())
        if (len(ps) >= 2 and max(ps) - min(ps) >= C.TALK_SPREAD) or asks.get(mid) or flagged:
            out.append(mid)
    return out


def transcript(session: str, k: int, upto: int, sheets: dict[str, dict], root: str = C.TABLE_ROOT) -> str:
    """research/<s>/talk-<k>.md: the table's whole conversation so far, market by market, no price anywhere."""
    ids = tables(session).get(k, [])
    lines = [f"# Table {k}, session {session}: the conversation", "",
             "Every member's numbers and reasons by round, and what they said to each other. No market price is in "
             "this room.", ""]
    rounds = {r: read_round(session, k, r, root) for r in range(1, upto + 1)}
    for mid in ids:
        lines += [f"## {mid}: {sheets.get(mid, {}).get('question', '?')}", ""]
        for r, got in rounds.items():
            for member, g in got.items():
                name = MEMBERS[member][0]
                for sid, to, text in g["say"]:
                    if sid == mid:
                        lines.append(f"- round {r} · {name} to {to}: {text}")
                if mid in g["est"]:
                    p, why = g["est"][mid]
                    lines.append(f"- round {r} · **{name} {p * 100:.1f}%**: {why}")
                for qid, text in g["q"]:
                    if qid == mid:
                        lines.append(f"- round {r} · {name} asked: {text}")
        lines.append("")
    return "\n".join(lines)


def record(session: str, k: int, rnd: int, snap: dict, append, min_members: int = 2,
           root: str = C.TABLE_ROOT) -> dict:
    """Put table k's numbers on record after round `rnd`: the median of each member's latest number. Round 1's median
    is kept as `q_first` (does talking help? the scorecard compares the two). Returns counts and open items."""
    ids = tables(session).get(k, [])
    rnd = max(rnd, last_round(session, k, root))    # a re-run of an earlier round never undoes a later one
    nums = standing(session, k, rnd, root)
    first = standing(session, k, 1, root)
    asks: dict = {}       # every question the table asked, any round (the phase 2 researcher answers what is left)
    now_asks: dict = {}   # this round's: a new question keeps its market open
    for r_ in range(1, rnd + 1):
        for member, got in read_round(session, k, r_, root).items():
            for mid, text in got["q"]:
                q = f"{MEMBERS[member][0]}: {text}"
                if q not in asks.setdefault(mid, []):
                    asks[mid].append(q)
                if r_ == rnd:
                    now_asks.setdefault(mid, []).append(q)
    recorded, missing = [], []
    for mid in ids:
        got = nums.get(mid, {})
        if len(got) < min_members:
            missing.append((mid, sorted(got)))
            continue
        m = snap["markets"].get(mid)
        if not m:
            missing.append((mid, ["not in the sealed scan"]))
            continue
        seats = {MEMBERS[x][0]: p for x, (p, _, _) in got.items()}
        reasons = {MEMBERS[x][0]: why for x, (_, why, _) in got.items()}
        q = statistics.median(seats.values())
        f1 = [p for p, _, _ in first.get(mid, {}).values()]
        q_first = statistics.median(f1) if f1 else q
        flags = [f"UNTRADEABLE ({MEMBERS[x][0]}): {w[:160]}" for x, (_, w, _) in got.items()
                 if re.search(r"\buntradeable\b", w, re.I)]
        why = "; ".join(f"{n}: {w}" for n, w in reasons.items() if w)
        row = {"id": f"{session}:{mid}", "session": session, "market": mid, "question": m.get("question"),
               "lane": m.get("lane"), "end": m.get("end"), "seats": seats, "q_blind": q, "q_first": q_first,
               "spread": max(seats.values()) - min(seats.values()), "p_mid": m.get("mid"), "why": why,
               "via": m.get("via"), "table": k, "rounds": rnd, "reasons": reasons,
               **({"flags": flags} if flags else {}), **({"asks": asks[mid]} if asks.get(mid) else {})}
        append(C.FORECASTS, row)
        append(C.NOTES / "estimates.jsonl", {key: row[key] for key in ("id", "session", "market", "question", "seats",
                                                                       "q_blind", "q_first", "spread", "why", "asks")
                                             if key in row})
        recorded.append(mid)
    return {"recorded": recorded, "missing": missing, "asks": now_asks, "open": open_items(nums, now_asks, ids),
            "nums": nums, "round": rnd}
