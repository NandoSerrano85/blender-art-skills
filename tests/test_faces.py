"""blender-character-modeling: the head by age and its named face controls (figure.CONTROLS, face_of, save_face, figure_check.face).
"""
SECONDS = 300
import contextlib, io, json, math, os
from harness import HERE, case, expect, near, flagged, reset, out, gltf_problems, main, use
use('blender-character-modeling')
import bpy, bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.kdtree import KDTree
import numpy as np
import figure as f, figure_check as fc

NOTE = os.path.join(HERE, '..', 'research_notes', 'People of every age', 'proportions_by_age.md')
MATS = ('white', 'iris', 'iris_low', 'pupil', 'glint', 'lash', 'brow', 'line', 'inside', 'tongue', 'fold')


def mats(): return {k: bpy.data.materials.new(k) for k in MATS}


def whole(size=1.0, at=(0, 0, 0), **kw):
    """A head with everything drawn on it, and its ears."""
    reset(); h = f.Head(size, at, **kw); m = mats()
    return h, f.eyes(h, m) + f.mouth(h, m) + f.nose(h, m['line']) + f.ears(h, m['line'], m['line'])


def sig(objs):
    o_ = {}
    for o in objs:
        P = [o.matrix_world @ v.co for v in o.data.vertices]
        k = {s.name: [sum(p.co[i] for p in s.data) / len(s.data) for i in range(3)] for s in (o.data.shape_keys.key_blocks[1:] if o.data.shape_keys else ())}
        o_[o.name] = dict(points=len(P), middle=[sum(p[i] for p in P) / len(P) for i in range(3)], box=[g(p[i] for p in P) for g in (min, max) for i in range(3)], keys=k)
    return o_


def same(now, was, what):
    expect(set(now) == set(was), f'{what}: parts came or went: {sorted(set(now) ^ set(was))}')
    for n, w in was.items():
        g = now[n]; expect(g['points'] == w['points'] and set(g['keys']) == set(w['keys']), f'{what}, {n}: points or keys')
        for key in ('middle', 'box'):
            for a, b in zip(g[key], w[key]): near(a, b, 2e-5, f'{what}, {n}: {key}')
        for k, v in w['keys'].items():
            for a, b in zip(g['keys'][k], v): near(a, b, 2e-5, f'{what}, {n}: key {k}')


@case('without age= and face= the head and all on it are as they were before the ages came')
def _():
    # fixtures/head_without_age.json: first measured before Head took age=; its hair rows were written anew for issue 181, on that branch's
    # figure.py on Blender 5.0.1. A change to
    # the default head that is meant must write this file anew, in the same commit, and say so.
    with open(os.path.join(HERE, 'fixtures', 'head_without_age.json')) as fh: was = json.load(fh)
    for r in was:
        reset(); h = f.Head(**r['build']); m = mats(); what = str(r['build'] or 'the default')
        same(sig([h.mesh] + f.eyes(h, m) + f.mouth(h, m) + f.nose(h, m['line']) + f.ears(h, m['line'], m['line']) + f.hair(h, m['line'])), r['parts'], what)
        reset(); h = f.Head(**r['build']); same(sig(f.expressions(h, mats())), r['expressions'], what + ', expressions')


def note_table():
    rows = {}
    with open(NOTE, encoding='utf-8') as fh: text = fh.read().split('### 6b.')[1].split('### 6c.')[0]
    for line in text.splitlines():
        c = [x.strip() for x in line.split('|')[1:-1]]
        if len(c) > 12 and c[1].startswith('`'): rows[c[1].split('`')[1]] = ([float(x) for x in c[3:12]], float(c[2]))
    return rows


@case('the ages of the face are the table of the research note, and every value lies in the range of its control')
def _():
    t = note_table(); ages = list(f.AGES)
    expect(set(t) == set(f.CONTROLS), f'the note and CONTROLS name different controls: {sorted(set(t) ^ set(f.CONTROLS))}')
    for name, (values, neutral) in t.items():
        near(neutral, f.CONTROLS[name][3], 1e-9, f'neutral of {name}')
        for age, v in zip(ages, values):
            near(f.face_of(age)[name], v, 1e-9, f'{name} at {age}')
            low, high = f.CONTROLS[name][1:3]; expect(low <= v <= high, f'{name} at {age} is {v}, outside {low} to {high}')
    for name, v in f.face_of(30).items(): near(v, f.face_of('adult')[name], 1e-9, f'{name} at 30: the adult')
    near(f.face_of(62.5)['lid'], (.7 + .9) / 2, 1e-9, 'lid half way from 50 to 75'); near(f.face_of(3.5)['eye_z'], .383, 1e-9, 'eye_z half way from 2 to 5')
    near(f.face_of(95)['jowl'], 1, 1e-9, 'past 75 the elder'); expect(f.face_of(18) == f.face_of('adult') != f.face_of(17), 'the adult face begins at 18'); near(f.face_of(45)['fold'], 1 * .5, 1e-9, 'fold half way from 40 to 50')
    expect(f.face_of('child') == f.face_of('older child'), 'child is not the older child')


@case('what is given by hand wins over the age, and an odd name or value is refused')
def _():
    reset(); A = f.face_of('elder'); h = f.Head(age='elder', jaw=.1, face={'lid': 0.0})
    expect(h.face['jaw'] == .1 and h.face['lid'] == 0 and h.face['jowl'] == A['jowl'] and h.age == 'elder', f'{h.face}')
    m = mats(); a = f.eyes(h, m); b = f.eyes(h, m, height=.18, open=1.0)
    tall = lambda P: max(v.co.z for o in P if o.name.startswith('eye white') for v in o.data.vertices) - min(v.co.z for o in P if o.name.startswith('eye white') for v in o.data.vertices)
    expect(tall(b) > 1.4 * tall(a), 'height= given to eyes() did not win over the age')
    for bad, word in ((dict(face={'moustache': 1}), 'moustache'), (dict(face={'lid': 2}), 'outside'), (dict(face={'jaw': .2}, jaw=.3), 'twice'), (dict(age='old'), 'not a preset')):
        try: f.Head(**bad)
        except ValueError as e: expect(word in str(e), f'{bad}: {e}')
        else: raise AssertionError(f'{bad} was accepted')
    f.Head(jaw=1.2)                                                   # by its own argument, as before the controls came: no limit
    for bad, word in ((dict(face={'jaw': None}), 'jaw'), (dict(face={'jaw': '.3'}), 'jaw'), (dict(jaw=float('nan')), 'jaw'), (dict(face=h), '.face'), (dict(face='face.json'), 'load_face')):
        try: f.Head(**bad)
        except ValueError as e: expect(word in str(e), f'{bad}: {e}')
        else: raise AssertionError(f'{bad} was accepted')


