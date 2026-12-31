"""Build the wheel look models (Docs/design/wheel-look-picker.md) as SEUT scenes in one .blend.

    blender -b --python build.py -- <out.blend> [--shapely <folder>] [--only Baserunner|LAV|Mecanum|Monster] [--size 1x1|2x2|3x3|5x5|7x7]

Blender keeps the add-ons on (no --factory-startup): SEUT makes the scenes. The wheel's axle is Blender Z, its outer
face +Z, as in Keen's tires. The plain model is the right-hand wheel (Keen's "Wheel Suspension 3x3 Right"); the
mirrored one turns the tread round but not the marks on the sidewall. shapely: `<blender's python> -m pip install --target
<folder> --no-deps shapely`. Export afterwards with se-dev-blender's scripts/export_scenes.py.
"""
import argparse
import math
import sys
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path

import bmesh
import bpy
import numpy as np

ARGS = argparse.ArgumentParser()
ARGS.add_argument("out")
ARGS.add_argument("--shapely", default="")
ARGS.add_argument("--only", default="")
ARGS.add_argument("--size", default="3x3")
ARGS.add_argument("--small", action="store_true", help="for make_small_looks.py: five times the small-grid wheel, exported beside the .blend")
OPT = ARGS.parse_args(sys.argv[sys.argv.index("--") + 1:])
sys.path[:0] = [p for p in (str(Path(__file__).parent), OPT.shapely) if p]

from mathutils import Matrix, Vector  # noqa: E402
from mathutils.geometry import delaunay_2d_cdt  # noqa: E402
from mathutils.kdtree import KDTree  # noqa: E402
from shapely import LineString, Point, Polygon, box  # noqa: E402
from shapely.affinity import scale, translate  # noqa: E402

import monster  # noqa: E402
from mecanum import LODS, RollerLod, mecanum_mesh  # noqa: E402
from parts import (BEVEL, DARK, EDGE, MOUNT, PAINT, RUBBER, STEEL, TAU, UV_PER_M, V3, WALL, WHITE, Lod, Mesh, Profile, Size, add_bolt, add_modelled_bolt, add_face_seam, add_back_nut, add_lathe,  # noqa: E402
                   planar_uv, simplify)
from tire import Detail, Facets, Layout, Section, SectionSpec, Shoulder, baserunner_layout, join_flats, lav_layout, triangulate  # noqa: E402

CONTENT = Path(OPT.out).resolve().parent / "Content" if OPT.small else Path(__file__).resolve().parents[3] / "Content"
MATERIALS = r"C:\SE_Assets\Materials\Materials.blend"
ZONE_MATERIAL = {"top": RUBBER, "side": RUBBER, "floor": RUBBER, "wall": WALL, "edge": EDGE, "foot": WALL, "bar": RUBBER, "corner": WALL}
SIZES = {s.name: s for s in (
    Size("1x1", 1.286, 1.088, 0.091, -1.901, [(0.0, -2.24), (0.12, -2.24), (0.14, -2.215), (0.14, -2.07), (0.235, -2.07), (0.255, -2.05), (0.255, -1.25)], 1.45),
    Size("2x2", 2.567, 1.059, 0.584, -1.129, [(0.0, -1.49), (0.18, -1.49), (0.207, -1.465), (0.207, -1.18), (0.333, -1.18), (0.367, -1.147), (0.367, -0.72), (0.40, -0.667)]),
    Size("3x3", 3.85, 1.588, 0.8765, -1.711, [(0.0, -2.24), (0.27, -2.24), (0.31, -2.20), (0.31, -1.77), (0.50, -1.77), (0.55, -1.72), (0.55, -1.08), (0.60, -1.00)]),
    Size("5x5", 6.335, 3.334, 0.768, -4.071, [(0.0, -5.05), (0.52, -5.05), (0.58, -4.97), (0.58, -4.30), (0.87, -4.30), (0.92, -4.23), (0.92, -3.20), (1.0, -3.05)], fine=0.75, curve=0.95, crease=8.0),
    # the mod's own size, on Keen's 5x5 arms; its middle and attach point keep vehicles built with the old 7x7 wheel in place
    Size("7x7", 9.02, 5.597, 0.987, -5.710, []))}
# Keen's small tires sit elsewhere on the arm than its large ones, on their own axles: attach point and axle at large size
SMALL: dict[str, tuple[float, Profile]] = {
    "1x1": (-1.566, [(0.0, -2.55), (0.16, -2.55), (0.255, -2.49), (0.255, -1.25)]),
    "2x2": (-1.175, [(0.0, -1.46), (0.34, -1.46), (0.38, -1.42), (0.38, -0.72), (0.40, -0.667)]),
    "3x3": (-1.772, [(0.0, -2.19), (0.50, -2.19), (0.56, -2.13), (0.56, -1.08), (0.60, -1.00)]),
    "5x5": (-4.657, [(0.0, -5.00), (0.40, -5.00), (0.46, -4.94), (0.46, -3.32), (0.87, -3.32), (0.92, -3.27), (0.92, -3.20), (1.0, -3.05)]),
    "7x7": (-5.0, [(0.0, -5.34), (0.40, -5.34), (0.46, -5.28), (0.46, -3.66)])}
