"""blender-character-modeling: a head from level cuts (figure.Head.from_cuts, profile, uv_mm, millimetres), the proportions of a drawn face
(figure_check.face with table=, far_eye), and the egg normals of toon.round_normals on it. The drawing it builds from is our own.
"""
SECONDS = 130
import contextlib, io, json, math, os
from harness import HERE, case, expect, near, flagged, reset, out, main, use
use('blender-character-modeling', 'blender-cel-shading')
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import figure as f, figure_check as fc, mesh_check, toon
import eye_set as es
from make_head_main import BUILDS, measure
from make_head_cuts import measure as chosen

MM = 240        # the head of the drawing, chin to crown without hair, in millimetres
# The front and side drawing, in millimetres: height, half width, depth before and behind the middle, y of the widest place, exponent.
FRONT = [(0, 3, 80, -70, -74, 2.3), (5, 15, 86, -59, -65, 2.3), (30, 46, 92, -5, -40, 2.35), (62, 66, 94, 47, -15, 2.35), (92, 76, 96, 80, 1, 2.8), (122, 83, 99, 99, 10, 2.35),
         (140, 86, 101, 104, 13, 2.35), (160, 87, 99, 105, 15, 2.35), (180, 85, 93, 101, 16, 2.35), (199, 79, 83, 91, 16, 2.35), (214, 68, 69, 78, 16, 2.35), (226, 53, 51, 64, 15, 2.35),
         (234, 37, 33, 49, 13, 2.35), (238, 23, 19, 35, 12, 2.35), (240, 3, -6, 12, 8, 2.35)]
# The side line of nose, lips and chin: y (forward is negative), height, and how far to each side it still shows.
SIDE = [(-82, 4, 14), (-91, 14, 18), (-92, 24, 18), (-94, 29, 14), (-94, 34, 16), (-93, 40, 12), (-96, 46, 10), (-102, 60, 8), (-106, 63, 7), (-99, 68, 7), (-97, 84, 8), (-97, 100, 8)]
ROWS = [(z / MM, w / MM, front / MM, back / MM, widest / MM, n) for z, w, front, back, widest, n in FRONT]
LINE = [(y / MM, z / MM, wide / MM) for y, z, wide in SIDE]
# where the drawn face lies: the forms stand by it
PLACES = {'eye_x': 40 / MM, 'eye_z': 92 / MM, 'eye_width': 42 / MM, 'eye_height': 27 / MM, 'nose_z': 61 / MM, 'mouth_z': 33 / MM, 'mouth_width': .07}
FAR = .530      # what far_eye reads on the drawing
COARSE = dict(segments=64, levels=48)      # for the cases that build many heads
SEEN = .05      # mm of a 240 mm head: two flat sheets that cross by less look the same (the standard head's curved face gives up to .03)
MATS = ('white', 'iris', 'iris_low', 'pupil', 'glint', 'lash', 'brow', 'line', 'inside', 'tongue', 'fold')


def mats(): return {k: bpy.data.materials.new(k) for k in MATS}


def build(*a, **kw):
    """Head.from_cuts without its search for folds (half a second a head), for the cases that build many heads and are about other things."""
    keep = mesh_check.self_hits; mesh_check.self_hits = lambda *a, **k: {'inside': 0}
    try: return f.Head.from_cuts(*a, **kw)
    finally: mesh_check.self_hits = keep


def drawn(rows=ROWS, eyes={}, mouth={}, nose={}, ears={}, form=None, line=LINE, **head):
    """The head of the drawing with its face, everything placed in millimetres."""
    reset(); h = build(rows, profile=line, face=PLACES, form=form, **head); m = mats()
    parts = (f.eyes(h, m, **{'x': 40, 'z': 92, 'width': 42, 'height': 26, 'brow': 34, 'mm': True, **eyes})
             + f.mouth(h, m, **{'z': 32, 'width': 16, 'mm': True, **mouth}) + f.nose(h, m['line'], **{'z': 61, 'mm': True, **nose})
             + f.ears(h, m['line'], **{'z': .375, 'size': .19, **ears}))
    return h, parts


def hit(h, x, y, z, way):
    """Where a ray meets the skin, in head heights."""
    o = h.at + Vector((x, y, z)) * h.size - Vector(way) * 2
    ok, p, _, _ = h.mesh.ray_cast(o, Vector(way)); expect(ok, f'no skin at {x}, {y}, {z}')
    return (p - h.at) / h.size


def refused(words, call):
    try: call()
    except ValueError as e: expect(all(w in str(e) for w in words), f'the refusal says {e}, not {words}'); return
    raise AssertionError(f'not refused: {words}')


@case('heads of the calls that were there before from_cuts have the points, faces and normals of main')
def _():
    with open(os.path.join(HERE, 'fixtures', 'head_main.json')) as fh: was = json.load(fh)
    expect([r['build'] for r in was] == json.loads(json.dumps(BUILDS)), 'the fixture is of other builds')
    for r in was:
        reset(); now = measure(f.Head(**{k: tuple(v) if k == 'at' else v for k, v in r['build'].items()})); what = str(r['build'])
        expect(now['points'] == r['points'] and now['faces'] == r['faces'], f'{what}: points or faces')
        for a, b in zip(now['sums'], r['sums']): near(a, b, 2e-6 * r['points'], f'{what}: sum')
        for a, b in zip(now['some'], r['some']):
            for i, (u, v) in enumerate(zip(a, b)): near(u, v, 2e-6 if i < 3 else 2e-3, f'{what}: point or normal')


@case('from cuts: the built head has each row\'s half width and depths, and eases between them')
def _():
    reset(); h = f.Head.from_cuts(ROWS, size=MM / 1000, at=(0, 0, .5), form=0)
    for z, w, front, back, widest, _n in ROWS[1:-1]:
        near(hit(h, 0, 0, z, (0, 1, 0)).y * MM, -front * MM, 1, f'front at {z * MM:.0f} mm')
        near(hit(h, 0, 0, z, (0, -1, 0)).y * MM, back * MM, 1, f'back at {z * MM:.0f} mm')
        near(hit(h, 0, widest, z, (-1, 0, 0)).x * MM, w * MM, 1, f'half width at {z * MM:.0f} mm')
        near(-hit(h, 0, widest, z, (1, 0, 0)).x * MM, w * MM, 1, f'half width on the other side at {z * MM:.0f} mm')
    for z in (r_[0] for r_ in ROWS): expect(any(abs(p.z - z) < 1e-6 for p in h.shape), f'no ring of points at the row of {z * MM:.0f} mm')
    z = (ROWS[4][0] + ROWS[5][0]) / 2; x = hit(h, 0, ROWS[4][4], z, (-1, 0, 0)).x * MM
    expect(ROWS[4][1] * MM < x < ROWS[5][1] * MM, f'half way between two rows the half width is {x:.1f} mm')
    expect(not mesh_check.self_hits(h.mesh, quiet=True)['inside'], 'the skin passes through itself')
    flat, round_ = (h.local(math.radians(45), z_).x / h.w(z_) for z_ in (92 / MM, 5 / MM))
    expect(flat > round_ + .025, f'at 45 degrees the cut at the eyes reaches {flat:.2f} of its width and the one at the chin {round_:.2f}: the exponent is lost')
    zs = sorted({round(p.z, 5) for p in h.shape}); near_ = min(b - a for a, b in zip(zs, zs[1:])); expect(near_ > .0029, f'a ring {near_ * MM:.2f} mm from its neighbour')


