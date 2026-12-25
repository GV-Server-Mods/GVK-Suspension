"""Mecanum wheel look: seven bare rollers, each held at its middle by a collar on the hub.

Sizes come from the owner's concept art (2026-12-25), measured by fitting a wheel to both pictures, with the width
pressed to the stock tire's. The art has six rollers; seven close the outline (owner: "ok with adding an extra
roller or two"), while eight turn stubby and touch. The rollers don't turn. Lengths in tire radii, frames as in parts.py.
"""
import math
from dataclasses import dataclass

import numpy as np

from parts import DECALS, MOUNT, PAINT, STEEL, TAU, UV_PER_M, Mesh, Profile, Size, add_lathe, add_stud, planar_uv, simplify

Array = np.ndarray
ROLLER, CRADLE = "Rubber", "BlackMetal"      # the art's rollers are smooth, plain and dark
COUNT = 7
AXIS_RADIUS = 0.765                 # roller axis at its middle, from the wheel's axle
TILT = math.radians(52)             # roller axis against the wheel's axle; 46 in the art, more here to fit the width
HALF_LENGTH = 0.487
GAP = 0.062                         # half the space between the two rubber halves
SEAM = 0.69                         # where the end piece starts, share of the half length
WAIST, BELLY = 0.230, 0.85          # radius at the middle, and how much of the round-outline taper the rubber follows
NOSE = 0.010                        # how much the rounded end takes off the radius
HUB_CORNER, HUB_HALF, HUB_CHAMFER = 0.575, 0.185, 0.040
CAP_FRONT = 0.400
CAP_WALL = 0.440                    # radius of the cap's rim, where the slots sit
CAP_SEAM, SIDE_SEAM = 0.385, 0.366      # the cap's seam lines: radius of the one on its face, height of the one round the corner
SLOT_HEIGHT, SLOT_HALF = 0.271, 0.040   # the slots sit midway between the side seam and the hub; half their length
LIFT = 0.0015                       # metres a decal floats over its surface
SEAM_HALF = 0.0095                  # half the width of the seam decal


@dataclass
class Disc:
    """A round vanilla decal: its material, middle and the radius it is solid to, in the sheet's UVs."""
    material: str
    u: float
    v: float
    radius: float


END_CAP = Disc("Atlas3_Darker", 0.0930, 0.9060, 0.0815)         # Atlas3 piece 4, hub cap
CAP_BOLT = Disc("Atlas3_Colorable", 0.96945, 0.78125, 0.0280) # Atlas3 piece 14, a domed head sunk in a ring
SOCKET = Disc(DECALS, 0.2654, 0.98435, 0.0138)                  # Decals piece 9, hex socket head
SLOT = ("Atlas3_Colorable", (0.6274, 0.1274, 0.8726, 0.2476))   # Atlas3 piece 38, framed black slot
GROOVE = ((0.4834, 0.5166), 34 / 1024)      # Atlas4 piece 3, V groove: its V range and height over length
RUBBER_GROOVE, PAINT_GROOVE = "Atlas4_VeryDark", "Atlas4_Colorable"


@dataclass
class RollerLod:
    sides: int                      # segments round a roller
    turn: int                       # segments round the hub
    shape: str                      # "full", "plain" or "bare": how much of the profiles stays
    distance: int                   # metres where this LOD takes over


LODS = [RollerLod(36, 64, "full", 0), RollerLod(18, 32, "plain", 10), RollerLod(12, 16, "bare", 45), RollerLod(6, 8, "bare", 110)]


@dataclass
class Frame:
    """Where a turned part sits: origin, its axis, and the direction its angle starts from."""
    origin: Array
    axis: Array
    start: Array

    def point(self, along: float, radius: float, angle: float) -> Array:
        return self.origin + along * self.axis + radius * self.around(angle)

    def around(self, angle: float) -> Array:
        return math.cos(angle) * self.start + math.sin(angle) * np.cross(self.axis, self.start)


