"""Rolling-origin backtest: stand at each past origin, train on what was published by then, forecast.

python -m world backtest --models gbm,latent      (one process per model family can run side by side)
python -m world score                              (score every saved model: world/out/scorecard.json)

Saved per model: world/out/bt/<model>.npz with the forecasts of every country (or region) at every origin.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np

from . import aggregate, catalog, panel
from . import features as F
from .regions import REGION_NAMES

OUT = Path(__file__).resolve().parent / "out"
BT = Path(os.environ.get("WORLD_BT", OUT / "bt"))      # WORLD_BT: keep a variant's backtests apart
FIRST_TRAIN = 1970


def blocks_for(name: str):
    """Model-name suffixes switch input blocks off: -nomood (neither mood nor news), -nonews, -nosectors,
    -nomarkets, -nonew (neither sectors nor markets: the inputs of the first version)."""
    drop = set()
    for tag in name.split("-")[1:]:
        drop |= {"nomood": {"mood", "news"}, "nonews": {"news"}, "nosectors": {"sectors"},
                 "nomarkets": {"markets"}, "nonew": {"sectors", "markets"}}.get(tag, set())
    return tuple(b for b in catalog.ALL_BLOCKS if b not in drop)


def prepare(blocks=catalog.ALL_BLOCKS, region_level: bool = False):
    p, pop, cs, ws = panel.load()
    D = F.make_data(p, pop, cs, ws)
    if region_level:
        D = aggregate.region_data(D)
    R = F.build_rows(D, range(FIRST_TRAIN, panel.LAST_DATA_YEAR + 1), blocks=blocks)
    return D, R


def make_model(name: str):
    from .latent import Latent
    from .models import REGISTRY
    base = name.split("-")[0].replace("reg_", "")
    if base == "latent":
        return Latent()
    if base == "latent16":
        return Latent(d=16)
    return REGISTRY[base]()


def run_model(name: str, first: int, last: int, quick: bool = False, every: int = 1, part: bool = False) -> Path:
    region_level = name.startswith("reg_")
    D, R = prepare(blocks=blocks_for(name), region_level=region_level)
    origins = list(range(first, last + 1, 3 if quick else every))
    preds, Ts, ents = [], [], []
    t0 = time.time()
    BT.mkdir(parents=True, exist_ok=True)
    path = BT / (f"{name}@{first}-{last}.npz" if part else f"{name}.npz")     # parts run side by side
    for i, now in enumerate(origins):
        tr = (R.T < now) & (R.T >= FIRST_TRAIN)
        te = R.T == now
        M = F.label_mask(R, D, now)
        Rtr = _sub(R, tr)
        mdl = make_model(name).fit(Rtr, M[tr], D, quick=quick)
        Rte = _sub(R, te)
        preds.append(mdl.predict(Rte, D).astype(np.float32))
        Ts.append(R.T[te]); ents.append(R.ent[te])
        print(f"  {name} origin {now}: {tr.sum()} train rows, {te.sum()} test rows "
              f"({time.time() - t0:.0f}s)", flush=True)
        np.savez_compressed(path, pred=np.concatenate(preds), T=np.concatenate(Ts), ent=np.concatenate(ents),
                            origins=np.array(origins[:i + 1]))                # saved as it goes
    return path


def _sub(R: F.Rows, m: np.ndarray) -> F.Rows:
    return F.Rows(R.X[m], R.names, R.ent[m], R.T[m], R.base[m], R.age[m], R.d5[m], R.Y[m], R.region[m])


def run(first: int, last: int, models: str, quick: bool = False, every: int = 1, part: bool = False):
    names = ["persist", "trend", "ridge", "gbm", "latent", "reg_ridge", "reg_gbm", "gbm-nonews", "gbm-nomood"] \
        if models == "all" else models.split(",")
    for n in names:
        print(f"[{n}]", flush=True)
        run_model(n, first, last, quick=quick, every=every, part=part)
