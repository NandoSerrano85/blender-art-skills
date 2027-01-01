"""The ground of an outdoor scene, and what stands on it. Everything is in metres, with +Y away from the usual camera.

    import scene
    g = scene.ground(200, relief=3, backdrop_rise=16, near=(0, -40))        # one surface: fine where the camera stands, rising behind
    scene.scale_figure((2, -30), on=g)                                       # 1.7 m, not rendered: the ruler of the scene
    patch = scene.foreground_patch(camera, g)                                # a dense piece under the lens
    scene.layered_ground([g, patch], [dict(name='soil', color='#6b533a'), dict(name='grass', color='#4e6b2c'), dict(name='rock', color='#77726a')],
                         {'grass': dict(slope=(0, 32), noise=(6, .7)), 'rock': dict(slope=(22, 90))})
    scene.scatter([pine, fir], g, per_m2=.03, slope=(0, 25), patches=(25, .5), keep_clear_of=[(0, 0, 8), path], seen_by=camera)

Nothing here uses an operator, changes the selection or the mode, or moves or deletes anything that was there before."""
import contextlib, math, os, zlib
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
if bpy.app.version < (5, 0): raise RuntimeError(f'scene.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import nodes

PERSON = 1.7
GEOMETRY = ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META')


# ------------------------------------------------------------------ reading surfaces
def _mesh(o, dg=None):
    """(points, triangles, polygon of each triangle, edges) of an object as it renders, in world metres."""
    dg = dg or bpy.context.evaluated_depsgraph_get(); ev = o.evaluated_get(dg); me = ev.to_mesh()
    try:
        co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); M = np.array(o.matrix_world); co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        me.calc_loop_triangles(); t = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('vertices', t); p = np.empty(len(me.loop_triangles), int); me.loop_triangles.foreach_get('polygon_index', p)
        e = np.empty(len(me.edges) * 2, int); me.edges.foreach_get('vertices', e)
    finally: ev.to_mesh_clear()
    return co, t.reshape(-1, 3), p, e.reshape(-1, 2)


class Surface:
    """A ground as it renders, ready to be asked how high it is. Read once: make another after the ground was changed."""
    def __init__(self, obj):
        bpy.context.view_layer.update(); self.obj = obj; self.co, self.tri, self.poly, _ = _mesh(obj)
        if not len(self.tri): raise ValueError(f'{obj.name} has no faces: it cannot be a ground')
        self.tree = BVHTree.FromPolygons(self.co.tolist(), self.tri.tolist())
        T = self.co[self.tri]; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); a = np.linalg.norm(n, axis=1); self.area = a / 2
        n = n / np.maximum(a, 1e-12)[:, None]; self.normal = np.where(n[:, 2:3] < 0, -n, n); self.top = float(self.co[:, 2].max()) + 1.0

    def hit(self, x, y):
        """(point, normal that looks up) straight under or over (x, y), the highest; None off the ground."""
        p, _, i, _ = self.tree.ray_cast(Vector((x, y, self.top)), Vector((0, 0, -1)))
        return None if p is None else (p, Vector(self.normal[i]))

    def height(self, x, y):
        h = self.hit(x, y); return None if h is None else h[0].z


def the_ground(on=None):
    """The ground to work on: the one given, or the only one in the scene that ground() made."""
    if on is not None: return on
    found = [o for o in bpy.context.scene.objects if o.get('environment') == 'ground']
    if len(found) != 1: raise ValueError(f'say which ground: on=... ({len(found)} grounds made by scene.ground in this scene)')
    return found[0]


def height_at(x, y, on=None):
    """How high the ground is at (x, y), to stand a camera or a hero on it."""
    z = Surface(the_ground(on)).height(x, y)
    if z is None: raise ValueError(f'({x}, {y}) is off the ground')
    return z


