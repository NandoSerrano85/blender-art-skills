"""Clothes that hang free (skirt, coat tails, cape, tunic hem) and straps laid on the figure. Tight clothes are garment.py's.

    import figure as f, garment as g, loose as l
    shorts = g.trousers(body, length=.3, name='shorts')                       # body: figure.retopo(b), bound to its rig
    waist, knee = l.level(body, 'waist'), l.level(body, 'knee')
    skirt = l.sheet(body, top=waist, hem=knee + .04, over=[shorts], panels=l.PANELS, swing=True, flare=.24,
                    folds=[((30, 0), 26, .07, .016), ((140, .1), 150, .06, -.014)], name='skirt')
    sash = l.strap([body.mesh, shorts], plane=l.sash(body, 'L'), name='sash')
    l.clearance(body, [skirt], over=[shorts])                                 # knee up, squat, arm raised, stride

Round the body an angle is in degrees: 0 is the front, 90 the figure's left, 180 the back. A height is a share of the figure's height from
the floor, so that one line of numbers fits a child and a grown man; level() reads it off a joint. Widths, gaps and folds are shares too.
Method: a loose garment as one sheet through measured level cuts, its points at equal lengths, folds as a short list, is anime-pilot's
(Andrew DiZenzo, MIT); the code here is our own.
"""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'loose.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc
from mathutils.kdtree import KDTree
import finding, garment as g
from finding import must, note, should

MOST_FOLDS = 12          # on one sheet: the drawn style has a handful on each panel, placed
PANELS = ((0, 90), (90, 180), (180, 270), (270, 360))      # a skirt: two before, two behind, each its own leg's
THICK = .0018            # of the height: 3 mm on a figure of 1.7 m
OFF = .002               # metres: how far a strap may stand off its layer, or lie under it, on a figure up to 1.7 m (more in proportion above)
CLEAR = .0015            # of the height: the least room at rest between a sheet and what it hangs over
EQUAL = 1.15             # folds whose widths and depths all lie within this factor of each other read as a pattern


def _height(body): return g._height(body)


def level(body, joint, up=0.0):
    """The height of a joint ('neck', 'chest', 'waist', 'hips', 'knee', 'ankle', 'shoulder', 'elbow') as a share of the figure's height,
    `up` more of it higher."""
    J = body.joints; p = J[joint] if joint in J else J[joint + '.L']
    return p.z / _height(body) + up


def _around(given, what):
    """A number, a function of the angle, or [(angle, value)] round the body -> a function of the angle in degrees."""
    if callable(given): return lambda a: given(a % 360)
    if isinstance(given, (int, float)): return lambda a: given
    P = sorted((a % 360, v) for a, v in given)
    if not P: raise ValueError(f'{what}: give a number, a function of the angle, or [(angle, height), ...]')
    P = [(P[-1][0] - 360, P[-1][1])] + P + [(P[0][0] + 360, P[0][1])]

    def f(a):
        a %= 360
        for (a0, v0), (a1, v1) in zip(P, P[1:]):
            if a0 <= a <= a1: return v0 + (v1 - v0) * ((a - a0) / (a1 - a0) if a1 > a0 else 0)
    return f


def _dir(a): return Vector((math.sin(math.radians(a)), -math.cos(math.radians(a)), 0))


