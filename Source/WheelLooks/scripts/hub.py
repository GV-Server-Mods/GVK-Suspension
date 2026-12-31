"""The monster wheel's locking hub: a straight barrel with a ring of flat bolts and a dial with two finger pockets, marked LOCK and UNLOCK.

Lengths in hub units, `Wheel.scale * RIM_GROW` metres each; heights stand on the spoke face. The outer face is +Z and the text's top is +Y.
"""
import math
from typing import TYPE_CHECKING

import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

from parts import DARK, PAINT, STEEL, TAU, UV_PER_M

if TYPE_CHECKING:
    from monster import Wheel

Point = tuple[float, float]
Box = tuple[float, float, float, float]         # a decal's place on its sheet: left, bottom, right, top

BOSS = [(1.08, -.04), (1.08, .24), (1.00, .32), (.87, .32)]        # the painted flange
BODY, WELL, WELL_FOOT = .87, .665, (.63, .98)        # one straight barrel from the flange to the face (owner, 2026-12-30), and the hole the dial sits in
BODY_BEVEL, BEVEL_MOST = 0.045, 0.027       # the bevel's height; the most in metres, or it shades like a bent face
DIAL, DIAL_TOP = 0.64, 1.045
FACE = 1.09                 # the barrel's end
SCREWS, SCREW_RING, SCREW = 6, 0.7675, 0.039
SCREW_LOW = 1.25            # the least a screw's top lies over the face, in decal gaps: the small 3x3's lay close enough to flicker
CLEAR = 2e-3                # metres: build.py joins edges nearer than this
POCKET_TOP, POCKET_CURVE = 0.465, 0.6016      # a pocket's outer edge is flatter than the dial, so its tips run out past the text
GRIP, GRIP_CURVE = 0.1963, 1.1264       # half the grip bar at its middle, and the radius its sides are drawn with
POCKET_ROUND, POCKET_DEEP, POCKET_DRAFT = 0.041, 0.145, 0.030
DIAL_CLEAN, POCKET_CLEAN = (0.33, 0.21), (0.68, 0.40)      # where the texture has no long scratch
TEXT_RING, CAP, GAP = 0.5504, 0.1041, 0.0222
STROKE = 0.0154             # the marks' line, as wide as the letters'
MARK = 0.128                # length of the dash and the arrow

GLYPH_TALL = 123            # pixels
GLYPHS: dict[str, Box] = {  # TextAtlasDark, laid out as TextAtlas
    "C": (0.3203, 0.8604, 0.3994, 0.9805), "K": (0.3857, 0.6943, 0.4600, 0.8164), "L": (0.5215, 0.6943, 0.5801, 0.8164),
    "N": (0.8164, 0.6943, 0.8926, 0.8164), "O": (0.0195, 0.5283, 0.0986, 0.6484), "U": (0.8984, 0.5283, 0.9746, 0.6504)}
SOLID: Box = (0.1720, 0.7100, 0.1796, 0.8000)       # inside the letter I: plain colour for the dash and the arrow
YELLOW, MARKS = "PaintedMetal_Yellow", "TextAtlasDark"      # the owner's pick: white marks on the vehicle's paint vanish on a pale one


def ring(points: list[Point], z: float) -> list[tuple[float, float, float]]:
    return [(x, y, z) for x, y in points]


