"""The small shapes every plant is put together from: tapering stems, leaves by outline, petals, needles. tree.py and flora.py collect
hundreds of them in one Kit and make one mesh of it. Units are metres. A blade lies along +Y from the origin, its upper side to +Z.

    import parts
    k = parts.Kit(); k.tube([(0, 0, 0), (0, 0, .2)], [.003, .002]); k.add(*parts.blade(.11, .075, 'oak', lobes=5), mat=1, at=parts.frame((0, 0, .2), (0, 1, .3)))
    obj = k.object('twig', [bark, leaf])
"""
import math
import bpy
import numpy as np
if bpy.app.version < (5, 0): raise RuntimeError(f'parts.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')

GOLDEN = 137.50776                                          # degrees: the turn that never lines up. A flat flower head falls into spokes if it is off by a tenth


def unit(v):
    v = np.asarray(v, float); n = np.linalg.norm(v, axis=-1, keepdims=True); return v / np.where(n < 1e-12, 1, n)


def frame(at, along, up=(0, 0, 1), scale=1.0):
    """A 4 x 4 placement: the shape's +Y goes `along`, its +Z as near to `up` as that allows."""
    y = unit(along); z = np.asarray(up, float) - y * np.dot(up, y)
    if np.linalg.norm(z) < 1e-3: z = np.cross(y, (1.0, .3, 0)) if abs(y[0]) < .9 else np.cross(y, (0, 1.0, .3))
    z = unit(z); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = np.cross(y, z) * scale, y * scale, z * scale, at; return M


def turned(v, axis, degrees):
    """v turned about an axis."""
    v, k, a = np.asarray(v, float), unit(axis), math.radians(degrees); return v * math.cos(a) + np.cross(k, v) * math.sin(a) + k * np.dot(k, v) * (1 - math.cos(a))


def vectors(me, name, V):
    """Three numbers on every point of a mesh, for a material to read."""
    a = me.attributes.new(name, 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', np.asarray(V, np.float32).ravel())


def ball(steps=3):
    """(verts, faces) of a round ball of radius 1. Made without an operator: those act on whatever the user is editing."""
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=steps, radius=1); V = np.array([v.co[:] for v in bm.verts]); F = [tuple(v.index for v in f.verts) for f in bm.faces]; bm.free(); return V, F


class Kit:
    """Collects pieces, then makes one mesh. Every piece keeps a material number and, for the wind, how far along the plant it sits."""
    def __init__(self): self.v, self.f, self.m, self.n, self.tag = [], [], [], 0, []

    def add(self, verts, faces, mat=0, at=None, tag=0.0):
        v = np.asarray(verts, float)
        if at is not None: v = v @ at[:3, :3].T + at[:3, 3]
        self.v.append(v); self.f += [tuple(i + self.n for i in f) for f in faces]; self.m += [mat] * len(faces); self.n += len(v)
        self.tag.append(np.broadcast_to(np.asarray(tag, float), (len(v),))); return self

    def tube(self, points, radii, sides=5, mat=0, tag=0.0, flat=1.0):
        """A closed tapering stem: a point at the far end, a cap at the near one."""
        return self.add(*tube(points, radii, sides, flat), mat=mat, tag=tag)

    def object(self, name, materials=(), collection=None, link=True):
        me = bpy.data.meshes.new(name); V = np.concatenate(self.v) if self.v else np.zeros((0, 3))
        me.from_pydata(V.tolist(), [], self.f); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        for m in materials: me.materials.append(m)
        me.polygons.foreach_set('material_index', self.m)
        a = me.attributes.new('along', 'FLOAT', 'POINT'); a.data.foreach_set('value', np.concatenate(self.tag).astype(np.float32) if self.tag else [])
        vectors(me, 'grain', V); o = bpy.data.objects.new(name, me)
        if link: (collection or bpy.context.scene.collection).objects.link(o)
        return o


def tube(points, radii, sides=5, flat=1.0):
    """(verts, faces) of a stem through points. The frame is carried along, so it never wrings; the far end closes in a point."""
    P = np.asarray(points, float); n = len(P); R = np.broadcast_to(np.asarray(radii, float), (n,))
    T = unit(np.gradient(P, axis=0)) if n > 2 else np.repeat(unit(P[1] - P[0])[None], n, 0)
    side = np.cross(T[0], (0, 0, 1.0) if abs(T[0][2]) < .9 else (1.0, 0, 0)); A = np.zeros((n, 3))
    for i in range(n): side = unit(side - T[i] * np.dot(side, T[i])); A[i] = side
    B = np.cross(T, A); a = np.arange(sides) * 2 * math.pi / sides; c, s = np.cos(a)[None, :, None], np.sin(a)[None, :, None]
    V = (P[:, None] + (A[:, None] * c + B[:, None] * s * flat) * R[:, None, None]).reshape(-1, 3)
    V = np.concatenate([V, [P[0] - T[0] * R[0] * .3, P[-1] + T[-1] * R[-1]]]); F = [(i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k) for i in range(n - 1) for k in range(sides)]
    e = (n - 1) * sides; F += [(n * sides, (k + 1) % sides, k) for k in range(sides)] + [(n * sides + 1, e + k, e + (k + 1) % sides) for k in range(sides)]
    return V, F


