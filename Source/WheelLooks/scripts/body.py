"""The monster tyre's body where it carries bars: triangles fitted round the blocks' feet.

A foot line and the body share every point, so the line runs as straight as the block that draws it. Over the body's own flat
faces it would zigzag instead (owner, 2026-12-30: "wavy walls").
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

from parts import RUBBER, TAU, WALL

if TYPE_CHECKING:
    from monster import Wheel

Spot = tuple[float, float]                      # place along the skin, angle round the tyre
FootPoint = tuple[Vector, Spot]
FootLine = list[tuple[FootPoint, FootPoint]]    # the pieces of one block's closed foot line
Triangle = list[tuple[int, Spot]]               # each corner's point, with its (place, angle) on the flat map

WIDE = 0.93             # tyre radii per radian
LEVEL = 0.35            # on the flat map, how much a tyre radius along the skin counts against a radian of its turning
ON_ROW = 0.0025         # a foot point this near a row of the grid belongs to it
ON_CIRCLE = 5e-4        # a bar's last point this near the tread's end lies on it
ON_FOLD = 3e-3          # a foot point this near a texture line, in repeats, lies on it
HAIRLINE = 1e-3         # metres: the body has no triangle flatter than this
MARGIN = 0.7            # radians the flat map runs on past a full turn


@dataclass
class Footprint:
    """One block's foot line, in (angle, place along the skin)."""
    first: float
    low: float
    high: float
    pieces: list[tuple[Spot, Spot]]

    def covers(self, angle: float, s: float) -> bool:
        x = self.first + math.remainder(angle - self.first, TAU)
        if not self.low <= x <= self.high:
            return False
        above = sum((a[0] > x) != (b[0] > x) and a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]) > s for a, b in self.pieces)
        return above % 2 == 1


def footprint(line: FootLine) -> Footprint:
    first = line[0][0][1][1]
    pieces = [tuple((first + math.remainder(angle - first, TAU), s) for _, (s, angle) in piece) for piece in line]
    angles = [end[0] for piece in pieces for end in piece]
    return Footprint(first, min(angles), max(angles), pieces)


class MapHeight:
    """How high a place along the skin lies on the flat map. The map is taller where the skin turns faster, so no triangle bends the light
    more than its neighbours."""

    def __init__(self, w: "Wheel") -> None:
        self.places = np.linspace(0, w.rows[-1], 200)
        turned = np.unwrap([math.atan2(z, r) for r, z in map(w.skin.normal, self.places)])
        self.heights = turned - turned[0] + LEVEL * self.places

    def of(self, s: float) -> float:
        return math.copysign(np.interp(abs(s), self.places, self.heights), s)


class Footprints:
    """Every block's foot line."""

    def __init__(self, lines: list[FootLine], height: MapHeight) -> None:
        self.height = height
        self.prints = [footprint(line) for line in lines]
        pieces = [piece for one in self.prints for piece in one.pieces]
        self.starts = np.array([a for a, _ in pieces])
        self.ways = np.array([(b[0] - a[0], b[1] - a[1]) for a, b in pieces])
        self.map_starts = np.array([(a[0], height.of(a[1])) for a, _ in pieces])
        self.map_ways = np.array([(b[0] - a[0], height.of(b[1]) - height.of(a[1])) for a, b in pieces])

    def covers(self, angle: float, s: float) -> bool:
        return any(one.covers(angle, s) for one in self.prints)

    def crossed(self, a: Spot, b: Spot) -> bool:
        """Whether the line from a to b, in (angle, place), cuts through a foot line on the flat map; lines that only share an end don't count."""
        start = (a[0], self.height.of(a[1]))
        way = np.array((b[0] - a[0], self.height.of(b[1]) - start[1]))
        off, ways = self._from(self.map_starts, start), self.map_ways
        turn = way[0] * ways[:, 1] - way[1] * ways[:, 0]
        turn = np.where(np.abs(turn) < 1e-12, np.inf, turn)
        along = (off[:, 0] * ways[:, 1] - off[:, 1] * ways[:, 0]) / turn
        other = (off[:, 0] * way[1] - off[:, 1] * way[0]) / turn
        return bool(((along > 1e-4) & (along < 1 - 1e-4) & (other > -1e-4) & (other < 1 + 1e-4)).any())

    def distance(self, angle: float, s: float) -> float:
        off = -self._from(self.starts, (angle, s)) * (WIDE, 1)
        ways = self.ways * (WIDE, 1)
        share = np.clip((off * ways).sum(1) / np.maximum((ways * ways).sum(1), 1e-12), 0, 1)
        return float(np.linalg.norm(off - ways * share[:, None], axis=1).min())

    def _from(self, starts: np.ndarray, spot: Spot) -> np.ndarray:
        """The way from a spot to every start, the short way round."""
        off = starts - np.array(spot)
        off[:, 0] = (off[:, 0] + math.pi) % TAU - math.pi
        return off


