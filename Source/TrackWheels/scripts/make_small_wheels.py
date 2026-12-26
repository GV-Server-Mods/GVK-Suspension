"""Make the small-grid track wheel swap models from the large ones (Docs/design/track-wheel-swap.md, "Small grid").

    python Source/TrackWheels/scripts/make_small_wheels.py            (from the repo root)

Each model and every LOD it lists is scaled 0.2 (a small cell is 0.5 m, a large one 2.5 m) into
Content/Models/Small<name>.mwm with shift_mwm.py. Keen's small suspensions and Wheel 1x1 are 0.2 copies of the
large ones, but his small tires attach at their own point, so each size's mesh also moves along the axle until its
`wheel` dummy sits on the small tire's (the game hangs a wheel on that dummy). The mesh keeps its place against the
dummy, so the grooves sit where a 0.2 copy of the large track line puts them. The Wheel 1x1 rollers are a plain
0.2 copy: Keen's small Wheel 1x1 is one.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "..", "..", "..", "Content", "Models")
K = 0.2
# `wheel` dummy y of the large GVK track wheels (= Keen's large tires) and of Keen's small tires
# (Models\Cubes\{Large,Small}\WheelSuspension<size>.mwm, read with se-dev-blender mwm_dummies.py)
LARGE = {"1x1": -1.901, "2x2": -1.129, "3x3": -1.711, "5x5": -4.071}
SMALL = {"1x1": -0.308, "2x2": -0.231, "3x3": -0.348, "5x5": -0.936}

JOBS = []
for size in LARGE:
    dy = round(SMALL[size] - K * LARGE[size], 4)
    JOBS += [("TankWheel%s" % size, dy), ("TankWheel%s_BS2" % size, dy),
             ("TankWheelDouble%s" % size, dy), ("TankWheelDouble%s_BS1" % size, dy)]
JOBS += [("TankWheelBlock1x1_Wheel1x1", 0.0), ("TankWheelBlock1x1_Wheel1x1_BS2", 0.0),
         ("TankWheelBlockDouble1x1_Wheel1x1", 0.0), ("TankWheelBlockDouble1x1_Wheel1x1_BS1", 0.0)]


def lods(name):
    """LOD files a model lists (Models\\X_LOD1 ...), by file name."""
    sys.path.insert(0, HERE)
    import shift_mwm, struct
    b = open(os.path.join(MODELS, name + ".mwm"), "rb").read()
    p = shift_mwm.rstr(b, 0)[1]                       # header, then its strings, then the tag index
    nh = struct.unpack_from("<i", b, p)[0]; p += 4
    for _ in range(nh):
        p = shift_mwm.rstr(b, p)[1]
    index = {}
    n = struct.unpack_from("<i", b, p)[0]; p += 4
    for _ in range(n):
        t, p = shift_mwm.rstr(b, p)
        index[t] = struct.unpack_from("<i", b, p)[0]; p += 4
    if "LODs" not in index:
        return []
    body = shift_mwm.rstr(b, index["LODs"])[1]
    n = struct.unpack_from("<i", b, body)[0]
    q, out = body + 4, []
    for _ in range(n):
        q += 4
        path, q = shift_mwm.rstr(b, q)
        q = shift_mwm.rstr(b, q)[1]
        out.append(path.replace("\\", "/").split("/")[-1])
    return out


for name, dy in JOBS:
    for part in [name] + lods(name):
        src = os.path.join(MODELS, part + ".mwm")
        dst = os.path.join(MODELS, "Small" + part + ".mwm")
        subprocess.run([sys.executable, os.path.join(HERE, "shift_mwm.py"), src, dst, "0", str(dy), "0",
                        "--scale", str(K), "--rename", "Models\\TankWheel=Models\\SmallTankWheel"], check=True)
