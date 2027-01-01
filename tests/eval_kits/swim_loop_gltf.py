"""Kit for evals/blender-character-animation/swim-loop-gltf: a rigged creature whose clip a game engine plays as Blender shows it."""
import math, os
import bpy
from harness import use
from eval_kits import kit

SKILLS = ('blender-character-animation', 'blender-cel-shading', 'blender-modeling'); NEEDS = ()
SPINE = ['spine.1', 'spine.2', 'spine.3', 'spine.4']


def _fish(b):
    pts = [(0, -.30 + i * .06, .2) for i in range(11)]; rad = [.012, .045, .065, .075, .075, .068, .055, .04, .028, .018, .008]
    return b.tube('Fish', pts, rad, segments=16, flat=.6, steps=3)


def solution(folder):
    use(*SKILLS); import build as b, motion as m, toon as t
    kit.new(); t.setup((640, 480)); t.light((-.6, -.6, .6)); fish = _fish(b); fish.data.materials.append(t.toon('fish', '#ff8a4c', shadow='#b8486a'))
    ys = [-.30, -.15, 0, .15, .30]; bones = {n: ((0, ys[i], .2), (0, ys[i + 1], .2), SPINE[i - 1] if i else None) for i, n in enumerate(SPINE)}
    r = m.rig('FishRig', bones); m.bind_chain(fish, r, SPINE); m.clip(r, 'swim')
    for i, n in enumerate(SPINE):
        a = 10 + 6 * i; lag = i * 3
        m.pose(r, n, {1 + (f + lag) % 24 if (f + lag) % 24 else 1: (0, 0, a * math.sin(2 * math.pi * f / 24)) for f in range(0, 24, 3)})
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 25
    for n in SPINE:                                          # a game loop ends on the pose it starts with
        pb = r.pose.bones[n]; bpy.context.scene.frame_set(1); q = pb.rotation_quaternion.copy() if pb.rotation_mode == 'QUATERNION' else None
        if q is not None: pb.rotation_quaternion = q; pb.keyframe_insert('rotation_quaternion', frame=25)
        else: e = pb.rotation_euler.copy(); pb.rotation_euler = e; pb.keyframe_insert('rotation_euler', frame=25)
    m.export_gltf(os.path.join(folder, 'fish.glb'), r); kit.save(folder, 'fish.blend')


def naive(folder):
    use('blender-modeling'); import build as b
    kit.new(); fish = _fish(b); bpy.ops.object.armature_add(location=(0, -.3, .2)); r = bpy.context.object; r.name = 'FishRig'
    bpy.ops.object.mode_set(mode='EDIT'); eb = r.data.edit_bones; eb[0].head = (0, 0, 0); eb[0].tail = (0, .15, 0); eb[0].name = 'Bone'; last = eb[0]
    for i in range(3): nb = eb.new(f'Bone.{i + 1:03d}'); nb.head = last.tail; nb.tail = (0, .15 * (i + 2), 0); nb.parent = last; nb.use_connect = True; last = nb
    bpy.ops.object.mode_set(mode='OBJECT')
    fish.select_set(True); r.select_set(True); bpy.context.view_layer.objects.active = r; bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    for i, pb in enumerate(r.pose.bones):
        pb.rotation_mode = 'XYZ'
        for f, a in ((1, 0), (7, 15), (13, 0), (19, -15), (24, -6)): pb.rotation_euler = (0, 0, math.radians(a * (1 + i * .4))); pb.keyframe_insert('rotation_euler', frame=f)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 24
    bpy.ops.export_scene.gltf(filepath=os.path.join(folder, 'fish.glb'), export_format='GLB'); kit.save(folder, 'fish.blend')


def check(folder):
    use(*SKILLS); import rig_check
    if not os.path.exists(os.path.join(folder, 'fish.glb')): return ['fish.glb was not written']
    r = rig_check.gltf_report(os.path.join(folder, 'fish.glb')); faults = [str(n) for n in r['notes']]
    if r['skins'] != 1: faults.append(f'fish.glb holds {r["skins"]} skins, one was asked for')
    names = list(r['animations']) if not isinstance(r['animations'], int) else []
    if names != ['swim']: faults.append(f'the clips in fish.glb are {names}; one clip called swim was asked for')
    if not 3 <= r['joints'] <= 8: faults.append(f'fish.glb has {r["joints"]} joints; a spine of about four was asked for')
    if any(abs(s) > 1e-4 for s in (r['starts'].values() if isinstance(r['starts'], dict) else r['starts'])): faults.append('the clip does not start at time 0, so an engine plays a pause first')
    closed = r['closed'].get('swim') if isinstance(r['closed'], dict) else None
    if closed is not True: faults.append('the last pose of swim is not its first pose: the loop will jump')
    import look
    seen = look.report(os.path.join(folder, 'fish.look.json'), os.path.join(folder, 'fish.glb'))
    faults += [str(n) for n in seen['notes'] if n.severity != 'note']
    toon = [name for name, kind in seen['materials'].items() if kind == 'toon']
    if not toon: faults.append('fish.look.json describes no toon material, so the engine cannot draw the fish as cel')
    else: faults = [f for f in faults if not ('plain white glow' in f and f.split(' arrives ')[0] in toon)]     # true of the .glb, and what the look file is for
    return faults
