"""What figure.body and figure.Head give today, measured on the built meshes. Changes no skill file.

    python "research_notes/People of every age/measure_body.py"        # prints the tables of the note (about a minute)

All lengths are shares of the standing height H (the body's `height`). The body has no head: the head is H / heads by construction,
set on the neck with its chin at H * (1 - .98 / heads), as figure.body documents it.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'skills', 'blender-character-modeling', 'scripts'))
import bpy
import numpy as np
from mathutils import Vector
import figure as f

# 2 heads is left out: the skin has gaps across the hips there and outer() stops at them, which gives a false width
HEADS = (2.5, 3, 4, 4.2, 4.5, 4.6, 5, 5.5, 6, 6.2, 6.5, 7, 7.5, 8, 8.5)


def clear():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)


def skin(mesh):
    P = np.array([v.co for v in mesh.data.vertices]); E = np.array([e.vertices for e in mesh.data.edges]); return P, E


def level(P, E, z):
    """Where the skin crosses the height z, on its edges."""
    a, c = P[E[:, 0]], P[E[:, 1]]; k = (a[:, 2] - z) * (c[:, 2] - z) <= 0; a, c = a[k], c[k]
    d = c[:, 2] - a[:, 2]; t = np.clip((z - a[:, 2]) / np.where(np.abs(d) < 1e-12, 1, d), 0, 1)[:, None]
    return a + (c - a) * t


def outer(q, start=0.0):
    """Half width of the part of a section that reaches the middle: walk outward until there is a gap of 1.5 % of the height."""
    x = np.sort(np.abs(q[:, 0])); edge = start
    for v in x[x >= start]:
        if v - edge > .015: break
        edge = v
    return edge


def body(heads):
    clear(); H = 1.0
    b = f.body(height=H, heads=heads); J = b.joints; P, E = skin(b.mesh)
    crotch = b.mesh.ray_cast(Vector((0, J['hips'].y, 0)), Vector((0, 0, 1)))[1].z          # first skin met going up between the legs
    hip, sh = J['hip.L'].z, J['shoulder.L'].z
    arm = sum((J[c + '.L'] - J[a + '.L']).length for a, c in (('shoulder', 'elbow'), ('elbow', 'wrist'), ('wrist', 'hand')))
    hips = max(2 * outer(level(P, E, z)) for z in np.linspace(max(crotch + .01, hip - .02), hip + .08, 9))
    # the widest across the shoulders with the arms hanging (a second build: in the A-pose the upper arm runs outward)
    clear(); c = f.body(height=H, heads=heads, arms=80); Q, F = skin(c.mesh); z0 = c.joints['shoulder.L'].z
    widest = max(2 * float(np.abs(level(Q, F, z)[:, 0]).max()) for z in np.linspace(z0 - .04, z0, 9))
    return dict(heads=heads, head=1 / heads, crotch=crotch, sitting=1 - crotch, hip=hip, trunk=(1 - .98 / heads) - crotch, arm=arm,
                shoulder_height=sh, joints=2 * J['shoulder.L'].x, widest=widest, hips=hips)


def head():
    clear(); h = f.Head(size=1.0, at=(0, 0, 0)); P = np.array([v.co for v in h.mesh.data.vertices])
    return dict(width=float(np.ptp(P[:, 0])), depth=float(np.ptp(P[:, 1])), height=float(np.ptp(P[:, 2])))


if __name__ == '__main__':
    h = head()
    import inspect
    d = lambda fn, k: inspect.signature(fn).parameters[k].default
    rows = [body(n) for n in HEADS]
    print(f'Blender {bpy.app.version_string}\n')
    keys = ('head', 'crotch', 'sitting', 'hip', 'trunk', 'arm', 'shoulder_height', 'joints', 'widest', 'hips')
    print('| heads | ' + ' | '.join(k.replace('_', ' ') for k in keys) + ' |'); print('|---' * (len(keys) + 1) + '|')
    for r in rows: print(f'| {r["heads"]:g} | ' + ' | '.join(f'{r[k]:.3f}' for k in keys) + ' |')
    print('\n| heads | shoulders (widest) / head width | hips / head width | shoulders (widest) / hips |\n|---|---|---|---|')
    for r in rows:
        w = h['width'] * r['head']
        print(f'| {r["heads"]:g} | {r["widest"] / w:.2f} | {r["hips"] / w:.2f} | {r["widest"] / r["hips"]:.2f} |')
    ez = d(f.eyes, 'z')
    print(f'\nHead(), in head heights: width {h["width"]:.3f}, depth {h["depth"]:.3f}, height {h["height"]:.3f}')
    print(f'defaults from chin 0 to crown 1: eyes z={ez} (so {1 - ez:.2f} down from the crown), eye centres x={d(f.eyes, "x")}, eye width {d(f.eyes, "width")}, '
          f'eye height {d(f.eyes, "height")}, nose z={d(f.nose, "z")}, mouth z={d(f.mouth, "z")}, mouth width {d(f.mouth, "width")}, ears z={d(f.ears, "z")}')
