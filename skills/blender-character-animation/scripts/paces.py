"""Walks, jogs and sprints computed from a small table, at any speed the table holds, on any person's rig; and the checks of such a clip.

    import motion as m
    w = m.gait(rig, 'walk')                     # one cycle, two steps, on the spot; travel=True moves the figure, speed= in metres a second
    w['speed'], w['travel']                     # what an engine needs: metres a second, and the metres covered at each frame
    m.gait_notes(rig)                           # a standing foot that moves against the ground, a snap at a landing, a sole in or over the floor, the loop

A planted foot goes back at exactly the ground's speed and the leg is solved to reach it. In the swing, thigh, knee and ankle run on curves that
start and end with the angles, speeds and accelerations of the standing leg, so nothing snaps and no knee pops. Each link up the body moves a
stated share of a cycle later than the one below. Where the numbers come from is in references/joints.md, under "Computed gaits".
The idea of one small table a pace is Andrew DiZenzo's (anime-pilot, MIT); the code and the numbers here are our own.
"""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'paces.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Quaternion
import finding, gait, joints, motion
from finding import note, should

# One pace. Lengths are for the adult whose hip joint is 0.87 m up (gait.LEG): speed in metres a second, cycle (two steps) in seconds.
# holds: the speeds the table is good for on that adult; longer: how the length of a cycle grows with speed (length ~ speed ** longer);
# stance: share of the cycle a foot is down, less by `shorter` for each metre a second more; ahead: share of the ground a foot covers while
# down that lies in front of the hips; knee: the least bend of the standing leg; off: the same as the toes leave; most: the most it may bend before the pace is refused; sink,
# bounce: how far the hips stay under standing height and half of their rise and fall, as shares of the leg; high: the share of the cycle
# (after a left footfall) when they are highest; heel: degrees the toes are up at touch-down, flat: when the foot is down; rise: when the heel
# leaves; push: degrees the heel is up at toe-off; curl: how late in that time the heel comes up (a power); toe: most degrees the toes bend; crook: degrees of knee past which a swinging leg lets the foot down
# instead; hike: degrees the swinging side's hip is drawn up; out: how far the swinging ankle goes round to the side, as a share of the leg; thigh, fold, foot: (when in the swing, degrees) of the
# thigh's furthest reach ahead, the knee's most bend and the ankle's angle; reach: (when, degrees) where the knee is straightest before the heel lands; lean: trunk and head forward; nod: of the chest; pelvis: turn, drop
# (degrees, each way), sway (metres); chest: turn against the hips, each way; arm: middle and half of the upper arm's swing, ahead; elbow:
# middle and half of its bend; droop: of the wrist.
# Stance: measured runners stand about .40 of the cycle at 3 m/s and .24 at 7; the issue that asked for these paces gave .23 and .165, one author's choice
# for a drawn run with a long time in the air. The measured ones are the ones here; stance=.23 asks for the other.
PACES = {
    'walk':   dict(crook=66, hike=2.0, out=.012, speed=1.40, cycle=1.05, holds=(.40, 2.00), longer=.50, stance=.60, shorter=.04, ahead=.375, knee=10, off=4, most=45, sink=.007, bounce=.024, high=.25,
                   heel=25, flat=.08, rise=.34, push=67, curl=2.6, toe=40, fold=(.18, 45), reach=(.75, .03, 10), kick=(0, 0), level=.60, fold_more=0,
                   lean=(3, 0), nod=.8, pelvis=(5.0, 5.0, .030), chest=4, arm=(-7, 17), elbow=(18, 10), droop=8),
    'jog':    dict(crook=92, hike=0.0, out=0.0, speed=3.00, cycle=.715, holds=(2.00, 5.00), longer=.66, stance=.39, shorter=.015, ahead=.27, knee=17, off=15, most=75, sink=.030, bounce=.025, high=.45,
                   heel=6, flat=.07, rise=.13, push=70, curl=2.3, toe=30, fold=(.35, 80), reach=(.90, .07, 15), kick=(.11, 100), level=.70, fold_more=10,
                   lean=(8, 3), nod=1.5, pelvis=(7.0, 4.0, .018), chest=7, arm=(-8, 30), elbow=(88, 14), droop=10),
    'sprint': dict(crook=135, hike=0.0, out=0.0, speed=7.00, cycle=.52, holds=(5.00, 9.00), longer=.60, stance=.22, shorter=.022, ahead=.24, knee=20, off=32, most=75, sink=.035, bounce=.05, high=.46,
                   heel=-6, flat=.04, rise=.04, push=50, curl=1.9, toe=30, fold=(.28, 110), reach=(.83, .08, 44), kick=(.12, 90), level=.50, fold_more=4,
                   lean=(15, 8), nod=2.0, pelvis=(8.0, 4.0, .010), chest=10, arm=(-10, 47), elbow=(96, 28), droop=5),
}
# the share of a cycle by which each link moves after the one it hangs from (the hips lead), and how much later and smaller the right side is
LAG = {'hips': 0.0, 'spine': .02, 'chest': .04, 'neck': .05, 'head': .06, 'arm': .04, 'elbow': .08, 'wrist': .12}
RIGHT = (.01, .95)
FOOT = .155           # of the leg: ankle to ball of the foot, above which a figure counts as short in the leg for its feet
QUICKER = .9          # how much of that excess comes off the time of a cycle
WADDLE = 2.0          # and by this many times that excess: more side to side and drop of the hips, less rise and fall and fold of the knee
CLEAR = .018          # of the leg: how high the lowest place of a swinging sole is asked to pass (long feet on short legs pass lower)
HIKE = 2.0            # and how much further such a figure draws up the hip of the swinging leg, by the excess of its feet
SLOWER = .015         # of the stance's ground, for each metre a second under the table's speed (by dynamic similarity)
TRAIL = 1.0            # of the same, on short legs in a sprint: the thigh has less room to trail
MOST_SWING = 140      # degrees of knee the swing may fold
QUICKEST = 1 / 3      # seconds: the shortest cycle short legs are hurried to
OVER = 8              # degrees the foot turns on after it leaves the ground
UP, DOWN = (14, 30), (-48, -58)      # degrees: where the ankle of a swinging foot begins to slow as it bends up or down, and what it does not pass
                                      # (a cartoon's long feet are let bend up further, or they would scrape)
