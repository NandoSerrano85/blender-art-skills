"""People and creatures: a stylised head with a drawn face, hair in locks, a fused body with its joints, and clothes grown from the body.
Faces look toward -Y, up is +Z, the character's left is +X. Head units: the head is `size` tall, chin at `at`.

    import figure as f
    h = f.Head(size=.24, at=(0,0,1.36))                              # h.mesh; tune with jaw=, cheeks=, cranium=, nose=
    f.eyes(h, dict(white=, iris=, iris_low=, pupil=, glint=, lash=, brow=))
    f.hair(h, mat, fringe=7, length=.2, part=.15)
    b = f.body(height=1.6, heads=6)                                   # b.mesh, b.joints (ready for a rig)
    f.garment(b.mesh, lambda p: .5 < p.z < .85, .012, name='shirt')
"""
import math, random
import bpy
from mathutils import Vector
import build


def _curve(knots):
    """Smooth, never overshooting interpolation through [(z, value), ...]."""
    xs, ys = zip(*knots); n = len(xs)
    d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [d[0]] + [0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) for i in range(1, n - 1)] + [d[-1]]

    def f(x):
        x = max(xs[0], min(xs[-1], x)); i = next((k for k in range(n - 1) if x <= xs[k + 1]), n - 2)
        h = xs[i + 1] - xs[i]; t = (x - xs[i]) / h
        return (1 + 2 * t) * (1 - t) ** 2 * ys[i] + t * (1 - t) ** 2 * h * m[i] + t * t * (3 - 2 * t) * ys[i + 1] + t * t * (t - 1) * h * m[i + 1]
    return f


