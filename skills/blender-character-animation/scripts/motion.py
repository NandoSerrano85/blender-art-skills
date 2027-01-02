"""Rigs, keys and loops from Python, on Blender 5.0 and later (it hides the slots and channelbags that replaced action.fcurves).

    import motion as m
    rig = m.rig('fox', {'body': ((0,0,.2),(0,0,.6),None), 'head': ((0,0,.6),(0,0,1.1),'body'), 'tail.1': (..., 'body'), 'tail.2': (..., 'tail.1')})
    m.bind(mesh, rig, 'head')                      m.bind_chain(tail, rig, ['tail.1', 'tail.2'])
    m.clip(rig, 'idle')                            # before the first pose: it starts the clip that the keys go into
    m.pose(rig, 'head', {1: (0,0,0), 9: (18,0,0), 14: (-6,0,0), 20: (0,0,0)})          # degrees, turning about the world axes
    m.follow(rig, ['tail.1', 'tail.2'], loop=48);  m.check_loop(rig, 48, posed=True)
    m.moments(rig, 'idle', 'moments.png')          # first, extremes, fastest, and the seam; m.foot_strip(rig, 'foot.L', 'foot.png', 1, 24) for a planted foot
"""
import contextlib, math, os, re
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'motion.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Matrix, Quaternion, Euler
import finding, gamedata, joining, leaving
from finding import must, note, should
from gamedata import socket, event      # what a game needs beside the clips: m.socket(rig, 'hand.R', 'socket_hand.R'), m.event(clip, 'step', 7)


# ------------------------------------------------------------------ curves
def curves(action):
    """Every F-curve of an action, whichever slot it belongs to."""
    if action is None: return []
    return [f for layer in action.layers for strip in layer.strips for bag in strip.channelbags for f in bag.fcurves]


def of(obj):
    """The F-curves that move THIS object: its own slot only, so two objects that share one action do not touch each other's channels."""
    ad = obj.animation_data
    if not ad or not ad.action: return []
    if ad.action_slot is None: return []
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(ad.action_slot)
            if bag is not None: return list(bag.fcurves)
    return []


def clip(target, name, new=True):
    """Start a named clip (action) on an object or rig. Call it before the first pose of each clip: the keys go into the clip that is
    current. Without it the clip is called '<object>Action' and that is the name a game engine shows. The clip before it is kept on a muted
    track, so an export writes every clip under its name. Also gives the object its slot: an action assigned without one moves nothing.
    A clip of this object that has the name is taken up again with the keys it has, which is said; a clip in use elsewhere is left alone, and
    the new one gets a number, which is said too; one that nothing uses any more (its character was built again) gives up the name.
    new=False starts nothing and names the clip it has: for poses that were keyed before anyone named them. After a late clip() it takes
    the poses back from the unnamed clip that was put away, and drops the empty one."""
    import rig_check
    if len(name.encode()) > 255: raise ValueError(f'clip: a name holds 255 bytes, and this one has {len(name.encode())}')
    ad = target.animation_data or target.animation_data_create(); old = ad.action; own = [a for a in _clips(target) if a.is_editable]
    def named(act):
        there = next((a for a in bpy.data.actions if a.name == name and not a.library and a != act), None)
        if there and not there.users: there.name = name + '.old'; print(f'clip: a clip {name} that nothing uses any more is now called {there.name}, and {target.name} gets the name'); there = None
        act = act or bpy.data.actions.new(name); act.name = name; act['clip'] = name
        if there and there in own: print(f'clip: {target.name} has another clip called {name}, so this one is called {act.name}. Rename or remove the other one first')
        elif there: print(f'clip: {name} is the name of a clip in use elsewhere, so the one of {target.name} is called {act.name}. Give each character its own names, such as {target.name}_{name}')
        return act
    def slot(act):
        if ad.action_slot is None: ad.action_slot = ad.action_suitable_slots[0] if len(ad.action_suitable_slots) else act.slots.new(id_type=target.id_type, name=target.name)
        return act
    if not new and old:
        if not old.is_editable: raise ValueError(f'clip: {old.name} is linked from another file, so it cannot be named here. Make it local first, or start a new clip')
        last = ad.nla_tracks[-1] if len(ad.nla_tracks) else None; st = last.strips[0] if last and len(last.strips) == 1 else None
        if st and st.action in own and 'clip' in old and not curves(old) and rig_check._automatic(st.action.name) and _keyed(st.action, st.action_slot):
            act, its = st.action, st.action_slot; ad.nla_tracks.remove(last); ad.action = act; ad.action_slot = its
            if not old.users: bpy.data.actions.remove(old)
            old = act
        return slot(named(old))
    if old:
        if rig_check._automatic(old.name) and _keyed(old, ad.action_slot): print(f'clip: {old.name} is put away with its keys and {name} starts empty. If those poses are meant to be {name}, call clip(..., "{name}", new=False) now')
        tr = ad.nla_tracks.new(); tr.name = old.name; st = tr.strips.new(old.name, int(old.frame_range[0]), old); tr.mute = True
        if st.action_slot is None and len(old.slots): st.action_slot = old.slots[0]
        if target.type == 'ARMATURE':
            _rest(target)
    act = _called(own, name)
    ad.action = act or named(None); slot(ad.action)
    if act and _keyed(act, ad.action_slot): print(f'clip: {act.name} is taken up again with the keys it has, frames {act.frame_range[0]:g} to {act.frame_range[1]:g}: new keys go in among them. To start it afresh, call bpy.data.actions.remove(bpy.data.actions["{act.name}"]) before clip')
    return ad.action


def key(target, path, frames, index=-1, ease='BEZIER'):
    """key(obj, 'location', {1: (0,0,0), 12: (0,0,.3)}) or key(light, 'energy', {1: 10, 24: 40}). ease: BEZIER, LINEAR, CONSTANT, BACK, BOUNCE, ELASTIC..."""
    for f, v in frames.items():
        if index >= 0: getattr(target, path)[index] = v
        elif path.startswith('['): target[path.strip('["]')] = v
        else: setattr(target, path, v)
        target.keyframe_insert(path, index=index, frame=f)
    owner = target.id_data                                  # a pose bone or a node socket keeps its keys on the object or tree that owns it
    full = path if owner == target else target.path_from_id(path)
    for c in of(owner):
        if c.data_path == full:
            for k in c.keyframe_points: k.interpolation = ease
    return target


def ease(target, kind='BEZIER', handles='AUTO_CLAMPED'):
    for c in of(target):
        for k in c.keyframe_points: k.interpolation, k.handle_left_type, k.handle_right_type = kind, handles, handles
        c.update()


def cycle(target):
    """Repeat for ever, with the join as smooth as the middle. The first and last key must hold the same value."""
    for c in of(target):
        if not any(m.type == 'CYCLES' for m in c.modifiers): c.modifiers.new('CYCLES')


def on_twos(target, step=2, start=1):
    """Hold each drawing for `step` frames, like hand-drawn animation: 2 is standard anime, 3 is a limited, posed look. Keep the camera and
    effects on ones. Leave smooth 3D-looking work alone. The travel of a computed gait (gait(..., travel=True)) stays on ones: a figure that steps over the ground
    in jerks makes the world stutter. The cost: a standing foot is then held while the figure goes on, and slides by what it covers in the held frames.
    On a rig with no bone above the hips, the travel and the bounce of the hips are on one bone and all of it stays on ones."""
    ad = target.animation_data; top = [f'pose.bones["{b.name}"].location' for b in target.data.bones if not b.parent] if ad and ad.action and 'covered' in ad.action else []
    for c in of(target):
        if c.data_path in top: continue
        for m in [m for m in c.modifiers if m.type == 'STEPPED']: c.modifiers.remove(m)
        m = c.modifiers.new('STEPPED'); m.frame_step, m.frame_offset = step, start


# ------------------------------------------------------------------ gaits
def gait(rig, table='walk', speed=None, name=None, start=1, travel=False, names=None, **change):
    """One cycle, two steps, of a 'walk', 'jog' or 'sprint' computed from its table (paces.PACES), keyed as the clip `name` (the table's), with the first pose again as
    the last key. The standing foot goes back at exactly the ground's speed. speed: metres a second (left out: the pace's own for legs of this length); a speed
    the pace or the figure cannot do is refused, with the speed that it can. travel=True moves the figure, on the bone above the hips; else it stays on the spot and the
    ground runs. change: any entry of the table, such as lean=(12, 6). Returns {'action', 'start', 'end', 'frames', 'speed', 'stride' (metres a cycle), 'stance',
    'seconds', 'travel' ({frame: metres covered}), 'holds' (the table's speeds on legs this long; where a figure takes less, the refusal names what it takes)}. See paces.py."""
    import paces
    return paces.gait_(rig, table, speed, name, start, travel, names, **change)


def gait_notes(rig, start=None, end=None, names=None, quiet=False):
    """Does a gait hold? A standing foot that moves against the ground, a snap at a landing, a sole in or over the floor, and the loop (paces.notes)."""
    import paces
    return paces.notes(rig, start, end, names, quiet)


# ------------------------------------------------------------------ rigs
def rig(name, bones, helpers=()):
    """bones: {name: (head, tail, parent)} in world space. Parents first. helpers: names of bones that only steer (handles, targets, a root
    nothing is bound to): they are marked as not deforming, so a "deform bones only" export leaves them out."""
    data = bpy.data.armatures.new(name); obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    vl = bpy.context.view_layer; old = vl.objects.active
    vl.objects.active = obj; obj.select_set(True)
    with bpy.context.temp_override(active_object=obj, object=obj, selected_objects=[obj]):
        bpy.ops.object.mode_set(mode='EDIT')
        for n, (h, t, p) in bones.items():
            b = data.edit_bones.new(n); b.head, b.tail = h, t
            if p: b.parent = data.edit_bones[p]
        bpy.ops.object.mode_set(mode='OBJECT')
    vl.objects.active = old
    for b in obj.pose.bones: b.rotation_mode = 'QUATERNION'
    for h in helpers: data.bones[h].use_deform = False
    obj['order'] = list(bones)
    vl.update()                                             # or matrix_world still reads as "not placed yet" for whatever is bound next
    return obj


def ik(rig, tip, chain=2):
    """Make the chain that ends in bone `tip` reach for a handle, so a foot stays planted or a hand stays on a table while the body moves.
    Adds the handle bone '<tip>.ik' at the tip's end; move it with pose(rig, '<tip>.ik', move={...}). chain: how many bones bend (2 for a
    leg: thigh and shin). The limb must be drawn slightly bent: a perfectly straight chain has no way to know which way to fold."""
    bones = [rig.data.bones[tip]]
    while len(bones) < chain and bones[-1].parent: bones.append(bones[-1].parent)
    if len(bones) < chain: raise ValueError(f'{tip} has only {len(bones)} bones above it, chain={chain} is too long')
    for a, b in zip(bones, bones[1:]):
        if (a.tail_local - a.head_local).normalized().dot((b.tail_local - b.head_local).normalized()) > 0.99999:
            raise ValueError(f'{b.name} and {a.name} are in one straight line: move the joint a few millimetres forward so the limb knows which way to bend')
    name = tip + '.ik'; end = rig.data.bones[tip].tail_local.copy(); size = rig.data.bones[tip].length
    vl = bpy.context.view_layer; old = vl.objects.active; vl.objects.active = rig
    with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[rig]):
        bpy.ops.object.mode_set(mode='EDIT')
        e = rig.data.edit_bones.new(name); e.head, e.tail = end, end + Vector((0, size * 0.5, 0)); e.use_deform = False
        tops = [x for x in rig.data.edit_bones if x.parent is None and x.name != name and not x.name.endswith('.ik')]
        if len(tops) == 1 and tops[0].name.lower() in ('root', 'master', 'origin'): e.parent = tops[0]      # the handle travels with the root, never with the hips
        bpy.ops.object.mode_set(mode='OBJECT')
    vl.objects.active = old
    rig.pose.bones[name].rotation_mode = 'QUATERNION'
    c = rig.pose.bones[tip].constraints.new('IK'); c.target, c.subtarget, c.chain_count = rig, name, chain      # chain 0 would drag the whole skeleton
    return rig.pose.bones[name]


def bind(mesh, rig, bone):
    """The whole object follows one bone: heads, eyes, buttons, props. No soft edges, no surprises."""
    _known(rig, [bone]); rig.data.bones[bone].use_deform = True
    for g in [g for g in mesh.vertex_groups if g.name in rig.data.bones and g.name != bone]: mesh.vertex_groups.remove(g)      # bound again: follow only the new bone
    g = mesh.vertex_groups.get(bone) or mesh.vertex_groups.new(name=bone); g.add(range(len(mesh.data.vertices)), 1.0, 'REPLACE')
    return _attach(mesh, rig)


def _known(rig, bones):
    missing = [b for b in bones if b not in rig.data.bones]
    if missing: raise KeyError(f'{rig.name} has no bone called {", ".join(missing)}. It has: {", ".join(rig.data.bones.keys())}')


def bind_chain(mesh, rig, bones, soft=0.5):
    """Bend smoothly along a chain: arms, legs, tails, long hair. Weights fade across each joint over `soft` of a bone's length."""
    _known(rig, bones); bpy.context.view_layer.update()
    B = [rig.data.bones[b] for b in bones]
    G = [mesh.vertex_groups.get(b) or mesh.vertex_groups.new(name=b) for b in bones]       # bound twice: the same groups again, not 'arm.001' that no bone reads
    for g in G: g.remove(range(len(mesh.data.vertices)))
    M = rig.matrix_world.inverted() @ mesh.matrix_world
    for v in mesh.data.vertices:
        p = M @ v.co; w = [1.0] + [0.0] * (len(B) - 1)
        for i in range(1, len(B)):                          # how far past each joint this point is
            j, axis = B[i].head_local, ((B[i].tail_local - B[i].head_local).normalized() + (B[i - 1].tail_local - B[i - 1].head_local).normalized()).normalized()
            r = soft * min(B[i].length, B[i - 1].length)
            t = max(0, min(1, (p - j).dot(axis) / (2 * r) + 0.5)); t = t * t * (3 - 2 * t)
            w[i] = w[i - 1] * t; w[i - 1] *= 1 - t
        for g, x in zip(G, w):
            if x > 0.001: g.add([v.index], x, 'REPLACE')
    return _attach(mesh, rig)


