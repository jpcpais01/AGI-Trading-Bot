"""Session bookkeeping: wall-clock think time and the courtroom sketch.

`desk clock start` at the very start of a session, `desk clock stop` right after the decision is written.
`desk sketch FILE.svg` files the sketch artist's drawing: validates it, renders a PNG when a headless
browser is available, and copies both to the shared project folder when one is mounted.
Nothing here touches the exchange.
"""
from __future__ import annotations

import json
import random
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


FLOOR_CLOSE_MIN = {"QUICK": 25, "DEEP": 35}
HARD_STOP_MIN = 40


def clock_lap(depth: str = "QUICK") -> str:
    """Elapsed so far + what the chair should do about it. Called before every council turn."""
    try:
        d = json.loads(CLOCK.read_text())
    except (OSError, ValueError):
        return "clock: not started (`desk clock start`)"
    m = (time.time() - d["start"]) / 60
    close = FLOOR_CLOSE_MIN.get(depth.upper(), 25)
    if m >= HARD_STOP_MIN:
        verdict = "STOP: past the hard limit. No more turns: the PM decides now with what was said."
    elif m >= close:
        verdict = "CLOSE: run the closing turn (final STANCE lines), then decide."
    elif m >= close - 5:
        verdict = f"WRAP UP: about {close - m:.0f} min of floor left; drive the open items to AGREED or KILLED."
    else:
        verdict = f"GO: {close - m:.0f} min of floor left."
    return f"clock: {_hms(m * 60)} elapsed ({depth.upper()}). {verdict}"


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


# ------------------------------------------------------------------ art direction (changes every session)
MEDIA = [
    "Renaissance fresco on a cracked chapel ceiling", "Japanese ukiyo-e woodblock print (Hokusai-like waves, flat colour)",
    "Art Nouveau poster (Mucha-style ornamental frames, flowing hair)", "Soviet constructivist propaganda poster",
    "Baroque oil painting with Caravaggio chiaroscuro", "stained-glass cathedral window with lead lines",
    "1950s pulp sci-fi magazine cover", "Byzantine gold-leaf mosaic", "Bauhaus geometric abstraction",
    "Van Gogh impasto swirls and starry skies", "Egyptian tomb wall painting in profile",
    "Medieval illuminated manuscript with gold margins and marginalia monsters", "synthwave neon 80s poster",
    "Ming-dynasty ink-wash scroll landscape", "Pop Art comic panel with Ben-Day dots (Lichtenstein-like)",
    "Aztec codex glyph panel", "Persian miniature with patterned carpets and towers", "Art Deco skyscraper poster",
    "Hieronymus Bosch-like crowded surreal panorama", "Dalí-like surrealist desert with melting clocks",
    "Greek black-figure amphora frieze", "Moebius-style ligne-claire sci-fi landscape",
    "Turner-like stormy romantic seascape", "Mexican muralism (Rivera-like), monumental workers and machines",
    "papercut layered shadow-box diorama", "Klimt golden mosaic portrait", "Studio-Ghibli-like watercolour vista",
]
SCENES = [
    "a battle at sea: the PM's flagship against a storm whose waves are price candles",
    "an ancient throne room where the tickers are petitioners and the PM passes judgement",
    "a heist planning table in a vault, blueprints of the market on the wall",
    "a mountain expedition: the council roped together on a ridge of the price chart",
    "a starship bridge, the market as a nebula on the viewscreen",
    "a chess match against a giant faceless Market across a cosmic board",
    "a war council in a tent at dawn, banners bearing the tickers",
    "an alchemist's laboratory turning charts into gold (or lead)",
    "a circus big top: tightrope walkers balancing over the stop-loss net",
    "a cathedral of screens where the council kneels before the order book",
    "a dragon hunt: the Short-seller wants to slay what the analysts want to ride",
    "a gladiator arena: bulls and bears, the PM in the emperor's box with thumb up or down",
    "a lighthouse in a storm; the risk manager keeps the light, ships are positions",
    "a train robbery on the Wild West frontier of the 24/7 perp market",
    "an orchestra: the PM conducts, each analyst an instrument, the tape is the score",
    "a deep-sea dive past monsters of volatility to a treasure chest",
    "a medieval siege of a castle whose walls are resistance levels",
    "a celestial observatory reading the macro calendar in the stars",
]
PALETTES = ["midnight blue and molten gold", "blood orange and teal", "jade, ivory and cinnabar red",
            "neon magenta and electric cyan on black", "sepia and verdigris", "ultramarine and saffron",
            "storm grey with a single crimson accent", "pastel dawn pinks and lilacs", "emerald and copper",
            "black, white and one acid yellow", "earth ochres and lapis", "deep violet and silver"]
COMPOSITIONS = ["dramatic low-angle hero shot", "vast panorama with tiny figures", "tight close-up triptych",
                "symmetrical altarpiece", "diagonal action composition", "bird's-eye view", "circular mandala",
                "silhouettes against a giant light source"]
STYLE_LOG = SKETCHES / "styles.jsonl"


