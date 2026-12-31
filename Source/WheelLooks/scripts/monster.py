"""Monster truck tyre: a round balloon tyre with straight worn bars, on a plain windowed wheel.

The shape is the owner's pick of 2026-12-29 after 14 concept rounds (Docs/design/monster-wheel.md). The tyre is drawn in tyre radii,
its rim in metres on the 7x7, which `Wheel.scale` carries to the other sizes. s = length along the tyre's skin from
its middle, + toward the outer face; the wheel's axle is Z and the suspension's arm is at -Z.
"""
import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace

import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from body import FootLine, Spot, add_fitted_body
from hub import add_far_hub, add_hub
from parts import BEVEL, DARK, DECALS, EDGE, HEX_HEAD, MOUNT, PAINT, RUBBER, STEEL, TAU, UV_PER_M, WALL, Mesh, Size, planar_uv

UV = tuple[float, float]
Outline = list[tuple[float, float]]             # (radius, distance out along the axle)

GAME_R = 9.02                                   # the 7x7's radius, which the rim's measures are for
RIM_IN = 0.876                                  # metres the lip and barrel moved in on the 7x7: the owner's "whole rim 10% smaller", twice
RIM = 0.395 * 1.2 - 0.02 - RIM_IN / GAME_R      # the bead's radius
RIM_GROW = 1.2                                  # the spokes, windows and hub: the owner's "20% bigger"
FACE_IN = 0.90                                  # the spoke face came in with the second 10%
FAR_FACE = 2.36 * FACE_IN                       # its edge far away
NUT_RING = 1.34                                 # the wheel bolts' circle, in the middle between the hub and the spoke openings
LUG = 0.036                                     # how high a bar stands
WALL_SLOPE = math.tan(math.radians(25.0))
ROLL_HELD = 0.8                                 # share of the tyre's roll under a bar that its walls are turned back by: they read even from straight above
FACE_WALL = math.radians(31.0)                  # lean of the shoulder's outer wall, off square to its face
FOOT_SLOPE = math.tan(math.radians(57.5))       # the bevel at a block's foot: halfway between its wall and the tyre
FOOT_LONG = math.hypot(1, FOOT_SLOPE)           # its width for each metre it climbs
FOOT_WIDTH = 0.95                               # share of the top bevel's
SINK = 0.030                                    # how far a plain wall ends under the tyre
WALL_END = 0.45                                 # share of its full height a bar's dark wall is down to where it stops on the shoulder, before it narrows to a point
NUT_TALL = 0.42                                 # a bolt's height, share of its radius; at 0.40 the game's rounding put the 7x7's decals into the metal
RIDGE_UP = 2 / 3                                # the mold line on the sidewall: how far up it runs from the lip to the shoulder's corner (owner, 2026-12-30)
RIDGE_WIDE, RIDGE_TALL = 0.065, 0.32            # metres across it on the 3x3, and its height as a share of that
RIDGE_LEAN = math.radians(32.0)                 # how far the light leans at the two edges of its top
BAR_BEND = 4.0                                  # how much a bar's lines crowd to where the tyre turns: the lines between two bars then turn about evenly
METAL_BEVEL = 0.017                             # metres across the bevel on metal edges
HARD_BEND = math.radians(50.0)                  # a metal corner that turns less is a bevel or a curve's joint already
SPOKE = 0.40                                    # the metal between two windows, metres on the 7x7
OPEN_IN = 1.62                                  # a spoke opening's long sides run round the axle: the inner one's radius, metres on the 7x7 before RIM_GROW
PLAIN_TIP, PLAIN_DIVE = 0.019, 0.026            # how deep a plain bar's tip and end go: the tyre's few flat sides lie up to 0.015 under its round there
SAME_FOOT = 0.1                                 # two lines' feet nearer than this share of the bevel are one
ON_MIDDLE = 5e-4                                # a foot this near the tyre's middle line stands on it
TAIL = 0.014                                    # a plain bar's last stretch, which slips under the skin so no lip shows
RUBBER_SEAM = 0.047                             # the row where dry and smooth rubber are the same picture
BLOTCHED_SEAM = 0.339                           # another such row: the 1x1's sidewall is a quarter of the picture, and below the first row that is all fine lines round the tyre
SIDE_LONG = 1.03                               # the sidewall's texture is this much longer than wide: no size then turns it back within a hair of the rim
SHEET = 0.030                                   # half the thickness of the rim's metal, metres on the 7x7
LIP_EDGE = 4.611 - RIM_IN                                # radius of the lip's edge, metres on the 7x7
BODY = 5.2                                      # half the 7x7's tyre body width, metres, which the lip's heights are for
ON_LINE = 1e-3                                  # a corner this near a texture line, 2 mm or so, lies on it: a thinner strip is lost in the export and leaves a crack
CROWN = 0.69                                    # radius of the ring in the middle of the tyre's rubber


@dataclass(frozen=True)
class Spec:
    """What one tyre size gets: the bigger the wheel, the more of the same few shapes."""
    wider: float            # tyre width, share of the stock tyre's
    bars: int               # on each side
    bar_width: float        # share of the first design's fifteen bars
    bar_height: float
    windows: int
    nuts: int
    nut: float              # metres
    sides: int              # corners round the rim close up
    big: bool               # rock ejectors in the grooves
    out: float = 0.0        # metres the whole wheel sits farther out, so it clears its arm
    open_out: float = 2.425 * FACE_IN   # the outer long side's radius: the opening reaches as far out as its corners did when it was straight
    bevel: float = 0.039    # metres across each bevel of a tread block, as on Keen's 3x3 and 5x5: it doesn't grow with the wheel, but shrinks on the two small ones
    seam: float = RUBBER_SEAM           # the texture's row at the shoulder's corner
    close: dict[str, int] = field(default_factory=dict)     # what a small wheel has fewer of close up, by MonsterLod's names


SMALL_BAR = 13 / 15 * 1.15                      # the 3x3 and smaller: the owner's "about 15% wider" of 2026-12-30
SPECS = {
    "1x1": Spec(1.00, 15, SMALL_BAR, 1.00, 8, 8, 0.025, 32, False, out=0.10, bevel=0.016, seam=BLOTCHED_SEAM,
                close=dict(side=4, bar=4, corner=2, arc=3, round_parts=24, axle=16, lip=2)),
    "2x2": Spec(1.50, 15, SMALL_BAR, 1.00, 8, 8, 0.050, 40, False, bevel=0.026),
    "3x3": Spec(1.50, 15, SMALL_BAR, 1.00, 8, 8, 0.075, 40, False),
    "5x5": Spec(1.25, 17, 1.00, 1.00, 8, 16, 0.100, 48, True),
    "7x7": Spec(1.00, 17, 1.00, 0.85, 10, 20, 0.110, 50, True, open_out=2.388 * FACE_IN),
}


@dataclass(frozen=True)
class MonsterLod:
    distance: int           # metres on the 3x3
    around: int             # strips round the tyre for each bar
    across: tuple[float, ...]       # the tyre body's points across a groove, share of the way from bar to bar
    side: int               # strips from the bars' ends to the rim
    bar: int                # pieces along a bar on the tread, then down the shoulder
    run: int
    turn: int               # strips of the tyre body from the shoulder's corner to the bars' ends
    cut: bool               # bevels on the tread blocks
    fine: bool              # bevels on metal edges
    folds: bool             # turn the texture back at its repeats, so none shows as a line
    corner: int             # pieces round a window's corner; 0: square
    arc: int                # pieces along its long sides
    share: float            # rim sides, share of the close-up wheel's
    round_parts: int        # sides of the hub
    axle: int               # and of the axle
    lip: int                # pieces round each bend of the lip
    ridge: bool             # the mold line on the sidewall
    clear: float            # how near a bar's foot the tyre body has no points of its own, in tyre radii
    windows: bool = True    # cut out; else dark patches
    hard: float = 62.0      # degrees: a sharper corner than this keeps two lights


LODS = [
    MonsterLod(0, 3, (0.5,), 5, 6, 2, 3, True, True, True, 3, 4, 1.0, 32, 24, 3, True, 0.045),
    MonsterLod(10, 2, (0.5,), 2, 3, 1, 2, True, False, True, 1, 2, 0.60, 12, 10, 1, True, 0.045),
    MonsterLod(45, 20, (), 1, 2, 1, 1, False, False, False, 0, 1, 0.34, 8, 8, 1, False, 0.0, hard=45),
    MonsterLod(110, 16, (), 1, 2, 1, 1, False, False, False, 0, 1, 0.34, 6, 6, 1, False, 0.0, windows=False, hard=45),
]


@dataclass(frozen=True)
class Stage:
    """Which parts a build stage shows."""
    rim: bool = True
    tyre: bool = True
    bars: bool = True


FINISHED = Stage()
STAGES = [Stage(rim=False, tyre=False), Stage(tyre=False), Stage(bars=False)]


def root(f: Callable[[float], float], low: float, high: float) -> float:
    """Where f crosses zero between low and high."""
    sign = f(low) > 0
    for _ in range(40):
        middle = (low + high) / 2
        low, high = (middle, high) if (f(middle) > 0) == sign else (low, middle)
    return (low + high) / 2


class Skin:
    """The tyre body's cross-section, the same on both sides: two superellipse quarters, tread and sidewall."""

    def __init__(self, half: float) -> None:
        q = np.linspace(0, math.pi / 2, 1500)
        top, bead = 1 - LUG, 0.74
        tread = np.stack([CROWN + (top - CROWN) * np.cos(q) ** (2 / 2.5), half * np.sin(q) ** (2 / 2.5)], 1)
        low = CROWN - (CROWN - RIM - 0.02) * np.sin(q) ** (2 / 2.1)
        side = np.stack([low, half * (bead + (1 - bead) * np.cos(q) ** (2 / 2.1))], 1)
        self.curve = np.vstack([tread, side[1:]])
        self.length = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(self.curve, axis=0).T))])
        self.shoulder = float(np.interp(0.80, np.linspace(0, 1, 1500), self.length[:1500]))
        self.widest = float(self.length[1499])
        self.end = float(self.length[-1])

    def at(self, s: float) -> tuple[float, float]:
        r, z = (float(np.interp(abs(s), self.length, self.curve[:, i])) for i in range(2))
        return r, math.copysign(z, s)

    def normal(self, s: float) -> tuple[float, float]:
        (r0, z0), (r1, z1) = self.at(s - 2e-3), self.at(s + 2e-3)
        long = math.hypot(r1 - r0, z1 - z0)
        return (z1 - z0) / long, -(r1 - r0) / long

    def place(self, s: float, angle: float) -> tuple[Vector, Vector]:
        """The point and the way the skin faces there."""
        (r, z), (nr, nz) = self.at(s), self.normal(s)
        cos, sin = math.cos(angle), math.sin(angle)
        return Vector((r * cos, r * sin, z)), Vector((nr * cos, nr * sin, nz))

    def on_sidewall(self, radius: float) -> float:
        return float(np.interp(-radius, -self.curve[1499:, 0], self.length[1499:]))

    def spaced(self, start: float, end: float, pieces: int, bend: float) -> np.ndarray:
        """Places along the skin, closer together where it curves; bend: how much the curve counts against the length."""
        fine = np.linspace(start, end, 1500)
        normals = [self.normal(x) for x in fine]
        turned = np.unwrap([math.atan2(z, r) for r, z in normals])
        turned = np.concatenate([[0], np.cumsum(np.abs(np.diff(turned)))])
        way = (fine - start) / (end - start) + bend * turned / turned[-1]
        return np.interp(np.linspace(0, way[-1], pieces + 1), way, fine)


