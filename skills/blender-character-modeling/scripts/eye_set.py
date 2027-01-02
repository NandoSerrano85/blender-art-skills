"""Anime eyes that are set into the head: a real opening in the skin with rings round it and a lid that has a thickness, a hollow white
behind it, an upright iris plate, lids' shadow, highlights, lashes of mesh that stand off the skin, the fold and the brow.

    h = figure.Head.from_cuts(material=skin)
    parts = eye_set.eye_set(h, m)                 # cuts the sockets, then builds what stands in them
    parts = eye_set.expressions(h, m)             # or, in its place: the same with the mouth, and shape keys (blink, look, happy ...)

Build the sockets before anything is drawn on the face, and before shape keys. figure.eyes stays the cheap way for small figures.

Everything is placed in head units: x from the middle line, z from the chin (0) to the crown (1), y as on the model (the face looks to -y,
so a larger y lies deeper). How such an eye is built was learned from three free VRoid models (CC0); no point of theirs is here."""
import bisect
import copy
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'eye_set.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc

import build

# The cuts of eye, on a head whose drawn eye is as wide as the standard's (42 of 240 mm). 'soft' is the standard (the owner's choice); these
# names are of eyes and have nothing to do with the head CUTS['grown'] of figure.Head.
# wide, high: the opening. iris: the iris's width (its share of the opening's is 0.78, 0.72, 0.48) and height. cut: the share of that height
# which the upper lid hides. lift: how much higher the outer corner lies than the inner. peak: where the upper lid is highest, u from -1
# (nose) to 1. arch, flat: how round the upper lid falls outward (1 round, 2 nearly straight) and how flat the lower one runs. lash, heavy:
# how far the upper lash's point reaches past the corner, and the band's greatest height. stand: how far the lash stands off the skin.
# tufts: the small points of the lashes. dish: how deep the white lies behind the skin, in shares of the opening.
CUTS = {
    'soft':   dict(wide=.184, high=.156, iris=(.144, .170), cut=.11, lift=-.006, peak=-.15, arch=.85, flat=2.3, lash=.022, heavy=.027, stand=1.0, tufts=True, dish=.25),
    'almond': dict(wide=.190, high=.122, iris=(.137, .145), cut=1 / 6, lift=.008, peak=-.30, arch=1.0, flat=2.9, lash=.026, heavy=.029, stand=1.0, tufts=True, dish=.25),
    'narrow': dict(wide=.188, high=.074, iris=(.090, .094), cut=.17, lift=.022, peak=-.25, arch=1.7, flat=4.0, lash=.009, heavy=.012, stand=.25, tufts=False, dish=.16),
}
_STANDARD_WIDTH = 42 / 240

# Colours for materials that m does not give: flat, as drawn. What follows from another colour is made from it (_DERIVED): with a brown
# 'iris' the ring, the lower half, the glow and the shadow on it are browns.
COLOURS = {'white': '#f7f6f8', 'shade_white': '#c6c8da', 'iris_ring': '#14233f', 'iris': '#2b5c99', 'iris_low': '#4f9bd0', 'iris_glow': '#9fe0ee', 'shade_iris': '#0f1a33',
           'pupil': '#0b1226', 'glint': '#ffffff', 'lash': '#33201f', 'brow': '#5a3a30', 'fold': '#b07a6c',
           'line': '#8a4a44', 'inside': '#7a2f33', 'tongue': '#d97a72'}
# name: (made from, factor on each of red, green and blue as drawn, share of white mixed in)
_DERIVED = {'shade_white': ('white', (.80, .81, .87), 0), 'iris_ring': ('iris', (.42, .40, .45), 0), 'iris_low': ('iris', (1.35, 1.35, 1.35), .12),
            'iris_glow': ('iris', (1.5, 1.5, 1.5), .45), 'shade_iris': ('iris', (.34, .30, .36), 0), 'pupil': ('iris', (.24, .22, .26), 0)}

def _mix(a, b, t): return a + (b - a) * t


def _ease(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)


class Shape:
    """The outline of one opening, the character's left: u from -1 at the nose to 1 at the outer corner. open: 1 open, 0 shut."""

    def __init__(self, head, cut):
        F = head.face; k = F['eye_width'] / _STANDARD_WIDTH
        self.cut = cut = dict(cut)
        self.k, self.cx, self.cz = k, F['eye_x'], F['eye_z']
        self.a, self.b = cut['wide'] * k / 2, cut['high'] * k / 2
        self.lift = cut['lift'] * k + math.sin(math.radians(F.get('eye_tilt', 0))) * self.a       # how much higher the outer corner lies than the inner

    # what an expression does to the outline: arch, how the shut eye runs (1 sagging, as in a blink; under 0 arched, as in a glad one);
    # wide, how much further open than open; angry, how far the inner half of the upper lid comes down; small, how much smaller the iris is
    arch, wide, angry, small = 1.0, 0.0, 0.0, 0.0

    def mood(self, **given):
        other = copy.copy(self)
        for k, v in given.items(): setattr(other, k, v)
        return other

    def _shut(self, u): return self._corners(u) - self.b * .58 * self.arch * (1 - u * u)

    def _corners(self, u): return -.14 * self.b + self.lift * (u + 1) / 2 - self.lift * .35

    def upper(self, u, open=1.0):
        u = max(-1.0, min(1.0, u)); c = self._corners(u); cut = self.cut; peak = cut['peak']
        top = self.b * (1 + .16 * self.wide)
        if u < peak: rise = max(0.0, 1 - ((peak - u) / (1 + peak)) ** 2.1) ** .58                    # steep and short at the nose
        else: rise = max(0.0, 1 - ((u - peak) / (1 - peak)) ** (1.9 * cut['arch'] ** .5)) ** (.80 / cut['arch'])   # a long fall to the outer corner
        full = c + (top - c) * rise
        if self.angry:                                        # down at the nose, but never past the lower lid
            full = max(full - self.angry * self.b * .62 * max(0.0, .75 - u) / 1.75 * (1 - u * u) ** .3, self.lower(u) - self.cz)
        return self.cz + _mix(self._shut(u), full, open)

    def lower(self, u, open=1.0):
        u = max(-1.0, min(1.0, u)); c = self._corners(u); v = u + .06 * (1 - u * u)
        full = c - (self.b * (1 + .08 * self.wide) + c) * max(0.0, 1 - abs(v) ** self.cut['flat']) ** .90
        return self.cz + _mix(self._shut(u), full, open)

    def x(self, u): return self.cx + u * self.a
    def u(self, x): return (x - self.cx) / self.a


class Surface:
    """The skin as it was before the sockets: y at (x, z), looked at from the front."""

    def __init__(self, points, faces):
        self.tree = BVHTree.FromPolygons(points, faces)

    def y(self, x, z):
        """The deeper of the two sides: a coarse mesh is not quite the same left and right, and what lies behind this lies behind both."""
        return max(self._y(x, z), self._y(-x, z))

    def _y(self, x, z):
        p, _, _, _ = self.tree.ray_cast(Vector((x, -3, z)), Vector((0, 1, 0)))
        if p is None: p = self.tree.find_nearest(Vector((x, -.3, z)))[0]
        return p.y


