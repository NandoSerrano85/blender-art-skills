"""Rigs, keys and loops from Python, on Blender 5.0 and later (it hides the slots and channelbags that replaced action.fcurves).

    import motion as m
    rig = m.rig('fox', {'body': ((0,0,.2),(0,0,.6),None), 'head': ((0,0,.6),(0,0,1.1),'body'), 'tail.1': (..., 'body'), 'tail.2': (..., 'tail.1')})
    m.bind(mesh, rig, 'head')                      m.bind_chain(tail, rig, ['tail.1', 'tail.2'])
    m.clip(rig, 'idle')                            # before the first pose: it starts the clip that the keys go into
    m.pose(rig, 'head', {1: (0,0,0), 9: (18,0,0), 14: (-6,0,0), 20: (0,0,0)})          # degrees, turning about the world axes
    m.follow(rig, ['tail.1', 'tail.2'], loop=48);  m.check_loop(rig, 48, posed=True)
    m.moments(rig, 'idle', 'moments.png')          # first, extremes, fastest, and the seam; m.foot_strip(rig, 'foot.L', 'foot.png', 1, 24) for a planted foot
"""
import math, os, re
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'motion.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Matrix, Quaternion, Euler
import finding
from finding import must, note, should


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
            for b in target.pose.bones: b.location, b.rotation_quaternion, b.rotation_euler, b.rotation_axis_angle, b.scale = (0, 0, 0), (1, 0, 0, 0), (0, 0, 0), (0, 0, 1, 0), (1, 1, 1)
    act = next((a for a in own if a.name == name), None) or next((a for a in own if a.get('clip') == name and re.fullmatch(re.escape(name) + r'\.\d+', a.name)), None)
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
    effects on ones. Leave smooth 3D-looking work alone."""
    for c in of(target):
        for m in [m for m in c.modifiers if m.type == 'STEPPED']: c.modifiers.remove(m)
        m = c.modifiers.new('STEPPED'); m.frame_step, m.frame_offset = step, start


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
    inside the body. blend: how wide the blend at every joint is, in the usual depth of the bones under the skin: one width for the whole
    mesh, so thin parts (fingers, tails) blend wider for their size than thick ones. smooth=N sets the smoothing passes by hand instead.
    A point follows at most four bones (see _four): on a rig of five bones or more, a bone that would carry under TAIL (3 %) of a point
    is left out and what a bone loses goes to its parent, along its own chain only. A rig of up to four bones is not touched by this.
    Weights are stored to three decimals. The fingers of figure.retopo(fingers=True) bring their weights with them, and keep them.
    A rig with twist bones (twist()) can be bound again: they get their share of the new weights.
    Until this version the defaults were reach=1.7, smooth=12, which give the old, narrower weights. Weights cannot part limbs that are one
    skin: where legs or arms are fused to each other or the body, model a gap first."""
    import numpy as np
    bpy.context.view_layer.update(); _known(rig, bones or [])
    B = [rig.data.bones[b] for b in (bones or [b.name for b in rig.data.bones if b.use_deform and b.name != 'root']) if not rig.data.bones[b].get('twist')]      # a twist bone lies on another one, and gets its share at the end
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
        if smooth is None:                                  # how far the blend reaches is set by the figure, not by how fine its mesh is: `blend`
            e = float(np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1).mean())     # times the usual depth of the bones under the skin, in steps of the usual edge
            smooth = int(np.clip((blend * float(np.median(D0.min(1))) / max(e, 1e-9)) ** 2, 6, PASSES))
        rows = np.nonzero(deg)[0]
        for _ in range(int(smooth)):
            W[rows] = (W[rows] + mean(W, rows)) / 2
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


def pose(rig, bone, rotate=None, move=None, stretch=None):
    """Keys for one bone. rotate {frame: (x, y, z) degrees about the WORLD axes at rest}, so x is always a nod and z always a turn, however the
    bone was drawn. move {frame: (x, y, z)} metres. stretch {frame: s} squash and stretch along the bone, keeping its volume.
    Between two keys a bone takes the short way round, so keep them under 120 degrees apart: for a half turn or a full spin add keys in
    between (0, 120, 240, 360). A stretched bone passes its stretch to its children."""
    pb = rig.pose.bones[bone]; rest = pb.bone.matrix_local.to_3x3()
    for f, e in (rotate or {}).items():
        q = Euler([math.radians(a) for a in e], 'XYZ').to_matrix()
        pb.rotation_quaternion = (rest.inverted() @ q @ rest).to_quaternion(); pb.keyframe_insert('rotation_quaternion', frame=f)
    for f, v in (move or {}).items():
        pb.location = rest.inverted() @ Vector(v); pb.keyframe_insert('location', frame=f)
    for f, s in (stretch or {}).items():
        k = 1 / math.sqrt(max(s, 0.05)); pb.scale = (k, s, k); pb.keyframe_insert('scale', frame=f)
    same_way(rig)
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
def _track(target, first, last):
    """Where the posed thing is on every frame from first to last, constraints, IK and drivers included: (names, frames x names x 3 points x 3).
    Of a bone: its head, its tail and a point off to its side, which shows a turn about its own length. Bones that only steer are left
    out. Of any other object: the same three points on its axes, half its size away."""
    import numpy as np
    sc = bpy.context.scene; now = sc.frame_current, sc.frame_subframe; rows = []
    bones = [b for b in target.pose.bones if b.bone.use_deform] or list(target.pose.bones) if target.type == 'ARMATURE' else []
    half = max(target.dimensions) / 2 or .5
    try:
        for f in range(first, last + 1):
            sc.frame_set(f); M = target.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
            rows.append([[M @ p for p in (b.head, b.tail, b.head + b.matrix.col[0].xyz.normalized() * b.bone.length / 2)] for b in bones]
                        or [[M.translation, M.translation + M.col[2].xyz.normalized() * half, M.translation + M.col[0].xyz.normalized() * half]])
    finally: sc.frame_set(now[0], subframe=now[1])
    return [b.name for b in bones] or [target.name], np.array([[[tuple(p) for p in b] for b in r] for r in rows], float)


