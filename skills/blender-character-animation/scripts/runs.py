"""Run loops for a figure that carries a sword: drawn and trailing, or in its scabbard. Blender 5.0 and later.

    import figure as f, motion as m, runs
    body = f.body(1.6, 6);  rig = m.rig('hero', runs.with_sword(body.bones));  m.bind_auto(body.mesh, rig, list(body.bones)[1:])
    m.bind(blade, rig, 'sword');  m.bind(sheath, rig, 'scabbard')      # modelled where the bones lie: guard at the head, point at the tail
    runs.run(rig, 'trail', clip='run_drawn')                            # sword out, low behind
    runs.run(rig, 'ready', clip='run_sheathed_ready')                   # sheathed, both hands on it, about to draw
    r = runs.run(rig, 'travel', clip='run_sheathed')                    # sheathed, one hand steadies it, the other arm pumps
    r['speed']                                                          # metres a second: move the character this fast and the feet do not skate

For figure.body or any rig with its bone names, drawn upright and facing -Y in its own axes, 5 to 8 heads tall. What the three carries are taken from:
references/sword-runs.md.
"""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'runs.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Matrix, Quaternion
import finding
from finding import should, note
import joints, motion

# frames: one cycle at 24 frames a second; run() scales it to the scene's rate. lean: the trunk forward, degrees. twist: how far the chest turns
# against the hips, each way. roll: how far the hip on the swinging side drops, degrees. bob: rise and fall, in leg lengths.
# front, back: where the ball of the foot lands and leaves, in leg lengths ahead of and behind the hip. sway: the blade's own swing, degrees.
# stance: the share of the cycle that one foot is down. Under a half, or it is a walk.
STYLES = {
    'trail':  dict(frames=12, lean=36, twist=5, roll=4, bob=.035, front=.40, back=.56, hips=.835, sway=8, stance=.33),
    'ready':  dict(frames=14, lean=40, twist=3, roll=2, bob=.018, front=.42, back=.58, hips=.80, sway=2, stance=.36),
    'travel': dict(frames=16, lean=16, twist=9, roll=4, bob=.040, front=.38, back=.48, hips=.895, sway=4, stance=.37),
}
FEWEST = 9                                                  # frames a cycle: with eight no frame has both feet in the air
KNEE = 125                                                  # the furthest the knee of the swinging leg folds, degrees
SHORT = .38                                                 # legs (thigh and shin) under this share of the height are too short for these carries
# An upper arm whips if it turns so fast, in degrees a cycle, or so far in one frame, since few frames smooth the peak away. The pumping arm of
# `travel`, the fastest, turns at 307 (18 frames a second) to 381 (120) degrees a cycle at 5 to 8 heads, and by 38 in one frame at 12 a second.
WHIP, JUMP = 470, 45
WRING = 90                                                  # a forearm turned further about itself against the upper arm is wrung: people reach 79 to 88 on average, the carries 67
SPINE = ('hips', 'spine', 'chest')
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


def with_sword(bones, length=None, side='L'):
    """The figure's bones plus 'sword' and 'scabbard', drawn sheathed at the hip on `side` (L for a right-handed fighter). Both hang from the
    root and not from a hand or the hips, so one pair of bones serves every clip: run() keys where they are. The head of each is the mouth of
    the scabbard, which is also the guard; the tail is the point. length: of the blade, by default 0.42 of the figure's height, and less on short
    legs so that the point stays off the ground."""
    if side not in ('L', 'R'): raise ValueError(f'with_sword: side is the hip the scabbard hangs on, \'L\' or \'R\', not {side!r}')
    if length is not None and not length > 0: raise ValueError(f'with_sword: a blade is longer than nothing, so length={length} cannot be')
    B = dict(bones); top = max(v[1].z if hasattr(v[1], 'z') else v[1][2] for v in B.values()); s = 1 if side == 'L' else -1
    h = Vector(B['thigh.' + side][0]); n = length or min(top * .42, h.z * .85)
    a = Vector((h.x + s * .075 * top, h.y - .05 * top, h.z + .055 * top)); d = Vector((s * .12, .85, -.5)).normalized()
    B['scabbard'] = (a, a + d * n, 'root'); B['sword'] = (a.copy(), a + d * n, 'root'); return B