def sound(h, parts, what):
    r = fc.face(h, parts, quiet=True); expect(not r['notes'], f'{what}: {r["notes"]}')


def xs(P, name, i=0):
    """One coordinate of every point of the parts of that name ('ear.' takes both sides)."""
    return [v.co[i] for o in P if (o.name.startswith(name) if name.endswith('.') else o.name == name) for v in o.data.vertices]


def span(c): return max(c) - min(c)


def mean(c): return sum(c) / len(c)


def thick(P, name):
    """The widest place of a pen stroke: its points are two rows."""
    V = [o for o in P if o.name == name][0].data.vertices; n = len(V) // 2
    return max((V[i].co - V[i + n].co).length for i in range(n))


def y_at(h, x, z, features=True):
    """How far back the face lies at x beside the middle and height z: smaller is further forward."""
    w = h.w(z); a = math.asin(min(1.0, abs(x) / w) ** (2.35 / 2))
    return h.local(a, z, features).y


# control: (what is measured, which way it goes from the lowest to the highest value, by at least how much)
WHAT = {
    'width':          (lambda h, P: h.w(.5), 1, .04),
    'depth':          (lambda h, P: span([v.co.y for v in h.mesh.data.vertices]), 1, .08),
    'cranium':        (lambda h, P: h.w(.74), 1, .08),
    'forehead':       (lambda h, P: -y_at(h, 0, .74), 1, .03),
    'brow_ridge':     (lambda h, P: y_at(h, .13, .30) - y_at(h, .13, .50), 1, .01),           # over the eyes, not under them
    'temple':         (lambda h, P: h.w(.61), -1, .01),
    'eye_z':          (lambda h, P: mean(xs(P, 'eye white.L', 2)), 1, .1),
    'eye_x':          (lambda h, P: mean(xs(P, 'eye white.L')), 1, .03),
    'eye_width':      (lambda h, P: span(xs(P, 'eye white.L')), 1, .04),
    'eye_height':     (lambda h, P: span(xs(P, 'eye white.L', 2)), 1, .07),
    'eye_tilt':       (lambda h, P: mean(xs(P, 'lower lash.L', 2)) - mean(xs(P, 'eye white.L', 2)), 1, .008),
    'eye_depth':      (lambda h, P: y_at(h, .165, .42), 1, .02),
    'lid':            (lambda h, P: span(xs(P, 'eye white.L', 2)), -1, .03),
    'brow_height':    (lambda h, P: mean(xs(P, 'brow.L', 2)) - max(xs(P, 'eye white.L', 2)), 1, .02),
    'brow_weight':    (lambda h, P: thick(P, 'brow.L'), 1, .012),
    'ear_z':          (lambda h, P: mean(xs(P, 'ear.L', 2)), 1, .09),
    'ear_size':       (lambda h, P: span(xs(P, 'ear.L', 2)), 1, .07),
    'ear_out':        (lambda h, P: max(xs(P, 'ear.L')), 1, .02),
    'nose':           (lambda h, P: -y_at(h, 0, .305), 1, .04),
    'nose_z':         (lambda h, P: mean(xs(P, 'nose', 2)), 1, .06),
    'bridge':         (lambda h, P: -y_at(h, 0, .36), 1, .015),
    'nose_width':     (lambda h, P: span(xs(P, 'nose', 2)), 1, .02),
    'mouth_z':        (lambda h, P: mean(xs(P, 'mouth', 2)), 1, .04),
    'mouth_width':    (lambda h, P: span(xs(P, 'mouth')), 1, .045),
    'mouth_curve':    (lambda h, P: max(xs(P, 'mouth', 2)) + min(xs(P, 'mouth', 2)) - 2 * mean([v.co.z for o in P if o.name == 'mouth' for v in o.data.vertices if abs(v.co.x) < .004]), 1, .02),
    'lips':           (lambda h, P: thick(P, 'mouth'), 1, .004),
    'cheeks':         (lambda h, P: h.w(.26), 1, .03),
    'cheekbone':      (lambda h, P: min(h.w(.37) - .36, -y_at(h, .24, .35) - .38), 1, .01),
    'cheek_fullness': (lambda h, P: -y_at(h, .21, .23), 1, .03),
    'fold':           (lambda h, P: y_at(h, .075, .233) - y_at(h, .075, .233, False), 1, .005),
    'jaw':            (lambda h, P: h.w(.045), 1, .06),
    'chin':           (lambda h, P: -y_at(h, 0, .065), 1, .03),
    'chin_round':     (lambda h, P: h.w(.035), 1, .04),
    'jowl':           (lambda h, P: h.w(.13), 1, .025),
}


@case('every control goes the way its text says, measured on the head and on what is drawn on it, and nothing is torn at either end')
def _():
    expect(set(WHAT) == set(f.CONTROLS), f'controls with no measure: {sorted(set(f.CONTROLS) ^ set(WHAT))}')
    h, P = whole(face={'lid': 0.0}); base = sig([h.mesh] + P)          # face= with nothing moved: the ears already sit as on a head with controls
    for name, (measure, way, least) in WHAT.items():
        _, low, high, neutral, _ = f.CONTROLS[name]; got = []
        for v in (low, high):
            h, P = whole(face={name: v}); got.append(measure(h, P)); sound(h, P, f'{name}={v}')
            if v != neutral: expect(sig([h.mesh] + P) != base, f'{name}={v} changes nothing')
        expect((got[1] - got[0]) * way >= least, f'{name} from {low} to {high}: measured {got[0]:.4f} and {got[1]:.4f}')
    for end in (1, 2): h, P = whole(face={k: v[end] for k, v in f.CONTROLS.items()}); sound(h, P, f'every control at its {"lowest" if end == 1 else "highest"}')


