"""Label each market with an area (category), a type, and today's taker fee rate.

Area comes from the event's Gamma tags (and series), first match wins in the order below, with the question text as
a fallback. Type is the market's shape: one of several outcomes, a "by <date>" deadline, a match winner, or another
yes/no. The fee rate is today's schedule (docs.polymarket.com/trading/fees, checked 2026-12-04): a taker pays
rate * p * (1 - p) per share, makers pay nothing.
"""
from __future__ import annotations

import re

# Area rules: (name, tag/series regex, question regex). Tag text is the event's tag slugs and series slugs joined
# by spaces. Order matters: mention markets carry politics tags, esports carry sports tags, geopolitics carries
# politics tags.
AREAS = (
    ("Mentions", r"\bmention|tweets-markets|\btweets?\b|truth-social-posts",
     r"\bsay\b.*\b(during|at|in)\b|\bmention|\b# of tweets|\bhow many (tweets|posts)|\btweet .* times"),
    ("Esports", r"esport|\bcs2\b|counter-strike|\blol\b|league-of-legends|dota|valorant|overwatch|rocket-league|"
                r"call-of-duty|\bhltv\b|\blck\b|\blpl\b|\blec\b|starcraft",
     r"\b(lol|cs2|dota|valorant)\b|counter-strike|league of legends"),
    ("Sports", r"\bsports?\b|\bgames\b|soccer|football|\bnba\b|\bnfl\b|\bmlb\b|\bnhl\b|\bwnba\b|\bcbb\b|\bcfb\b|"
               r"ncaa|tennis|\batp\b|\bwta\b|\bufc\b|\bmma\b|boxing|golf|\bpga\b|cricket|\bipl\b|olympic|"
               r"formula1|\bf1\b|nascar|rugby|baseball|basketball|hockey|epl|premier-league|la-liga|serie-a|"
               r"bundesliga|ligue-1|champions-league|\bucl\b|\buel\b|europa-league|\bmls\b|fifa|uefa|world-cup|"
               r"super-bowl|march-madness|wimbledon|us-open|chess|cycling|tour-de-france|darts|\bcaf\b",
     r"\bvs\.? |\bwin the (super bowl|nba|stanley|world series|champions league|premier league)|\bfc\b|"
     r"\b(nba|nfl|mlb|nhl|ufc)\b"),
    ("Crypto", r"crypto|bitcoin|ethereum|solana|\bxrp\b|ripple|memecoin|\bbtc\b|\beth\b|dogecoin|airdrop|"
               r"stablecoin|\bdefi\b|\bnft|microstrategy|pump-fun|hyperliquid|coinbase|binance",
     r"\b(bitcoin|btc|ethereum|eth|solana|sol|xrp|doge|dogecoin)\b|crypto|\btoken\b|\bfdv\b|airdrop"),
    ("Weather", r"weather|temperature|hurricane|climate|\bsnow\b|rainfall|precipitation|earthquake",
     r"temperature|hurricane|\bsnow|rainfall|°|degrees|earthquake"),
    ("Geopolitics", r"geopolitic|middle-east|israel|\bgaza\b|hamas|hezbollah|\biran\b|ukraine|russia|"
                    r"taiwan|north-korea|\bsyria\b|yemen|houthi|venezuela|foreign-policy|world-affairs|\bwar\b|"
                    r"ceasefire|\bnato\b|military|missile",
     r"ceasefire|invade|invasion|\bstrike[s]? on\b|\bwar\b|missile|military|\bnato\b|troops|nuclear test"),
    ("Politics", r"politic|election|congress|senate|\bhouse\b|governor|mayor|parliament|prime-minister|"
                 r"president|\btrump|\bbiden|kamala|harris|vance|cabinet|supreme-court|\bscotus\b|courts|"
                 r"primar(y|ies)|\bgop\b|democrat|republican|\bpolls?\b|approval|impeach|executive-order|doge-cuts",
     r"election|elected|nominee|nomination|president|prime minister|senate|congress|governor|mayor|"
     r"\btrump\b|\bbiden\b|parliament|\bpoll\b|approval rating|impeach|cabinet|executive order"),
    ("Economy", r"econom|\bfed\b|fed-rates|interest-rate|inflation|\bcpi\b|\bgdp\b|recession|jobs|unemployment|"
                r"tariff|trade-war|finance|business|earnings|stocks?|\bipo\b|s-p-500|nasdaq|\bdow\b|treasur|"
                r"oil|gold|commodit|forex|\bbanks?\b|layoffs",
     r"\bfed\b|interest rate|\bbps\b|inflation|\bcpi\b|\bgdp\b|recession|unemployment|tariff|earnings|"
     r"\bipo\b|s&p|nasdaq|\bstock|\bshares\b|market cap|\boil\b|\bgold\b"),
    ("Tech & science", r"\btech\b|technology|\bai\b|artificial-intelligence|openai|chatgpt|anthropic|google|"
                       r"apple|nvidia|\bmeta\b|microsoft|tesla|spacex|\bspace\b|science|nasa|elon-musk|"
                       r"big-tech|\bx-com\b|starship|robot",
     r"openai|gpt|\bai\b|spacex|starship|launch|apple|google|nvidia|tesla|nasa|\bmodel\b"),
    ("Culture", r"pop-culture|culture|movies?|film|box-office|music|album|billboard|spotify|grammy|oscars?|"
                r"emmy|awards?|celebrit|\btv\b|television|netflix|youtube|tiktok|mrbeast|kardashian|"
                r"taylor-swift|entertainment|gaming|video-games|\bgta\b|eurovision|reality",
     r"box office|album|billboard|spotify|grammy|oscar|emmy|award|movie|film|netflix|youtube|tiktok|"
     r"song|\bshow\b|season|\bvideo\b"),
)

