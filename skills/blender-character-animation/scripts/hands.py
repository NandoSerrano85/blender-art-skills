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
import json, math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'hands.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Matrix

FINGERS = ('index', 'middle', 'ring', 'little')
MOST = (95, 120, 85)                                      # the furthest a closing finger goes at its three joints
RADIUS = {'index': .050, 'middle': .051, 'ring': .048, 'little': .043, 'thumb': .058}      # half the thickness of a finger, as a share of the hand from wrist to middle fingertip
GRIP = -.01                                              # how far beyond the knuckle's own joint a held grip lies, the same share
PALM = .095                                               # from the middle of the hand to the skin of the palm, the same share

_REST = [(3, 24, 20, 12, 0), (0, 32, 28, 16, 0), (-2.5, 39, 34, 20, 0), (-6, 44, 38, 22, 0)]
_FIST = [(1, 86, 106, 70, 0), (0, 89, 108, 70, 0), (-1, 91, 110, 70, 2), (-3, 93, 110, 70, 5)]
HANDS = {
    'rest': {'fingers': _REST, 'thumb': [(.72, .58, -.38), (.86, .30, -.41), (.90, .14, -.41)]},        # the hand hanging at the side
    # open: spread and curl. curl 0 is flat and fanned, 1 closed to 70, 80 and 50 degrees, each finger taking its share of that
    'open': {'spread': (6.5, .5, -5.5, -12), 'bend': (70, 80, 50), 'share': (.75, .95, 1.10, 1.25),
             'thumb': [(.60, .78, -.18), (.74, .66, -.14), (.80, .59, -.11)], 'thumb closed': [(.62, .50, -.60), (.80, .05, -.60), (.75, -.30, -.59)]},
    'palm': {'fingers': [(3, 3, 5, 3, 0), (0, 2, 4, 3, 0), (-3, 3, 5, 4, 0), (-7, 6, 8, 5, 0)], 'thumb': [(.72, .68, -.15), (.90, .42, -.08), (.95, .31, -.02)]},
    # the thumb lies on a finger: which, on which of its bones and how far along it, from the side `from` (the thumb's side and the palm's)
    'fist': {'fingers': _FIST, 'thumb on': ('middle', 2, .65)},
    'point': {'fingers': [(2, 6, 8, 5, 0), *_FIST[1:]], 'thumb on': ('middle', 2, .65)},
    'hilt': {'spread': (1, 0, -1, -3), 'diameter': .032, 'thumb on': ('index', 3, .3)},     # the bends are worked out from the thickness of the grip
}


# ------------------------------------------------------------------ the hand as the rig has it
def poses(rig):
    """The table for this rig: HANDS, with what hand_poses wrote on the rig in place of its entries."""
    own = json.loads(rig.get('hand poses', '{}'))
    return {k: {**HANDS.get(k, {}), **own.get(k, {})} for k in {*HANDS, *own}}