@case('the socket and the bridge of the nose follow eyes that sit higher, an open mouth has the lips, and the ears follow the depth')
def _():
    reset(); low, high = f.Head(face={'eye_z': .40}), f.Head(face={'eye_z': .48})
    sunk = lambda h, z: y_at(h, .165, z) - y_at(h, .165, z, False)
    expect(sunk(high, .50) > sunk(low, .50) + .005, f'the socket stayed below: {sunk(high, .50):.4f} against {sunk(low, .50):.4f}')
    rise = lambda h: y_at(h, 0, .46, False) - y_at(h, 0, .46)
    expect(rise(high) > rise(low) + .001, f'the bridge does not reach the higher eyes: {rise(high):.4f} against {rise(low):.4f}')
    thin = []
    for v in (0.0, 1.6): reset(); h = f.Head(1.0, face={'lips': v}); thin.append(thick(f.mouth(h, mats(), open=1), 'lip'))
    expect(thin[1] > thin[0] + .003, f'an open mouth ignores lips: {thin}')
    y = [mean(xs(whole(face={'depth': v})[1], 'ear.L', 1)) for v in (.92, 1.14)]; expect(y[1] - y[0] > .006, f'the ears ignore depth: {y}')


def keys_of(P): return {(o.name, k.name): [p.co.copy() for p in k.data] for o in P if o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:]}


@case('the fold is drawn on both sides, between nose and mouth, wider for more of it, and only a smile moves it')
def _():
    seen = []
    for v in (.3, 1.0):
        h, P = whole(face={'fold': v}); L = xs(P, 'crease.L'); R = xs(P, 'crease.R'); F = h.face
        expect(L and R, f'fold {v}: no line on {"the left" if not L else "the right"}')
        near(mean(L), -mean(R), .003, f'fold {v}: the two lines are not alike')
        z = xs(P, 'crease.L', 2); expect(F['mouth_z'] - .02 < min(z) and max(z) < F['nose_z'] + .02 and .03 < min(L) and max(L) < F['mouth_width'] / 2 + .09, f'fold {v}: the line lies at x {min(L):.3f} to {max(L):.3f}, z {min(z):.3f} to {max(z):.3f}')
        seen.append(thick(P, 'crease.L'))
    expect(seen[1] > 2 * seen[0] > 0, f'the line does not grow with the fold: {seen}')
    expect(not xs(whole(face={'fold': 0.0})[1], 'crease.L'), 'a line without a fold')
    reset(); h = f.Head(1.0, age='elder'); P = f.expressions(h, mats()); K = keys_of(P)
    got = sorted(k for name, k in K if name.startswith('crease')); expect(got == ['smile', 'smile'], f'keys on the folds: {got}')
    for o in P:
        if o.name.startswith('crease'): expect(max((a - v.co).length for a, v in zip(K[o.name, 'smile'], o.data.vertices)) > .003, f'a smile does not deepen {o.name}')


@case('left and right are alike with every control at both ends, and the skin goes where the drawing goes')
def _():
    def mirrored(h, P, what):
        V = [v.co for v in h.mesh.data.vertices]; tree = KDTree(len(V))
        for i, p in enumerate(V): tree.insert(p, i)
        tree.balance(); off = max(tree.find(Vector((-p.x, p.y, p.z)))[2] for p in V)
        expect(off < .003, f'{what}: the skin differs between left and right by {off:.4f}')
        box = lambda o: [g(v.co[i] for v in o.data.vertices) for i in range(3) for g in (min, max)]
        by = {o.name: box(o) for o in P}
        for name, b in by.items():
            if name.startswith(('nose', 'glint', 'iris', 'pupil')): continue          # the nose's tick and the glints are drawn on one side on purpose
            other = by.get(name[:-2] + '.R') if name.endswith('.L') else None if name.endswith('.R') else b
            if other is None: continue
            off = max(abs(a - c) for a, c in zip(b, [-other[1], -other[0], *other[2:]])); expect(off < .004, f'{what}: {name} differs from its other side by {off:.4f}')
    for name, (_, low, high, _, _) in f.CONTROLS.items():
        for v in (low, high): h, P = whole(face={name: v}); mirrored(h, P, f'{name}={v}')
    for age in ('middle age', 'elder'): h, P = whole(age=age); mirrored(h, P, age)
    def dent(h, x, z): return y_at(h, x, z) - y_at(h, x, z, False)
    def where(values, measure): return max(values, key=measure)
    xs_ = [.08 + .004 * i for i in range(46)]; zs_ = [.08 + .003 * i for i in range(110)]
    for name, values, find, want in (('eye_x', (.14, .19), lambda h: where(xs_, lambda x: dent(h, x, h.face['eye_z'] + .02)), .04),
                                     ('mouth_z', (.12, .19), lambda h: where([z for z in zs_ if z < .24], lambda z: -dent(h, 0, z + 0) if z > h.face['mouth_z'] - .02 else -9), .05),
                                     ('nose_z', (.24, .34), lambda h: where([z for z in zs_ if .2 < z < .36], lambda z: -dent(h, .0, z)), .07),
                                     ('nose_width', (.7, 1.6), lambda h: -dent(h, .03, .30), .004)):
        got = []
        for v in values: reset(); got.append(find(f.Head(1.0, face={name: v, 'bridge': 0.0})))
        expect(got[1] - got[0] > want, f'{name}: the skin does not follow: {got[0]:.4f} and {got[1]:.4f}')


@case('a head with age= or face= has an angle in its jaw, a plain one the straight line it always had, and no drawn shape is folded over')
def _():
    reset(); plain, aged, loose = f.Head(1.0), f.Head(1.0, age='adult'), f.Head(1.0, face={'lid': 0.0})
    for h in (aged, loose): expect(h.back(.10) / h.face['depth'] > plain.back(.10) + .05, f'no angle in the jaw: {h.back(.10):.3f}, plain {plain.back(.10):.3f}')
    for age in f.AGES:
        reset(); h = f.Head(1.0, age=age); m = mats(); P = f.eyes(h, m) + f.mouth(h, m, open=1)
        back = {o.name: n for o in P if (n := sum(p.normal.y > 1e-3 for p in o.data.polygons))}; expect(not back, f'{age}: faces that look into the head: {back}')
    def tall(open_): reset(); return span(xs(f.eyes(f.Head(1.0), mats(), open=open_), 'glint.L', 2))
    near(tall(.5), tall(1.0), 1e-3, 'a plain head keeps its glints whole under a half-closed lid')


@case('every control at both ends on the youngest and the oldest face, and on the ages between', slow=True)
def _():
    for age in ('infant', 'teenager', 'elder'):
        for name in ('chin', 'chin_round', 'jaw', 'cheeks', 'cheek_fullness', 'cheekbone', 'eye_z', 'eye_height', 'nose', 'nose_z', 'mouth_z', 'fold'):
            for v in f.CONTROLS[name][1:3]: h, P = whole(age=age, face={name: v}); sound(h, P, f'{age}, {name}={v}')


