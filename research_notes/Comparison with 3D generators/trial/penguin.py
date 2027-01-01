"""The penguin of the comparison, built from its input picture with the kit. python3 penguin.py draws a preview. It stands 1 m tall and looks along -Y.
Its shapes are placed by points read off the input picture at 1536 pixels (the helper at() below), so that an outline can be laid over it."""
from kit import *; import bmesh, random, quads, mesh_check
from mathutils import Matrix, noise as N
from mathutils.bvhtree import BVHTree
from nodes import Nodes
GROUPS = {'hat': ((0, -.004, .694), ('hat ', 'pompom'))}      # {what moves as one: (its turning point, how the names of its parts begin)}
LOW = {}                                                    # {part: its light mesh}: tufts and ribs keep their shape in it, so the outline is woolly too


# --- the input picture: 1536 pixels wide, 1414 of them a metre at the plane through the middle; camera 2.18 m away, looking down 5 degrees
S, D, EL, MID = 1 / 1414, 2.18, math.radians(5), 768


def px(n, y=0): return n * S * (D + y) / D                  # n pixels at depth y, in metres


def at(u, v, y):
    """The point of depth y that the picture shows at pixel (u, v)."""
    k = (D + y) / D; return V(((u - MID) * S * k, y, .5 + (((1462 - v) * S - .5) * k - y * math.sin(EL)) / math.cos(EL)))


def proj(q):
    k = (D + q.y) / D; return MID + q.x / (S * k), 1462 - (.5 + ((q.z - .5) * math.cos(EL) + q.y * math.sin(EL)) / k) / S


def strayed(obj, much, seed):
    """A copy of obj with its points moved about, as build.tufts(stray=) did when the owner accepted this penguin (1 January 2027). The kit now holds them on the
    surface and leaves sharp edges alone, which is right for any mesh but moves this one's strands by up to a centimetre."""
    o = obj.copy(); o.data = obj.data.copy(); bpy.context.scene.collection.objects.link(o); rnd = random.Random(seed); bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); moves = []
    for v in bm.verts:
        draw = V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))
        if v.is_boundary or not v.link_edges: continue
        way = draw - v.normal * draw.dot(v.normal); most = much * min(e.calc_length() for e in v.link_edges) / 3
        if way.length: moves.append((v, way * min(1.0, most / way.length)))
    for v, by in moves: v.co += by
    bm.to_mesh(o.data); bm.free(); o.data.update(); return o


def bobble(name, radius, count, length, at, seed, material, fill, jitter=.2):
    """build.pompom(segments=1) as it was when the owner accepted this penguin: the ends are cut less unevenly than the kit cuts them now."""
    k = round(count / 6) + 2; r = radius - length; rnd = random.Random(seed); bm = bmesh.new()
    for i in range(k):
        z = 1 - (2 * i + 1) / k; a = i * math.pi * (3 - math.sqrt(5)); q = V((math.cos(a) * math.sqrt(1 - z * z), math.sin(a) * math.sqrt(1 - z * z), z))
        bm.verts.new((q + V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))) * jitter / math.sqrt(k)).normalized())
    bmesh.ops.convex_hull(bm, input=bm.verts[:]); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.verts.ensure_lookup_table(); bm.verts.index_update()
    verts, faces, half = [v.co.normalized() * r for v in bm.verts], [], {}
    def put(q): verts.append(q.normalized() * r); return len(verts) - 1
    for f in bm.faces:
        v = [x.index for x in f.verts]; c = [x.co for x in f.verts]
        if (c[1] - c[0]).cross(c[2] - c[0]).dot(c[0]) < 0: v.reverse()
        m = put(sum(c, V((0, 0, 0)))); e = [half[key] if (key := tuple(sorted((v[i], v[i - 2])))) in half else half.setdefault(key, put(verts[v[i]] + verts[v[i - 2]])) for i in range(3)]
        faces += [(v[i], e[i], m, e[i - 1]) for i in range(3)]
    bm.free(); ball = b.add(name + ' core', verts, faces)
    def cut(q, root):
        far = radius * (1 - .06 * abs(N.noise(q / radius * 9 + V((seed, 0, 0))))); way = q - root; a = way.length_squared; h = root.dot(way)
        return root + way * ((math.sqrt(max(h * h + a * (far * far - root.length_squared), 0.0)) - h) / a) if a else q
    out = b.tufts(ball, length, fill * radius / r, segments=1, jitter=0.0, seed=seed, name=name, material=material, clear=True, trim=cut, lean=lambda mid: mid.normalized() * 40)
    me = ball.data; bpy.data.objects.remove(ball); bpy.data.meshes.remove(me); out.location = at; return out


def soft(k): k = max(0, min(1, k)); return k * k * (3 - 2 * k)


def along(table, x):
    """Straight lines through a table of (x, y)."""
    if x <= table[0][0]: return table[0][1]
    for (a, p_), (c, q) in zip(table, table[1:]):
        if x <= c: return p_ + (q - p_) * (x - a) / (c - a)
    return table[-1][1]


def inside(poly, u, v):
    """How far (u, v) lies inside a polygon of pixels; outside is negative."""
    best, hit = 1e9, False
    for (a, b_), (c, d) in zip(poly, poly[1:] + poly[:1]):
        e = V((c - a, d - b_)); w = V((u - a, v - b_)); t = max(0, min(1, w.dot(e) / max(e.length_squared, 1e-9))); best = min(best, (w - e * t).length)
        if (b_ > v) != (d > v) and u < a + (v - b_) / (d - b_) * (c - a): hit = not hit
    return best if hit else -best


