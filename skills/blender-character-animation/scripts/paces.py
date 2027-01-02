"""Walks, jogs and sprints computed from a small table, at any speed the table holds, on any person's rig; and the checks of such a clip.

    import motion as m
    w = m.gait(rig, 'walk')                     # one cycle, two steps, on the spot; travel=True moves the figure, speed= in metres a second
    w['speed'], w['travel']                     # what an engine needs: metres a second, and the metres covered at each frame
    m.gait_notes(rig)                           # a standing foot that moves against the ground, a snap at a landing, a sole in or over the floor, the loop

A planted foot goes back at exactly the ground's speed and the leg is solved to reach it. In the swing, thigh and knee run on curves of their own;
near the ground the ankle passes over to the position, speed and acceleration of the standing leg, over longer where few frames would jerk. Each link up the body moves a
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
# down that lies in front of the hips, and `forward` more of it for each metre a second over the table's speed (a fast jog would else trail
# the thigh further than a hip goes); knee: the least bend of the standing leg; off: the same as the toes leave; most: the most it may bend before
# the pace is refused; sink, bounce: how far the hips stay under standing height and half of their rise and fall, as shares of the leg; high: the share
# of the cycle (after a left footfall) when they are highest (None: worked out from the stance, so that a body in the air is on a rise and fall);
# heel: degrees the toes are up at touch-down; flat: when the foot is down; rise: when the heel leaves; push: degrees the heel is up at toe-off;
# curl: how late in that time the heel comes up (a power); toe: most degrees the toes bend; knee_swing, thigh: (when in the swing, degrees) of the
# knee's most bend and of the thigh's furthest reach ahead; fold_more: degrees more of that knee for each metre a second over the table's speed;
# width: half the distance between the two feet, as a share of the measured walk's and of the ankle's distance from the middle; toeout: share of the
# walk's; level: when in the swing the foot is nearly level again; hike: degrees the swinging side's hip is drawn up; round: how far the swinging ankle
# goes out to the side, as a share of the leg; clear: share of CLEAR that a swinging sole is asked to pass over the floor; lean: trunk and head forward; nod: of the chest; pelvis: turn, drop (degrees, each way), sway (metres);
# chest: turn against the hips, each way; arm: middle and half of the upper arm's swing, ahead; elbow: middle and half of its bend; droop: of the wrist.
# Stance: measured runners stand about .40 of the cycle at 3 m/s and .24 to .30 at 7; the issue that asked for these paces gave .23 and .165, one
# author's choice for a drawn run with a long time in the air. The jog is near the measured ones; the sprint's .21 is our choice, so that the foot lands
# nearer the hips.
PACES = {
    'walk':   dict(knee_swing=(.33, 61), thigh=(.82, 23), fold_more=0, width=(1.0, .40), toeout=1.0, hike=2.0, round=.012, speed=1.40, cycle=1.05, holds=(.40, 2.00), longer=.50, stance=.60, shorter=.04, forward=0.0, ahead=.375, knee=10, off=4, most=45, clear=1/3, sink=.007, bounce=.024, high=None,
                   heel=25, flat=.12, rise=.34, push=67, curl=2.6, toe=40, level=.60,
                   lean=(3, 0), nod=.8, pelvis=(5.0, 5.0, .030), chest=4, arm=(-7, 17), elbow=(18, 10), droop=8),
    'jog':    dict(knee_swing=(.38, 92), thigh=(.74, 40), fold_more=10, width=(.6, .55), toeout=.7, hike=0.0, round=0.0, speed=3.00, cycle=.715, holds=(2.00, 4.60), longer=.66, stance=.39, shorter=.015, forward=0.05, ahead=.27, knee=17, off=15, most=75, clear=1, sink=.030, bounce=.025, high=None,
                   heel=6, flat=.11, rise=.13, push=70, curl=2.3, toe=30, level=.70,
                   lean=(8, 3), nod=1.5, pelvis=(7.0, 4.0, .018), chest=7, arm=(-8, 30), elbow=(88, 14), droop=10),
    'sprint': dict(knee_swing=(.40, 125), thigh=(.68, 66), fold_more=4, width=(.6, .55), toeout=.7, hike=0.0, round=0.0, speed=7.00, cycle=.620, holds=(4.00, 9.00), longer=.60, stance=.21, shorter=.022, forward=0.0, ahead=.33, knee=20, off=25, most=80, clear=1, sink=.035, bounce=.033, high=None,
                   heel=-6, flat=.04, rise=.04, push=64, curl=1.9, toe=30, level=.50,
                   lean=(15, 8), nod=2.0, pelvis=(8.0, 4.0, .010), chest=10, arm=(-6, 55), elbow=(96, 28), droop=5),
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
TRAIL = .4            # of the same, on short legs in a sprint: the thigh has less room to trail
MOST_SWING = 140      # degrees of knee the swing may fold
CARRY = (.45, .50)    # of the leg: how far the standing leg's acceleration may carry a swinging ankle before it is held back, and what it does not pass
BLEND = .15           # of the swing: the time near the ground over which the ankle passes from the standing leg's way to the swing's
FASTEST = 260         # degrees in one swing: the most speed the swing's angle curves take from the standing leg
STRAIGHTER = 3        # degrees: how much straighter than it lands the knee of a swinging leg may go
QUICKEST = 1 / 3      # seconds: the shortest cycle short legs are hurried to
OVER = 8              # degrees the foot turns on after it leaves the ground
UP, DOWN = (14, 30), (-48, -58)      # degrees: where the ankle of a swinging foot begins to slow as it bends up or down, and what it does not pass
                                      # (a cartoon's long feet are let bend up further, or they would scrape)
CLOSEST = .006        # of the leg: and never closer than this, or the foot reads as standing
LANDINGS = (.15, .21, .27, .33, .40)      # of the swing: the time before a landing over which the ankle passes to the standing leg's way; the first that
SOFT = .75            # changes the ankle's speed by less than this share of the speed of travel in one frame is taken (few frames need longer)
STRAIGHT_OFF = STRAIGHTER      # degrees: how much straighter than it leaves the knee may go just after the toes leave
HEADS = .29           # a figure whose foot is this much longer for its leg than a grown one's is under about 3 heads, where the gaits are not sound
BACK = (39.0, 41.5)   # degrees the thigh of a swinging leg trails before it is held back, and what it does not pass (a hip goes back 42 at most)
TOES_UP = (38, 47)    # the same for an ankle bent up (48 at most)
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
    def __init__(self, F, T, speed, seconds, swing=True):
        p, b = F.p, F.b; self.F, self.p, self.b, self.g, self.T = F, p, b, F.g, T
        self.k = F.k; self.leg_m = b.tall * F.real; self.n_m = math.sqrt(self.leg_m / gait.LEG); self.speed, self.seconds = speed, seconds
        self.stubby = _stubby(F); self.stride = speed * seconds / F.real                      # the rig's units a cycle
        like = speed / self.n_m                                     # the speed of the measured adult that moves alike (dynamic similarity)
        self.more = like - T['speed']; self.d = (T['stance'] - T['shorter'] * self.more) * (1 - (.6 * self.stubby if T['stance'] < .3 else 0.0))
        self.small = max(.5, min(1.5, self.stride / (T['speed'] * T['cycle'] * self.k)))      # short steps turn and swing less
        half = max(gait.BASE * self.k / 2 * T['width'][0], T['width'][1] * abs(b.ankle['.L'].dot(p.left)), F.clear); self.lat = {'.L': half, '.R': -half}
        self.lead = (T['ahead'] - SLOWER * min(0.0, self.more) + T['forward'] * max(0.0, self.more) + (TRAIL * self.stubby if T['stance'] < .3 else 0.0)) * self.stride * self.d      # slower than the table's speed, the foot lands a little further ahead and trails less
        self.mid = (b.hip['.L'] + b.hip['.R']) / 2; self.line = Vector((self.mid.x, self.mid.y, 0)); self.free = b.head[self.g['hips']]
        knee = b.head[self.g['shin.L']]; self.l1, self.l2 = (knee - b.hip['.L']).length, (b.ankle['.L'] - knee).length
        self.A = T['bounce'] * b.tall * max(.3, 1 - WADDLE * self.stubby);      # short steps lift the hips little: more would be a crouch at every landing
        self.Z = self.mid.z - T['sink'] * b.tall - self.A; self.short = None; self.scrapes = 0.0; self.window = BLEND
        self.Z = self._height()
        if self.short or not swing: return
        self.swings = {s: self._swing(s) for s in ('.L', '.R')}; self._land()

    def _land(self):
        """Takes the shortest time before a landing in which the ankle can be brought to the standing leg's speed without a jerk at this frame rate."""
        n = round(self.seconds * self.F.fps); best = None
        for self.window in LANDINGS:
            jerk = max((self.foot(s, o - 1 / n)[1] - 2 * self.foot(s, o)[1] + self.foot(s, o + 1 / n)[1]).length for s, o in (('.L', 0.0), ('.R', 0.0))) * self.F.fps * self.F.real / self.speed
            if best is None or jerk < best[0]: best = (jerk, self.window)
            if jerk <= SOFT: break
        self.window = best[1]

    # ---------------- the hips
    @property
    def high(self):
        """When the hips are highest. In a run that is the middle of the time in the air (they are lowest as the weight passes over the foot);
        in a walk they are highest over the standing leg."""
        if self.T['high'] is not None: return self.T['high']
        return (self.d + .5) / 2 if self.d < .5 else self.d / 2 - .05

    def z(self, f): return self.Z + self.A * math.cos(4 * math.pi * (f - self.high))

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
        if f < T['flat']: return T['heel'] * calm * (1 - f / T['flat']) ** 3 if not self.stubby else T['heel'] * calm * (1 - _s5(f / T['flat']))       # the foot is already coming down as the heel touches, so the knee does not give with a jerk
        if f <= rise: return 0.0
        t = (f - rise) / (d - rise); return -T['push'] * calm * self.soft * t ** T['curl']      # leaves the flat foot with no speed and no acceleration, and is turning fastest as the toes leave

    @property
    def soft(self): return min(1.0, .35 + .65 * self.small) * min(1.0, .25 + .75 * .23 * self.b.tall / max((self.F.ball['.L'] - self.b.ankle['.L']).xy.length, 1e-9))      # large feet on short legs roll less

    def stood(self, s, f):
        """(how the foot stands, its ankle) on the ground at this share of the cycle; f may be a little under 0 or over d, to read speeds."""
        return self.F.foot(s, self.flat(s, f), self.pitch(f), gait.TOE * self.T['toeout'])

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
                Z = min(Z, at.z + math.sqrt(room) - h.z - self.A * math.cos(4 * math.pi * (self.own(s, f) - self.high)))
        self.Z = Z; bend = min(max(self.knee(s, self.d * i / 20) for i in range(4, 14)) for s in ('.L', '.R'))
        if bend > T['most']: self.short = f'to reach that far the standing knee would bend {bend:.0f} degrees, and {T["most"]} is the most of this pace'
        else:
            up = self._ankle_up()
            if up > joints.LIMITS['ankle']['bend up'][1] - .5: self.short = f'the standing ankle would bend up {up:.0f} degrees, and {joints.LIMITS["ankle"]["bend up"][1]} is the most an ankle does'
        return Z

    def _ankle_up(self):
        """The most a standing ankle bends up, measured as joints.check measures it."""
        b, g, p, most = self.b, self.g, self.p, 0.0
        for i in range(21):
            f = self.d * i / 20; hips = self.pelvis(f); move = self.line + self.sway(f) + p.up * self.z(f) - self.free - hips @ (self.mid - self.free); q, at = self.stood('.L', f)
            v = at - (b.head[g['hips']] + move + hips @ (b.hip['.L'] - b.head[g['hips']])); turns = b.leg('.L', hips, move, at, q, p.ahead * -v.z + p.up * v.dot(p.ahead))[0]
            if 'foot.L' in g: most = max(most, joints._measure(p, 'ankle', '.L', turns[g['foot.L']])['bend up'])
        return most

    # ---------------- the swinging leg
    def seen(self, s, f):
        """(ankle ahead of its hip, ankle's height, degrees the toes are up, ankle off its line to the side) of the standing leg."""
        _, at = self.stood(s, f); return (at - self.hip(s, f)).dot(self.p.ahead), at.z, self.pitch(f), at.dot(self.p.left) - self.lat[s] - self.line.dot(self.p.left)

    def span(self, knee):
        """From hip to ankle with the knee bent so many degrees, in the rig's units."""
        return math.sqrt(self.l1 ** 2 + self.l2 ** 2 + 2 * self.l1 * self.l2 * math.cos(math.radians(knee)))

    def angles(self, s, f, at=None):
        """(thigh ahead of hanging, knee bend) of the standing leg."""
        return self.leg_angles(self.hip(s, f), self.stood(s, f)[1] if at is None else at)

    def _swing(self, s):
        """The curves of one leg through the air (thigh, knee, how far the toes are up, ankle out to the side), and what is added to keep the sole off
        the floor. Thigh and knee are curves of their own, as they are measured; each leaves and lands with the angle, speed and acceleration of the
        standing leg, so the ankle does too."""
        d = self.d; L = 1 - d; h = .002; T = self.T
        def speeds(end, way):                               # value, speed and acceleration where the foot lands or leaves, read off the stance
            y0, y1, y2, y3 = ((*self.seen(s, end + way * h * i), *self.angles(s, end + way * h * i)) for i in range(4))
            return [(float(y0[j]), way * (4 * y1[j] - 3 * y0[j] - y2[j]) / (2 * h) * L, (2 * y0[j] - 5 * y1[j] + 4 * y2[j] - y3[j]) / h ** 2 * L * L) for j in range(6)]
        ahead, high, turned, aside, thigh, knee = zip(speeds(d, -1), speeds(0, 1))
        # the angle curves take only a moderate speed from the ends and no acceleration: what the ankle itself does there comes from the blend (through)
        thigh, knee = ([(v, max(-FASTEST, min(FASTEST, u)), 0.0) for v, u, _ in x] for x in (thigh, knee))
        short = (.5 + .5 * min(self.small, 1.2)) * (1 - (self.stubby if d < .3 else 0.0))                   # short steps fold and reach less
        when, deep = T['knee_swing']; deep = max(knee[0][0] + 5, knee[1][0] + 10, min(MOST_SWING, (deep + T['fold_more'] * self.more) * short))
        far, reach = T['thigh']; reach = max(thigh[1][0] + 2, thigh[0][0] + 5, reach * short)
        # the foot goes on turning a little after it leaves
        over = OVER * max(.3, 1 - WADDLE * self.stubby); on = min(.3, max(.04, 2 * over / max(abs(turned[0][1]), 1e-9)))
        # each with a point on the way up and down, or the speeds at the two ends would bend the curve back on itself
        C = {'thigh': _Through(thigh[0], [(far * .55, thigh[0][0] + .55 * (reach - thigh[0][0])), (far, reach)], thigh[1]),
             'knee': _Through(knee[0], [(when, deep), (when + .5 * (1 - when), knee[1][0] + .42 * (deep - knee[1][0]))], knee[1]),
             'ends': [(ahead[i], high[i]) for i in (0, 1)],
             'pitch': _Through(turned[0], [(on, turned[0][0] - over), (T['level'], turned[1][0] * .25)], turned[1]),
             'aside': _Through(aside[0], [(.4, aside[1][0] + (1 if s == '.L' else -1) * T['round'] * self.b.tall * (1 + WADDLE * self.stubby))], aside[1])}
        e = -self.pitch(d); toes = e - self.F.tipped(s, e); lift = [0.0]
        for _ in range(30):
            worst, at = 0.0, None
            for i in range(2, 39):
                t = i / 40; q, ankle, bent = self.through(s, t, (C, toes, lift))
                low = float(self.F.sole(s, q, ankle, q @ Quaternion(self.p.left, math.radians(-bent)))[:, 2].min()) - self.b.floor
                asked = max(CLOSEST, CLEAR * T['clear'] * max(.1, 1 - 4 * self.stubby), (2.0 if self.stubby > HEADS else 1.4) * CLOSEST * min(1.0, 4 * self.stubby))      # a walk's toes pass close over the ground, but clearly over it, and more so where the leg is short
                need = asked * self.b.tall * self._raised(t) - low
                if need / self.b.tall > worst: worst, at = need / self.b.tall, t
            if at is None or worst < .002 or lift[0] >= MOST_LIFT * self.b.tall: break
            lift[0] = min(lift[0] + worst * self.b.tall / max(self._raised(at), .2), MOST_LIFT * self.b.tall)
        if at is not None and worst > SINK + asked: self.scrapes = max(self.scrapes, worst)
        return C, toes, lift

    def _raised(self, t):
        """Where in the swing a sole that would scrape is lifted: all of it but the two ends. Before a landing on a short leg the lift is let go over twice
        as long, or the ankle comes down with a jerk on a slow walk."""
        return _s5(t / .15) * _s5((1 - t) / (.15 + .15 * min(1.0, max(0.0, 10 * (self.stubby - .05)))))

    def _carried(self, q):
        """How far the standing leg's acceleration takes the swinging ankle. On a short leg with a long foot it would carry it further than the leg is
        long, so past a share of the leg it nears a limit; at the ground, where it is small, it is untouched."""
        return math.copysign(_eased(abs(q), CARRY[0] * self.b.tall, CARRY[1] * self.b.tall), q)

    def leg_angles(self, hip, ankle):
        """(thigh ahead of hanging, knee bend) in degrees in the plane of travel, for an ankle here under this hip."""
        v = ankle - hip; x, y = v.dot(self.p.ahead), v.z; l1, l2 = self.l1, self.l2
        k = math.acos(max(-1.0, min(1.0, (x * x + y * y - l1 * l1 - l2 * l2) / (2 * l1 * l2))))
        return math.degrees(math.atan2(x, -y) + math.atan2(l2 * math.sin(k), l1 + l2 * math.cos(k))), math.degrees(k)

    def through(self, s, t, curves=None):
        """(how the foot is turned, where its ankle is, degrees the toes are bent up) at this share of the swing."""
        C, toes, lift = curves or self.swings[s]; p = self.p; f = self.d + t * (1 - self.d); hip = self.hip(s, f)
        inside = _s5(t / .2) * _s5((1 - t) / .2)                                                         # nothing is eased where the swing meets the standing leg
        thigh, knee = C['thigh'](t), C['knee'](t)
        least = C['knee'].knots[-1][0]                           # the knee comes to the ground bent as it lands, not straightened further and bent again
        knee += (_eased(knee, least, least - STRAIGHTER) - knee) * inside
        a, b_ = math.radians(thigh), math.radians(thigh - knee)
        ahead_ = self.l1 * math.sin(a) + self.l2 * math.sin(b_); up = hip.z - self.l1 * math.cos(a) - self.l2 * math.cos(b_)
        # near the ground the ankle goes on as it left the standing leg, or comes in as it will stand: position, speed and acceleration
        for (x, z), tau, w in ((C['ends'][0], t, 1 - _s5(t / BLEND)), (C['ends'][1], t - 1, 1 - _s5((1 - t) / self.window))):
            if w > 0: ahead_ += w * (x[0] + tau * x[1] + self._carried(.5 * tau * tau * x[2]) - ahead_); up += w * (z[0] + tau * z[1] + self._carried(.5 * tau * tau * z[2]) - up)
        at = p.ahead * (hip.dot(p.ahead) + ahead_) + p.left * (self.lat[s] + self.line.dot(p.left) + C['aside'](t))
        at.z = up
        v = at - hip; v -= p.left * v.dot(p.left); far = v.length        # in the plane of travel, as the knee angles are read (leg_angles)
        if t < .5: floor, more, edge = C['knee'].knots[0][0], STRAIGHT_OFF, 1.0          # from the moment the toes leave: at that moment the leg is as long as it stands, so nothing jumps
        else: floor, more, edge = least, STRAIGHTER, _s5((1 - t) / .02)
        soft, most = self.span(floor), self.span(max(0.0, floor - more)) - self.span(floor)
        if far > soft and most > 0: at = at + v * (((soft + most * math.tanh((far - soft) / most)) / far - 1) * edge)      # tanh: it sets in with no step in speed or acceleration
        at.z += lift[0] * self._raised(t)                        # (only a sole that would scrape is lifted past that)
        shin = self.leg_angles(hip, at); shin = shin[0] - shin[1]
        loose = C['pitch'](t) - shin; bent = loose + (_eased(_eased(loose, *(u + 60 * self.stubby for u in UP)), *DOWN) - loose) * inside      # and the foot goes with the shin as far as an ankle does not
        out = (1 if s == '.L' else -1) * gait.TOE * self.T['toeout'] - self.F.yaw[s]
        bent = _eased(bent, *TOES_UP)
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
            d, _, gap = b.leg(s, hips, move, at, q, way)
            own = (f if s == '.L' else f + .5) % 1
            if own > self.d:                                    # the swinging thigh trails no further than a hip goes back, measured against the pelvis as joints.check measures it
                hip = b.head[g['hips']] + move + hips @ (b.hip[s] - b.head[g['hips']]); thigh = (b.head[g['shin' + s]] - b.hip[s]).normalized(); t = (own - self.d) / (1 - self.d)
                for _ in range(3):
                    back = math.degrees(math.asin(max(-1.0, min(1.0, -(d[g['leg' + s]] @ thigh).dot(p.ahead)))))
                    if back <= BACK[0]: break
                    turn = math.radians(back - _eased(back, *BACK)) * _s5(t / .04) * _s5((1 - t) / .04); v = at - hip; x, y = v.dot(p.ahead), v.z      # the whole leg is turned forward about the hip, its knee kept
                    at = at + p.ahead * (x * math.cos(turn) - y * math.sin(turn) - x) + p.up * (x * math.sin(turn) + y * math.cos(turn) - y)
                    v = at - hip; way = p.ahead * -v.z + p.up * v.dot(p.ahead); d, _, gap = b.leg(s, hips, move, at, q, way)
            turns.update(d); short = max(short, gap)
            if 'toe' + s in g: turns[g['toe' + s]] = Quaternion(p.left, math.radians(-toes))
        lean, head = T['lean']; two = g['spine'] != g['chest']
        def trunk(link):
            turn = (T['chest'] - 0) * small * self.wave(f, link); nod = T['nod'] * math.cos(4 * math.pi * (f - LAG[link] - self.high + .25))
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
            want = Quaternion(p.left, math.radians(head + .35 * T['nod'] * math.cos(4 * math.pi * (f - LAG['head'] - self.high + .25)))) @ Quaternion(p.up, math.radians(.15 * T['chest'] * small * self.wave(f, 'head')))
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


