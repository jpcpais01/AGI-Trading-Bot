"""The council's clock and its own session lock (separate from the equity desk's: the two never block each other).

`python -m poly clock start` first thing, `lap` at each stage (and before each market of phase 2), `stop` the moment
the decisions are written (its "Think time" line goes in the summary), `done` after the journal push. A lock left by
a crashed session lapses on its own: LOCK_TTL_MIN after its start, or 20 minutes after its last lap if later.

The daily council (DAILY) is wide: the blind pass over the whole agenda ends by BLIND_CLOSE_MIN, then phase 2 works
the shortlist one market at a time until HARD_STOP_MIN. An EVENT council is a short floor on the named markets.
"""
from __future__ import annotations

import json
import secrets
import tempfile
import time
from pathlib import Path

CLOCK = Path(tempfile.gettempdir()) / "poly_session_clock.json"   # outside the repo: survives git checkouts
STATE = Path("/mnt/project-files/poly-state")                     # every session of the project sees it
BLIND_CLOSE_MIN = {"DAILY": 60, "EVENT": 20}   # every table's number on record by then; the reveal follows
HARD_STOP_MIN = {"DAILY": 150, "EVENT": 50}     # no new market after it: finish the one in hand, write the decision
LOCK_TTL_MIN = {"DAILY": 170, "EVENT": 60}      # a crashed session's lock lapses on its own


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


def _depth(depth: str) -> str:
    return depth.upper() if depth.upper() in HARD_STOP_MIN else "DAILY"


def start(depth: str = "DAILY") -> str:
    now = time.time()
    depth = _depth(depth)
    held = _read(_lock())
    if held and not held.get("released") and float(held.get("until_ts", 0)) > now:
        CLOCK.write_text(json.dumps({"start": now}))
        return (f"LOCKED: another council session is mid-run ({held.get('by')}, lock until {held.get('until')} UTC). "
                "A scheduled session stops here: reply only `**Skipped: another council is in session**`.")
    token = secrets.token_hex(8)
    CLOCK.write_text(json.dumps({"start": now, "token": token, "depth": depth}))
    msg = f"council clock started {time.strftime('%H:%M:%S', time.gmtime(now))} UTC"
    if not STATE.parent.is_dir():
        return msg + " (no project files folder: no session lock)"
    until = now + LOCK_TTL_MIN[depth] * 60
    try:
        STATE.mkdir(parents=True, exist_ok=True)
        _lock().write_text(json.dumps({"token": token, "by": f"session started {time.strftime('%H:%M', time.gmtime(now))} UTC",
                                       "until_ts": until, "until": time.strftime("%H:%M", time.gmtime(until))}) + "\n")
    except OSError as e:
        return msg + f" (lock not taken: {e})"
    return msg + f"; lock held until {time.strftime('%H:%M', time.gmtime(until))} UTC (release: `poly clock done`)"


def lap(depth: str | None = None, stage: str = "") -> str:
    """Where the council stands against its clock. `stage` marks the start of a named stage (scan, research,
    round1, talk, held, trades): `stop` prints how long each one took."""
    d = _read(CLOCK)
    if not d:
        return "clock: not started (`python -m poly clock start`)"
    _touch(20)
    if stage.strip() and "stop" not in d:
        d.setdefault("stages", []).append([stage.strip(), time.time()])
        CLOCK.write_text(json.dumps(d))
    depth = _depth(depth or d.get("depth") or "DAILY")
    m = (time.time() - d["start"]) / 60
    close, hard = BLIND_CLOSE_MIN[depth], HARD_STOP_MIN[depth]
    if m >= hard:
        verdict = ("STOP: past the hard limit. Put the table's numbers on record, reveal, and decide now."
                   if depth == "EVENT" else
                   "STOP: past the hard limit. No new market: finish the one in hand, then write the decision.")
    elif m >= close:
        verdict = ("CLOSE: the table's numbers on record now (`poly table`), then the reveal." if depth == "EVENT" else
                   f"PHASE 2: every table's number should be on record (`poly table`); work the shortlist one market "
                   f"at a time. {hard - m:.0f} min to the hard stop.")
    elif m >= close - 5:
        verdict = (f"WRAP UP: about {close - m:.0f} min left; ask the table for its last numbers." if depth == "EVENT"
                   else f"WRAP UP: about {close - m:.0f} min left in the blind pass: close the talk, put every "
                        "table's number on record.")
    else:
        verdict = (f"GO: {close - m:.0f} min of floor left." if depth == "EVENT" else
                   f"GO: {close - m:.0f} min left in the blind pass.")
    return f"clock: {_hms(m * 60)} elapsed ({depth}). {verdict}"


def stop() -> str:
    d = _read(CLOCK)
    if not d:
        return "Think time: unknown (no `poly clock start` this session)"
    if "stop" not in d:
        d["stop"] = time.time()
        CLOCK.write_text(json.dumps(d))
    _touch(30)
    return f"Think time: {_hms(d['stop'] - d['start'])} (session start -> decisions)" + stages(d)


def stages(d: dict) -> str:
    """Each named stage's length, from its `lap --stage` to the next one's (the last runs to `stop`): where the
    time went, and whether 100 markets a day would fit."""
    marks = [(name, float(t)) for name, t in d.get("stages", [])]
    if not marks:
        return ""
    ends = [t for _, t in marks[1:]] + [float(d.get("stop") or time.time())]
    parts = [f"{name} {_hms(end - t)}" for (name, t), end in zip(marks, ends)]
    return f"\nStages: {_hms(marks[0][1] - d['start'])} before the first · " + " · ".join(parts)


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
