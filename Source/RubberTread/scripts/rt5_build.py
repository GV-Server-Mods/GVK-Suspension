# Rubber Track 5x5 (GVK_RubberTrack_Large 5x5 styles): every model level from the s2 draft, SEUT scenes, renders.
# blender -b --python rt5_build.py -- <blend_out> <png_prefix> <mod Content dir>
# History and decisions: GVK_Suspension Docs/design/gvk-treads.md, "Rubber track (T6)".
# Owner, 2026-11-22: "5x5 needs a custom read with some more details"; direction "Finer rubber lugs".
import bpy, bmesh, sys, math, mathutils, os
a = sys.argv[sys.argv.index('--') + 1:]
BLEND, PNG, CONTENT = a[0], a[1], a[2]
MATLIB = r'C:\SE_Assets\Materials\Materials.blend'

S = 1.39                      # Y/Z scale from the 3x3 link: lug 0.793 -> 1.10 m long, 0.30 -> 0.42 m thick
P = 1.10; h = P / 2           # the lug
PIV = 1.25                    # pivot gap: the lug's 1.10 m spaced out 13.5% (owner pick "B", 2026-11-23: "spaced apart a
                              # little more"); the noses still overlap. A band spacing lugs 1.45 m apart was built
                              # 2026-11-22 and reverted 2026-11-23 (it hid the side steps).
ZT = 0.42; ZC = 0.31; ZL = -0.35   # ZC: construction top, 0.11 m lower, no notches
ZA = 0.03 * S
D = 0.169 * S                 # nose past the pitch end (3x3: 0.13 x 1.3)
SET = 0.104 * S               # crown setback (3x3: 0.08 x 1.3)
yb = -h + SET
W = 4.258                     # half width: 8.52 m, 1.28 m past the 5.96 m rubber (owner: overhang stays)
CROWN, CORNER, LIPIN, RIM = 4.05, 3.03, 3.215, 3.205
E, ST = 0.01, 0.115 * S
TAPER = 0.02                  # side inset at the nose tip: about 3°, 8 mm at the joint (5x5 vertices round to ~4 mm)
ETAPER = 0.03                 # inner faces: inset at the nose tip (was a flat 1 cm in the nose)
XK, ZK = 3.84, 0.20 - 0.25 * (0.20 + 0.27)   # knob: crown edge halfway in to the notch wall, shoulder bottom a quarter down the side (owner, 2026-11-23)
X, Y = W + 0.5, h + D + 0.5

work = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
with bpy.data.libraries.load(MATLIB, link=True) as (src, dst):
    dst.materials = ['RubberWheels', 'RubberWheelsScratched', 'RubberDry']
MAT = bpy.data.materials['RubberWheels']    # owner pick, 2026-11-23 (was RubberScratched)
# Keen's tire split (owner pick "M2", 2026-11-23): tops and underside, bevel faces, walls. As rt_build.py rubber_split().
SPLIT = [bpy.data.materials[m] for m in ('RubberWheels', 'RubberWheelsScratched', 'RubberDry')]