def roller_frame(i: int, turn: int) -> Frame:
    """turn: 1 for the right-hand wheel, whose rollers lead clockwise toward the outer face, -1 mirrored."""
    a = TAU * i / COUNT
    out = np.array([math.cos(a), math.sin(a), 0.0])
    tangent = np.array([-math.sin(a), math.cos(a), 0.0])
    axis = math.cos(TILT) * np.array([0.0, 0.0, 1.0]) - turn * math.sin(TILT) * tangent
    return Frame(AXIS_RADIUS * out, axis, out)


def reach(t: float) -> float:
    """Roller radius at t along its axis: nearly the barrel that keeps the wheel's outline round, a little straighter."""
    across = t * math.sin(TILT)
    return WAIST - BELLY * (math.hypot(AXIS_RADIUS, across) - AXIS_RADIUS)


def to_metres(p: Array, size: Size) -> tuple[float, float, float]:
    return float(p[0]) * size.radius, float(p[1]) * size.radius, size.middle + float(p[2]) * size.radius


def add_spun(m: Mesh, prof: Profile, mat: str, sides: int, frame: Frame, size: Size, arc: tuple[float, float] = (0.0, TAU)) -> None:
    """Spin a (along, radius) profile round the frame's axis; walking the profile forward, its lit side is on the left."""
    d = np.diff(np.array(prof), axis=0)
    own = np.stack([-d[:, 1], d[:, 0]], 1) / np.hypot(d[:, 0], d[:, 1])[:, None]
    first, last = own.copy(), own.copy()
    for i in range(len(own) - 1):
        if own[i] @ own[i + 1] > math.cos(math.radians(40)):
            last[i] = first[i + 1] = (own[i] + own[i + 1]) / np.linalg.norm(own[i] + own[i + 1])
    tiles = max(1, round(TAU * max(r for _, r in prof) * size.radius * UV_PER_M))
    length = np.concatenate([[0.0], np.cumsum(np.hypot(d[:, 0], d[:, 1]))]) * size.radius * UV_PER_M

    def light(n: Array, angle: float) -> tuple[float, float, float]:
        v = n[0] * frame.axis + n[1] * frame.around(angle)
        return float(v[0]), float(v[1]), float(v[2])

    for s in range(sides):
        a0, a1 = (arc[0] + (arc[1] - arc[0]) * k / sides for k in (s, s + 1))
        for i, ((t0, r0), (t1, r1)) in enumerate(zip(prof, prof[1:])):
            corners = [(t0, r0, a0, first[i], 0), (t0, r0, a1, first[i], 0), (t1, r1, a1, last[i], 1), (t1, r1, a0, last[i], 1)]
            if r0 < 1e-6:
                corners.pop(1)
            if r1 < 1e-6:
                corners.pop()
            pts = [to_metres(frame.point(t, r, a), size) for t, r, a, _, _ in corners]
            uvs = [(a / TAU * tiles, float(length[i + e])) for _, _, a, _, e in corners]
            m.face(pts, mat, uvs, [light(n, a) for _, _, a, n, _ in corners])


def rubber_profile(shape: str) -> Profile:
    """One rubber half, from the collar to the edge of its end face."""
    h, seam, tip = HALF_LENGTH, SEAM * HALF_LENGTH, reach(HALF_LENGTH) - NOSE
    if shape == "bare":
        return [(GAP, 0.10), (GAP, reach(0)), (0.5 * h, reach(0.5 * h)), (h - 0.03, reach(h - 0.03)), (h, tip - 0.012)]
    end = [(h - 0.040, reach(h - 0.040) - 0.006), (h - 0.018, tip + 0.008), (h - 0.005, tip), (h, tip - 0.012)]
    band = [(t, reach(t)) for t in (seam - SEAM_HALF, seam + SEAM_HALF)]        # the seam decal lies flat on this strip
    if shape == "plain":
        return [(GAP, 0.10), (GAP, reach(0) - 0.010), (GAP + 0.012, reach(0)), (0.40 * h, reach(0.40 * h))] + band + [end[0], end[-1]]
    body = [(t, reach(t)) for t in (0.24 * h, 0.40 * h, 0.55 * h)]
    return [(GAP, 0.10), (GAP, reach(0) - 0.012), (GAP + 0.004, reach(0) - 0.004), (GAP + 0.014, reach(0))] + body + band + [(0.5 * (seam + h), reach(0.5 * (seam + h)) - 0.002)] + end