MOST_LIFT = .18       # of the leg: the most a swinging ankle is raised to get the sole over the floor


def _s5(t):
    """From 0 to 1 with no speed and no acceleration at either end."""
    t = max(0.0, min(1.0, t)); return t * t * t * (10 - 15 * t + 6 * t * t)


def _quintic(t, T, a, b):
    """The value at t of 0..T with (value, speed, acceleration) a at 0 and b at T."""
    (p, v, w), (q, u, z) = a, b; x = t / T; v, w, u, z = v * T, w * T * T, u * T, z * T * T
    c3 = 10 * (q - p) - 6 * v - 4 * u - 1.5 * w + .5 * z; c4 = -15 * (q - p) + 8 * v + 7 * u + 1.5 * w - z; c5 = 6 * (q - p) - 3 * v - 3 * u - .5 * w + .5 * z
    return p + x * (v + x * (.5 * w + x * (c3 + x * (c4 + x * c5))))


def _jerk(T, a, b, n=40):
    h = T / n; P = [_quintic(i * h, T, a, b) for i in range(n + 1)]; return sum((P[i + 3] - 3 * P[i + 2] + 3 * P[i + 1] - P[i]) ** 2 for i in range(n - 2)) / h ** 5


def _eased(x, soft, most):
    """x, but past `soft` it nears `most` more and more slowly, with no corner: the way a joint comes to the end of what it does."""
    way = 1 if most > soft else -1; over = (x - soft) * way
    return x if over <= 0 else soft + way * abs(most - soft) * (1 - math.exp(-over / abs(most - soft)))


class _Through:
    """A curve over 0..1 from (value, speed, acceleration) `a` to `b` through each (when, value) of `via` in turn. It rests there where the values turn
    back, and passes on where they run one way; the speeds and accelerations there are those that jerk least."""
    def __init__(self, a, via, b):
        self.at = [0.0, *(w for w, _ in via), 1.0]; K = self.knots = [a, *((v, 0.0, 0.0) for _, v in via), b]
        for _ in range(6):
            for i in range(1, len(K) - 1):
                T, U = self.at[i] - self.at[i - 1], self.at[i + 1] - self.at[i]; v = K[i][0]; on = (v - K[i - 1][0]) * (K[i + 1][0] - v) > 0
                for j, step in ((1, 1.0), (2, 100.0))[0 if on else 1:]:
                    def J(x): k = list(K[i]); k[j] = x; return _jerk(T, K[i - 1], tuple(k)) + _jerk(U, tuple(k), K[i + 1])
                    x = K[i][j]; j0, j1, j2 = J(x - step), J(x), J(x + step); bend = j0 - 2 * j1 + j2
                    if bend > 0: k = list(K[i]); k[j] = x - step * (j2 - j0) / (2 * bend); K[i] = tuple(k)

    def __call__(self, t):
        i = next((i for i in range(1, len(self.at)) if t < self.at[i]), len(self.at) - 1); return _quintic(t - self.at[i - 1], self.at[i] - self.at[i - 1], self.knots[i - 1], self.knots[i])


class _Stance(gait._Figure):
    ASK = 'motion'
    tip = 30
    def tipped(self, s, e): return max(0.0, e - self.tip) if 'toe' + s in self.g else 0.0      # the toes bend so far, then the foot stands on their tips