def twist(rig, bone, meshes=None, count=2, of=None):
    """Share a turn along a limb, so that it does not wring like a sweet wrapper. Call it after binding. For a forearm the turn is the
    hand's: twist(rig, 'forearm.L') puts `count` bones in it, the last of which turns with the hand and bends with the arm. For an upper arm or
    a thigh the turn is its own: twist(rig, 'upper arm.L', of='upper arm.L') holds the skin at the shoulder back. of: whose turn (default: the
    bone that hangs from this one's tip). meshes: what to split the weights of (default: all that this rig bends). Two bones keep a wrist at
    over 90 % of its thickness in a quarter turn, three at over 95 %. Returns the names of the new bones; they follow by themselves (a constraint, which exports bake)."""
    if count < 1: raise ValueError(f'twist: count={count} must be at least 1')
    _known(rig, [bone] + ([of] if of else [])); b = rig.data.bones[bone]
    if of is None:
        kids = [c for c in b.children if c.use_deform and 'twist' not in c and (c.head_local - b.tail_local).length < .1 * b.length]
        if len(kids) != 1: raise ValueError(f'twist: {bone} has {len(kids)} bones at its tip, so say whose turn to share with of=')
        of = kids[0].name
    if any(c.get('twist') == of for c in b.children): raise ValueError(f'twist: {bone} has twist bones already')
    own = of == bone; stem, dot, side = bone.rpartition('.'); names = [(f'{stem} twist {k}.{side}' if dot else f'{bone} twist {k}') for k in range(1, count + 1)]
    if meshes is None: meshes = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
    vl = bpy.context.view_layer; old = vl.objects.active; vl.objects.active = rig
    with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[rig]):
        bpy.ops.object.mode_set(mode='EDIT'); e = rig.data.edit_bones[bone]; a, d = e.head.copy(), e.tail - e.head
        for k, n in enumerate(names):
            t = rig.data.edit_bones.new(n); at = (count - 1 - k if own else k) / count; t.head, t.tail = a + d * at, a + d * (at + 1 / count); t.roll = e.roll; t.parent = e
        bpy.ops.object.mode_set(mode='OBJECT')
    vl.objects.active = old
    for k, n in enumerate(names):
        rig.data.bones[n]['twist'] = of; pb = rig.pose.bones[n]; pb.rotation_mode = 'QUATERNION'; c = pb.constraints.new('COPY_ROTATION'); c.target, c.subtarget = rig, of
        c.use_x = c.use_z = False; c.invert_y = own; c.euler_order = 'YXZ'; c.target_space = c.owner_space = 'LOCAL'; c.influence = (k + 1) / count      # Y first: the turn about the bone, whatever way the joint bends after it
    if 'order' in rig: o = list(rig['order']); i = o.index(bone) + 1 if bone in o else len(o); rig['order'] = o[:i] + names + o[i:]
    vl.update()
    for o in meshes: _share_turn(o, rig, bone)
    vl.update(); return names


def _twisters(rig, bone=None):
    """The twist bones of a bone in the order of how much they turn, or of every bone: {bone: names}."""
    if bone is None: return {b.name: t for b in rig.data.bones if (t := _twisters(rig, b.name))}
    share = lambda n: next((c.influence for c in rig.pose.bones[n].constraints if c.type == 'COPY_ROTATION'), 0)
    return sorted((c.name for c in rig.data.bones[bone].children if c.get('twist')), key=share)


def _share_turn(o, rig, bone):
    """Split the weights that a mesh has for a bone among it and its twist bones, by the place along the bone."""
    names = _twisters(rig, bone); count = len(names); own = rig.data.bones[names[0]]['twist'] == bone; b = rig.data.bones[bone]; a, d = b.head_local, b.tail_local - b.head_local
    g = o.vertex_groups.get(bone)
    if not g: return
    G = [g] + [o.vertex_groups.get(n) or o.vertex_groups.new(name=n) for n in names]; M = rig.matrix_world.inverted() @ o.matrix_world
    for x in G[1:]: x.remove(range(len(o.data.vertices)))
    for v in o.data.vertices:
        w = next((x.weight for x in v.groups if x.group == g.index), 0)
        if not w: continue
        t = (M @ v.co - a).dot(d) / d.length_squared; s = max(0, min(1, ((1 - t if own else t) - .1) / .75)) * count; k = min(int(s), count - 1); s -= k
        for x, y in ((G[k], w * (1 - s)), (G[k + 1], w * s)):
            if y > .0005: x.add([v.index], y, 'REPLACE')
        if k or s >= .9995: g.remove([v.index])
    _at_most(o, rig, 4)


def _at_most(mesh, rig, many):
    """Leave each point its `many` largest weights and bring them back to a sum of 1."""
    names = {g.index for g in mesh.vertex_groups if g.name in rig.data.bones}
    for v in mesh.data.vertices:
        w = sorted(((x.weight, x.group) for x in v.groups if x.group in names), reverse=True)
        if len(w) <= many: continue
        s = sum(x for x, _ in w[:many])
        for x, i in w[many:]: mesh.vertex_groups[i].remove([v.index])
        for x, i in w[:many]: mesh.vertex_groups[i].add([v.index], x / s, 'REPLACE')


PASSES = 300      # the most smoothing passes bind_auto makes by itself
TAIL = 0.03        # a bone that would move a point by less than this share is left out: far tails of the smoothing reach right across the trunk


def _four(W, B):
    """At most four bones a point, from weights that sum to 1 in every row. Cutting the fifth outright leaves a step where two neighbours
    rank their bones differently, and an edge tears there when a limb turns. Lowering every weight by the fifth removes the step but takes
    from all bones alike, which moves the blend between the large ones: the front of the chest then folded on some builds. So a bone fades
    out as it nears the fifth-largest weight (or TAIL, where that is larger), bones well above it are left alone, and what a bone loses goes
    to its parent bone, or on along the chain to the nearest bone that is kept: a point then moves as before unless the very joint
    between the two turns. Where nearly everything would fade (five or more bones with almost the same weight, and no kin kept), the
    plain cut to the four largest is used instead. A rig of four bones or fewer has nothing to limit and is returned as it came: the
    floor is there to keep neighbouring points alike where some have a fifth bone and some do not, which cannot happen on such a rig."""
    import numpy as np
    if W.shape[1] <= 4: return W
    s = np.maximum(np.sort(W, 1)[:, -5:-4] if W.shape[1] > 4 else 0, TAIL)
    keep = np.clip(W - s * (1 - np.clip((W - s) / (4 * s), 0, 1)) ** 2, 0, None) * (W > s)      # untouched from five times the floor, nothing at the floor
    takes = np.clip((W - s) / s, 0, 1); lost = W - keep; index = {b.name: i for i, b in enumerate(B)}; parent = []
    for b in B:
        p = b.parent
        while p is not None and p.name not in index: p = p.parent
        parent.append(index[p.name] if p is not None else -1)
    depth = [0] * len(B)
    for i in range(len(B)):
        j = i
        while parent[j] >= 0: depth[i] += 1; j = parent[j]
    gain = np.zeros_like(W); down = np.zeros_like(W)
    for i in sorted(range(len(B)), key=lambda i: -depth[i]):       # up the chain: to the parent as far as it is kept, the rest further up
        p = parent[i]
        if p < 0: down[:, i] = lost[:, i]
        else: gain[:, p] += lost[:, i] * takes[:, p]; lost[:, p] += lost[:, i] * (1 - takes[:, p])
    for i in sorted(range(len(B)), key=lambda i: depth[i]):        # what reached the top of a chain unplaced comes down again, to the children by their weights
        kids = [j for j in range(len(B)) if parent[j] == i]
        if kids:
            part = down[:, [i]] * W[:, kids] / np.maximum(W[:, kids].sum(1, keepdims=True), 1e-9)
            gain[:, kids] += part * takes[:, kids]; down[:, kids] += part * (1 - takes[:, kids])
    V = keep + gain; four = np.zeros_like(W); top = np.argsort(-W, 1, kind='stable')[:, :4]; np.put_along_axis(four, top, np.take_along_axis(W, top, 1), 1)
    a = np.clip(V.sum(1, keepdims=True) / (.5 * four.sum(1, keepdims=True)), 0, 1)
    return a * V / np.maximum(V.sum(1, keepdims=True), 1e-9) + (1 - a) * four / four.sum(1, keepdims=True)


WIDER = ((('thigh', 'upperleg', 'upleg'), 1.7), (('upperarm', 'uparm'), 1.6), (('neck',), 1.5))      # joints that blend over more than the usual width, and how many times more


