"""fourlegs: the skeleton of a four-legged animal, its walk and its trot, and the checks on them. Everything is read from the finished bones and
skin in the scene, not from the settings that made them.
"""
SECONDS = 150
import copy, math
from harness import case, expect, near, between, flagged, metric, main, use
use('blender-modeling', 'blender-character-animation')
import bpy
from mathutils import Vector, Euler
import motion as m, fourlegs as four, joints, rig_check as rc
import four_animals as A
from four_animals import dog, horse

PAIRS = four.PAIRS


def made(build=dog, fps=24, **kw):
    sc = bpy.context.scene; sc.render.fps = fps; sc.render.fps_base = 1
    body, points = build(); rig = four.fit(body, points=points, quiet=True); four.bind(body, rig)
    return body, rig


def head(rig, n): return rig.matrix_world @ rig.pose.bones[n].head
def tail_(rig, n): return rig.matrix_world @ rig.pose.bones[n].tail


def sole(body, rig, pair):
    """The index of the lowest, foremost skin point of a foot: it must stay put while the foot stands."""
    n = four._info(rig, 't')['legs'][pair]['bones'][-1]; g = body.vertex_groups[n].index; P = body.data.vertices
    own = [v for v in P if any(x.group == g and x.weight > .99 for x in v.groups)]
    low = min(v.co.z for v in own)
    return min((v for v in own if v.co.z < low + .005), key=lambda v: (v.co.y, v.co.x)).index


def film(body, rig, got):
    """Per frame of one cycle, the first again at the end: where the skin point at each sole is in the world."""
    sc = bpy.context.scene; idx = {p: sole(body, rig, p) for p in PAIRS}; out = []
    for f in range(got['start'], got['start'] + got['frames'] + 1):
        sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); ev = body.evaluated_get(dg); me = ev.to_mesh()
        out.append({p: body.matrix_world @ me.vertices[i].co.copy() for p, i in idx.items()}); ev.to_mesh_clear()
    return out


def stands(F, pair, tall):
    """The frames (of the cycle) in which this sole is down: within a hundredth of the hip height of its lowest."""
    z = [f[pair].z for f in F[:-1]]; low = min(z)
    return [v < low + .004 * tall for v in z]


def landing(S):
    starts = [i for i in range(len(S)) if S[i] and not S[i - 1]]
    expect(len(starts) == 1, f'a foot lands {len(starts)} times in one cycle: {"".join("x" if s else "." for s in S)}')
    return starts[0]


def height(rig): return (head(rig, 'thigh.L').z - min(tail_(rig, n).z for n in (four._info(rig, 't')['legs'][p]['bones'][-1] for p in PAIRS)))


# ------------------------------------------------------------------ the skeleton
@case('fit: bones named in mirror pairs, the middle ones on the middle line, knee forward, elbow and hock back, on toes and on hoofs')
def _():
    for build, stance in ((dog, 'paw'), (horse, 'hoof')):
        body, points = build(); rig = four.fit(body, points=points, quiet=True); B = rig.data.bones
        for n in B.keys():
            if n.endswith('.L'): 
                o = B[n[:-1] + 'R']; a, b = B[n].head_local, o.head_local
                expect((Vector((-a.x, a.y, a.z)) - b).length < 1e-5, f'{n} and its pair are not mirror images')
        for n in ('root', 'hips', 'spine', 'chest', 'neck', 'head', 'tail.1', 'tail.2', 'tail.3'):
            expect(abs(B[n].head_local.x) < 1e-6 and abs(B[n].tail_local.x) < 1e-6, f'{n} is off the middle line')
        expect(B['head'].tail_local.y < B['hips'].head_local.y and B['tail.3'].tail_local.y > B['hips'].head_local.y, 'head or tail at the wrong end')
        expect(B['shoulder.L'].parent.name == 'chest' and B['upper_arm.L'].parent.name == 'shoulder.L' and B['thigh.L'].parent.name == 'hips', 'parents')
        want = ('front_toe.L' if stance == 'paw' else 'front_hoof.L', 'hind_toe.L' if stance == 'paw' else 'hind_hoof.L')
        expect(all(n in B for n in want), f'no bones {want}')
        def bends(a, b):                     # how far the lower bone turns from the upper, forward of it being positive
            u, v = B[a].tail_local - B[a].head_local, B[b].tail_local - B[b].head_local
            return math.degrees(math.atan2(u.y * v.z - u.z * v.y, u.y * v.y + u.z * v.z))
        elbow, knee, hock = bends('upper_arm.L', 'forearm.L'), bends('thigh.L', 'shin.L'), bends('shin.L', 'hindfoot.L')
        expect(elbow < -12 and knee > 11 and hock < -11, f'{stance}: elbow {elbow:.0f}, knee {knee:.0f}, hock {hock:.0f}: the elbow and hock point back and the knee forward, bent as drawn')
        # the skin follows: every sole point is on one bone, and the kit's own check finds nothing
        four.bind(body, rig)
        expect(not rc.check(rig, quiet=True), f'{rc.check(rig, quiet=True)}')


@case('fit: takes points= without a mesh, a missing right leg is the left one mirrored')
def _():
    body, points = dog(); given = {k: dict(v) if hasattr(v, 'keys') else list(v) for k, v in body['joints'].items()}; given.update(points)
    for k in ('front.R', 'hind.R'): del given[k]
    rig = four.fit(points=given, name='q', quiet=True)
    expect('thigh.R' in rig.data.bones and (Vector((-1, 1, 1)) * rig.data.bones['thigh.L'].head_local - rig.data.bones['thigh.R'].head_local).length < 1e-5, 'the right leg is not the mirror')


@case('fit: refuses in words what it cannot fit')
def _():
    body, points = dog(); J = {k: ({n: list(p) for n, p in v.items()}) for k, v in body['joints'].items()}; J.update(points)
    def refuses(change, *words, mesh=None):
        given = copy.deepcopy(J); change(given)
        try: four.fit(mesh, points=given, quiet=True)
        except ValueError as e: expect(all(w in str(e) for w in words), f'says {e}, not {words}'); return
        raise AssertionError(f'fitted, although it should refuse with {words}')
    def knee_back(g): p = g['hind.L']['knee']; p[1] = p[1] + .12
    def gone(g): del g['hind.L']['hock']
    def flipped(g):
        for k, v in g.items():
            for n in (v if isinstance(v, dict) else range(len(v))): v[n] = [v[n][0], -v[n][1], v[n][2]]
    refuses(knee_back, 'wrong way'); refuses(gone, 'lacks', 'hock'); refuses(lambda g: g.pop('neck'), 'no neck'); refuses(flipped, 'faces +Y')
    refuses(lambda g: g.update({'mid.L': {}, 'hind.M': {}}), 'two pairs')
    body.scale = (1, 2, 1); refuses(lambda g: None, 'scaled unevenly', mesh=body)


# ------------------------------------------------------------------ the gaits, read from the skin
ORDER = {'walk': {'hind.L': 0, 'front.L': .25, 'hind.R': .5, 'front.R': .75}, 'trot': {'hind.L': 0, 'front.R': 0, 'hind.R': .5, 'front.L': .5}}


