"""Clothes that hang free (skirt, coat tails, cape, tunic hem) and straps laid on the figure. Tight clothes are garment.py's.

    import figure as f, garment as g, loose as l
    shorts = g.trousers(body, length=.3, name='shorts')                       # body: figure.retopo(b), bound to its rig
    skirt = l.sheet(body, top=l.level(body, 'waist'), hem=l.level(body, 'knee', .04), over=[shorts],
                    panels=[(6, 88), (92, 178), (182, 268), (272, 354)], flare=.22,
                    folds=[((30, 0), 26, .07, .016), ((140, .1), 150, .10, .022)], name='skirt')
    strap = l.strap([body.mesh, shirt], [(40, .78), (0, .70), (-45, .60)], name='strap')

Round the body an angle is in degrees: 0 is the front, 90 the figure's left, 180 the back. A height is a share of the figure's height from
the floor, so that one line of numbers fits a child and a grown man; level() reads it off a joint. Widths, gaps and folds are shares too.
"""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'loose.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc
import garment as g

MOST_FOLDS = 8          # on one sheet: the drawn style has a handful, placed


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


class _Layers:
    """The skin and what is already worn, as one thing in the rig's space: the outermost of them, and the weights under a place."""
    def __init__(self, meshes, rig, arms=True):
        bpy.context.view_layer.update(); self.rig = rig; co = []; faces = []; self.w = []; self.face_w = []
        dg = bpy.context.evaluated_depsgraph_get(); was = rig.data.pose_position; rig.data.pose_position = 'REST'; dg.update()
        try:
            for o in meshes:
                ev = o.evaluated_get(dg); me = ev.to_mesh(); M = g._space(rig, o); n = len(co)
                names = {x.index: x.name for x in o.vertex_groups if x.name in rig.data.bones}
                w = [{names[x.group]: x.weight for x in v.groups if x.group in names} for v in me.vertices] if len(me.vertices) == len(o.data.vertices) else None
                if w is None:                                   # a modifier made more points: the stored ones have the weights
                    w0 = [{names[x.group]: x.weight for x in v.groups if x.group in names} for v in o.data.vertices]
                    T = BVHTree.FromPolygons([M @ v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons])
                    w = []
                    for v in me.vertices:
                        f = o.data.polygons[T.find_nearest(M @ v.co)[2]].vertices; w.append(w0[f[0]])
                co += [M @ v.co for v in me.vertices]; self.w += w
                for p in me.polygons:
                    f = tuple(i + n for i in p.vertices)
                    if not arms and sum(sum(x for b, x in self.w[i].items() if _is_arm(b)) for i in f) > .5 * len(f): continue
                    faces.append(f)
                ev.to_mesh_clear()
        finally:
            rig.data.pose_position = was; bpy.context.view_layer.update()
        self.co = co; self.faces = faces; self.tree = BVHTree.FromPolygons(co, faces)

    def weights(self, p):
        """The weights of the layer at the place nearest p."""
        at, _, k, _ = self.tree.find_nearest(p); f = self.faces[k]; out = {}
        for x, i in zip(poly_3d_calc([self.co[i] for i in f], at), f):
            for b, w in self.w[i].items(): out[b] = out.get(b, 0) + x * w
        return out


def _is_arm(bone): return bone.split('.')[0].rstrip('0123456789 ') in g.ARM


def _middle(body, z):
    """(x, y) of the trunk's middle at the height z (metres): what an angle goes round."""
    J = body.joints; line = sorted((J[k] for k in ('hips', 'waist', 'chest', 'neck')), key=lambda p: p.z)
    if z <= line[0].z: return Vector((0, line[0].y, z))
    for a, c in zip(line, line[1:]):
        if z <= c.z: return Vector((0, a.y + (c.y - a.y) * (z - a.z) / (c.z - a.z), z))
    return Vector((0, line[-1].y, z))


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


