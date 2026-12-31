"""The scan: pick the council's markets with prices in hand, seal the prices, hand the council blind sheets.

Design section 7. The scanner reads Gamma's market list (prices included) and runs João's funnel (2026-12-07): kept
topics, the big markets, the favourite priced 75-95c, due within a month, a book we can trade. It puts the held
markets due for review and the survivors on the agenda, the soonest due first, seals every price, and writes the
blind sheets: question, rules, resolution source, dates and the event's other outcomes. A blind sheet is built from
a whitelist of fields, so a new price field in the API cannot leak by default.
"""
from __future__ import annotations

import json
import math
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
    """A weather market (João, 2026-12-06: "from now on dont trade weather markets"): never on an agenda, forecast or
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
        "volume24h": _num(m.get("volume24hr")), "volume7d": _num(m.get("volume1wk")),
        "liquidity": _num(m.get("liquidity")),
        "move1d": _num(m.get("oneDayPriceChange")), "move1w": _num(m.get("oneWeekPriceChange")),
    }


# The funnel's stages, in João's order (2026-12-07: "first non-AI bot, like just a scrapper, like gets the current
# markets ... We remove all markets that are strange things ... filter for the ones that have probability, like the
# odds between 75 and 95 cents ... time remaining"): `screen` says where a market stops, `poly scan` prints how many
# each stage keeps. The volume cut runs first at Gamma (`fetch_markets`); the price is sealed like every other.
FUNNEL = ("open yes/no markets with an order book",
          "kept topics (politics, geopolitics, tech, culture, science, company events)",
          f"${C.FUNNEL_VOL7:,.0f}+ traded in 7 days",
          f"the favourite priced {C.SIDE_PRICE_BAND[0] * 100:.0f}-{C.SIDE_PRICE_BAND[1] * 100:.0f}c",
          f"due in {C.DAYS_BAND[0]:g}-{C.DAYS_BAND[1]:g} days",
          f"a book {C.MAX_SPREAD_MAKE * 100:.0f} points wide or less, and written rules")


def screen(m: dict, now: float | None = None) -> tuple[int, str]:
    """The funnel (design section 7, the rules a script can check; the Rules lawyer checks the wording): the stage
    where the market stops and why, or (len(FUNNEL), "") when it passes every stage."""
    now = now or time.time()
    if not m.get("active") or m.get("closed") or m.get("archived"):
        return 0, "not open"
    if m.get("enableOrderBook") is False or m.get("acceptingOrders") is False:
        return 0, "no order book"
    if len(_json_list(m.get("outcomes"))) != 2 or len(tokens(m)) != 2:
        return 0, "not binary"
    ln = lane(m)
    if ln == "weather":
        return 1, WEATHER_WHY
    if ln not in C.LANES:
        return 1, f"lane {ln}"
    q = str(m.get("question") or "")
    if ln in C.FOLLOWS_A_MARKET and re.search(C.FINANCE_SKIP, q, re.I):
        return 1, f"{ln} that follows another market"
    if re.search(C.ODDS_SKIP, f"{q} {m.get('description') or ''}", re.I) or re.search(C.CAP_SKIP, q, re.I):
        return 1, "a market on another market's odds or price"
    if re.search(C.COUNTS_SKIP, q, re.I):
        return 1, "a count of posts or searches"
    ev = event_of(m)
    text = " ".join(str(x or "") for x in (q, m.get("description"), m.get("slug"), ev.get("title")))
    if re.search(C.RECUSE, text, re.I) or str(m.get("id")) in C.RECUSED_IDS:
        return 1, "recused (our maker)"
    if re.search(C.RECUSE_BENCH, text, re.I):
        return 1, "recused (our maker's models compete)"
    if (_num(m.get("volume1wk")) or 0.0) < C.FUNNEL_VOL7:
        return 2, f"under ${C.FUNNEL_VOL7:,.0f} traded in 7 days"
    qt = quote(m)
    lo, hi = C.SIDE_PRICE_BAND
    if qt["mid"] is None or not lo - 1e-9 <= max(qt["mid"], 1 - qt["mid"]) <= hi + 1e-9:
        return 3, f"favourite outside {lo * 100:.0f}-{hi * 100:.0f}c"
    when = due(m, now)
    if when is None:
        return 4, "no end date"
    if not C.DAYS_BAND[0] <= (when - now) / 86400 <= C.DAYS_BAND[1]:
        return 4, f"due outside {C.DAYS_BAND[0]:g}-{C.DAYS_BAND[1]:g} days"
    if qt["spread"] is None or qt["spread"] > C.MAX_SPREAD_MAKE + 1e-9:
        return 5, "spread too wide"
    if len((m.get("description") or "").strip()) < 40:
        return 5, "no written rules"
    return len(FUNNEL), ""


def eligible(m: dict, now: float | None = None) -> tuple[bool, str]:
    """Whether a market passes the whole funnel, and if not, why."""
    stage, why = screen(m, now)
    return stage == len(FUNNEL), why


def funnel_counts(markets: list[dict], now: float | None = None) -> list[int]:
    """How many of `markets` pass each stage of the funnel, stage by stage."""
    stops = [screen(m, now)[0] for m in markets]
    return [sum(1 for s in stops if s > k) for k in range(len(FUNNEL))]


# Dates a question names. A month is a whole word ("Dec", "December", "Sept."), so "decision" is not December.
_MONTH = (r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|"
          r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b\.?")
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
MONTH_DAY = re.compile(rf"\b{_MONTH}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(20\d\d)\b)?", re.I)
DAY_MONTH = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH}(?:,?\s+(20\d\d)\b)?", re.I)
IN_MONTH = re.compile(rf"\b(in|by|before|until|through|end of)\s+(?:the\s+end\s+of\s+)?{_MONTH}(?:,?\s+(20\d\d)\b)?",
                      re.I)
IN_YEAR = re.compile(r"\b(in|by|before|until|through|end of)\s+(?:the\s+end\s+of\s+)?(20\d\d)\b", re.I)


def named_dates(text: str, now: float) -> list[float]:
    """The dates a question names, each as the last second (UTC) of the day it names, or of the month or year when it
    names no day ("by December 31", "in January", "before 2027"; "before" ends with the month or year before). A day
    or month with no year takes the year that puts it nearest to `now`."""
    import calendar
    year = time.gmtime(now).tm_year

    def end_of(y: int, mo: int, d: int | None = None) -> float | None:
        if not (1 <= mo <= 12 and 1970 <= y <= 2200):
            return None
        last = calendar.monthrange(y, mo)[1]
        if d is not None and not 1 <= d <= last:
            return None
        return float(calendar.timegm((y, mo, d or last, 23, 59, 59)))

    def dated(mo: int, y: str | None, d: int | None = None) -> float | None:
        if y:
            return end_of(int(y), mo, d)
        options = [t for t in (end_of(yy, mo, d) for yy in (year - 1, year, year + 1)) if t is not None]
        return min(options, key=lambda t: abs(t - now)) if options else None

    def month(word: str) -> int:
        return _MONTHS.index(word[:3].lower()) + 1

    days = [dated(month(mt.group(1)), mt.group(3), int(mt.group(2))) for mt in MONTH_DAY.finditer(text)]
    days += [dated(month(mt.group(2)), mt.group(3), int(mt.group(1))) for mt in DAY_MONTH.finditer(text)]
    days = [t for t in days if t is not None]
    if days:
        return days
    months = []
    for mt in IN_MONTH.finditer(text):
        mo, y = month(mt.group(2)), mt.group(3)
        if mt.group(1).lower() == "before":       # before March: by the end of February
            mo, y = (mo - 1, y) if mo > 1 else (12, str(int(y) - 1) if y else None)
        months.append(dated(mo, y))
    months = [t for t in months if t is not None]
    if months:
        return months
    return [t for t in (end_of(int(mt.group(2)) - (mt.group(1).lower() == "before"), 12)
                        for mt in IN_YEAR.finditer(text)) if t is not None]


# A question date more than this many days past the scheduled end marks the end as a placeholder (`due`): a month,
# so a market whose end sits a few weeks before its question's date keeps its end, and a year-off one does not.
PLACEHOLDER_DAYS = 30


def due(m: dict, now: float | None = None) -> float | None:
    """When the market is due (João, 2026-12-07: "some markets don't really end that close to when the resolution will
    probably happen"): its scheduled end, or the latest date still ahead that its question names when that comes
    first ("Next Israeli government formed by December 31, 2026?" was scheduled to end 2027-07-01). None without an
    end date. A question date more than a month past the scheduled end decides instead: that end is a placeholder the
    venue extends, since a No cannot settle before the question's own deadline (Dec 8: "Will AOC announce a
    Presidential run before 2028?" was scheduled to end 2026-12-31 and reached the agenda as due in 23 days; its rules
    run to 2027-12-31). Within a month the scheduled end stands."""
    now = time.time() if now is None else now
    end = _time(m.get("endDate"))
    if end is None:
        return None
    ahead = [t for t in named_dates(str(m.get("question") or ""), now) if t > now]
    if not ahead:
        return end
    named = max(ahead)
    return named if named > end + PLACEHOLDER_DAYS * 86400 else min(end, named)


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
    now = time.time() if now is None else now
    end, when = _time(m.get("endDate")), due(m, now)
    if end:
        s["days_left"] = round((end - now) / 86400, 1)
    if end and when is not None and when < end - 86400:     # the question's own date comes first: the seats' clock
        s["due"], s["days_to_due"] = iso(when)[:10], round((when - now) / 86400, 1)
    if siblings:
        s["other_outcomes"] = sorted(siblings, key=natural)   # the API's order follows volume: never let it show
    s["tags"] = sorted({t.get("label") for t in (m.get("tags") or []) if isinstance(t, dict) and t.get("label")})
    return s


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


def soonest_key(m: dict, now: float | None = None) -> tuple:
    """The soonest due first (João, 2026-12-06: "when analyzing start from the closest to end markets"), the busiest
    (7-day volume) first among markets due the same day; a market with no end date last."""
    when = due(m, now)
    day = math.floor((when - (time.time() if now is None else now)) / 86400) if when is not None else float("inf")
    return (day, -(_num(m.get("volume1wk")) or 0.0), when if when is not None else float("inf"))


def pick(markets: list[dict], n: int = C.AGENDA_N, per_event: int = 2, now: float | None = None,
         keep: tuple = (), skip: tuple = (), recused: tuple = (), settled: tuple = ()) -> tuple[list[dict], dict]:
    """The agenda: the held markets due for review (`keep`) first, then the markets through the funnel (`screen`),
    the soonest due first and the busiest first within a day, at most `per_event` of one event, until `n`. A market a
    council forecast in the last few days that has barely moved since (`settled`) waits behind the fresh ones, so a
    funnel longer than the agenda is read whole over two days instead of its front twice. Markets in `skip` (held,
    not due) never join, nor does a weather market (a held one rides to its settlement), nor a market of an event in
    `recused` (its outcomes name our maker: `maker_events`). The agenda is returned soonest due first, so the first
    researchers and seat batches take the markets that end first. Returns (agenda, counts by reason)."""
    now = time.time() if now is None else now
    counts: dict = {}
    ok = []
    keep, skip, settled = (tuple(str(k) for k in x) for x in (keep, skip, settled))
    recused = tuple(str(e) for e in recused) + tuple(maker_events(markets))
    for m in markets:
        i = str(m.get("id"))
        good, why = eligible(m, now)
        if why == WEATHER_WHY or (i in keep + skip and weather(m)):
            good, why = False, WEATHER_WHY
        elif good and str(event_of(m).get("id")) in recused and i not in keep:
            good, why = False, "recused (our maker)"
        elif i in skip:
            good, why = False, "held, not due for review"
        elif i in keep and m.get("active") and not m.get("closed"):
            good, why = True, "held"
        counts[why or "eligible"] = counts.get(why or "eligible", 0) + 1
        if good:
            ok.append(m)
    agenda = [m for m in ok if str(m.get("id")) in keep]
    per_ev: dict = {}
    for m in agenda:
        m["_via"] = "held"
        key = event_of(m).get("id") or m.get("id")
        per_ev[key] = per_ev.get(key, 0) + 1
    fresh = sorted((m for m in ok if str(m.get("id")) not in keep),
                   key=lambda m: (str(m.get("id")) in settled, soonest_key(m, now)))
    for m in fresh:
        if len(agenda) >= n:
            break
        key = event_of(m).get("id") or m.get("id")
        if per_ev.get(key, 0) >= per_event:
            counts["a third market of one event"] = counts.get("a third market of one event", 0) + 1
            continue
        per_ev[key] = per_ev.get(key, 0) + 1
        m["_via"] = "settled" if str(m.get("id")) in settled else "funnel"
        agenda.append(m)
    left = len(fresh) - sum(1 for m in agenda if m.get("_via") != "held") - counts.get("a third market of one event", 0)
    if left > 0:
        counts["past the agenda's size"] = left
    return sorted(agenda, key=lambda m: soonest_key(m, now)), counts


def line_core(line: str) -> str:
    """A model's line without its markdown: bold, italics and code ticks anywhere, a list, quote or number marker
    in front. `**PICK 123**: why` and `1. ESTIMATE 123: 40%.` read like the plain lines they mean."""
    s = re.sub(r"[*_`]+", "", line)
    return re.sub(r"^\s*(?:(?:[-+>\u2022]|\d+[.)])\s*)+", "", s).strip()


def snapshot(markets: list[dict], agenda: list[dict], session: str, now: float | None = None) -> dict:
    """Everything sealed: every eligible market's numbers (the baseline scores them all) and the agenda."""
    out = {"session": session, "taken": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "agenda": [str(m.get("id")) for m in agenda], "markets": {}}
    on_agenda = set(out["agenda"])
    for m in markets:
        ev, when = event_of(m), due(m, now)
        out["markets"][str(m.get("id"))] = {
            "id": str(m.get("id")), "slug": m.get("slug"), "question": m.get("question"), "lane": lane(m),
            "event": str(ev.get("id") or ""), "end": m.get("endDate"), "due": iso(when) if when else None,
            "tokens": tokens(m),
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
                  f" · resolves {str(s.get('endDate', '?'))[:10]} ({s.get('days_left', '?')} days)"
                  + (f" · the question's own date: {s['due']} ({s['days_to_due']} days)" if s.get("due") else ""),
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


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _pages(params: dict, floor: float, pages: int, workers: int = 8) -> tuple[list, bool]:
    """Gamma's list, read `workers` pages at a time (Dec 31: one page after another took 8 seconds for 700 markets;
    in parallel about 1). Reading stops at the first page that ends under the volume floor or comes back short.
    Returns the markets and whether the list was read to its end (False: Gamma's offset cap came first)."""
    from concurrent.futures import ThreadPoolExecutor
    out: list = []
    with ThreadPoolExecutor(workers) as pool:
        for first in range(0, pages, workers):
            offsets = [100 * i for i in range(first, min(pages, first + workers))]
            got = list(pool.map(lambda o: _safe_get(f"{C.GAMMA}/markets", {**params, "offset": o}), offsets))
            for batch in got:
                if batch is None:
                    if out:
                        return out, False
                    raise RuntimeError("Gamma did not answer the first page")
                out += batch
                if len(batch) < 100 or (_num(batch[-1].get("volume1wk")) or 0.0) < floor:
                    return out, True
    return out, False


def _safe_get(url: str, params):
    try:
        return _get(url, params)
    except Exception:  # noqa: BLE001  (a page that fails ends the read; the caller says what it has)
        return None


def fetch_markets(now: float | None = None, floor: float = C.FUNNEL_VOL7, pages: int = 20) -> list[dict]:
    """Every open market ending a day out or later that traded at least `floor` dollars in the last 7 days, the
    busiest first, tags included: the funnel's volume cut, done by Gamma (it sorts by 7-day volume and serves 100 a
    page). Gamma refuses offsets past ~2,000: if the floor is not reached by then, the markets ending within the day
    band are read again on their own, so none due within a month is missed."""
    now = now or time.time()
    base = {"limit": 100, "active": "true", "closed": "false", "order": "volume1wk", "ascending": "false",
            "include_tag": "true", "end_date_min": iso(now + C.DAYS_BAND[0] * 86400)}
    out, whole = _pages(base, floor, pages)
    if not whole:
        have = {str(m.get("id")) for m in out}
        more, _ = _pages({**base, "end_date_max": iso(now + C.DAYS_BAND[1] * 86400)}, floor, pages)
        out += [m for m in more if str(m.get("id")) not in have]
    seen, unique = set(), []
    for m in out:                 # parallel pages can overlap when the order shifts between reads
        if str(m.get("id")) not in seen:
            seen.add(str(m.get("id")))
            unique.append(m)
    return unique


def fetch_many(fn, items: list, workers: int = 8) -> dict:
    """fn(item) for every item, `workers` at a time: {item: result}. The scan's per-market reads (clarifications,
    each event's outcomes) took a request each, one after another."""
    from concurrent.futures import ThreadPoolExecutor
    items = list(dict.fromkeys(items))
    with ThreadPoolExecutor(workers) as pool:
        return dict(zip(items, pool.map(fn, items)))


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
