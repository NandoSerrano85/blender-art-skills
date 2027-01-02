"""Hands with five fingers: the poses as one table, and the numbers read back from the bones. Use it through motion:

    m.hand(rig, 'L', 'fist')                       # rest (the hanging hand), open, palm, fist, point, hilt: keyed at frame 1
    m.hand(rig, 'R', 'open', curl=.4, frame=12)    m.hand(rig, 'R', 'hilt', diameter=.032)
    m.hand_poses(rig, {'rest': {...}})             # a character of its own: these rows replace the table's, for this rig, from now on

The rig is one with the fingers of figure.retopo(fingers=True): 'index 1.L' to 'little 3.L' and 'thumb 1.L' to 'thumb 3.L' under 'hand.L'.
Every angle is counted from a flat hand, never from the pose the fingers were bound in.

A finger's row is (spread, bend 1, bend 2, bend 3, lean) in degrees: spread toward the thumb, bend toward the palm at each of the three joints,
and the lean toward the thumb of the bent finger. The thumb is three directions, one for each bone, as (along the hand, toward the thumb side,
toward the back of the hand). Where the thumb must lie on something (a fist, a hilt) its row says on what, and the three directions are found.

The poses and the bends of rest, open and fist come from Andrew DiZenzo's anime-pilot (MIT, github.com/andrewtdiz/anime-pilot); the code is our own."""
import json, math, random
import bpy
import finding
from rig_check import SOFT, _finger_skins, _mesh_of, _tree, grip as grip_notes
if bpy.app.version < (5, 0): raise RuntimeError(f'hands.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

FINGERS = ('index', 'middle', 'ring', 'little')
MOST = (95, 120, 85)                                      # the furthest a closing finger goes at its three joints
RADIUS = {'index': .056, 'middle': .057, 'ring': .054, 'little': .048, 'thumb': .062}      # half the thickness of a finger, as a share of the hand from wrist to middle fingertip
GRIP = .04                                               # how far beyond the knuckle's own joint a held grip lies, the same share
PALM = .095                                               # from the middle of the hand to the skin of the palm, the same share

_REST = [(1.5, 24, 20, 12, 0), (0, 32, 28, 16, 0), (-1, 39, 34, 20, 0), (-2, 44, 38, 22, 0)]      # each finger curls more than the one before it: that is what reads as hanging
_FIST = [(-4, 77, 116, 95, 0), (-1, 82, 128, 95, 0), (2, 81, 127, 95, 0), (6, 77, 121, 95, 0)]      # the knuckles fan out, so a shut finger leans back toward its neighbours
_OVER = [(.74, .34, -.58), (.3, -.48, -.82), (.4, -.91, -.06)]
_OVER_CHUBBY = [(.65, .4, -.64), (.59, -.4, -.7), (.13, -.82, -.55)]      # the same thumb on the thick fingers of a young or short figure
SWING, BENDS, ROLL = 80, (60, 80), 60                    # what a thumb can do, in degrees: its first bone away from rest, its two joints, and its turn about itself
EASE = 22                                                 # degrees less at the two outer joints for a finger twice as thick, half that at the knuckle
HANDS = {
    'rest': {'fingers': _REST, 'thumb': [(.72, .58, -.38), (.86, .30, -.41), (.90, .14, -.41)]},        # the hand hanging at the side
    # open: spread and curl. curl 0 is flat and fanned, 1 closed to 70, 80 and 50 degrees, each finger taking its share of that
    'open': {'spread': (6.5, .5, -5.5, -12), 'bend': (70, 80, 50), 'share': (.75, .95, 1.10, 1.25),
             'thumb': [(.60, .78, -.18), (.74, .66, -.14), (.80, .59, -.11)], 'thumb closed': [(.62, .50, -.60), (.80, .05, -.60), (.75, -.30, -.59)]},
    'palm': {'fingers': [(3, 3, 5, 3, 0), (0, 2, 4, 3, 0), (-3, 3, 5, 4, 0), (-7, 6, 8, 5, 0)], 'thumb': [(.72, .68, -.15), (.90, .42, -.08), (.95, .31, -.02)]},
    # the thumb of a closed hand lies across the front of the first finger: each set of directions was found once, by a search against the
    # posed skin, on hands of six heads and of four; a hand between them gets a thumb between them. 'eases': thicker fingers close that much less
    'fist': {'fingers': _FIST, 'thumb': _OVER, 'thumb chubby': _OVER_CHUBBY, 'eases': True},
    'point': {'fingers': [(2, 6, 8, 5, 0), *_FIST[1:]], 'thumb': _OVER, 'thumb chubby': _OVER_CHUBBY, 'eases': True},
    # a hook: a bag's handle, a mug's ear, a ledge. The fingers hang over it, the thumb stays along the hand. Set it with hand(), put the thing there yourself
    'hook': {'fingers': [(0, 10, 85, 55, 0), (0, 12, 88, 58, 0), (0, 14, 90, 58, 0), (-1, 16, 92, 60, 0)], 'thumb': [(.80, .55, -.25), (.93, .30, -.22), (.96, .20, -.18)]},
    'hilt': {'spread': (-4, -1, 2, 6), 'diameter': .032, 'thumb on': ('index', 3, .3)},     # the bends are worked out from the thickness of the grip
}


# ------------------------------------------------------------------ the hand as the rig has it
def poses(rig):
    """The table for this rig: HANDS, with what hand_poses wrote on the rig in place of its entries."""
    own = json.loads(rig.get('hand poses', '{}')); out = {k: {**HANDS.get(k, {}), **own.get(k, {})} for k in {*HANDS, *own}}
    for k, v in own.items():                                    # a thumb of your own is the thumb that is used
        if 'thumb' in v:
            for other in ('thumb on', 'thumb closed', 'thumb chubby'):
                if other not in v: out[k].pop(other, None)
    return out


def hand_poses(rig, table):
    """A character's own poses, kept on the rig: {'rest': {'fingers': [...]}, 'wave': {'fingers': [...], 'thumb': [...]}}. A pose replaces only
    the entries it names; a new name needs 'fingers' (four rows of five numbers: spread, three bends, lean) and 'thumb' (three directions)."""
    own = json.loads(rig.get('hand poses', '{}'))
    number = lambda v: isinstance(v, (int, float))
    rows = lambda v, many, long: isinstance(v, (list, tuple)) and len(v) == many and all(isinstance(r, (list, tuple)) and len(r) == long and all(map(number, r)) for r in v)
    for k, v in table.items():
        odd = [e for e in v if e not in ('fingers', 'thumb', 'thumb closed', 'thumb chubby', 'thumb on', 'spread', 'bend', 'share', 'diameter', 'eases')]
        if odd: raise ValueError(f'hand_poses: the pose {k!r} has no entry {odd[0]!r}')
        if 'fingers' in v and not rows(v['fingers'], 4, 5): raise ValueError(f'hand_poses: the pose {k!r} needs four rows of five numbers under fingers (index to little: spread, three bends, lean)')
        for e in ('thumb', 'thumb closed', 'thumb chubby'):
            if e in v and not (rows(v[e], 3, 3) and all(any(r) for r in v[e])): raise ValueError(f'hand_poses: the pose {k!r} needs three directions under {e} (along the hand, toward the thumb, toward the back)')
        if k not in HANDS and k not in own and not ('fingers' in v and 'thumb' in v): raise ValueError(f'hand_poses: the new pose {k!r} needs both fingers and thumb')
        own[k] = {**own.get(k, {}), **v}
    rig['hand poses'] = json.dumps(own)
    return rig


class Hand:
    """Where one hand is at rest, read from its bones: .wrist, .along (to the middle knuckle), .side (toward the thumb), .back, .long (wrist to
    middle fingertip), and .bones[finger] = three (head, tail). All in the armature's own space."""

    def __init__(self, rig, side):
        B = rig.data.bones; names = [f'{f} {k}.{side}' for f in (*FINGERS, 'thumb') for k in (1, 2, 3)]
        missing = [n for n in ['hand.' + side, *names] if n not in B]
        if missing: raise KeyError(f'{rig.name} has no fingers on side {side!r} ({", ".join(missing[:4])} missing): the body needs figure.retopo(body, fingers=True), and its rig the bones that returns')
        self.side = side; self.wrist = B['hand.' + side].head_local.copy()
        self.bones = {f: [(B[f'{f} {k}.{side}'].head_local.copy(), B[f'{f} {k}.{side}'].tail_local.copy()) for k in (1, 2, 3)] for f in (*FINGERS, 'thumb')}
        self.along = (self.bones['middle'][0][0] - self.wrist).normalized()
        s = self.bones['index'][0][0] - self.bones['little'][0][0]; self.side_ = (s - self.along * s.dot(self.along)).normalized()
        self.back = self.along.cross(self.side_) * (-1 if side == 'L' else 1)
        self.long = sum((t - h).length for h, t in self.bones['middle']) + (self.bones['middle'][0][0] - self.wrist).length

    def to(self, x, y, z):
        """A direction of the table (along, toward the thumb, toward the back) in the armature's space."""
        return self.along * x + self.side_ * y + self.back * z

    def point(self, x, y, z): return self.wrist + self.to(x, y, z)

    def flat(self, finger):
        """The finger's own direction in the plane of the hand, and the axis it bends about."""
        h, t = self.bones[finger][0]; d = t - h; d = (d - self.back * d.dot(self.back)).normalized()
        return d, d.cross(-self.back).normalized()


def _turn(axis, degrees): return Matrix.Rotation(math.radians(degrees), 3, axis)


def _basis(d, a):
    a = (a - d * a.dot(d)).normalized()
    return Matrix((d, a, d.cross(a))).transposed()


def _finger(h, finger, row):
    """[(direction, bend axis)] of the three bones for a row of the table."""
    spread, b1, b2, b3, lean = row; S = _turn(h.along.cross(h.side_), spread); d = S @ h.along; a = d.cross(-h.back).normalized()
    tip = _turn((-h.back).cross(h.side_), lean); out = []; bent = 0
    for b in (b1, b2, b3):
        bent += b; out.append((tip @ _turn(a, bent) @ d, tip @ a))
    return out


def _lay(h, finger, dirs):
    """The points of a finger's joints, [knuckle, joint, joint, tip], for directions of its three bones."""
    P = [h.bones[finger][0][0].copy()]
    for (head, tail), d in zip(h.bones[finger], dirs): P.append(P[-1] + d * (tail - head).length)
    return P


def _near(p, q, r, s):
    """The shortest distance between the segments p-q and r-s."""
    u, v, w = q - p, s - r, p - r; a, b, c, d, e = u.dot(u), u.dot(v), v.dot(v), u.dot(w), v.dot(w); den = a * c - b * b
    t = max(0, min(1, (b * e - c * d) / den)) if den > 1e-12 else 0
    k = max(0, min(1, (b * t + e) / c)) if c > 1e-12 else 0
    t = max(0, min(1, (b * k - d) / a)) if a > 1e-12 else 0
    return (w + u * t - v * k).length


# ------------------------------------------------------------------ round a grip
def grip_place(rig, side, diameter):
    """Where a round grip of this thickness lies in the hand at rest: (centre, axis, radius) in the armature's space. The axis runs from the
    little finger's side to the thumb's, across the palm just behind the knuckles, so it is a little aslant, as a held hilt is."""
    h = Hand(rig, side); r = diameter / 2; ends = []
    for finger in ('index', 'little'):
        k = h.bones[finger][0][0] - h.wrist
        ends.append(h.point(k.dot(h.along) + GRIP * h.long, k.dot(h.side_), -(PALM * h.long * .85 + r)))
    return (ends[0] + ends[1]) / 2, (ends[0] - ends[1]).normalized(), r


def _wrap(h, finger, spread, centre, axis, radius):
    """The bends that close a finger round the grip: joint by joint from the knuckle, each as far as it goes before its bone presses into it."""
    bends = []
    d0 = _turn(h.along.cross(h.side_), spread) @ h.along; a = d0.cross(-h.back).normalized()
    p = h.bones[finger][0][0]; bent = 0
    for (head, tail), most, thick in zip(h.bones[finger], MOST, (.95, .85, .72)):      # a finger is thinner toward its tip, and its pad gives
        long = (tail - head).length; want = radius + RADIUS[finger] * h.long * thick
        def far(b):
            q = p + _turn(a, bent + b) @ d0 * long
            return min((lambda v: (v - axis * v.dot(axis)).length)(p.lerp(q, t) - centre) for t in (.5, .65, .8, .9, 1.0))
        b = 0.0
        while b < most and far(b + 1) >= want - .008 * h.long: b += 1
        if b == 0 and far(0) < want - .008 * h.long:                         # already against it: the joint opens no further than flat
            while b < most and far(b + 1) > far(b): b += 1
        bends.append(b); p = p + _turn(a, bent + b) @ d0 * long; bent += b
    return (spread, *bends, 0)


# ------------------------------------------------------------------ the thumb on what it holds
def _fat(rig, side, h):
    """How much thicker the fingers of the bound skin are than the usual ones: a young or short figure has chubby hands."""
    meshes = _finger_skins(rig, side)
    if not meshes: return 1.0
    at = _skin(rig, side, meshes); far = []
    for f in ('index', 'middle'):
        head, tail = h.bones[f][1]; axis = (tail - head).normalized(); far += [((p - head) - axis * (p - head).dot(axis)).length for p in at[f'{f} 2.{side}']]
    return max(1.0, sum(far) / len(far) / (.045 * h.long)) if far else 1.0


def _thumb_frames(h, dirs, face=None):
    """The turn of each of the thumb's three bones from rest, for their directions. face: where the pad is to look; the whole thumb rolls toward it
    about its first bone, up to ROLL degrees (left to the shortest swing, the roll is chance)."""
    before = Matrix.Identity(3); out = []
    for k, (d, (head, tail)) in enumerate(zip(dirs, h.bones['thumb'])):
        rest = (tail - head).normalized(); G = (before @ rest).rotation_difference(d).to_matrix() @ before
        if k == 0 and face is not None:
            flat = lambda v: v - d * v.dot(d)
            pad = -h.back - h.side_; pad = flat(G @ (pad - rest * pad.dot(rest))); want = flat(face)          # at rest the pad looks to the palm and the little finger
            if pad.length > 1e-5 and want.length > 1e-5:
                turn = math.atan2(pad.cross(want).dot(d), pad.dot(want)); most = math.radians(ROLL)
                G = Matrix.Rotation(max(-most, min(most, turn)), 3, d) @ G
        before = G; out.append(G)
    return out


def _thumb_on(h, on, fingers, prop=None, skin=None, fat=1.0, aim=3.0, beside=.95, plump=False):
    """Three directions that lay the thumb's tip on a finger (or the grip it wraps) from outside, through nothing. on: (finger, bone 1 to 3, how far
    along it). fingers: the joint points of the four fingers as posed. prop: (centre, axis, radius) that the thumb goes round too."""
    finger, k, t = on; P = fingers[finger]; spot = P[k - 1].lerp(P[k], t); thick = {f: r * fat for f, r in RADIUS.items()}
    # out of the finger: away from the middle of what the fingers close round, or to the palm when there is nothing
    if prop: c, ax, _ = prop; heart = c + ax * (spot - c).dot(ax)
    else: heart = (fingers[finger][0] + fingers[finger][3]) / 2 + h.to(0, 0, .02 * h.long)
    out = (spot - heart).normalized(); out = (out + h.side_ * .35).normalized()
    rt = thick['thumb'] * h.long; target = spot + out * (rt + thick[finger] * h.long) * .92
    if prop:                                                   # up the front of the grip itself, beside that finger on the thumb's side: opposite the palm
        c, ax, radius = prop; front = -h.back; front = (front - ax * front.dot(ax)).normalized()
        target = c + ax * ((spot - c).dot(ax) + (rt + thick[finger] * h.long) * beside) + front * (radius + rt * .6 + (2 * thick[finger] * h.long if beside < 0 else 0))      # below nothing: on that finger's nail
    lens = [(tail - head).length for head, tail in h.bones['thumb']]; base = h.bones['thumb'][0][0]

    easy = (h.bones['thumb'][0][1] - base).normalized()

    def cost(angles):
        dirs = [h.to(math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)) for a, e in angles]
        pts = [base]
        for d, n in zip(dirs, lens): pts.append(pts[-1] + d * n)
        tip = pts[2].lerp(pts[3], .75); c = aim * (tip - target).length / h.long
        for i in range(3):
            a, b = pts[i], pts[i + 1]; r = rt * (1.15, 1.0, .9)[i]
            if i:                                              # the first bone lies in the ball of the thumb, against the palm
                for f in FINGERS:
                    F = fingers[f]
                    for j in range(3): c += 25 * max(0, (r + thick[f] * h.long) * .86 - _near(a, b, F[j], F[j + 1])) / h.long
            if prop:
                centre, axis, radius = prop
                for s in (.25, .5, .75, 1.0):
                    v = a.lerp(b, s) - centre; c += 20 * max(0, radius + r * .9 - (v - axis * v.dot(axis)).length) / h.long
        F = fingers['index']                                  # and it lies against the hand, not in a loop beside it
        c += .6 * max(0, min(_near(pts[2], pts[2], F[j], F[j + 1]) for j in range(3)) - (rt + thick['index'] * h.long)) / h.long
        for i in (0, 1): c += .30 * max(0, 1 - dirs[i].dot(dirs[i + 1]) - .25)       # no joint of the thumb folds past about 40 degrees for free: folded hard, its skin crumples
        if plump:                                              # thick short thumbs: folded past this, the last joint bulges and shows a slit
            for i in (0, 1): c += 2.0 * max(0, dirs[i].angle(dirs[i + 1]) - math.radians(30))
        c += .25 * (1 - dirs[2].dot(-h.side_)) if not prop else .1 * (1 - dirs[2].dot(h.along))      # the tip points across, or up the grip's front
        c += .35 * max(0, 1 - dirs[2].dot(dirs[1]) - .4) + .12 * (1 - dirs[0].dot(h.to(.75, .25, -.62).normalized()))     # opposed: swung out of the palm's plane first
        c += 500 * max(0, dirs[0].angle(easy) - math.radians(SWING))         # hard limits: past them it is not a thumb any more
        for i, most in enumerate(BENDS): c += 500 * max(0, dirs[i].angle(dirs[i + 1]) - math.radians(most))
        turn = dirs[0].cross(dirs[1]), dirs[1].cross(dirs[2]); c += 4 * max(0, -turn[0].dot(turn[1]))        # and its joints do not bend against each other
        if prop:                                               # it comes round from the other side: its tip in front of the grip, never behind it
            centre, axis, radius = prop
            c += 30 * max(0, radius * .8 - (centre - pts[3]).dot(h.back)) / h.long
        if skin: c += skin(dirs, pts)
        return c, dirs

    found = None                                               # a search from several starts, or it stops beside the first obstacle: all of them
    rnd = random.Random(1)                                     # roughly, then the best few finely. The same throws every time, so the same hand, the same thumb

    def descend(angles, step, least):
        best = [list(x) for x in angles]; have = cost(best)[0]
        while step > least:
            moved = False
            for i in range(3):
                for j in (0, 1):
                    for sign in (step, -step):
                        trial = [list(x) for x in best]; trial[i][j] += sign; c = cost(trial)[0]
                        if c < have - 1e-6: best, have, moved = trial, c, True; break
            if not moved: step /= 2
        return have, best

    starts = [((40, -40), (5, -40), (-30, -25)), ((30, -55), (-10, -55), (-60, -30)), ((20, -35), (-40, -55), (-80, -20)), ((50, -55), (10, -70), (-40, -50)),
                  ((45, -55), (-60, -45), (-90, -10)), ((20, -65), (-45, -60), (-100, 10)), ((60, -45), (-20, -70), (-80, -30)),
                  ((53, -57), (-11, -25), (12, -12)), ((71, -45), (-5, -62), (-36, 5)), ((18, -38), (-35, -45), (-75, -25)), ((10, -45), (-50, -40), (-85, -10)),
                  *[tuple((rnd.uniform(-60, 80), rnd.uniform(-80, 20)) for _ in range(3)) for _ in range(24)]]
    rough = sorted((descend([[math.radians(a), math.radians(e)] for a, e in start], math.radians(20), math.radians(4)) for start in starts), key=lambda x: x[0])
    for _, angles in rough[:5]:
        have, best = descend(angles, math.radians(5), math.radians(.4))
        if found is None or have < found[0]: found = (have, cost(best)[1])
    return found[1]


