"""Round 2: Claude's own uncommon cosmic ideas, each with its theory (João, 2026-12-07 00:25 UTC). Same rules as
round 1: a signal is 1 on sessions to hold QQQ on the leg tested, 0 for cash; the direction follows the theory and
the test is two-sided. Availability: 'c' known in advance, 'k' known at the previous close, 'o' known at the open.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .strategies import Signal

ANIMALS = ["Rat", "Ox", "Tiger", "Rabbit", "Dragon", "Snake", "Horse", "Goat", "Monkey", "Rooster", "Dog", "Pig"]
ELEMENTS = ["Wood", "Fire", "Earth", "Metal", "Water"]


def catalog2(G: pd.DataFrame) -> list[Signal]:
    out: list[Signal] = []

    def add(name, family, theory, s, avail="c"):
        out.append(Signal(name, family, theory, avail, pd.Series(s, index=G.index).astype(float)))

    def notna(cond, col):
        return pd.Series(cond, index=G.index).astype(float).where(G[col].notna())

    # ---------------- the astrologers' fine print ----------------
    fam = "Astrologers' fine print"
    voc = "void-of-course Moon: after its last aspect in a sign, 'nothing comes of' what starts (astrologers avoid launches)"
    add("out when the Moon is void of course at the opening bell", fam, voc, 1 - G.c_voc_open)
    add("out when the Moon is void for most of the session", fam, voc, (G.c_voc_share <= 0.5).astype(int))
    add("out when the Moon is void through most of the night", fam, voc, (G.c_voc_night_share <= 0.5).astype(int))
    add("out while the Moon crosses the Via Combusta", fam,
        "the medieval 'burning way' (15 Libra to 15 Scorpio), the Moon's most afflicted stretch", 1 - G.c_via_combusta)
    add("out when the Moon sits on Algol, the Demon Star", fam,
        "Algol (26 Taurus) is the most malefic fixed star in traditional astrology", 1 - G.c_moon_on_algol)
    oob = "out of bounds: beyond the Sun's furthest declination, a planet 'slips its leash' and acts erratically"
    add("out when the Moon is out of bounds", fam, oob, 1 - G.c_oob_moon)
    for p in ("mercury", "venus", "mars"):
        add(f"out when {p.title()} is out of bounds", fam, oob, 1 - G[f"c_oob_{p}"])
    stn = "a planet standing still before turning (a station) is its most potent moment; astro-traders mark it a turn date"
    for p in ("mercury", "venus", "mars", "jupiter", "saturn"):
        add(f"out around {p.title()}'s stations (+-1 session)", fam, stn, 1 - G[f"c_station_{p}"])
    add("out around any planet's station", fam, stn, 1 - G.c_station_any)
    brad = "Donald Bradley's 1948 siderograph: a weighted sum of planetary aspects that astro-traders still publish"
    add("in while the Bradley siderograph rises", fam, brad, G.c_bradley_rising)
    add("in while the siderograph sits above its 1-year average", fam, brad,
        (G.c_bradley > G.c_bradley.rolling(252, min_periods=100).mean()).astype(int))
    add("out around big Bradley turn dates (+-2 sessions)", fam, "turn dates mark reversals: step aside", 1 - G.c_bradley_big_turn)

    # ---------------- planetary hours ----------------
    fam = "Planetary hours at the bell"
    ph = "Chaldean planetary hours: each of the day's 12 'hours' from sunrise belongs to a planet (Jupiter, Venus benefic; Mars, Saturn malefic)"
    for p in ("jupiter", "venus", "sun", "mercury", "moon", "mars", "saturn"):
        add(f"in when the opening bell rings in the hour of {p.title()}", fam, ph, (G.c_hour_open == p).astype(int))
    add("in when the opening bell rings in a benefic hour (Jupiter, Venus)", fam, ph, G.c_hour_open.isin(["jupiter", "venus"]).astype(int))
    add("out when the opening bell rings in a malefic hour (Mars, Saturn)", fam, ph, 1 - G.c_hour_open.isin(["mars", "saturn"]).astype(int))
    add("in when the closing bell rings in a benefic hour", fam, ph, G.c_hour_close.isin(["jupiter", "venus"]).astype(int))
    add("out when the closing bell rings in a malefic hour", fam, ph, 1 - G.c_hour_close.isin(["mars", "saturn"]).astype(int))

    # ---------------- natal charts and biorhythms of the market itself ----------------
    fam = "The market's own horoscope"
    for tag, who in (("nasdaq", "the Nasdaq (born 1971-02-08)"), ("qqq", "QQQ (born 1999-03-10)")):
        add(f"in when the Moon crosses {who}'s natal Sun", fam, "lunar transits to the natal Sun: 'vitality days'", G[f"c_{tag}_moon_on_sun"])
        add(f"out when the Moon opposes {who}'s natal Sun", fam, "the monthly opposition: tension", 1 - G[f"c_{tag}_moon_opp_sun"])
        add(f"in on {who}'s lunar return", fam, "the Moon back where it was at birth: a monthly renewal", G[f"c_{tag}_lunar_return"])
        add(f"in around {who}'s birthday (solar return)", fam, "the solar return: a new year for the chart", G[f"c_{tag}_solar_return"])
        add(f"out while Mars squares or opposes {who}'s natal Sun", fam, "Mars hard transits: conflict and accidents", 1 - G[f"c_{tag}_mars_hard_sun"])
        add(f"in while Jupiter trines or sextiles {who}'s natal Sun", fam, "Jupiter's soft transits: luck and expansion", G[f"c_{tag}_jupiter_soft_sun"])
        add(f"out while Saturn squares or opposes {who}'s natal Sun", fam, "Saturn's hard transits: restriction", 1 - G[f"c_{tag}_saturn_hard_sun"])
    fam = "Biorhythms of the market"
    bio = "1970s biorhythms (23-day physical, 28-day emotional, 33-day intellectual cycles from birth), applied to the index"
    for name in ("physical", "emotional", "intellectual"):
        add(f"in when QQQ's {name} biorhythm is positive", fam, bio, (G[f"c_qqq_bio_{name}"] > 0).astype(int))
    for tag, who in (("qqq", "QQQ"), ("nasdaq", "the Nasdaq")):
        allpos = (G[f"c_{tag}_bio_physical"] > 0) & (G[f"c_{tag}_bio_emotional"] > 0) & (G[f"c_{tag}_bio_intellectual"] > 0)
        add(f"in when all three of {who}'s biorhythms are up", fam, bio, allpos.astype(int))
        crit = G[[f"c_{tag}_bio_{n}_critical" for n in ("physical", "emotional", "intellectual")]].max(axis=1)
        add(f"out on {who}'s biorhythm critical days", fam, "critical days (a cycle crossing zero) were said to bring accidents", 1 - crit)
    allneg = (G.c_qqq_bio_physical < 0) & (G.c_qqq_bio_emotional < 0) & (G.c_qqq_bio_intellectual < 0)
    add("out when all three of QQQ's biorhythms are down", fam, bio, 1 - allneg.astype(int))

    # ---------------- the sky over Wall Street ----------------
    fam = "The sky over Wall Street"
    add("out when the Moon is above the horizon at the opening bell", fam, "the Moon overhead pulls on the trading floor", 1 - G.c_moon_up_open)
    add("out when the Moon rides high (above 40 degrees) at the open", fam, "a high Moon: the strongest overhead pull", 1 - G.c_moon_high_open)
    add("out when the Moon crosses Wall Street's meridian during the session", fam, "lunar culmination: the Moon's daily peak over the exchange", 1 - G.c_moon_culminates_in_session)
    add("out when the Moon is above the horizon at the closing bell", fam, "the Moon over the close", 1 - G.c_moon_up_close)
    q80 = G.c_tide_open.quantile(0.8)
    add("out when the Earth tide lifts New York hardest at the open (top 20%)", fam,
        "the solid-Earth tide raises Manhattan ~30 cm a day; a strong lift at the bell", (G.c_tide_open <= q80).astype(int))
    add("out on the biggest tidal swings during the session (top 20%)", fam, "the ground moving most under the exchange",
        (G.c_tide_range <= G.c_tide_range.quantile(0.8)).astype(int))
    add("out when the galactic centre is above the horizon at the opening bell", fam,
        "facing the Milky Way's black hole at the bell", 1 - G.c_galactic_centre_up_open)
    add("out when sidereal time at the open is near 13.5h", fam,
        "Spottiswoode (1997): anomalous-cognition effects peak at 13.5h local sidereal time", 1 - G.c_lst_13_5_open)
    add("out on Manhattanhenge days", fam, "the Sun aligned with Manhattan's street grid: the city's own solstice", 1 - G.c_manhattanhenge)
    add("in around the cross-quarter days (+-3 sessions)", fam,
        "Imbolc, Beltane, Lughnasadh, Samhain: the Celtic fire festivals Gann used as seasonal turning points", G.c_cross_quarter_3)
    add("in on the cross-quarter days (+-1 session)", fam, "the same, tight", G.c_cross_quarter_1)
    add("in on meteor shower peaks", fam, "wishing on shooting stars: a night of collective hope", G.c_meteor_peak)
    add("out while Venus is the morning star", fam, "the Maya timed wars by Venus as the morning star", 1 - G.c_venus_morning_star)
    add("out in the 3 weeks after Venus reappears as the morning star", fam, "Venus's heliacal rising: the Maya's war omen", 1 - G.c_venus_heliacal_rise)
    add("in when 3+ planets shine in the evening sky", fam, "people look up; awe makes risk feel small", (G.c_evening_planets >= 3).astype(int))
    add("in during a planetary parade (4+ evening planets)", fam, "the same, rarer", (G.c_evening_planets >= 4).astype(int))
    add("out during eclipse seasons", fam, "the dragon that eats the Sun: the weeks when eclipses can happen were feared", 1 - G.c_eclipse_season)
    add("out when Algol, the Demon Star, dims at the opening bell", fam,
        "Algol really blinks: every 2.87 days it fades for ~10 hours", 1 - G.c_algol_dim_open)
    add("out when Algol reaches its minimum during the session", fam, "the Demon's wink lands in trading hours", 1 - G.c_algol_min_session)
    for q in range(4):
        add(f"in during quarter {q + 1} of the Sun's 27-day rotation", fam,
            "the Sun's active longitudes face Earth once a rotation (Carrington)",
            ((G.c_carrington_phase >= q / 4) & (G.c_carrington_phase < (q + 1) / 4)).astype(int))

    # ---------------- ancient calendars ----------------
    fam = "Ancient calendars"
    for b, animal in enumerate(ANIMALS):
        add(f"in on {animal} days (Chinese day cycle)", fam, "the Chinese almanac's 12-day animal cycle", (G.c_cn_branch == b).astype(int))
    for e, el in enumerate(ELEMENTS):
        add(f"in on {el} days (heavenly stems)", fam, "the 10 heavenly stems in pairs give each day an element", G.c_cn_stem.isin([2 * e, 2 * e + 1]).astype(int))
    add("out on clash days (day animal opposes the year's)", fam, "the almanac's clash days are for doing nothing", 1 - G.c_cn_clash_day)
    officers = {6: ("out", "Destruction"), 7: ("out", "Danger"), 8: ("in", "Success"), 10: ("in", "Open"), 2: ("in", "Full"), 11: ("out", "Close")}
    for k, (way, nm) in officers.items():
        s = (G.c_cn_officer == k).astype(int)
        add(f"{way} on {nm} days (the almanac's 12 day officers)", fam,
            "the Tong Shu's day officers: Success and Open days are auspicious, Destruction and Danger days are not",
            s if way == "in" else 1 - s)
    add("out on the 5 nameless Wayeb' days", fam, "the Maya's unlucky days at the end of the 365-day year", 1 - G.c_maya_wayeb)
    add("out on Kimi (death) days", fam, "the Tzolk'in's death sign", (G.c_maya_sign != 6).astype(int))
    add("in on Ajaw (sun lord) days", fam, "the Tzolk'in's sun lord", (G.c_maya_sign == 20).astype(int))
    add("in on 13 days of the Tzolk'in", fam, "13: the count's completion", (G.c_maya_number == 13).astype(int))
    add("out during the Shmita year", fam, "the biblical sabbatical year (2000-01, 2007-08, 2014-15, 2021-22) and its debt release", 1 - G.c_shmita_year)
    add("out around Elul 29 of the Shmita year", fam, "the Shmita's last day (the 'Shemitah' crash dates)", 1 - G.c_shmita_elul29)

    # ---------------- Gann's cosmic geometry ----------------
    fam = "Gann's cosmic geometry"
    add("out on Gann anniversaries of the year's high", fam,
        "W.D. Gann: turns recur 90, 120, 144, 180, 240, 270 and 360 days after a major top", notna(1 - G.k_gann_high_anniv, "k_gann_high_anniv"), "k")
    add("in on Gann anniversaries of the year's low", fam, "the same clock, counted from the year's low", G.k_gann_low_anniv, "k")
    for p in ("sun", "mars", "jupiter", "saturn", "uranus"):
        add(f"out when QQQ's price sits on {p.title()}'s line", fam,
            "Gann's planetary price lines: a price equal to a planet's longitude (mod 360) is resistance",
            notna(1 - G[f"k_gann_line_{p}"], f"k_gann_line_{p}"), "k")
    anyl = G[[f"k_gann_line_{p}" for p in ("sun", "mars", "jupiter", "saturn", "uranus")]].max(axis=1)
    add("out when QQQ's price sits on any planet's line", fam, "the same, any of five planets", notna(1 - anyl, "k_gann_line_sun"), "k")

    # ---------------- space weather, deeper than Kp ----------------
    fam = "Solar wind and cosmic rays"
    for av, when in (("o", "at the open"), ("k", "at the close")):
        add(f"out after a fast solar wind stream (>600 km/s, known {when})", fam,
            "coronal-hole streams buffet the magnetosphere; heart-rhythm studies link them to mood",
            notna(G[f"{av}_sw_speed"] <= 600, f"{av}_sw_speed"), av)
        add(f"out after a strongly southward magnetic field (Bz < -10 nT, {when})", fam,
            "a southward field opens the magnetosphere's door", notna(G[f"{av}_sw_bz_min"] >= -10, f"{av}_sw_bz_min"), av)
        add(f"out after the magnetosphere is squeezed (pressure > 10 nPa, {when})", fam,
            "a solar-wind punch compresses Earth's shield", notna(G[f"{av}_sw_pressure_max"] <= 10, f"{av}_sw_pressure_max"), av)
        add(f"out after a ring-current storm (Dst < -50 nT, {when})", fam,
            "Dst, the storm index Kp misses", notna(G[f"{av}_sw_dst_min"] >= -50, f"{av}_sw_dst_min"), av)
        add(f"out after an auroral substorm (AE > 1000 nT, {when})", fam,
            "electrojets over the poles", notna(G[f"{av}_sw_ae_max"] <= 1000, f"{av}_sw_ae_max"), av)
        add(f"in while Earth sits in an 'away' magnetic sector ({when})", fam,
            "the Sun's field points away or toward us in sectors; Wilcox (1973) tied sector crossings to weather",
            notna(G[f"{av}_sw_away"] > 0, f"{av}_sw_away"), av)
        add(f"out on magnetic sector boundary crossings ({when})", fam,
            "Earth crossing the Sun's current sheet (the Wilcox effect)", notna(1 - G[f"{av}_sw_boundary"], f"{av}_sw_boundary"), av)
    add("out during a Forbush decrease (cosmic rays 3%+ below their 27-day average)", fam,
        "a solar blast sweeps galactic cosmic rays away: the sky goes suddenly quiet", notna(G.k_cr_forbush >= -0.03, "k_cr_forbush"), "k")
    add("out when cosmic rays run above their 1-year average", fam,
        "galactic cosmic rays seed clouds (Svensmark) and flip bits in servers", notna(G.k_cr_vs_year <= 0, "k_cr_vs_year"), "k")
    add("out after cosmic rays jump 2%+ in a week", fam, "a sudden rise in the galactic rain", notna(G.k_cr_change_7d <= 0.02, "k_cr_change_7d"), "k")

    # ---------------- the living Earth ----------------
    fam = "The living Earth"
    add("in while Earth spins faster than its yearly average", fam,
        "shorter days (record-fast spins in 2020-2025): a planet in a hurry", notna(G.k_lod_anom < 0, "k_lod_anom"), "k")
    add("in while Earth's spin is speeding up", fam, "the day shortening over three months", notna(G.k_lod_trend < 0, "k_lod_trend"), "k")
    for q in range(4):
        add(f"in during quarter {q + 1} of the Chandler wobble", fam,
            "the pole wanders in a 433-day circle, raising a 'pole tide' in oceans and air",
            notna((G.k_chandler_phase >= 90 * q) & (G.k_chandler_phase < 90 * (q + 1)), "k_chandler_phase"), "k")
    for av, when in (("o", "known at the open"), ("k", "known at the close")):
        add(f"out after an M7+ earthquake anywhere ({when})", fam, "the planet's big shocks", (G[f"{av}_quake_m7"] == 0).astype(int), av)
        add(f"out after an M6.5+ quake in the chip belt ({when})", fam,
            "Taiwan, Japan and Korea make the Nasdaq's chips: a quake there is a supply shock", (G[f"{av}_quake_chipbelt"] == 0).astype(int), av)
    add("out when the Earth shakes more than usual this week", fam, "M6+ count over the week above 1.5x its yearly pace",
        notna(G.k_quake_busy_week <= 0.5, "k_quake_busy_week"), "k")
    add("out after a big seismic energy release (top 10% of 3-day energy)", fam, "the crust's total energy, not one quake",
        (G.k_quake_energy_3d <= G.k_quake_energy_3d.quantile(0.9)).astype(int), "k")
    add("out in the 3 sessions after a big asteroid passes within 20 lunar distances", fam,
        "near-miss headlines ('city-killer asteroid passes close today') stir doom", 1 - G.c_asteroid_big_pass)
    add("out in weeks with 2+ asteroid flybys inside 10 lunar distances", fam, "a busy week in the shooting gallery", 1 - G.c_asteroid_busy_week)

    # ---------------- Wall Street's air and wires ----------------
    fam = "Wall Street's air and wires"
    add("out after the pressure plunged 8+ hPa in 24h by the open", fam,
        "falling pressure brings migraines and aching joints to traders", notna(G.o_pressure_change_24h > -8, "o_pressure_change_24h"), "o")
    add("in after the pressure jumped 8+ hPa in 24h by the open", fam, "a clearing high: heads clear", notna(G.o_pressure_change_24h >= 8, "o_pressure_change_24h"), "o")
    add("in under unusually high pressure at the open (8+ hPa above the month)", fam, "fair-weather highs",
        notna(G.o_pressure_vs_30d >= 8, "o_pressure_vs_30d"), "o")
    add("out after yesterday's pressure plunge (8+ hPa)", fam, "the migraine arrives a day late",
        notna(G.k_pressure_change_24h > -8, "k_pressure_change_24h"), "k")
    add("out when the morning air is smoky (PM2.5 >= 25)", fam,
        "fine particles dull judgment (Heyes, Neidell & Saberian 2016 found lower S&P returns on Manhattan's dirty days)",
        notna(G.o_pm25_morning < 25, "o_pm25_morning"), "o")
    add("out when the morning air is hazy (PM2.5 >= 15)", fam, "the same, a lower bar", notna(G.o_pm25_morning < 15, "o_pm25_morning"), "o")
    add("out after a smoky day (PM2.5 >= 25)", fam, "the haze lingers in the mind", notna(G.k_pm25_day < 25, "k_pm25_day"), "k")
    hft = ("high-frequency traders link Chicago's futures to New Jersey's stocks by microwave towers; heavy rain fades the "
           "links (Shkilko & Sokolov 2020), slowing the arbitrage")
    add("out after heavy morning rain on the Chicago-New Jersey microwave path", fam, hft,
        (G.o_corridor_rain_morning_max < 5).astype(int), "o")
    add("out after a session of heavy rain fade on the microwave path (>= 7.6 mm/h)", fam, hft,
        (G.k_corridor_rain_session_max < 7.6).astype(int), "k")
    add("out after 3+ rainy hours on the microwave path last session", fam, hft,
        (G.k_corridor_rain_session_hours < 3).astype(int), "k")
    return out
