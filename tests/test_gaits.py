"""blender-character-animation: the walk, jog and sprint computed from their tables (paces.py) hold on the kit's bodies, and gait_notes catches a clip that does not."""
SECONDS = 260
import atexit, contextlib, io, math, os, re, shutil, tempfile
from harness import case, expect, near, between, flagged, main, use, reset, metric
use('blender-modeling', 'blender-character-modeling', 'blender-character-animation')
import bpy
from mathutils import Vector, Quaternion
import figure as f, motion as m, paces, joints, gait

HEIGHTS = {'infant': .75, 'toddler': .86, 'young child': 1.1, 'older child': 1.28, 'preteen': 1.5, 'teenager': 1.7, 'adult': 1.7, 'middle age': 1.7, 'elder': 1.62}


KEPT = tempfile.mkdtemp(); atexit.register(shutil.rmtree, KEPT, True)


def figure(height=1.7, heads=7.5, fps=24, **kw):
    """A bound figure. Building and binding one takes some 15 s, so each is built once in a run and opened from its file after that."""
    path = os.path.join(KEPT, f'{height}_{heads}_{kw.get("age", "")}.blend'.replace(' ', '_'))
    if os.path.exists(path): bpy.ops.wm.open_mainfile(filepath=path)
    else:
        reset(); body = f.body(height, heads, **kw); rig = m.rig('rig', body.bones); m.bind_auto(body.mesh, rig); bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    bpy.context.scene.render.fps = fps
    return None, bpy.data.objects['rig']


def frame_of(rig, frame, bone):
    bpy.context.scene.frame_set(frame); return (rig.matrix_world @ rig.pose.bones[bone].head).copy()


def sound(rig, what):
    r = m.gait_notes(rig, quiet=True); bad = [x for x in r['notes'] if x.severity != 'note']; expect(not bad, f'{what}: {bad}')
    wrong = [x.seen for x in joints.check(rig, quiet=True) if x.severity != 'note']
    expect(not wrong, f'{what}: {wrong[:2]}'); return r


def leg_m(rig):
    F = paces._Stance(rig, None, 'gait'); return F.b.tall * F.real


def cycle(rig, speed=None):
    F = paces._Stance(rig, None, 'gait'); T = paces.PACES['walk']
    return paces.gait_cycle(F, 'walk', T, speed or T['speed'] * math.sqrt(F.b.tall * F.real / gait.LEG))[0]


# ------------------------------------------------------------------ the clip
@case('gait: a walk on the adult holds at 24, 30 and 60 frames a second, and says its speed and travel')
def _():
    for fps in (24, 30, 60):
        _, rig = figure(fps=fps); w = m.gait(rig, 'walk'); r = sound(rig, f'{fps} fps')
        near(w['speed'], 1.40 * math.sqrt(leg_m(rig) / gait.LEG), 1e-6, 'the speed'); near(w['travel'][w['end']], w['speed'] * w['seconds'], 1e-6, 'metres in one cycle')
        near(w['seconds'], w['frames'] / fps, 1e-9, 'seconds'); near(r['speed'], w['speed'], .02, 'the speed the checks read')
        metric(f'gait walk {fps} fps: change of the ankle speed across a landing, share of the speed', r['snap'], better='lower')


@case('gait: the planted foot goes back at exactly the speed of the ground')
def _():
    _, rig = figure(fps=60); w = m.gait(rig, 'walk'); n = w['frames']; flat = [i for i in range(1, n) if .12 <= i / n and (i + 1) / n <= .18]
    expect(len(flat) >= 2, f'{len(flat)} frames to read')
    for i in flat:
        step = frame_of(rig, w['start'] + i + 1, 'foot.L') - frame_of(rig, w['start'] + i, 'foot.L')
        near(step.y * 60, w['speed'], .01 * w['speed'], f'the standing ankle at frame {w["start"] + i}, metres a second (the figure faces -Y)')
        near(step.z, 0, 1e-4, 'and it stays at its height')


@case('gait: with travel the figure moves and the standing foot stays where it is')
def _():
    _, rig = figure(); w = m.gait(rig, 'walk', travel=True); r = sound(rig, 'travel'); n = w['frames']
    gone = frame_of(rig, w['end'], 'hips') - frame_of(rig, w['start'], 'hips')
    near(-gone.y, w['speed'] * w['seconds'], .005, 'metres the hips covered'); near(r['speed'], w['speed'], .02, 'speed read')
    a = frame_of(rig, w['start'] + math.ceil(.1 * n), 'foot.L'); b = frame_of(rig, w['start'] + int(.19 * n), 'foot.L'); near((a - b).length, 0, .005, 'the standing ankle, metres')