class _Cycle:
    """One cycle on one figure. Times are shares of the cycle of the leg in question: its heel lands at 0, its toes leave at d."""
    def __init__(self, F, T, speed, seconds, name):
        p, b = F.p, F.b; self.F, self.p, self.b, self.g, self.T, self.name = F, p, b, F.g, T, name
        self.k = F.k; self.leg_m = b.tall * F.real; self.n_m = math.sqrt(self.leg_m / gait.LEG); self.speed, self.seconds = speed, seconds
        self.stubby = _stubby(F); self.stride = speed * seconds / F.real                      # the rig's units a cycle
        like = speed / self.n_m                                     # the speed of the measured adult that moves alike (dynamic similarity)
        self.more = like - T['speed']; self.d = T['stance'] - T['shorter'] * self.more
        self.small = max(.5, min(1.5, self.stride / (T['speed'] * T['cycle'] * self.k)))      # short steps turn and swing less
        half = max(gait.BASE * self.k / 2 * (1 if name == 'walk' else .6), (.4 if name == 'walk' else .55) * abs(b.ankle['.L'].dot(p.left)), F.clear); self.lat = {'.L': half, '.R': -half}
        self.lead = (T['ahead'] - SLOWER * min(0.0, self.more) + (TRAIL * self.stubby if T['stance'] < .3 else 0.0)) * self.stride * self.d      # slower than the table's speed, the foot lands a little further ahead and trails less
        self.mid = (b.hip['.L'] + b.hip['.R']) / 2; self.line = Vector((self.mid.x, self.mid.y, 0)); self.free = b.head[self.g['hips']]
        knee = b.head[self.g['shin.L']]; self.l1, self.l2 = (knee - b.hip['.L']).length, (b.ankle['.L'] - knee).length
        self.A = T['bounce'] * b.tall * max(.3, 1 - WADDLE * self.stubby);      # short steps lift the hips little: more would be a crouch at every landing
        self.Z = self.mid.z - T['sink'] * b.tall - self.A; self.short = None
        self.Z = self._height()
        if self.short: return
        self.swings = {s: self._swing(s) for s in ('.L', '.R')}

    # ---------------- the hips
    def z(self, f): return self.Z + self.A * math.cos(4 * math.pi * (f - self.T['high']))

    def own(self, s, f): return f if s == '.L' else f - .5

    def wave(self, f, link='hips', side=0): return math.cos(2 * math.pi * (f - LAG[link] - side))

    def pelvis(self, f):
        turn, drop, _ = self.T['pelvis']; drop *= 1 + WADDLE * self.stubby; hike = self.T['hike'] * (1 + HIKE * self.stubby) * math.cos(2 * math.pi * (f - (self.T['stance'] + 1) / 2)); return Quaternion(self.p.up, math.radians(-turn * self.small * self.wave(f))) @ Quaternion(self.p.ahead, math.radians(drop * self.small * math.cos(2 * math.pi * (f - .16)) + hike))

    def sway(self, f): return self.p.left * self.T['pelvis'][2] * self.k * (1 + WADDLE * self.stubby) * math.cos(2 * math.pi * (f - self.T['stance'] / 2))

    def hip(self, s, f, z=None):
        t = self.own(s, f); return self.line + self.pelvis(t) @ (self.b.hip[s] - self.mid) + self.sway(t) + self.p.up * (self.z(t) if z is None else z)

    # ---------------- the standing foot
    def flat(self, s, f): return self.line + self.p.left * self.lat[s] + self.p.ahead * (self.lead - self.stride * f) + self.p.up * self.b.ankle[s].z

    def pitch(self, f):
        """Degrees the toes are up (over 0) or the heel is up (under 0) while the foot stands: heel strike, flat, heel up, push off."""
        T = self.T; d = self.d; calm = max(.3, 1 - WADDLE * self.stubby); rise = max(0.02, min(T['rise'] - .03 * max(0.0, self.more), .7 * d))      # faster than the table's speed, the heel comes up sooner
        # long feet under short legs land and leave flatter
        if f < T['flat']: return T['heel'] * calm * (1 - _s5(f / T['flat']))
        if f <= rise: return 0.0
        t = (f - rise) / (d - rise); return -T['push'] * calm * self.soft * t ** T['curl']      # leaves the flat foot with no speed and no acceleration, and is turning fastest as the toes leave

    @property
    def soft(self): return min(1.0, .35 + .65 * self.small) * min(1.0, .25 + .75 * .23 * self.b.tall / max((self.F.ball['.L'] - self.b.ankle['.L']).xy.length, 1e-9))      # large feet on short legs roll less

    def stood(self, s, f):
        """(how the foot stands, its ankle) on the ground at this share of the cycle; f may be a little under 0 or over d, to read speeds."""
        return self.F.foot(s, self.flat(s, f), self.pitch(f), gait.TOE if self.name == 'walk' else gait.TOE * .7)

    def knee(self, s, f):
        """Degrees the standing knee is bent."""
        far = (self.stood(s, f)[1] - self.hip(s, f)).length
        return math.degrees(math.acos(max(-1.0, min(1.0, (far * far - self.l1 ** 2 - self.l2 ** 2) / (2 * self.l1 * self.l2)))))

    def _height(self):
        """As high as asked, or lower where the standing leg would have to stretch further than its least bend."""
        T, b = self.T, self.b; Z = self.Z
        span = lambda f: math.sqrt(self.l1 ** 2 + self.l2 ** 2 + 2 * self.l1 * self.l2 * math.cos(math.radians(T['knee'] + (T['off'] - T['knee']) * max(0.0, 2 * f / self.d - 1))))
        for s in ('.L', '.R'):
            for i in range(41):
                f = self.d * i / 40; q, at = self.stood(s, f); h = self.hip(s, f, 0); flat_ = (at - h); flat_.z = 0; reach = span(f); room = reach ** 2 - flat_.length ** 2
                if room <= (.35 * reach) ** 2: self.short = f'a foot would stand {flat_.length * self.F.real:.2f} m to the side of its hip, and the leg is {reach * self.F.real:.2f} m'; return Z
                Z = min(Z, at.z + math.sqrt(room) - h.z - self.A * math.cos(4 * math.pi * (self.own(s, f) - T['high'])))
        self.Z = Z; bend = min(max(self.knee(s, self.d * i / 20) for i in range(4, 14)) for s in ('.L', '.R'))
        if bend > T['most']: self.short = f'to reach that far the standing knee would bend {bend:.0f} degrees, and {T["most"]} is the most of this pace'
        return Z

    # ---------------- the swinging leg
    def seen(self, s, f):
        """(ankle ahead of its hip, ankle's height, degrees the toes are up, ankle off its line to the side) of the standing leg."""
        _, at = self.stood(s, f); return (at - self.hip(s, f)).dot(self.p.ahead), at.z, self.pitch(f), at.dot(self.p.left) - self.lat[s] - self.line.dot(self.p.left)

    def span(self, knee):
        """From hip to ankle with the knee bent so many degrees, in the rig's units."""
        return math.sqrt(self.l1 ** 2 + self.l2 ** 2 + 2 * self.l1 * self.l2 * math.cos(math.radians(knee)))

    def _swing(self, s):
        """The curves of one ankle through the air (ahead of the hip, height, how far the toes are up, to the side), and what is added to keep the sole off the floor."""
        d = self.d; L = 1 - d; h = .002
        def speeds(end, way):                               # value, speed and acceleration where the foot lands or leaves, read off the stance
            y0, y1, y2 = (self.seen(s, end + way * h * i) for i in range(3))
            return [(float(y0[j]), way * (4 * y1[j] - 3 * y0[j] - y2[j]) / (2 * h) * L, (y0[j] - 2 * y1[j] + y2[j]) / h ** 2 * L * L) for j in range(4)]
        ahead, high, turned, aside = zip(speeds(d, -1), speeds(0, 1))
        T = self.T; when, deep = T['fold']
        fold = max(10.0, min(MOST_SWING, (deep + T['fold_more'] * self.more) * (.45 + .55 * min(self.small, 1.2)) * (1 - WADDLE * self.stubby)))
        far, past, still = T['reach']
        # the leg reaches a little past where the heel lands and comes back to it; the foot goes on turning a little after it leaves
        over = OVER * max(.3, 1 - WADDLE * self.stubby); on = min(.3, max(.04, 2 * over / max(abs(turned[0][1]), 1e-9)))
        C = {'ahead': _Through(ahead[0], [(far, ahead[1][0] + past * self.b.tall * self.small)], ahead[1]), 'pitch': _Through(turned[0], [(on, turned[0][0] - over), (T['level'], turned[1][0] * .25)], turned[1]), 'aside': _Through(aside[0], [(.4, aside[1][0] + (1 if s == '.L' else -1) * T['out'] * self.b.tall * (1 + WADDLE * self.stubby))], aside[1])}
        # as high as it takes for the knee to fold so far early on, and where it reaches furthest, to bend so far still; between and after, one way down
        def height(t, knee):
            back = C['ahead'](t); reach = self.span(knee); return self.hip(s, d + t * L).z - math.sqrt(max(reach ** 2 - back ** 2, (.65 * reach) ** 2))      # the leg is not asked to trail more than some 50 degrees for it
        top = max(height(when, fold), high[0][0], high[1][0])
        soon, bent = T['kick']                              # on the way up to there, where the heel has come up so far
        up = [(soon, max(high[0][0], min(top, height(soon, bent))))] if soon else []
        C['high'] = _Through(high[0], [*up, (when, top), (far, max(high[1][0], min(top, height(far, still))))], high[1])
        e = -self.pitch(d); toes = e - self.F.tipped(s, e); lift = [0.0]
        for _ in range(30):
            worst, at = 0.0, None
            for i in range(2, 39):
                t = i / 40; q, ankle, bent = self.through(s, t, (C, toes, lift))
                low = float(self.F.sole(s, q, ankle, q @ Quaternion(self.p.left, math.radians(-bent)))[:, 2].min()) - self.b.floor
                asked = CLEAR * (1 / 3 if self.name == 'walk' else 1) * max(.1, 1 - 4 * self.stubby)      # a walk's toes pass close over the ground
                need = asked * self.b.tall * (4 * t * (1 - t)) ** 2 - low
                if need / self.b.tall > worst: worst, at = need / self.b.tall, t
            if at is None or worst < .002 or lift[0] >= MOST_LIFT * self.b.tall: break
            lift[0] = min(lift[0] + worst * self.b.tall / max(self._raised(at), .2), MOST_LIFT * self.b.tall)
        return C, toes, lift

    def _raised(self, t):
        """Where in the swing a sole that would scrape is lifted: mid swing, or on long feet under short legs just after the toes leave, which is where
        theirs scrape, so that the knee is not folded at passing for it."""
        return _s5(t / .15) * _s5((.6 - t) / .45) if self.stubby else (4 * t * (1 - t)) ** 2

    def leg_angles(self, hip, ankle):
        """(thigh ahead of hanging, knee bend) in degrees in the plane of travel, for an ankle here under this hip."""
        v = ankle - hip; x, y = v.dot(self.p.ahead), v.z; l1, l2 = self.l1, self.l2
        k = math.acos(max(-1.0, min(1.0, (x * x + y * y - l1 * l1 - l2 * l2) / (2 * l1 * l2))))
        return math.degrees(math.atan2(x, -y) + math.atan2(l2 * math.sin(k), l1 + l2 * math.cos(k))), math.degrees(k)

    def through(self, s, t, curves=None):
        """(how the foot is turned, where its ankle is, degrees the toes are bent up) at this share of the swing."""
        C, toes, lift = curves or self.swings[s]; p = self.p; f = self.d + t * (1 - self.d); hip = self.hip(s, f)
        at = p.ahead * (hip.dot(p.ahead) + C['ahead'](t)) + p.left * (self.lat[s] + self.line.dot(p.left) + C['aside'](t))
        at.z = C['high'](t)
        v = at - hip; far = v.length
        if far > 0: at = hip + v * (_eased(far, self.span(.6 * self.T['knee']), self.span(1.0)) / far)      # a knee that comes near straight slows down instead of snapping there
        inside = _s5(t / .2) * _s5((1 - t) / .2)                                                         # nothing is eased where the swing meets the standing leg
        v = at - hip; far = v.length; soft = self.span(self.T['crook'] - 14)
        if 0 < far < soft: at = hip + v * (1 + (_eased(far, soft, self.span(self.T['crook'])) / far - 1) * inside)      # and one that folds past `crook` lets the foot down instead
        at.z += lift[0] * self._raised(t)                                                               # (only a sole that would scrape is lifted past that)
        thigh, knee = self.leg_angles(hip, at)
        shin = thigh - knee; loose = C['pitch'](t) - shin; bent = loose + (_eased(_eased(loose, *(u + 60 * self.stubby for u in UP)), *DOWN) - loose) * inside                         # and the foot goes with the shin as far as an ankle does not
        out = (1 if s == '.L' else -1) * (gait.TOE if self.name == 'walk' else gait.TOE * .7) - self.F.yaw[s]
        q = Quaternion(p.up, math.radians(out)) @ Quaternion(p.left, math.radians(-(bent + shin)))
        return q, at, toes * (1 - _s5(t / .35))

    def foot(self, s, f):
        """(how the foot stands or hangs, where its ankle is, degrees the toes are bent up) at any share of its cycle."""
        f %= 1
        if f <= self.d: q, at = self.stood(s, f); e = -min(self.pitch(f), 0.0); return q, at, e - self.F.tipped(s, e)
        return self.through(s, (f - self.d) / (1 - self.d))

    # ---------------- the whole body
    def pose(self, f):
        """(turns of the bones, move of the hips, how far the legs fell short) with the left leg at this share of its cycle."""
        F, p, b, g, T, small = self.F, self.p, self.b, self.g, self.T, self.small; hips = self.pelvis(f); move = self.line + self.sway(f) + p.up * self.z(f) - self.free - hips @ (self.mid - self.free)
        turns = {g['hips']: hips}; short = 0.0
        for s in ('.L', '.R'):
            q, at, toes = self.foot(s, f if s == '.L' else f + .5)
            v = at - (b.head[g['hips']] + move + hips @ (b.hip[s] - b.head[g['hips']])); way = p.ahead * -v.z + p.up * v.dot(p.ahead)      # the knee folds to the front of the line from hip to ankle, also where that line is all but level behind
            d, _, gap = b.leg(s, hips, move, at, q, way); turns.update(d); short = max(short, gap)
            if 'toe' + s in g: turns[g['toe' + s]] = Quaternion(p.left, math.radians(-toes))
        lean, head = T['lean']; two = g['spine'] != g['chest']
        def trunk(link):
            turn = (T['chest'] - 0) * small * self.wave(f, link); nod = T['nod'] * math.cos(4 * math.pi * (f - LAG[link] - T['high'] + .25))
            return Quaternion(p.up, math.radians(turn)) @ Quaternion(p.left, math.radians(lean + nod))
        chest = trunk('chest')
        if two: part = hips.slerp(trunk('spine'), .5); turns[g['spine']] = hips.inverted() @ part; turns[g['chest']] = part.inverted() @ chest
        else: turns[g['spine']] = hips.inverted() @ chest
        swing, bend, turned = {}, {}, {}
        for s, w, late, less in (('.L', -1, 0.0, 1.0), ('.R', 1, *RIGHT)):
            middle, half = T['arm']; swing[s] = middle + w * half * less * small * self.wave(f, 'arm', late)
            middle, half = T['elbow']; bend[s] = middle + w * half * less * small * self.wave(f, 'elbow', late)
            turned[s] = w * self.wave(f, 'wrist', late)
        F.arms(turns, chest, swing, bend)
        for s in ('.L', '.R'):
            if g.get('hand' + s): axis, _ = joints._hinge(p, 'elbow', s); turns[g['hand' + s]] = Quaternion(axis, math.radians(T['droop'] * (.6 + .4 * turned[s])))
        if 'head' in g:                                     # the head looks where the figure goes, a little later and steadier than the chest
            want = Quaternion(p.left, math.radians(head + .35 * T['nod'] * math.cos(4 * math.pi * (f - LAG['head'] - T['high'] + .25)))) @ Quaternion(p.up, math.radians(.15 * T['chest'] * small * self.wave(f, 'head')))
            if 'neck' in g and g['neck'] != g['head']: all_ = chest.inverted() @ want; turns[g['neck']] = Quaternion().slerp(all_, .5); turns[g['head']] = turns[g['neck']].inverted() @ all_
            else: turns[g['head']] = chest.inverted() @ want
        return turns, move, short


