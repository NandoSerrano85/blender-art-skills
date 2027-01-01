"""Clothes that move with a rigged body: grown from its skin, cut along clean edges, hemmed, weighted like the skin beneath, and tried in poses.

    import figure as f, garment as g
    b = f.body(height=1.7, heads=7.5); light = f.retopo(b)              # b.mesh is hidden from now on; `light` is the skin that is seen
    rig = motion.rig('r', light.bones); motion.bind_auto(light.mesh, rig)
    shirt = g.tshirt(light);  legs = g.trousers(light)                    # sized from the body's joints; any place of your own: g.from_body(light, where, offset)
    g.pin(buckle, legs)                                                   # a rigid part: all of it on the one bone that moves the cloth there
    g.clip_test(light, [shirt, legs])                                     # arms up, deep sit, stride, twist: where does the skin show through?
    g.hide_under(light, [shirt, legs])                                    # last: the skin that no pose ever shows is taken out, in the file too

The patch comes from figure.garment (the kit's one way of growing cloth); this file adds the clean cut, the hem, the weights and the tests.
"""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'garment.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Matrix, Vector, Euler
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import figure, finding, mesh_check
from finding import must, note

ARM, LEG = ('upper arm', 'forearm', 'hand', 'thumb', 'index', 'middle', 'ring', 'little'), ('thigh', 'shin', 'foot', 'toe')


def _mesh(body): return getattr(body, 'mesh', body)


def _rig(mesh):
    a = next((m.object for m in mesh.modifiers if m.type == 'ARMATURE' and m.object), None)
    if not a: raise ValueError(f'{mesh.name} is not bound to a rig: bind it first (motion.bind_auto), the clothes take their weights from it')
    return a


def _height(body): return max(max(h.z, t.z) for h, t, _ in body.bones.values())


class _Skin:
    """The rest skin in world numbers: a tree for rays and nearest places, and each point's weights by bone."""
    def __init__(self, body):
        o = _mesh(body); self.rig = _rig(o); me = o.data; M = o.matrix_world; self.co = [M @ v.co for v in me.vertices]
        self.faces = [tuple(p.vertices) for p in me.polygons]; self.tree = BVHTree.FromPolygons(self.co, self.faces)
        names = {g.index: g.name for g in o.vertex_groups if g.name in self.rig.data.bones}
        self.w = [{names[g.group]: g.weight for g in v.groups if g.group in names} for v in me.vertices]
        self.near = KDTree(len(self.co)); [self.near.insert(p, i) for i, p in enumerate(self.co)]; self.near.balance()

    def share(self, p, parts):
        """How much of the skin nearest p belongs to these bones."""
        return sum(w for n, w in self.w[self.near.find(p)[1]].items() if n.split('.')[0].rstrip('0123456789 ') in parts)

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
    for i, (_, p) in at.items(): P[i] = p; val[i] = 0.0


def _rim(F):
    """{point: True} of the open edges, and the edges themselves in the turn of their face."""
    seen = {}
    for f in F:
        for a, c in zip(f, f[1:] + f[:1]): seen[(a, c)] = True
    return [(a, c) for a, c in seen if (c, a) not in seen]


def _normals(P, F):
    N = [Vector() for _ in P]
    for f in F:
        n = Vector()
        for a, c in zip(f, f[1:] + f[:1]): n += P[a].cross(P[c])
        for i in f: N[i] += n
    return [n.normalized() for n in N]