SMALL_MIDDLE = {"7x7": 1.695}    # the small arm holds the 7x7 tire nearer; the rest sit as on the large grid
DUMMY_SIZE = 0.659          # Keen's attach point, the same on every wheel
COLLISION = 0.88312           # the stock collision's radius, share of the tire's
SMALL_SCALE = 0.2             # make_small_looks.py shrinks the mesh but copies the collision as it is, so that is built at its final size
JOINT = 2e-3                  # metres off an edge at which another face's point still belongs to it
STRAIGHT = math.radians(179.5)
NO_WIDTH = 5e-6               # metres: a face half this wide covers nothing, and the export drops it
COLLISION_7X7 = 8.25          # metres: the old 7x7 wheel's, so vehicles keep their ride height


# ---- tire -----------------------------------------------------------------

@dataclass
class Style:
    name: str
    pitches: int
    section: SectionSpec
    layout: object
    lods: list[Lod]
    ridges: tuple[float, ...]
    wider: float            # tire width, share of the stock tire's
    detailed: str = ""      # the one large-grid size with rock ejectors in its grooves and modelled bolts

    def is_detailed(self, size: Size) -> bool:
        return size.name == self.detailed and not OPT.small

    def fit(self, size: Size) -> Size:
        """All the extra width goes outward: the side toward the suspension stays where Keen's is."""
        extra = size.half_width * (self.wider - 1)
        return replace(size, half_width=size.half_width + extra, middle=size.middle + extra)

    def count(self, size: Size) -> int:
        """Pitches round the tire, an even number since two make a tile."""
        return 2 * round(self.pitches / size.grow / 2)


def spec(style: Style, size: Size) -> SectionSpec:
    s = style.section
    return replace(s, half_width=size.half_width / size.radius, lug_height=s.lug_height * style.pitches / style.count(size))


def skin(style: Style, size: Size, sec: Section, lod: Lod) -> Facets:
    """The outer half as this LOD draws it, raised rings included."""
    rings = [(float(np.interp(-r, -sec.curves[:, 0], sec.u)), 0.006) for r in style.ridges] if lod.ridges else []
    return Facets(sec, lod.detail.tolerance * size.curve, rings)


