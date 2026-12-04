"""The news block: what the world's press was covering about each country, measured at the time.

Source: GDELT 1.0, machine-coded events from news articles, 1979 to today. Every event has a type from
the CAMEO taxonomy (protest, assault, mass violence, aid, cooperation...), the countries involved, a
Goldstein score (how much the event moves a country towards peace or conflict, -10..+10) and how many
articles covered it. Importance is the coverage at the time (the number of articles), never a judgement
made later: a hindsight ranking would leak the future into the past.

Per country and year (January to October, so the year's value is known when the forecast is made):
  news_attention  the country's share of all the world's event coverage (log)
  news_conflict   share of its coverage that is material conflict (fighting, assaults, coercion)
  news_protest    share that is protest
  news_coop       share that is material cooperation (aid, deals, help)
  news_tone       article-weighted Goldstein score of its events
World-level: the same shares and tone over all events. Shares, not counts: GDELT's source base grew a
hundredfold since 1979, so raw counts would mostly measure GDELT.

1979 to March 2013 come from GDELT's reduced master file (every event). From April 2013 the daily files
are huge, so four days a month are read (the 1st, 8th, 15th and 22nd): about 40 days per year per country.
"""
from __future__ import annotations

import io
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from .fetch import RAW

GD = RAW / "gdelt"
OUT = Path(__file__).resolve().parent / "data" / "news.csv.gz"
MASTER = "GDELT.MASTERREDUCEDV2.1979-2013.zip"
DAILY = "http://data.gdeltproject.org/events/{}.export.CSV.zip"
SAMPLE_DAYS = (1, 8, 15, 22)
MONTHS = range(1, 11)               # Jan-Oct
FIX = {"ROM": "ROU", "TMP": "TLS", "KOS": "XKX", "GZS": "PSE", "WSB": "PSE"}
COLS = ["arts", "q1", "q2", "q3", "q4", "protest", "gold"]


def _country(code: pd.Series) -> pd.Series:
    c = code.fillna("").astype(str).str[:3]
    return c.replace(FIX)


def _agg(df: pd.DataFrame, year: pd.Series, src: pd.Series, tgt: pd.Series) -> pd.DataFrame:
    """Article-weighted sums per (year, country); an event counts once for each country it involves."""
    arts = df["arts"].astype(float)
    base = pd.DataFrame({
        "year": year.values,
        "arts": arts.values,
        "q1": arts.where(df["quad"] == 1, 0).values,
        "q2": arts.where(df["quad"] == 2, 0).values,
        "q3": arts.where(df["quad"] == 3, 0).values,
        "q4": arts.where(df["quad"] == 4, 0).values,
        "protest": arts.where(df["root"] == 14, 0).values,
        "gold": (arts * df["gold"].astype(float)).values,
    })
    a = base.assign(iso3=src.values)
    b = base.assign(iso3=tgt.values)[(tgt.values != src.values)]
    world = base.groupby("year")[COLS].sum().assign(iso3="WLD").reset_index()
    both = pd.concat([a, b])
    both = both[both["iso3"].str.len() == 3]
    per = both.groupby(["year", "iso3"])[COLS].sum().reset_index()
    return pd.concat([per, world], ignore_index=True)