def _spline(points, u):
    """A smooth closed curve through {phase: value}, phases 0 to 1. Values are numbers or Vectors."""
    k = sorted(points); n = len(k); u %= 1; i = max([j for j in range(n) if k[j] <= u], default=n - 1)
    at = lambda j: (k[j % n] + j // n, points[k[j % n]])
    if u < k[0]: u += 1
    (t0, a), (t1, b), (t2, c), (t3, d) = at(i - 1), at(i), at(i + 1), at(i + 2)
    h = t2 - t1; s = (u - t1) / h; m1 = (c - a) * (h / (t2 - t0)); m2 = (d - b) * (h / (t3 - t1))
    return b * (2 * s**3 - 3 * s**2 + 1) + m1 * (s**3 - 2 * s**2 + s) + c * (-2 * s**3 + 3 * s**2) + m2 * (s**3 - s**2)


def _turn(axis, degrees): return Quaternion(axis, math.radians(degrees))


def _two(a, target, l1, l2, toward, fold=180):
    """Where the middle joint of a limb goes: (joint, end). It bends toward `toward`; an end out of reach is brought in, and one so near that
    the joint would fold by more than `fold` degrees is pushed out."""
    nearest = math.sqrt(max(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(math.radians(fold)), 1e-12))
    d = target - a; r = min(max(d.length, nearest), (l1 + l2) * .995); d = d.normalized(); x = (l1 * l1 - l2 * l2 + r * r) / (2 * r)
    side = toward - d * toward.dot(d); side = side.normalized() if side.length > 1e-6 else d.orthogonal().normalized()
    return a + d * x + side * math.sqrt(max(l1 * l1 - x * x, 0)), a + d * r


def _over(a, target, l1, l2):
    """How far a target lies beyond the reach of a limb (the knee that is not let fold all the way is not short of anything)."""
    return max((target - a).length - (l1 + l2) * .995, 0)


def _scene(rig):
    """The scene whose frame rate the rig plays at: the one in view when the rig is in it, or else the scene that holds it."""
    now = bpy.context.scene; held = rig.users_scene
    if not held or now in held: return now
    if len({s.render.fps / s.render.fps_base for s in held}) > 1:
        raise ValueError(f'run: {rig.name} is in scenes with different frame rates. Make the one it will play in the current scene')
    return held[0]


def _settings(style, change, start):
    """The style with the changes, every one a number that a run can be made of."""
    if style not in STYLES: raise KeyError(f'no run called {style}: {", ".join(STYLES)}')
    unknown = [k for k in change if k not in STYLES[style]]
    if unknown: raise TypeError(f'run has no setting {", ".join(unknown)}: {", ".join(STYLES[style])}')
    S = {**STYLES[style], **change}
    for k, v in {**S, 'start': start}.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v): raise ValueError(f'run: {k}={v!r} is not a number')
    for k in ('front', 'back', 'hips'):
        if not S[k] > 0: raise ValueError(f'run: {k}={S[k]} has to be over 0')
    if S['bob'] < 0: raise ValueError(f'run: bob={S["bob"]} cannot be under 0')
    if not .2 <= S['stance'] <= .37: raise ValueError(f'run: stance={S["stance"]} has to be from 0.2 to 0.37, or a short cycle never shows both feet in the air')
    return S


def _driven(rig, need):
    """The bones run() keys that something else moves, so that their keys would do nothing: by a constraint on them, by an IK chain that
    starts further down and reaches up into them, or by a driver."""
    out = [b for b in need if any(not c.mute and c.influence > 0 for c in rig.pose.bones[b].constraints)]
    for pb in rig.pose.bones:
        for c in pb.constraints:
            if c.type not in ('IK', 'SPLINE_IK') or c.mute or not c.influence > 0: continue
            link = pb if c.type == 'SPLINE_IK' or c.use_tail else pb.parent; left = c.chain_count or len(rig.pose.bones)
            while link and left:
                if link.name in need: out.append(link.name)
                link = link.parent; left -= 1
    for d in (rig.animation_data.drivers if rig.animation_data else []):
        if d.mute: continue
        out += [b for b in need if d.data_path.startswith(rig.pose.bones[b].path_from_id() + '.') and d.data_path.rsplit('.', 1)[1].startswith(('location', 'rotation', 'scale'))]
    return list(dict.fromkeys(out))