# ------------------------------------------------------------------ a prop in the hand
def _grip_of(prop, grip):
    """The grip of a prop in its own space: (point, axis, ahead). The axis runs along the grip toward the thumb's side; ahead is the way the
    knuckles look. grip: an empty parented to the prop (its Z the axis, its X ahead), or (point, axis) or (point, axis, ahead) in the prop's
    own space, where ahead left out is the prop's own X (its -Y for a grip that runs along X); left out altogether, its child empty 'grip'."""
    if grip is None:
        grip = next((o for o in prop.children if o.type == 'EMPTY' and finding.named(o.name, 'grip')), None)
        if grip is None: raise ValueError(f'hold: {prop.name} says nowhere where it is held: give grip=(point, axis) in its own space, or parent an empty called grip to it, its Z along the grip')
    if isinstance(grip, bpy.types.Object):
        bpy.context.view_layer.update(); M = prop.matrix_world.inverted() @ grip.matrix_world
        return M.translation.copy(), M.col[2].to_3d().normalized(), M.col[0].to_3d().normalized()
    point, axis = Vector(grip[0]), Vector(grip[1]).normalized()
    ahead = Vector(grip[2]).normalized() if len(grip) > 2 else Vector((1, 0, 0) if abs(axis.x) < .95 else (0, -1, 0))
    if abs(ahead.dot(axis)) > .99: raise ValueError(f'hold: the third direction of grip= runs along the grip of {prop.name}: give one across it')
    return point, axis, ahead