def from_body(body, where, offset, thickness=None, hem='soft', name='garment', material=None, smooth=2, subdivide=0, margin=None, soften=2):
    """A garment grown from a rigged body. where(p, skin) is how far (in metres) the skin at the world point p lies inside the place that is to be
    covered, and under 0 outside it; skin.share(p, ARM) says how much of the skin there belongs to the arms. The cloth edge runs exactly where
    it crosses 0. offset: how far the cloth stands off the skin. thickness (left out: a 300th of the height): the one number the hem is made
    from. hem 'soft' (a round roll), 'hard' (a square edge, creased) or None. The cloth takes the weights of the skin under it, smoothed, and
    the body's rig. Modifiers, in this order: Armature, then Subdivision when subdivide > 0."""
    o = _mesh(body); S = _Skin(body); t = thickness if thickness is not None else _height(body) / 300 if hasattr(body, 'bones') else max(o.dimensions) / 300
    if hem not in (None, 'soft', 'hard'): raise ValueError(f'from_body: hem={hem!r} is not one of soft, hard, None')
    edge = sum((S.co[a] - S.co[b]).length for f in S.faces[:200] for a, b in zip(f, f[1:] + f[:1])) / max(sum(len(f) for f in S.faces[:200]), 1)
    margin = margin if margin is not None else 2.5 * edge
    grown = figure.garment(o, lambda p: where(p, S) > -margin, offset, name=name, thickness=t, smooth=smooth, material=material)
    grown.modifiers.clear(); me = grown.data; M = grown.matrix_world
    P = [M @ v.co for v in me.vertices]; F = [tuple(p.vertices) for p in me.polygons]
    val = [where(p, S) for p in P]; _snap(P, F, val); F = _cut(P, F, val, 'above')
    if not F: raise ValueError(f'{name}: where() is true nowhere on the skin')
    width = 3 * t
    if hem:                                                    # a loop beside the edge, which holds the shape of the hem when the cloth is subdivided
        rim = [i for i, x in enumerate(val) if x == 0.0]
        val = [x - width for x in val]; _snap(P, F, val, .15); F = _cut(P, F, val, 'both')
    used = sorted({i for f in F for i in f}); new = {i: k for k, i in enumerate(used)}; P = [P[i] for i in used]; F = [tuple(new[i] for i in f) for f in F]
    N = _normals(P, F); edges = _rim(F); marks = [0.0] * len(P); creases = {}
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
        walls = [{i: i for i in rim}, *rings]
        for a, b in edges:
            for up, down in zip(walls, walls[1:]): F.append((up[b], up[a], down[a], down[b]))
        hard = walls[:2] if hem == 'hard' else walls[:1]
        for ring in hard:
            for a, b in edges: creases[frozenset((ring[a], ring[b]))] = 1.0 if hem == 'hard' else .5
    else:
        for e in edges:
            for i in e: marks[i] = 1.0
    bpy.data.objects.remove(grown); bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in P], [], F); me.update(); g = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(g)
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
    g['garment'] = True; g['offset'] = offset; g['thickness'] = t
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


def _neck(S, J, H):
    """(the middle of the neck, the radius of the opening round it, the height below which the shirt closes), read off the skin. The column of
    the neck ends where the skin grows wider than one and a half times its width near the top: a chibi's neck joint lies far below that."""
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
    with the arms up its top stands as a spike and the shoulder notches. The whole ring goes with the arm instead, more toward the cuff, and
    the top of the opening comes down toward the arm, so that it does not stand off like a tube."""
    names = {g.index: g.name for g in cloth.vertex_groups}; W = [{names[g.group]: g.weight for g in v.groups} for v in cloth.data.vertices]
    for side in 'LR':
        a = J['shoulder.' + side]; long = (J['elbow.' + side] - a).length; d = (J['elbow.' + side] - a).normalized()
        for v in cloth.data.vertices:
            u = (v.co - a).dot(d) / long
            if v.co.x * a.x <= 0 or u <= 0 or S.share(v.co, ARM) <= .5: continue
            k = min(1.0, u / (.7 * sleeve)); k = few * k * k * (3 - 2 * k); arm = 'upper arm.' + side
            W[v.index] = {n: w * (1 - k) for n, w in W[v.index].items()}; W[v.index][arm] = W[v.index].get(arm, 0) + k
            off = v.co - a - d * (v.co - a).dot(d)
            if off.normalized().z < .2: continue                   # only the top: under the arm the room is needed in a deep sit
            gap = (v.co - S.tree.find_nearest(v.co)[0]).length; near_cuff = min(1.0, max(0.0, (u / sleeve - .45) / .55))
            v.co -= off.normalized() * max(0.0, gap - .3 * cloth['offset']) * near_cuff * few
    cloth.vertex_groups.clear(); _groups(cloth, W); cloth.data.update()


def tshirt(body, sleeve=None, length=0.0, collar=1.0, offset=None, **kw):
    """A T-shirt: down to the top of the hips (length: metres lower), sleeves to `sleeve` of the upper arm (left out: .5, and .8 on a chibi), a round neck (collar: 1 is a close
    crew neck, more is wider). The sizes come from the body's joints."""
    J = body.joints; H = _height(body); S = _Skin(body); hem = J['hips'].z - .03 * H - length
    offset = offset if offset is not None else .016 * H * _roomy(body)
    few = _few_heads(body); sleeve = sleeve if sleeve is not None else .5 + .3 * few
    mid, radius, foot = _neck(S, J, H); radius = radius * collar + offset; top = None
    if few:                                                    # a short neck stands in the shoulders: cloth that climbs it ends in two points beside it
        beside = [p.z for p in S.co if 1.6 * radius < abs(p.x - mid.x) + offset < 2.4 * radius and abs(p.y - mid.y) < .5 * radius]
        if beside: top = max(beside) + offset + .004 * H
    def where(p, skin):
        side = 'L' if p.x > 0 else 'R'; a, d = _along(J, 'shoulder.' + side, 'elbow.' + side, sleeve)
        if skin.share(p, ARM) > .5: return (a - p).dot(d)
        a, b = Vector((p.x - mid.x, p.y - mid.y)).length - radius, foot - p.z; collar_edge = (a + b + math.hypot(a - b, .012 * H)) / 2      # the larger of the two, rounded: no point at the shoulders
        return min(p.z - hem, collar_edge, H if top is None or abs(p.x - mid.x) > 2 * radius else top - p.z)
    shirt = from_body(body, where, offset, name=kw.pop('name', 't-shirt'), **kw)
    if few: _cap_sleeves(shirt, S, J, sleeve, few)
    return shirt


