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
import finding
from finding import must
if bpy.app.version < (5, 0): raise RuntimeError(f'hands.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

FINGERS = ('index', 'middle', 'ring', 'little')
MOST = (95, 120, 85)                                      # the furthest a closing finger goes at its three joints
RADIUS = {'index': .056, 'middle': .057, 'ring': .054, 'little': .048, 'thumb': .062}      # half the thickness of a finger, as a share of the hand from wrist to middle fingertip
GRIP = -.01                                              # how far beyond the knuckle's own joint a held grip lies, the same share
SOFT = .008                                               # how far the flesh of the palm and of the thumb's ball gives round what is held, m
PALM = .095                                               # from the middle of the hand to the skin of the palm, the same share

_REST = [(1.5, 21, 18, 7, 0), (0, 26, 23, 9, 0), (-1, 30, 27, 10, 0), (-2, 31, 28, 10, 0)]
_FIST = [(1, 76, 106, 72, 0), (0, 79, 108, 72, 0), (-1, 81, 110, 72, 2), (-3, 84, 110, 72, 5)]
HANDS = {
    'rest': {'fingers': _REST, 'thumb': [(.72, .58, -.38), (.86, .30, -.41), (.90, .14, -.41)]},        # the hand hanging at the side
    # open: spread and curl. curl 0 is flat and fanned, 1 closed to 70, 80 and 50 degrees, each finger taking its share of that
    'open': {'spread': (6.5, .5, -5.5, -12), 'bend': (70, 80, 50), 'share': (.75, .95, 1.10, 1.25),
             'thumb': [(.60, .78, -.18), (.74, .66, -.14), (.80, .59, -.11)], 'thumb closed': [(.62, .50, -.60), (.80, .05, -.60), (.75, -.30, -.59)]},
    'palm': {'fingers': [(3, 3, 5, 3, 0), (0, 2, 4, 3, 0), (-3, 3, 5, 4, 0), (-7, 6, 8, 5, 0)], 'thumb': [(.72, .68, -.15), (.90, .42, -.08), (.95, .31, -.02)]},
    # the thumb lies flat across the middle bones of two fingers (its last joint on the first, its tip by the second), or 'thumb on' one: the finger,
    # which of its bones and how far along it
    'fist': {'fingers': _FIST, 'thumb across': ('index', 'middle')},
    'point': {'fingers': [(2, 6, 8, 5, 0), *_FIST[1:]], 'thumb across': ('middle', 'ring')},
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
def _thumb_on(h, on, fingers, prop=None, across=None, skin=None):
    """Three directions that lay the thumb's tip on a finger (or the grip it wraps) from outside, through nothing. on: (finger, bone 1 to 3, how far
    along it). fingers: the joint points of the four fingers as posed. prop: (centre, axis, radius) that the thumb goes round too."""
    finger, k, t = on if on else (across[1], 2, .5); P = fingers[finger]; spot = P[k - 1].lerp(P[k], t)
    # out of the finger: away from the middle of what the fingers close round, or to the palm when there is nothing
    if prop: c, ax, _ = prop; heart = c + ax * (spot - c).dot(ax)
    else: heart = (fingers[finger][0] + fingers[finger][3]) / 2 + h.to(0, 0, .02 * h.long)
    out = (spot - heart).normalized(); out = (out + h.side_ * .35).normalized()
    rt = RADIUS['thumb'] * h.long; target = spot + out * (rt + RADIUS[finger] * h.long) * .92
    lens = [(tail - head).length for head, tail in h.bones['thumb']]; base = h.bones['thumb'][0][0]
    joint = None
    if across:                                                # a fist: the two points lie on the palm's side of the middle bones, and the thumb runs over both
        under = lambda f: fingers[f][1].lerp(fingers[f][2], .5) - h.back * (rt + RADIUS[f] * h.long) * .9
        joint, target = under(across[0]), under(across[1])
        F = fingers[across[0]]                                # the first joint against the side of that finger's loop, which it covers
        cover = (F[0] + F[1] + F[2] + F[3]) / 4 + h.side_ * (rt + RADIUS[across[0]] * h.long) * .9

    def cost(angles):
        dirs = [h.to(math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)) for a, e in angles]
        pts = [base]
        for d, n in zip(dirs, lens): pts.append(pts[-1] + d * n)
        tip = pts[2].lerp(pts[3], .75); c = 3 * (tip - target).length / h.long
        if joint: c += (3 * (pts[2] - joint).length + 1.5 * (pts[1] - cover).length) / h.long
        for i in range(3):
            a, b = pts[i], pts[i + 1]; r = rt * (1.15, 1.0, .9)[i]
            if i:                                              # the first bone lies in the ball of the thumb, against the palm
                for f in FINGERS:
                    F = fingers[f]
                    for j in range(3): c += 25 * max(0, (r + RADIUS[f] * h.long) * .86 - _near(a, b, F[j], F[j + 1])) / h.long
            if prop:
                centre, axis, radius = prop
                for s in (.25, .5, .75, 1.0):
                    v = a.lerp(b, s) - centre; c += 20 * max(0, radius + r * .9 - (v - axis * v.dot(axis)).length) / h.long
        F = fingers['index']                                  # and it lies against the hand, not in a loop beside it
        c += .6 * max(0, min(_near(pts[2], pts[2], F[j], F[j + 1]) for j in range(3)) - (rt + RADIUS['index'] * h.long)) / h.long
        for i in (0, 1): c += .10 * max(0, 1 - dirs[i].dot(dirs[i + 1]) - .25)       # no joint of the thumb folds past about 40 degrees for free
        c += (.06 if joint else .25) * (1 - dirs[2].dot(-h.side_))                # the tip points across, toward the little finger
        c += .35 * max(0, 1 - dirs[2].dot(dirs[1]) - .4) + .12 * (1 - dirs[0].dot(h.to(.64, .55, -.54).normalized()))
        if skin: c += skin(dirs, pts)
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


# ------------------------------------------------------------------ a prop in the hand
def _grip_of(prop, grip):
    """The grip of a prop in its own space, as a frame: origin at the middle of the grip, Z along it toward the thumb's side, X the way the
    knuckles look. grip: an empty parented to the prop, or (point, axis) in the prop's own space; left out, its child empty called 'grip'."""
    if grip is None:
        grip = next((o for o in prop.children if o.type == 'EMPTY' and finding.named(o.name, 'grip')), None)
        if grip is None: raise ValueError(f'hold: {prop.name} says nowhere where it is held: give grip=(point, axis) in its own space, or parent an empty called grip to it, its Z along the grip')
    if isinstance(grip, bpy.types.Object):
        bpy.context.view_layer.update(); M = prop.matrix_world.inverted() @ grip.matrix_world
        return Matrix.LocRotScale(M.translation, M.to_quaternion(), None)
    point, axis = Vector(grip[0]), Vector(grip[1]).normalized()
    return Matrix.LocRotScale(point, axis.to_track_quat('Z', 'Y'), None)


def _mesh_of(objects, M):
    """Points and triangles of these meshes as they are drawn without outlines, carried by M @ matrix_world."""
    V, F = [], []; dg = bpy.context.evaluated_depsgraph_get()
    for o in objects:
        off = [m for m in o.modifiers if m.type == 'SOLIDIFY' and m.use_flip_normals and m.show_viewport]
        for m in off: m.show_viewport = False
        if off: dg.update()
        E = o.evaluated_get(dg); me = E.to_mesh(); me.calc_loop_triangles(); T = M @ o.matrix_world; n = len(V)
        V += [T @ v.co for v in me.vertices]; F += [tuple(n + i for i in t.vertices) for t in me.loop_triangles]
        E.to_mesh_clear()
        for m in off: m.show_viewport = True
    return V, F


def _tree(V, F):
    tree = BVHTree.FromPolygons(V, F)

    def far(p):
        """How far p lies outside the surface: negative inside it."""
        q, n, _, d = tree.find_nearest(p); return d if (p - q).dot(n) >= 0 else -d
    return far


def _thickness(far, centre, axis, reach):
    """The radius of a grip, read off its surface: rays straight out from the middle, the middle one of their lengths."""
    V, F = far; tree = BVHTree.FromPolygons(V, F); u = axis.orthogonal().normalized(); hits = []
    for s in (-.25, 0, .25):
        for k in range(12):
            d = Matrix.Rotation(k * math.pi / 6, 3, axis) @ u; hit = tree.ray_cast(centre + axis * s * reach, d, reach)
            if hit[0] is not None: hits.append(hit[3])
    if len(hits) < 18: raise ValueError(f'hold: no grip round the point given ({len(hits)} of 36 rays from it meet the surface within {reach * 1000:.0f} mm): is it inside the handle, in the prop\'s own space?')
    return sorted(hits)[len(hits) // 2]


def _skin(rig, side, meshes):
    """{bone: points} of the skin that each bone of the hand carries, at rest in the armature's space."""
    names = ['hand.' + side, *(f'{f} {k}.{side}' for f in (*FINGERS, 'thumb') for k in (1, 2, 3))]; out = {n: [] for n in names}
    for o in meshes:
        T = rig.matrix_world.inverted() @ o.matrix_world; at = {g.index: g.name for g in o.vertex_groups if g.name in out}
        for v in o.data.vertices:
            for g in v.groups:
                if g.group in at and g.weight > .6: out[at[g.group]].append(T @ v.co)
    return out


def skins(rig, side):
    """The meshes bound to this rig that carry the fingers of one side."""
    return [o for o in bpy.data.objects if o.type == 'MESH' and f'index 3.{side}' in o.vertex_groups and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]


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
    Keys the fingers at `frame` (None: sets them only). Returns {'diameter' in the rig's units, 'matrix': the prop's world matrix, 'rows'}.
    Check it with rig_check.grip(rig, prop, side)."""
    h = Hand(rig, side); meshes = list(meshes or skins(rig, side))
    if not meshes: raise ValueError(f'hold: no mesh bound to {rig.name} carries the fingers of side {side!r}: bind the body first (motion.bind_auto)')
    parts = [o for o in (prop, *prop.children_recursive) if o.type == 'MESH']
    if not parts: raise ValueError(f'hold: {prop.name} has no mesh')
    local = _grip_of(prop, grip); bpy.context.view_layer.update()
    V, F = _mesh_of(parts, local.inverted() @ prop.matrix_world.inverted())      # the prop in the grip's frame, in world sizes
    size = rig.matrix_world.to_scale()[0]; V = [v / size for v in V]
    r = _thickness((V, F), Vector(), Vector((0, 0, 1)), .45 * h.long)
    if r > .22 * h.long: raise ValueError(f'hold: the grip of {prop.name} is {2 * r * size * 1000:.0f} mm thick, and this hand closes round up to {.45 * h.long * size * 1000:.0f} mm')
    centre, axis, _ = grip_place(rig, side, 2 * r); skin = _skin(rig, side, meshes); give = .0012 / size
    knuckles = (h.along - axis * h.along.dot(axis)).normalized(); turn = Matrix((knuckles, axis.cross(knuckles), axis)).transposed()
    for _ in range(12):                                       # against the palm: out while its skin is inside the grip, in while there is a gap
        M = Matrix.Translation(centre) @ turn.to_4x4(); far = _tree([M @ v for v in V], F)
        gap = min((far(p) for p in skin['hand.' + side]), default=0.0) + .001 / size
        if abs(gap) < .0005 / size or abs(gap) > .25 * h.long: break
        centre = centre + h.back * max(-.04 * h.long, min(.04 * h.long, gap))
    M = Matrix.Translation(centre) @ turn.to_4x4(); far = _tree([M @ v for v in V], F)
    P = poses(rig)['hilt']; out = {f: _close(h, f, s, skin, far, give) for f, s in zip(FINGERS, P['spread'])}
    laid = {f: _lay(h, f, [d for d, _ in _finger(h, f, out[f])]) for f in FINGERS}
    rest = [(tail - head).normalized() for head, tail in h.bones['thumb']]; own = [[(p, 1.0) for p in skin[f'thumb {k}.{side}']] for k in (1, 2, 3)]
    for o in meshes:                                          # the ball of the thumb is shared with the palm: those points go part of the way
        T = rig.matrix_world.inverted() @ o.matrix_world; at = o.vertex_groups.get(f'thumb 1.{side}')
        own[0] += [(T @ v.co, g.weight) for v in o.data.vertices for g in v.groups if at and g.group == at.index and .3 < g.weight <= .6]
    own = [pts[::max(1, len(pts) // 40)] for pts in own]
    posed = []                                                # the four fingers' own skin as it is closed, to rest the thumb on
    for f in FINGERS:
        _, a_rest = h.flat(f)
        for k, ((d, a), (head, tail)) in enumerate(zip(_finger(h, f, out[f]), h.bones[f])):
            G = _basis(d, a) @ _basis((tail - head).normalized(), a_rest).transposed(); posed += [laid[f][k] + G @ (p - head) for p in skin[f'{f} {k + 1}.{side}']]
    on_fingers = KDTree(len(posed))
    for i, p in enumerate(posed): on_fingers.insert(p, i)
    on_fingers.balance()

    def real(dirs, joints):
        """The thumb's own skin against the prop and the fingers: a price for each millimetre inside, and for a tip that rests on nothing."""
        before = Matrix.Identity(3); cost = 0.0; off = 0.0
        for k, (d, pts) in enumerate(zip(dirs, own)):
            G = (before @ rest[k]).rotation_difference(d).to_matrix() @ before; before = G; head = h.bones['thumb'][k][0]
            now = [p + (joints[k] + G @ (p - head) - p) * w for p, w in pts]; ds = [far(q) for q in now]
            if ds: cost += 60 * max(0.0, -min(ds) - give) / h.long
            if k == 2 and ds: off = min(min(abs(x) for x in ds), min(on_fingers.find(q)[2] for q in now))
        return cost + 60 * off / h.long
    out['thumb'] = _thumb_on(h, P.get('thumb on'), laid, (centre, axis, r), P.get('thumb across'), real)
    _key(rig, side, h, out, frame)
    bpy.context.view_layer.update(); bone = rig.pose.bones['hand.' + side]
    world = rig.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted() @ M @ Matrix.Scale(1 / size, 4) @ local.inverted()
    if attach:
        prop.parent, prop.parent_type, prop.parent_bone = rig, 'BONE', 'hand.' + side; bpy.context.view_layer.update()
    loc, rot, _ = world.decompose(); prop.matrix_world = Matrix.LocRotScale(loc, rot, prop.matrix_world.to_scale()); bpy.context.view_layer.update()
    return {'diameter': 2 * r * size, 'matrix': prop.matrix_world.copy(), 'rows': out}


# ------------------------------------------------------------------ is it held
def check_grip(rig, prop, side, meshes=None, near=.003, quiet=False):
    """Is the prop held? Measured on the skin as it is posed now: every fingertip on the prop within `near`, none of the hand through it, the
    palm against it, and the thumb resting on the prop or over the fingers, not through them. Returns {'gap': {finger: how far its tip is off,
    m}, 'deep': the deepest the hand is inside the prop, m, 'notes'}. Use it through rig_check.grip."""
    meshes = list(meshes or skins(rig, side)); parts = [o for o in (prop, *prop.children_recursive) if o.type == 'MESH']
    if not meshes: raise ValueError(f'grip: no mesh bound to {rig.name} carries the fingers of side {side!r}')
    if not parts: raise ValueError(f'grip: {prop.name} has no mesh')
    bpy.context.view_layer.update(); held = _tree(*_mesh_of(parts, Matrix.Identity(4)))
    notes = []; gap = {}; deep = {}; mm = lambda d: f'{d * 1000:.0f} mm'; tips = {f'{f} 3.{side}': f for f in (*FINGERS, 'thumb')}
    for o in meshes:
        V, F = _mesh_of([o], Matrix.Identity(4))
        if len(V) != len(o.data.vertices): raise ValueError(f'grip: a modifier of {o.name} adds or removes points, so the skin of each finger cannot be told apart: turn it off for the check')
        at = {g.index: g.name for g in o.vertex_groups}; part = []
        for v in o.data.vertices:
            w = max(((g.weight, at.get(g.group, '')) for g in v.groups), default=(0, ''))
            name = w[1]; finger = name.split(' ')[0] if name.endswith('.' + side) else ''
            part.append(('hand' if name == 'hand.' + side else 'ball' if name == f'thumb 1.{side}' else finger if finger in (*FINGERS, 'thumb') else '', tips.get(name)))
        fingers = _tree(V, [t for t in F if all(part[i][0] != 'thumb' for i in t)])
        for (who, tip), p in zip(part, V):
            if not who: continue
            d = held(p); deep[who] = min(deep.get(who, 0.0), d)
            if tip: gap[tip] = min(gap.get(tip, 1e9), max(d, 0.0), *([abs(fingers(p))] if tip == 'thumb' else []))
            if tip == 'thumb': deep['thumb through'] = min(deep.get('thumb through', 0.0), fingers(p))
    for f in (*FINGERS, 'thumb'):
        if gap.get(f, 0) > near:
            notes.append(must(f'the {f} finger stands {mm(gap[f])} off {prop.name}' if f != 'thumb' else f'the thumb stands {mm(gap[f])} off {prop.name} and off the fingers', 'Hold it again (motion.hold), or move the grip to where the hand can close round it', object=prop.name))
    for who in ('hand', 'ball', *FINGERS, 'thumb'):
        if deep.get(who, 0) < -(SOFT if who in ('hand', 'ball') else near):
            notes.append(must(f'{dict(hand="the palm", ball="the ball of the thumb", thumb="the thumb").get(who, f"the {who} finger")} passes {mm(-deep[who])} into {prop.name}', 'Hold it again (motion.hold); a prop that was moved or a pose keyed since goes through the hand', object=prop.name))
    if deep.get('thumb through', 0) < -near:
        notes.append(must(f'the thumb passes {mm(-deep["thumb through"])} through the fingers', 'Lay it over them: motion.hold or motion.hand(rig, side, "fist")', object=prop.name))
    palm = min((held(p) for o in meshes for p in _palm_points(rig, side, o)), default=0.0)
    if palm > max(near, .005): notes.append(must(f'the grip of {prop.name} lies {mm(palm)} off the palm', 'Hold it again (motion.hold), which sets the grip against the palm', object=prop.name))
    finding.done(notes, prop.name, 'rig_check.grip', quiet, f'{prop.name}: held, fingertips within {mm(max(gap.values(), default=0))}')
    return {'gap': {k: v for k, v in gap.items()}, 'deep': -min(deep.values(), default=0.0), 'notes': notes}


def _palm_points(rig, side, mesh):
    """The posed points of the skin that follows the hand bone alone or nearly."""
    V, _ = _mesh_of([mesh], Matrix.Identity(4)); at = mesh.vertex_groups.get('hand.' + side)
    if not at: return []
    return [p for v, p in zip(mesh.data.vertices, V) if any(g.group == at.index and g.weight > .6 for g in v.groups)]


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
    if 'thumb on' in P or 'thumb across' in P:
        laid = {f: _lay(h, f, [d for d, _ in _finger(h, f, out[f])]) for f in FINGERS}
        out['thumb'] = _thumb_on(h, P.get('thumb on'), laid, prop, P.get('thumb across'))
    elif 'thumb closed' in P: out['thumb'] = [h.to(*a).normalized().slerp(h.to(*b).normalized(), curl) for a, b in zip(P['thumb'], P['thumb closed'])]
    else: out['thumb'] = [h.to(*a).normalized() for a in P['thumb']]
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
    for k, (d, (head, tail)) in enumerate(zip(want['thumb'], h.bones['thumb'])):      # each bone swings the shortest way from where its parent carries it
        rest = (tail - head).normalized(); G = (before @ rest).rotation_difference(d).to_matrix() @ before
        local[f'thumb {k + 1}.{side}'] = before.inverted() @ G; before = G
    frames = [] if frame is None else frame if isinstance(frame, (list, tuple, range)) else [frame]
    for name, L in local.items():
        pb = rig.pose.bones[name]; rest = pb.bone.matrix_local.to_3x3(); pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = (rest.inverted() @ L @ rest).to_quaternion()
        for f in frames: pb.keyframe_insert('rotation_quaternion', frame=f)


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