def _size(P):
    """How large the thing is on its first frame, in metres: what a jump or a movement is held against."""
    A = P[0].reshape(-1, 3); return float((A.max(0) - A.min(0)).max()) or 1.0


def _seam(names, P, tolerance=0.02):
    """(the largest jump of the posed skeleton from the last frame to the first in metres, the bone that makes it, the findings)."""
    import numpy as np
    far = lambda A: np.linalg.norm(A, axis=-1).max(-1)      # of a bone's three points, the one that moves most
    least = .05 * _size(P); span = np.maximum(np.linalg.norm(P.max(0) - P.min(0), axis=-1).max(-1), least); jump = far(P[-1] - P[0]); worst = int(jump.argmax()); bad = []
    off = [i for i in np.argsort(-jump) if jump[i] > tolerance * span[i]]; rest = lambda k: f' and {len(k) - 1} more' if len(k) > 1 else ''
    if off: bad.append(should(f'the posed skeleton jumps {jump[off[0]] * 1000:.0f} mm at the join: {names[off[0]]}{rest(off)}', 'Unless it is meant to travel: where the keys close, look at what else moves the bone (an IK target, a constraint, a driver) and make that end where it began'))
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


def export_gltf(path, rig, meshes=None, check=True):
    """Write the rig, its skinned meshes and every clip to a .glb (or .gltf) that a game engine or web viewer reads the same way Blender shows
    it: only this character, clips starting at time 0 under their own names, the rest pose as the bind pose, helper bones left out.
    A looping game clip keeps the repeated pose as its last key (render frames stop one short, a game clip does not). Returns
    rig_check.gltf_report(path): what the file really contains, with notes on anything lost.
    The file holds the mesh, the skin, the shape keys and the clips. It does not hold a look that Blender works out: a cel material arrives white,
    a procedural one blank, and an outline made by a modifier (toon.ink) is not written. The notes say so for each; toon.ink_mesh puts the
    outline in the mesh, where it is exported as a second part of the same mesh."""
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise RuntimeError('This Blender has no glTF exporter: enable the add-on "glTF 2.0 format" (io_scene_gltf2).')
    meshes = meshes or [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
    vl = bpy.context.view_layer; before = [(o, o.select_get()) for o in vl.objects]; active = vl.objects.active
    for o in vl.objects: o.select_set(o == rig or o in meshes)
    vl.objects.active = rig
    try:
        bpy.ops.export_scene.gltf(filepath=path, export_format='GLB' if path.lower().endswith('.glb') else 'GLTF_SEPARATE', use_selection=True,
                                  export_anim_slide_to_zero=True, export_anim_single_armature=False, export_def_bones=any(not b.use_deform for b in rig.data.bones), export_rest_position_armature=True)
    except RuntimeError as e:                               # Blender 5.0 stops at a strip that has lost its slot, 5.3 leaves the clip out
        bare = [a.name for o in [rig, *_faces(meshes)] for a, slot in _clips(o).items() if slot is None and curves(a)]
        if bare: raise RuntimeError(f'the glTF exporter stopped, and the clip {", ".join(bare[:3])} has no slot on its strip. Give the strip its slot: strip.action_slot = strip.action_suitable_slots[0]') from e
        raise
    finally:
        for o, was in before: o.select_set(was)
        vl.objects.active = active
    if not check: return path
    import rig_check
    r = rig_check.gltf_report(path, held=[a.name for a in _held([rig, *_faces(meshes)])])
    keys = max((len(o.data.shape_keys.key_blocks) - 1 for o in meshes if o.data.shape_keys), default=0)
    if r['joints']:
        for owner, who in [(rig, rig.name), *((o.data.shape_keys, o.name) for o in meshes if o.data.shape_keys)]: r['notes'] += _compare(owner, who, {a: a.name in r['animations'] for a in _clips(owner)})
    lines = [o.name for o in meshes if any(m.type == 'SOLIDIFY' and m.use_flip_normals and m.show_viewport for m in o.modifiers)]
    if lines: r['notes'].append(should(f'the ink line of {", ".join(lines[:4])} is a modifier, so it is not in the file' + (' (applying modifiers would write it and throw the shape keys away)' if keys else '') + '. toon.ink_mesh(obj, width) puts the line in the mesh itself, where it is exported with the same skin and shape keys; or let the engine draw its outline'))
    if keys > r['shape_keys']: r['notes'].append(must(f'{keys} shape keys in Blender, {r["shape_keys"]} in the file: a modifier other than Armature stops them from being written', 'Apply or remove it first'))
    print(f'{path}: {r["joints"]} joints, clips {r["animations"] or "none"}'); finding.show(finding.about(r['notes'], os.path.basename(path), 'motion.export'), '  ')
    return r


def export_fbx(path, rig=None, meshes=None, check=True):
    """Write a character (rig, skinned meshes, each clip of the rig as a take) or, with rig=None, plain meshes to a binary .fbx set up for
    a game engine, and return rig_check.fbx_report(path) with notes on what was lost or will arrive wrong.

    The settings, each because the default breaks something (the first one measured in Godot 4.6, tests/test_viewers.py):
      scale        "FBX Units Scale": the file counts in metres and no node carries a scale. Blender's default writes centimetres and
                   scale 100 on the rig: it stands at the right size in the engine, and everything attached to the rig node is 100 times off
      triangles    written as triangles, so the engine and a baked normal map agree on how each quad was cut
      pictures     copied into the file; a picture that exists only in memory cannot be, and is named in the notes
      bones        deform bones only when the rig has helpers, and no leaf bones at the tips
      smoothing    by face, which engines ask for
    Shape keys: an object that has them is written with its modifiers left out (Blender cannot apply both); the notes say which.
    Takes are named "<rig>|<action>" by the exporter. A look that Blender works out (cel, procedural) is not in any file: the notes
    name each such material, as export_gltf does.

    What stands behind this: the file is read back here, opened in Godot 4.6 and opened again in Blender by the tests. Unreal,
    Unity and Maya were not run. Each has settings of its own on the import side that this file cannot fix (Unity's "Convert
    Units" and bake-axis switches, Unreal's import scale and what it takes for the root bone, Maya's working unit and up axis):
    look at the first import there before building on it."""
    if not hasattr(bpy.ops.export_scene, 'fbx'): raise RuntimeError('This Blender has no FBX exporter: enable the add-on "FBX format" (io_scene_fbx).')
    if rig is None and not meshes: raise ValueError('export_fbx needs a rig, or a list of meshes to write without one')
    meshes = list(meshes or [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)])
    notes = _handover(rig, meshes)
    keyed = [o for o in meshes if o.data.shape_keys]
    vl = bpy.context.view_layer; before = [(o, o.select_get()) for o in vl.objects]; active = vl.objects.active
    for o in vl.objects: o.select_set(o == rig or o in meshes)
    vl.objects.active = rig or meshes[0]
    mine = list(_clips(rig)) if rig else []; others = [a for a in bpy.data.actions if a not in mine and not any(a in _clips(o) and a != o.animation_data.action for o in meshes)] if rig else []
    loose = [a.name for a in others if a.users <= a.use_fake_user and 'clip' not in a and (ps := {c.data_path for c in curves(a)}) and all(q.startswith('pose.bones[') and _there(rig, q) for q in ps)]
    bars = []                                               # the exporter writes every action whose curves all fit the rig, whoever it belongs to:
    try:                                                    # one curve that fits nothing keeps those of other characters out, and is taken away again
        for a in others:
            for bag in [bag for layer in a.layers for strip in layer.strips for bag in strip.channelbags]: bars.append((bag, bag.fcurves.new('no such path, for the time of an export')))
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'ARMATURE', 'MESH'} if rig else {'MESH'}, apply_scale_options='FBX_SCALE_UNITS',
                                 use_triangles=True, mesh_smooth_type='FACE', use_tspace=all(o.data.uv_layers for o in meshes), use_mesh_modifiers=not keyed,
                                 path_mode='COPY', embed_textures=True, add_leaf_bones=False, use_armature_deform_only=bool(rig) and any(not b.use_deform for b in rig.data.bones),
                                 bake_anim=bool(rig), bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False)
    finally:
        for bag, c in bars: bag.fcurves.remove(c)
        for o, was in before: o.select_set(was)
        vl.objects.active = active
    if not check: return path
    import rig_check
    try: r = rig_check.fbx_report(path, held=[_take(rig, a) for a in _held([rig])] if rig else ())
    except RuntimeError as e:                               # the file is written; only the reading back failed
        r = {'meshes': [], 'bones': [], 'joints': 0, 'skins': 0, 'influences': 0, 'animations': [], 'lengths': {}, 'materials': [], 'pictures': {}, 'corners': [], 'shape_keys': 0, 'unit': None, 'scaled': {},
             'notes': notes + [should(f'the file was written but could not be read back to check it: {e}')]}
        print(f'{path}: written, not checked'); finding.show(finding.about(r['notes'], os.path.basename(path), 'motion.export'), '  '); return r
    r['notes'] = notes + r['notes']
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
        deform = [b.name for b in rig.data.bones if b.use_deform] if any(not b.use_deform for b in rig.data.bones) else [b.name for b in rig.data.bones]
        if r['joints'] != len(deform): r['notes'].append(must(f'{len(deform)} bones were to be written, {r["joints"]} are in the file', 'Look for bones that are hidden or on a disabled collection, and export again'))
    print(f'{path}: {len(r["meshes"])} meshes, {r["joints"]} bones, takes {r["animations"] or "none"}, {sum(1 for v in r["pictures"].values() if v)} pictures inside'); finding.show(finding.about(r['notes'], os.path.basename(path), 'motion.export'), '  ')
    return r


