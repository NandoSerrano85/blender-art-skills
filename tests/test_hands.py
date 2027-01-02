"""Hands that hold things: the poses as one table (motion.hand), a prop held by its grip (motion.hold), the checks of a held prop
(rig_check.grip) and of a hand's proportions (figure_check.hands), and the hands a new clip and a built hero start with.

    python tests/test_hands.py            (or)  blender -b -P tests/test_hands.py
"""
import math

SECONDS = 150

from harness import case, expect, main, metric, near, out, use

use('blender-textures', 'blender-modeling', 'blender-cel-shading', 'blender-character-animation', 'blender-character-modeling', 'blender-art-director')
import bpy, bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import figure as f, figure_check as fc, hands, hero, motion as m, rig_check as rc

FOUR = ('index', 'middle', 'ring', 'little')


def built(heads=6, fingers=True, rigged=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    body = f.body(1.6, heads); light = f.retopo(body, fingers=fingers)
    if not rigged: return light, None
    rig = m.rig('r', light.bones); m.bind_auto(light.mesh, rig); return light, rig


def sword(thick=.032, name='sword'):
    """A grip along Z, a guard over it, and the empty that says where it is held."""
    def part(n, r, z0, z1):
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=r, radius2=r, depth=z1 - z0, matrix=Matrix.Translation((0, 0, (z0 + z1) / 2)))
        me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(n, me); bpy.context.scene.collection.objects.link(o); return o
    grip = part(name, thick / 2, -.07, .062); guard = part(name + ' guard', .038, .062, .076); at = bpy.data.objects.new(name + ' grip', None); bpy.context.scene.collection.objects.link(at)
    guard.parent = at.parent = grip; return grip


def said(notes, *words): return any(all(w in str(n) for w in words) for n in notes if n.severity == 'must fix')


def shoved(rig, side, prop, by):
    """The notes of the grip check with the prop moved `by` metres from where it was held, in the hand's own frame."""
    was = prop.matrix_world.copy(); turn = (rig.matrix_world @ rig.pose.bones['hand.' + side].matrix @ rig.data.bones['hand.' + side].matrix_local.inverted()).to_3x3()
    prop.matrix_world = Matrix.Translation(turn @ by) @ was; bpy.context.view_layer.update()
    notes = rc.grip(rig, prop, side, quiet=True)['notes']; prop.matrix_world = was; bpy.context.view_layer.update(); return notes


def posed(rig, side):
    """The skin of one hand as it is posed: points, triangles and the bone each point follows most, and the hand's own directions."""
    bpy.context.view_layer.update(); mesh = hands._finger_skins(rig, side)[0]; V, F = rc._mesh_of([mesh], Matrix.Identity(4)); h = hands.Hand(rig, side)
    names = {g.index: g.name for g in mesh.vertex_groups}; of = [max(((g.weight, names[g.group]) for g in v.groups), default=(0, ''))[1] for v in mesh.data.vertices]
    turn = rig.pose.bones['hand.' + side].matrix @ rig.data.bones['hand.' + side].matrix_local.inverted(); R = turn.to_3x3()
    return V, F, of, turn @ h.wrist, R @ h.along, R @ h.side_, R @ h.back, h.long