# half the width of a leaf at u, from its foot (0) to its tip (1), as a share of its widest place
OUTLINE = {
    'ovate': lambda u: math.sin(math.pi * u ** .75) ** .8,
    'lance': lambda u: math.sin(math.pi * u ** .62) ** 1.15,            # willow: widest low, a long thin point
    'strap': lambda u: min(1, (u / .12) ** .5, ((1 - u) / .45) ** .6),    # tulip
    'grass': lambda u: min(1, .75 + u, ((1 - u) / .5) ** .7),               # an even band, then a long taper
    'triangle': lambda u: min((u / .16) ** .7, ((1 - u) / .84) ** 1.12),    # birch
    'diamond': lambda u: min((u / .34) ** .8, ((1 - u) / .66) ** 1.15),     # black poplar
    'heart': lambda u: min((u / .22) ** .4, ((1 - u) / .78) ** .75),
    'spoon': lambda u: max(.16, math.sin(math.pi * max(0, (u - .3) / .7) ** .85)) if u < .97 else .3,
    'oak': lambda u: math.sin(math.pi * u ** 1.35) ** .7 if 0 < u < 1 else 0,          # widest beyond the middle
    'petal': lambda u: min(1, .35 + 1.1 * u, ((1 - u) / .28) ** .5),
    'ray': lambda u: min(1, .4 + 3 * u, ((1 - u) / .10) ** .5),
}


def blade(length, width, outline='ovate', stations=6, fold=.12, droop=.15, lobes=0, depth=.42, stalk=0.0, notch=0.0, toe=0.0):
    """(verts, faces) of a leaf or petal: a mid line with a wing on each side. fold lifts the edges, droop bends the tip down (negative: up),
    lobes cuts rounded bays into the edge, stalk is the length of its own stalk (it starts at the origin), notch dents the tip."""
    if lobes: stations = max(stations, lobes * 4)
    f = OUTLINE[outline]; V, F = [], []; w0 = max(length * .006, width * .015)
    if stalk: V += [(-w0, 0, 0), (0, 0, w0 * .6), (w0, 0, 0)]
    for i in range(stations + 1):
        u = i / stations; w = max(0.0, f(min(max(u, 1e-6), 1 - 1e-9))) * width / 2
        if lobes and 0 < i < stations: w *= 1 - depth * (1 - abs(math.sin(math.pi * (lobes * u + .02))) ** .7)
        w = max(w, w0 if i == 0 else width * .012); y = stalk + u * length; z = -droop * length * u * u; e = fold * w - toe * length * u * u
        V += [(-w, y + notch * length * (u ** 6), z + e), (0, y, z), (w, y + notch * length * (u ** 6), z + e)]
    for i in range(len(V) // 3 - 1): a = i * 3; F += [(a, a + 1, a + 4, a + 3), (a + 1, a + 2, a + 5, a + 4)]
    return np.array(V), F


def palm_leaf(length, width, tips=((0, 1.0), (52, .85), (108, .55)), bay=.52, stalk=0.0, fold=.08, droop=.12, foot=.10, teeth=0.0):
    """(verts, faces) of a leaf whose lobes spread like a hand (maple, ivy). tips: (degrees from the middle, length of that lobe) for one side."""
    side = [(math.radians(a), r) for a, r in tips]; edge = [(side[0][0], side[0][1])]
    for (a, r), (b, s) in zip(side, side[1:]):
        if teeth: edge.append((a + (b - a) * .22, r * (.80 + teeth))); edge.append((a + (b - a) * .30, r * .66))
        edge.append(((a + b) / 2, bay * min(r, s) * 1.05))
        if teeth: edge.append((a + (b - a) * .72, s * .70)); edge.append((a + (b - a) * .80, s * (.82 + teeth)))
        edge.append((b, s))
    edge.append((math.radians(168), foot)); w = max(r * math.sin(a) for a, r in edge) or 1; sx, sy = width / 2 / w, length / (1 + foot)
    right = [(r * math.sin(a) * sx, r * math.cos(a) * sy) for a, r in edge]; ring = right + [(-x, y) for x, y in reversed(right) if x > 1e-9]; b0 = foot * sy + stalk
    V = [(0, b0, 0)] + [(x, y + b0, fold * abs(x) - droop * length * max(0, (y + foot * sy) / length) ** 2) for x, y in ring]
    n = len(ring); F = [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)]
    if stalk: r = max(length * .008, .0004); k = len(V); V += [(-r, 0, 0), (r, 0, 0), (r, b0, r * .5), (-r, b0, r * .5)]; F.append((k, k + 1, k + 2, k + 3))
    return np.array(V), F


def spiral(n, c, turn=GOLDEN):
    """Vogel's flat head: n places, each a golden angle on, at c times the root of its number. -> (n, 2)"""
    k = np.arange(n) + .5; a = np.radians(turn) * k; r = c * np.sqrt(k); return np.stack([r * np.cos(a), r * np.sin(a)], 1)