def _smooth(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def _bump(x): return .5 + .5 * math.cos(math.pi * x) if abs(x) < 1 else 0.0


def _turn(a, to): return a + 360 * round((to - a) / 360)


def _is_arm(bone): return bone.split('.')[0].rstrip('0123456789 ') in g.ARM


class _Layers:
    """The skin and what is already worn, at rest, as one thing in the rig's space: the outermost of them, and the weights under a place."""
    def __init__(self, meshes, rig, arms=True):
        most = 1.1 if arms is True else .5 if arms is False else arms      # the share of arm weights from which a face is left out
        co, faces, self.w = [], [], []; was = rig.data.pose_position; rig.data.pose_position = 'REST'; bpy.context.view_layer.update()
        try:
            dg = bpy.context.evaluated_depsgraph_get()
            for o in meshes:
                off = [(m, m.show_viewport) for m in o.modifiers if m.name == 'ink' or m.type == 'SUBSURF']
                for m, _ in off: m.show_viewport = False
                dg.update(); ev = o.evaluated_get(dg); me = ev.to_mesh(); M = g._space(rig, o); n = len(co)
                names = {x.index: x.name for x in o.vertex_groups if x.name in rig.data.bones}
                own = [{names[x.group]: x.weight for x in v.groups if x.group in names} for v in o.data.vertices]
                if len(me.vertices) != len(own):                 # a modifier made more points: the nearest stored one has the weights
                    near = KDTree(len(own)); [near.insert(v.co, i) for i, v in enumerate(o.data.vertices)]; near.balance()
                    own = [own[near.find(v.co)[1]] for v in me.vertices]
                co += [M @ v.co for v in me.vertices]; self.w += own
                for p in me.polygons:
                    f = tuple(i + n for i in p.vertices)
                    if most <= 1 and sum(sum(x for b, x in self.w[i].items() if _is_arm(b)) for i in f) > most * len(f): continue
                    faces.append(f)
                ev.to_mesh_clear()
                for m, s in off: m.show_viewport = s
        finally:
            rig.data.pose_position = was; bpy.context.view_layer.update()
        self.co = co; self.faces = faces; self.tree = BVHTree.FromPolygons(co, faces)

    def weights(self, p):
        """The weights of the layer at the place nearest p."""
        at, _, k, _ = self.tree.find_nearest(p); f = self.faces[k]; out = {}
        for x, i in zip(poly_3d_calc([self.co[i] for i in f], at), f):
            for b, w in self.w[i].items(): out[b] = out.get(b, 0) + x * w
        return out


def _middle(body, z):
    """The trunk's middle at the height z (metres): what an angle goes round."""
    J = body.joints; line = sorted((J[k] for k in ('hips', 'waist', 'chest', 'neck')), key=lambda p: p.z)
    if z <= line[0].z: return Vector((0, line[0].y, z))
    for a, c in zip(line, line[1:]):
        if z <= c.z: return Vector((0, a.y + (c.y - a.y) * (z - a.z) / (c.z - a.z), z))
    return Vector((0, line[-1].y, z))


def angle_of(body, p):
    """The angle, in degrees round the body, at which a point lies."""
    c = _middle(body, p.z); return math.degrees(math.atan2(p.x - c.x, -(p.y - c.y)))


def _hull(points):
    """The taut line round points of one level: cloth does not follow a hollow."""
    P = sorted(set((round(p[0], 6), round(p[1], 6)) for p in points))
    if len(P) < 3: return P
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def half(Q):
        out = []
        for p in Q:
            while len(out) > 1 and cross(out[-2], out[-1], p) <= 0: out.pop()
            out.append(p)
        return out[:-1]
    return half(P) + half(P[::-1])


def _out_to(poly, d):
    """How far from (0, 0) along d the closed line poly lies."""
    best = 0.0
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        ex, ey = bx - ax, by - ay; den = d[0] * ey - d[1] * ex
        if abs(den) < 1e-12: continue
        t = (ax * ey - ay * ex) / den; u = (ax * d[1] - ay * d[0]) / den
        if t > 0 and -1e-6 <= u <= 1 + 1e-6: best = max(best, t)
    return best


def _outline(body, layers, z, H, angles):
    """The radius of what lies at the height z, for each angle: the outermost layer, drawn taut."""
    c = _middle(body, z); hit = []
    for dz in (-.008 * H, 0.0, .008 * H):
        for a in angles:
            d = _dir(a); q = layers.tree.ray_cast(c + Vector((0, 0, dz)) + d * H, -d, 2 * H)[0]
            if q is not None and (q - c).xy.dot(d.xy) > 0: hit.append((q.x - c.x, q.y - c.y))
    hull = _hull(hit)
    return [_out_to(hull, _dir(a).xy) for a in angles] if len(hull) > 2 else [0.0] * len(angles)


def cut(body, z, over=(), gap=.012):
    """The level cut that sheet() would measure at the height z (a share): [(x, y)] in shares of the height round the trunk's middle, from
    the front over the figure's left to the back. Move its points and give it back in cuts=."""
    H = _height(body); L = _Layers([body.mesh, *over], g._rig(body.mesh), arms=False); angles = [i * 5 for i in range(72)]
    R = _outline(body, L, z * H, H, angles)
    return [(round((R[i] / H + gap) * math.sin(math.radians(angles[i])), 4), round(-(R[i] / H + gap) * math.cos(math.radians(angles[i])), 4)) for i in range(0, 37, 3)]


def _given_cut(points, angles):
    """A cut given as [(x, y)]: a half from the front to the back (all x at least 0) is mirrored. -> radius at each angle, shares."""
    P = [(float(x), float(y)) for x, y in points]
    if all(x >= -1e-9 for x, _ in P): P = P + [(-x, y) for x, y in reversed(P) if x > 1e-9]
    P.sort(key=lambda p: math.atan2(p[0], -p[1]))
    return [_out_to(P, _dir(a).xy) for a in angles]


def _shape(body, over, cuts, z_top, z_low, H, gap, gap_top, flare, angles, arms=False):
    """(heights from the top down, radius[level][angle]) of the sheet before its folds, and the radius of what is under it."""
    L = _Layers([body.mesh, *over], g._rig(body.mesh), arms=arms)
    n = max(8, int(math.ceil((z_top - z_low) / (.016 * H)))); Z = [z_top + (z_low - z_top) * i / n for i in range(n + 1)]
    under = [_outline(body, L, z, H, angles) for z in Z]; k = len(angles)
    if cuts:
        given = sorted(((z * H, _given_cut(p, angles)) for z, p in cuts), reverse=True)

        def at(z, j):
            if z >= given[0][0]: return given[0][1][j] * H
            for (z0, a), (z1, b) in zip(given, given[1:]):
                if z >= z1: return (a[j] + (b[j] - a[j]) * (z0 - z) / (z0 - z1)) * H
            return given[-1][1][j] * H
        return Z, [[at(z, j) for j in range(k)] for z in Z], under
    open_ = _around(flare, 'flare'); open_ = [open_(a) for a in angles]
    want = [(gap_top + (gap - gap_top) * min(1.0, i / n * 2.5)) * H for i in range(n + 1)]
    least = [[under[i][j] + want[i] for j in range(k)] for i in range(n + 1)]
    R = [least[0]]
    for i in range(1, n + 1):                                  # it hangs from what holds it: never back in, and it opens as it falls
        R.append([max(least[i][j], R[-1][j] + open_[j] * min(1.0, 2 * i / n) * (Z[i - 1] - Z[i])) for j in range(k)])
    for _ in range(6):                                          # round over the hip, not a corner there
        R = [R[0]] + [[max(least[i][j], .25 * R[i - 1][j] + .5 * R[i][j] + .25 * R[min(n, i + 1)][j]) for j in range(k)] for i in range(1, n)] + [R[n]]
        R = [[max(least[i][j], .25 * row[j - 1] + .5 * row[j] + .25 * row[(j + 1) % k]) for j in range(k)] for i, row in enumerate(R)]
    return Z, R, under


def _folds(folds, most):
    out = []
    for f in folds:
        if not isinstance(f, (tuple, list)) or len(f) != 4: raise ValueError(f'sheet: the fold {f} is (point of hold, where, wide, out): four things')
        hold, where, wide, depth = f
        hold = hold if isinstance(hold, (tuple, list)) else (hold, 0.0)
        if not 0 <= hold[1] < 1 or wide <= 0: raise ValueError(f'sheet: the fold {f} is (point of hold, where, wide, out): the hold is (angle, how far down the sheet, 0 to under 1), wide is over 0')
        out.append((float(hold[0]), float(hold[1]), float(where), float(wide), float(depth)))
    if len(out) > most: raise ValueError(f'sheet: {len(out)} folds: the drawn style has a handful, placed; at most {most} (most_folds=)')
    return out


def sheet(body, top, hem, over=(), panels=((0, 360),), cuts=None, folds=(), flare=.18, gap=.012, gap_top=.004, thick=THICK, material=None,
          inside=None, name='sheet', most_folds=MOST_FOLDS, grid=.012, bind=True, overlap=.022, part_from=.34, split=.008, swing=None, collar=None, bones=None, swings='yes'):
    """Cloth that hangs free, as one or more panels round the body: see the top of this file. top and hem: a share of the height, a function
    of the angle, or [(angle, share)]. panels: [(from, to)] in degrees, in the order round the body; (0, 360) is a closed ring. Panels
    that meet lie `overlap` over each other down to `part_from` of their length, then draw apart to `split` at the hem. Each row has its
    points at equal lengths along the cloth (between the lines of the folds). The shape is measured from the body and `over` (what it hangs
    over), stands `gap_top` off it at the top edge and `gap` lower down, and opens by `flare` (out for each length down; a number, or [(angle, value)]: little behind lets a back fall straight past the seat);
    cuts=[(height, [(x, y)])] gives level cuts instead (see cut()). folds: [((angle, down), where, wide, out)]: held at that point, ending
    at the hem at angle `where`, `wide` across there; out over 0 stands off the sheet with its hollow beside it, under 0 is a hollow. Each
    grows from nothing at its hold, shapes the hem, and has a line in its hollow (see lines()). thick: 3 mm on a figure of 1.7 m.
    material: the outer face; inside: the inner face's own (left out: a material named '<name> inside').
    swing (left out: True with a collar=, else False): True gives each panel a bone of its own from the hip, named '<name>.<number>', which swing() turns with the leg of that side;
    another sheet: move as that sheet does (coat tails over a skirt), on bones of its own that turn the same way. False: weights from the
    skin under it. bones: the names of the panels' bones; swings: 'yes', 'no' or 'last', marked on them for a spring to read.
    collar=(height, (from, to)): the cloth starts higher, on a collar ring between those angles at that height, lies on the back and over
    both shoulders down to `top`, and hangs free from there (a cloak).
    -> the object, closed, with an Armature (bind=False: none)."""
    mesh = g._skin_of(body, 'sheet'); rig = g._rig(mesh); H = _height(body); over = g._list(over) if over else []
    if swing is None: swing = collar is not None                                   # without bones a cloak takes the thighs' weights and folds between the legs
    if not isinstance(swing, (bool, bpy.types.Object)): raise ValueError(f'{name}: swing={swing!r}: give True, False, or the sheet it hangs over')
    if not isinstance(swing, bool) and 'swing' not in swing: raise ValueError(f'{name}: swing={swing.name} has no bones of its own: build it with swing=True')
    if swings not in ('yes', 'no', 'last'): raise ValueError(f"{name}: swings={swings!r}: give 'yes', 'no' or 'last'")
    ftop, fhem = _around(top, 'top'), _around(hem, 'hem'); F = _folds(folds, most_folds)
    tops = [ftop(a) for a in range(0, 360, 5)]; hems = [fhem(a) for a in range(0, 360, 5)]
    if any(h >= t - .01 for t, h in zip(tops, hems)): raise ValueError(f'{name}: the hem has to lie under the top edge all round (heights are shares of the figure, from the floor)')
    if min(hems) < 0 or max(tops) > 1: raise ValueError(f'{name}: heights are shares of the figure, from the floor (0) to the top of the head (1): top {max(tops):.2f}, hem {min(hems):.2f}')
    angles = [i * 3.0 for i in range(120)]
    Z, R, under = _shape(body, over, cuts, max(tops) * H, min(hems) * H - .03 * H, H, gap, gap_top, flare, angles, .85 if collar else False)      # a cloak falls from the caps of the shoulders
    n = len(Z) - 1

    def look(table, a, z):
        i = min(n - 1, max(0, int((Z[0] - z) / (Z[0] - Z[n]) * n))); t = min(1.0, max(0.0, (Z[i] - z) / (Z[i] - Z[i + 1])))
        k = int(a % 360 // 3) % 120; u = (a % 360) / 3 - int(a % 360 // 3); k2 = (k + 1) % 120
        return (table[i][k] * (1 - u) + table[i][k2] * u) * (1 - t) + (table[i + 1][k] * (1 - u) + table[i + 1][k2] * u) * t

    def relief(a, v, r):
        """How far the folds push the sheet out at (a, v), metres."""
        push = 0.0
        for ha, hv, wa, wide, out in F:
            if v <= hv: continue
            t = (v - hv) / (1 - hv); mid = ha + (_turn(wa, ha) - ha) * t; half = .5 * wide * H * (.35 + .65 * t)
            x = math.radians(_turn(a, mid) - mid) * r / half
            push += out * H * t ** .8 * (_bump(x) if out < 0 else _bump(x) - .6 * _bump(x - 1.25))
        return push

    def at(a, v, lift=0.0):
        """The point of the sheet at angle a, the share v of the way from the top edge to the hem."""
        z = (ftop(a) + (fhem(a) - ftop(a)) * v) * H; r = look(R, a, z); push = relief(a, v, r)
        floor = look(under, a, z) + .3 * gap * H if not cuts else 0.0          # a hollow goes no further in than what is under it
        z -= .8 * push * v ** 3                                                 # the hem dips under a ridge and rises over a hollow
        return _middle(body, z) + _dir(a) * (max(r + push, min(r, floor)) + lift)

    P, faces, lines, where_of = [], [], [], []
    spans = [(float(a0), float(a1)) for a0, a1 in panels]
    for number, (a0, a1) in enumerate(spans):
        if a1 <= a0: raise ValueError(f'{name}: the panel ({a0}, {a1}) goes from a smaller angle to a larger one')
        closed = a1 - a0 >= 359.99
        before = not closed and any(abs(_turn(b1, a0) - a0) < .5 for _, b1 in spans); after = not closed and any(abs(_turn(b0, a1) - a1) < .5 for b0, _ in spans)

        def edges(v):
            z = (ftop(a0) + (fhem(a0) - ftop(a0)) * v) * H; w = overlap * H - (overlap + split) * H * _smooth((v - part_from) / (1 - part_from))
            deg = math.degrees(.5 * w / max(look(R, a0, z), .02 * H))
            return a0 - (deg if before else 0), a1 + (deg if after else 0)

        def row(v):
            e0, e1 = edges(v); dense = [e0 + (e1 - e0) * i / 240 for i in range(241)]
            Q = [at(a, v) for a in dense]; s = [0.0]
            for p, q in zip(Q, Q[1:]): s.append(s[-1] + (q - p).length)
            return dense, s
        long = row(1.0)[1][-1]; drop = max((ftop(a) - fhem(a)) * H for a in (a0, (a0 + a1) / 2, a1))
        m = max(24 if closed else 4, round(long / (grid * H))); rows = max(3, round(drop / (grid * H)))

        def hollow(fold, v):
            """The angle of a fold's line at the row v."""
            ha, hv, wa, wide, out = fold; t = max(0.0, (v - hv) / (1 - hv)); mid = ha + (_turn(wa, ha) - ha) * t
            z = (ftop(mid) + (fhem(mid) - ftop(mid)) * v) * H
            side = 0.0 if out < 0 else 1.25 * .5 * wide * H * (.35 + .65 * t)
            return mid + math.degrees(side / max(look(R, mid, z), .02 * H))
        mine = []                                              # (column, fold): a column of points runs down each hollow
        dense, s = row(1.0); e0, e1 = dense[0], dense[-1]
        for fold in sorted(F, key=lambda f: _turn(hollow(f, 1.0), (a0 + a1) / 2)):
            a = _turn(hollow(fold, 1.0), (a0 + a1) / 2)
            if not e0 + 2 < a < e1 - 2: continue
            i = min(239, max(0, int((a - e0) / (e1 - e0) * 240))); j = round(m * s[i] / s[-1])
            j = max(j, (mine[-1][0] if mine else 0) + 2)
            if j <= m - 2: mine.append((j, fold))
        base = len(P); w = m if closed else m + 1
        high = 0
        if collar:
            (zc, (c0, c1)) = collar; dense, s = row(0.0)
            if len(spans) > 1:                               # one ring, and each panel has its part of it
                low_, high_ = min(x for x, _ in spans), max(y for _, y in spans)
                c0, c1 = (c0 + (c1 - c0) * (x - low_) / (high_ - low_) for x in (a0, a1))
            joins = []
            k = 0
            for j in range(w):
                want = s[-1] * j / m
                while k < 239 and s[k + 1] < want: k += 1
                joins.append(dense[k] + (dense[k + 1] - dense[k]) * ((want - s[k]) / max(s[k + 1] - s[k], 1e-9)))
            worn = _Layers([body.mesh, *over], rig); centre = _middle(body, max(tops) * H - .06 * H)

            zc_ = _around(zc, f'{name}: collar'); ring_ = [c0 + (c1 - c0) * j / m for j in range(w)]

            def on_neck(a):
                z = zc_(a % 360) * H; c = _middle(body, z); q = worn.tree.ray_cast(c + _dir(a) * H, -_dir(a), 2 * H)[0]
                return (q if q is not None else c + _dir(a) * .04 * H) - centre
            neck = [on_neck(a) for a in ring_]
            ring = [at(a, 0.0) for a in joins]
            high = max(6, round(.16 * H / (grid * H)))
            def room(i): return (.012 + max(0.0, gap_top - .012) * _smooth(i / high)) * H      # up to what the hanging part has, or a ledge runs across the back
            for i in range(high):
                t = i / high
                for j in range(w):
                    ja = joins[j]; ca = c0 + (c1 - c0) * j / m
                    a = ja + (_turn(ca, ja) - ja) * (1 - t ** 1.7)
                    high_, low_ = (math.asin(max(-1.0, min(1.0, x.normalized().z))) for x in (neck[j], ring[j] - centre))
                    el = high_ + (low_ - high_) * t ** 1.3
                    d = _dir(a) * math.cos(el) + Vector((0, 0, math.sin(el)))
                    far = neck[j].length * (1 - t) + (ring[j] - centre).length * t + (.03 + .06 * t) * H      # from close by: the head is above all this
                    q = worn.tree.ray_cast(centre + d * far, -d, far)[0]
                    p = q + d * room(i) if q is not None else centre + d * (far - (.03 + .06 * t) * H)
                    p = p.lerp(ring[j], _smooth((t - .75) / .25))
                    P.append(p); where_of.append((number, a, -1.0 + t))
        for i in range(rows + 1):
            v = i / rows; dense, s = row(v); e0, e1 = dense[0], dense[-1]

            def along(a):
                x = min(240.0, max(0.0, (a - e0) / (e1 - e0) * 240)); k = min(239, int(x)); return s[k] + (s[k + 1] - s[k]) * (x - k)
            knots = [(0, 0.0)]
            for j, fold in mine:
                a = _turn(hollow(fold, v), (a0 + a1) / 2); least = knots[-1][1] + .25 * s[-1] / m * (j - knots[-1][0]); most = s[-1] - .25 * s[-1] / m * (m - j)
                knots.append((j, min(most, max(least, along(a)))))
            knots.append((m, s[-1])); k = 0; seg = 0
            for j in range(w):
                while j > knots[seg + 1][0]: seg += 1
                (j0, s0), (j1, s1) = knots[seg], knots[seg + 1]; want = s0 + (s1 - s0) * (j - j0) / (j1 - j0)
                while k < 239 and s[k + 1] < want: k += 1
                t = (want - s[k]) / (s[k + 1] - s[k]) if s[k + 1] > s[k] else 0.0
                a = dense[k] + (dense[k + 1] - dense[k]) * t
                P.append(at(a, v, 1.3 * thick * H * j / m if after else 0.0)); where_of.append((number, a, v))
        if high:                                               # smooth the part on the shoulders, then out again wherever that sank it
            def lie(i, j): return P[base + i * w + j]
            deep = high
            for _ in range(3):
                new = [[(lie(i, j) * 2 + lie(i - 1, j) + lie(i + 1, j) + lie(i, j - 1) + lie(i, j + 1)) / 6 if 0 < i and 0 < j < w - 1 else lie(i, j) for j in range(w)] for i in range(deep)]
                for i in range(deep):
                    for j in range(w):
                        x = new[i][j]; d = x - centre; r = d.length; d.normalize(); far = r + (.02 + .06 * min(1.0, i / high)) * H
                        q = worn.tree.ray_cast(centre + d * far, -d, far)[0]
                        if q is not None and r < (q - centre).length + room(i) - .001 * H: x = q + d * (room(i) - .001 * H)
                        P[base + i * w + j] = x
            for i in range(min(high + rows, high + 8)):            # and never against it: where the surface slants, out along the ray is not far from it
                for j in range(w):
                    x = lie(i, j); d = (x - _middle(body, x.z)).normalized()
                    for _ in range(3):
                        near = worn.tree.find_nearest(x)[3]
                        if near >= .007 * H: break
                        x = x + d * (.008 * H - near)
                    P[base + i * w + j] = x
        idx = lambda i, j: base + (i + high) * w + j % w
        faces += [(idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)) for i in range(-high, rows) for j in range(m)]
        for j, (ha, hv, wa, wide, out) in mine:
            start = int(math.ceil((hv + .25 * (1 - hv)) * rows))
            if rows - start > 2: lines.append([idx(i, j) for i in range(start, rows + 1)])
    o = _shell(body, P, faces, lines, thick * H, material, inside, name, rig)
    o['folds'] = [list(f) for f in F]
    if collar: o['collar'] = True
    if bind:
        skin = _weights(body, P, faces, rig)
        if swing is True: W = _swung(body, o, rig, spans, ftop, fhem, where_of, _names(spans, name, bones), swings, skin, _around(flare, 'flare'))
        elif swing:
            W = _borrow(body, P, skin, swing, rig)
            W = _own(body, o, rig, spans, fhem, where_of, _names(spans, name, bones), swings, W, [x['bone'] for x in swing['swing'] if math.cos(math.radians(x['mid'])) < 0], _around(flare, 'flare'))
        else: W = skin
        if collar:
            if swing: W = _hang(body, o, P, where_of, skin)
            W = _yoke(body, P, where_of, over, rig, W)
        g._weigh(o, rig, W + W)
    return o


def _shell(body, P, faces, lines, t, material, inside, name, rig):
    """Two faces a thickness apart and the edge closed between them."""
    N = g._normals(P, faces); count = len(P); inner = [p - n * t for p, n in zip(P, N)]
    # the same corner first: a bent quad then splits the same way on both faces, and neither comes through the other
    F = list(faces) + [tuple(i + count for i in (f[0], *f[:0:-1])) for f in faces]; kind = [0] * len(faces) + [1] * len(faces)
    for a, b in g._rim(faces): F.append((b, a, a + count, b + count)); kind.append(0)
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in P + inner], [], F); me.update()
    o = bpy.data.objects.new(name, me); mesh = g._mesh(body)
    (mesh.users_collection[0] if mesh.users_collection else bpy.context.scene.collection).objects.link(o); o.matrix_world = rig.matrix_world.copy()
    for m, called in ((material, name), (inside, name + ' inside')):
        m = m or bpy.data.materials.get(called) or bpy.data.materials.new(called); me.materials.append(m)
    me.polygons.foreach_set('material_index', kind); me.polygons.foreach_set('use_smooth', [True] * len(F))
    sharp = {frozenset(x) for a, b in g._rim(faces) for x in ((a, b), (a + count, b + count))}
    line = {frozenset((a, b)) for path in lines for a, b in zip(path, path[1:])}
    for e in me.edges:
        if frozenset(e.vertices) in sharp: e.use_edge_sharp = True
    me.attributes.new('fold_line', 'BOOLEAN', 'EDGE').data.foreach_set('value', [frozenset(e.vertices) in line for e in me.edges])
    rim = {i for a, b in g._rim(faces) for i in (a, b)}
    me.attributes.new('garment_edge', 'FLOAT', 'POINT').data.foreach_set('value', [1.0 if i % count in rim else 0.0 for i in range(2 * count)])
    o['sheet'] = True; o['offset'] = .007 * _height(body); o['thickness'] = t
    return o