def windows(rig, side):
    """Rays straight from the thumb side through the fingers: the places that miss the hand and that it shuts in all round, where light comes through."""
    V, F, _, wrist, along, thumbward, back, long = posed(rig, side); tree = BVHTree.FromPolygons(V, F); step = long / 90
    lit = {(i, j): tree.ray_cast(wrist + along * i * step + back * j * step + thumbward * long, -thumbward, 2 * long)[0] is None for i in range(22, 90) for j in range(-45, 27)}
    by = lambda k: ((k[0] + a, k[1] + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    seen = {k for k in lit if lit[k] and any(q not in lit for q in by(k))}; todo = list(seen)
    while todo:
        for q in by(todo.pop()):
            if lit.get(q) and q not in seen: seen.add(q); todo.append(q)
    return sum(lit.values()) - len(seen)


def beak(rig, side):
    """How far the thumb's skin reaches out past the outline of the rest of the hand, seen from the thumb side, toward the front: a share of the hand."""
    V, _, of, wrist, _, _, back, long = posed(rig, side); thumb = {f'thumb 2.{side}', f'thumb 3.{side}'}; rest = {'hand.' + side, *(f'{f} {k}.{side}' for f in hands.FINGERS for k in (1, 2, 3))}
    front = lambda names: max((p - wrist).dot(-back) for p, n in zip(V, of) if n in names)
    return (front(thumb) - front(rest)) / long


def lies(rig, side, pose):
    """The thumb of a closed hand: how far its tip is from the middle bones of the fingers, as a share of the hand, how far it stands above their
    middle knuckles, and the bends of its two joints in degrees."""
    V, _, _, wrist, along, _, _, long = posed(rig, side); P = rig.pose.bones; tip = P[f'thumb 3.{side}'].tail
    def off(a, b): return (tip - a.lerp(b, max(0, min(1, (tip - a).dot(b - a) / (b - a).length_squared)))).length
    two = ('index', 'middle')
    d = [P[f'thumb {k}.{side}'].tail - P[f'thumb {k}.{side}'].head for k in (1, 2, 3)]
    return (min(off(P[f'{f} 2.{side}'].head, P[f'{f} 2.{side}'].tail) for f in two) / long, max((tip - P[f'{f} 2.{side}'].head).dot(along) for f in two) / long,
            [math.degrees(d[i].angle(d[i + 1])) for i in (0, 1)])


def tips(rig, side):
    """How far the last bone's skin of each finger stands in front of the palm, in millimetres; below zero it has passed into it."""
    V, F, of, _, _, _, back, _ = posed(rig, side); hand = 'hand.' + side
    palm = BVHTree.FromPolygons(V, [q for q in F if all(of[i] == hand for i in q)]); out = {}
    for f in hands.FINGERS:
        far = []
        for p, n in zip(V, of):
            if n != f'{f} 3.{side}': continue
            front = palm.ray_cast(p - back * 1e-5, -back, .06)
            if front[0] is not None: far.append(-front[3])
            else:
                hit = palm.ray_cast(p, back, .2)
                if hit[0] is not None: far.append(hit[3])
        if far: out[f] = min(far) * 1000
    return out


@case('a fist and a pointing hand are closed: the fingertips on the palm and not into it, no light through from the thumb side, the thumb lying on the fingers')
def _():
    _, rig = built(); out = far = 0.0
    for side in 'LR':
        for pose in ('fist', 'point'):
            m.hand(rig, side, pose, frame=None); through = windows(rig, side); past = beak(rig, side); off, above, bent = lies(rig, side, pose); out = max(out, past); far = max(far, off)
            gap = tips(rig, side); gap = {f: gap[f] for f in hands.FINGERS if pose == 'fist' or f != 'index'}
            expect(len(gap) == (4 if pose == 'fist' else 3) and all(-1.5 < v < 3 for v in gap.values()), f'{pose} {side}: the fingertips stand {", ".join(f"{f} {v:.1f}" for f, v in gap.items())} mm from the palm')
            expect(not through, f'{pose} {side}: light comes through at {through} places')
            expect(past < .05, f'{pose} {side}: the thumb reaches {past:.3f} of the hand past the outline of the fingers')
            expect(off < .1, f'{pose} {side}: the tip of the thumb is {off:.3f} of the hand from the middle bones of the fingers')
            expect(above < 0, f'{pose} {side}: the tip of the thumb stands {above:.3f} of the hand above the middle knuckles')
            expect(45 < bent[0] < 60 and 45 < bent[1] < 80, f'{pose} {side}: the thumb is bent {bent[0]:.0f} and {bent[1]:.0f} degrees at its two joints')
    clear = sword(); clear.location.x = 3
    for pose in ('fist', 'point'):
        m.hand(rig, 'L', pose, frame=None); notes = rc.grip(rig, clear, 'L', quiet=True)['notes']; expect(not said(notes, 'through'), f'{pose}: {[str(n) for n in notes]}')
    metric('fist: thumb past the outline of the fingers, share of the hand', out, 'lower'); metric('fist: thumb tip from the middle bones, share of the hand', far, 'lower')


@case('the thumb comes round the other side of a held grip and closes it; one left on the palm\'s side is a finding')
def _():
    for heads in (6, 4):
        _, rig = built(heads); prop = sword()
        for part in [c for c in prop.children if c.type == 'MESH']: bpy.data.objects.remove(part)      # a bare handle: a guard is in the way of a large chibi thumb
        got = m.hold(rig, 'L', prop, frame=None); h = hands.Hand(rig, 'L'); P = rig.pose.bones
        tip = P['thumb 3.L'].tail; front = (got['at'] - tip).dot(h.back)
        expect(not got['notes'], f'{heads} heads: {[str(n) for n in got["notes"]]}')
        expect(front > got['diameter'] * .25, f'{heads} heads: the tip of the thumb is {front * 1000:.0f} mm in front of the middle of the grip')
        expect(not said(rc.grip(rig, prop, 'L', quiet=True)['notes'], "palm's side"), f'{heads} heads: a thumb in front of the grip is called behind it')
        want = dict(got['rows']); want['thumb'] = [h.to(.75, .45, .45).normalized()] * 3; want['face'] = -h.back
        hands._key(rig, 'L', h, want, None)
        notes = rc.grip(rig, prop, 'L', quiet=True)['notes']; expect(said(notes, "palm's side"), f'{heads} heads, the thumb behind the grip: {[str(n) for n in notes]}')


@case('a small thick hand slides down the grip, clear of a guard its thumb has no room under')
def _():
    _, rig = built(4); prop = sword(); got = m.hold(rig, 'L', prop, frame=None); h = hands.Hand(rig, 'L')
    expect(not got['notes'], f'{[str(n) for n in got["notes"]]}')
    M = rig.matrix_world @ rig.pose.bones['hand.L'].matrix @ rig.data.bones['hand.L'].matrix_local.inverted()
    held = prop.matrix_world.inverted() @ (M @ got['at']); expect(-.05 < held.z < -.005, f'the hand is at {held.z * 1000:.0f} mm from the grip point along the grip, toward the guard above zero')


@case('the skin the thumb search measures is the skin the armature makes, whatever the weights of a point add up to')
def _():
    light, rig = built(); m.hand(rig, 'L', 'fist', frame=None); bpy.context.view_layer.update(); mesh = light.mesh
    for v in mesh.data.vertices:                                   # weights as a hand paints them: not adding up to one
        for g in v.groups: g.weight *= .5
    mesh.data.update(); bpy.context.view_layer.update()
    names = {g.index: g.name for g in mesh.vertex_groups}; T = rig.matrix_world.inverted() @ mesh.matrix_world
    moves = {b.name: (b.head.copy(), (b.matrix @ b.bone.matrix_local.inverted()).to_3x3(), b.bone.head_local.copy()) for b in rig.pose.bones}
    ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()); posed_at = ev.to_mesh()
    off = max((hands._as_posed(T @ v.co, hands._shares(rig, v, names), moves) - T @ posed_at.vertices[v.index].co).length
              for v in mesh.data.vertices if any(names[g.group].startswith('thumb') and names[g.group].endswith('.L') for g in v.groups))
    expect(off < .0005, f'a point of the thumb is measured {off * 1000:.1f} mm from where the armature puts it')


@case('each hand pose gives the angles of the table back, the same on both hands')
def _():
    _, rig = built(); worst = off = 0.0
    for pose in ('rest', 'open', 'palm', 'fist', 'point', 'hilt'):
        tips = {}
        for side in 'LR':
            want = m.hand(rig, side, pose, frame=None, curl=.5 if pose == 'open' else 0.0); got = hands.angles(rig, side)
            worst = max(worst, *(abs(a - b) for name in FOUR for a, b in zip(want[name], got[name])))
            wrist = rig.data.bones['hand.' + side].head_local; bpy.context.view_layer.update()
            tips[side] = [rig.pose.bones[f'{name} 3.{side}'].tail - wrist for name in (*FOUR, 'thumb')]
        off = max(off, *((Vector((-a.x, a.y, a.z)) - b).length for a, b in zip(tips['L'], tips['R'])))
    metric('hand pose: largest error in degrees', worst, 'lower')
    expect(worst < .5, f'an angle read back is {worst:.2f} degrees off'); expect(off < .002, f'the two hands differ by {off * 1000:.1f} mm')


@case('a fist is closed, a point has one finger out, and curl runs from flat to closed')
def _():
    _, rig = built(); side = 'L'; wrist = rig.data.bones['hand.L'].head_local
    def reach(pose, **more):
        m.hand(rig, side, pose, frame=None, **more); bpy.context.view_layer.update()
        return {name: (rig.pose.bones[f'{name} 3.{side}'].tail - wrist).length for name in FOUR}
    flat, closed, fist, point = reach('open'), reach('open', curl=1), reach('fist'), reach('point')
    for name in FOUR: expect(closed[name] < .75 * flat[name] and fist[name] < .7 * flat[name], f'{name}: flat {flat[name]:.3f}, curled {closed[name]:.3f}, fist {fist[name]:.3f}')
    expect(point['index'] > .9 * flat['index'] and all(point[n] < .7 * flat[n] for n in FOUR[1:]), f'point: {point}')


@case('a character overrides a hand pose and adds one, and a wrong name or curl is refused')
def _():
    _, rig = built(); hands.hand_poses(rig, {'palm': {'fingers': [(0, 10, 10, 10, 0)] * 4, 'thumb': hands.HANDS['palm']['thumb']}, 'claw': {'fingers': [(0, 5, 60, 40, 0)] * 4, 'thumb': hands.HANDS['palm']['thumb']}})
    for pose, b2 in (('palm', 10), ('claw', 60)):
        m.hand(rig, 'L', pose, frame=None); near(hands.angles(rig, 'L')['index'][2], b2, .5, f'{pose}: the middle joint of the first finger')
    for wrong in (dict(pose='wave'), dict(pose='open', curl=1.5), dict(pose='hilt', diameter=.4)):
        try: m.hand(rig, 'L', frame=None, **wrong); expect(False, f'{wrong} was accepted')
        except ValueError: pass


@case('the fingers close on a sword: every tip on it, nothing in it, on both hands and on thin and thick grips')
def _():
    _, rig = built(); far = deep = 0.0
    for side, thick in (('L', .032), ('R', .032), ('L', .022), ('R', .045)):
        prop = sword(thick, f'sword {side} {thick}'); m.hold(rig, side, prop, frame=None); got = rc.grip(rig, prop, side, quiet=True)
        expect(not got['notes'], f'{side} {thick}: {[str(n) for n in got["notes"]]}'); expect(prop.parent == rig and prop.parent_bone == 'hand.' + side, f'{prop.name} does not go with the hand')
        far = max(far, *(got['gap'][n] for n in FOUR)); deep = max(deep, got['deep']); prop.hide_set(True)
    metric('held sword: widest fingertip gap in mm', far * 1000, 'lower'); metric('held sword: deepest skin in the grip in mm', deep * 1000, 'lower')


@case('a sword off the palm or through the hand, and a fist or a flat hand on it, are reported')
def _():
    _, rig = built(); prop = sword(); m.hold(rig, 'L', prop, frame=None); back = hands.Hand(rig, 'L').back
    off = shoved(rig, 'L', prop, -back * .02); expect(said(off, 'off the palm'), f'2 cm off the palm: {[str(n) for n in off]}')
    into = shoved(rig, 'L', prop, back * .02); expect(said(into, 'the palm passes') or said(into, 'finger passes'), f'2 cm into the hand: {[str(n) for n in into]}')
    near_ = shoved(rig, 'L', prop, -back * .0035); expect(said(near_, 'finger passes'), f'a few millimetres into the fingers, which the flesh of the palm would be forgiven: {[str(n) for n in near_]}')
    m.hand(rig, 'L', 'fist', frame=None); shut = rc.grip(rig, prop, 'L', quiet=True)['notes']; expect(said(shut, 'passes', 'into'), f'a fist on the grip: {[str(n) for n in shut]}')
    m.hand(rig, 'L', 'palm', frame=None); flat = rc.grip(rig, prop, 'L', quiet=True)['notes']; expect(said(flat, 'finger stands'), f'a flat hand: {[str(n) for n in flat]}')


@case('a thumb through the fingers is reported')
def _():
    _, rig = built(); prop = sword(); prop.location.x = 2; m.hand(rig, 'L', 'fist', frame=None)
    for k in (1, 2, 3):                                                         # each bone of the thumb swung to point at the first knuckle of the fist
        bpy.context.view_layer.update(); pb = rig.pose.bones[f'thumb {k}.L']; knuckle = rig.pose.bones['index 1.L']
        turn = (pb.tail - pb.head).rotation_difference(knuckle.head - rig.pose.bones['thumb 1.L'].head).to_matrix(); posed = pb.matrix.to_3x3()
        pb.rotation_quaternion = pb.rotation_quaternion @ (posed.inverted() @ turn @ posed).to_quaternion()
    got = rc.grip(rig, prop, 'L', quiet=True)['notes']; expect(said(got, 'thumb passes', 'through the fingers'), f'{[str(n) for n in got]}')


@case('a new clip starts with the hands hanging, a pose keyed in it says otherwise, and poses keyed before clip() are kept')
def _():
    _, rig = built(); rest = m.hand(rig, 'L', 'rest', frame=None)['index'][1]
    m._rest(rig); m.clip(rig, 'idle'); bpy.context.scene.frame_set(1); near(hands.angles(rig, 'L')['index'][1], rest, .5, 'a new clip: the knuckle of the first finger')
    m.hand(rig, 'L', 'fist', 12); bpy.context.scene.frame_set(12); expect(hands.angles(rig, 'L')['index'][1] > 60, 'the fist keyed at frame 12 is not there')
    m.clip(rig, 'wave'); bpy.context.scene.frame_set(1); near(hands.angles(rig, 'L')['index'][1], rest, .5, 'the next clip')
    _, rig = built(); m.pose(rig, 'forearm.L', rotate={1: (20, 0, 0)}); m.clip(rig, 'late'); act = m.clip(rig, 'late', new=False); paths = {c.data_path for c in m.curves(act)}
    expect(act.name == 'late' and any('forearm.L' in p for p in paths) and any('index 1.L' in p for p in paths), f'{act.name}: {sorted(paths)[:4]}')
    _, plain = built(fingers=False); expect(not m.curves(m.clip(plain, 'idle')), 'a rig without fingers got keys')


@case('the fingers are bound in a relaxed curl, and the wrist has no notch')
def _():
    light, rig = built(); bent = hands.angles(rig, 'L')
    for name in FOUR: expect(4 < bent[name][1] < 20 and 6 < bent[name][2] < 22, f'{name} is bound at {bent[name][1]:.0f} and {bent[name][2]:.0f} degrees')
    wrist = Vector(light.joints['wrist.L']); along = (Vector(light.joints['hand.L']) - wrist); long = along.length; along.normalize()
    me = light.mesh.data; P = [v.co - wrist for v in me.vertices]; widths = []
    for k in range(-6, 3):                                                      # the outline across the wrist, cut every twentieth of the hand
        x = k * .05 * long; cut = [P[e.vertices[0]].lerp(P[e.vertices[1]], (x - a) / (b - a)) for e in me.edges for a, b in [(P[e.vertices[0]].dot(along), P[e.vertices[1]].dot(along))] if (a - x) * (b - x) < 0]
        cut = [p - along * p.dot(along) for p in cut if p.length < .4 * long + abs(x)]
        widths.append(max((p - q).length for p in cut for q in cut))
    narrow = widths.index(min(widths)); dip = max((min(widths[:i]) - w for i, w in enumerate(widths[1:narrow + 1], 1)), default=0.0)
    steps = max(abs(b - a) for a, b in zip(widths, widths[1:]))
    expect(all(b <= a * 1.02 for a, b in zip(widths[:narrow], widths[1:narrow + 1])) and all(b >= a * .98 for a, b in zip(widths[narrow:], widths[narrow + 1:])),
           f'the wrist is not one line with one narrowest place: {[round(w * 1000) for w in widths]} mm')
    metric('wrist: largest step in width over a twentieth of the hand, mm', steps * 1000, 'lower')
    up = hands.Hand(rig, 'L').back; thick = []
    for k in range(-10, 0):                                                     # the forearm from most of a hand's length away: the thickness falls evenly, with no cuff
        x = k * .07 * long; cut = [P[e.vertices[0]].lerp(P[e.vertices[1]], (x - a) / (b - a)) for e in me.edges for a, b in [(P[e.vertices[0]].dot(along), P[e.vertices[1]].dot(along))] if (a - x) * (b - x) < 0]
        seen = [p.dot(up) for p in cut if (p - along * p.dot(along)).length < .45 * long]; thick.append(max(seen) - min(seen))
    falls = [a - b for a, b in zip(thick, thick[1:])]; usual = sorted(falls)[len(falls) // 2]
    expect(max(falls) < 1.5 * usual, f'a step in the forearm just under the wrist: it thins by {[round(d * 1000, 1) for d in falls]} mm, slice by slice')


@case('hands of wrong proportions are reported, and sound ones of several ages are not')
def _():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new('none', None))
    body = f.body(heads=6); light = f.retopo(body, fingers=True); h_, t_, parent = light.bones['thumb 3.L']; light.bones['thumb 3.L'] = (h_, Vector(h_).lerp(Vector(t_), .1), parent)
    for k in (1, 2):
        a, b, p_ = light.bones[f'thumb {k}.L']; light.bones[f'thumb {k}.L'] = (a, Vector(a).lerp(Vector(b), .3), p_)
    expect(any('thumb ends' in str(n) for n in fc.check(light, needs=(), quiet=True)), 'figure_check.check does not look at the hands')
    for more in (dict(heads=4), dict(heads=8), dict(age=6)):
        body = f.body(**more); light = f.retopo(body, fingers=True); got = fc.hands(light.bones, light.head_size, quiet=True)
        expect(set(got) == {'L', 'R', 'notes'} and not got['notes'], f'{more}: {[str(n) for n in got["notes"]]}')
    body = f.body(1.6, 6); light = f.retopo(body, fingers=True); head = light.head_size
    def with_(name, factor, root=False):
        bones = dict(light.bones)
        for k in ((1,) if root else (1, 2, 3)):
            h, t, parent = bones[f'{name} {k}.L']; h, t = Vector(h), Vector(t)
            if k > 1: h = Vector(bones[f'{name} {k - 1}.L'][1])
            bones[f'{name} {k}.L'] = (h, h + (t - Vector(light.bones[f'{name} {k}.L'][0])) * factor, parent)
        return [str(n) for n in fc.hands(bones, head, quiet=True)['notes']]
    for got, word in ((with_('middle', 1.5), 'of the palm'), (with_('little', 1.6), 'little finger is'), (with_('index', 1.4), 'not the longest'), (with_('thumb', .3), 'thumb ends')):
        expect(any(word in n for n in got), f'{word}: {got}')
    moved = dict(light.bones); h, t, p = moved['little 1.L']; out = (Vector(moved['middle 1.L'][0]) - Vector(moved['hand.L'][0])) * .6
    for k in (1, 2, 3): h, t, p = moved[f'little {k}.L']; moved[f'little {k}.L'] = (Vector(h) + out, Vector(t) + out, p)
    expect(any('on an arc' in str(n) for n in fc.hands(moved, head, quiet=True)['notes']), 'a little knuckle past the middle one passed')
    expect(any("head's height" in str(n) for n in fc.hands(light.bones, head * 2, quiet=True)['notes']) is False, 'under six heads the size is not judged')
    expect(any("head's height" in str(n) for n in fc.hands(light.bones, head * .6, quiet=True)['notes']), 'a hand far longer than the face passed')


@case('a built figure with mitten hands is reported, unless it is a chibi', slow=True)
def _():
    for heads, fingers, mitten in ((6, False, True), (6, True, False), (3, False, False)):
        light, _ = built(heads, fingers, rigged=False)
        notes = hero.build([light.mesh], out(f'hands/{heads}{int(fingers)}'), faces=2000, size=32, ao_samples=2, quiet=True)['notes']
        expect(any('are mittens' in str(n) for n in notes) == mitten, f'{heads} heads, fingers {fingers}: {[str(n) for n in notes]}')


def prism(name, sides, across, thin=None, z=(-.07, .062), turn=0.0):
    """A grip with flat faces and sharp corners: sides round it, `across` wide between flats one way and `thin` the other."""
    bm = bmesh.new(); r = .5 / math.cos(math.pi / sides)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r, radius2=r, depth=1, matrix=Matrix.Rotation(math.pi / sides + turn, 4, 'Z'))
    for v in bm.verts: v.co = Vector((v.co.x * across, v.co.y * (thin or across), (z[0] + z[1]) / 2 + v.co.z * (z[1] - z[0])))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    at = bpy.data.objects.new(name + ' grip', None); bpy.context.scene.collection.objects.link(at); at.parent = o; return o


