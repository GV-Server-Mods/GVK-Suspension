"""Kharak Tread and Kharak Double Tread detail pass (Docs/design/gvk-treads.md, "Kharak Tread detail pass"), run in
KharakTread.blend:
    exec(open(r"...\\kt1_finish.py").read(), {"__name__": "__main__"})

1. Rubber as the Mk II's (kt2_r3_detail.py finish_rubber): Keen's tire split, a 2 cm flat chamfer on the top edges and
   outside upright corners (main model only), undersides deleted, Keen's shading rule, box UVs at 0.245 UV per metre
   with the streaks along the track. Pads 7.5 cm thick, so 2 cm instead of the Mk II's 3 cm; the narrowest top is the
   rib's, 6 cm.
2. A dark steel hinge rod, 9 cm across as the Mk II small link's, on the back pivot through the knuckles, ends inside
   the outer ones, no caps: 16 sides on the main and construction models, 8 on LOD1, 6 on LOD2, none on LOD3.
3. An underside slot along each link's front edge between its front notches, as deep as the rod's centre, so the rod
   of the link in front shows from below (owner, 2026-11-24, "Underside slot"). Its cutters sit in a collection SEUT
   does not export.
Re-runnable: the rubber step skips pads already finished (restore KharakTread_before_rubber.blend to redo it).
"""
import os
import bmesh
import bpy
from mathutils import Matrix, Vector

REPO = os.path.abspath(globals().get("__file__") or bpy.data.filepath).rpartition(os.sep + "Source" + os.sep)[0]
MK2 = os.path.join(REPO, "Source", "KharakTreadMk2", "scripts", "kt2_r3_detail.py")
PLATE_T = 0.14          # the plate's top, where the pads sit
BEVEL = 0.02
ROD_R = 0.045
HINGE_Y, HINGE_Z = 0.456, 0.093      # back pivot (track_pivot1)
FRONT_Y = HINGE_Y - 0.78             # the same hinge in the link behind's frame (0.78 m pitch)
SLOT_HALF = ROD_R + 0.007
CUTTERS = "Rod slot cutters (not exported)"

# per tread: level -> (plate, pads, rib, rod sides, slot, chamfer)
LEVELS = {}
for t, uv in (("KharakTread", "small"), ("KharakDoubleTread", "5x5")):
    pads = (lambda s: "KT_pads" + s, lambda s: "KT_rib" + s) if t == "KharakTread" else \
           (lambda s: "KharakDoubleTread" + s + "_pads", lambda s: "KharakDoubleTread" + s + "_rib")
    LEVELS[t] = (uv, [
        (t, pads[0](""), pads[1](""), 16, True, True),
        (t + "_LOD1", pads[0]("_LOD1"), pads[1]("_LOD1"), 8, True, False),
        (t + "_LOD2", pads[0]("_LOD2"), pads[1]("_LOD2"), 6, True, False),
        (t + "_LOD3", pads[0]("_LOD3"), pads[1]("_LOD3"), 0, False, False),
        (t + "_Construction", None, None, 16, True, False),
        (t + "_Construction_LOD1", None, None, 8, True, False),
        (t + "_Construction_LOD2", None, None, 6, True, False)])


def detail(uv):
    """Mk II's rubber and UV functions with this tread's values."""
    ns = {"__name__": "kt2_r3_detail_lib", "LINK": "small", "LEVEL": "main"}
    exec(open(MK2).read(), ns)
    ns["BEVEL"], ns["PLATE_T"], ns["LINK"] = BEVEL, PLATE_T, uv
    return ns


def spans(plate):
    """The knuckles' x spans, from the plate's faces behind the back pivot (a knuckle has vertices only at its ends)."""
    me = plate.data
    faces = []
    for p in me.polygons:
        co = [me.vertices[i].co for i in p.vertices]
        # faces of the barrels round the pivot: reaching well behind it, starting not far in front of it
        if max(c.y for c in co) > HINGE_Y + 0.05 and min(c.y for c in co) > HINGE_Y - 0.1:
            faces.append([min(c.x for c in co), max(c.x for c in co)])
    faces.sort()
    out = [faces[0]]
    for a, b in faces[1:]:
        if a > out[-1][1] + 0.005:
            out.append([a, b])
        else:
            out[-1][1] = max(out[-1][1], b)
    return out