def trousers(body, length=1.0, rise=0.0, offset=None, **kw):
    """Trousers: from the waist (rise: metres higher) down. length: 1 reaches just above the ankle, 0.5 about the knee (shorts below that)."""
    J = body.joints; H = _height(body); top = J['hips'].z + .02 * H + rise; ankle = J['ankle.L'].z + .02 * H
    low = top - (top - ankle) * length - (0 if length >= 1 else 0)

    def where(p, skin):
        if skin.share(p, ARM) > .5: return -1.0
        return min(top - p.z, p.z - low)
    return from_body(body, where, offset if offset is not None else .007 * H * _roomy(body), name=kw.pop('name', 'trousers'), **kw)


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
        self.frame = sc.frame_current; self.was = {b.name: (b.rotation_mode, b.rotation_quaternion.copy(), b.rotation_euler.copy(), b.location.copy(), b.scale.copy()) for b in self.rig.pose.bones}
        self.anim = (ad.action, ad.action_slot, ad.use_nla) if ad else None
        return self

    def set(self, pose):
        ad = self.rig.animation_data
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
        ad = self.rig.animation_data
        if ad and self.anim:
            ad.action = self.anim[0]; ad.use_nla = self.anim[2]
            if self.anim[0]: ad.action_slot = self.anim[1]
        bpy.context.scene.frame_set(self.frame)
        for b in self.rig.pose.bones:
            b.rotation_mode, q, e, b.location, b.scale = self.was[b.name]; b.rotation_quaternion = q; b.rotation_euler = e
        bpy.context.view_layer.update()


def _evaluated(obj, dg):
    ev = obj.evaluated_get(dg); me = ev.to_mesh(); M = obj.matrix_world
    P = [M @ v.co for v in me.vertices]; F = [tuple(p.vertices) for p in me.polygons]
    a = me.attributes.get('garment_edge'); marks = [d.value for d in a.data] if a and a.domain == 'POINT' else [0.0] * len(P)
    ev.to_mesh_clear(); return P, F, marks


