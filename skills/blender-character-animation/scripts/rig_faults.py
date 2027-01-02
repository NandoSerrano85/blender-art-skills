"""The faults a first rig has: bone roll, no bend at knee or elbow, a joint outside its part, weights where they cannot be, and a side
named wrong. rig_check.check runs all of it, so nothing here has to be called by name:

    notes = rig_check.check(rig)                        # or rig_check.check(rig, meshes)

A line with a wrong cure costs more than a missing one: where this is not sure it writes a note with the reason, and where it did not look it
says so. Nothing here is a must fix of its own. Every shape is read with the rig at rest, and no frame is stepped unless constraints,
drivers or strips move the rig.
"""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'rig_faults.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Quaternion, Euler, Matrix
from mathutils.bvhtree import BVHTree
import finding, joints, motion, rig_check
from finding import note, should
from rig_check import STRAIGHT

ROLL = 30           # degrees that two bones of one chain may be rolled against each other (house)
OPPOSITE = 150      # from here a roll turns the bend round and does not twist it (house)
AXIS = 30           # degrees the hinge of a knee may stand off both side axes of the shin (house; the kit's stay under 9)
ARM_AXIS = 35       # the same for an elbow, said only with hand=True: the kit's own elbows stand 38 off, as Blender rolls an arm drawn half down
WRONG = 2           # degrees of bend the wrong way (house)
SIDEWAYS = 5        # degrees of bend, in a direction no hinge of a person folds, that IK would follow (house)
DEPTH = .12         # a joint nearer to the front or the back of its limb than this share of the thickness (house)
IN = .6             # share of a bone's length that has to lie in the skin (house)
NEAR = .006         # of the figure's size: on the skin counts as in it (house)
SHEET = .25         # of a bone's length: how far it may lie from the flat sheet it moves (house)
ASIDE = .03         # of the figure's height: a bone named for one side may sit this far over the middle (house)
SMALL = .35         # of the figure's height: a part larger than this is not taken for hard by its name (house)
PART = .15            # a bone has a part of its own in the meshes when it holds half or more of at least this share of the points it moves
LIMBS = 9           # deforming bones from which a sided rig may be a person's under other names, and is told what was not looked at (house)
HARD = ('teeth', 'tooth', 'eye', 'eyeball', 'headband', 'helmet', 'glasses', 'crown', 'earring', 'horn', 'ornament')     # what a name says is hard
SOFT = ('lid', 'lash', 'brow', 'socket', 'shadow', 'patch', 'bag', 'hair', 'strap')                                     # ... unless it also says this
FACE = ('brow', 'lid', 'lip', 'nose', 'nostril', 'cheek', 'chin', 'jaw', 'forehead', 'temple', 'eye')      # a face's little bones are rolled every way, Rigify's too
ON_HEAD = ('teeth', 'tooth', 'eye', 'eyeball', 'headband', 'helmet', 'glasses', 'crown', 'earring')
LIMB = {'arm': ('clavicle', 'arm', 'low', 'hand'), 'leg': ('leg', 'shin', 'foot', 'toe')}
RAYS = [Vector(d).normalized() for d in [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)] + [(x, y, z) for x in (1, -1) for y in (1, -1) for z in (1, -1)]]


def _some(rows, n=6): return ', '.join(rows[:n]) + (f' and {len(rows) - n} more' if len(rows) > n else '')


def _tall(rig):
    ends = [v for b in rig.data.bones for v in (b.head_local, b.tail_local)]
    return max((max(v[i] for v in ends) - min(v[i] for v in ends) for i in range(3)), default=1.0)


# ------------------------------------------------------------------ roll
def _chains(rig):
    """(upper, lower) for each deforming bone that carries on where its deforming parent ends, in nearly the same direction. Parents come first."""
    for b in rig.data.bones:
        p = b.parent
        if not p or not b.use_deform or not p.use_deform or min(b.length, p.length) < 1e-6: continue
        if any(w in (b.name + ' ' + p.name).lower() for w in ('twist', 'thumb', 'palm')) or finding.named(p.name, 'hand', 'foot', 'head', 'clavicle', 'collar', 'shoulder', 'pelvis', 'hips', *FACE): continue      # these are turned on purpose, or start something new
        a, d = (p.tail_local - p.head_local).normalized(), (b.tail_local - b.head_local).normalized()
        if a.angle(d, 0) < math.radians(40) and (b.head_local - p.tail_local).length < .25 * p.length: yield p, b, a, d