@case('the ears touch the head whatever the controls, are not lost in it, and hair leaves them unseen from the front quarter and the side')
def _():
    narrow = dict(jaw=0.0, cheeks=0.0, cheek_fullness=-1.0, ear_z=.31, ear_size=.13)
    for kw in (*({'ear_out': 1.0, k: v} for k, v in narrow.items()), dict(narrow, ear_out=1.0), dict(jaw=1.0, cheeks=1.0, cheek_fullness=1.0, ear_z=.43), dict(width=1.08, cranium=1.15, jaw=0.0, cheeks=0.0)):
        h, P = whole(face=kw); r = fc.face(h, P, quiet=True); expect(not flagged(r['notes'], 'ear'), f'{kw}: {r["notes"]}')
    stand = []
    for z in (.31, .36, .43):
        h, P = whole(face={'ear_z': z}); o = [o for o in P if o.name == 'ear.L'][0]
        V = [v.co for v in o.data.vertices]; mid = [p for p in V if abs(p.z - (z + .05)) < .03]
        stand.append(max(p.x - h.mesh.ray_cast(Vector((2, p.y, p.z)), Vector((-1, 0, 0)))[1].x for p in mid))
    expect(min(stand) > .07 and max(stand) - min(stand) < .035, f'how far the ear stands off at ear_z .31, .36 and .43: {[round(x, 3) for x in stand]}')
    cases = (*((a, {}, {}) for a in (None, *f.AGES)), ('elder', {'ear_out': 1.0}, {}), *((a, {'ear_out': .5}, {'length': .7, 'seed': s}) for a in ('infant', 'toddler') for s in (2, 73, 189)), ('infant', {'ear_out': 1.0}, {'length': .4, 'seed': 73}))
    for age, kw, hair in cases:
        reset(); h = f.Head(1.0, age=age, face=kw); m = bpy.data.materials.new('m'); f.hair(h, m, **hair); E = f.ears(h, m); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
        for turn in (40, 90, 140):
            d = Vector((math.sin(math.radians(turn)), -math.cos(math.radians(turn)), 0))
            seen = sum(p.area * p.normal.dot(d) for o in E if o.name == 'ear.L' for p in o.data.polygons if p.normal.dot(d) > 0 and not bpy.context.scene.ray_cast(dg, p.center + d * 1e-4, d)[0])
            expect(seen < .0002, f'{age}, {kw} {hair}, turned {turn}: {seen:.5f} of the left ear shows through the hair')


@case('a heavy lid cuts the glints too')
def _():
    h, P = whole(age='elder')
    for s in ('L', 'R'):
        top = max(xs(P, f'eye white.{s}', 2))
        for n in ('glint', 'glint low'):
            got = xs(P, f'{n}.{s}', 2); expect(not got or max(got) <= top + 1e-3, f'{n}.{s} stands {max(got) - top:.4f} over the white')


@case('each age: the head is sound and passes its own age, and what is drawn sits where the age puts it')
def _():
    for age in (*f.AGES, 7, 33, 62):
        h, P = whole(.2, (0, 0, 1.2), age=age); r = fc.face(h, P, age=age, quiet=True); A = f.face_of(age)
        expect(not r['notes'], f'{age}: {r["notes"]}')
        near(r['width'], .77 * A['width'], .02, f'{age}: width over height'); near(r['eye_z'], A['eye_z'], .02, f'{age}: eye line')
        mid = lambda word: sum(v.co.z for o in P if o.name.startswith(word) for v in o.data.vertices) / sum(len(o.data.vertices) for o in P if o.name.startswith(word))
        near((mid('mouth') - 1.2) / .2, A['mouth_z'], .025, f'{age}: mouth'); near((mid('nose') - 1.2) / .2, A['nose_z'], .025, f'{age}: nose'); near((mid('ear.') - 1.2) / .2, A['ear_z'], .06, f'{age}: ears')
        m = mats(); at = lambda made: [tuple(round(c, 6) for c in v.co) for o in made for v in o.data.vertices]
        expect(at(f.mouth(h, m)) == at(f.mouth(h, m, z=A['mouth_z'], width=A['mouth_width'], smile=A['mouth_curve'])), f'{age}: mouth() does not take what the head has')
        expect(at(f.nose(h, m['line'])) == at(f.nose(h, m['line'], z=A['nose_z'], size=A['nose_width'])), f'{age}: nose() does not take what the head has')
        expect(at(f.ears(h, m['line'])) == at(f.ears(h, m['line'], size=A['ear_size'], z=A['ear_z'])), f'{age}: ears() does not take what the head has')


@case('the fringe of a head of an age stays clear of eyes that sit higher')
def _():
    for age in ('infant', 'adult', 'elder'):
        reset(); h = f.Head(1.0, age=age); m = bpy.data.materials.new('hair'); F = h.face
        def low(**kw):                                         # the lowest point of each lock of the fringe that hangs over an eye
            tips = [min((v.co for v in o.data.vertices), key=lambda p: p.z) for o in f.hair(h, m, **kw) if o.name.startswith('fringe')]
            return [p.z for p in tips if abs(p.x) < F['eye_x'] + F['eye_width'] / 2]
        got = low(); top = F['eye_z'] + F['eye_height'] / 2
        expect(got and min(got) > top - .015, f'{age}: the fringe comes down to {min(got):.3f}, the eyes reach {top:.3f}')
        up = F['eye_z'] - .40; moved = sum(got) / len(got) - sum(low(fringe_z=.52)) / len(got); expect(moved * up > 0, f'{age}: the fringe moved {moved:.3f} for eyes {up:.3f} higher')


