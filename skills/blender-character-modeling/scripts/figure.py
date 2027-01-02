"""People and creatures: a stylised head with a drawn face, hair in locks, a fused body with its joints, and clothes grown from the body.
Faces look toward -Y, up is +Z, the character's left is +X. Head units: the head is `size` tall, chin at `at`.

    import figure as f
    h = f.Head(size=.24, at=(0,0,1.36))                              # h.mesh; tune with jaw=, cheeks=, cranium=, nose=
    k = f.Head(age='elder', face={'jowl': .5})                       # or an age, and named controls (CONTROLS); save_face, load_face
    d = f.Head.from_cuts(rows, profile=line)                          # a head to match a drawing: measured cuts and a side line
    f.eyes(h, dict(white=, iris=, iris_low=, pupil=, glint=, lash=, brow=))      # mm=True: in millimetres off the drawing
    f.hair(h, mat, fringe=7, length=.2, part=.15)
    b = f.body(height=1.6, heads=6)                                   # b.mesh, b.joints (ready for a rig)
    c = f.body(age='child')                                           # or an age: 'infant' to 'elder', or years; heads= still wins
    f.garment(b.mesh, lambda p: .5 < p.z < .85, .012, name='shirt')
"""
import importlib.util, json, math, numbers, os, random, sys
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'figure.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
import build, mesh_check


def _curve(knots):
    """Smooth, never overshooting interpolation through [(z, value), ...]."""
    xs, ys = zip(*knots); n = len(xs)
    d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [d[0]] + [0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) for i in range(1, n - 1)] + [d[-1]]

    def f(x):
        x = max(xs[0], min(xs[-1], x)); i = next((k for k in range(n - 1) if x <= xs[k + 1]), n - 2)
        h = xs[i + 1] - xs[i]; t = (x - xs[i]) / h
        return (1 + 2 * t) * (1 - t) ** 2 * ys[i] + t * (1 - t) ** 2 * h * m[i] + t * t * (3 - 2 * t) * ys[i + 1] + t * t * (t - 1) * h * m[i + 1]
    return f


# ------------------------------------------------------------------ head
# Named face controls: (group, lowest, highest, what Head() builds without it, what it does). Lengths are head heights: 1 from chin to
# crown. The ranges were chosen so that nothing tears, crosses or leaves the skin at either end (tests/test_faces.py), not measured.
CONTROLS = {
    'width':          ('upper skull', .84, 1.08, 1.0, 'factor on the width of the whole head'),
    'depth':          ('upper skull', .92, 1.14, 1.0, 'factor on the depth of the whole head, face to back'),
    'cranium':        ('upper skull', .85, 1.15, 1.0, 'size of the upper and back of the skull'),
    'forehead':       ('upper skull', -1.0, 1.0, 0.0, 'how far the forehead bulges; under 0 it slopes back'),
    'brow_ridge':     ('upper skull', 0.0, 1.0, 0.0, 'a ridge of bone over the eyes; shows in clay and from the side'),
    'temple':         ('upper skull', 0.0, 1.0, 0.0, 'hollow temples'),
    'eye_z':          ('eyes', .34, .50, .40, 'height of the middle of the eyes above the chin'),
    'eye_x':          ('eyes', .14, .19, .168, 'middle of each eye from the middle line'),
    'eye_width':      ('eyes', .12, .18, .165, 'width of a drawn eye'),
    'eye_height':     ('eyes', .08, .19, .175, 'height of a drawn eye'),
    'eye_tilt':       ('eyes', -6.0, 10.0, 4.0, 'degrees: outer corner up'),
    'eye_depth':      ('eyes', 0.0, 2.0, 1.0, 'depth of the eye sockets; shows in clay and from the side'),
    'lid':            ('eyes', 0.0, 1.0, 0.0, 'a heavy upper lid that covers more of the eye'),
    'brow_height':    ('eyes', .12, .20, .16, 'how far the brows sit over the eyes'),
    'brow_weight':    ('eyes', .5, 1.6, 1.0, 'thickness of the brows'),
    'ear_z':          ('ears', .31, .43, .36, 'height of the ears'),
    'ear_size':       ('ears', .13, .22, .17, 'size of the ears'),
    'ear_out':        ('ears', 0.0, 1.0, 0.0, 'how far the ears stand off'),
    'nose':           ('nose', 0.0, 2.0, 1.0, 'size of the tip of the nose'),
    'nose_z':         ('nose', .24, .34, .30, 'height of the tip of the nose: lower is a longer nose'),
    'bridge':         ('nose', 0.0, 2.0, 1.0, 'height of the bridge of the nose; shows in clay and from the side'),
    'nose_width':     ('nose', .7, 1.6, 1.0, 'width of the nose'),
    'mouth_z':        ('mouth', .12, .19, .165, 'height of the mouth'),
    'mouth_width':    ('mouth', .055, .11, .075, 'width of the mouth'),
    'mouth_curve':    ('mouth', -.5, 1.0, .5, 'corners of the mouth: up over 0, down under it'),
    'lips':           ('mouth', 0.0, 1.6, 1.0, 'fullness of the lips; shows in clay and from the side'),
    'cheeks':         ('cheeks', 0.0, 1.0, .5, 'width of the lower face'),
    'cheekbone':      ('cheeks', 0.0, 1.0, 0.0, 'cheekbones that stand out; shows in clay and from the side'),
    'cheek_fullness': ('cheeks', -1.0, 1.0, 0.0, 'round cheeks over 0, hollow under it'),
    'fold':           ('cheeks', 0.0, 1.0, 0.0, 'the fold from the nose past the mouth'),
    'jaw':            ('jaw and chin', 0.0, 1.0, .35, '0 a pointed chin, 1 a square jaw'),
    'chin':           ('jaw and chin', -1.0, 1.0, 0.0, 'how far the chin stands forward'),
    'chin_round':     ('jaw and chin', 0.0, 1.0, 0.0, 'a chin that is round from below, as an infant\'s: fuller under the mouth and broader at its lowest'),
    'jowl':           ('jaw and chin', 0.0, 1.0, 0.0, 'a sagging jaw line'),
}

# The head by age: research_notes/People of every age/proportions_by_age.md, section 6. Columns as AGES: 1, 2, 5, 8, 12, 15, the
# adult, 50 and 75 years. Only part of this has a source. From it: width and depth (calculated at 1 to 8 years, measured from 11.7), and
# eye_z at 8, 12 and from 18 (weak for children). For old age only the direction of a change is sourced. EVERY OTHER VALUE IS DRAWN BY EYE,
# not measured. A control that is not listed stays at its neutral.
_FACES = {
    'width':          (.974, .955, .961, .942, .916, .896, .896, .896, .896),
    'depth':          (1.098, 1.076, 1.083, 1.062, 1.032, 1.01, 1.01, 1.01, 1.01),
    'forehead':       (1, .8, .5, .2, .1, 0, 0, 0, -.2),
    'brow_ridge':     (0, 0, 0, 0, .1, .2, .45, .5, .55),
    'temple':         (0, 0, 0, 0, 0, 0, .15, .5, .9),
    'eye_z':          (.345, .378, .388, .4, .42, .455, .47, .47, .47),
    'eye_x':          (.178, .174, .167, .161, .158, .155, .149, .149, .147),
    'eye_width':      (.18, .175, .168, .16, .155, .15, .13, .13, .126),
    'eye_height':     (.19, .182, .165, .148, .15, .125, .098, .095, .085),
    'eye_tilt':       (2, 3, 4, 4, 4, 5, 4, -2, -4),
    'eye_depth':      (.6, .65, .7, .8, .9, 1.0, 1.1, 1.3, 1.8),
    'lid':            (0, 0, 0, 0, 0, 0, .1, .7, .9),
    'brow_height':    (.165, .16, .16, .155, .155, .15, .14, .14, .155),
    'brow_weight':    (.5, .55, .7, .85, .95, 1.15, 1.5, 1.15, .6),
    'ear_z':          (.33, .34, .35, .36, .38, .39, .40, .40, .39),
    'ear_size':       (.16, .165, .172, .175, .172, .17, .17, .19, .215),
    'ear_out':        (0, 0, 0, 0, 0, 0, 0, 0, .1),
    'nose':           (.2, .45, .55, .75, .8, .85, .9, .95, 1.05),
    'nose_z':         (.242, .255, .272, .282, .29, .295, .292, .28, .265),
    'bridge':         (.1, .2, .4, .65, .6, 1.3, 1.8, 1.85, 1.9),
    'nose_width':     (.7, .75, .85, .9, .95, 1, 1.2, 1.3, 1.4),
    'mouth_z':        (.122, .142, .15, .158, .165, .168, .182, .175, .168),
    'mouth_width':    (.055, .058, .068, .078, .08, .083, .095, .095, .095),
    'mouth_curve':    (.6, .6, .55, .55, .5, .45, .3, -.15, -.35),
    'lips':           (.8, .9, 1, 1, 1, 1.1, .9, .6, .3),
    'cheeks':         (1, .75, .65, .5, .45, .35, .2, .25, .25),
    'cheekbone':      (0, 0, 0, 0, .15, .3, .7, .5, .8),
    'cheek_fullness': (1, .55, .4, 0, .15, -.1, -.3, -.5, -.8),
    'fold':           (0, 0, 0, 0, 0, 0, 0, 1, 1),
    'jaw':            (.5, .42, .33, .32, .25, .5, .8, .75, .65),
    'chin':           (-.2, -.2, -.15, -.1, -.05, .3, .6, .55, .6),
    'jowl':           (0, 0, 0, 0, 0, 0, 0, .85, 1),
    'chin_round':     (1, .55, .4, 0, 0, 0, 0, 0, 0),
}


def face_of(age):
    """The face controls for an age: one of the names in AGES ('child' too) or a number of years, as age_of takes it. Returns a dictionary
    with every name in CONTROLS, between two ages read off a straight line. Head(age=...) uses it; take it to mix two ages by hand. Much of it
    is drawn by eye and not measured: see the note, section 6."""
    years = age_of(age)['years']
    rows = [r['years'] for r in AGES.values()]                          # the columns of _FACES
    knots = [*((a, i) for i, a in enumerate(rows[:6])), (18, 6), (40, 6), (rows[7], 7), (rows[8], 8)]      # the adult lasts from 18 to 40, as in age_of
    at = min(years, rows[8])
    for (a, i), (c, j) in zip(knots, knots[1:]):
        if at <= c:
            t = (at - a) / (c - a)
            return {k: (_FACES[k][i] + (_FACES[k][j] - _FACES[k][i]) * t) if k in _FACES else v[3] for k, v in CONTROLS.items()}


def _face(age, given, direct):
    """Every control: what was given by hand, else the age's, else the neutral one."""
    if given is not None and not isinstance(given, dict):
        hint = 'pass its .face' if hasattr(given, 'face') else 'read a file with load_face' if isinstance(given, str) else 'such as {"lid": .5}'
        raise ValueError(f'Head: face= is a dictionary of controls, not {type(given).__name__}: {hint}')
    given = dict(given or {})
    for k, v in direct.items():
        if v is None: continue
        if k in given: raise ValueError(f'Head: {k} is given twice, as {k}= and in face=')
        given[k] = v
    odd = sorted(set(map(str, given)) - set(CONTROLS))
    if odd: raise ValueError(f'Head: no face control called {", ".join(odd)}. There are: {", ".join(CONTROLS)}')
    for k, v in given.items():
        low, high = CONTROLS[k][1:3]
        if isinstance(v, bool) or not isinstance(v, numbers.Real) or not math.isfinite(v): raise ValueError(f'Head: {k}={v!r} is not a number ({CONTROLS[k][4]})')
        if direct.get(k) is None:                          # jaw=, cheeks=, cranium= and nose= by hand were never limited, and are not now
            if not low <= v <= high: raise ValueError(f'Head: {k}={v} is outside {low} to {high} ({CONTROLS[k][4]})')
    return {**({k: v[3] for k, v in CONTROLS.items()} if age is None else face_of(age)), **given}


FACE_FILE = ('figure face', 1)      # what a saved face says it is, and the version of that format


class Face(dict):
    """The controls that load_face read: a dictionary, which also says whether the head was a plain one (built without age= and face=) and
    what age it was given, if any. The face of a head from cuts also knows its head: head_cuts is what builds that head again."""
    plain, age, of, kept = False, None, None, None
    head_cuts = property(lambda self: self.of._saved() if self.of is not None else self.kept)


def save_face(face, path):
    """Write a face to a file so that it can be used again. face: a Head (all its controls, its age and whether it was a plain head are
    written) or a dictionary of controls. Settings given to eyes(), mouth(), nose() or ears() are not saved, so put them in face=. A head
    from cuts (the Head, or its .face) is saved whole: rows, side line, form and mm=. A side line given later by profile() gets rings of
    its own when the head is built again, so that head has more points: redo shape keys and weights. A file that is already there is only
    replaced by a complete one."""
    d = getattr(face, 'face', face); _face(None, d, {})
    age, plain = getattr(face, 'age', None), not getattr(face, 'face_given', True) if hasattr(face, 'face') else getattr(face, 'plain', False)
    if age is not None and not isinstance(age, str): age = int(age) if float(age).is_integer() else float(age)
    d = {k: float(v) for k, v in d.items()}
    more = {}
    if hasattr(face, '_cut'): more['cuts'] = face._saved()
    elif getattr(face, 'head_cuts', None): more['cuts'] = face.head_cuts
    text = json.dumps({'format': FACE_FILE[0], 'version': FACE_FILE[1], 'age': age, 'plain': plain, 'face': d, **more}, indent=1)     # all of it first: a value that cannot be written must not cut a good file short
    with open(path + '.part', 'w', encoding='utf-8') as fh: fh.write(text)
    os.replace(path + '.part', path)
    return d


def load_face(path):
    """Read a face written by save_face. Returns the controls, for Head(face=...): on any size of head, beside any age. A plain head comes
    back as one. .age is the age the head was given, or None: pass it to figure_check.face, which never guesses it. The face of a head from
    cuts builds that head again with Head.from_cuts(face=...); Head() refuses it."""
    try:
        with open(path, encoding='utf-8-sig') as fh: d = json.load(fh)
    except (UnicodeDecodeError, json.JSONDecodeError) as e: raise ValueError(f'load_face: {path} cannot be read as a saved face: {e}') from e
    if not isinstance(d, dict) or d.get('format') != FACE_FILE[0] or not isinstance(d.get('face'), dict): raise ValueError(f'load_face: {path} is not a face written by save_face')
    if d.get('version') != FACE_FILE[1]: raise ValueError(f'load_face: {path} is a face of version {d.get("version")!r}; this kit reads version {FACE_FILE[1]}')
    try: _face(None, d['face'], {})
    except ValueError as e: raise ValueError(f'load_face: {path}: {e}') from e
    cuts = d.get('cuts')
    if cuts is not None:
        try:
            _rows(cuts['rows']); _form(cuts['form']); cuts['profile'] is None or _side_line(cuts['profile'])
            if not (cuts.get('mm') is None or isinstance(cuts['mm'], numbers.Real) and cuts['mm'] > 0): raise ValueError('mm is not a height')
        except (ValueError, TypeError, KeyError) as e: raise ValueError(f'load_face: {path}: the head from cuts in it cannot be read ({e!r})') from e
    face = Face(d['face']); face.plain, face.age, face.kept = bool(d.get('plain')), d.get('age'), cuts
    return face


def _fold_line(F):
    """Where the fold from nose to mouth runs on the character's left: its two ends, (x, z) in head heights."""
    return (.046 * F['nose_width'], F['nose_z'] + .004), (F['mouth_width'] / 2 + .062, F['mouth_z'] - .002)


def _table(who, rows, names, least):
    """rows as tuples of finite numbers, or a sentence that says what is wrong."""
    try: T = [tuple(r) for r in rows]
    except TypeError: T = None
    if T is None or len(T) < least: raise ValueError(f'{who}: at least {least} rows of ({", ".join(names)})')
    for i, r in enumerate(T):
        if len(r) != len(names) or not all(isinstance(v, numbers.Real) and math.isfinite(v) for v in r): raise ValueError(f'{who}: row {i} is not {len(names)} numbers ({", ".join(names)}): {r!r}')
    return T


# How far what is drawn stands off the skin of a head from cuts, for each lift of a plain head. Close, or from the side it stands proud of the
# face; but with a step between layers that lie over each other, or they cross (a 240 mm head: 0.12 mm). A thing with nothing over it: .12 of it.
_SHUT = -.0002       # how deep the open layers of an eye go when it shuts, on a head from cuts
_CUT_LIFT = {.004: .0008, .006: .0014, .0074: .0020, .008: .0022, .0088: .0027, .011: .0024, .012: .0036, .0125: .0033, .014: .0036}


def _lift(head, lift, alone=False):
    if not hasattr(head, '_cut'): return lift
    return lift * .12 if alone else _CUT_LIFT[lift]


def _rows(rows):
    T = _table('from_cuts', rows, ('z', 'half_width', 'front', 'back', 'widest', 'exponent'), 4)
    for r in T:
        for k, v in zip(('z', 'half_width', 'front', 'back', 'widest'), r):
            if abs(v) > 1.5: raise ValueError(f'from_cuts: {k} {v:g} is not in head heights (millimetres? pass mm=, the height of the head on your drawing, chin to crown)')
    z = [r[0] for r in T]
    if z[0] != 0 or z[-1] != 1 or any(b <= a for a, b in zip(z, z[1:])): raise ValueError('from_cuts: the heights of the rows must rise from 0 (chin) to 1 (crown)')
    for h, w, front, back, widest, n in T:
        if not 0 < w < 1: raise ValueError(f'from_cuts: half_width {w:g} at height {h:g} is not over 0 and under 1 head height (millimetres? pass mm=)')
        if abs(front) >= 1 or abs(back) >= 1: raise ValueError(f'from_cuts: front {front:g} and back {back:g} at height {h:g} must be under 1 head height from the axis')
        if not -front <= widest <= back or back + front <= 0: raise ValueError(f'from_cuts: at height {h:g} the widest place ({widest:g}) must lie between the front (y {-front:g}) and the back (y {back:g})')
        if not 1.5 <= n <= 10: raise ValueError(f'from_cuts: exponent {n:g} at height {h:g} is outside 1.5 to 10 (2 is an ellipse)')
    return T


def _side_line(points):
    T = _table('profile', points, ('y', 'z', 'width'), 3)
    y, z, wide = zip(*T)
    if any(b <= a for a, b in zip(z, z[1:])): raise ValueError('profile: the points must rise, z after z: from the chin up')
    if min(wide) <= 0: raise ValueError('profile: every width must be over 0')
    if max(map(abs, y)) > 1 or min(z) < -.05 or max(z) > 1: raise ValueError('profile: y and z are in head heights (millimetres? from_cuts takes mm=, and head.mm turns them)')
    return z[0], z[-1], _curve(list(zip(z, y))), _curve(list(zip(z, wide)))


