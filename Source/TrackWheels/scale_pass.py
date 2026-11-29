# Track wheel scale pass (Rubber Track round 2, 2026-11-22): one rubber texel density on every size, and the
# 5x5 wheels' bolts at the 3x3's real size, more of them.
# blender -b TrackWheelStudy.blend --python scale_pass.py -- <out.blend>
# Owner, 2026-11-22: "the 5x5 wheel needs more bolts to help show its scale too"; "scale the texture UVs according
# to wheel size ... so that the texture looks the same size to the human eye on every wheel"; "I also want the
# regular paint texture to scale appropriately with the diffrent wheel sizes, not only the rubber".
import bpy, bmesh, sys, math, mathutils, collections
OUT = sys.argv[sys.argv.index('--') + 1]
# UV per metre: the 3x3 rubber, and the paint every size already has (area-weighted 0.136-0.140). Paint islands
# within 30% are left as they are (the 3x3 the owner was happy with has single faces at 0.09-0.12); only
# outliers, such as faces stretched with the 5x5, are corrected.
RUBBER_UV, PAINT_UV = 0.125, 0.137
TOLS = {RUBBER_UV: 0.12, PAINT_UV: 0.30}
PAINTS = ('PaintedMetal_Colorable', 'PaintedMetal_Darker', 'PaintedMetalScratched_Colorable')
SCENES = [s.name for s in bpy.data.scenes if s.name.startswith('TankWheel') and 'Lifted' not in s.name]


def level_objects(sc):
    for col in sc.collection.children_recursive:
        if col.name.startswith(('SEUT', 'Collision')): continue
        for o in col.objects:
            if o.type == 'MESH': yield col.name.split(' (')[0], o


# ---------------- 1. texel density, per UV island ----------------
def islands(me, mat_ids):
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    uv = bm.loops.layers.uv.active
    key = lambda l: (l.vert.index, round(l[uv].uv.x, 5), round(l[uv].uv.y, 5))
    faces = [f for f in bm.faces if f.material_index in mat_ids]
    by_vert = collections.defaultdict(list)
    for f in faces:
        for l in f.loops: by_vert[key(l)].append(f.index)
    seen, out = set(), []
    for f in faces:
        if f.index in seen: continue
        stack, comp = [f.index], []
        seen.add(f.index)
        while stack:
            i = stack.pop(); comp.append(i)
            for l in bm.faces[i].loops:
                for j in by_vert[key(l)]:
                    if j not in seen: seen.add(j); stack.append(j)
        out.append(comp)
    bm.free(); return out


def density_pass(o):
    me = o.data; uvl = me.uv_layers.active
    if not uvl or not o.material_slots: return []
    sx = o.matrix_world.to_scale()
    notes = []
    for target, names in ((RUBBER_UV, ('RubberWheels',)), (PAINT_UV, PAINTS)):
        ids = {i for i, s in enumerate(o.material_slots) if s.material and s.material.name in names}
        if not ids: continue
        for comp in islands(me, ids):
            wa = ua = 0.0; loops = []
            for fi in comp:
                p = me.polygons[fi]; li = list(p.loop_indices); loops += li
                ws = [mathutils.Vector([a * b for a, b in zip(me.vertices[me.loops[i].vertex_index].co, sx)]) for i in li]
                us = [uvl.data[i].uv.copy() for i in li]
                wa += sum((ws[0] - ws[k]).cross(ws[0] - ws[k + 1]).length / 2 for k in range(1, len(ws) - 1))
                ua += abs(sum((us[0] - us[k]).cross(us[0] - us[k + 1]) / 2 for k in range(1, len(us) - 1)))
            if wa < 1e-4 or ua <= 0: continue
            d = math.sqrt(ua / wa)
            if abs(d / target - 1) <= TOLS[target]: continue
            f = target / d
            c = sum((uvl.data[i].uv for i in loops), mathutils.Vector((0, 0))) / len(loops)
            for i in set(loops): uvl.data[i].uv = c + (uvl.data[i].uv - c) * f
            notes.append((names[0][:12], round(d, 3), round(f, 2), len(comp)))
    return notes


# ---------------- 2. 5x5 bolts from the 3x3 ----------------
def parts(o):
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
    seen, out = set(), []
    for f in bm.faces:
        if f.index in seen: continue
        stack, comp = [f], []; seen.add(f.index)
        while stack:
            g = stack.pop(); comp.append(g.index)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen: seen.add(h.index); stack.append(h)
        vs = {v.index for i in comp for v in bm.faces[i].verts}
        co = [bm.verts[i].co.copy() for i in vs]
        c = sum(co, mathutils.Vector()) / len(co)
        zs = [v.z for v in co]
        out.append(dict(faces=comp, n=len(comp), r=math.hypot(c.x, c.y), ang=math.atan2(c.y, c.x), z=c.z,
                        zlo=min(zs), zhi=max(zs), mat=o.material_slots[bm.faces[comp[0]].material_index].material.name))
    bm.free(); return out


def rings(o):
    """Small parts by ring and wheel face: {(ring r, face no.): {'nut': [...], 'seat': [...]}}. The rim ring
    has bolts on both faces of the wheel; faces are numbered from the lowest z up."""
    by_r = collections.defaultdict(list)
    for p in parts(o):
        if p['n'] > 12 or p['r'] < 0.3: continue
        kind = 'nut' if p['mat'].startswith('PaintedMetalScratched') else 'seat' if p['mat'] == 'PanelingColorable' else None
        if kind: p['kind'] = kind; by_r[round(p['r'], 1)].append(p)
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for r, ps in by_r.items():
        side, last = 0, None
        for p in sorted(ps, key=lambda p: p['z']):
            if last is not None and p['z'] - last > 0.15: side += 1
            last = p['z']; out[(r, side)][p['kind']].append(p)
    return out