def _new_mesh(name, verts, faces, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if smooth: me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    return me


def _add(name, verts, faces, collection=None, smooth=True):
    me = _new_mesh(name, verts, faces, smooth); o = bpy.data.objects.new(name, me); (collection or bpy.context.scene.collection).objects.link(o); return o


def _smooth(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


# ------------------------------------------------------------------ the ground
def _axis(lo, hi, at, cell, grow, most):
    """Places along one side: `cell` apart at `at`, farther apart the farther from it, never more than `most`."""
    out = [at]
    for sign, end in ((1, hi), (-1, lo)):
        x = at
        while (end - x) * sign > 1e-9:
            x += sign * min(most, cell + grow * abs(x - at)); out.append(x if (end - x) * sign > cell * .5 else end)
    return np.unique(out)


def _finer(axis, mid, r, side):
    """The places of one side, with cells of r / 8 across a level place."""
    add = mid + np.linspace(-1.4, 1.4, 25) * r; add = add[np.abs(add) < side / 2]
    keep = axis[(axis < add.min() - r / 16) | (axis > add.max() + r / 16)]; ends = axis[[0, -1]]
    return np.unique(np.concatenate([keep, add, ends]))


def ground(size=200.0, relief=None, backdrop_rise=None, near=None, at=(0, 0, 0), cell=None, hill=None, level=(), seed=1, name='ground', collection=None, limit=600000):
    """One continuous surface: the land under the subject and the backdrop behind it. size: metres, or (across, deep). relief: metres from the
    lowest to the highest of the rolling part (1.5 % of the size). backdrop_rise: how far the ground climbs toward the far edge and, farther
    off, the sides (8 % of the size; 0 for a plain that runs to its edge). near: (x, y), where the camera will stand, by default a third of the
    way in from the -Y edge: the ground there is `at`'s height and its cells `cell` wide (a thousandth of the size, at least 5 mm), growing with
    the distance to a fortieth of the size. hill: metres from one hill to the next (a quarter of the size). level: (x, y, radius) places that stay
    flat, for a house or a pond. near and level are counted from `at`. -> object"""
    sx, sy = (size, size) if np.isscalar(size) else size
    if len(at) != 3: raise ValueError(f'at={at}: (x, y, z)')
    level = [tuple(p) for p in level]
    if any(len(p) != 3 or not p[2] > 0 for p in level): raise ValueError(f'level={level}: (x, y, radius), the radius in metres more than 0')
    if not (sx > 0 and sy > 0): raise ValueError(f'size={size}: a ground needs a width and a depth in metres')
    big = max(sx, sy); relief = big * .015 if relief is None else relief; rise = big * .08 if backdrop_rise is None else backdrop_rise; hill = big / 4 if hill is None else hill
    cell = max(.005, big / 1000) if cell is None else cell
    if not (cell > 0 and hill > 0): raise ValueError(f'cell={cell} and hill={hill} are metres, more than 0')
    near = (0.0, -sy * .35) if near is None else near
    if relief < 0 or rise < 0: raise ValueError(f'relief={relief} and backdrop_rise={rise} cannot be less than 0')
    if not (abs(near[0]) <= sx / 2 and abs(near[1]) <= sy / 2): raise ValueError(f'near={tuple(near)} lies off a ground of {sx} by {sy} m')
    X = _axis(-sx / 2, sx / 2, near[0], cell, .03, max(cell, big / 40)); Y = _axis(-sy / 2, sy / 2, near[1], cell, .03, max(cell, big / 40))
    for lx, ly, lr in level:
        if not (abs(lx) + lr <= sx / 2 and abs(ly) + lr <= sy / 2): raise ValueError(f'level=({lx}, {ly}, {lr}) does not lie on a ground of {sx} by {sy} m')
        X = _finer(X, lx, lr, sx); Y = _finer(Y, ly, lr, sy)
    if len(X) * len(Y) > limit: raise ValueError(f'{len(X) * len(Y):,} points is more than the limit of {limit:,}: give a larger cell=')
    x, y = np.meshgrid(X, Y); off = Vector((seed * 11.7, seed * 5.3, seed * 2.9))
    wave = lambda k: np.array([noise.noise(Vector((a / k, b / k, 0)) + off) for a, b in zip(x.ravel().tolist(), y.ravel().tolist())]).reshape(x.shape)
    r = wave(hill) + .35 * wave(hill / 3.1); r = (r - r.min()) / max(1e-9, r.max() - r.min()) * relief
    # the rise: from just behind the middle to the far edge, and in the outer fifth on either side, farther than the camera
    ys = near[1] + (sy / 2 - near[1]) * .45; back = _smooth((y - ys) / max(1e-9, sy / 2 - ys))
    side = _smooth((np.abs(x) - sx * .3) / (sx * .2)) * _smooth((y - near[1]) / max(1e-9, (sy / 2 - near[1]) * .6))
    z = r + rise * np.maximum(back, .7 * side) * (1 + .3 * wave(hill / 1.7))
    z = _level(x, y, z, level)
    i0, j0 = int(np.abs(Y - near[1]).argmin()), int(np.abs(X - near[0]).argmin()); z -= z[i0, j0]
    n, m = len(Y), len(X); V = np.stack([x, y, z], -1).reshape(-1, 3)
    F = [(i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for i in range(n - 1) for j in range(m - 1)]
    o = _add(name, V.tolist(), F, collection); o.location = at; o['environment'] = 'ground'; bpy.context.view_layer.update(); return o


def _level(x, y, z, places):
    """Makes each (x, y, radius) flat, fading out to twice the radius. Places whose flat circles touch share one height."""
    places = [tuple(map(float, p)) for p in places]
    if not places: return z
    group = list(range(len(places)))
    for i, a in enumerate(places):
        for j, b in enumerate(places[:i]):
            if math.hypot(a[0] - b[0], a[1] - b[1]) < a[2] + b[2]: old, new = group[i], group[j]; group = [new if g == old else g for g in group]
    keep = np.ones(z.shape); num = np.zeros(z.shape); den = np.zeros(z.shape)
    for g in set(group):
        w = np.ones(z.shape)
        for (lx, ly, lr), k in zip(places, group):
            if k == g: w = w * _smooth((np.hypot(x - lx, y - ly) - lr) / lr)
        f = 1 - w; target = float((z * f).sum() / max(1e-9, f.sum())); pull = f / (w + 1e-9); keep *= w; num += pull * target; den += pull
    return np.where(den > 0, z * keep + (1 - keep) * num / np.maximum(den, 1e-300), z)


# ------------------------------------------------------------------ the camera's view
def frame_of(camera, scene=None):
    """(corners of the view at one metre in front, in the camera's own space; True for an ortho camera) in the order view_frame gives them."""
    c = camera.data.view_frame(scene=scene or bpy.context.scene); ortho = camera.data.type == 'ORTHO'
    if camera.data.type not in ('PERSP', 'ORTHO'): raise ValueError(f'{camera.name} is a {camera.data.type.lower()} camera: only perspective and orthographic ones are understood')
    return [v if ortho else v / -v.z for v in c], ortho


def ray(camera, u, v, corners=None):
    """(origin, direction) in the world of the ray through the picture at u (0 left to 1 right), v (0 bottom to 1 top)."""
    (c, ortho) = corners or frame_of(camera); tr, br, bl, tl = c; p = bl.lerp(br, u).lerp(tl.lerp(tr, u), v); M = camera.matrix_world
    R = M.to_quaternion()                                      # a scaled camera sees the same picture
    if ortho: return M.translation + R @ Vector((p.x, p.y, 0)), R @ Vector((0, 0, -1))
    return M.translation.copy(), (R @ p).normalized()


def foreground_patch(camera, on=None, reach=None, relief=.02, px=4.0, lift=.004, seed=1, name='patch', collection=None, limit=500000):
    """A dense piece of ground under the lens, laid on the ground where the camera sees it nearest, because a large ground fails close to the lens.
    Its cells are about `px` pixels of the picture as the scene is set now. reach: how far from the camera it goes (four times the nearest ground in
    the picture; all the ground in the picture when the camera looks down at it). px is raised by itself, and said, when the patch would take
    more than `limit` points. relief: metres of small bumps it carries, fading to nothing at its border, so no step shows. lift: metres above the ground.
    Give it the same material as the ground: layered_ground([ground, patch], ...). -> object"""
    on = the_ground(on); S = Surface(on); sc = bpy.context.scene; bpy.context.view_layer.update(); corners = frame_of(camera)
    if corners[1]: raise ValueError('an orthographic camera has no near ground: a finer cell= on the ground does what a patch would')
    eye = camera.matrix_world.translation; P = []
    for u in np.linspace(0, 1, 33):
        for v in np.linspace(0, 1, 33):
            o, d = ray(camera, u, v, corners); p = S.tree.ray_cast(o, d)[0]
            if p is not None: P.append(p)
    if not P: raise ValueError(f'{camera.name} does not see {on.name}: aim it first')
    flat = np.array([(p.x - eye.x, p.y - eye.y) for p in P]); r = np.hypot(*flat.T); r0 = max(.05, float(r.min()) * .85)
    foot = S.hit(eye.x, eye.y); down_in = foot is not None and eye.z > foot[0].z and bool(in_view(camera, [foot[0]], [0.0], corners)[0])      # the ground under the camera is in the picture
    if down_in: r0 = .02
    if reach is None: reach = float(r.max()) if down_in or float(r.max()) <= 3 * (r0 * 4 + 1) else r0 * 4 + 1
    if reach <= r0: raise ValueError(f'reach={reach} ends before the nearest ground in the picture, {r0:.1f} m away')
    _, ahead = ray(camera, .5, .5, corners); mid = math.atan2(ahead.y, ahead.x) if math.hypot(ahead.x, ahead.y) > 1e-3 else math.atan2(flat[:, 1].mean(), flat[:, 0].mean())
    a = (np.arctan2(flat[:, 1], flat[:, 0]) - mid + math.pi) % (2 * math.pi) - math.pi; a = a[(r >= r0) & (r <= reach * 1.05)] if ((r >= r0) & (r <= reach * 1.05)).any() else a
    lo, hi = float(a.min()) - .08, float(a.max()) + .08
    if hi - lo > 5.5 or down_in: lo, hi = -math.pi, math.pi              # looking down at its own feet: all round
    c = corners[0]; per_px = (c[1] - c[2]).length / (sc.render.resolution_x * sc.render.resolution_percentage / 100)      # metres a pixel covers, one metre away
    down = max(0.0, eye.z - float(np.mean([p.z for p in P]))); ref = max(r0, down) if down_in else r0; asked = px
    while True:
        step = px * per_px; na = max(2, math.ceil((hi - lo) / (step * math.hypot(1, down / ref))) + 1); R = [r0]
        while R[-1] < reach and len(R) * na <= limit: R.append(R[-1] + max(.005, step * math.hypot(R[-1], down)))
        if len(R) * na <= limit: break
        if px > 1000: raise ValueError(f'the patch would take more than {limit:,} points: a shorter reach=, or a larger limit=')
        px *= 1.2
    if px != asked: print(f'{name}: cells of {px:.1f} pixels in place of {asked:g}, to stay within {limit:,} points')
    R = np.array(R); R[-1] = reach; A = np.linspace(lo, hi, na) + mid; off = Vector((seed * 3.7, seed * 9.1, 0))
    V, known, nz, gz, soft = [], np.full((len(R), na), -1), [], [], []
    for i, rr in enumerate(R.tolist()):
        for j, t in enumerate(A.tolist()):
            x, y = eye.x + rr * math.cos(t), eye.y + rr * math.sin(t); h = S.hit(x, y)
            if h is None: continue
            fade = min(1.0, (reach - rr) / (.25 * (reach - r0)), 1.0 if down_in else (rr - r0) / (.1 * (reach - r0)))
            if hi - lo < 6.2: fade = min(fade, min(j, na - 1 - j) / max(1.0, .08 * na))
            soft.append(max(0.0, fade)); bump = (noise.noise(Vector((x / .35, y / .35, 0)) + off) + .5 * noise.noise(Vector((x / .09, y / .09, 0)) - off)) / 1.5 + .5
            known[i, j] = len(V); V.append((x, y, h[0].z + lift + relief * max(0.0, fade) * min(1.0, max(0.0, bump)))); nz.append(h[1].z); gz.append(h[0].z)
    k = known; F = [(k[i, j], k[i + 1, j], k[i + 1, j + 1], k[i, j + 1]) for i in range(len(R) - 1) for j in range(na - 1) if min(k[i, j], k[i + 1, j], k[i + 1, j + 1], k[i, j + 1]) >= 0]
    if not F: raise ValueError(f'no part of {on.name} lies between {r0:.1f} and {reach:.1f} m from {camera.name}')
    o = _add(name, V, [tuple(int(q) for q in f) for f in F], collection); o['environment'] = 'patch'; o['ground'] = on
    for key, val in (('ground_nz', nz), ('ground_z', gz), ('patch_fade', soft)): o.data.attributes.new(key, 'FLOAT', 'POINT').data.foreach_set('value', np.array(val, np.float32))
    for m in on.data.materials: o.data.materials.append(m)
    return o


# ------------------------------------------------------------------ layers
RULES = {'slope', 'height', 'noise', 'paint', 'fade'}


def _band(x, band, fade):
    lo, hi = (None, band) if np.isscalar(band) else band; w = np.ones(len(x))
    if lo is not None and lo > 0: w *= _smooth((x - lo) / fade + .5)
    if hi is not None: w *= _smooth((hi - x) / fade + .5)
    return w


def layer_weights(o, rules, seed=1):
    """How much of one layer each point of `o` wears, 0 to 1, from the shape of the ground itself, never from a bumped or displaced normal."""
    me = o.data; n = len(me.vertices); bpy.context.view_layer.update(); M = np.array(o.matrix_world)
    with present([o]):
        ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); shaped = ev.to_mesh()
        try:
            if len(shaped.vertices) != n: raise ValueError(f'{o.name}: its modifiers make {len(shaped.vertices):,} points of {n:,}, and a mask is written on the points: apply them first (or keep only modifiers that move points)')
            co = np.empty(n * 3); shaped.vertices.foreach_get('co', co); vn = np.empty(n * 3); shaped.vertex_normals.foreach_get('vector', vn)
        finally: ev.to_mesh_clear()
    P = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    if 'ground_nz' in me.attributes:                           # a patch: the slope and height of the ground under it
        nz = np.empty(n, np.float32); z = np.empty(n, np.float32); me.attributes['ground_nz'].data.foreach_get('value', nz); me.attributes['ground_z'].data.foreach_get('value', z)
    else:
        vn = vn.reshape(-1, 3) @ np.linalg.inv(M[:3, :3]); nz = np.abs(vn[:, 2]) / np.maximum(1e-12, np.linalg.norm(vn, axis=1)); z = P[:, 2]
    w = np.ones(n); fade = rules.get('fade', 6.0)
    if 'slope' in rules: w *= _band(np.degrees(np.arccos(np.clip(nz, -1, 1))), rules['slope'], fade)
    if 'height' in rules:
        span = float(np.ptp(z))
        under = o.get('ground')
        if under is not None and 'ground_z' in me.attributes: span = float(np.ptp(_mesh(under)[0][:, 2]))          # a patch fades as the ground round it does
        w *= _band(np.asarray(z, float), rules['height'], rules.get('fade', max(.2, span * .08)))
    if 'noise' in rules:
        metres, cover = rules['noise']; off = Vector((seed * 5.1, seed * 13.3, 0)); d = np.array([noise.noise(Vector((p[0] / metres, p[1] / metres, 0)) + off) + .45 * noise.noise(Vector((p[0] / metres * 2.7, p[1] / metres * 2.7, 0)) - off) for p in P.tolist()])
        w *= _smooth((d - (.5 - cover) * .8) / .25 + .5) if 0 < cover < 1 else float(cover >= 1)
    if 'paint' in rules: w *= _painted(o, rules['paint'])
    return w


def _painted(o, key):
    """What was painted on the points of `o` under this name, 0 to 1: a number or colour attribute (on points or face corners), or a vertex group."""
    me = o.data; n = len(me.vertices); a = me.attributes.get(key)
    if a is not None and a.domain in ('POINT', 'CORNER') and a.data_type in ('FLOAT', 'FLOAT_COLOR', 'BYTE_COLOR'):
        colour = 'COLOR' in a.data_type; v = np.empty(len(a.data) * (4 if colour else 1), np.float32); a.data.foreach_get('color' if colour else 'value', v); v = v.reshape(-1, 4)[:, :3].max(1) if colour else v
        if a.domain == 'CORNER':
            at = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', at); v = np.bincount(at, v, n) / np.maximum(1, np.bincount(at, None, n))
        return np.clip(v, 0, 1)
    g = o.vertex_groups.get(key)
    if g is not None:
        v = np.zeros(n)
        for p in me.vertices:
            for e in p.groups:
                if e.group == g.index: v[p.index] = e.weight
        return v
    raise ValueError(f'{o.name} has no painted attribute or vertex group "{key}" on its points or corners')


def layered_ground(on, layers, masks=None, seed=1, name='land', replace=False):
    """One material of several layers. layers: dicts with name, color, and if wanted rough (.9), grain (metres of its small pattern, .25) and bump
    (metres from the hollows of that pattern to its tops, .02); the first lies under all. masks: {layer name: rules}, each rule narrowing where the layer is:
    slope=(lo, hi) in degrees, height=(lo, hi) in world metres, noise=(metres across, share covered), paint='attribute' painted by hand (of a colour, the brightest channel),
    fade=width of the soft edge. The same mask drives the colour and the height of a layer, so a border between two is a step in both.
    on: the ground, or [ground, patch]; the patch is also displaced, the coarse ground only bumped. An object that already has materials of
    yours is refused unless replace=True. -> the ground's material"""
    objs = [on] if isinstance(on, bpy.types.Object) else list(on); masks = masks or {}; names = [l['name'] for l in layers]
    if not layers: raise ValueError('layered_ground needs at least one layer')
    if len(set(names)) != len(names): raise ValueError(f'two layers share a name: {names}')
    for k, r in masks.items():
        if k not in names: raise ValueError(f'a mask for "{k}", and no layer of that name: {names}')
        if k == names[0]: raise ValueError(f'"{k}" is the first layer and lies under all: it takes no mask')
        if set(r) - RULES: raise ValueError(f'mask "{k}": {sorted(set(r) - RULES)} is not a rule; there are {sorted(RULES)}')
    for l in layers:
        if set(l) - {'name', 'color', 'rough', 'grain', 'bump'} or 'color' not in l: raise ValueError(f'a layer is name, color, and if wanted rough, grain, bump; got {sorted(l)}')
    for o in objs:
        if o.data.users > 1: raise ValueError(f'{o.name} shares its mesh with another object, and the masks are written on the mesh: give it a copy of its own')
        if not replace and any(m and not m.get('environment') for m in o.data.materials): raise ValueError(f'{o.name} has a material of its own ({o.data.materials[0].name}): replace=True to put the layers in its place')
    bpy.context.view_layer.update()
    for o in objs:                                             # everything that can be refused, before anything is written
        taken = [k for k in ('mask.' + x for x in names[1:]) if k in o.data.attributes and k not in o.data.get('masks', [])]
        if taken: raise ValueError(f'{o.name} already has an attribute "{taken[0]}" that this did not write: rename it, or the layer')
    weights = [[layer_weights(o, masks.get(l['name'], {}), seed + i).astype(np.float32) for i, l in enumerate(layers[1:], 1)] for o in objs]
    for o, ws in zip(objs, weights):
        for l, w in zip(layers[1:], ws):
            a = o.data.attributes.get('mask.' + l['name']) or o.data.attributes.new('mask.' + l['name'], 'FLOAT', 'POINT'); a.data.foreach_set('value', w)
        o.data['masks'] = sorted(set(o.data.get('masks', [])) | {'mask.' + x for x in names[1:]})
    old = {m for o in objs for m in o.data.materials if m and m.get('environment') == 'layers'}
    mat = _material(layers, name)
    patches = [o for o in objs if o.get('environment') == 'patch']; close = None
    if patches:                                                # displaced, and down to nothing at the border, so no step shows
        close = mat.copy(); close.name = mat.name + ' close'; close.displacement_method = 'BOTH'; nt = close.node_tree
        d = next(x for x in nt.nodes if x.type == 'DISPLACEMENT'); a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'patch_fade'; x = nt.nodes.new('ShaderNodeMath'); x.operation = 'MULTIPLY'
        nt.links.new(d.inputs['Height'].links[0].from_socket, x.inputs[0]); nt.links.new(a.outputs['Fac'], x.inputs[1]); nt.links.new(x.outputs[0], d.inputs['Height'])
    for o in objs:
        o.data.materials.clear(); o.data.materials.append(close if o in patches else mat)
        o.data.polygons.foreach_set('material_index', np.zeros(len(o.data.polygons), np.int32))
    for m in old:
        if not m.users: bpy.data.materials.remove(m)
    return mat


def _material(layers, name):
    n = nodes.Nodes.__new__(nodes.Nodes); mat = bpy.data.materials.new(name); n.mat, n.nt, n._co = mat, mat.node_tree, None; n.nt.nodes.clear(); n.out = n.nt.nodes.new('ShaderNodeOutputMaterial')
    pos = n.add('NewGeometry').outputs['Position']; hue = rough = high = None
    large = n.noise(.07, 3, co=pos); edge = n.noise(1.6, 5, .7, co=pos)
    for i, l in enumerate(layers):
        grain = l.get('grain', .25); fine = n.noise(1 / grain, 5, .65, co=pos); c = nodes.lin(l['color'])
        own = n.mix(n.ramp(fine, .3, .7), tuple(x * .65 for x in c[:3]) + (1,), tuple(min(1, x * 1.35) for x in c[:3]) + (1,))
        own = n.mix(n.ramp(large, .35, .65, 0, .5), own, tuple(x * .7 for x in c[:3]) + (1,))         # broad patches, so the grain never reads as one tile
        h = n.math('MULTIPLY', n.math('SUBTRACT', fine, .5), l.get('bump', .02)); r = l.get('rough', .9)          # half up, half down: the surface stays where it was measured
        if not i: hue, high, rough = own, h, n.math('ADD', r, 0); continue
        a = n.add('Attribute', attribute_name='mask.' + l['name']).outputs['Fac']
        f = n.ramp(n.math('ADD', a, n.math('MULTIPLY', n.math('SUBTRACT', edge, .5), n.math('MULTIPLY', n.math('MULTIPLY', a, n.math('SUBTRACT', 1, a)), 6))), .35, .65)      # the border broken by noise; where the mask is 0 or 1 it stays so
        hue = n.mix(f, hue, own); high = n.math('ADD', n.math('MULTIPLY', high, n.math('SUBTRACT', 1, f)), n.math('MULTIPLY', h, f)); rough = n.math('ADD', n.math('MULTIPLY', rough, n.math('SUBTRACT', 1, f)), n.math('MULTIPLY', r, f))
    bsdf = n.add('BsdfPrincipled', {'Base Color': hue, 'Roughness': rough}); n.nt.links.new(bsdf.outputs[0], n.out.inputs['Surface'])
    disp = n.add('Displacement', {'Height': high, 'Midlevel': 0.0, 'Scale': 1.0}); n.nt.links.new(disp.outputs[0], n.out.inputs['Displacement']); mat.displacement_method = 'BUMP'
    mat['environment'] = 'layers'; mat['grain'] = [float(l.get('grain', .25)) for l in layers]; mat['layers'] = [l['name'] for l in layers]
    return mat


def smooth_line(line, times=3):
    """A line of (x, y) points with its corners cut and its ends kept: a way that winds and has no kink. -> [(x, y), ...]"""
    P = [np.array(p, float) for p in line]
    if len(P) < 2: raise ValueError('a line needs two points at least')
    for _ in range(times): P = [P[0]] + [q for a, b in zip(P, P[1:]) for q in (a * .75 + b * .25, a * .25 + b * .75)] + [P[-1]]
    return [(float(p[0]), float(p[1])) for p in P]


def paint_path(grounds, line, width=1.6, rough=.25, name='path', seed=1):
    """Writes on the points of a ground (or [ground, patch]) how much of a path lies there, 0 to 1: width metres wide along line, a list of (x, y) in the
    world. rough: by how many metres the edge wanders, in long waves, so that it is not ruled; much over .3 tears it into teeth near the camera. Give the
    mask to layered_ground: {name: dict(paint=name, slope=(0, 40))}. Call it after foreground_patch, on both. -> the attribute's name"""
    grounds = [grounds] if isinstance(grounds, bpy.types.Object) else list(grounds); line = [(float(x), float(y)) for x, y in line]
    if len(line) < 2: raise ValueError('a path needs two points at least')
    width, rough = _number('width', width, 0), _number('rough', rough, -1e-9)
    P = []
    for a, b in zip(line, line[1:]):
        n = max(1, int(math.dist(a, b) / .25)); P += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    P.append(line[-1]); tree = KDTree(len(P))
    for i, (x, y) in enumerate(P): tree.insert((x, y, 0), i)
    tree.balance(); off = Vector((seed * 3.3, seed * 1.7, 0)); bpy.context.view_layer.update()
    for o in grounds:
        M = o.matrix_world; out = np.zeros(len(o.data.vertices), np.float32)
        for v in o.data.vertices:
            p = M @ v.co; d = tree.find((p.x, p.y, 0))[2]
            if d > width * 2 + 1: continue
            d += rough * (noise.noise(Vector((p.x / 1.8, p.y / 1.8, 0)) + off) + .3 * noise.noise(Vector((p.x / .7, p.y / .7, 0)) - off))
            out[v.index] = min(1.0, max(0.0, (width / 2 + .3 - d) / .6))
        a = o.data.attributes.get(name) or o.data.attributes.new(name, 'FLOAT', 'POINT'); a.data.foreach_set('value', out)
    return name


# ------------------------------------------------------------------ the backdrop
def _gap(extent):
    """How far beyond the last of the ground a backdrop has to stand, in metres."""
    return min(20.0, max(2.0, .2 * extent))


def _view(camera, on):
    """(ground surface, eye, forward and right on the level, points of the ground round the eye as (distance ahead, to the right, degrees up), half the angle the
    picture spans, the lowest angle under which one could look past the edge of the ground). For what stands behind a ground."""
    if camera is None: raise ValueError('camera=None: a backdrop is made for a camera, set it first')
    on = the_ground(on); S = Surface(on); bpy.context.view_layer.update(); corners = frame_of(camera)
    if corners[1]: raise ValueError('a backdrop is made for a perspective camera: an orthographic one has no far')
    eye = np.array(camera.matrix_world.translation); ahead = ray(camera, .5, .5, corners)[1]
    if math.hypot(ahead.x, ahead.y) < .25: raise ValueError(f'{camera.name} looks nearly straight down or up: there is no far to put a backdrop in')
    f = np.array((ahead.x, ahead.y)) / math.hypot(ahead.x, ahead.y); r = np.array((f[1], -f[0]))
    ways = [ray(camera, u, v, corners)[1] for u in (0, 1) for v in (0, .5, 1)]
    half = max(abs(math.atan2(d.x * r[0] + d.y * r[1], d.x * f[0] + d.y * f[1])) for d in ways)
    def seen(P):
        D = P[:, :2] - eye[:2]; a, b = D @ f, D @ r; d = np.hypot(a, b); keep = np.abs(np.arctan2(b, a)) <= half + .15
        return np.c_[a, b, np.degrees(np.arctan2(P[:, 2] - eye[2], np.maximum(d, 1e-6)))][keep]
    e = np.sort(np.concatenate([S.tri[:, [0, 1]], S.tri[:, [1, 2]], S.tri[:, [2, 0]]]), axis=1); e, n = np.unique(e, axis=0, return_counts=True); rim = seen(S.co[np.unique(e[n == 1])])
    return S, eye, f, r, seen(S.co), half, max(-35.0, float(rim[:, 2].min())) if len(rim) else -10.0


def _co(me):
    P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); return P.reshape(-1, 3)


def _foot(eye, reach, low):
    """The height a backdrop at `reach` metres has to go down to, so that no sight that passes the edge of the ground gets under it."""
    return float(eye[2] + reach * math.tan(math.radians(min(0.0, low))) - max(3.0, .015 * reach))


def _far(camera, reach):
    if camera.data.clip_end < reach: print(f'backdrop: the clip end of {camera.name} goes from {camera.data.clip_end:.4g} to {reach:.4g}, for the backdrop stands that far'); camera.data.clip_end = reach


def _behind(o, kind, reach):
    """A backdrop takes no part in the light of the scene: it would put the whole of it in shadow at a low sun."""
    o['environment'] = 'backdrop'; o['backdrop'] = kind; o['distance'] = float(reach); o.visible_shadow = o.visible_diffuse = False


def _several(name, v):
    """v if it is a list of things; one number or None is refused by name."""
    if not hasattr(v, '__len__'): raise ValueError(f'{name}={v!r}: a list or a tuple of them')
    return v


def _number(name, v, low=-math.inf, high=math.inf):
    """v as a plain number between low and high, not included; anything else is refused by name, before something is made."""
    if isinstance(v, (bool, str)): raise ValueError(f'{name}={v!r} is no number')
    try: x = float(v)
    except (TypeError, ValueError): raise ValueError(f'{name}={v!r} is no number') from None
    if not (math.isfinite(x) and low < x < high): raise ValueError(f'{name}={v!r}: a number{f" over {low:g}" if low > -math.inf else ""}{f" and under {high:g}" if high < math.inf else ""}')
    return x


def _colour(c):
    try: v = nodes.lin(c)
    except Exception: raise ValueError(f'color={c!r} is no colour. Write "#rrggbb" or (r, g, b)') from None
    if len(v) < 3: raise ValueError(f'color={c!r} is no colour. Write "#rrggbb" or (r, g, b)')
    return v


def is_backdrop(o):
    """A thing far behind the ground: what scene.ridges and scene.picture made, and what a scatter laid on one of them."""
    on = o.get('ground') if o.get('environment') == 'scatter' else None
    return o.get('environment') == 'backdrop' or on is not None and on.get('environment') == 'backdrop'


def _made(kind, name):
    """The backdrops of this scene that an earlier call with this name made: {name at that time: object}. Other scenes of the file are left alone."""
    return {o['made_as']: o for o in bpy.context.scene.objects if o.get('backdrop') == kind and str(o.get('made_as', '')).split('\t')[0] == name}


def _spent(me):
    """Removes a mesh that nothing uses, and of its materials those a backdrop call made: one of your own is never deleted."""
    mats = [m for m in me.materials if m]
    if not me.users: bpy.data.meshes.remove(me)
    for m in [m for m in mats if not m.users and m.get('backdrop_made')]: bpy.data.materials.remove(m)


def _gone(o):
    """Takes a backdrop that an earlier call made out of the file: a second call makes it again and does not double it."""
    me = o.data; bpy.data.objects.remove(o); _spent(me)


def _stood_on(o, why):
    for s_ in [x for x in bpy.context.scene.objects if x.get('environment') == 'scatter' and x.get('ground') == o]:
        print(f'backdrop: {s_.name!r} stood on {o.name!r}, which {why}: scatter it again')


def ridges(camera, on=None, distances=(450.0, 1000.0, 2200.0), above=(1.2, 2.4, 3.6), color=('#3a4630', '#404c3e', '#48554c'), seed=1, name='ridge', collection=None, columns=240, peak=None):
    """Ranges of hills far behind the ground, one behind the other, for the horizon a ground of a few hundred metres cannot reach. Each is real land, lit by
    the sun, and goes down far enough that no sky shows between it and the edge of the ground. Set the camera first; the air makes them pale (air.fog of
    blender-lighting-render). distances: metres from the camera, each farther than the one before, the first beyond the ground. above: for each, how many
    degrees its crest stands, in the mean over the picture, above the skyline of the ground (it varies from under half to about one and a half of that). color: one for each,
    or one for all. peak: (where across the picture, 0 left to 1 right, how many times as high) raises one summit on the farthest ridge. The clip end of the
    camera is raised when needed, and said. They throw no shadow. A second call replaces the ridges of the first. -> [objects], the nearest first"""
    distances = [_number('distances', d, 0) for d in _several('distances', distances)]; above = [_number('above', a, 0, 45) for a in _several('above', above)]
    one = isinstance(color, str) or len(_several('color', color)) in (3, 4) and all(isinstance(x, (int, float)) for x in color)
    color = [color] * len(distances) if one else list(color)
    if not distances or len(above) != len(distances) or len(color) != len(distances): raise ValueError(f'distances, above and color: one for each ridge, got {len(distances)}, {len(above)} and {len(color)}')
    if any(b <= a * 1.1 for a, b in zip(distances, distances[1:])): raise ValueError(f'distances={distances}: each ridge stands farther than the one before it, by more than a tenth')
    if any(b <= a for a, b in zip(above, above[1:])): raise ValueError(f'above={above}: each farther ridge stands higher than the one before it, or it is hidden behind it')
    hues = [_colour(c) for c in color]; columns = int(_number('columns', columns, 15, 4097)); seed = int(_number('seed', seed))
    if peak is not None and len(_several('peak', peak)) != 2: raise ValueError(f'peak={peak!r}: (where across the picture, how many times as high)')
    if peak is not None: peak = (_number('peak, where across the picture,', peak[0], -.001, 1.001), _number('peak, how many times as high,', peak[1], 1, 4))
    S, eye, f, r, land, half, low = _view(camera, on)
    extent = float(np.hypot(land[:, 0], land[:, 1]).max()) if len(land) else 0.0
    gap = _gap(extent)
    if distances[0] < extent + gap:
        d = math.ceil((extent + gap) / 50) * 50
        raise ValueError(f'the first ridge at {distances[0]:g} m stands on the ground, which reaches {extent:.0f} m from {camera.name}: it has to lie {gap:.0f} m or more beyond the ground, e.g. distances=({d}, {2.2 * d:.0f}, {4.9 * d:.0f})')
    ang = np.arctan2(land[:, 1], land[:, 0]); bins = np.clip(((ang + half) / (2 * half) * 32).astype(int), 0, 31)
    tops = [float(land[bins == k, 2].max()) for k in range(32) if (bins == k).any()]; sky = max(0.0, float(np.percentile(tops, 85))) if tops else 0.0
    A = np.linspace(-half - .3, half + .3, columns); made = []; K = 16
    shapes = []
    for i, (R, up, c) in enumerate(zip(distances, above, hues)):
        off = Vector((seed * 4.1 + i * 31.7, seed * 2.3 - i * 17.9, 0))
        def wave(a, b=0.0): return noise.noise(Vector((a, b, 0)) + off) + .5 * noise.noise(Vector((a * 2.9, b * 2.9, 0)) - off) + .22 * noise.noise(Vector((a * 8.3, b * 8.3, 0)) + off)
        line = np.array([wave(a * 3.4) - .45 * abs(noise.noise(Vector((a * 9, 0, 0)) + off)) - .2 * abs(noise.noise(Vector((a * 23, 5.5, 0)) + off)) for a in A.tolist()])      # the folded terms give notches and spurs, not domes
        view = line[np.abs(A) <= half]; line = (line - view.mean()) / max(1e-9, float(view.std()))          # counted over what the picture spans, so that above= is what is seen
        rise = np.clip(1 + .28 * line, .4, 1.7)
        if peak and i == len(distances) - 1:
            at = math.atan((2 * peak[0] - 1) * math.tan(half)); rise = rise * (1 + (peak[1] - 1) * np.exp(-np.abs(A - at) / (.13 * half)))          # pointed, with long flanks
        crest = eye[2] + R * np.tan(np.radians(sky + up * rise)); foot = _foot(eye, R, low); h = float((crest - foot).max())
        room = R - (distances[i - 1] if i else extent); deep = min(max(2.0 * h, .08 * R), room - min(10.0, .3 * room))          # never back past what stands before it
        back = min(.2 * deep, .5 * (distances[i + 1] - R) if i + 1 < len(distances) else math.inf)
        V = []
        for k in range(K + 2):
            t = min(1.0, k / K); swell = math.sin(math.pi * t)
            for j, a in enumerate(A.tolist()):
                rr = R - deep * (1 - t) + deep * .18 * swell * wave(a * 9, t * 3); z = foot + (crest[j] - foot) * t ** 1.4 + (crest[j] - foot) * swell * (.1 * wave(a * 14, t * 4) - .16 * abs(noise.noise(Vector((a * 30, t * 1.3, 0)) - off)))      # gullies down the face
                if k == K + 1: rr, z = R + back, foot + (crest[j] - foot) * .7          # a little back down, so that the crest has a far side
                p = eye[:2] + rr * (f * math.cos(a) + r * math.sin(a)); V.append((float(p[0]), float(p[1]), float(z)))
        F = [(q, q + 1, q + columns + 1, q + columns) for k in range(K + 1) for q in range(k * columns, k * columns + columns - 1)]
        shapes.append((_new_mesh(f'{name} {i + 1}', V, F), R, c))
    old = _made('ridge', name)
    for i, (me, R, c) in enumerate(shapes):                        # only now, with every shape built, is anything of the earlier call touched
        key = f'{name}\t{i + 1}'; o = old.pop(key, None); own = []
        if o is None: o = bpy.data.objects.new(f'{name} {i + 1}', me); (collection or bpy.context.scene.collection).objects.link(o)
        else:                                                      # the same object with a new shape: what points to it still does
            was = o.data; own = [m for m in was.materials if m and not m.get('backdrop_made')]
            if len(was.vertices) != len(me.vertices) or not np.allclose(Surface(o).co, _co(me), atol=.01): _stood_on(o, 'has a new shape')
            o.data = me; o.matrix_world = Matrix(); _spent(was)
        _behind(o, 'ridge', R); o['made_as'] = key; made.append(o)
        if own: me.materials.append(own[0]); print(f'backdrop: {o.name!r} keeps your material {own[0].name!r}'); continue
        m = bpy.data.materials.new(o.name); m['backdrop_made'] = True; n = nodes.Nodes.__new__(nodes.Nodes); n.mat, n.nt, n._co = m, m.node_tree, None; n.nt.nodes.clear(); out = n.nt.nodes.new('ShaderNodeOutputMaterial')
        pos = n.add('NewGeometry').outputs['Position']; base = c
        hue = n.mix(n.ramp(n.noise(1 / (.035 * R), 6, .65, co=pos), .38, .62), tuple(x * .55 for x in base[:3]) + (1,), tuple(min(1, x * 1.45) for x in base[:3]) + (1,))
        bsdf = n.add('BsdfPrincipled', {'Base Color': hue, 'Roughness': 1.0, 'Specular IOR Level': 0.0}); n.nt.links.new(bsdf.outputs[0], out.inputs['Surface']); me.materials.append(m)
    for o in old.values(): _stood_on(o, 'is gone'); _gone(o)
    _far(camera, max(distances) * 1.4); bpy.context.view_layer.update(); return made


def picture(image, camera, distance=800.0, on=None, light=None, horizon=.5, name='picture', collection=None):
    """A photograph or a painting on a large unlit plane behind the ground, as wide as the picture at that distance, its own horizon at eye level. image: a
    path or an image. horizon: how far up the image its horizon is, 0 the bottom, 1 the top. light: where the sun stood in it, degrees from the way the
    camera looks: 0 ahead (behind the subject), 90 to the right, -90 to the left, 180 behind the camera; environment_check.backdrop compares it with the sun of
    the scene. Set the camera first. The plane goes down below its image (its lowest row drawn out) until the ground closes the view. It throws no shadow and
    takes no light. Its colours are the picture's own only under the Standard view transform. Where the image is see-through, the sky of the world shows.
    studio.daylight counts its azimuth another way: for a camera that looks along +Y, light = 180 - azimuth. A second call replaces the first. -> object"""
    horizon = _number('horizon, how far up the image its horizon is,', horizon, 0, 1); D = _number('distance', distance, 0)
    if light is not None: light = _number('light', light)
    S, eye, f, r, land, half, low = _view(camera, on)
    extent = float(land[:, 0].max()) if len(land) else 0.0
    gap = _gap(extent)
    if D < extent + gap: raise ValueError(f'a picture {D:g} m off stands on the ground, which reaches {extent:.0f} m ahead of {camera.name}: it has to lie {gap:.0f} m or more beyond the ground, e.g. distance={math.ceil((extent + gap) / 50) * 50}')
    if isinstance(image, (str, os.PathLike)):
        before = set(bpy.data.images); img = bpy.data.images.load(os.fspath(image), check_existing=True)
    else: before, img = None, image
    if not getattr(img, 'size', None) or not img.size[0] or not img.size[1]:
        said = f'{getattr(img, "name", img)!r} has no pixels: it was not read as a picture'
        if before is not None and img not in before: bpy.data.images.remove(img)
        raise ValueError(said)
    clear = False
    if img.channels == 4:
        px = np.empty(img.size[0] * img.size[1] * 4, np.float32); img.pixels.foreach_get(px); clear = float(px[3::4].min()) < .999
    corners = frame_of(camera); side, top = 0.0, float(eye[2])
    for u in (0, 1):
        for v in (0, .5, 1):
            d = np.array(ray(camera, u, v, corners)[1]); along = float(d[:2] @ f)
            if along <= 0: continue
            p = d * D / along; side = max(side, abs(float(p[:2] @ r))); top = max(top, float(eye[2] + p[2]))
    w, h = img.size; width = max(2 * side * 1.06, (top - eye[2]) * 1.06 / (1 - horizon) * w / h); H = width * h / w
    bottom = float(eye[2]) - H * horizon; foot = min(bottom, _foot(eye, D, low)); mid = eye[:2] + f * D
    V = [(float(p[0]), float(p[1]), z) for z in (foot, bottom + H) for p in (mid - r * width / 2, mid + r * width / 2)]
    for old in _made('picture', name).values(): _gone(old)
    o = _add(name, V, [(0, 1, 3, 2)], collection, smooth=False); _behind(o, 'picture', D); o['made_as'] = name; o['pixel'] = float(width / w)
    if light is not None: o['light'] = float(light)
    uv = o.data.uv_layers.new(name='UVMap'); low_v = (foot - bottom) / H; o['horizon'] = float((eye[2] - foot) / (bottom + H - foot))
    for loop, at in zip(uv.data, ((0, low_v), (1, low_v), (1, 1), (0, 1))): loop.uv = at
    m = bpy.data.materials.new(name); m['backdrop_made'] = True; nt = m.node_tree; nt.nodes.clear(); tex, em, out = [nt.nodes.new('ShaderNode' + k) for k in ('TexImage', 'Emission', 'OutputMaterial')]
    tex.image, tex.extension = img, 'EXTEND'; nt.links.new(tex.outputs['Color'], em.inputs['Color']); nt.links.new(em.outputs[0], out.inputs['Surface']); o.data.materials.append(m)
    if clear:
        none, mix = nt.nodes.new('ShaderNodeBsdfTransparent'), nt.nodes.new('ShaderNodeMixShader'); nt.links.new(tex.outputs['Alpha'], mix.inputs[0]); nt.links.new(none.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs['Surface'])
    _far(camera, math.hypot(D, width / 2, max(H, top - foot)) * 1.2); bpy.context.view_layer.update(); return o


# ------------------------------------------------------------------ a person for size
def scale_figure(at=(0, 0), on=None, height=PERSON, render=False, name='scale figure', collection=None):
    """A plain standing person of `height` metres, to size everything by. at: (x, y), on the ground `on` (or the scene's ground, or z = 0).
    It is not rendered unless render=True. -> object"""
    if height <= 0: raise ValueError(f'height={height}: a person has a height in metres')
    z = 0.0
    if on is not None or any(o.get('environment') == 'ground' for o in bpy.context.scene.objects): z = height_at(*at, on=on)
    bm = bmesh.new(); s = height / PERSON
    def part(r1, r2, a, b):
        a, b = Vector(a), Vector(b); d = b - a
        bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=r1, radius2=r2, depth=d.length, matrix=Matrix.Translation((a + b) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4())
    for x in (-1, 1):
        part(.055, .085, (x * .1, 0, 0), (x * .09, 0, .88)); part(.035, .05, (x * .24, 0, .8), (x * .2, 0, 1.42))
    part(.15, .19, (0, 0, .86), (0, 0, 1.44)); part(.05, .05, (0, 0, 1.43), (0, 0, 1.52))
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=.11, matrix=Matrix.Translation((0, 0, PERSON - .11)))
    bmesh.ops.scale(bm, vec=(s, s, s), verts=bm.verts)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    top = max(v.co.z for v in me.vertices); low = min(v.co.z for v in me.vertices)
    for v in me.vertices: v.co.z = (v.co.z - low) * height / (top - low)
    o = bpy.data.objects.new(name, me); (collection or bpy.context.scene.collection).objects.link(o); o.location = (at[0], at[1], z); o.hide_render = not render
    m = bpy.data.materials.new(name); bsdf = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED'); bsdf.inputs['Base Color'].default_value = nodes.lin('#c8643c'); me.materials.append(m)
    o['environment'] = 'figure'; o['height'] = float(height); bpy.context.view_layer.update(); return o


