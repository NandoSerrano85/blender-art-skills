import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..')); OUTDIR = os.path.join(__import__('tempfile').gettempdir(), 'rig_probe_out'); os.makedirs(OUTDIR, exist_ok=True)
"""Blender 5.3.1: straight-chain IK, stale matrix_world, deform-only export reparenting, degenerate meshes and bone heat, quaternion per-component interpolation."""
import bpy, bmesh, sys, os, json, struct, math
sys.path.insert(0, REPO + '/skills/blender-character-animation/scripts'); sys.path.insert(0, HERE)
import motion as m
from probe_gltf import glb, acc
from mathutils import Vector, Matrix, Quaternion
OUT = OUTDIR
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
def obj(name, bm):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o

print('=' * 10, 'F. IK on an exactly straight chain versus a pre-bent one')
for bend in (0.0, 0.001, 0.02):
    reset(); b = {'root': ((0, 0, 0), (0, .2, 0), None), 'thigh': ((0, 0, 1), (0, -bend, .5), 'root'), 'shin': ((0, -bend, .5), (0, 0, 0), 'thigh'), 'target': ((0, 0, 0), (0, .2, 0), 'root')}
    r = m.rig('leg', b); ik = r.pose.bones['shin'].constraints.new('IK'); ik.target = r; ik.subtarget = 'target'; ik.chain_count = 2
    out = []
    for dz in (0.1, 0.3):
        r.pose.bones['target'].location = r.data.bones['target'].matrix_local.to_3x3().inverted() @ Vector((0, 0, dz)); bpy.context.view_layer.update()
        knee = r.pose.bones['shin'].head; foot = r.pose.bones['shin'].tail; out.append(f'target +{dz}: knee y={knee.y:+.3f} x={knee.x:+.3f}, foot error {(foot - Vector((0, 0, dz))).length:.4f}')
    print(f'knee pre-bend {bend} m ({math.degrees(math.atan2(bend, .5)):.2f} deg):', ' | '.join(out))

print('=' * 10, 'L. matrix_world is stale until the dependency graph runs')
reset(); bones = {'root': ((0, 0, 0), (0, .2, 0), None), 'lower': ((0, 0, 0), (0, 0, 1), 'root'), 'upper': ((0, 0, 1), (0, 0, 2), 'lower')}
r = m.rig('arm', bones); r.location = (3, 0, 0)                                   # moved by a script, no update yet
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=0.4); o = obj('box', bm); o.location = (3, 0, 1.5)
print('rig.matrix_world translation right after setting location:', tuple(r.matrix_world.translation), '| mesh:', tuple(o.matrix_world.translation))
m.bind_auto(o, r); bpy.context.view_layer.update()
names = [g.name for g in o.vertex_groups]; w = {}
for v in o.data.vertices:
    for g in v.groups: w[names[g.group]] = w.get(names[g.group], 0) + g.weight
print('after bind_auto without an update: mesh world position', tuple(round(c, 2) for c in o.matrix_world.translation), '(was meant to stay at 3, 0, 1.5) | weight totals', {k: round(x, 2) for k, x in w.items()})

print('=' * 10, 'O. Export Deformation Bones Only with a control bone in the middle of the chain')
reset(); b = {'root': ((0, 0, 0), (0, .2, 0), None), 'arm': ((0, 0, 1), (0, 0, 1.5), 'root'), 'hand_ctrl': ((0, 0, 1.5), (0, .3, 1.5), 'arm'), 'hand': ((0, 0, 1.5), (0, 0, 1.8), 'hand_ctrl'), 'ik_target': ((1, 0, 0), (1, .2, 0), None)}
r = m.rig('hero', b)
for n in ('hand_ctrl', 'ik_target'): r.data.bones[n].use_deform = False
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=0.4); bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 1.5)); o = obj('box', bm); m.bind_auto(o, r)
m.pose(r, 'hand_ctrl', {1: (0, 0, 0), 12: (50, 0, 0), 24: (0, 0, 0)})
for label, kw in (('all bones', {}), ('deform only', dict(export_def_bones=True))):
    p = f'{OUT}/def.glb'; bpy.ops.export_scene.gltf(filepath=p, export_format='GLB', **kw); j, bn = glb(p); nodes = j['nodes']; par = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
    joints = [nodes[i]['name'] for i in j['skins'][0]['joints']]; anim = j['animations'][0]; tg = sorted({nodes[c['target']['node']]['name'] + ':' + c['target']['path'] for c in anim['channels']})
    roots = [nodes[i]['name'] for i in j['skins'][0]['joints'] if par.get(i) is None or nodes[par[i]]['name'] not in joints]
    print(f'{label}: joints {joints} | hand parent = {nodes[par[[i for i, n in enumerate(nodes) if n["name"] == "hand"][0]]]["name"]} | skeleton roots {roots} | animated {tg}')

