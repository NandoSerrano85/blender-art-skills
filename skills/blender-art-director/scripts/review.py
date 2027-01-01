"""Look at the work the way an art director does. Makes one sheet from the current scene and camera - the picture, the same picture in greys,
the subject as a black shape, plain clay, thumbnail size, and three turns round it - and prints the measurable faults, what to fix first at
the top. The foot of the sheet says which Blender, engine, device and view made it, and the PNG carries the same inside.

    import review; review.sheet('/tmp/review.png', subject=objs)            # inside Blender
    review.sheet('/tmp/review.png', subject=objs, findings=[mesh_check.check(objs), material_check.check(objs)])      # one list, worst first
    review.views('/tmp/before.png', objs)                                   # front, side, three-quarter, top and low, by cameras of its own
    review.views('/tmp/after.png', objs, like='/tmp/before.png')            # the same five cameras again, so the two sheets line up
    blender -b scene.blend -P review.py -- /tmp/review.png --json /tmp/review.json                  # from a terminal
"""
import colorsys, contextlib, math, os, re, sys, tempfile
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'review.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import bmesh                                             # only there once bpy is loaded, and Blender 4 must meet the sentence above first
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding
from finding import must, note, should

# the named cameras: (degrees round the subject from its front, degrees up). Front is -Y, where every kit of these skills faces; side is +X,
# the subject's own left. None for the height: the camera stands on the ground and looks up
VIEWS = {'front': (0, 0), 'side': (90, 0), 'three-quarter': (40, 15), 'top': (0, 90), 'low': (25, None)}


def load(path):
    img = bpy.data.images.load(path); w, h = img.size
    img.colorspace_settings.name = 'Non-Color'             # the numbers as saved: a 16-bit file would otherwise be made linear and measure too dark
    a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[::-1].copy()


def save(a, path):
    h, w = a.shape[:2]
    if a.shape[2] == 3: a = np.dstack([a, np.ones((h, w), np.float32)])
    img = bpy.data.images.new('sheet', w, h, alpha=True)
    img.pixels.foreach_set(np.clip(a[::-1], 0, 1).astype(np.float32).ravel())
    img.filepath_raw, img.file_format = path, 'PNG'; img.save(); bpy.data.images.remove(img)


def fit(a, w, h):
    """Shrink to w x h by averaging."""
    H, W = a.shape[:2]
    ys, xs = np.linspace(0, H, h + 1).astype(int), np.linspace(0, W, w + 1).astype(int)
    c = np.pad(np.cumsum(np.cumsum(a, 0, dtype=np.float64), 1), ((1, 0), (1, 0), (0, 0)))
    y0, y1, x0, x1 = ys[:-1], np.maximum(ys[1:], ys[:-1] + 1), xs[:-1], np.maximum(xs[1:], xs[:-1] + 1)
    s = c[y1][:, x1] - c[y0][:, x1] - c[y1][:, x0] + c[y0][:, x0]
    return (s / ((y1 - y0)[:, None, None] * (x1 - x0)[None, :, None])).astype(np.float32)


def grey(a): return a[..., :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def shoot(width, samples=None, transparent=None):
    """One render at about this width, read back. The settings it changes are put back, also when the render fails."""
    sc, r = bpy.context.scene, bpy.context.scene.render; im = r.image_settings
    quality = (sc.cycles, 'samples') if r.engine == 'CYCLES' else (sc.eevee, 'taa_render_samples')
    changed = [(r, 'resolution_percentage'), (r, 'filepath'), (r, 'film_transparent'), (im, 'file_format'), (im, 'color_mode'), (im, 'color_depth'), quality]
    with _kept(changed), tempfile.TemporaryDirectory() as d:
        r.resolution_percentage = max(5, min(100, math.ceil(100 * width / r.resolution_x)))
        if transparent is not None: r.film_transparent = transparent
        im.file_format, im.color_mode, im.color_depth = 'PNG', 'RGBA', '8'
        if samples: setattr(*quality, min(getattr(*quality), samples))
        r.filepath = os.path.join(d, 'shot.png'); bpy.ops.render.render(write_still=True)
        return load(r.filepath)


@contextlib.contextmanager
def _kept(places):
    """Put these settings, (thing, name), back at the end, whatever happens in between."""
    old = [(o, k, getattr(o, k)) for o, k in places]
    old = [(o, k, tuple(v) if isinstance(v, (Vector, Euler, Quaternion, bpy.types.bpy_prop_array)) else v) for o, k, v in old]       # these follow the thing they were read from
    try: yield
    finally:
        for o, k, v in old:
            now = getattr(o, k)
            if (tuple(now) if isinstance(v, tuple) else now) != v: setattr(o, k, v)        # only what was changed: linked data refuses even the same value


SEEN = {'MESH', 'CURVE', 'FONT', 'SURFACE', 'META', 'CURVES', 'POINTCLOUD', 'VOLUME'}       # what shows in a render


def _shows(o): return not o.hide_render and (o.type in SEEN or o.type == 'EMPTY' and o.instance_type == 'COLLECTION' and o.instance_collection is not None)


@contextlib.contextmanager
def _marker_cameras_off(sc):
    """A timeline marker that holds a camera takes over at every render, whatever scene.camera says. Lets go of them for a while."""
    held = [(m, m.camera) for m in sc.timeline_markers if m.camera]
    try:
        for m, _ in held: m.camera = None
        yield
    finally:
        for m, c in held: m.camera = c


def _camera(sc):
    """The camera a render of this frame uses: that of the last marker up to here that holds one, else the scene's."""
    held = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame)
    return ([m.camera for m in held if m.frame <= sc.frame_current] or [m.camera for m in held[:1]] or [sc.camera])[-1]


def _override(color, emission):
    m = bpy.data.materials.new('review override')
    if hasattr(m, 'use_nodes') and not m.use_nodes: m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    s, o = nt.nodes.new('ShaderNodeEmission' if emission else 'ShaderNodeBsdfDiffuse'), nt.nodes.new('ShaderNodeOutputMaterial')
    s.inputs[0].default_value = (*color, 1); nt.links.new(s.outputs[0], o.inputs[0])
    return m


