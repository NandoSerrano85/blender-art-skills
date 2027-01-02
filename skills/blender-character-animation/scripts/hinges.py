"""Knees and elbows that stay full when they bend (motion.hinge): one more bone on the joint that turns half as far as the bone below.

Weights shared by two bones shrink a joint by the cosine of half the bend: at 90 degrees a knee keeps .71 of its thickness, at 130
.42. A bone on the joint that turns half as far takes over what the two share, and the ring round the joint then keeps its shape
(measured: research_notes/Full joints/gate.md). The half-turn bone is Andrew DiZenzo's anime-pilot (MIT); this code is our own.
"""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'hinges.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector

BACK = .6            # the inside of the bend (the crook of an elbow) gives the half bone this share of what the outside gives: the limb stays full
                     # outside and lies flatter inside
KNEE_BACK = 0.0      # behind a knee it gives none: with .6 a hole stood open there at 130 degrees (10 cm2 in a side view, as shut as plain skin
PUSH = .22           # with 0), and dimples showed in a deep crouch. The girth that costs (.90 at 90) the half bone gives back by moving out over the
FROM = (60, 90)      # kneecap as the knee bends: nothing up to 60 degrees, from 90 on PUSH of the knee's width, which also leaves the front blunt
SHORT = 2            # a limb shorter than this many of its own half-widths at the joint (a chibi's of 2.5 or 3 heads) gives all round: with less behind,
                     # the smallest face of its knee or elbow fell to 3 % of its area (from 15 % without a half bone); all round it keeps 32 %
JOINTS = ('knee.L', 'knee.R', 'elbow.L', 'elbow.R')
_PART = {'knee': ('leg', 'shin'), 'elbow': ('arm', 'low')}


def joint_of(rig, joint, fold=None):
    """(name of the bone above, of the bone below, the half bone's name, the way the inside of the bend faces in the armature's axes).
    joint: 'knee.L', 'elbow.R' (a person's rig, whatever its bones are called: joints.person), or the name of the bone below any joint."""
    import joints
    p = joints._who(rig)[0]; kind, _, side = joint.rpartition('.'); word = None
    if joint not in rig.data.bones and kind in _PART and side in ('L', 'R'):
        if not p: raise ValueError(f'hinge: {rig.name} {joints._who(rig)[1]}. Give the bone below the joint instead: hinge(rig, "my shin")')
        word, s = kind, '.' + side; upper, lower = (p.bone[k + s] for k in _PART[kind])
    else:
        if joint not in rig.data.bones: raise KeyError(f'hinge: {rig.name} has no bone called {joint}. It has: {", ".join(rig.data.bones.keys())}')
        lower = joint; up = rig.data.bones[joint].parent
        if not up: raise ValueError(f'hinge: {joint} has no bone above it, so there is no joint at its root')
        upper = up.name
        for k, (_, part) in _PART.items():
            for s in ('.L', '.R'):
                if p and p.bone.get(part + s) == lower: word = k
        side = joints._side(lower)[1:]; s = '.' + side if side else ''
    u, l = rig.data.bones[upper], rig.data.bones[lower]
    if l.parent != u: raise ValueError(f'hinge: {lower} does not hang straight from {upper} (its parent is {l.parent.name if l.parent else "none"}), so a half bone beside it would not turn half as far. Set the parent in Edit Mode')
    a, b = (u.tail_local - u.head_local).normalized(), (l.tail_local - l.head_local).normalized()
    if fold is not None: way = Vector(fold)
    elif p and word and s: way = p.frame.inverted() @ p.fold(word, s)
    else:                                                   # a bent limb says itself which side is the inside
        way = b - a * a.dot(b)
        if way.length < math.sin(math.radians(1)): raise ValueError(f'hinge: {lower} is drawn straight on from {upper}, so nothing says which side is the inside of the bend: give fold=(x, y, z), the way the end of {lower} goes when it bends')
    axis = (a + b).normalized(); way = way - axis * way.dot(axis)
    if way.length < 1e-6: raise ValueError(f'hinge: fold={tuple(fold)} lies along the limb: give the way the end of {lower} goes when it bends')
    if word: name = f'{word} half{"." + side if side else ""}'
    else: stem, dot, end = lower.rpartition('.'); name = f'{stem} half.{end}' if dot else f'{lower} half'
    return upper, lower, name, way.normalized()


