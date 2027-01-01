"""A walk and a jump as a person does them, keyed from measured tables onto any person's rig, and the checks that say whether a clip moves so.

    import gait
    gait.walk(rig)                                          # a clip 'walk' of one cycle on the spot, for an engine that moves the character; travel=True walks off
    gait.jump(rig, height=.3)                               # dip, push, flight, soft landing, and up again; the time in the air is what gravity gives that height
    notes = gait.walk_notes(rig)                            # share of stance, two bends of the knee, the rise and fall of the hips, feet that slide, arms against legs
    notes = gait.jump_notes(rig)                            # time in the air against height, whether the legs take up the landing

Every joint is keyed on every frame, without IK, so the clip exports as it stands. Lengths follow the figure's own legs, and times its size: a
small one steps faster, as a short pendulum swings faster. Where the numbers come from is in references/joints.md.
"""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'gait.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Quaternion
import finding, joints, motion, rig_check
from finding import should

LEG = .87                                                   # hip joint to ground of the adult of 1.7 m that the lengths below were measured on, in metres
# One cycle of one leg, as shares of it: the heel lands at 0, the other foot leaves at 0.10 and lands at 0.50, this one leaves at 0.60.
KNEE = ((0, 6.5), (.10, 18), (.16, 22), (.30, 14.5), (.42, 9), (.50, 14), (.60, 37), (.73, 64.5), (.80, 57), (.90, 25), (.96, 8), (1, 6.5))      # degrees of bend
OFF, FLAT, RISE = .60, .12, .35                             # toe-off; the foot is flat, just after the other one has left; the heel rises
STRIDE, CYCLE, BASE, TOE = 1.45, 120 / 117, .076, 6.5       # metres a cycle, seconds a cycle, metres between the feet, degrees the toes point out
PELVIS = {'turn': 5.1, 'drop': 3.25, 'sway': .03}           # each way: degrees, degrees, metres
TRUNK, LEAN, ARMS, ELBOW = 7.8, 3.2, 15.5, (12, 42)         # degrees the rib cage turns against the pelvis each way; it leans ahead; an arm swings each way; an elbow bends back and forth
DIP, PUSH, KNEE_LAND, SOFT = .364, .57, 15, 55              # metres the body sinks before a jump; mean speed of the push as a share of the speed at take-off; knee at touch-down, and how much further it bends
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
    def __init__(self, rig, names, what):
        self.rig = rig; self.p = p = joints._need(rig, names, 'hips', 'spine', 'chest', 'foot.L', 'foot.R', 'arm.L', 'arm.R', 'low.L', 'low.R'); self.b = b = joints.Body(p); self.g = p.bone
        self.k = b.tall / LEG; self.real = rig.matrix_world.median_scale * (bpy.context.scene.unit_settings.scale_length or 1)      # k: this figure against the measured adult, in its own units; real: metres in one of them
        self.fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base; self.yaw, self.ball, self.heel = {}, {}, {}
        for s in ('.L', '.R'):
            t = b.head[self.g['toe' + s]] if 'toe' + s in self.g else b.tail[self.g['foot' + s]]; d = t - b.ankle[s]; self.ball[s] = t
            self.yaw[s] = math.degrees(math.atan2(d.dot(p.left), d.dot(p.ahead))); H = [q for _, q in b.sole[s]]; h = min(H, key=lambda q: q.dot(p.ahead)); self.heel[s] = Vector((*(b.ankle[s].xy + p.ahead.xy * (h - b.ankle[s]).dot(p.ahead) * .7), b.floor))
        X = [q.dot(p.left) for _, q in b.sole['.L']]; self.wide = max(X) - min(X) if X else 0.0; self.hang = {s: self._hang(s) for s in ('.L', '.R')}

    def _hang(self, s):
        """The turn that lets an arm hang, far enough out that the hand clears the hips of this figure."""
        p, b = self.p, self.b; out = p.left * (1 if s == '.L' else -1); sh = b.head[self.g['arm' + s]]; far = (b.head[self.g['low' + s]] - sh).length + (b.tail[self.g['low' + s]] - b.head[self.g['low' + s]]).length; wide = abs((b.hip[s]).dot(out)) + .08 * self.k
        own = {self.g[x] for x in ('hips', 'leg' + s)}
        for o in rig_check.skins(self.rig):
            G = {g.index for g in o.vertex_groups if g.name in own}; M = self.rig.matrix_world.inverted() @ o.matrix_world
            wide = max([wide] + [(M @ v.co).dot(out) for v in o.data.vertices if sum(g.weight for g in v.groups if g.group in G) > .8])
        a = math.asin(max(.09, min(.7, (wide + .035 * self.k - sh.dot(out)) / far))); return p.rest('arm' + s).rotation_difference(-p.up * math.cos(a) + out * math.sin(a))

    def foot(self, s, flat, pitch, out):
        """(how the foot stands, where its ankle is): the ankle of the flat foot at `flat`, toes up by `pitch` degrees about the heel, or, under 0, heel up about the ball."""
        p, b = self.p, self.b; w = 1 if s == '.L' else -1; yaw = Quaternion(p.up, math.radians(w * out - self.yaw[s])); q = yaw @ Quaternion(p.left, math.radians(-pitch)); pin = self.heel[s] if pitch > 0 else self.ball[s]
        at = flat + yaw @ (pin - b.ankle[s]) + q @ (b.ankle[s] - pin); foot = self.g['foot' + s]
        low = min(((at + q @ (x - b.ankle[s])).z for n, x in b.sole[s] if n == foot or pitch > 0), default=b.floor)
        if pitch > 0 or low < b.floor: at.z += b.floor - low      # a round heel rolls: it stays on the ground
        return q, at

    def arms(self, turns, chest, swing, bend):
        """Hang the arms from a chest that stands so: swing {side: degrees ahead}, bend {side: degrees of the elbow}."""
        p, g = self.p, self.g
        for s in ('.L', '.R'):
            lift = Quaternion(p.ahead, math.radians((1 if s == '.L' else -1) * joints.collarbone(max(0, swing[s])))) if 'clavicle' + s in g else Quaternion()
            axis, has = joints._hinge(p, 'elbow', s); turns[g['arm' + s]] = (chest @ lift).inverted() @ Quaternion(p.left, math.radians(-swing[s])) @ self.hang[s]; turns[g['low' + s]] = Quaternion(axis, math.radians(bend[s] - has))
            if 'clavicle' + s in g: turns[g['clavicle' + s]] = lift
        return turns

    def key(self, rows, travel=None):
        """Write {frame: (turns, move of the hips)}; travel {frame: move} goes on the bone above the hips, where an engine looks for it."""
        g = self.g; top = self.rig.data.bones[g['hips']].parent; act = joints._clip(self.rig); own = tuple(f'pose.bones["{n}"]' for n in next(iter(rows.values()))[0])
        if 'gait' in act:                                   # a clip of this name that was keyed here before: what it had beyond these frames, and its way through the room, would stay in it
            for c in list(motion.of(self.rig)):
                old = [x for x in c.keyframe_points if round(x.co[0]) not in rows] if c.data_path.startswith(own) else []
                for x in reversed(old): c.keyframe_points.remove(x, fast=True)
                if old: c.update()
            if top and act.get('travel'):
                for bag in [bag for layer in act.layers for strip in layer.strips for bag in strip.channelbags if bag.slot == self.rig.animation_data.action_slot]:
                    for c in [c for c in bag.fcurves if c.data_path == f'pose.bones["{top.name}"].location']: bag.fcurves.remove(c)
                self.rig.pose.bones[top.name].location = (0, 0, 0)
        act['travel'] = bool(travel); said = list(act.get('meant', []))
        for n in next(iter(rows.values()))[0]:
            joints._put(self.rig, n, {f: r[0][n] for f, r in rows.items()}, {f: tuple(r[1] + (travel[f] if travel and not top else Vector())) for f, r in rows.items()} if n == g['hips'] else None, meant=True)
        if said: act['meant'] = said
        elif 'meant' in act: del act['meant']               # one bone alone cannot be judged here, the whole clip can: joints.check goes on asking about it
        if travel and top: motion.pose(self.rig, top.name, move={f: tuple(v) for f, v in travel.items()})
        for c in motion.of(self.rig):
            for x in c.keyframe_points: x.interpolation = 'LINEAR'      # every frame has its key: nothing is left to guess between two


