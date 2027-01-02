"""The faults a first rig has: bone roll, no bend at knee or elbow, a joint outside its part, weights where they cannot be, and a side
named wrong. rig_check.check runs all of it, so nothing here has to be called by name:

    notes = rig_check.check(rig)                        # or rig_check.check(rig, meshes)

Nothing here is a must fix of its own: each of these is right on some rig, so a person decides. Every shape is read with the rig at rest.
Only a clip that bends a knee or an elbow off its hinge comes from joints.check, with the severity it has there.
"""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'rig_faults.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import finding, joints, rig_check
from finding import note, should

ROLL = 30           # degrees that two bones of one chain may be rolled against each other (house)
AXIS = 30           # degrees the hinge of a knee may stand off both side axes of the shin (house; the kit's stay under 9)
ARM_AXIS = 35       # the same for an elbow, said only with hand=True: the kit's own elbows stand 38 off, as Blender rolls an arm drawn half down
STRAIGHT = 1        # degrees under which a knee or an elbow has no bend at rest (house; the kit's have 3 to 12)
WRONG = 2           # degrees of bend the wrong way (house)
SIDEWAYS = 5        # degrees of bend, in a direction no hinge of a person folds, that IK would follow (house)
DEPTH = .12         # a joint nearer to the front or the back of its limb than this share of the thickness (house)
IN = .6             # share of a bone's length that has to lie in the skin (house)
HARD = ('teeth', 'tooth', 'eye', 'eyeball', 'headband', 'helmet', 'glasses', 'crown', 'earring', 'horn', 'ornament')     # what a name says is hard
SOFT = ('lid', 'lash', 'brow', 'socket', 'shadow', 'patch', 'bag')                                                      # ... unless it also says this
FACE = ('brow', 'lid', 'lip', 'nose', 'nostril', 'cheek', 'chin', 'jaw', 'forehead', 'temple', 'eye')      # a face's little bones are rolled every way, Rigify's too
ON_HEAD = ('teeth', 'tooth', 'eye', 'eyeball', 'headband', 'helmet', 'glasses', 'crown', 'earring')
RAYS = [Vector(d).normalized() for d in [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)] + [(x, y, z) for x in (1, -1) for y in (1, -1) for z in (1, -1)]]


def _some(rows, n=6): return ', '.join(rows[:n]) + (f' and {len(rows) - n} more' if len(rows) > n else '')


# ------------------------------------------------------------------ roll
def _chains(rig):
    """(upper, lower) for each deforming bone that carries on where its deforming parent ends, in nearly the same direction."""
    for b in rig.data.bones:
        p = b.parent
        if not p or not b.use_deform or not p.use_deform or min(b.length, p.length) < 1e-6: continue
        if any(w in (b.name + ' ' + p.name).lower() for w in ('twist', 'thumb', 'palm')) or finding.named(p.name, 'hand', 'foot', 'head', 'clavicle', 'collar', 'shoulder', 'pelvis', 'hips', *FACE): continue      # these are turned on purpose, or start something new
        a, d = (p.tail_local - p.head_local).normalized(), (b.tail_local - b.head_local).normalized()
        if a.angle(d, 0) < math.radians(40) and (b.head_local - p.tail_local).length < .25 * p.length: yield p, b, a, d


def _roll(rig):
    """Bones of one chain whose side axes do not go on from each other."""
    off = []
    for p, b, a, d in _chains(rig):
        x = a.rotation_difference(d) @ p.matrix_local.to_3x3().col[0]
        angle = math.degrees(x.angle(b.matrix_local.to_3x3().col[0], 0))
        if angle > ROLL: off.append(f'{b.name} is turned {angle:.0f} degrees about its own length against {p.name}')
    return [should(f'bone roll: {_some(off)}. The same rotation then bends one the other way than the next: the limb or tail twists as it curls',
                   'In Edit Mode select the chain and use Armature, Bone Roll, Recalculate Roll (or type the same Roll), then test by rotating all of them about X')] if off else []


