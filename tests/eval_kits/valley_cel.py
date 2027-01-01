"""Kit for evals/blender-environments/valley-cel: the same view as valley_realistic, drawn: Standard view, flat colours, a sky that is not empty."""
import bpy
import numpy as np
from harness import use
from eval_kits import valley_realistic as real

SKILLS = ('blender-environments',); NEEDS = ('eevee',); SLOW = True


def solution(folder):
    use(*SKILLS); real.build(folder, 'cel', 'drawn', samples=4, grass=3.0)


def naive(folder): real.plain(folder, 'drawn')


def check(folder):
    faults, px = real.view(folder, 'drawn')
    if px is None: return faults
    sc = bpy.context.scene
    if sc.view_settings.view_transform != 'Standard': faults.append(f'the view transform is {sc.view_settings.view_transform}: flat colours come out grey')
    flat = (px * 31).astype(int).reshape(-1, 3); _, n = np.unique(flat, axis=0, return_counts=True); share = np.sort(n)[::-1][:16].sum() / n.sum()
    if share < .6: faults.append(f'its 16 commonest colours cover {share * 100:.0f} % of the picture: it is shaded, not drawn')
    sky = flat.reshape(px.shape)[int(px.shape[0] * .7):]
    if len(np.unique(sky.reshape(-1, 3), axis=0)) < 8: faults.append('the sky is one empty colour')
    return faults