def _thickness(far, centre, axis, reach):
    """The radius of a grip, read off its surface: rays straight out from the middle, the middle one of their lengths."""
    V, F = far; tree = BVHTree.FromPolygons(V, F); u = axis.orthogonal().normalized(); hits = []
    for s in (-.25, 0, .25):
        for k in range(12):
            d = Matrix.Rotation(k * math.pi / 6, 3, axis) @ u; hit = tree.ray_cast(centre + axis * s * reach, d, reach)
            if hit[0] is not None: hits.append(hit[3])
    if len(hits) < 18: raise ValueError(f'hold: no grip round the point given ({len(hits)} of 36 rays from it meet the surface within {reach * 1000:.0f} mm): is it inside the handle, in the prop\'s own space?')
    return sorted(hits)[len(hits) // 2]


def _shares(rig, vertex, names):
    """The bones that carry a point of a mesh, each with its share, as the armature weighs them: by their weights over the sum of them all."""
    on = [(names.get(g.group), g.weight) for g in vertex.groups if names.get(g.group) in rig.data.bones]; total = sum(w for _, w in on) or 1.0
    return [(n, w / total) for n, w in on]


def _as_posed(p, shares, moves):
    """A point of the skin at rest, carried the way the armature carries it. moves: {bone: (where its head went, how it turned, its head at rest)}."""
    return p + sum(((at + G @ (p - head) - p) * w for n, w in shares if n in moves for at, G, head in (moves[n],)), Vector())


def _flare(far, r, reach, way):
    """How far from the middle, toward `way` (1 the thumb's end, -1 the other), something stands out of the grip (a guard, a pommel), or the grip
    ends: (distance, whether something stands out). far: the prop in the grip's frame."""
    V, F = far; tree = BVHTree.FromPolygons(V, F); s = 0.0
    while s < reach:
        out = [tree.ray_cast(Vector((0, 0, way * s)) + d * reach, -d, reach) for d in (Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0)))]
        if any(hit[0] is not None and reach - hit[3] > 1.5 * r for hit in out): return s, True
        if all(hit[0] is None for hit in out): return s, False
        s += .005 * reach
    return reach, False


