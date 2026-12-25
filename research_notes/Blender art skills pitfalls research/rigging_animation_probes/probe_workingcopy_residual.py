"""Residual gaps: Mirror without the opposite group, clips of another character, IK against the checker, stress metric, glTF report.
Runs against the skill as it is in the repository when you run it (the working copy), so results change as the skill changes.
Usage: python probe_workingcopy_residual.py   (needs the bpy module; no Blender window)"""
import sys, os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'skills', 'blender-character-animation', 'scripts')); sys.path.insert(0, os.path.join(REPO, 'skills', 'blender-character-modeling', 'scripts'))
OUT = os.path.join(tempfile.gettempdir(), 'rig_probe_out'); os.makedirs(OUT, exist_ok=True)
import math, json, struct
import bpy, bmesh
import motion as m, rig_check
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def tube(name='tube', h=1.0, x=0.0, segs=20):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.1, radius2=0.1, depth=h)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(x, 0, h / 2))
    for i in range(1, segs): bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, h * i / segs), plane_no=(0, 0, 1))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
def top_z(o, side):
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = e.to_mesh()
    z = max((e.matrix_world @ v.co).z for v in me.vertices if (v.co.x > 0) == (side > 0)); e.to_mesh_clear(); return round(z, 3)
def glb(path):
    d = open(path, 'rb').read(); n = struct.unpack('<I', d[12:16])[0]; return json.loads(d[20:20 + n])

print('bpy', bpy.app.version_string)
# R1 mirror needs the opposite group
reset(); t = tube('half', 1.0, 0.4); t.modifiers.new('Mirror', 'MIRROR')
r = m.rig('r', {'root': ((0, 0, 0), (0, 0, .2), None), 'arm.L': ((.4, 0, .5), (.4, 0, 1), 'root'), 'arm.R': ((-.4, 0, .5), (-.4, 0, 1), 'root')})
m.bind_chain(t, r, ['root', 'arm.L']); m.pose(r, 'arm.L', move={1: (0, 0, .5)}); bpy.context.scene.frame_set(1); bpy.context.view_layer.update()
print('R1 groups', [g.name for g in t.vertex_groups], '| top z L/R', top_z(t, 1), top_z(t, -1), '| check notes:', rig_check.check(r, [t], quiet=True))
t.vertex_groups.new(name='arm.R'); bpy.context.view_layer.update(); print('R1 with an empty arm.R group: top z L/R', top_z(t, 1), top_z(t, -1))
# R2 clips of another character
reset()
def char(name, x):
    r = m.rig(name, {'root': ((x, 0, 0), (x, 0, .1), None), 'thigh': ((x, 0, 1), (x, -.02, .5), 'root'), 'shin': ((x, -.02, .5), (x, 0, 0), 'thigh')}, helpers=['root'])
    t = tube(name + '_mesh', 1.0, x); m.bind_auto(t, r); return r, t
a, ta = char('alice', 0); b, tb = char('bob', 2)
m.clip(a, 'idle'); m.pose(a, 'thigh', {1: (0, 0, 0), 13: (20, 0, 0), 25: (0, 0, 0)}); m.clip(a, 'walk-loop'); m.pose(a, 'thigh', {1: (0, 0, 0), 13: (-30, 0, 0), 25: (0, 0, 0)})
m.clip(b, 'bob_wave'); m.pose(b, 'thigh', {1: (0, 0, 0), 13: (40, 0, 0), 25: (0, 0, 0)})
for o in bpy.context.view_layer.objects: o.select_set(o in (a, ta))
for label, kw in (('default', {}), ('single_armature=False', {'export_anim_single_armature': False})):
    p = os.path.join(OUT, 'r2.glb'); bpy.ops.export_scene.gltf(filepath=p, export_format='GLB', use_selection=True, export_anim_slide_to_zero=True, export_def_bones=True, **kw)
    print('R2', label, '-> clips', sorted(x['name'] for x in glb(p).get('animations', [])))
# R5 / R9 the skill's own ik() against the skill's own check
import figure as f
reset(); bd = f.body(1.6, 6); r = m.rig('hero', bd.bones, helpers=['root'] if 'root' in bd.bones else ()); m.bind_auto(bd.mesh, r)
m.ik(r, 'forearm.L'); m.ik(r, 'shin.L')
print('R5 check(game=True) after motion.ik on arm and leg:'); [print('     ', n[:150]) for n in rig_check.check(r, [bd.mesh], quiet=True, game=True)]
for c in [c for pb in r.pose.bones for c in pb.constraints]: c.mute = True
# R3 stress at 60 and 120
for d in (60, 120):
    s = rig_check.stress(r, bd.mesh, degrees=d, quiet=True); print('R3 stress', d, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items()})
# R7 gltf_report on a file whose shape keys were lost and clip cut short
reset(); t = tube(); r = m.rig('r', {'lower': ((0, 0, 0), (0, 0, .5), None), 'upper': ((0, 0, .5), (0, 0, 1), 'lower')}); m.bind_auto(t, r)
t.shape_key_add(name='Basis'); k = t.shape_key_add(name='puff'); m.clip(r, 'bend-loop'); m.pose(r, 'upper', {1: (0, 0, 0), 13: (40, 0, 0), 25: (0, 0, 0)})
for o in bpy.context.view_layer.objects: o.select_set(True)
p = os.path.join(OUT, 'r7.glb'); bpy.context.scene.frame_end = 24
bpy.ops.export_scene.gltf(filepath=p, export_format='GLB', export_apply=True, export_anim_slide_to_zero=True, export_frame_range=True)
rep = rig_check.gltf_report(p); print('R7 report on a file with lost shape keys and a loop cut one frame short:', rep['animations'], '| notes', rep['notes'], '| targets in file', len(glb(p)['meshes'][0]['primitives'][0].get('targets', [])))

# R6 weight that crosses the centre line on the skill's body, by distance from the centre
reset(); bd = f.body(1.6, 6); r = m.rig('hero', bd.bones); m.bind_auto(bd.mesh, r); me = bd.mesh; names = {g.index: g.name for g in me.vertex_groups}
for lim in (0.02, 0.05, 0.08):
    ws = [sum(g.weight for g in v.groups if names[g.group].endswith('.R')) for v in me.data.vertices if v.co.x > lim]
    print('R6 x >', lim, 'm: vertices with > 5% right-side weight', sum(w > 0.05 for w in ws), '| worst', round(max(ws, default=0), 2))