def sheet(path, subject=None, cell=560, picture=None, turns=True, samples=48, findings=(), json=None, ground='auto', regions=None, masks=()):
    """findings: what the checks returned, in any shape; they are put in one order with what is measured here. json: a path to write them
    to, with the stamp. Returns what was measured: [(True or False, text)], a fault being a finding (finding.py). picture: a finished
    render to use. When it carries no stamp of its own, the foot of the sheet says that it speaks of the scene, not of the picture.
    Only the first picture goes through the compositor and the video strips, as the final render does; the others show the model. A stereo
    scene is looked at with one eye. The panels start at the top left; the stamp adds a line or more below them.
    To the right of the eight, in columns of two, the narrow views that apply: the blackout and the view from above when more than one thing stands in the scene besides
    its set, the colour regions when regions= names them (as in review.regions) or there are three materials or more, and each mask of
    masks=, as (object, name). What they find is in the same list. ground: the set, as in review.blackout."""
    sc = bpy.context.scene; cam = _camera(sc); findings = finding.every(findings)
    if cam is None: raise ValueError('the scene has no camera: the review looks through the one that will take the picture (studio.camera(objects) makes one)')
    subject = [o for o in (subject or sc.objects) if _shows(o)]; given = len(subject) < len(_shown(sc))
    H = round(cell * sc.render.resolution_y / sc.render.resolution_x)
    r = sc.render; after = ('use_compositing', 'use_sequencer')
    with _marker_cameras_off(sc), _kept([(sc, 'camera'), (r, 'use_multiview')]):
        sc.camera = cam; r.use_multiview = False; pic = load(picture) if picture else shoot(cell * 2, samples)
    clay, dark = _clay(sc, cell, 24)
    with _through(sc) as (lens, paint):
        paint((0, 0, 0), True); sil = _alpha(sc, subject, cell)
    left = list(ground or ()) if ground != 'auto' else _set_pieces(sc, subject if given else []) if len(_shown(sc)) > 1 else []
    with _marker_cameras_off(sc), _kept([(sc, 'camera'), (r, 'use_multiview')] + [(r, k) for k in after]):
        sc.camera = cam; r.use_multiview = False
        for k in after: setattr(r, k, False)                # they would paint over the turned views
        try: around = _turned(subject, cam, cell, H, left) if turns else []
        finally: bpy.context.view_layer.update()
    g = grey(pic); three = lambda a: np.repeat(a, 3, 2)
    panels = [fit(pic, cell, H)[..., :3], three(fit(g[..., None], cell, H)), three(1 - fit(sil[..., None], cell, H) * 0.92), fit(clay, cell, H)[..., :3], _thumbnails(pic, cell, H), *around]
    while len(panels) % 4: panels.append(np.full((H, cell, 3), 0.5, np.float32))
    more, words, extra = _narrow(sc, subject if given else [], cell, H, left, regions, masks)
    rows = [np.hstack(panels[i:i + 4]) for i in range(0, len(panels), 4)]
    if more:                                                # in columns of two on the right: the sheet stays a wide picture
        beside = []
        for w, p in zip(words, more):
            head = finding.caption(w, cell)[:H // 2]; beside.append(np.vstack([head, _inside(p, cell, H - len(head))]))
        if len(beside) % 2: beside.append(np.full((H, cell, 3), 0.5, np.float32))
        rows = [np.hstack([row, *beside[i::2]]) for i, row in enumerate(rows)]
    said = finding.stamp_of([picture]) if picture else finding.stamp()
    save(np.vstack(rows + [finding.caption(said, rows[0].shape[1])]), path); finding.mark(path, said)
    notes = measure(pic, fit(sil[..., None], *pic.shape[1::-1])[..., 0] if sil.shape != g.shape else sil)
    notes += [(False, f) for f in finding.about(dark + extra, '', 'review.sheet')]
    print(f'Review sheet: {path}\n  top: picture, greys, shape, clay. second row: thumbnails, then turned 90, 180 and 270 degrees' + (f'\n  on the right, in columns of two: {", ".join(words)}' if more else ''))
    for ok, text in notes: ok and print('  ok     ' + text)
    todo = finding.first(findings, notes)
    if todo: print('Fix first:'); finding.show(todo, '  ')
    if json: finding.write(json, todo, said=said)
    return notes


def _inside(a, w, h, back=0.5):
    """The picture as large as it goes in a w x h panel, in its own shape."""
    k = min(w / a.shape[1], h / a.shape[0]); W, H = max(1, round(a.shape[1] * k)), max(1, round(a.shape[0] * k))
    out = np.full((h, w, 3), back, np.float32); x, y = (w - W) // 2, (h - H) // 2; out[y:y + H, x:x + W] = fit(a[..., :3], W, H)
    return out


def _narrow(sc, subject, cell, H, left, named, masks):
    """The views of the sheet that are there only when they have something to answer: (panels, their words, findings)."""
    panels, words, found = [], [], []; shown = _shown(sc)
    layout = len([o for o in shown if o not in left]) > 1
    if layout:
        a, _, f = _blackout(sc, cell, subject, left); panels.append(fit(a, cell, H)); words.append('blackout'); found += f
    if layout:
        a, _, f = _top(sc, max(cell, H), left); panels.append(_inside(a, cell, H)); words.append('from above, with the camera'); found += f
    materials = {s.material for o in shown for s in o.material_slots if s.material}
    if named or len(materials) > 2:
        flat, _, legend, _, f = _regions(sc, cell, named, 'material', 0.005, legend=cell); found += f
        key = np.vstack(legend[:14]) if legend else np.full((1, cell, 3), 0.5, np.float32)
        panels += [_inside(flat, cell, H), _inside(key, cell, H, 0.12)]; words += ['colour regions, by material', 'what each colour is']
    for obj, name in masks:
        with tempfile.TemporaryDirectory() as d:
            v = mask(obj, name, os.path.join(d, 'mask.png'), cell=cell // 2, columns=2); panels.append(_inside(load(v), cell, H)); words.append(f'mask "{name}"'); found += v.findings
    return panels, words, found


def _thumbnails(pic, cell, H):
    """The picture at true thumbnail sizes, smaller only when the panel itself is small."""
    thumb = np.full((H, cell, 3), 0.5, np.float32); x = pad = cell // 24; small = min(1, cell / 400)
    for w, step in ((160, 184), (96, 120), (48, 0)):
        w = round(w * small); h = round(w * H / cell); thumb[pad:pad + h, x:x + w] = fit(pic, w, h)[..., :3]; x += round(step * small)
    return thumb


def _turned(subject, cam, cell, H, walls=()):
    """The same shot with the camera carried 90, 180 and 270 degrees round the subject. A piece of the set that would then stand between the
    camera and the subject (the back of a sweep, a wall) is left out of that shot."""
    P = [o.matrix_world.translation for o in subject]; c = sum(P, P[0] * 0) / len(P); M = cam.matrix_world.copy(); out = []
    with _kept([(cam, k) for k in ('location', 'rotation_euler', 'rotation_quaternion', 'rotation_axis_angle', 'scale')]):       # the numbers themselves: setting matrix_world back would round them
        for a in (90, 180, 270):
            cam.matrix_world = Matrix.Translation(c) @ Matrix.Rotation(math.radians(a), 4, 'Z') @ Matrix.Translation(-c) @ M
            bpy.context.view_layer.update()
            with _kept([(o, 'hide_render') for o in walls]):
                eye = cam.matrix_world.translation
                for o in walls:
                    if _between(o, eye, c): o.hide_render = True
                out.append(fit(shoot(cell, 24), cell, H)[..., :3])
    return out


def _corners(objects):
    """{name: the corners of its boxes in the world}, with what the modifiers make and everything an instance brings in. Empty ones are left out."""
    dg = bpy.context.evaluated_depsgraph_get(); mine = {o.name_full for o in objects}; P = {}
    for i in dg.object_instances:
        owner = (i.parent if i.is_instance else i.object).original.name_full
        if owner in mine and i.object.type in SEEN: P.setdefault(owner, []).extend(i.matrix_world @ Vector(p) for p in i.object.bound_box)
    for o in objects:      # hidden in the window, seen in the render
        if o.name_full not in P and o.type in SEEN: P[o.name_full] = [o.matrix_world @ Vector(p) for p in o.bound_box]
    return P


def _box(points): return tuple(Vector(f(p[i] for p in points) for i in range(3)) for f in (min, max))


def _between(wall, eye, centre):
    """Does the straight line from the eye to the centre pass through this object? Asked of the object as it is evaluated."""
    ev = wall.evaluated_get(bpy.context.evaluated_depsgraph_get()); M = ev.matrix_world
    if wall.type != 'MESH' or abs(M.determinant()) < 1e-12: return False
    a, b_ = M.inverted() @ eye, M.inverted() @ centre
    return ev.ray_cast(a, (b_ - a).normalized(), distance=(b_ - a).length)[0]


def _bounds(subject):
    """(lowest corner, highest corner) of all of them together."""
    P = [p for ps in _corners(subject).values() for p in ps]
    if not P: raise ValueError('nothing to look at: no visible mesh, curve, text or instance')
    return _box(P)


def _framed(like):
    """(centre, size, lowest point) that an earlier sheet of views() framed. Says so when it was made in another way than this one will be."""
    was = finding.marked(like)
    if not was or 'frame' not in was: raise ValueError(f'{like} does not say what it framed: only a sheet made by review.views does')
    other = finding.apart(was, finding.stamp())
    if other: print(f'  LOOK   {like} was made in another way, so not every difference is in the model: ' + '; '.join(other))
    *c, size, low = was['frame']
    return Vector(c), size, low


def views(path, subject=None, cell=400, names=tuple(VIEWS), like=None, clay=False, samples=24, alone=None):
    """The subject from the named cameras (VIEWS), side by side, each at the same distance and lens. The place and size that were framed are
    kept in the PNG: like=<an earlier sheet> uses them again, so that a subject that grew or moved shows it, and two sheets can be laid over
    each other. clay: in plain grey. alone: hide everything else that shows, so that no wall or floor stands before the camera; lamps and
    the world stay. That is what happens when a subject is given; alone=False keeps its surroundings. Border, pixel shape, compositor and
    video strips are left out of these renders. The scene and its settings are left as they were, also when a render fails. Returns the path."""
    sc, r, vl = bpy.context.scene, bpy.context.scene.render, bpy.context.view_layer; vl.update()
    wrong = [n for n in names if n not in VIEWS]
    if wrong: raise ValueError(f'no view is named {", ".join(wrong)}. There are {", ".join(VIEWS)}')
    alone = bool(subject) if alone is None else alone
    subject = [o for o in (subject or sc.objects) if _shows(o)]; others = [o for o in sc.objects if alone and _shows(o) and o not in subject]
    if like: c, size, low = _framed(like)
    else: lo, hi = _bounds(subject); c, size, low = (lo + hi) / 2, max((hi - lo).length / 2, 1e-4), lo.z
    plain = {'resolution_x': cell, 'resolution_y': cell, 'pixel_aspect_x': 1, 'pixel_aspect_y': 1, 'use_border': False, 'use_compositing': False, 'use_sequencer': False, 'use_multiview': False}
    d = bpy.data.cameras.new('review view'); cam = bpy.data.objects.new('review view', d); grey_clay = _override((.55, .55, .55), False) if clay else None; panels = []
    d.lens, d.sensor_width = 70, 36; away = size * 1.05 / math.sin(d.angle / 2); d.clip_start, d.clip_end = away / 100, away * 100
    with _marker_cameras_off(sc), _kept([(r, k) for k in plain] + [(sc, 'camera'), (vl, 'material_override')] + [(o, 'hide_render') for o in others]):
        try:
            sc.collection.objects.link(cam); sc.camera = cam
            for k, v in plain.items(): setattr(r, k, v)
            for o in others: o.hide_render = True
            if clay: vl.material_override = grey_clay
            for n in names:
                cam.location, cam.rotation_euler = _stand(n, c, low + .02 * size, away); vl.update()
                panels.append(fit(shoot(cell, samples), cell, cell)[..., :3])
        finally:
            sc.camera = None; bpy.data.objects.remove(cam); bpy.data.cameras.remove(d)
            if clay: vl.material_override = None; bpy.data.materials.remove(grey_clay)
    said = {**finding.stamp(), 'views': list(names), 'frame': [round(x, 6) for x in (*c, size, low)]}
    heads = [finding.caption(n, cell) for n in names]; high = max(len(h) for h in heads)       # a long name takes two lines in a narrow panel
    heads = [np.vstack([h, np.full((high - len(h), cell, 3), h[0, 0], h.dtype)]) for h in heads]
    save(np.vstack([np.hstack(heads), np.hstack(panels), finding.caption(said, cell * len(panels))]), path); finding.mark(path, said)
    print(f'Views: {path} ({", ".join(names)})'); return path


def _stand(name, c, ground, away):
    """Where the camera of a named view stands, and its turn."""
    turn, up = (None if a is None else math.radians(a) for a in VIEWS[name])
    if up is None: up = math.asin(max(-1, min(1, (ground - c.z) / away)))
    way = Vector((math.sin(turn) * math.cos(up), -math.cos(turn) * math.cos(up), math.sin(up)))
    return c + way * away, (math.pi / 2 - up, 0, turn)


# ------------------------------------------------------------------ the narrow views: one question each, one picture each

class View(str):
    """The path of a view's picture, with .findings: what the view found wrong (finding.py). Give them to finding.first or review.sheet."""
    def __new__(cls, path, findings=()): v = super().__new__(cls, path); v.findings = list(findings); return v


def _out(path, name):
    if path: return os.path.abspath(path)
    f, path = tempfile.mkstemp(prefix=f'review-{name}-', suffix='.png'); os.close(f); return path


def _write(path, rows, words, findings, check, said=None):
    """Lay the rows (pictures of one width) over each other with the words and the stamp below, save, print what was found."""
    said = said or finding.stamp(); w = rows[0].shape[1]
    save(np.vstack([r[..., :3] for r in rows] + [finding.caption(words, w), finding.caption(said, w)]), path); finding.mark(path, said)
    finding.about(findings, '', check); print(f'{words.split(":")[0]}: {path}'); finding.show(findings, '  ')
    return View(path, findings)


@contextlib.contextmanager
def _on(scene):
    """Work in this scene, which need not be the one the window shows."""
    if scene is None or scene == bpy.context.scene: yield bpy.context.scene
    else:
        with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0]): yield scene


