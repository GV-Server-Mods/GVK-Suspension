# Rubber Track (GVK_RubberTrack_Large): every model level from the s5 profiles, SEUT scenes, review renders.
# blender -b --python rt_build.py -- <blend_out> <png_prefix> <mod Content dir>
# Shape history and decisions: GVK_Suspension Docs/design/gvk-treads.md, "Rubber track (T6)".
import bpy, bmesh, sys, math, mathutils, os
a = sys.argv[sys.argv.index('--') + 1:]
BLEND, PNG, CONTENT = a[0], a[1], a[2]
MATLIB = r'C:\SE_Assets\Materials\Materials.blend'
RUBBERS = ['RubberScratched', 'RubberWheels', 'RubberWheelsScratched', 'RubberDry']
DEFAULT_MAT = 'RubberWheels'                # owner pick, 2026-11-23 (was RubberScratched)
BEVEL_MAT, WALL_MAT = 'RubberWheelsScratched', 'RubberDry'   # Keen's tire split (owner pick "M2", 2026-11-23)

P0, D, ZA, SET = 0.61, 0.13, 0.03, 0.08    # pitch before the stretch, nose past the end, nose tip height, crown setback
ZT0, ZL, W = 0.30, -0.25, 2.0              # crown top, lip bottom, half width
h = P0 / 2
yb = -h + SET                               # back crown edge
K = 1.3                                     # stretch along the track (owner, 2026-11-22)
P = 0.90                                    # pivot gap: the stretched lug's 0.793 m spaced out 13.5% (owner pick "B",
                                            # 2026-11-23: "spaced apart a little more"); the lug keeps its size, so the
                                            # noses still overlap. (A band spacing lugs 1.045 m apart was built
                                            # 2026-11-22 and reverted 2026-11-23: it hid the side steps.)
E, ST = 0.01, 0.115                         # nose inset (no z-fighting), side step depth
ETAPER = 0.02                               # inner faces: inset at the nose tip (was a flat 1 cm in the nose)
ZS, RK = 0.145, 0.138                       # side's top corner (= corner-notch floor) and the knob's half-top setback: the 5x5's
                                            # 0.20 and 0.25 at this link's scale, 1/1.39 (owner, 2026-11-23: "match the 5x5 more")
XK, ZK = 1.70, ZS - 0.25 * (ZS + 0.19)      # knob: crown edge halfway in to the notch wall, shoulder bottom a quarter down the side (owner, 2026-11-23)
TAPER = 0.013                              # side inset at the nose tip: about 3° after the stretch, 4 mm at the joint
X, Y = W + 0.5, h + D + 0.5

work = bpy.context.scene
work.name = 'Work'
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
with bpy.data.libraries.load(MATLIB, link=True) as (src, dst):
    dst.materials = [m for m in RUBBERS if m in src.materials]
MAT = {m.name: m for m in bpy.data.materials if m.name in RUBBERS}
print('MATS', sorted(MAT))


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
    # The shoulder ends at the corner-notch floor height, ZS (was 0.17, then 0.20), so the knob corners connect.
    right = [(1.85, zt), (W, ZS), (W, -0.19), (W - 0.06, ZL), (1.57, ZL), (1.51, -0.19), (1.51, -0.06), (1.45, 0.0)]
    return right + [(-x, z) for x, z in reversed(right)]


