"""Clothes that move with a rigged body: grown from its skin, cut along clean edges, hemmed, weighted like the skin beneath, and tried in poses.

    import figure as f, garment as g
    b = f.body(height=1.7, heads=7.5); light = f.retopo(b)              # b.mesh is hidden from now on; `light` is the skin that is seen
    rig = motion.rig('r', light.bones); motion.bind_auto(light.mesh, rig)
    shirt = g.tshirt(light);  legs = g.trousers(light)                    # sized from the body's joints; any place of your own: g.from_body(light, where, offset)
    g.pin(buckle, legs)                                                   # a rigid part: all of it on the one bone that moves the cloth there
    g.clip_test(light, [legs, shirt])                                     # innermost first. Arms up, deep sit, stride, twist: where does the skin show through?
    g.hide_under(light, [legs, shirt])                                    # last: the skin that no pose ever shows is taken out, in the file too

The patch comes from figure.garment (the kit's one way of growing cloth); this file adds the clean cut, the hem, the weights and the tests.
"""
import importlib
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'garment.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Matrix, Vector, Euler
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import figure, finding, mesh_check
from finding import must, note, should

ARM, LEG = ('upper arm', 'forearm', 'hand', 'thumb', 'index', 'middle', 'ring', 'little'), ('thigh', 'shin', 'foot', 'toe')


def _mesh(body): return getattr(body, 'mesh', body)


def _rig(mesh):
    a = next((m.object for m in mesh.modifiers if m.type == 'ARMATURE' and m.object), None)
    if not a: raise ValueError(f'{mesh.name} is not bound to a rig: bind it first (motion.bind_auto), the clothes take their weights from it')
    return a


def _height(body): return max(max(h.z, t.z) for h, t, _ in body.bones.values())


def _space(rig, obj):
    """From an object's own numbers to the rig's: everything here is measured there, so that a figure that was moved, turned or scaled is
    dressed the same. A sheared one cannot be."""
    for o in (rig, obj):
        a, b, c = (o.matrix_world.to_3x3().col[i] for i in range(3))
        if max(abs(a.normalized().dot(b.normalized())), abs(b.normalized().dot(c.normalized())), abs(c.normalized().dot(a.normalized()))) > 1e-4:
            raise ValueError(f'{o.name} is sheared (a turned object under one scaled unevenly): apply the transforms before dressing the figure')
    return rig.matrix_world.inverted() @ obj.matrix_world


class _Skin:
    """The rest skin in the rig's space: a tree for rays and nearest places, and each point's weights by bone."""
    def __init__(self, body):
        bpy.context.view_layer.update()
        o = _mesh(body); self.rig = _rig(o); me = o.data; M = _space(self.rig, o); self.co = [M @ v.co for v in me.vertices]
        self.faces = [tuple(p.vertices) for p in me.polygons]; self.tree = BVHTree.FromPolygons(self.co, self.faces)
        names = {g.index: g.name for g in o.vertex_groups if g.name in self.rig.data.bones}
        self.of = importlib.import_module('rig_check').halves(self.rig) if any('half_turn' in b for b in self.rig.data.bones) else {}      # a half-turn bone (motion.hinge) counts as the part it bends
        self.w = [{names[g.group]: g.weight for g in v.groups if g.group in names} for v in me.vertices]
        self.near = KDTree(len(self.co)); [self.near.insert(p, i) for i, p in enumerate(self.co)]; self.near.balance()
    stand = {}

    def at(self, p):
        """The skin that a cloth point grew from, while a garment is being cut; any other point as it is."""
        return self.stand.get(p.to_tuple(6), p)

    def share(self, p, parts):
        """How much of the skin at p (the nearest place) belongs to these bones, even from point to point."""
        from mathutils.interpolate import poly_3d_calc
        at, _, face, _ = self.tree.find_nearest(self.at(p)); c = self.faces[face]
        return sum(k * sum(w for n, w in self.w[i].items() if (self.of.get(n) or n).split('.')[0].rstrip('0123456789 ') in parts) for k, i in zip(poly_3d_calc([self.co[i] for i in c], at), c))

    def foot(self, p, n, off):
        """The skin a cloth point grew from: back along its own normal, or the nearest place."""
        hit = self.tree.ray_cast(p, -n, 3 * off)[0]
        return hit if hit is not None else self.tree.find_nearest(p)[0]

    def weights(self, p, n, reach):
        """The weights of the skin that a cloth point lies over: straight down along its own normal, or the nearest place."""
        from mathutils.interpolate import poly_3d_calc
        hit, _, face, _ = self.tree.ray_cast(p, -n, reach)
        if hit is None: hit, _, face, _ = self.tree.find_nearest(p)
        c = self.faces[face]; out = {}
        for k, i in zip(poly_3d_calc([self.co[i] for i in c], hit), c):
            for name, w in self.w[i].items(): out[name] = out.get(name, 0) + k * w
        return out


# ------------------------------------------------------------------ the cut
def _cut(P, F, val, keep):
    """Split faces along val == 0. P, val are lists that grow; keep: 'above' drops what lies under 0, 'both' only adds the line. Returns faces."""
    on = {}

    def between(i, j):
        k = (min(i, j), max(i, j))
        if k not in on:
            t = val[i] / (val[i] - val[j]); P.append(P[i].lerp(P[j], t)); val.append(0.0); on[k] = len(P) - 1
        return on[k]
    out = []
    for f in F:
        sides = [[], []]                                       # above, below
        for i, j in zip(f, f[1:] + f[:1]):
            for s, want in enumerate((1, -1)):
                if val[i] * want >= 0: sides[s].append(i)
                if val[i] * val[j] < 0: sides[s].append(between(i, j))
        for s in sides[:1] if keep == 'above' else sides:
            if len(s) > 2 and any(val[i] for i in s): out.append(tuple(s))
    return out


def _snap(P, F, val, near=.3):
    """A point that lies all but on the line is put on it, so that the cut leaves no slivers."""
    at = {}
    for f in F:
        for i, j in zip(f, f[1:] + f[:1]):
            if val[i] * val[j] < 0:
                t = val[i] / (val[i] - val[j])
                if t < near: at[i] = min(at.get(i, (9, None)), (t, P[i].lerp(P[j], t)), key=lambda x: x[0])
    of = {}
    for f in F:
        for i in f: of.setdefault(i, []).append(f)
    for i, (_, p) in sorted(at.items(), key=lambda x: x[1][0]):
        if any(all(val[j] == 0.0 for j in f if j != i) for f in of[i]): continue     # a face with every corner on the line would be dropped: a hole
        P[i] = p; val[i] = 0.0


def _rim(F):
    """{point: True} of the open edges, and the edges themselves in the turn of their face."""
    seen = {}
    for f in F:
        for a, c in zip(f, f[1:] + f[:1]): seen[(a, c)] = True
    return [(a, c) for a, c in seen if (c, a) not in seen]


def _loops(F):
    """The open edges of a mesh as closed loops of point numbers. Where two openings touch at one point they stay two."""
    ahead = {}
    for a, b in _rim(F): ahead.setdefault(a, []).append(b)
    out = []
    while ahead:
        walk = [next(iter(ahead))]
        while walk:
            a = walk[-1]
            if a not in ahead: walk.pop(); continue
            b = ahead[a].pop()
            if not ahead[a]: del ahead[a]
            if b in walk: k = walk.index(b); out.append(walk[k:]); del walk[k + 1:]      # a loop is closed
            else: walk.append(b)
    return out


def _skin_of(body, what):
    if not hasattr(body, 'bones') or not hasattr(body, 'joints'):
        if what != 'from_body': raise ValueError(f'{what}: give the body as figure.retopo returns it (with .bones and .joints), not its mesh')
    return _mesh(body)


