"""Round 2 features: Claude's own uncommon cosmic ideas (João, 2026-12-07 00:25 UTC: "test ideas that aren't common
or usually thought about ... come up with new cosmical strategies").

Same conventions as features.py: one row per QQQ session; prefix c_ = known in advance (sky, calendars), k_ = known
at the previous close, o_ = known at the open (day leg only). Daily outside data are by UTC day: o_ uses the UTC day
before the session, k_ the UTC day before the previous session (both complete before the bell).

    from experiments.cosmic import features2
    G = features2.build()
"""
from __future__ import annotations

import math
import warnings

import ephem
import numpy as np
import pandas as pd

from . import data

warnings.filterwarnings("ignore")
CACHE = data.CACHE / "features2.pkl"
NYC = ("40.7128", "-74.0060")
OBLIQUITY = 23.44
PLANETS = {"sun": ephem.Sun, "mercury": ephem.Mercury, "venus": ephem.Venus, "mars": ephem.Mars,
           "jupiter": ephem.Jupiter, "saturn": ephem.Saturn, "uranus": ephem.Uranus, "neptune": ephem.Neptune,
           "pluto": ephem.Pluto}
CHALDEAN = ["saturn", "jupiter", "mars", "sun", "venus", "mercury", "moon"]
DAY_RULER_START = {6: 3, 0: 6, 1: 2, 2: 5, 3: 1, 4: 4, 5: 0}      # pandas weekday -> Chaldean index of hour 1
JD_UNIX0 = 2440587.5


def _jd(ts) -> np.ndarray:
    """Julian dates of naive UTC timestamps."""
    ts = pd.DatetimeIndex(ts).as_unit("ns")              # pandas may hold microseconds: pin the unit
    return JD_UNIX0 + ts.asi8 / 86_400e9


def _ecl(body, d):
    b = body(d)
    e = ephem.Ecliptic(ephem.Equatorial(b.ra, b.dec, epoch=d), epoch=d)
    return math.degrees(e.lon), math.degrees(e.lat), math.degrees(b.dec)


def _ny(day: pd.Timestamp, hh: int, mm: int) -> pd.Timestamp:
    return pd.Timestamp(day.year, day.month, day.day, hh, mm, tz="America/New_York").tz_convert("UTC").tz_localize(None)


def _wrap(x):
    return (np.asarray(x) + 180.0) % 360.0 - 180.0


def daily_sky(start="1998-11-01", end="2027-02-28") -> pd.DataFrame:
    """Geocentric ecliptic longitude, latitude and declination of the Sun..Pluto at 0h UTC each day."""
    days = pd.date_range(start, end, freq="D")
    rows = []
    for d in days:
        ed = ephem.Date(d.to_pydatetime())
        r = {}
        for name, cls in PLANETS.items():
            lon, lat, dec = _ecl(cls, ed)
            r[f"lon_{name}"], r[f"dec_{name}"] = lon, dec
        rows.append(r)
    return pd.DataFrame(rows, index=days)


def moon_hourly(start="1998-12-01", end="2027-01-31") -> pd.DataFrame:
    hours = pd.date_range(start, end, freq="h")
    lon, dec = np.empty(len(hours)), np.empty(len(hours))
    for i, h in enumerate(hours):
        lon[i], _, dec[i] = _ecl(ephem.Moon, ephem.Date(h.to_pydatetime()))
    return pd.DataFrame({"lon": lon, "dec": dec}, index=hours)


def _crossings(t: np.ndarray, y: np.ndarray, levels_step: float, offset: float) -> np.ndarray:
    """Times where the increasing series y crosses offset + n*levels_step (linear interpolation)."""
    k = np.floor((y - offset) / levels_step)
    idx = np.where(np.diff(k) != 0)[0]
    target = offset + levels_step * k[idx + 1]
    frac = (target - y[idx]) / (y[idx + 1] - y[idx])
    return t[idx] + frac * (t[idx + 1] - t[idx])