def walk(rig, name='walk', start=1, frames=None, stride=None, travel=False, names=None):
    """One cycle, two steps, of an ordinary walk, keyed as the clip `name` from `start`, with the first pose again as the last key. frames: its length (left out: a
    step as fast as a figure of this size takes it, at the scene's frame rate); stride: how far a cycle goes, in the rig's units. On the spot the ground
    runs away under the figure at the speed that is returned; travel=True moves it, on the bone above the hips. Returns {'action', 'start', 'end',
    'stride', 'speed' (rig units a second), 'frames'}.
    What is measured: the bend of the knee, the times of the feet, the turn, drop and sway of the pelvis, trunk, arms. What follows from it: the height
    of the hips, which is as high as the standing leg with that knee holds them, and the swing of the thigh."""
    import numpy as np
    F = _Figure(rig, names, 'walk'); p, b, g, k = F.p, F.b, F.g, F.k; length = stride or STRIDE * k
    if not .3 * k <= length <= 2 * k: raise ValueError(f'walk: a stride of {length:g} for legs of {b.tall:.3g}. This walk is made for {.3 * k:.2g} to {2 * k:.2g}; the usual one is {STRIDE * k:.2g}')
    n = frames or max(8, 2 * round(CYCLE * math.sqrt(k * F.real) * F.fps / 2))
    if n < 8: raise ValueError(f'walk: {n} frames for two steps show no foot roll. Give it 8 or more')
    small = length / (STRIDE * k); half = max(BASE * k / 2, .55 * abs(b.ankle['.L'].dot(p.left)), .55 * F.wide)      # thick legs and broad feet pass each other without touching
    lead = .225 * length                                    # how far ahead of the hips the foot lands
    lat = {'.L': half, '.R': -half}; mid = (b.hip['.L'] + b.hip['.R']) / 2; z0 = b.ankle['.L'].z - b.floor; line = Vector((mid.x, mid.y, 0)); free = b.head[g['hips']]
    knee = lambda f: KNEE[0][1] + (_at(KNEE, f) - KNEE[0][1]) * (.35 + .65 * min(small, 1.3))      # short steps bend less
    def flat(s, f): return line + p.left * lat[s] + p.ahead * (lead - length * f) + p.up * b.ankle[s].z      # the ankle while the foot is flat on the ground
    def pelvis(f): return Quaternion(p.up, math.radians(-PELVIS['turn'] * small * math.cos(2 * math.pi * f))) @ Quaternion(p.ahead, math.radians(PELVIS['drop'] * small * math.cos(2 * math.pi * (f - .16))))      # its left side ahead and, over the left leg, high
    def sway(f): return p.left * PELVIS['sway'] * k * small * math.cos(2 * math.pi * (f - .30))
    def hip(s, f, z): h = pelvis(f if s == '.L' else f - .5) @ (b.hip[s] - mid); m = sway(f if s == '.L' else f - .5); return line + h + m + p.up * z
    def span(s, f): t = b.head[g['shin' + s]] - b.hip[s]; u = b.ankle[s] - b.head[g['shin' + s]]; return math.sqrt(t.length_squared + u.length_squared + 2 * t.length * u.length * math.cos(math.radians(f)))
    def high(s, f, at, deg): v = hip(s, f, 0) - at; return at.z + math.sqrt(max(span(s, deg) ** 2 - v.x ** 2 - v.y ** 2, 1e-9)) - (pelvis(f if s == '.L' else f - .5) @ (b.hip[s] - mid)).z      # the height of the hips that bends this knee so much
    land = 18.0
    for _ in range(6):                                      # the foot lands at a right angle to the shin, as far as the shin leans
        q, at = F.foot('.L', flat('.L', 0), land, TOE); h = hip('.L', 0, 0); h.z = at.z + math.sqrt(max(span('.L', knee(0)) ** 2 - (h - at).xy.length ** 2, 1e-9)); d = b.leg('.L', Quaternion(), h - b.hip['.L'], at, q)[0]
        shin = (d[g['leg.L']] @ d[g['shin.L']]) @ p.rest('shin.L'); land = max(5.0, math.degrees(math.atan2(shin.dot(p.ahead), -shin.z)))
    early = lambda f: land * max(0.0, 1 - f / FLAT)
    X = np.linspace(0, RISE, 15); Z = [(high('.L', f, F.foot('.L', flat('.L', f), early(f), TOE)[1], knee(f)) + high('.R', f, F.foot('.R', flat('.R', f), early(f), TOE)[1], knee(f))) / 2 for f in X]
    wave = lambda f: [1, *(w(2 * math.pi * 2 * m * f) for m in (1, 2, 3) for w in (math.cos, math.sin))]; hold = np.array([6 if f < .01 else 1 for f in X] + [.3] * 2 + [.9] * 2 + [2])
    fit = np.linalg.lstsq(np.array([wave(f) for f in X] + [[0] * j + [1] + [0] * (6 - j) for j in (3, 4, 5, 6)] + [[x - y for x, y in zip(wave(.46), wave(.02))]]) * hold[:, None], np.array([*Z, 0, 0, 0, 0, 0]) * hold, rcond=None)[0]      # smooth, the same for both steps, and lowest as the weight passes from one foot to the other
    height = lambda f: float(np.dot(wave(f), fit))

    def push(s, f):
        """From the rise of the heel to toe-off: as much heel as gives the knee its bend."""
        lo, hi = 0.0, 75.0; h = lambda e: (hip(s, f, height(f)) - F.foot(s, flat(s, f), -e, TOE)[1]).length
        if h(0) <= span(s, knee(f)): return 0.0
        for _ in range(30): m = (lo + hi) / 2; lo, hi = (m, hi) if h(m) > span(s, knee(f)) else (lo, m)
        return -(lo + hi) / 2
    last = {s: (push(s, OFF), F.foot(s, flat(s, OFF), push(s, OFF), TOE)[1]) for s in lat}; e = .005; before = {s: F.foot(s, flat(s, OFF - e), push(s, OFF - e), TOE)[1] for s in lat}

    def shank(s, f, at):
        """Degrees the shin leans back: what the toes of a foot at a right angle to it point up."""
        hips = pelvis(f if s == '.L' else f - .5); d = b.leg(s, hips, hip(s, f, height(f)) - b.head[g['hips']] - hips @ (b.hip[s] - b.head[g['hips']]), at, Quaternion())[0]; shin = (hips @ d[g['leg' + s]] @ d[g['shin' + s]]) @ p.rest('shin' + s); return math.degrees(math.atan2(shin.dot(p.ahead), -shin.z))
    bent = {s: last[s][0] - shank(s, OFF, last[s][1]) for s in lat}      # the ankle at toe-off

    def leg(s, f):
        """(how the foot stands, its ankle, degrees the toes are bent up) at this share of its cycle."""
        f %= 1
        if f < RISE: return *F.foot(s, flat(s, f), early(f), TOE), 0.0
        if f <= OFF: e_ = push(s, f); return *F.foot(s, flat(s, f), e_, TOE), -e_
        t = (f - OFF) / (1 - OFF); T = 1 - OFF; tip, a = last[s]; c = F.foot(s, flat(s, 1) + p.ahead * length, land, TOE)[1]; x = _cubic(t, a.dot(p.ahead), c.dot(p.ahead), (a - before[s]).dot(p.ahead) / e * T, -length * T * .8)
        h = hip(s, f, height(f)); side = lat[s] + line.dot(p.left); at = p.ahead * x + p.left * side; at.z = h.z - math.sqrt(max(span(s, knee(f)) ** 2 - (h - at).xy.length ** 2, 1e-9)); w = 1 if s == '.L' else -1
        def turn(a): return Quaternion(p.up, math.radians(w * TOE - F.yaw[s])) @ Quaternion(p.left, math.radians(-a))
        clear = .024 * k * max(1, 24 / n) ** 2 * math.sin(math.pi * t); toes = -tip * max(0, 1 - t / .3); foot_, toe_ = g['foot' + s], g.get('toe' + s)
        def low(a, z): q = turn(a); o = q @ Quaternion(p.left, math.radians(-toes)); ball = q @ (F.ball[s] - b.ankle[s]); return min(z + ((q @ (x_ - b.ankle[s])) if n_ == foot_ else ball + o @ (x_ - F.ball[s])).z for n_, x_ in b.sole[s]) - b.floor - clear
        for _ in range(4):                                  # the foot hangs from the shin at the angle of the ankle, and where it would touch the ground the knee lifts it
            pitch = shank(s, f, at) + bent[s] * (1 - _ease(t / .5)); short = low(pitch, at.z)
            if short < 0: at.z -= short
        return turn(pitch), at, toes
    rows = {}
    for i in range(n + 1):
        f = (i % n) / n; hips = pelvis(f); m = line + sway(f) + p.up * height(f); move = m - free - hips @ (mid - free); T = {g['hips']: hips}
        for s in lat:
            q, at, toes = leg(s, f if s == '.L' else f + .5); T.update(b.leg(s, hips, move, at, q)[0])
            if 'toe' + s in g: T[g['toe' + s]] = Quaternion(p.left, math.radians(-toes))
        beat = math.cos(2 * math.pi * f); chest = Quaternion(p.up, math.radians((TRUNK - PELVIS['turn']) * small * beat)) @ Quaternion(p.left, math.radians(LEAN)); two = g['spine'] != g['chest']      # against the pelvis, upright, leaning a little
        part = hips.slerp(chest, .5) if two else chest; T[g['spine']] = hips.inverted() @ part
        if two: T[g['chest']] = part.inverted() @ chest
        F.arms(T, chest, {'.L': -ARMS * small * beat, '.R': ARMS * small * beat}, {s: sum(ELBOW) / 2 + (-1 if s == '.L' else 1) * small * beat * (ELBOW[1] - ELBOW[0]) / 2 for s in lat})
        if 'head' in g:
            if 'neck' in g and g['neck'] != g['head']: T[g['neck']] = Quaternion().slerp(chest.inverted(), .5); T[g['head']] = T[g['neck']].inverted() @ chest.inverted()
            else: T[g['head']] = chest.inverted()           # the head looks where the walk goes
        rows[start + i] = T, move
    act = motion.clip(rig, name); F.key(rows, {start + i: p.ahead * length * i / n for i in range(n + 1)} if travel else None); speed = length * F.fps / n
    act['gait'] = 'walk'; act['ground'] = 0.0 if travel else speed; act['from'], act['to'] = start, start + n
    return {'action': act, 'start': start, 'end': start + n, 'stride': length, 'speed': speed, 'frames': n}