def add_seam(m: Mesh, frame: Frame, size: Size, sides: int) -> None:
    """A V-groove decal round the rubber, one flat piece on each of its facets."""
    seam, ((v0, v1), shape) = SEAM * HALF_LENGTH, GROOVE
    lift = LIFT / size.radius / math.cos(math.pi / sides)
    tiles = round(TAU * reach(seam) * shape / (2 * SEAM_HALF))
    for s in range(sides):
        a0, a1 = TAU * s / sides, TAU * (s + 1) / sides
        corners = [(seam - SEAM_HALF, a0, v0), (seam - SEAM_HALF, a1, v0), (seam + SEAM_HALF, a1, v1), (seam + SEAM_HALF, a0, v1)]
        m.face([to_metres(frame.point(t, reach(t) + lift, a), size) for t, a, _ in corners], RUBBER_GROOVE, [(a / TAU * tiles, v) for _, a, v in corners],
               [tuple(float(c) for c in frame.around(a)) for _, a, _ in corners])


def add_disc(m: Mesh, frame: Frame, along: float, radius: float, mat: str, sides: int, size: Size, decal: Disc | None = None) -> None:
    """A flat round face across the frame's axis, or a decal just over one."""
    angles = [TAU * i / sides for i in range(sides)]
    pts = [to_metres(frame.point(along + (LIFT / size.radius if decal else 0.0), radius, a), size) for a in angles]
    if decal:
        m.face(pts, decal.material, [(decal.u + decal.radius * math.cos(a), decal.v + decal.radius * math.sin(a)) for a in angles])
    else:
        m.face(pts, mat, planar_uv(pts))


def add_roller(m: Mesh, i: int, size: Size, lod: RollerLod, turn: int) -> None:
    frame = roller_frame(i, turn)
    h, tip = HALF_LENGTH, reach(HALF_LENGTH) - NOSE - 0.012
    for end in (frame, Frame(frame.origin, -frame.axis, frame.start)):
        add_spun(m, rubber_profile(lod.shape), ROLLER, lod.sides, end, size)
        add_disc(m, end, h, tip, ROLLER, lod.sides, size)
        if lod.distance < 110:
            add_disc(m, end, h, 0.92 * tip, "", lod.sides, size, END_CAP)
        if lod.shape != "bare":
            add_seam(m, end, size, lod.sides)
    add_collar(m, frame, size, lod)


