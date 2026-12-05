"""Background Blender: a new .blend with one SEUT main scene holding Keen's short suspension
(main, LODs, build stages and their LODs) through SEUT's Import Complete.

    blender -b --python import_keen.py -- <Keen model name> <SubtypeId> <bbox cells> <out.blend> [small|large]

Cells: one number for a cube, or x,y,z (Keen's large compact is 1,1,2). The grid defaults to small.

e.g. MotorSuspensionCompact SmallLiftedMotorSuspensionCompact 1 ...\\SmallLiftedCompact.blend
Keen's LOD distances are copied from his XML afterwards (Import Complete sets SEUT's 25/50/100).
"""
import contextlib
import io
import os
import re
import sys

import bpy

A = sys.argv[sys.argv.index("--") + 1:]
keen, subtype, cells, out = A[:4]
grid = A[4] if len(A) > 4 else 'small'
cells = [int(c) for c in cells.split(",")] if "," in cells else [int(cells)] * 3
SDK = os.path.join(r"C:\Program Files (x86)\Steam\steamapps\common\SpaceEngineersModSDK\OriginalContent\Models\Cubes",
                   grid)

win = bpy.context.window or bpy.context.window_manager.windows[0]
scn = bpy.context.scene
win.scene = scn
scn.seut.sceneType = 'mainScene'
scn.seut.gridScale = grid
area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
region = next(r for r in area.regions if r.type == 'WINDOW')


def ov():
    return bpy.context.temp_override(window=win, area=area, region=region, scene=scn, view_layer=scn.view_layers[0])


# clear the startup objects
for o in list(scn.collection.objects):
    bpy.data.objects.remove(o, do_unlink=True)
with ov():
    bpy.ops.scene.recreate_collections()

# make Main the active layer collection, then import
main = next(c for c in scn.collection.children_recursive if c.name.startswith("Main"))
def find_lc(lc):
    if lc.collection == main:
        return lc
    for ch in lc.children:
        r = find_lc(ch)
        if r:
            return r
scn.view_layers[0].active_layer_collection = find_lc(scn.view_layers[0].layer_collection)
buf = io.StringIO()
with ov(), contextlib.redirect_stdout(buf):
    getattr(bpy.ops.scene, 'import_complete')(filepath=os.path.join(SDK, keen + ".fbx"))
print("\n".join(l for l in buf.getvalue().splitlines() if "I0" in l or "E0" in l or "W0" in l)[-2000:])

scn = bpy.context.window.scene if bpy.context.window else scn
scn.seut.gridScale = grid
scn.seut.bBox_X, scn.seut.bBox_Y, scn.seut.bBox_Z = cells
with ov():
    scn.seut.subtypeId = subtype

# Keen's LOD distances from his XML
xml = open(os.path.join(SDK, keen + ".xml"), encoding="utf-8").read()
d = [float(x) for x in re.findall(r'<LOD Distance="([\d.]+)"', xml)]
print("Keen LOD distances", d)
for i, v in enumerate(d[:3]):
    setattr(scn.seut, "export_lod%dDistance" % (i + 1), int(v))
bs = open(os.path.join(SDK, keen + "Construction_1.xml"), encoding="utf-8").read()
bd = [float(x) for x in re.findall(r'<LOD Distance="([\d.]+)"', bs)]
print("Keen BS LOD distances", bd)
if bd:
    scn.seut.export_bs_lodDistance = int(bd[0])

for s in bpy.data.scenes:
    print("SCENE", s.name, s.seut.sceneType, s.seut.gridScale, s.seut.subtypeId)
    for c in s.collection.children_recursive:
        print("  COL", c.name, len(c.objects), [o.name for o in c.objects][:6])
os.makedirs(os.path.dirname(out), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=out)
print("saved", out)