@case('gait: on twos holds the pose and leaves the travel on every frame')
def _():
    _, rig = figure(); w = m.gait(rig, 'walk', travel=True); m.on_twos(rig, 2, w['start'])
    y = [frame_of(rig, w['start'] + i, 'hips').y for i in range(8)]
    expect(all(y[i + 1] < y[i] - .01 for i in range(7)), f'the root stops and starts: {[round(v, 3) for v in y]}')
    a, b = (rig.pose.bones['thigh.L'], None)
    bpy.context.scene.frame_set(w['start'] + 2); q = a.rotation_quaternion.copy(); bpy.context.scene.frame_set(w['start'] + 3)
    near((a.rotation_quaternion - q).magnitude, 0, 1e-6, 'the thigh is held for two frames')


# ------------------------------------------------------------------ the swing
@case('gait: position, speed and acceleration of the ankle run on through contact and push-off')
def _():
    _, rig = figure(); C = cycle(rig); h = 1e-3
    for f0, what in ((0.0, 'contact'), (C.d, 'push-off')):
        side = []
        for way in (-1, 1):
            p = [C.foot('.L', f0 + way * h * i)[1] - Vector((0, 0, 0)) for i in (1e-3, 1, 2)]
            ahead = [(C.foot('.L', f0 + way * h * i)[1] - C.hip('.L', f0 + way * h * i)).dot(C.p.ahead) for i in (1e-3, 1, 2)]
            side.append((p[0], (p[1] - p[0]) * way / h, ahead))
        near((side[0][0] - side[1][0]).length, 0, 1e-4, f'position at {what}')
        near((side[0][1] - side[1][1]).length / C.stride, 0, .08, f'speed at {what}, strides a cycle')
    h, L = .002, 1 - C.d; fine = .0005; e = fine / L                       # the accelerations, of the ankle against its hip and of its height: the swing's side against the standing leg's
    for t0, way, f0, back, what in ((0, 1, C.d, -1, 'push-off'), (1, -1, 0.0, 1, 'contact')):
        stance = [C.seen('.L', f0 + back * h * i) for i in range(4)]
        swing = []
        for i in range(4):
            at = C.through('.L', t0 + way * e * i)[1]; swing.append(((at - C.hip('.L', C.d + (t0 + way * e * i) * L)).dot(C.p.ahead), at.z))
        second = lambda y, j, step: (2 * y[0][j] - 5 * y[1][j] + 4 * y[2][j] - y[3][j]) / step ** 2
        for j, name in ((0, 'ahead'), (1, 'height')):
            near(second(swing, j, fine), second(stance, j, h), .05 * abs(second(stance, j, h)) + 1.0, f'acceleration of the ankle\'s {name} at {what}')


@case('gait: the sole is never under the floor, and the knee never pops, on the adult and the chibi')
def _():
    _, rig = figure(1.0, 2.5, fps=60); m.gait(rig, 'jog'); near(m.gait_notes(rig, quiet=True)['sink'], 0, .012 * leg_m(rig), 'a 2.5 head chibi jogging: sole under the floor')
    for kw in ({}, dict(height=1.0, heads=3)):
        _, rig = figure(fps=60, **kw); w = m.gait(rig, 'walk'); r = m.gait_notes(rig, quiet=True)
        near(r['sink'], 0, .012 * leg_m(rig), f'{kw}: sole under the floor'); C = cycle(rig)
        knee = []
        for i in range(w['frames'] * 4):
            x = i / (w['frames'] * 4); far = (C.foot('.L', x)[1] - C.hip('.L', x)).length
            knee.append(math.degrees(math.acos(max(-1.0, min(1.0, (far ** 2 - C.l1 ** 2 - C.l2 ** 2) / (2 * C.l1 * C.l2))))))
        jump = max(abs(knee[i] - knee[i - 1]) for i in range(len(knee)))
        expect(jump < 6, f'{kw}: the knee turns {jump:.1f} degrees in a quarter of a frame')


@case('gait: the adult walks like a walk: the knee at contact, as the weight arrives and in the swing; the heel lands and the toes leave last')
def _():
    _, rig = figure(); C = cycle(rig)
    def knee(x):
        far = (C.foot('.L', x)[1] - C.hip('.L', x)).length; return math.degrees(math.acos(max(-1.0, min(1.0, (far ** 2 - C.l1 ** 2 - C.l2 ** 2) / (2 * C.l1 * C.l2)))))
    between(knee(0), 2, 14, 'knee at contact'); between(max(knee(i / 100) for i in range(8, 25)), 12, 35, 'knee as the weight arrives')
    between(max(knee(i / 100) for i in range(60, 100)), 55, 72, 'knee in the swing'); between(C.d, .58, .64, 'share of the cycle on the ground')
    between(C.pitch(0), 10, 30, 'toes up at the heel strike'); near(C.pitch(.15), 0, 1e-6, 'flat'); between(C.pitch(C.d), -80, -30, 'heel up at toe-off')


