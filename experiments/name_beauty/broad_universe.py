"""Round 2 universe: every S&P 500 member at each month-end since Dec 2021, with the name it had then and its sector.

Old tickers are mapped to the ticker whose Yahoo history now carries their prices (FB -> META, ANTM -> ELV, ...),
but keep their own name at the time (Anthem, FleetCor, NortonLifeLock, ...). Names are cleaned by a fixed rule
(drop Inc/Corp/Company/Holdings/Group..., "Lilly (Eli)" -> "Eli Lilly") and said as words: acronyms as letters,
camelCase split, & as "and". A handful of brand names whose spelling misleads a reader get a respelling.
"""
import json, re, unicodedata
from pathlib import Path
import pandas as pd

H = Path(__file__).parent; D = H / "data"; B = D / "broad"
PRICE_TICKER = {"FB": "META", "ANTM": "ELV", "ABC": "COR", "BLL": "BALL", "FI": "FISV", "FLT": "CPAY", "MMC": "MRSH",
                "NLOK": "GEN", "PEAK": "DOC", "PKI": "RVTY", "RE": "EG", "WLTW": "WTW", "BK": "BNY", "VIAC": "SKYD",
                "PARA": "SKYD", "PSKY": "SKYD", "SQ": "XYZ"}
OLD_NAME = {"FB": "Meta Platforms", "ANTM": "Anthem", "ABC": "AmerisourceBergen", "BLL": "Ball", "FI": "Fiserv",
            "FLT": "FleetCor", "MMC": "Marsh McLennan", "NLOK": "NortonLifeLock", "PEAK": "Healthpeak",
            "PKI": "PerkinElmer", "RE": "Everest Re", "WLTW": "Willis Towers Watson", "BK": "BNY Mellon",
            "VIAC": "ViacomCBS", "PARA": "Paramount Global", "PSKY": "Paramount Skydance", "SQ": "Block"}
# renamed without a ticker change: (ticker, name until this date)
DATED = {"GE": ("2024-04-01", "General Electric"), "RTX": ("2023-07-16", "Raytheon Technologies"),
         "SLB": ("2022-10-23", "Schlumberger"), "META": ("2021-10-27", "Facebook")}
SAY = {"Nvidia": "en vidia", "SpaceX": "space ex", "Airbnb": "air bee en bee", "AbbVie": "ab vee",
       "Palantir": "pal an teer"}
SECTOR_FIX = {"ANSS": "Information Technology", "INFO": "Industrials"}
YAHOO_TO_GICS = {"Technology": "Information Technology", "Financial Services": "Financials",
                 "Healthcare": "Health Care", "Consumer Cyclical": "Consumer Discretionary",
                 "Consumer Defensive": "Consumer Staples", "Basic Materials": "Materials"}
TRAIL = {"inc", "incorporated", "corp", "corporation", "co", "company", "companies", "ltd", "limited", "plc", "nv",
         "sa", "ag", "llc", "lp", "holdings", "holding", "group"}
LETTER = dict(a="ay", b="bee", c="see", d="dee", e="ee", f="ef", g="jee", h="aitch", i="eye", j="jay", k="kay",
              l="el", m="em", n="en", o="oh", p="pee", q="cue", r="ar", s="ess", t="tee", u="you", v="vee",
              w="double you", x="ex", y="why", z="zee")
DIGIT = dict(zip("0123456789", "zero one two three four five six seven eight nine".split()))


def clean(name):
    n = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    n = re.sub(r"\s*\((class [abc]|the)\)", "", n, flags=re.I).strip()
    m = re.fullmatch(r"(.+?)\s*\(([^)]+)\)", n)                 # "Lilly (Eli)" -> "Eli Lilly"
    if m:
        n = f"{m.group(2)} {m.group(1)}"
    n = re.sub(r",|\.(?=\s|$)", " ", n)                          # commas, trailing periods ("Inc.")
    n = re.sub(r"\s+&\s+co\s*$", "", n, flags=re.I)
    toks = n.split()
    if toks and toks[0].lower() == "the":
        toks = toks[1:]
    while len(toks) > 1 and toks[-1].lower().strip(".") in TRAIL:
        toks = toks[:-1]
    return " ".join(toks)


def said(name):
    n = SAY.get(name, name)
    n = n.replace("&", " and ").replace("'", "").replace("-", " ").replace(".", "")
    out = []
    for tok in n.split():
        if any(c.isdigit() for c in tok):
            out += [DIGIT[c] if c.isdigit() else LETTER[c.lower()] for c in tok]; continue
        if tok.isupper() and len(tok) <= 4:
            out += LETTER_SEQ(tok); continue
        parts = re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+", tok)   # camelCase / JPMorgan
        for p in parts:
            out += LETTER_SEQ(p) if (p.isupper() and len(p) <= 3 and len(parts) > 1) else [p.lower()]
    return " ".join(out)


def LETTER_SEQ(tok):
    return " ".join(LETTER[c.lower()] for c in tok).split()


def build():
    h = pd.read_csv(D / "sp500_history.csv", parse_dates=["date"]).sort_values("date")
    cur = pd.read_csv(D / "sp500_current.csv"); cur["Symbol"] = cur.Symbol.str.replace(".", "-")
    yn = pd.read_csv(B / "names_yahoo.csv").set_index("ticker")
    px = pd.read_csv(D / "adjclose.csv", index_col=0, parse_dates=True)
    me = pd.date_range("2021-12-31", "2026-11-30", freq="ME")
    rows = []
    for d in me:
        tick = list(cur.Symbol) if d > pd.Timestamp("2026-08-31") else \
            [t.replace(".", "-") for t in h[h.date <= d].iloc[-1].tickers.split(",")]
        for t in sorted(set(tick)):
            p = PRICE_TICKER.get(t, t)
            if p not in px.columns:
                continue
            if t in OLD_NAME:
                raw = OLD_NAME[t]
            elif t in set(cur.Symbol):
                raw = cur.set_index("Symbol").loc[t, "Security"]
            elif t in yn.index and isinstance(yn.loc[t, "name"], str):
                raw = yn.loc[t, "name"]
            else:
                continue
            if t in DATED and d <= pd.Timestamp(DATED[t][0]):
                raw = DATED[t][1]
            sec = cur.set_index("Symbol").Security.get(p)
            sector = cur.set_index("Symbol")["GICS Sector"].get(p)
            if not isinstance(sector, str) and p in yn.index:
                sector = YAHOO_TO_GICS.get(yn.loc[p, "sector"], yn.loc[p, "sector"])
            sector = SECTOR_FIX.get(p, sector)
            rows.append(dict(month=d, member=t, price_ticker=p, raw_name=raw, name=clean(raw), sector=sector))
    u = pd.DataFrame(rows)
    u["said"] = u["name"].map(said)
    u.to_csv(B / "universe.csv", index=False)
    return u


if __name__ == "__main__":
    u = build()
    print(len(u), "member-months;", u.price_ticker.nunique(), "companies;", u.groupby("month").size().describe()[["min", "mean", "max"]].round(0).to_dict())
    print("no sector:", sorted(u[u.sector.isna()].price_ticker.unique()))
    n = u.drop_duplicates(["price_ticker", "name"]).sort_values("name")
    print(n.sample(40, random_state=1)[["member", "raw_name", "name", "said", "sector"]].to_string(index=False))