def base(nut, seat):
    """The nut's z on the wheel surface: the end away from its seat (the seat is the cap decal)."""
    return nut['zlo'] if seat['z'] > nut['z'] else nut['zhi']


def loop_normals(me):
    return [tuple(round(x, 4) for x in n.vector) for n in me.corner_normals]


def delete_faces(o, idx):
    before = loop_normals(o.data); keep = set(range(len(o.data.polygons))) - set(idx)
    kept_loops = [l for fi in sorted(keep) for l in o.data.polygons[fi].loop_indices]
    ref = [before[l] for l in kept_loops]
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in idx], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(o.data); bm.free()
    after = loop_normals(o.data)
    bad = sum(1 for a, b in zip(ref, after) if max(abs(x - y) for x, y in zip(a, b)) > 0.01)
    return bad, len(ref) == len(after)


def template(src, faces):
    """A new object holding only the given faces of src (custom normals kept by bmesh)."""
    me = src.data.copy(); o = bpy.data.objects.new('tpl', me)
    bpy.context.scene.collection.objects.link(o)
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    keep = set(faces)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(me); bm.free(); return o


def rebolt(t5, t3, counts):
    r5, r3 = rings(t5), rings(t3)
    k5 = sorted(r5); k3 = sorted(r3)
    assert len(k5) == len(k3), (k5, k3)
    radii = sorted({r for r, s in k5}); assert len(radii) == len(counts), radii
    kill = [fi for k in k5 for kind in ('nut', 'seat') for p in r5[k][kind] for fi in p['faces']]
    plan = []
    for K5, K3 in zip(k5, k3):
        n = counts[radii.index(K5[0])]
        nut3 = min(r3[K3]['nut'], key=lambda p: abs(p['ang']))
        seat3 = min(r3[K3]['seat'], key=lambda p: abs(p['ang'] - nut3['ang']))
        nut5 = r5[K5]['nut'][0]
        seat5 = min(r5[K5]['seat'], key=lambda p: abs(p['ang'] - nut5['ang']))
        r5exact = sum(p['r'] for p in r5[K5]['nut']) / len(r5[K5]['nut'])
        dz = base(nut5, seat5) - base(nut3, seat3)
        plan.append((nut3, seat3, nut5, r5exact, dz, n, len(r5[K5]['nut']), K5))
    bad, same = delete_faces(t5, kill)
    copies = []
    for nut3, seat3, nut5, R, dz, n, old, K5 in plan:
        tpl = template(t3, nut3['faces'] + seat3['faces'])
        # move the 3x3 nut to the 5x5 ring radius at angle 0, its base on the 5x5 nut's base plane
        to0 = mathutils.Matrix.Rotation(-nut3['ang'], 4, 'Z')
        shift = mathutils.Matrix.Translation((R - nut3['r'], 0, dz))
        for k in range(n):
            rot = mathutils.Matrix.Rotation(nut5['ang'] + 2 * math.pi * k / n, 4, 'Z')
            c = bpy.data.objects.new('bolt', tpl.data); bpy.context.scene.collection.objects.link(c)
            c.matrix_world = t5.matrix_world @ rot @ shift @ to0
            copies.append(c)
        print('   ring r %.2f face %d: %d -> %d, 3x3 part from r %.2f, dz %.3f' % (R, K5[1], old, n, nut3['r'], dz))
        bpy.data.objects.remove(tpl)
    sc = bpy.context.scene
    if t5.name not in sc.collection.objects: sc.collection.objects.link(t5); linked = True
    else: linked = False
    with bpy.context.temp_override(active_object=t5, object=t5, selected_objects=[t5] + copies,
                                   selected_editable_objects=[t5] + copies):
        bpy.ops.object.join()
    if linked: sc.collection.objects.unlink(t5)
    for m in [m for m in bpy.data.meshes if m.users == 0]: bpy.data.meshes.remove(m)
    return bad, same


# 5x5 counts: the 3x3's 10 lug nuts and 8 rim bolts per wheel face times the circumference ratio (1.67), rounded
COUNTS = [16, 14]                     # inner ring (lug nuts, outer face only), rim bolts on each face
for s5, s3 in (('TankWheel5x5', 'TankWheel3x3'), ('TankWheelDouble5x5', 'TankWheel3x3')):
    L5 = dict(level_objects(bpy.data.scenes[s5])); L3 = dict(level_objects(bpy.data.scenes[s3]))
    for lv in ('Main', 'LOD1'):
        print('REBOLT', s5, lv, L5[lv].name, 'from', L3[lv].name)
        bad, same = rebolt(L5[lv], L3[lv], COUNTS)
        print('   kept-loop normals changed by the delete:', bad, 'counts match' if same else 'COUNT MISMATCH')
        print('   after', {r: {k: len(v) for k, v in d.items()} for r, d in rings(L5[lv]).items()}, 'cn', L5[lv].data.has_custom_normals)

for sn in SCENES:
    for lv, o in level_objects(bpy.data.scenes[sn]):
        n = density_pass(o)
        if n: print('UV', sn, lv, o.name, n[:6], '...' if len(n) > 6 else '')

bpy.ops.wm.save_as_mainfile(filepath=OUT, copy=True)
print('SAVED', OUT)
