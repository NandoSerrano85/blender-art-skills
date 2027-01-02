# Planted faults for tests/test_hinges.py (motion.hinge and rig_check.girth).
H = [f'{A}/hinges.py']
MO = [f'{A}/motion.py']
T_ = 'test_hinges'
FIXES = [
    ('rig_check.girth says when a joint goes thin', RIG, "if keep < least:", "if keep < 0:", T_, 'rig_check.girth says'),
    ('a half bone turns half as far, not all the way', H, "c.influence = .5", "c.influence = 1.0", T_, 'turns half as far'),
    ('the inside of the bend gets less, not the outside', H, "across.normalized().dot(way) + 1", "across.normalized().dot(-way) + 1", T_, 'inside of a joint'),
    ('the half bone gives back the girth behind a knee', H, "PUSH = .22 ", "PUSH = 0.0 ", T_, 'rig_check.girth says'),
    ('a chibi limb gives all round', H, "else 1.0 if stout else KNEE_BACK", "else KNEE_BACK", T_, 'and a chibi all round'),
    ('sharing again gives back first what was taken', H, "if t: side[:] = [x + held / 2 * x / t for x in side]", "if t: pass", T_, 'hinge twice'),
    ('bind_auto shares the half bones anew', MO, "    _halves(mesh, rig, {b.name for b in B})\n", "", T_, 'hinge twice'),
    ('a point keeps at most four bones', H, "    _at_most(o, rig, 4)\n", "", T_, 'twist and hinge'),
    ('a mirrored half mesh has the partner groups', H, "if other != g.name and other in rig.data.bones and other not in o.vertex_groups:", "if False:", T_, 'Mirror modifier'),
    ('a straight limb is not guessed at', H, "if way.length < math.sin(math.radians(1)): raise", "if way.length < 0: raise", T_, 'says nothing of its bend'),
    ('stress does not bend a half bone', RIG, "and 'twist' not in b and 'hinge' not in b]", "and 'twist' not in b]", T_, 'take no half bone for a fault'),
    ('clothes count a half bone as the part it bends', [f'{C}/garment.py'], "if self.of.get(n, n).split('.')[0]", "if n.split('.')[0]", T_, 'cut as before'),
    ('a glTF export asks after the half bones', MO, ", halves={b.name: b['hinge'] for b in rig.data.bones if b.get('hinge')})\n    keys", ")\n    keys", T_, 'reports say when they are not'),
    ('an FBX export asks after the half bones', MO, "halves={b.name: b['hinge'] for b in rig.data.bones if b.get('hinge')} if rig else {})", "halves={})", T_, 'reports say when they are not'),
    ('a clip that does not turn the half bone is named', RIG, "turned.get(half, 0) < .3 * turned[lower]", "turned.get(half, 0) < -1", T_, 'reports say when they are not'),
    ('a half bone missing from the file is named', RIG, "gone = sorted(h for h in halves if h not in there)", "gone = []", T_, 'reports say when they are not'),
    ('rig_check.girth gives the clip back', RIG, "            ad.action = held[0]; ad.use_nla = held[2]\n            if held[0]: ad.action_slot = held[1]\n        bpy.context.view_layer.update()\n    if not out['girth']", "            ad.use_nla = held[2]\n        bpy.context.view_layer.update()\n    if not out['girth']", T_, 'puts the rig back'),
    ('rig_check.girth lets the IK go again', RIG, "        for c in ik: c.mute = False\n        for name, (mode", "        for name, (mode", T_, 'puts the rig back'),
    ('no hole stands open behind a knee', H, "KNEE_BACK = 0.0 ", "KNEE_BACK = 0.6 ", T_, 'no hole stands open'),
    ('the half bone starts to move only from 60 degrees', H, "FROM = (60, 90)", "FROM = (10, 90)", T_, 'no hole stands open'),
    ('a mirrored half mesh says how wide the other knee is', H, "return _width(rig, meshes, rig.data.bones[flip].parent.name, flip, False)", "return 0.0", T_, 'Mirror modifier'),
    ('the drivers do not stack', H, "for i in range(3): pb.driver_remove('location', i)", "pass", T_, 'no hole stands open'),
    ('a half bone added before binding is fitted to the skin', MO, "if not b.get('wide'): hinges.fit(rig, b.name, [mesh])", "pass", T_, 'hinge twice'),
]
