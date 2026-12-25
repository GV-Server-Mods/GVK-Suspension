"""Tire skins of the wheel looks: cross-section, tread layout and the low-poly triangles for one side of a tile.

Units: tire radius 1. u = arc length across the tire from the center line, a = angle round it (radians). A tile is
two pitches long, because the rock ejectors and wear bars sit in every other groove. Layout and its reasons:
Docs/design/wheel-look-picker.md. Needs shapely.
"""
import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from shapely import LineString, Point, Polygon, box, prepare
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

Array = np.ndarray


def smoothstep(x: Array) -> Array:
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


@dataclass
class Shoulder:
    """Rounding radius, crown drop and outward slope of one cross-section."""
    radius: float
    crown: float
    slope: float


@dataclass
class SectionSpec:
    rim: float              # radius of the bead
    widest: float           # radius of the sidewall's widest point
    lug: Shoulder
    body: Shoulder
    lug_height: float
    lug_end: float          # radius where the lugs have run out into the sidewall
    tuck: float             # how far the bead sits inside the widest point
    half_width: float


class Section:
    """Half cross-section, lug tops and tire body, sampled finely over u >= 0. Columns: lug r, lug y, body r, body y."""

    def __init__(self, spec: SectionSpec) -> None:
        self.spec = spec
        lug, body = self._shell(spec.lug, 1.0), self._shell(spec.body, 1.0 - spec.lug_height)
        along_lug, along_body = self._arc(lug), self._arc(body)
        share = along_lug / along_lug[-1] * along_body[-1]
        body = np.stack([np.interp(share, along_body, body[:, i]) for i in range(2)], 1)
        body = lug + smoothstep((lug[:, 0] - spec.lug_end) / 0.075)[:, None] * (body - lug)
        side = self._sidewall()
        curves = np.hstack([np.vstack([lug, side]), np.vstack([body, side])])
        length = self._arc(curves[:, :2])
        self.u = np.linspace(0, length[-1], 4000)
        self.curves = np.stack([np.interp(self.u, length, curves[:, i]) for i in range(4)], 1)
        self._smooth()
        ended = self.curves[:, 0] <= spec.lug_end
        self.u_lug_end = float(self.u[np.argmax(ended)])
        self.u_max = float(self.u[-1])

    @staticmethod
    def _arc(c: Array) -> Array:
        return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(c[:, :2], axis=0).T))])

    def _shell(self, s: Shoulder, top: float) -> Array:
        edge = self.spec.half_width - s.slope
        y = np.linspace(0, edge - s.radius, 2500)
        r = top - s.crown * (y / (edge - s.radius)) ** 2
        g = np.linspace(0, math.pi / 2, 700)[1:]
        down = np.linspace(r[-1] - s.radius, self.spec.widest, 2801)[1:]
        k = (down[0] - down) / (down[0] - self.spec.widest)
        rr = np.concatenate([r, r[-1] - s.radius + s.radius * np.cos(g), down])
        yy = np.concatenate([y, edge - s.radius + s.radius * np.sin(g), edge + s.slope * (1 - (1 - k) ** 1.45)])
        return np.stack([rr, yy], 1)

    def _sidewall(self) -> Array:
        p, bead = self.spec, 0.022
        t = np.linspace(0, 1, 900)[1:]
        r, y = p.widest - t * (p.widest - p.rim - bead), p.half_width - p.tuck * t ** 1.9
        g = np.linspace(0, math.pi / 2, 120)[1:]
        rb, yb = p.rim + bead - bead * np.sin(g), y[-1] - bead * (1 - np.cos(g))
        yi = np.linspace(yb[-1], yb[-1] - 0.04, 30)[1:]
        return np.stack([np.concatenate([r, rb, np.full(29, p.rim)]), np.concatenate([y, yb, yi])], 1)

    def _smooth(self) -> None:
        """One flowing curve: no crease where crown, shoulder and sidewall join (owner, 2026-12-25)."""
        step, raw = self.u[1], self.curves.copy()
        weight = smoothstep((raw[:, 0] - self.spec.widest) / 0.10)
        for i, sigma in enumerate((0.012, 0.012, 0.026, 0.026)):
            n = int(4 * sigma / step)
            kernel = np.exp(-0.5 * (np.arange(-n, n + 1) * step / sigma) ** 2)
            mirrored = raw[n:0:-1, i] * (-1 if i % 2 else 1)
            padded = np.concatenate([mirrored, raw[:, i], np.full(n, raw[-1, i])])
            self.curves[:, i] += weight * (np.convolve(padded, kernel / kernel.sum(), "valid") - raw[:, i])

    def at(self, u: float) -> Array:
        return np.array([np.interp(u, self.u, self.curves[:, i]) for i in range(4)])

    def stations(self, tolerance: float) -> list[float]:
        """Fewest u positions that keep both curves within the tolerance, by repeated splitting."""
        fixed = sorted({0, int(np.searchsorted(self.u, self.u_lug_end)), len(self.u) - 1})
        keep = set(fixed)
        spans = list(zip(fixed, fixed[1:]))
        while spans:
            i, j = spans.pop()
            if j - i < 2:
                continue
            t = np.linspace(0, 1, j - i + 1)[:, None]
            chord = self.curves[i] + t * (self.curves[j] - self.curves[i])
            off = np.abs(self.curves[i:j + 1] - chord)
            error = np.maximum(np.hypot(off[:, 0], off[:, 1]), np.hypot(off[:, 2], off[:, 3]))
            if error.max() > tolerance:
                m = i + int(np.argmax(error))
                keep.add(m)
                spans += [(i, m), (m, j)]
        return [float(self.u[k]) for k in sorted(keep)]