def gait_holds(body, rig, got, kind, travel=False):
    F = film(body, rig, got); n = got['frames']; tall = height(rig)
    act = bpy.data.actions[got['clip']]; near(act['speed'], got['stride'] * bpy.context.scene.render.fps / n, 1e-4 * act['speed'], f'{kind}: the speed an engine is told, against a stride a cycle')
    S = {p: stands(F, p, tall) for p in PAIRS}; land = {p: landing(S[p]) for p in PAIRS}
    for p in PAIRS:
        off = ((land[p] - land['hind.L']) / n - ORDER[kind][p] + .5) % 1 - .5
        expect(abs(off) <= max(.6 / n, .045), f'{kind}: {p} lands {off:+.3f} of a cycle from where it should')
        between(sum(S[p]) / n, *((.55, .72) if kind == 'walk' else (.2, .5)), f'{kind}: share of the cycle the {p} sole is down')
        runs = [(i + k) % n for k in range(1, n) for i in [land[p]] if all(S[p][(i + j) % n] for j in range(k + 1))]
        use_ = [i for i in runs][:-1] if len(runs) > 2 else runs          # the frame of leaving is not asked
        want = 0.0 if travel else got['speed'] / bpy.context.scene.render.fps
        for i in use_:
            if i + 1 > n or (i - 1) % n not in [land[p], *runs]: continue
            moved = F[i + 1 if i + 1 <= n else 1][p].y - F[i][p].y if (i + 1) % n in use_ else None
            if moved is not None: near(moved, want, .002 * tall, f'{kind}: the standing {p} sole moved over one frame')
    for p in PAIRS:
        expect(min(f[p].z for f in F) > min(F[land[p]][p].z, 0) - .03 * tall, f'{kind}: the {p} sole goes under the floor')
    if not travel:
        for p in PAIRS: expect((F[0][p] - F[-1][p]).length < 1e-4 * tall, f'{kind}: the loop does not close at {p}')
    return F, S, land


@case('walk and trot: the feet land in order, stand their share, go back at the ground\'s speed and close the loop, on toes and hoofs')
def _():
    for build in (dog, horse):
        for kind in ('walk', 'trot'):
            reset_scene(); body, rig = made(build, fps=60 if kind == 'walk' else 24); got = four.gait(rig, kind)
            F, S, land = gait_holds(body, rig, got, kind)
            if kind == 'walk':                     # the hind foot comes down about where the fore foot of its side stood
                tall = height(rig)
                for side in 'LR':
                    a = F[land[f'front.{side}']][f'front.{side}'].y; b = F[land[f'hind.{side}']][f'hind.{side}'].y
                    back = got['stride'] * ((land[f'hind.{side}'] - land[f'front.{side}']) % got['frames']) / got['frames']
                    expect(abs(b - (a + back)) < .2 * tall, f'{side}: the hind foot lands {abs(b - a - back) / tall:.2f} hip heights from the fore print')
            if build is dog: metric(f'{kind} frames of a small dog at 24', got['frames'])


def reset_scene():
    from harness import reset; reset()


@case('trot: at 24, 30 and 60 frames a second, on odd and even cycle lengths, every half has a frame with all four soles off the floor, the trunk high there')
def _():
    lengths = set()
    for build in (dog, horse):
        for fps in (24, 30, 60):
            for faster in (.93, 1.0, 1.07):
                reset_scene(); body, rig = made(build, fps=fps); speed = four.gait(rig, 'trot')['speed'] * faster; got = four.gait(rig, 'trot', speed=speed)
                F = film(body, rig, got); n = got['frames']; tall = height(rig); floor = min(f[p].z for f in F for p in PAIRS); what = f'{build.__name__} at {fps}, {n} frames'
                lengths.add(n % 2)
                down = [[f[p].z < floor + .008 * tall for p in PAIRS] for f in F[:-1]]
                air = [i for i in range(n) if not any(down[i])]
                first = [i for i in air if i < n / 2]; expect(first and len(first) < len(air), f'{what}: no frame in the air in one half of the cycle: {air}')
                for k, p in enumerate(PAIRS): between(sum(d[k] for d in down) / n, .2, .48, f'{what}: share of the cycle the {p} sole is down')
                z = []
                for i in range(n):
                    bpy.context.scene.frame_set(got['start'] + i); z.append(head(rig, 'hips').z)
                expect(min(z[i] for i in air) > sum(z) / n, f'{what}: the hips are not high in the air')
    expect(lengths == {0, 1}, f'cycle lengths tried: odd and even are wanted, got {lengths}')


@case('the belly and the neck stay with the trunk: a leg turned alone moves none of their skin, and plain automatic weights are named')
def _():
    body, points = horse(); rig = four.fit(body, points=points, quiet=True); m.bind_auto(body, rig)
    n = four.notes(rig, mesh=body, quiet=True); expect(flagged(n, 'front legs', 'belly'), f'{n}')
    reset_scene(); body, rig = made(horse); B = rig.data.bones
    tall = height(rig); elbow, knee = B['forearm.L'].head_local, B['shin.L'].head_local
    belly = [v.index for v in body.data.vertices if elbow.y + .18 * tall < v.co.y < knee.y - .28 * tall]
    expect(len(belly) > 4, f'{len(belly)} points of belly looked at')
    def where():
        dg = bpy.context.evaluated_depsgraph_get(); dg.update(); ev = body.evaluated_get(dg); me = ev.to_mesh(); P = [me.vertices[i].co.copy() for i in belly]; ev.to_mesh_clear(); return P
    still = where()
    from mathutils import Quaternion
    for name in ('upper_arm.L', 'shoulder.L', 'upper_arm.R', 'shoulder.R'):
        pb = rig.pose.bones[name]; pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = Quaternion((1, 0, 0), .6)
    moved = max((a - b).length for a, b in zip(still, where()))
    expect(moved < .01 * tall, f'the front legs pull the belly by {moved:.3g}')
    expect(not [x for x in four.notes(rig, mesh=body, quiet=True) if 'points of' in x], 'fourlegs.bind is faulted')
    for name in ('upper_arm.L', 'shoulder.L', 'upper_arm.R', 'shoulder.R'): rig.pose.bones[name].rotation_quaternion = (1, 0, 0, 0)
    for name in ('thigh.L', 'thigh.R'):
        pb = rig.pose.bones[name]; pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = Quaternion((1, 0, 0), .6)
    moved = max((a - b).length for a, b in zip(still, where()))
    expect(moved < .01 * tall, f'the hind legs pull the middle of the belly by {moved / tall:.3f} of the height of the hips')


