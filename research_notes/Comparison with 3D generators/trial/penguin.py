"""The penguin of the comparison, built from its input picture with the kit. python3 penguin.py draws a preview. It stands 1 m tall and looks along -Y."""
from kit import *; import random, quads, mesh_check
from mathutils import Matrix, noise as N
from mathutils.bvhtree import BVHTree
from nodes import Nodes
GROUPS = {'hat': ((0, -.004, .694), ('hat ', 'pompom'))}      # {what moves as one: (its turning point, how the names of its parts begin)}
LOW = {}                                                    # {part: its light mesh}: tufts and ribs keep their shape in it, so the outline is woolly too


# --- materials
def fur(name, color, shade, length=.006, grain=(60, 60, 14), color2=None, mask=None, sheen=.3):
    """Short hair: streaks along Z, darker between them."""
    n = Nodes(name); a = n.noise(1, 4, .6, co=n.scaled(*grain)); f = n.noise(1, 3, .6, co=n.scaled(*(g * 3.2 for g in grain))); col, dim = color, shade
    if mask: k = mask(n, a); col, dim = n.mix(k, color, color2[0]), n.mix(k, shade, color2[1])
    c = n.mix(n.ramp(a, .60, .36), col, dim); c = n.mix(n.ramp(f, .62, .40, 0, .35), c, dim)
    return n.bsdf(c, rough=n.ramp(f, .3, .7, .82, .60), bump=[(a, length), (f, length * .4)], sheen=sheen, sheen_rough=.45)


def wool(name, color, deep, reach=.014):
    """Tufts that are real shape: only the depths between them are darker, and each strand a little unlike the next."""
    n = Nodes(name); t = n.noise(55, 3); f = n.noise(420, 3, .7); c = n.mix(n.ramp(t, .35, .7, 0, .35), color, deep); c = n.mix(n.math('MULTIPLY', n.crevices(reach), .55), c, deep)
    return n.bsdf(c, rough=n.ramp(f, .3, .7, .74, .94), bump=[(f, .0010)], sheen=.35, sheen_rough=.45)


def ribbed(name, color, deep):
    n = Nodes(name); f, t = n.noise(330, 4, .7), n.noise(14, 3); c = n.mix(n.math('MULTIPLY', n.crevices(.010), .8), color, deep); c = n.mix(n.ramp(f, .42, .72, 0, .30), c, deep)
    return n.bsdf(n.mix(n.ramp(t, .4, .75, 0, .2), c, deep), rough=n.ramp(f, .3, .7, .66, .88), bump=[(f, .0012)], sheen=.3, sheen_rough=.45)


def face(n, a):
    """1 where the head is white: round the eyes, over the cheeks and under the beak, with a black wedge down to the beak between them."""
    s = n.add('SeparateXYZ', {'Vector': n.co}); x, y, z = n.math('ABSOLUTE', s.outputs[0]), s.outputs[1], s.outputs[2]
    def oval(cx, cz, rx, rz): u, w = (n.math('DIVIDE', n.math('SUBTRACT', p, c), r) for p, c, r in ((x, cx, rx), (z, cz, rz))); return n.math('ADD', n.math('MULTIPLY', u, u), n.math('MULTIPLY', w, w))
    d = n.math('MINIMUM', n.math('MINIMUM', oval(.093, .698, .055, .070), oval(.120, .622, .096, .072)), n.math('MINIMUM', oval(0, .556, .150, .058), oval(.165, .690, .062, .085)))
    return n.math('MULTIPLY', n.ramp(n.math('ADD', d, n.math('MULTIPLY', n.math('SUBTRACT', a, .5), .16)), 1.07, 1.0), n.ramp(n.math('ADD', n.math('ADD', y, n.math('MULTIPLY', n.math('SUBTRACT', z, .600), .45)), n.math('MULTIPLY', n.math('SUBTRACT', a, .5), .025)), -.048, -.062))


