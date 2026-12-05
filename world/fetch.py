"""Download the raw data into world/data/raw/ (not committed; `python -m world fetch` rebuilds it).

Every source is free and public. Files are cached: a second run only fetches what is missing,
`--refresh` fetches everything again.
"""
from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from . import catalog

RAW = Path(__file__).resolve().parent / "data" / "raw"
UA: dict = {}  # the default client header: some hosts and the proxy refuse custom agents

OWID = "https://ourworldindata.org/grapher/{}.csv?v=1&csvType=full&useColumnShortNames=true"
WB = "https://api.worldbank.org/v2/country/all/indicator/{}?format=json&per_page=5000&page={}&date=1960:2026"
IMF = "https://www.imf.org/external/datamapper/api/v1/{}"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"

FILES = {
    "hdr.csv": "https://hdr.undp.org/sites/default/files/2026_HDR/HDR26_Composite_indices_complete_time_series.csv",
    "pip.json": "https://api.worldbank.org/pip/v1/pip?country=all&year=all&povline=3&fill_gaps=true&format=json",
    "gpr.xls": "https://www.matteoiacoviello.com/gpr_files/data_gpr_export.xls",
    "imf_weo_history.xlsx": "https://www.imf.org/external/pubs/ft/weo/data/weohistorical.xlsx",
    "wb_countries.json": "https://api.worldbank.org/v2/country?format=json&per_page=400",
    "world_atlas_110m.json": "https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/countries-110m.json",
    "iso3166.csv": "https://raw.githubusercontent.com/lukes/ISO-3166-Countries-with-Regional-Codes/master/all/all.csv",
    "french/49_Industry_Portfolios_CSV.zip":
        "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_CSV.zip",
}
FRED_SERIES = ["VIXCLS", "BAA10Y", "NASDAQCOM", "GS10", "T10Y2Y", "WTISPLC", "PCOPPUSDM",
               "GDPCA", "B230RC0A052NBEA", "RTFPNAUSA632NRUG"]     # the last three: the eras test only
WB_EXTRA = ["SP.POP.TOTL", "NY.GDP.MKTP.KD.ZG"]
IMF_EXTRA = ["NGDP_RPCH", "PCPIPCH", "LUR", "GGXWDG_NGDP", "BCA_NGDPD"]


def _get(url: str, tries: int = 5, timeout: int = 120) -> requests.Response:
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}"
        except requests.RequestException as e:  # network hiccup: back off and retry
            last = repr(e)
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def _save(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def wb(code: str, refresh: bool = False) -> Path:
    path = RAW / "wb" / f"{code}.json"
    if path.exists() and not refresh:
        return path
    rows, page = [], 1
    while True:
        d = _get(WB.format(code, page)).json()
        if len(d) < 2 or d[1] is None:
            raise RuntimeError(f"World Bank {code}: {d[0]}")
        rows += [{"iso3": x["countryiso3code"], "year": int(x["date"]), "value": x["value"]}
                 for x in d[1] if x["value"] is not None and x["countryiso3code"]]
        if page >= d[0]["pages"]:
            break
        page += 1
    _save(path, json.dumps(rows).encode())
    return path


def owid(slug: str, refresh: bool = False) -> Path:
    path = RAW / "owid" / f"{slug}.csv"
    if not path.exists() or refresh:
        _save(path, _get(OWID.format(slug)).content)
    return path


def imf(code: str, refresh: bool = False) -> Path:
    path = RAW / "imf" / f"{code}.json"
    if not path.exists() or refresh:
        _save(path, _get(IMF.format(code)).content)
    return path


def fred(series: str, refresh: bool = False) -> Path:
    path = RAW / "fred" / f"{series}.csv"
    if not path.exists() or refresh:
        _save(path, _get(FRED.format(series)).content)
    return path


def wui(refresh: bool = False) -> Path:
    """The World Uncertainty Index workbook: the link on its data page changes with every release."""
    path = RAW / "wui.xlsx"
    if path.exists() and not refresh:
        return path
    page = _get("https://worlduncertaintyindex.com/data/").text
    links = re.findall(r'href="([^"]+/WUI_Data\.xlsx)"', page)
    url = links[0] if links else "https://worlduncertaintyindex.com/wp-content/uploads/2026/10/WUI_Data.xlsx"
    _save(path, _get(url).content)
    return path


def shiller(refresh: bool = False) -> Path:
    """Shiller's S&P 500 / CAPE workbook: updated on shillerdata.com (the Yale copy stopped in 2023)."""
    path = RAW / "shiller.xls"
    if path.exists() and not refresh:
        return path
    try:
        page = _get("https://shillerdata.com/").text
        links = re.findall(r'href="([^"]+/ie_data\.xls[^"]*)"', page)
        url = ("https:" + links[0]) if links and links[0].startswith("//") else links[0]
    except Exception:  # fall back to the frozen Yale copy
        url = "http://www.econ.yale.edu/~shiller/data/ie_data.xls"
    _save(path, _get(url).content)
    return path


def file(name: str, refresh: bool = False) -> Path:
    path = RAW / name
    if not path.exists() or refresh:
        _save(path, _get(FILES[name], timeout=300).content)
    return path


def jobs():
    """Every download as (label, thunk)."""
    wb_codes, owid_slugs, imf_codes = set(WB_EXTRA), set(), set(IMF_EXTRA)
    for c in catalog.C:
        for s in c.src:
            kind, _, arg = s.partition(":")
            if kind in ("wb", "wbpc", "splice"):
                wb_codes.add(arg)
            elif kind in ("owid", "owidpc"):
                owid_slugs.add(arg)
            elif kind == "imf":
                imf_codes.add(arg)
    out = [(f"wb {c}", lambda c=c: wb(c)) for c in sorted(wb_codes)]
    out += [(f"owid {s}", lambda s=s: owid(s)) for s in sorted(owid_slugs)]
    out += [(f"imf {c}", lambda c=c: imf(c)) for c in sorted(imf_codes)]
    out += [(f"fred {s}", lambda s=s: fred(s)) for s in FRED_SERIES]
    out += [(f"file {n}", lambda n=n: file(n)) for n in FILES]
    out += [("wui", wui), ("shiller", shiller)]
    return out


def run(refresh: bool = False, workers: int = 4) -> None:
    js = jobs()
    if refresh:  # clear the cache of what we are about to fetch
        for p in RAW.rglob("*"):
            if p.is_file():
                p.unlink()

    def one(job):
        label, fn = job
        t = time.time()
        try:
            p = fn()
            return f"ok   {label:60s} {p.stat().st_size / 1e3:9.0f} kB {time.time() - t:5.1f}s"
        except Exception as e:  # report and keep going: the panel tolerates a missing source
            return f"FAIL {label:60s} {e}"

    with ThreadPoolExecutor(workers) as ex:
        for line in ex.map(one, js):
            print(line, flush=True)