def _clips(owner):
    """{clip: slot} of an object or its shape keys: the current clip and those on its tracks, each with the slot that is its own."""
    ad = owner.animation_data; out = {}
    for a, slot in ([(ad.action, ad.action_slot), *((s.action, s.action_slot) for t in ad.nla_tracks for s in t.strips)] if ad else ()):
        if a: out[a] = out.get(a) or slot
    return out


def _keyed(act, slot):
    """The curves with keys in one slot of a clip: two things can share a clip, a rig and the face of its mesh for one."""
    bags = [strip.channelbag(slot) for layer in act.layers for strip in layer.strips] if slot else []
    return [c for bag in bags if bag for c in bag.fcurves if len(c.keyframe_points)]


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
          'matrix_local', 'matrix_basis', 'matrix', 'matrix_channel', 'bound_box', 'dimensions', 'mode', 'select', 'hide', 'hide_select', 'hide_viewport', 'pixels', 'packed_file', 'packed_files', 'users_collection', 'users_scene',
          'vertices', 'edges', 'loops', 'polygons', 'attributes', 'color_attributes', 'uv_layers', 'vertex_colors', 'loop_triangles', 'loop_triangle_polygons', 'corner_normals', 'vertex_normals', 'polygon_normals', 'texts', 'warnings', 'location_absolute', 'width', 'height', 'execution_time', 'persistent_uid'}