def _check(rig, style, hand, start, change):
    """Everything that would make the keys wrong or useless is refused here, before a clip is started."""
    S = _settings(style, change, start)
    if hand not in ('L', 'R'): raise ValueError(f'run: hand is the sword hand, \'R\' or \'L\', not {hand!r}')
    if rig.type != 'ARMATURE': raise TypeError(f'run: {rig.name} is not a rig')
    B = rig.data.bones; other = 'L' if hand == 'R' else 'R'
    sided = ('clavicle', 'upper arm', 'forearm', 'hand', 'thigh', 'shin', 'foot', 'toe')
    need = ['root', *SPINE, 'neck', 'head', 'sword', 'scabbard'] + [f'{b}.{s}' for b in sided for s in 'LR']
    missing = [b for b in need if b not in B]
    if missing: raise KeyError(f'{rig.name} has no bone called {", ".join(missing)}. Build it from figure.body(...).bones with runs.with_sword')
    up = B['head'].tail_local - B['hips'].head_local
    if not (up.z > abs(up.y) and B['thigh.L'].head_local.x > B['thigh.R'].head_local.x):
        raise ValueError(f'run: {rig.name} is not drawn upright and facing -Y in its own axes (z up, .L on +x). Apply its rotation (Ctrl+A) before binding')
    if (B['scabbard'].head_local.x - B['hips'].head_local.x) * (1 if other == 'L' else -1) <= 0:
        raise ValueError(f'run: the scabbard hangs on the side of the sword hand ({hand}). '
                         f'Build the bones with runs.with_sword(bones, side=\'{other}\'), or give hand=\'{other}\'')
    held = _driven(rig, need)
    if held: raise ValueError(f'run: a constraint or a driver moves {", ".join(held)}, so the keys would do nothing there. Remove or mute it first (motion.ik adds a constraint)')
    turned = [b for b in need[1:] if rig.pose.bones[b].rotation_mode != 'QUATERNION']
    if turned: raise ValueError(f'run: {", ".join(turned[:4])} turns by Euler or axis angle, and the keys are quaternions. Set rotation_mode to QUATERNION')
    r = _scene(rig).render; fps = r.fps / r.fps_base
    N = S['frames'] if 'frames' in change else max(FEWEST, round(S['frames'] * fps / 24))
    if N != int(N) or N < FEWEST: raise ValueError(f'run: frames={N} is not a whole number of at least {FEWEST}, and with fewer the feet are never seen in the air')
    return S, int(N), other, need, fps


def _rest(rig, need):
    """What the run does not key itself is put at rest: a pose left by hand would otherwise be part of every frame of the clip."""
    for b in need:
        pb = rig.pose.bones[b]
        if b == 'root': pb.matrix_basis = Matrix()
        else: pb.location = (0, 0, 0); pb.scale = (1, 1, 1)


def _foreign(rig, need, start, end):
    """Keys already in the clip that move the root, or scale a bone of the run: they stay, and the run goes with them."""
    paths = {rig.pose.bones[b].path_from_id('scale'): b for b in need}
    for k in ('location', 'rotation_quaternion', 'rotation_euler', 'rotation_axis_angle'): paths[rig.pose.bones['root'].path_from_id(k)] = 'root'
    found = []
    for c in motion.of(rig):
        if c.data_path not in paths: continue
        rest = 1.0 if c.data_path.endswith('scale') or (c.data_path.endswith('quaternion') and c.array_index == 0) else 0.0
        if c.data_path.endswith('axis_angle'): rest = c.evaluate(start)
        if any(abs(c.evaluate(f) - rest) > 1e-4 for f in range(int(start), int(end) + 1)): found.append(paths[c.data_path])
    return list(dict.fromkeys(found))