# ------------------------------------------------------------------ head
class Head:
    """An illustrated head: big cranium, small chin, flat face planes, and the shallow eye sockets that make drawn eyes sit in the face.
    jaw 0 is a sharp chin, 1 a square one. cheeks widens the lower face (young, cute). nose is the size of the tip. Realistic heads need
    sculpting over this: see references/heads.md."""

    def __init__(self, size=0.24, at=(0, 0, 0), jaw=0.35, cheeks=0.5, cranium=1.0, nose=1.0, material=None, name='head', segments=96, rows=80):
        self.size, self.at = size, Vector(at)
        c, k = cheeks * 0.05, cranium
        self.w = _curve([(0, .004), (.012, .040 + .06 * jaw), (.045, .092 + .08 * jaw), (.13, .200 + .06 * jaw + c * .6), (.26, .302 + .03 * jaw + c), (.42, .365 + c * .4), (.58, .385 * k), (.74, .365 * k), (.87, .275 * k), (.955, .155 * k), (1, .012)])
        self.front = _curve([(0, -.335), (.012, -.366), (.045, -.386), (.12, -.392), (.22, -.402), (.33, -.412), (.44, -.408), (.55, -.425), (.68, -.425), (.80, -.365), (.90, -.255), (.965, -.13), (1, .035)])
        self.back = _curve([(0, -.327), (.015, -.285), (.05, -.20), (.12, -.05), (.22, .12), (.33, .28), (.46, .385 * k), (.60, .43 * k), (.74, .41 * k), (.86, .32 * k), (.955, .19 * k), (1, .055)])
        self.nose = nose
        zs = [(.5 - .5 * math.cos(math.pi * i / rows)) * .55 + .45 * i / rows for i in range(rows + 1)]
        v = [self.point(6.283185 * j / segments, z, 0, True) for z in zs for j in range(segments)]
        f = [(i * segments + j, i * segments + (j + 1) % segments, (i + 1) * segments + (j + 1) % segments, (i + 1) * segments + j) for i in range(rows) for j in range(segments)]
        f += [tuple(range(segments))[::-1], tuple(range(rows * segments, (rows + 1) * segments))]
        self.mesh = build.add(name, v, f, material=material)

    def local(self, a, z, features=False):
        """Angle a round the head (0 the middle of the face, 90 degrees the character's left), height z from chin 0 to crown 1."""
        zz = max(0, min(1, z)); w, fr, bk = self.w(zz), self.front(zz), self.back(zz)
        mid = fr + min(w * 1.05, (bk - fr) * .5) if bk - fr > 1e-6 else fr
        s, c = math.sin(a), math.cos(a); p = 2 / 2.35
        x = w * math.copysign(abs(s) ** p, s)
        y = mid - (mid - fr) * abs(c) ** p if c > 0 else mid + (bk - mid) * abs(c) ** p
        if features and c > 0:
            g = lambda x0, z0, sx, sz: math.exp(-((x - x0) / sx) ** 2 - ((z - z0) / sz) ** 2)
            y -= self.nose * (.034 * g(0, .305, .026, .026) + .014 * g(0, .36, .022, .060)) - .016 * (g(.165, .42, .085, .075) + g(-.165, .42, .085, .075))
            y -= .010 * (g(.20, .25, .08, .07) + g(-.20, .25, .08, .07)) + .008 * g(0, .165, .05, .02) - .010 * g(0, .125, .06, .018)
        return Vector((x, y, z))

    def point(self, a, z, out=0.0, features=False):
        """The same in world space, pushed out by `out` head heights."""
        p = self.local(a, z, features)
        if out:
            n = Vector((p.x * 1.05, p.y - .0, (z - .52) * (1.0 if z > .52 else .15)))
            p = p + n.normalized() * out
        return self.at + p * self.size

    def on_face(self, x, z, lift=0.0):
        """Project a drawing (x right of the middle, z up from the chin, in head heights) straight back onto the face."""
        o = self.at + Vector((x, -2, z)) * self.size
        ok, p, n, _ = self.mesh.ray_cast(o, Vector((0, 1, 0)))
        if not ok: p, n = self.at + Vector((x, self.front(max(0, min(1, z))) * .6, z)) * self.size, Vector((0, -1, 0))
        return p + Vector((0, -1, 0)) * lift * self.size

    def decal(self, name, outline, material, lift, rings=6):
        """A flat drawn shape, any simple outline that can see its own middle, laid on the face. Stack them with growing lift: 0.004, 0.006 ..."""
        n = len(outline); cx, cz = sum(p[0] for p in outline) / n, sum(p[1] for p in outline) / n
        v = [self.on_face(cx, cz, lift)] + [self.on_face(cx + (x - cx) * r / rings, cz + (z - cz) * r / rings, lift) for r in range(1, rings + 1) for x, z in outline]
        f = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)] + [(1 + (r - 1) * n + i, 1 + r * n + i, 1 + r * n + (i + 1) % n, 1 + (r - 1) * n + (i + 1) % n) for r in range(1, rings) for i in range(n)]
        o = build.add(name, v, f, material=material)
        if sum(p.normal.y for p in o.data.polygons) > 0: o.data.flip_normals()
        return o

    def stroke(self, name, line, widths, material, lift, steps=8):
        """A pen stroke on the face with a width at each point: lashes, brows, mouth, wrinkles."""
        P = [Vector((x, z, 0)) for x, z in line]; L = build.spline(P, steps); m = len(L) - 1; A, B = [], []
        for i, p in enumerate(L):
            t = i / m * (len(widths) - 1); k = min(int(t), len(widths) - 2); w = widths[k] + (widths[k + 1] - widths[k]) * (t - k)
            d = (L[min(i + 1, m)] - L[max(i - 1, 0)]).normalized(); q = Vector((-d.y, d.x, 0)) * w / 2; A.append(p + q); B.append(p - q)
        v = [self.on_face(q.x, q.y, lift) for q in A + B]
        o = build.add(name, v, [(i, i + 1, m + 2 + i, m + 1 + i) for i in range(m)], material=material)
        if sum(p.normal.y for p in o.data.polygons) > 0: o.data.flip_normals()
        return o


