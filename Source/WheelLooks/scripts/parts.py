"""Shared mesh building of the wheel looks: loose faces with UVs and light, spun metal and bolts.

Lengths in tire radii unless a name says metres. The wheel's axle is Z, its outer face +Z.
"""
import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from mathutils import Vector
from shapely import LineString

from tire import Detail

TAU = math.tau
UV_PER_M = 0.40                         # Keen's tile scale on the stock tires (measured 0.39 to 0.42)
# Keen's own split on its tires: smooth rubber on the lug tops, dry rubber on the groove walls, scratched on the bevels
RUBBER, WALL, EDGE = "RubberWheels", "RubberDry", "RubberWheelsScratched"
BEVEL = 60.0                            # smoothing angle that marks a bevel: it takes the light of the bigger face beside it
PAINT, STEEL, DARK, MOUNT, WHITE, DECALS = "PaintedMetal_Colorable", "Metal_Dull", "PaintedMetal_VeryDark", "PaintedMetal_Darker", "PlasticWhite", "Decals"
V3 = tuple[float, float, float]
Profile = list[tuple[float, float]]     # (radius, distance out along the axle from the tire's middle), in tire radii
OutlinePoint = tuple[float, float, float, float]   # place and the direction its side faces

LIFT = 0.0015                           # metres a decal floats over its surface
GROOVE = ((0.4834, 0.5166), 34 / 1024)  # Atlas4 piece 3, a V-groove panel seam: its V range and height over length
PAINT_GROOVE = "Atlas4_Colorable"
WASHER_NUT = (0.3279, 0.98435, 0.0138)  # Decals_Atlas_A_01 piece 11, a hex nut on a round washer: middle and the radius it is solid to
HEX_HEAD = (0.10933, 0.98433, 0.01085)  # piece 4 beside it, a hex bolt head, corners left and right: middle and distance to its flats


@dataclass
class Size:
    """Stock tire measures, metres (read from Keen's .mwm)."""
    name: str
    radius: float
    half_width: float
    middle: float           # the tire's middle along the axle
    dummy: float            # where the suspension attaches
    axle: Profile           # Keen's axle, which meets the suspension's arm: (radius, place along the axle), metres
    grow: float = 1.0       # how much bigger the tread pattern is for its height than on the 3x3
    fine: float = 1.0       # its bevels' width for its height, against the 3x3's
    curve: float = 1.0      # how far its straight strips may stray from the tire's curve, against the 3x3's
    lift: float = LIFT      # metres its decals float over their surface
    crease: float = 30.0    # degrees between two groove walls that still share their light; big walls show more

    @property
    def spread(self) -> float:
        """How much wider the tire is for its height than the stock 3x3, which the treads were drawn for."""
        return self.half_width / self.radius / (1.588 / 3.85)

    def axle_profile(self) -> Profile:
        return [(r / self.radius, (y - self.middle) / self.radius) for r, y in self.axle]


@dataclass
class Lod:
    detail: Detail
    turn: int               # segments round the rim
    rim_tolerance: float
    bolts: str              # "full", "plain" or "none"
    signs: str              # stripes and triangles on the sidewall: "raised", "flat", "big" (flat, long ones only) or "none"
    distance: int           # metres where this LOD takes over
    ridges: bool = False
    buried: int = 0         # strips at the tire's inner edge that the rim hides, left out


@dataclass
class Mesh:
    """Loose faces; corner normals are given, or None to be worked out from the neighbours."""
    starts: list[int] = field(default_factory=list)          # first corner of each face
    corners: list[V3] = field(default_factory=list)
    normals: list[V3 | None] = field(default_factory=list)
    uvs: list[tuple[float, float]] = field(default_factory=list)
    materials: list[str] = field(default_factory=list)
    limits: list[float] = field(default_factory=list)       # smoothing angle of each face's worked-out normals
    lights: list[tuple[Vector, Vector]] = field(default_factory=list)       # points whose light is set by hand
    hard: float = 62.0      # degrees: a sharper corner than this keeps two lights
    ground: Callable[[Vector], Vector] | None = None        # the light of the tyre under a tread block's foot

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


def simplify(prof: Profile, tolerance: float) -> Profile:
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


def add_face_seam(m: Mesh, radius: float, height: float, tiles: int, sides: int, size: Size) -> None:
    """A painted panel seam decal in a ring on a flat outer face; more tiles round the ring make it slimmer."""
    (v0, v1), shape = GROOVE
    half, up = TAU * radius * shape / tiles / 2, size.middle + height * size.radius + size.lift
    for s in range(sides):
        a0, a1 = TAU * s / sides, TAU * (s + 1) / sides
        corners = [(radius - half, a0, v0), (radius + half, a0, v1), (radius + half, a1, v1), (radius - half, a1, v0)]
        pts = [(r * size.radius * math.cos(a), r * size.radius * math.sin(a), up) for r, a, _ in corners]
        m.face(pts, PAINT_GROOVE, [(-a / TAU * tiles, v) for _, a, v in corners], [(0.0, 0.0, 1.0)] * 4)


