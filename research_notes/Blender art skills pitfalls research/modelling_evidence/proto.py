import sys, math, time, io, contextlib
import os; src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'defects.py')).read().split("rows, total = mesh_check.check()")[0]
exec(src)
from mathutils.bvhtree import BVHTree
from collections import Counter
print('select_by_pole_count props:', [(p.identifier, getattr(p, 'default', None)) for p in bpy.ops.mesh.select_by_pole_count.get_rna_type().properties if p.identifier != 'rna_type'])
print('select_non_manifold props:', [p.identifier for p in bpy.ops.mesh.select_non_manifold.get_rna_type().properties if p.identifier != 'rna_type'])
ORDER = {'MIRROR': 0, 'ARRAY': 0, 'SCREW': 0, 'SOLIDIFY': 1, 'BOOLEAN': 2, 'BEVEL': 3, 'SUBSURF': 4, 'MULTIRES': 4, 'TRIANGULATE': 6, 'WEIGHTED_NORMAL': 7}
DEFORM = {'ARMATURE', 'LATTICE', 'SIMPLE_DEFORM', 'CURVE', 'SHRINKWRAP', 'DISPLACE'}
def islands(bm):
    bm.verts.index_update(); seen, n = set(), 0
    for v in bm.verts:
        if v.index in seen: continue
        n += 1; stack = [v]; seen.add(v.index)
        while stack:
            u = stack.pop()
            for e in u.link_edges:
                w = e.other_vert(u)
                if w.index not in seen: seen.add(w.index); stack.append(w)
    return n
def extra(o, dg):
    notes = []
    bm = bmesh.new(); bm.from_object(o, dg); bm.transform(o.matrix_world); bm.normal_update()   # evaluated, world space
    base = o.data
    nm = [e for e in bm.edges if not e.is_manifold]
    if not nm and bm.faces:
        if bm.calc_volume(signed=True) < 0: notes.append('inside out (signed volume < 0)')
    else:
        if nm: notes.append(f'{len(nm)} non-manifold/open edges AFTER modifiers')
    lv = sum(1 for v in bm.verts if not v.link_edges); 
    if lv: notes.append(f'{lv} loose vertices')
    bow = sum(1 for v in bm.verts if v.link_edges and not v.is_manifold and all(e.is_manifold for e in v.link_edges))
    if bow: notes.append(f'{bow} bow-tie vertices')
    isl = islands(bm)
    if isl > 1: notes.append(f'{isl} disconnected shells in one mesh')
    tree = BVHTree.FromBMesh(bm, epsilon=0.0)
    pairs = tree.overlap(tree); bm.faces.ensure_lookup_table()
    selfx = sum(1 for a, b in pairs if a < b and not (set(bm.faces[a].verts) & set(bm.faces[b].verts)))
    if selfx: notes.append(f'{selfx} self-intersecting face pairs')
    s = o.matrix_world.to_scale(); r = o.matrix_world.to_euler()
    if max(abs(x - 1) for x in s) > 1e-4: notes.append(f'unapplied scale {tuple(round(x, 3) for x in s)}')
    if max(abs(x) for x in o.rotation_euler) > 1e-4 and any(m.type in {'MIRROR', 'ARRAY', 'BEVEL', 'SIMPLE_DEFORM'} for m in o.modifiers) or (max(abs(x) for x in o.rotation_euler) > 1e-4 and not o.modifiers): notes.append('unapplied rotation')
    types = [m.type for m in o.modifiers]
    ranks = [ORDER[t] for t in types if t in ORDER]
    if ranks != sorted(ranks): notes.append(f'modifier order {types}')
    if any(t in {'SUBSURF', 'MULTIRES'} for t in types) or any(t in DEFORM for t in types):
        sides = Counter(len(p.vertices) for p in base.polygons)
        tri, ngon = sides[3], sum(c for k, c in sides.items() if k > 4)
        if ngon: notes.append(f'{ngon} n-gons under subdivision/deform (largest {max(sides)} sides)')
        if tri: notes.append(f'{tri} triangles under subdivision/deform')
        bb = bmesh.new(); bb.from_mesh(base); val = Counter(len(v.link_edges) for v in bb.verts if not v.is_boundary); bb.free()
        big = {k: c for k, c in val.items() if k >= 6}
        if big: notes.append(f'poles with 6+ edges under subdivision: {big}')
    d = max(o.dimensions)
    if d > 30 or d < 0.002: notes.append(f'suspicious size {d:.3f} m')
    asp = []
    for f in bm.faces:
        ls = [e.calc_length() for e in f.edges]
        if min(ls) > 0: asp.append(max(ls) / min(ls))
    if asp and sorted(asp)[len(asp) // 2] > 20: notes.append(f'median face aspect {sorted(asp)[len(asp)//2]:.0f}:1 (slivers)')
    sm = [f.smooth for f in bm.faces]
    if all(sm) and 'sharp_edge' not in base.attributes and not any(t in {'BEVEL', 'SUBSURF', 'NODES', 'WEIGHTED_NORMAL'} for t in types):
        hard = sum(1 for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(45))
        if hard: notes.append(f'smooth shaded across {hard} hard edges with no sharp marks: gradient shading on flat faces')
    return notes, bm, tree
dg = bpy.context.evaluated_depsgraph_get(); t0 = time.time(); data = {}
for o in bpy.context.scene.objects:
    if o.type != 'MESH': continue
    notes, bm, tree = extra(o, dg); data[o.name] = (bm, tree, o); print(f'{o.name:26s}', notes)
# between objects: interpenetration, coplanar overlap, floating
names = [n for n in data if not data[n][2].hide_render]
for i, a in enumerate(names):
    for b_ in names[i + 1:]:
        bma, ta, oa = data[a]; bmb, tb, ob = data[b_]
        pairs = ta.overlap(tb)
        if not pairs: continue
        bma.faces.ensure_lookup_table(); bmb.faces.ensure_lookup_table()
        cop = sum(1 for x, y in pairs if abs(bma.faces[x].normal.dot(bmb.faces[y].normal)) > 0.9999 and abs((bma.faces[x].calc_center_median() - bmb.faces[y].calc_center_median()).dot(bma.faces[x].normal)) < 1e-5)
        if {a, b_} == {'zf_a', 'zf_b'}: print(f'PAIR {a} x {b_}: {len(pairs)} overlapping face pairs, {cop} coplanar by this naive test (see proto2.py for the plane-bucket test that works)')
def bbox(o): 
    c = [o.matrix_world @ Vector(v) for v in o.bound_box]; return Vector((min(p.x for p in c), min(p.y for p in c), min(p.z for p in c))), Vector((max(p.x for p in c), max(p.y for p in c), max(p.z for p in c)))
fl = bpy.data.objects['floating']; lo, hi = bbox(fl); others = [bbox(o) for o in bpy.context.scene.objects if o is not fl and o.type == 'MESH']
gap = min(max(max(lo[k] - h[k], l[k] - hi[k]) for k in range(3)) for l, h in others)
print('floating: bbox gap to nearest object', round(gap, 3), 'm; lowest z', round(lo.z, 3))
print('time for all checks on', len(data), 'objects:', round(time.time() - t0, 3), 's')