def sec(B, o, e, u=0.0, kn=0.0):
    """Section with the outer side (crown edge, shoulder, side, lip outer) moved in by o, inner faces by e."""
    out = []
    for x, z in B:
        ax = abs(x); s = 1 if x >= 0 else -1
        if ax >= 1.84:
            if kn and abs(ax - 1.85) < 1e-6: ax -= kn * (ax - XK)                 # knob crown edge, moved in
            elif kn and abs(ax - W) < 1e-6 and abs(z - ZS) < 1e-6: z -= kn * (z - ZK)   # knob shoulder, lower
            elif kn > 0 and abs(ax - W) < 1e-6 and abs(z - (-0.19)) < 1e-6: z += kn * (ZS - ZK)   # knob bottom chamfer, as tall
            elif kn > 0 and abs(ax - (W - 0.06)) < 1e-6 and abs(z - ZL) < 1e-6: ax -= kn * (ZS - ZK)   # as the shoulder drop and 45 degrees
            out.append((s * (ax - o), z))
        elif abs(z) < 1e-6 and ax <= 1.45: out.append((s * (ax + e), z + u))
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
    ze = zb + math.tan(math.radians(2)) * (0.6 + reach_bot)
    xw = lambda vt, vb: vb + (vb - vt) * (zb - ze) / depth     # each wall's x at ze, so the walls stay flat
    lo = [(xw(x_in_top, x_in_bot), yb - 0.6, ze), (xw(x_out_top, x_out_bot), yb - 0.6, ze), (x_out_bot, yb + reach_bot, zb), (x_in_bot, yb + reach_bot, zb)]
    xi, xo, r = at(x_in_top, x_in_bot), at(x_out_top, x_out_bot), at(reach_top, reach_bot)
    return lo, [(xi, yb - 0.6, ztop), (xo, yb - 0.6, ztop), (xo, yb + r, ztop), (xi, yb + r, ztop)]


def uv_box(o, scale=0.5):
    """Box projection, `scale` UV per metre along the track and up. Keen's rubber textures do not tile: each shows
    a hard line where it wraps (owner, 2026-11-23: "theres a texture seam right in the middle of both models").
    So y and z sit inside one tile (offset half a tile; the link is under one tile long and tall), and the width
    is stretched to one tile too (2x, 0.245 UV per metre), so the link has no wrap at all (owner, 2026-11-23: "Can
    you stretch it enough to not need a seam on the 3x3?"; a mirror at each tile edge, tried first, read as a
    mirrored pattern down the track once the texture was turned)."""
    sx = 0.49 / W                           # x = -W..W onto 0.01..0.99, clear of the wrap
    bm = bmesh.new(); bm.from_mesh(o.data)
    uv = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            c = l.vert.co; ux = c.x * sx + 0.5
            a, b = (c.y * scale + 0.5, c.z * scale + 0.5) if ax == 0 else (ux, c.z * scale + 0.5) if ax == 1 else (ux, c.y * scale + 0.5)
            # turned 90 degrees, so the texture's streaks run along the track as they run round Keen's tires
            # (owner, 2026-11-23: "rotate the rubber texture 90 degrees so it matches the direction of keen wheel rubber")
            l[uv].uv = (b, -a)
    bm.to_mesh(o.data); bm.free()


def bevel_limits(bm, width, xin):
    """The bevel width per edge, {edge: metres}: every edge sharper than 30 degrees on the top and outer sides,
    capped at 45% of each edge it meets (over the sine of their angle, as the bevel slides along it) and of its
    faces' depth away from it, so neighbouring bevels never overlap."""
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


def simple_bevel(body, width, seg=3, xin=1.575):
    """One round bevel on every edge sharper than 30 degrees, clamped so short steps and notches limit it locally
    (owner, 2026-11-23: "a simple bevel and some shade smoothing to match the vanilla tire rubber"; was pick "C",
    4.5 cm on long edges and 1.5 cm on the rest, which did not show)."""
    # Blender's clamp shrinks the whole bevel to fit the tightest spot (it left pick C a few mm wide), so each edge
    # gets its own limit instead: 45% of every edge it meets and of its faces' depth away from it.
    src = body.data
    bm = bmesh.new(); bm.from_mesh(src); bm.edges.ensure_lookup_table()
    lims = {e.index: w for e, w in bevel_limits(bm, width, xin).items()}
    segs = {e.index: (e.verts[0].co.copy(), e.verts[1].co.copy()) for e in bm.edges}
    bm.free()
    # A bevel can still fold a sliver of face over where several meet (a one-sided face in game; owner, 2026-11-23:
    # "a random angled 1 sided face"). The edges within 10 cm of a fold lose their bevel and it runs again (halving
    # them instead left more slivers). The finished links fold nowhere; only the construction corners need it.
    for attempt in range(6):
        me = src.copy(); body.data = me
        bm = bmesh.new(); bm.from_mesh(me)
        bw = bm.edges.layers.float.get('bevel_weight_edge') or bm.edges.layers.float.new('bevel_weight_edge')
        for e in bm.edges: e[bw] = lims.get(e.index, 0.0) / width
        bm.to_mesh(me); bm.free()
        bv = body.modifiers.new('bev', 'BEVEL'); bv.width = width; bv.segments = seg; bv.limit_method = 'WEIGHT'
        bv.use_clamp_overlap = False; bv.face_strength_mode = 'FSTR_ALL'   # original faces strong, bevel faces weak (for the normals)
        bv.material = 1                              # bevel faces on slot 1, BEVEL_MAT (rubber_split)
        bpy.ops.object.modifier_apply(modifier='bev')
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
        # Where several bevels meet, the modifier leaves a few big faces bent by mm (underside, pocket floors); split
        # them along their own vertices so the exporter's triangles stay on the face and never lie on a neighbour's.
        # Concave faces (the slope around the notches) are split into convex pieces first: the planar split can cut
        # one across its open side and fold a piece over.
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
    """Centres of faces folded over: the normal points against its edge neighbours' (area-weighted mean)."""
    out = []
    for f in bm.faces:
        s = mathutils.Vector()
        for e in f.edges:
            for x in e.link_faces:
                if x is not f: s += x.normal * x.calc_area()
        if s.length > 1e-12 and f.normal.dot(s.normalized()) < -0.2: out.append(f.calc_center_median().copy())
    return out