def add_tire(m: Mesh, style: Style, size: Size, sec: Section, lod: Lod, turn: int) -> None:
    """turn: 1 for the right-hand wheel, -1 mirrored.

    The rubber textures show a line where they repeat, so no repeat runs down the middle or across a free-standing lug."""
    count = style.count(size)
    pitch, grow = TAU / count, style.pitches / count
    detail = replace(lod.detail, chamfer=lod.detail.chamfer * size.fine, tolerance=lod.detail.tolerance * size.curve)
    ejectors = style.is_detailed(size)
    if ejectors and detail.grooves == "all":
        detail = replace(detail, bars=True)
    uv_turn = round(TAU * size.radius * UV_PER_M) / TAU                 # whole tiles round the tire, so the UVs close
    tread = 1 + 1.2 * (size.spread / style.wider - 1)                   # its width against the 3x3's: the shoulders take the same share
    for side in (1, -1):                                                # 1 = outer face
        step = 1 if ejectors and side == -1 else 0                      # the two sides take turns
        facets = skin(style, size, sec, lod) if side == 1 else Facets(sec, detail.tolerance, [])
        layout: Layout = style.layout(pitch / grow, sec.u_lug_end / grow, detail, sec.spec.lug_height / grow, tread / grow).enlarged(grow)
        patch = triangulate(layout, facets, detail)
        spot: list[tuple[float, float, float]] = []
        for (u, a), lug in zip(patch.points, patch.lug):
            c = facets.at(u)
            r, y = c[2] + lug * (c[0] - c[2]), c[3] + lug * (c[1] - c[3])
            spot.append((r * size.radius, y * size.radius, a))
        shown = facets.end_before(lod.buried) - 1e-6 if lod.buried else math.inf
        level = {"top": 0, "side": 0, "floor": 1}
        scale = size.radius * UV_PER_M
        for k in range(count // 2):
            for t, zone, cell, lug in zip(patch.faces, patch.zones, patch.cells, patch.lug_centers):
                if all(patch.points[i][0] > shown for i in t):
                    continue
                pts, uvs, normals = [], [], []
                for i in t:
                    r, y, a = spot[i]
                    u = patch.points[i][0]
                    th = turn * (a + (2 * k + step) * pitch)
                    pts.append((r * math.cos(th), r * math.sin(th), size.middle + side * y))
                    if cell:                                            # the texture runs along the lug's edge
                        along, inward = cell.uv(np.array(patch.points[i]))
                        uvs.append((along * scale + 0.05 + 5 * cell.start[0] % 0.3, inward * scale + 0.05))
                    elif lug:
                        row = round(lug[1] / pitch + 2 * k) % count
                        uvs.append(((a - lug[1]) * scale + 0.4 + 0.2 * (0.618 * row % 1), side * (u - lug[0]) * scale + 0.4 + 0.2 * (0.382 * row % 1)))
                    else:
                        uvs.append(((a + (2 * k + step) * pitch) * uv_turn, 0.5 + side * u * scale))
                    if zone in level:
                        nr, ny = facets.normal(u, level[zone])
                        normals.append((nr * math.cos(th), nr * math.sin(th), side * ny))
                    elif u > sec.u_lug_end - 1e-4 or (zone == "edge" and patch.lug[i] > 0.999):    # grooves fade into the sidewall
                        nr, ny = facets.normal(u, 0)
                        normals.append((nr * math.cos(th), nr * math.sin(th), side * ny))
                    else:
                        normals.append(None)
                if zone == "bar":                                       # a flat lid
                    n = np.cross(np.subtract(pts, pts[0]), np.subtract(np.roll(pts, -1, 0), pts[0])).sum(0)
                    normals = [tuple(n / np.linalg.norm(n) * (-1 if side * turn > 0 else 1))] * len(pts)
                if side * turn > 0:
                    pts, uvs, normals = pts[::-1], uvs[::-1], normals[::-1]
                m.face(pts, ZONE_MATERIAL[zone], uvs, normals, BEVEL if zone in ("edge", "foot", "corner") else size.crease)


# ---- sidewall signs -------------------------------------------------------

@dataclass
class Signs:
    """Flat shapes on the outer sidewall. In a group x runs clockwise round the tire and y outward, both from the group's middle."""
    radius: float           # tire radii, where y is 0
    groups: list[tuple[float, list[Polygon]]]       # (degrees round the tire, shapes)
    height: float
    material: str


def stripes(radius: float) -> list[tuple[float, list[Polygon]]]:
    """Owner's reference (2026-12-25): four double stripes in two pairs."""
    wide = radius * math.radians(53) / 2
    pair = [box(-wide, -0.029, wide, 0.007), box(-wide, 0.016, wide, 0.029)]            # thick inside, thin outside
    return [(deg, pair) for deg in (87, 149, 267, 329)]


def triangles(size: float, shift: float, deg: float) -> list[tuple[float, list[Polygon]]]:
    """Owner's reference (2026-12-25): two hollow triangles with a line along their outer side, and the mirror image opposite."""
    base, tall, stroke, gap = 0.072, 0.097, 0.0100, 0.012
    end, high = 1.5 * base + gap, tall + 0.010 + stroke

    def hollow(points: list[tuple[float, float]]) -> Polygon:
        whole = Polygon(points)
        return whole - whole.buffer(-stroke, join_style="mitre", mitre_limit=9)

    up = hollow([(0, 0), (base, 0), (base / 2, tall)])
    down = hollow([(base / 2 + gap, tall), (end, tall), (base + gap, 0)])
    line = box(0.25 * base, high - stroke, end, high)
    mark = [translate(scale(translate(g, -end / 2, -high / 2), size, size, origin=(0, 0)), 0, shift) for g in (up, down, line)]
    return [(deg, mark), (deg + 180, [scale(g, -1, 1, origin=(0, 0)) for g in mark])]


def cdt(shape: Polygon, rows: list[float], cols: list[float]) -> tuple[list[tuple[float, float]], list[tuple[int, ...]]]:
    """The shape in flat pieces, cut along the rows (y) and columns (x)."""
    verts, edges = [], []
    paths = [bent(list(r.coords), rows, cols) for p in getattr(shape, "geoms", [shape]) for r in (p.exterior, *p.interiors)]
    x0, y0, x1, y1 = shape.bounds
    cuts = [LineString([(x0 - 1, y), (x1 + 1, y)]) for y in rows] + [LineString([(x, y0 - 1), (x, y1 + 1)]) for x in cols]
    for cut in cuts:
        part = shape & cut
        paths += [list(g.coords) for g in getattr(part, "geoms", [part]) if g.geom_type == "LineString"]
    for path in paths:
        start = len(verts)
        verts += [Vector(q) for q in path]
        edges += [(start + i, start + i + 1) for i in range(len(path) - 1)]
    points, _, faces, *_ = delaunay_2d_cdt(verts, edges, [], 0, 1e-6)
    pts = [(q.x, q.y) for q in points]
    middle = {tuple(f): (sum(pts[i][0] for i in f) / 3, sum(pts[i][1] for i in f) / 3) for f in faces}
    inside = [f for f, q in middle.items() if shape.contains(Point(q))]
    pieces = [("", int(np.searchsorted(rows, middle[f][1])), int(np.searchsorted(cols, middle[f][0]))) for f in inside]
    return pts, join_flats(pts, inside, pieces)[0]


def bent(ring: list[tuple[float, float]], rows: list[float], cols: list[float]) -> list[tuple[float, float]]:
    """The outline with a point at every cut it crosses, so the walls bend where the shape's face does."""
    out = [ring[0]]
    for p, q in zip(ring, ring[1:]):
        cuts = [(at - p[k]) / (q[k] - p[k]) for k, lines in ((0, cols), (1, rows)) for at in lines
                if min(p[k], q[k]) + 1e-5 < at < max(p[k], q[k]) - 1e-5]
        out += [(p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])) for t in sorted(cuts)] + [q]
    return out


