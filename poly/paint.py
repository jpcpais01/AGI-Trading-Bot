"""The painter's tools: a fresh art direction every council, and the filing of the drawing (poly/MANUAL.md, step 9).

The painting is drawn by hand, in SVG, by the painter agent itself (prompts/painter.md): never with an
image-generation model (João, 2026-12-04: "I don't want it to be AI generated for this. This has a unique vibe how
we are doing"). `poly sketch --brief` picks the medium, scene, palette, composition and light, avoiding the recent
ones; `--wait` files the drawing at the painter's deadline: the SVG into poly_journal/sketches/ (git), the JPEG only
into the project files (images never go into git).
"""
from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from . import clock as CK
from . import config as C

CLOCK = CK.CLOCK
SKETCHES = C.JOURNAL / "sketches"
SHARED = Path(os.environ.get("POLY_SKETCH_SHARED") or "/mnt/project-files/poly-sketches")
REPO_URL = os.environ.get("POLY_SKETCH_REPO") or "https://github.com/jpcpais01/AGI-Trading-Bot/blob/claude/poly-journal"


def _touch_lock(minutes: float) -> None:
    CK._touch(minutes)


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
    # media that carry their own captions (they make the story explicit by nature)
    "Bayeux-tapestry-like embroidered panorama with stitched Latin captions",
    "Hogarth-like satirical engraving with numbered characters and a printed key",
    "Victorian Punch-magazine political cartoon with labelled figures and a caption line",
    "Daumier-like lithograph caricature of the stock exchange",
    "Mexican Lotería card set: three titled cards, one per act of the day",
    "tarot card triptych, each card titled and numbered",
    "Leonardo-like notebook page: sepia studies with handwritten annotations",
    "vintage patent drawing with numbered callouts and a parts list",
    "naturalist's field plate: the council as specimens with Latin labels",
    "detective's corkboard: photos, red string, pinned notes",
    # more movements and crafts
    "Dutch Golden Age group portrait (Night-Watch-like torchlight)", "Italian Futurist motion painting (speed lines)",
    "Cubist fractured portrait (Picasso-like)", "German Expressionist woodcut, jagged and stark",
    "Fauvist wild-colour landscape", "Norman-Rockwell-like magazine cover", "WPA national-park travel poster",
    "Polish film-poster school, surreal and painterly", "Saul-Bass-like flat cut-paper film poster",
    "1930s rubber-hose cartoon (bendy limbs, pie-cut eyes)", "isometric pixel-art diorama",
    "claymation film still (plasticine texture, thumbprints)", "Wes-Anderson-like symmetrical pastel diorama",
    "risograph zine print with misregistered colour layers", "Edward-Gorey-like pen-and-ink cross-hatching",
    "Palekh lacquer miniature (gold on black)", "Ottoman miniature with flat perspective and gold sky",
    "kintsugi ink painting: sumi-e brushwork with gold-repaired cracks", "Blue-Note-like jazz record cover",
    "Portuguese azulejo tile panel in cobalt blue and white",
]
SCENES = [
    "a courtroom trial: each market in the dock, the Skeptic prosecuting, the chair on the bench",
    "a starship bridge, the crowd's odds a nebula on the viewscreen, the tables plotting a course blind",
    "an observatory: three astronomers chart a comet with the telescope's lens capped, the crowd outside shouting",
    "a lighthouse keeper's logbook: each bet a ship, the storm of the news on the horizon",
    "a heist planning table: blueprints of the funnel, the crew picking which vault to crack",
    "a ship's captain choosing which cargo stays aboard and which goes over the side",
    "a blindfolded tasting contest: three judges score the dishes, then the crowd's scorecards are unveiled",
    "a medieval scriptorium: monks copying the day's facts while one scratches out every price",
    "a chess match against a giant faceless Crowd across a cosmic board",
    "a racetrack paddock: the council inspects the horses' teeth while the bookies shout odds behind a wall",
    "a cartographers' guild redrawing a map of the world one region at a time",
    "an orchestra rehearsal: three soloists argue the score before the conductor raises the baton",
    "a detective's office at midnight: three investigators, a corkboard of facts, no tip-offs allowed",
    "a desert caravan choosing which wells to trust on the way to the deadline",
    "an alchemist's laboratory turning the crowd's lead into our gold (or not)",
    "a lunar mission control: countdown to each market's deadline on a wall of clocks",
    "a beekeeper's apiary: each hive a bet, the keeper choosing which honey to harvest",
    "an auction house where the council bids only on the lots the crowd underprices",
    "a Lisbon tram climbing a steep hill of deadlines, the council hanging on",
    "a library of memories: shelves of everything the council ever learned about a market",
    "a samurai duel at dawn between the obvious answer and the Skeptic",
    "a mountain expedition: the table roped together on a ridge, the summit marked 'resolution'",
    "a weaver's loom where the facts become one cloth and the knots are the questions asked",
    "a lantern-lit war room, three generals over a sand table, the crowd's banners outside the tent",
]
PALETTES = ["midnight blue and molten gold", "blood orange and teal", "jade, ivory and cinnabar red",
            "neon magenta and electric cyan on black", "sepia and verdigris", "ultramarine and saffron",
            "storm grey with a single crimson accent", "pastel dawn pinks and lilacs", "emerald and copper",
            "black, white and one acid yellow", "earth ochres and lapis", "deep violet and silver",
            "cobalt and bone white", "rust, mustard and olive", "candy pastels with a black outline",
            "charcoal and gold leaf", "sea-glass greens and coral", "infrared reds and night blues"]
