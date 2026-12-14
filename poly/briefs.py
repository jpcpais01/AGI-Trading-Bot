"""Phase 1 briefs, written from the blind sheets: the researchers', the censors' and the seats' (design section 3.4).

Until Dec 5 the chair wrote some 40 briefs by hand every council, from prompts/poly_council.md: slow, and each one a
chance to drop a standard question, a lane's playbook, a held market's earlier findings or the seat's folder rule.
`python -m poly briefs --session <s>` writes them all from the scan's blind sheets (`research/<s>/markets.jsonl` and
the batch files), `notes/theses.md` and `notes/estimates.jsonl`. It reads no price and prints counts and a path only.

The wording follows the prompt: briefs ask for numbers and evidence, never for thinking written out (Dec 5: the API's
safeguards stopped four seats whose brief asked them to work each market through in writing; tests_poly.py guards
the phrases), and the seats' folders are private (Dec 4: seats sharing a scratchpad read each other's drafts).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import config as C

STANDARD = """For every market answer the standard questions, each under its own heading:
1. Where things stand today: the latest dated facts, the last seven days first. Search the last seven days on
   their own ("<subject> news <this month>"), and read the subject's own latest filing, post or official count.
   Search the last two days with the search tool's extended mode (`mode: "extended"`): on Dec 10 the standard index
   had nothing from that day for two researchers (Putin's press conference, TIME's pick), and one extended search
   found the press conference's headlines.
