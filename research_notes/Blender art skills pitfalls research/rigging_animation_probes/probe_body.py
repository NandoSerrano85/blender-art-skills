import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..')); OUTDIR = os.path.join(__import__('tempfile').gettempdir(), 'rig_probe_out'); os.makedirs(OUTDIR, exist_ok=True)
"""Run candidate automatic checks on the skill's own body + rig + bind_auto (Blender 5.3.1) to see what they report."""
import bpy, bmesh, sys, math, os
for s in ('blender-character-animation', 'blender-character-modeling', 'blender-modeling', 'blender-textures', 'blender-lighting-render', 'blender-cel-shading', 'blender-art-director'):
    sys.path.insert(0, REPO + f'/skills/{s}/scripts')
sys.path.insert(0, HERE)
import motion as m, figure as f
from probe_gltf import glb, acc
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
bpy.ops.wm.read_factory_settings(use_empty=True)
bd = f.body(1.6, 6); r = m.rig('r', bd.bones); m.bind_auto(bd.mesh, r); ob = bd.mesh; me = ob.data
print('body verts', len(me.vertices), 'faces', len(me.polygons), '| bones', len(r.data.bones), list(r.data.bones.keys()))
B = r.data.bones
# --- rig structure
roots = [b.name for b in B if b.parent is None]; print('root bones:', roots, '| deform flags all True:', all(b.use_deform for b in B), '| connected:', sum(b.use_connect for b in B), '| zero-length:', [b.name for b in B if b.length < 1e-4])
flip = bpy.utils.flip_name; unpaired = [b.name for b in B if flip(b.name) != b.name and flip(b.name) not in B]; centre = [b.name for b in B if flip(b.name) == b.name]
print('unpaired sided bones:', unpaired, '| centre bones:', centre, '| centre bones off x=0:', [b.name for b in B if flip(b.name) == b.name and (abs(b.head_local.x) > 1e-4 or abs(b.tail_local.x) > 1e-4)])
mir = lambda v: Vector((-v.x, v.y, v.z))
bad = [b.name for b in B if b.name.endswith('.L') and ((mir(b.head_local) - B[flip(b.name)].head_local).length > 1e-4 or (mir(b.tail_local) - B[flip(b.name)].tail_local).length > 1e-4 or (mir(b.x_axis) + B[flip(b.name)].x_axis).length > 1e-3)]
print('L/R bones not mirrored in position or roll:', bad)
for chain in (('upper arm.L', 'forearm.L'), ('thigh.L', 'shin.L')):
    if all(c in B for c in chain):
        a, c = B[chain[0]], B[chain[1]]; ang = math.degrees((a.tail_local - a.head_local).angle(c.tail_local - c.head_local)); print(f'rest bend {chain}: {ang:.2f} deg')
print('object transforms: rig scale', tuple(r.scale), 'rot', tuple(r.rotation_euler), '| mesh scale', tuple(ob.scale), '| mesh origin - rig origin', tuple(round(c, 4) for c in (ob.matrix_world.translation - r.matrix_world.translation)))
# --- weights
names = [g.name for g in ob.vertex_groups]; deform = {b.name for b in B if b.use_deform}
rows = [{names[g.group]: g.weight for g in v.groups if names[g.group] in deform and g.weight > 0} for v in me.vertices]
sums = [sum(x.values()) for x in rows]
print('weights: unweighted', sum(1 for s in sums if s < 1e-6), '| |sum-1| > 0.001:', sum(1 for s in sums if abs(s - 1) > 1e-3), 'max dev', round(max(abs(s - 1) for s in sums), 4), '| max influences', max(len(x) for x in rows), '| verts with > 4:', sum(1 for x in rows if len(x) > 4), '| empty deform groups:', [n for n in deform if n in names and not any(n in x for x in rows)], '| deform bones without a group:', [n for n in deform if n not in names])
kd = KDTree(len(me.vertices)); [kd.insert(v.co, v.index) for v in me.vertices]; kd.balance(); worst = 0; nomatch = 0; cross = 0
for v in me.vertices:
    co, i, d = kd.find(mir(v.co))
    if d > 1e-3: nomatch += 1; continue
    a, b = rows[v.index], rows[i]; worst = max(worst, max(abs(a.get(n, 0) - b.get(flip(n), 0)) for n in set(a) | {flip(k) for k in b}))
    if v.co.x > 0.02 and any(n.endswith('.R') and w > 0.05 for n, w in a.items()): cross += 1
