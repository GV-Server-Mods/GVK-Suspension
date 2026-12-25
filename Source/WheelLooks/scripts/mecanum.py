"""Mecanum wheel look: seven bare rollers, each held at its middle by a collar on the hub.

Sizes come from the owner's concept art (2026-12-25), measured by fitting a wheel to both pictures, with the width
pressed to the stock tire's. The art has six rollers; seven close the outline (owner: "ok with adding an extra
roller or two"), while eight turn stubby and touch. The rollers don't turn. Lengths in tire radii, frames as in parts.py.
"""
import math
from dataclasses import dataclass

import numpy as np

from parts import DARK, MOUNT, PAINT, STEEL, TAU, UV_PER_M, Mesh, Profile, Size, add_lathe, add_stud, planar_uv, simplify

Array = np.ndarray
ROLLER, CRADLE, LID = "Rubber", "BlackMetal", "BlackMattePlastic"      # metal end faces glare, FabricBlack is DLC; the art's rollers are smooth, plain and dark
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
    if shape == "plain":
        return [(GAP, 0.10), (GAP, reach(0) - 0.010), (GAP + 0.012, reach(0)), (0.40 * h, reach(0.40 * h)), (seam, reach(seam)), end[0], end[-1]]
    body = [(t, reach(t)) for t in (0.24 * h, 0.40 * h, 0.55 * h, seam - 0.008)]
    return [(GAP, 0.10), (GAP, reach(0) - 0.012), (GAP + 0.004, reach(0) - 0.004), (GAP + 0.014, reach(0))] + body + [
        (seam - 0.001, reach(seam) - 0.007), (seam + 0.004, reach(seam) - 0.007), (seam + 0.012, reach(seam) - 0.004), (0.5 * (seam + h), reach(0.5 * (seam + h)) - 0.005)] + end