def rubber_split(body):
    """Keen's tire split (owner pick "M2", 2026-11-23: "all of the beveled edges to use the different worn scratched
    rubber like how keen's wheels do"): RubberWheels on the tops and underside, RubberWheelsScratched on the bevel
    faces (slot 1, set by the bevel modifier), RubberDry on the walls (any other face steeper than about 53 degrees).
    Unused slots are dropped, so the unbeveled levels carry two materials."""
    me = body.data
    idx = [2 if f.material_index == 0 and abs(f.normal.z) < 0.6 else f.material_index for f in me.polygons]
    used = sorted(set(idx))
    me.materials.clear()                     # also resets every face to slot 0, so the indices are set after
    for i in used: me.materials.append(MAT[(DEFAULT_MAT, BEVEL_MAT, WALL_MAT)[i]])
    remap = {old: new for new, old in enumerate(used)}
    for f, i in zip(me.polygons, idx): f.material_index = remap[i]


def build(name, zt=ZT0, steps=True, notches=True, bevel=0.03, horn=True, pockets=None):
    # notches: the corner notches; pockets: the two middle pockets (same as notches unless given)
    pockets = notches if pockets is None else pockets
    A =[(-h - D, ZA), (-h, ZL), (h, ZL), (h + D, ZA), (h - SET, zt), (-h + SET, zt)]
    body = solid(name, [(-X, y, z) for y, z in A], [(X, y, z) for y, z in A])
    r0, r1 = 0.154, 0.154 + ST / 1.3
    # Sides flush, then one face angled in from the step (r1) to TAPER at the nose tip, so links that overlap on
    # a curve never share a face (owner, 2026-11-23; was a 2 cm step in at the pitch end).
    o0 = ST * steps
    on = lambda y: o0 + TAPER * (y - r1) / (h + D - r1)
    # Inner faces (lip walls, underside) angle in the same way, so they never share a face on a curve either.
    en = lambda y: ETAPER * (y - r1) / (h + D - r1)
    # kn < 0 lifts the side's top corner in the nose at twice the notch floor's rise, so the floor (tilted up toward
    # the end) meets the flat side wall, not a sliver of the shoulder. The notch cuts that corner away.
    nk = lambda y: -2 * math.tan(math.radians(2)) * (y - r1) / (ZS - ZK) if notches else 0
    # u: underside, 1 cm up in the nose, then rising 2° (after the stretch) to the tip: at the 0.90 m pitch the two
    # neighbours' noses overlap under each other, and flat they lay in one plane (0.14 m² per joint, 2026-11-23).
    uY = E + K * math.tan(math.radians(2)) * (Y - (h + .02))
    nose = [(-Y, on(Y), en(Y), uY, nk(Y)), (-(h + .02), on(h + .02), en(h + .02), E, nk(h + .02)), (-h, on(h), en(h), 0, nk(h))]
    mid = [(-r1, ST, 0, 0, 0), (-r0, 0, 0, 0, 1), (r0, 0, 0, 0, 1), (r1, ST, 0, 0, 0)] if steps else [(-r1, 0, 0, 0, 0), (r1, 0, 0, 0, 0)]
    st = nose + mid + [(-y, o, e, u, k) for y, o, e, u, k in reversed(nose)]
    boolean(body, loft(name + '_xsec', section(zt), st), 'INTERSECT')
    if pockets:
        for sx in (1, -1):                       # middle pockets, back edge: as deep as the corner notches, 15.5 cm
            # (owner pick "N1", 2026-11-23; was 10 cm). 10 cm further in (was 0.65 to 1.36 at the top), and the back
            # slope is the corner notches' back wall: top edge at RK, bottom at the side step's end (r1), 45 degrees
            # (was 0.20 to 0.10) (owner, 2026-11-23: "move the two notches on the small link inward just a bit", "their
            # back slopes at the top to line up with the same sides end notch top", "make the notch slopes match the same end notch")
            lo, hi = notch(zt, 0.55, 1.26, 0.73, 1.12, RK, -r1 - yb, zt - ZS)
            f = lambda p: (p[0] * sx, p[1], p[2])
            boolean(body, solid('pocket', [f(p) for p in lo], [f(p) for p in hi]), 'DIFFERENCE')
    if notches:
        for sx in (1, -1):                       # corner notches, all four corners
            for sy in (1, -1):
                # back wall from the crown down to the side step's end (r1) at floor height (owner mockup, 2026-11-23)
                lo, hi = notch(zt, 1.55, W + 0.5, 1.70, W + 0.5, RK, -r1 - yb, zt - ZS)
                # The inner wall leans 6.5 cm per metre along the link before the stretch (5 cm after), pivot at its bottom
                # corner at r1: neighbours' notches overlap along the link, and flat walls there lay on one plane. This way
                # they line up only on a reverse bend, not round a wheel.
                sk = lambda p: (p[0] - 0.065 * (p[1] + r1), p[1], p[2])
                lo, hi = [sk(lo[0]), lo[1], lo[2], sk(lo[3])], [sk(hi[0]), hi[1], hi[2], sk(hi[3])]
                f = lambda p: (p[0] * sx, p[1] * sy, p[2])
                boolean(body, solid('corner', [f(p) for p in lo], [f(p) for p in hi]), 'DIFFERENCE')
                if steps: knob_corner(body, XK, yb + RK, zt, W, ZK, W - ST, ZS, r0, r1, sx, sy)
    for v in body.data.vertices: v.co.y *= K
    if horn:
        # Guide horn, the Kharak Tread's width and length, tapered. The link is 0.085 m thicker than the
        # Kharak Tread, and its outer face meets the ground at the same place, so its inner face sits 0.085 m
        # deeper over the wheel (inside the drawn tire, hidden by the link). The horn is that much shorter
        # (0.355 m, was 0.44) so it clears the groove floor as the Kharak Tread's does.
        q = ((-1, -1), (1, -1), (1, 1), (-1, 1))
        boolean(body, solid('horn', [(x * 0.14, y * 0.12, -0.355) for x, y in q], [(x * 0.20, y * 0.16, 0.02) for x, y in q]), 'UNION')
    bm = bmesh.new(); bm.from_mesh(body.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1), verts=bm.verts, edges=bm.edges)
    bad = sum(1 for e in bm.edges if not e.is_manifold)
    bm.to_mesh(body.data); bm.free()
    for o in list(work.objects): o.select_set(False)
    bpy.context.view_layer.objects.active = body; body.select_set(True)
    body.data.materials.append(MAT[DEFAULT_MAT]); body.data.materials.append(MAT[BEVEL_MAT])   # the bevel needs slot 1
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
    print('LEVEL', name, 'verts', len(body.data.vertices), 'faces', len(body.data.polygons), 'nonmanifold', bad,
          'materials', [m.name for m in body.data.materials])
    return body


