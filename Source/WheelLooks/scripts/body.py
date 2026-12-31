"""The monster tyre's body where it carries bars: triangles fitted round the blocks' feet.

A foot line and the body share every point, so the line runs as straight as the block that draws it. Over the body's own flat
faces it would zigzag instead (owner, 2026-12-30: "wavy walls").
"""
import math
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

WIDE = 0.93             # tyre radii per radian, so the triangles come out even
CLEAR = 0.010           # no grid point this near a foot line
ON_ROW = 0.0025         # a foot point this near a row of the grid belongs to it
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


class Footprints:
    """Every block's foot line."""

    def __init__(self, lines: list[FootLine]) -> None:
        self.prints = [footprint(line) for line in lines]
        pieces = [piece for one in self.prints for piece in one.pieces]
        self.starts = np.array([a for a, _ in pieces])
        self.ways = np.array([(b[0] - a[0], b[1] - a[1]) for a, b in pieces])

    def covers(self, angle: float, s: float) -> bool:
        return any(one.covers(angle, s) for one in self.prints)

    def crossed(self, a: Spot, b: Spot) -> bool:
        """Whether the line from a to b, in (angle, place), cuts through a foot line; lines that only share an end don't count."""
        way = np.array((b[0] - a[0], b[1] - a[1]))
        off = self._from(a)
        turn = way[0] * self.ways[:, 1] - way[1] * self.ways[:, 0]
        turn = np.where(np.abs(turn) < 1e-12, np.inf, turn)
        along = (off[:, 0] * self.ways[:, 1] - off[:, 1] * self.ways[:, 0]) / turn
        other = (off[:, 0] * way[1] - off[:, 1] * way[0]) / turn
        return bool(((along > 1e-4) & (along < 1 - 1e-4) & (other > -1e-4) & (other < 1 + 1e-4)).any())

    def distance(self, angle: float, s: float) -> float:
        off = -self._from((angle, s)) * (WIDE, 1)
        ways = self.ways * (WIDE, 1)
        share = np.clip((off * ways).sum(1) / np.maximum((ways * ways).sum(1), 1e-12), 0, 1)
        return float(np.linalg.norm(off - ways * share[:, None], axis=1).min())

    def _from(self, spot: Spot) -> np.ndarray:
        """The way from a spot to the start of every piece, the short way round."""
        off = self.starts - np.array(spot)
        off[:, 0] = (off[:, 0] + math.pi) % TAU - math.pi
        return off


class BodyPoints:
    """The body's points and the lines its triangles must keep."""

    def __init__(self, w: "Wheel") -> None:
        self.wheel, self.marks = w, Footprints(w.feet)
        self.points: list[Vector] = []
        self.spots: list[Spot] = []                             # (angle from 0 to a full turn, place along the skin)
        self.lines: list[tuple[int, int]] = []
        self._known: dict[tuple[int, ...], int] = {}
        for line in w.feet:
            ends = [(self.add(p, *p_spot), self.add(q, *q_spot)) for (p, p_spot), (q, q_spot) in line]
            self.lines += [(a, b) for a, b in ends if a != b]
        self.feet = len(self.points)
        half = w.ground.half
        for n, s in enumerate([*(-half[::-1]), *half[1:]]):
            self._add_row(n, float(s), abs(s) > half[-1] - 1e-9)

    def add(self, point: Vector, s: float, angle: float) -> int:
        key = tuple(round(v * 100000) for v in point)
        if key not in self._known:
            self._known[key] = len(self.points)
            self.points.append(point)
            self.spots.append((angle % TAU, s))
        return self._known[key]

    def _add_row(self, n: int, s: float, rim: bool) -> None:
        """One ring of points round the tyre, with a line along it wherever no block stands in the way."""
        around, found = self.wheel.ground.around, list[int]()
        for i in range(around):
            angle = TAU * i / around + 1e-4 * math.sin(7.3 * i + 3.1 * n)       # no four points on one circle, which has no single best split
            if rim or not (self.marks.covers(angle, s) or self.marks.distance(angle, s) < CLEAR):
                found.append(self.add(self.wheel.skin.place(s, angle)[0], s, angle))
        found += [i for i in range(self.feet) if abs(self.spots[i][1] - s) < ON_ROW]
        found.sort(key=lambda i: self.spots[i][0])
        for a, b in zip(found, found[1:] + found[:1]):
            start, step = self.spots[a], math.remainder(self.spots[b][0] - self.spots[a][0], TAU)
            free = not self.marks.covers(start[0] + step / 2, s) and not self.marks.crossed(start, (start[0] + step, self.spots[b][1]))
            if abs(step) < 2.5 * TAU / around and free:
                self.lines.append((a, b))


class FlatMap:
    """The points unrolled, with some of each end repeated at the other, so the triangles close round the tyre."""

    def __init__(self, body: BodyPoints) -> None:
        self.body = body
        self.flat: list[Vector] = []
        self.origin: list[int] = []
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
            self.flat.append(Vector(((angle + turn * TAU) * WIDE, s)))
            self.origin.append(i)
        return self._at[i, turn]

    def triangles(self) -> list[list[tuple[int, Spot]]]:
        """Each triangle's points, with their (place, angle) on the flat map."""
        out, _, faces, sources, *_ = delaunay_2d_cdt(self.flat, list(self.lines), [], 0, 1e-9)
        added = [(round(math.degrees(p.x / WIDE % TAU), 1), round(p.y, 4)) for p, source in zip(out, sources) if not source]
        if added:
            raise RuntimeError("foot lines cross, at (angle, s): %s" % added[:8])
        return [[(self.origin[sources[i][0]], (out[i].y, out[i].x / WIDE)) for i in face] for face in faces]


def add_fitted_body(w: "Wheel") -> None:
    """The tyre body round the blocks that already stand on it."""
    from monster import fold                    # monster imports this module

    body = BodyPoints(w)
    for point, (angle, s) in zip(body.points, body.spots):          # the round tyre's own light: a mean over these uneven triangles would show
        w.shine(point, w.skin.place(s, angle)[1])
    for triangle in FlatMap(body).triangles():
        s, angle = (sum(spot[k] for _, spot in triangle) / 3 for k in (0, 1))
        if 0 <= angle < TAU and not body.marks.covers(angle, s):
            points, uvs = [body.points[i] for i, _ in triangle], [w.texture.uv(*spot) for _, spot in triangle]
            for cut in (p for piece, _ in fold(points, uvs) for p in piece if min((p - q).length for q in points) > 1e-6):
                w.shine(cut, w.skin.place(*w.ground.spot(cut))[1])
            w.rubber(points, WALL if abs(s) < w.tread.corner else RUBBER, uvs)