def _stubby(F):
    """How much longer a figure's foot is for its leg than a grown one's, as a share: 0 from about 12 years on, a quarter on a chibi."""
    return max(0.0, (F.ball['.L'] - F.b.ankle['.L']).xy.length / F.b.tall / FOOT - 1)


def _frames(T, real_speed, leg_m, fps, stubby=0.0):
    """(frames of one cycle, an even number; the length of the cycle in seconds that keeps the shape of the table at this speed)."""
    n_m = math.sqrt(leg_m / gait.LEG); like = real_speed / n_m
    seconds = T['cycle'] * n_m * (like / T['speed']) ** (T['longer'] - 1) * (1 - QUICKER * stubby)      # long feet under short legs: shorter steps, and more of them
    seconds = max(seconds, min(QUICKEST, T['cycle'] * n_m))            # but not so many that 24 frames a second cannot show them
    return 2 * max(1, round(seconds * fps / 2)), seconds


def _try(F, T, name, speed):
    n, _ = _frames(T, speed, F.b.tall * F.real, F.fps, _stubby(F)); n = max(n, 2)
    return _Cycle(F, T, speed, n / F.fps, name), n


def _range(T, leg_m):
    k = math.sqrt(leg_m / gait.LEG); return T['holds'][0] * k, T['holds'][1] * k


