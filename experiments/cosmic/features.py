"""The cosmic calendar: one row per QQQ session (1999 to now) with everything a strategy may look at.

Every column says when it is known, by its prefix:
    c_   known long before (astronomy, calendars, schedules): any leg may use it
    k_   known at the previous session's close (16:00 New York): any leg of this session may use it
    o_   known only at this session's open (09:30 New York): only the daytime leg may use it

    from experiments.cosmic import features
    F = features.build()          # cached in data/features.pkl; build(force=True) recomputes
"""
from __future__ import annotations

import math
import warnings
from pathlib import Path

import ephem
import numpy as np
import pandas as pd

from . import data

warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=DeprecationWarning)

CACHE = data.CACHE / "features.pkl"
NYC = ("40.7128", "-74.0060")
PRIMES = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97, 101, 103,
          107, 109, 113, 127, 131, 137, 139, 149, 151, 157, 163, 167, 173, 179, 181, 191, 193, 197, 199, 211, 223,
          227, 229, 233, 239, 241, 251}
FIBS = {1, 2, 3, 5, 8, 13, 21}

# Scheduled FOMC decision days (the last day of each scheduled meeting), from federalreserve.gov
# (fomccalendars.htm and fomchistorical<year>.htm, read 2026-12-06). Conference calls and the 2020 emergency
# meetings are left out; the cancelled 2020-03-18 meeting is left out.
FOMC = """
1999-02-03 1999-03-30 1999-05-18 1999-06-30 1999-08-24 1999-10-05 1999-11-16 1999-12-21
2000-02-02 2000-03-21 2000-05-16 2000-06-28 2000-08-22 2000-10-03 2000-11-15 2000-12-19
2001-01-31 2001-03-20 2001-05-15 2001-06-27 2001-08-21 2001-10-02 2001-11-06 2001-12-11
2002-01-30 2002-03-19 2002-05-07 2002-06-26 2002-08-13 2002-09-24 2002-11-06 2002-12-10
2003-01-29 2003-03-18 2003-05-06 2003-06-25 2003-08-12 2003-09-16 2003-10-28 2003-12-09
2004-01-28 2004-03-16 2004-05-04 2004-06-30 2004-08-10 2004-09-21 2004-11-10 2004-12-14
2005-02-02 2005-03-22 2005-05-03 2005-06-30 2005-08-09 2005-09-20 2005-11-01 2005-12-13
2006-01-31 2006-03-28 2006-05-10 2006-06-29 2006-08-08 2006-09-20 2006-10-25 2006-12-12
2007-01-31 2007-03-21 2007-05-09 2007-06-28 2007-08-07 2007-09-18 2007-10-31 2007-12-11
2008-01-30 2008-03-18 2008-04-30 2008-06-25 2008-08-05 2008-09-16 2008-10-29 2008-12-16
2009-01-28 2009-03-18 2009-04-29 2009-06-24 2009-08-12 2009-09-23 2009-11-04 2009-12-16
2010-01-27 2010-03-16 2010-04-28 2010-06-23 2010-08-10 2010-09-21 2010-11-03 2010-12-14
2011-01-26 2011-03-15 2011-04-27 2011-06-22 2011-08-09 2011-09-21 2011-11-02 2011-12-13
2012-01-25 2012-03-13 2012-04-25 2012-06-20 2012-08-01 2012-09-13 2012-10-24 2012-12-12
2013-01-30 2013-03-20 2013-05-01 2013-06-19 2013-07-31 2013-09-18 2013-10-30 2013-12-18
2014-01-29 2014-03-19 2014-04-30 2014-06-18 2014-07-30 2014-09-17 2014-10-29 2014-12-17
2015-01-28 2015-03-18 2015-04-29 2015-06-17 2015-07-29 2015-09-17 2015-10-28 2015-12-16
2016-01-27 2016-03-16 2016-04-27 2016-06-15 2016-07-27 2016-09-21 2016-11-02 2016-12-14
2017-02-01 2017-03-15 2017-05-03 2017-06-14 2017-07-26 2017-09-20 2017-11-01 2017-12-13
2018-01-31 2018-03-21 2018-05-02 2018-06-13 2018-08-01 2018-09-26 2018-11-08 2018-12-19
2019-01-30 2019-03-20 2019-05-01 2019-06-19 2019-07-31 2019-09-18 2019-10-30 2019-12-11
2020-01-29 2020-04-29 2020-06-10 2020-07-29 2020-09-16 2020-11-05 2020-12-16
2021-01-27 2021-03-17 2021-04-28 2021-06-16 2021-07-28 2021-09-22 2021-11-03 2021-12-15
2022-01-26 2022-03-16 2022-05-04 2022-06-15 2022-07-27 2022-09-21 2022-11-02 2022-12-14
2023-02-01 2023-03-22 2023-05-03 2023-06-14 2023-07-26 2023-09-20 2023-11-01 2023-12-13
2024-01-31 2024-03-20 2024-05-01 2024-06-12 2024-07-31 2024-09-18 2024-11-07 2024-12-18
2025-01-29 2025-03-19 2025-05-07 2025-06-18 2025-07-30 2025-09-17 2025-10-29 2025-12-10
2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 2026-09-16 2026-10-28 2026-12-09
"""