def refused(word, fn):
    try: fn()
    except ValueError as e: expect(word in str(e), f'refused for another reason: {e}'); return
    expect(False, f'not refused: {word}')


@case('beside a sharp corner the check still knows inside from outside, and square, flat and four-sided grips are held')
def _():
    _, rig = built(); square = prism('square', 4, .03); bpy.context.view_layer.update(); far = rc._tree(*rc._mesh_of([square], Matrix.Identity(4)))
    for x in (.0149, .01499):
        for y in (.0149, .012, -.0149):
            expect(far(Vector((x, y, 0))) < 0 and far(Vector((x + .0003, y, 0))) > 0, f'a point by the edge at {x}, {y} is put on the wrong side')
    bpy.data.objects.remove(square)
    for name, make in (('square', lambda: prism('square', 4, .025)), ('flat', lambda: prism('flat', 4, .036, .022)), ('four turned', lambda: prism('turned', 4, .025, turn=math.radians(30)))):
        prop = make(); got = m.hold(rig, 'R', prop, frame=None); expect(not got['notes'], f'{name}: {[str(n) for n in got["notes"]]}'); m.release(rig, 'R'); prop.hide_set(True)


@case('a scaled prop turned any way, held by its empty in the right hand of a scaled rig with the arm posed, keeps its size and lies along the hand')
def _():
    _, rig = built(); rig.scale = (2, 2, 2); m.pose(rig, 'upper arm.R', rotate={1: (-40, 20, 0)}); m.pose(rig, 'forearm.R', rotate={1: (0, 0, 50)}); bpy.context.scene.frame_set(1)
    prop = sword(.03, 'small'); prop.scale = (2, 2, 2); grip_ = next(o for o in prop.children if o.name == 'small grip')
    prop.data.transform(Matrix.Rotation(math.pi / 2, 4, 'Y')); next(o for o in prop.children if o.type == 'MESH').data.transform(Matrix.Rotation(math.pi / 2, 4, 'Y')); grip_.rotation_euler.y = math.pi / 2      # the sword runs along its own X
    prop.location, prop.rotation_euler = (1.2, .6, 2.2), (.4, -.7, 1.9); bpy.context.view_layer.update()
    got = m.hold(rig, 'R', prop, frame=None); near(got['diameter'], .06, .003, 'the grip as measured, in metres')
    expect(not got['notes'], f'{[str(n) for n in got["notes"]]}'); near(max(abs(s - 2) for s in prop.matrix_world.to_scale()), 0, 1e-4, 'the scale of the prop')
    turn = (rig.matrix_world @ rig.pose.bones['hand.R'].matrix @ rig.data.bones['hand.R'].matrix_local.inverted()).to_3x3().normalized(); h = hands.Hand(rig, 'R')
    along = prop.matrix_world.to_3x3().col[0].normalized(); expect(along.angle(turn @ h.side_) < math.radians(25), f'the grip runs {math.degrees(along.angle(turn @ h.side_)):.0f} degrees from the way to the thumb')
    expect((rig.matrix_world.inverted() @ prop.matrix_world.translation - rig.pose.bones['hand.R'].head).length < 1.2 * h.long, 'the prop is not at the hand')
    other = sword(.03, 'other'); other.scale = (2, 2, 2); other.location = (1, 0, 2)
    refused('no grip round', lambda: m.hold(rig, 'L', other, (Vector((0, 0, 0)), Vector((1, 0, 0))), frame=None))
    m.hold(rig, 'L', other, (Vector((0, 0, 0)), Vector((0, 0, 1))), frame=None, attach=False); expect(other.parent is None and (other.matrix_world.translation - Vector((1, 0, 2))).length > .1, 'attach=False parented it, or did not move it')


