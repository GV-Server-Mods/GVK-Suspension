"""Build the wheel look models (Docs/design/wheel-look-picker.md) as SEUT scenes in one .blend.

    blender -b --python build.py -- <out.blend> [--shapely <folder>] [--only Baserunner|LAV]

Blender keeps the add-ons on (no --factory-startup): SEUT makes the scenes. The wheel's axle is Blender Z, its outer
face +Z, as in Keen's tires. The plain model is the right-hand wheel (Keen's "Wheel Suspension 3x3 Right"); the
mirrored one turns the tread round but not the lettering. shapely: `<blender's python> -m pip install --target
<folder> --no-deps shapely`. Export afterwards with se-dev-blender's scripts/export_scenes.py.
"""
import argparse
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import bmesh
import bpy
import numpy as np

ARGS = argparse.ArgumentParser()
ARGS.add_argument("out")
ARGS.add_argument("--shapely", default="")
ARGS.add_argument("--only", default="")
OPT = ARGS.parse_args(sys.argv[sys.argv.index("--") + 1:])
sys.path[:0] = [p for p in (str(Path(__file__).parent), OPT.shapely) if p]

from mathutils import Matrix, Vector  # noqa: E402
from mathutils.geometry import delaunay_2d_cdt  # noqa: E402
from shapely import Point, Polygon, box  # noqa: E402

from lettering import text  # noqa: E402
from tire import Detail, Facets, Layout, Section, SectionSpec, Shoulder, baserunner_layout, join_flats, lav_layout, triangulate  # noqa: E402

TAU = math.tau
UV_PER_M = 0.40                         # Keen's tile scale on the stock tires (measured 0.39 to 0.42)
CONTENT = Path(__file__).resolve().parents[3] / "Content"
MATERIALS = r"C:\SE_Assets\Materials\Materials.blend"
# Keen's own split on its tires: smooth rubber on the lug tops, dry rubber on the groove walls, scratched on the bevels
RUBBER, WALL, EDGE = "RubberWheels", "RubberDry", "RubberWheelsScratched"
PAINT, STEEL, DARK, MOUNT, WHITE = "PaintedMetal_Colorable", "Metal_Dull", "PaintedMetal_VeryDark", "PaintedMetal_Darker", "PlasticWhite"
ZONE_MATERIAL = {"top": RUBBER, "side": RUBBER, "floor": RUBBER, "wall": WALL, "edge": EDGE}
V3 = tuple[float, float, float]
Profile = list[tuple[float, float]]     # (radius, distance out along the axle from the tire's middle), in tire radii


@dataclass
class Size:
    """Stock tire measures, metres (read from Keen's .mwm)."""
    name: str
    radius: float
    half_width: float
    middle: float           # the tire's middle along the axle
    dummy: float            # where the suspension attaches
    dummy_size: float
    collision: float


SIZES = [Size("3x3", 3.85, 1.588, 0.8765, -1.711, 0.659, 3.4)]


@dataclass
class Lod:
    detail: Detail
    turn: int               # segments round the rim
    rim_tolerance: float
    bolts: str              # "full", "plain" or "none"
    letters: str            # "outline", "solid", "flat" or "none"
    distance: int           # metres where this LOD takes over
    ridges: bool = False


@dataclass
class Mesh:
    """Loose faces; corner normals are given, or None to be worked out from the neighbours."""
    starts: list[int] = field(default_factory=list)          # first corner of each face
    corners: list[V3] = field(default_factory=list)
    normals: list[V3 | None] = field(default_factory=list)
    uvs: list[tuple[float, float]] = field(default_factory=list)
    materials: list[str] = field(default_factory=list)
    limits: list[float] = field(default_factory=list)       # smoothing angle of each face's worked-out normals

    def face(self, pts: list[V3], mat: str, uvs: list[tuple[float, float]], normals: list[V3 | None] | None = None,
            limit: float = 38.0) -> None:
        self.starts.append(len(self.corners))
        self.corners += pts
        self.uvs += uvs
        self.normals += normals or [None] * len(pts)
        self.materials.append(mat)
        self.limits.append(limit)