@case('gait: every age and the chibi walk, each at the speed of its own legs')
def _():
    speeds = {}
    for name, height in (*HEIGHTS.items(), ('chibi', 1.0)):
        _, rig = figure(height, 3) if name == 'chibi' else figure(height, None, age=name)
        w = m.gait(rig, 'walk'); sound(rig, name); speeds[name] = w['speed']
    expect(speeds['infant'] < speeds['young child'] < speeds['adult'] and speeds['chibi'] < speeds['older child'], f'{speeds}')


@case('gait: the jog and the sprint hold on the adult and the chibi, with a time in the air and no joint past what anyone can')
def _():
    for kw in ({}, dict(height=1.0, heads=3)):
        for pace, share in (('jog', (.33, .45)), ('sprint', (.17, .30))):
            _, rig = figure(fps=60, **kw); w = m.gait(rig, pace); r = m.gait_notes(rig, quiet=True)
            expect(not [x for x in r['notes'] if x.severity != 'note'], f'{kw} {pace}: {r["notes"]}'); between(w['stance'], *share, f'{kw} {pace}: share of the cycle a foot is down')
            wrong = [str(x) for x in joints.check(rig, quiet=True) if x.severity != 'note']
            expect(not wrong, f'{kw} {pace}: {wrong[:2]}')
            if not kw: near(w['speed'], {'jog': 3.0, 'sprint': 7.0}[pace] * math.sqrt(leg_m(rig) / gait.LEG), 1e-6, f'{pace} speed')


@case('gait: a landing seen on too few frames to judge is only noted')
def _():
    _, rig = figure(1.0, 3); kept = paces.LANDINGS; paces.LANDINGS = (.02,)                  # a landing made sharp on purpose
    try: w = quiet(m.gait, rig, 'sprint')[0]
    finally: paces.LANDINGS = kept
    r = m.gait_notes(rig, quiet=True); n = r['notes']; expect(r['snap'] > paces.SNAP, f'the planted snap is only {r["snap"]:.2f}')
    expect(w['frames'] < paces.FEW and not [x for x in n if x.severity != 'note'], f'{w["frames"]} frames: {n}')


# ------------------------------------------------------------------ speeds and refusals
@case('gait: a speed that is given is the speed of the clip, and one the pace or figure cannot do is refused in words')
def _():
    for v in (.6, 1.8):
        _, rig = figure(); w = m.gait(rig, 'walk', speed=v); near(w['speed'], v, 1e-9, 'speed'); near(sound(rig, f'{v} m/s')['speed'], v, .02, 'read')
    _, rig = figure()
    for kw, words in ((dict(speed=2.6), ('outside what this pace holds', 'jog')), (dict(speed=-1), ('over 0',)), (dict(table='hop'), ('no pace called',)), (dict(stride=2), ('no setting',))):
        try: m.gait(rig, **kw)
        except (ValueError, TypeError) as e: expect(all(w_ in str(e) for w_ in words), f'{kw}: {e}')
        else: raise AssertionError(f'{kw} was not refused')
    expect(not (rig.animation_data and rig.animation_data.action), 'a refused walk left keys')


# ------------------------------------------------------------------ the checks
def curves(rig, bone, what):
    return [c for c in m.of(rig) if c.data_path == f'pose.bones["{bone}"].{what}']


@case('gait_notes: a standing foot that moves against the ground is named')
def _():
    _, rig = figure(); m.gait(rig, 'walk'); rig.animation_data.action['ground'] *= 1.2
    n = m.gait_notes(rig, quiet=True)['notes']; expect(flagged(n, 'moves against the ground'), f'not named: {n}')


@case('gait_notes: a landing with a snap is named')
def _():
    _, rig = figure(); w = m.gait(rig, 'walk')
    for c in curves(rig, 'thigh.L', 'rotation_quaternion'):       # the frame after the heel lands, the thigh thrown forward by itself
        if c.array_index == 1:
            for k in c.keyframe_points:
                if abs(k.co.x - (w['start'] + 1)) < .5: k.co.y += .09
        c.update()
    n = m.gait_notes(rig, quiet=True)['notes']; expect(flagged(n, 'snaps as it lands'), f'not named: {n}')


@case('gait_notes: a sole under the floor and one over it are named')
def _():
    for by, words in ((-.04, 'under the floor'), (.05, 'hovers')):
        _, rig = figure(); m.gait(rig, 'walk')
        bone = next(p for p in rig.pose.bones if p.name == 'hips'); up = bone.bone.matrix_local.to_3x3().inverted() @ Vector((0, 0, by))
        for c in curves(rig, 'hips', 'location'):
            for k in c.keyframe_points: k.co.y += up[c.array_index]
            c.update()
        n = m.gait_notes(rig, quiet=True)['notes']; expect(flagged(n, words), f'not named: {n}')