@case('walk: a figure moved, turned and scaled walks the same, at 24, 30 and 60 frames a second: object scales of 0.01 and 100, and real sizes far from a dog\'s')
def _():
    # (scale of the points, scale of the object, frames a second, speed): the first two are a dog of the same size written in other units
    for points_by, object_by, fps, speed in ((100, .01, 30, None), (.01, 100, 60, None), (1, 30, 24, None), (1, .05, 60, .15)):
        reset_scene(); sc = bpy.context.scene; sc.render.fps = fps
        body, points = dog()
        for v in body.data.vertices: v.co *= points_by
        J = {k: ({n: [c * points_by for c in p] for n, p in v.items()} if hasattr(v, 'keys') else [[c * points_by for c in p] for p in v]) for k, v in body['joints'].items()}
        J.update({k: [[c * points_by for c in p] for p in v] for k, v in points.items()}); body['joints'] = J
        body.scale = (object_by,) * 3; body.location = (3, -2, 1); body.rotation_euler = Euler((0, 0, math.radians(90))); bpy.context.view_layer.update()
        rig = four.fit(body, quiet=True); four.bind(body, rig); got = four.gait(rig, 'walk', speed=speed)
        size = points_by * object_by; what = f'{size:g} times a dog at {fps}'
        near(got['stride'] / size, .5268, .01, f'{what}: stride for its size')
        near(got['frames'] / fps, got['stride'] / (speed or math.sqrt(.15 * 9.81 * .405 * size)), .03 * got['stride'] / (speed or math.sqrt(.15 * 9.81 * .405 * size)) + .6 / fps, f'{what}: seconds a cycle')
        # read in the animal's own frame: turn the world back
        F = film(body, rig, got); at = body.matrix_world.translation.copy(); back = body.matrix_world.to_quaternion().inverted()
        F = [{p: back @ (v - at) for p, v in f.items()} for f in F]
        tall = .405 * size; n = got['frames']
        for p in PAIRS:
            S = stands(F, p, tall); i = landing(S)
            k = 1
            while S[(i + k + 1) % n]: k += 1
            trim = max(1, n // 16)                               # a foot that is just landing or leaving is low but does not stand yet, or no more
            for j in range(trim, k - trim): near(F[(i + j + 1) % n][p].y - F[(i + j) % n][p].y, got['speed'] / fps, .002 * tall, f'{what}: the standing {p} sole moved in one frame')
            expect((F[0][p] - F[-1][p]).length < 1e-3 * tall, f'{what}: the loop does not close')
        notes = four.notes(rig, mesh=body, quiet=True); expect(not notes, f'{what}: {notes}')


@case('travel=True walks off: the body goes a stride ahead in a cycle and a standing foot stays where it is')
def _():
    body, rig = made(); got = four.gait(rig, 'walk', travel=True); sc = bpy.context.scene
    sc.frame_set(got['start']); a = head(rig, 'hips').y; sc.frame_set(got['start'] + got['frames']); b = head(rig, 'hips').y
    near(b - a, -got['stride'], 1e-4, 'how far the hips went in one cycle')
    F = film(body, rig, got); tall = height(rig); n = got['frames']
    for p in PAIRS:
        z = [f[p].z for f in F[:-1]]; S = [v < min(z) + .004 * tall for v in z]; i = landing(S); k = 1
        while S[(i + k + 1) % n] and i + k + 1 < n: k += 1
        for j in range(1, k - 1):
            if i + j + 1 < n: near(F[i + j + 1][p].y - F[i + j][p].y, 0, .002 * tall, f'the standing {p} sole moved while the body walked past')
    notes = four.notes(rig, mesh=body, quiet=True); expect(not notes, f'{notes}')


@case('back, neck, head and tail move with the step, the neck and tail late, and the joints stay in range')
def _():
    for kind in ('walk', 'trot'):
        reset_scene(); body, rig = made(horse); got = four.gait(rig, kind); sc = bpy.context.scene; tall = height(rig); S = {}
        for f in range(got['start'], got['start'] + got['frames'] + 1):
            sc.frame_set(f); pb = rig.pose.bones
            q = [pb[n].matrix.to_quaternion() @ rig.data.bones[n].matrix_local.to_quaternion().inverted() for n in ('chest', 'neck')]
            S.setdefault('nod', []).append(math.degrees(q[1].to_euler().x))
            for n, v in (('hips', head(rig, 'hips').z), ('shoulders', tail_(rig, 'chest').z), ('nose', tail_(rig, 'head').z - tail_(rig, 'chest').z),
                         ('tail', tail_(rig, 'tail.3').x), ('tailz', tail_(rig, 'tail.3').z - head(rig, 'tail.1').z),
                         ('back', math.degrees(math.atan2(tail_(rig, 'chest').z - head(rig, 'hips').z, head(rig, 'hips').y - tail_(rig, 'chest').y)))):
                S.setdefault(n, []).append(v)
        move = {n: max(v) - min(v) for n, v in S.items()}
        between(move['hips'] / tall, .02, .12, f'{kind}: rise and fall of the hips'); between(move['shoulders'] / tall, .01, .12, f'{kind}: rise and fall of the shoulders')
        between(move['back'], *((.3, 8) if kind == 'walk' else (0, 3)), f'{kind}: rocking of the back in degrees'); expect(move['nose'] > .01 * tall, f'{kind}: the head does not nod')
        expect(move['nod'] > (6 if kind == 'walk' else 2.5), f'{kind}: the neck turns {move["nod"]:.1f} degrees in a cycle')
        expect(move['tail'] > .01 * tall and move['tailz'] > .005 * tall, f'{kind}: the tail does not swing and rise')
        for n, v in S.items(): expect(abs(v[0] - v[-1]) < 1e-4 * tall + .02 * (n == 'back'), f'{kind}: {n} does not close the loop')
        res = joints.check(rig, got['start'], got['start'] + got['frames'], quiet=True); expect(not res, f'{kind}: {res}')
        notes = four.notes(rig, mesh=body, quiet=True); expect(not notes, f'{kind}: {notes}')


@case('a clip of the same name made elsewhere or changed by hand is not overwritten; a second gait leaves the first')
def _():
    body, rig = made(); w = four.gait(rig, 'walk'); t = four.gait(rig, 'trot')
    expect({a.name for a in m._clips(rig)} == {'walk', 'trot'}, f'clips {[a.name for a in m._clips(rig)]}')
    four.gait(rig, 'walk')                                       # its own, unchanged: made again
    def curve(name): act = bpy.data.actions[name]; return [c for l in act.layers for s in l.strips for b in s.channelbags for c in b.fcurves][0]
    k = curve('walk').keyframe_points[2]; k.co.y += .3
    try: four.gait(rig, 'walk'); raise AssertionError('wrote over a clip changed by hand')
    except ValueError as e: expect('changed by hand' in str(e), f'{e}')
    near(curve('walk').keyframe_points[2].co.y, k.co.y, 1e-9, 'the hand edit')
    act = m.clip(rig, 'canter'); m.pose(rig, 'neck', {1: (0, 0, 0), 5: (10, 0, 0)})
    try: four.gait(rig, 'walk', name='canter'); raise AssertionError('wrote over a clip of another maker')
    except ValueError as e: expect('not made by fourlegs' in str(e), f'{e}')


@case('gait refuses what it cannot key: an unknown gait, too few frames, a constraint, a stride out of reach')
def _():
    body, rig = made()
    def refuses(words, **kw):
        try: four.gait(rig, **kw)
        except ValueError as e: expect(words in str(e), f'says {e}'); return
        raise AssertionError(f'gait({kw}) did not refuse')
    refuses('not built yet', kind='gallop'); refuses('too few', speed=20.0); refuses('cannot reach', stride=3.0)
    rig.pose.bones['head'].constraints.new('COPY_ROTATION'); refuses('constraints')


# ------------------------------------------------------------------ the checks
def keyed_walk():
    body, rig = made(); got = four.gait(rig, 'walk'); return body, rig, got


def turn(rig, name, frames, degrees):
    """Turn a keyed bone about the side axis on these frames, as a hand would."""
    from mathutils import Quaternion
    pb = rig.pose.bones[name]; rest = rig.data.bones[name].matrix_local.to_quaternion(); sc = bpy.context.scene
    for f in frames:
        sc.frame_set(f); extra = rest.inverted() @ Quaternion((1, 0, 0), math.radians(degrees)) @ rest
        pb.rotation_quaternion = pb.rotation_quaternion @ extra; pb.keyframe_insert('rotation_quaternion', frame=f)


@case('notes and joints.check name a joint bent the wrong way, and say nothing of a sound clip')
def _():
    body, rig, got = keyed_walk(); every = range(got['start'], got['start'] + got['frames'] + 1)
    expect(not four.notes(rig, mesh=body, quiet=True) and not joints.check(rig, 1, every[-1], quiet=True), 'a sound walk is faulted')
    turn(rig, 'shin.L', [5, 6], -130)
    n = four.notes(rig, quiet=True); expect(flagged(n, 'knee', 'wrong way'), f'{n}')
    expect(any(x.severity == 'must fix' for x in n), 'not a must fix')
    c = joints.check(rig, 1, every[-1], quiet=True); expect(flagged(c, 'knee'), f'joints.check: {c}')


@case('a hoof has no measured ranges: a joint folding the wrong way is a should fix there, a range passed only a note that says measured on dogs')
def _():
    body, rig = made(horse); got = four.gait(rig, 'walk'); end = got['start'] + got['frames']
    turn(rig, 'shin.L', [5, 6], -160)
    for found in (four.notes(rig, quiet=True), joints.check(rig, 1, end, quiet=True)):
        expect(flagged(found, 'knee', 'wrong way'), f'{found}'); expect(all(x.severity != 'must fix' for x in found if 'knee' in x), f'a hoof is faulted as surely as a dog: {found}')
    reset_scene(); body, rig = made(horse); got = four.gait(rig, 'walk'); turn(rig, 'shin.L', [5, 6], 120)      # folded far, the right way
    c = [x for x in joints.check(rig, 1, end, quiet=True) if 'knee' in x]
    expect(c and all(x.severity == 'note' for x in c) and flagged(c, 'measured on dogs'), f'{c}')


@case('notes name a sliding foot, feet in the wrong order, and an elbow drawn high in the chest')
def _():
    body, rig, got = keyed_walk(); turn(rig, 'thigh.L', [1, 2, 3, 4], 6)
    n = four.notes(rig, quiet=True); expect(flagged(n, 'slides') or flagged(n, 'lands'), f'slide: {n}')
    reset_scene(); body, rig = made(); four.gait(rig, 'trot')
    n = four.notes(rig, kind='walk', quiet=True); expect(flagged(n, 'do not land'), f'order: {n}')
    reset_scene(); body, rig = made(); four.gait(rig, 'walk')
    n = four.notes(rig, kind='trot', quiet=True); expect(flagged(n, 'every foot off the ground'), f'air: {n}')
    reset_scene(); body, points = dog(); J = {k: dict(v) if hasattr(v, 'keys') else list(v) for k, v in body['joints'].items()}
    for side in 'LR':
        p = list(J[f'front.{side}']['elbow']); p[2] += .14; J[f'front.{side}'] = dict(J[f'front.{side}']); J[f'front.{side}']['elbow'] = p
    body['joints'] = J; rig = four.fit(body, points=points, quiet=True)
    n = four.notes(rig, mesh=body, quiet=True); expect(flagged(n, 'elbow', 'inside the chest'), f'elbow: {n}')


@case('the ranges of four legs are used for a four-legged rig only: a person is not measured by them, nor an animal by a person\'s')
def _():
    body, rig, got = keyed_walk()
    m.pose(rig, 'neck', {1: (0, 0, 0)}); bent = four.angles(rig)
    # the human table would fault the knee of a standing dog at once; the animal's does not, and motion.pose does not refuse by it
    expect(not joints.check(rig, 1, got['start'] + got['frames'], quiet=True), 'a walking dog is outside a dog\'s ranges')
    act = m.clip(rig, 'sit'); m.pose(rig, 'shin.L', {1: (150, 0, 0)}); bpy.context.scene.frame_set(1)
    c = joints.check(rig, 1, 1, quiet=True); expect(c and all('people' not in x for x in c), f'{c}')
    person = m.rig('person', {'hips': ((0, 0, 1), (0, 0, 1.2), None), 'thigh.L': ((.1, 0, 1), (.1, 0, .55), 'hips'), 'shin.L': ((.1, 0, .55), (.1, 0, .1), 'thigh.L')})
    expect(joints._who(person)[1] != joints._who(rig)[1], 'the same reason for a person and an animal')
    expect('four-legged' in str(joints._who(rig)[1]), f'{joints._who(rig)}')


# ------------------------------------------------------------------ nine animals: what two of them did not show
def posed(body):
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); ev = body.evaluated_get(dg); me = ev.to_mesh(); P = [body.matrix_world @ v.co for v in me.vertices]; ev.to_mesh_clear(); return P