2. What is scheduled before the deadline: dates, procedures, who decides.
3. The base rate: how often comparable cases resolved Yes, with the cases named, the most recent one first and
   dated (the last meeting, the last print, the last filing: Dec 8, three of ten trades' cards missed it).
4. The rules: what the resolution source shows now; the edge cases (time zone, what counts, ties, delays). When a
   named page or counter settles it (TwitchTracker, FlixPatrol, The Numbers, a CDC table), find that page's own
   figure: a press figure that also counts another platform, region or period measures something else, so say
   what it counts (Dec 13: the press's 300K+ peaks for a Twitch marathon counted YouTube too; the Twitch-only
   peak was ~113K, and the blind room priced every bracket off the press figure).
5. The other side: the strongest evidence against the obvious answer."""

# The lanes' playbooks (prompts/poly_council.md, "Lane playbooks"): the researchers' extra questions.
PLAYBOOK = {
    "esports": "Esports: stand-ins and roster changes, recent results against teams of this level, map pool vs the "
               "opponent's bans, best-of-one vs best-of-three variance, travel, visas, patch changes.",
    "politics": "Politics: who decides, by what procedure and by when; the vote count and the whip; the calendar "
                "(sessions, recesses, deadlines); raw polls (never a model's win chance); official statements by name.",
    "geopolitics": "Geopolitics: who decides, by what procedure and by when; the calendar; official statements by "
                   "name; what exactly happened on which date, from primary or wire sources.",
    "culture": "Culture: the precursor record (critics' scores of earlier work, guild awards), release dates and screen "
               "counts, chart rules (what counts and when the week closes), the people who actually vote vs fan noise; "
               "for a streaming chart, the publisher's own methodology page.",
    "mentions": "Mentions (will X say Y): the event's format and length, transcripts of the person's comparable "
                "speeches and how often the word appeared, the topic of the day.",
    "tech": "Tech: release cadences, filing rules (an 8-K within 4 business days), leaderboards' update rules, launch "
            "windows; for a listed company, every SEC filing of the last 30 days by form type (the index at "
            "data.sec.gov/submissions/CIK<10 digits>.json answers where www.sec.gov refuses tools).",
    "science": "Science and health counts: the publishing agency's counting rules and schedule (which day the count "
               "updates, confirmed vs probable cases, the cut-off of the week it counts), the last four official "
               "prints each with its date and cut-off, the weekly growth they imply, reporting lags and revisions, and "
               "how the agency posted over the last holidays; for a national count, the largest contributors' own "
               "latest counts, each dated (the state or regional health departments lead the national counter by "
               "days to weeks); for an outbreak or a pandemic, who declares it and by what criteria.",
    "finance": "Finance and crypto events: the company's or the regulator's calendar, filing rules, the listing or "
               "approval procedure and its usual timing; for a count published by an agency, how it behaved in the "
               "last shutdown and the last holidays.",
    "crypto": "Finance and crypto events: the company's or the regulator's calendar, filing rules, the listing or "
              "approval procedure and its usual timing.",
}

PERSONA = {  # prompts/poly_council.md, "The seats"; the folder name is the role's key
    "actuary": ("Actuary", "You price the outside view. Before any news, name the reference class and its base rate: "
                "how often do sitting ministers leave within N weeks, how often does a bill out of committee pass by "
                "the deadline, how often does a film's critics score land above its predecessor's. For 'by date' "
                "questions use a hazard rate: P = 1 - exp(-lambda*t) with t the time left. Write your first number "
                "before reading today's cards, then adjust."),
    "beat": ("Beat reporter", "You know the beat cold: vote counts, whips, calendars and procedure in politics; who "
             "decides and by when in geopolitics; release schedules, precursor awards and charts in culture; filings "
             "and launch cadences in tech; an agency's counting rules in science and health. You bring the inside "
             "view and the latest facts. You are the seat most exposed to a good story: name the evidence, not the "
             "narrative."),
    "rules": ("Rules lawyer", "You read the rules and the resolution source word by word. Your number prices the gap "
              "between 'it happens' and 'it resolves Yes': the exact deadline and time zone, what counts as announced "
              "or confirmed, ties, postponements, edge cases that resolve 50/50 or at the 'last fair price', the "
              "source going dark, disputes. A market whose rules hand the outcome to the venue's discretion gets "
              "flagged UNTRADEABLE in your evidence line."),
    "short": ("Short-seller", "You argue against the obvious answer on every market, with evidence. You hunt the "
              "vivid-story trap, recency, the dramatic outcome the internet wants, and the status quo people forget "
              "(most 'X out by Friday' markets resolve No). You run the swap test. Your number is your honest one, not "
              "a pose."),
    "quant": ("Quant", "You turn arguments into numbers. Decompose (P(A) = P(A|B)P(B) + ...), build the simple model the "
              "question deserves (an Elo from results, a polling average with a realistic error, a hazard rate, a "
              "count's Poisson tail), check that linked markets add up (the outcomes of one event sum to 100%), and "
              "read our own calibration record to correct the room's known lean."),
}


DROP_FIELDS = ("status", "our latest number", "card", "exit if")   # the side, our numbers, the card's "We bet No"


# A sentence that names our side or our trades (blind_notes drops it): a side in capitals, "bet", "not traded", "we hold".
SIDE_CAPS = re.compile(r"\b(?:YES|NO)\b")
SIDE_WORDS = re.compile(r"\bnot traded\b|\bbet(?:s|ting)?\b|\bwe (?:hold|held|bid|bought|sold|own)\b"
                        r"|\bheld\s+\d{5,}\b", re.I)     # "Related: held 1090496." names a position (Dec 7)
# Our own probability written as a decimal in brackets: "keeps a held vote likely to pass (~0.87)" (Dec 7).
OUR_DECIMAL = re.compile(r"\s*\((?:p\s*=?\s*)?~?\s*0?\.\d+\)")
# A heading's bracket that says what we did or which side we took, wherever in the bracket it says it: "(passed Dec 8:
# our side was YES)" began with "passed", so the "(our ...)" rule missed it and a seat flagged it on Dec 9.
SIDE_BRACKET = re.compile(r"\s*\((?=[^)]*(?:(?i:\b(?:our|side|passed|sold|bought|held|bet|traded)\b)"
                          r"|\b(?:YES|NO)\b))[^)]*\)")


def _logical_lines(text: str) -> list[str]:
    """theses.md wraps long entries onto indented continuation lines, and a bracket or a sentence can straddle the
    wrap: on Dec 7 three seats flagged '(our blind 16% / 13%, Dec 6; never held: the Dec 5 NO' + '  bid expired
    unfilled)' (our numbers and a past bid's side) and 'Related: held' + '  1090496.' (a held position), which the
    line-by-line filters could not see whole. Each line and its continuation lines become one line before filtering."""
    out: list[str] = []
    for line in text.splitlines():
        if line.startswith(" ") and line.strip() and out and out[-1].strip():
            out[-1] = out[-1].rstrip() + " " + line.strip()
        else:
            out.append(line)
    return out


def blind_notes(theses: str) -> str:
    """The seats' copy of notes/theses.md: the dated facts and rules of held and watched markets, without our side, our
    numbers or the card (Dec 5: a seat flagged that a held market's side plus our informed number bounds the price the
    council bet against, and set both aside; the seats read this extract instead)."""
    out, skip, weather = [], False, False
    for line in _logical_lines(theses):
        if line.startswith("#"):
            # A weather entry is left out whole: no council forecasts weather again (João, 2026-12-06), and its model
            # odds ("pooled ensembles give 5°C about 56%") read like a forecaster's number (Dec 6: a seat flagged one).
            weather = bool(re.match(r"#{2,3}\s+\d+\b", line)) and bool(re.search(C.WEATHER, line, re.I))
            if weather:
                continue
            skip = False
            line = re.sub(r":\s*we (?:hold|bid|held|sold)\b.*$", "", line, flags=re.I)
            line = re.sub(r"\s*\((?:our|blind|informed)[^)]*\)", "", line, flags=re.I)
            line = SIDE_BRACKET.sub("", line)
            if re.match(r"#+\s*Theses\b", line):
                line = "# Earlier councils' dated facts (the seats' copy: no side, no numbers of ours)"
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
        # Our number in brackets, alone or with a note: "(42.5%)", "(35%; chair pass, just over the bar ...)" (Dec 6:
        # a seat flagged the second kind, which also bounds the price we passed at).
        line = re.sub(r"\s*\(~?\d+(?:\.\d+)?%[^)]*\)", "", line)
        line = OUR_DECIMAL.sub("", line)
        # Our side in a thesis's own words: "Against us: the rail span still runs" (Dec 6: a seat flagged it).
        line = re.sub(r"\b(?:against|for) us\b", lambda m: m.group(0).split()[0] + " this reading", line, flags=re.I)
        line = re.sub(r"\bour (side|bet|position)\b", r"this \1", line, flags=re.I)
        # The seats' numbers a chair wrote into a thesis: "Seats: ~31-35% by Dec 9 plus ~12% for Dec 10-23." (Dec 6).
        line = re.sub(r"\s*\b(?:Seats?|The room|Council|Ours?)\b(?:[^.;:]*):[^.;]*\d+(?:\.\d+)?%[^.;]*[.;]?", "",
                      line, flags=re.I)
        # Our side in a thesis's prose: "The NVIDIA 10-Q NO is the other side of the story.", "Not traded: it would
        # double the doomsday bet." (Dec 6: a seat flagged both). The whole sentence goes; a field's label stays.
        lead, body = re.match(r"^(\s*(?:- [A-Za-z' ]+:\s*)?)(.*)$", line).groups()
        kept = [s for s in re.split(r"(?<=[.;])\s+", body) if not SIDE_WORDS.search(s) and not SIDE_CAPS.search(s)]
        if body and not kept:
            skip = line.startswith("-") or skip     # a bullet that was all side goes with its continuation lines
            continue
        line = lead + " ".join(kept)
        out.append(line)
    return "\n".join(out) + "\n"


def _rows(session: str) -> list[dict]:
    path = C.RESEARCH / session / "markets.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _batches(session: str) -> dict[int, list[str]]:
    out = {}
    for path in sorted((C.RESEARCH / session).glob("batch-*.md")):
        k = int(re.search(r"batch-(\d+)\.md$", path.name).group(1))
        out[k] = re.findall(r"^- id (\d+) ", path.read_text(), re.M)
    return dict(sorted(out.items()))


def _earlier(mid: str, held: bool, notes: str, path: Path) -> str:
    """The line that sends a researcher to an earlier council's dated facts on this market, if there are any. It names
    the seats' copy of the notes (`notes.blind.md`), never notes/theses.md: on Dec 10 researchers cited theses.md as
    the source of facts they had read there, the censors passed it on, and four cards pointed the seats at the file
    that holds our side (they flagged them). The copy has the same dated facts; each is re-checked at its own source."""
    if not re.search(rf"\b{re.escape(mid)}\b", notes):
        return ""
    # Dec 13: re-checking every earlier fact of a held market took most of the box; researchers 5, 6 and 8 each held
    # two and left their three new markets nearly empty (a few hundred bytes each against 5-10 KB on the held ones).
    # The seats read the same notes, so the file carries what changed, and the old facts are not copied in.
    if held:
        return (f"- {mid} is HELD: read its entry in `{path}` (search the id) first. The seats read it too: do not "
                "copy its facts into your file. Re-check at its own source only the fact the market turns on (the "
                "latest count, filing or date) and cite that source; spend the rest on what changed since its last "
                "thesis, and no more searches on it than on a new market.")
    return (f"- {mid} was looked at by an earlier council: read its lines in `{path}` (search the id) first. The "
            "seats read them too: re-check at its own source only the fact the market turns on, then: what changed "
            "since?")


def research_brief(session: str, k: int, markets: list[dict], notes: str, minutes: int = 15,
                   searches: int = 20) -> str:
    """`notes`: the seats' copy of the earlier councils' notes (`blind_notes`), which this session wrote to
    research/<session>/notes.blind.md."""
    ids = [str(m["id"]) for m in markets]
    held_any = any(m.get("held") for m in markets)
    lines = [f"You are researcher-{k} of the Polymarket council (phase 1). Session {session}.", "",
             f"Your markets: {', '.join(ids)}. Their sheets (question, rules, dates; no prices) are in "
             f"`{C.RESEARCH / session / 'markets.md'}`: search the sheet for each id.",
             f"Write one file a market: `{C.RAW / session}/<market id>.md`, one section per question, each fact with "
             "its source URL and date. Write each answer as soon as you have it, so a stop at any moment leaves a "
             "useful file. Downloads, data files and scripts go only in your own work folder, "
             f"`/tmp/research_{k}/{session}/`: never in the session-wide temporary folder, where other members work "
             "(Dec 5: researchers left weather, quake and token downloads there).",
             f"Time box: about {minutes} minutes and about {searches} searches or fetches for the "
             f"{len(ids)} (about {max(1, searches // max(1, len(ids)))} a market"
             + ("; the held ones first, each with no more than a new one gets" if held_any else "")
             + "). A site that refuses or blocks you is noted once and "
             "skipped, never retried or chased through mirrors; these refused on every try before: "
             f"{', '.join(C.REFUSED_HOSTS)}. A partial answer on time beats a full one late. When the chair writes "
             "\"write what you have now\", stop, finish the files and reply.", "", STANDARD, ""]
    books = []
    for m in markets:
        book = PLAYBOOK.get(str(m.get("lane") or ""))
        if book and book not in books:
            books.append(book)
    if books:
        lines += ["Add the lane playbook's questions:"] + [f"- {b}" for b in books] + [""]
    blind = C.RESEARCH / session / "notes.blind.md"
    earlier = [e for e in (_earlier(str(m["id"]), bool(m.get("held")), notes, blind) for m in markets) if e]
    if earlier:
        lines += ["Earlier councils' findings (blind-safe notes: no prices):"] + earlier + [""]
    lines.append("Your reply to the chair is ONE line: `Done: <n> questions, <m> sources, <k> unanswered.` Never quote a "
                 "finding, never mention a price or a probability.")
    return "\n".join(lines)


def censor_brief(session: str, k: int, ids: list[str]) -> str:
    first = k * 1000
    return "\n".join([
        f"You are censor-{k} of the Polymarket council. Session {session}.",
        f"Read the raw notes of these markets: `{C.RAW / session}/<id>.md` for {', '.join(ids)} (a file that is "
        "missing or empty: skip it and say so in your count).",
        f"Write fact cards, one JSON object per line, one file a market: `{C.LEDGER / 'censor' / session}/"
        f"cards-{k}-<market id>.jsonl`, each written as soon as that market is done, before you read the next one. "
        f"Card ids from {first} ({first}, {first + 1}, ...), counting on across your files, each card with its "
        "\"market\" id. Never put all your cards in one write: one call cannot hold a hundred cards (Dec 8: a censor "
        "hit the output limit and another had nothing on disk after 33 minutes).",
        "Per market, the decisive facts first, about 6 to 15 cards: today's dated facts, the schedule before the "
        "deadline, the base-rate cases with names, the rules points (what counts, time zones, the resolution source's "
        "current state), and the strongest evidence against the obvious answer. One fact a card, in your own words, "
        "with its source URL and date. A fact the notes took from an earlier council's file keeps the URL and date "
        "it came from: a file of ours (anything under poly_journal/) is never a card's source (Dec 10: four cards "
        "cited notes/theses.md, the file that holds our side, and the seats flagged them).",
        "Follow your rules: keep facts, remove every price, odd, probability, crowd framing and prediction-site or "
        "bookmaker name. A percentage that is a fact (a vote share, an inflation print) is fine; a percentage that is "
        "anybody's chance of the event is not.",
        "One exception: the venue's own ruling on an earlier market (how a market with the same or like wording "
        "resolved, and its clarification text) is a rules fact. Keep it as a card with \"kind\": \"venue-ruling\", "
        "the claim in the form `The venue resolved its \"<question>\" market No (closed <date>) after <event>`, the "
        "venue's own market page as the source, and nothing else from that page: no price, volume, move or comment "
        "(Dec 12: a censor dropped how the \"invade Venezuela by Jan 31, 2026\" market resolved after the Maduro raid, "
        "and the blind room never had the precedent).",
        "Your reply to the chair is ONE line: `Done: <n> cards, <k> odds mentions removed.` Never quote what you "
        "removed."])


def qround_tag(k: int, round_no: int = 1) -> str:
    """A question round's name: `q3` for batch 3's first, `q3r2` for its second (researcher-q3, censor-q3, the raw
    files q3-<id>.md, the card files cards-q3-<id>.jsonl)."""
    return f"q{k}" if round_no == 1 else f"q{k}r{round_no}"


def qround_first_id(k: int, round_no: int = 1) -> int:
    """A question round's first card id: the upper half of one of the batch's two censors' ranges (censor j numbers
    from j*1000 and writes well under 500 cards), so batch 3's first round numbers from 5500 and its second from
    6500."""
    if round_no not in (1, 2):
        raise ValueError("a batch has at most two question rounds")
    return (2 * k - 2 + round_no) * 1000 + 500


def qround_brief(session: str, k: int, ids: list[str], asks: dict[str, list[str]], rows: dict[str, dict],
                 round_no: int = 1, minutes: int = 9, searches: int = 14) -> str:
    """The researcher's brief of batch k's question round (prompts/poly_council.md, Stage 2 step 4): the seats' own
    `Q <id>:` lines, whole and grouped by market, the soonest due first. Dec 11-13: the chair copied them by hand into
    a brief and a censor's brief for every batch (five pairs on Dec 13, about 25 minutes of the blind pass)."""
    tag = qround_tag(k, round_no)
    lines = [f"You are researcher-{tag} of the Polymarket council (phase 1, a question round). Session {session}.", "",
             f"The seats of batch {k} asked for facts the cards lack. Your markets: {', '.join(ids)}. Their sheets "
             f"(question, rules, dates; no prices) are in `{C.RESEARCH / session / 'markets.md'}`: search the sheet "
             "for each id.",
             f"Write one file a market: `{C.RAW / session}/{tag}-<market id>.md`, one section per question below, "
             "each fact with its source URL and date. Write each answer as soon as you have it, so a stop at any "
             f"moment leaves a useful file. Downloads and scripts only in `/tmp/research_{tag}/{session}/`.",
             f"Time box: {minutes} minutes hard, about {searches} searches or fetches in all, in the order below (the "
             "soonest due first: the first market matters most). Seats often ask the same thing in other words: "
             "answer each fact once, in the first file that asks it, and name the other ids it serves. A question "
             "about a day still to come (a hearing, a release, an opening weekend) gets the latest dated facts before "
             "it and says that the day has not come yet. Use the search tool's extended mode (`mode: \"extended\"`) "
             "for anything dated in the last three days. A site that refuses is noted once and skipped, never "
             f"retried; these refused before: {', '.join(C.REFUSED_HOSTS)}. At {minutes} minutes, write what you "
             "have and reply.", ""]
    for mid in ids:
        row = rows.get(mid, {})
        due = f"; due in {float(row['days_left']):.0f} days" if row.get("days_left") is not None else ""
        lines.append(f"{mid} ({row.get('question') or 'see its sheet'}{due}):")
        lines += [f"- {a}" for a in asks.get(mid, [])] + [""]
    lines.append("Your reply to the chair is ONE line: `Done: <n> questions, <m> sources, <k> unanswered.` Never quote a "
                 "finding, never mention a price or a probability.")
    return "\n".join(lines)


