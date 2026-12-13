"""The odds-blind wall's last gate: a lint over the Censor's fact cards (design section 5).

A fact card is one JSON line: {"id", "market", "claim", "source", "date", "quote"}. Besides odds words, betting
lines and prediction-site names, the lint knows the sealed prices, so it looks for the market's own price in any
form (37%, 37¢, 0.37). A card with any hit goes to the quarantine in the ledger; the council reads only the clean
file. The lint reports the KIND of each hit, never the text it matched, so running it in phase 1 leaks nothing.

It is a backstop, not the wall itself: the Censor is told never to write these words, so a hit means a leak got
through or a quote needs rewriting. False positives cost one card; a false negative costs the council's blindness,
so the patterns lean strict.
"""
from __future__ import annotations

import json
import os
import math
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

from . import config as C
from . import sealed

# Prediction sites, bookmakers and forecasters: their output is somebody else's probability (design section 5).
VENUE = re.compile(r"""\b(?:
    poly\s?markets?|kalshi|predictit|manifold\s?markets|manifold\.markets|metaculus|smarkets|betfair|
    bet365|draftkings|fanduel|bovada|betmgm|betway|betonline|betrivers|1xbet|ggbet|gg\.bet|thunderpick|
    rivalry\.com|stake\.com|unibet|ladbrokes|paddy\s?power|william\s?hill|sky\s?bet|caesars\s+sportsbook|
    oddschecker|oddsportal|oddspedia|oddsshark|vegasinsider|action\s+network|covers\.com|
    sportsbooks?|sports\s+books?|bookmakers?|bookies|oddsmakers?|linemakers?|
    good\s+judgment|superforecast\w*|hypermind|fivethirtyeight|silver\s+bulletin|race\s+to\s+the\s+wh|fedwatch|
    prediction\s+markets?|prediction-markets?|betting\s+(?:markets?|exchanges?|odds|lines?|sites?|favou?rites?)
)\b""", re.I | re.X)
PINNACLE = re.compile(r"\bPinnacle(?:\s+Sports)?\b")   # case-sensitive: "the pinnacle of her career" is fine

# Crowd framing and odds vocabulary.
IDIOMS = re.compile(r"\bat\s+odds\s+(?:with|over)\b|\bagainst\s+(?:all\s+)?(?:the\s+)?odds\b|\bodds\s+and\s+ends\b", re.I)
ODDS = re.compile(r"""\b(?:
    odds(?:-on)?|implied\s+(?:probability|chance|odds)|win\s+probabilit(?:y|ies)|
    probability\s+(?:of|that|to)|likelihood\s+(?:of|that)|
    long[\s-]?shots?|underdogs?|dark\s+horses?|
    (?:the|a|heavy|heavily|clear|strong|overwhelming|big|firm|early|pre-?tournament|tournament|odds-on|hot|slight|
       narrow|consensus|overall|outright|title|race)\s+favou?rites?|
    favou?rites?\s+(?:to|for)|favou?red\s+(?:to|by|over|against)|
    priced\s+in|pricing\s+in|punters?|bettors?|gamblers?|wager(?:s|ed|ing)?|
    money\s?lines?|point\s+spreads?|over/under|handicap|
    traders?\s+(?:expect|see|bet|give|put|think|now\s+see|are\s+betting|are\s+pricing)|
    markets?\s+(?:expects?|expected|gives?|puts?|impl(?:y|ies|ied)|(?:are|is|were|was)\s+pricing)|
    tipped\s+to|widely\s+(?:expected|seen|tipped|viewed)|expected\s+to\s+win|
    \d+(?:\.\d+)?\s*(?:-|\s)to(?:-|\s)\d+\s+(?:shot|odds|on|against|favou?rite|underdog)
)\b""", re.I | re.X)
CHANCE = re.compile(r"""\bchances?\s+(?:of|that)\b|\bchances?\s+(?:to|at)\s+(?:win\w*|take|claim|lift|reach|
    advance|qualify|beat|become|pass|survive|retain|clinch|secure|the\s+title)\b""", re.I | re.X)