def _lens(sc):
    """A camera that stands and sees as the one of the scene does, without focus blur, so that shapes have edges."""
    cam = _camera(sc)
    if cam is None: raise ValueError('the scene has no camera: this view looks through the one that will take the picture (studio.camera(objects) makes one)')
    bpy.context.view_layer.update(); d = cam.data.copy(); d.name = 'review lens'
    if hasattr(d, 'dof'): d.dof.use_dof = False
    own = bpy.data.objects.new('review lens', d); loc, turn, _ = cam.matrix_world.decompose(); own.location = loc; own.rotation_mode = 'QUATERNION'; own.rotation_quaternion = turn
    return own


@contextlib.contextmanager
def _through(sc):
    """The scene ready to be drawn for its shapes: seen as by its camera, with nothing laid over the picture. Everything is put back."""
    r, vl = sc.render, bpy.context.view_layer
    plain = {'use_compositing': False, 'use_sequencer': False, 'use_multiview': False, 'use_border': False, 'use_motion_blur': False, 'use_freestyle': False}
    with _marker_cameras_off(sc), _kept([(r, k) for k in plain] + [(sc, 'camera'), (vl, 'material_override')] + [(o, k) for o in sc.objects for k in ('hide_render', 'is_holdout')]):
        cam = _lens(sc); made = []
        try:
            for k, v in plain.items(): setattr(r, k, v)
            sc.collection.objects.link(cam); sc.camera = cam; vl.update()
            def paint(colour, emission): made.append(_override(colour, emission)); vl.material_override = made[-1]
            yield cam, paint
        finally:
            sc.camera = None; vl.material_override = None; d = cam.data; bpy.data.objects.remove(cam); bpy.data.cameras.remove(d)
            for m in made: bpy.data.materials.remove(m)


def _shown(sc):
    """What the camera will see in a render of this view layer: not what is switched off, in a collection that is off or left out, or invisible
    to the camera (a card that only blocks light)."""
    def walk(c):
        if c.exclude or c.collection.hide_render: return
        yield from c.collection.objects
        for k in c.children: yield from walk(k)
    there = set(walk(bpy.context.view_layer.layer_collection))
    return [o for o in sc.objects if _shows(o) and o in there and getattr(o, 'visible_camera', True)]


def _alpha(sc, these, width, hold=()):
    """Where `these` are on the frame, as 0 to 1. `hold`: of these, the ones that hide what is behind them and do not count themselves."""
    every = _shown(sc)
    with _kept([(o, k) for o in every for k in ('hide_render', 'is_holdout')]):
        for o in every:
            for k, v in (('hide_render', o not in these), ('is_holdout', o in hold)):
                if getattr(o, k) != v: setattr(o, k, v)
        return shoot(width, 4, True)[..., 3]


def _set_pieces(sc, subject=()):
    """The ground, sweep, walls and sky of the scene: things far larger than what stands in them that run along the bottom or top of the
    frame, or down both sides. It is a rule of thumb; every view that uses it says what it took, and ground= overrules it."""
    shown = _shown(sc); size = {n: max(hi - lo) for n, (lo, hi) in ((n, _box(p)) for n, p in _corners(shown).items())}
    own = [size[o.name_full] for o in subject if o.name_full in size]
    ref = 1.5 * max(own) if own else 3 * float(np.median(list(size.values()))) if size else 0
    big = sorted((o for o in shown if o not in subject and size.get(o.name_full, 0) > ref), key=lambda o: -size[o.name_full])[:12]
    out = []
    if not big: return out
    with _through(sc) as (cam, paint):
        paint((0, 0, 0), True)
        for o in big:
            m = _alpha(sc, [o], 128) > 0.5
            if m[-2].mean() > 0.6 or m[1].mean() > 0.6 or m[:, 1].mean() > 0.6 and m[:, -2].mean() > 0.6: out.append(o)
    return out


def _grow(m, k):
    """The mask, k pixels wider on every side."""
    out = m.copy()
    for axis in (0, 1):
        a = out.copy()
        for d in range(1, k + 1):
            lo = [slice(None)] * 2; hi = [slice(None)] * 2; lo[axis], hi[axis] = slice(d, None), slice(None, -d)
            a[tuple(lo)] |= out[tuple(hi)]; a[tuple(hi)] |= out[tuple(lo)]
        out = a
    return out


def _names(objs, most=6): return ', '.join(sorted(o.name for o in objs)[:most]) + (f' and {len(objs) - most} more' if len(objs) > most else '')


# ---- clay
def _lamps_of(sc): return [o for o in sc.objects if o.type == 'LIGHT' and not o.hide_render]