def _shape(body, over, cuts, z_top, z_low, H, gap, gap_top, flare, angles):
    """(heights from the top down, radius[level][angle]) of the sheet before its folds, and the radius of what is under it."""
    L = _Layers([body.mesh, *over], g._rig(body.mesh), arms=False)
    n = max(8, int(math.ceil((z_top - z_low) / (.02 * H)))); Z = [z_top + (z_low - z_top) * i / n for i in range(n + 1)]
    under = [_outline(body, L, z, H, angles) for z in Z]
    if cuts:
        given = sorted(((z * H, _given_cut(p, angles)) for z, p in cuts), reverse=True)
        def at(z, k):
            if z >= given[0][0]: return given[0][1][k] * H
            for (z0, a), (z1, b) in zip(given, given[1:]):
                if z >= z1: return (a[k] + (b[k] - a[k]) * (z0 - z) / (z0 - z1)) * H
            return given[-1][1][k] * H
        return Z, [[at(z, k) for k in range(len(angles))] for z in Z], under
    R = []
    for i, z in enumerate(Z):
        v = i / n; want = gap_top * H + (gap - gap_top) * H * min(1.0, v * 3)
        row = [under[i][k] + want for k in range(len(angles))]
        if R: row = [max(row[k], R[-1][k] + flare * (Z[i - 1] - z)) for k in range(len(angles))]      # it hangs from what holds it: never back in
        k = len(angles)
        row = [max(row[j], .25 * row[(j - 1) % k] + .5 * row[j] + .25 * row[(j + 1) % k]) for j in range(k)]
        R.append(row)
    return Z, R, under


def _bump(x): return .5 + .5 * math.cos(math.pi * x) if abs(x) < 1 else 0.0


def _folds(folds, most):
    out = []
    for f in folds:
        hold, where, wide, depth = f
        hold = hold if isinstance(hold, (tuple, list)) else (hold, 0.0)
        if not 0 <= hold[1] < 1 or wide <= 0: raise ValueError(f'sheet: the fold {f} is (point of hold, where, wide, out): the hold is (angle, how far down the sheet, 0 to under 1), wide is over 0')
        out.append((float(hold[0]), float(hold[1]), float(where), float(wide), float(depth)))
    if len(out) > most: raise ValueError(f'sheet: {len(out)} folds: the drawn style has a handful, placed; at most {most} (most_folds=)')
    return out


def _nearest_turn(a, to): return a + 360 * round((to - a) / 360)


