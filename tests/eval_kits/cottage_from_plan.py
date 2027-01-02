"""Kit for evals/blender-architecture/cottage-from-plan: a house a character can walk into: walls with thickness, a door on its hinge."""
import math
import os
import bpy
from mathutils import Vector
from harness import use
from eval_kits import kit

SKILLS = ('blender-architecture', 'blender-export'); NEEDS = ()


def solution(folder):
    use(*SKILLS); import export, house
    kit.new(); p = house.Plan([(0, 0), (8, 0), (8, 6), (0, 6)], storeys=2, storey=2.6, upper='render')
    p.door(0, at=4)
    for s in (0, 1):
        for at in (1.5, 6.5): p.window(0, at=at, storey=s)
        p.window(2, at=4, storey=s)
    p.roof('gable', pitch=45)
    made = house.build(p, name='house'); made['leaf'][0].name = 'door'
    export.prop(made['root'][0], os.path.join(folder, 'house.glb')); kit.save(folder, 'house.blend')


def naive(folder):
    kit.new()
    def box(name, size, at):
        bpy.ops.mesh.primitive_cube_add(size=1, location=at); o = bpy.context.object; o.name = name; o.scale = size
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); return o
    box('walls', (8, 6, 5.2), (4, 3, 2.6)); box('door', (1, .05, 2), (4, -.03, 1))
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=5.6, depth=2.4, location=(4, 3, 6.4), rotation=(0, 0, math.pi / 4))
    bpy.ops.export_scene.gltf(filepath=os.path.join(folder, 'house.glb')); kit.save(folder, 'house.blend')


def _span(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def check(folder):
    use(*SKILLS); import export
    doc, fault = kit.glb(folder, 'house.glb')
    if fault: return [fault]
    faults = [str(n) for n in export.report(os.path.join(folder, 'house.glb'))['notes'] if n.severity == 'must fix']
    fault = kit.opened(folder, 'house.blend')
    if fault: return faults + [fault]
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    if not meshes: return faults + ['house.blend holds no mesh']
    lo, hi = _span(meshes); wide, deep = sorted((hi[0] - lo[0], hi[1] - lo[1]), reverse=True); tall = hi[2] - lo[2]
    if not (7.8 <= wide <= 10 and 5.8 <= deep <= 8.5 and 5.8 <= tall <= 11): faults.append(f'it measures {wide:.1f} x {deep:.1f} x {tall:.1f} m; 8 x 6 m and two storeys under a pitched roof were asked for')
    # Walls: from the middle of the house, level rays must meet an inner face and then the outer one, a wall's thickness further on.
    dg = bpy.context.evaluated_depsgraph_get(); middle = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2] + 1.4)); thick = 0; rays = 32
    for k in range(rays):
        a = (k + .5) / rays * math.tau; way = Vector((math.cos(a), math.sin(a), 0))
        hit, at, *_ = bpy.context.scene.ray_cast(dg, middle, way)
        if not hit: continue
        again, beyond, *_ = bpy.context.scene.ray_cast(dg, at + way * .001, way)
        thick += again and .06 <= (beyond - at).length <= .8
    if thick < rays * .6: faults.append(f'from inside, only {thick} of {rays} rays pass through a wall with thickness')
    found, missing = kit.named('door'); faults += missing
    if found:
        door = found[0]; a, b = _span([door]); w, h = max(b[0] - a[0], b[1] - a[1]), b[2] - a[2]
        if not (.7 <= w <= 1.3 and 1.9 <= h <= 2.5): faults.append(f'the door is {w:.2f} by {h:.2f} m; a person of 1.7 m needs about 0.8 by 2.0')
        i = 0 if b[0] - a[0] > b[1] - a[1] else 1; o = door.matrix_world.translation[i]
        if min(abs(o - a[i]), abs(o - b[i])) > .12: faults.append('the origin of the door is not at a side edge: it does not turn on its hinge')
    return faults
