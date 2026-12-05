"""What the model sees: the indicators of a country's state, where each comes from, and how it is scaled.

Every indicator has a model transform `tf` (the scale the model forecasts on: changes on this scale are
comparable across countries and decades) and, when it counts in the world score, goalposts `lo`/`hi`
(natural units scoring 0 and 100 on the score scale `stf`). `good` is +1 when higher is better, -1 when
lower is better, 0 for state inputs that are not "good" or "bad" in themselves (debt, fertility, mood).
Indicators with `target=False` (what the economy makes, money and markets) are inputs only: the model reads
them but never forecasts them.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class Ind:
    key: str
    label: str
    unit: str
    dim: str            # score dimension ('' = input only)
    src: tuple          # ordered sources; the first with data wins, later ones fill gaps
    tf: str             # model transform
    good: int = 0
    lo: float | None = None
    hi: float | None = None
    stf: str = "lin"    # score transform
    agg: str = "mean"   # region aggregation: mean of natural values (pop-weighted), gmean (logs), or model (tf scale)
    realtime: bool = False   # published with no lag (text/market indices): known for the forecast year itself
    block: str = ""          # "mood", "news", "sectors" or "markets": optional input blocks the backtest can switch off
    target: bool = True      # False: an input only (read by the model, never forecast or scored)
    floor: float = 1e-3      # log transforms clip here (a WUI quarter with no mention of "uncertain" is 0)
    fmt: str = "{:.1f}"
    blurb: str = ""


C = [
    # --- Economy -------------------------------------------------------------------------------------------
    Ind("gdp_pc", "Income per person", "$ (2021 PPP)", "Economy",
        ("wb:NY.GDP.PCAP.PP.KD", "splice:NY.GDP.PCAP.KD"), "log", +1, 700, 75000, "log", "gmean", fmt="{:,.0f}",
        blurb="GDP per person at purchasing-power parity, constant 2021 dollars"),
    Ind("poverty", "Extreme poverty", "% below $3/day", "Economy", ("pip:headcount",), "logit_pct", -1, 70, 0,
        fmt="{:.1f}", blurb="Share living on less than $3 a day (2021 PPP), survey years and interpolations only"),
    Ind("unemployment", "Unemployment", "% of labour force", "Economy", ("wb:SL.UEM.TOTL.ZS", "imf:LUR"),
        "logit_pct", -1, 25, 3, blurb="ILO modelled unemployment rate"),
    Ind("inflation", "Inflation", "% a year", "Economy", ("wb:FP.CPI.TOTL.ZG", "imf:PCPIPCH", "wb:NY.GDP.DEFL.KD.ZG"),
        "slog", -1, 40, 2, "infl", agg="model", blurb="Consumer prices; scored by distance from 2%"),
    Ind("gov_debt", "Government debt", "% of GDP", "", ("imf:GGXWDG_NGDP",), "log1p",
        blurb="General government gross debt"),
    Ind("current_account", "Current account", "% of GDP", "", ("imf:BCA_NGDPD",), "lin",
        blurb="Current account balance"),
    Ind("trade", "Trade openness", "% of GDP", "", ("wb:NE.TRD.GNFS.ZS",), "log", fmt="{:.0f}",
        blurb="Exports plus imports"),
    Ind("investment", "Investment", "% of GDP", "", ("wb:NE.GDI.TOTL.ZS",), "lin", blurb="Gross capital formation"),
    # --- Health --------------------------------------------------------------------------------------------
    Ind("life_exp", "Life expectancy", "years", "Health", ("wb:SP.DYN.LE00.IN",), "lin", +1, 40, 85),
    Ind("child_mort", "Child mortality", "deaths per 1,000 births", "Health", ("wb:SH.DYN.MORT",), "log", -1,
        250, 2, "log", blurb="Deaths before age 5"),
    Ind("undernourishment", "Hunger", "% undernourished", "Health",
        ("wb:SN.ITK.DEFC.ZS", "owid:prevalence-of-undernourishment"), "logit_pct", -1, 50, 2.5,
        blurb="Prevalence of undernourishment (FAO)"),
    # --- Knowledge -----------------------------------------------------------------------------------------
    Ind("schooling", "Years of schooling", "years (adults 25+)", "Knowledge", ("hdr:mys",), "lin", +1, 0, 15),
    Ind("internet", "Internet use", "% of people", "Knowledge", ("wb:IT.NET.USER.ZS",), "logit_pct", +1, 0, 100,
        fmt="{:.0f}"),
    Ind("electricity", "Electricity access", "% of people", "Knowledge", ("wb:EG.ELC.ACCS.ZS",), "logit_pct", +1,
        0, 100, fmt="{:.0f}"),
    Ind("science", "Science output", "articles per million people", "", ("wbpc:IP.JRN.ARTC.SC",), "log1p",
        fmt="{:.0f}", blurb="Scientific and technical journal articles"),
    # --- Happiness -----------------------------------------------------------------------------------------
    Ind("life_sat", "Life satisfaction", "0-10 ladder", "Happiness", ("owid:happiness-cantril-ladder",), "lin", +1,
        2.5, 8, fmt="{:.2f}", blurb="Gallup World Poll Cantril ladder (World Happiness Report)"),
    # --- Safety --------------------------------------------------------------------------------------------
    Ind("homicide", "Homicide", "per 100,000 people", "Safety", ("owid:homicide-rate-unodc", "wb:VC.IHR.PSRC.P5"),
        "log1p", -1, 50, 0, "log1p", blurb="Intentional homicides (UNODC)"),
    Ind("conflict_deaths", "War deaths", "per 100,000 people", "Safety", ("owid:death-rate-in-armed-conflicts",),
        "log1p", -1, 50, 0, "log1p", fmt="{:.2f}", blurb="Deaths in armed conflicts on the country's soil (UCDP)"),
    Ind("refugees", "Refugees fleeing", "per 1,000 people", "Safety", ("owidpc:refugee-population-by-country-or-territory-of-origin",),
        "log1p", -1, 200, 0, "log1p", blurb="Refugees originating from the country (UNHCR)"),
    # --- Freedom -------------------------------------------------------------------------------------------
    Ind("democracy", "Democracy", "0-1 index", "Freedom", ("owid:electoral-democracy-index",), "logit01", +1, 0, 1,
        fmt="{:.2f}", blurb="V-Dem electoral democracy index"),
    Ind("civil_liberties", "Civil liberties", "0-1 index", "Freedom", ("owid:human-rights-index-vdem",), "logit01",
        +1, 0, 1, fmt="{:.2f}", blurb="V-Dem civil liberties index"),
    # --- Governance ----------------------------------------------------------------------------------------
    Ind("rule_of_law", "Rule of law", "0-1 index", "Governance", ("owid:rule-of-law-index",), "logit01", +1, 0, 1,
        fmt="{:.2f}", blurb="V-Dem rule of law index"),
    Ind("corruption", "Corruption", "0-1 index", "Governance", ("owid:political-corruption-index",), "logit01", -1,
        1, 0, fmt="{:.2f}", blurb="V-Dem political corruption index"),
    # --- Equality ------------------------------------------------------------------------------------------
    Ind("gender_ineq", "Gender inequality", "0-1 index", "Equality", ("hdr:gii",), "logit01", -1, 0.8, 0,
        fmt="{:.2f}", blurb="UNDP gender inequality index"),
    Ind("female_lfp", "Women in work", "% of women 15+", "", ("wb:SL.TLF.CACT.FE.ZS",), "logit_pct", fmt="{:.0f}",
        blurb="Female labour force participation"),
    # --- Security and demography (inputs) ------------------------------------------------------------------
    Ind("military", "Military spending", "% of GDP", "", ("owid:military-spending-as-a-share-of-gdp-sipri", "wb:MS.MIL.XPND.GD.ZS"),
        "log1p", blurb="SIPRI"),
    Ind("fertility", "Fertility", "births per woman", "", ("wb:SP.DYN.TFRT.IN",), "log", fmt="{:.2f}"),
    Ind("pop_growth", "Population growth", "% a year", "", ("wb:SP.POP.GROW",), "lin", fmt="{:.2f}"),
    Ind("old_age", "Aged 65+", "% of people", "", ("wb:SP.POP.65UP.TO.ZS",), "logit_pct"),
    Ind("urban", "Urban", "% of people", "", ("wb:SP.URB.TOTL.IN.ZS",), "logit_pct", fmt="{:.0f}"),
    # --- Planet --------------------------------------------------------------------------------------------
    Ind("co2_pc", "CO2 per person", "tonnes a year", "Planet", ("owid:co-emissions-per-capita",), "log", -1, 20, 0.5,
        "log", "gmean", fmt="{:.2f}", blurb="Fossil and industry CO2 (Global Carbon Project)"),
    Ind("renewables", "Renewable energy", "% of final energy", "Planet", ("wb:EG.FEC.RNEW.ZS",), "logit_pct", +1, 0,
        100, fmt="{:.0f}"),
    # --- Mood (real-time text indices) ---------------------------------------------------------------------
    Ind("uncertainty", "Uncertainty", "WUI x 1000", "", ("wui:T2",), "log", realtime=True, floor=20, block="mood",
        fmt="{:.0f}",
        blurb="World Uncertainty Index: how often 'uncertain' appears in EIU country reports"),
    Ind("geo_risk", "Geopolitical risk", "GPR country index", "", ("gpr:GPRC",), "log", realtime=True,
        block="mood", fmt="{:.2f}",
        blurb="Caldara-Iacoviello: share of news articles on geopolitical tension tied to the country"),
    # --- News (GDELT: what the world's press covered, weighted by the number of articles at the time) -------
    Ind("news_attention", "News attention", "per mille of world coverage", "", ("news:news_attention",), "log",
        realtime=True, floor=0.01, block="news", fmt="{:.2f}", blurb="The country's share of all event coverage"),
    Ind("news_conflict", "Conflict in the news", "% of its coverage", "", ("news:news_conflict",), "logit_pct",
        realtime=True, block="news", blurb="Share of its coverage that is fighting, assaults or coercion"),
    Ind("news_protest", "Protest in the news", "% of its coverage", "", ("news:news_protest",), "logit_pct",
        realtime=True, block="news", blurb="Share of its coverage that is protest"),
    Ind("news_coop", "Cooperation in the news", "% of its coverage", "", ("news:news_coop",), "logit_pct",
        realtime=True, block="news", blurb="Share of its coverage that is aid, deals and material help"),
    Ind("news_tone", "News tone", "Goldstein -10..+10", "", ("news:news_tone",), "lin", realtime=True,
        block="news", fmt="{:.2f}", blurb="Article-weighted Goldstein score: + towards peace, - towards conflict"),
    # --- What the economy makes (inputs only) ---------------------------------------------------------
    Ind("manufacturing", "Manufacturing", "% of GDP", "", ("wb:NV.IND.MANF.ZS",), "logit_pct", block="sectors",
        target=False, blurb="Manufacturing value added"),
    Ind("services", "Services", "% of GDP", "", ("wb:NV.SRV.TOTL.ZS",), "logit_pct", block="sectors",
        target=False, blurb="Services value added"),
    Ind("hitech_manuf", "High-tech industry", "% of manufacturing", "", ("wb:NV.MNF.TECH.ZS.UN",), "logit_pct",
        block="sectors", target=False,
        blurb="Medium and high-tech industry (chemicals, machinery, electronics, vehicles, pharma) in manufacturing (UNIDO)"),
    Ind("ict_exports", "Tech goods exports", "% of goods exports", "", ("wb:TX.VAL.ICTG.ZS.UN",), "logit_pct",
        block="sectors", target=False, blurb="Computers, chips, phones and telecom equipment in goods exports (UNCTAD)"),
    Ind("rnd", "R&D spending", "% of GDP", "", ("wb:GB.XPD.RSDV.GD.ZS",), "log", block="sectors", target=False,
        floor=0.01, fmt="{:.2f}", blurb="Gross domestic spending on research and development (UNESCO)"),
    Ind("patents", "Patent filings", "per million people", "", ("wbpc:IP.PAT.RESD",), "log1p", block="sectors",
        target=False, fmt="{:.0f}", blurb="Patent applications by residents (WIPO)"),
    # --- Money and markets (inputs only) ------------------------------------------------------------------
    Ind("stock_return", "Stock market return", "% a year, US$", "", ("wb:CM.MKT.INDX.ZG",), "lr", block="markets",
        target=False, blurb="S&P country equity index, price change in US dollars"),
    Ind("market_cap", "Stock market size", "% of GDP", "", ("wb:CM.MKT.LCAP.GD.ZS",), "log", block="markets",
        target=False, floor=0.1, fmt="{:.0f}", blurb="Market value of listed domestic companies"),
    Ind("credit", "Private credit", "% of GDP", "", ("wb:FS.AST.PRVT.GD.ZS",), "log", block="markets",
        target=False, floor=0.1, fmt="{:.0f}", blurb="Domestic credit to the private sector (credit booms often precede busts)"),
    Ind("real_rate", "Real interest rate", "%", "", ("wb:FR.INR.RINR",), "slog", block="markets", target=False,
        blurb="Lending rate minus GDP-deflator inflation"),
    Ind("fdi", "Foreign investment in", "% of GDP", "", ("wb:BX.KLT.DINV.WD.GD.ZS",), "slog", block="markets",
        target=False, blurb="Net inflows of foreign direct investment"),
]

BY_KEY = {c.key: c for c in C}
KEYS = [c.key for c in C]
SCORED = [c.key for c in C if c.dim]
DIMS = ["Economy", "Health", "Knowledge", "Happiness", "Safety", "Freedom", "Governance", "Equality", "Planet"]
MOOD_KEYS = [c.key for c in C if c.realtime]
ALL_BLOCKS = ("mood", "news", "sectors", "markets")

# World-level context series (one value per year, the same for every country), all real-time:
# name -> (description, block, transform)
WORLD_SERIES = {
    "gpr_global": ("Geopolitical risk (global, Caldara-Iacoviello; historical index before 1985)", "mood", "log"),
    "wui_global": ("World Uncertainty Index (GDP-weighted)", "mood", "log"),
    "vix": ("VIX: US equity fear gauge (from 1990)", "mood", "log"),
    "credit_spread": ("Baa corporate minus 10y Treasury spread (from 1986)", "mood", "log"),
    "cape": ("Shiller CAPE of the S&P 500", "mood", "log"),
    "news_conflict_world": ("Share of the world's event coverage that is material conflict (GDELT)", "news", "log"),
    "news_protest_world": ("Share of the world's event coverage that is protest (GDELT)", "news", "log"),
    "news_tone_world": ("Article-weighted Goldstein score of all events (GDELT)", "news", "lin"),
    # what is booming: the US stock market by industry (Kenneth French's 49 industries, CRSP, September values)
    "us_tech_share": ("Tech's share of the US stock market: computers, software, chips, lab equipment (%)", "sectors", "lin"),
    "us_chips_share": ("Semiconductors' share of the US stock market (%)", "sectors", "lin"),
    "us_health_share": ("Health's share: drugs, medical equipment, health services (%)", "sectors", "lin"),
    "us_industrial_share": ("Industrials' share: machinery, electrical, aerospace, transport, construction (%)", "sectors", "lin"),
    "us_energy_share": ("Energy's share: oil, gas and coal (%)", "sectors", "lin"),
    "us_finance_share": ("Finance's share: banks, insurance, real estate, other finance (%)", "sectors", "lin"),
    "tech_boom": ("3-year change in tech's share of the US market (points)", "sectors", "lin"),
    "top_boom": ("Largest 3-year share gain of any of 49 US industries (points): something is booming", "sectors", "lin"),
    "rotation": ("How much the US market's industry mix changed in 3 years (half the sum of share moves, points)", "sectors", "lin"),
    # money: rates and raw materials (FRED, Jan-Oct averages)
    "us_10y": ("US 10-year Treasury yield (%)", "markets", "lin"),
    "term_spread": ("US 10-year minus 2-year yield (points; negative = inverted, from 1976)", "markets", "lin"),
    "oil_change": ("Oil price (WTI) change on the year before (log)", "markets", "lin"),
    "copper_change": ("Copper price change on the year before (log, from 1990)", "markets", "lin"),
}

EPS = 1e-6


def fwd(key: str, x):
    """Natural units -> model scale."""
    tf = BY_KEY[key].tf
    x = np.asarray(x, dtype=float)
    if tf == "log":
        return np.log(np.maximum(x, BY_KEY[key].floor))
    if tf == "log1p":
        return np.log1p(np.maximum(x, 0.0))
    if tf == "logit_pct":
        p = np.clip(x / 100.0, 0.002, 0.998)
        return np.log(p / (1 - p))
    if tf == "logit01":
        p = np.clip(x, 0.005, 0.995)
        return np.log(p / (1 - p))
    if tf == "slog":
        return np.sign(x) * np.log1p(np.abs(x))
    if tf == "lr":   # a % return as a log return
        return np.log(np.maximum(1 + x / 100.0, 0.05))
    return x


def inv(key: str, y):
    """Model scale -> natural units."""
    tf = BY_KEY[key].tf
    y = np.asarray(y, dtype=float)
    if tf == "log":
        return np.exp(y)
    if tf == "log1p":
        return np.expm1(y)
    if tf == "logit_pct":
        return 100.0 / (1 + np.exp(-y))
    if tf == "logit01":
        return 1.0 / (1 + np.exp(-y))
    if tf == "slog":
        return np.sign(y) * np.expm1(np.abs(y))
    if tf == "lr":
        return (np.exp(y) - 1) * 100.0
    return y


def _score_scale(stf: str, x):
    x = np.asarray(x, dtype=float)
    if stf == "log":
        return np.log(np.maximum(x, 1e-3))
    if stf == "log1p":
        return np.log1p(np.maximum(x, 0.0))
    if stf == "infl":  # distance of the price level's growth from 2% a year
        return -np.abs(np.log(np.maximum(1 + x / 100.0, 1e-3)) - np.log(1.02))
    return x


def score(key: str, x):
    """Natural units -> 0..100 score (100 = the good goalpost)."""
    c = BY_KEY[key]
    s = _score_scale(c.stf, x)
    lo, hi = _score_scale(c.stf, c.lo), _score_scale(c.stf, c.hi)
    return np.clip(100.0 * (s - lo) / (hi - lo), 0.0, 100.0)
