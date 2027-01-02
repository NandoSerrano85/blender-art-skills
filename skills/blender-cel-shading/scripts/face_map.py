"""A face shadow map: the shade on a drawn face under a sun that moves, as shapes an artist chose.

    import toon, face_map
    m = face_map.build(head, path='out/mio_face.png')            # head: a figure.Head. Draws the shapes, makes the UVs, saves one picture
    face_map.toon('skin', '#f6d3c0', m)                          # the material; put it on head.mesh
    toon.light((.5, -.6, .6))                                    # turn the light: the face follows
    face_map.check(m)

The picture holds, for each spot of the face, the angle of the sun at which that spot turns from lit to shade: 0 the sun in front, 1 behind.
It is drawn for a sun on the character's left and read mirrored for one on the right, so the face's UVs are symmetric. The sun is taken
level with the head (its own forward and side, so a head that nods or tilts keeps its shapes); near overhead and underneath, where that
level part has no length, the material passes to one drawn noon shape. Outside the face (back of the head, under the jaw) the mesh's own
normals shade as in toon.toon, with the same colours and the same edge.
Genshin-style face shading is known practice; PrimoToon (GPL-3) was read for the method. No code of it is here.
"""
import json, math, os, re, struct, zlib
import bpy
import numpy as np
from mathutils import Vector
if bpy.app.version < (5, 0): raise RuntimeError(f'face_map.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import toon as _toon
import finding
from finding import must, should

UV = 'face_map'                     # the UV map the picture is placed by
ROUND = math.radians(110)           # half the width of the picture, as an angle round the head
LOW, HIGH = -0.05, 1.05             # its bottom and top, in head heights above the chin
NOON = (0.14, 0.52)                  # level length of the sun's direction: all noon shape at the first (82 degrees up), none of it over the second (59)
GAIN = 32.0                         # the noon picture holds the values -GAIN to GAIN: plus lit and minus shade, larger where the change comes sooner

# ------------------------------------------------------------------ the shapes
# Where they are written. Across (s): 0 the middle line, 1 the middle of the eye, 2 the outline of the face; + is the character's left, where
# the light is. Up (v): 0 chin, 1 mouth, 2 nose, 3 eye, 4 brow, 5 crown. So a shape drawn once sits right on any head with those landmarks.
# A shape: 'edge', a line (v, s) from chin to crown with shade on its far (-s) side; 'light' and 'shade', closed outlines (s, v) put on top;
# 'nose', closed outlines of shade in head heights (across, up from the nose's tip).
ANGLES = (0, 20, 35, 50, 55, 60, 70, 90, 115, 140, 165, 180)


def _round(*points):
    """A closed outline through few points, its corners cut round (Chaikin)."""
    p = np.array(points, float)
    for _ in range(3): p = np.stack([.75 * p + .25 * np.roll(p, -1, 0), .25 * p + .75 * np.roll(p, -1, 0)], 1).reshape(-1, 2)
    return [(float(x), float(y)) for x, y in p]


# the nose's shade, in head heights: (across, up from the tip). It is small on purpose, and build() and check() hold it to its own sizes
_SLIVER = _round((-.016, -.007), (0, -.001), (.016, -.007), (.008, -.015), (-.008, -.015))          # sun in front: under the tip
_WEDGE = [(.002, .002), (-.022, -.012), (-.040, -.027), (-.036, -.034), (-.026, -.035), (-.006, -.019), (.012, -.012), (.014, -.008)]   # a wedge, its point at the tip, down to the far side
_BRIDGE = _round((.002, -.002), (-.04, -.002), (-.125, -.004), (-.125, -.034), (-.04, -.034), (-.004, -.024))          # and on into the far shade
_NOON = _round((-.022, -.004), (-.010, .000), (.010, .000), (.022, -.004), (.012, -.022), (-.012, -.022))
NOSE_MOST, NOSE_LEAST = (.055, .044), (.012, .005)          # (wide, high) of the nose's shade while it stands alone
_LIGHT = _round((-1.58, 2.60), (-1.06, 2.66), (-.56, 2.60), (-.78, 1.94), (-1.06, 1.22), (-1.32, 1.94))  # the one triangle of light, on the far cheek, point down
_LESS = _round((-1.44, 2.56), (-1.08, 2.60), (-.72, 2.56), (-.88, 2.10), (-1.07, 1.66), (-1.26, 2.10))
# the edges, chin to crown; at 4.5, the forehead, each bows round the head. Under a side sun: a drawn profile with three swells, brow (4),
# nose (2.35) and lips with chin (.7), past the eye's inner corner (3.1) between them
SHAPES = [
    dict(nose=[_SLIVER]),
    dict(edge=[(0, -2.6), (2, -1.80), (3, -1.80), (4.5, -1.92), (5, -1.66)], nose=[_SLIVER, _WEDGE]),
    dict(edge=[(0, -2.5), (1, -1.50), (2, -1.64), (3, -1.72), (4.5, -1.76), (5, -1.40)], nose=[_SLIVER, _WEDGE]),
    dict(edge=[(0, -2.4), (.6, -1.30), (1.4, -1.16), (2.6, -1.62), (3.4, -1.62), (4.5, -1.50), (5, -.94)], nose=[_SLIVER, _WEDGE]),
    dict(edge=[(0, -2.4), (.6, -1.10), (1.5, -.86), (3, -.94), (4.5, -1.10), (5, -.72)], nose=[_SLIVER, _WEDGE], light=[_LIGHT]),
    dict(edge=[(0, -2.3), (.3, -1.54), (.9, -.78), (1.4, -.46), (2.15, -.56), (3.1, -.34), (4.1, -.60), (4.5, -.68), (5, -.40)], nose=[_SLIVER, _WEDGE, _BRIDGE], light=[_LIGHT]),
    dict(edge=[(0, -2.1), (.3, -1.36), (.9, -.54), (1.4, -.24), (2.15, -.46), (3.1, -.14), (4.1, -.42), (4.5, -.50), (5, -.22)], nose=[_SLIVER, _WEDGE, _BRIDGE], light=[_LESS]),
    dict(edge=[(0, -.02), (1.6, .03), (2.15, -.18), (3.1, .14), (4.1, -.22), (4.5, -.28), (5, -.02)], nose=[_SLIVER, _WEDGE, _BRIDGE]),
    dict(edge=[(-1.5, 7), (0, 4.5), (.5, 2.2), (1, 1.25), (1.6, .90), (3, .86), (4.3, 1.04), (5, 1.02)]),
    dict(edge=[(-1.5, 8), (0, 5.0), (.5, 2.8), (1, 1.80), (1.6, 1.52), (3, 1.46), (4.3, 1.36), (5, 1.28)]),
    dict(edge=[(-1.5, 9), (0, 5.5), (.5, 3.2), (1, 2.20), (1.6, 1.96), (3, 1.90), (4.3, 1.72), (5, 1.64)]),
    dict(edge=[(0, 9), (5, 9)]),
]
_SOCKET = [(.35, 3.50), (.55, 3.80), (1.0, 3.95), (1.45, 3.84), (1.68, 3.55), (1.35, 3.55), (1.0, 3.66), (.62, 3.52)]  # under the brow, over the eye
_LIP = [(-.34, .84), (0, .88), (.34, .84), (.20, .62), (-.20, .62)]                                           # under the lower lip
NOON_SHAPE = dict(nose=[_NOON], shade=[                          # calm: the socket under the brow, the nose's wedge, under the lip and the chin
    *[_round(*[(k * x, y) for x, y in _SOCKET]) for k in (-1, 1)], _round(*_LIP),
    *[[(k * 2.9, 2.5), (k * 1.75, 1.7), (k * .85, .40), (0, .12), (0, -2), (k * 2.9, -2)] for k in (-1, 1)],
])

# ------------------------------------------------------------------ the head
def _marks(head):
    """(eye_x, eye_z, eye_height, nose_z, mouth_z, brow_z) in head heights, and the half width at a height."""
    F = head.face
    brow = F['eye_z'] + F['eye_height'] / 2 + F['brow_height'] * .42
    return (F['eye_x'], F['eye_z'], F['eye_height'], F['nose_z'], F['mouth_z'], brow), head.w


def _coords(head, x, z):
    """(s, v) of the shapes for points of the head (head units)."""
    (ex, ez, eh, nz, mz, brow), w = _marks(head)
    zs = np.linspace(0, 1, 401); wide = np.maximum(np.array([w(float(t)) for t in zs]), 1e-3)
    wz = np.interp(z, zs, wide); e = np.minimum(ex, .75 * wz); a = np.abs(x)
    s = np.where(a <= e, a / e, 1 + (a - e) / np.maximum(wz - e, 1e-4)) * np.sign(x)
    v = np.interp(z, [-1, 0, mz, nz, ez, brow, 1, 2], [-1.5, 0, 1, 2, 3, 4, 5, 10])
    return s, v


def _middle(head, z):
    """The y of the widest place at a height: in front of it is face."""
    z = max(0.0, min(1.0, z))
    if hasattr(head, '_cut'): return head._mid(z)
    return head.front(z) + min(head.w(z) * 1.05, (head.back(z) - head.front(z)) * .5)


def _ease(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


def _local(head):
    me = head.mesh.data
    co = np.empty(len(me.vertices) * 3, np.float64); me.vertices.foreach_get('co', co)
    return (co.reshape(-1, 3) - np.array(head.at)) / head.size


def _weights(head, P):
    """How much of each point is the map's: 1 on the face, 0 behind the widest place and under the chin, where the normals shade."""
    me = head.mesh.data
    nz = np.array([v.normal.z for v in me.vertices])
    zs = np.linspace(0, 1, 201); mid = np.interp(P[:, 2], zs, [_middle(head, float(t)) for t in zs])
    jaw = _ease((.20 - P[:, 2]) / .06) * _ease((.02 - P[:, 1]) / .06)      # the front under the chin is the map's too: light and shade run out on the jaw line
    under = np.maximum(_ease((nz + .80) / .30), _ease((P[:, 2] - .07) / .08))
    return _ease((mid - P[:, 1]) / .10 + 2 * jaw * _ease((mid - P[:, 1]) / .004 + 1)) * np.maximum(under, jaw)      # (1 at the widest place itself: twins on it agree)


def _symmetric(P, W, size):
    """Share of the face's points with no twin across the middle line."""
    from mathutils import kdtree
    tree = kdtree.KDTree(len(P))
    for i, p in enumerate(P): tree.insert(p, i)
    tree.balance()
    face = [i for i in range(len(P)) if W[i] > 0]
    off = sum(1 for i in face if tree.find((-P[i][0], P[i][1], P[i][2]))[2] > .004)
    return off / max(1, len(face))


def unwrap(head, layer=UV):
    """A UV map for the picture: round the head's upright axis across, height up. Both halves of the face lie mirrored. Returns the weights."""
    me = head.mesh.data
    if head.mesh.mode == 'EDIT': raise ValueError(f'face_map: {head.mesh.name} is in Edit Mode; leave it (bpy.ops.object.mode_set(mode="OBJECT")) and build again')
    at = me.uv_layers.find(layer)
    if at > 1 or (at < 0 and len(me.uv_layers) > 1): raise ValueError(f'face_map: {head.mesh.name} has {len(me.uv_layers)} UV maps, and the picture needs the first or the second '
                                                                    '(an engine shader reads UV or UV2): remove a map')
    P = _local(head); W = _weights(head, P)
    if not (W > .99).any(): raise ValueError(f'face_map: {head.mesh.name} has no face looking to -Y. The head is read in its own space, face toward -Y, as figure.Head builds it')
    off = _symmetric(P, W, head.size)
    if off > .01: raise ValueError(f'face_map: {head.mesh.name} is not the same on both sides ({off:.0%} of its face has no twin), and one picture serves both: '
                                   'make the halves equal (mirror the mesh, or shape keys away from the basis) and try again')
    lay = me.uv_layers.get(layer) or me.uv_layers.new(name=layer, do_init=False)
    co = np.empty(len(me.loops) * 2, np.float32); lay.data.foreach_get('uv', co); co = co.reshape(-1, 2)
    theta = np.arctan2(P[:, 0], -(P[:, 1] - .08))
    for poly in me.polygons:
        vs = list(poly.vertices); loops = list(poly.loop_indices)
        if not (W[vs] > 0).any(): co[loops] = (1.0, 1.0); continue           # a corner of the picture that is never the map's
        side = 1.0 if P[vs, 0].mean() >= 0 else -1.0                           # no face may run round the back from one edge to the other
        turn = np.abs(theta[vs]); over = theta[vs] if (turn < 2.0).all() else side * turn     # in front a face may cross the middle (the cap under the chin)
        co[loops, 0] = .5 + np.clip(over, -ROUND, ROUND) / (2 * ROUND)
        co[loops, 1] = (P[vs, 2] - LOW) / (HIGH - LOW)
    lay.data.foreach_set('uv', co.ravel()); me.update()
    return W


# ------------------------------------------------------------------ pictures
def _raster(head, values, size, layer=UV):
    """Per texel, the vertex values (n, k) under it; texels with no face take their neighbour's."""
    me = head.mesh.data; me.calc_loop_triangles()
    uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[layer].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2) * size - .5
    out = np.zeros((size, size, values.shape[1])); done = np.zeros((size, size), bool)
    for t in me.loop_triangles:
        a, b, c = (uv[i] for i in t.loops)
        x0, y0 = np.floor(np.minimum(np.minimum(a, b), c)).astype(int); x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, size - 1), min(y1, size - 1)
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9 or x1 < x0 or y1 < y0: continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        l0 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
        l1 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d; l2 = 1 - l0 - l1
        inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
        if not inside.any(): continue
        va, vb, vc = (values[i] for i in t.vertices)
        out[gy[inside], gx[inside]] = (l0[inside, None] * va + l1[inside, None] * vb + l2[inside, None] * vc); done[gy[inside], gx[inside]] = True
    while not done.all() and done.any():
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            near, has = np.roll(out, step, axis), np.roll(done, step, axis)
            edge = [slice(None), slice(None)]; edge[axis] = 0 if step == 1 else -1; has[tuple(edge)] = False
            take = has & ~done; out[take] = near[take]; done |= take
    return out