def series(body, rig, got, skin=True):
    """Every frame of one cycle: the angles of the joints, and how low the skin goes."""
    S, low = {}, []
    for f in range(got['start'], got['start'] + got['frames'] + 1):
        bpy.context.scene.frame_set(f)
        for k, a in four.angles(rig).items(): S.setdefault(k, []).append(a)
        if skin: low.append(min(p.z for p in posed(body)))
    return S, low


@case('nine animals walk and trot: no skin under the floor, no point on a leg of the other side or on five bones, and the checks say nothing')
def _():
    for build in A.ALL:
        for kind in ('walk', 'trot'):
            reset_scene(); body, rig = made(build, fps=30); got = four.gait(rig, kind); info = four._info(rig, 't'); tall = info['tall']; what = f'{build.__name__} {kind}'
            names = {g.index: g.name for g in body.vertex_groups}
            for v in body.data.vertices:
                on = [(names[g.group], g.weight) for g in v.groups]
                expect(len(on) <= 4 and abs(sum(w for _, w in on) - 1) < 1e-3, f'{what}: a point follows {len(on)} bones with weights summing to {sum(w for _, w in on):.3f}')
                if abs(v.co.x) > .02 * tall: expect(not [n for n, w in on if n.endswith('.R' if v.co.x > 0 else '.L') and w > .1], f'{what}: a point at x={v.co.x:.2f} follows {on}')
            _, low = series(body, rig, got)
            expect(min(low) - info['floor'] > -.02 * tall, f'{what}: the skin goes {(info["floor"] - min(low)) * 100:.1f} cm under the floor')
            found = four.notes(rig, mesh=body, quiet=True); expect(not found, f'{what}: {found}')
            res = joints.check(rig, got['start'], got['start'] + got['frames'], quiet=True); expect(not [x for x in res if x.severity != 'note'], f'{what}: {res}')


@case('no joint snaps: at 24, 30 and 60 frames a second the elbow is bent under the shoulder and never straight, and no joint jumps in one frame')
def _():
    worst = 0
    for build in (dog, horse, A.dachshund, A.bear, A.pig):
        for kind in ('walk', 'trot'):
            for fps in (24, 30, 60):
                reset_scene(); body, rig = made(build, fps=fps); got = four.gait(rig, kind); n = got['frames']; S, _ = series(body, rig, got, skin=False); what = f'{build.__name__} {kind} at {fps}'
                swing = n * (1 - got['duty'])
                for (joint, side), v in S.items():
                    jump = max(abs(v[i + 1] - v[i]) for i in range(n)); bound = 320 if joint == 'elbow' else 470
                    expect(jump * swing <= bound, f'{what}: the {joint}{side} turns {jump:.0f} degrees in one frame of a swing of {swing:.0f}')
                    if joint == 'elbow': worst = max(worst, jump * swing)
                el = S['elbow', '.L']; expect(max(el) <= 168, f'{what}: the elbow opens to {max(el):.0f}')
                mid = int(round((ORDER[kind]['front.L'] + got['duty'] / 2) * n)) % n
                between(el[mid], 108, 160, f'{what}: the elbow as the foot passes under the shoulder')
    metric('elbow: most turn in a frame times frames of the swing', worst, better='lower')