# --- shapes
def rings(name, R, n, shape=None, mat=None, ends=(True, True)):
    """A skin over rings of points: R is a function (row, angle) -> point for `rows` rows. Ends are closed with quads."""
    rows, at = R; vs = [at(k, 2 * math.pi * i / n) for k in range(rows) for i in range(n)]; f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(rows - 1) for i in range(n)]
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


def light(high, low): name = low.name; low.name = name + ' light'; high.name = name; LOW[name] = low; low.hide_render = True; low.hide_set(True); return high


def mirrored(o, name):
    m = o.copy(); m.data = o.data.copy(); m.name = name; bpy.context.scene.collection.objects.link(m); m.data.transform(Matrix.Scale(-1, 4, (1, 0, 0))); m.data.flip_normals(); return m


def centred(o):
    """Turning point in the middle of the part, for it and for its light mesh."""
    mid = sum((V(c) for c in o.bound_box), V()) / 8
    for x in (o, LOW.get(o.name)):
        if x: x.data.transform(Matrix.Translation(-mid)); x.matrix_world = x.matrix_world @ Matrix.Translation(mid)


def shuffled(o, much):
    """Its points moved along the skin by about `much` metres, never more than a third of the way to a neighbour, so that what grows on them does not stand in rows."""
    me = o.data; near = [1.0] * len(me.vertices)
    for x in me.edges:
        for i in x.vertices: near[i] = min(near[i], (me.vertices[x.vertices[0]].co - me.vertices[x.vertices[1]].co).length)
    for v, n, r in zip(me.vertices, [v.normal.copy() for v in me.vertices], near): j = V([random.gauss(0, much) for _ in 'xyz']); j -= n * j.dot(n); v.co += j * min(1, r / 3 / max(j.length, 1e-9))
    mesh_check.untangle(me)
    for _ in range(40):                                      # untangle gives up after 24 turns, and it holds the rims still: what is left is smoothed here
        bad = {i for f in b._crossing([v.co for v in me.vertices], [tuple(q.vertices) for q in me.polygons]) for i in me.polygons[f].vertices}
        if not bad: break
        beside = {i: [] for i in bad}
        for x in me.edges:
            for i, j in (x.vertices, x.vertices[::-1]):
                if i in bad: beside[i].append(me.vertices[j].co.copy())
        for i, c in beside.items(): me.vertices[i].co = me.vertices[i].co.lerp(sum(c, V()) / len(c), .5)
    return o


def soft(k): k = max(0, min(1, k)); return k * k * (3 - 2 * k)


def model():
    random.seed(4); LOW.clear(); P = []
    shirt = p.plastic('blue shirt', '#1f9cc4', rough=.27); red = p.plastic('red boots', '#cc1a12', rough=.24); green = p.fabric('green scarf', '#469e2c', threads=700); beakm = p.plastic('beak', '#f07f12', rough=.30); mouth = p.plastic('mouth', '#5a0f10', rough=.4)
    black = fur('head feathers', '#1c1c1f', '#0b0b0c', .0016, (70, 70, 20), ('#fbfaf8', '#efedeb'), face)
    # head: a ball that swells into full cheeks
    head = b.blob('head', [((0, -.010, .690), (.158, .172, .152)), ((.040, -.040, .632), (.134, .140, .108)), ((-.040, -.040, .632), (.134, .140, .108)), ((0, -.048, .622), (.140, .140, .100))], voxel=.0055, smooth=26, material=black); P.append(head)
    skin = BVHTree.FromPolygons([v.co for v in head.data.vertices], [q.vertices for q in head.data.polygons])
    P += eyes(skin) + beak(beakm, mouth); P += hat(); P += clothes(shirt, green)
    P += limbs(red); bpy.context.view_layer.update()
    import pbr
    for o in P: b.bake(o); (pbr.box_uv(o) if o.name.split('.')[0] in ('scarf', 'scarf knot') else None); (centred(o) if o is not head else None)      # the head's paint is placed by its own coordinates
    for o in LOW.values(): o.hide_render = True; o.hide_set(True)
    bpy.context.view_layer.update(); return P


