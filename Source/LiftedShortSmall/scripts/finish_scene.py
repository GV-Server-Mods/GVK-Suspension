"""Background Blender: collision and export settings for a lifted small scene (after lift_small.py), then save.

    blender -b <file>.blend --python finish_scene.py -- <half cell span> <plate bottom z> <plate half width>

Collision is two boxes inside the bounding box, as the large 5x5: the base (full width, up to the plate) and the
plate (its width, up to the top). The plate past the block has none: collision outside the bounding box makes the
game fall back to cube collision. Exports as a small block only, no SBC (the definitions are hand written).
"""
import sys

import bmesh
import bpy
from mathutils import Matrix

h, zp, w = (float(v) for v in sys.argv[sys.argv.index("--") + 1:][:3])
e = h - 0.001
scn = next(s for s in bpy.data.scenes if s.seut.sceneType == 'mainScene')
win = bpy.context.window or bpy.context.window_manager.windows[0]
win.scene = scn
col = next(c for c in scn.collection.children_recursive if c.name.startswith("Collision - Main"))
for o in list(col.objects):
    bpy.data.objects.remove(o, do_unlink=True)

for name, lo, hi in (("Collision_Base", (-e, -e, -e), (e, e, zp)), ("Collision_Arm", (-w, -e, zp), (w, e, e))):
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
s.export_largeGrid = False
s.export_smallGrid = True
s.mod_path = r"C:\Users\blayl\source\repos\MDK2 Mods\GVK_Suspension\Content"
s.export_exportPath = r"C:\Users\blayl\source\repos\MDK2 Mods\GVK_Suspension\Content\Models"
s.export_sbc_type = 'none'
s.export_deleteLooseFiles = True
print("LODS", [getattr(s, "export_lod%dDistance" % i) for i in (1, 2, 3)], s.export_bs_lodDistance)
bpy.ops.wm.save_mainfile()
print("saved")