def _weights(body, P, faces, rig, soften=8):
    """The weights of the skin under each point, without the arms and the knees, shared with the neighbours along the cloth."""
    L = _Layers([body.mesh], rig, arms=False); W = []
    for p in P:
        w = {}
        for b, x in L.weights(p).items():
            if _is_arm(b): continue
            if b.split('.')[0] in ('shin', 'foot', 'toe'): b = 'thigh.' + b.split('.')[-1]      # cloth that hangs does not bend at the knee
            w[b] = w.get(b, 0) + x
        W.append(w or {'chest': 1.0})
    nb = [set() for _ in P]
    for f in faces:
        for a, c in zip(f, f[1:] + f[:1]): nb[a].add(c); nb[c].add(a)
    for _ in range(soften):
        W = [{k: .5 * W[i].get(k, 0) + .5 * sum(W[j].get(k, 0) for j in nb[i]) / max(len(nb[i]), 1) for k in set(W[i]).union(*(W[j] for j in nb[i]))} for i in range(len(P))]
    return W


# ------------------------------------------------------------------ panels that swing
def _names(spans, name, given):
    """A name for each panel's bone: the piece, and which of it. A skirt of four is front and back, left and right; else they are counted."""
    if given:
        if len(given) != len(spans): raise ValueError(f'{name}: bones= gives {len(given)} names for {len(spans)} panels')
        return list(given)
    if len(spans) == 1: return [name]
    mids = [(a0 + a1) / 2 for a0, a1 in spans]
    out = [f'{name} {"back" if math.cos(math.radians(m)) < 0 else "front"} {"L" if math.sin(math.radians(m)) >= 0 else "R"}' for m in mids]
    return out if len(set(out)) == len(out) else [f'{name} {k + 1}' for k in range(len(spans))]