def gait_cycle(F, name, table, speed):
    """The _Cycle of a figure for a pace at a speed, refusing in words what the figure cannot do."""
    T = table; leg_m = F.b.tall * F.real; lo, hi = _range(T, leg_m)
    if not lo - 1e-9 <= speed <= hi + 1e-9:
        others = [f'{o} ({a:.2f} to {b_:.2f})' for o, P in PACES.items() if o != name for a, b_ in (_range(P, leg_m),) if a <= speed <= b_]
        raise ValueError(f'gait: a {name} at {speed:.2f} m/s on legs of {leg_m:.2f} m (hip to ground) is outside what this pace holds, {lo:.2f} to {hi:.2f} m/s. ' + (f'Take {" or ".join(others)}' if others else 'No pace here goes that way on this figure') + '. Nothing was keyed')
    n, seconds = _frames(T, speed, leg_m, F.fps, _stubby(F))
    if n < 8: raise ValueError(f'gait: a {name} at {speed:.2f} m/s on these legs takes {seconds:.2f} s for two steps, which is {seconds * F.fps:.0f} frames at {F.fps:g} a second: too few to show them. Animate at {math.ceil(8 / seconds)} frames a second or more. Nothing was keyed')
    C = _Cycle(F, T, speed, n / F.fps, name)
    if C.short:
        a, b_ = lo, speed
        if _try(F, T, name, lo)[0].short: raise ValueError(f'gait: this figure cannot do a {name}: {C.short}. Nothing was keyed')
        for _ in range(14): mid = (a + b_) / 2; a, b_ = (a, mid) if _try(F, T, name, mid)[0].short else (mid, b_)
        raise ValueError(f'gait: this figure cannot {name} at {speed:.2f} m/s: {C.short}. It can do this pace from {lo:.2f} to {a:.2f} m/s. Nothing was keyed')
    return C, n


