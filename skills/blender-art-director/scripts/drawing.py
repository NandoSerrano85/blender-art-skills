"""A character made from drawings: measure the drawing, render the model at the drawing's scale, lay one over the other and say how far
they agree. The loop is anime-pilot's (Andrew DiZenzo, MIT, https://github.com/andrewtdiz/anime-pilot); the code is our own.

    import drawing
    t = drawing.trace('turnaround.png', 1.70, box=(0, 0, 600, 1500))     # millimetres per pixel, middle line, soles, width per height
    shot = drawing.studio(objs, t, 'out/studio', views='full')           # orthographic, the drawing's scale and grey
    r = drawing.overlay(t, shot['front'], 'out/front.png')               # three shares, a picture in two colours, "at 1.09 m: 155 mm too wide"
    drawing.sweep((eye, 'scale_x'), [.8, .9, 1, 1.1, 1.2], 'out/eyes.png')  # five values of one number on one sheet
    blender -b model.blend --python-exit-code 2 -P drawing.py -- front.png 1.70 out [--box x0,y0,x1,y1] [--json out.json]

Pictures are in pixels from the top left, boxes are (x0, y0, x1, y1) with x1 and y1 outside. Where the picture does not say (cut off, two
figures, a background that is not plain) there is a must fix and no number.
"""
import contextlib, math, os, sys, tempfile
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'drawing.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Vector
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding, review
from finding import must, note, should

STEP = 0.08                 # how far (of 1) a pixel differs from the paper to belong to the figure, at the least
NOISE = 5.0                 # and at the least this many times the noise of the paper
WIDE, FAR = 0.10, 0.01      # a width wrong by this share of the drawn width and of the height is a must fix
AGREE = 0.90                # silhouettes that agree less than this are a should fix


# ------------------------------------------------------------------ reading a picture

def _runs(m):
    """The stretches of True in each row: arrays (row, first, past the last)."""
    p = np.zeros((m.shape[0], m.shape[1] + 2), np.int8); p[:, 1:-1] = m
    d = np.diff(p, axis=1); y, a = np.nonzero(d == 1); _, b = np.nonzero(d == -1)
    return y, a, b


def _pieces(m):
    """The connected pieces of a mask (corners touch): (label image, -1 outside; areas; boxes (x0, y0, x1, y1))."""
    ys, a, b = _runs(m); n = len(ys); up = list(range(n))
    def top(i):
        while up[i] != i: up[i] = up[up[i]]; i = up[i]
        return i
    start = np.searchsorted(ys, np.arange(m.shape[0] + 1)); al, bl, st = a.tolist(), b.tolist(), start.tolist()
    for y in range(1, m.shape[0]):
        i, j = st[y - 1], st[y]
        while i < st[y] and j < st[y + 1]:
            if al[i] <= bl[j] and al[j] <= bl[i]:
                p, q = top(i), top(j)
                if p != q: up[q] = p
            if bl[i] < bl[j]: i += 1
            else: j += 1
    roots = np.array([top(i) for i in range(n)], np.int64); names, ids = np.unique(roots, return_inverse=True); k = len(names)
    label = np.full(m.shape, -1, np.int32)
    if n:
        length = b - a; at = np.repeat(ys * m.shape[1] + a - np.concatenate(([0], np.cumsum(length)[:-1])), length) + np.arange(length.sum())
        label.flat[at] = np.repeat(ids, length)
    area = np.bincount(ids, b - a, k).astype(int); box = np.zeros((k, 4), int); box[:, :2] = 10 ** 9
    np.minimum.at(box[:, 0], ids, a); np.minimum.at(box[:, 1], ids, ys); np.maximum.at(box[:, 2], ids, b); np.maximum.at(box[:, 3], ids, ys + 1)
    return label, area, box


def _median3(d):
    """3 x 3 median, a band of rows at a time so that a large picture fits in memory."""
    p = np.pad(d, 1, mode='edge'); out = np.empty_like(d)
    for y in range(0, d.shape[0], 256):
        part = p[y:y + 258]; h = part.shape[0] - 2
        out[y:y + h] = np.median(np.stack([part[i:i + h, j:j + d.shape[1]] for i in range(3) for j in range(3)]), 0)
    return out


def _smooth(v, k):
    """A running median down the rows."""
    p = np.pad(v, ((k, k), (0, 0)), mode='edge')
    return np.median(np.lib.stride_tricks.sliding_window_view(p, 2 * k + 1, axis=0), -1)