def _size(body): return _height(body) if hasattr(body, 'bones') else max(_mesh(body).dimensions)


def _normals(P, F):
    N = [Vector() for _ in P]
    for f in F:
        n = Vector()
        for a, c in zip(f, f[1:] + f[:1]): n += P[a].cross(P[c])
        for i in f: N[i] += n
    return [n.normalized() for n in N]


def from_body(body, where, offset, thickness=None, hem='soft', name='garment', material=None, smooth=2, subdivide=0, margin=None, soften=2):
    """A garment grown from a rigged body. where(p, skin) is how far (in metres) the skin at the point p (in the rig's own space) lies inside the place that is to be
    covered, and under 0 outside it; skin.share(p, ARM) says how much of the skin there belongs to the arms. The cloth edge runs exactly where
    it crosses 0. offset: how far the cloth stands off the skin. thickness (left out: a 300th of the height): the one number the hem is made
    from. hem 'soft' (a round roll), 'hard' (a square edge, creased) or None. The cloth takes the weights of the skin under it, smoothed, and
    the body's rig. Modifiers, in this order: Armature, then Subdivision when subdivide > 0."""
    o = _skin_of(body, 'from_body'); S = _Skin(body); t = thickness if thickness is not None else _size(body) / 300
    if t > offset + .01 * _size(body): raise ValueError(f'{name}: thickness={t} goes deep into the body with offset={offset}: give a thinner hem or more offset')
    if hem not in (None, 'soft', 'hard'): raise ValueError(f'from_body: hem={hem!r} is not one of soft, hard, None')
    if margin is None:                                        # as wide as the longest edges at the line: a light skin has edges of 12 cm
        v = [where(p, S) for p in S.co]; cut = [(S.co[a] - S.co[b]).length for f in S.faces if min(v[i] for i in f) <= 0 < max(v[i] for i in f) for a, b in zip(f, f[1:] + f[:1])]
        if not cut and max(v) <= 0: raise ValueError(f'{name}: where() is true nowhere on the skin')
        margin = max(1.5 * max(cut, default=.02 * _size(body)), offset + .02 * _size(body))     # a fine skin has short edges, and smoothing draws the border in
    flat = bpy.data.objects.new(name + ' skin', o.data.copy()); bpy.context.scene.collection.objects.link(flat)
    try:                                                       # the helpers go, whatever happens
        flat.data.transform(_space(S.rig, o)); flat.data.update(); bpy.context.view_layer.update()
        grown = figure.garment(flat, lambda p: where(p, S) > -margin, offset, name=name, thickness=t, smooth=smooth, material=material)
        P = [v.co.copy() for v in grown.data.vertices]; F = [tuple(p.vertices) for p in grown.data.polygons]
        me = grown.data; bpy.data.objects.remove(grown); bpy.data.meshes.remove(me)
    finally:
        skin_copy = flat.data; bpy.data.objects.remove(flat); bpy.data.meshes.remove(skin_copy)
    S.stand = {p.to_tuple(6): S.foot(p, n, offset) for p, n in zip(P, _normals(P, F))}     # which part a point is over is asked of the skin it grew from
    val = [where(p, S) for p in P]; _snap(P, F, val); F = _cut(P, F, val, 'above')
    if not F: raise ValueError(f'{name}: where() is true nowhere on the skin')
    for L in _loops(F):                                        # a pinhole, where the line all but touches itself, is closed again
        if len(L) > 2 and max((P[i] - P[L[0]]).length for i in L) < .03 * _size(body): F.append(tuple(L[::-1]))
    torn = [P[a] for a, b in _rim(F) if abs(val[a]) > 1e-9]
    if torn: raise ValueError(f'{name}: the edge leaves the line where() gives at {len(torn)} places, as at {tuple(round(x, 3) for x in torn[0])}: it runs through an arm or where the legs part, where the line cannot be followed: move the line, or give margin= wider than {margin:.3f} if the skin has long edges')
    width = 3 * t
    if hem:                                                    # a loop beside the edge, which holds the shape of the hem when the cloth is subdivided
        rim = [i for i, x in enumerate(val) if x == 0.0]
        val = [x - width for x in val]; _snap(P, F, val, .15); F = _cut(P, F, val, 'both')
    used = sorted({i for f in F for i in f}); new = {i: k for k, i in enumerate(used)}; P = [P[i] for i in used]; F = [tuple(new[i] for i in f) for f in F]
    N = _normals(P, F); edges = _rim(F); marks = [0.0] * len(P); creases = {}; last = {a for e in edges for a in e}
    W = [S.weights(p, n, offset * 3 + t * 3) for p, n in zip(P, N)]
    nb = [set() for _ in P]
    for f in F:
        for a, c in zip(f, f[1:] + f[:1]): nb[a].add(c); nb[c].add(a)
    for _ in range(soften):                                    # cloth is stiffer than skin: each point shares a little with its neighbours
        W = [{k: .6 * W[i].get(k, 0) + .4 * sum(W[j].get(k, 0) for j in nb[i]) / max(len(nb[i]), 1) for k in set(W[i]).union(*(W[j] for j in nb[i]))} for i in range(len(P))]
    if hem:
        rim = sorted({a for e in edges for a in e}); out = {}
        cen = {}
        for f in F:
            c = sum((P[i] for i in f), Vector()) / len(f)
            for i in f: cen.setdefault(i, []).append(c)
        for i in rim:                                          # outward along the cloth, across the edge
            d = P[i] - sum(cen[i], Vector()) / len(cen[i]); d -= N[i] * d.dot(N[i])
            ends = [b for a, b in edges if a == i] + [a for a, b in edges if b == i]
            if len(ends) == 2: along = (P[ends[1]] - P[ends[0]]).normalized(); d -= along * d.dot(along)
            out[i] = d.normalized()
        for i in rim: marks[i] = 1.0
        r = t / 2
        if hem == 'soft': steps = [(math.sin(a) * r, -r + math.cos(a) * r) for a in (math.pi / 3, 2 * math.pi / 3, math.pi)]
        else: steps = [(0.0, -t)]
        steps.append((-width, steps[-1][1]))                   # the facing, which goes back under the cloth
        rings = []
        for k, (ahead, up) in enumerate(steps):
            ring = {}
            for i in rim:
                ring[i] = len(P); P.append(P[i] + out[i] * ahead + N[i] * up); W.append(W[i]); marks.append(1.0 if k < len(steps) - 2 else 0.0)
            rings.append(ring)
        walls = [{i: i for i in rim}, *rings]; last = set(rings[-1].values()); band = {ring[i]: i for ring in rings for i in rim}
        for a, b in edges:
            for up, down in zip(walls, walls[1:]): F.append((up[b], up[a], down[a], down[b]))
        hard = walls[:2] if hem == 'hard' else walls[:1]
        for ring in hard:
            for a, b in edges: creases[frozenset((ring[a], ring[b]))] = 1.0 if hem == 'hard' else .5
    else:
        for e in edges:
            for i in e: marks[i] = 1.0
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in P], [], F); me.update(); g = bpy.data.objects.new(name, me)
    (o.users_collection[0] if o.users_collection else bpy.context.scene.collection).objects.link(g); g.matrix_world = S.rig.matrix_world.copy()
    me.attributes.new('garment_rim', 'BOOLEAN', 'POINT').data.foreach_set('value', [i in last for i in range(len(P))])
    me.attributes.new('garment_band', 'INT', 'POINT').data.foreach_set('value', [band.get(i, i) if hem else i for i in range(len(P))])
    if material: me.materials.append(material)
    for p in me.polygons: p.use_smooth = True
    me.attributes.new('garment_edge', 'FLOAT', 'POINT').data.foreach_set('value', marks)
    if creases:
        a = me.attributes.new('crease_edge', 'FLOAT', 'EDGE'); sharp = []
        for e in me.edges:
            c = creases.get(frozenset(e.vertices), 0.0); a.data[e.index].value = c
            if c == 1.0: sharp.append(e)
        for e in sharp: e.use_edge_sharp = True
    _weigh(g, S.rig, W)
    if subdivide: m = g.modifiers.new('Subdivision', 'SUBSURF'); m.levels = m.render_levels = subdivide
    g['garment'] = True; g['offset'] = offset; g['thickness'] = t; g['openings'] = len(_loops([tuple(p.vertices) for p in me.polygons]))
    return g