def _inside(poly, x, y):
    n = np.zeros(x.shape, bool)
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        cross = ((y0 > y) != (y1 > y))
        with np.errstate(divide='ignore', invalid='ignore'): at = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
        n ^= cross & (x < at)
    return n


def _smooth_line(points, v):
    """The edge's s at the heights v: a smooth curve through its (v, s) points that never swings past them."""
    pv, ps = np.array([p[0] for p in points], float), np.array([p[1] for p in points], float)
    if len(pv) < 2 or (np.diff(pv) <= 0).any(): raise ValueError(f'face_map: an edge is two or more (v, s) points with v rising, not {list(points)}')
    d = np.diff(ps) / np.diff(pv); m = np.r_[d[0], (d[:-1] + d[1:]) / 2, d[-1]]
    m[1:-1][d[:-1] * d[1:] <= 0] = 0
    k = np.clip(np.searchsorted(pv, v) - 1, 0, len(pv) - 2); h = pv[k + 1] - pv[k]; t = np.clip((v - pv[k]) / h, 0, 1)
    return ((2 * t**3 - 3 * t**2 + 1) * ps[k] + (t**3 - 2 * t**2 + t) * h * m[k] + (-2 * t**3 + 3 * t**2) * ps[k + 1] + (t**3 - t**2) * h * m[k + 1])


