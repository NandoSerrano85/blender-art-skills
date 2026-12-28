"""Look at the work the way an art director does. Makes one sheet from the current scene and camera - the picture, the same picture in greys,
the subject as a black shape, plain clay, thumbnail size, and three turns round it - and prints the measurable faults.

    import review; review.sheet('/tmp/review.png', subject=objs)            # inside Blender
    blender -b scene.blend -P review.py -- /tmp/review.png                  # from a terminal
"""
import math, os, sys, tempfile
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'review.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Matrix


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


def sheet(path, subject=None, cell=560, picture=None, turns=True, samples=48):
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
    save(np.vstack([np.hstack(panels[i:i + 4]) for i in range(0, len(panels), 4)]), path)
    notes = measure(pic, fit(sil[..., None], *pic.shape[1::-1])[..., 0] if sil.shape != g.shape else sil)
    print(f'Review sheet: {path}\n  top: picture, greys, shape, clay. bottom: thumbnails, then turned 90, 180 and 270 degrees')
    for ok, text in notes: print(('  ok     ' if ok else '  LOOK   ') + text)
    return notes


def measure(pic, mask=None):
    """Numbers that catch what the eye forgives when it is tired. They are prompts to look, not a score."""
    rgb, g, out = pic[..., :3], grey(pic), []
    hot, black = float((rgb.max(-1) > 0.996).mean()), float((rgb.max(-1) < 0.012).mean())
    out.append((hot < 0.02, f'{hot:.1%} of the picture is burnt out to the maximum' + ('' if hot < 0.02 else ': lower the exposure or the key, unless it is a plain white backdrop')))
    out.append((black < 0.05, f'{black:.1%} is pure black' + ('' if black < 0.05 else ': lift the shadows with fill or world light')))
    lo, hi = np.percentile(g, 2), np.percentile(g, 98)
    out.append((hi - lo > 0.45, f'tones run from {lo:.2f} to {hi:.2f}' + ('' if hi - lo > 0.45 else ': flat, needs a real dark and a real light')))
    mx, mn = rgb.max(-1), rgb.min(-1); sat = np.where(mx > 0.02, (mx - mn) / np.maximum(mx, 1e-4), 0)
    loud = float((sat > 0.85).mean())
    out.append((loud < 0.25, f'{loud:.0%} is very saturated' + ('' if loud < 0.25 else ': keep full strength colour for the focal point')))
    if mask is not None and mask.any() and mask.min() < 0.5:
        m = mask > 0.5; ys, xs = np.where(m); h, w = m.shape
        room = min(xs.min() / w, 1 - (xs.max() + 1) / w, ys.min() / h, 1 - (ys.max() + 1) / h)
        out.append((room > 0.02, f'closest edge of the frame is {room:.0%} away' + ('' if room > 0.02 else ': the subject touches or leaves the frame')))
        area = float(m.mean()); out.append((0.12 < area < 0.8, f'the subject fills {area:.0%} of the frame'))
        import_ring = np.zeros_like(m); k = max(2, w // 90)
        for dy, dx in ((k, 0), (-k, 0), (0, k), (0, -k)): import_ring |= np.roll(m, (dy, dx), (0, 1))
        outside, inside = import_ring & ~m, m & np.roll(~m, (k, k), (0, 1)) | m & np.roll(~m, (-k, -k), (0, 1))
        if outside.any() and inside.any():
            gap = float(np.abs(rgb[inside].mean(0) - rgb[outside].mean(0)).max())
            out.append((gap > 0.10, f'the subject differs from what is behind it by {gap:.2f}' + ('' if gap > 0.10 else ': it melts into the background, so change one of them or add a rim light')))
    return out


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['review.png']
    sheet(os.path.abspath(args[0]))