class _Cloth:
    """All the garments as they stand: one tree for rays, and where their edges are (as lines: the points of a rim lie centimetres apart)."""
    def __init__(self, objects, dg):
        P, F, edge = [], [], []
        for o in objects:
            p, f, marks = _evaluated(o, dg); n = len(P); F += [tuple(i + n for i in x) for x in f]; P += p
            for a, b in {(min(a, b), max(a, b)) for x in f for a, b in zip(x, x[1:] + x[:1]) if marks[a] > .99 and marks[b] > .99}:
                steps = int((p[a] - p[b]).length / EVERY) + 1; edge += [p[a].lerp(p[b], k / steps) for k in range(steps + 1)]
        self.tree = BVHTree.FromPolygons(P, F); self.edge = KDTree(max(len(edge), 1))
        for i, q in enumerate(edge or [Vector((1e9, 0, 0))]): self.edge.insert(q, i)
        self.edge.balance()

    def over(self, p, n, reach):
        """Is there cloth above this piece of skin, facing away from it?"""
        start = p + n * 2e-5
        for _ in range(4):
            hit, normal, _, far = self.tree.ray_cast(start, n, reach)
            if hit is None: return False
            if abs(normal.dot(n)) > .2: return True
            start = hit + n * 2e-5
        return False

    def under(self, p, n, reach):
        """The cloth that this piece of skin stands out of: (depth, the place) or None. Its outer side faces the same way as the skin."""
        start = p
        for _ in range(4):
            hit, normal, _, far = self.tree.ray_cast(start, -n, reach)
            if hit is None: return None
            if normal.dot(n) > .3: return (p - hit).length, hit
            start = hit - n * 2e-5
        return None


def _samples(P, F):
    """Points of the skin with the area each stands for: every corner and the middle of every triangle."""
    out = []; share = [0.0] * len(P); N = _normals(P, F); tris = []
    for k, f in enumerate(F):
        for j in range(1, len(f) - 1):
            a, b, c = f[0], f[j], f[j + 1]; area = (P[b] - P[a]).cross(P[c] - P[a]).length / 2
            for i in (a, b, c): share[i] += area / 6
            n = (N[a] + N[b] + N[c]).normalized(); out.append(((P[a] + P[b] + P[c]) / 3, n, area / 2, k, (a, b, c)))
    for i, p in enumerate(P):
        if share[i]: out.append((p, N[i], share[i], None, (i,)))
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


def _reach(H): return .03 * H, .025 * H, .006 * H          # how far over the skin cloth counts as covering it, how deep under as shown through, and the width of an edge


def _covered(cloth, s, over):
    """For each sample: is cloth on it, over or (already poked through) just under?"""
    p, n = s[0], s[1]
    return cloth.over(p, n, over)


EVERY = .002       # metres between the points that stand for a garment's edge
FLOOR = .6e-4      # square metres of skin that may show on a figure of 1.7 m before it is a fault (house: under a square centimetre is a sliver at an edge)


def clip_test(body, garments, poses=None, floor=None, quiet=False, found=None):
    """Does the skin show through the clothes when the body moves? The rig goes through `poses`: {name: {bone: degrees}} (left out: poses_of(body),
    arms up, deep sit, stride, twist, after the rest pose), or a list of frame numbers of the current clip. Skin counts as shown where it was under
    cloth at rest, no cloth is over it now and cloth lies just beneath it; skin past a cuff or a collar, skin within a width of a garment's edge,
    and a belt that sinks into the skin with its outside still out, do not. Returns {'poses': {name: {'area' (m²), 'places': {bone: m²}, 'depth'
    (m), 'at'}}, 'clean', 'notes'}. Garments over each other are held to mesh_check.layers too, where this kit has it."""
    o = _mesh(body); rig = _rig(o); garments = [garments] if isinstance(garments, bpy.types.Object) else list(garments)
    if not garments: raise ValueError('clip_test: no garments')
    if poses is None: poses = {'rest': {}, **poses_of(body)}
    elif not isinstance(poses, dict): poses = {f'frame {f}': f for f in poses}
    else: poses = {'rest': {}, **poses}
    H = _height(body) if hasattr(body, 'bones') else max(o.dimensions); over, deep, width = _reach(H); graze = .0004 * H / 1.7
    room = 2 * max(c.get('offset', 0.0) for c in garments)
    floor = floor if floor is not None else FLOOR * (H / 1.7) ** 2
    names = {g.index: g.name for g in o.vertex_groups if g.name in rig.data.bones}
    bone_of = [max(((g.weight, names[g.group]) for g in v.groups if g.group in names), default=(0, '?'))[1] for v in o.data.vertices]
    out = {}; notes = []
    with _Posed(rig) as posed:
        posed.set({}); dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        P, F, _ = _evaluated(o, dg)
        if len(P) != len(o.data.vertices): raise ValueError(f'clip_test: a modifier on {o.name} changes its points: run this on the skin with only its Armature')
        cloth = _Cloth(garments, dg); rest = _samples(P, F)
        under = [cloth.over(s[0], s[1], over) or cloth.under(s[0], s[1], deep) is not None for s in rest]
        for name, pose in poses.items():
            posed.set(pose); dg = bpy.context.evaluated_depsgraph_get(); dg.update()
            P, _, _ = _evaluated(o, dg); cloth = _Cloth(garments, dg); now = _samples(P, F); places = {}; worst, at = 0.0, None; flesh = BVHTree.FromPolygons(P, F)
            for s, was in zip(now, under):
                if not was or cloth.over(s[0], s[1], over): continue
                got = cloth.under(s[0], s[1], deep)
                if not got or got[0] < graze or cloth.edge.find(got[1])[2] < width or _buried(flesh, s[0], s[1], room): continue
                bone = bone_of[s[4][0]]; places[bone] = places.get(bone, 0) + s[2]
                if got[0] > worst: worst, at = got[0], tuple(round(x, 3) for x in s[0])
                if found is not None: found.append((name, s, got))
            area = sum(places.values()); out[name] = {'area': area, 'places': places, 'depth': worst, 'at': at}
            if area > floor:
                big = sorted(places.items(), key=lambda x: -x[1])[:3]
                notes.append(must(f'in {name!r} the skin shows through: {area * 1e4:.1f} cm² (' + ', '.join(f'{n} {a * 1e4:.1f}' for n, a in big) + f'), up to {worst * 1000:.0f} mm, as at {at}', 'Grow the garment with a larger offset, or take the covered skin away (garment.hide_under)', object=garments[0].name))
            if hasattr(mesh_check, 'layers') and len(garments) > 1:
                for f in mesh_check.layers(garments, quiet=True)['notes']: notes.append(finding.Finding(f.severity, f'in {name!r}: {f.seen}', f.fix, f.object, 'garment.clip_test'))
    finding.about(notes, check='garment.clip_test')
    if not quiet: finding.show(notes, '  ') if notes else print(f'{o.name}: no skin shows through in {len(poses)} poses')
    return {'poses': out, 'clean': not any(f.severity == 'must fix' for f in notes), 'notes': notes}