def _rolls(rig):
    """[(bone, the sound bone above it, degrees)]. What carries on from a rolled bone is held against the last sound one, so that one rolled bone is one line."""
    off = []; carried = {}                                  # bone: (the side axis that should go on, along which direction, from which bone)
    for p, b, a, d in _chains(rig):
        x, along, sound = carried.get(p.name) or (p.matrix_local.to_3x3().col[0], a, p.name)
        x = along.rotation_difference(d) @ x; angle = math.degrees(x.angle(b.matrix_local.to_3x3().col[0], 0))
        if angle > ROLL: off.append((b.name, sound, angle)); carried[b.name] = (x, d, sound)
    return off


def rolled(rig):
    """The names of the bones whose roll is reported, so that no other line names them again."""
    return {b for b, _, _ in _rolls(rig)}


def _roll(rig, p):
    own = set(p.bone.values()) if p else set(); out = []
    for limb in (True, False):
        rows = [(b, s, a) for b, s, a in _rolls(rig) if (b in own) == limb]
        if not rows: continue
        turned = [f'{b} is turned {a:.0f} degrees about its own length against {s}' for b, s, a in rows if a <= OPPOSITE]
        back = [f'{b} bends the opposite way to {s} ({a:.0f} degrees)' for b, s, a in rows if a > OPPOSITE]
        seen = f'bone roll: {_some(turned + back)}. Turned by hand about the same axis, ' + 'they twist apart or bend against each other'
        cure = 'In Edit Mode select the bones named first, then the one they are held against, last, and use Armature, Bone Roll, Recalculate Roll, Active Bone'
        out.append(should(seen, cure) if limb else note(seen, cure + '. Some rigs are rolled so on purpose (Rigify\'s animals are): leave it if the rig was made to move like that'))
    return out


def _hinges(p, hand, skip):
    """The hinge of a knee or an elbow, and the side axes of the bone below it."""
    notes = []
    for joint, limb in (('knee', 'leg'), ('elbow', 'arm')):
        if limb in skip or joint == 'elbow' and not hand: continue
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
def _rest_bend(p, skip):
    """A knee or an elbow drawn straight, bent backward, or bent out to the side."""
    notes = []; ik = _under_ik(p.rig); backward = []; seen = 0
    for joint, limb in (('knee', 'leg'), ('elbow', 'arm')):
        if limb in skip: continue
        for s in ('.L', '.R'):
            upper, lower = p.rest(joints.BASE[joint][0] + s), p.rest(joints.BASE[joint][1] + s); name = p.bone[joints.BASE[joint][1] + s]
            bend = math.degrees(upper.angle(lower, 0)); ways = [p.fold(joint, s)] if joint == 'elbow' else p.folds(joint, s)
            aside = lower - upper * lower.dot(upper); where = f'the {joint} at {name}'; seen += 1
            if bend < STRAIGHT:
                if name not in ik: notes.append(note(f'{where} is straight at rest ({bend:.1f} degrees): IK cannot tell which way to fold it, and some engines guess too',
                                                     'Right for a rig that only gets rotations. Else move the joint a little ' + ('forward' if joint == 'knee' else 'back') + ' in Edit Mode, then bind again'))
                continue
            if aside.length < 1e-6: continue
            turn = min(math.degrees(aside.angle(joints._flat(w, upper), 0)) for w in ways)
            back = bend * -math.cos(math.radians(turn))                    # the part of the bend that goes the wrong way
            if turn > 120 and back > WRONG:
                backward.append(should(f'{where} is bent the wrong way at rest, by {back:.0f} degrees: ' + ('the knee points backward, as a bird\'s leg looks' if joint == 'knee' else 'the elbow points forward') + ', and IK folds it that way',
                                       'Move the joint ' + ('forward' if joint == 'knee' else 'back') + ' in Edit Mode until the limb is bent a few degrees the other way, then bind again'))
            elif 60 < turn <= 120 and bend > SIDEWAYS:
                notes.append(should(f'{where} is bent {bend:.0f} degrees sideways at rest: IK folds it out to the side',
                                    'Move the joint in Edit Mode so that the slight bend points ' + ('forward' if joint == 'knee' else 'back'), ))
    if seen >= 3 and len(backward) == seen and not any(p.toward(s) for s in ('.L', '.R')):      # without feet only the names say which way it faces
        return notes + [note('every knee and elbow reads bent the wrong way, and the rig has no feet to say which way it faces: the left and right names may be swapped, or the joints are',
                             'Look whether the bones named .L are on the character\'s own left. Add foot bones and the check can tell')]
    return notes + backward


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


