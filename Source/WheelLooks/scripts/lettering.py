"""Block letters for the tire sidewalls, drawn as strokes so each letter is a handful of triangles. Needs shapely."""
from shapely import LineString, Polygon, box
from shapely.affinity import scale, translate
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

Path = list[tuple[float, float]]
# Stroke centerlines in a cell one unit high (the cap height), stroke edges included; the width comes with each letter.
STROKES: dict[str, tuple[float, list[Path]]] = {
    "T": (0.72, [[(0, 1), (0.72, 1)], [(0.36, 1), (0.36, 0)]]),
    "E": (0.62, [[(0.62, 1), (0, 1), (0, 0), (0.62, 0)], [(0, 0.5), (0.54, 0.5)]]),
    "R": (0.70, [[(0, 0), (0, 1), (0.52, 1), (0.70, 0.86), (0.70, 0.60), (0.52, 0.46), (0, 0.46)], [(0.40, 0.46), (0.70, 0)]]),
    "A": (0.76, [[(0, 0), (0, 0.62), (0.24, 1), (0.52, 1), (0.76, 0.62), (0.76, 0)], [(0, 0.34), (0.76, 0.34)]]),
    "C": (0.68, [[(0.68, 0.74), (0.68, 0.86), (0.52, 1), (0.16, 1), (0, 0.86), (0, 0.14), (0.16, 0), (0.52, 0), (0.68, 0.14), (0.68, 0.26)]]),
    "K": (0.70, [[(0, 0), (0, 1)], [(0.70, 1), (0.10, 0.45)], [(0.24, 0.58), (0.70, 0)]]),
    "H": (0.72, [[(0, 0), (0, 1)], [(0.72, 0), (0.72, 1)], [(0, 0.5), (0.72, 0.5)]]),
    "D": (0.72, [[(0, 0), (0, 1), (0.52, 1), (0.72, 0.82), (0.72, 0.18), (0.52, 0), (0, 0)]]),
    "-": (0.36, [[(0, 0.5), (0.36, 0.5)]]),
}


def glyph(char: str, weight: float) -> tuple[float, BaseGeometry]:
    """(advance without spacing, outline) with the strokes kept inside the cap height."""
    width, paths = STROKES[char]
    half = weight / 2
    lines = [[(half + x, half + y * (1 - weight)) for x, y in path] for path in paths]
    shape = unary_union([LineString(p).buffer(half, cap_style="square", join_style="mitre", mitre_limit=2) for p in lines])
    return width + weight, shape & box(0, 0, width + weight, 1)


def text(words: str, cap: float, weight: float, spacing: float, stretch: float) -> list[Polygon]:
    """Letter outlines centered on x = 0, y from -cap/2 to cap/2."""
    shapes, x = [], 0.0
    for char in words:
        if char == " ":
            x += 0.55
            continue
        advance, shape = glyph(char, weight)
        shapes.append(translate(shape, x, 0))
        x += advance + spacing
    width = x - spacing
    placed = [scale(translate(s, -width / 2, -0.5), cap * stretch, cap, origin=(0, 0)) for s in shapes]
    return [p.simplify(cap * 0.004) for s in placed for p in getattr(s, "geoms", [s])]
