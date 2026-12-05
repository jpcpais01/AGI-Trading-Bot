"""One compact, static infographic of the forecast: world/out/infographic.png (1080 x 1350, drawn at 2x).

Reads world/out/forecast.json, scorecard.json, eras.json and (when present) v2_compare.json, writes an SVG
inside world/out/infographic.html and screenshots it with Playwright (Node).

python -m world infographic
"""
from __future__ import annotations

import json
import math
import subprocess
from html import escape

from .backtest import OUT

W, H = 1080, 1350
BG, BG2 = "#0a0f24", "#111a3a"
INK, INK2, INK3 = "#eef1ff", "#a3acd0", "#6c75a0"
LINE = "#222c52"
GOOD, BAD, MID = (55, 224, 185), (255, 107, 107), (40, 49, 86)
GOLD = "#ffd166"

SHORT = {   # region code -> (line 1, line 2) inside its hexagon
    "NAM": ("North", "America"), "MCA": ("Mexico &", "C. America"), "CAR": ("Caribbean", ""),
    "AND": ("Andes", ""), "BSC": ("Brazil &", "S. Cone"), "WEU": ("Western", "Europe"), "NRD": ("Nordics", ""),
    "SEU": ("S. Europe", "& Israel"), "CEU": ("Central", "Europe"), "BKT": ("Balkans &", "Türkiye"),
    "REE": ("Russia &", "E. Europe"), "CAS": ("Caucasus &", "C. Asia"), "GLF": ("Gulf", "states"),
    "MEA": ("Middle", "East"), "NAF": ("North", "Africa"), "SHA": ("Sahel &", "Horn"), "WAF": ("West", "Africa"),
    "CAF": ("Central", "Africa"), "EAF": ("East", "Africa"), "SAF": ("Southern", "Africa"),
    "SAS": ("South", "Asia"), "CHM": ("China &", "Mongolia"), "AEA": ("Japan, Korea", "Taiwan"),
    "SEA": ("Southeast", "Asia"), "ANZ": ("Australia", "& NZ"), "PAC": ("Pacific", "Islands"),
}
GRID = {   # (column, row) on a pointy-top hex lattice, odd rows shifted right: a rough map of the world
    "NAM": (0, 0), "MCA": (0, 1), "CAR": (1, 1), "AND": (1, 2), "BSC": (1, 3),
    "NRD": (4, 0), "REE": (5, 0), "WEU": (3, 1), "CEU": (4, 1), "CAS": (5, 1), "CHM": (6, 1), "AEA": (7, 1),
    "SEU": (3, 2), "BKT": (4, 2), "MEA": (5, 2), "SAS": (6, 2), "SEA": (7, 2),
    "NAF": (3, 3), "SHA": (4, 3), "GLF": (5, 3), "ANZ": (7, 3), "PAC": (8, 3),
    "WAF": (3, 4), "CAF": (4, 4), "EAF": (5, 4), "SAF": (4, 5),
}


def _mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _hex(c):
    return "#%02x%02x%02x" % c


def diverge(d: float, span: float = 3.0) -> str:
    t = max(-1.0, min(1.0, d / span))
    return _hex(_mix(MID, GOOD, t) if t >= 0 else _mix(MID, BAD, -t))