def void_of_course(moon: pd.DataFrame, sky: pd.DataFrame):
    """Void-of-course Moon intervals [start, end) in JD: from the Moon's last exact major aspect (0/60/90/120/180)
    to any of the Sun..Pluto until it leaves its sign."""
    t = _jd(moon.index)
    m = np.unwrap(np.radians(moon.lon.to_numpy()))
    m = np.degrees(m)
    tday = _jd(sky.index)
    aspects = []
    for name in PLANETS:
        p = np.degrees(np.unwrap(np.radians(sky[f"lon_{name}"].to_numpy())))
        p_h = np.interp(t, tday, p)
        rel = m - p_h                                      # increasing: the Moon outruns every planet
        for a in (0, 60, 90, 120, 180, 240, 270, 300):
            aspects.append(_crossings(t, rel, 360.0, a))
    aspects = np.sort(np.concatenate(aspects))
    ingress = _crossings(t, m, 30.0, 0.0)
    starts, ends = [], []
    for n in range(1, len(ingress)):
        i = np.searchsorted(aspects, ingress[n]) - 1
        last = aspects[i] if i >= 0 else ingress[n - 1]
        starts.append(max(last, ingress[n - 1]))
        ends.append(ingress[n])
    return np.array(starts), np.array(ends)


def _in_intervals(x: np.ndarray, starts: np.ndarray, ends: np.ndarray) -> np.ndarray:
    i = np.searchsorted(starts, x, side="right") - 1
    ok = i >= 0
    out = np.zeros(len(x), dtype=bool)
    out[ok] = x[ok] < ends[i[ok]]
    return out


def _overlap(a0, a1, starts, ends) -> np.ndarray:
    """Share of each [a0, a1] covered by the intervals."""
    out = np.zeros(len(a0))
    for j, (x0, x1) in enumerate(zip(a0, a1)):
        lo = np.searchsorted(ends, x0)
        hi = np.searchsorted(starts, x1)
        cov = 0.0
        for k in range(lo, hi):
            cov += max(0.0, min(x1, ends[k]) - max(x0, starts[k]))
        out[j] = cov / (x1 - x0)
    return out


def bradley(sky: pd.DataFrame) -> pd.Series:
    """A Bradley-style siderograph (after Donald Bradley, 1948): harmonious aspects (sextile, trine) add, hard ones
    (square, opposition) subtract, conjunctions take the sign of the pair (Venus/Jupiter +, Mars/Saturn -), each
    weighted by closeness inside a 15 degree orb; the slow pairs (Jupiter..Pluto) count four times, and the
    declinations of Venus and Mars are added."""
    names = ["mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto"]
    slow = {"jupiter", "saturn", "uranus", "neptune", "pluto"}
    good, bad = {"venus", "jupiter"}, {"mars", "saturn"}
    total = np.zeros(len(sky))
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            sep = np.abs(_wrap(sky[f"lon_{a}"] - sky[f"lon_{b}"]))
            pair = {a, b}
            conj = 1.0 if (pair & good and not pair & bad) else (-1.0 if (pair & bad and not pair & good) else 0.0)
            v = np.zeros(len(sky))
            for asp, val in ((0, conj), (60, 1.0), (90, -1.0), (120, 1.0), (180, -1.0)):
                w = np.clip(1 - np.abs(sep - asp) / 15.0, 0, None)
                v += val * w
            total += v * (4.0 if pair <= slow else 1.0)
    total += (sky.dec_venus + sky.dec_mars) / OBLIQUITY
    return pd.Series(total, index=sky.index)


def tide_accel(obs_time_utc: pd.Timestamp) -> float:
    """Vertical tidal acceleration at New York (degree-2 Moon + Sun), in microgal; positive = lifted."""
    obs = ephem.Observer()
    obs.lat, obs.lon = NYC
    obs.pressure = 0
    obs.date = ephem.Date(obs_time_utc.to_pydatetime())
    g = 0.0
    for body, gm in ((ephem.Moon(), 4.9048695e12), (ephem.Sun(), 1.32712440018e20)):
        body.compute(obs)
        r = body.earth_distance * 1.495978707e11
        z = math.pi / 2 - float(body.alt)
        g += gm * 6.371e6 / r ** 3 * (3 * math.cos(z) ** 2 - 1)
    return g * 1e8                                         # m/s^2 -> microgal