_seen = {}                                                  # the state of each scene when last looked at, and since when it has been so


def _content(d, say):
    """The large tables of a mesh or a shape key, which are read whole."""
    import numpy as np
    def table(rows, name, wide, kind=np.float32):
        a = np.empty(len(rows) * wide, kind); rows.foreach_get(name, a); say(a.tobytes())
    if isinstance(d, bpy.types.Mesh):
        table(d.vertices, 'co', 3); table(d.loops, 'vertex_index', 1, np.int32); table(d.polygons, 'loop_start', 1, np.int32); table(d.polygons, 'material_index', 1, np.int32); table(d.polygons, 'use_smooth', 1, bool)
        for a in d.attributes:
            how = {'FLOAT': ('value', 1), 'FLOAT_VECTOR': ('vector', 3), 'FLOAT2': ('vector', 2), 'FLOAT_COLOR': ('color', 4), 'BYTE_COLOR': ('color', 4)}.get(a.data_type)
            if how and not a.name.startswith('.'): say(a.name); table(a.data, *how)
        if any(len(v.groups) for v in d.vertices): say(str([[(g.group, round(g.weight, 5)) for g in v.groups] for v in d.vertices]))
    elif isinstance(d, bpy.types.ShapeKey): table(d.data, 'co', 3)
    elif isinstance(d, bpy.types.FCurve): table(d.keyframe_points, 'co', 2); table(d.keyframe_points, 'handle_left', 2); table(d.keyframe_points, 'handle_right', 2); say(''.join(k.interpolation[:3] for k in d.keyframe_points))


def state(scene=None):
    """(a short code for what the scene holds, since when it has been so): keys, poses, rigs, meshes, weights, materials, lights, camera and world.
    The current frame, what is selected and the settings of the render do not count (the stamp speaks of those), nor does the value of
    anything that keys or a driver move, since that is another one on every frame. frames() puts both in each picture, and a sheet made of
    pictures from another state is refused. The time is when the state was first looked at, which is at or after the change. Pixels painted
    into a picture are not seen, nor a simulation's own cache."""
    import hashlib, datetime
    sc = scene or bpy.context.scene; h = hashlib.blake2b(digest_size=8); done, todo = set(), []
    def say(x): h.update(x if isinstance(x, bytes) else x.encode('utf-8', 'surrogatepass')); h.update(b'\0')
    def value(v): return repr(round(v, 5) + 0.0) if isinstance(v, float) else repr([value(x) for x in v]) if hasattr(v, '__len__') and not isinstance(v, (str, bytes, set)) else repr(sorted(v)) if isinstance(v, set) else repr(v)
    def walk(d, path, moved):
        k = (d.as_pointer(), d.bl_rna.identifier)
        if k in done: return
        done.add(k); say(d.bl_rna.identifier); _content(d, say)
        for p in d.bl_rna.properties:
            n = p.identifier; at = f'{path}.{n}' if path else n
            if n in _ASIDE or n.startswith(('active', 'select', 'show_', 'display', 'is_', 'bl_')) or at in moved: continue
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
                try: say(n + value(getattr(d, n)))
                except (AttributeError, RuntimeError, ValueError): pass
        try: own = [(n, d[n]) for n in sorted(d.keys()) if f'{path}["{bpy.utils.escape_identifier(n)}"]' not in moved]
        except (TypeError, AttributeError): own = []        # most things in Blender carry no properties of their own
        for n, v in own:
            if isinstance(v, (int, float, str, bool)): say(n + value(v))
            elif hasattr(v, 'to_list'): say(n + value(v.to_list()))
    def follow(x, n, at, moved):
        if not hasattr(x, 'bl_rna'): return
        if isinstance(x, bpy.types.ID) and not x.is_embedded_data: say(n + x.name); isinstance(x, (bpy.types.Scene, bpy.types.Collection, bpy.types.Screen)) or todo.append(x)
        elif isinstance(x, bpy.types.ID): todo.append(x)
        else: walk(x, at, moved)
    todo += sorted(sc.objects, key=lambda o: o.name) + [x for x in (sc.world, getattr(sc, 'compositing_node_group', None)) if x]
    cuts = sorted((k.frame, k.camera.name) for k in sc.timeline_markers if k.camera); say(str(cuts) if cuts else sc.camera.name if sc.camera else ''); seen = set()       # with cameras on markers the scene's camera is another one from frame to frame
    while todo:
        d = todo.pop(0)
        if d.as_pointer() in seen: continue
        seen.add(d.as_pointer()); ad = getattr(d, 'animation_data', None); moved = set()
        if ad:
            live = [ad.action] + [s.action for t in ad.nla_tracks if not t.mute for s in t.strips]
            moved = {c.data_path for a in live for c in curves(a)} | {c.data_path for c in ad.drivers}
            for a in live:
                for c in curves(a): say(c.data_path + str(c.array_index)); walk(c, '', set())
            for c in ad.drivers: walk(c, '', set())
            for t in ad.nla_tracks:
                if not t.mute: walk(t, '', set())
        walk(d, '', moved)
    code = h.hexdigest()
    if _seen.get(sc.name, ('',))[0] != code: _seen[sc.name] = code, datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    return _seen[sc.name]