# American odds (+150, -110); not years, scores or ranges.
LINE = re.compile(r"(?<![\w.$€£])[+-]\d{3,4}(?![\w.%])")
# A percentage next to a chance word: "a 30% chance", "probability of 0.3 (30%)".
PCT = re.compile(r"\d+(?:\.\d+)?\s*(?:%|percent\b|per\s?cent\b|pct\b)", re.I)
CHANCE_WORD = re.compile(r"\b(?:chances?|probabilit\w*|likelihood|odds|implied|to\s+win)\b", re.I)
# Words that make a bare number read as a price: "trading at 37", "a 37% chance", "priced at .37".
MARKET_WORD = re.compile(r"""\b(?:trad(?:e|es|ed|ing|ers?)|pric(?:e|es|ed|ing)|markets?|bets?|betting|odds|chances?|
    probabilit\w*|implied|implies|expect\w*|shares?|contracts?|wager\w*|quoted?|bid|ask|valued?)\b""", re.I | re.X)
WINDOW = 40  # characters either side of a number in which a market word makes it read as a price

# Official meteorological services publish probabilities as data (a 40% chance of rain): allowed as evidence
# (design section 6, the weather lane). Their cards skip the chance checks, never the venue or sealed-price ones.
OFFICIAL_FORECASTS = (
    "weather.gov", "noaa.gov", "metoffice.gov.uk", "ecmwf.int", "open-meteo.com", "ipma.pt", "dwd.de",
    "meteofrance.com", "meteofrance.fr", "aemet.es", "knmi.nl", "meteoswiss.admin.ch", "met.no", "smhi.se",
    "bom.gov.au", "weather.gc.ca", "jma.go.jp", "kma.go.kr", "hko.gov.hk", "weather.gov.sg", "imd.gov.in",
)

KINDS = ("venue", "odds-word", "chance-word", "betting-line", "percent-chance", "sealed-price", "no-source")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    return re.sub(r"[−‒–—―]", "-", text)


def official(source: str) -> bool:
    host = urlparse(source if "//" in (source or "") else f"//{source}").hostname or ""
    return any(host == d or host.endswith("." + d) for d in OFFICIAL_FORECASTS)


def price_forms(prices) -> tuple[set[str], set[str]]:
    """The integer and one-decimal spellings of each price and its complement, in cents."""
    whole, tenths = set(), set()
    for p in prices:
        if p is None or not 0 < p < 1:
            continue
        for v in (p, 1 - p):
            c = round(v * 100, 6)
            whole.update({str(math.floor(c)), str(math.ceil(c))})
            if abs(c - round(c)) > 1e-6:
                tenths.add(f"{round(c, 1):.1f}")
    whole.discard("0")
    whole.discard("100")
    return whole, tenths


def _near_market_word(text: str, start: int, end: int) -> bool:
    window = text[max(0, start - WINDOW):end + WINDOW]
    return bool(MARKET_WORD.search(window) or VENUE.search(window))


def _sealed_price_hit(text: str, prices) -> bool:
    whole, tenths = price_forms(prices)
    for v in sorted(whole | tenths, key=len, reverse=True):
        num = re.escape(v)
        # 37¢, 37c, 37 cents: a price on its own (case-sensitive c, so 22C stays a temperature)
        if re.search(rf"(?<![\d.]){num}\s?(?:¢|c\b|cents?\b)", text):
            return True
        # 37%, 37 percent, and .37 / 0.37: a price only next to a market word
        dec = v.replace(".", "") if "." in v else v.zfill(2)
        forms = [rf"(?<![\d.]){num}\s*(?:%|percent\b|per\s?cent\b|pct\b)", rf"(?<![\d.])0?\.{dec}(?!\d)"]
        if dec.endswith("0") and len(dec) == 2:
            forms.append(rf"(?<![\d.])0?\.{dec[0]}(?!\d)")       # 0.2 for 20
        for form in forms:
            for m in re.finditer(form, text, re.I):
                if _near_market_word(text, m.start(), m.end()):
                    return True
    return False


def check(text: str, prices=(), source: str = "") -> list[str]:
    """The kinds of odds leak in `text`; never the text itself. `prices` are the sealed prices to look for."""
    text = normalize(text)
    hits = set()
    if VENUE.search(text) or PINNACLE.search(text):
        hits.add("venue")
    plain = IDIOMS.sub(" ", text)
    if ODDS.search(plain):
        hits.add("odds-word")
    if LINE.search(text):
        hits.add("betting-line")
    if not official(source):
        if CHANCE.search(plain):
            hits.add("chance-word")
        for m in PCT.finditer(plain):
            if CHANCE_WORD.search(plain[max(0, m.start() - WINDOW):m.end() + WINDOW]):
                hits.add("percent-chance")
                break
    if prices and _sealed_price_hit(text, prices):
        hits.add("sealed-price")
    return sorted(hits)