@case('from cuts: the kit\'s own skull written as rows lies within 1 mm of Head(), and a cuts head gives its rows back')
def _():
    reset(); old = f.Head(); new = f.Head.from_cuts(old.cuts(), name='again', form=0)
    worst = 0
    for i in range(121):
        for j in range(72):
            p = old.at + old.local(6.283185 * j / 72, i / 120) * old.size
            worst = max(worst, (new.mesh.closest_point_on_mesh(p)[1] - p).length)
    expect(worst < .001, f'the skull from rows is {worst * 1000:.2f} mm off')
    expect(new.cuts() == old.cuts(), 'the rows that built a head are not the rows it gives')


@case('the soft forms: each moves the skin where it says, by its factor, and 0 leaves the bare rows')
def _():
    def front(x, z, **kw):
        reset(); h = build(ROWS, face=PLACES, **COARSE, **kw); return hit(h, x, 0, z, (0, 1, 0)).y * MM
    ex, ez, mz = PLACES['eye_x'], PLACES['eye_z'], PLACES['mouth_z']
    where = {'brow': (ex, ez + .11, -1), 'hollow': (ex, ez, 1), 'bridge': (0, PLACES['nose_z'] + .01, -1), 'cheek': (ex + .03, ez - .13, -1), 'muzzle': (0, mz + .035, -1),
             'lips': (0, mz + .015, -1), 'chin': (0, .045, -1), 'temple': (.30, ez + .08, 1), 'jaw': (.13, .11, 1)}
    expect(set(where) | {'fill'} == set(f.FORM), f'a form without a place here: {set(f.FORM) ^ set(where)}')
    for name, (x, z, way) in where.items():
        top = f._FORM_TOP.get(name, 2); none, one, two = (front(x, z, form={**dict.fromkeys(f.FORM, 0), name: k}) for k in (0, 1, top))
        expect((one - none) * way > .6, f'{name} moved the skin by {one - none:.2f} mm at its place')
        near(two - none, top * (one - none), .15, f'{name} at {top}')
    bare = front(ex, ez, form=0); near(bare, front(ex, ez, form=dict.fromkeys(f.FORM, 0)), 1e-6, 'form=0')
    expect(abs(front(ex, ez) - bare) > 2, 'no form is the default')
    expect(front(ex + .075, ez, form={'hollow': 2}) - front(ex + .075, ez, form={'hollow': 0}) > front(ex - .075, ez, form={'hollow': 2}) - front(ex - .075, ez, form={'hollow': 0}) + .5, 'the outer corner of the hollow is no deeper than the inner one')
    beside = (.115, mz + .02); off = front(*beside); filled = front(*beside, form={'fill': 1})
    brow = lambda x: front(x, ez + .11, form={**dict.fromkeys(f.FORM, 0), 'brow': 0}) - front(x, ez + .11, form={**dict.fromkeys(f.FORM, 0), 'brow': 2})
    expect(brow(0) < .7 * brow(ex), f'the brow is as strong over the nose ({brow(0):.2f} mm) as over an eye ({brow(ex):.2f} mm)')
    expect(off - filled > .6, f'fill moved the skin beside the mouth by {off - filled:.2f} mm')
    near(front(*beside, form=1), off, 1e-6, 'one factor for all leaves fill out'); near(front(0, mz + .02, form={'fill': 1}), front(0, mz + .02), .3, 'fill at the middle line')
    refused(('no form called', 'nostril'), lambda: f.Head.from_cuts(ROWS, form={'nostril': 1}))
    refused(('factor',), lambda: f.Head.from_cuts(ROWS, form={'cheek': 5}))
    refused(('factor',), lambda: f.Head.from_cuts(ROWS, form=-1))


@case('a face that is one slab between brows and mouth is named, and one with form is not')
def _():
    h, parts = drawn(**COARSE); r = fc.face(h, parts, table='anime', quiet=True)
    expect(not flagged(r['notes'], 'smooth curve') and r['table']['relief'] > .008, f'the drawing: {r["table"]["relief"]}')
    for what, kw in (('the bare rows', dict(form=0)), ('the bare rows with a side line', dict(form=0, line=LINE))):
        h, parts = drawn(**kw, **COARSE); got = fc.face(h, parts, table='anime', quiet=True)
        expect(flagged(got['notes'], 'smooth curve', 'flat slab'), f'{what}: {got["table"]["relief"]}')
    reset(); old = f.Head(); rows = [r_[:5] + (2.35 + 1.65 * math.exp(-((r_[0] - .42) / .22) ** 2),) for r_ in old.cuts()]
    reset(); h = f.Head.from_cuts(rows, form=0); m = mats(); slab = fc.face(h, f.eyes(h, m) + f.mouth(h, m), table='anime', quiet=True)
    expect(flagged(slab['notes'], 'smooth curve'), f'the head of the first sheet: {slab["table"]["relief"]}')


@case('the side line: the middle of the face goes through it, it fades out sideways, and profile() does the same later')
def _():
    reset(); bare = f.Head.from_cuts(ROWS); h = f.Head.from_cuts(ROWS, profile=LINE, name='lined')
    for y, z, wide in LINE[1:-1]:
        near(hit(h, 0, 0, z, (0, 1, 0)).y * MM, y * MM, 1, f'the side line at {z * MM:.0f} mm')
        near(hit(h, wide * 1.3, 0, z, (0, 1, 0)).y, hit(bare, wide * 1.3, 0, z, (0, 1, 0)).y, .6 / MM, f'beside the line at {z * MM:.0f} mm')
    nose_ = lambda x: hit(bare, x, 0, 63 / MM, (0, 1, 0)).y - hit(h, x, 0, 63 / MM, (0, 1, 0)).y
    expect(nose_(7 / MM * .9) < .2 * nose_(0), f'at the side of the line it still moves the skin by {nose_(7 / MM * .9) * MM:.1f} of {nose_(0) * MM:.1f} mm')
    near(h.point(0, 63 / MM).y, bare.point(0, 63 / MM).y, 1e-9, 'a point without features (hair) feels the nose')
    tip = hit(bare, 0, 0, 63 / MM, (0, 1, 0)).y; bare.profile(LINE); expect(hit(bare, 0, 0, 63 / MM, (0, 1, 0)).y < tip - 3 / MM, 'profile() did not move the skin')
    near(hit(bare, 0, 0, 63 / MM, (0, 1, 0)).y * MM, -106, 1.2, 'the tip of the nose after profile()')
    for a, b in zip(bare.mesh.data.vertices, bare.shape): expect((a.co - (bare.at + b * bare.size)).length < 1e-6, 'shape is not where the points are')
    reset(); old = f.Head(); old.profile([(-.36, .10, .06), (-.47, .30, .03), (-.41, .36, .03)])
    near(hit(old, 0, 0, .30, (0, 1, 0)).y, -.47, 1 / MM, 'the side line on a Head() of before')
    expect(fc.face(old, quiet=True)['width'] is not None, 'a head with a side line can no longer be measured')


