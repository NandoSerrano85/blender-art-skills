"""Look at the work the way an art director does. Makes one sheet from the current scene and camera - the picture, the same picture in greys,
the subject as a black shape, plain clay, thumbnail size, and three turns round it - and prints the measurable faults, what to fix first at
the top. The foot of the sheet says which Blender, engine, device and view made it, and the PNG carries the same inside.

    import review; review.sheet('/tmp/review.png', subject=objs)            # inside Blender
    review.sheet('/tmp/review.png', subject=objs, findings=[mesh_check.check(objs), material_check.check(objs)])      # one list, worst first
    review.views('/tmp/before.png', objs)                                   # front, side, three-quarter, top and low, by cameras of its own
    review.views('/tmp/after.png', objs, like='/tmp/before.png')            # the same five cameras again, so the two sheets line up
    blender -b scene.blend -P review.py -- /tmp/review.png --json /tmp/review.json                  # from a terminal
"""
import math, os, sys, tempfile
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'review.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Matrix, Vector
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding
from finding import note, should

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
    sc, r = bpy.context.scene, bpy.context.scene.render
    old = (r.resolution_percentage, r.filepath, r.film_transparent, r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth)
    r.resolution_percentage = max(5, min(100, math.ceil(100 * width / r.resolution_x)))
    if transparent is not None: r.film_transparent = transparent
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = 'PNG', 'RGBA', '8'
    s = sc.cycles.samples if r.engine == 'CYCLES' else sc.eevee.taa_render_samples
    if samples:
        if r.engine == 'CYCLES': sc.cycles.samples = min(s, samples)
        else: sc.eevee.taa_render_samples = min(s, samples)
    path = os.path.join(tempfile.mkdtemp(), 'shot.png'); r.filepath = path
    bpy.ops.render.render(write_still=True)
    if r.engine == 'CYCLES': sc.cycles.samples = s
    else: sc.eevee.taa_render_samples = s
    r.resolution_percentage, r.filepath, r.film_transparent, r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = old
    return load(path)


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
    render to use; the stamp then speaks of the scene as it is now, which must be the one that made it."""
    sc = bpy.context.scene; cam = sc.camera; vl = bpy.context.view_layer
    subject = [o for o in (subject or sc.objects) if o.type in {'MESH', 'CURVE', 'FONT'} and not o.hide_render]
    H = round(cell * sc.render.resolution_y / sc.render.resolution_x)
    pic = load(picture) if picture else shoot(cell * 2, samples)
    others = [o for o in sc.objects if o.type in {'MESH', 'CURVE', 'FONT', 'VOLUME'} and o not in subject and not o.hide_render]
    old, look = vl.material_override, (sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure)
    vl.material_override = _override((0.55, 0.55, 0.55), False); clay = shoot(cell, 24)
    vl.material_override = _override((0, 0, 0), True)
    for o in others: o.hide_render = True
    sil = shoot(cell, 8, True)[..., 3]
    vl.material_override = old
    for o in others: o.hide_render = False
    g = grey(pic)
    panels = [fit(pic, cell, H)[..., :3], np.repeat(fit(g[..., None], cell, H), 3, 2), np.repeat(1 - fit(sil[..., None], cell, H) * 0.92, 3, 2), fit(clay, cell, H)[..., :3]]
    thumb = np.full((H, cell, 3), 0.5, np.float32)
    x = pad = cell // 24
    for i, w in enumerate((160, 96, 48)):                   # true sizes, smaller only when the panel itself is small
        w = round(w * min(1, cell / 400)); h = round(w * H / cell); x += (0, round(184 * min(1, cell / 400)), round(120 * min(1, cell / 400)))[i]
        thumb[pad:pad + h, x:x + w] = fit(pic, w, h)[..., :3]
    panels.append(thumb)
    if turns:
        P = [o.matrix_world.translation for o in subject]
        c = sum(P, P[0] * 0) / len(P); M = cam.matrix_world.copy(); mode = cam.rotation_mode
        for a in (90, 180, 270):
            cam.matrix_world = Matrix.Translation(c) @ Matrix.Rotation(math.radians(a), 4, 'Z') @ Matrix.Translation(-c) @ M
            vl.update(); panels.append(fit(shoot(cell, 24), cell, H)[..., :3])
        cam.matrix_world = M; vl.update()
    while len(panels) % 4: panels.append(np.full((H, cell, 3), 0.5, np.float32))
    said = finding.stamp(); save(np.vstack([np.hstack(panels[i:i + 4]) for i in range(0, len(panels), 4)] + [finding.caption(said, 4 * cell)]), path); finding.mark(path, said)
    notes = measure(pic, fit(sil[..., None], *pic.shape[1::-1])[..., 0] if sil.shape != g.shape else sil)
    print(f'Review sheet: {path}\n  top: picture, greys, shape, clay. bottom: thumbnails, then turned 90, 180 and 270 degrees')
    for ok, text in notes: ok and print('  ok     ' + text)
    finding.about([t for ok, t in notes if not ok], '', 'review.measure'); todo = finding.first(findings, notes)
    if todo: print('Fix first:'); finding.show(todo, '  ')
    if json: finding.write(json, todo)
    return notes


def views(path, subject=None, cell=400, names=tuple(VIEWS), like=None, clay=False, samples=24):
    """The subject from the named cameras (VIEWS), side by side, each at the same distance and lens. The place and size that were framed are
    kept in the PNG: like=<an earlier sheet> uses them again, so that a subject that grew or moved shows it, and two sheets can be laid over
    each other. clay: in plain grey. The scene, its camera and its size are left as they were. Returns the path."""
    sc, r, vl = bpy.context.scene, bpy.context.scene.render, bpy.context.view_layer; vl.update()
    subject = [o for o in (subject or sc.objects) if o.type in {'MESH', 'CURVE', 'FONT'} and not o.hide_render]; wrong = [n for n in names if n not in VIEWS]
    if wrong: raise ValueError(f'no view is named {", ".join(wrong)}. There are {", ".join(VIEWS)}')
    if not subject: raise ValueError('nothing to look at: no visible mesh, curve or text')
    if like:
        was = finding.marked(like)
        if not was or 'frame' not in was: raise ValueError(f'{like} does not say what it framed: only a sheet made by review.views does')
        *c, size, low = was['frame']; c = Vector(c)
    else:
        P = [o.matrix_world @ Vector(p) for o in subject for p in o.bound_box]; lo, hi = (Vector(f(p[i] for p in P) for i in range(3)) for f in (min, max))
        c, size, low = (lo + hi) / 2, max((hi - lo).length / 2, 1e-4), lo.z
    d = bpy.data.cameras.new('review view'); cam = bpy.data.objects.new('review view', d); sc.collection.objects.link(cam); d.lens, d.sensor_width = 70, 36
    away = size * 1.05 / math.sin(d.angle / 2); d.clip_start, d.clip_end = away / 100, away * 100
    before = (sc.camera, r.resolution_x, r.resolution_y, vl.material_override); panels = []
    try:
        sc.camera = cam; r.resolution_x = r.resolution_y = cell; m = _override((.55, .55, .55), False) if clay else None
        if clay: vl.material_override = m
        for n in names:
            turn, up = (math.radians(a) if a is not None else None for a in VIEWS[n])
            if up is None: up = math.asin(max(-1, min(1, (low + .02 * size - c.z) / away)))
            way = Vector((math.sin(turn) * math.cos(up), -math.cos(turn) * math.cos(up), math.sin(up))); cam.location = c + way * away
            cam.rotation_euler = (math.pi / 2 - up, 0, turn); vl.update()
            panels.append(np.vstack([finding.caption(n, cell), fit(shoot(cell, samples), cell, cell)[..., :3]]))
    finally:
        sc.camera, r.resolution_x, r.resolution_y, vl.material_override = before; bpy.data.objects.remove(cam); bpy.data.cameras.remove(d)
        if clay: bpy.data.materials.remove(m)
    said = {**finding.stamp(), 'views': list(names), 'frame': [round(x, 6) for x in (*c, size, low)]}
    save(np.vstack([np.hstack(panels), finding.caption(said, cell * len(panels))]), path); finding.mark(path, said)
    print(f'Views: {path} ({", ".join(names)})'); return path


def measure(pic, mask=None):
    """Numbers that catch what the eye forgives when it is tired. They are prompts to look, not a score.
    A fault is a finding with its severity; what is in order is plain text."""
    rgb, g, out = pic[..., :3], grey(pic), []
    def say(ok, seen, fix='', how=should): out.append((bool(ok), seen if ok else how(seen, fix)))
    hot, black = float((rgb.max(-1) > 0.996).mean()), float((rgb.max(-1) < 0.012).mean())
    say(hot < 0.02, f'{hot:.1%} of the picture is burnt out to the maximum', 'lower the exposure or the key, unless it is a plain white backdrop')
    say(black < 0.05, f'{black:.1%} is pure black', 'lift the shadows with fill or world light')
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
    return out


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; json = None
    if '--json' in args: k = args.index('--json'); json = args[k + 1]; del args[k:k + 2]
    sheet(os.path.abspath((args or ['review.png'])[0]), json=json)
