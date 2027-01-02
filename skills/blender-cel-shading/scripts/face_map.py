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
import json, math, os, struct, zlib
import bpy
import numpy as np
from mathutils import Vector
if bpy.app.version < (5, 0): raise RuntimeError(f'face_map.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import toon as _toon

UV = 'face_map'                     # the UV map the picture is placed by
ROUND = math.radians(110)           # half the width of the picture, as an angle round the head
LOW, HIGH = -0.05, 1.05             # its bottom and top, in head heights above the chin
NOON = (0.25, 0.60)                 # level length of the sun's direction: all noon shape under the first (75 degrees up), none of it over the second (53)
RANGE = 0.06                        # the noon shape's signed distance saturates this far from its border, in picture widths

# ------------------------------------------------------------------ the shapes
# Where they are written. Across (s): 0 the middle line, 1 the middle of the eye, 2 the outline of the face; + is the character's left, where
# the light is. Up (v): 0 chin, 1 mouth, 2 nose, 3 eye, 4 brow, 5 crown. So a shape drawn once sits right on any head with those landmarks.
# A shape: 'edge', a line (v, s) from chin to crown with shade on its far (-s) side; 'light' and 'shade', closed outlines (s, v) put on top.
ANGLES = (0, 20, 35, 50, 60, 70, 90, 115, 140, 165, 180)


def _e(*sv): return [(v, s) for v, s in zip((0, .5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 5), sv)]


_UNDER = [(-.24, 1.84), (0, 2.04), (.24, 1.84), (0, 1.70)]                       # under the tip, sun in front: small, it stays as long as its side is lit
_TICK = [(0, 2.35), (-.52, 1.78), (0, 1.70)]                                     # it leans to the far side
_WEDGE = [(0, 2.85), (-.58, 1.80), (-.28, 1.68), (0, 1.70)]                      # and climbs the bridge
_LIGHT = [(-.52, 2.56), (-1.52, 2.60), (-.98, 1.74)]                             # the light under the far eye
_LESS = [(-.66, 2.54), (-1.34, 2.56), (-.99, 2.02)]
SHAPES = [
    dict(shade=[_UNDER]),
    dict(edge=_e(-1.25, -1.50, -1.66, -1.72, -1.74, -1.74, -1.68, -1.70, -1.70, -1.60), shade=[_UNDER, _TICK]),
    dict(edge=_e(-.95, -1.10, -1.25, -1.38, -1.50, -1.66, -1.66, -1.55, -1.45, -1.35), shade=[_UNDER, _TICK]),
    dict(edge=_e(-.40, -.52, -.62, -.78, -1.22, -1.56, -1.54, -1.20, -.95, -.85), shade=[_UNDER, _TICK, _WEDGE]),
    dict(edge=_e(-.25, -.34, -.42, -.46, -.46, -.46, -.52, -.68, -.68, -.62), shade=[_UNDER, _TICK, _WEDGE],
         light=[[(-.36, 2.66), (-1.62, 2.66), (-.98, 1.70)]]),
    dict(edge=_e(-.14, -.22, -.28, -.30, -.30, -.32, -.40, -.46, -.46, -.42), shade=[_UNDER, _TICK, _WEDGE], light=[_LIGHT]),
    dict(edge=_e(0, 0, 0, 0, -.12, 0, 0, 0, 0, 0), shade=[_UNDER, _TICK, _WEDGE]),
    dict(edge=_e(.55, .82, .95, 1.00, .98, .90, .80, .90, .95, .85)),
    dict(edge=_e(1.10, 1.38, 1.50, 1.56, 1.55, 1.50, 1.42, 1.50, 1.52, 1.45)),
    dict(edge=_e(1.70, 1.84, 1.90, 1.92, 1.92, 1.90, 1.86, 1.90, 1.92, 1.88)),
    dict(edge=_e(9, 9, 9, 9, 9, 9, 9, 9, 9, 9)),
]
NOON_SHAPE = dict(shade=[
    [(-.36, 1.94), (0, 2.04), (.36, 1.94), (0, 1.52)],                                   # under the nose
    [(-.42, .82), (0, .90), (.42, .82), (0, .52)],                                       # under the lower lip
    *[[(k * .30, 3.50), (k * 1.00, 3.70), (k * 1.75, 3.45), (k * 1.65, 3.85), (k * 1.00, 4.05), (k * .35, 3.85)] for k in (-1, 1)],   # under the brows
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
    under = np.maximum(_ease((nz + .80) / .30), _ease((P[:, 2] - .07) / .08))      # under the chin only: the nose's underside is the map's
    return _ease((mid - P[:, 1]) / .10) * under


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
    me = head.mesh.data; P = _local(head); W = _weights(head, P)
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
        co[loops, 0] = .5 + side * np.minimum(np.abs(theta[vs]), ROUND) / (2 * ROUND)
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
    d = np.diff(ps) / np.diff(pv); m = np.r_[d[0], (d[:-1] + d[1:]) / 2, d[-1]]
    m[1:-1][d[:-1] * d[1:] <= 0] = 0
    k = np.clip(np.searchsorted(pv, v) - 1, 0, len(pv) - 2); h = pv[k + 1] - pv[k]; t = np.clip((v - pv[k]) / h, 0, 1)
    return ((2 * t**3 - 3 * t**2 + 1) * ps[k] + (t**3 - 2 * t**2 + t) * h * m[k] + (-2 * t**3 + 3 * t**2) * ps[k + 1] + (t**3 - t**2) * h * m[k + 1])


def _lit(shape, s, v):
    unknown = set(shape) - {'edge', 'light', 'shade'}
    if unknown: raise ValueError(f'face_map: a shape takes edge, light and shade, not {", ".join(sorted(unknown))}')
    lit = np.ones(s.shape, bool)
    if 'edge' in shape: lit &= s >= _smooth_line(shape['edge'], v)
    for poly in shape.get('shade', ()): lit &= ~_inside(list(poly), s, v)
    for poly in shape.get('light', ()): lit |= _inside(list(poly), s, v)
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


def _signed(mask):
    """Texels to the border of a mask: plus inside, minus outside."""
    return np.where(mask, _distance(~mask) - .5, .5 - _distance(mask))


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


def _png16(path, a):
    """A 16-bit grey PNG, row 0 of `a` at the bottom."""
    h, w = a.shape; raw = np.round(np.clip(a[::-1], 0, 1) * 65535).astype('>u2')
    body = b''.join(b'\0' + raw[i].tobytes() for i in range(h))
    chunk = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    with open(path, 'wb') as f: f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 16, 0, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(body, 9)) + chunk(b'IEND', b''))


# ------------------------------------------------------------------ build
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
    weight = unwrap(head)
    P = _local(head)
    at = _raster(head, np.c_[P[:, 0], P[:, 2], weight], size)
    # x is mirrored exactly, so that a shape and its twin agree to the texel
    x = (at[..., 0] - at[:, ::-1, 0]) / 2; z = (at[..., 1] + at[:, ::-1, 1]) / 2; w = (at[..., 2] + at[:, ::-1, 2]) / 2
    s, v = _coords(head, x, z)

    def mask(given):
        if isinstance(given, dict): return _lit(given, s, v)
        if isinstance(given, np.ndarray): a = given
        else:
            img = _toon._data_picture(given, 'face_map'); a = _toon._pixels_of(img)[..., 0]
        if a.ndim != 2 or a.shape[0] != a.shape[1]: raise ValueError(f'face_map: a drawn mask is square, in the face\'s UVs; this one is {a.shape}')
        pick = (np.arange(size) * a.shape[0] / size).astype(int)
        return a[np.ix_(pick, pick)] > .5

    masks = [mask(g) for g in shapes]; high = mask(noon)
    for m, which in ((masks[0], 'first (sun in front)'), (masks[-1], 'last (sun behind)'), (high, 'noon')):
        odd = (m ^ m[:, ::-1]) & (w > .5)
        if odd.mean() > 2e-3: raise ValueError(f'face_map: the {which} shape is not the same on both sides ({odd.sum()} texels): the picture is mirrored when the sun crosses over, and the face would jump')
    T = threshold(masks, angles)
    N = np.clip(.5 + _signed(high) / (2 * RANGE * size), 0, 1)
    values = np.hstack([T, N, np.clip(w, 0, 1)])
    name = name or head.mesh.name + ' face map'
    path = path or os.path.join(bpy.app.tempdir, name + '.png')
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    _png16(path, values)
    old = bpy.data.images.get(name)
    if old: bpy.data.images.remove(old)
    img = bpy.data.images.load(os.path.abspath(path)); img.name = name; img.colorspace_settings.name = 'Non-Color'; img.pack()
    return FaceMap(head=head, image=img, angles=angles, masks=masks, noon=high, values=values, size=size, path=path)


# ------------------------------------------------------------------ the material
def axes(head, bone=None, name=None):
    """The empty that says which way the face looks: X the character's left, -Y forward, Z up. It is parented to the head, or to a bone of an
    armature (bone=(armature, 'head')), and set square to the head as it stands now, so it turns, nods and tilts with it."""
    name = name or head.mesh.name + ' face axes'
    e = bpy.data.objects.get(name) or bpy.data.objects.new(name, None)
    if not e.users_collection: bpy.context.scene.collection.objects.link(e)
    e.empty_display_type = 'ARROWS'; e.empty_display_size = head.size * .6
    bpy.context.view_layer.update()
    want = head.mesh.matrix_world.copy(); want.translation = head.mesh.matrix_world @ (head.at + Vector((0, 0, .5 * head.size)))
    if bone:
        rig, b = bone
        if b not in rig.data.bones: raise ValueError(f'face_map: {rig.name} has no bone {b!r}')
        e.parent, e.parent_type, e.parent_bone = rig, 'BONE', b
    else: e.parent = head.mesh
    bpy.context.view_layer.update()
    e.matrix_world = want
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

        round_ = n.m('MINIMUM', n.m('MAXIMUM', n.m('MULTIPLY', n.m('SUBTRACT', read(0, mirrored), turn), math.pi), -1.0), 1.0)
        over = n.m('MULTIPLY', n.m('SUBTRACT', read(1, u), .5), 2.0)
        low = n.m('SUBTRACT', 1.0, n.step(level, sum(NOON) / 2, NOON[1] - NOON[0]))
        mine = n.m('ADD', round_, n.m('MULTIPLY', n.m('SUBTRACT', over, round_), low))
        share = read(2, u)
        return n.m('ADD', lit, n.m('MULTIPLY', n.m('SUBTRACT', mine, lit), share))
    return value


def toon(name, color, face, shadow=None, bone=None, axes_of=None, **given):
    """toon.toon for a face with a map: the same colours, edge, paint and light, so that the ears and neck beside it agree.
    face: what build() returned. bone=(armature, bone name) for a rigged head. axes_of: an empty of your own (X the character's left, -Y
    forward). Everything else as toon.toon; normal_map and cast do not go with a map."""
    for k in ('normal_map', 'cast'):
        if given.get(k): raise ValueError(f'face_map.toon: {k}= does not go with a face map, which draws the shade itself')
    ax = axes_of or axes(face.head, bone)
    mat = _toon.toon(name, color, shadow, lit_from=_node_value(face, ax), **given)
    mat['face_map'] = json.dumps({'picture': face.image.name, 'axes': ax.name, 'uv': UV, 'angles': face.angles, 'noon': NOON, 'size': face.size})
    return mat


def value(face, sun, paint=0.0):
    """What the material reads, in numpy, for a sun given in the head's axes (left, forward, up): lit where over toon's `at`. Per texel of
    the face, with the share of it that the map has: (value from the map, share)."""
    T, N, W = np.split(face.values, 3, axis=1)
    left, ahead, up = np.array(sun, float) / np.linalg.norm(sun)
    level = math.hypot(left, ahead); turn = math.atan2(abs(left), ahead) / math.pi
    if left < 0: T = T[:, ::-1]
    round_ = np.clip((T - turn) * math.pi, -1, 1)
    low = 1 - _ease((level - NOON[0]) / (NOON[1] - NOON[0]))
    return round_ + ((N - .5) * 2 - round_) * low + paint, W