def _hinges(p, hand):
    """The hinge of a knee or an elbow, and the side axes of the bone below it."""
    notes = []
    for joint in ('knee', 'elbow'):
        if joint == 'elbow' and not hand: continue
        most = AXIS if joint == 'knee' else ARM_AXIS
        for s in ('.L', '.R'):
            upper, lower = p.rest(joints.BASE[joint][0] + s), p.bone[joints.BASE[joint][1] + s]
            way = joints._flat(p.fold(joint, s), upper); hinge = upper.cross(way).normalized()
            M = p.frame @ p.rig.data.bones[lower].matrix_local.to_3x3(); y = M.col[1].normalized(); h = hinge - y * hinge.dot(y)
            if h.length < .5: continue
            off = min(math.degrees(math.acos(min(1.0, abs(h.normalized().dot(M.col[i].normalized()))))) for i in (0, 2))
            if off <= most: continue
            seen = f'the {joint} of {lower} folds about a line {off:.0f} degrees off both of the bone\'s side axes: turned by hand about X or Z it bends askew'
            cure = f'Select {lower} in Edit Mode and set Roll so that its X axis points across the {joint} (turn on Axes under Viewport Display to see it)'
            notes.append(should(seen, cure) if joint == 'knee' else note(seen, cure + '. motion.pose and joints.bend_elbow do not mind'))
    return notes


# ------------------------------------------------------------------ the bend at rest
def _rest_bend(p):
    """A knee or an elbow drawn straight, bent backward, or bent out to the side."""
    notes = []; ik = _under_ik(p.rig)
    for joint in ('knee', 'elbow'):
        for s in ('.L', '.R'):
            upper, lower = p.rest(joints.BASE[joint][0] + s), p.rest(joints.BASE[joint][1] + s); name = p.bone[joints.BASE[joint][1] + s]
            bend = math.degrees(upper.angle(lower, 0)); ways = [p.fold(joint, s)] if joint == 'elbow' else p.folds(joint, s)
            aside = lower - upper * lower.dot(upper); where = f'the {joint} at {name}'
            if bend < STRAIGHT:
                if name not in ik: notes.append(note(f'{where} is straight at rest ({bend:.1f} degrees): IK cannot tell which way to fold it, and some engines guess too',
                                                     'Right for a rig that only gets rotations. Else move the joint a little ' + ('forward' if joint == 'knee' else 'back') + ' in Edit Mode, then bind again'))
                continue
            if aside.length < 1e-6: continue
            turn = min(math.degrees(aside.angle(joints._flat(w, upper), 0)) for w in ways)
            back = bend * -math.cos(math.radians(turn))                    # the part of the bend that goes the wrong way
            if turn > 120 and back > WRONG:
                notes.append(should(f'{where} is bent the wrong way at rest, by {back:.0f} degrees: ' + ('the knee points backward, as a bird\'s leg looks' if joint == 'knee' else 'the elbow points forward') + ', and IK folds it that way',
                                    'Move the joint ' + ('forward' if joint == 'knee' else 'back') + ' in Edit Mode until the limb is bent a few degrees the other way, then bind again'))
            elif 60 < turn <= 120 and bend > SIDEWAYS:
                notes.append(should(f'{where} is bent {bend:.0f} degrees sideways at rest: IK folds it out to the side',
                                    'Move the joint in Edit Mode so that the slight bend points ' + ('forward' if joint == 'knee' else 'back'), ))
    return notes


def _under_ik(rig):
    out = set()
    for pb in rig.pose.bones:
        for c in pb.constraints:
            if c.type != 'IK': continue
            chain = [pb] + list(pb.parent_recursive)[:max(c.chain_count - 1, 0)]
            out |= {b.name for b in chain}
    return out


# ------------------------------------------------------------------ the skin as it stands at rest
def _meshes(rig, meshes):
    own = list(meshes) if meshes is not None else rig_check.skins(rig)
    return own + [o for o in bpy.data.objects if o.type == 'MESH' and o.parent == rig and o.parent_type == 'BONE' and o not in own]


def _skin(rig, meshes):
    """(a tree of every face, the largest extent, points) of the meshes in the room, as they stand when the rig is at rest."""
    was = rig.data.pose_position; verts, faces = [], []
    try:
        rig.data.pose_position = 'REST'; dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        for o in meshes:
            ev = o.evaluated_get(dg); me = ev.to_mesh(); at = len(verts); M = ev.matrix_world
            verts += [M @ v.co for v in me.vertices]; faces += [[at + i for i in f.vertices] for f in me.polygons]; ev.to_mesh_clear()
    finally:
        rig.data.pose_position = was; bpy.context.view_layer.update()
    if not faces: return None, 0, None
    size = max(max(v[i] for v in verts) - min(v[i] for v in verts) for i in range(3))
    return BVHTree.FromPolygons(verts, faces), max(size, 1e-6), verts