class Facets:
    """The section as one LOD draws it: straight strips between stations, each joint lit by the mean of its two strips.

    Points between stations sit on the strip, so a strip stays flat however the tread cuts it up."""

    def __init__(self, section: Section, tolerance: float, rings: list[tuple[float, float]]) -> None:
        """rings: (u, height) of the raised rings on the sidewall."""
        reach = 0.006
        extra = {u + d for u, _ in rings for d in (-reach, 0.0, reach)}
        self.u_lug_end, self.u_max = section.u_lug_end, section.u_max
        depth = np.hypot(section.curves[:, 0] - section.curves[:, 2], section.curves[:, 1] - section.curves[:, 3])
        fading = float(section.u[np.max(np.nonzero(depth > 0.22 * section.spec.lug_height))])   # grooves run out in a short last strip
        self.u = np.array(sorted(set(section.stations(tolerance)) | extra | {fading}))
        points = np.array([section.at(u) for u in self.u])
        flat = self._joints(points)
        for u, height in rings:
            i = int(np.argmin(np.abs(self.u - u)))
            points[i] += height * np.concatenate([flat[0][i], flat[1][i]])
        self.points = points
        self.normals = self._joints(points)

    @staticmethod
    def _joints(points: Array) -> list[Array]:
        out = []
        for level in (0, 1):
            d = np.diff(points[:, 2 * level:2 * level + 2], axis=0)
            strip = np.stack([d[:, 1], -d[:, 0]], 1) / np.hypot(d[:, 0], d[:, 1])[:, None]
            first = strip[:1] * [1, -1]                                     # the other half mirrors at the center line
            before, after = np.vstack([first, strip]), np.vstack([strip, strip[-1:]])
            wide = np.hypot(d[:, 0], d[:, 1])
            longer = np.where((np.append(wide[:1], wide) > np.append(wide, wide[-1:]))[:, None], before, after)
            narrow = np.minimum(np.append(wide[:1], wide), np.append(wide, wide[-1:])) < 0.0100
            narrow &= np.maximum(np.append(wide[:1], wide), np.append(wide, wide[-1:])) >= 0.0100      # a ring's crest is lit by both flanks
            hard = narrow & ((before * after).sum(1) < math.cos(math.radians(28)))     # at a ring's foot the wide strip keeps its light
            joint = np.where(hard[:, None], longer, before + after)
            out.append(joint / np.linalg.norm(joint, axis=1)[:, None])
        return out

    def at(self, u: float) -> Array:
        return np.array([np.interp(u, self.u, self.points[:, i]) for i in range(4)])

    def normal(self, u: float, level: int) -> tuple[float, float]:
        n = np.array([np.interp(u, self.u, self.normals[level][:, i]) for i in (0, 1)])
        n /= np.linalg.norm(n)
        return float(n[0]), float(n[1])

    def u_at(self, r: float) -> float:
        """Place on the sidewall, past the lugs, with this radius."""
        side = self.u >= self.u_lug_end - 1e-9
        return float(np.interp(-r, -self.points[side, 0], self.u[side]))