COMPOSITIONS = ["dramatic low-angle hero shot", "vast panorama with tiny figures", "tight close-up triptych",
                "symmetrical altarpiece", "diagonal action composition", "bird's-eye view", "circular mandala",
                "silhouettes against a giant light source", "frieze: a single procession left to right",
                "split screen: before and after", "worm's-eye view up a staircase", "keyhole / vignette frame",
                "comic strip of three panels", "deep corridor with one-point perspective"]
LIGHTS = ["golden hour", "moonlight", "lightning storm", "candlelight", "neon rain", "noon glare",
          "aurora", "fog at dawn", "firelight", "eclipse", "spotlight in darkness", "underwater shafts of light"]
WILDCARD = ("WILDCARD: invent a medium or art movement this series has never used (none of the recent ones "
            "below) and commit to it fully; report its name with --medium")
WILDCARD_ODDS = 0.2
PAINTER_BUDGET_MIN = 15  # hard: at the deadline the council files whatever drawing is on disk (`poly sketch --wait`)
STYLE_LOG = SKETCHES / "styles.jsonl"
DIRECTION = Path(tempfile.gettempdir()) / "poly_art_direction.json"
SKETCH_SRC = ".poly_sketch.svg"  # the painter's drawing at the repo root; its label file sits next to it (.json)
_MEDIUM_STOP = {"print", "painting", "style", "with", "and", "the", "like", "flat", "colour", "color", "poster",
                "drawing", "art", "of", "in", "as", "a"}


def _painting_files(src: str) -> list[Path]:
    """The painter's working files: the drawing, its label file, and the last good draft kept by the preview."""
    p = Path(src)
    return [p, p.with_suffix(".json"), _good(src)]


def _same_medium(a: str, b: str) -> bool:
    """Two media of one family ("Japanese ukiyo-e woodblock print" vs "Ukiyo-e musha-e woodblock print ..."):
    they share two distinctive words. The painter reports its own wording, so exact matches miss repeats."""
    words = lambda s: {w.strip("(),.;:'\"").lower() for w in (s or "").split()} - _MEDIUM_STOP
    wa, wb = {w for w in words(a) if len(w) >= 5}, {w for w in words(b) if len(w) >= 5}
    return a == b or len(wa & wb) >= 2


def _style_history() -> list[dict]:
    """Every painting so far, from the journal (git) and the shared folder (instant across sessions)."""
    rows, seen = [], set()
    for log in (STYLE_LOG, SHARED / "styles.jsonl"):
        try:
            for x in log.read_text().splitlines():
                r = json.loads(x)
                if r.get("file") not in seen:
                    seen.add(r.get("file"))
                    rows.append(r)
        except (OSError, ValueError):
            continue
    return sorted(rows, key=lambda r: r.get("file", ""))


def _recent_images(n: int = 3) -> list[Path]:
    try:
        imgs = [p for p in SHARED.iterdir() if p.suffix in (".jpg", ".png") and p.name[:8].isdigit()]
    except OSError:
        return []
    return sorted(imgs, key=lambda p: p.name, reverse=True)[:n]