# The soft forms of a head from cuts, each a factor: 1 is the shape of a good anime figure, 0 leaves it out, 2 is the most.
FORM = {'brow': 'the brow stands a little forward', 'hollow': 'a hollow behind each drawn eye, deeper at the outer corner', 'bridge': 'a bridge from between the eyes to the tip of the nose',
        'cheek': 'full cheeks under the eyes, fullest below the outer corner', 'muzzle': 'the slight muzzle that carries the mouth', 'lips': 'a step at the lips',
        'chin': 'a hollow under the lip and a round chin', 'temple': 'temples that turn away', 'jaw': 'the side of the jaw turns away',
        'fill': 'fills the dip between cheek and muzzle beside the mouth, and softens the muzzle\'s sides; only when asked for by name'}


_FORM_TOP = {'jaw': 1.1}       # the others are sound up to 2


def _form(form):
    """Every factor of FORM: one number for all, or a dictionary for some of them (the others stay at 1). fill is 0 unless named."""
    if form is None: form = {}
    if not isinstance(form, dict):
        if isinstance(form, bool) or not isinstance(form, numbers.Real) or not 0 <= form <= 2: raise ValueError(f'from_cuts: form={form!r} is not a factor from 0 to 2')
    given = form if isinstance(form, dict) else {k: min(form, _FORM_TOP.get(k, 2)) for k in FORM if k != 'fill'}
    odd = sorted(set(map(str, given)) - set(FORM))
    if odd: raise ValueError(f'from_cuts: no form called {", ".join(odd)}. There are: {", ".join(FORM)}')
    for k, v in given.items():
        top = _FORM_TOP.get(k, 2)
        if not isinstance(v, numbers.Real) or not 0 <= v <= top: raise ValueError(f'from_cuts: form {k}={v!r} is not a factor from 0 to {top:g}' + ' (more folds the skin under the jaw)' * (top < 2))
    return {k: float(given.get(k, 0 if k == 'fill' else 1)) for k in FORM}


_LENGTHS = ('eye_x', 'eye_z', 'eye_width', 'eye_height', 'nose_z', 'mouth_z', 'mouth_width', 'brow_height', 'ear_z', 'ear_size')


def _check_build(size, at, segments, levels, ears):
    if isinstance(size, bool) or not isinstance(size, numbers.Real) or not 0 < size < math.inf: raise ValueError(f'from_cuts: size={size!r} is the height of the head in metres, over 0')
    if not (hasattr(at, '__len__') and len(at) == 3 and all(isinstance(v, numbers.Real) for v in at)): raise ValueError(f'from_cuts: at={at!r} is not a point (x, y, z)')
    for what, v, least in (('segments', segments, 8), ('levels', levels, 4)):
        if not isinstance(v, int) or not least <= v <= 1024: raise ValueError(f'from_cuts: {what}={v!r} is a whole number from {least} to 1024')
    if ears is not None and not isinstance(ears, dict): raise ValueError(f"from_cuts: ears={ears!r} is a dictionary such as {{'z': .36, 'size': .19, 'out': 0}}")


def _on_front(head, points):
    """A side line has to lie near the front of the head it is drawn on, or it turns the face inside out."""
    for y, z, _ in points:
        far = y - head.front(max(0, min(1, z)))
        if abs(far) > .12: raise ValueError(f'profile: at height {z:g} the side line (y {y:g}) lies {abs(far):.2f} of the head\'s height {"before" if far < 0 else "behind"} the front: measure it from the same middle line as the rows')


def _set(rows, face, line=None, form=None):
    """A head written in millimetres of a head 240 mm high, as the arguments of Head.from_cuts."""
    mm = 1 / 240; lengths = ('eye_x', 'eye_z', 'eye_width', 'eye_height', 'nose_z', 'mouth_z', 'brow_height')
    return {'rows': [(*(v * mm for v in r[:5]), r[5]) for r in rows], 'face': {k: v * mm if k in lengths else v for k, v in face.items()},
            'profile': None if line is None else [tuple(v * mm for v in q) for q in line], 'form': form}


# Two whole heads. 'grown' is the standard, the owner's choice of 2 January 2027: Head.from_cuts() without rows builds it. Long lower face, low
# wide eyes. 'young' is the second: Head.from_cuts(**CUTS['young']); taller eyes, shorter rounder chin, fuller cheek, a forehead that leans
# back, its own side line. Every number is set by eye, on renders: none is measured from a drawing or a person
# (research_notes/Anime head from cuts).
# rows: z, half width, front, back, widest place, exponent. Side line: y, z, width.
CUTS = {
    'grown': _set(
        [(0, 3, 80, -70, -74, 2.3), (5, 15, 86, -59, -65, 2.3), (30, 46, 92, -5, -40, 2.35), (62, 66, 94, 47, -15, 2.35), (92, 76, 96, 80, 1, 2.8),
         (122, 83, 99, 99, 10, 2.35), (140, 86, 101, 104, 13, 2.35), (160, 87, 99, 105, 15, 2.35), (180, 85, 93, 101, 16, 2.35), (199, 79, 83, 91, 16, 2.35),
         (214, 68, 69, 78, 16, 2.35), (226, 53, 51, 64, 15, 2.35), (234, 37, 33, 49, 13, 2.35), (238, 23, 19, 35, 12, 2.35), (240, 3, -6, 12, 8, 2.35)],
        {'eye_x': 40, 'eye_z': 92, 'eye_width': 42, 'eye_height': 27, 'nose_z': 61, 'mouth_z': 33, 'mouth_width': .07, 'brow_height': 34}),
    'young': _set(
        [(0, 7, 80, -70, -74, 2.3), (5, 24, 86, -59, -64, 2.3), (28, 50, 92, -5, -40, 2.35), (58, 67, 94, 47, -15, 2.35), (87, 75, 96, 80, 1, 2.8),
         (118, 83, 97, 99, 10, 2.35), (140, 86, 96, 104, 13, 2.35), (160, 87, 92, 105, 15, 2.35), (180, 85, 85, 101, 16, 2.35), (199, 79, 75, 91, 16, 2.35),
         (214, 68, 62, 78, 16, 2.35), (226, 53, 46, 64, 15, 2.35), (234, 37, 30, 49, 13, 2.35), (238, 23, 18, 35, 12, 2.35), (240, 3, -6, 12, 8, 2.35)],
        {'eye_x': 40, 'eye_z': 88, 'eye_width': 42, 'eye_height': 42, 'nose_z': 57.7, 'mouth_z': 30, 'mouth_width': .068, 'brow_height': 32.4},
        [(-92, 9, 22), (-93.5, 12, 22), (-93, 19, 19), (-98, 26, 15), (-95.8, 30.5, 13), (-100, 35.5, 13), (-96, 43, 11), (-95.5, 49, 10),
         (-100.5, 54, 9), (-106, 58.5, 8), (-103, 63.5, 8), (-99.8, 71, 9), (-97, 82, 10), (-94.5, 94, 11), (-96.5, 105, 14)],
        {'fill': 1, 'hollow': 1.3, 'cheek': 1.45}),
}


