"""Every signal tested, with its theory. A signal is 1 on sessions to hold QQQ (on the chosen leg), 0 for cash.

The direction follows the theory where it has one; the test is two-sided, so the opposite rule is covered too.
Availability: 'c' known in advance, 'k' known at the previous close (both: any leg), 'o' known at the open (day only).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Signal:
    name: str
    family: str
    theory: str
    avail: str
    s: pd.Series


def catalog(F: pd.DataFrame) -> list[Signal]:
    out: list[Signal] = []

    def add(name, family, theory, s, avail="c"):
        s = pd.Series(s, index=F.index).astype(float)
        out.append(Signal(name, family, theory, avail, s))

    def notna(cond, col):
        return cond.where(F[col].notna())

    # ---------------- primes & numerology ----------------
    fam = "Primes & numerology"
    add("prime calendar day", fam, "João's prime days: numerology (and 2, 3, 29, 31 sit on the turn of the month)", F.c_prime_dom)
    add("prime trading day of month", fam, "prime days counted in sessions, not calendar days", F.c_prime_tdom)
    add("prime trading day of year", fam, "prime session numbers of the year", F.c_prime_tdoy)
    add("prime day of year", fam, "prime calendar day of the year", F.c_prime_doy)
    add("Fibonacci calendar day", fam, "Fibonacci days 1,2,3,5,8,13,21: the golden-ratio folklore of chartists", F.c_fib_dom)
    add("Fibonacci trading day", fam, "Fibonacci session numbers of the month", F.c_fib_tdom)
    add("even calendar day", fam, "parity: pure numerology", F.c_even_dom)
    add("lucky 8 days (8,18,28)", fam, "Chinese numerology: 8 sounds like prosperity", F.c_lucky8)
    add("unlucky 4 days out (4,14,24)", fam, "Chinese numerology: 4 sounds like death", 1 - F.c_unlucky4)
    add("mirror dates (1/1..12/12)", fam, "numerology 'portal days' when month equals day", F.c_mirror)
    add("out on Friday the 13th", fam, "superstition: lower returns on Friday the 13th (Kolb & Rodriguez 1987)", 1 - F.c_fri13)
    for k in [1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 22]:
        add(f"numerology day number {k}", fam, "the date's digits reduced to one number (11, 22 are master numbers)", (F.c_numerology == k).astype(int))
    add("numerology master days (11, 22)", fam, "master-number days", F.c_numerology.isin([11, 22]).astype(int))

    # ---------------- paydays & market plumbing ----------------
    fam = "Paydays & market plumbing"
    add("turn of the month (-1..+3)", fam, "paychecks and pension money arrive at month end (Lakonishok & Smidt 1988)", F.c_tom)
    add("wide turn of the month (-2..+4)", fam, "the same flows, a wider window", F.c_tom_wide)
    add("first half of the month", fam, "all of the month's return came in its first half (Ariel 1987)", F.c_first_half)
    add("mid-month payday (13th-17th)", fam, "the 15th is the other payday", F.c_midmonth)
    for k in (1, 2, 3):
        add(f"trading day {k} of the month", fam, "new-month inflows", (F.c_tdom == k).astype(int))
    for k in (1, 2):
        add(f"trading day {k} from month end", fam, "month-end window dressing and inflows", (F.c_tdom_rev == k).astype(int))
    add("Social Security Wednesdays", fam, "retirees' checks land on the 2nd/3rd/4th Wednesday", F.c_ss_wed)
    add("options-expiry day", fam, "dealer hedging pins prices into the third Friday", F.c_opex_day)
    add("options-expiry week (gamma pin)", fam, "long-gamma dealers dampen moves into expiry", F.c_opex_week)
    add("out the week after expiry", fam, "the pin releases after expiry and vanna/charm flows stop", 1 - F.c_post_opex_week)
    add("quad-witching day", fam, "quarterly expiry and index rebalances", F.c_quad_witch)
    add("out in buyback blackout", fam, "companies can't buy their stock in the weeks before earnings", 1 - F.c_buyback_blackout)
    add("Santa Claus rally window", fam, "last 5 sessions of December + first 2 of January (Hirsch)", F.c_santa)
    add("Halloween: in Nov-Apr only", fam, "'sell in May and go away' (Bouman & Jacobsen 2002)", F.c_halloween)
    add("Nasdaq-100 December rebalance", fam, "index reconstitution flows", F.c_ndx_rebal_dec)
    add("out the last 5 days of a quarter", fam, "quarter-end window dressing and pension rebalancing", 1 - F.c_quarter_end5)
    reb = ((F.c_tdom_rev <= 3) & (F.k_stock_bond_mtd > 0.03))
    add("pension rebalancing: out at month end after stocks beat bonds", fam,
        "pensions sell the winner back to target in the last days (Harvey et al. 2025)", 1 - reb.astype(int))
    rebq = ((F.c_tdom_rev <= 5) & F.c_month.isin([3, 6, 9, 12]) & (F.k_stock_bond_mtd > 0.03))
    add("pension rebalancing: out at quarter end after stocks beat bonds", fam, "the quarterly version is bigger", 1 - rebq.astype(int))
    rebu = ((F.c_tdom_rev <= 3) & (F.k_stock_bond_mtd < -0.03))
    add("pension rebalancing: in at month end after bonds beat stocks", fam, "pensions must buy stocks back", rebu.astype(int))
    for d, nm in enumerate(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]):
        add(f"{nm} only", fam, "day-of-week effects (weekend effect, turnaround Tuesday)", (F.c_dow == d).astype(int))
    for mo, nm in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], start=1):
        add(f"{nm} only", fam, "month-of-year seasonality", (F.c_month == mo).astype(int))

    # ---------------- moon ----------------
    fam = "Moon"
    for k in (3, 5, 7):
        add(f"new moon +-{k} days", fam, "full moons disturb sleep and mood (Dichev & Janes 2003; Yuan et al. 2006)", (F.c_moon_new_d.abs() <= k).astype(int))
        add(f"out at full moon +-{k} days", fam, "the same theory, the other side", 1 - (F.c_moon_full_d.abs() <= k).astype(int))
    add("waxing moon", fam, "growing light, growing optimism", F.c_moon_waxing)
    for q, (a, b) in enumerate([(0, 7.38), (7.38, 14.77), (14.77, 22.15), (22.15, 30)]):
        add(f"moon quarter {q + 1}", fam, "lunar quarters", ((F.c_moon_age >= a) & (F.c_moon_age < b)).astype(int))
    add("moon more than half lit", fam, "brighter nights, worse sleep", (F.c_moon_phase > 0.5).astype(int))
    add("out at supermoons", fam, "the closest full moons pull hardest on tides and folklore", 1 - F.c_supermoon)
    add("moon closer than average", fam, "perigee half of the orbit: stronger tides", (F.c_moon_dist < 384_400).astype(int))
    add("moon north of the equator", fam, "lunar declination (the 2024-25 major standstill)", (F.c_moon_dec > 0).astype(int))
    add("moon at extreme declination", fam, "the Moon riding high or low in the sky", (F.c_moon_dec.abs() > 20).astype(int))
    for e, nm in enumerate(["fire", "earth", "air", "water"]):
        add(f"moon in {nm} signs", fam, "astrology: the Moon's element sets the crowd's mood", (F.c_moon_element == e).astype(int))
    for z, nm in enumerate(["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius",
                            "Capricorn", "Aquarius", "Pisces"]):
        add(f"moon in {nm}", fam, "astrology: the Moon's sign", (F.c_moon_sign == z).astype(int))
    for k in (3, 7, 17):
        add(f"out within {k} days of an eclipse", fam, "eclipses as omens; 17 days = the eclipse season", 1 - (F.c_eclipse_d.abs() <= k).astype(int))

    # ---------------- planets & astrology ----------------
    fam = "Planets & astrology"
    add("out while Mercury is retrograde", fam, "astrology as a crowd belief: plans and deals go wrong", 1 - F.c_retro_mercury)
    add("out in Mercury retrograde + shadow", fam, "the two-week shadow before and after", 1 - F.c_retro_mercury_shadow)
    for p in ["venus", "mars", "jupiter", "saturn"]:
        add(f"out while {p.title()} is retrograde", fam, "the slower planets' retrogrades", 1 - F[f"c_retro_{p}"])
    for k in (3, 4, 5):
        add(f"out with {k}+ planets retrograde", fam, "a sky full of reversals", (F.c_n_retro < k).astype(int))
    for z, nm in enumerate(["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius",
                            "Capricorn", "Aquarius", "Pisces"]):
        add(f"Sun in {nm}", fam, "astrology: the solar sign (a month that starts on the ~21st)", (F.c_sun_sign == z).astype(int))
    for e, nm in enumerate(["fire", "earth", "air", "water"]):
        add(f"Sun in {nm} signs", fam, "astrology: the Sun's element", (F.c_sun_element == e).astype(int))
    add("out at Mars-Saturn hard aspects", fam, "the two 'malefics' squaring off: the classic bearish aspect", 1 - F.c_mars_saturn_hard)
    add("Jupiter in soft aspect to Sun or Venus", fam, "the 'great benefic' smiling", F.c_jupiter_soft)
    add("out at Jupiter-Saturn hard aspects", fam, "the 20-year 'great conjunction' cycle", 1 - F.c_jupiter_saturn_hard)
    add("Sun conjunct Jupiter", fam, "expansion meets the Sun", F.c_sun_jupiter_conj)
    add("Venus conjunct Jupiter", fam, "the two benefics together", F.c_venus_jupiter_conj)
    add("out at Mars-Uranus hard aspects", fam, "sudden shocks in astro lore", 1 - F.c_mars_uranus_hard)
    add("astro score positive", fam, "benefic soft aspects outnumber malefic hard ones", (F.c_astro_score > 0).astype(int))
    add("out when astro score negative", fam, "malefic hard aspects dominate", (F.c_astro_score >= 0).astype(int))

    # ---------------- sun & seasons ----------------
    fam = "Sun & seasons"
    add("out in autumn (equinox to solstice)", fam, "seasonal depression as nights lengthen (Kamstra, Kramer & Levi 2003)", 1 - F.c_fall)
    add("in only when nights are long (SAD season)", fam, "the SAD variable: winter-to-spring recovery", (F.c_sad > 0).astype(int))
    add("days getting longer", fam, "rising light, rising risk appetite", (F.c_dlen_chg > 0).astype(int))
    add("days longer than 12 hours", fam, "spring and summer light", (F.c_day_len > 12).astype(int))
    add("solstice and equinox weeks", fam, "the turning points of the solar year", F.c_solstice_equinox)
    add("out on clock-change Mondays", fam, "a lost hour of sleep hurts the next session (Kamstra et al. 2000)", 1 - F.c_dst_monday)
    add("out on spring-forward Mondays", fam, "only the lost hour", 1 - F.c_dst_spring_monday)

    # ---------------- solar storms ----------------
    fam = "Solar storms"
    for av in ("k", "o"):
        for n in (1, 2, 3, 6):
            for thr in (5, 6):
                add(f"out {n} day(s) after a Kp>={thr} storm ({'known at the close' if av == 'k' else 'at the open'})", fam,
                    "geomagnetic storms depress mood and returns (Krivelyova & Robotti 2003)",
                    notna((F[f"{av}_kpmax_{n}d"] < thr).astype(int), f"{av}_kpmax_{n}d"), av)
        add(f"out after an Ap>=30 day ({av})", fam, "the daily Ap storm index", notna((F[f"{av}_ap"] < 30).astype(int), f"{av}_ap"), av)
    add("sunspots above their 27-day average", fam, "an active Sun (Jevons' sunspot cycles)", notna((F.k_sn_vs27 > 1).astype(int), "k_sn_vs27"), "k")
    add("solar flux above its 27-day average", fam, "10.7 cm radio flux: solar activity", notna((F.k_f107_vs27 > 1).astype(int), "k_f107_vs27"), "k")
    add("sunspot number above 100", fam, "solar maximum conditions", notna((F.k_sn > 100).astype(int), "k_sn"), "k")

    # ---------------- Manhattan weather ----------------
    fam = "Manhattan weather"
    add("sunny morning in NYC (cloud <= 20%)", fam, "sunshine lifts traders' mood (Hirshleifer & Shumway 2003)", notna((F.o_morning_cloud <= 20).astype(int), "o_morning_cloud"), "o")
    add("out on overcast mornings (cloud >= 80%)", fam, "gloom", notna((F.o_morning_cloud < 80).astype(int), "o_morning_cloud"), "o")
    add("morning less cloudy than usual", fam, "deseasonalized sunshine", notna((F.o_morning_cloud_anom < 0).astype(int), "o_morning_cloud_anom"), "o")
    add("colder morning than the last month", fam, "cold makes traders bolder (Cao & Wei 2005)", notna((F.o_morning_temp_anom < 0).astype(int), "o_morning_temp_anom"), "o")
    add("much colder morning (-3C)", fam, "strong cold anomaly", notna((F.o_morning_temp_anom < -3).astype(int), "o_morning_temp_anom"), "o")
    add("out on much hotter mornings (+3C)", fam, "heat makes people apathetic", notna((F.o_morning_temp_anom <= 3).astype(int), "o_morning_temp_anom"), "o")
    add("out on rainy mornings", fam, "rain and mood", notna((F.o_morning_rain == 0).astype(int), "o_morning_rain"), "o")
    add("yesterday colder than usual", fam, "cold anomaly, one day earlier", notna((F.k_temp_anom < 0).astype(int), "k_temp_anom"), "k")
    add("yesterday sunny (cloud < 30%)", fam, "yesterday's sunshine", notna((F.k_cloud < 30).astype(int), "k_cloud"), "k")
    add("yesterday brighter than usual", fam, "solar radiation vs the last month", notna((F.k_sun_anom > 1).astype(int), "k_sun_anom"), "k")
    add("out after a rainy day", fam, "rain", notna((F.k_rain == 0).astype(int), "k_rain"), "k")
    add("snow day yesterday", fam, "snow days keep traders home", notna((F.k_snow == 1).astype(int), "k_snow"), "k")
    add("out after a windy day", fam, "wind and mood (Keef & Roush 2002)", notna((F.k_wind < 30).astype(int), "k_wind"), "k")

    # ---------------- holidays & cultures ----------------
    fam = "Holidays & cultures"
    add("pre-holiday session", fam, "pre-holiday cheer and short covering (Ariel 1990)", F.c_pre_holiday)
    add("two sessions before a holiday", fam, "a wider pre-holiday window", F.c_pre_holiday2)
    add("post-holiday session", fam, "the hangover", F.c_post_holiday)
    add("half-day sessions", fam, "half days before holidays", F.c_half_day)
    add("holiday-shortened weeks", fam, "short weeks, holiday mood", F.c_short_week)
    for k in (1, 2, 3):
        add(f"{k}+ big foreign markets closed", fam, "global holiday density: thin liquidity, holiday spirit", (F.c_world_closed >= k).astype(int))
    add("an Asian market closed", fam, "Asian holidays (Lunar New Year, Golden Week)", (F.c_asia_closed >= 1).astype(int))
    add("out Rosh Hashanah to Yom Kippur", fam, "'sell Rosh Hashanah, buy Yom Kippur'", 1 - F.c_rosh_to_yom)
    add("Ramadan", fam, "Ramadan optimism (Bialkowski et al. 2012)", F.c_ramadan)
    add("Lunar New Year week", fam, "Chinese New Year cheer and closed Asian markets", F.c_cny_week)
    add("Diwali week", fam, "the Hindu new year (Samvat) and 'Muhurat trading'", F.c_diwali_week)
    add("Passover week", fam, "Jewish holiday week", F.c_pesach_week)
    add("Hanukkah", fam, "eight nights of lights", F.c_hanukkah)
    for k in (2, 3, 4):
        add(f"holiday density {k}+ countries", fam, "how many of 10 big countries have a holiday within 3 days", (F.c_hol_density >= k).astype(int))

    # ---------------- Fed & macro days ----------------
    fam = "Fed & macro days"
    add("Fed decision days", fam, "the FOMC announcement premium", F.c_fomc_day)
    add("the day before a Fed decision", fam, "the pre-FOMC drift (Lucca & Moench 2015)", F.c_pre_fomc)
    add("even weeks of the Fed cycle", fam, "the equity premium came in weeks 0,2,4,6 (Cieslak et al. 2019)", F.c_fomc_even_week)
    add("week 0 of the Fed cycle", fam, "around the decision", (F.c_fomc_week == 0).astype(int))
    add("CPI days", fam, "macro announcement premium (Savor & Wilson 2013)", F.c_cpi_day)
    add("jobs-report days", fam, "macro announcement premium", F.c_jobs_day)
    add("PPI days", fam, "macro announcement premium", F.c_ppi_day)
    add("CPI, jobs or Fed days", fam, "all the big scheduled announcements", F.c_macro_day)
    add("CPI, PPI, jobs or Fed days", fam, "with PPI", F.c_macro_day_ppi)
    add("the day before CPI", fam, "positioning into the print", F.c_cpi_day.shift(-1).fillna(0))

    # ---------------- Big Tech earnings ----------------
    fam = "Big Tech earnings"
    add("the morning after a mega-cap reports", fam, "earnings announcement premium (Savor & Wilson 2016)", (F.c_megacap_react >= 1).astype(int))
    add("weeks with 2+ mega-cap reports", fam, "earnings-season weeks", (F.c_megacap_week >= 2).astype(int))
    add("weeks with 4+ mega-cap reports", fam, "peak earnings weeks", (F.c_megacap_week >= 4).astype(int))

    # ---------------- attention thieves ----------------
    fam = "Attention thieves"
    add("out on Super Bowl Monday", fam, "hangover and distraction", 1 - F.c_superbowl_mon.fillna(0))
    add("out on March Madness days", fam, "distracted traders (Ehrmann & Jansen 2017)", 1 - F.c_march_madness.fillna(0))
    add("out during the World Cup", fam, "distracted traders", 1 - F.c_world_cup.fillna(0))
    add("out on the Ides of March", fam, "'beware the Ides of March'", 1 - F.c_ides)

    # ---------------- Google fear (Preis, Moat & Stanley 2013) ----------------
    fam = "Google fear"
    for col in [c for c in F.columns if c.startswith("k_gt_") and c.endswith(("_d1", "_d3", "_d6"))]:
        term = col[5:].rsplit("_d", 1)[0].replace("_", " ")
        n = col.rsplit("_d", 1)[1]
        add(f"out after '{term}' searches rise ({n}-wk base)", fam,
            "rising searches for a word came before selling (Preis, Moat & Stanley 2013)",
            notna((F[col] <= 0).astype(int), col), "k")
    for col in [c for c in F.columns if c.startswith("k_gt_") and c.endswith("_lvl")]:
        term = col[5:-4].replace("_", " ")
        add(f"out while '{term}' searches run 20% above their half-year average", fam, "elevated attention regime",
            notna((F[col] < 1.2).astype(int), col), "k")

    # ---------------- Wikipedia panic (Moat, Preis et al. 2013) ----------------
    fam = "Wikipedia panic"
    for col in [c for c in F.columns if c.startswith("k_wiki_")]:
        page = col[7:].replace("_", " ")
        for thr in (0.2, 0.5):
            add(f"out after a {int(thr * 100)}% spike in '{page}' views", fam,
                "finance-page views rose before falls (Moat et al. 2013)", notna((F[col] < thr).astype(int), col), "k")

    # ---------------- liquidity tide ----------------
    fam = "Liquidity tide"
    for n in (1, 4, 13):
        add(f"net liquidity rising ({n}-week change)", fam, "Fed balance sheet minus TGA and reverse repo: money in the system",
            notna((F[f"k_netliq_chg{n}w"] > 0).astype(int), f"k_netliq_chg{n}w"), "k")
    add("Treasury spending its cash (TGA falling)", fam, "a shrinking TGA pushes reserves into markets",
        notna((F.k_tga_chg4w < 0).astype(int), "k_tga_chg4w"), "k")

    # ---------------- the night shift: Asia, yen, Bitcoin ----------------
    fam = "Night shift: Asia, yen, Bitcoin"
    for nm in ("n225", "hsi", "kospi"):
        lab = {"n225": "Tokyo", "hsi": "Hong Kong", "kospi": "Seoul"}[nm]
        add(f"{lab} rose overnight", fam, "news crosses time zones with a lag", notna((F[f"o_{nm}_ret"] > 0).astype(int), f"o_{nm}_ret"), "o")
        add(f"out after {lab} fell 1%+", fam, "contagion from Asia's session", notna((F[f"o_{nm}_ret"] > -0.01).astype(int), f"o_{nm}_ret"), "o")
    asia_up = ((F.o_n225_ret.fillna(0) > 0) & (F.o_hsi_ret.fillna(0) > 0) & (F.o_kospi_ret.fillna(0) > 0)).astype(int)
    add("all three Asian markets rose", fam, "a broad Asian risk-on night", asia_up, "o")
    add("out after the yen jumped 0.5%+", fam, "a rising yen forces carry traders to dump risk (Aug 2024)", notna((F.o_usdjpy_ret > -0.005).astype(int), "o_usdjpy_ret"), "o")
    add("out after the yen surged 2%+ in a week", fam, "carry-unwind regime", notna((F.o_usdjpy_ret5 > -0.02).astype(int), "o_usdjpy_ret5"), "o")
    add("Bitcoin rose since the last session", fam, "crypto trades 24/7 and can move first", notna((F.o_btc_since > 0).astype(int), "o_btc_since"), "o")
    add("Bitcoin rose 2%+ since the last session", fam, "a strong crypto night", notna((F.o_btc_since > 0.02).astype(int), "o_btc_since"), "o")
    add("out after Bitcoin fell 2%+", fam, "a crypto risk-off night", notna((F.o_btc_since > -0.02).astype(int), "o_btc_since"), "o")

    # ---------------- fear curve, rates, metals ----------------
    fam = "Fear curve, rates & metals"
    add("out when 9-day VIX > 30-day VIX", fam, "an inverted fear curve: stress still unfolding", notna((F.k_vix9_vs_vix < 1).astype(int), "k_vix9_vs_vix"), "k")
    add("out when VIX > 3-month VIX", fam, "term-structure inversion", notna((F.k_vix_vs_vix3m < 1).astype(int), "k_vix_vs_vix3m"), "k")
    add("in only when VIX > 25 (buy fear)", fam, "fear pays a premium", notna((F.k_vix > 25).astype(int), "k_vix"), "k")
    add("out when VIX > 30", fam, "panic regimes", notna((F.k_vix <= 30).astype(int), "k_vix"), "k")
    add("copper beating gold (20 days)", fam, "Dr. Copper: growth over fear", notna((F.k_cu_au_chg20 > 0).astype(int), "k_cu_au_chg20"), "k")
    add("out after the 10-year yield rose", fam, "rate shocks hit long-duration tech", notna((F.k_tnx_chg1 <= 0).astype(int), "k_tnx_chg1"), "k")
    add("out while yields rose over 20 days", fam, "a rising-rate regime", notna((F.k_tnx_chg20 <= 0).astype(int), "k_tnx_chg20"), "k")

    # ---------------- boring quant controls ----------------
    fam = "Boring quant controls"
    for n in (50, 100, 200):
        add(f"above the {n}-day average", fam, "trend following", notna((F[f"k_above_sma{n}"] == 1).astype(int), f"k_above_sma{n}"), "k")
    add("after a down day", fam, "short-term mean reversion", notna((F.k_ret1 < 0).astype(int), "k_ret1"), "k")
    add("after a 1.5% drop", fam, "buy the dip", notna((F.k_ret1 < -0.015).astype(int), "k_ret1"), "k")
    add("after a down week", fam, "weekly reversal", notna((F.k_ret5 < 0).astype(int), "k_ret5"), "k")
    add("12-month momentum positive", fam, "time-series momentum (Moskowitz et al. 2012)", notna((F.k_mom252 > 0).astype(int), "k_mom252"), "k")
    add("calm markets (20-day vol < 20%)", fam, "the low-volatility effect", notna((F.k_vol20 < 0.20).astype(int), "k_vol20"), "k")
    add("volatility falling (10d < 60d)", fam, "vol-control funds re-leverage as vol falls", notna((F.k_vol_ratio < 1).astype(int), "k_vol_ratio"), "k")
    add("within 5% of the 1-year high", fam, "strength begets strength", notna((F.k_dd_from_high > -0.05).astype(int), "k_dd_from_high"), "k")
    add("day after a gap down (buy the open)", fam, "overnight gaps partly reverse in the day", notna((F.o_gap < 0).astype(int), "o_gap"), "o")
    add("day after a gap up", fam, "gap continuation", notna((F.o_gap > 0).astype(int), "o_gap"), "o")
    add("after a down day-session", fam, "intraday reversal", notna((F.k_intraday_prev < 0).astype(int), "k_intraday_prev"), "k")
    add("after a down night", fam, "overnight reversal", notna((F.k_overnight_prev < 0).astype(int), "k_overnight_prev"), "k")
    return out