# Super Bowl Sundays (the session after is "Super Bowl Monday"), World Cup group/knockout spans, NCAA March Madness
# first-round Thursday-Friday. Attention thieves; small samples, kept for completeness.
SUPER_BOWL = ["2022-02-13", "2023-02-12", "2024-02-11", "2025-02-09", "2026-02-08"]
MARCH_MADNESS_R1 = ["2022-03-17", "2022-03-18", "2023-03-16", "2023-03-17", "2024-03-21", "2024-03-22",
                    "2025-03-20", "2025-03-21", "2026-03-19", "2026-03-20"]
WORLD_CUP = [("2022-11-20", "2022-12-18"), ("2026-06-11", "2026-07-19")]


def _ed(ts: pd.Timestamp, hh: int = 12, mm: int = 0) -> ephem.Date:
    """ephem date for a New York wall-clock time on a calendar day."""
    t = pd.Timestamp(ts.year, ts.month, ts.day, hh, mm, tz="America/New_York").tz_convert("UTC").tz_localize(None)
    return ephem.Date(t.to_pydatetime())


def _wrap(x):
    return (x + 180.0) % 360.0 - 180.0


def sky(days: pd.DatetimeIndex) -> pd.DataFrame:
    """Daily (noon New York) positions: ecliptic longitudes of the Sun, Moon and planets, the Moon's
    latitude, distance, declination and phase, and New York's day length."""
    bodies = {"sun": ephem.Sun, "moon": ephem.Moon, "mercury": ephem.Mercury, "venus": ephem.Venus,
              "mars": ephem.Mars, "jupiter": ephem.Jupiter, "saturn": ephem.Saturn, "uranus": ephem.Uranus,
              "neptune": ephem.Neptune, "pluto": ephem.Pluto}
    obs = ephem.Observer()
    obs.lat, obs.lon = NYC
    obs.pressure = 0
    obs.horizon = "-0:34"
    rows = []
    for d in days:
        ed = _ed(d)
        r = {}
        for name, cls in bodies.items():
            b = cls(ed)
            ecl = ephem.Ecliptic(ephem.Equatorial(b.ra, b.dec, epoch=ed), epoch=ed)
            r[f"lon_{name}"] = math.degrees(ecl.lon)
            if name == "moon":
                r["moon_lat"] = math.degrees(ecl.lat)
                r["moon_dist"] = b.earth_distance * 149_597_870.7
                r["moon_dec"] = math.degrees(b.dec)
                r["moon_phase"] = b.phase / 100.0
        obs.date = _ed(d, 0, 0)
        rise = obs.next_rising(ephem.Sun())
        sett = obs.next_setting(ephem.Sun(), start=rise)
        r["day_len"] = (sett - rise) * 24.0
        rows.append(r)
    return pd.DataFrame(rows, index=days)


def syzygies(start: str, end: str) -> pd.DataFrame:
    """Every new and full moon, with the Moon's ecliptic latitude there (eclipses happen near the nodes)."""
    out = []
    for kind, fn in (("new", ephem.next_new_moon), ("full", ephem.next_full_moon)):
        t = ephem.Date(pd.Timestamp(start).to_pydatetime())
        stop = ephem.Date(pd.Timestamp(end).to_pydatetime())
        while True:
            t = fn(t)
            if t > stop:
                break
            m = ephem.Moon(t)
            lat = math.degrees(ephem.Ecliptic(ephem.Equatorial(m.ra, m.dec, epoch=t), epoch=t).lat)
            when = pd.Timestamp(t.datetime()).tz_localize("UTC").tz_convert("America/New_York").tz_localize(None)
            out.append((when, kind, lat))
            t = ephem.Date(t + 1)
    s = pd.DataFrame(out, columns=["when", "kind", "lat"]).sort_values("when").reset_index(drop=True)
    # solar eclipse if |lat| < 1.45 deg at new moon, lunar (penumbral or deeper) if |lat| < 1.05 at full moon:
    # these limits reproduce NASA's 2021-2026 eclipse list exactly
    s["eclipse"] = ((s.kind == "new") & (s.lat.abs() < 1.45)) | ((s.kind == "full") & (s.lat.abs() < 1.05))
    return s


def _nth_weekday(year, month, weekday, n):
    d = pd.Timestamp(year, month, 1)
    d += pd.Timedelta(days=(weekday - d.weekday()) % 7)
    return d + pd.Timedelta(weeks=n - 1)


def _dst_sundays(years):
    out = []
    for y in years:
        if y >= 2007:
            out += [_nth_weekday(y, 3, 6, 2), _nth_weekday(y, 11, 6, 1)]
        else:
            out += [_nth_weekday(y, 4, 6, 1), _nth_weekday(y, 10, 6, 1) + pd.Timedelta(weeks=4)
                    if (_nth_weekday(y, 10, 6, 1) + pd.Timedelta(weeks=4)).month == 10
                    else _nth_weekday(y, 10, 6, 1) + pd.Timedelta(weeks=3)]
    return out


def _reduce_digits(n: int) -> int:
    while n > 9 and n not in (11, 22, 33):
        n = sum(int(c) for c in str(n))
    return n