def paint(o, name, colour):
    """A colour for every point, worked out from the point: eyes and patches are drawn, not sculpted."""
    me = o.data; a = me.color_attributes.new(name, 'FLOAT_COLOR', 'POINT')
    for i, q in enumerate(me.vertices): a.data[i].color = colour(q.co)
    return o


# --- materials
def painted(n, name='paint'): return n.add('Attribute', attribute_name=name).outputs['Color']


def fur(name, length=.006, grain=(60, 60, 14), sheen=.15, rough=.68, deep=.62):
    """Short hair over painted colour: streaks along Z, darker between them."""
    n = Nodes(name); a = n.noise(1, 4, .6, co=n.scaled(*grain)); f = n.noise(1, 3, .6, co=n.scaled(*(g * 3.2 for g in grain))); base = painted(n)
    dim = n.mix(1.0, base, (deep, deep, deep, 1), blend='MULTIPLY'); c = n.mix(n.ramp(a, .58, .38, 0, .6), base, dim); c = n.mix(n.ramp(f, .62, .40, 0, .45), c, dim)
    return n.bsdf(c, rough=n.ramp(f, .3, .7, rough + .08, rough - .08), bump=[(a, length), (f, length * .4)], sheen=sheen, sheen_rough=.45)


def yarn(name, color, deep, reach=.012, rough=.80, grain=600):
    """Wool that is real shape: only the depths between strands are darker, and each strand a little unlike the next."""
    n = Nodes(name); t = n.noise(90, 3); f = n.noise(grain, 3, .7); c = n.mix(n.ramp(t, .38, .68, 0, .45), color, deep); c = n.mix(n.math('MULTIPLY', n.crevices(reach), .45), c, deep)
    return n.bsdf(c, rough=n.ramp(f, .3, .7, rough - .08, rough + .12), bump=[(f, .0008)], sheen=.25, sheen_rough=.45)


def strands(name):
    n = Nodes(name); f = n.noise(600, 3, .7); return n.bsdf(painted(n), rough=n.ramp(f, .3, .7, .62, .82), bump=[(f, .0006)], sheen=.15, sheen_rough=.45)


def beak_skin(name='beak'):
    n = Nodes(name); g = n.noise(500, 2); return n.bsdf(painted(n), rough=.24, bump=[(g, .00008)], sss=.08, sss_scale=.004)


def knit(name, color, deep):
    n = Nodes(name); f, t = n.noise(420, 4, .7), n.noise(14, 3); c = n.mix(n.math('MULTIPLY', n.crevices(.007), .7), color, deep); c = n.mix(n.ramp(f, .45, .72, 0, .30), c, deep)
    return n.bsdf(n.mix(n.ramp(t, .4, .75, 0, .15), c, deep), rough=n.ramp(f, .3, .7, .68, .88), bump=[(f, .0010)], sheen=.25, sheen_rough=.45)


def cloth(name, color, deep, rough=.38):
    """A soft shine with a fine pebbled grain, as on the picture's shirt."""
    n = Nodes(name); g = n.noise(260, 3, .6); m = n.noise(9, 4); c = n.mix(n.ramp(m, .38, .70, 0, .45), color, deep)
    return n.bsdf(c, rough=n.ramp(m, .35, .65, rough * .9, rough * 1.25), bump=[(g, .00045)], sheen=.1, sheen_rough=.5)