def run(rig, style='trail', clip=None, start=1, hand='R', quiet=False, **change):
    """Key one run loop, in place, on every frame, with the repeated pose as its last key (what a game clip needs; render one frame fewer).
    style: 'trail', 'ready' or 'travel'; any value in STYLES can be given by name (lean=20, frames=14). hand: the sword hand.
    Without frames= the cycle lasts as long at any frame rate from about 18 frames a second; under that it has 9 frames and says so. The keys
    are linear, so a planted foot does not slide sideways between frames.
    Returns {'frames', 'speed', 'stride', 'reach', 'short', 'notes'}: speed in metres a second at the scene's frame rate, stride in metres a
    cycle, both in the world (a scaled rig counts), reach how far the worst hand or foot fell short of its place, in metres, short the same for
    each, and notes the findings (finding.py): what in this clip came out wrong."""
    S, N, other, need, fps = _check(rig, style, hand, start, change); B = rig.data.bones
    if clip: motion.clip(rig, clip)
    _rest(rig, need)
    out = 1 if other == 'L' else -1                         # the side the scabbard hangs on
    H = {b: B[b].head_local.copy() for b in need}; T = {b: B[b].tail_local.copy() for b in need}; top = T['head'].z
    leg = B['thigh.L'].length + B['shin.L'].length; short = {}
    toe_off = S['stance']; low = {}
    stride = (S['front'] + S['back']) * leg / toe_off       # the ground passes under the planted foot at one speed all through

    def foot(u):
        """(ball of the foot, heel lifted by so many degrees) at phase u of this leg, 0 where it lands. y is behind the hip, z off the ground."""
        u %= 1
        if u <= toe_off: y = -S['front'] + (S['front'] + S['back']) * u / toe_off; z = 0.0
        else:
            a = {0: (-S['front'], 0), toe_off: (S['back'], 0), .48: (S['back'] + .08, .20), .62: (.28, .26), .76: (-.19, .14), .90: (-S['front'] - .06, .08)}
            v = _spline({k: Vector((p[0], p[1], 0)) for k, p in a.items()}, u); y, z = v.x, max(v.y, 0)
        return y * leg, z * leg, _spline({0: 4, .12: 18, .22: 40, toe_off: 58, .50: 84, .66: 66, .82: 32, .93: 2}, u)

    done = {}
    for i in range(N + 1):
        p = (i % N) / N; f = start + i; D = {'root': Quaternion()}; P = {'root': H['root'].copy()}; w = math.sin(2 * math.pi * p); c = math.cos(2 * math.pi * p)

        def child(b, q, par): D[b] = q; P[b] = P[par] + D[par] @ (H[b] - H[par])
        def end(b): return P[b] + D[b] @ (T[b] - H[b])

        # --- trunk. Phase 0: the left foot lands. It is lowest in the middle of a stance and highest in the middle of a flight, twice a cycle.
        drop = S['bob'] * math.cos(4 * math.pi * (p - .18)); yaw = 7 * c; roll = S['roll'] * w      # the weight goes over the planted foot
        D['hips'] = _turn(Z, -yaw) @ _turn(Y, -roll) @ _turn(X, S['lean'] * .45); P['hips'] = Vector((.010 * top * w, H['hips'].y, (S['hips'] - drop) * leg + T['shin.L'].z))
        child('spine', _turn(Z, -yaw + S['twist'] * .5 * c) @ _turn(X, S['lean'] * .75), 'hips')
        child('chest', _turn(Z, -yaw + S['twist'] * c) @ _turn(Y, roll * .4) @ _turn(X, S['lean']), 'spine')
        child('neck', _turn(X, S['lean'] * .55), 'chest'); child('head', _turn(X, S['lean'] * .15), 'neck')      # the eyes stay on the way ahead

        # --- legs: the ball of the foot is placed, then the ankle from it, then the knee
        for s, u in (('L', p), ('R', p + .5)):
            y, z, heel = foot(u); D['foot.' + s] = _turn(X, heel); rest_ball = H['toe.' + s]
            ball = Vector((rest_ball.x * .8, H['hips'].y + y, rest_ball.z + z)); ankle = ball - D['foot.' + s] @ (rest_ball - H['foot.' + s])
            P['thigh.' + s] = P['hips'] + D['hips'] @ (H['thigh.' + s] - H['hips'])
            l1, l2 = B['thigh.' + s].length, B['shin.' + s].length; fold = KNEE if u % 1 > toe_off else 180
            knee, at = _two(P['thigh.' + s], ankle, l1, l2, Vector((0, -1, .15)), fold)
            short['foot.' + s] = max(short.get('foot.' + s, 0), _over(P['thigh.' + s], ankle, l1, l2))
            D['thigh.' + s] = _aim(T['thigh.' + s] - H['thigh.' + s], knee - P['thigh.' + s]); D['shin.' + s] = _aim(T['shin.' + s] - H['shin.' + s], at - knee)
            P['shin.' + s], P['foot.' + s] = knee, at
            # the toes stay flat while the heel lifts, and follow the foot by and by once it has left the ground
            v = min(max((u % 1 - toe_off) / .16, 0), 1); bend = heel * (1 - .5 * v * v * (3 - 2 * v))
            child('toe.' + s, _turn(X, heel - min(max(bend, 0), 50)), 'foot.' + s)

        # --- the scabbard rides on the hips; its angle is chosen, its place is the belt
        belt = P['hips'] + D['hips'] @ (H['scabbard'] - H['hips']); lag = S['sway'] * math.cos(4 * math.pi * (p - .21))
        away = {'trail': (.22, .90, -.30), 'ready': (.10, .72, .69), 'travel': (.16, .93, -.30)}[style]
        sheath = _turn(X, lag * .5) @ Vector((away[0] * out, away[1], away[2])).normalized()
        if style == 'trail': belt += Vector((-out * .008 * top, .015 * top, 0))         # as close to the body as the thigh allows
        if style == 'ready': belt += Vector((0, -.045 * top, .01 * top))
        if style == 'travel': belt += Vector((out * .012 * top, 0, .008 * top))         # the hand on the scabbard stays clear of the rising thigh
        P['scabbard'] = belt; D['scabbard'] = _aim(T['scabbard'] - H['scabbard'], sheath)

        # --- arms
        for s in 'LR':
            child('clavicle.' + s, D['chest'].copy(), 'chest'); P['upper arm.' + s] = end('clavicle.' + s)
        grip = belt - sheath * .055 * top                   # the hilt lies in line with the scabbard, in front of its mouth
        chest = lambda x, y, z: P['chest'] + D['chest'] @ (Vector((x, y, z)) * top)
        def arm(s, wrist, elbow, palm):
            l1, l2 = B['upper arm.' + s].length, B['forearm.' + s].length; e, at = _two(P['upper arm.' + s], wrist, l1, l2, elbow)
            short['hand.' + s] = max(short.get('hand.' + s, 0), _over(P['upper arm.' + s], wrist, l1, l2))
            # The arm is aimed, then turned about its own length until the elbow folds towards the forearm.
            rest = (T['upper arm.' + s] - H['upper arm.' + s]).normalized(); aimed = _aim(rest, e - P['upper arm.' + s]); along = aimed @ rest
            D['upper arm.' + s] = Quaternion(along, joints._about(along, aimed @ joints._elbow_way(rest, -Y, Z), at - e)) @ aimed
            D['forearm.' + s] = _aim(T['forearm.' + s] - H['forearm.' + s], at - e)
            P['forearm.' + s], P['hand.' + s] = e, at; D['hand.' + s] = _aim(T['hand.' + s] - H['hand.' + s], palm if palm is not None else at - e)
        sw = -out                                           # the sword hand's side
        def pump(s, k, wide):                               # an arm that swings against the leg of its own side: forward and up across, back past the hip
            sx = 1 if s == 'L' else -1; g = .5 - .5 * k; v = Vector((sx * (.095 + .055 * g), -.200 + .300 * g, .020 - .165 * g))
            arm(s, chest(v.x * wide, v.y, v.z), _turn(X, S['lean'] - 16) @ Vector((sx * .35, .8, -.55)), None)      # the elbow points back and down from the chest, however far that leans
        swing = c if hand == 'R' else -c                    # the sword hand's own swing, 1 forward, -1 back: an arm is forward when the other side's foot lands
        if style == 'trail':                                # the sword arm is locked low behind the hip; the free hand is up in front and barely moves
            # the blade swings once a cycle: under the hand as the other side's foot lands, trailing out behind half a cycle later
            hm = 1 if hand == 'R' else -1                   # what sways does so in a mirror for a left hander
            offset = Vector((sw * (.150 + .004 * w * hm), .115 - .008 * swing, .075 + .006 * c * hm))
            wrist = P['hips'] + _turn(Z, (S['twist'] - 7) * c) @ offset * top                   # turns with the chest
            down = _turn(X, -S['sway'] * math.cos(2 * math.pi * (p - .05)) * (1 if hand == 'R' else -1)) @ Vector((sw * .36, .42, -.83)).normalized()
            arm(hand, wrist, Vector((sw * .6, .8, .1)), (down + (wrist - P['upper arm.' + hand]).normalized()).normalized())
            sx = out; arm(other, chest(sx * .085, -.165 + .012 * swing, .100 + .010 * c * hm), Vector((sx * .8, .3, -.6)), None)
            palm = P['hand.' + hand] + (D['hand.' + hand] @ (T['hand.' + hand] - H['hand.' + hand])) * .5
            P['sword'] = palm + down * (.055 * top); D['sword'] = _aim(T['sword'] - H['sword'], down)        # the hand is behind the guard, on the grip
        else:
            P['sword'], D['sword'] = belt.copy(), D['scabbard'].copy()
            hold = belt + sheath * .030 * top; n = B['hand.' + other].length * .5; over = Vector((out * .55, .35, .75)).normalized()
            arm(other, hold + over * n, Vector((out * .75, .7, 0)), -over)
            if style == 'ready':
                n = B['hand.' + hand].length * .5; back = Vector((sw * .85, .10, .35)).normalized()
                arm(hand, grip + back * n, Vector((sw * .9, .2, -.5)), -back)
            else: pump(hand, swing, 1.15)
        for b, what in (('sword', 'point of the sword'), ('scabbard', 'end of the scabbard')):
            low[what] = min(low.get(what, math.inf), (P[b] + D[b] @ (T[b] - H[b])).z)
        done[f] = ({b: q.copy() for b, q in D.items()}, {b: P[b].copy() for b in ('hips', 'sword', 'scabbard')})

    _key(rig, need[1:], done, H, start, N)
    sc = _scene(rig); sc.view_layers[0].update(); world = rig.matrix_world.to_3x3()
    ahead, up = (world @ Y).length, (world @ Z).length           # a scaled rig covers more ground with the same keys
    reach = max(short.values()) * up; notes = []; size = top * up
    if reach > .006 * size:
        worst = max(short, key=short.get)
        fix = 'Lower hips or shorten front and back; for a hand, build 5 heads or more, with shoulders and limbs near 1'
        notes.append(should(f'{worst} falls {reach * 1000:.0f} mm short of its place', fix))
    if leg < SHORT * top:
        seen = f'the legs are {leg / top:.0%} of the height, and these carries are made for {SHORT:.0%} or more (5 to 8 heads)'
        notes.append(should(seen, 'The scabbard and the hands can pass through the thighs: look at every frame, or use a taller build'))
    for what, z in low.items():
        if (z - H['root'].z) * up < .01 * size:
            under = 'under' if z < H['root'].z else 'off'
            notes.append(should(f'the {what} is {abs(z - H["root"].z) * up * 100:.0f} cm {under} the ground', 'Make a shorter blade (with_sword(length=)) or raise hips'))
    for s in 'LR':                                              # the joints are in order on every frame, and only the speed and the turn of the forearm tell
        most, at = _fastest([D['clavicle.' + s].inverted() @ D['upper arm.' + s] for D, _ in done.values()])
        if most * N > WHIP or most > JUMP: notes.append(should(f'upper arm.{s} whips: it turns {most:.0f} degrees from frame {start + at:g} to the next', 'Bring lean, twist and roll nearer to those of the style'))
        own = (T['forearm.' + s] - H['forearm.' + s]).normalized(); most, at = max((_about_itself(D['upper arm.' + s].inverted() @ D['forearm.' + s], own), -i) for i, (D, _) in enumerate(done.values()))
        if most > WRING: notes.append(should(f'forearm.{s} is wrung: it is turned {most:.0f} degrees about itself against the upper arm at frame {start - at:g}', f'Draw the arms hanging, 15 to 60 degrees off the body, or share the turn: motion.twist(rig, "forearm.{s}", of="forearm.{s}") after binding'))
    if 'frames' not in change and N > round(S['frames'] * fps / 24):
        seen = f'at {fps:g} frames a second the cycle is {N} frames, {N / fps:.2f} s instead of {S["frames"] / 24:.2f}'
        notes.append(note(seen, 'Fewer frames never show both feet in the air. Play it faster, or render at 18 frames a second or more'))
    there = _foreign(rig, need, start, start + N)
    if there:
        seen = f'the clip already has keys that move the root or scale a bone ({", ".join(there)}), and the run goes with them'
        notes.append(note(seen, 'Right for a run that is meant to travel or stretch; otherwise give run() a clip of its own'))
    finding.done(notes, rig.name, 'runs.run', quiet)
    return {'frames': N, 'speed': stride * ahead * fps / N, 'stride': stride * ahead, 'reach': reach, 'short': {k: v * up for k, v in short.items()}, 'notes': notes}