def planar_uv(pts: list[V3]) -> list[tuple[float, float]]:
    a, b, c = (np.array(p) for p in pts[:3])
    n = np.cross(b - a, c - a)
    axis = int(np.argmax(np.abs(n)))
    keep = [i for i in range(3) if i != axis]
    return [(p[keep[0]] * UV_PER_M, p[keep[1]] * UV_PER_M) for p in pts]


# ---- tire -----------------------------------------------------------------

@dataclass
class Style:
    name: str
    pitches: int
    section: SectionSpec
    layout: object
    lods: list[Lod]
    ridges: tuple[float, ...]
    alternate_sides: bool


def spec(style: Style, size: Size) -> SectionSpec:
    s = style.section
    return SectionSpec(s.rim, s.widest, s.lug, s.body, s.lug_height, s.lug_end, s.tuck, size.half_width / size.radius)


def skin(style: Style, sec: Section, lod: Lod) -> Facets:
    """The outer half as this LOD draws it, raised rings included."""
    rings = [(float(np.interp(-r, -sec.curves[:, 0], sec.u)), 0.006) for r in style.ridges] if lod.ridges else []
    return Facets(sec, lod.detail.tolerance, rings)


def add_tire(m: Mesh, style: Style, size: Size, sec: Section, lod: Lod, turn: int) -> None:
    """turn: 1 for the right-hand wheel, -1 mirrored."""
    pitch = TAU / style.pitches
    uv_turn = round(TAU * size.radius * UV_PER_M) / TAU                 # whole tiles round the tire, so the UVs close
    for side in (1, -1):                                                # 1 = outer face
        facets = skin(style, sec, lod) if side == 1 else Facets(sec, lod.detail.tolerance, [])
        odd = 1 if side == 1 or not style.alternate_sides else 0
        layout: Layout = style.layout(pitch, sec.u_lug_end, odd, lod.detail)
        patch = triangulate(layout, facets, lod.detail)
        spot: list[tuple[float, float, float]] = []
        for (u, a), lug in zip(patch.points, patch.lug):
            c = facets.at(u)
            r, y = c[2] + lug * (c[0] - c[2]), c[3] + lug * (c[1] - c[3])
            spot.append((r * size.radius, y * size.radius, a))
        level = {"top": 0, "side": 0, "floor": 1}
        for k in range(style.pitches // 2):
            for t, zone in zip(patch.faces, patch.zones):
                pts, uvs, normals = [], [], []
                for i in t:
                    r, y, a = spot[i]
                    u = patch.points[i][0]
                    th = turn * (a + 2 * k * pitch)
                    pts.append((r * math.cos(th), r * math.sin(th), size.middle + side * y))
                    uvs.append(((a + 2 * k * pitch) * uv_turn, side * u * size.radius * UV_PER_M))
                    if zone in level:
                        nr, ny = facets.normal(u, level[zone])
                        normals.append((nr * math.cos(th), nr * math.sin(th), side * ny))
                    elif u > sec.u_lug_end - 1e-4 or (zone == "edge" and patch.lug[i] > 0.999):    # grooves fade into the sidewall
                        nr, ny = facets.normal(u, 0)
                        normals.append((nr * math.cos(th), nr * math.sin(th), side * ny))
                    else:
                        normals.append(None)
                if side * turn > 0:
                    pts, uvs, normals = pts[::-1], uvs[::-1], normals[::-1]
                if zone == "wall":
                    uvs = planar_uv(pts)
                m.face(pts, ZONE_MATERIAL[zone], uvs, normals, 60.0 if zone == "edge" else 6.0)


# ---- lettering ------------------------------------------------------------

@dataclass
class Words:
    words: str
    cap: float
    stretch: float
    weight: float
    spacing: float
    radius: float           # tire radii, middle of the letters
    angles: tuple[float, float]
    height: float
    material: str


def cdt(shape: Polygon, rows: list[float]) -> tuple[list[tuple[float, float]], list[tuple[int, ...]]]:
    verts, edges = [], []
    paths = [list(r.coords) for p in getattr(shape, "geoms", [shape]) for r in (p.exterior, *p.interiors)]
    x0, _, x1, _ = shape.bounds
    for y in rows:
        cut = shape & box(x0 - 1, y, x1 + 1, y + 1)
        paths += [list(g.coords) for g in getattr(cut.boundary, "geoms", [cut.boundary])]
    for path in paths:
        start = len(verts)
        verts += [Vector(p) for p in path]
        edges += [(start + i, start + i + 1) for i in range(len(path) - 1)]
    points, _, faces, *_ = delaunay_2d_cdt(verts, edges, [], 0, 1e-5)
    pts = [(p.x, p.y) for p in points]
    inside = [tuple(f) for f in faces if shape.contains(Point(sum(pts[i][0] for i in f) / 3, sum(pts[i][1] for i in f) / 3))]
    strips = [("", int(np.searchsorted(sorted(rows), sum(pts[i][1] for i in f) / 3)), 0) for f in inside]
    return pts, join_flats(pts, inside, strips)[0]


def add_letters(m: Mesh, w: Words, size: Size, facets: Facets, mode: str) -> None:
    if mode == "none" or (mode == "flat" and w.material != WHITE):
        return
    side = facets.points[facets.u >= facets.u_lug_end, 0] - w.radius
    rows = [float(y) for y in side if abs(y) < 0.48 * w.cap]             # bend with the sidewall, strip by strip

    def put(x: float, y: float, deg: float, h: float) -> tuple[V3, V3]:
        r = w.radius + y
        u = facets.u_at(r)
        nr, ny = facets.normal(u, 0)
        c = facets.at(u)
        th = math.radians(deg) - x / w.radius
        rr, yy = (c[0] + h * nr) * size.radius, (c[1] + h * ny) * size.radius
        return ((rr * math.cos(th), rr * math.sin(th), size.middle + yy), (nr * math.cos(th), nr * math.sin(th), ny))

    def face(shape: Polygon, deg: float, h: float) -> None:
        pts, tris = cdt(shape, rows)
        for t in tris:
            at = [put(*pts[i], deg, h) for i in reversed(t)]            # x runs clockwise, so the winding turns over
            order = at if winding(at) else at[::-1]
            m.face([p for p, _ in order], w.material, planar_uv([p for p, _ in order]), None, 2.0)

    def winding(at: list[tuple[V3, V3]]) -> bool:
        p = np.array([q for q, _ in at])
        return float(np.cross(p - p[0], np.roll(p, -1, 0) - p[0]).sum(0) @ np.array(at[0][1])) > 0

    def walls(ring: list[tuple[float, float]], deg: float, low: float, high: float) -> None:
        """Side faces under one closed outline, facing right of the walking direction (shapely outlines run clockwise)."""
        for p, q in zip(ring, ring[1:]):
            a, b = put(*p, deg, high)[0], put(*q, deg, high)[0]
            c, d = put(*q, deg, low)[0], put(*p, deg, low)[0]
            m.face([a, d, c, b], w.material, planar_uv([a, d, c, b]), None, 2.0)

    sink = -0.004
    for deg in w.angles:
        for letter in text(w.words, w.cap, w.weight, w.spacing, w.stretch):
            letter = letter.normalize()                                 # exterior clockwise, holes the other way
            loops = [list(letter.exterior.coords)] + [list(r.coords) for r in letter.interiors]
            inner = letter.buffer(-0.17 * w.weight * w.cap * 1.6, join_style="mitre") if mode == "outline" else Polygon()
            if inner.is_empty or inner.geom_type != "Polygon":
                face(letter, deg, w.height)
            else:
                inner = inner.normalize()
                face(letter - inner, deg, w.height)
                face(inner, deg, 0.35 * w.height)
                for r in [inner.exterior, *inner.interiors]:
                    walls(list(r.coords)[::-1], deg, 0.35 * w.height, w.height)
            if mode != "flat":
                for loop in loops:
                    walls(loop, deg, sink, w.height)


# ---- metal ----------------------------------------------------------------

def simplify(prof: Profile, tolerance: float) -> Profile:
    from shapely import LineString
    return list(LineString(prof).simplify(tolerance).coords) if tolerance else prof


def profile_normals(prof: Profile, limit: float = 50.0) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """(start, end) normals of each strip: the mean of both strips at a joint, or the strip's own where it turns hard."""
    d = np.diff(np.array(prof), axis=0)
    own = np.stack([d[:, 1], -d[:, 0]], 1) / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-12)[:, None]
    ends = [[o, o] for o in own]
    for i in range(len(own) - 1):
        if own[i] @ own[i + 1] > math.cos(math.radians(limit)):
            mean = (own[i] + own[i + 1]) / np.linalg.norm(own[i] + own[i + 1])
            ends[i][1] = ends[i + 1][0] = mean
    return [((float(a[0]), float(a[1])), (float(b[0]), float(b[1]))) for a, b in ends]