def _weigh(obj, rig, W):
    """At most four bones a point, summing to 1, and the rig's Armature first in the stack."""
    _groups(obj, W); _attach(obj, rig)


def _groups(obj, W):
    groups = {}
    for i, w in enumerate(W):
        top = sorted(w.items(), key=lambda x: -x[1])[:4]; s = sum(x for _, x in top)
        if s <= 0: raise ValueError(f'{obj.name}: the skin under point {i} has no weights: bind the body first')
        for n, x in top:
            if x / s > .005:
                if n not in groups: groups[n] = obj.vertex_groups.get(n) or obj.vertex_groups.new(name=n)
                groups[n].add([i], x / s, 'REPLACE')


def _attach(obj, rig):
    m = obj.modifiers.new('Armature', 'ARMATURE'); m.object = rig
    world = obj.matrix_world.copy(); obj.parent = rig; obj.matrix_parent_inverse = rig.matrix_world.inverted(); obj.matrix_world = world


def pin(part, on, bone=None):
    """A rigid part (a buckle, a button) moves as one piece: every point of it on one bone. on: the garment it sits on, or the rig (then name the
    bone). Left out, the bone is the one that moves the cloth nearest the middle of the part."""
    bpy.context.view_layer.update()
    if on.type == 'ARMATURE':
        rig = on
        if not bone: raise ValueError('pin: on a rig, name the bone')
    else:
        rig = _rig(on); M = part.matrix_world; mid = M @ (sum((Vector(c) for c in part.bound_box), Vector()) / 8)
        if not bone:
            near = min(on.data.vertices, key=lambda v: (on.matrix_world @ v.co - mid).length); names = {g.index: g.name for g in on.vertex_groups if g.name in rig.data.bones}
            bone = max(((g.weight, names[g.group]) for g in near.groups if g.group in names))[1]
    if bone not in rig.data.bones: raise ValueError(f'pin: {rig.name} has no bone "{bone}"')
    for g in [g for g in part.vertex_groups if g.name in rig.data.bones]: part.vertex_groups.remove(g)
    part.vertex_groups.new(name=bone).add(range(len(part.data.vertices)), 1.0, 'REPLACE')
    for m in [m for m in part.modifiers if m.type == 'ARMATURE']: part.modifiers.remove(m)
    _attach(part, rig); part['rigid'] = bone
    return part


# ------------------------------------------------------------------ garments sized from the body
def _along(J, S, E, frac):
    """(point, direction) a share `frac` of the way along a limb."""
    a, c = J[S], J[E]; return a.lerp(c, frac), (c - a).normalized()


def _few_heads(body): return min(1.0, max(0.0, (4.5 - _height(body) / body.head_size) / 2))         # 0 from 4.5 heads up, 1 at 2.5


def _roomy(body):
    """How much more room cloth needs on a figure drawn with few heads: its thick, short limbs fold into each other. 1 from 4.5 heads up,
    1.6 at 2.5 (measured on the chibi with let_out: at 1.4 skin still shows with the arms up)."""
    return 1 + .6 * _few_heads(body)


def neck_opening(S, J, H):
    """(the middle of the neck, the radius of the opening round it, the height below which a garment closes), read off the skin; S: what where() is given. The column of
    the neck ends where the skin grows wider than one and a half times its width near the top: a chibi's neck joint lies far below that."""
    kept = getattr(S, 'necks', None) or {}; S.necks = kept           # a where() asks at every point of the skin: read it once
    if H not in kept: kept[H] = _read_neck(S, J, H)
    return kept[H]


def _read_neck(S, J, H):
    top = max(p.z for p in S.co); across = abs(J['shoulder.L'].x)

    def ring(z): return [p for p in S.co if abs(p.z - z) < .012 * H and abs(p.x) < across]
    up = ring(top - .04 * H) or ring(top - .02 * H)
    if not up: return J['neck'], .045 * H, J['neck'].z - .015 * H
    mid = sum(up, Vector()) / len(up); wide = max(abs(p.x) for p in up); z = top - .04 * H
    while z > J['neck'].z - .03 * H and max((abs(p.x) for p in ring(z)), default=0) < 1.5 * wide: z -= .005 * H
    z = max(z, J['neck'].z - .015 * H)
    return mid, wide + .008 * H, z


def _cap_sleeves(cloth, S, J, sleeve, few):
    """On a figure of few heads the upper arm lies half in the trunk, and a sleeve weighted like the skin under it is pulled between the two:
    with the arms up its top stands as a spike and the shoulder notches. The whole ring leans toward the arm instead, more toward the cuff, and
    the top of the opening comes down toward the arm, so that it does not stand off like a tube."""
    names = {g.index: g.name for g in cloth.vertex_groups}; W = [{names[g.group]: g.weight for g in v.groups} for v in cloth.data.vertices]
    for side in 'LR':
        a = J['shoulder.' + side]; long = (J['elbow.' + side] - a).length; d = (J['elbow.' + side] - a).normalized()
        for v in cloth.data.vertices:
            u = (v.co - a).dot(d) / long
            if v.co.x * a.x <= 0 or u <= 0 or S.share(v.co, ARM) <= .5: continue
            k = min(1.0, u / (.7 * sleeve)); k = .3 * few * k * k * (3 - 2 * k); arm = 'upper arm.' + side
            W[v.index] = {n: w * (1 - k) for n, w in W[v.index].items()}; W[v.index][arm] = W[v.index].get(arm, 0) + k
            off = v.co - a - d * (v.co - a).dot(d)
            if off.normalized().z < .2: continue                   # only the top: under the arm the room is needed in a deep sit
            gap = (v.co - S.tree.find_nearest(v.co)[0]).length; near_cuff = min(1.0, max(0.0, (u / sleeve - .45) / .55))
            v.co -= off.normalized() * max(0.0, gap - .3 * cloth['offset']) * near_cuff * few
    cloth.vertex_groups.clear(); _groups(cloth, W); cloth.data.update()


def shirt_lengths(body, S=None):
    """(the least, the most) that tshirt(length=) can be on this figure, metres: the hem has to stay above where the legs part."""
    S = S or _Skin(body); J = body.joints; H = _height(body)
    part = S.tree.ray_cast(Vector((0, J['hips'].y, J['knee.L'].z)), Vector((0, 0, 1)))[0]          # the crotch, from between the knees upward
    high = J['hips'].z - .03 * H - (part.z if part else J['hips'].z - .04 * H) + .002 * H
    return -(.05 - .04 * _few_heads(body)) * H, round(min(high, .03 * H) - .0005, 3)