@case('rows, side lines, ears and tables that make no sense are refused with what is wrong')
def _():
    def row(i, **kw):
        r = list(ROWS[i]); r[{'z': 0, 'w': 1, 'front': 2, 'back': 3, 'widest': 4, 'n': 5}[next(iter(kw))]] = next(iter(kw.values()))
        return ROWS[:i] + [tuple(r)] + ROWS[i + 1:]
    reset()
    refused(('at least 4',), lambda: f.Head.from_cuts(ROWS[:3]))
    refused(('not 6 numbers',), lambda: f.Head.from_cuts([r[:5] for r in ROWS]))
    refused(('not 6 numbers',), lambda: f.Head.from_cuts(row(2, w=float('nan'))))
    refused(('rise from 0',), lambda: f.Head.from_cuts(ROWS[1:]))
    refused(('rise from 0',), lambda: f.Head.from_cuts(ROWS[:4] + ROWS[3:]))
    refused(('half_width', 'millimetres'), lambda: f.Head.from_cuts(row(5, w=68)))
    refused(('half_width', 'under 1'), lambda: f.Head.from_cuts(row(5, w=1.2)))
    refused(('widest place',), lambda: f.Head.from_cuts(row(5, widest=-.6)))
    flat = list(ROWS[5]); flat[2:5] = [.2, -.2, -.2]; refused(('widest place',), lambda: f.Head.from_cuts(ROWS[:5] + [tuple(flat)] + ROWS[6:]))      # no depth at all
    refused(('exponent',), lambda: f.Head.from_cuts(row(5, n=40)))
    refused(('rise',), lambda: f.Head.from_cuts(ROWS, profile=LINE[::-1]))
    refused(('width',), lambda: f.Head.from_cuts(ROWS, profile=[(LINE[0][0], LINE[0][1], 0)] + LINE[1:]))
    refused(('millimetres',), lambda: f.Head.from_cuts(ROWS, profile=SIDE))
    refused(('millimetres',), lambda: f.Head.from_cuts(ROWS, profile=[(y, z, wide) for (y, _, _), (_, z, wide) in zip(SIDE, LINE)]))
    refused(('at least 3',), lambda: f.Head.from_cuts(ROWS).profile(LINE[:2]))
    refused(('ears=', 'tall'), lambda: f.Head.from_cuts(ROWS, ears={'tall': 1}))
    refused(('ear_z', 'outside'), lambda: f.Head.from_cuts(ROWS, ears={'z': .9}))
    h = f.Head.from_cuts(ROWS)
    refused(('dictionary',), lambda: fc.face(h, table='manga'))
    refused(('no line called', 'nose'), lambda: fc.face(h, table={'nose': (0, 1)}))


@case('millimetres place what head heights place, and the face mm map holds millimetres from the middle line and the chin')
def _():
    reset(); h = f.Head.from_cuts(ROWS, size=.3); m = mats(); near(h.mm(120), .4, 1e-9, 'mm')
    def all_(mm):
        k = (lambda v: v) if mm else h.mm
        made = (f.eyes(h, m, x=k(39), z=k(92), width=k(39), height=k(25), brow=k(34), lash=k(5), mm=mm) + f.mouth(h, m, z=k(32), width=k(16), x=k(2), mm=mm) + f.nose(h, m['line'], z=k(61), mm=mm)
                + [h.decal('blush', [(k(30), k(60)), (k(45), k(55)), (k(45), k(68))], m['line'], k(1), mm=mm), h.stroke('scar', [(k(20), k(60)), (k(30), k(50))], [k(1), k(2)], m['line'], k(1), mm=mm)])
        P = {o.name: [v.co.copy() for v in o.data.vertices] for o in made}
        for o in made: bpy.data.objects.remove(o)
        return P
    a, b = all_(True), all_(False)
    expect(set(a) == set(b) and all(len(a[k]) == len(b[k]) and max((p - q).length for p, q in zip(a[k], b[k])) < 1e-6 for k in a), 'mm=True draws something else')
    box = [v for v in a['eye white.L']]; near((min(v.x for v in box) + max(v.x for v in box)) * 500, 39, 1.5, 'middle of the left eye in mm')
    layer = h.uv_mm(); expect(layer.name == 'face mm', layer.name)
    for loop in list(h.mesh.data.loops)[::97]:
        p = h.mesh.data.vertices[loop.vertex_index].co - h.at; u = layer.data[loop.index].uv
        near(u[0], p.x * 1000, .01, 'u'); near(u[1], p.z * 1000, .01, 'v')
    expect(h.uv_mm() == layer or h.mesh.data.uv_layers.keys() == ['face mm'], 'a second call adds a second map')


@case('the proportions of a drawn face: off unless asked for, quiet on the drawing, and each line named when it is missed')
def _():
    h, parts = drawn(**COARSE); r = fc.face(h, parts, table='anime', quiet=True)
    expect(not flagged(r['notes'], 'drawn anime face'), f'the drawing itself: {r["notes"]}')
    expect(set(r['table']) == set(fc.ANIME), f'not measured: {set(fc.ANIME) - set(r["table"])}')
    for words, kw in (('the middle of the eyes', dict(eyes={'z': 110})), ('brows are', dict(eyes={'brow': 70})), ('tip of the nose', dict(nose={'z': 80})),
                      ('mouth is', dict(mouth={'z': 45})), ('one eye is', dict(eyes={'width': 30})), ('as high as', dict(eyes={'height': 38})),
                      ('between the eyes', dict(eyes={'x': 30})), ('ears end', dict(ears={'z': .45})), ('ears begin', dict(ears={'z': .29})),
                      ('face at the eyes', dict(rows=[(z, w * 1.2, *rest) for z, w, *rest in ROWS])),
                      ('face at the mouth', dict(rows=[r_ if r_[0] > 60 / MM else (r_[0], r_[1] * .7, *r_[2:]) for r_ in ROWS]))):
        h, parts = drawn(**kw, **COARSE); notes = fc.face(h, parts, table='anime', quiet=True)['notes']
        expect(flagged(notes, words, 'drawn anime face'), f'{words} is not named: {notes}')
        expect(not any(n.severity != 'note' for n in notes if 'drawn anime face' in n), 'a line of the table is more than a note')
    h, parts = drawn(eyes={'z': 110}, **COARSE)
    expect(not flagged(fc.face(h, parts, quiet=True)['notes'], 'drawn anime face') and 'table' not in fc.face(h, parts, quiet=True), 'the table is held without being asked for')
    expect(not flagged(fc.face(h, parts, table={'eyes_up': (.44, .48)}, quiet=True)['notes'], 'middle of the eyes'), 'limits of your own are not taken')
    expect(not flagged(fc.face(h, parts, table={'eyes_up': None}, quiet=True)['notes'], 'middle of the eyes'), 'a line left out is still held')


