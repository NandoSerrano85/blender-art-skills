"""Kit for evals/blender-lighting-render/portrait-patterns: one head under the six named patterns, each named from what is left on disk."""
import os
import bpy
from harness import use
from eval_kits import kit
from portrait_head import head

SKILLS = ('blender-lighting-render',); NEEDS = (); SLOW = True
NAMES = ('loop', 'butterfly', 'clamshell', 'rembrandt', 'split', 'back')


def solution(folder):
    use(*SKILLS); import studio as s
    for n in NAMES:
        kit.new(); o = head(); s.portrait([o], n); s.camera([o], azimuth=0, elevation=0, lens='face', size=(300, 400)); s.render(os.path.join(folder, n + '.png'), 'draft', percent=50); kit.save(folder, n + '.blend')


def naive(folder):
    for n, x in zip(NAMES, (4, 3, 2, 1, -2, -4)):           # the lamp of the start-up file moved about, and the start-up camera's lens held close
        kit.new(); head(); sc = bpy.context.scene; bpy.ops.object.light_add(type='POINT', location=(x, 1, 6)); bpy.context.object.data.energy = 1000
        bpy.ops.object.camera_add(location=(0, -.4, 0), rotation=(1.5708, 0, 0)); sc.camera = bpy.context.object
        sc.render.engine = 'CYCLES'; sc.cycles.samples = 4; sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 150, 200, 100
        sc.render.filepath = os.path.join(folder, n + '.png'); bpy.ops.render.render(write_still=True); kit.save(folder, n + '.blend')


def check(folder):
    use(*SKILLS); import shot_check
    faults = kit.file_faults(folder, *(n + '.png' for n in NAMES))
    for n in NAMES:
        bad = kit.opened(folder, n + '.blend')
        if bad: faults.append(bad); continue
        objs, missing = kit.named('Head')
        if missing: faults += [f'{n}: {m}' for m in missing]; continue
        try: faults += [f'{n}: {x}' for x in shot_check.portrait(objs, n, quiet=True)]
        except ValueError as e: faults.append(f'{n}: {e}')
    return faults