@case('gait_notes: a loop that does not close is named')
def _():
    _, rig = figure(); w = m.gait(rig, 'walk')
    for c in curves(rig, 'chest', 'rotation_quaternion') or curves(rig, 'spine', 'rotation_quaternion'):
        for k in c.keyframe_points:
            if abs(k.co.x - w['end']) < .5: k.co.y += .06 if c.array_index == 1 else 0
        c.update()
    n = m.gait_notes(rig, quiet=True)['notes']; expect(flagged(n, 'at the join'), f'not named: {n}')


# ------------------------------------------------------------------ the finished bones
def read(rig, w, n=40):
    """What the keyed skeleton does at n even steps of one cycle (the figure faces -Y, its left is +X): angles in degrees, places in metres."""
    sc = bpy.context.scene; out = []
    P = lambda b: rig.matrix_world @ rig.pose.bones[b].head
    lean = lambda v: math.degrees(math.atan2(-v.y, v.z)); swing = lambda v: math.degrees(math.atan2(-v.y, -v.z))
    yaw = lambda a, b: math.degrees(math.atan2(-(P(a) - P(b)).y, (P(a) - P(b)).x))
    turn = lambda a, b: math.degrees((P(b) - P(a)).angle(rig.matrix_world @ rig.pose.bones[b].tail - P(b)))
    for i in range(n):
        x = w['start'] + i * w['frames'] / n; sc.frame_set(int(x), subframe=x % 1)
        head = rig.pose.bones['head']; up = (rig.matrix_world @ head.matrix).to_3x3() @ head.bone.matrix_local.to_3x3().inverted() @ Vector((0, 0, 1))
        front = (rig.matrix_world @ head.matrix).to_3x3() @ head.bone.matrix_local.to_3x3().inverted() @ Vector((0, -1, 0))
        r = {'head yaw': math.degrees(math.atan2(front.x, -front.y)), 'hip z.L': P('thigh.L').z, 'hip z.R': P('thigh.R').z, 'hips yaw': yaw('thigh.L', 'thigh.R'), 'chest yaw': yaw('upper arm.L', 'upper arm.R'), 'trunk': lean(P('head') - P('hips')), 'head': lean(up), 'hips x': P('hips').x, 'hips z': P('hips').z}
        for s_ in ('.L', '.R'):
            r['thigh' + s_] = swing(P('shin' + s_) - P('thigh' + s_)); r['arm' + s_] = swing(P('forearm' + s_) - P('upper arm' + s_)); r['elbow' + s_] = turn('upper arm' + s_, 'forearm' + s_)
            r['knee' + s_] = turn('thigh' + s_, 'shin' + s_); r['wrist' + s_] = turn('forearm' + s_, 'hand' + s_); r['foot x' + s_] = P('foot' + s_).x; r['hip x' + s_] = P('thigh' + s_).x
        out.append(r)
    return out


def wave(rows, key):
    """(size, when in the cycle it is most) of the part of a curve that goes once round in a cycle."""
    n = len(rows); c = sum(r[key] * math.cos(2 * math.pi * i / n) for i, r in enumerate(rows)) * 2 / n; s_ = sum(r[key] * math.sin(2 * math.pi * i / n) for i, r in enumerate(rows)) * 2 / n
    return math.hypot(c, s_), math.atan2(s_, c) / (2 * math.pi) % 1


def after(a, b): return (a - b + .5) % 1 - .5


@case('gait: the body over the legs of a walk: arms against the legs and in turn down the chain, trunk and head, sway, step width, wrists')
def _():
    _, rig = figure(fps=60); w = m.gait(rig, 'walk'); R = read(rig, w)
    for s_, other in (('.L', '.R'), ('.R', '.L')):
        late = after(wave(R, 'arm' + s_)[1], wave(R, 'thigh' + other)[1]); between(late, -.04, .12, f'the {s_} arm is furthest forward this share of a cycle after the other thigh')
        between(wave(R, 'elbow' + s_)[0], 6, 16, f'swing of the {s_} elbow'); between(after(wave(R, 'elbow' + s_)[1], wave(R, 'arm' + s_)[1]), .02, .08, f'the {s_} elbow follows its arm')
        expect(max(r['wrist' + s_] for r in R) < 30, f'the {s_} hand is bent {max(r["wrist" + s_] for r in R):.0f} degrees at the wrist')
    between(after(wave(R, 'chest yaw')[1], wave(R, 'hips yaw')[1] + .5), .02, .07, 'the shoulders turn against the hips, this much later')
    between(sum(r['trunk'] for r in R) / len(R), 1, 8, 'the trunk leans forward'); between(sum(r['head'] for r in R) / len(R), -6, 8, 'the head is level')
    at = R[int(.3 * len(R))]; expect(at['hips x'] > .01, f'on the left foot the hips are to the left: {at["hips x"]:.3f} m')
    wide = (at['foot x.L'] - R[int(.8 * len(R))]['foot x.R']) / (at['hip x.L'] - at['hip x.R']); between(wide, .3, .8, 'the feet pass this far apart, against the hip joints')
    between(max(r['thigh.L'] for r in R), 22, 42, 'the thigh comes this far forward'); between(min(r['thigh.L'] for r in R), -30, -12, 'and goes this far back')