AREA_ORDER = [a[0] for a in AREAS] + ["Other"]

# Today's taker fee rate by area (docs.polymarket.com/trading/fees). Politics splits: elections 0.05, the rest 0.01.
FEE_BY_AREA = {"Sports": 0.05, "Esports": 0.05, "Crypto": 0.01, "Politics": 0.01, "Geopolitics": 0.0,
               "Economy": 0.01, "Tech & science": 0.05, "Culture": 0.01, "Weather": 0.01, "Mentions": 0.01,
               "Other": 0.05}
FEE_BY_TYPE = {"sports": 0.05, "crypto_btc_5m_15m": 0.05, "crypto": 0.01, "politics_elections": 0.05,
               "politics": 0.01, "economics": 0.01, "finance": 0.05, "tech": 0.05, "culture": 0.01,
               "weather": 0.01, "mentions": 0.01, "general": 0.05, "zero": 0.0, "geopolitics": 0.0}
ELECTION = re.compile(r"election|elected|\bwin the .*(primary|nomination|presidency|seat)|nominee|electoral|"
                      r"popular vote|\bmayor\b|governor|senate race|runoff", re.I)

DEADLINE = re.compile(
    r"\b(by|before|until|through|in)\s+(the end of\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|q[1-4]\b|"
    r"\d{4}|end of|the end|eoy|year-end|tomorrow|today|this (week|month|year))", re.I)


# Gamma's old free-text category (2020-2023 markets, which mostly carry only the "all" tag).
OLD_CATEGORY = (("sport", "Sports"), ("nba", "Sports"), ("nfl", "Sports"), ("crypto", "Crypto"), ("nft", "Crypto"),
                ("pop", "Culture"), ("culture", "Culture"), ("ukraine", "Geopolitics"), ("russia", "Geopolitics"),
                ("global politics", "Geopolitics"), ("world", "Geopolitics"), ("us-current", "Politics"),
                ("politic", "Politics"), ("election", "Politics"), ("business", "Economy"), ("econ", "Economy"),
                ("financ", "Economy"), ("science", "Tech & science"), ("tech", "Tech & science"),
                ("coronavirus", "Other"))

