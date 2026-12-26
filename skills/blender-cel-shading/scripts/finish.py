"""The last pass over a rendered still, in plain numpy: soft glow, a wash of light across the frame, a little grain or paper. Keep it subtle:
if you can point at the effect, halve it.

    import finish; finish.apply('in.png', 'out.png', glow=0.25, wash=('#ffd9a0', 0.18, 'top left'), grain=0.012, paper=0.03)
"""
import numpy as np
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'finish.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')


def _load(p):
    i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = 'Non-Color'      # as saved: a 16-bit file is otherwise read as linear light and comes back darker
    w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i)
    return a.reshape(h, w, 4)[::-1].copy()


def _save(a, p):
    h, w = a.shape[:2]; i = bpy.data.images.new('finish', w, h, alpha=True)
    i.pixels.foreach_set(np.clip(a[::-1], 0, 1).astype(np.float32).ravel()); i.filepath_raw, i.file_format = p, 'PNG'; i.save(); bpy.data.images.remove(i)


def blur(a, r):
    """Three box blurs, close to a Gaussian."""
    r = max(1, int(r))
    for _ in range(3):
        for ax in (0, 1):
            p = np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in range(a.ndim)], 'edge'); c = np.cumsum(p, ax, dtype=np.float64)
            n = a.shape[ax]
            a = ((np.take(c, range(2 * r + 1, 2 * r + 1 + n), ax) - np.take(c, range(0, n), ax)) / (2 * r + 1)).astype(np.float32)
    return a


def apply(src, dst, glow=0.0, glow_from=0.75, wash=None, shade=None, vignette=0.0, grain=0.0, paper=0.0, saturation=1.0, contrast=0.0, seed=1):
    """wash=(colour, amount, side) lightens from a side ('top left', 'right', ...); shade is the same but darkens."""
    a = _load(src); rgb, h, w = a[..., :3], *a.shape[:2]
    rnd = np.random.default_rng(seed)
    if glow:
        lum = rgb.max(-1, keepdims=True); bright = rgb * np.clip((lum - glow_from) / (1 - glow_from + 1e-6), 0, 1)
        g = blur(bright, w / 160) * 0.6 + blur(bright, w / 36) * 0.4
        rgb = 1 - (1 - rgb) * (1 - np.clip(g, 0, 1) * glow)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); x, y = x / w, y / h
    for spec, light in ((wash, True), (shade, False)):
        if not spec: continue
        c = np.array([int(spec[0].lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32); s = spec[2]
        parts = [p for k, p in (('left', 1 - x), ('right', x), ('top', 1 - y), ('bottom', y)) if k in s]
        m = np.clip(sum(parts) / len(parts) * 1.35 - 0.35, 0, 1)[..., None] ** 1.5 * spec[1]
        rgb = 1 - (1 - rgb) * (1 - c * m) if light else rgb * (1 - m * (1 - c))
    if vignette:
        d = ((x - 0.5) ** 2 + (y - 0.5) ** 2) * 2; rgb = rgb * (1 - vignette * d[..., None] ** 1.4)
    if contrast: rgb = rgb + contrast * (rgb - 0.5) * 4 * rgb * (1 - rgb)
    if saturation != 1: g = (rgb @ np.array([.2126, .7152, .0722], np.float32))[..., None]; rgb = g + (rgb - g) * saturation
    if paper:
        n = blur(rnd.random((h, w, 1), np.float32), 1) - 0.5; n2 = blur(rnd.random((h, w, 1), np.float32), max(2, w // 700)) - 0.5
        rgb = rgb * (1 + (n / n.std() * 0.9 + n2 / n2.std() * 0.15) * paper * 0.6)
    if grain: rgb = rgb + rnd.normal(0, grain, (h, w, 1)).astype(np.float32) * (1 - np.abs(rgb.mean(-1, keepdims=True) - 0.5))
    a[..., :3] = rgb
    _save(a, dst)
    return dst