def solid(name, lo, hi):
    bm = bmesh.new()
    L = [bm.verts.new(p) for p in lo]; H = [bm.verts.new(p) for p in hi]
    bm.faces.new(L); bm.faces.new(H[::-1])
    n = len(lo)
    for i in range(n): bm.faces.new((L[i], L[(i + 1) % n], H[(i + 1) % n], H[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); work.collection.objects.link(o); return o


def boolean(target, tool, op):
    m = target.modifiers.new('b', 'BOOLEAN'); m.operation = op; m.object = tool; m.solver = 'EXACT'
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier='b')
    me = tool.data; bpy.data.objects.remove(tool)
    if me.users == 0: bpy.data.meshes.remove(me)


def section(zt):
    # The shoulder ends at the corner-notch floor height, 0.20 (was 0.24), so the knob corners connect.
    right = [(CROWN, zt), (W, 0.20), (W, -0.27), (W - 0.08, ZL), (LIPIN + 0.075, ZL), (LIPIN, -0.27), (LIPIN, -0.08), (CORNER, 0.0)]
    return right + [(-x, z) for x, z in reversed(right)]


def sec(B, o, e, u=0.0, kn=0.0):
    out = []
    for x, z in B:
        ax = abs(x); s = 1 if x >= 0 else -1
        if ax >= CROWN - 0.01:
            if kn and abs(ax - CROWN) < 1e-6: ax -= kn * (ax - XK)                 # knob crown edge, moved in
            elif kn and abs(ax - W) < 1e-6 and abs(z - 0.20) < 1e-6: z -= kn * (z - ZK)   # knob shoulder, lower
            elif kn > 0 and abs(ax - W) < 1e-6 and abs(z - (-0.27)) < 1e-6: z += kn * (0.20 - ZK)   # knob bottom chamfer, as tall
            elif kn > 0 and abs(ax - (W - 0.08)) < 1e-6 and abs(z - ZL) < 1e-6: ax -= kn * (0.20 - ZK)   # as the shoulder drop and 45 degrees
            out.append((s * (ax - o), z))
        elif abs(z) < 1e-6 and ax <= CORNER: out.append((s * (ax + e), z + u))
        else: out.append((s * (ax + e), z + (e if z > ZL + 1e-6 else 0)))
    return out


def loft(name, B, stations):
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z)) for x, z in sec(B, o, e, u, kn)] for y, o, e, u, kn in stations]
    bm.faces.new(rings[0]); bm.faces.new(rings[-1][::-1])
    n = len(B)
    for r, q in zip(rings, rings[1:]):
        for i in range(n): bm.faces.new((r[i], r[(i + 1) % n], q[(i + 1) % n], q[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); work.collection.objects.link(o); return o


def cutter(name, lo, hi, planes):
    """Convex solid: the box lo..hi, keeping the side (p - co) . n <= 0 of every (co, n) plane."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = mathutils.Vector([lo[i] + (v.co[i] + 0.5) * (hi[i] - lo[i]) for i in range(3)])
    for co, n in planes:
        r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=n, clear_outer=True)
        bmesh.ops.holes_fill(bm, edges=[e for e in r['geom_cut'] if isinstance(e, bmesh.types.BMEdge)], sides=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); work.collection.objects.link(o); return o


def knob_corner(body, xc, yt, zt, xs, zm, xi, zb, r0, r1, sx, sy):
    """Owner mockup, 2026-11-23: the middle knob's corner at a corner notch is one sloped facet from the crown
    corner (xc, yt, zt) down to the side step (xs, r0, zm) and (xi, r1) at floor height, so the corners connect."""
    a = mathutils.Vector((xc, yt, zt)); m = mathutils.Vector((xs, -r0, zm)); c = mathutils.Vector((xi, -r1, zb))
    n2 = (m - a).cross(c - a)                                   # points into the knob
    n1 = mathutils.Vector((1, 0, 0)).cross(c - a)               # back wall normal, towards the knob
    f = lambda v: mathutils.Vector((v[0] * sx, v[1] * sy, v[2]))
    # The back-wall bound sits 3 cm into the notch (air) and the bottom at the floor height, so no cutter face
    # lies on an existing face (coplanar faces left slivers).
    planes = [(f(a), f(n2)), (f(a - n1.normalized() * 0.03), -f(n1)), (f((0, -r1, 0)), f((0, -1, 0)))]  # and no cut past the step at r1
    lo, hi = (xc - 0.3, -r1 - 0.1, zm - 0.03), (xs + 0.5, yt + 0.05, zt + 0.1)
    box = [f(lo), f(hi)]
    boolean(body, cutter('knob', [min(p[i] for p in box) for i in range(3)], [max(p[i] for p in box) for i in range(3)], planes), 'DIFFERENCE')


def notch(zt, x_in_top, x_out_top, x_in_bot, x_out_bot, reach_top, reach_bot, depth):
    zb, ztop = zt - depth, zt + 0.10
    k = (ztop - zb) / depth
    at = lambda vt, vb: vb + (vt - vb) * k
    # Floor tilts 2° up toward the link end, so two neighbours' notch floors line up only on a reverse bend, never straight or round a wheel.
    ze = zb + math.tan(math.radians(2)) * (0.8 + reach_bot)
    xw = lambda vt, vb: vb + (vb - vt) * (zb - ze) / depth     # each wall's x at ze, so the walls stay flat
    lo = [(xw(x_in_top, x_in_bot), yb - 0.8, ze), (xw(x_out_top, x_out_bot), yb - 0.8, ze), (x_out_bot, yb + reach_bot, zb), (x_in_bot, yb + reach_bot, zb)]
    xi, xo, r = at(x_in_top, x_in_bot), at(x_out_top, x_out_bot), at(reach_top, reach_bot)
    return lo, [(xi, yb - 0.8, ztop), (xo, yb - 0.8, ztop), (xo, yb + r, ztop), (xi, yb + r, ztop)]


def uv_box(o, scale=0.5):
    """As rt_build.py: box projection with y and z inside one tile, since Keen's rubber textures do not tile.
    Across the width each half of the link is one tile, stretched 2.15x (0.2325 UV per metre, about the small
    link's 2x), so the only wrap is one seam down the center (owner, 2026-11-23: "do a seam at the center on the
    5x5"; a mirror at each tile edge, tried first, read as a mirrored pattern down the track)."""
    sx = 0.99 / W                           # x = -W..W onto 0.01..1.99: the wrap at x = 0
    bm = bmesh.new(); bm.from_mesh(o.data)
    uv = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            c = l.vert.co; ux = c.x * sx + 1.0
            a, b = (c.y * scale + 0.5, c.z * scale + 0.5) if ax == 0 else (ux, c.z * scale + 0.5) if ax == 1 else (ux, c.y * scale + 0.5)
            l[uv].uv = (b, -a)   # turned 90 degrees to match Keen's tires, as rt_build.py
    bm.to_mesh(o.data); bm.free()


# Pockets in metres, 1.39x the 3x3 pocket (top 0.71 m wide, 0.10 m deep): two per side, the inner one
# on the back edge and the outer one on the front edge, so they stagger into two rows.
# s2 (owner, 2026-11-22: "Yes, deeper lugs"): 0.22 m deep (was 0.14), half the link, and reaching further in.
# The back slope is the corner notches' back wall: top edge RT in from the crown edge, bottom at the side step's end
# (r1) at floor height, about 48 degrees (owner, 2026-11-23: "Can we do a similar treatment to the large track making
# the notch backs and slopes line up?", after the small link's; was 0.40 at the top, 0.20 at the floor).
PW_T, PW_B, RT, PD = 1.05, 0.56, 0.25, 0.22
# Inner pair moved in from 0.95 m (owner, 2026-11-22: "those two new inner notches you made, can you move them a
# little closer to center?").
POCKETS = [(0.75, -1), (2.20, 1)]            # (center x, back -1 / front +1)


def bevel_limits(bm, width, xin):
    """As rt_build.py: the bevel width per edge, {edge: metres}."""
    def axis(e): return (e.verts[1].co - e.verts[0].co).normalized()
    lim = {}
    for e in bm.edges:
        if len(e.link_faces) != 2 or e.calc_face_angle(0) <= math.radians(30): continue
        # top and outer sides only: the underside and inner lips stay sharp (hidden, and the bevel threw a sliver
        # out where the lip edge kinks up into the nose's 1 cm ramp)
        if all(abs(v.co.x) < xin and v.co.z < 0.02 for v in e.verts): continue
        L, p0, d = width, e.verts[0].co, axis(e)
        for v in e.verts:
            for e2 in v.link_edges:
                if e2 is e: continue
                s = d.cross(axis(e2)).length          # sine of the angle: the bevel slides width / sin along e2
                if s > 0.045: L = min(L, 0.45 * e2.calc_length() * s)
        for fc in e.link_faces:
            for v in fc.verts:
                if v in e.verts: continue
                q = v.co - p0; t = q.dot(d); off = (q - d * t).length
                # only vertices beside the edge: one on its own line, or past its ends, is no depth limit
                if off > 1e-3 and -width < t < e.calc_length() + width: L = min(L, 0.45 * off)
        lim[e] = L
    # A cut splits a top edge into straight pieces; the whole run takes its narrowest piece's width, so the
    # chamfer runs unbroken (owner, 2026-11-23: some top edges had none, as each piece took its neighbour's
    # end for a zero-depth face).
    seen = set()
    for e in lim:
        if e in seen: continue
        run, stack = [], [e]; seen.add(e)
        while stack:
            x = stack.pop(); run.append(x); dx = axis(x)
            for v in x.verts:
                for e2 in v.link_edges:
                    if e2 in lim and e2 not in seen and dx.cross(axis(e2)).length < 0.045:
                        seen.add(e2); stack.append(e2)
        m = min(lim[x] for x in run)
        for x in run: lim[x] = m
    return lim


def simple_bevel(body, width, seg=3, xin=LIPIN + 0.08):
    """As rt_build.py: one round bevel on every edge sharper than 30 degrees, clamped (owner, 2026-11-23: "a simple
    bevel and some shade smoothing to match the vanilla tire rubber"; was pick "C", two tiers, which did not show)."""
    # Blender's clamp shrinks the whole bevel to fit the tightest spot (it left pick C a few mm wide), so each edge
    # gets its own limit instead: 45% of every edge it meets and of its faces' depth away from it.
    src = body.data
    bm = bmesh.new(); bm.from_mesh(src); bm.edges.ensure_lookup_table()
    lims = {e.index: w for e, w in bevel_limits(bm, width, xin).items()}
    segs = {e.index: (e.verts[0].co.copy(), e.verts[1].co.copy()) for e in bm.edges}
    bm.free()
    # As rt_build.py: the edges within 10 cm of a folded-over sliver lose their bevel and it runs again.
    for attempt in range(6):
        me = src.copy(); body.data = me
        bm = bmesh.new(); bm.from_mesh(me)
        bw = bm.edges.layers.float.get('bevel_weight_edge') or bm.edges.layers.float.new('bevel_weight_edge')
        for e in bm.edges: e[bw] = lims.get(e.index, 0.0) / width
        bm.to_mesh(me); bm.free()
        bv = body.modifiers.new('bev', 'BEVEL'); bv.width = width; bv.segments = seg; bv.limit_method = 'WEIGHT'
        bv.use_clamp_overlap = False; bv.face_strength_mode = 'FSTR_ALL'   # original faces strong, bevel faces weak (for the normals)
        bv.material = 1                              # bevel faces on slot 1, RubberWheelsScratched (rubber_split)
        bpy.ops.object.modifier_apply(modifier='bev')
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
        # Where several bevels meet, the modifier leaves a few big faces bent by mm (underside, pocket floors); split
        # them along their own vertices so the exporter's triangles stay on the face and never lie on a neighbour's.
        # Concave faces split into convex pieces first, as rt_build.py (the planar split folded one over).
        bmesh.ops.connect_verts_concave(bm, faces=bm.faces[:])
        bmesh.ops.connect_verts_nonplanar(bm, angle_limit=math.radians(0.5), faces=bm.faces[:])
        bad = folds(bm)
        bm.to_mesh(me); bm.free()
        if not bad: break
        for i, ab in segs.items():
            if i in lims and any(near(c, *ab) for c in bad): lims[i] = 0.0
    else:
        print('WARNING', body.name, 'still has', len(bad), 'folded faces after the bevel')
    name = src.name
    for m in [m for m in bpy.data.meshes if m.users == 0]: bpy.data.meshes.remove(m)
    me.name = name
    if 'bevel_weight_edge' in me.attributes: me.attributes.remove(me.attributes['bevel_weight_edge'])


def near(c, a, b, r=0.1):
    """True when point c lies within r of segment a-b."""
    d = b - a; t = max(0.0, min(1.0, (c - a).dot(d) / max(d.length_squared, 1e-12)))
    return (a + d * t - c).length < r


def folds(bm):
    """As rt_build.py: centres of faces folded over against their edge neighbours."""
    out = []
    for f in bm.faces:
        s = mathutils.Vector()
        for e in f.edges:
            for x in e.link_faces:
                if x is not f: s += x.normal * x.calc_area()
        if s.length > 1e-12 and f.normal.dot(s.normalized()) < -0.2: out.append(f.calc_center_median().copy())
    return out


def rubber_split(body):
    """As rt_build.py: RubberWheels on the tops and underside, RubberWheelsScratched on the bevel faces (slot 1),
    RubberDry on the walls (any other face steeper than about 53 degrees); unused slots dropped."""
    me = body.data
    idx = [2 if f.material_index == 0 and abs(f.normal.z) < 0.6 else f.material_index for f in me.polygons]
    used = sorted(set(idx))
    me.materials.clear()                     # also resets every face to slot 0, so the indices are set after
    for i in used: me.materials.append(SPLIT[i])
    remap = {old: new for new, old in enumerate(used)}
    for f, i in zip(me.polygons, idx): f.material_index = remap[i]


def build(name, zt=ZT, steps=True, notches=True, bevel=0.04, horn=True, pockets=None):
    # notches: the corner notches; pockets: the middle pockets (same as notches unless given)
    pockets = notches if pockets is None else pockets
    A =[(-h - D, ZA), (-h, ZL), (h, ZL), (h + D, ZA), (h - SET, zt), (-h + SET, zt)]
    body = solid(name, [(-X, y, z) for y, z in A], [(X, y, z) for y, z in A])
    r0 = 0.154 * S * 1.3; r1 = r0 + ST / 1.3
    # Sides flush, then one face angled in from the step (r1) to TAPER at the nose tip, so links that overlap on
    # a curve never share a face (owner, 2026-11-23; was a 2 cm step in at the pitch end).
    o0 = ST * steps
    on = lambda y: o0 + TAPER * (y - r1) / (h + D - r1)
    # Inner faces (lip walls, underside) angle in the same way, so they never share a face on a curve either.
    en = lambda y: ETAPER * (y - r1) / (h + D - r1)
    # kn < 0 lifts the side's top corner in the nose at twice the notch floor's rise, so the floor (tilted up toward
    # the end) meets the flat side wall, not a sliver of the shoulder. The notch cuts that corner away.
    nk = lambda y: -2 * math.tan(math.radians(2)) * (y - r1) / (0.20 - ZK) if notches else 0
    # u: underside, 1 cm up in the nose, then rising 2° to the tip: at the 1.25 m pitch the two neighbours' noses
    # overlap under each other, and flat they lay in one plane (0.77 m² per joint, 2026-11-23).
    uY = E + math.tan(math.radians(2)) * (Y - (h + .02))
    nose = [(-Y, on(Y), en(Y), uY, nk(Y)), (-(h + .02), on(h + .02), en(h + .02), E, nk(h + .02)), (-h, on(h), en(h), 0, nk(h))]
    mid = [(-r1, ST, 0, 0, 0), (-r0, 0, 0, 0, 1), (r0, 0, 0, 0, 1), (r1, ST, 0, 0, 0)] if steps else [(-r1, 0, 0, 0, 0), (r1, 0, 0, 0, 0)]
    st = nose + mid + [(-y, o, e, u, k) for y, o, e, u, k in reversed(nose)]
    boolean(body, loft(name + '_xsec', section(zt), st), 'INTERSECT')
    if pockets:
        for cx, side in POCKETS:
            for sx in (1, -1):
                lo, hi = notch(zt, cx - PW_T / 2, cx + PW_T / 2, cx - PW_B / 2, cx + PW_B / 2, RT, -r1 - yb, PD)
                f = lambda p: (p[0] * sx, -p[1] if side > 0 else p[1], p[2])
                boolean(body, solid('pocket', [f(p) for p in lo], [f(p) for p in hi]), 'DIFFERENCE')
    if notches:
        for sx in (1, -1):
            for sy in (1, -1):
                # back wall from the crown down to the side step's end (r1) at floor height (owner mockup, 2026-11-23)
                lo, hi = notch(zt, CROWN - 0.42, W + 0.7, CROWN - 0.21, W + 0.7, RT, -r1 - yb, PD)
                # The inner wall leans 5 cm per metre along the link (pivot at its bottom corner at r1): the two
                # neighbours' notches overlap by 16 cm along the link, and flat walls there lay on one plane (z-fighting).
                sk = lambda p: (p[0] - 0.05 * (p[1] + r1), p[1], p[2])  # this way they line up only on a reverse bend, not round a wheel
                lo, hi = [sk(lo[0]), lo[1], lo[2], sk(lo[3])], [sk(hi[0]), hi[1], hi[2], sk(hi[3])]
                f = lambda p: (p[0] * sx, p[1] * sy, p[2])
                boolean(body, solid('corner', [f(p) for p in lo], [f(p) for p in hi]), 'DIFFERENCE')
                if steps: knob_corner(body, XK, yb + 0.25, zt, W, ZK, W - ST, zt - PD, r0, r1, sx, sy)
    if horn:
        # Tip at the round 1 5x5 horn's radius (4.405 m from the axle) with the link halfway (inner face 5.334 m)
        q = ((-1, -1), (1, -1), (1, 1), (-1, 1))
        boolean(body, solid('horn', [(x * 0.30, y * 0.26, -0.93) for x, y in q], [(x * 0.43, y * 0.34, 0.02) for x, y in q]), 'UNION')
    bm = bmesh.new(); bm.from_mesh(body.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1), verts=bm.verts, edges=bm.edges)
    bad = sum(1 for e in bm.edges if not e.is_manifold)
    bm.to_mesh(body.data); bm.free()
    for o in list(work.objects): o.select_set(False)
    bpy.context.view_layer.objects.active = body; body.select_set(True)
    body.data.materials.append(SPLIT[0]); body.data.materials.append(SPLIT[1])   # the bevel needs slot 1
    if bevel:
        simple_bevel(body, bevel)
    # Beveled: smooth across the bevel (its steps turn 22.5 degrees at most); the weighted normals keep the flat faces flat.
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(60 if bevel else 30))
    wn = body.modifiers.new('wn', 'WEIGHTED_NORMAL'); wn.mode = 'FACE_AREA'; wn.keep_sharp = True; wn.weight = 100
    wn.use_face_influence = bool(bevel)   # flat faces keep their own normal, only the bevels round off
    bpy.ops.object.modifier_apply(modifier='wn')
    body.select_set(False)
    uv_box(body)
    rubber_split(body)
    V = [v.co for v in body.data.vertices]
    print('LEVEL', name, 'verts', len(V), 'nonmanifold', bad, 'size', [round(max(v[i] for v in V) - min(v[i] for v in V), 3) for i in range(3)],
          'materials', [m.name for m in body.data.materials])
    return body


LV = {
    'RubberTrack5x5': build('RubberTrack5x5'),
    'RubberTrack5x5_LOD1': build('RubberTrack5x5_LOD1', bevel=0),
    # LOD2 keeps the middle pockets (owner, 2026-11-23: "I want the middle notches to stay visible on one more LOD")
    'RubberTrack5x5_LOD2': build('RubberTrack5x5_LOD2', notches=False, pockets=True, bevel=0),
    'RubberTrack5x5_LOD3': build('RubberTrack5x5_LOD3', notches=False, steps=False, bevel=0),
    'RubberTrack5x5_Construction': build('RubberTrack5x5_Construction', zt=ZC, notches=False),
    'RubberTrack5x5_Construction_LOD1': build('RubberTrack5x5_Construction_LOD1', zt=ZC, notches=False, bevel=0),
    'RubberTrack5x5_Construction_LOD2': build('RubberTrack5x5_Construction_LOD2', zt=ZC, notches=False, steps=False, bevel=0),
}


def empties(root, suffix):
    out = []
    for nm, y in (('track_pivot1', PIV / 2), ('track_pivot2', -PIV / 2)):
        e = bpy.data.objects.new(nm + suffix, None); e.empty_display_type = 'SPHERE'; e.empty_display_size = 0.05
        e.location = (0, y, 0); out.append(e)   # height 0: Tank Tracks ignores it and logs a notice otherwise
    c = bpy.data.objects.new('track_collider' + suffix, None); c.empty_display_type = 'CUBE'; c.empty_display_size = 1.0
    c.location = (0, 0, ZT / 2); c.scale = (W, PIV / 2, ZT / 2); out.append(c)   # Tank Tracks reads scale as half extents
    for e in out:
        work.collection.objects.link(e); e.parent = root
    return out


EMP = empties(LV['RubberTrack5x5'], '') + empties(LV['RubberTrack5x5_Construction'], '.c')

# review renders: LOD row and construction row (workbench), copies removed before saving
sc = work
sc.render.resolution_x, sc.render.resolution_y = 1600, 700
cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
sc.render.engine = 'BLENDER_WORKBENCH'
s = sc.display.shading; s.light = 'STUDIO'; s.color_type = 'SINGLE'; s.single_color = (0.33, 0.33, 0.35)
s.show_cavity = True; s.cavity_type = 'BOTH'; s.show_object_outline = True
temp = []


def inst(src, loc):
    c = bpy.data.objects.new(src.name + '_i', src.data); c.location = loc; sc.collection.objects.link(c); temp.append(c); return c


def shoot(name, objs, dv, dist=2.0):
    for o in sc.objects:
        if o.type == 'MESH': o.hide_render = o not in objs
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
    lo = mathutils.Vector([min(p[i] for p in pts) for i in range(3)]); hi = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
    c = (lo + hi) / 2; R = (hi - lo).length
    dv = mathutils.Vector(dv).normalized(); up = mathutils.Vector((0, 0, 1))
    cam.location = c + dv * R * dist; fwd = -dv
    right = fwd.cross(up).normalized(); upv = right.cross(fwd).normalized()
    cam.rotation_euler = mathutils.Matrix((right, upv, -fwd)).transposed().to_euler()
    cd.lens = 50; cd.clip_end = 2000
    sc.render.filepath = PNG + '_' + name + '.png'; bpy.ops.render.render(write_still=True)


shoot('lods', [inst(LV[n], (0, i * 2.2, 0)) for i, n in enumerate(
    ('RubberTrack5x5', 'RubberTrack5x5_LOD1', 'RubberTrack5x5_LOD2', 'RubberTrack5x5_LOD3'))], (0.35, -0.6, 0.8))
shoot('construction', [inst(LV[n], (0, i * 2.2, 0)) for i, n in enumerate(
    ('RubberTrack5x5', 'RubberTrack5x5_Construction', 'RubberTrack5x5_Construction_LOD1', 'RubberTrack5x5_Construction_LOD2'))], (0.35, -0.6, 0.8))
for o in temp + [cam]:
    bpy.data.objects.remove(o)


# SEUT scenes (needs SEUT: run without --factory-startup)
def seut_scene(name, levels):
    s = bpy.data.scenes.new(name)
    s.seut.sceneType = 'mainScene'; s.seut.subtypeId = name; s.seut.gridScale = 'large'
    s = bpy.data.scenes[name]
    with bpy.context.temp_override(scene=s, view_layer=s.view_layers[0]):
        print('RECREATE', name, bpy.ops.scene.recreate_collections())
    cols = {c.name.split(' (')[0]: c for c in s.collection.children_recursive}
    for idx, (obj, dist) in enumerate(levels):
        col = cols['Main' if idx == 0 else 'LOD%d' % idx]
        for o in [obj] + list(obj.children):
            col.objects.link(o)
            if o.name in work.collection.objects: work.collection.objects.unlink(o)
        if dist: col.seut.lod_distance = dist
    s.seut.export_exportPath = os.path.join(CONTENT, 'Models')
    if hasattr(s.seut, 'mod_path'): s.seut.mod_path = CONTENT
    s.seut.export_sbc_type = 'none'; s.seut.export_largeGrid = True; s.seut.export_smallGrid = False
    print('SCENE', s.name, [(c.name, len(c.objects)) for c in s.collection.children_recursive])


# LOD distances: Keen's Wheel5x5 tire, 20 / 60 / 120 m (owner, 2026-11-23: "make the lod distances a little more
# aggressive to compensate, maybe something like what the keen tires use?"; was 30 / 80 / 200, twice the small
# link's old pick, construction 40 / 120)
seut_scene('RubberTrack5x5', [(LV['RubberTrack5x5'], 0), (LV['RubberTrack5x5_LOD1'], 20),
                              (LV['RubberTrack5x5_LOD2'], 60), (LV['RubberTrack5x5_LOD3'], 120)])
seut_scene('RubberTrack5x5_Construction', [(LV['RubberTrack5x5_Construction'], 0),
                                           (LV['RubberTrack5x5_Construction_LOD1'], 20),
                                           (LV['RubberTrack5x5_Construction_LOD2'], 60)])
print('LEFT IN WORK', [o.name for o in work.collection.objects])
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print('SAVED', BLEND)