print(f'mirror: vertices without a mirror partner within 1 mm: {nomatch} of {len(me.vertices)} | worst mirrored weight difference {worst:.3f} | left-side vertices (x > 2 cm) carrying > 5% right-side weight: {cross}')
# --- deformation test poses
def evaluated():
    dg = bpy.context.evaluated_depsgraph_get(); e = ob.evaluated_get(dg); mm = e.to_mesh(); bm = bmesh.new(); bm.from_mesh(mm); e.to_mesh_clear(); return bm
bm0 = evaluated(); v0 = bm0.calc_volume(); L0 = [e.calc_length() for e in bm0.edges]; A0 = [fc.calc_area() for fc in bm0.faces]
bvh0 = BVHTree.FromBMesh(bm0); base_pairs = {p for p in bvh0.overlap(bvh0) if p[0] < p[1] and not ({v.index for v in bm0.faces[p[0]].verts} & {v.index for v in bm0.faces[p[1]].verts})}; print('rest: volume', round(v0, 4), '| self-intersecting non-adjacent face pairs at rest:', len(base_pairs))
tests = {'elbow 90': {'forearm.L': (0, -90, 0)}, 'elbow 135': {'forearm.L': (0, -135, 0)}, 'arm up 90': {'upper arm.L': (0, -90, 0)}, 'arm forward 90': {'upper arm.L': (0, 0, 90)}, 'knee 90': {'shin.L': (90, 0, 0)}, 'knee 135': {'shin.L': (135, 0, 0)}, 'thigh forward 90': {'thigh.L': (-90, 0, 0)}, 'forearm twist 90': None, 'head turn 70': {'head': (0, 0, 70)} if 'head' in B else {'neck': (0, 0, 70)}, 'spine bend 45': {'spine': (45, 0, 0)}}
for name, spec in tests.items():
    for pb in r.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
    if spec is None:
        pb = r.pose.bones['forearm.L']; pb.rotation_quaternion = Matrix.Rotation(math.radians(90), 3, 'Y').to_quaternion()      # about the bone's own length
    else:
        for bone, e in spec.items():
            if bone not in B: continue
            rest = B[bone].matrix_local.to_3x3(); from mathutils import Euler
            r.pose.bones[bone].rotation_quaternion = (rest.inverted() @ Euler([math.radians(a) for a in e], 'XYZ').to_matrix() @ rest).to_quaternion()
    out = []
    for dq in (False, True):
        ob.modifiers[0].use_deform_preserve_volume = dq; bpy.context.view_layer.update(); bm = evaluated(); bm.faces.ensure_lookup_table()
        st = max(e.calc_length() / max(l, 1e-9) for e, l in zip(bm.edges, L0)); sq = min(e.calc_length() / max(l, 1e-9) for e, l in zip(bm.edges, L0)); ar = min(fc.calc_area() / max(a, 1e-12) for fc, a in zip(bm.faces, A0))
        bv = BVHTree.FromBMesh(bm); pairs = {p for p in bv.overlap(bv) if p[0] < p[1] and not ({v.index for v in bm.faces[p[0]].verts} & {v.index for v in bm.faces[p[1]].verts})} - base_pairs
        out.append(f'{"DQ " if dq else "LBS"} vol {bm.calc_volume() / v0:.1%} max edge stretch x{st:.2f} min x{sq:.2f} min face area x{ar:.2f} new self-intersections {len(pairs)}'); bm.free()
    print(f'{name:18s}', ' || '.join(out))
ob.modifiers[0].use_deform_preserve_volume = False
