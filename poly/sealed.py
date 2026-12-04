"""The sealed price store: what the council must not see before the reveal (design section 5).

A snapshot is the scan's record of every candidate's prices, spread, fees and minimums at council time. It is
compressed and base64-encoded, so a stray `cat` or `grep -r` over the journal shows no numbers. Only scripts
open it: the lint (to look for the market's own price in the fact cards) and the reveal (phase 2).
"""
from __future__ import annotations

import base64
import json
import time
import zlib
from pathlib import Path

from . import config as C

HEADER = "SEALED: odds-blind price snapshot. Scripts only; never decode before the reveal.\n"


def session_id(t: float | None = None) -> str:
    return time.strftime("%Y%m%d-%H%M", time.gmtime(t))


def seal(snapshot: dict, session: str, folder: Path | None = None) -> Path:
    folder = Path(folder or C.SEALED)
    folder.mkdir(parents=True, exist_ok=True)
    blob = base64.b64encode(zlib.compress(json.dumps(snapshot, sort_keys=True).encode(), 9)).decode()
    path = folder / f"{session}.sealed"
    path.write_text(HEADER + blob + "\n")
    return path


def unseal(path: Path) -> dict:
    text = Path(path).read_text()
    if not text.startswith(HEADER):
        raise ValueError(f"{path} is not a sealed snapshot")
    return json.loads(zlib.decompress(base64.b64decode(text[len(HEADER):].strip())))


def path_for(session: str, folder: Path | None = None) -> Path:
    return Path(folder or C.SEALED) / f"{session}.sealed"


def latest(folder: Path | None = None) -> Path | None:
    files = sorted(Path(folder or C.SEALED).glob("*.sealed"))
    return files[-1] if files else None
