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
from mathutils import Vector, Quaternion, Matrix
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
    names = set(B.keys()); lone = sorted(n for n in names if B[n].use_deform and other_side(n) and other_side(n) not in names)
    if lone: notes.append(should(f'side bones without a partner: {", ".join(lone[:8])}. Mirroring of poses and weights needs both .L and .R'))
    unnamed = []
    for b in B:                                             # a mirrored pair that is not named as one
        if other_side(b.name) or abs(b.head_local.x) < 0.02 * size: continue
        m = Vector((-b.head_local.x, b.head_local.y, b.head_local.z)); t = Vector((-b.tail_local.x, b.tail_local.y, b.tail_local.z))
        if any(c is not b and (c.head_local - m).length < 0.01 * size and (c.tail_local - t).length < 0.01 * size for c in B): unnamed.append(b.name)
    if unnamed: notes.append(should(f'mirrored bones not named as a pair: {", ".join(sorted(unnamed)[:8])}', 'End the names in .L and .R (the character\'s own left is +X)'))
    def above(b):                                           # the nearest deforming bone up the chain: what an export of deform bones keeps as parent
        b = b.parent
        while b and not b.use_deform: b = b.parent
        return b
    roots = [b.name for b in B if b.use_deform and above(b) is None]
    if game and len(roots) > 1: notes.append(must(f'{len(roots)} deforming bones have no deforming parent ({", ".join(roots[:6])})', 'give the skeleton one root, which engines expect and which moves the whole character'))
    if hand:
        twisted = []
        for b in B:
            o = other_side(b.name)
            if o in names and b.head_local.x > 0:
                x = b.matrix_local.to_3x3().col[2]; y = B[o].matrix_local.to_3x3().col[2]
                if Vector((-x.x, x.y, x.z)).angle(y, 0) > math.radians(8): twisted.append(b.name)
        if twisted: notes.append(should(f'bone roll differs between the sides: {", ".join(twisted[:8])}', 'Recalculate the roll and symmetrize, or the same rotation bends the two sides differently'))
    for pb in rig.pose.bones:
        for c in pb.constraints:
            if c.type != 'IK': continue
            if c.chain_count == 0: notes.append(should(f'{pb.name}: IK with chain length 0 reaches to the root, so the whole body follows the hand', 'Set it to the number of bones in the limb'))
            chain = [pb] + [p for p in pb.parent_recursive][:max(c.chain_count - 1, 0)]
            way = lambda p: p.bone.tail_local - p.bone.head_local       # both in the armature's own space: Bone.vector is not
            if len(chain) >= 2 and way(chain[0]).angle(way(chain[1]), 0) < math.radians(0.3):
                notes.append(should(f'{pb.name}: the limb is perfectly straight, so IK cannot tell which way it bends', 'Move the joint a little toward the bend in the rest pose'))
            elif hand and c.chain_count >= 2 and c.pole_target is None and c.target is not None: notes.append(note(f'{pb.name}: IK without a pole target, so the knee or elbow turns as it likes'))
    for me in (meshes if meshes is not None else skins(rig)) or []:
        notes += skin_notes(me, rig, game)
    if meshes is None and not skins(rig): notes.append(must('no mesh is bound to this armature with an Armature modifier', 'Bind one with motion.bind or motion.bind_auto'))
    finding.done(notes, rig.name, 'rig_check.check', quiet, f'{rig.name}: rig and skin are sound ({len(B)} bones, {len(skins(rig))} meshes)')
    if json: finding.write(json, notes)
    return notes


def skin_notes(mesh, rig, game=False):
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
    for v in mesh.data.vertices:                            # weight that has leaked to the other side of the body
        x = (M @ v.co).x
        if abs(x) < 0.12 * half: continue
        side = '.L' if x > 0 else '.R'; far = sum(g.weight for g in v.groups if g.group in names and other_side(names[g.group]) and not _is(names[g.group], side))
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
    for name in bones or [b.name for b in rig.data.bones if b.use_deform and b.parent and 'twist' not in b]:      # a twist bone (motion.twist) is never posed by hand
        b = rig.data.bones[name]; d = (b.tail_local - b.head_local).normalized(); rest = b.matrix_local.to_3x3(); found = False
        for words, toward, angle in NATURAL:
            if (roles.get(name) in words) if roles is not None else (natural and any(w in name.lower() for w in words)):
                if toward == 'palm': toward = _palm(rig, b); angle = 30 if 'thumb' in name.lower() or roles and roles[name] == 'thumb' else angle
                axis = d.cross(Vector(toward)); found = True
                if axis.length > 1e-3: out.append((name, (rest.inverted() @ Quaternion(axis.normalized(), math.radians(angle)).to_matrix() @ rest).to_quaternion()))
        if not found: out += [(name, Quaternion(axis, math.radians(sign * degrees))) for axis in ((1, 0, 0), (0, 0, 1)) for sign in (1, -1)]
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


