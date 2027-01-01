"""Kit for evals/blender-environments/meadow-valley: a standing view of ground that does not end in the picture, fine at the feet, with things
standing on it, whoever built it and with whatever tools."""
import math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from harness import use
from eval_kits import kit

SKILLS = ('blender-environments',); NEEDS = ()


def _camera(z):
    c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); bpy.context.scene.collection.objects.link(c); bpy.context.scene.camera = c
    c.location = (0, -40, z); c.rotation_euler = (math.radians(89), 0, 0); c.data.lens = 35
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 1280, 720; bpy.context.view_layer.update(); return c


def _rock(name, r):
    V = [(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0), (0, 0, r * 1.4)]
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], [(0, 3, 2, 1), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]); return bpy.data.objects.new(name, me)


def solution(folder):
    use(*SKILLS); import scene
    kit.new(); g = scene.ground(140, relief=2, backdrop_rise=20, near=(0, -40), seed=3); cam = _camera(scene.height_at(0, -40, on=g) + 1.7)
    scene.scatter([_rock('a', .4), _rock('b', .7), _rock('c', 1.0)], g, count=90, patches=(20, .6), seen_by=cam, seed=2); scene.foreground_patch(cam, g, reach=14)
    kit.save(folder, 'valley.blend')


def naive(folder):
    kit.new(); bpy.ops.mesh.primitive_plane_add(size=100); _camera(1.7)
    for i in range(6): bpy.ops.mesh.primitive_ico_sphere_add(radius=1, location=(i * 4 - 10, 0, 3))
    kit.save(folder, 'valley.blend')


def check(folder):
    bad = kit.opened(folder, 'valley.blend')
    if bad: return [bad]
    sc = bpy.context.scene; cam = sc.camera; faults = []
    if cam is None: return ['there is no camera']
    dg = bpy.context.evaluated_depsgraph_get(); meshes = [o for o in sc.objects if o.type == 'MESH' and not o.hide_render]
    if not meshes: return ['there is nothing in the scene']
    land = max(meshes, key=lambda o: o.dimensions.x * o.dimensions.y); W = land.matrix_world
    ev = land.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles(); V = [W @ v.co for v in me.vertices]; tree = BVHTree.FromPolygons(V, [tuple(t.vertices) for t in me.loop_triangles]); ev.to_mesh_clear()
    if max(land.dimensions.x, land.dimensions.y) < 60: faults.append('the ground is too small for a valley')
    eye = cam.matrix_world.translation; under = tree.ray_cast(eye, Vector((0, 0, -1)))[0]
    if under is None or not 0.9 <= eye.z - under.z <= 3.0: faults.append('the camera does not stand at a person\'s height above the ground')
    frame = [v / -v.z for v in cam.data.view_frame(scene=sc)]; R = cam.matrix_world.to_quaternion()
    def way(u, v): return (R @ frame[2].lerp(frame[1], u).lerp(frame[3].lerp(frame[0], u), v)).normalized()
    open_ = 0
    for u in np.linspace(.02, .98, 25):
        for v in np.linspace(.02, .98, 160):
            d = way(u, v)
            if d.z < -2e-3 and not sc.ray_cast(dg, eye, d)[0]: open_ += 1; break
    if open_: faults.append(f'sky shows below eye level in {open_} of 25 columns: the world ends in the picture')
    rise = max(v.z for v in V if (v - eye).length > 40) - (under.z if under else 0) if any((v - eye).length > 40 for v in V) else 0
    if rise < 6: faults.append('the land does not rise behind')
    # the ground near the camera, patch or ground itself: the edge of the face each low ray hits, in pixels
    sizes = []; px = (frame[1] - frame[2]).length / sc.render.resolution_x
    for u in np.linspace(.1, .9, 9):
        d = way(u, .06); ok, where, _, face, obj, _ = sc.ray_cast(dg, eye, d)
        if not ok: continue
        o = obj.evaluated_get(dg); m = o.data
        if face < len(m.polygons):
            P = [obj.matrix_world @ m.vertices[i].co for i in m.polygons[face].vertices]; edge = float(np.median([(P[i] - P[i - 1]).length for i in range(len(P))])); sizes.append(edge / ((where - eye).length * px))
    if not sizes or np.median(sizes) > 80: faults.append('the ground at the foot of the picture is coarse')
    things = []
    for i in dg.object_instances:
        o = i.object
        if o.type != 'MESH' or o.original == land or not len(o.data.vertices): continue
        M = i.matrix_world; P = [M @ v.co for v in o.data.vertices]
        if max(p.x for p in P) - min(p.x for p in P) > 20: continue
        things.append(P)
    if len(things) < 40: faults.append(f'only {len(things)} things on the ground')
    floating = 0
    for P in things:
        low = min(P, key=lambda p: p.z); hit = tree.ray_cast(Vector((low.x, low.y, 1e4)), Vector((0, 0, -1)))[0]
        h = max(p.z for p in P) - low.z
        if hit is not None and low.z - hit.z > max(.05, .1 * h): floating += 1
    if floating > len(things) * .05: faults.append(f'{floating} of {len(things)} things float')
    return faults