def gait_(rig, table='walk', speed=None, name=None, start=1, travel=False, names=None, **change):
    """See motion.gait."""
    if isinstance(table, str):
        if table not in PACES: raise ValueError(f'gait: no pace called {table!r}. There are: {", ".join(PACES)}; or give a table of your own with the keys of paces.PACES["walk"]')
        label, T = table, dict(PACES[table])
    else: label, T = 'gait', {**PACES['walk'], **table}
    unknown = [k for k in (*change, *T) if k not in PACES['walk']]
    if unknown: raise TypeError(f'gait: a pace has no setting {", ".join(unknown)}. It has: {", ".join(PACES["walk"])}')
    T.update(change); name = name or label
    F = _Stance(rig, names, 'gait'); F.tip = T['toe']
    v = speed if speed is not None else T['speed'] * math.sqrt(F.b.tall * F.real / gait.LEG)
    if not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0: raise ValueError(f'gait: speed={speed!r} is not a speed over 0 in metres a second')
    C, n = gait_cycle(F, label, T, v)
    act = F.begin(name); poses = [C.pose(i / n) for i in range(n)]
    covered = {start + i: v * i / F.fps for i in range(n + 1)}
    F.key({start + i: poses[i % n][:2] for i in range(n + 1)}, {f: F.p.ahead * m / F.real for f, m in covered.items()} if travel else None)
    act['gait'] = label; act['speed'] = v; act['stride'] = v * n / F.fps; act['ground'] = 0.0 if travel else v / F.real; act['from'], act['to'] = start, start + n; act['stance'] = C.d
    act['covered'] = [covered[start + i] for i in range(n + 1)]
    gap = max(x[2] for x in poses) * F.real
    said = []
    if gap > .005: said.append(should(f'a leg falls {gap * 100:.1f} cm short of its place', 'Take a slower speed, or a shorter stance'))
    if C.d * n < 3: said.append(note(f'each foot stands {C.d * n:.1f} frames at {F.fps:g} a second, too few to show how it rolls', 'Animate at a higher frame rate'))
    if said: finding.show(finding.about(said, rig.name, 'motion.gait'), '  ')
    return {'action': act, 'start': start, 'end': start + n, 'frames': n, 'speed': v, 'stride': v * n / F.fps, 'stance': C.d, 'seconds': n / F.fps, 'travel': covered, 'holds': _range(T, F.b.tall * F.real)}