def eyes(skin):
    ink = p.plastic('eye ink', '#0b0b0e', rough=.05); iris = p.plastic('iris', '#6f8b9d', rough=.08); white = p.plastic('glint', '#ffffff', rough=.1); lid = p.plastic('eyelid', '#2a2a2f', rough=.55); out = []
    for s, x in (('L', .083), ('R', -.083)):
        c, nrm, _, _ = skin.ray_cast(V((x, -1, .682)), V((0, 1, 0))); d = (nrm + V((0, -.9, 0))).normalized(); q = d.to_track_quat('-Y', 'Z')
        def disc(name, r, h, off, m, side=0, up=0, tall=1.0, corners=()):
            n = 32; prof = [(1, -.012), (1, 0), (.93, h * .42), (.74, h * .74), (.45, h * .94), (.18, h)]
            o = rings(name + '.' + s, (len(prof), lambda k, a: V((prof[k][0] * r * math.cos(a), -prof[k][1], prof[k][0] * r * tall * math.sin(a))) * (1 + sum(q * max(0, math.cos(a - at)) ** 14 for at, q in corners) * (k < 3))), n, mat=m, ends=(False, True)); o.data.transform(Matrix.Translation(c + d * off) @ q.to_matrix().to_4x4() @ Matrix.Translation((side, 0, up))); return o
        t = 1 if x > 0 else -1
        out += [disc('eye', .0285, .0120, .0015, ink, tall=1.22, corners=((math.pi / 2 + t * (math.pi / 2 + .62), .24), (math.pi / 2 - t * (math.pi / 2 - .30), .14))), disc('iris', .0180, .0060, .0099, iris, -t * .001, -.002, 1.12), disc('pupil', .0130, .0045, .0137, ink, -t * .001, -.0005, 1.12), disc('glint', .0060, .0030, .0157, white, -.006, .010), disc('second glint', .0032, .0020, .0157, white, .007, -.008)]
        def arc(name, lo, hi, r, thick, off, m, seg=16, steps=2):                                # a tube along part of the rim of the eye, thin at both ends
            A = [math.radians(lo + (hi - lo) * i / 10) for i in range(11)]; o = b.tube(name + '.' + s, [V((r * math.cos(x), -off, r * 1.22 * math.sin(x))) for x in A], [thick * (.35 + .65 * math.sin(math.pi * i / 10)) for i in range(11)], segments=seg, steps=steps, material=m); o.data.transform(Matrix.Translation(c) @ q.to_matrix().to_4x4()); return o
        up = arc('eyelid', 20, 160, .0265, .0060, .0085, lid); low = arc('low', 20, 160, .0265, .0060, .0085, lid, 8, 1); low.name = up.name; out.append(light(up, low))
    return out


def beak(m, inside):
    def half(name, rows, z0, up):
        def at(k, a):
            t, w, h, drop = rows[k]; c, s = math.cos(a), math.sin(a); X = w * c / .074; y = -.158 - t * (.066 if up else .060); smile = (.022 * abs(c) ** 2 - .010 * (1 - abs(c)) * max(0, -s) if up else .024 + .010 * abs(X) + .022 * X * X - .030 * max(0, 1 - (X / .74) ** 2)) * (1 - max(0, t) * .4) * (1 if up else 1 - .55 * max(0, -s))      # the lower edge is the upper one, but for the opening: the corners of the mouth are closed
            z = z0 - drop + smile + (h * max(0, s) ** 1.5 + h * .10 * min(0, s) if up else h * min(0, s) + h * .15 * max(0, s)); return V((w * c, y + .006 * abs(c) ** 2 * (1 - t), z))
        o = rings(name, (len(rows), at), 24, mat=m); b.subdivide(o, 2, 2); return o
    up = half('beak upper', [(-.5, .066, .046, 0), (0, .074, .050, 0), (.3, .058, .043, -.001), (.6, .034, .030, .001), (.85, .014, .017, .005), (1, .004, .006, .008)], .628, True)
    lo = half('beak lower', [(-.5, .064, .020, 0), (0, .072, .021, 0), (.3, .058, .019, .001), (.6, .037, .015, .002), (.85, .017, .009, .002), (1, .005, .004, .001)], .601, False)
    return [up, lo, b.blob('tongue', [((0, -.156, .616), (.050, .038, .024)), ((.040, -.152, .628), (.026, .028, .018)), ((-.040, -.152, .628), (.026, .028, .018))], voxel=.003, material=inside)]