def add_lathe(m: Mesh, prof: Profile, mat: str, n: int, size: Size, shape: object = None) -> None:
    """Spin a profile; seen from its lit side the profile runs from the rim's edge toward the axle, outer face up."""
    angles = [TAU * i / n for i in range(n + 1)] if shape is None else shape.angles(n)
    joints = profile_normals(prof)
    for th0, th1 in zip(angles, angles[1:]):
        for ((r0, y0), (r1, y1)), (n0, n1) in zip(zip(prof, prof[1:]), joints):
            def at(r: float, y: float, th: float) -> V3:
                rr = shape.radius(th, r) if shape else r
                return (rr * size.radius * math.cos(th), rr * size.radius * math.sin(th), size.middle + y * size.radius)
            quad = [at(r0, y0, th0), at(r0, y0, th1), at(r1, y1, th1), at(r1, y1, th0)]
            lit = [(nr * math.cos(th), nr * math.sin(th), ny) for (nr, ny), th in ((n0, th0), (n0, th1), (n1, th1), (n1, th0))]
            ids = [i for i in range(4) if math.dist(quad[i], quad[i - 1]) > 1e-5]
            pts = [quad[i] for i in ids]
            m.face(pts, mat, planar_uv(pts), None if shape else [lit[i] for i in ids])