def _range(T, leg_m):
    k = math.sqrt(leg_m / gait.LEG); return T['holds'][0] * k, T['holds'][1] * k


def _fit(F, T, speed, swing=True):
    """(the _Cycle or None, its frames, why not): at the frames that keep the shape of the table, or two fewer where the standing leg cannot reach
    over so long a cycle."""
    n, seconds = _frames(T, speed, F.b.tall * F.real, F.fps, _stubby(F)); short = None
    if n < 8: return None, n, f'two steps take {seconds:.2f} s, which is {seconds * F.fps:.0f} frames at {F.fps:g} a second: too few to show them. Animate at {math.ceil(8 / seconds)} frames a second or more'
    for frames in (n, n - 2):
        if frames < 8: break
        C = _Cycle(F, T, speed, frames / F.fps, swing)
        if not C.short: return C, frames, None
        short = short or C.short
    return None, n, short


def _holds(F, T):
    """The speeds this figure can take at this pace, as [(from, to)] in whole hundredths of a metre a second, each end tried before it is named."""
    F.tip, kept = T['toe'], F.tip; lo, hi = _range(T, F.b.tall * F.real); a, b_ = math.ceil(lo * 100 - 1e-6), math.floor(hi * 100 + 1e-6)
    tried = {}
    def ok(c):
        if c not in tried: tried[c] = _fit(F, T, c / 100, False)[0] is not None
        return tried[c]
    marks = sorted({a, b_, *(a + round((b_ - a) * i / 40) for i in range(41))}); out = []; start = None
    def edge(bad, good):
        while abs(good - bad) > 1: mid = (good + bad) // 2; good, bad = (mid, bad) if ok(mid) else (good, mid)
        return good
    for i, c in enumerate(marks):
        if ok(c) and start is None: start = edge(marks[i - 1], c) if i else c
        elif not ok(c) and start is not None: out.append((start, edge(c, marks[i - 1]))); start = None
    if start is not None: out.append((start, b_))
    F.tip = kept
    return [(x / 100, y / 100) for x, y in out]