def qround_censor_brief(session: str, k: int, ids: list[str], round_no: int = 1) -> str:
    """The censor's brief of a question round: the round's raw files, card ids from `qround_first_id`."""
    tag, first = qround_tag(k, round_no), qround_first_id(k, round_no)
    full = censor_brief(session, k, ids).splitlines()
    rules = [line for line in full if line.startswith(("Follow your rules", "One exception"))]
    return "\n".join([
        f"You are censor-{tag} of the Polymarket council. Session {session}.",
        f"Read the raw notes of a question round (the seats asked for these facts): `{C.RAW / session}/{tag}-<id>.md` "
        f"for every such file there (markets among {', '.join(ids)}, and any linked market the researcher filed "
        "beside them; a file that is missing or empty: skip it and say so in your count).",
        f"Write fact cards, one JSON object per line, one file a market: `{C.LEDGER / 'censor' / session}/"
        f"cards-{tag}-<market id>.jsonl`, each written as soon as that market is done, before you read the next one. "
        f"Card ids from {first} ({first}, {first + 1}, ...), counting on across your files, each card with its "
        "\"market\" id.",
        "Per market, the decisive facts first, about 5 to 12 cards: the answers to the seats' questions (dated facts, "
        "the rules points, the venue's own past rulings), one fact a card, in your own words, with its source URL and "
        "date. A question the notes could not answer gets one card saying what was searched and not found, dated. A "
        "file of ours (anything under poly_journal/) is never a card's source.",
        *rules,
        "Your reply to the chair is ONE line: `Done: <n> cards, <k> odds mentions removed.` Never quote what you "
        "removed."])