def _normals(me):
    import numpy as np
    n = np.empty(3 * len(me.loops), np.float32); me.corner_normals.foreach_get('vector', n); return n.reshape(-1, 3)


def triangles_kept(me):
    """A copy of a mesh cut into the triangles that Blender draws, with its shape keys and the normals it shows. A baked normal map is made
    with that cut, and .glb holds it. An FBX exporter that cuts the faces itself, and a triangulate modifier, take the other diagonal of many
    quads; the exporter's own cut also loses custom normals, and a modifier that is applied drops shape keys."""
    out = me.copy()
    me.calc_loop_triangles(); want = _normals(me); first = [p.loop_start for p in me.polygons]
    shown = {(p.index, me.loops[i].vertex_index): want[i] for p in me.polygons for i in p.loop_indices}
    through = {}                                             # per quad: how many of its two triangles hold both its first and its third corner
    for t in me.loop_triangles:
        i = t.polygon_index
        if me.polygons[i].loop_total == 4: through[i] = through.get(i, 0) + (first[i] in t.loops and first[i] + 2 in t.loops)
    bm = bmesh.new(); bm.from_mesh(out); bm.normal_update(); was = bm.faces.layers.int.new('face before'); kinds = {'FIXED': [], 'ALTERNATE': []}; many = []
    for i, f in enumerate(bm.faces):
        f[was] = i
        if len(f.verts) == 4: kinds['FIXED' if through.get(i) == 2 else 'ALTERNATE'].append(f)
        elif len(f.verts) > 4: many.append(f)
    for how, faces in kinds.items():
        if faces: bmesh.ops.triangulate(bm, faces=faces, quad_method=how)
    if many: bmesh.ops.triangulate(bm, faces=many, ngon_method='EAR_CLIP')
    bm.to_mesh(out); bm.free()
    face = [0] * len(out.polygons); out.attributes['face before'].data.foreach_get('value', face); out.attributes.remove(out.attributes['face before'])
    keys = [(face[p.index], out.loops[i].vertex_index) for p in out.polygons for i in p.loop_indices]
    if me.has_custom_normals or any(shown[k] @ n < .99995 for k, n in zip(keys, _normals(out))):      # a bent quad cut in two shades another way by itself
        out.normals_split_custom_set([tuple(shown[k]) for k in keys])
    return out


def _applied(o):
    """The modifiers of an object that a file without an armature would hold."""
    return [m for m in o.modifiers if m.show_viewport and m.type != 'ARMATURE']


def _at_rest(o, made):
    """made(the evaluated object), with its armature left out."""
    rigs = [m for m in o.modifiers if m.type == 'ARMATURE' and m.show_viewport]
    for m in rigs: m.show_viewport = False
    try:
        dg = bpy.context.evaluated_depsgraph_get(); dg.update(); return made(o.evaluated_get(dg), dg)
    finally:
        for m in rigs: m.show_viewport = True