# ------------------------------------------------------------------ pieces to scatter
def _family(o, among): return [o] + [x for c in o.children if c.name in among for x in _family(c, among)]


@contextlib.contextmanager
def present(objects):
    """Blender works out where an object stands, and what its modifiers make of it, only for objects in the view layer. Sources kept out of
    the scene are linked for as long as they are measured, and taken out again."""
    bpy.context.view_layer.update(); here = {o.as_pointer() for o in bpy.context.view_layer.objects}; away = [o for o in dict.fromkeys(objects) if o.as_pointer() not in here]
    if not away: yield; return
    held = bpy.data.collections.new('measuring')
    try:
        bpy.context.scene.collection.children.link(held)
        for o in away: held.objects.link(o)
        bpy.context.view_layer.update(); yield
    finally: bpy.data.collections.remove(held); bpy.context.view_layer.update()


def _sources(what):
    """[(an object or a collection, its origin in the world, its objects)] for what was given to scatter."""
    if isinstance(what, bpy.types.Collection):
        names = {o.name for o in what.all_objects}; what = [o for o in what.objects if not o.parent or o.parent.name not in names] + list(what.children)
    elif isinstance(what, (bpy.types.Object,)): what = [what]
    out = []
    for s in what:
        if isinstance(s, bpy.types.Collection): out.append((s, Vector(s.instance_offset), list(s.all_objects)))
        else:
            with present([s]): out.append((s, s.matrix_world.translation.copy(), _family(s, {o.name for o in bpy.data.objects})))
        if not out[-1][2]: raise ValueError(f'the collection {s.name} is empty: there is nothing to scatter')
    if not out: raise ValueError('scatter needs at least one thing to spread: objects, or a collection')
    real = [x for x in out if any(o.type in GEOMETRY for o in x[2])]
    if not real: raise ValueError(f'{out[0][0].name} has no real geometry to stand on (only instances or empties)')
    if len(real) < len(out): print('left out, nothing to draw: ' + ', '.join(x[0].name for x in out if x not in real))
    return real


