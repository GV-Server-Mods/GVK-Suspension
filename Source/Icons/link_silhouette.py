# blender -b Source/KharakTread/KharakTread.blend --python Source/Icons/link_silhouette.py -- <out_dir>
# Renders one Kharak Tread link for the track badge (track_badge.py): white, studio-lit, black outline, three-quarter
# orthographic view, transparent background. Doesn't save the .blend.
import sys, math
import bpy, mathutils

out = sys.argv[sys.argv.index("--") + 1]
root = bpy.data.objects["KharakTread"]
parts = [root] + [c for c in root.children_recursive]
dg = bpy.context.evaluated_depsgraph_get()
sc = bpy.data.scenes.new("Badge")
for p in parts:
    if p.type != "MESH":
        continue
    me = bpy.data.meshes.new_from_object(p.evaluated_get(dg))
    o = bpy.data.objects.new(p.name + "_b", me)
    o.matrix_world = p.matrix_world.copy()
    sc.collection.objects.link(o)
objs = list(sc.collection.objects)
pts = [o.matrix_world @ mathutils.Vector(c) for o in objs for c in o.bound_box]
lo = mathutils.Vector([min(p[i] for p in pts) for i in range(3)])
hi = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
mid, size = (lo + hi) / 2, hi - lo
print("BOUNDS", tuple(round(v, 3) for v in size))
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "FLAT"
sc.display.shading.color_type = "SINGLE"
sc.display.shading.single_color = (1, 1, 1)
sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = 512
sc.view_settings.view_transform = "Standard"
cam_data = bpy.data.cameras.new("C")
cam_data.type = "ORTHO"
cam = bpy.data.objects.new("C", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
sc.display.shading.light = "STUDIO"
sc.display.shading.show_object_outline = True
sc.display.shading.object_outline_color = (0, 0, 0)
sc.display.shading.show_cavity = True
sc.display.shading.cavity_type = "BOTH"
sc.display.shading.cavity_ridge_factor = 0
sc.display.shading.cavity_valley_factor = 2
sc.display.shading.curvature_valley_factor = 2
views = {"three_quarter": (-0.9, 0.5)}   # camera yaw about Z, pitch down from horizontal (radians)
for name, (yaw, pitch) in views.items():
    d = mathutils.Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    cam.location = mid + d * (max(size) * 3)
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam_data.ortho_scale = max(size) * 1.1
    cam_data.clip_end = max(size) * 10
    sc.render.filepath = "%s\\link_%s.png" % (out, name)
    bpy.ops.render.render(write_still=True, scene=sc.name)