def art_direction(seed: int | None = None, src: str | None = None) -> str:
    """A fresh art direction that avoids the recent ones. Idempotent within a session (same pick until filed).
    A new painting starts from a clean slate: an earlier session's drawing and label file (which may say done) are
    removed, so `--wait` can never file an old painting as today's."""
    try:
        clock = json.loads(CLOCK.read_text()).get("start")
    except (OSError, ValueError):
        clock = None
    pick = None
    if seed is None and clock is not None:
        try:
            old = json.loads(DIRECTION.read_text())
            if old.get("clock") == clock:
                pick = old
        except (OSError, ValueError):
            pass
    if pick is None:
        for f in _painting_files(src or SKETCH_SRC):
            try:
                f.unlink()
            except OSError:
                pass
        rng = random.Random(seed if seed is not None else time.time_ns())
        hist = _style_history()

        def fresh(pool, key, n):
            used = [v for r in hist[-n:] for v in (r.get(key), r.get("direction_" + key)) if v]
            if key == "medium":
                return rng.choice([x for x in pool if not any(_same_medium(x, u) for u in used)] or pool)
            return rng.choice([x for x in pool if x not in used] or pool)
        pick = {
            "medium": WILDCARD if rng.random() < WILDCARD_ODDS else fresh(MEDIA, "medium", 20),
            "scene": fresh(SCENES, "scene", 15),
            "palette": fresh(PALETTES, "palette", 5),
            "composition": fresh(COMPOSITIONS, "composition", 4),
            "light": fresh(LIGHTS, "light", 4),
            "clock": clock,
        }
    if "deadline" not in pick:
        pick["deadline"] = time.time() + PAINTER_BUDGET_MIN * 60
    DIRECTION.write_text(json.dumps(pick))
    _touch_lock((pick["deadline"] - time.time()) / 60 + 10)
    lines = [f"{k.upper()}: {v}" for k, v in pick.items() if k not in ("clock", "deadline")]
    lines.append("(Treat the scene as a starting metaphor; reinterpret it freely to fit today's actual story. "
                 "The medium is not optional: commit to it.)")
    recent = [r.get("medium") for r in _style_history()[-8:] if r.get("medium")]
    if recent:
        lines.append("RECENT MEDIA (do not echo them): " + "; ".join(recent))
    imgs = _recent_images()
    if imgs:
        lines.append("RECENT PAINTINGS (Read them first: yours must look nothing like them, and be better):")
        lines += [f"  {p}" for p in imgs]
    lines.append(f"DEADLINE: {time.strftime('%H:%M', time.gmtime(pick['deadline']))} UTC ({PAINTER_BUDGET_MIN} min). "
                 "At that minute the council files whatever is in .poly_sketch.svg, finished or not, with the title, "
                 "caption and medium in .poly_sketch.json; nobody waits for the painter.")
    return "\n".join(lines)


def sketch_time() -> str:
    """How long the painter has left (printed by every preview too)."""
    try:
        deadline = json.loads(DIRECTION.read_text())["deadline"]
    except (OSError, ValueError, KeyError):
        return "Time: no painting in progress (`poly sketch --brief` starts one)"
    left, at = deadline - time.time(), time.strftime("%H:%M", time.gmtime(deadline))
    if left <= 0:
        return (f"Time: TIME UP ({at} UTC). Stop now: the drawing on disk is what gets filed. Set \"done\": true in "
                f".poly_sketch.json and reply.")
    if left <= 180:
        return f"Time: {left / 60:.0f} min left (deadline {at} UTC). Finish the fix you are on; no new pass."
    return f"Time: {left / 60:.0f} min left (deadline {at} UTC)."