def add_signs(m: Mesh, signs: Signs, size: Size, facets: Facets, lod: Lod) -> None:
    if lod.signs == "none":
        return
    side = facets.points[facets.u >= facets.u_lug_end, 0] - signs.radius
    step = TAU * signs.radius / min(64, 2 * lod.turn)                   # white on black: corners show from far away

    def put(x: float, y: float, deg: float, h: float) -> tuple[V3, V3]:
        u = facets.u_at(signs.radius + y)
        nr, ny = facets.normal(u, 0)
        c = facets.at(u)
        th = math.radians(deg) - x / signs.radius
        rr, yy = (c[0] + h * nr) * size.radius, (c[1] + h * ny) * size.radius
        return ((rr * math.cos(th), rr * math.sin(th), size.middle + yy), (nr * math.cos(th), nr * math.sin(th), ny))

    def winding(at: list[tuple[V3, V3]]) -> bool:
        p = np.array([q for q, _ in at])
        return float(np.cross(p - p[0], np.roll(p, -1, 0) - p[0]).sum(0) @ np.array(at[0][1])) > 0

    def walls(ring: list[tuple[float, float]], deg: float) -> None:
        """Side faces under one closed outline, facing left of the walking direction: outlines run clockwise and x turns over."""
        for p, q in zip(ring, ring[1:]):
            quad = [put(*p, deg, signs.height)[0], put(*q, deg, signs.height)[0], put(*q, deg, -0.004)[0], put(*p, deg, -0.004)[0]]
            m.face(quad, RUBBER, planar_uv(quad), None, 2.0)

    for deg, shapes in signs.groups:
        for shape in shapes:
            shape = shape.normalize()                                   # exterior clockwise, holes the other way
            x0, y0, x1, y1 = shape.bounds
            if lod.signs == "big" and (x1 - x0 < 0.2 or y1 - y0 < 0.02):
                continue
            rows = sorted(float(y) for y in side if y0 + 0.002 < y < y1 - 0.002)       # bend with the sidewall, strip by strip
            pieces = math.ceil((x1 - x0) / step) if x1 - x0 > 1.5 * step else 1
            cols = [x0 + (x1 - x0) * k / pieces for k in range(1, pieces)]
            pts, faces = cdt(shape, rows, cols)
            for f in faces:
                at = [put(*pts[i], deg, signs.height) for i in reversed(f)]     # x runs clockwise, so the winding turns over
                order = at if winding(at) else at[::-1]
                m.face([p for p, _ in order], signs.material, planar_uv([p for p, _ in order]), None, 2.0)
            if lod.signs == "raised":
                for ring in (shape.exterior, *shape.interiors):
                    walls(bent(list(ring.coords), rows, cols), deg)


# ---- metal ----------------------------------------------------------------