class Head:
    """An illustrated head: big cranium, small chin, flat face planes, and the shallow eye sockets that make drawn eyes sit in the face.
    jaw 0 is a sharp chin, 1 a square one. cheeks widens the lower face (young, cute). nose is the size of the tip. Realistic heads need
    sculpting over this: see references/heads.md.
    age: a preset of figure.body ('toddler') or years: the face of that age (face_of), much of it drawn by eye. face: named controls
    (CONTROLS); what is given by hand wins over the age. jaw=, cheeks=, cranium= and nose= set the controls of those names, and have no
    range; with them alone the ears sit where they always did, while age= or face= set the lobe on the skin and let hair() make room for
    the ears. The controls in use are .face, and eyes(), mouth(), nose(), ears() and hair() take their places and sizes from
    it unless you pass your own.
    A head that has to match a drawing comes from Head.from_cuts instead."""

    _line = None                    # the side line that profile() was given
    _SIDE = .3659                   # half the width of a head of no controls at the height of its ears (z .36)

    _mm = None       # the height of the drawing a head from cuts was written in (from_cuts(mm=))

    def __init__(self, size=0.24, at=(0, 0, 0), jaw=None, cheeks=None, cranium=None, nose=None, material=None, name='head', segments=96, rows=80, age=None, face=None):
        self.size, self.at, self.age = size, Vector(at), age if age is not None else getattr(face, 'age', None)
        if getattr(face, 'head_cuts', None): raise ValueError('Head: this face belongs to a head from cuts, and Head() would build another head. Use Head.from_cuts(face=it)')
        F = self.face = _face(age, face, dict(jaw=jaw, cheeks=cheeks, cranium=cranium, nose=nose))
        jaw, cheeks, cranium, nose = F['jaw'], F['cheeks'], F['cranium'], F['nose']
        # a plain head that was saved and loaded stays plain, unless something beyond its four own settings was changed since
        plain_again = getattr(face, 'plain', False) and age is None and all(F[k] == v[3] for k, v in CONTROLS.items() if k not in ('jaw', 'cheeks', 'cranium', 'nose'))
        self.face_given = age is not None or (bool(face) and not plain_again)
        c, k = cheeks * 0.05, cranium
        self.w = _curve([(0, .004), (.012, .040 + .06 * jaw), (.045, .092 + .08 * jaw), (.13, .200 + .06 * jaw + c * .6), (.26, .302 + .03 * jaw + c), (.42, .365 + c * .4), (.58, .385 * k), (.74, .365 * k), (.87, .275 * k), (.955, .155 * k), (1, .012)])
        self.front = _curve([(0, -.335), (.012, -.366), (.045, -.386), (.12, -.392), (.22, -.402), (.33, -.412), (.44, -.408), (.55, -.425), (.68, -.425), (.80, -.365), (.90, -.255), (.965, -.13), (1, .035)])
        self.back = _curve([(0, -.327), (.015, -.285), (.05, -.20), (.12, -.05), (.22, .12), (.33, .28), (.46, .385 * k), (.60, .43 * k), (.74, .41 * k), (.86, .32 * k), (.955, .19 * k), (1, .055)])
        plain = self.w
        # a head with age= or face= has a jaw with an angle and a neck under it; a plain one keeps the straight line it always had
        if self.face_given: self.back = _curve([(0, -.327), (.015, -.27), (.045, -.12), (.10, .02), (.20, .09), (.32, .20), (.46, .36 * k), (.60, .43 * k), (.74, .41 * k), (.86, .32 * k), (.955, .19 * k), (1, .055)])
        # where the ears were drawn to sit: the side of a head of no controls at their height. Without age= and face= they stay as they were
        self._side = (lambda z: Head._SIDE) if self.face_given else plain
        bell = lambda z, z0, s: math.exp(-((z - z0) / s) ** 2)
        wide, front, back = self.w, self.front, self.back
        self.w = lambda z: F['width'] * (wide(z) + .055 * F['chin_round'] * bell(z, .040, .065) - .017 * F['temple'] * bell(z, .61, .14) + .020 * F['cheekbone'] * bell(z, .37, .08)
                                         + .036 * F['jowl'] * bell(z, .13, .085)
                                         + (.055 * max(0, F['cheek_fullness']) * bell(z, .15, .12) + .016 * min(0, F['cheek_fullness']) * bell(z, .24, .10)))
        self.front = lambda z: F['depth'] * (front(z) - .030 * F['forehead'] * bell(z, .74, .13) - .028 * F['chin'] * bell(z, .065, .055) - .014 * F['chin_round'] * bell(z, .07, .045))
        self.back = lambda z: F['depth'] * back(z)
        self.nose = nose
        zs = [(.5 - .5 * math.cos(math.pi * i / rows)) * .55 + .45 * i / rows for i in range(rows + 1)]
        self._build(name, [(6.283185 * j / segments, z) for z in zs for j in range(segments)], segments, material)

    def _build(self, name, grid, segments, material):
        """Rings of `segments` points from the chin to the crown, closed at both ends. grid: (angle, height) of every point."""
        self._grid, rows = grid, len(grid) // segments - 1
        v = [self.point(a, z, 0, True) for a, z in grid]
        f = [(i * segments + j, i * segments + (j + 1) % segments, (i + 1) * segments + (j + 1) % segments, (i + 1) * segments + j) for i in range(rows) for j in range(segments)]
        f += [tuple(range(segments))[::-1], tuple(range(rows * segments, (rows + 1) * segments))]
        self.mesh = build.add(name, v, f, material=material); self.mesh['kit figure'] = 'head'      # said by the kit: this is a character (finding.is_character)
        self.shape = [(p - self.at) / self.size for p in v]        # the points as built, in head units and in the mesh's order: figure_check.face finds the head by them

    @classmethod
    def from_cuts(cls, rows=None, profile=None, ears=None, size=0.24, at=(0, 0, 0), material=None, name='head', segments=128, levels=96, face=None, form=None, mm=None):
        """A head from level cuts measured off drawings, chin to crown. The method (a table of cuts with an exponent each, a traced side line,
        coordinates in millimetres) is Andrew DiZenzo's anime-pilot (MIT, references/anime-pilot-licence.txt); the code is ours.

        Without rows it is the standard drawn head, CUTS['grown']; face, profile, form and ears given beside it stand, the rest is its own.

        rows: (z, half_width, front, back, widest, exponent), all in head heights. z from 0 (chin) to 1 (crown), rising; front and back: how
        far the cut reaches before and behind the head's axis; widest: the y of its widest place (negative is toward the face); exponent: the
        outline of the front half, 2 an ellipse, more a flatter face that turns harder at the temples. The back half stays that of Head().
        Heights between two rows are eased. head.cuts() gives the rows of any head, so one of the kit's can be the start.
        profile: the side line of nose, lips and chin, as head.profile takes it. ears: {'z':, 'size':, 'out':} as in CONTROLS; f.ears builds them.
        face: CONTROLS that place what is drawn on the head (eye_x, eye_z, eye_width, eye_height, nose_z, mouth_z ...), and the forms with it.
        The controls that shape the skin do nothing here: rows and form do.
        form: the soft forms on the cuts (FORM): one factor for all, or {'cheek': 1.4, 'jaw': 0}; 0 is the bare rows. With a side line the
        middle of the face is that line, and the forms stand beside it.
        mm: the height of the head on your drawing, chin to crown, in millimetres: rows (but the exponent), profile, ears' z and size and the
        lengths of face are then in millimetres of that drawing. size stays the size of the model.
        face= may be what load_face read from a saved head from cuts: rows, side line and form come with it."""
        age, drawn_at = getattr(face, 'age', None), None
        if rows is None and getattr(face, 'head_cuts', None):             # a saved head from cuts: what is given beside it stands
            if mm: raise ValueError('from_cuts: a saved face is in head heights; leave mm= out')
            kept = face.head_cuts; rows = kept['rows']; profile = kept['profile'] if profile is None else profile; form = kept['form'] if form is None else form
            drawn_at = kept.get('mm'); face = dict(face)
        elif rows is None and isinstance(face, dict) and set(CONTROLS) <= set(face):
            print('from_cuts: face= holds every control but no head: the standard head is built. To build a saved head, pass what load_face gave, unchanged, and change things beside it or after')
        _check_build(size, at, segments, levels, ears)
        if mm is not None:
            if not isinstance(mm, numbers.Real) or not 50 <= mm <= 2000: raise ValueError(f'from_cuts: mm={mm!r} is the height of the head on the drawing, chin to crown, such as 240')
            if rows is None: raise ValueError('from_cuts: mm= says in what rows are written; give rows')
            T = _table('from_cuts', rows, ('z', 'half_width', 'front', 'back', 'widest', 'exponent'), 4)
            if abs(T[-1][0] - mm) > 1e-6 * mm: raise ValueError(f'from_cuts: mm={mm:g} is the height of the head on the drawing, but the top row is at {T[-1][0]:g}: give the crown\'s height as mm=, with the chin at 0')
            rows = [(*(v / mm for v in r[:5]), *r[5:]) for r in T]; drawn_at = mm
            if profile is not None: profile = [tuple(v / mm for v in q) for q in _table('profile', profile, ('y', 'z', 'width'), 3)]
            if isinstance(face, dict): face = {k: v / mm if k in _LENGTHS and isinstance(v, numbers.Real) else v for k, v in face.items()}
            if isinstance(ears, dict): ears = {k: v / mm if k in ('z', 'size') and isinstance(v, numbers.Real) else v for k, v in ears.items()}
        if rows is not None and face is None:
            print('from_cuts: rows without face=: the drawn eyes, nose and mouth and the soft forms stand at the places of the standard head. Give face= the places on your drawing')
        if face is None or type(face) is dict:
            if rows is not None: face = {**CUTS['grown']['face'], **(face or {})}
        if rows is None:                                # the standard head, CUTS['grown']; what is given beside it stands
            std = CUTS['grown']; rows = std['rows']
            profile = std['profile'] if profile is None else profile; form = std['form'] if form is None else form
            if face is None or isinstance(face, dict): face = {**std['face'], **(face or {})}
        T = _rows(rows)
        self = cls.__new__(cls); self.size, self.at, self.age, self._cut, self._mm, self._clamp = size, Vector(at), age, T, drawn_at, False
        odd = sorted(set(ears or ()) - {'z', 'size', 'out'})
        if odd: raise ValueError(f'from_cuts: ears= takes z, size and out, not {", ".join(map(str, odd))}')
        placed = {'ear_' + k: v for k, v in (ears or {}).items()}
        if placed and isinstance(face or {}, dict): face = {**(face or {}), **placed}
        self.face, self.face_given = Face(_face(None, face, {})), True; self.face.of, self.face.age = self, age
        self.nose, self._side, self.form = self.face['nose'], lambda z: Head._SIDE, _form(form)
        z = [r[0] for r in T]
        self.w, front, self.back, self._mid, self._n = (_curve(list(zip(z, [r[i] for r in T]))) for i in range(1, 6))
        self.front = lambda h: -front(h)
        heights = [r[0] for r in T]
        if profile is not None:
            self._line = _side_line(profile); heights += [q[1] for q in profile if 0 <= q[1] <= 1]
        even = [(.5 - .5 * math.cos(math.pi * i / levels)) * .55 + .45 * i / levels for i in range(levels + 1)]
        zs = sorted(set(heights) | {h for h in even if min(abs(h - k) for k in heights) > .003})
        angles = [(t := 6.283185307179586 * j / segments) - .2 * math.sin(2 * t) for j in range(segments)]       # closer in front and behind
        self._points, self._form_given = profile if profile is None else [tuple(q) for q in profile], form
        if profile is not None: _on_front(self, profile)
        self._build(name, [(a, h) for h in zs for a in angles], segments, material)
        self._unfold()
        return self

    def _saved(self):
        """What builds this head from cuts again."""
        return {'rows': [list(r) for r in self._cut], 'profile': None if self._points is None else [list(q) for q in self._points], 'form': self.form, 'mm': self._mm}

    def _move(self):
        v = [self.point(a, z, 0, True) for a, z in self._grid]
        for p, q in zip(self.mesh.data.vertices, v): p.co = q
        self.mesh.data.update(); bpy.context.view_layer.update()
        self.shape = [(p - self.at) / self.size for p in v]

    def _unfold(self):
        """Only a head that folds is built again, with the soft forms held before the widest place: a sound one keeps every point."""
        folded = mesh_check.self_hits(self.mesh, quiet=True)['inside']
        if folded and not self._clamp:
            self._clamp = True; self._move(); folded = mesh_check.self_hits(self.mesh, quiet=True)['inside']
        if folded: print(f'from_cuts: {folded} faces of {self.mesh.name} pass through the skin: the rows are too narrow, an exponent too high or a form too strong for each other')

    def face_mask(self, point, normal):
        """Where a face is lit as on an egg, for toon.round_normals(mask=): 1 on the front of the face, eased to 0 behind the widest place (the
        jaw's hinge, the ears, the back of the head) and under the chin, which keep the skin's own normals."""
        x, y, z = (point - self.at) / self.size; zz = max(0, min(1, z))
        ease = lambda t: (t := max(0.0, min(1.0, t))) * t * (3 - 2 * t)
        mid = self._mid(zz) if hasattr(self, '_cut') else self.front(zz) + min(self.w(zz) * 1.05, (self.back(zz) - self.front(zz)) * .5)
        return ease((mid - y) / .12) * ease((normal.z + .85) / .35)

    def cuts(self, heights=None):
        """The skull of this head as rows for from_cuts: without eye sockets, nose or lips. For a head from cuts, its own rows."""
        if heights is None:
            if hasattr(self, '_cut'): return [tuple(r) for r in self._cut]
            heights = (0, .006, .012, .022, .033, .045, .07, .10, .13, .17, .22, .26, .33, .39, .42, .46, .50, .55, .58, .62, .68, .74, .80, .87, .90, .93, .955, .965, .985, 1)
        return [(z, self.w(z), -(q := self.local(0, z)).y, self.local(math.pi, z).y, self.local(math.pi / 2, z).y, 2.35) for z in heights]

    def profile(self, points):
        """Nose, lips and chin from a side drawing: the middle line of the face goes through it, and what that adds fades out to each side.
        points: (y, z, width) from below to above, in head heights: y as in the model (negative is forward), z up from the chin, width how
        far to each side it still shows (head.mm turns millimetres into head heights). Call it before anything is drawn on the face."""
        old, self._line = self._line, _side_line(points)
        try: _on_front(self, points)
        except ValueError: self._line = old; raise
        if hasattr(self, '_cut'): self._points, self._clamp = [tuple(q) for q in points], False
        self._move()
        if hasattr(self, '_cut'): self._unfold()
        return self

    def mm(self, millimetres):
        """Millimetres in head heights: of the drawing on a head built with from_cuts(mm=), else of this head as it is built."""
        return millimetres / (self._mm or self.size * 1000)

    def uv_mm(self, name='face mm'):
        """A UV map in millimetres (as head.mm reads them), seen from the front: u from the middle line (to the character's left), v up from
        the chin. A feature measured on a front drawing lies at those numbers. The back of the head has the same numbers as the front.
        It is for painting, not for baked maps: a picture on it needs a scale of 1 over its own size in millimetres, and toon(normal_map=)
        refuses it."""
        me = self.mesh.data; layer = me.uv_layers.get(name) or me.uv_layers.new(name=name, do_init=False)
        for loop in me.loops:
            p = self.shape[loop.vertex_index]; per = 1 / self.mm(1); layer.data[loop.index].uv = (p.x * per, p.z * per)
        return layer

    def _formed(self, x, z, w):
        """How far forward the soft forms move the skin at x, z, where the cut is w to each side. Placed by the drawn face (.face)."""
        F, K = self.face, self.form
        ex, ez, ew, eh, nz, mz = (F[k] for k in ('eye_x', 'eye_z', 'eye_width', 'eye_height', 'nose_z', 'mouth_z'))
        ax = abs(x); bell = lambda *t: math.exp(-sum(v * v for v in t)); soft = lambda *t: math.exp(-sum(v * v for v in t) ** 2)
        ease = lambda t: (t := max(0.0, min(1.0, t))) * t * (3 - 2 * t)
        top = ez + eh / 2 + .060                                                 # where a drawn brow lies
        soft_ = .5 + .5 * ease(ax / max(ex, .02))                     # softest in the middle, over the nose
        y = .012 * K['brow'] * soft_ * bell((z - top - .004) / (.095 if z < top + .004 else .065)) * ease((ex + ew * .6 - ax) / .14 + .5)
        u = max(-1.0, min(1.0, (ax - ex) / (ew / 2)))                            # -1 the inner corner, 1 the outer
        y -= K['hollow'] * (.031 + .012 * u) * bell((ax - ex) / (ew * .66), (z - ez + .004) / (eh * .5 + (.065 if z > ez else .030)))
        y -= .008 * K['bridge'] * bell(x / .05, (z - ez - .020) / .040)          # in at the top of the nose
        # the bridge: from nothing above the eyes, out and down to the tip, and back under it
        t = (ez + .06 - z) / max(ez + .06 - nz, .02)
        if t > 0:
            high = .034 * min(t, 1) ** 1.8 if t <= 1 else .034 * math.exp(-((t - 1) * (ez + .06 - nz) / .016) ** 2)
            y += K['bridge'] * high * bell(x / (.016 + .016 * min(t, 1)))
        y += .034 * K['cheek'] * bell((ax - ex - ew * .2) / .095, (z - ez + .130) / .075)
        y += .020 * K['muzzle'] * bell(x / .095, (z - mz - .008) / .058)
        y += .014 * K['fill'] * bell((ax - .115) / .055, (z - mz - .020) / .062)
        y += K['lips'] * (.004 * bell(x / .045, (z - mz - .015) / .012) + .002 * bell(x / .038, (z - mz + .017) / .012) - .003 * bell(x / .055, (z - mz) / .008))
        y += K['chin'] * (.016 * bell(x / .065, (z - .045) / .032) - .004 * bell(x / .075, (z - mz + .048) / .024))
        y -= .030 * K['temple'] * ease((ax / w - .5) / .5) * bell((z - ez - .08) / .17)
        y -= .032 * K['jaw'] * ease((ax / w - .45) / .55) * bell((z - .11) / .11)
        return y

    def _traced(self, x, z):
        """How far forward or back (y) the side line moves the skin at x, z."""
        z0, z1, ys, wide = self._line
        k = max(z0, min(z1, z)); out = abs(z - k) / .04; t = abs(x) / wide(k)
        if out >= 1 or t >= 1: return 0.0
        line, self._line = self._line, None
        try: d = ys(k) - self.local(0, k, True).y
        finally: self._line = line
        return d * (1 - t * t) ** 2 * (1 - out * out) ** 2

    def local(self, a, z, features=False):
        """Angle a round the head (0 the middle of the face, 90 degrees the character's left), height z from chin 0 to crown 1."""
        zz = max(0, min(1, z)); w, fr, bk = self.w(zz), self.front(zz), self.back(zz)
        if hasattr(self, '_cut'):
            mid, s, c = self._mid(zz), math.sin(a), math.cos(a); n = self._n(zz) if c > 0 else 2.35
            r = (abs(s) ** n + abs(c) ** n) ** (-1 / n); x, y = w * s * r, mid + ((mid - fr) if c > 0 else (bk - mid)) * -c * r
            if features and c > 0:
                # pushed back, never past the widest place: at the chin's tip the skin would cross itself
                back = lambda d: min(d, .8 * max(0.0, mid - y))
                f = -self._formed(x, z, w) * min(1.0, c / .3)
                y += back(f) if self._clamp else f      # held only on a head that folded without it (_unfold)
                if self._line: y += back(self._traced(x, z) * min(1.0, c / .3))
            return Vector((x, y, z))
        mid = fr + min(w * 1.05, (bk - fr) * .5) if bk - fr > 1e-6 else fr
        s, c = math.sin(a), math.cos(a); p = 2 / 2.35
        x = w * math.copysign(abs(s) ** p, s)
        y = mid - (mid - fr) * abs(c) ** p if c > 0 else mid + (bk - mid) * abs(c) ** p
        smooth = y
        if features and c > 0:
            F = self.face; g = lambda x0, z0, sx, sz: math.exp(-((x - x0) / sx) ** 2 - ((z - z0) / sz) ** 2)
            both = lambda x0, z0, sx, sz: g(x0, z0, sx, sz) + g(-x0, z0, sx, sz)
            up, low, mz, wn = F['nose_z'] - .30, F['mouth_z'] - .165, F['mouth_z'], F['nose_width']
            ex, ez = .165 + (F['eye_x'] - .168), .42 + (F['eye_z'] - .40)
            long = .060 + .5 * max(0, F['eye_z'] - .40 - up)                 # the bridge reaches up to eyes that sit higher
            y -= self.nose * (.034 * g(0, .305 + up, .026 * wn, .026) + .014 * F['bridge'] * g(0, .36 + up, .022 * wn, long)) - .016 * F['eye_depth'] * both(ex, ez, .085, .075)
            y -= .010 * both(.20, .25 + .5 * low, .08, .07) + F['lips'] * (.008 * g(0, mz, .05, .02) - .010 * g(0, .125 + low, .06, .018))
            y -= .022 * F['brow_ridge'] * (both(.13, ez + .10, .09, .035) + .6 * g(0, ez + .09, .06, .04))
            y -= .020 * F['cheekbone'] * both(.24, .35, .07, .05) + .022 * F['cheek_fullness'] * both(.21, .23, .085, .075)
            y -= .016 * F['jowl'] * both(.17, .10, .08, .065)
            if F['fold']:                                                   # a soft groove from the wing of the nose toward the corner of the mouth
                (a0, b0), q = map(Vector, _fold_line(F)), Vector((abs(x), z)); d = b0 - a0
                t = max(0, min(1, (q - a0).dot(d) / d.length_squared)); off = q - a0 - d * t; side = (off.x * -d.y + off.y * d.x) / d.length
                y += F['fold'] * math.sin(math.pi * (.08 + .84 * t)) * (.010 * math.exp(-(off.length / .018) ** 2) - .005 * math.exp(-((side - .028) / .022) ** 2 - (off.length - abs(side)) ** 2 / .0004))
            if self.face_given: y = smooth + (y - smooth) * min(1.0, c / .3)     # the features run out toward the side, alike on both
        if features and c > 0 and self._line: y += self._traced(x, z) * min(1.0, c / .3)
        return Vector((x, y, z))

    def point(self, a, z, out=0.0, features=False):
        """The same in world space, pushed out by `out` head heights."""
        p = self.local(a, z, features)
        if hasattr(self, '_cut') and abs(p.x) < 1e-9: p.x = 0.0        # the middle line: both sides mirror each other exactly
        if out:
            n = Vector((p.x * 1.05, p.y - .0, (z - .52) * (1.0 if z > .52 else .15)))
            p = p + n.normalized() * out
        return self.at + p * self.size

    def on_face(self, x, z, lift=0.0):
        """Project a drawing (x right of the middle, z up from the chin, in head heights) straight back onto the face."""
        o = self.at + Vector((x, -2, z)) * self.size
        ok, p, n, _ = self.mesh.ray_cast(o, Vector((0, 1, 0)))
        if not ok: p, n = self.at + Vector((x, self.front(max(0, min(1, z))) * .6, z)) * self.size, Vector((0, -1, 0))
        return p + Vector((0, -1, 0)) * lift * self.size

    def decal(self, name, outline, material, lift, rings=6, mm=False):
        """A flat drawn shape, any simple outline that can see its own middle, laid on the face. Stack them with growing lift: 0.004, 0.006 ...
        mm: outline and lift are millimetres from the middle line and the chin."""
        if mm: outline, lift = [(self.mm(x), self.mm(z)) for x, z in outline], self.mm(lift)
        n = len(outline); cx, cz = sum(p[0] for p in outline) / n, sum(p[1] for p in outline) / n
        v = [self.on_face(cx, cz, lift)] + [self.on_face(cx + (x - cx) * r / rings, cz + (z - cz) * r / rings, lift) for r in range(1, rings + 1) for x, z in outline]
        f = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)] + [(1 + (r - 1) * n + i, 1 + r * n + i, 1 + r * n + (i + 1) % n, 1 + (r - 1) * n + (i + 1) % n) for r in range(1, rings) for i in range(n)]
        o = build.add(name, v, f, material=material)
        if sum(p.normal.y for p in o.data.polygons) > 0: o.data.flip_normals()
        return o

    def _band(self, name, columns, material, lift, rows=6):
        """A flat drawn shape given as upright columns (x, low, high) from left to right. Unlike a decal it cannot fold over itself,
        whatever its outline: heads with age= or face= draw with it the shapes that no one point can see all of."""
        n, m = len(columns), rows + 1
        v = [self.on_face(x, lo + (hi - lo) * r / rows, lift) for x, lo, hi in columns for r in range(m)]
        o = build.add(name, v, [(i * m + r, (i + 1) * m + r, (i + 1) * m + r + 1, i * m + r + 1) for i in range(n - 1) for r in range(rows)], material=material)
        if sum(p.normal.y for p in o.data.polygons) > 0: o.data.flip_normals()
        return o

    def stroke(self, name, line, widths, material, lift, steps=8, mm=False):
        """A pen stroke on the face with a width at each point: lashes, brows, mouth, wrinkles. mm: line, widths and lift in millimetres."""
        if mm: line, widths, lift = [(self.mm(x), self.mm(z)) for x, z in line], [self.mm(w) for w in widths], self.mm(lift)
        P = [Vector((x, z, 0)) for x, z in line]; L = build.spline(P, steps); m = len(L) - 1; A, B = [], []
        for i, p in enumerate(L):
            t = i / m * (len(widths) - 1); k = min(int(t), len(widths) - 2); w = widths[k] + (widths[k + 1] - widths[k]) * (t - k)
            d = (L[min(i + 1, m)] - L[max(i - 1, 0)]).normalized(); q = Vector((-d.y, d.x, 0)) * w / 2; A.append(p + q); B.append(p - q)
        v = [self.on_face(q.x, q.y, lift) for q in A + B]
        o = build.add(name, v, [(i, i + 1, m + 2 + i, m + 1 + i) for i in range(m)], material=material)
        if sum(p.normal.y for p in o.data.polygons) > 0: o.data.flip_normals()
        return o


def _clip(poly, by):
    """Cut a polygon to the inside of a convex one, both anticlockwise."""
    for i in range(len(by)):
        a, b = by[i], by[(i + 1) % len(by)]; inside = lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0
        out = []
        for j in range(len(poly)):
            p, q = poly[j - 1], poly[j]; ip, iq = inside(p), inside(q)
            if ip != iq:
                d1 = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]); d2 = (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0]); t = d1 / (d1 - d2)
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
            if iq: out.append(q)
        poly = out
        if not poly: return []
    return poly


def _column(poly, x):
    """Where the upright line at x enters and leaves a convex polygon: (low, high), or None."""
    cut = [a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]) for a, b in zip(poly, poly[1:] + poly[:1]) if a[0] != b[0] and min(a[0], b[0]) <= x <= max(a[0], b[0])]
    return (min(cut), max(cut)) if cut else None


def eyes(head, m, x=None, z=None, width=None, height=None, tilt=None, look=(0, 0), open=None, brow=None, brow_tilt=6, lash=None, mm=False):
    """Drawn anime eyes in layers: white, iris with a lit lower half, pupil, two glints, a heavy upper lash with a flick, a light lower lash,
    the fold of the lid and a brow. m: a dict of materials (white, iris, iris_low, pupil, glint, lash, brow). look moves the irises, from
    -1 to 1. open: 1 wide, 0.5 calm, 0 closed (a single curved lash). What is not given (x, z, width, height, tilt, open, brow) is the
    head's own (.face): its age and controls. mm: the x, z, width, height, brow and lash that you give are millimetres (x from the middle
    line, z from the chin), as measured on a front drawing: head.mm says whose millimetres."""
    if mm: x, z, width, height, brow, lash = (None if v is None else head.mm(v) for v in (x, z, width, height, brow, lash))
    lash = .024 if lash is None else lash
    F = head.face; x = F['eye_x'] if x is None else x; z = F['eye_z'] if z is None else z; width = F['eye_width'] if width is None else width
    height = F['eye_height'] if height is None else height; tilt = F['eye_tilt'] if tilt is None else tilt
    brow = F['brow_height'] if brow is None else brow; open = 1.0 - .4 * F['lid'] if open is None else open
    made = []; oval = lambda cx, cz, a, b, n=40: [(cx + a * math.cos(6.283185 * i / n), cz + b * math.sin(6.283185 * i / n)) for i in range(n)]
    for s, side in ((1, 'L'), (-1, 'R')):
        ct, st = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))

        def put(u, v):                                      # u outward from the nose, v up, in eye widths and heights
            a, b = u * width / 2, v * height / 2; a, b = a * ct - b * st, a * st + b * ct
            return s * (x + a), z + b
        if open <= .08:
            made.append(head.stroke('lash.' + side, [put(u, .10 - .42 * (1 - u * u)) for u in (-.95, -.5, 0, .5, .95, 1.12)], [.2 * lash, .8 * lash, lash, lash, .7 * lash, .1 * lash], m['lash'], _lift(head, .012))); top = .2
        else:
            hi, lo = .92 * open + .02, .88
            up = lambda u: hi * (1 - abs(u) ** 2.5) ** .62 - .10 * (u < 0) * abs(u); dn = lambda u: -lo * (1 - abs(u) ** 2.2) ** .75
            ring = [put(u, dn(u)) for u in [-.93 + 1.86 * i / 22 for i in range(23)]] + [put(u, up(u)) for u in [.93 - 1.86 * i / 22 for i in range(23)]]
            if s < 0: ring = ring[::-1]
            made.append(head.decal('eye white.' + side, ring, m['white'], _lift(head, .004)))
            ix, iz = s * x + look[0] * .026 - s * .008, z + look[1] * .02 + .002; a, b = width * .355, height * .455
            cap = [(ix + a * math.cos(t), iz + b * (math.sin(t) if math.sin(t) > .30 else .30 + .16 * (1 - abs(math.cos(t))))) for t in [6.283185 * i / 48 for i in range(48)]]
            for nm, sh, mat, lift in (('iris', oval(ix, iz, a, b), 'iris', .0060), ('iris light', oval(ix, iz - b * .34, a * .80, b * .60), 'iris_low', .0074), ('pupil', oval(ix, iz + b * .06, a * .42, b * .46), 'pupil', .0088),
                                      ('iris top', cap, 'pupil', .0080)):
                if nm == 'iris top' and head.face_given:     # its lower edge arches, and a lid leaves it a shape that folds over as a fan
                    columns = []
                    for i in range(25):
                        u = -.953 + 1.906 * i / 24; x_ = ix + a * u; cut = _column(ring, x_)
                        from_, to_ = iz + b * (.30 + .16 * (1 - abs(u))), iz + b * math.sqrt(1 - u * u)     # not lo and hi: the lids above are drawn by those
                        if cut: from_, to_ = max(from_, cut[0]), min(to_, cut[1])
                        if cut and to_ > from_: columns.append((x_, from_, to_))
                    if len(columns) > 1: made.append(head._band(f'{nm}.{side}', columns, m[mat], _lift(head, lift), 4))
                    continue
                c = _clip(sh, ring)
                if len(c) > 2: made.append(head.decal(f'{nm}.{side}', c, m[mat], _lift(head, lift)))
            for nm, gx, gz, r in (('glint', -.36, .42, .30), ('glint low', .42, -.46, .15)):
                spot = oval(ix + gx * a, iz + gz * b, a * r, b * r * 1.05, 24)
                if head.face_given: spot = _clip(spot, ring)        # a heavy lid cuts the glint too; a head of no age keeps it whole, as it was
                if len(spot) > 2: made.append(head.decal(f'{nm}.{side}', spot, m['glint'], _lift(head, .0125), 3))
            made.append(head.stroke('lash.' + side, [put(u, v) for u, v in ((-1.0, up(-.93) - .16), (-.8, up(-.8) + .02), (-.35, up(-.35) + .05), (.2, up(.2) + .05), (.7, up(.7) + .04), (.97, up(.9) - .04), (1.24, up(.93) - .10))], [.15 * lash, .75 * lash, lash, 1.1 * lash, 1.25 * lash, 1.1 * lash, .05 * lash], m['lash'], _lift(head, .014)))
            made.append(head.stroke('lower lash.' + side, [put(u, dn(u) - .03) for u in (.05, .35, .65, .90)], [.02 * lash, .30 * lash, .40 * lash, .15 * lash], m['lash'], _lift(head, .011))); top = hi
            made.append(head.stroke('fold.' + side, [put(u, up(u * .92) + .27) for u in (-.55, -.1, .4, .85)], [.03 * lash, .22 * lash, .25 * lash, .04 * lash], m.get('fold', m['lash']), _lift(head, .011)))
        bz = z + height * .5 * max(top, .5) + brow * .42; bt = math.tan(math.radians(brow_tilt))
        made.append(head.stroke('brow.' + side, [(s * (x + (u - .02) * width * .62), bz - (u * u) * .020 - u * .5 * bt * width) for u in (-1, -.4, .3, 1)], [w * F['brow_weight'] for w in (.013, .017, .014, .002)], m['brow'], _lift(head, .012, alone=True)))
    return made