def _back(rig, cloth, i, way):
    """The direction at rest that the pose standing now turns into `way` for point i of a garment: the move to make there."""
    names = {g.index: g.name for g in cloth.vertex_groups if g.name in rig.data.bones}; R = rig.matrix_world; turn = Matrix(((0, 0, 0),) * 3)
    for g in cloth.data.vertices[i].groups:
        if g.group in names: b = rig.pose.bones[names[g.group]]; turn += (R @ b.matrix @ b.bone.matrix_local.inverted() @ R.inverted()).to_3x3() * g.weight
    back = (cloth.matrix_world.to_3x3().inverted() @ turn.inverted_safe() @ way)
    return back.normalized() if back.length else Vector()


def wear_over(outer, inner, clearance=None):
    """Keep one garment outside another where both cover the same place: every point of `outer` that lies under `inner`, or closer over it than
    `clearance` (left out: the outer cloth's thickness and a millimetre of a person), moves out along its own normal. The turned-back facing of a
    hem counts as part of its garment. Returns how many points moved."""
    bpy.context.view_layer.update(); clearance = clearance if clearance is not None else outer.get('thickness', .005) * 1.2
    M = inner.matrix_world; P = [M @ v.co for v in inner.data.vertices]; tree = BVHTree.FromPolygons(P, [tuple(p.vertices) for p in inner.data.polygons])
    reach = 4 * max(inner.get('offset', .01), outer.get('offset', .01)); N = outer.matrix_world.to_3x3(); back = outer.matrix_world.inverted(); moved = 0
    normals = [v.normal.copy() for v in outer.data.vertices]; W = outer.matrix_world
    for v, n in zip(outer.data.vertices, normals):
        p = W @ v.co; n = (N @ n).normalized(); top = None; start = p - n * reach
        if abs(n.length) < .5: continue
        for _ in range(6):                                  # the furthest out of the inner cloth along this line
            hit, normal, _, _ = tree.ray_cast(start, n, reach * 2 - (start - (p - n * reach)).length)
            if hit is None: break
            if normal.dot(n) > .3: top = (hit - p).dot(n)
            start = hit + n * 1e-5
        if top is not None and top > -clearance: v.co = back @ (p + n * (top + clearance)); moved += 1
    outer.data.update()
    return moved