def add_back_nut(m: Mesh, r: float, th: float, height: float, radius: float, size: Size) -> None:
    """A nut decal lying flat on the suspension side. The sheet is clear round the washer, so one square carries it."""
    u, v, solid = WASHER_NUT
    pad = 1.10
    corners = [(-1, -1), (-1, 1), (1, 1), (1, -1)]
    cos, sin = math.cos(th), math.sin(th)
    pts = [((r * cos + radius * pad * (x * cos - y * sin)) * size.radius, (r * sin + radius * pad * (x * sin + y * cos)) * size.radius,
            size.middle + height * size.radius - size.lift) for x, y in corners]
    m.face(pts, DECALS, [(u + solid * pad * x, v + solid * pad * y) for x, y in corners])


def add_bolt(m: Mesh, at: tuple[float, float], base: float, radius: float, height: float, turn: float, sides: int, size: Size) -> None:
    """A thin round washer on the outer face. A vanilla nut decal covers its top to the edge, so no bare rim shows round it."""
    def ring(rad: float, y: float) -> list[V3]:
        return [((at[0] + rad * math.cos(turn + TAU * i / sides)) * size.radius, (at[1] + rad * math.sin(turn + TAU * i / sides)) * size.radius,
                 size.middle + y * size.radius) for i in range(sides)]
    low, top = ring(radius, base), ring(radius, base + height)
    for pts in [[low[i - 1], low[i], top[i], top[i - 1]] for i in range(sides)] + [top]:
        m.face(pts, STEEL, planar_uv(pts))
    u, v, r = WASHER_NUT
    lift = size.lift / size.radius
    m.face(ring(radius, base + height + lift), DECALS, [(u + r * math.cos(TAU * i / sides), v + r * math.sin(TAU * i / sides)) for i in range(sides)])


def round_outline(radius: float, turn: float, sides: int) -> list[OutlinePoint]:
    angles = [turn + TAU * i / sides for i in range(sides)]
    return [(radius * math.cos(a), radius * math.sin(a), math.cos(a), math.sin(a)) for a in angles]


def hex_outline(radius: float, turn: float, cut: float) -> list[OutlinePoint]:
    """A hexagon with its corners cut off. Each point takes the light of the flat it ends."""
    flat, half = radius * math.cos(TAU / 12), radius / 2 - cut
    out = []
    for i in range(6):
        c, s = math.cos(turn + TAU * i / 6), math.sin(turn + TAU * i / 6)
        out += [(flat * c - e * s, flat * s + e * c, c, s) for e in (-half, half)]
    return out


def add_prism(m: Mesh, at: V3, outline: list[OutlinePoint], height: float, bevel: float, mat: str) -> None:
    """A standing prism, metres. The bevel round its top, if any, bends the light from the sides to it, so both stay flat."""
    def ring(inset: float, up: float) -> list[V3]:
        return [(at[0] + x - inset * nx, at[1] + y - inset * ny, at[2] + up) for x, y, nx, ny in outline]
    side: list[V3] = [(nx, ny, 0.0) for _, _, nx, ny in outline]
    top: list[V3] = [(0.0, 0.0, 1.0)] * len(outline)
    rings = [(ring(0, 0), side), (ring(0, height - bevel), side)] + ([(ring(bevel, height), top)] if bevel else [])
    for (low, dark), (high, light) in zip(rings, rings[1:]):
        for i in range(len(outline)):
            pts = [low[i - 1], low[i], high[i], high[i - 1]]
            m.face(pts, mat, planar_uv(pts), [dark[i - 1], dark[i], light[i], light[i - 1]])
    m.face(rings[-1][0], mat, planar_uv(rings[-1][0]), top)


def add_modelled_bolt(m: Mesh, at: tuple[float, float], base: float, radius: float, turn: float, full: bool, size: Size) -> None:
    """A washer and a hex bolt head whose top is a hex head decal, for a wheel so big that a nut decal looks coarse.

    The head's top edge has no bevel: any rim outside the decal makes the head look bigger than it (owner, 2026-12-25).
    The decal stands off further than others, since the game's rounding moves points at an edge by up to 4 mm."""
    w = radius * size.radius
    x, y, z = at[0] * size.radius, at[1] * size.radius, size.middle + base * size.radius
    washer, head = 0.16 * w, 0.44 * w
    add_prism(m, (x, y, z), round_outline(w, turn, 16 if full else 10), washer, 0.05 * w if full else 0.0, DARK)
    outline = hex_outline(0.76 * w, turn, (0.07 if full else 0.03) * w)
    add_prism(m, (x, y, z + washer), outline, head, 0.0, STEEL)
    u, v, flat = HEX_HEAD
    scale, spin = flat / (0.76 * w * math.cos(TAU / 12)), TAU / 12 - turn
    cos, sin = scale * math.cos(spin), scale * math.sin(spin)
    m.face([(x + a, y + b, z + washer + head + 2.7 * size.lift) for a, b, _, _ in outline], DECALS,
           [(u + a * cos - b * sin, v + a * sin + b * cos) for a, b, _, _ in outline])