@dataclass
class Layout:
    """Tread of one tile side: outlines to follow, height (0 groove floor, 1 lug top) and the zones."""
    pitch: float
    mouth: BaseGeometry                             # grooves at the lug tops
    height: Callable[[float, float], float]         # inside the grooves only
    outlines: list[BaseGeometry] = field(default_factory=list)
    flats: BaseGeometry = field(default_factory=Polygon)        # groove floors and the tops of bars in them
    chamfer: float = 0.0    # width of the 45-degree bevel on the lug edges
    drop: float = 0.0       # its share of the lug height
    floor: BaseGeometry = field(default_factory=Polygon)        # whole groove floors, bars or not
    foot: float = 0.0       # width of the bevel where the lugs meet the groove floor
    rise: float = 0.0       # its share of the lug height
    bars: Callable[[float, float], float] = lambda u, a: 0.0    # height of bars across the grooves, wall to wall
    bar_tops: BaseGeometry = field(default_factory=Polygon)

    def __post_init__(self) -> None:
        self.edge = self.mouth.buffer(self.chamfer, join_style="mitre", mitre_limit=2) if self.chamfer else self.mouth
        self.outlines = self.outlines + [self.mouth] + ([self.edge] if self.chamfer else [])
        self.bed = self.floor.buffer(-self.foot, join_style="mitre", mitre_limit=2) if self.foot else self.floor
        self.outlines = self.outlines + ([self.bed] if self.foot else [])
        for shape in (self.mouth, self.edge, self.flats, self.floor, self.bed, self.bar_tops):
            prepare(shape)

    def lug(self, u: float, a: float) -> float:
        p = Point(u, a)
        drop = self.drop if self.chamfer else 0.0
        off = self.mouth.distance(p)
        if off > 1e-7:
            return 1 - drop * (1 - min(off / self.chamfer, 1)) if self.chamfer else 1.0
        level = min(1.0, max(0.0, self.height(u, a)))
        if self.foot:
            level += self.rise * (1 - level) * min(1.0, self.bed.distance(p) / self.foot)
        return (1 - drop) * max(level, self.bars(u, a))

    def zone(self, u: float, a: float) -> str:
        p = Point(u, a)
        if self.foot and self.floor.contains(p) and not self.bed.contains(p) and not self.bar_tops.contains(p):
            return "foot"
        if self.flats.contains(p):
            return "floor"
        if self.mouth.contains(p):
            return "wall"
        return "edge" if self.edge.contains(p) else "top"


@dataclass
class Detail:
    """What one LOD keeps."""
    tolerance: float
    splits: int             # cuts per pitch across the tread
    side_splits: int        # cuts per pitch on the smooth sidewall, for a rounder outline
    grooves: str            # "all", "main" or "none"
    bars: bool
    chamfer: float          # width of the lug edge bevel
    drop: float = 0.0       # bevel height, share of the lug height
    foot: float = 0.0       # width of the bevel at the lug's foot
    rise: float = 0.0       # its height, share of the lug height


def repeat(shapes: list[BaseGeometry], pitch: float, count: range) -> BaseGeometry:
    from shapely.affinity import translate
    return unary_union([translate(s, 0, k * pitch) for s in shapes for k in count])


