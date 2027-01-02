"""Find the rigging and skinning faults that break a character when it moves, before anyone animates it.

    blender -b character.blend -P rig_check.py         (or)        import rig_check; rig_check.check(rig)

    notes = rig_check.check(rig)                        # skeleton, skin weights, modifier order; game=True adds what engines require
    worst = rig_check.stress(rig, body)                 # bend every joint and measure how much the skin collapses or tears
    notes = rig_check.motion_notes(rig)                 # keys that spin the long way, bones keyed but never moving, clips without a name
    drift = rig_check.slide(rig, ['foot.L', 'foot.R'], 1, 24)        # how far a planted foot skates over the ground
    info  = rig_check.gltf_report('hero.glb')           # what an exported file really contains: joints, skins, clips, weights
    info  = rig_check.fbx_report('hero.fbx')            # the same for FBX: bones, takes, pictures inside the file, units, face sizes

Each note names the fault and the cure. What each looks like when the character moves is in references/pitfalls.md.
"""
import contextlib, importlib, json as _json, math, re, struct, os, sys
import bpy
import bmesh
if bpy.app.version < (5, 0): raise RuntimeError(f'rig_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Quaternion, Matrix, Euler
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding
from finding import must, note, should

SIDES = (('.L', '.R'), ('.l', '.r'), ('_L', '_R'), ('_l', '_r'), ('.Left', '.Right'), ('_left', '_right'), ('Left', 'Right'))


def other_side(name):
    """'hand.L' -> 'hand.R'. None when the name carries no side."""
    for a, b in SIDES:
        for x, y in ((a, b), (b, a)):
            if name.endswith(x): return name[:-len(x)] + y
            if x[0] in '._' and x + '.' in name: return name.replace(x + '.', y + '.', 1)       # arm.L.001
    return None


IK_STRAIGHT = .3     # degrees of bend under which IK cannot tell which way to fold
STRAIGHT = 1        # degrees under which a joint has no bend at rest (house; the kit's have 3 to 12), for knees and elbows in rig_faults
_SWAP = {'Left': 'Right', 'left': 'right', 'LEFT': 'RIGHT', 'L': 'R', 'l': 'r'}; _SWAP.update({b: a for a, b in list(_SWAP.items())})
_SIDE = (r'^(Left|Right|LEFT|RIGHT)(?=[A-Z0-9_. -])', r'^(left|right)(?=[A-Z0-9_. -])', r'(?<=[._ -])([LRlr])(?=(?:\.\d+)?$)', r'(Left|Right|LEFT|RIGHT)(?=(?:\.\d+)?$)',
         r'(?<=[._ -])(left|right)(?=(?:\.\d+)?$)', r'(?<=[._])([LRlr])(?=\.)', r'^([LRlr])(?=[_. -])', r'(?<=[ _])([LR])(?=[ _])')      # the end before a lone first letter: r_hoof.L is a rear hoof. Last, J_Bip_L_UpperArm


def _side_at(name):
    """(match, before, own) for the side in a name, wherever Blender, Mixamo, VRM or 3ds Max write it; None when it names none."""
    before, own = re.match(r'^((?:[^:]*:)?(?:(?:DEF|ORG|MCH)-)?)(.*)$', name).groups()
    for pattern in _SIDE:
        m = re.search(pattern, own)
        if m: return m, before, own
    return None


def _side(name):
    """'.L', '.R' or ''."""
    at = _side_at(name); return '' if not at else '.L' if at[0].group(1)[0] in 'Ll' else '.R'


def _mirror_of(name):
    """The name of the other side's bone, or None."""
    at = _side_at(name)
    if not at: return None
    m, before, own = at; return before + own[:m.start(1)] + _SWAP[m.group(1)] + own[m.end(1):]


def _middle(rig):
    """The X of the figure's middle, in the armature's axes: halfway between the bones of a pair, since a rig need not stand on its origin. 0 without pairs."""
    B = rig.data.bones; xs = sorted((b.head_local.x + B[o].head_local.x) / 2 for b in B if (o := _mirror_of(b.name)) and o in B and _side(b.name) == '.L')
    return xs[len(xs) // 2] if xs else 0.0


def _automatic(name):
    """Is this a name Blender gives a clip by itself: foxAction, foxAction.001, fox.001Action?"""
    return re.sub(r'\.\d+$', '', name).endswith('Action')


def skins(rig):
    """The meshes that this armature deforms."""
    return [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]


def weights(mesh, rig):
    """(sum of deform weights, number of deform influences) for every point, and the names of the deform groups."""
    import numpy as np
    deform = {b.name for b in rig.data.bones if b.use_deform}
    idx = {g.index for g in mesh.vertex_groups if g.name in deform}
    n = len(mesh.data.vertices); total = np.zeros(n); count = np.zeros(n, int)
    for v in mesh.data.vertices:
        for g in v.groups:
            if g.group in idx and g.weight > 1e-5: total[v.index] += g.weight; count[v.index] += 1
    return total, count, deform


def check(rig=None, meshes=None, quiet=False, game=False, hand=False, json=None):
    """game=True: also what game engines and glTF require (one root, at most four bones a point, nothing scaled).
    hand=True: also what a person animating by hand needs (matching bone rolls on both sides).
    json: a path to write the findings to, with the stamp (finding.py)."""
    rig = rig or next((o for o in bpy.context.scene.objects if o.type == 'ARMATURE'), None)
    if rig is None: return finding.done([must('no armature in the scene', 'Open the file with the rig, or build one with motion.rig')], '', 'rig_check.check', quiet)
    notes = []; B = rig.data.bones; size = max(max(rig.dimensions), 1e-6)
    s = rig.matrix_world.to_scale()
    if max(abs(x - 1) for x in s) > 1e-3: notes.append(must(f'the armature is scaled {s.x:.3g}, {s.y:.3g}, {s.z:.3g}', 'apply the scale before binding, or constraints, physics and exports misbehave'))
    short = [b.name for b in B if b.length < 1e-4 * size]
    if short: notes.append(must(f'bones with no length: {", ".join(short[:6])}. Blender deletes them on leaving edit mode, and they have no direction', 'Move the tail of each away from its head'))
    names = set(B.keys()); lone = sorted(n for n in names if B[n].use_deform and _mirror_of(n) and _mirror_of(n) not in names)
    if lone: notes.append(should(f'side bones without a partner: {", ".join(lone[:8])}. Mirroring of poses and weights needs both .L and .R'))
    unnamed = []; mid = _middle(rig)
    for b in B:                                             # a mirrored pair that is not named as one
        if _mirror_of(b.name) or abs(b.head_local.x - mid) < 0.02 * size: continue
        m = Vector((2 * mid - b.head_local.x, b.head_local.y, b.head_local.z)); t = Vector((2 * mid - b.tail_local.x, b.tail_local.y, b.tail_local.z))
        if any(c is not b and (c.head_local - m).length < 0.01 * size and (c.tail_local - t).length < 0.01 * size for c in B): unnamed.append(b.name)
    if unnamed: notes.append(should(f'mirrored bones not named as a pair: {", ".join(sorted(unnamed)[:8])}', 'End the names in .L and .R (the character\'s own left is +X)'))
    def above(b):                                           # the nearest deforming bone up the chain: what an export of deform bones keeps as parent
        b = b.parent
        while b and not b.use_deform: b = b.parent
        return b
    roots = [b.name for b in B if b.use_deform and above(b) is None]
    if game and len(roots) > 1: notes.append(must(f'{len(roots)} deforming bones have no deforming parent ({", ".join(roots[:6])})', 'give the skeleton one root, which engines expect and which moves the whole character'))
    try: faults = importlib.import_module('rig_faults')
    except ModuleNotFoundError as e:                        # blender-export carries this file without rig_faults.py; anything else that fails to import is a broken install
        if e.name != 'rig_faults': raise
        faults = None
    editing = rig.mode == 'EDIT'
    rolled = faults.rolled(rig) if faults and not editing else set()
    if hand:
        twisted = []
        for b in B:
            o = _mirror_of(b.name)
            if o in names and b.head_local.x > mid and not {b.name, o} & rolled:      # a roll already named is not named again
                x = b.matrix_local.to_3x3().col[2]; y = B[o].matrix_local.to_3x3().col[2]
                if Vector((-x.x, x.y, x.z)).angle(y, 0) > math.radians(8): twisted.append(b.name)
        if twisted: notes.append(should(f'bone roll differs between the sides: {", ".join(twisted[:8])}', 'Recalculate the roll and symmetrize, or the same rotation bends the two sides differently'))
    for pb in rig.pose.bones:
        for c in pb.constraints:
            if c.type != 'IK': continue
            if c.chain_count == 0: notes.append(should(f'{pb.name}: IK with chain length 0 reaches to the root, so the whole body follows the hand', 'Set it to the number of bones in the limb'))
            chain = [pb] + [p for p in pb.parent_recursive][:max(c.chain_count - 1, 0)]
            way = lambda p: p.bone.tail_local - p.bone.head_local       # both in the armature's own space: Bone.vector is not
            if len(chain) >= 2 and way(chain[0]).angle(way(chain[1]), 0) < math.radians(IK_STRAIGHT):
                notes.append(should(f'{pb.name}: the limb is perfectly straight, so IK cannot tell which way it bends', 'Move the joint a little toward the bend in the rest pose'))
            elif hand and c.chain_count >= 2 and c.pole_target is None and c.target is not None: notes.append(note(f'{pb.name}: IK without a pole target, so the knee or elbow turns as it likes'))
    swapped = set()
    if faults and not editing:                              # names first: a bone named for the wrong side explains what follows
        named, swapped = faults.names(rig); notes += named
    for me in (meshes if meshes is not None else skins(rig)) or []:
        notes += skin_notes(me, rig, game, skip=swapped)
    if meshes is None and not skins(rig): notes.append(must('no mesh is bound to this armature with an Armature modifier', 'Bind one with motion.bind or motion.bind_auto'))
    if editing: notes.append(note(f'{rig.name} is in Edit Mode: its bones are read as they were before you entered it, and their shape was not checked', 'Leave Edit Mode (Tab) and run the check again'))
    elif not faults: notes.append(note('the shape of the rig (roll, bend at rest, bones in the skin, sides) was not checked here', 'rig_check.check of the blender-character-animation skill does that'))
    else: notes += faults.notes(rig, meshes, hand, swapped)
    sound = f'{rig.name}: rig and skin are sound ({len(B)} bones, {len(skins(rig))} meshes)'
    if not (skins(rig) if meshes is None else meshes): sound = f'{rig.name}: the rig is sound ({len(B)} bones). No mesh, so no skin was looked at'
    finding.done(notes, rig.name, 'rig_check.check', quiet, sound)
    if not quiet and faults and not editing and not faults.joints.person(rig):   # apart from the findings: one of those must not hide this
        print(f'{rig.name}: not looked at: bend at knee and elbow, depth of joints, sides and clip. They are asked of a rig that reads as a person\'s')
    if json: finding.write(json, notes)
    return notes


def skin_notes(mesh, rig, game=False, skip=()):
    notes = []; name = mesh.name
    mods = [m for m in mesh.modifiers if m.type == 'ARMATURE']
    if not mods: return [must(f'{name}: no Armature modifier, so it does not deform', 'Bind it with motion.bind or motion.bind_auto', object=name, check='rig_check.skin_notes')]
    if len(mods) > 1: notes.append(must(f'{name}: {len(mods)} Armature modifiers, so it moves twice as far as the bones', 'Keep one'))
    if mesh.parent == rig and mesh.parent_type == 'BONE': notes.append(must(f'{name}: parented to a bone and deformed by the same armature: it moves twice', 'Parent it to the armature object'))
    kinds = [m.type for m in mesh.modifiers]; a = kinds.index('ARMATURE')
    if 'MIRROR' in kinds[a:]: notes.append(must(f'{name}: the Armature modifier comes before Mirror, so the mirrored half copies the pose of the first half', 'Put Mirror above Armature'))
    if 'MIRROR' in kinds[:a]:
        have = {g.name for g in mesh.vertex_groups}; alone = sorted(n for n in have if n in rig.data.bones and other_side(n) and other_side(n) in rig.data.bones and other_side(n) not in have)
        if alone: notes.append(must(f'{name}: mirrored, but there is no vertex group for the other side of {", ".join(alone[:5])}: the mirrored half follows the same bone as the first', 'Add the partner groups (they may be empty), which Mirror then fills'))
    stray = sorted(g.name for g in mesh.vertex_groups if g.name not in rig.data.bones and g.name.rsplit('.', 1)[-1].isdigit() and g.name.rsplit('.', 1)[0] in rig.data.bones)
    if stray: notes.append(should(f'{name}: weights sit in {", ".join(stray[:5])}, which no bone reads (the mesh was bound twice)', 'Remove those groups and bind once'))
    late = [k for k in kinds[:a] if k in {'SUBSURF', 'MULTIRES', 'BEVEL', 'SOLIDIFY'}]
    if late: notes.append(should(f'{name}: the Armature modifier comes after {", ".join(late).lower()}', 'Put it first: bones should move the light mesh, and smoothing follows'))
    s = mesh.matrix_world.to_scale()
    if max(abs(x - 1) for x in s) > 1e-3: notes.append(must(f'{name}: scaled {s.x:.3g}, {s.y:.3g}, {s.z:.3g} and not applied', 'Apply it before binding: automatic weights fail and exports come out the wrong size'))
    total, count, deform = weights(mesh, rig); n = len(total)
    if not n: return finding.about(notes, name, 'rig_check.skin_notes')
    none = int((total < 1e-4).sum())
    if none: notes.append(must(f'{name}: {none} of {n} points have no weight on any deforming bone. They stay behind when the character moves', 'Weight them or the whole mesh to a bone'))
    off = int(((total >= 1e-4) & (abs(total - 1) > 0.02)).sum())
    if off: notes.append(should(f'{name}: {off} points whose weights do not add up to 1', 'Normalize all, or game engines move them differently from Blender'))
    if game:
        many = int((count > 4).sum())
        if many: notes.append(should(f'{name}: {many} points follow more than four bones. Most engines keep four', 'Limit total to 4 and normalize'))
    names = {g.index: g.name for g in mesh.vertex_groups if g.name in deform}; half = max(mesh.dimensions.x, 1e-6) / 2; wrong = 0
    M = rig.matrix_world.inverted() @ mesh.matrix_world       # sides are the rig's sides, wherever the mesh's own origin and axes are
    mid = _middle(rig)
    for v in mesh.data.vertices:                            # weight that has leaked to the other side of the body
        x = (M @ v.co).x - mid
        if abs(x) < 0.12 * half: continue
        side = '.L' if x > 0 else '.R'; far = sum(g.weight for g in v.groups if g.group in names and names[g.group] not in skip and other_side(names[g.group]) and not _is(names[g.group], side))
        if far > 0.35: wrong += 1
    if wrong: notes.append(must(f'{name}: {wrong} points are weighted to bones of the opposite side. Weights have leaked across the middle (thighs, fingers)', 'Repaint, or bind with the legs apart'))
    return finding.about(notes, name, 'rig_check.skin_notes')


def _is(name, side):
    return any(name.endswith(a if side == '.L' else b) or (a if side == '.L' else b) + '.' in name for a, b in SIDES)


NATURAL = ((('forearm', 'lower arm', 'lowerarm'), (0, -1, 0), 100), (('shin', 'calf', 'lower leg', 'lowerleg'), (0, 1, 0), 100), (('upper arm', 'upperarm'), (0, 0, 1), 60),
           (('upper arm', 'upperarm'), (0, -1, 0), 70), (('thigh', 'upper leg', 'upperleg'), (0, -1, 0), 80), (('spine', 'chest', 'waist'), (0, -1, 0), 35), (('neck', 'head'), (0, -1, 0), 30),
           (('clavicle', 'collarbone', 'collar bone'), (0, 0, 1), 25), (('clavicle', 'collarbone', 'collar bone'), (0, -1, 0), 15), (('toe',), (0, 0, 1), 45),
           (('thumb', 'index', 'middle', 'ring', 'little', 'pinky'), 'palm', 45))        # a shrug, the shoulder brought forward, the toes bent up as the heel lifts


def _palm(rig, b):
    """Which way a finger closes: away from the back of the hand, which looks up and out when the arm hangs or stands off the body."""
    d = (b.tail_local - b.head_local).normalized(); m = 1 if b.head_local.x > 0 else -1; return Vector((-m, 0, -1)) - d * d.dot(Vector((-m, 0, -1)))


def bends(rig, bones=None, degrees=60, natural=True):
    """The test poses: [(bone, rotation)]. A bone whose name says what it is (forearm, shin, thigh, upper arm, spine, chest, neck, head,
    clavicle or collarbone, toe) is bent the way that joint really goes: elbow and knee to 100 degrees, arm up and forward, thigh forward,
    spine and neck forward, collarbone up 25 degrees and forward 15, toes up 45, a finger 45 toward the palm (one alone goes no further without its neighbours) and the thumb 30. Any other bone is bent `degrees` both ways about its two
    side axes, which is harsher than most joints ever see. The names are matched as parts of words, so "toe" also takes a bone called
    "toenail" and a horse's "forearm" bends like a person's elbow. For a rig that is not a person, say so: natural=False bends every bone
    both ways, and natural={'L_UpArm': 'upper arm', 'Tail.1': None} names the joint each bone is (any word above; None for both ways) and
    reads no names at all. stress reports which bones it bent by their names."""
    out = []; roles = natural if isinstance(natural, dict) else None
    for role in (roles or {}).values():
        if role is not None and not any(role in words for words, _, _ in NATURAL): raise ValueError(f'bends: "{role}" is not a joint this test knows. Use one of: {", ".join(sorted({w for words, _, _ in NATURAL for w in words}))}, or None')
    for name in bones or [b.name for b in rig.data.bones if b.use_deform and b.parent and 'twist' not in b and 'half_turn' not in b]:      # a twist bone (motion.twist) and a half-turn bone (motion.hinge) are never posed by hand
        b = rig.data.bones[name]; d = (b.tail_local - b.head_local).normalized(); rest = b.matrix_local.to_3x3(); found = False
        for words, toward, angle in NATURAL:
            if (roles.get(name) in words) if roles is not None else (natural and any(w in name.lower() for w in words)):
                if toward == 'palm': toward = _palm(rig, b); angle = 30 if 'thumb' in name.lower() or roles and roles[name] == 'thumb' else angle
                axis = d.cross(Vector(toward)); found = True
                if axis.length > 1e-3: out.append((name, (rest.inverted() @ Quaternion(axis.normalized(), math.radians(angle)).to_matrix() @ rest).to_quaternion()))
        if not found: out += [(name, Quaternion(axis, math.radians(sign * degrees))) for axis in ((1, 0, 0), (0, 0, 1)) for sign in (1, -1)]
    return out


GIRTH = .93         # bent 90 degrees, a knee or an elbow keeps at least this share of its girth. With the weights of bind_auto alone .85 to .87, with motion.hinge .94 to .98
SWOLLEN = 1.1       # and no more than this: a joint that grows when it bends
DEEP = .8           # bent 130 degrees, at least this share of its girth; bind_auto alone keeps .72


def halves(rig):
    """The half-turn bones of a rig (motion.hinge): {name: the bone it follows, or None when its constraint is gone}. The one place that
    says which bones they are: the data bone carries its kind under 'half_turn', and the Copy Rotation constraint names what it follows,
    which Blender keeps right through a rename."""
    return {b.name: next((c.subtarget for c in rig.pose.bones[b.name].constraints if c.type == 'COPY_ROTATION' and c.subtarget in rig.data.bones), None)
            for b in rig.data.bones if 'half_turn' in b}


def _ring(points, faces, origin, axis):
    """The closed loop that the plane through `origin` cuts round it: [(i, j, t)] places on edges, or None."""
    d = [(p - origin).dot(axis) or 1e-9 for p in points]; u = axis.orthogonal().normalized(); v = axis.cross(u); near = {}; segments = []
    for f in faces:
        cut = [(min(a, b), max(a, b)) for a, b in zip(f, f[1:] + f[:1]) if (d[a] > 0) != (d[b] > 0)]
        for a, b in zip(cut[::2], cut[1::2]): segments.append((a, b)); near.setdefault(a, []).append(b); near.setdefault(b, []).append(a)
    at = lambda e: points[e[0]].lerp(points[e[1]], d[e[0]] / (d[e[0]] - d[e[1]])); seen = set(); best = None
    for start in near:
        if start in seen: continue
        loop = [start]; seen.add(start)
        for e in loop:
            for x in near[e]:
                if x not in seen: seen.add(x); loop.append(x)
        if any(len(near[e]) != 2 for e in loop): continue       # an open edge: a sleeve's end, not a ring
        inside = False; far = 9e9
        for a in loop:
            for b in near[a]:
                if a < b:
                    p, q = at(a) - origin, at(b) - origin; px, py, qx, qy = p.dot(u), p.dot(v), q.dot(u), q.dot(v); far = min(far, math.hypot(px, py))
                    if (py > 0) != (qy > 0) and px + (qx - px) * py / (py - qy) > 0: inside = not inside
        if inside and (best is None or far < best[0]): best = (far, [(a, b, d[a] / (d[a] - d[b])) for a, b in loop])
    return best and best[1]


def _round(points):
    """The outline of a ring, seen along the direction it is flattest in: (the perimeter of its convex hull, the hull's narrowest width)."""
    import numpy as np
    Q = np.array(points); Q -= Q.mean(0); _, _, V = np.linalg.svd(Q, full_matrices=False); Q = sorted(map(tuple, Q @ V[:2].T))
    def half(rows):
        out = []
        for p in rows:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0: out.pop()
            out.append(p)
        return out[:-1]
    H = half(Q) + half(Q[::-1]); edges = [(a, b) for a, b in zip(H, H[1:] + H[:1]) if math.dist(a, b) > 1e-9]
    narrow = min(max(abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) for p in H) / math.dist(a, b) for a, b in edges)
    return float(sum(math.dist(a, b) for a, b in edges)), float(narrow)


def girth(rig, mesh, least=GIRTH, quiet=False):
    """Bend each knee and elbow 90 and 130 degrees and measure the skin round it against rest, on the limb's own rings near the joint, the
    one that loses most. Returns {'girth', 'thickness' (at 90), 'girth130', 'thickness130': {the bone below the joint: share}, 'notes'}.
    Girth is the outline of a ring, thickness its narrow way, which is what a side view shows: a flat ring has much girth and little
    thickness. stress() does not see this: a joint that thins folds no face and tears no edge. Joints are those of a person (joints.person)
    and any with a half-turn bone; a mesh with no closed ring there (a shirt at the knee) is not asked. Every constraint but those of half
    and twist bones is muted, and the rig is put back as it was."""
    motion = importlib.import_module('motion'); hinges = importlib.import_module('hinges'); joints = importlib.import_module('joints')
    motion._posed(rig); dg = bpy.context.evaluated_depsgraph_get(); M = rig.matrix_world.inverted()
    out = {'girth': {}, 'thickness': {}, 'girth130': {}, 'thickness130': {}, 'notes': []}
    H = halves(rig); p = joints.person(rig); want = list(hinges.JOINTS) if p else []
    done = {p.bone[{'knee': 'shin', 'elbow': 'low'}[j[:-2]] + j[-2:]] for j in want} if p else set()
    want += [l for l in H.values() if l and l not in done]
    for h in H:
        b = rig.data.bones[h]
        if H[h] is None: out['notes'].append(should(f'the half-turn bone {h} follows no bone: its constraint is gone', 'Call motion.hinge on that joint again'))
        elif b.get('half_push') and not (rig.animation_data and rig.animation_data.drivers.find(f'pose.bones["{bpy.utils.escape_identifier(h)}"].location', index=0)):
            out['notes'].append(should(f'the half-turn bone {h} has lost the drivers that move it (clearing the animation takes them too)', 'Call motion.hinge again'))

    def shape():
        dg.update(); ev = mesh.evaluated_get(dg); me = ev.to_mesh(); T = M @ ev.matrix_world
        P = [T @ v.co for v in me.vertices]; F = [tuple(f.vertices) for f in me.polygons]; ev.to_mesh_clear(); return P, F
    saved = {pb.name: (pb.rotation_mode, pb.rotation_quaternion.copy(), pb.rotation_euler.copy(), pb.location.copy(), pb.scale.copy()) for pb in rig.pose.bones}
    held_still = [c for pb in rig.pose.bones if not ('half_turn' in pb.bone or 'twist' in pb.bone) for c in pb.constraints if not c.mute]
    ad = rig.animation_data; held = (ad.action, ad.action_slot, ad.use_nla) if ad else None

    def rest():
        for pb in rig.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = Quaternion(); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
        bpy.context.view_layer.update()
    try:
        if ad: ad.action = None; ad.use_nla = False
        for c in held_still: c.mute = True
        rest(); P0, F = shape()
        for joint in want:
            half = next((h for h, x in H.items() if x == joint), None)
            try: upper, lower, _, way, _ = hinges.joint_of(rig, joint, rig.data.bones[half].get('half_fold') if half else None)
            except ValueError as e: out['notes'].append(note(f'{joint} was not measured: {e}')); continue
            u, l = rig.data.bones[upper], rig.data.bones[lower]; a, b = (u.tail_local - u.head_local).normalized(), (l.tail_local - l.head_local).normalized()
            axis = (a + b).normalized(); reach = .09 * min(u.length, l.length)
            cuts = [c for k in range(-3, 4) if (c := _ring(P0, F, l.head_local + axis * (reach * k / 3), axis))]
            if not cuts: continue
            at0 = [_round([P0[i].lerp(P0[j], t) for i, j, t in c]) for c in cuts]; q = l.matrix_local.to_quaternion(); pb = rig.pose.bones[lower]
            for degrees, tail in ((90, ''), (130, '130')):
                pb.rotation_quaternion = q.inverted() @ Quaternion(b.cross(way).normalized(), math.radians(degrees)) @ q; bpy.context.view_layer.update(); P, _ = shape()
                now = [_round([P[i].lerp(P[j], t) for i, j, t in c]) for c in cuts]
                out['girth' + tail][lower], out['thickness' + tail][lower] = (min(x[k] / y[k] for x, y in zip(now, at0)) for k in (0, 1))
            pb.rotation_quaternion = Quaternion(); bpy.context.view_layer.update()
            keep, deep = out['girth'][lower], out['girth130'][lower]; half = next((h for h, x in H.items() if x == lower), None)
            cure = (f'The half-turn bone can only hold what the two bones of the joint share: widen the blend there first (motion.bind_auto(..., blend=1.8)), then call motion.hinge' if half
                    else f'motion.hinge(rig, "{lower}") puts a half-turn bone on the joint')
            if keep < least: out['notes'].append(should(f'bent 90 degrees the joint at {lower} keeps {keep:.0%} of its girth: it goes thin like a bent straw', cure))
            elif keep > SWOLLEN: out['notes'].append(should(f'bent 90 degrees the joint at {lower} swells to {keep:.0%} of its girth', 'Was the mesh scaled or re-shaped since motion.hinge? Call it again'))
            elif deep < DEEP: out['notes'].append(should(f'bent 130 degrees the joint at {lower} keeps {deep:.0%} of its girth', cure))
    finally:
        for c in held_still: c.mute = False
        for name, (mode, q, e, loc, s) in saved.items(): pb = rig.pose.bones[name]; pb.rotation_quaternion, pb.rotation_euler, pb.rotation_mode, pb.location, pb.scale = q, e, mode, loc, s
        if held:
            ad.action = held[0]; ad.use_nla = held[2]
            if held[0]: ad.action_slot = held[1]
        bpy.context.view_layer.update()
    if not out['girth']: out['notes'].append(note('no knee or elbow was measured: no joint reads as one, or the mesh has no closed ring round any'))
    finding.done(out['notes'], mesh.name, 'rig_check.girth', quiet, f'{mesh.name}: bent 90 degrees every knee and elbow keeps at least {min(out["girth"].values(), default=1):.0%} of its girth and {min(out["thickness"].values(), default=1):.0%} of its thickness')
    return out


def _floors(sizes, hand):
    """A quarter of the middle size, one for each face or edge: what is smaller says nothing. A hand with fingers has a middle size of its own, for its faces
    are a tenth of the body's. hand: which of them belong to it (none, or a modifier that adds more, and all count as one)."""
    if len(hand) != len(sizes): hand = [False] * len(sizes)
    mid = {h: .25 * m[len(m) // 2] for h in (True, False) if (m := sorted(s for s, x in zip(sizes, hand) if x == h))}; return [mid[h] for h in hand]


def stress(rig, mesh, bones=None, degrees=60, quiet=False, natural=True):
    """Bend each joint (see bends) and measure the skin. Returns {'volume': smallest share of the rest volume kept,
    'stretch': largest growth of any edge, 'pinch': smallest share of its area that any face of real size keeps, 'worst': the bone that
    loses the most volume, 'stretched': the bone at the largest edge growth, 'pinched': the bone at the worst pinch, 'notes': [...]}. A healthy joint keeps over 90 % of the volume, no edge more than doubles, and no
    face shrinks below a fifth. Volume is the whole mesh, so on a full character it barely moves when one elbow caves in: pinch is the
    number that shows it. Volume needs a closed mesh; for an open one only stretch and pinch are measured. 'natural' lists the bones that
    were bent one way because of their names (see bends): on a rig that is not a person pass natural=False, or natural={bone: joint}."""
    import bmesh; motion = importlib.import_module('motion')          # not with blender-export's copy of this file
    motion._posed(rig)                                      # bent or not, a rig shown at rest loses nothing
    dg = bpy.context.evaluated_depsgraph_get()

    def shape():
        dg.update(); ev = mesh.evaluated_get(dg); me = ev.to_mesh(); bm = bmesh.new(); bm.from_mesh(me)
        closed = all(e.is_manifold for e in bm.edges); v = abs(bm.calc_volume()) if closed else 0.0
        L = [e.calc_length() for e in bm.edges]; A = [f.calc_area() for f in bm.faces]; bm.free(); ev.to_mesh_clear(); return v, L, A
    saved = {pb.name: (pb.rotation_mode, pb.rotation_quaternion.copy(), pb.rotation_euler.copy()) for pb in rig.pose.bones}
    own = mesh.data.attributes.get('own weights'); hand = [x.value for x in own.data] if own else []; v0, L0, A0 = shape(); out = {'volume': 1.0, 'stretch': 1.0, 'pinch': 1.0, 'worst': None, 'stretched': None, 'pinched': None, 'notes': []}
    floor = _floors(A0, [all(hand[i] for i in p.vertices) for p in mesh.data.polygons] if hand else []); thin = _floors(L0, [all(hand[i] for i in e.vertices) for e in mesh.data.edges]) if hand else [0] * len(L0)
    # slivers are left out: a face that is nearly nothing at rest says nothing when it shrinks
    poses = bends(rig, bones, degrees, natural); count = {}
    for name, _ in poses: count[name] = count.get(name, 0) + 1
    out['natural'] = sorted(n for n, c in count.items() if c < 4)      # four poses a bone is the both-ways test; fewer is a joint bent the way its name says
    for name, turn in poses:
        pb = rig.pose.bones[name]; pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = turn; bpy.context.view_layer.update()
        v, L, A = shape(); keep = v / v0 if v0 else 1.0
        small = min((b / a for a, b, f in zip(A0, A, floor) if a > f), default=1.0)
        if small < out['pinch']: out['pinch'], out['pinched'] = small, name
        grow = max((b / a for a, b, f in zip(L0, L, thin) if a > max(f, 1e-9)), default=1.0)
        if keep < out['volume'] or (keep == out['volume'] and grow > out['stretch']): out['worst'] = name
        if grow > out['stretch']: out['stretched'] = name    # each fault names the bone it happens at: the one that loses volume is often another
        out['volume'] = min(out['volume'], keep); out['stretch'] = max(out['stretch'], grow)
        pb.rotation_quaternion = Quaternion()
    for name, (mode, q, e) in saved.items():
        pb = rig.pose.bones[name]; pb.rotation_quaternion, pb.rotation_euler, pb.rotation_mode = q, e, mode
    bpy.context.view_layer.update()
    if out['volume'] < 0.85: out['notes'].append(should(f'bending {out["worst"]} leaves {out["volume"]:.0%} of the volume: the joint collapses', 'Add loops at the joint, turn on Preserve Volume, or repaint so the bend spreads over three loops'))
    if out['stretch'] > 2.5: out['notes'].append(should(f'an edge grows {out["stretch"]:.1f} times when {out["stretched"]} bends: points nearby follow the wrong bone or none'))
    if out['pinch'] < 0.2: out['notes'].append(should(f'a face shrinks to {out["pinch"]:.0%} of its area when {out["pinched"]} bends: the skin folds into itself there', 'Spread the weights over a wider band, add loops on the outside of the bend, or give the joint a helper bone'))
    finding.done(out['notes'], mesh.name, 'rig_check.stress', quiet, f'{mesh.name}: every joint keeps at least {out["volume"]:.0%} of the volume, smallest face keeps {out["pinch"]:.0%} of its area')
    if not quiet:
        if out['natural'] and natural is True: print(f'  bent one way, as a person\'s joints go, because of their names: {", ".join(out["natural"])}. Not a person? natural=False bends them both ways')
    return out


def _find(rig, words, side=''):
    """The deforming bone that is this joint, by the words of its name; the shortest name wins (upper arm.L before upper arm twist.L)."""
    plain = lambda s: s.lower().replace(' ', '').replace('_', '').replace('-', '')
    fit = [b.name for b in rig.data.bones if any(w in plain(b.name) for w in words) and (not side or _is(b.name, side))]
    return min(fit, key=len) if fit else None


ARM, LOW, LEG, SHIN = ('upperarm', 'uparm'), ('forearm', 'lowerarm', 'lowarm'), ('thigh', 'upperleg', 'upleg'), ('shin', 'calf', 'lowerleg', 'lowleg')
# What a person does with a body: pose, [(joint, axis, degrees)]. Axes at rest, for the left side: X out to its left, Y back, Z up, T along the
# bone, B the way the joint folds forward, P the way a finger closes. The right side is the mirror. A word
# in place of degrees is a place in the room, wherever the arm rests: a figure must not pass because it was built with its arms half way there.
PLACE = {'level': 0, 'down': -82, 'overhead': 60}         # degrees over level that the arm itself goes; overhead the collarbone adds its 25
RANGE = [('T pose', [(ARM, 'Y', 'level')]), ('arms down', [(ARM, 'Y', 'down')]), ('arms overhead', [(('clavicle', 'collar', 'shoulder'), 'Y', -25), (ARM, 'Y', 'overhead')]), ('arms forward', [(ARM, 'Z', 'ahead')]),
         ('elbows bent', [(LOW, 'B', 90)]), ('elbows folded', [(LOW, 'B', 140)]), ('wrists turned', [(('hand',), 'T', 90)]), ('wrists bent', [(('hand',), 'Y', 70)]), ('one leg forward', [(LEG, 'X', -90, '.L')]),
         ('sitting', [(LEG, 'X', -90), (SHIN, 'X', 90)]), ('deep squat', [(LEG, 'X', -110), (SHIN, 'X', 130)]), ('legs apart', [(LEG, 'Y', -45)]), ('knees bent', [(SHIN, 'X', 90)]),
         ('body turned', [(('spine',), 'Z', 22, ''), (('chest',), 'Z', 23, '')]), ('bent forward', [(('spine',), 'X', -30, ''), (('chest',), 'X', -30, '')]), ('bent sideways', [(('spine',), 'Y', 15, ''), (('chest',), 'Y', 15, '')]),
         ('head turned', [(('neck',), 'Z', 25, ''), (('head',), 'Z', 45, '')]), ('heel lifted', [(('foot',), 'X', 45), (('toe', 'ball'), 'X', -45)]),
         ('fists', [((f + str(k),), 'P', a) for f in ('index', 'middle', 'ring', 'little') for k, a in ((1, 75), (2, 90), (3, 50))] + [(('thumb1',), 'P', 15), (('thumb2',), 'P', 30), (('thumb3',), 'P', 35)])]


def poses(rig, mesh, only=None, quiet=False):
    """Put a person's rig through eighteen whole poses, and fists when it has fingers (RANGE: arms overhead, sitting, a deep squat, wrists turned ...) and measure the skin in each. stress()
    bends one joint at a time; what fails in use is often two together, as collarbone and arm when a hand goes up. The rig must face -Y and
    its bones carry the names of the joints. Returns {'poses': {name: {'volume', 'stretch', 'crossed', 'girth'}}, 'skipped': poses that this rig has no
    bones for, 'notes'}. stretch: the longest any edge of real size grows; crossed: share of faces that newly pass through the skin; girth: for a turned
    wrist, the share of its thickness the narrowest ring keeps."""
    import bmesh; motion = importlib.import_module('motion')          # not with blender-export's copy of this file
    from mathutils.bvhtree import BVHTree
    motion._posed(rig)
    dg = bpy.context.evaluated_depsgraph_get(); out = {'poses': {}, 'skipped': [], 'notes': []}; notes = out['notes']

    def shape():
        dg.update(); ev = mesh.evaluated_get(dg); me = ev.to_mesh(); bm = bmesh.new(); bm.from_mesh(me); co = [mesh.matrix_world @ v.co for v in bm.verts]; closed = all(e.is_manifold for e in bm.edges); v = abs(bm.calc_volume()) if closed else 0
        E = [(e.calc_length(), e.verts[0].index) for e in bm.edges]; tree = BVHTree.FromBMesh(bm, epsilon=0); own = [{x.index for x in f.verts} for f in bm.faces]
        bad = {k for i, j in tree.overlap(tree) if i < j and not own[i] & own[j] for k in (i, j)}; n = len(bm.faces); bm.free(); ev.to_mesh_clear(); return v, E, bad, n, co
    saved = {pb.name: (pb.rotation_mode, pb.rotation_quaternion.copy(), pb.rotation_euler.copy()) for pb in rig.pose.bones}

    def rest():
        for pb in rig.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = Quaternion()
        bpy.context.view_layer.update()
    try:
        rest(); v0, E0, bad0, n, co0 = shape(); floor = .25 * sorted(e for e, _ in E0)[len(E0) // 2] if E0 else 0
        for label, turns in RANGE:
            if only and label not in only: continue
            work = []
            for words, axis, angle, *side in turns:
                for s in (side or ('.L', '.R')):
                    name = _find(rig, words, s); work.append((name, axis, angle, -1 if s == '.R' else 1))
            if any(w[0] is None for w in work):
                if label != 'fists' or _find(rig, ('index1',)): out['skipped'].append(label)      # a hand without fingers is a choice, not a gap
                continue
            rest(); rings = []
            for name, axis, angle, m in work:
                b = rig.data.bones[name]; d = (b.tail_local - b.head_local).normalized(); under = math.degrees(math.asin(max(-1, min(1, -d.z))))
                q = b.matrix_local.to_quaternion(); ahead = angle == 'ahead'
                if ahead: turn = d.rotation_difference(Vector((m * math.cos(math.radians(80)), -math.sin(math.radians(80)), 0))); rig.pose.bones[name].rotation_quaternion = q.inverted() @ turn @ q; continue
                if angle in PLACE: angle = -(PLACE[angle] + under)
                if axis in 'YZ': angle *= m if axis == 'Y' or len(work) > 1 and m < 0 else 1
                v = {'X': Vector((1, 0, 0)), 'Y': Vector((0, 1, 0)), 'Z': Vector((0, 0, 1)), 'T': d, 'B': d.cross(Vector((0, -1, 0))).normalized(), 'P': d.cross(_palm(rig, b)).normalized()}[axis]; q = b.matrix_local.to_quaternion()
                rig.pose.bones[name].rotation_quaternion = q.inverted() @ Quaternion(v, math.radians(angle)) @ q
                if axis == 'T': rings.append((rig.matrix_world @ b.head_local, (rig.matrix_world.to_3x3() @ d).normalized(), max(b.length, .7 * b.parent.length if b.parent else 0) * rig.matrix_world.median_scale))
            bpy.context.view_layer.update(); v, E, bad, _, co = shape(); grown = [(a / b, i) for (a, i), (b, _) in zip(E, E0) if b > floor]; top, where = max(grown, default=(1, 0)); r = {'volume': v / v0 if v0 else 1.0, 'stretch': top, 'crossed': len(bad - bad0) / max(1, n), 'girth': 1.0}
            for at, d, long in rings:                       # thickness round the joint, slice by slice, turned against rest
                slices = {}
                for i, p in enumerate(co0):
                    t = (p - at).dot(d); off = (p - at - d * t).length
                    if abs(t) < .5 * long and off < .7 * long: slices.setdefault(int(t // (.12 * long)), []).append(i)
                for ids in slices.values():
                    if len(ids) < 6: continue
                    def wide(c): m = sum((c[i] for i in ids), Vector()) / len(ids); return sum((c[i] - m).length for i in ids) / len(ids)
                    r['girth'] = min(r['girth'], wide(co) / max(wide(co0), 1e-9))
            out['poses'][label] = r; spot = ', '.join(f'{x:.2f}' for x in co0[where]) if co0 else ''
            if r['volume'] < .85: notes.append(should(f'{label}: only {r["volume"]:.0%} of the volume is left', 'Spread the weights at the joints that fold there over three loops, or add a corrective shape'))
            if r['stretch'] > 3.5: notes.append(should(f'{label}: the skin is drawn out {r["stretch"]:.1f} times, near ({spot}) at rest', 'Let the weights there fade more slowly from one bone to the next, or add a corrective shape for this pose'))
            if r['crossed'] > .05: notes.append(should(f'{label}: {r["crossed"]:.0%} of the faces pass through the skin', 'Skin meets skin in a deep fold; this much reads as a hole. Narrow the weights, or stop the joint earlier'))
            if r['girth'] < .75: notes.append(should(f'{label}: the wrist thins to {r["girth"]:.0%}, like a sweet wrapper', 'Share the turn among more bones: motion.twist(rig, the forearm)'))
    finally:
        for name, (mode, q, e) in saved.items(): pb = rig.pose.bones[name]; pb.rotation_quaternion, pb.rotation_euler, pb.rotation_mode = q, e, mode
        bpy.context.view_layer.update()
    if not out['poses']: notes.append(note('no pose could be tested: the bones do not carry the names of joints (upper arm, forearm, thigh, shin, hand, spine ...)', 'Use stress(natural={bone: joint}) for this rig'))
    finding.done(notes, mesh.name, 'rig_check.poses', quiet, f'{mesh.name}: holds in {len(out["poses"])} poses')
    if not quiet and out['skipped']: print(f'  not tested, no such bones: {", ".join(out["skipped"])}')
    return out


def slide(rig, bones, start, end, ground=None, quiet=False):
    """How far each named foot bone skates while it is on the ground, in metres: the largest sideways move in one frame while the bone's
    lowest end is within 1 cm of the ground (ground=None: the lowest height that bone reaches in the range). Returns {'worst', 'bone',
    'frame', 'notes'}. A planted foot should not move at all: over 5 mm a frame shows as skating. Counts constraints and IK, because it
    reads the posed skeleton and not the curves."""
    motion = importlib.import_module('motion')
    motion._posed(rig); sc = bpy.context.scene; now = sc.frame_current; track = {b: [] for b in bones}
    for f in range(start, end + 1):
        sc.frame_set(f); M = rig.matrix_world
        for b in bones:
            pb = rig.pose.bones[b]; h, t = M @ pb.head, M @ pb.tail; track[b].append((f, min(h, t, key=lambda p: p.z).copy()))
    sc.frame_set(now); out = {'worst': 0.0, 'bone': None, 'frame': None, 'notes': []}
    for b, pts in track.items():
        floor = min(p.z for _, p in pts) if ground is None else ground
        for (f0, a), (f1, c) in zip(pts, pts[1:]):
            if a.z - floor < 0.01 and c.z - floor < 0.01:
                d = math.hypot(c.x - a.x, c.y - a.y)
                if d > out['worst']: out.update(worst=d, bone=b, frame=f1)
    if out['worst'] > 0.005: out['notes'].append(should(f'{out["bone"]} skates {out["worst"] * 1000:.0f} mm between frames {out["frame"] - 1} and {out["frame"]} while it is on the ground', 'Pin it with motion.ik and key the handle still, or match the stride to the distance the body travels'))
    finding.done(out['notes'], rig.name, 'rig_check.slide', quiet, f'{rig.name}: planted feet stay put (worst {out["worst"] * 1000:.1f} mm a frame)')
    return out


def motion_notes(rig, quiet=False, game=False):
    """Faults in the keys themselves. game=True: also what an export needs (a clip with its own name)."""
    try: motion = importlib.import_module('motion')          # blender-export carries this file for its read-back, without motion.py
    except ImportError: return [note(f'{rig.name}: the keys were not checked, motion.py of blender-character-animation is not here')]
    notes = []; rows = {}
    ad = rig.animation_data
    if ad and ad.action and ad.action_slot is None:
        notes.append(must(f'{rig.name} has the action {ad.action.name} but no slot in it, so nothing moves', 'Assign it with motion.clip, which picks or makes the slot'))
    if game and ad and ad.action and _automatic(ad.action.name):
        notes.append(should(f'the clip is still called {ad.action.name}: that is the name an engine lists', 'Name it with motion.clip(rig, "idle", new=False)'))
    for c in motion.of(rig):
        rows.setdefault(c.data_path, {})[c.array_index] = c
    still = []
    for path, q in rows.items():
        if path.endswith('rotation_quaternion') and len(q) == 4:
            n = min(len(q[i].keyframe_points) for i in range(4)); prev = None
            for k in range(n):
                v = [q[i].keyframe_points[k].co[1] for i in range(4)]
                if prev and sum(a * b for a, b in zip(v, prev)) < 0:
                    notes.append(should(f'{path}: the key at frame {q[0].keyframe_points[k].co[0]:.0f} is on the far side of the one before, so the bone spins the long way round', 'Run motion.same_way(rig)')); break
                if prev and Quaternion(prev).normalized().rotation_difference(Quaternion(v).normalized()).angle > math.radians(125):
                    notes.append(should(f'{path}: {math.degrees(Quaternion(prev).normalized().rotation_difference(Quaternion(v).normalized()).angle):.0f} degrees between the keys at frames {q[0].keyframe_points[k - 1].co[0]:.0f} and {q[0].keyframe_points[k].co[0]:.0f}. Past 120 the turn speeds up and slows unevenly, and at 180 it may go either way', 'Add a key in between')); break
                prev = v
        vals = [k.co[1] for c in q.values() for k in c.keyframe_points]
        if len(vals) > len(q) and all(max(k.co[1] for k in c.keyframe_points) - min(k.co[1] for k in c.keyframe_points) < 1e-6 for c in q.values() if len(c.keyframe_points)): still.append(path.split('"')[1] if '"' in path else path)
    if still and len(still) == len(rows): notes.append(must('every key holds the same value: nothing moves', 'Pose the bones before keying them, or key with motion.pose'))
    return finding.done(notes, rig.name, 'rig_check.motion_notes', quiet, f'{rig.name}: keys are sound ({len(rows)} channels)')


def _naming(name): return f'Name it before the export. motion.clip(rig, "idle", new=False) names the current clip or, when that one is empty, the unnamed one put away before it; bpy.data.actions["{name}"].name = "idle" names any other (make a linked one local first)'


def _pose_only(names): return note(f'{", ".join(names[:4])} holds one pose on one key and has no length: right for a pose to hold or blend to, if the engine takes it, wrong for anything that should move', 'Key the pose on two frames to give it a length')


def _packed(acc, views, i):
    """Are this accessor's numbers compressed, or in another buffer than the file's own? meshopt compression (as Blender 5.3 writes it)
    points every view at an empty stand-in buffer and keeps the real bytes, compressed, under the view's extension."""
    v = views[acc[i]['bufferView']] if acc[i].get('bufferView', len(views)) < len(views) else {}
    return bool(v.get('extensions')) or v.get('buffer', 0) != 0


def _ends(acc, views, blob, i):
    """First and last value of an accessor of floats, or None when it cannot be read from this file."""
    a = acc[i]; k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}.get(a.get('type'))
    if not blob or k is None or a.get('componentType') != 5126 or 'bufferView' not in a or a.get('count', 0) < 1: return None
    v = views[a['bufferView']]; at = v.get('byteOffset', 0) + a.get('byteOffset', 0); step = v.get('byteStride') or 4 * k
    if _packed(acc, views, i) or at + step * (a['count'] - 1) + 4 * k > len(blob): return None     # compressed, or not in this file's own bytes
    return struct.unpack_from(f'<{k}f', blob, at), struct.unpack_from(f'<{k}f', blob, at + step * (a['count'] - 1))


def _read(seq, name, kind, wide=1):
    import numpy as np
    a = np.empty(len(seq) * wide, kind); seq.foreach_get(name, a)
    return a.reshape(-1, wide) if wide > 1 else a


def _normals(me):
    import numpy as np
    return _read(me.corner_normals, 'vector', np.float32, 3)


def triangles_kept(me):
    """A copy of a mesh cut into the triangles that Blender draws, with its shape keys and the normals it shows. A baked normal map is made
    with that cut, and .glb holds it. An FBX exporter that cuts the faces itself, and a triangulate modifier, take the other diagonal of many
    quads; the exporter's own cut also loses custom normals, and a modifier that is applied drops shape keys."""
    out = me.copy()
    try: _cut(me, out)
    except BaseException: bpy.data.meshes.remove(out); raise
    return out


def _cut(me, out):
    import numpy as np
    me.calc_loop_triangles(); V, P = len(me.vertices), len(me.polygons)
    start, total = _read(me.polygons, 'loop_start', np.int32), _read(me.polygons, 'loop_total', np.int32)
    at = _read(me.loops, 'vertex_index', np.int32).astype(np.int64); want = _normals(me)
    tl, tp = _read(me.loop_triangles, 'loops', np.int32, 3), _read(me.loop_triangles, 'polygon_index', np.int32)
    first = start[tp][:, None]                             # a quad is cut through its first and third corner, or through the other two
    through = np.bincount(tp[(tl == first).any(1) & (tl == first + 2).any(1)], minlength=P)
    out.attributes.new('face before', 'INT', 'FACE').data.foreach_set('value', np.arange(P, dtype=np.int32))
    bm = bmesh.new(); bm.from_mesh(out); bm.normal_update(); bm.faces.ensure_lookup_table(); F = bm.faces[:]
    for how, which in (('FIXED', (total == 4) & (through == 2)), ('ALTERNATE', (total == 4) & (through != 2))):
        if which.any(): bmesh.ops.triangulate(bm, faces=[F[i] for i in np.flatnonzero(which)], quad_method=how)
    if (total > 4).any(): bmesh.ops.triangulate(bm, faces=[F[i] for i in np.flatnonzero(total > 4)], ngon_method='EAR_CLIP')
    bm.to_mesh(out); bm.free()
    face = _read(out.attributes['face before'].data, 'value', np.int32).astype(np.int64); out.attributes.remove(out.attributes['face before'])
    old = np.repeat(np.arange(P, dtype=np.int64), total) * V + at
    new = np.repeat(face, _read(out.polygons, 'loop_total', np.int32)) * V + _read(out.loops, 'vertex_index', np.int32)
    order = np.argsort(old, kind='stable'); shown = want[order[np.searchsorted(old[order], new)]]
    if me.has_custom_normals or (np.einsum('ij,ij->i', shown, _normals(out)) < .99995).any():      # a bent quad cut in two shades another way by itself
        out.normals_split_custom_set(shown.tolist())


def _applied(o):
    """The modifiers of an object, armatures aside."""
    return [m for m in o.modifiers if m.show_viewport and m.type != 'ARMATURE']


@contextlib.contextmanager
def out_of_edit(objects):
    """While this is open, none of the mesh objects is in edit, sculpt or paint mode: a mesh in such a mode takes no other data and reads as it
    was before. Then each is back in its mode, and so is every other object (a rig in pose mode beside a mesh in weight paint)."""
    vl = bpy.context.view_layer
    modes = {o: o.mode for o in [*vl.objects, *objects] if o and o.mode != 'OBJECT'}      # an object just removed is listed as None
    active = vl.objects.active
    for o in modes:
        if o.mode != 'OBJECT': vl.objects.active = o; bpy.ops.object.mode_set(mode='OBJECT')
    vl.objects.active = active
    try: yield
    finally:
        if modes:
            chosen = [o for o in vl.objects if o.select_get()]; active = vl.objects.active
            for mode in sorted(dict.fromkeys(modes.values()), key=lambda m: m != 'POSE'):      # the rig first: painting weights looks at it
                group = [o for o, m in modes.items() if m == mode]
                if mode == 'EDIT':                          # several at once, as multi-object editing holds them
                    for o in vl.objects: o.select_set(o in group)
                    vl.objects.active = active if active in group else group[0]; bpy.ops.object.mode_set(mode=mode)
                else:
                    for o in group: vl.objects.active = o; bpy.ops.object.mode_set(mode=mode)
            for o in vl.objects: o.select_set(o in chosen)
            vl.objects.active = active


@contextlib.contextmanager
def _resting(objects, posed):
    """The armatures at rest, as the exporter writes a rig: every one, so that what follows another thing (Shrinkwrap, Surface Deform, a hook)
    finds that thing at rest too. posed: no rig is written and the file holds the pose."""
    was = [] if posed else [(a, a.pose_position) for a in bpy.data.armatures]      # a linked one too: a script may set it
    try:
        for a, _ in was: a.pose_position = 'REST'
        bpy.context.view_layer.update(); yield
    finally:
        for a, p in was: a.pose_position = p
        bpy.context.view_layer.update()


def _showing(o):
    """(action or None for a driver, curve) of every driver and key that shows or hides a modifier of this object."""
    ad = o.animation_data
    if not ad: return
    actions = {ad.action, *(s.action for t in ad.nla_tracks for s in t.strips)} - {None}
    for a, c in [*((None, c) for c in ad.drivers), *((a, c) for a in actions for l in a.layers for s in l.strips for b in s.channelbags for c in b.fcurves)]:
        if c.data_path.startswith('modifiers[') and c.data_path.endswith('show_viewport'): yield a, c


@contextlib.contextmanager
def _stilled(objects):
    """Drivers and keys that show or hide a modifier do nothing while this is open: one would switch a modifier on again that the cut holds.
    A curve is kept by its object, action and path and looked up again: what Blender holds may move while a file is written."""
    muted = {(o, a, c.data_path, c.array_index) for o in objects for a, c in _showing(o) if not c.mute}
    def mute(on):
        for o in objects:
            for a, c in _showing(o):
                if (o, a, c.data_path, c.array_index) in muted: c.mute = on
    try:
        mute(True)
        yield
    finally: mute(False)


def _evaluated(o, made):
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); return made(o.evaluated_get(dg), dg)


def _show_modifiers(o, names, on):
    for name in names: o.modifiers[name].show_viewport = on


@contextlib.contextmanager
def _without(o, names):
    try:
        _show_modifiers(o, names, False)
        yield
    finally: _show_modifiers(o, names, True)


@contextlib.contextmanager
def cut_for_fbx(meshes, apply_modifiers=True, posed=False):
    """While this is open, the mesh objects hold triangles (triangles_kept), for an FBX export with use_triangles=False. Then they are as they
    were, also when the export fails. apply_modifiers: modifiers are worked out before the cut; an object with shape keys keeps them and has
    none applied. posed: no rig is written with the meshes, so the file holds the pose. Objects that share a mesh go on sharing one, unless
    their modifiers give each its own. An object that is linked from another file is cut too; nothing of that is saved with it."""
    cut, back, named, made = {}, [], [], []
    with out_of_edit(meshes), _stilled(meshes):
        try:
            with _resting(meshes, posed):          # only while the meshes are worked out: the takes are baked from the rigs as they move
                ready = []                         # all of them are worked out before any is swapped: one may follow another
                for o in meshes:
                    me = o.data; off = []
                    if apply_modifiers and not me.shape_keys:
                        rigs = [m.name for m in o.modifiers if m.type == 'ARMATURE' and m.show_viewport]
                        off = [m.name for m in _applied(o)] + (rigs if posed else [])
                        if posed and o.parent_type == 'ARMATURE' and not off: off = None       # deformed by its parent alone
                    if off or off is None:
                        with _without(o, [] if posed else rigs):
                            plain = _evaluated(o, lambda ev, dg: bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg))
                        made.append(plain); new = triangles_kept(plain); made.append(new); off = off or []
                    elif me in cut: new = cut[me]
                    elif any(len(p.vertices) > 3 for p in me.polygons): new = cut[me] = triangles_kept(me); made.append(new)
                    else: continue
                    ready.append((o, me, new, off))
            for o, me, new, off in ready:
                placed = {k: getattr(o, k).copy() for k in ('location', 'rotation_euler', 'rotation_quaternion', 'scale', 'matrix_parent_inverse')}
                placed['rotation_axis_angle'] = tuple(o.rotation_axis_angle)
                back.append((o, me, off, o.active_material_index, [(s.link, s.material) for s in o.material_slots], o.parent_type, placed))
                o.data = new
                if o.data != new: raise RuntimeError(f'{o.name} did not take the mesh that is cut into triangles: is it being edited?')
                _show_modifiers(o, off, False)
                if posed and off and o.parent_type == 'ARMATURE':            # the pose is in the points already
                    world = o.matrix_world.copy(); o.parent_type = 'OBJECT'; o.matrix_world = world
                if not me.library and not any(me == x for x, _ in named):         # the file names the geometry after the mesh
                    name = me.name; named.append((me, name)); me.name = name[:50] + ' (kept aside)'; new.name = name
            bpy.context.view_layer.update()
            yield
        finally:
            failed = None
            for o, me, off, material, slots, parent, placed in back:
                try:
                    o.data = me
                    for s, (link, mat) in zip(o.material_slots, slots):
                        s.link = link
                        if link == 'OBJECT': s.material = mat
                    o.active_material_index = material
                    _show_modifiers(o, off, True)
                    if o.parent_type != parent:                       # the numbers too: a matrix does not say which of them it came from
                        o.parent_type = parent
                        for k, v in placed.items(): setattr(o, k, v)
                except Exception as e: failed = failed or e          # the others are still put back
            for new in made: bpy.data.meshes.remove(new)             # its shape keys go with it
            for me, name in named: me.name = name
            bpy.context.view_layer.update()
            if failed: raise failed


def _turns():
    """The ways an exporter can turn the axes. The numbers of the mesh as they are first, then Y up, which the export skill writes for what
    does not move."""
    import itertools
    import numpy as np
    first = [np.eye(3), np.array(((1, 0, 0), (0, 0, 1), (0, -1, 0)), float)]
    for order in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            T = np.eye(3)[list(order)] * np.array(signs)[:, None]
            if np.linalg.det(T) > 0: first.append(T)
    return first


def _shown(o, apply_modifiers, posed):
    """(points, triangles as point numbers, their normals) of a mesh object as the scene shows it (at rest unless posed, the basis shape),
    cut as Blender draws it."""
    import numpy as np
    def read(me):
        me.calc_loop_triangles()
        tl = _read(me.loop_triangles, 'loops', np.int32, 3)
        return _read(me.vertices, 'co', np.float32, 3).astype(float), _read(me.loop_triangles, 'vertices', np.int32, 3).astype(np.int64), _normals(me)[tl].astype(float)
    def evaluated(ev, dg):
        me = ev.to_mesh(preserve_all_data_layers=True, depsgraph=dg)
        try: return read(me)
        finally: ev.to_mesh_clear()
    keys = o.data.shape_keys; rigs = [m.name for m in o.modifiers if m.type == 'ARMATURE' and m.show_viewport]
    with _resting([o], posed and not keys):
        if not keys:
            if not apply_modifiers and _applied(o): return read(o.data)
            with _without(o, [] if posed else rigs): return _evaluated(o, evaluated)
        was = (o.show_only_shape_key, o.active_shape_key_index)
        try:
            o.show_only_shape_key = True; o.active_shape_key_index = 0          # the file holds the basis
            with _without(o, rigs): got = _evaluated(o, evaluated)
            return got if len(got[0]) == len(o.data.vertices) else read(o.data)      # modifiers that change the points are not written with shape keys
        finally: o.show_only_shape_key, o.active_shape_key_index = was


def _codes(tris, V):
    return (tris[:, 0] * V + tris[:, 1]) * V + tris[:, 2]


def _angles(written, normals, P, T, N, turn):
    """The angle in degrees at every corner of the faces in the file (nan where the scene has no normal to compare with), and how many
    triangles are turned over, not drawn by Blender, or missing. written: (point of each corner, corners of each face)."""
    import numpy as np
    at, sizes = written; V = len(P); start = np.concatenate(([0], np.cumsum(sizes)[:-1]))
    N = N @ turn.T; length = np.linalg.norm(N, axis=2, keepdims=True); has = length[..., 0] > .5; N = N / np.where(length > 0, length, 1)
    def rotated(tris):                                      # the smallest point number first, the order of the corners kept
        order = (np.argmin(tris, axis=1)[:, None] + np.arange(3)) % 3
        return np.take_along_axis(tris, order, 1), order
    corners = start[sizes == 3][:, None] + np.arange(3)
    mine, my_order = rotated(at[corners]) if len(corners) else (np.empty((0, 3), np.int64), np.empty((0, 3), np.int64))
    theirs, their_order = rotated(T)
    ordered = _codes(theirs, V); by = np.argsort(ordered, kind='stable'); ordered = ordered[by]
    want = _codes(mine, V); lo, hi = np.searchsorted(ordered, want, 'left'), np.searchsorted(ordered, want, 'right'); found = hi > lo
    loose = _codes(np.sort(T, axis=1), V); ids, count = np.unique(loose, return_counts=True)
    asked = _codes(np.sort(mine, axis=1), V); turned = int((~found & np.isin(asked, ids)).sum()); other = int((~np.isin(asked, ids)).sum())
    got, given = np.unique(asked, return_counts=True); here = np.zeros(len(ids), np.int64)
    known = np.isin(got, ids); here[np.searchsorted(ids, got[known])] = given[known]
    missing = max(0, int(np.maximum(count - here, 0).sum()) - other) if (sizes == 3).all() else max(0, len(T) - int((sizes - 2).sum()))
    angle = np.full(len(at), np.nan); done = np.zeros(len(at), bool)
    if found.any():
        c = np.take_along_axis(corners[found], my_order[found], 1); best = np.full(c.shape, -2.0)
        for pick in (lo[found], hi[found] - 1):            # the same triangle twice: either may be the one
            t = by[pick]; n = np.take_along_axis(N[t], their_order[t][..., None], 1); ok = np.take_along_axis(has[t], their_order[t], 1)
            best = np.maximum(best, np.where(ok, np.einsum('ijk,ijk->ij', normals[c], n), -2.0))
        angle[c] = np.where(best > -2, np.degrees(np.arccos(np.clip(best, -1, 1))), np.nan); done[c] = True
    rest = np.flatnonzero(~done)                            # faces that are cut otherwise, turned over or not cut: any normal of the scene at the point
    if len(rest):
        points = T.ravel(); order = np.argsort(points, kind='stable'); points = points[order]; flat = N.reshape(-1, 3)[order]; ok = has.ravel()[order]
        first, last = np.searchsorted(points, at[rest], 'left'), np.searchsorted(points, at[rest], 'right'); best = np.full(len(rest), -2.0)
        for k in range(int((last - first).max(initial=0))):
            use = first + k < last; j = first[use] + k
            best[use] = np.maximum(best[use], np.where(ok[j], np.einsum('ij,ij->i', normals[rest[use]], flat[j]), -2.0))
        angle[rest] = np.where(best > -2, np.degrees(np.arccos(np.clip(best, -1, 1))), np.nan)
    return angle, turned, other, missing


def _folded(o, P, T, N, places):
    """Are there collapsed or folded faces at these points?"""
    import numpy as np
    size = np.ptp(P, axis=0).max() or 1.0; e = P[T[:, [1, 2, 0]]] - P[T]
    thin = (np.linalg.norm(np.cross(e[:, 0], e[:, 1]), axis=1) < 1e-6 * size * size) | (np.linalg.norm(e, axis=2).min(1) < 1e-4 * size)
    odd = np.zeros(len(P), bool); odd[T[thin]] = True; odd[T[np.linalg.norm(N, axis=2) < .5]] = True
    return bool(odd[places].any())


def _turn(there, P, turns):
    """The turn of the axes under which the points of the scene are those of the file, or None."""
    import numpy as np
    if len(there) != len(P): return None
    there_ = there - there.mean(0); size = np.abs(there_).max() or 1.0; tolerance = 1e-4 * size + 1e-6 * np.abs(there).max()
    for R in turns:
        here = (P - P.mean(0)) @ R.T; scale = (here * there_).sum() / max((here * here).sum(), 1e-30)
        if scale > 0 and np.abs(there_ - scale * here).max() <= tolerance: return R


def _apart(o, geometry, turns, out, apply_modifiers, most, posed, ours):
    """The findings of normals_apart for one object, added to out."""
    import numpy as np
    def kids(e, name): return [c for c in e.elems if c.id == name]
    def one(e, name): return kids(e, name)[0].props[0]
    g = geometry.get(f'{o.name}_L_{o.library.name}' if o.library else o.name)      # the exporter's name for a linked object
    if g is None or not kids(g, b'LayerElementNormal'): out.append(should(f'{o.name}: its normals are not in the file, or not under its name: they were not compared')); return
    P, T, N = _shown(o, apply_modifiers, posed)
    if not len(T): return                                  # its modifiers leave nothing of it
    points = np.array(one(g, b'Vertices'), float).reshape(-1, 3)
    turn = _turn(points, P, turns)
    if turn is None:
        left = _applied(o) if o.data.shape_keys else []
        if left and _turn(points, _read(o.data.vertices, 'co', np.float32, 3).astype(float), turns) is not None:
            out.append(should(f'{o.name}: the file holds the mesh without its modifiers ({", ".join(m.name for m in left[:3])}), so its normals were not compared', 'Apply them before you add the shape keys')); return
        if o.parent_type == 'ARMATURE': fix = 'Give it an Armature modifier instead of the parent with armature deform, and export again'
        elif ours: fix = 'Look at what moves its points (modifiers, shape keys), and apply that by hand before the export'
        else: fix = 'Export it again with motion.export_fbx or export.prop'
        out.append(must(f'{o.name}: the points in the file are not those of the scene ({len(points):,} against {len(P):,}, or in other places): the file holds another shape (size, place and direction are not checked)', fix)); return
    raw = np.asarray(one(g, b'PolygonVertexIndex'), np.int64); end = raw < 0; at = np.where(end, -raw - 1, raw); sizes = np.diff(np.concatenate(([0], np.flatnonzero(end) + 1)))
    layer = kids(g, b'LayerElementNormal')[0]
    mapping = one(layer, b'MappingInformationType'); values = np.asarray(one(layer, b'Normals'), float).reshape(-1, 3)
    k = (np.arange(len(at)) if mapping == b'ByPolygonVertex' else at if mapping in (b'ByVertice', b'ByVertex')
         else np.repeat(np.arange(len(sizes)), sizes) if mapping == b'ByPolygon' else np.zeros(len(at), np.int64))
    if one(layer, b'ReferenceInformationType') == b'IndexToDirect': k = np.asarray(one(layer, b'NormalsIndex'), np.int64)[k]
    normals = values[k]; normals = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-30)
    angle, turned, other, missing = _angles((at, sizes), normals, P, T, N, turn)
    bad = np.flatnonzero(np.nan_to_num(angle) > most)
    if len(bad):
        worst = bad[np.argmax(angle[bad])]; where = o.matrix_world @ Vector(P[at[worst]])
        left = _applied(o) if o.data.shape_keys else []
        if left: fix = f'A mesh with shape keys is written without modifiers: apply {", ".join(m.name for m in left[:3])} before you add the shape keys'
        elif _folded(o, P, T, N, at[bad]): fix = 'There are collapsed or folded faces at this place: merge the points (Merge by Distance) and export again'
        else: fix = 'Export with motion.export_fbx or export.prop, which keep them' if not ours else 'Look at the faces at this place, and recalculate or clear their custom normals'
        said = must(f'{o.name}: {len(bad)} of {len(at)} corners have another normal in the file than in the scene, by up to {angle[worst]:.0f} degrees (worst at {where.x:.3g}, {where.y:.3g}, {where.z:.3g}): it is shaded otherwise than here', fix)
        out.append(should(said.seen, fix) if ours and not left and len(bad) * 50 < len(at) else said)
    again = 'Look for doubled or broken faces there' if ours else 'Export it again with motion.export_fbx or export.prop'
    if missing: out.append(must(f'{o.name}: {missing} triangles of the scene are not in the file: there are holes there', again))
    if turned: out.append(must(f'{o.name}: {turned} triangles are turned over in the file: an engine hides them', again))
    if other: out.append(should(f'{o.name}: {other} faces in the file are not among the triangles that Blender draws: a baked normal map shades wrong there', again if ours else 'Cut them as drawn (motion.export_fbx does)'))


def normals_apart(path, meshes, apply_modifiers=True, most=5.0, posed=False, ours=False):
    """Read the normals of a written .fbx and compare them, corner by corner, with those of the mesh objects in the scene (at rest unless
    posed, the basis shape). Findings: corners that differ by more than `most` degrees, with the largest angle and its place; triangles that
    are missing, turned over or cut otherwise than Blender draws them; other points. [] when the file shades as the scene does.
    apply_modifiers and posed: as for cut_for_fbx. ours: motion.export_fbx or the export skill wrote the file, so a few corners are no must.
    It does not check size, place or direction: the points may be scaled evenly, moved or turned by right angles."""
    import numpy as np
    from io_scene_fbx import parse_fbx
    def done(out): return finding.about(out, os.path.basename(path), 'rig_check.normals_apart')
    try: root, _ = parse_fbx.parse(path)
    except (OSError, ValueError) as e: return done([should(f'{os.path.basename(path)} could not be read as a binary FBX ({e}): its normals were not compared', 'Save it as a binary FBX')])
    def kids(e, name): return [c for c in e.elems if c.id == name]
    def text(x): return x.split(b'\x00')[0].decode('utf-8', 'replace')
    def one(e, name): return kids(e, name)[0].props[0]
    objs = {e.props[0]: e for g in kids(root, b'Objects') for e in g.elems}
    geometry = {}
    for c in (c for g in kids(root, b'Connections') for c in g.elems if c.props[0] == b'OO'):
        a, b = objs.get(c.props[1]), objs.get(c.props[2])
        if a is not None and b is not None and a.id == b'Geometry' and b.id == b'Model': geometry[text(b.props[1])] = a
    out, turns = [], _turns()
    for o in meshes:
        if o.type != 'MESH' or not o.data.polygons: continue
        try: _apart(o, geometry, turns, out, apply_modifiers, most, posed, ours)
        except Exception as e: out.append(should(f'{o.name}: its normals could not be compared: {type(e).__name__}: {e}'))      # the others still are
    return done(out)


def _turned(acc, views, blob, doc, nodes):
    """{clip: {node name: the furthest its rotation keys go from the node's rest, in degrees}}, from the numbers in this file."""
    out = {}
    for a in doc.get('animations', []):
        got = out[a.get('name', '')] = {}
        for c in a.get('channels', []):
            node = nodes[c['target']['node']] if c.get('target', {}).get('path') == 'rotation' and 'node' in c['target'] else None
            if node is None: continue
            s = a['samplers'][c['sampler']]; i = s['output']; x = acc[i]
            if x.get('componentType') != 5126 or 'bufferView' not in x or _packed(acc, views, i) or not blob: got[node.get('name', '')] = None; continue
            v = views[x['bufferView']]; at = v.get('byteOffset', 0) + x.get('byteOffset', 0); step = v.get('byteStride') or 16; rest = node.get('rotation', (0, 0, 0, 1))
            keys = range(1, x['count'], 3) if s.get('interpolation') == 'CUBICSPLINE' else range(x['count'])
            got[node.get('name', '')] = max((math.degrees(2 * math.acos(min(1.0, abs(sum(p * q for p, q in zip(struct.unpack_from('<4f', blob, at + step * k), rest)))))) for k in keys), default=0.0)
    return out


CURE = "The half bone's constraint is muted or deleted, or the keys were made without it: unmute it or call motion.hinge again, then export, or bake the clips (Bake Action with Visual Keying) first"


def _unkeyed(halves, takes, how):
    """The note for clips in which a joint bends and its half-turn bone does not follow. takes: {clip: {bone: how far it turns, in degrees}}."""
    lost = {}
    for clip, turned in takes.items():
        for half, lower in halves.items():
            if (turned.get(lower) or 0) > 10 and turned.get(half, 0) is not None and turned.get(half, 0) < .3 * turned[lower]: lost.setdefault(clip, []).append(half)
    if not lost: return []
    said = '; '.join(f'{clip} ({", ".join(sorted(h))})' for clip, h in sorted(lost.items())[:4]) + (f' and {len(lost) - 4} more clips' if len(lost) > 4 else '')
    return [must(f'the half-turn bone does not follow its joint in {said}: an engine has no constraints, so the joint thins there', how)]


def gltf_report(path, held=(), rigged=True, white=(), halves=None):
    """Read a .glb or .gltf and say what is really in it: {'meshes', 'skins', 'joints', 'animations': {name: seconds}, 'starts': {name: seconds}, 'closed': {name: ends on its first pose, or None when the keys are compressed and cannot be read},
    'shape_keys', 'roots', 'influences', 'materials': {name: how it arrives}, 'required': [extensions a viewer must have], 'lights': [{type, intensity, unit, and for a sun w_per_m2 and lm_per_w}], 'notes'}.
    A material arrives as 'pictures' (it has textures), 'colour' (plain values), 'unlit', 'glow' (a colour as emission on a black base),
    'white glow' (what is left of a cel material) or 'blank' (plain white, what is left of a procedural one): leaving.arrives, the
    detector that material_check and cel_check.leaving use before the export. A sun's intensity is in lux, Blender's W/m2 times 683.
    held: clips known to hold one pose on one key, which motion.export_gltf looks up; without it a clip with no length counts as empty.
    rigged=False: the file is a prop or a scene, and having no skin is right. white: names of materials that really are plain white.
    halves: {half-turn bone: the bone it follows} (motion.hinge), which motion.export_gltf gives: a clip that turns the one and not the other is named.
    Plain Python, no Blender needed. An export that looks fine in Blender can still arrive without its skin, with one merged clip, or with none of its look."""
    with open(path, 'rb') as f: data = f.read()
    if data[:4] == b'glTF':
        n = struct.unpack('<I', data[12:16])[0]; doc = _json.loads(data[20:20 + n])
        blob = data[20 + n + 8:] if len(data) > 20 + n + 8 else b''
    else: doc = _json.loads(data)
    acc = doc.get('accessors', []); nodes = doc.get('nodes', []); views = doc.get('bufferViews', [])
    if data[:4] != b'glTF': blob = b''

    out = {'meshes': len(doc.get('meshes', [])), 'skins': len(doc.get('skins', [])), 'joints': sum(len(s.get('joints', [])) for s in doc.get('skins', [])), 'animations': {}, 'starts': {}, 'closed': {}, 'shape_keys': 0, 'roots': 0, 'influences': 0, 'notes': []}
    for a in doc.get('animations', []):
        ends = [acc[s['input']].get('max', [0])[0] for s in a.get('samplers', [])]; begins = [acc[s['input']].get('min', [0])[0] for s in a.get('samplers', [])]
        out['animations'][a.get('name', '')] = round(max(ends, default=0), 4); out['starts'][a.get('name', '')] = round(min(begins, default=0), 4)
        same = True                                         # does the clip end on the pose it starts with? A loop must; a wave need not
        for smp in a.get('samplers', []):
            e = _ends(acc, views, blob, smp['output']) if smp.get('interpolation', 'LINEAR') != 'CUBICSPLINE' else None
            if e and min(max(abs(x - y) for x, y in zip(*e)), max(abs(x + y) for x, y in zip(*e)) if len(e[0]) == 4 else 9) > 2e-3: same = False
        out['closed'][a.get('name', '')] = None if any(_packed(acc, views, smp['output']) for smp in a.get('samplers', [])) else same
    parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
    for sk in doc.get('skins', []):
        J = set(sk.get('joints', [])); out['roots'] += sum(parent.get(j) not in J for j in J)
    for m in doc.get('meshes', []):
        for p in m.get('primitives', []):
            sets = [k for k in p.get('attributes', {}) if k.startswith('JOINTS_')]; out['influences'] = max(out['influences'], 4 * len(sets))
            out['shape_keys'] = max(out['shape_keys'], len(p.get('targets', [])))
    import leaving
    used = {p.get('material') for m in doc.get('meshes', []) for p in m.get('primitives', [])}
    out['materials'] = {m.get('name', f'material {i}'): leaving.arrives(m) for i, m in enumerate(doc.get('materials', [])) if i in used}
    for i, m in enumerate(doc.get('materials', [])):                 # plain white is no loss when the points carry the colour, or white is meant
        name = m.get('name', f'material {i}'); parts = [p for x in doc.get('meshes', []) for p in x.get('primitives', []) if p.get('material') == i]
        if out['materials'].get(name) == 'blank' and (name in white or parts and all('COLOR_0' in p.get('attributes', {}) for p in parts)): out['materials'][name] = 'colour'
    out['required'] = list(doc.get('extensionsRequired', []))
    out['lights'] = [leaving.light(l.get('type'), l.get('intensity', 1.0)) for l in doc.get('extensions', {}).get('KHR_lights_punctual', {}).get('lights', [])]
    mats = doc.get('materials', []); parts = [p for m in doc.get('meshes', []) for p in m.get('primitives', []) if p.get('material') is not None and p['material'] < len(mats)]
    unmapped = sorted({mats[p['material']].get('name', f'material {p["material"]}') for p in parts if leaving.no_uv(mats[p['material']], p.get('attributes', {}))})
    N = out['notes']; N += leaving.file_notes(out['materials'], out['required'], out['lights'], unmapped)
    if halves:
        there = {nodes[j].get('name') for sk in doc.get('skins', []) for j in sk.get('joints', [])}
        loose = sorted(h for h, l in halves.items() if l is None)
        if loose: N.append(must(f'the half-turn bone {", ".join(loose[:4])} follows no bone: its constraint is gone, and the joint thins', 'Call motion.hinge again before the export'))
        gone = sorted({x for h, l in halves.items() for x in (h, l) if x and x not in there})
        if gone: N.append(must(f'the half-turn bone {", ".join(gone[:4])} is not among the joints of the file: the skin it holds has nothing to follow', 'Export the whole rig, with motion.export_gltf'))
        takes = _turned(acc, views, blob, doc, nodes)
        N += _unkeyed({h: l for h, l in halves.items() if h in there and l}, takes, CURE)
        if any(v is None for t in takes.values() for v in t.values()): N.append(note('the keys are compressed in this file, so whether the half-turn bones follow was not read', 'Check on an uncompressed export'))
    if rigged and not out['skins']: N.append(must('no skin in the file: the mesh will not follow the bones', 'Export the armature together with the mesh, with the Armature modifier still on it'))
    if out['skins'] and not out['animations']: N.append(note('no animation in the file', 'push the action to an NLA track or turn on animation export'))
    if out['influences'] > 4: N.append(should(f'points carry up to {out["influences"]} bone influences: many engines read only four'))
    if any(not n for n in out['animations']): N.append(should('an animation has no name', 'name the action, engines list clips by it'))
    auto = [n for n in out['animations'] if _automatic(n)]
    if auto: N.append(should(f'clips still carry Blender\'s automatic names ({", ".join(auto[:4])})', _naming(auto[0])))
    flat = [n for n, t in out['animations'].items() if t - out['starts'][n] < 1e-4]; empty = [n for n in flat if n not in held]; one = [n for n in flat if n in held]
    if empty: N.append(must(f'{", ".join(empty[:4])} has no length: an engine lists the clip and nothing plays', 'Call motion.clip before the poses of each clip, so that its keys go into it, or clip(rig, name, new=False) after them; a pose that is only held needs keys on two frames'))
    if one: N.append(_pose_only(one))
    cut = [n for n, ok in out['closed'].items() if ok is False and 'loop' in n.lower()]
    if cut: N.append(should(f'{", ".join(cut[:4])} is named as a loop but does not end on the pose it starts with: a game clip keeps the repeated pose as its last key (only rendered frames stop one short)'))
    unread = [n for n, ok in out['closed'].items() if ok is None]
    if unread: N.append(note(f'the keys of {", ".join(unread[:4])} are compressed in this file, so whether a clip ends on the pose it starts with was not read', 'Check loops on an uncompressed export'))
    late = {n: t for n, t in out['starts'].items() if t > 1e-4}
    if late: N.append(should(f'clips do not start at time 0 ({", ".join(f"{n} at {t:.3f} s" for n, t in list(late.items())[:4])}): a looping player holds the first pose for that long each time round', 'Export with motion.export_gltf, which slides them to zero'))
    if out['skins'] and out['roots'] > out['skins']: N.append(must(f'the skeleton has {out["roots"]} separate roots in the file', 'give it one root bone, or engines import several skeletons'))
    scaled = [n.get('name', '?') for n in nodes if 'skin' in n and any(abs(x - 1) > 1e-3 for x in n.get('scale', [1, 1, 1]))]
    scaled += [n.get('name', '?') for i, n in enumerate(nodes) if any(i in sk.get('joints', []) for sk in doc.get('skins', [])) is False and any(nodes[c].get('skin') is not None or c in {j for sk in doc.get('skins', []) for j in sk.get('joints', [])} for c in n.get('children', [])) and any(abs(x - 1) > 1e-3 for x in n.get('scale', [1, 1, 1]))]
    if scaled: N.append(must(f'{", ".join(sorted(set(scaled))[:4])} is scaled in the file', 'apply the scale in Blender, or the character arrives the wrong size and physics misbehaves'))
    finding.about(N, os.path.basename(path), 'rig_check.gltf_report'); return out


def fbx_report(path, held=(), halves=None):
    """Read a binary .fbx and say what is really in it: {'meshes': [names], 'bones': [names], 'joints', 'skins', 'influences',
    'animations': [take names], 'lengths': {take: seconds}, 'materials': [names], 'pictures': {name: bytes held inside the file}, 'corners': [face sizes found],
    'shape_keys', 'unit' (centimetres in one file unit: 100 means metres), 'scaled': {node: scale written on it}, 'notes'}.
    It reads the file with the parser of Blender's own FBX add-on and changes nothing in the scene. Blender opens every one of these
    files at the right size and without a scale, so opening it again in Blender proves little: what an engine will see on the
    nodes is in 'unit' and 'scaled'. held: as for gltf_report, with the names of the takes."""
    try: from io_scene_fbx import parse_fbx
    except ImportError: raise RuntimeError('fbx_report needs the FBX add-on that ships with Blender (io_scene_fbx): enable "FBX format" in the preferences')
    changed = f'fbx_report reads the file with the parser inside Blender\'s FBX add-on (io_scene_fbx.parse_fbx), which is not a public interface, and in Blender {bpy.app.version_string} it does not answer as it did in 5.0 to 5.3'
    if not callable(getattr(parse_fbx, 'parse', None)): raise RuntimeError(f'{changed}: it has no parse(). The export itself does not depend on this; check the file in the program it is for')
    if not os.path.exists(path): raise FileNotFoundError(path)
    try: root, _ = parse_fbx.parse(path)
    except Exception as e: raise ValueError(f'{path} could not be read as a binary FBX ({type(e).__name__}: {e}). A text FBX must be saved as binary first')
    try:
        out = _fbx_facts(root, held)
        if halves: out['notes'] += _unkeyed({h: l for h, l in halves.items() if l}, _fbx_turned(root), CURE)
    except (AttributeError, IndexError, KeyError, TypeError) as e: raise RuntimeError(f'{changed} ({type(e).__name__}: {e}). The export itself does not depend on this; check the file in the program it is for')
    finding.about(out['notes'], os.path.basename(path), 'rig_check.fbx_report'); return out


def _fbx_turned(root):
    """{take: {bone: how far it turns, in degrees}}, from the rotation curves in the file, each measured from the bone's rest in the
    file's bind pose, so that a take that only holds a bend is read too (without a bind pose: from its first key in the first take)."""
    import numpy as np
    def kids(e, name): return [c for c in e.elems if c.id == name]
    objs = {e.props[0]: e for o in kids(root, b'Objects') for e in o.elems}
    links = [c.props for con in kids(root, b'Connections') for c in con.elems]
    name = lambda i: objs[i].props[1].split(b'\x00')[0].decode('utf-8', 'replace')
    parent = {l[1]: l[2] for l in links if l[0] == b'OO' and l[1] in objs and objs[l[1]].id in (b'AnimationCurveNode', b'AnimationLayer')}
    bone_of = {l[1]: l[2] for l in links if l[0] == b'OP' and len(l) > 3 and l[3] == b'Lcl Rotation'}
    bind = {}
    for o in kids(root, b'Objects'):
        for pose in (e for e in o.elems if e.id == b'Pose'):
            for n in kids(pose, b'PoseNode'): M = kids(n, b'Matrix')[0].props[0]; bind[kids(n, b'Node')[0].props[0]] = Matrix([[M[4 * c + r] for c in range(4)] for r in range(4)])
    up = {l[1]: l[2] for l in links if l[0] == b'OO' and l[1] in bind and l[2] in bind}
    rest = {i: (bind[up[i]].inverted_safe() @ M).to_quaternion() for i, M in bind.items() if i in up}
    axes = {}
    for l in links:
        if l[0] == b'OP' and l[2] in bone_of and l[1] in objs and objs[l[1]].id == b'AnimationCurve':
            times, values = kids(objs[l[1]], b'KeyTime'), kids(objs[l[1]], b'KeyValueFloat')
            if times and values: axes.setdefault(l[2], {})[l[3]] = (np.array(times[0].props[0], float), np.array(values[0].props[0], float))
    out = {}; first = {}
    for node, got in sorted(axes.items(), key=lambda x: name(parent.get(parent.get(x[0]), x[0]))):
        stack = parent.get(parent.get(node))
        if stack not in objs or bone_of[node] not in objs or len(got) < 3: continue
        bone = name(bone_of[node]); at = np.unique(np.concatenate([t for t, _ in got.values()])); E = np.array([np.interp(at, *got[k]) for k in (b'd|X', b'd|Y', b'd|Z')]).T
        Q = [Euler([math.radians(a) for a in e], 'XYZ').to_quaternion() for e in E]; ref = rest.get(bone_of[node]) or first.setdefault(bone, Q[0])
        out.setdefault(name(stack), {})[bone] = max(math.degrees(2 * math.acos(min(1.0, abs(ref.dot(q))))) for q in Q)
    return out


def _fbx_facts(root, held=()):
    """What fbx_report returns, from the tree the add-on's parser gives. Kept apart so that a parser that has changed its shape
    fails in one place with one message."""
    if not hasattr(root, 'elems') or not any(c.id == b'Objects' for c in root.elems): raise TypeError('the parsed file has no list of objects where one is expected')
    def kids(e, name): return [c for c in e.elems if c.id == name]
    def name(e): return e.props[1].split(b'\x00')[0].decode('utf-8', 'replace') if len(e.props) > 1 and isinstance(e.props[1], bytes) else ''
    def kind(e): return e.props[2].decode() if len(e.props) > 2 and isinstance(e.props[2], bytes) else ''
    def props(e): return {q.props[0].decode(): q.props[4:] for p in kids(e, b'Properties70') for q in p.elems}
    objs = [e for o in kids(root, b'Objects') for e in o.elems]; of = lambda i, k=None: [e for e in objs if e.id == i and (k is None or kind(e) == k)]
    up = {c.props[1]: c.props[2] for con in kids(root, b'Connections') for c in con.elems if c.props[0] == b'OO'}
    out = {'meshes': [name(e) for e in of(b'Model', 'Mesh')], 'bones': [name(e) for e in of(b'Model', 'LimbNode')], 'skins': len(of(b'Deformer', 'Skin')),
           'animations': [name(e) for e in of(b'AnimationStack')], 'materials': [name(e) for e in of(b'Material')], 'pictures': {}, 'corners': [], 'influences': 0,
           'shape_keys': len(of(b'Deformer', 'BlendShapeChannel')), 'scaled': {}, 'notes': []}
    out['joints'] = len(out['bones']); out['lengths'] = {}
    for e in of(b'AnimationStack'):                         # times are counted in 46186158000ths of a second; a value that is not written is 0
        t = props(e); out['lengths'][name(e)] = round((t.get('LocalStop', [0])[0] - t.get('LocalStart', [0])[0]) / 46186158000, 4)
    for v in of(b'Video'): c = kids(v, b'Content'); out['pictures'][name(v)] = len(c[0].props[0]) if c and c[0].props and isinstance(c[0].props[0], bytes) else 0
    sizes = set()
    for g in of(b'Geometry', 'Mesh'):
        n = 0
        for i in (kids(g, b'PolygonVertexIndex') or [None])[0].props[0] if kids(g, b'PolygonVertexIndex') else ():
            n += 1
            if i < 0: sizes.add(n); n = 0
    out['corners'] = sorted(sizes)
    per = {}
    for c in of(b'Deformer', 'Cluster'):
        idx = kids(c, b'Indexes'); wts = kids(c, b'Weights')
        for i, w in zip(idx[0].props[0] if idx else (), wts[0].props[0] if wts else ()):
            if w > 1e-4: per[(up.get(c.props[0]), i)] = per.get((up.get(c.props[0]), i), 0) + 1
    out['influences'] = max(per.values(), default=0)
    gs = kids(root, b'GlobalSettings'); out['unit'] = float(props(gs[0]).get('UnitScaleFactor', [1.0])[0]) if gs else 1.0
    for m in of(b'Model'):
        s = props(m).get('Lcl Scaling')
        if s and any(abs(x - 1) > 1e-3 for x in s[:3]): out['scaled'][name(m)] = tuple(round(x, 4) for x in s[:3])
    N = out['notes']
    if out['scaled']:
        who = ', '.join(f'{k} ({v[0]:g})' for k, v in list(out['scaled'].items())[:4])
        N.append(should(f'{who} carries a scale in the file' + (', and the file counts in centimetres: this is what Blender\'s default "Apply Scalings: All Local" writes. Measured in Godot 4.6: the character stands at its right size, but its rig node arrives with scale 100, so whatever is attached to that node, or reads its scale, is a hundred times off. Export with "FBX Units Scale" (motion.export_fbx does)' if abs(out['unit'] - 1) < 1e-6 and any(abs(v[0] - 100) < 1e-3 for v in out['scaled'].values()) else ': apply the scale in Blender before the export, or it arrives the wrong size and physics misbehaves')))
    empty = [k for k, v in out['pictures'].items() if not v]
    if empty: N.append(should(f'the picture {", ".join(empty[:4])} is named in the file but not inside it: it is found only if the same folders exist on the other computer', 'Save or pack the picture, then export with the pictures embedded (motion.export_fbx does)'))
    if any(c > 3 for c in out['corners']): N.append(should(f'faces with {", ".join(str(c) for c in out["corners"] if c > 3)} corners are in the file: each program cuts them into triangles its own way, so a baked normal map shades wrong on the other side', 'Triangulate at the export (motion.export_fbx does)'))
    ends = [b for b in out['bones'] if b.lower().endswith('_end')]
    if ends: N.append(should(f'{len(ends)} bones named *_end ({", ".join(ends[:3])}): leaf bones the exporter adds at the tip of every chain', 'Turn "Add Leaf Bones" off'))
    if out['bones'] and not out['skins']: N.append(must('bones but no skin in the file: the mesh will not follow them', 'Export the armature together with the mesh, with the Armature modifier still on it'))
    if out['skins'] and not out['animations']: N.append(note('no animation in the file', 'turn on "Bake Animation" with all actions'))
    if out['influences'] > 4: N.append(should(f'points carry up to {out["influences"]} bone influences: many engines read only four'))
    auto = [n for n in out['animations'] if _automatic(n)]
    if auto: N.append(should(f'takes still carry Blender\'s automatic names ({", ".join(auto[:4])})', _naming(auto[0].split('|')[-1])))
    flat = [n for n, t in out['lengths'].items() if t < 1e-4]; short = [n for n in flat if n not in held]; one = [n for n in flat if n in held]
    if short: N.append(must(f'the take {", ".join(short[:4])} has no length: an engine lists the clip and nothing plays', 'Call motion.clip before the poses of each clip, so that its keys go into it, or clip(rig, name, new=False) after them; a pose that is only held needs keys on two frames'))
    if one: N.append(_pose_only(one))
    return out


def every_rig(quiet=False):
    """check() and motion_notes() of every armature in the scene that moves a mesh: [(rig, notes)]. One that moves none gets a note, unless no
    armature moves any: then each is checked, and told so."""
    rigs = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']; bound = [r for r in rigs if skins(r)]; out = []
    if not rigs: return [('', check(None, quiet=quiet))]
    for r in rigs:
        if len(rigs) > 1 and not quiet: print(f'{r.name}:')
        if bound and r not in bound: notes = finding.done([note(f'{r.name} moves no mesh: right for a rig that only drives another one, wrong if it lost its mesh', 'Bind the mesh again (motion.bind) if it should have one')], r.name, 'rig_check.every_rig', quiet)
        else: notes = check(r, quiet=quiet) + motion_notes(r, quiet=quiet)
        out.append((r.name, notes))
    return out


if __name__ == '__main__': finding.command(every_rig)