@case('gait: the hips of a run are lowest on the foot and rise and fall in the air; no knee straightens and gives again before a landing')
def _():
    _, rig = figure(fps=60)
    for pace in ('walk', 'jog', 'sprint'):
        w = m.gait(rig, pace); R = read(rig, w, 200); d = w['stance']; z = lambda x: R[int(x * 200) % 200]['hips z']
        knee = [r['knee.L'] for r in R]; before = min(knee[165:]); expect(before > knee[0] - 5, f'{pace}: the knee goes to {before:.0f} degrees before it lands bent {knee[0]:.0f}')
        if pace == 'walk': continue
        mid, air = d / 2, (d + .5) / 2
        expect(z(mid) < z(0) and z(mid) < z(d) and z(air) > z(d) + .003 and z(air) > z(.5) + .002, f'{pace}: hips at contact, mid stance, toe-off, mid air, next contact {[round(z(x), 3) for x in (0, mid, d, air, .5)]}')
        between(max(knee), {'jog': 80, 'sprint': 105}[pace], 140, f'{pace}: the most the knee folds in the swing'); between(sum(r['trunk'] for r in R) / 200, 5, 22, f'{pace}: the trunk leans forward')


@case('gait: what comes back is true of the clip; change= and start= are kept; too few frames and a leg that falls short are said')
def _():
    _, rig = figure(); w = m.gait(rig, 'walk', start=25); near(w['stride'], w['speed'] * w['seconds'], 1e-9, 'stride')
    k = math.sqrt(leg_m(rig) / gait.LEG); near(w['holds'][0], .4 * k, 1e-6, 'slowest'); near(w['holds'][1], 2.0 * k, 1e-6, 'fastest')
    a = rig.animation_data.action; expect((a['from'], a['to']) == (25, 25 + w['frames']) and round(a.frame_range[0]) == 25, f'marks {a["from"]}, {a["to"]}')
    plain = read(rig, w, 8); w = m.gait(rig, 'walk', start=25, lean=(20, 0)); between(read(rig, w, 8)[0]['trunk'] - plain[0]['trunk'], 6, 20, 'lean=(20, 0) over the walk\'s own 3')
    bpy.context.scene.render.fps = 10
    try: m.gait(rig, 'sprint')
    except ValueError as e: expect('too few to show' in str(e), f'{e}')
    else: raise AssertionError('a sprint of fewer than 8 frames a cycle was keyed')
    bpy.context.scene.render.fps = 24; real = joints.Body.leg
    joints.Body.leg = lambda *a, **k_: (*real(*a, **k_)[:2], .03); said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said): m.gait(rig, 'jog')
    finally: joints.Body.leg = real
    expect('short of its place' in said.getvalue(), f'not said: {said.getvalue()[:200]}')


@case('gait: odd values, an uneven scale and the other walk\'s clip are refused in words')
def _():
    _, rig = figure()
    for kw, words in ((dict(table=dict(stance=0)), 'outside'), (dict(table=dict(stance=None)), 'not a number'), (dict(lean=5), 'not 2 numbers'), (dict(table=None), 'no pace'), (dict(speed=True), 'over 0'), (dict(start=10.5), 'whole frame')):
        try: m.gait(rig, **kw)
        except ValueError as e: expect(words in str(e), f'{kw}: {e}')
        else: raise AssertionError(f'{kw} was not refused')
    rig.scale = (1, 1.4, 1.4); bpy.context.view_layer.update()
    try: m.gait(rig)
    except ValueError as e: expect('one scale' in str(e), f'{e}')
    else: raise AssertionError('an uneven scale was not refused')
    rig.scale = (1, 1, 1); bpy.context.view_layer.update()
    for first, second in ((gait.walk, m.gait), (m.gait, gait.walk)):
        _, rig = figure(); first(rig)
        try: second(rig)
        except ValueError as e: expect('works another way' in str(e), f'{e}')
        else: raise AssertionError('one walk wrote over the other')


