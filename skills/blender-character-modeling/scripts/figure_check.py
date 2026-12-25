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
    fc.loops(body.mesh, body.bones)                   # rings of edges round each joint: what a bend folds along
    fc.fit(light.mesh, body.mesh, body.head_size)     # how closely a light skin from figure.retopo follows the body

Each note names the fault and the cure. What each looks like later is in references/pitfalls.md.
"""
import math
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

SIDES = (('.L', '.R'), ('.l', '.r'), ('_L', '_R'), ('_l', '_r'), ('Left', 'Right'))


def other_side(name):
    for a, b in SIDES:
        for x, y in ((a, b), (b, a)):
            if name.endswith(x): return name[:-len(x)] + y
    return None


def _say(quiet, notes, good):
    if not quiet: [print('  -', n) for n in notes] or print(good)
    return notes


def skeleton(bones, quiet=False):
    """bones: {name: (head, tail, parent)} as figure.body().bones and motion.rig take it. Checks what a rig cannot repair afterwards."""
    notes = []; B = {k: (Vector(h), Vector(t), p) for k, (h, t, p) in bones.items()}
    if not B: return ['no bones']
    size = max(max(max(h.z, t.z) for h, t, _ in B.values()) - min(min(h.z, t.z) for h, t, _ in B.values()), 1e-6)
    seen = set()
    for n, (h, t, p) in B.items():
        if p is not None and p not in seen: notes.append(f'{n} names its parent {p} before {p} is listed: list parents first' if p in B else f'{n} names a parent that does not exist: {p}')
        seen.add(n)
    roots = [n for n, (_, _, p) in B.items() if p is None]
    if len(roots) > 1: notes.append(f'{len(roots)} bones have no parent ({", ".join(roots[:6])}): give the skeleton one root, so one bone moves the whole character and engines accept it')
    short = [n for n, (h, t, _) in B.items() if (t - h).length < 1e-4 * size]
    if short: notes.append(f'bones with no length: {", ".join(short[:6])}. Blender deletes them, and everything parented to them is lost')
    lone = sorted(n for n in B if other_side(n) and other_side(n) not in B)
    if lone: notes.append(f'side bones without a partner: {", ".join(lone[:8])}. Mirroring of poses and weights needs both .L and .R')
    wrong = sorted(n for n, (h, t, _) in B.items() if n.endswith(('.L', '_L', 'Left')) and (h.x + t.x) < -0.02 * size)
    if wrong: notes.append(f'{", ".join(wrong[:6])} lie on -X. The character\'s own left is +X when it faces -Y (toward the front view): swap the names, or pose mirroring and engine retargeting work backwards')
    crooked = []
    for n, (h, t, _) in B.items():
        o = other_side(n)
        if o in B and h.x > 0:
            oh, ot, _ = B[o]
            if (Vector((-h.x, h.y, h.z)) - oh).length > 0.01 * size or (Vector((-t.x, t.y, t.z)) - ot).length > 0.01 * size: crooked.append(n)
    if crooked: notes.append(f'left and right do not mirror each other: {", ".join(crooked[:6])}. Build one side and mirror it, or the same pose bends the two sides differently')
    off = sorted(n for n, (h, t, _) in B.items() if not other_side(n) and max(abs(h.x), abs(t.x)) > 0.01 * size and any(k for k in B if other_side(k)))
    if off: notes.append(f'{", ".join(off[:6])} carry no side in the name but sit off the centre line: name them .L or .R, or move them onto x = 0')
    child = {}
    for n, (_, _, p) in B.items(): child.setdefault(p, []).append(n)
    straight = []
    for n, (h, t, p) in B.items():                          # two-bone limbs: the middle joint must sit off the line, or IK cannot choose a direction
        if p in B and any(w in n.lower() for w in ('shin', 'forearm', 'calf', 'lower')):
            a, b = (B[p][1] - B[p][0]).normalized(), (t - h).normalized()
            if a.angle(b, 0) < math.radians(0.5): straight.append(f'{p} and {n}')
    if straight: notes.append(f'perfectly straight limbs: {"; ".join(straight[:4])}. Move the knee a little forward and the elbow a little back: IK needs the hint, and a straight limb also looks stiff')
    gap = sorted(n for n, (h, t, p) in B.items() if p in B and B[p][2] is not None and (h - B[p][1]).length > 0.25 * size)
    if gap: notes.append(f'{", ".join(gap[:6])} start far from the end of their parent: check the points were not swapped')
    return _say(quiet, notes, f'skeleton is sound ({len(B)} bones)')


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
    if not pts: return ['nothing to measure']
    lo, hi = min(p.z for p in pts), max(p.z for p in pts); h = max(hi - lo, 1e-6)
    if lo - ground > 0.01 * h: notes.append(f'the figure floats {lo - ground:.3f} m above the ground: lower it, or shadows and contact give it away at once')
    if ground - lo > 0.01 * h: notes.append(f'the figure is sunk {ground - lo:.3f} m into the ground: raise it so the soles rest on z = {ground:g}')
    cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2
    if abs(cx) > 0.02 * h: notes.append(f'the figure stands {cx:+.3f} m off the centre line: keep it on x = 0 so mirror tools and the rig\'s .L and .R work')
    wide, deep = max(p.x for p in pts) - min(p.x for p in pts), max(p.y for p in pts) - min(p.y for p in pts)
    if h < max(wide, deep) * 0.5: notes.append('the figure is wider than it is tall: is it lying down, or is Y up instead of Z?')
    return _say(quiet, notes, f'stands on the ground, {h:.2f} m tall')


def sides(mesh, tolerance=None, quiet=False):
    """The share of points that have a partner mirrored across x = 0. 1.0 is a perfectly symmetric mesh. Returns {'share', 'notes'}."""
    bpy.context.view_layer.update(); M = mesh.matrix_world; P = [M @ v.co for v in mesh.data.vertices]
    if not P: return {'share': 1.0, 'notes': []}
    size = max((max(p[i] for p in P) - min(p[i] for p in P)) for i in range(3)); tol = tolerance or 0.004 * size
    tree = KDTree(len(P)); [tree.insert(p, i) for i, p in enumerate(P)]; tree.balance()
    step = max(1, len(P) // 8000); S = P[::step]
    ok = sum(tree.find(Vector((-p.x, p.y, p.z)))[2] <= tol for p in S); share = ok / len(S); notes = []
    if share < 0.97: notes.append(f'{mesh.name}: only {share:.0%} of the points match their mirror image. If the character is meant to be symmetric, model one half with a Mirror modifier; weights and poses then mirror too')
    _say(quiet, notes, f'{mesh.name}: {share:.0%} symmetric')
    return {'share': share, 'notes': notes}


def _tree(obj):
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); ev = obj.evaluated_get(dg); me = ev.to_mesh(); M = obj.matrix_world
    me.calc_loop_triangles(); t = BVHTree.FromPolygons([M @ v.co for v in me.vertices], [tuple(x.vertices) for x in me.loop_triangles]); ev.to_mesh_clear()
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
    if share > 0.02 and deep > 0.0005: notes.append(f'{share:.0%} of {garment.name} lies under the skin, up to {deep * 1000:.0f} mm deep: the body will show through. Grow the garment with a larger gap, or hide the skin beneath with a Mask modifier')
    _say(quiet, notes, f'{garment.name}: clear of the skin')
    return {'share': share, 'depth': deep, 'notes': notes}


def inside(mesh, joints, quiet=False):
    """Joints must sit inside the flesh they bend. joints: {name: point}. A joint outside the skin (or a mesh that is not closed) bends badly."""
    bpy.context.view_layer.update(); tree = _tree(mesh)
    out = sorted(n for n, p in joints.items() if not _within(tree, p)); notes = []
    if out: notes.append(f'joints outside the skin of {mesh.name}: {", ".join(out[:8])}. Move them to the middle of the limb, where a real joint is, or the skin swings round them instead of bending')
    return _say(quiet, notes, f'{mesh.name}: all {len(joints)} joints lie inside the skin')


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
    if joined > 0.5: notes.append(f'the legs of {mesh.name} are one skin for {joined:.1f} hip widths below the hip joints (a crotch sits at about a quarter): they cannot move apart, and a step tears the strip between them. Model them with a gap between them (figure.body keeps one) before the skins are fused')
    _say(quiet, notes, f'{mesh.name}: the legs part {joined:.2f} hip widths below the hip joints')
    return {'joined': float(joined), 'notes': notes}


def loops(mesh, bones, parts=('upper arm', 'forearm', 'thigh', 'shin'), quiet=False):
    """How many rings of edges go round each joint? A joint folds cleanly along edges that run round the limb there: three is the usual least,
    one on the joint and one each side. Returns {'rings': {bone: count}, 'notes'}. A ring is a closed chain of edges that lie across the bone
    and go once round it, within three limb radii of the joint at the head of that bone. parts: the bones to look at, by the first word of
    their names. A skin fused by a voxel remesh has rings only where a limb happens to run along an axis; figure.retopo lays them at every
    joint. Bones are world points: a mesh moved away from its bones is reported, not counted."""
    bpy.context.view_layer.update(); M = mesh.matrix_world; me = mesh.data; P = [M @ v.co for v in me.vertices]; rings = {}; notes = []; tree = _tree(mesh)
    out = sorted(name for name, (head, tail, parent) in bones.items() if name.split('.')[0] in parts and not _within(tree, Vector(head).lerp(Vector(tail), .3)))
    if out:                                                 # one bone outside means the count for the others would be of the wrong place too
        notes.append(f'{", ".join(out[:8])} does not lie inside {mesh.name}: the mesh was moved, turned or scaled away from its bones, and rings cannot be counted. Apply the transform and move the bones with it')
        _say(quiet, notes, ''); return {'rings': {}, 'notes': notes}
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
        if n < 3: notes.append(f'{n} rings of edges round the joint at the head of {name} on {mesh.name}: it has nothing to fold along, and creases in close-up. Lay a skin with loops over it (figure.retopo), or keep this one for stills and soft bends')
    _say(quiet, notes, f'{mesh.name}: at least {min(rings.values()) if rings else 0} rings of edges round each of {len(rings)} joints')
    return {'rings': rings, 'notes': notes}


def fit(light, source, head=None, quiet=False):
    """How well does a light skin follow the skin it was laid over? Returns {'gap': the furthest the two lie apart, in head sizes, measured
    both ways (a part of the source the light skin misses, and a point of the light skin that has left the source), 'mean': how far the
    source lies from the light skin on average, 'folded': faces of the light skin that face into the body, 'notes'}. head: the head size
    (body.head_size); a seventh of the height if not given."""
    bpy.context.view_layer.update(); tree = _tree(light); M = source.matrix_world; me = source.data; step = max(1, len(me.vertices) // 6000)
    pts = [M @ me.vertices[i].co for i in range(0, len(me.vertices), step)]; far = [tree.find_nearest(p)[3] for p in pts]; head = head or (max(p.z for p in pts) - min(p.z for p in pts)) / 7
    back = _tree(source); L = light.matrix_world; R = L.to_3x3(); folded = 0; out = max((back.find_nearest(L @ v.co)[3] for v in light.data.vertices), default=0.0)
    for p in light.data.polygons:
        c = L @ p.center; n = (R @ p.normal).normalized(); hit = back.find_nearest(c)
        if hit[0] is not None and hit[1].dot(n) < -.2: folded += 1
    miss, out, mean = max(far) / head, out / head, sum(far) / len(far) / head; gap = max(miss, out); notes = []
    if miss > .12: notes.append(f'{source.name} lies up to {miss:.2f} head sizes from {light.name}: the light skin cuts a corner or misses a part. Subdivide once more; thick limbs or arms held away from the A-pose need it')
    if out > .12: notes.append(f'a point of {light.name} lies {out:.2f} head sizes off {source.name}: it was moved after the skin was laid, or the body changed. Lay the skin again')
    if folded: notes.append(f'{folded} faces of {light.name} face into the body: rings have crossed each other. Thin limbs, arms close to the body and a coarse source do this: build the body nearer its defaults, or mend those faces by hand')
    _say(quiet, notes, f'{light.name}: follows {source.name} within {gap:.2f} head sizes, {mean:.3f} on average')
    return {'gap': gap, 'mean': mean, 'folded': folded, 'notes': notes}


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
            if tip > hip + 0.03 * H: notes.append(f'arms end {tip - hip:.2f} m above the hip joint when hanging: too short for anything but a toy build. Fingertips reach mid-thigh on a person')
            elif tip < knee: notes.append('arms reach below the knee when hanging: too long, unless that is the design')
    if out['heads'] and out['legs'] is not None:
        if out['heads'] >= 7 and out['legs'] < 0.44: notes.append(f'{out["heads"]:.1f} heads tall but the legs are {out["legs"]:.0%} of the height: an adult\'s hip joint sits near the middle (47 to 50 %). Short legs on an adult head count read as a mistake, not a style')
        if out['heads'] <= 4 and out['legs'] > 0.46: notes.append(f'{out["heads"]:.1f} heads tall with legs {out["legs"]:.0%} of the height: a small or chibi figure reads better with a long body and short legs (30 to 40 %)')
    for n in B:
        o = other_side(n)
        if o in B and n.endswith(('.L', '_L', 'Left')):
            a, b = (B[n][1] - B[n][0]).length, (B[o][1] - B[o][0]).length
            if abs(a - b) > 0.02 * max(a, b): notes.append(f'{n} is {a:.3f} m and {o} is {b:.3f} m: limbs of different length'); break
    if not quiet:
        print('  ' + ', '.join(f'{k} {v:.2f}' for k, v in out.items() if isinstance(v, float))); [print('  -', n) for n in notes]
    out['notes'] = notes
    return out


def check(body, clothes=(), parts=(), quiet=False):
    """body: what figure.body() or figure.retopo() returns (or any object with .mesh, .bones and optionally .joints, .head_size; a light
    skin also has .source, and is then checked against it with fit and loops). clothes: garments that must stay outside the skin. parts: other objects that stand with the figure (head, hair, shoes) for the stance check. Returns all notes."""
    notes = []
    if getattr(body, 'bones', None):
        notes += skeleton(body.bones, quiet=True); notes += proportions(body.bones, getattr(body, 'head_size', None), quiet=True)['notes']
    notes += stance([body.mesh, *parts], quiet=True); notes += sides(body.mesh, quiet=True)['notes']
    if getattr(body, 'joints', None): notes += inside(body.mesh, body.joints, quiet=True); notes += parted(body.mesh, body.joints, quiet=True)['notes']
    if getattr(body, 'source', None):                       # a light skin from figure.retopo: does it follow its body, and has it rings at the joints?
        notes += fit(body.mesh, body.source, getattr(body, 'head_size', None), quiet=True)['notes']; notes += loops(body.mesh, body.bones, quiet=True)['notes']
    for c in clothes: notes += through(c, body.mesh, quiet=True)['notes']
    return _say(quiet, notes, f'{body.mesh.name}: the figure is sound')