def tshirt(body, sleeve=None, length=0.0, collar=1.0, offset=None, **kw):
    """A T-shirt: down to the top of the hips (length: metres lower), sleeves to `sleeve` of the upper arm (left out: .5, and .8 on a chibi), a round neck (collar: 1 is a close
    crew neck, more is wider). The sizes come from the body's joints."""
    _skin_of(body, 'tshirt'); J = body.joints; H = _height(body); S = _Skin(body); hem = J['hips'].z - .03 * H - length
    low, high = shirt_lengths(body, S)
    if not low <= length <= high: raise ValueError(f'tshirt: length={length} is not a T-shirt: from {low:.3f} to {high:.3f} m on this figure (lower, it closes round the legs); give a length in that range, or grow another garment with from_body')
    if sleeve is not None and not .15 <= sleeve <= 1.0: raise ValueError(f'tshirt: sleeve={sleeve} is not a sleeve (0.15 to 1 of the upper arm); a sleeveless top is from_body (references/clothes.md), loose cloth is figure.drape')
    offset = offset if offset is not None else .016 * H * _roomy(body)
    few = _few_heads(body); sleeve = sleeve if sleeve is not None else .5 + .3 * few
    mid, radius, foot = neck_opening(S, J, H); radius = radius * collar + offset; foot -= max(0.0, collar - 1) * .03 * H      # a wider neck is a deeper one too
    def where(p, skin):
        p = skin.at(p)                                          # measured on the skin, so that a thin and a thick shirt end on the same line
        side = 'L' if p.x > 0 else 'R'; a, d = _along(J, 'shoulder.' + side, 'elbow.' + side, sleeve)
        if skin.share(p, ARM) > .5: return (a - p).dot(d)
        a, b = Vector((p.x - mid.x, p.y - mid.y)).length - radius, foot - p.z; collar_edge = (a + b + math.hypot(a - b, .012 * H)) / 2      # the larger of the two, rounded: no point at the shoulders
        return min(p.z - hem, collar_edge)
    shirt = from_body(body, where, offset, name=kw.pop('name', 't-shirt'), **kw)
    if few: _cap_sleeves(shirt, S, J, sleeve, few)
    return _whole(shirt, 4, 'tshirt')


def trousers(body, length=1.0, rise=0.0, offset=None, **kw):
    """Trousers: from the waist (rise: metres higher) down. length: 1 reaches just above the ankle, 0.5 about the knee (shorts below that)."""
    _skin_of(body, 'trousers'); J = body.joints; H = _height(body); top = J['hips'].z + .02 * H + rise; ankle = J['ankle.L'].z + .02 * H
    least = .25 + .15 * _few_heads(body); most = .18 - .12 * _few_heads(body)
    if not least <= length <= 1.0: raise ValueError(f'trousers: length={length} is not from {least:.2f} (short shorts) to 1 (to the ankle) on this figure')
    if not -.04 * H <= rise <= most * H: raise ValueError(f'trousers: rise={rise} is not from {-.04 * H:.3f} to {most * H:.3f} m on this figure: give a smaller one')
    low = top - (top - ankle) * length

    def where(p, skin):
        p = skin.at(p)
        if skin.share(p, ARM) > .5: return -1.0
        return min(top - p.z, p.z - low)
    return _whole(from_body(body, where, offset if offset is not None else .007 * H * (1 + 2.1 * _few_heads(body)), name=kw.pop('name', 'trousers'), **kw), 3, 'trousers')


def _whole(cloth, openings, what):
    if cloth['openings'] != openings:
        n = cloth['openings']; me = cloth.data; bpy.data.objects.remove(cloth); bpy.data.meshes.remove(me)
        raise ValueError(f'{what}: the cloth came out with {n} openings in place of {openings} (holes, or parts of the body it cannot tell apart): give a smaller length, sleeve or offset')
    return cloth


# ------------------------------------------------------------------ the test in poses
def _both(bone, angles):
    """A turn for the left bone, mirrored for the right."""
    x, y, z = angles; return {bone + '.L': (x, y, z), bone + '.R': (x, -y, -z)}


# Degrees about the world's axes at rest, as motion.pose takes them; the figure faces -Y. The four that the garments must hold.
POSES = {'arms up': {**_both('upper arm', (0, -120, 0)), **_both('clavicle', (0, -22, 0))},
         'deep sit': {**_both('thigh', (-95, 0, 0)), **_both('shin', (105, 0, 0)), 'spine': (12, 0, 0), 'chest': (8, 0, 0), **_both('upper arm', (-30, 0, 0))},
         'stride': {'thigh.L': (-35, 0, 0), 'shin.L': (10, 0, 0), 'thigh.R': (22, 0, 0), 'shin.R': (35, 0, 0), 'upper arm.L': (22, 0, 0), 'upper arm.R': (-28, 0, 0), 'forearm.R': (-25, 0, 0)},
         'twist': {'spine': (0, 0, 16), 'chest': (0, 0, 18), 'neck': (0, 0, -10), 'upper arm.L': (-20, 0, 25), 'upper arm.R': (20, 0, 25)}}


def poses_of(body):
    """POSES, with the deep sit only as deep as this body's thighs allow: on a figure of few heads they meet the belly long before a grown
    person's do (2.5 heads: 62° at the hip in place of 95°; deeper, the shirt is folded between the two)."""
    k = 1 - .35 * _few_heads(body) if hasattr(body, 'head_size') else 1.0
    return {**POSES, 'deep sit': {n: tuple(a * k for a in e) if n.split('.')[0] in ('thigh', 'shin') else e for n, e in POSES['deep sit'].items()}}


class _Posed:
    """Put the rig in poses for a while, and give everything back as it was. A pose is {bone: degrees} or a frame number of the scene's clips."""
    def __init__(self, rig): self.rig = rig

    def __enter__(self):
        sc = bpy.context.scene; ad = self.rig.animation_data
        self.frame = (sc.frame_current, sc.frame_subframe); self.was = {b.name: (b.rotation_mode, b.rotation_quaternion.copy(), b.rotation_euler.copy(), b.location.copy(), b.scale.copy()) for b in self.rig.pose.bones}
        self.anim = (ad.action, ad.action_slot, ad.use_nla) if ad else None
        self.still = self.rig.data.pose_position; self.held = [c for b in self.rig.pose.bones if 'half_turn' not in b.bone for c in b.constraints if not c.mute]      # a half-turn bone follows in every pose
        return self

    def set(self, pose):
        ad = self.rig.animation_data; self.rig.data.pose_position = 'POSE'
        for c in self.held: c.mute = isinstance(pose, dict)      # IK would put the bones back where it wants them, and the test would not see the pose asked for
        if not isinstance(pose, dict):
            if ad and self.anim: ad.action, ad.use_nla = self.anim[0], self.anim[2]; ad.action_slot = self.anim[1] if self.anim[0] else None
            bpy.context.scene.frame_set(int(pose))
        else:
            if ad: ad.action = None; ad.use_nla = False
            missing = [n for n in pose if n not in self.rig.pose.bones and not n.startswith('clavicle')]
            if missing: raise ValueError(f'{self.rig.name} has no bone {", ".join(missing)}: give poses= with the names it has')
            for b in self.rig.pose.bones:
                b.location = (0, 0, 0); b.scale = (1, 1, 1); b.rotation_mode = 'QUATERNION'; e = pose.get(b.name, (0, 0, 0))
                rest = b.bone.matrix_local.to_3x3(); q = Euler([math.radians(a) for a in e], 'XYZ').to_matrix()
                b.rotation_quaternion = (rest.inverted() @ q @ rest).to_quaternion()
        bpy.context.view_layer.update()

    def __exit__(self, *_):
        ad = self.rig.animation_data; self.rig.data.pose_position = self.still
        for c in self.held: c.mute = False
        if ad and self.anim:
            ad.action = self.anim[0]; ad.use_nla = self.anim[2]
            if self.anim[0]: ad.action_slot = self.anim[1]
        bpy.context.scene.frame_set(self.frame[0], subframe=self.frame[1])
        for b in self.rig.pose.bones:
            b.rotation_mode, q, e, b.location, b.scale = self.was[b.name]; b.rotation_quaternion = q; b.rotation_euler = e
        bpy.context.view_layer.update()