def _lit(shape, s, v, x, up):
    unknown = set(shape) - {'edge', 'light', 'shade', 'nose'}
    if unknown: raise ValueError(f'face_map: a shape takes edge, light, shade and nose, not {", ".join(sorted(unknown))}')
    lit = np.ones(s.shape, bool)
    if 'edge' in shape: lit &= s >= _smooth_line(shape['edge'], v)
    for poly in shape.get('shade', ()): lit &= ~_inside(list(poly), s, v)
    for poly in shape.get('light', ()): lit |= _inside(list(poly), s, v)
    for poly in shape.get('nose', ()): lit &= ~_inside(list(poly), x, up)
    return lit


def _distance(mask):
    """How far each texel is from the nearest texel where mask holds, exactly. A mask that holds nowhere gives the picture's diagonal."""
    h, w = mask.shape; far = h + w
    down = np.where(mask, 0, far).astype(np.float64)
    for i in range(1, h): down[i] = np.minimum(down[i], down[i - 1] + 1)
    for i in range(h - 2, -1, -1): down[i] = np.minimum(down[i], down[i + 1] + 1)
    sq = (down ** 2).astype(np.float32); x = np.arange(w, dtype=np.float32); gap = (x[:, None] - x[None, :]) ** 2
    out = np.empty((h, w), np.float32)
    for i in range(0, h, 16): out[i:i + 16] = (sq[i:i + 16, None, :] + gap[None, :, :]).min(axis=2)
    return np.sqrt(out)


def _islands(mask):
    """The connected patches of a mask, each as a list of its runs (row, first, past the last)."""
    edge = np.diff(np.pad(mask.astype(np.int8), ((0, 0), (1, 1))), axis=1)
    (rows, first), (_, last) = np.nonzero(edge == 1), np.nonzero(edge == -1)
    runs = list(zip(rows.tolist(), first.tolist(), last.tolist())); up = list(range(len(runs)))

    def root(i):
        while up[i] != i: up[i] = up[up[i]]; i = up[i]
        return i

    below, here, row = [], [], -2
    for i, (r, a, b) in enumerate(runs):
        if r != row: below, here, row = (here if r == row + 1 else []), [], r
        for j in below:
            if runs[j][1] < b and a < runs[j][2]: up[root(j)] = root(i)
        here.append(i)
    out = {}
    for i, run in enumerate(runs): out.setdefault(root(i), []).append(run)
    return list(out.values())


def _nose_box(x, up):
    """Where the nose's own shade lies: a patch that reaches in here may be smaller than anywhere else."""
    return (np.abs(x) < .08) & (up > -.055) & (up < .012)


def _no_islands(T, least, nose=None):
    """T with no patch of light or of shade under `least` texels at any angle of the sun: such a patch would be a crumb. A patch of light
    goes out all at once when it gets that small, a patch of shade comes in all at once when it has grown that large."""
    T = T.copy(); levels = np.arange(1, 360) / 360             # whole and half degrees: check() looks at whole ones
    for sign, order in ((1, levels), (-1, levels[::-1])):
        for t in order:
            mask = T > t if sign > 0 else T <= t
            for patch in _islands(mask):
                size = sum(b - a for _, a, b in patch)
                small = least / 16 if nose is not None and any(nose[r, a:b].any() for r, a, b in patch) else least
                if size < small:
                    for r, a, b in patch: T[r, a:b] = t - sign * .51 / 360
    return np.clip(T, 0, 1)


def _least(size): return (size / 32) ** 2          # texels: about a twenty-fifth of the face's width each way


def threshold(masks, angles):
    """One value per texel, 0 to 1 (the sun's angle / 180 at which it turns to shade), from lit masks at rising angles. Between two masks a
    texel's value runs with its share of the way from one border to the next."""
    t = [a / 180 for a in angles]
    for a, b, m, n in zip(angles, angles[1:], masks, masks[1:]):
        grew = (n & ~m)
        if grew.mean() > 2e-4: raise ValueError(f'face_map: the lit part must only shrink as the sun goes round, but at {b} degrees {grew.sum()} texels are lit that were in shade at {a}: '
                                                 'such a spot has two answers and one picture cannot say both. Redraw one of the two shapes, or give them in the right order')
    keep = np.logical_and.accumulate(np.array(masks), axis=0)                    # the few stray texels of a drawn mask
    out = np.where(keep[-1], 1.0, 0.0)
    for k in range(len(keep) - 1):
        gone = keep[k] & ~keep[k + 1]
        if not gone.any(): continue
        inner, outer = _distance(keep[k + 1]), _distance(~keep[k])
        d1, d2 = inner[gone], outer[gone]
        share = np.clip((d2 - .5) / np.maximum(d1 + d2 - 1, 1e-6), 0, 1)
        out[gone] = t[k] + (t[k + 1] - t[k]) * share
    return out