def _wider(P, rig, B, depth, ask):
    """[(how much each point belongs to this joint, 0 to 1; how many times the usual width it blends over)]. Hip, shoulder and neck lie deeper under
    the skin than elbow, knee and ankle, and their skin is shared by three bones, so one width for the whole figure left them too sharp. Measured
    on the kit's bodies from 4.5 to 8 heads: the smallest face kept goes from 0.32 to 0.41 at the hip, from 0.19 to 0.30 there with limbs a third
    thicker, and from 0.25 to 0.50 at the neck. Elbow, knee and ankle only lose by it and keep the one width. A short limb has no room for it:
    a thigh under 2.5 times the usual depth long (3.5 heads) gets none, for there the blend of the hip would reach the knee."""
    import numpy as np, rig_check
    names = [b.name for b in B]; out = []; at = {}
    for words, times in WIDER:
        for s in ('.L', '.R') if words != ('neck',) else ('',):
            name = rig_check._find(rig, words, s)
            if name in names: b = rig.data.bones[name]; room = max([b.length] + [c.length for c in b.children if words == ('neck',)]) / max(depth, 1e-9); at[name] = 1 + (times - 1) * min(1, max(0, (room - 2.5) / 1.5))
    for name, times in {**at, **ask}.items():
        if name not in names or times <= 1.001: continue
        far = np.linalg.norm(P - np.array(rig.data.bones[name].head_local), axis=1); size = float(np.sort(far)[:max(8, len(P) // 100)].mean()); out.append((np.exp(-(far / (1.5 * max(size, 1e-9))) ** 2), times))
    return out


def _own(mesh, B):
    """The points that came with weights of their own (the hands of figure.retopo(fingers=True)): which they are, and a row of weights for each point."""
    import numpy as np
    n = len(mesh.data.vertices); at = np.zeros(n, bool); W = np.zeros((n, len(B))); ready = mesh.data.attributes.get('own weights')
    if not ready: return at, W
    ready.data.foreach_get('value', at); own = {g.index: i for i, b in enumerate(B) if (g := mesh.vertex_groups.get(b.name))}
    for i in np.nonzero(at)[0]:
        for g in mesh.data.vertices[int(i)].groups:
            if g.group in own: W[i, own[g.group]] = g.weight
    at &= W.sum(1) > .5; W[at] /= W[at].sum(1, keepdims=True); W[~at] = 0; return at, W


def bind_auto(mesh, rig, bones=None, reach=2.0, smooth=None, blend=1.3):
    """Weights for a whole figure from the distance to each bone, limited to the nearest few and smoothed over the skin. It needs no closed
    or clean mesh, so it works where Blender's automatic weights fail, and it holds where those fold: on the kit's default bodies from 3.5
    to 8 heads every joint keeps over a fifth of every face in rig_check.stress, collarbone, shoulders and hips included (ten builds across
    that range are tested). Other builds, and skins much
    finer or coarser than the kit's, hold less well: run rig_check.stress and see. A bone counts only where a straight line to it stays
    inside the body. blend: how wide the blend at a joint is, in the usual depth of the bones under the skin: one width for the whole
    mesh, so thin parts (fingers, tails) blend wider for their size than thick ones, and more at the hips, the shoulders and the neck of a
    person (_wider). blend={'thigh.L': 2.6} sets the width at the joint where that bone begins, and leaves the rest. smooth=N sets the smoothing passes by hand instead.
    A point follows at most four bones (see _four): on a rig of five bones or more, a bone that would carry under TAIL (3 %) of a point
    is left out and what a bone loses goes to its parent, along its own chain only. A rig of up to four bones is not touched by this.
    Weights are stored to three decimals. The fingers of figure.retopo(fingers=True) bring their weights with them, and keep them.
    A rig with twist bones (twist()) can be bound again: they get their share of the new weights.
    Until this version the defaults were reach=1.7, smooth=12, which give the old, narrower weights. Weights cannot part limbs that are one
    skin: where legs or arms are fused to each other or the body, model a gap first."""
    import numpy as np
    bpy.context.view_layer.update(); ask, blend = (blend, 1.3) if isinstance(blend, dict) else ({}, blend); _known(rig, [*(bones or []), *ask])
    ask = {b: w / blend for b, w in ask.items()}
    B = [rig.data.bones[b] for b in (bones or [b.name for b in rig.data.bones if b.use_deform and b.name != 'root']) if not rig.data.bones[b].get('twist') and not rig.data.bones[b].get('face sheet')]      # a twist bone lies on another one, and gets its share at the end; the control bone of a face sheet (sheet.py) moves no skin
    me = mesh.data; n = len(me.vertices); M = np.array(rig.matrix_world.inverted() @ mesh.matrix_world)
    P = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', P); P = P.reshape(n, 3) @ M[:3, :3].T + M[:3, 3]
    D = np.empty((n, len(B))); Q = []
    for i, b in enumerate(B):
        a, c = np.array(b.head_local), np.array(b.tail_local); d = c - a; t = np.clip((P - a) @ d / max(d @ d, 1e-9), 0, 1)
        Q.append(a + t[:, None] * d); D[:, i] = np.linalg.norm(P - Q[i], axis=1)        # Q: the nearest point of each bone to each point of the skin
    D0 = D.copy()
    k = D.min(1, keepdims=True) + 1e-5
    if len(me.polygons):                                    # a bone counts only where a straight line to it stays inside the body: without this a
        from mathutils.bvhtree import BVHTree               # hand that hangs beside the thigh takes the thigh's weight, and short limbs pull on each other
        tree = BVHTree.FromPolygons([Vector(q) for q in P], [tuple(f.vertices) for f in me.polygons]); eps = 1e-3 * float(np.ptp(P, 0).max())
        order = np.argsort(D0, 1)
        for i in range(n):                                  # nearest bone first: the first one in sight sets how far the others may be
            p = Vector(P[i]); seen = None
            for j in order[i]:
                if seen is not None and D0[i, j] >= reach * seen: break
                v = Vector(Q[j][i]) - p; far = v.length
                if far > 2 * eps and tree.ray_cast(p + v * (eps / far), v, far - eps)[0] is not None: D[i, j] = np.inf
                elif seen is None: seen = D0[i, j]
            if seen is None: D[i] = D0[i]                   # no bone in sight (deep in a fold, or an open mesh): by distance, as before
        k = D.min(1, keepdims=True) + 1e-5
    set_, given = _own(mesh, B)
    if set_.any():                                          # distance cannot tell one finger from the next: such points keep what they were built with
        have = given.any(0); D[np.ix_(~set_, [i for i in range(len(B)) if have[i] and any(have[j] and x == B[i].parent for j, x in enumerate(B))])] = np.inf; k = D.min(1, keepdims=True) + 1e-5
    W = np.clip((reach - D / k) / (reach - 1), 0, 1) ** 2
    if set_.any(): W[set_] = given[set_]
    E = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get('vertices', E); E = E.reshape(-1, 2)
    if len(E):
        both = np.concatenate([E, E[:, ::-1]]); both = both[np.argsort(both[:, 0], kind='stable')]; deg = np.bincount(both[:, 0], minlength=n)
        NB = np.full((n, max(int(deg.max()), 1)), n); NB[both[:, 0], np.arange(len(both)) - np.repeat(np.cumsum(deg) - deg, deg)] = both[:, 1]      # each point's neighbours, padded with a row of zeros
        mean = lambda X, rows: np.concatenate([X, np.zeros_like(X[:1])])[NB[rows]].sum(1) / deg[rows].clip(1).reshape((-1,) + (1,) * (X.ndim - 1))
        auto = smooth is None
        if auto:                                            # how far the blend reaches is set by the figure, not by how fine its mesh is: `blend`
            e = float(np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1).mean())     # times the usual depth of the bones under the skin, in steps of the usual edge
            smooth = int(np.clip((blend * float(np.median(D0.min(1))) / max(e, 1e-9)) ** 2, 6, PASSES))
        rows = np.nonzero(deg)[0]
        for _ in range(int(smooth)):
            W[rows] = (W[rows] + mean(W, rows)) / 2
            if set_.any(): W[set_] = given[set_]
        for near, times in _wider(P, rig, B, float(np.median(D0.min(1))), ask) if auto else []:      # the joints that need more than that one width: more passes, only there
            more = near * (times ** 2 - 1); reach_ = np.nonzero((more > .02) & (deg > 0))[0]; n_ = int(min(np.ceil(smooth * (times ** 2 - 1)), 2 * PASSES)); rate = (more[reach_] / max(times ** 2 - 1, 1e-9) / 2)[:, None]
            for _ in range(n_):
                W[reach_] += rate * (mean(W, reach_) - W[reach_])
                if set_.any(): W[set_] = given[set_]
    side = np.array([0 if bpy.utils.flip_name(b.name) == b.name else (1 if (b.head_local.x + b.tail_local.x) > 0 else -1) for b in B])
    wide = 0.05 * max(float(np.ptp(P[:, 2])), float(np.ptp(P[:, 0])), 1e-6)       # distance alone lets a left thigh pull on the right one: a point takes
    for s in (1, -1):                                       # less and less from the bones of the other side as it leaves the middle, and nothing beyond
        t = np.clip(P[:, 0] * s / wide, 0, 1); keep = 1 - t * t * (3 - 2 * t); other = side == -s
        if other.any():
            V = W.copy(); V[:, other] *= keep[:, None]; ok = V.sum(1) > 1e-6; W[ok] = V[ok]
    W = _four(W / W.sum(1, keepdims=True), B)
    Q = np.round(W, 3); Q[np.arange(n), Q.argmax(1)] += 1 - Q.sum(1); Q = np.round(Q, 3)      # rounding must not leave a point at 0.999 or 1.001. Two decimals were too coarse: a step of 0.01 folds a small face on the hip
    for i, b in enumerate(B):
        g = mesh.vertex_groups.get(b.name) or mesh.vertex_groups.new(name=b.name)
        g.remove(range(n)); q = Q[:, i]                     # equal weights are added together, which is much faster
        for w in np.unique(q[q > 0]): g.add(np.nonzero(q == w)[0].tolist(), float(w), 'REPLACE')
    for bone in _twisters(rig):
        if mesh.vertex_groups.get(bone) and any(b.name == bone for b in B): _share_turn(mesh, rig, bone)
    return _attach(mesh, rig)


def copy_weights(source, mesh, rig):
    """Give clothes the weights of the nearest skin beneath, so they bend with it and never poke through more than the body does."""
    from mathutils.kdtree import KDTree
    bpy.context.view_layer.update()
    t = KDTree(len(source.data.vertices)); S = source.matrix_world
    for v in source.data.vertices: t.insert(S @ v.co, v.index)
    t.balance(); names = [g.name for g in source.vertex_groups]; G = {k: mesh.vertex_groups.get(k) or mesh.vertex_groups.new(name=k) for k in names}
    for v in mesh.data.vertices:
        w = {}
        for _, i, d in t.find_n(mesh.matrix_world @ v.co, 3):
            for g in source.data.vertices[i].groups: w[g.group] = w.get(g.group, 0) + g.weight / (d + 1e-4)
        s = sum(w.values()) or 1
        for g, x in w.items(): G[names[g]].add([v.index], x / s, 'REPLACE')
    return _attach(mesh, rig)


def carry_weights(source, mesh, rig):
    """Give a finer skin the weights of a coarser one of the same shape: each point takes the weights of the nearest place on the source,
    blended across the face it lies on, so the blend at every joint keeps the width it had. For the light skin subdivided: bind
    figure.retopo(body, subdivide=0) with bind_auto, then carry its weights onto figure.retopo(body, subdivide=1). Bound directly, the finer skin
    stretches one short edge under the arm in a shrug (2.5 to 2.9 times); carried, it stays under 1.6 from five heads up. copy_weights is
    the one for clothes: it takes the nearest points, which is right for a garment that stands off the skin."""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    from mathutils.interpolate import poly_3d_calc
    bpy.context.view_layer.update()
    B = [b for b in rig.data.bones if source.vertex_groups.get(b.name)]; index = {source.vertex_groups[b.name].index: i for i, b in enumerate(B)}
    if not B or not len(source.data.polygons): raise ValueError(f'carry_weights: {source.name} has no faces or no weights for the bones of {rig.name}. Bind it first with bind_auto')
    S = np.zeros((len(source.data.vertices), len(B)))
    for v in source.data.vertices:
        for g in v.groups:
            if g.group in index: S[v.index, index[g.group]] = g.weight
    co = [source.matrix_world @ v.co for v in source.data.vertices]; faces = [tuple(p.vertices) for p in source.data.polygons]; tree = BVHTree.FromPolygons(co, faces)
    n = len(mesh.data.vertices); W = np.zeros((n, len(B)))
    for v in mesh.data.vertices:
        p, _, face, _ = tree.find_nearest(mesh.matrix_world @ v.co); corners = faces[face]
        W[v.index] = sum(w * S[i] for w, i in zip(poly_3d_calc([co[i] for i in corners], p), corners))
    at, given = _own(mesh, B); W[at] = given[at]            # between two fingers the nearest place on the source may be the wrong finger
    total = W.sum(1, keepdims=True); W = _four(W / np.where(total > 1e-9, total, 1), B)      # a face's corners can bring more than four bones between them
    Q = np.round(W, 3); Q[np.arange(n), Q.argmax(1)] += (1 - Q.sum(1)) * (total[:, 0] > 1e-9); Q = np.round(Q, 3)
    for i, b in enumerate(B):
        g = mesh.vertex_groups.get(b.name) or mesh.vertex_groups.new(name=b.name); g.remove(range(n)); q = Q[:, i]
        for w in np.unique(q[q > 0]): g.add(np.nonzero(q == w)[0].tolist(), float(w), 'REPLACE')
    return _attach(mesh, rig)


def _attach(mesh, rig):
    bpy.context.view_layer.update()
    arm = [m for m in mesh.modifiers if m.type == 'ARMATURE']
    if arm: arm[0].object = rig                             # bound to another rig before: follow the new one
    else:
        first = max([i + 1 for i, m in enumerate(mesh.modifiers) if m.type == 'MIRROR'], default=0)
    if any(m.type == 'MIRROR' for m in mesh.modifiers):     # Mirror hands the copied half to the partner group, but only if that group exists
        for g in list(mesh.vertex_groups):
            o = bpy.utils.flip_name(g.name)
            if o != g.name and o in rig.data.bones and o not in mesh.vertex_groups: mesh.vertex_groups.new(name=o)
    if not arm:
        a = mesh.modifiers.new('Armature', 'ARMATURE'); a.object = rig
        mesh.modifiers.move(len(mesh.modifiers) - 1, first)  # after Mirror (or the copied half repeats the first half's pose), before bevel, smooth and outline
    world = mesh.matrix_world.copy(); mesh.parent = rig; mesh.matrix_parent_inverse = rig.matrix_world.inverted(); mesh.matrix_world = world
    return mesh


def pose(rig, bone, rotate=None, move=None, stretch=None, meant=False):
    """Keys for one bone. rotate {frame: (x, y, z) degrees about the WORLD axes at rest}, so x is always a nod and z always a turn, however the
    bone was drawn. move {frame: (x, y, z)} in the rig's own units (metres, unless it is scaled). stretch {frame: s} squash and stretch along the bone, keeping its volume.
    Precisely, they are the armature's own axes, which are the world's where its object is not turned. On a person's rig (joints.person, by its names) whose trunk follows another
    axis than Z, as FBX files often have it, they are those of the figure standing upright and facing -Y; on any other rig the armature's own, so turn such a rig upright and apply that first.
    Between two keys a bone takes the short way round, so keep them under 120 degrees apart: for a half turn or a full spin add keys in
    between (0, 120, 240, 360). A stretched bone passes its stretch to its children.
    On a person's rig the turn is held against what people's joints do (joints.LIMITS): past the measured mean it is said, and past the most that was ever
    measured, or a knee bent sideways, it is refused and nothing is keyed. meant=True: the pose is meant, so key it and say nothing; joints.check
    remembers it for these frames, as far as it goes here."""
    import joints
    pb = rig.pose.bones[bone]; up = joints.upright(rig) if meant is not None else Matrix.Identity(3); rest = up @ pb.bone.matrix_local.to_3x3(); turns = {f: Euler([math.radians(a) for a in e], 'XYZ').to_matrix() for f, e in (rotate or {}).items()}      # meant=None: a helper that has asked already, and turned its angles itself
    if turns and pb.rotation_mode != 'QUATERNION': raise ValueError(f'pose: {bone} is set to rotation mode {pb.rotation_mode}, and the keys of pose are quaternions, which would move nothing. Set {rig.name}.pose.bones["{bone}"].rotation_mode = "QUATERNION" first. Nothing was keyed')
    past = joints.allow(rig, bone, turns) if turns and meant is False else []
    if any(f.severity == 'must fix' for f in past): raise ValueError('pose: ' + '; '.join(f for f in past if f.severity == 'must fix') + '. Nothing was keyed')
    if past: finding.show(past, '  ')
    for f, e in (rotate or {}).items():
        q = Euler([math.radians(a) for a in e], 'XYZ').to_matrix()
        pb.rotation_quaternion = (rest.inverted() @ q @ rest).to_quaternion(); pb.keyframe_insert('rotation_quaternion', frame=f)
    for f, v in (move or {}).items():
        pb.location = rest.inverted() @ Vector(v); pb.keyframe_insert('location', frame=f)
    for f, s in (stretch or {}).items():
        k = 1 / math.sqrt(max(s, 0.05)); pb.scale = (k, s, k); pb.keyframe_insert('scale', frame=f)
    same_way(rig)
    if turns and meant is not None: joints._mean_it(rig, {bone: turns}, meant)
    return pb


def same_way(rig):
    """Keep neighbouring quaternion keys on the same side, or the bone spins the long way round between them."""
    rows = {}
    for c in of(rig):
        if c.data_path.endswith('rotation_quaternion'): rows.setdefault(c.data_path, {})[c.array_index] = c
    for q in rows.values():
        if len(q) < 4: continue
        n = min(len(q[i].keyframe_points) for i in range(4)); prev = None
        for k in range(n):
            v = [q[i].keyframe_points[k].co[1] for i in range(4)]
            if prev and sum(a * b for a, b in zip(v, prev)) < 0:
                v = [-x for x in v]
                for i in range(4): q[i].keyframe_points[k].co[1] = v[i]
            prev = v
        for i in range(4): q[i].update()


# ------------------------------------------------------------------ the parts that arrive late
def follow(rig, bones, loop, start=1, stiff=2.2, damp=0.32, hang=0.35, limit=40, steps=6):
    """Overlap for tails, ears, hair, skirts, antennae: each bone's tip is a small weight on a spring, dragged along by its parent, so it trails a
    movement and swings on after it stops. Run after the main poses are keyed. The clip is repeated until the swing settles into the loop,
    so the join is clean. stiff: swings a second. damp: 0.15 whippy, 0.6 heavy. hang: 1 hangs straight down, 0 keeps the drawn angle."""
    sc = bpy.context.scene; fps = sc.render.fps; B = rig.data.bones
    down = (rig.matrix_world.to_3x3().inverted() @ Vector((0, 0, -1))).normalized()       # the world's down, seen from a rig that may be turned
    rest = {b: B[b].matrix_local.copy() for b in B.keys()}
    for name in bones:                                      # root first, so each link hangs from one that has already settled
        b, p = B[name], B[name].parent
        r0, t0 = b.head_local.copy(), b.tail_local.copy(); goal = []
        for f in range(start, start + loop):
            sc.frame_set(f)
            D = rig.pose.bones[p.name].matrix @ rest[p.name].inverted() if p else Matrix()
            a = D @ r0; goal.append((a, (D @ t0).lerp(a + down * b.length, hang) if hang else D @ t0, D.to_quaternion()))
        base = [((g[1] - g[0]).normalized()) for g in goal]
        w = 2 * math.pi * stiff / fps / steps; x, v, tips = goal[0][1].copy(), Vector(), [None] * loop
        for _ in range(4):
            for i in range(loop):
                for k in range(steps):
                    g = goal[i - 1][1].lerp(goal[i][1], (k + 1) / steps); v += (g - x) * w * w - v * 2 * damp * w; x += v
                tips[i] = x.copy()
        R = rest[name].to_3x3(); d0 = (t0 - r0).normalized(); pb = rig.pose.bones[name]; prev = None
        for i in range(loop + 1):
            a, _, q = goal[i % loop]; d = q.inverted() @ (tips[i % loop] - a).normalized()
            rot = d0.rotation_difference(d); ax, an = rot.to_axis_angle(); an = max(-math.radians(limit), min(math.radians(limit), an))
            local = (R.inverted() @ Quaternion(ax, an).to_matrix() @ R).to_quaternion()
            if prev and local.dot(prev) < 0: local.negate()
            prev = local; pb.rotation_quaternion = local; pb.keyframe_insert('rotation_quaternion', frame=start + i)
    return rig


# ------------------------------------------------------------------ checks and output
def _posed(rig):
    """Refuse a rig that shows its rest pose whatever the clip says: every look at it would find nothing wrong."""
    if rig.type != 'ARMATURE': return
    if rig.mode == 'EDIT': raise ValueError(f'{rig.name} is in edit mode and so does not move: leave it first (bpy.ops.object.mode_set(mode="OBJECT"))')
    if rig.data.pose_position == 'REST': raise ValueError(f'{rig.name} is set to show its rest position and so does not move: {rig.name}.data.pose_position = "POSE"')


def _mm(x):
    """A length in words, small ones with the digits they need: 35 mm, 0.28 mm."""
    return f'{x * 1000:.0f} mm' if x >= .001 or x < 1e-5 else f'{x * 1000:.2g} mm'


def _track(target, first, last):
    """Where the posed thing is on every frame from first to last, constraints, IK and drivers included: (names, frames x names x 4 points x 3).
    Of a bone: its head, its tail and two points off to its sides, which show a turn about its own length, and a stretch. Bones that only
    steer are left out. Of any other object: its origin and a point on each of its axes, half its size away."""
    import numpy as np
    _posed(target); sc = bpy.context.scene; now = sc.frame_current, sc.frame_subframe; rows = []
    bones = [b for b in target.pose.bones if b.bone.use_deform] or list(target.pose.bones) if target.type == 'ARMATURE' else []
    half = max(max(k) - min(k) for k in zip(*target.bound_box)) / 2 or .5
    try:
        for f in range(first, last + 1):
            sc.frame_set(f); M = target.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
            rows.append([[M @ p for p in (b.head, b.tail, *(b.head + b.matrix.col[k].xyz * b.bone.length / 2 for k in (0, 2)))] for b in bones]
                        or [[M.translation, *(M.translation + M.col[k].xyz * half for k in (2, 0, 1))]])
    finally: sc.frame_set(now[0], subframe=now[1])
    return [b.name for b in bones] or [target.name], np.array([[[tuple(p) for p in b] for b in r] for r in rows], float)


def _size(P):
    """How large the thing is on its first frame, in metres: what a jump or a movement is held against."""
    A = P[0].reshape(-1, 3); return float((A.max(0) - A.min(0)).max()) or 1.0


def _seam(names, P, tolerance=0.02):
    """(the largest jump of the posed skeleton from the last frame to the first in metres, the bone that makes it, the findings)."""
    import numpy as np
    far = lambda A: np.linalg.norm(A, axis=-1).max(-1)      # of a bone's four points, the one that moves most
    size = _size(P); least = .05 * size; span = np.maximum(np.linalg.norm(P.max(0) - P.min(0), axis=-1).max(-1), least); jump = far(P[-1] - P[0]); worst = int(jump.argmax()); bad = []
    off = [i for i in np.argsort(-jump) if jump[i] > min(tolerance * span[i], .01 * size)]; rest = lambda k: f' and {len(k) - 1} more' if len(k) > 1 else ''
    if off: bad.append(should(f'the posed skeleton jumps {_mm(jump[off[0]])} at the join: {names[off[0]]}{rest(off)}', 'Unless it is meant to travel: where the keys close, look at what else moves the bone (an IK target, a constraint, a driver) and make that end where it began'))
    elif len(P) > 3:
        turn = far((P[1] - P[0]) - (P[-1] - P[-2])); rough = far(P[2:] - 2 * P[1:-1] + P[:-2]).max(0)
        off = [i for i in np.argsort(-turn) if turn[i] > .05 * span[i] and turn[i] > 2.5 * rough[i]]
        if off: bad.append(should(f'the posed skeleton changes speed at the join: {names[off[0]]}{rest(off)}', 'Let what moves it rest there, or keep it moving the same way through it; a leg on IK that is all but straight there snaps, so keep the knee a little bent'))
    return float(jump[worst]), names[worst], bad


def loop_notes(target, length, start=1, tolerance=0.02, posed=False):
    """The findings (finding.py) of a loop: the frame after the last must equal the first, in place and in speed. [] when it closes.
    A should fix, never a must: a walk that travels ends in another place on purpose. posed=True also compares the skeleton as it is posed
    on the two frames: a foot that reaches for a stone which has moved on jumps, though every curve of the rig closes."""
    bad = []                                                # speed counts only if the join is much rougher than every other frame: a loop that
                                                            # eases out of its first key and into its last is twice as rough there, and is fine
    for c in of(target):
        a, b = c.evaluate(start), c.evaluate(start + length); what = f'{c.data_path}[{c.array_index}]'
        va, vb = c.evaluate(start + 1) - a, b - c.evaluate(start + length - 1)
        span = max((k.co[1] for k in c.keyframe_points), default=0) - min((k.co[1] for k in c.keyframe_points), default=0)
        rough = lambda: max(abs(c.evaluate(f + 1) - 2 * c.evaluate(f) + c.evaluate(f - 1)) for f in range(start + 1, start + length))
        if abs(a - b) > tolerance * max(span, 0.05): bad.append(should(f'{what} jumps by {b - a:+.3f} at the join', f'Key the first pose again on frame {start + length}, unless it is meant to travel'))
        elif abs(va - vb) > 0.05 * max(span, 0.05) and abs(va - vb) > 2.5 * rough(): bad.append(should(f'{what} changes speed at the join', 'Let the motion rest there (ease), or keep it moving the same way through it'))
    if posed: bad += _seam(*_track(target, start, start + length), tolerance)[2]
    return finding.about(bad, target.name, 'motion.loop_notes')


def check_loop(target, length, start=1, tolerance=0.02, posed=False):
    """loop_notes, printed. True when the loop closes; loop_notes gives the findings themselves, for a file or a list of what to fix first."""
    bad = loop_notes(target, length, start, tolerance, posed)
    print(f'Loop of {length} frames: ' + ('closes cleanly' if not bad else f'{len(bad)} problems')); finding.show(bad[:12], '  ')
    return not bad


def export_gltf(path, rig, meshes=None, check=True, props=()):
    """Write the rig, its skinned meshes and every clip to a .glb (or .gltf) that a game engine or web viewer reads the same way Blender shows
    it: only this character, clips starting at time 0 under their own names, the rest pose as the bind pose, helper bones left out.
    A looping game clip keeps the repeated pose as its last key (render frames stop one short, a game clip does not). Returns
    rig_check.gltf_report(path): what the file really contains, with notes on anything lost.
    Sockets (socket(), or any empty parented to a bone) are written as nodes under their joints. Events (event(), or pose markers) are written
    beside the file (fish.events.json) as seconds from the start of their clip. props: names of custom properties of the rig, the meshes and
    the sockets to write as the extras of their nodes; no others are written.
    The file holds the mesh, the skin, the shape keys and the clips. It does not hold a look that Blender works out: a cel material arrives white,
    a procedural one blank, and an outline made by a modifier (toon.ink) is not written. The notes say so for each; toon.ink_mesh puts the
    outline in the mesh, where it is exported as a second part of the same mesh.
    When the meshes have toon materials or outlines, the look is written beside the file (fish.glb: fish.look.json, see look.py): the colours,
    the shadow edge, the light and the outline widths, for the engine to rebuild. The report's 'look' is its path, or None."""
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise RuntimeError('This Blender has no glTF exporter: enable the add-on "glTF 2.0 format" (io_scene_gltf2).')
    meshes = meshes or [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
    held = gamedata.Carried(rig, meshes, props); held.unchosen(); clips = _events([rig, *meshes, *_faces(meshes)])
    vl = bpy.context.view_layer; before = [(o, o.select_get()) for o in vl.objects]; active = vl.objects.active
    vl.objects.active = rig; faint, veiled = [], set()                      # the exporter writes the tint of a sheen and forgets its weight: for as long as it runs, the tint is as faint as the sheen
    for m in {s.material for o in meshes for s in o.material_slots if s.material and s.material.node_tree}:
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED' and not n.inputs['Sheen Weight'].is_linked and not n.inputs['Sheen Tint'].is_linked and 0 < (w := n.inputs['Sheen Weight'].default_value) < 1:
                t = n.inputs['Sheen Tint']; faint.append((t, was := tuple(t.default_value))); t.default_value = [c * w for c in was[:3]] + [1]
            elif n.type == 'BSDF_PRINCIPLED' and (n.inputs['Sheen Weight'].is_linked or 0 < n.inputs['Sheen Weight'].default_value < 1) or n.type == 'GROUP' and n.node_tree and any(x.type == 'BSDF_PRINCIPLED' and 0 < x.inputs['Sheen Weight'].default_value < 1 for x in n.node_tree.nodes): veiled.add(m.name)
    # normals held in the object (a head with eyes set in, after toon.round_normals) stay as they are: worked out from the folded lids, the
    # normals of the morph targets would turn the shading of a blink into patches
    fixed = {'export_morph_normal': False} if any(o.data.shape_keys and (n := o.data.attributes.get('custom_normal')) and n.data_type == 'FLOAT_VECTOR' for o in meshes) else {}
    try:
        with held.ready():
            for o in vl.objects: o.select_set(o == rig or o in meshes or o in held.sockets)
            bpy.ops.export_scene.gltf(filepath=path, export_format='GLB' if path.lower().endswith('.glb') else 'GLTF_SEPARATE', use_selection=True,
                                      export_anim_slide_to_zero=True, export_anim_single_armature=False, export_def_bones=any(not b.use_deform for b in rig.data.bones), export_rest_position_armature=True, **fixed)
    except RuntimeError as e:                               # Blender 5.0 stops at a strip that has lost its slot, 5.3 leaves the clip out
        bare = [a.name for o in [rig, *_faces(meshes)] for a, slot in _clips(o).items() if slot is None and curves(a)]
        if bare: raise RuntimeError(f'the glTF exporter stopped, and the clip {", ".join(bare[:3])} has no slot on its strip. Give the strip its slot: strip.action_slot = strip.action_suitable_slots[0]') from e
        raise
    finally:
        for t, was in faint: t.default_value = was
        for o, was in before: o.select_set(was)
        vl.objects.active = active
    gamedata.patch_gltf(path, held.values(), {held.name(o) for o in held.sockets}); timed, late = gamedata.write_events(path, clips, gamedata.spans_gltf(path), bpy.context.scene.render.fps_base); held.notes += late
    import look                                             # a toon material and a modifier's outline are not in the file: they go in a file beside it
    said, written = [], None
    if look.drawn(meshes):
        try: lk = look.write(meshes, look.beside(path), glb=path, quiet=True); said, written = lk['notes'], lk['path']
        except (OSError, ValueError) as e:
            old = f'. The {os.path.basename(look.beside(path))} that is there is from before and describes another look: delete it' if os.path.isfile(look.beside(path)) else ''
            said = [should(f'the look file was not written, so an engine has nothing to rebuild the cel look from: {e}{old}', 'Put that right and call toon.look(meshes, path)')]
    elif os.path.isfile(look.beside(path)): said = [should(f'{os.path.basename(look.beside(path))} lies beside the file and nothing here is drawn as cel: it is from an earlier export', 'Delete it, or an engine will apply it')]
    if not check:
        finding.show(finding.about(held.notes + said, os.path.basename(path), 'motion.export'), '  '); return path
    import rig_check
    r = rig_check.gltf_report(path, held=[a.name for a in _held([rig, *_faces(meshes)])])
    keys = max((len(o.data.shape_keys.key_blocks) - 1 for o in meshes if o.data.shape_keys), default=0)
    if r['joints']:
        for owner, who in [(rig, rig.name), *((o.data.shape_keys, o.name) for o in meshes if o.data.shape_keys)]: r['notes'] += _compare(owner, who, {a: a.name in r['animations'] for a in _clips(owner)})
    lines = [o.name for o in meshes if any(m.type == 'SOLIDIFY' and m.use_flip_normals and m.show_viewport for m in o.modifiers)]
    if lines: r['notes'].append(should(f'the ink line of {", ".join(lines[:4])} is a modifier, so it is not in the file' + (' (applying modifiers would write it and throw the shape keys away)' if keys else '') + '. toon.ink_mesh(obj, width) puts the line in the mesh itself, where it is exported with the same skin and shape keys; or let the engine draw its outline'))
    if veiled: r['notes'].append(should(f'the sheen of {", ".join(sorted(veiled)[:4])} is wired to other nodes or sits in a node group: the file holds it at full strength, a white veil', 'Bake the material (hero.build), or give the sheen one plain strength'))
    if keys > r['shape_keys']: r['notes'].append(must(f'{keys} shape keys in Blender, {r["shape_keys"]} in the file: a modifier other than Armature stops them from being written', 'Apply or remove it first'))
    r['look'] = written; r['notes'] += said + held.notes + held.check(r, clips) + leaving.carried(meshes); r['events_file'] = timed
    print(f'{path}: {r["joints"]} joints, clips {r["animations"] or "none"}{_carried(r)}'); finding.show(finding.about(r['notes'], os.path.basename(path), 'motion.export'), '  ')
    return r


def export_fbx(path, rig=None, meshes=None, check=True, props=()):
    """Write a character (rig, skinned meshes, each clip of the rig as a take) or, with rig=None, plain meshes to a binary .fbx set up for
    a game engine, and return rig_check.fbx_report(path) with notes on what was lost or will arrive wrong.

    The settings, each because the default breaks something (the first one measured in Godot 4.6, tests/test_viewers.py):
      scale        "FBX Units Scale": the file counts in metres and no node carries a scale. Blender's default writes centimetres and
                   scale 100 on the rig: it stands at the right size in the engine, and everything attached to the rig node is 100 times off
      triangles    cut as Blender draws them (rig_check.cut_for_fbx), so the engine and a baked normal map agree on how each quad was
                   cut. The exporter's own cut takes other diagonals and loses normals that were set by hand or weighted
      pictures     copied into the file; a picture that exists only in memory cannot be, and is named in the notes
      bones        deform bones only when the rig has helpers, and no leaf bones at the tips
      smoothing    by face, which engines ask for
    Shape keys: an object that has them is written with its modifiers left out (Blender cannot apply both); the notes say which.
    Sockets, events and props= as for export_gltf: sockets are null nodes under their bones, events lie beside the file with the takes' names.
    With sockets every key is written (Blender thins them by default, which moved a socket 1.1 mm in Godot), so the file is larger.
    Takes are named "<rig>|<action>" by the exporter. A look that Blender works out (cel, procedural) is not in any file: the notes
    name each such material, as export_gltf does.

    What stands behind this: the file is read back here, opened in Godot 4.6 and opened again in Blender by the tests. Unreal,
    Unity and Maya were not run. Each has settings of its own on the import side that this file cannot fix (Unity's "Convert
    Units" and bake-axis switches, Unreal's import scale and what it takes for the root bone, Maya's working unit and up axis):
    look at the first import there before building on it."""
    if not hasattr(bpy.ops.export_scene, 'fbx'): raise RuntimeError('This Blender has no FBX exporter: enable the add-on "FBX format" (io_scene_fbx).')
    if rig is None and not meshes: raise ValueError('export_fbx needs a rig, or a list of meshes to write without one')
    meshes = list(meshes or [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)])
    import rig_check
    with rig_check.out_of_edit(meshes): return _export_fbx(path, rig, meshes, check, props)


def _export_fbx(path, rig, meshes, check, props):
    import rig_check
    notes = _handover(rig, meshes) + leaving.carried(meshes)
    keyed = [o for o in meshes if o.data.shape_keys]
    for o in keyed if rig is None else ():
        bent = [m.object for m in o.modifiers if m.type == 'ARMATURE' and m.show_viewport and m.object]
        if any(b.matrix_basis != Matrix() for a in bent for b in a.pose.bones): notes.append(note(f'{o.name} has shape keys, so it is written at rest, not in the pose it is in'))
    held = gamedata.Carried(rig, meshes, props, fbx=True); held.unchosen(); clips = _events([rig], lambda a: _take(rig, a)) if rig else {}
    for a in (a for o in _faces(meshes) for a in _clips(o) if a.pose_markers and not (rig and a in _clips(rig))):
        held.notes.append(must(f'the events of {a.name} are not written: FBX has takes for the rig only, and this is a clip of shape keys', 'Put the markers on a clip of the rig, or write a glTF'))
    for a in sorted({a for o in meshes for a in _clips(o) if a.pose_markers and not (rig and a in _clips(rig))}, key=lambda a: a.name):
        held.notes.append(should(f'the events of {a.name} are not written: ' + ('FBX has takes for the rig only, and this is a clip of a mesh' if rig else 'without a rig this export writes no clips'), 'Put the markers on a clip of the rig, or write a .glb (export.prop for a prop)'))
    vl = bpy.context.view_layer; before = [(o, o.select_get()) for o in vl.objects]; active = vl.objects.active
    for o in vl.objects: o.select_set(o == rig or o in meshes)
    vl.objects.active = rig or meshes[0]
    mine = list(_clips(rig)) if rig else []; others = [a for a in bpy.data.actions if a not in mine and not any(a in _clips(o) and a != o.animation_data.action for o in meshes)] if rig else []
    loose = [a.name for a in others if a.users <= a.use_fake_user and 'clip' not in a and (ps := {c.data_path for c in curves(a)}) and all(q.startswith('pose.bones[') and _there(rig, q) for q in ps)]
    bars = []                                               # the exporter writes every action whose curves all fit the rig, whoever it belongs to:
    try:                                                    # one curve that fits nothing keeps those of other characters out, and is taken away again
        for a in others:
            for bag in [bag for layer in a.layers for strip in layer.strips for bag in strip.channelbags]: bars.append((bag, bag.fcurves.new('no such path, for the time of an export')))
        # a socket's keys can share an action with the rig, in a slot of their own: the exporter would write them as a take of the socket
        theirs = {(a, slot.handle) for o in held.sockets for a, slot in _clips(o).items() if slot} - {(a, slot.handle) for a, slot in (_clips(rig).items() if rig else ()) if slot}
        for a, handle in theirs:
            if a in others: continue
            for bag in [bag for layer in a.layers for strip in layer.strips for bag in strip.channelbags if bag.slot_handle == handle]: bars.append((bag, bag.fcurves.new('no such path, for the time of an export')))
        with held.ready(), gamedata.only_properties(held.props) if held.props else contextlib.nullcontext():
            for o in held.sockets: o.select_set(True)
            with rig_check.cut_for_fbx(meshes, posed=rig is None):      # triangles as Blender draws them: the exporter's own cut loses normals and turns diagonals
                bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types=({'ARMATURE', 'MESH'} if rig else {'MESH'}) | ({'EMPTY'} if held.sockets else set()), apply_scale_options='FBX_SCALE_UNITS', use_custom_props=bool(held.props),
                                         use_triangles=False, mesh_smooth_type='FACE', use_tspace=all(o.data.uv_layers for o in meshes), use_mesh_modifiers=not keyed,
                                         path_mode='COPY', embed_textures=True, add_leaf_bones=False, use_armature_deform_only=bool(rig) and any(not b.use_deform for b in rig.data.bones),
                                         bake_anim=bool(rig), bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
                                         bake_anim_simplify_factor=0.0 if held.sockets else 1.0)       # Blender thins the keys: a socket at arm's length then stands a millimetre off
    finally:
        for bag, c in bars: bag.fcurves.remove(c)
        for o, was in before: o.select_set(was)
        vl.objects.active = active
    timed, late = gamedata.write_events(path, clips); notes += held.notes + late
    if not check:
        finding.show(finding.about(notes, os.path.basename(path), 'motion.export'), '  '); return path
    try: notes += rig_check.normals_apart(path, meshes, posed=rig is None, ours=True)
    except Exception as e: notes.append(should(f'the normals in the file could not be compared with the scene: {type(e).__name__}: {e}'))
    try: r = rig_check.fbx_report(path, held=[_take(rig, a) for a in _held([rig])] if rig else ())
    except RuntimeError as e:                               # the file is written; only the reading back failed
        r = {'meshes': [], 'bones': [], 'joints': 0, 'skins': 0, 'influences': 0, 'animations': [], 'lengths': {}, 'materials': [], 'pictures': {}, 'corners': [], 'shape_keys': 0, 'unit': None, 'scaled': {},
             'sockets': {}, 'properties': {}, 'events': {}, 'events_file': timed, 'notes': notes + [should(f'the file was written but could not be read back to check it: {e}')]}
        print(f'{path}: written, not checked'); finding.show(finding.about(r['notes'], os.path.basename(path), 'motion.export'), '  '); return r
    r['notes'] = notes + r['notes'] + held.check(r, clips, gltf=False, closed={_take(rig, a): _closes(a, slot) for a, slot in _clips(rig).items()} if rig else None); r['events_file'] = timed
    left = sorted({m.name for o in keyed for m in o.modifiers if m.type != 'ARMATURE' and m.show_viewport})
    if left: r['notes'].append(should(f'{", ".join(o.name for o in keyed[:4])} has shape keys, so its modifiers ({", ".join(left[:4])}) were not written: Blender cannot apply modifiers and keep shape keys', 'Apply them by hand where the shape keys allow it'))
    if rig:
        if r['joints']: r['notes'] += _compare(rig, rig.name, {a: _take(rig, a) in r['animations'] for a in _clips(rig)})
        for o in meshes:
            for a in _clips(o.data.shape_keys) if o.data.shape_keys else ():
                if a in mine: continue
                if a == o.data.shape_keys.animation_data.action: r['notes'].append(note(f'the clip {a.name} of the shape keys of {o.name} is not a take of its own: FBX has takes for the rig only, and this clip plays inside each of them'))
                else: r['notes'].append(must(f'the clip {a.name} of the shape keys of {o.name} is not in the file: FBX has takes for the rig only, with the current clip of the shape keys inside each', 'Export a second file with that clip current, or write a glTF, which holds each clip'))
        if loose: r['notes'].append(should(f'{", ".join(loose[:4])} fits {rig.name} but belongs to nothing, so it is not in the file', 'Put it on a track of the rig'))
        deform = [b.name for b in rig.data.bones if b.use_deform or any(c.use_deform for c in b.children_recursive)] if any(not b.use_deform for b in rig.data.bones) else [b.name for b in rig.data.bones]          # a helper that deforming bones hang from is written too
        if r['joints'] != len(deform): r['notes'].append(must(f'{len(deform)} bones were to be written, {r["joints"]} are in the file', 'Look for bones that are hidden or on a disabled collection, and export again'))
    print(f'{path}: {len(r["meshes"])} meshes, {r["joints"]} bones, takes {r["animations"] or "none"}, {sum(1 for v in r["pictures"].values() if v)} pictures inside{_carried(r)}'); finding.show(finding.about(r['notes'], os.path.basename(path), 'motion.export'), '  ')
    return r


def _events(owners, named=lambda a: a.name):
    """{name of the clip in the file: (its length in seconds, [(event, seconds from its start, frame)])}. The exporters start a clip at the
    start of the action's frame range, its first key or the manual range, wherever a strip plays it."""
    rate = gamedata.fps()
    return {named(a): ((a.frame_range[1] - a.frame_range[0]) / rate, gamedata.of_clip(a, a.frame_range[0], rate)) for o in owners for a in _clips(o)}


def _closes(act, slot):
    """Does a clip end on the pose it starts with?"""
    first, last = act.frame_range
    return all(abs(c.evaluate(first) - c.evaluate(last)) < 1e-4 for c in _keyed(act, slot))


def _carried(r):
    """What the file holds for a game, for the one line an export prints."""
    events = sum(len(v) for v in r['events'].values())
    return ''.join(f', {n} {what}' for n, what in ((len(r['sockets']), 'sockets'), (events, 'events'), (len(r['properties']), 'nodes with properties')) if n)


def _clips(owner):
    """{clip: slot} of an object or its shape keys: the current clip and those on its tracks, each with the slot that is its own."""
    ad = owner.animation_data; out = {}
    for a, slot in ([(ad.action, ad.action_slot), *((s.action, s.action_slot) for t in ad.nla_tracks for s in t.strips)] if ad else ()):
        if a: out[a] = out.get(a) or slot
    return out


def _called(own, name):
    """The clip of this name among a thing's own: idle, or the idle.001 that clip() made because another character has an idle."""
    return next((a for a in own if a.name == name), None) or next((a for a in own if a.get('clip') == name and re.fullmatch(re.escape(name) + r'\.\d+', a.name)), None)


def _rest(rig):
    """Every bone where the skeleton was drawn: what one clip left on a bone must not get into the next."""
    for b in rig.pose.bones: b.location, b.rotation_quaternion, b.rotation_euler, b.rotation_axis_angle, b.scale = (0, 0, 0), (1, 0, 0, 0), (0, 0, 0), (0, 0, 1, 0), (1, 1, 1)


def _in(act, slot):
    """The curves in one slot of a clip: two things can share a clip, a rig and the face of its mesh for one."""
    bags = [strip.channelbag(slot) for layer in act.layers for strip in layer.strips] if slot else []
    return [c for bag in bags if bag for c in bag.fcurves]


def _keyed(act, slot): return [c for c in _in(act, slot) if len(c.keyframe_points)]


def _faces(meshes): return [o.data.shape_keys for o in meshes if o.data.shape_keys]


def _held(owners):
    """The clips with a single key on each curve: one pose. In a file nobody can tell such a clip from an empty one."""
    return [a for o in owners for a, slot in _clips(o).items() if (cs := _keyed(a, slot)) and len({k.co[0] for c in cs for k in c.keyframe_points}) == 1]


def _take(rig, act):
    """The name the FBX exporter gives a clip: it adds the file of a linked one."""
    return '|'.join(f'{t.name}_L_{t.library.name}' if t.library else t.name for t in (rig, act))


def _compare(owner, who, names):
    """What Blender has against what the file has, clip by clip. names: {clip: is it in the file?}. A list of findings."""
    out = []
    for a, slot in _clips(owner).items():
        paths = sorted({c.data_path for c in _keyed(a, slot)}); gone = [q for q in paths if not _there(owner, q)]; some = ', '.join(gone[:3])
        back = 'Give the bone or shape key its old name back, or remove those curves from the clip, and export again'
        if gone and not names[a]: out.append(must(f'the clip {a.name} is not in the file: it has keys for {some}, which {who} does not have, and the exporter then leaves out the whole clip', back))
        elif gone and len(gone) == len(paths): out.append(must(f'the clip {a.name} moves nothing: all its keys are for {some}, which {who} does not have', back))
        elif gone: out.append(should(f'the clip {a.name} has keys for {some}, which {who} does not have: they move nothing', back))
        elif names[a]: continue
        elif slot is None and curves(a): out.append(must(f'the clip {a.name} is not in the file: its strip on a track of {who} has no slot, so none of its keys are for {who}', 'Give the strip its slot: strip.action_slot = strip.action_suitable_slots[0]'))
        elif not paths: out.append(must(f'the clip {a.name} is not in the file: the exporter leaves out a clip without keys', 'Call motion.clip before the poses of each clip, so that its keys go into it, or delete the empty clip'))
        else: out.append(must(f'the clip {a.name} is not in the file, though it holds keys', 'Make it the current clip with motion.clip and export again'))
    return out


def _there(thing, path):
    try: thing.path_resolve(path); return True
    except ValueError: return False


def _handover(rig, meshes):
    """What must be put right before a model is handed to another program, whatever the file format. A list of sentences."""
    import bmesh, leaving
    notes = []; bpy.context.view_layer.update()             # a scale set a moment ago is not in matrix_world until the scene is worked out again
    for o in ([rig] if rig else []) + list(meshes):
        s = o.matrix_world.to_scale()
        if any(abs(x - 1) > 1e-3 for x in s): notes.append(must(f'{o.name} has a scale of {s.x:.3g}, {s.y:.3g}, {s.z:.3g} that is not applied: it is written into the file, and an engine reads sizes, physics and bone lengths wrong', 'Apply it first (intake.clean does)'))
    for o in meshes:
        if not o.data.polygons: continue
        bm = bmesh.new(); bm.from_mesh(o.data)
        shell = bm.faces.layers.int.get('ink_shell')            # an outline that toon.ink_mesh put in the mesh is a copy turned inside out on purpose
        if shell: bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[shell]], context='FACES')
        bm.normal_update()
        mixed = sum(1 for e in bm.edges if len(e.link_faces) == 2 and not e.is_contiguous); closed = all(e.is_manifold for e in bm.edges)
        if mixed: notes.append(must(f'{o.name} has {mixed} edges between faces that point opposite ways: an engine hides back faces, so those faces are holes there', 'Recalculate the normals'))
        elif closed and bm.calc_volume(signed=True) < 0: notes.append(must(f'{o.name} is inside out: an engine hides back faces, so only its far side shows', 'Recalculate the normals outside'))
        bm.free()
    seen = set()
    for o in meshes:
        for sl in o.material_slots:
            m = sl.material
            if m is None or m.name in seen: continue
            seen.add(m.name); said = leaving.note(m)
            if said: notes.append(said.of(m.name))
            for n in (m.node_tree.nodes if m.node_tree else ()):
                img = getattr(n, 'image', None)
                if n.type != 'TEX_IMAGE' or img is None or img.name in seen: continue
                seen.add(img.name)
                if img.source == 'FILE' and not img.packed_file and not img.size[0]: notes.append(must(f'the picture "{img.name}" of {m.name} is not there ({img.filepath or "no path"}): the file will name a picture nobody has', 'Find the picture and load it again, or take it out of the material'))
                elif not img.packed_file and (img.is_dirty or not img.filepath): notes.append(must(f'the picture "{img.name}" of {m.name} exists only in memory: it cannot be put in the file', 'Save or pack it first'))
    names = [o.name for o in ([rig] if rig else []) + list(meshes)] + ([b.name for b in rig.data.bones] if rig else []) + sorted(seen)
    numbered = [n for n in names if len(n) > 4 and n[-4] == '.' and n[-3:].isdigit()]
    if numbered: notes.append(should(f'{len(numbered)} names end in a number ({", ".join(numbered[:4])}): Blender\'s mark for a clash. Other programs turn the dot into something else; name each thing for what it is'))
    low = {}
    for n in names: low.setdefault(n.lower(), set()).add(n)
    clash = [sorted(v) for v in low.values() if len(v) > 1]
    if clash: notes.append(must(f'names that differ only in capitals ({"; ".join(" and ".join(c) for c in clash[:3])}): one overwrites the other where capitals do not count (Windows, Unreal)', 'Give one of each pair another name'))
    return notes