def add_collar(m: Mesh, frame: Frame, size: Size, lod: RollerLod) -> None:
    """The ring between the rubber halves, and the cradle that holds it from the hub's side by two pins.

    The cradle stands proud of the rubber, so it stops at the pins and leaves the side that meets the ground clear."""
    r = reach(0) - 0.012
    if lod.shape == "bare":
        add_spun(m, [(-GAP, r), (GAP, r)], CRADLE, lod.sides, frame, size)
        return
    w, edge = GAP - 0.004, 0.007
    add_spun(m, [(-w, 0.10), (-w, r), (edge - w, r)], MOUNT, lod.sides, frame, size)
    add_spun(m, [(edge - w, r), (w - edge, r)], CRADLE, lod.sides, frame, size)
    add_spun(m, [(w - edge, r), (w, r), (w, 0.10)], MOUNT, lod.sides, frame, size)
    half, top, over = 0.042, reach(0) + 0.016, math.radians(8)         # the strap ends under the round bosses
    arc = (math.pi / 2 - over, 1.5 * math.pi + over)
    prof = [(-half, r - 0.01), (-half, top - 0.008), (0.008 - half, top), (half - 0.008, top), (half, top - 0.008), (half, r - 0.01)]
    add_spun(m, prof, CRADLE, max(4, lod.sides * 5 // 8), frame, size, arc)
    for angle, order in ((arc[0], 1), (arc[1], -1)):
        pts = [to_metres(frame.point(t, q, angle), size) for t, q in prof[::order]]
        m.face(pts, CRADLE, planar_uv(pts), None, 20.0)
    for angle in (math.pi / 2, 1.5 * math.pi):
        pin = Frame(frame.origin, frame.around(angle), frame.axis)
        add_spun(m, [(top - 0.040, 0.058), (top + 0.006, 0.058), (top + 0.012, 0.052), (top + 0.012, 0.034)], CRADLE, max(8, lod.sides // 2), pin, size)
        add_spun(m, [(top + 0.012, 0.034), (top + 0.022, 0.034)], STEEL, max(8, lod.sides // 2), pin, size)
        add_disc(m, pin, top + 0.022, 0.034, STEEL, max(8, lod.sides // 2), size)
        add_disc(m, pin, top + 0.022, 0.034, "", max(8, lod.sides // 2), size, SOCKET)


def add_block(m: Mesh, rings: list[list[Array]], mat: str, size: Size) -> None:
    """Skin between closed outlines of equal length (counter-clockwise round the way they are stacked), with a lid."""
    for low, high in zip(rings, rings[1:]):
        for i in range(len(low)):
            j = (i + 1) % len(low)
            pts = [to_metres(p, size) for p in (low[i], low[j], high[j], high[i])]
            m.face(pts, mat, planar_uv(pts), None, 5.0)
    lid = [to_metres(p, size) for p in rings[-1]]
    m.face(lid, mat, planar_uv(lid), None, 5.0)


def add_rounded(m: Mesh, profile: Profile, chamfer: float, ease: float, mat: str, size: Size) -> None:
    """Both halves of the hub from its middle out: a wall, a narrow edge strip, the bevel, another strip and the front.

    The light bends evenly round the seven corners. Wall, bevel and front are each lit flat from edge to edge, so all the
    turning happens in the strips and the two edges read as crisp lines.
    """
    rings = [hub_outline(i, z, chamfer * (1 - 0.3 * min(1.0, i / profile[-1][0])), ease) for i, z in profile]
    base = np.array(rings[0])
    ahead = np.roll(base, -1, 0) - base
    across = np.stack([ahead[:, 1], -ahead[:, 0], 0 * ahead[:, 0]], 1) / np.linalg.norm(ahead, axis=1)[:, None]
    across = across + np.roll(across, 1, 0)
    across /= np.linalg.norm(across, axis=1)[:, None]
    (i0, z0), (i1, z1) = profile[2:4]
    slope = math.atan2(i1 - i0, z1 - z0)
    rises = [0.0, 0.0, slope, slope, math.pi / 2]
    up = np.array([0.0, 0.0, 1.0])
    light = [math.cos(r) * across + math.sin(r) * up for r in rises]
    count = len(base)
    faces = [[(k, i), (k, (i + 1) % count), (k + 1, (i + 1) % count), (k + 1, i)] for k in range(len(rings) - 1) for i in range(count)]
    for face in faces + [[(len(rings) - 1, i) for i in range(count)]]:
        for flip in (np.array([1, 1, 1]), np.array([1, 1, -1])):
            ids = face[::int(flip[2])]
            pts = [to_metres(rings[k][i] * flip, size) for k, i in ids]
            m.face(pts, mat, planar_uv(pts), [tuple(float(c) for c in light[k][i] * flip) for k, i in ids])


def hub_outline(inset: float, z: float, chamfer: float, ease: float = 0.0) -> list[Array]:
    """A polygon with its corners cut, a flat facing each roller. ease: half the width of a strip along each upright edge."""
    flat = HUB_CORNER * math.cos(math.pi / COUNT) - inset
    half = flat * math.tan(math.pi / COUNT) - chamfer
    out = []
    for i in range(COUNT):
        a = TAU * i / COUNT
        n, t = np.array([math.cos(a), math.sin(a), 0.0]), np.array([-math.sin(a), math.cos(a), 0.0])
        lean, sink = math.cos(math.pi / COUNT), math.sin(math.pi / COUNT)
        spots = [(-half - ease * lean, -ease * sink), (ease - half, 0.0), (half - ease, 0.0), (half + ease * lean, -ease * sink)] if ease else [(-half, 0.0), (half, 0.0)]
        out += [(flat + rise) * n + along * t + np.array([0.0, 0.0, z]) for along, rise in spots]
    return out


def add_hub(m: Mesh, size: Size, lod: RollerLod, turn: int) -> None:
    inset, bevel = 0.060, 0.060         # leaves a narrow front face round the cap, so the bevel's inner edge shows
    z = HUB_HALF
    if lod.shape == "bare":
        rings = [hub_outline(0, 0, HUB_CHAMFER), hub_outline(0, z, HUB_CHAMFER)]
        add_block(m, rings, PAINT, size)
        add_block(m, [[p * np.array([1, 1, -1]) for p in ring[::-1]] for ring in rings], PAINT, size)
    else:
        slope = math.hypot(inset, bevel)
        edge, corner = 0.003, 0.015                                     # half the width of the strips on the bevel's edges and the seven corners
        across, up = edge * inset / slope, edge * bevel / slope
        profile = [(0.0, 0.0), (0.0, z - bevel - edge), (across, z - bevel + up), (inset - across, z - up), (inset + edge, z)]
        add_rounded(m, profile, HUB_CHAMFER, corner, PAINT, size)
        for i in range(COUNT):
            add_foot(m, roller_frame(i, turn), size)
    add_cap(m, size, lod)
    add_back(m, size, lod)


def add_foot(m: Mesh, frame: Frame, size: Size) -> None:
    """The arm from the hub's flat up into the cradle."""
    side = np.cross(frame.axis, frame.start)                           # outlines run counter-clockwise seen from outside
    flat = HUB_CORNER * math.cos(math.pi / COUNT)

    def ring(r: float, wide: float, thick: float) -> list[Array]:
        w, t, c = wide, thick, 0.012
        return [r * frame.start + a * side + b * frame.axis
                for a, b in ((c - w, t), (-w, t - c), (-w, c - t), (c - w, -t), (w - c, -t), (w, c - t), (w, t - c), (w - c, t))]

    under = AXIS_RADIUS - reach(0)                                     # the rubber's lowest point
    add_block(m, [ring(flat - 0.03, 0.116, 0.070), ring(under - 0.010, 0.116, 0.070), ring(under - 0.004, 0.109, 0.063)], PAINT, size)
    add_block(m, [ring(flat, 0.096, 0.040), ring(under + 0.030, 0.096, 0.040)], PAINT, size)


def add_cap(m: Mesh, size: Size, lod: RollerLod) -> None:
    """The big round cap on the outer face: a flat face with one bevel. The two seams, two bolts and eight slots are decals."""
    f = CAP_FRONT
    if lod.shape == "full":
        prof = [(0.0, f), (CAP_WALL - 0.022, f), (CAP_WALL - 0.0065, f - 0.0065), (CAP_WALL, f - 0.022), (CAP_WALL, HUB_HALF - 0.01)]
    else:
        prof = [(0.0, f), (CAP_WALL - 0.017, f), (CAP_WALL, f - 0.017), (CAP_WALL, HUB_HALF - 0.01)]
    add_lathe(m, prof[::-1], PAINT, lod.turn, size)
    if lod.shape == "bare":
        return
    add_cap_seams(m, lod.turn, size)
    for k in (0, 1):
        a = math.radians(CAP_BOLT_ANGLE + 180 * k)
        out = np.array([math.cos(a), math.sin(a), 0.0])
        add_disc(m, Frame(0.278 * out, np.array([0.0, 0.0, 1.0]), out), f, 0.064, "", 24 if lod.shape == "full" else 12, size, CAP_BOLT)
    for k in range(8):
        add_slot(m, (k + 0.5) / 8, lod.turn, size)


def add_cap_seams(m: Mesh, sides: int, size: Size) -> None:
    """Two painted V-groove decals in rings, one on the cap's face and one on its side just round the corner."""
    (v0, v1), shape = GROOVE
    lift = LIFT / size.radius
    wall = CAP_WALL + lift / math.cos(math.pi / sides)
    face_half, side_half = (TAU * r * shape / tiles / 2 for r, tiles in ((CAP_SEAM, 4), (CAP_WALL, 5)))
    face = [(CAP_SEAM - face_half, CAP_FRONT + lift), (CAP_SEAM + face_half, CAP_FRONT + lift)]
    side = [(wall, SIDE_SEAM + side_half), (wall, SIDE_SEAM - side_half)]
    for (inner, outer), tiles, on_face in ((face, 4, True), (side, 5, False)):
        for s in range(sides):
            a0, a1 = TAU * s / sides, TAU * (s + 1) / sides
            corners = [(inner, a0, v0), (outer, a0, v1), (outer, a1, v1), (inner, a1, v0)]
            pts = [to_metres(np.array([r * math.cos(a), r * math.sin(a), z]), size) for (r, z), a, _ in corners]
            light = [(0.0, 0.0, 1.0) if on_face else (math.cos(a), math.sin(a), 0.0) for _, a, _ in corners]
            m.face(pts, PAINT_GROOVE, [(-a / TAU * tiles, v) for _, a, v in corners], light)


def add_slot(m: Mesh, share: float, turn: int, size: Size) -> None:
    """A slot decal on the cap's rim, folded at the edge between two facets this share of the way round."""
    mat, (u0, v0, u1, v1) = SLOT
    middle, reach_a, facet = share * TAU, SLOT_HALF / CAP_WALL, math.pi / turn
    flat = CAP_WALL * math.cos(facet) + LIFT / size.radius
    tall = SLOT_HALF * (v1 - v0) / (u1 - u0)
    half_way = (u0 + u1) / 2
    for (a0, ua), (a1, ub) in (((-reach_a, u0), (0.0, half_way)), ((0.0, half_way), (reach_a, u1))):
        corners = [(a0, -tall, ua, v0), (a1, -tall, ub, v0), (a1, tall, ub, v1), (a0, tall, ua, v1)]
        spots = [(middle + a, flat / math.cos(facet - abs(a)), SLOT_HEIGHT + z) for a, z, _, _ in corners]
        pts = [to_metres(np.array([r * math.cos(a), r * math.sin(a), z]), size) for a, r, z in spots]
        m.face(pts, mat, [(u, v) for _, _, u, v in corners], [(math.cos(a), math.sin(a), 0.0) for a, _, _ in spots])


CAP_BOLT_ANGLE = -64.0              # against the first roller


def add_back(m: Mesh, size: Size, lod: RollerLod) -> None:
    """Suspension side: a bolted plate, then the axle at Keen's sizes to meet the arm."""
    def metres(r: float, y: float) -> tuple[float, float]:
        return r / 3.85, (y * size.radius / 3.85 - size.middle) / size.radius

    axle = [metres(*p) for p in ((0.0, -2.24), (0.27, -2.24), (0.31, -2.20), (0.31, -1.77), (0.50, -1.77), (0.55, -1.72), (0.55, -1.08), (0.60, -1.00))]
    plate = [(0.215, -0.350), (0.255, -0.332), (0.262, -0.300), (0.400, -0.300), (0.414, -0.286), (0.414, -HUB_HALF)]
    add_lathe(m, simplify(axle + plate, 0.0 if lod.shape == "full" else 0.01), MOUNT, lod.turn, size)
    if lod.shape != "bare":
        for i in range(10):
            add_stud(m, 0.330, TAU * i / 10, -0.300, 0.026, 0.028, 6, 0.004 if lod.shape == "full" else 0, STEEL, size, -1)


def mecanum_mesh(size: Size, lod: RollerLod, turn: int) -> Mesh:
    m = Mesh()
    for i in range(COUNT):
        add_roller(m, i, size, lod, turn)
    add_hub(m, size, lod, turn)
    return m