class Tread:
    """The bars' path, width and height.

    A bar never turns sideways on the tyre, so it reads straight from above. Its top keeps one height to the shoulder's
    hard corner, then runs down a straight line and meets the sidewall at a tangent."""

    def __init__(self, skin: Skin, spec: Spec, half: float) -> None:
        self.skin, self.spec = skin, spec
        self.start, self.turn = 0.035, 0.84 * skin.shoulder
        self.height = LUG * spec.bar_height
        self._plan(half)
        self._shoulder()

    def _plan(self, half: float) -> None:
        lean = (0.29 * min(1.0, half / 0.62) + 0.04) * (self.turn - self.start) / (0.80 * self.skin.shoulder - self.start)
        self.places = np.arange(0.005, self.skin.widest + 0.02, 0.005)
        self.line = np.array([np.array(self.skin.at(s)) + self.height * np.array(self.skin.normal(s)) for s in self.places])
        self.angles = self.straight(root(lambda c: float(np.interp(self.turn, self.places, self.straight(c))) - lean, 0.01, 0.9))
        self.slants = np.array([self.skin.at(s)[0] for s in self.places]) * np.gradient(self.angles, self.places)
        self._roll()

    def straight(self, reach: float) -> np.ndarray:
        """The angle round the tyre at each place, for a path along the bars' tops that never turns sideways: its radius times the sine of its slant stays the same."""
        radius = self.line[:, 0]
        sine = np.minimum(reach / radius, 0.98)
        rate = sine / np.sqrt(1 - sine ** 2) / radius
        angles = np.concatenate([[0], np.cumsum((rate[1:] + rate[:-1]) / 2 * np.hypot(*np.diff(self.line, axis=0).T))])
        return angles - np.interp(self.start, self.places, angles)

    def _roll(self) -> None:
        spots = [self.skin.place(s, a) for s, a in zip(self.places, self.angles)]
        normals = np.array([n for _, n in spots])
        ways = np.gradient(np.array([p + n * self.height for p, n in spots]), axis=0)
        beside = np.cross(normals, ways)
        beside /= np.linalg.norm(beside, axis=1)[:, None]
        self.rolls = np.cumsum((np.gradient(normals, axis=0) * beside).sum(1))

    def roll(self, s: float, middle: float) -> float:
        """How far a block's walls turn back at s from the tyre's roll since the block's middle."""
        return ROLL_HELD * float(np.interp(s, self.places, self.rolls) - np.interp(middle, self.places, self.rolls))

    def _shoulder(self) -> None:
        def over(s: float, height: float) -> np.ndarray:
            return np.array(self.skin.at(s)) + height * np.array(self.skin.normal(s))

        def drop(s: float, start: np.ndarray, end: np.ndarray) -> float:
            """Height above the skin at s of the line from start to end."""
            across = np.array([start[1] - end[1], end[0] - start[0]])
            return float((start - self.skin.at(s)) @ across / (np.array(self.skin.normal(s)) @ across))

        rough = 0.88 * self.skin.shoulder
        flat = over(0.55 * self.turn, self.height), over(self.turn, 1.18 * self.height)
        corner = over(rough, max(drop(rough, *flat), 0))

        def beyond(s: float) -> float:
            return float((corner - np.array(self.skin.at(s))) @ np.array(self.skin.normal(s)))

        high = rough + 0.01
        while beyond(high) > 0:
            high += 0.002
        self.foot = root(beyond, rough + 0.01, high)
        self.run = corner, np.array(self.skin.at(self.foot))
        self.face_lean = float((self.run[1][1] - corner[1]) / (corner[0] - self.run[1][0]))      # the shoulder face's slope off upright
        self.fall = lambda s: drop(s, *self.run)
        self.corner = root(lambda s: self.fall(s) - self.height, rough, self.foot)

    def angle(self, s: float) -> float:
        return float(np.interp(s, self.places, self.angles))

    def slant(self, s: float) -> float:
        return math.atan(float(np.interp(s, self.places, self.slants)))

    def top_half(self, s: float) -> float:
        """Half a bar's top."""
        return self.half_width(s) - WALL_SLOPE * 0.16 * min(self.half_width(s), self.height)

    def tall(self, s: float) -> float:
        if s <= self.corner:
            return self.height
        return self.fall(s) if s < self.foot else 0.0

    def half_width(self, s: float) -> float:
        shoulder = self.skin.shoulder
        return (0.0375 + 0.005 * s / (shoulder + 0.36 * (self.skin.widest - shoulder))) * self.spec.bar_width


@dataclass
class Wheel:
    """One wheel being built: its measures, detail and the mesh its faces go to."""
    size: Size
    lod: MonsterLod
    turn: int               # -1: the tread leans the other way
    bars: bool = True
    mesh: Mesh = field(default_factory=Mesh)
    feet: list[FootLine] = field(default_factory=list)      # the bevelled blocks' foot lines, which the tyre body is fitted round
    middles: dict[int, list[float]] = field(default_factory=dict)      # by side: the angle every bar starts at

    def __post_init__(self) -> None:
        self.spec = SPECS[self.size.name]
        self.lod = replace(self.lod, **self.spec.close) if self.lod.fine else self.lod
        self.radius, self.half = self.size.radius, self.size.half_width / self.size.radius
        self.scale = self.radius / GAME_R
        self.metal_bevel = METAL_BEVEL * min(1.0, self.radius / 3.861)        # it keeps its real width down to the 3x3
        self.bevel = self.spec.bevel / self.radius
        self.chamfer = self.bevel / math.sqrt(2)            # how far a 45-degree one cuts into its edge
        self.skin = Skin(self.half - 0.044)
        self.tread = Tread(self.skin, self.spec, self.half)
        self.texture = Texture(self)
        self.ground = Ground(self)
        self.end = end_place(self)
        self.ridge = ridge_rows(self) if self.lod.ridge and self.bars else []
        self.rows = body_rows(self)
        self.mesh.ground = self.light
        self.mesh.hard = self.lod.hard

    @property
    def sides(self) -> int:
        """Corners round the rim, the same number between any two windows."""
        each = self.spec.sides / self.spec.windows * self.lod.share
        return self.spec.windows * max(2, round(each))

    def light(self, point: Vector) -> Vector:
        """The way the tyre body faces beside a point given in metres. A block's foot takes this light, so it runs into the groove softly."""
        spot = Vector((point.x, point.y * self.turn, point.z - self.size.middle)) / self.radius
        normal = self.skin.place(*self.ground.spot(spot))[1]
        return Vector((normal.x, normal.y * self.turn, normal.z))

    def surface(self, s: float, angle: float) -> tuple[Vector, Vector]:
        """The point and the light on the tyre body, its mold line included."""
        point, normal = self.skin.place(s, angle)
        row = next((row for row in self.ridge if abs(row.place - abs(s)) < 1e-6), None)
        if row is None or not row.height:
            return point, normal
        up = self.skin.place(math.copysign(row.place - 1e-3, s), angle)[0] - point
        return point + normal * row.height, (normal * math.cos(row.lean) + up.normalized() * math.sin(row.lean)).normalized()

    def rubber(self, points: list[Vector], material: str, uvs: list[UV], bevel: bool = False, toward: Vector | None = None) -> None:
        """A face of the tyre in tyre radii. It looks toward the given way, or else away from the middle of the rubber."""
        for piece in fold(points, uvs) if self.lod.folds else [(points, uvs)]:
            way = toward or self._outward(piece[0])
            spots = [(p.x * self.radius, p.y * self.radius * self.turn, p.z * self.radius) for p in piece[0]]
            self.metal(spots, material, (way.x, way.y * self.turn, way.z), piece[1], bevel)

    def shine(self, point: Vector, normal: Vector) -> None:
        """Sets the light at a point by hand."""
        self.mesh.lights.append((Vector((point.x * self.radius, point.y * self.radius * self.turn, point.z * self.radius + self.size.middle)),
                                 Vector((normal.x, normal.y * self.turn, normal.z))))

    def add_nut(self, place: tuple[float, float], base: float, spin: float, size: float, low: float = 0.0) -> None:
        """A bolt on the outer face, metres: a low flat-topped hex with a bolt head decal over all of its top (owner, 2026-12-30). low: its least height."""
        u, v, flat = HEX_HEAD
        turns = [TAU * i / 6 for i in range(6)]
        around = [(place[0] + size * math.cos(spin + t), place[1] + size * math.sin(spin + t)) for t in turns]
        top = base + max(NUT_TALL * size, low)
        if not self.lod.cut:                    # far away the decal alone, on one square
            side = [TAU * i / 4 for i in range(4)]
            self.metal([(place[0] + size * math.cos(t), place[1] + size * math.sin(t), base + self.size.lift) for t in side], DECALS, (0, 0, 1), [(u + flat * math.cos(t), v + flat * math.sin(t)) for t in side])
            return
        for i, (a, b) in enumerate(zip(around, around[1:] + around[:1])):
            out = spin + turns[i] + TAU / 12
            self.metal([(*a, base), (*b, base), (*b, top), (*a, top)], STEEL, (math.cos(out), math.sin(out), 0))
        self.metal([(*p, top) for p in around], STEEL, (0, 0, 1))
        corner = flat / math.cos(TAU / 12)
        self.metal([(*p, top + self.size.lift) for p in around], DECALS, (0, 0, 1), [(u + corner * math.cos(t), v + corner * math.sin(t)) for t in turns])

    def _outward(self, points: list[Vector]) -> Vector:
        middle = sum(points, Vector()) / len(points)
        out = middle - Vector((middle.x, middle.y, 0)).normalized() * CROWN
        out.z -= max(-0.28, min(0.28, out.z))
        return out

    def metal(self, points: list[tuple[float, float, float]], material: str, toward: tuple[float, float, float], uvs: list[UV] | None = None, bevel: bool = False) -> None:
        """A face in metres that must look toward the given way."""
        uvs = uvs or planar_uv(points)
        p = np.array(points)
        looks = np.cross(p - p[0], np.roll(p, -1, 0) - p[0]).sum(0)
        if looks @ np.array(toward) < 0:
            points, uvs = points[::-1], uvs[::-1]
        self.mesh.face([(x, y, z + self.size.middle) for x, y, z in points], material, uvs, limit=BEVEL if bevel else 38.0)