@case('what cannot be held or let go is refused with a reason: too thick, scaled unevenly, mirrored, keyed, nothing in the hand')
def _():
    _, rig = built(); refused('mm thick', lambda: m.hold(rig, 'L', sword(.09, 'log'), frame=None)); prop = sword()
    rig.scale = (1, 1, 1.3); refused('scaled unevenly', lambda: m.hold(rig, 'L', prop, frame=None)); rig.scale = (1, 1, 1)
    prop.scale = (-1, 1, 1); refused('mirrored', lambda: m.hold(rig, 'L', prop, frame=None)); prop.scale = (1, 1, 1)
    prop.keyframe_insert('location', frame=1); refused('keys on its location', lambda: m.hold(rig, 'L', prop, frame=None)); prop.animation_data_clear()
    refused('holds nothing', lambda: m.release(rig, 'L'))


@case('a hand keeps what it holds from clip to clip, one prop has one hand, and release() leaves the prop where it is')
def _():
    _, rig = built(); prop = sword(); got = m.hold(rig, 'R', prop); closed = hands.angles(rig, 'R')['index'][1]; rest = m.hand(rig, 'R', 'rest', frame=None)['index'][1]
    m.clip(rig, 'run'); m.release(rig, 'R'); m.clip(rig, 'stand'); bpy.context.scene.frame_set(1); near(hands.angles(rig, 'R')['index'][1], rest, .5, 'a new clip: the empty right hand'); m.hold(rig, 'R', prop)
    m.clip(rig, 'walk'); bpy.context.scene.frame_set(1); near(hands.angles(rig, 'R')['index'][1], closed, .5, 'a new clip: the hand with the sword'); near(hands.angles(rig, 'L')['index'][1], rest, .5, 'the empty hand')
    m.hold(rig, 'L', prop, frame=None); expect(prop.parent_bone == 'hand.L' and set(hands._held(rig)) == {'L'}, f'the sword is in two hands: {hands._held(rig)}')
    second = sword(.03, 'second'); second.location = (1, 0, 1); m.hold(rig, 'L', second, frame=None); expect(prop.parent is None and second.parent_bone == 'hand.L', 'one hand has two swords'); m.hold(rig, 'L', prop, frame=None)
    bpy.context.view_layer.update(); was = prop.matrix_world.copy(); m.release(rig, 'L'); bpy.context.view_layer.update()
    expect(prop.parent is None and max(abs(a - b) for x, y in zip(was, prop.matrix_world) for a, b in zip(x, y)) < 1e-5, 'released, it moved'); expect(not hands._held(rig), 'still held')
    m.clip(rig, 'idle'); bpy.context.scene.frame_set(1); near(hands.angles(rig, 'L')['index'][1], rest, .5, 'after release the hand hangs again')
    expect((got['at'] - rig.data.bones['hand.R'].head_local).length < 1.2 * hands.Hand(rig, 'R').long and abs(got['turn'].magnitude - 1) < 1e-4, 'at and turn are not the grip in the rig at rest')