@case('gait_notes: a sound clip that says nothing of its feet is not taken apart, and a stepped one is told what stepping costs')
def _():
    _, rig = figure(); gait.walk(rig, travel=True); sound_ = m.gait_notes(rig, quiet=True)['notes']; expect(not [x for x in sound_ if x.severity != 'note'], f'the older walk: {sound_}')
    _, rig = figure(fps=30); w = m.gait(rig, 'walk', travel=True); a = rig.animation_data.action
    for k_ in [k_ for k_ in a.keys() if k_ != 'clip']: del a[k_]
    n = m.gait_notes(rig, w['start'], w['end'], quiet=True)['notes']; expect(not [x for x in n if x.severity != 'note'], f'the same walk without its marks: {n}')
    _, rig = figure(); w = m.gait(rig, 'walk', travel=True); m.on_twos(rig, 2, w['start'])
    n = m.gait_notes(rig, quiet=True)['notes']; expect(flagged(n, 'cost of stepping') and not [x for x in n if x.severity != 'note'], f'{n}')



# ------------------------------------------------------------------ every speed, every figure
TALL = dict(limbs=.8, shoulders=.9); STOCKY = dict(limbs=1.3, hips=1.2, shoulders=1.15)
HARD = (   # (figure, frames a second, pace, metres a second): where a joint, a landing or a refusal went wrong before
    ((1.7, 7.5), 24, 'jog', 'top'), ((1.7, 7.5), 60, 'jog', 'top'), ((1.7, 7.5), 60, 'sprint', 'bottom'), ((1.0, 3), 60, 'sprint', 'top'), ((1.0, 3), 60, 'sprint', 5.14),
    ((None, None), 24, 'jog', 4.08), ((None, None), 24, 'sprint', 6.37), ((None, None), 24, 'sprint', None), ((1.0, 3), 24, 'sprint', None))


def built(who, fps):
    return figure(1.7, None, fps=fps, age=6)[1] if who == (None, None) else figure(*who, fps=fps)[1]


def taken(rig, pace):
    F = paces._Stance(rig, None, 'gait'); return paces._holds(F, dict(paces.PACES[pace]))


def quiet(fn, *a, **k):
    said = io.StringIO()
    with contextlib.redirect_stdout(said): out = fn(*a, **k)
    return out, said.getvalue()


@case('gait: at the ends of what a pace holds, and at the speeds that went wrong before, the feet hold and no joint goes past what anyone can')
def _():
    for who, fps, pace, v in HARD:
        rig = built(who, fps)
        if v in ('top', 'bottom'): v = taken(rig, pace)[-1][1] if v == 'top' else taken(rig, pace)[0][0]
        quiet(m.gait, rig, pace, speed=v); sound(rig, f'{who} {fps} fps {pace} {v}')


@case('gait: an adult has no speed between its slowest walk and fastest sprint that no pace takes')
def _():
    rig = built((1.7, 7.5), 24); walk, jog, sprint = (taken(rig, p) for p in ('walk', 'jog', 'sprint'))
    expect(len(jog) == 1 and len(sprint) == 1 and jog[0][0] <= walk[-1][1] + .02 and sprint[0][0] <= jog[-1][1], f'walk {walk}, jog {jog}, sprint {sprint}')


@case('gait: every speed a refusal names is taken when it is called again')
def _():
    for who, fps, pace, v in (((1.7, 7.5), 60, 'jog', 9.0), ((1.7, 7.5), 24, 'sprint', 1.0), ((None, None), 24, 'jog', 3.9999), ((None, None), 60, 'jog', 20.0), ((1.0, 2.5), 24, 'walk', 5.0)):
        rig = built(who, fps)
        try: quiet(m.gait, rig, pace, speed=v)
        except ValueError as e: words = str(e)
        else: continue
        named = [(p, float(x)) for p, span in [(pace, words.split('from ')[1].split(' m/s')[0])] for x in re.findall(r'\d+\.\d+', span)]
        named += [(p, float(x)) for p, a, b in re.findall(r'(walk|jog|sprint) \(([\d.]+) to ([\d.]+)\)', words) for x in (a, b)]
        expect(named, words)
        for p, x in named:
            try: quiet(m.gait, rig, p, speed=x)
            except ValueError as e: raise AssertionError(f'{who} {fps} fps: {words[:120]} ... and {p} at {x} is then refused: {e}')


@case('gait: a run says that an exported file loses the half frames, and they are keyed; under 3 heads the paces say they are not sound')
def _():
    rig = built((1.7, 7.5), 24); w, said = quiet(m.gait, rig, 'sprint'); expect('whole frames only' in said and 'not sound' not in said, said)
    keys = [k.co[0] for c in m.of(rig) for k in c.keyframe_points]; expect(any(abs(x % 1 - .5) < 1e-3 for x in keys), 'no key on a half frame')
    rig = built((1.0, 2.5), 24); w, said = quiet(m.gait, rig, 'walk'); expect('not sound' in said, said)
    rig = built((.9, 2.0), 24); quiet(m.gait, rig, 'walk'); o = gait.walk_notes(rig, quiet=True)['stance']; between(o['.L'], .55, .70, 'what walk_notes reads as the stance of a 2 head walk')


