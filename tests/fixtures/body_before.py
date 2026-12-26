"""The body builder as it was before the rebuild on measured proportions (figure.body at commit 775cdb6, the subject of issue 6), kept
only as a test fixture: tests/test_character.py checks that figure_check.anatomy still tells this body from one laid out on measured
people. Not part of any skill. Do not fix or tidy it: its faults are the point."""
import math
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