def jump(rig, height=None, name='jump', start=1, names=None):
    """A standing jump straight up, keyed as the clip `name`: a dip, the push, the flight, a landing that the legs take up, and up to standing again, so that it
    also closes. height: how high the centre of mass rises after the feet have left, in metres (left out: 0.37 for an adult, less for a smaller figure).
    The time in the air is sqrt(8 h / g) and cannot be chosen: a jump that should hang longer must go higher. Returns {'action', 'start', 'end', 'off',
    'land' (frames, with their parts), 'height', 'air' (seconds)}."""
    F = _Figure(rig, names, 'jump'); p, b, g, k = F.p, F.b, F.g, F.k; h = (height if height is not None else .373 * k * F.real) / F.real
    if not .02 * k <= h <= 1.2 * k: raise ValueError(f'jump: {h * F.real:.2f} m for legs of {b.tall * F.real:.2f} m. People reach a third of a metre, athletes two thirds; this keys {.02 * k * F.real:.2f} to {1.2 * k * F.real:.2f}')
    grav = G / F.real; v = math.sqrt(2 * grav * h); slow = math.sqrt(k * F.real); home = {s: b.ankle[s] for s in ('.L', '.R')}; mid = (b.hip['.L'] + b.hip['.R']) / 2; out = {s: abs(F.yaw[s]) for s in home}; seat = {'at': Vector()}

    def posture(lean, arms, elbow):
        T = {}; T[g['hips']] = hips = Quaternion(p.left, math.radians(lean * .5)); chest = Quaternion(p.left, math.radians(lean)); two = g['spine'] != g['chest']; part = hips.slerp(chest, .5) if two else chest
        T[g['spine']] = hips.inverted() @ part
        if two: T[g['chest']] = part.inverted() @ chest
        F.arms(T, chest, {s: arms for s in home}, {s: elbow for s in home})
        if 'head' in g: T[g['head']] = Quaternion(p.left, math.radians(-.8 * lean))
        return T, hips
    def toes(T, e):
        for s in home:
            if 'toe' + s in g: T[g['toe' + s]] = Quaternion(p.left, math.radians(-max(0, e)))
    def stand(T, hips, target, least):
        """Put the centre of mass at `target` (ahead, up) with the feet on the ground; the heels rise only when a knee would be straighter than `least`."""
        def put(e):
            move = seat['at'].copy(); feet = {s: F.foot(s, home[s], -e, out[s]) for s in home}; toes(T, e)
            for _ in range(25):
                legs = [b.leg(s, hips, move, feet[s][1], feet[s][0]) for s in home]
                for x in legs: T.update(x[0])
                c = b.weight(b.place(T, move)); d = p.ahead * (target[0] - c.dot(p.ahead)) + p.up * (target[1] - c.z)
                if d.length < 1e-5 * k: break
                move += d * 1.15
            return move, min(x[1] for x in legs), max(x[2] for x in legs)
        move, knee, short = put(0); e = 0.0
        if knee < least or short > 1e-4 * k:
            lo, hi = 0.0, 70.0
            for _ in range(18):
                e = (lo + hi) / 2; move, knee, short = put(e); lo, hi = (e, hi) if knee < least or short > 1e-4 * k else (lo, e)
            e = hi; move, knee, short = put(e)
        seat['at'] = move.copy(); return dict(T), move, e, knee
    def weight(T, move): return b.weight(b.place(T, move))

    T, hips = posture(0, 0, ELBOW[0]); rest = math.degrees(b.leg('.L', hips, Vector(), home['.L'], Quaternion())[1] * math.pi / 180); c0 = weight({**T, **b.leg('.L', hips, Vector(), home['.L'], Quaternion())[0]}, Vector()); ahead = c0.dot(p.ahead); base = c0.z
    def tall(least, e, lean, arms, elbow):                  # how high the centre of mass is with the knees so bent and the heels so high
        T, hips = posture(lean, arms, elbow); lo, hi = base - .5 * k, base + .6 * k; seat['at'] = Vector()
        for _ in range(16): m = (lo + hi) / 2; x = stand(T, hips, (ahead, m), least)[2]; lo, hi = (m, hi) if x < e else (lo, m)
        return (lo + hi) / 2
    TOP = (4, 150, 15); DOWN_ = (33, 65, 35); mix = lambda a, c, t: tuple(x + (y - x) * t for x, y in zip(a, c)); LAND = mix(TOP, DOWN_, .35); up = tall(6, 48, *TOP); low = tall(KNEE_LAND, 35, *LAND); deep = base - DIP * k
    def deepest():                                          # where a soft landing ends: the knees at 15 + 55 degrees
        T, hips = posture(*DOWN_); lo, hi = base - .6 * k, base; seat['at'] = Vector()
        for _ in range(14): m = (lo + hi) / 2; x = stand(T, hips, (ahead, m), 0)[3]; lo, hi = (lo, m) if x < KNEE_LAND + SOFT else (m, hi)
        return (lo + hi) / 2
    soft = deepest(); t_dip = .40 * slow; t_push = (up - deep) / (PUSH * v); air = (v + math.sqrt(v * v + 2 * grav * (up - low))) / grav; fall = grav * air - v; t_take = 2 * (low - soft) / fall * .9; t_rise = .62 * slow
    A = t_dip; B = A + t_push; C = B + air; D = C + t_take; E = D + t_rise; n = math.ceil(E * F.fps); READY = (0, 0, ELBOW[0]); BACK = (33, -45, 20)
    grounded = lambda t, pose, z, least: stand(*posture(*pose), (ahead, z), least); seat['at'] = Vector(); take = grounded(B, TOP, up, 6); seat['at'] = Vector(); touch = grounded(C, LAND, low, KNEE_LAND)
    def swung(pose, t):                                     # the arms go back in the first part of the dip and are on their way up before its lowest point
        turn = .55 * A; x = _ease(t / turn) if t < turn else _ease((t - turn) / (B - turn)); return (pose[0], *mix(READY if t < turn else BACK, BACK if t < turn else TOP, x)[1:])
    def relative(x): T, move = x[0], x[1]; P = b.place(T, move); return {s: (P[g['foot' + s]][1] - P[g['leg' + s]][1], P[g['foot' + s]][0]) for s in home}
    r0, r1 = relative(take), relative(touch); rows = {}; seat['at'] = Vector()
    for i in range(n + 1):
        t = min(i / F.fps, E) if i < n else E
        if t < A: x = _ease(t / A); r = grounded(t, swung(mix(READY, BACK, x), t), base + (deep - base) * x, min(rest, 4))
        elif t <= B: x = (t - A) / t_push; r = grounded(t, swung(mix(BACK, TOP, _ease(x)), t), _cubic(x, deep, up, 0, v * t_push), 6)
        elif t < C:
            x = (t - B) / air; pose = mix(TOP, LAND, _ease(x)); T, hips = posture(*pose); e = (take[2] * (1 - x) + touch[2] * x); z = up + v * (t - B) - grav * (t - B) ** 2 / 2; move = take[1].lerp(touch[1], x); bow = math.sin(math.pi * x); toes(T, e * (1 - bow * .7))
            for _ in range(25):                             # in the air the feet hang from the hips, drawn up a little in the middle
                for s in home:
                    w = r0[s][0].lerp(r1[s][0], x) * (1 - .05 * bow); q = r0[s][1].slerp(r1[s][1], x) @ Quaternion(p.left, math.radians(-18 * bow)); a = b.head[g['hips']]; T.update(b.leg(s, hips, move, a + move + hips @ (b.hip[s] - a) + w, q)[0])
                c = weight(T, move); d = p.ahead * (ahead - c.dot(p.ahead)) + p.up * (z - c.z); move += d
                if d.length < 1e-5 * k: break
            r = dict(T), move.copy(); seat['at'] = touch[1].copy()
        elif t < D: x = (t - C) / t_take; r = grounded(t, mix(LAND, DOWN_, _ease(x)), _cubic(x, low, soft, -fall * t_take, 0), KNEE_LAND + 5 * x)
        else: x = _ease((t - D) / t_rise); r = grounded(t, mix(DOWN_, READY, x), soft + (base - soft) * x, min(rest, 4))
        rows[start + i] = dict(r[0]), r[1].copy()
    rows[start + n] = rows[start]; act = motion.clip(rig, name); F.key(rows); act['gait'] = 'jump'; act['from'], act['to'] = start, start + n
    return {'action': act, 'start': start, 'end': start + n, 'off': start + B * F.fps, 'land': start + C * F.fps, 'height': h * F.real, 'air': air}