def _fresh(paths, what):
    """Refuse frames that no longer show the scene. Frames without a state (made elsewhere, or not PNG) cannot be judged, and a file with nothing in
    it to compare them with says nothing about them."""
    said = [finding.marked(p) if str(p).lower().endswith('.png') else None for p in paths]; codes = {s['state']: s for s in said if s and 'state' in s}
    again = f'Render them again with motion.frames, or pass stale=True to {what} if old pictures are what you want'
    if len(codes) > 1: raise ValueError(f'{what}: these frames show {len(codes)} different states of the scene, so part of them is older than the last edit. {again}')
    if codes and any(o.type in ('MESH', 'ARMATURE', 'CURVE', 'CURVES', 'SURFACE', 'FONT', 'META') for o in bpy.context.scene.objects):
        now, since = state()
        for code, s in codes.items():
            if code != now: raise ValueError(f'{what}: these frames are older than the last edit. They show the scene as it was at {s["since"]}; it has changed since (seen at {since}), so they prove nothing about it. {again}')
    return said


def frames(folder, start=None, count=None, step=1, at=None):
    """Render frames start, start+step, ... as 0000.png, 0001.png, each with a stamp of what made it. A loop stops one short of the repeat.
    Or only the frames that matter, in one batch: at=[1, 9, 14] writes at_0001.png, at_0009.png ... (9.5 is halfway to frame 10). Put right
    everything the batch shows, then render the same batch again, not one still for each change. Each picture also carries its frame, the
    speed of the scene and the state of the scene, by which strip, join and moments know a picture that is older than the last edit.
    A stereo scene is rendered with one eye: a contact sheet, a GIF and a WebP have room for one."""
    if (at is None) == (count is None): raise ValueError('frames: say which frames, either start and count or at=[1, 9, 14]')
    if at is None: jobs = [((1 if start is None else start) + i, f'{i // step:04d}') for i in range(0, count, step)]
    else: jobs = [(f, f'at_{f:04d}' if f == int(f) else f'at_{f:07.2f}') for f in at]
    os.makedirs(folder, exist_ok=True); sc = bpy.context.scene; out = []; both = sc.render.use_multiview
    code, since = state(); fps = round(sc.render.fps / sc.render.fps_base, 4)
    try:
        sc.render.use_multiview = False
        for f, name in jobs:
            sc.frame_set(math.floor(f), subframe=f - math.floor(f)); sc.render.filepath = os.path.join(folder, name + '.png'); bpy.ops.render.render(write_still=True); out.append(sc.render.filepath)
            if sc.render.image_settings.file_format == 'PNG': finding.mark(out[-1], {**finding.stamp(), 'frame': f, 'fps': fps, 'state': code, 'since': since})
    finally: sc.render.use_multiview = both
    return out


def _pace(said):
    """Pictures a second at which these frames play as fast as the scene does: every second frame of 24 a second makes 12. The scene's own
    speed when the frames do not say, or are not evenly spaced."""
    r = bpy.context.scene.render; at = [s.get('frame') for s in said if s and 'fps' in s]; gaps = {round(b - a, 4) for a, b in zip(at, at[1:])}
    if len(at) == len(said) and len(gaps) == 1 and min(gaps) > 0: return said[0]['fps'] / gaps.pop()
    return r.fps / r.fps_base