def _bones(body, o, rig, spans, fhem, names, swings, flare):
    """A bone for each panel, from the hip of its side toward the hem. The bones and the rule that turns them are data on the rig
    (bone['swing'], bone['swings']) and on the sheet (o['swing']): a spring of its own (issue 65) can take them over under the same names."""
    H = _height(body); J = body.joints; made = []
    used = {x['bone'] for ob in bpy.data.objects if ob != o and 'swing' in ob.keys() for x in ob['swing']}
    taken = [n for n in names if n in rig.data.bones and (n in used or 'swing' not in rig.data.bones[n])]      # those of a sheet that is gone are made anew
    if taken: raise ValueError(f'{o.name}: the rig already has a bone named {", ".join(taken)}: give the sheet another name=, or bones=')
    gone = [x.name for x in rig.data.bones if 'swing' in x and x.name not in used]
    vl = bpy.context.view_layer; was = vl.objects.active; vl.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
    try:
        for n in [*names, *gone]:                               # and those of sheets that are no longer in the file
            if n in rig.data.edit_bones: rig.data.edit_bones.remove(rig.data.edit_bones[n])
        for (a0, a1), called in zip(spans, names):
            mid = (a0 + a1) / 2; side = 1 if math.sin(math.radians(mid)) >= 0 else -1; hip = J['hip.L' if side > 0 else 'hip.R']
            low = _middle(body, fhem(mid) * H); b = rig.data.edit_bones.new(called)
            b.head = Vector((hip.x, hip.y, hip.z)); b.tail = Vector((hip.x, hip.y, min(low.z, hip.z - .05 * H))); b.roll = 0; b.parent = rig.data.edit_bones['hips']
            made.append((b.name, side, 1 if math.cos(math.radians(mid)) < 0 else 0, mid))
    finally:
        bpy.ops.object.mode_set(mode='OBJECT'); vl.objects.active = was
    for n, side, back, mid in made:
        b = rig.data.bones[n]; b['swing'] = [side, back]; b['swings'] = swings      # side: 1 left, -1 right; back: 1 behind
        b['spare'] = min(34.0, max(18.0, 18 + (flare(mid) - .16) * 266))            # a panel that opens more already stands further off the thigh
        thigh, shin = J['hip.L'].z - J['knee.L'].z, J['knee.L'].z - fhem(mid) * H
        if back and shin > -.05 * H: b['reach'] = [thigh, max(shin, 0.0)]            # it hangs to about the knee or below: the shin moves what is behind
    o['swing'] = [{'bone': n, 'mid': mid, 'span': list(span)} for (n, side, back, mid), span in zip(made, spans)]
    return made


def _swung(body, o, rig, spans, ftop, fhem, where_of, names, swings, skin, flare):
    made = _bones(body, o, rig, spans, fhem, names, swings, flare)
    return _on_bones(where_of, spans, [(m[0], m[3]) for m in made], skin)


def _own(body, o, rig, spans, fhem, where_of, names, swings, W, theirs, flare):
    """Give a sheet that hangs over another bones of its own for what it took from the other's panels behind: one to a panel, turned by the
    same rule. What it took from a panel in front stays on that bone, or the front comes out past its edge when the knee goes up."""
    made = _bones(body, o, rig, spans, fhem, names, swings, flare); out = []
    for (number, a, v), w in zip(where_of, W):
        took = sum(x for b, x in w.items() if b in theirs); w = {b: x for b, x in w.items() if b not in theirs}
        if took: w[made[number][0]] = took
        out.append(w)
    return out


def _hang(body, o, P, where_of, skin):
    """A cloak hangs from the shoulders and does not fold at the belt. Down from the shoulder blades it goes over, row by row, from the
    trunk to the pelvis (so a bent back does not drag its hem into the seat) and to its panel's bone, all of it at the knee."""
    H = _height(body); high = (level(body, 'shoulder') - .08) * H; knee = level(body, 'knee') * H; hips = body.joints['hips'].z; out = []
    for p, (number, _, _), w in zip(P, where_of, skin):
        a = _smooth((high - p.z) / (high - hips)); s = _smooth((high - p.z) / (high - knee)); bone = o['swing'][number]['bone']
        trunk = {}
        for b, x in w.items():
            b = 'hips' if b.split('.')[0] == 'thigh' else b
            trunk[b] = trunk.get(b, 0) + x
        w = {b: x * (1 - a) for b, x in trunk.items()}
        if a > 0: w['hips'] = w.get('hips', 0) + a * (1 - s)
        if s > 0: w[bone] = w.get(bone, 0) + a * s
        out.append(w)
    return out


