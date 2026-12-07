"""The scan: pick the council's markets with prices in hand, seal the prices, hand the council blind sheets.

Design section 7. The scanner reads Gamma's market list (prices included), keeps the markets that pass the
selection rules, ranks them by how far they moved without telling anyone why, seals every price, and writes the
blind sheets: question, rules, resolution source, dates and the event's other outcomes. A blind sheet is built
from a whitelist of fields, so a new price field in the API cannot leak by default.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone

from . import config as C

# Gamma fields a blind sheet may carry. Everything else (prices, volume, liquidity, spreads, price changes,
# rewards, "competitive", resolution status) stays sealed.
BLIND_FIELDS = ("id", "slug", "question", "description", "resolutionSource", "startDate", "endDate", "createdAt",
                "negRisk", "fallbackResolutionType")

# The lane comes from Polymarket's own fee category (feeType), which also sets the fee; esports sit inside the
# sports category and are found by their tags. Fee-free markets (geopolitics has no fee category, nor do a few
# zero-fee data markets) are read from their tags, first match wins. A weather market (`weather`) is the weather lane
# whatever its category, and never traded; the rest of Polymarket's weather category (disease counts) is science.
ESPORTS = (r"esport|counter-strike|\bcs2\b|\bcsgo\b|cs-go|league-of-legends|\blol\b|dota|valorant|\blck\b|"
           r"\blec\b|\blpl\b|\bhltv\b|\bblast\b|\biem\b|\bpgl\b")
FEE_LANES = (("crypto", "crypto"), ("sports", "sports"), ("weather", "science"), ("mentions", "mentions"),
             ("economics", "finance"), ("finance", "finance"), ("culture", "culture"), ("tech", "tech"),
             ("politics", "politics"), ("general", "other"))
TAG_LANES = (
    ("geopolitics", r"geopolitic|ukraine|russia|israel|gaza|\biran\b|china|taiwan|middle-east|\bwar\b|ceasefire|"
                    r"\bnato\b|venezuela|north-korea|syria|military"),
    ("crypto", r"crypto|bitcoin|ethereum|\bbtc\b|\beth\b|solana|\bxrp\b|memecoin|airdrop"),
    ("sports", r"sport|\bnba\b|\bnfl\b|\bnhl\b|\bmlb\b|soccer|football|tennis|\bufc\b|golf|\bf1\b|formula-1|"
               r"cricket|boxing|olympic|world-cup|fifa|uefa|premier-league|champions-league|super-bowl|\bmma\b"),
    ("finance", r"econom|\bfed\b|inflation|\bcpi\b|interest-rate|stocks?|finance|business|earnings|\bipo\b|"
                r"\bgdp\b|recession|tariff"),
    ("politics", r"politic|election|congress|senate|trump|president|parliament|government|supreme-court|\bus-"),
    ("science", r"weather|pandemic|epidemic|measles|disease|outbreak|vaccin|virus|h5n1|covid|mpox|ebola"),
    ("mentions", r"mention"),
    ("tech", r"\btech|\bai\b|artificial-intelligence|openai|science|\bspace\b|spacex|apple|google|nvidia|\bmeta\b"),
    ("culture", r"culture|music|movie|film|oscar|grammy|award|\btv\b|television|celebrit|box-office|spotify|youtube|"
                r"tiktok|billboard|entertainment"),
)


def _json_list(value) -> list:
    if isinstance(value, list):
        return value
    if isinstance(value, str) and value.strip().startswith("["):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return []
    return []


def _num(value):
    try:
        return None if value is None or value == "" else float(value)
    except (TypeError, ValueError):
        return None


def _time(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def tags(m: dict) -> list[str]:
    out = []
    for t in m.get("tags") or []:
        if isinstance(t, dict):
            out += [str(t.get("slug") or ""), str(t.get("label") or "")]
    for e in m.get("events") or []:
        for t in e.get("tags") or []:
            if isinstance(t, dict):
                out += [str(t.get("slug") or ""), str(t.get("label") or "")]
        if e.get("seriesSlug"):
            out.append(str(e["seriesSlug"]))
    return [t.lower().replace(" ", "-") for t in out if t]


def lane(m: dict) -> str:
    text = " ".join(tags(m))
    if re.search(ESPORTS, text):
        return "esports"
    fee_type = str(m.get("feeType") or "").lower()
    base = (next((name for prefix, name in FEE_LANES if fee_type.startswith(prefix)), None)
            or next((name for name, pattern in TAG_LANES if re.search(pattern, text)), "other"))
    return "weather" if base != "sports" and weather(m) else base     # the Miami Hurricanes stay a sports market


WEATHER_WHY = "weather (never traded)"


def weather_text(text) -> bool:
    """Words that make a market a weather market (config.WEATHER)."""
    return bool(re.search(C.WEATHER, str(text or ""), re.I))


def weather(m: dict) -> bool:
    """A weather market (João, 2026-12-06: "from now on dont trade weather markets"): never scouted, forecast or
    bought, and a held one rides to its settlement. Its question, outcome, event title, slug and specific tags, or a
    weather service as its resolution source, decide; failing those, Polymarket's weather fee category does (or, for
    a market with no fee category, its weather tag), unless the market is a disease count (config.HEALTH)."""
    tg = tags(m)
    words = " ".join([str(m.get(k) or "") for k in ("question", "groupItemTitle", "slug")]
                     + [str(event_of(m).get("title") or "")] + [t for t in tg if t not in C.WEATHER_GENERIC_TAGS])
    if weather_text(words) or re.search(C.WEATHER_SOURCES, str(m.get("resolutionSource") or ""), re.I):
        return True
    fee = str(m.get("feeType") or "").lower()
    if fee.startswith("weather") or (not fee and C.WEATHER_CATEGORY_TAGS & set(tg)):
        return not re.search(C.HEALTH, f"{words} {' '.join(tg)}", re.I)
    return False


def weather_row(row: dict) -> bool:
    """A sealed snapshot's row, a ticket or a position: its recorded `weather` flag when it has one, else its lane
    and its words (rows sealed before 2026-12-06 carry no flag)."""
    if "weather" in row:
        return bool(row["weather"])
    return row.get("lane") == "weather" or weather_text(f"{row.get('question') or ''} {row.get('slug') or ''}")


def event_of(m: dict) -> dict:
    ev = m.get("events") or []
    return ev[0] if ev and isinstance(ev[0], dict) else {}


def names_our_maker(outcomes) -> bool:
    """Whether a field of outcomes names our maker (Dec 6: "Will Google have the best AI model on December 15?" is one
    outcome of an event that lists Anthropic beside it, so Google's market is about our maker in substance)."""
    return any(re.search(C.RECUSE, str(o or ""), re.I) for o in outcomes or [])


def maker_events(markets: list[dict]) -> set:
    """The events whose outcomes name our maker: every market in them is recused, like one whose own text names it."""
    out = set()
    for m in markets:
        ev = event_of(m).get("id")
        if ev and names_our_maker([m.get("groupItemTitle"), m.get("question")]):
            out.add(str(ev))
    return out


def tokens(m: dict) -> list[str]:
    ids = _json_list(m.get("clobTokenIds")) or _json_list(m.get("positionIds"))
    return [str(t) for t in ids]


def quote(m: dict) -> dict:
    """The sealed numbers of one market: YES side."""
    prices = [_num(p) for p in _json_list(m.get("outcomePrices"))]
    bid, ask = _num(m.get("bestBid")), _num(m.get("bestAsk"))
    mid = (bid + ask) / 2 if bid is not None and ask is not None and ask > bid else (prices[0] if prices else None)
    fs = m.get("feeSchedule") or {}
    fees_on = bool(m.get("feesEnabled")) and fs.get("rate") is not None
    return {
        "mid": mid, "bid": bid, "ask": ask, "last": _num(m.get("lastTradePrice")),
        "spread": (ask - bid) if bid is not None and ask is not None else _num(m.get("spread")),
        "tick": _num(m.get("orderPriceMinTickSize")) or 0.01, "min_size": _num(m.get("orderMinSize")) or 5.0,
        "fee_rate": float(fs.get("rate") or 0.0) if fees_on else 0.0,
        "fee_exp": float(fs.get("exponent") or 1.0) if fees_on else 1.0,
        "volume24h": _num(m.get("volume24hr")), "liquidity": _num(m.get("liquidity")),
        "move1d": _num(m.get("oneDayPriceChange")), "move1w": _num(m.get("oneWeekPriceChange")),
    }


def eligible(m: dict, now: float | None = None) -> tuple[bool, str]:
    """Design section 7, the rules a script can check. The Rules lawyer checks the wording."""
    now = now or time.time()
    if not m.get("active") or m.get("closed") or m.get("archived"):
        return False, "not open"
    if m.get("enableOrderBook") is False or m.get("acceptingOrders") is False:
        return False, "no order book"
    if len(_json_list(m.get("outcomes"))) != 2 or len(tokens(m)) != 2:
        return False, "not binary"
    ln = lane(m)
    if ln == "weather":
        return False, WEATHER_WHY
    if ln not in C.LANES:
        return False, f"lane {ln}"
    if ln in C.FOLLOWS_A_MARKET and re.search(C.FINANCE_SKIP, str(m.get("question") or ""), re.I):
        return False, f"{ln} that follows another market"
    q = str(m.get("question") or "")
    if re.search(C.ODDS_SKIP, f"{q} {m.get('description') or ''}", re.I) or re.search(C.CAP_SKIP, q, re.I):
        return False, "a market on another market's odds or price"
    ev = event_of(m)
    text = " ".join(str(x or "") for x in (m.get("question"), m.get("description"), m.get("slug"), ev.get("title")))
    if re.search(C.RECUSE, text, re.I) or str(m.get("id")) in C.RECUSED_IDS:
        return False, "recused (our maker)"
    end = _time(m.get("endDate"))
    if end is None:
        return False, "no end date"
    days = (end - now) / 86400
    if not C.DAYS_BAND[0] <= days <= C.DAYS_BAND[1]:
        return False, f"outside {C.DAYS_BAND[0]:g}-{C.DAYS_BAND[1]:g} days"
    if len((m.get("description") or "").strip()) < 40:
        return False, "no written rules"
    q = quote(m)
    if q["mid"] is None or not C.PRICE_BAND[0] <= q["mid"] <= C.PRICE_BAND[1]:
        return False, "price outside 5-95"
    if q["spread"] is None or q["spread"] > C.MAX_SPREAD_MAKE + 1e-9:
        return False, "spread too wide"
    return True, ""


def natural(text) -> list:
    """Sort key: '↑7k' before '↑10k', 'Team 9' before 'Team 10', case ignored."""
    out = []
    for part in re.split(r"(\d+(?:\.\d+)?)", str(text or "").lower()):
        out.append((0, float(part), "") if part and part[0].isdigit() else (1, 0.0, part))
    return out


def sheet(m: dict, siblings: list[str] | None = None, now: float | None = None) -> dict:
    """The blind sheet: whitelisted fields, the lane, the days left and the event's other outcomes."""
    s = {k: m.get(k) for k in BLIND_FIELDS if m.get(k) not in (None, "")}
    ev = event_of(m)
    s["event"] = ev.get("title")
    s["outcomes"] = _json_list(m.get("outcomes"))
    s["lane"] = lane(m)
    end = _time(m.get("endDate"))
    if end:
        s["days_left"] = round((end - (now or time.time())) / 86400, 1)
    if siblings:
        s["other_outcomes"] = sorted(siblings, key=natural)   # the API's order follows volume: never let it show
    s["tags"] = sorted({t.get("label") for t in (m.get("tags") or []) if isinstance(t, dict) and t.get("label")})
    return s


def rank_key(m: dict) -> float:
    """Sealed: markets that moved most in a day first (the likeliest overreactions), then the busiest."""
    q = quote(m)
    return -(abs(q["move1d"] or 0.0) * 10 + abs(q["move1w"] or 0.0) * 3 + min((q["volume24h"] or 0.0) / 1e6, 1.0))


DEADLINE = re.compile(r"\b(?:by|before)\s+(?:the\s+)?(?:end\s+of\s+)?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|"
                      r"nov|dec|\d{1,2}(?:st|nd|rd|th)?\b|20\d\d|q[1-4]\b|this\b|next\b)", re.I)


def deadline_favourite(m: dict, now: float | None = None) -> bool:
    """A "will X happen by <date>" market whose favourite sits at 80-95% with 7-30 days left: where the crowd-rule
    backtest (experiments/nothing_ever_happens/) found the crowd's favourite underpriced. Sealed: it reads the price."""
    q, end = quote(m), _time(m.get("endDate"))
    if q["mid"] is None or end is None or not DEADLINE.search(str(m.get("question") or "")):
        return False
    days = (end - (now or time.time())) / 86400
    return 0.80 <= max(q["mid"], 1 - q["mid"]) <= 0.95 and 7 <= days <= 30


WAYS_IN = ("soonest", "busiest", "deadline favourite", "mover")   # the queues, in ways_in's order (`score` scores them)

# Capitalized words that are not what a bet rides on: question words, the calendar, titles and generic nouns.
NOT_NAMES = frozenset("""
will would who what which when where how why does did do has have had is are was be been can could should may might
the a an and or of in on at by to for from with without into over under than before after during between since until
yes no not any all each every other this that these those there their his her its our your more most less least
january february march april may june july august september october november december jan feb mar apr jun jul aug sep
sept oct nov dec monday tuesday wednesday thursday friday saturday sunday today tomorrow week month year day end
q1 q2 q3 q4 et est pt utc gmt am pm up down top first second third last next new old
president presidential prime minister ministers government governor senator senate house congress parliament party
election elections vote votes poll polls leader ceo chair chairman secretary state states united kingdom republic
national international federal world global north south east west central city county
cup league championship championships tournament open grand prix game games match matches map maps series season
final finals semifinal semifinals quarterfinal quarterfinals premier major masters playoff playoffs stage round
division conference team club
award awards best film movie album song chart number official release released announce announced
""".split())


def names(question: str) -> set[str]:
    """The proper names a question rides on (people, countries, teams, companies): its capitalized words of three
    letters or more, past the question and calendar words. A hint for linked bets (one piece of news moving several
    of them), not a parser: the chair decides `--group`."""
    out = set()
    for w in re.findall(r"[A-Za-z][\w&.'-]*", question or ""):
        w = re.sub(r"(?:'s|s')$", "", w).strip(".'-")
        if len(w) >= 3 and w[0].isupper() and w.lower() not in NOT_NAMES:
            out.add(w)
    return out


def soonest_key(m: dict) -> tuple:
    """The soonest-ending first (João, 2026-12-06: "when analyzing start from the closest to end markets"), the
    busiest first among markets that end at the same time; a market with no end date last."""
    end = _time(m.get("endDate"))
    return (end if end is not None else float("inf"), -(quote(m)["volume24h"] or 0.0))


def ways_in(ok: list[dict], now: float | None = None) -> list[list[dict]]:
    """The four queues the agenda draws from in turn (sealed: prices choose, the sheets never show them): the markets
    ending soonest (João, 2026-12-06), the busiest markets (cheap to trade), the deadline favourites, and the day's
    biggest movers (fresh news, often thin)."""
    busy = sorted(ok, key=lambda m: -(quote(m)["volume24h"] or 0.0))
    return [sorted(ok, key=soonest_key), busy, [m for m in busy if deadline_favourite(m, now)],
            sorted(ok, key=rank_key)]


def pick(markets: list[dict], n: int = C.AGENDA_N, per_event: int = 2, now: float | None = None,
         keep: tuple = (), first: tuple = (), skip: tuple = (), recused: tuple = ()) -> tuple[list[dict], dict]:
    """The agenda: held markets due for review first (`keep`), then the scouts' picks in their order (`first`), then
    the four ways in, taken in turn, until `n`. Markets in `skip` (held, not due) never join, nor does a weather
    market, held or not (a held one rides to its settlement), nor a market of an event in `recused` (its outcomes
    name our maker: `maker_events`). At most `per_event` markets of one event, and outside
    the scouts' picks no lane takes more than a quarter of the day. The agenda is returned soonest-ending first (João,
    2026-12-06: "when analyzing start from the closest to end markets"), so the first researchers and seat batches
    take the markets that end first. Returns (agenda, counts by reason)."""
    counts: dict = {}
    ok = []
    keep, skip = tuple(str(k) for k in keep), tuple(str(k) for k in skip)
    recused = tuple(str(e) for e in recused) + tuple(maker_events(markets))
    for m in markets:
        good, why = eligible(m, now)
        if why == WEATHER_WHY or (str(m.get("id")) in keep + skip and weather(m)):
            good, why = False, WEATHER_WHY
        elif good and str(event_of(m).get("id")) in recused and str(m.get("id")) not in keep:
            good, why = False, "recused (our maker)"
        elif str(m.get("id")) in skip:
            good, why = False, "held, not due for review"
        elif str(m.get("id")) in keep and m.get("active") and not m.get("closed"):
            good, why = True, "held"
        counts[why or "eligible"] = counts.get(why or "eligible", 0) + 1
        if good:
            ok.append(m)
    agenda = [m for m in ok if str(m.get("id")) in keep]
    taken = {str(m.get("id")) for m in agenda}
    per_ev: dict = {}
    per_lane: dict = {}
    for m in agenda:
        key = event_of(m).get("id") or m.get("id")
        per_ev[key] = per_ev.get(key, 0) + 1
    lane_cap = max(3, -(-n // 4))

    for m in agenda:
        m["_via"] = "held"

    def add(m: dict, lanes: bool = True, via: str = "") -> bool:
        i, ln = str(m.get("id")), lane(m)
        key = event_of(m).get("id") or i
        if i in taken or per_ev.get(key, 0) >= per_event or (lanes and per_lane.get(ln, 0) >= lane_cap):
            return False
        taken.add(i)
        per_ev[key] = per_ev.get(key, 0) + 1
        per_lane[ln] = per_lane.get(ln, 0) + 1
        m["_via"] = via
        agenda.append(m)
        return True

    fresh = [m for m in ok if str(m.get("id")) not in keep]
    by_id = {str(m.get("id")): m for m in fresh}
    for i in first:
        if len(agenda) >= n:
            break
        m = by_id.get(str(i))
        if m is not None and add(m, lanes=False, via="scout"):
            counts["scout pick"] = counts.get("scout pick", 0) + 1
    queues = [list(q) for q in ways_in(fresh, now)]
    while len(agenda) < n and any(queues):
        for q, via in zip(queues, WAYS_IN):
            while q:
                if add(q.pop(0), via=via):
                    break
            if len(agenda) >= n:
                break
    return sorted(agenda, key=soonest_key), counts


def scout_batches(markets: list[dict], k: int = C.SCOUTS) -> list[list[dict]]:
    """Deal the eligible markets into k batches of the same mix, the soonest-ending first, dealt in turn: every board
    runs from the markets that end first (João, 2026-12-06: "when analyzing start from the closest to end markets")."""
    ms = sorted(markets, key=soonest_key)
    return [b for b in (ms[i::k] for i in range(max(1, k))) if b]


def render_scout(batch: list[dict], k: int, of: int, session: str, picks: int = C.SCOUT_PICKS,
                 now: float | None = None) -> str:
    """One scout's sealed board: every market with its price, like a trader scrolling the site."""
    now = now or time.time()
    lines = [f"# Scout board {k} of {of} · session {session} · {len(batch)} markets", "",
             f"Pick the {picks} markets that most deserve the council's deep, blind look, best first, as "
             f"`PICK <id>: <one line why>` in picks-{k}.md next to this file. Brief: .claude/agents/poly-scout.md.",
             f"The markets run from the soonest-ending: start at the top. Only a side we would rate "
             f"{C.MIN_SIDE_PROB * 100:.0f}%+ can be bought, in a market ending within {C.DAYS_BAND[1]:g} days.", ""]
    for m in sorted(batch, key=soonest_key):
        q, end, ev = quote(m), _time(m.get("endDate")), event_of(m)
        days = f"{(end - now) / 86400:.0f}" if end else "?"
        rules = " ".join(str(m.get("description") or "").split())[:280]
        yes = f"{q['mid'] * 100:.1f}%" if q["mid"] is not None else "?"
        book = (f"bid {q['bid']:.3f} / ask {q['ask']:.3f}" if q["bid"] is not None and q["ask"] is not None
                else "book ?")
        lines.append(f"- {m.get('id')} [{lane(m)}] {m.get('question')} · {days} days · Yes {yes} ({book}) · 24h "
                     f"${q['volume24h'] or 0:,.0f} · moved {(q['move1d'] or 0) * 100:+.0f} points in a day, "
                     f"{(q['move1w'] or 0) * 100:+.0f} in a week · event: {ev.get('title') or '-'} · rules: {rules}")
    return "\n".join(lines) + "\n"


def line_core(line: str) -> str:
    """A model's line without its markdown: bold, italics and code ticks anywhere, a list, quote or number marker
    in front. `**PICK 123**: why` and `1. ESTIMATE 123: 40%.` read like the plain lines they mean."""
    s = re.sub(r"[*_`]+", "", line)
    return re.sub(r"^\s*(?:(?:[-+>\u2022]|\d+[.)])\s*)+", "", s).strip()


PICK = re.compile(r"^PICK\b\s*:?\s*(?:market|id)?\s*#?\s*(\d+)", re.I)


def scout_picks(folder) -> list[str]:
    """The scouts' picks, interleaved across their files (each scout's best first), ids only, no repeats."""
    from pathlib import Path
    lists = []
    for f in sorted(Path(folder).glob("picks-*.md")):
        ids = [mt.group(1) for mt in (PICK.match(line_core(x)) for x in f.read_text().splitlines()) if mt]
        lists.append(ids)
    out: list[str] = []
    for row in range(max((len(x) for x in lists), default=0)):
        for ids in lists:
            if row < len(ids) and ids[row] not in out:
                out.append(ids[row])
    return out


def snapshot(markets: list[dict], agenda: list[dict], session: str) -> dict:
    """Everything sealed: every eligible market's numbers (the baseline scores them all) and the agenda."""
    out = {"session": session, "taken": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "agenda": [str(m.get("id")) for m in agenda], "markets": {}}
    on_agenda = set(out["agenda"])
    for m in markets:
        ev = event_of(m)
        out["markets"][str(m.get("id"))] = {
            "id": str(m.get("id")), "slug": m.get("slug"), "question": m.get("question"), "lane": lane(m),
            "event": str(ev.get("id") or ""), "end": m.get("endDate"), "tokens": tokens(m),
            "condition_id": m.get("conditionId"), "via": m.get("_via") if str(m.get("id")) in on_agenda else None,
            "neg_risk": bool(m.get("negRisk")), "weather": weather(m), **quote(m)}
    return out


def siblings_of(markets: list[dict]) -> dict:
    """Event id -> the questions of its markets (for negRisk events: the field of outcomes)."""
    out: dict = {}
    for m in markets:
        ev = event_of(m).get("id")
        if ev:
            out.setdefault(ev, []).append(m.get("groupItemTitle") or m.get("question"))
    return out


def render(sheets: list[dict]) -> str:
    """The council's market sheets, as markdown. No numbers but dates."""
    lines = ["# Blind market sheets", "", "Questions, rules and dates only. Prices are sealed until the reveal.", ""]
    for i, s in enumerate(sheets, 1):
        lines += [f"## {i}. {s.get('question')}", "",
                  f"- id {s.get('id')} · lane {s.get('lane')} · created {str(s.get('createdAt') or '?')[:10]}"
                  f" · resolves {str(s.get('endDate', '?'))[:10]} ({s.get('days_left', '?')} days)",
                  f"- event: {s.get('event') or '-'}"]
        if s.get("other_outcomes"):
            lines.append(f"- the event's other outcomes: {', '.join(map(str, s['other_outcomes'][:30]))}")
        if s.get("resolutionSource"):
            lines.append(f"- resolution source: {s['resolutionSource']}")
        lines += ["", "Rules:", "", (s.get("description") or "").strip(), ""]
        if s.get("clarifications"):
            lines += ["Clarifications:", ""] + [f"- {c}" for c in s["clarifications"]] + [""]
    return "\n".join(lines)


# ---- network (read-only, public endpoints) ----

def _get(url: str, params: dict | list | None = None):
    import requests
    r = requests.get(url, params=params, timeout=C.TIMEOUT, headers={"User-Agent": "poly-council/0.1"})
    r.raise_for_status()
    return r.json()


def fetch_markets(pages: int = 30, now: float | None = None) -> list[dict]:
    """Open markets ending within the day band, busiest first, tags included. Gamma serves 100 a page."""
    now = now or time.time()
    lo = datetime.fromtimestamp(now + C.DAYS_BAND[0] * 86400, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    hi = datetime.fromtimestamp(now + C.DAYS_BAND[1] * 86400, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out: list = []
    for _ in range(pages):
        try:
            batch = _get(f"{C.GAMMA}/markets", {"limit": 100, "offset": len(out), "active": "true",
                                                "closed": "false", "order": "volume24hr", "ascending": "false",
                                                "include_tag": "true", "end_date_min": lo, "end_date_max": hi})
        except Exception:
            if out:          # Gamma refuses offsets past ~2,000: the busiest 2,000 are plenty
                break
            raise
        if not batch:
            break
        out += batch
    return out


def fetch_market(market_id: str) -> dict:
    """One market, open or closed, without its tags or event (the single-market endpoint carries neither)."""
    return _get(f"{C.GAMMA}/markets/{market_id}")


def fetch_markets_by_id(ids: list[str]) -> list[dict]:
    """The named markets that are still open, with their tags and event (an EVENT council's agenda). Gamma's list
    endpoint leaves closed markets out unless asked: a closed market has nothing left to decide."""
    if not ids:
        return []
    return _get(f"{C.GAMMA}/markets", [("id", str(i)) for i in ids] + [("include_tag", "true")]) or []


def fetch_event_outcomes(event_id: str) -> list[str]:
    """The open outcomes of one event (for a negRisk event: the field), as the daily scan's siblings_of lists them."""
    try:
        ev = _get(f"{C.GAMMA}/events/{event_id}")
    except Exception:
        return []
    return [m.get("groupItemTitle") or m.get("question") for m in ev.get("markets") or []
            if m.get("active") and not m.get("closed")]


def clarification_text(r) -> str:
    """One clarification as the sheet shows it: its date and its words. Gamma's rows carry the words in `content`
    next to chain bookkeeping (adapter address, tx hash, queue times) that only cluttered the seats' sheets (Dec 5:
    a whole row dict was printed)."""
    if not isinstance(r, dict):
        return str(r)
    text = r.get("content") or r.get("text") or r.get("clarification")
    if not text:
        return ""
    date = str(r.get("scheduledFor") or r.get("createdAt") or "")[:10]
    return f"{date}: {str(text).strip()}" if date else str(text).strip()


def fetch_clarifications(market_id: str) -> list[str]:
    try:
        rows = _get(f"{C.GAMMA}/market-clarifications", {"market_id": market_id})
    except Exception:
        return []
    return [t for t in (clarification_text(r) for r in rows or []) if t]


def fetch_book(token_id: str) -> dict:
    """The live CLOB book of one token: best bid/ask computed, not read from the list order."""
    b = _get(f"{C.CLOB}/book", {"token_id": token_id})
    bids = [float(x["price"]) for x in b.get("bids") or []]
    asks = [float(x["price"]) for x in b.get("asks") or []]
    return {"bid": max(bids) if bids else None, "ask": min(asks) if asks else None,
            "tick": _num(b.get("tick_size")), "min_size": _num(b.get("min_order_size")),
            "bids": b.get("bids") or [], "asks": b.get("asks") or []}


def outcome(m: dict) -> float | None:
    """The YES payout of a resolved market: 1, 0, or 0.5 for a coin-flip resolution; None while open."""
    if not m.get("closed"):
        return None
    prices = [_num(p) for p in _json_list(m.get("outcomePrices"))]
    if len(prices) != 2 or prices[0] is None:
        return None
    statuses = " ".join(str(s) for s in _json_list(m.get("umaResolutionStatuses")) or [])
    if prices[0] in (0.0, 1.0) or abs(prices[0] - 0.5) < 1e-9 or "resolved" in statuses:
        return prices[0]
    return None
