"""Mecanum wheel look: seven bare rollers, each held at its middle by a collar on the hub.

Sizes come from the owner's concept art (2026-12-25), measured by fitting a wheel to both pictures, with the width
pressed to the stock tire's. The art has six rollers; seven close the outline (owner: "ok with adding an extra
roller or two"), while eight turn stubby and touch. The rollers don't turn. Lengths in tire radii, frames as in parts.py.
"""
import math
from dataclasses import dataclass

import numpy as np

from parts import DECALS, GROOVE, HEX_SOCKET, MOUNT, PAINT, PAINT_GROOVE, TAU, UV_PER_M, Mesh, Profile, Size, add_back_nut, add_face_seam, add_lathe, planar_uv, simplify

Array = np.ndarray
ROLLER, CRADLE = "Rubber", "BlackMetal"      # the art's rollers are smooth, plain and dark
COUNT = 7
GAP = 0.062                         # half the space between the two rubber halves
SEAM = 0.69                         # where the end piece starts, share of the half length
BELLY = 0.85                        # how much of the round-outline taper the rubber follows
NOSE = 0.010                        # how much the rounded end takes off the radius
HUB_CORNER, HUB_CHAMFER = 0.575, 0.040
CAP_WALL, CAP_SEAM = 0.440, 0.385   # radius of the cap's rim, and of the seam line on its face
# how far these stand out from the hub's front: the cap's face, its seam round the corner, and the slots midway to the hub
CAP_TALL, SIDE_SEAM, SLOT_HEIGHT = 0.215, 0.181, 0.086
SLOT_HALF = 0.040                   # half a slot's length
SEAM_HALF = 0.0095                  # half the width of the seam decal


@dataclass
class Disc:
    """A round vanilla decal: its material, middle and the radius it is solid to, in the sheet's UVs.

    The sheet is clear just past that radius, so a shape with few sides carries it: sides, and how far their middles stand
    past the radius, as a factor."""
    material: str
    u: float
    v: float
    radius: float
    sides: int
    pad: float


END_CAP = Disc("Atlas3_Darker", 0.0930, 0.9060, 0.0815, 12, 1.04)         # Atlas3 piece 4, hub cap
CAP_BOLT = Disc("Atlas3_Colorable", 0.96945, 0.78125, 0.0280, 4, 1.08) # Atlas3 piece 14, a domed head sunk in a ring
SOCKET = Disc(DECALS, *HEX_SOCKET, 4, 1.10)                  # Decals piece 9, hex socket head
SLOT = ("Atlas3_Colorable", (0.6274, 0.1274, 0.8726, 0.2476))   # Atlas3 piece 38, framed black slot
RUBBER_GROOVE = "Atlas4_VeryDark"


@dataclass
class Form:
    """The rollers' proportions on one wheel size: they lean less and grow longer to fill a wider wheel without touching."""
    axis_radius: float              # roller axis at its middle, from the wheel's axle
    tilt: float                     # degrees between the roller's axis and the wheel's axle; 46 in the art
    half_length: float
    hub: float                      # the hub's size across; thicker rollers leave it less room
    hub_half: float                 # half its width

    @property
    def lean(self) -> float:
        return math.radians(self.tilt)

    @property
    def collar(self) -> float:
        """Radius of the collar between the two rubber halves."""
        return self.reach(0) - 0.012

    @property
    def cap_front(self) -> float:
        return self.hub_half + CAP_TALL

    def reach(self, t: float) -> float:
        """Roller radius at t along its axis: nearly the barrel that keeps the wheel's outline round, a little straighter."""
        across = t * math.sin(self.lean)
        return OUTLINE - self.axis_radius - BELLY * (math.hypot(self.axis_radius, across) - self.axis_radius)


OUTLINE = 0.995                     # the rubber's furthest point from the axle
NARROW = Form(0.765, 52, 0.487, 1.0, 0.185)
FORMS = {"1x1": Form(0.730, 34, 0.940, 0.865, 0.6185), "2x2": NARROW, "3x3": NARROW, "5x5": Form(0.750, 44, 0.600, 0.940, 0.2985)}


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