def _sessions_flag(sessions: pd.DatetimeIndex, dates) -> pd.Series:
    """1 on the first session on or after each date."""
    flag = pd.Series(0, index=sessions)
    for d in pd.to_datetime(list(dates)):
        i = sessions.searchsorted(d)
        if i < len(sessions):
            flag.iloc[i] = 1
    return flag


def _within(sessions: pd.DatetimeIndex, events, before: int, after: int) -> pd.Series:
    """1 on sessions from `before` sessions ahead of each event's first session to `after` sessions past it."""
    flag = np.zeros(len(sessions), dtype=int)
    for d in pd.to_datetime(list(events)):
        i = sessions.searchsorted(d)
        lo, hi = max(i - before, 0), min(i + after, len(sessions) - 1)
        if i < len(sessions):
            flag[lo:hi + 1] = 1
    return pd.Series(flag, index=sessions)


def build(force: bool = False) -> pd.DataFrame:
    if CACHE.exists() and not force:
        return pd.read_pickle(CACHE)
    import exchange_calendars as xc
    import holidays as hol
    from pyluach import dates as hdates

    m = data.market()
    S = m.index                                   # QQQ sessions, 1999-03-11 .. last
    F = pd.DataFrame(index=S)
    nyse = xc.get_calendar("XNYS", start="1999-01-01", end="2027-12-31")
    all_s = nyse.sessions.tz_localize(None) if nyse.sessions.tz is not None else nyse.sessions
    nxt = pd.Series(all_s[all_s.searchsorted(S, side="right")], index=S)          # next session
    prv = pd.Series(S.to_series().shift(1).values, index=S)
    prv.iloc[0] = S[0] - pd.Timedelta(days=1)

    # ---------------- calendar & numerology -----------------
    F["c_dom"] = S.day
    F["c_dow"] = S.dayofweek
    F["c_month"] = S.month
    F["c_year"] = S.year
    F["c_doy"] = S.dayofyear
    ym = S.year * 100 + S.month
    F["c_tdom"] = pd.Series(1, index=S).groupby(ym).cumsum().values
    F["c_tdom_rev"] = pd.Series(1, index=S)[::-1].groupby(ym[::-1]).cumsum()[::-1].values
    # the last session of a month needs the calendar: the series' final month may be incomplete
    month_end = pd.Series(all_s, index=all_s).groupby(all_s.year * 100 + all_s.month).max()
    F["c_last_of_month"] = (S == month_end.reindex(ym).values).astype(int)
    tdom_rev_cal = []
    for d in S:
        tdom_rev_cal.append(int(((all_s >= d) & (all_s <= month_end.loc[d.year * 100 + d.month])).sum()))
    F["c_tdom_rev"] = tdom_rev_cal
    F["c_tdoy"] = pd.Series(1, index=S).groupby(S.year).cumsum().values
    F["c_prime_dom"] = S.day.isin(PRIMES).astype(int)
    F["c_prime_tdom"] = F.c_tdom.isin(PRIMES).astype(int)
    F["c_prime_tdoy"] = F.c_tdoy.isin(PRIMES).astype(int)
    F["c_prime_doy"] = F.c_doy.isin(PRIMES).astype(int)
    F["c_fib_dom"] = S.day.isin(FIBS).astype(int)
    F["c_fib_tdom"] = F.c_tdom.isin(FIBS).astype(int)
    F["c_even_dom"] = (S.day % 2 == 0).astype(int)
    F["c_numerology"] = [_reduce_digits(sum(int(c) for c in d.strftime("%Y%m%d"))) for d in S]
    F["c_lucky8"] = S.day.isin([8, 18, 28]).astype(int)
    F["c_unlucky4"] = S.day.isin([4, 14, 24]).astype(int)
    F["c_fri13"] = ((S.day == 13) & (S.dayofweek == 4)).astype(int)
    F["c_mirror"] = (S.month == S.day).astype(int)                    # 1/1, 2/2 ... 12/12 "portal days"
    F["c_ides"] = ((S.month == 3) & (S.day == 15)).astype(int)

    # ---------------- money-flow calendar -----------------
    F["c_tom"] = ((F.c_tdom_rev == 1) | (F.c_tdom <= 3)).astype(int)                 # turn of the month
    F["c_tom_wide"] = ((F.c_tdom_rev <= 2) | (F.c_tdom <= 4)).astype(int)
    F["c_first_half"] = ((F.c_tdom_rev == 1) | (S.day <= 15)).astype(int)            # Ariel (1987)
    F["c_midmonth"] = S.day.isin(range(13, 18)).astype(int)
    third_fri = {}
    for y in range(1999, 2028):
        for mo in range(1, 13):
            d = _nth_weekday(y, mo, 4, 3)
            i = all_s.searchsorted(d, side="right") - 1                                 # holiday -> Thursday
            third_fri[(y, mo)] = all_s[i]
    opex = pd.DatetimeIndex(sorted(third_fri.values()))
    F["c_opex_day"] = S.isin(opex).astype(int)
    F["c_quad_witch"] = (S.isin(opex) & S.month.isin([3, 6, 9, 12])).astype(int)
    iso = S.isocalendar()
    wk = (iso.year.astype(int) * 100 + iso.week.astype(int)).values
    opex_wk = set((pd.DatetimeIndex(opex).isocalendar().year.astype(int) * 100
                   + pd.DatetimeIndex(opex).isocalendar().week.astype(int)).values)
    F["c_opex_week"] = pd.Series(wk, index=S).isin(opex_wk).astype(int).values
    nxt_wk = (S - pd.Timedelta(days=7)).isocalendar()
    F["c_post_opex_week"] = pd.Series((nxt_wk.year.astype(int) * 100 + nxt_wk.week.astype(int)).values,
                                      index=S).isin(opex_wk).astype(int).values
    ss_wed = [_nth_weekday(y, mo, 2, n) for y in range(1999, 2028) for mo in range(1, 13) for n in (2, 3, 4)]
    F["c_ss_wed"] = S.isin(pd.DatetimeIndex(ss_wed)).astype(int)
    # buyback blackout: roughly from the 15th of a quarter's last month to ~25 days into the next quarter
    q_last = S.month.isin([3, 6, 9, 12]) & (S.day >= 15)
    q_first = S.month.isin([1, 4, 7, 10]) & (S.day <= 25)
    F["c_buyback_blackout"] = (q_last | q_first).astype(int)
    F["c_santa"] = (((S.month == 12) & (F.c_tdom_rev <= 5)) | ((S.month == 1) & (F.c_tdom <= 2))).astype(int)
    F["c_halloween"] = S.month.isin([11, 12, 1, 2, 3, 4]).astype(int)                # Bouman & Jacobsen (2002)
    F["c_ndx_rebal_dec"] = ((S.month == 12) & (S.day >= 8) & (S.day <= 24)).astype(int)
    F["c_quarter_end5"] = (S.month.isin([3, 6, 9, 12]) & (F.c_tdom_rev <= 5)).astype(int)

    # ---------------- holidays -----------------
    gap_after = pd.Series([np.busday_count(d.date() + pd.Timedelta(days=1), n.date()) for d, n in zip(S, nxt)],
                          index=S)
    gap_before = pd.Series([np.busday_count(p.date() + pd.Timedelta(days=1), d.date()) for p, d in zip(prv, S)],
                           index=S)
    F["c_pre_holiday"] = (gap_after > 0).astype(int)
    F["c_post_holiday"] = (gap_before > 0).astype(int)
    F["c_pre_holiday2"] = (F.c_pre_holiday.shift(-1, fill_value=0) | F.c_pre_holiday).astype(int)
    early = nyse.early_closes
    early = early.tz_localize(None) if getattr(early, "tz", None) is not None else early
    F["c_half_day"] = S.isin(pd.DatetimeIndex(early)).astype(int)
    n_in_week = pd.Series(1, index=S).groupby(wk).transform("sum").values
    F["c_short_week"] = (n_in_week < 5).astype(int)
    closed = pd.DataFrame(index=S)
    for code in ["XLON", "XETR", "XPAR", "XSWX", "XTKS", "XHKG", "XSHG", "XBOM", "XTSE", "XASX", "XKRX"]:
        cal = xc.get_calendar(code, start="1999-01-01", end="2026-12-30")
        ss = cal.sessions.tz_localize(None) if cal.sessions.tz is not None else cal.sessions
        closed[code] = (~S.isin(ss)).astype(int)
    F["c_world_closed"] = closed.sum(axis=1)
    F["c_asia_closed"] = closed[["XTKS", "XHKG", "XSHG", "XKRX"]].sum(axis=1)
    years = range(1998, 2028)
    def hset(cc, names=None):
        h = hol.country_holidays(cc, years=years, language="en_US")
        return pd.DatetimeIndex(sorted(d for d, n in h.items() if names is None or any(x in n for x in names)))
    il = hset("IL")
    cn_ny = pd.DatetimeIndex(sorted({min(d for d in hset("CN", ["Chinese New Year"]) if d.year == y)
                                     for y in years if any(d.year == y for d in hset("CN", ["Chinese New Year"]))}))
    diwali = hset("IN", ["Diwali"])
    eid = hset("IN", ["Eid al-Fitr"])
    rh = pd.DatetimeIndex([pd.Timestamp(hdates.HebrewDate(y + 3761, 7, 1).to_pydate()) for y in years])
    yk = pd.DatetimeIndex([pd.Timestamp(hdates.HebrewDate(y + 3761, 7, 10).to_pydate()) for y in years])
    pesach = pd.DatetimeIndex([pd.Timestamp(hdates.HebrewDate(y + 3760, 1, 15).to_pydate()) for y in years])
    hanukkah = pd.DatetimeIndex([pd.Timestamp(hdates.HebrewDate(y + 3761, 9, 25).to_pydate()) for y in years])
    rhyk = np.zeros(len(S), dtype=int)
    for a, b in zip(rh, yk):
        rhyk[(S >= a) & (S < b)] = 1
    F["c_rosh_to_yom"] = rhyk                                   # "sell Rosh Hashanah, buy Yom Kippur"
    ramadan = np.zeros(len(S), dtype=int)
    for e in eid:
        ramadan[(S >= e - pd.Timedelta(days=30)) & (S < e)] = 1
    F["c_ramadan"] = ramadan
    F["c_cny_week"] = _within(S, cn_ny, 2, 4).values
    F["c_diwali_week"] = _within(S, diwali, 2, 2).values
    F["c_pesach_week"] = _within(S, pesach, 1, 5).values
    F["c_hanukkah"] = _within(S, hanukkah, 0, 6).values
    density = pd.Series(0, index=S)
    for cc in ["US", "GB", "DE", "FR", "JP", "CN", "IN", "IL", "SA", "BR"]:
        hs = hset(cc)
        near = np.zeros(len(S), dtype=int)
        for d in hs:
            near[(S >= d - pd.Timedelta(days=3)) & (S <= d + pd.Timedelta(days=3))] = 1
        density += near
    F["c_hol_density"] = density.values                       # countries with a public holiday within 3 days

    # ---------------- Fed & macro calendar -----------------
    fomc = pd.DatetimeIndex(sorted(pd.to_datetime(FOMC.split())))
    F["c_fomc_day"] = S.isin(fomc).astype(int)
    F["c_pre_fomc"] = (F.c_fomc_day.shift(-1, fill_value=0)).astype(int)
    # FOMC cycle weeks (Cieslak, Morse & Vissing-Jorgensen 2019): week 0 = sessions -1..+3 around the decision
    pos = np.full(len(S), np.nan)
    fidx = [S.searchsorted(d) for d in fomc if S[0] <= d <= S[-1]]
    for j, i in enumerate(fidx):
        nxt_i = fidx[j + 1] if j + 1 < len(fidx) else len(S)
        for k in range(i - 1, nxt_i - 1):
            if 0 <= k < len(S):
                pos[k] = k - i
    week = np.floor((pos + 1) / 5)
    F["c_fomc_week"] = week
    F["c_fomc_even_week"] = ((week % 2 == 0) & ~np.isnan(week)).astype(int)
    bls = pd.read_csv(data.CACHE / "bls_releases.csv", parse_dates=["date"])
    cpi = pd.DatetimeIndex(bls.date[bls.release == "cpi"])
    jobs = pd.DatetimeIndex(bls.date[bls.release == "empsit"])
    ppi = pd.DatetimeIndex(bls.date[bls.release == "ppi"])
    F["c_cpi_day"] = S.isin(cpi).astype(int)
    F["c_jobs_day"] = S.isin(jobs).astype(int)
    F["c_ppi_day"] = S.isin(ppi).astype(int)
    F["c_macro_day"] = ((F.c_cpi_day + F.c_jobs_day + F.c_fomc_day) > 0).astype(int)
    F["c_macro_day_ppi"] = ((F.c_macro_day + F.c_ppi_day) > 0).astype(int)
    F.loc[S < "2002-07-01", ["c_cpi_day", "c_jobs_day", "c_ppi_day", "c_macro_day", "c_macro_day_ppi"]] = np.nan

    # ---------------- mega-cap earnings (8-K item 2.02, all after the close or before the open) -----------------
    ek = pd.read_csv(data.CACHE / "megacap_earnings_8k.csv", parse_dates=["accepted_ny"])
    ek = ek[ek.ticker.isin(["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO"])]
    # the session whose overnight leg first prices the news
    react = []
    for t in ek.accepted_ny:
        day = t.normalize()
        react.append(all_s[all_s.searchsorted(day + (pd.Timedelta(days=1) if t.hour >= 9 else pd.Timedelta(0)))])
    ek["react"] = react
    cnt = ek.groupby("react").size()
    F["c_megacap_react"] = cnt.reindex(S).fillna(0).values
    wkn = pd.Series(wk, index=S)
    react_wk = pd.DatetimeIndex(ek.react).isocalendar()
    wk_counts = pd.Series(1, index=(react_wk.year.astype(int) * 100 + react_wk.week.astype(int)).values).groupby(level=0).sum()
    F["c_megacap_week"] = wkn.map(wk_counts).fillna(0).values
    F.loc[S < "2005-01-01", ["c_megacap_react", "c_megacap_week"]] = np.nan

    # ---------------- attention thieves -----------------
    F["c_superbowl_mon"] = _sessions_flag(S, [pd.Timestamp(d) + pd.Timedelta(days=1) for d in SUPER_BOWL]).values
    F["c_march_madness"] = S.isin(pd.to_datetime(MARCH_MADNESS_R1)).astype(int)
    wc = np.zeros(len(S), dtype=int)
    for a, b in WORLD_CUP:
        wc[(S >= a) & (S <= b)] = 1
    F["c_world_cup"] = wc
    F.loc[S < "2022-01-01", ["c_superbowl_mon", "c_march_madness", "c_world_cup"]] = np.nan

    # ---------------- sky -----------------
    days = pd.date_range(S[0] - pd.Timedelta(days=40), S[-1] + pd.Timedelta(days=40), freq="D")
    sk = sky(days)
    sk["dlen_chg"] = sk.day_len.diff()
    for p in ["mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto"]:
        sk[f"retro_{p}"] = (_wrap(sk[f"lon_{p}"].diff()) < 0).astype(int)
    skS = sk.reindex(S)
    sz = syzygies(str(days[0].date()), str(days[-1].date()))
    new = sz[sz.kind == "new"].when.values
    full = sz[sz.kind == "full"].when.values
    ecl = sz[sz.eclipse].when.values
    noon = (S + pd.Timedelta(hours=12)).values
    def signed_days(t, ev):
        i = np.searchsorted(ev, t)
        before = (t - ev[np.clip(i - 1, 0, len(ev) - 1)]) / np.timedelta64(1, "D")
        after = (ev[np.clip(i, 0, len(ev) - 1)] - t) / np.timedelta64(1, "D")
        return np.where(after < before, -after, before)          # + = days since, - = days until
    F["c_moon_new_d"] = signed_days(noon, new)
    F["c_moon_full_d"] = signed_days(noon, full)
    F["c_moon_age"] = (noon - new[np.clip(np.searchsorted(new, noon) - 1, 0, None)]) / np.timedelta64(1, "D")
    F["c_moon_phase"] = skS.moon_phase.values
    F["c_moon_waxing"] = (F.c_moon_age < 14.77).astype(int)
    F["c_moon_dist"] = skS.moon_dist.values
    F["c_moon_dec"] = skS.moon_dec.values
    F["c_moon_sign"] = (skS.lon_moon // 30).astype(int).values
    F["c_moon_element"] = F.c_moon_sign % 4                     # 0 fire, 1 earth, 2 air, 3 water
    F["c_eclipse_d"] = signed_days(noon, ecl)
    F["c_supermoon"] = ((F.c_moon_full_d.abs() <= 2) & (F.c_moon_dist < 362_000)).astype(int)
    F["c_sun_sign"] = (skS.lon_sun // 30).astype(int).values
    F["c_sun_element"] = F.c_sun_sign % 4
    for p in ["mercury", "venus", "mars", "jupiter", "saturn"]:
        F[f"c_retro_{p}"] = skS[f"retro_{p}"].values
    F["c_n_retro"] = skS[[f"retro_{p}" for p in ["mercury", "venus", "mars", "jupiter", "saturn", "uranus",
                                                    "neptune", "pluto"]]].sum(axis=1).values
    # Mercury retrograde with its +-2-week "shadow"
    mr = sk.retro_mercury
    shadow = mr.rolling(29, center=True, min_periods=1).max()
    F["c_retro_mercury_shadow"] = shadow.reindex(S).values
    def sep(a, b):
        x = (skS[f"lon_{a}"] - skS[f"lon_{b}"]).abs() % 360
        return np.minimum(x, 360 - x).values
    def aspect(a, b, kinds):
        s = sep(a, b)
        orb = {0: 8, 60: 5, 90: 7, 120: 7, 180: 8}
        return np.any([np.abs(s - k) <= orb[k] for k in kinds], axis=0).astype(int)
    hard, soft = (0, 90, 180), (60, 120)
    F["c_mars_saturn_hard"] = aspect("mars", "saturn", hard)
    F["c_jupiter_soft"] = np.clip(aspect("jupiter", "sun", soft) + aspect("jupiter", "venus", soft), 0, 1)
    F["c_jupiter_saturn_hard"] = aspect("jupiter", "saturn", hard)
    F["c_sun_jupiter_conj"] = aspect("sun", "jupiter", (0,))
    F["c_venus_jupiter_conj"] = aspect("venus", "jupiter", (0,))
    F["c_mars_uranus_hard"] = aspect("mars", "uranus", hard)
    benefic = sum(aspect(a, b, soft) for a, b in [("jupiter", "sun"), ("jupiter", "venus"), ("venus", "sun"),
                                                    ("jupiter", "mercury"), ("venus", "mars")])
    malefic = sum(aspect(a, b, hard) for a, b in [("mars", "saturn"), ("saturn", "sun"), ("mars", "sun"),
                                                    ("saturn", "venus"), ("mars", "uranus"), ("saturn", "uranus")])
    F["c_astro_score"] = benefic - malefic
    F["c_day_len"] = skS.day_len.values
    F["c_dlen_chg"] = skS.dlen_chg.values
    autumn_winter = ((S.month > 9) | ((S.month == 9) & (S.day >= 21)) | (S.month < 3) | ((S.month == 3) & (S.day < 21)))
    F["c_sad"] = np.where(autumn_winter, 12.0 - skS.day_len.values, 0.0)     # Kamstra, Kramer & Levi (2003)
    F["c_fall"] = (((S.month == 9) & (S.day >= 21)) | S.month.isin([10, 11]) | ((S.month == 12) & (S.day < 21))).astype(int)
    dst = pd.DatetimeIndex(_dst_sundays(range(1999, 2028)))
    F["c_dst_monday"] = _sessions_flag(S, dst + pd.Timedelta(days=1)).values
    spring = pd.DatetimeIndex([d for d in dst if d.month in (3, 4)])
    F["c_dst_spring_monday"] = _sessions_flag(S, spring + pd.Timedelta(days=1)).values
    sol = []
    for y in range(1998, 2028):
        for fn in (ephem.next_solstice, ephem.next_equinox):
            t = ephem.Date(f"{y}/1/1")
            for _ in range(2):
                t = fn(t)
                sol.append(pd.Timestamp(t.datetime()).normalize())
                t = ephem.Date(t + 1)
    sol = pd.DatetimeIndex(sorted(set(sol)))
    F["c_solstice_equinox"] = _within(S, sol, 2, 2).values

    # ---------------- space weather (GFZ: Kp, sunspots, 10.7 cm flux), by calendar day UTC -----------------
    kp = pd.read_csv(data.CACHE / "kp_gfz.csv", index_col="date", parse_dates=True)
    kpd = kp.reindex(pd.date_range(kp.index[0], kp.index[-1], freq="D"))
    def kp_window(col, n, ref):           # max over the n complete UTC days ending the day before `ref`
        roll = kpd[col].rolling(n, min_periods=1).max()
        return roll.reindex(ref - pd.Timedelta(days=1)).values
    for n in (1, 2, 3, 6):
        F[f"o_kpmax_{n}d"] = kp_window("kp_max", n, S)            # through yesterday (UTC): known at the open
        F[f"k_kpmax_{n}d"] = kp_window("kp_max", n, prv)          # through the day before the previous session
    F["o_ap"] = kpd.Ap.reindex(S - pd.Timedelta(days=1)).values
    F["k_ap"] = kpd.Ap.reindex(prv - pd.Timedelta(days=1)).values
    sn = kpd.SN.astype(float)
    F["k_sn"] = sn.reindex(prv - pd.Timedelta(days=1)).values
    F["k_sn_vs27"] = (sn / sn.rolling(27, min_periods=10).mean()).reindex(prv - pd.Timedelta(days=1)).values
    f107 = kpd.F107.astype(float)
    F["k_f107_vs27"] = (f107 / f107.rolling(27, min_periods=10).mean()).reindex(prv - pd.Timedelta(days=1)).values

    # ---------------- New York weather (Open-Meteo / ERA5, weekdays) -----------------
    w = pd.read_csv(data.CACHE / "weather_nyc.csv", index_col="date", parse_dates=True)
    w = w.reindex(S.union(w.index)).sort_index()
    t_mean = w.t10 / 10.0
    trail = t_mean.rolling(30, min_periods=15).mean().shift(1)
    F["o_morning_cloud"] = w.mcl.reindex(S).values
    F["o_morning_temp"] = (w.mt10 / 10.0).reindex(S).values
    F["o_morning_temp_anom"] = ((w.mt10 / 10.0) - trail).reindex(S).values
    F["o_morning_rain"] = (w.mp10 > 0).astype(float).where(w.mp10.notna()).reindex(S).values
    cloud_trail = w.cl.rolling(60, min_periods=20).mean().shift(1)
    F["o_morning_cloud_anom"] = (w.mcl - cloud_trail).reindex(S).values
    F["k_temp_anom"] = (t_mean - trail).reindex(prv).values
    F["k_cloud"] = w.cl.reindex(prv).values
    F["k_sun"] = (w.sw10 / 10.0).reindex(prv).values
    F["k_sun_anom"] = ((w.sw10 / 10.0) / (w.sw10 / 10.0).rolling(30, min_periods=15).mean().shift(1)).reindex(prv).values
    F["k_rain"] = (w.p10 > 10).astype(float).where(w.p10.notna()).reindex(prv).values
    F["k_snow"] = (w.sn10 > 0).astype(float).where(w.sn10.notna()).reindex(prv).values
    F["k_wind"] = w.wx.reindex(prv).values

    # ---------------- Google Trends (US, weekly; weeks run Sunday-Saturday, known the next day) -------------
    tr = pd.read_csv(data.CACHE / "trends_us.csv", index_col="week", parse_dates=True)
    tr_known = tr.copy()
    tr_known.index = tr.index + pd.Timedelta(days=7)           # usable from the Sunday after the week ends
    for term in tr.columns:
        s = tr_known[term]
        key = term.replace(" ", "_")
        for n in (1, 3, 6):
            d = s - s.shift(1).rolling(n).mean()
            F[f"o_gt_{key}_d{n}"] = d.reindex(S, method="ffill").values
            F[f"k_gt_{key}_d{n}"] = d.reindex(prv, method="ffill").values
        lvl = s / s.shift(1).rolling(26, min_periods=13).mean()
        F[f"k_gt_{key}_lvl"] = lvl.reindex(prv, method="ffill").values
    F.loc[S < "2021-09-01", [c for c in F.columns if "_gt_" in c]] = np.nan

    # ---------------- Wikipedia page views (daily, UTC days) -----------------
    wiki_files = sorted(data.CACHE.glob("wiki_views*.csv"))
    if wiki_files:
        wv = pd.concat([pd.read_csv(f, index_col="date", parse_dates=True) for f in wiki_files], axis=1)
        wv = wv.loc[:, ~wv.columns.duplicated()]
        for page in wv.columns:
            s = np.log(wv[page].clip(lower=1))
            spike = s - s.shift(1).rolling(14, min_periods=7).mean()       # today's log views vs the prior 2 weeks
            key = page.lower().replace("(", "").replace(")", "")
            F[f"k_wiki_{key}"] = spike.reindex(prv - pd.Timedelta(days=1)).values
            F[f"o_wiki_{key}"] = spike.reindex(S - pd.Timedelta(days=1)).values

    # ---------------- liquidity tide (FRED; H.4.1 Wednesday levels published Thursday 16:30) -----------------
    fr = pd.read_csv(data.CACHE / "fred_liquidity.csv", index_col="date", parse_dates=True)
    walcl, tga = fr.WALCL.dropna(), fr.WTREGEN.dropna()
    rrp = fr.RRPONTSYD.dropna() * 1000.0
    weekly = pd.DataFrame({"walcl": walcl, "tga": tga})
    weekly["rrp"] = rrp.reindex(weekly.index, method="ffill")
    weekly["net"] = weekly.walcl - weekly.tga - weekly.rrp.fillna(0)
    weekly.index = weekly.index + pd.Timedelta(days=2)               # Wednesday level, usable from Friday
    for n in (1, 4, 13):
        chg = weekly.net.pct_change(n)
        F[f"k_netliq_chg{n}w"] = chg.reindex(prv, method="ffill").values
    tga_chg = weekly.tga.diff(4)
    F["k_tga_chg4w"] = tga_chg.reindex(prv, method="ffill").values
    F.loc[S < "2003-03-01", [c for c in F.columns if c.startswith("k_netliq") or c == "k_tga_chg4w"]] = np.nan

    # ---------------- markets that close before New York opens, and 24/7 ones -----------------
    def closes(name):
        return data.series(name)["close"]
    for name in ("n225", "hsi", "kospi"):
        c = closes(name)
        r = c.pct_change()
        F[f"o_{name}_ret"] = r.reindex(S).values                 # same calendar date: closed before 09:30 NY
    jpy = closes("usdjpy")
    jpy = jpy.reindex(pd.date_range(jpy.index[0], jpy.index[-1], freq="D")).ffill()
    jr = jpy.pct_change()
    F["o_usdjpy_ret"] = jr.reindex(S - pd.Timedelta(days=1)).values          # yesterday's bar (closes ~ midnight UK)
    F["o_usdjpy_ret5"] = jpy.pct_change(7).reindex(S - pd.Timedelta(days=1)).values
    btc = closes("btc")
    btc.index = pd.to_datetime(btc.index)
    bt = btc.reindex(pd.date_range(btc.index[0], btc.index[-1], freq="D")).ffill()
    # BTC from the UTC close before the previous session to the UTC close before this one (both before the open)
    F["o_btc_since"] = (bt.reindex(S - pd.Timedelta(days=1)).values / bt.reindex(prv - pd.Timedelta(days=1)).values) - 1
    F.loc[S < "2014-10-01", "o_btc_since"] = np.nan
    v = closes("vix")
    v9 = closes("vix9d")
    v3 = closes("vix3m")
    F["k_vix"] = v.reindex(prv).values
    F["k_vix9_vs_vix"] = (v9 / v).reindex(prv).values
    F["k_vix_vs_vix3m"] = (v / v3).reindex(prv).values
    cu, au = closes("copper"), closes("gold")
    ratio = (cu / au).dropna()
    F["k_cu_au_chg20"] = ratio.pct_change(20).reindex(prv, method="ffill").values
    tnx = closes("tnx")
    F["k_tnx_chg1"] = tnx.diff().reindex(prv).values
    F["k_tnx_chg20"] = tnx.diff(20).reindex(prv).values
    # pension rebalancing pressure: QQQ minus TLT month-to-date, as of the previous close
    qq = data.series("qqq")["adj_close"]
    tl = data.series("tlt")["adj_close"]
    mtd = {}
    for name, px in (("q", qq), ("t", tl)):
        me = px.groupby(px.index.year * 100 + px.index.month).transform("first")
        first_prev = px.shift(1)
        start = px.groupby(px.index.year * 100 + px.index.month).transform(lambda s: s.iloc[0])
        mtd[name] = px / px.shift(1).groupby(px.index.year * 100 + px.index.month).transform("first") - 1
    gap = (mtd["q"] - mtd["t"])
    F["k_stock_bond_mtd"] = gap.reindex(prv).values

    # ---------------- the market's own past (controls: what the boring quants trade) -----------------
    c = m.close
    tr_ = (1 + m.r_cc).cumprod()
    for n in (50, 100, 200):
        F[f"k_above_sma{n}"] = (c > c.rolling(n).mean()).astype(float).shift(1).values
    F["k_ret1"] = m.r_cc.shift(1).values
    F["k_ret5"] = (tr_ / tr_.shift(5) - 1).shift(1).values
    F["k_mom252"] = (tr_.shift(21) / tr_.shift(252) - 1).shift(1).values
    vol20 = m.r_cc.rolling(20).std() * np.sqrt(252)
    F["k_vol20"] = vol20.shift(1).values
    F["k_vol_ratio"] = (m.r_cc.rolling(10).std() / m.r_cc.rolling(60).std()).shift(1).values
    F["k_dd_from_high"] = (c / c.rolling(252, min_periods=20).max() - 1).shift(1).values
    F["o_gap"] = m.r_on.values                                   # tonight's gap, known at the open
    F["k_intraday_prev"] = m.r_id.shift(1).values
    F["k_overnight_prev"] = m.r_on.shift(1).values

    F.to_pickle(CACHE)
    return F


if __name__ == "__main__":
    F = build(force=True)
    print(F.shape)
    print(F.loc["2024-04-01":"2024-04-12"].T.head(60))