def baserunner_layout(pitch: float, u_end: float, odd: int, d: Detail) -> Layout:
    """Owner's markup (2026-12-25): square outer grooves with a tear-duct point, and a V of slots per pitch."""
    half, w, run = 0.25 * pitch, 0.0055, 0.038
    if d.grooves == "none":
        return Layout(pitch, Polygon(), lambda u, a: 1.0)
    duct = 0.22 * pitch
    top, tip = (0.172, half), (0.142, -half - duct)                     # the point stops short of the middle slots
    length = math.hypot(tip[0] - top[0], tip[1] - top[1])
    nu, na = (top[1] - tip[1]) / length, (tip[0] - top[0]) / length
    foot_u = top[0] + (run - (-half - top[1]) * na) / nu
    low_len = math.hypot(foot_u - tip[0], duct)

    def ramp(u: float, a: float) -> float:
        return ((u - top[0]) * nu + (a - top[1]) * na) / run

    def low(u: float, a: float) -> float:
        return max(a + half, ((a - tip[1]) * (foot_u - tip[0]) - (u - tip[0]) * duct) / low_len)

    def clip(x: float) -> float:
        return min(1.0, max(0.0, x))

    big = 2.0

    def beyond(point: tuple[float, float], normal: tuple[float, float]) -> Polygon:
        """Everything on the normal's side of the line through the point."""
        t = (-normal[1], normal[0])
        p0 = (point[0] - big * t[0], point[1] - big * t[1])
        p1 = (point[0] + big * t[0], point[1] + big * t[1])
        return Polygon([p0, p1, (p1[0] + big * normal[0], p1[1] + big * normal[1]),
                        (p0[0] + big * normal[0], p0[1] + big * normal[1])])

    low_n = (-duct / low_len, (foot_u - tip[0]) / low_len)

    def groove(away: float, wall: float) -> BaseGeometry:
        lower = unary_union([beyond((0, -half + wall), (0, 1)),
                             beyond((tip[0] + wall * low_n[0], tip[1] + wall * low_n[1]), low_n)])
        return (beyond((top[0] + away * nu, top[1] + away * na), (nu, na)) & lower
                & beyond((0, half - wall), (0, -1)) & box(0, -big, u_end, big))

    mouth, core, floor = groove(0, -w), groove(0, w), groove(run, w)
    bar_u, bar_half, slope = (0.226, 0.334), 0.0135, 0.0035
    bar_top = box(bar_u[0] + slope, -bar_half + slope, bar_u[1] - slope, bar_half - slope)
    bar_foot = box(bar_u[0] - slope, -bar_half - slope, bar_u[1] + slope, bar_half + slope)
    slot_line = LineString([(0.034, -0.29 * pitch), (0.072, 0.29 * pitch)])
    slot_mouth, slot_floor, slot_half = 0.0180, 0.0070, 0.5
    slots = d.grooves == "all"
    round_ = 2 if d.chamfer else 1

    def height(u: float, a: float) -> float:
        local = (a + pitch / 2) % pitch - pitch / 2
        if slots and u < 0.10:
            away = slot_line.distance(Point(u, local))
            return 1 - slot_half * clip((slot_mouth - away) / (slot_mouth - slot_floor))
        local = min((local, local + pitch, local - pitch), key=lambda q: abs(q) if low(u, q) > -w - 1e-6 and q < half + w + 1e-6 else 9)
        depth = clip(ramp(u, local)) * clip((half - local) / (2 * w) + 0.5) * clip(low(u, local) / (2 * w) + 0.5)
        is_bar = d.bars and round((a - local) / pitch) % 2 == odd
        inside = min(u - bar_u[0], bar_u[1] - u, bar_half - abs(local))
        return 1 - depth * (1 - 0.5 * clip(inside / (2 * slope) + 0.5) * is_bar)

    grooves = range(-2, 4)
    outlines = [repeat([core], pitch, grooves), repeat([floor], pitch, grooves)]
    flats = floors = outlines[1]
    mouths = repeat([mouth], pitch, grooves)
    if slots:
        mouths = mouths | repeat([slot_line.buffer(slot_mouth, quad_segs=round_)], pitch, grooves)
        slot_floors = repeat([slot_line.buffer(slot_floor, quad_segs=round_)], pitch, grooves)
        outlines.append(slot_floors)
        flats = floors = flats | slot_floors
    if d.bars:
        rows = range(odd - 2, 5, 2)
        feet, tops = repeat([bar_foot], pitch, rows), repeat([bar_top], pitch, rows)
        outlines += [feet, tops]
        flats = (flats - feet) | tops
    return Layout(pitch, mouths, height, outlines, flats, d.chamfer, d.drop, floors, d.foot, d.rise)