def _evaluated(obj, dg, rig=None):
    """(points, faces, marks of the edges) as the object stands, in the rig's space (without rig: the world's)."""
    ev = obj.evaluated_get(dg); me = ev.to_mesh(); M = _space(rig, obj) if rig else obj.matrix_world
    P = [M @ v.co for v in me.vertices]; F = [tuple(p.vertices) for p in me.polygons]
    a = me.attributes.get('garment_edge'); marks = [d.value for d in a.data] if a and a.domain == 'POINT' else [0.0] * len(P)
    ev.to_mesh_clear(); return P, F, marks


class _Cloth:
    """All the garments as they stand: one tree for rays, and where their edges are (as lines: the points of a rim lie centimetres apart)."""
    def __init__(self, objects, dg, rig=None):
        P, F, edge, self.of = [], [], [], []
        for k, o in enumerate(objects):
            p, f, marks = _evaluated(o, dg, rig); n = len(P); F += [tuple(i + n for i in x) for x in f]; P += p; self.of += [k] * len(f)
            for a, b in {(min(a, b), max(a, b)) for x in f for a, b in zip(x, x[1:] + x[:1]) if marks[a] > .99 and marks[b] > .99}:
                steps = int((p[a] - p[b]).length / EVERY) + 1; edge += [p[a].lerp(p[b], k / steps) for k in range(steps + 1)]
        self.tree = BVHTree.FromPolygons(P, F); self.edge = KDTree(max(len(edge), 1))
        for i, q in enumerate(edge or [Vector((1e9, 0, 0))]): self.edge.insert(q, i)
        self.edge.balance()

    def over(self, p, n, reach):
        """Is there cloth above this piece of skin, facing away from it? The number of the garment, or None."""
        start = p + n * 2e-5
        for _ in range(4):
            hit, normal, face, far = self.tree.ray_cast(start, n, reach)
            if hit is None: return None
            if abs(normal.dot(n)) > .2 and (hit - p).length <= reach: return self.of[face]
            start = hit + n * 2e-5
        return None

    def outside(self, p, n, reach):
        """Is this skin on the inner side of cloth that stands further off than it is looked for? Skin that only faces cloth from outside is not."""
        hit, normal, _, _ = self.tree.ray_cast(p + n * 2e-5, n, reach)
        return hit is not None and normal.dot(n) > .6

    def under(self, p, n, reach):
        """The cloth that this piece of skin stands out of: (depth, the place, the garment) or None. Its outer side faces the same way as the skin."""
        start = p
        for _ in range(4):
            hit, normal, face, far = self.tree.ray_cast(start, -n, reach)
            if hit is None: return None
            if normal.dot(n) > .3: return ((p - hit).length, hit, self.of[face]) if (p - hit).length <= reach else None
            start = hit - n * 2e-5
        return None


def _triangles(P, F, step):
    """The skin cut into pieces no wider than step: [(face, three points, their weights, area)], from which every pose is sampled alike. The
    faces are cut into triangles once, at rest, so that the drawn surface and the sampled one are the same."""
    out = []
    for k, f in enumerate(F):
        for j in range(1, len(f) - 1):
            t = (f[0], f[j], f[j + 1]); a, b, c = (P[i] for i in t); n = max(1, math.ceil(max((a - b).length, (b - c).length, (c - a).length) / step))
            area = (b - a).cross(c - a).length / 2 / n ** 2
            for i in range(n):
                for m in range(n - i):
                    for u, v in [((i + 1 / 3) / n, (m + 1 / 3) / n)] + ([((i + 2 / 3) / n, (m + 2 / 3) / n)] if m < n - i - 1 else []):
                        out.append((k, t, (1 - u - v, u, v), area))
    return out


def _flesh(P, cut):
    """The skin as the surface the samples lie on: the same triangles."""
    return BVHTree.FromPolygons(P, list(dict.fromkeys(t for _, t, _, _ in cut)))


def _clear(flesh, p, d, reach):
    """How far from this piece of skin along d cloth can belong to it: to `reach`, or to the next skin. Cloth past a gap and another limb
    (a shirt's side as seen from an arm) covers that limb's neighbour, not this skin."""
    hit = flesh.ray_cast(p + d * 5e-4, d, reach)
    return reach if hit[0] is None else hit[3] + 5e-4


def _samples(P, cut):
    """[(point, normal, area, face, corners)] of the pieces as the points stand now."""
    N = {}; out = []
    for k, t, w, area in cut:
        if t not in N: a, b, c = (P[i] for i in t); N[t] = (b - a).cross(c - a).normalized()
        out.append((P[t[0]] * w[0] + P[t[1]] * w[1] + P[t[2]] * w[2], N[t], area, k, t))
    return out


def _buried(tree, p, n, room=0.0):
    """Is this piece of skin inside the rest of the body (a thigh folded into a belly), or pressed against other skin with less than `room`
    between them, where two layers of cloth cannot both lie? No cloth can be held to that."""
    if room and tree.ray_cast(p + n * 5e-4, n, room)[0] is not None: return True
    inside = 0
    for d in (n, Vector((.31, -.52, .79)).normalized(), Vector((-.67, .21, -.71)).normalized()):
        o = p + n * 5e-4; k = 0
        while k < 12:
            hit = tree.ray_cast(o, d)[0]
            if hit is None: break
            k += 1; o = hit + d * 1e-5
        inside += k % 2
    return inside >= 2


def _reach(H, cloth=None):
    """How far over the skin cloth counts as covering it, how deep under it as shown through, and the width of an edge. A garment that stands
    further off (a large offset, and what let_out added) is looked for as far as it stands."""
    grown = max((c.get('offset', 0.0) for c in cloth), default=0.0) if cloth else 0.0
    return max(.03 * H, 2.5 * grown) + H / 25, max(.025 * H, 1.2 * grown), .006 * H      # H / 25: as far as let_out may move it, before and after


EVERY = .002       # metres between the points that stand for a garment's edge
FLOOR = .6e-4      # square metres of skin that may show on a figure of 1.7 m before it is a fault (house: under a square centimetre is a sliver at an edge)
CROSSED = 4        # pairs of faces: how many more may cross after let_out than before (a hem's turn under)
STRETCH = 3.0      # times: how long let_out may draw out an edge of the cloth before it counts as ruined
JUDGED = .9        # the share of the skin under a garment that must be looked at before the test may call it clean


def _list(garments): return [garments] if isinstance(garments, bpy.types.Object) else list(garments)


def _innermost_first(garments):
    """Garments in the order they are worn: by how far each stands off the skin, equal ones as given."""
    return sorted(_list(garments), key=lambda c: c.get('offset', 0.0))


def _poses(body, poses):
    """One reading of poses= for everything that takes it: None, {name: {bone: degrees}}, or frame numbers of the current clip."""
    if poses is None: return {'rest': {}, **poses_of(body)}
    if not isinstance(poses, dict):
        frames = list(poses); ad = _rig(_mesh(body)).animation_data
        if not frames: raise ValueError(f'poses={poses!r} names no frame (a range the wrong way round?): nothing would be tried')
        if not ad or not (ad.action or any(t.strips for t in ad.nla_tracks)): raise ValueError('poses= gives frame numbers, but the rig has no clip: the frames would all be the same. Give {name: {bone: degrees}}, or animate the rig first')
        return {f'frame {f}': f for f in frames}
    return {'rest': {}, **poses}