def _png(a):
    """The bytes of a PNG, row 0 of `a` at the bottom: 16-bit grey for (h, w) of 16-bit numbers, 8-bit RGB for (h, w, 3) of bytes."""
    h, w = a.shape[:2]; grey = a.ndim == 2; raw = a[::-1].astype('>u2' if grey else 'u1')
    body = b''.join(b'\0' + raw[i].tobytes() for i in range(h))
    chunk = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 16 if grey else 8, 0 if grey else 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(body, 9)) + chunk(b'IEND', b'')


def _readable(image):
    if image.size[0] and not image.has_data:
        try: image.pixels[0]
        except (IndexError, RuntimeError): pass
    if not image.size[0] or not image.size[1] or not len(image.pixels): raise ValueError(f'face_map: the picture {image.name} has no pixels (its file is gone and it is not packed): build it again')


def engine_png(image):
    """The picture for an engine that reads 8 bits a channel (Godot 4 does, of any PNG): the 16 bits of each value split, the high byte in
    red and the low byte in green. A shader puts them together again, value = (r * 65280 + g * 255) / 65535, which linear filtering keeps
    exact. look.write puts this beside the look file."""
    _readable(image); a = np.empty(image.size[0] * image.size[1] * image.channels, np.float32); image.pixels.foreach_get(a)
    v = np.round(np.clip(a.reshape(image.size[1], image.size[0], image.channels)[..., 0], 0, 1) * 65535).astype(np.uint16)
    return _png(np.dstack([v >> 8, v & 255, np.zeros_like(v)]))


# ------------------------------------------------------------------ build
PROPERTY = 'face_map'               # the custom property of the material and of the head's mesh
PICTURE, AXES = 'face_map_picture', 'face_map_axes'      # the material's pointers to both: they hold through renaming and appending


class FaceMap:
    """What build() made: .head, .image (three squares side by side: when a spot turns to shade, the noon shape, how much of it is face),
    .angles, .masks (lit, one for each angle), .values (the picture's numbers, (size, 3 size)), .path."""
    def __init__(self, **kw): self.__dict__.update(kw)


def build(head, shapes=None, angles=ANGLES, size=512, noon=None, path=None, name=None):
    """The picture of a head's face shade.
    shapes: one for each angle, as SHAPES above (they scale with the head's landmarks), or drawn masks of your own in the face's UVs
    (an image, a path or an array with row 0 at the bottom; white is lit). noon: the shape under a sun overhead (NOON_SHAPE).
    angles: degrees of the sun from the front, rising from 0 to 180. path: where to save the 16-bit picture."""
    shapes = SHAPES if shapes is None else list(shapes); noon = NOON_SHAPE if noon is None else noon; angles = tuple(angles)
    if len(shapes) != len(angles): raise ValueError(f'face_map: {len(shapes)} shapes for {len(angles)} angles; give one for each')
    if len(angles) < 2 or angles[0] != 0 or angles[-1] != 180 or any(b <= a for a, b in zip(angles, angles[1:])): raise ValueError(f'face_map: angles rise from 0 (the sun in front) to 180 (behind), not {angles}')
    if not isinstance(size, int) or not 64 <= size <= 2048: raise ValueError(f'face_map: size={size!r} is the side of one square in texels, 64 to 2048')
    had = UV in head.mesh.data.uv_layers; told = []
    weight = unwrap(head)
    try: return _picture(head, shapes, angles, size, noon, path, name, weight, told)
    except Exception:
        if not had: head.mesh.data.uv_layers.remove(head.mesh.data.uv_layers[UV])
        raise


def _picture(head, shapes, angles, size, noon, path, name, weight, told):
    P = _local(head)
    at = _raster(head, np.c_[P[:, 0], P[:, 2], weight], size)
    # x is mirrored exactly, so that a shape and its twin agree to the texel
    x = (at[..., 0] - at[:, ::-1, 0]) / 2; z = (at[..., 1] + at[:, ::-1, 1]) / 2; w = (at[..., 2] + at[:, ::-1, 2]) / 2
    s, v = _coords(head, x, z)

    def mask(given):
        if isinstance(given, dict): return _lit(given, s, v, x, z - head.face['nose_z'])
        if isinstance(given, np.ndarray):
            a = given
            if not told: told.append(print('face_map: a mask given as an array is read with row 0 at the bottom, as Blender keeps pictures (np.flipud an array read from the top)'))
        elif isinstance(given, bpy.types.Image): a = _toon._pixels_of(_toon._data_picture(given, 'face_map'))[..., 0]
        else:                                                       # from disk: read what is there now, and leave no picture behind
            before = set(bpy.data.images); img = _toon._data_picture(given, 'face_map')
            if img.is_dirty: raise ValueError(f'face_map: {img.name} is painted and not saved, and build reads the file on disk: save it (image.save()), or give the image itself (bpy.data.images[{img.name!r}])')
            img.reload()
            a = _toon._pixels_of(img)[..., 0]
            if img not in before: bpy.data.images.remove(img)
        if a.ndim != 2 or a.shape[0] != a.shape[1]: raise ValueError(f'face_map: a drawn mask is square, in the face\'s UVs; this one is {a.shape}')
        pick = (np.arange(size) * a.shape[0] / size).astype(int)
        return a[np.ix_(pick, pick)] > .5

    masks = [mask(g) for g in shapes]; high = mask(noon)
    for m, which in ((masks[0], 'first (sun in front)'), (masks[-1], 'last (sun behind)'), (high, 'noon')):
        odd = (m ^ m[:, ::-1]) & (w > .5)
        if odd.mean() > 2e-3: raise ValueError(f'face_map: the {which} shape is not the same on both sides ({odd.sum()} texels): the picture is mirrored when the sun crosses over, and the face would jump')
    T = _no_islands(threshold(masks, angles), _least(size), _nose_box(x, z - head.face['nose_z']))
    # the noon picture holds an order, crown to chin, and no distance: the small marks arrive at the size they are drawn, and the light comes
    # down the face from the hair as the sun comes down behind
    k = .06 * np.exp(np.clip(z, 0, 1) * 5.8) * (1 + .5 * np.clip(np.abs(s) / 2, 0, 1) ** 2)
    under = np.maximum(k, 1.0 + 7 * np.clip(z, 0, .5) + 2.5 * np.clip(np.abs(s) / 2, 0, 1))      # (spread: one value for a whole patch would switch it at one angle)
    N = np.clip(.5 + np.where(high, k, -under) / (2 * GAIN), 0, 1)
    values = np.hstack([T, N, np.clip(w, 0, 1)])
    name = name or head.mesh.name + ' face map'
    path = path or os.path.join(bpy.app.tempdir, name + '.png')
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'wb') as f: f.write(_png(np.round(np.clip(values, 0, 1) * 65535)))
    old = bpy.data.images.get(name)
    img = bpy.data.images.load(os.path.abspath(path)); img.colorspace_settings.name = 'Non-Color'; img.pack()
    if old: old.user_remap(img); bpy.data.images.remove(old)         # materials made before read the new picture
    img.name = name
    return FaceMap(head=head, image=img, angles=angles, masks=masks, noon=high, values=values, size=size, path=path, points=P)