def card_text(card: dict) -> str:
    """Every value the council would read: all fields but the id, the market and the date."""
    return "\n".join(str(v) for k, v in card.items() if k not in ("id", "market", "date", "hits"))


def snapshot_prices(snapshot: dict, market: str | None) -> list[float]:
    """The prices to look for in a card: its market's YES mid, bid, ask and last trade (the NO side is implied).
    A card naming no known market is checked against every market in the snapshot."""
    markets = snapshot.get("markets", {})
    entry = markets.get(str(market)) if market is not None else None
    if entry is None and market is not None:
        entry = next((m for m in markets.values() if m.get("slug") == market), None)
    chosen = [entry] if entry else list(markets.values())
    return [m.get(k) for m in chosen for k in ("mid", "bid", "ask", "last") if m.get(k) is not None]


# A venue's own ruling on an earlier market: how a market with the same or like wording resolved, Yes or No, and its
# clarification text (Dec 12: the seats asked how "invade Venezuela by Jan 31, 2026" resolved after the raid that
# seized Maduro; the censor dropped the answer because its only source was the venue, so the blind room never had the
# rule's precedent and phase 2 found it). A card of this kind may cite the venue's own page and say "the venue"; the
# outcome is a rules fact, not a price, and every other check still runs on it.
VENUE_RULING = "venue-ruling"
VENUE_RULING_HOSTS = ("polymarket.com",)


def venue_ruling(card: dict) -> bool:
    """A venue-ruling card: its kind says so, its source is the venue's own page and its claim says how it resolved."""
    host = (urlparse(str(card.get("source") or "")).hostname or "").lower()
    return (card.get("kind") == VENUE_RULING and any(host == h or host.endswith("." + h) for h in VENUE_RULING_HOSTS)
            and bool(re.search(r"\b(?:resolved|ruled|clarif\w*)\b", str(card.get("claim") or ""), re.I)))


def lint_cards(cards: list[dict], snapshot: dict) -> tuple[list[dict], list[dict]]:
    clean, held = [], []
    for card in cards:
        hits = check(card_text(card), snapshot_prices(snapshot, card.get("market")), str(card.get("source", "")))
        if hits and venue_ruling(card):
            hits = [h for h in hits if h != "venue"]
        if not str(card.get("source", "")).strip():
            hits.append("no-source")
        if hits:
            held.append({**card, "hits": hits})
        else:
            clean.append(card)
    return clean, held


def read_cards(path: Path) -> list[dict]:
    cards = []
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            card = json.loads(line)
        except json.JSONDecodeError:
            card = {"id": f"line{n}", "claim": line, "source": ""}   # unparseable lines are linted as text
        card.setdefault("id", f"line{n}")
        cards.append(card)
    return cards


def censor_files(session: str, research: Path | None = None, ledger: Path | None = None) -> list[Path]:
    """The Censor's unlinted cards: every cards*.jsonl in ledger/censor/<session>/, one file per Censor batch, so
    Censors working in parallel never overwrite each other. They sit on the sealed side, where no seat reads (Dec 4:
    a seat found the unlinted cards lying beside the clean file in the blind folder). An older session's
    research/<session>/cards.jsonl is read only when that folder holds none."""
    batches = sorted((Path(ledger or C.LEDGER) / "censor" / session).glob("cards*.jsonl"))
    old = Path(research or C.RESEARCH) / session / "cards.jsonl"
    return batches or ([old] if old.exists() else [])


