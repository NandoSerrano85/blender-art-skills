"""A walk and a jump as a person does them, keyed from measured tables onto any person's rig, and the checks that say whether a clip moves so.

    import gait
    gait.walk(rig)                                          # a clip 'walk' of one cycle on the spot, for an engine that moves the character; travel=True walks off
    gait.jump(rig, height=.3)                               # dip, push, flight, soft landing, and up again; the time in the air is what gravity gives that height
    notes = gait.walk_notes(rig)                            # share of stance, two bends of the knee, the rise and fall of the hips, feet that slide, arms against legs
    notes = gait.jump_notes(rig)                            # time in the air against height, whether the legs take up the landing

Every joint is keyed on every frame, without IK, so the clip exports as it stands. Lengths follow the figure's own legs, and times its size: a
small one steps faster, as a short pendulum swings faster. Where the numbers come from is in references/joints.md.
"""
import json, math, zlib
import contextlib, io, sys
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'gait.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Quaternion
import finding, joints, motion, rig_check
from finding import note, should

LEG = .87                                                   # hip joint to ground of the adult of 1.7 m that the lengths below were measured on, in metres
# One cycle of one leg, as shares of it: the heel lands at 0, the other foot leaves at 0.10 and lands at 0.50, this one leaves at 0.60.
KNEE = ((0, 6.5), (.10, 18), (.16, 22), (.30, 14.5), (.42, 9), (.50, 14), (.60, 37), (.73, 64.5), (.80, 57), (.90, 25), (.96, 8), (1, 6.5))      # degrees of bend
OFF, FLAT, RISE, HELD = .60, .12, .32, .35                  # toe-off; the foot is flat, just after the other one has left; the heel begins to rise; until here the whole standing leg sets the height of the hips
ANKLE, SQUAT, TIP = 9, 24, 35      # degrees the ankle folds up at most in a walk (measured: a median of 9.5, half of the people within 6), and in the dip of a jump (house); from so much heel on the tips of the toes carry (house)
STRIDE, CYCLE, BASE, TOE = 1.45, 120 / 117, .076, 6.5       # metres a cycle, seconds a cycle, metres between the feet, degrees the toes point out
PELVIS = {'turn': 5.1, 'drop': 3.25, 'sway': .03}           # each way: degrees, degrees, metres
TRUNK, LEAN, ARMS, ELBOW = 7.8, 3.2, 15.5, (12, 42)         # degrees the rib cage turns against the pelvis each way; it leans ahead; an arm swings each way; an elbow bends back and forth
HANG = 5                                                    # degrees the middle of the arm's swing lies behind hanging, since the bent elbow reaches ahead. House
HIGH, DIP, UNLOAD, PUSH, KNEE_LAND, SOFT = .35, .342, .57, .57, 15, 55      # a jump in metres and how far the body sinks before it, both measured on men of 1.81 m and given here for 1.7; how fast it is let fall, as a share of gravity; mean speed of the push as a share of the speed at take-off; knee at touch-down, and how much further it bends
PEAK, TOES = 35, 20                                         # degrees the heels are up as the feet leave the ground, and at least so much as the toes come back to it. House
G = 9.81

def _at(table, x):
    """A smooth curve through the points of a table that repeats after 1."""
    import numpy as np
    X = [a for a, _ in table]; Y = [b for _, b in table]; n = len(X) - 1; x %= 1; i = min(max(int(np.searchsorted(X, x, 'right')) - 1, 0), n - 1)
    def slope(k): k %= n; a, b = (X[k] - X[k - 1]) if k else X[n] - X[n - 1], X[k + 1] - X[k]; u, v = (Y[k] - Y[k - 1] if k else Y[n] - Y[n - 1]) / a, (Y[k + 1] - Y[k]) / b; return 0.0 if u * v <= 0 else 2 * u * v / (u + v)      # flat at every peak, so nothing overshoots
    h = X[i + 1] - X[i]; t = (x - X[i]) / h; return _cubic(t, Y[i], Y[i + 1], slope(i) * h, slope(i + 1) * h)


def _cubic(t, a, b, u, v): return a * (1 + 2 * t) * (1 - t) ** 2 + b * t * t * (3 - 2 * t) + u * t * (1 - t) ** 2 - v * t * t * (1 - t)


def _ease(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)