def head_of(mesh, spare):
    """The figure.Head of a mesh that is already in the file (after it was opened again, say), so that build() and check() can have it.
    spare: a head made now by the same call as the first one (f.Head(name='spare'), with its size, age, place and shape). Its mesh is taken
    away and it holds `mesh` instead."""
    was = spare.mesh
    a, b = (np.empty(len(o.data.vertices) * 3, np.float32) for o in (was, mesh))
    for got, o in ((a, was), (b, mesh)): o.data.vertices.foreach_get('co', got)
    if a.shape != b.shape or np.abs(a - b).max() > 1e-3 * spare.size:
        raise ValueError(f'face_map.head_of: {spare.mesh.name} is not the shape of {mesh.name}: make the spare head by the same call as the first, with its size, age and place')
    data = was.data; bpy.data.objects.remove(was); bpy.data.meshes.remove(data)
    spare.mesh = mesh
    return spare


# ------------------------------------------------------------------ the material
def axes(head, bone=None, name=None, keep=None):
    """The empty that says which way the face looks: X the character's left, -Y forward, Z up. It is parented to the head, or to a bone of an
    armature (bone=(armature, 'head')), and set square to the head as it stands in the rig's rest pose, so it turns, nods and tilts with it.
    An empty of that name that a material already reads is reused (keep= names the material being made again)."""
    name = name or head.mesh.name + ' face axes'
    e = bpy.data.objects.get(name)
    if e and (users := [m.name for m in bpy.data.materials if m.get(AXES) == e and m.name != keep and m.users]):
        on = e.parent_bone if e.parent_type == 'BONE' else None
        if not bone or (e.parent == bone[0] and on == bone[1]): return e                # the same head: its materials share the one empty
        raise ValueError(f'face_map: {name} is in use by {", ".join(users)} {"on the bone " + on if on else "on no bone"}. Give every material of this head the same bone=, '
                         'or an empty of its own (axes_of=face_map.axes(head, bone, name=...))')
    e = e or bpy.data.objects.new(name, None)
    if not e.users_collection: bpy.context.scene.collection.objects.link(e)
    e.empty_display_type = 'ARROWS'; e.empty_display_size = head.size * .6
    e.parent = None; e.parent_type = 'OBJECT'
    rig = bone[0] if bone else None
    if bone and bone[1] not in rig.data.bones: raise ValueError(f'face_map: {rig.name} has no bone {bone[1]!r}')
    posed = [(r, r.data.pose_position) for r in {rig, *(m.object for m in head.mesh.modifiers if m.type == 'ARMATURE')} if r]
    try:
        for r, _ in posed: r.data.pose_position = 'REST'
        bpy.context.view_layer.update()
        want = head.mesh.matrix_world.copy(); want.translation = head.mesh.matrix_world @ (head.at + Vector((0, 0, .5 * head.size)))
        if bone: e.parent, e.parent_type, e.parent_bone = rig, 'BONE', bone[1]
        else: e.parent = head.mesh
        bpy.context.view_layer.update()
        e.matrix_world = want
        bpy.context.view_layer.update()
    finally:
        for r, was in posed: r.data.pose_position = was
        bpy.context.view_layer.update()
    return e


def _column(n, obj, col, sign=1.0):
    """One axis of an empty, read live into a shader (driver paths count columns first)."""
    vec = n.add('CombineXYZ')
    for i in range(3):
        d = vec.inputs[i].driver_add('default_value').driver
        d.type, d.expression = 'SCRIPTED', f'{sign} * v'
        var = d.variables.new(); var.name, var.type = 'v', 'SINGLE_PROP'
        var.targets[0].id, var.targets[0].data_path = obj, f'matrix_world[{col}][{i}]'
    return n.v('NORMALIZE', vec.outputs[0])


def _node_value(face, ax):
    """The hook that toon.toon calls: it takes the value its tones are read from (normal . light) and gives the face's own."""
    def value(n, lit, L):
        left, ahead, up = _column(n, ax, 0), _column(n, ax, 1, -1.0), _column(n, ax, 2)
        lf, ls = n.v('DOT_PRODUCT', L, ahead), n.v('DOT_PRODUCT', L, left)
        level = n.m('SQRT', n.m('ADD', n.m('MULTIPLY', lf, lf), n.m('MULTIPLY', ls, ls)))
        turn = n.m('DIVIDE', n.m('ARCTAN2', n.m('ABSOLUTE', ls), lf), math.pi)
        uv = n.add('SeparateXYZ', {'Vector': n.add('UVMap', uv_map=UV).outputs['UV']})
        u, v = uv.outputs['X'], uv.outputs['Y']; half = .5 / face.size
        u = n.m('MINIMUM', n.m('MAXIMUM', u, half), 1 - half)
        mirrored = n.m('ADD', u, n.m('MULTIPLY', n.m('LESS_THAN', ls, 0.0), n.m('SUBTRACT', 1.0, n.m('MULTIPLY', u, 2.0))))

        def read(square, across):
            co = n.add('CombineXYZ', {'X': n.m('DIVIDE', n.m('ADD', across, float(square)), 3.0), 'Y': v})
            t = n.add('TexImage', {'Vector': co.outputs[0]}, extension='EXTEND'); t.image = face.image
            return n.add('SeparateColor', {'Color': t.outputs['Color']}).outputs[0]

        low = n.m('SUBTRACT', 1.0, n.step(level, sum(NOON) / 2, NOON[1] - NOON[0]))
        # while noon is mixed in, a sun near straight ahead or behind reads both sides: nothing jumps as it crosses over
        across = n.step(n.m('DIVIDE', n.m('ABSOLUTE', ls), n.m('MAXIMUM', level, 1e-6)), .15, .30)
        both = n.m('MULTIPLY', n.m('MINIMUM', n.m('MULTIPLY', low, 30.0), 1.0), n.m('MULTIPLY', n.m('SUBTRACT', 1.0, across), .5))
        here = read(0, mirrored)
        when = n.m('ADD', here, n.m('MULTIPLY', n.m('SUBTRACT', read(0, n.m('SUBTRACT', 1.0, mirrored)), here), both))
        round_ = n.m('MULTIPLY', n.m('SUBTRACT', when, turn), math.pi)
        round_ = n.m('MINIMUM', n.m('MAXIMUM', round_, -1.0), 1.0)     # (unclamped it outweighs the noon shape, and a high sun behind swells the nose shade)
        over = n.m('MULTIPLY', n.m('SUBTRACT', read(1, u), .5), 2 * GAIN)
        mine = n.m('ADD', round_, n.m('MULTIPLY', n.m('SUBTRACT', over, round_), low))
        mine = n.m('MINIMUM', n.m('MAXIMUM', mine, -1.0), 1.0)
        share = read(2, u)
        return n.m('ADD', lit, n.m('MULTIPLY', n.m('SUBTRACT', mine, lit), share))
    return value