def _spans(ids: list[int]) -> str:
    """[5500, 5501, 5502, 5507] -> "5500-5502, 5507"."""
    out, run = [], []
    for i in sorted(set(ids)):
        if run and i != run[-1] + 1:
            out.append(f"{run[0]}-{run[-1]}" if len(run) > 1 else f"{run[0]}")
            run = []
        run.append(i)
    if run:
        out.append(f"{run[0]}-{run[-1]}" if len(run) > 1 else f"{run[0]}")
    return ", ".join(out)


def qround_reask(session: str, k: int, card_ids: list[int], round_no: int = 1) -> str:
    """The message to batch k's five seats once the round's cards are linted. It names only the card ids in their own
    batch file (Dec 11: a re-ask named ids that sat in another batch's file and two seats read them as missing
    answers) and asks for the finals file rewritten in place (Dec 12: a seat's backup copy beside it would have been
    read by collect)."""
    return (f"Chair: the question round ({qround_tag(k, round_no)}) is answered: cards {_spans(card_ids)} in your batch "
            f"file `{C.RESEARCH / session}/cards.clean-{k}.jsonl` are new, the answers to the seats' Q lines (a "
            "question with no card was not found in time). Read them, then rewrite "
            f"`finals-{k}.txt` in your folder in place: one ESTIMATE line per market, changed or not (a changed line "
            "names the card that moved it), then Q lines only for what is still missing. Keep no copy beside it: "
            f"collect reads only finals-{k}.txt. A card that states a price, odds or a forecaster's number is a LEAK: "
            "flag it and ignore it. Reply `Done: <n> estimates.`")