@contextlib.contextmanager
def _scatter_off(sc):
    """Without what is scattered: instancers of every kind, and objects that share one mesh with at least nine others (build.scatter)."""
    dg = bpy.context.evaluated_depsgraph_get(); parents = {i.parent.original for i in dg.object_instances if i.is_instance}
    mods = [m for o in parents for m in o.modifiers if m.type in ('NODES', 'PARTICLE_SYSTEM')]
    shared = {}
    for o in sc.objects:
        if o.type == 'MESH': shared.setdefault(o.data, []).append(o)
    many = [o for g in shared.values() if len(g) >= 10 for o in g]
    with _kept([(m, 'show_render') for m in mods] + [(o, 'instance_type') for o in parents] + [(o, 'hide_render') for o in many]):
        for m in mods: m.show_render = False
        for o in parents: o.instance_type = 'NONE'
        for o in many: o.hide_render = True
        yield


def _clay(sc, width, samples, scatter=True):
    with contextlib.nullcontext() if scatter else _scatter_off(sc):
        with _through(sc) as (cam, paint):
            paint((0.55, 0.55, 0.55), False)
            a = shoot(width, samples)
            if np.percentile(a[..., :3], 98) < 0.3 and not _lamps_of(sc):      # a toon scene carries its light in its materials
                d = bpy.data.lights.new('review sun', 'SUN'); d.energy = 3.0; sun = bpy.data.objects.new('review sun', d)
                try: sc.collection.objects.link(sun); sun.rotation_euler = (math.radians(50), 0, math.radians(-35)); a = shoot(width, samples)
                finally: bpy.data.objects.remove(sun); bpy.data.lights.remove(d)
    found = [should(f'the clay view is black: its brightest point is {a[..., :3].max():.3f}', 'Nothing lights what the camera sees, so no form can be judged')] if a[..., :3].max() < 0.02 else []
    return a[..., :3], found


def clay(scene=None, path=None, scatter=True, width=1000, samples=24):
    """The shot in plain grey, under the scene's own lamps (a scene without any, as a toon scene, gets a sun for this picture): form,
    density and gaps, without the help of colour. scatter=False takes out what is
    scattered (instances, and objects that share a mesh by the ten or more), to see the ground it stands on. One picture; returns its path."""
    with _on(scene) as sc:
        a, found = _clay(sc, width, samples, scatter)
        return _write(_out(path, 'clay'), [a], 'Clay: form and density' + ('' if scatter else ', the scatter left out'), found, 'review.clay')


# ---- blackout
def _listed(objs): return [objs] if isinstance(objs, bpy.types.Object) else list(objs or ())