# Question words, for markets whose tags say nothing (checked in the same order as AREAS).
QUESTION = {
    "Mentions": r"\bsay\b.*\b(during|at|in|on)\b|\bmention|# of tweets|how many (tweets|posts)|tweet .* times",
    "Esports": r"\b(lol|cs2|csgo|dota|valorant)\b|counter-strike|league of legends|esports",
    "Sports": r"super bowl|world cup|\bncaa\b|\bnba\b|\bnfl\b|\bmlb\b|\bnhl\b|\bufc\b|tour de france|wimbledon|"
              r"grand slam|\bpsg\b|premier league|champions league|olympic|\bf1\b|formula 1|grand prix|touchdown|"
              r"playoffs|\bmvp\b|chess|\bfide\b|boxing|knockout|\bvs\.? |\bfc\b|stanley cup|world series|"
              r"ballon d'or|march madness|heisman|\bgolf\b|\bmasters\b|tennis|cricket",
    "Crypto": r"\b(bitcoin|btc|ethereum|eth|solana|sol|xrp|doge|dogecoin|pepe|bonk|shib)\b|crypto|\bcz\b|binance|"
              r"coinbase|\$[a-z]{2,6}\b|memecoin|\bsbf\b|\bftx\b|tether|usdt|usdc|stablecoin|airdrop|\bfdv\b|token",
    "Weather": r"temperature|hurricane|\bsnow|rainfall|°|degrees|earthquake|heat wave|tornado",
    "Geopolitics": r"israel|hamas|gaza|hezbollah|ukraine|russia|putin|zelensky|\biran\b|taiwan|north korea|"
                   r"kim jong|ceasefire|invade|invasion|\bnato\b|missile|troops|military|\bwar\b",
    "Politics": r"election|elected|nominee|nomination|president|prime minister|senate|congress|governor|mayor|"
                r"\btrump\b|\bbiden\b|harris|desantis|newsom|vance|parliament|\bpoll\b|approval rating|impeach|"
                r"cabinet|executive order|speaker|supreme court|indict|white house|debt ceiling|shutdown|primary",
    "Economy": r"\bfed\b|interest rate|\bbps\b|inflation|\bcpi\b|\bgdp\b|recession|unemployment|jobs report|"
               r"tariff|earnings|\bipo\b|s&p|nasdaq|dow jones|\bstock|\bshares\b|market cap|\boil\b|\bgold\b|"
               r"\bbank\b|default",
    "Tech & science": r"openai|chatgpt|\bgpt|\bai\b|spacex|starship|launch|apple|iphone|google|nvidia|tesla|nasa|"
                      r"twitter|threads|microsoft|elon musk|\bmusk\b|zuck|robot|\bmoon\b|mars",
    "Culture": r"box office|gross|opening weekend|album|billboard|spotify|grammy|oscar|emmy|award|movie|film|"
               r"netflix|youtube|tiktok|eurovision|taylor swift|kelce|kardashian|bachelor|celebrit|song|\bshow\b|"
               r"season|\bvideo\b|wedding|divorce|pregnan|dating|engaged|sex tape|restraining order",
}


def area(tag_text: str, question: str, category: str | None = None) -> str:
    """Tags first (first match in AREAS order), then Gamma's old category, then the question's words."""
    t = tag_text.lower() if isinstance(tag_text, str) else ""
    for name, tag_re, _ in AREAS:
        if re.search(tag_re, t):
            return name
    c = category.lower() if isinstance(category, str) else ""
    for key, name in OLD_CATEGORY:
        if key in c:
            return name
    q = question.lower() if isinstance(question, str) else ""
    for name, _, _ in AREAS:
        if re.search(QUESTION[name], q):
            return name
    return "Other"


LINES = re.compile(r"\bo/u\b|over/under|\bspread\b|\(-?\d+(\.5)?\)|[+-]\d+\.5\b|total (points|goals|runs|kills|maps)",
                   re.I)


def market_type(question: str, n_event_markets: int, neg_risk: bool, sports_type: str | None,
                outcomes: list | None) -> str:
    """One of: Multi-outcome, Deadline, Match winner, Spread & total, Other yes/no."""
    q = question if isinstance(question, str) else ""
    if neg_risk and n_event_markets >= 3:
        return "Multi-outcome"
    if DEADLINE.search(q):
        return "Deadline"
    st = sports_type.lower() if isinstance(sports_type, str) else ""
    outs = [str(o).lower() for o in (outcomes or [])]
    if "spread" in st or "total" in st or outs == ["over", "under"] or LINES.search(q):
        return "Spread & total"
    binary_words = outs in (["yes", "no"], ["no", "yes"], ["up", "down"], ["down", "up"])
    if st in ("moneyline", "child_moneyline", "first_half_moneyline") or (len(outs) == 2 and not binary_words) \
            or re.search(r"\bvs\.?\b|\bbeat\b", q, re.I):
        return "Match winner"
    return "Other yes/no"


def fee_rate(fee_type: str | None, area_name: str, question: str) -> float:
    """Today's taker fee rate. A market's own feeType wins; otherwise the area's rate."""
    ft = fee_type.lower() if isinstance(fee_type, str) else ""
    if ft:
        if ft.startswith("zero"):
            return 0.0
        for prefix, r in sorted(FEE_BY_TYPE.items(), key=lambda kv: -len(kv[0])):
            if ft.startswith(prefix):
                return r
    if area_name == "Politics" and isinstance(question, str) and ELECTION.search(question):
        return 0.05
    return FEE_BY_AREA.get(area_name, 0.05)