def lav_layout(pitch: float, u_end: float, odd: int, d: Detail) -> Layout:
    """Owner's markup (2026-12-25): x is a fraction of the tread's half width, y runs in pitches up the V's arms."""
    if d.grooves == "none":
        return Layout(pitch, Polygon(), lambda u, a: 1.0)
    edge, s = 0.385, 1.364

    def at(x: float, y: float) -> tuple[float, float]:
        return x * edge, -y * pitch

    lines = [[at(0, 0), at(1, -s), at(1.6, -s)]]                 # V arm and its run down the side
    if d.grooves == "all":
        lines += [[at(0, 0), at(0, 0.15)],                                          # link down from the point
                  [at(0, 0.15), at(0.284, 1 - s * 0.284)],                          # diamond roof
                  [at(0, 0.61), at(0.123, 1 - s * 0.123)],                          # small diamond above the next point
                  [at(0.119, 0.5 - s * 0.119), at(1, 0.5 - s), at(0.86, -s * 0.86)]]    # second valley, then back round a small shoulder lug
    floor_half, mouth_half = (0.0105, 0.0235) if d.grooves == "all" else (0.012, 0.030)
    wall = mouth_half - floor_half

    def valleys(width: float) -> BaseGeometry:
        one = []
        for path in lines:
            both = [LineString(path), LineString([(-u, a) for u, a in path])]
            one += [ln.buffer(width, cap_style="flat", join_style="mitre", mitre_limit=3) for ln in both]
            if path[0][0] == 0 and path[1][0] != 0:                                                     # square the joint on the center line
                mirror = [(-path[1][0], path[1][1])] + path
                one.append(LineString(mirror).buffer(width, cap_style="flat", join_style="mitre", mitre_limit=3))
        return repeat(one, pitch, range(-3, 6)) & box(0, -4 * pitch, u_end, 6 * pitch)

    floor, mouth = valleys(floor_half), valleys(mouth_half)
    prepare(floor)
    du, da = edge, s * pitch
    length = math.hypot(du, da)
    along = (du / length, da / length)
    centers = [at(0.44, -s * 0.44), at(0.46, 0.5 - s * 0.46)]
    bar_level, bar_top, bar_foot = 0.46, 0.018, 0.024

    def bar_height(u: float, a: float) -> float:
        best = 0.0
        for cu, ca in centers:
            off = (a - ca + pitch) % (2 * pitch) - pitch
            run, cross = (u - cu) * along[0] + off * along[1], (u - cu) * along[1] - off * along[0]
            if abs(cross) < 0.030:
                best = max(best, bar_level * min(1.0, max(0.0, (bar_foot - abs(run)) / (bar_foot - bar_top))))
        return best

    def height(u: float, a: float) -> float:
        return min(1.0, floor.distance(Point(u, a)) / wall)

    outlines, flats, tops = [floor], floor, Polygon()
    if d.bars:
        def block(reach: float) -> BaseGeometry:
            shapes = [LineString([(cu - reach * along[0], ca - reach * along[1]), (cu + reach * along[0], ca + reach * along[1])])
                      .buffer(0.030, cap_style="flat") for cu, ca in centers]
            return repeat(shapes, 2 * pitch, range(-2, 4))
        feet = block(bar_foot) & floor
        tops = block(bar_top) & floor.buffer((bar_level - d.rise) / (1 - d.rise) * wall, join_style="mitre", mitre_limit=2)
        outlines += [feet, tops]
        flats = (floor - block(bar_foot)) | tops
    return Layout(pitch, mouth, height, outlines, flats, d.chamfer, d.drop, floor, d.foot, d.rise, bar_height if d.bars else lambda u, a: 0.0, tops)


@dataclass
class Patch:
    """Faces of one tile side in (u, a), with each vertex's lug height and each face's zone."""
    points: list[tuple[float, float]]
    lug: list[float]
    faces: list[tuple[int, ...]]
    zones: list[str]