@case('teenager, adult, middle age and elder differ in the face, each step the same way')
def _():
    seen = []
    for age in ('teenager', 'adult', 'middle age', 'elder'):
        h, P = whole(age=age)
        span = lambda word, i: (lambda c: max(c) - min(c))([v.co[i] for o in P if o.name.startswith(word) and '.L' in o.name for v in o.data.vertices])
        lips = [o for o in P if o.name.startswith('mouth')][0].data.vertices; n = len(lips) // 2
        thick = max((lips[i].co - lips[i + n].co).length for i in range(n))
        front = lambda z: min(v.co.y for v in h.mesh.data.vertices if abs(v.co.z - z) < .01 and abs(v.co.x) < .02)
        seen.append(dict(eye=span('eye white', 2), lips=thick, wide=2 * h.w(.12), nose=.5 - h.face['nose_z'], ears=span('ear.', 2), fold=h.local(.35, .2, True).y - h.local(.35, .2, False).y))
    for key, way in (('eye', -1), ('lips', -1)):
        v = [s[key] for s in seen]; expect(all(way * (b - a) > 0 for a, b in zip(v, v[1:])), f'{key} from teenager to elder: {v}')
    expect(seen[3]['lips'] < .8 * seen[0]['lips'], f'the lips of the old are not thinner: {seen[3]["lips"]:.4f} against {seen[0]["lips"]:.4f}')
    expect(seen[3]['ears'] > 1.1 * seen[1]['ears'], 'the ears of the old are not longer')
    expect(seen[3]['wide'] > 1.05 * seen[1]['wide'], f'the jaw line of the old does not sag: {seen[3]["wide"]:.3f} against {seen[1]["wide"]:.3f}')
    for age, deep in (('adult', False), ('elder', True)):
        h = f.Head(age=age); flat = f.Head(age=age, face={'fold': 0.0}); a = max(h.local(x, z, True).y - flat.local(x, z, True).y for x in (.2, .25, .3, .35, .4) for z in (.18, .2, .22, .24))
        expect((a > .006) == deep, f'{age}: the fold from nose to mouth is {a:.4f} deep')


@case('from 1 to 8 years each step has a narrower, longer and firmer lower face, and a grown jaw and nose are more than a teenager\'s')
def _():
    seen = []
    for age in (1, 2, 5, 8):
        reset(); h = f.Head(age=age); F = h.face
        seen.append(dict(jaw=h.w(.05), face=F['eye_z'], round=h.w(.035) / F['width'], nose=F['nose'], brow=F['brow_weight']))
    for key, way, least in (('jaw', -1, 1.03), ('face', 1, 1.02), ('round', -1, 1.05), ('nose', 1, 1.1), ('brow', 1, 1.07)):
        v = [s[key] for s in seen]; expect(all((b / a if way > 0 else a / b) >= least for a, b in zip(v, v[1:])), f'{key} at 1, 2, 5 and 8 years: {[round(x, 4) for x in v]}')
    reset(); under = [h.w(.035) - f.Head(age=h.age, face={'chin_round': 0.0}).w(.035) for h in [f.Head(age=a) for a in (1, 2, 5, 8)]]
    expect(under[0] > under[1] + .01 and under[1] > under[2] + .005 and under[2] > .01 and abs(under[3]) < 1e-9, f'the chin round from below at 1, 2, 5 and 8 years: {[round(x, 4) for x in under]}')
    reset(); teen, adult = f.Head(age='teenager'), f.Head(age='adult')
    expect(adult.w(.05) > 1.08 * teen.w(.05), f'jaw line: adult {adult.w(.05):.3f}, teenager {teen.w(.05):.3f}')       # drawn by eye, no source: the direction, with room to tell it
    rise = lambda h: f.Head(age=h.age, face={'bridge': 0.0}).local(0, .36 + h.face['nose_z'] - .30, True).y - h.local(0, .36 + h.face['nose_z'] - .30, True).y
    expect(rise(adult) > 1.3 * rise(teen), f'bridge of the nose: adult {rise(adult):.4f}, teenager {rise(teen):.4f}')


@case('a young child is round in the lower face and an adult is not')
def _():
    reset(); child, adult, flat = f.Head(age='infant'), f.Head(age='adult'), f.Head(age='infant', face={'cheek_fullness': 0.0})
    expect(child.w(.15) > flat.w(.15) + .04, f'the full cheeks of the infant: {child.w(.15):.3f}, without them {flat.w(.15):.3f}')
    expect(child.w(.15) > 1.15 * adult.w(.15), f'lower face, infant {child.w(.15):.3f}, adult {adult.w(.15):.3f}')


@case('fault: figure_check.face reports a face that is the wrong age, only where something was measured')
def _():
    h, P = whole(); r = fc.face(h, P, age='adult', quiet=True)
    expect(flagged(r['notes'], 'as wide as it is high') and flagged(r['notes'], 'eyes this low') and set(r['limits']) == {'width', 'eyes'}, f'the plain head as an adult: {r}')
    expect(not fc.face(h, P, quiet=True)['notes'], 'no age, no age limits')
    h, P = whole(age='adult'); r = fc.face(h, P, age=8, quiet=True); expect(flagged(r['notes'], 'where grown people have them'), f'an adult face on a child of 8: {r}')
    for age in (2, 5, 11, 13): r = fc.face(h, P, age=age, quiet=True); expect(not r['notes'] and not r['limits'], f'at {age} nothing was measured: {r}')
    h, P = whole(); r = fc.face(h, P, age=15, quiet=True); expect(flagged(r['notes'], 'wide') and not flagged(r['notes'], 'eyes'), f'15: the width is held, the eye line is not: {r}')
    r = fc.face(h, P, age=8, quiet=True); expect(not r['notes'] and r['limits'] == ['eyes'], f'the plain head is a sound child of 8: {r}')


@case('fault: figure_check.face reports torn and folded skin and drawn things that are sunk, loose or on each other')
def _():
    def got(h, P, word, what): r = fc.face(h, P, quiet=True); expect(flagged(r['notes'], word), f'{what}: {r["notes"]}')
    h, P = whole(); bm = bmesh.new(); bm.from_mesh(h.mesh.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.faces[100]], context='FACES_ONLY'); bm.to_mesh(h.mesh.data); bm.free()
    got(h, P, 'torn', 'a face deleted')
    h, P = whole()
    for v in h.mesh.data.vertices:
        if v.co.z > .9 and v.co.y < 0: v.co.y += .6
    got(h, P, 'folded', 'the brow pushed through the back')
    h, P = whole()
    for o in P:
        if o.name.startswith('eye white'):
            for v in o.data.vertices: v.co.y += .05
    got(h, P, 'sunk into it', 'eye whites pushed in')
    h, P = whole()
    for o in P:
        if o.name == 'mouth':
            for v in o.data.vertices: v.co.y -= .15
    got(h, P, 'hanging off', 'a mouth in the air')
    h, P = whole()
    for o in P:
        if o.name.startswith('ear'):
            for v in o.data.vertices: v.co.x *= 1.3
    got(h, P, 'does not touch', 'ears moved out')
    reset(); h = f.Head(1.0); m = mats()
    got(h, f.eyes(h, m, x=.07), 'meet over the nose', 'eyes close together'); got(h, f.eyes(h, m, brow=-.05), 'lies on its eye', 'brows over no height')
    got(h, f.eyes(h, m, x=.09, z=.31, width=.18) + f.nose(h, m['line']), 'nose lies on an eye', 'eyes down at the nose')
    got(h, f.nose(h, m['line'], z=.22) + f.mouth(h, m, z=.24), 'reaches the nose', 'a mouth over the nose')


