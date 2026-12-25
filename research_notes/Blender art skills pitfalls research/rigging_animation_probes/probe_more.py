import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..')); OUTDIR = os.path.join(__import__('tempfile').gettempdir(), 'rig_probe_out'); os.makedirs(OUTDIR, exist_ok=True)
"""More measurements on Blender 5.3.1: bone heat failure from a script, slot assignment, loop timing in glTF, IK defaults, roll mirroring."""
import bpy, bmesh, sys, os, json, struct, math
sys.path.insert(0, REPO + '/skills/blender-character-animation/scripts')
sys.path.insert(0, HERE)
import motion as m
from mathutils import Vector, Matrix, Quaternion
OUT = OUTDIR
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
bones = {'root': ((0, 0, 0), (0, .2, 0), None), 'lower': ((0, 0, 0), (0, 0, 1), 'root'), 'upper': ((0, 0, 1), (0, 0, 2), 'lower')}

def box(bm, c, s):
    r = bmesh.ops.create_cube(bm, size=s); bmesh.ops.translate(bm, verts=r['verts'], vec=c)
def obj(name, bm):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
def groups(o, r):
    names = [g.name for g in o.vertex_groups]; deform = {b.name for b in r.data.bones}
    s = [sum(g.weight for g in v.groups if names[g.group] in deform) for v in o.data.vertices]
    return dict(verts=len(s), zero_weight=sum(1 for x in s if x < 1e-6), groups=len(names))

print('=' * 10, 'A. bone heat failure seen from a script')
def heat(label, build):
    reset(); r = m.rig('arm', bones); o = build(); bpy.context.view_layer.objects.active = r; o.select_set(True); r.select_set(True)
    res = bpy.ops.object.parent_set(type='ARMATURE_AUTO'); print(label, '| returned', res, '|', groups(o, r), '| modifiers', [x.type for x in o.modifiers], '| parent', o.parent.name if o.parent else None)
def enclosed():
    bm = bmesh.new(); box(bm, (3, 0, 1), 2.0); box(bm, (3, 0, 1), 0.5); return obj('b', bm)          # inner box cannot see the bones
heat('closed box with a hidden inner shell, bones outside', enclosed)
def body_and_hidden():
    bm = bmesh.new(); box(bm, (0, 0, 1), 1.0); box(bm, (0, 0, 1), 3.0); return obj('b', bm)
heat('bones inside inner shell, outer shell around it', body_and_hidden)
def loose():
    bm = bmesh.new(); box(bm, (0, 0, 1), 1.0); bm.verts.new((5, 5, 5)); return obj('b', bm)
heat('loose vertex', loose)

print('=' * 10, 'B. assigning one action to another rig')
reset(); r1 = m.rig('heroA', bones); m.pose(r1, 'upper', {1: (0, 0, 0), 12: (60, 0, 0)}); act = r1.animation_data.action
r2 = m.rig('heroB', bones); r2.animation_data_create(); r2.animation_data.action = act; bpy.context.scene.frame_set(12); bpy.context.view_layer.update()
ang = lambda r: round(math.degrees(r.pose.bones['upper'].matrix.to_quaternion().rotation_difference(r.data.bones['upper'].matrix_local.to_quaternion()).angle), 1)
print('heroB after `animation_data.action = act`: slot', r2.animation_data.action_slot, '| bone angle', ang(r2), '(heroA', ang(r1), ')')
r2.animation_data.action_slot = r2.animation_data.action_suitable_slots[0]; bpy.context.scene.frame_set(12); bpy.context.view_layer.update(); print('after action_slot = action_suitable_slots[0]: slot', r2.animation_data.action_slot.identifier, '| bone angle', ang(r2))
r3 = m.rig('heroA.001', bones); r3.animation_data_create(); r3.animation_data.action = act; print('rig named heroA.001 gets slot:', r3.animation_data.action_slot)
a2 = bpy.data.actions.new('solo'); s = a2.slots.new(id_type='OBJECT', name='whatever'); r4 = m.rig('heroC', bones); r4.animation_data_create(); r4.animation_data.action = a2; print('action whose single slot was never used -> auto slot:', r4.animation_data.action_slot and r4.animation_data.action_slot.identifier)
print('slot identifier prefixes:', s.identifier, '| name_display', s.name_display)