def _paper(a):
    """How far each pixel differs from the paper behind it. The paper is read from the left and right edge of each row, so a soft gradient
    either way is fine. Returns (difference, noise of the paper, the paper's middle colour, how unlike the two sides are)."""
    h, w = a.shape[:2]; k = max(2, min(w // 100, 12)); rgb = a[..., :3]
    sides = [np.median(rgb[:, :k], 1), np.median(rgb[:, -k:], 1)]
    unlike = float(np.median(np.abs(sides[0] - sides[1]).max(1)))
    ys = np.linspace(-1, 1, h); both = np.concatenate(sides); A = np.tile(np.stack([np.ones(h), ys, ys * ys], 1), (2, 1))
    xs = np.repeat([-1.0, 1.0], h); A = np.column_stack([A, xs, xs * np.tile(ys, 2)])
    keep = np.ones(2 * h, bool)
    for _ in range(4):                                       # a smooth paper through both edges, without the rows that something else holds
        c = np.linalg.lstsq(A[keep], both[keep], rcond=None)[0]; off = np.abs(A @ c - both).max(1)
        keep = off <= max(STEP, 3 * np.median(off))
        if keep.sum() < 10: keep = np.ones(2 * h, bool); break
    off = np.abs(A @ c - both).max(1); strange = off > max(STEP, 3 * np.median(off)); fit = A @ c
    sides = [np.where(strange[i * h:(i + 1) * h, None], fit[i * h:(i + 1) * h], s) for i, s in enumerate(sides)]
    sides = [_smooth(s, max(2, h // 100)) for s in sides]
    t = ((np.arange(w) - (k - 1) / 2) / max(w - k, 1))[None, :, None]
    d = np.zeros((h, w), np.float32)
    for c_ in range(3): d = np.maximum(d, np.abs(rgb[..., c_] - (sides[0][:, None, c_] * (1 - t[..., 0]) + sides[1][:, None, c_] * t[..., 0])))
    rest = np.concatenate([d[~strange[:h], :k].ravel(), d[~strange[h:], -k:].ravel()])
    noise = float(np.median(rest)) * 1.5 if rest.size else 0.0
    return d, noise, np.median(fit, 0), unlike


def _silhouette(path, box, leave_out, holes):
    """The figure in a picture: {'mask', 'doubt', 'out' (left out), 'paper', 'rgb', 'notes'} in the pixels of the whole picture; 'mask' is None
    when no figure can be told apart."""
    a = review.load(path) if isinstance(path, str) else path; H, W = a.shape[:2]
    x0, y0, x1, y1 = box or (0, 0, W, H); x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 8 or y1 - y0 < 8: return {'mask': None, 'notes': [must(f'the box {box} holds nothing of this {W} x {H} picture', 'Give (x0, y0, x1, y1) in pixels from the top left')]}
    part = a[y0:y1, x0:x1]; h, w = part.shape[:2]; notes = []
    edge = np.concatenate([part[0, :, 3], part[-1, :, 3], part[:, 0, 3], part[:, -1, 3]])
    clear = float((edge < .5).mean()) > .5
    if clear:
        fg = part[..., 3] > .5; paper = np.array([.5, .5, .5]); holes = 'gap' if holes == 'ask' else holes
    else:
        d, noise, paper, unlike = _paper(part)
        if unlike > .3: return {'mask': None, 'notes': [must('the left and right edges of the picture are not the same paper: the figure runs off one side, or the ground is not plain', 'Give a box with paper all round, or cut the figure out on a transparent background')]}
        if noise > .012: d = _median3(d); noise *= .45
        t = max(STEP, NOISE * noise); fg = d > t
        if t > .45: return {'mask': None, 'notes': [must('the edge of the picture is not paper (a frame, a border, a patterned ground): what is figure cannot be told', 'Give box= inside the frame, or cut the figure out on a transparent background')]}
        if t > .2: notes.append(should(f'the paper is so noisy that only what differs from it by {t:.0%} is read as the figure', 'Pale edges can be lost: use a cleaner scan or picture'))
    out = np.zeros((h, w), bool)
    for bx0, by0, bx1, by1 in leave_out: out[max(0, by0 - y0):max(0, by1 - y0), max(0, bx0 - x0):max(0, bx1 - x0)] = True
    fg &= ~out
    label, area, boxes = _pieces(fg)
    def _fail(seen, fix): return {'mask': None, 'notes': notes + [must(seen, fix)]}
    if not len(area) or area.max() < 20: return _fail('no figure: nothing differs from the paper', 'Check the picture and the box')
    main = int(area.argmax()); mb = boxes[main]; tall = mb[3] - mb[1]
    twins = [i for i in range(len(area)) if i != main and area[i] > .15 * area[main] and boxes[i][3] - boxes[i][1] > .5 * tall]
    if twins: return _fail(f'{1 + len(twins)} figures stand in the picture, and it does not say which one is meant', 'Give box=(x0, y0, x1, y1) round one of them')
    if fg.mean() > .85: return _fail('nearly everything differs from the edge of the picture: the background is not plain', 'Cut the figure out (transparent background) or give a box with paper all round')
    mine = area >= max(6, .0005 * area[main]); slack = max(2, tall // 100)
    mine &= (boxes[:, 1] >= mb[1] - slack) & (boxes[:, 3] <= mb[3] + slack) & (boxes[:, 2] > mb[0] - tall // 5) & (boxes[:, 0] < mb[2] + tall // 5)
    mine[main] = True; lost = int(((area >= max(20, .002 * area[main])) & ~mine).sum())
    if lost: notes.append(note(f'{lost} separate mark(s) above, below or far beside the figure were not counted (a label, a speck)', 'If one belongs to it, give marks= for the top and the bottom'))
    mask = mine[label] & (label >= 0)
    inside, sizes, ib = _pieces(~mask & ~out)
    shut = (ib[:, 0] > 0) & (ib[:, 1] > 0) & (ib[:, 2] < w) & (ib[:, 3] < h) if len(sizes) else np.zeros(0, bool)
    doubt = np.zeros((h, w), bool)
    if shut.any():
        small = shut & (sizes <= max(9, .0005 * mask.sum())); big = shut & ~small
        mask |= small[inside] & (inside >= 0)
        if holes == 'ask' and sizes[big].sum() > .5 * mask.sum():          # more closed in than drawn: line art, or white all over
            holes = 'fill'
            notes.append(note('the figure is an outline round paper, so what the outline closes in counts as figure', "Say holes='gap' if it is a ring"))
        if big.any() and holes != 'gap':
            enclosed = big[inside] & (inside >= 0); mask |= enclosed
            if holes == 'ask':
                doubt = enclosed
                notes.append(note(f'{doubt.sum() / mask.sum():.1%} of the figure is closed in by it and has the colour of the paper: pale clothes or a gap, the picture does not say, so it counts for neither', "Say holes='fill' or holes='gap'"))
    full = lambda m: _put(m, (H, W), x0, y0)
    return {'mask': full(mask), 'doubt': full(doubt), 'out': full(out), 'paper': [float(v) for v in paper], 'clear': clear, 'rgb': a, 'box': (x0, y0, x1, y1), 'notes': notes}


def _put(m, shape, x, y):
    out = np.zeros(shape, bool); out[y:y + m.shape[0], x:x + m.shape[1]] = m; return out


def _extent(mask, y0, y1):
    """(left edge, right edge) of the figure over these rows, outer edge to outer edge, the middle value; None where nothing is."""
    part = mask[max(0, y0):max(0, y1)]
    if not part.size: return None
    any_ = part.any(1)
    if not any_.any(): return None
    part = part[any_]
    return float(np.median(part.argmax(1))), float(np.median(part.shape[1] - part[:, ::-1].argmax(1)))


def _middle(mask, top, bottom):
    """The middle line, read at the head: the middle of the longest stretch in each row just under the top. Also that of the whole figure."""
    ys, a, b = _runs(mask[top:bottom]); order = np.lexsort((b - a, ys)); last = np.r_[ys[order][1:] != ys[order][:-1], True]
    rows, mid = ys[order][last], ((a + b) / 2)[order][last]; H = bottom - top
    head = mid[(rows >= .02 * H) & (rows <= .10 * H)]
    return float(np.median(head if head.size else mid)), float(np.median(mid))


def _figure(s, marks, leave_cut=False):
    """Top, bottom and middle of a silhouette, with what the picture cannot say. marks: (top row, bottom row) given by hand."""
    mask = s['mask']; x0, y0, x1, y1 = s['box']; ys = np.nonzero(mask.any(1))[0]; xs = np.nonzero(mask.any(0))[0]
    top, bottom = int(ys[0]), int(ys[-1]) + 1; notes = []
    cut = [w for w, hit in (('top', top <= y0), ('bottom', bottom >= y1), ('left', xs[0] <= x0), ('right', xs[-1] + 1 >= x1)) if hit]
    if marks:
        if not 0 <= marks[0] < marks[1] - 8 <= mask.shape[0]: return None, [must(f'marks={marks} are not two rows of the picture, the upper one first', 'Give (top, bottom) in pixels from the top')]
        top, bottom = int(marks[0]), int(marks[1])
    elif set(cut) & {'top', 'bottom'}:
        return None, [must(f'the figure is cut off at the {" and ".join(w for w in cut if w in ("top", "bottom"))}: its height cannot be found', 'Give marks=(crown row, chin row) and the metres between them, or a box with the whole figure')]
    if set(cut) & {'left', 'right'} and not marks:
        return None, [must(f'the figure reaches the {" and ".join(w for w in cut if w in ("left", "right"))} side of the picture: it is cut off, or the background is not plain', 'Give a box with paper all round, or leave_out= what runs off')]
    mid, body = _middle(mask, top, bottom); H = bottom - top
    if not marks:
        span = lambda a, b: _extent(mask, bottom - max(1, int(b * H)), bottom - int(a * H))
        foot, shin = span(0, .015), span(.06, .14)
        if foot and shin and foot[1] - foot[0] > 1.8 * (shin[1] - shin[0]) and foot[1] - foot[0] > .3 * H:
            notes.append(should('something wide lies under the feet (a floor, a shadow, a stand): the soles, and with them the scale, may be read too low', 'Leave it out (leave_out=)'))
    if abs(mid - body) > .12 * H: notes.append(should('the middle line, read at the head, lies far from the middle of the body: a weapon or a raised arm may stand highest', 'Leave it out (leave_out=) or give marks= for the crown and the soles'))
    if not marks:
        low = mask[bottom - max(2, H // 10):bottom]; cols = [low[:, :int(mid)], low[:, int(mid):]]
        soles = [int(np.nonzero(c.any(1))[0][-1]) for c in cols if c.any()]
        if len(soles) == 2 and abs(soles[0] - soles[1]) > .01 * H:
            notes.append(note(f'the lowest points of the two sides are {abs(soles[0] - soles[1]) / H:.1%} of the height apart: one foot forward, or a cape or blade lower than a foot', 'The lower one is taken as the soles; say marks= where it should be another'))
    return {'top': top, 'bottom': bottom, 'middle': mid}, notes


def trace(picture, height, rows=40, box=None, leave_out=(), marks=None, holes='ask'):
    """Read a drawing. height: metres from crown to soles, or between the two marks (for a bust: marks=(crown row, chin row) and the head's
    height). box: one figure of a sheet. leave_out: boxes of a stand, a weapon, an effect. holes: what an area closed in by the figure in the
    paper's colour is: 'ask' (counted for neither), 'fill' or 'gap'. Returns {'mm_per_px', 'top', 'bottom' (the soles), 'middle', 'rows':
    [{'z' (metres above the soles), 'width', 'left', 'right' (mm; left and right of the picture, from the middle line)}], 'notes', ...}.
    When the picture does not say, 'mm_per_px' is None, 'rows' is empty and the notes hold a must fix."""
    if not height > 0 or rows < 1: raise ValueError('height is in metres and over 0, rows at least 1')
    s = _silhouette(picture, box, leave_out, holes)
    t = {'picture': picture if isinstance(picture, str) else None, 'mm_per_px': None, 'rows': [], 'notes': s['notes'], 'height': height, 'marks': marks, 'leave_out': [tuple(b) for b in leave_out]}
    if s['mask'] is not None:
        f, more = _figure(s, marks); t['notes'] += more
        if f:
            px = f['bottom'] - f['top']; mm = 1000 * height / px
            if px < 24: t['notes'].append(must(f'the figure is only {px} pixels high', 'Use a larger drawing'))
            else:
                if px < 200: t['notes'].append(should(f'one pixel of this drawing is {mm:.0f} mm', 'A width is no surer than twice that: use a larger drawing'))
                t.update(f, mm_per_px=mm, silhouette=s)
                for i in range(rows):
                    z = height * (1 - (i + .5) / rows); y = f['bottom'] - z * 1000 / mm; half = max(1, int(px / rows / 8))
                    e = _extent(s['mask'], int(y) - half, int(y) + half + 1)
                    if e: t['rows'].append({'z': round(z, 4), 'width': (e[1] - e[0]) * mm, 'left': (f['middle'] - e[0]) * mm, 'right': (e[1] - f['middle']) * mm,
                                           'left_out': bool(s['out'][int(y)].any())})
    finding.about(t['notes'], os.path.basename(picture) if isinstance(picture, str) else '', 'drawing.trace')
    return t


# ------------------------------------------------------------------ the studio

NAMED = {'front': (0, 0, 1), 'side': (90, 0, 1), 'back': (180, 0, 1)}          # (degrees round from the front, lowest and highest share of the height)
SETS = {'full': [('front', 0, 0, 1), ('side', 90, 0, 1), ('back', 180, 0, 1)],
        'bust': [(f'bust-{a}', a, .68, 1) for a in (0, 40, 90)],
        'face': [(f'face-{a}', a, .82, 1) for a in (0, 30, 45, 60, 75, 90)],
        'turn': [(f'turn-{a:03d}', a, .82, 1) for a in range(0, 360, 5)],
        'close': [('hands', 0, .35, .55), ('hem', 0, .18, .45), ('boots', 40, 0, .15)]}          # by height, for a standing adult


def _views(views):
    out = []
    for v in ([views] if isinstance(views, str) else views):
        if isinstance(v, str):
            if v in SETS: out += [dict(zip(('name', 'turn', 'low', 'high'), x)) for x in SETS[v]]
            elif v in NAMED: out.append(dict(zip(('name', 'turn', 'low', 'high'), (v, *NAMED[v]))))
            else: raise ValueError(f'no view is named {v}. There are {", ".join([*NAMED, *SETS])}, or give a dict: name, turn, low, high, frame')
        else: out.append({'low': 0, 'high': 1, 'turn': 0, **v})
    names = [v['name'] for v in out]
    if len(set(names)) != len(names): raise ValueError(f'two views of one name would be one file: {names}')
    return out


@contextlib.contextmanager
def _still(sc, subject):
    """Blinking and wind off (shape keys of those names are muted), the seed the same in every frame."""
    keys = [k for o in subject if getattr(o.data, 'shape_keys', None) for k in o.data.shape_keys.key_blocks if finding.named(k.name, 'blink', 'wind', 'gust')]
    places = [(k, 'mute') for k in keys] + ([(sc.cycles, 'seed'), (sc.cycles, 'use_animated_seed')] if hasattr(sc, 'cycles') else [])
    with review._kept(places):
        for k in keys: k.mute = True
        if hasattr(sc, 'cycles'): sc.cycles.seed, sc.cycles.use_animated_seed = 0, False
        yield


def studio(subject, drawing, folder, views='full', times=1, samples=16):
    """The model as the drawing shows it: orthographic, on the drawing's own grey, one sun, at the drawing's millimetres per pixel or `times`
    as fine (a whole number), rendered at twice that and averaged down. subject: its objects. drawing: what trace() returned. Writes
    <view>.png (on the grey) and <view>.cut.png (transparent, for overlay) into `folder`; views: 'full', 'bust', 'face', 'turn', 'close', a
    view name or dicts (name, turn in degrees from the front, low and high as shares of the height, frame for a pose). The scene is left as
    it was. Returns {view: path of the cut picture}."""
    if not drawing.get('mm_per_px'): raise ValueError('the drawing was not read: ' + '; '.join(drawing.get('notes', [])))
    if times != int(times) or times < 1: raise ValueError('times is a whole number, 1 or more')
    sc, r = bpy.context.scene, bpy.context.scene.render
    subject = [o for o in review._with_children(review._listed(subject)) if review._shows(o)]
    if not subject: raise ValueError('nothing of the subject shows in a render')
    want = _views(views); mm = drawing['mm_per_px'] / times; paper = np.array(drawing['silhouette']['paper'], np.float32)
    folder = os.path.abspath(folder)
    paths = {v['name']: (os.path.join(folder, v['name'] + '.png'), os.path.join(folder, v['name'] + '.cut.png')) for v in want}
    _apart([p for two in paths.values() for p in two], [drawing.get('picture'), bpy.data.filepath])
    os.makedirs(folder, exist_ok=True)
    cam = bpy.data.objects.new('drawing camera', bpy.data.cameras.new('drawing camera')); sun = bpy.data.objects.new('drawing sun', bpy.data.lights.new('drawing sun', 'SUN'))
    world = bpy.data.worlds.new('drawing world'); world.color = (.25, .25, .25)
    if world.node_tree:
        back = world.node_tree.nodes.get('Background')
        if back: back.inputs[0].default_value = (.25, .25, .25, 1); back.inputs[1].default_value = 1
    others = [o for o in sc.objects if not o.hide_render and (o.type == 'LIGHT' or review._shows(o) and o not in subject)]
    plain = {'resolution_x': 8, 'resolution_y': 8, 'resolution_percentage': 100, 'pixel_aspect_x': 1, 'pixel_aspect_y': 1, 'use_border': False,
             'use_compositing': False, 'use_sequencer': False, 'use_multiview': False}
    out = {}; frame = sc.frame_current
    with review._marker_cameras_off(sc), review._kept([(r, k) for k in plain] + [(sc, 'camera'), (sc, 'world')] + [(o, 'hide_render') for o in others]), _still(sc, subject):
        try:
            sc.collection.objects.link(cam); sc.collection.objects.link(sun); sc.camera = cam; sc.world = world
            for k, v in plain.items(): setattr(r, k, v)
            for o in others: o.hide_render = True
            cam.data.type, cam.data.sensor_fit = 'ORTHO', 'VERTICAL'; sun.data.energy = 3.0
            for v in want:
                if v.get('frame') is not None: sc.frame_set(v['frame'])
                bpy.context.view_layer.update()
                P = [p for ps in review._corners(subject).values() for p in ps]
                lo, hi = review._box(P); turn = math.radians(v['turn']); right = Vector((math.cos(turn), math.sin(turn), 0))
                away = Vector((math.sin(turn), -math.cos(turn), 0))
                across = [p.dot(right) for p in P]; depth = (hi - lo).length + 1
                tall = hi.z - lo.z; z0, z1 = lo.z + v['low'] * tall, lo.z + v['high'] * tall; edge = .04 * tall
                wide = max(across) - min(across) + 2 * edge; high = z1 - z0 + 2 * edge
                W, H = max(8, math.ceil(wide * 1000 / mm)), max(8, math.ceil(high * 1000 / mm))
                fine = 2 if max(W, H) <= 4096 else 1
                if max(W, H) > 8192: raise ValueError(f'{v["name"]} would be {W} x {H} pixels: lower times, or shrink the drawing')
                r.resolution_x, r.resolution_y = W * fine, H * fine
                middle = right * (min(across) + max(across)) / 2 + Vector((0, 0, (z0 + z1) / 2))
                cam.location = middle + away * depth; cam.rotation_euler = (math.pi / 2, 0, turn)
                cam.data.ortho_scale = H * mm / 1000; cam.data.clip_start, cam.data.clip_end = depth / 100, depth * 10
                sun.rotation_euler = (math.radians(50), 0, turn - math.radians(35))
                bpy.context.view_layer.update()
                a = review.shoot(W * fine, samples, transparent=True)
                alpha = a[..., 3:]; colour = review.fit(a[..., :3] * alpha, W, H); alpha = review.fit(alpha, W, H)
                shown = colour + paper * (1 - alpha)
                cut = np.dstack([colour / np.maximum(alpha, 1e-4), alpha])
                on, cp = paths[v['name']]
                review.save(shown, on); review.save(cut, cp)
                for p in (on, cp): finding.mark(p, {**finding.stamp(), 'mm_per_px': mm, 'view': v['name']})
                out[v['name']] = cp
        finally:
            sc.frame_set(frame); sc.camera = None; sc.world = None
            for o in (cam, sun): data = o.data; bpy.data.objects.remove(o); (bpy.data.cameras if isinstance(data, bpy.types.Camera) else bpy.data.lights).remove(data)
            bpy.data.worlds.remove(world)
    print(f'Studio: {folder} ({", ".join(out)}, {mm:.2f} mm a pixel)'); return out


def _apart(outputs, inputs):
    """Never write over something that was read."""
    for o in outputs:
        for i in inputs:
            if i and (os.path.abspath(o) == os.path.abspath(i) or os.path.exists(o) and os.path.exists(i) and os.path.samefile(o, i)):
                raise ValueError(f'{o} is an input: write the result somewhere else')


# ------------------------------------------------------------------ the overlay

CYAN, RED, BOTH, PAPER, UNSURE = (0, .70, .90), (.92, .12, .08), (.55, .55, .55), (.93, .93, .93), (.95, .85, .45)


def overlay(drawing, render, path, marks=None, render_marks=None, height=None, rows=40, box=None, leave_out=(), holes='ask', view='', json=None):
    """Lay a render over a drawing. drawing: what trace() returned, or a picture with height=. render: a picture of the model from the same
    side, on a transparent or a plain background; one made by studio() carries its scale, any other is scaled so that its two marks (crown
    and soles, or marks= and render_marks=) match the drawing's. They are laid soles on soles (marks given: upper mark on upper mark) and
    middle line on middle line. Writes the drawing, the render and both to `path`, what only the drawing has in cyan and what only the render
    has in red. Returns {'agree', 'only_render', 'only_drawing' (shares of all that either covers), 'rows', 'notes', 'path', 'view'}; the
    notes say how much too wide or narrow at which height. When a picture does not say, the shares are None."""
    if not isinstance(drawing, dict):
        if not height: raise ValueError('give height= (metres) with a picture, or the result of trace()')
        drawing = trace(drawing, height, rows, box, leave_out, marks, holes)
    marks = drawing['marks']; out = {'agree': None, 'only_render': None, 'only_drawing': None, 'rows': [], 'path': None, 'view': view or os.path.basename(render).split('.')[0]}
    notes = list(drawing['notes'])
    def done():
        finding.about(notes, out['view'], 'drawing.overlay'); out['notes'] = finding.first(notes)
        if json: finding.write(json, out['notes'])
        return out
    if not drawing.get('mm_per_px'): return done()
    _apart([path], [drawing['picture'], render])
    r = _silhouette(render, None, (), 'gap'); notes += r['notes']
    if r['mask'] is None: return done()
    said = finding.marked(render) if open(render, 'rb').read(4) == b'\x89PNG' else None
    rf, more = _figure(r, render_marks)
    known = (said or {}).get('mm_per_px')
    if rf is None:
        if not (known and marks): notes += more; return done()
        rf = {'top': int(np.nonzero(r['mask'].any(1))[0][0]), 'bottom': r['mask'].shape[0], 'middle': _middle(r['mask'], int(np.nonzero(r['mask'].any(1))[0][0]), r['mask'].shape[0])[0]}
    else: notes += more
    if marks and not known and not render_marks:
        notes.append(must('the drawing is measured between marks, and nothing says which rows of the render they are', 'Give render_marks=, or render with studio()')); return done()
    mm, s = drawing['mm_per_px'], drawing['silhouette']
    f = known / mm if known else (drawing['bottom'] - drawing['top']) / (rf['bottom'] - rf['top'])       # drawing pixels for one of the render
    rgba = r['rgb'].copy(); rgba[..., 3] *= r['mask'] if not r['clear'] else 1
    if not r['clear']: rgba[..., 3] = r['mask']
    rgba[..., :3] *= rgba[..., 3:]
    h, w = rgba.shape[:2]
    if abs(f - 1) > 1e-3:
        nw, nh = max(1, round(w * f)), max(1, round(h * f))
        if f < 1: rgba = review.fit(rgba, nw, nh)
        else: rgba = rgba[np.minimum((np.arange(nh) / f).astype(int), h - 1)][:, np.minimum((np.arange(nw) / f).astype(int), w - 1)]
    anchor = 'top' if marks else 'bottom'
    dx = round(drawing['middle'] - rf['middle'] * f); dy = round(drawing[anchor] - rf[anchor] * f)
    # one canvas in the drawing's pixels that holds both
    D = s['mask']; ry, rx = np.nonzero(rgba[..., 3] >= .5); dys, dxs = np.nonzero(D); pad = max(4, D.shape[0] // 50)
    X0, X1 = min(dxs.min(), rx.min() + dx) - pad, max(dxs.max() + 1, rx.max() + 1 + dx) + pad
    Y0, Y1 = min(dys.min(), ry.min() + dy, drawing['top']) - pad, max(dys.max() + 1, ry.max() + 1 + dy) + pad
    bx0, by0, bx1, by1 = s['box']; cut_below = marks is not None or dys.max() + 1 >= by1
    if cut_below: Y1 = dys.max() + 1                      # a bust says nothing about what is under it
    def canvas(a, ox=0, oy=0, fill=0):
        c = np.full((Y1 - Y0, X1 - X0, *a.shape[2:]), fill, a.dtype)
        sx, sy = ox - X0, oy - Y0; ys0, xs0 = max(0, -sy), max(0, -sx); ys1, xs1 = min(a.shape[0], c.shape[0] - sy), min(a.shape[1], c.shape[1] - sx)
        if ys1 > ys0 and xs1 > xs0: c[sy + ys0:sy + ys1, sx + xs0:sx + xs1] = a[ys0:ys1, xs0:xs1]
        return c
    dm, doubt, gone = canvas(D), canvas(s['doubt']), canvas(s['out']); rc = canvas(rgba, dx, dy); rm = rc[..., 3] >= .5
    judged = ~(doubt | gone); union = int(((dm | rm) & judged).sum())
    if not union: notes.append(must('nothing is left to compare', 'Check leave_out=')); return done()
    out.update(agree=float((dm & rm & judged).sum() / union), only_render=float((rm & ~dm & judged).sum() / union), only_drawing=float((dm & ~rm & judged).sum() / union))

    H = drawing['height']; mid = drawing['middle'] - X0; px = drawing['bottom'] - drawing['top']; left_out = []
    base = drawing['bottom'] - Y0
    zs = [H * (1 - (i + .5) / rows) for i in range(rows)]
    for z in zs:
        y = int(base - z * 1000 / mm); half = max(1, int(px / rows / 8))
        if not 0 <= y < dm.shape[0]: continue
        d, m = _extent(dm, y - half, y + half + 1), _extent(rm, y - half, y + half + 1)
        row = {'z': round(z, 4), 'drawing': (d[1] - d[0]) * mm if d else None, 'model': (m[1] - m[0]) * mm if m else None, 'left': None, 'right': None, 'difference': None}
        hid = gone[max(0, y - half):y + half + 1].any(0); cols = np.nonzero(hid)[0]
        for side, i, sign in (('left', 0, -1), ('right', 1, 1)):
            ends = [sign * e[i] for e in (d, m) if e]
            if not ends or cols.size and (sign * cols + 2 >= max(ends) - .5).any() and ((cols + .5 - mid) * sign > 0).any(): continue
            if d and m: row[side] = sign * (m[i] - d[i]) * mm                 # more is wider
        if row['left'] is not None and row['right'] is not None: row['difference'] = row['left'] + row['right']
        elif cols.size: left_out.append(z)
        if d or m: out['rows'].append(row)
    if left_out: notes.append(note(f'{len(left_out)} of {rows} rows between {min(left_out):.2f} and {max(left_out):.2f} m hold what was left out: no width there', 'Judge them in the picture'))
    flagged = _say(out['rows'], notes, H, mm, not marks)
    if not marks:
        taller = (dys.min() - (ry.min() + dy)) * mm
        if abs(taller) > max(FAR * H * 1000, 2 * mm): notes.append(should(f'the model is {abs(taller):.0f} mm {"taller" if taller > 0 else "shorter"} than the drawn figure', f'Change its height to {H:.2f} m'))
    if out['agree'] < AGREE: notes.append(should(f'the silhouettes agree {out["agree"]:.1%}; {out["only_render"]:.1%} is only in the render, {out["only_drawing"]:.1%} only in the drawing', 'Work from the large to the small: outline, then jaw, waist and hem'))
    else: notes.append(note(f'the silhouettes agree {out["agree"]:.1%}; {out["only_render"]:.1%} is only in the render, {out["only_drawing"]:.1%} only in the drawing'))
    rgb = canvas(s['rgb'][..., :3] * s['rgb'][..., 3:] + np.array(s['paper'], np.float32) * (1 - s['rgb'][..., 3:]), fill=0) + (canvas(np.zeros(D.shape, np.float32), fill=1))[..., None] * np.array(s['paper'], np.float32)
    shown = rc[..., :3] + np.array(s['paper'], np.float32) * (1 - rc[..., 3:])
    _sheet(path, rgb, shown, dm, rm, doubt | gone, flagged, base, mm, out)
    finding.mark(path); out['path'] = os.path.abspath(path)
    print(f'Overlay: {path}: agree {out["agree"]:.1%}, only the render {out["only_render"]:.1%}, only the drawing {out["only_drawing"]:.1%}')
    return done()


def _say(rows, notes, H, mm, whole):
    """One finding for each stretch of heights that is wrong one way, the worst first. Returns [(z, mm, drawn width or None)] of them."""
    line = max(2 * mm, .005 * H * 1000); bands, last, before = [], 0, 0.0
    for row in rows:
        v, kind = row['difference'], 0
        if row['drawing'] is None or row['model'] is None:
            v = row['model'] if row['drawing'] is None else -row['drawing'] if row['model'] is None else None
        if v is None: v = next((2 * x for x in (row['left'], row['right']) if x is not None), None); one = True
        else: one = False
        if v is not None and abs(v) > line: kind = 1 if v > 0 else -1
        if kind:
            v = v / 2 if one else v
            if kind != last or abs(v - before) > max(2 * line, .2 * abs(v)): bands.append([])          # a step is another thing to mend
            bands[-1].append((row, v, one)); before = v
        last = kind
    found = []
    for band in bands:
        row, v, one = max(band, key=lambda x: abs(x[1])); z = row['z']; drawn = row['drawing']; word = 'wide' if v > 0 else 'narrow'
        zs = [b[0]['z'] for b in band]
        span = f'at {z:.2f} m' + (f' (from {min(zs):.2f} to {max(zs):.2f} m)' if len(zs) > 1 else '')
        if drawn is None: seen, fix, big = f'{span}: the model is there and the drawing is not', 'Take it away or move it', abs(v) > FAR * H * 1000
        elif row['model'] is None: seen, fix, big = f'{span}: the drawing is {drawn:.0f} mm wide and the model is not there', 'Build it', True
        else:
            side = [s for s in ('left', 'right') if row[s] is not None]
            seen = f'{span}: {abs(v):.0f} mm too {word}' + (f' on the {side[0]} of the picture' if one else f' ({abs(v) / drawn:.0%}; drawn {drawn:.0f}, built {row["model"]:.0f} mm)')
            fix = f'{"Narrow" if v > 0 else "Widen"} it there by {abs(v):.0f} mm' + ('' if one else f' (left of the picture {row["left"]:+.0f}, right {row["right"]:+.0f})')
            big = abs(v) > WIDE * drawn and abs(v) > FAR * H * 1000
        found.append((abs(v), (must if big else should)(seen, fix), (z, v)))
    found.sort(key=lambda x: -x[0]); notes += [f for _, f, _ in found]
    return [x for _, _, x in found]


def _grow(m):
    g = m.copy(); g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= g[:, :-1].copy(); g[:, :-1] |= g[:, 1:].copy(); return g


def _sheet(path, drawn, render, dm, rm, unsure, flagged, base, mm, out):
    """The drawing, the render, and the two laid over each other, with the numbers."""
    both = np.empty((*dm.shape, 3), np.float32); both[:] = PAPER
    both[dm & rm] = BOTH; both[dm & ~rm] = CYAN; both[rm & ~dm] = RED; both[unsure & (dm | rm)] = UNSURE
    for m, c in ((dm, (0, .25, .45)), (rm, (.45, 0, 0))): both[_grow(m) & ~m] = c
    H = dm.shape[0]; scale = min(900 / H, 8) if H < 600 or H > 1200 else 1
    def sized(a):
        h, w = max(1, round(a.shape[0] * scale)), max(1, round(a.shape[1] * scale))
        if scale < 1: return review.fit(a, w, h)
        return a[np.minimum((np.arange(h) / scale).astype(int), a.shape[0] - 1)][:, np.minimum((np.arange(w) / scale).astype(int), a.shape[1] - 1)]
    panels = [sized(np.clip(drawn, 0, 1).astype(np.float32)), sized(np.clip(render, 0, 1).astype(np.float32)), sized(both)]
    h, w = panels[0].shape[:2]; cell = max(w, 260); gap = 8
    def widen(p, extra=0):
        c = np.full((h, cell + extra, 3), .2, np.float32); x = (cell - p.shape[1]) // 2; c[:, :x + p.shape[1]][:, x:] = p; return c
    side = 190; third = widen(panels[2], side); used = []
    for z, v in flagged[:12]:                          # the worst first: a label that would lie on another is left out
        y = int((base - z * 1000 / mm) * scale)
        if not 0 <= y < h or any(abs(y - u) < 22 for u in used): continue
        used.append(y); third[y, cell - 12:cell + 6] = (1, 1, 1)
        words = finding.caption(f'{z:.2f} m  {v:+.0f} mm', side - 8, 15); top = min(max(0, y - words.shape[0] // 2), h - words.shape[0])
        if top >= 0: third[top:top + words.shape[0], cell + 6:cell + 6 + words.shape[1]] = words
    wall = np.full((h, gap, 3), 0, np.float32)
    panels = [widen(panels[0]), wall, widen(panels[1]), wall, third]
    heads = [finding.caption(t, p.shape[1], 15) for t, p in zip(('Drawing', 'Render', 'Both: red = only the model (too much), cyan = only the drawing (missing)'), panels[::2])]
    high = max(x.shape[0] for x in heads)
    heads = [np.vstack([x, np.full((high - x.shape[0], x.shape[1], 3), x[0, 0], x.dtype)]) for x in heads]
    top = np.hstack([heads[0], wall[:1].repeat(high, 0), heads[1], wall[:1].repeat(high, 0), heads[2]])
    body = np.hstack(panels)
    foot = finding.caption(f'Agree {out["agree"]:.1%}   only the render {out["only_render"]:.1%}   only the drawing {out["only_drawing"]:.1%}', body.shape[1], 17)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    review.save(np.vstack([top, body, foot]).astype(np.float32), path)


# ------------------------------------------------------------------ one number, five ways

def _said(v): return f'{v:g}' if isinstance(v, (int, float)) else ', '.join(_said(x) for x in v) if hasattr(v, '__iter__') else str(v)


def sweep(change, values, path, now=None, subject=None, view='front', cell=400, samples=24):
    """Five values of one number on one sheet, for matters of taste. change: (thing, name), an attribute or a custom property of it, or a
    function of the value, with now= the value to put back. Each is rendered by the scene's camera, or without one from `view` of review.views
    (one framing for all). The number is put back. Returns the path."""
    values = list(values)
    if len(values) < 2 or len({_said(v) for v in values}) != len(values): raise ValueError('give several different values (five is usual)')
    if callable(change):
        if now is None: raise ValueError('with a function, give now= so that it can be put back')
        set_ = change
    else:
        thing, name = change; custom = not hasattr(thing, name)
        if custom and name not in thing: raise ValueError(f'{thing} has no {name}')
        now = thing[name] if custom else getattr(thing, name)
        now = tuple(now) if hasattr(now, '__len__') and not isinstance(now, str) else now
        def set_(v):
            if custom: thing[name] = v
            else: setattr(thing, name, v)
            if hasattr(thing, 'update_tag'): thing.update_tag()
    _apart([path], [bpy.data.filepath]); sc = bpy.context.scene; panels = []; first = None
    with tempfile.TemporaryDirectory() as d:
        try:
            for i, v in enumerate(values):
                set_(v); bpy.context.view_layer.update()
                if sc.camera:
                    a = review.shoot(cell * sc.render.resolution_x // max(sc.render.resolution_x, sc.render.resolution_y), samples, transparent=False)
                    a = review.fit(a[..., :3], cell, max(1, round(cell * a.shape[0] / a.shape[1])))
                else:
                    shot = review.views(os.path.join(d, f'{i}.png'), subject, cell=cell, names=(view,), like=first, samples=samples); first = first or shot
                    a = review.load(shot)[:, :, :3]; head = len(finding.caption(view, cell)); a = a[head:head + cell]
                panels.append(a)
        finally:
            set_(now); bpy.context.view_layer.update()
    heads = [finding.caption(_said(v) + ('  (as it is)' if v == now else ''), cell, 17) for v in values]; high = max(x.shape[0] for x in heads)
    heads = [np.vstack([x, np.full((high - x.shape[0], cell, 3), x[0, 0], x.dtype)]) for x in heads]
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    review.save(np.vstack([np.hstack(heads), np.hstack(panels)]).astype(np.float32), path); finding.mark(path); print(f'Sweep: {path} ({values})')
    return os.path.abspath(path)


def _command():
    args, js = finding.arguments(); box = None
    def work():
        nonlocal args, box
        if '--box' in args:
            k = args.index('--box'); box = tuple(int(v) for v in args[k + 1].split(',')); args = args[:k] + args[k + 2:]
        if len(args) != 3: raise ValueError('after --: the drawing, the height in metres, the folder to write to; and --box x0,y0,x1,y1, --json out.json')
        picture, height, folder = args[0], float(args[1]), args[2]
        t = trace(picture, height, box=box)
        if not t['mm_per_px']: return t['notes']
        subject = [o for o in bpy.context.scene.objects if o.type == 'MESH' and not o.hide_render]
        if bpy.context.scene.camera: subject = [o for o in subject if o not in review._set_pieces(bpy.context.scene, ())]          # the floor and the walls are not the figure
        shot = studio(subject, t, folder, views='front')
        return overlay(t, shot['front'], os.path.join(folder, 'overlay.png'))['notes']
    notes = finding.run(work); finding.show(notes)
    there = finding.saved(js, notes) if js else True; bad = finding.must_fix(notes); sys.stdout.flush()
    if bad or not there: sys.exit(1 if bad else 2)


if __name__ == '__main__': _command()
