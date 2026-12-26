"""Tire skins of the wheel looks: cross-section, tread layout and the low-poly triangles for one side of a tile.

Units: tire radius 1. u = arc length across the tire from the center line, a = angle round it (radians). A tile is
two pitches long, because the wear bars and rock ejectors sit in every other row. Layout and its reasons:
Docs/design/wheel-look-picker.md. Needs shapely.
"""
import math
from dataclasses import dataclass, field, replace

import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from shapely import LineString, Point, Polygon, box, prepare
from shapely.affinity import scale, translate
from shapely.geometry.base import BaseGeometry
from shapely.geometry.polygon import orient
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
    lip: float = 0.0        # radius where a small shoulder turns the tire in behind the rim's lip, inside the lip's edge so no gap shows; 0: it rounds straight into the rim


class Section:
    """Half cross-section, lug tops and tire body, sampled finely over u >= 0. Columns: lug r, lug y, body r, body y."""

    def __init__(self, spec: SectionSpec) -> None:
        self.spec = spec
        lug, body = self._shell(spec.lug, 1.0), self._shell(spec.body, 1.0 - spec.lug_height)
        along_lug, along_body = self._arc(lug), self._arc(body)
        share = along_lug / along_lug[-1] * along_body[-1]
        body = np.stack([np.interp(share, along_body, body[:, i]) for i in range(2)], 1)
        body = lug + smoothstep((lug[:, 0] - spec.lug_end) / 0.075)[:, None] * (body - lug)
        side, turn = self._turned_in() if spec.lip else (self._sidewall(), [])
        curves = np.hstack([np.vstack([lug, side]), np.vstack([body, side])])
        length = self._arc(curves[:, :2])
        self.u = np.linspace(0, length[-1], 4000)
        self.curves = np.stack([np.interp(self.u, length, curves[:, i]) for i in range(4)], 1)
        self._smooth()
        ended = self.curves[:, 0] <= spec.lug_end
        self.u_lug_end = float(self.u[np.argmax(ended)])
        self.u_max = float(self.u[-1])
        self.creases = [int(np.searchsorted(self.u, length[len(lug) + i])) for i in turn]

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

    def _turned_in(self) -> tuple[Array, list[int]]:
        """Sidewall in one curve up to the rim's lip, then a small tight shoulder and in behind the lip (owner, 2026-12-25).
        Also the points where the shoulder starts, bends and ends, and where the tire goes under the lip."""
        p, radius, tuck = self.spec, 0.010, 0.006
        start = p.lip + radius
        for _ in range(20):                                             # the shoulder starts in the sidewall's own direction
            lean = math.atan(1.9 * tuck / (p.widest - start))
            start = p.lip + radius * (1 - math.sin(lean))
        t = np.linspace(0, 1, 900)[1:]
        wall = np.stack([p.widest - t * (p.widest - start), p.half_width - tuck * t ** 1.9], 1)
        g = np.linspace(lean, math.pi / 2, 121)[1:]
        bend = np.stack([start - radius * (np.sin(g) - math.sin(lean)), p.half_width - tuck - radius * (math.cos(lean) - np.cos(g))], 1)
        under, end = np.array([p.lip, p.half_width - p.tuck - 0.002]), np.array([p.rim - 0.017, p.half_width - p.tuck - 0.048])      # into the lip's root, so no gap shows
        s = np.linspace(0, 1, 60)[1:, None]
        n = len(wall)
        return np.vstack([wall, bend, bend[-1] + s * (under - bend[-1]), under + s * (end - under)]), [n - 1, n + 59, n + 119, n + 178]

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
        creases = self.creases if tolerance < 0.01 else []
        fixed = sorted({0, int(np.searchsorted(self.u, self.u_lug_end)), len(self.u) - 1, *creases})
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
        self.u_round = float(section.u[section.creases[0]]) if section.creases else section.u_lug_end      # rounder from here in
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

    def end_before(self, strips: int) -> float:
        """Leave out the last strips, which the rim hides: the last one drawn keeps its own light. Returns where it ends."""
        i = len(self.u) - 1 - strips
        for level in (0, 1):
            dr, dy = self.points[i, 2 * level:2 * level + 2] - self.points[i - 1, 2 * level:2 * level + 2]
            self.normals[level][i] = np.array([dy, -dr]) / math.hypot(dr, dy)
        return float(self.u[i])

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
class Ring:
    """One height line of a groove or bar: how far in from the loop it runs (per edge, or the same for all) and how high."""
    inset: float | list[float]
    height: float
    zone: str = ""          # of the band from the ring before to this one