@case('the table holds the limits it was given, and large ears settings reach the face')
def _():
    limits = {k: v[:2] for k, v in fc.ANIME.items()}
    expect(limits == {'eyes_up': (.36, .40), 'brows_up': (.47, .53), 'nose_up': (.23, .29), 'mouth_up': (.115, .155), 'face_width': (.56, .70), 'mouth_width': (.57, .77), 'eye_width': (.22, .30),
                      'eye_shape': (.55, .72), 'eye_gap': (.85, 1.4), 'ear_top': (.45, .55), 'ear_bottom': (.21, .31), 'far_eye': (.46, 1.01), 'relief': (.005, 1.0)}, f'the limits are {limits}')
    reset(); h = f.Head.from_cuts(ears={'out': .5, 'size': .18}); expect(h.face['ear_out'] == .5 and h.face['ear_size'] == .18, f'ears= gave {h.face["ear_out"]}, {h.face["ear_size"]}')
    # the standard head and its near neighbours sit inside
    g = f.CUTS['grown']
    for what, k, eyes_ in (('the standard', 1.0, {}), ('5 % wider', 1.05, {}), ('eyes 43 mm', 1.0, {'width': 43 / MM})):
        reset(); h = build([(z, w * k, *r) for z, w, *r in g['rows']], face=g['face'], form=g['form']); m = mats()
        notes = fc.face(h, f.eyes(h, m, **eyes_) + f.mouth(h, m) + f.nose(h, m['line']) + f.ears(h, m['line']), table='anime', quiet=True)['notes']
        expect(not notes, f'{what}: {notes}')


@case('no proportion of the table is held against the kit\'s own heads of any age')
def _():
    for age in (None, 'infant', 'toddler', 'child', 'teenager', 'adult', 'elder'):
        reset(); h = f.Head(age=age); m = mats(); parts = f.eyes(h, m) + f.mouth(h, m) + f.nose(h, m['line']) + f.ears(h, m['line'])
        notes = fc.face(h, parts, age=age, quiet=True)['notes']
        expect(not notes, f'{age}: {notes}')


@case('the far eye: flat across the eyes keeps it, an exponent of 2 in every row fails the check')
def _():
    h, parts = drawn(); flat = fc.far_eye(h, parts)
    r = fc.face(h, parts, table='anime', quiet=True); expect(not flagged(r['notes'], 'far eye'), f'the flat face: {flat}')
    h, parts = drawn(rows=[r_[:5] + (2.0,) for r_ in ROWS]); round_ = fc.far_eye(h, parts)
    expect(flagged(fc.face(h, parts, table='anime', quiet=True)['notes'], 'far eye'), f'a round face keeps {round_} and passes')
    expect(round_ < flat - .1, f'round {round_}, flat {flat}')
    h, parts = drawn(); near(fc.far_eye(h, parts), FAR, .003, 'the far eye of the drawing, measured finely')
    h, parts = drawn(rows=[r_[:5] + (2.0,) for r_ in ROWS])
    near(fc.far_eye(h, parts, 0), 1, 1e-9, 'from the front'); expect(fc.far_eye(h, parts, 40) < round_ < fc.far_eye(h, parts, 20), 'a larger turn keeps more')
    expect(fc.far_eye(h, parts, 90) < .1, 'an eye behind the head is still seen')
    expect(fc.far_eye(h, []) is None, 'a width of no eye')


def cheek_edges(h, z, light):
    """How often light and shade change along the front of the face at height z."""
    me = h.mesh.data; me.update()
    normal = {l.vertex_index: Vector(n.vector) for l, n in zip(me.loops, me.corner_normals)}
    level = min((p.z for p in h.shape), key=lambda q: abs(q - z))
    row = sorted((i for i, p in enumerate(h.shape) if abs(p.z - level) < 1e-5 and p.y < 0 and h.face_mask(h.at + p * h.size, Vector((0, -1, 0))) > .99), key=lambda i: h.shape[i].x)
    lit = [normal[i].dot(light) > 0 for i in row]
    return sum(a != b for a, b in zip(lit, lit[1:]))


def sun(round_, up):
    a, e = math.radians(round_), math.radians(up); return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))


@case('egg normals: one shade edge across each cheek where the skin\'s own give more, and the back, the chin\'s underside and the .glb are kept')
def _():
    reset(); h = f.Head.from_cuts(ROWS, profile=LINE, face=PLACES); me = h.mesh.data
    own = [tuple(n.vector) for n in me.corner_normals]
    lights, heights = [sun(75, 10), sun(-75, 10), sun(45, 0), sun(45, 30)], (60 / MM, 63 / MM, 80 / MM, 96 / MM)
    before = max(cheek_edges(h, z, l) for z in heights for l in lights); expect(before > 1, f'the skin\'s own normals already give {before} edge')
    toon.round_normals(h.mesh, box=True, squash=(1, 1, 1.7), mask=h.face_mask)
    for z in heights:
        for l in lights: expect(cheek_edges(h, z, l) <= 1, f'{cheek_edges(h, z, l)} edges at {z * MM:.0f} mm')
    now = [Vector(n.vector) for n in me.corner_normals]
    kept = changed = 0
    for l, a, b in zip(me.loops, own, now):
        p = h.shape[l.vertex_index]; moved = (Vector(a) - b).length
        if p.y > .25: kept += 1; expect(moved < 2e-3, f'the back of the head was turned by {moved}')
        if p.y < -.3 and .3 < p.z < .5: changed += moved > .05
    expect(kept and changed, f'nothing compared: {kept}, {changed}')
    under = [l.index for l in me.loops if me.vertices[l.vertex_index].normal.z < -.9]
    expect(under and max((Vector(own[i]) - now[i]).length for i in under) < 2e-3, 'the underside of the chin was turned')
    near(h.face_mask(h.at + Vector((0, -.38, .4)) * h.size, Vector((0, -1, 0))), 1, 1e-9, 'mask on the front')
    near(h.face_mask(h.at + Vector((.25, h._mid(.4) - .125, .4)) * h.size, Vector((0, -1, 0))), 1, 1e-9, 'the mask is whole .12 head heights before the widest place')
    near(h.face_mask(h.at + Vector((.3, .2, .4)) * h.size, Vector((1, 0, 0))), 0, 1e-9, 'mask behind the jaw')
    path = out('egg.glb'); bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True)
    reset(); bpy.ops.import_scene.gltf(filepath=path); o = next(o for o in bpy.context.scene.objects if o.type == 'MESH'); o.data.update()
    got = {tuple(round(c, 4) for c in o.data.vertices[l.vertex_index].co): Vector(n.vector) for l, n in zip(o.data.loops, o.data.corner_normals)}
    reset(); h = f.Head.from_cuts(ROWS, profile=LINE, face=PLACES); toon.round_normals(h.mesh, box=True, squash=(1, 1, 1.7), mask=h.face_mask); me = h.mesh.data
    off = [(Vector(n.vector) - got[k]).length for l, n in zip(me.loops, me.corner_normals) if (k := tuple(round(c, 4) for c in me.vertices[l.vertex_index].co)) in got]
    expect(len(off) > .9 * len(me.loops) and sorted(off)[int(.99 * len(off))] < .03, f'the normals did not leave in the file: {len(off)} found, worst 1 % over {sorted(off)[int(.99 * len(off))]:.3f}')

    # the call the pages advise, on a fresh head
    reset(); g = f.Head.from_cuts(ROWS, profile=LINE, face=PLACES); toon.round_normals(g.mesh, box=True, squash=(1, 1, 1.7), mask=g.face_mask, amount=.6, smooth=40)     # as the pages advise
    for z in heights:
        for l in lights: expect(cheek_edges(g, z, l) <= 1, f'as advised: {cheek_edges(g, z, l)} edges at {z * MM:.0f} mm')