def _grid_block(head, S, segments):
    """The block of the head's own quads that a socket takes the place of: rows i0..i1 and columns j0..j1 of the left eye."""
    rows = len(head._grid) // segments - 1
    z_of = [head._grid[i * segments][1] for i in range(rows + 1)]
    low, high = S.cz - S.b - .050 * S.k, S.cz + S.b + .052 * S.k
    i0 = max(i for i in range(rows + 1) if z_of[i] <= low) if z_of[0] <= low else 0
    i1 = min((i for i in range(rows + 1) if z_of[i] >= high), default=rows)
    mid = min(range(rows + 1), key=lambda i: abs(z_of[i] - S.cz))
    front = [j for j in range(segments // 2) if head._grid[mid * segments + j][0] < 1.75]
    inner, outer = S.cx - S.a - .036 * S.k, S.cx + S.a + .044 * S.k
    x_of = lambda j: head.shape[mid * segments + j].x
    j0 = max((j for j in front if x_of(j) <= inner), default=None)
    j1 = min((j for j in front if x_of(j) >= outer), default=None)
    if j0 is None or j0 < 1 or j1 is None: raise ValueError('socket: this eye does not fit the face: its opening would reach the middle line or round the side of the head. Move eye_x, or take a smaller eye_width')
    # every point of the block's border must lie clear of the opening
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            if i not in (i0, i1) and j not in (j0, j1): continue
            p = head.shape[i * segments + j]; u = S.u(p.x)
            if abs(u) < 1 and S.lower(u) - .012 * S.k < p.z < S.upper(u) + .012 * S.k:
                raise ValueError('socket: this eye does not fit the face: the head is too coarse or too narrow here for a ring of skin round the opening')
    return i0, i1, j0, j1


# where the four corners of the block go to on the lid's rim: the lid (1 upper, -1 lower) and u
_PINS = ((-1, -.74), (-1, .80), (1, .82), (1, -.74))


def _rim_params(counts):
    """For every point of the block's border, in its order, a place on the rim as t: 0 the inner corner, .5 the outer, upper lid first."""
    def t_of(lid, u):
        s = math.acos(max(-1.0, min(1.0, -u))) / math.pi      # closer together at the corners
        s = .5 * s + .5 * (u + 1) / 2
        return s * .5 if lid > 0 else 1 - s * .5
    pins = [t_of(*p) for p in _PINS]
    out = []
    # border order: bottom (inner to outer), outer side (up), top (outer to inner), inner side (down): anticlockwise seen from the front
    for side, n in enumerate(counts):
        a, b = pins[side], pins[(side + 1) % 4]
        d = (b - a) % 1.0
        if d > .5: d -= 1.0
        out += [(a + d * i / n) % 1.0 for i in range(n)]
    return out


def _rim(S, t, open):
    """The point of the rim at t, as (x, z, upper): upper 1 on the upper lid, 0 on the lower, eased over the corners."""
    lid = 1 if t <= .5 else -1; s = t * 2 if lid > 0 else (1 - t) * 2
    lo, hi = -1.0, 1.0                                        # invert s(u)
    for _ in range(40):
        u = (lo + hi) / 2
        if .5 * math.acos(-u) / math.pi + .5 * (u + 1) / 2 < s: lo = u
        else: hi = u
    z = S.upper(u, open) if lid > 0 else S.lower(u, open)
    up = _ease(.5 + lid * (1 - abs(u)) * 2.2) if abs(u) > .78 else float(lid > 0)
    return S.x(u), z, up


# the rings from the block's border in to the rim: how far each lies from the rim toward the border
_OUT = (.80, .62, .46, .33, .22, .13, .06)
_WALL = 4        # rows of the lid's inner wall from where the rim has turned in back to the white: enough for the shadow's end to slant across it


def _loops(eye, ts, border, open):
    """The new rings of one socket, from the border's side in: the skin rings, the rim, and two rings that turn into the head."""
    S, surface = eye.S, eye.surface; k = S.k
    rim = [_rim(S, t, open) for t in ts]
    loops = []
    for s in _OUT + (0,):
        ring = []
        for (x, z, up), q in zip(rim, border):
            X, Z = _mix(x, q.x, s), _mix(z, q.z, s)
            far = math.hypot(X - x, Z - z)
            y = surface.y(X, Z)
            edge = (1 - s) ** 3
            y -= (.0045 * up + .0015 * (1 - up)) * edge * k                                    # the margin of the lid stands proud
            y += .0050 * up * open * math.exp(-((far - .021 * k) / (.008 * k)) ** 2) * (1 - s ** 4) * _ease((S.u(x) + .9) / .6) * k      # the crease above the upper lid
            ring.append(Vector((X, y, Z)))
        loops.append(ring)
    # the rim turns in: first a little into the opening and deeper, then out again to the white's own edge, so that nothing is open behind it
    inner = [_inner(eye, t, open) for t in ts]
    return loops + [[a.lerp(b, r / _WALL) for a, b in inner] for r in range(_WALL + 1)]


def _inner(eye, t, open):
    """The two points of the lid's inner wall at t: where the rim has turned in, and the white's own edge."""
    S, k = eye.S, eye.S.k
    x, z, _ = _rim(S, t, open); n = _outward(S, x, z)
    X, Z = eye.white_edge(t, open)
    return (Vector((x - n.x * .0030 * k * open, eye.surface.y(x, z) + .011 * k, z - n.y * .0030 * k * open)),
            Vector((X, eye.white(X, Z) + .0040 * k * open + .0008, Z)))


def _outward(S, x, z):
    return Vector(((x - S.cx) / S.a ** 2, (z - (S.cz + S._corners(S.u(x)) * .5)) / S.b ** 2)).normalized()


def socket(head, cut='soft'):
    """Cut the two openings into the head's skin, with rings of quads round each and the rim turned in. Outside a small block round each eye
    no point of the skin moves. cut: a name in CUTS, or a dictionary with their keys. head.socket keeps what was done."""
    if getattr(head, 'socket', None): raise ValueError('socket: this head has its sockets already')
    cut = _cut_of(cut)
    if not hasattr(head, '_grid'): raise ValueError('socket: head is a figure.Head')
    if head.mesh.data.shape_keys: raise ValueError('socket: cut the sockets before any shape key is made')
    me = head.mesh.data
    _untouched(head)
    segments = next(i for i in range(1, len(head._grid)) if head._grid[i][1] != head._grid[0][1])
    old = [p.copy() for p in head.shape]
    faces = [tuple(p.vertices) for p in me.polygons]
    surface = Surface(old, faces)
    smooth = [n.vector.copy() for n in me.vertex_normals]
    S = Shape(head, cut)
    i0, i1, j0, j1 = _grid_block(head, S, segments)
    # the border of the left block, and its mirror
    left = [(i0, j) for j in range(j0, j1)] + [(i, j1) for i in range(i0, i1)] + [(i1, j) for j in range(j1, j0, -1)] + [(i, j0) for i in range(i1, i0, -1)]
    right = [(i, (segments - j) % segments) for i, j in left]
    inside = {i * segments + j for i in range(i0 + 1, i1) for j in range(j0 + 1, j1)}
    inside |= {i * segments + (segments - j) % segments for i in range(i0 + 1, i1) for j in range(j0 + 1, j1)}
    taken = {i * segments + j for i in range(i0, i1) for j in range(j0, j1)}                   # grid face i, j
    taken |= {i * segments + (segments - j - 1) % segments for i in range(i0, i1) for j in range(j0, j1)}
    keep = [v for v in range(len(old)) if v not in inside]
    new_of = {v: n for n, v in enumerate(keep)}
    points = [old[v] for v in keep]
    F = [tuple(new_of[v] for v in f) for n, f in enumerate(faces) if n not in taken]
    ts = _rim_params((j1 - j0, i1 - i0, j1 - j0, i1 - i0))
    border = [old[i * segments + j] for i, j in left]
    eye = Eye(S, surface, ts)
    loops = _loops(eye, ts, border, 1.0)
    made, wall = {}, {}
    for s, side, block in ((1, 'L', left), (-1, 'R', right)):
        rings = [[new_of[i * segments + j] for i, j in block]]
        for ring in loops:
            start = len(points); points += [Vector((s * p.x, p.y, p.z)) for p in ring]; rings.append(list(range(start, len(points))))
        n = len(block)
        for k, (a, b) in enumerate(zip(rings, rings[1:])):
            for i in range(n):
                if k >= len(_OUT) + 1: wall[len(F)] = (k - len(_OUT) - 1, i)      # the lid's thickness: row from the rim back, place round it
                q = (a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])
                F.append(q if s > 0 else q[::-1])
        made[side] = rings
    world = [head.at + p * head.size for p in points]
    new = bpy.data.meshes.new(me.name + ' sockets')
    new.from_pydata(world, [], F)
    new.polygons.foreach_set('use_smooth', [True] * len(new.polygons))
    for mat in me.materials: new.materials.append(mat)
    # the lids move over the eye with the shape keys: toon.round_normals shades them as the skin that was there, not as the turned-in margin.
    # The normals are those of the old mesh, interpolated over its faces, so that a shadow's edge runs past the eye as it did
    def old_normal(x, z):
        p, _, n, _ = surface.tree.ray_cast(Vector((x, -3, z)), Vector((0, 1, 0)))
        if p is None: p, _, n, _ = surface.tree.find_nearest(Vector((x, -.3, z)))
        weights = poly_3d_calc([old[v] for v in faces[n]], p)
        return sum((smooth[v] * w for v, w in zip(faces[n], weights)), Vector()).normalized()
    normals = [(0, 0, 0)] * len(world)
    for side in 'LR':
        for ring in made[side]:
            for i in ring: normals[i] = old_normal(points[i].x, points[i].z)
    uv = [layer.name for layer in me.uv_layers]
    name = me.name; head.mesh.data = new; bpy.data.meshes.remove(me); new.name = name
    new.attributes.new('skin normal', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', [c for n in normals for c in n])
    new.update(); bpy.context.view_layer.update()
    head.shape = points
    head.socket = dict(cut=cut, shape=S, surface=surface, ts=ts, border=border, rings=made, rim=len(_OUT) + 1, block=(i0, i1, j0, j1), wall=wall, built=False)
    for layer in uv:
        if layer == 'face mm': head.uv_mm(layer)
    return head


def _cut_of(cut):
    if isinstance(cut, str):
        if cut not in CUTS: raise ValueError(f'socket: no cut of eye called {cut!r}. There are: {", ".join(CUTS)}')
        return CUTS[cut]
    missing = [k for k in CUTS['soft'] if k not in ('tufts', 'stand', 'dish') and k not in (cut or {})]
    if missing: raise ValueError(f'socket: a cut of your own needs every number of one in CUTS, such as dict(eye_set.CUTS["soft"], high=.14); it has no {", ".join(missing)}')
    return {**cut, 'iris': tuple(cut['iris'])}                 # a saved one comes back with a list


def _untouched(head):
    """The sockets are cut into the head as it was built: anything done to the mesh since would be lost, so it is refused."""
    o = head.mesh; me = o.data
    if max(abs(o.matrix_world[r][c] - (r == c)) for r in range(4) for c in range(4)) > 1e-6: raise ValueError('socket: this head has been moved, turned or scaled as an object. Cut the eyes first and move the head and its parts together afterwards, or build it at the place with at=')
    if len(me.vertices) != len(head.shape) or max((v.co - (head.at + p * head.size)).length for v, p in zip(me.vertices, head.shape)) > 1e-5 * head.size:
        raise ValueError('socket: the mesh of this head has been edited since it was built, and cutting would undo that. Cut the eyes first, then edit')
    if me.has_custom_normals: raise ValueError('socket: this head has normals of its own (toon.round_normals?), which cutting would lose. Cut the eyes first, then shade it')
    extra = [g.name for g in o.vertex_groups] + [u.name for u in me.uv_layers if u.name != 'face mm'] + (['material indices'] if any(p.material_index for p in me.polygons) else [])
    if extra: raise ValueError(f'socket: cutting would lose what was put on this mesh ({", ".join(extra[:4])}). Cut the eyes first, then add it')


# ------------------------------------------------------------------ what stands in the sockets
def _columns(n, x0, x1, low, up):
    """n + 1 columns from x0 to x1, closer toward both ends, each (x, low, up) with up never under low."""
    out = []
    for i in range(n + 1):
        x = _mix(x0, x1, .5 - .5 * math.cos(math.pi * i / n))
        lo, hi = low(x), up(x)
        if hi < lo: lo = hi = (lo + hi) / 2
        out.append((x, lo, hi))
    return out


def _sheet(columns, y, rows):
    """Points and faces of a sheet given as upright columns, y(x, z) deep."""
    V, m = [], rows + 1
    for x, lo, hi in columns:
        for r in range(m):
            z = _mix(lo, hi, r / rows); V.append(Vector((x, y(x, z), z)))
    F = [(i * m + r, (i + 1) * m + r, (i + 1) * m + r + 1, i * m + r + 1) for i in range(len(columns) - 1) for r in range(rows)]
    return V, F


class Eye:
    """The parts of one eye in head units, the character's left, for any state: open (1 open, 0 shut) and look (-1 to 1 across and up).
    parts() gives {name: (material, points, faces)}, with the same points in the same order in every state, so that a state is a shape key."""

    def __init__(self, S, surface, ts):
        self.S, self.surface, self.ts = S, surface, ts
        S, k = self.S, self.S.k
        self.resting = S
        # the iris plate: upright, turned outward about as the face is there, behind the skin of the opening's middle part
        x0, x1 = S.x(-.65), S.x(.65)
        self.slope = max(0.0, min(.43, (self.surface.y(x1, S.cz) - self.surface.y(x0, S.cz)) / (x1 - x0) * .90))
        inside = []
        for i in range(25):
            u = -.74 + 1.48 * i / 24
            for r in range(9):
                z = _mix(S.lower(u), S.upper(u), r / 8)
                inside.append(self.surface.y(S.x(u), z) - self.slope * (S.x(u) - S.cx))
        inside.sort()
        self.depth = inside[int(len(inside) * .97)] + .016 * k      # deep: two look keys add up, and each holds only its own points behind the skin

    def plate(self, x, z): return self.depth + self.slope * (x - self.S.cx)

    def resting_shadow(self, x):
        S = self.resting; u = max(-1.0, min(1.0, S.u(x)))
        return S.upper(u) - (.020 + .020 * (1 - u * u) ** .7) * S.k

    def white_edge(self, t, open):
        x, z, _ = _rim(self.S, t, open)
        n = _outward(self.S, x, z)
        g = .012 * self.S.k * (.3 + .7 * open)
        return x + n.x * g, z + n.y * g

    def white(self, x, z):
        """The white's depth: a hollow bowl behind the iris plate, 2 mm behind it at the nose and 10 mm at the outer side, whose edge turns
        forward to the rim behind the skin."""
        S, k = self.S, self.S.k
        u = S.u(x); v = (z - S.cz) / (S.b * 1.12)
        r = min(1.0, math.hypot(u / 1.06, v))
        skin = self.surface.y(x, z)
        deep = max(self.plate(x, z) + _mix(.008, .040, _ease((u + .7) / 1.5)) * k, skin + S.cut.get('dish', .25) * 2 * S.b)
        rim = skin + .014 * k
        return max(_mix(deep, rim, r ** 4), rim - .002 * k, self.plate(x, z) + .004 * k)

    def shadow(self, x, open):
        """Where the lid's shadow ends: one soft arc under the upper lid, over the top third of the white."""
        S = self.S; u = max(-1.0, min(1.0, S.u(x)))
        return S.upper(u, open) - (.020 + .020 * (1 - u * u) ** .7) * S.k * max(open, .05)

    def parts(self, open=1.0, look=(0, 0), lit=1):
        """lit: -1 puts the lights on the other side of the iris, in the eye's own x."""
        S, k, P = self.S, self.S.k, {}
        up = lambda x, by=0.0: S.upper(S.u(x), open) + by * k
        lo = lambda x, by=0.0: S.lower(S.u(x), open) - by * k
        # the white, and on it the lid's shadow: one sheet in two colours that meet on a soft arc following the lid, over its top third.
        # It runs a little past the opening on every side, behind the lids
        def arc(x): return self.shadow(x, open)
        # its boundary is the very curve on which the lid's wall ends, so that there is nothing to look past between the two
        edge = [(t, *self.white_edge(t, open)) for t in self.ts]
        def side(chosen):
            line = sorted((x, z) for t, x, z in edge if chosen(t))
            def at(x):
                for (x0, z0), (x1, z1) in zip(line, line[1:]):
                    if x <= x1: return _mix(z0, z1, max(0.0, (x - x0) / (x1 - x0))) if x1 > x0 else z1
                return line[-1][1]
            return at
        left, right = min(edge, key=lambda p: p[1]), max(edge, key=lambda p: p[1])
        high, low = side(lambda t: t <= .5001 or t == left[0] or t == right[0]), side(lambda t: t >= .4999 or t == left[0] or t == right[0])
        span = (left[1], right[1])
        split = lambda x: min(max(arc(x), low(x) + .02 * (high(x) - low(x))), high(x) - .02 * (high(x) - low(x)))      # neither sheet has a column of no height
        P['eye white'] = ('white', *_sheet(_columns(56, *span, low, split), self.white, 10))
        P['eye shade'] = ('shade_white', *_sheet(_columns(56, *span, split, high), self.white, 8))
        # the iris and what is drawn on it, each a thin layer in front of the one before. To look, it slides along its plate. It does not turn
        # as a ball would: turned, its far side went behind the white, and two look keys together put its near side through the lids
        shrink = 1 - .14 * S.small
        iw, ih = (v * k / 2 * shrink for v in S.cut['iris'])
        ix = S.cx - .003 * k + look[0] * .019 * k
        whole, rest = ih / shrink, self.resting
        iz = rest.upper(rest.u(S.cx - .003 * k)) + S.cut['cut'] * 2 * whole - whole + look[1] * .014 * k       # the upper lid cuts it
        def depth(x, z):
            return max(self.plate(x, z), self.surface.y(x, z) + .0075 * k)   # behind the skin by more than its layers stand forward
        # nothing here is cut to the opening: the lids and the skin hide what lies behind them, and so no two keys can tear a part apart
        def oval(name, mat, ox, oz, a, b, level, cut_low=None, rows=8, cols=24):
            X, Z = ix + ox * iw, iz + oz * ih
            half = lambda x: b * ih * math.sqrt(max(0.0, 1 - ((x - X) / (a * iw)) ** 2))
            low = lambda x: max(Z - half(x), cut_low(x) if cut_low else -9)
            columns = _columns(cols, X - a * iw, X + a * iw, low, lambda x: Z + half(x))
            P[name] = (mat, *_sheet(columns, lambda x, z: depth(x, z) - level * .0007, rows))
        oval('iris ring', 'iris_ring', 0, 0, 1, 1, 0)
        oval('iris', 'iris', 0, -.015, .88, .89, 1)
        oval('iris low', 'iris_low', 0, -.40, .74, .52, 2)
        oval('iris glow', 'iris_glow', 0, -.64, .52, .21, 3, rows=4)
        oval('pupil', 'pupil', 0, .02, .38, .40, 5)
        oval('iris shade', 'shade_iris', 0, 0, 1, 1, 6, cut_low=lambda x: arc(x) + .002 * k, rows=5)

        def dot(name, ox, oz, a, b, turn=0.0, n=20):
            X, Z = ix + ox * lit * iw, iz + oz * ih; c, s = math.cos(turn * lit), math.sin(turn * lit)
            ring = []
            for i in range(n):
                t = 6.283185 * i / n; p, q = a * iw * math.cos(t), b * ih * math.sin(t)
                x, z = X + p * c - q * s, Z + p * s + q * c
                ring.append(Vector((x, depth(x, z) - .0050, z)))
            mid = sum(ring, Vector()) / n
            P[name] = ('glint', [mid] + ring, [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)])
        dot('glint', -.40, .22, .23, .19, .5)
        dot('glint low', .42, -.46, .10, .09)
        dot('glint dot', .22, -.62, .050, .045)
        P.update(self.lids(open))
        return P

    # -------------------------------------------------------------- lashes, fold
    def _ribbon(self, name, mat, spine, P, closed_ends=True):
        """A band through rows of points (low edge, ..., high edge), ending in a point at both ends."""
        m = len(spine[0])
        V = [p for row in spine for p in row]
        F = [(i * m + r, (i + 1) * m + r, (i + 1) * m + r + 1, i * m + r + 1) for i in range(len(spine) - 1) for r in range(m - 1)]
        P[name] = (mat, V, F)

    def lids(self, open=1.0):
        S, k, P, cut = self.S, self.S.k, {}, self.S.cut
        heavy, reach = cut['heavy'] * k, cut['lash'] * k
        on = lambda x, z, out: Vector((x, self.surface.y(x, z) - out * k, z))
        shut = 1 - open
        # the upper lash: a thick band along the rim, thickest over the outer third, ending in one tapered point that turns down and out
        knots = [(-.96, .05), (-.70, .26), (-.30, .50), (.10, .70), (.40, .93), (.65, 1.0), (.85, .93), (1.0, .76)]
        def weight(u):
            for (a, x), (b, y) in zip(knots, knots[1:]):
                if u <= b: return _mix(x, y, (u - a) / (b - a)) if u >= a else x
            return knots[-1][1]
        end = S.upper(1.0, open)
        slope = max(-.9, min(.55, (end - S.upper(.90, open)) / (.10 * S.a)))       # the tail goes on as the lid arrives at the corner
        rows = []
        for i in range(33):
            if i <= 25:
                u = -.96 + 1.96 * i / 25
                x, z, w = S.x(u), S.upper(u, open), weight(u) * heavy
                proud = _ease((u + .9) / 1.2)                     # close to the skin at the nose, standing off it outward
                mid = z
            else:
                t = (i - 25) / 7; proud = 1 - .5 * t
                x = S.x(1) + reach * t
                w = .76 * heavy * (1 - t) ** 1.15
                z = end + slope * (x - S.x(1)) * (1 - .55 * t * open) - .008 * open * k * t * t + .010 * shut * k * t      # open: out, then down; shut: straight on and up
            lowz = z - .0065 * k * min(1.0, w / (.3 * heavy + 1e-9))
            out = lambda a, b: a + (b - a) * proud * cut.get('stand', 1.0)
            rows.append([on(x, lowz, out(.0025, .0050)), on(x, lowz + w * .16, out(.0050, .0125)), on(x, z + w * .62, out(.0050, .0115)), on(x, z + w, out(.0025, .0045))])
        self._ribbon('lash', 'lash', rows, P)
        # two small points above its end, and a thin short one at the corner by the nose
        V, F = [], []
        def point(a, b, tip, bend):
            nonlocal V, F
            tip = ((a + b) / 2).lerp(tip, _ease(open * 1.4))      # a shutting eye draws them in: its lash ends in one clean point
            half = ((a + b) / 2).lerp(tip, .55) + bend
            n = len(V)
            V += [a, b, half + (b - a) * .22, half + (a - b) * .22, tip]
            F += [(n, n + 1, n + 2, n + 3), (n + 3, n + 2, n + 4)]
        for u, dx, dz in ((.68, .016, .019), (.90, .020, .014)) if cut.get('tufts', True) else ():
            w = weight(u) * heavy
            a, b = (on(S.x(u + d), S.upper(min(1, u + d), open) + w * .80, .0135) for d in (-.07, .07))
            tip = on(S.x(u) + dx * k, S.upper(u, open) + w * .90 + dz * k * (open - .7 * shut), .0175)
            point(a, b, tip, Vector((.001 * k, 0, -.002 * k * (open - shut))))
        if cut.get('tufts', True):
            a, b = (on(S.x(-.96 + d), S.upper(-.96 + d, open) + .001 * k, .0055) for d in (.0, .10))
            point(a, b, on(S.x(-.96) - .005 * k * open, S.upper(-.96, open) - .003 * k * open, .0045), Vector((0, 0, .001 * k * open)))
        if V: P['lash tufts'] = ('lash', V, F)
        # the lower lash: one thin line on the outer half, at the inner edge of the lid's thickness so that no strip of skin parts it from the
        # white (short ticks in its place were tried and read as crumbs)
        rows = []
        for i in range(17):
            t = i / 16; u = .02 + .93 * t
            w = .0065 * k * math.sin(math.pi * min(1, t * .86 + .02)) ** .8 * (t * .7 + .3) * open
            x, z = S.x(u), S.lower(u, open) + .0010 * k * open
            rows.append([on(x, z - w, .004), on(x, z - w * .45, .0085), on(x, z + .0014 * k * open, .004)])
        self._ribbon('lower lash', 'lash', rows, P)
        # the fold of the lid
        rows = []
        for i in range(19):
            t = i / 18; u = -.48 + 1.22 * t
            w = .0050 * k * math.sin(math.pi * t) ** .7
            z = S.upper(u, open) + weight(u) * heavy * open + (.017 - .004 * t) * k
            rows.append([on(S.x(u), z - w / 2, .0030), on(S.x(u), z + w / 2, .0030)])
        self._ribbon('fold', 'fold', rows, P)
        return P


def _object(head, name, V, F, material, side):
    s = 1 if side == 'L' else -1
    W = [head.at + Vector((s * p.x, p.y, p.z)) * head.size for p in V]
    o = build.add(f'{name}.{side}', W, F if s > 0 else [f[::-1] for f in F], material=material)
    return o


def materials(m=None):
    """The materials of the eyes: what m gives, and for the rest flat colours, those of _DERIVED made from the given iris and white."""
    m = dict(m or {})
    for name, colour in COLOURS.items():
        if name in m: continue
        source, factor, whiten = _DERIVED.get(name, (None, None, 0))
        linear = _colour_of(m[source]) if m.get(source) is not None else None
        if m.get(source) is not None and linear is None:
            print(f'eye_set: the colour of your {source!r} material cannot be read (a picture, or nodes of its own), so what is drawn in its shades keeps the kit\'s: give {", ".join(k for k, v in _DERIVED.items() if v[0] == source and k not in m)} as well')
        if linear is not None:
            seen = [12.92 * c if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055 for c in linear]
            seen = [min(1.0, c * f) for c, f in zip(seen, factor)]
            colour = '#' + ''.join(f'{round(255 * (c + (1 - c) * whiten)):02x}' for c in seen)
        m[name] = _flat('eye ' + name.replace('_', ' '), colour)
    return m


def _colour_of(mat):
    """A material's colour, linear: from its surface node where that is a plain one, else the viewport colour where one was set. None: unknown."""
    nt = mat.node_tree
    out = nt and next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output and n.inputs['Surface'].is_linked), None)
    if out:
        node = out.inputs['Surface'].links[0].from_node
        socket_ = node.inputs.get({'BSDF_PRINCIPLED': 'Base Color', 'EMISSION': 'Color', 'BACKGROUND': 'Color', 'BSDF_DIFFUSE': 'Color'}.get(node.type, ''))
        if socket_ is not None: return None if socket_.is_linked else list(socket_.default_value[:3])
    seen = list(mat.diffuse_color[:3])
    return None if all(abs(c - .8) < 1e-4 for c in seen) else seen


