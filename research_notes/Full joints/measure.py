"""The gate of issue 138: how much of a joint's thickness is left when it bends, on the kit's own body, before any builder exists.

    python measure.py [path of the repo to measure]        # Blender as a module (pip install bpy); prints tables

Helpers are added here by hand, as throwaway code. The idea of a half-turn bone, a bone in the hollow and weights by place is
Andrew DiZenzo's anime-pilot (MIT); no code of theirs is used.
"""
import math, os, sys
REPO = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and __name__ == '__main__' else os.environ.get('REPO') or os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
for s in ('blender-character-animation', 'blender-character-modeling', 'blender-cel-shading'):
    sys.path.append(os.path.join(REPO, 'skills', s, 'scripts'))
import bpy
import numpy as np
from mathutils import Vector, Quaternion
import figure as f, motion as m

HINGES = {'knee': ('thigh.L', 'shin.L', Vector((0, 1, 0))), 'elbow': ('upper arm.L', 'forearm.L', Vector((0, -1, 0)))}      # upper, lower, the way it folds
BALLS = {'hip': ('hips', 'thigh.L'), 'shoulder': ('clavicle.L', 'upper arm.L')}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def smooth(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


# ------------------------------------------------------------------ the figure and its helpers
def build(heads, pivot=None, light=False):
    """pivot: {'knee': metres, 'elbow': metres} to move a joint across its limb, toward the front when positive (-Y)."""
    reset(); b = f.body(1.6, heads); bones = dict(b.bones)
    for joint, by in (pivot or {}).items():
        up, low, _ = HINGES[joint]
        for side in ('.L', '.R'):
            u, l = up[:-2] + side, low[:-2] + side; by_ = Vector((0, -by, 0)); h, t, p = bones[u]; bones[u] = (h, t + by_, p); h, t, p = bones[l]; bones[l] = (h + by_, t, p)
    rig = m.rig('rig', bones); mesh = b.mesh
    if light:
        L = f.retopo(b, subdivide=0); m.bind_auto(b.mesh, rig); fine = f.retopo(b, name='fine'); m.carry_weights(b.mesh, fine.mesh, rig); mesh = fine.mesh; b.mesh.hide_set(True)
    else: m.bind_auto(mesh, rig)
    bpy.context.view_layer.update()
    return b, rig, mesh


def weights(mesh):
    names = {g.index: g.name for g in mesh.vertex_groups}
    return [{names[g.group]: g.weight for g in v.groups} for v in mesh.data.vertices]


def write(mesh, W):
    mesh.vertex_groups.clear(); G = {}
    for i, w in enumerate(W):
        for n, x in w.items():
            if x > 1e-4:
                if n not in G: G[n] = mesh.vertex_groups.new(name=n)
                G[n].add([i], x, 'REPLACE')


def add_bone(rig, name, head, tail, parent, roll_of):
    vl = bpy.context.view_layer; vl.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT'); e = rig.data.edit_bones.new(name); e.head, e.tail = head, tail; e.parent = rig.data.edit_bones[parent]; e.roll = rig.data.edit_bones[roll_of].roll
    bpy.ops.object.mode_set(mode='OBJECT'); rig.pose.bones[name].rotation_mode = 'QUATERNION'


def half_bone(rig, upper, lower):
    """A bone on the joint, child of the bone above, that turns half as far as the bone below."""
    l = rig.data.bones[lower]; name = lower.split('.')[0] + ' half.L'; d = (l.tail_local - l.head_local)
    add_bone(rig, name, l.head_local.copy(), l.head_local + d * .3, upper, lower)
    c = rig.pose.bones[name].constraints.new('COPY_ROTATION'); c.target, c.subtarget = rig, lower; c.target_space = c.owner_space = 'LOCAL'; c.influence = .5
    return name


def give_half_from_auto(mesh, upper, lower, half):
    """What the two bones share goes to the half bone: a point blended half and half follows it alone."""
    W = weights(mesh)
    for w in W:
        a, b = w.get(upper, 0), w.get(lower, 0); s = min(a, b)
        if s > 0: w[upper], w[lower], w[half] = a - s, b - s, 2 * s
    write(mesh, W)


def by_place(mesh, rig, upper, lower, half, width, slant=0.0, near=.5):
    """Weights from the place along the limb: a smooth step `width` metres to either side of the joint. Only points that mostly belong to
    these two bones are rewritten, and only their share of the two. slant: the bend line rises this much (metres per metre) toward the front."""
    u, l = rig.data.bones[upper], rig.data.bones[lower]; J = l.head_local
    axis = ((u.tail_local - u.head_local).normalized() + (l.tail_local - l.head_local).normalized()).normalized()
    W = weights(mesh)
    for v, w in zip(mesh.data.vertices, W):
        a, b = w.get(upper, 0), w.get(lower, 0); total = a + b
        if total < near: continue
        p = v.co - J; t = p.dot(axis) - slant * p.y
        if abs(t) >= 4 * width: continue          # far from the joint the skin keeps what it had
        if half:
            up = smooth(-t / width); low = smooth(t / width)
            w[upper], w[lower], w[half] = total * up, total * low, total * (1 - up - low)
        else:
            low = smooth(t / (2 * width) + .5); w[upper], w[lower] = total * (1 - low), total * low
    write(mesh, W)


def hollow_bone(rig, mesh, joint, half, reach, most):
    """A bone in the hollow, child of the half bone: pushed out along the inside of the bend as the joint closes. reach: how far under the
    skin it starts (metres); most: how far it moves at 130 degrees, growing with the angle. Takes its weight from the half bone."""
    upper, lower, fold = HINGES[joint]; l = rig.data.bones[lower]; u = rig.data.bones[upper]; J = l.head_local.copy()
    axis = ((u.tail_local - u.head_local).normalized() + (l.tail_local - l.head_local).normalized()).normalized()
    inner = (fold - axis * fold.dot(axis)).normalized(); name = joint + ' hollow.L'
    add_bone(rig, name, J + inner * reach, J + inner * (reach + .04), half, half)
    W = weights(mesh)
    for v, w in zip(mesh.data.vertices, W):
        have = w.get(half, 0)
        if not have: continue
        p = v.co - J; along = p.dot(axis); across = p - axis * along
        if across.length < 1e-6: continue
        share = max(0.0, across.normalized().dot(inner)) ** 2 * (1 - smooth(abs(along) / .05))
        if share > 0: w[half], w[name] = have * (1 - share), have * share
    write(mesh, W)
    return name, inner


# ------------------------------------------------------------------ poses
def turn(rig, bone, axis, degrees):
    pb = rig.pose.bones[bone]; q = rig.data.bones[bone].matrix_local.to_quaternion(); pb.rotation_mode = 'QUATERNION'
    pb.rotation_quaternion = q.inverted() @ Quaternion(Vector(axis).normalized(), math.radians(degrees)) @ q


def rest(rig):
    for pb in rig.pose.bones: pb.rotation_quaternion = Quaternion(); pb.location = (0, 0, 0)
    bpy.context.view_layer.update()


def bend(rig, joint, degrees, hollow=None):
    upper, lower, fold = HINGES[joint]; rest(rig); l = rig.data.bones[lower]; d = (l.tail_local - l.head_local).normalized()
    turn(rig, lower, d.cross(fold), degrees)
    if hollow:
        name, inner, most = hollow; b = rig.data.bones[name]
        rig.pose.bones[name].location = b.matrix_local.to_3x3().inverted() @ (inner * most * degrees / 130)
    bpy.context.view_layer.update()


def swing(rig, joint, pose):
    parent, limb = BALLS[joint]; rest(rig); b = rig.data.bones[limb]; d = (b.tail_local - b.head_local).normalized(); over = math.degrees(math.asin(-d.z))      # degrees under level
    if joint == 'hip':
        if pose == 'apart 45': turn(rig, limb, (0, 1, 0), -45)
        else: turn(rig, limb, (1, 0, 0), -int(pose.split()[-1]))
    else:
        if pose == 'level': turn(rig, limb, (0, 1, 0), -over)
        elif pose == 'down': turn(rig, limb, (0, 1, 0), 82 - over)
        elif pose == 'overhead': turn(rig, parent, (0, 1, 0), -25); turn(rig, limb, (0, 1, 0), -(60 + over))
        elif pose == 'forward':
            q = b.matrix_local.to_quaternion(); to = d.rotation_difference(Vector((math.cos(math.radians(80)), -math.sin(math.radians(80)), 0)))
            rig.pose.bones[limb].rotation_quaternion = q.inverted() @ to @ q
    bpy.context.view_layer.update()


SWINGS = {'hip': ('forward 45', 'forward 90', 'forward 110', 'apart 45'), 'shoulder': ('down', 'level', 'forward', 'overhead')}


# ------------------------------------------------------------------ measuring
def shape(mesh):
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles()
    P = np.array([v.co for v in me.vertices]); T = [tuple(t.vertices) for t in me.loop_triangles]; ev.to_mesh_clear(); return P, T


def hull(Q):
    """Perimeter of the convex hull of 2D points."""
    Q = sorted(map(tuple, Q))
    def half(pts):
        out = []
        for p in pts:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0: out.pop()
            out.append(p)
        return out[:-1]
    H = half(Q) + half(Q[::-1])
    return sum(math.dist(a, b) for a, b in zip(H, H[1:] + H[:1]))


def section(P, T, origin, normal):
    """The loop of the skin that the plane cuts round `origin`: [((i, j), t)] places on edges."""
    o, n = np.array(origin), np.array(normal.normalized()); d = (P - o) @ n; d[d == 0] = 1e-9
    up = {}
    def find(x):
        while up.setdefault(x, x) != x: up[x] = up[up[x]]; x = up[x]
        return x
    segs = []
    for tri in T:
        cut = [(min(a, b), max(a, b)) for a, b in zip(tri, tri[1:] + tri[:1]) if (d[a] > 0) != (d[b] > 0)]
        if len(cut) == 2: segs.append(cut); up[find(cut[0])] = find(cut[1])
    loops = {}
    for a, b in segs: loops.setdefault(find(a), []).append((a, b))
    e1 = np.cross(n, (1, 0, 0) if abs(n[0]) < .9 else (0, 1, 0)); e1 /= np.linalg.norm(e1); e2 = np.cross(n, e1)
    best = None
    for s in loops.values():
        inside = False; near = 9e9
        for a, b in s:
            p, q = (np.array((x, y)) for x, y in [((P[i] + (P[j] - P[i]) * d[i] / (d[i] - d[j]) - o) @ e1, (P[i] + (P[j] - P[i]) * d[i] / (d[i] - d[j]) - o) @ e2) for i, j in (a, b)])
            if (p[1] > 0) != (q[1] > 0) and p[0] + (q[0] - p[0]) * p[1] / (p[1] - q[1]) > 0: inside = not inside
            near = min(near, float(np.linalg.norm(p)))
        key = (not inside, near)
        if best is None or key < best[0]: best = (key, s)
    return [((i, j), d[i] / (d[i] - d[j])) for i, j in {e for seg in best[1] for e in seg}]


def places(P, cut): return np.array([P[i] + (P[j] - P[i]) * t for (i, j), t in cut])


def girth(Q, normal=None):
    c = Q - Q.mean(0)
    if normal is None: _, _, V = np.linalg.svd(c, full_matrices=False); e1, e2 = V[0], V[1]
    else:
        n = np.array(normal.normalized()); e1 = np.cross(n, (1, 0, 0) if abs(n[0]) < .9 else (0, 1, 0)); e1 /= np.linalg.norm(e1); e2 = np.cross(n, e1)
    return hull(np.c_[c @ e1, c @ e2])


def hinge_at(rig, mesh, joint):
    """(girth, thickness in the bend plane, reach from the joint to the inside, to the outside) of the skin in the plane that halves the bend."""
    upper, lower, fold = HINGES[joint]; u, l = rig.pose.bones[upper], rig.pose.bones[lower]
    du, dl = (u.tail - u.head).normalized(), (l.tail - l.head).normalized(); n = (du + dl).normalized(); J = l.head
    b = rig.data.bones[lower]; k = (b.tail_local - b.head_local).normalized().cross(fold).normalized()
    e = n.cross(k).normalized()                                        # in the plane, across the limb, toward the outside of the bend
    if e.dot(Vector(fold)) > 0: e = -e
    P, T = shape(mesh); Q = places(P, section(P, T, J, n)); along = (Q - np.array(J)) @ np.array(e)
    return girth(Q, n), along.max() - along.min(), -along.min(), along.max()


def station(rig, mesh, joint):
    """The first ring along a limb that is clear of the trunk and of the other limb: (the places of the cut at rest, metres from the joint)."""
    limb = BALLS[joint][1]; b = rig.data.bones[limb]; d = (b.tail_local - b.head_local).normalized(); rest(rig); P, T = shape(mesh)
    usual = girth(places(P, section(P, T, b.head_local + d * b.length * .45, d)), d)
    for i in range(1, 30):
        s = b.length * i / 60; cut = section(P, T, b.head_local + d * s, d)
        if girth(places(P, cut), d) < 1.45 * usual: return cut, s
    raise SystemExit(f'{joint}: no clear ring')


def measure_hinge(rig, mesh, joint, angles=(45, 90, 130), hollow=None):
    rest(rig); g0, t0, i0, o0 = hinge_at(rig, mesh, joint); out = {}
    for a in angles:
        bend(rig, joint, a, hollow); g, t, i, o = hinge_at(rig, mesh, joint); out[a] = (g / g0, t / t0, i / i0, o / o0)
    rest(rig); return out


def follow_rings(rig, mesh, joint, angles=(45, 90, 130), hollow=None, reach=.03, steps=7):
    """The skin's own rings: cut at rest across the limb at the joint and up to `reach` to either side, then followed into the bend.
    {angle: (smallest girth of a ring, smallest thickness of a ring, share of faces near the joint that newly cross others)}."""
    from mathutils.bvhtree import BVHTree
    upper, lower, fold = HINGES[joint]; u, l = rig.data.bones[upper], rig.data.bones[lower]
    axis = ((u.tail_local - u.head_local).normalized() + (l.tail_local - l.head_local).normalized()).normalized(); J = l.head_local
    rest(rig); P, T = shape(mesh); cuts = [section(P, T, J + axis * o, axis) for o in np.linspace(-reach, reach, steps)]
    def size(P, cut):
        Q = places(P, cut); c = Q - Q.mean(0); _, _, V = np.linalg.svd(c, full_matrices=False); return girth(Q), float(np.ptp(c @ V[1]))
    def crossed(P):
        near = [t for t in T if np.linalg.norm(P0[list(t)].mean(0) - np.array(J)) < .12]
        tree = BVHTree.FromPolygons([Vector(p) for p in P], near, all_triangles=True)
        return {k for i, j in tree.overlap(tree) if i < j and not set(near[i]) & set(near[j]) for k in (i, j)}, len(near)
    P0 = P; g0 = [size(P, c) for c in cuts]; bad0, _ = crossed(P); out = {}
    for a in angles:
        bend(rig, joint, a, hollow); P, _ = shape(mesh); now = [size(P, c) for c in cuts]; bad, n = crossed(P)
        out[a] = (min(x[0] / y[0] for x, y in zip(now, g0)), min(x[1] / y[1] for x, y in zip(now, g0)), len(bad - bad0) / n)
    rest(rig); return out


def measure_ball(rig, mesh, joint):
    cut, s = station(rig, mesh, joint); P, _ = shape(mesh); g0 = girth(places(P, cut)); out = {}
    for pose in SWINGS[joint]:
        swing(rig, joint, pose); P, _ = shape(mesh); out[pose] = girth(places(P, cut)) / g0
    rest(rig); return out, s


# ------------------------------------------------------------------ the variants
def variant(heads, name, light=False):
    """name: 'auto', 'pivot', 'place2', 'half', 'half place', 'hollow', 'hollow place'. Returns rig, mesh, {joint: hollow}."""
    pivot = {'knee': .012, 'elbow': -.012} if name == 'pivot' else None
    b, rig, mesh = build(heads, pivot, light); hollows = {}
    width = {'knee': .04, 'elbow': .03}
    for joint, (upper, lower, fold) in HINGES.items():
        if name == 'place2': by_place(mesh, rig, upper, lower, None, width[joint])
        if name.startswith(('half', 'hollow')):
            half = half_bone(rig, upper, lower)
            if 'place' in name: by_place(mesh, rig, upper, lower, half, width[joint])
            else: give_half_from_auto(mesh, upper, lower, half)
            if name.startswith('hollow'):
                most = {'knee': .03, 'elbow': .02}[joint]
                h, inner = hollow_bone(rig, mesh, joint, half, {'knee': .04, 'elbow': .025}[joint], most); hollows[joint] = (h, inner, most)
    if name == 'half':
        for joint, (parent, limb) in BALLS.items():
            half = half_bone(rig, parent, limb); give_half_from_auto(mesh, parent, limb, half)
    bpy.context.view_layer.update()
    return b, rig, mesh, hollows


def main():
    print(f'Blender {bpy.app.version_string}, repo {REPO}')
    for heads in (6, 7.5):
        _, rig, mesh = build(heads)
        for joint, (upper, lower, fold) in HINGES.items():
            u, l = rig.data.bones[upper], rig.data.bones[lower]
            print(f'heads {heads} {joint}: rest bend {math.degrees((u.tail_local - u.head_local).angle(l.tail_local - l.head_local)):.1f} deg')
        for name in ('auto', 'pivot', 'place2', 'half', 'half place', 'hollow', 'hollow place'):
            _, rig, mesh, hollows = variant(heads, name)
            for joint in HINGES:
                r = measure_hinge(rig, mesh, joint, hollow=hollows.get(joint))
                print(f'H {heads} {joint:5} {name:13}', '  '.join(f'{a}: girth {g:.2f} thick {t:.2f} in {i:.2f} out {o:.2f}' for a, (g, t, i, o) in r.items()))
                r = follow_rings(rig, mesh, joint, hollow=hollows.get(joint))
                print(f'R {heads} {joint:5} {name:13}', '  '.join(f'{a}: girth {g:.2f} thick {t:.2f} crossed {c:.0%}' for a, (g, t, c) in r.items()))
            if name in ('auto', 'half'):
                for joint in BALLS:
                    r, s = measure_ball(rig, mesh, joint)
                    print(f'B {heads} {joint:8} {name:13} ring {s:.3f} m out:', '  '.join(f'{p}: {g:.2f}' for p, g in r.items()))
    for name in ('auto', 'half', 'half place'):                          # the light skin a game takes: weights carried onto it
        _, rig, mesh, hollows = variant(6, name, light=True)
        for joint in HINGES:
            r = measure_hinge(rig, mesh, joint, hollow=hollows.get(joint))
            print(f'L 6 {joint:5} {name:13}', '  '.join(f'{a}: girth {g:.2f} thick {t:.2f} in {i:.2f} out {o:.2f}' for a, (g, t, i, o) in r.items()))
            r = follow_rings(rig, mesh, joint, hollow=hollows.get(joint))
            print(f'LR 6 {joint:5} {name:13}', '  '.join(f'{a}: girth {g:.2f} thick {t:.2f} crossed {c:.0%}' for a, (g, t, c) in r.items()))


if __name__ == '__main__':
    main()
