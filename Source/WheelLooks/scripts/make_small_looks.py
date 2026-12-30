"""Shrink exported wheel looks to small-grid size (Docs/design/wheel-look-picker.md, "Small grid").

    python Source/WheelLooks/scripts/make_small_looks.py <folder of the build.py --small .blend files> [size ...]

Reads <folder>/Content/Models/SmallWheel*.mwm, which build.py --small and the exporter made at five times the size,
and writes each copy to Content/Models with shift_mwm.py, shrunk to the diameter of Keen's small tire (a little under
0.2 of the large one, except the 5x5). The mesh also moves along the axle until its `wheel` dummy sits on the small
tire's.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SHIFT = ROOT / "Source" / "TrackWheels" / "scripts" / "shift_mwm.py"
# radius of Keen's small tires over its large ones, metres
SCALE = {"1x1": 0.2535 / 1.286, "2x2": 0.505 / 2.567, "3x3": 0.7575 / 3.85, "5x5": 1.2655 / 6.335, "7x7": 0.2}
# height of the `wheel` dummy, metres: as built (SMALL in build.py) and on Keen's small tires; the 7x7 is the mod's own size
BUILT = {"1x1": -1.566, "2x2": -1.175, "3x3": -1.772, "5x5": -4.657, "7x7": -5.0}
SMALL = {"1x1": -0.308, "2x2": -0.231, "3x3": -0.348, "5x5": -0.936, "7x7": -1.0}


def main() -> None:
    folder, sizes = Path(sys.argv[1]), sys.argv[2:] or list(SCALE)
    for source in sorted((folder / "Content" / "Models").glob("SmallWheel*.mwm")):
        size = re.search(r"\dx\d", source.name).group()
        if size not in sizes:
            continue
        move = round(SMALL[size] - SCALE[size] * BUILT[size], 4)
        subprocess.run([sys.executable, str(SHIFT), str(source), str(ROOT / "Content" / "Models" / source.name),
                        "0", str(move), "0", "--scale", str(SCALE[size])], check=True)
        print("SMALL", source.name)


main()