def _clip(poly, by):
    """Cut a polygon to the inside of a convex one, both anticlockwise."""
    for i in range(len(by)):
        a, b = by[i], by[(i + 1) % len(by)]; inside = lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0
        out = []
        for j in range(len(poly)):
            p, q = poly[j - 1], poly[j]; ip, iq = inside(p), inside(q)
            if ip != iq:
                d1 = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]); d2 = (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0]); t = d1 / (d1 - d2)
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
            if iq: out.append(q)
        poly = out
        if not poly: return []
    return poly


def eyes(head, m, x=.168, z=.40, width=.165, height=.175, tilt=4, look=(0, 0), open=1.0, brow=.16, brow_tilt=6, lash=.024):
    """Drawn anime eyes in layers: white, iris with a lit lower half, pupil, two glints, a heavy upper lash with a flick, a light lower lash,
    the fold of the lid and a brow. m: a dict of materials (white, iris, iris_low, pupil, glint, lash, brow). look moves the irises, from
    -1 to 1. open: 1 wide, 0.5 calm, 0 closed (a single curved lash)."""
    made = []; oval = lambda cx, cz, a, b, n=40: [(cx + a * math.cos(6.283185 * i / n), cz + b * math.sin(6.283185 * i / n)) for i in range(n)]
    for s, side in ((1, 'L'), (-1, 'R')):
        ct, st = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))

        def put(u, v):                                      # u outward from the nose, v up, in eye widths and heights
            a, b = u * width / 2, v * height / 2; a, b = a * ct - b * st, a * st + b * ct
            return s * (x + a), z + b
        if open <= .08:
            made.append(head.stroke('lash.' + side, [put(u, .10 - .42 * (1 - u * u)) for u in (-.95, -.5, 0, .5, .95, 1.12)], [.2 * lash, .8 * lash, lash, lash, .7 * lash, .1 * lash], m['lash'], .012)); top = .2
        else:
            hi, lo = .92 * open + .02, .88
            up = lambda u: hi * (1 - abs(u) ** 2.5) ** .62 - .10 * (u < 0) * abs(u); dn = lambda u: -lo * (1 - abs(u) ** 2.2) ** .75
            ring = [put(u, dn(u)) for u in [-.93 + 1.86 * i / 22 for i in range(23)]] + [put(u, up(u)) for u in [.93 - 1.86 * i / 22 for i in range(23)]]
            if s < 0: ring = ring[::-1]
            made.append(head.decal('eye white.' + side, ring, m['white'], .004))
            ix, iz = s * x + look[0] * .026 - s * .008, z + look[1] * .02 + .002; a, b = width * .355, height * .455
            for nm, sh, mat, lift in (('iris', oval(ix, iz, a, b), 'iris', .0060), ('iris light', oval(ix, iz - b * .34, a * .80, b * .60), 'iris_low', .0074), ('pupil', oval(ix, iz + b * .06, a * .42, b * .46), 'pupil', .0088),
                                      ('iris top', [(ix + a * math.cos(t), iz + b * (math.sin(t) if math.sin(t) > .30 else .30 + .16 * (1 - abs(math.cos(t))))) for t in [6.283185 * i / 48 for i in range(48)]], 'pupil', .0080)):
                c = _clip(sh, ring)
                if len(c) > 2: made.append(head.decal(f'{nm}.{side}', c, m[mat], lift))
            for nm, gx, gz, r in (('glint', -.36, .42, .30), ('glint low', .42, -.46, .15)):
                made.append(head.decal(f'{nm}.{side}', oval(ix + gx * a, iz + gz * b, a * r, b * r * 1.05, 24), m['glint'], .0125, 3))
            made.append(head.stroke('lash.' + side, [put(u, v) for u, v in ((-1.0, up(-.93) - .16), (-.8, up(-.8) + .02), (-.35, up(-.35) + .05), (.2, up(.2) + .05), (.7, up(.7) + .04), (.97, up(.9) - .04), (1.24, up(.93) - .10))], [.15 * lash, .75 * lash, lash, 1.1 * lash, 1.25 * lash, 1.1 * lash, .05 * lash], m['lash'], .0140))
            made.append(head.stroke('lower lash.' + side, [put(u, dn(u) - .03) for u in (.05, .35, .65, .90)], [.02 * lash, .30 * lash, .40 * lash, .15 * lash], m['lash'], .0110)); top = hi
            made.append(head.stroke('fold.' + side, [put(u, up(u * .92) + .27) for u in (-.55, -.1, .4, .85)], [.03 * lash, .22 * lash, .25 * lash, .04 * lash], m.get('fold', m['lash']), .0110))
        bz = z + height * .5 * max(top, .5) + brow * .42; bt = math.tan(math.radians(brow_tilt))
        made.append(head.stroke('brow.' + side, [(s * (x + (u - .02) * width * .62), bz - (u * u) * .020 - u * .5 * bt * width) for u in (-1, -.4, .3, 1)], [.013, .017, .014, .002], m['brow'], .012))
    return made