def _skin(rig, side, meshes):
    """{bone: points} of the skin that each bone of the hand carries, at rest in the armature's space."""
    names = ['hand.' + side, *(f'{f} {k}.{side}' for f in (*FINGERS, 'thumb') for k in (1, 2, 3))]; out = {n: [] for n in names}
    for o in meshes:
        T = rig.matrix_world.inverted() @ o.matrix_world; at = {g.index: g.name for g in o.vertex_groups if g.name in out}
        for v in o.data.vertices:
            for g in v.groups:
                if g.group in at and g.weight > .6: out[at[g.group]].append(T @ v.co)
    return out


def _close(h, finger, spread, skin, far, give):
    """The bends that close a finger on a prop of any shape: all three joints turn together, and when a bone's skin touches, its joint and
    those before it stop. far: the signed distance to the prop, in the armature's space at rest."""
    d0 = _turn(h.along.cross(h.side_), spread) @ h.along; a = d0.cross(-h.back).normalized(); _, a_rest = h.flat(finger)
    rest = [(tail - head).normalized() for head, tail in h.bones[finger]]
    local = [[_basis(r, a_rest).transposed() @ (p - h.bones[finger][k][0]) for p in skin[f'{finger} {k + 1}.{h.side}']] for k, r in enumerate(rest)]      # in the bone's own frame

    def touches(bends, k):
        p = h.bones[finger][0][0]; bent = 0
        for i, ((head, tail), b) in enumerate(zip(h.bones[finger], bends)):
            bent += b; d = _turn(a, bent) @ d0; G = _basis(d, a)
            if i == k: return any(far(p + G @ q) < -give for q in local[i])
            p = p + d * (tail - head).length

    bends = [0.0, 0.0, 0.0]; free = 0
    while free < 3:
        trial = [b if i < free or b >= MOST[i] else b + (.8, 1.0, .75)[i] for i, b in enumerate(bends)]
        if trial == bends: break
        hit = [k for k in range(3) if k >= free and touches(trial, k)]
        if hit: free = max(hit) + 1                          # that joint and those nearer the palm stay as they were before the touch
        else: bends = trial
    return (spread, *bends, 0)


