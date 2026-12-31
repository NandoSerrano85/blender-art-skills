"""The chest of the comparison, built from its input picture with the kit. python3 chest.py draws a preview. Sizes: about 1 m wide at the foot."""
from kit import *
HX, HY = .463, .238                                         # half width and half depth of the box
Z0, Z1, ZL, ZV = .165, .645, .722, .742                     # top of the base, the gap under the lid, top of the lid's rim, foot of the vault
RY, RISE = .206, .216                                       # half width and height of the vault


LOW = {}                                                    # {part: its light mesh}


def woods():
    v = p.varnished_wood
    dark = dict(light='#ac5a28', dark='#5a210f', size=.40, streaks=.50, figure=.80, gloss=.30); side = dict(light='#d5812f', dark='#6e2810', size=.24, streaks=.95, figure=.22, gloss=.28)
    m = {'rail': v('mahogany', **dark), 'post': v('mahogany up', along='Z', **dark), 'across': v('mahogany across', along='Y', **dark), 'end': v('end board', along='Y', **side),
         'panel': v('golden panel', light='#e2a656', dark='#a5642c', size=.30, streaks=.45, figure=.30, gloss=.36, coat=.5, flaws=.9, cross=.55), 'lid': v('lid boards', light='#e59c44', dark='#984418', size=.32, streaks=.80, figure=.18, gloss=.24, cross=.15)}
    iron = p.metal('old iron', 'steel', rough=.42, tarnish=.6); q = next(x for x in iron.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    for l in list(q.inputs['Base Color'].links): iron.node_tree.links.remove(l)
    q.inputs['Base Color'].default_value = (.115, .12, .10, 1); m['iron'] = iron; m['nail'] = p.metal('nail iron', '#6f6d62', rough=.34, tarnish=.6)
    for k, a in (('rail', .24), ('post', .24), ('across', .24), ('end', .22), ('panel', .25), ('lid', .18), ('iron', .6)): p.age(m[k], a, size=.7, worn='#e09a58' if a == .24 else None)
    return m


def by_side(o, along_x, along_y):
    """Boards run along the side they are on: another material on the faces of the two ends."""
    o.data.materials.clear(); o.data.materials.append(along_x); o.data.materials.append(along_y)
    for f in o.data.polygons: f.material_index = int(abs(f.normal.x) > abs(f.normal.y))
    return o


def ring(name, hx, hy, prof, mat, across, only=None):
    """A moulding round a box: prof is (how far out, height), from below to above. only: metres from each corner to keep, for the irons that wrap it."""
    vs, fs = [], []; n = len(prof)
    if only is None:
        for d, z in prof: vs += [(sx * (hx + d), sy * (hy + d), z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        fs = [(r * 4 + i, r * 4 + (i + 1) % 4, r * 4 + 4 + (i + 1) % 4, r * 4 + 4 + i) for r in range(n - 1) for i in range(4)] + [(3, 2, 1, 0), tuple(4 * n - 4 + i for i in range(4))]
    else:
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            k = len(vs)
            for i, (d, z) in enumerate(prof): w = only * (1 - .45 * i / (n - 1)); vs += [(sx * (hx + d - w), sy * (hy + d), z), (sx * (hx + d), sy * (hy + d), z), (sx * (hx + d), sy * (hy + d - w), z)]
            f = [(k + r * 3 + i, k + r * 3 + i + 1, k + r * 3 + 4 + i, k + r * 3 + 3 + i) for r in range(n - 1) for i in range(2)]; fs += f if sx * sy < 0 else [x[::-1] for x in f]
    o = b.add(name, vs, fs, material=mat); return by_side(o, mat, across) if across else o


def base(m):
    """Bracket feet that swell, draw in and flare out again, and a scalloped apron between them. One grid of quads: above the opening every column runs
    from the cut to the top, and the columns of a foot go on down to the floor."""
    OUT = [(0, .041), (.016, .041), (.021, .036), (.032, .024), (.050, .014), (.070, .018), (.088, .031), (.106, .039), (.124, .040), (.138, .033), (.146, .022), (.150, .026), (.156, .030), (Z0, .030)]
    WIDE = [(0, .133), (.018, .133), (.032, .112), (.052, .098), (.072, .101), (.090, .118), (.10, .128), (1, .128)]
    CUT = [(0, .10), (.03, .118), (.08, .124), (.15, .122), (.24, .110), (.32, .092), (.37, .078), (.395, .076), (.41, .086), (.46, .077), (.51, .066), (.55, .062), (.58, .065), (.595, .076), (.65, .062), (.72, .049), (.82, .040), (1, .035)]
    smooth = [CUT[0]]
    for piece in (CUT[:9], CUT[8:14], CUT[13:]): smooth += [(q.x, q.y) for q in b.spline([V((u, v, 0)) for u, v in piece], 2)][1:]
    CUT = smooth
    def at(T, x):
        i = next((i for i in range(1, len(T)) if x <= T[i][0]), len(T) - 1); (a, u), (c, v) = T[i - 1], T[i]; return u + (v - u) * max(0, min(1, (x - a) / (c - a)))
    zf = .10; W0 = .128; part = [0, .25, .5, .75, 1]; lines = [.132, .139, .146, .150, .156, Z0]; up = part + lines[1:]; down = [0, .016, .021, .032, .050, .070, .088, zf]; vs, back, fs, of = [], [], [], {}                        # the front, and the back of the board .026 behind it, mitred at the corners like the front
    def put(k, p):
        if k not in of: of[k] = len(vs); vs.append(p[0]); back.append(p[1])
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for s in range(4):
        (ax, ay), (cx, cy) = corners[s], corners[(s + 1) % 4]; along = V((cx - ax, cy - ay, 0)).normalized(); L = 2 * (HX if along.x else HY); out = V((along.y, -along.x, 0)); h = L / 2
        foot = [W0 * i / 6 for i in range(7)]; mid = [W0 + (h - W0) * k for k, _ in CUT[1:]]; U = foot + mid; U = U + [L - u for u in U[-2::-1]]; n = len(U)
        def point(i, z):
            left = U[i] <= h; e = min(U[i], L - U[i]); foot_ = e <= W0 + 1e-9; d = at(OUT, z if foot_ else max(z, .105))      # the apron hangs straight down, it does not draw in as the feet do
            x = e * at(WIDE, z) / W0 if foot_ else e; way = along if left else -along; start = V((ax * HX, ay * HY, z)) if left else V((cx * HX, cy * HY, z))
            return [start + way * (x - (q * (1 - e / W0) if foot_ else 0)) + out * q for q in (d, d - .026)]                  # at the corner both sides stand out as far
        for i in range(n):
            e = min(U[i], L - U[i]); lo = zf if e <= W0 + 1e-9 else at(CUT, (e - W0) / (h - W0)); key = lambda r: ((s, i, r) if 0 < i < n - 1 else ('c', (s + (i > 0)) % 4, r))
            for r, t in enumerate(up): put(key(r), point(i, lo + (lines[0] - lo) * t if r < len(part) else t))      # the mouldings on top run level, whatever the cut below does
            if e <= W0 + 1e-9:
                for r, z in enumerate(down[:-1]): put(key(r - 7), point(i, z))
        key = lambda i, r: of[(s, i, r) if 0 < i < n - 1 else ('c', (s + (i > 0)) % 4, r)]
        for i in range(n - 1):
            a, c = min(U[i], L - U[i]), min(U[i + 1], L - U[i + 1])
            for r in range(-7 if max(a, c) <= W0 + 1e-9 else 0, len(up) - 1): fs.append((key(i, r), key(i + 1, r), key(i + 1, r + 1), key(i, r + 1)))
    n = len(vs); rim = {}
    for q in fs:
        for i in range(4): k = (q[i], q[i - 3]); rim.pop(k[::-1], None) or rim.update({k: 1})
    fs += [tuple(i + n for i in q[::-1]) for q in fs] + [(c, a, a + n, c + n) for a, c in rim]
    o = by_side(b.add('base moulding', vs + back, fs, material=m['rail']), m['rail'], m['across']); b.smooth_by_angle(o, 40); low = o.copy(); low.data = o.data.copy(); low.name = 'base moulding light'
    bpy.context.scene.collection.objects.link(low); low.hide_render = True; low.hide_set(True); LOW[o.name] = low      # its own grid: one laid over it anew tore holes in the scallops
    b.bevel(o, .0025, 2, 40); return o


def arc(a, g=0):
    c, s = math.cos(a), math.sin(a); foot = max(0, 1 - abs(s) / .34) ** 2 * .024                                  # the vault sweeps out at its foot to meet the ledge
    return (RY + g + foot) * math.copysign(abs(c) ** .94, c), ZV - .004 + (RISE + g) * abs(s) ** .94


def vault(name, x0, x1, g, th, mat, round=.003, nx=1, K=28):
    A = [math.pi * i / K for i in range(K + 1)]; vs = [(x0 + (x1 - x0) * j / nx, *arc(a, g)) for j in range(nx + 1) for a in A]
    o = b.add(name, vs, [(j * (K + 1) + i, (j + 1) * (K + 1) + i, (j + 1) * (K + 1) + i + 1, j * (K + 1) + i + 1) for j in range(nx) for i in range(K)], material=mat)
    if sum(q.normal.z for q in o.data.polygons) < 0: o.data.flip_normals()
    b.solidify(o, th, -1); b.bevel(o, round, 2); return o


def box(name, size, at, mat, round=.004): return b.box(name, size, at, round=round, segments=2, material=mat)


def model():
    m = woods(); P = [base(m)]; F = ((-1, '-Y'), (1, 'Y')); S = ((-1, '-X'), (1, 'X')); iron = m['iron']
    P.append(box('base top', (2 * HX + .046, 2 * HY + .046, .012), (0, 0, Z0 + .002), m['rail'], .005))
    # the box: panels sunk in a frame of posts and rails, a thin bead round each panel
    for sy, _ in F: P.append(box('front panel' if sy < 0 else 'back panel', (2 * HX - .06, .02, Z1 - Z0 - .02), (0, sy * (HY - .024), (Z0 + Z1) / 2), m['panel']))
    for sx, f in S: P.append(box('end board ' + 'LR'[sx > 0], (.02, 2 * HY - .06, Z1 - Z0 - .02), (sx * (HX - .017), 0, (Z0 + Z1) / 2), m['end']))
    P.append(box('floor', (2 * HX - .05, 2 * HY - .05, .02), (0, 0, Z0 + .02), m['rail']))
    P.append(join('corner posts', [box('post', (.052, .046, Z1 - Z0 - .006), (sx * (HX - .026), sy * (HY - .023), (Z0 + Z1) / 2 + .003), m['post'], .005) for sx, _ in S for sy, _ in F]))
    rails, beads, ends = [], [], []
    for sy, _ in F:
        for z, h in ((Z0 + .033, .050), (Z1 - .032, .056)): rails.append(box('rail', (2 * HX - .10, .040, h), (0, sy * (HY - .0215), z), m['rail']))
        y = sy * (HY - .010); x = HX - .060; lo, hi = Z0 + .063, Z1 - .064
        for z in (lo, hi): beads.append(b.tube('bead', [(-x - .003, y, z), (0, y, z), (x + .003, y, z)], [.0055] * 3, segments=8, steps=1, material=m['rail']))
        for sx in (-1, 1): beads.append(b.tube('bead', [(sx * x, y, lo), (sx * x, y, (lo + hi) / 2), (sx * x, y, hi)], [.0055] * 3, segments=8, steps=1, material=m['rail']))
    for sx, _ in S:
        for z, h in ((Z0 + .024, .032), (Z1 - .024, .040)): ends.append(box('end rail', (.030, 2 * HY - .085, h), (sx * (HX - .016), 0, z), m['across']))
    P += [join('rails', rails), join('beads', beads), join('end rails', ends)]
    # the lid: a rim, a moulding that leans in, boards over the vault between two arches
    rim = [box('rim', (2 * HX + .004, .05, ZL - Z1 - .003), (0, sy * (HY - .022), (Z1 + ZL) / 2 + .0005), m['rail'], .005) for sy, _ in F]; P.append(join('lid rim', rim))
    P.append(join('lid rim ends', [box('rim end', (.05, 2 * HY - .09, ZL - Z1 - .003), (sx * (HX - .023), 0, (Z1 + ZL) / 2 + .0005), m['across'], .004) for sx, _ in S]))
    prof = [(.000, ZL - .006), (.011, ZL - .004), (.015, ZL + .001), (.015, ZL + .010), (.011, ZL + .0155), (.004, ZL + .0195), (-.006, ZL + .025), (-.012, ZL + .034)]
    P.append(ring('lid moulding', HX, HY, prof, m['rail'], m['across'])); b.bevel(P[-1], .002, 2, 50)
    P.append(vault('lid boards', -HX + .05, HX - .05, 0, .014, m['lid']))
    for sx, f in S:
        A = [math.pi * i / 28 for i in range(29)]; h = [arc(a, -.03) for a in A]
        P.append(rows_plate(f'lid end {"LR"[sx > 0]}', [(z, y, -y) for y, z in [(min(y, RY - .03), z) for y, z in h[:14]]], .012, (sx * (HX - .062), 0, 0), f, m['end']))
    P.append(join('lid arches', [vault('arch', sx * (HX - .058) - .026, sx * (HX - .058) + .026, .010, .040, m['post'], .004) for sx, _ in S]))
    P.append(join('lid end beads', [vault('bead', sx * (HX - .036) - .005, sx * (HX - .036) + .005, .001, .010, m['post'], .003) for sx, _ in S]))
    xs = (-.185, .185); P.append(join('lid battens', [vault('batten', x - .015, x + .015, .006, .012, m['post'], .003) for x in xs]))
    P.append(join('lid straps', [vault('strap', x - .006, x + .006, .011, .010, iron, .003) for x in xs] + [vault('strap', sx * (HX - .086) - .006, sx * (HX - .086) + .006, .015, .012, iron, .003) for sx, _ in S]))
    irons(m, P, xs); return P


def irons(m, P, xs):
    iron = m['iron']; F = ((-1, '-Y'), (1, 'Y')); S = ((-1, '-X'), (1, 'X')); I, N = [], []
    def nail(r, x, y, z, f): N.append(stud('nail', r, (x, y, z), f, m['nail']))
    for sx, fx in S:
        for sy, fy in F:
            for z, h, d in ((ZL - .036, .066, .0035), (Z1 - .035, .066, .002)):
                I.append(b.box('corner', (.078, .078, h), (sx * (HX + d - .039), sy * (HY + d - .039), z), round=.004, segments=2, material=iron))
                nail(.0115, sx * (HX - .034), sy * (HY + d), z, fy); nail(.0115, sx * (HX + d), sy * (HY - .034), z, fx)
            # an ear beside the lower iron, waisted, with a round end; and a foot iron at the bottom of each post
            ear = [(0, .026), (.010, .020), (.020, .011), (.027, .013), (.034, .020), (.042, .020), (.049, .013), (.052, .005)]
            for s, f, at in ((sx, fy, (sx * (HX - .074), sy * (HY - .0015), Z1 - .035)), (sy, fx, (sx * (HX - .0015), sy * (HY - .074), Z1 - .035))):
                I.append(rows_plate('ear', [(-s * u, -h, h) for u, h in ear], .006, at, f, iron, turned=True))
            nail(.007, sx * (HX - .112), sy * (HY + .004), Z1 - .035, fy); nail(.007, sx * (HX + .004), sy * (HY - .112), Z1 - .035, fx)
            shoe = [(0, .066), (.012, .060), (.022, .036), (.034, .030), (.050, .028), (.062, .016), (.066, .008)]
            for s, f, at in ((sx, fy, (sx * (HX + .001), sy * (HY - .001), Z0 + .009)), (sy, fx, (sx * (HX - .001), sy * (HY + .001), Z0 + .009))): I.append(rows_plate('shoe', [(-s * u, 0, h) for u, h in shoe], .005, at, f, iron, turned=True))
            nail(.007, sx * (HX - .014), sy * (HY + .003), Z0 + .026, fy); nail(.007, sx * (HX + .003), sy * (HY - .014), Z0 + .026, fx)
    wrap = ring('lid corner', HX, HY, [(.0175, ZL - .001), (.0175, ZL + .011), (.0125, ZL + .0185), (.004, ZL + .0222), (-.003, ZL + .026)], iron, None, only=.085); b.solidify(wrap, .006, -1); b.bevel(wrap, .0015, 2); I.append(wrap)
    for sy, f in F:
        for x in (*xs, 0, HX - .086, -HX + .086): nail(.0115, x, sy * (HY + .005), ZL + .0180, f); N[-1].rotation_euler.x += sy * math.radians(62)
        for x in (-HX + .115, HX - .115): nail(.0105, x, sy * (HY + .001), ZL - .036, f)
        nail(.011, 0, sy * (HY - .002), Z0 + .034, f)
        for x in xs:
            for a in (.62, 1.2): y, z = arc(a, .0105); nail(.0075, x, sy * y, z, 'Z'); N[-1].rotation_euler = (-sy * (math.pi / 2 - a), 0, 0)
    P += [join('corner irons', I), join('nails', N)]
    # the hasp: a shield with a pointed foot, a hinge strap on it, a staple with its pin
    y = -HY - .004; hz = .628; curve = lambda T, n=3: [(q.x, max(.0015, q.y)) for q in b.spline([V((u, w, 0)) for u, w in T], n)]
    H = curve([(-.130, .002), (-.120, .007), (-.106, .013), (-.092, .026), (-.070, .036), (-.040, .039), (.040, .039), (.066, .037), (.086, .028), (.098, .015), (.104, .004)], 2)
    g = [rows_plate('shield', [(z, -w, w) for z, w in H], .008, (0, y + .004, hz), '-Y', iron, .002), box('hinge', (.050, .012, .016), (0, y - .008, hz + .062), iron, .003)]
    g += [b.lathe('swivel', [(0, -.076), (.004, -.075), (.0075, -.068), (.005, -.060), (.0065, -.050), (.011, -.036), (.0125, -.024), (.009, -.010), (.006, 0), (.0105, .008), (.0105, .014), (.006, .020), (.0075, .034), (.0095, .046), (.007, .056), (0, .060)], at=(0, y - .020, hz), segments=14, material=iron),
          b.tube('ring', [(.019 * math.sin(t), y - .006 - .010, hz - .004 + .021 * math.cos(t)) for t in [math.pi * (.12 + 1.76 * i / 12) for i in range(13)]], [.0048] * 13, segments=8, steps=1, material=iron), box('staple', (.030, .016, .010), (0, y - .009, hz + .017), iron, .003)]
    for x, z in ((-.024, .078), (.024, .078), (-.024, -.066), (.024, -.066), (0, -.098)): g.append(stud('n', .0055, (x, y - .003, hz + z), '-Y', iron))
    P.append(join('hasp', g))
    E = curve([(-.030, .010), (-.022, .026), (-.008, .034), (.008, .030), (.020, .016), (.032, .013), (.046, .022), (.060, .026), (.074, .019), (.084, .009), (.094, .011), (.104, .003)]); L = curve([(-.034, .010), (-.026, .023), (-.012, .031), (.004, .031), (.018, .024), (.028, .013), (.032, .009)])
    for sx, f in S:
        x = sx * (HX - .0075); g = [rows_plate('scutcheon', [(z, -w, w) for z, w in E], .008, (x, 0, .462), f, iron, .0012)]
        for sy in (-1, 1): g += [rows_plate('lobe', [(z, sy * .040 - w, sy * .040 + w) for z, w in L], .0100, (x, 0, .428), f, iron, .002), stud('n', .0115, (x + sx * .008, sy * .052, .424), f, iron), stud('n', .005, (x + sx * .008, sy * .026, .440), f, iron)]
        B = [(.013, .052, .424), (.024, .060, .418), (.030, .072, .402), (.031, .073, .380), (.032, .062, .360), (.034, .046, .347), (.036, .024, .345), (.037, 0, .340)]; B += [(a, -c, z) for a, c, z in B[-2::-1]]; R = [.0065, .007, .0085, .009, .0085, .008, .0095, .0135]
        g += [b.tube('bail', [(x + sx * a, c, z) for a, c, z in B], R + R[-2::-1], segments=10, steps=3, material=iron), stud('n', .0085, (x + sx * .008, 0, .462), f, iron), stud('n', .006, (x + sx * .008, 0, .520), f, iron)]
        P.append(join('handle ' + 'LR'[sx > 0], g))


if __name__ == '__main__': P = model(); print(len(P), 'parts'); preview('chest', (-30, 30))