def _key(rig, bones, done, H, start, N):
    """World turns to each bone's own, as motion.pose does, as linear keys from start to start + N. An earlier run that overlaps this one is
    replaced: what it left outside the new frames goes. The clip remembers the runs by its slot, so a renamed rig loses nothing."""
    B = rig.data.bones; end = start + N; moved = ('hips', 'sword', 'scabbard')
    mine = {rig.pose.bones[b].path_from_id(k) for b in bones for k in ('rotation_quaternion', *(['location'] if b in moved else []))}
    ad = rig.animation_data; slot = f'runs {ad.action_slot.handle}' if ad and ad.action and ad.action_slot else None
    flat = list(ad.action.get(slot, [])) if slot else []; earlier = list(zip(flat[::2], flat[1::2]))
    old = [(a, z) for a, z in earlier if a < end and z > start]; kept = [r for r in earlier if r not in old]
    inside = lambda x, ranges: any(a - 1e-4 <= x <= z + 1e-4 for a, z in ranges)
    for c in motion.of(rig):
        if c.data_path not in mine: continue
        gone = [k for k in c.keyframe_points if inside(k.co[0], old) and not inside(k.co[0], [(start, end), *kept])]
        for k in reversed(gone): c.keyframe_points.remove(k)
    for b in bones:
        pb = rig.pose.bones[b]; rest = B[b].matrix_local.to_quaternion(); par = B[b].parent.name if B[b].parent else None; prev = None
        for f, (D, P) in done.items():
            q = rest.inverted() @ (D[par].inverted() if par else Quaternion()) @ D[b] @ rest
            if prev and q.dot(prev) < 0: q.negate()
            prev = q; pb.rotation_quaternion = q; pb.keyframe_insert('rotation_quaternion', frame=f)
            if b in P: pb.location = rest.inverted() @ (P[b] - H[b]); pb.keyframe_insert('location', frame=f)
    for c in motion.of(rig):
        if c.data_path not in mine: continue
        for k in c.keyframe_points:
            if start - 1e-4 <= k.co[0] <= end + 1e-4: k.interpolation = 'LINEAR'
        c.update()
    ad = rig.animation_data
    ad.action[f'runs {ad.action_slot.handle}'] = [float(x) for r in [*kept, (start, end)] for x in r]


def _short(q): a = math.degrees(q.angle) % 360; return min(a, 360 - a)


def _fastest(turns):
    """(degrees, which step) of the furthest turn from one of these to the next. The last is the first pose again, so the step over the join counts."""
    steps = [_short(a.rotation_difference(b)) for a, b in zip(turns, turns[1:])]; return max(steps), steps.index(max(steps))


def _about_itself(q, axis): return _short(Quaternion((q.w, *(axis * Vector((q.x, q.y, q.z)).dot(axis)))).normalized())


def _aim(a, b): return a.normalized().rotation_difference(b.normalized())
