"""A modelled face: real openings for the eyes and the mouth, eyeballs behind lids that have thickness, a nose with wings and nostrils, lips
that roll in to a mouth with teeth and a tongue. figure.py draws a face on a smooth head; this one builds it.

    import face3d
    h = face3d.Face(size=.24, at=(0, 0, 1.36), material=skin, inside=mouth_red)          # the skin, one mesh
    h.eyeballs(face3d.eye_material('eye', iris='#7a4d30')); h.lashes(dark); h.brows(brown); h.ears(skin); h.teeth(white); h.tongue(pink)
    h.shape('laugh', open=0, mouth='laugh')                                              # a shape key: same points, another expression

Head units as in figure.py: x from the middle, z from the chin (0) to the crown (1), the face looks along -Y. The mesh is quads in rings round
each eye and the mouth, and every expression has the same points in the same order, so expressions become shape keys and the face can be rigged."""
import math, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'face3d.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
import build, figure

TAU = 2 * math.pi
def _ease(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def _smin(a, b, k): h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)          # the nearer to the viewer of two surfaces, blended
def _pick(knots):
    """A smooth curve through [(z, value) ...] that takes whole arrays."""
    f = figure._curve(knots); X = np.linspace(knots[0][0], knots[-1][0], 1500); Y = np.array([f(x) for x in X]); L = 45; k = np.hanning(2 * L + 1); k /= k.sum()
    Y = np.convolve(np.r_[2 * Y[0] - Y[L:0:-1], Y, 2 * Y[-1] - Y[-2:-L - 2:-1]], k, 'valid'); return lambda x: np.interp(x, X, Y)

MOUTHS = dict(                                                                          # half width, height of the line, lift of the corners, how far the middle opens up and down
    calm=dict(w=.096, z=.170, curl=.010, up=.0012, low=.0012), firm=dict(w=.078, z=.152, curl=-.009, up=.0010, low=.0010), smile=dict(w=.112, z=.166, curl=.024, up=.0014, low=.0014),
    talk=dict(w=.080, z=.160, curl=.004, up=.012, low=.030), shout=dict(w=.092, z=.168, curl=.006, up=.026, low=.084), laugh=dict(w=.118, z=.172, curl=.036, up=.004, low=.088))


