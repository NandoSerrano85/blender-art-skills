"""Look at the work the way an art director does. Makes one sheet from the current scene and camera - the picture, the same picture in greys,
the subject as a black shape, plain clay, thumbnail size, and three turns round it - and prints the measurable faults, what to fix first at
the top. The foot of the sheet says which Blender, engine, device and view made it, and the PNG carries the same inside.

    import review; review.sheet('/tmp/review.png', subject=objs)            # inside Blender
    review.sheet('/tmp/review.png', subject=objs, findings=[mesh_check.check(objs), material_check.check(objs)])      # one list, worst first
    review.views('/tmp/before.png', objs)                                   # front, side, three-quarter, top and low, by cameras of its own
    review.views('/tmp/after.png', objs, like='/tmp/before.png')            # the same five cameras again, so the two sheets line up
    blender -b scene.blend -P review.py -- /tmp/review.png --json /tmp/review.json                  # from a terminal
"""
import contextlib, math, os, sys, tempfile
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'review.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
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
        for o, k, v in old: setattr(o, k, v)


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


def sheet(path, subject=None, cell=560, picture=None, turns=True, samples=48, findings=(), json=None):
    """findings: what the checks returned, in any shape; they are put in one order with what is measured here. json: a path to write them
    to, with the stamp. Returns what was measured: [(True or False, text)], a fault being a finding (finding.py). picture: a finished
    render to use. When it carries no stamp of its own, the foot of the sheet says that it speaks of the scene, not of the picture.
    Only the first picture goes through the compositor and the video strips, as the final render does; the others show the model. A stereo
    scene is looked at with one eye. The panels start at the top left; the stamp adds a line or more below them."""
    sc = bpy.context.scene; vl = bpy.context.view_layer; cam = _camera(sc); findings = finding.every(findings)
    if cam is None: raise ValueError('the scene has no camera: the review looks through the one that will take the picture (studio.camera(objects) makes one)')
    subject = [o for o in (subject or sc.objects) if _shows(o)]
    others = [o for o in sc.objects if _shows(o) and o not in subject]
    H = round(cell * sc.render.resolution_y / sc.render.resolution_x)
    grey_clay, black = _override((0.55, 0.55, 0.55), False), _override((0, 0, 0), True); own = vl.material_override
    r = sc.render; after = ('use_compositing', 'use_sequencer')
    with _marker_cameras_off(sc), _kept([(sc, 'camera'), (vl, 'material_override'), (r, 'use_multiview')] + [(r, k) for k in after] + [(o, 'hide_render') for o in others]):
        try:
            sc.camera = cam; r.use_multiview = False; pic = load(picture) if picture else shoot(cell * 2, samples)
            for k in after: setattr(r, k, False)                # they would paint over the clay and the shape
            vl.material_override = grey_clay; clay = shoot(cell, 24)
            vl.material_override = black
            for o in others: o.hide_render = True
            sil = shoot(cell, 8, True)[..., 3]
            vl.material_override = own
            for o in others: o.hide_render = False
            around = _turned(subject, cam, cell, H) if turns else []
        finally:
            vl.update()
            for m in (grey_clay, black): bpy.data.materials.remove(m)
    g = grey(pic); three = lambda a: np.repeat(a, 3, 2)
    panels = [fit(pic, cell, H)[..., :3], three(fit(g[..., None], cell, H)), three(1 - fit(sil[..., None], cell, H) * 0.92), fit(clay, cell, H)[..., :3], _thumbnails(pic, cell, H), *around]
    while len(panels) % 4: panels.append(np.full((H, cell, 3), 0.5, np.float32))
    said = finding.stamp_of([picture]) if picture else finding.stamp()
    save(np.vstack([np.hstack(panels[i:i + 4]) for i in range(0, len(panels), 4)] + [finding.caption(said, 4 * cell)]), path); finding.mark(path, said)
    notes = measure(pic, fit(sil[..., None], *pic.shape[1::-1])[..., 0] if sil.shape != g.shape else sil)
    print(f'Review sheet: {path}\n  top: picture, greys, shape, clay. bottom: thumbnails, then turned 90, 180 and 270 degrees')
    for ok, text in notes: ok and print('  ok     ' + text)
    todo = finding.first(findings, notes)
    if todo: print('Fix first:'); finding.show(todo, '  ')
    if json: finding.write(json, todo, said=said)
    return notes


def _thumbnails(pic, cell, H):
    """The picture at true thumbnail sizes, smaller only when the panel itself is small."""
    thumb = np.full((H, cell, 3), 0.5, np.float32); x = pad = cell // 24; small = min(1, cell / 400)
    for w, step in ((160, 184), (96, 120), (48, 0)):
        w = round(w * small); h = round(w * H / cell); thumb[pad:pad + h, x:x + w] = fit(pic, w, h)[..., :3]; x += round(step * small)
    return thumb


def _turned(subject, cam, cell, H):
    """The same shot with the camera carried 90, 180 and 270 degrees round the subject."""
    P = [o.matrix_world.translation for o in subject]; c = sum(P, P[0] * 0) / len(P); M = cam.matrix_world.copy(); out = []
    with _kept([(cam, k) for k in ('location', 'rotation_euler', 'rotation_quaternion', 'rotation_axis_angle', 'scale')]):       # the numbers themselves: setting matrix_world back would round them
        for a in (90, 180, 270):
            cam.matrix_world = Matrix.Translation(c) @ Matrix.Rotation(math.radians(a), 4, 'Z') @ Matrix.Translation(-c) @ M
            bpy.context.view_layer.update(); out.append(fit(shoot(cell, 24), cell, H)[..., :3])
    return out


def _bounds(subject):
    """(lowest corner, highest corner) in the world, with what the modifiers make and everything an instance brings in."""
    dg = bpy.context.evaluated_depsgraph_get(); mine = {o.name_full for o in subject}; P = []; met = set()
    for i in dg.object_instances:
        owner = (i.parent if i.is_instance else i.object).original.name_full
        if owner in mine and i.object.type in SEEN: P += [i.matrix_world @ Vector(p) for p in i.object.bound_box]; met.add(owner)
    P += [o.matrix_world @ Vector(p) for o in subject if o.name_full not in met and o.type in SEEN for p in o.bound_box]      # hidden in the window, seen in the render
    if not P: raise ValueError('nothing to look at: no visible mesh, curve, text or instance')
    return tuple(Vector(f(p[i] for p in P) for i in range(3)) for f in (min, max))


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
