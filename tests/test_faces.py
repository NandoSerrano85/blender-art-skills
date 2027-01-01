"""blender-character-modeling: the head by age and its named face controls (figure.CONTROLS, face_of, save_face, figure_check.face).
"""
import json, os
from harness import HERE, case, expect, near, flagged, reset, out, gltf_problems, main, use
use('blender-character-modeling')
import bpy, bmesh
from mathutils import Vector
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
    # fixtures/head_without_age.json: measured on figure.py of main before Head took age= (commit 2e07c4b), on Blender 5.3.1. A change to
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
    near(f.face_of(62.5)['lid'], (.35 + .75) / 2, 1e-9, 'lid half way from 50 to 75'); near(f.face_of(3.5)['eye_z'], .3765, 1e-9, 'eye_z half way from 2 to 5')
    near(f.face_of(95)['jowl'], 1, 1e-9, 'past 75 the elder'); near(f.face_of(45)['fold'], .05 + .4 * .5, 1e-9, 'fold half way from 40 to 50')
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


def sound(h, parts, what):
    r = fc.face(h, parts, quiet=True); expect(not r['notes'], f'{what}: {r["notes"]}')


@case('every control at both ends: it changes the face, and nothing tears, folds, crosses or leaves the skin')
def _():
    h, P = whole(); base = sig([h.mesh] + P)
    for name, (_, low, high, neutral, _) in f.CONTROLS.items():
        for v in (low, high):
            h, P = whole(face={name: v}); sound(h, P, f'{name}={v}')
            if v != neutral: expect(sig([h.mesh] + P) != base, f'{name}={v} changes nothing')
    for end in (1, 2): h, P = whole(face={k: v[end] for k, v in f.CONTROLS.items()}); sound(h, P, f'every control at its {"lowest" if end == 1 else "highest"}')


@case('every control at both ends on the youngest and the oldest face, and on the ages between', slow=True)
def _():
    for age in f.AGES:
        for name, (_, low, high, _, _) in f.CONTROLS.items():
            if age not in ('infant', 'teenager', 'elder') and name not in ('chin', 'ear_z', 'cheeks', 'cheek_fullness', 'cheekbone'): continue
            for v in (low, high): h, P = whole(age=age, face={name: v}); sound(h, P, f'{age}, {name}={v}')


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
    for age in ('infant', 'adult'):
        reset(); h = f.Head(1.0, age=age); m = bpy.data.materials.new('hair')
        low = lambda **kw: sum(v.co.z for o in f.hair(h, m, **kw) if o.name.startswith('fringe') for v in o.data.vertices) / sum(len(o.data.vertices) for o in f.hair(h, m, **kw) if o.name.startswith('fringe'))
        up = h.face['eye_z'] - .40; got = low() - low(fringe_z=.52); expect(got * up > 0 and abs(got) > .5 * abs(up), f'{age}: the fringe moved {got:.3f} for eyes {up:.3f} higher')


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
        seen.append(dict(jaw=h.w(.05), face=F['eye_z'], chin=-h.front(.06) / F['depth'], nose=F['nose'], brow=F['brow_weight']))
    for key, way, least in (('jaw', -1, 1.04), ('face', 1, 1.02), ('chin', 1, 1.003), ('nose', 1, 1.1), ('brow', 1, 1.15)):
        v = [s[key] for s in seen]; expect(all((b / a if way > 0 else a / b) >= least for a, b in zip(v, v[1:])), f'{key} at 1, 2, 5 and 8 years: {[round(x, 4) for x in v]}')
    reset(); teen, adult = f.Head(age='teenager'), f.Head(age='adult')
    expect(adult.w(.05) > 1.2 * teen.w(.05), f'jaw line: adult {adult.w(.05):.3f}, teenager {teen.w(.05):.3f}')
    rise = lambda h: f.Head(age=h.age, face={'bridge': 0.0}).local(0, .36 + h.face['nose_z'] - .30, True).y - h.local(0, .36 + h.face['nose_z'] - .30, True).y
    expect(rise(adult) > 1.5 * rise(teen), f'bridge of the nose: adult {rise(adult):.4f}, teenager {rise(teen):.4f}')


@case('a young child is round in the lower face and an adult is not')
def _():
    reset(); child, adult = f.Head(age='infant'), f.Head(age='adult')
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


@case('a face is saved and loaded again: the same face on another size of head')
def _():
    path = out('face.json'); h, P = whole(age='middle age', face={'eye_tilt': -3.0}); f.save_face(h, path)
    d = f.load_face(path); expect(d == h.face, 'what was loaded is not what was saved')
    a = sig([h.mesh] + P); h2, P2 = whole(face=d); same(sig([h2.mesh] + P2), a, 'loaded')
    h3, _ = whole(2.0, face=d, age='infant'); expect(h3.face == h.face, 'a saved face gives way to an age')
    for text, word in (('{"face": {"beard": 1}}', 'beard'), ('{"face": {"lid": 7}}', 'outside'), ('{"eyes": 1}', 'not a face'), ('[1]', 'not a face')):
        with open(path, 'w') as fh: fh.write(text)
        try: f.load_face(path)
        except ValueError as e: expect(word in str(e), f'{text}: {e}')
        else: raise AssertionError(f'{text} was loaded')
    reset()
    try: f.save_face({'lid': 5}, path)
    except ValueError: pass
    else: raise AssertionError('a face outside the ranges was saved')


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