LV = {
    'RubberTrack': build('RubberTrack'),
    'RubberTrack_LOD1': build('RubberTrack_LOD1', bevel=0),
    # LOD2 keeps the middle pockets (owner, 2026-11-23: "I want the middle notches to stay visible on one more LOD")
    'RubberTrack_LOD2': build('RubberTrack_LOD2', notches=False, pockets=True, bevel=0),
    'RubberTrack_LOD3': build('RubberTrack_LOD3', notches=False, steps=False, bevel=0),
    'RubberTrack_Construction': build('RubberTrack_Construction', zt=0.22, notches=False),
    'RubberTrack_Construction_LOD1': build('RubberTrack_Construction_LOD1', zt=0.22, notches=False, bevel=0),
    'RubberTrack_Construction_LOD2': build('RubberTrack_Construction_LOD2', zt=0.22, notches=False, steps=False, bevel=0),
}
V = [v.co for v in LV['RubberTrack'].data.vertices]
print('MAIN size', [round(max(v[i] for v in V) - min(v[i] for v in V), 3) for i in range(3)])


def empties(root, suffix):
    out = []
    for nm, y in (('track_pivot1', P / 2), ('track_pivot2', -P / 2)):
        e = bpy.data.objects.new(nm + suffix, None); e.empty_display_type = 'SPHERE'; e.empty_display_size = 0.05
        e.location = (0, y, 0); out.append(e)   # height 0: Tank Tracks ignores it and logs a notice otherwise
    c = bpy.data.objects.new('track_collider' + suffix, None); c.empty_display_type = 'CUBE'; c.empty_display_size = 1.0
    c.location = (0, 0, 0.15); c.scale = (W, P / 2, 0.15); out.append(c)
    for e in out:
        work.collection.objects.link(e); e.parent = root
    return out