@case('gait: stepped and made again, the clip is on ones again; held on the spot, its sliding and hovering are only noted')
def _():
    rig = built((None, None), 24); quiet(m.gait, rig, 'jog'); m.on_twos(rig, 2)
    n = m.gait_notes(rig, quiet=True)['notes']; expect(flagged(n, 'cost of stepping') and not [x for x in n if x.severity != 'note'], f'{n}')
    _, said = quiet(m.gait, rig, 'jog'); expect(not [1 for c in m.of(rig) for mod in c.modifiers if mod.type == 'STEPPED'], 'still on twos')
    expect('To start it afresh' not in said, f'made again, it says: {said[:200]}'); sound(rig, 'made again')


@case('gait: the knee does not snap straight as the toes leave')
def _():
    rig = built((1.7, 7.5), 60)
    for pace in ('walk', 'jog', 'sprint'):
        w, _ = quiet(m.gait, rig, pace); R = read(rig, w, 200); a = int(w['stance'] * 200)
        off = R[a]['knee.L']; low = min(r['knee.L'] for r in R[a:a + 16]); expect(low > off - 6, f'{pace}: {off:.0f} degrees as the toes leave, then {low:.0f}')


@case('gait: values that make no sense are refused in words, and the walk table given as your own is the walk')
def _():
    rig = built((None, None), 24)
    for kw in (dict(knee_swing=(.99, 60)), dict(knee_swing=(0, 60)), dict(thigh=(0, 23)), dict(name=5), dict(elbow=(400, 0)), dict(toe=-5), dict(travel='no')):
        try: quiet(m.gait, rig, **kw)
        except ValueError as e: expect('Nothing was keyed' in str(e), f'{kw}: {e}')
        else: raise AssertionError(f'{kw} was not refused')
    w, _ = quiet(m.gait, rig, 'walk'); a = [frame_of(rig, i, 'foot.L') for i in range(1, w['end'])]
    quiet(m.gait, rig, dict(paces.PACES['walk']), name='own'); far = max((frame_of(rig, i + 1, 'foot.L') - x).length for i, x in enumerate(a)); near(far, 0, 1e-4, 'the same table, the same walk')
    try: quiet(m.gait, rig, 'walk', most=15)
    except ValueError as e: expect('knee would bend' in str(e), f'{e}')
    else: raise AssertionError('a standing knee past its most was not refused')


@case('gait: the swinging leg goes round and its hip is drawn up; slow walks land close; the knee folds more when faster; short legs are not hurried past a third of a second')
def _():
    rig = built((1.7, 7.5), 60); w, _ = quiet(m.gait, rig, 'walk'); R = read(rig, w, 40)
    mid = R[int(40 * (w['stance'] + 1) / 2) % 40]; expect(abs(mid['foot x.L']) > abs(R[0]['foot x.L']) + .005, f'the swinging ankle goes round: {mid["foot x.L"]:.3f} against {R[0]["foot x.L"]:.3f} m')
    flat, _ = quiet(m.gait, rig, 'walk', hike=0.0); other = read(rig, flat, 40)[int(40 * (w['stance'] + 1) / 2) % 40]
    up = (mid['hip z.L'] - mid['hip z.R']) - (other['hip z.L'] - other['hip z.R']); expect(up > .004, f'the swinging hip is drawn up by {up:.4f} m over a walk without it')
    slow, _ = quiet(m.gait, rig, 'walk', speed=.45); between(min(r['thigh.L'] for r in read(rig, slow, 40)), -5, 10, 'how far back the thigh of a slow walk goes: it lands close and trails')
    knees = []
    for v in (2.2, 4.4):
        w, _ = quiet(m.gait, rig, 'jog', speed=v); knees.append(max(r['knee.L'] for r in read(rig, w, 40)))
    expect(knees[1] > knees[0] + 31, f'the knee folds {knees[0]:.0f} at 2.2 m/s and {knees[1]:.0f} at 4.4')
    rig = built((1.0, 3), 60); w, _ = quiet(m.gait, rig, 'sprint', speed=5.0); expect(w['seconds'] >= .32, f'a cycle of {w["seconds"]:.2f} s')
    w, _ = quiet(m.gait, rig, 'sprint', speed=taken(rig, 'sprint')[-1][1]); back = min(r['thigh.L'] for r in read(rig, w, 40)); expect(back > -30, f'the fastest sprint of 3 heads throws the leg {back:.0f} degrees back')
    rig = built((1.7, 7.5), 60); w, _ = quiet(m.gait, rig, 'jog', speed=4.5); R = read(rig, w, 40); back = min(r['thigh.L'] for r in R); expect(back > -39, f'a fast jog lands ahead enough to trail no further than a hip goes: {back:.0f} degrees')