def hand_poses(rig, table):
    """A character's own poses, kept on the rig: {'rest': {'fingers': [...]}, 'wave': {'fingers': [...], 'thumb': [...]}}. A pose replaces only
    the entries it names; a new name starts empty."""
    own = json.loads(rig.get('hand poses', '{}'))
    for k, v in table.items(): own[k] = {**own.get(k, {}), **v}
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
def grip(rig, side, diameter):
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
def _thumb_on(h, on, fingers, prop=None):
    """Three directions that lay the thumb's tip on a finger (or the grip it wraps) from outside, through nothing. on: (finger, bone 1 to 3, how far
    along it). fingers: the joint points of the four fingers as posed. prop: (centre, axis, radius) that the thumb goes round too."""
    finger, k, t = on; P = fingers[finger]; spot = P[k - 1].lerp(P[k], t)
    # out of the finger: away from the middle of what the fingers close round, or to the palm when there is nothing
    if prop: c, ax, _ = prop; heart = c + ax * (spot - c).dot(ax)
    else: heart = (fingers[finger][0] + fingers[finger][3]) / 2 + h.to(0, 0, .02 * h.long)
    out = (spot - heart).normalized(); out = (out + h.side_ * .35).normalized()
    rt = RADIUS['thumb'] * h.long; target = spot + out * (rt + RADIUS[finger] * h.long) * .92
    lens = [(tail - head).length for head, tail in h.bones['thumb']]; base = h.bones['thumb'][0][0]

    def cost(angles):
        dirs = [h.to(math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)) for a, e in angles]
        pts = [base]
        for d, n in zip(dirs, lens): pts.append(pts[-1] + d * n)
        tip = pts[2].lerp(pts[3], .75); c = 3 * (tip - target).length / h.long
        for i in range(3):
            a, b = pts[i], pts[i + 1]; r = rt * (1.15, 1.0, .9)[i]
            if i:                                              # the first bone lies in the ball of the thumb, against the palm
                for f in FINGERS:
                    F = fingers[f]
                    for j in range(3): c += 25 * max(0, (r + RADIUS[f] * h.long) * .86 - _near(a, b, F[j], F[j + 1])) / h.long
            if prop:
                centre, axis, radius = prop
                for s in (.25, .5, .75, 1.0):
                    v = a.lerp(b, s) - centre; c += 4 * max(0, radius + r * .8 - (v - axis * v.dot(axis)).length) / h.long
        F = fingers['index']                                  # and it lies against the hand, not in a loop beside it
        c += .6 * max(0, min(_near(pts[2], pts[2], F[j], F[j + 1]) for j in range(3)) - (rt + RADIUS['index'] * h.long)) / h.long
        for i in (0, 1): c += .10 * max(0, 1 - dirs[i].dot(dirs[i + 1]) - .25)       # no joint of the thumb folds past about 40 degrees for free
        c += .25 * (1 - dirs[2].dot(-h.side_))                # the tip points across, toward the little finger
        c += .35 * max(0, 1 - dirs[2].dot(dirs[1]) - .4) + .12 * (1 - dirs[0].dot(h.to(.64, .55, -.54).normalized()))
        return c, dirs

    found = None                                               # a search from several starts, or it stops beside the first obstacle
    for start in (((40, -40), (5, -40), (-30, -25)), ((30, -55), (-10, -55), (-60, -30)), ((20, -35), (-40, -55), (-80, -20)), ((50, -55), (10, -70), (-40, -50)),
                  ((45, -55), (-60, -45), (-90, -10)), ((20, -65), (-45, -60), (-100, 10)), ((60, -45), (-20, -70), (-80, -30))):
        best = [[math.radians(a), math.radians(e)] for a, e in start]; have = cost(best)[0]; step = math.radians(20)
        while step > math.radians(.4):
            moved = False
            for i in range(3):
                for j in (0, 1):
                    for sign in (step, -step):
                        trial = [list(x) for x in best]; trial[i][j] += sign; c = cost(trial)[0]
                        if c < have - 1e-6: best, have, moved = trial, c, True; break
            if not moved: step /= 2
        if found is None or have < found[0]: found = (have, cost(best)[1])
    return found[1]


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
        prop = grip(rig, side, d)
        out = {f: _wrap(h, f, s, *prop) for f, s in zip(FINGERS, P['spread'])}
    if 'thumb on' in P:
        laid = {f: _lay(h, f, [d for d, _ in _finger(h, f, out[f])]) for f in FINGERS}
        out['thumb'] = _thumb_on(h, P['thumb on'], laid, prop)
    elif 'thumb closed' in P: out['thumb'] = [h.to(*a).normalized().slerp(h.to(*b).normalized(), curl) for a, b in zip(P['thumb'], P['thumb closed'])]
    else: out['thumb'] = [h.to(*a).normalized() for a in P['thumb']]
    return out


def hand(rig, side, pose, frame=1, curl=0.0, diameter=None):
    """Key one hand in a pose of the table, at `frame` (a number or a list of them; None: set it and key nothing). curl: for 'open', 0 flat to
    1 closed. diameter: for 'hilt', the thickness of the grip in metres. Returns the rows it used. The scale of the bones is left alone."""
    h = Hand(rig, side); want = rows(rig, side, pose, curl, diameter); local = {}
    for f in FINGERS:
        _, a = h.flat(f); before = Matrix.Identity(3)
        for k, ((d, axis), (head, tail)) in enumerate(zip(_finger(h, f, want[f]), h.bones[f])):
            rest = (tail - head).normalized(); G = _basis(d, axis) @ _basis(rest, a).transposed()
            local[f'{f} {k + 1}.{side}'] = before.inverted() @ G; before = G
    before = Matrix.Identity(3)
    for k, (d, (head, tail)) in enumerate(zip(want['thumb'], h.bones['thumb'])):      # each bone swings the shortest way from where its parent carries it
        rest = (tail - head).normalized(); G = (before @ rest).rotation_difference(d).to_matrix() @ before
        local[f'thumb {k + 1}.{side}'] = before.inverted() @ G; before = G
    frames = [] if frame is None else frame if isinstance(frame, (list, tuple, range)) else [frame]
    for name, L in local.items():
        pb = rig.pose.bones[name]; rest = pb.bone.matrix_local.to_3x3(); pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = (rest.inverted() @ L @ rest).to_quaternion()
        for f in frames: pb.keyframe_insert('rotation_quaternion', frame=f)
    return want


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
