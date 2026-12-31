"""Build one SEUT main scene per GVK_Suspension icon: the suspension with its wheel placed at the suspension's
electric_motor dummy (wheel's "wheel*" dummy on it), linked SEUT vanilla materials, full colour (renderColorOverlay).
Left icons are the Right scene mirrored. Run in a background Blender 5.3 with SEUT enabled:
    blender.exe -b --python build_icon_scenes.py -- <json dir> <out.blend>
JSON files come from GVK_Settings tools/models/mwm_mesh.py (vanilla models: read the _LOD0 file).
Render each scene with se-dev-blender scripts/icon_render_bg.py <out.png> 128 Icon_<name>.
"""
import bpy, json, math, os, re, sys
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
JD, OUT = argv[0], argv[1]
LIB = os.environ.get("SEUT_MATERIALS", r"C:\SE_Assets\Materials\Materials.blend")
YAW = float(os.environ.get("YAW", "262"))   # 262 / ROLL 270 / PITCH 35 match Keen's WheelSuspension3x3Right icon
C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))      # mwm (+Y up, -Z forward) -> Blender (+Z up, +Y forward)

# icon file stem: (grid, suspension JSON, wheel JSON or None)
ICONS = {
    "3x3_Lifted_Suspension": ("large", "LG_3x3_Lifted_Suspension_ZANTULO", "WheelSuspension3x3_Large"),
    "5x5_Lifted_Suspension": ("large", "LG_5x5_Lifted_Suspension_ZANTULO", "WheelSuspension5x5_Large"),
    "1x1_Lifted_Suspension": ("small", "SG_3x3_Lifted_Suspension_ZANTULO", "WheelSuspension1x1_Small"),
    "3x3_Lifted_Offroad_Suspension": ("large", "LG_3x3_Lifted_Suspension_ZANTULO", "WheelSuspension3x3_Racing_Large"),
    "5x5_Lifted_Offroad_Suspension": ("large", "LG_5x5_Lifted_Suspension_ZANTULO", "WheelSuspension5x5_Racing_Large"),
    "1x1_Lifted_Offroad_Suspension": ("small", "SG_3x3_Lifted_Suspension_ZANTULO", "WheelSuspension1x1_Racing_Small"),
    "1x1_Lifted_Short_Track_Suspension": ("large", "LiftedMotorSuspensionCompact", "TankWheel1x1"),
    "2x2_Lifted_Short_Track_Suspension": ("large", "LiftedMotorSuspensionCompact", "TankWheel2x2"),
    "3x3_Lifted_Short_Track_Suspension": ("large", "LiftedMotorSuspensionCompact", "TankWheel3x3"),
    "5x5_Lifted_Short_Track_Suspension": ("large", "LiftedMotorSuspensionCompactLarge", "TankWheel5x5"),
    "WheelSuspension7x7": ("large", "MotorSuspensionLarge_Large", "WheelMonster7x7"),
    "WheelShortSuspension7x7": ("large", "MotorSuspensionCompactLarge", "WheelMonster7x7"),
    "TankTrackWheelBlock1x1": ("large", "TankWheelBlock1x1", None),
    "TankTrackWheelBlock3x3": ("large", "TankWheelBlock3x3", None),
    # round 2 (2026-11-22): Lifted Short, Offroad Lifted Short, Short Track and Keen's Short on his compact
    "1x1_Lifted_Short_Suspension": ("large", "LiftedMotorSuspensionCompact", "WheelSuspension1x1_Large"),
    "2x2_Lifted_Short_Suspension": ("large", "LiftedMotorSuspensionCompact", "WheelSuspension2x2_Large"),
    "3x3_Lifted_Short_Suspension": ("large", "LiftedMotorSuspensionCompact", "WheelSuspension3x3_Large"),
    "5x5_Lifted_Short_Suspension": ("large", "LiftedMotorSuspensionCompactLarge", "WheelSuspension5x5_Large"),
    "7x7_Lifted_Short_Suspension": ("large", "LiftedMotorSuspensionCompactLarge", "WheelMonster7x7"),
    "1x1_Lifted_Short_Offroad_Suspension": ("large", "LiftedMotorSuspensionCompact", "WheelSuspension1x1_Racing_Large"),
    "2x2_Lifted_Short_Offroad_Suspension": ("large", "LiftedMotorSuspensionCompact", "WheelSuspension2x2_Racing_Large"),
    "3x3_Lifted_Short_Offroad_Suspension": ("large", "LiftedMotorSuspensionCompact", "WheelSuspension3x3_Racing_Large"),
    "5x5_Lifted_Short_Offroad_Suspension": ("large", "LiftedMotorSuspensionCompactLarge", "WheelSuspension5x5_Racing_Large"),
    "1x1_Short_Track_Suspension": ("large", "MotorSuspensionCompact", "TankWheel1x1"),
    "2x2_Short_Track_Suspension": ("large", "MotorSuspensionCompact", "TankWheel2x2"),
    "3x3_Short_Track_Suspension": ("large", "MotorSuspensionCompact", "TankWheel3x3"),
    "5x5_Short_Track_Suspension": ("large", "MotorSuspensionCompactLarge", "TankWheel5x5"),
    "2x2_Short_Suspension": ("large", "MotorSuspensionCompact", "WheelSuspension2x2_Large"),
    "3x3_Short_Suspension": ("large", "MotorSuspensionCompact", "WheelSuspension3x3_Large"),
    "5x5_Short_Suspension": ("large", "MotorSuspensionCompactLarge", "WheelSuspension5x5_Large"),
    # large-grid Zantulo 1x1 and 2x2 ride on the 3x3 arm with their own tire
    "2x2_Lifted_Suspension": ("large", "LG_3x3_Lifted_Suspension_ZANTULO", "WheelSuspension2x2_Large"),
    "2x2_Lifted_Offroad_Suspension": ("large", "LG_3x3_Lifted_Suspension_ZANTULO", "WheelSuspension2x2_Racing_Large"),
    "LG_1x1_Lifted_Suspension": ("large", "LG_3x3_Lifted_Suspension_ZANTULO", "WheelSuspension1x1_Large"),
    "LG_1x1_Lifted_Offroad_Suspension": ("large", "LG_3x3_Lifted_Suspension_ZANTULO", "WheelSuspension1x1_Racing_Large"),
    # wheel only (no Left: one icon for both hands, as Keen's wheels)
    "RealTrackWheel1x1": ("large", "TankWheel1x1", None),
    "RealTrackWheel2x2": ("large", "TankWheel2x2", None),
    "RealTrackWheel3x3": ("large", "TankWheel3x3", None),
    "RealTrackWheel5x5": ("large", "TankWheel5x5", None),
    "Wheel7x7": ("large", "WheelMonster7x7", None),
}
if os.environ.get("ICONS_FILE"):   # a JSON {stem: [grid, suspension, wheel or null]} replaces the list above
    ICONS = {k: tuple(v) for k, v in json.load(open(os.environ["ICONS_FILE"])).items()}
