"""Kit for evals/blender-nature/oak-in-the-open: one oak that reads as an oak, whoever built it and with whatever tools."""
import math
import bpy
import numpy as np
from harness import use
from eval_kits import kit

SKILLS = ('blender-nature',); NEEDS = ()


def solution(folder):
    use(*SKILLS); import tree
    kit.new(); tree.grow('oak', height=15, seed=3); kit.save(folder, 'oak.blend')


def naive(folder):
    kit.new(); bpy.ops.mesh.primitive_cylinder_add(radius=.3, depth=6, location=(0, 0, 3)); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=4.5, location=(0, 0, 10)); kit.save(folder, 'oak.blend')


def cloud(gap=.04):
    """Points on every face that would be rendered, copies made by nodes included: no name or marker of any skill is asked for."""
    dg = bpy.context.evaluated_depsgraph_get(); rng = np.random.default_rng(0); parts = {}; out = []
    for i in dg.object_instances:
        o = i.object
        if o.type != 'MESH' or not i.show_self: continue
        parts.setdefault(o.data.as_pointer(), (o.data, []))[1].append(np.array(i.matrix_world))
    for me, M in parts.values():
        me.calc_loop_triangles(); n = len(me.loop_triangles)
        if not n: continue
        t = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get('vertices', t); v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); T = v.reshape(-1, 3)[t.reshape(-1, 3)]; a = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2
        s = abs(np.linalg.det(M[0][:3, :3])) ** (1 / 3); k = int(np.clip(a.sum() * s * s / gap ** 2 * 2, 20, 600000 if len(M) == 1 else 3000)); f = rng.choice(n, k, p=a / a.sum()); u, w = np.sqrt(rng.random(k)), rng.random(k); P = T[f, 0] * (1 - u)[:, None] + T[f, 1] * (u * (1 - w))[:, None] + T[f, 2] * (u * w)[:, None]
        M = np.array(M)
        for j in range(0, len(M), 500): out.append((np.einsum('nij,kj->nki', M[j:j + 500, :3, :3], P) + M[j:j + 500, None, :3, 3]).reshape(-1, 3))
    return (np.concatenate(out), sum(len(m[0].polygons) * len(m[1]) for m in parts.values())) if out else (np.zeros((0, 3)), 0)


def check(folder):
    bad = kit.opened(folder, 'oak.blend')
    if bad: return [bad]
    P, faces = cloud(); faults = []
    if len(P) < 1000: return ['there is no tree in the file']
    P = P - [np.median(P[:, 0]), np.median(P[:, 1]), P[:, 2].min()]; H = np.quantile(P[:, 2], .9999); cell = .05; x = ((P[:, 0] - P[:, 0].min()) / cell).astype(int); z = (P[:, 2] / cell).astype(int); pic = np.zeros((z.max() + 1, x.max() + 1), bool); pic[z, x] = True
    if not 12 <= H <= 19: faults.append(f'the tree is {H:.1f} m high; the brief says about 15')
    L, R = pic.argmax(1), pic.shape[1] - pic[:, ::-1].argmax(1); wide = np.where(pic.any(1), R - L, 0) * cell; W = np.quantile(wide, .98)
    if not .7 <= W / H <= 1.45: faults.append(f'{W:.1f} m wide and {H:.1f} m high: an oak in the open is about as wide as high')
    low = wide[int(.6 / cell):int(1.5 / cell)]; trunk = np.median(low)
    if not .4 <= trunk <= 1.7: faults.append(f'the trunk is {trunk:.2f} m thick at breast height; .5 to 1.6 is an oak of this size')
    base = int(np.argmax(wide > W * .35)); inside = np.zeros_like(pic)
    if base * cell > .42 * H: faults.append(f'the crown starts at {base * cell:.1f} m: that is a tree of the wood, not of an open field')
    for r in range(base, len(pic)): inside[r, L[r]:R[r]] = pic[r].any()
    sky = 1 - pic[inside].mean()
    if not .015 <= sky <= .40: faults.append(f'{sky:.0%} of the crown is sky: ' + ('a closed ball' if sky < .1 else 'far too thin'))
    if faces < 20000: faults.append(f'{faces} faces with every copy counted: too few for a tree in full leaf in the foreground')
    return faults