# ------------------------------------------------------------------ seeing the motion
# What the state of a scene leaves out: what is worked out from the rest, what only a window shows, and what does not change what is seen in a frame.
_ASIDE = {'rna_type', 'name_full', 'session_uid', 'users', 'tag', 'use_fake_user', 'use_extra_user', 'asset_data', 'preview', 'library', 'original', 'override_library', 'animation_data', 'matrix_world',
          'matrix_local', 'matrix_basis', 'matrix', 'matrix_channel', 'bound_box', 'select', 'hide', 'hide_select', 'hide_viewport', 'pixels', 'packed_file', 'packed_files', 'users_collection', 'users_scene',
          'vertices', 'edges', 'loops', 'polygons', 'attributes', 'color_attributes', 'uv_layers', 'vertex_colors', 'loop_triangles', 'loop_triangle_polygons', 'corner_normals', 'vertex_normals', 'polygon_normals', 'texts', 'warnings', 'execution_time', 'persistent_uid',
          'is_expanded', 'is_active', 'is_editmode', 'is_override_data', 'is_runtime_data', 'is_valid', 'trail_count'}
_DRAWN = {'color', 'custom_shape', 'custom_shape_transform', 'custom_shape_scale_xyz', 'custom_shape_translation', 'custom_shape_rotation_euler', 'custom_shape_wire_width', 'use_custom_shape_bone_size', 'use_transform_at_custom_shape', 'use_transform_around_custom_shape'}
_ASIDE_OF = ((bpy.types.Object, {'dimensions', 'mode'}), (bpy.types.Armature, {'collections', 'collections_all'}), (bpy.types.Bone, {'color', 'collections'}), (bpy.types.PoseBone, _DRAWN), (bpy.types.Camera, {'passepartout_alpha'}),       # controls are for the window
             (bpy.types.GreasePencilDrawing, {'curve_offsets', 'user_count'}), (bpy.types.Node, {'width', 'height', 'location', 'location_absolute', 'color', 'use_custom_color', 'label', 'parent'}))       # where a node lies in its editor is no picture
