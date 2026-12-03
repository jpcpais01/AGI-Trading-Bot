"""Session bookkeeping: wall-clock think time and the courtroom sketch.

`desk clock start` at the very start of a session, `desk clock stop` right after the decision is written.
`desk sketch FILE.svg` files the sketch artist's drawing: validates it, renders a PNG when a headless
browser is available, and copies both to the shared project folder when one is mounted.
Nothing here touches the exchange.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from . import core as K

CLOCK = Path(tempfile.gettempdir()) / "desk_session_clock.json"  # outside the repo: survives git checkouts
SKETCHES = K.JOURNAL / "sketches"
SHARED = Path("/mnt/project-files/desk-sketches")
REPO_URL = "https://github.com/jpcpais01/AGI-Trading-Bot/blob/claude/desk-journal"


def _hms(sec: float) -> str:
    m, s = divmod(int(round(sec)), 60)
    return f"{m}m {s:02d}s"


def clock_start() -> str:
    now = time.time()
    CLOCK.write_text(json.dumps({"start": now}))
    return f"session clock started {time.strftime('%H:%M:%S', time.gmtime(now))} UTC"


def clock_stop() -> str:
    """Elapsed start -> decision. Idempotent: the first stop is kept, later calls repeat it."""
    try:
        d = json.loads(CLOCK.read_text())
    except (OSError, ValueError):
        return "Think time: unknown (no `desk clock start` this session)"
    if "stop" not in d:
        d["stop"] = time.time()
        CLOCK.write_text(json.dumps(d))
    return f"Think time: {_hms(d['stop'] - d['start'])} (session start -> decision)"


_RENDER_JS = r"""
const { chromium } = require('playwright');
(async () => {
  const [svg, png] = process.argv.slice(1);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1200, height: 800 }, deviceScaleFactor: 2 });
  await p.goto('file://' + svg);
  const el = await p.$('svg');
  await (el || p).screenshot({ path: png });
  await b.close();
})().catch(e => { console.error(e.message); process.exit(1); });
"""


def _render_png(svg: Path, png: Path) -> bool:
    node = shutil.which("node")
    if not node:
        return False
    try:
        r = subprocess.run([node, "-e", _RENDER_JS, str(svg.resolve()), str(png.resolve())],
                           capture_output=True, text=True, timeout=60)
        return r.returncode == 0 and png.exists()
    except (OSError, subprocess.SubprocessError):
        return False


def file_sketch(src: str) -> str:
    """Validate + file the sketch. Never raises: a failed drawing must not block the session."""
    try:
        svg = Path(src)
        root = ET.parse(svg).getroot()
        if not root.tag.endswith("svg"):
            return f"Sketch: rejected ({src} is not an SVG)"
        SKETCHES.mkdir(parents=True, exist_ok=True)
        dst = SKETCHES / (time.strftime("%Y%m%d-%H%M", time.gmtime()) + ".svg")
        if svg.resolve() != dst.resolve():
            shutil.copyfile(svg, dst)
        out = [dst]
        png = dst.with_suffix(".png")
        if _render_png(dst, png):
            out.append(png)
        lines = []
        for p in out:
            try:
                rel = p.resolve().relative_to(K.JOURNAL.parent.resolve()).as_posix()
                lines.append(f"Sketch: {rel}  ({REPO_URL}/{rel})")
            except ValueError:
                lines.append(f"Sketch: {p}")
        try:
            SHARED.mkdir(parents=True, exist_ok=True)
            for p in out:
                shutil.copyfile(p, SHARED / p.name)
                lines.append(f"Sketch (project files): {SHARED / p.name}")
        except OSError:
            pass
        return "\n".join(lines)
    except Exception as e:  # noqa: BLE001 - non-blocking by design
        return f"Sketch: failed ({type(e).__name__}: {e}); decision stands without it"