ONLY = os.environ.get("ONLY")

def mkey(n):
    return re.sub(r"\.\d{3}$", "", n) if n else n

models = {}
for st, (_, s, w) in ICONS.items():
    for n in (s, w):
        if n and n not in models:
            models[n] = json.load(open(os.path.join(JD, n + ".json")))
need = {mkey(p["material"]) for d in models.values() for p in d["MeshParts"] if p["material"]}
with bpy.data.libraries.load(LIB, link=True) as (src, dst):
    dst.materials = [m for m in src.materials if m in need]
mats = {m.name: m for m in dst.materials if m}
print("linked", len(mats), "of", len(need), "missing", sorted(need - set(mats)))


def build_mesh(name, d):
    verts = [C @ Vector(v) for v in d["Vertices"]]
    nrm = [(C @ Vector(v)).normalized() for v in d["Normals"]]
    uv = d["TexCoords0"]
    me = bpy.data.meshes.new(name)
    faces, fmat, slots, seen = [], [], [], set()
    for p in d["MeshParts"]:
        key = mkey(p["material"]) or "NONE"
        if key not in slots:
            slots.append(key)
        si, ix = slots.index(key), p["indices"]
        for i in range(0, len(ix), 3):
            a, b, c = ix[i], ix[i + 1], ix[i + 2]
            k = tuple(sorted((a, b, c)))
            if a == b or b == c or a == c or k in seen:
                continue
            seen.add(k)
            if (verts[b] - verts[a]).cross(verts[c] - verts[a]).dot(nrm[a] + nrm[b] + nrm[c]) < 0:
                a, b = b, a
            faces.append((a, b, c)); fmat.append(si)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    for key in slots:
        m = mats.get(key)
        if m is None:
            m = bpy.data.materials.get("Fallback_" + key) or bpy.data.materials.new("Fallback_" + key)
            m.use_nodes = True
            next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.08, 0.08, 0.08, 1)
        me.materials.append(m)
    for poly, mi in zip(me.polygons, fmat):
        poly.material_index = mi
        poly.use_smooth = True
    uvl = me.uv_layers.new(name="UVMap")
    for loop in me.loops:
        u, v = uv[loop.vertex_index]
        uvl.data[loop.index].uv = (u, 1.0 - v)
    me.normals_split_custom_set_from_vertices([tuple(n) for n in nrm])
    me.validate(clean_customdata=False)
    return me