class Texture:
    """Where the rubber's texture lies on the skin.

    The round is a whole even number of repeats, about the same per metre on every size, so it closes where the texture turns back.
    The tread and the sidewall have the round's own scale both ways, or they would show it stretched (owner, 2026-12-30). The repeats
    crowd toward the rim, so the scale down the sidewall follows the radius."""

    def __init__(self, wheel: Wheel) -> None:
        self.per_radius = 0.43 * wheel.radius
        self.along = 0.38 * wheel.radius                    # along a bar's top
        self.repeats = 2 * round(wheel.radius)
        self.corner = wheel.tread.corner
        self.first = 1 - wheel.spec.seam
        self.top = self.repeats / TAU
        self.places = np.linspace(self.corner, wheel.skin.end, 400)
        rate = np.array([self.top / SIDE_LONG / wheel.skin.at(s)[0] for s in self.places])
        self.down = np.concatenate([[0], np.cumsum((rate[1:] + rate[:-1]) / 2 * np.diff(self.places))])

    def fold_angle(self, k: int) -> float:
        """Where whole repeat k lies, and with it a line along which the texture turns back."""
        return k * TAU / self.repeats

    def rings(self, end: float) -> list[float]:
        """The places down the sidewall, short of its end, where the texture turns back the other way."""
        lines = np.arange(self.first,np.interp(end, self.places, self.down) - ON_LINE)
        return [float(np.interp(line, self.down, self.places)) for line in lines]

    def uv(self, s: float, angle: float) -> UV:
        past = abs(s) - self.corner
        if past <= 0:
            return angle / TAU * self.repeats, self.first + past * self.top
        return angle / TAU * self.repeats, self.first - float(np.interp(abs(s), self.places, self.down))


class Ground:
    """Where things stand on the tyre body."""

    def __init__(self, wheel: Wheel) -> None:
        self.skin, self.texture = wheel.skin, wheel.texture

    def spot(self, point: Vector) -> Spot:
        """The place on the skin nearest a point."""
        at = np.array((math.hypot(point.x, point.y), abs(point.z)))
        if at[1] < self.skin.curve[1, 1]:                   # level at the middle
            return float(point.z), math.atan2(point.y, point.x)
        near = int(np.hypot(*(self.skin.curve - at).T).argmin())
        i = min(max(near, 1), len(self.skin.curve) - 2)
        way = self.skin.curve[i + 1] - self.skin.curve[i - 1]
        s = self.skin.length[i] + float((at - self.skin.curve[i]) @ way) / float(np.linalg.norm(way))
        return math.copysign(s, point.z), math.atan2(point.y, point.x)

    def above(self, point: Vector) -> float:
        """How far a point is above the skin."""
        on_skin, normal = self.skin.place(*self.spot(point))
        return (point - on_skin).dot(normal)

    def crossings(self, a: Spot, b: Spot) -> list[tuple[float, Spot]]:
        """Where a short line from a to b passes the line the two rubbers meet at, or one where the texture turns back: the share of the way and the spot."""
        long, turn = abs(b[0]) - abs(a[0]), math.remainder(b[1] - a[1], TAU)
        seam = (self.texture.corner - abs(a[0])) / long if abs(long) > 1e-9 else 0.0
        shares = [0.0, seam, 1.0] if 0.0 < seam < 1.0 else [0.0, 1.0]

        def at(t: float) -> Spot:
            return a[0] + (b[0] - a[0]) * t, a[1] + turn * t

        found = shares[1:-1]
        for t0, t1 in zip(shares, shares[1:]):
            u0, u1 = (self.texture.uv(*at(t))[0] for t in (t0, t1))
            found += [t0 + (t1 - t0) * (line - u0) / (u1 - u0) for line in range(math.ceil(min(u0, u1)), math.floor(max(u0, u1)) + 1) if abs(u1 - u0) > 1e-6]
        out = list[float]()
        for t in sorted(found):
            if t - (out[-1] if out else 0.0) > 0.06 and t < 0.94:
                out.append(t)
        return [(t, at(t)) for t in out]


Corner = tuple[Vector, float, float]


def fold(points: list[Vector], uvs: list[UV]) -> list[tuple[list[Vector], list[UV]]]:
    """Cut a face where it crosses a whole texture line and turn the texture back there."""
    pieces: list[list[Corner]] = [[(p, u, v) for p, (u, v) in zip(points, uvs)]]
    for axis in (1, 2):
        pieces = [bit for piece in pieces for bit in fold_axis(piece, axis)]
    return [([c[0] for c in piece], [(c[1], c[2]) for c in piece]) for piece in pieces]


def fold_axis(piece: list[Corner], axis: int) -> list[list[Corner]]:
    first = math.floor(min(c[axis] for c in piece) + ON_LINE)
    last = max(first + 1, math.ceil(max(c[axis] for c in piece) - ON_LINE))
    bits = [(line, clip(clip(piece, axis, line, 1), axis, line + 1, -1)) for line in range(first, last)]
    return [[turned_back(c, axis, line) for c in bit] for line, bit in bits if len(bit) >= 3]


def turned_back(corner: Corner, axis: int, line: int) -> Corner:
    at = corner[axis] - line
    at = at if line % 2 == 0 else 1 - at
    return (corner[0], at, corner[2]) if axis == 1 else (corner[0], corner[1], at)


def clip(piece: list[Corner], axis: int, line: float, keep: int) -> list[Corner]:
    """The part of a face on one side of a texture line; keep 1: above it."""
    out: list[Corner] = []
    for a, b in zip(piece[-1:] + piece[:-1], piece):
        before, after = (a[axis] - line) * keep, (b[axis] - line) * keep
        if (before < -ON_LINE and after > ON_LINE) or (before > ON_LINE and after < -ON_LINE):
            t = before / (before - after)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t))
        if after >= -ON_LINE:
            out.append(b)
    return out


# ---- tyre -----------------------------------------------------------------

def add_body(w: Wheel, bare: bool) -> None:
    """Dry rubber on the tread and smooth rubber on the sidewall, as on Keen's tyres; bare: no bars yet."""
    skin, tread, texture, half, around = w.skin, w.tread, w.texture, np.array(w.rows), w.lod.around * (1 if w.lod.around > 9 else w.spec.bars)
    line = [*(-half[::-1]), *half[1:]]
    for a, b in zip(line, line[1:]):
        material = WALL if abs(a + b) / 2 < tread.corner and not bare else RUBBER
        for i in range(around):
            t0, t1 = TAU * i / around, TAU * (i + 1) / around
            spots = [(a, t0), (a, t1), (b, t1), (b, t0)]
            w.rubber([w.surface(*q)[0] for q in spots], material, [texture.uv(*q) for q in spots])