@case('the starting keys of the hands do not widen a clip, are taken over only untouched, and bones keep their rotation mode')
def _():
    _, rig = built(); m.clip(rig, 'late'); m.pose(rig, 'forearm.L', rotate={20: (10, 0, 0), 40: (30, 0, 0)}); span = tuple(bpy.context.object.animation_data.action.frame_range) if False else tuple(rig.animation_data.action.frame_range)
    expect(span == (20, 40), f'the clip keyed 20 to 40 runs {span}')
    _, rig = built(); m.pose(rig, 'forearm.L', rotate={1: (20, 0, 0)}); bpy.context.view_layer.update(); m.clip(rig, 'own'); m.hand(rig, 'L', 'fist', 1); act = m.clip(rig, 'own', new=False); bpy.context.scene.frame_set(1)
    expect(hands.angles(rig, 'L')['index'][1] > 60, 'clip(new=False) threw away a fist keyed in the clip')
    _, rig = built(); pb = rig.pose.bones['index 1.L']; pb.rotation_mode = 'XYZ'; m.hand(rig, 'L', 'fist', 5); expect(pb.rotation_mode == 'XYZ', 'the bone was switched to quaternions')
    bpy.context.scene.frame_set(5); near(hands.angles(rig, 'L')['index'][1], hands.HANDS['fist']['fingers'][0][1], 12, 'the fist on a bone that turns by angles')
    m.hand(rig, 'R', 'palm', frame=(3, 9)); keys = {k.co[0] for c in m.of(rig) if 'index 1.R' in c.data_path for k in c.keyframe_points}; expect({3, 9} <= keys, f'keys at {sorted(keys)}')


