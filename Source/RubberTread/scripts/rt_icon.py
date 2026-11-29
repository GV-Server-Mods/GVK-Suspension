# Track builder icon for the Rubber Track: five links on a 3x3 curve, transparent background.
# blender -b RubberTrack.blend --python rt_icon.py -- <out.png>
import bpy, sys, math, mathutils
a = sys.argv[sys.argv.index('--') + 1:]
out = a[0]
# optional: sun tilt from vertical, sun heading, sun energy, camera direction x y z
SX, SZ, SE, DX, DY, DZ = [float(v) for v in a[1:7]] if len(a) >= 7 else (40, 35, 7.0, 0.75, -0.9, 0.85)
FILL = float(a[7]) if len(a) >= 8 else 0.9   # world light strength
src = bpy.data.objects['RubberTrack']
sc = bpy.data.scenes.new('Icon')
bpy.context.window_manager.windows[0].scene = sc if bpy.context.window_manager.windows else None
# Pitch 0.90 m and the 3x3 style's thickness (SegmentScale Y 0.80 in TankTracks.ini, Blender Z here), 2026-11-23
P, Rw, TH = 0.90, 3.3, 0.80
links = []
for i in range(-2, 3):
    c = bpy.data.objects.new('icon_link%d' % i, src.data)
    c.scale = (1, 1, TH)
    t = i * P / Rw
    c.rotation_euler = (-t, 0, 0); c.location = (0, Rw * math.sin(t), Rw * math.cos(t) - Rw)
    sc.collection.objects.link(c); links.append(c)
for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try: sc.render.engine = eng; break
    except TypeError: pass
sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = 512
sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (0.5, 0.52, 0.55, 1); bg.inputs[1].default_value = FILL
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = SE
sun.rotation_euler = (math.radians(SX), math.radians(-15), math.radians(SZ)); sc.collection.objects.link(sun)
cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
dv = mathutils.Vector((DX, DY, DZ)).normalized()
mw = lambda o: mathutils.Matrix.Translation(o.location) @ o.rotation_euler.to_matrix().to_4x4() @ mathutils.Matrix.Diagonal((*o.scale, 1))
pts = [mw(o) @ v.co for o in links for v in o.data.vertices]
lo = mathutils.Vector([min(p[i] for p in pts) for i in range(3)]); hi = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
c = (lo + hi) / 2
cam.location = c + dv * 30; fwd = -dv; up = mathutils.Vector((0, 0, 1))
right = fwd.cross(up).normalized(); upv = right.cross(fwd).normalized()
cam.rotation_euler = mathutils.Matrix((right, upv, -fwd)).transposed().to_euler()
cd.type = 'ORTHO'; cd.clip_end = 100
# fit: project points on the camera plane
xs = [(p - c).dot(right) for p in pts]; ys = [(p - c).dot(upv) for p in pts]
cd.ortho_scale = max(max(xs) - min(xs), max(ys) - min(ys)) * 1.06
cam.location += right * (max(xs) + min(xs)) / 2 + upv * (max(ys) + min(ys)) / 2
sc.render.filepath = out
with bpy.context.temp_override(scene=sc):
    bpy.ops.render.render(write_still=True, scene=sc.name)
print('ICON', out)