def _flat(name, colour):
    """A flat material of the kit's own. One made before for the same name and colour is used again as it is now, edits and all; a material
    of yours that happens to have the name is left alone."""
    for mat in bpy.data.materials:
        if mat.get('eye_set') == name + colour: return mat
    mat = bpy.data.materials.new(name)
    if hasattr(mat, 'use_nodes') and not mat.use_nodes: mat.use_nodes = True
    c = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c] + [1]
    nt = mat.node_tree; nt.nodes.clear()
    out, bg = nt.nodes.new('ShaderNodeOutputMaterial'), nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Color'].default_value = c; nt.links.new(bg.outputs[0], out.inputs['Surface']); mat.diffuse_color = c
    mat['eye_set'] = name + colour
    return mat


def _wall(head, eye, m):
    """Colours the lid's thickness, faces of the head's own mesh: dark as the lash under the upper lid (dying away toward the nose, where a
    block reads as a hole), then the white's colours back to the white, their shadow running on as one arc from the white onto the wall."""
    me = head.mesh.data; d = head.socket; S = eye.resting; ts = d['ts']; n = len(ts)
    if not me.materials: me.materials.append(None)
    slot = {}
    for name in ('lash', 'shade_white', 'white'):
        if m[name].name not in me.materials: me.materials.append(m[name])
        slot[name] = me.materials.find(m[name].name)
    for face, (row, i) in d['wall'].items():
        t = ts[i] + ((ts[(i + 1) % n] - ts[i] + .5) % 1 - .5) / 2
        x, z, _ = _rim(S, t % 1, 1.0)
        if row == 0:
            if t % 1 <= .5001 and S.u(x) > -.45: me.polygons[face].material_index = slot['lash' if S.u(x) < .45 else 'shade_white']     # dark to the corner it reads as a block from the side
            continue
        out = _outward(S, x, z); x, z = x + out.x * .012 * S.k, z + out.y * .012 * S.k       # the white's edge there, as white_edge has it
        shaded = z > eye.resting_shadow(x) - .0065 * S.k * (_WALL - row) - .0025 * S.k
        me.polygons[face].material_index = slot['shade_white' if shaded else 'white']