def _said(spans): return ' and '.join(f'{a:.2f} to {b_:.2f}' for a, b_ in spans)


def gait_cycle(F, name, table, speed):
    """The _Cycle of a figure for a pace at a speed, refusing in words what the figure cannot do."""
    T = table; leg_m = F.b.tall * F.real; lo, hi = _range(T, leg_m); inside = lo - 1e-9 <= speed <= hi + 1e-9
    if inside:
        C, n, why = _fit(F, T, speed)
        if C: return C, n
    spans = _holds(F, T)
    others = [f'{o} ({_said([x])})' for o, P in PACES.items() if o != name for x in _holds(F, P) if x[0] <= speed <= x[1]]
    take = (f'It can do this pace from {_said(spans)} m/s' if spans else f'It cannot do this pace at {F.fps:g} frames a second') + (f'. At {speed:.2f} m/s take {" or ".join(others)}' if others else '')
    if not inside: raise ValueError(f'gait: a {name} at {speed:.2f} m/s on legs of {leg_m:.2f} m (hip to ground) is outside what this pace holds. {take}. Nothing was keyed')
    raise ValueError(f'gait: this figure cannot {name} at {speed:.2f} m/s: {why}. {take}. Nothing was keyed')


def _sane(T, speed, start):
    """Refuses in words what would otherwise stop with a Python error, or key something odd."""
    for k, like in PACES['walk'].items():
        v = T[k]; pair = isinstance(like, tuple); x = v if pair and isinstance(v, (tuple, list)) else [v]
        if k == 'high' and v is None: continue
        if (pair and (not isinstance(v, (tuple, list)) or len(v) != len(like))) or not all(isinstance(q, (int, float)) and not isinstance(q, bool) and math.isfinite(q) for q in x): raise ValueError(f'gait: {k}={v!r} is not {f"{len(like)} numbers" if pair else "a number"}. Nothing was keyed')
    for k, i, lo, hi in (('knee_swing', 0, .05, .95), ('thigh', 0, .1, .95), ('toe', None, 0, 90), ('push', None, 0, 90), ('heel', None, -45, 45), ('elbow', 0, 0, 150), ('elbow', 1, 0, 75), ('arm', 1, 0, 120), ('width', 0, 0, 5), ('width', 1, 0, 2), ('clear', None, 0, 10)):
        v = T[k] if i is None else T[k][i]
        if not lo <= v <= hi: raise ValueError(f'gait: {k}={T[k]!r}: {"it" if i is None else ("the first" if i == 0 else "the second")} is to be from {lo} to {hi}. Nothing was keyed')
    for k, lo, hi in (('speed', 1e-6, 100), ('cycle', .1, 20), ('stance', .1, .8), ('longer', 0, 2), ('flat', .005, .5), ('level', .1, .9)):
        if not lo <= T[k] <= hi: raise ValueError(f'gait: {k}={T[k]!r} is outside {lo} to {hi}. Nothing was keyed')
    if speed is not None and (isinstance(speed, bool) or not isinstance(speed, (int, float)) or not math.isfinite(speed) or speed <= 0): raise ValueError(f'gait: speed={speed!r} is not a speed over 0 in metres a second')
    if isinstance(start, bool) or not isinstance(start, int): raise ValueError(f'gait: start={start!r} is not a whole frame')