@case('fault: figure_check.face takes one wrong eye, iris off its eye, swallowed ears and a mouth on the chin')
def _():
    def got(h, P, word, what): r = fc.face(h, P, quiet=True); expect(flagged(r['notes'], word), f'{what}: {r["notes"]}')
    def move(P, names, by, part=lambda p: True):
        for o in P:
            if o.name in names:
                for v in o.data.vertices:
                    if part(v.co): v.co += Vector(by)
    h, P = whole(); move(P, ('eye white.R',), (0, .05, 0)); got(h, P, 'eye white.R', 'the right eye alone pushed in')
    h, P = whole(); move(P, ('brow.R',), (0, 0, -.14)); got(h, P, 'brow.R lies on its eye', 'the right brow alone on its eye')
    h, P = whole(); move(P, ('iris.L', 'iris top.L', 'pupil.L'), (.09, 0, 0)); got(h, P, 'lies off its eye', 'iris and pupil beside the white')
    h, P = whole(); move(P, ('ear.L', 'ear.R'), (0, 0, 0))
    for o in P:
        if o.name.startswith('ear.'):
            for v in o.data.vertices: v.co.x *= .82
    got(h, P, 'swallowed', 'ears pushed into the head')
    h, P = whole(); h2 = f.mouth(h, mats(), z=.05); got(h, h2, 'on the chin', 'a mouth at z .05')
    h, P = whole(); move(P, ('mouth',), (0, .02, 0), lambda p: p.x < -.015); got(h, P, 'sunk into it', 'a third of the mouth pushed in')
    h, P = whole(); move(P, ('mouth',), (0, -.09, 0)); got(h, P, 'hanging off', 'a mouth .09 in the air')


@case('fault: figure_check.face holds its three limits where they are said to be')
def _():
    for kw, age, word, noted in ((dict(width=.955), 15, 'as wide', False), (dict(width=.975), 15, 'as wide', True), (dict(eye_z=.44, width=.9), 'adult', 'eyes this low', False),
                                 (dict(eye_z=.42, width=.9), 'adult', 'eyes this low', True), (dict(eye_z=.465), 8, 'grown people', False), (dict(eye_z=.475), 8, 'grown people', True)):
        h, P = whole(face=kw); r = fc.face(h, P, age=age, quiet=True); expect(flagged(r['notes'], word) == noted, f'{kw} at {age}: {r["width"]:.3f}, {r["eye_z"]:.3f}, {r["notes"]}')


@case('figure_check.face says nothing new of a head that was turned, moved, scaled or hung on a posed head bone, and leaves out what figure did not make')
def _():
    def judge(h, P, what, width):
        r = fc.face(h, P, age='adult', quiet=True); expect(not r['notes'], f'{what}: {r["notes"]}'); near(r['width'], width, 1e-3, f'{what}: width')
    h, P = whole(.24, (0, 0, 1.4), age='adult'); width = fc.face(h, P, quiet=True)['width']
    T = Matrix.Translation((.4, -.3, .2)) @ Euler((.3, -.2, .9)).to_matrix().to_4x4() @ Matrix.Scale(2, 4)
    for o in [h.mesh, *P]: o.matrix_world = T
    judge(h, P, 'turned, moved and scaled', width)
    h, P = whole(.24, (0, 0, 1.4), age='adult')
    arm = bpy.data.armatures.new('a'); rig = bpy.data.objects.new('rig', arm); bpy.context.scene.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT'); b = arm.edit_bones.new('head'); b.head, b.tail = (0, 0, 1.4), (0, 0, 1.64); bpy.ops.object.mode_set(mode='OBJECT'); bpy.context.view_layer.update()
    for o in [h.mesh, *P]:
        was = o.matrix_world.copy(); o.parent, o.parent_type, o.parent_bone = rig, 'BONE', 'head'; bpy.context.view_layer.update(); o.matrix_world = was
    bone = rig.pose.bones['head']; bone.rotation_mode = 'XYZ'; bone.rotation_euler = (.2, .6, -.3); bpy.context.view_layer.update()
    judge(h, P, 'on a posed head bone', width)
    mat = bpy.data.materials.new('x'); extra = [f.lock('bun', [(0, .6, 1.6), (0, .8, 1.7), (0, .9, 1.6)], .1, material=mat)]
    for name in ('glasses', 'earring.L', 'beard'): o = extra[0].copy(); o.data = o.data.copy(); o.name = name; bpy.context.scene.collection.objects.link(o); extra.append(o)
    r = fc.face(h, P + extra, quiet=True); expect(not r['notes'] and set(r['left_out']) == {'bun', 'glasses', 'earring.L', 'beard'}, f'{r}')


@case('a face is saved and loaded again: the same face on another size of head')
def _():
    path = out('face.json'); h, P = whole(age='middle age', face={'eye_tilt': -3.0}); f.save_face(h, path)
    d = f.load_face(path); expect(d == h.face, 'what was loaded is not what was saved')
    a = sig([h.mesh] + P); h2, P2 = whole(face=d); same(sig([h2.mesh] + P2), a, 'loaded')
    h3, _ = whole(2.0, face=d, age='infant'); expect(h3.face == h.face, 'a saved face gives way to an age')
    with open(path) as fh: d_ = json.load(fh)
    expect(d_['age'] == 'middle age' and d_['version'] == 1 and d_['format'] == 'figure face' and d_['plain'] is False, f'what the file says of itself: {d_.keys()}')
    head = '{"format": "figure face", "version": 1, '
    for text, word in ((head + '"face": {"beard": 1}}', 'beard'), (head + '"face": {"lid": 7}}', 'outside'), ('{"format": "figure face", "version": 2, "face": {}}', 'version 2'), ('{"face": {}}', 'not a face'), ('{"eyes": 1}', 'not a face'), ('[1]', 'not a face')):
        with open(path, 'w') as fh: fh.write(text)
        try: f.load_face(path)
        except ValueError as e: expect(word in str(e), f'{text}: {e}')
        else: raise AssertionError(f'{text} was loaded')
    reset()
    try: f.save_face({'lid': 5}, path)
    except ValueError: pass
    else: raise AssertionError('a face outside the ranges was saved')