def baserunner_metal(m: Mesh, size: Size, lod: Lod) -> None:
    f = size.half_width / size.radius - 0.034                           # the sidewall's face at the bead
    k, t = 1.06, lod.rim_tolerance                                      # k: the whole rim's size, bolts and hub included

    def sized(prof: Profile) -> Profile:
        return simplify([(r * k, y) for r, y in prof], t)

    lip = [(0.506, f + 0.006), (0.503, f + 0.017), (0.493, f + 0.022),
           (0.482, f + 0.018), (0.475, f + 0.006), (0.471, f - 0.012), (0.462, f - 0.030)]
    disc = [(0.448, f - 0.150), (0.432, f - 0.176), (0.318, f - 0.176), (0.300, f - 0.125), (0.262, f - 0.108),
            (0.176, f - 0.108), (0.172, f - 0.108)]
    near = lod.bolts != "none"
    add_lathe(m, sized(lip + disc), PAINT, lod.turn, size)      # from the lip's widest point: the tire hides the rest
    n = max(12, lod.turn // 2)
    if near:
        add_lathe(m, sized([(0.176, f - 0.120), (0.170, f - 0.075), (0.148, f - 0.070), (0.143, f - 0.110), (0.115, f - 0.112)]), DARK, n, size)
    cap = [(0.176, f - 0.112), (0.120, f - 0.112), (0.116, f - 0.010), (0.096, f + 0.012), (0.050, f + 0.022), (0.0, f + 0.024)]
    add_lathe(m, sized(cap[1:] if near else cap), STEEL, n, size)
    if near:
        for r, y, wide in ((0.376, f - 0.176, 0.0345), (0.221, f - 0.108, 0.0295)):
            for i in range(12):
                th = TAU * i / 12
                turn = 0.618 * i % 1 * TAU / 6                          # each one stopped at its own angle
                at = (r * k * math.cos(th), r * k * math.sin(th))
                if BASERUNNER.is_detailed(size):
                    add_modelled_bolt(m, at, y, wide * k, turn, lod.bolts == "full", size)
                else:
                    add_bolt(m, at, y, wide * k, 0.006, turn, 12 if lod.bolts == "full" else 8, size)
    barrel = [(0.462, -f + 0.030), (0.471, -f + 0.012), (0.482, -f - 0.018), (0.493, -f - 0.022), (0.503, -f - 0.017), (0.506, -f - 0.006)]
    add_mount(m, [(r * k, y) for r, y in barrel], f, lod, size)


def lav_metal(m: Mesh, size: Size, lod: Lod) -> None:
    f = size.half_width / size.radius - 0.030
    k, t, near = 0.89, lod.rim_tolerance, lod.bolts != "none"           # close up, what the tire or cover hides is left out
    add_lathe(m, simplify(([] if near else [(0.590, f - 0.050)]) + [(0.601, f - 0.012), (0.597, f - 0.003), (0.588, f - 0.001), (0.580, f - 0.006), (0.574, f - 0.016), (0.440, f - 0.018)], t),
              DARK, lod.turn, size)
    notch = Notch(0.665 * k, 0.872, 0.215, 0.290) if near else None
    cover = ([] if near else [(0.665, f - 0.040)]) + [(0.665, f - 0.030), (0.615, f + 0.030), (0.0, f + 0.030)]
    add_lathe(m, [(r * k, y) for r, y in cover], PAINT, lod.turn, size, notch)
    if near:
        add_face_seam(m, 0.297 * k, f + 0.030, 3, lod.turn, size)
    barrel = [(0.574, -f + 0.016), (0.580, -f + 0.006), (0.588, -f + 0.001), (0.597, -f + 0.003), (0.601, -f + 0.012)] + ([] if near else [(0.590, -f + 0.050)])
    add_mount(m, barrel, f, lod, size)


@dataclass
class Notch:
    """Two notches in the cover, top and bottom: a straight inner cut with slanted ends out to the cover's edge."""
    edge: float
    depth: float            # height of the inner cut, share of the edge radius
    inner: float            # half widths of the cut and of the opening, share of the edge radius
    outer: float

    def corners(self) -> tuple[float, float]:
        return math.asin(self.outer), math.atan2(self.inner, self.depth)

    def angles(self, n: int) -> list[float]:
        out, mid = self.corners()
        marks = [s * q + c for c in (math.pi / 2, 1.5 * math.pi) for s, q in ((-1, out), (-1, mid), (1, 0.0), (1, mid), (1, out))]
        even = [TAU * i / n for i in range(n)]
        kept = [e for e in even if all(abs(e - q) > TAU / n * 0.45 for q in marks)]
        full = sorted(kept + marks)
        return full + [full[0] + TAU]

    def radius(self, th: float, r: float) -> float:
        if r < 0.75 * self.edge:
            return r
        c, q = abs(math.sin(th)), abs(math.cos(th))
        out, mid = self.corners()
        off = math.atan2(q, c)
        if off >= out - 1e-9:
            return r
        if off <= mid + 1e-9:
            limit = self.depth * self.edge / c
        else:
            x0, z0, x1, z1 = self.inner, self.depth, self.outer, math.sqrt(1 - self.outer ** 2)
            limit = self.edge * (x0 * (z1 - z0) - z0 * (x1 - x0)) / (q * (z1 - z0) - c * (x1 - x0))
        return min(r, limit - 0.12 * (self.edge - r))


def add_mount(m: Mesh, lip: Profile, f: float, lod: Lod, size: Size) -> None:
    """The side toward the suspension: a barrel as deep as Keen's with a flanged drum standing in it, then the axle.

    f is the rim face's distance from the tire's middle. Deeper looked silly and a drum near the rim's face too shallow
    (owner, 2026-12-25). The axle keeps Keen's sizes to meet the arm. Profiles run axle first."""
    t, k = lod.rim_tolerance, lip[0][0] / 0.462
    face, floor = -f + 0.125, -f + 0.260

    flange = [(0.205 * k, face - 0.050), (0.238 * k, face - 0.050), (0.246 * k, face - 0.042), (0.246 * k, face - 0.004)]
    drum = [(0.250 * k, face), (0.338 * k, face), (0.352 * k, face + 0.014), (0.352 * k, floor)]
    add_lathe(m, simplify(size.axle_profile() + flange + drum, t), MOUNT, min(32, lod.turn), size)
    add_lathe(m, simplify([(0.348 * k, floor), (0.440 * k, floor), (0.462 * k, floor - 0.018)] + lip, t), PAINT, lod.turn, size)
    if lod.bolts != "none":
        for i in range(10):
            add_back_nut(m, 0.293 * k, TAU * i / 10, face, 0.030 * k, size)


# ---- styles ---------------------------------------------------------------

BASERUNNER = Style(
    "Baserunner", 32,
    SectionSpec(0.507, 0.60, Shoulder(0.045, 0.030, 0.051), Shoulder(0.034, 0.028, 0.054), 0.031, 0.848, 0.034, 0, 0.533),
    baserunner_layout,
    [Lod(Detail(0.0040, 2, 2, "all", False, 0.0080, 0.26, 0.0070, 0.22, 0.0100), 64, 0.0015, "full", "raised", 0, True, buried=1),
     Lod(Detail(0.0080, 1, 1, "all", False, 0.0080, 0.26), 32, 0.003, "plain", "flat", 10, buried=1),
     Lod(Detail(0.020, 1, 1, "main", False, 0.0), 20, 0.010, "none", "flat", 45),
     Lod(Detail(0.030, 1, 1, "none", False, 0.0), 12, 0.025, "none", "big", 110)],
    (), 1.12, "5x5")
LAV = Style(
    "LAV", 20,
    SectionSpec(0.592, 0.67, Shoulder(0.055, 0.022, 0.080), Shoulder(0.044, 0.020, 0.089), 0.025, 0.880, 0.026, 0),
    lav_layout,
    [Lod(Detail(0.0040, 1, 2, "all", True, 0.0070, 0.28, 0.0050, 0.20, 0.0090), 64, 0.0015, "full", "raised", 0, True, buried=1),
     Lod(Detail(0.0080, 1, 2, "all", False, 0.0070, 0.28), 32, 0.003, "plain", "flat", 10, buried=1),
     Lod(Detail(0.020, 1, 2, "main", False, 0.0), 20, 0.010, "none", "flat", 45),
     Lod(Detail(0.030, 1, 1, "none", False, 0.0), 12, 0.025, "none", "none", 110)],
    (0.62,), 1.12)
# 2/5 of the way from the rim to the lugs' ends (owner, 2026-12-25)
SIGNS = {"Baserunner": Signs(0.661, stripes(0.661) + triangles(1.0, -0.0185, 28), 0.004, WHITE),
         "LAV": Signs(0.707, triangles(0.75, 0.0, 0), 0.004, WHITE)}        # level with the middle, between the cover's notches
METAL = {"Baserunner": baserunner_metal, "LAV": lav_metal}


# ---- Blender --------------------------------------------------------------

def smooth_normals(m: Mesh) -> np.ndarray:
    """Fill the missing corner normals: the area-weighted mean of the faces round the point within the angle."""
    p, ends = np.array(m.corners), m.starts[1:] + [len(m.corners)]
    face = np.array([np.cross(p[s:e] - p[s], np.roll(p[s:e], -1, 0) - p[s]).sum(0) for s, e in zip(m.starts, ends)])
    owner = np.repeat(np.arange(len(m.starts)), np.array(ends) - np.array(m.starts))
    bevel = np.array(m.limits) == BEVEL
    walls = (np.array(m.materials) == WALL) & ~bevel
    area = np.linalg.norm(face, axis=1)
    unit = face / np.maximum(area, 1e-12)[:, None]
    at: dict[tuple[int, int, int], list[int]] = {}
    for i, c in enumerate(m.corners):
        at.setdefault(tuple(round(v * 5000) for v in c), []).append(int(owner[i]))
    out = np.zeros((len(m.corners), 3))
    cos = np.cos(np.radians(m.limits))
    for i, (c, n) in enumerate(zip(m.corners, m.normals)):
        if n is None:
            near = np.array(at[tuple(round(v * 5000) for v in c)])
            f = owner[i]
            near = near[unit[near] @ unit[f] > cos[f]]
            if bevel[f] and walls[near].any():            # a bevel takes the bigger face's light, as Keen's do
                near = near[walls[near]]
            elif walls[f]:                                             # a groove wall bends smoothly with the tire, its bevels aside
                near = near[walls[near]]
            s = (unit[near] * area[near][:, None]).sum(0)
            out[i] = s / max(np.linalg.norm(s), 1e-12)
        else:
            out[i] = n
    return out


def link_material(name: str) -> bpy.types.Material:
    have = bpy.data.materials.get(name)
    if have:
        return have
    with bpy.data.libraries.load(MATERIALS, link=True) as (src, dst):
        dst.materials = [name]
    return dst.materials[0]


def to_object(m: Mesh, name: str) -> bpy.types.Object:
    normals = smooth_normals(m)
    index: dict[tuple[int, int, int], int] = {}
    verts, faces, corner = [], [], []
    names = sorted(set(m.materials))
    slots: list[int] = []
    for f in range(len(m.materials)):
        ids: list[int] = []
        used = []
        first, last = m.starts[f], m.starts[f + 1] if f + 1 < len(m.starts) else len(m.corners)
        for i in range(first, last):
            key = tuple(round(v * 20000) for v in m.corners[i])
            if key not in index:
                index[key] = len(verts)
                verts.append(m.corners[i])
            if index[key] not in ids:                                   # corners in one place are one corner
                ids.append(index[key])
                used.append(i)
        if len(ids) > 2:
            faces.append(ids)
            corner += used
            slots.append(names.index(m.materials[f]))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    if len(me.polygons) != len(faces):
        raise RuntimeError("Blender dropped faces of " + name)
    for n in names:
        me.materials.append(link_material(n))
    me.polygons.foreach_set("material_index", slots)
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.array([m.uvs[i] for i in corner], np.float32).ravel())
    me.shade_smooth()
    me.normals_split_custom_set([tuple(normals[i]) for i in corner])
    return bpy.data.objects.new(name, me)