def eye_set(head, m=None, cut=None, look=(0, 0), brow=True, brow_tilt=6, light='left'):
    """Both eyes, set into the head: cuts the sockets if the head has none yet (cut: 'soft' (the standard), 'almond', 'narrow'), then builds the
    white, the iris plate, highlights, the lids' shadow, lashes, the fold and the brows. m: materials by the names of COLOURS; what it
    leaves out is a flat colour. look: (-1..1, -1..1), where the eyes look, toward +x and up. light: the side the highlights stand on in both
    eyes, as the viewer sees it, 'left' or 'right': the side the light comes from. Returns the objects."""
    if light not in ('left', 'right'): raise ValueError(f"eye_set: light={light!r} is 'left' or 'right', as the viewer sees it")
    if not (isinstance(look, (tuple, list)) and len(look) == 2 and all(-1 <= v <= 1 for v in look)): raise ValueError(f'eye_set: look={look!r} is (across, up), each from -1 to 1')
    if cut is not None: cut = _cut_of(cut)
    if not getattr(head, 'socket', None): socket(head, cut or getattr(head, 'eye_cut', None) or 'soft')
    elif head.socket['built']: raise ValueError('eye_set: this head has its eyes already; build a new head for other eyes')
    elif cut is not None and cut != head.socket['cut']: raise ValueError('eye_set: the sockets of this head were cut for another eye')
    m = materials(m)
    eye = Eye(head.socket['shape'], head.socket['surface'], head.socket['ts']); made = []
    _wall(head, eye, m); head.socket.update(built=True, light=1 if light == 'left' else -1)
    for s, side in ((1, 'L'), (-1, 'R')):
        for name, (mat, V, F) in eye.parts(look=(look[0] * s, look[1]), lit=s * head.socket['light']).items():
            made.append(_object(head, name, V, F, m[mat], side))
    if brow: made += _brows(head, m['brow'], brow_tilt)
    return made