# --- shapes
def rings(name, R, n, mat=None, ends=(True, True)):
    """A skin over rings of points: R is (rows, a function (row, angle) -> point). Ends are closed with quads."""
    rows, f_ = R; vs = [f_(k, 2 * math.pi * i / n) for k in range(rows) for i in range(n)]; f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(rows - 1) for i in range(n)]
    lid = lambda k: [(k + i, k + i + 1, k + n - 2 - i, k + n - 1 - i) for i in range(n // 2 - 1)]
    if ends[0]: f += [q[::-1] for q in lid(0)]
    if ends[1]: f += lid((rows - 1) * n)
    o = b.add(name, vs, f, material=mat); return outward(o)


def outward(o):
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(o.data); bm.free(); return o


def fuse(name, objs, voxel, smooth, mat):
    o = join(name, objs); m = o.modifiers.new('f', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = voxel; m.use_smooth_shade = True; s = o.modifiers.new('s', 'SMOOTH'); s.factor = .5; s.iterations = smooth; b.bake(o); o.data.materials.clear(); o.data.materials.append(mat); return o


def woolly(o, strands=True):
    """o is a mesh with tufts: it stays as the light one, and a copy with round strands becomes the part the pictures are baked from. Without strands the copy is
    left as it is: a round one is slimmer than thin points, and one ray in a hundred would miss it."""
    if strands: return light(b.round_tufts(o), o)
    high = o.copy(); high.data = o.data.copy(); bpy.context.scene.collection.objects.link(high); return light(high, o)


def with_copy(o, low):
    """o with a copy of the light mesh in it: the bake finds the ends of the strands that the outline is made of."""
    c = low.copy(); c.data = low.data.copy(); bpy.context.scene.collection.objects.link(c); name = o.name; o = join(name, [o, c]); return o


def hard(o, over=28):
    """Edges that fold by more than `over` degrees are lips and rims that the light mesh has on purpose."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); bm.edges.ensure_lookup_table(); sharp = [1.0 if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(over) else 0.0 for e in bm.edges]; bm.free()
    o.data.attributes.new('crease_edge', 'FLOAT', 'EDGE').data.foreach_set('value', sharp)


def light(high, low): name = low.name; low.name = name + ' light'; high.name = name; LOW[name] = low; low.hide_render = True; low.hide_set(True); return high


def mirrored(o, name):
    m = o.copy(); m.data = o.data.copy(); m.name = name; bpy.context.scene.collection.objects.link(m); m.data.transform(Matrix.Scale(-1, 4, (1, 0, 0))); m.data.flip_normals(); return m


def centred(o):
    """Turning point in the middle of the part, for it and for its light mesh."""
    mid = sum((V(c) for c in o.bound_box), V()) / 8
    for x in (o, LOW.get(o.name)):
        if x: x.data.transform(Matrix.Translation(-mid)); x.matrix_world = x.matrix_world @ Matrix.Translation(mid)


def model():
    random.seed(4); LOW.clear(); P = []
    green = cloth('green scarf', '#62b52e', '#428a1e', .55)
    head, skin, eyes_ = head_(); P.append(head); P += eyes_ + beak(skin) + hat(skin); P += clothes(green); P += limbs()
    bpy.context.view_layer.update()
    for o in P: b.bake(o); (centred(o) if o is not head else None)
    for o in LOW.values(): o.hide_render = True; o.hide_set(True)
    bpy.context.view_layer.update(); part = {o.name: o for o in P}
    for o in (part['trousers'], LOW['trousers']): print('tucked %s: %d points, up to %.1f mm out' % (o.name, *(lambda r: (r[0], 1000 * r[1]))(tuck(o, part['shirt']))))
    mesh_check.untangle(LOW['trousers'].data); return P                      # the drawn-in points crossed four triangles of the light one


# --- head and face
EYE = (112, 496, 31, 40)                                    # pixels: from the middle, height, half width, half height
# the white of one side of the face, and the grey round the beak: pixels of the right half, mirrored
WHITE = [(768, 632), (800, 622), (850, 592), (842, 545), (828, 500), (826, 462), (846, 420), (892, 392), (940, 408), (972, 465), (990, 545), (978, 620), (935, 672), (860, 715), (768, 728)]
GREY = [(768, 470), (800, 500), (828, 545), (862, 588), (835, 610), (768, 615)]


def on_skin(skin, u, v):
    """Where the picture's pixel (u, v) meets the head, and the way the head faces there."""
    y = -.15
    for _ in range(3):
        q = at(u, v, y); hit, n, _, _ = skin.ray_cast(V((q.x, -1, q.z)), V((0, 1, 0))); y = hit.y
    return hit, n


def frame(n):
    d = (n + V((0, -1.1, 0))).normalized(); u = d.orthogonal() if abs(d.z) > .9 else V((0, 0, 1)).cross(d).normalized()
    if u.x < 0: u = -u
    return u, d.cross(u) if d.cross(u).z > 0 else -d.cross(u), d


def head_():
    black = fur('head feathers', .0011, (75, 75, 20), sheen=.08, rough=.55, deep=.80)
    balls = [(at(768, 476, -.008), (px(216), px(214), px(232))), (at(735, 560, -.03), (px(182), px(180), px(150))), (at(801, 560, -.03), (px(182), px(180), px(150))), (at(768, 612, -.022), (px(176), px(172), px(112)))]
    head = b.blob('head', balls, voxel=.0045, smooth=30, material=black); me = head.data
    tree = lambda: BVHTree.FromPolygons([v.co for v in me.vertices], [q.vertices for q in me.polygons]); skin = tree(); sockets = []
    for s in (-1, 1):
        c, n = on_skin(skin, MID + s * EYE[0], EYE[1]); sockets.append((s, c, frame(n)))
    normals = [v.normal.copy() for v in me.vertices]
    for v, nm in zip(me.vertices, normals):                  # a shallow hollow for each eye, so that it sits in the head and not on it
        for s, c, (u, w, d) in sockets:
            r = v.co - c; q = math.hypot(r.dot(u) / px(EYE[2]), r.dot(w) / px(EYE[3]))
            if q < 1.5 and abs(r.dot(d)) < .04: v.co -= d * .0075 * soft((1.5 - q) / .5)

    def colour(q):
        u, v = proj(q); m = MID + abs(u - MID); front = soft((-q.y - .03) / .035); wob = N.noise(q * 190) * 5
        white = soft((inside(WHITE, m, v) + wob) / 8 + .5) * front; grey = soft((inside(GREY, m, v) + wob * 3) / 34 + .35) * front
        black_ = V((.0075, .0078, .0095)); c = black_.lerp(V((.115, .117, .125)), grey * .8); c = c.lerp(V((1.0, .99, .975)), white); return (*c, 1)
    paint(head, 'paint', colour); return head, tree(), eyes(sockets)


def eyes(sockets):
    m = Nodes('eye'); mat = m.bsdf(painted(m), rough=.06); lid = p.plastic('eyelid', '#131316', rough=.45); rim = p.plastic('lower lid', '#3c3c44', rough=.5); out = []
    rx, rz = px(EYE[2], -.15), px(EYE[3], -.15)
    def colour_of(c, u, w, s):
        def colour(q):
            r = q - c; a, z = r.dot(u) / rx, r.dot(w) / rz; q_ = math.hypot(a, z); ink = V((.004, .004, .006))
            col = ink                                                                                 # the dark line round the eye
            if q_ < .82: col = V((.30, .36, .42)).lerp(V((.62, .66, .70)), soft((-z - .35) / .3)) if z < .25 else V((.07, .09, .12))      # white and grey-blue below, dark above
            d = math.hypot(a + s * .05, (z - .10) * 1.15)
            if d < .78: col = V((.06, .11, .16)).lerp(V((.16, .27, .36)), soft((-z) / .45))       # iris
            if d < .62: col = ink                                                                      # pupil
            for x_, z_, r_ in ((-.30, .36, .21), (.24, -.22, .09)): col = col.lerp(V((1, 1, 1)), soft((r_ - math.hypot(a - x_, (z - z_) * 1.2)) / .05 + .5))
            return (*col, 1)
        return colour
    for s, c, (u, w, d) in sockets:
        k = 'L' if s > 0 else 'R'; base = c - d * .0072
        def cap(name, rows, n):
            o = rings(name, (rows, lambda i, a: (lambda f: base + u * rx * f * math.cos(a) + w * rz * f * math.sin(a) + d * .0105 * math.sqrt(max(0, 1 - .93 * f * f)))(1 - i / (rows - .6))), n, mat=mat, ends=(False, True))
            return o
        hi = paint(cap('h', 40, 96), 'paint', colour_of(base, u, w, s)); lo = cap('eye.' + k, 7, 24); out.append(light(hi, lo)); hi.name = lo.name.removesuffix(' light')
        def arc(name, lo_, hi_, grow, thick, off, mt):
            A = [math.radians(lo_ + (hi_ - lo_) * i / 12) for i in range(13)]; pts = [base + u * rx * grow * math.cos(a) + w * rz * grow * math.sin(a) + d * off for a in A]
            radii = [thick * (.25 + .75 * math.sin(math.pi * i / 12) ** .7) for i in range(13)]
            hi = b.tube('h', pts, radii, segments=14, steps=3, material=mt); lo = b.tube(name + '.' + k, pts, radii, segments=8, steps=1, material=mt); name_ = lo.name; light(hi, lo); hi.name = name_; return hi
        out.append(arc('eyelid', 12, 172, 1.08, .0056, .0076, lid) if s > 0 else arc('eyelid', 8, 168, 1.08, .0056, .0076, lid))
        out.append(arc('lower lid', 196, 344, 1.04, .0022, .0070, rim))
    return out


def beak(skin):
    orange = beak_skin(); inner = beak_skin('mouth')
    hit, _ = on_skin(skin, 768, 572); yb = hit.y
    # along the beak, from inside the head (below 0) to its tip: half width, top, corner of the lip, middle of the lip (pixels), and how far it stands out
    U = [(-.5, 78, 522, 570, 576), (0, 86, 518, 577, 585), (.3, 62, 531, 582, 590), (.6, 38, 548, 588, 595), (.85, 20, 568, 594, 599), (1, 5, 592, 598, 601)]
    L = [(-.5, 80, 582, 640), (0, 87, 579, 635), (.3, 67, 589, 636), (.6, 50, 598, 634), (.85, 34, 606, 631), (1, 18, 615, 627)]
    def upper(k, a):
        t, w, top, corner, mid = U[k]; c, s = math.cos(a), math.sin(a); x = w * math.copysign(abs(c), c); lip = mid + (corner - mid) * (x / w) ** 2
        v = lip - (lip - top) * (1 - abs(c)) ** 1.08 if s >= 0 else lip - 5 * s      # straight sides that meet in a point: a diamond
        return at(MID + x, v, yb - .074 * t - .016 * (1 - abs(c)) * (1 - max(0, t) * .6) * max(0, s))      # and a ridge along the top
    def lower(k, a):
        t, w, corner, deep = L[k]; c, s = math.cos(a), math.sin(a); x = w * c; q = (x / w) ** 2; top = min(corner + 30 * (1 - q) ** 1.0 * (1 - max(0, t) * .35), deep - 12)
        v = top - (top - corner) * 0 + (deep - top) * (-s) if s < 0 else top + 2 * s
        return at(MID + x, v, yb - .010 - .050 * t)
    out = []
    for name, f_, rows in (('beak upper', upper, len(U)), ('beak lower', lower, len(L))):
        o = rings(name, (rows, f_), 36, mat=orange); o.name = name + ' fine'; low = o.copy(); low.data = o.data.copy(); bpy.context.scene.collection.objects.link(low); low.name = name + ' grid'; hard(o, 24) if name == 'beak upper' else None; b.subdivide(o, 3 if name == 'beak upper' else 2, 3 if name == 'beak upper' else 2); b.bake(o)
        def colour(q, upper_=name == 'beak upper'):
            u, v = proj(q); ridge = soft(1 - abs(u - MID) / 36) * (soft((600 - v) / 60) if upper_ else .35); lip = soft((v - 572) / 22) if upper_ else .65
            return (*V((.93, .22, .004)).lerp(V((1.0, .55, .03)), ridge).lerp(V((.55, .055, .004)), lip * (1 - ridge * .5)), 1)
        paint(o, 'paint', colour)
        if name == 'beak upper':                               # nostrils: two small dark hollows, drawn
            me = o.data
            for i, v in enumerate(me.vertices):
                u, w = proj(v.co); k_ = soft((1.5 - math.hypot((abs(u - MID) - 31) / 7, (w - 549) / 4.5)) / .8)
                if k_: me.color_attributes['paint'].data[i].color = tuple(c * (1 - k_) + d * k_ for c, d in zip(me.color_attributes['paint'].data[i].color, (.05, .012, .004, 1)))
        paint(low, 'paint', colour); out.append(o); low.name = name; hard(low); light(o, low)
    mouth = b.blob('mouth', [(at(768, 603, yb - .008), (px(54), .022, px(19))), (at(724, 591, yb + .003), (px(34), .016, px(9))), (at(812, 591, yb + .003), (px(34), .016, px(9))), (at(768, 619, yb - .016), (px(28), .016, px(6)))], voxel=.0025, smooth=3, material=inner)
    low = at(768, 606, yb).z
    paint(mouth, 'paint', lambda q: (*V((.042, .004, .006)).lerp(V((.42, .075, .06)), soft((low - q.z) / .006)), 1)); LOW[mouth.name] = quads.remesh(mouth, 300, sharp=False, quiet=True); paint(LOW[mouth.name], 'paint', lambda q: (.2, .03, .03, 1)); LOW[mouth.name].name = 'mouth light'; out.append(mouth)
    return out


def hat(skin):
    gold = knit('yellow wool', '#f4d531', '#a8861a'); blue = knit('blue wool', '#2c87c4', '#12456e'); bob = strands('pompom wool'); ribs = 84
    axis = V((0, -.008, 0))
    def head_r(a, z):
        hit = skin.ray_cast(V((axis.x, axis.y, z)), V((math.cos(a), math.sin(a), 0)))[0]
        return (hit - V((axis.x, axis.y, z))).length if hit else 0.0
    def dome(z): return .166 * max(0, 1 - (max(0, z - .725) / .226) ** 2) ** .58      # the hat's own roundness, where the head is narrower than it
    def heights(a):
        c, front = abs(math.cos(a)), math.sin(a) <= 0; y = axis.y + .165 * math.sin(a)
        lo = along([(0, 364), (.56, 397), (.79, 456), (.95, 528), (1, 550)] if front else [(0, 532), (.7, 540), (1, 550)], c)
        hi = along([(0, 250), (.56, 283), (.79, 328), (.95, 396), (1, 418)] if front else [(0, 412), (.7, 414), (1, 418)], c)
        return at(MID, lo, y).z, at(MID, hi, y).z
    def band_r(a, z): return max(head_r(a, z) + .003, dome(z))
    N_ = 240; Z = [heights(2 * math.pi * i / N_) for i in range(N_)]
    def smooth_of(a, k):                                    # heights and radius, evened out round the head: ray casts on a remeshed skin are rough
        i = a / (2 * math.pi) * N_; return sum(Z[int(i + d) % N_][k] for d in range(-11, 12)) / 23
    def radius(a, z): return max(head_r(a, z) + .002, min(sum(band_r(a + d * .11, z) for d in range(-3, 4)) / 7, .172 - .016 * abs(math.cos(a)) ** 2))      # even all round: the head's cheeks do not show through as waves
    def surf(name, prof, n, deep, mat, ends):
        pw = .6 if n > ribs * 2 else 1.0
        def f_(k, a):
            z, r = prof(k, a); g = 1 + deep * (abs(math.cos(ribs * a / 2)) ** pw - .6) * soft((r - .025) / .06); return V((axis.x + r * g * math.cos(a), axis.y + r * g * math.sin(a), z))
        return rings(name, (len(prof.rows), f_), n, mat=mat, ends=ends)
    def brim(rows):
        def prof(k, a):
            t, off = rows[k]; lo, hi = smooth_of(a, 0), smooth_of(a, 1); z = lo + (hi - lo) * t; side = abs(math.cos(a)) ** 4
            low_r = radius(a, z); return z, low_r + (min(low_r, radius(a, hi) + .006) - low_r) * side * .5 + off * (1 - .22 * side)
        prof.rows = rows; return prof
    B = [(.06, -.002), (.0, .009), (.03, .017), (.12, .023), (.35, .025), (.6, .024), (.82, .021), (.94, .016), (1.0, .009), (.96, .002)]
    apex = .950
    def crown(rows):
        def prof(k, a):
            t, off = rows[k]; z0 = smooth_of(a, 1) - .012; z = z0 + (apex - z0) * math.sin(t * math.pi / 2); r0 = radius(a, z0)
            r = max(dome(z) * (1 - t * .1), .0) if t > 0 else r0; return z, max(.012, r0 * (1 - soft(t * 3)) + r * soft(t * 3)) + off * (1 - t)
        prof.rows = rows; return prof
    C = [(0, .006), (.08, .0075), (.16, .0085), (.25, .009), (.34, .0085), (.43, .008), (.52, .0075), (.61, .007), (.70, .006), (.79, .005), (.87, .004), (.94, .002), (1.0, 0)]
    out = []
    for name, prof, mat, deep, ends in (('hat brim', brim(B), gold, .034, (False, False)), ('hat crown', crown(C), blue, .034, (False, True))):
        hi = surf('h', prof, ribs * 8, deep, mat, ends); lo = surf(name, prof, ribs * 2, deep * .45, mat, ends); out.append(light(hi, lo)); hi.name = name
    centre = at(776, 184, .040); R = px(134, .040)
    pom = bobble('pompom', R, count=700, length=R * .74, at=centre, fill=.36, seed=3, material=bob); bpy.context.view_layer.update()
    b.bake(pom); pom.data.transform(pom.matrix_world); pom.matrix_world = Matrix()
    def tips(q):                                              # the cut ends catch the light, deep in the ball it is dark; no two strands quite alike
        t = soft(((q - centre).length / R - .5) / .5); way = (q - centre).normalized(); n_ = N.noise(way * 22); m_ = N.noise(way * 55)
        return (*V((.002, .014, .065)).lerp(V((.016, .16, .47)), t).lerp(V((.16, .45, .78)), max(0, n_ * 1.7) * t).lerp(V((.003, .04, .17)), max(0, -m_ * 1.8)), 1)
    paint(pom, 'paint', tips); out.append(woolly(pom)); return out


# --- clothes
def clothes(green):
    shirt = cloth('blue shirt', '#22abcc', '#1588a8', .34)
    # the body, pear shaped: (height in the picture, half width in pixels, half depth in metres)
    B = [(1178, 220, .150), (1186, 232, .160), (1176, 240, .166), (1140, 236, .166), (1090, 228, .164), (1030, 216, .158), (960, 204, .148), (890, 196, .138), (830, 188, .128), (790, 170, .114), (750, 132, .098), (722, 100, .084), (708, 66, .06)]
    yc = -.040
    body = rings('b', (len(B), lambda k, a: V((px(B[k][1], yc) * math.cos(a), yc + B[k][2] * math.sin(a), at(MID, B[k][0], yc).z + .010 * max(0, -math.sin(a)) * (k < 4)))), 96, mat=shirt); sl = []; ends = {}; cuffs = []
    for s in (1, -1):
        path = [at(MID + s * 148, 792, -.045), at(MID + s * 196, 830, -.045), at(MID + s * 232, 878, -.043), at(MID + s * 256, 916, -.041)]
        sl.append(b.tube('s', path, [.050, .048, .046, .0445], segments=40, material=shirt)); way = (path[-1] - path[-2]).normalized(); ends[s] = (path[-1], way); u = way.cross(V((0, 1, 0))).normalized(); w = way.cross(u)
        cuffs.append(b.tube('cuff.' + 'LR'[s < 0], [path[-1] + (u * math.cos(t) + w * math.sin(t)) * .0436 - way * .004 for t in [2 * math.pi * i / 32 for i in range(32)]], [.0062] * 32, segments=10, steps=1, closed=True, material=shirt))
    sh = fuse('shirt', [body] + sl, .0040, 5, shirt)
    hem_z = at(MID, 1150, yc).z
    for v, nrm in zip(sh.data.vertices, [v.normal.copy() for v in sh.data.vertices]):      # read first: every change of a point makes Blender work all normals out again
        c = v.co.copy(); s = 1 if c.x > 0 else -1; e, way = ends[s]; t = (c - e).dot(way); r = (c - e - way * t).length; arm = soft((abs(c.x) - .150) / .02) * (r < .064) * (t > -.06)
        pit = math.exp(-((abs(c.x) - .135) ** 2 + (c.z - .345) ** 2) / .0042)
        hem = math.exp(-((c.z - hem_z) / .0026) ** 2) * (1 - arm) * (abs(c.x) < .17) + math.exp(-((t + .018) / .0026) ** 2) * arm
        seam_x = px(along([(790, 140), (830, 166), (900, 160), (960, 140)], proj(c)[1]), yc)
        seam = math.exp(-((abs(c.x) - seam_x) / .0030) ** 2) * soft((c.z - .33) / .02) * (c.y < yc) * (r < .2)
        crease = math.sin((c.z - abs(c.x) * .85) * 88 + 3 * N.noise(c * 9)) * .0040 * pit
        soft_folds = N.fractal(V((c.x * 13, c.y * 13, c.z * 7)), 1, 2, 3) * .0042 + math.sin((c.z + abs(c.x) * .5) * 95 + 4 * N.noise(c * 6)) * .0016 * math.exp(-((c.z - .30) / .05) ** 2)
        if arm and t > -.010 and r < .042: v.co -= way * .022 * soft((.040 - r) / .010)        # the sleeve is open: the flipper comes out of a dark hole
        else: v.co += nrm * (crease + soft_folds - .0030 * hem - .0022 * seam)
    # the scarf: a folded band round the neck, low at the front, with a knot of two rolls
    n, m = 144, 32
    def scarf(k, a):
        t = 2 * math.pi * k / n; front = max(0, -math.sin(t)); cz = at(MID, 672 + 56 * front ** 2 - 14 * max(0, math.sin(t)), -.036).z; c = V((px(178) * math.cos(t), -.036 + .134 * math.sin(t), cz))
        out = V((math.cos(t), math.sin(t), 0)); fold = 1 + .10 * math.sin(3 * a + 2.2 * math.sin(2 * t) + t) + .055 * math.sin(6 * a - 2 * t + math.sin(3 * t))
        half = px(along([(0, 50), (.6, 46), (1, 37)], front)); pinch = 1 - .30 * math.exp(-((t - math.pi * 1.52) / .16) ** 2)
        fold += .13 * math.sin(4 * a + 1.5 * math.sin(3 * t)) * math.exp(-((abs(t - math.pi * 1.52) - .34) / .2) ** 2)      # the two ends gather as they run into the knot
        return c + out * (.030 * fold * math.cos(a)) + V((0, 0, half * fold * pinch * math.sin(a)))
    vs = [scarf(k, 2 * math.pi * j / m) for k in range(n) for j in range(m)]; sc = outward(b.add('scarf', vs, [(i * m + j, ((i + 1) % n) * m + j, ((i + 1) % n) * m + (j + 1) % m, i * m + (j + 1) % m) for i in range(n) for j in range(m)], material=green))
    # the knot: one wrap round the band, drawn in by a deep groove off its middle; its folds run up and down, a little aslant
    K = [(700, 20, .012), (712, 34, .022), (728, 41, .028), (748, 43, .029), (764, 39, .028), (774, 32, .024), (784, 38, .027), (800, 41, .028), (815, 35, .025), (826, 20, .014)]
    def knot(rows, n):
        def f_(k, a):
            u = K[0][0] + (K[-1][0] - K[0][0]) * k / (rows - 1); c, s_ = math.cos(a), math.sin(a)
            h = along([(x, h_) for x, h_, _ in K], u); d = along([(x, d_) for x, _, d_ in K], u)
            fold = 1 - sum(k_ * math.exp(-((u + 7 * s_ - g) / 4.5) ** 2) for g, k_ in ((722, .10), (748, .09), (774, .22), (797, .11), (813, .07)))
            return at(u + 5 * s_, 727 + h * fold * math.copysign(abs(s_) ** .8, s_), -.186) + V((0, -d * fold * math.copysign(abs(c) ** .8, c), 0))
        return rings('scarf knot', (rows, f_), n, mat=green)
    kn = knot(110, 64); lo = knot(24, 24); lo.name = 'scarf knot light'; LOW['scarf knot'] = lo; lo.hide_render = True; lo.hide_set(True); return [sh, sc, kn, *cuffs]


# --- flippers, trousers, feet
def hem(skin, count, below):
    """Small squares on the lower rim of each leg, one for each long strand that hangs over the boot: tufts() draws each out."""
    rnd = random.Random(12); me = skin.data; low = at(MID, below, -.036).z
    faces = [p for p in me.polygons if p.center.z < low and -.8 < p.normal.z < .55 and abs(p.center.x) > .03]; vs, f = [], []
    for p in rnd.choices(faces, [p.area for p in faces], k=count):
        co = [me.vertices[i].co for i in p.vertices]; u_, v_ = rnd.random(), rnd.random(); c = (co[0].lerp(co[1], u_)).lerp(co[3].lerp(co[2], u_), v_); n = p.normal.copy()
        a = n.orthogonal().normalized() * .0032; b2 = n.cross(a).normalized() * .0032; k = len(vs)
        vs += [c - n * .001 - a - b2, c - n * .001 + a - b2, c - n * .001 + a + b2, c - n * .001 - a + b2]; f.append((k, k + 1, k + 2, k + 3))
    return b.add('hem', vs, f)


def tuck(cloth, over, by=.001, reach=.015):
    """Draws every point of `cloth` that comes out through `over` to `by` inside it, straight towards the upright line through the middle of `over`. Nothing else moves.
    A point further out than `reach` hangs below the shirt, where the ray found something inside it.
    Returns how many it drew in and how far the farthest stuck out."""
    M = over.matrix_world; pts = [M @ v.co for v in over.data.vertices]
    tree = BVHTree.FromPolygons(pts, [q.vertices[:] for q in over.data.polygons])
    y0 = sum(q.y for q in pts) / len(pts); back = cloth.matrix_world.inverted(); n, worst = 0, 0.0
    for v in cloth.data.vertices:
        c = cloth.matrix_world @ v.co; mid = V((0, y0, c.z)); out = V((c.x, c.y - y0, 0)); far = out.length
        if not far: continue
        out /= far; hit = tree.ray_cast(mid + out, -out)[0]                          # from outside: the shirt has a floor
        if hit is None or (hit - mid).dot(out) <= 0 or not 0 < far - (hit - mid).length < reach: continue
        n += 1; worst = max(worst, far - (hit - mid).length); v.co = back @ (mid + out * ((hit - mid).length - by))
    return n, worst


def limbs():
    down = fur('yellow fluff', .0045, (300, 300, 34), sheen=.25, rough=.70, deep=.74); plume = fur('flipper feathers', .0018, (120, 120, 30), sheen=.08, rough=.62, deep=.80); red = p.plastic('red boots', '#c8150d', rough=.22); out = []
    yellow = lambda q: (1.0, .70 + .05 * N.noise(q * 40) + .14 * max(0, N.noise(q * 310)), .003 + .05 * max(0, N.noise(q * 260)), 1)
    y0 = -.036; balls = [(at(768, 1176, y0), (px(232), .150, px(92)))]
    for s in (1, -1): balls += [(at(MID + s * 143, 1246, y0), (px(104), .108, px(88))), (at(MID + s * 145, 1290, y0), (px(94), .094, px(52)))]
    T = b.blob('form', balls, voxel=.005, material=down); skin = quads.remesh(T, 1550, sharp=False, quiet=True); bpy.data.objects.remove(T)
    top = at(MID, 1170, y0).z
    # full where the front view has its outline, short where it looks straight on
    grows = lambda c, n: 0 if n.z < -.85 or c.z > top else (.6 + .4 * (N.noise(c * 130) > 0)) * soft((.55 - abs(n.y)) / .2)                       # strands where the outline is; the front is short hair, drawn
    lies = lambda c: V((c.x * 1.0, (c.y - y0) * 1.0, -3.0))                             # combed downwards
    moved = strayed(skin, .9, 2); fluff = b.tufts(moved, .0055, tip=.08, segments=1, clear=True, lean=lies, where=grows, jitter=.3, seed=2, name='trousers', material=down)
    fringe = b.tufts(hem(skin, 260, 1270), .022, tip=.05, segments=2, stray=0, lean=lambda c: V((math.copysign(.3, c.x), 0, -4.0)), jitter=.5, seed=11, name='fringe', material=down)
    bpy.data.objects.remove(skin); bpy.data.objects.remove(moved)
    for x in (fluff, fringe): paint(x, 'paint', yellow)
    fluff = join('trousers', [fluff, fringe])
    out.append(woolly(fluff, strands=False))                   # the short hair is drawn into the pictures: strands there baked as spots
    for s, k in ((1, 'L'), (-1, 'R')):
        # the middle of the flipper, from the shoulder to the tip: pixel, depth, half width in pixels, half thickness in metres
        R = [(MID + s * 234, 858, -.040, 52, .029), (MID + s * 269, 930, -.042, 64, .031), (MID + s * 314, 1010, -.046, 62, .028), (MID + s * 356, 1085, -.046, 47, .022), (MID + s * 381, 1140, -.044, 24, .013), (MID + s * 388, 1161, -.043, 10, .006)]
        pts = [V((*at(u, v, y), w, h)) if False else None for u, v, y, w, h in R]; path = [at(u, v, y) for u, v, y, w, h in R]
        S_ = [tuple(q) for q in b.spline(path, 5)]; W = [tuple(q) for q in b.spline([V((px(w), h, 0)) for u, v, y, w, h in R], 5)]
        def f_(j, t, S_=S_, W=W, s=s):
            c = V(S_[j]); d = (V(S_[min(j + 1, len(S_) - 1)]) - V(S_[max(j - 1, 0)])).normalized(); wide = V((0, 1, 0)).cross(d).normalized()
            if wide.x * s < 0: wide = -wide                  # towards the outside
            wide = (Matrix.Rotation(math.radians(-22 * s), 3, d) @ wide).normalized(); flat = d.cross(wide).normalized()
            return c + wide * W[j][0] * math.cos(t) + flat * W[j][1] * math.sin(t)
        f = rings('f', (len(S_), f_), 28, mat=plume); g = quads.remesh(f, 520, sharp=False, quiet=True); mesh_check.untangle(g.data); fine = quads.remesh(f, 2600, sharp=False, quiet=True)
        a0, d0 = path[0], (path[-1] - path[0]).normalized(); span = (path[-1] - path[0]).length
        def across(q, S_=S_, W=W, s=s):                        # how far towards the outer edge: -1 the inner one, 1 the outer
            j = min(range(len(S_)), key=lambda j: (q - V(S_[j])).length_squared); d = (V(S_[min(j + 1, len(S_) - 1)]) - V(S_[max(j - 1, 0)])).normalized(); wide = V((0, 1, 0)).cross(d).normalized()
            if wide.x * s < 0: wide = -wide
            wide = (Matrix.Rotation(math.radians(-22 * s), 3, d) @ wide).normalized(); return (q - V(S_[j])).dot(wide) / max(W[j][0], .004)
        grows_ = lambda c, n: 0 if (c - a0).dot(d0) < .03 or (c - a0).dot(d0) > span * .94 or across(c) < .7 else 1      # the fringe: on the outer edge only
        gm = strayed(g, .25, s + 5); fm = strayed(fine, 1.0, s + 9)
        fl = b.tufts(gm, .0085, tip=.08, segments=1, clear=True, lean=d0 * 3, where=grows_, jitter=.35, seed=s + 5, name='flipper.' + k, material=plume)
        barbs = b.tufts(fm, .0028, tip=.25, segments=1, lean=d0 * 4, where=lambda c, n: 0 if (c - a0).dot(d0) < .03 or (c - a0).dot(d0) > span * .93 else 1, jitter=.5, seed=s + 9, name='barbs', material=plume)
        for x in (f, g, fine, gm, fm): bpy.data.objects.remove(x)
        def colour(q, across=across):
            off = across(q); edge = soft((off + .09 * N.noise(q * 240) - .30) / .3); tone = .5 + .5 * N.noise(q * 55)
            base = V((.88, .66, .69)).lerp(V((.98, .82, .82)), tone); base = base.lerp(V((.36, .22, .24)), soft((q.z - at(MID, 930, -.04).z) / .04) * .8)      # shaded under the sleeve
            speck = soft((N.noise(q * 330) - .15) / .25)                                              # light tips in the dark band
            return (*base.lerp(V((.035, .03, .036)).lerp(V((.55, .52, .55)), speck), edge), 1)
        paint(fl, 'paint', colour); paint(barbs, 'paint', colour); out.append(light(with_copy(barbs, fl), fl))
    for s, k in ((1, 'L'), (-1, 'R')):
        if s < 0: out.append(mirrored(boot, 'boot.' + k)); LOW['boot.' + k] = mirrored(LOW['boot.L'], 'boot.R light'); continue
        u0 = MID + 136
        balls = []                                             # a smooth ankle with two soft folds, opening into the foot
        for i in range(19):
            v = 1316 + i * 5; r = along([(1316, .037), (1366, .0375), (1390, .041), (1406, .043)], v) + sum(.0016 * math.exp(-((v - g) / 6) ** 2) for g in (1352, 1377))
            balls.append((at(u0, v, -.036), (r, r * 1.08, .020)))
        heel = at(u0, 1408, -.040); heel.z = .030
        T_ = []
        for u, y in ((MID + 252, -.062), (MID + 172, -.112), (MID + 76, -.090)):       # three thick toes with gaps between them
            q = at(u, 1440, y); q.z = .012; T_.append(q)
        for q in T_:
            for i in range(17):
                t = i / 16; c = heel.lerp(q, t); c.z = heel.z + (q.z - heel.z) * soft(t * 1.3); r = along([(0, .030), (.45, .021), (.7, .0175), (.88, .0115), (1, .0035)], t)
                c.z = max(c.z, r * .8); balls.append((c, (r, r, r * .82)))
        for q, r_ in zip(T_, T_[1:]):                          # a little skin where two toes part, no more
            for j in range(1, 4):
                m_ = q.lerp(r_, .5); c = heel.lerp(m_, j / 8); c.z = .012; balls.append((c, (.016, .016, .011)))
        boot = b.blob('boot.' + k, balls, voxel=.0028, smooth=8, material=red)
        for v in boot.data.vertices: v.co.z = max(v.co.z, 0)
        LOW[boot.name] = quads.remesh(boot, 1200, sharp=False, quiet=True); out.append(boot)
    return out


if __name__ == '__main__': P = model(); print(len(P), 'parts', sum(len(o.data.polygons) for o in P)); preview('penguin', (0, 30, 170))