def halves(rig):
    """The half-turn bones of a rig: [names]."""
    return [b.name for b in rig.data.bones if b.get('hinge')]


def _width(rig, meshes, upper, lower, partner=True):
    """How wide the limb is at the joint: twice the middle distance from the bone of the points its two bones share. Of several meshes the
    narrowest, which is the skin inside the clothes. A half mesh under a Mirror modifier says it for the other side. 0 where none does."""
    l = rig.data.bones[lower]; d = (l.tail_local - l.head_local).normalized(); widths = []
    for o in meshes:
        G = [o.vertex_groups.get(n) for n in (upper, lower)]
        if not all(G): continue
        M = rig.matrix_world.inverted() @ o.matrix_world; out = []
        for v in o.data.vertices:
            w = {x.group: x.weight for x in v.groups}
            if min(w.get(g.index, 0.0) for g in G) > .3: p = M @ v.co - l.head_local; out.append((p - d * p.dot(d)).length)
        if out: widths.append(2 * sorted(out)[len(out) // 2])
    flip = bpy.utils.flip_name(lower)
    if widths or not partner or flip == lower or flip not in rig.data.bones or not rig.data.bones[flip].parent: return min(widths, default=0.0)
    return _width(rig, meshes, rig.data.bones[flip].parent.name, flip, False)


def _push(rig, name, way, far):
    """Drivers that move the half bone `far` out over the joint as the bone below bends (FROM), along the line that halves the bend. Simple
    expressions, so they run where Python drivers are not allowed to, and an export bakes what they give."""
    pb = rig.pose.bones[name]; lower = rig.data.bones[name]['hinge']; l = rig.data.bones[lower]
    for i in range(3): pb.driver_remove('location', i)
    pb.location = (0, 0, 0)
    if not far: return
    b = (l.tail_local - l.head_local).normalized(); way = (way - b * way.dot(b)).normalized(); n = b.cross(way).normalized()
    k = l.matrix_local.to_3x3().inverted() @ n; to = rig.data.bones[name].matrix_local.to_3x3().inverted()
    c, s = to @ -way, to @ -n.cross(way)                   # outward at no bend, and what it turns toward; the half bone's turn is half the bend
    bend = f'(x*{k.x:.4f}+z*{k.z:.4f})'
    for i in range(3):
        f = pb.driver_add('location', i); f.driver.type = 'SCRIPTED'
        for v, axis in (('x', 'ROT_X'), ('z', 'ROT_Z')):
            var = f.driver.variables.new(); var.name, var.type = v, 'TRANSFORMS'; t = var.targets[0]
            t.id, t.bone_target, t.transform_type, t.transform_space, t.rotation_mode = rig, lower, axis, 'LOCAL_SPACE', 'SWING_TWIST_Y'
        f.driver.expression = f'{far:.5f}*smoothstep({math.radians(FROM[0]):.3f},{math.radians(FROM[1]):.3f},{bend})*({c[i]:.4f}*cos({bend}/2)+({s[i]:.4f})*sin({bend}/2))'


def hinge(rig, joint=None, meshes=None, back=None, fold=None):
    if joint is None: return [n for j in JOINTS for n in hinge(rig, j, meshes, back)]
    if back is not None and not 0 <= back <= 1: raise ValueError(f'hinge: back={back} is the share the inside of the bend gets against the outside: 0 to 1')
    upper, lower, name, way = joint_of(rig, joint, fold); have = next((b.name for b in rig.data.bones if b.get('hinge') == lower), None)
    if meshes is None: meshes = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
    if not have:
        if name in rig.data.bones: raise ValueError(f'hinge: {rig.name} has a bone called {name} already, which is not a half-turn bone of {lower}: rename it')
        vl = bpy.context.view_layer; old = vl.objects.active; vl.objects.active = rig
        with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[rig]):
            bpy.ops.object.mode_set(mode='EDIT'); u, l = rig.data.edit_bones[upper], rig.data.edit_bones[lower]; d = l.tail - l.head
            t = rig.data.edit_bones.new(name); t.head, t.tail = l.head, l.head + d * .3; t.roll = l.roll; t.parent = u      # the same axes as the bone below, under the same parent: its own turn, halved
            bpy.ops.object.mode_set(mode='OBJECT')
        vl.objects.active = old
        rig.data.bones[name]['hinge'] = lower; pb = rig.pose.bones[name]; pb.rotation_mode = 'QUATERNION'
        c = pb.constraints.new('COPY_ROTATION'); c.target, c.subtarget = rig, lower; c.target_space = c.owner_space = 'LOCAL'; c.influence = .5
        if 'order' in rig: o = list(rig['order']); i = o.index(upper) + 1 if upper in o else len(o); rig['order'] = o[:i] + [name] + o[i:]
        have = name
    elif back is None:
        for o in meshes: share(o, rig, have, undo=True)      # what the skin shared before it was split is what says how short the limb is
    b = rig.data.bones[have]; b['fold'] = list(way)
    if back is not None: b['asked'] = back
    elif 'asked' in b: del b['asked']
    fit(rig, have, meshes)
    vl = bpy.context.view_layer; vl.update()
    for o in meshes: share(o, rig, have)
    vl.update(); return [have]


def fit(rig, half, meshes):
    """Set the share behind and the way the half bone moves by how wide the limb is in these meshes. Their weights are the two bones' own."""
    b = rig.data.bones[half]; lower = rig.data.bones[b['hinge']]; upper = lower.parent; knee = half.startswith('knee ')
    wide = _width(rig, meshes, upper.name, lower.name); stout = 0 < min(upper.length, lower.length) < SHORT * wide / 2
    b['wide'] = wide; b['back'] = b['asked'] if 'asked' in b else 1.0 if stout else KNEE_BACK if knee else BACK
    _push(rig, half, Vector(b['fold']), PUSH * wide if knee and not stout else 0.0)


def share(o, rig, half, undo=False):
    """Give the half bone its part of the weights that a mesh has for the two bones of its joint: twice the smaller of the two, less on
    the inside of the bend. Run again it gives the same: what the half bone had goes back to the two first, half to each. undo: only that."""
    from motion import _at_most
    b = rig.data.bones[half]; lower = rig.data.bones[b['hinge']]; upper = b.parent; back = b.get('back', BACK); way = Vector(b.get('fold', (0, 0, 0)))
    axis = ((upper.tail_local - upper.head_local).normalized() + (lower.tail_local - lower.head_local).normalized()).normalized(); J = lower.head_local
    sides = [[x.name] + [c.name for c in x.children if c.get('twist')] for x in (upper, lower)]      # a bone and its twist bones count as one
    if not any(o.vertex_groups.get(n) for names in sides for n in names): return
    G = o.vertex_groups.get(half) or o.vertex_groups.new(name=half); groups = [[o.vertex_groups.get(n) or (o.vertex_groups.new(name=n) if n == names[0] else None) for n in names] for names in sides]
    groups = [[g for g in side if g] for side in groups]; M = rig.matrix_world.inverted() @ o.matrix_world
    for v in o.data.vertices:
        w = {x.group: x.weight for x in v.groups}; held = w.get(G.index, 0.0); S = [[w.get(g.index, 0.0) for g in side] for side in groups]
        for side in S:                                      # undo: what it took came evenly from both
            t = sum(side)
            if held:
                if t: side[:] = [x + held / 2 * x / t for x in side]
                else: side[0] = held / 2
        a, c = sum(S[0]), sum(S[1]); s = 0.0 if undo else min(a, c)
        if s <= 0 and not held: continue
        p = M @ v.co - J; across = p - axis * p.dot(axis)
        t = (across.normalized().dot(way) + 1) / 2 if across.length > 1e-9 else .5; k = 1 + (back - 1) * t * t * (3 - 2 * t)      # 1 on the outside of the bend, `back` on the inside, eased round the limb
        take = s * k
        for side, have, names in zip(S, (a, c), groups):
            for x, g in zip(side, names):
                y = x * (have - take) / have if have else 0.0
                if y > .0005: g.add([v.index], y, 'REPLACE')
                elif g.index in w: g.remove([v.index])
        if 2 * take > .0005: G.add([v.index], 2 * take, 'REPLACE')
        elif held: G.remove([v.index])
    _at_most(o, rig, 4)
    if any(m.type == 'MIRROR' for m in o.modifiers):        # Mirror gives the other half the partner's group, but only if that group exists
        for g in list(o.vertex_groups):
            other = bpy.utils.flip_name(g.name)
            if other != g.name and other in rig.data.bones and other not in o.vertex_groups: o.vertex_groups.new(name=other)
