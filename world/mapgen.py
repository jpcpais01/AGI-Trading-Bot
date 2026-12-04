"""World map paths for the page: Natural Earth 1:110m (world-atlas TopoJSON) in the Equal Earth projection.

The page then needs no map library: one <path> per country, keyed by ISO3, in a 1000-unit-wide frame.
"""
from __future__ import annotations

import csv
import json
import math

from .fetch import RAW

A1, A2, A3, A4 = 1.340264, -0.081106, 0.000893, 0.003796
M = math.sqrt(3) / 2


def equal_earth(lon: float, lat: float):
    lam, phi = math.radians(lon), math.radians(lat)
    th = math.asin(M * math.sin(phi))
    t2 = th * th
    t6 = t2 * t2 * t2
    x = lam * math.cos(th) / (M * (A1 + 3 * A2 * t2 + t6 * (7 * A3 + 9 * A4 * t2)))
    y = th * (A1 + A2 * t2 + t6 * (A3 + A4 * t2))
    return x, y


def _arcs(topo):
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    out = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        out.append(pts)
    return out


def _ring(arcs, idx):
    pts = []
    for i in idx:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts.extend(a if not pts else a[1:])
    return pts


def build(width: float = 1000.0) -> dict:
    topo = json.loads((RAW / "world_atlas_110m.json").read_text())
    arcs = _arcs(topo)
    num2iso = {}
    with open(RAW / "iso3166.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            num2iso[r["country-code"]] = r["alpha-3"]
    num2iso.update({"-99": "XKX"})                     # Kosovo; Northern Cyprus and Somaliland stay unnamed
    x_max = equal_earth(180, 0)[0]
    y_max = equal_earth(0, 90)[1]
    k = width / (2 * x_max)
    height = 2 * y_max * k
    paths = {}
    for g in topo["objects"]["countries"]["geometries"]:
        polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]
        d = []
        for poly in polys:
            for ring_idx in poly:
                ring = _ring(arcs, ring_idx)
                lons = [p[0] for p in ring]
                wraps = max(lons) > 170 and min(lons) < -170      # crosses the antimeridian (Russia, Fiji)
                seg = []
                for lon, lat in ring:
                    if wraps:                                  # unwrap, then pin the overhang to the edge
                        lon = min(lon + 360 if lon < 0 else lon, 180)
                    lat = max(lat, -60)                        # Antarctica's interior stays out of frame
                    x, y = equal_earth(lon, lat)
                    seg.append(f"{(x + x_max) * k:.1f},{(y_max - y) * k:.1f}")
                if len(seg) > 2:
                    d.append("M" + "L".join(seg) + "Z")
        name = g["properties"].get("name")
        iso = num2iso.get(str(g.get("id", "")).zfill(3), {"Kosovo": "XKX"}.get(name, name))
        if g["properties"].get("name") == "Antarctica":
            continue
        paths[iso] = paths.get(iso, "") + "".join(d)
    y_cut = (y_max - equal_earth(0, -60)[1]) * k
    return {"w": width, "h": round(min(height, y_cut + 2), 1), "paths": paths}