@case('the hanging hand curls more finger by finger with the thumb in front, a hilt takes its thickness, thick fingers close less, outlines are not skin')
def _():
    _, rig = built(); got = m.hand(rig, 'L', 'rest', frame=None); bends = [got[f][1] + got[f][2] for f in FOUR]
    expect(all(a + 5 < b for a, b in zip(bends, bends[1:])) and 35 < bends[0] and bends[-1] < 95, f'the hanging fingers bend {[round(b) for b in bends]}')
    h = hands.Hand(rig, 'L'); bpy.context.view_layer.update(); expect((rig.pose.bones['thumb 3.L'].tail - h.wrist).dot(-h.back) > 0, 'the thumb of a hanging hand is behind the palm')
    thin = m.hand(rig, 'L', 'hilt', diameter=.02, frame=None); thick = m.hand(rig, 'L', 'hilt', diameter=.045, frame=None)
    expect(thin['middle'][1] + thin['middle'][2] > thick['middle'][1] + thick['middle'][2] + 20, f'the fingers close the same round 20 and 45 mm: {thin["middle"]} {thick["middle"]}')
    fist = m.hand(rig, 'L', 'fist', frame=None)['middle'][2]; _, small = built(4); fat = m.hand(small, 'L', 'fist', frame=None)['middle'][2]
    expect(fat < fist - 5, f'thick fingers are shut as far as thin ones: {fat:.0f} and {fist:.0f}')
    _, rig = built(); prop = sword(); m.hold(rig, 'R', prop, frame=None); mesh = hands._finger_skins(rig, 'R')[0]
    ink = mesh.modifiers.new('ink', 'SOLIDIFY'); ink.thickness = -.006; ink.use_flip_normals = True; mesh.modifiers.new('sub', 'SUBSURF'); hide = mesh.modifiers.new('hide', 'MASK'); hide.vertex_group = 'hand.R'
    line = prop.modifiers.new('ink', 'SOLIDIFY'); line.thickness = -.006; line.use_flip_normals = True      # the sword is inked too
    notes = rc.grip(rig, prop, 'R', quiet=True)['notes']; expect(not notes, f'with outlines and a subdivision: {[str(n) for n in notes]}')