class BodyPoints:
    """The body's points and the lines its triangles must keep."""

    def __init__(self, w: "Wheel") -> None:
        self.wheel, self.marks = w, Footprints(w.feet, MapHeight(w))
        self.points: list[Vector] = []
        self.spots: list[Spot] = []                             # (angle from 0 to a full turn, place along the skin)
        self.lines: list[tuple[int, int]] = []
        self.folds = dict[float, np.ndarray]()                  # by place: the angles of the texture's folds there
        self._known: dict[tuple[int, ...], int] = {}
        for line in w.feet:
            ends = [(self.add(p, self._on_foot(p_spot[0]), p_spot[1]), self.add(q, self._on_foot(q_spot[0]), q_spot[1])) for (p, p_spot), (q, q_spot) in line]
            self.lines += [(a, b) for a, b in ends if a != b]
        self.fixed = len(self.points)
        self._add_folds()
        self.fixed = len(self.points)
        self._add_line(0.0, [], TAU / w.spec.bars)             # the texture is mirrored there, and a triangle across it would smear it
        ridge = [row.place for row in w.ridge]
        for side in (1, -1) if ridge else ():
            self._add_ridge(side, ridge)
        for n, s in enumerate(s * side for side in (1, -1) for s in w.rows[1:] if s not in ridge):
            self._add_row(n, s, w.lod.across if abs(s) <= w.tread.corner else [k / w.lod.around for k in range(w.lod.around)])

    def _on_foot(self, s: float) -> float:
        """A bar's last points lie on one circle. A hair off it on the map, three of them would make a triangle with no width."""
        foot = math.copysign(self.wheel.tread.foot, s)
        return foot if abs(s - foot) < ON_CIRCLE else s

    def add(self, point: Vector, s: float, angle: float) -> int:
        key = tuple(round(v * 100000) for v in point)
        if key not in self._known:
            self._known[key] = len(self.points)
            self.points.append(point)
            self.spots.append((angle % TAU, s))
        return self._known[key]

    def _add_folds(self) -> None:
        """The lines where the texture turns back. The body bends along them, or they would cut its triangles into flat scraps."""
        w = self.wheel
        feet = [(i, s, w.texture.uv(s, angle)[0]) for i, (angle, s) in enumerate(self.spots)]
        for k in range(w.texture.repeats):
            line = [i for i, _, u in feet if abs(math.remainder(u - k, w.texture.repeats)) < ON_FOLD]
            line += [i for s in (*(-s for s in w.rows[:0:-1]), *w.rows) if (i := self._add_free(0, s, w.texture.fold_angle(k), clear=0.2 * w.lod.clear)) is not None]
            line.sort(key=lambda i: self.spots[i][1])
            for a, b in zip(line, line[1:]):
                start, end = self.spots[a], self._beside(a, b)
                over_seam = any(start[1] < seam - ON_ROW and end[1] > seam + ON_ROW for seam in (-w.tread.corner, 0.0, w.tread.corner))
                covered = self.marks.covers((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
                if not over_seam and not covered and not self.marks.crossed(start, end):
                    self.lines.append((a, b))
        self.folds = {round(s, 6): np.array([a for a, other in self.spots[self.fixed:] if abs(other - s) < 1e-6]) for s in {s for _, s in self.spots[self.fixed:]}}

    def _beside(self, a: int, b: int) -> Spot:
        """b's spot on the turn that lies beside a."""
        return self.spots[a][0] + math.remainder(self.spots[b][0] - self.spots[a][0], TAU), self.spots[b][1]

    def _add_row(self, n: int, s: float, shares: Sequence[float]) -> None:
        """The same few points beside every bar, so the triangles are even and shade evenly. shares: of the way from one bar's middle to the next.
        A line runs along the tyre's edge, where its two rubbers meet, and where the texture turns back down the sidewall."""
        w = self.wheel
        pitch, middles = TAU / w.spec.bars, w.middles[1 if s > 0 else -1]
        edge, seam = abs(s) == w.rows[-1], abs(s) == w.tread.corner or abs(s) in w.texture.rings(w.rows[-1])
        at = w.tread.angle(min(abs(s), w.tread.foot))
        found = [self._add_free(n, s, middle + at + share * pitch, edge) for middle in middles for share in shares]
        if edge or seam:
            self._add_line(s, [i for i in found if i is not None], pitch)

    def _add_ridge(self, side: int, places: list[float]) -> None:
        """The mold line's rows, all with points at the same angles. Straight pieces of different lengths would cross on rows this near each other."""
        w = self.wheel
        folds, pitch = self.folds.get(round(side * places[0], 6), np.empty(0)), TAU / w.spec.bars
        angles = [middle + share * pitch for middle in w.middles[side] for share in np.arange(w.lod.around) / w.lod.around]
        angles = [a for a in angles if not folds.size or np.abs((folds - a + math.pi) % TAU - math.pi).min() * WIDE > w.lod.clear]
        for s in places:
            self._add_line(side * s, [self.add(w.surface(side * s, a)[0], side * s, a) for a in angles], pitch)

    def _add_free(self, n: int, s: float, angle: float, always: bool = False, clear: float | None = None) -> int | None:
        """A point of the body's own, unless a block stands there or nearer than clear."""
        w = self.wheel
        angle += 1e-4 * math.sin(431.0 * angle + 3.1 * n)          # no four points on one circle, which has no single best split
        folds = self.folds.get(round(s, 6), np.empty(0))
        if folds.size and np.abs((folds - angle + math.pi) % TAU - math.pi).min() * WIDE < w.lod.clear:
            return None
        if always or not (self.marks.covers(angle, s) or self.marks.distance(angle, s) < (clear or w.lod.clear)):
            return self.add(w.surface(s, angle)[0], s, angle)
        return None

    def _add_line(self, s: float, found: list[int], step: float) -> None:
        """A line round the tyre through the points found on it, wherever no block stands in the way."""
        found += [i for i in range(self.fixed) if abs(self.spots[i][1] - s) < ON_ROW]
        found.sort(key=lambda i: self.spots[i][0])
        for a, b in zip(found, found[1:] + found[:1]):
            start, end = self.spots[a], self._beside(a, b)
            way = end[0] - start[0]
            free = not self.marks.covers(start[0] + way / 2, s) and not self.marks.crossed(start, end)
            if abs(way) < 1.5 * step and free:
                self.lines.append((a, b))


class FlatMap:
    """The points unrolled, with some of each end repeated at the other, so the triangles close round the tyre."""

    def __init__(self, body: BodyPoints) -> None:
        self.body = body
        self.flat: list[Vector] = []
        self.origin: list[tuple[int, Spot]] = []        # each point's number and its (place, angle) here
        self._at: dict[tuple[int, int], int] = {}
        for i in range(len(body.points)):
            for turn in self._turns(i):
                self._copy(i, turn)
        self.lines = set[tuple[int, int]]()
        for a, b in body.lines:
            wrap = round((body.spots[a][0] - body.spots[b][0]) / TAU)         # b's turn that lies beside a
            self.lines |= {(self._copy(a, turn), self._copy(b, turn + wrap)) for turn in self._turns(a)}

    def _turns(self, i: int) -> list[int]:
        return [turn for turn in (-1, 0, 1) if -MARGIN < self.body.spots[i][0] + turn * TAU < TAU + MARGIN]

    def _copy(self, i: int, turn: int) -> int:
        if (i, turn) not in self._at:
            self._at[i, turn] = len(self.flat)
            angle, s = self.body.spots[i]
            self.flat.append(Vector((angle + turn * TAU, self.body.marks.height.of(s))))
            self.origin.append((i, (s, angle + turn * TAU)))
        return self._at[i, turn]

    def triangles(self) -> list[Triangle]:
        """Each triangle's points, with their (place, angle) on the flat map."""
        out, _, faces, sources, *_ = delaunay_2d_cdt(self.flat, list(self.lines), [], 0, 1e-9)
        added = [(round(math.degrees(p.x % TAU), 1), round(p.y, 4)) for p, source in zip(out, sources) if not source]
        if added:
            raise RuntimeError("foot lines cross, at (angle, height on the map): %s" % added[:8])
        return [[self.origin[sources[i][0]] for i in face] for face in faces]


def without_hairlines(triangles: list[Triangle], points: list[Vector], thin: float) -> list[Triangle]:
    """Drops each triangle flatter than thin and gives its middle point to the triangle on its long side. The game's rounding could turn it over."""
    found = {frozenset(t): t for t in triangles}
    for triangle in triangles:
        long, middle = max((((a, b), c) for a, b, c in ((triangle[k - 2], triangle[k - 1], triangle[k]) for k in range(3))), key=lambda cut: (points[cut[0][0][0]] - points[cut[0][1][0]]).length)
        (a, b), at = long, points[middle[0]]
        way = points[b[0]] - points[a[0]]
        if frozenset(triangle) not in found or (at - points[a[0]]).cross(way).length > thin * way.length:
            continue
        beside = next((t for t in found.values() if a in t and b in t and middle not in t), None)
        if beside is None:                      # a block stands there
            continue
        del found[frozenset(triangle)], found[frozenset(beside)]
        for end in long:
            half = [middle if corner == end else corner for corner in beside]
            found[frozenset(half)] = half
    return list(found.values())


def body_uv(w: "Wheel", spot: Spot) -> tuple[float, float]:
    """The texture at a body point. A bar's foot a hair off a line where the texture turns back takes the line's own: past it the
    texture runs back the other way, which smeared a long triangle there or cut a scrap off it."""
    s, angle = spot
    u, v = w.texture.uv(0.0 if abs(s) < ON_ROW else s, angle)
    return (round(u) if w.lod.folds and abs(u - round(u)) < ON_FOLD else u), v


def add_fitted_body(w: "Wheel") -> None:
    """The tyre body round the blocks that already stand on it."""
    from monster import fold                    # monster imports this module

    body = BodyPoints(w)
    for point, (angle, s) in zip(body.points, body.spots):          # the round tyre's own light: a mean over these uneven triangles would show
        w.shine(point, w.surface(s, angle)[1])
    for triangle in without_hairlines(FlatMap(body).triangles(), body.points, HAIRLINE / w.radius):
        s, angle = (sum(spot[k] for _, spot in triangle) / 3 for k in (0, 1))
        if 0 <= angle < TAU and not body.marks.covers(angle, s):
            points, uvs = [body.points[i] for i, _ in triangle], [body_uv(w, spot) for _, spot in triangle]
            for cut in (p for piece, _ in fold(points, uvs) for p in piece if min((p - q).length for q in points) > 1e-6):
                w.shine(cut, w.skin.place(*w.ground.spot(cut))[1])
            w.rubber(points, WALL if abs(s) < w.tread.corner else RUBBER, uvs)