def holes(cloth):
    """What is wrong with a garment's openings, as a list of sentences: none for a sound one. It has as many as it was grown with, and each is
    a rim that the cut made. Read from the mesh as it is shown (a Mask modifier's hole counts)."""
    if 'openings' not in cloth: return []
    masked = any(m.type in ('MASK', 'NODES') and m.show_viewport for m in cloth.modifiers)      # others (Solidify) close or multiply the rims
    ev = cloth.evaluated_get(bpy.context.evaluated_depsgraph_get()) if masked else None; me = ev.to_mesh() if masked else cloth.data
    F = [tuple(p.vertices) for p in me.polygons]; rim = me.attributes.get('garment_rim'); torn = []; loops = _loops(F); out = []
    if rim and len(me.vertices) == len(cloth.data.vertices): torn = [x for x in loops if any(not rim.data[i].value for i in x)]
    if torn:
        at = cloth.matrix_world @ me.vertices[torn[0][0]].co
        out.append(f'{cloth.name} has {len(torn)} holes or torn edges, as at {tuple(round(x, 3) for x in at)}')
    elif len(loops) != cloth['openings']: out.append(f'{cloth.name} has {len(loops)} openings, it was grown with {cloth["openings"]}')
    if ev: ev.to_mesh_clear()
    return out


def _unlined(cloth):
    """A copy of a garment without the strips that turn under at its hems: they face down and back, and mesh_check.layers would read whatever
    lies below a hem as standing out through them."""
    import bmesh
    o = cloth.copy(); o.data = cloth.data.copy(); (cloth.users_collection[0] if cloth.users_collection else bpy.context.scene.collection).objects.link(o)
    band = o.data.attributes.get('garment_band')
    if band:
        own = [d.value for d in band.data]; bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if own[v.index] != v.index], context='VERTS'); bm.to_mesh(o.data); bm.free()
    return o


def clip_test(body, garments, poses=None, floor=None, quiet=False, found=None):
    """Does the skin show through the clothes when the body moves? The rig goes through `poses`: {name: {bone: degrees}} (left out: poses_of(body),
    arms up, deep sit, stride, twist, after the rest pose), or a list of frame numbers of the current clip. Garments innermost first (they are
    put in the order of their offsets). Skin counts as shown where it was under cloth at rest, no cloth is over it now and cloth lies just
    beneath it; skin past a cuff or a collar, skin within a width of a garment's edge, and a belt that sinks into the skin with its outside
    still out, do not. A hole in a garment is a must fix of its own. Returns {'poses': {name: {'area' (m²), 'places': {bone: m²}, 'depth' (m),
    'at', 'edge' (m² let off at edges), 'pressed' (m² let off as pressed against other skin)}}, 'judged': {garment: share of the skin under it
    that was looked at}, 'clean', 'notes'}. Under 90 % judged is never clean."""
    o = _mesh(body); rig = _rig(o); garments = _innermost_first(garments)
    if not garments: raise ValueError('clip_test: no garments')
    poses = _poses(body, poses); bpy.context.view_layer.update()
    H = _size(body); width = .006 * H; graze = .0004 * H / 1.7; over, deep, _ = _reach(H, garments)
    floor = floor if floor is not None else FLOOR * (H / 1.7) ** 2
    strip = [min(c.get('offset', 0.0), 2 * width) + width for c in garments]           # of each garment, from its edges: what counts as under the edge itself
    names = {g.index: g.name for g in o.vertex_groups if g.name in rig.data.bones}
    bone_of = [max(((g.weight, names[g.group]) for g in v.groups if g.group in names), default=(0, '?'))[1] for v in o.data.vertices]
    out = {}; notes = []
    for c in garments:
        if 'openings' not in c: notes.append(note(f'{c.name} could not be checked for holes: it was not grown with from_body', object=c.name))
        for said in holes(c): notes.append(must(f'the cloth is not whole: {said}', 'Grow it again; a hole is not seen by the pose test', object=c.name))
    if len({c.get('offset') for c in garments}) < len(garments):
        notes.append(note(f'two garments stand equally far off the skin: they are taken as worn in the order given ({", ".join(c.name for c in garments)})', 'Give the outer one more offset', object=garments[0].name))
    bare = [_unlined(c) for c in garments] if hasattr(mesh_check, 'layers') and len(garments) > 1 else []
    with _Posed(rig) as posed:
        posed.set({}); dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        P, F, _ = _evaluated(o, dg, rig)
        if len(P) != len(o.data.vertices): raise ValueError(f'clip_test: a modifier on {o.name} changes its points: run this on the skin with only its Armature')
        cut = _triangles(P, F, .025 * H / 1.7); rest = _samples(P, cut); cloth = _Cloth(garments, dg, rig); flesh = _flesh(P, cut)
        alone = [_Cloth([c], dg, rig) for c in garments]; mine = [_reach(H, [c]) for c in garments]
        under, room = [], []; whole = [0.0] * len(garments); looked = [0.0] * len(garments)
        for s in rest:
            p, n = s[0], s[1]
            out_, in_ = _clear(flesh, p, n, max(r[0] for r in mine)), _clear(flesh, p, -n, max(r[1] for r in mine))
            here = [k for k, (c, r) in enumerate(zip(alone, mine)) if c.over(p, n, min(r[0], out_)) is not None or c.under(p, n, min(r[1], in_)) is not None]
            gap = 2 * max((garments[k].get('offset', 0.0) for k in here), default=0.0)       # the room two layers of these garments need
            rim = any(cloth.edge.find(p)[2] < strip[k] for k in here)    # under the very edge: past it in the next step
            under.append(('rim' if rim else True) if here else False); room.append(gap)
            far = [k for k, (c, r) in enumerate(zip(alone, mine)) if k in here or c.outside(p, n, 2 * r[0])]
            if far:
                hidden = _buried(flesh, p, n, gap)
                for k in far:
                    whole[k] += s[2]
                    if k in here and not hidden: looked[k] += s[2]
        judged = {c.name: (looked[k] / whole[k] if whole[k] else 0.0) for k, c in enumerate(garments)}
        for name, pose in poses.items():
            posed.set(pose); dg = bpy.context.evaluated_depsgraph_get(); dg.update()
            P, _, _ = _evaluated(o, dg, rig); cloth = _Cloth(garments, dg, rig); now = _samples(P, cut); places = {}; worst, at = 0.0, None; flesh = _flesh(P, cut)
            edged = pressed = 0.0
            for s, was, gap in zip(now, under, room):
                if not was or cloth.over(s[0], s[1], _clear(flesh, s[0], s[1], over)) is not None: continue
                got = cloth.under(s[0], s[1], _clear(flesh, s[0], -s[1], deep))
                if not got or got[0] < graze: continue
                if _buried(flesh, s[0], s[1], gap): pressed += s[2]; continue
                near_ = cloth.edge.find(got[1])[2]; hem = near_ < strip[got[2]]
                if was == 'rim' or near_ < width:       # let off; where it is the edge itself that lies well under, it is added up to be said (a sunk hem, not a
                    if hem and got[0] > 4 * graze: edged += s[2]          # graze, and not an arm past its cuff resting on the side of the shirt)
                    continue
                bone = bone_of[s[4][0]]; places[bone] = places.get(bone, 0) + s[2]
                if got[0] > worst: worst, at = got[0], tuple(round(x, 3) for x in s[0])
                if found is not None: found.append((name, s, got))
            area = sum(places.values()); out[name] = {'area': area, 'places': places, 'depth': worst, 'at': at, 'edge': edged, 'pressed': pressed, 'through': 0}
            if area > floor:
                big = sorted(places.items(), key=lambda x: -x[1])[:3]
                notes.append(must(f'in {name!r} the skin shows through: {area * 1e4:.1f} cm² (' + ', '.join(f'{n} {a * 1e4:.1f}' for n, a in big) + f'), up to {worst * 1000:.0f} mm, as at {at}', 'Grow the garment with a larger offset, or take the covered skin away (garment.hide_under)', object=garments[0].name))
            if bare:
                layers = mesh_check.layers(bare, quiet=True); out[name]['through'] = sum(x['points'] + x['under'] for x in layers['pairs'])
                for f in layers['notes']:
                    seen, who = f.seen, f.object
                    for twin, c in zip(bare, garments): seen = seen.replace(twin.name, c.name); who = c.name if who == twin.name else who
                    notes.append(finding.Finding(f.severity, f'in {name!r}: {seen}', f.fix, who, 'garment.clip_test'))
    for twin in bare: me = twin.data; bpy.data.objects.remove(twin); bpy.data.meshes.remove(me)
    worst = max(out.values(), key=lambda x: x['edge'], default=None)
    if worst and worst['edge'] > 20 * floor:
        notes.append(should(f'{worst["edge"] * 1e4:.0f} cm² of skin stands out of the cloth within {width * 1000:.0f} mm of an edge and is not counted', 'Look at the cuffs, the waist and the collar: a hem may have sunk into the skin', object=garments[0].name))
    for name, share in judged.items():
        if share < JUDGED: notes.append(should(f'only {share:.0%} of the skin under {name} could be judged, the rest is pressed against other skin or too far from the cloth', 'Look at the pictures, or give the garment less offset', object=name))
    finding.about(notes, check='garment.clip_test')
    if not quiet: finding.show(notes, '  ') if notes else print(f'{o.name}: no skin shows through in {len(poses)} poses')
    return {'poses': out, 'judged': judged, 'clean': not any(f.severity == 'must fix' for f in notes) and all(x >= JUDGED for x in judged.values()), 'notes': notes}