def toon(name, color, face, shadow=None, bone=None, axes_of=None, **given):
    """toon.toon for a face with a map: the same colours, edge, paint and light, so that the ears and neck beside it agree.
    face: what build() returned. bone=(armature, bone name) for a rigged head. axes_of: an empty of your own (X the character's left, -Y
    forward). Everything else as toon.toon; normal_map and cast do not go with a map."""
    for k in ('normal_map', 'cast'):
        if given.get(k): raise ValueError(f'face_map.toon: {k}= does not go with a face map, which draws the shade itself')
    held = bpy.data.materials.get(name)
    if held and held.get(PICTURE) not in (None, face.image):
        other = sorted(o.name for o in bpy.data.objects if o.type == 'MESH' and o.data != face.head.mesh.data and any(s.material == held for s in o.material_slots))
        if other: raise ValueError(f'face_map.toon: the material {name} is on {", ".join(other[:3])} and draws the face map of that head. Give this head\'s material a name of its own, e.g. {name + " " + face.head.mesh.name!r}')
    ax = axes_of or axes(face.head, bone, keep=name)
    mat = _toon.toon(name, color, shadow, lit_from=_node_value(face, ax), **given)
    mat[PROPERTY] = json.dumps({'uv': UV, 'size': face.size}); mat[PICTURE] = face.image; mat[AXES] = ax
    me = face.head.mesh
    # for a .glb with custom properties: the axes in glTF coordinates of the node they turn with (the bone's own, or +Y up for the head's mesh)
    bpy.context.view_layer.update()
    on_bone = ax.parent_type == 'BONE' and ax.parent
    frame = ax.parent.matrix_world @ ax.parent.pose.bones[ax.parent_bone].matrix if on_bone else me.matrix_world
    inv = frame.to_3x3().normalized().inverted(); turn = ax.matrix_world.to_3x3().normalized()
    ways = [inv @ turn.col[0], inv @ -turn.col[1]]
    left, forward = [[round(c, 6) + 0.0 for c in (v if on_bone else (v.x, v.z, -v.y))] for v in ways]
    safe = re.sub(r'\W+', '_', face.image.name)
    me[PROPERTY] = json.dumps({'picture_ends': f'.{safe}.png', 'texcoord': me.data.uv_layers.find(UV), 'left': left, 'forward': forward,
                               'noon': list(NOON), 'size': face.size, **({'bone': ax.parent_bone, 'skeleton': ax.parent.name} if on_bone else {})})
    return mat


def _wiring(socket, drivers, given):
    """What feeds a socket, as a value that two trees can be compared by: node kinds, settings, typed-in numbers, pictures and drivers.
    given: {(node name, socket name): a word} for what is the caller's own."""
    node = socket.node
    if (node.name, socket.name) in given: return given[node.name, socket.name]
    out = [node.bl_idname, socket.name]
    for k in ('operation', 'data_type', 'interpolation_type', 'uv_map', 'attribute_name', 'use_clamp', 'clamp', 'extension', 'interpolation', 'projection'):
        if hasattr(node, k): out.append((k, getattr(node, k)))
    if getattr(node, 'image', None): out.append(('image', node.image.name))
    for i, s in enumerate(node.inputs):
        if s.is_linked: out.append((i, _wiring(s.links[0].from_socket, drivers, given)))
        elif (d := drivers.get(f'nodes["{node.name}"].inputs[{i}].default_value')) is not None:
            out.append((i, d.driver.type, d.driver.expression, d.mute, tuple((v.name, v.type, v.targets[0].id.name if v.targets[0].id else None, v.targets[0].data_path) for v in d.driver.variables)))
        elif s.enabled and hasattr(s, 'default_value'):
            v = s.default_value
            out.append((i, tuple(round(x, 5) for x in v) if hasattr(v, '__len__') and not isinstance(v, str) else round(v, 5) if isinstance(v, float) else v))
    return tuple(out)


def _drivers(tree):
    return {d.data_path: d for d in tree.animation_data.drivers} if tree.animation_data else {}


def read(mat, socket):
    """Is `socket`, the value the tones of `mat` read (paint aside), wired as toon() wires it? Returns {'image', 'axes', 'size', 'uv'} or
    None when it is not. look.py asks this, so that a look file never says of a changed material what the kit would have made."""
    try: info = json.loads(mat[PROPERTY]); image, ax = mat[PICTURE], mat[AXES]
    except (KeyError, ValueError, TypeError): return None
    if not image or not ax: return None
    ref = bpy.data.materials.new('face map reference')
    try:
        if hasattr(ref, 'use_nodes') and not ref.use_nodes: ref.use_nodes = True
        n = _toon._N(ref)
        if not socket.node.inputs[0].is_linked: return None
        dot = socket.node.inputs[0].links[0].from_socket                 # normal . light and the light, which look.py reads itself
        if dot.node.bl_idname != 'ShaderNodeVectorMath' or dot.node.operation != 'DOT_PRODUCT' or not dot.node.inputs[1].is_linked: return None
        light = dot.node.inputs[1].links[0].from_socket
        here = {(dot.node.name, dot.name): 'normal . light', (light.node.name, light.name): 'light'}
        probe = n.add('VectorMath', operation='DOT_PRODUCT').outputs['Value']
        lamp = n.add('VectorMath', operation='NORMALIZE').outputs['Vector']
        made = _node_value(FaceMap(image=image, size=info['size']), ax)(n, probe, lamp)
        same = _wiring(socket, _drivers(mat.node_tree), here) == _wiring(made, _drivers(ref.node_tree), {(probe.node.name, probe.name): 'normal . light', (lamp.node.name, lamp.name): 'light'})
    finally: bpy.data.materials.remove(ref)
    return info | {'image': image, 'axes': ax} if same else None


def value(face, sun, paint=0.0):
    """What the material reads, in numpy, for a sun given in the head's axes (left, forward, up): lit where over toon's `at`. Per texel of
    the face, with the share of it that the map has: (value from the map, share)."""
    T, N, W = np.split(face.values, 3, axis=1)
    left, ahead, up = np.array(sun, float) / np.linalg.norm(sun)
    level = math.hypot(left, ahead); turn = math.atan2(abs(left), ahead) / math.pi
    if left < 0: T = T[:, ::-1]
    low = float(1 - _ease((level - NOON[0]) / (NOON[1] - NOON[0])))
    across = float(_ease((abs(left) / max(level, 1e-6)) / .30))
    when = T + (T[:, ::-1] - T) * min(1.0, 30 * low) * (1 - across) * .5
    round_ = (when - turn) * math.pi
    round_ = np.clip(round_, -1, 1)
    return np.clip(round_ + ((N - .5) * 2 * GAIN - round_) * low, -1, 1) + paint, W


# ------------------------------------------------------------------ checks
def _pixels(face):
    img = face.image; _readable(img); a = np.empty(img.size[0] * img.size[1] * img.channels, np.float32); img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], img.channels)[..., 0]