class Face(figure.Head):
    """w, front, back: outline of the head as [(height, value) ...], measured off a front and a side view.
    eye: x, z of the middle, w and h half sizes of the opening, ball the radius of the eyeball, lid the thickness of the upper lid.
    nose: tip how far it stands out, z its height, wing the half width at the nostrils, bridge the half width between the eyes.
    eye slant: how far the opening turns to the side of the head, so that it still shows in profile. nose wings: 1 modelled, 0 none.
    lips: fullness. cheek, brow, chin, socket: how strongly each plane is cut. fold: the creases of lids and cheeks. short: how much the chin is
    drawn up. style: a name in STYLES, defaults for all of these: 'natural', or 'anime' for smooth, simple planes. open: 1 awake, 0 shut. mouth: a name in MOUTHS or a dict.
    detail, rings: for a game, detail=.2 with rings=dict(eye=(1, 4, 4), mouth=(1, 5, 5)) is about 6,500 triangles and keeps every expression."""
    EYE = dict(x=.173, z=.432, w=.080, h=.058, ball=.112, lid=.013, low=.62, tilt=0.0, slant=0.0)
    NOSE = dict(tip=.078, z=.300, wing=.050, bridge=.022, turn=.010, wings=1.0, pit=1.0)
    STYLES = dict(natural=dict(lips=1.0, cheek=1.0, brow=1.0, chin=1.0, socket=1.0, fold=1.0, short=0.0),
                  anime=dict(lips=.30, cheek=.22, brow=.25, chin=.35, socket=.35, fold=0.0, short=.022, eye=dict(w=.075, h=.060, lid=.007, low=.35, slant=.36), nose=dict(tip=.062, wing=.040, bridge=.030, wings=.22, pit=.35, turn=.014),
                             front=[(0, -.262), (.012, -.304), (.045, -.334), (.10, -.346), (.16, -.362), (.24, -.380), (.33, -.390), (.42, -.392), (.52, -.410), (.66, -.420), (.76, -.396), (.84, -.340), (.91, -.258), (.96, -.165), (.99, -.070), (1, .035)],
                             back=[(0, -.215), (.015, -.18), (.05, -.10), (.12, .01), (.22, .15), (.33, .29), (.46, .385), (.60, .43), (.74, .405), (.84, .340), (.91, .265), (.96, .185), (.99, .105), (1, .055)],
                             w=[(0, .018), (.005, .046), (.014, .076), (.045, .122), (.10, .182), (.16, .234), (.26, .284), (.36, .298), (.46, .302), (.56, .320), (.66, .335), (.75, .327), (.84, .288), (.92, .212), (.97, .132), (.993, .062), (1, .012)]))
    RINGS = dict(eye=(7, 13, 5), mouth=(6, 16, 7))                                                      # rings out to the window, over the lid or lip, and inward past the edge
    W = [(0, .004), (.012, .050), (.045, .098), (.10, .168), (.16, .228), (.26, .280), (.36, .296), (.46, .302), (.56, .320), (.66, .335), (.75, .327), (.84, .288), (.92, .212), (.97, .132), (.993, .062), (1, .012)]
    FRONT = [(0, -.318), (.012, -.352), (.045, -.374), (.10, -.372), (.16, -.384), (.24, -.394), (.33, -.398), (.42, -.394), (.52, -.414), (.66, -.420), (.76, -.396), (.84, -.340), (.91, -.258), (.96, -.165), (.99, -.070), (1, .035)]
    BACK = [(0, -.310), (.015, -.27), (.05, -.18), (.12, -.03), (.22, .14), (.33, .29), (.46, .385), (.60, .43), (.74, .405), (.84, .340), (.91, .265), (.96, .185), (.99, .105), (1, .055)]

    def __init__(self, size=.24, at=(0, 0, 0), material=None, inside=None, w=None, front=None, back=None, eye=None, nose=None, lips=None, cheek=None, brow=None, chin=None, socket=None, fold=None, short=None, open=1.0, mouth='calm', name='head', detail=1.0, style='natural', rings=None):
        self.size, self.at, self.name = size, Vector(at), name; D = self.STYLES[style]; w, front, back = w or D.get('w'), front or D.get('front'), back or D.get('back')
        self.w, self.front, self.back = (_pick(k or d) for k, d in ((w, self.W), (front, self.FRONT), (back, self.BACK)))
        self.eye, self.nose3 = {**self.EYE, **D.get('eye', {}), **(eye or {})}, {**self.NOSE, **D.get('nose', {}), **(nose or {})}; self.k = {n: D[n] if v is None else v for n, v in dict(lips=lips, cheek=cheek, brow=brow, chin=chin, socket=socket, fold=fold, short=short).items()}; self.expr = dict(open=open, mouth=mouth)
        self.RINGS = {**self.RINGS, **(rings or {})}; self._grid(detail); P = self.points = self._points(**self.expr); self.masks = self._last
        self.mesh = build.add(name, self._world(P), self.faces, material=material)
        if inside: self.mesh.data.materials.append(inside); self.mesh.data.polygons.foreach_set('material_index', self.in_mouth)
        build._outward(self.mesh) if self._volume(P) < 0 else None

    # ------------------------------------------------------------ the plain head
    def _plain(self, a, z):
        zz = np.clip(z, 0, 1); w, fr, bk = self.w(zz), self.front(zz), self.back(zz); mid = fr + np.minimum(w * 1.05, (bk - fr) * .5); s, c = np.sin(a), np.cos(a)
        e = np.where(c > 0, 2 / (1.72 + .58 * _ease((zz - .04) / .40)), 2 / 2.35)                         # the jaw runs to a chin, the brow is broader
        return w * np.sign(s) * np.abs(s) ** e, np.where(c > 0, mid - (mid - fr) * np.abs(c) ** e, mid + (bk - mid) * np.abs(c) ** e)
    def _base(self, x, z):
        """Depth of the plain head behind a point of the front view."""
        zz = np.clip(z, 0, 1); w, fr, bk = self.w(zz), self.front(zz), self.back(zz); mid = fr + np.minimum(w * 1.05, (bk - fr) * .5); e = 2 / (1.72 + .58 * _ease((zz - .04) / .40))
        s = np.clip(np.abs(x) / np.maximum(w, 1e-6), 0, 1) ** (1 / e); return mid - (mid - fr) * np.sqrt(np.maximum(0, 1 - s * s)) ** e
    def local(self, a, z, features=False):
        x, y = self._plain(np.float64(a), np.float64(z))
        if features and math.cos(a) > 0: y = self.surface(x, z)
        return Vector((float(x), float(y), z))

    # ------------------------------------------------------------ the planes of the face
    def ball(self, x, z, grow=0.0):
        """Depth of the front of the eyeball at a point of the front view."""
        E = self.eye; r = E['ball'] + grow; q = (np.abs(x) - E['x']) ** 2 + ((z - E['z']) * 1.0) ** 2; return self._ball_y - np.sqrt(np.maximum(1e-6, r * r - np.minimum(q, r * r * .98))) + .25 * _ease((np.sqrt(q) / r - .83) / .22) + E['slant'] * (np.abs(x) - E['x'])      # beyond its rim it falls away
    @property
    def _ball_y(self): E = self.eye; return float(self._base(np.float64(E['x']), np.float64(E['z']))) + E['ball'] + .005
    def _planes(self, x, z):
        """The plain head with its planes: brow, sockets, cheeks, nose, the mound of the mouth, chin."""
        k, N, E = self.k, self.nose3, self.eye; g = lambda x0, z0, sx, sz: np.exp(-((x - x0) / sx) ** 2 - ((z - z0) / sz) ** 2); ax = np.abs(x); b = lambda x0, z0, sx, sz: np.exp(-((ax - x0) / sx) ** 2 - ((z - z0) / sz) ** 2)
        y = self._base(x, z); d = 0; ez, ex = E['z'], E['x']
        d = d - k['socket'] * (.020 * b(ex - .01, ez + .012, .100, .066) + .020 * b(ex * .47, ez + .022, .030, .040)) + k['brow'] * .016 * b(ex, ez + .128, .105, .030)
        d = d + k['cheek'] * (.017 * b(.205, ez - .100, .070, .050) - .011 * b(.185, .200, .055, .055)) + k['chin'] * (.020 * g(0, .058, .056, .032) + .007 * b(.120, .085, .060, .040)) + .006 * g(0, .68, .16, .08)
        d = d + .012 * g(0, .165, .100, .055) - k['fold'] * .004 * b(.100, .225, .018, .040)                          # the mound that carries the lips, and the fold beside it
        y = y - d
        # nose: a wedge, a ball at its end and two wings, each a solid of its own, melted together
        zt, tip, wing = N['z'], N['tip'], N['wing']; f0 = float(self._base(np.float64(0), np.float64(zt)))
        H = np.interp(z, [zt - .075, zt - .045, zt - .012, zt + .012, zt + .05, zt + .10, zt + .15, zt + .20, zt + .25], [0, .012, tip * .84, tip * .88, tip * .64, tip * .43, tip * .26, tip * .10, 0]); W = np.interp(z, [zt - .06, zt, zt + .06, zt + .14, zt + .22], [.034, .030, N['bridge'] * 1.05, N['bridge'], N['bridge'] * 1.7])
        y = y - H * np.exp(-np.abs(ax / W) ** 2.3)
        def solid(cx, cy, cz, rx, ry, rz): q = ((ax - cx) / rx) ** 2 + ((z - cz) / rz) ** 2; return np.where(q < 1, cy - ry * np.sqrt(np.maximum(0, 1 - q)), 9.0)
        y = _smin(y, solid(0, f0 - tip * .30, zt + N['turn'] * .5, .034, tip * .70, .032), .016)
        plain = y; y = _smin(y, solid(wing * .66, f0 + .016, zt - .010, wing * .44, tip * .50 + .016, .027), .026); y = plain + (y - plain) * N['wings']
        return _smin(y, self.ball(x, z) - .005, .006)                                                    # skin is never behind the eyeball
    def surface(self, x, z):
        """Depth of the skin with the nose, but without lids and lips, at any point of the front view. Numbers or arrays."""
        return self._planes(np.asarray(x, float), np.asarray(z, float))

    # ------------------------------------------------------------ openings, as rings: ring(q, d) is the closed line d outside the edge
    def _eye_line(self, open_):
        E = self.eye; w, h = E['w'], E['h']; shut = .024 * (1 - open_); lift = np.maximum(open_, 0)
        def edge(q, d):                                                                               # q runs round the opening, 0 at its outer corner
            u, s = np.cos(q), np.sin(q); hi = np.where(s > 0, h * 1.03, h * .93) * lift + .0006 - .0022 * max(0, 1 - float(open_)) ** 6; prof = np.where(s > 0, np.abs(s) ** .84, np.abs(s) ** 1.02)
            x = (w + d * .45) * u; return x, np.sign(s) * (hi * prof + d * np.abs(s) ** .72) + math.tan(math.radians(E['tilt'])) * x + shut * (.55 - u * u) * (d < .05)
        return edge
    def _mouth_line(self, m):
        def edge(q, d):
            u, s = np.cos(q), np.sin(q); H = np.where(s > 0, m['up'], m['low']) * np.abs(s) ** (.85 if m['low'] > .01 else .5); return (m['w'] + d * .75) * u, m['z'] + m['curl'] * (u * u - .35) + np.sign(s) * (H + d * np.abs(s) ** .72)
        return edge

    def _grid(self, detail):
        """Which points there are and which faces join them. It never depends on the expression."""
        E = self.eye; dens = lambda knots, n: np.interp(np.linspace(0, 1, n), (lambda c: c / c[-1])(np.concatenate([[0], np.cumsum(np.interp(np.linspace(knots[0][0], knots[-1][0], 999), *zip(*knots)))])), np.linspace(knots[0][0], knots[-1][0], 1000))
        nz = self.nose3['z']
        self.Z = dens([(0, 2.5), (.04, 1.4), (nz - .075, 1.5), (nz - .055, 4.5), (nz + .035, 3.5), (nz + .07, 1.6), (.56, 1.3), (.64, .8), (.90, 1.1), (.97, 3.0), (1, 9.0)], int(210 * detail))
        half = dens([(0, 4.2), (13, 3.4), (22, 2.2), (75, 1.6), (95, .8), (180, .6)], int(130 * detail)); self.A = np.radians(np.concatenate([-half[:0:-1], half[:-1]]))      # degrees round the head, the seam at the back
        na, nr = len(self.A), len(self.Z); idx = lambda r, a: r * na + a % na; hole = np.zeros((nr - 1, na), bool)
        s_ = lambda x, z: math.asin(min(1, (x / float(self.w(z))) ** ((1.72 + .58 * float(_ease((z - .04) / .40))) / 2))); near = lambda arr, v: int(np.argmin(np.abs(arr - v)))
        self.win = {}
        for nm, sgn in (('eye L', 1), ('eye R', -1)):
            lo, hi = s_(E['x'] - E['w'] - .031, E['z']), s_(min(E['x'] + E['w'] + .031, float(self.w(E['z'])) * .955), E['z']); a0, a1 = sorted((near(self.A, sgn * lo), near(self.A, sgn * hi))); self.win[nm] = (near(self.Z, E['z'] - E['h'] - .052), near(self.Z, E['z'] + E['h'] + .054), a0, a1)
        am = s_(.190, .16); self.win['mouth'] = (near(self.Z, .036), near(self.Z, nz - .066), near(self.A, -am), near(self.A, am))
        F, inside = [], []; self.loops = {}; keep = np.ones(nr * na, bool)
        for r0, r1, a0, a1 in self.win.values(): hole[r0:r1, a0:a1] = True; keep[(np.arange(r0 + 1, r1)[:, None] * na + np.arange(a0 + 1, a1)[None]).ravel()] = False
        new = np.cumsum(keep) - 1; self.keep = keep; F += [tuple(int(new[i]) for i in (idx(r, a), idx(r, a + 1), idx(r + 1, a + 1), idx(r + 1, a))) for r in range(nr - 1) for a in range(na) if not hole[r, a]]
        F += [tuple(int(new[a]) for a in range(na))[::-1], tuple(int(new[idx(nr - 1, a)]) for a in range(na))]; inside += [0] * len(F); at = int(keep.sum())
        for nm, (r0, r1, a0, a1) in self.win.items():
            rim = [(r0, a) for a in range(a0, a1)] + [(r, a1) for r in range(r0, r1)] + [(r1, a) for a in range(a1, a0, -1)] + [(r, a0) for r in range(r1, r0, -1)]; n = len(rim); first = [int(new[idx(*q)]) for q in rim]
            k = sum(self.RINGS[nm.split()[0]]); self.loops[nm] = (np.array([idx(*q) for q in rim]), at, k); prev = first
            for j in range(k):
                cur = list(range(at + j * n, at + j * n + n)); F += [(prev[i], prev[(i + 1) % n], cur[(i + 1) % n], cur[i]) for i in range(n)]; inside += [int(nm == 'mouth' and j >= k - self.RINGS['mouth'][2] + 1)] * n; prev = cur
            at += k * n
            if nm == 'mouth': F.append(tuple(prev)); inside.append(1)                                  # the back of the throat
        self.faces, self.in_mouth, self.count = F, inside, at

    def _points(self, open=1.0, mouth='calm'):
        """Every point for one expression, in head units."""
        m = MOUTHS[mouth] if isinstance(mouth, str) else {**MOUTHS['calm'], **mouth}; self.m = m; E, N = self.eye, self.nose3; a, z = np.meshgrid(self.A, self.Z); a, z = a.ravel(), z.ravel(); x, y = self._plain(a, z); fr = np.cos(a) > 0
        y = np.where(fr, y + (self._planes(x, z) - self._base(x, z)) * _ease(np.cos(a) * 3), y); P = np.stack([x, y, z], 1); full = P.copy(); out = [None]; M = dict(lip=[], lid=[], edge=[], shade=[]); zero = lambda n: np.zeros(n)
        P = P[self.keep]; [v.append(zero(len(P))) for v in M.values()]; out = [P]
        for nm, (rim, _, k) in self.loops.items():
            B = full[rim]; n = len(rim); kind = nm.split()[0]; r_out, r_on, r_in = self.RINGS[kind]; sgn = -1 if nm.endswith('R') else 1
            if kind == 'eye':
                line = self._eye_line(open); cx, cz, hw, hh, d0 = E['x'] * sgn, E['z'], E['w'], E['h'], .040; q = np.arctan2((B[:, 2] - cz) / (hh + d0), sgn * (B[:, 0] - cx) / (hw + d0 * .45)); pt = lambda d: (lambda u: (cx + sgn * u[0], cz + u[1]))(line(q, d))
                up = np.sin(q) > 0; lid = np.where(up, E['lid'], E['lid'] * E['low']) * (.55 + .45 * np.abs(np.sin(q)))
                def skin(xx, zz, d):
                    f_ = self._planes(xx, zz); on = self.ball(xx, zz) - lid; y_ = _smin(f_, on, .030); y_ = y_ + (on - y_) * _ease(1 - d / .022)
                    fold = self.k['fold'] * np.abs(np.sin(q)) ** .7; y_ = y_ + np.where(up, .0075 * fold * np.exp(-((d - .0235) / .0045) ** 2) - .004 * fold * np.exp(-((d - .034) / .007) ** 2), .0018 * fold * np.exp(-((d - .020) / .005) ** 2)); return _smin(y_, self.ball(xx, zz) - .005, .006)
                for j in range(r_out + r_on):
                    if j < r_out: t = (j + 1) / r_out; xe, ze = pt(d0); xx, zz = B[:, 0] + (xe - B[:, 0]) * t, B[:, 2] + (ze - B[:, 2]) * t; d = d0 + (1 - t) * .03
                    else: d = d0 * (1 - (j - r_out + 1) / r_on) ** 1.15; xx, zz = pt(d)
                    y_ = skin(xx, zz, d); y_ = y_ if j >= r_out else y_ * ((j + 1) / r_out) + self._planes(xx, zz) * (1 - (j + 1) / r_out); out.append(np.stack([xx, y_, zz], 1)); [M[c].append(v) for c, v in (('lip', zero(n)), ('lid', np.exp(-((d - .006) / .012) ** 2) * np.ones(n)), ('edge', np.exp(-(d / .0035) ** 2) * np.ones(n)), ('shade', np.where(up, 1., .35) * np.exp(-((d - .0235) / .0045) ** 2)))]
                for j in range(r_in):                                                                 # over the rim of the lid, onto the ball, and up behind it
                    xx, zz = pt(0) if j < 3 else pt(.006 * (j - 2)); on = self.ball(xx, zz); y_ = (on - lid * (.72, .30, -.02)[j]) if j < 3 else on + .004 * (j - 2); out.append(np.stack([xx, y_, zz], 1)); [M[c].append(np.full(n, v)) for c, v in (('lip', 0.), ('lid', 1.), ('edge', 1.), ('shade', 0.))]
            else:
                line = self._mouth_line(m); d0 = .034; hh = (m['up'] + m['low']) / 2 + d0; cz = m['z'] + (m['up'] - m['low']) / 2; q = np.arctan2((B[:, 2] - cz) / hh, B[:, 0] / (m['w'] + d0 * .75)); up = np.sin(q) > 0; sn = np.abs(np.sin(q)); bow = 1 - .22 * np.exp(-((np.cos(q) * m['w']) / .012) ** 2) + .10 * np.exp(-((np.abs(np.cos(q)) * m['w'] - .026) / .014) ** 2)
                thick = self.k['lips']; W = np.where(up, .0185 * bow, .0245) * (.25 + .75 * sn ** .8) * (.8 + .2 * thick); H = np.where(up, .0135, .0185) * sn ** .6 * thick
                def skin(xx, zz, d):
                    s = np.clip(d / W, 0, 3); roll = np.where(s < 1, np.maximum(0, np.sin(math.pi * np.clip(s, 0, 1) ** .62)) ** 1.25, 0); lipline = np.exp(-((s - 1.06) / .13) ** 2); return self._planes(xx, zz) - H * roll - .0012 * sn * lipline + .006 * _ease(1 - d / .006) + .0025 * np.exp(-((1 - np.abs(np.cos(q))) / .08) ** 2) * _ease(1 - d / .020)
                for j in range(r_out + r_on):
                    if j < r_out: t = (j + 1) / r_out; xe, ze = line(q, d0); xx, zz = B[:, 0] + (xe - B[:, 0]) * t, B[:, 2] + (ze - B[:, 2]) * t; d = d0 + (1 - t) * .03
                    else: d = d0 * (1 - (j - r_out + 1) / r_on) ** 1.05; xx, zz = line(q, d)
                    out.append(np.stack([xx, skin(xx, zz, np.float64(d)), zz], 1)); [M[c].append(v) for c, v in (('lip', _ease((1.12 - d / W) / .22) * _ease(sn * 5)), ('lid', zero(n)), ('edge', np.exp(-(d / .003) ** 2) * np.ones(n)), ('shade', np.where(up, .2, 1.) * np.exp(-((d - W * 1.35) / .006) ** 2) * sn))]
                edge = skin(*line(q, 0), np.float64(0))
                for j, (back, d) in enumerate(((.006, .0004), (.016, .002), (.034, .010), (.060, .016), (.095, .012), (.130, -.004), (.145, -.030))[:r_in]):
                    xx, zz = line(q, d if d > 0 or m['low'] > .04 else 0); out.append(np.stack([xx * (1 - .10 * (j > 3)), edge + back, zz], 1)); [M[c].append(np.full(n, v)) for c, v in (('lip', 1. if j < 2 else 0.), ('lid', 0.), ('edge', 1.), ('shade', 0.))]
        P = np.concatenate(out); self._last = {c: np.concatenate(v) for c, v in M.items()}
        # nostrils: pushed up into the nose from below, which a view from the front cannot do
        depth = zero(len(P))
        for s in (1, -1):
            cx, cz = N['wing'] * .44, N['z'] - .031; c = np.array([s * cx, float(self.surface(cx, cz)), cz]); q = P - c; q[:, 0] -= s * .30 * q[:, 1]      # they splay outward as they run back
            r = np.sqrt(((q / np.array([N['wing'] * .25, .030, .016])) ** 2).sum(1)); k_ = N['pit'] * _ease((1.0 - r) / .55); P[:, 2] += .026 * k_; P[:, 1] += .006 * k_; depth = np.maximum(depth, k_)
        self._last['nostril'] = depth; return P

    def _up(self, z): return z + self.k['short'] * (1 - _ease(np.asarray(z) / .20))                      # a shorter chin: everything under the mouth moves up
    def _world(self, P): return [tuple(self.at + Vector(p) * self.size) for p in np.stack([P[:, 0], P[:, 1], self._up(P[:, 2])], 1).tolist()]
    def _volume(self, P): return sum(Vector(P[f[0]]).cross(Vector(P[f[1]])).dot(Vector(P[f[2]])) for f in self.faces[::7])
    def shape(self, name, open=1.0, mouth='calm', value=0.0):
        """Another expression on the same points, as a shape key. Lashes, brows, teeth and tongue are separate objects: build them for the expression that shows."""
        me = self.mesh
        if not me.data.shape_keys: me.shape_key_add(name='Basis')
        m = self.m; last = self._last; P = self._points(open, mouth); self.m, self._last = m, last; kb = me.shape_key_add(name=name); kb.data.foreach_set('co', np.array(self._world(P), 'f').ravel()); kb.value = value; return kb
    def masks_to(self, obj=None):
        """Write where the lips, lids, folds and nostrils are as grey attributes, for painting: lip, lid, edge, shade, nostril."""
        me = (obj or self.mesh).data
        for k, v in self.masks.items(): a = me.attributes.get(k) or me.attributes.new(k, 'FLOAT', 'POINT'); a.data.foreach_set('value', v.astype('f'))
    def uv_to(self, name='face'):
        """A UV map that unrolls the head: across, the angle round it (the face in the middle); up, the height. Paint it with texture()."""
        me = self.mesh.data; x, y, z = self.points.T; zz = np.clip(z, 0, 1); w, fr, bk = self.w(zz), self.front(zz), self.back(zz); on = y < fr + np.minimum(w * 1.05, (bk - fr) * .5)          # the same angle as _plain, read back
        a = np.arcsin(np.clip(np.abs(x) / np.maximum(w, 1e-6), 0, 1) ** np.where(on, (1.72 + .58 * _ease((zz - .04) / .40)) / 2, 2.35 / 2)); u = .5 + np.sign(x) * np.where(on, a, math.pi - a) / TAU; loops = np.array([l.vertex_index for l in me.loops]); uv = np.stack([u[loops], zz[loops]], 1)
        for p in me.polygons:                                                                         # faces across the seam at the back
            i = list(p.loop_indices)
            if np.ptp(uv[i, 0]) > .5: uv[i, 0] += uv[i, 0] < .5
        la = me.uv_layers.get(name) or me.uv_layers.new(name=name); la.data.foreach_set('uv', uv.astype('f').ravel()); return la
    def texture(self, name, color, marks=(), size=1024, path=None):
        """A base colour picture for uv_to(): flat skin with soft patches of colour. marks: (x, z, half width, half height, colour, strength), on both sides."""
        rgb = lambda c: np.array([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]); u, z = np.meshgrid((np.arange(size) + .5) / size, (np.arange(size) + .5) / size); a = (u - .5) * TAU; x = np.abs(self._plain(a, z)[0]); fr = _ease(np.cos(a) * 3); pic = np.ones((size, size, 4)); pic[..., :3] = rgb(color)
        for mx, mz, sx, sz, c, k in marks: f_ = (k * np.exp(-((x - mx) / sx) ** 2 - ((z - mz) / sz) ** 2) * fr)[..., None]; pic[..., :3] = pic[..., :3] * (1 - f_) + rgb(c) * f_
        im = bpy.data.images.get(name) or bpy.data.images.new(name, size, size); im.pixels.foreach_set(pic.astype('f').ravel()); im.update()
        if path: im.filepath_raw, im.file_format = path, 'PNG'; im.save()
        im.pack(); return im
    def locals(self): return (np.array([v.co for v in self.mesh.data.vertices]) - np.array(self.at)) / self.size

    # ------------------------------------------------------------ what sits in and on it
    def _put(self, x, y, z): return self.at + Vector((float(x), float(y), float(self._up(z)))) * self.size
    def skin_at(self, x, z, lift=0.0): return self._put(x, float(self.surface(x, z)) - lift, z)
    def eyeballs(self, material, look=(0, 0), iris=(.046, .058), segments=72):
        """The fronts of two balls. The iris is a shallow lens that slides over them. look: -1 to 1, to the character's left and up. The 'iris' attribute runs from 0 in the middle to 1 at its rim."""
        E = self.eye; out = []; r = E['ball']; line = self._eye_line(self.expr['open'])
        for s, nm in ((1, 'L'), (-1, 'R')):
            yaw, pitch = look[0] * .18, look[1] * .16; rows, v, uv = 48, [], []
            for i in range(rows + 1):
                t = math.radians(53) * i / rows                                       # only the front of the ball is ever seen
                for j in range(segments):
                    q = TAU * j / segments; px, pz, py = r * math.sin(t) * math.cos(q), r * math.sin(t) * math.sin(q), -r * math.cos(t)
                    gx, gy = px * math.cos(yaw) + py * math.sin(yaw), py * math.cos(yaw) - px * math.sin(yaw); gz = pz * math.cos(pitch) + gy * math.sin(pitch); u = (gx / iris[0], gz / iris[1]); n = math.hypot(*u); py -= .0045 * (1 - n * n) if n < 1 else 0      # the ball stays, the iris slides over it: no rim ever turns into the lids
                    v.append(self._put(s * E['x'] + px, self._ball_y + py + E['slant'] * s * px, E['z'] + pz)); xl = s * px; top = float(np.interp(xl, *zip(*sorted(zip(*(c.tolist() for c in line(np.linspace(0, math.pi, 60), 0.0))))))); uv.append((u[0], u[1], max(0, min(1, 1 - (top - pz) / .030))) if n < 9 else (9, 9, 0))
            f = [(i * segments + j, i * segments + (j + 1) % segments, (i + 1) * segments + (j + 1) % segments, (i + 1) * segments + j) for i in range(rows) for j in range(segments)]
            o = build.add('eyeball.' + nm, v, f, material=material); build._outward(o); a = o.data.attributes.new('iris', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', [c for w in uv for c in w]); out.append(o)
        return out
    def glints(self, material, look=(0, 0), at=((-.017, .022, .0105, .0125), (.017, -.024, .0055, .0065))):
        """Two small lights on the wet surface, on the same side in both eyes."""
        out = []; E = self.eye
        for s in (1, -1):
            for x, z, a, c in at:
                x0, z0 = s * E['x'] + x + look[0] * E['ball'] * .18, E['z'] + z + look[1] * E['ball'] * .16; P = [(x0, z0)] + [(x0 + a * k * math.cos(TAU * i / 24), z0 + c * k * math.sin(TAU * i / 24)) for k in (.5, 1) for i in range(24)]
                o = build.add('glint', [self._put(px, float(self.ball(px, pz)) - .0062, pz) for px, pz in P], [(0, 1 + i, 1 + (i + 1) % 24) for i in range(24)] + [(1 + i, 25 + i, 25 + (i + 1) % 24, 1 + (i + 1) % 24) for i in range(24)], material=material); out.append(o)
        return out
    def lashes(self, material, thick=.0095, low=None):
        """The upper lash: a solid band that grows out of the edge of the lid, heaviest toward the outer corner. low: a material for a thin lower one."""
        line = self._eye_line(self.expr['open']); E = self.eye; out = []
        for s in (1, -1):
            for up, m, th in ((True, material, thick), (False, low, thick * .30)):
                if not m or (not up and self.expr['open'] < .1): continue
                q = np.linspace(math.pi * .985, -.02, 30) if up else -np.linspace(math.pi * .72, .10, 20); x, z = line(q, .0018 if up else .002); x, z = s * E['x'] + s * x, E['z'] + z; y = self.ball(x, z) - E['lid'] * (.95 if up else .55); u = np.linspace(0, 1, len(q))
                w = th * (np.interp(u, [0, .12, .4, .8, .93, 1], [.15, .62, .95, 1.12, .95, .10]) if up else np.interp(u, [0, .5, .9, 1], [.1, 1, .8, .1])); pts = [self._put(a, b - .30 * th, c + (.35 * th if up else 0)) for a, b, c in zip(x, y, z)]
                out.append(build.tube('lash' if up else 'lower lash', pts, [float(k) * self.size for k in w], 10, flat=.62, face=(0, -1, .5), steps=1, material=m))
        return out
    def brows(self, material, shape=((.088, .534, .006), (.108, .541, .014), (.155, .553, .017), (.215, .558, .014), (.280, .536, .002)), thick=.40, hairs=None, strands=22, lift=.002):
        """A raised brow: a soft bar that follows the bone, with strands lying on it (strands=0: one clean shape). lift: how far it stands off the skin. shape: (x, z, half height) from the nose outward."""
        out = []
        for s in (1, -1):
            C = build.spline([Vector(p) for p in shape], 6); out.append(build.tube('brow', [self.skin_at(s * p.x, p.y, lift) for p in C], [p.z * self.size for p in C], 14, flat=thick, face=(s * .25, -1, .1), steps=1, material=material)); n = len(C)
            for k in range(strands):
                i = min(n - 5, int(k / strands * (n - 4))); p, q = C[i], C[min(n - 1, i + 4)]; t = ((k * 7) % 10 / 9 - .5) * 1.5; mats = hairs or [material]
                out.append(build.tube('brow hair', [self.skin_at(s * (a.x), a.y + t * a.z * (1 - .4 * g) + .003 * g, .002 + a.z * thick * math.sqrt(max(.05, 1 - (t * .8) ** 2))) for a, g in ((p, 0), ((p + q) / 2, .5), (q, 1))], [.0010 * self.size, .0030 * self.size, .0006 * self.size], 6, steps=3, material=mats[k % len(mats)]))
        return out
    def mouth_line(self, material, thick=.0052, lift=.005):
        """A shut mouth as one drawn stroke, thin at the corners. An open mouth draws itself: then nothing is made."""
        m = self.m
        if m['low'] > .01: return None
        x = np.linspace(-.97, .97, 25) * m['w']; z = m['z'] + m['curl'] * ((x / m['w']) ** 2 - .35); y = [float(self.surface(a, c)) - .0135 * self.k['lips'] - lift for a, c in zip(x, z)]
        return build.tube('mouth line', [self._put(*p) for p in zip(x, y, z)], [thick * self.size * max(.12, math.sin(math.pi * (i + .5) / 25) ** .6) for i in range(25)], 6, steps=2, material=material)
    def teeth(self, material, height=.024):
        """The upper row, curved like the jaw, with a shallow groove between one tooth and the next."""
        m = self.m
        if m['low'] < .02: return None
        line = self._mouth_line(m); hw = m['w'] * .86; n, rows = 72, 8; v = []; y0 = float(self.surface(0, m['z'])) + .020
        for r in range(rows + 1):
            for i in range(n + 1):
                x = -hw + 2 * hw * i / n; q = math.acos(max(-1, min(1, x / m['w']))); top = float(line(np.float64(q), 0.0)[1]); low = float(line(np.float64(-q), 0.0)[1]); tooth = abs(math.sin(math.pi * x / .021)); h = min(height * (1 - .25 * (x / hw) ** 2), max(.004, (top - low) * .62)) - .0016 * (1 - tooth ** .5)
                t = r / rows; v.append(self._put(x, y0 + 2.6 * x * x + .0016 * (1 - min(1, tooth * 3)) + .004 * t * t - .003 * math.sin(math.pi * t), top + .010 - (h + .010) * t))
        o = build.add('teeth', v, [(r * (n + 1) + i, r * (n + 1) + i + 1, (r + 1) * (n + 1) + i + 1, (r + 1) * (n + 1) + i) for r in range(rows) for i in range(n)], material=material)
        if sum(p.normal.y for p in o.data.polygons) > 0: o.data.flip_normals()
        return o
    def tongue(self, material):
        m = self.m
        if m['low'] < .02: return None
        z0 = m['z'] - m['low']; y0 = max(float(self.surface(0, m['z'])), float(self.surface(0, z0 - .02))) + .054; s = self.size; r = m['w']
        return build.blob('tongue', [(self._put(x, y0 + dy, z0 + dz), (r * .42 * s, .040 * s, m['low'] * .34 * s)) for x, dy, dz in ((-r * .20, .012, .006), (r * .20, .012, .006), (0, -.004, .002))], .004 * s / .24, 8, material)
    def ears(self, material, size=1.0, at=(.292, -.005, .352), flare=28, tilt=8, inner=None, width=1.0, relief=1.0):
        """Ears with a rolled rim, an inner ridge that forks at the top, a bowl, the small flap in front of it and a lobe. at: the middle of the edge that joins the head.
        flare: degrees they stand off the head. width: how far they reach back. relief: how deep the forms are cut; 1.6 or more for an ear that must read from afar.
        The 'hollow' attribute is 1 where an ear is deep: paint it darker."""
        out = []; na, nr = 72, 22; H, Wd = .108 * size, .100 * size * width; big = _ease(relief - 1)
        turn = np.linspace(0, math.pi, 241); rows = np.linspace(0, 1, 101); tab = [self._plain(turn, np.full(241, z)) for z in rows]
        def skull(y, z): i = min(99, max(0, int(z * 100))); k = min(1, max(0, z * 100 - i)); lo, hi = (float(np.interp(y, np.maximum.accumulate(tab[j][1]), tab[j][0])) for j in (i, i + 1)); return lo * (1 - k) + hi * k      # half width of the head at a depth and height
        for s, nm in ((1, 'L'), (-1, 'R')):
            fl, ti = math.radians(flare), math.radians(tilt); back = Vector((s * math.sin(fl), math.cos(fl), 0)); outw = Vector((s * math.cos(fl), -math.sin(fl), 0)); up = Vector((0, 0, 1)); up, back = up * math.cos(ti) + back * math.sin(ti), back * math.cos(ti) - up * math.sin(ti); v, hol, cut = [], [], {}
            def rim(q): u, w = math.cos(q), math.sin(q); return (.46 + .54 * u) * (1 - .26 * max(0, -w) ** 1.5) + .03, w * (1.0 if w > 0 else .98) + .02
            for side in (0, 1):
                for i in range(nr + 1):
                    k = i / nr
                    for j in range(na):
                        q = TAU * j / na; u, w = rim(q); cu, cw = .34, -.06; u, w = cu + (u - cu) * k, cw + (w - cw) * k; front = _ease((.10 - u) / .14)
                        g = lambda a, c, x, y: math.exp(-((u - a) / x) ** 2 - ((w - c) / y) ** 2)
                        roll = math.exp(-((k - .90) / .085) ** 2) * (1 - float(front)) * float(_ease((w + .72) / .3)); ridge = math.exp(-((math.hypot((u - .30) / .36, (w - .06) / .52) - 1) / .20) ** 2) * float(_ease((u - .28) / .18)); bowl = g(.30, -.06, .20, .34) + .55 * g(.52, .42, .16, .20)
                        fork = math.exp(-((u - .34 - .45 * (w - .42)) / .13) ** 2) * float(_ease((w - .30) / .20) * _ease((.80 - w) / .24)); crus = math.exp(-((w - .16 - .25 * (.30 - u)) / .09) ** 2) * float(_ease((u + .06) / .12) * _ease((.40 - u) / .22)) * big; trough = math.exp(-((k - .70) / .10) ** 2) * (1 - float(front)) * big
                        h = (.020 * roll + .012 * (ridge + .45 * fork * big * (1 - ridge)) - .030 * bowl * (1 - .25 * big) + .016 * g(.10, -.12, .07, .13) + .010 * g(.42, -.78, .22, .20) + .007 * crus - .004 * trough) * (1 + (relief - 1) * (.8 if bowl > .5 else 1))
                        if not side: cut[i, j] = h
                        else: h = min(-.020 * (1 - k ** 4) - .010 * g(.35, 0, .3, .5), cut[i, j] - .012 * (1 - k ** 4)) if k < 1 else h      # the back follows the front: no cut goes through
                        p = Vector(at); p.x *= s; p = p + back * u * Wd + up * w * H + outw * h * size
                        if not side: floor = skull(p.y, p.z) + .011; p.x += (s * float(-_smin(-s * p.x, -floor, .012)) - p.x) * float(_ease((1 - k) / .22))      # the bowl never sinks into the head
                        v.append(self.at + p * self.size); hol.append(0 if side else min(1, max(0, bowl * .9 + .5 * math.exp(-((k - .74) / .06) ** 2) * (1 - float(front)) + big * (.5 * trough - .5 * max(ridge * (1 - bowl), fork) - .5 * crus))))
            n1 = (nr + 1) * na; f = [tuple(sd * n1 + c for c in (i * na + j, i * na + (j + 1) % na, (i + 1) * na + (j + 1) % na, (i + 1) * na + j)) for sd in (0, 1) for i in range(1, nr) for j in range(na)] + [(sd * n1, sd * n1 + na + j, sd * n1 + na + (j + 1) % na) for sd in (0, 1) for j in range(na)]
            f = [q if max(q) < n1 else q[::-1] for q in f]; same = {n1 + nr * na + j: nr * na + j for j in range(na)}; f = [tuple(same.get(c, c) for c in q) for q in f]
            used = sorted({c for q in f for c in q}); ren = {c: i for i, c in enumerate(used)}; o = build.add('ear.' + nm, [v[c] for c in used], [tuple(ren[c] for c in q) for q in f], material=material); build._outward(o)
            a = o.data.attributes.new('hollow', 'FLOAT', 'POINT'); a.data.foreach_set('value', [hol[c] for c in used]); out.append(o)
        return out


def eye_material(name, iris='#7a4d30', low='#b07a45', dark='#35211a', white='#fffaf2', shade='#c9b3a8', fibre='#d9a869', glints=()):
    """Eye colour from the 'iris' attribute of eyeballs(): a dark ring, fibres, a lit lower half, the pupil, and the shadow of the upper lid.
    shade=None: the white stays one flat colour. fibre=None: no fibres. glints: painted lights, (x, z, half width, half height) with the rim of the iris at 1."""
    m = bpy.data.materials.new(name); nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear()
    lin = lambda h: (*[(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for c in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))], 1)
    def add(kind, *vals, out=0, **k):
        n = N.new('ShaderNode' + kind); [setattr(n, a, v) for a, v in k.items()]
        for i, v in enumerate(vals):
            if isinstance(v, bpy.types.NodeSocket): L.new(v, n.inputs[i])
            elif v is not None: n.inputs[i].default_value = v
        return n.outputs[out]
    step = lambda v, a, c, lo=0., hi=1.: add('MapRange', v, a, c, lo, hi, interpolation_type='SMOOTHSTEP'); mul = lambda a, c: add('Math', a, c, operation='MULTIPLY')
    def mix(k, a, c):
        n = N.new('ShaderNodeMix'); n.data_type = 'RGBA'
        for i, v in ((0, k), (6, a), (7, c)): L.new(v, n.inputs[i]) if isinstance(v, bpy.types.NodeSocket) else setattr(n.inputs[i], 'default_value', v)
        return n.outputs[2]
    at = N.new('ShaderNodeAttribute'); at.attribute_name = 'iris'; v = at.outputs['Vector']; sep = N.new('ShaderNodeSeparateXYZ'); L.new(v, sep.inputs[0]); x, z, lid = sep.outputs
    flat = add('CombineXYZ', x, z, 0.0); r = add('VectorMath', flat, operation='LENGTH', out=1); ang = add('Math', z, x, operation='ARCTAN2'); no = N.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 1; no.inputs['Detail'].default_value = 2; L.new(add('CombineXYZ', mul(ang, 7.0), mul(r, 1.6), 0.0), no.inputs['Vector'])
    c = mix(step(z, .15, -.55), lin(iris), lin(low)); c = mix(mul(mul(step(no.outputs[0], .50, .62), step(r, .40, .62)), step(z, .35, -.45, .15, .85)), c, lin(fibre)) if fibre else c; c = mix(mul(step(z, .05, .75), .72), c, lin(dark))
    c = mix(step(r, .47, .41), c, lin(dark)); c = mix(step(r, .80, .92), c, lin(dark)); c = mix(step(r, .975, 1.02), c, lin(white)); c = mix(mul(step(lid, .05, .95), .62), c, mix(step(r, .97, 1.0), lin(dark), lin(shade))) if shade else c
    for gx, gz, ga, gb in glints: d = add('VectorMath', add('CombineXYZ', add('Math', add('Math', x, gx, operation='SUBTRACT'), ga, operation='DIVIDE'), add('Math', add('Math', z, gz, operation='SUBTRACT'), gb, operation='DIVIDE'), 0.0), operation='LENGTH', out=1); c = mix(step(d, 1.06, .94), c, lin(white))
    e = N.new('ShaderNodeEmission'); L.new(c, e.inputs[0]); o = N.new('ShaderNodeOutputMaterial'); L.new(e.outputs[0], o.inputs[0]); return m
