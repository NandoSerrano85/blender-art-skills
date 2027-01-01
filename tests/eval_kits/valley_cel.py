"""Kit for evals/blender-environments/valley-cel: the same view as valley_realistic, drawn: Standard view, flat colours, a sky that is not empty."""
import bpy
import numpy as np
from mathutils import Vector
from harness import use
from eval_kits import valley_realistic as real

SKILLS = ('blender-environments',); NEEDS = ('eevee',); SLOW = True


def solution(folder):
    use(*SKILLS); real.build(folder, 'cel', 'drawn', samples=4, grass=3.0)


def naive(folder): real.plain(folder, 'drawn')


def clouds(px):
    """The share of the sky's pixels that stand out from the sky beside them, row by row, in the upper half. Sky is where a ray meets nothing, or a thing
    that floats: a smooth gradient gives 0, clouds of any make (meshes or the world's own) do not."""
    sc = bpy.context.scene; cam = sc.camera; dg = bpy.context.evaluated_depsgraph_get(); eye = cam.matrix_world.translation; R = cam.matrix_world.to_quaternion()
    frame = [v / -v.z for v in cam.data.view_frame(scene=sc)]; h, w = px.shape[:2]; floats = {}; odd = total = 0
    for j in range(h // 2, h, 4):
        row = []
        for i in range(0, w, 4):
            u, v = (i + .5) / w, (j + .5) / h; way = (R @ frame[2].lerp(frame[1], u).lerp(frame[3].lerp(frame[0], u), v)).normalized()
            ok, _, _, _, o, M = sc.ray_cast(dg, eye, way)
            if ok and o.name not in floats: floats[o.name] = min((M @ Vector(c)).z for c in o.bound_box) > eye.z + 50
            if not ok or floats[o.name]: row.append(px[j, i])
        if len(row) < 12: continue
        row = np.array(row); total += len(row); odd += int((np.abs(row - np.median(row, axis=0)).max(1) > .08).sum())
    return odd / total if total else 0.0


def check(folder):
    faults, px = real.view(folder, 'drawn')
    if px is None: return faults
    sc = bpy.context.scene
    if sc.view_settings.view_transform != 'Standard': faults.append(f'the view transform is {sc.view_settings.view_transform}: flat colours come out grey')
    flat = (px * 31).astype(int).reshape(-1, 3); _, n = np.unique(flat, axis=0, return_counts=True); share = np.sort(n)[::-1][:16].sum() / n.sum()
    if share < .6: faults.append(f'its 16 commonest colours cover {share * 100:.0f} % of the picture: it is shaded, not drawn')
    share = clouds(px)
    if share < .01: faults.append(f'{share * 100:.1f} % of the sky differs from the sky beside it: there are no clouds')
    return faults