def sheet(body, top, hem, over=(), panels=((0, 360),), cuts=None, folds=(), flare=.18, gap=.012, gap_top=.004, thick=.0018, material=None,
          inside=None, name='sheet', most_folds=MOST_FOLDS, grid=.012, bind=True):
    """Cloth that hangs free, as one or more panels round the body: see the top of this file. top and hem: a share of the height, a function
    of the angle, or [(angle, share)]. panels: [(from, to)] in degrees, in the order round the body; (0, 360) is a closed ring. Each row
    has its points at equal lengths along the cloth. The shape is measured from the body and `over` (what it hangs over) and falls from the
    top edge outward by `flare` (out for each length down); cuts=[(height, [(x, y)])] gives level cuts instead (see cut()). folds:
    [((angle, down), where, wide, out)]: held at that point, ending at the hem at angle `where`, `wide` across there and `out` off the sheet
    (under 0, into it), each growing from nothing at its hold; each also marks a line in its hollow (see lines()). thick: 3 mm on a
    figure of 1.7 m. material: the outer face; inside: the inner face's own (left out: a material named '<name> inside').
    -> the object, closed, with an Armature (bind=False: none), its weights taken from the skin under it."""
    mesh = g._mesh(body); rig = g._rig(mesh); H = _height(body); over = g._list(over) if over else []
    ftop, fhem = _around(top, 'top'), _around(hem, 'hem'); F = _folds(folds, most_folds)
    tops = [ftop(a) for a in range(0, 360, 5)]; hems = [fhem(a) for a in range(0, 360, 5)]
    if any(h >= t - .01 for t, h in zip(tops, hems)): raise ValueError(f'{name}: the hem has to lie under the top edge all round (heights are shares of the figure, from the floor)')
    angles = [i * 4.0 for i in range(90)]
    Z, R, under = _shape(body, over, cuts, max(tops) * H, min(hems) * H, H, gap, gap_top, flare, angles)
    n = len(Z) - 1

    def look(table, a, z):
        i = min(n - 1, max(0, int((Z[0] - z) / (Z[0] - Z[n]) * n))); t = min(1.0, max(0.0, (Z[i] - z) / (Z[i] - Z[i + 1])))
        k = int(a % 360 // 4); u = (a % 360) / 4 - k; k2 = (k + 1) % 90
        return (table[i][k] * (1 - u) + table[i][k2] * u) * (1 - t) + (table[i + 1][k] * (1 - u) + table[i + 1][k2] * u) * t

    def at(a, v):
        """The point of the sheet at angle a, the share v of the way from the top edge to the hem."""
        z = (ftop(a) + (fhem(a) - ftop(a)) * v) * H; r = look(R, a, z); push = 0.0
        for ha, hv, wa, wide, out in F:
            if v <= hv: continue
            t = (v - hv) / (1 - hv); wa2 = _nearest_turn(wa, ha); mid = ha + (wa2 - ha) * t
            away = math.radians(_nearest_turn(a, mid) - mid) * r
            push += out * H * t ** 1.2 * _bump(away / (.5 * wide * H * (.35 + .65 * t)))
        floor = look(under, a, z) + .35 * gap * H if not cuts else 0.0        # a fold goes in no further than what is under it
        r = max(r + push, min(r, floor))
        c = _middle(body, z)
        return c + _dir(a) * r

    P = []; faces = []; lines = []
    for a0, a1 in panels:
        if a1 <= a0: raise ValueError(f'{name}: the panel ({a0}, {a1}) goes from a smaller angle to a larger one')
        closed = a1 - a0 >= 359.99; dense = [a0 + (a1 - a0) * i / 360 for i in range(361)]

        def row(v):
            Q = [at(a, v) for a in dense]; s = [0.0]
            for p, q in zip(Q, Q[1:]): s.append(s[-1] + (q - p).length)
            return Q, s
        long = row(1.0)[1][-1]; drop = max((ftop(a) - fhem(a)) * H for a in dense[::20])
        m = max(6 if closed else 3, round(long / (grid * H))); rows = max(3, round(drop / (grid * H)))
        where = []; base = len(P)
        for i in range(rows + 1):
            v = i / rows; Q, s = row(v); k = 0; here = []
            for j in range(m if closed else m + 1):
                want = s[-1] * j / m
                while k < 359 and s[k + 1] < want: k += 1
                t = (want - s[k]) / (s[k + 1] - s[k]) if s[k + 1] > s[k] else 0.0
                a = dense[k] + (dense[k + 1] - dense[k]) * t; P.append(at(a, v)); here.append(a)
            where.append(here)
        w = m if closed else m + 1; idx = lambda i, j: base + i * w + j % w
        faces += [(idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)) for i in range(rows) for j in range(m)]
        for ha, hv, wa, wide, out in F:                        # the line in the hollow beside each fold, from where it can be seen
            path = []
            for i in range(rows + 1):
                v = i / rows
                if v < hv + .22 * (1 - hv): continue
                t = (v - hv) / (1 - hv); mid = ha + (_nearest_turn(wa, ha) - ha) * t
                r = (P[idx(i, 0)] - _middle(body, P[idx(i, 0)].z)).length
                aim = mid + math.degrees(.32 * wide * H * (.35 + .65 * t) / max(r, .02 * H))
                j = min(range(len(where[i])), key=lambda j: abs(_nearest_turn(where[i][j], aim) - aim))
                if abs(_nearest_turn(where[i][j], aim) - aim) > 8 or (not closed and j in (0, m)): continue
                path.append(idx(i, j))
            if len(path) > 2: lines.append(path)
    return _shell(body, P, faces, lines, thick * H, material, inside, name, rig, over, bind)