# ------------------------------------------------------------------ expressions
# the eye keys: name -> (which eyes, open, look, mood). look is toward +x (the character's left) and up
EYE_KEYS = {'blink.L': ('L', 0.0, (0, 0), {}), 'blink.R': ('R', 0.0, (0, 0), {}),
            'happy.L': ('L', 0.0, (0, 0), {'arch': -.75}), 'happy.R': ('R', 0.0, (0, 0), {'arch': -.75}),
            'surprise.L': ('L', 1.0, (0, 0), {'wide': 1.0, 'small': 1.0}), 'surprise.R': ('R', 1.0, (0, 0), {'wide': 1.0, 'small': 1.0}),
            'angry.L': ('L', 1.0, (0, 0), {'angry': 1.0}), 'angry.R': ('R', 1.0, (0, 0), {'angry': 1.0}),
            'look left': ('LR', 1.0, (1, 0), {}), 'look right': ('LR', 1.0, (-1, 0), {}), 'look up': ('LR', 1.0, (0, 1), {}), 'look down': ('LR', 1.0, (0, -1), {})}


def _key(o, name, points):
    if not o.data.shape_keys: o.shape_key_add(name='Basis', from_mix=False)
    k = o.shape_key_add(name=name, from_mix=False); k.value = 0
    for i, p in enumerate(points): k.data[i].co = p
    o.data.update()


def add_keys(head, objects, look=(0, 0)):
    """Shape keys on the parts from eye_set and on the head's lids: EYE_KEYS. The head's own mesh carries the lids, so it must be
    among what figure.express is given."""
    d = head.socket
    eye = Eye(d['shape'], d['surface'], d['ts'])
    by = {o.name.split('.')[0] + '.' + ('L' if '.L' in o.name else 'R'): o for o in objects if not o.name.startswith('brow')}
    for name, (sides, open, gaze, mood) in EYE_KEYS.items():
        other = copy.copy(eye); other.S = eye.S.mood(**mood)
        gazing = name.startswith('look')
        for side in sides:
            s = 1 if side == 'L' else -1
            for part, (_, V, _) in other.parts(open, ((gaze[0] or look[0]) * s, gaze[1] or look[1]), lit=s * d['light']).items():
                o = by[part + '.' + side]
                inner = part.startswith(('iris', 'pupil', 'glint'))
                if gazing != inner and not (inner and mood.get('small')): continue      # looking moves the iris, lids move the rest
                _key(o, name, [head.at + Vector((s * p.x, p.y, p.z)) * head.size for p in V])
        if gazing: continue
        points = [v.co.copy() for v in head.mesh.data.vertices]
        loops = _loops(other, d['ts'], d['border'], open)
        for side in sides:
            s = 1 if side == 'L' else -1
            for ring, loop in zip(d['rings'][side][1:], loops):
                for i, p in zip(ring, loop): points[i] = head.at + Vector((s * p.x, p.y, p.z)) * head.size
        _key(head.mesh, name, points)