_LOOKS = ('engine', 'film_transparent', 'filter_size', 'fps', 'fps_base', 'use_freestyle', 'use_compositing', 'use_sequencer', 'use_simplify',
          'use_motion_blur', 'motion_blur_shutter', 'motion_blur_position', 'frame_map_old', 'frame_map_new', 'pixel_aspect_x', 'pixel_aspect_y')       # the render settings that change the picture, not only how fine it is
_FILM = ('film_exposure', 'film_transparent_glass', 'film_transparent_roughness', 'rolling_shutter_type', 'rolling_shutter_duration')       # the same of Cycles
_seen = {}                                                  # the state of each scene when last looked at, and since when it has been so


def _content(d, say):
    """The large tables of a mesh or a shape key, which are read whole."""
    import numpy as np
    def table(rows, name, wide, kind=np.float32, called=''):
        a = np.empty(len(rows) * wide, kind); rows.foreach_get(name, a)
        if not called or a.any(): say(called); say(a.tobytes())       # an attribute of nothing but zeros is the same as none
    if isinstance(d, bpy.types.Mesh):
        table(d.vertices, 'co', 3); table(d.edges, 'vertices', 2, np.int32); table(d.loops, 'vertex_index', 1, np.int32); table(d.polygons, 'loop_start', 1, np.int32)
        say(str([u.name for u in d.uv_layers if u.active_render]) + str(d.color_attributes.render_color_index))
        if any(len(v.groups) for v in d.vertices): say(str([[(g.group, round(g.weight, 5)) for g in v.groups] for v in d.vertices]))
    if isinstance(d, (bpy.types.Mesh, bpy.types.Curves, bpy.types.PointCloud, bpy.types.GreasePencilDrawing)):
        for a in d.attributes:                              # smooth and sharp, materials, UVs, colours, hair: all of them are attributes; a dot marks the editor's own
            how = {'FLOAT': ('value', 1), 'FLOAT_VECTOR': ('vector', 3), 'FLOAT2': ('vector', 2), 'FLOAT_COLOR': ('color', 4), 'BYTE_COLOR': ('color', 4), 'QUATERNION': ('value', 4), 'FLOAT4X4': ('value', 16),
                   'INT': ('value', 1, np.int32), 'INT8': ('value', 1, np.int32), 'INT32_2D': ('value', 2, np.int32), 'INT16_2D': ('value', 2, np.int32), 'BOOLEAN': ('value', 1, bool)}.get(a.data_type)
            if how and not a.name.startswith('.'): table(a.data, *how, called=a.name + a.domain)
    if isinstance(d, bpy.types.Curves): table(d.curves, 'points_length', 1, np.int32)
    elif isinstance(d, bpy.types.GreasePencilDrawing): table(d.curve_offsets, 'value', 1, np.int32)
    elif isinstance(d, bpy.types.GreasePencilFrame): say(str(d.frame_number))
    elif isinstance(d, bpy.types.Bone): say(repr([round(x, 5) + 0.0 for row in d.matrix_local for x in row] + [round(d.length, 5)]))       # its place at rest is read-only outside edit mode
    elif isinstance(d, bpy.types.Image) and not d.packed_file and os.path.isfile(path := bpy.path.abspath(d.filepath, library=d.library)): say(str(os.path.getsize(path)))
    elif isinstance(d, bpy.types.ShapeKey): table(d.data, 'co', 3)
    elif isinstance(d, bpy.types.FCurve): table(d.keyframe_points, 'co', 2); table(d.keyframe_points, 'handle_left', 2); table(d.keyframe_points, 'handle_right', 2); say(str([(k.interpolation, k.easing, round(k.back, 5), round(k.amplitude, 5), round(k.period, 5)) for k in d.keyframe_points]))