def join_flats(pts: list[tuple[float, float]], faces: list[tuple[int, ...]], groups: list[tuple[str, int, int]]) -> tuple[list[tuple[int, ...]], list[str]]:
    """Join the triangles of each group (zone, strip, cut round the tire) that touch into one flat face without holes."""
    edges: dict[tuple[int, int], list[int]] = {}
    for f, tri in enumerate(faces):
        for i in range(3):
            edges.setdefault(tuple(sorted((tri[i], tri[(i + 1) % 3]))), []).append(f)
    parent = list(range(len(faces)))

    def root(f: int) -> int:
        while parent[f] != f:
            f = parent[f]
        return f

    for users in edges.values():
        if len(users) == 2 and groups[users[0]] == groups[users[1]]:
            parent[root(users[0])] = root(users[1])
    islands: dict[int, list[int]] = {}
    for f in range(len(faces)):
        islands.setdefault(root(f), []).append(f)
    out, names = [], []
    for island in islands.values():
        loop = outline([faces[f] for f in island])
        joined = [loop] if loop else [faces[f] for f in island]
        out += joined
        names += [groups[island[0]][0]] * len(joined)
    return out, names


def outline(tris: list[tuple[int, ...]]) -> tuple[int, ...]:
    """The one closed loop round the triangles, or nothing when they touch at a point or leave a hole."""
    sides = {(t[i], t[(i + 1) % 3]) for t in tris for i in range(3)}
    border = [(p, q) for p, q in sides if (q, p) not in sides]
    after = dict(border)
    if len(after) != len(border):
        return ()
    loop = [border[0][0]]
    while after[loop[-1]] != loop[0]:
        loop.append(after[loop[-1]])
    return tuple(loop) if len(loop) == len(border) else ()


def triangulate(layout: Layout, facets: Facets, d: Detail) -> Patch:
    p, u_max = layout.pitch, facets.u_max
    lo, hi = -p / 2, 1.5 * p
    tile = box(0, lo, u_max, hi)
    verts: list[Vector] = []
    edges: list[tuple[int, int]] = []

    def line(path: list[tuple[float, float]]) -> None:
        start = len(verts)
        verts.extend(Vector(q) for q in path)
        edges.extend((start + i, start + i + 1) for i in range(len(path) - 1))

    for shape in layout.outlines:
        cut = shape.boundary & tile
        for part in getattr(cut, "geoms", [cut]):
            if part.geom_type == "LineString" and part.length > 1e-6:
                line(list(part.coords))
    for u in facets.u:
        line([(u, lo), (u, hi)])
    for start, splits in ((0.0, d.splits), (facets.u_lug_end, d.side_splits)):
        for i in range(2 * splits + 1):
            a = lo + i * p / splits
            line([(start, a), (u_max, a)])
    points, _, faces, *_ = delaunay_2d_cdt(verts, edges, [], 0, 2e-5)
    pts = [(q.x, q.y) for q in points]
    keep, zones = [], []
    for f in faces:
        cu, ca = (sum(pts[i][k] for i in f) / 3 for k in (0, 1))
        area = abs((pts[f[1]][0] - pts[f[0]][0]) * (pts[f[2]][1] - pts[f[0]][1])
                   - (pts[f[2]][0] - pts[f[0]][0]) * (pts[f[1]][1] - pts[f[0]][1]))
        if area > 1e-9 and tile.contains(Point(cu, ca)):
            keep.append(tuple(f))
            zones.append("side" if cu > facets.u_lug_end else layout.zone(cu, ca))
    groups = []
    for f, zone in zip(keep, zones):
        cu, ca = (sum(pts[i][k] for i in f) / 3 for k in (0, 1))
        splits = d.side_splits if zone == "side" else d.splits
        whole = zone in ("wall", "edge", "foot")                                # these bend, so they stay triangles
        groups.append((zone, len(groups) if whole else int(np.searchsorted(facets.u, cu)), int((ca - lo) / p * splits)))
    joined, names = join_flats(pts, keep, groups)
    return Patch(pts, [layout.lug(*q) for q in pts], joined, names)