def _yoke(body, P, where_of, over, rig, W):
    """The part of a cloak that lies on the shoulders moves as what is under it does, arms and all, so that it follows a raised arm."""
    L = _Layers([body.mesh, *over], rig); out = []
    for p, (_, _, v), w in zip(P, where_of, W):
        s = _smooth(-v / .12) if v < 0 else 0.0
        if s > 0:
            mine = L.weights(p); w = {b: w.get(b, 0) * (1 - s) + mine.get(b, 0) * s for b in set(w) | set(mine)}
        out.append(w)
    return out


RISE = 1.6           # the skin's weights give way to a front panel's bone over this many of its lengths (sooner, and a raised thigh comes through under the waist)


def _on_bones(where_of, spans, made, skin):
    """The top edge moves as the skin under it does, and from a little below it the panel goes over to its bone, rigid: it keeps its shape
    and its length. Each point goes to the bone of the panel that holds its angle."""
    W = []
    for (number, a, v), under in zip(where_of, skin):
        mid = sum(spans[number]) / 2
        bone = min(made, key=lambda m: abs(_turn(m[1], mid) - mid))[0]
        s = _smooth((v - .04) / .34) if math.cos(math.radians(mid)) < 0 else _smooth(v / RISE); w = {k: x * (1 - s) for k, x in under.items()} if s < 1 else {}
        if s > 0: w[bone] = w.get(bone, 0) + s
        W.append(w)
    return W


def _borrow(body, P, under, other, rig):
    """The weights of another sheet, for one that hangs over it (coat tails or a cape over a skirt): under that sheet's top edge each point
    moves as the cloth nearest it does, and so stays behind it; above, as the skin does."""
    H = _height(body); L = _Layers([other], rig); top = max(p.z for p in L.co); W = []
    for p, skin in zip(P, under):
        s = _smooth((top - p.z) / (.06 * H)); w = {k: x * (1 - s) for k, x in skin.items()} if s < 1 else {}
        if s > 0:
            d = p - _middle(body, p.z); d.z = 0; d.normalize()      # the panel that lies on top there, not merely the nearest: panels overlap
            top_ = L.tree.ray_cast(p + d * .2 * H, -d, .3 * H)[0]
            for k, x in L.weights(top_ if top_ is not None and (top_ - p).length < .06 * H else p).items(): w[k] = w.get(k, 0) + s * x
        for k in [k for k in w if k.split('.')[0] == 'thigh']:      # what hangs over a skirt does not go forward with a thigh: that takes it in under the skirt
            w['hips'] = w.get('hips', 0) + w.pop(k)
        W.append(w)
    return W


def _angle_for(bone, legs, reach=None):
    """legs: {'thigh.L': degrees, 'thigh.R': ..., 'shin.L': ..., 'shin.R': ...}, a thigh under 0 forward, a shin over 0 bent back. reach:
    (thigh length, how far below the knee) of the longest panel behind. The panels behind go together, by the leg that is further back,
    or they would pass through each other where they overlap; one that hangs below the knee also clears the shin; each panel before goes
    by its own leg."""
    back = bone['swing'][1]
    t = max(legs['thigh.L'], legs['thigh.R']) if back else legs[_thigh(bone)]
    turn = _follows(t, back, bone.get('spare', 18.0))
    if back and 'reach' in bone and reach:
        thigh, shin = reach
        for side in 'LR':                                   # the way from the hip to the shin at the height of the hem
            a = math.radians(legs['thigh.' + side]); c = a + math.radians(legs['shin.' + side])
            turn = max(turn, math.degrees(math.atan2(thigh * math.sin(a) + shin * math.sin(c), thigh * math.cos(a) + shin * math.cos(c))))
    return turn


def _reach(rig):
    got = [tuple(b['reach']) for b in rig.data.bones if 'reach' in b]
    return max(got, key=lambda r: r[1]) if got else None


def _follows(thigh, back, spare):
    """Degrees a panel turns for its thigh's (under 0 forward): half way with the leg that moves into it, nearly all the way when the leg
    comes up far (all but `spare`), little with a leg that moves away from it."""
    if back: return thigh * (.55 if thigh > 0 else .08)
    if thigh > 0: return thigh * .1
    return -max(-thigh * .55, -thigh - spare)


def _thigh(bone): return 'thigh.L' if bone['swing'][0] > 0 else 'thigh.R'


LEGS = ('thigh.L', 'thigh.R', 'shin.L', 'shin.R')


def swung(rig, pose):
    """The pose {bone: degrees} with the panels' bones turned for its thighs."""
    out = dict(pose)
    for b in rig.data.bones:
        if 'swing' in b and b.name not in pose:
            out[b.name] = (_angle_for(b, {n: pose.get(n, (0, 0, 0))[0] for n in LEGS}, _reach(rig)), 0, 0)
    return out


def bake_swing(rig, frames):
    """Key the panels' bones on the frames of the rig's clip, from where the thighs are on each. Do this after the clip is made, before export."""
    bones = [b for b in rig.data.bones if 'swing' in b]; turns = {b.name: {} for b in bones}; now = bpy.context.scene.frame_current
    for f in frames:
        bpy.context.scene.frame_set(f)
        legs = {}
        for side in ('.L', '.R'):
            t = rig.pose.bones['thigh' + side]; parent = t.parent.matrix.to_3x3() @ t.parent.bone.matrix_local.to_3x3().inverted()
            for n in ('thigh', 'shin'):
                q = rig.pose.bones[n + side]
                now_d = parent.inverted() @ (q.matrix.to_3x3() @ Vector((0, 1, 0))); rest = q.bone.matrix_local.to_3x3() @ Vector((0, 1, 0))
                legs[n + side] = math.degrees(math.atan2(now_d.y, -now_d.z) - math.atan2(rest.y, -rest.z))
            legs['shin' + side] -= legs['thigh' + side]
        for b in bones: turns[b.name][f] = (_angle_for(b, legs, _reach(rig)), 0, 0)
    for n, keys in turns.items():
        pb = rig.pose.bones[n]; rest = pb.bone.matrix_local.to_3x3(); pb.rotation_mode = 'QUATERNION'
        for f, e in keys.items():
            pb.rotation_quaternion = (rest.inverted() @ Euler([math.radians(a) for a in e], 'XYZ').to_matrix() @ rest).to_quaternion(); pb.keyframe_insert('rotation_quaternion', frame=f)
    bpy.context.scene.frame_set(now)