def _live(ad):
    """[(clip, slot)] that move a thing now: its current clip and those on the tracks that sound."""
    return [(ad.action, ad.action_slot)] * bool(ad.action) + [(s.action, s.action_slot) for t in ad.nla_tracks if ad.use_nla and not t.mute for s in t.strips if s.action] if ad else []


def state(scene=None):
    """(a short code for what the scene holds, since when it has been so): keys, poses, rigs, meshes, weights, materials, lights, camera, world,
    collections, and of the render settings those that change the picture: engine, view transform and exposure, transparent film, motion blur,
    frame rate. Not counted: the current frame, what is selected or drawn only in a window (an empty, an object hidden from the render, a control), how large and how fine the picture is (size, samples, denoising, the engine's own
    settings), and the value of anything that keys or a driver move, since that is another one on every frame. Not seen: pixels painted into a
    picture, a file on the disk that changed and kept its size, a simulation's own cache. An object with a new name counts as an edit. frames() puts the code in each picture, and a sheet made of pictures
    from another state is refused. The time is when the state was first looked at, which is at or after the change."""
    import hashlib, datetime
    sc = scene or bpy.context.scene; h = hashlib.blake2b(digest_size=8); done, todo = set(), []
    def say(x): h.update(x if isinstance(x, bytes) else x.encode('utf-8', 'surrogatepass')); h.update(b'\0')
    def value(v): return repr(round(v, 5) + 0.0) if isinstance(v, float) else repr([value(x) for x in v]) if hasattr(v, '__len__') and not isinstance(v, (str, bytes, set)) else repr(sorted(v)) if isinstance(v, set) else repr(v)
    def walk(d, path, moved):
        k = (d.as_pointer(), d.bl_rna.identifier)
        if k in done: say(d.bl_rna.identifier + str(getattr(d, 'name', ''))); return       # known, and still: which one it is
        if isinstance(d, bpy.types.NodeLink): say(repr([d.from_node.name, d.from_socket.identifier, d.to_node.name, d.to_socket.identifier, d.is_muted, d.multi_input_sort_id])); return
        done.add(k); say(d.bl_rna.identifier); _content(d, say); off = {n for kind, names in _ASIDE_OF if isinstance(d, kind) for n in names}
        for p in d.bl_rna.properties:
            n = p.identifier; at = f'{path}.{n}' if path else n
            if n in _ASIDE or n in off or n.startswith(('active', 'select', 'show_', 'display', 'bl_')) and n != 'show_render' or moved.get(at) == {0} and not getattr(p, 'is_array', False): continue
            if p.type in ('POINTER', 'COLLECTION'):
                try: v = getattr(d, n)
                except (AttributeError, RuntimeError): continue
                if v is None: continue
                if p.type == 'POINTER': follow(v, n, at, moved)
                elif n == 'keyframe_points': continue
                else:
                    for i, x in enumerate(v):
                        name = getattr(x, 'name', None); follow(x, n, f'{at}[{i}]' if n in ('inputs', 'outputs') or not isinstance(name, str) else f'{at}["{bpy.utils.escape_identifier(name)}"]', moved)
            elif not p.is_readonly and not (getattr(p, 'is_array', False) and p.array_length > 64):
                try: v = getattr(d, n); say(n + (value(os.path.basename(v.replace('\\', '/'))) if p.type == 'STRING' and p.subtype in ('FILE_PATH', 'DIR_PATH') else value(still(v, at, moved))))       # saving the file makes paths relative
                except (AttributeError, RuntimeError, ValueError): pass
        try: own = [(n, d[n]) for n in sorted(d.keys())]
        except (TypeError, AttributeError): own = []        # most things in Blender carry no properties of their own
        props(own, path, moved)
    def still(v, at, moved):                                # of a place with keys on x only, y and z
        return [x for i, x in enumerate(v) if i not in moved[at]] if at in moved and hasattr(v, '__len__') and not isinstance(v, (str, bytes)) else v
    def props(own, path, moved):
        for n, v in own:
            at = f'{path}["{bpy.utils.escape_identifier(n)}"]'
            if hasattr(v, 'to_list'): say(n + value(still(v.to_list(), at, moved)))
            elif isinstance(v, bpy.types.ID): follow(v, n, at, moved)
            elif hasattr(v, 'to_dict'): say(n); props([(x, v[x]) for x in sorted(v.keys())], at, moved)
            elif isinstance(v, (int, float, str, bool)) and at not in moved: say(n + value(v))
    def follow(x, n, at, moved):
        if not hasattr(x, 'bl_rna'): return
        if isinstance(x, bpy.types.ID) and not x.is_embedded_data: say(n + x.name); group(x) if isinstance(x, bpy.types.Collection) else isinstance(x, (bpy.types.Scene, bpy.types.Screen)) or todo.append(x)
        elif isinstance(x, bpy.types.ID): todo.append(x)
        else: walk(x, at, moved)
    def shown(o):                                           # what only stands in the window is no part of the picture, unless something that is in it refers to it
        ad = o.animation_data; blinks = ad and any(c.data_path == 'hide_render' for c in [*ad.drivers, *(c for a, s in _live(ad) for c in _in(a, s))])
        acts = o.field and o.field.type != 'NONE' or o.rigid_body or any(x.type in ('COLLISION', 'FLUID', 'DYNAMIC_PAINT') for x in o.modifiers)
        return bool(acts or blinks or not o.hide_render and (o.type not in ('EMPTY', 'CAMERA', 'SPEAKER') or o.instance_type != 'NONE'))
    def group(c, root=False):
        if (c.as_pointer(), root) in seen: return
        own = sorted((o for o in c.objects if not root or shown(o)), key=lambda o: o.name); seen.add((c.as_pointer(), root)); say(f'{c.name} {c.hide_render} {value(c.instance_offset)} {[o.name for o in own]}'); todo.extend(own)
        for x in c.children: say(x.name); group(x, root)
    def layer(x):
        say(f'{x.name} {x.exclude} {x.holdout} {x.indirect_only}')
        for y in x.children: layer(y)
    def moving(ad):
        out = {}
        for c in [c for a, s in _live(ad) for c in _in(a, s)] + list(ad.drivers if ad else ()): out.setdefault(c.data_path, set()).add(c.array_index); say(c.data_path + str(c.array_index)); walk(c, '', {})
        if ad and ad.action: say(f'{ad.action_influence:.5f} {ad.action_blend_type} {ad.action_extrapolation}')
        return out
    seen = set(); group(sc.collection, True)
    for v in sc.view_layers:
        say(f'{v.name} {v.use} {[getattr(v, n) for n in ("use_solid", "use_sky", "use_ao", "use_strand", "use_volumes", "use_motion_blur", "use_freestyle", "use_grease_pencil") if hasattr(v, n)]}'); layer(v.layer_collection)
        for n in ('material_override', 'world_override'):
            if getattr(v, n, None): follow(getattr(v, n), n, n, {})
    moved = moving(sc.animation_data)
    walk(sc.view_settings, 'view_settings', moved); say(sc.display_settings.display_device)
    for n in _LOOKS: f'render.{n}' in moved or say(n + value(getattr(sc.render, n)))
    for n in _FILM if sc.render.engine == 'CYCLES' else (): f'cycles.{n}' in moved or say(n + value(getattr(sc.cycles, n)))
    if sc.render.use_sequencer and sc.sequence_editor and len(sc.sequence_editor.strips_all): walk(sc.sequence_editor, 'sequence_editor', moved)
    props([(n, sc[n]) for n in sorted(sc.keys())], '', moved)       # a driver may read them
    todo += [x for x in ([] if any(k.camera for k in sc.timeline_markers) else [sc.camera]) + [k.camera for k in sorted(sc.timeline_markers, key=lambda k: k.frame)] + [sc.world, getattr(sc, 'compositing_node_group', None)] if x]
    cuts = sorted((k.frame, k.camera.name) for k in sc.timeline_markers if k.camera); say(str(cuts) if cuts else sc.camera.name if sc.camera else '')       # with cameras on markers the scene's camera is another one from frame to frame
    while todo:
        d = todo.pop(0)
        if d.as_pointer() in seen: continue
        seen.add(d.as_pointer()); ad = getattr(d, 'animation_data', None); moved = moving(ad)
        for t in ad.nla_tracks if ad and ad.use_nla else (): t.mute or walk(t, '', {})
        walk(d, '', moved)
    code = h.hexdigest()
    if _seen.get(sc.name, ('',))[0] != code: _seen[sc.name] = code, datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    return _seen[sc.name]


def _owners(sc):
    """{label: thing} of all in the scene that can have a clip: objects, their data, faces, materials, the world."""
    out = {}; add = lambda x, label: out.setdefault(label, x) if x and x.animation_data else None
    for o in sc.objects:
        add(o, o.name); d = o.data
        if d: add(d, f'{d.id_type} {d.name}'); add(getattr(d, 'shape_keys', None), f'KEY {d.name}'); add(getattr(d, 'node_tree', None), f'nodes of {d.id_type} {d.name}')
        for k in o.material_slots:
            if k.material: add(k.material, f'MATERIAL {k.material.name}'); add(k.material.node_tree, f'nodes of MATERIAL {k.material.name}')
    if sc.world: add(sc.world, 'WORLD'); add(sc.world.node_tree, 'nodes of WORLD')
    return out


def _with(clips):
    """The code of the scene with these clips as the current ones, {thing: clip}: frames of one clip stay good while the next one is made."""
    sc = bpy.context.scene; kept = _seen.get(sc.name); on = []; things = _owners(sc)
    try:
        for name, clip in clips.items():
            o = things.get(name); own = _clips(o) if o else {}; act = next((a for a in own if a.name == clip), None) or (bpy.data.actions.get(clip) if o else None)
            if act and act != o.animation_data.action and not o.animation_data.use_tweak_mode:
                slot = own.get(act) or act.slots.get(o.animation_data.last_slot_identifier) or next((s for s in act.slots if s.target_id_type in (o.id_type, 'UNSPECIFIED')), None)
                on.append(_Showing(o, act, slot, alone=False)); on[-1].__enter__()
        return state()[0] if on else None
    finally:
        for x in reversed(on): x.__exit__()
        if kept: _seen[sc.name] = kept


def _fresh(paths, what):
    """Refuse frames that no longer show the scene, each judged with the clips it was made with. Frames without a state (made elsewhere, or not PNG)
    cannot be judged, and a file with nothing in it to compare them with says nothing about them."""
    said = [finding.marked(p) if str(p).lower().endswith('.png') else None for p in paths]; codes = {s['state']: s for s in said if s and 'state' in s}
    again = f'Render them again with motion.frames, or pass stale=True to {what} if old pictures are what you want'
    if codes and any(o.type in ('MESH', 'ARMATURE', 'CURVE', 'CURVES', 'SURFACE', 'FONT', 'META', 'GREASEPENCIL') for o in bpy.context.scene.objects):
        now, since = state(); old = [s for code, s in codes.items() if code != now and code != _with(s.get('clips', {}))]
        other = next((s['blender'] for s in old if s.get('blender') and s['blender'] != bpy.app.version_string), None)
        if other: raise ValueError(f'{what}: these frames were made in Blender {other} and this is {bpy.app.version_string}, so nobody can tell whether the scene was edited since. {again}')
        if old and len(codes) > 1: raise ValueError(f'{what}: these frames show {len(codes)} different states of the scene, and {len(old)} of those do not match it as it is now: part of the frames is older than the last edit. {again}')
        if old: raise ValueError(f'{what}: these frames do not match the scene as it is now, so they prove nothing about it. Most likely they are older than the last edit: they show it as it was at {old[0]["since"]}, and it was seen changed at {since}. It can also be that a later clip keys something that this one does not, and left it moved, or that an object has a new name. {again}')
    elif len({c for c, s in codes.items()}) > len({str(s.get('clips')) for s in codes.values()}): raise ValueError(f'{what}: these frames show {len(codes)} different states of the scene, so part of them is older than the last edit. {again}')
    return said