def expressions(head, m=None, eye={}, lips={}):
    """The face of a head with sockets, with shape keys, in place of eye_set() and figure.mouth(): EYE_KEYS, 'brows up', 'brows angry',
    'brows sad' and the mouth's keys of figure.expressions (the mouth is drawn here). eye: settings for eye_set. Returns the parts, the head's
    mesh first (its lids move): figure.express(parts, {'blink.L': 1, 'smile': .5}) sets a face. The keys leave in a .glb as morph targets."""
    if lips: raise ValueError('eye_set.expressions: the mouth here takes no settings; set the head\'s mouth_z, mouth_width and mouth_curve')
    odd = sorted(set(eye) - {'cut', 'look', 'brow', 'brow_tilt', 'light'})
    if odd: raise ValueError(f'eye_set.expressions: eye= takes cut, look, brow, brow_tilt and light, not {", ".join(odd)}. The drawn eye\'s settings (open, width ...) do not apply to eyes set into the head')
    m = dict(m or {}); eye = dict(eye)
    made = eye_set(head, m, **eye)
    add_keys(head, made, eye.get('look', (0, 0)))
    brows = [o for o in made if o.name.startswith('brow')]
    tilt = eye.get('brow_tilt', 6)
    for name, turn, rise in (('brows up', 0, .045), ('brows angry', -24, -.010), ('brows sad', 22, .012)):
        for other in _brows(head, materials(m)['brow'], tilt + turn, rise) if brows else ():
            o = next(o for o in brows if o.name[:6] == other.name[:6])
            _key(o, name, [v.co for v in other.data.vertices])
            old = other.data; bpy.data.objects.remove(other); bpy.data.meshes.remove(old)
    made += _mouth(head, materials(m))
    return [head.mesh] + made


def _mouth(head, m):
    """The mouth of expressions(): a shallow curve whose ends turn up, and for the open keys a rounded opening with a tongue. Its keys are
    those of figure.expressions: smile, sad, open, wide, round."""
    F = head.face; z, wide, curve = F['mouth_z'], F['mouth_width'], F['mouth_curve']
    n = 24

    def shape(smile, width, opened):
        def middle(u): return z + smile * .0065 * (u * u - .35) + smile * .0035 * u ** 6
        high = opened * .048 * width / .07
        def bulge(u): return math.sqrt(max(0.0, 1 - u * u))
        U = [-math.cos(math.pi * i / n) for i in range(n + 1)]
        top = lambda u: middle(u) * (1 - min(1.0, opened)) + (z + smile * .002) * min(1.0, opened) + high * .36 * bulge(u)
        bottom = lambda u: top(u) - high * bulge(u)
        on = lambda u, v, lift: head.on_face(u * width / 2, v, lift if opened > 0 or lift == .0016 else -.006)
        line = [on(u, top(u) + s * (.0024 * (1 - u ** 4) + .0004), .0016) for u in U for s in (-1, 1)]
        inside = [on(u * .96, bottom(u) + (top(u) - bottom(u)) * r / 4, .0008) for u in U for r in range(5)]
        tongue = [on(u * .66, bottom(u * .66) + (top(u * .66) - bottom(u * .66)) * .46 * bulge(u) * r / 3, .0035) for u in U for r in range(4)]
        return {'mouth': line, 'mouth inside': inside, 'mouth tongue': tongue}
    grid = lambda rows: [(i * rows + r, (i + 1) * rows + r, (i + 1) * rows + r + 1, i * rows + r + 1) for i in range(n) for r in range(rows - 1)]
    rest = shape(curve, wide, 0.0)
    made = [build.add(name, rest[name], grid(rows), material=m[mat]) for name, rows, mat in (('mouth', 2, 'line'), ('mouth inside', 5, 'inside'), ('mouth tongue', 4, 'tongue'))]
    for o in made:
        if sum(p.normal.y for p in o.data.polygons) > 0: o.data.flip_normals()
    for name, given in (('smile', (1.5, wide * 1.15, 0.0)), ('sad', (-1.3, wide * .9, 0.0)), ('open', (curve, wide * .95, 1.0)), ('wide', (curve, wide * 1.6, .25)), ('round', (0.0, wide * .78, 1.15))):
        other = shape(*given)
        for o in made: _key(o, name, other[o.name.split('.')[0]])
    return made


def _brows(head, material, tilt, rise=0.0):
    S, F = Shape(head, head.socket['cut']), head.face; k = S.k
    bz = S.cz + S.b + .040 * k + F['brow_height'] * .22 + rise * k; bt = math.tan(math.radians(tilt))
    return [head.stroke('brow.' + side, [(s * (S.cx + (u - .02) * S.a * 1.12), bz - u * u * .016 * k - u * .5 * bt * S.a * 2) for u in (-1, -.4, .3, 1)],
                        [w * F['brow_weight'] for w in (.0035, .0150, .0125, .0015)], material, .004) for s, side in ((1, 'L'), (-1, 'R'))]


# ------------------------------------------------------------------ the face in clay: jaw, cheek, nose, neck
# the jaw line seen from the side: (y, z) from the chin back to its corner under the ear and up to the lobe, on the standard head
JAW = ((-.335, .012), (-.25, .062), (-.12, .130), (-.020, .185), (.030, .250), (.055, .340))


def _jaw_z(y):
    if y <= JAW[0][0]: return JAW[0][1]
    for (a, z), (b, w) in zip(JAW, JAW[1:]):
        if y <= b: return _mix(z, w, (y - a) / (b - a))
    return JAW[-1][1]


# The depth of the face below the eyes and beside them, in hundredths of the head's height behind the middle of the brow line (z .55); minus
# stands in front of it. Per distance from the middle line x, (height z, depth); None: as the head was. The proportions were measured on two
# free VRoid models (CC0) and rounded: at every height under the eyes the depth only grows from the middle outward, the nose is a small wedge
# over several rows, the chin keeps up with the lips, and the sides come forward so that the face is not round. No surface of theirs is copied.
BROW = .55
SLACK = 1.5e-3      # how far the thin plate may miss the table: more is smoother
# The middle line itself, closer than the table: the bridge a shallow hollow, deepest at the eyes, into a small rounded tip turned up a little,
# a short underside back to the lip, one small swell of the lips and a round chin
MIDDLE = ((.004, 8.8), (.012, 7.4), (.026, 5.7), (.042, 4.3), (.058, 3.4), (.076, 2.9), (.094, 2.9), (.112, 3.0), (.128, 2.4), (.142, 1.8), (.156, 1.6),
          (.172, 1.5), (.19, 1.2), (.206, .9), (.218, .4), (.232, -.8), (.244, -2.2), (.254, -2.7), (.264, -2.5), (.276, -1.6), (.29, -.4), (.31, .9),
          (.34, 2.2), (.37, 2.8), (.41, 2.5), (.47, 1.2), (.55, .0))
DEPTH = (
    (.00, ((.015, None), (.04, 4.4), (.075, 2.9), (.11, 3.0), (.14, 1.8), (.17, 1.5), (.21, .7), (.255, -2.7), (.29, -.2), (.34, 2.2), (.39, 2.7), (.47, None), (.62, None), (.76, None))),
    (.03, ((.015, None), (.04, 4.8), (.075, 3.4), (.11, 3.3), (.14, 2.4), (.17, 2.1), (.21, 1.6), (.255, -.8), (.29, .9), (.34, 2.8), (.39, 3.2), (.47, None), (.62, None), (.76, None))),
    (.06, ((.015, None), (.04, 5.9), (.06, 4.8), (.10, 4.1), (.14, 3.4), (.175, 3.0), (.21, 2.7), (.26, 2.4), (.31, 2.7), (.36, 3.8), (.39, 3.9), (.47, None), (.62, None), (.76, None))),
    (.12, ((.02, None), (.10, None), (.16, 5.6), (.21, 4.2), (.26, 4.0), (.31, 5.0), (.34, 5.6), (.39, 6.0), (.49, None), (.64, None), (.76, None))),
    (.20, ((.08, None), (.16, 15.5), (.21, 9.4), (.26, 7.9), (.31, 8.2), (.36, 8.8), (.41, 9.2), (.52, None), (.64, None), (.76, None))),
    (.28, ((.14, None), (.21, 18.0), (.31, 15.5), (.40, 14.4), (.50, 12.4), (.58, 13.6), (.70, None), (.78, None))),
    (.355, ((.0, None), (.4, None), (.76, None))),
)