def mouth(head, m, z=.165, width=.075, smile=.5, open=0.0, x=0.0):
    """m: dict(line=, inside=, tongue=). open 0 is a line, 1 a happy open mouth."""
    c = lambda u: z + smile * .030 * (u * u - .45)
    if open <= 0: return [head.stroke('mouth', [(x + u * width / 2, c(u)) for u in (-1, -.5, 0, .5, 1)], [.002, .0062, .0052, .0062, .002], m['line'], .010)]
    h = width * .72 * open; U = [-1 + 2 * i / 20 for i in range(21)]
    top, low = [(x + u * width / 2, c(u)) for u in U], [(x + u * width / 2 * .98, c(u) - h * (1 - abs(u) ** 2.4) ** .7) for u in reversed(U)]
    ring = (top + low)[::-1]; lo = lambda u: c(u) - h * (1 - abs(u) ** 2.4) ** .7 + .001
    V = [-.60 + 1.2 * i / 14 for i in range(15)]; t = [(x + u * width / 2, lo(u)) for u in V] + [(x + u * width / 2, lo(u) + h * .42 * (1 - (u / .61) ** 2)) for u in reversed(V)]
    return [head.decal('mouth', ring, m['inside'], .006), head.decal('tongue', t, m['tongue'], .008), head.stroke('lip', top[::4] + [top[-1]], [.003, .0075, .0075, .003], m['line'], .011)]


def nose(head, material, z=.300, size=1.0, side=1):
    """The nose of a drawn face: one short tick on the shadow side. Give the head nose=0.4 and soften its normals, so that no crumbs of shading
    collect round it."""
    return [head.stroke('nose', [(side * .004 * size, z + .030 * size), (side * .015 * size, z + .006 * size), (side * .002 * size, z - .004 * size)], [.001, .0075 * size, .002], material, .010)]


def ears(head, material, inner=None, size=.17, z=.36):
    out = []
    for s, n in ((1, 'L'), (-1, 'R')):
        P = [head.at + Vector((s * x, y, z + dz)) * head.size for x, y, dz in ((.352, .02, -.085), (.392, .035, -.02), (.418, .06, .06), (.400, .075, .10))]
        o = build.tube('ear.' + n, P, [r * head.size * size / .17 for r in (.022, .046, .058, .030)], 20, flat=.42, face=(s * .85, -.55, 0), steps=6, material=material); out.append(o)
        if inner:
            Q = [p + Vector((s * .010, -.022, 0)) * head.size for p in P[1:]]; out.append(build.tube('ear in.' + n, Q, [r * head.size for r in (.012, .030, .010)], 14, flat=.3, face=(s * .85, -.55, 0), steps=6, material=inner))
    return out