@case('a plain head comes back plain, the age comes back, and a file that cannot be written or read is not lost or guessed at')
def _():
    path = out('plain.json')
    def all_of(h):
        m = mats(); return sig([h.mesh] + f.eyes(h, m, open=.5) + f.ears(h, m['line']) + f.hair(h, m['line'], length=.4))
    reset(); h = f.Head(1.0, jaw=.35, cheeks=.5); a = all_of(h); f.save_face(h, path)
    reset(); d = f.load_face(path); h2 = f.Head(1.0, face=d); expect(d.plain and d.age is None and not h2.face_given, 'a plain head is not plain again'); same(all_of(h2), a, 'plain, loaded')
    reset(); f.save_face(f.Head(1.0, face=f.load_face(path)), path); expect(f.load_face(path).plain, 'saved a second time')
    d = f.load_face(path); d['lid'] = .5; reset(); expect(f.Head(1.0, face=d).face_given, 'a plain face that was changed is still taken for plain')
    reset(); expect(f.Head(1.0, face=f.load_face(path), age=30).face_given, 'beside an age')
    reset(); h = f.Head(1.0, age=np.int64(30), face={'lid': np.float32(.25)}); f.save_face(h, path); d = f.load_face(path); expect(d.age == 30 and abs(d['lid'] - .25) < 1e-6, f'numpy numbers: {d.age}, {d["lid"]}')
    reset(); expect(f.Head(1.0, face=d).age == 30, 'the head does not say the age of its file')
    with open(path, 'rb') as fh: good = fh.read()
    reset(); h = f.Head(1.0, age=30); h.age = object()
    try: f.save_face(h, path)
    except TypeError: pass
    with open(path, 'rb') as fh: expect(fh.read() == good, 'a file that could not be written again was cut short')
    swap = os.replace
    def broken(*a): raise OSError('the disk is full')
    os.replace = broken
    try: f.save_face(f.Head(1.0, age=50), path)
    except OSError: pass
    finally: os.replace = swap
    with open(path, 'rb') as fh: expect(fh.read() == good, 'the file was written over before the new one was complete')
    for bad in (b'', good[:40], bytes([137, 80, 78, 71, 13, 10]), good.replace(b'"lid": 0.25', b'"lid": true')):
        with open(path, 'wb') as fh: fh.write(bad)
        try: f.load_face(path)
        except ValueError as e: expect(path in str(e), f'{bad[:20]}: the file is not named: {e}')
        else: raise AssertionError(f'{bad[:20]} was loaded')
    with open(path, 'wb') as fh: fh.write(bytes([0xef, 0xbb, 0xbf]) + good)
    expect(f.load_face(path)['lid'] == .25, 'a byte order mark')


@case('fault: figure_check.face says what is missing, lopsided, off the middle, upside down or cannot be judged')
def _():
    def got(h, P, word, what): r = fc.face(h, P, quiet=True); expect(flagged(r['notes'], word), f'{what}: {r["notes"]}'); return r
    h, P = whole(); r = fc.face(h, [], age='adult', quiet=True)
    for word in ('no eyes given', 'no mouth given', 'no ears given'): expect(flagged(r['notes'], word), f'nothing given: {r["notes"]}')
    expect(r['eye_z'] is None and 'eyes' not in r['limits'], f'eyes judged without eyes: {r}')
    def moved(names, by, turn=None):
        h, P = whole(age='adult')
        for o in P:
            if o.name in names:
                for v in o.data.vertices: v.co += Vector(by)
        return h, P
    h, P = whole(age='adult'); got(h, [o for o in P if not o.name.endswith('.R') or not o.name.startswith('eye white')], 'only one of two', 'one eye missing')
    got(*moved(('brow.L',), (0, 0, .12)), 'differ: brow', 'one brow higher')
    got(*moved(('lash.L',), (0, 0, -.08)), 'lash.L lies under its eye', 'a lash under the eye')
    got(*moved(('mouth',), (.12, 0, 0)), 'off the middle', 'a mouth to the side')
    got(*moved(('ear.L', 'ear.R'), (0, 0, .25)), 'ears sit beside', 'ears too high')
    h, P = whole(age='adult')
    for o in P:
        if o.name.startswith('ear'):
            zs = [v.co.z for v in o.data.vertices]
            for v in o.data.vertices: v.co.z = min(zs) + max(zs) - v.co.z
    got(h, P, 'upside down', 'ears turned over')
    h, P = whole(age='adult'); got(h, f.mouth(h, mats(), width=.5), 'wider than', 'a mouth .5 wide')
    h, P = whole(age='adult'); bpy.ops.object.select_all(action='DESELECT')
    for o in P:
        if not o.name.startswith('ear'): o.select_set(True)
    first = [o for o in P if o.name == 'eye white.L'][0]; bpy.context.view_layer.objects.active = first; bpy.ops.object.join()
    r = got(h, [first] + [o for o in bpy.data.objects if o.name.startswith('ear')], 'several drawings in one object', 'all drawings joined'); expect(not flagged(r['notes'], 'meet over the nose'), f'{r["notes"]}')
    h, P = whole(age='adult'); bpy.ops.object.select_all(action='DESELECT'); mat = bpy.data.materials.new('x'); extra = f.lock('body', [(0, 0, -1), (0, 0, -.5), (0, 0, 0)], .3, material=mat)
    extra.select_set(True); h.mesh.select_set(True); bpy.context.view_layer.objects.active = h.mesh; bpy.ops.object.join()
    r = got(h, P, 'could not be measured', 'a head joined to a body'); expect(r['width'] is None and not flagged(r['notes'], 'wide'), f'{r["notes"]}')