def mouth(head, m, z=None, width=None, smile=None, open=0.0, x=0.0, mm=False, band=False):
    """m: dict(line=, inside=, tongue=). open 0 is a line, 1 a happy open mouth. z, width and smile not given are the head's own. A head with
    a fold (.face['fold']) gets it drawn too, one line on each side in m['fold'] ('crease.L', 'crease.R'). mm: z, width and x in millimetres.
    band: fill the open mouth in columns, as heads with age= or face= always do, tongue and all. Ask for it for a smile barely open: the
    plain fill folds there into a V."""
    if mm: z, width, x = (None if v is None else head.mm(v) for v in (z, width, x))
    F = head.face; z = F['mouth_z'] if z is None else z; width = F['mouth_width'] if width is None else width; smile = F['mouth_curve'] if smile is None else smile
    full = .4 + .6 * F['lips']
    c = lambda u: z + smile * .030 * (u * u - .45)
    creases = []
    if F['fold'] > 0:                                   # a drawn line: light and shadow alone leave a box round the mouth, or nothing
        (ax, az), (bx, bz) = _fold_line(F); more = max(0, smile - max(F['mouth_curve'], 0)); weight = .0042 * F['fold'] * (1 + .5 * more); az += .004 * more; bz += .008 * more     # a smile deepens it
        for s, side in ((1, 'L'), (-1, 'R')):
            line = [(s * (ax + (bx - ax) * t + .012 * math.sin(math.pi * t)), az + (bz - az) * t) for t in (.08, .30, .52, .76)]
            creases.append(head.stroke('crease.' + side, line, [w * weight for w in (.25, 1, .8, .15)], m.get('fold', m['line']), _lift(head, .008, alone=True)))
    if open <= 0: return creases + [head.stroke('mouth', [(x + u * width / 2, c(u)) for u in (-1, -.5, 0, .5, 1)], [w * full for w in (.002, .0062, .0052, .0062, .002)], m['line'], _lift(head, .010, alone=True))]
    h = width * .72 * open; U = [-1 + 2 * i / 20 for i in range(21)]
    top, low = [(x + u * width / 2, c(u)) for u in U], [(x + u * width / 2 * .98, c(u) - h * (1 - abs(u) ** 2.4) ** .7) for u in reversed(U)]
    ring = (top + low)[::-1]; lo = lambda u: c(u) - h * (1 - abs(u) ** 2.4) ** .7 + .001
    V = [-.60 + 1.2 * i / 14 for i in range(15)]; t = [(x + u * width / 2, lo(u)) for u in V] + [(x + u * width / 2, lo(u) + h * .42 * (1 - (u / .61) ** 2)) for u in reversed(V)]
    band = band or head.face_given
    inside = head._band('mouth', [(x + u * width / 2, c(u) - h * (1 - abs(u) ** 2.4) ** .7, c(u)) for u in [.999 * u_ for u_ in U]], m['inside'], _lift(head, .006)) if band else head.decal('mouth', ring, m['inside'], .006)
    tongue = head._band('tongue', [(x + u * width / 2, lo(u), lo(u) + h * .42 * (1 - (u / .61) ** 2)) for u in V], m['tongue'], _lift(head, .008)) if band else head.decal('tongue', t, m['tongue'], _lift(head, .008))
    return creases + [inside, tongue, head.stroke('lip', top[::4] + [top[-1]], [w * full for w in (.003, .0075, .0075, .003)], m['line'], _lift(head, .011))]


def nose(head, material, z=None, size=None, side=1, mm=False):
    """The nose of a drawn face: one short tick on the shadow side. Give the head nose=0.4 and soften its normals, so that no crumbs of shading
    collect round it. z and size not given are the head's own. mm: z in millimetres from the chin; size stays a factor."""
    if mm and z is not None: z = head.mm(z)
    z = head.face['nose_z'] if z is None else z; size = head.face['nose_width'] if size is None else size
    return [head.stroke('nose', [(side * .004 * size, z + .030 * size), (side * .015 * size, z + .006 * size), (side * .002 * size, z - .004 * size)], [.001, .0075 * size, .002], material, _lift(head, .010, alone=True))]


def _ear_path(head, z, grown):
    """The middle line of the left ear in head units, lobe first. On a head of no age it moves by the side of the head at the ears' height.
    On a head with age= or face= each of its points is set from the skin beside it: the lobe on it, and the middle standing off by what it
    does on the plain head and what ear_out adds, however low or high the ear."""
    F = head.face; move = head.w(z) - head._side(z)
    path = []
    for x, y, dz, off, clear in ((.352, .02, -.085, 0, .001), (.392, .035, -.02, .012, .038), (.418, .06, .06, .035, .048), (.400, .075, .10, .038, .026)):
        h, y = z + dz * grown, y * F['depth']
        at = x + move
        if head.face_given:
            hit, p, _, _ = head.mesh.ray_cast(head.at + Vector((2, y, max(0.0, h))) * head.size, Vector((-1, 0, 0)))
            if hit: at = (p.x - head.at.x) / head.size + clear - (.004 if hasattr(head, '_cut') else 0)      # from cuts the side falls away faster: nearer, or a slit shows
        path.append((at + F['ear_out'] * off, y, h))
    return path


def ears(head, material, inner=None, size=None, z=None):
    F = head.face; z = F['ear_z'] if z is None else z; grown = F['ear_size'] / .17; size = F['ear_size'] if size is None else size
    out = []; path = _ear_path(head, z, grown)
    for s, n in ((1, 'L'), (-1, 'R')):
        P = [head.at + Vector((s * x, y, h)) * head.size for x, y, h in path]
        o = build.tube('ear.' + n, P, [r * head.size * size / .17 for r in (.022, .046, .058, .030)], 20, flat=.42, face=(s * .85, -.55, 0), steps=6, material=material); out.append(o)
        if inner:
            Q = [p + Vector((s * .010, -.022, 0)) * head.size for p in P[1:]]; out.append(build.tube('ear in.' + n, Q, [r * head.size for r in (.012, .030, .010)], 14, flat=.3, face=(s * .85, -.55, 0), steps=6, material=inner))
    return out


# ------------------------------------------------------------------ hair
def lock(name, points, width, thick=.35, out=None, tip=.02, root=.55, full=.38, steps=7, material=None, hug=None):
    """One lock: a blade with a ridge along its back, so light breaks along its length, ending in a point. out: a function(point) giving the
    direction away from the head. width at its widest; full: where along the length that is. hug: a function(middle, point) that moves each
    point of a cross section, to bend a broad lock round the head: a flat one stands off it at both edges."""
    L = build.spline([Vector(p) for p in points], steps); n = len(L) - 1
    sec = [(-1, 0), (-.72, .42), (-.30, .82), (0, 1), (.30, .82), (.72, .42), (1, 0), (.5, -.45), (0, -.55), (-.5, -.45)]; k = len(sec); v = []
    for i, p in enumerate(L):
        u = i / n; d = (L[min(i + 1, n)] - L[max(i - 1, 0)]).normalized()
        w = width / 2 * (root + (1 - root) * math.sin(math.pi / 2 * min(1, u / full)) if u < full else tip + (1 - tip) * math.cos(math.pi / 2 * (u - full) / (1 - full)) ** .72)
        o = (out(p) if out else Vector((0, -1, 0))); o = (o - d * o.dot(d)); o = o.normalized() if o.length > 1e-6 else Vector((0, 0, 1)); s = d.cross(o)
        v += [hug(p, q) if hug else q for q in (p + s * a * w + o * b * w * thick for a, b in sec)]
    f = [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(n) for j in range(k)] + [tuple(range(k))[::-1], tuple(range(n * k, (n + 1) * k))]
    o = build.add(name, v, f, material=material); build._outward(o)
    return o


def on_head(head, a0, a1, z0, z1, lift=.05, drop=0.0, flick=0.0, points=8):
    """A path over the skull from angle a0, height z0 to a1, z1 (degrees, head heights), then `drop` head heights straight down, with the end
    turned outward by `flick`. This is how hair falls: it hugs the skull, then hangs."""
    P = []
    for i in range(points):
        t = i / (points - 1); e = t * t * (3 - 2 * t)
        P.append(head.point(math.radians(a0 + (a1 - a0) * e), z0 + (z1 - z0) * (t ** 1.25), lift * (.55 + .45 * min(1, 2.5 * t))))
    if drop:
        q = P[-1]; o = Vector((q.x - head.at.x, q.y - head.at.y, 0)).normalized()
        for i in range(1, 6): t = i / 5; P.append(q + Vector((0, 0, -drop * head.size * t)) + o * head.size * (flick * t ** 3 + .02 * math.sin(math.pi * t)))
    elif flick:
        q = P[-1]; P[-1] = q + Vector((q.x - head.at.x, q.y - head.at.y, 0)).normalized() * flick * head.size
    return P


def _past_ears(head, path):
    """A lock's path led out round the ears of a head with age= or face=: ears that are long or stand off would show through the hair."""
    if not head.face_given: return path
    if hasattr(head, '_cut') and all(head.face[k] <= CONTROLS[k][3] for k in ('ear_size', 'ear_out')): return path      # usual ears on a head from cuts stay
    # under the locks as they fall: leading them round (short steps, pushed out) made the shade on the hair ragged
    F = head.face; grown = F['ear_size'] / .17; ear = _ear_path(head, F['ear_z'], grown)
    reach = _curve([(h, x + r * F['ear_size'] / .17 * .55) for (x, _, h), r in zip(ear, (.022, .046, .058, .030))])
    low, high = ear[0][2] - .07, ear[-1][2] + .06
    fine = [path[0]]
    for a, b in zip(path, path[1:]):         # a long lock hangs in long steps that pass an ear by: cut those beside it into short ones
        za, zb = sorted(((a.z - head.at.z) / head.size, (b.z - head.at.z) / head.size))
        n = max(1, math.ceil((zb - za) / .05)) if za < high + .15 and zb > low - .15 else 1
        fine += [a.lerp(b, i / n) for i in range(1, n + 1)]
    Q = [(p - head.at) / head.size for p in fine]
    need = [(q.z, max(0.0, reach(q.z) + .022 - abs(q.x))) for q in Q if low < q.z < high and -.12 < q.y < .22]
    out = []
    for p, q in zip(fine, Q):                # eased in and out above and below, so that the lock swells round the ear and does not kink
        side = min(1.0, max(0.0, min(q.y + .17, .30 - q.y) / .10))             # eased front to back too: a sharp edge here jags every lock that crosses it
        push = max((d * max(0.0, 1 - ((q.z - z) / .16) ** 2) for z, d in need), default=0) * side * side * (3 - 2 * side)
        out.append(p + Vector((math.copysign(push, q.x) * head.size, 0, 0)))
    return out


class _Dome:
    """The surface the hair lies on: a rounded volume about a point level with the ears, widest there and closing over the skull in one curve
    from every side. Where the skull itself stands out further (with `gap` on it), the hair goes over the skull. Directions are from the
    middle; distances in head units."""
    N = 2.1                                                     # 2 is an ellipse; a little more fills the shoulders of it

    def __init__(self, head, lift, rise):
        from mathutils.bvhtree import BVHTree
        F = head.face; self.head = head; self.gap = lift * .6
        self.c = Vector((0, .02 * F['depth'], .50))
        self.a = head.w(.58) + lift * 1.35                      # half the width, at the ears
        self.b = head.back(.60) - self.c.y + lift * 1.25        # behind
        self.f = self.c.y - head.front(.80) + lift * .65        # in front: over the forehead, not a peak
        self.top = 1.0 + rise - self.c.z
        self.skull = BVHTree.FromPolygons(head.shape, [tuple(p.vertices) for p in head.mesh.data.polygons])

    def reach(self, u):
        n = self.N; d = self.b if u.y > 0 else self.f
        return (abs(u.x / self.a) ** n + abs(u.y / d) ** n + abs(u.z / self.top) ** n) ** (-1 / n)

    def skin(self, u):
        hit = self.skull.ray_cast(self.c, u)[0]
        return (hit - self.c).length if hit else 0.0

    def point(self, u, out=0.0):
        """The head-unit point in direction u, `out` outside the surface."""
        u = u.normalized(); return self.c + u * (max(self.reach(u), self.skin(u) + self.gap) + out)

    def world(self, p): return self.head.at + p * self.head.size


def _way(azimuth, up):
    """A direction: azimuth 0 is the face, 90 degrees the character's left; up in degrees from level."""
    a, e = math.radians(azimuth), math.radians(up)
    return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))


_WHORL = (180, 66)                                              # a little behind the top: every lock starts here, and the parting begins here


def _fall(D, via, tip, z_end, off, flick=0.0, stand=0.0, sway=0.0, curl=0.0, wave=0.0, points=12):
    """A lock's path (world): from the whorl over the dome by way of `via` to `tip` (both (azimuth, up)); if z_end is lower than that, on
    down to it, drawn in toward the neck, swung sideways by sway, its end turned out by flick (in, if under zero). off: (root, middle, end),
    how far off the dome, sunk into the cap at the root; stand: how much more the very end leaves it; curl: degrees the point turns
    sideways; wave: degrees of an S on the way."""
    a, b, c = _way(*_WHORL), _way(*via), _way(*tip); P = []; root, mid, end = off
    for i in range(points):
        t = i / (points - 1); u = a.slerp(b, t).slerp(b.slerp(c, t), t)
        turn = math.radians(curl * t * t * (3 - 2 * t) + wave * math.sin(math.tau * t) * math.sin(math.pi * t))      # flat at both ends: a kink there creases the lock
        x, y = u.x, u.y
        u = Vector((x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(turn), u.z))
        e = min(1.0, t / .6); e = e * e * (3 - 2 * e)
        P.append(D.point(u, root + (mid - root) * e + (end - mid) * t ** 3 + stand * t ** 3))
    q = P[-1]
    if z_end < q.z - .02:
        o = Vector((q.x, q.y - D.c.y, 0)).normalized(); r = math.hypot(q.x, q.y - D.c.y); drop = q.z - z_end
        for i in range(1, 7):
            t = i / 6; z = q.z - drop * t                                        # drawn in by height, so that a short lock stays outside a long one
            far = r * (1 - .20 * min(1.0, (q.z - max(z, -.10)) / .55) ** 2) + .16 * max(0.0, -.10 - z) * r + flick * t ** 3      # in to the neck, and below it a little wider
            swing = sway * math.sin(math.pi * t) ** 2 + math.radians(curl) * r * .5 * t ** 2 * min(1.0, drop / .55)
            P.append(Vector((o.x * far - o.y * swing, D.c.y + o.y * far + o.x * swing, q.z - drop * t)))
    return [D.world(p) for p in P]


def _even(path, n):
    """The same smooth path as n + 1 points equally far apart along it."""
    L = build.spline(path, 8); far = [0.0]
    for a, b in zip(L, L[1:]): far.append(far[-1] + (b - a).length)
    out, j = [], 0
    for i in range(n + 1):
        d = far[-1] * i / n
        while j < len(L) - 2 and far[j + 1] < d: j += 1
        out.append(L[j].lerp(L[j + 1], min(1.0, (d - far[j]) / max(far[j + 1] - far[j], 1e-9))))
    return out


def _round(D):
    """For lock(hug=): bends each cross section round the dome, and round the neck where the lock hangs below it."""
    S = D.head.size
    far = D.reach                                               # the dome alone: the skull's own bumps would tear the edges of a lock
    def move(middle, q):
        P = (middle - D.head.at) / S; Q = (q - D.head.at) / S; u = (P - D.c).normalized(); v = (Q - D.c).normalized()
        over = (P - D.c).length - far(u); lift = (Q - P).dot(u); dome = D.c + v * (far(v) + over + lift)
        flat = Vector((P.x, P.y - D.c.y, 0)); w = Vector((Q.x, Q.y - D.c.y, 0))
        hang = Vector((0, D.c.y, Q.z)) + w.normalized() * (flat.length + (Q - P).dot(flat.normalized())) if flat.length > 1e-6 and w.length > 1e-6 else Q
        k = min(1.0, max(0.0, (P.z - D.c.z + .02) / .14))
        return D.world(hang.lerp(dome, k))
    return move