@contextlib.contextmanager
def cut_for_fbx(meshes, apply_modifiers):
    """While this is open, the mesh objects hold triangles (triangles_kept), for an FBX export with use_triangles=False. Then they are as they
    were, also when the export fails. apply_modifiers: as the export's use_mesh_modifiers; an object with shape keys keeps them either way.
    Objects that share a mesh go on sharing one, unless their modifiers give each its own."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')       # the exporter does the same
    cut, back, named, made = {}, [], [], []
    try:
        for o in meshes:
            if o.library: continue
            me = o.data; off = _applied(o) if apply_modifiers and not me.shape_keys else []
            if off:
                plain = _at_rest(o, lambda ev, dg: bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg))
                made.append(plain); new = triangles_kept(plain); made.append(new)
            elif me in cut: new = cut[me]
            elif any(len(p.vertices) > 3 for p in me.polygons): new = cut[me] = triangles_kept(me); made.append(new)
            else: continue
            back.append((o, me, off, o.active_shape_key_index, [(s.link, s.material) for s in o.material_slots]))
            o.data = new
            for m in off: m.show_viewport = False
            if not me.library and not any(me == x for x, _ in named):         # the file names the geometry after the mesh
                name = me.name; named.append((me, name)); me.name = name[:50] + ' (kept aside)'; new.name = name
        bpy.context.view_layer.update()
        yield
    finally:
        for o, me, off, active, slots in back:
            o.data = me; o.active_shape_key_index = active
            for s, (link, mat) in zip(o.material_slots, slots):
                s.link = link
                if link == 'OBJECT': s.material = mat
            for m in off: m.show_viewport = True
        for new in made: bpy.data.meshes.remove(new)        # its shape keys go with it
        for me, name in named: me.name = name
        bpy.context.view_layer.update()


# an FBX keeps the numbers of a mesh, or turns them to Y up (the export skill does, for what does not move), and may count them in another unit
_TURNS = (((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((1, 0, 0), (0, 0, 1), (0, -1, 0)))


def _shown(o, apply_modifiers):
    """(points, [(corners as point numbers, their normals)]) of a mesh object as the scene shows it at rest, cut as Blender draws it."""
    import numpy as np
    def read(me):
        me.calc_loop_triangles(); n = _normals(me)
        P = np.empty(3 * len(me.vertices), np.float32); me.vertices.foreach_get('co', P)
        return P.reshape(-1, 3).astype(float), [(tuple(t.vertices), n[list(t.loops)]) for t in me.loop_triangles]
    def evaluated(ev, dg):
        me = ev.to_mesh(preserve_all_data_layers=True, depsgraph=dg)
        try: return read(me)
        finally: ev.to_mesh_clear()
    keys = o.data.shape_keys
    if not keys: return _at_rest(o, evaluated) if apply_modifiers or not _applied(o) else read(o.data)
    was = (o.show_only_shape_key, o.active_shape_key_index); o.show_only_shape_key = True; o.active_shape_key_index = 0     # the file holds the basis
    try:
        got = _at_rest(o, evaluated)
        return got if len(got[0]) == len(o.data.vertices) else read(o.data)      # modifiers that change the points are not written with shape keys
    finally: o.show_only_shape_key, o.active_shape_key_index = was


def normals_apart(path, meshes, apply_modifiers=True, most=5.0):
    """Read the normals of a written .fbx and compare them, corner by corner, with those of the mesh objects in the scene (at rest, the basis
    shape). Findings: corners that differ by more than `most` degrees (must fix), with the largest angle and its place, and triangles cut
    otherwise than Blender draws them. [] when the file shades as the scene does. apply_modifiers: as the export had it."""
    import numpy as np
    from io_scene_fbx import parse_fbx
    root, _ = parse_fbx.parse(path)
    def kids(e, name): return [c for c in e.elems if c.id == name]
    def text(x): return x.split(b'\x00')[0].decode('utf-8', 'replace')
    def one(e, name): return kids(e, name)[0].props[0]
    objs = {e.props[0]: e for g in kids(root, b'Objects') for e in g.elems}
    geometry = {}
    for c in (c for g in kids(root, b'Connections') for c in g.elems if c.props[0] == b'OO'):
        a, b = objs.get(c.props[1]), objs.get(c.props[2])
        if a is not None and b is not None and a.id == b'Geometry' and b.id == b'Model': geometry[text(b.props[1])] = a
    out = []
    for o in meshes:
        g = geometry.get(o.name)
        if o.type != 'MESH' or not o.data.polygons: continue
        if g is None or not kids(g, b'LayerElementNormal'): out.append(should(f'{o.name}: its normals are not in the file, or not under its name: they were not compared')); continue
        points, tris = _shown(o, apply_modifiers)
        written = np.array(one(g, b'Vertices'), float).reshape(-1, 3)
        turn = None
        if len(written) == len(points):
            there = written - written.mean(0); size = np.abs(there).max() or 1.0
            for T in (np.array(t, float) for t in _TURNS):
                here = (points - points.mean(0)) @ T.T; scale = (here * there).sum() / max((here * here).sum(), 1e-30)
                if scale > 0 and np.abs(there - scale * here).max() < 1e-4 * size: turn = T; break
        if turn is None: out.append(should(f'{o.name}: the points in the file are not those of the scene, so its normals were not compared')); continue
        layer = kids(g, b'LayerElementNormal')[0]
        mapping = one(layer, b'MappingInformationType'); N = np.array(one(layer, b'Normals'), float).reshape(-1, 3)
        index = one(layer, b'NormalsIndex') if one(layer, b'ReferenceInformationType') == b'IndexToDirect' else None
        scene, at_point = {}, {}
        for corners, normals in tris:
            here = dict(zip(corners, normals @ turn.T)); scene.setdefault(tuple(sorted(corners)), []).append(here)
            for a, n in here.items(): at_point.setdefault(a, []).append((set(corners), n))
        face, i, p, other, angles, places = [], 0, 0, 0, [], []
        for v in one(g, b'PolygonVertexIndex'):
            face.append((v if v >= 0 else -v - 1, i)); i += 1
            if v >= 0: continue
            whole = {a for a, _ in face}; found = scene.get(tuple(sorted(whole)))
            if found is None and len(face) == 3: other += 1
            for a, at in face:
                like = [f[a] for f in found] if found else [n for t, n in at_point.get(a, ()) if t <= whole] or [n for _, n in at_point.get(a, ())]     # a face that is cut otherwise, or not at all
                like = [f for f in like if np.linalg.norm(f) > .5]          # faces folded onto each other leave no normal to compare with
                if not like: continue
                k = at if mapping == b'ByPolygonVertex' else a if mapping in (b'ByVertice', b'ByVertex') else p if mapping == b'ByPolygon' else 0
                n = N[index[k] if index is not None else k]; n = n / (np.linalg.norm(n) or 1.0)
                angles.append(min(math.degrees(math.acos(max(-1.0, min(1.0, float(n @ f / (np.linalg.norm(f) or 1.0)))))) for f in like)); places.append(a)
            face, p = [], p + 1
        bad = sum(x > most for x in angles)
        if bad:
            worst = max(range(len(angles)), key=angles.__getitem__); at = o.matrix_world @ Vector(points[places[worst]])
            out.append(must(f'{o.name}: {bad} of {len(angles)} corners have another normal in the file than in the scene, by up to {angles[worst]:.0f} degrees (worst at {at.x:.3g}, {at.y:.3g}, {at.z:.3g}): it is shaded otherwise than here',
                            'Export with motion.export_fbx or export.prop, which keep them' + (', and apply the modifiers that change normals: none is written beside shape keys' if o.data.shape_keys and _applied(o) else '')))
        if other: out.append(should(f'{o.name}: {other} faces in the file are not among the triangles that Blender draws: a baked normal map shades wrong there', 'Cut them as drawn (motion.export_fbx does)'))
    return finding.about(out, os.path.basename(path), 'rig_check.normals_apart')


def gltf_report(path, held=(), rigged=True, white=()):
    """Read a .glb or .gltf and say what is really in it: {'meshes', 'skins', 'joints', 'animations': {name: seconds}, 'starts': {name: seconds}, 'closed': {name: ends on its first pose, or None when the keys are compressed and cannot be read},
    'shape_keys', 'roots', 'influences', 'materials': {name: how it arrives}, 'required': [extensions a viewer must have], 'lights': [{type, intensity, unit, and for a sun w_per_m2 and lm_per_w}], 'notes'}.
    A material arrives as 'pictures' (it has textures), 'colour' (plain values), 'unlit', 'glow' (a colour as emission on a black base),
    'white glow' (what is left of a cel material) or 'blank' (plain white, what is left of a procedural one): leaving.arrives, the
    detector that material_check and cel_check.leaving use before the export. A sun's intensity is in lux, Blender's W/m2 times 683.
    held: clips known to hold one pose on one key, which motion.export_gltf looks up; without it a clip with no length counts as empty.
    rigged=False: the file is a prop or a scene, and having no skin is right. white: names of materials that really are plain white.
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


def fbx_report(path, held=()):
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
    try: out = _fbx_facts(root, held)
    except (AttributeError, IndexError, KeyError, TypeError) as e: raise RuntimeError(f'{changed} ({type(e).__name__}: {e}). The export itself does not depend on this; check the file in the program it is for')
    finding.about(out['notes'], os.path.basename(path), 'rig_check.fbx_report'); return out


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