def hat():
    yarn = ribbed('yellow wool', '#fbdb26', '#c99a10'); blue = ribbed('blue wool', '#2a7fc6', '#164a86'); bob = wool('pompom wool', '#2b78c8', '#0d356e'); out = []; ribs = 60
    put = Matrix.Translation((0, -.004, .694)) @ Matrix.Rotation(math.radians(-22), 4, 'X')
    def band(name, prof, deep, mat, steps, ends):
        S = [tuple(q) for q in b.spline([V((z, r, 0)) for z, r in prof], steps)]
        def at(k, a, sway=0):
            z, r, _ = S[k]; front = max(0, -math.sin(a)) ** 2; g = 1 + deep * math.cos(ribs * a) * soft(r / .06) + sway; return put @ V((.985 * r * g * math.cos(a), r * g * math.sin(a), z + .022 * front * soft(1 - (z - .06) / .17)))
        hi = rings(name, (len(S), at), ribs * 8, mat=mat, ends=ends); lo = rings(name, (len(S), at), ribs * 2, mat=mat, ends=ends); hi.name = 'h'; lo.name = name; return light(hi, lo)
    out.append(band('hat brim', [(.050, .158), (.012, .160), (-.004, .170), (-.002, .181), (.018, .1895), (.050, .1915), (.080, .1870), (.094, .1770), (.090, .1660)], .0105, yarn, 1, (False, False)))
    out.append(band('hat crown', [(.060, .1690), (.100, .1700), (.135, .1580), (.168, .1330), (.200, .1010), (.228, .0680), (.250, .0380), (.262, .0150)], .0095, blue, 1, (False, True)))
    pom = b.pompom('pompom', .090, count=800, length=.043, tip=.45, jitter=.28, segments=1, seed=3, material=bob); pom.data.transform(put @ Matrix.Translation((0, .030, .278))); out.append(woolly(pom, False)); return out


