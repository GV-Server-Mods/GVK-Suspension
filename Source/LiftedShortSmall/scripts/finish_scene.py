"""Background Blender: collision and export settings for a lifted small scene (after lift_small.py), then save.

    blender -b <file>.blend --python finish_scene.py -- <half span> <plate bottom z> <plate half width>

Half span: one number for a cube, or x,y,z in Blender axes (the large 1x1x2 compact: 1.25,2.5,1.25).

Collision is two boxes inside the bounding box, as the large 5x5: the base (full width, up to the plate) and the
plate (its width, up to the top). The plate past the block has none: collision outside the bounding box makes the
game fall back to cube collision. Exports for the scene's grid size only, no SBC (the definitions are hand written).
"""
import os
import sys

import bmesh
import bpy
from mathutils import Matrix

A = sys.argv[sys.argv.index("--") + 1:]
h = [float(v) for v in A[0].split(",")] if "," in A[0] else [float(A[0])] * 3
zp, w = float(A[1]), float(A[2])
ex, ey, e = (v - 0.001 for v in h)
scn = next(s for s in bpy.data.scenes if s.seut.sceneType == 'mainScene')
win = bpy.context.window or bpy.context.window_manager.windows[0]
win.scene = scn
col = next(c for c in scn.collection.children_recursive if c.name.startswith("Collision - Main"))
for o in list(col.objects):
    bpy.data.objects.remove(o, do_unlink=True)

for name, lo, hi in (("Collision_Base", (-ex, -ey, -e), (ex, ey, zp)), ("Collision_Arm", (-w, -ey, zp), (w, ey, e))):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = [(lo[i] + hi[i]) / 2 + v.co[i] * (hi[i] - lo[i]) for i in range(3)]
    bm.to_mesh(me); bm.free()
    me.uv_layers.new(name="UVMap")
    o = bpy.data.objects.new(name, me); col.objects.link(o)
    o.matrix_world = Matrix()
    with bpy.context.temp_override(window=win, scene=scn, view_layer=scn.view_layers[0], object=o,
                                   active_object=o, selected_objects=[o]):
        bpy.ops.rigidbody.object_add()
    o.rigid_body.collision_shape = 'BOX'
    print("COLL", name, lo, hi)

s = scn.seut
s.export_largeGrid = s.gridScale == 'large'
s.export_smallGrid = s.gridScale == 'small'
REPO = os.path.abspath(globals().get("__file__") or bpy.data.filepath).rpartition(os.sep + "Source" + os.sep)[0]
s.mod_path = os.path.join(REPO, "Content")
s.export_exportPath = os.path.join(REPO, "Content", "Models")
s.export_sbc_type = 'none'
s.export_deleteLooseFiles = True
print("LODS", [getattr(s, "export_lod%dDistance" % i) for i in (1, 2, 3)], s.export_bs_lodDistance)
bpy.ops.wm.save_mainfile()
print("saved")