@case('fault: figure_check.face looks at both eyes and every layer of them, at the creases, and grades and lists what it finds')
def _():
    def got(h, P, word, what): r = fc.face(h, P, quiet=True); expect(flagged(r['notes'], word), f'{what}: {r["notes"]}'); return r
    def move(P, name, by):
        for o in P:
            if o.name == name:
                for v in o.data.vertices: v.co += Vector(by)
    h, P = whole(age='adult'); a = fc.face(h, P, quiet=True)['eye_z']; move(P, 'eye white.R', (0, 0, .02)); near(fc.face(h, P, quiet=True)['eye_z'], a + .01, 2e-3, 'the eye line is the mean of both eyes')
    for part in ('pupil.R', 'iris top.L', 'iris light.R'):
        h, P = whole(); move(P, part, (.12, 0, 0)); got(h, P, f'{part[:-2]}.{part[-1]} lies off its eye', f'{part} beside the white')
    h, P = whole(age='middle age'); r = fc.face(h, P, quiet=True); expect(not r['left_out'], f'parts of figure left out: {r["left_out"]}')
    move(P, 'crease.L', (0, .05, 0)); got(h, P, 'crease.L', 'a crease under the skin')
    h, P = whole()
    for v in h.mesh.data.vertices:
        if v.co.z > .9 and v.co.y < 0: v.co.y += .6
    r = got(h, P, 'folded', 'the brow pushed through the back'); expect([n.severity for n in r['notes'] if 'folded' in n] == ['must fix'], 'a folded skin must be fixed')
    h, P = whole(); by = {o.name: [v.co for v in o.data.vertices] for o in P}
    for side in ('.L', '.R'):       # down to .012 of air over the eye, column by column, as the check looks
        air = min(b.z - max(w.z for w in by['eye white' + side] if abs(w.x - b.x) < .012) for b in by['brow' + side] if any(abs(w.x - b.x) < .012 for w in by['eye white' + side]))
        move(P, 'brow' + side, (0, 0, .012 - air))
    r = fc.face(h, P, quiet=True); expect(not flagged(r['notes'], 'brow'), f'a brow with a little air under it: {r["notes"]}')
    h, P = whole(); mat = bpy.data.materials.new('x'); extra = f.lock('beard', [(0, -.5, 0), (0, -.55, -.1), (0, -.5, -.2)], .1, material=mat); said = io.StringIO()
    with contextlib.redirect_stdout(said): fc.face(h, P + [extra])
    expect('not judged: beard' in said.getvalue(), f'what is left out is not said: {said.getvalue()}')


@case('figure_check.face stays quiet after Set Origin and Apply Transform')
def _():
    def do(objs, op):
        bpy.context.view_layer.update(); bpy.ops.object.select_all(action='DESELECT')
        for o in objs: o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if op == 'origin': bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='MEDIAN'); return
        for o in objs:
            if op == 'turn': o.rotation_euler.z = .5
            if op == 'move': o.location.z -= .3
            if op == 'scale': o.scale = (2, 2, 2)
            if op == 'mirror': o.scale = (-1, 1, 1)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for age in ('infant', 'elder'):
        for op, whom in (('origin', 'head'), ('origin', 'all'), ('turn', 'all'), ('move', 'all'), ('scale', 'all'), ('mirror', 'all')):
            h, P = whole(.24, (0, 0, 1.4), age=age); width = fc.face(h, P, quiet=True)['width']; do([h.mesh] if whom == 'head' else [h.mesh, *P], op)
            r = fc.face(h, P, age=age, quiet=True); expect(not r['notes'], f'{age}, {op} on {whom}: {r["notes"]}'); near(r['width'], width, 2e-3, f'{age}, {op}: width')


@case('what expressions() takes by default is what the head has')
def _():
    def keys(P): return {(o.name, k.name): [tuple(round(c, 5) for c in p.co) for p in k.data] for o in P if o.data.shape_keys for k in o.data.shape_keys.key_blocks}
    reset(); h = f.Head(1.0, age='elder'); a = keys(f.expressions(h, mats())); F = h.face
    reset(); h = f.Head(1.0, age='elder')
    b = keys(f.expressions(h, mats(), eye=dict(x=F['eye_x'], z=F['eye_z'], width=F['eye_width'], height=F['eye_height'], tilt=F['eye_tilt'], open=1 - .4 * F['lid'], brow=F['brow_height']),
                           lips=dict(z=F['mouth_z'], width=F['mouth_width'], smile=F['mouth_curve'])))
    odd = [k for k in a if a[k] != b.get(k)]; expect(set(a) == set(b) and not odd, f'different by default: {odd[:6]}')


@case('expressions and blinks work on every age')
def _():
    for age in f.AGES:
        reset(); h = f.Head(1.0, age=age); P = f.expressions(h, mats())
        keys = {k.name for o in P if o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:]}; expect(keys == set(f.EXPRESSIONS), f'{age}: {sorted(keys)}')
        def tall(side):
            dg = bpy.context.evaluated_depsgraph_get(); z = [v.co.z for o in P if o.name.startswith('eye white') and o.name.split('.')[1] == side for v in o.evaluated_get(dg).data.vertices]
            return max(z) - min(z)
        open_ = tall('L'), tall('R'); near(open_[0], f.face_of(age)['eye_height'] * (1 - .4 * f.face_of(age)['lid']) * .9, .02, f'{age}: the open eye')
        def mean(word, side=''):
            dg = bpy.context.evaluated_depsgraph_get(); c = [v.co for o in P if o.name.split('.')[0] == word and o.name.endswith(side) for v in o.evaluated_get(dg).data.vertices]
            return sum(p.z for p in c) / len(c)
        lip = [v.co.x for o in P if o.name == 'mouth' for v in o.data.vertices]; near(max(lip) - min(lip), h.face['mouth_width'], .005, f'{age}: the width of the mouth at rest')
        f.express(P, {'blink.L': 1}); near(mean('eye white', 'L'), h.face['eye_z'] - .16 * h.face['eye_height'], .025, f'{age}: where the closed eye lies'); expect(tall('L') < .35 * open_[0], f'{age}: the eye did not close ({tall("L"):.3f} of {open_[0]:.3f})'); near(tall('R'), open_[1], 1e-6, f'{age}: the other eye')
        brows = [o for o in P if o.name.startswith('brow')]; z = lambda: sum(v.co.z for o in brows for v in o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices)
        f.express(P, {}); a = z(); f.express(P, {'brows up': 1}); near((z() - a) / sum(len(o.data.vertices) for o in brows), .12 * .42, .004, f'{age}: how far the brows rise')


@case('the face of an age leaves in a .glb with its morph targets')
def _():
    for age in ('infant', 'elder'):
        reset(); h = f.Head(.2, age=age, material=bpy.data.materials.new('skin')); P = f.expressions(h, mats()) + f.ears(h, h.mesh.data.materials[0])
        path = out(f'face_{age}.glb'); bpy.ops.export_scene.gltf(filepath=path, export_format='GLB')
        probs = gltf_problems(path); expect(not probs, f'{age}: {probs}')
        was = {k.name for o in P if o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:]}
        reset(); bpy.ops.import_scene.gltf(filepath=path)
        got = {k.name for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:]}
        expect(got == was, f'{age}: morph targets that came back: {sorted(got)}')


main()