# ------------------------------------------------------------------ hair
def lock(name, points, width, thick=.35, out=None, tip=.02, root=.55, full=.38, steps=7, material=None):
    """One lock: a blade with a ridge along its back, so light breaks along its length, ending in a point. out: a function(point) giving the
    direction away from the head. width at its widest; full: where along the length that is."""
    L = build.spline([Vector(p) for p in points], steps); n = len(L) - 1
    sec = [(-1, 0), (-.72, .42), (-.30, .82), (0, 1), (.30, .82), (.72, .42), (1, 0), (.5, -.45), (0, -.55), (-.5, -.45)]; k = len(sec); v = []
    for i, p in enumerate(L):
        u = i / n; d = (L[min(i + 1, n)] - L[max(i - 1, 0)]).normalized()
        w = width / 2 * (root + (1 - root) * math.sin(math.pi / 2 * min(1, u / full)) if u < full else tip + (1 - tip) * math.cos(math.pi / 2 * (u - full) / (1 - full)) ** .72)
        o = (out(p) if out else Vector((0, -1, 0))); o = (o - d * o.dot(d)); o = o.normalized() if o.length > 1e-6 else Vector((0, 0, 1)); s = d.cross(o)
        v += [p + s * a * w + o * b * w * thick for a, b in sec]
    f = [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(n) for j in range(k)] + [tuple(range(k))[::-1], tuple(range(n * k, (n + 1) * k))]
    o = build.add(name, v, f, material=material); build._outward(o)
    return o


def on_head(head, a0, a1, z0, z1, lift=.05, drop=0.0, flick=0.0, points=8):
    """A path over the skull from angle a0, height z0 to a1, z1 (degrees, head heights), then `drop` head heights straight down, with the end
    turned outward by `flick`. This is how hair falls: it hugs the skull, then hangs."""
    P = []
    for i in range(points):
        t = i / (points - 1); e = t * t * (3 - 2 * t)
        P.append(head.point(math.radians(a0 + (a1 - a0) * e), z0 + (z1 - z0) * (t ** 1.25), lift * (.55 + .45 * min(1, 2.5 * t))))
    if drop:
        q = P[-1]; o = Vector((q.x - head.at.x, q.y - head.at.y, 0)).normalized()
        for i in range(1, 6): t = i / 5; P.append(q + Vector((0, 0, -drop * head.size * t)) + o * head.size * (flick * t ** 3 + .02 * math.sin(math.pi * t)))
    elif flick:
        q = P[-1]; P[-1] = q + Vector((q.x - head.at.x, q.y - head.at.y, 0)).normalized() * flick * head.size
    return P


