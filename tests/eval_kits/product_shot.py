"""Kit for evals/blender-lighting-render/product-shot: a small object lit, framed and in focus."""
import os
import bpy
from harness import pixels, use
from eval_kits import kit

SKILLS = ('blender-lighting-render', 'blender-modeling'); NEEDS = (); SLOW = True
PROFILE = [(0, 0), (.045, 0), (.05, .004), (.075, .07), (.08, .12), (.06, .19), (.035, .225), (.04, .25), (.037, .25), (.031, .225), (.055, .19), (.075, .12), (.07, .07), (.045, .008), (0, .008)]


def _vase():
    use(*SKILLS); import build as b
    kit.new(); m = bpy.data.materials.new('glaze'); m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.25, .45, .5, 1)
    return b.lathe('Vase', PROFILE, material=m)


def solution(folder):
    v = _vase(); import studio as s
    s.softbox([v]); s.camera([v], size=(800, 600), fstop=8); s.render(os.path.join(folder, 'shot.png'), 'draft', percent=50); kit.save(folder, 'shot.blend')


def naive(folder):
    v = _vase(); sc = bpy.context.scene
    bpy.ops.object.light_add(type='POINT', location=(4, 1, 6)); bpy.context.object.data.energy = 10
    bpy.ops.object.camera_add(location=(7.4, -6.9, 5), rotation=(1.1, 0, .82)); sc.camera = bpy.context.object
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 4; sc.cycles.use_denoising = False; sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 800, 600, 25
    sc.render.filepath = os.path.join(folder, 'shot.png'); bpy.ops.render.render(write_still=True); kit.save(folder, 'shot.blend')


def check(folder):
    use(*SKILLS); import shot_check
    faults = kit.file_faults(folder, 'shot.png'); bad = kit.opened(folder, 'shot.blend')
    if bad: return faults + [bad]
    objs, missing = kit.named('Vase')
    if missing: return faults + missing
    faults += [str(n) for n in shot_check.check(objs, quiet=True)]
    if bpy.context.scene.camera:
        f = shot_check.frame(objs)
        if f['fill'] < .15: faults.append(f'the vase fills {f["fill"]:.0%} of the frame: it is lost in the picture')
    if not kit.file_faults(folder, 'shot.png'):
        px = pixels(os.path.join(folder, 'shot.png'))[..., :3]; g = px @ [0.2126, 0.7152, 0.0722]
        if float(g.mean()) < .12: faults.append(f'shot.png is nearly black (mean grey {float(g.mean()):.2f})')
        if float((px.max(-1) > .996).mean()) > .5: faults.append('more than half of shot.png is burnt out')
        if float(g.max() - g.min()) < .2: faults.append('shot.png is one flat tone: nothing can be made out')
    return faults