def rubber(ns, name, chamfer):
    ob = bpy.data.objects.get(name) if name else None
    if ob is None or any(m and m.name == "RubberWheels" for m in ob.data.materials):
        return None
    if ob.data.users > 1:
        ob.data = ob.data.copy()              # the preview copies keep the old pads
    for m in list(ob.modifiers):
        ob.modifiers.remove(m)
    uvs = ob.data.uv_layers               # the old map ("Float2"), so the new one replaces it rather than sits beside it
    if uvs and "UVMap" not in uvs:
        uvs[0].name = "UVMap"
    ns["CHAMFERS"] = chamfer
    ns["finish_rubber"](ob)
    return ob


def rod(ns, plate, sides):
    old = bpy.data.objects.get(plate.name + "_rod")
    if old:
        me = old.data
        bpy.data.objects.remove(old)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    if not sides:
        return None
    k = spans(plate)
    x0, x1 = k[0][0] + 0.01, k[-1][1] - 0.01
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=sides, radius1=ROD_R, radius2=ROD_R, depth=x1 - x0)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(1.5707963, 3, "Y"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=((x0 + x1) / 2, HINGE_Y, HINGE_Z))
    me = bpy.data.meshes.new(plate.name + "_rod")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(ns["material"]("PaintedMetal_VeryDark"))
    ob = bpy.data.objects.new(plate.name + "_rod", me)
    for c in plate.users_collection:
        c.objects.link(ob)
    ob.parent = plate
    ns["smooth"](ob, 30)
    ns["uv_box"](ob, 0.5, 0.5)
    return ob


def slot(plate, scene, on):
    name = plate.name + "_slotcut"
    old = bpy.data.objects.get(name)
    if old:
        me = old.data
        bpy.data.objects.remove(old)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    if plate.modifiers.get("rod_slot"):
        plate.modifiers.remove(plate.modifiers["rod_slot"])
    if not on:
        return None
    col = bpy.data.collections.get(CUTTERS)
    if col is None:
        col = bpy.data.collections.new(CUTTERS)
    if col.name not in scene.collection.children:
        scene.collection.children.link(col)
    k = spans(plate)
    bm = bmesh.new()
    for (a0, a1), (b0, b1) in zip(k, k[1:]):        # each gap between knuckles: the front edge between notches
        g = bmesh.ops.create_cube(bm, size=1.0)
        for v in g["verts"]:
            v.co = Vector(((a1 + b0) / 2 + v.co.x * (b0 - a1), FRONT_Y + v.co.y * 2 * SLOT_HALF,
                           -0.01 + (v.co.z + 0.5) * (HINGE_Z + 0.01)))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    cut = bpy.data.objects.new(name, me)
    col.objects.link(cut)
    cut.hide_render = True
    cut.display_type = "WIRE"
    m = plate.modifiers.new("rod_slot", "BOOLEAN")
    m.operation, m.solver, m.object = "DIFFERENCE", "EXACT", cut
    wn = next((i for i, x in enumerate(plate.modifiers) if x.type == "WEIGHTED_NORMAL"), None)
    if wn is not None:            # before the weighted normals, so the slot's faces get them too
        with bpy.context.temp_override(object=plate, active_object=plate, selected_objects=[plate]):
            bpy.ops.object.modifier_move_to_index(modifier="rod_slot", index=wn)
    return cut


def run():
    report = []
    for tread, (uv, levels) in LEVELS.items():
        ns = detail(uv)
        for plate_name, pads, rib, sides, has_slot, chamfer in levels:
            plate = bpy.data.objects[plate_name]
            scene = next(s for s in bpy.data.scenes if plate.name in s.objects)
            bpy.context.window.scene = scene        # the modifier and shading operators need it in view
            done = [rubber(ns, n, chamfer) for n in (pads, rib)]
            r = rod(ns, plate, sides)
            slot(plate, scene, has_slot)
            report.append((plate_name, [o.name for o in done if o], r.name if r else None, has_slot))
    return report


if __name__ == "__main__":
    for line in run():
        print(line)