def hair(head, material, fringe=7, fringe_z=.52, part=.12, length=.12, back=11, sides=True, width=.20, lift=.055, flick=.05, seed=2, wild=.5):
    """A whole head of hair in the order it is drawn: a cap, the back, the sides that frame the face, then the fringe on top. part: where the
    parting is, -1 to 1 across the forehead. length: how far it hangs below the jaw. Change fringe and sides by hand with lock(on_head(...)):
    three sizes of lock, few big ones, some middle, a few thin strays, read as designed. Equal ones read as a comb."""
    r = random.Random(seed); S = head.size; made = []
    out = lambda p: Vector((p.x - head.at.x, p.y - head.at.y, max(0, p.z - head.at.z - .55 * S) * 1.1))
    N, M = 64, 26; v = []; hl = lambda a: .74 if abs(a) < .62 else .74 - .26 * min(1, (abs(a) - .62) / .75)      # the cap stops at the hairline
    for i in range(M + 1):
        for j in range(N):
            a = 6.283185 * j / N; a = a - 6.283185 if a > math.pi else a; lo = hl(a) - (.30 * min(1, max(0, abs(a) - 1.75)))
            v.append(head.point(a, lo + (1.0 - lo) * (i / M) ** .85, lift * .62 * min(1, .25 + i / 5)))
    cap = build.add('hair cap', v, [(i * N + j, i * N + (j + 1) % N, (i + 1) * N + (j + 1) % N, (i + 1) * N + j) for i in range(M) for j in range(N)] + [tuple(range(M * N, (M + 1) * N))], material=material); made.append(cap)
    crown = 172                                             # everything grows from a whorl at the back of the crown
    for i in range(back):
        t = i / (back - 1) * 2 - 1; a = 180 + t * 92; big = 1.25 if i % 2 == 0 else .9
        made.append(lock(f'back.{i}', on_head(head, 180 + t * 60, a, .975, .50, lift * (.95 + .25 * (i % 2)), .50 + length + r.uniform(-.06, .06) * wild + .06 * (1 - abs(t)), -flick * r.uniform(.6, 2.2)), width * big * S * 1.55, .24, out, material=material))
    if sides:
        for s in (1, -1):
            for k, (a, z1, d, w) in enumerate(((98, .50, .50 + length + .03, 1.45), (78, .50, .50 + length - .03, 1.15), (62, .54, .40 + length * .8, .62))):
                made.append(lock(f'side.{k}{"L" if s > 0 else "R"}', on_head(head, s * (crown - 70 - 8 * k), s * a, .965, z1, lift * (1.25 + .16 * k), max(d, .02), -flick * (1.6 - .5 * k)), width * w * S, .26, out, material=material))
    p0 = part * 34
    for i in range(fringe):
        t = (i + .5) / fringe * 2 - 1; a = t * 52; side = 1 if a > p0 else -1; reach = abs(a - p0) / 60
        big = (1.30, .80, 1.08)[i % 3]; z1 = fringe_z - .13 * reach + r.uniform(-.02, .02) * wild - (.035 if i % 3 == 0 else 0)
        made.append(lock(f'fringe.{i}', on_head(head, p0 + side * 14 + (a - p0) * .35, a + side * 9 * (.4 + reach), .968, z1, lift * (1.55 + .22 * (i % 2)), 0, -.035), width * big * S * 1.16, .30, out, root=.60, full=.40, material=material))
    return made


# ------------------------------------------------------------------ body and clothes
class Body:
    pass


