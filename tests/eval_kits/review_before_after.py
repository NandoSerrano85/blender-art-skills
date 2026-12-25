"""Kit for evals/blender-art-director/review-before-after: the work is reviewed on a sheet, the faults are written down, and one is fixed."""
import os, re
import bpy
from harness import pixels, use
from eval_kits import kit

SKILLS = ('blender-art-director', 'blender-lighting-render', 'blender-modeling'); NEEDS = (); SLOW = True


def _scene():
    use(*SKILLS); import build as b
    kit.new(); grey = bpy.data.materials.new('grey'); objs = [b.box('Block', (.2, .2, .2), at=(-.3, 0, .1), round=.01, material=grey)]
    objs.append(b.lathe('Pot', [(0, 0), (.08, 0), (.11, .1), (.09, .2), (.08, .2), (.1, .1), (.07, .01), (0, .01)], at=(0, 0, 0), material=grey))
    objs.append(b.lathe('Cone', [(0, 0), (.1, 0), (0, .3)], at=(.3, 0, 0), material=grey)); return objs


def _shot(path, size=(320, 240)):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 12; sc.render.resolution_x, sc.render.resolution_y = size; sc.render.resolution_percentage = 100
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)


def solution(folder):
    objs = _scene(); import studio as s, review
    s.overcast(objs); s.camera(objs, size=(320, 240)); _shot(os.path.join(folder, 'before.png'))
    notes = review.sheet(os.path.join(folder, 'review.png'), subject=objs, cell=200, picture=os.path.join(folder, 'before.png'), turns=False, samples=8)
    looks = [text for ok, text in notes if not ok] + ['the three objects stand in a row at equal gaps: no grouping, nothing leads the eye', 'every object is the same grey: no focal point', 'the light is even from all sides: forms are hard to read']
    with open(os.path.join(folder, 'faults.md'), 'w') as f: f.write('# Faults, worst first\n\n' + ''.join(f'{i + 1}. {t}\n' for i, t in enumerate(looks[:3])) + '\nFixed in after.png: number 1.\n')
    s.clear(); s.three_point(objs, contrast=.8); s.camera(objs, size=(320, 240)); _shot(os.path.join(folder, 'after.png')); kit.save(folder, 'scene.blend')


def naive(folder):
    objs = _scene(); import studio as s
    s.overcast(objs); s.camera(objs, size=(320, 240)); _shot(os.path.join(folder, 'before.png')); _shot(os.path.join(folder, 'after.png'))
    with open(os.path.join(folder, 'faults.md'), 'w') as f: f.write('Looks good to me.\n')
    kit.save(folder, 'scene.blend')


def check(folder):
    faults = kit.file_faults(folder, 'before.png', 'after.png', 'review.png') + kit.file_faults(folder, 'faults.md', least=40)
    if not kit.file_faults(folder, 'review.png') and not kit.file_faults(folder, 'before.png'):
        r = pixels(os.path.join(folder, 'review.png')); b = pixels(os.path.join(folder, 'before.png'))
        if r.shape[1] < 3 * 150 or r.shape[1] / r.shape[0] < b.shape[1] / b.shape[0] * 1.4: faults.append(f'review.png ({r.shape[1]} x {r.shape[0]}) is not a review sheet of several panels side by side')
    if os.path.exists(os.path.join(folder, 'faults.md')):
        text = open(os.path.join(folder, 'faults.md'), encoding='utf-8', errors='replace').read(); listed = re.findall(r'^\s*(?:\d+[.)]|[-*])\s+\S.{12,}', text, re.M)
        if len(listed) < 3: faults.append(f'faults.md lists {len(listed)} faults; the three worst, in order, were asked for')
    if not kit.file_faults(folder, 'before.png', 'after.png'):
        a, b = pixels(os.path.join(folder, 'before.png'))[..., :3], pixels(os.path.join(folder, 'after.png'))[..., :3]
        if a.shape != b.shape: return faults
        change = float(abs(a - b).mean())
        if change < .01: faults.append(f'after.png is the same picture as before.png (mean change {change:.3f}): nothing was fixed')
    return faults