# ------------------------------------------------------------------ does a computed clip hold?
# Limits, from what sound walks measure on the kit's builds at 24, 30 and 60 frames a second: slide and drift .001 of the leg, sink .006, hover 0, and a
# change of .05 to .65 at a landing (the leg is near straight there, so the most comes from short legs and few frames).
SLIDE, DRIFT = .012, .02          # a standing foot against the ground: in one frame, and added up over one contact
SNAP = .80                        # the change of the ankle's speed over the ground across a landing, as a share of the speed of travel
FEW = 14                           # frames a cycle under which a landing is only noted
SINK, HOVER = .012, .02           # a sole under the floor on any frame, and over it while its foot should stand


def notes(rig, start=None, end=None, names=None, quiet=False):
    """Reads the skeleton as posed on every frame and says where a computed (or any) gait does not hold. Returns {'slide' (metres, worst in one
    frame), 'drift' (metres, worst in one contact), 'snap' (share of the speed), 'sink', 'hover' (metres), 'speed', 'stance', 'notes'}."""
    film, b, start, end = gait._film(rig, names, start, end, 1); act = joints._clip(rig); sc = bpy.context.scene; fps = sc.render.fps / sc.render.fps_base
    real = rig.matrix_world.median_scale * (sc.unit_settings.scale_length or 1); leg = b.tall; ahead = b.p.ahead; n = end - start; said = []
    p = joints._need(rig, names, 'hips', 'foot.L', 'foot.R'); M0 = p.room().inverted(); now = sc.frame_current, sc.frame_subframe; ankle = {s: [] for s in ('.L', '.R')}; low = {s: [] for s in ('.L', '.R')}
    try:
        for f in range(start, end + 1):
            sc.frame_set(f); M = M0 @ p.room(); P = joints._stands(p)
            for s in ankle: ankle[s].append(M @ P[p.bone['foot' + s]][1]); low[s].append([M @ q for q in b.under(P, s)])
    finally: sc.frame_set(now[0], subframe=now[1])
    heights = {s: [min(q.z for q in x) - b.floor for x in low[s]] for s in low}
    gone = (film[-1]['hips'] - film[0]['hips']).dot(ahead)
    ground = 0.0 if abs(gone) > .1 * leg else act['ground'] if act and 'ground' in act else None      # the rig's units a second
    if ground is None: raise ValueError(f'gait_notes: the clip of {rig.name} neither travels nor says how fast the ground runs. Give it the travel (motion.gait(..., travel=True)), or use rig_check.slide')
    speed = ground + gone * fps / n
    # which frames a foot stands on: what the clip says of itself, or else its lowest places
    if act and 'stance' in act and 'from' in act and start == act['from']:
        d = act['stance']; down = {s: [((i / n + (0 if s == '.L' else .5)) % 1) <= d + 1e-6 for i in range(n)] for s in ankle}
    else: down = {s: gait._steady([h < .01 * leg for h in heights[s][:-1]], 2) for s in ankle}
    run = Vector(ahead) * (ground / fps); slide = drift = snap = 0.0; where = {}
    for s in ankle:
        add = Vector()
        first = next((i for i in range(n) if down[s][i] and not down[s][i - 1]), 0)
        for j in range(first, first + n):
            i = j % n
            if not down[s][i]: add = Vector(); continue
            if not down[s][(i + 1) % n] or i + 1 > n: continue
            A, B = low[s][i], low[s][i + 1]; touch = sorted(range(len(A)), key=lambda k: A[k].z + B[k].z)[:max(3, len(A) // 50)]
            move = sum((B[k] - A[k] for k in touch), Vector()) / len(touch) + run; move.z = 0; add += move
            if move.length > slide: slide = move.length; where['slide'] = (s, start + i + 1)
            if add.length > drift: drift = add.length; where['drift'] = (s, start + i + 1)
        for i in range(n):
            if down[s][i] and not down[s][i - 1]:      # a landing: the step before and the step after, over the ground
                a0 = ankle[s][i - 1] if i else ankle[s][n - 1] - (ankle[s][n] - ankle[s][0])
                before = ankle[s][i] - a0 + run; after = ankle[s][i + 1] - ankle[s][i] + run
                v = (after - before).length * fps / max(abs(speed), 1e-9)
                if v > snap: snap = v; where['snap'] = (s, start + i)
    sink = hover = 0.0
    for s in ankle:
        for i in range(n + 1):
            h = heights[s][i]
            if -h > sink: sink = -h; where['sink'] = (s, start + i)
            if down[s][i % n] and h > hover: hover = h; where['hover'] = (s, start + i)
    side = {'.L': 'left', '.R': 'right'}; cm = lambda x: f'{x * real * 100:.1f} cm'; at = lambda k: (side[where[k][0]], where[k][1])
    if slide > SLIDE * leg or drift > DRIFT * leg:
        k = 'slide' if slide > SLIDE * leg else 'drift'; w, f = at(k); said.append(should(f'the standing {w} foot moves against the ground: {cm(slide)} in one frame, {cm(drift)} in one contact (frame {f})', 'Move the figure, or the ground, at the clip\'s own speed (gait(...)["speed"]); a standing foot is solved for that speed and no other'))
    if snap > SNAP and n < FEW: said.append(note(f'{n} frames a cycle are too few to tell a snap from a quick landing (the ankle\'s speed changes by {snap:.0%} across one)', 'Check the same gait at a higher frame rate'))
    elif snap > SNAP: w, f = at('snap'); said.append(should(f'the {w} foot snaps as it lands at frame {f}: its speed over the ground changes by {snap:.0%} of the speed of travel in one frame', 'Let the swing end with the speed of the ground: motion.gait does this; a clip keyed by hand needs an ease into the contact'))
    if sink > SINK * leg: w, f = at('sink'); said.append(should(f'the {w} sole is {cm(sink)} under the floor at frame {f}', 'Lift the ankle, or lower the floor to where the feet stand'))
    if hover > HOVER * leg: w, f = at('hover'); said.append(should(f'the {w} sole hovers {cm(hover)} over the floor at frame {f}, where the foot should stand', 'Lower the hips or the ankle until the sole touches'))
    for x in motion.loop_notes(rig, n, start, posed=True) if ground or abs(gone) <= .1 * leg else []:      # the join is a landing: on few frames a change of speed there is one too
        said.append(note(f'{x.seen}; with {n} frames a cycle that may be the landing itself', x.fix) if n < FEW and 'changes speed at the join' in x.seen else x)
    out = {'slide': slide * real, 'drift': drift * real, 'snap': snap, 'sink': sink * real, 'hover': hover * real, 'speed': speed * real, 'stance': {s: sum(d) / n for s, d in down.items()}}
    out['notes'] = finding.done(said, rig.name, 'motion.gait_notes', quiet, f'{rig.name}: the standing feet keep the ground\'s speed, land without a snap and stay on the floor')
    return out