# ------------------------------------------------------------------ the lines in the folds
def lines(cloth, creases, width, color='#3a2a35'):
    """The inner lines of the folds: the toon ink along the marked edges, thinning out upward, as a mesh that moves with the cloth.
    creases: toon.creases of blender-cel-shading, handed in so that this skill needs no other one. -> object, or None."""
    me = cloth.data; marked = me.attributes.get('fold_line')
    ids = [e.index for e in me.edges if marked and marked.data[e.index].value]
    if not ids: return None
    normals = [v.normal.copy() for v in me.vertices]; P = [v.co.copy() for v in me.vertices]; V, F, kind, at = [], [], [], {}

    def point(i):                                             # shared, so that the edges join into one stroke
        if i not in at: at[i] = len(V); V.append(P[i] + normals[i] * width * .45)
        return at[i]
    above = {}
    for k in ids:
        a, b = me.edges[k].vertices
        if P[a].z < P[b].z: a, b = b, a
        above[b] = a
    for b, a in above.items():
        along = P[b] - P[a]; u, v = point(a), point(b)
        for s, paint in ((1, 0), (-1, 1)):
            side = normals[a].cross(along).normalized() * width * s
            V.extend((P[a] + normals[a] * width * .45 + side, P[b] + normals[b] * width * .45 + side)); n = len(V) - 2
            F.append((u, v, n + 1, n) if s > 0 else (v, u, n, n + 1)); kind.append(paint)
    tmp = bpy.data.meshes.new('fold strip'); tmp.from_pydata([tuple(p) for p in V], [], F); tmp.update()
    helper = bpy.data.objects.new(cloth.name + ' fold', tmp); bpy.context.scene.collection.objects.link(helper)
    for _ in range(2): tmp.materials.append(bpy.data.materials.new('fold strip'))
    tmp.polygons.foreach_set('material_index', kind)
    curve = creases(helper, width, angle=181, color=color, lift=0)
    for sp in curve.data.splines:                              # thin where the fold begins, full at the hem
        z = [p.co.z for p in sp.points]; lo, hi = min(z), max(z)
        for p in sp.points: p.radius = .12 + .88 * min(1.0, (hi - p.co.z) / max((hi - lo) * .75, 1e-9))
    flat = bpy.data.meshes.new_from_object(curve.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    mats = list(tmp.materials); cu = curve.data; bpy.data.objects.remove(curve); bpy.data.curves.remove(cu)
    bpy.data.objects.remove(helper); bpy.data.meshes.remove(tmp)
    for m in mats: bpy.data.materials.remove(m)
    flat.materials.clear(); flat.materials.append(bpy.data.materials['line ' + color])
    o = bpy.data.objects.new(cloth.name + ' folds', flat); bpy.context.scene.collection.objects.link(o); o.matrix_world = cloth.matrix_world.copy()
    rig = next((m.object for m in cloth.modifiers if m.type == 'ARMATURE'), None)
    if rig:
        near = KDTree(len(P)); [near.insert(p, i) for i, p in enumerate(P)]; near.balance()
        names = {x.index: x.name for x in cloth.vertex_groups}
        g._weigh(o, rig, [{names[x.group]: x.weight for x in me.vertices[near.find(v.co)[1]].groups} for v in flat.vertices])
    return o


# ------------------------------------------------------------------ straps and parts on what they cross
class _Worn:
    """A body read back from the skin and its rig, for strap() when only the layers are given."""
    def __init__(self, mesh):
        rig = g._rig(mesh); self.mesh = mesh; self.bones = {b.name: (b.head_local.copy(), b.tail_local.copy(), None) for b in rig.data.bones if 'swing' not in b}
        at = lambda n: self.bones[n][0]
        self.joints = {'hips': at('hips'), 'waist': at('spine'), 'chest': at('chest'), 'neck': at('neck')}


def sash(body, shoulder='L', low=None):
    """The plane of a strap over one shoulder and round to the other side: (a point, the plane's normal), in shares of the height. low: the
    height where it passes the other side (left out: a little over the waist)."""
    if shoulder not in ('L', 'R'): raise ValueError(f"sash: shoulder={shoulder!r}: give 'L' or 'R', the figure's own")
    H = _height(body); J = body.joints; s = 1 if shoulder == 'L' else -1
    top = Vector((s * abs(J['shoulder.L'].x) * .55, J['shoulder.L'].y, J['shoulder.L'].z + .02 * H))
    other = Vector((-s * abs(J['shoulder.L'].x) * .95, J['waist'].y, (level(body, 'waist', .025) if low is None else low) * H))
    n = (top - other).cross(Vector((0, 1, 0))).normalized()
    return tuple((top + other) / (2 * H)), tuple(n)


def _loop(L, plane, H, count):
    """Points of the outermost layer all round, in a plane."""
    c = Vector(plane[0]) * H; n = Vector(plane[1]).normalized()
    u = Vector((0, -1, 0)) if abs(n.y) < .9 else Vector((1, 0, 0)); u = (u - n * u.dot(n)).normalized(); v = n.cross(u)
    out = []
    for i in range(count):
        a = 2 * math.pi * i / count; d = u * math.cos(a) + v * math.sin(a)
        q = L.tree.ray_cast(c + d * .7 * H, -d, 1.4 * H)[0]
        if q is None: raise ValueError(f'strap: nothing of the layers lies in the plane at {math.degrees(a):.0f} degrees round')
        out.append(q)
    return out, c, n


def _resample(P, step, closed):
    Q = P + P[:1] if closed else P; s = [0.0]
    for a, b in zip(Q, Q[1:]): s.append(s[-1] + (b - a).length)
    n = max(8, round(s[-1] / step)); out = []; k = 0
    for i in range(n if closed else n + 1):
        want = s[-1] * i / n
        while k < len(Q) - 2 and s[k + 1] < want: k += 1
        out.append(Q[k].lerp(Q[k + 1], (want - s[k]) / max(s[k + 1] - s[k], 1e-12)))
    return out


GRAINS = ((.008, 5), (.006, 7), (.004, 7), (.0025, 11), (.0012, 19))      # (step, across) of a strap, coarse first


def strap(layers, path=None, plane=None, width=.022, thick=.004, lift=.00004, material=None, name='strap', step=None, across=None, arms=False):
    """A strap that lies on the outermost of `layers` (skin first, then what is worn over it). plane=(point, normal), in shares of the
    height: one closed band all round, as sash() gives for a shoulder belt, or ((0, 0, waist), (0, 0, 1)) for a belt. Or path: [(angle,
    height)] points it goes through. width, thick, lift (how far its under side stands off): shares of the height; the width is even. It
    takes the weights of the layer under each point, so it bends with the body. arms=True: it may lie on the arms too.
    step, across: a point every `step` of the height along it and `across` points over its width. Left out: as coarse as strapped() passes
    (some 1,500 triangles for a belt on a plain skirt, more over deep folds).
    -> the object, closed, with the under side's points first."""
    if step is None and across is None:
        for k, (fine, wide) in enumerate(GRAINS):
            o = strap(layers, path, plane, width, thick, lift, material, name, fine, wide, arms)
            if k == len(GRAINS) - 1 or strapped(o, layers, quiet=True)['clean']: return o
            me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    step = step or .0012; across = across or 19
    layers = g._list(layers)
    if not all(isinstance(o, bpy.types.Object) and o.type == 'MESH' for o in layers): raise ValueError('strap: give the layers as meshes (body.mesh, then what is worn over it), not the body')
    body = _Worn(layers[0]); rig = g._rig(layers[0])
    H = max(v[0].z for v in body.bones.values()); H = g._height(body); L = None if arms is False else _Layers(layers, rig, arms=arms)
    closed = plane is not None
    if arms is False: L = _Layers(layers, rig, arms=.85)       # the caps of the shoulders are the trunk's to a strap
    if closed:
        raw, centre, pn = _loop(L, plane, H, 240)
        mids = _resample(raw, step * H, True)
    else:
        if not path or len(path) < 2: raise ValueError('strap: give plane=, or a path of at least two points')
        K = [path[0], *path, path[-1]]; raw = []
        for p0, p1, p2, p3 in zip(K, K[1:], K[2:], K[3:]):       # a smooth line through the points
            for i in range(24):
                t = i / 24
                a, z = (.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(p0, p1, p2, p3))
                raw.append(_on(body, L, a, z * H, H))
        raw.append(_on(body, L, path[-1][0], path[-1][1] * H, H)); mids = _resample(raw, step * H, False); pn = None
    count_m = len(mids)
    normal = []
    for p in mids:
        q, n, _, _ = L.tree.find_nearest(p)
        out = p - (centre if closed else _middle(body, p.z))
        normal.append(n if n.dot(out) > 0 else -n)
    for _ in range(12):                                          # the face normals of a light skin jump: the band's must not
        normal = [(normal[(i - 1) % count_m if closed else max(i - 1, 0)] + normal[i] * 2 + normal[(i + 1) % count_m if closed else min(i + 1, count_m - 1)]).normalized() for i in range(count_m)]
    low, high = [], []
    for i, p in enumerate(mids):
        along = mids[(i + 1) % count_m if closed else min(i + 1, count_m - 1)] - mids[(i - 1) % count_m if closed else max(i - 1, 0)]
        n = normal[i]; side = n.cross(along).normalized(); half = [along.normalized() * step * H * .3, side * width * H / (across - 1) * .3]
        for j in range(across):
            q = p + side * (j / (across - 1) - .5) * width * H; top = None
            for off in (Vector(), half[0], -half[0], half[1], -half[1]):      # the highest of its own patch: it rides over an edge, not through it
                hit = L.tree.ray_cast(q + off + n * .025 * H, -n, .06 * H)[0]
                if hit is not None: top = max(top if top is not None else -9.0, (hit - q).dot(n))
            hit = q + n * top if top is not None else L.tree.find_nearest(q)[0]
            low.append(hit + n * lift * H); high.append(hit + n * (lift + thick) * H)
    count = len(low); faces = []
    for i in range(count_m if closed else count_m - 1):
        for j in range(across - 1):
            a = i * across + j; b = ((i + 1) % count_m) * across + j; faces.append((a, b, b + 1, a + 1))
    mid_face = faces[0]; n0 = (low[mid_face[1]] - low[mid_face[0]]).cross(low[mid_face[3]] - low[mid_face[0]])
    if n0.dot(normal[0]) < 0: faces = [f[::-1] for f in faces]      # faces looks outward
    F = [f[::-1] for f in faces] + [tuple(i + count for i in f) for f in faces]
    for a, b in g._rim(faces): F.append((a, b, b + count, a + count))        # the under side is the turned one here, not as in _shell
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in low + high], [], F); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.matrix_world = rig.matrix_world.copy()
    if material: me.materials.append(material)
    me.polygons.foreach_set('use_smooth', [True] * len(F))
    for e in me.edges:
        a, b = (i % across for i in e.vertices)
        if a == b and a in (0, across - 1): e.use_edge_sharp = True
    W = [L.weights(p) for p in low]; g._weigh(o, rig, W + W)
    o['strap'] = across; o['closed'] = closed
    return o