def hair(head, material, fringe=7, fringe_z=None, part=.12, length=.12, back=11, sides=True, width=.20, lift=.055, flick=.05, seed=2, wild=.5, calm=.4):
    """A whole head of hair: a dome over the skull, widest at the ears, with every lock starting at one whorl a little behind the top,
    lying on the dome and leaving it only toward its point. A cap under them; the back in two layers, long locks under shorter ones; one
    clear lock before each ear; the fringe in two or three groups, its points at the brow, the outer ones longer. part: where the
    parting is, -1 to 1 across the forehead. length: how far it hangs below the jaw. wild: 0 smooth to 1 ruffled (a higher crown, ends
    further off). fringe: how many points, 0 for none; back: how many locks behind, 0 for none (an undercut). length under 0 is a crop: blunt
    ends on one line. A long fall hangs straight and does not know the body: lead it over the shoulders by hand. Change fringe and sides by
    hand with lock(on_head(...)): on top of this hair it needs lift .12 to .14, or it lies inside the locks. Few big locks and some middle
    ones read as designed, equal ones as a comb. No stray hairs are made: under a two-tone shade a hair-thin lock reads as a crack.
    For a script written before the dome: the same call gives shorter hair (its lowest point at length=.12 is about .1 under the chin, .19
    before) and a higher crown, so a hat, band or goggles fitted to the old hair sinks in: move it out. back= sets the count as before only
    from 11 up. calm=.4 is on by default, and a Subdivision Surface modifier added afterwards drops its custom normals.
    Every object says what it is, as properties a .glb keeps when extras are exported (the kit's export does): o['hair group'] is 'front'
    (the fringe), 'main' (cap and side hair), 'ears' (the lock before each ear) or 'back'; o['hair swings'] is True only for an 'ears' or
    'back' lock long enough to swing. Nothing here moves them: it tells springs and checks which to take.
    calm: how much of each lock's light comes from one smooth shell round all the hair (0 to 1), so that a two-tone shade falls in one or two
    shapes that follow the head instead of splinters. These are custom normals and leave in a .glb. 0 for the bare surface (hair that is lit
    softly, sculpted or baked); they are set by toon.round_normals, so without the cel skill the surface stays bare."""
    if isinstance(calm, bool) or not isinstance(calm, (int, float)) or not 0 <= calm <= 1: raise ValueError(f'hair: calm={calm!r} is a number from 0 to 1')
    if fringe_z is None:                                    # the points at the brows: they move with the eye line, and come down over eyes drawn narrow
        F = head.face; fringe_z = .52 + (F['eye_z'] - .40)
        if not getattr(head, '_cut', None): fringe_z = min(fringe_z, F['eye_z'] + F['eye_height'] / 2 + F['brow_height'] * .42 - .035)
    r = random.Random(seed); S = head.size; made = []
    D = _Dome(head, lift, max(lift, .055) * (1.19 + 1.17 * wild * wild))      # the crown: .08 of the head smooth, .15 ruffled
    middle = D.world(D.c); out = lambda p: p - middle; hug = _round(D)

    def tiled(by):                                          # a lock laid like a roof tile, one edge over its neighbour: two at one depth cross in zigzags
        return lambda p: (p - middle).normalized() + Vector((0, 0, 1)).cross(p - middle).normalized() * by

    # the cap: fills between the locks, from the hairline to the top, just under them
    N, M = 64, 26; v = []; hl = lambda a: .80 if abs(a) < .62 else .80 - .32 * min(1, (abs(a) - .62) / .75)      # the cap stops at the hairline
    for j in range(N):
        a = 6.283185 * j / N; a = a - 6.283185 if a > math.pi else a; lo = hl(a) - (.14 * min(1, max(0, abs(a) - 2.25) / .6))
        u0 = (head.local(a, lo) - D.c).normalized()
        for i in range(M + 1):
            t = i / M; u = u0.slerp(Vector((0, 0, 1)), t); full = min(1.0, t * 3.2); skin = D.skin(u) + lift * .4
            v.append(D.world(D.c + u * (skin + (max(skin, D.reach(u) + (-.008 if fringe else .018)) - skin) * full)))
    f = [(j * (M + 1) + i, ((j + 1) % N) * (M + 1) + i, ((j + 1) % N) * (M + 1) + i + 1, j * (M + 1) + i + 1) for j in range(N) for i in range(M)]
    cap = build.add('hair cap', v, f, material=material); build._outward(cap); made.append(cap)

    def add(name, via, tip, z_end, wide, off=(-.014, .004, .004), ridge=.030, bend=True, tile=0.0, **kw):
        path = {k: kw.pop(k) for k in ('flick', 'stand', 'sway', 'curl', 'wave') if k in kw}
        if 'end' in kw: kw['tip'] = kw.pop('end')
        path = _fall(D, via, tip, z_end, off, **path)
        path = _even(path, 44)                                  # lock() tapers by point (crowded ones make a blunt knob), and these are too close for _past_ears to split
        if head.face_given and name.startswith('hair'): path = _past_ears(head, path)
        made.append(lock(name, path, wide * S, min(.5, ridge * 2 / max(wide, 1e-6)), tiled(tile) if tile else out, material=material, hug=hug if bend else None, steps=1, **kw))

    def level(a, z):                                        # how far up from level, at azimuth a, the dome is at height z
        low, high = -37.0, 70.0
        for _ in range(24):
            mid = (low + high) / 2; low, high = (mid, high) if D.point(_way(a, mid)).z < z else (low, mid)
        return low
    jit = lambda by: r.uniform(-by, by)
    # the back: long locks under, shorter ones of unlike width over them, both in an S
    under = 0 if back <= 0 else max(3, round(back * .55)) | 1; over = 0 if back <= 0 else max(2, back - under)      # back=0: none behind, an undercut
    broad = min(2.0, max(1.0, 11 / max(back, 1)) ** .6)                  # fewer locks are broader, so that they still close
    crop = min(1.0, max(0.0, -length / .2))                              # hair that ends above the jaw is cropped: blunt ends on one line, no tail
    cut = dict(end=.02 + .10 * crop) if crop else {}      # how blunt a lock ends
    for i in range(under):
        t = i / (under - 1) * 2 - 1; a = 180 + t * 78 + jit(4); big = (1.18, .82, 1.24, .84, 1.06)[i % 5]
        end = -length + .03 + .05 * abs(t) * (1 - crop) + jit(.035) * (.5 + wild) * (1 - .7 * crop) + (0, .06, -.04, .03, -.06, .05, -.02)[i % 7] * (1 - crop)      # no row of teeth at the nape
        add(f'hair back.{i}', (180 + t * 58, 26), (a, level(a, max(end, .44))), end, width * 1.85 * big * broad, (-.020, -.010, -.012), .026,
            tile=.12 if t > 0 else -.12, flick=flick * r.uniform(-.8, 0), sway=.028, curl=(t * 12 + jit(3)) * (1 - .6 * crop), wave=4 * (1 - crop), root=.24, full=.58 + .14 * crop, **cut)
    for i in range(over):
        t = (i + .5) / over * 2 - 1; a = 180 + t * 84 + jit(7); big = (1.34, .84, 1.12, .78, 1.22, .92)[i % 6]
        end = .22 + .10 * (i % 2) * (1 - .6 * crop) + jit(.05) * (.5 + wild) * (1 - .7 * crop) - max(length, -.1) * .3
        add(f'hair back.{under + i}', (180 + t * 60, 36), (a, level(a, max(end, .46))), end, width * 1.62 * big * broad, (-.045, .022, .028), .036,
            tile=.12 if t > 0 else -.12, sway=.020, curl=(t * 14 + 6 + jit(4)) * (1 - .6 * crop), wave=5 * (1 - crop), root=.22, full=.42 + .2 * crop, **cut)
    for i, a in enumerate((158, 184, 207) if under else ()):    # short ones under them at the nape, so that no notch opens between two points
        end = max(-.01 - length * .5, .22 - .02 * (i == 1)) if crop else -.01 - length * .5
        add(f'hair under.{i}', (a, 10), (a, level(a, .50)), end + jit(.02) * (1 - .7 * crop), width * 1.5 * (1.0, 1.18, .9)[i] * (1 + .2 * crop), (-.046, -.040, -.036), .020,
            root=.40, full=.68 + .1 * crop, **cut)
    if sides:
        for s in (1, -1):
            n = 'L' if s > 0 else 'R'
            add(f'hair side.0{n}', (s * 132, 24), (s * 108, level(s * 108, .46)), -length + .02 + jit(.03), width * 1.35 * (1 + .25 * crop), (-.014, .004, .008), flick=-.02, curl=-s * 8 * (1 - crop), root=.22, full=.50 + .18 * crop, **cut)
            add(f'hair side.1{n}', (s * 100, 40), (s * 88, level(s * 88, .50)), .14 - length + jit(.03), width * 1.35 * (1 + .25 * crop), (-.018, -.006, -.006), flick=-.02, curl=-s * 4, root=.24, full=.55 + .15 * crop, **cut)    # over the ear, filling behind the front lock
            # the one lock before the ear, temple to jaw
            add(f'hair side.2{n}', (s * 62, 36), (s * 60, level(s * 60, .52)), .22 - length * .6 + jit(.015), width * 1.35 * r.uniform(.96, 1.04), (-.045, .022, .026), .036,
                flick=-.02, curl=-s * 3, root=.30, full=.55 + .1 * crop, **cut)
    # the fringe: groups that overlap at the root and part at the points, each point turned to one side
    p0 = part * 34
    plan = ((-1.0, -.085, .95, -1), (-.68, -.030, .70, -1), (-.38, .000, 1.34, -1), (-.10, -.022, .80, -1), (.17, -.004, 1.20, 1), (.52, .006, .68, 1), (.98, -.085, 1.12, 1))
    for i in range(fringe):                                 # the plan read as a curve across the forehead, for any number of points
        k = i * 6 / (fringe - 1) if fringe > 1 else 3.0; j = min(int(k), 5); f_ = k - j
        at, up, big = (plan[j][c] + (plan[j + 1][c] - plan[j][c]) * f_ for c in range(3)); turn = plan[round(k)][3]
        if fringe != 7: big = plan[i % 7][2] if fringe > 7 else (.92, 1.08, 1.0)[i % 3]
        big *= min(2.2, max(.6, (7 / fringe) ** .85))                    # fewer points are broader, more are finer
        a = at * 50 + jit(2.5); z1 = fringe_z + up + jit(.012) * wild; side = turn if abs(at) > .2 else (1 if a > p0 else -1)
        via = (p0 + (a - p0) * .55 - side * 6, 48 + 140 * (fringe_z - .52))      # eyes that sit higher or lower lift or drop the whole lock
        add(f'fringe.{i}', via, (a - side * 5, level(a - side * 5, z1)), 9, width * big * 1.12, (-.030, (.052 + .008 * (i % 2)) if abs(at) < .8 else .046, .052), .030,
            curl=side * (15 + jit(4)), root=.24, full=.56)
    for o in made:
        kind = o.name.split('.')[0]; n = o.name[len('hair '):]
        group = 'front' if kind == 'fringe' else 'ears' if n.startswith('side.2') else 'back' if n.startswith(('back', 'under')) else 'main'
        o['hair group'] = group                              # by what moved on the game's figures: fringe, cap and side hair never did
        o['hair swings'] = group in ('ears', 'back') and min(v.co.z for v in o.data.vertices) < head.at.z + (.25 if group == 'ears' else .05) * S      # a short one does not: to the jaw, below the chin
    toon = _toon() if calm else None
    if toon:
        for o in made: toon.round_normals(o, middle, calm, (D.a, D.b, D.top * 1.5))      # the egg of a face, round the dome and drawn down over the fall
    return made


def _toon():
    """The cel skill's toon.py, or None when that skill is not installed. Loaded by its path under a name of its own: a project's own toon.py,
    on the path before it, is not taken for it."""
    name = '_kit_cel_toon'
    if name not in sys.modules:
        path = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'blender-cel-shading', 'scripts', 'toon.py'))
        if not os.path.isfile(path): return None
        spec = importlib.util.spec_from_file_location(name, path); module = importlib.util.module_from_spec(spec)
        sys.path.append(os.path.dirname(path)); spec.loader.exec_module(module); sys.modules[name] = module
    return sys.modules[name] if hasattr(sys.modules[name], 'round_normals') else None


# ------------------------------------------------------------------ body and clothes
class Body:
    pass


# The trunk, crotch to chin: (level, half its width, half its depth, how far its middle lies back), each a share of the height.
# The adult is laid out from the mean of 6,068 measured adults (ANSUR II), about a tenth slimmer; the chibi is a drawn convention.
_ADULT = [(0, .070, .050, .012), (.072, .090, .064, .002), (.176, .088, .060, -.010), (.331, .079, .060, -.018), (.46, .080, .058, -.017), (.667, .090, .066, -.019), (.796, .086, .056, -.007), (.90, .050, .038, -.001), (1, .034, .033, -.006)]
_CHIBI = [(0, .147, .132, .0077), (.10, .160, .148, .007), (.24, .144, .132, .004), (.38, .123, .118, .001), (.55, .141, .134, -.0013), (.72, .160, .144, -.0013), (.84, .157, .128, -.0005), (.93, .115, .100, .001), (1, .083, .080, .0025)]


_CROTCH = [(2.5, .30), (3, .33), (4, .375), (5, .43), (6, .468), (7, .482), (8, .482)]      # where body() puts the crotch, by head count

# The kit's own height at the crotch, as a share of the height, as measured on its meshes by head count (the note below, section 4).
_KIT_CROTCH = [(2.5, .250), (3, .290), (4.2, .367), (4.6, .396), (5.5, .448), (6.2, .470), (7, .480), (7.5, .479), (8, .480)]

# The bend (degrees, on the line of the bones) that makes the outline of the upper back on the mesh curve by `stoop` degrees: measured on
# the elder's body, which reads 35 at 35, 40 at 40 and 45 at 45 (the adult's reads about 3 more).
_STOOP = [(30, 0), (35, 22), (40, 30.5), (45, 43)]

# People by age: research_notes/People of every age/proportions_by_age.md, section 4 ("The preset table"). heads, crotch (the height
# of the crotch over the height) and grown (height against the same person grown) are its values; where it gives men and women, the
# mean, since this kit builds one body for both. stoop: as the argument of body(), in degrees of the outline; 30 is the back as the kit
# builds it. pelvis: the factor on the pelvis alone (hip joints, seat and the trunk below the waist) that brings the measured hips to
# the table's share of the height (older child .179, preteen .195, teenager .20). The table gives no
# hip breadth under eight years: the three young factors are drawn.
# The others are not in the table and were not measured for these presets: the note's sources do not settle a child's shoulders,
# waist, neck or limbs. They were chosen by looking at the ages side by side (seven_ages.py beside the note), so that a child does not
# read as a small adult. belly: depth added in front of the waist alone, over the height. chest: the depth of the chest, under 1 for a
# shallower one. arm: the length of the arm against the kit's own for that head count, set so that its share of the height never falls
# from 1 year to the adult, roughly as Edmond 2019 has it for upper arm and forearm from about 5 (the note, "Arms"). Measured series that
# could replace more of this, not yet worked in: Edmond 2019 (girths by year), Gerver 1988, Snyder 1977.
# neck of the young child: .85 is not needed for a sound bend now that bind_auto blends wider at the neck. On 5.3.1 and 5.0.1 the smallest
# face kept when the neck bends is .56 at .85, .43 at .80, .32 at .75 and .06 (a fold) at .70. The value stays: it is the reviewed look.
AGES = {'infant':      dict(years=1,  heads=4.65, crotch=.370,  grown=.44,  pelvis=.74, stoop=30, shoulders=.90, limbs=1.02, cap=.74, waist=1.18, neck=.60, belly=.012, chest=1.0, arm=1.0),
        'toddler':     dict(years=2,  heads=5.05, crotch=.420,  grown=.51,  pelvis=.76, stoop=30, shoulders=.90, limbs=1.0,  cap=.76, waist=1.18, neck=.70, belly=.010, chest=1.0, arm=1.02),
        'young child': dict(years=5,  heads=6.0,  crotch=.460,  grown=.64,  pelvis=.74, stoop=30, shoulders=.92, limbs=.97,  cap=.80, waist=1.14, neck=.85, belly=.004, chest=1.0, arm=1.078),
        'older child': dict(years=8,  heads=6.7,  crotch=.475,  grown=.755, pelvis=.72, stoop=30, shoulders=.94, limbs=.98,  cap=.84, waist=1.10, neck=.90, belly=0.0, chest=1.0, arm=1.066),
        'preteen':     dict(years=12, heads=7.45, crotch=.480,  grown=.895, pelvis=.82, stoop=30, shoulders=.94, limbs=.98,  cap=.90, waist=1.05, neck=.95, belly=0.0, chest=1.0, arm=1.028),
        'teenager':    dict(years=15, heads=7.85, crotch=.4775, grown=.96,  pelvis=.86, stoop=30, shoulders=.94, limbs=.97,  cap=.94, waist=1.0,  neck=1.0, belly=0.0, chest=.95, arm=1.007),
        'adult':       dict(years=25, heads=8.0,  crotch=.480,  grown=1.0,  pelvis=1.0, stoop=30, shoulders=1.0, limbs=1.0,  cap=1.0,  waist=1.0,  neck=1.0, belly=0.0, chest=1.0, arm=1.0),
        'middle age':  dict(years=50, heads=8.0,  crotch=.480,  grown=.99,  pelvis=1.0, stoop=30, shoulders=1.0, limbs=1.0,  cap=1.0,  waist=1.11, neck=1.0, belly=.002, chest=1.0, arm=1.0),
        'elder':       dict(years=75, heads=7.8,  crotch=.495,  grown=.97,  pelvis=1.0, stoop=35, shoulders=.96, limbs=.93,  cap=.88,  waist=1.11, neck=1.0, belly=.002, chest=1.0, arm=1.0)}


def age_of(age):
    """The preset for an age: one of the names in AGES ('child' is 'older child'), or a number of years. Returns a dictionary like a
    row of AGES. Between two rows every value is read off a straight line; from 18 to 40 it is the adult. Under 1 year is refused: the
    table has no newborn. Over 75 the elder's values are kept, and nothing past that age was measured."""
    if isinstance(age, str):
        key = age.lower(); key = 'older child' if key == 'child' else key
        if key not in AGES: raise ValueError(f'age={age!r} is not a preset. There are: {", ".join(AGES)}, child, or a number of years from 1 up')
        return dict(AGES[key])
    if not age >= 1: raise ValueError(f'age={age} is under 1 year: the table begins at the infant of 1 (a newborn has other proportions, which are not built here)')
    knots = [*(r for r in AGES.values() if r['years'] < 18), {**AGES['adult'], 'years': 18}, {**AGES['adult'], 'years': 40}, AGES['middle age'], AGES['elder']]
    for a, c in zip(knots, knots[1:]):
        if age <= c['years']: t = (age - a['years']) / (c['years'] - a['years']); return {k: a[k] + (c[k] - a[k]) * t for k in a}
    return {**AGES['elder'], 'years': age}