def tire_mesh(style: Style, size: Size, lod: Lod, turn: int) -> Mesh:
    size = style.fit(size)
    m, sec = Mesh(), Section(spec(style, size))
    add_tire(m, style, size, sec, lod, turn)
    add_signs(m, SIGNS[style.name], size, skin(style, size, sec, lod), lod)
    METAL[style.name](m, size, lod)
    return m


def to_beveled_object(m: Mesh, name: str) -> bpy.types.Object:
    """Keen's shading for bevels: every strip takes the light of the bigger faces beside it, and only corners near 90 degrees stay hard."""
    names = sorted(set(m.materials))
    ends = m.starts[1:] + [len(m.corners)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(m.corners, [], [list(range(s, e)) for s, e in zip(m.starts, ends)])
    for n in names:
        me.materials.append(link_material(n))
    me.polygons.foreach_set("material_index", [names.index(n) for n in m.materials])
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(m.uvs, np.float32).ravel())
    bm = bmesh.new()
    bm.from_mesh(me)
    strip = bm.faces.layers.int.new("bevel")
    for f, limit in zip(bm.faces, m.limits):
        f[strip] = limit == BEVEL or names[f.material_index] == EDGE
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2.5e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    close_joints(bm)
    bm.normal_update()
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = len(e.link_faces) < 2 or (len(e.link_faces) == 2 and not is_hard(e, names, strip, m.hard))
    normals = set_lights(bm, bevel_normals(bm, names, m.ground), m.lights)
    bm.faces.layers.int.remove(bm.faces.layers.int["bevel"])
    bm.to_mesh(me)
    bm.free()
    me.normals_split_custom_set(normals)
    return bpy.data.objects.new(name, me)


def close_joints(bm: bmesh.types.BMesh) -> None:
    """Gives an edge every point of its neighbours that lies along it. Without them the game's rounding of positions, 4 to 9 mm this far
    from the middle, moves the point off the line and the sky shows through the crack."""
    for _ in range(6):
        split_at_straight_corners([f for f in bm.faces if len(f.verts) > 3])
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < NO_WIDTH * max(e.calc_length() for e in f.edges)], context="FACES_ONLY")
        loose = [v for v in bm.verts if any(e.is_boundary for e in v.link_edges)]
        tree = KDTree(len(loose))
        for i, vert in enumerate(loose):
            tree.insert(vert.co, i)
        tree.balance()
        splits = [(edge, found) for edge in bm.edges if edge.is_boundary for found in [points_along(edge, loose, tree)] if found]
        if not splits:
            break
        welds = dict[bmesh.types.BMVert, bmesh.types.BMVert]()
        for edge, found in splits:
            start, end = edge.verts
            done = 0.0
            for share, vert in found:
                _, new = bmesh.utils.edge_split(edge, start, (share - done) / (1 - done))
                edge = next(e for e in new.link_edges if end in e.verts)
                start, done = new, share
                welds[new] = vert
        bmesh.ops.weld_verts(bm, targetmap=welds)