def _swap(path: Path, text: str) -> None:
    """Write `text` to `path` by a rename (a reader sees the old file or the new one, never half of one), and only if
    it changed."""
    if path.exists() and path.read_text() == text:
        return
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def lint_session(session: str, research: Path | None = None, ledger: Path | None = None) -> dict:
    """The Censor's batches (censor_files) -> research/<session>/cards.clean.jsonl + the ledger's quarantine.
    Returns counts and, per held card, its id and hit kinds only."""
    files = censor_files(session, research, ledger)
    research = Path(research or C.RESEARCH) / session
    quarantine = Path(ledger or C.LEDGER) / "quarantine"
    snap_path = sealed.path_for(session, Path(ledger or C.LEDGER) / "sealed")
    snapshot = sealed.unseal(snap_path) if snap_path.exists() else {"markets": {}}
    cards = [card for f in files for card in read_cards(f)]
    clean, held = lint_cards(cards, snapshot)
    research.mkdir(parents=True, exist_ok=True)
    _swap(research / "cards.clean.jsonl", "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in clean))
    # One clean file per seat batch (Dec 8: lint rewrote the whole-session file three times while batch 2's seats read
    # it; two seats' keyword scans printed other batches' cards). A batch's file holds only its markets' cards and is
    # rewritten only when they change, by a rename, so a seat never reads a half-written file.
    for path in sorted(research.glob("batch-*.md")):
        k = re.search(r"batch-(\d+)\.md$", path.name)
        if not k:
            continue
        ids = set(re.findall(r"^- id (\d+) ", path.read_text(), re.M))
        _swap(research / f"cards.clean-{k.group(1)}.jsonl",
              "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in clean if str(c.get("market")) in ids))
    quarantine.mkdir(parents=True, exist_ok=True)
    (quarantine / f"{session}.jsonl").write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in held))
    return {"cards": len(cards), "clean": len(clean), "held": [(c["id"], c["hits"]) for c in held],
            "sealed": snap_path.exists(), "files": len(files),
            "blind_folder": any(f.parent == research for f in files)}


# ---- the council's own files: the notes every chair reads before its blind scan, the asks every seat reads ----

# Dec 11: three Dec 10 lessons in notes/lessons.md carried crowd moves on held markets (a rung's price in cents a week
# apart, a side's move in points in a day, a side's run from one % to another) and Dec 8's "above the crowd"; every
# chair reads the notes before its blind scan. Our own numbers may stand in the notes; a price, a crowd move or where
# the crowd sat may not. Dec 12: this comment quoted those real prices, and an EVENT chair read it before its reveal
# while planning a fix. Code and tests carry invented markets only, never a real market's price.
NOTE_CENTS = re.compile(r"(?<![\w.$€£])\d{1,2}(?:\.\d+)?\s?(?:c|¢)(?!\w)")
NOTE_MOVE = re.compile(r"\b(?:Yes|No)\b[^.;\n]{0,40}?(?:[+-]\d+(?:\.\d+)?\s*points?\b|"
                       r"\d+(?:\.\d+)?%\s*(?:→|->|to)\s*\d+(?:\.\d+)?%)")
NOTE_CROWD = re.compile(r"\b(?:crowd|the market|price[sd]?|odds)\b[^.;\n]{0,50}?\d+(?:\.\d+)?\s*(?:%|¢|points?\b)"
                        r"|\d+(?:\.\d+)?\s*(?:%|¢|points?\b)[^.;\n]{0,50}?\b(?:the crowd|the market)\b", re.I)
NOTE_SIDE = re.compile(r"\b(?:above|below|over|under)\s+the\s+(?:crowd|market)\b|\bthe crowd (?:had|made|put)\b", re.I)
# Dec 12: a lesson said a linked rung "ran up in a week": a crowd move with no number, which none of the above caught.
# The side words (Yes, No) match only capitalised, so "a no-news jump" is not a side.
NOTE_DRIFT = re.compile(r"(?:\b(?i:crowd|rung|the market|odds)\b|\b(?:Yes|No)\b)[^.;\n]{0,30}?"
                        r"\b(?i:ran up|ran down|jumped|spiked|surged|rallied|soared|climbed|fell|dropped|sank|slid|"
                        r"crashed|collapsed|tumbled|slumped)\b")


def priced_lines(text: str) -> list[int]:
    """The line numbers of a notes file that look priced: a price in cents, a side's move in points or from one % to
    another, a number beside the crowd or the market, where the crowd sat against us, or which way the crowd moved.
    Line numbers only: the caller may be blind."""
    return [i for i, line in enumerate(text.splitlines(), 1)
            if any(p.search(line) for p in (NOTE_CENTS, NOTE_MOVE, NOTE_CROWD, NOTE_SIDE, NOTE_DRIFT))]


