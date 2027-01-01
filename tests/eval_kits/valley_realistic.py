"""Kit for evals/blender-environments/valley-realistic, and the measures that valley_cel shares: a view at a person's height over near things to
far ones, whoever built it and with whatever tools."""
import math, os, sys
import bpy
import numpy as np
from mathutils import Vector
from harness import use
from eval_kits import kit

SKILLS = ('blender-environments',); NEEDS = (); SLOW = True
EXAMPLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'examples')


def build(folder, look, stem, **changes):
    if EXAMPLES not in sys.path: sys.path.append(EXAMPLES)
    import valley
    kit.new(); valley.build(look, size=(960, 540), detail=.02, trees=10, **changes)
    sc = bpy.context.scene; kit.save(folder, f'{stem}.blend'); sc.render.filepath = os.path.join(folder, f'{stem}.png'); bpy.ops.render.render(write_still=True)


def plain(folder, stem):
    kit.new(); sc = bpy.context.scene; bpy.ops.mesh.primitive_plane_add(size=80)
    for i in range(8): bpy.ops.mesh.primitive_cone_add(radius1=1, depth=4, location=(i * 5 - 18, 6 + i % 3 * 4, 2))
    c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(c); sc.camera = c; c.location = (0, -30, 12); c.rotation_euler.x = math.radians(72)
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 2; sc.render.resolution_x, sc.render.resolution_y = 960, 540
    kit.save(folder, f'{stem}.blend'); sc.render.filepath = os.path.join(folder, f'{stem}.png'); bpy.ops.render.render(write_still=True)


def view(folder, stem):
    """-> (faults, the picture as rows from the bottom up, or None)"""
    bad = kit.opened(folder, f'{stem}.blend')
    if bad: return [bad], None
    sc = bpy.context.scene; cam = sc.camera
    if cam is None: return ['there is no camera'], None
    faults = []; dg = bpy.context.evaluated_depsgraph_get(); eye = cam.matrix_world.translation
    frame = [v / -v.z for v in cam.data.view_frame(scene=sc)]; R = cam.matrix_world.to_quaternion()
    def cast(way, at=eye):
        for _ in range(8):
            ok, where, _, _, obj, _ = sc.ray_cast(dg, at, way)
            if not ok: return None
            m = [s.material for s in obj.material_slots if s.material]
            if m and all(any(n.type == 'OUTPUT_MATERIAL' and n.inputs['Volume'].is_linked and not n.inputs['Surface'].is_linked for n in x.node_tree.nodes) for x in m): at = where + way * .01; continue        # fog is not a thing
            return where
        return None
    def way(u, v): return (R @ frame[2].lerp(frame[1], u).lerp(frame[3].lerp(frame[0], u), v)).normalized()
    under = cast(Vector((0, 0, -1)))
    if under is None or not .9 <= eye.z - under.z <= 3.0: faults.append('the camera does not stand at the height of a person')
    open_ = far = 0
    for u in np.linspace(.02, .98, 40):
        gap = deep = False
        for v in np.linspace(.02, .98, 120):
            d = way(u, v); hit = cast(d)
            if hit is None: gap |= d.z < -2e-3
            elif d.z > 2e-3 and (hit - eye).length > 300: deep = True          # it stands above eye level, far off: flat land to the horizon is no distance
        open_ += gap; far += deep
    if open_: faults.append(f'sky shows below eye level in {open_} of 40 columns: the world ends in the picture')
    if far < 10: faults.append(f'only {far} of 40 columns show anything standing above eye level beyond 300 m: there are no hills or woods far off')
    near_ = tall = 0
    for i in dg.object_instances:
        o = i.object
        if o.type != 'MESH' or o.original.hide_render: continue
        p = i.matrix_world.translation
        if i.is_instance and (p - eye).length < 25: near_ += 1
        if (p - eye).length < 120 and max((i.matrix_world @ Vector(c)).z for c in o.bound_box) - min((i.matrix_world @ Vector(c)).z for c in o.bound_box) > 4: tall += 1
    if near_ < 300: faults.append(f'only {near_} things grow or lie near the feet')
    if tall < 4: faults.append('fewer than four things as tall as a tree')
    p = os.path.join(folder, f'{stem}.png')
    if not os.path.exists(p): return faults + [f'{stem}.png was not rendered'], None
    im = bpy.data.images.load(p, check_existing=False); w, h = im.size
    if (w, h) != (960, 540): faults.append(f'{stem}.png is {w} by {h}, not 960 by 540')
    px = np.array(im.pixels[:]).reshape(h, w, 4)[..., :3]
    return faults, px


def solution(folder):
    use(*SKILLS); build(folder, 'real', 'valley', samples=8, grass=8.0)


def naive(folder): plain(folder, 'valley')


def check(folder):
    faults, px = view(folder, 'valley')
    if px is None: return faults
    if len(np.unique((px * 31).astype(int).reshape(-1, 3), axis=0)) < 400: faults.append('the picture is nearly flat colours: it does not look like a photograph')
    if not any(o.type == 'LIGHT' for o in bpy.context.scene.objects) and not bpy.context.scene.world: faults.append('nothing lights it')
    return faults
