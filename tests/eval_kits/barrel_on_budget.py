"""Kit for evals/blender-modeling/barrel-on-budget: a game prop that looks round and stays inside its triangle budget."""
import bpy
from mathutils import Vector
from harness import use
from eval_kits import kit

SKILLS = ('blender-modeling',); NEEDS = (); BUDGET = 600


def solution(folder):
    use(*SKILLS); import build as b
    kit.new(); wood = bpy.data.materials.new('barrel wood'); wood.diffuse_color = (.45, .28, .15, 1)
    b.lathe('Barrel', [(0, 0), (.27, 0), (.285, .012), (.33, .22), (.345, .45), (.33, .68), (.285, .888), (.27, .90), (0, .90)], segments=20, material=wood)
    kit.save(folder, 'barrel.blend')


def naive(folder):
    kit.new(); bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=.33, depth=.9, location=(0, 0, .45)); o = bpy.context.object; o.name = 'Barrel'
    o.modifiers.new('Subdivision', 'SUBSURF').levels = 2; kit.save(folder, 'barrel.blend')


def check(folder):
    use(*SKILLS); import mesh_check
    bad = kit.opened(folder, 'barrel.blend')
    if bad: return [bad]
    objs, faults = kit.named('Barrel')
    if faults: return faults
    rows, total = mesh_check.check(objs, budget=BUDGET, quiet=True, expect_size=(.5, 1.5)); faults += [f'{name}: {n}' for name, _, notes in rows for n in notes]
    if total > BUDGET: faults.append(f'the barrel is {total} triangles; the budget is {BUDGET}')
    if total < 60: faults.append(f'the barrel is only {total} triangles: it cannot read as round')
    tall = max((objs[0].matrix_world @ Vector(c)).z for c in objs[0].bound_box) - min((objs[0].matrix_world @ Vector(c)).z for c in objs[0].bound_box)
    if not .8 <= tall <= 1.0: faults.append(f'the barrel is {tall:.2f} m tall; the brief says 90 cm')
    return faults