def roller_frame(i: int, turn: int, form: Form) -> Frame:
    """turn: 1 for the right-hand wheel, whose rollers lead clockwise toward the outer face, -1 mirrored."""
    a = TAU * i / COUNT
    out = np.array([math.cos(a), math.sin(a), 0.0])
    tangent = np.array([-math.sin(a), math.cos(a), 0.0])
    axis = math.cos(form.lean) * np.array([0.0, 0.0, 1.0]) - turn * math.sin(form.lean) * tangent
    return Frame(form.axis_radius * out, axis, out)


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


def rubber_profile(shape: str, form: Form) -> Profile:
    """One rubber half, from the collar to the edge of its end face. It starts inside the collar, so no air shows between them."""
    h, seam, tip, start = form.half_length, SEAM * form.half_length, form.reach(form.half_length) - NOSE, form.collar - 0.004
    if shape == "bare":
        return [(GAP, start), (GAP, form.reach(0)), (0.5 * h, form.reach(0.5 * h)), (h - 0.03, form.reach(h - 0.03)), (h, tip - 0.012)]
    end = [(h - 0.040, form.reach(h - 0.040) - 0.006), (h - 0.018, tip + 0.008), (h - 0.005, tip), (h, tip - 0.012)]
    band = [(t, form.reach(t)) for t in (seam - SEAM_HALF, seam + SEAM_HALF)]        # the seam decal lies flat on this strip
    body = [(GAP - 0.004, start), (GAP + 0.012, form.reach(0)), (0.40 * h, form.reach(0.40 * h))]
    return body + band + (end if shape == "full" else [end[0], end[-1]])


def add_seam(m: Mesh, frame: Frame, size: Size, sides: int, form: Form) -> None:
    """A V-groove decal round the rubber, one flat piece on each of its facets."""
    seam, ((v0, v1), shape) = SEAM * form.half_length, GROOVE
    lift = size.lift / size.radius / math.cos(math.pi / sides)
    taper = (form.reach(seam - SEAM_HALF) - form.reach(seam + SEAM_HALF)) / (2 * SEAM_HALF)
    tiles = round(TAU * form.reach(seam) * shape / (2 * SEAM_HALF))
    for s in range(sides):
        a0, a1 = TAU * s / sides, TAU * (s + 1) / sides
        corners = [(seam - SEAM_HALF, a0, v0), (seam - SEAM_HALF, a1, v0), (seam + SEAM_HALF, a1, v1), (seam + SEAM_HALF, a0, v1)]
        m.face([to_metres(frame.point(t, form.reach(t) + lift, a), size) for t, a, _ in corners], RUBBER_GROOVE, [(a / TAU * tiles, v) for _, a, v in corners],
               [tuple(float(c) for c in (frame.around(a) + taper * frame.axis) / math.hypot(1, taper)) for _, a, _ in corners])


def add_disc(m: Mesh, frame: Frame, along: float, radius: float, mat: str, sides: int, size: Size) -> None:
    """A flat round face across the frame's axis."""
    pts = [to_metres(frame.point(along, radius, TAU * i / sides), size) for i in range(sides)]
    m.face(pts, mat, planar_uv(pts))


def add_round_decal(m: Mesh, frame: Frame, along: float, radius: float, decal: Disc, size: Size) -> None:
    """A round decal just over a flat face across the frame's axis. radius: where its solid part ends."""
    corner = decal.pad / math.cos(math.pi / decal.sides)
    angles = [TAU * (i + 0.5) / decal.sides for i in range(decal.sides)]
    pts = [to_metres(frame.point(along + size.lift / size.radius, radius * corner, a), size) for a in angles]
    m.face(pts, decal.material, [(decal.u + decal.radius * corner * math.cos(a), decal.v + decal.radius * corner * math.sin(a)) for a in angles])