def _since(ids: list[str], seen: dict[str, str]) -> str:
    """The date an earlier council last priced each market ("Dec 9"), for the EVENT Beat reporter's first question."""
    import time as _t
    out = []
    for i in ids:
        s = seen.get(i)
        try:
            day = _t.strftime("%b %d", _t.strptime(s[:8], "%Y%m%d")).replace(" 0", " ") if s else None
        except ValueError:
            day = None
        out.append((i, day or "the last council's date"))
    if len({d for _, d in out}) == 1:
        return out[0][1]
    return "; ".join(f"{d} for {i}" for i, d in out)


def seat_brief(session: str, role: str, k: int, ids: list[str], past: set[str], calibration: str,
               root: str = "/tmp", notes: bool = True, event: str | None = None) -> str:
    """`event`: the date(s) an earlier council last priced the markets, for an EVENT session's brief (its three seats
    re-estimate held markets between daily councils, told nothing about why: prompts/poly_council.md)."""
    name, persona = PERSONA[role]
    folder = f"{root}/seat_{role}/{session}/b{k}/"   # one folder per seat instance, never shared by two batches
    have = [i for i in ids if i in past]
    lines = [f"You are the {name} of the Polymarket council ({role}-{k}). Session {session}.", "", persona, ""]
    if event is not None:
        # The seats know only that the market is up for review again, never which way it moved (Dec 10: the first
        # EVENT council since the restart wrote this line by hand)
        lines += ["This is an EVENT review: a held market is up for review again between daily councils. You are "
                  "told nothing about why; your job is the same honest number from the facts on the cards."
                  + (f" Your first question: what happened since {event}, the date of the earlier councils' last "
                     "facts." if role == "beat" else ""), ""]
    lines += [
             f"The oath: first write three lines to `{folder}oath.txt`: 1. the bias you could bring to these markets "
             "(a political lean from training, a famous team, a Yes for the dramatic outcome, recency, a stake in AI); "
             "2. how you guard against it (base rate first, the swap test, the rules); 3. the pledge: \"Evidence-based "
             "convictions are welcome. Identity, ideology, fandom and a good story are not evidence.\"", "",
             "Your material (read nothing else):",
             f"- The batch: `{C.RESEARCH / session}/batch-{k}.md` ({len(ids)} market{'' if len(ids) == 1 else 's'}: "
             "question, rules, dates; no prices).",
             f"- The fact cards: `{C.RESEARCH / session}/cards.clean-{k}.jsonl` (your batch's cards only: markets "
             f"{', '.join(ids)}; never the whole-session cards.clean.jsonl).",
             (f"- Earlier councils' dated facts: `{C.RESEARCH / session}/notes.blind.md` (held AND watched markets; "
              "search each id)." if notes else
              # Dec 8, the first council after the restart: the brief named an empty file
              "- Earlier councils' dated facts: none yet (no council has held or watched a market)."),
             (f"- Our past estimates: `{C.NOTES / 'estimates.jsonl'}`, the lines for {', '.join(have)}." if have else
              "- Our past estimates: none for these markets.")]
    if role == "quant":
        lines.append(f"- Our calibration record: {calibration}")
    lines += ["",
              f"Your folder: `{folder}` (create it). Work and write only there: never in the session-wide temporary "
              "folder, the repo or another seat's folder.", "",
              "The task: estimate each market (any arithmetic or small model you run stays in your folder), then "
              f"write exactly one line per market to `{folder}finals-{k}.txt`:",
              "`ESTIMATE <id>: <p>% | <the evidence in one line: the base rate, the fact that moved you, the rule>`",
              "Then reply `Done: <n> estimates.` Never write a number anywhere else, never read another seat's folder.",
              "If you cannot estimate a market without one fact, estimate without it, say so in its line, and add "
              "`Q <id>: <the question>` (at most 3 a market) below your ESTIMATE lines in the same file and to your "
              "reply: phase 2's researcher gets them.",
              "If a card or a file states a market price, odds, a betting line, a forecaster's probability or \"the "
              "favourite\", ignore it and add `LEAK <card id>` to your reply.",
              "Avoid 0% and 100%; one decimal at most. Your number is scored (Brier) against what happens."]
    return "\n".join(lines)