def _shell(body, P, faces, lines, t, material, inside, name, rig, over, bind):
    N = g._normals(P, faces); count = len(P); inner = [p - n * t for p, n in zip(P, N)]
    F = list(faces) + [tuple(i + count for i in f[::-1]) for f in faces]; kind = [0] * len(faces) + [1] * len(faces)
    for a, b in g._rim(faces): F.append((b, a, a + count, b + count)); kind.append(0)      # the edge, closed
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
    if bind:
        W = _weights(body, P, faces, over, rig)
        g._weigh(o, rig, W + W)
    return o


def _weights(body, P, faces, over, rig, soften=8):
    """The weights of the skin under each point, without the arms, shared with the neighbours along the cloth."""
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


def lines(cloth, width, color='#3a2a35'):
    """The inner lines of the folds, drawn by toon.creases along the marked edges, as a mesh that moves with the cloth. -> object, or None."""
    import toon
    me = cloth.data; marked = me.attributes.get('fold_line')
    ids = [e.index for e in me.edges if marked and marked.data[e.index].value]
    if not ids: return None
    normals = [v.normal.copy() for v in me.vertices]; P = [v.co.copy() for v in me.vertices]; V = []; F = []; kind = []
    for k in ids:                                              # a narrow strip over each marked edge, two paints: where they meet is the line
        a, b = me.edges[k].vertices; along = P[b] - P[a]; n = len(V)
        side = [normals[i].cross(along).normalized() * width for i in (a, b)]
        V += [P[a], P[b], P[a] + side[0], P[b] + side[1], P[a] - side[0], P[b] - side[1]]
        F += [(n, n + 1, n + 3, n + 2), (n + 1, n, n + 4, n + 5)]; kind += [0, 1]
    tmp = bpy.data.meshes.new('fold strip'); tmp.from_pydata([tuple(p) for p in V], [], F); tmp.update()
    helper = bpy.data.objects.new(cloth.name + ' fold', tmp); bpy.context.scene.collection.objects.link(helper)
    for i in range(2): tmp.materials.append(bpy.data.materials.new('fold strip'))
    tmp.polygons.foreach_set('material_index', kind)
    curve = toon.creases(helper, width, angle=179, color=color, lift=1.2)
    flat = bpy.data.meshes.new_from_object(curve.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    mats = list(tmp.materials); cu = curve.data; bpy.data.objects.remove(curve); bpy.data.curves.remove(cu)
    bpy.data.objects.remove(helper); bpy.data.meshes.remove(tmp)
    for m in mats: bpy.data.materials.remove(m)
    flat.materials.clear(); flat.materials.append(bpy.data.materials['line ' + color])
    o = bpy.data.objects.new(cloth.name + ' folds', flat); bpy.context.scene.collection.objects.link(o); o.matrix_world = cloth.matrix_world.copy()
    rig = next((m.object for m in cloth.modifiers if m.type == 'ARMATURE'), None)
    if rig:
        from mathutils.kdtree import KDTree
        near = KDTree(len(P)); [near.insert(p, i) for i, p in enumerate(P)]; near.balance()
        names = {x.index: x.name for x in cloth.vertex_groups}
        g._weigh(o, rig, [{names[x.group]: x.weight for x in me.vertices[near.find(v.co)[1]].groups} for v in flat.vertices])
    return o


# ------------------------------------------------------------------ straps and parts on what they cross
def _on(body, L, a, z, H):
    """The outermost of the layers at angle a and height z (metres): (place, outward normal)."""
    c = _middle(body, z); d = _dir(a); q, n, _, _ = L.tree.ray_cast(c + d * H, -d, 2 * H)
    if q is None: raise ValueError(f'nothing of the layers lies at {a:.0f} degrees and the height {z / H:.2f}')
    return q, (n if n.dot(d) > 0 else -n)


def strap(layers, path, body=None, width=.022, thick=.004, lift=.0008, material=None, name='strap', step=.006, across=5, arms=False):
    """A strap that lies on the outermost of `layers` (skin first, then what is worn over it). path: [(angle, height)] points it goes
    through, angle in degrees (0 front, 90 the figure's left; go on past 180 or under 0 to go round), height a share of the figure's.
    width, thick, lift (how far its under side stands off): shares of the height. It takes the weights of the layer under each point.
    -> the object, closed, with the under side's points first."""
    layers = g._list(layers)
    if body is None: body = _Worn(layers[0])
    rig = g._rig(layers[0]); H = _height(body); L = _Layers(layers, rig, arms=arms)
    if len(path) < 2: raise ValueError('strap: give at least two points of the path')
    K = [path[0], *path, path[-1]]; way = []
    for p0, p1, p2, p3 in zip(K, K[1:], K[2:], K[3:]):           # a smooth line through the points
        n = max(2, int(math.hypot(math.radians(p2[0] - p1[0]) * .09 * H, (p2[1] - p1[1]) * H) / (step * H)) + 1)
        for i in range(n):
            t = i / n
            way.append(tuple(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(p0, p1, p2, p3)))
    way.append(tuple(path[-1]))
    mids = [_on(body, L, a, z * H, H) for a, z in way]
    low, high = [], []
    for i, (p, n) in enumerate(mids):
        along = mids[min(i + 1, len(mids) - 1)][0] - mids[max(i - 1, 0)][0]
        side = n.cross(along).normalized() * width * H
        for j in range(across):
            q = p + side * (j / (across - 1) - .5); a, z = _angle(body, q), q.z
            s, sn = _on(body, L, a, z, H)
            low.append(s + sn * lift * H); high.append(s + sn * (lift + thick) * H)
    count = len(low); faces = []
    for i in range(len(mids) - 1):
        for j in range(across - 1):
            a = i * across + j; faces.append((a, a + across, a + across + 1, a + 1))
    F = [f[::-1] for f in faces] + [tuple(i + count for i in f) for f in faces]
    for a, b in g._rim(faces): F.append((a, b, b + count, a + count))
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in low + high], [], F); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.matrix_world = rig.matrix_world.copy()
    if material: me.materials.append(material)
    me.polygons.foreach_set('use_smooth', [True] * len(F))
    for e in me.edges:
        if (e.vertices[0] % across in (0, across - 1)) and e.vertices[0] % across == e.vertices[1] % across: e.use_edge_sharp = True
    W = [L.weights(p) for p in low]; g._weigh(o, rig, W + W)
    o['strap'] = across
    return o


