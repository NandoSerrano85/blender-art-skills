"""blender-character-animation: the walk, jog and sprint computed from their tables (paces.py) hold on the kit's bodies, and gait_notes catches a clip that does not."""
SECONDS = 280
import math
from harness import case, expect, near, between, flagged, main, use, reset, metric
use('blender-modeling', 'blender-character-modeling', 'blender-character-animation')
import bpy
from mathutils import Vector, Quaternion
import figure as f, motion as m, paces, joints, gait

HEIGHTS = {'infant': .75, 'toddler': .86, 'young child': 1.1, 'older child': 1.28, 'preteen': 1.5, 'teenager': 1.7, 'adult': 1.7, 'middle age': 1.7, 'elder': 1.62}


def figure(height=1.7, heads=7.5, fps=24, **kw):
    reset(); body = f.body(height, heads, **kw); rig = m.rig('rig', body.bones); m.bind_auto(body.mesh, rig); bpy.context.scene.render.fps = fps
    return body, rig


def frame_of(rig, frame, bone):
    bpy.context.scene.frame_set(frame); return (rig.matrix_world @ rig.pose.bones[bone].head).copy()


def sound(rig, what):
    r = m.gait_notes(rig, quiet=True); bad = [x for x in r['notes'] if x.severity != 'note']; expect(not bad, f'{what}: {bad}')
    wrong = [str(x) for x in joints.check(rig, quiet=True) if 'note' != getattr(x, 'level', 'note')]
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
    curves, h, L = C.swings['.L'][0], .002, 1 - C.d                  # the accelerations, read off the curves of the swing and off the standing leg
    for t0, way, f0, back, what in ((0, 1, C.d, -1, 'push-off'), (1, -1, 0.0, 1, 'contact')):
        stance = [C.seen('.L', f0 + back * h * i) for i in range(3)]
        for j, name in ((0, 'ahead'), (1, 'high'), (2, 'pitch')):
            swing = [curves[name](t0 + way * 1e-5 * i) for i in (0, 1, 2)]      # a short step: the curve turns fast just after it leaves
            got = (swing[0] - 2 * swing[1] + swing[2]) / 1e-5 ** 2 / L ** 2; want = (stance[0][j] - 2 * stance[1][j] + stance[2][j]) / h ** 2
            near(got, want, .03 * abs(want) + (25 if name == 'pitch' else .3), f'acceleration of {name} at {what}')


@case('gait: the sole is never under the floor, and the knee never pops, on the adult and the chibi')
def _():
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
    between(knee(0), 2, 12, 'knee at contact'); between(max(knee(i / 100) for i in range(8, 25)), 12, 35, 'knee as the weight arrives')
    between(max(knee(i / 100) for i in range(60, 100)), 55, 80, 'knee in the swing'); between(C.d, .58, .64, 'share of the cycle on the ground')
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
        for pace, share in (('jog', (.33, .45)), ('sprint', (.20, .30))):
            _, rig = figure(fps=60, **kw); w = m.gait(rig, pace); r = m.gait_notes(rig, quiet=True)
            expect(not [x for x in r['notes'] if x.severity != 'note'], f'{kw} {pace}: {r["notes"]}'); between(w['stance'], *share, f'{kw} {pace}: share of the cycle a foot is down')
            wrong = [str(x) for x in joints.check(rig, quiet=True) if x.severity != 'note']
            expect(not wrong, f'{kw} {pace}: {wrong[:2]}')
            if not kw: near(w['speed'], {'jog': 3.0, 'sprint': 7.0}[pace] * math.sqrt(leg_m(rig) / gait.LEG), 1e-6, f'{pace} speed')


@case('gait: a landing seen on too few frames to judge is only noted')
def _():
    _, rig = figure(1.0, 3); w = m.gait(rig, 'sprint'); n = m.gait_notes(rig, quiet=True)['notes']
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


if __name__ == '__main__': main()