def body(height=None, heads=None, shoulders=None, hips=None, limbs=None, material=None, voxel=None, arms=38, name='body', age=None, stoop=None):
    """A neutral base figure without a head, in a relaxed A-pose, fused to one skin from soft volumes. heads: 7.5 real adult, 6 to 6.5 anime,
    4 to 5 young or stylised, 2.5 to 3 chibi; 8.5 is the top (above it the arms come out long for the body, and figure_check.anatomy says
    so). From six and a half heads up the joints, the lengths of the limbs and the girths are those of measured
    adults (shoulder joint at 0.80 of the height, hip joint 0.51, knee 0.285, ankle 0.04; upper arm 0.17, forearm 0.15, hand 0.11, foot
    0.15), and the body has what makes it read as one from every side: a rib cage and a pelvis with a waist between, a chest ahead of the
    hips and buttocks behind, shoulders hung outside the ribs, a calf behind the shin, a heel behind the ankle. Below six heads the same
    forms shorten and thicken toward the chibi (six heads is within a few hundredths of the adult). shoulders, hips and limbs widen or
    thicken it away from the measured build; figure_check.anatomy says by how much. Returns .mesh, .joints {name: point} and .bones
    ({name: (head, tail, parent)}, ready for motion.rig): root, hips (from between the hip joints), spine, chest, neck, head, and on each
    side a collarbone, upper arm, forearm, hand, thigh, shin, foot and toe. .head_at is where the chin goes: f.Head(at=b.head_at).

    age: 'infant', 'toddler', 'young child', 'child' (or 'older child'), 'preteen', 'teenager', 'adult', 'middle age', 'elder', or a
    number of years (see age_of). It sets the head count, how high the crotch sits, the height, the hips and the back from the table
    AGES. An argument given beside it wins: heads= for a stylised figure (with more heads than the age has, the legs stay the age's;
    with fewer they shorten as the kit's do toward a chibi), height= in metres, hips=. Without height= it is 1.6 m times the age's share of the grown height, so the ages stand
    in their true proportion; for a person who will be 1.75 m pass height=1.75 * f.age_of('child')['grown']. Without height, heads
    and age it is a body of 6 heads and 1.6 m. stoop: how far the upper back curves, in degrees, 30 (the default) to 45. At 30 the back is as
    the kit builds it (its outline turns about 20 to 22 degrees on the mesh); from 35 up, the outline of the elder's skin from waist to
    neck turns that many degrees (the adult's about 3 more). The elder has 35. Above 35 the light skin of retopo() cuts through the bend,
    and from 40 the chest folds on a rig. On a chibi the degrees do not hold (45 turns a 3-head back about 60)."""
    A = None if age is None else age_of(age); pelvis = cap = waist = neck = chest = long = 1.0; belly = 0.0
    if A:
        shoulders = A['shoulders'] if shoulders is None else shoulders; limbs = A['limbs'] if limbs is None else limbs
        cap, waist, neck, belly, chest, long = A['cap'], A['waist'], A['neck'], A['belly'], A['chest'], A['arm']
        heads = A['heads'] if heads is None else heads; height = 1.6 * A['grown'] if height is None else height
        pelvis = A['pelvis'] if hips is None else 1.0; stoop = A['stoop'] if stoop is None else stoop
    heads = 6.0 if heads is None else heads; height = 1.6 if height is None else height; hips = 1.0 if hips is None else hips
    shoulders = 1.0 if shoulders is None else shoulders; limbs = 1.0 if limbs is None else limbs
    stoop = 30 if stoop is None else stoop
    if not 30 <= stoop <= 45: raise ValueError(f'body: stoop={stoop} is the curve of the upper back in degrees: 30 (the back as built) to 45. Further, the skin creases at the neck')
    if height <= 0 or heads <= 0: raise ValueError(f'body: height={height} and heads={heads} must both be over 0')
    if heads > 8.5: print(f'body: heads={heads:g} is over the 8.5 this body is laid out for: the arms and shoulders come out long and high for it, and figure_check.anatomy says by how much')
    H = height; hd = H / heads; b = Body(); J = {}; balls = []
    W = _curve([(2.5, 0), (4, .65), (6, 1), (8, 1)])(heads)                # 0 a chibi, 1 an adult: how far the drawn convention has given way to the measured body
    mix = lambda chibi, adult: chibi + (adult - chibi) * W
    V = lambda x, y, z: Vector((x * H, y * H, z * H)); R = lambda chibi, adult: mix(chibi, adult) * limbs * H
    top = 1 - .98 / heads                                                  # the chin: everything below is the body
    crotch = _curve(_CROTCH)(heads); usual = crotch       # where the kit puts it for this head count: the arms are sized by it
    if A: crotch = _curve(_CROTCH)(min(heads, A['heads'])) + A['crotch'] - _curve(_KIT_CROTCH)(A['heads'])      # a smaller head than the age's leaves its legs; a larger one draws them toward the chibi's
    leg = (crotch - .30) / .182; span = top - crotch
    J['neck'] = V(0, mix(.0035, .000), top - mix(.008, .036)); J['hips'] = V(0, mix(.0045, .005), .317 + .198 * leg)            # the pelvis turns between the hip joints, not above them
    J['waist'] = V(0, mix(-.0015, .000), crotch + span * .33); J['chest'] = V(0, mix(-.002, .000), crotch + span * mix(.62, .563))
    shz = top - mix(.04, .069) * neck; shx = _curve([(2.5, .178), (4, .125), (6, .098), (7.5, .103), (8, .103)])(heads) * shoulders
    reach = mix(1.261, 1.346) * (top - mix(.04, .069) - usual) * H; upper, hand = mix(.42, .397), mix(.196, .252)         # fingertips at mid thigh when the arm hangs
    if A:                                                   # a smaller head than the age's leaves its arms, as it leaves its legs; toward the chibi the age's own length fades out
        ah = A['heads']; Wa = _curve([(2.5, 0), (4, .65), (6, 1), (8, 1)])(ah); of = lambda c, a: c + (a - c) * Wa
        if heads > ah: reach = of(1.261, 1.346) * (1 - .98 / ah - of(.04, .069) - _curve(_CROTCH)(ah)) * H
        else: long = 1 + (long - 1) * min(1.0, W / Wa) if Wa else long
    old = A['grown'] if A and A['years'] > 40 else 1.0      # what old age takes off the height it takes off the trunk: the arms and feet keep their grown length
    reach *= long / old
    aa = math.radians(arms); d = Vector((math.cos(aa), 0, -math.sin(aa))); hx = mix(.088, .050) * hips * pelvis
    for s, n in ((1, 'L'), (-1, 'R')):
        D = Vector((d.x * s, 0, d.z)); S = V(s * shx, mix(.002, -.003), shz); J['shoulder.' + n] = S; J['clavicle.' + n] = V(s * mix(.020, .012), -mix(.026, .045), shz + mix(.005, .015))
        J['elbow.' + n] = S + D * reach * upper + V(0, mix(.005, .008), 0); J['wrist.' + n] = J['elbow.' + n] + D * reach * (1 - upper - hand) - V(0, mix(.003, .012), 0)
        J['hand.' + n] = J['wrist.' + n] + D * reach * hand
        J['hip.' + n] = V(s * hx, mix(.0045, .005), .312 + .198 * leg); J['knee.' + n] = V(s * hx * mix(1.02, .92), mix(-.0035, .007), .185 + .100 * leg)      # the knee in the middle of the leg on every build
        J['ankle.' + n] = V(s * hx * mix(1.04, .86), mix(.0125, .027), mix(.022 + .0493 * limbs, .020 + .022 * limbs))
        J['toe.' + n] = V(s * hx * mix(1.16, 1.0), mix(.0045, .015) - mix(.0952, .082) / old, mix(-.0036 + .040 * limbs, .0004 + .0096 * limbs))
        J['ball.' + n] = J['ankle.' + n].lerp(J['toe.' + n], mix(.62, .80)); J['ball.' + n].z = J['toe.' + n].z + mix(.004, .002) * H         # where the toes bend: three quarters of the way from heel to tip
    thigh0, shin0 = R(.1366, .054), R(.1007, .029)          # how thick the leg starts at the hip and at the knee: used for the flesh and for placing the joints in it
    gap = hd * .055                                         # each leg stays this far from the middle, so the two never melt into one skin

    def part(x, r):
        """Where a leg's ball goes and how wide it is: its outer side stays where the build puts it, its inner side keeps the gap. On short,
        thick builds the legs would otherwise overlap, fuse from hip to ankle, and could never move apart."""
        if abs(x) - r >= gap: return x, r
        out = abs(x) + r; return math.copysign((out + gap) / 2, x), (out - gap) / 2

    def limb(a, c, r0, r1, bulge=0, k=12, flat=(1, 1, 1), at=.33, shift=None, leg=False):
        """Balls from a to c, r0 to r1 wide, swelling by `bulge` round `at` (a muscle) and leaning by `shift` there."""
        for i in range(k + 1):
            t = i / k; swell = math.exp(-((t - at) / .22) ** 2); r = (r0 + (r1 - r0) * t) * (1 + bulge * swell); p = a.lerp(c, t); rx = r * flat[0]
            if shift: p = p + shift * swell
            if leg: p.x, rx = part(p.x, rx)
            balls.append((p, (rx, r * flat[1], r * flat[2])))
    limb(V(0, J['neck'].y / H - mix(0, .002), top) + Vector((0, 0, mix(.16 * hd, .020 * H))), V(0, J['neck'].y / H + mix(0, .002), top) - Vector((0, 0, mix(.12 * hd, .039 * H))), R(.0776, .031), R(.0784, .034), k=6)
    cw, cd, cb = (_curve([(k[0], k[i]) for k in _CHIBI]) for i in (1, 2, 3)); aw, ad, ab = (_curve([(k[0], k[i]) for k in _ADULT]) for i in (1, 2, 3))
    z0, rz = crotch + mix(.016, .020), mix(.064, .022)
    for i in range(31):                                     # layers close enough together to melt into one form
        t = i / 30; z = z0 + (top - z0) * t; g = (hips + (shoulders - hips) * min(1, max(0, t * 1.6 - .3))) * (pelvis + (1 - pelvis) * min(1, max(0, (t - .06) / .22))); X, Y, back = mix(cw(t), aw(t)) * g, mix(cd(t), ad(t)), mix(cb(t), ab(t))
        mid = math.exp(-((t - .33) / .22) ** 2); full = 1 + (waist - 1) * mid; X, Y = X * full, Y * full
        out = belly * mid; Y, back = Y + out, back - out        # a belly, of a baby or of later life: the front alone, the back stays
        Y *= 1 + (chest - 1) * math.exp(-((t - .72) / .2) ** 2)                     # under 1: a shallower chest
        for u, deep in ((-1, .736), (-.75, .83), (-.5, .92), (-.25, .96), (0, 1), (.25, .96), (.5, .92), (.75, .83), (1, .736)):      # close enough across that no upright bands show
            new = abs(u) not in (0, .5, 1); d = .005 if new else 0.0                  # the ones between fill the front alone: the outline of the back is measured on the five
            if not new or t > .08: balls.append((V(u * X * .48, back - d, z), (X * .52 * H, (Y * deep - d) * H, rz * H)))      # not on the lowest rows: they would fill the crotch
    arm = []                                                # which balls are an arm's: a stoop carries those along without turning them
    for s, n in ((1, 'L'), (-1, 'R')):
        S, E, Wr, Hn = (J[k + '.' + n] for k in ('shoulder', 'elbow', 'wrist', 'hand'))
        limb(S + V(-s * mix(.064, .030), 0, mix(.008, .012)), S + V(s * mix(0, .004), 0, 0), R(.0717, .028) * cap, R(.089, .033) * cap, k=4)                  # the cap of the shoulder, outside the ribs
        if W > .3:
            limb(V(s * .035, mix(.016, .012), top - .031), S + V(-s * .022, .012, .022), .026 * W * H, .028 * W * H, k=5, flat=(1, 1, .8))                 # the slope from neck to shoulder
            limb(V(s * .020, mix(-.030, -.037), shz + .015), S + V(s * .012, -.006, .012), .014 * W * H, .016 * W * H, k=6)                                   # the collar bone
        first = len(balls)
        limb(S, E, R(.0974, .029) * (1 + cap) / 2, R(.0728, .022), mix(.05, .10), at=.45, flat=(mix(1, .92), mix(1, 1.08), 1))                                    # deeper than wide
        limb(E, Wr, R(.0767, .024), R(.0507, .0135), mix(.08, .14), at=.22, flat=(mix(1, 1.1), mix(1, .88), 1))                                   # widest just below the elbow, flat at the wrist
        limb(Wr, Wr.lerp(Hn, .55), R(.0552, .017), R(.0747, .024), k=5, flat=(1, mix(.62, .50), 1)); limb(Wr.lerp(Hn, .5), Hn, R(.0702, .023), R(.0455, .014), k=6, flat=(1, mix(.58, .45), 1))
        limb(Wr.lerp(Hn, .12) - V(0, mix(0, .010), 0), Wr.lerp(Hn, .55) - V(0, mix(.0672, .022), mix(0, .004)), R(.0312, .011), R(.026, .008), k=5)
        arm.append((range(first, len(balls)), n))
        Hp, K, An, Bl, T = (J[k + '.' + n] for k in ('hip', 'knee', 'ankle', 'ball', 'toe'))
        if W > .3:                                           # the buttock, behind the hip joint, and the slope from it up to the small of the back
            balls.append((V(s * hx * 1.04, .030 * W, Hp.z / H + .018), (.050 * W * hips * pelvis * H, .043 * W * H, .054 * W * H)))
            balls.append((V(s * hx * .82, .020 * W, Hp.z / H + .060), (.048 * W * hips * pelvis * H, .038 * W * H, .050 * W * H)))
            balls.append((V(s * hx * .60, .008 * W, Hp.z / H + .098), (.044 * W * hips * pelvis * H, .036 * W * H, .046 * W * H)))
        if W > .3: balls.append((V(s * .060 * hips * pelvis, .008 * W, Hp.z / H + .022), (.040 * W * hips * pelvis * H, .040 * W * H, .056 * W * H)))      # the flank: waist to thigh in one curve
        limb(Hp + V(s * mix(0, .003), 0, -mix(0, .020)), K, thigh0, R(.0974, .031), mix(.04, .06), 16, at=.30, shift=V(0, -mix(0, .006), 0), leg=True)
        limb(K, An, shin0, R(.0617, .0205), mix(.16, .30), 16, flat=(1, mix(1, 1.05), 1), at=.26, shift=V(0, mix(0, .012), 0), leg=True)   # the calf swells behind the shin
        if W > .3: balls.append((K + V(0, -.012 * W, .004), (.024 * W * limbs * H, .020 * W * limbs * H, .028 * W * limbs * H)))                # the knee cap
        limb(An + V(0, mix(.028, .016), -mix(.020, .022)), An + V(0, -mix(0, .006), -mix(.020, .012)), R(.0682, .019), R(.0682, .020), k=4, flat=(1, 1, mix(.72, .9)), leg=True)       # the heel lies behind the ankle
        limb(An + V(0, -mix(0, .006), -mix(.020, .010)), Bl + V(0, 0, mix(0, .006)), R(.0682, .020), R(.060, .013), k=7, flat=(1, 1, mix(.72, 1)), leg=True)                        # the instep slopes from the shin to the toes
        limb(An + V(0, -.010 * W, -mix(.020, .018)), T - V(0, .004 * W, 0), R(.0682, .022), R(.0552, .016), k=9, flat=(mix(1, 1.1), 1, mix(.72, .60)), leg=True)                       # the sole, widest at the ball
        for joint, r in (('hip', thigh0), ('knee', shin0), ('ankle', R(.0682, .021)), ('ball', R(.060, .018)), ('toe', R(.0552, .016))):                   # the bones run through the middle of the leg as built
            J[f'{joint}.{n}'].x = part(J[f'{joint}.{n}'].x, r)[0]
    pivot = V(0, 0, top + mix(.040, .031))                  # the head turns on the top of the neck, behind the jaw
    chin, neck_top, crown = V(0, 0, top), top * H, Vector((0, 0, H))
    if stoop > 30:                                          # a rounded upper back: everything over the waist leans forward, more the higher it is
        bend = _bent(J['chest'], J['neck'].z, math.radians(_curve(_STOOP)(stoop)))      # over the upper back, chest to the base of the neck
        moved = {n: bend(J['shoulder.' + n]) - J['shoulder.' + n] for n in 'LR'}; rigid = {i: n for r, n in arm for i in r}
        balls = [((p + moved[rigid[i]] if i in rigid else bend(p)), r) for i, (p, r) in enumerate(balls)]
        for k in list(J):
            if k.split('.')[0] in ('elbow', 'wrist', 'hand'): J[k] = J[k] + moved[k[-1]]
            elif J[k].z > J['waist'].z: J[k] = bend(J[k])           # bend() leaves what is under its start alone
        crown, pivot, chin = crown - pivot + bend(pivot), bend(pivot), bend(chin)     # the head stays upright
        neck_top = chin.z; lost = H - crown.z               # the height the stoop took: a measure against the standing person adds it back
    b.mesh = build.blob(name, balls, voxel or hd * .035, 14, material); b.joints, b.head_size, b.neck_top = J, hd, neck_top
    for even in (24, 0, 0):                        # evening out the crotch pulls the line in: two more passes put it back and close the notch at the hip
        _one_line(b.mesh, J, H, min(1.0, max(0.0, (W - .3) / .35)), None if belly > .008 else .037, even)      # a baby's belly is meant
    b.mesh['kit figure'] = 'body'
    if stoop > 30: b.stooped = lost
    if A: b.age = A['years']                                  # figure_check.anatomy compares a child with the preset of its age
    b.head_at = chin
    B = {'root': (Vector((0, 0, 0)), Vector((0, .2 * hd, 0)), None), 'hips': (J['hips'], J['waist'], 'root'), 'spine': (J['waist'], J['chest'], 'hips'), 'chest': (J['chest'], J['neck'], 'spine'), 'neck': (J['neck'], pivot, 'chest'), 'head': (pivot, crown, 'neck')}
    for n in 'LR':
        for bone, a, c, p in (('clavicle', 'clavicle', 'shoulder', 'chest'), ('upper arm', 'shoulder', 'elbow', 'clavicle.' + n), ('forearm', 'elbow', 'wrist', 'upper arm.' + n), ('hand', 'wrist', 'hand', 'forearm.' + n), ('thigh', 'hip', 'knee', 'hips'), ('shin', 'knee', 'ankle', 'thigh.' + n), ('foot', 'ankle', 'ball', 'shin.' + n), ('toe', 'ball', 'toe', 'foot.' + n)): B[f'{bone}.{n}'] = (J[f'{a}.{n}'], J[f'{c}.{n}'], p)
    b.bones = B
    b.placed = (b.mesh.matrix_world.copy(), Vector(J['hips']))      # where it was built: figure_check.anatomy finds a skin moved since without its joints
    return b