print('=' * 10, 'C. loop timing in the glTF that Blender writes')
from probe_gltf import glb, acc
reset(); r = m.rig('hero', bones)
bm = bmesh.new(); box(bm, (0, 0, 1), 0.5); o = obj('body', bm); m.bind_auto(o, r)
m.pose(r, 'upper', {1: (0, 0, 0), 7: (30, 0, 0), 13: (0, 0, 0), 19: (-30, 0, 0), 25: (0, 0, 0)}); r.animation_data.action.name = 'idle-loop'
sc = bpy.context.scene; sc.frame_start, sc.frame_end = 1, 24
for label, kw in (('defaults', {}), ('slide_to_zero', dict(export_anim_slide_to_zero=True)), ('limit to playback range 1-24 + slide', dict(export_frame_range=True, export_anim_slide_to_zero=True)), ('not sampled', dict(export_force_sampling=False))):
    p = f'{OUT}/loop.glb'; bpy.ops.export_scene.gltf(filepath=p, export_format='GLB', **kw); j, b = glb(p); a = j['animations'][0]
    ch = [c for c in a['channels'] if j['nodes'][c['target']['node']]['name'] == 'upper' and c['target']['path'] == 'rotation'][0]; s = a['samplers'][ch['sampler']]; t, _ = acc(j, b, s['input']); v, _ = acc(j, b, s['output'])
    same = all(abs(x - y) < 1e-5 for x, y in zip(v[0], v[-1])) or all(abs(x + y) < 1e-5 for x, y in zip(v[0], v[-1]))
    print(f'{label}: name {a["name"]!r}, {len(t)} keys, first t={t[0][0]:.4f}s last t={t[-1][0]:.4f}s, interpolation {s.get("interpolation")}, first value == last value: {same}')

print('=' * 10, 'D. IK built by a script with default settings')
reset(); b4 = {'root': ((0, 0, 0), (0, .2, 0), None), 'hips': ((0, 0, 1), (0, 0, 1.2), 'root'), 'thigh': ((0, 0, 1), (0, 0, .5), 'hips'), 'shin': ((0, 0, .5), (0, 0, 0), 'thigh'), 'target': ((0, 0, 0), (0, .2, 0), 'root')}
r = m.rig('leg', b4); ik = r.pose.bones['shin'].constraints.new('IK'); ik.target = r; ik.subtarget = 'target'
r.pose.bones['target'].location = (0, 0.3, 0); bpy.context.view_layer.update()
mv = lambda n: round((r.pose.bones[n].matrix.to_quaternion().rotation_difference(r.data.bones[n].matrix_local.to_quaternion())).angle * 57.3, 1)
print('chain_count default', ik.chain_count, '-> rotation in degrees: hips', mv('hips'), 'root', mv('root'), 'thigh', mv('thigh'), 'shin', mv('shin'))
ik.chain_count = 2; r.pose.bones['target'].location = (0, 0.31, 0); bpy.context.view_layer.update(); print('chain_count 2 -> hips', mv('hips'), 'root', mv('root'), 'thigh', mv('thigh'), 'shin', mv('shin'))
# perfectly straight leg: which way does the knee go?
r.pose.bones['target'].location = (0, 0, 0.3); bpy.context.view_layer.update(); k = r.pose.bones['shin'].head; print('straight leg, target raised: knee went to', tuple(round(c, 3) for c in k))
print('is the chain exactly straight at rest?', abs((Vector(b4['thigh'][1]) - Vector(b4['thigh'][0])).normalized().dot((Vector(b4['shin'][1]) - Vector(b4['shin'][0])).normalized()) - 1) < 1e-6)

print('=' * 10, 'E. roll of mirrored bones made with roll 0')
reset(); b5 = {'root': ((0, 0, 0), (0, .2, 0), None), 'arm.L': ((.2, 0, 1.4), (.5, 0.02, 1.2), 'root'), 'arm.R': ((-.2, 0, 1.4), (-.5, 0.02, 1.2), 'root'), 'leg.L': ((.1, 0, 1), (.1, 0, .5), 'root'), 'leg.R': ((-.1, 0, 1), (-.1, 0, .5), 'root'), 'down': ((0, 0, 1), (0, -1, 1), 'root')}
r = m.rig('r', b5)
for a, b in (('arm.L', 'arm.R'), ('leg.L', 'leg.R')):
    L, R = r.data.bones[a], r.data.bones[b]; mir = lambda v: Vector((-v.x, v.y, v.z))
    print(a, 'x_axis', tuple(round(c, 3) for c in L.x_axis), '|', b, 'x_axis', tuple(round(c, 3) for c in R.x_axis), '| z mirrored:', (mir(L.z_axis) - R.z_axis).length < 1e-4, '| x mirrored (x_R = -mirror(x_L)):', (mir(L.x_axis) + R.x_axis).length < 1e-4)
print('bone names flip:', bpy.utils.flip_name('arm.L'), bpy.utils.flip_name('Left_arm'), bpy.utils.flip_name('armL'), bpy.utils.flip_name('arm_l'), bpy.utils.flip_name('LeftArm'))