class _Figure:
    """A person's skeleton with what walk and jump both need: feet that turn about heel or ball, arms that hang clear of the hips, and the keys."""
    ASK = 'gait'                                            # the module that a message tells the caller to call again
    def __init__(self, rig, names, what):
        self.rig = rig; self.what = what; self.p = p = joints._need(rig, names, 'hips', 'spine', 'chest', 'foot.L', 'foot.R', 'arm.L', 'arm.R', 'low.L', 'low.R'); self.b = b = joints.Body(p); self.g = p.bone
        motion._posed(rig); lost = [j for j, s in (('hip', '.L'), ('hip', '.R'), ('trunk', ''), ('ankle', '.L'), ('ankle', '.R')) if p.path(j, s) is None and p.bone['spine'] != p.bone['hips']]
        if lost: raise ValueError(f'{what}: the skeleton of {rig.name} does not hang together as a person\'s: no chain of bones for {", ".join(dict.fromkeys(lost))}. Name the bones: names={{"hips": "...", "chest": "..."}}')
        joints.ready(rig, [n for part, n in p.bone.items() if part[:4] != 'hand'], f'{what}: ')
        self.k = b.tall / LEG; self.real = rig.matrix_world.median_scale * (bpy.context.scene.unit_settings.scale_length or 1)      # k: this figure against the measured adult, in its own units; real: metres in one of them
        self.fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base; self.yaw, self.ball, self.heel = {}, {}, {}
        for s in ('.L', '.R'):
            t = b.head[self.g['toe' + s]] if 'toe' + s in self.g else b.tail[self.g['foot' + s]]; d = t - b.ankle[s]; self.ball[s] = t
            self.yaw[s] = math.degrees(math.atan2(d.dot(p.left), d.dot(p.ahead))); H = [q for _, q in b.sole[s]]; h = min(H, key=lambda q: q.dot(p.ahead)); self.heel[s] = Vector((*(b.ankle[s].xy + p.ahead.xy * (h - b.ankle[s]).dot(p.ahead) * .7), b.floor))
        import numpy as np
        self.under = {s: (np.array([tuple(q) for _, q in b.sole[s]]).reshape(-1, 3), np.array(b.share[s]).reshape(-1, 1)) for s in b.sole}; self.rolls = {s: self._rolls(s) for s in b.sole}; X = [q.dot(p.left) for _, q in b.sole['.L']]; self.wide = max(X) - min(X) if X else 0.0; self.clear = max(.55 * self.wide, self._inner() + .02 * b.tall); self.hang = {s: joints.hanging(p, b, s) for s in ('.L', '.R')}

    def _inner(self):
        """How far foot and lower shin reach from the ankle towards the other leg."""
        p, b, far = self.p, self.b, 0.0
        for o in rig_check.skins(self.rig):
            M = p.room().inverted() @ o.matrix_world
            for s in ('.L', '.R'):
                own = {g.index for g in o.vertex_groups if g.name in (self.g.get('shin' + s), self.g['foot' + s], self.g.get('toe' + s))}; top = (b.head[self.g['shin' + s]].z + b.ankle[s].z) / 2; at = b.ankle[s].dot(p.left) * (1 if s == '.L' else -1)
                far = max([far] + [at - q.dot(p.left) * (1 if s == '.L' else -1) for v in o.data.vertices if sum(g.weight for g in v.groups if g.group in own) > .6 for q in (M @ v.co,) if q.z < top])
        return far

    def tipped(self, s, e): return max(0.0, e - TIP) if 'toe' + s in self.g else 0.0      # with the heel so high the toes stand up on their tips too

    def sole(self, s, q, ankle, toes):
        """Where the points of this sole are with the foot turned by q and the toes so turned, each as its shares of foot and toes carry it: an array."""
        import numpy as np
        P, k = self.under[s]; a, c = np.array(self.b.ankle[s]), np.array(self.ball[s]); R, T = (np.array(x.to_matrix()) for x in (q, toes)); foot = (P - a) @ R.T; return np.array(ankle) + foot * (1 - k) + ((c - a) @ R.T + (P - c) @ T.T) * k

    def stood(self, s, pitch, yaw):
        """(the turn of the foot, where the ankle is against that of the flat foot, the turn of the toes) with the toes up about the heel, or, under 0, the heel up about the ball and then over the tip of the toes, on the ground."""
        p, b = self.p, self.b; q = yaw @ Quaternion(p.left, math.radians(-pitch)); pin = self.heel[s] if pitch > 0 else self.ball[s]; over = self.tipped(s, -pitch); at = yaw @ (pin - b.ankle[s]) + q @ (b.ankle[s] - pin); toes = q if pitch > 0 else yaw @ Quaternion(p.left, math.radians(over))
        if over: tip = b.tail[self.g['toe' + s]]; v = self.ball[s] - tip; at += toes @ v - yaw @ v
        if len(self.under[s][0]): at.z += b.floor - float(self.sole(s, q, b.ankle[s] + at, toes)[:, 2].min())      # round heels and toes roll: they stay on the ground
        return q, at, toes

    def _rolls(self, s):
        """[(pitch, how far the foot goes meanwhile)]: what touches the ground changes as a foot rolls, and this keeps whatever touches it from sliding."""
        import numpy as np
        out = {0: np.zeros(3)}; look = lambda a: (lambda q, at, toes: self.sole(s, q, self.b.ankle[s] + at, toes))(*self.stood(s, a, Quaternion()))
        for way in (3, -3) if len(self.under[s][0]) else ():
            A = look(0); sum_ = np.zeros(3)
            for a in range(way, (48 if way > 0 else -93), way): B = look(a); low = np.argsort(A[:, 2] + B[:, 2])[:max(3, len(A) // 50)]; sum_ = sum_ - (B[low] - A[low]).mean(0) * (1, 1, 0); out[a] = sum_; A = B
        return sorted(out.items())

    def foot(self, s, flat, pitch, out):
        """(how the foot stands, where its ankle is): on the ground where the ankle of the flat foot would be at `flat`, rolled so far over heel or toes."""
        import numpy as np
        yaw = Quaternion(self.p.up, math.radians((1 if s == '.L' else -1) * out - self.yaw[s])); q, at, _ = self.stood(s, pitch, yaw); T = self.rolls[s]; X = [x for x, _ in T]
        return q, flat + at + yaw @ Vector([float(np.interp(pitch, X, [v[i] for _, v in T])) for i in range(3)])

    def arms(self, turns, chest, swing, bend):
        """Hang the arms from a chest that stands so: swing {side: degrees ahead}, bend {side: degrees of the elbow}."""
        p, g = self.p, self.g
        for s in ('.L', '.R'):
            lift = Quaternion(p.ahead, math.radians((1 if s == '.L' else -1) * joints.collarbone(max(0, swing[s])))) if 'clavicle' + s in g else Quaternion()
            axis, has = joints._hinge(p, 'elbow', s); turns[g['arm' + s]] = (chest @ lift).inverted() @ Quaternion(p.left, math.radians(-swing[s])) @ self.hang[s]; turns[g['low' + s]] = Quaternion(axis, math.radians(bend[s] - has))
            if 'clavicle' + s in g: turns[g['clavicle' + s]] = lift
        return turns

    def begin(self, name):
        """The clip to key into: new, or one of this name that was keyed here before. A clip of that name that someone made by hand is not written over."""
        act = next((a for a in motion._clips(self.rig) if a.name == name), None)
        mine = 'paces' if self.ASK == 'motion' else 'gait'
        if act and 'gait' in act and act.get('maker', 'gait') != mine: raise ValueError(f'{self.what}: the clip {name} of {self.rig.name} was made by {"motion.gait" if mine == "gait" else "the gait module"}, which works another way. Give this one its own name: {self.ASK}.{self.what}({self.rig.name}, name="..."), or remove the other first: bpy.data.actions.remove(bpy.data.actions["{act.name}"])')
        if act and 'gait' not in act and any(c.data_path.startswith('pose.bones') for layer in act.layers for strip in layer.strips for bag in strip.channelbags for c in bag.fcurves): raise ValueError(f'{self.what}: {self.rig.name} already has a clip called {name} that was not made here, and its keys would be mixed up with these. Give this one a name: {self.ASK}.{self.what}({self.rig.name}, name="...")')
        if act and act.get('keyed') and self.print(act) != act['keyed']: raise ValueError(f'{self.what}: the clip {name} of {self.rig.name} was changed by hand after it was made here, and making it again would write over that. Nothing was keyed. Give the new one a name: {self.ASK}.{self.what}({self.rig.name}, name="..."), or remove the old one first: bpy.data.actions.remove(bpy.data.actions["{act.name}"])')
        if not joints._clip(self.rig): joints.sound(self.p, self.what)      # with a clip before this one, the rig goes back to rest between the two
        with contextlib.redirect_stdout(io.StringIO() if act and 'gait' in act else sys.stdout):      # its own clip made again: the old keys are cleared (key), so nothing is to be said
            return motion.clip(self.rig, name)

    def print(self, act):
        """A number for the keys of the bones this skill keys in a clip, to see whether anyone changed them since."""
        top = self.rig.data.bones[self.g['hips']].parent; own = tuple(f'pose.bones["{n}"]' for n in [*self.g.values(), *([top.name] if top else [])])
        return zlib.crc32(json.dumps(sorted((c.data_path, c.array_index, [round(float(y), 3) for x in c.keyframe_points for y in x.co]) for layer in act.layers for strip in layer.strips for bag in strip.channelbags for c in bag.fcurves if c.data_path.startswith(own))).encode()) & 0x7fffffff

    def key(self, rows, travel=None):
        """Write {frame: (turns, move of the hips)}; travel {frame: move} goes on the bone above the hips, where an engine looks for it."""
        g = self.g; top = self.rig.data.bones[g['hips']].parent; act = joints._clip(self.rig); bones = next(iter(rows.values()))[0]; own = tuple(f'pose.bones["{n}"]' for n in bones)
        if 'gait' in act:                                   # a clip of this name that was keyed here before: what it had beyond these frames, and its way through the room, would stay in it
            for c in list(motion.of(self.rig)):
                old = [x for x in c.keyframe_points if round(x.co[0] * 2) / 2 not in rows] if c.data_path.startswith(own) else []
                for x in reversed(old): c.keyframe_points.remove(x, fast=True)
                if old: c.update()
                if c.data_path.startswith(own):
                    for m_ in [m_ for m_ in c.modifiers if m_.type == 'STEPPED']: c.modifiers.remove(m_)      # made again, it is on ones again
            if top and act.get('travel'):
                for bag in [bag for layer in act.layers for strip in layer.strips for bag in strip.channelbags if bag.slot == self.rig.animation_data.action_slot]:
                    for c in [c for c in bag.fcurves if c.data_path == f'pose.bones["{top.name}"].location']: bag.fcurves.remove(c)
                self.rig.pose.bones[top.name].location = (0, 0, 0)
        act['travel'] = bool(travel)
        for n in bones: joints._key(self.rig, n, {f: r[0][n] for f, r in rows.items()}, {f: tuple(r[1] + (travel[f] if travel and not top else Vector())) for f, r in rows.items()} if n == g['hips'] else None, self.p)
        if 'meant' in act: del act['meant']                 # these poses are not meant but worked out: joints.check goes on asking about them
        if travel and top: back = self.p.frame.transposed(); motion.pose(self.rig, top.name, move={f: tuple(back @ v) for f, v in travel.items()}, meant=None)
        for c in motion.of(self.rig):
            for x in c.keyframe_points: x.interpolation = 'LINEAR'      # every frame has its key: nothing is left to guess between two
        motion._settle(self.rig)
        act['keyed'] = self.print(act)


class _Walk:
    """One cycle of a walk, worked out joint by joint. Times are shares of the cycle of the leg in question: its heel lands at 0 and its toes leave at OFF."""
    def __init__(self, F, length, frames):
        p, b, k = F.p, F.b, F.k; self.F, self.p, self.b, self.g, self.length, self.frames = F, p, b, F.g, length, frames; self.small = small = length / (STRIDE * k); self.sides = ('.L', '.R')
        half = max(BASE * k / 2, .55 * abs(b.ankle['.L'].dot(p.left)), F.clear); self.lat = {'.L': half, '.R': -half}      # thick legs and broad feet pass each other without touching
        self.lead = .21 * length                            # how far ahead of the hips the foot lands
        self.mid = (b.hip['.L'] + b.hip['.R']) / 2; self.line = Vector((self.mid.x, self.mid.y, 0)); self.free = b.head[self.g['hips']]; self.soft = .35 + .65 * min(small, 1.3); self.lift = 0.0
        self.off = {s: (round(OFF * frames - h - .25) + h) / frames for s, h in (('.L', 0), ('.R', frames % 2 / 2))}      # the toes leave on a whole frame
        self.land = self._landing(); self.height = self._heights(); self.last = {s: self._last(s) for s in self.sides}

    # the measured part: knee, pelvis, feet on the ground
    def knee(self, f): return KNEE[0][1] + (_at(KNEE, f) - KNEE[0][1]) * self.soft      # short steps bend less

    def flat(self, s, f):
        """Where the ankle is while the foot is flat on the ground, which runs away under the figure."""
        return self.line + self.p.left * self.lat[s] + self.p.ahead * (self.lead - self.length * f) + self.p.up * self.b.ankle[s].z

    def own(self, s, f): return f if s == '.L' else f - .5      # the pelvis keeps the time of the left leg

    def pelvis(self, f):
        """Its left side ahead as the left foot lands, and high over the left leg."""
        turn = -PELVIS['turn'] * self.small * math.cos(2 * math.pi * f); drop = PELVIS['drop'] * self.small * math.cos(2 * math.pi * (f - .16)); return Quaternion(self.p.up, math.radians(turn)) @ Quaternion(self.p.ahead, math.radians(drop))

    def sway(self, f): return self.p.left * PELVIS['sway'] * self.F.k * self.small * math.cos(2 * math.pi * (f - .30))

    def hip(self, s, f, z):
        """Where the joint of this leg is when the middle of the hips is z above the ground."""
        t = self.own(s, f); return self.line + self.pelvis(t) @ (self.b.hip[s] - self.mid) + self.sway(t) + self.p.up * z

    def roll(self, f): return self.land * max(0.0, 1 - f / FLAT)      # the heel lands first and the foot comes down

    # what follows from it
    def span(self, s, bend):
        """From hip to ankle with the knee so bent."""
        b = self.b; knee = b.head[self.g['shin' + s]]; t, u = (knee - b.hip[s]).length, (b.ankle[s] - knee).length; return math.sqrt(t * t + u * u + 2 * t * u * math.cos(math.radians(bend)))

    def over(self, s, at, hip, bend): return math.sqrt(max(self.span(s, bend) ** 2 - (hip - at).xy.length ** 2, 1e-9))      # how far above the ankle the hip stands, with the knee so bent

    def solve(self, s, f, z, at, foot=Quaternion()):
        """The turns of this leg that put its ankle there: what Body.leg gives, and which way thigh and shin then lean (degrees ahead)."""
        t = self.own(s, f); hips = self.pelvis(t); o = self.b.head[self.g['hips']]; d = self.b.leg(s, hips, self.hip(s, f, z) - o - hips @ (self.b.hip[s] - o), at, foot)[0]
        lean = lambda v: math.degrees(math.atan2(v.dot(self.p.ahead), -v.z)); thigh = hips @ d[self.g['leg' + s]]; return d, lean(thigh @ self.p.rest('leg' + s)), lean(thigh @ d[self.g['shin' + s]] @ self.p.rest('shin' + s))

    def _landing(self):
        """Degrees the toes point up as the heel lands: the foot stands at a right angle to the shin."""
        land = 18.0
        for _ in range(6):
            at = self.F.foot('.L', self.flat('.L', 0), land, TOE)[1]; h = self.hip('.L', 0, 0); z = at.z + self.over('.L', at, h, self.knee(0)) - h.z; land = max(5.0, self.solve('.L', 0, z, at)[2])
        return land

    def _heights(self):
        """The height of the hips: as high as the standing leg with its measured knee holds them, on the average of the two sides, smoothed to a wave that is the same
        for both steps and lowest as the weight passes from one foot to the other."""
        import numpy as np
        def late(s, f):                                     # the heel is up: as far as leaves the ankle where it is in a walk
            h = self.hip(s, f, 0); at = lambda e: self.F.foot(s, self.flat(s, f), -e, TOE)[1]; z = lambda e: at(e).z + self.over(s, at(e), h, self.knee(f)) - h.z
            return z(self.least(lambda e: -self.solve(s, f, z(e), at(e))[2] - e > ANKLE * min(1, self.small ** .5)))
        def held(s, f): at = self.F.foot(s, self.flat(s, f), self.roll(f), TOE)[1]; h = self.hip(s, f, 0); return at.z + self.over(s, at, h, self.knee(f)) - h.z
        big = min(1.0, .16 * self.b.tall / (self.F.ball['.L'] - self.b.ankle['.L']).xy.length) ** 2      # on large feet and short legs the heel lifts the whole figure too much
        X = [*np.linspace(0, HELD, 15), .38, .41, .44]; Z = [(held('.L', f) + held('.R', f)) / 2 for f in X[:15]] + [(late('.L', f) + late('.R', f)) / 2 for f in X[15:]]; wave = lambda f: [1, *(w(4 * math.pi * m * f) for m in (1, 2) for w in (math.cos, math.sin))]
        calm = [[0] * j + [1] + [0] * (4 - j) for j in (3, 4)]; even = [[x - y for x, y in zip(wave(.46), wave(.02))]]; weight = np.array([20 if f < .01 else 1 if f <= HELD else big for f in X] + [3, 3, 2])
        fit = np.linalg.lstsq(np.array([wave(f) for f in X] + calm + even) * weight[:, None], np.array([*Z, 0, 0, 0]) * weight, rcond=None)[0]; fit[0] -= max(0, fit[1] + .007 * self.b.tall); fit[1] = min(fit[1], -.007 * self.b.tall); fit[2] = max(fit[1], min(-fit[1], fit[2]))      # short legs under a foot that is only bones: the hips still rise over the standing leg
        return lambda f: float(np.dot(wave(f), fit))

    def heel(self, s, f):
        """Degrees the heel is up from its rise to toe-off: as many as give the knee its bend."""
        if f < RISE: return 0.0
        h = self.hip(s, f, self.height(f)); need = self.span(s, self.knee(f)); return self.least(lambda e: (h - self.F.foot(s, self.flat(s, f), -e, TOE)[1]).length > need)

    @staticmethod
    def least(bad):
        """The smallest lift of the heel, in degrees, that is not bad."""
        lo, hi = 0.0, 90.0
        if not bad(0): return 0.0
        for _ in range(26): m = (lo + hi) / 2; lo, hi = (m, hi) if bad(m) else (lo, m)
        return hi

    def _last(self, s):
        """The leg at toe-off: how far the heel is up, where the thigh leans, and the angle of the ankle."""
        off = self.off[s]; e = self.heel(s, off); _, thigh, shin = self.solve(s, off, self.height(off), self.F.foot(s, self.flat(s, off), -e, TOE)[1]); return {'heel': e, 'toes': e - self.F.tipped(s, e), 'thigh': thigh, 'ankle': -e - shin}

    def leg(self, s, f):
        """(how the foot stands, its ankle, degrees the toes are bent up) at this share of its cycle."""
        f %= 1
        if f <= self.off[s] + 1e-9: e = self.heel(s, f); return *self.F.foot(s, self.flat(s, f), -e if f > FLAT else self.roll(f), TOE), e - self.F.tipped(s, e)
        return self.swing(s, f)

    def swing(self, s, f):
        """Through the air: the knee bends as measured, the thigh comes forward in one sweep, the foot comes level early; where it would still touch the ground the ankle lifts it, and then the knee."""
        F, p, b, last = self.F, self.p, self.b, self.last[s]; t = (f - self.off[s]) / (1 - self.off[s]); z = self.height(f); h = self.hip(s, f, z); bend = self.knee(f); w = 1 if s == '.L' else -1
        end = self.F.foot(s, self.flat(s, 1) + p.ahead * self.length, self.land, TOE)[1]; aim = self.solve(s, 1, self.height(1), end)[1]; top = .72; peak = aim + 5 * self.small
        thigh = _cubic(t / top, last['thigh'], peak, 1.2 * (peak - last['thigh']), 0) if t < top else peak + (aim - peak) * joints._soft(t, top, 1)
        knee = b.head[self.g['shin' + s]]; l1, l2 = (knee - b.hip[s]).length, (b.ankle[s] - knee).length; x = l1 * math.sin(math.radians(thigh)) + l2 * math.sin(math.radians(thigh - bend)); side = self.lat[s] + self.line.dot(p.left)
        at = p.ahead * (h.dot(p.ahead) + x) + p.left * side; at.z = h.z - self.over(s, at, h, bend)
        turn = lambda a: Quaternion(p.up, math.radians(w * TOE - F.yaw[s])) @ Quaternion(p.left, math.radians(-a)); clear = (.014 * F.k * max(1, 24 / self.frames) ** 2 + self.lift) * joints._soft(t, 0, .03) * max(joints._soft(1 - t, 0, .3), .5 * joints._soft(1 - t, 0, .07)); toes = last['toes'] * max(0, 1 - t / .3)
        def low(a, z):                                      # the lowest place of the sole over the height it should clear
            q = turn(a); return float(F.sole(s, q, (0, 0, z), q @ Quaternion(p.left, math.radians(-toes)))[:, 2].min()) - b.floor - clear
        ankle = last['ankle'] * (1 - joints._soft(t, 0, .36))
        for _ in range(5):
            lean = self.solve(s, f, z, at)[2]; pitch = lean + ankle
            if low(pitch, at.z) < 0: more = next((a for a in range(2, 13, 2) if low(pitch + a, at.z) >= 0), 12) * math.sin(math.pi * min(1, t / .5) / 2) * joints._soft(1 - t, 0, .15); pitch += more
            short = low(pitch, at.z)
            if short < 0: at.z -= short
        return turn(pitch), at, toes

    def cycle(self):
        """The poses of all frames. On short legs and few frames a foot can clear the ground on every frame and brush it between two of them, since the joints turn and the foot goes in an arc: then it is lifted by as much."""
        b = self.b; n = self.frames
        for _ in range(4):
            R = [self.pose(i / n) for i in range(n)]; short = 0.0
            for i in range(n):
                air = [s for s in self.sides if all(self.off[s] < (t + (s == '.R') / 2) % 1 and .06 < 1 - (t + (s == '.R') / 2) % 1 for t in (i / n, (i + 1) / n))]
                if air: (A, u), (B, v) = R[i], R[(i + 1) % n]; P = b.place({k: q.slerp(B[k], .5) for k, q in A.items()}, (u + v) / 2); short = max([short] + [b.floor + .005 * b.tall - min(q.z for q in b.under(P, s)) for s in air])
            if short < .001 * b.tall: break
            self.lift += short
        return R

    def pose(self, f):
        """(turns of the bones, move of the hips) with the left leg at this share of its cycle."""
        F, p, b, g, small = self.F, self.p, self.b, self.g, self.small; hips = self.pelvis(f); move = self.line + self.sway(f) + p.up * self.height(f) - self.free - hips @ (self.mid - self.free); T = {g['hips']: hips}
        for s in self.sides:
            q, at, toes = self.leg(s, f if s == '.L' else f + .5); T.update(b.leg(s, hips, move, at, q)[0])
            if 'toe' + s in g: T[g['toe' + s]] = Quaternion(p.left, math.radians(-toes))
        beat = math.cos(2 * math.pi * f); chest = Quaternion(p.up, math.radians((TRUNK - PELVIS['turn']) * small * beat)) @ Quaternion(p.left, math.radians(LEAN)); two = g['spine'] != g['chest']      # against the pelvis, upright, leaning a little
        part = hips.slerp(chest, .5) if two else chest; T[g['spine']] = hips.inverted() @ part
        if two: T[g['chest']] = part.inverted() @ chest
        F.arms(T, chest, {s: w * ARMS * small * beat - HANG * small for s, w in (('.L', -1), ('.R', 1))}, {s: sum(ELBOW) / 2 + w * small * beat * (ELBOW[1] - ELBOW[0]) / 2 for s, w in (('.L', -1), ('.R', 1))})
        if 'head' in g:                                     # the head looks where the walk goes
            if 'neck' in g and g['neck'] != g['head']: T[g['neck']] = Quaternion().slerp(chest.inverted(), .5); T[g['head']] = T[g['neck']].inverted() @ chest.inverted()
            else: T[g['head']] = chest.inverted()
        return T, move


def walk(rig, name='walk', start=1, frames=None, stride=None, travel=False, names=None):
    """One cycle, two steps, of an ordinary walk, keyed as the clip `name` from `start`, with the first pose again as the last key. frames: its length (left out: a
    step as fast as a figure of this size takes it with this stride, at the scene's frame rate); stride: how far a cycle goes, in the rig's units: a longer one is also a
    faster one. On the spot the ground runs away under the figure at the speed that is returned; travel=True moves it, on the bone above the hips. Returns
    {'action', 'start', 'end', 'stride', 'speed' (rig units a second), 'frames', 'froude' (speed² / (g leg): people run from about 0.5, and over 1 nobody can walk)}.
    What is measured: the bend of the knee, the times of the feet, the turn, drop and sway of the pelvis, trunk, arms. What follows from it: the height
    of the hips, which is as high as the standing leg with that knee holds them, and the swing of the thigh."""
    F = _Figure(rig, names, 'walk'); k = F.k; length = stride or STRIDE * k
    if not .3 * k <= length <= 2 * k: raise ValueError(f'walk: a stride of {length:g} for legs of {F.b.tall:.3g}. This walk is made for {.3 * k:.2g} to {2 * k:.2g}; the usual one is {STRIDE * k:.2g}')
    n = frames or max(8, 2 * round(CYCLE / max(.5, length / (STRIDE * k)) * math.sqrt(k * F.real) * F.fps / 2))      # step rate and step length grow together
    if n < 8: raise ValueError(f'walk: {n} frames for two steps show no foot roll. Give it 8 or more')
    speed = length * F.fps / n; froude = (speed * F.real) ** 2 / (G * F.b.tall * F.real)
    if froude > 1: raise ValueError(f'walk: {speed:.2f} a second on legs of {F.b.tall:.2f} is faster than anyone can walk: the body would leave the ground (Froude number {froude:.1f}, the limit is 1). Give it {math.ceil(length * F.fps / math.sqrt(.5 * G * F.b.tall / F.real))} frames or more, or a shorter stride. Nothing was keyed')
    act = F.begin(name); R = _Walk(F, length, n).cycle(); rows = {start + i: R[i % n] for i in range(n + 1)}; F.key(rows, {start + i: F.p.ahead * length * i / n for i in range(n + 1)} if travel else None)
    act['gait'] = 'walk'; act['ground'] = 0.0 if travel else speed; act['from'], act['to'] = start, start + n
    if n < 12: finding.show(finding.about([note(f'{n} frames for the two steps of this walk are too few to show a foot roll: it lands flat and stands a little longer than a foot does', f'Animate it at a higher frame rate than {F.fps:g}, or give it 12 frames or more')], rig.name, 'gait.walk'), '  ')
    if froude > .5: finding.show(finding.about([note(f'this walk goes {speed:.2f} a second, where people break into a run (Froude number {froude:.2f}; they change at about 0.5)', 'Give it more frames or a shorter stride')], rig.name, 'gait.walk'), '  ')
    return {'action': act, 'start': start, 'end': start + n, 'stride': length, 'speed': speed, 'frames': n, 'froude': froude}


class _Jump:
    """A standing jump: where the centre of mass is at each moment, and a body that puts it there with its feet on the ground or hanging from the hips."""
    READY, BACK, TOP, DOWN = (0, 0, ELBOW[0]), (45, -50, 20), (4, 150, 15), (40, 60, 35)      # (lean of the trunk, arms ahead, elbows) standing, at the bottom of the dip, leaving the ground, at the bottom of the landing. House

    def __init__(self, F, h):
        p, b, k = F.p, F.b, F.k; self.F, self.p, self.b, self.g, self.k = F, p, b, F.g, k; self.home = {s: b.ankle[s] for s in ('.L', '.R')}; self.out = {s: abs(F.yaw[s]) for s in self.home}; self.seat = Vector()
        T, hips = self.posture(*self.READY); d, self.rest, _ = b.leg('.L', hips, Vector(), self.home['.L'], Quaternion()); c = b.weight(b.place({**T, **d}, Vector())); self.ahead, self.base = c.dot(p.ahead), c.z
        self.g_ = grav = G / F.real; self.LAND = self.mix(self.TOP, self.DOWN, .35); self.up = self.tall(12, PEAK, *self.TOP); fps = F.fps
        self.deep = self.base - DIP * k * min(1, math.sqrt(h / (HIGH * k)))      # a small jump needs a small dip
        # both feet leave and land on whole frames: the landing is taken a little lower, and the rest comes off the height
        low = self.tall(KNEE_LAND, PEAK, *self.LAND); fly = lambda v, low: (v + math.sqrt(v * v + 2 * grav * (self.up - low))) / grav; v = math.sqrt(2 * grav * h); air = max(2, math.floor(fly(v, low) * fps + .73)) / fps
        want = self.up + v * air - grav * air * air / 2; self.low = low + max(-.025 * k, min(0, want - low)); self.v = v = (grav * air * air / 2 - (self.up - self.low)) / air; self.high = v * v / 2 / grav; self.air = air
        # the dip: let go, never faster than people do, then brake into the push, whose start is as strong as the end of the braking
        self.t_push = (self.up - self.deep) / (PUSH * v); brake = (6 * (self.up - self.deep) / self.t_push - 2 * v) / self.t_push; self.fall = UNLOAD * grav
        self.t_go = math.sqrt((self.base - self.deep) / (self.fall * (1 / math.pi + 4 / math.pi ** 2 * self.fall / brake))); self.t_stop = self.fall * self.t_go / brake; self.brake = brake
        slow = math.sqrt(k * F.real); self.soft = self.deepest(); hit = grav * air - v; take = 1.8 * (self.low - self.soft) / hit; rise = max(.62 * slow, math.sqrt(6 * (self.base - self.soft) / (.5 * grav)))
        self.B = math.ceil((self.t_go + self.t_stop + self.t_push) * fps - 1e-6) / fps; self.start = self.B - self.t_push - self.t_stop - self.t_go; self.C = self.B + air; self.D = self.C + max(take, 1 / fps); self.E = math.ceil((self.D + rise) * fps - 1e-6) / fps; self.hit = hit
        self.seat = Vector(); self.take = self.ground(self.TOP, self.up, 12); self.seat = Vector(); self.touch = self.ground(self.LAND, self.low, KNEE_LAND, TOES); self.seat = Vector()

    @staticmethod
    def mix(a, b, t): return tuple(x + (y - x) * t for x, y in zip(a, b))

    def posture(self, lean, arms, elbow):
        p, g = self.p, self.g; hips = Quaternion(p.left, math.radians(lean * .5)); chest = Quaternion(p.left, math.radians(lean)); two = g['spine'] != g['chest']; part = hips.slerp(chest, .5) if two else chest; T = {g['hips']: hips, g['spine']: hips.inverted() @ part}
        if two: T[g['chest']] = part.inverted() @ chest
        self.F.arms(T, chest, {s: arms for s in self.home}, {s: elbow for s in self.home})
        if 'head' in g: T[g['head']] = Quaternion(p.left, math.radians(-.8 * lean))
        return T, hips

    def toes(self, T, e):
        for s in self.home:
            if 'toe' + s in self.g: T[self.g['toe' + s]] = Quaternion(self.p.left, math.radians(-max(0, e - self.F.tipped(s, e))))

    def put(self, T, hips, z, e):
        """The centre of mass over the feet at this height with the heels e degrees up: (move of the hips, bend of the knee, how much the legs fall short, degrees the ankle folds up)."""
        p, b = self.p, self.b; move = self.seat.copy(); feet = {s: self.F.foot(s, self.home[s], -e, self.out[s]) for s in self.home}; self.toes(T, e)
        for _ in range(25):
            legs = [b.leg(s, hips, move, feet[s][1], feet[s][0]) for s in self.home]
            for x in legs: T.update(x[0])
            c = b.weight(b.place(T, move)); d = p.ahead * (self.ahead - c.dot(p.ahead)) + p.up * (z - c.z)
            if d.length < 1e-5 * self.k: break
            move += d * 1.15
        shin = hips @ T[self.g['leg.L']] @ T[self.g['shin.L']] @ p.rest('shin.L'); return move, min(x[1] for x in legs), max(x[2] for x in legs), math.degrees(math.atan2(-shin.dot(p.ahead), -shin.z)) - e

    def ground(self, pose, z, least, heel=0.0):
        """Feet on the ground: (turns, move, heels, knee). The heels are `heel` degrees up, or as far as it takes where a knee would be straighter than `least` or an ankle folded further than SQUAT."""
        T, hips = self.posture(*pose); bad = lambda x: x[1] < least or x[2] > 1e-4 * self.k or x[3] > SQUAT; x = self.put(T, hips, z, heel); e = heel
        if bad(x):
            lo, hi = heel, 70.0
            for _ in range(18): e = (lo + hi) / 2; lo, hi = (e, hi) if bad(self.put(T, hips, z, e)) else (lo, e)
            e = hi; x = self.put(T, hips, z, e)
        self.seat = x[0].copy(); return dict(T), x[0], e, x[1]

    def tall(self, least, e, *pose):
        """How high the centre of mass is with the knees so bent and the heels so high."""
        lo, hi = self.base - .5 * self.k, self.base + .6 * self.k; self.seat = Vector()
        for _ in range(16): m = (lo + hi) / 2; x = self.ground(pose, m, least)[2]; lo, hi = (m, hi) if x < e else (lo, m)
        return (lo + hi) / 2

    def deepest(self):
        """Where a soft landing ends: by the bend of the knees."""
        lo, hi = self.base - .6 * self.k, self.base; self.seat = Vector()
        for _ in range(14): m = (lo + hi) / 2; x = self.ground(self.DOWN, m, 0)[3]; lo, hi = (lo, m) if x < KNEE_LAND + SOFT else (m, hi)
        return min((lo + hi) / 2, self.low - .05 * self.k)

    def centre(self, t):
        """How high the centre of mass is t seconds after the clip begins."""
        t -= self.start
        if t <= 0: return self.base
        v = self.fall * self.t_go / math.pi                 # half of the speed it reaches
        if t < self.t_go: return self.base - v * (t - self.t_go / math.pi * math.sin(math.pi * t / self.t_go))
        t -= self.t_go; q = 2 * self.t_stop / math.pi
        if t < self.t_stop: return self.deep + self.brake * q * q * (1 - math.sin(t / q))
        t -= self.t_stop
        if t < self.t_push: return _cubic(t / self.t_push, self.deep, self.up, 0, self.v * self.t_push)
        t -= self.t_push
        if t < self.air: return self.up + self.v * t - self.g_ * t * t / 2
        t -= self.air; take = self.D - self.C
        return _cubic(t / take, self.low, self.soft, -self.hit * take, 0) if t < take else self.soft + (self.base - self.soft) * _ease((t - take) / (self.E - self.D))

    def arms(self, t):
        """The arms go back in the first part of the dip and are on their way up before its lowest point."""
        dip = self.t_go + self.t_stop; t = max(0, t - self.start); turn = .55 * dip; x = _ease(t / turn) if t < turn else _ease((t - turn) / (dip + self.t_push - turn)); return self.mix(self.READY if t < turn else self.BACK, self.BACK if t < turn else self.TOP, x)[1:]

    def pose(self, t):
        """(turns of the bones, move of the hips) t seconds after the clip begins."""
        z = self.centre(t); A = self.B - self.t_push; stand = min(self.rest, 4)
        if t < A: x = max(0.0, (self.base - z) / (self.base - self.deep)); return self.ground((self.mix(self.READY, self.BACK, x)[0], *self.arms(t)), z, stand)[:2]
        if t <= self.B + 1e-6: x = (t - A) / self.t_push; return self.ground((self.mix(self.BACK, self.TOP, _ease(x))[0], *self.arms(t)), z, 12, PEAK * max(0, 1 - (self.B - t) / max(3 / self.F.fps, .125)))[:2]      # the heels come up over the last three frames, the knees straighten meanwhile
        if t < self.C - 1e-6: return self.fly((t - self.B) / self.air, z)
        if t < self.D: x = (t - self.C) / (self.D - self.C); return self.ground(self.mix(self.LAND, self.DOWN, _ease(x)), z, KNEE_LAND + 5 * x, self.touch[2] * max(0, 1 - (t - self.C) / max(2 / self.F.fps, .083)))[:2]      # toes first, then the heels
        return self.ground(self.mix(self.DOWN, self.READY, _ease((t - self.D) / (self.E - self.D))), z, stand)[:2]

    def fly(self, x, z):
        """In the air the feet hang from the hips, drawn up a little in the middle."""
        b, p, g = self.b, self.p, self.g; T, hips = self.posture(*self.mix(self.TOP, self.LAND, _ease(x))); move = self.take[1].lerp(self.touch[1], x); bow = math.sin(math.pi * x); self.toes(T, (self.take[2] * (1 - x) + self.touch[2] * x) * (1 - bow * .7)); o = b.head[g['hips']]
        def hung(X): P = b.place(X[0], X[1]); return {s: (P[g['foot' + s]][1] - P[g['leg' + s]][1], P[g['foot' + s]][0]) for s in self.home}
        r0, r1 = hung(self.take), hung(self.touch)
        for _ in range(25):
            for s in self.home:
                w = r0[s][0].lerp(r1[s][0], x) * (1 - .05 * bow); q = r0[s][1].slerp(r1[s][1], x) @ Quaternion(p.left, math.radians(-18 * bow)); T.update(b.leg(s, hips, move, o + move + hips @ (b.hip[s] - o) + w, q)[0])
            c = b.weight(b.place(T, move)); d = p.ahead * (self.ahead - c.dot(p.ahead)) + p.up * (z - c.z); move += d
            if d.length < 1e-5 * self.k: break
        self.seat = self.touch[1].copy(); return dict(T), move.copy()


def jump(rig, height=None, name='jump', start=1, names=None):
    """A standing jump straight up, keyed as the clip `name`: a dip, the push, the flight, a landing that the legs take up, and up to standing again, so that it
    also closes. height: how high the centre of mass rises after the feet have left, in metres (left out: 0.35 for an adult of 1.7 m, less for a smaller figure).
    The time in the air is sqrt(8 h / g) and cannot be chosen: a jump that should hang longer must go higher. The feet leave and land on whole frames, so the
    height that is returned is the asked one within what half a frame makes. Returns {'action', 'start', 'end', 'off', 'land' (frames), 'height', 'air' (seconds)}."""
    F = _Figure(rig, names, 'jump'); k = F.k; h = (height if height is not None else HIGH * k * F.real) / F.real
    if not .02 * k <= h <= 1.2 * k: raise ValueError(f'jump: {h * F.real:.2f} m for legs of {F.b.tall * F.real:.2f} m. People reach a third of a metre, athletes two thirds; this keys {.02 * k * F.real:.2f} to {1.2 * k * F.real:.2f}')
    act = F.begin(name); J = _Jump(F, h); n = round(J.E * F.fps); rows = {start + i: J.pose(i / F.fps) for i in range(n)}; rows[start + n] = rows[start]; F.key(rows); act['gait'] = 'jump'; act['from'], act['to'] = start, start + n; off = start + round(J.B * F.fps); few = round(J.air * F.fps)
    if few < 6 or (J.D - J.C) * F.fps < 1.5: finding.show(finding.about([should(f'only {few} frames in the air and {(J.D - J.C) * F.fps:.1f} to take up the landing at {F.fps:g} a second: too few to see it', 'Animate it at a higher frame rate, or jump higher: a small figure is quick')], rig.name, 'gait.jump'), '  ')
    return {'action': act, 'start': start, 'end': start + n, 'off': off, 'land': off + few, 'height': J.high * F.real, 'air': J.air}


# ------------------------------------------------------------------ does a clip move so?
def _film(rig, names, start, end, parts):
    """The clip as it really stands, `parts` looks to a frame: [{'frame', 'com', 'hips', 'knee', 'arm', 'leg', 'low': {side: height of the sole}, 'sole': {side: its points}}], and the Body."""
    motion._posed(rig); p = joints._need(rig, names, 'hips', 'foot.L', 'foot.R'); b = joints.Body(p); act = joints._clip(rig); sc = bpy.context.scene; now = sc.frame_current, sc.frame_subframe; out = []
    if start is None: start = act['from'] if act and 'from' in act else round(act.frame_range[0]) if act else sc.frame_start
    if end is None: end = act['to'] if act and 'to' in act else round(act.frame_range[1]) if act else sc.frame_end
    if end - start < 2: raise ValueError(f'{rig.name}: frames {start} to {end} are no clip to look at')
    try:
        sc.frame_set(start); M0 = p.room().inverted()
        for i in range((end - start) * parts + 1):
            sc.frame_set(start + i // parts, subframe=i % parts / parts); M = M0 @ p.room(); P = joints._stands(p); A = joints.angles(rig, who=p); far = {s: [M @ q for q in b.under(P, s)] for s in b.sole}
            swing = lambda part, s: math.degrees(math.atan2((d := P[p.bone[part + s]][0] @ p.rest(part + s)).dot(p.ahead), -d.z))
            out.append({'frame': start + i / parts, 'com': M @ b.weight(P), 'hips': M @ ((b.point(P, p.bone['hips'], b.hip['.L']) + b.point(P, p.bone['hips'], b.hip['.R'])) / 2), 'knee': {s: A['knee', s]['bend'] for s in b.sole}, 'arm': {s: swing('arm', s) for s in b.sole}, 'leg': {s: swing('leg', s) for s in b.sole},
                        'low': {s: min(q.z for q in far[s]) for s in far}, 'sole': far})
    finally: sc.frame_set(now[0], subframe=now[1])
    floor = min(sorted(x['low'][s] for x in out if x['frame'] == int(x['frame']))[(end - start) // 10] for s in b.sole)      # where a foot stands a tenth of the time or longer. Whole frames: between two of them a foot that comes down cuts a little into the ground, which no frame shows
    for x in out: x['low'] = {s: h - floor for s, h in x['low'].items()}
    return out, b, start, end


def _middle(V):
    """The middle of the top of a curve: where it is flat, the highest single place says little."""
    a = b = V.index(max(V)); near = max(V) - .1 * (max(V) - min(V))
    while a and V[a - 1] > near: a -= 1
    while b < len(V) - 1 and V[b + 1] > near: b += 1
    return (a + b) / 2


def _peaks(V, least):
    """Places of the tops of a curve that repeats, leaving out those that stand less than `least` over the dip beside them."""
    n = len(V); tops = [i for i in range(n) if V[i] > V[i - 1] and V[i] >= V[(i + 1) % n]]
    while len(tops) > 1:
        dips = [min(V[j % n] for j in range(a, (b_ if b_ > a else b_ + n) + 1)) for a, b_ in zip(tops, tops[1:] + tops[:1])]; rise = [V[t] - max(dips[i], dips[i - 1]) for i, t in enumerate(tops)]; i = rise.index(min(rise))
        if rise[i] >= least: break
        tops.pop(i)
    return tops


def _steady(D, least):
    """On or off the ground round a cycle, without the flickers that a foot brushing the ground gives: shorter than `least` looks, or than two fifths of the longest stance or swing."""
    n = len(D); D = list(D)
    for state in (True, False):                             # first close short gaps in a stance, then drop short touches in a swing
        if all(x == state for x in D) or not any(x == state for x in D): return D
        first = next(i for i in range(n) if D[i] == state and D[i - 1] != state); run = 0; runs = []
        for i in range(first, first + n + 1):
            if D[i % n] != state: run += 1
            else: runs += [(run, i)] if run else []; run = 0
        for run, i in runs:
            if run < max(least, .4 * max(runs)[0]):
                for k in range(1, run + 1): D[(i - k) % n] = state
    return D


def _landings(D): return [i for i in range(len(D)) if D[i] and not D[i - 1]]


def walk_notes(rig, start=None, end=None, ground=None, names=None, quiet=False):
    """Does a walk go as people walk? It reads the skeleton as posed four times a frame, whoever keyed it: share of the cycle each foot stands (measured 60 %),
    two bends of the knee in each cycle, hips lowest as the weight passes over and highest over the standing leg, arms against the legs, feet that stay where they stand, and a speed
    at which people still walk. A clip of several cycles is judged cycle by cycle. ground: how
    fast the ground runs away under a walk on the spot, in the rig's units a second (left out: what walk() noted in the clip, else read off the standing feet).
    Returns {'cycles': how many, 'from': the first frame of the one described, 'stance': {side: share}, 'both': share with both feet down, 'knees': {side: [share of the cycle of each bend]}, 'rise': how far the hips go up and down, as a
    share of the leg, 'highest', 'lowest' (share of a step after the foot lands), 'slide': the furthest a standing foot creeps in one stance, as a share of the leg, 'speed' (rig's units a second),
    'froude', 'notes'}; of several cycles, the numbers of the one with the most faults."""
    film, b, start, end = _film(rig, names, start, end, 4); fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base; act = joints._clip(rig); leg = b.tall
    gone = film[-1]['hips'] - film[0]['hips']; gone.z = 0
    if ground is None: ground = 0.0 if gone.length > .1 * leg else act.get('ground') if act and act.get('gait') == 'walk' else None      # a figure that is moved through the room walks on ground that stands still
    D = {s: _steady([x['low'][s] < .004 * leg for x in film[:-1]], max(2, round(.16 * fps))) for s in b.sole}; L = {s: _landings(d) for s, d in D.items()}; cuts = [film[:-1]]
    if min(len(x) for x in L.values()) > 1:                 # several cycles: from landing to landing, and the one that goes over the seam when the clip closes
        at = L['.L']; cuts = [film[i:j] for i, j in zip(at, at[1:])]; same = all(abs(film[0][k][s] - film[-1][k][s]) < 3 for k in ('knee', 'leg') for s in b.sole)
        if same and (film[0]['hips'] - film[-1]['hips']).length < .01 * leg: cuts.append(film[at[-1]:-1] + film[:at[0]])
    rows = [{**_cycle(rig, x, b, ground, fps), 'from': round(x[0]['frame'])} for x in cuts if len(x) > 7]; out = max(rows, key=lambda x: len(x['notes'])); out['cycles'] = len(rows)
    if len(rows) > 1: out['notes'] = [finding.Finding(x.severity, f'{x.seen} (in the cycle that begins at frame {out["from"]}, one of {len(rows)})', x.fix) for x in out['notes']]
    out['notes'] = finding.done(out['notes'], rig.name, 'gait.walk_notes', quiet, f'{rig.name}: walks as people do (each foot stands {sum(out["stance"].values()) / 2:.0%} of the cycle, hips rise {out["rise"]:.1%} of the leg)'); return out


def _cycle(rig, film, b, ground, fps):
    """The numbers and faults of one cycle, which begins again where it ends."""
    n = len(film); leg = b.tall; notes = []; ahead = b.p.ahead
    down = {s: _steady([x['low'][s] < .004 * leg for x in film], max(2, n // 16)) for s in b.sole}; out = {'stance': {s: sum(d) / n for s, d in down.items()}, 'both': sum(a and c for a, c in zip(*down.values())) / n, 'knees': {}}; side = {'.L': 'left', '.R': 'right'}
    steps = {s: [Vector((0, 0, 0))] * n for s in b.sole}      # how far the place that touches the ground moves from one look to the next
    for s in b.sole:
        for i in range(n - 1):
            if down[s][i] and down[s][i + 1]: A, B = film[i]['sole'][s], film[i + 1]['sole'][s]; low = sorted(range(len(A)), key=lambda j: A[j].z + B[j].z)[:max(3, len(A) // 50)]; steps[s][i] = sum((B[j] - A[j] for j in low), Vector()) / len(low)
    if ground is None: v = sorted(-d.dot(ahead) for s in steps for i, d in enumerate(steps[s]) if d.length and down[s][i]); ground = v[len(v) // 2] * 4 * fps if v else 0.0
    real = rig.matrix_world.median_scale * (bpy.context.scene.unit_settings.scale_length or 1); out['speed'] = speed = abs((film[-1]['hips'] - film[0]['hips']).dot(ahead) * 4 * fps / (n - 1) + ground); out['froude'] = froude = speed ** 2 * real / (G * leg)
    if froude > 1: notes.append(should(f'it goes {speed:.2f} a second on legs of {leg:.2f} (Froude number {froude:.1f}): over 1 the body would leave the ground, so nobody walks so fast', 'Give the cycle more frames or a shorter stride, or let it run'))
    elif froude > .5: notes.append(note(f'it goes {speed:.2f} a second, where people break into a run (Froude number {froude:.2f}; they change at about 0.5)', 'Give the cycle more frames or a shorter stride'))
    creep = {}
    for s in steps:                                         # added up while this foot stands; the looks at which it lands and leaves are not counted
        at = far = Vector(); worst = 0.0; first = next((i for i in range(n) if not down[s][i - 1] and down[s][i]), 0)
        for i in range(first, first + n):
            if not down[s][i % n]: at = Vector(); continue
            whole = (i % n) - round(film[i % n]['frame'] % 1 * 4)      # between a frame on which it stands and one on which it does not, it lands or leaves
            if i % n < n - 1 and all(down[s][(i + j) % n] for j in (-2, -1, 1, 2, 3)) and film[whole % n]['low'][s] < .004 * leg and film[(whole + 4) % n]['low'][s] < .004 * leg: d = steps[s][i % n] + ahead * (ground / fps / 4); d.z = 0; at = at + d; worst = max(worst, at.length)
        creep[s] = worst / leg
    out['slide'] = max(creep.values()); who = max(creep, key=creep.get)
    few = max(0, 4 / n - 1 / 16)                             # a foot lands and leaves on whole frames, and under 16 of them one frame is a large share
    for s, share in out['stance'].items():
        if share > .97: notes.append(should(f'the {side[s]} foot never leaves the ground', 'Lift it: bend the knee to about 60 degrees as the leg swings through'))
        elif not .55 - few <= share <= .67 + few: notes.append(should(f'the {side[s]} foot stands for {share:.0%} of the cycle; in a walk it is 60 %', 'Let each foot leave the ground a tenth of the cycle after the other has landed' if share > .67 else 'Under half is a run: plant the foot before the other one leaves'))
    if out['both'] < .08 and all(.03 < x < .97 for x in out['stance'].values()): notes.append(should(f'both feet are on the ground for only {out["both"]:.0%} of the cycle; in a walk it is 20 to 24 %, in two times', 'Land each foot before the other one leaves'))
    for s in b.sole:
        V = [x['knee'][s] for x in film]; land = next((i for i in range(n) if not down[s][i - 1] and down[s][i]), 0); P = sorted((i - land) % n / n for i in _peaks(V, 3)); out['knees'][s] = P; top = max(V)
        if len(P) < 2 and top > 15 and n >= 48: notes.append(should(f'the {side[s]} knee bends once in the cycle', 'It bends twice: about 20 degrees as it takes the weight, and about 60 in the swing'))      # under 12 frames the first bend falls between two of them
        elif top < 40: notes.append(should(f'the {side[s]} knee never bends more than {top:.0f} degrees', 'In the swing it bends about 60, which lifts the foot clear of the ground'))
    H = [x['hips'].z for x in film]; out['rise'] = (max(H) - min(H)) / leg; reach = {s: [(sum(x['sole'][s], Vector()) / len(x['sole'][s]) - x['hips']).dot(ahead) for x in film] for s in b.sole}; after = []
    for V in reach.values():                                # a step starts as the foot is furthest ahead, whether it then stands well or not
        if max(V) - min(V) > .1 * leg: l = V.index(max(V)); w = [H[(l + i) % n] for i in range(n // 2)]; after.append(tuple(_middle(x) / (n // 2) for x in (w, [-h for h in w])))
    if after and out['rise'] > .01:
        out['highest'], out['lowest'] = after[0]
        if any(not .35 <= hi <= .85 for hi, _ in after): notes.append(should('the hips are not highest over the standing leg', 'They are lowest while both feet are down and highest as the other leg swings past: turn the up and down of the hips by half a step'))
    elif out['rise'] <= .01 and min(max(V) - min(V) for V in reach.values()) > .7 * leg: notes.append(should(f'the hips stay at one height (they move {out["rise"]:.1%} of the leg)', 'They rise and fall twice in a cycle, by about a twentieth of the leg'))
    mid = lambda key, s: [x[key][s] - sum(y[key][s] for y in film) / n for x in film]
    for s in b.sole:
        A, L = mid('arm', s), mid('leg', s); big = max(A) - min(A)
        if big > 6 and sum(x * y for x, y in zip(A, L)) > 0: notes.append(should(f'the {side[s]} arm swings with the {side[s]} leg', 'Each arm goes forward with the leg of the other side'))
    if out['slide'] > .02: notes.append(should(f'the {side[who]} foot slides {out["slide"] * leg * rig.matrix_world.median_scale * 100:.1f} cm while it stands', 'Move the body, or the ground under it, as fast as the standing foot goes back: the speed walk() returns'))
    out['notes'] = notes; return out


def jump_notes(rig, start=None, end=None, names=None, quiet=False):
    """Does a jump hang in the air as long as its height asks? The longest time with no foot on the ground is held against sqrt(8 h / g) for the height that the centre of
    mass rises meanwhile, what the knees do after the landing against how people take one, and the dip against a free fall. Returns {'off', 'land' (frames), 'air' and 'due' (seconds), 'height' (metres),
    'knee' (degrees at touch-down), 'give' (how much further the knees bend), 'sink' (how hard the body is pulled down in the dip, in times gravity), 'notes'}. Heights are metres of the scene: check a figure built at another size with that in mind."""
    film, b, start, end = _film(rig, names, start, end, 8); leg = b.tall; fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base; real = rig.matrix_world.median_scale * (bpy.context.scene.unit_settings.scale_length or 1); notes = []; best = (0, 0); run = None
    up = [min(x['low'].values()) > .004 * leg for x in film] + [False]
    for i, u in enumerate(up):
        if u and run is None: run = i
        if not u and run is not None: best = max(best, (i - run, -run)); run = None
    long, a = best[0], -best[1]
    if not long: return {'off': None, 'land': None, 'air': 0.0, 'due': 0.0, 'height': 0.0, 'knee': 0.0, 'give': 0.0, 'notes': finding.done([should('no frame has both feet off the ground', 'A jump leaves it: raise the hips, or use gait.jump')], rig.name, 'gait.jump_notes', quiet)}
    z = lambda i: film[min(max(i, 0), len(film) - 1)]['com'].z; first, last = a - 1, a + long; top = max(z(i) for i in range(first, last + 1)); rise, fall = max(top - z(first), 0) * real, max(top - z(last), 0) * real
    air = (last - first) / 8 / fps; due = math.sqrt(2 * rise / G) + math.sqrt(2 * fall / G); knee = sum(film[min(last, len(film) - 1)]['knee'].values()) / 2; give = max([sum(x['knee'].values()) / 2 for x in film[last:]], default=knee) - knee
    out = {'off': film[max(first, 0)]['frame'], 'land': film[min(last, len(film) - 1)]['frame'], 'air': air, 'due': due, 'height': rise, 'knee': knee, 'give': give}; late = (air - due) * fps
    if abs(late) > 1.25: notes.append(should(f'{"floats" if late > 0 else "falls too fast"}: {air:.2f} s in the air for a rise of {rise * 100:.0f} cm, which takes {due:.2f} s ({abs(late):.1f} frames {"too long" if late > 0 else "too short"})', f'Key it in {due * fps:.0f} frames, or jump {G * air * air / 8 * 100:.0f} cm high'))
    Z = [x['com'].z * real for x in film[::8]]; on = [not u for u in up[:len(film)][::8]]; sink = max([-(Z[i - 1] - 2 * Z[i] + Z[i + 1]) * fps * fps / G for i in range(1, len(Z) - 1) if all(on[i - 1:i + 2]) and i * 8 < first], default=0.0); out['sink'] = sink
    if sink > 1.1: notes.append(should(f'the body is pulled down {sink:.1f} times as fast as it can fall while the feet stand on the ground', 'Ease into the dip and give it more frames: before a jump people let themselves fall at about half of gravity'))
    if last < len(film) - 1 and give < 20: notes.append(should(f'the knees bend only {max(give, 0):.0f} degrees after the landing', 'They take it up with about 55 more degrees, 35 in a stiff landing; without that the body stops dead'))
    out['notes'] = finding.done(notes, rig.name, 'gait.jump_notes', quiet, f'{rig.name}: {air:.2f} s in the air for {rise * 100:.0f} cm, as gravity has it'); return out
