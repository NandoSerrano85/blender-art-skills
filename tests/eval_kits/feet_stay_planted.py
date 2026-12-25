"""Kit for evals/blender-character-animation/feet-stay-planted: a crouch in which the feet do not move."""
import bpy
from harness import use
from eval_kits import kit

SKILLS = ('blender-character-animation',); NEEDS = ()
BONES = {'hips': ((0, 0, .9), (0, 0, 1.1), None)}
for s, n in ((1, 'L'), (-1, 'R')):
    BONES['thigh.' + n] = ((s * .1, 0, .9), (s * .1, -.03, .47), 'hips'); BONES['shin.' + n] = ((s * .1, -.03, .47), (s * .1, 0, .04), 'thigh.' + n)


def solution(folder):
    use(*SKILLS); import motion as m
    kit.new(); r = m.rig('Rig', BONES); m.ik(r, 'shin.L'); m.ik(r, 'shin.R'); m.clip(r, 'crouch')
    m.pose(r, 'hips', move={1: (0, 0, 0), 12: (0, 0, -.2), 24: (0, 0, 0)})
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 24; kit.save(folder, 'crouch.blend')


def naive(folder):
    use(*SKILLS); import motion as m
    kit.new(); r = m.rig('Rig', BONES); pb = r.pose.bones['hips']
    for f, z in ((1, 0), (12, -.2), (24, 0)): pb.location = (0, z, 0) if abs(pb.bone.matrix_local.col[1].z) > .9 else (0, 0, z); pb.keyframe_insert('location', frame=f)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 24; kit.save(folder, 'crouch.blend')


def check(folder):
    use(*SKILLS); import rig_check
    bad = kit.opened(folder, 'crouch.blend')
    if bad: return [bad]
    rigs = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
    if not rigs: return ['there is no armature in crouch.blend']
    r = next((o for o in rigs if o.name.lower().startswith('rig')), rigs[0]); faults = []
    need = [b for b in ('hips', 'shin.L', 'shin.R') if b not in r.pose.bones]
    if need: return [f'the rig has no bone called {", ".join(need)} (it has: {", ".join(b.name for b in r.pose.bones[:10])})']
    sc = bpy.context.scene; hips, feet = [], {'shin.L': [], 'shin.R': []}
    for f in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(f); bpy.context.view_layer.update(); hips.append((r.matrix_world @ r.pose.bones['hips'].head).z)
        for k in feet: feet[k].append(r.matrix_world @ r.pose.bones[k].tail)
    drop = max(hips) - min(hips)
    if drop < .12: faults.append(f'the hips only travel {drop * 100:.0f} cm; a crouch of about 20 cm was asked for')
    for k, P in feet.items():
        moved = max((p - P[0]).length for p in P)
        if moved > .005: faults.append(f'the foot at the end of {k} moves {moved * 1000:.0f} mm during the crouch; it should stay planted')
    faults += [str(n) for n in rig_check.slide(r, ['shin.L', 'shin.R'], sc.frame_start, sc.frame_end, quiet=True)['notes']]
    faults += [str(n) for n in rig_check.motion_notes(r, quiet=True)]
    return faults