def art_direction(seed: int | None = None) -> str:
    """A fresh art direction, avoiding media and scenes used in the last 12 sketches."""
    rng = random.Random(seed if seed is not None else time.time_ns())
    recent = []
    try:
        recent = [json.loads(x) for x in STYLE_LOG.read_text().splitlines()[-12:]]
    except (OSError, ValueError):
        pass
    used_m, used_s = {r.get("medium") for r in recent}, {r.get("scene") for r in recent}
    pick = {
        "medium": rng.choice([m for m in MEDIA if m not in used_m] or MEDIA),
        "scene": rng.choice([x for x in SCENES if x not in used_s] or SCENES),
        "palette": rng.choice(PALETTES),
        "composition": rng.choice(COMPOSITIONS),
    }
    (Path(tempfile.gettempdir()) / "desk_art_direction.json").write_text(json.dumps(pick))
    return "\n".join(f"{k.upper()}: {v}" for k, v in pick.items()) + \
        "\n(Treat the scene as a starting metaphor; reinterpret it freely to fit today's actual story.)"


_RENDER_JS = r"""
const { chromium } = require('playwright');
(async () => {
  const [svg, png] = process.argv.slice(1);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 2 });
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


_PREVIEW_JS = r"""
const { chromium } = require('playwright');
(async () => {
  const [svg, out] = process.argv.slice(1);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 1 });
  await p.goto('file://' + svg);
  await p.screenshot({ path: out + '.png' });
  // 2x zoomed quadrants (with overlap) so small faults are visible
  const q = [[0, 0], [700, 0], [0, 450], [700, 450]];
  const z = await chromium.launch();
  const pz = await z.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 2 });
  await pz.goto('file://' + svg);
  for (let i = 0; i < 4; i++)
    await pz.screenshot({ path: `${out}-zoom${i + 1}.png`, clip: { x: q[i][0], y: q[i][1], width: 900, height: 550 } });
  // text check: clipped by the canvas, or overlapping other text
  const issues = await p.evaluate(() => {
    const root = document.querySelector('svg'); const vb = root.viewBox.baseVal;
    const W = vb && vb.width ? vb.width : 1600, H = vb && vb.height ? vb.height : 1000;
    const out = [], boxes = [];
    for (const t of root.querySelectorAll('text')) {
      const s = (t.textContent || '').trim(); if (!s) continue;
      const r = t.getBoundingClientRect(); const sx = 1600 / W, sy = 1000 / H;
      const bx = { x: r.x / sx, y: r.y / sy, w: r.width / sx, h: r.height / sy, s };
      if (bx.w === 0) out.push(`text "${s}" renders empty (font/visibility?)`);
      if (bx.x < 0 || bx.y < 0 || bx.x + bx.w > W || bx.y + bx.h > H) out.push(`text "${s}" is clipped by the canvas edge`);
      boxes.push(bx);
    }
    for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i], c = boxes[j];
      const ox = Math.min(a.x + a.w, c.x + c.w) - Math.max(a.x, c.x), oy = Math.min(a.y + a.h, c.y + c.h) - Math.max(a.y, c.y);
      if (ox > 4 && oy > 4) out.push(`text "${a.s}" overlaps text "${c.s}"`);
    }
    return out;
  });
  console.log(JSON.stringify(issues));
  await z.close(); await b.close();
})().catch(e => { console.error(e.message); process.exit(1); });
"""


def preview(src: str) -> str:
    """Render the work in progress so the painter can look at it and revise. Never raises."""
    try:
        ET.parse(src)
    except Exception as e:  # noqa: BLE001
        return f"Preview: SVG does not parse ({type(e).__name__}: {e}); fix it and retry"
    node = shutil.which("node")
    out = Path(tempfile.gettempdir()) / "desk_sketch_preview"
    if node:
        try:
            r = subprocess.run([node, "-e", _PREVIEW_JS, str(Path(src).resolve()), str(out)],
                               capture_output=True, text=True, timeout=120)
            if r.returncode == 0:
                issues = json.loads((r.stdout.strip().splitlines() or ["[]"])[-1])
                lines = [f"Preview ({Path(src).stat().st_size // 1024} KB SVG). Read ALL of these:",
                         f"  whole picture: {out}.png"]
                lines += [f"  zoom {i} (2x, {q}): {out}-zoom{i}.png" for i, q in
                          enumerate(["top-left", "top-right", "bottom-left", "bottom-right"], 1)]
                lines.append("Text check: " + ("OK" if not issues else f"{len(issues)} problem(s):"))
                lines += [f"  - {x}" for x in issues[:30]]
                return "\n".join(lines)
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
    return "Preview: no headless browser here; check the SVG by reading its code"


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
        try:
            pick = json.loads((Path(tempfile.gettempdir()) / "desk_art_direction.json").read_text())
            with STYLE_LOG.open("a") as f:
                f.write(json.dumps({"file": dst.name, **pick}) + "\n")
        except (OSError, ValueError):
            pass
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