@dataclass
class Cell:
    """One flat facet of the tread between two rings, with its own frame so textures run along it."""
    corners: Array
    zone: str
    start: Array
    along: Array
    inward: Array
    base: float             # height at the start line
    slope: float            # height gained per length inward
    stretch: float          # facet length per length inward

    def height(self, p: Array) -> float:
        return self.base + self.slope * float((p - self.start) @ self.inward)

    def uv(self, p: Array) -> tuple[float, float]:
        return float((p - self.start) @ self.along), float((p - self.start) @ self.inward) * self.stretch


def left(d: Array) -> Array:
    return np.array([-d[1], d[0]])


def loft(loop: Array, rings: list[Ring], depth: float, cut: float = 0.0) -> tuple[list[Cell], Array]:
    """Flat facets between rings drawn inside a loop (its inside on the left), and the last ring. Corners stay corners:
    each ring's corner is where its two moved edges cross, so neighbours always share one straight crease.
    cut: bevel along those creases, as the length taken off both edges at a corner."""
    n = len(loop)
    along = np.array([(loop[(i + 1) % n] - loop[i]) / np.linalg.norm(loop[(i + 1) % n] - loop[i]) for i in range(n)])
    inward = np.array([left(d) for d in along])
    sharp = np.array([along[i - 1] @ along[i] < math.cos(math.radians(25)) for i in range(n)])

    def corners(ring: Ring) -> Array:
        inset = np.broadcast_to(np.array(ring.inset, float), (n,))
        out = []
        for i in range(n):
            lines, moved = np.array([inward[i - 1], inward[i]]), np.array([inset[i - 1], inset[i]])
            straight = abs(np.linalg.det(lines)) < 1e-6
            out.append(loop[i] + (inward[i] * inset[i] if straight else np.linalg.solve(lines, moved)))
        return np.array(out)

    def bevelled(ring: Array) -> Array:
        """Each corner as the two ends of its cut: (corner, before or after, uv)."""
        length = np.maximum(((np.roll(ring, -1, 0) - ring) * along).sum(1), 0)
        take = np.minimum(cut, 0.3 * np.minimum(length, np.roll(length, 1))) * sharp
        return np.stack([ring - take[:, None] * np.roll(along, 1, 0), ring + take[:, None] * along], 1)

    cells, drawn = [], [corners(r) for r in rings]
    for i in range(n):
        for ring, line in zip(rings, drawn):
            if (line[(i + 1) % n] - line[i]) @ along[i] < -1e-6:
                raise ValueError("a %s facet turns over at %s: the bands are wider than the lug or groove" % (ring.zone, loop[i].round(4)))
    ends = [bevelled(d) for d in drawn]

    def band(low: Array, high: Array, d: Array, r0: Ring, r1: Ring, zone: str) -> None:
        wide = float((high[0] - low[0]) @ left(d))
        if wide > 1e-7:                                                 # none at the open end past the tread
            rise = r1.height - r0.height
            cells.append(Cell(np.array([low[0], low[1], high[1], high[0]]), zone, low[0], d, left(d), r0.height, rise / wide, math.hypot(wide, rise * depth) / wide))

    for low, high, r0, r1 in zip(ends, ends[1:], rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            band(np.array([low[i, 1], low[j, 0]]), np.array([high[i, 1], high[j, 0]]), along[i], r0, r1, r1.zone)
            if cut and sharp[i]:
                d = along[i - 1] + along[i]
                band(low[i], high[i], d / np.linalg.norm(d), r0, r1, "corner" if r1.zone == "wall" else r1.zone)
    last = ends[-1].reshape(-1, 2)
    return cells, last[np.linalg.norm(last - np.roll(last, 1, 0), axis=1) > 1e-7]


@dataclass
class Layout:
    """Tread of one tile side as flat facets. Height: 0 groove floor, 1 lug top, which is everywhere outside the facets."""
    pitch: float
    grooves: list[Cell] = field(default_factory=list)
    floors: list[tuple[BaseGeometry, float]] = field(default_factory=list)
    bars: list[Cell] = field(default_factory=list)
    lugs: list[BaseGeometry] = field(default_factory=list)      # lugs with grooves all round, each textured on its own

    def __post_init__(self) -> None:
        self.cells = self.grooves + self.bars                   # the last one found wins, so bars hide the groove under them
        for shape in [s for s, _ in self.floors] + self.lugs:
            prepare(shape)
        if self.cells:
            most = max(len(c.corners) for c in self.cells)
            quads = np.array([np.vstack([c.corners, np.repeat(c.corners[-1:], most - len(c.corners), 0)]) for c in self.cells])
            side = np.roll(quads, -1, 1) - quads
            size = np.linalg.norm(side, axis=2, keepdims=True)
            self._point = size[..., 0] < 1e-7                           # two corners in one place say nothing
            self._quads, self._in = quads, np.stack([-side[..., 1], side[..., 0]], 2) / np.maximum(size, 1e-9)

    def enlarged(self, grow: float) -> "Layout":
        """The same pattern drawn bigger. Heights are shares of the lug height, so slopes flatten.
        Rounded, so corners that shared a place still do."""
        if grow == 1.0:
            return self

        def cells(old: list[Cell]) -> list[Cell]:
            return [replace(c, corners=np.round(c.corners * grow, 7), start=c.start * grow, slope=c.slope / grow) for c in old]

        def shape(old: BaseGeometry) -> BaseGeometry:
            return scale(old, grow, grow, origin=(0, 0))

        return Layout(self.pitch * grow, cells(self.grooves), [(shape(g), h) for g, h in self.floors], cells(self.bars), [shape(g) for g in self.lugs])

    def cell(self, p: Array, slack: float) -> Cell | None:
        if not self.cells:
            return None
        off = ((p - self._quads) * self._in).sum(2)
        inside = np.where(self._point, np.inf, off).min(1) > -slack
        return self.cells[int(np.nonzero(inside)[0][-1])] if inside.any() else None

    def floor(self, p: Array, slack: float) -> float | None:
        return next((h for shape, h in self.floors if shape.distance(Point(p)) <= slack), None)

    def lug(self, u: float, a: float) -> float:
        p, slack = np.array([u, a]), 3e-5
        cell = self.cell(p, slack)
        if cell:
            return min(1.0, max(0.0, cell.height(p)))
        floor = self.floor(p, slack)
        return 1.0 if floor is None else floor

    def zone(self, u: float, a: float) -> tuple[str, Cell | None]:
        p = np.array([u, a])
        cell = self.cell(p, 0.0)
        if cell:
            return cell.zone, cell
        return ("top" if self.floor(p, 0.0) is None else "floor"), None

    def lug_center(self, p: Point) -> tuple[float, float] | None:
        box_ = next((s.bounds for s in self.lugs if s.contains(p)), None)
        return ((box_[0] + box_[2]) / 2, (box_[1] + box_[3]) / 2) if box_ else None

    def lines(self) -> BaseGeometry:
        """Every crease that shows."""
        under = unary_union([Polygon(c.corners).boundary for c in self.grooves])
        if not self.bars:
            return under
        cover = unary_union([Polygon(c.corners) for c in self.bars])
        return unary_union([under - cover] + [Polygon(c.corners).boundary for c in self.bars])


@dataclass
class Detail:
    """What one LOD keeps."""
    tolerance: float
    splits: int             # cuts per pitch across lug tops and groove floors; the slopes get one
    side_splits: int        # cuts per pitch on the smooth sidewall, or only from the shoulder at the rim's lip if there is one
    grooves: str            # "all", "main" or "none"
    bars: bool
    chamfer: float          # width of the lug edge bevel
    drop: float = 0.0       # bevel height, share of the lug height
    foot: float = 0.0       # width of the bevel at the lug's foot
    rise: float = 0.0       # its height, share of the lug height
    cut: float = 0.0        # bevel on the upright corners of lugs and grooves, length taken off each side


def shifted(cells: list[Cell], da: float) -> list[Cell]:
    d = np.array([0.0, da])
    return [replace(c, corners=c.corners + d, start=c.start + d) for c in cells]


def repeat(cells: list[Cell], floor: Array, height: float, offsets: list[float]) -> tuple[list[Cell], list[tuple[BaseGeometry, float]]]:
    return [c for o in offsets for c in shifted(cells, o)], [(Polygon(floor + [0.0, o]), height) for o in offsets]


def line_offsets(points: list[Array]) -> tuple[Array, Array]:
    """Direction and left normal of the line through two points."""
    d = (points[1] - points[0]) / np.linalg.norm(points[1] - points[0])
    return d, left(d)


def baserunner_layout(pitch: float, u_end: float, d: Detail, depth: float, spread: float) -> Layout:
    """Owner's markup (2026-12-25): square outer grooves with a tear-duct point, and a V of slots per pitch.

    On a wider tire (spread) both reach further out in proportion."""
    if d.grooves == "none":
        return Layout(pitch)
    wall, run, far = 0.011, 0.038, u_end + 0.10
    high_a = 0.236 * pitch                                                             # half the groove's width at the lug tops
    low_a = -high_a
    slot = np.array([[0.037 * spread, -0.29 * pitch], [0.078 * spread, 0.29 * pitch]])                   # a middle slot's center line
    tip = np.array([0.152 * spread, low_a - 0.20 * pitch])                                      # the point stops short of the middle slots
    lean = (slot[1] - slot[0]) / (slot[1, 1] - slot[0, 1])                             # the inner edge runs parallel to them
    top = tip + lean * (high_a - tip[1])
    _, ramp_in = line_offsets([top, tip])
    bed_low = low_a + wall + d.foot                                                    # the floor's edges
    bed_u = float(top[0] + (run - ramp_in[1] * (bed_low - top[1])) / ramp_in[0])
    corner = np.array([bed_u, bed_low])
    # the point's lower side: the plane from the tip down to the floor's corner, so the floor keeps its square end
    knee = np.array([corner[0] + 0.012, low_a])
    loop = np.array([top, tip, knee, [far, low_a], [far, high_a]])
    _, low_in = line_offsets([tip, knee])
    low_run = float((corner - tip) @ low_in) - (0.006 if d.cut else 0.0)               # leaves the floor's corner a cut

    def ring(share: float, side: float, height: float, zone: str = "") -> Ring:
        return Ring([share * run, share * low_run, side, 0.0, side], height, zone)

    rings = [ring(0, 0, 1 - d.drop)]
    if d.chamfer:
        rings = [Ring([-1.5 * d.chamfer, -1.2 * d.chamfer, -d.chamfer, 0.0, -d.chamfer], 1.0), replace(rings[0], zone="edge")]
    if d.foot:
        rise = d.rise * (1 - d.drop)
        rings.append(ring(0.68, wall, rise, "wall"))                                    # the ramp eases into the floor too
    rings.append(ring(1, wall + d.foot, 0.0, "foot" if d.foot else "wall"))
    offsets = [k * pitch for k in range(-2, 4)]
    cells, floors = repeat(*loft(loop, rings, depth, d.cut), 0.0, offsets)

    if d.grooves == "all":
        line = LineString(slot)
        capsule = np.array(line.buffer(0.0165, quad_segs=2 if d.chamfer else 1).normalize().exterior.coords)[:-1][::-1]
        rings = [Ring(0, 0.80), Ring(0.0065, 0.48, "wall"), Ring(0.0100, 0.38, "foot")] if d.foot else [Ring(0, 0.80 if d.chamfer else 1.0), Ring(0.0100, 0.38, "wall")]
        if d.chamfer:
            rings = [Ring(-0.0060, 1.0), replace(rings[0], zone="edge")] + rings[1:]
        more = repeat(*loft(capsule, rings, depth), 0.38, offsets)
        cells, floors = cells + more[0], floors + more[1]
    bars: list[Cell] = []
    if d.bars:                                                                          # rock ejectors, in every other groove
        u0, u1, wide = bed_u + 0.043, u_end - 0.136, 0.0145
        rect = np.array([[u0, -wide], [u1, -wide], [u1, wide], [u0, wide]])
        rings = [Ring(-0.0030, 0.0), Ring(0, 0.09, "foot"), Ring(0.0045, 0.41, "wall"), Ring(0.0075, 0.50, "edge")] if d.foot else [Ring(0, 0.0), Ring(0.0060, 0.50, "wall")]
        sides, lid = loft(rect, rings, depth, 0.4 * d.cut)
        sides.append(flat_cell(lid, 0.50))
        bars = [c for k in range(-1, 5, 2) for c in shifted(sides, k * pitch)]
    return Layout(pitch, cells, floors, bars)


def flat_cell(corners: Array, height: float) -> Cell:
    sides = np.roll(corners, -1, 0) - corners
    i = int(np.linalg.norm(sides, axis=1).argmax())
    d = sides[i] / np.linalg.norm(sides[i])
    return Cell(corners, "bar", corners[i], d, left(d), height, 0.0, 1.0)


def slope_cell(low: list[Array], high: list[Array], heights: tuple[float, float], zone: str, depth: float) -> Cell:
    """The facet between two parallel lines (the high one may be a point), whichever way round they are given."""
    a, b, c, d = low[0], low[1], high[-1], high[0]
    if (b - a) @ left(d - b) > 0:
        a, b, c, d = b, a, d, c
    t = (b - a) / np.linalg.norm(b - a)
    wide, rise = float((c - b) @ left(t)), heights[1] - heights[0]
    return Cell(np.array([a, b, c, d]), zone, a, t, left(t), heights[0], rise / wide, math.hypot(wide, rise * depth) / wide)


def lav_layout(pitch: float, u_end: float, d: Detail, depth: float, spread: float) -> Layout:
    """Owner's markup (2026-12-25): x is a fraction of the 3x3 tread's half width, y runs in pitches up the V's arms.

    On a wider tire (spread) the arms get longer at the same angle; the diamonds and shoulder lugs keep their shape."""
    if d.grooves == "none":
        return Layout(pitch)
    edge, s = 0.385, 1.364

    def at(x: float, y: float) -> tuple[float, float]:
        return x * edge, -y * pitch

    lines = [[at(0, 0), at(spread, -s * spread), at(spread + 0.6, -s * spread)]]                 # V arm and its run down the side
    if d.grooves == "all":
        lines += [[at(0, 0), at(0, 0.15)],                                          # link down from the point
                  [at(0, 0.15), at(0.284, 1 - s * 0.284)],                          # diamond roof
                  [at(0, 0.61), at(0.123, 1 - s * 0.123)],                          # small diamond above the next point
                  [at(0.119, 0.5 - s * 0.119), at(spread, 0.5 - s * spread), at(spread - 0.14, -s * (spread - 0.14))],    # second valley, then back round a small shoulder lug
                  [at(spread, 0.5 - s * spread), at(spread + 0.6, 0.5 - s * spread)]]                               # and on down the side
    floor_half, mouth_half = (0.0105, 0.0235) if d.grooves == "all" else (0.012, 0.030)
    wall = mouth_half - floor_half
    one = []
    for path in lines:
        for ln in (LineString(path), LineString([(-u, a) for u, a in path])):
            one.append(ln.buffer(mouth_half, cap_style="flat", join_style="mitre", mitre_limit=4))
        if path[0][0] == 0 and path[1][0] != 0:                                                         # square the joint on the center line
            one.append(LineString([(-path[1][0], path[1][1])] + path).buffer(mouth_half, cap_style="flat", join_style="mitre", mitre_limit=4))
    net = tidy(unary_union([translate(g, 0, k * pitch) for g in one for k in range(-4, 6 + math.ceil(s * (spread - 0.4)))]))

    rings = [Ring(0, 1 - d.drop)]
    if d.chamfer:
        rings = [Ring(-d.chamfer, 1.0), replace(rings[0], zone="edge")]
    if d.foot:
        rings.append(Ring(wall, d.rise * (1 - d.drop), "wall"))
    rings.append(Ring(wall + d.foot, 0.0, "foot" if d.foot else "wall"))
    cells: list[Cell] = []
    beds = []
    for part in map(orient, getattr(net, "geoms", [net])):                # the groove on the left of every loop
        loops = [true_corners(np.array(r.coords)[:-1]) for r in (part.exterior, *part.interiors)]
        near = [lp for lp in loops if lp[:, 1].max() > -1.5 * pitch and lp[:, 1].min() < 2.5 * pitch]
        inner = []
        for loop in near:
            more, last = loft(loop, rings, depth, d.cut)
            cells += more
            inner.append(last)
        if inner:
            beds.append(Polygon(inner[0], inner[1:]))
    floors = [(unary_union(beds), 0.0)]
    bars: list[Cell] = []
    if d.bars:
        bars = wear_bars([at(0.44 * spread, -s * 0.44 * spread), at(0.46 * spread, 0.5 - s * 0.46 * spread)], (edge, s * pitch), pitch, d, wall, floor_half, depth)
    lugs = [Polygon(r) for part in getattr(net, "geoms", [net]) for r in part.interiors]
    return Layout(pitch, cells, floors, bars, [g for g in lugs if g.bounds[2] < u_end])


def wear_bars(centers: list[tuple[float, float]], arm: tuple[float, float], pitch: float, d: Detail, wall: float, floor_half: float, depth: float) -> list[Cell]:
    """Low bridges from wall to wall across the long valleys. Each level is as wide as the valley is at that height."""
    along = np.array(arm) / math.hypot(*arm)
    across = left(along)
    lip = d.rise * (1 - d.drop)

    def reach(h: float) -> float:
        return floor_half - d.foot * (1 - h / lip) if h < lip else floor_half + wall * (h - lip) / (1 - d.drop - lip)

    levels = [(0.0, 0.0255), (lip, 0.0215), (0.37, 0.0190), (0.46, 0.0160)]             # height, half length along the valley
    brim, fillet = 0.55, 0.0040                                         # the top turns up where it meets the lugs
    cells = []
    r, w = levels[-1][1], reach(0.46) - fillet
    for c in centers:
        def at(run: float, cross: float) -> Array:
            return c + run * along + cross * across

        here = []
        for e in (1, -1):
            for (h0, r0), (h1, r1) in zip(levels, levels[1:]):
                here.append(slope_cell([at(e * r0, -reach(h0)), at(e * r0, reach(h0))], [at(e * r1, -reach(h1)), at(e * r1, reach(h1))],
                                       (h0, h1), "edge" if h1 == 0.46 else "wall" if h0 else "foot", depth))
            here.append(slope_cell([at(-r, e * w), at(r, e * w)], [at(fillet - r, e * reach(brim)), at(r - fillet, e * reach(brim))], (0.46, brim), "foot", depth))
            for f in (1, -1):                                           # the turned-up side runs out in a small triangle at each end
                here.append(slope_cell([at(f * r, e * w), at(f * r, e * reach(0.46))], [at(f * (r - fillet), e * reach(brim))], (0.46, brim), "foot", depth))
        here.append(flat_cell(np.array([c - r * along - w * across, c + r * along - w * across, c + r * along + w * across, c - r * along + w * across]), 0.46))
        cells += [q for k in range(-2, 4) for q in shifted(here, 2 * k * pitch)]
    return cells


def true_corners(loop: Array) -> Array:
    """The loop without points that sit on a straight edge (simplify keeps the one it starts at)."""
    while True:
        before, after = np.roll(loop, 1, 0), np.roll(loop, -1, 0)
        d = after - before
        off = np.abs(d[:, 0] * (loop - before)[:, 1] - d[:, 1] * (loop - before)[:, 0]) / np.maximum(np.linalg.norm(d, axis=1), 1e-9)
        if off.min() > 0.0006:
            return loop
        loop = np.delete(loop, int(off.argmin()), 0)


def tidy(net: BaseGeometry) -> BaseGeometry:
    """Groove loops without the slivers and near-double points that joining the valleys leaves."""
    gap = 0.004
    net = net.buffer(gap, join_style="mitre", mitre_limit=5).buffer(-gap, join_style="mitre", mitre_limit=5)
    net = net.buffer(-gap, join_style="mitre", mitre_limit=5).buffer(gap, join_style="mitre", mitre_limit=5)
    return net.simplify(0.0006)


@dataclass
class Patch:
    """Faces of one tile side in (u, a), with each vertex's lug height and each face's zone."""
    points: list[tuple[float, float]]
    lug: list[float]
    faces: list[tuple[int, ...]]
    zones: list[str]
    cells: list[Cell | None]        # the facet each face lies on, for its texture
    lug_centers: list[tuple[float, float] | None]       # the free-standing lug whose top each face is part of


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
        # a longer outline bends round the tire, and every program cuts it up its own way
        joined = [loop] if 0 < len(loop) < 20 else [faces[f] for f in island]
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

    if layout.cells:
        cut = layout.lines() & box(0, lo, facets.u_lug_end, hi)
        for part in getattr(cut, "geoms", [cut]):
            if part.geom_type == "LineString" and part.length > 1e-6:
                line(list(part.coords))
    for u in facets.u:
        line([(u, lo), (u, hi)])
    for start, splits in ((0.0, 1), (facets.u_round, d.side_splits)):
        for i in range(2 * splits + 1):
            a = lo + i * p / splits
            line([(start, a), (u_max, a)])
    slopes = unary_union([Polygon(c.corners.round(9)) for c in layout.cells])          # else one closing to a point can cross itself
    for i in range(2 * d.splits):
        tops = LineString([(0, lo + i * p / d.splits), (facets.u_lug_end, lo + i * p / d.splits)]) - slopes
        for part in getattr(tops, "geoms", [tops]) if i % d.splits else []:
            line(list(part.coords))
    points, _, faces, *_ = delaunay_2d_cdt(verts, edges, [], 0, 2e-5)
    pts = [(q.x, q.y) for q in points]
    keep, zones = [], []
    for f in faces:
        cu, ca = (sum(pts[i][k] for i in f) / 3 for k in (0, 1))
        area = abs((pts[f[1]][0] - pts[f[0]][0]) * (pts[f[2]][1] - pts[f[0]][1])
                   - (pts[f[2]][0] - pts[f[0]][0]) * (pts[f[1]][1] - pts[f[0]][1]))
        if area > 1e-9 and tile.contains(Point(cu, ca)):
            keep.append(tuple(f))
            zones.append("side" if cu > facets.u_lug_end else layout.zone(cu, ca)[0])
    groups = []
    for f, zone in zip(keep, zones):
        cu, ca = (sum(pts[i][k] for i in f) / 3 for k in (0, 1))
        splits = d.side_splits if cu > facets.u_round else d.splits if zone in ("top", "floor") else 1
        whole = zone in ("wall", "edge", "foot", "corner")                                # these bend, so they stay triangles
        groups.append((zone, len(groups) if whole else int(np.searchsorted(facets.u, cu)), int((ca - lo) / p * splits)))
    joined, names = join_flats(pts, keep, groups)
    spots = [Polygon([pts[i] for i in f]).representative_point() for f in joined]
    facet = ("wall", "edge", "foot", "bar", "corner")
    return Patch(pts, [layout.lug(*q) for q in pts], joined, names,
                 [layout.cell(np.array([q.x, q.y]), 1e-6) if name in facet else None for q, name in zip(spots, names)],
                 [layout.lug_center(q) if name == "top" else None for q, name in zip(spots, names)])