def body(height=1.6, heads=6.0, shoulders=1.0, hips=1.0, limbs=1.0, material=None, voxel=None, arms=38, name='body'):
    """A neutral base figure without a head, in a relaxed A-pose, fused to one skin from soft volumes. heads: 7.5 real adult, 6 to 6.5 anime,
    4 to 5 young or stylised, 2.5 to 3 chibi: limbs shorten and thicken by themselves. Returns .mesh, .joints {name: point} and .bones
    ({name: (head, tail, parent)}, ready for motion.rig)."""
    H = height; hd = H / heads; q = min(1.0, max(0.0, (heads - 2.5) / 4.5)); b = Body(); J = {}
    neck = H - hd * .98; chest_w = hd * (.62 + .22 * q) * shoulders; fat = 1.45 - .45 * q
    J['neck'] = Vector((0, .02 * hd, neck)); crotch = H * (.30 + .175 * q); J['hips'] = Vector((0, 0, crotch + hd * .12)); J['chest'] = Vector((0, .01 * hd, crotch + (neck - crotch) * .62)); J['waist'] = Vector((0, 0, crotch + (neck - crotch) * .33))
    sh = neck - hd * (.10 + .10 * q); arm = (neck - crotch) * (.98 + .10 * q); aa = math.radians(arms); d = Vector((math.cos(aa), 0, -math.sin(aa)))
    for s, n in ((1, 'L'), (-1, 'R')):
        D = Vector((d.x * s, 0, d.z)); S = Vector((s * chest_w * .72, .02 * hd, sh)); J['shoulder.' + n] = S; J['elbow.' + n] = S + D * arm * .47 + Vector((0, .012 * hd, 0)); J['wrist.' + n] = S + D * arm * .90; J['hand.' + n] = S + D * arm * 1.12
        L = Vector((s * hd * (.22 + .10 * q) * hips, 0, crotch + hd * .03)); J['hip.' + n] = L; J['knee.' + n] = Vector((L.x * 1.02, -.02 * hd, crotch * .53)); J['ankle.' + n] = Vector((L.x * 1.04, .02 * hd, hd * (.055 + .085 * limbs * fat))); J['toe.' + n] = Vector((L.x * 1.16, -.34 * hd * (.7 + .3 * q), hd * (-.009 + .069 * limbs * fat)))      # thick feet stand higher, so the soles stay on the ground
    T = hd * limbs * 1.12; balls = []; gap = hd * .055       # each leg stays this far from the middle, so the two never melt into one skin

    def part(x, r):
        """Where a leg's ball goes and how wide it is: its outer side stays where the build puts it, its inner side keeps the gap. On short,
        thick builds the legs would otherwise overlap, fuse from hip to ankle, and could never move apart."""
        if abs(x) - r >= gap: return x, r
        out = abs(x) + r; return math.copysign((out + gap) / 2, x), (out - gap) / 2

    def limb(a, c, r0, r1, bulge=0, k=12, flat=(1, 1, 1), leg=False):
        for i in range(k + 1):
            t = i / k; r = r0 + (r1 - r0) * t + bulge * math.sin(math.pi * min(1, t * 1.5)) * r0; p = a.lerp(c, t); rx = r * flat[0]
            if leg: p.x, rx = part(p.x, rx)
            balls.append((p, (rx, r * flat[1], r * flat[2])))
    limb(J['neck'] + Vector((0, 0, hd * .16)), J['neck'] - Vector((0, 0, hd * .12)), .155 * T * fat ** .3, .175 * T, k=6)
    wide = _curve([(0, .46), (.10, .50), (.24, .45), (.38, .385), (.55, .44), (.72, .50), (.84, .49), (.93, .36), (1, .26)]); deep = _curve([(0, .33), (.10, .37), (.24, .33), (.38, .295), (.55, .335), (.72, .36), (.84, .32), (.93, .25), (1, .20)])
    for i in range(27):                                     # layers close enough together to melt into one form
        t = i / 26; z = crotch + hd * .04 + (neck - crotch - hd * .02) * t; g = (hips + (shoulders - hips) * min(1, max(0, t * 1.6 - .3))) * (.80 + .20 * q); X = hd * wide(t) * g
        for u in (-1, -.5, 0, .5, 1): balls.append((Vector((u * X * .46, .01 * hd, z)), (X * .54, hd * deep(t) * (.92 if u else 1) * (.80 if abs(u) == 1 else 1), hd * .16)))
    for s, n in ((1, 'L'), (-1, 'R')):
        limb(J['shoulder.' + n] - Vector((s * hd * .16, 0, -hd * .02)), J['shoulder.' + n], .16 * T, .165 * T * fat ** .5, k=4)
        limb(J['shoulder.' + n], J['elbow.' + n], .150 * T * fat, .112 * T * fat, .05); limb(J['elbow.' + n], J['wrist.' + n], .118 * T * fat, .078 * T * fat, .08)
        w, h = J['wrist.' + n], J['hand.' + n]; limb(w, w.lerp(h, .62), .085 * T * fat, .115 * T * fat, k=5, flat=(1, .62, 1)); limb(w.lerp(h, .55), h, .108 * T * fat, .070 * T * fat, k=5, flat=(1, .58, 1))
        limb(w.lerp(h, .15), w.lerp(h, .62) + Vector((0, -.15 * T, .0)), .048 * T * fat, .040 * T * fat, k=5)
        limb(J['hip.' + n], J['knee.' + n], .235 * T * fat ** .7, .150 * T * fat, .04, 16, leg=True); limb(J['knee.' + n], J['ankle.' + n], .155 * T * fat, .095 * T * fat, .16, 16, leg=True)
        limb(J['ankle.' + n] + Vector((0, .07 * hd, -.05 * hd)), J['toe.' + n], .105 * T * fat, .085 * T * fat, k=8, flat=(1, 1, .72), leg=True)
        for joint, r in (('hip', .235 * T * fat ** .7), ('knee', .155 * T * fat), ('ankle', .105 * T * fat), ('toe', .085 * T * fat)):      # the bones run through the middle of the leg as built
            J[f'{joint}.{n}'].x = part(J[f'{joint}.{n}'].x, r)[0]
    b.mesh = build.blob(name, balls, voxel or hd * .035, 14, material); b.joints, b.head_size, b.neck_top = J, hd, neck
    B = {'root': (Vector((0, 0, 0)), Vector((0, .2 * hd, 0)), None), 'hips': (J['hips'], J['waist'], 'root'), 'spine': (J['waist'], J['chest'], 'hips'), 'chest': (J['chest'], J['neck'], 'spine'), 'neck': (J['neck'], Vector((0, 0, neck + hd * .1)), 'chest'), 'head': (Vector((0, 0, neck + hd * .1)), Vector((0, 0, H)), 'neck')}
    for n in 'LR':
        for bone, a, c, p in (('upper arm', 'shoulder', 'elbow', 'chest'), ('forearm', 'elbow', 'wrist', 'upper arm.' + n), ('hand', 'wrist', 'hand', 'forearm.' + n), ('thigh', 'hip', 'knee', 'hips'), ('shin', 'knee', 'ankle', 'thigh.' + n), ('foot', 'ankle', 'toe', 'shin.' + n)): B[f'{bone}.{n}'] = (J[f'{a}.{n}'], J[f'{c}.{n}'], p)
    b.bones = B
    return b