# What evens out the lower face: how far the skin comes forward (+) or goes back (-) after DEPTH, in % of the head's height, at x from the
# middle and z up from the chin. It fills the skin beside mouth and nose, so that chin to nose is one soft mound with no pouch and no shelf,
# brings the lips forward and turns the face back beside the outer corner of the eye
LIFT = (
    (.00, ((.0, 0), (.04, 0), (.08, .2), (.11, .85), (.14, 1.3), (.165, 1.8), (.185, 1.8), (.205, 1.4), (.23, .3), (.26, 0), (.31, -.4), (.36, 0), (.44, 0))),
    (.055, ((.0, 0), (.04, 0), (.08, .2), (.11, 1.1), (.14, 1.8), (.165, 2.3), (.185, 2.3), (.205, 2.0), (.23, 1.4), (.26, .5), (.31, 0), (.36, 0), (.44, 0))),
    (.09, ((.0, 0), (.04, .8), (.08, 1.6), (.11, 2.1), (.14, 2.4), (.17, 2.2), (.20, 1.9), (.23, 1.6), (.26, .9), (.31, 0), (.36, -.4), (.44, 0))),
    (.125, ((.06, 1.5), (.10, 2.6), (.13, 2.6), (.17, 2.0), (.20, 1.6), (.23, 1.1), (.26, .4), (.31, 0), (.36, -.6), (.44, 0))),
    (.16, ((.08, 1.0), (.14, 2.5), (.18, 2.0), (.22, .8), (.26, .1), (.31, -.8), (.36, -1.25), (.44, 0))),
    (.20, ((.12, 0), (.18, 1.4), (.22, .8), (.26, 0), (.31, -2.0), (.36, -2.1), (.44, 0))),
    (.25, ((.15, 0), (.22, 0), (.27, -.6), (.31, -2.0), (.35, -2.8), (.46, 0))),
    (.32, ((.0, 0), (.15, 0), (.25, 0), (.34, 0), (.46, 0))),
)


def _curve(points, t):
    """The y of a curve through points (x, y), rising in x, that does not swing past them."""
    xs, ys = zip(*points)
    if t <= xs[0]: return ys[0]
    if t >= xs[-1]: return ys[-1]
    i = next(i for i in range(len(xs) - 1) if t <= xs[i + 1])
    d = [(ys[k + 1] - ys[k]) / (xs[k + 1] - xs[k]) for k in range(len(xs) - 1)]
    def slope(k):
        if k == 0 or k == len(xs) - 1 or d[k - 1] * d[k] <= 0: return 0.0
        return 2 * d[k - 1] * d[k] / (d[k - 1] + d[k])
    h = xs[i + 1] - xs[i]; u = (t - xs[i]) / h
    return (ys[i] * (1 + 2 * u) * (1 - u) ** 2 + slope(i) * h * u * (1 - u) ** 2 + ys[i + 1] * u * u * (3 - 2 * u) + slope(i + 1) * h * u * u * (u - 1))


def _plate(places, values):
    """A thin plate laid through values at places (x, z), a little slack so that it has no ripples."""
    import numpy as np
    P = np.array(places)
    def kernel(d2): return np.where(d2 > 0, d2 * np.log(np.maximum(d2, 1e-12)), 0.0)
    A = kernel(((P[:, None] - P[None]) ** 2).sum(-1)) + SLACK * np.eye(len(P))
    B = np.column_stack((np.ones(len(P)), P))
    w = np.linalg.solve(np.block([[A, B], [B.T, np.zeros((3, 3))]]), np.concatenate((values, (0, 0, 0))))
    return lambda x, z: float(w[:-3] @ kernel(((P - (x, z)) ** 2).sum(-1)) + w[-3] + w[-2] * x + w[-1] * z)


def _heights(head):
    """The heights of DEPTH, MIDDLE and LIFT are those of the standard head. With its mouth, nose or eyes set elsewhere the clay goes with them:
    two functions, from a height of the tables to the head's and back. A share between chin, mouth, nose, eye line and brow line stays."""
    import figure
    std = figure.CUTS['grown']['face']; names = ('mouth_z', 'nose_z', 'eye_z')
    ours, theirs = [0.0] + [std[n] for n in names] + [BROW, 1.0], [0.0] + [head.face[n] for n in names] + [BROW, 1.0]
    if any(b <= a for a, b in zip(theirs, theirs[1:])): raise ValueError(f'jaw_line: mouth_z, nose_z and eye_z must rise in this order, under the brow line ({BROW})')
    def through(xs, ys):
        def at(t):
            i = next((i for i in range(len(xs) - 2) if t <= xs[i + 1]), len(xs) - 2)
            return ys[i] + (ys[i + 1] - ys[i]) * (t - xs[i]) / (xs[i + 1] - xs[i])
        return at
    return through(ours, theirs), through(theirs, ours)


def _reshape(head):
    """What DEPTH and MIDDLE ask of the face, as two functions of (x, z): how far a place goes back or forward to have the table's depth
    there, and, for the middle of the lower face, the y it should have outright, so that nothing of the old nose and lips is left over."""
    surface = Surface(head.shape, [tuple(p.vertices) for p in head.mesh.data.polygons])
    up_to = _heights(head)[0]
    def front(x, z):                                                                  # z: a height of the tables
        p = surface.tree.ray_cast(Vector((x, -3, up_to(z))), Vector((0, 1, 0)))[0]
        return None if p is None else p.y
    brow = front(0, BROW)
    places, moves, depths = [], [], []
    for x, rows in DEPTH:
        for z, depth in rows:
            was = front(x, z)
            move = 0.0 if was is None or depth is None else brow + depth / 100 - was
            for s in ((x,) if x == 0 else (x, -x)):
                places.append((s, z)); moves.append(move); depths.append(0.0 if was is None else was + move - brow)
    move, depth = _plate(places, moves), _plate(places, depths)

    middle = [(h, d / 100) for h, d in MIDDLE]

    def target(x, z, moved):
        """moved: the y the place has after the move. Over the chin the table is blended in outright; on the chin itself only the middle
        line's own difference is taken, wide, so that the chin stays a round ball."""
        up = _ease((z - .085) / .05)
        here = up * _ease((.15 - abs(x)) / .07) * _ease((.44 - z) / .06)
        outright = brow + depth(x, z) + (_curve(middle, z) - depth(0, z)) * math.exp(-(x / .03) ** 2)
        y = moved + (outright - moved) * here
        was = front(0, z)
        if up < 1 and was is not None:
            y += (1 - up) * (brow + _curve(middle, z) - was - move(0, z)) * math.exp(-(x / .06) ** 2) * _ease((z + .004) / .008)
        return y
    return (lambda x, z: move(x, z) * _ease((.40 - abs(x)) / .06) * _ease((.80 - z) / .14)), target


def _mound(head, points, faces, amount):
    """Takes the small lumps out of the lower face: the skin between chin and nose goes most of the way to one smooth sheet through it, off
    the middle line, whose profile stays."""
    surface = Surface(points, faces)
    up_to, down = _heights(head)
    places, ys = [], []
    for x in (0, .045, .09, .135, .18):
        for z in (.012, .065, .12, .175, .245):
            p = surface.tree.ray_cast(Vector((x, -3, up_to(z))), Vector((0, 1, 0)))[0]
            if p is not None:
                for s in ((x,) if x == 0 else (x, -x)): places.append((s, z)); ys.append(p.y)
    sheet = _plate(places, ys)
    out = []
    for p in points:
        x, y, z = p; mid = head._mid(max(0.0, min(1.0, z))); h = down(z)
        w = _ease((.17 - abs(x)) / .06) * _ease((h - .008) / .025) * _ease((.235 - h) / .04) * (.5 + .5 * _ease((abs(x) - .005) / .025))
        if w and y < mid: y += (sheet(x, h) - y) * w * min(1.0, amount) * _ease((mid - y) / .10)
        out.append(Vector((x, y, z)))
    return out


