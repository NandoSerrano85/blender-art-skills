import sys, math, time
import bpy, bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from collections import defaultdict
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
def obj(name, bm):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
def box(name, size, at):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(at) @ Matrix.Diagonal((*size, 1))); return obj(name, bm)
wall = box('thin_wall_0.8mm', (0.1, 0.0008, 0.1), (0, 0, 0.05))
okw = box('wall_2mm', (0.1, 0.002, 0.1), (1, 0, 0.05))
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((2, 0, 0.05)) @ Matrix.Diagonal((0.02, 0.02, 0.1, 1))); bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((2, 0, 0.105)) @ Matrix.Diagonal((0.1, 0.02, 0.01, 1))); tee = obj('T_shape', bm)
bm = bmesh.new(); bmesh.ops.create_cone(bm, segments=32, radius1=0.05, radius2=0.0, depth=0.1, cap_ends=True, matrix=Matrix.Translation((3, 0, 0.05))); cone = obj('cone_upright', bm)
bm = bmesh.new(); bmesh.ops.create_cone(bm, segments=32, radius1=0.0, radius2=0.05, depth=0.05, cap_ends=True, matrix=Matrix.Translation((4, 0, 0.025))); funnel = obj('cone_inverted_45deg', bm)
a = box('zf_a', (1, 1, 1), (6, 0, .5)); b = box('zf_b', (1, 1, 1), (6.4, 0, .5)); fl = box('floating', (.2, .2, .2), (8, 0, .3)); gr = box('ground', (20, 20, .1), (4, 0, -.05)); sit = box('resting', (.2, .2, .2), (9, 0, .1)); sunk = box('sunk', (.2, .2, .2), (10, 0, .05))
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
def world(o):
    bm = bmesh.new(); bm.from_object(o, dg); bm.transform(o.matrix_world); bm.normal_update(); bm.faces.ensure_lookup_table(); return bm
def print_checks(o, min_wall=0.0012, overhang_deg=45):
    bm = world(o); tree = BVHTree.FromBMesh(bm); zmin = min(v.co.z for v in bm.verts); thin = over = 0; a_over = 0.0; tmin = 1e9
    for f in bm.faces:
        c = f.calc_center_median(); loc, n, i, d = tree.ray_cast(c - f.normal * 1e-6, -f.normal)
        if d is not None: tmin = min(tmin, d); thin += d < min_wall
        down = f.normal.angle(Vector((0, 0, -1)))                     # 0 = faces straight down
        if down < math.radians(90 - overhang_deg) and c.z > zmin + 1e-6: over += 1; a_over += f.calc_area()
    bm.free(); return dict(min_thickness_mm=round(tmin * 1000, 2), thin_faces=int(thin), overhang_faces=over, overhang_cm2=round(a_over * 1e4, 2))
t = time.time()
for o in (wall, okw, tee, cone, funnel): print(f'{o.name:22s}', print_checks(o))
print('print checks time', round(time.time() - t, 4), 's')
def coplanar_overlap(o1, o2, tol=1e-5):
    planes = defaultdict(list)
    for tag, o in ((0, o1), (1, o2)):
        bm = world(o)
        for f in bm.faces:
            n = f.normal; d = n.dot(f.verts[0].co)
            if (n.x, n.y, n.z) < (-n.x, -n.y, -n.z): n, d = -n, -d      # same plane regardless of facing
            key = (round(n.x, 4), round(n.y, 4), round(n.z, 4), round(d / tol / 10))
            lo = Vector((min(v.co[k] for v in f.verts) for k in range(3))); hi = Vector((max(v.co[k] for v in f.verts) for k in range(3)))
            planes[key].append((tag, lo, hi))
        bm.free()
    hits = 0
    for key, fs in planes.items():
        for i, (ta, la, ha) in enumerate(fs):
            for tb, lb, hb in fs[i + 1:]:
                if ta != tb and sum(1 for k in range(3) if min(ha[k], hb[k]) - max(la[k], lb[k]) > tol) >= 2: hits += 1
    return hits
print('coplanar overlapping face pairs zf_a x zf_b:', coplanar_overlap(a, b), '| BVHTree.overlap pairs:', len(BVHTree.FromBMesh(world(a)).overlap(BVHTree.FromBMesh(world(b)))))
def support_gap(o, others):
    bm = world(o); zmin = min(v.co.z for v in bm.verts); low = [v.co for v in bm.verts if v.co.z < zmin + 1e-4]; best = 1e9
    for p in others:
        tree = BVHTree.FromBMesh(world(p))
        for c in low:
            hit = tree.ray_cast(c + Vector((0, 0, 1e-4)), Vector((0, 0, -1)))
            if hit[3] is not None: best = min(best, hit[3] - 1e-4)
            up = tree.ray_cast(c, Vector((0, 0, 1)))
            if up[3] is not None and up[3] < 10: best = min(best, -up[3])   # the point is below a surface: sunk
    return round(best, 4)
for o in (fl, sit, sunk): print(f'{o.name:10s} gap below lowest points to ground: {support_gap(o, [gr])} m')