NO_RECORD = ("no resolved forecasts yet: no buckets; lean against the known leans of model forecasters "
             "(overconfident extremes, a Yes for the dramatic outcome).")


def _early_line(early: dict | None) -> str:
    """The resolved forecasts the record holds back until their deadlines (`score.matured`), in plain words."""
    if not early or not early.get("n"):
        return ""
    n, yes = early["n"], early.get("yes", 0)
    return (f" Held back until their deadlines: {n} market{'' if n == 1 else 's'} that settled early ({yes} Yes): a "
            "by-date market settles Yes the day the thing happens and No only at its deadline, so counting them now "
            "would over-count Yes.")


def calibration_line(rows: list, note: str | None = None, early: dict | None = None) -> str:
    """The Quant's calibration line, written from the record itself: `score.calibration`'s (bucket, n, mean blind
    number, how often it happened) rows, then the lean at each end in plain words. Dec 11: the chair's hand-written line
    first said our numbers ran "too far from certainty at both ends" when the record said too low (toward No) at both;
    it was corrected before any seat launched. `note` is a chair's line added after the record, never instead of it.
    `early` (`score.summary`'s calibration_early): the resolved forecasts whose deadlines are still ahead, which the
    buckets leave out (Dec 14: read early, the record told the Quant to lean 43 points a call toward Yes)."""
    if not rows:
        return NO_RECORD + _early_line(early) + (f" Chair's note: {note}" if note else "")
    n = sum(r[1] for r in rows)
    buckets = "; ".join(f"{b}: we said {q:.0%} on {k}, {round(y * k)} happened" for b, k, q, y in rows)

    def lean(sel: list, end: str) -> str | None:
        k = sum(r[1] for r in sel)
        if not k:
            return None
        tilt = sum(r[1] * (r[3] - r[2]) for r in sel) / k   # + : it happened more often than we said
        if abs(tilt) < 0.05:
            return f"about right {end} ({k} calls)"
        way = "too low (toward No)" if tilt > 0 else "too high (toward Yes)"
        return f"{way} {end} ({k} calls, {abs(tilt) * 100:.0f} points a call)"

    parts = [x for x in (lean([r for r in rows if r[2] < 0.5], "under 50%"),
                         lean([r for r in rows if r[2] >= 0.5], "from 50% up")) if x]
    small = (" Small sample: correct only where the evidence is thin, and keep a number off the tail when the deciding "
             "source is unread." if n < 30 else "")
    return (f"{n} resolved blind numbers whose deadlines have passed: {buckets}. Lean: {'; '.join(parts)}.{small}"
            + _early_line(early) + (f" Chair's note: {note}" if note else ""))