def _label(src: str) -> dict:
    """The painter's label file next to the drawing: {"title", "caption", "medium", "done"}."""
    try:
        d = json.loads(Path(src).with_suffix(".json").read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _good(src: str) -> Path:
    """The last version of the drawing that parsed (kept by every preview): filed if the latest is broken."""
    p = Path(src)
    return p.with_name(p.stem + ".good.svg")


def sketch_wait(src: str | None = None, poll: float = 10.0) -> str:
    """Wait for the painter, then file its drawing: returns when the label file says done or at the deadline,
    whichever comes first, so the session never waits more than PAINTER_BUDGET_MIN after `--brief`. Only files
    written since this painting's brief count: a drawing or a done flag left by an earlier session is ignored.
    Never raises."""
    src = src or SKETCH_SRC
    try:
        deadline = float(json.loads(DIRECTION.read_text()).get("deadline") or 0)
    except (OSError, ValueError, TypeError):
        deadline = 0.0
    if not deadline:
        return "Sketch: none (no painting in progress: `poly sketch --brief` starts one)"
    start = deadline - PAINTER_BUDGET_MIN * 60 - 1

    def fresh(p: Path) -> bool:
        try:
            return p.stat().st_mtime >= start
        except OSError:
            return False

    def finished() -> bool:
        return fresh(Path(src).with_suffix(".json")) and bool(_label(src).get("done"))
    _touch_lock(max(0.0, deadline - time.time()) / 60 + 10)
    while time.time() < deadline and not finished():
        time.sleep(max(0.05, min(poll, deadline - time.time())))
    done = finished()
    if not fresh(Path(src)) and not fresh(_good(src)):
        return "Sketch: none (the painter put no drawing on disk by its deadline)"
    head = ("Painter finished in time." if done else
            f"Painter cut off at its deadline ({time.strftime('%H:%M', time.gmtime(deadline or time.time()))} UTC): "
            "filed its latest draft.")
    return head + "\n" + file_sketch(src)


_RENDER_JS = r"""
const { chromium } = require('playwright');
(async () => {
  const [svg, out] = process.argv.slice(1);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 2 });
  await p.goto('file://' + svg);
  const el = await p.$('svg');
  const jpg = /\.jpe?g$/i.test(out);
  await (el || p).screenshot(jpg ? { path: out, type: 'jpeg', quality: 92 } : { path: out });
  await b.close();
})().catch(e => { console.error(e.message); process.exit(1); });
"""


def _render_png(svg: Path, png: Path) -> bool:
    """Render svg to png or jpg (by the output's suffix) at 2x. False when no headless browser."""
    node = shutil.which("node")
    if not node:
        return False
    try:
        r = subprocess.run([node, "-e", _RENDER_JS, str(svg.resolve()), str(png.resolve())],
                           capture_output=True, text=True, timeout=90)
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
  // text check: clipped by the canvas, overlapping other text, or drawn across an icon. Overlaps are confirmed on
  // each glyph's cell (getExtentOfChar), not only the element's box: text on a path (a ring inscription) has a box as
  // big as its arc, which flagged labels the arc never touched.
  const issues = await p.evaluate(() => {
    const root = document.querySelector('svg'); const vb = root.viewBox.baseVal;
    const W = vb && vb.width ? vb.width : 1600, H = vb && vb.height ? vb.height : 1000;
    const sx = 1600 / W, sy = 1000 / H;
    const box = (r) => ({ x: r.x / sx, y: r.y / sy, w: r.width / sx, h: r.height / sy });
    // how far two boxes overlap: the smaller of the two overlaps (x and y); > 4 means both are past 4
    const ov = (a, c) => Math.min(Math.min(a.x + a.w, c.x + c.w) - Math.max(a.x, c.x),
                                  Math.min(a.y + a.h, c.y + c.h) - Math.max(a.y, c.y));
    const cells = (it) => {  // each glyph's cell on the canvas (its whole box when the browser gives none)
      if (it.cells) return it.cells;
      const out = []; const m = it.t.getScreenCTM(); let n = 0;
      try { n = it.t.getNumberOfChars(); } catch (_) { n = 0; }
      for (let i = 0; i < n && m; i++) {
        let e; try { e = it.t.getExtentOfChar(i); } catch (_) { continue; }
        const xs = [], ys = [];
        for (const [x, y] of [[e.x, e.y], [e.x + e.width, e.y], [e.x, e.y + e.height], [e.x + e.width, e.y + e.height]]) {
          xs.push(m.a * x + m.c * y + m.e); ys.push(m.b * x + m.d * y + m.f);
        }
        out.push(box({ x: Math.min(...xs), y: Math.min(...ys), width: Math.max(...xs) - Math.min(...xs), height: Math.max(...ys) - Math.min(...ys) }));
      }
      return (it.cells = out.length ? out : [it.bx]);
    };
    const touches = (it, c) => cells(it).some(g => ov(g, c) > 4);
    const out = [], texts = [];
    for (const t of root.querySelectorAll('text')) {
      const s = (t.textContent || '').trim(); if (!s) continue;
      const bx = box(t.getBoundingClientRect());
      if (bx.w === 0) out.push(`text "${s}" renders empty (font/visibility?)`);
      if (bx.x < 0 || bx.y < 0 || bx.x + bx.w > W || bx.y + bx.h > H) out.push(`text "${s}" is clipped by the canvas edge`);
      texts.push({ t, s, bx });
    }
    for (let i = 0; i < texts.length; i++) for (let j = i + 1; j < texts.length; j++) {
      const a = texts[i], c = texts[j];
      if (ov(a.bx, c.bx) > 4 && cells(c).some(g => touches(a, g))) out.push(`text "${a.s}" overlaps text "${c.s}"`);
    }
    // a label drawn across an icon stamped with <use> (a padlock, a coin, a candle) is a fault too (Dec 6: "9 near
    // misses in sight" ran through three padlocks and this check said OK). A stamp the label sits inside (a banner)
    // or one far bigger than the label (a background) is not.
    const icons = [];
    for (const u of root.querySelectorAll('use')) {
      const r = u.getBoundingClientRect();
      if (r.width > 0 && r.height > 0) icons.push({ ...box(r), id: ((u.href && u.href.baseVal) || '').replace(/^#/, '') });
    }
    for (const a of texts) for (const c of icons) {
      const b = a.bx;
      if (c.w * c.h > 6 * b.w * b.h) continue;
      if (c.x <= b.x + 2 && c.y <= b.y + 2 && c.x + c.w >= b.x + b.w - 2 && c.y + c.h >= b.y + b.h - 2) continue;
      if (ov(b, c) > 4 && touches(a, c)) {
        out.push(`text "${a.s}" runs across a drawn icon (${c.id || 'a <use>'} at ${Math.round(c.x)},${Math.round(c.y)}): move one`);
        break;
      }
    }
    return out;
  });
  // faces: every group the painter tagged class="face" (or data-face="name"), at 4x on one contact sheet, because
  // at 1-2x a face is a few dozen pixels and a misdrawn one (a profile with two eyes) slips through
  const faces = await p.evaluate(() => {
    const out = [];
    for (const el of document.querySelectorAll('svg .face, svg [data-face]')) {
      const r = el.getBoundingClientRect();
      if (r.width > 0 && r.height > 0) out.push({ x: r.x, y: r.y, w: r.width, h: r.height, name: el.getAttribute('data-face') || el.id || '' });
    }
    return out;
  });
  if (faces.length) {
    const pf = await z.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 4 });
    await pf.goto('file://' + svg);
    const shots = [];
    for (const f of faces.slice(0, 16)) {
      const pad = Math.max(f.w, f.h) * 0.2;
      const x = Math.max(0, f.x - pad), y = Math.max(0, f.y - pad);
      const w = Math.min(1600 - x, f.w + 2 * pad), h = Math.min(1000 - y, f.h + 2 * pad);
      if (w < 1 || h < 1) continue;
      const buf = await pf.screenshot({ clip: { x, y, width: w, height: h } });
      shots.push({ src: 'data:image/png;base64,' + buf.toString('base64'), name: f.name.replace(/[<>&"]/g, '') });
    }
    const sheet = await z.newPage({ viewport: { width: 1600, height: 400 }, deviceScaleFactor: 1 });
    await sheet.setContent('<body style="margin:0;background:#222;display:flex;flex-wrap:wrap;gap:8px;padding:8px">' +
      shots.map(s => `<figure style="margin:0;color:#ddd;font:14px sans-serif"><img src="${s.src}" style="height:360px;display:block">` +
        `<figcaption>${s.name}</figcaption></figure>`).join('') + '</body>');
    await sheet.screenshot({ path: out + '-faces.png', fullPage: true });
  }
  console.log(JSON.stringify({ issues, faces: faces.length }));
  await z.close(); await b.close();
})().catch(e => { console.error(e.message); process.exit(1); });
"""


def preview(src: str) -> str:
    """Render the work in progress so the painter can look at it and revise. Never raises."""
    try:
        ET.parse(src)
    except Exception as e:  # noqa: BLE001
        return f"Preview: SVG does not parse ({type(e).__name__}: {e}); fix it and retry\n{sketch_time()}"
    if Path(src).resolve().parent != SKETCHES.resolve():  # a filed sketch needs no fallback copy (none in the journal)
        try:
            shutil.copyfile(src, _good(src))
        except OSError:
            pass
    return _preview_render(src) + "\n" + sketch_time()


def _preview_render(src: str) -> str:
    node = shutil.which("node")
    out = Path(tempfile.gettempdir()) / "poly_sketch_preview"
    Path(f"{out}-faces.png").unlink(missing_ok=True)  # never show an earlier draft's faces
    if node:
        try:
            r = subprocess.run([node, "-e", _PREVIEW_JS, str(Path(src).resolve()), str(out)],
                               capture_output=True, text=True, timeout=120)
            if r.returncode == 0:
                res = json.loads((r.stdout.strip().splitlines() or ["[]"])[-1])
                issues, faces = (res, 0) if isinstance(res, list) else (res.get("issues", []), res.get("faces", 0))
                lines = [f"Preview ({Path(src).stat().st_size // 1024} KB SVG). Read ALL of these:",
                         f"  whole picture: {out}.png"]
                lines += [f"  zoom {i} (2x, {q}): {out}-zoom{i}.png" for i, q in
                          enumerate(["top-left", "top-right", "bottom-left", "bottom-right"], 1)]
                lines.append(f"  faces ({faces} at 4x): {out}-faces.png" if faces else
                             '  faces: none tagged. Put class="face" (or data-face="the Chair") on the <g> of each '
                             "head (face, hair and ears, not the hat) so the preview shows every face up close")
                lines.append("Text check: " + ("OK" if not issues else f"{len(issues)} problem(s):"))
                lines += [f"  - {x}" for x in issues[:30]]
                return "\n".join(lines)
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
    return "Preview: no headless browser here; check the SVG by reading its code"


def file_sketch(src: str, title: str | None = None, caption: str | None = None, medium: str | None = None) -> str:
    """Validate + file the sketch. Never raises: a failed drawing must not block the session.

    SVG -> journal/sketches/ (committed with the journal). JPEG -> the shared project folder only, never git.
    The style log gets what was actually painted (medium, title, caption) so the next one avoids it."""
    try:
        lab = _label(src)
        title, caption, medium = title or lab.get("title"), caption or lab.get("caption"), medium or lab.get("medium")
        svg = Path(src)
        try:
            root = ET.parse(svg).getroot()
        except (OSError, ET.ParseError):
            svg = _good(src)  # the latest draft is broken (or gone): file the last one that parsed
            root = ET.parse(svg).getroot()
        if not root.tag.endswith("svg"):
            return f"Sketch: rejected ({src} is not an SVG)"
        SKETCHES.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M", time.gmtime())
        dst = SKETCHES / (stamp + ".svg")
        if svg.resolve() != dst.resolve():
            shutil.copyfile(svg, dst)
        lines = []
        try:
            rel = dst.resolve().relative_to(C.JOURNAL.parent.resolve()).as_posix()
            lines.append(f"Sketch SVG (git): {rel}  {REPO_URL}/{rel}")
        except ValueError:
            lines.append(f"Sketch SVG: {dst}")
        try:
            SHARED.mkdir(parents=True, exist_ok=True)
            img_dir = SHARED
        except OSError:
            img_dir = Path(tempfile.gettempdir())
        img = img_dir / (stamp + ".jpg")
        if _render_png(dst, img):
            lines.insert(0, f"Sketch image: {img}")
        else:
            lines.append("Sketch image: none (no headless browser); the SVG link above shows it")
        if img_dir == SHARED:
            try:
                shutil.copyfile(dst, SHARED / dst.name)
            except OSError:
                pass
        entry = {"file": dst.name}
        try:
            d = json.loads(DIRECTION.read_text())
            entry.update({k: v for k, v in d.items() if k != "clock"})
        except (OSError, ValueError):
            pass
        if medium:
            if entry.get("medium") and entry["medium"] != medium:
                entry["direction_medium"] = entry["medium"]  # the pool's pick, so the next brief skips its family
            entry["medium"] = medium
        if title:
            entry["title"] = title
        if caption:
            entry["caption"] = caption
        for log in (STYLE_LOG, SHARED / "styles.jsonl"):
            try:
                with log.open("a") as f:
                    f.write(json.dumps(entry) + "\n")
            except OSError:
                pass
        try:
            DIRECTION.unlink()  # the next painting gets a fresh direction
        except OSError:
            pass
        if title or caption:
            lines.append(f"Caption: {title or ''}{' — ' if title and caption else ''}{caption or ''}")
        _touch_lock(10)  # posting the painting and pushing its SVG still to come
        return "\n".join(lines)
    except Exception as e:  # noqa: BLE001 - non-blocking by design
        return f"Sketch: failed ({type(e).__name__}: {e}); decision stands without it"