def priced_notes(folder: Path) -> list[tuple[str, list[int]]]:
    """(file name, priced line numbers) for every notes/*.md that has any."""
    out = []
    for p in sorted(Path(folder).glob("*.md")):
        lines = priced_lines(p.read_text())
        if lines:
            out.append((p.name, lines))
    return out


# Dec 11: a phase 2 ask carried a seat's blind reason that began "Changed from 7:" (its earlier number, written without
# a % sign) and three seats flagged a LEAK. The reasons reach the seats with every forecaster's number out; a fact's
# own number (cases, km, units, dates) stays.
_UNITS = r"(?!\s*(?:km|kms|miles?|cases?|days?|weeks?|months?|years?|units?|sq|[MBK]\b|million|billion|deaths?|dead|" \
         r"people|troops|seats?|votes?|counties|states|hours?|minutes?|points? of|percentile))"
_POINTS = r"pp\b|ppts?\b|pts?\b|points?\b(?!\s+of\b)"
OWN_NUMBER = [
    # Dec 13: "plus ~0.5pt for a definitive credible-media consensus" (a seat's own add, in points) survived both
    # patterns below and the Beat reporter flagged a LEAK. A number in points (pt, pts, ppt, points) is a forecaster's
    # arithmetic; "points of" (as in "3.5 points of GDP") and a "10-point lead" stay.
    (re.compile(r"~?\d+(?:\.\d+)?\s*%?\s*[-–]\s*~?\d+(?:\.\d+)?\s*(?:%|percent\b|pct\b|" + _POINTS + ")", re.I), "[n]"),
    (re.compile(r"~?\d+(?:\.\d+)?\s*(?:%|percent\b|per\s?cent\b|pct\b|" + _POINTS + ")", re.I), "[n]"),
    (re.compile(r"(?i)\b((?:changed|unchanged|moved|raised|lifted|cut|lowered|trimmed|nudged|revised|went|up|down|"
                r"stay|stays|stayed|hold|holds|held|keep|kept|sit|sits)\s+(?:from\s+|to\s+|at\s+)?)~?"
                r"\d{1,2}(?:\.\d+)?(?![\d,.%])" + _UNITS), r"\1[n]"),
    (re.compile(r"(\[n\]\s*(?:->|→|to)\s*)~?\d{1,2}(?:\.\d+)?(?![\d,.%])" + _UNITS), r"\1[n]"),
    # Dec 12: "Changed (was 5)" kept three seats' earlier numbers in a Cuba ask (no % sign, and "was" is no verb of
    # change above); four seats flagged a LEAK. A number in parentheses after was/from/earlier is a forecaster's.
    (re.compile(r"(?i)(\(\s*(?:was|were|from|previously|earlier|before|blind|round\s*1)\s*:?\s*~?)\d{1,2}(?:\.\d+)?"
                r"(?![\d,.%])(?=\s*[),;])"), r"\1[n]"),
    (re.compile(r"(?<![\d.])0\.\d+\b"), "[n]"),
    (re.compile(r"\b1\s+in\s+\d+\b"), "[n]"),
]


def strip_own_numbers(text: str) -> str:
    """A seat's reason with every number of its own forecast taken out ("[n]")."""
    for pattern, repl in OWN_NUMBER:
        text = pattern.sub(repl, text)
    return text


def ask_hits(text: str) -> list[tuple[int, list[str]]]:
    """(line number, hit kinds) for every line of a phase 2 ask that may carry a price, a crowd's number or a
    forecaster's number: the cards' own check, the notes' price patterns, and a seat number left in a reason."""
    out = []
    in_reasons = False
    for i, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            in_reasons = "blind reasons" in line.lower()
        kinds = list(check(line))
        kinds += [k for k, p in (("cents", NOTE_CENTS), ("move", NOTE_MOVE), ("crowd-number", NOTE_CROWD),
                                 ("crowd-side", NOTE_SIDE)) if p.search(line)]
        if in_reasons and strip_own_numbers(line) != line:
            kinds.append("seat-number")
        if "<!--" in line:
            kinds.append("unfilled")
        if kinds:
            out.append((i, sorted(set(kinds))))
    return out