EMP = empties(LV['RubberTrack'], '') + empties(LV['RubberTrack_Construction'], '.c')

# ---------------- review renders (copies only, removed before saving) ----------------
sc = work
sc.render.resolution_x, sc.render.resolution_y = 1400, 700
cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
temp = []


def dup(o, loc=(0, 0, 0), rot=(0, 0, 0), mat=None):
    c = o.copy()
    if mat: c.data = o.data.copy(); c.data.materials[0] = MAT[mat]
    c.location = loc; c.rotation_euler = rot; sc.collection.objects.link(c); temp.append(c); return c


def shoot(name, objs, dv, up=(0, 0, 1), ortho=False, k=1.05, dist=2.6):
    for x in sc.objects:
        if x.type == 'MESH': x.hide_render = x not in objs
    bpy.context.view_layer.update()
    pts = [x.matrix_world @ v.co for x in objs for v in x.data.vertices]
    lo = mathutils.Vector([min(p[i] for p in pts) for i in range(3)]); hi = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
    c = (lo + hi) / 2; R = (hi - lo).length
    dv = mathutils.Vector(dv).normalized(); up = mathutils.Vector(up)
    cam.location = c + dv * R * dist; fwd = -dv
    right = fwd.cross(up).normalized(); upv = right.cross(fwd).normalized()
    cam.rotation_euler = mathutils.Matrix((right, upv, -fwd)).transposed().to_euler()
    cd.type = 'ORTHO' if ortho else 'PERSP'; cd.ortho_scale = R * k; cd.lens = 50; cd.clip_end = 1000
    sc.render.filepath = PNG + '_' + name + '.png'; bpy.ops.render.render(write_still=True)


def workbench():
    sc.render.engine = 'BLENDER_WORKBENCH'
    s = sc.display.shading; s.light = 'STUDIO'; s.color_type = 'SINGLE'; s.single_color = (0.33, 0.33, 0.35)
    s.show_cavity = True; s.cavity_type = 'BOTH'; s.show_object_outline = True


workbench()
row = [dup(LV[n], (i * 4.8, 0, 0)) for i, n in enumerate(('RubberTrack', 'RubberTrack_LOD1', 'RubberTrack_LOD2', 'RubberTrack_LOD3'))]
shoot('lods', row, (0.5, -1, 0.8), dist=2.0)
row = [dup(LV['RubberTrack'], (0, 0, 0))] + [dup(LV[n], ((i + 1) * 4.8, 0, 0)) for i, n in enumerate(
    ('RubberTrack_Construction', 'RubberTrack_Construction_LOD1', 'RubberTrack_Construction_LOD2'))]
shoot('construction', row, (0.5, -1, 0.8), dist=2.0)

# material options: a bent run per material on a 3x3 wheel stand-in, EEVEE
for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try: sc.render.engine = eng; break
    except TypeError: pass
