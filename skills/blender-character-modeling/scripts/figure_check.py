"""Find what makes a character fall apart later, while it is still cheap to fix: before the rig, before the clothes, before the render.

    import figure_check as fc
    fc.check(body, clothes=[shirt])                   # everything below in one call, on a figure.body() or any mesh plus its bones
    fc.skeleton(body.bones)                           # the bone list BEFORE a rig is built: straight limbs, sides, roots, lengths
    fc.stance([body.mesh, head.mesh])                 # floating above or sunk into the ground, standing off centre
    fc.sides(body.mesh)                               # the share of the mesh whose left and right halves match
    fc.through(shirt, body.mesh)                      # how much of a garment lies under the skin
    fc.inside(body.mesh, body.joints)                 # joints that are not inside the flesh they should bend
    fc.proportions(body.bones, head=body.head_size)   # height in heads, leg and arm share, and what looks wrong for that build
    fc.parted(body.mesh, body.joints)                 # legs fused into one skin, which no weights can part
    fc.anatomy(body)                                  # joint heights, limb lengths, breadths and side profile against measured people
    fc.face(head, parts, age='elder')                 # a head torn by its controls, drawn things off the skin or in each other, and its age
    fc.by_age(body, 2)                                # a figure that is meant to be young: is it a small adult? (only where a limit holds)
    fc.loops(body.mesh, body.bones)                   # rings of edges round each joint: what a bend folds along
    fc.fit(light.mesh, body.mesh, body.head_size)     # how closely a light skin from figure.retopo follows the body
    fc.face_shade([head.mesh], 'game')                # edited normals that fail under a sun that moves
    fc.mouth_fan([head.mesh])                         # triangles meeting at one point at the mouth, normals not edited

Each note names the fault and the cure. What each looks like later is in references/pitfalls.md.
"""
import contextlib, math, numbers, re
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'figure_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import finding, mesh_check
from finding import must, note, should

SIDES = (('.L', '.R'), ('.l', '.r'), ('_L', '_R'), ('_l', '_r'), ('Left', 'Right'))


def other_side(name):
    for a, b in SIDES:
        for x, y in ((a, b), (b, a)):
            if name.endswith(x): return name[:-len(x)] + y
    return None


def _say(quiet, notes, good, name, check): return finding.done(notes, name, 'figure_check.' + check, quiet, good)


def skeleton(bones, quiet=False):
    """bones: {name: (head, tail, parent)} as figure.body().bones and motion.rig take it. Checks what a rig cannot repair afterwards."""
    notes = []; B = {k: (Vector(h), Vector(t), p) for k, (h, t, p) in bones.items()}
    if not B: return _say(quiet, [must('no bones', 'Pass the bones of figure.body or a dictionary of them')], '', '', 'skeleton')
    size = max(max(max(h.z, t.z) for h, t, _ in B.values()) - min(min(h.z, t.z) for h, t, _ in B.values()), 1e-6)
    seen = set()
    for n, (h, t, p) in B.items():
        if p is not None and p not in seen: notes.append(must(f'{n} names its parent {p} before {p} is listed' if p in B else f'{n} names a parent that does not exist: {p}', 'List parents first' if p in B else 'Add that bone, or correct the name'))
        seen.add(n)
    roots = [n for n, (_, _, p) in B.items() if p is None]
    if len(roots) > 1: notes.append(must(f'{len(roots)} bones have no parent ({", ".join(roots[:6])})', 'give the skeleton one root, so one bone moves the whole character and engines accept it'))
    short = [n for n, (h, t, _) in B.items() if (t - h).length < 1e-4 * size]
    if short: notes.append(must(f'bones with no length: {", ".join(short[:6])}. Blender deletes them, and everything parented to them is lost', 'Move the tail of each away from its head'))
    lone = sorted(n for n in B if other_side(n) and other_side(n) not in B)
    if lone: notes.append(should(f'side bones without a partner: {", ".join(lone[:8])}. Mirroring of poses and weights needs both .L and .R'))
    wrong = sorted(n for n, (h, t, _) in B.items() if n.endswith(('.L', '_L', 'Left')) and (h.x + t.x) < -0.02 * size)
    if wrong: notes.append(must(f'{", ".join(wrong[:6])} lie on -X. The character\'s own left is +X when it faces -Y (toward the front view)', 'swap the names, or pose mirroring and engine retargeting work backwards'))
    crooked = []
    for n, (h, t, _) in B.items():
        o = other_side(n)
        if o in B and h.x > 0:
            oh, ot, _ = B[o]
            if (Vector((-h.x, h.y, h.z)) - oh).length > 0.01 * size or (Vector((-t.x, t.y, t.z)) - ot).length > 0.01 * size: crooked.append(n)
    if crooked: notes.append(should(f'left and right do not mirror each other: {", ".join(crooked[:6])}', 'Build one side and mirror it, or the same pose bends the two sides differently'))
    off = sorted(n for n, (h, t, _) in B.items() if not other_side(n) and max(abs(h.x), abs(t.x)) > 0.01 * size and any(k for k in B if other_side(k)))
    if off: notes.append(should(f'{", ".join(off[:6])} carry no side in the name but sit off the centre line', 'name them .L or .R, or move them onto x = 0'))
    child = {}
    for n, (_, _, p) in B.items(): child.setdefault(p, []).append(n)
    straight = []
    for n, (h, t, p) in B.items():                          # two-bone limbs: the middle joint must sit off the line, or IK cannot choose a direction
        if p in B and any(w in n.lower() for w in ('shin', 'forearm', 'calf', 'lower')):
            a, b = (B[p][1] - B[p][0]).normalized(), (t - h).normalized()
            if a.angle(b, 0) < math.radians(0.5): straight.append(f'{p} and {n}')
    if straight: notes.append(should(f'perfectly straight limbs: {"; ".join(straight[:4])}', 'Move the knee a little forward and the elbow a little back: IK needs the hint, and a straight limb also looks stiff'))
    gap = sorted(n for n, (h, t, p) in B.items() if p in B and B[p][2] is not None and (h - B[p][1]).length > 0.25 * size)
    if gap: notes.append(should(f'{", ".join(gap[:6])} start far from the end of their parent', 'check the points were not swapped'))
    return _say(quiet, notes, f'skeleton is sound ({len(B)} bones)', '', 'skeleton')