def frames(folder, start=None, count=None, step=1, at=None):
    """Render frames start, start+step, ... as 0000.png, 0001.png, each with a stamp of what made it. A loop stops one short of the repeat.
    Or only the frames that matter, in one batch: at=[1, 9, 14] writes at_0001.png, at_0009.png ... (9.5 is halfway to frame 10). Put right
    everything the batch shows, then render the same batch again, not one still for each change. They are PNG whatever the scene is set to write. Each picture also carries its frame, the
    speed of the scene and the state of the scene, by which strip, join and moments know a picture that is older than the last edit.
    A stereo scene is rendered with one eye: a contact sheet, a GIF and a WebP have room for one."""
    if (at is None) == (count is None): raise ValueError('frames: say which frames, either start and count or at=[1, 9, 14]')
    if at is not None and start is not None: raise ValueError('frames: at= names every frame by itself, so start has nothing to say. Leave one of them out')
    if at is None: jobs = [((1 if start is None else start) + i, f'{i // step:04d}') for i in range(0, count, step)]
    else: jobs = [(f, f'at_{int(f):04d}' if f == int(f) else f'at_{f:07.2f}') for f in at]
    jobs = [(int(f) if f == int(f) else float(f), name) for f, name in jobs]; clash = [name for k, (f, name) in enumerate(jobs) if any(name == n and f != g for g, n in jobs[:k])]
    if clash: raise ValueError(f'frames: two of these times would both be written to {clash[0]}.png. Keep them a hundredth of a frame apart')
    return _render(folder, jobs, *state())


@contextlib.contextmanager
def _stills(sc, always=False):
    """A scene that is set to write a film, layers or another format writes PNG for the time being, then all of it is put back."""
    i = sc.render.image_settings; keep = [(n, getattr(i, n)) for n in ('media_type', 'file_format', 'color_mode', 'color_depth')]
    try:
        if i.media_type != 'IMAGE': i.media_type = 'IMAGE'
        if always or i.file_format != 'PNG': i.file_format = 'PNG'
        yield
    finally:
        for n, v in keep: setattr(i, n, v)                  # in this order: each decides what the next may be


def _render(folder, jobs, code, since):
    """frames(), once it is settled which: [(frame, file name)], with the state to put in them."""
    os.makedirs(folder, exist_ok=True); sc = bpy.context.scene; r = sc.render; out = []; both = r.use_multiview; fps = round(r.fps / r.fps_base, 4)
    clips = {n: x.animation_data.action.name for n, x in _owners(sc).items() if x.animation_data.action}
    with _stills(sc):
        try:
            r.use_multiview = False
            for f, name in jobs:
                sc.frame_set(math.floor(f), subframe=f - math.floor(f)); r.filepath = os.path.join(folder, name + '.png'); bpy.ops.render.render(write_still=True); out.append(r.filepath)
                if r.image_settings.file_format == 'PNG': finding.mark(out[-1], {**finding.stamp(), 'frame': f, 'fps': fps, 'clips': clips, 'state': code, 'since': since})
        finally: r.use_multiview = both
    return out


def _pace(said):
    """Pictures a second at which these frames play as fast as the scene does: every second frame of 24 a second makes 12. The scene's own
    speed when the frames do not say, or are not evenly spaced."""
    r = bpy.context.scene.render; at = [s.get('frame') for s in said if s and 'fps' in s]; gaps = {round(b - a, 4) for a, b in zip(at, at[1:])}
    if len(at) == len(said) and len(gaps) == 1 and min(gaps) > 0: return said[0]['fps'] / gaps.pop()
    return r.fps / r.fps_base


def join(paths, dst, fps=None, scale=1.0, times=1, stale=False):
    """PNG frames -> looping .webp, .gif or .mp4 (joining.py: Pillow, and for mp4 ffmpeg or Blender's own). Transparent frames stay transparent in WebP.
    fps: pictures a second; left out, it plays as fast as the scene does, also when only every second frame was rendered. times=3 writes the
    loop three times over: the file to open and watch, since a jump at the join shows at the join and an mp4 stops at its end. Frames that are
    older than the last edit are refused (stale=True takes them)."""
    _room(dst); said = [None] * len(paths) if stale else _fresh(paths, 'join')
    if fps is None: fps = _pace([finding.marked(p) if str(p).lower().endswith('.png') else None for p in paths] if stale else said)
    return joining.join(list(paths) * times, dst, fps, scale)


def _room(dst):
    """The folder of a file to come: made before the rendering, not missed after it."""
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)


def _finish(W, dst, said):
    """Put the stamp at the foot of a sheet, and inside it when it is a PNG."""
    from PIL import Image
    import numpy as np
    foot = Image.fromarray((finding.caption(said, W.width) * 255).astype(np.uint8))
    S = Image.new('RGB', (W.width, W.height + foot.height)); S.paste(W, (0, 0)); S.paste(foot, (0, W.height)); S.save(dst)
    if str(dst).lower().endswith('.png'): finding.mark(dst, said)
    return dst