@case('round_normals: box takes the egg from the bounds, chin turns the lowest third down, widths bring the shade sooner at a height')
def _():
    def normals(**kw):
        reset(); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4); o = bpy.context.object
        for v in o.data.vertices: v.co.x *= 2
        toon.round_normals(o, **kw); o.data.update()
        return {v.index: (v.co.copy(), Vector(o.data.corner_normals[next(l.index for l in o.data.loops if l.vertex_index == v.index)].vector)) for v in o.data.vertices}
    plain, boxed, bent, wide = normals(), normals(box=True), normals(box=True, chin=.5), normals(box=True, widths=[(0, 1), (.5, 1), (.75, 2)])
    tall = normals(box=True, squash=(1, 1, 2)); expect(max((tall[i][1] - n).length for i, (_, n) in boxed.items()) > .1, 'squash= does nothing with box=True')
    for i, (p, n) in boxed.items():
        d = Vector((p.x / 2, p.y, p.z)).normalized(); expect((n - d).length < .01, f'box: {n} at {p}')
        if p.z > -.34: expect((bent[i][1] - n).length < .01, f'chin turned a point at height {p.z}')
        if -.9 < p.z < -.5 and p.y < -.5: expect(bent[i][1].z < n.z - .05, 'chin did not turn the chin down')
        if p.z < -.05: expect((wide[i][1] - n).length < .01, f'widths changed height {p.z}')
        if p.z > .55 and abs(p.x) > .5: expect(abs(wide[i][1].x) > abs(n.x) + .05, 'widths did not widen')
    expect(any((plain[i][1] - boxed[i][1]).length > .05 for i in plain), 'box changes nothing')


@case('round_normals: smooth takes the small waves out of the normals, under the mask and beside it')
def _():
    def normals(smooth):
        reset(); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4); o = bpy.context.object
        for i, v in enumerate(o.data.vertices): v.co *= 1.06 if i % 7 == 0 else 1
        o.data.shade_smooth()
        toon.round_normals(o, amount=.3, mask=lambda co, n: 1.0 if co.x > 0 else 0.0, smooth=smooth); o.data.update()
        co = [v.co.copy() for v in o.data.vertices]; n = [None] * len(co)
        for l in o.data.loops: n[l.vertex_index] = Vector(o.data.corner_normals[l.index].vector)
        waves = sum((a - p.normalized()).length for p, a in zip(co, n) if p.x > .3), sum((a - p.normalized()).length for p, a in zip(co, n) if p.x < -.3)    # how far from a smooth ball's
        return co, n, waves
    _, _, before = normals(0); _, _, after = normals(10)
    for k, where in enumerate(('under the mask', 'beside it')): expect(after[k] < .7 * before[k], f'smooth left {after[k] / before[k]:.0%} of the waves {where}')