def write_all(session: str, out: Path, calibration: str, per_researcher: int = 5) -> dict:
    """Every phase 1 brief of one session, one file each, into `out`. Returns the counts."""
    rows = _rows(session)
    theses = C.THESES.read_text() if C.THESES.exists() else ""
    est_path = C.NOTES / "estimates.jsonl"
    past, seen = set(), {}
    if est_path.exists():
        for line in est_path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                if r.get("session") != session:
                    past.add(str(r.get("market")))
                    if str(r.get("session") or "") > seen.get(str(r.get("market")), ""):
                        seen[str(r.get("market"))] = str(r.get("session"))
    event = (C.RESEARCH / session / C.EVENT_MARKER).exists()
    out.mkdir(parents=True, exist_ok=True)
    blind = blind_notes(theses)
    (C.RESEARCH / session / "notes.blind.md").write_text(blind)
    n = {"research": 0, "censor": 0, "seat": 0}
    # One censor a researcher, on its five markets, launched as that researcher finishes (Dec 8: one censor for two
    # researchers' ten markets ran 19-39 minutes against ~10, and seat batches waited on the slowest).
    for i in range(0, len(rows), per_researcher):
        k = i // per_researcher + 1
        chunk = rows[i:i + per_researcher]
        (out / f"research-{k}.txt").write_text(research_brief(session, k, chunk, blind))
        (out / f"censor-{k}.txt").write_text(censor_brief(session, k, [str(m["id"]) for m in chunk]))
        n["research"] += 1
        n["censor"] += 1
    for k, ids in _batches(session).items():
        # An EVENT session (`scan --markets`) seats the Beat reporter, the Rules lawyer and the Short-seller only
        for role in (C.EVENT_SEATS if event else PERSONA):
            (out / f"seat-{role}-{k}.txt").write_text(seat_brief(session, role, k, ids, past, calibration,
                                                                 notes=bool(blind.strip()),
                                                                 event=_since(ids, seen) if event else None))
            n["seat"] += 1
    return n