# ------------------------------------------------------------------ does a clip move so?
def _film(rig, names, start, end, parts):
    """The clip as it really stands, `parts` looks to a frame: [{'frame', 'com', 'hips', 'knee', 'arm', 'leg', 'low': {side: height of the sole}, 'sole': {side: its points}}], and the Body."""
    motion._posed(rig); p = joints._need(rig, names, 'hips', 'foot.L', 'foot.R'); b = joints.Body(p); act = joints._clip(rig); sc = bpy.context.scene; now = sc.frame_current, sc.frame_subframe; out = []
    if start is None: start = act['from'] if act and 'from' in act else round(act.frame_range[0]) if act else sc.frame_start
    if end is None: end = act['to'] if act and 'to' in act else round(act.frame_range[1]) if act else sc.frame_end
    if end - start < 2: raise ValueError(f'{rig.name}: frames {start} to {end} are no clip to look at')
    try:
        sc.frame_set(start); M0 = rig.matrix_world.inverted()
        for i in range((end - start) * parts + 1):
            sc.frame_set(start + i // parts, subframe=i % parts / parts); M = M0 @ rig.matrix_world; P = joints._stands(p); A = joints.angles(rig, who=p); far = {s: [M @ b.point(P, n, q) for n, q in b.sole[s]] for s in b.sole}
            swing = lambda part, s: math.degrees(math.atan2((d := P[p.bone[part + s]][0] @ p.rest(part + s)).dot(p.ahead), -d.z))
            out.append({'frame': start + i / parts, 'com': M @ b.weight(P), 'hips': M @ ((b.point(P, p.bone['hips'], b.hip['.L']) + b.point(P, p.bone['hips'], b.hip['.R'])) / 2), 'knee': {s: A['knee', s]['bend'] for s in b.sole}, 'arm': {s: swing('arm', s) for s in b.sole}, 'leg': {s: swing('leg', s) for s in b.sole},
                        'low': {s: min(q.z for q in far[s]) for s in far}, 'sole': far})
    finally: sc.frame_set(now[0], subframe=now[1])
    floor = min(sorted(x['low'][s] for x in out if x['frame'] == int(x['frame']))[(end - start) // 10] for s in b.sole)      # where a foot stands a tenth of the time or longer. Whole frames: between two of them a foot that comes down cuts a little into the ground, which no frame shows
    for x in out: x['low'] = {s: h - floor for s, h in x['low'].items()}
    return out, b, start, end


def _peaks(V, least):
    """Places of the tops of a curve that repeats, leaving out those that stand less than `least` over the dip beside them."""
    n = len(V); tops = [i for i in range(n) if V[i] > V[i - 1] and V[i] >= V[(i + 1) % n]]
    while len(tops) > 1:
        dips = [min(V[j % n] for j in range(a, (b_ if b_ > a else b_ + n) + 1)) for a, b_ in zip(tops, tops[1:] + tops[:1])]; rise = [V[t] - max(dips[i], dips[i - 1]) for i, t in enumerate(tops)]; i = rise.index(min(rise))
        if rise[i] >= least: break
        tops.pop(i)
    return tops


def _steady(D, least):
    """On or off the ground round a cycle, without the flickers shorter than `least` looks that a foot brushing the ground gives."""
    n = len(D); D = list(D)
    for state in (True, False):                             # first close short gaps in a stance, then drop short touches in a swing
        if all(x == state for x in D) or not any(x == state for x in D): return D
        first = next(i for i in range(n) if D[i] == state and D[i - 1] != state); run = 0
        for i in range(first, first + n + 1):
            if D[i % n] != state: run += 1
            else:
                if 0 < run < least:
                    for k in range(1, run + 1): D[(i - k) % n] = state
                run = 0
    return D


def walk_notes(rig, start=None, end=None, ground=None, names=None, quiet=False):
    """Does one cycle of a walk go as people walk? It reads the skeleton as posed four times a frame, whoever keyed it: share of the cycle each foot stands (measured 60 %),
    two bends of the knee in each cycle, hips lowest as the weight passes over and highest over the standing leg, arms against the legs, and feet that stay where they stand. ground: how
    fast the ground runs away under a walk on the spot, in the rig's units a second (left out: what walk() noted in the clip, else read off the standing feet).
    Returns {'stance': {side: share}, 'both': share with both feet down, 'knees': {side: [share of the cycle of each bend]}, 'rise': how far the hips go up and down, as a
    share of the leg, 'highest', 'lowest' (share of a step after the foot lands), 'slide': the furthest a standing foot creeps in one stance, as a share of the leg, 'notes'}."""
    film, b, start, end = _film(rig, names, start, end, 4); film = film[:-1]; n = len(film); leg = b.tall; fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base; notes = []; ahead = b.p.ahead; act = joints._clip(rig)
    down = {s: _steady([x['low'][s] < .004 * leg for x in film], max(2, n // 16)) for s in b.sole}; out = {'stance': {s: sum(d) / n for s, d in down.items()}, 'both': sum(a and c for a, c in zip(*down.values())) / n, 'knees': {}}; side = {'.L': 'left', '.R': 'right'}
    steps = {s: [Vector((0, 0, 0))] * n for s in b.sole}      # how far the place that touches the ground moves from one look to the next
    for s in b.sole:
        for i in range(n - 1):
            if down[s][i] and down[s][i + 1]: A, B = film[i]['sole'][s], film[i + 1]['sole'][s]; low = sorted(range(len(A)), key=lambda j: A[j].z + B[j].z)[:max(3, len(A) // 50)]; steps[s][i] = sum((B[j] - A[j] for j in low), Vector()) / len(low)
    if ground is None: ground = act.get('ground') if act and act.get('gait') == 'walk' else None
    if ground is None: v = sorted(-d.dot(ahead) for s in steps for i, d in enumerate(steps[s]) if d.length and down[s][i]); ground = v[len(v) // 2] * 4 * fps if v else 0.0
    creep = {}
    for s in steps:                                         # added up while this foot stands; the looks at which it lands and leaves are not counted
        at = far = Vector(); worst = 0.0; first = next((i for i in range(n) if not down[s][i - 1] and down[s][i]), 0)
        for i in range(first, first + n):
            if not down[s][i % n]: at = Vector(); continue
            if i % n < n - 1 and all(down[s][(i + j) % n] for j in (-2, -1, 1, 2, 3)): d = steps[s][i % n] + ahead * (ground / fps / 4); d.z = 0; at = at + d; worst = max(worst, at.length)
        creep[s] = worst / leg
    out['slide'] = max(creep.values()); who = max(creep, key=creep.get)
    for s, share in out['stance'].items():
        if share > .97: notes.append(should(f'the {side[s]} foot never leaves the ground', 'Lift it: bend the knee to about 60 degrees as the leg swings through'))
        elif not .55 <= share <= .67: notes.append(should(f'the {side[s]} foot stands for {share:.0%} of the cycle; in a walk it is 60 %', 'Let each foot leave the ground a tenth of the cycle after the other has landed' if share > .67 else 'Under half is a run: plant the foot before the other one leaves'))
    if out['both'] < .08 and all(.03 < x < .97 for x in out['stance'].values()): notes.append(should(f'both feet are on the ground for only {out["both"]:.0%} of the cycle; in a walk it is 20 to 24 %, in two times', 'Land each foot before the other one leaves'))
    for s in b.sole:
        V = [x['knee'][s] for x in film]; land = next((i for i in range(n) if not down[s][i - 1] and down[s][i]), 0); P = sorted((i - land) % n / n for i in _peaks(V, 3)); out['knees'][s] = P; top = max(V)
        if len(P) < 2 and top > 15: notes.append(should(f'the {side[s]} knee bends once in the cycle', 'It bends twice: about 20 degrees as it takes the weight, and about 60 in the swing'))
        elif top < 40: notes.append(should(f'the {side[s]} knee never bends more than {top:.0f} degrees', 'In the swing it bends about 60, which lifts the foot clear of the ground'))
    H = [x['hips'].z for x in film]; out['rise'] = (max(H) - min(H)) / leg; reach = {s: [(sum(x['sole'][s], Vector()) / len(x['sole'][s]) - x['hips']).dot(ahead) for x in film] for s in b.sole}; after = []
    for V in reach.values():                                # a step starts as the foot is furthest ahead, whether it then stands well or not
        if max(V) - min(V) > .1 * leg: l = V.index(max(V)); w = [H[(l + i) % n] for i in range(n // 2)]; after.append((w.index(max(w)) / (n // 2), w.index(min(w)) / (n // 2)))
    if after and out['rise'] > .01:
        out['highest'], out['lowest'] = after[0]
        if any(not .35 <= hi <= .85 for hi, _ in after): notes.append(should('the hips are not highest over the standing leg', 'They are lowest while both feet are down and highest as the other leg swings past: turn the up and down of the hips by half a step'))
    elif out['rise'] <= .01 and min(max(V) - min(V) for V in reach.values()) > .7 * leg: notes.append(should(f'the hips stay at one height (they move {out["rise"]:.1%} of the leg)', 'They rise and fall twice in a cycle, by about a twentieth of the leg'))
    mid = lambda key, s: [x[key][s] - sum(y[key][s] for y in film) / n for x in film]
    for s in b.sole:
        A, L = mid('arm', s), mid('leg', s); big = max(A) - min(A)
        if big > 6 and sum(x * y for x, y in zip(A, L)) > 0: notes.append(should(f'the {side[s]} arm swings with the {side[s]} leg', 'Each arm goes forward with the leg of the other side'))
    if out['slide'] > .02: notes.append(should(f'the {side[who]} foot slides {out["slide"] * leg * rig.matrix_world.median_scale * 100:.1f} cm while it stands', 'Move the body, or the ground under it, as fast as the standing foot goes back: the speed walk() returns'))
    out['notes'] = finding.done(notes, rig.name, 'gait.walk_notes', quiet, f'{rig.name}: walks as people do (each foot stands {sum(out["stance"].values()) / 2:.0%} of the cycle, hips rise {out["rise"]:.1%} of the leg)'); return out


def jump_notes(rig, start=None, end=None, names=None, quiet=False):
    """Does a jump hang in the air as long as its height asks? The longest time with no foot on the ground is held against sqrt(8 h / g) for the height that the centre of
    mass rises meanwhile, and what the knees do after the landing against how people take one. Returns {'off', 'land' (frames), 'air' and 'due' (seconds), 'height' (metres),
    'knee' (degrees at touch-down), 'give' (how much further the knees bend), 'notes'}. Heights are metres of the scene: check a figure built at another size with that in mind."""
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
    if last < len(film) - 1 and give < 20: notes.append(should(f'the knees bend only {max(give, 0):.0f} degrees after the landing', 'They take it up with about 55 more degrees, 35 in a stiff landing; without that the body stops dead'))
    out['notes'] = finding.done(notes, rig.name, 'gait.jump_notes', quiet, f'{rig.name}: {air:.2f} s in the air for {rise * 100:.0f} cm, as gravity has it'); return out