def _points(objects, skin_only=False):
    """World points of the objects as they look now (posed, modifiers on). skin_only: without Solidify, so only the outer layer is measured."""
    off = [m for o in objects for m in o.modifiers if skin_only and m.type == 'SOLIDIFY' and m.show_viewport]
    for m in off: m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); pts = []
    for o in objects:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); M = o.matrix_world; step = max(1, len(me.vertices) // 20000)
        pts += [M @ me.vertices[i].co for i in range(0, len(me.vertices), step)]; ev.to_mesh_clear()
    for m in off: m.show_viewport = True
    return pts


def stance(objects, ground=0.0, quiet=False):
    """Does the figure stand on the ground, upright and on the centre line?"""
    bpy.context.view_layer.update(); pts = _points(objects); notes = []
    if not pts: return _say(quiet, [must('nothing to measure', 'Pass the meshes of the figure')], '', '', 'stance')
    lo, hi = min(p.z for p in pts), max(p.z for p in pts); h = max(hi - lo, 1e-6)
    if lo - ground > 0.01 * h: notes.append(should(f'the figure floats {lo - ground:.3f} m above the ground', 'lower it, or shadows and contact give it away at once'))
    if ground - lo > 0.01 * h: notes.append(should(f'the figure is sunk {ground - lo:.3f} m into the ground', f'raise it so the soles rest on z = {ground:g}'))
    cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2
    if abs(cx) > 0.02 * h: notes.append(should(f'the figure stands {cx:+.3f} m off the centre line', 'keep it on x = 0 so mirror tools and the rig\'s .L and .R work'))
    wide, deep = max(p.x for p in pts) - min(p.x for p in pts), max(p.y for p in pts) - min(p.y for p in pts)
    if h < max(wide, deep) * 0.5: notes.append(should('the figure is wider than it is tall: is it lying down, or is Y up instead of Z?', 'Stand it up along Z, unless it is a long, low creature'))
    return _say(quiet, notes, f'stands on the ground, {h:.2f} m tall', '', 'stance')


def sides(mesh, tolerance=None, quiet=False):
    """The share of points that have a partner mirrored across x = 0. 1.0 is a perfectly symmetric mesh. Returns {'share', 'notes'}."""
    bpy.context.view_layer.update(); M = mesh.matrix_world; P = [M @ v.co for v in mesh.data.vertices]
    if not P: return {'share': 1.0, 'notes': []}
    size = max((max(p[i] for p in P) - min(p[i] for p in P)) for i in range(3)); tol = tolerance or 0.004 * size
    tree = KDTree(len(P)); [tree.insert(p, i) for i, p in enumerate(P)]; tree.balance()
    step = max(1, len(P) // 8000); S = P[::step]
    ok = sum(tree.find(Vector((-p.x, p.y, p.z)))[2] <= tol for p in S); share = ok / len(S); notes = []
    if share < 0.97: notes.append(should(f'{mesh.name}: only {share:.0%} of the points match their mirror image', 'If the character is meant to be symmetric, model one half with a Mirror modifier; weights and poses then mirror too'))
    _say(quiet, notes, f'{mesh.name}: {share:.0%} symmetric', mesh.name, 'sides')
    return {'share': share, 'notes': notes}


def _tree(obj):
    ink = [m for m in obj.modifiers if m.type == 'SOLIDIFY' and m.use_flip_normals and m.show_viewport]        # a drawn outline is a shell turned inside out, not skin
    for m in ink: m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); ev = obj.evaluated_get(dg); me = ev.to_mesh(); M = obj.matrix_world
    me.calc_loop_triangles(); t = BVHTree.FromPolygons([M @ v.co for v in me.vertices], [tuple(x.vertices) for x in me.loop_triangles]); ev.to_mesh_clear()
    for m in ink: m.show_viewport = True
    return t


def _within(tree, p):
    """Is point p inside a closed skin? Counts the surfaces a ray crosses; three directions vote, so one grazing ray cannot decide."""
    votes = 0
    for d in (Vector((0.577, 0.577, 0.577)), Vector((-0.301, 0.904, 0.301)), Vector((0.123, -0.492, 0.862))):
        n = 0; o = Vector(p)
        while n < 64:
            hit = tree.ray_cast(o, d)
            if hit[0] is None: break
            n += 1; o = hit[0] + d * 1e-5
        votes += n % 2
    return votes >= 2


def through(garment, body, quiet=False):
    """How much of a garment lies under the skin it should cover. Returns {'share', 'depth' (metres), 'notes'}."""
    bpy.context.view_layer.update(); tree = _tree(body); pts = _points([garment], skin_only=True); deep = 0.0; under = 0
    for p in pts:
        if _within(tree, p):
            under += 1; near = tree.find_nearest(p); deep = max(deep, (near[0] - p).length if near[0] is not None else 0)
    share = under / max(len(pts), 1); notes = []
    if share > 0.02 and deep > 0.0005: notes.append(should(f'{share:.0%} of {garment.name} lies under the skin, up to {deep * 1000:.0f} mm deep: the body will show through', 'Grow the garment with a larger gap, or hide the skin beneath with a Mask modifier'))
    _say(quiet, notes, f'{garment.name}: clear of the skin', garment.name, 'through')
    return {'share': share, 'depth': deep, 'notes': notes}


def inside(mesh, joints, quiet=False):
    """Joints must sit inside the flesh they bend. joints: {name: point}. A joint outside the skin (or a mesh that is not closed) bends badly."""
    bpy.context.view_layer.update(); tree = _tree(mesh)
    out = sorted(n for n, p in joints.items() if not _within(tree, p)); notes = []
    if out: notes.append(must(f'joints outside the skin of {mesh.name}: {", ".join(out[:8])}', 'Move them to the middle of the limb, where a real joint is, or the skin swings round them instead of bending'))
    return _say(quiet, notes, f'{mesh.name}: all {len(joints)} joints lie inside the skin', mesh.name, 'inside')


def parted(mesh, joints, quiet=False):
    """Are the legs two limbs or one? Returns {'joined': how far below the hip joints the skin still crosses the middle, in widths of the hips
    (the distance between the two hip joints), 'notes'}. A crotch sits about a quarter of that width below the joints. Legs joined for more
    than half a width are one skin: no weights can move them apart, and a step tears the strip between them. Short, thick builds fuse this
    way when their legs overlap. joints: {name: point} with hip.L and hip.R; the middle is the plane halfway between them, whichever way the
    figure faces. It looks at legs only: arms fused to the body show in rig_check.stress."""
    import numpy as np
    if 'hip.L' not in joints or 'hip.R' not in joints: return {'joined': 0.0, 'notes': []}
    a, c = np.array(joints['hip.L'], float), np.array(joints['hip.R'], float); across = (a - c) * (1, 1, 0); width = float(np.linalg.norm(across))
    if width < 1e-6: return {'joined': 0.0, 'notes': []}   # hip joints on top of each other: no middle to speak of
    bpy.context.view_layer.update(); M = np.array(mesh.matrix_world); me = mesh.data; n = len(me.vertices)
    P = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', P); P = P.reshape(n, 3) @ M[:3, :3].T + M[:3, 3]
    E = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get('vertices', E); E = E.reshape(-1, 2)
    side = (P - (a + c) / 2) @ (across / width); hip = (a[2] + c[2]) / 2
    low = np.minimum(P[E[:, 0], 2], P[E[:, 1], 2]); over = (side[E[:, 0]] * side[E[:, 1]] <= 0) & (low < hip)
    joined = max(0.0, (hip - float(low[over].min())) / width) if over.any() else 0.0; notes = []
    if joined > 0.5: notes.append(must(f'the legs of {mesh.name} are one skin for {joined:.1f} hip widths below the hip joints (a crotch sits at about a quarter): they cannot move apart, and a step tears the strip between them', 'Model them with a gap between them (figure.body keeps one) before the skins are fused'))
    _say(quiet, notes, f'{mesh.name}: the legs part {joined:.2f} hip widths below the hip joints', mesh.name, 'parted')
    return {'joined': float(joined), 'notes': notes}


LIMBS = {'upperarm': 'upper arm', 'arm': 'upper arm', 'forearm': 'forearm', 'lowerarm': 'forearm', 'thigh': 'thigh', 'upleg': 'thigh', 'upperleg': 'thigh',
         'shin': 'shin', 'calf': 'shin', 'lowerleg': 'shin', 'leg': 'shin'}      # what other rigs call them: Rigify, Mixamo, game engines


def _limbs(rig, parts):
    """The bones of an armature as {name: (head, tail, parent)} in world space, its limb bones under the kit's names. Other bones keep theirs."""
    M = rig.matrix_world; out = {}; first = {}
    for b in rig.data.bones:
        word = mesh_check._bone_word(b.name)
        name = LIMBS[word] + '.' + b.name if word in LIMBS else b.name
        if b.name in out or b.name.split('.')[0] in parts: name = b.name
        if word in LIMBS and mesh_check._second_half(b) and b.parent.name in first:      # Rigify's second half of a limb: the first reaches to its end
            n = first[b.parent.name]; out[n] = (out[n][0], M @ b.tail_local, out[n][2]); name = b.name
        first[b.name] = name
        out[name] = (M @ b.head_local, M @ b.tail_local, b.parent.name if b.parent else None)
    return out


def loops(mesh, bones, parts=('upper arm', 'forearm', 'thigh', 'shin'), quiet=False):
    """How many rings of edges go round each joint? A joint folds cleanly along edges that run round the limb there: three is the usual least,
    one on the joint and one each side. Returns {'rings': {bone: count}, 'notes'}. A ring is a closed chain of edges that lie across the bone
    and go once round it, within three limb radii of the joint at the head of that bone. parts: the bones to look at, by the first word of
    their names. A skin fused by a voxel remesh has rings only where a limb happens to run along an axis; figure.retopo lays them at every
    joint. Bones are world points: a mesh moved away from its bones is reported, not counted. bones: also an armature object, of any rigged mesh:
    limb bones are found by the names Rigify, Mixamo, VRM and game engines give them; if none is, a note says so and nothing is counted."""
    bpy.context.view_layer.update(); M = mesh.matrix_world; me = mesh.data; P = [M @ v.co for v in me.vertices]; rings = {}; notes = []; tree = _tree(mesh)
    if getattr(bones, 'type', None) == 'ARMATURE':
        bones = _limbs(bones, parts)
        if not any(n.split('.')[0] in parts for n in bones):
            notes.append(note(f'no bone of the rig of {mesh.name} is named as a limb, so no joint was checked', 'Pass parts= with the first words of the bones to look at'))
            _say(quiet, notes, '', mesh.name, 'loops'); return {'rings': {}, 'notes': notes}
        few = [f'{"one " * (n == 1)}{p}' for p in parts for n in [sum(b.split('.')[0] == p for b in bones)] if n < 2]
        if few: notes.append(note(f'limbs of the rig of {mesh.name} not known by name, so their joints were not checked: {", ".join(few)}', 'Name the limb bones as a common rig does, or pass parts='))
    out = sorted(name for name, (head, tail, parent) in bones.items() if name.split('.')[0] in parts and not _within(tree, Vector(head).lerp(Vector(tail), .3)))
    if out:                                                 # one bone outside means the count for the others would be of the wrong place too
        notes.append(must(f'{", ".join(out[:8])} does not lie inside {mesh.name}: the mesh was moved, turned or scaled away from its bones, and rings cannot be counted', 'Apply the transform and move the bones with it'))
        _say(quiet, notes, '', mesh.name, 'loops'); return {'rings': {}, 'notes': notes}
    for name, (head, tail, parent) in bones.items():
        if name.split('.')[0] not in parts: continue
        h = Vector(head); a = (Vector(tail) - h).normalized(); u = a.orthogonal().normalized(); w = a.cross(u)
        c = h.lerp(Vector(tail), .3); r = min((p - c).length for p in P); at = {}     # the width of the limb, taken clear of the joint
        for i, p in enumerate(P):
            d = p - h; t = d.dot(a); q = d - a * t
            if abs(t) <= 3 * r and q.length <= 3 * r: at[i] = (t, math.atan2(q.dot(w), q.dot(u)))
        nb = {}
        for e in me.edges:                                  # edges that lie across the bone, with the angle each one turns round it
            i, j = e.vertices
            if i in at and j in at and abs(at[i][0] - at[j][0]) < .6 * (P[i] - P[j]).length:
                turn = (at[j][1] - at[i][1] + math.pi) % (2 * math.pi) - math.pi; nb.setdefault(i, []).append((j, turn)); nb.setdefault(j, []).append((i, -turn))
        seen = {}; n = 0
        for s in nb:                                        # a chain is a ring when walking it comes back a whole turn later
            if s in seen: continue
            seen[s] = 0.0; todo = [s]; closed = False
            while todo:
                i = todo.pop()
                for j, turn in nb[i]:
                    if j not in seen: seen[j] = seen[i] + turn; todo.append(j)
                    elif abs(seen[i] + turn - seen[j]) > math.pi: closed = True
            n += closed
        rings[name] = n
        if n < 3: notes.append(should(f'{n} rings of edges round the joint at the head of {name} on {mesh.name}: it has nothing to fold along, and creases in close-up', 'Lay a skin with loops over it (figure.retopo), or keep this one for stills and soft bends'))
    _say(quiet, notes, f'{mesh.name}: at least {min(rings.values()) if rings else 0} rings of edges round each of {len(rings)} joints', mesh.name, 'loops')
    return {'rings': rings, 'notes': notes}


def fit(light, source, head=None, quiet=False):
    """How well does a light skin follow the skin it was laid over? Returns {'gap': the furthest the two lie apart, in head sizes, measured
    both ways (a part of the source the light skin misses, and a point of the light skin that has left the source), 'mean': how far the
    source lies from the light skin on average, 'folded': faces of the light skin that face into the body, 'notes'}. head: the head size
    (body.head_size); a seventh of the height if not given. Hands with fingers (retopo(fingers=True)) are left out: the source has a mitten there."""
    bpy.context.view_layer.update(); tree = _tree(light); M = source.matrix_world; me = source.data; step = max(1, len(me.vertices) // 6000); L = light.matrix_world
    own = light.data.attributes.get('own weights'); hand = {i for i, x in enumerate(own.data) if x.value} if own else set(); pts = [M @ me.vertices[i].co for i in range(0, len(me.vertices), step)]
    if hand:
        from mathutils.kdtree import KDTree
        k = KDTree(len(light.data.vertices)); [k.insert(L @ v.co, v.index) for v in light.data.vertices]; k.balance(); pts = [p for p in pts if k.find(p)[1] not in hand]
    far = [tree.find_nearest(p)[3] for p in pts]; head = head or (max(p.z for p in pts) - min(p.z for p in pts)) / 7
    back = _tree(source); R = L.to_3x3(); folded = 0; out = max((back.find_nearest(L @ v.co)[3] for v in light.data.vertices if v.index not in hand), default=0.0)
    for p in light.data.polygons:
        if hand and any(i in hand for i in p.vertices): continue
        c = L @ p.center; n = (R @ p.normal).normalized(); hit = back.find_nearest(c)
        if hit[0] is not None and hit[1].dot(n) < -.2: folded += 1
    miss, out, mean = max(far) / head, out / head, sum(far) / len(far) / head; gap = max(miss, out); notes = []
    if miss > .12: notes.append(should(f'{source.name} lies up to {miss:.2f} head sizes from {light.name}: the light skin cuts a corner or misses a part', 'Subdivide once more; thick limbs or arms held away from the A-pose need it'))
    if out > .12: notes.append(should(f'a point of {light.name} lies {out:.2f} head sizes off {source.name}: it was moved after the skin was laid, or the body changed', 'Lay the skin again'))
    if folded: notes.append(should(f'{folded} faces of {light.name} face into the body: rings have crossed each other. Thin limbs, arms close to the body and a coarse source do this', 'Build the body nearer its defaults, or mend those faces by hand'))
    _say(quiet, notes, f'{light.name}: follows {source.name} within {gap:.2f} head sizes, {mean:.3f} on average', light.name, 'fit')
    return {'gap': gap, 'mean': mean, 'folded': folded, 'notes': notes}


# Measured adults, as shares of standing height: the US Army survey ANSUR II (4,082 men, 1,986 women), (mean of men, mean of women).
# This is the one table of reference numbers: the ranges below are checked against it by a test, GIRTH is computed from it, and the
# research audit (research_notes/Anatomy for modelling and rigging/trial/audit.py) reads it. The rows in DERIVED are not survey measures:
# the survey measures the tip of the shoulder (acromion) and a rig needs the centre of the joint under it, so shoulder height is the
# acromion (0.82) taken 0.02 lower (the notes say 0.02 to 0.03), the upper arm is acromion to elbow (0.19) less that drop, and the shoulder
# joints are taken a tenth of the breadth across the acromions (0.237, 0.224) in from each tip. No source gives that last figure.
SURVEY = {'shoulder height': (.800, .800), 'hip height': (.513, .519), 'crotch height': (.482, .480), 'knee height': (.280, .286), 'ankle height': (.042, .039),
          'upper arm': (.172, .172), 'forearm': (.153, .148), 'hand': (.110, .111), 'shoulder to fingertip': (.435, .431), 'thigh': (.233, .233), 'shin': (.238, .248), 'foot': (.154, .151),
          'shoulders apart': (.216, .193), 'widest at the shoulders': (.291, .277), 'chest depth': (.145, .152), 'waist breadth': (.186, .184), 'waist depth': (.135, .131), 'hips apart': (.099, .106),
          'hip breadth': (.197, .217), 'buttock depth': (.140, .143), 'thigh thickness': (.113, .120), 'calf thickness': (.071, .073), 'ankle breadth': (.043, .041)}
DERIVED = ('shoulder height', 'upper arm', 'shoulders apart')
# The ranges a figure is held to: each holds the men's and the women's mean above, with room for an ordinary build (wide where the row is derived).
ADULT = {'shoulder height': (.77, .82), 'hip height': (.50, .54), 'knee height': (.27, .30), 'ankle height': (.035, .047),
         'upper arm': (.16, .18), 'forearm': (.14, .16), 'hand': (.10, .115), 'thigh': (.22, .245), 'shin': (.235, .255), 'foot': (.13, .16),
         'shoulders apart': (.19, .22), 'hips apart': (.095, .12)}
GIRTH = {k: sum(SURVEY[k]) / 2 for k in ('chest depth', 'waist breadth', 'waist depth', 'thigh thickness', 'calf thickness')}      # the mean of both; only a floor is held: a fifth under
ADULT_FROM = 6.4        # heads, as measured: figures of six and a half heads and more are held to the adult ranges of joints and lengths
BUILD_FROM = 4.9        # figures of five heads and more are held to a person's thickness and side view. Below that the convention is a toy's
# What the kit's own preset of each age builds, measured on its mesh: years: (hip joint height, arm from shoulder joint to fingertip,
# shoulder joints apart, hip breadth, thigh thickness, chest depth over waist depth), all but the last over the height. Between two
# ages a value is read off a straight line, as figure.body reads its table. Nothing here is a measured child: a test holds these to the
# builds. 18 is the adult.
CHILD_SHAPE = {1: (.400, .419, .203, .2279, .1231, .939), 2: (.449, .422, .191, .2077, .1075, .955), 3: (.460, .425, .185, .1926, .0991, .967), 5: (.487, .437, .181, .1773, .0906, 1.009),
               8: (.504, .439, .189, .1770, .0914, 1.069), 12: (.510, .441, .194, .1868, .0945, 1.099), 15: (.507, .441, .194, .1893, .0948, 1.085),
               18: (.509, .441, .206, .2064, .1008, 1.077)}
SHAPE_NAMES = ('hip height', 'arm', 'shoulders apart', 'hip breadth', 'thigh thickness', 'chest over waist')


def _child_shape(years):
    """What the preset of an age from 1 to under 18 builds ({name: value}), or None outside those ages."""
    if years is None or not 1 <= years < 18: return None
    knots = sorted(CHILD_SHAPE)
    for a, c in zip(knots, knots[1:]):
        if years <= c: t = (years - a) / (c - a); return {k: x + (y - x) * t for k, x, y in zip(SHAPE_NAMES, CHILD_SHAPE[a], CHILD_SHAPE[c])}


# How far from the preset of its age a child's body may be before it is said. Legs only when shorter: long legs are by_age()'s matter,
# and real children's vary too much past 2 years for a limit. Thickness only when thinner: a heavy build is a build.
CHILD_RANGE = {'hip height': (.92, None), 'arm': (.90, 1.10), 'shoulders apart': (.83, 1.17), 'hip breadth': (.85, 1.17), 'thigh thickness': (.80, None)}
CHILD_WORDS = {'hip height': 'the hip joint (the length of the legs)', 'arm': 'the arm from shoulder joint to fingertip', 'shoulders apart': 'the width between the shoulder joints',
               'hip breadth': 'the breadth of the hips', 'thigh thickness': 'the thickness of the thigh'}
STYLE_HEADS = .4        # heads: further from the age's own head count than this, a child is a style of its own and is not compared


def _within(tree, p):
    """Inside a closed skin: most of three rays cross it an odd number of times."""
    odd = 0
    for d in (Vector((.577, .577, .577)), Vector((-.301, .904, .301)), Vector((.123, -.492, .862))):
        n = 0; o = Vector(p)
        while n < 64:
            hit = tree.ray_cast(o, d)[0]
            if hit is None: break
            n += 1; o = hit + d * 1e-5
        odd += n % 2
    return odd >= 2


def _adrift(tree, J):
    """The joints that do not sit in this skin: outside it, or pressed against one side of their limb. A body moved, turned or scaled
    without its joints is found this way, and so are joints that belong to another figure."""
    out = []
    for k in ('elbow.L', 'elbow.R', 'knee.L', 'knee.R', 'hip.L', 'shoulder.L'):
        if k not in J: continue
        p = Vector(J[k].tolist())
        if not _within(tree, p): out.append(k); continue
        if k.startswith(('elbow', 'knee')):                 # in the middle of a limb the skin is about as far on one side as on the other
            near = tree.find_nearest(p); away = p - near[0]
            if away.length > 1e-9:
                far = tree.ray_cast(p, away.normalized())[3]
                if far is not None and near[3] < .15 * far: out.append(k)
    return out


def anatomy(body, adult=None, quiet=False, age=None):
    """Does this figure have a person's joints, lengths and thickness? Measures a finished figure against measured people. body: anything
    with .mesh and .joints under the kit's names (shoulder.L, elbow.L, wrist.L, hand.L, hip.L, knee.L, ankle.L, and toe.L if it has one),
    in world space, standing upright and facing -Y. The height runs from the lowest point of the skin to the crown: the top of .bones, or
    .neck_top + .head_size on a kit body, or the top of the mesh when it has a head. Returns {'height', 'heads', 'adult' and 'build': whether
    the adult ranges and the rules of a person's build were applied, 'measures': every measure as a share of the height, 'off': how far each lies outside the adult range (0 inside it,
    -0.1 for a tenth under), 'notes'}.

    Checked on any build, chibi included: the forearm no longer than the upper arm, thigh and shin of like length, a foot long enough to
    stand on, shoulders wider than hips at the joints, a heel behind the ankle, and two things a round tube lacks: a calf thicker than the
    ankle and ribs wider than they are deep. From five heads up, a person's build as well: a floor on thickness a fifth under the mean of
    measured adults (GIRTH; there is no ceiling, so a heavy build passes), a seat behind the small of the back and a chest deeper than the
    waist. From six and a half heads up, the joint heights, lengths and distances of measured adults (ADULT): a six-head figure has a
    larger head than a person and its shoulders and hips sit lower for it, so it is not held to them. adult=True holds any figure to all
    of it, adult=False to the first group only, for a figure that is stylised on purpose. age: years, what the figure is meant to be (a body
    from figure.body(age=) carries its own); under 18 a floor that the kit's own child of that age does not reach is lowered to just
    under it, and unless adult is given the body is compared with that child (CHILD_RANGE). 'off' is filled either way.

    What it does not do: it measures a few sections, not the whole outline, so it cannot tell a well-shaped trunk or arm from a crude one
    that has these few things; muscles, the taper of the arms and the face are not looked at. It refuses, with a note, a figure whose
    joints do not sit in its skin (moved, turned or scaled after it was built) or whose height it cannot know (a body that ends at the neck
    with no head size), rather than measure it wrongly. A body from figure.body or figure.retopo knows where it was built (.placed), so a
    move of its object is found at any distance. On any other figure, or when points were moved inside the mesh, only a shift large enough
    to put a joint outside the skin or against it is found: about 3 % of the height."""
    import numpy as np
    none = lambda why: {'height': None, 'heads': None, 'adult': False, 'build': False, 'measures': {}, 'off': {}, 'notes': _say(quiet, [note('no anatomy check: ' + why)], '', getattr(getattr(body, 'mesh', None), 'name', ''), 'anatomy')}
    mesh = getattr(body, 'mesh', None); J = {k: np.array(v, float) for k, v in (getattr(body, 'joints', None) or {}).items()}
    from figure import age_of
    years = getattr(body, 'age', None) if age is None else age
    if isinstance(years, str): years = age_of(years)['years']
    young = _child_shape(years)
    if mesh is None or not len(mesh.data.vertices): return none('the figure has no skin to measure')
    need = [k + '.L' for k in ('shoulder', 'elbow', 'wrist', 'hand', 'hip', 'knee', 'ankle')] + ['hip.R', 'shoulder.R']; name = mesh.name
    if any(k not in J for k in need): return none(f'joints named {", ".join(k for k in need if k not in J)} are missing on {name}')
    bpy.context.view_layer.update(); M = np.array(mesh.matrix_world); n = len(mesh.data.vertices)
    P = np.empty(n * 3, np.float32); mesh.data.vertices.foreach_get('co', P); P = P.reshape(n, 3).astype(float) @ M[:3, :3].T + M[:3, 3]
    placed = getattr(body, 'placed', None)                  # a kit body knows where it was built: a skin moved since, by any distance, must have taken its joints along
    if placed is not None and 'hips' in J:
        T = mesh.matrix_world @ placed[0].inverted(); was = Vector(J['hips']) - placed[1]; gap = (Vector(J['hips']) - T @ placed[1]).length; size = max(float(np.ptp(P[:, 2])), 1e-6)
        if max(abs(T[i][j] - (i == j)) for i in range(4) for j in range(4)) > 1e-6 and gap > 1e-4 * size:
            return none(f'the skin of {name} was moved, turned or scaled as an object since it was built ({gap * 100:.1f} cm at the hips) and its joints were {"not" if was.length < 1e-4 * size else "not moved the same way"}. Apply the transform and move .joints and .bones with it, or build the body where it should stand')
    if len(mesh.data.polygons):
        adrift = _adrift(_tree(mesh), J)
        if adrift: return none(f'the joints of {name} do not sit in its skin ({", ".join(adrift)}). It was moved, turned or scaled after it was built, or the joints are another figure\'s: apply the transform and move the joints with it, or build the body again')
    low = float(P[:, 2].min()); bones = getattr(body, 'bones', None); hd = getattr(body, 'head_size', None); neck = getattr(body, 'neck_top', None)
    top = max([float(P[:, 2].max())] + ([max(max(Vector(h).z, Vector(t).z) for h, t, _ in bones.values())] if bones else []) + ([float(neck) + .98 * hd] if neck is not None and hd else []))
    H = max(top - low, 1e-6) + getattr(body, 'stooped', 0)       # a stooped figure is held against the height it stands to when upright
    if (top - J['shoulder.L'][2]) / H < .15:                # a crown is a fifth of the height above the shoulder joint on an adult, more on anything smaller
        return none(f'{name} ends at the neck and nothing says where its crown is, so its height is not known. Give the body .head_size and .neck_top, or .bones with a head bone, or measure it with its head joined on')
    P = (P - (0, 0, low)) / H; J = {k: (v - (0, 0, low)) / H for k, v in J.items()}; heads = H / hd if hd else None
    L = lambda a, c: float(np.linalg.norm(J[a] - J[c])); span = lambda q, axis: float(np.ptp(q[:, axis])) if len(q) else 0.0
    E = np.empty(len(mesh.data.edges) * 2, np.int32); mesh.data.edges.foreach_get('vertices', E); E = E.reshape(-1, 2); Za, Zc = P[E[:, 0], 2], P[E[:, 1], 2]
    def level(z):                                           # where the skin crosses a height: on its edges, so a coarse mesh is measured as well as a fine one
        k = (Za - z) * (Zc - z) <= 0; a, c = P[E[k, 0]], P[E[k, 1]]; t = ((z - a[:, 2]) / np.where(np.abs(c[:, 2] - a[:, 2]) < 1e-12, 1, c[:, 2] - a[:, 2]))[:, None]
        return a + (c - a) * np.clip(t, 0, 1)
    hx, sx = abs(J['hip.L'][0] - J['hip.R'][0]), abs(J['shoulder.L'][0] - J['shoulder.R'][0]); mid = (J['hip.L'][0] + J['hip.R'][0]) / 2; side = 1 if J['hip.L'][0] > mid else -1
    leg = lambda q: q[((q[:, 0] - mid) * side > .004) & ((q[:, 0] - mid) * side < hx / 2 + .12)]        # the left leg alone
    core = lambda q: q[np.abs(q[:, 0] - mid) < sx / 2 + .01]                                             # the trunk without the arms
    hip, knee, ankle, sh = J['hip.L'][2], J['knee.L'][2], J['ankle.L'][2], J['shoulder.L'][2]
    foot = leg(np.concatenate([P[P[:, 2] < ankle + .01], level(ankle * .5)])); m = {'shoulder height': sh, 'hip height': hip, 'knee height': knee, 'ankle height': ankle,
        'upper arm': L('shoulder.L', 'elbow.L'), 'forearm': L('elbow.L', 'wrist.L'), 'hand': L('wrist.L', 'hand.L'), 'thigh': L('hip.L', 'knee.L'), 'shin': L('knee.L', 'ankle.L'),
        'foot': span(foot, 1), 'shoulders apart': sx, 'hips apart': hx}
    waist = min(((span(core(level(z)), 0), z) for z in np.linspace(hip + .25 * (sh - hip), hip + .55 * (sh - hip), 9)), key=lambda t: t[0])
    chest = core(level(hip + .78 * (sh - hip))); chest = chest[np.abs(chest[:, 0] - mid) < .05]
    thick = lambda z: (span(leg(level(z)), 0) + span(leg(level(z)), 1)) / 2
    # Thickness of thigh and calf: the thickest of several sections (mean of breadth and depth). A single section at mid thigh reads lower.
    m.update({'chest depth': span(chest, 1), 'waist breadth': waist[0], 'waist depth': span(core(level(waist[1])), 1),
              'thigh thickness': max(thick(z) for z in np.linspace(knee + .55 * (hip - knee), knee + .8 * (hip - knee), 5)),
              'calf thickness': max(thick(z) for z in np.linspace(ankle + .5 * (knee - ankle), ankle + .85 * (knee - ankle), 6))})
    seat = np.concatenate([level(hip + d) for d in (-.02, -.01, 0, .01, .02)]); seat = seat[np.abs(seat[:, 0] - mid) < hx / 2 + .06]
    ribs = level(hip + .70 * (sh - hip)); ribs = ribs[np.abs(ribs[:, 0] - mid) < sx / 2 + .04]; at_waist = core(level(waist[1]))
    back = lambda q: float(q[:, 1].max()) if len(q) else 0.0; ratio = lambda a, c: a / max(c, 1e-6)
    def across(z):                                          # the hips at one height: out from the middle until there is a gap, which is where the arm begins
        edge = 0.0
        for x in np.sort(np.abs(level(z)[:, 0] - mid)):
            if x - edge > .015: break
            edge = x
        return 2 * float(edge)
    m['hip breadth'] = max(across(hip + d) for d in (0, .0125, .025, .0375, .05))
    m['heel behind the ankle'] = float(foot[:, 1].max() - J['ankle.L'][1]) if len(foot) else 0.0
    m['calf over ankle'] = ratio(m['calf thickness'], min(thick(z) for z in np.linspace(ankle + .1 * (knee - ankle), ankle + .3 * (knee - ankle), 5)))
    m['ribs breadth over depth'] = ratio(span(ribs, 0), span(ribs, 1)); m['seat behind the waist'] = back(seat) - back(at_waist)        # measured on the skin's own outline, not from a joint
    ranges = dict(ADULT); floor = {k: .8 * g for k, g in GIRTH.items()}; chest_least = 1.02
    if young:                                               # a sound child is under some floors of grown people: there the floor is just under what the preset builds
        for k, just in (('hip height', .99), ('shoulders apart', .98)): ranges[k] = (min(ADULT[k][0], just * young[k]), ADULT[k][1])
        floor['thigh thickness'] = min(floor['thigh thickness'], .97 * young['thigh thickness']); chest_least = min(chest_least, .975 * young['chest over waist'])
    off = {k: (min(0.0, m[k] / a - 1) or max(0.0, m[k] / c - 1)) for k, (a, c) in ranges.items()}; off.update({k: min(0.0, m[k] / f - 1) for k, f in floor.items()})
    notes = []
    if m['forearm'] > 1.05 * m['upper arm']: notes.append(should(f'the forearm of {name} is longer than the upper arm ({m["forearm"]:.3f} against {m["upper arm"]:.3f} of the height): on a person the upper arm is about an eighth longer', 'Move the elbow down the arm'))
    if not .75 < m['thigh'] / max(m['shin'], 1e-6) < 1.3: notes.append(should(f'thigh {m["thigh"]:.3f} and shin {m["shin"]:.3f} of the height on {name}: the knee sits near the middle of the leg on any build', 'Move the knee'))
    if m['foot'] < .10: notes.append(should(f'the foot of {name} is {m["foot"]:.3f} of the height long: a person\'s is about 0.15, as long as the forearm. A figure on stubs looks as if it will tip over'))
    if sx < 1.3 * hx: notes.append(should(f'the shoulder joints of {name} are {sx:.3f} of the height apart and the hip joints {hx:.3f}: shoulders are about twice as far apart as hips. Arms hung from the ribs instead of outside them make a tube'))
    if m['heel behind the ankle'] < .012: notes.append(should(f'the foot of {name} has no heel behind the ankle: the shin stands on the back end of the foot. On a person a quarter of the foot lies behind the ankle'))
    if m['calf over ankle'] < 1.1: notes.append(should(f'the lower leg of {name} is as thick at the ankle as at the calf ({m["calf over ankle"]:.2f} times): a leg is a tube without the swell of the calf. On a person the calf is over one and a half times the ankle'))
    if m['ribs breadth over depth'] < 1.15: notes.append(should(f'the trunk of {name} is as deep as it is wide under the arms ({m["ribs breadth over depth"]:.2f} times): a round trunk is a tube. A rib cage is about a third wider than deep'))
    styled = bool(young and heads and abs(heads - age_of(years)['heads']) > STYLE_HEADS)       # a child drawn with another head is a style of its own
    grown = adult if adult is not None else bool(heads and heads >= ADULT_FROM and not styled); built = adult if adult is not None else bool(heads and heads >= BUILD_FROM)
    if grown:
        for k, (a, c) in ranges.items():
            if off[k]: notes.append(should(f'{k} of {name} is {m[k]:.3f} of the height, {"under" if off[k] < 0 else "over"} the {a} to {c} of measured adults. {_NORM[k]}'))
    if built:
        for k, g in GIRTH.items():
            if off[k]: notes.append(should(f'{k} of {name} is {m[k]:.3f} of the height, more than a fifth under a measured adult ({g}): thin for a person. On a kit body limbs= thickens arms and legs, shoulders= and hips= widen the trunk'))
        if m['seat behind the waist'] < .007: notes.append(should(f'the back of {name} runs straight down from the waist to the seat ({m["seat behind the waist"]:.3f} of the height further back): a body seen from the side is not the same front and back. The seat lies behind the small of the back'))
        if m['chest depth'] < chest_least * m['waist depth']: notes.append(should(f'the chest of {name} is no deeper than its waist ({m["chest depth"]:.3f} against {m["waist depth"]:.3f}): the ribcage is the deepest part of the trunk'))
    if young and adult is not True and adult is not False:       # against its own age: adult ranges say nothing of a child's lengths, and under 6.4 heads are not applied
        if styled:
            notes.append(note(f'{name} is {heads:.1f} heads tall and the age of {years:g} is {age_of(years)["heads"]:.1f}: a style of its own, so its lengths and breadths were not compared with that age'))
        else:
            mine = {**m, 'arm': m['upper arm'] + m['forearm'] + m['hand']}
            for k, (low, high) in CHILD_RANGE.items():
                r = mine[k] / young[k]
                if r < low or (high and r > high):
                    notes.append(note(f'{CHILD_WORDS[k]} on {name} is {mine[k]:.3f} of the height: {abs(r - 1):.0%} {"under" if r < 1 else "over"} what figure.body(age={years:g}) builds ({young[k]:.3f})'))
    if adult is None and heads is None and years is None:
        notes.append(note(f'the adult ranges were not checked on {name}: its head size is not known, so nothing says whether it is meant as an adult', 'Pass adult=True for a person\'s proportions, adult=False for a stylised figure'))
    _say(quiet, notes, f'{name}: reads as a body' + (f' of {heads:.1f} heads' if heads else '') + f' (shoulder {sh:.2f}, hip {hip:.2f}, knee {knee:.2f} of the height)', name, 'anatomy')
    return {'height': H, 'heads': heads, 'adult': bool(grown), 'build': bool(built), 'measures': m, 'off': off, 'notes': notes}


_NORM = {'shoulder height': 'The shoulder joint sits under the outer end of the collarbone, a fifth of the height below the crown',
         'hip height': 'The hip joint is near the middle of an adult: half the height is leg', 'knee height': 'The knee is a little over a quarter of the height up',
         'ankle height': 'The ankle joint is a hand\'s breadth off the ground, not at the sole and not up the shin', 'upper arm': 'Shoulder to elbow is about a sixth of the height',
         'forearm': 'Elbow to wrist is about a seventh of the height', 'hand': 'A hand is a ninth of the height, as long as the face', 'thigh': 'Hip joint to knee is a little under a quarter of the height',
         'shin': 'Knee to ankle is about a quarter of the height', 'foot': 'A foot is as long as the forearm', 'shoulders apart': 'The shoulder joints lie a fifth of the height apart, with the deltoids outside them',
         'hips apart': 'On a person the hip joints are a tenth of the height apart: the width of the hips is flesh and the top of the thigh bones, not the joints. On a kit body hips= moves them, and thick legs (limbs=) push them apart'}


def proportions(bones, head=None, quiet=False):
    """Height in heads and the shares that make a figure read as a child, an adult or a toy. Returns {'height', 'heads', 'legs', 'arms',
    'notes'}: legs is the height of the hip joint over the height; arms is shoulder to fingertip over the height. head: the head's height
    in metres; without it the head bone's length is used, which is shorter than the head."""
    B = {k: (Vector(h), Vector(t)) for k, (h, t, _) in bones.items()}; notes = []
    top = max(max(h.z, t.z) for h, t in B.values()); low = min(min(h.z, t.z) for h, t in B.values()); H = max(top - low, 1e-6)
    hd = head or (((B['head'][1] - B['head'][0]).length * 1.15) if 'head' in B else None)
    out = {'height': H, 'heads': H / hd if hd else None, 'legs': None, 'arms': None}
    find = lambda *words: next((k for k in B if all(w in k.lower() for w in words) and k.endswith(('.L', '_L', 'Left'))), None)
    thigh, upper, hand, shin = find('thigh'), find('upper', 'arm') or find('upperarm'), find('hand'), find('shin')
    if thigh: out['legs'] = (B[thigh][0].z - low) / H
    if upper and hand:
        out['arms'] = (B[hand][1] - B[upper][0]).length / H; tip = B[upper][0].z - (B[hand][1] - B[upper][0]).length
        if thigh and shin:
            hip, knee = B[thigh][0].z, B[shin][0].z
            if tip > hip + 0.03 * H: notes.append(should(f'arms end {tip - hip:.2f} m above the hip joint when hanging: too short for anything but a toy build. Fingertips reach mid-thigh on a person'))
            elif tip < knee: notes.append(should('arms reach below the knee when hanging: too long, unless that is the design'))
    if out['heads'] and out['legs'] is not None:
        if out['heads'] >= 7 and out['legs'] < 0.44: notes.append(should(f'{out["heads"]:.1f} heads tall but the legs are {out["legs"]:.0%} of the height: an adult\'s hip joint sits near the middle (47 to 50 %). Short legs on an adult head count read as a mistake, not a style'))
        if out['heads'] <= 4 and out['legs'] > 0.46: notes.append(note(f'{out["heads"]:.1f} heads tall with legs {out["legs"]:.0%} of the height: a small or chibi figure reads better with a long body and short legs (30 to 40 %)'))
    for n in B:
        o = other_side(n)
        if o in B and n.endswith(('.L', '_L', 'Left')):
            a, b = (B[n][1] - B[n][0]).length, (B[o][1] - B[o][0]).length
            if abs(a - b) > 0.02 * max(a, b): notes.append(should(f'{n} is {a:.3f} m and {o} is {b:.3f} m: limbs of different length')); break
    if not quiet:
        print('  ' + ', '.join(f'{k} {v:.2f}' for k, v in out.items() if isinstance(v, float)))
    out['notes'] = _say(quiet, notes, '', '', 'proportions')
    return out


# whole words of a name (finding.named), so that a clock is not a lock of hair and an eyebrow not an eye. What a name does not say, kinds= does
KINDS = {'face': ('head', 'face', 'cabeza', 'kopf'), 'eyes': ('eye', 'eyeball', 'iris', 'irises', 'pupil', 'ojo', 'auge'), 'brows': ('brow', 'eyebrow'),
         'hair': ('hair', 'haircap', 'lock', 'fringe', 'bangs', 'strand', 'beard', 'moustache', 'mustache', 'braid', 'ponytail', 'pigtail', 'curl', 'fur', 'mane'),
         'clothes': ('shirt', 'tshirt', 'top', 'blouse', 'sweater', 'jumper', 'hoodie', 'vest', 'coat', 'jacket', 'robe', 'dress', 'dresses', 'skirt', 'trouser', 'pants', 'jeans', 'shorts', 'shoe', 'boot', 'sandal', 'sneaker', 'sock',
                     'belt', 'strap', 'glove', 'scarf', 'scarves', 'hat', 'cap', 'hood', 'helmet', 'cape', 'cloak', 'apron', 'armour', 'armor', 'suit', 'uniform', 'garment', 'cloth', 'clothes', 'clothing', 'undershirt', 'sweatshirt', 'waistcoat', 'raincoat', 'overcoat', 'tunic', 'gown', 'kimono', 'poncho', 'shawl', 'overalls', 'leggings', 'tights',
                     'stocking', 'slipper', 'mitten', 'necktie', 'tie', 'sash', 'swimsuit', 'spacesuit', 'underwear')}


def segments(body, clothes=(), parts=(), needs=('eyes', 'brows', 'hair', 'clothes'), quiet=False, kinds={}):
    """Is the character built of parts that mean something, so that eyes can turn, hair can swing and clothes can be changed? Goes by the names
    of the objects (KINDS); kinds={'hair': [objects]} says it for those whose names do not. needs: what this design must have; leave out what it has not (a robot without hair). Returns {'found', 'notes'}."""
    notes = []; objs = [o for o in (*parts, *clothes) if o is not body.mesh]; found = {k: [o for o in objs if o in kinds.get(k, ()) or finding.named(o.name, *words)] for k, words in KINDS.items()}
    found['clothes'] += [c for c in clothes if c not in found['clothes']]
    gone = [k for k in needs if not found.get(k)]
    if gone: notes.append(must(f'no part of its own for {", ".join(gone)}: a hero character is built of parts, not grown from one skin', 'Build each as an object and pass it in parts= or clothes= (figure.eyes, hair, garment), name it after what it is or say it with kinds=, or leave it out of needs= if the design has none'))
    skins = {s.material for s in body.mesh.material_slots if s.material}
    for k in ('hair', 'clothes', 'brows'):
        same = [o.name for o in found[k] if o.material_slots and all(s.material in skins for s in o.material_slots)]
        if same: notes.append(should(f'{", ".join(same[:4])} has the material of the skin', 'Give it its own, so that it can be told apart and repainted'))
    if found['hair']:
        locks = 0
        for o in found['hair']:
            near = {i: i for i in range(len(o.data.vertices))}
            def root(i):
                while near[i] != i: near[i] = near[near[i]]; i = near[i]
                return i
            for e in o.data.edges: near[root(e.vertices[0])] = root(e.vertices[1])
            locks += len({root(i) for i in near})
        if locks < 5: notes.append(should(f'the hair is {locks} piece{"s" * (locks > 1)}: a helmet that cannot swing or part', 'Build it from locks in three sizes (figure.hair, figure.lock)'))
    _say(quiet, notes, f'{body.mesh.name}: ' + ', '.join(f'{len(v)} for {k}' for k, v in found.items() if v), body.mesh.name, 'segments')
    return {'found': {k: [o.name for o in v] for k, v in found.items()}, 'notes': notes}


# The two limits by age that hold: research_notes/People of every age/proportions_by_age.md, section 4. No other age has one.
CROTCH_AT_TWO = .475        # the crotch of a 2-year-old, over the height, at most: children are about .42, measured adults .48
HEADS_UNDER_TWO = 6.5       # heads tall at 1 to 2 years, at most: those children are about 4.6 to 5.1 (calculated, not measured)


def by_age(body, age, head=None, quiet=False):
    """Is a figure that is meant to be a child built as a small adult? age: what the figure is meant to be, a preset of figure.body
    ('toddler') or years. It is never guessed from the head count. body: anything with .mesh (the skin alone, no clothes), .joints (hips,
    or hip.L and hip.R) and what says where the crown is (.bones, or .neck_top and .head_size, or a head on the mesh). head: the head's
    height in metres, chin to crown; a kit body knows it (.head_size). Returns {'age': years, 'crotch': the height of the crotch over the
    height, 'heads', 'limits': which of the two were held at this age, 'notes'}; 'crotch' and 'heads' are None where they cannot be known.

    There are two limits, both a mild note, and most ages have none. At exactly 2 years: the crotch at most 0.475 of the height (a kit adult's
    is 0.48). At 1 to 2 years: at most 6.5 heads, only when the head's height is known. From 3 years a limit that finds adult legs would
    also call many real children wrong, and no head was measured under 11.7 years, so nothing is said. Between 1.5 and 3 years, but not at
    2, a note says that the legs were not checked. It is a fault finder and not a
    judge of age: silence does not mean that the figure reads as that age."""
    from figure import age_of
    name = getattr(getattr(body, 'mesh', None), 'name', ''); notes = []
    if not isinstance(age, str) and not age >= 1:             # the table begins at 1: say so and let the rest of the check run
        notes.append(note(f'not checked against its age: there are no data here for {name} under 1 year (age={age:g})'))
        _say(quiet, notes, '', name, 'by_age'); return {'age': age, 'crotch': None, 'heads': None, 'limits': [], 'notes': notes}
    years = age_of(age)['years']
    held = (['crotch'] if years == 2 else []) + (['heads'] if 1 <= years <= 2 else [])
    r = {'age': years, 'crotch': None, 'heads': None, 'limits': held, 'notes': notes}
    mesh = getattr(body, 'mesh', None); J = {k: Vector(v) for k, v in (getattr(body, 'joints', None) or {}).items()}
    hips = [J[k] for k in ('hips',) if k in J] or [J[k] for k in ('hip.L', 'hip.R') if k in J]
    hd = head or getattr(body, 'head_size', None); neck = getattr(body, 'neck_top', None); bones = getattr(body, 'bones', None)
    why = None
    if mesh is None or not len(mesh.data.vertices): why = 'the figure has no skin to measure'
    elif not hips: why = f'no joint called hips, hip.L or hip.R on {name}'
    if why is None:
        bpy.context.view_layer.update(); tree = _tree(mesh); M = mesh.matrix_world; zs = [(M @ v.co).z for v in mesh.data.vertices]; low = min(zs)
        top = max([max(zs)] + ([max(max(Vector(h).z, Vector(t).z) for h, t, _ in bones.values())] if bones else []) + ([neck + .98 * hd] if neck is not None and hd else []))
        H = max(top - low, 1e-6) + getattr(body, 'stooped', 0); sh = [J[k].z for k in ('shoulder.L', 'shoulder.R') if k in J]
        if not bones and (neck is None or not hd) and sh and (top - sh[0]) / H < .15: why = f'{name} ends at the neck and nothing says where its crown is, so its height is not known'
    if why is None:
        r['heads'] = H / hd if hd else None
        at = Vector((sum(J[k].x for k in ('hip.L', 'hip.R') if k in J) / 2 if 'hip.L' in J and 'hip.R' in J else hips[0].x, hips[0].y, low - .01 * H))
        hit = tree.ray_cast(at, Vector((0, 0, 1)))[0]
        if hit is not None and .15 < (hit.z - low) / H < max(h.z - low for h in hips) / H + .05: r['crotch'] = (hit.z - low) / H     # under a crotch there is air, and over it the pelvis
        elif years == 2: why = f'no crotch was found under the hips of {name}: its legs are one skin, or it was moved without its joints'
    if 1.5 < years < 3 and years != 2: notes.append(note(f'{name}: no limit on the legs holds at an age of {years:g}, only at 2 years: their length was not checked'))
    if why is not None and years <= 2: notes.append(note('not checked against its age: ' + why))
    if years == 2 and r['crotch'] is not None and r['crotch'] > CROTCH_AT_TWO:
        notes.append(note(f'the crotch of {name} is {r["crotch"]:.3f} of its height up: a child of 2 years has it at about 0.42 and an adult at 0.48. Legs this long on a child read as a small adult', "Shorten the legs and lengthen the trunk: figure.body(age='toddler') builds 0.42"))
    if 1 <= years <= 2 and r['heads'] is not None and r['heads'] > HEADS_UNDER_TWO:
        notes.append(note(f'{name} is {r["heads"]:.1f} heads tall: a child of {years:g} year{"s" * (years != 1)} is about 4.6 to 5.1. A head this small reads as a small adult', 'Give it a larger head: figure.body(age=...) sets the head count'))
    _say(quiet, notes, f'{name}: nothing against an age of {years:g} was found' + (f' (limits held: {", ".join(held)})' if held else ' (no limit holds at this age)'), name, 'by_age')
    return r


# The face against an age, only where something was measured: research_notes/People of every age/proportions_by_age.md, section 6c.
GROWN_HEAD = .74            # head width over its height (ears excluded) from 15 years, at most: measured grown heads are .66 to .73
CHILD_EYES = .47            # the middle of the eyes above the chin, in head heights, at 6.9 to 9 years, under this: those children .35 to .42
GROWN_EYES = .43            # and from 18 years at least this: measured adults .46 to .54


def _frame(head):
    """The map from the world into the head's own space (head heights, x to its left, z up from the chin, -y out of the face), found from
    the head's points themselves: figure.Head keeps them as built, in the mesh's order. So a head measures the same however it came to
    stand where it does: turned, moved, scaled, hung on a bone, its origin set elsewhere or its transform applied. None when the mesh no
    longer has those points (joined to something, remeshed, a face or an edge cut in): then nothing can be measured."""
    import numpy as np
    mesh = head.mesh
    if len(mesh.data.vertices) != len(head.shape): return None
    M = mesh.matrix_world
    X = np.array([(*(M @ v.co), 1.0) for v in mesh.data.vertices]); Y = np.array([tuple(p) for p in head.shape])
    keep = np.ones(len(X), bool)
    for _ in range(4):                       # a few points that were moved by hand must not tilt the whole frame: fit on the three quarters that agree
        A = np.linalg.lstsq(X[keep], Y[keep], rcond=None)[0]; off = np.linalg.norm(X @ A - Y, axis=1); keep = off <= max(np.percentile(off, 75), 1e-5)
    return lambda world: Vector(np.array((*world, 1.0)) @ A)


def _own(frame, o):
    """The points of an object in the head's own space."""
    return [frame(o.matrix_world @ v.co) for v in o.data.vertices]


# what figure draws on a face or sets on it: only these are judged, whatever else is handed in
_DRAWN = ('eye white', 'iris', 'iris light', 'iris top', 'pupil', 'glint', 'glint low', 'lash', 'lower lash', 'fold', 'brow', 'mouth', 'tongue', 'lip', 'nose', 'crease')
_PAIRED = ('eye white', 'lash', 'lower lash', 'fold', 'brow', 'crease', 'ear', 'ear in')      # the same on both sides; the irises and glints move with the look


# the parts eye_set sets into a head with sockets: they lie behind the skin on purpose, and _sockets judges them
_IN_SOCKET = ('eye white', 'eye shade', 'iris', 'iris ring', 'iris low', 'iris glow', 'iris shade', 'pupil', 'glint', 'glint low', 'glint dot',
              'lash', 'lash tufts', 'lower lash', 'fold')


def _sockets(head, frame, parts):
    """The eyes of a head with sockets (eye_set): each opening a hole with closed rings of quads round it, the white and the iris behind the
    skin at rest and for every look, the lids meeting over the eye when shut, and the two sides alike."""
    S = head.socket; mesh = head.mesh; surface = S['surface']; notes = []
    faces = [tuple(p.vertices) for p in mesh.data.polygons]
    keys = mesh.data.shape_keys.key_blocks if mesh.data.shape_keys else {}
    P = _own(frame, mesh)
    edges = {tuple(sorted(e)) for e in mesh.data.edge_keys}; meets = {}
    for f in faces:
        for v in f: meets.setdefault(v, []).append(len(f))
    for side, rings in S['rings'].items():
        closed = all(tuple(sorted((r[i - 1], r[i]))) in edges for r in rings[1:] for i in range(len(r)))
        if not closed or any(meets.get(v) != [4, 4, 4, 4] for r in rings[1:-1] for v in r):
            notes.append(must(f'the opening of eye .{side} is not ringed by closed rings of quads', 'Cut it again with eye_set.socket on a head that has not been edited'))
        rim = [P[v] for v in rings[S['rim']]]; middle = sum(rim, Vector()) / len(rim)
        hit = BVHTree.FromPolygons(P, faces).ray_cast(Vector((middle.x, -3, middle.z)), Vector((0, 1, 0)))[0]
        if hit is not None and hit.y < middle.y + .08: notes.append(must(f'skin covers the opening of eye .{side}', 'Cut it again with eye_set.socket'))
    mine = {o.name.split('.')[0] + '.' + side: o for o in parts for side in ('L', 'R') if o.type == 'MESH' and '.' + side in o.name}

    def states(o, words):
        """The points of a part at rest and under each of its keys that starts with one of the words."""
        yield '', _own(frame, o)
        for k in o.data.shape_keys.key_blocks if o.data.shape_keys else ():
            if k.name.startswith(words): yield k.name, [frame(o.matrix_world @ d.co) for d in k.data]

    for name, o in mine.items():
        kind = name.split('.')[0]
        if kind.startswith('eye white') or kind.startswith('eye shade'): what, why = 'white', ('blink', 'happy', 'surprise', 'angry')
        elif kind.split()[0] in ('iris', 'pupil', 'glint'): what, why = 'iris', ('look', 'surprise', 'angry')
        else: continue
        for key, V in states(o, why):
            out = sum(v.y < surface.y(v.x, v.z) - .0005 for v in V)
            if out:
                notes.append(must(f'the {what} of {o.name} stands in front of the skin' + (f' under {key!r}' if key else '') + f' ({out} points)',
                                  'It lies in the socket: build it with eye_set and do not move it forward'))
                break
    for side, sign in (('L', 1), ('R', -1)):
        if 'blink.' + side not in keys: continue
        shut = [frame(mesh.matrix_world @ d.co) for d in keys['blink.' + side].data]
        rim = [shut[v] for v in S['rings'][side][S['rim']]]
        lid = {True: [], False: []}
        for t, p in zip(S['ts'], rim):
            for upper in ({True} if 0 < t < .5 else {False} if t > .5 else {True, False}): lid[upper].append((p.x * sign, p.z))
        lower = sorted(lid[False])

        def at(x):
            for (a, z), (b, w) in zip(lower, lower[1:]):
                if x <= b: return z + (w - z) * max(0.0, min(1.0, (x - a) / (b - a or 1)))
            return lower[-1][1]
        gap = max((abs(z - at(x)) for x, z in lid[True]), default=0)
        tree = BVHTree.FromPolygons(shut, faces)
        shows = False
        for name, o in mine.items():
            if not name.endswith('.' + side) or name.split()[0].split('.')[0] not in ('eye', 'iris', 'pupil'): continue
            V = dict(states(o, ('blink.' + side,))); V = V.get('blink.' + side, V[''])         # the iris has no key: the lids come over it
            shows = shows or sum(tree.ray_cast(v, Vector((0, -1, 0)))[0] is None for v in V) > max(2, .01 * len(V))      # not one stray point at a corner
        if gap > .006 or shows: notes.append(must(f'the lids of eye .{side} do not meet when shut', 'Make the keys with eye_set.expressions and do not edit one lid alone'))
    left, right = ([P[v] for r in S['rings'][side][1:] for v in r] for side in 'LR')
    uneven = max((Vector((-a.x, a.y, a.z)) - b).length for a, b in zip(left, right))
    for kind in ('eye white', 'lash'):
        a, b = mine.get(kind + '.L'), mine.get(kind + '.R')
        if a and b:
            A, B = _own(frame, a), _own(frame, b)
            uneven = max(uneven, max((Vector((-u.x, u.y, u.z)) - v).length for u, v in zip(A, B)) if len(A) == len(B) else 1)
    if uneven > .002: notes.append(should('the two eyes do not mirror each other', 'Build both sides with eye_set and move neither alone'))
    if any(n.split('.')[0] in _IN_SOCKET for n in mine): notes += _socket_eyes(head, frame, parts, mine, P, faces) + _socket_keys(head, frame, parts, mine, keys)
    return notes


def _opening(head, P, side):
    """The rim of one opening as points (x, z), in the order round it."""
    return [(P[v].x, P[v].z) for v in head.socket['rings'][side][head.socket['rim']]]


def _in_outline(poly, x, z):
    odd = False
    for (a, b), (c, d) in zip(poly, poly[1:] + poly[:1]):
        if (b > z) != (d > z) and x < a + (c - a) * (z - b) / (d - b): odd = not odd
    return odd


def _mid_of(V): return sum(V, Vector()) / len(V)


def _socket_eyes(head, frame, parts, mine, P, faces):
    """What one sees of the eyes of a head with sockets, at rest: every part there, the iris in its opening, in front of the white and as large
    as it was cut, the white close behind its hole, the lash on the skin, the brow clear of the eye, both eyes looking one way."""
    S = head.socket; surface, k = S['surface'], S['shape'].k; notes = []
    again = 'Build the eyes with eye_set and leave them where it put them'
    gone = [f'{kind}.{side}' for side in 'LR' for kind in ('eye white', 'iris ring', 'pupil', 'lash') if f'{kind}.{side}' not in mine]
    if gone: return [must(f'parts of the eyes are missing: {", ".join(gone)}', 'Pass everything eye_set returned in parts, and delete none of it')]
    have = {n.rsplit('.', 1)[0] for n in mine if n.endswith('.L')}, {n.rsplit('.', 1)[0] for n in mine if n.endswith('.R')}
    wanted = {'eye white', 'eye shade', 'iris ring', 'iris', 'iris low', 'iris glow', 'pupil', 'iris shade', 'glint', 'glint low', 'glint dot', 'lash', 'lower lash', 'fold'} | have[0] | have[1]
    gone = [f'{kind}.{side}' for side, got in zip('LR', have) for kind in sorted(wanted - got)]
    if gone: notes.append(must(f'parts of the eyes are missing: {", ".join(gone[:6])}', again))
    S_ = S['shape']
    me = head.mesh.data
    if head.mesh.matrix_world.determinant() > 0 and sum(me.vertices[f.vertices[0]].co.dot(me.vertices[f.vertices[i]].co.cross(me.vertices[f.vertices[i + 1]].co)) for f in me.polygons for i in range(1, len(f.vertices) - 1)) < 0:
        notes.append(must(f'the skin of {head.mesh.name} is turned inside out', 'Recalculate its normals, or build the head again'))
    for name, o in mine.items():                          # each layer of the eye faces forward
        if name.split('.')[0] not in ('eye white', 'eye shade', 'iris ring', 'iris', 'pupil', 'glint'): continue
        V = _own(frame, o)
        turned = sum((V[f.vertices[i]] - V[f.vertices[0]]).cross(V[f.vertices[i + 1]] - V[f.vertices[0]]).y for f in o.data.polygons for i in range(1, len(f.vertices) - 1))
        if turned * o.matrix_world.determinant() > 0: notes.append(must(f'{name} is turned inside out', again))
    wall = {f for f, (row, _) in S['wall'].items() if row}
    if wall and len(me.polygons) > max(wall):
        skin = me.polygons[0].material_index
        if all(me.polygons[f].material_index == skin for f in wall): notes.append(should("the lids' thickness is coloured as the skin", again))
    mouth = {o.name.split('.')[0]: o for o in parts if o.type == 'MESH' and o.name.startswith('mouth')}
    if mouth:
        if 'mouth inside' not in mouth or 'mouth tongue' not in mouth: notes.append(must('parts of the mouth are missing: the inside or the tongue', again))
        elif sum(surface.y(v.x, v.z) - v.y > .002 for v in _own(frame, mouth['mouth inside'])) > 3: notes.append(must('the inside of the mouth stands before the face', again))
    gaze = {}
    for side in 'LR':
        rim = _opening(head, P, side)
        x0, x1 = min(p[0] for p in rim), max(p[0] for p in rim); z0, z1 = min(p[1] for p in rim), max(p[1] for p in rim)
        V = _own(frame, mine['iris ring.' + side]); c = _mid_of(V)
        gaze[side] = (c.x - (x0 + x1) / 2, c.z - (z0 + z1) / 2)
        if not _in_outline(rim, c.x, c.z): notes.append(must(f'the iris of eye .{side} is not in its opening', again))
        wide = max(v.x for v in V) - min(v.x for v in V)
        if wide < .8 * S['cut']['iris'][0] * k: notes.append(must(f'the iris of eye .{side} is smaller than its cut', again))
        points, polys, whose = list(P), list(faces), ['head'] * len(faces)
        for name, o in mine.items():
            kind = name.split('.')[0]
            if not name.endswith('.' + side) or kind not in _IN_SOCKET: continue
            n = len(points); points += _own(frame, o); polys += [[n + v for v in p.vertices] for p in o.data.polygons]; whose += [kind] * len(o.data.polygons)
        tree = BVHTree.FromPolygons(points, polys)
        def first(x, z):
            hit, _, i, _ = tree.ray_cast(Vector((x, -3, z)), Vector((0, 1, 0)))
            return (None, 0) if hit is None else (whose[i], hit.y - surface.y(x, z))
        what = first(c.x, c.z)[0]
        if _in_outline(rim, c.x, c.z) and (what is None or what.split()[0] not in ('iris', 'pupil', 'glint')):
            notes.append(must(f'something stands in front of the iris of eye .{side}: {what or "a hole"}', again))
        # all over the iris, where it shows in the opening, nothing else stands in front of it
        tall = max(v.z for v in V) - min(v.z for v in V); tries = covered = 0
        for i in range(-3, 4):
            for j in range(-3, 4):
                px, pz = c.x + i * wide / 8, c.z + j * tall / 8
                if (i * i + j * j) > 10 or not all(_in_outline(rim, px + dx * k, pz + dz * k) for dx, dz in ((.012, 0), (-.012, 0), (0, .014), (0, -.014))): continue
                tries += 1; got = first(px, pz)[0]
                covered += got is None or got.split()[0] not in ('iris', 'pupil', 'glint')
        if covered > max(2, .12 * tries): notes.append(must(f'part of the iris of eye .{side} is covered by what should not be in front of it', again))
        pupil = mine.get('pupil.' + side)
        if pupil:
            p = _mid_of(_own(frame, pupil))
            if abs(p.x - c.x) > .14 * wide or abs(p.z - c.z) > .14 * tall: notes.append(must(f'the pupil of eye .{side} is not in the middle of its iris', again))
            if _in_outline(rim, p.x, p.z) and (first(p.x, p.z)[0] or '').split('.')[0] not in ('pupil', 'glint', 'iris shade'): notes.append(must(f'the pupil of eye .{side} is hidden', again))
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        bad = 0
        behind = [BVHTree.FromPolygons(_own(frame, mine[n]), [tuple(p.vertices) for p in mine[n].data.polygons]) for n in ('eye white.' + side, 'eye shade.' + side) if n in mine]
        for x, z in rim[::max(1, len(rim) // 12)]:
            px, pz = cx + (x - cx) * .6, cz + (z - cz) * .6
            deep = [hit.y - surface.y(px, pz) for t in behind if (hit := t.ray_cast(Vector((px, -3, pz)), Vector((0, 1, 0)))[0]) is not None]
            bad += not deep or min(deep) > .12 * k
        if bad > 1: notes.append(must(f'there is no white close behind the opening of eye .{side}: one looks into the head', again))
        V = _own(frame, mine['lash.' + side]); out = sorted(surface.y(v.x, v.z) - v.y for v in V)
        if sum(d < -.001 for d in out) > .2 * len(out): notes.append(must(f'the lash of eye .{side} is sunk into the head', again))
        elif out[len(out) // 2] > .035 * k: notes.append(must(f'the lash of eye .{side} floats off the skin', again))
        if V and max(v.x for v in V) - min(v.x for v in V) < .9 * (x1 - x0): notes.append(should(f'the lash of eye .{side} does not reach across it', again))
        tufts = mine.get('lash tufts.' + side)
        if tufts and any(min((t - v).length for v in V) > .045 * k for t in _own(frame, tufts)): notes.append(must(f'the points of the lash of eye .{side} stand away from it', again))
        brow = mine.get('brow.' + side)
        if brow and any(_in_outline(rim, v.x, v.z) for v in _own(frame, brow)):
            notes.append(must(f'the brow .{side} lies on the eye', 'Raise it: head.face["brow_height"], or less brow_tilt'))
    (ax, az), (bx, bz) = gaze['L'], gaze['R']
    if abs(ax - bx + .006 * k) > .008 * k or abs(az - bz) > .006 * k: notes.append(must('the two eyes look different ways', 'Set look= for both in eye_set, and move no iris by hand'))
    return notes


def _socket_keys(head, frame, parts, mine, keys):
    """The shape keys of eyes set into a head, where there are any: all there, and each doing what its name says."""
    if 'blink.L' not in keys and 'blink.R' not in keys and not any(o.type == 'MESH' and o.data.shape_keys for o in mine.values()): return []
    S = head.socket; k = S['shape'].k; mesh = head.mesh; notes = []
    again = 'Make the keys with eye_set.expressions and do not edit them'
    def at(o, name):
        block = o.data.shape_keys.key_blocks.get(name) if o and o.type == 'MESH' and o.data.shape_keys else None
        return None if block is None else [frame(o.matrix_world @ d.co) for d in block.data]
    def said(name, ok):
        if not ok: notes.append(must(f'the key {name!r} does not do what its name says', again))
    rest = _own(frame, mesh)
    missing = []
    for side in 'LR':
        rim = S['rings'][side][S['rim']]
        upper = [v for t, v in zip(S['ts'], rim) if .1 < t < .4]; lower = [v for t, v in zip(S['ts'], rim) if .6 < t < .9]
        ends = [v for t, v in zip(S['ts'], rim) if min(t, 1 - t) < .03 or abs(t - .5) < .03]
        z = lambda V, ids: sum(V[v].z for v in ids) / len(ids)
        for name in ('blink.' + side, 'happy.' + side, 'surprise.' + side, 'angry.' + side):
            V = at(mesh, name)
            if V is None: missing.append(name); continue
            if name.startswith(('blink', 'happy')):
                mid = (z(V, upper) + z(V, lower)) / 2 - z(V, ends)
                high = z(rest, upper) - z(rest, lower)
                said(name, z(V, upper) < z(rest, upper) - .25 * high and z(V, upper) - z(V, lower) < .012 * k and (mid < 0 if name.startswith('blink') else mid > 0))
                for part in ('lash.', 'lash tufts.'):
                    lash = mine.get(part + side); L = at(lash, name)
                    if L is not None: said(name, _mid_of(L).z < _mid_of(_own(frame, lash)).z - .006 * k)
            elif name.startswith('surprise'): said(name, z(V, upper) - z(V, lower) > z(rest, upper) - z(rest, lower) + .004 * k)
            else:
                inner = [v for t, v in zip(S['ts'], rim) if .08 < t < .22]
                said(name, z(V, inner) < z(rest, inner) - .008 * k)
        iris = mine.get('iris ring.' + side)
        for one, other, axis in (('look left', 'look right', 'x'), ('look up', 'look down', 'z')):       # against each other: look= may move the rest
            V, W = at(iris, one), at(iris, other)
            missing += [name for name, got in ((one, V), (other, W)) if got is None]
            if V and W:
                apart = getattr(_mid_of(V), axis) - getattr(_mid_of(W), axis)
                if apart < (.028 if axis == 'x' else .021) * k: said(one, False); said(other, False)
        through = 0
        for name, o in mine.items():                                                # a stick looks to a corner: two keys add up
            if not name.endswith('.' + side) or name.split()[0].split('.')[0] not in ('iris', 'pupil', 'glint'): continue
            R = _own(frame, o); keyed = {n: at(o, n) for n in ('look left', 'look right', 'look up', 'look down')}
            for a in ('look left', 'look right'):
                for b in ('look up', 'look down'):
                    if keyed[a] and keyed[b]: through += sum(S['surface'].y(p.x, p.z) - p.y > .001 for p in (u + v - r for u, v, r in zip(keyed[a], keyed[b], R)))
        if through > 4: notes.append(must(f'looking to a corner, the iris of eye .{side} comes through the skin', again))
        brow = mine.get('brow.' + side)
        if brow:
            B = _own(frame, brow); inner = [i for i, v in enumerate(B) if abs(v.x) < min(abs(q.x) for q in B) + .02]
            outer = [i for i, v in enumerate(B) if abs(v.x) > max(abs(q.x) for q in B) - .02]
            tilt = lambda V: z(V, inner) - z(V, outer)
            for name, ok in (('brows up', lambda V: _mid_of(V).z > _mid_of(B).z + .02 * k), ('brows angry', lambda V: tilt(V) < tilt(B) - .01 * k), ('brows sad', lambda V: tilt(V) > tilt(B) + .01 * k)):
                V = at(brow, name)
                if V is None: missing.append(name)
                else: said(name, ok(V))
    mouth = {o.name.split('.')[0]: o for o in parts if o.type == 'MESH' and o.name.startswith('mouth')}
    line = mouth.get('mouth')
    if line and line.data.shape_keys:
        R = _own(frame, line); wide = lambda V: max(v.x for v in V) - min(v.x for v in V); high = lambda V: max(v.z for v in V) - min(v.z for v in V)
        inside = mouth.get('mouth inside'); I = _own(frame, inside) if inside else None
        ends = [i for i, v in enumerate(R) if abs(v.x) > .42 * wide(R)]; middle = [i for i, v in enumerate(R) if abs(v.x) < .1 * wide(R)]
        bend = lambda V: sum(V[i].z for i in ends) / len(ends) - sum(V[i].z for i in middle) / len(middle)
        for name, ok in (('smile', lambda V: bend(V) > bend(R) + .002), ('sad', lambda V: bend(V) < bend(R) - .002), ('open', lambda V: high(V) > high(I) + .02),
                         ('wide', lambda V: wide(V) > 1.2 * wide(R)), ('round', lambda V: high(V) > high(I) + .02)):
            if name in ('open', 'round') and not inside: continue
            V = at(inside if name in ('open', 'round') else line, name)
            if V is None: missing.append(name)
            else: said(name, ok(V))
    if missing: notes.append(must(f'keys are missing: {", ".join(sorted(set(missing)))}', again))
    return list({str(n): n for n in notes}.values())


# A drawn anime face, held only when asked for (face(table='anime')): (low, high, what is said). Heights are from the chin in shares of chin to
# crown without hair. Andrew DiZenzo's anime-pilot gives them for two characters from two artists (references/from-drawings.md); the room on
# each side is ours. relief and far_eye are ours, measured on the kit's heads: research_notes/Anime head from cuts.
# The far eye's limit is provisional: a face reshaped with the view (issue 132) is the cure.
ANIME = {
    'eyes_up':     (.36, .40, 'the middle of the eyes is {} up the head'),
    'brows_up':    (.47, .53, 'the brows are {} up the head'),
    'nose_up':     (.23, .29, 'the tip of the nose is {} up the head'),
    'mouth_up':    (.115, .155, 'the mouth is {} up the head'),
    'face_width':  (.56, .70, 'the face at the eyes is {} as wide as the head is high'),
    'mouth_width': (.57, .77, 'the face at the mouth is {} of its width at the eyes'),
    'eye_width':   (.22, .30, 'one eye is {} of the width of the face'),
    'eye_shape':   (.55, .72, 'an eye is {} as high as it is wide'),
    'eye_gap':     (.85, 1.4, 'between the eyes lie {} eye widths'),
    'ear_top':     (.45, .55, 'the ears end {} up the head: level with the brows is usual'),
    'ear_bottom':  (.21, .31, 'the ears begin {} up the head: level with the tip of the nose is usual'),
    'far_eye':     (.46, 1.01, 'with the head turned 30 degrees the far eye keeps {} of its width (a provisional limit). A face flatter across the eyes keeps more and shows less of the near '
                                 'eye from the side (far eye = .866 - .5 x side eye); only a face that changes with the view (issue 132) has both'),
    'relief':      (.005, 1.0, 'between brows and mouth the front leaves a smooth curve by only {} of the head\'s height: a flat slab with no hollows, cheeks or muzzle'),
}


def _table_of(table):
    """The limits asked for: 'anime', or a dictionary of (low, high) that stand instead of anime's (None leaves one out)."""
    if table is None: return {}
    if table != 'anime' and not isinstance(table, dict): raise ValueError(f"face: table= is 'anime' or a dictionary of (low, high), not {table!r}")
    given = {} if table == 'anime' else table
    odd = sorted(set(map(str, given)) - set(ANIME))
    if odd: raise ValueError(f'face: table= has no line called {", ".join(odd)}. There are: {", ".join(ANIME)}')
    for k, v in given.items():
        if v is not None and not (isinstance(v, (tuple, list)) and len(v) == 2 and all(isinstance(q, numbers.Real) for q in v) and v[0] <= v[1]): raise ValueError(f'face: table {k}={v!r} is (low, high) or None')
    return {k: (*(given[k] if k in given else v[:2]), v[2]) for k, v in ANIME.items() if k not in given or given[k] is not None}


def _relief(points, faces, low, high):
    """How much form the front has from `low` to `high` (head heights): up and down lines beside the nose, and how far each leaves the best
    smooth curve (a parabola) through it, as one root mean square in head heights. A face that is one slab, however wide and flat, has hardly any."""
    import numpy as np
    tree = BVHTree.FromPolygons(points, faces); zs = np.linspace(low, high, 48); A = np.c_[np.ones_like(zs), zs, zs * zs]; off = []
    for x in (s * v for s in (1, -1) for v in (.08, .11, .14, .17, .20)):
        hits = [tree.ray_cast(Vector((x, -2, float(z))), Vector((0, 1, 0)))[0] for z in zs]
        if any(h is None for h in hits): continue
        y = np.array([h.y for h in hits]); off.append(y - A @ np.linalg.lstsq(A, y, rcond=None)[0])
    return float(np.sqrt((np.array(off) ** 2).mean())) if off else None


def _proportions(head, parts, points, faces, front, ears_):
    """What of the anime table can be measured on this head, as {name: value}."""
    got = {}
    span = lambda k, i: (min(p[i] for p in front[k]), max(p[i] for p in front[k]))
    mean = lambda ks, i: (lambda v: sum(v) / len(v) if v else None)([p[i] for k in ks for p in front.get(k, ())])
    def width(z):
        near = [abs(p.x) for p in points if abs(p.z - z) < .012]
        return 2 * max(near) if near else None
    whites = [k for k in ('eye white.L', 'eye white.R') if k in front]
    if whites:
        got['eyes_up'] = sum(sum(span(k, 1)) / 2 for k in whites) / len(whites)
        wide = width(got['eyes_up']); eye = sum(span(k, 0)[1] - span(k, 0)[0] for k in whites) / len(whites)
        if wide:
            got['face_width'], got['eye_width'] = wide, eye / wide
        shapes = []
        for k in whites:                                    # along its own slant, or a tilted eye reads too high
            box = []
            for a in range(-12, 13):
                c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
                u = [x * c + z * s_ for x, z in front[k]]; v = [z * c - x * s_ for x, z in front[k]]
                box.append((max(v) - min(v), max(u) - min(u)))
            high, long = min(box); shapes.append(high / long)
        got['eye_shape'] = sum(shapes) / len(shapes)
        if len(whites) == 2: got['eye_gap'] = (span('eye white.L', 0)[0] - span('eye white.R', 0)[1]) / eye
    brows = mean(('brow.L', 'brow.R'), 1)
    if brows is not None: got['brows_up'] = brows
    if 'nose' in front: got['nose_up'] = max(front['nose'], key=lambda p: abs(p[0]))[1]       # the corner of the drawn tick is the tip
    mouth = mean(('mouth', 'lip'), 1)
    if mouth is not None:
        got['mouth_up'] = mouth
        if got.get('face_width') and width(mouth): got['mouth_width'] = width(mouth) / got['face_width']
    outer = [(min(v.z for v in V), max(v.z for v in V)) for o, V in ears_ if not o.name.startswith('ear in')]
    if outer: got['ear_bottom'], got['ear_top'] = (sum(v) / len(outer) for v in zip(*outer))
    seen = far_eye(head, parts)
    if seen is not None: got['far_eye'] = seen
    if 'eyes_up' in got and 'mouth_up' in got: got['relief'] = _relief(points, faces, got['mouth_up'], got['eyes_up'] + .11)
    return got


def far_eye(head, parts, turn=30):
    """How wide the far eye still is with the head turned by `turn` degrees, as a share of its width from the front: 1 is all of it. It is
    what can be seen: what the turn hides behind the nose or round the side of the head does not count. None without figure's eyes in parts."""
    frame = _frame(head); eye = [o for o in parts if o.type == 'MESH' and o.name.split('.')[0] == 'eye white' and 'R' in o.name.split('.')[1:]]
    if frame is None or not eye: return None
    P = _own(frame, head.mesh); tree = BVHTree.FromPolygons(P, [tuple(p.vertices) for p in head.mesh.data.polygons])
    points = []
    for o in eye:
        V = _own(frame, o)
        for poly in o.data.polygons:
            v = [V[i] for i in poly.vertices]
            for i in range(1, len(v) - 1):
                points += [v[0] + (v[i] - v[0]) * (a / 6) + (v[i + 1] - v[0]) * (b / 6) for a in range(7) for b in range(7 - a)]
    def wide(angle):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle)); toward = Vector((s, -c, 0))       # the camera goes round to the character's left
        return len({round((p.x * c + p.y * s) / .002) for p in points if tree.ray_cast(p + toward * 1e-4, toward)[0] is None})
    return wide(turn) / wide(0)


def face(head, parts=(), age=None, quiet=False, table=None):
    """Is a head of figure.Head sound, and is it the age it is meant to be? head: the Head. parts: what is drawn or set on it. Judged are the
    parts that figure makes, by their names (eyes, brows, mouth, nose, ears); anything else (hair, glasses, a beard, an earring) is left
    out and listed. Everything is measured in the head's own space, found from its points, so the head may be turned, moved, scaled or
    posed, with its parts, its origin set or its transform applied. A head joined to something else or remeshed cannot be measured, and
    neither can drawings joined into one object: that is said, and nothing about proportions. age: a preset of figure.body or years, never
    guessed (load_face gives a saved one back as .age). Returns {'width': head width over height, 'eye_z': the middle of the eyes above the
    chin in head heights (both None when they could not be measured), 'limits': what was held for this age, 'left_out': names of parts not
    judged, 'notes'}.

    Sound: the skin is closed and does not pass through itself; no drawn thing is sunk into it, hangs off it, or lies on another one (eye on
    eye, brow on eye, nose on eye, mouth on nose); the iris and pupil lie in their eye, the mouth is not down on the chin, the ears touch
    the head and are not swallowed by it. Eyes, a mouth and ears that were not given are named; left and right agree; the mouth and nose
    are on the middle line.
    Age: three limits, notes, where something was measured: from 15 years a head no wider than .74 of its height, at 6.9 to 9 years eyes
    under .47 of it, from 18 eyes at least .43 up. They are held against means of measured groups: single people lie outside them (the note,
    6c). EVERYTHING ELSE about a face by age is drawn by eye (nose, mouth, cheeks, jaw, chin, lids, ears, the whole of old age) and nothing
    here judges it: silence does not mean that the face reads as that age. Look at it. A realistic head of another build needs limits of its
    own.
    table: 'anime' holds the drawn parts against ANIME, each miss a note, and returns what it measured as 'table'; a dictionary such as
    {'eyes_up': (.43, .47), 'far_eye': None} holds your own drawing's numbers, or leaves a line out. Off unless asked for: the kit's own heads
    are a rounder style and miss it.
    The face is judged at rest: shape keys that are set are put to 0 while it is measured, and back afterwards."""
    keys = [k for o in [head.mesh, *parts] if o.type == 'MESH' and o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:] if k.value]
    held = [(k, k.value) for k in keys]
    for k in keys: k.value = 0
    try: return _face_at_rest(head, parts, age, quiet, table)
    finally:
        for k, v in held: k.value = v
        if held: bpy.context.view_layer.update()


def _face_at_rest(head, parts, age, quiet, table):
    from figure import age_of
    import mesh_check
    limits = _table_of(table); bpy.context.view_layer.update(); mesh = head.mesh; notes = []
    uses = {}
    for p in mesh.data.polygons:
        for e in p.edge_keys: uses[e] = uses.get(e, 0) + 1
    sockets = getattr(head, 'socket', None)
    sealed = set()                     # behind the rim of an eye the skin ends in a ring of its own, which the white closes
    if sockets:
        for rings in sockets['rings'].values():
            r = rings[-1]; sealed |= {tuple(sorted((r[i - 1], r[i]))) for i in range(len(r))}
    torn = sum(n != 2 and not (n == 1 and e in sealed) for e, n in uses.items())
    if torn: notes.append(must(f'the skin of {mesh.name} is torn: {torn} edges are not shared by two faces', 'Build the head again with figure.Head; do not delete faces from it'))
    through_itself = mesh_check.self_hits(mesh, quiet=True)['inside']
    smoothed = [m.name for m in mesh.modifiers if m.type in ('SUBSURF', 'MULTIRES')] if hasattr(head, '_cut') else []
    advice = 'Take the modifier off: the skin is dense enough. For more points build it with from_cuts(segments=, levels=)'
    remade = hasattr(head, '_cut') and len(mesh.data.vertices) != len(head.shape)      # a modifier that was applied, a remesh, a join
    rebuild = 'It was subdivided, remeshed, joined or cut: build it again with from_cuts, with segments= and levels= for more points'
    if smoothed: notes.append(should(f'{mesh.name} carries a {smoothed[0]} modifier: subdividing a head from cuts folds the small cap at the chin\'s tip', advice))
    if through_itself: notes.append(must(f'{through_itself} faces of {mesh.name} pass through the skin: it is folded on itself', advice if smoothed else rebuild if remade else 'Bring the control that was changed last back toward its neutral'))
    frame = _frame(head)
    if frame is None:
        notes.append(note(f'{mesh.name} could not be measured: it no longer has the points figure.Head built (joined, remeshed or cut)', rebuild if remade else 'Check the face before joining or remeshing it'))
        _say(quiet, notes, '', mesh.name, 'face')
        return {'width': None, 'eye_z': None, 'limits': [], 'left_out': [o.name for o in parts if o != mesh], 'notes': notes}
    P = _own(frame, mesh); faces = [tuple(p.vertices) for p in mesh.data.polygons]
    if sum(P[f[0]].dot(P[f[i]].cross(P[f[i + 1]])) for f in faces for i in range(1, len(f) - 1)) < 0: faces = [f[::-1] for f in faces]     # a mirrored transform, applied, turns the faces
    tree = BVHTree.FromPolygons(P, faces)
    front, drawn, ears_, left_out, joined = {}, [], [], [], []
    for o in parts:
        if o == mesh: continue
        bits = o.name.split('.'); kind, side = bits[0], next(('.' + b for b in bits[1:] if b in ('L', 'R')), '')
        if o.type != 'MESH' or kind not in _DRAWN + ('ear', 'ear in') + (_IN_SOCKET + ('mouth inside', 'mouth tongue') if sockets else ()):  # those two wait behind the skin
            left_out.append(o.name); continue
        V = _own(frame, o)
        xs_, zs_ = [v.x for v in V], [v.z for v in V]
        if (side and min(xs_) < -.03 and max(xs_) > .03) or (kind not in ('ear', 'ear in') and max(zs_) - min(zs_) > .25): joined.append(o.name); continue     # both sides, or a quarter of a head tall: several drawings in one
        if sockets and kind in _IN_SOCKET + ('mouth inside', 'mouth tongue'): front.setdefault(kind + side, []).extend((v.x, v.z) for v in V); continue
        if kind in ('ear', 'ear in'): ears_.append((o, V))
        else: drawn.append((o, V))
        front.setdefault(kind + side, []).extend((v.x, v.z) for v in V)
    if joined: notes.append(note(f'cannot be judged, several drawings in one object: {", ".join(joined[:6])}', 'Check the face before joining its parts'))
    else:
        for what, kinds_ in (('eyes', ('eye white', 'lash')), ('mouth', ('mouth',)), ('ears', ('ear',))):
            if not any(k.split('.')[0] in kinds_ for k in front): notes.append(note(f'no {what} given: nothing is said about them', f'Pass what figure.{what}() returned in parts'))
    if sockets: notes += _sockets(head, frame, [o for o in parts if o != mesh])
    sunk, off = [], []
    for o, V in drawn:
        under = far = 0
        for v in V:
            p, n, _, d = tree.find_nearest(v)
            if (v - p).dot(n) < -.001: under += 1
            elif d > .06: far += 1
        if under > .03 * len(V): sunk.append(o.name)
        if far > .03 * len(V): off.append(o.name)
    if sunk: notes.append(should(f'drawn on the face but sunk into it: {", ".join(sunk[:6])}', 'Keep them inside the face: bring eye_z, eye_x, mouth_z or their sizes toward neutral'))
    if off: notes.append(should(f'hanging off the face: {", ".join(off[:6])}', 'Keep them inside the outline of the face'))
    loose, gone = [], []
    for o, V in ears_:
        if o.name.startswith('ear in'): continue
        out = [(v - (t := tree.find_nearest(v))[0]).dot(t[1]) >= 0 for v in V]      # which points lie outside the skin: most of an ear does
        if all(out): loose.append(o.name)
        elif sum(out) < .6 * len(out): gone.append(o.name)
    if loose: notes.append(should(f'{", ".join(loose)} does not touch the head', 'Lower ear_out, or build the ears with figure.ears on this head'))
    if gone: notes.append(should(f'{", ".join(gone)} is swallowed by the head', 'Build the ears with figure.ears on this head'))
    box = lambda k: (min(x for x, _ in front[k]), max(x for x, _ in front[k]), min(z for _, z in front[k]), max(z for _, z in front[k]))
    def meet(a, b):
        A, B = box(a), box(b); return A[0] < B[1] and B[0] < A[1] and A[2] < B[3] and B[2] < A[3]
    odd, one = [], []
    for kind in _PAIRED:
        L_, R_ = front.get(kind + '.L'), front.get(kind + '.R')
        if bool(L_) != bool(R_): one.append(kind)
        elif L_:
            (a0, a1, b0, b1), (c0, c1, d0, d1) = box(kind + '.L'), box(kind + '.R')
            if abs((a0 + a1 + c0 + c1) / 2) > .03 or abs((b0 + b1 - d0 - d1) / 2) > (.06 if kind == 'brow' else .03): odd.append(kind)      # one brow is often raised a little on purpose
    if one: notes.append(should(f'there is only one of two: {", ".join(one)}', 'Draw both sides; figure.eyes and figure.ears do'))
    if odd: notes.append(should(f'left and right differ: {", ".join(odd)}', 'Move the one that was moved back, or mirror the other'))
    for o, V in ears_:
        if o.name.startswith('ear in'): continue
        middle = (min(v.z for v in V) + max(v.z for v in V)) / 2
        if not .2 < middle < .56: notes.append(should(f'{o.name} sits {middle:.2f} of the head above the chin: ears sit beside the eyes and nose', 'Build it with figure.ears on this head'))
        elif sum(v.z for v in V[:20]) > sum(v.z for v in V[-20:]): notes.append(should(f'{o.name} is upside down: its lobe is on top', 'Build it with figure.ears on this head'))
    crossed = []
    for k in ('mouth', 'lip', 'nose'):
        if k in front:
            x0, x1 = box(k)[:2]
            if abs(x0 + x1) / 2 > .03: crossed.append(f'the {k} is off the middle of the face')
            if x1 - x0 > .2: crossed.append(f'the {k} is wider than a face has room for')
    for side in ('.L', '.R'):
        white = front.get('eye white' + side)
        if not white: continue
        if min(abs(x) for x, _ in white) < .008: crossed.append('the eyes meet over the nose')
        x0, x1, z0, z1 = box('eye white' + side)
        lash_ = front.get('lash' + side)
        if lash_ and sum(z for _, z in lash_) / len(lash_) < (z0 + z1) / 2: crossed.append(f'the lash{side} lies under its eye')
        for k in ('iris', 'iris light', 'iris top', 'pupil'):
            got = front.get(k + side)
            if got and not (x0 < sum(x for x, _ in got) / len(got) < x1 and z0 < sum(z for _, z in got) / len(got) < z1): crossed.append(f'the {k}{side} lies off its eye')
        # the brow against the eye under it, column by column: a tilted brow may end lower than the top of the eye without touching it
        if any(z < max((wz for wx, wz in white if abs(wx - x) < .012), default=-9) + .004 for x, z in front.get('brow' + side, ())): crossed.append(f'the brow{side} lies on its eye')
        if 'nose' in front and meet('nose', 'eye white' + side): crossed.append('the nose lies on an eye')
    lips = [z for k in ('mouth', 'lip') for _, z in front.get(k, ())]
    if lips and max(lips) < .10: crossed.append('the mouth is drawn on the chin')
    if 'nose' in front and 'mouth' in front and box('mouth')[3] > box('nose')[2] - .004: crossed.append('the mouth reaches the nose')
    if crossed: notes.append(should(', '.join(dict.fromkeys(crossed)), 'Move eye_z, eye_x, brow_height, nose_z or mouth_z apart, or make the eyes smaller'))
    width = max(p.x for p in P) - min(p.x for p in P)
    whites = [front[k] for k in ('eye white.L', 'eye white.R') if k in front]
    eye_z = sum((min(z for _, z in w) + max(z for _, z in w)) / 2 for w in whites) / len(whites) if whites else None
    held = []
    if age is not None:
        years = age_of(age)['years']
        if years >= 15:
            held.append('width')
            if width > GROWN_HEAD: notes.append(note(f'{mesh.name} is {width:.2f} as wide as it is high: grown heads measure .66 to .73 on average. A head this round reads young', "figure.Head(age=...) narrows it, or face={'width': .9}"))
        if 6.9 <= years <= 9 and eye_z is not None:
            held.append('eyes')
            if eye_z >= CHILD_EYES: notes.append(note(f'the eyes are {eye_z:.2f} of the head above the chin: where grown people have them (.46 to .54); children of 7 have .35 to .42', "Lower them: figure.Head(age=...) does, or face={'eye_z': .4}"))
        if years >= 18 and eye_z is not None:
            held.append('eyes')
            if eye_z < GROWN_EYES: notes.append(note(f'the eyes are {eye_z:.2f} of the head above the chin: measured grown people have .46 to .54 on average, and eyes this low read young', "figure.Head(age=...) raises them, or face={'eye_z': .47}"))
    measured = _proportions(head, parts, P, faces, front, ears_) if limits and not joined else {}
    for k, (low, high, says) in limits.items():
        v = measured.get(k)
        if v is None or low <= v <= high: continue
        show = (lambda x: f'{x:.2f}') if k == 'eye_gap' else (lambda x: f'{100 * x:.1f} %') if k == 'relief' else (lambda x: f'{100 * x:.0f} %')
        usual = f'at least {show(low)}' if k in ('far_eye', 'relief') else f'{show(low)} to {show(high)}'
        notes.append(note(f'{says.format(show(v))}: a drawn anime face has {usual}', 'A head to match a drawing is built with figure.Head.from_cuts; what is drawn on it is placed with eyes(), mouth() and nose(), mm=True' ))
    aside = f' (not judged: {", ".join(left_out[:6])}{" ..." if len(left_out) > 6 else ""})' if left_out else ''
    _say(quiet, notes, f'{mesh.name}: the face is sound' + (f' (limits by age held: {", ".join(held)})' if held else '') + aside, mesh.name, 'face')
    return {'width': width, 'eye_z': eye_z, 'limits': held, 'left_out': left_out, 'notes': notes, **({'table': measured} if limits else {})}


def pose(joints, quiet=False):
    """Does the figure stand as a rig needs it: an A pose (arms 20 to 60 degrees under level) or a T pose (arms level), arms and legs nearly
    straight, each arm on its own side, both sides alike? Between 10 and 20 degrees it is neither, which is said. joints: body.joints, or a dictionary with shoulder, elbow, wrist, hip, knee and ankle, each .L and .R.
    Returns {'pose': 'A', 'T' or None, 'arms': degrees under level, 'notes'}. VRM and HumanIK ask for a T pose, Unreal and MetaHuman for an A
    pose, Mixamo and AccuRIG take either; no vendor publishes an exact angle for the A pose."""
    J = {k: Vector(v) for k, v in joints.items()}; notes = []; arms, r = [], {'pose': None, 'arms': None, 'notes': notes}
    missing = [k + s for k in ('shoulder', 'elbow', 'wrist', 'hip', 'knee', 'ankle') for s in ('.L', '.R') if k + s not in J]
    if missing: notes.append(must(f'joints that a pose is measured by are missing: {", ".join(missing[:6])}', 'Pass body.joints')); _say(quiet, notes, '', '', 'pose'); return r
    crossed = False
    def bend(a, b, c): return math.degrees((J[b] - J[a]).angle(J[c] - J[b], 0))
    for s in ('.L', '.R'):
        d = J['wrist' + s] - J['shoulder' + s]; out = d.x * (1 if s == '.L' else -1); arms.append(math.degrees(math.atan2(-d.z, math.hypot(d.x, d.y)))); ahead = math.degrees(math.atan2(abs(d.y), max(out, 1e-9)))
        if out < 0 and -out > .1 * d.length: notes.append(must(f'the arm{s} crosses the body: its wrist lies on the other side of its shoulder', 'Open the arms to the sides. If left and right are only exchanged: the character\'s left (.L) is +X when it faces -Y')); crossed = True
        elif ahead > 20: notes.append(should(f'the arm{s} reaches {ahead:.0f} degrees forward or back of the body', 'Bring it into the plane of the body: automatic weights and mirroring expect it there'))
        if bend('shoulder' + s, 'elbow' + s, 'wrist' + s) > 20: notes.append(should(f'the elbow{s} is bent by {bend("shoulder" + s, "elbow" + s, "wrist" + s):.0f} degrees in the rest pose', 'Straighten it to a few degrees: a bend in the rest pose is a bend in every clip'))
        if bend('hip' + s, 'knee' + s, 'ankle' + s) > 15: notes.append(should(f'the knee{s} is bent by {bend("hip" + s, "knee" + s, "ankle" + s):.0f} degrees in the rest pose', 'Straighten it to a few degrees'))
        leg = J['ankle' + s] - J['hip' + s]; wide = math.degrees(math.atan2(math.hypot(leg.x, leg.y), -leg.z))
        if wide > 20: notes.append(should(f'the leg{s} stands {wide:.0f} degrees from upright', 'Stand it under the hips, a little apart'))
    r['arms'] = sum(arms) / 2
    if abs(arms[0] - arms[1]) > 5: notes.append(should(f'the arms hang differently: {arms[0]:.0f} and {arms[1]:.0f} degrees under level', 'Build one side and mirror it'))
    if r['arms'] > 60: notes.append(must(f'the arms hang {r["arms"]:.0f} degrees under level, almost against the body: armpit and side cannot be told apart when it is skinned', 'Raise them to an A pose, 30 to 50 degrees under level (figure.body(arms=38))'))
    elif r['arms'] < -10: notes.append(must(f'the arms are raised {-r["arms"]:.0f} degrees over level: the shoulder is skinned in a shape it seldom has', 'Lower them to a T pose or an A pose'))
    elif 10 <= r['arms'] < 20: notes.append(should(f'the arms hang {r["arms"]:.0f} degrees under level: neither a T pose (level) nor an A pose (20 to 60)', 'Lower them to 30 to 50, or raise them level: retargeting takes either, and guesses at this'))
    elif not crossed: r['pose'] = 'T' if r['arms'] < 10 else 'A'
    _say(quiet, notes, f'{r["pose"]} pose, arms {r["arms"]:.0f} degrees under level', '', 'pose')
    return r


# Edited normals and the mouth: the two mixes of blender-art-director's references/targets.md that cannot work. The limits were measured:
# research_notes/Drawn game or film/face_normals.md.
SUNS = [[(math.sin(a) * .906, -math.cos(a) * .906, .423) for a in map(math.radians, range(0, 360, 5))],        # round the head, 25 degrees up
        [(math.cos(a) * .906, -.423, math.sin(a) * .906) for a in map(math.radians, range(0, 360, 5))]]        # over it, from one side to the other
SNAPS = .10            # of a face part or its front half: so much more changes between lit and shade in 5 degrees than without the edit
ASIDE = .05            # of a face part: turned over 75 degrees from its own normals. A head in a ball: 0; a ball round ears that stick out: .13
FAN = 15               # triangles meeting at one point at the mouth. Sound heads: 9 triangulated, collapsed or remeshed, 14 under a planar Decimate


def _face_parts(objects, kinds=None):
    """The parts that show a face: those listed in kinds={'face': [...]}, those figure.Head built, and those named as a head or a face."""
    said = list((kinds or {}).get('face', ()))
    return list(dict.fromkeys(o for o in [*said, *objects] if o.type == 'MESH' and (o in said or o.get('kit figure') == 'head' or finding.named(o.name, *KINDS['face']))))


NO_FACE = 'no face part was found, so neither the normals nor the mouth of a face were looked at: name it head or face, or say face=[object]'


def _eye_parts(objects, kinds=None): return [o for o in objects if o.type == 'MESH' and (o in (kinds or {}).get('eyes', ()) or finding.named(o.name, *KINDS['eyes']))]


def _outline(m): return m.type == 'SOLIDIFY' and m.use_flip_normals


def _unread(obj):
    """The note that an object cannot be looked at, or None. Modifiers are not worked out on what the viewport does not have: hidden from it, or
    in a collection that is hidden or excluded."""
    if not any(m.show_render and not _outline(m) for m in obj.modifiers): return None
    def there(c): return not (c.exclude or c.hide_viewport or c.collection.hide_viewport) and (obj.name in c.collection.objects or any(map(there, c.children)))
    if not obj.hide_viewport and there(bpy.context.view_layer.layer_collection): return None
    return note(f'{obj.name} was not looked at: it is hidden from the viewport, and its modifiers are not worked out there', 'Show it and check again', object=obj.name)


def _has_head(body):
    """Is there a head in the body's own mesh? A body of the kit ends at the neck, so one that reaches the middle of where its head goes has one joined to it."""
    at, size = getattr(body, 'head_at', None), getattr(body, 'head_size', None)
    if at is None or not size: return True
    return max((body.mesh.matrix_world @ v.co).z for v in body.mesh.data.vertices) > at[2] + .5 * size


@contextlib.contextmanager
def _as_rendered(obj):
    """The mesh of the object as a render shows it (its render modifiers and levels, a drawn outline left out), for a while. Nothing stays changed."""
    held, me = [], None
    try:
        for m in obj.modifiers:
            held.append((m, 'show_viewport', m.show_viewport)); m.show_viewport = m.show_render and not _outline(m)
            if m.type in ('SUBSURF', 'MULTIRES'): held.append((m, 'levels', m.levels)); m.levels = m.render_levels
        dg = bpy.context.evaluated_depsgraph_get(); dg.update(); me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
        yield me
    finally:
        for m, key, value in reversed(held): setattr(m, key, value)
        if me: bpy.data.meshes.remove(me)
        bpy.context.view_layer.update()


def _read(items, key, kind=float, wide=1):
    import numpy as np
    out = np.empty(len(items) * wide, np.float32 if kind is float else np.int32 if kind is int else bool); items.foreach_get(key, out)
    return (out.astype(float) if kind is float else out).reshape((-1, wide) if wide > 1 else -1)


def _labels(n, a, b):
    """For n things joined in pairs (a[i], b[i]): one number for each group that hangs together."""
    import numpy as np
    of = np.arange(n)
    while True:
        was = of.copy(); low = np.minimum(of[a], of[b]); np.minimum.at(of, a, low); np.minimum.at(of, b, low); of = of[of]
        if (of == was).all(): return of


def _shape(obj, me):
    """What both checks read of a mesh, in the world: points (points closer than a hundred-thousandth of the size are one place, as a file splits
    them at hard edges), faces, and which loop belongs to which face."""
    import numpy as np
    M = np.array(obj.matrix_world, float); co = _read(me.vertices, 'co', wide=3) @ M[:3, :3].T + M[:3, 3]
    place = np.unique(np.round(co / (max(np.ptp(co, axis=0).max(), 1e-12) * 1e-5)), axis=0, return_inverse=True)[1].ravel()
    turn = np.array(obj.matrix_world.to_3x3().inverted_safe().transposed(), float)

    def world(n):
        n = n @ turn.T; long = np.linalg.norm(n, axis=1)[:, None]
        return np.divide(n, long, out=np.zeros_like(n), where=long > 0)
    total = _read(me.polygons, 'loop_total', int); face = np.repeat(np.arange(len(total)), total)
    at = place[_read(me.loops, 'vertex_index', int)]; follow = np.arange(len(face)) + 1; start = _read(me.polygons, 'loop_start', int)
    follow[start + total - 1] = start
    return co, place, at, face, at[follow], total, start, _read(me.polygons, 'area'), world


def _normals(obj):
    """(edited, [own, own pulled to the large flat faces], share of the surface, in the front half, in the largest piece), all per corner, of the
    object as it renders, or None when no normals were edited. The front half is the one toward -Y."""
    import numpy as np
    with _as_rendered(obj) as me:
        if not me.has_custom_normals or not me.polygons: return None
        co, place, at, face, after, total, start, area, world = _shape(obj, me); places = int(place.max()) + 1
        shell = [i for i, m in enumerate(me.materials) if m and m.name.startswith('ink ')]
        share = (area / total * ~np.isin(_read(me.polygons, 'material_index', int), shell))[face]
        piece = _labels(places, at, after)[at]
        middle = (co[:, 1].min() + co[:, 1].max()) / 2; front = (np.bincount(face, weights=co[_read(me.loops, 'vertex_index', int), 1]) / total < middle)[face]
        flat = _read(me.polygons, 'normal', wide=3)
        pull = np.zeros((places, 3)); np.add.at(pull, at, (flat * area[:, None] * ((area / max(area.max(), 1e-300)) ** 4)[:, None])[face])      # by area, strongly, and never against a fixed floor
        edited = _read(me.corner_normals, 'vector', wide=3)
        me.attributes.remove(me.attributes['custom_normal']); me.update(); own = _read(me.corner_normals, 'vector', wide=3)
        long = np.linalg.norm(pull, axis=1)[:, None]; broad = np.divide(pull, long, out=np.zeros_like(pull), where=long > 0)[at]
        broad[(broad == 0).all(1)] = own[(broad == 0).all(1)]
        main = piece == np.bincount(piece, weights=share).argmax()
        return world(edited), [world(own), world(broad)], share / max(share.sum(), 1e-300), front, main


def _jump(normals, share):
    """The largest share of the surface that changes between lit and shade from one sun to the next, on either way round."""
    import numpy as np
    worst = 0.0
    for way in SUNS:
        lit = np.array([share[normals @ np.array(s) > .02].sum() for s in way])
        worst = max(worst, float(np.abs(lit - np.roll(lit, 1)).max()))
    return worst


def _measure(obj, snap=True):
    """(jump as edited, jump without the edit, share turned far aside) of a face part, or None when no normals were edited. The jump is the worse
    of the whole part and its front half, so that a small drawn patch is not lost in the back of a head. Without the edit is the larger of the mesh's
    own normals and those pulled to its large faces: a flat face of a box turns lit at once because it is flat. Aside is counted on the largest
    piece only, so that glasses or a mask joined to a head are not taken for a part of its shape. snap=False leaves the jump out."""
    import numpy as np
    got = _normals(obj)
    if got is None: return None
    edited, without, share, front, main = got
    halves = [share] + ([share * front / (share * front).sum()] if (share * front).sum() else [])
    now, was = max(((_jump(edited, s), max(_jump(n, s) for n in without)) for s in halves), key=lambda v: v[0] - v[1]) if snap else (0.0, 0.0)
    turned = (edited * without[0]).sum(1) < math.cos(math.radians(75))
    return now, was, float(share[turned & main].sum() / max(share[main].sum(), 1e-300))


def face_shade(objects, target=None, quiet=False):
    """Do the edited normals of these face parts hold up under a sun that moves round the head and over it? Edited normals are no fault in
    themselves: a ball or an egg (toon.round_normals) gives one clean edge that moves smoothly. Flat groups of one direction turn from lit to shade
    at once: a should fix for a stated game target, a note with none stated, and nothing for 'drawn' and 'film', which light a face on purpose. A
    ball over a part that sticks out lights that part as if it were the ball, under a fixed light too: a note for every target. A drawn patch on
    under about a fifth of the front is not found, and the front is taken toward -Y."""
    finding.target(target); notes = []; moving = target not in ('drawn', 'film')
    why = 'the game target has a free camera and a sun that moves' if target else 'this holds for a game with a sun that moves, and no target is stated'
    for o in objects:
        if hidden := _unread(o): notes.append(hidden); continue
        got = _measure(o, moving)
        if got is None: continue
        now, was, aside = got
        if now - was > SNAPS:
            notes.append((should if target else note)(f'the edited normals of {o.name} make {now:.0%} of the face change between lit and shade as the sun turns 5 degrees ({was:.0%} without the edit): shapes drawn for one light snap on and off, and {why}',
                                                      "Round them (toon.round_normals), which moves smoothly, or say target='drawn' and keep the light fixed", object=o.name))
        if aside > ASIDE:
            notes.append(note(f'{aside:.0%} of {o.name} has its normal turned more than 75 degrees from the surface: such a part, an ear in a ball, is shaded by a shape it does not have, dark toward the sun and lit from behind',
                              'Round the head without the parts that stick out, or make them parts of their own', object=o.name))
    return _say(quiet, notes, 'the face normals hold up under a sun that moves', '', 'face_shade')


def _mouth_fan(obj, eyes=(), front=None):
    """(most triangles that meet at one point in the mouth area, whether the normals there were edited). The mouth area lies under the eyes when
    they are given, else in the lower middle of the part. front: the way the face looks; default from the eyes, else the object's own -Y."""
    import numpy as np
    with _as_rendered(obj) as me:
        if not me.polygons: return 0, False
        co, place, at, face, after, total, start, area, world = _shape(obj, me)
        centres = np.array([sum((e.matrix_world @ Vector(c) for c in e.bound_box), Vector()) / 8 for e in eyes], float)
        flat = lambda v: v * (1, 1, 0) / np.linalg.norm(v * (1, 1, 0)) if np.linalg.norm(v * (1, 1, 0)) > 1e-9 else None
        middle = (co.min(0) + co.max(0)) / 2
        way = [np.array(front, float)] if front is not None else [*([centres.mean(0) - middle] if len(centres) else []), np.array(obj.matrix_world.to_3x3() @ Vector((0, -1, 0))), np.array((0., -1, 0))]
        ahead = next(v for v in map(flat, way) if v is not None); side = np.cross(ahead, (0, 0, 1))
        u, h = co @ side, co[:, 2]
        if len(centres):                                    # the spread of the eyes is the measure: the mouth is a quarter to one and a half of it below them
            eu = centres @ side; wide = np.ptp(eu) if np.ptp(eu) > 1e-9 else .6 * max(max(e.dimensions) for e in eyes); eh = centres[:, 2].mean()
            area_here = (np.abs(u - eu.mean()) <= .6 * wide) & (h < eh - .25 * wide) & (h > eh - 1.6 * wide); least = 1.5 * wide
        else:
            area_here = (np.abs(u - (u.min() + u.max()) / 2) <= .25 * np.ptp(u)) & (h <= h.min() + .45 * np.ptp(h)); least = .5 * np.ptp(u)
        vertex = _read(me.loops, 'vertex_index', int); spot = np.zeros(int(place.max()) + 1, bool); spot[place[area_here]] = True
        tri = (total == 3)[face]; many = np.bincount(at[tri], minlength=len(spot))
        faces_of = _read(me.polygons, 'normal', wide=3); normals = world(faces_of); piece = _labels(len(spot), at, after)[at]
        for i in sorted(np.flatnonzero(spot & (many >= FAN)), key=lambda i: -many[i]):
            loops = np.flatnonzero(tri & (at == i)); around = normals[face[loops]]; big = area[face[loops]]
            mean = (around * big[:, None]).sum(0); mean /= max(np.linalg.norm(mean), 1e-300)
            # toward the front, nearly flat (a nose comes to a point), and on the head itself (a muzzle ball set on it is a narrow piece of its own)
            if mean @ ahead <= .5 or big[around @ mean >= math.cos(math.radians(35))].sum() < .7 * big.sum() or np.ptp(u[vertex[piece == piece[loops[0]]]]) < least: continue
            if not me.has_custom_normals: return int(many[i]), False
            edited = world(_read(me.corner_normals, 'vector', wide=3)[loops])
            me.attributes.remove(me.attributes['custom_normal']); me.update(); own = world(_read(me.corner_normals, 'vector', wide=3)[loops])
            return int(many[i]), bool(((edited * own).sum(1) < math.cos(math.radians(3))).mean() > .5)
        return 0, False


def mouth_fan(objects, quiet=False, eyes=(), front=None):
    """A mouth built as a fan of triangles needs edited normals, or the light breaks into a star round it (the source of references/targets.md
    says so, and research_notes shows it; the kit builds no such mouth, so this is for a head from elsewhere or made by hand). Reports a point in
    the mouth area where FAN or more triangles meet, nearly flat, with the mesh's own normals. eyes: the eye objects, which say where the front
    and the mouth are, needed for a head in one mesh with its body; front: the way the face looks, when neither they nor -Y say it. Not found: a
    fan of long four-sided faces, one on a steep snout, and one on a piece much narrower than the head."""
    notes = []
    for o in objects:
        if hidden := _unread(o): notes.append(hidden); continue
        n, edited = _mouth_fan(o, eyes, front)
        if n >= FAN and not edited:
            notes.append(should(f'{n} triangles meet at one point at the mouth of {o.name} and its normals are not edited: the light breaks into a star there',
                                'Lay the mouth in rings of quads, or edit its normals (toon.round_normals)', object=o.name))
    return _say(quiet, notes, 'no fan of triangles at a mouth with unedited normals', '', 'mouth_fan')


def check(body, clothes=(), parts=(), quiet=False, adult=None, json=None, hero=False, needs=('eyes', 'brows', 'hair', 'clothes'), kinds={}, age=None, head=None, target=None, front=None):
    """body: what figure.body() or figure.retopo() returns (or any object with .mesh, .bones and optionally .joints, .head_size; a light
    skin also has .source, and is then checked against it with fit and loops). clothes: garments that must stay outside the skin. parts: other objects that stand with the figure (head, hair, shoes) for the stance check. adult: passed to anatomy(); False for a figure that is stylised on purpose (wide shoulders, long legs), so that it is not held to the measured adult ranges.
    age: what the figure is meant to be, a preset of figure.body or years. Then by_age() is run too (head: the head's height, chin to crown,
    where the body does not carry it), and anatomy() holds the floors of that age and compares the body with the kit's child of that age. It is never guessed.
    target: 'game', 'drawn' or 'film', for face_shade; without it the one written on the parts (hero.mark). front: the way the face looks, for mouth_fan.
    hero: True for a character that others will rig, dress and repaint: it is then also held to segments (needs= says which parts the design has, kinds= which object is what) and pose. Returns all notes."""
    notes = []; years = None
    if age is not None:
        got = by_age(body, age, head, quiet=True); notes += got['notes']; years = got['age']
    if getattr(body, 'bones', None):
        notes += skeleton(body.bones, quiet=True); notes += proportions(body.bones, getattr(body, 'head_size', None), quiet=True)['notes']
    notes += stance([body.mesh, *parts], quiet=True); notes += sides(body.mesh, quiet=True)['notes']
    if getattr(body, 'joints', None): notes += inside(body.mesh, body.joints, quiet=True); notes += parted(body.mesh, body.joints, quiet=True)['notes']
    if getattr(body, 'joints', None) and 'hip.L' in body.joints and 'shoulder.L' in body.joints and not getattr(body, 'source', None): notes += anatomy(body, adult, quiet=True, age=years)['notes']
    if getattr(body, 'source', None):                       # a light skin from figure.retopo: does it follow its body, and has it rings at the joints?
        notes += fit(body.mesh, body.source, getattr(body, 'head_size', None), quiet=True)['notes']; notes += loops(body.mesh, body.bones, quiet=True)['notes']
    for c in clothes: notes += through(c, body.mesh, quiet=True)['notes']
    whole = [body.mesh, *parts]; shown = _face_parts(whole, kinds); aim, wrong = finding.stated(whole, target)
    eyed = _eye_parts(whole, kinds); mouths = list(dict.fromkeys([*shown, *([body.mesh] if eyed else [])]))      # the eyes find the mouth of a head in one mesh with its body
    if not shown and _has_head(body): notes.append(note(NO_FACE.replace('face=[object]', "kinds={'face': [object]}"), object=body.mesh.name))
    notes += wrong + face_shade(shown, aim, quiet=True) + mouth_fan(mouths, quiet=True, eyes=eyed, front=front)
    if hero:
        notes += segments(body, clothes, parts, needs, quiet=True, kinds=kinds)['notes']
        if getattr(body, 'joints', None): notes += pose(body.joints, quiet=True)['notes']
    _say(quiet, notes, f'{body.mesh.name}: the figure is sound', body.mesh.name, 'check')
    if json: finding.write(json, notes)                     # with the stamp (finding.py)
    return notes
