"""Background Blender: stretch the top plate of a SEUT import of Keen's small short suspension (import_keen.py)
toward its DOWN end, as the large 5x5 Lifted Short (Source/LiftedShortSuspension5x5/design.md).

    blender -b <in.blend> --python lift_small.py -- <lift> <cut> <zp> <out.blend> [turn]

Keen's small models already have the DOWN end (the S-link's curve and the wire hook) at +y, the side the wheel
travels to (model +Z), so unlike the large 5x5 nothing is turned end for end (owner, 2026-12-04: "the down
direction should be extended further downward"). turn 180 turns the model end for end about the vertical first, as
the large Lifted Short (Source/LiftedShortCompact). Lift 0 only bakes and turns (for cutscan).
1. Drops the startup collection (Cube, Light, Camera) and bakes every object transform (and the turn) into its mesh.
2. In Main, the build stages and the LODs, every island that starts at or above z = zp (the plate stack: rails,
   oval, bumper, backplate; a decal goes with the surface nearest it) has the vertices past y = cut moved +lift
   along y (lift_stretch.py:
   tiling UVs refit, long decal strips get a band, other decal pieces move or stay whole). The S-link, the box
   under the plate and the base keep Keen's shape: the plate runs out past them.
3. Moves the wheel dummy +lift along y, with Keen's rotation and size.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
A = sys.argv[sys.argv.index("--") + 1:]
lift, cut, zp = (float(v) for v in A[:3])
out = A[3]
TURN = Matrix.Rotation(math.radians(float(A[4])), 4, 'Z') if len(A) > 4 else Matrix.Identity(4)
NS = {}
exec(open(os.path.join(HERE, "..", "..", "LiftedShortSuspension5x5", "lift_stretch.py")).read(), NS)

scn = next(s for s in bpy.data.scenes if s.seut.sceneType == 'mainScene')
for c in list(scn.collection.children):
    if c.name == "Collection":
        for o in list(c.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(c)

cols = [c for c in scn.collection.children_recursive if c.name.split(" (")[0] != "SEUT"]
objs = [o for c in cols for o in c.objects]
W = {o: TURN @ o.matrix_world for o in objs}
users = {}
for o in objs:
    if o.type == 'MESH':
        users.setdefault(o.data, set()).add(tuple(map(tuple, W[o])))
if any(len(v) > 1 for v in users.values()):
    raise SystemExit("a mesh is shared by objects with different transforms")
done = set()
for o in objs:                          # bake each world transform into its mesh, corner normals kept
    if o.type != 'MESH' or o.data in done:
        continue
    me = o.data; done.add(me)
    M = W[o]
    N = M.to_3x3().inverted().transposed()
    cn = [(N @ c.vector).normalized() for c in me.corner_normals]
    me.transform(M)
    me.normals_split_custom_set([tuple(v) for v in cn])
    me.update()


def depth(o):
    return 0 if o.parent is None else 1 + depth(o.parent)


for o in sorted(objs, key=depth):          # parents first, so each child's identity sticks
    if o.type == 'MESH':
        o.matrix_world = Matrix.Identity(4)
for o in objs:
    if o.type == 'EMPTY' and o.name.startswith("dummy_"):
        loc, rot, sc = W[o].decompose()
        o.matrix_world = Matrix.LocRotScale(loc + Vector((0, lift, 0)), rot, sc)
        print("DUMMY", o.name, tuple(round(v, 4) for v in o.matrix_world.translation))

DEC = ('Atlas', 'ButtonsAtlas', 'Decals', 'Paneling', 'TextAtlas')


def is_decal(isl):
    return all(m and m.startswith(DEC) for m in isl['mats'])


def surface_trees(c):
    """BVHs of the collection's non-decal islands that move (start at or above zp) and that stay."""
    groups = {True: ([], []), False: ([], [])}
    for o in c.objects:
        if o.type != 'MESH':
            continue
        me = o.data
        for isl in NS['island_info'](o, 'arm', None, None):
            if is_decal(isl):
                continue
            vs, fs = groups[isl['z0'] >= zp]
            idx = {}
            for f in isl['faces']:
                poly = []
                for v in me.polygons[f].vertices:
                    if v not in idx:
                        idx[v] = len(vs); vs.append(me.vertices[v].co.copy())
                    poly.append(idx[v])
                fs.append(poly)
    return {k: BVHTree.FromPolygons(vs, fs) if fs else None for k, (vs, fs) in groups.items()}


def make_pick(trees):
    """Plate islands move; a plate decal moves only when the surface it sits on moves too. By height alone, a decal on
    the large compact's body under the plate moved 2.7 m out into the air (2026-12-04)."""
    def dist(t, p):
        h = t.find_nearest(p) if t else (None,)
        return h[3] if h[0] is not None else 9e9

    def pick(isl):
        if isl['z0'] < zp:
            return False
        if not is_decal(isl):
            return True
        p =Vector(((isl['x0'] + isl['x1']) / 2, (isl['y0'] + isl['y1']) / 2, (isl['z0'] + isl['z1']) / 2))
        return dist(trees[True], p) < dist(trees[False], p)
    return pick


BW, BMIN = (0.006, 0.1) if scn.seut.gridScale == 'small' else (0.03, 0.5)
for c in cols:
    kind = c.name.split(" (")[0]
    if not lift or not (kind == "Main" or kind.startswith("BS") or kind.startswith("LOD")):
        continue
    pick = make_pick(surface_trees(c))
    for o in c.objects:
        if o.type != 'MESH':
            continue
        rep = NS['stretch'](o, cut, lift, mode='arm', sgn=+1, pick=pick, band_w=BW, zone=(-9, 9),
                            band_min=BMIN)
        print("STRETCH %-12s %-40s moved %5d band %s whole %s spread %d uvconf %s nmiss %d" % (
            kind, o.name, rep['moved'], rep['band'], rep['whole'], len(rep['spread']),
            rep['uv_conflict'], rep['normals_missing']))
bpy.ops.wm.save_as_mainfile(filepath=out)
print("saved", out)
