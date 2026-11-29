"""SEUT-style block icon rendered in a background Blender, so no preview window opens in the user's Blender.

Rebuilds SEUT's icon rig (seut_icon_render.setup_icon_render, SEUT 1.2.1) with the data API from the scene's saved
SEUT render settings (renderZoom, renderDistance, renderEmptyLocation/Rotation, renderColorOverlay,
renderResolution), renders only the Main collection, and writes a PNG. Convert it with SEUT's texconv preset:
    texconv.exe <png> -ft DDS -f BC7_UNORM_SRGB -pmalpha -srgb -y -o <dir>
Subparts are not instanced (same as SEUT's renderer). The saved .blend is read, never written.

    blender.exe -b <file.blend> --python icon_render_bg.py -- <out.png> [resolution] [SubtypeId]
"""
import bpy, sys, math, os
from mathutils import Euler

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
RES = int(argv[1]) if len(argv) > 1 else None
SUB = argv[2] if len(argv) > 2 else None
sc = next(s for s in bpy.data.scenes if s.seut.sceneType == "mainScene" and (SUB is None or s.seut.subtypeId == SUB))
s = sc.seut
for o_sc in [x for x in bpy.data.scenes if x != sc]:
    bpy.data.scenes.remove(o_sc)   # background renders use the file's active scene
d = s.renderDistance
MAIN = "Main (%s)" % s.subtypeId

col = bpy.data.collections.new("Render (icon bg)")
sc.collection.children.link(col)


def obj(name, data, loc, rot, parent):
    o = bpy.data.objects.new(name, data)
    col.objects.link(o)
    o.location, o.rotation_euler, o.parent = loc, Euler(rot), parent
    return o


empty = obj("Icon Render", None, tuple(s.renderEmptyLocation), tuple(s.renderEmptyRotation), None)
empty.scale = (d, d, d)
cam_data = bpy.data.cameras.new("ICON")
cam_data.lens = s.renderZoom
sc.camera = obj("ICON", cam_data, (0.0, -15.0, 0.0), (math.radians(90), 0, 0), empty)
for name, kind, loc, rot, e in (("Key Light", "POINT", (-12.5, -12.5, 5.0), (0, 0, 0), 7500.0),
                                 ("Fill Light", "POINT", (10.0, -10.0, -2.5), (0, 0, 0), 5000.0),
                                 ("Rim Light", "SPOT", (0.0, 15.0, 0.0), (math.radians(-90), 0, 0), 10000.0)):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = e * d
    ld.energy *= float(os.environ.get(name.split()[0].upper() + "_SCALE", "1"))   # KEY_SCALE, FILL_SCALE, RIM_SCALE
    if os.environ.get(name.split()[0].upper() + "_COLOR"):
        ld.color = tuple(map(float, os.environ[name.split()[0].upper() + "_COLOR"].split(",")))
    obj(name, ld, loc, rot, empty)


def walk(lc):
    """Exclude every layer collection except Main, its parents and the rig."""
    keep = lc.name in (MAIN, col.name) or any(c.name == MAIN for c in lc.collection.children_recursive)
    lc.exclude = not keep
    if keep and lc.name != MAIN:
        for c in lc.children:
            walk(c)


for c in sc.view_layers[0].layer_collection.children:
    walk(c)
for o in sc.collection.objects:
    o.hide_render = True

# SEUT's compositor tree, with a Composite node so write_still saves it
sc.use_nodes = True
t = sc.node_tree
t.nodes.clear()
N = lambda k: t.nodes.new(type=k)
rl, cc, bw, comb, rgb, mix, bc, comp = (N("CompositorNodeRLayers"), N("CompositorNodeColorCorrection"),
                                        N("CompositorNodeRGBToBW"), N("CompositorNodeCombineColor"),
                                        N("CompositorNodeRGB"), N("CompositorNodeMixRGB"),
                                        N("CompositorNodeBrightContrast"), N("CompositorNodeComposite"))
L = t.links.new
L(rl.outputs[0], cc.inputs[0])
L(cc.outputs[0], bw.inputs[0])
for i in range(3):
    L(bw.outputs[0], comb.inputs[i])
L(rl.outputs[1], comb.inputs[3])
L(comb.outputs[0], mix.inputs[1])
L(rgb.outputs[0], mix.inputs[2])
L(mix.outputs[0], bc.inputs[0])
L(bc.outputs[0], comp.inputs[0])
cc.midtones_gain, cc.shadows_gain = 2.0, 2.5
if os.environ.get("CC_GAINS"):      # GVK: SEUT's lift is tuned for the blue look; full colour wants less
    cc.midtones_gain, cc.shadows_gain = map(float, os.environ["CC_GAINS"].split(","))
rgb.outputs[0].default_value = (0.23074, 0.401978, 0.514918, 1)
mix.blend_type = "COLOR"
bc.inputs[1].default_value = bc.inputs[2].default_value = 0.35
if os.environ.get("BC"):
    bc.inputs[1].default_value, bc.inputs[2].default_value = map(float, os.environ["BC"].split(","))
for n in (rgb, bw, comb):
    n.mute = s.renderColorOverlay

# GVK: tone curve and white balance fitted to Keen's full-colour icons (display-space points, sRGB)
def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
TONE = os.environ.get("TONE", "")
WB = [float(x) for x in os.environ.get("WB", "1,1,1").split(",")]
if TONE or WB != [1, 1, 1]:
    cv = N("CompositorNodeCurveRGB")
    t.links.remove(bc.outputs[0].links[0])
    L(bc.outputs[0], cv.inputs[1]); L(cv.outputs[0], comp.inputs[0])
    m = cv.mapping
    m.clip_max_x = m.clip_max_y = 4.0; m.use_clip = False
    pts = [tuple(map(float, q.split(":"))) for q in TONE.split(",")] if TONE else [(0, 0), (1, 1)]
    c = m.curves[3]
    while len(c.points) < len(pts):
        c.points.new(0.5, 0.5)
    for cp, (x, y) in zip(c.points, sorted(pts)):
        cp.location = (_lin(x), _lin(y))
    for ch in range(3):        # white balance: a straight line through 0 with the channel's gain (linear)
        g = WB[ch] ** 2.2
        m.curves[ch].points[0].location = (0, 0); m.curves[ch].points[1].location = (1, g)
    m.extend = "EXTRAPOLATED"
    m.update()
r = sc.render
r.resolution_x = r.resolution_y = RES or s.renderResolution
r.resolution_percentage = 100
r.engine = "BLENDER_EEVEE_NEXT"
r.film_transparent = True
r.use_compositing = True
import os
sc.view_settings.view_transform = os.environ.get("VT", sc.view_settings.view_transform)
sc.view_settings.look = os.environ.get("LOOK", "None")
sc.view_settings.exposure = float(os.environ.get("EXPOSURE", "0"))
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGBA"
r.filepath = OUT
with bpy.context.temp_override(scene=sc):
    bpy.ops.render.render(write_still=True, scene=sc.name)
print("ICON", OUT, r.resolution_x, s.renderZoom, d, tuple(s.renderEmptyRotation), s.renderColorOverlay)