def _stack(garments):
    """Garments given innermost first: each is kept over every one before it."""
    for j in range(1, len(garments)):
        for i in range(j): wear_over(garments[j], garments[i])


def let_out(body, garments, poses=None, rounds=8, most=None, quiet=False):
    """Test in a pose, fix at rest: where clip_test finds skin showing, the cloth nearest the place is moved, at rest, the way that becomes outward
    in that pose, by what is missing and a little more, easing off round it, and tried again. most: never further than this beyond where it was grown (left out: a
    twenty-fifth of the height). Returns the last clip_test."""
    o = _mesh(body); garments = [garments] if isinstance(garments, bpy.types.Object) else list(garments); H = _height(body) if hasattr(body, 'bones') else max(o.dimensions)
    most = most if most is not None else H / 25; given = [[0.0] * len(c.data.vertices) for c in garments]
    for _ in range(rounds):
        found = []; res = clip_test(body, garments, poses, floor=0.0, quiet=True, found=found)
        if not found: break
        need = [{} for _ in garments]; rig = _rig(o)
        rest = {'rest': {}, **(poses_of(body) if poses is None else poses)}
        with _Posed(_rig(o)) as posed:
            for name in dict.fromkeys(f[0] for f in found):
                posed.set(rest[name]); dg = bpy.context.evaluated_depsgraph_get(); dg.update()
                for k, c in enumerate(garments):
                    P, _, _ = _evaluated(c, dg); tree = KDTree(len(P)); [tree.insert(p, i) for i, p in enumerate(P)]; tree.balance()
                    n0 = len(c.data.vertices)
                    for _, s, got in (f for f in found if f[0] == name):
                        reach = max(got[0], .012 * H)
                        for p, i, d in tree.find_range(got[1], reach * 2):
                            if i >= n0: continue
                            x = (got[0] + .002 * H) * min(1.0, 2 - d / reach)
                            if x > need[k].get(i, (0, None))[0]: need[k][i] = (x, _back(rig, c, i, s[1]))
        for c, extra, had in zip(garments, need, given):
            for i, (x, way) in extra.items():
                x = min(x, most - had[i]); had[i] += x; c.data.vertices[i].co += way * x
            c.data.update()
        _stack(garments)
    _stack(garments)
    return clip_test(body, garments, poses, quiet=quiet)


def hide_under(body, garments, poses=None, how='delete', depth=None, margin=None):
    """Skin that no pose is meant to show can go: it then cannot poke through, and costs nothing. Covered means: at rest and in every pose the
    cloth is on it (over it, or just under it where it pokes through), further from every garment edge than `margin` (left out: a sixtieth of the
    height, so that nothing is seen up a sleeve). how='delete' takes
    those faces out of the mesh (the file then holds exactly what is seen; a Mask modifier would be left out of a .glb); how='push' keeps every
    face and moves the covered points `depth` under the cloth (3 mm on a figure of 1.7 m). Do it last, after the clothes are grown and tried:
    what is gone can no longer be grown from or tested. Returns {'faces', 'points', 'area' (m²), 'how'}."""
    o = _mesh(body); rig = _rig(o); garments = [garments] if isinstance(garments, bpy.types.Object) else list(garments)
    if how not in ('delete', 'push'): raise ValueError(f"hide_under: how is 'delete' or 'push', not {how!r}")
    if o.data.shape_keys: raise ValueError(f'hide_under: {o.name} has shape keys; hide its skin before they are made')
    H = _height(body) if hasattr(body, 'bones') else max(o.dimensions); over, deep, width = _reach(H); margin = margin if margin is not None else H / 60
    poses = {'rest': {}, **(poses if poses is not None else poses_of(body))}
    covered = None
    with _Posed(rig) as posed:
        for name, pose in poses.items():
            posed.set(pose); dg = bpy.context.evaluated_depsgraph_get(); dg.update()
            P, F, _ = _evaluated(o, dg); cloth = _Cloth(garments, dg); ok = [True] * len(F); N = _normals(P, F)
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
        for i in inner: me.vertices[i].co -= normals[i] * depth
        me.update()
    else:
        import bmesh
        bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[k] for k in faces], context='FACES'); bm.to_mesh(me); bm.free(); me.update()
    return {'faces': len(faces), 'points': len(inner), 'area': area, 'how': how}
