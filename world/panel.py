"""Build the country-year panel from the raw downloads.

Output (world/data/, committed as a snapshot so every result can be rebuilt without the network):
  panel.csv.gz        iso3, year, one column per indicator in natural units (NaN where unpublished)
  population.csv.gz   iso3, year, pop
  countries.csv       iso3, name, region
  world_series.csv    year, one column per world-level mood series + market series for the heads
  sources.json        what each indicator was built from, and how many country-years each source filled
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import catalog
from .fetch import RAW
from .regions import REGION_OF

DATA = Path(__file__).resolve().parent / "data"
FIRST_YEAR, LAST_YEAR = 1960, 2026
LAST_DATA_YEAR = 2025          # the last full calendar year (forecasts are made in late 2026)
MIN_POP = 150_000              # micro-states add noise and carry no weight in the aggregates
OWID_FIX = {"OWID_KOS": "XKX"}
REALTIME_MONTHS = 10           # a year's mood value = its Jan-Oct average (known by the time the forecast is made)


# ----------------------------------------------------------------------------------------------- readers
def _wb(code: str) -> pd.Series:
    rows = json.loads((RAW / "wb" / f"{code}.json").read_text())
    d = pd.DataFrame(rows)
    return d.set_index(["iso3", "year"])["value"].astype(float)


def _owid(slug: str) -> pd.Series:
    d = pd.read_csv(RAW / "owid" / f"{slug}.csv")
    d["code"] = d["code"].replace(OWID_FIX)
    d = d[d["code"].notna() & ~d["code"].astype(str).str.startswith("OWID")]
    col = [c for c in d.columns if c not in ("entity", "code", "year", "owid_region")][0]
    d = d.rename(columns={"code": "iso3"})
    return d.set_index(["iso3", "year"])[col].astype(float).dropna()


def _hdr(stem: str) -> pd.Series:
    d = pd.read_csv(RAW / "hdr.csv", encoding="latin-1")
    cols = [c for c in d.columns if c.startswith(stem + "_") and c[len(stem) + 1:].isdigit()]
    m = d.melt(id_vars="iso3", value_vars=cols, var_name="k", value_name="value")
    m["year"] = m["k"].str[-4:].astype(int)
    s = m.set_index(["iso3", "year"])["value"].astype(float).dropna().sort_index()
    return _drop_carried_forward(s)


def _drop_carried_forward(s: pd.Series) -> pd.Series:
    """UNDP fills the latest years by repeating the last estimate: those repeats are not data."""
    keep = []
    for iso, g in s.groupby(level=0):
        v = g.values
        n = len(v)
        while n > 1 and np.isclose(v[n - 1], v[n - 2]):
            n -= 1
        keep.append(g.iloc[:n])
    return pd.concat(keep)


def _imf(code: str) -> pd.Series:
    d = json.loads((RAW / "imf" / f"{code}.json").read_text())["values"][code]
    rows = [(iso, int(y), v) for iso, ys in d.items() for y, v in ys.items()
            if v is not None and int(y) <= LAST_DATA_YEAR]   # the datamapper also carries IMF projections
    s = pd.DataFrame(rows, columns=["iso3", "year", "value"]).set_index(["iso3", "year"])["value"]
    return s.astype(float)


def _pip() -> pd.Series:
    d = pd.DataFrame(json.loads((RAW / "pip.json").read_text()))
    d = d[(d["reporting_level"] == "national")
          & ((d["estimate_type"] == "actual") | (d["estimation_type"] == "interpolation"))]
    d = d.rename(columns={"country_code": "iso3", "reporting_year": "year"})
    return (d.groupby(["iso3", "year"])["headcount"].mean() * 100).astype(float)


def _wui_quarterly(sheet: str = "T2") -> pd.DataFrame:
    d = pd.read_excel(RAW / "wui.xlsx", sheet_name=sheet)
    d = d.rename(columns={d.columns[0]: "q"})
    d = d[d["q"].astype(str).str.match(r"^\d{4}q\d$")].copy()
    d["year"] = d["q"].str[:4].astype(int)
    d["qn"] = d["q"].str[-1].astype(int)
    return d


def _wui() -> pd.Series:
    d = _wui_quarterly("T2")
    d = d[d["qn"] <= 3]   # Q1-Q3: what is known by late in the year
    m = d.drop(columns=["q", "qn"]).groupby("year").mean().stack()
    m.index.names = ["year", "iso3"]
    return (m.swaplevel().sort_index() * 1000).astype(float)


def _gpr_monthly() -> pd.DataFrame:
    g = pd.read_excel(RAW / "gpr.xls")
    g["month"] = pd.to_datetime(g["month"])
    return g


def _gprc() -> pd.Series:
    g = _gpr_monthly()
    g = g[g["month"].dt.month <= REALTIME_MONTHS]
    cols = [c for c in g.columns if c.startswith("GPRC_")]
    a = g.groupby(g["month"].dt.year)[cols].mean()
    a.columns = [c[5:] for c in cols]
    s = a.stack()
    s.index.names = ["year", "iso3"]
    return s.swaplevel().sort_index().astype(float)


# ------------------------------------------------------------------------------------------------ build
def countries() -> pd.DataFrame:
    meta = json.loads((RAW / "wb_countries.json").read_text())[1]
    rows = [(m["id"], m["name"]) for m in meta if m["region"]["id"] != "NA"]
    c = pd.DataFrame(rows, columns=["iso3", "name"])
    c = pd.concat([c, pd.DataFrame([("TWN", "Taiwan")], columns=["iso3", "name"])], ignore_index=True)
    c["region"] = c["iso3"].map(REGION_OF)
    missing = c[c["region"].isna()]
    if len(missing):
        print("no region for:", ", ".join(missing["iso3"]))
    c = c[c["region"].notna()]
    return c.reset_index(drop=True)


def population() -> pd.Series:
    pop = _wb("SP.POP.TOTL")
    # Taiwan is not in the World Bank's data: UN WPP-style figures (millions) so it can weigh in East Asia.
    tw = {1960: 10.8, 1970: 14.7, 1980: 17.8, 1990: 20.4, 2000: 22.2, 2010: 23.2, 2020: 23.6, 2025: 23.3}
    yrs = np.arange(FIRST_YEAR, LAST_DATA_YEAR + 1)
    twv = np.interp(yrs, list(tw), [v * 1e6 for v in tw.values()])
    pop = pd.concat([pop, pd.Series(twv, index=pd.MultiIndex.from_arrays([["TWN"] * len(yrs), yrs]))])
    pop.index.names = ["iso3", "year"]
    return pop.sort_index()


def _source(src: str, pop: pd.Series) -> pd.Series:
    kind, _, arg = src.partition(":")
    if kind == "wb":
        return _wb(arg)
    if kind == "wbpc":   # per million people
        s = _wb(arg)
        return (s / pop.reindex(s.index) * 1e6).dropna()
    if kind == "owid":
        return _owid(arg)
    if kind == "owidpc":  # per 1,000 people
        s = _owid(arg)
        return (s / pop.reindex(s.index) * 1e3).dropna()
    if kind == "hdr":
        return _hdr(arg)
    if kind == "imf":
        return _imf(arg)
    if kind == "pip":
        return _pip()
    if kind == "wui":
        return _wui()
    if kind == "gpr":
        return _gprc()
    if kind == "news":
        from .news import features as news_features
        return news_features()[0][arg].dropna()
    raise ValueError(src)


def _splice_back(primary: pd.Series, code: str) -> pd.Series:
    """Extend a level series backwards with the growth of another (GDP PPP before 1990 from constant-$ GDP)."""
    other = _wb(code)
    out = [primary]
    for iso, s in primary.groupby(level=0):
        s = s.droplevel(0).sort_index()
        if iso not in other.index.get_level_values(0):
            continue
        o = other.loc[iso].sort_index()
        y0 = s.index.min()
        if y0 not in o.index:
            continue
        back = o[o.index < y0]
        if back.empty:
            continue
        vals = s.loc[y0] * back / o.loc[y0]
        out.append(pd.Series(vals.values, index=pd.MultiIndex.from_arrays([[iso] * len(vals), vals.index])))
    r = pd.concat(out)
    r.index.names = ["iso3", "year"]
    return r[~r.index.duplicated(keep="first")].sort_index()


def build() -> None:
    cs = countries()
    pop = population()
    biggest = pop.groupby(level=0).max()
    keep = set(cs["iso3"]) & set(biggest[biggest >= MIN_POP].index)
    cs = cs[cs["iso3"].isin(keep)].reset_index(drop=True)
    idx = pd.MultiIndex.from_product([sorted(keep), range(FIRST_YEAR, LAST_YEAR + 1)], names=["iso3", "year"])
    panel = pd.DataFrame(index=idx)
    report = {}
    for c in catalog.C:
        col = pd.Series(np.nan, index=idx)
        used = {}
        for src in c.src:
            if src.startswith("splice:"):
                before = col.notna().sum()
                col = _splice_back(col.dropna(), src.split(":", 1)[1]).reindex(idx)
                used[src] = int(col.notna().sum() - before)
                continue
            try:
                s = _source(src, pop)
            except FileNotFoundError as e:
                print(f"  {c.key}: missing source {src} ({e})")
                continue
            s = s[~s.index.duplicated(keep="first")]
            s = s.reindex(idx)
            fill = col.isna() & s.notna()
            if c.realtime is False:
                fill &= s.index.get_level_values("year") <= LAST_DATA_YEAR
            used[src] = int(fill.sum())
            col[fill] = s[fill]
        panel[c.key] = col
        report[c.key] = {"sources": used, "country_years": int(col.notna().sum()),
                         "first": int(col.dropna().index.get_level_values(1).min()) if col.notna().any() else None,
                         "last": int(col.dropna().index.get_level_values(1).max()) if col.notna().any() else None}
        print(f"  {c.key:17s} {report[c.key]['country_years']:6d} country-years "
              f"{report[c.key]['first']}-{report[c.key]['last']}  {used}")
    panel = panel.dropna(how="all")
    DATA.mkdir(exist_ok=True)
    panel.reset_index().to_csv(DATA / "panel.csv.gz", index=False, float_format="%.6g")
    p = pop.reindex(pd.MultiIndex.from_product([sorted(keep), range(FIRST_YEAR, LAST_DATA_YEAR + 1)],
                                               names=["iso3", "year"]))
    p.rename("pop").reset_index().to_csv(DATA / "population.csv.gz", index=False, float_format="%.6g")
    cs.to_csv(DATA / "countries.csv", index=False)
    ws = world_series()
    ws.to_csv(DATA / "world_series.csv", float_format="%.6g")
    (DATA / "sources.json").write_text(json.dumps(report, indent=1))
    print(f"panel: {len(cs)} countries, {panel.shape[0]} country-years, {panel.notna().sum().sum()} values")
    print(f"world series: {list(ws.columns)} {ws.index.min()}-{ws.index.max()}")


def _fred_year(sid: str) -> pd.Series:
    """A FRED series as one value per year: its Jan-Oct average (known when the forecast is made)."""
    f = pd.read_csv(RAW / "fred" / f"{sid}.csv")
    f.columns = ["date", "v"]
    f["date"] = pd.to_datetime(f["date"])
    f["v"] = pd.to_numeric(f["v"], errors="coerce")
    f = f[f["date"].dt.month <= REALTIME_MONTHS].dropna()
    return f.groupby(f["date"].dt.year)["v"].mean()


SECTORS = {   # Kenneth French's 49 industries, grouped
    "tech": ["Hardw", "Softw", "Chips", "LabEq"],
    "chips": ["Chips"],
    "health": ["Hlth", "MedEq", "Drugs"],
    "industrial": ["BldMt", "Cnstr", "Steel", "FabPr", "Mach", "ElcEq", "Aero", "Ships", "Guns", "Trans"],
    "energy": ["Oil", "Coal"],
    "finance": ["Banks", "Insur", "RlEst", "Fin"],
}


def french_shares(month: int = 9) -> pd.DataFrame:
    """Each of the 49 US industries' share of the whole US stock market (%), in `month` of every year since
    1926: number of firms x average firm size (CRSP, Kenneth French's data library). September, so the
    value for the year a forecast is made is known by then."""
    import io
    import zipfile
    z = zipfile.ZipFile(RAW / "french" / "49_Industry_Portfolios_CSV.zip")
    lines = z.read(z.namelist()[0]).decode("latin-1").splitlines()

    def section(title: str) -> pd.DataFrame:
        i = next(j for j, l in enumerate(lines) if l.strip() == title)
        body = [lines[i + 1]]
        for l in lines[i + 2:]:
            if not l.strip() or not l.strip()[0].isdigit():
                break
            body.append(l)
        d = pd.read_csv(io.StringIO("\n".join(body)), index_col=0)
        d.columns = [c.strip() for c in d.columns]
        return d.replace([-99.99, -999], np.nan)

    cap = section("Number of Firms in Portfolios") * section("Average Firm Size")
    cap = cap[cap.index % 100 == month]
    cap.index = cap.index // 100
    return cap.div(cap.sum(1), axis=0) * 100


def _sector_series() -> dict:
    sh = french_shares()
    out = {f"us_{k}_share": sh[v].sum(1) for k, v in SECTORS.items()}
    d3 = sh - sh.shift(3)
    out["tech_boom"] = out["us_tech_share"] - out["us_tech_share"].shift(3)
    out["top_boom"] = d3.max(1)
    out["rotation"] = d3.abs().sum(1) / 2
    return out


def world_series() -> pd.DataFrame:
    """One value per year: the global mood, and the market series the heads use."""
    out = {}
    g = _gpr_monthly()
    gm = g[g["month"].dt.month <= REALTIME_MONTHS]
    gy = gm.groupby(gm["month"].dt.year)[["GPR", "GPRH"]].mean()
    both = gy.dropna()
    ratio = (both["GPR"] / both["GPRH"]).mean()          # splice the historical index onto the recent one
    out["gpr_global"] = gy["GPR"].fillna(gy["GPRH"] * ratio)
    w = _wui_quarterly("T1")
    w = w[w["qn"] <= 3]
    out["wui_global"] = w.groupby("year")["Global (GDP weighted average)"].mean().astype(float) / 1000
    for name, sid in (("vix", "VIXCLS"), ("credit_spread", "BAA10Y"), ("us_10y", "GS10"), ("term_spread", "T10Y2Y")):
        out[name] = _fred_year(sid)
    for name, sid in (("oil_change", "WTISPLC"), ("copper_change", "PCOPPUSDM")):
        y = _fred_year(sid)
        out[name] = np.log(y / y.shift(1).where(y.index.to_series().diff() == 1))
    try:
        out.update(_sector_series())
    except FileNotFoundError:
        print("  no French industry file yet: run python -m world fetch")
    sh = pd.read_excel(RAW / "shiller.xls", sheet_name="Data", skiprows=7)
    sh = sh.rename(columns={sh.columns[0]: "date"})
    sh = sh[pd.to_numeric(sh["date"], errors="coerce").notna()].copy()
    sh["date"] = sh["date"].astype(float)
    sh["year"] = np.floor(sh["date"]).astype(int)
    sh["month"] = np.round((sh["date"] - sh["year"]) * 100).astype(int)
    cape_col = [c for c in sh.columns if str(c).strip().upper() == "CAPE"]
    cape = pd.to_numeric(sh[cape_col[0]], errors="coerce") if cape_col else pd.Series(dtype=float)
    sh["cape"] = cape
    oct_ = sh[sh["month"] == REALTIME_MONTHS].set_index("year")
    out["cape"] = oct_["cape"]
    # market levels at year end (for the heads, never a model input)
    nq = pd.read_csv(RAW / "fred" / "NASDAQCOM.csv")
    nq.columns = ["date", "v"]
    nq["date"] = pd.to_datetime(nq["date"])
    nq["v"] = pd.to_numeric(nq["v"], errors="coerce")
    nq = nq.dropna()
    out["nasdaq_dec"] = nq.groupby(nq["date"].dt.year)["v"].last()
    out["nasdaq_oct"] = nq[nq["date"].dt.month <= REALTIME_MONTHS].groupby(nq["date"].dt.year)["v"].last()
    sp = pd.to_numeric(sh.set_index("year")["P"], errors="coerce") if "P" in sh.columns else None
    if sp is not None:
        out["sp500_dec"] = sh[sh["month"] == 12].set_index("year")["P"].astype(float)
    try:
        from .news import features as news_features
        for c, v in news_features()[1].items():
            out[c] = v
    except FileNotFoundError:
        print("  no news.csv.gz yet: run python -m world.news")
    ws = pd.DataFrame(out)
    ws.index.name = "year"
    return ws[(ws.index >= 1900) & (ws.index <= LAST_YEAR)]


# ------------------------------------------------------------------------------------------------ load
def load():
    """(panel in natural units indexed by iso3/year, population, countries, world series)."""
    p = pd.read_csv(DATA / "panel.csv.gz").set_index(["iso3", "year"]).sort_index()
    pop = pd.read_csv(DATA / "population.csv.gz").set_index(["iso3", "year"])["pop"]
    cs = pd.read_csv(DATA / "countries.csv", keep_default_na=False)
    ws = pd.read_csv(DATA / "world_series.csv").set_index("year")
    return p, pop, cs, ws
