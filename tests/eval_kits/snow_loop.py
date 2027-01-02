"""Kit for evals/blender-particles/snow-loop: snow that is there on frame 1, falls, comes round after the frame range and is the same on a
frame reached in any order, whoever made it and with whatever tools. The check reads the file only: instances and particles."""
import math, os
import bpy
import numpy as np
from harness import use
from eval_kits import kit

SKILLS = ('blender-particles',)


def _yard():
    sc = kit.new(); sc.frame_start, sc.frame_end = 1, 48; sc.render.resolution_x, sc.render.resolution_y = 320, 200
    for name, v in (('ground', [(-20, -5, 0), (20, -5, 0), (20, 30, 0), (-20, 30, 0)]), ('wall', [(-8, 12, 0), (8, 12, 0), (8, 12, 5), (-8, 12, 5)])):
        me = bpy.data.meshes.new(name); me.from_pydata(v, [], [(0, 1, 2, 3)]); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.location = (0, -2, 1.7); cam.rotation_euler.x = math.radians(91); cam.data.lens = 35
    bpy.context.view_layer.update(); return sc


def solution(folder):
    use(*SKILLS); import particles
    _yard(); particles.snow(loop=True); kit.save(folder, 'snow.blend')


def naive(folder):
    """A particle system over the yard that starts to give out flakes on frame 1, as it comes."""
    sc = _yard(); me = bpy.data.meshes.new('sky'); me.from_pydata([(-6, 0, 5), (6, 0, 5), (6, 10, 5), (-6, 10, 5)], [], [(0, 1, 2, 3)]); e = bpy.data.objects.new('sky', me); sc.collection.objects.link(e)
    e.modifiers.new('p', 'PARTICLE_SYSTEM'); s = e.particle_systems[0].settings; s.count, s.frame_start, s.frame_end, s.lifetime = 3000, 1, 48, 120; s.effector_weights.gravity = .1
    kit.save(folder, 'snow.blend')


def _seen():
    """The places of all instances and live particles that the camera sees at this frame, in one order."""
    from bpy_extras.object_utils import world_to_camera_view as view
    from mathutils import Vector
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); P = []
    for i in dg.object_instances:
        if i.is_instance and max(i.matrix_world.to_scale()) > 1e-6: P.append(tuple(i.matrix_world.translation))
    for o in sc.objects:
        for s in o.evaluated_get(dg).particle_systems: P += [tuple(x.location) for x in s.particles if x.alive_state == 'ALIVE']
    P = [p for p in P if (lambda v: 0 <= v.x <= 1 and 0 <= v.y <= 1 and v.z > 0)(view(sc, sc.camera, Vector(p)))]
    a = np.array(P, float).reshape(-1, 3); return a[np.lexsort(a.T)] if len(a) else a


def _apart(a, b):
    """The share of the places in a that have nothing of b within 3 cm."""
    if not len(a) or not len(b): return 1.0
    return float(np.mean([np.abs(b - p).max(1).min() > .03 for p in a[::max(1, len(a) // 400)]]))


def check(folder):
    bad = kit.opened(folder, 'snow.blend')
    if bad: return [bad]
    sc = bpy.context.scene
    if not sc.camera: return ['there is no camera']
    if sc.frame_end - sc.frame_start != 47: return [f'the shot is {sc.frame_end - sc.frame_start + 1} frames and not 48']
    faults = []
    sc.frame_set(30); alone = _seen()
    for f in range(sc.frame_start, 50):
        sc.frame_set(f)
        if f == 1: first = _seen()
        if f == 2: second = _seen()
        if f == 30: played = _seen()
    after = _seen()
    if len(first) < 100: faults.append(f'only {len(first)} flakes in the picture on frame 1')
    if len(alone) != len(played) or _apart(alone, played) > .02: faults.append('frame 30 is not the same jumped to and played to')
    if len(after) == 0 or abs(len(after) - len(first)) > .03 * max(len(first), 1) or _apart(first, after) > .02: faults.append('frame 49 is not frame 1: the join shows')
    if len(first) and _apart(first, second) < .5: faults.append('the flakes do not move')
    return faults