def _of_the_picture(face, N):
    img = face.image
    if not img.colorspace_settings.is_data and img.colorspace_settings.name != 'Linear Rec.709':
        N.append(must(f'{img.name} is read as colour ({img.colorspace_settings.name}), which bends every angle in it', 'image.colorspace_settings.name = "Non-Color"'))
    if not img.is_float:
        N.append(must(f'{img.name} holds 8 bits: the shade moves in visible steps as the sun turns', 'Keep the 16-bit PNG that build() saves; do not save it again from a paint program in 8 bits'))
    S = face.size; p = _pixels(face)
    if p.shape != (S, 3 * S): N.append(must(f'{img.name} is {p.shape[1]} by {p.shape[0]}, not {3 * S} by {S}: it is not the picture of this face map', 'Build it again (face_map.build)')); return
    T, W = p[:, :S], p[:, 2 * S:] > .5; masks = face.masks; right = np.arange(S) >= S // 2
    for a, b, m, n in zip(face.angles, face.angles[1:], masks, masks[1:]):
        two = (n & ~m & W).sum() / max(1, W.sum())
        if two > 2e-3: N.append(must(f'spots lit at {b} degrees are in shade at {a} ({two:.1%} of the face): they have two answers, and the picture holds one',
                                     'The lit part only shrinks: redraw one of the two shapes, or put them in the right order'))
    for a, m in zip(face.angles[1:-1], masks[1:-1]):
        off = (((T > a / 180) != m) & W).sum() / max(1, W.sum())
        if off > .02: N.append(must(f'at {a} degrees the picture differs from the drawn shape on {off:.0%} of the face: shapes swapped, or a picture of other shapes', 'Build it again from the shapes in order'))
    side = [(m[:, right] & W[:, right]).sum() - (m[:, ~right] & W[:, ~right]).sum() for a, m in zip(face.angles, masks) if 30 <= a <= 150]
    if side and sum(side) / (len(side) * max(1, W.sum())) < -.02:
        N.append(must('the shapes are lit on the character\'s right, and they are drawn for a sun on the left: the face is mirrored the wrong way round', 'Flip your drawn masks left to right'))
    for m, which in ((masks[0], 'sun in front'), (masks[-1], 'sun behind'), (face.noon, 'noon')):
        if ((m ^ m[:, ::-1]) & W).sum() > 2e-3 * W.sum(): N.append(must(f'the shape for the {which} is not the same on both sides: the face jumps as the sun crosses over', 'Draw that one mirrored'))


def _where(face):
    """(across, up from the nose's tip) of every texel, in head heights, mirrored exactly."""
    P = _local(face.head); at = _raster(face.head, np.c_[P[:, 0], P[:, 2]], face.size)
    return (at[..., 0] - at[:, ::-1, 0]) / 2, (at[..., 1] + at[:, ::-1, 1]) / 2 - face.head.face['nose_z']


def _of_the_nose(face, N):
    """The nose's shade is a mark, not a shape: while it stands alone, with the sun in front or a little to the side and under the noon shape,
    it is no larger than NOSE_MOST and no smaller than NOSE_LEAST. The eye goes to anything larger first."""
    S = face.size; p = _pixels(face); T = p[:, :S]; x, up = _where(face); box = _nose_box(x, up)
    step = np.abs(np.diff(x, axis=1))[box[:, 1:]].mean(), np.abs(np.diff(up, axis=0))[box[1:]].mean()          # a texel, across and up
    big, little = [], []
    for which, shade in [(f'at {a} degrees', T <= a / 180) for a in (2, 15, 30, 45)] + [('under the noon shape', p[:, S:2 * S] <= .5)]:
        texels = [np.concatenate([np.stack([np.full(b - a, r), np.arange(a, b)]) for r, a, b in patch], axis=1)
                  for patch in _islands(shade) if any(box[r, a:b].any() for r, a, b in patch)]
        alone = [(r, c) for r, c in texels if np.abs(x[r, c]).max() < .08]            # not joined to the shade of the far side
        if not alone: continue
        r, c = np.concatenate(alone, axis=1)
        size = float(np.ptp(x[r, c]) + step[0]), float(np.ptp(up[r, c]) + step[1])
        if size[0] > NOSE_MOST[0] + step[0] or size[1] > NOSE_MOST[1] + step[1]: big.append((which, size))
        elif size[0] < NOSE_LEAST[0] or size[1] < NOSE_LEAST[1]: little.append((which, size))
    for found, word, fix in ((big, 'too large: the eye goes to it before the eyes', f'at most {NOSE_MOST[0]} wide and {NOSE_MOST[1]} high'),
                             (little, 'so small that it reads as dirt', f'at least {NOSE_LEAST[0]} wide and {NOSE_LEAST[1]} high')):
        if found:
            which, (w, h) = found[0]
            N.append(must(f'{which} the nose\'s shade is {word} ({w:.3f} wide and {h:.3f} high, in head heights)', f'Draw it {fix}, as face_map.SHAPES does (nose=)'))


def _crumbs(face, N):
    """Every 5 degrees of the sun, and under the noon shape: no patch of light or of shade stands alone that is smaller than half of what
    build() leaves. A patch that reaches the border of the map goes on in the normals' shade and is none."""
    S = face.size; p = _pixels(face); T, W = p[:, :S], p[:, 2 * S:] > .5; least = _least(S) / 2
    x, up = _where(face); nose = _nose_box(x, up)
    found = []
    for which, mask in [(f'at {a} degrees', T > a / 180) for a in range(5, 180, 5)] + [('under the noon shape', p[:, S:2 * S] > .5)]:
        for kind, m in (('light', mask & W), ('shade', ~mask & W)):
            for patch in _islands(m):
                size = sum(b - a for _, a, b in patch)
                if size >= least: continue
                if size >= least / 8 and any(nose[r, a:b].any() for r, a, b in patch): continue
                if all(W[max(r - 1, 0):r + 2, max(a - 1, 0):b + 1].all() for r, a, b in patch): found.append((which, kind, size))
    if found:
        which, kind, size = min(found, key=lambda f: f[2])
        N.append(must(f'{which} a patch of {kind} of {size} texels stands alone ({len(found)} such in all): a crumb on the face',
                      'Draw the two shapes on either side of it so that it joins the rest, or build the picture again with face_map.build, which takes crumbs out'))