def _on(body, L, a, z, H):
    """The outermost of the layers at angle a and height z (metres)."""
    c = _middle(body, z); d = _dir(a); q = L.tree.ray_cast(c + d * H, -d, 2 * H)[0]
    if q is None: raise ValueError(f'nothing of the layers lies at {a:.0f} degrees and the height {z / H:.2f}')
    return q


def laid_on(part, layers, place, lift=.0006):
    """Wrap a part that was modelled flat (x across, z up, its back at y = 0 and its front toward -y, in metres) onto the outermost of
    `layers`, its middle at place (angle, height as a share). It takes the weights of what it lies on."""
    layers = g._list(layers); body = _Worn(layers[0]); rig = g._rig(layers[0]); H = g._height(body); L = _Layers(layers, rig, arms=False)
    a0, z0 = place; p0 = _on(body, L, a0, z0 * H, H); r = (p0 - _middle(body, p0.z)).xy.length; co = []
    for v in part.data.vertices:
        x, y, z = v.co; a = a0 + math.degrees(x / r); p = _on(body, L, a, z0 * H + z, H)
        co.append(p + _dir(a) * (lift * H - y))
    for v, p in zip(part.data.vertices, co): v.co = p
    part.matrix_world = rig.matrix_world.copy(); part.data.update()
    for x in [x for x in part.vertex_groups if x.name in rig.data.bones]: part.vertex_groups.remove(x)
    g._weigh(part, rig, [L.weights(p) for p in co])
    return part


# ------------------------------------------------------------------ sleeves
def narrow(cloth, body, cuff=.4, folds=.007):
    """A grown garment's sleeves drawn in toward the wrist (cuff: the share of their room that is left there), with two folds at the elbow
    (their height, a share; 0 none). Before let_out, pin and hide_under."""
    rig = g._rig(cloth); H = _height(body); J = body.joints; L = _Layers([body.mesh], rig)
    names = {x.index: x.name for x in cloth.vertex_groups}; M = g._space(rig, cloth); back = M.inverted(); moved = 0
    for v in cloth.data.vertices:
        if sum(x.weight for x in v.groups if _is_arm(names.get(x.group, ''))) < .6: continue
        p = M @ v.co; side = 'L' if p.x > 0 else 'R'; S, E, W = (J[k + '.' + side] for k in ('shoulder', 'elbow', 'wrist'))
        best = None
        for a, c, u0 in ((S, E, 0.0), (E, W, .5)):
            t = min(1.0, max(0.0, (p - a).dot(c - a) / (c - a).length_squared)); q = a.lerp(c, t)
            if best is None or (p - q).length < best[0]: best = ((p - q).length, q, u0 + .5 * t)
        far, q, u = best
        if far < 1e-6: continue
        out = (p - q) / far; skin = L.tree.ray_cast(q, out, far)[0]; r0 = (skin - q).length if skin else far * .6
        room = max(0.0, far - r0 - .004 * H)
        r = far - room * (1 - cuff) * _smooth((u - .15) / .7)
        if folds: r += folds * H * (_bump((u - .47) / .06) - .6 * _bump((u - .56) / .05) + .7 * _bump((u - .65) / .05)) * (.6 + .4 * out.y)
        v.co = back @ (q + out * r); moved += 1
    cloth.data.update()
    return moved


# ------------------------------------------------------------------ checks
def poses(body):
    """The poses that pull loose cloth: {name: {bone: degrees}}."""
    P = g.poses_of(body)
    return {'rest': {}, 'knee up': {'thigh.L': (-85, 0, 0), 'shin.L': (95, 0, 0)}, 'squat': P['deep sit'],
            'arm raised': {'upper arm.L': (0, -115, 0), 'clavicle.L': (0, -20, 0), 'forearm.L': (0, -15, 0)}, 'stride': P['stride']}


def trials(body, rig):
    """The three poses in which loose cloth comes nearest the body (issue 65): a fall (body level, the back panels streaming up), a
    landing crouch (knees up into the skirt) and a full spin (every panel out nearly level). Cloth does not swing yet, so the panels'
    bones are posed by hand. -> {name: pose}, for clearance(poses=)."""
    sit = g.poses_of(body)['deep sit']; bones = [(b.name, b['swing'][1], b.tail_local - b.head_local, b.name) for b in rig.data.bones if 'swing' in b]
    mids = {x['bone']: x['mid'] for o in bpy.data.objects if 'swing' in o for x in o['swing']}
    fall = {'hips': (80, 0, 0), **{n: (110, 0, 0) for n, back, _, _ in bones if back}}
    spin = {n: (-75 * math.cos(math.radians(mids[n])), -75 * math.sin(math.radians(mids[n])), 0) for n, _, _, _ in bones if n in mids}
    return {'fall': fall, 'landing': dict(sit), 'spin': spin}


_default_poses = poses
THROUGH = .1                 # of the height: as thick as a limb; further through is the trunk, or a thigh folded into it
DRAWN = 2.5                  # an edge of a sheet this many times its length at rest: the cloth has flipped or is torn
ARM_EDGE = 15e-4             # m² on a figure of 1.7 m: up to here a cloak crossed by an arm alone is a should fix


def _arm_shares(o, count):
    """How much of each point of o hangs on an arm's bones; 0 where a modifier made other points."""
    if len(o.data.vertices) != count: return [0.0] * count
    names = {x.index: x.name for x in o.vertex_groups}
    return [sum(x.weight for x in v.groups if _is_arm(names.get(x.group, ''))) for v in o.data.vertices]


def _limb(flesh, p, n, reach):
    """How far it is from this piece of skin, or of inner cloth, through its limb to the far side of it: along -n to the first skin that
    faces away."""
    start = p - n * 5e-4
    for _ in range(4):
        hit, normal, _, _ = flesh.ray_cast(start, -n, reach)
        if hit is None: return 0.0
        if normal.dot(n) < 0: return (p - hit).length
        start = hit - n * 2e-5
    return 0.0


def _outer_edges(s):
    half = len(s.data.vertices) // 2
    return [tuple(e.vertices) for e in s.data.edges if all(i < half for i in e.vertices)]


def _hint(s):
    for x in s['swing'] if 'swing' in s else ():
        a0, a1 = x.get('span', (0.0, 0.0))
        if any(a0 < side - 25 and side + 25 < a1 for side in (90, 270, 450)):
            return f'its panel {x["bone"]} reaches round the side, which the leg tears: split it there (l.PANELS) or leave it without swing='
    return 'Give more gap= or flare=, give its panels bones (swing=True), or name in over= all that it hangs over'