def pocket(side: int, grow: float, pieces: int) -> list[Point]:
    """One finger pocket's outline: outside, an arc under the text; inside, the grip bar's side. grow: how far it is let out all round."""
    out, inside, high, low = POCKET_CURVE - POCKET_ROUND, GRIP_CURVE + POCKET_ROUND, POCKET_TOP - POCKET_CURVE, GRIP - GRIP_CURVE
    y = (out ** 2 - inside ** 2 + low ** 2 - high ** 2) / (2 * (low - high))
    centre = np.array((math.sqrt(out ** 2 - (y - high) ** 2), y))
    first, last = math.atan2(centre[1] - low, centre[0]) + math.pi - TAU, math.atan2(centre[1] - high, centre[0])
    bend = [centre + (POCKET_ROUND + grow) * np.array((math.cos(t), math.sin(t))) for t in np.linspace(first, last, max(1, pieces // 2) + 1)]
    outer = [np.array((0, high)) + (POCKET_CURVE + grow) * np.array((math.cos(t), math.sin(t))) for t in np.linspace(last, math.pi / 2, pieces + 1)[1:]]
    grip = first + math.pi
    inner = [np.array((0, low)) + (GRIP_CURVE - grow) * np.array((math.cos(t), math.sin(t))) for t in np.linspace(math.pi / 2, grip, pieces // 2 + 1)[:-1]]
    right = [*inner, *bend, *outer]
    left = [np.array((-x, y)) for x, y in right[-2:0:-1]]
    return [(float(x), float(side * y)) for x, y in [*right, *left]]


def triangles(rings: list[list[Point]]) -> list[list[int]]:
    """Splits the area between closed outlines, numbered straight through. As even as can be, or the game's rounding turns a sliver over."""
    flat = [Vector(p) for one in rings for p in one]
    starts = np.cumsum([0, *(len(one) for one in rings)])
    edges = [(i, i + 1 if i + 1 < end else start) for start, end in zip(starts, starts[1:]) for i in range(start, end)]
    points, _, faces, sources, *_ = delaunay_2d_cdt(flat, edges, [], 0, 1e-9)

    def inside(x: float, y: float) -> bool:
        ends = [(flat[a], flat[b]) for a, b in edges]
        return sum((a.y > y) != (b.y > y) and a.x + (b.x - a.x) * (y - a.y) / (b.y - a.y) > x for a, b in ends) % 2 == 1

    return [[sources[i][0] for i in face] for face in faces if inside(*(sum((points[i] for i in face), Vector((0, 0))) / 3))]


def add_hub(w: "Wheel", base: float, scale: float) -> None:
    """base: metres out to the spoke face."""
    from monster import Turned                  # monster imports this module

    def metres(outline: list[Point]) -> list[Point]:
        return [(r * scale, base + z * scale) for r, z in outline]

    fine, sides = w.lod.fine, w.lod.round_parts
    edge = min(BODY_BEVEL, BEVEL_MOST / scale)
    body = [(BODY, BOSS[-1][1]), (BODY, FACE - edge), (BODY - edge, FACE), (WELL + edge, FACE), (WELL, FACE - edge), WELL_FOOT]
    Turned(metres(BOSS), PAINT, sides).add(w)
    Turned(metres(body), STEEL, sides, bevelled=True).add(w)
    add_dial(w, base, scale, sides)
    if w.lod.cut:
        for i in range(SCREWS):
            angle = TAU * i / SCREWS
            place = SCREW_RING * scale * math.cos(angle), SCREW_RING * scale * math.sin(angle)
            low = SCREW_LOW * w.size.lift if SCREW * scale > 2 * w.size.lift else 0.0       # the two smallest hubs' are too small to show it
            w.add_nut(place, base + FACE * scale, 2.4 * i, SCREW * scale, low)        # each turned its own way, as if tightened by hand
    if w.lod.cut:
        add_marks(w, "LOCK", 1, base, scale)
        add_marks(w, "UNLOCK", -1, base, scale)
    else:
        add_far_marks(w, base + DIAL_TOP * scale, scale)


def add_far_hub(w: "Wheel", base: float, scale: float) -> None:
    """The lock as one short drum with a yellow end."""
    from monster import Turned                  # monster imports this module

    sides = w.lod.round_parts
    Turned([(BODY * scale, base), (BODY * scale, base + FACE * scale), (DIAL * scale, base + FACE * scale)], STEEL, sides).add(w)
    Turned([(DIAL * scale, base + FACE * scale), (0, base + FACE * scale)], YELLOW, sides).add(w)
    add_far_marks(w, base + FACE * scale, scale)


def add_far_marks(w: "Wheel", top: float, scale: float) -> None:
    """Each word on the dial is one plain stroke."""
    u0, v0, u1, v1 = SOLID
    for side in (1, -1):
        low, high = sorted((side * (TEXT_RING - CAP / 2), side * (TEXT_RING - CAP / 6)))
        points = [(x * scale, y * scale, top + w.size.lift) for x, y in ((-MARK, low), (MARK, low), (MARK, high), (-MARK, high))]
        w.metal(points, MARKS, (0, 0, 1), [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])


def add_dial(w: "Wheel", base: float, scale: float, sides: int) -> None:
    pieces = 8 if w.lod.fine else 6 if w.lod.cut else 4
    chamfer = w.metal_bevel / math.sqrt(2) / scale if w.lod.fine else 0.0
    deep = w.lod.cut                            # far away the pockets are only dark

    def put(points: list[Point], z: float) -> list[tuple[float, float, float]]:
        return [(x * scale, y * scale, base + z * scale) for x, y in points]

    def fill(rings: list[list[Point]], z: float, material: str, shift: Point) -> None:
        corners = put([p for one in rings for p in one], z)
        for face in triangles(rings):
            points = [corners[i] for i in face]
            w.metal(points, material, (0, 0, 1), [(x * UV_PER_M + shift[0], y * UV_PER_M + shift[1]) for x, y, _ in points])

    def round_ring(radius: float) -> list[Point]:
        return [(radius * math.cos(TAU * i / sides), radius * math.sin(TAU * i / sides)) for i in range(sides)]

    def strip(low: list[Point], z_low: float, high: list[Point], z_high: float, material: str, out: int, bevel: bool) -> None:
        turn = math.copysign(1.0, sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(low, [*low[1:], low[0]])))
        one, two = put(low, z_low), put(high, z_high)
        for i in range(len(low)):
            j = (i + 1) % len(low)
            away = out * turn * np.array((low[j][1] - low[i][1], low[i][0] - low[j][0]))
            w.metal([one[i], one[j], two[j], two[i]], material, (*(away / np.linalg.norm(away)), 1.0 if bevel else 0.05), bevel=bevel)

    edge = round_ring(DIAL)
    foot = round_ring(WELL_FOOT[0]) if (DIAL - WELL_FOOT[0]) * scale < CLEAR else edge       # on the 1x1 the two would be joined by scraps
    top = round_ring(DIAL - chamfer)
    strip(foot, WELL_FOOT[1], edge, DIAL_TOP - chamfer, YELLOW, 1, False)
    if chamfer:
        strip(edge, DIAL_TOP - chamfer, top, DIAL_TOP, YELLOW, 1, True)
    mouths = [pocket(side, chamfer, pieces) for side in (1, -1)]
    fill([top, *mouths], DIAL_TOP, YELLOW, DIAL_CLEAN)
    for side, mouth in zip((1, -1), mouths):
        if not deep:
            fill([mouth], DIAL_TOP, DARK, POCKET_CLEAN)
            continue
        throat, floor = pocket(side, 0.0, pieces), pocket(side, -POCKET_DRAFT, pieces)
        if chamfer:
            strip(throat, DIAL_TOP - chamfer, mouth, DIAL_TOP, YELLOW, -1, True)
        strip(floor, DIAL_TOP - POCKET_DEEP, throat, DIAL_TOP - chamfer, DARK, -1, False)
        fill([floor], DIAL_TOP - POCKET_DEEP, DARK, POCKET_CLEAN)


def add_marks(w: "Wheel", word: str, side: int, base: float, scale: float) -> None:
    """A dash, the word and an arrow along the dial's rim, all read from left to right; side -1: along its lower edge."""
    px = CAP / GLYPH_TALL
    widths = [(GLYPHS[c][2] - GLYPHS[c][0]) * 1024 * px for c in word]
    total = 2 * MARK + 2 * 2.2 * GAP + sum(widths) + GAP * (len(word) - 1)
    lift = base + DIAL_TOP * scale + w.size.lift

    def decal(x: float, points: list[Point], uvs: list[Point]) -> None:
        """points: flat round the middle of a piece that stands at x along the rim."""
        turn = side * (math.pi / 2 - x / TEXT_RING)
        up = np.array((math.cos(turn), math.sin(turn))) * side
        right = np.array((up[1], -up[0]))
        middle = np.array((math.cos(turn), math.sin(turn))) * TEXT_RING
        spots = [(middle + right * a + up * b) * scale for a, b in points]
        w.metal([(float(p[0]), float(p[1]), lift) for p in spots], MARKS, (0, 0, 1), uvs)

    def box(wide: float, tall: float) -> list[Point]:
        return [(-wide / 2, -tall / 2), (wide / 2, -tall / 2), (wide / 2, tall / 2), (-wide / 2, tall / 2)]

    def corners(b: Box) -> list[Point]:
        return [(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])]

    x = -total / 2
    decal(x + MARK / 2, box(MARK, STROKE), corners(SOLID))
    x += MARK + 2.2 * GAP
    for letter, wide in zip(word, widths):
        decal(x + wide / 2, box(wide, CAP), corners(GLYPHS[letter]))
        x += wide + GAP
    x += 1.2 * GAP
    head = 0.064
    decal(x + MARK / 2, [(-MARK / 2, -STROKE / 2), (MARK / 2 - head, -STROKE / 2), (MARK / 2 - head, STROKE / 2), (-MARK / 2, STROKE / 2)], corners(SOLID))
    decal(x + MARK / 2, [(MARK / 2 - head, -0.0358), (MARK / 2, 0.0), (MARK / 2 - head, 0.0358)], corners(SOLID)[:3])