def _in(tree, q, near):
    """Is the point in the skin? Not by counting crossings, which open, overlapping and inside-out meshes upset: it is in when nearly every ray from it meets skin, or when it lies on it."""
    hit = tree.find_nearest(q)
    if hit[0] is not None and hit[3] <= near: return True
    return sum(tree.ray_cast(q, d)[0] is not None for d in RAYS) >= 11


def _solid(tree, points, normals, eps):
    """Does the mesh have an inside? A body, also one open at the neck, has; a cape and a wing do not."""
    return sum(_in(tree, p - n * eps, 0) or _in(tree, p + n * eps, 0) for p, n in zip(points, normals)) * 2 >= len(points)


def _skin(rig, meshes):
    """(a tree of every face, size, parts, held, soft) of the meshes in the room as they stand when the rig is at rest. The weights are read from
    the meshes as their modifiers leave them, so that the side a Mirror makes is asked too. parts: {index: (tree, solid)}; held: {bone: (from, to,
    {index})}, the stretch of it, as shares of its length, that has points following it half or more (past it a bone is a pointer: the head bone
    of a body that ends at the neck); soft: bones whose skin is shared with another bone."""
    was = rig.data.pose_position; verts, faces, got, held, soft, moved, whole, worn = [], [], [], {}, {}, {}, {}, []; B = rig.data.bones
    try:
        rig.data.pose_position = 'REST'; dg = bpy.context.evaluated_depsgraph_get(); dg.update(); inv = rig.matrix_world.inverted()
        for k, o in enumerate(meshes):
            ev = o.evaluated_get(dg); me = ev.to_mesh(); M = ev.matrix_world; own = [M @ v.co for v in me.vertices]; F = [[i for i in f.vertices] for f in me.polygons]
            at = len(verts); verts += own; faces += [[at + i for i in f] for f in F]
            names = {g.index: g.name for g in o.vertex_groups if g.name in B}
            for v, co in zip(me.vertices, own):
                for g in v.groups:
                    n = names.get(g.group)
                    if n is None: continue
                    if g.weight >= .1: moved[n] = moved.get(n, 0) + 1
                    if g.weight >= .5:
                        whole[n] = whole.get(n, 0) + 1
                        a = B[n].head_local; d = B[n].tail_local - a; t = (inv @ co - a).dot(d) / max(d.length_squared, 1e-12); lo, hi, w = held.get(n, (t, t, set())); held[n] = (min(lo, t), max(hi, t), w | {k})
                    if .1 < g.weight < .9: soft[n] = soft.get(n, 0) + 1
            if o.parent == rig and o.parent_type == 'BONE' and o.parent_bone in B:
                a = B[o.parent_bone].head_local; d = B[o.parent_bone].tail_local - a; ts = [(inv @ co - a).dot(d) / max(d.length_squared, 1e-12) for co in own]
                if ts: worn.append((o.parent_bone, min(ts), max(ts), k))
            step = max(1, len(own) // 40); R = M.to_3x3().inverted_safe().transposed()
            got.append((own, F, [own[i] for i in range(0, len(own), step)], [(R @ me.vertices[i].normal).normalized() for i in range(0, len(own), step)]))
            ev.to_mesh_clear()
    finally:
        rig.data.pose_position = was; bpy.context.view_layer.update()
    if not faces: return None, 0, {}, {}, set()
    size = max(max(max(v[i] for v in verts) - min(v[i] for v in verts) for i in range(3)), 1e-6)
    parts = {}
    for k, (own, F, points, normals) in enumerate(got):
        if F: tree = BVHTree.FromPolygons(own, F); parts[k] = (tree, _solid(tree, points, normals, .002 * size))
    held = {n: h for n, h in held.items() if whole.get(n, 0) >= PART * moved.get(n, 0)}   # a few stray points are not the bone's part
    for n in {w[0] for w in worn} - set(held):              # a bone with only a part parented to it: a hat on a head bone that skin holds says nothing new
        mine = [w for w in worn if w[0] == n]; held[n] = (min(w[1] for w in mine), max(w[2] for w in mine), {w[3] for w in mine})
    return BVHTree.FromPolygons(verts, faces), size, parts, held, {n for n, c in soft.items() if c >= 3}


def _inside(rig, meshes, p, skip):
    """Bones that lie outside the skin they move, and joints outside their limb or hugging its front or back."""
    tree, size, parts, held, soft = _skin(rig, _meshes(rig, meshes))
    if tree is None: return []
    M = rig.matrix_world; near = NEAR * size; notes = []; out = []; far = []
    body = set(p.bone.values()) if p else set()
    for b in rig.data.bones:
        if not b.use_deform or b.name not in held or b.name not in body | soft: continue      # a hard part may turn about a point outside itself
        lo, hi, who = held[b.name]; lo = min(max(lo, 0.0), .75); hi = max(min(hi, 1.0), lo + .05)
        a, c = (M @ b.head_local).lerp(M @ b.tail_local, lo), (M @ b.head_local).lerp(M @ b.tail_local, hi)
        points = [a.lerp(c, (i + .5) / 10) for i in range(10)]; sheets = [parts[k][0] for k in who if k in parts]
        if any(parts[k][1] for k in who if k in parts):
            share = sum(_in(tree, q, near) for q in points) / 10
            if share < IN: out.append((share, b.name))
        elif sheets:
            reach = max(near, SHEET * (M.to_3x3() @ (b.tail_local - b.head_local)).length)
            share = sum(min(t.find_nearest(q)[3] for t in sheets) <= reach for q in points) / 10
            if share < IN: far.append(b.name)
    if out:
        rows = [f'{n} ({1 - s:.0%} outside)' for s, n in sorted(out)]
        notes.append(should(f'bones outside the skin they move: {_some(rows)}. The part swings round a point beside it, so it slides and tears when it bends',
                            'Move the bone into the middle of its part in Edit Mode (look from the front and from the side), then bind again'))
    if far: notes.append(note(f'bones far from the flat sheet they move: {_some(sorted(far))}. The sheet swings about a point away from itself',
                              'Right for some wings and flags. Else move the bones onto the sheet in Edit Mode, then bind again'))
    if p:
        ahead = (p.room().to_3x3() @ p.ahead).normalized()
        hugs, gone, loose = [], [], []
        for joint, part, above, limb in (('elbow', 'low', 'arm', 'arm'), ('wrist', 'hand', 'low', 'arm'), ('knee', 'shin', 'leg', 'leg'), ('ankle', 'foot', 'shin', 'leg')):
            for s in ('.L', '.R'):
                n, u = p.bone.get(part + s), p.bone.get(above + s)
                if limb in skip or not n or n not in held and u not in held: continue
                at = M @ rig.data.bones[n].head_local
                if not _in(tree, at, 0):                   # rays alone: a joint a hair outside the skin is outside it
                    to = tree.find_nearest(at)[0] - at; f = to.dot(ahead)
                    side = 'beside it' if abs(f) < .5 * to.length else 'in front of it' if f < 0 else 'behind it'
                    (gone if {n, u} & soft else loose).append(f'the {joint} at {n} lies outside the {limb}, {side}')
                    continue
                front, back = tree.ray_cast(at, ahead)[3], tree.ray_cast(at, -ahead)[3]
                if front is None or back is None or front + back < 1e-6: continue
                t = front / (front + back)
                if t < DEPTH or t > 1 - DEPTH: hugs.append(f'the {joint} at {n} sits {t if t < .5 else 1 - t:.0%} of the limb\'s thickness under its {"front" if t < .5 else "back"}')
        cure = 'Look from the front and from the side and move the joint to the middle of the limb (knee and elbow a little toward the side they bend from), then bind again'
        if gone: notes.append(should(f'{_some(gone)}. The limb turns about a point in the air', cure))
        if loose: notes.append(note(f'{_some(loose)}. Each part here follows one bone, so a gap at the joint may be meant', 'Right for a robot or a puppet with a gap there. Else: ' + cure))
        if hugs: notes.append(should(f'{_some(hugs)}. One side of the limb then stretches and the other folds into itself', cure))
    return notes


# ------------------------------------------------------------------ weights and names
def _held(rig, meshes):
    """Weight on bones that move nothing, and a hard part that bends or follows the neck."""
    B = rig.data.bones; notes = []; tall = _tall(rig) * rig.matrix_world.median_scale
    for o in _meshes(rig, meshes):
        names = {g.index: g.name for g in o.vertex_groups if g.name in B}
        idle = set(); points = 0; n = len(o.data.vertices)
        if not n: continue
        word = finding.named(o.name, *HARD) and not finding.named(o.name, *SOFT) and max(o.dimensions) < SMALL * tall; blended = neck = 0
        for v in o.data.vertices:
            own = []; lost = False
            for g in v.groups:
                name = names.get(g.group)
                if name is None or g.weight <= .01: continue
                if B[name].use_deform: own.append((g.weight, name))
                else: idle.add(name); lost = True
            points += lost; total = sum(w for w, _ in own) or 1
            if sum(w / total > .1 for w, _ in own) > 1: blended += 1
            if any(w / total > .1 and finding.named(x, 'neck') for w, x in own): neck += 1
        if idle: notes.append(should(f'{o.name}: {points} points carry weight on control bones ({_some(sorted(idle), 4)}), which move nothing in Blender: an engine that keeps every bone moves them',
                                     'Remove those vertex groups, or, if the bone should move skin, turn on Deform in its bone properties. Then normalize all weights', object=o.name))
        if word and blended > .05 * n: notes.append(should(f'{o.name}: {blended / n:.0%} of its points are shared between two bones, and its name says it is hard: a hard thing bends like rubber when the bones part',
                                                           'The name is the only reason to think so. If it is hard, bind the whole part to one bone: motion.bind(mesh, rig, "head"). For upper and lower teeth, each point to one bone', object=o.name))
        elif word and finding.named(o.name, *ON_HEAD) and neck > .05 * n: notes.append(should(f'{o.name}: {neck / n:.0%} of its points follow the neck: when the head nods they stay behind',
                                                                                          'Bind the part to the head bone: motion.bind(mesh, rig, "head")', object=o.name))
    heads = [b for b in B if finding.named(b.name, 'head')]
    for b in B:
        if heads and b.use_deform and finding.named(b.name, 'jaw') and not rig.pose.bones[b.name].constraints and not any(x in heads for x in b.parent_recursive):
            notes.append(should(f'the jaw bone {b.name} does not hang from the head ({b.parent.name if b.parent else "it has no parent"} carries it): when the head turns, the jaw stays behind',
                                f'In Edit Mode set the parent of {b.name} to {heads[0].name}'))
    return notes


def names(rig):
    """(findings, the bones named for one side that sit on the other). The middle is halfway between the thighs, wherever the rig stands; the left is the character's own."""
    p = joints.person(rig)
    if not p: return [], set()
    middle = (p.head(p.bone['leg.L']) + p.head(p.bone['leg.R'])) / 2; z = [p.head(b.name).z for b in rig.data.bones]; tall = max(z) - min(z) or 1
    wrong = {b.name for b in rig.data.bones if b.use_deform and (s := joints._side(b.name)) and (p.head(b.name) - middle).dot(p.left) * (1 if s == '.L' else -1) < -ASIDE * tall}
    found = [should(f'named for one side and sitting on the other: {_some(sorted(wrong))}. Left is the character\'s own left, which is on your right when it looks at you. Nothing else is said about these limbs until the names are right',
                    'Swap the .L and .R (or Left and Right) of these names')] if wrong else []
    return finding.about(found, rig.name, 'rig_check.check'), wrong


def _limbs(p, wrong):
    """Which limbs, 'arm' or 'leg', hold a bone of `wrong`."""
    out = set()
    for limb, parts in LIMB.items():
        top = {p.bone[k + s] for k in parts for s in ('.L', '.R') if k + s in p.bone}
        for n in wrong:
            b = p.rig.data.bones[n]
            if n in top or any(x.name in top for x in b.parent_recursive): out.add(limb)
    return out


# ------------------------------------------------------------------ the clip
def _keyed(rig, p, skip):
    """Knees and elbows that the current clip bends off their hinge, in the words of joints.check. The curves are read, so that no frame is
    stepped; only where constraints, drivers or strips move the rig is joints.check itself asked, which puts the pose back."""
    ad = rig.animation_data
    if not ad or not (ad.action or ad.nla_tracks) or rig.data.pose_position == 'REST': return []
    wanted = [(joint, s) for joint, limb in (('knee', 'leg'), ('elbow', 'arm')) for s in ('.L', '.R') if limb not in skip]
    paths = {j: p.path(*j) for j in wanted}; moved = {n for path in paths.values() for n in path or ()}
    if not ad.action or ad.action_slot is None or ad.drivers or _under_ik(rig) & moved or any(len(rig.pose.bones[n].constraints) for n in moved):
        return [x for x in joints.check(rig, quiet=True) if ('sideways' in x.seen or 'off its axis' in x.seen) and any(j in x.seen for j, _ in wanted)]
    curves = {(c.data_path, c.array_index): c for c in motion.of(rig)}
    if not curves: return []
    first, last = (int(round(x)) for x in ad.action.frame_range); known = joints._known(ad.action, ad.action_slot)

    def turn(name, f):
        pb = rig.pose.bones[name]; path = f'pose.bones["{name}"].'
        def at(channel, now): return [curves[path + channel, i].evaluate(f) if (path + channel, i) in curves else now[i] for i in range(len(now))]
        if pb.rotation_mode == 'QUATERNION': q = Quaternion(at('rotation_quaternion', list(pb.rotation_quaternion))).normalized()
        elif pb.rotation_mode == 'AXIS_ANGLE': a = at('rotation_axis_angle', list(pb.rotation_axis_angle)); q = Quaternion(a[1:], a[0])
        else: q = Euler(at('rotation_euler', list(pb.rotation_euler)), pb.rotation_mode).to_quaternion()
        M = (p.frame @ pb.bone.matrix_local.to_3x3()).to_quaternion(); return M @ q @ M.inverted()

    rows = {}
    for (joint, s), path in paths.items():
        if not path: continue
        for f in range(first, last + 1):
            R = Quaternion()
            for name in reversed(path): R = R @ turn(name, f)
            for move, a in joints._measure(p, joint, s, R.to_matrix()).items():
                if move in ('sideways', 'across') and not any(k == f'{joint}{s} {move}' and a <= most + 3 and inside(f) for k, inside, most in known): rows.setdefault((joint, s, move), {})[f] = a
    return joints._worst(p, rows)


def notes(rig, meshes=None, hand=False, swapped=()):
    """Everything above but the names (rig_check.check asks for those first). The shape of a person (bend, depth, hinge, clip) is asked only of a
    rig that joints.person reads as one, and of no limb that holds a bone of `swapped`; where nothing is asked, a note says so."""
    p, why = joints._who(rig); skip = _limbs(p, swapped) if p else set()
    out = _roll(rig, p) + _held(rig, meshes) + _inside(rig, meshes, p, skip)
    if p: out += _hinges(p, hand, skip) + _rest_bend(p, skip) + _keyed(rig, p, skip)
    elif sum(b.use_deform for b in rig.data.bones) >= LIMBS and any(rig_check._side(b.name) for b in rig.data.bones):
        out.append(note(f'not looked at: the bend at knee and elbow, the depth of the joints, left and right, and the clip. {rig.name} {why.split(":")[0]}', 'Right for an animal or a prop'))
    return finding.about(out, rig.name, 'rig_check.check')