@case('gait: in a jog and a sprint the chest and head stay steady and the bent arms swing against the legs')
def _():
    rig = built((1.7, 7.5), 60)
    for pace in ('jog', 'sprint'):
        w, _ = quiet(m.gait, rig, pace); R = read(rig, w, 40); span = lambda k: max(r[k] for r in R) - min(r[k] for r in R)
        expect(span('trunk') < 8 and span('head') < 8 and span('chest yaw') < 30 and span('head yaw') < 9, f'{pace}: trunk {span("trunk"):.0f}, head {span("head"):.0f}, chest turn {span("chest yaw"):.0f}, head turn {span("head yaw"):.0f} degrees')
        for s_, other in (('.L', '.R'), ('.R', '.L')):
            between(after(wave(R, 'arm' + s_)[1], wave(R, 'thigh' + other)[1]), -.08, {'jog': .18, 'sprint': .29}[pace], f'{pace}: the {s_} arm is furthest forward after the other thigh')
            between(sum(r['elbow' + s_] for r in R) / 40, 70, 120, f'{pace}: the bend of the {s_} elbow'); between(2 * wave(R, 'arm' + s_)[0], {'jog': 40, 'sprint': 80}[pace], 140, f'{pace}: the swing of the {s_} arm')


@case('gait: a figure that is scaled travels the metres it says, gait_notes leaves the scene where it was, and an unmarked walk is not judged as it lands')
def _():
    _, rig = figure(); rig.scale = (2, 2, 2); bpy.context.view_layer.update(); w, _ = quiet(m.gait, rig, 'walk', travel=True)
    a = frame_of(rig, w['start'], 'hips'); b = frame_of(rig, w['end'], 'hips'); near(-(b - a).y, w['travel'][w['end']], .01, 'metres a figure scaled by 2 covers')
    near(w['travel'][w['end']], w['speed'] * w['seconds'], 1e-6, 'and the metres it says')
    near(rig.animation_data.action['covered'][-1], w['travel'][w['end']], 1e-6, 'and the metres the clip notes, which on_twos reads')
    bpy.context.scene.frame_set(5, subframe=.25); m.gait_notes(rig, quiet=True); expect((bpy.context.scene.frame_current, round(bpy.context.scene.frame_subframe, 2)) == (5, .25), f'the scene is left on frame {bpy.context.scene.frame_current}')
    act = rig.animation_data.action
    for k_ in [k_ for k_ in act.keys() if k_ != 'clip']: del act[k_]
    n = m.gait_notes(rig, w['start'], w['end'], quiet=True); expect(n['drift'] < .012, f'an unmarked walk with travel drifts {n["drift"]:.3f} m')
    _, rig = figure(fps=60); rig.scale = (2, 2, 2); bpy.context.view_layer.update(); w, _ = quiet(m.gait, rig, 'jog', travel=True); act = rig.animation_data.action
    for k_ in [k_ for k_ in act.keys() if k_ != 'clip']: del act[k_]
    n = m.gait_notes(rig, w['start'], w['end'], quiet=True); expect(n['drift'] < .002, f'an unmarked jog drifts {n["drift"]:.4f} m: its landings are read as standing')


def bare(height, heads):
    """The kit's bones with no skin: its soles are then read off the bones, and the legs count as a little shorter."""
    reset(); return m.rig('rig', f.body(height, heads).bones)


@case('gait: no speed inside a range a pace names gives more than a note: both ends and 93 % at 24, 30, 50 and 60 frames a second')
def _():
    for who in ((1.7, 7.5), (.9, 3.4)):
        for fps in (24, 30, 50, 60):
            for pace in ('walk', 'jog', 'sprint'):
                rig = bare(*who); bpy.context.scene.render.fps = fps; lo, hi = taken(rig, pace)[-1]
                for v in (lo, round(lo + .93 * (hi - lo), 3), hi):
                    quiet(m.gait, rig, pace, speed=v); sound(rig, f'{who} without a skin, {fps} fps, {pace} at {v}')
    rig = bare(1.0, 3); bpy.context.scene.render.fps = 30; v = taken(rig, 'walk')[0][0]                       # the slowest walk of a chibi, where a lift let go at once jerks the ankle
    quiet(m.gait, rig, 'walk', speed=v); sound(rig, f'3 heads without a skin, 30 fps, walk at {v}')


if __name__ == '__main__': main()