def _back(rig, cloth, i, way):
    """The direction at rest that the pose standing now turns into `way` for point i of a garment: the move to make there."""
    names = {g.index: g.name for g in cloth.vertex_groups if g.name in rig.data.bones}; turn = Matrix(((0, 0, 0),) * 3)
    for g in cloth.data.vertices[i].groups:
        if g.group in names: b = rig.pose.bones[names[g.group]]; turn += (b.matrix @ b.bone.matrix_local.inverted()).to_3x3() * g.weight
    back = (_space(rig, cloth).to_3x3().inverted() @ turn.inverted_safe() @ way)
    return back.normalized() if back.length else Vector()


def wear_over(outer, inner, clearance=None):
    """Keep one garment outside another where both cover the same place: every point of `outer` that lies under `inner`, or closer over it than
    `clearance` (left out: the outer cloth's thickness and a millimetre of a person), moves out along its own normal. The turned-back facing of a
    hem counts as part of its garment. Measured in the rig's own space, as the garments were grown. Returns how many points moved."""
    bpy.context.view_layer.update(); clearance = clearance if clearance is not None else outer.get('thickness', .005) * 1.2
    rig = next((m.object for m in outer.modifiers if m.type == 'ARMATURE' and m.object), None)
    M, W = ((_space(rig, o) if rig else o.matrix_world) for o in (inner, outer))
    P = [M @ v.co for v in inner.data.vertices]; tree = BVHTree.FromPolygons(P, [tuple(p.vertices) for p in inner.data.polygons])
    off = inner.get('offset', .01) + outer.get('offset', .01)     # no deeper under the inner cloth than this can a point of the outer one honestly lie
    reach = 2 * off; N = W.to_3x3(); back = W.inverted(); moved = 0
    normals = [v.normal.copy() for v in outer.data.vertices]; need = {}
    band = [d.value for d in outer.data.attributes['garment_band'].data] if 'garment_band' in outer.data.attributes else range(len(normals))
    for i, (v, n) in enumerate(zip(outer.data.vertices, normals)):
        p = W @ v.co; n = (N @ n).normalized(); top = None; start = p - n * reach
        if abs(n.length) < .5: continue
        for _ in range(6):                                  # the furthest out of the inner cloth along this line, no further than explains itself
            hit, normal, _, _ = tree.ray_cast(start, n, reach * 2 - (start - (p - n * reach)).length)
            if hit is None: break
            if normal.dot(n) > .3 and (hit - p).dot(n) <= off: top = (hit - p).dot(n)
            start = hit + n * 1e-5
        if top is not None and top > -clearance and top + clearance > need.get(band[i], (0.0, None))[0]: need[band[i]] = (top + clearance, n)
    for i, v in enumerate(outer.data.vertices):             # a hem moves as one band, or its thickness is lost
        if band[i] in need: x, n = need[band[i]]; v.co = back @ (W @ v.co + n * x); moved += 1
    outer.data.update()
    return moved


def _stack(garments, few=0.0):
    """Garments given innermost first: each is kept over every one before it, by more on a figure of few heads, whose folds are deeper."""
    for j in range(1, len(garments)):
        for i in range(j): wear_over(garments[j], garments[i], clearance=(1.2 + 1.8 * few) * garments[j].get('thickness', .005))


def _crossings(cloth):
    """How many pairs of faces of a garment run through each other as it lies at rest (faces that share a point are neighbours, not a crossing)."""
    F = [tuple(p.vertices) for p in cloth.data.polygons]; tree = BVHTree.FromPolygons([v.co for v in cloth.data.vertices], F)
    return sum(1 for i, j in tree.overlap(tree) if i < j and not set(F[i]) & set(F[j]))