def _one_line(mesh, J, H, amount, most=.037, even=24):
    """Seen from the side, the front comes forward steadily from mid thigh to the navel. The trunk's balls and the thigh's end at the groin
    and would leave a shelf there: the front of the skin in that stretch is moved onto a gentle curve between its two ends, half a straight
    line and half its own outline smoothed over a wide reach, so that thigh and belly keep their swell. Only y, only the front."""
    if not amount: return
    me = mesh.data; V = [v.co for v in me.vertices]; E = [(V[a], V[c]) for a, c in (e.vertices for e in me.edges)]
    low, high, n = J['hip.L'].z - .14 * H, J['hip.L'].z + .10 * H, 48
    front, back = [], []
    for i in range(n + 1):
        z = low + (high - low) * i / n; ys = [a.y + (c.y - a.y) * ((z - a.z) / (c.z - a.z) if c.z != a.z else 0) for a, c in E if (a.z - z) * (c.z - z) <= 0]
        xs = [a.x + (c.x - a.x) * ((z - a.z) / (c.z - a.z) if c.z != a.z else 0) for a, c in E if (a.z - z) * (c.z - z) <= 0]
        ys = [y for x, y in zip(xs, ys) if abs(x) < .075 * H]; front.append(min(ys)); back.append(max(ys))
    wide = [sum(front[min(n, max(0, i + j))] * math.exp(-(j / 4.5) ** 2) for j in range(-9, 10)) / sum(math.exp(-(j / 4.5) ** 2) for j in range(-9, 10)) for i in range(n + 1)]
    over = max(0.0, front[0] - front[-1] - most * H) if most else 0.0      # a belly further ahead of the thigh than this is drawn back
    move = []
    for i, y in enumerate(front):
        ease = min(1.0, i / 5); ease = ease * ease * (3 - 2 * ease)      # no crease on the thigh where the stretch begins
        line = front[0] + (front[-1] + over - front[0]) * i / n
        move.append(line + .6 * (wide[i] + over * i / n - line) * math.sin(math.pi * i / n) - y)
        move[-1] *= ease
    for _ in range(3): move = [move[0]] + [(move[i - 1] + 2 * move[i] + move[i + 1]) / 4 for i in range(1, n)] + [move[-1]]
    soft = {}                                               # how much of its front each point shows: 0 a side or the back, 1 the front
    for v in me.vertices:
        if not (low < v.co.z < high + (.09 * H if over else 0) and abs(v.co.x) < .12 * H): continue
        k = min(n, (v.co.z - low) / (high - low) * n); i = min(int(k), n - 1); t = k - i; at = lambda c: c[i] + (c[i + 1] - c[i]) * t
        fade = min(1.0, max(0.0, (high + .09 * H - v.co.z) / (.09 * H))); fade = fade * fade * (3 - 2 * fade)      # above the navel the drawing back runs out under the chest
        mid, f = (at(front) + at(back)) / 2, at(front)
        deep = min(1.0, max(0.0, (mid - v.co.y) / max(mid - f, 1e-9) * 1.25)); side = min(1.0, max(0.0, (.12 * H - abs(v.co.x)) / (.05 * H)))
        w = deep * deep * (3 - 2 * deep) * side * side * (3 - 2 * side); v.co.y += amount * at(move) * fade * w
        under = min(1.0, (J['hip.L'].z + .05 * H - v.co.z) / (.05 * H), (v.co.z - J['hip.L'].z + .075 * H) / (.035 * H))
        if under > 0 and w > 0: soft[v.index] = w * under
    near = {i: [] for i in soft}
    for a, c in (e.vertices for e in me.edges):
        if a in near: near[a].append(c)
        if c in near: near[c].append(a)
    for _ in range(even):                                   # midline and thighs were moved alike from unlike depths: even out the ledge at the crotch, in depth alone
        new = {i: sum(me.vertices[j].co.y for j in near[i]) / len(near[i]) for i in soft if near[i]}
        for i, y in new.items(): me.vertices[i].co.y += .6 * soft[i] * (y - me.vertices[i].co.y)
    me.update()


def _bent(waist, upto, angle):
    """A forward bend of the upper body: a function that moves a point. Below the waist nothing moves; from there to `upto` the line of
    the back turns forward (toward -Y) by `angle` radians in all, evenly eased, and stays turned above."""
    z0, y0 = waist.z, waist.y; n = 400; step = (upto - z0) / n; S, C = [0.0], [0.0]
    turn = lambda s: angle * (lambda t: t * t * (3 - 2 * t))(min(1.0, max(0.0, s / (upto - z0))))
    for i in range(n): a = turn((i + .5) * step); S.append(S[-1] + math.sin(a) * step); C.append(C[-1] + math.cos(a) * step)

    def move(p):
        s = p.z - z0
        if s <= 0: return p.copy()
        i = min(int(s / step), n - 1); t = s / step - i; a = turn(s)
        along, over = S[i] + (S[i + 1] - S[i]) * t, C[i] + (C[i + 1] - C[i]) * t      # past the top the line runs on straight, t over 1
        off = p.y - y0
        return Vector((p.x, y0 - along + off * math.cos(a), z0 + over + off * math.sin(a)))
    return move


def _crossings(tree, p, d):
    """How many surfaces a ray from p crosses: odd means p is inside a closed skin."""
    n = 0; o = Vector(p)
    while n < 64:
        hit = tree.ray_cast(o, d)[0]
        if hit is None: break
        n += 1; o = hit + d * 1e-5
    return n