def hold(rig, side, prop, grip=None, frame=1, meshes=None, attach=True):
    """Put a prop in a hand: its grip goes across the palm, and the fingers close until their skin touches it. grip: see _grip_of. meshes: the
    skin of the hand (default: what is bound to the rig with these fingers). attach: parent the prop to the hand bone, so that it goes with it.
    Keys the fingers at `frame` (None: sets them only); the prop itself is on the hand at every frame, not from that one on. Every clip started
    later holds it too, until release(). One prop has one hand. Returns {'diameter' of the grip in metres, 'matrix': the prop's world matrix,
    'rows', 'at' and 'turn': the grip in the rig's rest space, as motion.socket takes them, 'notes': what rig_check.grip says}."""
    h = Hand(rig, side); meshes = list(meshes or _finger_skins(rig, side))
    if not meshes: raise ValueError(f'hold: no mesh bound to {rig.name} carries the fingers of side {side!r}: bind the body first (motion.bind_auto)')
    parts = [o for o in (prop, *prop.children_recursive) if o.type == 'MESH']
    if not parts: raise ValueError(f'hold: {prop.name} has no mesh')
    cure = 'apply the scale first (Object > Apply > Scale, or bpy.ops.object.transform_apply(location=False, rotation=False))'
    bpy.context.view_layer.update(); sizes = rig.matrix_world.to_scale()
    if rig.matrix_world.determinant() < 0 or max(sizes) - min(sizes) > 1e-3 * max(map(abs, sizes)): raise ValueError(f'hold: {rig.name} is mirrored or scaled unevenly: {cure}')
    ad = prop.animation_data; bag = next((s.channelbag(ad.action_slot) for layer in ad.action.layers for s in layer.strips if s.channelbag(ad.action_slot)), None) if ad and ad.action and ad.action_slot else None
    moved = [c.data_path for c in (bag.fcurves if bag else ()) if c.data_path in ('location', 'rotation_euler', 'rotation_quaternion', 'rotation_axis_angle', 'scale')]
    if prop.constraints or moved: raise ValueError(f'hold: {prop.name} has {"a constraint" if prop.constraints else "keys on its " + moved[0]}, which would carry it out of the hand: remove them first, or hold an empty prop that wears it')
    for other, was in _held(rig).items():                        # one prop has one hand, and one hand one prop
        if other == side and was['prop'] != prop.name or other != side and was['prop'] == prop.name:
            print(f'hold: {was["prop"]} leaves the hand on side {other}' + (f' for the one on side {side}' if other != side else f', which takes {prop.name}')); release(rig, other)
    point, axis_, ahead = _grip_of(prop, grip); W = prop.matrix_world.copy()
    if W.determinant() < 0: raise ValueError(f'hold: {prop.name} is mirrored: {cure}')
    at_, turned, scaled = W.decompose(); rigid = Matrix.LocRotScale(at_, turned, None)
    if any(abs(x) > 1e-4 for row in rigid @ Matrix.Diagonal(scaled).to_4x4() - W for x in row): raise ValueError(f'hold: {prop.name} is sheared by a parent that is scaled unevenly: {cure} on the parent')
    way = (rigid.inverted() @ W).to_3x3(); z = (way @ axis_).normalized(); x = way @ ahead; x = (x - z * x.dot(z)).normalized()
    local = Matrix((x, z.cross(x), z)).transposed().to_4x4(); local.translation = rigid.inverted() @ (W @ point)      # the grip's frame, in the prop's space without its scale
    V, F = _mesh_of(parts, local.inverted() @ rigid.inverted())      # the prop in the grip's frame, in world sizes
    size = sizes[0]; V = [v / size for v in V]
    r = _thickness((V, F), Vector(), Vector((0, 0, 1)), .45 * h.long)
    if r > .22 * h.long: raise ValueError(f'hold: the grip of {prop.name} is {2 * r * size * 1000:.0f} mm thick, and this hand closes round up to {.45 * h.long * size * 1000:.0f} mm')
    centre, axis, _ = grip_place(rig, side, 2 * r); skin = _skin(rig, side, meshes); give = .0012 / size
    thick = _fat(rig, side, h) * h.long; base = {f: (h.bones[f][0][0] - centre).dot(axis) for f in ('index', 'little')}
    top, guarded = _flare((V, F), r, h.long, 1); need = base['index'] + 2 * RADIUS['thumb'] * thick      # the room a thumb takes beside the first finger
    slide = min(need - top, _flare((V, F), r, h.long, -1)[0] + base['little'] - RADIUS['little'] * thick) if guarded else 0.0
    if slide > .002 / size:                                    # the hand goes down the grip, away from the guard, as far as the grip is long
        V = [v + Vector((0, 0, slide)) for v in V]; local.translation = local.translation - local.col[2].to_3d() * slide * size
        print(f'hold: the hand takes {prop.name} {slide * size * 1000:.0f} mm further from what stands out at its thumb\'s end')
    knuckles = (h.along - axis * h.along.dot(axis)).normalized(); turn = Matrix((knuckles, axis.cross(knuckles), axis)).transposed()
    for _ in range(12):                                       # against the palm: out while its skin is inside the grip, in while there is a gap
        M = Matrix.Translation(centre) @ turn.to_4x4(); far = _tree([M @ v for v in V], F)
        gap = min((far(p) for p in skin['hand.' + side]), default=0.0) + .001 / size
        if abs(gap) < .0005 / size or abs(gap) > .25 * h.long: break
        centre = centre + h.back * max(-.04 * h.long, min(.04 * h.long, gap))
    M = Matrix.Translation(centre) @ turn.to_4x4(); far = _tree([M @ v for v in V], F)
    P = poses(rig)['hilt']; out = {f: _close(h, f, s, skin, far, give) for f, s in zip(FINGERS, P['spread'])}
    laid = {f: _lay(h, f, [d for d, _ in _finger(h, f, out[f])]) for f in FINGERS}
    moves = {}                                                # the four fingers as closed: for each bone, where it went and how it turned
    for f in FINGERS:
        _, a_rest = h.flat(f)
        for k, ((d, a), (head, tail)) in enumerate(zip(_finger(h, f, out[f]), h.bones[f])):
            moves[f'{f} {k + 1}.{side}'] = (laid[f][k], _basis(d, a) @ _basis((tail - head).normalized(), a_rest).transposed(), head)

    own = [[], [], []]; on_V = []; on_F = []                  # the thumb's skin, bone by bone, and the skin of the closed fingers
    for o in meshes:
        T = rig.matrix_world.inverted() @ o.matrix_world; at = {g.index: g.name for g in o.vertex_groups}; number = {}
        for v in o.data.vertices:
            shares = _shares(rig, v, at); name, most = max(shares, key=lambda x: x[1], default=('', 0.0))      # the armature goes by shares, not by the weights as painted
            if name in moves and most > .3: number[v.index] = len(on_V); on_V.append(_as_posed(T @ v.co, shares, moves))
            w = [dict(shares).get(f'thumb {k}.{side}', 0.0) for k in (1, 2, 3)]; k = max(range(3), key=w.__getitem__)
            if w[k] > .3: own[k].append((T @ v.co, [(f'thumb {i + 1}.{side}', x) for i, x in enumerate(w) if x]))      # as the armature weighs them: by their share of all its weights
        o.data.calc_loop_triangles()
        on_F += [tuple(number[i] for i in tri.vertices) for tri in o.data.loop_triangles if all(i in number for i in tri.vertices)]
    own = [pts[::max(1, len(pts) // 200)] for pts in own]; closed = _tree(on_V, on_F)
    on_fingers = KDTree(len(on_V))
    for i, p in enumerate(on_V): on_fingers.insert(p, i)
    on_fingers.balance()

    def on_grip(q):
        """How far q is from the surface of the grip itself, flat or round: what else the prop has, further out than the grip, is not to rest on."""
        v = q - centre; off = abs((v - axis * v.dot(axis)).length - r); return abs(far(q)) if off < .6 * r else off

    worst = []                                                # how far each part of the thumb is inside something, as last measured

    def measured(dirs, joints):
        """How deep the thumb's own skin is inside the prop and the fingers (the three bones summed), and how far its tip is from anything to rest on."""
        deep = off = 0.0; worst.clear(); turned = _thumb_frames(h, dirs, centre - joints[1])
        bones = {f'thumb {k + 1}.{side}': (joints[k], G, h.bones['thumb'][k][0]) for k, G in enumerate(turned)}
        for k, pts in enumerate(own):
            now = [_as_posed(p, shares, bones) for p, shares in pts]; ds = [far(q) for q in now]
            if ds: worst.append(-min(ds)); deep += max(0.0, worst[-1] - give)
            if k and ds: worst.append(-min(closed(q) for q in now)); deep += max(0.0, worst[-1] - give)
            if k == 2 and ds: off = min(min(on_fingers.find(q)[2], on_grip(q)) for q in now)      # on a finger or on the grip itself: resting on a guard is not a hold
        return deep, off

    found = None
    for inside, loose, aim, beside in ((60, 60, 3, .95), (150, 90, 3, .5), (400, 120, .5, .95), (150, 300, .3, .5), (150, 300, 3, .2), (150, 150, 1, -.4), (400, 200, 1, -.4)):      # further tries only where the first leaves the tip in the air or in something: thin grips, small figures
        def real(dirs, joints):
            deep, off = measured(dirs, joints); return (inside * deep + loose * off) / h.long
        dirs = _thumb_on(h, P['thumb on'], laid, (centre, axis, r), real, aim=aim, beside=beside, plump=_fat(rig, side, h) > 1.2)
        joints = [h.bones['thumb'][0][0]]
        for d, (head, tail) in zip(dirs, h.bones['thumb']): joints.append(joints[-1] + d * (tail - head).length)
        tip = measured(dirs, joints)[1]; bad = 3 * max(0.0, max(worst, default=0.0) - .002 / size) + max(0.0, tip - .0025 / size) + 5 * max(0.0, r * .5 - (centre - joints[3]).dot(h.back))      # never behind the grip
        if found is None or bad < found[0]: found = (bad, dirs)
        if bad <= 0: break                          # resting on a finger or the grip, through neither
    out['thumb'] = found[1]
    out['face'] = centre - (h.bones['thumb'][0][0] + out['thumb'][0] * (h.bones['thumb'][0][1] - h.bones['thumb'][0][0]).length)
    _key(rig, side, h, out, frame)
    bpy.context.view_layer.update(); bone = rig.pose.bones['hand.' + side]
    world = rig.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted() @ M @ Matrix.Scale(1 / size, 4) @ local.inverted()
    if attach:
        prop.parent, prop.parent_type, prop.parent_bone = rig, 'BONE', 'hand.' + side; bpy.context.view_layer.update()
    loc, rot, _ = world.decompose(); prop.matrix_world = Matrix.LocRotScale(loc, rot, scaled); bpy.context.view_layer.update()
    if attach:
        kept = {k: [list(v) for v in out[k]] if k == 'thumb' else list(out[k]) for k in (*FINGERS, 'thumb', 'face')}
        rig['held'] = json.dumps({**_held(rig), side: {'prop': prop.name, 'rows': kept}})
    try: notes = grip_notes(rig, prop, side, meshes=meshes, quiet=True)['notes']
    except ValueError as e: notes = []; print(f'hold: done, but not checked. {e}')      # a modifier the check cannot see past: the prop is held all the same
    finding.show(notes, '  ')
    return {'diameter': 2 * r * size, 'matrix': prop.matrix_world.copy(), 'rows': out, 'at': M.translation.copy(), 'turn': M.to_quaternion(), 'notes': notes}


def _held(rig):
    """{side: {'prop': name, 'rows'}}: what hold() has put in this rig's hands and is still there."""
    out = json.loads(rig.get('held', '{}'))
    return {s: v for s, v in out.items() if (o := bpy.data.objects.get(v['prop'])) is not None and o.parent == rig and o.parent_bone == 'hand.' + s}


def _held_rows(rig, side):
    was = _held(rig).get(side)
    if not was: return None
    return {k: [Vector(v) for v in r] if k == 'thumb' else Vector(r) if k == 'face' else tuple(r) for k, r in was['rows'].items()}


def start(rig, side, frame):
    """How a new clip begins for this hand: closed round what it holds, or hanging."""
    rows = _held_rows(rig, side)
    if rows is None: hand(rig, side, 'rest', frame)
    else: _key(rig, side, Hand(rig, side), rows, frame)


def release(rig, side, frame=None):
    """Let go of what the hand holds: the prop stays where it is now, and no longer follows the hand. frame: look there first, and key the
    hanging hand at it. The prop was on the hand at every frame before this call and is on it at none after: keyed hand-overs are not made here."""
    was = _held(rig).get(side)
    if not was: raise ValueError(f'release: the hand of {rig.name} on side {side!r} holds nothing')
    if frame is not None: bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update(); prop = bpy.data.objects[was['prop']]; W = prop.matrix_world.copy()
    prop.parent, prop.parent_bone = None, ''; prop.parent_type = 'OBJECT'; prop.matrix_world = W
    left = _held(rig); left.pop(side, None); rig['held'] = json.dumps(left)
    if frame is not None: hand(rig, side, 'rest', frame)
    return prop


# ------------------------------------------------------------------ a pose on the rig
def rows(rig, side, pose, curl=0.0, diameter=None):
    """A pose worked out for this hand: {finger: (spread, b1, b2, b3, lean), 'thumb': [three directions in the armature's space]}."""
    table = poses(rig)
    if pose not in table: raise ValueError(f'there is no hand pose {pose!r}. There are: {", ".join(sorted(table))}')
    P = table[pose]; h = Hand(rig, side); out = {}; prop = None
    if 'fingers' in P: out = {f: tuple(r) for f, r in zip(FINGERS, P['fingers'])}
    elif 'share' in P:
        if not 0 <= curl <= 1: raise ValueError(f'curl runs from 0 (flat) to 1 (closed), not {curl}')
        out = {f: (s, *(b * curl * k for b in P['bend']), 0) for f, s, k in zip(FINGERS, P['spread'], P['share'])}
    else:
        d = P['diameter'] if diameter is None else diameter
        if not 0 < d < .45 * h.long: raise ValueError(f'this hand of {h.long * 100:.0f} cm closes round a grip up to {.45 * h.long * 1000:.0f} mm thick, not {d * 1000:.0f} mm')
        prop = grip_place(rig, side, d)
        out = {f: _wrap(h, f, s, *prop) for f, s in zip(FINGERS, P['spread'])}
    if P.get('eases'):
        e = (_fat(rig, side, h) - 1) * EASE
        out.update({f: (s, b1 - e / 2, b2 - e, b3 - e, l) for f, (s, b1, b2, b3, l) in out.items() if b1 > 45})
    if 'thumb on' in P:
        laid = {f: _lay(h, f, [d for d, _ in _finger(h, f, out[f])]) for f in FINGERS}
        out['thumb'] = _thumb_on(h, P['thumb on'], laid, prop, fat=_fat(rig, side, h))
    elif 'thumb closed' in P: out['thumb'] = [h.to(*a).normalized().slerp(h.to(*b).normalized(), curl) for a, b in zip(P['thumb'], P['thumb closed'])]
    else: out['thumb'] = [h.to(*a).normalized() for a in P['thumb']]
    if 'thumb chubby' in P:
        t = max(0.0, min(1.0, (_fat(rig, side, h) - 1) / .67))
        out['thumb'] = [a.slerp(h.to(*b).normalized(), t) for a, b in zip(out['thumb'], P['thumb chubby'])]
    if P.get('eases'): out['face'] = h.back.copy()            # a closed hand's thumb lies in front of the fingers: its pad looks back at them
    elif prop: out['face'] = prop[0] - (h.bones['thumb'][0][0] + out['thumb'][0] * (h.bones['thumb'][0][1] - h.bones['thumb'][0][0]).length)
    return out


def hand(rig, side, pose, frame=1, curl=0.0, diameter=None):
    """Key one hand in a pose of the table, at `frame` (a number or a list of them; None: set it and key nothing). curl: for 'open', 0 flat to
    1 closed. diameter: for 'hilt', the thickness of the grip in metres. Returns the rows it used. The scale of the bones is left alone."""
    h = Hand(rig, side); want = rows(rig, side, pose, curl, diameter); _key(rig, side, h, want, frame)
    return want


def _key(rig, side, h, want, frame):
    local = {}
    for f in FINGERS:
        _, a = h.flat(f); before = Matrix.Identity(3)
        for k, ((d, axis), (head, tail)) in enumerate(zip(_finger(h, f, want[f]), h.bones[f])):
            rest = (tail - head).normalized(); G = _basis(d, axis) @ _basis(rest, a).transposed()
            local[f'{f} {k + 1}.{side}'] = before.inverted() @ G; before = G
    before = Matrix.Identity(3)
    for k, G in enumerate(_thumb_frames(h, want['thumb'], want.get('face'))):
        local[f'thumb {k + 1}.{side}'] = before.inverted() @ G; before = G
    frames = [] if frame is None else frame if isinstance(frame, (list, tuple, range)) else [frame]
    for name, L in local.items():
        pb = rig.pose.bones[name]; rest = pb.bone.matrix_local.to_3x3(); q = (rest.inverted() @ L @ rest).to_quaternion()
        if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = q; path = 'rotation_quaternion'      # a bone that turns by angles keeps doing so, or its older keys would stop counting
        elif pb.rotation_mode == 'AXIS_ANGLE': axis, angle = q.to_axis_angle(); pb.rotation_axis_angle = (angle, *axis); path = 'rotation_axis_angle'
        else: pb.rotation_euler = q.to_euler(pb.rotation_mode, pb.rotation_euler); path = 'rotation_euler'
        for f in frames: pb.keyframe_insert(path, frame=f)


def angles(rig, side):
    """The rows read back from the posed bones, as the hand stands now: {finger: (spread, b1, b2, b3, lean), 'thumb': three directions as
    (along, toward the thumb, toward the back)}. Bent wrist and turned arm do not count."""
    bpy.context.view_layer.update(); h = Hand(rig, side); P = rig.pose.bones
    carried = P['hand.' + side].matrix.to_3x3() @ P['hand.' + side].bone.matrix_local.to_3x3().inverted()
    back = carried.inverted(); out = {}
    for f in FINGERS:
        _, a = h.flat(f); G = [back @ P[f'{f} {k}.{side}'].matrix.to_3x3() @ P[f'{f} {k}.{side}'].bone.matrix_local.to_3x3().inverted() for k in (1, 2, 3)]
        now = [(M @ (t - s)).normalized() for M, (s, t) in zip(G, h.bones[f])]; axis = (G[0] @ a).normalized(); a0 = h.along.cross(-h.back).normalized()
        lean_to = (-h.back).cross(h.side_)                     # the axis the lean turns about
        across = axis - lean_to * axis.dot(lean_to)
        spread = math.degrees(math.asin(max(-1, min(1, -axis.dot(h.along) * (1 if a0.dot(h.side_) > 0 else -1)))))
        flat0 = _turn(h.along.cross(h.side_), spread) @ a0; flat0 -= lean_to * flat0.dot(lean_to)      # the lean turns about the hand's long axis and leaves that part alone
        lean = math.degrees(flat0.angle(across))
        if (_turn(lean_to, lean) @ flat0 - across).length > (_turn(lean_to, -lean) @ flat0 - across).length: lean = -lean
        unlean = _turn(lean_to, -lean); ax = unlean @ axis; prev = _turn(h.along.cross(h.side_), spread) @ h.along; bends = []
        for d in now:
            d = unlean @ d; bends.append(math.degrees(math.atan2(prev.cross(d).dot(ax), prev.dot(d)))); prev = d
        out[f] = (spread, *bends, lean)
    out['thumb'] = []
    for k, (s, t) in enumerate(h.bones['thumb']):
        G = back @ P[f'thumb {k + 1}.{side}'].matrix.to_3x3() @ P[f'thumb {k + 1}.{side}'].bone.matrix_local.to_3x3().inverted()
        d = (G @ (t - s)).normalized(); out['thumb'].append((d.dot(h.along), d.dot(h.side_), d.dot(h.back)))
    return out