@case('drawn eyes lie close on a head from cuts, in front of the skin and in order; the kit\'s own head keeps its lifts')
def _():
    def lifts(cuts):
        reset(); h = f.Head.from_cuts(ROWS, face=PLACES) if cuts else f.Head()
        m = {k: bpy.data.materials.new(k) for k in MATS}; parts = f.eyes(h, m) + f.nose(h, m['line']) + f.mouth(h, m); bpy.context.view_layer.update()
        out = {}
        for o in parts:
            gaps = []
            for p in o.data.polygons:
                for c in [o.data.vertices[i].co for i in p.vertices] + [p.center]:
                    hit_ = h.mesh.ray_cast(Vector((c.x, c.y - 1, c.z)), Vector((0, 1, 0)))
                    if hit_[0]: gaps.append((hit_[1].y - c.y) / h.size)
            out[o.name] = (min(gaps), sorted(gaps)[len(gaps) // 2])
        return out
    low, own = lifts(True), lifts(False)
    for name in ('eye white.L', 'iris.L', 'pupil.L', 'lash.L', 'brow.L', 'nose', 'mouth'):
        expect(low[name][1] < .45 * own[name][1], f'{name} stands {low[name][1]:.4f} off a head from cuts and {own[name][1]:.4f} off the kit\'s')
    for name in ('brow.L', 'nose', 'mouth'): expect(low[name][1] * .24 * 1000 < 1.0, f'{name} stands {low[name][1] * 240:.2f} mm off')
    expect(low['eye white.L'][0] > 0, f'the eye white goes under the skin: {low["eye white.L"][0]:.5f}')
    expect(low['eye white.L'][1] < low['iris.L'][1] < low['pupil.L'][1] < low['lash.L'][1], 'the layers are out of order')
    near(own['eye white.L'][1], .004, .0005, 'the kit head\'s eye white')



@case('a head from cuts with forms and a side line is the same on both sides, to the last digit')
def _():
    reset(); h = f.Head.from_cuts(ROWS, face=PLACES, profile=LINE, form={'fill': 1})
    co = {tuple(v.co) for v in h.mesh.data.vertices}
    odd = [c for c in co if (-c[0], c[1], c[2]) not in co]
    expect(not odd, f'{len(odd)} points have no mirrored point, such as {odd[:1]}')



@case('the two named heads build whole, mirrored, with form between brows and mouth and no sharp fold at the nose')
def _():
    expect(sorted(f.CUTS) == ['grown', 'young'], f'the sets are {sorted(f.CUTS)}')
    for name, given in f.CUTS.items():
        reset(); h = f.Head.from_cuts(**given); m = {k: bpy.data.materials.new(k) for k in MATS}
        r = fc.face(h, f.eyes(h, m) + f.mouth(h, m), table='anime', quiet=True)
        expect(r['table']['relief'] >= .011, f'{name}: relief {r["table"]["relief"]:.4f}')
        expect(not [n for n in r['notes'] if n.startswith('must')], f'{name}: {r["notes"]}')
        co = {tuple(v.co) for v in h.mesh.data.vertices}; expect(all((-x, y, z) in co for x, y, z in co), f'{name}: not mirrored')
        bm = bmesh.new(); bm.from_mesh(h.mesh.data); bm.normal_update()
        fold = max(math.degrees(e.calc_face_angle(0)) for e in bm.edges if len(e.link_faces) == 2 and (lambda p: abs(p.x) < .09 and p.y < -.25 and .18 < p.z < .34)((e.verts[0].co + e.verts[1].co) / 2 / h.size))
        expect(fold < 60, f'{name}: a fold of {fold:.0f} degrees at the nose'); bm.free()



@case('from_cuts() without rows is the standard head point for point; the young one differs, and what is given beside it stands')
def _():
    def co(**kw):
        reset(); h = f.Head.from_cuts(**kw); return [tuple(v.co) for v in h.mesh.data.vertices], dict(h.face)
    plain, face = co()
    expect((plain, face) == co(**f.CUTS['grown']), "from_cuts() is not CUTS['grown']")
    expect(plain != co(**f.CUTS['young'])[0], 'the young head is the same')
    near(co(face={'eye_height': .16})[1]['eye_height'], .16, 1e-9, 'eye_height beside the standard'); near(co(face={'eye_height': .16})[1]['eye_z'], face['eye_z'], 1e-9, 'eye_z of the standard')
    expect(co(form=0)[0] != plain, 'form=0 beside the standard changes nothing')
    std = f.CUTS['grown']; bare = co(plain=True)[0]
    expect(bare != plain, 'plain=True gives the same head: the standard head has no face of its own in clay')
    expect(bare == co(rows=[tuple(v * 1.0 for v in r) for r in std['rows']], face=std['face'], plain=True)[0], 'plain=True is not the bare cuts')
    rows = [list(r) for r in std['rows']]; rows[5][1] += .004
    expect(co(rows=rows, face=std['face'])[0] == co(rows=rows, face=std['face'], plain=True)[0], 'rows of a person\'s own were given the standard face')
    reset(); h = f.Head.from_cuts(); es.jaw_line(h); expect([tuple(v.co) for v in h.mesh.data.vertices] == plain, 'jaw_line on the standard head moves it a second time')
    try: es.jaw_line(h, .5)
    except ValueError as e: expect('plain=True' in str(e), f'refused with: {e}')
    else: expect(False, 'another amount on a head that has its face was not refused')
    for given, want in (({}, plain), ({'plain': True}, bare)):
        reset(); path = out('cuts_plain.json'); f.save_face(f.Head.from_cuts(**given), path)
        expect(co(face=f.load_face(path))[0] == want, f'a saved standard head with {given} is not built again')



@case('hair on a head from cuts with usual ears falls as on a plain head; large ears are still led round')
def _():
    def locks(led, **face):
        reset(); h = f.Head.from_cuts(face=face); h.face_given = led
        return [tuple(v.co) for o in f.hair(h, bpy.data.materials.new('hair')) for v in o.data.vertices]
    expect(locks(True) == locks(False), 'usual ears move the hair')
    expect(locks(True, ear_size=.22, ear_out=.4) != locks(False, ear_size=.22, ear_out=.4), 'large ears are not led round')



@case('the two named heads are the chosen ones, point for point')
def _():
    with open(os.path.join(HERE, 'fixtures', 'head_cuts.json')) as fh: was = json.load(fh)
    expect(sorted(was) == sorted(f.CUTS), f'the fixture is of {sorted(was)}')
    for name, given in f.CUTS.items():
        reset(); now = chosen(f.Head.from_cuts(**given)); r = was[name]
        expect(now['count'] == r['count'] and now['face'] == r['face'], f'{name}: {now["count"]} points or the places of the face')
        far = max(abs(a - b) for p, q in zip(now['points'], r['points']) for a, b in zip(p, q))
        expect(far < 2e-6, f'{name}: a point moved by {far * 1000:.4f} mm')


@case('a half blink keeps the eye whole: every layer in front of the skin part shut, under it fully shut')
def _():
    def front(h, o, t):
        K = o.data.shape_keys.key_blocks; pts = [a.co.lerp(b.co, t) for a, b in zip(K['Basis'].data, K['blink.' + o.name.split('.')[1]].data)]
        hits = []
        for p in o.data.polygons:
            c = sum((pts[i] for i in p.vertices), Vector()) / len(p.vertices); ok, q, _, _ = h.mesh.ray_cast(Vector((c.x, c.y - 1, c.z)), Vector((0, 1, 0)))
            if ok: hits.append(c.y < q.y - SEEN * h.size / MM)
        return sum(hits) / len(hits)
    for name, given in f.CUTS.items():
        reset(); h = build(**given); parts = f.expressions(h, mats()); bpy.context.view_layer.update()
        for o in parts:
            if o.name.split('.')[0] not in ('eye white', 'iris', 'iris light', 'iris top', 'pupil', 'glint', 'glint low'): continue
            for t in (.3, .5): expect(front(h, o, t) >= .98, f'{name}, blink {t}: {front(h, o, t):.0%} of {o.name} is in front of the skin')
            expect(front(h, o, 1) == 0, f'{name}, shut: {front(h, o, 1):.0%} of {o.name} shows')


@case('a drawing 200 mm high: what is drawn in its millimetres lands where it was measured, on a head of any size')
def _():
    rows = [(z * 200 / MM, w * 200 / MM, fr * 200 / MM, bk * 200 / MM, wd * 200 / MM, n) for z, w, fr, bk, wd, n in FRONT]
    places = {k: v * (1 if k == 'mouth_width' else 1) * 200 for k, v in PLACES.items()}
    for size in (.24, .2):
        reset(); h = build(rows, face=places, mm=200, size=size, ears={'z': 75, 'size': 38}); near(h.mm(76), .38, 1e-9, 'mm')
        near(h.face['ear_z'], 75 / 200, 1e-9, 'ears z'); near(h.face['ear_size'], .19, 1e-9, 'ears size')
        parts = f.eyes(h, mats(), z=76, x=33, width=35, height=22, brow=28, mm=True); bpy.context.view_layer.update()
        o = next(o for o in parts if o.name == 'eye white.L'); z = [(v.co.z - h.at.z) / h.size for v in o.data.vertices]
        near((min(z) + max(z)) / 2, .38, .02, f'size {size}: the eyes')
        top = max(abs(d.uv[1]) for d in h.uv_mm().data); near(top, 200, 1e-3, 'the map is in the millimetres of the drawing')
    reset(); refused(('mm=200', 'top row'), lambda: f.Head.from_cuts(FRONT, mm=200))
    path = out('mm_head.json'); h = build(rows, face=places, mm=200); f.save_face(h, path); reset(); near(build(face=f.load_face(path)).mm(76), .38, 1e-9, 'mm= was lost by saving')


@case('a saved head from cuts comes back whole or says why not; nothing given beside it is lost')
def _():
    reset(); h = build(ROWS, face=PLACES, age=None) if False else build(ROWS, face=PLACES); h.profile(LINE); path = out('kept.json'); f.save_face(h, path)
    got = f.load_face(path); expect(got.head_cuts['profile'] is not None, 'a line given by profile() was not saved')
    reset(); refused(('from_cuts',), lambda: f.Head(face=got))
    again = build(face=got, form=0, profile=None); expect(again.form == f._form(0), f'form= beside a saved head was dropped: {again.form}')
    reset(); lined = build(face=got, profile=[(y - .01, z, w) for y, z, w in LINE]); near(lined._points[3][0], LINE[3][0] - .01, 1e-9, 'profile= beside a saved head was dropped')
    reset(); aged = f.load_face(path); aged.age = 8; expect(build(face=aged).age == 8, 'the age of a saved head was lost')
    reset(); whole = build(ROWS, face=PLACES); f.save_face(whole.face, path); expect(f.load_face(path).head_cuts['rows'][5] == list(ROWS[5]), 'save_face(h.face) lost the rows')
    said = io.StringIO()
    with contextlib.redirect_stdout(said): build(face={**got, 'mouth_z': .14})
    expect('no head' in said.getvalue(), f'nothing said: {said.getvalue()!r}')
    with open(path) as fh: d = json.load(fh)
    for bad in (5, {}, {**d['cuts'], 'rows': d['cuts']['rows'][:2]}):
        with open(path, 'w') as fh: json.dump({**d, 'cuts': bad}, fh)
        refused(('load_face', 'cannot be read'), lambda: f.load_face(path))
    reset(); h = build(ROWS, profile=LINE, face=PLACES); line = h._line
    refused(('side line',), lambda: h.profile([(.5, z, w) for _, z, w in LINE])); expect(h._line is line, 'a refused line took the good one with it')
    refused(('side line',), lambda: build(ROWS, profile=[(y - .15, z, w) for y, z, w in LINE]))


@case('rows that fold are built again held, so the kit\'s own rows are sound; an applied Subdivision is named for what it is')
def _():
    for age in (None, 'child', 'adult'):
        reset(); rows = f.Head(age=age).cuts(); said = io.StringIO()
        reset()
        with contextlib.redirect_stdout(said): h = f.Head.from_cuts(rows)
        expect(not mesh_check.self_hits(h.mesh, quiet=True)['inside'], f'{age}: its own rows fold: {said.getvalue()}')
    reset(); h = build(); h.mesh.modifiers.new('s', 'SUBSURF').levels = 1; bpy.context.view_layer.objects.active = h.mesh; bpy.ops.object.modifier_apply(modifier='s')
    notes = fc.face(h, quiet=True)['notes']
    expect(flagged(notes, 'build it again') and not flagged(notes, 'control that was changed'), f'{notes}')
    h = build(); h.uv_mm(); m = bpy.data.images.new('n', 4, 4); m.colorspace_settings.name = 'Non-Color'; m.pixels = [.5, .5, 1, 1] * 16
    refused(('far outside',), lambda: toon.toon('skin', '#f0d0c0', normal_map=m, on=[h.mesh]))
    refused(('chin=',), lambda: toon.round_normals(h.mesh, chin='a')); refused(('mask=',), lambda: toon.round_normals(h.mesh, mask=3))
    refused(('widths=',), lambda: toon.round_normals(h.mesh, widths=[('a', 1)])); refused(('smooth=',), lambda: toon.round_normals(h.mesh, smooth=True))
    for kw in (dict(size=True), dict(size=math.inf), dict(form=True)): refused((next(iter(kw)) + '=',), lambda: build(ROWS, **kw))
    refused(('ear_z',), lambda: build(FRONT, mm=MM, ears={'z': 'a'}))


@case('a subdivided head from cuts is told, with advice that gives a sound head')
def _():
    reset(); h = build(); expect(not flagged(fc.face(h, quiet=True)['notes'], 'modifier'), 'told without a modifier')
    h.mesh.modifiers.new('s', 'SUBSURF').levels = 1; notes = fc.face(h, quiet=True)['notes']
    folds = [n for n in notes if 'pass through' in n]
    expect(flagged(notes, 'carries a s modifier') and folds and all('Take the modifier off' in n for n in folds), f'{notes}')
    reset(); h = build(segments=160, levels=112); expect(not [n for n in fc.face(h, quiet=True)['notes'] if n.severity != 'note'], 'the advised way to more points is not sound')
    reset(); old = f.Head(); old.mesh.modifiers.new('s', 'SUBSURF'); expect(not flagged(fc.face(old, quiet=True)['notes'], 'modifier'), 'held against a plain head')


@case('a head from cuts says it is a figure, and no form or exponent folds its skin unsaid')
def _():
    reset(); h = build(**COARSE); expect(h.mesh.get('kit figure') == 'head', f'the mark is {h.mesh.get("kit figure")!r}')
    for name, given in f.CUTS.items():
        tops = {k: f._FORM_TOP.get(k, 2) for k in f.FORM}
        for form in [dict.fromkeys(f.FORM, 0) | {k: v} for k, v in tops.items()] + [tops]:
            reset(); h = f.Head.from_cuts(**{**given, 'form': form}, **COARSE)
            expect(not mesh_check.self_hits(h.mesh, quiet=True)['inside'], f'{name} with {form} passes through itself')
    expect(f._form(2) == {**tops, 'fill': 0}, 'one number for all is not held to the tops')
    reset(); said = io.StringIO()
    with contextlib.redirect_stdout(said): h = f.Head.from_cuts(ROWS, profile=LINE, face=PLACES)
    expect(not said.getvalue() and not mesh_check.self_hits(h.mesh, quiet=True)['inside'], f'the drawing: {said.getvalue()}')
    keep = mesh_check.self_hits; mesh_check.self_hits = lambda *a, **k: {'inside': 3}      # whatever stays folded after being held is said
    try:
        with contextlib.redirect_stdout(said): folded = f.Head.from_cuts(ROWS, face=PLACES, **COARSE)
    finally: mesh_check.self_hits = keep
    expect('3 faces' in said.getvalue() and 'pass through the skin' in said.getvalue() and folded._clamp, f'nothing said while building a folded head: {said.getvalue()!r}')
    with contextlib.redirect_stdout(said := io.StringIO()): f.Head.from_cuts(ROWS)
    expect('without face=' in said.getvalue(), 'nothing said of the places')


@case('a drawing in millimetres and a saved head build the same head; the standard places stand in for places not given')
def _():
    reset(); a = f.Head.from_cuts(ROWS, profile=LINE, face=PLACES)
    reset(); b = f.Head.from_cuts(FRONT, profile=SIDE, face={k: v * MM for k, v in PLACES.items()}, mm=MM)
    for p, q in zip(a.shape, b.shape): near((p - q).length, 0, 1e-6, 'mm=')
    expect(all(abs(a.face[k] - b.face[k]) < 1e-9 for k in a.face), 'the places differ')
    reset(); c = f.Head.from_cuts(ROWS); expect(c.face['eye_z'] == f.CUTS['grown']['face']['eye_z'] and c.face['nose_z'] == f.CUTS['grown']['face']['nose_z'], f'places {c.face["eye_z"]}')
    reset(); h = f.Head.from_cuts(**f.CUTS['young'], ears={'z': .35}); path = out('cuts_face.json'); f.save_face(h, path)
    was = [tuple(p) for p in h.shape]; got = f.load_face(path)
    reset(); again = f.Head.from_cuts(face=got)
    expect(len(again.shape) == len(was) and max((Vector(p) - q).length for p, q in zip(was, again.shape)) < 1e-9, 'the saved head is another')
    expect(again.face['ear_z'] == .35 and again.form == h.form, 'places or forms were lost')
    f.save_face(got, path); expect(f.load_face(path).head_cuts == got.head_cuts, 'saving what was loaded loses the cuts')


@case('what would build a wrong head is refused in a sentence')
def _():
    reset()
    for words, kw in ((('size=',), dict(size=0)), (('size=',), dict(size=-1)), (('size=',), dict(size='a')), (('at=',), dict(at=(0, 0))), (('segments=',), dict(segments=2)),
                      (('segments=',), dict(segments=12.5)), (('levels=',), dict(levels=0)), (('ears=',), dict(ears=1)), (('form=',), dict(form=3)), (('under the jaw',), dict(form={'jaw': 1.2})), (('mm=',), dict(mm=2))):
        refused(words, lambda: f.Head.from_cuts(ROWS, **kw))
    refused(('front',), lambda: f.Head.from_cuts([(*r[:2], 1.2, *r[3:]) for r in ROWS]))
    refused(('millimetres', 'mm='), lambda: f.Head.from_cuts(FRONT))
    refused(('give rows',), lambda: f.Head.from_cuts(mm=MM))
    refused(('side line', 'front'), lambda: f.Head.from_cuts(ROWS, profile=[(.9, z, w) for _, z, w in LINE]))
    h = f.Head.from_cuts(ROWS, face=PLACES); refused(('side line',), lambda: h.profile([(.5, z, w) for _, z, w in LINE])); expect(h._line is None, 'a refused line stayed on the head')
    for bad, words in ((dict(table={'eyes_up': 3}), ('eyes_up',)), (dict(table={'eyes_up': (.5, .4)}), ('eyes_up',))):
        refused(words, lambda: fc.face(h, **bad))
    for bad, words in ((dict(widths=3), ('widths',)), (dict(smooth=1.5), ('smooth',))):
        refused(words, lambda: toon.round_normals(h.mesh, **bad))


@case('from cuts the layers of an eye lie over each other in order, looking any way; blinks lie close; usual ears leave no wide slit; hair leaves the eyes clear')
def _():
    order = ['eye white', 'iris', 'iris light', 'iris top', 'pupil', 'glint', 'glint low']
    tree = lambda o: BVHTree.FromPolygons([tuple(v.co) for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons])
    first = lambda t, c: t.ray_cast(c + Vector((0, -1, 0)), Vector((0, 1, 0)))
    for name, given in f.CUTS.items():
        for look in ((0, 0), (1, 0), (1, -1)):
            reset(); h = build(**given); m = mats(); parts = f.eyes(h, m, look=look); bpy.context.view_layer.update()
            for side in 'LR':
                eye = sorted((o for o in parts if o.name.split('.')[0] in order and o.name.split('.')[1][0] == side), key=lambda o: order.index(o.name.split('.')[0]))
                trees = [tree(o) for o in eye]
                for i, o in enumerate(eye[1:], 1):
                    for p in o.data.polygons:
                        c = sum((o.data.vertices[j].co for j in p.vertices), Vector()) / len(p.vertices); at = first(trees[i], c)
                        under = [u.name for u, t in zip(eye, trees[:i]) if (q := first(t, c))[0] is not None and at[0] is not None and q[3] < at[3] - SEEN * h.size / MM]
                        expect(not under, f'{name}, look {look}: {o.name} lies under {under}')
        for wide_open in (1, 0):                    # each drawn thing of the eye, open and shut, lies within 1.2 mm of the skin
            reset(); h = build(**given); m = mats(); parts = f.eyes(h, m, open=wide_open); bpy.context.view_layer.update()
            for o in parts:
                if o.name.startswith('brow'): continue
                gaps = sorted((q[1].y - v.co.y) / h.size * MM for v in o.data.vertices if (q := h.mesh.ray_cast(Vector((v.co.x, v.co.y - 1, v.co.z)), Vector((0, 1, 0))))[0])
                expect(gaps[len(gaps) // 2] < 1.2, f'{name}, open {wide_open}: {o.name} stands {gaps[len(gaps) // 2]:.2f} mm off')
        reset(); h = build(**given); m = mats(); parts = f.expressions(h, m); bpy.context.view_layer.update()
        for o in parts:
            if not o.name.startswith(('lash', 'fold')) or not o.data.shape_keys: continue
            k = next(k for k in o.data.shape_keys.key_blocks if k.name.startswith('blink'))
            far = max((q[1].y - d.co.y) / h.size for d in k.data if (q := h.mesh.ray_cast(Vector((d.co.x, d.co.y - 1, d.co.z)), Vector((0, 1, 0))))[0])
            expect(far < .006, f'{name}: shut, {o.name} stands {far * MM:.1f} mm off')
        hair = f.hair(h, m['line'], fringe=9, part=-.25, length=.1) + f.hair(h, m['line']); bpy.context.view_layer.update(); trees = [tree(o) for o in hair]
        for o in parts:
            if not o.name.startswith('iris.'): continue
            hid = sum(any((q := first(t, v.co))[0] is not None and q[0].y < v.co.y for t in trees) for v in o.data.vertices)
            expect(not hid, f'{name}: hair covers {hid} points of {o.name}')
        reset(); h = f.Head.from_cuts(**given); slit = ear_slit(h, f.ears(h, mats()['line']))
        expect(slit < 1.7, f'{name}: a slit of {slit:.1f} mm beside the ear')


def ear_slit(h, ears):
    """The widest gap seen from the front between the head and an ear, in millimetres."""
    bpy.context.view_layer.update()
    trees = [BVHTree.FromPolygons([tuple(v.co) for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]) for o in [h.mesh] + ears]
    worst = 0
    for k in range(41):
        z = h.face['ear_z'] - .09 + .2 * k / 40
        on = [any(t.ray_cast(h.at + Vector((.25 + .001 * i, -9, z)) * h.size, Vector((0, 1, 0)))[0] is not None for t in trees) for i in range(250)]
        run = 0
        for i in range(max((i for i, v in enumerate(on) if v), default=0)):
            run = 0 if on[i] else run + 1; worst = max(worst, run)
    return worst * .001 * MM
main()