def build(force: bool = False) -> pd.DataFrame:
    if CACHE.exists() and not force:
        return pd.read_pickle(CACHE)
    from pyluach import dates as hdates

    m = data.market()
    S = m.index
    G = pd.DataFrame(index=S)
    prv = pd.Series(S.to_series().shift(1).values, index=S)
    prv.iloc[0] = S[0] - pd.Timedelta(days=1)
    t_open = pd.DatetimeIndex([_ny(d, 9, 30) for d in S])
    t_close = pd.DatetimeIndex([_ny(d, 16, 0) for d in S])
    jd_open, jd_close = _jd(t_open), _jd(t_close)

    sky = daily_sky()
    moon = moon_hourly()
    noon = pd.DatetimeIndex([_ny(d, 12, 0) for d in S])
    sky_s = sky.reindex(noon.normalize())                  # 0h UTC of the session day, close enough for slow bodies
    sky_s.index = S
    moon_noon = moon.lon.reindex(noon.floor("h")).to_numpy()
    moon_dec_noon = moon.dec.reindex(noon.floor("h")).to_numpy()

    # ---------- void-of-course Moon ----------
    v0, v1 = void_of_course(moon, sky)
    G["c_voc_open"] = _in_intervals(jd_open, v0, v1).astype(int)
    G["c_voc_close"] = _in_intervals(jd_close, v0, v1).astype(int)
    G["c_voc_share"] = _overlap(jd_open, jd_close, v0, v1)
    jd_prev_close = np.concatenate([[jd_open[0] - 0.73], jd_close[:-1]])
    G["c_voc_night_share"] = _overlap(jd_prev_close, jd_open, v0, v1)

    # ---------- Moon in the Via Combusta, the Demon Star, out-of-bounds bodies ----------
    G["c_via_combusta"] = ((moon_noon >= 195) & (moon_noon < 225)).astype(int)
    algol_lon = 56.17 + (S.year - 2000) * 50.3 / 3600
    G["c_moon_on_algol"] = (np.abs(_wrap(moon_noon - algol_lon)) < 7).astype(int)
    P_ALGOL, E_ALGOL = 2.8673043, 2445641.5135
    n0 = np.floor((jd_open - E_ALGOL) / P_ALGOL)
    nearest = np.minimum(np.abs(E_ALGOL + n0 * P_ALGOL - jd_open), np.abs(E_ALGOL + (n0 + 1) * P_ALGOL - jd_open))
    G["c_algol_dim_open"] = (nearest < 5 / 24).astype(int)
    mins_in = np.zeros(len(S), dtype=int)
    for k in (0, 1):
        tm = E_ALGOL + (n0 + k) * P_ALGOL
        mins_in |= ((tm >= jd_open) & (tm <= jd_close)).astype(int)
    G["c_algol_min_session"] = mins_in
    G["c_oob_moon"] = (np.abs(moon_dec_noon) > OBLIQUITY).astype(int)
    for p in ("mercury", "venus", "mars"):
        G[f"c_oob_{p}"] = (sky_s[f"dec_{p}"].abs() > OBLIQUITY).astype(int).values

    # ---------- planetary stations ----------
    for p in ("mercury", "venus", "mars", "jupiter", "saturn"):
        speed = _wrap(sky[f"lon_{p}"].diff().shift(-1))
        station = (np.sign(speed) != np.sign(pd.Series(speed).shift(1))).astype(int)
        st_days = sky.index[station.to_numpy() == 1]
        flag = np.zeros(len(S), dtype=int)
        for d in st_days:
            i = S.searchsorted(d)
            flag[max(i - 1, 0):min(i + 2, len(S))] = 1
        G[f"c_station_{p}"] = flag
    G["c_station_any"] = G[[f"c_station_{p}" for p in ("mercury", "venus", "mars", "jupiter", "saturn")]].max(axis=1)

    # ---------- Bradley-style siderograph ----------
    br = bradley(sky)
    br_s = br.reindex(noon.normalize()).to_numpy()
    G["c_bradley"] = br_s
    G["c_bradley_rising"] = (br.shift(-3) - br.shift(3)).reindex(noon.normalize()).gt(0).astype(int).values
    sm = br.rolling(9, center=True).mean()
    turn = ((sm > sm.shift(1)) & (sm > sm.shift(-1))) | ((sm < sm.shift(1)) & (sm < sm.shift(-1)))
    big = turn & ((sm - sm.rolling(41, center=True).mean()).abs() > sm.rolling(365, center=True, min_periods=100).std() * 0.5)
    for col, tt in (("c_bradley_turn", turn), ("c_bradley_big_turn", big)):
        flag = np.zeros(len(S), dtype=int)
        for d in sky.index[tt.to_numpy()]:
            i = S.searchsorted(d)
            flag[max(i - 2, 0):min(i + 3, len(S))] = 1
        G[col] = flag

    # ---------- Venus, the Maya war star; the planets' parade; eclipse seasons ----------
    el_v = pd.Series(_wrap(sky.lon_venus - sky.lon_sun), index=sky.index)
    G["c_venus_morning_star"] = (el_v.reindex(noon.normalize()).to_numpy() < 0).astype(int)
    inf_conj = sky.index[1:][(el_v.to_numpy()[:-1] > 0) & (el_v.to_numpy()[1:] <= 0)]
    flag = np.zeros(len(S), dtype=int)
    for d in inf_conj:                                     # reborn as the morning star: the Maya's war omen
        i0, i1 = S.searchsorted(d + pd.Timedelta(days=3)), S.searchsorted(d + pd.Timedelta(days=24))
        flag[i0:i1] = 1
    G["c_venus_heliacal_rise"] = flag
    n_vis = np.zeros(len(S))
    for p in ("mercury", "venus", "mars", "jupiter", "saturn"):
        el = _wrap(sky_s[f"lon_{p}"].to_numpy() - sky_s.lon_sun.to_numpy())
        n_vis += (el > (18 if p == "mercury" else 15)).astype(int)
    G["c_evening_planets"] = n_vis
    jd_noon = _jd(noon)
    node = (125.04452 - 1934.136261 * (jd_noon - 2451545.0) / 36525.0) % 360
    sun_s = sky_s.lon_sun.to_numpy()
    G["c_eclipse_season"] = (np.minimum(np.abs(_wrap(sun_s - node)), np.abs(_wrap(sun_s - node - 180))) < 15.5).astype(int)

    # ---------- the Sun's turning points and the sky's calendar ----------
    def sun_cross(target_lons, before, after):
        lon = sky.lon_sun.to_numpy()
        days = []
        for tl in target_lons:
            d = _wrap(lon - tl)
            days += list(sky.index[1:][(d[:-1] < 0) & (d[1:] >= 0)])
        flag = np.zeros(len(S), dtype=int)
        for d in days:
            i = S.searchsorted(d)
            flag[max(i - before, 0):min(i + after + 1, len(S))] = 1
        return flag
    G["c_cross_quarter_3"] = sun_cross([315, 45, 135, 225], 3, 3)
    G["c_cross_quarter_1"] = sun_cross([315, 45, 135, 225], 1, 1)
    G["c_meteor_peak"] = sun_cross([283.15, 32.32, 45.5, 140.0, 195.4, 208.0, 235.27, 262.2, 270.7], 1, 1)

    # ---------- New York's sky at the bell: Moon, galactic centre, sidereal time, Manhattanhenge, planetary hours, tide ----------
    obs = ephem.Observer()
    obs.lat, obs.lon = NYC
    obs.pressure = 0
    gc = ephem.FixedBody()
    gc._ra, gc._dec, gc._epoch = ephem.hours("17:45:40"), ephem.degrees("-29:00:28"), ephem.J2000
    moon_alt_open, moon_alt_close, moon_culm, gc_alt, lst_open, hour_open, hour_close, tide_open, tide_rng = ([] for _ in range(9))
    henge = []
    for d, to, tc in zip(S, t_open, t_close):
        obs.date = ephem.Date(to.to_pydatetime())
        mo = ephem.Moon(obs)
        moon_alt_open.append(math.degrees(mo.alt))
        gc.compute(obs)
        gc_alt.append(math.degrees(gc.alt))
        lst_open.append(float(obs.sidereal_time()) * 12 / math.pi)
        obs.date = ephem.Date(tc.to_pydatetime())
        moon_alt_close.append(math.degrees(ephem.Moon(obs).alt))
        obs.date = ephem.Date(to.to_pydatetime())
        try:
            transit = obs.next_transit(ephem.Moon())
            moon_culm.append(int(transit.datetime() <= tc.to_pydatetime()))
        except Exception:
            moon_culm.append(0)
        # sunrise/sunset of the day (New York), for planetary hours and the Manhattan grid
        obs.horizon = "-0:34"
        obs.date = ephem.Date(_ny(d, 0, 1).to_pydatetime())
        sun = ephem.Sun()
        rise = obs.next_rising(sun)
        sun.compute(obs); obs.date = rise; sun.compute(obs); az_rise = math.degrees(sun.az)
        sett = obs.next_setting(sun, start=rise)
        obs.date = sett; sun.compute(obs); az_set = math.degrees(sun.az)
        obs.horizon = "0"
        henge.append(int(abs(az_set - 299.3) < 0.3 or abs(az_rise - 119.3) < 0.3))
        hr = (sett - rise) / 12.0
        start = DAY_RULER_START[d.dayofweek]
        for t_bell, out in ((to, hour_open), (tc, hour_close)):
            k = int((ephem.Date(t_bell.to_pydatetime()) - rise) // hr)
            out.append(CHALDEAN[(start + k) % 7])
        tide_open.append(tide_accel(to))
        samples = [tide_accel(to + pd.Timedelta(minutes=30 * j)) for j in range(0, 14, 2)]
        tide_rng.append(max(samples) - min(samples))
    G["c_moon_up_open"] = (np.array(moon_alt_open) > 0).astype(int)
    G["c_moon_high_open"] = (np.array(moon_alt_open) > 40).astype(int)
    G["c_moon_up_close"] = (np.array(moon_alt_close) > 0).astype(int)
    G["c_moon_culminates_in_session"] = moon_culm
    G["c_galactic_centre_up_open"] = (np.array(gc_alt) > 0).astype(int)
    lst = np.array(lst_open)
    G["c_lst_open"] = lst
    G["c_lst_13_5_open"] = (np.abs(((lst - 13.5 + 12) % 24) - 12) < 1.0).astype(int)
    G["c_manhattanhenge"] = henge
    G["c_hour_open"] = hour_open
    G["c_hour_close"] = hour_close
    G["c_tide_open"] = tide_open
    G["c_tide_range"] = tide_rng

    # ---------- the solar rotation (Carrington) ----------
    cr = 1690 + (jd_noon - 2444235.34) / 27.2753
    G["c_carrington_phase"] = cr - np.floor(cr)

    # ---------- natal charts: the Nasdaq (1971-02-08) and QQQ (1999-03-10 09:30 ET) ----------
    for tag, born in (("nasdaq", pd.Timestamp("1971-02-08 17:00")), ("qqq", pd.Timestamp("1999-03-10 14:30"))):
        ed = ephem.Date(born.to_pydatetime())
        n_sun, _, _ = _ecl(ephem.Sun, ed)
        n_moon, _, _ = _ecl(ephem.Moon, ed)
        G[f"c_{tag}_moon_on_sun"] = (np.abs(_wrap(moon_noon - n_sun)) < 6.5).astype(int)
        G[f"c_{tag}_moon_opp_sun"] = (np.abs(_wrap(moon_noon - n_sun - 180)) < 6.5).astype(int)
        G[f"c_{tag}_lunar_return"] = (np.abs(_wrap(moon_noon - n_moon)) < 6.5).astype(int)
        G[f"c_{tag}_solar_return"] = (np.abs(_wrap(sun_s - n_sun)) < 2.5).astype(int)
        def aspect_to(lon, kinds, orb):
            return np.max([np.abs(_wrap(lon - n_sun - k)) < orb for k in kinds], axis=0).astype(int)
        G[f"c_{tag}_mars_hard_sun"] = aspect_to(sky_s.lon_mars.to_numpy(), (0, 90, 180, 270), 2.0)
        G[f"c_{tag}_jupiter_soft_sun"] = aspect_to(sky_s.lon_jupiter.to_numpy(), (0, 60, 120, 240, 300), 2.0)
        G[f"c_{tag}_saturn_hard_sun"] = aspect_to(sky_s.lon_saturn.to_numpy(), (0, 90, 180, 270), 2.0)
        days = (S - born.normalize()).days.to_numpy()
        for name, per in (("physical", 23), ("emotional", 28), ("intellectual", 33)):
            G[f"c_{tag}_bio_{name}"] = np.sin(2 * np.pi * days / per)
            G[f"c_{tag}_bio_{name}_critical"] = (np.sign(np.sin(2 * np.pi * days / per))
                                                 != np.sign(np.sin(2 * np.pi * (days + 1) / per))).astype(int)

    # ---------- Gann: anniversaries of the year's high and low, planetary price lines ----------
    close = m.close
    for kind, fn in (("high", "idxmax"), ("low", "idxmin")):
        piv = close.rolling(252, min_periods=200).apply(lambda w: len(w) - 1 - getattr(w.reset_index(drop=True), fn)(), raw=False)
        # piv = sessions since the pivot, as of each close; use the previous close's value
        piv_date = pd.Series([S[i - int(v)] if not np.isnan(v) else pd.NaT for i, v in enumerate(piv.to_numpy())], index=S).shift(1)
        cal = (S.to_series() - piv_date).dt.days
        G[f"k_gann_{kind}_anniv"] = cal.apply(lambda x: np.nan if pd.isna(x) else int(any(abs(x - a) <= 2 for a in (90, 120, 144, 180, 240, 270, 360)))).values
    p_prev = close.shift(1).to_numpy() % 360
    for p in ("sun", "mars", "jupiter", "saturn", "uranus"):
        G[f"k_gann_line_{p}"] = np.where(np.isnan(p_prev), np.nan, (np.abs(_wrap(p_prev - sky_s[f"lon_{p}"].to_numpy())) < 3).astype(float))

    # ---------- calendars: the Chinese almanac, the Maya count, the Shmita ----------
    jdn = np.floor(_jd(S) + 0.5).astype(int)
    stem, branch = (jdn + 9) % 10, (jdn + 1) % 12           # 2000-01-01 = wu-wu (stem 4, branch 6)
    G["c_cn_stem"], G["c_cn_branch"] = stem, branch
    lichun = sun_s >= 315
    cn_year = np.where((S.month == 1) | ((S.month == 2) & ~lichun & (S.day < 10)), S.year - 1, S.year)
    year_branch = (cn_year - 4) % 12
    G["c_cn_clash_day"] = (branch == (year_branch + 6) % 12).astype(int)
    month_idx = np.floor(((sun_s - 315) % 360) / 30).astype(int)
    month_branch = (2 + month_idx) % 12
    G["c_cn_officer"] = (branch - month_branch) % 12        # 0 establish ... 6 destruction, 7 danger, 8 success, 10 open
    G["c_maya_number"] = ((jdn - 2456283 + 3) % 13) + 1      # 2012-12-21 = 4 Ajaw, 3 K'ank'in (GMT 584283)
    G["c_maya_sign"] = ((jdn - 2456283 + 19) % 20) + 1       # 1 Imix .. 6 Kimi .. 20 Ajaw
    G["c_maya_wayeb"] = (((jdn - 2456283 + 263) % 365) >= 360).astype(int)
    heb = [hdates.GregorianDate(d.year, d.month, d.day).to_heb() for d in S]
    G["c_shmita_year"] = np.array([h.year % 7 == 0 for h in heb], dtype=int)
    elul29 = [d for d, h in zip(S, heb) if h.year % 7 == 0 and h.month == 6 and h.day >= 26]
    flag = np.zeros(len(S), dtype=int)
    for d in elul29:
        i = S.searchsorted(d)
        flag[max(i - 2, 0):min(i + 4, len(S))] = 1
    G["c_shmita_elul29"] = flag

    # ---------- outside data ----------
    def by_utc_day(series: pd.Series, lag_days: int = 1, ref=None):
        ref = S if ref is None else ref
        return series.reindex(pd.DatetimeIndex(ref) - pd.Timedelta(days=lag_days)).to_numpy()

    # solar wind (NASA OMNI): the speed, the southward field, the push on the magnetosphere, the ring current, sectors
    sw = pd.read_csv(data.CACHE / "solar_wind_omni.csv", index_col="date", parse_dates=True)
    sw.loc[sw.ae_max >= 9999, "ae_max"] = np.nan
    sw = sw.reindex(pd.date_range(sw.index[0], sw.index[-1], freq="D"))
    pol = np.sign(sw.away_h - sw.toward_h).where((sw.away_h + sw.toward_h) >= 6)
    boundary = (pol != pol.shift(1)) & pol.notna() & pol.shift(1).notna()
    for av, ref in (("o", S), ("k", prv)):
        G[f"{av}_sw_speed"] = by_utc_day(sw.v_mean, 1, ref)
        G[f"{av}_sw_bz_min"] = by_utc_day(sw.bz_min, 1, ref)
        G[f"{av}_sw_pressure_max"] = by_utc_day(sw.p_max, 1, ref)
        G[f"{av}_sw_dst_min"] = by_utc_day(sw.dst_min, 1, ref)
        G[f"{av}_sw_ae_max"] = by_utc_day(sw.ae_max, 1, ref)
        G[f"{av}_sw_away"] = by_utc_day(pol, 1, ref)
        G[f"{av}_sw_boundary"] = by_utc_day(boundary.astype(float).where(pol.notna()), 1, ref)

    # cosmic rays (Oulu neutron monitor): Forbush decreases and the galactic flux
    cr_ = pd.read_csv(data.CACHE / "cosmic_rays_oulu.csv", index_col="date", parse_dates=True).oulu
    cr_ = cr_.reindex(pd.date_range(cr_.index[0], cr_.index[-1], freq="D")).interpolate(limit=3)
    forbush = cr_ / cr_.rolling(27, min_periods=20).mean().shift(1) - 1
    G["k_cr_forbush"] = by_utc_day(forbush, 1, prv)
    G["k_cr_vs_year"] = by_utc_day(cr_ / cr_.rolling(365, min_periods=300).mean() - 1, 1, prv)
    G["k_cr_change_7d"] = by_utc_day(cr_ / cr_.shift(7) - 1, 1, prv)

    # Earth's spin (IERS, used 30 days late: the combined series is published with a lag)
    eo = pd.read_csv(data.CACHE / "earth_rotation_iers.csv", index_col="date", parse_dates=True)
    lod = eo.lod_ms
    G["k_lod_anom"] = by_utc_day(lod.rolling(30).mean() - lod.rolling(365).mean(), 30, prv)
    G["k_lod_trend"] = by_utc_day(lod.rolling(30).mean() - lod.rolling(30).mean().shift(90), 30, prv)
    cx, cy = eo.x - eo.x.rolling(730, min_periods=400).mean(), eo.y - eo.y.rolling(730, min_periods=400).mean()
    G["k_chandler_phase"] = by_utc_day(np.degrees(np.arctan2(cy, cx)) % 360, 30, prv)

    # earthquakes (USGS, M6+)
    eq = pd.read_csv(data.CACHE / "earthquakes_m6_usgs.csv", parse_dates=["time_utc"])
    eq["day"] = eq.time_utc.dt.normalize()
    eq["energy"] = 10 ** (1.5 * eq.mag)
    chip = eq.lat.between(20, 46) & eq.lon.between(118, 146)
    days = pd.date_range("1998-12-01", "2026-12-31", freq="D")
    big7 = eq[eq.mag >= 7].groupby("day").size().reindex(days, fill_value=0)
    chip65 = eq[chip & (eq.mag >= 6.5)].groupby("day").size().reindex(days, fill_value=0)
    cnt = eq.groupby("day").size().reindex(days, fill_value=0)
    energy = eq.groupby("day").energy.sum().reindex(days, fill_value=0)
    for av, ref in (("o", S), ("k", prv)):
        G[f"{av}_quake_m7"] = by_utc_day(big7.rolling(2).max(), 1, ref)
        G[f"{av}_quake_chipbelt"] = by_utc_day(chip65.rolling(3).max(), 1, ref)
    G["k_quake_busy_week"] = by_utc_day(cnt.rolling(7).sum() / cnt.rolling(365).sum() * 52 - 1, 1, prv)
    G["k_quake_energy_3d"] = by_utc_day(np.log10(energy.rolling(3).sum() + 1), 1, prv)

    # asteroid near-misses (JPL), only rocks discovered in an earlier year (announced ahead)
    ca = pd.read_csv(data.CACHE / "asteroid_close_approaches_jpl.csv", parse_dates=["time_utc"])
    yr = pd.to_numeric(ca.des_year, errors="coerce")
    ca = ca[yr.isna() | (yr < ca.time_utc.dt.year)]
    ca["day"] = ca.time_utc.dt.normalize()
    big = ca[(ca.h <= 22) & (ca.dist_ld <= 20)].day
    inside = ca[ca.dist_ld <= 1].day
    near10 = ca[ca.dist_ld <= 10].groupby("day").size().reindex(days, fill_value=0).rolling(7, center=True, min_periods=1).sum()
    G["c_asteroid_big_pass"] = _within_after(S, big, 0, 2)
    G["c_asteroid_inside_moon"] = _within_after(S, inside, 0, 1)
    G["c_asteroid_busy_week"] = (near10.reindex(S).to_numpy() >= 2).astype(int)

    # New York's air: pressure swings (migraine weather) and smoke; rain fade on the Chicago-New Jersey microwave path
    om = pd.read_csv(data.CACHE / "openmeteo_round2.csv", index_col="date", parse_dates=True)
    p9 = om.p9
    G["o_pressure_change_24h"] = (p9 - p9.shift(1)).reindex(S).to_numpy()
    G["o_pressure_vs_30d"] = (p9 - p9.rolling(30, min_periods=20).mean().shift(1)).reindex(S).to_numpy()
    p16 = om.p16
    G["k_pressure_change_24h"] = (p16 - p16.shift(1)).reindex(prv).to_numpy()
    G["o_pm25_morning"] = om.pm25_morning.reindex(S).to_numpy()
    G["k_pm25_day"] = om.pm25_day.reindex(prv).to_numpy()
    G["o_corridor_rain_morning_max"] = om.cor_mmax.reindex(S).to_numpy()
    G["k_corridor_rain_session_max"] = om.cor_smax.reindex(prv).to_numpy()
    G["k_corridor_rain_session_hours"] = om.cor_s25.reindex(prv).to_numpy()

    G.to_pickle(CACHE)
    return G


def _within_after(sessions: pd.DatetimeIndex, events, before: int, after: int) -> np.ndarray:
    flag = np.zeros(len(sessions), dtype=int)
    for d in pd.to_datetime(pd.Series(list(events)).drop_duplicates()):
        i = sessions.searchsorted(d)
        if i < len(sessions):
            flag[max(i - before, 0):min(i + after + 1, len(sessions))] = 1
    return flag


if __name__ == "__main__":
    G = build(force=True)
    print(G.shape)
    print(G.describe().T.round(3).to_string())