print('=' * 10, 'P. bone heat on degenerate geometry')
def heat(label, build):
    reset(); r = m.rig('arm', bones); o = build(); bpy.context.view_layer.objects.active = r; o.select_set(True); r.select_set(True)
    res = bpy.ops.object.parent_set(type='ARMATURE_AUTO'); names = [g.name for g in o.vertex_groups]
    s = [sum(g.weight for g in v.groups) for v in o.data.vertices]; print(label, '| returned', res, '| verts', len(s), 'unweighted', sum(1 for x in s if x < 1e-6), '| groups', names)
def ico(sub=3, r=0.5, c=(0, 0, 1)):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r); bmesh.ops.translate(bm, verts=bm.verts, vec=c); return bm
heat('clean icosphere', lambda: obj('s', ico()))
def zero_area():
    bm = ico(); f = bm.faces[:];
    for face in f[:40]: bmesh.ops.pointmerge(bm, verts=face.verts[:2], merge_co=face.verts[0].co) if False else None
    v = bm.verts[:]
    for a in v[:30]:
        n = bm.verts.new(a.co); bm.faces.new((a, n, a.link_edges[0].other_vert(a)))           # zero-area triangles with coincident points
    return obj('s', bm)
heat('30 zero-area faces with coincident vertices', zero_area)
def many_parts():
    bm = ico(2, 1.5);
    import random; random.seed(1)
    for i in range(40):
        r = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.03); bmesh.ops.translate(bm, verts=r['verts'], vec=(random.uniform(-.6, .6), random.uniform(-.6, .6), 1 + random.uniform(-.6, .6)))
    return obj('s', bm)
heat('outer shell plus 40 small closed parts inside (teeth, buttons, eyes)', many_parts)
def tiny_dense():
    bm = ico(4, 0.0005, (0, 0, 0.001)); return obj('s', bm)
def heat_tiny():
    reset(); sb = {k: (tuple(c * 0.001 for c in h), tuple(c * 0.001 for c in t), p) for k, (h, t, p) in bones.items()}; r = m.rig('arm', sb); o = tiny_dense(); bpy.context.view_layer.objects.active = r; o.select_set(True); r.select_set(True)
    res = bpy.ops.object.parent_set(type='ARMATURE_AUTO'); s = [sum(g.weight for g in v.groups) for v in o.data.vertices]; print('1 mm dense icosphere, 2 mm rig | returned', res, '| verts', len(s), 'unweighted', sum(1 for x in s if x < 1e-6))
heat_tiny()
def open_plane():
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=10, y_segments=10, size=0.5); bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, 'X')); bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0.3, 1)); return obj('s', bm)
heat('open flat sheet beside the bones (cape, skirt panel)', open_plane)

print('=' * 10, 'Q. quaternion keys are interpolated per component')
reset(); r = m.rig('arm', bones)
for big in (60, 120, 170):
    reset(); r = m.rig('arm', bones); m.pose(r, 'upper', {1: (0, 0, 0), 21: (0, 0, big)})
    for c in m.of(r):
        for k in c.keyframe_points: k.interpolation = 'LINEAR'
    a = []
    for f in (6, 11, 16):
        bpy.context.scene.frame_set(f); a.append(math.degrees(r.pose.bones['upper'].matrix_basis.to_quaternion().angle))
    print(f'one key 0 -> {big} deg with LINEAR keys: at 25/50/75% of the time the angle is {a[0]:.1f}/{a[1]:.1f}/{a[2]:.1f} (even motion would be {big * .25:.1f}/{big * .5:.1f}/{big * .75:.1f})')