print('ENGINE', sc.render.engine)
world = bpy.data.worlds.new('w'); sc.world = world; world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (0.35, 0.37, 0.4, 1); bg.inputs[1].default_value = 1.4
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 6.0
sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(30)); sc.collection.objects.link(sun)
Rw = 3.3
wm = bpy.data.materials.new('wheel'); wm.use_nodes = True
next(n for n in wm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs[0].default_value = (0.25, 0.08, 0.05, 1)
def material_runs(tag, mats, uvf):
    """A bent run per material on a 3x3 wheel stand-in; uvf < 1 makes the texture bigger."""
    runs = []
    for j, m in enumerate(mats):
        ox = j * 5.5
        for i in range(-4, 5):
            t = i * P / Rw
            c = dup(LV['RubberTrack'], (ox, Rw * math.sin(t), Rw * math.cos(t) - Rw), (-t, 0, 0), mat=m)
            for d in c.data.uv_layers.active.data: d.uv = d.uv * uvf
            runs.append(c)
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=Rw, depth=2.80, location=(ox, 0, -Rw), rotation=(0, math.radians(90), 0))
        wo = bpy.context.active_object; wo.data.materials.append(wm); temp.append(wo); runs.append(wo)
    shoot(tag, runs, (0.35, -1, 0.75), dist=1.75)
    for o in runs: o.hide_render = True


material_runs('materials', [m for m in RUBBERS if m in MAT], 1.0)
# owner, 2026-11-22: "can you show me another round with those other textures scaled up?"
for f, tag in ((0.4, 'materials_x2_5'), (0.2, 'materials_x5')):
    material_runs(tag, ['RubberWheels', 'RubberWheelsScratched', 'RubberDry'], f)

# ---------------- SEUT scenes ----------------
for o in temp + [cam, sun]:
    me = o.data if o.type == 'MESH' else None
    bpy.data.objects.remove(o)
    if me is not None and me.users == 0: bpy.data.meshes.remove(me)


def seut_scene(name, levels, lods):
    s = bpy.data.scenes.new(name)
    s.seut.sceneType = 'mainScene'; s.seut.subtypeId = name; s.seut.gridScale = 'large'
    s = bpy.data.scenes[name]
    with bpy.context.temp_override(scene=s, view_layer=s.view_layers[0]):
        print('RECREATE', name, bpy.ops.scene.recreate_collections())
    cols = {c.name.split(' (')[0]: c for c in s.collection.children_recursive}
    for (kind, idx), (obj, dist) in levels.items():
        col = cols['Main' if kind == 'main' else 'LOD%d' % idx]
        for o in [obj] + list(obj.children):
            col.objects.link(o)
            if o.name in work.collection.objects: work.collection.objects.unlink(o)
        if dist: col.seut.lod_distance = dist
    s.seut.export_exportPath = os.path.join(CONTENT, 'Models')
    if hasattr(s.seut, 'mod_path'): s.seut.mod_path = CONTENT
    s.seut.export_sbc_type = 'none'; s.seut.export_largeGrid = True; s.seut.export_smallGrid = False
    print('SCENE', s.name, [(c.name, len(c.objects)) for c in s.collection.children_recursive])
    return s


# LOD distances 10 / 30 / 60 m (owner, 2026-11-23: "make the lod distances a little more aggressive to compensate,
# maybe something like what the keen tires use?", so Keen's Wheel1x1 5 / 20 / 60; then "5 is too close for LOD1, make
# that 10, then make LOD2 30"; was 15 / 40 / 100, construction 20 / 60)
seut_scene('RubberTrack', {('main', 0): (LV['RubberTrack'], 0), ('lod', 1): (LV['RubberTrack_LOD1'], 10),
                           ('lod', 2): (LV['RubberTrack_LOD2'], 30), ('lod', 3): (LV['RubberTrack_LOD3'], 60)}, None)
seut_scene('RubberTrack_Construction', {('main', 0): (LV['RubberTrack_Construction'], 0),
                                        ('lod', 1): (LV['RubberTrack_Construction_LOD1'], 10),
                                        ('lod', 2): (LV['RubberTrack_Construction_LOD2'], 30)}, None)
left = [o.name for o in work.collection.objects]
print('LEFT IN WORK', left)
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print('SAVED', BLEND)