def add_stud(m: Mesh, r: float, th: float, base: float, size_: float, height: float, sides: int, bevel: float, mat: str, size: Size,
             out: int = 1) -> None:
    """A many-sided stud standing along the axle, out (1) or toward the suspension (-1), with a bevelled top edge."""
    def put(pts: list[V3]) -> None:
        pts = pts[::out]
        m.face(pts, mat, planar_uv(pts))

    c = (r * math.cos(th), r * math.sin(th))
    def ring(rad: float, y: float) -> list[V3]:
        return [((c[0] + rad * math.cos(th + TAU * i / sides)) * size.radius, (c[1] + rad * math.sin(th + TAU * i / sides)) * size.radius,
                 size.middle + y * size.radius) for i in range(sides)]
    rings = [ring(size_, base), ring(size_, base + out * (height - bevel))]
    if bevel:
        rings.append(ring(size_ - bevel, base + out * height))
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            put([a[i], a[j], b[j], b[i]])
    put(rings[-1])


def baserunner_metal(m: Mesh, size: Size, lod: Lod) -> None:
    f = size.half_width / size.radius - 0.034                           # the sidewall's face at the bead
    t = lod.rim_tolerance
    lip = [(0.470, f - 0.050), (0.482, f - 0.022), (0.499, f - 0.006), (0.506, f + 0.006), (0.503, f + 0.017), (0.493, f + 0.022),
           (0.482, f + 0.018), (0.475, f + 0.006), (0.471, f - 0.012), (0.462, f - 0.030)]
    disc = [(0.448, f - 0.150), (0.425, f - 0.172), (0.375, f - 0.180), (0.325, f - 0.168), (0.300, f - 0.125), (0.262, f - 0.108),
            (0.176, f - 0.108), (0.172, f - 0.108)]
    add_lathe(m, simplify(lip + disc, t), PAINT, lod.turn, size)
    n = max(12, lod.turn // 2)
    if lod.bolts != "none":
        add_lathe(m, simplify([(0.176, f - 0.120), (0.170, f - 0.075), (0.148, f - 0.070), (0.143, f - 0.110), (0.115, f - 0.112)], t), DARK, n, size)
    add_lathe(m, simplify([(0.176, f - 0.112), (0.120, f - 0.112), (0.116, f - 0.010), (0.096, f + 0.012), (0.050, f + 0.022), (0.0, f + 0.024)], t), STEEL, n, size)
    if lod.bolts != "none":
        full = lod.bolts == "full"
        for r, y, washer, head in ((0.376, f - 0.181, 0.043, 0.034), (0.221, f - 0.110, 0.037, 0.030)):
            for i in range(12):
                th = TAU * i / 12
                if full:
                    add_stud(m, r, th, y, washer, 0.011, 14, 0, STEEL, size)
                add_stud(m, r, th, y, head, 0.044, 6, 0.005 if full else 0, STEEL, size)
    barrel = [(0.462, -f + 0.030), (0.471, -f + 0.012), (0.482, -f - 0.018), (0.493, -f - 0.022), (0.503, -f - 0.017), (0.506, -f - 0.006), (0.499, -f + 0.006), (0.470, -f + 0.050)]
    add_mount(m, barrel, f, lod, size)


def lav_metal(m: Mesh, size: Size, lod: Lod) -> None:
    f = size.half_width / size.radius - 0.030
    k, t = 0.89, lod.rim_tolerance
    add_lathe(m, simplify([(0.590, f - 0.050), (0.601, f - 0.012), (0.597, f - 0.003), (0.588, f - 0.001), (0.580, f - 0.006), (0.574, f - 0.016), (0.440, f - 0.018)], t),
              DARK, lod.turn, size)
    notch = Notch(0.665 * k, 0.872, 0.215, 0.290) if lod.bolts != "none" else None
    cover = [(0.665, f - 0.040), (0.665, f - 0.030), (0.615, f + 0.030), (0.305, f + 0.030)]
    add_lathe(m, [(r * k, y) for r, y in cover], PAINT, lod.turn, size, notch)
    seam = [(0.305, f + 0.030), (0.302, f + 0.018), (0.292, f + 0.018), (0.289, f + 0.030), (0.0, f + 0.030)]
    add_lathe(m, simplify([(r * k, y) for r, y in seam], t), PAINT, lod.turn, size, notch)
    barrel = [(0.574, -f + 0.016), (0.580, -f + 0.006), (0.588, -f + 0.001), (0.597, -f + 0.003), (0.601, -f + 0.012), (0.590, -f + 0.050)]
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
    """The side toward the suspension: a drum and flange that fill the rim (owner, 2026-12-25), then the axle.

    f is the rim face's distance from the tire's middle. Keen's suspension starts 1.4 m in from the wheel block's
    middle, so the flange stays short of that; the axle keeps Keen's sizes to meet the arm. Profiles run axle first."""
    t, k = lod.rim_tolerance, lip[0][0] / 0.462

    def metres(r: float, y: float) -> tuple[float, float]:
        return r / 3.85, (y * size.radius / 3.85 - size.middle) / size.radius

    axle = [metres(*p) for p in ((0.0, -2.24), (0.27, -2.24), (0.31, -2.20), (0.31, -1.77), (0.50, -1.77), (0.55, -1.72), (0.55, -1.08), (0.60, -1.00))]
    flange = [(0.205 * k, -f - 0.050), (0.238 * k, -f - 0.050), (0.246 * k, -f - 0.042), (0.246 * k, -f - 0.004)]
    drum = [(0.250 * k, -f), (0.372 * k, -f), (0.386 * k, -f + 0.014), (0.386 * k, -f + 0.062)]
    add_lathe(m, simplify(axle + flange + drum, t), MOUNT, lod.turn, size)
    add_lathe(m, simplify([(0.386 * k, -f + 0.062), (0.440 * k, -f + 0.062), (0.462 * k, -f + 0.048)] + lip, t), PAINT, lod.turn, size)
    if lod.bolts != "none":
        full = lod.bolts == "full"
        for i in range(10):
            add_stud(m, 0.309 * k, TAU * i / 10, -f, 0.024 * k, 0.026, 6, 0.004 if full else 0, STEEL, size, -1)


# ---- styles ---------------------------------------------------------------

BASERUNNER = Style(
    "Baserunner", 32,
    SectionSpec(0.478, 0.58, Shoulder(0.045, 0.030, 0.102), Shoulder(0.034, 0.028, 0.105), 0.031, 0.848, 0.034, 0),
    baserunner_layout,
    [Lod(Detail(0.0026, 2, 2, "all", True, 0.0074, 0.24), 64, 0.0, "full", "outline", 0, True),
     Lod(Detail(0.0080, 1, 1, "all", True, 0.0), 32, 0.003, "plain", "solid", 10),
     Lod(Detail(0.020, 1, 1, "main", False, 0.0), 20, 0.010, "none", "none", 45),
     Lod(Detail(0.030, 1, 1, "none", False, 0.0), 12, 0.025, "none", "none", 110)],
    (0.775, 0.555), True)
LAV = Style(
    "LAV", 22,
    SectionSpec(0.592, 0.67, Shoulder(0.055, 0.022, 0.080), Shoulder(0.044, 0.020, 0.089), 0.032, 0.880, 0.026, 0),
    lav_layout,
    [Lod(Detail(0.0030, 2, 4, "all", True, 0.0070, 0.22), 64, 0.0, "full", "solid", 0, True),
     Lod(Detail(0.0080, 1, 2, "all", False, 0.0), 32, 0.003, "plain", "solid", 10),
     Lod(Detail(0.020, 1, 2, "main", False, 0.0), 20, 0.010, "none", "flat", 45),
     Lod(Detail(0.030, 1, 1, "none", False, 0.0), 12, 0.025, "none", "none", 110)],
    (0.62,), False)
WORDS = {"Baserunner": Words("TERRA-TRACK HD", 0.102, 1.0, 0.20, 0.22, 0.665, (90, -90), 0.010, RUBBER),
         "LAV": Words("TERRA-TRACK AT", 0.078, 0.95, 0.20, 0.20, 0.755, (143, -37), 0.004, WHITE)}
METAL = {"Baserunner": baserunner_metal, "LAV": lav_metal}
# Blender names are unique in a file, so each model numbers its attach point the way Keen's mirrored tire does (wheel001)
DUMMY_NAMES = {"WheelBaserunner3x3": "wheel", "WheelBaserunner3x3mirrored": "wheel001", "WheelLAV3x3": "wheel002", "WheelLAV3x3mirrored": "wheel003"}


# ---- Blender --------------------------------------------------------------

def smooth_normals(m: Mesh) -> np.ndarray:
    """Fill the missing corner normals: the area-weighted mean of the faces round the point within the angle."""
    p, ends = np.array(m.corners), m.starts[1:] + [len(m.corners)]
    face = np.array([np.cross(p[s:e] - p[s], np.roll(p[s:e], -1, 0) - p[s]).sum(0) for s, e in zip(m.starts, ends)])
    owner = np.repeat(np.arange(len(m.starts)), np.array(ends) - np.array(m.starts))
    walls = np.array(m.materials) == WALL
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
            if m.materials[f] == EDGE and walls[near].any():            # a bevel takes the bigger face's light, as Keen's do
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
        ids = []
        first, last = m.starts[f], m.starts[f + 1] if f + 1 < len(m.starts) else len(m.corners)
        for i in range(first, last):
            key = tuple(round(v * 20000) for v in m.corners[i])
            if key not in index:
                index[key] = len(verts)
                verts.append(m.corners[i])
            ids.append(index[key])
        if len(set(ids)) == last - first:
            faces.append(ids)
            corner += range(first, last)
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


def build_mesh(style: Style, size: Size, sec: Section, lod: Lod, turn: int) -> Mesh:
    m = Mesh()
    add_tire(m, style, size, sec, lod, turn)
    add_letters(m, WORDS[style.name], size, skin(style, sec, lod), lod.letters)
    METAL[style.name](m, size, lod)
    return m


def add_collision(s: bpy.types.Scene, col: bpy.types.Collection, size: Size, name: str) -> None:
    """A sphere the size of the stock tire's. A swap keeps the wheel's own collision; without one here the game makes a box."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=size.collision, matrix=Matrix.Translation((0, 0, size.middle)))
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


def make_scene(style: Style, size: Size, turn: int) -> None:
    name = "Wheel%s%s%s" % (style.name, size.name, "" if turn == 1 else "mirrored")
    s = bpy.data.scenes.new(name)
    s.seut.sceneType, s.seut.subtypeId, s.seut.gridScale = "mainScene", name, "large"
    s = bpy.data.scenes[name]
    with bpy.context.temp_override(scene=s, view_layer=s.view_layers[0]):
        bpy.ops.scene.recreate_collections()
    cols = {c.name.split(" (")[0]: c for c in s.collection.children_recursive}
    cell = 2.5
    s.seut.bBox_X = s.seut.bBox_Y = math.ceil(2 * size.radius / cell)
    s.seut.bBox_Z = 2 * math.ceil((size.middle + size.collision) / cell)
    add_collision(s, cols["Collision - Main"], size, name)
    sec = Section(spec(style, size))
    for i, lod in enumerate(style.lods):
        kind = "Main" if i == 0 else "LOD%d" % i
        m = build_mesh(style, size, sec, lod, turn)
        ob = to_object(m, name if i == 0 else "%s_%s" % (name, kind))
        cols[kind].objects.link(ob)
        if i:
            cols[kind].seut.lod_distance = lod.distance
        print("BUILT", ob.name, sum(len(p.vertices) - 2 for p in ob.data.polygons), "triangles")
        if i == 0:
            dummy = bpy.data.objects.new(DUMMY_NAMES[name], None)
            dummy.empty_display_type, dummy.empty_display_size = "CUBE", 1.0
            dummy.location, dummy.scale = (0, 0, size.dummy), [size.dummy_size] * 3
            dummy.rotation_euler = (0, 0, math.pi)                      # faces the way Keen's does
            cols[kind].objects.link(dummy)
            dummy.parent = ob
    s.seut.export_exportPath, s.seut.mod_path = str(CONTENT / "Models"), str(CONTENT)
    s.seut.export_sbc_type, s.seut.export_largeGrid, s.seut.export_smallGrid = "none", True, False


def main() -> None:
    for style in (BASERUNNER, LAV):
        if OPT.only in ("", style.name):
            for turn in (1, -1):
                make_scene(style, SIZES[0], turn)
    bpy.ops.wm.save_as_mainfile(filepath=OPT.out)


main()