def retopo(body, subdivide=1, name=None, material=None, fingers=False):
    """A light skin of quads laid over a body from body(), built the way a rigger wants it: rings of edges round every limb, three at each
    elbow, knee, wrist and ankle and three round each shoulder and hip, twelve sides to the trunk and eight to a limb, no point with more
    than five edges. About 650 faces at six heads, or 2,600 with subdivide=1 (each level quarters the faces and is pressed back onto the
    body). Returns a body like the one it was given (.mesh, .joints, .bones, and .source: the skin it was laid over), so it binds, dresses
    and checks the same way. The fused skin stays for stills; this one is for a rig seen close, and for games.
    Always run figure_check.check(light) on the result: it says where the light skin strays from the body or folds into it. It is sound on
    every default build from chibi to adult; thin limbs (limbs=.75), arms held close to the body (arms=60 and more) and a coarse source
    (voxel twice the default) make rings cross. The thumb nub is not followed.
    fingers=True: a hand with a thumb and four fingers instead of the mitten, three bones to each ('index 1.L' ...) and rings at every knuckle. It brings its own weights
    ('own weights' on the mesh), which motion.bind_auto keeps: distance cannot tell one finger from the next. About 340 faces more, or 1,400 at subdivide=1."""
    import bmesh
    from mathutils.bvhtree import BVHTree
    src = body.mesh; J = body.joints; bpy.context.view_layer.update(); M = src.matrix_world; me = src.data
    tree = BVHTree.FromPolygons([M @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    near = lambda p: tree.find_nearest(p)[0]; rad = lambda p: tree.find_nearest(p)[3]
    if any(len([1 for d in (Vector((.577, .577, .577)), Vector((-.301, .904, .301)), Vector((.123, -.492, .862))) if _crossings(tree, J[k], d) % 2]) < 2 for k in ('hips', 'chest', 'elbow.L', 'elbow.R', 'knee.L', 'knee.R')):
        raise ValueError(f'retopo: the joints of this body do not lie inside {src.name}. It was moved, turned or scaled after it was built: apply the transform and move the joints with it, or build the body again')
    V, F = [], []

    def add(p): V.append(Vector(p)); return len(V) - 1

    def cast(p, d, far):
        hit = tree.ray_cast(p, d, far)[0]
        return hit if hit is not None else near(p + d * far * .45)

    def bridge(A, B):
        n = len(A); best = None
        for flip in (1, -1):
            for s in range(n):
                C = [B[(flip * i + s) % n] for i in range(n)]; cost = sum((V[a] - V[c]).length_squared for a, c in zip(A, C))
                if best is None or cost < best[0]: best = (cost, C)
        C = best[1]; F.extend((A[i], A[(i + 1) % n], C[(i + 1) % n], C[i]) for i in range(n)); return C

    def cap(R, tip):
        """Close a ring on one point at the tip, with quads."""
        t = add(tip); F.extend((R[i - 1], R[i], R[(i + 1) % len(R)], t) for i in range(1, len(R), 2))

    def ring(c, nrm, u, n=8):
        u = (u - nrm * u.dot(nrm)).normalized(); w = nrm.cross(u); r = rad(c)
        return [add(cast(c, u * math.cos(2 * math.pi * k / n) + w * math.sin(2 * math.pi * k / n), 2.6 * r)) for k in range(n)], u

    hands, more, ends = {}, {}, {}                                    # {point: {bone: weight}} of every point of a hand, and the bones of its fingers

    def hand(prev, n):
        """A palm of quads from the last ring of the wrist, and five fingers with rings at every joint."""
        Wr, Hn = J['wrist.' + n], J['hand.' + n]; L = (Hn - Wr).length; D = (Hn - Wr) / L; m = 1 if n == 'L' else -1
        f = Vector((0, -1, 0)); f = (f - D * f.dot(D)).normalized(); up = D.cross(f) * -m      # f: toward the thumb, up: the back of the hand
        wide = lambda x, d: (cast(Wr + D * x * L, d, L) - (Wr + D * x * L)).length / L
        hw = min(.34, max(.17, .95 * (wide(.42, up) + wide(.42, -up)) / 2)); ht = .40 * hw; ww = min(hw, 1.02 * (wide(.06, f) + wide(.06, -f)) / 2); wt = max(ht, .95 * (wide(.06, up) + wide(.06, -up)) / 2)
        me_ = 'hand.' + n; root = {me_: .65, 'thumb 1.' + n: .35}; at = lambda x, y, z: Wr + (D * x + f * y + up * z) * L
        def put(x, y, z, w): i = add(at(x, y, z)); hands[i] = w; return i
        def quad(*q): F.append(q)
        free = {}                                           # the first ring is the forearm's as much as the hand's: distance settles it
        w0 = [add(at(.07, y * ww, wt)) for y in (.8, .3, -.3, -.8)] + [add(at(.07, y * ww, -wt)) for y in (-.8, -.3, .3, .8)]; bridge(prev, w0); T0, B0 = w0[:4], w0[:3:-1]
        T1 = [put(.27, y * hw, ht, {me_: 1}) for y in (1, .32, -.32, -.96)]; B1 = [put(.27, y * hw, -ht * 1.15, {me_: 1}) for y in (1, .32, -.32, -.96)]; hands[T1[0]] = hands[B1[0]] = root
        digits = (('index', .46, .94, .05), ('middle', .50, 1.02, .01), ('ring', .47, .96, -.03), ('little', .40, .80, -.09)); K = [(.44, 1), (.52, .5), (.53, 0), (.505, -.5), (.43, -1)]; first = [f'{d[0]} 1.{n}' for d in digits]
        def split(i): beside = [first[j] for j in (i - 1, i) if 0 <= j < 4]; return {me_: .7, **{b: .3 / len(beside) for b in beside}}
        T2 = [put(x, y * hw, ht * .92, split(i)) for i, (x, y) in enumerate(K)]; B2 = [put(x + .03, y * hw, -ht, split(i)) for i, (x, y) in enumerate(K)]
        a2t, a2b = put(.40, hw * 1.12, ht * .75, root), put(.40, hw * 1.12, -ht, root)
        for A, C, E, a2 in ((T0, T1, T2, a2t), (B0, B1, B2, a2b)):                      # three columns become four at the row before the knuckles, with quads only
            for i in range(3): quad(A[i], A[i + 1], C[i + 1], C[i])
            quad(C[2], C[3], E[4], E[3]); quad(C[1], C[2], E[3], E[2]); quad(C[0], C[1], E[2], E[1]); quad(C[0], E[1], E[0], a2)
        quad(a2t, T2[0], B2[0], a2b); quad(T0[3], B0[3], B1[3], T1[3]); quad(T1[3], B1[3], B2[4], T2[4])
        def finger(name, ring, signs, base, d, u, r, long, bones, parent, open_, root=None):
            """Rings of four along a finger from the quad `ring`; bones: where each begins, as shares of the visible length. open_: sides of the
            first ring left for the caller to close. root: the way the skin faces where a finger leaves it aslant (the thumb): its first rings lie flat
            on that skin and turn into the finger, or their inner edge would cut into the palm. Returns that ring."""
            v = d.cross(u); v = v if v.dot(up) > 0 else -v; names = [f'{name} {k}.{n}' for k in (1, 2, 3)]; last = ring; web = None; j1, j2 = bones[1], bones[2]
            def share(t):
                if t < j1 - .15: s = min(1, .55 + (t - .10) * 2.4); return {parent: 1 - s, names[0]: s} if s < 1 else {names[0]: 1}
                for j, a, b in ((j1, 0, 1), (j2, 1, 2)):
                    s = max(0, min(1, (t - j) / .22 + .5))
                    if s < 1 or j == j2: return {names[a]: 1 - s, names[b]: s} if 0 < s < 1 else {names[b if s else a]: 1}
            for t in sorted({.10, j1 - .11, j1} | ({(j1 - .01) / 2} if j1 > .4 else set()) | {j1 + .10, j2 - .09, j2, j2 + .08, .95, 1.0}):
                k = {.95: .82, 1.0: .45}.get(t, 1.06 if t in (j1, j2) else 1 - .10 * t); c = base + d * t * long * L; along, over = u, v
                if root:
                    turn = min(1, (t - .10) / j1); way = root.lerp(d, turn).normalized(); along = (D - way * D.dot(way)).normalized(); over = way.cross(along); over = over if over.dot(v) > 0 else -over
                now = [add(c + (along * a * r[0] + over * b * r[1]) * k * L) for a, b in signs]; w = share(t)
                for i in now: hands[i] = w
                for i in range(4):
                    if web or i not in open_: quad(last[i], last[(i + 1) % 4], now[(i + 1) % 4], now[i])
                last = now; web = web or now
            quad(*last); ends[name] = base + d * .93 * long * L; tip = base + d * long * L; P = [base + d * b * long * L for b in bones] + [tip]
            for k, b in enumerate(names): more[b] = (P[k], P[k + 1], names[k - 1] if k else parent)
            return web
        fr = hw / 4 * .90; first_ = []
        for i, (name, x, end, fan) in enumerate(digits):
            base = (V[T2[i]] + V[T2[i + 1]] + V[B2[i]] + V[B2[i + 1]]) / 4; d = (D + f * fan).normalized(); u = (f - d * f.dot(d)).normalized()
            first_.append(finger(name, [T2[i], T2[i + 1], B2[i + 1], B2[i]], ((1, 1), (-1, 1), (-1, -1), (1, -1)), base, d, u, (fr, min(fr * 1.05, ht)), end - x, (-.18, .48, .76), me_, [k for k in (1, 3) if (i, k) not in ((3, 1), (0, 3))]))
        for i in (1, 2, 3): a, b = first_[i - 1], first_[i]; quad(T2[i], a[1], b[3], b[0]); quad(a[1], a[2], B2[i], b[3])      # the web between two fingers, laid so that no point gets a sixth edge
        ends['hand.' + n] = ends['middle']; base = (V[T1[0]] + V[a2t] + V[a2b] + V[B1[0]]) / 4; d = (D * .72 + f * .62 - up * .30).normalized(); u = (D - d * D.dot(d)).normalized()
        a = finger('thumb', [T1[0], a2t, a2b, B1[0]], ((-1, 1), (1, 1), (1, -1), (-1, -1)), base, d, u, (fr * 1.12, min(fr * 1.12, ht)), .40, (-.35, .36, .68), me_, [3], root=f); quad(T0[0], T1[0], a[0], a[3]); quad(T0[0], a[3], B1[0], B0[0])

    def limb(first, P, start, side=None):
        """Rings along the joints P, from `start` beyond the first: three at each joint between, closer ones where the limb is long. side: 'L' or 'R' ends it in a hand with fingers."""
        prev, u = first, Vector((0, -1, 0)); S = []
        for i in range(len(P) - 1):
            a, c = P[i], P[i + 1]; d = (c - a).normalized(); L = (c - a).length; r = rad(a.lerp(c, .5)); o = min(.8 * r, .3 * L); last = i == len(P) - 2; fan = None
            if not last:
                d2 = (P[i + 2] - c).normalized()
                if d.angle(d2) > math.radians(50) and (P[i + 2] - c).length > 3.5 * rad(c):          # a sharp turn into a long part (ankle to foot): rings fan out from the crease, so the outside of the
                    inward = (d2 - d).normalized(); q = cast(c, inward, 3 * rad(c)) + inward * .5 * rad(c)      # turn (the heel) gets rings of its own
                    fan = (q, (q - c).length, 1.15 * (q - c).length * math.sin(d.angle(d2) / 2))
            T = [start, start + .75 * r, start + 1.5 * r] if i == 0 else [o]
            T += [L * .7, L] if last else [L - max(min(.8 * r, .3 * L), fan[2] if fan else 0)]
            T = sorted(t for t in T if (start if i == 0 else o) <= t <= L) or [min(max(start if i == 0 else o, 0), L)]
            out = [T[0]]
            for t in T[1:]:
                gap = t - out[-1]; k = int(gap / (3.2 * r))
                out += [out[-1] + gap * (j + 1) / (k + 1) for j in range(k)] + [t]
            S += [(a + d * t, d, t == out[-1] and last, False) for t in out]
            if fan:
                q, rho = fan[:2]; axis = d.cross(d2)
                for k in (1 / 3, 2 / 3):
                    nk = d.lerp(d2, k).normalized(); w = nk.cross(axis).normalized(); S.append((q + (w if w.dot(c - q) > 0 else -w) * rho, nk, True, True))
            elif not last: S.append((c, (d + d2).normalized(), True, False))
        kept = []
        for c, nrm, must, fanned in S:                      # rings closer than the limb is thick would cut through each other: the joint's own ring stays
            clear = lambda k: min((c - k[0]).dot(k[1]), (c - k[0]).dot(nrm)) > rad(c) * (.25 + 1.1 * math.sqrt(max(0, 1 - k[1].dot(nrm) ** 2)))
            while kept and not clear(kept[-1]) and must and not kept[-1][2]: kept.pop()
            if fanned or not kept or clear(kept[-1]): kept.append((c, nrm, must))
        if side: kept = [k for k in kept if (k[0] - P[-2]).dot((P[-1] - P[-2]).normalized()) < 1e-6]      # up to the ring of the wrist itself
        for c, nrm, must in kept:
            R, u = ring(c, nrm, u); prev = bridge(prev, R)
        if side: return hand(prev, side)
        cap(prev, cast(kept[-1][0], kept[-1][1], 10))

    hip, sh, xs = J['hip.L'].z, J['shoulder.L'].z, abs(J['shoulder.L'].x); D = (J['elbow.L'] - J['shoulder.L']).normalized()
    ra = rad(J['shoulder.L'].lerp(J['elbow.L'], .3)); mid = sh - .3 * ra
    spine = [J['hips'], J['waist'], J['chest'], J['neck']]

    def centre(z):
        for a, c in zip(spine, spine[1:]):
            if z <= c.z: return Vector((0, a.y + (c.y - a.y) * min(1, max(0, (z - a.z) / (c.z - a.z))), z))
        return Vector((0, spine[-1].y, z))
    top = cast(centre(J['neck'].z), Vector((0, 0, 1)), 10).z
    hole = [max(mid - 1.4 * ra, hip + .2 * (sh - hip)), mid, min(mid + 1.15 * ra, top - .3 * (top - sh))]
    g = .09 * (sh - hip); w = .5 * g + .06 * (sh - hip); low = [hip]
    for z in ((hip + J['waist'].z - w) / 2, J['waist'].z - w, J['waist'].z, J['waist'].z + w, J['chest'].z - w, J['chest'].z, J['chest'].z + w):     # the first is the row over the buttocks
        if low[-1] + g <= z <= hole[0] - g: low.append(z)
    rn = rad(centre(J['neck'].z)); high = [z for z in (J['neck'].z, (J['neck'].z + top) / 2) if z >= hole[2] + .5 * g] + [top - .45 * rn]
    rows = low + hole + [z for i, z in enumerate(high) if i == 0 or z > high[i - 1] + .3 * g]
    G = []
    for z in rows:
        c = centre(z); R = []
        for k in range(12):
            a = 2 * math.pi * k / 12; d = Vector((1.4 * math.sin(a), -math.cos(a), 0)).normalized(); p = cast(c, d, 10)
            if hole[0] <= z <= hole[2] and abs(p.x) > xs: p = near(c + d * (xs / abs(d.x)))
            R.append(add(p))
        G.append(R)
    h0 = len(low); gone = {(h0, 2), (h0, 3), (h0 + 1, 2), (h0 + 1, 3), (h0, 8), (h0, 9), (h0 + 1, 8), (h0 + 1, 9)}
    for i in range(len(rows) - 1):
        F.extend((G[i][k], G[i][(k + 1) % 12], G[i + 1][(k + 1) % 12], G[i + 1][k]) for k in range(12) if (i, k) not in gone)
    t = G[-1]; m = [add(cast((V[t[a]] + V[t[c]]) / 2, Vector((0, 0, 1)), 10)) for a, c in ((1, 9), (2, 8), (3, 7))]     # the top of the neck: a grid, so no point has six edges
    F.extend([(t[0], t[1], m[0], t[11]), (t[11], m[0], t[9], t[10]), (t[1], t[2], m[1], m[0]), (m[0], m[1], t[8], t[9]), (t[2], t[3], m[2], m[1]), (m[1], m[2], t[7], t[8]), (t[3], t[4], t[5], m[2]), (m[2], t[5], t[6], t[7])])
    crotch = add(cast(centre(hip), Vector((0, 0, -1)), 10)); under = centre(hip).lerp(V[crotch], .5)       # three points under the trunk, front to back, shared by both legs
    front, back = add(cast(under, Vector((0, -1, 0)), 10)), add(cast(under, Vector((0, 1, 0)), 10)); F.extend([(G[0][11], G[0][0], G[0][1], front), (G[0][5], G[0][6], G[0][7], back)])
    for n, cols, s in (('L', (2, 3, 4), 1), ('R', (10, 9, 8), -1)):
        a, c, e = cols; b = G[h0:h0 + 3]
        limb([b[0][a], b[0][c], b[0][e], b[1][e], b[2][e], b[2][c], b[2][a], b[1][a]], [J[k + '.' + n] for k in ('shoulder', 'elbow', 'wrist', 'hand')], .95 * ra, n if fingers else None)
        half = [G[0][k] for k in (range(1, 6) if s > 0 else range(7, 12))] + ([back, crotch, front] if s > 0 else [front, crotch, back]); d = (J['knee.' + n] - J['hip.' + n]).normalized()
        foot = ('ankle', 'ball', 'toe') if 'ball.' + n in J and (J['toe.' + n] - J['ball.' + n]).length > 1.5 * rad(J['ball.' + n]) else ('ankle', 'toe')     # toes shorter than they are thick get no ring of their own
        limb(half, [J[k + '.' + n] for k in ('hip', 'knee') + foot], (hip - V[crotch].z) / abs(d.z) + .35 * rad(J['hip.' + n].lerp(J['knee.' + n], .4)))
    mesh = bpy.data.meshes.new(name or src.name + ' retopo'); mesh.from_pydata([tuple(p) for p in V], [], F)
    names = sorted({b for w in hands.values() for b in w}); bm = bmesh.new(); bm.from_mesh(mesh); W = bm.verts.layers.deform.new() if hands else None; bm.verts.ensure_lookup_table()
    for i, w in hands.items():
        for b, x in w.items(): bm.verts[i][W][names.index(b)] = x
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS'); whole = lambda v: W is not None and sum(v[W].values()) > .999
    for _ in range(subdivide):
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True); to = {}
        for v in bm.verts:                                  # a finger is rounded by the rule of a subdivision surface: the body it lies on has only a mitten there
            if W is not None and sum(v[W].values()) > .3: n = len(v.link_faces); to[v] = v.co + (sum((f.calc_center_median() for f in v.link_faces), Vector()) / n - v.co) * 4 / n
            else: to[v] = near(v.co)
        for v, p in to.items(): v.co = p
    ready = [whole(v) for v in bm.verts]; bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(mesh); bm.free()
    if len(mesh_check.crossing(mesh)) < .02 * len(mesh.polygons): mesh_check.untangle(mesh)      # a few faces in the tight folds; rings that cross all along an arm are for figure_check to tell
    if hands: mesh.attributes.new('own weights', 'BOOLEAN', 'POINT').data.foreach_set('value', ready)
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    o = bpy.data.objects.new(mesh.name, mesh); bpy.context.scene.collection.objects.link(o)
    for g in names: o.vertex_groups.new(name=g)
    if material or me.materials: mesh.materials.append(material or me.materials[0])
    o['kit figure'] = 'body'; b = Body(); b.mesh, b.joints, b.bones, b.head_size, b.neck_top, b.source = o, body.joints, body.bones, body.head_size, body.neck_top, src
    for k in ('head_at', 'age', 'stooped'):
        if hasattr(body, k): setattr(b, k, getattr(body, k))
    b.placed = (o.matrix_world.copy(), Vector(J['hips']))
    if more: b.joints = {**J, **{k: p for k, p in ends.items() if k in J}}; b.bones = {**{k: (h, h.lerp(t, .5), p) if k.startswith('hand.') else (h, t, p) for k, (h, t, p) in b.bones.items()}, **more}      # the hand's bone ends at the knuckles
    return b


def garment(source, where, gap, name='garment', thickness=None, flare=None, smooth=6, material=None):
    """Clothes grown from the body: copy the skin where where(point) is true, lift it by `gap`, even out the wrinkles of the body beneath, give
    it a thickness. No point ends under the skin, on a fine skin or a coarse one. flare(point) returns a new point, to widen a hem
    or a sleeve. Copy the skin weights with it, and it follows the rig."""
    M = source.matrix_world; me = source.data; keep = [p for p in me.polygons if all(where(M @ me.vertices[i].co) for i in p.vertices)]
    for _ in range(4):                                      # drop the teeth that a straight cut leaves along the edge
        cnt = {}
        for p in keep:
            for k in p.edge_keys: cnt[k] = cnt.get(k, 0) + 1
        keep = [p for p in keep if sum(cnt[k] == 1 for k in p.edge_keys) < 2]
    up = {}                                                 # and scraps of a hand or foot that happened to be in range

    def find(i):
        while up.setdefault(i, i) != i: up[i] = up[up[i]]; i = up[i]
        return i
    for p in keep:
        for i in p.vertices[1:]: up[find(i)] = find(p.vertices[0])
    size = {}
    for p in keep: k = find(p.vertices[0]); size[k] = size.get(k, 0) + 1
    if not size: raise ValueError(name + ': nothing of the body is inside that range')
    keep = [p for p in keep if size[find(p.vertices[0])] > .12 * max(size.values())]
    used = sorted({i for p in keep for i in p.vertices}); new = {i: k for k, i in enumerate(used)}
    P = [M @ (me.vertices[i].co + me.vertices[i].normal * gap) for i in used]; F = [tuple(new[i] for i in p.vertices) for p in keep]
    nb = [set() for _ in P]; ec = {}
    for f in F:
        for a, c in zip(f, f[1:] + f[:1]): nb[a].add(c); nb[c].add(a); ec[(min(a, c), max(a, c))] = ec.get((min(a, c), max(a, c)), 0) + 1
    rim = {}
    for (a, c), k in ec.items():
        if k == 1: rim.setdefault(a, []).append(c); rim.setdefault(c, []).append(a)
    for _ in range(smooth * 3):                             # the hem is smoothed along itself, or it would creep and fray
        P = [p if len(rim.get(i, (0, 0))) != 2 else (p + sum((P[j] for j in (rim[i] if i in rim else nb[i])), Vector()) / len(rim[i] if i in rim else nb[i])) / 2 for i, p in enumerate(P)]
    from mathutils.bvhtree import BVHTree                   # smoothing draws a coarse skin inward by more than the gap: lift back whatever sank
    skin = BVHTree.FromPolygons([M @ v.co for v in me.vertices], [tuple(q.vertices) for q in me.polygons]); R = M.to_3x3()

    def above(p):
        """How far p lies outside the skin: negative under it."""
        q, n, face, far = skin.find_nearest(p); return far if (p - q).dot(R @ me.polygons[face].normal) >= 0 else -far
    for _ in range(2):                                      # along the cloth's own normals, which are even after smoothing: along the skin's it folds in a crease
        N = [Vector() for _ in P]
        for f in F:
            n = (P[f[2]] - P[f[0]]).cross(P[f[-1]] - P[f[1]])
            for i in f: N[i] += n
        short = [max(0.0, gap - above(p)) for p in P]; short = [max(d, sum(short[j] for j in nb[i]) / max(len(nb[i]), 1)) for i, d in enumerate(short)]
        P = [p + N[i].normalized() * short[i] if short[i] else p for i, p in enumerate(P)]
    for k, i in enumerate(used):                            # a point that slid along a hem can still be under a coarse skin: it goes back to where it grew
        if above(P[k]) < .5 * gap: P[k] = M @ me.vertices[i].co + (R @ me.vertices[i].normal).normalized() * gap
    if flare: P = [Vector(flare(p)) for p in P]
    o = build.add(name, P, F, material=material); build.solidify(o, thickness or gap * .6, 1).modifiers['Solidify'].use_even_offset = False       # an even thickness shoots a point metres away where the cloth folds sharply (mesh_check names it)
    return o


def drape(cloth, bodies, hold=None, frames=40, loose=.12, stiff=.1, apart=.004):
    """Let a garment hang: a cloth simulation on the body, whose last moment becomes its shape. This is where real folds come from; a wrinkle painted on
    falls the same way on every body. Grow the garment first, a little wider than it should end (gap=.03). hold(point) is true for what
    is sewn or belted fast (default: its highest edge, a collar or a waistband). loose: how much more cloth there is than body, 0 to .2: more gives
    deeper folds. stiff: .05 silk, .1 cotton, 1 denim, 5 leather. apart: metres kept from the skin. The number and order of its points
    stay, so weights and UVs do too, and shape keys hang along. It takes about a second a frame for 10,000 points. Fold depth is a job for the detailed model: bake it down after (hero.build)."""
    sc = bpy.context.scene; bodies = [getattr(b, 'mesh', b) for b in (bodies if isinstance(bodies, (list, tuple)) else [bodies])]; me = cloth.data; M = cloth.matrix_world; bpy.context.view_layer.update()
    if not sc.use_gravity: raise ValueError('drape: gravity is switched off in this scene, so nothing would hang')
    ec = {}
    for p in me.polygons:
        for k in p.edge_keys: ec[k] = ec.get(k, 0) + 1
    rim = {}
    for (a, c), n in ec.items():
        if n == 1: rim.setdefault(a, []).append(c); rim.setdefault(c, []).append(a)
    if hold is None:
        loops, left = [], set(rim)
        while left:
            todo = [left.pop()]; one = set(todo)
            while todo:
                for j in rim[todo.pop()]:
                    if j in left: left.discard(j); one.add(j); todo.append(j)
            loops.append(one)
        if not loops: raise ValueError(f'drape: {cloth.name} has no open edge to hang from: pass hold=')
        fast = max(loops, key=lambda l: sum((M @ me.vertices[i].co).z for i in l) / len(l))
    else: fast = {v.index for v in me.vertices if hold(M @ v.co)}
    if not fast: raise ValueError(f'drape: hold() is true for no point of {cloth.name}: it would fall to the floor')
    size = max(cloth.dimensions); was = (sc.frame_current, sc.frame_start, sc.frame_end); quiet = [(m, m.show_viewport) for m in cloth.modifiers]; hit = []; kept = []
    if me.users - me.use_fake_user > 1: me = cloth.data = me.copy()         # another object wears the same mesh: it must not fall with this one
    pin = cloth.vertex_groups.new(name='held'); pin.add(list(fast), 1, 'REPLACE'); held, own = pin.name, None      # their names as Blender gave them: the garment may have a group 'held' of its own
    try:
        for m, _ in quiet: m.show_viewport = False
        bpy.context.view_layer.update(); before = [v.co.copy() for v in cloth.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices]      # with its shape keys as they stand
        for b in bodies:
            if not any(m.type == 'COLLISION' for m in b.modifiers): hit.append((b, b.modifiers.new('drape', 'COLLISION')))
            kept.append((b, b.collision.thickness_outer, b.collision.cloth_friction)); b.collision.thickness_outer = apart; b.collision.cloth_friction = 20
        own = cloth.modifiers.new('drape', 'CLOTH').name; cloth.modifiers.move(len(cloth.modifiers) - 1, 0); m = cloth.modifiers[own]; c = m.settings
        c.quality, c.mass, c.air_damping, c.vertex_group_mass = 6, .3, 2, pin.name; c.tension_stiffness = c.compression_stiffness = 15; c.shear_stiffness = 5; c.bending_stiffness = stiff; c.shrink_min = -loose
        m.collision_settings.use_collision = True; m.collision_settings.distance_min = apart; m.collision_settings.use_self_collision = False; m.point_cache.frame_start, m.point_cache.frame_end = 1, frames
        sc.frame_start, sc.frame_end = 1, frames
        for i in range(1, frames + 1): sc.frame_set(i)
        ev = cloth.evaluated_get(bpy.context.evaluated_depsgraph_get()); got = [v.co.copy() for v in ev.data.vertices]
    finally:
        if own: cloth.modifiers.remove(cloth.modifiers[own])
        for b, thick, grip in kept: b.collision.thickness_outer, b.collision.cloth_friction = thick, grip
        for b, m in hit: b.modifiers.remove(m)
        for m, v in quiet: m.show_viewport = v
        cloth.vertex_groups.remove(cloth.vertex_groups[held]); sc.frame_start, sc.frame_end = was[1:]; sc.frame_set(was[0])
    far = max((a - b).length for a, b in zip(before, got))
    if len(got) != len(before) or not far < .5 * size: raise RuntimeError(f'drape: {cloth.name} moved by {far:.2f} m, over half its size: it slid off or burst. Hold more of it, start it closer to the body, or give it less loose=')
    from mathutils.bvhtree import BVHTree                   # the solver lets a point sink a little under the skin where the cloth is pressed in from both sides
    for b in bodies:
        S = b.matrix_world; tree = BVHTree.FromPolygons([S @ v.co for v in b.data.vertices], [tuple(p.vertices) for p in b.data.polygons]); back = M.inverted()
        for i, p in enumerate(got):
            w = M @ p; q, n, _, d = tree.find_nearest(w)
            if (w - q).dot(n) < .5 * apart and d < .05 * size and i not in fast: got[i] = back @ (q + n * .5 * apart)
    moved = [p - q for p, q in zip(got, before)]
    for v, d in zip(me.vertices, moved): v.co += d
    for key in me.shape_keys.key_blocks if me.shape_keys else ():           # a garment with shape keys shows those and not the points: every key hangs with it
        for x, d in zip(key.data, moved): x.co += d
    me.update(); return cloth


EXPRESSIONS = ('blink.L', 'blink.R', 'brows up', 'brows angry', 'brows sad', 'smile', 'sad', 'open', 'wide', 'round')


def expressions(head, m, eye={}, lips={}):
    """The drawn face again, with shape keys: blink.L, blink.R, brows up, brows angry, brows sad, smile, sad, open, wide and round (an o).
    Call it instead of eyes() and mouth(), with the same dict of materials; eye and lips are the settings for those two. Every part that a key moves carries that key,
    so express(parts, {'smile': 1, 'blink.L': .5}) sets a face, and the keys export to glTF and FBX as morph targets. Returns the parts."""
    F = head.face; eye, lips = dict(eye), dict(lips); made = eyes(head, m, **eye); width, high, z = eye.get('width', F['eye_width']), eye.get('height', F['eye_height']), eye.get('z', F['eye_z']); x0, tilt = eye.get('x', F['eye_x']), math.radians(eye.get('tilt', F['eye_tilt']))
    if eye.get('open', 1) < .3: raise ValueError('expressions: build the eyes open (open=.3 or more); blink closes them')
    bpy.context.view_layer.update()
    def key(o, name, to):
        if not o.data.shape_keys: o.shape_key_add(name='Basis', from_mix=False)
        k = o.shape_key_add(name=name, from_mix=False); k.value = 0
        for i, p in enumerate(to): k.data[i].co = p
    def face(p): q = (p - head.at) / head.size; return q.x, q.z
    lifts = {'lash': _lift(head, .012), 'fold': _lift(head, .011)}
    for o in made:
        kind, side = o.name.split('.')[0].split()[-1], 'L' if '.L' in o.name else 'R'; s = 1 if side == 'L' else -1
        if kind == 'brow': continue
        to = []; half = len(o.data.vertices) // 2; low = o.name.startswith('lower lash')
        for v in o.data.vertices:                           # every layer of the eye is pressed onto the line where the lids meet
            x, y = face(v.co); u = max(-1.2, min(1.25, (s * x - x0) / (width / 2))); line = z + high / 2 * (.10 - .42 * (1 - min(1, u * u))) + math.sin(tilt) * u * width / 2
            if kind == 'lash' and not low:                  # the upper lash comes down whole: a pen stroke is two rows of points, and keeps the distance between them
                other = face(o.data.vertices[(v.index + half) % (2 * half)].co)[1]; to.append(head.on_face(x, line + (y - other) / 2, lifts['lash']))
            elif kind == 'fold': to.append(head.on_face(x, line + high * .30 + (y - z - high / 2) * .3, lifts['fold']))
            else: to.append(head.on_face(x, line, _SHUT if hasattr(head, '_cut') else -.004))    # and the rest goes just under the skin
        key(o, 'blink.' + side, to)
    def swap(parts, name, other):
        by = {o.name.split('.')[0] + ('.L' if '.L' in o.name else '.R' if '.R' in o.name else ''): o for o in parts}
        for t in other:
            o = by.get(t.name.split('.')[0] + ('.L' if '.L' in t.name else '.R' if '.R' in t.name else ''))
            still = o and t.name.startswith('crease') and all((v.co - w.co).length < 1e-7 * head.size for v, w in zip(o.data.vertices, t.data.vertices))
            if o and not still and len(o.data.vertices) == len(t.data.vertices): key(o, name, [v.co for v in t.data.vertices])
            old = t.data; bpy.data.objects.remove(t); bpy.data.meshes.remove(old)
    brows = [o for o in made if o.name.startswith('brow')]; bt, up = eye.get('brow_tilt', 6), eye.get('brow', F['brow_height'])
    for name, change in (('brows up', {'brow': up + .12}), ('brows angry', {'brow_tilt': bt - 28, 'brow': up - .06}), ('brows sad', {'brow_tilt': bt + 24, 'brow': up + .03})): swap(brows, name, eyes(head, m, **{**eye, **change}))
    smile, w = lips.pop('smile', F['mouth_curve']), lips.pop('width', F['mouth_width']); lips.pop('open', None); shut = dict(smile=smile, width=w, open=.03); mm = mouth(head, m, **{**lips, **shut}); made += mm
    for name, change in (('smile', dict(smile=1.3, width=w * 1.15)), ('sad', dict(smile=-1.1, width=w * .9)), ('open', dict(open=1.4)), ('wide', dict(width=w * 1.6, open=.16)), ('round', dict(width=w * .6, open=1.6, smile=0))): swap(mm, name, mouth(head, m, **{**lips, **shut, **change}))
    return made


def express(parts, face, frame=None):
    """Set an expression on the parts from expressions(): {'smile': .8, 'open': .3}. Keys not named go to 0. frame: also key it there."""
    keys = [k for o in parts if o.type == 'MESH' and o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:]]; have = {k.name for k in keys}; odd = set(face) - have
    if odd: raise ValueError(f'express: no key called {", ".join(sorted(odd))} here. There are: {", ".join(sorted(have)) or "none"}')
    for k in keys:
        k.value = face.get(k.name, 0)
        if frame is not None: k.keyframe_insert('value', frame=frame)
