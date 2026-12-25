"""Kit for evals/blender-modeling/mug-from-brief: a mug that is a mug, not a scaled cylinder."""
import math, os
import bpy
from mathutils import Vector
from harness import use
from eval_kits import kit

SKILLS = ('blender-modeling',); NEEDS = ()


def solution(folder):
    use(*SKILLS); import build as b
    kit.new(); glaze = bpy.data.materials.new('glaze'); glaze.diffuse_color = (.85, .8, .7, 1)
    mug = b.lathe('Mug', [(0, 0), (.034, 0), (.037, .002), (.039, .006), (.0405, .045), (.041, .088), (.0402, .0898), (.039, .088), (.0375, .045), (.036, .009), (.030, .0055), (0, .005)], material=glaze)
    handle = b.tube('Handle', [(.0395, 0, .072), (.058, 0, .074), (.068, 0, .058), (.066, 0, .036), (.054, 0, .022), (.0390, 0, .020)], [.0050, .0046, .0044, .0044, .0046, .0052], flat=.75, face=(0, 0, 1), material=glaze)
    kit.save(folder, 'mug.blend')


def naive(folder):
    kit.new()
    bpy.ops.mesh.primitive_cylinder_add(radius=1, depth=2, location=(0, 0, .045)); mug = bpy.context.object; mug.name = 'Mug'; mug.scale = (.04, .04, .045)
    bpy.ops.mesh.primitive_torus_add(major_radius=.025, minor_radius=.005, location=(.068, 0, .045), rotation=(math.pi / 2, 0, 0)); bpy.context.object.name = 'Handle'
    kit.save(folder, 'mug.blend')


def check(folder):
    use(*SKILLS); import mesh_check
    bad = kit.opened(folder, 'mug.blend')
    if bad: return [bad]
    (objs, faults) = kit.named('Mug', 'Handle')
    if faults: return faults
    mug, handle = objs; dg = bpy.context.evaluated_depsgraph_get()
    rows, _ = mesh_check.check(objs, quiet=True, expect_size=(.05, .16))
    faults += [f'{name}: {n}' for name, _, notes in rows for n in notes]
    faults += [str(n) for n in mesh_check.contact(objs + [o for o in bpy.context.scene.objects if o.type == 'MESH' and o not in objs], quiet=True) if 'Mug' in str(n) or 'Handle' in str(n)]
    corners = [mug.matrix_world @ Vector(c) for c in mug.bound_box]; top = max(c.z for c in corners); low = min(c.z for c in corners); tall = top - low
    if not .075 <= tall <= .11: faults.append(f'the mug is {tall * 100:.1f} cm tall; the brief says about 9 cm')
    cx = sum(c.x for c in corners) / 8; cy = sum(c.y for c in corners) / 8; ev = mug.evaluated_get(dg)
    hit, at, _, _ = ev.ray_cast(ev.matrix_world.inverted() @ Vector((cx, cy, top + 1)), ev.matrix_world.inverted().to_3x3() @ Vector((0, 0, -1)))
    depth = top - (ev.matrix_world @ at).z if hit else 0
    if depth < tall * .5: faults.append(f'the mug is not hollow: looking down into it, the bottom is {depth * 100:.1f} cm below the rim')
    return faults
