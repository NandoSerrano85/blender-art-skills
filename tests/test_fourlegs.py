"""fourlegs: the skeleton of a four-legged animal, its walk and its trot, and the checks on them. Everything is read from the finished bones and
skin in the scene, not from the settings that made them.
"""
SECONDS = 90
import copy, math
from harness import case, expect, near, between, flagged, metric, main, use
use('blender-modeling', 'blender-character-animation')
import bpy
from mathutils import Vector, Euler
import lowpoly as lp, motion as m, fourlegs as four, joints, rig_check as rc

PAIRS = four.PAIRS


def dog(tail=True):
    """A small animal on toes."""
    body = lp.from_side_outline('dog', [((.36, .50), (.34, .40)), (.27, .30, .53), (.08, .31, .52), (-.08, .25, .53), (-.18, .24, .56),
        ((-.25, .62), (-.30, .38)), ((-.30, .70), (-.36, .50)), ((-.40, .69), (-.43, .52)), ((-.50, .62), (-.50, .54))],
        [.06, .17, .14, .20, .20, .13, .12, .12, .05], legs=[lp.leg(-.16, .10, x=.08), lp.leg(.22, .13, end='hind', x=.09)], budget=1200, quiet=True)
    return body, {'tail': [(0, .60, .65), (0, .54, .57), (0, .45, .50), (0, .34, .46)]} if tail else {}


def horse():
    """A large animal on hoofs."""
    body = lp.from_side_outline('horse',
        [((.76, 1.42), (.74, 1.14)), (.60, 1.00, 1.545), (.30, .94, 1.50), (-.05, .82, 1.50), (-.40, .77, 1.58),
         ((-.55, 1.67), (-.75, 1.04)), ((-.72, 1.95), (-.88, 1.50)), ((-.87, 2.14), (-.90, 1.80)), ((-1.01, 2.10), (-.94, 1.72)),
         ((-1.19, 1.84), (-1.06, 1.65)), ((-1.31, 1.69), (-1.16, 1.52)), ((-1.33, 1.62), (-1.22, 1.51))],
        [.34, .56, .50, .58, .54, .34, .22, .22, .27, .13, .14, .11],
        legs=[lp.leg(-.38, .24, stance='hoof', x=.17, mass=1.14), lp.leg(.52, .33, end='hind', stance='hoof', x=.19, mass=1.06)], budget=1200, quiet=True)
    return body, {'tail': [(0, .99, .50), (0, 1.0, .70), (0, .96, 1.02), (0, .86, 1.28), (0, .74, 1.40)]}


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
    F = film(body, rig, got); n = got['frames']; tall = height(rig); step = got['stride'] / n; scale = rig.matrix_world.median_scale
    S = {p: stands(F, p, tall) for p in PAIRS}; land = {p: landing(S[p]) for p in PAIRS}
    for p in PAIRS:
        off = ((land[p] - land['hind.L']) / n - ORDER[kind][p] + .5) % 1 - .5
        expect(abs(off) <= 1.5 / n, f'{kind}: {p} lands {off:+.2f} of a cycle from where it should')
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
            reset_scene(); body, rig = made(build); got = four.gait(rig, kind)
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
        near(got['stride'] / size, .4846, .01, f'{what}: stride for its size')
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
            sc.frame_set(f)
            for n, v in (('hips', head(rig, 'hips').z), ('shoulders', tail_(rig, 'chest').z), ('nose', tail_(rig, 'head').z - tail_(rig, 'chest').z),
                         ('tail', tail_(rig, 'tail.3').x), ('tailz', tail_(rig, 'tail.3').z - head(rig, 'tail.1').z),
                         ('back', math.degrees(math.atan2(tail_(rig, 'chest').z - head(rig, 'hips').z, head(rig, 'hips').y - tail_(rig, 'chest').y)))):
                S.setdefault(n, []).append(v)
        move = {n: max(v) - min(v) for n, v in S.items()}
        between(move['hips'] / tall, .02, .12, f'{kind}: rise and fall of the hips'); between(move['shoulders'] / tall, .01, .12, f'{kind}: rise and fall of the shoulders')
        between(move['back'], *((.3, 8) if kind == 'walk' else (0, 2)), f'{kind}: rocking of the back in degrees'); expect(move['nose'] > .01 * tall, f'{kind}: the head does not nod')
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


if __name__ == '__main__': main()