def _in(tree, q, near):
    """Is the point in the skin? Not by counting crossings, which open, overlapping and inside-out meshes upset: it is in when nearly every ray from it meets skin, or when it lies on it."""
    hit = tree.find_nearest(q)
    if hit[0] is not None and hit[3] <= near: return True
    return sum(tree.ray_cast(q, d)[0] is not None for d in RAYS) >= 11


def _carried(rig, meshes):
    """({bone: (from, to) the stretch of it, as shares of its length, that has points following it half or more}, {bones whose skin is shared with another bone}).
    Past that stretch a bone is a pointer: the head bone of a body that ends at the neck, a toe's tip."""
    held, soft = {}, {}; B = rig.data.bones; inv = rig.matrix_world.inverted()
    for o in meshes:
        if o.parent == rig and o.parent_type == 'BONE': held[o.parent_bone] = (0.0, 1.0)
        names = {g.index: g.name for g in o.vertex_groups if g.name in B}
        axis = {n: (B[n].head_local.copy(), B[n].tail_local - B[n].head_local) for n in names.values()}; M = inv @ o.matrix_world
        for v in o.data.vertices:
            at = None
            for g in v.groups:
                n = names.get(g.group)
                if n is None: continue
                if g.weight >= .5:
                    at = M @ v.co if at is None else at; a, d = axis[n]; t = (at - a).dot(d) / max(d.length_squared, 1e-12); lo, hi = held.get(n, (t, t)); held[n] = (min(lo, t), max(hi, t))
                if .1 < g.weight < .9: soft[n] = soft.get(n, 0) + 1
    return held, {n for n, c in soft.items() if c >= 3}


def _inside(rig, meshes, p=None):
    """Bones that lie outside the skin they move, and joints that hug the front or the back of their limb."""
    meshes = _meshes(rig, meshes); tree, size, _ = _skin(rig, meshes)
    if tree is None: return []
    held, soft = _carried(rig, meshes); M = rig.matrix_world; near = .006 * size; notes = []; out = []
    body = set(p.bone.values()) if p else set()
    for b in rig.data.bones:
        if not b.use_deform or b.name not in held or b.name not in body | soft: continue      # a hard part may turn about a point outside itself
        lo, hi = held[b.name]; lo = min(max(lo, 0.0), .75); hi = max(min(hi, 1.0), lo + .05)
        a, c = (M @ b.head_local).lerp(M @ b.tail_local, lo), (M @ b.head_local).lerp(M @ b.tail_local, hi)
        share = sum(_in(tree, a.lerp(c, (i + .5) / 10), near) for i in range(10)) / 10
        if share < IN: out.append((share, b.name))
    if out:
        rows = [f'{n} ({1 - s:.0%} outside)' for s, n in sorted(out)]
        notes.append(should(f'bones outside the skin they move: {_some(rows)}. The part swings round a point beside it, so it slides and tears when it bends',
                            'Move the bone into the middle of its part in Edit Mode (look from the front and from the side), then bind again'))
    if p:
        ahead = (p.room().to_3x3() @ p.ahead).normalized()
        hugs = []
        for joint, part in (('elbow', 'low'), ('wrist', 'hand'), ('knee', 'shin'), ('ankle', 'foot')):
            for s in ('.L', '.R'):
                n = p.bone.get(part + s)
                if not n: continue
                at = M @ rig.data.bones[n].head_local
                if not _in(tree, at, 0): continue
                front, back = tree.ray_cast(at, ahead)[3], tree.ray_cast(at, -ahead)[3]
                if front is None or back is None or front + back < 1e-6: continue
                t = front / (front + back)
                if t < DEPTH or t > 1 - DEPTH: hugs.append(f'the {joint} at {n} sits {t if t < .5 else 1 - t:.0%} of the limb\'s thickness under its {"front" if t < .5 else "back"}')
        if hugs: notes.append(should(f'{_some(hugs)}. One side of the limb then stretches and the other folds into itself',
                                     'Look from the side and move the joint toward the middle of the limb (knee and elbow a little toward the side they bend from), then bind again'))
    return notes