def split_at_straight_corners(faces: list[bmesh.types.BMFace]) -> None:
    """Cuts each face from any corner that lies on a straight side to the point farthest from that side. Left to the exporter, such a
    face can lose a piece with no width, which opens the crack again."""
    while faces:
        face = faces.pop()
        corner = max(face.loops, key=lambda loop: loop.calc_angle())
        if len(face.verts) < 4 or corner.calc_angle() < STRAIGHT:
            continue
        before, after = corner.link_loop_prev.vert, corner.link_loop_next.vert
        way = (after.co - before.co).normalized()
        others = [v for v in face.verts if v not in (corner.vert, before, after)]
        off = [(v.co - before.co).cross(way).length for v in others]
        far = max((v for v, long in zip(others, off) if long > 0.8 * max(off)), key=lambda v: (v.co - corner.vert.co).length)       # of two about as far, the longer cut: no sliver
        faces += [face, bmesh.utils.face_split(face, corner.vert, far)[0]]


def points_along(edge: bmesh.types.BMEdge, loose: list[bmesh.types.BMVert], tree: KDTree) -> list[tuple[float, bmesh.types.BMVert]]:
    """Open points on an open edge, with their share of the way along it, nearest its start first."""
    start, way = edge.verts[0].co, edge.verts[1].co - edge.verts[0].co
    long = way.length
    out: list[tuple[float, bmesh.types.BMVert]] = []
    for point, i, _ in tree.find_range(start + way / 2, long / 2):
        share = (point - start).dot(way) / long ** 2
        if loose[i] in edge.verts or not 0 < share < 1 or (point - start - way * share).length > JOINT:
            continue
        if any(loose[i] in face.verts for face in edge.link_faces):
            continue
        out.append((share, loose[i]))
    return sorted(out, key=lambda pair: pair[0])


def set_lights(bm: bmesh.types.BMesh, normals: list[Vector], lights: list[tuple[Vector, Vector]]) -> list[Vector]:
    """Corners at a point whose light was set by hand take that light."""
    if not lights:
        return normals
    tree = KDTree(len(lights))
    for i, (point, _) in enumerate(lights):
        tree.insert(point, i)
    tree.balance()
    nearest = [tree.find(vert.co) for vert in bm.verts]
    corners = [loop.vert.index for face in bm.faces for loop in face.loops]
    return [lights[nearest[corner][1]][1] if nearest[corner][2] < 5e-4 else normal for corner, normal in zip(corners, normals)]


def bevel_normals(bm: bmesh.types.BMesh, names: list[str], ground: Callable[[Vector], Vector] | None) -> list[Vector]:
    """Each corner's light: the mean of the faces round it up to the hard edges, each by its share of the point. Bevels count only where nothing else meets,
    and where a curve runs into a flat face across the axle, the flat face's light holds, so the face stays even. The foot of a tread block takes the tyre's."""
    out: list[Vector] = []
    strip, rubber = bm.faces.layers.int["bevel"], {i for i, n in enumerate(names) if n == EDGE}
    for face in bm.faces:
        for loop in face.loops:
            if ground and loop.vert.is_boundary and all(f.material_index in rubber for f in loop.vert.link_faces):
                out.append(ground(loop.vert.co))
                continue
            fan = smooth_fan(loop)
            plain = [near for near in fan if not near.face[strip]] or fan
            plain = [near for near in plain if abs(near.face.normal.z) > 0.99999] or plain
            out.append(sum((near.face.normal * near.calc_angle() for near in plain), Vector()).normalized())
    even_seams(bm, rubber, out)
    return out


def even_seams(bm: bmesh.types.BMesh, rubber: set[int], normals: list[Vector]) -> None:
    """Where a texture seam cuts through the middle of a rubber bevel, the new point takes its light from the bevel's edges, or it would glint."""
    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    corners = [loop.vert.index for face in bm.faces for loop in face.loops]
    light = dict(zip(corners, normals))
    inside = {v.index for v in bm.verts if len(v.link_faces) == 4 and not v.is_boundary and all(f.material_index in rubber and f.normal.angle(light[v.index]) < 0.1 for f in v.link_faces)}
    even: dict[int, Vector] = {}
    for i in inside:
        ends = [(edge.other_vert(bm.verts[i]).index, edge.calc_length()) for edge in bm.verts[i].link_edges]
        even[i] = sum((light[end] / length ** 2 for end, length in ends if end not in inside), Vector()).normalized()
    for k, corner in enumerate(corners):
        normals[k] = even.get(corner, normals[k])


def smooth_fan(loop: bmesh.types.BMLoop) -> list[bmesh.types.BMLoop]:
    """The corners round a point that no hard edge parts from this one."""
    at = {near.face: near for near in loop.vert.link_loops}
    fan, todo = [loop.face], [loop.face]
    while todo:
        face = todo.pop()
        for edge in loop.vert.link_edges:
            if not edge.smooth or face not in edge.link_faces:
                continue
            new = [f for f in edge.link_faces if f not in fan]
            fan += new
            todo += new
    return [at[f] for f in fan]


def is_hard(edge: bmesh.types.BMEdge, names: list[str], strip: bmesh.types.BMLayerItem, limit: float) -> bool:
    a, b = edge.link_faces
    materials = [names[f.material_index] for f in (a, b)]
    if all(n.startswith("Painted") for n in materials) and not (a[strip] or b[strip]):
        flat = sorted(abs(f.normal.z) for f in (a, b))
        if flat[1] > 0.99999 > 0.90 > flat[0]:                          # flat disc and hub faces keep their own light, but a bend's first piece runs on smooth
            return True
    bend = math.degrees(edge.calc_face_angle(0))
    return bend > limit or (bend > 27 and materials[0] == materials[1] == STEEL and not (a[strip] or b[strip]))


