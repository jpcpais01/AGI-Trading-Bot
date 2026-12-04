"""The council's clock and its own session lock (separate from the equity desk's: the two never block each other).

`python -m poly clock start` first thing, `lap` before each floor turn, `stop` the moment the decisions are written
(its "Think time" line goes in the summary), `done` after the journal push. A lock left by a crashed session lapses
on its own after LOCK_TTL_MIN minutes from its last touch.
"""
from __future__ import annotations

import json
import secrets
import tempfile
import time
from pathlib import Path

CLOCK = Path(tempfile.gettempdir()) / "poly_session_clock.json"   # outside the repo: survives git checkouts
STATE = Path("/mnt/project-files/poly-state")                     # every session of the project sees it
LOCK_TTL_MIN = 50
FLOOR_CLOSE_MIN = {"DAILY": 45, "EVENT": 15}
HARD_STOP_MIN = 60


def _hms(sec: float) -> str:
    m, s = divmod(int(round(sec)), 60)
    return f"{m}m {s:02d}s"


def _lock() -> Path:
    return STATE / "session.lock.json"


def _read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def _touch(minutes: float) -> None:
    held, mine = _read(_lock()), (_read(CLOCK) or {}).get("token")
    if held and mine and held.get("token") == mine and not held.get("released"):
        until = max(float(held.get("until_ts", 0)), time.time() + minutes * 60)
        held["until_ts"], held["until"] = until, time.strftime("%H:%M", time.gmtime(until))
        try:
            _lock().write_text(json.dumps(held) + "\n")
        except OSError:
            pass


def start() -> str:
    now = time.time()
    held = _read(_lock())
    if held and not held.get("released") and float(held.get("until_ts", 0)) > now:
        CLOCK.write_text(json.dumps({"start": now}))
        return (f"LOCKED: another council session is mid-run ({held.get('by')}, lock until {held.get('until')} UTC). "
                "A scheduled session stops here: reply only `**Skipped: another council is in session**`.")
    token = secrets.token_hex(8)
    CLOCK.write_text(json.dumps({"start": now, "token": token}))
    msg = f"council clock started {time.strftime('%H:%M:%S', time.gmtime(now))} UTC"
    if not STATE.parent.is_dir():
        return msg + " (no project files folder: no session lock)"
    until = now + LOCK_TTL_MIN * 60
    try:
        STATE.mkdir(parents=True, exist_ok=True)
        _lock().write_text(json.dumps({"token": token, "by": f"session started {time.strftime('%H:%M', time.gmtime(now))} UTC",
                                       "until_ts": until, "until": time.strftime("%H:%M", time.gmtime(until))}) + "\n")
    except OSError as e:
        return msg + f" (lock not taken: {e})"
    return msg + f"; lock held until {time.strftime('%H:%M', time.gmtime(until))} UTC (release: `poly clock done`)"


def lap(depth: str = "DAILY") -> str:
    d = _read(CLOCK)
    if not d:
        return "clock: not started (`python -m poly clock start`)"
    _touch(20)
    m = (time.time() - d["start"]) / 60
    close = FLOOR_CLOSE_MIN.get(depth.upper(), FLOOR_CLOSE_MIN["DAILY"])
    if m >= HARD_STOP_MIN:
        verdict = "STOP: past the hard limit. Record the sealed finals you have, reveal, and decide now."
    elif m >= close:
        verdict = "CLOSE: sealed finals now, then the reveal."
    elif m >= close - 5:
        verdict = f"WRAP UP: about {close - m:.0f} min left; drive each market to its sealed finals."
    else:
        verdict = f"GO: {close - m:.0f} min of floor left."
    return f"clock: {_hms(m * 60)} elapsed ({depth.upper()}). {verdict}"


def stop() -> str:
    d = _read(CLOCK)
    if not d:
        return "Think time: unknown (no `poly clock start` this session)"
    if "stop" not in d:
        d["stop"] = time.time()
        CLOCK.write_text(json.dumps(d))
    _touch(30)
    return f"Think time: {_hms(d['stop'] - d['start'])} (session start -> decisions)"


def done() -> str:
    held, mine = _read(_lock()), (_read(CLOCK) or {}).get("token")
    if not held or not mine or held.get("token") != mine:
        return "no council lock of ours to release"
    held["released"] = True
    try:
        _lock().write_text(json.dumps(held) + "\n")
    except OSError as e:
        return f"lock not released ({e}); it lapses at {held.get('until')} UTC"
    return "council lock released"