def _diffuse(head, points, turn, times=500):
    """The turn under the jaw is asked for sharply on the jaw line; passed on from point to point it spreads over many rows and leaves no fold.
    turn: the share of its width each point is to lose. Only behind the widest place of each height, so that the front outline stays, and not at
    the point of the chin, where the skin would cross itself."""
    import numpy as np
    free = np.array([p.y > max(-.22, head._mid(max(0.0, min(1.0, p.z)))) for p in head.shape])
    a, b = np.array([e.vertices[:] for e in head.mesh.data.edges]).T; turn = np.array(turn); n = len(turn)
    degree = np.maximum(1, np.bincount(a, minlength=n) + np.bincount(b, minlength=n))
    for _ in range(times):
        turn = np.where(free, (np.bincount(a, turn[b], n) + np.bincount(b, turn[a], n)) / degree, turn)
    for p, t in zip(points, turn): p.x *= 1 - float(t)


def _even(head, points, faces, amount, sigma=.022):
    """Takes the dents under a few millimetres out of the lower face, which show under a light from one side: the depth as seen from the front
    is blurred over about 5 mm and the skin moved by the difference, forward or back only, least on the middle line, whose profile stays."""
    import numpy as np
    surface = Surface(points, faces); step = .004
    xs, zs = np.arange(-.22, .2201, step), np.arange(-.01, .2901, step)
    D = np.zeros((len(zs), len(xs))); V = np.zeros_like(D)
    for i, z in enumerate(zs):
        for j, x in enumerate(xs):
            hit = surface.tree.ray_cast(Vector((float(x) + 1e-5, -3, float(z) + 1e-5)), Vector((0, 1, 0)))[0]
            if hit is not None and hit.y < head._mid(max(0.0, min(1.0, float(z)))) - .03: D[i, j], V[i, j] = hit.y, 1
    r = int(3 * sigma / step); k = np.exp(-.5 * (np.arange(-r, r + 1) * step / sigma) ** 2)
    def blur(a):
        for axis in (0, 1): a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, r), k, 'valid'), axis, a)
        return a
    def smooth(a): return blur(a * V) / np.maximum(blur(V), 1e-9)
    G = smooth(D); C = (G + smooth(D - G) - D) * V                # blurred twice over, so that a curved face keeps its curve
    C = (C + C[:, ::-1]) / 2                                          # the two sides alike, to the last digit
    out = []
    for p in points:
        x, y, z = p; mid = head._mid(max(0.0, min(1.0, z)))
        w = _ease((.17 - abs(x)) / .05) * _ease((z - .004) / .03) * _ease((.235 - z) / .04) * (.3 + .7 * _ease((abs(x) - .005) / .03))
        if w and y < mid:
            fx, fz = (x - xs[0]) / step, (z - zs[0]) / step; j, i = int(fx), int(fz)
            if 0 <= i < len(zs) - 1 and 0 <= j < len(xs) - 1:
                a, b = fx - j, fz - i
                d = (C[i, j] * (1 - a) + C[i, j + 1] * a) * (1 - b) + (C[i + 1, j] * (1 - a) + C[i + 1, j + 1] * a) * b
                y += float(d) * w * min(1.0, amount) * _ease((mid - y - .03) / .08)
        out.append(Vector((x, y, z)))
    return out


def _moved(head, by):
    """What the clay added at any angle round the head and height, from what it added at the points of the head's grid: head.point() adds it,
    so that hair and what else stands on the skin stands on this one."""
    grid = head._grid
    segments = next(i for i in range(1, len(grid)) if grid[i][1] != grid[0][1])
    angles, heights = [a for a, _ in grid[:segments]], [z for _, z in grid[::segments]]

    def at(a, z):
        a = angles[0] + (a - angles[0]) % (2 * math.pi)
        j = bisect.bisect_right(angles, a) - 1
        t = (a - angles[j]) / ((angles[j + 1] if j + 1 < segments else angles[0] + 2 * math.pi) - angles[j])
        i = max(0, min(len(heights) - 2, bisect.bisect_right(heights, z) - 1))
        u = max(0.0, min(1.0, (z - heights[i]) / (heights[i + 1] - heights[i])))
        low, high = (by[r * segments + j].lerp(by[r * segments + (j + 1) % segments], t) for r in (i, i + 1))
        return low.lerp(high, u)
    return at


def jaw_line(head, amount=1.0):
    """The face of a head from cuts in clay: a jaw line from under the ear to the chin, under which the skin turns in toward the neck, and
    the front of the face given the depths of DEPTH (a small wedge of a nose, cheeks that fall away outward and no hollow beside the nose,
    the sides forward). The outline seen from the front does not change: a point moves either front or back, or stands behind the widest
    place of its height. amount: 0 to 1.5. Call it before socket() and before anything is drawn. The standard head of from_cuts() has it
    already; for another amount build that one with plain=True."""
    if not hasattr(head, '_cut'): raise ValueError('jaw_line: only a head from cuts (figure.Head.from_cuts) has the places it is made by')
    if getattr(head, 'socket', None): raise ValueError('jaw_line: give the head its jaw before socket() cuts the eyes into it')
    if head.mesh.data.shape_keys: raise ValueError('jaw_line: before any shape key is made')
    if not 0 <= amount <= 1.5: raise ValueError(f'jaw_line: amount={amount!r} is from 0 to 1.5')
    if getattr(head, '_shaped', False):
        if amount == head._jaw: return head
        raise ValueError('jaw_line: this head has its face already: build it with from_cuts(plain=True) for another amount')
    move, target = _reshape(head)
    down = _heights(head)[1]
    nodes = [(s, z, v / 100) for x, rows in LIFT for z, v in rows for s in ((x,) if x == 0 else (x, -x))]
    lift = _plate([(x, z) for x, z, _ in nodes], [v for _, _, v in nodes])
    points, turned = [], []
    for p in head.shape:
        x, y, z = p; zz = max(0.0, min(1.0, z)); mid = head._mid(zz)
        below = _ease((_jaw_z(y) - z) / .04)                              # 0 on the jaw line and over it, 1 a little under it
        behind = _ease((y - mid) / .035)                                   # 0 at the widest place: the front outline is that
        turned.append(.48 * min(amount, 1.2) * below * behind * _ease((.20 - y) / .10))
        if y < mid:                                                        # the front half: only forward and back
            h = down(p.z)                                                  # the height of the tables that belongs here
            y += amount * _ease((mid - y) / .10) * move(p.x, h)
            if h < .45 and abs(p.x) < .16: y += (target(p.x, h, y) - y) * min(1.0, amount) * _ease((mid - y) / .10)
            if h < .46 and abs(p.x) < .32: y -= amount * lift(p.x, h) * _ease((mid - y) / .10)
        floor = .28 * min(amount, 1.0) * max(0.0, y + .322) * _ease((-.20 - y) / .04)      # under the chin a straight line, not a flat ledge
        if z < floor / .7: z = floor + .3 * z
        points.append(Vector((x, y, z)))
    _diffuse(head, points, turned)
    faces = [tuple(p.vertices) for p in head.mesh.data.polygons]
    points = _even(head, _mound(head, points, faces, amount), faces, amount)
    head._clay = _moved(head, [q - p for p, q in zip(head.shape, points)])
    for v, p in zip(head.mesh.data.vertices, points): v.co = head.at + p * head.size
    head.mesh.data.update(); bpy.context.view_layer.update()
    head.shape, head._shaped, head._jaw = points, True, amount
    return head


def neck(head, material=None, width=.25, front=-.085, length=.26):
    """A neck for a head that has no body yet: it starts behind the jaw, leans a little back and widens at its foot. width, front (the y of its
    throat) and length below the chin in head heights."""
    n = 48; r = width / 2
    rows = [(.36, front + r + .030, .62), (.28, front + r + .036, .88), (.20, front + r + .028, .93), (.12, front + r + .010, .94), (.04, front + r, .96), (-.06, front + r + .004, 1.0),
            (-length * .6, front + r + .016, 1.06), (-length, front + r + .030, 1.26)]
    V = [head.at + Vector((r * k * math.sin(6.283185 * i / n), c - r * k * math.cos(6.283185 * i / n), z)) * head.size for z, c, k in rows for i in range(n)]
    F = [(a * n + i, (a + 1) * n + i, (a + 1) * n + (i + 1) % n, a * n + (i + 1) % n) for a in range(len(rows) - 1) for i in range(n)]
    o = build.add('neck', V, F, material=material or (head.mesh.data.materials[0] if head.mesh.data.materials else None))
    if sum(p.normal.dot(p.center - head.at - Vector((0, front + r, 0)) * head.size) for p in o.data.polygons) < 0: o.data.flip_normals()
    return o