def _lum(hexcol: str) -> float:
    r, g, b = (int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _t(x, y, s, size=14, fill=INK, weight=400, anchor="start", family="Inter", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{escape(str(s))}</text>')


def _sgn(v: float, nd: int = 1) -> str:
    return ("+" if v >= 0 else "−") + f"{abs(v):.{nd}f}"


def build() -> str:
    fc = json.loads((OUT / "forecast.json").read_text())
    card = json.loads((OUT / "scorecard.json").read_text())
    eras = json.loads((OUT / "eras.json").read_text())
    cmp_ = json.loads((OUT / "v2_compare.json").read_text()) if (OUT / "v2_compare.json").exists() else None
    regs = fc["regions"]
    years = fc["years"]
    hi = len(years) - 1
    wld = regs["WLD"]
    now_y, now_v = wld["score_hist"][-1][0], wld["score_hist"][-1][1]
    end = wld["score_fc"][hi]
    o = []
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
    o.append(f'<defs><radialGradient id="bg" cx="0.78" cy="0.1" r="1.1"><stop offset="0" stop-color="{BG2}"/>'
             f'<stop offset="0.65" stop-color="{BG}"/></radialGradient>'
             f'<linearGradient id="cone" x1="0" x2="1"><stop offset="0" stop-color="{_hex(GOOD)}" stop-opacity="0.10"/>'
             f'<stop offset="1" stop-color="{_hex(GOOD)}" stop-opacity="0.32"/></linearGradient></defs>')
    o.append(f'<rect width="{W}" height="{H}" fill="url(#bg)"/>')

    # ---------------------------------------------------------------------------------------- header
    X0 = 56
    o.append(_t(X0, 70, "WORLD-STATE FORECAST  ·  DECEMBER 2026", 14, _hex(GOOD), 600, extra='letter-spacing="2.2"'))
    o.append(_t(X0, 128, f"The world in {years[hi]}", 60, INK, 700, family="Inter Display"))
    o.append(_t(X0, 162, f"187 countries, 32 indicators, 26 regions: where the next six years are likely to lead,", 17, INK2))
    o.append(_t(X0, 185, "and how sure the model can be.", 17, INK2))

    # ---------------------------------------------------------------------------- hero: world score
    top = 205
    o.append(f'<line x1="{X0}" x2="{W - X0}" y1="{top}" y2="{top}" stroke="{LINE}"/>')
    o.append(_t(X0, top + 30, "WORLD SCORE", 13, INK3, 600, extra='letter-spacing="1.6"'))
    o.append(_t(X0, top + 48, "0 to 100, the average of nine dimensions", 13, INK3))
    o.append(_t(X0, top + 106, f"{now_v:.1f}", 54, INK, 600, family="Inter Display"))
    o.append(_t(X0 + 2, top + 126, f"in {now_y}", 13, INK2))
    o.append(_t(X0 + 168, top + 96, "→", 30, INK3, 400))
    o.append(_t(X0 + 212, top + 106, f"{end[2]:.1f}", 54, _hex(GOOD) if end[2] >= now_v else _hex(BAD), 600,
                family="Inter Display"))
    o.append(_t(X0 + 214, top + 126, f"in {years[hi]}  ({_sgn(end[2] - now_v)})", 13, INK2))
    o.append(_t(X0, top + 150, f"8 in 10 odds: {end[0]:.1f} to {end[4]:.1f}", 13, INK2))
    # sparkline: history since 1990 + the cone
    hist = [(y, v) for y, v, *_ in wld["score_hist"] if y >= 1990]
    sx0, sx1, sy0, sy1 = X0, X0 + 400, top + 166, top + 236
    yrs_all = [y for y, _ in hist] + years
    vals = [v for _, v in hist] + [q for row in wld["score_fc"] for q in (row[0], row[4])]
    vmin, vmax = math.floor(min(vals) - 1), math.ceil(max(vals) + 1)
    X = lambda y: sx0 + (y - yrs_all[0]) / (yrs_all[-1] - yrs_all[0]) * (sx1 - sx0)
    Y = lambda v: sy1 - (v - vmin) / (vmax - vmin) * (sy1 - sy0)
    cone_top = [(now_y, now_v)] + [(y, r[4]) for y, r in zip(years, wld["score_fc"])]
    cone_bot = [(now_y, now_v)] + [(y, r[0]) for y, r in zip(years, wld["score_fc"])]
    pts = " ".join(f"{X(y):.1f},{Y(v):.1f}" for y, v in cone_top + cone_bot[::-1])
    o.append(f'<polygon points="{pts}" fill="url(#cone)"/>')
    o.append('<polyline fill="none" stroke="%s" stroke-width="2.2" points="%s"/>'
             % (INK2, " ".join(f"{X(y):.1f},{Y(v):.1f}" for y, v in hist)))
    o.append('<polyline fill="none" stroke="%s" stroke-width="2.2" stroke-dasharray="5 4" points="%s"/>'
             % (_hex(GOOD), " ".join(f"{X(y):.1f},{Y(v):.1f}" for y, v in [(now_y, now_v)] +
                                     [(y, r[2]) for y, r in zip(years, wld["score_fc"])])))
    o.append(_t(sx0, sy1 + 18, str(hist[0][0]), 11, INK3))
    o.append(_t(X(now_y), sy1 + 18, str(now_y), 11, INK3, anchor="middle"))
    o.append(_t(sx1, sy1 + 18, str(years[hi]), 11, INK3, anchor="end"))
    o.append(_t(sx0 + 4, Y(hist[0][1]) - 8, f"{hist[0][1]:.0f}", 11, INK3))

    # nine dimensions: dumbbells 2025 -> 2032 on a 0-100 track
    dx0, dx1 = 590, 1024
    o.append(_t(dx0, top + 30, f"NINE DIMENSIONS, {now_y} → {years[hi]}", 13, INK3, 600, extra='letter-spacing="1.6"'))
    o.append(_t(dx0, top + 48, dims_note(wld, hi), 13, INK3))
    dims = fc["dims"]
    last = wld["score_hist"][-1][2:]
    cen = wld["dim_center"][hi]
    rows = sorted(zip(dims, last, cen), key=lambda r: -(r[2] - r[1]))
    tx0, tx1 = dx0 + 108, dx1 - 58
    TX = lambda v: tx0 + v / 100 * (tx1 - tx0)
    for i, (d, a, b) in enumerate(rows):
        y = top + 74 + i * 21.5
        col = _hex(GOOD) if b - a >= 0.05 else _hex(BAD) if b - a <= -0.05 else INK2
        o.append(_t(dx0, y + 4, d, 13, INK))
        o.append(f'<line x1="{tx0}" x2="{tx1}" y1="{y}" y2="{y}" stroke="{LINE}" stroke-width="5" stroke-linecap="round"/>')
        o.append(f'<line x1="{TX(a):.1f}" x2="{TX(b):.1f}" y1="{y}" y2="{y}" stroke="{col}" stroke-width="5" stroke-linecap="round"/>')
        o.append(f'<circle cx="{TX(a):.1f}" cy="{y}" r="4" fill="{INK2}"/>')
        o.append(f'<circle cx="{TX(b):.1f}" cy="{y}" r="5.5" fill="{col}"/>')
        o.append(_t(dx1, y + 4, _sgn(b - a), 13, col, 600, anchor="end", family="JetBrains Mono"))
    ly = top + 74 + 9 * 21.5 + 2
    o.append(f'<circle cx="{tx0 + 4}" cy="{ly}" r="4" fill="{INK2}"/>')
    o.append(_t(tx0 + 14, ly + 4, str(now_y), 11, INK3))
    o.append(f'<circle cx="{tx0 + 62}" cy="{ly}" r="5" fill="{_hex(GOOD)}"/>')
    o.append(_t(tx0 + 72, ly + 4, f"{years[hi]} forecast (scores 0 to 100)", 11, INK3))

    # ------------------------------------------------------------------------------- the hex map
    mt = 487
    o.append(f'<line x1="{X0}" x2="{W - X0}" y1="{mt}" y2="{mt}" stroke="{LINE}"/>')
    o.append(_t(X0, mt + 30, f"WHERE IT GETS BETTER BY {years[hi]}", 13, INK3, 600, extra='letter-spacing="1.6"'))
    o.append(_t(X0, mt + 50, "Change in each region's score, points, central forecast", 13, INK3))
    R = 50
    hw = math.sqrt(3) * R
    gx0, gy0 = 170, mt + 112
    for code, (c, r) in GRID.items():
        reg = regs.get(code)
        if reg and reg.get("score_hist") and reg.get("score_fc"):
            a = reg["score_hist"][-1][1]
            b = reg["score_fc"][hi][2]
            d = b - a
            fill = diverge(d)
            val = _sgn(d)
            sub = f"{a:.0f} → {b:.0f}"
        else:
            fill, val, sub = _hex(MID), "–", ""
        cx = gx0 + hw * (c + 0.5 * (r % 2))
        cy = gy0 + 1.5 * R * r
        pts = " ".join(f"{cx + (R - 3) * math.cos(math.radians(60 * k - 30)):.1f},"
                       f"{cy + (R - 3) * math.sin(math.radians(60 * k - 30)):.1f}" for k in range(6))
        dark = _lum(fill) > 0.55
        ink = "#0a0f24" if dark else INK
        ink2 = "#23305a" if dark else INK2
        o.append(f'<polygon points="{pts}" fill="{fill}" stroke="{BG}" stroke-width="2"/>')
        l1, l2 = SHORT.get(code, (code, ""))
        if l2:
            o.append(_t(cx, cy - 15, l1, 11, ink, 500, anchor="middle"))
            o.append(_t(cx, cy - 2, l2, 11, ink, 500, anchor="middle"))
        else:
            o.append(_t(cx, cy - 8, l1, 11, ink, 500, anchor="middle"))
        o.append(_t(cx, cy + 19, val, 16, ink, 700, anchor="middle", family="Inter Display"))
        if sub:
            o.append(_t(cx, cy + 33, sub, 9.5, ink2, 400, anchor="middle"))
    # legend
    lgx, lgy = 770, mt + 22
    for i in range(61):
        v = -3 + i * 0.1
        o.append(f'<rect x="{lgx + i * 4:.1f}" y="{lgy}" width="4.2" height="10" fill="{diverge(v)}"/>')
    o.append(_t(lgx, lgy + 24, "−3", 11, INK3))
    o.append(_t(lgx + 122, lgy + 24, "0", 11, INK3, anchor="middle"))
    o.append(_t(lgx + 244, lgy + 24, "+3 points", 11, INK3, anchor="end"))

    # ------------------------------------------------------------------------------- the boom strip
    bt = 1036
    o.append(f'<line x1="{X0}" x2="{W - X0}" y1="{bt}" y2="{bt}" stroke="{LINE}"/>')
    o.append(_t(X0, bt + 30, "IS AI A NEW ERA?", 13, INK3, 600, extra='letter-spacing="1.6"'))
    s = eras["series"]
    bx0, bx1, by1, bh = X0, X0 + 520, bt + 142, 84
    n = len(s["year"])
    vmax_b = max(s["top_boom"])
    bw = (bx1 - bx0) / n
    for i, (y, g) in enumerate(zip(s["year"], s["top_boom"])):
        h = g / vmax_b * bh
        col = GOLD if i == n - 1 else "#3a4572"
        o.append(f'<rect x="{bx0 + i * bw:.1f}" y="{by1 - h:.1f}" width="{bw * 0.72:.2f}" height="{h:.1f}" fill="{col}"/>')
    o.append(_t(bx0, by1 + 15, str(s["year"][0]), 11, INK3))
    o.append(_t(bx1, by1 + 15, str(s["year"][-1]), 11, INK3, anchor="end"))
    for y, lab in ((2000, "Software 2000"), (1981, "Oil 1981")):
        i = s["year"].index(y)
        h = s["top_boom"][i] / vmax_b * bh
        o.append(_t(bx0 + i * bw + bw * 0.36, by1 - h - 6, lab, 10.5, INK2, anchor="middle"))
    now = eras["now"]
    rec = eras["record"]
    tx = 612
    o.append(_t(tx, bt + 58, "AI chips just had the biggest", 21, INK, 600, family="Inter Display"))
    o.append(_t(tx, bt + 82, "industry boom in 100 years:", 21, INK, 600, family="Inter Display"))
    o.append(_t(tx, bt + 106, f"+{now['top_boom']:.1f} points of the US stock market", 15, GOLD, 600))
    o.append(_t(tx, bt + 126, f"in three years (record before: +{rec['top_boom_max_before_now']:.1f} in "
                              f"{rec['year_of_max_before_now']}).", 15, INK2))
    o.append(_t(tx, bt + 152, "After past booms, US growth slowed for 1-3 years.", 13, INK2))
    o.append(_t(tx, bt + 170, "Tech booms came before slightly faster productivity.", 13, INK2))
    o.append(_t(X0, by1 + 31, "Largest 3-year gain in one industry's share of the US market, 1929-2026", 11, INK3))

    # ------------------------------------------------------------------------------- KPI footer
    ft = 1222
    o.append(f'<line x1="{X0}" x2="{W - X0}" y1="{ft}" y2="{ft}" stroke="{LINE}"/>')
    sk6 = card["models"].get(card_model(card), {}).get("country", [None] * 4)[-1]
    kpis = kpi_texts(card, cmp_, sk6)
    kx = [X0, 400, 728]
    for (big, small1, small2), x in zip(kpis, kx):
        o.append(_t(x, ft + 38, big, 26, INK, 700, family="Inter Display"))
        o.append(_t(x, ft + 57, small1, 12, INK2))
        o.append(_t(x, ft + 73, small2, 12, INK2))
    o.append(_t(X0, H - 14, "Data: World Bank, IMF, UNDP, V-Dem, UCDP, UNHCR, Gallup, GDELT, CRSP via K. French, FRED. "
                            "Model: boosted trees + neural latent state, rolling backtest. Not investment advice.",
                10, INK3))
    o.append("</svg>")
    return "\n".join(o)


def dims_note(wld: dict, hi: int) -> str:
    """One line of context for the biggest move among the dimensions: what drives it."""
    w = wld["ind"].get("conflict_deaths")
    if w and w["fc"][hi] is not None and w["base"] and w["fc"][hi] < 0.6 * w["base"]:
        return "Safety assumes today's wars wind down and no big new one starts"
    return "Each dimension 0 to 100, the world's average person"


def card_model(card: dict) -> str:
    return "blend" if "blend" in card["models"] else "gbm"


def kpi_texts(card: dict, cmp_: dict | None, sk6) -> list:
    """Three numbers for the footer: how good the forecaster is, what version 2 changed, the regions."""
    out = []
    if cmp_ and "v2 blend" in cmp_["models"]:
        sk = cmp_["models"]["v2 blend"]["country"][-1]
        out.append((f"{sk * 100:.0f}% smaller", "squared errors than \"nothing changes\",", "countries, 6 years ahead"))
        d = cmp_["diffs"].get("v2 blend vs v1 blend") or {}
        out.append((f"{d.get('better', 0)} of {d.get('n', 0)} years", "where the new version beat the old",
                    "(sector and market data, new regions)"))
    elif sk6 is not None:
        out.append((f"{sk6 * 100:.0f}% smaller", "squared errors than \"nothing changes\",", "countries, 6 years ahead"))
    out.append(("26 regions", "of similar societies", "(Türkiye no longer with Yemen)"))
    while len(out) < 3:
        out.append(("", "", ""))
    return out[:3]


def run() -> str:
    svg = build()
    html = (f'<!doctype html><html><head><meta charset="utf-8"><style>html,body{{margin:0;background:{BG}}}'
            f'</style></head><body>{svg}</body></html>')
    page = OUT / "infographic.html"
    page.write_text(html)
    png = OUT / "infographic.png"
    js = ("const {chromium} = require('playwright');(async () => {const b = await chromium.launch();"
          f"const p = await b.newPage({{viewport: {{width: {W}, height: {H}}}, deviceScaleFactor: 2}});"
          f"await p.goto({json.dumps(page.as_uri())}); await p.waitForTimeout(400);"
          f"await p.locator('svg').first().screenshot({{path: {json.dumps(str(png))}}}); await b.close();}})();")
    subprocess.run(["node", "-e", js], check=True)       # Playwright for Node (the browser ships with it)
    print(f"infographic: {png}")
    return str(png)