@dataclass
class Look:
    """One entry of the wheel look list."""
    name: str
    lods: list[Lod] | list[RollerLod] | list[monster.MonsterLod]
    mesh: Callable[..., Mesh]           # (size, lod, turn)
    to_object: Callable[[Mesh, str], bpy.types.Object] = to_object
    stage: str = ""                     # "_BS1" and up: a build stage, the same for both sides


LOOKS = [Look(s.name, s.lods, partial(tire_mesh, s)) for s in (BASERUNNER, LAV)] + [Look("Mecanum", LODS, mecanum_mesh), Look("Monster", monster.LODS, partial(monster.monster_mesh, small=OPT.small), to_beveled_object)]
STAGES = [Look("Monster", monster.LODS, partial(monster.monster_mesh, stage=s, small=OPT.small), to_beveled_object, "_BS%d" % (i + 1)) for i, s in enumerate(monster.STAGES)]


def collision_radius(size: Size) -> float:
    return COLLISION_7X7 if size.name == "7x7" else COLLISION * size.radius


def add_collision(s: bpy.types.Scene, col: bpy.types.Collection, size: Size, name: str) -> None:
    """A sphere as big as the tire it replaces has. A swap keeps the wheel's own collision; without one here the game makes a box."""
    shrink = SMALL_SCALE if OPT.small else 1.0
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=shrink * collision_radius(size), matrix=Matrix.Translation((0, 0, shrink * size.middle)))
    me = bpy.data.meshes.new(name + "_collision")
    bm.to_mesh(me)
    bm.free()
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", [v for loop in me.loops for v in me.vertices[loop.vertex_index].co.xy])
    ob = bpy.data.objects.new(name + "_collision", me)
    col.objects.link(ob)
    with bpy.context.temp_override(scene=s, view_layer=s.view_layers[0], object=ob, active_object=ob, selected_objects=[ob]):
        bpy.ops.rigidbody.object_add()
    ob.rigid_body.collision_shape = "SPHERE"


def dummy_name(look: Look, turn: int) -> str:
    """Blender names are unique in a file, so each model numbers its attach point the way Keen's mirrored tire does (wheel001)."""
    number = 2 * (LOOKS + STAGES).index(look) + (turn < 0)
    return "wheel%03d" % number if number else "wheel"


def make_scene(look: Look, size: Size, turn: int) -> None:
    name = ("Small" if OPT.small else "") + "Wheel%s%s%s" % (look.name, size.name, look.stage or ("" if turn == 1 else "mirrored"))
    s = bpy.data.scenes.new(name)
    s.seut.sceneType, s.seut.subtypeId, s.seut.gridScale = "mainScene", name, "large"
    s = bpy.data.scenes[name]
    with bpy.context.temp_override(scene=s, view_layer=s.view_layers[0]):
        bpy.ops.scene.recreate_collections()
    cols = {c.name.split(" (")[0]: c for c in s.collection.children_recursive}
    cell = 2.5
    s.seut.bBox_X = s.seut.bBox_Y = math.ceil(2 * size.radius / cell)
    s.seut.bBox_Z = 2 * math.ceil((size.middle + collision_radius(size)) / cell)
    add_collision(s, cols["Collision - Main"], size, name)
    for i, lod in enumerate(look.lods):
        kind = "Main" if i == 0 else "LOD%d" % i
        m = look.mesh(size, lod, turn)
        ob = look.to_object(m, name if i == 0 else "%s_%s" % (name, kind))
        cols[kind].objects.link(ob)
        if i:
            cols[kind].seut.lod_distance = round(lod.distance * size.radius / SIZES["3x3"].radius)      # the same size on screen
        print("BUILT", ob.name, sum(len(p.vertices) - 2 for p in ob.data.polygons), "triangles")
        if i == 0:
            dummy = bpy.data.objects.new(dummy_name(look, turn), None)
            dummy.empty_display_type, dummy.empty_display_size = "CUBE", 1.0
            dummy.location, dummy.scale = (0, 0, size.dummy), [DUMMY_SIZE] * 3
            dummy.rotation_euler = (0, 0, math.pi)                      # faces the way Keen's does
            cols[kind].objects.link(dummy)
            dummy.parent = ob
    s.seut.export_exportPath, s.seut.mod_path = str(CONTENT / "Models"), str(CONTENT)
    s.seut.export_sbc_type, s.seut.export_largeGrid, s.seut.export_smallGrid = "none", True, False


def main() -> None:
    size = SIZES[OPT.size]
    if OPT.small:
        dummy, axle = SMALL[size.name]
        size = replace(size, middle=SMALL_MIDDLE.get(size.name, size.middle), dummy=dummy, axle=axle, lift=5 * size.lift)        # the usual decal gap once shrunk
        (CONTENT / "Models").mkdir(parents=True, exist_ok=True)         # SEUT's missing-folder popup crashes background Blender
    # the 7x7 is a wheel of its own, not a look on Keen's, so it brings its build stages; the small one has two, as Keen's small 5x5 does
    stages = [STAGES[0], STAGES[2]] if OPT.small else STAGES
    for look in LOOKS[-1:] + stages if size.name == "7x7" else LOOKS:
        if OPT.only in ("", look.name):
            for turn in (1,) if look.stage else (1, -1):
                make_scene(look, size, turn)
    bpy.ops.wm.save_as_mainfile(filepath=OPT.out)


main()