def master(chunksize: int = 4_000_000) -> pd.DataFrame:
    """Every event 1979 to March 2013, Jan-Oct of each year."""
    z = zipfile.ZipFile(GD / MASTER)
    parts = []
    with z.open(z.namelist()[0]) as f:
        rd = pd.read_csv(io.TextIOWrapper(f, encoding="latin-1"), sep="\t",
                         usecols=["Date", "Source", "Target", "CAMEOCode", "NumArts", "QuadClass", "Goldstein"],
                         dtype={"Date": np.int64, "Source": str, "Target": str, "CAMEOCode": str,
                                "NumArts": float, "QuadClass": float, "Goldstein": float},
                         chunksize=chunksize, on_bad_lines="skip")
        for i, ch in enumerate(rd):
            month = (ch["Date"] // 100) % 100
            ch = ch[month.isin(MONTHS)]
            df = pd.DataFrame({"arts": ch["NumArts"], "quad": ch["QuadClass"],
                               "root": pd.to_numeric(ch["CAMEOCode"].str[:2], errors="coerce"),
                               "gold": ch["Goldstein"]})
            parts.append(_agg(df, ch["Date"] // 10000, _country(ch["Source"]), _country(ch["Target"])))
            print(f"  master chunk {i}: through {ch['Date'].max() if len(ch) else '-'}", flush=True)
    out = pd.concat(parts).groupby(["year", "iso3"])[COLS].sum().reset_index()
    out["days"] = np.nan
    return out


def _day(datestr: str):
    """Download one daily export file, aggregate it, delete it."""
    for attempt in range(4):
        try:
            r = requests.get(DAILY.format(datestr), timeout=120)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            break
        except requests.RequestException:
            time.sleep(3 * (attempt + 1))
    else:
        return None
    z = zipfile.ZipFile(io.BytesIO(r.content))
    with z.open(z.namelist()[0]) as f:
        d = pd.read_csv(f, sep="\t", header=None, usecols=[7, 17, 28, 29, 30, 33], encoding="latin-1",
                        dtype={7: str, 17: str}, on_bad_lines="skip", low_memory=False)
    d.columns = ["a1", "a2", "root", "quad", "gold", "arts"]
    df = pd.DataFrame({"arts": pd.to_numeric(d["arts"], errors="coerce").fillna(0),
                       "quad": pd.to_numeric(d["quad"], errors="coerce"),
                       "root": pd.to_numeric(d["root"], errors="coerce"),
                       "gold": pd.to_numeric(d["gold"], errors="coerce").fillna(0)})
    year = pd.Series(np.full(len(d), int(datestr[:4])))
    return _agg(df, year, _country(d["a1"]), _country(d["a2"]))


def daily(first_year: int = 2013, last_year: int = 2026, workers: int = 3) -> pd.DataFrame:
    dates = [f"{y}{m:02d}{d:02d}" for y in range(first_year, last_year + 1) for m in MONTHS
             for d in SAMPLE_DAYS if (y, m) >= (2013, 4)]
    today = pd.Timestamp.utcnow().strftime("%Y%m%d")
    dates = [d for d in dates if d < today]
    parts, ndays = [], {}
    with ProcessPoolExecutor(workers) as ex:
        for ds, res in zip(dates, ex.map(_day, dates)):
            if res is None:
                print(f"  {ds}: missing", flush=True)
                continue
            parts.append(res)
            ndays[int(ds[:4])] = ndays.get(int(ds[:4]), 0) + 1
            if ds.endswith("0122"):
                print(f"  daily through {ds}", flush=True)
    out = pd.concat(parts).groupby(["year", "iso3"])[COLS].sum().reset_index()
    out["days"] = out["year"].map(ndays)
    return out


def build() -> pd.DataFrame:
    t = time.time()
    m = master()
    print(f"master done ({time.time() - t:.0f}s)", flush=True)
    d = daily()
    print(f"daily done ({time.time() - t:.0f}s)", flush=True)
    # 2013: the master holds Jan-Mar, the sample Apr-Oct. Scale the sample to its share of the year's days
    # so the two add up as if both were complete (shares are unaffected; only attention's weights are).
    d13 = d[d["year"] == 2013].copy()
    full13 = 7 * 30 / d13["days"].iloc[0] if len(d13) else 0
    d13[COLS] = d13[COLS] * full13
    m13 = m[m["year"] == 2013]
    y13 = pd.concat([m13, d13]).groupby(["year", "iso3"])[COLS].sum().reset_index()
    allp = pd.concat([m[m["year"] < 2013], y13, d[d["year"] > 2013]], ignore_index=True)
    allp = allp.drop(columns=["days"], errors="ignore")
    OUT.parent.mkdir(exist_ok=True)
    allp.to_csv(OUT, index=False, float_format="%.6g")
    print(f"news: {len(allp)} country-years -> {OUT}")
    return allp


def features(news: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(country-year news indicators, world-year news series)."""
    n = pd.read_csv(OUT) if news is None else news
    w = n[n["iso3"] == "WLD"].set_index("year")
    c = n[n["iso3"] != "WLD"].copy()
    tot = c["arts"].clip(lower=1)
    c["news_attention"] = 1000 * c["arts"] / c["year"].map(w["arts"])      # per mille of world coverage
    c["news_conflict"] = 100 * c["q4"] / tot
    c["news_protest"] = 100 * c["protest"] / tot
    c["news_coop"] = 100 * c["q2"] / tot
    c["news_tone"] = c["gold"] / tot
    small = c["arts"] < 30                                                    # too few articles to read
    c.loc[small, ["news_conflict", "news_protest", "news_coop", "news_tone"]] = np.nan
    ww = pd.DataFrame({"news_conflict_world": 100 * w["q4"] / w["arts"],
                       "news_protest_world": 100 * w["protest"] / w["arts"],
                       "news_tone_world": w["gold"] / w["arts"]})
    cols = ["news_attention", "news_conflict", "news_protest", "news_coop", "news_tone"]
    return c.set_index(["iso3", "year"])[cols], ww


if __name__ == "__main__":
    build()