def strip(paths, dst, columns=8, width=240, stale=False):
    """All frames on one sheet: the quickest way to see spacing, pops and dead poses without playing it. The foot says what
    made the frames when they carry it (frames() puts it in), and otherwise that it speaks of the scene. A PNG has the same inside (finding.marked).
    Frames that are older than the last edit are refused: a sheet of them shows a scene that is gone. stale=True takes them, to compare."""
    from PIL import Image
    _room(dst)
    if not stale: _fresh(paths, 'strip')
    said = {k: v for k, v in finding.stamp_of(paths).items() if k not in ('frame', 'clips')}; ims = [Image.open(p).convert('RGBA') for p in paths]; h = round(width * ims[0].height / ims[0].width)
    W = Image.new('RGB', (columns * width, -(-len(ims) // columns) * h), (225, 230, 230))
    for i, im in enumerate(ims): im = im.resize((width, h), Image.BOX); W.paste(im, ((i % columns) * width, i // columns * h), im)
    return _finish(W, dst, said)


def _shoot(at, width, code, camera=None):
    """Render these frames small, for a sheet: ({frame: picture on grey}, the stamp). code: state(), from before anything was put aside for the
    sheet. camera: another than the scene's own, with square pictures. Nothing that the scene writes by itself is written."""
    import tempfile
    from PIL import Image
    sc = bpy.context.scene; r = sc.render; keep = [(r, n, getattr(r, n)) for n in ('resolution_x', 'resolution_y', 'resolution_percentage', 'filepath', 'use_border')] + [(sc, 'camera', sc.camera)]
    marks = [(k, k.camera) for k in sc.timeline_markers if k.camera]; now = sc.frame_current, sc.frame_subframe; at = sorted(set(at))
    if hasattr(sc, 'cycles'): keep.append((sc.cycles, 'use_animated_seed', sc.cycles.use_animated_seed))
    def outputs(tree, seen):                                # File Output nodes of the compositor: a look must not write over a finished render
        if tree is None or tree in seen: return
        seen.append(tree)
        for n in tree.nodes:
            if n.type == 'OUTPUT_FILE': yield n
            elif getattr(n, 'node_tree', None): yield from outputs(n.node_tree, seen)
    keep += [(n, 'mute', n.mute) for n in outputs(sc.compositing_node_group, [])]
    with _stills(sc, always=True):
        try:
            for thing, n, _ in keep:
                if n == 'mute': thing.mute = True
                elif n == 'use_animated_seed': thing.use_animated_seed = False       # the same pose must give the same picture
            if camera:
                for k, _ in marks: k.camera = None          # a marker would put its own camera in place of this one
                sc.camera = camera; r.resolution_x, r.resolution_y, r.resolution_percentage, r.use_border = width, width, 100, False
            elif sc.camera is None and not marks: raise ValueError('there is no camera in the scene to look through: studio.camera([body]) in blender-lighting-render places one')
            else: r.resolution_percentage = max(1, min(r.resolution_percentage, math.ceil(100 * width / r.resolution_x)))
            with tempfile.TemporaryDirectory() as d:
                paths = _render(d, [(f, f'{k:04d}') for k, f in enumerate(at)], *code); said = finding.stamp_of(paths); out = {}
                for f, p in zip(at, paths):
                    im = Image.open(p).convert('RGBA'); W = Image.new('RGBA', im.size, (225, 230, 230, 255)); W.alpha_composite(im); out[f] = W.convert('RGB').resize((width, round(width * im.height / im.width)), Image.LANCZOS)
        finally:
            for o, n, v in keep: setattr(o, n, v)
            for k, c in marks: k.camera = c
            sc.frame_set(now[0], subframe=now[1])
    return out, {k: v for k, v in said.items() if k not in ('frame', 'clips')}


def _panels(rows, width):
    """Pictures with a line of words over each, in rows: [[(words, picture)]]."""
    from PIL import Image
    import numpy as np
    made = []
    for row in rows:
        heads = [Image.fromarray((finding.caption(words, width - 4) * 255).astype(np.uint8)) for words, _ in row]; top = max(h.height for h in heads)
        R = Image.new('RGB', (width * len(row), top + max(im.height for _, im in row) + 4), (30, 30, 30))
        for i, (h, (_, im)) in enumerate(zip(heads, row)): R.paste(h, (i * width + 2, 0)); R.paste(im.resize((width - 4, round(im.height * (width - 4) / im.width))), (i * width + 2, top))
        made.append(R)
    W = Image.new('RGB', (max(R.width for R in made), sum(R.height for R in made)), (30, 30, 30)); y = 0
    for R in made: W.paste(R, (0, y)); y += R.height
    return W


def _turns(x, least):
    """The frames on which a value turns back, each by at least `least` on both sides: [(index, by how much)]. A hold counts once, in its middle."""
    out = []; way = 0; low = high = 0                       # the frames of the lowest and the highest value since the last turn
    def middle(i):
        a = b = i
        while a > 0 and abs(x[a - 1] - x[i]) <= .01 * least: a -= 1
        while b < len(x) - 1 and abs(x[b + 1] - x[i]) <= .01 * least: b += 1
        return (a + b) // 2
    for i in range(1, len(x)):
        if x[i] > x[high]: high = i
        if x[i] < x[low]: low = i
        if way >= 0 and x[high] - x[i] >= least:
            if high: out.append((middle(high), x[high]))
            way, low = -1, i
        elif way <= 0 and x[i] - x[low] >= least:
            if low: out.append((middle(low), x[low]))
            way, high = 1, i
    ends = [x[0]] + [v for _, v in out] + [x[-1]]
    return [(i, by) for (i, v), a, b in zip(out, ends, ends[2:]) if (by := min(abs(v - a), abs(v - b))) >= least]


def _extremes(P):
    """The frames (from 0) on which the pose, or the height and place of the whole, turns back: the drawings that carry the action, as
    [(frame, True for an extreme, False for one in between, by how much)], the largest first. The pose is read from its main directions of change.
    An extreme is a frame where some part really turns back or comes to rest, seen from the middle of the whole, which may travel; one where a
    direction bends while every part moves on is in between two extremes: legs that pass, the top of an arc."""
    import numpy as np
    A = P.reshape(len(P), -1, 3); mid = A.mean(1); size = _size(P); rel = A - mid[:, None]; shape = rel.reshape(len(P), -1); shape = shape - shape.mean(0); found = []
    def back(f):
        a, b = rel[f] - rel[max(f - 2, 0)], rel[min(f + 2, len(A) - 1)] - rel[f]; la, lb = np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1); big = max(la.max(), lb.max())
        return big < 1e-5 * size or bool(((a * b).sum(1)[np.minimum(la, lb) > .1 * big] < 0).any()) or np.minimum(la, lb).max() < .1 * big
    U, s, _ = np.linalg.svd(shape, full_matrices=False); T = U * s / math.sqrt(A.shape[1]); reach = float(np.ptp(T, axis=0).max())
    if reach > .0003 * size: found += [(f, by, back(f), k) for k in range(min(4, T.shape[1])) for f, by in _turns(T[:, k], .05 * reach)]       # a hit that settles by a little is still the hit
    found += [(f, by, True, 9 + k) for k in range(3) for f, by in _turns(mid[:, k], .04 * size)]
    out = []
    for f, by, top, k in sorted(found, key=lambda t: (not t[2], -t[1])):
        if 0 < f < len(P) - 1 and all(f != g and (abs(f - g) > 2 or k == way) for g, _, _, way in out): out.append((f, top, by, k))       # two directions that turn within two frames are one drawing; a shake in one direction is many
    return [t[:3] for t in out]


def _choose(frames, n):
    """The n largest of [(frame, how large)], in the order of time. Of those that are as large as the last one to fit, some from the whole length:
    the first eight contacts of a long walk say nothing about its end."""
    if n <= 0 or len(frames) <= n: return sorted(f for f, _ in frames)[:max(n, 0)]
    line = sorted((by for _, by in frames), reverse=True)[n - 1]; sure = [f for f, by in frames if by > 1.1 * line]; like = sorted(f for f, by in frames if line / 1.1 <= by <= 1.1 * line); k = n - len(sure)
    return sorted(sure + [like[round(i * (len(like) - 1) / max(k - 1, 1))] for i in range(k)])


def _landings(P):
    """The frames (from 0) on which the whole leaves the ground, or lands: the last and the first that touch it. The ground is the lowest it
    comes, and any height it falls to and stays on, such as a box. {} when it never leaves it by a twentieth of its size."""
    size = _size(P); low = P[:, :, :2, 2].min((1, 2)); low = low - low.min(); near = .006 * size; down = low < near; i = 0
    if low.max() <= .05 * size: return {}
    while i < len(low) - 2:
        j = i
        while j + 1 < len(low) and abs(low[j + 1] - low[i]) < near: j += 1
        up = [k for k in range(i) if down[k]]; top = low[up[-1] if up else 0:i + 1].max()       # how high it was since it last stood
        if not down[i] and top - low[i] > .03 * size and (j - i >= 3 or j == len(low) - 1): down[i:j + 1] = True; i = j
        i += 1
    return {i if down[i] else i + 1: 'last on the ground' if down[i] else 'lands' for i in range(len(low) - 1) if down[i] != down[i + 1]}


def _find(target, name):
    """(the clip of this name that belongs to the target, its slot). None: the one it has now. Never another character's, whatever its name."""
    ad = target.animation_data; own = _clips(target)
    if ad and ad.use_tweak_mode: raise ValueError(f'a strip of {target.name} is open for tweaking in the NLA editor, and its clip cannot be changed: leave that first (animation_data.use_tweak_mode = False)')
    act = (ad.action if ad else None) if name is None else _called(own, name)
    if act is None and name is None and len(own) == 1: act = next(iter(own))       # its only clip lies on a track
    if act is None and name is not None:                    # made by hand and in use nowhere: nobody else's either
        loose = bpy.data.actions.get(name); act = loose if loose and loose.users <= loose.use_fake_user else None
    if act is None: raise ValueError(f'{target.name} has no ' + (f'clip called {name}' if name else 'current clip') + (f'. It has: {", ".join(a.name for a in own)}' if own else ': key it first'))
    slot = own.get(act) or next((s for s in act.slots if s.target_id_type in ('OBJECT', 'UNSPECIFIED')), None)
    if not _keyed(act, slot): raise ValueError(f'the clip {act.name} holds no keys for {target.name}: call motion.clip before the poses, so that they go into it')
    return act, slot


class _Showing:
    """With this clip as the current one of the target and, when alone, as the only one: its tracks are silent. Bones without a key in it stand at rest.
    Everything that this clip or those it replaces have keys for is put back afterwards."""
    def __init__(self, target, act, slot, alone=True): self.target, self.act, self.slot, self.alone = target, act, slot, alone

    def __enter__(self):
        t = self.target; ad = self.ad = t.animation_data or t.animation_data_create(); self.was = ad.action, ad.action_slot, ad.use_nla; self.keep = None
        live = [s.action for tr in ad.nla_tracks if not tr.mute for s in tr.strips if s.action] if self.alone and ad.use_nla else []
        if self.act == ad.action and not live: return
        bones = list(t.pose.bones) if getattr(t, 'type', '') == 'ARMATURE' else []; turns = ('rotation_mode', 'location', 'rotation_quaternion', 'rotation_euler', 'rotation_axis_angle', 'scale')
        paths = [b.path_from_id(n) for b in bones for n in turns]; self.keep = {}
        for q in dict.fromkeys(paths + [c.data_path for a in [self.act, ad.action, *live] for c in curves(a)]):
            try: v = t.path_resolve(q)
            except ValueError: continue                     # a curve for something that is gone
            self.keep[q] = tuple(v) if hasattr(v, '__len__') and not isinstance(v, str) else v
        if bones: _rest(t)
        ad.action = self.act; ad.action_slot = self.slot
        if self.alone: ad.use_nla = False

    def __exit__(self, *_):
        if self.keep is None: return
        t, ad = self.target, self.ad; ad.action, slot, ad.use_nla = self.was
        if ad.action: ad.action_slot = slot                 # None too: Blender gives it one when the clip is set
        for q, v in self.keep.items():
            if q.endswith('"]'): on, _, n = q.rpartition('["'); (t.path_resolve(on) if on else t)[bpy.utils.unescape_identifier(n[:-2])] = v
            else: on, _, n = q.rpartition('.'); setattr(t.path_resolve(on) if on else t, n, v)
        sc = bpy.context.scene; sc.frame_set(sc.frame_current, subframe=sc.frame_subframe)


def moments(target, clip=None, dst='moments.png', width=320, most=8, loop=None):
    """One sheet of the frames that carry a clip, instead of every frame evenly: the first, each extreme pose (where the movement turns back or
    rests), the largest of those in between, where it leaves the ground and lands, the fastest, and under them the seam: the last frame and the first side
    by side, with a picture of their difference between them. Black there means that the loop closes; what glows is what jumps.
    target: a rig or an object. clip: the name of one of its clips, or None for the one it has now; its other clips and tracks are silent.
    loop: whether the clip is meant to repeat. True, or a name that says loop or cycle: a seam that does not close is a should fix. None: a note.
    most: how many extremes and frames in between at the most, the largest first; what is left out is said on the sheet. Looks through the scene's
    camera, with its own light and settings, `width` pixels a panel.
    Returns {'sheet', 'first', 'extremes', 'between', 'ground' (last on it, first on it), 'fastest', 'bone' (that
    moves most on it), 'pace' (its metres a second), 'last', 'left_out', 'jump' (metres the posed
    skeleton is off at the join), 'changed' (share of the picture that differs between last and first), 'notes'}. The frames are chosen by the
    bones, so a clip that moves only shape keys or materials has no extremes here; its seam is still looked at, in the picture."""
    from PIL import Image
    import numpy as np
    _posed(target); act, slot = _find(target, clip); a, b = act.frame_range if act.use_frame_range else (f([k.co.x for c in _keyed(act, slot) for k in c.keyframe_points]) for f in (min, max)); first, last = math.floor(a), math.ceil(b); sc = bpy.context.scene
    if last <= first: raise ValueError(f'the clip {act.name} is one frame long: there is no motion to look at')
    if loop is None and any(w in act.name.lower() for w in ('loop', 'cycle')): loop = True
    _room(dst); code = state()
    with _Showing(target, act, slot):
        names, P = _track(target, first, last); every = _extremes(P); tops, rest = ([(first + f, by) for f, top, by in every if top == t] for t in (True, False))
        few = min(len(rest), max(most // 4, most - len(tops))); far, between = _choose(tops, most - few), _choose(rest, few); left = sorted(f for f, _ in tops + rest if f not in far + between)
        roots = {b.name for b in target.data.bones if not b.parent and b.children} if target.type == 'ARMATURE' else {}; feet = [i for i, n in enumerate(names) if n not in roots] or slice(None)       # a root often stays on the floor when the figure jumps
        lands = {first + i: w for i, w in _landings(P[:, feet]).items()} if target.type == 'ARMATURE' else {}; ground = _choose([(f, 1) for f in lands], 4)
        step = np.linalg.norm(np.diff(P, axis=0), axis=-1); fast = first + 1 + int(np.sqrt((step ** 2).mean((1, 2))).argmax()); quick = step[fast - first - 1].max(-1); lead = int(quick.argmax()); pace = quick[lead] * sc.render.fps / sc.render.fps_base
        jump, bone, bad = _seam(names, P); pics, said = _shoot([first, last, fast, *far, *between, *ground], width, code)
        notes = loop_notes(target, last - first, first) + bad if loop else [note(f'if this clip repeats: {n.seen}', n.fix) for n in bad] if loop is None else []
    a, b = (np.asarray(pics[f], np.int16) for f in (last, first)); d = np.abs(a - b).max(-1); changed = float((d > 12).mean())
    if max(np.ptp(b, axis=(0, 1)).max(), np.ptp(a, axis=(0, 1)).max()) < 8: notes.append(should('there is nothing to see in the first and the last picture, so a black seam proves nothing', 'Light the scene, and point the camera at what moves'))
    elif loop is not False and any('jumps' in n.seen for n in bad) and changed < .001: notes.append(note('the pictures of the first and the last frame are the same although the skeleton jumps: this camera does not see it', 'Look from another side'))
    elif loop is not False and not bad and changed > .005: notes.append((should if loop else note)(f'{"" if loop else "if this clip repeats: "}the skeleton closes and the picture does not: {changed:.1%} of it differs between the last frame and the first', 'Look at what glows in the seam: a shape key, a material, a light or another object that does not return'))
    words = lambda f: ', '.join([w for w, on in (('first', f == first), ('extreme', f in far), ('in between', f in between), (lands.get(f), f in ground), (f'fastest: {names[lead]} at {pace:.2g} m a second', f == fast)) if on])
    row = [(f'{f}: {words(f)}', pics[f]) for f in sorted({first, fast, *far, *between, *ground})]; columns = 5
    rows = [row[i:i + columns] for i in range(0, len(row), columns)]; more = f'. {len(left)} more turns are left out (most={most})' if left else ''
    glow = Image.fromarray(np.clip(d * 4, 0, 255).astype(np.uint8)).convert('RGB')
    rows.append([(f'the seam. {last}: last{more}', pics[last]), (f'difference: {changed:.1%} of the picture; {bone} is {_mm(jump)} off', glow), (f'{first}: first', pics[first])])
    _finish(_panels(rows, width), dst, said); finding.about(notes, target.name, 'motion.moments')
    print(f'{act.name}: first {first}, extremes {", ".join(map(str, far)) or "none"}, fastest {fast}, last {last}{more}; at the join {bone} is {_mm(jump)} off -> {dst}'); finding.show(notes, '  ')
    return {'sheet': dst, 'first': first, 'extremes': far, 'between': between, 'ground': ground, 'fastest': fast, 'bone': names[lead], 'pace': float(pace), 'last': last, 'left_out': left, 'jump': jump, 'changed': changed, 'notes': notes}


def foot_strip(rig, bone, dst, start, end, ground=None, size=None, width=160, columns=12, drift=None, loop=None):
    """The planted foot on every frame of each contact, side by side, seen level from the side by a camera that does not move, with a red line
    where it first stood and a yellow ring where that same point is now: a foot that slides walks off the line. It shows what rig_check.slide measures,
    and catches one case that does not: a creep of a few millimetres on each frame, which adds up. A contact is a run of frames on which the
    same end of the bone stays near the ground (ground=None: the lowest the bone comes in the range). Near is 1 cm for a figure of 1.7 m, and as
    much less or more for a small or a large one; so is drift, the metres a foot may stray in one contact before it is reported.
    size: metres across one panel (default: a quarter of the rig's height); it grows where a foot slides further than that. loop: whether the frame after `end` is `start`
    again, so that a contact runs on over the join (None: the clip's name says loop or cycle). Returns {'sheet', 'contacts': [{'end', 'first', 'last', 'drift',
    'by_frame': [metres from where it first stood]}], 'notes'}. An in-place walk slides by design: look at it with the travel put in."""
    from PIL import Image, ImageDraw
    _known(rig, [bone]); _posed(rig); _room(dst); sc = bpy.context.scene; now = sc.frame_current, sc.frame_subframe; at = []; body = []; code = state(); solid = [b for b in rig.data.bones if b.use_deform] or list(rig.data.bones)
    try:
        for f in range(start, end + 1): sc.frame_set(f); pb = rig.pose.bones[bone]; at.append(((rig.matrix_world @ pb.head).copy(), (rig.matrix_world @ pb.tail).copy())); body.append(rig.matrix_world @ (sum((rig.pose.bones[b.name].head for b in solid), Vector()) / len(solid)))
        rest = [rig.matrix_world @ p for b in solid for p in (b.head_local, b.tail_local)]
    finally: sc.frame_set(now[0], subframe=now[1])
    spans = [max(p[k] for p in rest) - min(p[k] for p in rest) for k in range(3)]; high = max(spans[2], .3 * max(spans)) or 1.0; near = .01 * high / 1.7; drift = near if drift is None else drift
    act = rig.animation_data.action if rig.animation_data else None; loop = bool(act and any(w in act.name.lower() for w in ('loop', 'cycle'))) if loop is None else loop
    floor = min(p.z for pair in at for p in pair) if ground is None else ground; runs = []
    for k, what in enumerate(('head', 'tail')):
        run = []; mine = []
        for i in range(len(at) + 1):
            if i < len(at) and at[i][k].z - floor < near: run.append(i); continue
            if run: mine.append(run)
            run = []
        if loop and len(mine) > 1 and mine[0][0] == 0 and mine[-1][-1] == len(at) - 1 and (at[-1][k] - at[0][k]).length < 3 * near: mine = mine[1:-1] + [mine[-1] + mine[0]]       # one contact, cut by the join
        runs += [(k, what, run) for run in mine if len(run) > 1]
    runs.sort(key=lambda r: r[2][0])
    out = {'sheet': None, 'contacts': [], 'notes': []}; rows = []; said = None
    for k, what, run in runs:
        p0 = at[run[0]][k]; off = [math.hypot(at[i][k].x - p0.x, at[i][k].y - p0.y) for i in run]; j = off.index(max(off)); frm, to = start + run[0], start + run[-1]; wide = max(size or .25 * high, 2.4 * off[j])
        out['contacts'].append({'end': what, 'first': frm, 'last': to, 'drift': off[j], 'by_frame': off})
        if off[j] > drift: out['notes'].append(should(f'the {what} of {bone} drifts {_mm(off[j])} while it is on the ground, frames {frm} to {to}', 'Pin it with motion.ik and key the handle still, or match the stride to the distance the body travels'))
        whole = next((n for n in range(1, len(run)) if run[n] != run[n - 1] + 1), len(run)); a, b = run[0], run[whole - 1]; half = run[(whole - 1) // 2]; flat = lambda v: Vector((v.x, v.y, 0))
        ways = [flat(at[run[j]][k] - p0)] * (off[j] > drift) + [flat(body[b] - body[a]), flat(at[half][1] - at[half][0]), Vector((0, 1, 0))]       # look across the way it slides; else across the way the body goes; else across the foot
        side = next(v for v in ways if v.length >= .1 * near or v is ways[-1]).normalized().cross(Vector((0, 0, 1)))
        if side.dot(at[half][k] - body[half]) < 0: side.negate()       # from the outside, so that the other leg is behind. Halfway through the contact the foot is under the body
        look = (side * math.cos(math.radians(15)) + Vector((0, 0, math.sin(math.radians(15))))).normalized()       # a little from above, so that a floor hides nothing
        cam = bpy.data.objects.new('foot strip', bpy.data.cameras.new('foot strip')); cam.data.type, cam.data.ortho_scale, cam.data.clip_start, cam.data.clip_end = 'ORTHO', wide, .001 * wide, 100 * wide
        turn = look.to_track_quat('Z', 'Y'); centre = p0 + Vector((0, 0, .3 * wide)); cam.rotation_euler = turn.to_euler(); cam.location = centre + look * 1.5 * wide
        sc.collection.objects.link(cam)
        try: pics, said = _shoot([start + i for i in run], width, code, cam)
        finally: data = cam.data; bpy.data.objects.remove(cam); bpy.data.cameras.remove(data)
        cells = []
        for i, o in zip(run, off):
            im = pics[start + i]; q = turn.inverted() @ (at[i][k] - centre); x, y = im.width / 2 + q.x / wide * im.width, im.height / 2 - q.y / wide * im.width; draw = ImageDraw.Draw(im)
            draw.line([(im.width // 2, 0), (im.width // 2, im.height)], fill=(220, 30, 30)); draw.ellipse([x - 5, y - 5, x + 5, y + 5], outline=(255, 200, 0), width=2); cells.append((f'{start + i}: {o * 1000:.{0 if high > .5 else 1}f} mm', im))
        rows += [cells[i:i + columns] for i in range(0, len(cells), columns)]
    for k, what in enumerate(('head', 'tail')):             # a step or a box: still at one height, and not only at the top of a swing
        z = [p[k].z for p in at]; i = 0
        while i < len(z) and any(r[0] == k for r in runs):
            j = i
            while j + 1 < len(z) and abs(z[j + 1] - z[i]) < .1 * near: j += 1
            fell = i > 0 and z[i - 1] > z[i] or j < len(z) - 1 and z[j + 1] > z[j]; cut = i == 0 or j == len(z) - 1
            if j - i >= (3 if fell else 5) and (fell or cut) and all(p.z - floor >= near for n in range(i, j + 1) for p in at[n]):
                out['notes'].append(note(f'the {what} of {bone} also rests {_mm(z[i] - floor)} higher, frames {start + i} to {start + j}, and that is not looked at', f'Call it again for those frames alone: start={start + i}, end={start + j}')); break
            i = j + 1
    if not runs: out['notes'].append(note(f'{bone} is never on the ground for two frames together between {start} and {end}', 'Give ground= if the floor is not the lowest point it reaches'))
    else: out['sheet'] = _finish(_panels(rows, width), dst, said)
    worst = max((c['drift'] for c in out['contacts']), default=0)
    finding.done(out['notes'], rig.name, 'motion.foot_strip', good=f'{bone}: {len(runs)} contacts, it stays within {_mm(worst)} of where it stood -> {dst}')
    return out