def dummy_mwm(d, prefix):
    for dm in d.get("Dummies", []):
        if dm["name"].lower().startswith(prefix):
            return Vector(dm["matrix"][12:15])
    raise KeyError(prefix)


def dummy_pos(d, prefix):
    return C @ dummy_mwm(d, prefix)


meshes = {n: build_mesh(n, d) for n, d in models.items()}
# Left = mirror image of the Right icon: reflect across the vertical plane facing the camera's right (SEUT camera
# yaw 45 degrees), so the lights stay where they are.
MIRROR = Matrix.Scale(-1, 4, Vector((math.cos(math.radians(45)), math.sin(math.radians(45)), 0)))
# Turn the block so the axle (mwm +Y, Blender +Z) lies along Blender +X: the wheel stands upright like Keen's icons.
# ROLL (about the axle) puts the wheel mount at the bottom of the icon, as Keen draws his compact: 270 puts the
# model's -Z down, 90 its +Z. Keen's suspensions centre the mount or put it toward -Z; the Zantulo and Lifted Short
# models put it about a third of their depth toward +Z, and 270 drew them upside down (owner, 2026-11-22).
def orient(d):
    roll = os.environ.get("ROLL")
    if roll is None:
        try:
            zs = [v[2] for v in d["Vertices"]]      # mount offset as a share of the model's depth (0.3+ on lifted)
            roll = 90 if dummy_mwm(d, "electric_motor")[2] > 0.1 * (max(zs) - min(zs)) else 270
        except KeyError:
            roll = 270
    return (Matrix.Rotation(math.radians(YAW), 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "Y")
            @ Matrix.Rotation(math.radians(float(roll)), 4, "Z"))

for st, (grid, s, w) in ICONS.items():
    for side, mirror in (("Right", False), ("Left", True)):
        if w is None and mirror:
            continue
        stem = st if w is None else (st + side if st.endswith("Suspension7x7") else st + "_" + side)
        if ONLY and not re.search(ONLY, stem):
            continue
        sc = bpy.data.scenes.new("Icon_" + stem)
        sc.seut.sceneType = "mainScene"
        sc.seut.subtypeId = "Icon_" + stem
        sc = bpy.data.scenes["Icon_" + stem]
        sc.seut.gridScale = grid
        col = bpy.data.collections.new("Main (%s)" % sc.seut.subtypeId)
        sc.collection.children.link(col)
        root = bpy.data.objects.new("Root_" + stem, None)
        col.objects.link(root)
        root.matrix_world = (MIRROR if mirror else Matrix()) @ orient(models[s])
        so = bpy.data.objects.new(s + "_" + stem, meshes[s]); col.objects.link(so); so.parent = root
        if w:
            off = dummy_pos(models[s], "electric_motor") - dummy_pos(models[w], "wheel")
            wo = bpy.data.objects.new(w + "_" + stem, meshes[w]); col.objects.link(wo); wo.parent = root
            wo.location = off
        wm = lambda o: root.matrix_world @ o.matrix_basis     # these scenes are not the context scene: no depsgraph
        pts = [wm(o) @ Vector(c) for o in col.objects if o.type == "MESH" for c in o.bound_box]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        r = (hi - lo).length / 2
        # SEUT's lights are sized for renderDistance 1 (energy x distance), so scale the model to fit the
        # distance-1 camera instead of moving the camera back, which darkens the render.
        k = float(os.environ.get("FIT", "3.4")) / r
        root.matrix_world = Matrix.Scale(k, 4) @ root.matrix_world
        pts = [wm(o) @ v.co for o in col.objects if o.type == "MESH" for v in o.data.vertices]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        sc.seut.renderColorOverlay = True
        sc.seut.renderResolution = 128
        sc.seut.render_output_type = "png"
        sc.seut.renderEmptyLocation = tuple((lo + hi) / 2)
        sc.seut.renderDistance = 1.0
        sc.seut.renderEmptyRotation = (math.radians(-float(os.environ.get("PITCH", "35"))), 0.0, math.radians(45))
        print("scene", sc.name, "radius %.2f" % r, "mount z %s" % (models[s].get("Dummies") and
              next((round(x["matrix"][14], 2) for x in models[s]["Dummies"] if x["name"].lower().startswith("electric_motor")), "-")))

for s in list(bpy.data.scenes):
    if not s.name.startswith("Icon_"):
        bpy.data.scenes.remove(s) if len(bpy.data.scenes) > 1 else None
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("saved", OUT, len(bpy.data.scenes), "scenes")