def clothes(shirt, green):
    B = [(.196, .160, .166, -.040), (.202, .168, .174, -.040), (.225, .170, .177, -.041), (.30, .163, .172, -.044), (.37, .149, .156, -.047), (.43, .130, .134, -.049), (.48, .108, .110, -.050), (.515, .088, .092, -.050), (.53, .06, .06, -.05)]
    body = rings('b', (len(B), lambda k, a: V((B[k][1] * math.cos(a), B[k][3] + B[k][2] * math.sin(a), B[k][0]))), 96, mat=shirt); sl = []; ends = {}; cuffs = []
    for s in (1, -1):
        path = [V((.070 * s, -.045, .458)), V((.120 * s, -.044, .430)), V((.158 * s, -.042, .394)), V((.186 * s, -.040, .356))]; sl.append(b.tube('s', path, [.050, .049, .0475, .0500], segments=40, material=shirt)); ends[s] = (path[-1], (path[-1] - path[-2]).normalized()); way = ends[s][1]; u = way.cross(V((0, 1, 0))).normalized(); w = way.cross(u)
        cuffs.append(b.tube('cuff.' + 'LR'[s < 0], [path[-1] + (u * math.cos(t) + w * math.sin(t)) * .0490 for t in [2 * math.pi * i / 32 for i in range(32)]], [.0062] * 32, segments=10, steps=1, closed=True, material=shirt))
    sh = fuse('shirt', [body] + sl, .0042, 6, shirt)
    for v, nrm in zip(sh.data.vertices, [v.normal.copy() for v in sh.data.vertices]):      # read first: every change of a point makes Blender work all normals out again
        c = v.co.copy(); s = 1 if c.x > 0 else -1; e, way = ends[s]; t = (c - e).dot(way); r = (c - e - way * t).length; arm = soft((abs(c.x) - .148) / .02) * (r < .066) * (t > -.05)
        pit = math.exp(-((abs(c.x) - .138) ** 2 + (c.z - .350) ** 2) / .0040); hem = math.exp(-((c.z - .218) / .0028) ** 2) * (1 - arm) + math.exp(-((t + .016) / .0028) ** 2) * arm; seam = math.exp(-((abs(c.x) - .120 - .22 * max(0, .44 - c.z)) / .0026) ** 2) * soft((c.z - .345) / .02) * (r < .2)
        crease = math.sin((c.z - abs(c.x) * .85) * 88 + 3 * N.noise(c * 9)) * .0042 * pit; wave = N.fractal(V((c.x * 11, c.y * 11, c.z * 6)), 1, 2, 3) * .0036
        if arm and t > -.010 and r < .046: v.co -= way * .040 * soft((.046 - r) / .006)        # the sleeve is open: the flipper comes out of a dark hole
        else: v.co += nrm * (crease + wave - .0022 * hem - .0016 * seam)
    n, m = 144, 32
    def scarf(k, a):
        t, q = 2 * math.pi * k / n, a; c = V((.134 * math.cos(t), -.036 + .134 * math.sin(t), .530 + .012 * math.sin(t))); out = V((math.cos(t), math.sin(t), 0)); fold = 1 + .12 * math.sin(3 * q + 2.2 * math.sin(2 * t) + t) + .07 * math.sin(6 * q - 2 * t + math.sin(3 * t)); pinch = 1 - .38 * math.exp(-((t - math.pi * 1.5) / .20) ** 2)
        return c + out * (.034 * fold * math.cos(q)) + V((0, 0, .035 * fold * pinch * math.sin(q)))
    vs = [scarf(k, 2 * math.pi * j / m) for k in range(n) for j in range(m)]; sc = outward(b.add('scarf', vs, [(i * m + j, ((i + 1) % n) * m + j, ((i + 1) % n) * m + (j + 1) % m, i * m + (j + 1) % m) for i in range(n) for j in range(m)], material=green))
    kn = b.blob('scarf knot', [((-.019, -.196, .531), (.0135, .018, .035)), ((0, -.202, .529), (.0140, .019, .038)), ((.019, -.196, .531), (.0135, .018, .035))], voxel=.0022, smooth=2, material=green)
    for v, nrm in zip(kn.data.vertices, [v.normal.copy() for v in kn.data.vertices]): v.co += nrm * .0017 * math.sin(v.co.x * 230 + v.co.z * 70)
    LOW[kn.name] = quads.remesh(kn, 560, sharp=False, quiet=True); LOW[kn.name].name = 'scarf knot light'; return [sh, sc, kn, *cuffs]