def gait_(rig, table='walk', speed=None, name=None, start=1, travel=False, names=None, **change):
    """See motion.gait."""
    if isinstance(table, str):
        if table not in PACES: raise ValueError(f'gait: no pace called {table!r}. There are: {", ".join(PACES)}; or give a table of your own with the keys of paces.PACES["walk"]')
        label, T = table, dict(PACES[table])
    elif isinstance(table, dict): label, T = 'gait', {**PACES['walk'], **table}
    else: raise ValueError(f'gait: {table!r} is no pace. There are: {", ".join(PACES)}; or give a table of your own with the keys of paces.PACES["walk"]')
    unknown = [k for k in (*change, *T) if k not in PACES['walk']]
    if unknown: raise TypeError(f'gait: a pace has no setting {", ".join(unknown)}. It has: {", ".join(PACES["walk"])}')
    T.update(change)
    if name is not None and not isinstance(name, str): raise ValueError(f'gait: name={name!r} is not a name for a clip. Nothing was keyed')
    if not isinstance(travel, bool): raise ValueError(f'gait: travel={travel!r} is not True or False. Nothing was keyed')
    name = name or label
    _sane(T, speed, start); scale = rig.matrix_world.to_scale()
    if max(scale) - min(scale) > .01 * max(scale): raise ValueError(f'gait: {rig.name} is scaled by {tuple(round(x, 2) for x in scale)}, so a metre is not the same along each axis and no speed would be true. Give it one scale (apply it: bpy.ops.object.transform_apply). Nothing was keyed')
    F = _Stance(rig, names, 'gait'); F.tip = T['toe']
    v = speed if speed is not None else T['speed'] * math.sqrt(F.b.tall * F.real / gait.LEG)
    C, n = gait_cycle(F, label, T, v)
    act = F.begin(name); poses = [C.pose(i / n) for i in range(n)]
    covered = {start + i: v * i / F.fps for i in range(n + 1)}
    rows = {start + i: poses[i % n][:2] for i in range(n + 1)}
    if C.d < .5 and F.fps < 50:                  # a running foot moves far between two frames and the joints turn in arcs: a key on the half frame keeps it off the floor
        rows.update({start + i + .5: C.pose((i + .5) / n)[:2] for i in range(n) if any(((i + .5) / n + o) % 1 <= C.d + 1 / n for o in (0, .5))})
    F.key(rows, {f: F.p.ahead * v * (f - start) / F.fps / F.real for f in rows} if travel else None)
    act['gait'] = label; act['maker'] = 'paces'; act['speed'] = v; act['stride'] = v * n / F.fps; act['ground'] = 0.0 if travel else v / F.real; act['from'], act['to'] = start, start + n; act['stance'] = C.d
    act['covered'] = [covered[start + i] for i in range(n + 1)]
    gap = max(x[2] for x in poses) * F.real
    said = []
    if gap > .005: said.append(should(f'a leg falls {gap * 100:.1f} cm short of its place', 'Take a slower speed, or a shorter stance'))
    if C.scrapes: said.append(should(f'a swinging sole still passes {C.scrapes * F.b.tall * F.real * 100:.1f} cm under where it should, lifted as far as this goes', 'Take a slower speed, or lift the swing: change hike= or knee_swing='))
    if C.d * n < 3: said.append(note(f'each foot stands {C.d * n:.1f} frames at {F.fps:g} a second, too few to show how it rolls', 'Animate at a higher frame rate'))
    if C.d < .5 and F.fps < 50: said.append(note(f'an exported file keeps whole frames only, and between those of {F.fps:g} a second a running foot can sink into the floor', 'For a game, set 60 frames a second before gait'))
    if _stubby(F) > HEADS: said.append(should('this figure is under about 3 heads, where the paces are not sound: a knee can pop and a landing snap', 'Look at the clip frame by frame, or key the movement by hand'))
    said += [should(f'joints.check: {x.seen}', 'Take a slower speed, or another pace') for x in joints.check(rig, start, start + n - 1, names=names, quiet=True) if x.severity == 'must fix']
    if said: finding.show(finding.about(said, rig.name, 'motion.gait'), '  ')
    return {'action': act, 'start': start, 'end': start + n, 'frames': n, 'speed': v, 'stride': v * n / F.fps, 'stance': C.d, 'seconds': n / F.fps, 'travel': covered, 'holds': _range(T, F.b.tall * F.real)}      # holds: the table's range on legs this long; a figure may refuse the ends of it


