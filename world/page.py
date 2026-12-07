"""Assemble the world view page: world/out/page/index.html + data.json (published together as an artifact)."""
from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path

import numpy as np

from . import catalog, mapgen, panel
from .backtest import OUT
from .regions import REGION_CODE, REGION_OF

HERE = Path(__file__).resolve().parent
PAGE = OUT / "page"


def _round(x, nd=3):
    if isinstance(x, float):
        return None if not np.isfinite(x) else round(x, nd)
    if isinstance(x, list):
        return [_round(v, nd) for v in x]
    if isinstance(x, dict):
        return {k: _round(v, nd) for k, v in x.items()}
    return x


def _map() -> dict:
    """The projected map; cached in world/data/map.json so the page builds without the raw downloads."""
    cache = HERE / "data" / "map.json"
    try:
        m = mapgen.build()
        cache.write_text(json.dumps(m, separators=(",", ":")))
        return m
    except FileNotFoundError:
        return json.loads(cache.read_text())


def build() -> Path:
    fc = json.loads((OUT / "forecast.json").read_text())
    card = json.loads((OUT / "scorecard.json").read_text())
    head = json.loads((OUT / "head_nasdaq.json").read_text()) if (OUT / "head_nasdaq.json").exists() else None
    m = _map()
    cs = panel.load()[2]
    names = dict(zip(cs["iso3"], cs["name"]))
    iso_region = {iso: REGION_CODE[REGION_OF[iso]] for iso in m["paths"] if iso in REGION_OF}
    # trim what the page does not draw
    for r in fc["regions"].values():
        for ind in r["ind"].values():
            ind["hist"] = [[y, _round(v, 4)] for y, v in ind["hist"]]
            ind["fc"] = _round(ind["fc"], 4)
            ind["bands"] = _round(ind["bands"], 4)
        r.pop("countries", None)
    data = {
        "made": date.today().isoformat(), "now": fc["now"], "years": fc["years"], "labels": fc["horizon_labels"],
        "dims": fc["dims"], "indicators": fc["indicators"], "regions": fc["regions"], "latent": fc["latent"],
        "model": fc.get("model", "blend"), "n_countries": int(len(cs)),
        "card": card, "head": head,
        "map": {"w": m["w"], "h": m["h"], "paths": m["paths"], "region": iso_region,
                "names": {k: names.get(k, k) for k in m["paths"]}},
        "fmt": {c.key: c.fmt for c in catalog.C},
    }
    PAGE.mkdir(parents=True, exist_ok=True)
    (PAGE / "data.json").write_text(json.dumps(data, separators=(",", ":")).replace("NaN", "null"))
    shutil.copy(HERE / "page" / "index.html", PAGE / "index.html")
    kb = (PAGE / "data.json").stat().st_size / 1e3
    print(f"page: {PAGE / 'index.html'} + data.json ({kb:.0f} kB)")
    return PAGE