class _Worn:
    """A body read back from the skin and its rig, for strap() when only the layers are given."""
    def __init__(self, mesh):
        rig = g._rig(mesh); self.mesh = mesh; self.bones = {b.name: (b.head_local.copy(), b.tail_local.copy(), None) for b in rig.data.bones}
        at = lambda n: self.bones[n][0]
        self.joints = {'hips': at('hips'), 'waist': at('spine'), 'chest': at('chest'), 'neck': at('neck')}


def _angle(body, q):
    c = _middle(body, q.z); return math.degrees(math.atan2(q.x - c.x, -(q.y - c.y)))


def laid_on(part, layers, place, body=None, lift=.0005):
    """Wrap a part that was modelled flat (x across, z up, its back at y = 0 and its front toward -y, in metres) onto the outermost of
    `layers`, its middle at place (angle, height as a share). It takes the weights of what it lies on."""
    layers = g._list(layers)
    if body is None: body = _Worn(layers[0])
    rig = g._rig(layers[0]); H = _height(body); L = _Layers(layers, rig, arms=False); a0, z0 = place
    p0, _ = _on(body, L, a0, z0 * H, H); c = _middle(body, p0.z); r = (p0 - c).xy.length
    co = []
    for v in part.data.vertices:
        x, y, z = v.co; p, n = _on(body, L, a0 + math.degrees(x / r), z0 * H + z, H); co.append(p + n * (lift * H - y))
    for v, p in zip(part.data.vertices, co): v.co = p
    part.matrix_world = rig.matrix_world.copy(); part.data.update()
    for x in [x for x in part.vertex_groups if x.name in rig.data.bones]: part.vertex_groups.remove(x)
    g._weigh(part, rig, [L.weights(p) for p in co])
    return part