def add_roller(m: Mesh, i: int, size: Size, lod: RollerLod, turn: int, form: Form) -> None:
    frame = roller_frame(i, turn, form)
    h, tip = form.half_length, form.reach(form.half_length) - NOSE - 0.012
    for end in (frame, Frame(frame.origin, -frame.axis, frame.start)):
        add_spun(m, rubber_profile(lod.shape, form), ROLLER, lod.sides, end, size)
        add_disc(m, end, h, tip, ROLLER, lod.sides, size)
        if lod.distance < 110:
            add_round_decal(m, end, h, 0.92 * tip, END_CAP, size)
        if lod.shape != "bare":
            add_seam(m, end, size, lod.sides, form)
    add_collar(m, frame, size, lod, form)


def add_collar(m: Mesh, frame: Frame, size: Size, lod: RollerLod, form: Form) -> None:
    """The ring between the rubber halves, and the cradle that holds it from the hub's side by two pins.

    The cradle stands proud of the rubber, so it stops at the pins and leaves the side that meets the ground clear."""
    r = form.collar
    if lod.shape == "bare":
        add_spun(m, [(-GAP, r), (GAP, r)], CRADLE, lod.sides, frame, size)
        return
    edge = GAP - 0.009
    for t0, t1, mat in ((-GAP, -edge, MOUNT), (-edge, edge, CRADLE), (edge, GAP, MOUNT)):
        add_spun(m, [(t0, r), (t1, r)], mat, lod.sides, frame, size)
    half, top, over = 0.042, form.reach(0) + 0.016, math.radians(8)         # the strap ends under the round bosses
    arc = (math.pi / 2 - over, 1.5 * math.pi + over)
    prof = [(-half, r - 0.01), (-half, top - 0.008), (0.008 - half, top), (half - 0.008, top), (half, top - 0.008), (half, r - 0.01)]
    add_spun(m, prof, CRADLE, max(4, lod.sides * 5 // 8), frame, size, arc)
    sides = 16 if lod.shape == "full" else 8
    for angle in (math.pi / 2, 1.5 * math.pi):
        pin = Frame(frame.origin, frame.around(angle), frame.axis)
        add_spun(m, [(top - 0.040, 0.058), (top + 0.006, 0.058), (top + 0.012, 0.052)], CRADLE, sides, pin, size)
        add_disc(m, pin, top + 0.012, 0.052, CRADLE, sides, size)
        add_round_decal(m, pin, top + 0.012, 0.033, SOCKET, size)


def add_block(m: Mesh, rings: list[list[Array]], mat: str, size: Size) -> None:
    """Skin between closed outlines of equal length (counter-clockwise round the way they are stacked), with a lid."""
    for low, high in zip(rings, rings[1:]):
        for i in range(len(low)):
            j = (i + 1) % len(low)
            pts = [to_metres(p, size) for p in (low[i], low[j], high[j], high[i])]
            m.face(pts, mat, planar_uv(pts), None, 5.0)
    lid = [to_metres(p, size) for p in rings[-1]]
    m.face(lid, mat, planar_uv(lid), None, 5.0)


def add_rounded(m: Mesh, wide: float, profile: Profile, chamfer: float, ease: float, mat: str, size: Size) -> None:
    """Both halves of the hub from its middle out: a wall, a narrow edge strip, the bevel, another strip and the front.

    The light bends evenly round the seven corners. Wall, bevel and front are each lit flat from edge to edge, so all the
    turning happens in the strips and the two edges read as crisp lines.
    """
    rings = [hub_outline(wide, i, z, chamfer * (1 - 0.3 * min(1.0, i / profile[-1][0])), ease) for i, z in profile]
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


def hub_outline(corner: float, inset: float, z: float, chamfer: float, ease: float = 0.0) -> list[Array]:
    """A polygon with its corners cut, a flat facing each roller. ease: half the width of a strip along each upright edge."""
    flat = corner * math.cos(math.pi / COUNT) - inset
    half = flat * math.tan(math.pi / COUNT) - chamfer
    out = []
    for i in range(COUNT):
        a = TAU * i / COUNT
        n, t = np.array([math.cos(a), math.sin(a), 0.0]), np.array([-math.sin(a), math.cos(a), 0.0])
        lean, sink = math.cos(math.pi / COUNT), math.sin(math.pi / COUNT)
        spots = [(-half - ease * lean, -ease * sink), (ease - half, 0.0), (half - ease, 0.0), (half + ease * lean, -ease * sink)] if ease else [(-half, 0.0), (half, 0.0)]
        out += [(flat + rise) * n + along * t + np.array([0.0, 0.0, z]) for along, rise in spots]
    return out


def add_hub(m: Mesh, size: Size, lod: RollerLod, turn: int, form: Form) -> None:
    inset, bevel = 0.060, 0.060         # leaves a narrow front face round the cap, so the bevel's inner edge shows
    z, wide = form.hub_half, HUB_CORNER * form.hub
    if lod.shape == "bare":
        rings = [hub_outline(wide, 0, 0, HUB_CHAMFER), hub_outline(wide, 0, z, HUB_CHAMFER)]
        add_block(m, rings, PAINT, size)
        add_block(m, [[p * np.array([1, 1, -1]) for p in ring[::-1]] for ring in rings], PAINT, size)
    else:
        slope = math.hypot(inset, bevel)
        edge, corner = 0.003, 0.015                                     # half the width of the strips on the bevel's edges and the seven corners
        across, up = edge * inset / slope, edge * bevel / slope
        profile = [(0.0, 0.0), (0.0, z - bevel - edge), (across, z - bevel + up), (inset - across, z - up), (inset + edge, z)]
        add_rounded(m, wide, profile, HUB_CHAMFER, corner, PAINT, size)
        for i in range(COUNT):
            add_foot(m, roller_frame(i, turn, form), size, form)
    add_cap(m, size, lod, form)
    add_back(m, size, lod, form)


def add_foot(m: Mesh, frame: Frame, size: Size, form: Form) -> None:
    """The arm from the hub's flat up into the cradle."""
    side = np.cross(frame.axis, frame.start)                           # outlines run counter-clockwise seen from outside
    flat = HUB_CORNER * form.hub * math.cos(math.pi / COUNT)

    def ring(r: float, wide: float, thick: float) -> list[Array]:
        w, t, c = wide, thick, 0.012
        return [r * frame.start + a * side + b * frame.axis
                for a, b in ((c - w, t), (-w, t - c), (-w, c - t), (c - w, -t), (w - c, -t), (w, c - t), (w, t - c), (w - c, t))]

    under = form.axis_radius - form.reach(0)                                     # the rubber's lowest point
    add_block(m, [ring(flat - 0.03, 0.116, 0.070), ring(under - 0.010, 0.116, 0.070), ring(under - 0.004, 0.109, 0.063)], PAINT, size)


def add_cap(m: Mesh, size: Size, lod: RollerLod, form: Form) -> None:
    """The big round cap on the outer face: a flat face with one bevel. The two seams, two bolts and eight slots are decals."""
    f, rim = form.cap_front, CAP_WALL * form.hub
    if lod.shape == "full":
        prof = [(0.0, f), (rim - 0.022, f), (rim - 0.0065, f - 0.0065), (rim, f - 0.022), (rim, form.hub_half - 0.01)]
    else:
        prof = [(0.0, f), (rim - 0.017, f), (rim, f - 0.017), (rim, form.hub_half - 0.01)]
    add_lathe(m, prof[::-1], PAINT, lod.turn, size)
    if lod.shape == "bare":
        return
    add_cap_seams(m, lod.turn, size, form)
    for k in (0, 1):
        a = math.radians(CAP_BOLT_ANGLE + 180 * k)
        out = np.array([math.cos(a), math.sin(a), 0.0])
        add_round_decal(m, Frame(0.278 * form.hub * out, np.array([0.0, 0.0, 1.0]), out), f, 0.064 * form.hub, CAP_BOLT, size)
    for k in range(8):
        add_slot(m, (k + 0.5) / 8, lod.turn, size, form)


def add_cap_seams(m: Mesh, sides: int, size: Size, form: Form) -> None:
    """Two painted panel seam decals in rings, one on the cap's face and one on its side just round the corner."""
    add_face_seam(m, CAP_SEAM * form.hub, form.cap_front, 4, sides, size)
    (v0, v1), shape = GROOVE
    tiles = 5
    rim, lift = CAP_WALL * form.hub, size.lift / size.radius
    wall, half = rim + lift / math.cos(math.pi / sides), TAU * rim * shape / tiles / 2
    for s in range(sides):
        a0, a1 = TAU * s / sides, TAU * (s + 1) / sides
        corners = [(half, a0, v0), (-half, a0, v1), (-half, a1, v1), (half, a1, v0)]
        pts = [to_metres(np.array([wall * math.cos(a), wall * math.sin(a), form.hub_half + SIDE_SEAM + z]), size) for z, a, _ in corners]
        m.face(pts, PAINT_GROOVE, [(-a / TAU * tiles, v) for _, a, v in corners], [(math.cos(a), math.sin(a), 0.0) for _, a, _ in corners])


def add_slot(m: Mesh, share: float, turn: int, size: Size, form: Form) -> None:
    """A slot decal on the cap's rim, folded at the edge between two facets this share of the way round."""
    mat, (u0, v0, u1, v1) = SLOT
    middle, reach_a, facet = share * TAU, SLOT_HALF / (CAP_WALL * form.hub), math.pi / turn
    flat = CAP_WALL * form.hub * math.cos(facet) + size.lift / size.radius
    tall = SLOT_HALF * (v1 - v0) / (u1 - u0)
    half_way = (u0 + u1) / 2
    for (a0, ua), (a1, ub) in (((-reach_a, u0), (0.0, half_way)), ((0.0, half_way), (reach_a, u1))):
        corners = [(a0, -tall, ua, v0), (a1, -tall, ub, v0), (a1, tall, ub, v1), (a0, tall, ua, v1)]
        spots = [(middle + a, flat / math.cos(facet - abs(a)), form.hub_half + SLOT_HEIGHT + z) for a, z, _, _ in corners]
        pts = [to_metres(np.array([r * math.cos(a), r * math.sin(a), z]), size) for a, r, z in spots]
        m.face(pts, mat, [(u, v) for _, _, u, v in corners], [(math.cos(a), math.sin(a), 0.0) for a, _, _ in spots])


CAP_BOLT_ANGLE = -64.0              # against the first roller


def add_back(m: Mesh, size: Size, lod: RollerLod, form: Form) -> None:
    """Suspension side: a bolted plate, then the axle at Keen's sizes to meet the arm."""
    face, k = -form.hub_half - 0.115, form.hub
    plate = [(0.215 * k, face - 0.050), (0.255 * k, face - 0.032), (0.262 * k, face), (0.400 * k, face), (0.414 * k, face + 0.014), (0.414 * k, -form.hub_half)]
    add_lathe(m, simplify(size.axle_profile() + plate, 0.0 if lod.shape == "full" else 0.01), MOUNT, min(32, lod.turn), size)
    if lod.shape != "bare":
        for i in range(10):
            add_back_nut(m, 0.330 * k, TAU * i / 10, face, 0.032, size)


def mecanum_mesh(size: Size, lod: RollerLod, turn: int) -> Mesh:
    m, form = Mesh(), FORMS[size.name]
    for i in range(COUNT):
        add_roller(m, i, size, lod, turn, form)
    add_hub(m, size, lod, turn, form)
    return m