@case('wrist and hock fold in the swing, the blade turns and slides, the long foot bone follows the leg, and the shoulders rise a little before the hips')
def _():
    reset_scene(); body, rig = made(horse, fps=30); got = four.gait(rig, 'walk'); n = got['frames']; S, _ = series(body, rig, got, skin=False); tall = height(rig)
    expect(min(S['wrist', '.L']) < 100, f'the wrist folds no further than {min(S["wrist", ".L"]):.0f}'); expect(min(S['hock', '.L']) < 106, f'the hock folds no further than {min(S["hock", ".L"]):.0f}')
    turned, slid, long, z = [], [], [], {'front': [], 'hind': []}
    for f in range(1, n + 1):
        bpy.context.scene.frame_set(f)
        u = tail_(rig, 'shoulder.L') - head(rig, 'shoulder.L'); turned.append(math.degrees(math.atan2(u.y, -u.z)))
        v = head(rig, 'shoulder.L') - rig.matrix_world @ (rig.pose.bones['chest'].matrix @ rig.data.bones['chest'].matrix_local.inverted() @ rig.data.bones['shoulder.L'].head_local); slid.append(v.length)
        w = tail_(rig, 'forefoot.L') - head(rig, 'forefoot.L'); long.append(math.degrees(math.atan2(w.y, -w.z)))
        z['front'].append(tail_(rig, 'chest').z); z['hind'].append(head(rig, 'hips').z)
    expect(max(turned) - min(turned) > 17, f'the shoulder blade turns {max(turned) - min(turned):.0f} degrees'); expect(max(slid) - min(slid) > .02 * tall, f'the blade slides {(max(slid) - min(slid)) * 100:.1f} cm')
    expect(max(long) - min(long) > 55, f'the long foot bone of the front leg swings {max(long) - min(long):.0f} degrees')
    def peak(v): return max(range(n // 2), key=lambda i: v[i] + v[i + n // 2]) / n                     # the phase of the twice-a-cycle rise
    lag = (peak(z['hind']) - peak(z['front'])) % .5
    between(lag, .04, .22, 'how long after the shoulders the hips are highest, in cycles')


@case('the trunk shifts toward the standing side, the free hip hangs and the back bends; with 0 it does not, and the soles stay put either way')
def _():
    seen = {}
    for kw in ({}, {'sway': 0, 'drop': 0, 'flex': 0}):
        reset_scene(); body, rig = made(horse, fps=30); got = four.gait(rig, 'walk', **kw); n = got['frames']; tall = height(rig); F = film(body, rig, got); V = {}
        for f in range(1, n + 1):
            bpy.context.scene.frame_set(f)
            for k, v in (('hips', head(rig, 'hips').x), ('shoulders', tail_(rig, 'chest').x), ('hip', head(rig, 'thigh.L').z - head(rig, 'thigh.R').z),
                         ('back', math.degrees(rig.pose.bones['hips'].matrix.to_quaternion().rotation_difference(rig.data.bones['hips'].matrix_local.to_quaternion()).angle
                                               - rig.pose.bones['chest'].matrix.to_quaternion().rotation_difference(rig.data.bones['chest'].matrix_local.to_quaternion()).angle))):
                V.setdefault(k, []).append(v)
        for p in PAIRS:
            S = stands(F, p, tall); i = landing(S); k = 1
            while S[(i + k + 1) % n]: k += 1
            x = [F[(i + j) % n][p].x for j in range(1, k - 1)]; expect(max(x) - min(x) < .002 * tall, f'{kw}: the standing {p} sole moves {(max(x) - min(x)) * 1000:.0f} mm sideways')
        seen[bool(kw)] = {k: max(v) - min(v) for k, v in V.items()}
        if not kw:                                                      # the left hind leg stands alone a quarter before the middle of the right one's swing
            i = int(round(.3 * n)); expect(V['hips'][i] > .005 * tall and V['hip'][i] > .005 * tall, f'at .3 of the cycle the hips are at x={V["hips"][i]:.3f} and the left hip {V["hip"][i]:.3f} above the right')
    for k, least in (('hips', .02), ('shoulders', .02), ('hip', .005)): expect(seen[False][k] > least * 1.23 and seen[True][k] < .002, f'{k}: {seen[False][k]:.3f} with, {seen[True][k]:.3f} without')


@case('a walking foot stands its share in whole frames and does not skim the floor as it goes forward')
def _():
    for build in (dog, horse, A.elephant):
        reset_scene(); body, rig = made(build, fps=30); got = four.gait(rig, 'walk'); n = got['frames']; tall = height(rig); F = film(body, rig, got); floor = min(f[p].z for f in F for p in PAIRS)
        for p in PAIRS:
            low = [f[p].z < floor + .008 * tall for f in F[:-1]]
            between(sum(low) / n, .52, .68, f'{build.__name__}: share of the walk the {p} sole is on the floor')


@case('a small animal is not refused: its default pace goes slower, into eight frames; a neck or a tail given the other way round is turned')
def _():
    reset_scene(); body, rig = made(A.dachshund, fps=12); got = four.gait(rig, 'trot'); near(got['frames'], 8, 0, 'frames of the cycle')
    reset_scene(); body, points = A.cat(); rig = four.fit(body, points=points, quiet=True); want = {n: rig.data.bones[n].head_local.copy() for n in ('neck', 'head', 'tail.1', 'tail.3')}
    reset_scene(); body, points = A.cat(); J = {k: dict(v) if hasattr(v, 'keys') else list(v) for k, v in body['joints'].items()}
    rig = four.fit(body, points={'tail': points['tail'][::-1], 'neck': [J['neck'][k] for k in sorted(J['neck'])][::-1]}, quiet=True)
    for n, at in want.items(): expect((rig.data.bones[n].head_local - at).length < 1e-4, f'{n} starts somewhere else when the list is given the other way round')


@case('fit and joints.check say in words what they cannot take: uneven soles, points off the mesh, a leg as a list, a renamed bone')
def _():
    body, points = dog(); J = {k: ({n: list(p) for n, p in v.items()}) for k, v in body['joints'].items()}; J.update(points)
    def refuses(change, words, mesh=None):
        given = copy.deepcopy(J); change(given)
        try: four.fit(mesh, points=given, quiet=True)
        except ValueError as e: expect(words in str(e), f'says {e}'); return
        raise AssertionError(f'fitted, although it should refuse with {words}')
    def lifted(g): g['front.L']['sole'][2] += .0212
    def away(g): g['front.L']['elbow'][1] -= 2; g['front.L']['wrist'][1] -= 2
    refuses(lifted, 'not level'); refuses(away, 'outside', mesh=body); refuses(lambda g: g.update({'front.L': [[0, 0, 0]]}), 'dictionary')
    reset_scene(); body, rig = made(); four.gait(rig, 'walk'); rig.data.bones['thigh.L'].name = 'leg'
    found = joints.check(rig, quiet=True); expect(flagged(found, 'thigh.L'), f'{found}')


def keyed(build=dog, kind='walk', fps=24):
    reset_scene(); body, rig = made(build, fps=fps); got = four.gait(rig, kind); return body, rig, got, got['start'] + got['frames']


def slide_hips(rig, frames, by):
    """Move the keyed hips along the body on these frames."""
    pb = rig.pose.bones['hips']; rest = rig.data.bones['hips'].matrix_local.to_quaternion()
    for f in frames:
        bpy.context.scene.frame_set(f); pb.location = pb.location + rest.inverted() @ Vector(by); pb.keyframe_insert('location', frame=f)


@case('notes name each fault of a gait: a sunk foot, a foot that lands twice, too little or too much ground, a broken loop, a still trunk, 2 cm of slide on a horse')
def _():
    body, rig, got, end = keyed(); slide_hips(rig, [5, 6], (0, 0, -.05)); n = four.notes(rig, quiet=True); expect(flagged(n, 'under the floor'), f'sunk: {n}')
    body, rig, got, end = keyed(horse, fps=30); S = film(body, rig, got); tall = height(rig); down = stands(S, 'hind.L', tall); i = landing(down) + 5
    turn(rig, 'shin.L', [got['start'] + i % got['frames']], 40); n = four.notes(rig, mesh=body, quiet=True); expect(flagged(n, 'lands 2 times'), f'twice: {n}')
    body, rig, got, end = keyed(kind='trot'); n = four.notes(rig, kind='walk', quiet=True); expect(flagged(n, 'each foot stands', 'walk'), f'short: {n}')
    body, rig, got, end = keyed(fps=60); n = four.notes(rig, kind='trot', quiet=True); expect(flagged(n, 'each foot stands', 'trot'), f'long: {n}')
    body, rig, got, end = keyed(); turn(rig, 'neck', [end], 25); n = four.notes(rig, quiet=True); expect(flagged(n, 'does not close', 'neck'), f'loop: {n}')
    body, rig, got, end = keyed()
    for name in ('hips', 'spine', 'chest', 'neck', 'head'):
        for f in range(1, end + 1): rig.pose.bones[name].rotation_quaternion = (1, 0, 0, 0); rig.pose.bones[name].keyframe_insert('rotation_quaternion', frame=f)
    for f in range(1, end + 1): rig.pose.bones['hips'].location = (0, 0, 0); rig.pose.bones['hips'].keyframe_insert('location', frame=f)
    n = four.notes(rig, quiet=True); expect(flagged(n, 'do not rise and fall'), f'still: {n}')
    body, rig, got, end = keyed(horse, fps=30); S = film(body, rig, got); i = landing(stands(S, 'hind.L', height(rig))); span = int(got['duty'] * got['frames'])
    for k in range(span): slide_hips(rig, [got['start'] + (i + k) % got['frames']], (0, .03 * k / span, 0))
    n = four.notes(rig, mesh=body, quiet=True); expect(flagged(n, 'slides'), f'3 cm on a horse: {n}')


@case('notes and joints.check: a wrong-way joint on toes is a must fix in both, past a mean a note, far past it a must fix, meant= makes it a note, a bone out of its plane is named, and the scene stays on its frame')
def _():
    body, rig, got, end = keyed(); turn(rig, 'shin.L', [5, 6], -130); bpy.context.scene.frame_set(3)
    for found in (four.notes(rig, quiet=True), joints.check(rig, 1, end, quiet=True)):
        expect([x for x in found if 'knee' in x and x.severity == 'must fix'], f'{found}'); expect(bpy.context.scene.frame_current == 3, 'the scene is left on another frame')
    said = [x for x in joints.check(rig, 1, end, meant=('shin.L',), quiet=True) if 'knee' in x]; expect(said and all(x.severity == 'note' for x in said), f'meant=: {said}')
    for degrees, severity in ((3, 'note'), (40, 'must fix')):
        body, rig, got, end = keyed(); info = four._info(rig, 't'); bpy.context.scene.frame_set(1); now = four.angles(rig)['elbow', '.L']
        turn(rig, 'forearm.L', [1], -(174 + degrees - now) if True else 0); bpy.context.scene.frame_set(1); a = four.angles(rig)['elbow', '.L']
        if abs(a - 174 - degrees) > 1: turn(rig, 'forearm.L', [1], 2 * (174 + degrees - now)); bpy.context.scene.frame_set(1); a = four.angles(rig)['elbow', '.L']
        near(a, 174 + degrees, 1.5, 'the elbow as posed'); found = [x for x in joints.check(rig, 1, 1, quiet=True) if 'elbow on the left' in x]
        expect(found and found[0].severity == severity, f'an elbow at {a:.0f}: {found}')
    body, rig, got, end = keyed(); from mathutils import Quaternion
    pb = rig.pose.bones['forearm.L']; bpy.context.scene.frame_set(1); rest = rig.data.bones['forearm.L'].matrix_local.to_quaternion()
    pb.rotation_quaternion = pb.rotation_quaternion @ (rest.inverted() @ Quaternion((0, 1, 0), .7) @ rest); pb.keyframe_insert('rotation_quaternion', frame=1)
    found = joints.check(rig, 1, 1, quiet=True); expect(flagged(found, 'side plane'), f'{found}')


@case('notes name an elbow hung far under the chest and skin on a leg of the other side; a narrow deer and an elephant raise no such note; a pose on a bone the gait does not key is cleared')
def _():
    body, points = dog(); J = {k: dict(v) if hasattr(v, 'keys') else list(v) for k, v in body['joints'].items()}
    for side in 'LR': J[f'front.{side}'] = dict(J[f'front.{side}']); p = list(J[f'front.{side}']['elbow']); p[2] -= .08; J[f'front.{side}']['elbow'] = p
    body['joints'] = J; rig = four.fit(body, points=points, quiet=True); n = four.notes(rig, mesh=body, quiet=True); expect(flagged(n, 'elbow', 'under the chest'), f'{n}')
    reset_scene(); body, rig = made(A.deer); i = next(v.index for v in body.data.vertices if v.co.x > .05 and v.co.z < .2)
    for g in list(body.data.vertices[i].groups): body.vertex_groups[g.group].remove([i])
    body.vertex_groups['front_hoof.R'].add([i], 1, 'REPLACE'); n = four.notes(rig, mesh=body, quiet=True); expect(flagged(n, 'other side'), f'{n}')
    real = m.bind_auto
    def crossed(mesh, rig_, **kw):                      # automatic weights that reach the leg of the other side
        real(mesh, rig_, **kw)
        for v in mesh.data.vertices:
            if v.co.x > .05 and v.co.z < .25: mesh.vertex_groups['thigh.R'].add([v.index], .5, 'ADD')
    m.bind_auto = crossed
    try:
        reset_scene(); body, rig = made(horse); n = four.notes(rig, mesh=body, quiet=True); expect(not flagged(n, 'other side'), f'bind left them: {n}')
    finally: m.bind_auto = real
    reset_scene(); body, rig = made(); rig.pose.bones['front_toe.L'].scale = (2, 2, 2); rig.pose.bones['head'].location = (0, .3, 0); four.gait(rig, 'walk'); bpy.context.scene.frame_set(1)
    expect(rig.pose.bones['front_toe.L'].scale.length < 1.8 and rig.pose.bones['head'].location.length < 1e-6, 'an old pose is left on channels the gait does not key')


@case('the example of references/four-legs.md runs as written')
def _():
    import os, re
    from harness import SKILLS
    text = open(os.path.join(SKILLS, 'blender-character-animation', 'references', 'four-legs.md'), encoding='utf-8').read()
    code = re.findall(r'```python\n(.*?)```', text, re.S)[0]; space = {}
    exec(code, space)
    expect(not space['found'], f'the example ends with findings: {space["found"]}')


@case('a giraffe, short of trunk on long legs, walks with the two legs of a side nearly together and no leg passes through another; notes names it when one does')
def _():
    for kind in ('walk', 'trot'):
        reset_scene(); body, rig = made(A.giraffe, fps=30); got = four.gait(rig, kind); n = got['frames']
        F = film(body, rig, got); tall = height(rig)
        if kind == 'walk':
            S = {p: stands(F, p, tall) for p in PAIRS}; lead = (landing(S['front.L']) - landing(S['hind.L'])) / n % 1
            between(lead, .1, .2, 'how long after the hind foot the front foot of that side lands, in cycles')
        found = four.notes(rig, mesh=body, quiet=True); expect(not found, f'{kind}: {found}')
    was = four.SHORT; four.SHORT = 0
    try:
        reset_scene(); body, rig = made(A.giraffe, fps=30); four.gait(rig, 'walk', stride=2.6); found = four.notes(rig, quiet=True)
        expect(flagged(found, 'legs cross'), f'{found}')
    finally: four.SHORT = was


# ------------------------------------------------------------------ what the second review found
def said(fn):
    """What a call prints."""
    import io, contextlib
    out = io.StringIO()
    with contextlib.redirect_stdout(out): fn()
    return out.getvalue()


@case('a tail whose ends are both about as near the hips stays as given and the doubt is printed, one given from a clear tip is turned; a renamed tail bone is no change by hand')
def _():
    body, points = A.cow(); hanging = [(0, 1.00, 1.36), (0, 1.08, 1.2), (0, 1.02, 1.1)]; under = [(0, .98, 1.30), (0, .98, 1.2), (0, .93, 1.05)]
    for i, given in enumerate((hanging, under, hanging[::-1])):
        out = said(lambda: four.fit(body, points={'tail': given}, name=f'cow{i}')); rig = bpy.data.objects[f'cow{i}']
        expect((rig.data.bones['tail.1'].head_local - Vector(given[0])).length < 1e-4, f'tail.1 starts at {rig.data.bones["tail.1"].head_local}'); expect('swings from its tip' in out, out)
    body, points = dog(); out = said(lambda: four.fit(body, points={'tail': points['tail']}, name='turned')); rig = bpy.data.objects['turned']
    expect((rig.data.bones['tail.1'].head_local - Vector(points['tail'][-1])).length < 1e-4 and 'other way round' in out, f'{rig.data.bones["tail.1"].head_local}: {out}')
    body, rig = made(); four.gait(rig, 'walk'); rig.data.bones['tail.1'].name = 'dock'; four.gait(rig, 'walk')
    reset_scene(); body, points = dog(); four.fit(body, points={'tail': points['tail'], 'spine': body['joints']['spine'], 'neck': body['joints']['neck']}, quiet=True)      # lowpoly's rows as the mesh keeps them


@case('the skin is read as posed: a foot pulled under the floor is named, also with a subdivision modifier, which is put back; edit mode is refused')
def _():
    body, rig = made(horse, fps=30); four.gait(rig, 'walk'); g = body.vertex_groups['front_hoof.L']; arm = body.vertex_groups['forearm.L']
    for v in body.data.vertices:
        if any(x.group == g.index and x.weight > .9 for x in v.groups): g.add([v.index], .3, 'REPLACE'); arm.add([v.index], .7, 'REPLACE')
    plain = four.notes(rig, mesh=body, quiet=True); expect(plain, 'the skin creeps and nothing is said')
    expect(not four.notes(rig, quiet=True), 'the bones alone show it: this case proves nothing')
    mod = body.modifiers.new('s', 'SUBSURF'); again = four.notes(rig, mesh=body, quiet=True)
    expect(sorted(map(str, again)) == sorted(map(str, plain)), f'with a subdivision: {again}, without: {plain}'); expect(mod.show_viewport, 'the modifier was left off')
    bpy.context.view_layer.objects.active = body; bpy.ops.object.mode_set(mode='EDIT')
    try: four.notes(rig, mesh=body, quiet=True); raise AssertionError('read a mesh in edit mode')
    except ValueError as e: expect('edit mode' in str(e), f'{e}')
    finally: bpy.ops.object.mode_set(mode='OBJECT')


@case('on dense bodies nothing is torn out from under the chest: the middle follows the trunk, and notes names it where it does not')
def _():
    for build, fps in ((lambda: A.greyhound(5), 24), (lambda: A.dense(A.deer(), 5), 24)):
        reset_scene(); body, rig = made(build, fps=fps); got = four.gait(rig, 'walk'); info = four._info(rig, 't'); tall = info['tall']; B = rig.data.bones
        rest = [v.co.copy() for v in body.data.vertices]; edges = [tuple(e.vertices) for e in body.data.edges]; long = [max((rest[a] - rest[b]).length, 1e-9) for a, b in edges]
        elbow, knee = B['forearm.L'].head_local, B['shin.L'].head_local
        mid = [i for i, p in enumerate(rest) if abs(p.x) < .4 * elbow.x and elbow.z < p.z < elbow.z + .4 * tall and elbow.y - .2 * tall < p.y < knee.y]
        expect(len(mid) > 20, f'{len(mid)} points of the middle looked at'); worst, many, flap = 0.0, 0, 0.0
        for f in range(1, got['frames'] + 1, 2):
            bpy.context.scene.frame_set(f); P = posed(body); far = [(P[a] - P[b]).length / l for (a, b), l in zip(edges, long)]
            worst = max(worst, max(far)); many = max(many, sum(r > 5 for r in far))
            M = [rig.pose.bones[n].matrix @ B[n].matrix_local.inverted() for n in ('hips', 'spine', 'chest')]
            flap = max([flap] + [min((P[i] - m @ rest[i]).length for m in M) for i in mid])
        expect(worst < 7 and many < 12, f'edges grow up to {worst:.1f} times, {many} of them over 5'); expect(flap < .036 * tall, f'the middle stands {flap / tall * 55:.1f} cm out at hips of .55 m')
        expect(not [x for x in four.notes(rig, mesh=body, quiet=True) if 'middle' in x], 'fourlegs.bind is faulted')
        g = body.vertex_groups['forearm.L']; [g.add([i], .8, 'REPLACE') for i in mid]
        expect(flagged(four.notes(rig, mesh=body, quiet=True), 'middle', 'follow'), 'skin under the chest on a leg is not named')


@case('the stride comes from the body: a long one steps further and the rest of the way is printed, and no leg of a side cuts the other')
def _():
    for build, low, high in ((A.cow, 1.45, 1.7), (A.dachshund, 1.6, 1.71), (horse, 1.1, 1.12), (A.giraffe, .89, .91)):
        reset_scene(); body, rig = made(build); tall = four._info(rig, 't')['tall']; got = {}
        out = said(lambda: got.update(four.gait(rig, 'walk'))); between(got['stride'] / tall, low, high, f'{build.__name__}: stride in hip heights')
        if build in (A.dachshund, A.giraffe): expect('print of the front foot' in out, f'{build.__name__}: {out!r}')
    for build in (A.giraffe, A.elephant, A.deer):
        reset_scene(); body, rig = made(build, fps=60); four.gait(rig, 'trot'); found = four.notes(rig, mesh=body, quiet=True); expect(not found, f'{build.__name__} trot: {found}')


@case('the feet are the skin joined to them: a wide heel is rigid, and a trunk or muzzle on the floor is not a foot')
def _():
    body, points = A.elephant(); rig = four.fit(body, points=points, quiet=True); want = {p: c['toe'][1] for p, c in four._info(rig, 't')['legs'].items()}
    reset_scene(); body, points = A.elephant(); n = len(body.data.vertices)
    import bmesh
    bm = bmesh.new(); bm.from_mesh(body.data); q = [bm.verts.new((x, y, z)) for x, y, z in ((.1, -1.9, .02), (.2, -1.9, .02), (.2, -1.7, .02), (.1, -1.7, .02))]; bm.faces.new(q); bm.to_mesh(body.data); bm.free(); body.data.update()
    rig = four.fit(body, points=points, quiet=True)
    for p, c in four._info(rig, 't')['legs'].items(): near(c['toe'][1], want[p], 1e-4, f'{p}: the front edge of the foot with something else on the floor')
    reset_scene(); body, rig = made(A.bear); info = four._info(rig, 't'); tall = info['tall']; names = {g.index: g.name for g in body.vertex_groups}
    for pair, c in info['legs'].items():
        last = c['bones'][-1]; s = rig.data.bones[last].tail_local
        heel = [v for v in body.data.vertices if v.co.z < info['floor'] + .02 * tall and abs(v.co.x - s.x) < .2 * tall and s.y < v.co.y < s.y + .3 * tall]
        for v in heel: expect(any(names[g.group] == last and g.weight > .99 for g in v.groups), f'{pair}: a point {v.co.y - s.y:.2f} behind the sole is not rigid on the foot')


@case('a loop that breaks on any keyed bone is named, a leg too short to fold is said, a part frame is kept, a shorter cycle keeps no old keys')
def _():
    for bone in ('tail.3', 'shoulder.L'):
        body, rig, got, end = keyed(); turn(rig, bone, [end], 10); n = four.notes(rig, quiet=True); expect(flagged(n, 'does not close', bone), f'{bone}: {n}')
    reset_scene(); body, points = A.bear(); J = {k: dict(v) if hasattr(v, 'keys') else list(v) for k, v in body['joints'].items()}
    for side in 'LR':
        leg = J[f'hind.{side}'] = dict(J[f'hind.{side}']); knee, ankle = Vector(leg['knee']), Vector(leg['ankle']); leg['knee'] = tuple(ankle.lerp(knee, .08) + Vector((0, -.01, 0)))
    body['joints'] = J; rig = four.fit(body, points=points, quiet=True); out = said(lambda: four.gait(rig, 'walk')); expect('cannot fold so far' in out, f'{out!r}')
    reset_scene(); body, rig = made(); bpy.context.scene.frame_set(7, subframe=.25); four.gait(rig, 'walk'); near(bpy.context.scene.frame_float if hasattr(bpy.context.scene, 'frame_float') else bpy.context.scene.frame_current_final, 7.25, 1e-3, 'the scene after gait')
    reset_scene(); body, rig = made(horse, fps=60); long = four.gait(rig, 'walk'); bpy.context.scene.render.fps = 24; short = four.gait(rig, 'walk')
    near(bpy.data.actions['walk'].frame_range[1], short['start'] + short['frames'], 0, f'the last key after {long["frames"]} frames were made again as {short["frames"]}')


@case('house values hold: sway goes with the legs, the back bends that way round, the tail bones follow one another, a hanging joint head is .55 along')
def _():
    reset_scene(); body, rig = made(horse, fps=60); got = four.gait(rig, 'walk'); n = got['frames']; sx, bend, t1, t3 = [], [], [], []
    for f in range(1, n + 1):
        bpy.context.scene.frame_set(f); B = rig.pose.bones
        sx.append(tail_(rig, 'chest').x)
        h, c = (B[x].matrix.to_quaternion() @ rig.data.bones[x].matrix_local.to_quaternion().inverted() for x in ('hips', 'chest'))
        bend.append(math.degrees(h.to_euler().x - c.to_euler().x))
        t1.append(tail_(rig, 'tail.1').x - head(rig, 'tail.1').x); t3.append(tail_(rig, 'tail.3').x - head(rig, 'tail.3').x)
    i = int(round((.75 - (1 - got['duty']) / 2) * n)) % n          # the middle of the swing of the right front leg: the shoulders are to the left
    expect(sx[i] > .005, f'the shoulders are at x={sx[i]:.3f} as the right front foot swings')
    j = int(round((.5 - (1 - got['duty']) / 2 + .25) * n)) % n; expect(bend[j] > 1, f'the back bends {bend[j]:.1f} degrees a quarter after the middle of the right hind swing')
    peak = lambda v: v.index(max(v)) / n; between((peak(t3) - peak(t1)) % 1, .08, .25, 'how long after the first tail bone the third swings, in cycles')
    S, J, nose = rig.data.bones['neck'].head_local, rig.data.bones['head'].head_local, rig.data.bones['head'].tail_local
    between((J - S).length / ((J - S).length + (nose - J).length), .4, .7, 'where the head begins along the neck')


@case('the checks keep their limits: a break of 10 degrees, 3 cm of slide on a giraffe, a mean passed by half a deviation is a note, an open carpus past two')
def _():
    body, rig, got, end = keyed(); turn(rig, 'head', [end], 10); n = four.notes(rig, quiet=True); expect(flagged(n, 'does not close'), f'10 degrees: {n}')
    body, rig, got, end = keyed(A.giraffe, fps=30); S = film(body, rig, got); i = landing(stands(S, 'hind.L', height(rig))); span = int(got['duty'] * got['frames'])
    for k in range(span): slide_hips(rig, [got['start'] + (i + k) % got['frames']], (0, .06 * k / span, 0))
    n = four.notes(rig, mesh=body, quiet=True); expect(flagged(n, 'slides'), f'6 cm on a giraffe: {n}')
    for joint, bone, at, severity in (('elbow', 'forearm.L', 188, 'note'), ('wrist', 'forefoot.L', 240, 'must fix')):
        body, rig, got, end = keyed(); bpy.context.scene.frame_set(1); now = four.angles(rig)[joint, '.L']
        turn(rig, bone, [1], at - now); bpy.context.scene.frame_set(1); a = four.angles(rig)[joint, '.L']
        if abs(a - at) > 3: turn(rig, bone, [1], -2 * (at - now)); bpy.context.scene.frame_set(1); a = four.angles(rig)[joint, '.L']
        near(a, at, 4, f'the {joint} as posed'); found = [x for x in joints.check(rig, 1, 1, quiet=True) if f'{joint} on the left' in x]
        expect(found and found[0].severity == severity, f'{joint} at {a:.0f}: {found}')


@case('skin taken off the other side goes to the same bone on its own; a leg left out, a giant in millimetres and the legs that cannot reach are said')
def _():
    real = four._trunk_keeps_its_skin
    def planted(mesh, rig, info, P):
        real(mesh, rig, info, P)
        mesh.vertex_groups['upper_arm.R'].add([i for i, p in enumerate(P) if p.x > .05 and p.y < 0], 1.0, 'REPLACE')
    four._trunk_keeps_its_skin = planted
    try: reset_scene(); body, rig = made()
    finally: four._trunk_keeps_its_skin = real
    wrong = [v.index for v in body.data.vertices if v.co.x > .05 and any(body.vertex_groups[g.group].name == 'upper_arm.R' and g.weight > .001 for g in v.groups)]
    expect(not wrong, f'{len(wrong)} points of the left side follow the right arm')
    body, rig = made(horse); g = body.vertex_groups['front_hoof.R']; v = next(v for v in body.data.vertices if v.co.x > .1 and v.co.z < .05)
    for x in list(v.groups): body.vertex_groups[x.group].remove([v.index])
    g.add([v.index], 1, 'REPLACE'); four._own_side(body, rig, four._info(rig, 't'), [v.co.copy() for v in body.data.vertices])
    names = {x.index: x.name for x in body.vertex_groups}; on = {names[x.group]: x.weight for x in v.groups}; near(on.get('front_hoof.L', 0), 1, 1e-4, f'its weights {on}')
    body, points = dog(); J = {k: dict(v) if hasattr(v, 'keys') else list(v) for k, v in body['joints'].items()}; J.pop('front.R'); J.update(points)
    out = said(lambda: four.fit(points=J)); expect('mirrored' in out and 'front.R' in out, out)
    body, points = dog(); J = {k: ({n: [1000 * c for c in p] for n, p in v.items()} if hasattr(v, 'keys') else list(v)) for k, v in body['joints'].items()}
    for k in ('spine', 'neck'): J[k] = {n: [1000 * c for c in p] for n, p in dict(body['joints'][k]).items()}
    J['tail'] = [[1000 * c for c in p] for p in points['tail']]; out = said(lambda: four.fit(points=J)); expect('millimetres' in out, out)
    reset_scene(); body, rig = made()
    try: four.gait(rig, 'walk', stride=1.0); raise AssertionError('keyed legs that cannot reach')
    except ValueError as e: expect('front legs cannot reach' in str(e), f'{e}')


@case('below the elbow and stifle the middle of each bone has its skin to itself, on a dense body and a coarse one, and the bent joints keep their volume')
def _():
    import bmesh
    for build in (lambda: A.greyhound(5), dog):
        reset_scene(); body, rig = made(build, fps=24); info = four._info(rig, 't'); names = {g.index: g.name for g in body.vertex_groups}
        for pair, c in info['legs'].items():
            chain = [rig.data.bones[n] for n in c['bones'][1:]]
            def at(p, b):
                d = b.tail_local - b.head_local; u = (p - b.head_local).dot(d) / d.length_squared; return u, (p - b.head_local - d * max(0, min(1, u))).length
            for b in chain[:2]:
                own = [next((g.weight for g in v.groups if names[g.group] == b.name), 0) for v in body.data.vertices
                       if v.co.x * b.head_local.x > 0 and .3 < at(v.co, b)[0] < .7 and at(v.co, b)[1] < .1 * info['tall'] and min(chain, key=lambda o: at(v.co, o)[1]) == b]
                if own: expect(min(own) >= .95, f'{pair} {b.name}: a point of the middle follows its own bone {min(own):.2f}')
        def volume():
            dg = bpy.context.evaluated_depsgraph_get(); dg.update(); ev = body.evaluated_get(dg); me = ev.to_mesh(); bm = bmesh.new(); bm.from_mesh(me); v = abs(bm.calc_volume()); bm.free(); ev.to_mesh_clear(); return v
        bpy.context.scene.frame_set(1); rest = None; got = four.gait(rig, 'walk'); seen = []
        for f in range(1, got['frames'] + 1, 2): bpy.context.scene.frame_set(f); seen.append(volume())
        bm = bmesh.new(); bm.from_mesh(body.data); rest = abs(bm.calc_volume()); bm.free()
        expect(min(seen) > .96 * rest and max(seen) < 1.03 * rest, f'the volume goes from {min(seen) / rest:.3f} to {max(seen) / rest:.3f} of the rest shape')


if __name__ == '__main__': main()