def _of_the_uvs(face, N):
    head = face.head; me = head.mesh.data
    if UV not in me.uv_layers: N.append(must(f'{head.mesh.name} has no UV map {UV!r}: the picture cannot be placed', 'face_map.build(head) makes it')); return
    P = _local(head); W = _weights(head, P)
    if P.shape != face.points.shape or np.abs(P - face.points).max() > .004:
        N.append(must(f'{head.mesh.name} has changed its shape since the picture was built: the shapes no longer sit on its landmarks', 'Build it again (face_map.build)'))
    uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[UV].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    theta = np.arctan2(P[:, 0], -(P[:, 1] - .08))
    loops = [l for poly in me.polygons if (W[list(poly.vertices)] > .5).all() and np.abs(theta[list(poly.vertices)]).max() < 2.0 for l in poly.loop_indices]
    v = [me.loops[l].vertex_index for l in loops]
    laid = np.c_[.5 + np.clip(theta[v], -ROUND, ROUND) / (2 * ROUND), (P[v, 2] - LOW) / (HIGH - LOW)]
    if loops and (np.abs(uv[loops] - laid).max(1) > .01).mean() > .01:
        N.append(must(f'the UVs of {head.mesh.name} are not where face_map.unwrap lays them: the shapes land elsewhere on the face', 'face_map.build(head) lays them out again'))
    at = np.zeros((len(P), 2)); n = np.zeros(len(P))
    for loop, q in zip(me.loops, uv): at[loop.vertex_index] += q; n[loop.vertex_index] += 1
    at /= np.maximum(n, 1)[:, None]
    from mathutils import kdtree
    tree = kdtree.KDTree(len(P))
    for i, p in enumerate(P): tree.insert(p, i)
    tree.balance()
    face_, off = np.flatnonzero((W > .5) & (np.abs(P[:, 0]) > .01)), 0
    for i in face_:
        _, j, d = tree.find((-P[i][0], P[i][1], P[i][2]))
        off += d < .004 and (abs(at[i][0] + at[j][0] - 1) > .005 or abs(at[i][1] - at[j][1]) > .005)
    if off > .01 * max(1, len(face_)): N.append(must(f'the UVs of {head.mesh.name} are not symmetric ({off / len(face_):.0%} of the face): with the sun on the other side the shapes land elsewhere', 'face_map.build(head) lays them out again'))


def _of_the_axes(face, mat, N):
    info = None
    for node in (mat.node_tree.nodes if mat.node_tree else ()):
        if node.bl_idname == 'ShaderNodeMath' and node.operation == 'ADD' and (info := read(mat, node.outputs[0])): break
    if mat not in [s.material for s in face.head.mesh.material_slots]:
        N.append(must(f'{mat.name} is not on {face.head.mesh.name}: the head is drawn without its map', 'Put it in one of the head\'s material slots'))
    if not info: N.append(must(f'{mat.name} does not draw a face map as face_map.toon wires it', 'Make the material again (face_map.toon)')); return
    told = json.loads(face.head.mesh.data.get(PROPERTY, '{}'))
    ends = '.' + re.sub(r'\W+', '_', face.image.name) + '.png'
    if info['size'] != face.size or told and (told.get('size'), told.get('picture_ends')) != (face.size, ends):
        N.append(must(f'{mat.name} or {face.head.mesh.name} still says what an earlier picture was (its size or its name)', 'Call face_map.toon again'))
    if info['image'] != face.image: N.append(must(f'{mat.name} reads {info["image"].name}, not the picture of this face map', 'Make the material again (face_map.toon)'))
    ax, mesh = info['axes'], face.head.mesh
    bpy.context.view_layer.update()
    now = ax.matrix_world
    if ax.parent_type == 'BONE' and ax.parent:             # as it stands in the rest pose
        rig = ax.parent; pb = rig.pose.bones[ax.parent_bone]
        now = rig.matrix_world @ pb.bone.matrix_local @ pb.matrix.inverted() @ rig.matrix_world.inverted() @ now
    have, want = now.to_3x3().normalized(), mesh.matrix_world.to_3x3().normalized()
    worst = max(math.degrees(have.col[i].angle(want.col[i])) for i in range(3))
    if worst > 3: N.append(must(f'the axes {ax.name} stand {worst:.0f} degrees off the head\'s own: the shapes turn the wrong way', 'Make them with face_map.axes(head), X the character\'s left and -Y forward'))
    rigs = [m.object for m in mesh.modifiers if m.type == 'ARMATURE' and m.object]
    if not rigs: return
    if not (ax.parent in rigs and ax.parent_type == 'BONE'):
        N.append(must(f'{mesh.name} is moved by a rig and the axes {ax.name} are on no bone of it: a head that turns keeps its old shade', 'face_map.toon(..., bone=(rig, the head bone))')); return
    weight = {}; P = _local(face.head); W = _weights(face.head, P)
    for v, w in zip(mesh.data.vertices, W):
        if w > .5:
            for g in v.groups: weight[mesh.vertex_groups[g.group].name] = weight.get(mesh.vertex_groups[g.group].name, 0) + g.weight
    if weight and weight.get(ax.parent_bone, 0) < .5 * sum(weight.values()):
        N.append(must(f'the axes follow the bone {ax.parent_bone}, and the face follows {max(weight, key=weight.get)}', 'face_map.toon(..., bone=(rig, the bone that carries the face))'))


def _of_the_border(face, N):
    """Where the map hands over to the normals (along the side of the face), under a level sun from the side the two must mostly agree."""
    head = face.head; S = face.size
    normals = np.array([v.normal for v in head.mesh.data.vertices])
    at = _raster(head, normals, S); at /= np.maximum(np.linalg.norm(at, axis=2, keepdims=True), 1e-9)
    W = np.split(face.values, 3, axis=1)[2]; band = (W > .25) & (W < .75)
    p = _pixels(face).astype(np.float64); held = face.values; face.values = p
    try:
        off = {}
        for a in (45, 90, 135):
            left, ahead = math.sin(math.radians(a)), math.cos(math.radians(a))
            mine, _ = value(face, (left, ahead, 0))
            off[a] = float(((mine > .02) != (at @ np.array([left, -ahead, 0]) > .02))[band].mean())
    finally: face.values = held
    a = max(off, key=off.get)
    if off[a] > .25: N.append(should(f'at the side of the face the map and the normals disagree on {off[a]:.0%} of the border with the sun {a} degrees round: the handover shows as an edge of its own',
                                     'Draw the outline side of the shapes as the skin there turns: lit on the sun\'s side, shade on the other'))


def check(face, mat=None, quiet=False):
    """What is wrong with a face map: the picture, the shapes behind it, the UVs, the border along the jaw and, with mat= the material on the
    head, its wiring and the axes it reads. Findings in the kit's form (finding.done)."""
    N = []
    try: _readable(face.image)
    except ValueError as e: N.append(must(str(e).removeprefix('face_map: '), 'face_map.build(head)')); return finding.done(N, '', 'face_map.check', quiet=quiet)
    _of_the_picture(face, N); _of_the_uvs(face, N)
    if not any(n.severity == 'must fix' for n in N): _crumbs(face, N); _of_the_nose(face, N)
    if not any(n.severity == 'must fix' for n in N): _of_the_border(face, N)
    if mat: _of_the_axes(face, mat, N)
    return finding.done(N, '', 'face_map.check', quiet=quiet)