def hidden(objects):
    """True when nothing of a piece would be drawn: every object with geometry is hidden from the render or the viewport. The copies of such a
    source are empty; the eye (hide_set), an excluded collection or an unlinked one hide the source and not its copies."""
    real = [o for o in objects if o.type in GEOMETRY]; return bool(real) and all(o.hide_render or o.hide_viewport for o in real)


def piece_points(objects, origin, most=3000):
    """Points of the real geometry of one piece, measured from its origin. Instances the piece makes itself, such as leaves, are not in it."""
    P = []
    with present(objects):
        for o in objects:
            if o.type not in GEOMETRY or o.hide_render or o.hide_viewport: continue
            co = _mesh(o)[0]
            if len(co): P.append(co)
    if not P: return None
    P = np.concatenate(P) - np.array(origin)
    if len(P) > most:
        ends = [int(f(P[:, k])) for k in range(3) for f in (np.argmin, np.argmax)]
        low = np.flatnonzero(P[:, 2] <= P[:, 2].min() + .03 * np.ptp(P[:, 2])); low = low[::max(1, len(low) // 200)]
        P = P[np.unique(np.concatenate([np.arange(0, len(P), len(P) // most + 1), low, ends]))]
    return P


def foot(P):
    """The points a piece stands on: its lowest ones."""
    h = max(1e-9, float(np.ptp(P[:, 2]))); low = P[P[:, 2] <= P[:, 2].min() + .03 * h]
    return low[::max(1, len(low) // 48)]


def pieces(o):
    """The pieces of a scatter object, in the order its points pick them: [(source collection, objects, origin)]."""
    wrap = o.get('wrapper')
    if wrap is None: raise ValueError(f'{o.name} was not made by scene.scatter, or its pieces were deleted')
    return [(c, list(c.all_objects), Vector(c.instance_offset)) for c in sorted(wrap.children, key=lambda c: c['index'])]


def placements(o):
    """(which piece, world matrix of the place it stands) of every copy a scatter object makes, before the piece's own shape."""
    me = o.data; n = len(me.vertices)
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', co); pick = np.empty(n, np.int32); me.attributes['pick'].data.foreach_get('value', pick)
    turn = np.empty(n * 3, np.float32); me.attributes['turn'].data.foreach_get('vector', turn); size = np.empty(n * 3, np.float32); me.attributes['size'].data.foreach_get('vector', size)
    from mathutils import Euler
    return [(int(pick[i]), o.matrix_world @ Matrix.LocRotScale(Vector(co[3 * i:3 * i + 3]), Euler(turn[3 * i:3 * i + 3]), Vector(size[3 * i:3 * i + 3]))) for i in range(n)]


def _clearance(items, margin, crowns=False):
    """A function (x, y) -> True where something must stay clear."""
    tests, circles = [], []; bpy.context.view_layer.update()
    def segment(a, b, r):
        a, b = np.array(a, float), np.array(b, float); ab = b - a
        tests.append(lambda p: np.linalg.norm(p - a - ab * min(1.0, max(0.0, float((p - a) @ ab) / max(1e-12, float(ab @ ab))))) < r)
    everything = {o.name for o in bpy.data.objects}
    for it in items:
        if isinstance(it, bpy.types.Object) and it.get('environment') == 'scatter':          # an earlier scatter: round each of its copies
            wide = []
            for c, objs, origin in pieces(it):
                P = piece_points(objs, origin); Q = None if P is None else P if crowns else foot(P); wide.append(0.0 if Q is None else float(np.hypot(Q[:, 0], Q[:, 1]).max()))
            circles += [(M.translation.x, M.translation.y, wide[k] * max(M.to_scale()) + margin) for k, M in placements(it)]
        elif isinstance(it, bpy.types.Object):
            for o in _family(it, everything):                   # a house and what is parented to it
                if o.type in ('MESH', 'CURVE', 'SURFACE', 'FONT'):
                    co, tri, _, edges = _mesh(o); flat = co.copy(); flat[:, 2] = 0
                    if len(tri):
                        tree = BVHTree.FromPolygons(flat.tolist(), tri.tolist())
                        near = max(margin, 1e-3, float(np.abs(flat).max()) * 1e-6)          # the tree works in single precision: inside a large face the distance is not 0
                        tests.append(lambda p, tree=tree, near=near: tree.find_nearest(Vector((p[0], p[1], 0)), near)[0] is not None)
                        continue
                    if not len(edges): raise ValueError(f'{o.name} has neither faces nor edges: there is nothing to keep clear of')
                    if margin <= 0: raise ValueError(f'{o.name} is a line: give margin= in metres, how far to stay from it')
                    for i, j in edges: segment(co[i, :2], co[j, :2], margin)
                elif o is it:
                    if margin <= 0: raise ValueError(f'{o.name} is a point: give margin= in metres, how far to stay from it')
                    q = o.matrix_world.translation.xy; circles.append((q.x, q.y, margin))
        elif len(it) == 3: circles.append((it[0], it[1], it[2] + margin))
        elif len(it) == 5: segment(it[:2], it[2:4], it[4] + margin)
        else: raise ValueError(f'keep_clear_of takes objects, (x, y, radius) and (x0, y0, x1, y1, half width); got {it!r}')
    if circles:
        tree = KDTree(len(circles)); widest = max(c[2] for c in circles)
        for i, (x, y, _) in enumerate(circles): tree.insert((x, y, 0), i)
        tree.balance(); tests.append(lambda p: any(d < circles[i][2] for _, i, d in tree.find_range((p[0], p[1], 0), widest)))
    return lambda p: any(t(p) for t in tests)


def in_view(camera, points, radius, corners=None):
    """For spheres (centres, radii): could the camera see each one? Nothing hides anything here: only the frame counts."""
    c, ortho = corners or frame_of(camera); M = camera.matrix_world; R = np.array(M.to_quaternion().to_matrix()); q = (np.asarray(points) - np.array(M.translation)) @ R
    x0, x1 = min(v.x for v in c), max(v.x for v in c); y0, y1 = min(v.y for v in c), max(v.y for v in c); d = -q[:, 2]; r = np.asarray(radius); seen = d > -r
    for axis, lo, hi in ((0, x0, x1), (1, y0, y1)):
        v = q[:, axis]
        if ortho: seen &= (v >= lo - r) & (v <= hi + r)
        else: seen &= (v - lo * d >= -r * math.hypot(1, lo)) & (hi * d - v >= -r * math.hypot(1, hi))
    return seen


def scatter(collection, on=None, count=None, per_m2=None, slope=None, height=None, patches=None, keep_clear_of=(), margin=0.0, spacing=None, seen_by=None,
            size=(.8, 1.2), upright=1.0, sink=None, fade=5.0, seed=1, name='scatter', into=None, limit=100000,
            bury=0.0, crowns=False):
    """Copies of a few things over the ground, by rules, as instances (geometry nodes), so a thousand trees cost the memory of the few sources.

    collection: a collection (each object or child collection in it is one piece) or a list of objects and collections. A piece stands on its
    lowest point, with its origin over the foot; its own scale and turn are kept; the sources are not moved, hidden or changed.
    on: the ground, or [ground, patch, ...]: places are drawn on the first, and a piece stands on whichever is highest under it.
    count: how many. per_m2: how many to a square metre where the rules allow them fully, so that slope, height, patches, keep_clear_of and
    seen_by leave the density as it is and lower the number. slope: most degrees, or (least, most). height: (lowest, highest) in world metres,
    either may be None. Both soften over `fade` (degrees, metres). patches: (metres across, share of the ground) so they come in company.
    keep_clear_of: objects (a path, a house, a pond: their outline seen from above, with their children), an earlier scatter (round the foot of
    each of its copies; crowns=True: round all of it), (x, y, radius), or (x0, y0, x1, y1, half width) for a lane; margin: metres more round each. Measured to where a piece's origin
    stands: add half its width to margin if its side must stay out too. spacing: least distance between the middles of two (by default half the
    sum of their half widths, so that crowns mingle; give solid things their width). seen_by: a camera; only what can be
    in its picture is built (shadows from outside the frame are lost). size: smallest and largest copy. upright: 1 grows straight up, 0 square to
    the ground. The name is mixed into the seed, so that two scatters with one seed do not stand on each other. sink: metres pressed into the ground beyond what is needed to leave no gap (1 % of the height). bury: a share of each copy's height pressed
    in besides, 0 to .4: .25 for stones, which else stand on a point. Two scatters with one seed share their patches.

    -> object; o['count'] says how many found room, o['asked'] how many were asked."""
    ons = [the_ground(on)] if on is None or isinstance(on, bpy.types.Object) else list(on)
    if not ons: raise ValueError('on=[] names no ground')
    if np.isscalar(size) or len(size) != 2: raise ValueError(f'size={size}: (smallest, largest)')
    if height is not None and (np.isscalar(height) or len(height) != 2 or None not in height and height[0] > height[1]): raise ValueError(f'height={height}: (lowest, highest) in metres, either may be None')
    if margin < 0 or spacing is not None and spacing < 0 or sink is not None and sink < 0: raise ValueError(f'margin={margin}, spacing={spacing} and sink={sink} are metres and cannot be under 0')
    if not 0 <= upright <= 1 or not 0 <= bury <= .4: raise ValueError(f'upright={upright} runs from 0 to 1, bury={bury} from 0 to .4')
    on = ons[0]; S = Surface(on); over = [Surface(o) for o in ons[1:]]; src = _sources(collection)
    for x, _, objs in src:
        if hidden(objs): raise ValueError(f'{x.name} is hidden from the render, and so would every copy of it be: hide a source with the eye (hide_set), or keep its collection out of the scene')
    earlier = sum(o.get('environment') == 'scatter' and (o.name == name or o.name.rsplit('.', 1)[0] == name) for o in bpy.data.objects)
    mix = zlib.crc32(f'{name}#{earlier}'.encode() if earlier else name.encode()); rng = np.random.default_rng([seed, mix])
    if (count is None) == (per_m2 is None): raise ValueError('say how many: count= or per_m2=, one of them')
    if size[0] <= 0 or size[1] < size[0]: raise ValueError(f'size={size}: the smallest and the largest copy, both more than 0')
    shape = []
    for s, origin, objs in src:
        P = piece_points(objs, origin)
        if P is None: raise ValueError(f'{s.name} has no real geometry to stand on (only instances or empties)')
        r = float(np.hypot(P[:, 0], P[:, 1]).max()); mid = (P.min(0) + P.max(0)) / 2; half = float(max(np.ptp(P[:, :2], axis=0).max() / 2, 1e-6))
        if math.hypot(mid[0], mid[1]) > half * 1.05: raise ValueError(f'{s.name} stands {math.hypot(mid[0], mid[1]):.2f} m to the side of its own origin: move its geometry over the origin' + (' (or set the collection\'s instance_offset)' if isinstance(s, bpy.types.Collection) else ''))
        shape.append(dict(r=r, low=float(P[:, 2].min()), high=max(1e-6, float(np.ptp(P[:, 2]))), foot=foot(P)))
    slope = (0, 90) if slope is None else (0, slope) if np.isscalar(slope) else slope
    deg = np.degrees(np.arccos(np.clip(S.normal[:, 2], -1, 1))); z = S.co[S.tri][:, :, 2].mean(1)
    zlo, zhi = (None, None) if height is None else height
    can = (deg <= slope[1] + fade / 2) & (deg >= slope[0] - fade / 2)
    if zlo is not None: can &= S.co[S.tri][:, :, 2].max(1) >= zlo - fade / 2
    if zhi is not None: can &= S.co[S.tri][:, :, 2].min(1) <= zhi + fade / 2
    flat = S.area * S.normal[:, 2]; can &= flat > 0
    mids = S.co[S.tri].mean(1); tol = 1e-5 + 1e-6 * float(np.abs(S.co).max())
    for i in np.flatnonzero(can).tolist():                        # only what is on top: an underside is no ground
        top = S.height(mids[i, 0], mids[i, 1])
        if top is not None and top - mids[i, 2] > tol: can[i] = False
    if not can.any(): raise ValueError(f'no part of {on.name} has a slope of {slope} degrees' + (f' at heights {height}' if height else ''))
    idx = np.flatnonzero(can); cum = np.cumsum(flat[idx]); area = float(cum[-1])
    clear = _clearance(keep_clear_of, margin, crowns); corners = None
    if seen_by is not None: bpy.context.view_layer.update(); corners = frame_of(seen_by)
    off = Vector((seed * 7.3, seed * 3.1, 0)); thick = None
    wave = lambda x, y: noise.noise(Vector((x / patches[0], y / patches[0], 0)) + off) + .45 * noise.noise(Vector((x / patches[0] * 2.7, y / patches[0] * 2.7, 0)) - off)
    if patches:
        if patches[0] <= 0 or not 0 < patches[1] <= 1: raise ValueError(f'patches={patches}: metres across, and the share of the ground they cover (0 to 1)')
        probe = rng.uniform(S.co[:, :2].min(0), S.co[:, :2].max(0), (4000, 2)); thick = np.quantile([wave(a, b) for a, b in probe.tolist()], [1 - patches[1], 1])
    soft = lambda x, lo, hi: (1 if lo is None else float(_smooth((x - lo) / fade + .5))) * (1 if hi is None else float(_smooth((hi - x) / fade + .5)))

    def draw(rng, batch):
        """Candidate places: points, their triangles, piece, size, turn, and whether the camera could see them."""
        f = idx[np.minimum(np.searchsorted(cum, rng.uniform(0, area, batch)), len(idx) - 1)]; T = S.co[S.tri[f]]
        r1, r2 = np.sqrt(rng.random(batch)), rng.random(batch); P = T[:, 0] * (1 - r1)[:, None] + T[:, 1] * (r1 * (1 - r2))[:, None] + T[:, 2] * (r1 * r2)[:, None]
        pick = rng.integers(0, len(src), batch); s = rng.uniform(size[0], size[1], batch); seen = np.ones(batch, bool)
        if corners:
            rad = np.array([max(shape[k]['r'], shape[k]['high'] / 2) for k in pick]) * s; up = np.array([shape[k]['high'] / 2 for k in pick]) * s
            seen = in_view(seen_by, P + np.c_[np.zeros((batch, 2)), up], rad, corners)
        return P, f, pick, s, seen

    def chance(p, nz):
        """How likely the rules let a thing stand here, 0 to 1."""
        c = soft(math.degrees(math.acos(min(1.0, nz))), slope[0] if slope[0] > 0 else None, slope[1] if slope[1] < 90 else None) * soft(p[2], zlo, zhi)
        if thick is not None:
            d = wave(p[0], p[1])
            if d < thick[0]: return 0.0
            c *= .25 + .75 * min(1.0, (d - thick[0]) / max(1e-9, (thick[1] - thick[0]) * .6))
        return 0.0 if clear(p[:2]) else c

    P, f, _, _, seen = draw(np.random.default_rng([seed, 2]), 20000)
    share = sum(chance(p, S.normal[t, 2]) for p, t, ok in zip(P, f, seen) if ok) / len(P)      # how much of the ground the rules leave
    asked = int(round(area * per_m2 * share)) if count is None else int(count)
    if asked < 1: raise ValueError(f'{asked} copies asked for on {area:.0f} m2: nothing to do (the rules leave nothing, or per_m2 is very small)')
    if asked > limit: raise ValueError(f'{asked:,} copies is more than the limit of {limit:,}')
    wide = [g['r'] for g in shape]; cell = max(wide) * size[1] if spacing is None else spacing
    out, cells = [], {}; tries = 0; crowded = 0; most = max(2000, min(4_000_000, int(asked * 40 / max(share, 1e-4))))      # little room takes many tries
    while len(out) < asked and tries < most:
        batch = min(4096, most - tries); tries += batch
        P, f, pick, s, seen = draw(rng, batch); yaw = rng.uniform(0, 2 * math.pi, batch); luck = rng.random(batch)
        for i in range(batch):
            if len(out) >= asked: break
            if not seen[i]: continue
            p = P[i]
            if luck[i] >= chance(p, S.normal[f[i], 2]): continue
            mine = wide[pick[i]] * s[i]
            if cell > 0:
                key = (int(math.floor(p[0] / cell)), int(math.floor(p[1] / cell)))
                if any((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < ((mine + q[2]) / 2 if spacing is None else spacing) ** 2 for a in (-1, 0, 1) for b in (-1, 0, 1) for q in cells.get((key[0] + a, key[1] + b), ())): crowded += 1; continue
            g = shape[pick[i]]; axis = Vector(S.normal[f[i]]).lerp(Vector((0, 0, 1)), upright).normalized()
            R = Vector((0, 0, 1)).rotation_difference(axis).to_matrix() @ Matrix.Rotation(yaw[i], 3, 'Z')
            origin = np.array(p) - np.array(R) @ (0, 0, g['low'] * s[i])          # the point under its origin comes to the chosen place, however it leans
            base = (g['foot'] * s[i]) @ np.array(R).T + origin
            low = []
            for a, b, c in base.tolist():
                z0 = S.height(a, b)
                if z0 is None: break                              # part of its foot would hang over the edge
                for o2 in over:
                    z1 = o2.height(a, b)
                    if z1 is not None: z0 = max(z0, z1)
                low.append(c - z0)
            if len(low) < len(base): continue
            drop = max(low) + (g['high'] * .01 * s[i] if sink is None else sink) + bury * g['high'] * s[i]
            if min(low) - drop + bury * g['high'] * s[i] < -g['high'] * s[i] * .45: continue        # it would be half buried here: ground too broken for this piece
            mx, my = base[:, :2].mean(0); z0 = max((z for z in (o2.height(mx, my) for o2 in [S] + over) if z is not None), default=None)
            if z0 is not None and z0 > float(base[:, 2].min()) - drop + (.5 + bury) * g['high'] * s[i]: continue      # a bump would swallow its middle
            if cell > 0: cells.setdefault(key, []).append((p[0], p[1], mine))
            out.append(((origin[0], origin[1], origin[2] - drop), int(pick[i]), tuple(R.to_euler()), float(s[i])))
    if not out: raise ValueError(f'nothing found room on {on.name}: the rules (slope, height, patches, keep_clear_of, seen_by) leave nothing')
    o = _instancer(name, out, src, into); o['environment'] = 'scatter'; o['ground'] = on; o['asked'] = asked; o['count'] = len(out)
    if len(out) < asked: print(f'{o.name}: {len(out)} of {asked} found room; ' + ('smaller spacing= or looser rules give more' if crowded else f'gave up after {tries:,} tries: the rules leave very little'))
    return o


def _sweep():
    """Takes away what deleted scatters left behind: their node group and the collections that held their pieces. Sources are not touched."""
    for g in [g for g in bpy.data.node_groups if g.get('environment') == 'scatter' and not g.users]:
        wrap = g.get('wrapper'); bpy.data.node_groups.remove(g)
        if wrap is not None and not any(o.get('wrapper') == wrap for o in bpy.data.objects):
            for c in list(wrap.children): bpy.data.collections.remove(c)
            bpy.data.collections.remove(wrap)


def _instancer(name, places, src, into):
    _sweep()
    wrap = bpy.data.collections.new(name + ' pieces')                 # not linked to the scene: it only tells the nodes what to copy
    for i, (s, origin, objs) in enumerate(src):
        c = bpy.data.collections.new(f'{name} piece {i:04d}'); c['index'] = i; c.instance_offset = origin; wrap.children.link(c)
        if isinstance(s, bpy.types.Collection): c.children.link(s)
        else:
            for x in objs: c.objects.link(x)
    me = bpy.data.meshes.new(name); me.from_pydata([p[0] for p in places], [], [])
    me.attributes.new('pick', 'INT', 'POINT').data.foreach_set('value', np.array([p[1] for p in places], np.int32))
    me.attributes.new('turn', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.array([p[2] for p in places], np.float32).ravel())
    me.attributes.new('size', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.repeat(np.array([p[3] for p in places], np.float32), 3))
    o = bpy.data.objects.new(name, me); (into or bpy.context.scene.collection).objects.link(o); o['wrapper'] = wrap
    g = bpy.data.node_groups.new(name + ' place', 'GeometryNodeTree'); g['environment'] = 'scatter'; g['wrapper'] = wrap
    for way in ('INPUT', 'OUTPUT'): g.interface.new_socket('Geometry', in_out=way, socket_type='NodeSocketGeometry')
    N, L = g.nodes, g.links; a, b = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    ci = N.new('GeometryNodeCollectionInfo'); ci.transform_space = 'ORIGINAL'; ci.inputs['Collection'].default_value = wrap; ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
    ip = N.new('GeometryNodeInstanceOnPoints'); ip.inputs['Pick Instance'].default_value = True
    def attr(key, kind):
        x = N.new('GeometryNodeInputNamedAttribute'); x.data_type = kind; x.inputs['Name'].default_value = key; return x.outputs['Attribute']
    L.new(a.outputs[0], ip.inputs['Points']); L.new(ci.outputs[0], ip.inputs['Instance']); L.new(attr('pick', 'INT'), ip.inputs['Instance Index'])
    L.new(attr('turn', 'FLOAT_VECTOR'), ip.inputs['Rotation']); L.new(attr('size', 'FLOAT_VECTOR'), ip.inputs['Scale']); L.new(ip.outputs[0], b.inputs[0])
    o.modifiers.new('place', 'NODES').node_group = g; bpy.context.view_layer.update(); return o