# ------------------------------------------------------------------ does a computed clip hold?
# Limits, from what sound walks measure on the kit's builds at 24, 30 and 60 frames a second: slide and drift .001 of the leg, sink .006, hover 0, and a
# change of .05 to .65 at a landing (the leg is near straight there, so the most comes from short legs and few frames).
SLIDE, DRIFT = .012, .02          # a standing foot against the ground: in one frame, and added up over one contact
SNAP = .80                        # the change of the ankle's speed over the ground across a landing, as a share of the speed of travel
FEW = 14                           # frames a cycle under which a landing is only noted
SINK, HOVER = .012, .02           # a sole under the floor on any frame, and over it while its foot should stand


def notes(rig, start=None, end=None, names=None, quiet=False):
    """Reads the skeleton as posed on every whole frame and says where a computed (or any) gait does not hold: a standing foot that moves against
    the ground, a snap at a landing, a sole in or over the floor, the loop. It reads the foot's bones and the kit's sole, not the skin (a heel of the
    skin rolls some millimetres more), and it does not look at the arms, the head, the trunk or the order in which they move, nor at the loop of a
    clip that travels. A clip that does not say when its feet stand (keyed by hand, or elsewhere) is judged by where a foot is both low and about
    as fast as the ground; a snap is then only noted. Returns {'slide' (metres, worst in one frame), 'drift' (metres, worst in one contact), 'snap'
    (share of the speed), 'sink', 'hover' (metres), 'speed', 'stance', 'notes'}."""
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
    # which frames a foot stands on: what the clip says of itself, or else where it is low and goes with the ground
    run = Vector(ahead) * (ground / fps); marked = bool(act and 'stance' in act and 'from' in act and start == act['from'])
    def touch(s, i):                                 # how far the place that touches the ground moves from frame i to the next, over the ground
        A, B = low[s][i], low[s][i + 1]; on = sorted(range(len(A)), key=lambda k: A[k].z + B[k].z)[:max(3, len(A) // 50)]
        move = sum((B[k] - A[k] for k in on), Vector()) / len(on) + run; move.z = 0; return move
    if marked: d = act['stance']; down = {s: [((i / n + (0 if s == '.L' else .5)) % 1) <= d + 1e-6 for i in range(n)] for s in ankle}
    else: down = {s: gait._steady([heights[s][i] < .01 * leg and touch(s, i).length < .35 * abs(speed) / fps for i in range(n)], 2) for s in ankle}
    slide = drift = snap = 0.0; where = {}
    for s in ankle:
        add = Vector()
        first = next((i for i in range(n) if down[s][i] and not down[s][i - 1]), 0)
        for j in range(first, first + n):
            i = j % n
            if not down[s][i]: add = Vector(); continue
            if not down[s][(i + 1) % n] or (not marked and not (down[s][i - 1] and down[s][(i + 2) % n])): continue      # unmarked: not the looks at which it lands and leaves
            move = touch(s, i); add += move
            if move.length > slide: slide = move.length; where['slide'] = (s, start + i + 1)
            if add.length > drift: drift = add.length; where['drift'] = (s, start + i + 1)
        lands = down[s] if marked else [h < .01 * leg for h in heights[s][:-1]]
        for i in range(n):
            if lands[i] and not lands[i - 1]:      # a landing: the step before and the step after, over the ground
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
    stepped = any(m_.type == 'STEPPED' for c in motion.of(rig) for m_ in c.modifiers)
    if slide > SLIDE * leg or drift > DRIFT * leg:
        k = 'slide' if slide > SLIDE * leg else 'drift'; w, f = at(k)
        if stepped: said.append(note(f'held on twos, a standing foot moves against the ground by up to {cm(slide)} in one frame: the cost of stepping', 'Keep the clip on ones where the feet are seen close, or step the ground\'s travel with it'))
        else: said.append(should(f'the standing {w} foot moves against the ground: {cm(slide)} in one frame, {cm(drift)} in one contact (frame {f})', 'Move the figure, or the ground, at the clip\'s own speed (gait(...)["speed"]); a standing foot is solved for that speed and no other'))
    if snap > SNAP and stepped: said.append(note(f'held on twos, the ankle\'s speed changes by {snap:.0%} across a landing', 'Judge the landing on the clip before it is stepped'))
    elif snap > SNAP and not marked: said.append(note(f'the ankle\'s speed changes by {snap:.0%} of the speed of travel across a landing; on a clip that does not say when its feet land this is not judged', 'Look at the landing'))
    elif snap > SNAP and n < FEW: said.append(note(f'{n} frames a cycle are too few to tell a snap from a quick landing (the ankle\'s speed changes by {snap:.0%} across one)', 'Check the same gait at a higher frame rate'))
    elif snap > SNAP:
        w, f = at('snap'); own = act.get('maker') == 'paces'
        said.append(should(f'the {w} foot snaps as it lands at frame {f}: its speed over the ground changes by {snap:.0%} of the speed of travel in one frame', 'Take a slower speed, or animate at more frames a second' if own else 'Let the swing end with the speed of the ground: motion.gait does this; a clip keyed by hand needs an ease into the contact'))
    if sink > SINK * leg: w, f = at('sink'); said.append(should(f'the {w} sole is {cm(sink)} under the floor at frame {f}', 'Lift the ankle, or lower the floor to where the feet stand'))
    if hover > HOVER * leg: w, f = at('hover'); said.append((note if stepped else should)(f'the {w} sole hovers {cm(hover)} over the floor at frame {f}, where the foot should stand', 'Lower the hips or the ankle until the sole touches'))
    for x in motion.loop_notes(rig, n, start, posed=True) if ground or abs(gone) <= .1 * leg else []:      # the join of a marked clip is a landing, where speeds change: the snap above judges that
        said.append(note(f'{x.seen}; the join is the left foot\'s landing', x.fix) if marked and 'changes speed at the join' in x.seen else x)
    out = {'slide': slide * real, 'drift': drift * real, 'snap': snap, 'sink': sink * real, 'hover': hover * real, 'speed': speed * real, 'stance': {s: sum(d) / n for s, d in down.items()}}
    out['notes'] = finding.done(said, rig.name, 'motion.gait_notes', quiet, f'{rig.name}: the standing feet keep the ground\'s speed, land without a snap and stay on the floor')
    return out