def let_out(body, garments, poses=None, rounds=8, most=None, quiet=False):
    """Test in a pose, fix at rest: where clip_test finds skin showing, the cloth nearest the place is moved, at rest, the way that becomes outward
    in that pose, by what is missing and a little more, easing off round it, and tried again; a hem moves as one band. Garments innermost first
    (they are put in the order of their offsets). most: no point ends further than this from where it was grown (left out: a twenty-fifth of the
    height). Clothes with nothing to mend are not touched. A try is kept only if no worse than what was given in any of four numbers (skin that
    shows, points of one garment through another, faces of a garment through itself, the longest an edge was drawn out), and only if it leaves
    nothing to mend; otherwise the clothes stay as they were, with a must fix that says what was left: they are too tight to be let out. Returns
    the clip_test of the clothes as they are left, with 'moved': the furthest a point went (m)."""
    o = _mesh(body); rig = _rig(o); garments = _innermost_first(garments); H = _size(body); floor = FLOOR * (H / 1.7) ** 2
    most = most if most is not None else H / 25; was = [[v.co.copy() for v in c.data.vertices] for c in garments]
    unit = [_space(rig, c).to_3x3().col[0].length for c in garments]; rest = _poses(body, poses)
    long0 = [[max((old[a] - old[b]).length, .005 * H / u) for a, b in (e.vertices for e in c.data.edges)] for c, old, u in zip(garments, was, unit)]

    def held():                                               # no further than `most` from where it grew, whatever moved it
        for c, old, u in zip(garments, was, unit):
            for v, p in zip(c.data.vertices, old):
                if (v.co - p).length * u > most: v.co = p + (v.co - p).normalized() * (most / u)
            c.data.update()
    shape = lambda: [[v.co.copy() for v in c.data.vertices] for c in garments]
    def put(old):
        for c, cos in zip(garments, old):
            for v, p in zip(c.data.vertices, cos): v.co = p
            c.data.update()

    def judge(given=None):
        """The shape as it stands, in plain numbers, and what clip_test found of it."""
        found = []; res = clip_test(body, garments, poses, quiet=True, found=found); P = res['poses']
        v = {'skin': {n: x['area'] for n, x in P.items()}, 'edge': {n: x['edge'] for n, x in P.items()}}
        v['through'] = sum(x['through'] for x in P.values()); v['crossed'] = sum(_crossings(c) for c in garments)
        v['stretch'] = max(max((c.data.vertices[a].co - c.data.vertices[b].co).length / long for (a, b), long in zip((e.vertices for e in c.data.edges), longs)) for c, longs in zip(garments, long0))
        grown = {n: max(0.0, x - (given['edge'][n] if given else x)) for n, x in v['edge'].items()}     # an edge it has moved itself counts
        v['shown'] = sum(v['skin'].values()) + sum(grown.values())
        v['left'] = [t for t, bad in ((f'{max(v["skin"].values()) * 1e4:.1f} cm² of skin in the worst pose', max(v['skin'].values()) > floor), (f'{max(v["edge"].values()) * 1e4:.0f} cm² of skin out at the edges', bool(given) and max(v['edge'].values()) > 20 * floor),
                                      (f'{v["through"]} points of one garment through another', bool(given) and v['through'] > given['through']), (f'{v["crossed"]} crossing faces', bool(given) and v['crossed'] > given['crossed'] + CROSSED),
                                      (f'an edge drawn out {v["stretch"]:.1f} times', v['stretch'] > STRETCH)) if bad]
        return v, res, found

    def no_worse(v, w): return v['shown'] <= w['shown'] + floor and v['through'] <= w['through'] and v['crossed'] <= w['crossed'] + CROSSED and v['stretch'] <= STRETCH

    given, res, found = judge()
    if not given['left'] and not given['through'] and res['clean']:
        for c in garments: c['let_out'] = 0.0
        if not quiet: print(f'{o.name}: nothing to let out, the clothes are as they were')
        return {**res, 'moved': 0.0}
    sunk = given['skin'].get('rest', 0.0) > 100 * floor        # skin that shows standing still is not a matter of a pose: nothing to let out
    if sunk: found = []; rounds = -1
    best = (given, shape()); few = _few_heads(body) if hasattr(body, 'head_size') else 0.0
    if not sunk: _stack(garments, few); held()
    now = given
    for turn in range(rounds + 1):                           # every shape on the way is judged, and the best one that is no worse is kept
        now, res, found = judge(given)
        if no_worse(now, given) and (len(now['left']), now['through'], now['shown']) < (len(best[0]['left']), best[0]['through'], best[0]['shown']): best = (now, shape())
        if not found or turn == rounds: break
        need = [{} for _ in garments]
        with _Posed(rig) as posed:
            for name in dict.fromkeys(f[0] for f in found):
                posed.set(rest[name]); dg = bpy.context.evaluated_depsgraph_get(); dg.update()
                for k, c in enumerate(garments):
                    P, _, _ = _evaluated(c, dg, rig); tree = KDTree(len(P)); [tree.insert(p, i) for i, p in enumerate(P)]; tree.balance()
                    n0 = len(c.data.vertices)
                    for _, s, got in (f for f in found if f[0] == name):
                        reach = max(got[0], .012 * H)
                        for p, i, d in tree.find_range(got[1], reach * 2):
                            if i >= n0: continue
                            x = (got[0] + .002 * H) * min(1.0, 2 - d / reach)
                            if x > need[k].get(i, (0, None))[0]: need[k][i] = (x, _back(rig, c, i, s[1]))
        for c, extra, u in zip(garments, need, unit):
            band = [d.value for d in c.data.attributes['garment_band'].data] if 'garment_band' in c.data.attributes else range(len(c.data.vertices))
            move = {}
            for i, (x, way) in extra.items():
                if x > move.get(band[i], (0, None))[0]: move[band[i]] = (x, way)
            for i, v in enumerate(c.data.vertices):
                if band[i] in move: x, way = move[band[i]]; v.co += way * (x / u)
            c.data.update()
        _stack(garments, few); held()
    ok = not best[0]['left'] and best[0] is not given
    put(best[1] if ok else was)
    far = max((v.co - p).length * u for c, old, u in zip(garments, was, unit) for v, p in zip(c.data.vertices, old))
    for c in garments: c['let_out'] = far
    res = clip_test(body, garments, poses, quiet=True)
    if not ok:
        left = now['left'] or best[0]['left']
        res['notes'].append(must(f'too tight to be let out: the clothes are as they were grown; the last try still had {", ".join(left)}', 'Grow them again with a larger offset', object=garments[0].name, check='garment.let_out'))
        res['clean'] = False
    if not quiet:
        print(f'{o.name}: let_out moved points up to {far * 1000:.0f} mm'); finding.show(res['notes'], '  ')
    return {**res, 'moved': far}


def hide_under(body, garments, poses=None, how='delete', depth=None, margin=None):
    """Skin that no pose is meant to show can go: it then cannot poke through, and costs nothing. Covered means: at rest and in every pose the
    cloth is on it (over it, or just under it where it pokes through), further from every garment edge than `margin` (left out: a sixtieth of the
    height, so that nothing is seen up a sleeve). how='delete' takes
    those faces out of the mesh (the file then holds exactly what is seen; a Mask modifier would be left out of a .glb); how='push' keeps every
    face and moves the covered points `depth` under the cloth (3 mm on a figure of 1.7 m). Do it last, after the clothes are grown and tried:
    what is gone can no longer be grown from or tested. Returns {'faces', 'points', 'area' (m²), 'how'}."""
    o = _mesh(body); rig = _rig(o); garments = _list(garments)
    if how not in ('delete', 'push'): raise ValueError(f"hide_under: how is 'delete' or 'push', not {how!r}")
    if o.data.shape_keys: raise ValueError(f'hide_under: {o.name} has shape keys; hide its skin before they are made')
    H = _size(body); over, deep, width = _reach(H, garments); margin = margin if margin is not None else H / 60
    if o.data.users > 1: o.data = o.data.copy()                # a linked duplicate keeps its skin
    poses = {'rest': {}, **_poses(body, poses)}
    covered = None
    with _Posed(rig) as posed:
        for name, pose in poses.items():
            posed.set(pose); dg = bpy.context.evaluated_depsgraph_get(); dg.update()
            P, F, _ = _evaluated(o, dg, rig); cloth = _Cloth(garments, dg, rig); ok = [True] * len(F); N = _normals(P, F)
            if len(F) != len(o.data.polygons): raise ValueError(f'hide_under: a modifier on {o.name} changes its faces')
            def on(q, n):
                """Is cloth on this skin: over it, or (where it pokes through) just under it, away from every edge?"""
                hit = cloth.tree.ray_cast(q + n * 2e-5, n, over)[0]
                if hit is None: got = cloth.under(q, n, deep); hit = got and got[1]
                return hit is not None and cloth.edge.find(hit)[2] > margin
            pts = [on(p, N[i]) for i, p in enumerate(P)]
            for k, f in enumerate(F): ok[k] = all(pts[i] for i in f) and on(sum((P[i] for i in f), Vector()) / len(f), sum((N[i] for i in f), Vector()).normalized())
            covered = ok if covered is None else [a and b for a, b in zip(covered, ok)]
    me = o.data; faces = [k for k, c in enumerate(covered) if c]; area = sum(me.polygons[k].area for k in faces)
    keep = {i for k, p in enumerate(me.polygons) if not covered[k] for i in p.vertices}
    inner = sorted({i for k in faces for i in me.polygons[k].vertices} - keep)
    if how == 'push':
        depth = depth if depth is not None else .003 * H / 1.7; normals = [v.normal.copy() for v in me.vertices]
        unit = _space(rig, o).to_3x3().col[0].length
        for i in inner: me.vertices[i].co -= normals[i] * (depth / unit)
        me.update()
    else:
        import bmesh
        bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[k] for k in faces], context='FACES'); bm.to_mesh(me); bm.free(); me.update()
    return {'faces': len(faces), 'points': len(inner), 'area': area, 'how': how}