def garment(source, where, gap, name='garment', thickness=None, flare=None, smooth=6, material=None):
    """Clothes grown from the body: copy the skin where where(point) is true, lift it by `gap`, even out the wrinkles of the body beneath, give
    it a thickness. flare(point) returns a new point, to widen a hem or a sleeve. Copy the skin weights with it, and it follows the rig."""
    M = source.matrix_world; me = source.data; keep = [p for p in me.polygons if all(where(M @ me.vertices[i].co) for i in p.vertices)]
    for _ in range(4):                                      # drop the teeth that a straight cut leaves along the edge
        cnt = {}
        for p in keep:
            for k in p.edge_keys: cnt[k] = cnt.get(k, 0) + 1
        keep = [p for p in keep if sum(cnt[k] == 1 for k in p.edge_keys) < 2]
    up = {}                                                 # and scraps of a hand or foot that happened to be in range

    def find(i):
        while up.setdefault(i, i) != i: up[i] = up[up[i]]; i = up[i]
        return i
    for p in keep:
        for i in p.vertices[1:]: up[find(i)] = find(p.vertices[0])
    size = {}
    for p in keep: k = find(p.vertices[0]); size[k] = size.get(k, 0) + 1
    if not size: raise ValueError(name + ': nothing of the body is inside that range')
    keep = [p for p in keep if size[find(p.vertices[0])] > .12 * max(size.values())]
    used = sorted({i for p in keep for i in p.vertices}); new = {i: k for k, i in enumerate(used)}
    P = [M @ (me.vertices[i].co + me.vertices[i].normal * gap) for i in used]; F = [tuple(new[i] for i in p.vertices) for p in keep]
    nb = [set() for _ in P]; ec = {}
    for f in F:
        for a, c in zip(f, f[1:] + f[:1]): nb[a].add(c); nb[c].add(a); ec[(min(a, c), max(a, c))] = ec.get((min(a, c), max(a, c)), 0) + 1
    rim = {}
    for (a, c), k in ec.items():
        if k == 1: rim.setdefault(a, []).append(c); rim.setdefault(c, []).append(a)
    for _ in range(smooth * 3):                             # the hem is smoothed along itself, or it would creep and fray
        P = [p if len(rim.get(i, (0, 0))) != 2 else (p + sum((P[j] for j in (rim[i] if i in rim else nb[i])), Vector()) / len(rim[i] if i in rim else nb[i])) / 2 for i, p in enumerate(P)]
    if flare: P = [Vector(flare(p)) for p in P]
    o = build.add(name, P, F, material=material); build.solidify(o, thickness or gap * .6, 1)
    return o