def limbs(red):
    down = fur('yellow fluff', '#ffe02a', '#f0c21c', .0030, (75, 75, 22), sheen=.05); plume = fur('flipper feathers', '#f0e0e2', '#e2cfd2', .0022, (90, 90, 26), sheen=.05); out = []
    T = b.blob('form', [((0, -.036, .190), (.156, .160, .066)), ((.078, -.036, .138), (.084, .106, .066)), ((-.078, -.036, .138), (.084, .106, .066)), ((.079, -.036, .098), (.075, .092, .040)), ((-.079, -.036, .098), (.075, .092, .040))], voxel=.005, material=down)
    skin = shuffled(quads.remesh(T, 2300, sharp=False, quiet=True), .0018); fluff = b.tufts(skin, .0130, tip=.12, segments=1, clear=True, lean=lambda c: V((c.x * 1.2, (c.y + .036) * 1.2, -2.0 - 2.4 * soft((c.z - .100) / .03))), where=lambda c, n: 0 if n.z < -.8 or c.z > .222 else (.62 if N.noise(c * 160) > 0 else .92) * (.45 + .55 * soft((abs(c.x) - .006) / .035)) + .12 * soft((.110 - c.z) / .03), jitter=.45, seed=2, name='trousers', material=down)
    bpy.data.objects.remove(T); bpy.data.objects.remove(skin); out.append(woolly(fluff, False))
    for s, k in ((1, 'L'), (-1, 'R')):
        a, e = V((.172 * s, -.040, .388)), V((.266 * s, -.036, .196)); d = (e - a).normalized(); wide = V((.72 * s, .62, 0)); wide = (wide - d * wide.dot(d)).normalized(); flat = d.cross(wide).normalized() * -s; face_ = V((-.45 * s, -.9, 0)).normalized()                # the flat inner side looks to the front
        R = [(0, .034, .025), (.10, .036, .027), (.20, .040, .029), (.27, .0445, .030), (.34, .0475, .031), (.46, .047, .030), (.58, .0445, .028), (.70, .040, .0255), (.80, .0345, .0225), (.88, .0275, .0190), (.945, .0195, .0140), (.985, .0110, .0085), (1.0, .0045, .0035)]; R = [tuple(x) for x in b.spline([V(r) for r in R], 2)]
        f = rings('f', (len(R), lambda j, t: a + (e - a) * R[j][0] + wide * R[j][1] * math.cos(t) + flat * R[j][2] * math.sin(t)), 28, mat=plume); g = quads.remesh(f, 900, sharp=False, quiet=True); bpy.data.objects.remove(f); f = shuffled(g, .0014)
        fl = b.tufts(f, .0105, tip=.20, segments=1, clear=True, lean=d * 2.4, where=lambda c, n: 0 if (c - a).dot(d) < .030 or abs(n.dot(face_) + .10) > .72 else (.25 + .75 * soft((.72 - abs(n.dot(face_) + .10)) / .45)) * (1 - soft(((c - a).dot(d) / (e - a).length - .80) / .16)), jitter=.40, seed=s + 5, name='flipper.' + k, material=plume); bpy.data.objects.remove(f); out.append(woolly(fl, False))
        foot = V((.082 * s, -.034, 0)); balls = [(foot + V((0, 0, .075)), (.041, .043, .040)), (foot + V((0, -.004, .045)), (.045, .050, .034)), (foot + V((.004 * s, -.018, .024)), (.052, .056, .026))]
        for turn, long in ((-20, .070), (14, .086), (48, .076)):
            w = V((math.sin(math.radians(turn)) * s, -math.cos(math.radians(turn)), 0))
            for i in range(9): q = i / 8; balls.append((foot + V((.004 * s, -.012, .021 - .010 * q)) + w * (.030 + long * q), (.0250 - .0140 * q ** 2.4,) * 2 + (.022 - .010 * q,)))
        if s > 0:
            boot = b.blob('boot.' + k, balls, voxel=.0032, smooth=5, material=red); LOW[boot.name] = quads.remesh(boot, 900, sharp=False, quiet=True); out.append(boot)
        else: out.append(mirrored(boot, 'boot.' + k)); LOW['boot.' + k] = mirrored(LOW['boot.L'], 'boot.R light')
    return out


if __name__ == '__main__': P = model(); print(len(P), 'parts', sum(len(o.data.polygons) for o in P)); preview('penguin', (0, 30, 170))
