"""A plain adult head for the portrait tests: a cranium with a brow, eye sockets, a nose, cheekbones, lips and a chin, because a named light
pattern is a shadow that this relief throws. It is a measuring dummy, not a portrait: it stands 23 cm from chin to crown, faces -Y and can be
made any size, with any length of nose, and turned."""
import math
import bpy
import numpy as np


def head(size=.23, at=(0, 0, 0), nose=1.0, turn=0.0, name='Head', tone=.45, steps=(256, 200)):
    """size: chin to crown, in metres. nose: 1 is an adult's, 0 none. turn: degrees round the vertical, positive toward +X (the head's left)."""
    n, m = steps; t = np.linspace(0, 2 * math.pi, n, endpoint=False); p = np.linspace(0, math.pi, m + 2)[1:-1]
    a, b = np.meshgrid(t, p); x, y, z = np.sin(b) * np.sin(a), -np.sin(b) * np.cos(a), np.cos(b)
    X, Y, Z = .076 * x, .096 * y, .115 * z
    X = X * np.where(Z < 0, 1 - .30 * (Z / -.115) ** 2, 1); Y = np.where((Y < 0) & (Z < 0), Y * (1 + .22 * (Z / -.115) ** 2), Y)       # the jaw narrows and the chin comes forward
    Y = np.where(Y < 0, Y * (1 - .10 * np.clip(1 - np.abs(X) / .05, 0, 1) * np.exp(-(Z / .07) ** 4)), Y)                                     # the middle of a face is flatter than an egg
    g = lambda x0, z0, sx, sz: np.exp(-((X - x0) / sx) ** 2 - ((Z - z0) / sz) ** 2)
    on = np.clip((-y - .05) / .3, 0, 1)                                                                                              # only on the front
    down = np.clip((.012 - Z) / .046, 0, 1); ridge = np.where(Z > -.034, 1, np.exp(-((Z + .034) / .006) ** 2)) * np.clip((.022 - Z) / .012, 0, 1)
    out = nose * (.006 + .020 * down) * ridge * np.exp(-np.abs(X / (.0085 + .0055 * down)) ** 2.6)
    out += .006 * (g(.030, .022, .024, .008) + g(-.030, .022, .024, .008)) - .013 * (g(.031, .002, .017, .012) + g(-.031, .002, .017, .012)) + .007 * (g(.031, .001, .011, .008) + g(-.031, .001, .011, .008))
    out += .004 * (g(.046, -.022, .018, .014) + g(-.046, -.022, .018, .014)) + .006 * g(0, -.056, .020, .007) + .006 * g(0, -.067, .017, .006) + .006 * g(0, -.096, .020, .012)
    Y = Y - out * on; k = size / .23; P = np.stack([X, Y, Z], -1).reshape(-1, 3) * k
    v = [tuple(q) for q in P] + [(0, 0, .115 * k), (0, float(Y[-1].mean()) * k, -.115 * k)]; row = lambda i, j: i * n + j % n
    f = [(row(i, j), row(i + 1, j), row(i + 1, j + 1), row(i, j + 1)) for i in range(m - 1) for j in range(n)] + [(len(v) - 2, j, (j + 1) % n) for j in range(n)] + [(len(v) - 1, row(m - 1, j + 1), row(m - 1, j)) for j in range(n)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location, o.rotation_euler.z = at, math.radians(turn)
    mat = bpy.data.materials.new(name); s = next(q for q in mat.node_tree.nodes if q.type == 'BSDF_PRINCIPLED'); s.inputs['Base Color'].default_value = (tone, tone * .82, tone * .72, 1); s.inputs['Roughness'].default_value = .55; me.materials.append(mat)
    bpy.context.view_layer.update(); return o