def add_roller(m: Mesh, i: int, size: Size, lod: RollerLod, turn: int) -> None:
    frame = roller_frame(i, turn)
    h, tip = HALF_LENGTH, reach(HALF_LENGTH) - NOSE - 0.012
    lid = [(h, tip), (h, tip - 0.018), (h - 0.036, tip - 0.030), (h - 0.036, 0.0)]
    for end in (frame, Frame(frame.origin, -frame.axis, frame.start)):
        add_spun(m, rubber_profile(lod.shape), ROLLER, lod.sides, end, size)
        if lod.shape == "full":
            add_spun(m, lid[:2], ROLLER, lod.sides, end, size)
            add_spun(m, lid[1:], LID, lod.sides, end, size)
        else:
            add_spun(m, [(h, tip), (h, 0.0)], LID, lod.sides, end, size)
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
    half, top, over = 0.042, reach(0) + 0.016, math.radians(16)
    arc = (math.pi / 2 - over, 1.5 * math.pi + over)
    prof = [(-half, r - 0.01), (-half, top - 0.008), (0.008 - half, top), (half - 0.008, top), (half, top - 0.008), (half, r - 0.01)]
    add_spun(m, prof, CRADLE, max(4, lod.sides * 5 // 8), frame, size, arc)
    for angle, order in ((arc[0], 1), (arc[1], -1)):
        pts = [to_metres(frame.point(t, q, angle), size) for t, q in prof[::order]]
        m.face(pts, CRADLE, planar_uv(pts), None, 20.0)
    for angle in (math.pi / 2, 1.5 * math.pi):
        pin = Frame(frame.origin, frame.around(angle), frame.axis)
        add_spun(m, [(top - 0.020, 0.058), (top + 0.006, 0.058), (top + 0.012, 0.052), (top + 0.012, 0.034)], CRADLE, max(8, lod.sides // 2), pin, size)
        add_spun(m, [(top + 0.012, 0.034), (top + 0.022, 0.034), (top + 0.026, 0.030), (top + 0.026, 0.0)], STEEL, max(8, lod.sides // 2), pin, size)


def add_block(m: Mesh, rings: list[list[Array]], mat: str, size: Size) -> None:
    """Skin between closed outlines of equal length (counter-clockwise round the way they are stacked), with a lid."""
    for low, high in zip(rings, rings[1:]):
        for i in range(len(low)):
            j = (i + 1) % len(low)
            pts = [to_metres(p, size) for p in (low[i], low[j], high[j], high[i])]
            m.face(pts, mat, planar_uv(pts), None, 5.0)
    lid = [to_metres(p, size) for p in rings[-1]]
    m.face(lid, mat, planar_uv(lid), None, 5.0)


def hub_outline(inset: float, z: float, chamfer: float) -> list[Array]:
    """A polygon with its corners cut, a flat facing each roller."""
    flat = HUB_CORNER * math.cos(math.pi / COUNT) - inset
    half = flat * math.tan(math.pi / COUNT) - chamfer
    out = []
    for i in range(COUNT):
        a = TAU * i / COUNT
        n, t = np.array([math.cos(a), math.sin(a), 0.0]), np.array([-math.sin(a), math.cos(a), 0.0])
        out += [flat * n + s * half * t + np.array([0.0, 0.0, z]) for s in ((-1, 1) if chamfer else (1,))]
    return out


def add_hub(m: Mesh, size: Size, lod: RollerLod, turn: int) -> None:
    inset, bevel = 0.066, 0.048         # the block's slope ends at the cap, so no lip shows
    z = HUB_HALF
    if lod.shape == "bare":
        halves = [[hub_outline(0, 0, HUB_CHAMFER), hub_outline(0, z, HUB_CHAMFER)]]
    else:
        halves = [[hub_outline(0, 0, HUB_CHAMFER), hub_outline(0, z - bevel, HUB_CHAMFER), hub_outline(inset, z, HUB_CHAMFER * 0.7)]]
    for rings in halves:
        add_block(m, rings, PAINT, size)
        flipped = [[p * np.array([1, 1, -1]) for p in ring[::-1]] for ring in rings]
        add_block(m, flipped, PAINT, size)
    if lod.shape != "bare":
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
    """The big round cap on the outer face: a flat face, two stepped rings, and two bolts in dark seats."""
    f = CAP_FRONT
    if lod.shape == "full":
        prof = [(0.0, f), (0.376, f), (0.384, f - 0.007), (0.384, f - 0.020), (0.404, f - 0.020), (0.412, f - 0.027), (0.412, f - 0.048), (0.430, f - 0.048),
                (0.440, f - 0.057), (0.440, f - 0.090), (0.431, f - 0.093), (0.431, f - 0.103), (0.450, f - 0.106), (0.450, HUB_HALF - 0.01)]
    else:
        prof = [(0.0, f), (0.382, f), (0.384, f - 0.020), (0.412, f - 0.024), (0.412, f - 0.048), (0.440, f - 0.054), (0.450, HUB_HALF - 0.01)]
    if lod.shape == "bare":
        prof = [(0.0, f), (0.382, f), (0.440, f - 0.050), (0.450, HUB_HALF - 0.01)]
    add_lathe(m, prof[::-1], PAINT, lod.turn, size)
    if lod.shape == "bare":
        return
    for k in (0, 1):
        a = math.radians(CAP_BOLT_ANGLE + 180 * k)
        add_stud(m, 0.278, a, f, 0.066, 0.004, 20, 0, DARK, size)
        add_stud(m, 0.278, a, f + 0.004, 0.054, 0.005, 20 if lod.shape == "full" else 10, 0, PAINT, size)
        add_stud(m, 0.278, a, f + 0.009, 0.040, 0.018, 6, 0.005 if lod.shape == "full" else 0, PAINT, size)
    if lod.shape == "full":
        for k in range(8):
            add_slot(m, math.radians(CAP_BOLT_ANGLE + 22.5 + 45 * k), size)


def add_slot(m: Mesh, angle: float, size: Size) -> None:
    """A dark slot on the cap's rim, 2 mm proud of it."""
    out, along = np.array([math.cos(angle), math.sin(angle), 0.0]), np.array([-math.sin(angle), math.cos(angle), 0.0])

    def ring(r: float) -> list[Array]:
        return [r * out + a * 0.026 * along + np.array([0.0, 0.0, CAP_FRONT - 0.0735 + b * 0.008]) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    add_block(m, [ring(0.430), ring(0.4405)], DARK, size)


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