def join(paths, dst, fps=None, scale=1.0, times=1, stale=False):
    """PNG frames -> looping .webp, .gif or .mp4 (needs Pillow, or ffmpeg for mp4). Transparent frames stay transparent in WebP.
    fps: pictures a second; left out, it plays as fast as the scene does, also when only every second frame was rendered. times=3 writes the
    loop three times over: the file to open and watch, since a jump at the join shows at the join and an mp4 stops at its end. Frames that are
    older than the last edit are refused (stale=True takes them)."""
    said = [None] * len(paths) if stale else _fresh(paths, 'join')
    if fps is None: fps = _pace([finding.marked(p) if str(p).lower().endswith('.png') else None for p in paths] if stale else said)
    paths = list(paths) * times
    if dst.endswith('.mp4'):
        import shutil, subprocess, tempfile
        size = [] if scale == 1 else [f'scale=iw*{scale}:ih*{scale}:flags=lanczos']
        with tempfile.TemporaryDirectory() as d:            # numbered copies: whatever the frames are called, in the order given, and no left-over of a longer run
            for i, p in enumerate(paths): shutil.copyfile(p, os.path.join(d, f'{i:05d}.png'))
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(d, '%05d.png'), '-pix_fmt', 'yuv420p', '-crf', '16', '-vf', ','.join(size + ['pad=ceil(iw/2)*2:ceil(ih/2)*2']), dst], check=True)
        return dst
    from PIL import Image
    ims = [Image.open(p) for p in paths]
    if scale != 1: ims = [i.resize((round(i.width * scale), round(i.height * scale)), Image.LANCZOS) for i in ims]
    unit = 1 if dst.endswith('.webp') else 10               # a GIF counts in hundredths of a second
    ends = [round(1000 * k / fps / unit) * unit for k in range(len(ims) + 1)]; last = [b - a for a, b in zip(ends, ends[1:])]        # rounded where each ends, so that the whole is as long as it should be
    if dst.endswith('.webp'): ims[0].save(dst, save_all=True, append_images=ims[1:], duration=last, loop=0, quality=88, method=4)
    else:
        q = [i.convert('RGB').quantize(255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for i in ims]
        q[0].save(dst, save_all=True, append_images=q[1:], duration=last, loop=0)
    return dst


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
    if not stale: _fresh(paths, 'strip')
    said = {k: v for k, v in finding.stamp_of(paths).items() if k != 'frame'}; ims = [Image.open(p).convert('RGBA') for p in paths]; h = round(width * ims[0].height / ims[0].width)
    W = Image.new('RGB', (columns * width, -(-len(ims) // columns) * h), (225, 230, 230))
    for i, im in enumerate(ims): im = im.resize((width, h), Image.BOX); W.paste(im, ((i % columns) * width, i // columns * h), im)
    return _finish(W, dst, said)


def _shoot(at, width, camera=None, height=None):
    """Render these frames small, for a sheet: ({frame: picture on grey}, the stamp). camera: another than the scene's own, with square pictures."""
    import tempfile
    from PIL import Image
    sc = bpy.context.scene; r = sc.render; code, since = state(); keep = [(r, n, getattr(r, n)) for n in ('resolution_x', 'resolution_y', 'resolution_percentage', 'filepath', 'use_border')]
    keep += [(sc, 'camera', sc.camera), (r.image_settings, 'file_format', r.image_settings.file_format)]; marks = [(k, k.camera) for k in sc.timeline_markers if k.camera]
    now = sc.frame_current, sc.frame_subframe
    try:
        if camera:
            for k, _ in marks: k.camera = None              # a marker would put its own camera in place of this one
            sc.camera = camera; r.resolution_x, r.resolution_y, r.resolution_percentage, r.use_border = width, height or width, 100, False
        elif sc.camera is None and not marks: raise ValueError('there is no camera in the scene to look through: studio.camera([body]) in blender-lighting-render places one')
        else: r.resolution_percentage = max(1, min(r.resolution_percentage, math.ceil(100 * width / r.resolution_x)))
        r.image_settings.file_format = 'PNG'
        with tempfile.TemporaryDirectory() as d:
            paths = frames(d, at=sorted(set(at))); said = finding.stamp_of(paths); out = {}
            for f, p in zip(sorted(set(at)), paths):
                im = Image.open(p).convert('RGBA'); W = Image.new('RGBA', im.size, (225, 230, 230, 255)); W.alpha_composite(im); out[f] = W.convert('RGB').resize((width, round(width * im.height / im.width)), Image.LANCZOS)
    finally:
        for o, n, v in keep: setattr(o, n, v)
        for k, c in marks: k.camera = c
        sc.frame_set(now[0], subframe=now[1])
    return out, {**{k: v for k, v in said.items() if k != 'frame'}, 'state': code, 'since': since}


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
    middle = lambda i, sign: i + next((k for k in range(1, len(x) - i) if (x[i] - x[i + k]) * sign > .02 * least), len(x) - i) // 2
    for i in range(1, len(x)):
        if x[i] > x[high] + .02 * least: high = i
        if x[i] < x[low] - .02 * least: low = i
        if way >= 0 and x[high] - x[i] >= least:
            if high: out.append((middle(high, 1), x[high]))
            way, low = -1, i
        elif way <= 0 and x[i] - x[low] >= least:
            if low: out.append((middle(low, -1), x[low]))
            way, high = 1, i
    ends = [x[0]] + [v for _, v in out] + [x[-1]]
    return [(i, by) for (i, v), a, b in zip(out, ends, ends[2:]) if (by := min(abs(v - a), abs(v - b))) >= least]


def _extremes(P):
    """The frames (from 0) on which the pose, or the height and place of the whole, turns back: the drawings that carry the action, as
    [(frame, True for an extreme, False for a passing pose)], the largest first. The pose is read from its main directions of change. A
    lesser one that turns while the whole is moving fast is the pose halfway between two extremes: the passing pose of a walk, the top of an arc."""
    import numpy as np
    A = P.reshape(len(P), -1, 3); mid = A.mean(1); size = _size(P); shape = (A - mid[:, None]).reshape(len(P), -1); shape = shape - shape.mean(0); found = []
    pace = np.sqrt((np.diff(A, axis=0) ** 2).sum(-1).mean(1)); slow = lambda f: pace[max(f - 1, 0):f + 1].mean() < .5 * pace.max()
    U, s, _ = np.linalg.svd(shape, full_matrices=False); T = U * s / math.sqrt(A.shape[1]); reach = float(np.ptp(T, axis=0).max())
    if reach > .0003 * size: found += [(f, by, k == 0 or slow(f)) for k in range(min(4, T.shape[1])) for f, by in _turns(T[:, k], .1 * reach)]
    found += [(f, by, True) for k in range(3) for f, by in _turns(mid[:, k], .04 * size)]
    out = []
    for f, _, top in sorted(found, key=lambda t: (not t[2], -t[1])):
        if 1 < f < len(P) - 2 and all(abs(f - g) > 2 for g, _ in out): out.append((f, top))
    return out


class _Showing:
    """With this clip as the only one that moves the target; everything is put back afterwards. None: the clip it has."""
    def __init__(self, target, name): self.target, self.name = target, name

    def __enter__(self):
        t, ad = self.target, self.target.animation_data; act = ad.action if ad else None
        if self.name is not None: act = bpy.data.actions.get(self.name)
        if act is None: raise ValueError(f'{t.name} has no clip' + (f' called {self.name}. There are: {", ".join(a.name for a in bpy.data.actions) or "none"}' if self.name else ': key it first'))
        if not any(len(c.keyframe_points) for c in curves(act)): raise ValueError(f'the clip {act.name} holds no keys: call motion.clip before the poses, so that they go into it')
        ad = ad or t.animation_data_create(); self.ad, self.act, self.slot, self.keep = ad, ad.action, ad.action_slot, None
        if act != ad.action:
            things = list(t.pose.bones) if t.type == 'ARMATURE' else [t]
            self.keep = [(b, b.location.copy(), b.rotation_quaternion.copy(), b.rotation_euler.copy(), b.scale.copy()) for b in things]
            if t.type == 'ARMATURE':
                for b in things: b.location, b.rotation_quaternion, b.rotation_euler, b.scale = (0, 0, 0), (1, 0, 0, 0), (0, 0, 0), (1, 1, 1)
            ad.action = act; fit = ad.action_suitable_slots
            if ad.action_slot is None and len(fit): ad.action_slot = fit[0]
        return act

    def __exit__(self, *_):
        if self.keep is None: return
        self.ad.action = self.act
        if self.act and self.slot: self.ad.action_slot = self.slot
        for b, l, q, e, s in self.keep: b.location, b.rotation_quaternion, b.rotation_euler, b.scale = l, q, e, s
        bpy.context.scene.frame_set(bpy.context.scene.frame_current)


def moments(target, clip=None, dst='moments.png', width=320, most=8, loop=None):
    """One sheet of the frames that carry a clip, instead of every frame evenly: the first, each extreme pose (where the movement turns back), the
    passing poses between them, the fastest, and under them the seam: the last frame and the first side by side, with a picture of their difference between them. Black there means
    that the loop closes; what glows is what jumps. target: a rig or an object. clip: the name of the clip, or None for the one it has now.
    loop: whether the clip is meant to repeat (None: its name says loop or cycle); then a seam that does not close is among the notes.
    most: how many extremes and passing poses at the most, the largest first. Looks through the scene's camera, with its own light and settings, `width` pixels a panel.
    Returns {'sheet', 'first', 'extremes', 'passing', 'fastest', 'last', 'left_out' (those beyond `most`), 'jump' (metres the posed skeleton is off at the join),
    'changed' (share of the picture that differs between last and first), 'notes'}. The frames are chosen by the bones, so a clip that moves only
    shape keys or materials has no extremes here."""
    from PIL import Image
    import numpy as np
    with _Showing(target, clip) as act:
        first, last = math.floor(act.frame_range[0]), math.ceil(act.frame_range[1])
        if last <= first: raise ValueError(f'the clip {act.name} is one frame long: there is no motion to look at')
        names, P = _track(target, first, last); every = _extremes(P); far = sorted(first + f for f, top in every[:most] if top); between = sorted(first + f for f, top in every[:most] if not top)
        speed = np.sqrt((np.diff(P, axis=0) ** 2).sum(-1).mean((1, 2))); fast = first + 1 + int(speed.argmax())
        jump, bone, bad = _seam(names, P); rate = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
        pics, said = _shoot([first, last, fast, *far, *between], width)
        if loop is None: loop = any(w in act.name.lower() for w in ('loop', 'cycle'))
        notes = loop_notes(target, last - first, first) + bad if loop else []
    a, b = (np.asarray(pics[f], np.int16) for f in (last, first)); d = np.abs(a - b).max(-1); changed = float((d > 12).mean())
    words = lambda f: ', '.join([w for w, on in (('first', f == first), ('extreme', f in far), ('passing', f in between), (f'fastest: {speed.max() * rate:.2g} m a second', f == fast)) if on])
    row = [(f'{f}: {words(f)}', pics[f]) for f in sorted({first, fast, *far, *between})]; columns = 5
    rows = [row[i:i + columns] for i in range(0, len(row), columns)]
    glow = Image.fromarray(np.clip(d * 4, 0, 255).astype(np.uint8)).convert('RGB')
    rows.append([(f'the seam. {last}: last', pics[last]), (f'difference: {changed:.1%} of the picture; {bone} is {jump * 1000:.0f} mm off', glow), (f'{first}: first', pics[first])])
    _finish(_panels(rows, width), dst, said); finding.about(notes, target.name, 'motion.moments')
    print(f'{act.name}: first {first}, extremes {", ".join(map(str, far)) or "none"}, fastest {fast}, last {last}; at the join {bone} is {jump * 1000:.0f} mm off -> {dst}'); finding.show(notes, '  ')
    return {'sheet': dst, 'first': first, 'extremes': far, 'passing': between, 'fastest': fast, 'last': last, 'left_out': sorted(first + f for f, _ in every[most:]), 'jump': jump, 'changed': changed, 'notes': notes}


def foot_strip(rig, bone, dst, start, end, ground=None, size=None, width=160, columns=12, drift=0.01):
    """The planted foot on every frame of each contact, side by side, seen level from the side by a camera that does not move, with a red line
    where it first stood: a foot that slides walks off the line. It shows what rig_check.slide measures, and catches one case that does not: a creep of
    a few millimetres on each frame, which adds up. A contact is a run of frames on which the same end of the bone stays within 1 cm of the
    ground (ground=None: the lowest the bone comes in the range). size: metres across one panel (default: a quarter of the rig's height).
    drift: metres a foot may stray in one contact before it is reported. Returns {'sheet', 'contacts': [{'end', 'first', 'last', 'drift',
    'by_frame': [metres from where it first stood]}], 'notes'}. An in-place walk slides by design: look at it with the travel put in."""
    from PIL import Image, ImageDraw
    _known(rig, [bone]); sc = bpy.context.scene; now = sc.frame_current; at = []
    try:
        for f in range(start, end + 1): sc.frame_set(f); pb = rig.pose.bones[bone]; at.append(((rig.matrix_world @ pb.head).copy(), (rig.matrix_world @ pb.tail).copy()))
        middle = rig.matrix_world @ (sum((b.head_local for b in rig.data.bones), Vector()) / len(rig.data.bones))
    finally: sc.frame_set(now)
    floor = min(p.z for pair in at for p in pair) if ground is None else ground; runs = []
    for k, what in enumerate(('head', 'tail')):
        run = []
        for i in range(len(at) + 1):
            if i < len(at) and at[i][k].z - floor < .01: run.append(i); continue
            if len(run) > 1: runs.append((k, what, run))
            run = []
    runs.sort(key=lambda r: r[2][0]); high = rig.matrix_world.to_scale().z * (max(max(b.head_local.z, b.tail_local.z) for b in rig.data.bones) - min(min(b.head_local.z, b.tail_local.z) for b in rig.data.bones))
    out = {'sheet': None, 'contacts': [], 'notes': []}; size = size or .25 * (high or 1.0); rows = []; said = None
    for k, what, run in runs:
        p0 = at[run[0]][k]; off = [math.hypot(at[i][k].x - p0.x, at[i][k].y - p0.y) for i in run]; j = off.index(max(off)); frm, to = start + run[0], start + run[-1]
        out['contacts'].append({'end': what, 'first': frm, 'last': to, 'drift': off[j], 'by_frame': off})
        if off[j] > drift: out['notes'].append(should(f'the {what} of {bone} drifts {off[j] * 1000:.0f} mm while it is on the ground, frames {frm} to {to}', 'Pin it with motion.ik and key the handle still, or match the stride to the distance the body travels'))
        way = Vector((at[run[j]][k].x - p0.x, at[run[j]][k].y - p0.y, 0))        # look across the way it slides, or across the foot when it does not
        if way.length < .001: way = Vector((*(at[run[0]][1] - at[run[0]][0]).xy, 0))
        if way.length < .001: way = Vector((0, 1, 0))
        side = way.normalized().cross(Vector((0, 0, 1)))
        if side.dot(p0 - middle) < 0: side.negate()         # from the outside, so that the other leg is behind
        look = (side * math.cos(math.radians(15)) + Vector((0, 0, math.sin(math.radians(15))))).normalized()       # a little from above, so that a floor hides nothing
        cam = bpy.data.objects.new('foot strip', bpy.data.cameras.new('foot strip')); cam.data.type, cam.data.ortho_scale, cam.data.clip_start = 'ORTHO', size, .001
        cam.rotation_euler = look.to_track_quat('Z', 'Y').to_euler(); cam.location = p0 + Vector((0, 0, .3 * size)) + look * 1.5 * size
        code = state(); sc.collection.objects.link(cam)
        try: pics, said = _shoot([start + i for i in run], width, cam); said.update(state=code[0], since=code[1])
        finally: data = cam.data; bpy.data.objects.remove(cam); bpy.data.cameras.remove(data); _seen[sc.name] = code       # the camera came and went: not an edit
        cells = []
        for i, o in zip(run, off):
            im = pics[start + i]; ImageDraw.Draw(im).line([(im.width // 2, 0), (im.width // 2, im.height)], fill=(220, 30, 30)); cells.append((f'{start + i}: {o * 1000:.0f} mm', im))
        rows += [cells[i:i + columns] for i in range(0, len(cells), columns)]
    if not runs: out['notes'].append(note(f'{bone} is never on the ground for two frames together between {start} and {end}', 'Give ground= if the floor is not the lowest point it reaches'))
    else: out['sheet'] = _finish(_panels(rows, width), dst, said)
    worst = max((c['drift'] for c in out['contacts']), default=0)
    finding.done(out['notes'], rig.name, 'motion.foot_strip', good=f'{bone}: {len(runs)} contacts, it stays within {worst * 1000:.0f} mm of where it stood -> {dst}')
    return out
