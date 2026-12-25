"""Does rig_check.check() notice a perfectly straight IK limb? Compares the true rest bend with the angle the checker computes.
Runs against the skill as it is in the repository when you run it.   Usage: python probe_checker_straight_limb.py"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'skills', 'blender-character-animation', 'scripts'))
import bpy, math, motion as m, rig_check
for label, kx in (('exactly straight', 0.0), ('bent 0.5 deg', 0.0044), ('bent 3 deg', 0.026), ('bent 20 deg', 0.18)):
    for lean in (0.0, 0.3):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        r = m.rig('r', {'root': ((0, 0, 0), (0, .2, 0), None), 'hips': ((0, 0, 1), (lean, 0, 1.2), 'root'), 'thigh': ((0, 0, 1), (0, -kx, .5), 'hips'), 'shin': ((0, -kx, .5), (0, 0, 0), 'thigh'), 'target': ((0, 0, 0), (0, .1, 0), 'root')}, helpers=['root', 'target'])
        c = r.pose.bones['shin'].constraints.new('IK'); c.target, c.subtarget, c.chain_count = r, 'target', 2
        B = r.data.bones; true = math.degrees((B['thigh'].tail_local - B['thigh'].head_local).angle(B['shin'].tail_local - B['shin'].head_local))
        used = math.degrees(r.pose.bones['shin'].bone.vector.angle(r.pose.bones['thigh'].bone.vector))
        notes = [n[:60] for n in rig_check.check(r, [], quiet=True) if 'straight' in n]
        print(f'{label:17s} hips leaning {lean}: true bend {true:5.2f} deg | angle the checker computes {used:6.2f} | flagged straight: {bool(notes)}')