@dataclass
class Row:
    """The points of a block's top on one line across it, still on the skin, with their heights."""
    points: list[Vector]
    normals: list[Vector]
    heights: list[float]
    skin_uvs: list[UV]
    top_uvs: list[UV] = field(default_factory=list)
    roll: float = 0.0                                                   # how far the walls turn back from the tyre's roll
    walls: dict[int, tuple[Vector, Vector]] = field(default_factory=dict)       # up and out of a wall that is set by hand, by its point

    def top(self, j: int) -> Vector:
        return self.points[j] + self.normals[j] * self.heights[j]

    @property
    def middle(self) -> Vector:
        count = len(self.points)
        return (self.points[(count - 1) // 2] + self.points[count // 2]) / 2


def meeting(one: Vector, two: Vector, up: Vector) -> Vector:
    """How far out the line shared by two leaning planes goes for each metre it drops."""
    line = one.cross(two)
    return line / -line.dot(up) + up


def upright(normal: Vector, out: Vector, way: Vector, roll: float) -> tuple[Vector, Vector]:
    """A wall's own up and out, turned back by the tyre's roll under the block."""
    beside = normal.cross(way).normalized()
    sign = math.copysign(1.0, out.dot(beside))
    return normal * math.cos(roll) - beside * math.sin(roll), out * math.cos(roll) + normal * (sign * math.sin(roll))


def blend(a: UV, b: UV, share: float) -> UV:
    return a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share


@dataclass
class Column:
    """One line down a block's wall, from its top edge to the tyre. The wall leans out at 25 degrees."""
    top: Vector
    normal: Vector
    out: Vector
    height: float           # above the tyre's true round
    beside: Vector = field(default_factory=Vector)      # at a block's corner: the way the other wall leans
    uv: UV = (0.0, 0.0)
    uv_down: UV = (0.0, 0.0)                            # the texture's way down the wall, and out along it
    uv_out: UV = (0.0, 0.0)
    splay: Vector | None = None                         # the way out of the foot bevel for each metre it drops; None: on along the wall's
    low: Vector | None = None                           # the foot itself, where it is another column's

    def point(self, down: float, out: float) -> Vector:
        return self.top + (self.out + self.beside) * out - self.normal * down

    def spot(self, down: float, out: float, along: float) -> tuple[Vector, UV]:
        return self.point(down, out), (self.uv[0] + self.uv_down[0] * along + self.uv_out[0] * out, self.uv[1] + self.uv_down[1] * along + self.uv_out[1] * out)

    def toward(self, other: "Column", share: float) -> "Column":
        """The column that lies a share of the way to another."""
        return Column(self.top.lerp(other.top, share), self.normal.lerp(other.normal, share), self.out.lerp(other.out, share), self.height + (other.height - self.height) * share,
                      self.beside.lerp(other.beside, share), blend(self.uv, other.uv, share), blend(self.uv_down, other.uv_down, share), blend(self.uv_out, other.uv_out, share),
                      self.foot_way().lerp(other.foot_way(), share))

    def foot_way(self) -> Vector:
        if self.splay is not None:
            return self.splay
        return (self.out + self.beside) * (FOOT_SLOPE / max(1.0, self.out.length))      # a wall that leans farther keeps its bevel's width

    def plain_end(self) -> tuple[Vector, UV]:
        """The end of a wall without a bevel, under the tyre."""
        down = self.height + SINK
        return self.spot(down, WALL_SLOPE * down, 1.1 * down)

    def foot(self, ground: Ground, bevel: float) -> list[tuple[Vector, UV]]:
        """The foot bevel's two edges."""
        if self.height == 0:                                    # where a bar has sunk into the tyre
            return [(self.top, self.uv), (self.top, self.uv)]
        tall = ground.above(self.top)
        climb = min(FOOT_WIDTH * bevel / FOOT_LONG, max(1e-4, 0.5 * tall))
        wall = tall - climb
        way = self.foot_way() - self.normal
        for _ in range(12):
            wall = max(1e-4, wall + ground.above(self.point(wall, WALL_SLOPE * wall) + way * climb))
        upper = self.spot(wall, WALL_SLOPE * wall, 1.1 * wall)
        s, angle = ground.spot(upper[0] + way * climb)
        uv = self.spot(wall + climb, WALL_SLOPE * wall + FOOT_SLOPE * climb, 1.1 * wall + FOOT_LONG * climb)[1]
        return [upper, (self.low or ground.skin.place(s if abs(s) > ON_MIDDLE else 0.0, angle)[0], uv)]


@dataclass
class Block:
    """One tread block in Keen's style: every edge, the foot included, has a narrow bevel of worn rubber, up to the detail level that drops them."""
    wheel: Wheel
    rows: list[Row]
    ends: tuple[bool, bool]
    bend: int = 99          # from this row on the texture is the sidewall's own
    corner: int = -1        # the piece that is the shoulder corner's bevel
    cut: float | None = None        # the first end is cut along the tyre's middle line, and its wall leans by this slope
    tail: int = 99          # from this row on the dark wall has stopped, and its place and the bevels are one strip of the sidewall's rubber
    plain: bool = False     # no bevels: the walls run on into the tyre

    def __post_init__(self) -> None:
        self.last = len(self.rows[0].points) - 1
        self.bevel, self.chamfer = (self.wheel.bevel, self.wheel.chamfer) if self.wheel.lod.cut and not self.plain else (0.0, 0.0)
        self.sides = [[self._side(i, j) for j in (0, self.last)] for i in range(len(self.rows))]
        if self.bevel and self.tail < len(self.rows):
            self._share_foot()

    def _share_foot(self) -> None:
        """On the 1x1 the dark wall stops right past the shoulder corner. The feet of those two lines all but meet, and the scrap between them lay inside out."""
        for before, column in zip(self.sides[self.tail - 1], self.sides[self.tail]):
            one, two = (side.foot(self.wheel.ground, self.bevel)[1][0] for side in (before, column))
            if (one - two).length < SAME_FOOT * self.bevel:
                column.low = one

    def _ways(self, i: int, j: int) -> list[Vector]:
        """The edge's way before and after a row."""
        pairs = [(a, b) for a, b in ((i - 1, i), (i, i + 1)) if a >= 0 and b < len(self.rows)]
        return [self.rows[b].points[j] - self.rows[a].points[j] for a, b in pairs]

    def _side(self, i: int, j: int) -> Column:
        row = self.rows[i]
        if j in row.walls:
            return Column(row.top(j), *row.walls[j], row.heights[j])
        normal, outs = row.normals[j], list[Vector]()
        ways = self._ways(i, j)
        for way in ways:
            out = normal.cross(way - normal * way.dot(normal)).normalized()
            outs.append(-out if out.dot(row.points[j] - row.middle) < 0 else out)
        out = (outs[0] + outs[-1]) / (1 + outs[0].dot(outs[-1]))
        return Column(row.top(j), *upright(normal, out, ways[0], row.roll), row.heights[j])

    def uv(self, i: int, j: int, piece: int) -> UV:
        return self.rows[i].top_uvs[j] if piece < self.bend else self.rows[i].skin_uvs[j]

    def side(self, i: int, side: int, piece: int) -> Column:
        """The side wall at one row, with the texture of the piece it is for."""
        column, down = self.sides[i][side], (1 if side else -1) * self.wheel.texture.per_radius
        on_top = piece < self.bend
        return replace(column, uv=self.uv(i, side * self.last, piece), uv_down=(0.0, down) if on_top else (down, 0.0), uv_out=column.uv_out if on_top else (0.0, 0.0))

    def add(self) -> None:
        if self.bevel:
            self.wheel.feet.append([])
        if self.cut is not None:
            self._cut_end()
        elif self.ends[0]:
            self._end(0, 1)
        if self.ends[1]:
            self._end(len(self.rows) - 1, -1)
        for i in range(len(self.rows) - 1):
            if i < self.tail:
                self._piece(i)
            else:
                self._tail_piece(i)
        if self.tail < len(self.rows):
            self._close()
            self._light_tail()

    def _piece(self, i: int) -> None:
        a, b = self.rows[i], self.rows[i + 1]
        for j in range(self.last):
            edge = self.bevel and (j in (0, self.last - 1) or i == self.corner)
            self._face([(a.top(j), self.uv(i, j, i)), (a.top(j + 1), self.uv(i, j + 1, i)), (b.top(j + 1), self.uv(i + 1, j + 1, i)), (b.top(j), self.uv(i + 1, j, i))], EDGE if edge else RUBBER)
        for side in (0, 1):
            self._wall(self.side(i, side, i), self.side(i + 1, side, i), turns=i == self.corner)

    def _face(self, corners: list[tuple[Vector, UV]], material: str, bevel: bool = False, toward: Vector | None = None) -> None:
        self.wheel.rubber([p for p, _ in corners], material, [uv for _, uv in corners], bevel, toward)

    def _wall(self, a: Column, b: Column, material: str = WALL, turns: bool = False) -> None:
        """The wall between two columns.
        turns: the strip where the wall rounds the shoulder corner, so the flat walls beside it keep their own light."""
        first, second = (a.top, a.uv), (b.top, b.uv)
        out, along = a.out + a.beside + b.out + b.beside, (b.top - a.top).normalized()
        out -= along * out.dot(along)
        if not self.bevel:
            self._face([first, second, b.plain_end(), a.plain_end()], material, toward=out)
            return
        ground = self.wheel.ground
        one, two = a.foot(ground, self.bevel), b.foot(ground, self.bevel)
        self._face([first, one[0], two[0]], material, turns, out)
        self._foot(one, two, EDGE, a.normal + b.normal)
        self._face([first, second, two[0]], material, turns, out)

    def _foot(self, one: list[tuple[Vector, UV]], two: list[tuple[Vector, UV]], material: str, toward: Vector) -> None:
        """One piece of a foot bevel, its lower edge cut where the tyre's rubber or its texture changes. The tyre body shares its points."""
        ground = self.wheel.ground
        a, b = ground.spot(one[1][0]), ground.spot(two[1][0])
        cuts = ground.crossings(a, b)
        lower = [one[1], *((ground.skin.place(*spot)[0], blend(one[1][1], two[1][1], t)) for t, spot in cuts), two[1]]
        spots = [a, *(spot for _, spot in cuts), b]
        middle = len(lower) // 2
        for i, (p, q) in enumerate(zip(lower, lower[1:])):
            self.wheel.feet[-1].append(((p[0], spots[i]), (q[0], spots[i + 1])))
            self._face([one[0] if i < middle else two[0], p, q], material, True, toward)
        self._face([one[0], two[0], lower[middle]], material, True, toward)

    def _strip(self, i: int, side: int) -> list[tuple[Vector, UV]]:
        """A bar's edge, the inner line of its bevel, and the line that keeps the strip as wide as the bevel is elsewhere."""
        row = self.rows[i]
        edge, inner, beyond = (0, 1, 2) if side == 0 else (self.last, self.last - 1, self.last - 2)
        a, b, c = row.top(edge), row.top(inner), row.top(beyond)
        share = min(0.9, max(0.0, self.bevel - (b - a).length) / (c - b).length)
        return [(a, row.skin_uvs[edge]), (b, row.skin_uvs[inner]), (b.lerp(c, share), blend(row.skin_uvs[inner], row.skin_uvs[beyond], share))]

    def _across(self, i: int) -> list[tuple[Vector, UV]]:
        """A row's top between its two strips."""
        row = self.rows[i]
        return [self._strip(i, 0)[2], *((row.top(j), row.skin_uvs[j]) for j in range(2, self.last - 1)), self._strip(i, 1)[2]]

    def _tail_piece(self, i: int) -> None:
        """A piece past the dark wall's end. Its faces lie where the bevels and the wall would, so the bar keeps its shape. Only the lines
        between them and their light differ: the strip keeps one width instead of narrowing to a point with the wall (owner, 2026-12-30)."""
        for side in (0, 1):
            one, two = self._strip(i, side), self._strip(i + 1, side)
            for k in (0, 1):
                self._face([one[k], one[k + 1], two[k + 1], two[k]], RUBBER, True)
            self._tail_wall(i, side)
        one, two = self._across(i), self._across(i + 1)
        for k in range(len(one) - 1):
            self._face([one[k], one[k + 1], two[k + 1], two[k]], RUBBER)

    def _tail_wall(self, i: int, side: int) -> None:
        a, b = self.sides[i][side], self.sides[i + 1][side]
        one, two = self._wall_line(i, side), self._wall_line(i + 1, side)
        self._face([one[0], two[0], two[1], one[1]], RUBBER, True, a.out + b.out)
        self._foot(one[1:], two[1:], RUBBER, a.normal + b.normal)

    def _wall_line(self, i: int, side: int) -> list[tuple[Vector, UV]]:
        """The line down a wall past its dark part. Its texture is the tyre's own at the foot, so no line shows there."""
        ground, texture, column = self.wheel.ground, self.wheel.texture, self.sides[i][side]
        (upper, _), (foot, _) = column.foot(ground, self.bevel)
        top_uv, low_uv = self.rows[i].skin_uvs[side * self.last], texture.uv(*ground.spot(foot))
        low_uv = low_uv[0] + round((top_uv[0] - low_uv[0]) / texture.repeats) * texture.repeats, low_uv[1]
        wall, bevel = (upper - column.top).length, (foot - upper).length
        return [(column.top, top_uv), (upper, blend(top_uv, low_uv, wall / max(1e-9, wall + bevel))), (foot, low_uv)]

    def _close(self) -> None:
        """The foot line's way across a bar's end, over the bar's own points, so the tyre and the bar are one surface there."""
        i = len(self.rows) - 1
        left, right = ([p for p, _ in self._strip(i, side)] for side in (0, 1))
        across = [*left, *(p for p, _ in self._across(i)[1:-1]), *reversed(right)]
        spots = [(p, self.wheel.ground.spot(p)) for p in across]
        self.wheel.feet[-1] += [(a, b) for a, b in zip(spots, spots[1:]) if (a[0] - b[0]).length > 1e-6]

    def _light_tail(self) -> None:
        """The strip's light runs from the dark wall's over into the sidewall's as the bar sinks into the tyre.
        It turns only from the second row on, where the wall is low, or a wide face would look bent. The last row is the tyre body's own."""
        middles = [row.middle for row in self.rows[self.tail + 1:]]
        way = np.cumsum([0.0, *((b - a).length for a, b in zip(middles, middles[1:]))])
        for i, gone in zip(range(self.tail + 1, len(self.rows) - 1), way / way[-1]):
            for side in (0, 1):
                self._light_strip(i, side, float(gone))

    def _light_strip(self, i: int, side: int, gone: float) -> None:
        """gone: how far the light has turned into the sidewall's."""
        ground, column, strip = self.wheel.ground, self.sides[i][side], [p for p, _ in self._strip(i, side)]
        upper = column.foot(ground, self.bevel)[0][0]
        skin = column.normal.normalized()
        along = (strip[0] - self.rows[i - 1].top(side * self.last)).normalized()
        wall = along.cross(column.out * WALL_SLOPE - column.normal).normalized()
        wall = wall if wall.dot(column.out) > 0 else -wall
        top = (strip[2] - strip[0]).cross(along).normalized()
        top = top if top.dot(skin) > 0 else -top
        edge = wall.lerp((skin + top).normalized(), gone).normalized()
        self.wheel.shine(strip[0], edge)
        self.wheel.shine(upper, wall.lerp(skin, gone).normalized())
        across = (strip[1] - strip[0]).length / max(1e-9, (strip[2] - strip[0]).length)
        if across < 0.97:
            self.wheel.shine(strip[1], edge.lerp(top, across).normalized())

    def _end(self, i: int, inward: int) -> None:
        """The wall across a block's end, with its bevels and the two corners."""
        row, scale, way = self.rows[i], self.wheel.texture.per_radius, -inward
        middle = (len(row.points)) // 2
        normal = row.normals[middle]
        out = row.top(middle) - self.rows[i + inward].top(middle)
        out = (out - normal * out.dot(normal)).normalized()
        inner = range(1, self.last) if self.bevel else range(self.last + 1)
        walls: dict[int, Column] = {}
        for j in inner:
            sign = -1 if j == inner[0] else 1 if j == inner[-1] else 0
            u, v = self.uv(i, j, 0)
            walls[j] = Column(row.top(j) + (out - row.normals[j]) * self.chamfer, row.normals[j], out, row.heights[j] - self.chamfer,
                              uv=(u + way * self.chamfer * scale, v), uv_down=(way * scale, 0.0), uv_out=(0.0, sign * scale))
            if sign:
                corner = self.sides[i][sign > 0]
                walls[j].beside, corner.beside, corner.uv_out = corner.out, out, (way * scale, 0.0)
                if not self.bevel:                                          # both walls meet in one line down the corner
                    walls[j].normal = corner.normal
        for j in inner[:-1]:
            if self.bevel:
                self._face([(row.top(j), self.uv(i, j, 0)), (row.top(j + 1), self.uv(i, j + 1, 0)), (walls[j + 1].top, walls[j + 1].uv), (walls[j].top, walls[j].uv)], EDGE)
            self._wall(walls[j], walls[j + 1])
        if not self.bevel:
            return
        for side, (j, near) in enumerate(((0, 1), (self.last, self.last - 1))):
            self._face([(row.top(j), self.uv(i, j, 0)), (row.top(near), self.uv(i, near, 0)), (walls[near].top, walls[near].uv)], EDGE)
            self._wall(self.side(i, side, 0), walls[near], EDGE)

    def _cut_end(self) -> None:
        """The end along the tyre's middle line (owner, 2026-12-30). One corner is sharp and one blunt, and both have a bevel as wide as the others'."""
        row, scale, chamfer = self.rows[0], self.wheel.texture.per_radius, self.chamfer
        inner = range(1, self.last) if self.bevel else range(self.last + 1)
        middle, run = row.middle, self.uv(0, self.last // 2, 0)
        tops, walls = dict[int, tuple[Vector, UV]](), dict[int, Column]()
        for j in inner:
            normal = row.normals[j]
            around = Vector((-normal.y, normal.x, 0)).normalized()
            inward = Vector((0, 0, -math.copysign(1.0, row.points[j].z)))
            out = (inward - normal * inward.dot(normal)).normalized()
            sign = -1 if j == inner[0] else 1 if j == inner[-1] else 0
            shift = sign * corner_cut(self.wheel, sign)[1] if sign and self.bevel else 0.0
            v = run[1] + (row.points[j] - middle).dot(around) * scale
            tops[j] = row.top(j), (run[0], v)
            column = Column(row.top(j) + (out - normal) * chamfer + around * shift, normal, out * (self.cut / WALL_SLOPE), row.heights[j] - chamfer,
                            uv=(run[0] - self.bevel * scale, v + shift * scale), uv_down=(-scale, 0.0), splay=out * FOOT_SLOPE)
            walls[j] = column
            if sign:
                self._join_cut_corner(column, around, out, sign > 0)
        for j in inner[:-1]:
            if self.bevel:
                self._face([tops[j], tops[j + 1], (walls[j + 1].top, walls[j + 1].uv), (walls[j].top, walls[j].uv)], EDGE)
            self._wall(walls[j], walls[j + 1], WALL if self.bevel else EDGE)        # far away this end stands for all the worn rubber
        if not self.bevel:
            return
        for side, near in enumerate((1, self.last - 1)):
            u, v = walls[near].uv
            corner = replace(self.sides[0][side], uv=(u, v + (1 if side else -1) * self.bevel * scale), uv_down=(-scale, 0.0))
            self._face([(corner.top, corner.uv), tops[near], (walls[near].top, walls[near].uv)], EDGE)
            self._wall(corner, walls[near], EDGE)

    def _join_cut_corner(self, end: Column, around: Vector, out: Vector, right: bool) -> None:
        """Runs the side wall's last line and the end wall's down the same slant, so the bevel between them keeps its width."""
        corner, edge = self.sides[0][right], self.last if right else 0
        along, normal = self.rows[1].top(edge) - self.rows[0].top(edge), end.normal
        walls = along.cross(corner.out * WALL_SLOPE - corner.normal), around.cross(out * self.cut - normal)
        feet = along.cross(corner.out * FOOT_SLOPE - corner.normal), around.cross(out * FOOT_SLOPE - normal)
        if not self.bevel:                                                  # both walls meet in one line down the corner
            end.normal = corner.normal
        for one in (corner, end):
            one.beside = meeting(*walls, one.normal) / WALL_SLOPE - one.out
            one.splay = meeting(*feet, one.normal)


def end_place(w: Wheel) -> float:
    """Where a bar's top ends at the tyre's middle, so that the foot of the wall below it stands on the middle line."""
    def foot(s: float) -> float:
        point, normal = w.skin.place(s, 0.0)
        out = Vector((normal.z, 0, -normal.x))
        column = Column(point + normal * (w.tread.height - w.chamfer) + out * w.chamfer, normal, out * (w.tread.face_lean / WALL_SLOPE), w.tread.height - w.chamfer, splay=out * FOOT_SLOPE)
        low = column.foot(w.ground, w.bevel)[1][0]
        return w.ground.spot(low)[0]
    return root(foot, 1e-3, 0.08) if w.lod.cut else w.tread.height * w.tread.face_lean


def corner_cut(w: Wheel, sign: int) -> tuple[float, float]:
    """The bevel down a corner of the cut end: how much farther out than the top's end it starts on the bar's side, and how far it
    reaches past the top's corner on the end wall. sign: which side of the bar."""
    slant = w.tread.slant(w.end)
    half = (math.pi / 2 + sign * slant) / 2             # the corner's angle, halved: a sharp one needs a longer cut to get the same width
    cut = w.bevel / (2 * math.sin(half))
    return cut * math.cos(slant) - w.chamfer, w.chamfer / math.tan(half) - cut


def bar_places(w: Wheel) -> np.ndarray:
    """Where the lines across every bar lie along the skin."""
    tread, cut = w.tread, 0.47 * w.bevel if w.lod.cut else 0.0
    top = w.skin.spaced(w.end, tread.corner - cut, w.lod.bar, BAR_BEND)
    return np.concatenate([top, np.linspace(tread.corner + cut, tread.foot, w.lod.run + 1)[0 if cut else 1:]])


@dataclass
class RidgeRow:
    """One line round the tyre along the mold line: its place along the skin, its height over it and how far its light leans toward the tread."""
    place: float
    height: float
    lean: float


def ridge_rows(w: Wheel) -> list[RidgeRow]:
    """The mold line (owner, 2026-12-30): a flat-topped ridge that soft light makes round. It grows slower than the wheel, to stay a thin line."""
    lip = w.skin.on_sidewall((LIP_EDGE + SHEET) / GAME_R)
    middle = lip + (w.tread.corner - lip) * RIDGE_UP
    wide = RIDGE_WIDE * math.sqrt(w.radius / 3.85) / w.radius
    return [RidgeRow(middle + share * wide, height * wide, lean) for share, height, lean in
            ((-1 / 2, 0.0, 0.0), (-1 / 6, RIDGE_TALL, RIDGE_LEAN), (1 / 6, RIDGE_TALL, -RIDGE_LEAN), (1 / 2, 0.0, 0.0))]


def through(rows: np.ndarray, rings: list[float], fixed: int) -> list[float]:
    """The rows with the nearest one moved onto each ring, where the texture turns back, or a ring more once none is left to move.
    The first few and the last one stay. A triangle across a ring would be cut into scraps."""
    free = [float(s) for s in rows[fixed:-1]]
    for ring in rings:
        if free:
            free.remove(min(free, key=lambda s: abs(s - ring)))
    return [*rows[:fixed], *sorted([*free, *rings]), rows[-1]]


def body_rows(w: Wheel) -> list[float]:
    """The rings of the tyre body from its middle to one edge. They lie where the bars' lines do, so the triangles between two bars are even."""
    lines, corner = bar_places(w), w.lod.bar + 1
    below = np.linspace(w.tread.corner, w.tread.foot, w.lod.turn + 1)[1:-1]
    end = w.skin.on_sidewall(LIP_EDGE / GAME_R) if w.lod.windows else w.skin.end       # close up it stops under the lip's edge, or it would show through the step
    sidewall = w.skin.spaced(w.tread.foot, end, w.lod.side, 8.0)
    if w.ridge:                                         # its first line stands in the first row's place
        ridge = [row.place for row in w.ridge]
        sidewall = np.concatenate([[w.tread.foot], ridge, w.skin.spaced(ridge[-1], end, w.lod.side - 1, 8.0)[1:]])
    if w.lod.folds:
        sidewall = through(sidewall, w.texture.rings(end), 1 + len(w.ridge))
    return [float(s) for s in (0.0, *lines[1:corner - 1], w.tread.corner, *below, *sidewall)]


def bar_row(w: Wheel, s: float, side: int, middle: float, first: bool) -> Row:
    """One line across a bar, along the tyre's edge. The first one's ends run to the bevels down the bar's two corners."""
    tread, low = w.tread, 6e-4
    height = max(low, tread.tall(s))
    chamfer = min(w.chamfer, 0.45 * height)
    edge = tread.top_half(s)
    half = edge + WALL_SLOPE * chamfer
    offsets = [-half, -half + chamfer, half - chamfer, half] if w.lod.cut else [-edge, edge]
    row = Row([], [], [], [], roll=side * tread.roll(s, (tread.start + tread.corner) / 2))
    for j, x in enumerate(offsets):
        bevel = w.lod.cut and j in (0, len(offsets) - 1)
        at = s + corner_cut(w, 1 if j else -1)[0] if first and bevel else s
        angle = middle + tread.angle(at) + x / (math.cos(tread.slant(at)) * w.skin.at(at)[0])
        tall = max(low, tread.tall(at))
        if bevel:
            tall = max(low * 0.6, tall - chamfer)
        point, normal = w.skin.place(side * at, angle)
        row.points.append(point)
        row.normals.append(normal)
        row.heights.append(tall)
        row.skin_uvs.append(w.texture.uv(side * at, angle))
    return row


@dataclass
class ShoulderWall:
    """A side wall below the shoulder corner: the flat plane it lies in, and the up and out of its line on the corner itself."""
    start: Vector
    plane: Vector
    up: Vector
    out: Vector

    def angle(self, radius: float, z: float) -> float:
        """Where the wall cuts a circle round the axle."""
        reach = math.hypot(self.plane.x, self.plane.y) * radius
        turn = math.acos(max(-1.0, min(1.0, (self.start.dot(self.plane) - self.plane.z * z) / reach)))
        middle, beside = math.atan2(self.plane.y, self.plane.x), math.atan2(self.start.y, self.start.x)
        return beside + min((math.remainder(a - beside, TAU) for a in (middle + turn, middle - turn)), key=abs)

    def spot(self, radius: float, z: float) -> Vector:
        angle = self.angle(radius, z)
        return Vector((radius * math.cos(angle), radius * math.sin(angle), z))

    def line(self, normal: Vector) -> tuple[Vector, Vector]:
        """Up and out of the wall's steepest line over the skin, so its foot bevel stands square to its foot."""
        down = self.plane.cross(self.plane.cross(normal))
        return normal, (down / abs(down.dot(normal)) + normal) / WALL_SLOPE


@dataclass
class ShoulderLine:
    """A line across the shoulder: its height over the skin, its bevel, and the circle round the axle that its two edges lie on."""
    tall: float
    chamfer: float
    radius: float
    z: float


def shoulder_line(w: Wheel, s: float, side: int) -> ShoulderLine:
    under = s > w.tread.foot + 1e-6
    tall = (-2.5e-3 if w.lod.cut else -PLAIN_DIVE) if under else 0.0 if w.lod.cut and s > w.tread.foot - 1e-6 else max(6e-4, w.tread.tall(s))
    chamfer = min(w.chamfer, 0.45 * tall) if w.lod.cut and not under else 0.0
    (r, z), (nr, nz) = w.skin.at(s), w.skin.normal(s)
    return ShoulderLine(tall, chamfer, r + nr * (tall - chamfer), (z + nz * (tall - chamfer)) * side)


def shoulder_walls(w: Wheel, rows: list[Row], places: list[float], side: int) -> dict[int, ShoulderWall]:
    """One wall runs on from the bar as the same flat plane, so the outline has no inward corner. The other turns in until its edge is parallel to the first one's, bevels included."""
    corner, before, last = rows[-1], rows[-2], len(rows[-1].points) - 1
    outward = Vector((corner.middle.x, corner.middle.y, 0)).normalized()
    around = Vector((-outward.y, outward.x, 0))
    (r0, z0), (r1, z1) = w.tread.run
    face = around.cross(outward * (r1 - r0) + Vector((0, 0, (z1 - z0) * side))).normalized()
    face = face if face.dot(outward) > 0 else -face
    walls = dict[int, ShoulderWall]()
    for j in (0, last):
        start, normal = corner.top(j), corner.normals[j]
        way = start - before.top(j)
        way = (way - normal * way.dot(normal)).normalized()
        out = normal.cross(way)
        out = out if out.dot(corner.points[j] - corner.middle) > 0 else -out
        up, out = upright(normal, out, way, corner.roll)
        walls[j] = ShoulderWall(start, way.cross(out * WALL_SLOPE - up).normalized(), up, out)
    slanted = (rows[-1].middle - rows[0].middle).dot(around)
    inner = min(walls, key=lambda j: walls[j].start.dot(around) * slanted)
    outer = walls[last - inner]
    ends = [walls[inner].start, *(walls[inner].spot(line.radius, line.z) for line in (shoulder_line(w, s, side) for s in places) if line.tall > 0)]
    edge = (ends[-1] - ends[1 if len(ends) > 2 else 0]).normalized()
    out = face.cross(edge).normalized()
    out = out if out.dot(outer.out) > 0 else -out
    plane = edge.cross(out * math.sin(FACE_WALL) - face * math.cos(FACE_WALL)).normalized()
    mitre = outer.plane.cross(plane)
    outer.plane, outer.out = plane, (mitre / -mitre.dot(outer.up) + outer.up) / WALL_SLOPE
    return walls


def add_shoulder(w: Wheel, rows: list[Row], places: list[float], side: int, middle: float) -> None:
    """The bar's rows past its corner, down to the sidewall; a plain bar runs on under it."""
    walls, last = shoulder_walls(w, rows, places, side), len(rows[-1].points) - 1
    for j, wall in walls.items():
        rows[-1].walls[j] = wall.up, wall.out
    step_in = 0.0       # the bevel of the row above, which the row under the skin keeps
    for k, s in enumerate(places):
        if not w.lod.cut and s == w.tread.foot:
            continue                                        # one straight run to the last line, which lies under the skin
        line = shoulder_line(w, s, side)
        tall, chamfer = line.tall, line.chamfer
        if not w.lod.cut and s > w.tread.foot - 1e-6:
            tall = min(tall, -PLAIN_TIP)
        first, end = (walls[j].angle(line.radius, line.z) for j in (0, last))
        first = middle + math.remainder(first - middle, TAU)     # on the bar's own turn, or its texture would run all the way round
        end = first + math.remainder(end - first, TAU)
        step = math.copysign((chamfer or step_in) / line.radius, end - first)
        step_in = chamfer
        angles = [first, first + step, end - step, end] if w.lod.cut else [first, end]
        spots = [w.skin.place(side * s, a) for a in angles]
        edge = tall if tall <= 0 else max(3.6e-4, tall - chamfer)
        rows.append(Row([p for p, _ in spots], [n for _, n in spots], [edge if j in (0, last) else tall for j in range(last + 1)], [w.texture.uv(side * s, a) for a in angles],
                        walls={j: wall.line(spots[j][1]) if k else (wall.up, wall.out) for j, wall in walls.items()}))


def even_bevels(rows: list[Row], start: int = 0) -> None:
    """Over the shoulder's tight curve a bar's top runs straighter than the skin below it, which spreads its bevels. This draws them back to 45 degrees."""
    last = len(rows[0].points) - 1
    for i, row in enumerate(rows[start:], start):
        for edge, inner in ((0, 1), (last, last - 1)):
            along = (rows[min(i + 1, len(rows) - 1)].top(edge) - rows[max(i - 1, 0)].top(edge)).normalized()
            across, drop = row.top(inner) - row.top(edge), row.heights[inner] - row.heights[edge]
            wide = math.sqrt(max(1e-12, (across - along * across.dot(along)).length_squared - drop * drop))
            share = min(1.0, drop / wide)
            row.points[inner] = row.points[edge].lerp(row.points[inner], share)
            row.skin_uvs[inner] = blend(row.skin_uvs[edge], row.skin_uvs[inner], share)


def set_top_uvs(w: Wheel, rows: list[Row], start: float, across: float, flip: int) -> None:
    """The texture runs along the block, and across it from its middle."""
    run = start
    for i, row in enumerate(rows):
        middle = row.middle
        if i:
            run += (middle - rows[i - 1].middle).length * w.texture.along
        way = (rows[min(i + 1, len(rows) - 1)].middle - rows[max(i - 1, 0)].middle).normalized()
        half = len(row.points) / 2
        off = [((p - middle).dot(way), (p - middle).length) for p in row.points]
        row.top_uvs = [(run + along * w.texture.along, across + flip * (-1 if j < half else 1) * math.sqrt(max(0.0, long ** 2 - along ** 2)) * w.texture.per_radius)
                       for j, (along, long) in enumerate(off)]


def wall_end(w: Wheel, share: float) -> float:
    """Where a bar's dark wall, between its two bevels, is down to a share of its full height."""
    bevels = w.chamfer + FOOT_WIDTH * w.bevel / FOOT_LONG
    height = bevels + share * (w.tread.height - bevels)
    return root(lambda s: w.tread.fall(s) - height, w.tread.corner, w.tread.foot)


def shoulder_places(w: Wheel, places: list[float]) -> tuple[list[float], int]:
    """The lines across a bar past its corner, and which of them the dark wall stops at."""
    if not w.lod.cut:
        return [*places, w.tread.foot + TAIL], 99
    stops = [wall_end(w, WALL_END), wall_end(w, WALL_END / 2)]
    below = sorted([*stops, *(s for s in places if min(abs(s - stop) for stop in stops) > 0.004)])
    return below, below.index(stops[0])


def add_bars(w: Wheel) -> None:
    """Both sides' bars and rock ejectors. The small seeded shifts keep neighbours from looking copied."""
    place, look = np.random.default_rng(4), np.random.default_rng(9)
    lines = bar_places(w)
    pitch = TAU / w.spec.bars
    corner = w.lod.bar + 1
    below, stop = shoulder_places(w, lines[corner:])
    for side in (1, -1):
        middles, bars, looks = [], [], []
        for i in range(w.spec.bars):
            middles.append(pitch * (i + (0.5 if side < 0 else 0)) + place.normal(0, 0.003))
            place.random()
            rows = [bar_row(w, s, side, middles[-1], i == 0) for i, s in enumerate(lines[:corner])]
            if w.lod.cut:
                even_bevels(rows, 1)
            add_shoulder(w, rows, below, side, middles[-1])
            if w.lod.cut:
                even_bevels(rows[corner:-1])
            run, across, flip = look.random(), 0.55 + look.uniform(-.015, .015), 1 if look.random() < .5 else -1
            set_top_uvs(w, rows, run, across, flip)
            bend = [u for row in rows[corner - 1:corner + 1] for u, _ in row.top_uvs]
            if w.lod.cut and math.floor(max(bend)) > min(bend):             # no repeat line across the shoulder corner's bevel
                set_top_uvs(w, rows, run - (max(bend) % 1) - 0.01, across, flip)
            bars.append(Block(w, rows, (True, False), bend=w.lod.bar + w.lod.cut, corner=w.lod.bar if w.lod.cut else -1, cut=w.tread.face_lean, tail=corner + stop))
            bars[-1].add()
            if w.spec.big and w.lod.cut:
                looks.append((look.uniform(.06, .12), 0.55 + look.uniform(-.015, .015)))
        w.middles[side] = middles
        if looks:
            groove = Groove(w, side, bars[0], middles[0])
            for middle, following, uv in zip(middles, [*middles[1:], middles[0] + TAU], looks):
                add_ejector(groove, (middle + following) / 2, uv)


class Groove:
    """The middle of a groove between two bars, along the rock ejector in it: its angle from halfway between them, and the room to either bar's foot."""

    def __init__(self, w: Wheel, side: int, bar: Block, middle: float) -> None:
        self.wheel, self.side = w, side
        grown = (0.22 * self.height - w.chamfer) * (1 - WALL_SLOPE)
        self.places = np.linspace(0.44 * w.tread.turn, 0.82 * w.tread.turn, 4 if w.lod.fine else 2)
        self.places[0] -= 0.9 * grown
        self.places[-1] += 0.9 * grown
        self.feet = self._feet(bar, middle)
        x = np.array([w.tread.angle(self.places[0]), 0.5])
        for _ in range(12):
            off = self._off_centre(x)
            slope = np.stack([(self._off_centre(x + d) - off) / 1e-4 for d in np.eye(2) * 1e-4], 1)
            x = x - np.linalg.solve(slope, off)
        self.angles = self._path(x)
        self.room = np.array([self._gap(s, a, self.feet[0]) for s, a in zip(self.places, self.angles)])

    @property
    def height(self) -> float:
        return 0.026 * self.wheel.spec.bar_height

    def _feet(self, bar: Block, middle: float) -> list[np.ndarray]:
        """The feet of the two walls that face the groove, seen from halfway between their bars."""
        w, lines = self.wheel, list[list[Spot]]()
        for k in (0, 1):
            columns = [bar.sides[i][k].toward(bar.sides[i + 1][k], share) for i in range(w.lod.bar) for share in (0, 0.25, 0.5, 0.75)]
            spots = [w.ground.spot(column.foot(w.ground, bar.bevel)[1][0]) for column in columns]
            lines.append([(abs(s), math.remainder(a - middle, TAU)) for s, a in spots])
        lines.sort(key=lambda line: sum(a - w.tread.angle(s) for s, a in line))
        half = math.pi / w.spec.bars
        return [np.array([w.skin.place(s, a + shift)[0] for s, a in line]) for line, shift in ((lines[1], -half), (lines[0], half))]

    def _path(self, x: np.ndarray) -> np.ndarray:
        """The angles of the straight path that starts at x[0] with reach x[1]."""
        angles = np.interp(self.places, self.wheel.tread.places, self.wheel.tread.straight(float(x[1])))
        return x[0] + angles - angles[0]

    def _gap(self, s: float, angle: float, line: np.ndarray) -> float:
        point = np.array(self.wheel.skin.place(s, angle)[0])
        starts, ways = line[:-1], np.diff(line, axis=0)
        shares = np.clip(((point - starts) * ways).sum(1) / (ways * ways).sum(1), 0, 1)
        return float(np.linalg.norm(starts + ways * shares[:, None] - point, axis=1).min())

    def _off_centre(self, x: np.ndarray) -> np.ndarray:
        path = self._path(x)
        return np.array([self._gap(self.places[i], path[i], self.feet[0]) - self._gap(self.places[i], path[i], self.feet[1]) for i in (0, -1)])


def add_ejector(groove: Groove, middle: float, uv: UV) -> None:
    """One low knob along a groove. Each long side follows the bar beside it, so the knob narrows toward the shoulder (owner, 2026-12-30)."""
    w, height = groove.wheel, groove.height
    chamfer = w.chamfer if w.lod.fine else 0.0
    halves = 0.040 * w.spec.bar_width - WALL_SLOPE * 0.22 * height + groove.room - groove.room.mean()
    centres = [w.skin.place(groove.side * s, middle + a) for s, a in zip(groove.places, groove.angles)]
    rows = []
    for i, (centre, normal) in enumerate(centres):
        half = halves[i] + WALL_SLOPE * chamfer
        offsets = [(-half, height - chamfer), (-half + chamfer, height), (half - chamfer, height), (half, height - chamfer)] if w.lod.fine else [(-half, height), (half, height)]
        along = (centres[min(i + 1, len(centres) - 1)][0] - centres[max(i - 1, 0)][0]).normalized()
        across = normal.cross(along).normalized()
        roll = groove.side * w.tread.roll(groove.places[i], float(groove.places.mean()))
        rows.append(Row([centre + across * x for x, _ in offsets], [normal] * len(offsets), [h for _, h in offsets], [], roll=roll))
    set_top_uvs(w, rows, *uv, 1)
    Block(w, rows, (True, True), plain=not w.lod.fine).add()


# ---- wheel ----------------------------------------------------------------

@dataclass
class Turned:
    """An outline spun round the axle, in metres. Open air is on its right, going along it with radius to the right and height up."""
    outline: Outline
    material: str
    sides: int
    facing: int = 1         # -1: turned over, for the suspension's side
    bevelled: bool = False  # its 45-degree strips are its bevels already

    def strips(self, bevel: float) -> list[tuple[np.ndarray, bool]]:
        """The outline with a 45-degree bevel across each hard corner, and whether an outer corner's starts at each point."""
        points = [np.array(p, float) for p in self.outline]
        if self.bevelled:
            return [(a, abs(abs(b[0] - a[0]) - abs(b[1] - a[1])) < 1e-6) for a, b in zip(points, points[1:])] + [(points[-1], False)]
        out: list[tuple[np.ndarray, bool]] = [(points[0], False)]
        for a, b, c in zip(points, points[1:], points[2:]):
            before, after = np.linalg.norm(b - a), np.linalg.norm(c - b)
            u, v = (b - a) / before, (c - b) / after
            bend = math.acos(max(-1.0, min(1.0, float(u @ v))))
            if bend < HARD_BEND or not bevel:
                out.append((b, False))
                continue
            cut = min(bevel / (2 * math.cos(bend / 2)), 0.35 * before, 0.35 * after)
            outer = u[0] * v[1] - u[1] * v[0] > 0
            out += [(b - u * cut, bool(outer)), (b + v * cut, False)]
        return out + [(points[-1], False)]

    def add(self, w: Wheel) -> None:
        line = self.strips(w.metal_bevel if w.lod.fine else 0.0)
        for (a, edge), (b, _) in zip(line, line[1:]):
            if math.dist(a, b) > 1e-6:
                self._ring(w, a, b, edge)

    def _ring(self, w: Wheel, a: np.ndarray, b: np.ndarray, bevel: bool) -> None:
        long = math.dist(a, b)
        nr, nz = (b[1] - a[1]) / long, -(b[0] - a[0]) / long
        repeats = max(1, round(TAU * max(a[0], b[0]) * UV_PER_M))
        for i in range(self.sides):
            t0, t1 = TAU * i / self.sides, TAU * (i + 1) / self.sides
            corners = [(a, t0), (a, t1), (b, t1), (b, t0)]
            corners = [q for q, twin in zip(corners, (False, a[0] < 1e-6, False, b[0] < 1e-6)) if not twin]
            points = [(p[0] * math.cos(t), p[0] * math.sin(t), p[1] * self.facing) for p, t in corners]
            uvs = [(x * UV_PER_M, y * UV_PER_M) for x, y, _ in points] if abs(nz) > 0.6 else [(t / TAU * repeats, p[1] * UV_PER_M) for p, t in corners]
            middle = (t0 + t1) / 2
            w.metal(points, self.material, (nr * math.cos(middle), nr * math.sin(middle), nz * self.facing), uvs, bevel)


@dataclass
class Heights:
    """Distances out from the tyre's middle, metres, the same to both sides."""
    bead: float
    disc: float
    hub: float


def heights(w: Wheel) -> Heights:
    bead = float(w.skin.curve[-1, 1])
    disc = (bead - min(0.40, 1.2 * w.half)) * w.radius
    return Heights(bead * w.radius, disc, disc + 0.55 * w.scale)


def window(w: Wheel, wider: float) -> list[tuple[float, float]]:
    """A window's rounded outline about angle 0; wider: metres it grows all round. Its long sides run round the axle (owner, 2026-12-30),
    its short ones along the spokes, which keep one width."""
    k = w.scale * RIM_GROW
    spoke, rounding = math.pi / w.spec.windows, 0.12 * k if w.lod.corner else 0.0
    low, high = OPEN_IN * k, w.spec.open_out * k

    def at(radius: float, angle: float) -> np.ndarray:
        return radius * np.array([math.cos(angle), math.sin(angle)])

    upper: list[np.ndarray] = []
    turns: list[float] = []                                 # where each long side ends
    for radius, way in ((high - rounding, 0.0), (low + rounding, math.pi)):
        turn = spoke - math.asin((SPOKE / 2 * k + rounding) / radius)
        turns.append(turn)
        ends = sorted((turn + way, spoke + math.pi / 2))
        upper += [at(radius, turn) + at(rounding + wider, x) for x in np.linspace(*ends, w.lod.corner + 1)]
    outer, inner = ([at(radius, x) for x in np.linspace(a, b, w.lod.arc + 1)[1:-1]] for radius, a, b in ((high + wider, -turns[0], turns[0]), (low - wider, turns[1], -turns[1])))
    lower = [p * (1, -1) for p in upper[::-1]]
    half = len(lower) // 2
    return [tuple(p) for p in (*lower[half:], *outer, *upper, *inner, *lower[:half])]


def disc_edge(w: Wheel) -> float:
    """Radius where the barrel's curve meets the spoke face: as near the windows as it goes without cutting into them."""
    step, reach = TAU / w.sides, 0.0
    for x, y in window(w, w.metal_bevel / math.sqrt(2)):
        off = abs(math.atan2(y, x)) % step - step / 2           # the edge is a polygon, nearer the axle between corners
        reach = max(reach, math.hypot(x, y) * math.cos(off) / math.cos(step / 2))
    return reach + 0.04 * w.scale


def turned_by(point: tuple[float, float], angle: float) -> tuple[float, float]:
    return point[0] * math.cos(angle) - point[1] * math.sin(angle), point[0] * math.sin(angle) + point[1] * math.cos(angle)


def add_disc(w: Wheel, at: Heights, side: int, edge: float) -> None:
    """One flat face of the wheel with its windows. The outer one brings the windows' walls, which run through to the other."""
    k, count = w.scale * RIM_GROW, w.sides // w.spec.windows
    chamfer = w.metal_bevel / math.sqrt(2) if w.lod.fine else 0.0
    inner, outer = window(w, 0.0), window(w, chamfer)
    top, low = side * at.disc, side * (at.disc - chamfer)
    for i in range(w.spec.windows):
        angle = TAU * (i + .5) / w.spec.windows
        arcs = [[(r * math.cos(t), r * math.sin(t)) for t in (angle + TAU * (j - count / 2) / w.sides for j in range(count + 1))] for r in (edge, 1.00 * k)]
        sector = arcs[0] + arcs[1][::-1]
        a, b = [turned_by(p, angle) for p in inner], [turned_by(p, angle) for p in outer]
        corners = sector + b
        for face in tessellate_polygon([[Vector((*p, 0)) for p in ring] for ring in (sector, b)]):
            points = [(*corners[j], top) for j in face]
            w.metal(points, PAINT, (0, 0, side), [(x * UV_PER_M, y * UV_PER_M) for x, y, _ in points])
        middle = turned_by(((OPEN_IN + w.spec.open_out) / 2 * k, 0), angle)
        for j in range(len(a)):
            n = (j + 1) % len(a)
            into = np.array(middle) - (np.array(a[j]) + np.array(a[n])) / 2
            into = into / np.linalg.norm(into)
            if chamfer:
                w.metal([(*b[j], top), (*b[n], top), (*a[n], low), (*a[j], low)], PAINT, (*into, side), bevel=True)
            if side > 0:
                w.metal([(*a[j], low), (*a[n], low), (*a[n], -low), (*a[j], -low)], DARK, (*into, 0))


def add_far_disc(w: Wheel, at: Heights, side: int) -> None:
    """Far away: the windows are every other piece of a dark ring."""
    k, count = w.scale * RIM_GROW, 2 * w.spec.windows
    for ring, (r0, r1) in enumerate([(FAR_FACE, OPEN_IN), (OPEN_IN, 0.0)]):
        for i in range(count):
            t0, t1 = TAU * i / count, TAU * (i + 1) / count
            corners = [(r0, t0), (r0, t1), (r1, t1), (r1, t0)][:3 if r1 == 0 else 4]
            points = [(r * k * math.cos(t), r * k * math.sin(t), side * at.disc) for r, t in corners]
            w.metal(points, DARK if ring == 0 and i % 2 else PAINT, (0, 0, side))


@dataclass
class Bend:
    """A rounded corner of the rim: the corner itself and where its curve begins and ends."""
    start: tuple[float, float]
    corner: tuple[float, float]
    end: tuple[float, float]

    def points(self, pieces: int) -> Outline:
        a, b, c = (np.array(p) for p in (self.start, self.corner, self.end))
        if pieces == 1:
            return [tuple(b)]
        return [tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c) for t in np.linspace(0, 1, pieces + 1)]

    def even(self, pieces: int) -> Outline:
        """The same curve cut where it has turned by equal angles, so a lopsided one has no sharper joint near one end."""
        a, b, c = (np.array(p) for p in (self.start, self.corner, self.end))
        if pieces == 1:
            return [tuple(b)]
        u, v = b - a, c - b
        first = math.atan2(u[1], u[0])
        turned = math.remainder(math.atan2(v[1], v[0]) - first, TAU)
        out: Outline = []
        for way in np.linspace(first, first + turned, pieces + 1):
            before, after = (float(d[0] * math.sin(way) - d[1] * math.cos(way)) for d in (u, v))
            t = before / (before - after)
            out.append(tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c))
        return out


@dataclass
class Rim:
    lip: Outline            # from the tyre over the edge and in to the upright wall
    barrel: Outline         # on from there to the disc
    back: Outline           # the tyre's side of the metal, from the middle out: seen until the tyre is on


def rim_outline(w: Wheel, at: Heights) -> Rim:
    """The J lip as the owner drew it (2026-12-29): the barrel sweeps into an upright wall, which steps out over the
    tyre's bead and turns up again at its edge. Traced from the drawing in metres on the 7x7, + is out from the bead.
    Behind the wall a soft step takes the barrel in (owner, 2026-12-30), then one big curve runs into the spoke face."""
    k, up, deep = w.scale, (w.half - 0.044) * w.radius / BODY, w.scale
    wall, step, edge = 4.300 - SHEET - RIM_IN, 0.681 + SHEET, LIP_EDGE

    def p(r: float, height: float) -> tuple[float, float]:
        return r * k, at.bead + height * (up if height > 0 else deep)

    over = 1 / math.cos(math.pi / w.sides)                  # the lip's flat sides then stay outside the tyre's edge, or the sky shows between them
    if not w.lod.windows:
        lip = [p(edge * over, 0.0), p(edge * over, 0.957), p(wall, 0.681)]
        return Rim(lip, [lip[-1], (FAR_FACE * RIM_GROW * k, at.disc)], [(wall * k, 0), p(wall, 0.40), lip[0]])
    out, inner = edge + SHEET, edge - SHEET
    rolled = [p(out, 0.60), p(out, 0.957), p(inner, 0.957)] if w.lod.lip > 1 else [p(out * over, 0.20), p(out * over, 0.957)]
    foot = Bend(p(inner, step + 0.115), p(inner, step), p(inner - 0.115, step))
    top = Bend(p(wall + 0.170, step), p(wall + 0.010, step), p(wall + 0.004, step - 0.289))
    lip = rolled + foot.points(max(1, w.lod.lip - 1)) + top.points(w.lod.lip)
    face, curve = disc_edge(w), 0.95 * k
    low, ledge, lean = -0.92, wall - 0.40, 0.07             # the step's ledge leans a little, which leaves its two bends more room
    bends = [Bend(p(wall, low + lean + 0.40), p(wall, low + lean), p(wall - 0.20, low)),
             Bend(p(wall - 0.20, low), p(ledge, low - lean), p(ledge, low - lean - 0.40))]
    last = Bend(((ledge - 0.03) * k, at.disc + curve), ((ledge - 0.03) * k, at.disc), (face, at.disc))
    first, second = (bend.even(w.lod.lip) for bend in bends)
    barrel = first + (second[1:] if w.lod.lip > 1 else second)              # the step's two bends meet in one point
    barrel += last.even(w.lod.lip) if w.lod.lip > 1 else [last.start, last.end]
    behind = p(wall + 2 * SHEET, 0.60)
    back = [(behind[0], 0), behind, rolled[0]]
    return Rim(lip, [lip[-1], *barrel], back)


def add_face(w: Wheel, at: Heights, side: int, stage: Stage) -> None:
    """One side of the wheel, the same shapes on both."""
    k, r = w.scale, w.scale * RIM_GROW
    edge = (disc_edge(w) if stage.rim else 2.60 * FACE_IN * r) if w.lod.windows else FAR_FACE * r
    if stage.rim:
        rim = rim_outline(w, at)
        for outline in (rim.lip, rim.barrel) if stage.tyre else (rim.lip, rim.barrel, rim.back):
            Turned(outline, PAINT, w.sides, side).add(w)
    else:
        Turned([(edge, 0), (edge, at.disc)], PAINT, w.sides, side).add(w)
    if not w.lod.windows:
        add_far_disc(w, at, side)
        if side > 0:
            add_far_hub(w, at.disc, r)
        return
    add_disc(w, at, side, edge)
    if side > 0:
        add_hub(w, at.disc, r)
        return
    hub = [(1.08 * r, at.disc - .02 * min(1.0, k * 2)), (1.08 * r, at.hub - .12 * k), (.96 * r, at.hub)]
    inside = axle_tube(w) * math.cos(math.pi / w.lod.axle) - .02          # under the axle's flat sides
    Turned(hub + [(inside, at.hub)] * (inside < .96 * r), PAINT, w.lod.round_parts, side).add(w)         # the axle covers the rest of its end


def add_outer_parts(w: Wheel, at: Heights) -> None:
    """The wheel nuts, which only the outer face has."""
    r = w.scale * RIM_GROW
    for i in range(w.spec.nuts):
        angle = TAU * (i + .5) / w.spec.nuts
        w.add_nut(turned_by((NUT_RING * r, 0), angle), at.disc, TAU * i / w.spec.nuts, w.spec.nut)


@dataclass(frozen=True)
class Axle:
    """The axle's end in the suspension's arm, metres out from the attach point toward the wheel.

    The arm's joint wraps the end, then a slim neck passes the joint's edge, and past it stands one collar."""
    end: Outline            # from the middle of its face, radius and distance
    neck: float
    collar: float           # where the neck ends
    wide: float             # the collar


def large_axle(size: Size) -> Axle:
    """Keen's 5x5 end, which the 7x7 shares, and the same shape for smaller arms. The 1x1's arm has a longer joint."""
    if size.name == "1x1":
        return Axle([(0, -.17), (.235, -.17), (.255, -.15), (.255, .45), (.14, .47)], .14, .60, .10)
    e = min(1.0, size.radius / 6.335)
    return Axle([(0, -.23 * e), (.87 * e, -.23 * e), (.92 * e, -.16 * e), (.92 * e, .78 * e), (.50 * e, .84 * e)], .50 * e, 1.14 * e, .26 * e)


def small_axle(size: Size) -> Axle:
    """The small grid's arms hold a plain rod; Keen's own is kept up to where it widens into the wheel."""
    rod = size.axle[2][0]
    end = [(r, z - size.dummy) for r, z in size.axle[:4]]
    return Axle(end, rod, end[-1][1], .26 * min(1.0, size.radius / 6.335))


def axle_tube(w: Wheel) -> float:
    """The axle's radius where it leaves the wheel."""
    return .25 - .14 * w.scale if w.size.name == "1x1" else .82 * math.sqrt(w.scale)        # the 1x1's collar is slimmer than Keen's axle, or it hits the arm's joint


def add_axle(w: Wheel, at: Heights, axle: Axle) -> None:
    """Turned over as the suspension's side is, so its outlines run from the wheel to the arm's end."""
    k, tube = w.scale, axle_tube(w)
    e = axle.wide / .26
    attach = w.size.middle - w.size.dummy
    if not w.lod.windows:
        Turned([(tube, at.disc), (tube, attach)], PAINT, w.lod.axle, -1).add(w)
        Turned([(tube, attach), (0, attach)], MOUNT, w.lod.axle, -1).add(w)
        return
    neck = attach - axle.collar - .02 * e
    end = neck if axle.neck > tube + .14 * k else attach - axle.collar       # the small 1x1's neck is the wider one and would cover the collar's last bit
    parts = [([(tube, at.hub - .02), (tube, attach - axle.collar - .26 * e)], PAINT),
             ([(tube - .02, attach - axle.collar - .28 * e), (tube + .14 * k, attach - axle.collar - .28 * e), (tube + .14 * k, end), (axle.neck, end)], DARK),
             ([(axle.neck, neck)] + [(r, attach - out) for r, out in axle.end[::-1]], MOUNT)]
    for outline, material in parts:
        Turned(outline, material, w.lod.axle, -1).add(w)


def fit(size: Size) -> Size:
    """All the extra width goes outward: the side toward the suspension stays where Keen's is."""
    spec = SPECS[size.name]
    extra = size.half_width * (spec.wider - 1)
    return replace(size, half_width=size.half_width + extra, middle=size.middle + extra + spec.out)


def monster_mesh(size: Size, lod: MonsterLod, turn: int, stage: Stage = FINISHED, small: bool = False) -> Mesh:
    w = Wheel(fit(size), lod, turn, stage.bars)
    at = heights(w)
    for side in (1, -1):
        add_face(w, at, side, stage)
    add_outer_parts(w, at)
    add_axle(w, at, small_axle(w.size) if small else large_axle(w.size))
    if stage.tyre and stage.bars:
        add_bars(w)
    if stage.tyre and w.feet:
        add_fitted_body(w)
    elif stage.tyre:
        add_body(w, not stage.bars)
    return w.mesh