def clearance(body, sheets, over=(), poses=None, quiet=False, floor=None):
    """Does anything stand out through loose cloth? The rig goes through the poses (left out: knee up, squat, arm raised, stride; or
    {name: {bone: degrees}}, or frame numbers of the current clip, after bake_swing), after the rest pose, the panels' bones turned with
    the legs. Counted: skin and `over` that lie under a sheet at rest and stand out of its outer face in a pose, and skin and `over` that
    have the cloth inside their limb, between them and its far side (a shin right through a long panel), what is so at rest taken off.
    What comes through an opening between panels is not counted. At rest the sheet keeps CLEAR of the height off them. Sheets are given
    innermost first, and each is also held against those before it. A sheet with 1 edge in 250 drawn out over DRAWN times is said (it has flipped).
    -> {'poses': {name: {sheet: {'area' (m²), 'arm' (m² of it on an arm or from the chest up), 'depth' (m), 'at', 'drawn' (times)}}}, 'touches': {sheet: m²}, 'clean', 'notes'}."""
    mesh = g._skin_of(body, 'clearance'); rig = g._rig(mesh); H = _height(body); sheets = g._list(sheets); over = g._list(over) if over else []
    if poses is None: P = _default_poses(body)
    else: P = {'rest': {}, **(poses if isinstance(poses, dict) else g._poses(body, poses))}
    floor = floor if floor is not None else 3e-4 * (H / 1.7) ** 2
    out, notes, touches, covered, cuts, through, rest_len, arms = {}, [], {}, {}, [], {}, {}, []
    hands = []                                                  # a hand that swings into a skirt is the clip's fault, not the cloth's
    with g._Posed(rig) as posed:
        for name, pose in P.items():
            posed.set(swung(rig, pose) if isinstance(pose, dict) else pose); dg = bpy.context.evaluated_depsgraph_get(); dg.update()
            trees = {s.name: g._Cloth([s], dg, rig) for s in sheets}; under = []
            for k, o in enumerate([mesh, *over]):
                pts, faces, _ = g._evaluated(o, dg, rig)
                if name == 'rest': cuts.append(g._triangles(pts, faces, .02 * H))
                if k == 0: flesh = g._flesh(pts, cuts[0])
                got = g._samples(pts, cuts[k]); under += got
                if name == 'rest': share = _arm_shares(o, len(pts)); got_ = [sum(share[i] for i in x[4]) > .75 for x in got]; hands += got_; arms += [a or x[0].z > body.joints['chest'].z for a, x in zip(got_, got)]      # the arm; and with it the armpit, over them
            worn = []                                           # the outer face of each sheet, a layer for the sheets after it
            drawn = {}
            for s in sheets:
                pts, faces, _ = g._evaluated(s, dg, rig); faces = [f for f, q in zip(faces, s.data.polygons) if q.material_index == 0 and len(f) == 4][:sum(1 for q in s.data.polygons if q.material_index == 1)]
                if name == 'rest': cuts.append(g._triangles(pts, faces, .02 * H)); rest_len[s.name] = [(i, j, (pts[i] - pts[j]).length) for i, j in _outer_edges(s)]
                worn.append(g._samples(pts, cuts[1 + len(over) + len(worn)]))
                ratios = sorted(((pts[i] - pts[j]).length / x for i, j, x in rest_len[s.name] if x > .004 * H), reverse=True)
                drawn[s.name] = ratios[len(ratios) // 250]             # one edge or two at a corner say nothing: 1 in 250 is this long or longer
            out[name] = {}
            for number, s in enumerate(sheets):
                all_ = under + [x for w in worn[:number] for x in w]
                tree = trees[s.name]
                if name == 'rest':
                    covered[s.name] = {i for i, (p, n, *_) in enumerate(all_) if tree.over(p, n, .08 * H) is not None}
                    touches[s.name] = sum(all_[i][2] for i in covered[s.name] if tree.tree.find_nearest(all_[i][0])[3] < min(CLEAR * H, .6 * s['thickness']))
                counted, limb = {}, set()
                for i, (p, n, a, *_) in enumerate(all_):
                    mine = i in covered[s.name]
                    if not mine and i >= len(under): continue
                    if tree.over(p, n, .08 * H) is not None: continue
                    got = tree.under(p, n, .3 * H)
                    if not got or got[0] < .0004 * H / 1.7: continue
                    old = mine and got[0] <= .05 * H
                    new = i < len(under) and not hands[i] and got[0] < _limb(flesh, p, n, THROUGH * H)
                    if not old and not new: continue
                    if g._buried(flesh, p, n, .012 * H): continue      # skin pressed against skin (the crease of a raised thigh): no cloth lies there
                    if new: limb.add(i)
                    counted[i] = (a, got[0], old)
                if name == 'rest': through[s.name] = limb
                area = arm = deep = 0.0; at = None
                for i, (a, far, old) in counted.items():
                    if not old and i in through[s.name]: continue
                    area += a
                    if i < len(under) and arms[i]: arm += a
                    if far > deep: deep, at = far, tuple(round(x, 3) for x in all_[i][0])
                out[name][s.name] = {'area': area, 'arm': arm, 'depth': deep, 'at': at, 'drawn': drawn[s.name]}
    for s in sheets:
        if touches[s.name] > floor: notes.append(must(f'{s.name} touches what it hangs over: {touches[s.name] * 1e4:.0f} cm² lies closer than {CLEAR * H * 1000:.0f} mm at rest', 'Give a larger gap=, or name in over= all that it hangs over', object=s.name, check='loose.clearance'))
        bad = {n: v[s.name] for n, v in out.items() if v[s.name]['area'] > floor}
        edge = {n: v for n, v in bad.items() if 'collar' in s and v['arm'] >= .5 * v['area'] and v['area'] <= ARM_EDGE * max(1.0, (H / 1.7) ** 2)}
        if edge:
            worst = max(edge, key=lambda n: edge[n]['area'])
            notes.append(should(f'the side edge of {s.name} crosses the arm in {", ".join(repr(n) for n in edge)}: {edge[worst]["area"] * 1e4:.0f} cm² in {worst!r}', 'Look at it there; a narrower panel (a larger from=, a smaller to=) leaves the arm more room', object=s.name, check='loose.clearance'))
        bad = {n: v for n, v in bad.items() if n not in edge}
        if bad:
            worst = max(bad, key=lambda n: bad[n]['area'])
            notes.append(must(f'what is under {s.name} stands out through it in {", ".join(repr(n) for n in bad)}: {bad[worst]["area"] * 1e4:.0f} cm² in {worst!r}, up to {bad[worst]["depth"] * 1000:.0f} mm, as at {bad[worst]["at"]}', _hint(s), object=s.name, check='loose.clearance'))
        long = {n: v[s.name]['drawn'] for n, v in out.items() if v[s.name]['drawn'] > DRAWN}
        if long:
            worst = max(long, key=long.get)
            notes.append(should(f'{s.name} is drawn out to {long[worst]:.1f} times its length in {", ".join(repr(n) for n in long)}: there it has flipped over or is torn', _hint(s), object=s.name, check='loose.clearance'))
    if not quiet: finding.show(notes, '  ') if notes else print(f'{", ".join(s.name for s in sheets)}: clear in {len(P)} poses')
    return {'poses': out, 'touches': touches, 'clean': not notes, 'notes': notes}


def strapped(strap_, layers, quiet=False):
    """Does a strap lie on its layers? At rest, every point and face middle of its under side is within OFF (2 mm; a figure over 1.7 m in proportion) of the
    outermost of `layers`, and under none of them. -> {'off' (m, furthest), 'under' (m, deepest), 'clean', 'notes'}."""
    layers = g._list(layers); rig = g._rig(layers[0]); H = g._height(_Worn(layers[0])); L = _Layers(layers, rig)
    if 'strap' not in strap_: raise ValueError(f'strapped: {strap_.name} was not made by strap()')
    me = strap_.data; M = g._space(rig, strap_); n = len(me.vertices) // 2; P = [M @ v.co for v in me.vertices]
    want = OFF * max(1.0, H / 1.7); off = under = 0.0; at = None
    pts = [(P[i], (P[i + n] - P[i]).normalized()) for i in range(n)]
    for f in me.polygons:
        if all(i < n for i in f.vertices): pts.append((sum((P[i] for i in f.vertices), Vector()) / len(f.vertices), sum((P[i + n] - P[i] for i in f.vertices), Vector()).normalized()))
    for p, up in pts:
        hit = L.tree.ray_cast(p + up * 1e-5, up, .012 * H)
        if hit[0] is not None and hit[1].dot(up) > .3:          # a layer lies over it
            if hit[3] > under: under, at = hit[3], p
        else:
            far = L.tree.find_nearest(p)[3]
            if far > off: off = far; at = p if far > want else at
    notes = []
    for value, word in ((off, 'stands off'), (under, 'lies under')):
        if value > want: notes.append(must(f'{strap_.name} {word} its layers by {value * 1000:.1f} mm (at most {want * 1000:.1f}), as at {tuple(round(x, 3) for x in at)}', 'Name every layer it crosses, and make it with strap() over the clothes as they are now (after let_out)', object=strap_.name, check='loose.strapped'))
    if not quiet: finding.show(notes, '  ') if notes else print(f'{strap_.name}: lies on its layers')
    return {'off': off, 'under': under, 'clean': not notes, 'notes': notes}


def unequal(sheet_, quiet=False):
    """Folds of one width and depth read as a pattern. -> {'wide': largest over smallest, 'out': the same, 'clean', 'notes'}."""
    F = [list(f) for f in sheet_.get('folds', [])]; notes = []
    if len(F) < 2: return {'wide': None, 'out': None, 'clean': True, 'notes': notes}
    wide = max(f[3] for f in F) / min(f[3] for f in F); out = max(abs(f[4]) for f in F) / max(min(abs(f[4]) for f in F), 1e-9)
    if wide < EQUAL and out < EQUAL: notes.append(should(f'the {len(F)} folds of {sheet_.name} are all of one size (widths within {wide:.2f}, depths within {out:.2f} times)', 'Vary them: one broad and deep, others narrow and shallow', object=sheet_.name, check='loose.unequal'))
    if not quiet and notes: finding.show(notes, '  ')
    return {'wide': wide, 'out': out, 'clean': not notes, 'notes': notes}