# ------------------------------------------------------------------ weights and names
def _held(rig, meshes):
    """Weight on bones that move nothing, and a hard part that bends or follows the neck."""
    B = rig.data.bones; notes = []
    for o in _meshes(rig, meshes):
        names = {g.index: g.name for g in o.vertex_groups if g.name in B}
        idle = {}; n = len(o.data.vertices)
        if not n: continue
        word = finding.named(o.name, *HARD) and not finding.named(o.name, *SOFT); blended = neck = 0
        for v in o.data.vertices:
            own = []; lost = False
            for g in v.groups:
                name = names.get(g.group)
                if name is None or g.weight <= .01: continue
                if B[name].use_deform: own.append((g.weight, name))
                else: idle[name] = idle.get(name, 0) + 1
            total = sum(w for w, _ in own) or 1
            if sum(w / total > .1 for w, _ in own) > 1: blended += 1
            if any(w / total > .1 and finding.named(x, 'neck') for w, x in own): neck += 1
        if idle: notes.append(should(f'{o.name}: {max(idle.values())} points carry weight on control bones ({_some(sorted(idle), 4)}), which move nothing in Blender: an engine that keeps every bone moves them',
                                     'Remove those vertex groups and normalize, or, if the bone should move skin, turn on Deform in its bone properties', object=o.name))
        if word and blended > .05 * n: notes.append(should(f'{o.name}: its name says it is hard, and {blended / n:.0%} of its points are shared between two bones: it bends like rubber when they part',
                                                           f'Bind the whole part to one bone: motion.bind(mesh, rig, "head"). For upper and lower teeth, each point to one bone', object=o.name))
        elif word and finding.named(o.name, *ON_HEAD) and neck > .05 * n: notes.append(should(f'{o.name}: {neck / n:.0%} of its points follow the neck: when the head nods they stay behind',
                                                                                          'Bind the part to the head bone: motion.bind(mesh, rig, "head")', object=o.name))
    heads = [b for b in B if finding.named(b.name, 'head')]
    for b in B:
        if heads and b.use_deform and finding.named(b.name, 'jaw') and not rig.pose.bones[b.name].constraints and not any(x in heads for x in b.parent_recursive):
            notes.append(should(f'the jaw bone {b.name} does not hang from the head ({b.parent.name if b.parent else "it has no parent"} carries it): when the head turns, the jaw stays behind',
                                f'In Edit Mode set the parent of {b.name} to {heads[0].name}'))
    return notes


def _sides(p):
    """A bone named for one side that sits on the other. The left is the character's own."""
    wrong = []; tall = max((b.head_local.length for b in p.rig.data.bones), default=1)
    for b in p.rig.data.bones:
        s = joints._side(b.name)
        if s and b.use_deform and p.head(b.name).dot(p.left) * (1 if s == '.L' else -1) < -.03 * tall: wrong.append(b.name)
    return [should(f'named for one side and sitting on the other: {_some(sorted(wrong))}. Left is the character\'s own left, which is on your right when it looks at you',
                   'Swap the .L and .R (or Left and Right) of these names')] if wrong else []


def _keyed(rig):
    """Knees and elbows that the current clip bends off their hinge: what joints.check says about those two alone."""
    ad = rig.animation_data
    if not ad or not (ad.action or ad.nla_tracks) or rig.mode == 'EDIT' or rig.data.pose_position == 'REST': return []      # such a rig does not move, and joints.check refuses it
    return [x for x in joints.check(rig, quiet=True) if 'sideways' in x.seen or 'off its axis' in x.seen]


def notes(rig, meshes=None, hand=False):
    """Everything above, for rig_check.check. The shape of a person (bend, depth, hinge, sides) is asked only of a rig that joints.person reads as one."""
    p = joints.person(rig); out = _roll(rig) + _held(rig, meshes) + _inside(rig, meshes, p)
    if p: out += _hinges(p, hand) + _rest_bend(p) + _sides(p) + _keyed(rig)
    return finding.about(out, rig.name, 'rig_check.check')