@case('a thumb bent further than a thumb bends, and a thumb in the air, are reported')
def _():
    _, rig = built(); prop = sword(); m.hold(rig, 'L', prop, frame=None); h = hands.Hand(rig, 'L')
    m.hand_poses(rig, {'odd': {'fingers': [(0, 0, 0, 0, 0)] * 4, 'thumb': [(-.6, .8, 0), (1, 0, 0), (-1, 0, -.1)]}}); m.hand(rig, 'L', 'odd', frame=None)
    notes = rc.grip(rig, prop, 'L', quiet=True)['notes']; expect(said(notes, 'no thumb does', 'swung') and said(notes, 'no thumb does', 'joint'), f'{[str(n) for n in notes]}')
    expect(said(notes, 'the thumb stands'), f'a thumb in the air: {[str(n) for n in notes]}')
    refused('needs both', lambda: m.hand_poses(rig, {'new': {'fingers': [(0, 0, 0, 0, 0)] * 4}})); refused('five numbers', lambda: m.hand_poses(rig, {'rest': {'fingers': [(0, 0)] * 4}}))
    m.hand_poses(rig, {'hilt': {'thumb': [(.7, .6, -.3), (.9, .3, -.3), (.9, .1, -.3)]}}); expect('thumb on' not in hands.poses(rig)['hilt'], 'a thumb of your own is not used')
    mine = m.hand(rig, 'L', 'hilt', frame=None)['thumb'][0]; expect(mine.angle(h.to(.7, .6, -.3).normalized()) < .01, 'the thumb given is not the thumb posed')


main()