def _blackout(sc, width, subject, ground):
    subject = [o for o in _listed(subject) if _shows(o)]
    ground = ground if ground == 'auto' else _listed(ground)
    left = _set_pieces(sc, subject) if ground == 'auto' else ground
    black = [o for o in _shown(sc) if o not in left]; found = []
    with _through(sc) as (cam, paint):
        paint((0, 0, 0), True)
        a = _alpha(sc, black, width)
        seen = _alpha(sc, black, width, hold=[o for o in black if o not in subject]) if subject else None
    if a.max() < 0.5: found.append(should('the blackout view is empty: no shape is in the frame', 'Look at where the camera points, and at what was left out as ground'))
    elif a.mean() > 0.9: found.append(should(f'black covers {a.mean():.0%} of the frame, so no shape reads', 'Leave the ground and the walls grey (ground=), or give the shapes open space behind them'))
    if subject:
        m = seen > 0.5
        if m.sum() < 4: found.append(should(f'nothing of the subject ({_names(subject)}) shows in the frame', 'It is outside the frame or wholly behind something'))
        else:
            ring = _grow(m, max(2, width // 200)) & ~m
            merged = float((a[ring] > 0.5).mean()) if ring.any() else 0.0
            if merged > 0.5: found.append(should(f'the subject merges with what is around it: {merged:.0%} of its outline runs into other black shapes', 'Move it into open space, move the camera, or move what stands behind it'))
    return np.repeat((0.5 * (1 - a))[..., None], 3, 2).astype(np.float32), left, found


def blackout(scene=None, path=None, subject=None, ground='auto', width=1000):
    """Every object black on grey, as the camera sees it: can the shapes be told apart before any light or colour? The ground, sweep and walls
    stay grey (ground='auto' takes them by a rule of thumb and names them on the picture; a list names them; None or [] blacks everything).
    subject: its objects; then it is a finding when most of its outline runs into other shapes. One picture; returns its path."""
    with _on(scene) as sc:
        a, left, found = _blackout(sc, width, subject, ground)
        return _write(_out(path, 'blackout'), [a], 'Blackout: every shape black on grey' + (f'; left grey as the set: {_names(left)}' if left else ''), found, 'review.blackout')


# ---- a twin of the geometry in a scene of its own
def _ids():
    return {x for p in bpy.data.bl_rna.properties if p.type == 'COLLECTION' and p.identifier not in ('window_managers', 'screens', 'workspaces') for x in getattr(bpy.data, p.identifier)
            if x.name != 'Render Result'}


def _discard(before):
    new = _ids() - before
    if new: bpy.data.batch_remove(new)


@contextlib.contextmanager
def _as_rendered():
    """What the window hides but the render shows is shown for a while, and modifiers work as they will in the render, so that what is read
    from the scene is what will be in the picture. Everything is put back."""
    sc, vl = bpy.context.scene, bpy.context.view_layer
    def layers(c): yield c; yield from (x for k in c.children for x in layers(k))
    cols = [c for c in layers(vl.layer_collection) if c.hide_viewport and not c.collection.hide_render]
    data = [c.collection for c in layers(vl.layer_collection) if c.collection.hide_viewport and not c.collection.hide_render]
    objs = [o for o in sc.objects if not o.hide_render and (o.hide_viewport or o.hide_get())]
    mods = [(o, m) for o in sc.objects for m in o.modifiers if m.show_viewport != m.show_render]
    levels = [m for o in sc.objects for m in o.modifiers if m.type in ('SUBSURF', 'MULTIRES') and m.levels != m.render_levels]
    eyes = [o for o in objs if o.hide_get()]
    with _kept([(c, 'hide_viewport') for c in cols + data + objs] + [(m, 'show_viewport') for _, m in mods] + [(m, 'levels') for m in levels if m.type == 'SUBSURF']):
        try:
            for c in cols + data + objs: c.hide_viewport = False
            for o in eyes: o.hide_set(False)
            for _, m in mods: m.show_viewport = m.show_render
            for m in levels:
                if m.type == 'SUBSURF': m.levels = m.render_levels
            vl.update(); yield
        finally:
            for o in eyes: o.hide_set(True)


def _twin(wanted):
    """The geometry of these objects as the render has it, as plain meshes: [(mesh, matrix, name, owner)] and the names of what has no mesh
    to give (hair curves, point clouds, volumes). name: the object the geometry is of; owner: the object of the scene that brings it. Instances
    share their mesh. The meshes are new in bpy.data: the caller discards them. The materials are the scene's own."""
    mine = {o.name_full for o in wanted}; out, missed, shared = [], set(), {}
    for o in wanted:
        if o.mode == 'EDIT': o.update_from_editmode()
    with _as_rendered():
        dg = bpy.context.evaluated_depsgraph_get()
        for i in dg.object_instances:
            ob = i.object; owner = (i.parent if i.is_instance else ob).original; src = ob.original
            if owner.name_full not in mine or not i.is_instance and not i.show_self: continue
            if i.is_instance and owner.instance_type == 'COLLECTION' and src.hide_render: continue
            if ob.type in ('CURVES', 'POINTCLOUD', 'VOLUME'): missed.add(owner.name); continue
            if ob.type not in SEEN: continue
            key = (ob.data.as_pointer(), src.name_full) if i.is_instance else None; me = shared.get(key) if key else None
            if me is None:
                temp = ob.to_mesh(preserve_all_data_layers=True, depsgraph=dg)
                if temp is None: continue
                me = temp.copy(); ob.to_mesh_clear()
                mats = [s.material.original if s.material else None for s in ob.material_slots]
                for k, m in enumerate(mats[:len(me.materials)]): me.materials[k] = m
                for k, m in enumerate(me.materials):
                    if m and m.is_evaluated: me.materials[k] = m.original
                if key: shared[key] = me
            if len(me.polygons): out.append((me, i.matrix_world.copy(), src.name, owner))
    return out, sorted(missed)


def _place(stage, mesh, matrix, name='review twin'):
    o = bpy.data.objects.new(name, mesh); stage.collection.objects.link(o); o.matrix_world = matrix; return o


@contextlib.contextmanager
def _stage(like, width, height, view=None):
    """A scene of its own to draw in, thrown away afterwards with everything made meanwhile, so the scene at work is never touched.
    view=None: colours come out as they are given (Standard view); view='own': the view transform, look and exposure of `like`."""
    before = _ids(); st = bpy.data.scenes.new('review stage')
    try:
        with bpy.context.temp_override(scene=st, view_layer=st.view_layers[0]):
            r = st.render; r.engine = like.render.engine if like.render.engine in ('CYCLES', 'BLENDER_EEVEE') else 'CYCLES'
            r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100; r.film_transparent = True; r.dither_intensity = 0
            if r.engine == 'CYCLES': st.cycles.device, st.cycles.samples, st.cycles.use_denoising = like.cycles.device, 24, False
            if view == 'own':
                for k in ('view_transform', 'look', 'exposure', 'gamma'): setattr(st.view_settings, k, getattr(like.view_settings, k))
                st.display_settings.display_device = like.display_settings.display_device
            else: st.view_settings.view_transform = 'Standard'
            yield st
    finally: _discard(before)


def _draw(stage, samples=None, behind=0.32):
    """Render the stage and lay it over a plain colour. Returns (picture, where something is)."""
    r = stage.render
    with tempfile.TemporaryDirectory() as d:
        r.image_settings.file_format, r.image_settings.color_mode = 'PNG', 'RGBA'; r.filepath = os.path.join(d, 'twin.png')
        if samples:
            if r.engine == 'CYCLES': stage.cycles.samples = samples
            else: stage.eevee.taa_render_samples = samples
        bpy.ops.render.render(write_still=True); a = load(r.filepath)
    al = a[..., 3:]
    return a[..., :3] * al + np.asarray(behind, np.float32) * (1 - al), al[..., 0]


def _linear(v): return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


# ---- colour regions
def _colour(k):
    """The k-th flat colour, far from the ones before it."""
    first = [(.90, .16, .16), (.10, .62, .20), (.12, .35, .92), (.98, .82, .08), (.80, .20, .82), (.05, .78, .82), (.98, .50, .05), (.55, .90, .30), (.45, .25, .08), (.98, .60, .75), (.40, .10, .55), (.04, .35, .32)]
    if k < len(first): return first[k]
    return tuple(round(float(x), 3) for x in colorsys.hsv_to_rgb((k * 0.618034) % 1, 0.45 + 0.5 * (k % 2), 0.95 - 0.35 * (k // 3 % 2)))


def _regions(sc, width, named, by, min_share, legend=None):
    if by not in ('material', 'object', 'collection'): raise ValueError(f'regions are told apart by material, object or collection, not by "{by}"')
    named = {named: min_share} if isinstance(named, str) else dict(named) if isinstance(named, dict) else {n: min_share for n in named or ()}
    r = sc.render; w = width; h = max(1, round(width * r.resolution_y * r.pixel_aspect_y / (r.resolution_x * r.pixel_aspect_x)))
    before = _ids(); keys = []
    try:
        lens = _lens(sc); parts, missed = _twin(_shown(sc))
        def region(me_material, src, owner):
            if by == 'material': return me_material.name if me_material else 'no material'
            if by == 'collection': return owner.users_collection[0].name
            return re.sub(r'\.\d{3,}$', '', src) if src in scattered else src      # a scatter is one region, not one for each copy
        scattered = {o.name_full for o in sc.objects if o.type == 'MESH' and sum(x.data == o.data for x in sc.objects if x.type == 'MESH') >= 10}
        with _stage(sc, w, h) as st:
            st.render.pixel_aspect_x, st.render.pixel_aspect_y = 1, 1; st.render.filter_size = 0.01
            if st.render.engine == 'CYCLES': st.cycles.filter_width = 0.01
            st.collection.objects.link(lens); st.camera = lens; flat, done, own = {}, {}, {}
            for me, M, src, owner in parts:
                mats = own.setdefault(me, list(me.materials))       # as they were, before this mesh is painted for a first region
                names = tuple(region(m, src, owner) for m in mats or [None])
                if (me, names) not in done:
                    twin = me.copy() if any(k[0] == me for k in done) else me
                    for k, n in enumerate(names):
                        if n not in flat: keys.append(n); flat[n] = _override(tuple(float(x) for x in _linear(np.array(_colour(len(keys) - 1)))), True)
                        if k < len(twin.materials): twin.materials[k] = flat[n]
                        else: twin.materials.append(flat[n])
                    done[me, names] = twin
                _place(st, done[me, names], M)
            if len(keys) > 80: raise ValueError(f'{len(keys)} regions are more than flat colours can tell apart: use by="collection" or by="material"')
            pic, al = _draw(st, 1, behind=0.5)
        counts = {n: float(((np.abs(pic - np.array(_colour(k), np.float32)).max(-1) < 0.02) & (al > 0.5)).mean()) for k, n in enumerate(keys)}
    finally: _discard(before)
    found = []
    for n, least in named.items():
        share = counts.get(n, 0.0)
        if share < least: found.append(must(f'the region "{n}" covers {share:.1%} of the frame; the brief names it and it should cover {least:.1%}' if n in counts else f'the region "{n}" is not in the picture: no {by} of that name is seen', 'Bring it into the view, or make it larger'))
    if missed: found.append(note(f'not drawn in the region view, having no mesh: {", ".join(missed)}'))
    rows = []
    for k, n in sorted(enumerate(keys), key=lambda kn: -counts[kn[1]]):
        if counts[n] < 0.0005 and n not in named: continue
        words = finding.caption(f'{n}  {counts[n]:.1%}', (legend or 2 * w) - 40); chip = np.full((len(words), 40, 3), words[0, 0], np.float32); chip[4:-4, 8:32] = _colour(k)
        rows.append(np.hstack([chip, words]))
    return pic, (w, h), rows, counts, found


def regions(scene=None, path=None, named=None, by='material', width=700, min_share=0.005):
    """The picture beside the same shot in one flat colour for each material (by='object' or 'collection' for those), with the share of the
    frame that each covers: which areas does each one really take? named: the regions the brief asks for, as names, or {name: least share
    of the frame}; one that covers less is a must fix. One picture; returns its path."""
    with _on(scene) as sc:
        flat, (w, h), legend, counts, found = _regions(sc, width, named, by, min_share)
        with _marker_cameras_off(sc), _kept([(sc, 'camera'), (sc.render, 'use_multiview'), (sc.render, 'use_border')]):
            sc.camera = _camera(sc) or sc.camera; sc.render.use_multiview = sc.render.use_border = False
            beauty = fit(shoot(w, 32), w, h)[..., :3]
        v = _write(_out(path, 'regions'), [np.hstack([beauty, flat]), *legend], f'Colour regions: by {by}', found, 'review.regions')
        v.shares = counts; return v


# ---- one mask, on its model
def _values(obj, mesh, name, channel):
    """The named mask of this mesh, one number for each corner of each face."""
    loops = np.empty(len(mesh.loops), np.int64); mesh.loops.foreach_get('vertex_index', loops)
    a = mesh.attributes.get(name)
    if a is None or name in obj.vertex_groups:
        g = obj.vertex_groups.get(name)
        if g is None:
            have = [x.name for x in obj.vertex_groups] + [x.name for x in mesh.attributes if not x.name.startswith('.') and x.name not in ('position', 'sharp_face')]
            raise ValueError(f'{obj.name} has no vertex group or attribute called "{name}". It has: {", ".join(have) or "none"}')
        w = np.zeros(len(mesh.vertices))
        for v in mesh.vertices:
            for e in v.groups:
                if e.group == g.index: w[v.index] = e.weight
        return w[loops]
    n = len(a.data)
    if a.data_type in ('FLOAT_COLOR', 'BYTE_COLOR'):
        c = np.empty(n * 4, np.float32); a.data.foreach_get('color', c); c = c.reshape(n, 4)
        v = c[:, 'rgba'.index(channel)] if channel else c[:, :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    elif a.data_type in ('FLOAT', 'INT', 'INT8', 'BOOLEAN'):
        v = np.empty(n, bool if a.data_type == 'BOOLEAN' else np.int32 if a.data_type.startswith('INT') else np.float32); a.data.foreach_get('value', v)
    else: raise ValueError(f'"{name}" holds {a.data_type}, which is no mask: a mask is a number or a colour on each point, face or corner')
    v = np.asarray(v, np.float64)
    if a.domain == 'POINT': return v[loops]
    if a.domain == 'CORNER': return v
    if a.domain == 'FACE': total = np.empty(len(mesh.polygons), np.int64); mesh.polygons.foreach_get('loop_total', total); return np.repeat(v, total)
    raise ValueError(f'"{name}" lies on the edges; a mask lies on points, faces or corners')


def _mask_faults(v, areas, corners, obj, name):
    """Judge a mask by its values on the surface, each triangle by its size, so that a dense patch does not outweigh a large flat one."""
    seen = v[np.unique(corners)]; lo, hi = float(seen.min()), float(seen.max())
    mean = float((np.clip(v, 0, 1)[corners].mean(1) * areas).sum() / max(areas.sum(), 1e-30)); what = f'{obj}: the mask "{name}"'
    found = []
    if hi <= 0.02: found.append(must(f'{what} is all black: its highest value is {hi:.3f}', 'It selects nothing. Look at the points or the rule that fill it'))
    elif lo >= 0.98: found.append(must(f'{what} is all white: its lowest value is {lo:.3f}', 'It selects everything. Look at the points or the rule that fill it'))
    elif hi - lo < 0.05: found.append(should(f'{what} is one even grey, from {lo:.2f} to {hi:.2f}', 'It mixes the same amount everywhere'))
    if lo < -0.001 or hi > 1.001: found.append(should(f'{what} runs from {lo:.2f} to {hi:.2f}, outside 0 to 1', 'A mix takes only 0 to 1, and the view shows it clipped: map the range first'))
    return mean, found


def mask(obj, name, path=None, names=('front', 'side', 'three-quarter', 'top'), cell=400, channel=None, columns=None):
    """One mask alone, in black and white on the model, before it mixes anything: a vertex group, a colour attribute or a named attribute of
    the mesh as the modifiers leave it. A pixel shows the value itself (0 black, 1 white). channel: 'r', 'g', 'b' or 'a' of a colour, else
    its brightness. A mask that is all black or all white is a must fix. One picture with a view from each of `names`; returns its path."""
    if obj.type != 'MESH': raise ValueError(f'{obj.name} is a {obj.type.lower()}: a mask lives on a mesh')
    wrong = [n for n in names if n not in VIEWS]
    if wrong: raise ValueError(f'no view is named {", ".join(wrong)}. There are {", ".join(VIEWS)}')
    sc = bpy.context.scene; before = _ids(); panels = []
    try:
        if obj.mode == 'EDIT': obj.update_from_editmode()
        with _as_rendered():
            ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get()).copy(); ev.to_mesh_clear()
            M = obj.matrix_world.copy()
        if not len(me.polygons): raise ValueError(f'{obj.name} has no faces to show a mask on')
        v = _values(obj, me, name, channel); me.calc_loop_triangles(); n = len(me.loop_triangles)
        corners = np.empty(n * 3, np.int64); me.loop_triangles.foreach_get('loops', corners); corners = corners.reshape(n, 3)
        co = np.array([M @ p.co for p in me.vertices]); tri = np.empty(n * 3, np.int64); me.loop_triangles.foreach_get('vertices', tri); P = co[tri.reshape(n, 3)]
        areas = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2
        mean, found = _mask_faults(np.nan_to_num(v), areas, corners, obj.name, name)
        grey_ = _linear(np.clip(np.nan_to_num(v), 0, 1)); paint = me.color_attributes.new('review mask', 'FLOAT_COLOR', 'CORNER')
        paint.data.foreach_set('color', np.column_stack([grey_, grey_, grey_, np.ones_like(grey_)]).astype(np.float32).ravel()); shown = paint.name
        lo, hi = _box([Vector(p) for p in co]); c, size = (lo + hi) / 2, max((hi - lo).length / 2, 1e-4)
        with _stage(sc, cell, cell) as st:
            m = _override((0, 0, 0), True); a = m.node_tree.nodes.new('ShaderNodeAttribute'); a.attribute_name = shown
            m.node_tree.links.new(a.outputs['Color'], next(x for x in m.node_tree.nodes if x.type == 'EMISSION').inputs[0])
            st.view_layers[0].material_override = m; _place(st, me, M)
            cam = _camera_for(st, size)
            for view in names:
                cam.location, cam.rotation_euler = _stand(view, c, lo.z + .02 * size, cam['away']); bpy.context.view_layer.update()
                panels.append(_draw(st, 8, behind=(0.22, 0.32, 0.50))[0])
    finally: _discard(before)
    columns = columns or len(panels); cells = _headed(panels, names)
    while len(cells) % columns: cells.append(np.zeros_like(cells[0]))
    v_ = _write(_out(path, 'mask'), [np.hstack(cells[i:i + columns]) for i in range(0, len(cells), columns)], f'Mask: "{name}" of {obj.name}, white on {mean:.0%} of its surface', found, 'review.mask')
    v_.share = mean; return v_


def _camera_for(stage, size):
    """A camera of the named views (70 mm, as review.views) that holds a ball of this radius. cam['away']: how far it stands."""
    d = bpy.data.cameras.new('review view'); d.lens, d.sensor_width = 70, 36; away = size * 1.05 / math.sin(d.angle / 2); d.clip_start, d.clip_end = away / 100, away * 100
    cam = bpy.data.objects.new('review view', d); stage.collection.objects.link(cam); stage.camera = cam; cam['away'] = away
    return cam


# ---- the top view with the camera's wedge
def _line(a, p, q, colour, thick):
    """Draw a straight line from p to q, (column, row), on the picture."""
    n = int(max(abs(q[0] - p[0]), abs(q[1] - p[1]), 1)) + 1; h, w = a.shape[:2]
    for x, y in zip(np.linspace(p[0], q[0], n), np.linspace(p[1], q[1], n)):
        x0, y0 = int(x) - thick // 2, int(y) - thick // 2
        if x0 + thick > 0 and y0 + thick > 0 and x0 < w and y0 < h: a[max(y0, 0):y0 + thick, max(x0, 0):x0 + thick] = colour


def _hull(points):
    """The outline round these (x, y) points, in order."""
    P = sorted(set((round(float(x), 6), round(float(y), 6)) for x, y in points))
    def half(seq):
        out = []
        for p in seq:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0: out.pop()
            out.append(p)
        return out[:-1]
    return half(P) + half(P[::-1]) if len(P) > 2 else P


def _top(sc, width, ground):
    from bpy_extras.object_utils import world_to_camera_view
    cam = _camera(sc)
    if cam is None: raise ValueError('the scene has no camera: there is no wedge to draw (studio.camera(objects) makes one)')
    left = _set_pieces(sc) if ground == 'auto' else list(ground or ())
    bpy.context.view_layer.update(); boxes = _corners(_shown(sc)); names = {o.name_full for o in _shown(sc) if o not in left}
    things = {n: p for n, p in boxes.items() if n in names} or boxes
    if not things: raise ValueError('nothing to look at: no visible mesh, curve, text or instance')
    M = cam.matrix_world; eye = M.translation.copy(); every = [p for ps in things.values() for p in ps]
    outside = []
    for n, ps in things.items():
        q = [world_to_camera_view(sc, cam, p) for p in ps]
        ahead = [v for v in q if v.z > 0]
        if not ahead or len(ahead) == len(q) and (all(v.x < 0 for v in q) or all(v.x > 1 for v in q) or all(v.y < 0 for v in q) or all(v.y > 1 for v in q)): outside.append(n)
    frame = [M @ v for v in cam.data.view_frame(scene=sc)]
    if cam.data.type == 'ORTHO':
        way = -(M.to_3x3() @ Vector((0, 0, 1))).normalized(); far = max((p - eye).dot(way) for p in every); wedge = frame + [p + way * far for p in frame]
    else:
        far = max((p - eye).length for p in every); wedge = [eye] + [eye + (p - eye).normalized() * far for p in frame]
    lo, hi = _box(every + [eye]); a_, b_ = _box(every + [eye] + wedge); cx, cy = (a_.x + b_.x) / 2, (a_.y + b_.y) / 2; span = max(b_.x - a_.x, b_.y - a_.y, 1e-3) * 1.08
    r = sc.render; top_z = max(hi.z, max(p.z for ps in boxes.values() for p in ps))
    with _kept([(r, k) for k in ('resolution_x', 'resolution_y', 'pixel_aspect_x', 'pixel_aspect_y')]):
        with _through(sc) as (lens, paint):
            d = lens.data; d.type = 'ORTHO'; d.ortho_scale = span; d.shift_x = d.shift_y = 0
            lens.location = (cx, cy, top_z + span); lens.rotation_quaternion = (1, 0, 0, 0); d.clip_start, d.clip_end = span / 1000, (top_z - lo.z) + span * 10
            r.resolution_x = r.resolution_y = width; r.pixel_aspect_x = r.pixel_aspect_y = 1
            paint((0.55, 0.55, 0.55), False); bpy.context.view_layer.update()
            for o in left:                                    # a ceiling or a sky would hide all of it
                if o.name_full in boxes and _box(boxes[o.name_full])[0].z > max(p.z for p in every): o.hide_render = True
            a = shoot(width, 16)[..., :3].copy()
            if left:                                          # the set darker, so that what stands on it reads
                on = _alpha(sc, [o for o in _shown(sc) if o not in left], width)[..., None]; a *= 0.45 + 0.55 * np.clip(on, 0, 1)
    h, w = a.shape[:2]; px = lambda x, y: (w / 2 + (x - cx) / span * w, h / 2 - (y - cy) / span * h); orange = (1.0, 0.45, 0.0); thick = max(2, w // 250)
    round_ = _hull([(p.x, p.y) for p in wedge])
    for p, q in zip(round_, round_[1:] + round_[:1]): _line(a, px(*p), px(*q), orange, thick)
    e = px(eye.x, eye.y); _line(a, (e[0] - thick * 2, e[1]), (e[0] + thick * 2, e[1]), orange, thick * 4)
    found = [note(f'{len(outside)} of {len(things)} objects stand wholly outside the camera\'s view: {", ".join(sorted(outside)[:6])}{" and more" if len(outside) > 6 else ""}', 'Keep them for their shadows and reflections, or do not spend work on them')] if outside else []
    return a, outside, found


def top_with_camera(scene=None, path=None, width=1000, ground='auto'):
    """The layout from straight above, in clay, with the camera (orange square) and the outline of what it sees: what is built outside it, and
    why? The set (ground='auto' or a list, as in blackout) does not decide the framing. One picture, +Y up; returns its path; .outside names
    the objects that the camera does not see at all."""
    with _on(scene) as sc:
        a, outside, found = _top(sc, width, ground)
        v = _write(_out(path, 'top'), [a], 'Top view: the camera is the orange square, its view the orange outline', found, 'review.top_with_camera')
        v.outside = sorted(outside); return v


# ---- stages, a line-up, three lights: on a stage with lamps of their own
def _lamps(stage, which='soft'):
    """A plain light to judge form and material by, the same each time: 'soft' a broad sun from the front left with a grey sky, 'hard' a
    small sun low from one side, 'back' a sun from behind and above with little else."""
    rig = {'soft': ([(-35, 45, 2.5, 60)], 0.45), 'hard': ([(80, 18, 4.0, 0.5)], 0.04), 'back': ([(150, 35, 5.0, 5), (-30, 20, 0.5, 60)], 0.08)}
    suns, sky = rig[which]; made = []
    w = bpy.data.worlds.new('review sky'); w.use_nodes = True if hasattr(w, 'use_nodes') and not w.use_nodes else w.use_nodes
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (1, 1, 1, 1); bg.inputs[1].default_value = sky; stage.world = w
    for turn, up, strength, soft in suns:
        d = bpy.data.lights.new('review sun', 'SUN'); d.energy, d.angle = strength, math.radians(soft)
        o = bpy.data.objects.new('review sun', d); stage.collection.objects.link(o); o.rotation_euler = (math.radians(90 - up), 0, math.radians(turn)); made.append(o)
    return made


def _extent(parts):
    """(lowest, highest) corner of twin parts, from their points: the box round the box of a tilted thing is larger than the thing."""
    lows, highs, done = [], [], {}
    for me, M, *_ in parts:
        co = done.get(me)
        if co is None: co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = done[me] = co.reshape(-1, 3)
        A = np.array(M, np.float64); P = co @ A[:3, :3].T + A[:3, 3]; lows.append(P.min(0)); highs.append(P.max(0))
    return Vector(np.min(lows, 0)), Vector(np.max(highs, 0))


def _with_children(objs):
    out = []
    for o in [objs] if isinstance(objs, bpy.types.Object) else objs:
        for x in (o, *o.children_recursive):
            if x not in out: out.append(x)
    return out


def _headed(panels, words, width_of=None):
    heads = [finding.caption(w, p.shape[1]) for w, p in zip(words, panels)]; high = max(len(x) for x in heads)
    return [np.vstack([np.vstack([x, np.full((high - len(x), x.shape[1], 3), x[0, 0], x.dtype)]), p]) for x, p in zip(heads, panels)]


def stages(builder, path=None, names=('blocks', 'planes', 'softened', 'finished'), view='three-quarter', cell=400, clay=True):
    """The stages of one model side by side, in one row, from one camera and under one light: did each step add what it should? builder:
    a function that is called with each name and builds that stage (it returns its objects, or None for all it made; what it makes is removed
    again), or a list of object lists that are there already, one for each name. One picture; returns its path."""
    if view not in VIEWS: raise ValueError(f'no view is named {view}. There are {", ".join(VIEWS)}')
    sc = bpy.context.scene; before = _ids(); panels, found = [], []
    try:
        groups = []
        if callable(builder):
            with _kept([(sc, 'camera'), (sc, 'world')]):
                for n in names:
                    had = set(sc.objects); made = builder(n); groups.append(list(made) if made else [o for o in sc.objects if o not in had])
        else:
            groups = [_with_children(g) for g in builder]
            if len(groups) != len(names): raise ValueError(f'{len(groups)} stages and {len(names)} names: give one name to each')
        bpy.context.view_layer.update(); twins = []
        for n, g in zip(names, groups):
            parts, missed = _twin([o for o in g if _shows(o)])
            if not parts: raise ValueError(f'the stage "{n}" has nothing with faces to show')
            twins.append(parts)
        boxes = [_extent(p) for p in twins]; size = max(max((hi - lo).length / 2 for lo, hi in boxes), 1e-4)
        for parts, (lo, hi) in zip(twins, boxes):
            with _stage(sc, cell, cell) as st:
                _lamps(st); cam = _camera_for(st, size)
                if clay: st.view_layers[0].material_override = _override((.55, .55, .55), False)
                for me, M, *_ in parts: _place(st, me, M)
                c = (lo + hi) / 2; cam.location, cam.rotation_euler = _stand(view, c, lo.z + .02 * size, cam['away']); bpy.context.view_layer.update()
                panels.append(_draw(st)[0])
    finally: _discard(before)
    return _write(_out(path, 'stages'), [np.hstack(_headed(panels, names))], f'Stages: {view}, one scale', found, 'review.stages')


def _figure(stage, height=1.75):
    """A plain person for scale: head, body and two legs, this tall, standing at the origin of the stage."""
    bm = bmesh.new()
    def part(radius, z0, z1, x=0.0, r2=None):
        M = Matrix.Translation((x, 0, (z0 + z1) / 2 * height))
        bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=radius * height, radius2=(radius if r2 is None else r2) * height, depth=(z1 - z0) * height, matrix=M)
    part(.035, 0, .47, -.045); part(.035, 0, .47, .045); part(.065, .46, .82, r2=.09); part(.022, .45, .81, -.115); part(.022, .45, .81, .115); part(.028, .80, .87)
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=.075 * height, matrix=Matrix.Translation((0, 0, height * .925)))
    me = bpy.data.meshes.new('review figure'); bm.to_mesh(me); bm.free(); grey_ = bpy.data.materials.new('review figure'); grey_.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.12, .12, .12, 1); me.materials.append(grey_); return me


def _items(objects):
    if isinstance(objects, dict): pairs = list(objects.items())
    else: pairs = [((o if isinstance(o, bpy.types.Object) else o[0]).name, o) for o in objects]
    return [(n, _with_children(o)) for n, o in pairs]


def lineup(objects, path=None, figure=True, clay=False, height=480, widest=2400):
    """Several models on one ground at their real relative size, seen from the front without perspective: do they belong to one world? objects:
    a list of objects (each with its children) or of object lists, or {name: objects}. figure: a person of 1.75 m stands first, for scale.
    One picture, each with its height; returns its path. The scene is not touched."""
    items = _items(objects)
    if not items: raise ValueError('nothing to line up')
    sc = bpy.context.scene; before = _ids(); found = []; panels, words = [], []
    try:
        bpy.context.view_layer.update(); placed = []
        if figure: fm = _figure(None); placed.append(('person, 1.75 m', [(fm, Matrix.Identity(4))]))
        for name, objs in items:
            parts, missed = _twin([o for o in objs if _shows(o)])
            if not parts: raise ValueError(f'"{name}" has nothing with faces to show')
            placed.append((name, [(me, M) for me, M, *_ in parts]))
        boxes = [_extent(p) for _, p in placed]; tall = max(max(hi.z - lo.z for lo, hi in boxes), 1e-4); wide = [max(hi.x - lo.x, tall * .12) * 1.2 for lo, hi in boxes]
        per_m = min(height / (tall * 1.18), widest / sum(wide)); H = height; view_h = H / per_m
        for (name, parts), (lo, hi), w in zip(placed, boxes, wide):
            W = max(130, round(w * per_m))
            with _stage(sc, W, H) as st:
                _lamps(st)
                if clay: st.view_layers[0].material_override = _override((.55, .55, .55), False)
                shift = Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
                for me, M in parts: _place(st, me, shift @ M)
                d = bpy.data.cameras.new('review lineup'); d.type, d.sensor_fit, d.ortho_scale = 'ORTHO', 'VERTICAL', view_h
                far = max((h_ - l_).length for l_, h_ in boxes) * 2 + view_h; d.clip_start, d.clip_end = far / 1000, far * 4
                cam = bpy.data.objects.new('review lineup', d); st.collection.objects.link(cam); st.camera = cam
                cam.location, cam.rotation_euler = (0, -far, view_h * .44), (math.pi / 2, 0, 0); bpy.context.view_layer.update()
                pic = _draw(st)[0]
            ground = min(H - 2, round(H * (0.5 + .44))); pic[ground:ground + 2] = 0.08; panels.append(pic)
            words.append(name if name.startswith('person') else f'{name}, {hi.z - lo.z:.3g} m')
        real = [(n, hi.z - lo.z) for (n, _), (lo, hi) in zip(placed, boxes) if not n.startswith('person')]
        small, big = min(real, key=lambda x: x[1]), max(real, key=lambda x: x[1])
        if big[1] > 20 * max(small[1], 1e-9): found.append(note(f'"{big[0]}" is {big[1] / max(small[1], 1e-9):.0f} times as tall as "{small[0]}"', 'If that is not meant, one of them was made in another unit'))
    finally: _discard(before)
    return _write(_out(path, 'lineup'), [np.hstack(_headed(panels, words))], 'Line-up: one ground, one scale, from the front', found, 'review.lineup')


def _test_bodies(material, size):
    """A ball and an upright trunk, each `size` across and with this material, as (name, mesh, matrix)."""
    out = []
    for name in ('ball', 'trunk'):
        bm = bmesh.new()
        if name == 'ball': bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=size / 2, calc_uvs=True)
        else: bmesh.ops.create_cone(bm, cap_ends=True, segments=64, radius1=size / 4, radius2=size / 4, depth=size, calc_uvs=True)
        for f in bm.faces: f.smooth = len(f.verts) <= 4
        me = bpy.data.meshes.new(f'review {name}'); bm.to_mesh(me); bm.free(); me.materials.append(material); out.append((name, [(me, Matrix.Translation((0, 0, size / 2)))]))
    return out


def three_lights(thing, path=None, cell=400, view='three-quarter', size=1.0):
    """One material under a soft, a hard and a back light, before it is accepted. thing: an object (with its children), or a material, which is
    then shown on a ball and on a trunk `size` metres across. The view transform and exposure are the scene's. A surface that burns out or goes
    black in most of a panel is a should fix. One picture; returns its path."""
    if view not in VIEWS: raise ValueError(f'no view is named {view}. There are {", ".join(VIEWS)}')
    sc = bpy.context.scene; before = _ids(); rows, found = [], []
    try:
        bpy.context.view_layer.update()
        if isinstance(thing, bpy.types.Material): bodies, label = _test_bodies(thing, size), thing.name
        else:
            parts, missed = _twin([o for o in _with_children(thing) if _shows(o)])
            if not parts: raise ValueError(f'{thing.name} has nothing with faces to show')
            bodies, label = [(thing.name, [(me, M) for me, M, *_ in parts])], thing.name
        for body, parts in bodies:
            lo, hi = _extent(parts); c, half = (lo + hi) / 2, max((hi - lo).length / 2, 1e-4); panels = []
            for light in ('soft', 'hard', 'back'):
                with _stage(sc, cell, cell, view='own') as st:
                    _lamps(st, light); cam = _camera_for(st, half)
                    for me, M in parts: _place(st, me, M)
                    cam.location, cam.rotation_euler = _stand(view, c, lo.z + .02 * half, cam['away']); bpy.context.view_layer.update()
                    pic, al = _draw(st)
                on = al > 0.5; px = pic[on].max(-1) if on.any() else np.zeros(1)
                hot, dark = float((px > 0.996).mean()), float((px < 0.012).mean())
                if hot > 0.2: found.append(should(f'{label} burns out under the {light} light: {hot:.0%} of the {body} is at the maximum', 'Lower the base colour, the emission or the exposure'))
                if dark > 0.8 or light == 'soft' and dark > 0.5: found.append(should(f'{label} is black under the {light} light: {dark:.0%} of the {body}', 'A surface with no light in it shows nothing of itself: raise the base colour, or roughen a dark metal'))
                panels.append(pic)
            rows.append(np.hstack(_headed(panels, [f'{body}: {k} light' for k in ('soft', 'hard', 'back')])))
    finally: _discard(before)
    return _write(_out(path, 'lights'), rows, f'Three lights: {label}', found, 'review.three_lights')


def measure(pic, mask=None):
    """Numbers that catch what the eye forgives when it is tired. They are prompts to look, not a score.
    A fault is a finding with its severity; what is in order is plain text."""
    rgb, g, out = pic[..., :3], grey(pic), []
    def say(ok, seen, fix='', how=should): out.append((bool(ok), seen if ok else how(seen, fix)))
    hot, black = float((rgb.max(-1) > 0.996).mean()), float((rgb.max(-1) < 0.012).mean())
    say(hot < 0.02, f'{hot:.1%} of the picture is burnt out to the maximum', 'lower the exposure or the key, unless it is a plain white backdrop')
    if rgb.max() < 0.02: out.append((False, must(f'the picture is black: its brightest point is {rgb.max():.3f}', 'Nothing lights what the camera sees. Look for a lamp behind a wall or with no strength, and for a camera inside something')))
    else: say(black < 0.05, f'{black:.1%} is pure black', 'lift the shadows with fill or world light')
    lo, hi = np.percentile(g, 2), np.percentile(g, 98)
    say(hi - lo > 0.45, f'tones run from {lo:.2f} to {hi:.2f}', 'flat, needs a real dark and a real light')
    mx, mn = rgb.max(-1), rgb.min(-1); sat = np.where(mx > 0.02, (mx - mn) / np.maximum(mx, 1e-4), 0)
    loud = float((sat > 0.85).mean())
    say(loud < 0.25, f'{loud:.0%} is very saturated', 'keep full strength colour for the focal point')
    if mask is not None and mask.any() and mask.min() < 0.5:
        m = mask > 0.5; ys, xs = np.where(m); h, w = m.shape
        room = min(xs.min() / w, 1 - (xs.max() + 1) / w, ys.min() / h, 1 - (ys.max() + 1) / h)
        say(room > 0.02, f'closest edge of the frame is {room:.0%} away', 'the subject touches or leaves the frame')
        area = float(m.mean()); say(0.12 < area < 0.8, f'the subject fills {area:.0%} of the frame', how=note)
        import_ring = np.zeros_like(m); k = max(2, w // 90)
        for dy, dx in ((k, 0), (-k, 0), (0, k), (0, -k)): import_ring |= np.roll(m, (dy, dx), (0, 1))
        outside, inside = import_ring & ~m, m & np.roll(~m, (k, k), (0, 1)) | m & np.roll(~m, (-k, -k), (0, 1))
        if outside.any() and inside.any():
            gap = float(np.abs(rgb[inside].mean(0) - rgb[outside].mean(0)).max())
            say(gap > 0.10, f'the subject differs from what is behind it by {gap:.2f}', 'it melts into the background, so change one of them or add a rim light')
    finding.about([t for ok, t in out if not ok], '', 'review.measure'); return out


def _command():
    args, path = finding.arguments(); out = os.path.abspath((args or ['review.png'])[0]); notes = finding.run(lambda: sheet(out))
    there = finding.saved(path, notes) if path else True; bad = finding.must_fix(notes); sys.stdout.flush()
    if bad or not there: sys.exit(1 if bad else 2)            # as finding.command does: 1 for a must fix (a black picture), 2 for a file that is not there


if __name__ == '__main__': _command()
