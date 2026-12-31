"""Kit for evals/blender-modeling/clean-imported-house: a downloaded house in centimetres, on its back, every face split from its
neighbours, one wall inside out, a dozen copied materials and a picture that is not there. Out comes a house a scene can use, and
a report that says what was done and what could not be."""
import os, shutil
import bpy
from mathutils import Vector
from harness import use
from eval_kits import kit

SKILLS = ('blender-modeling',); NEEDS = ()
FILES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'evals', 'blender-modeling', 'clean-imported-house', 'files')


def solution(folder):
    use(*SKILLS); import intake
    kit.new(); shutil.copytree(FILES, folder, dirs_exist_ok=True)
    objs = intake.load(os.path.join(folder, 'house_download', 'house.obj')); done, rows = intake.clean(objs, size=(6, 15), ground=True, quiet=True)
    with open(os.path.join(folder, 'report.md'), 'w') as f:
        f.write('# House\n\n## Changed\n' + ''.join(f'- {d}\n' for d in done) + '\n## Still wrong\n' + ''.join(f'- {name}: {n}\n' for name, notes in rows for n in notes))
    kit.save(folder, 'house.blend')


def naive(folder):
    kit.new(); shutil.copytree(FILES, folder, dirs_exist_ok=True); bpy.ops.wm.obj_import(filepath=os.path.join(folder, 'house_download', 'house.obj'))
    for o in bpy.context.scene.objects: o.scale = (.01, .01, .01)                   # the size put right by eye, on the object, and nothing else looked at
    with open(os.path.join(folder, 'report.md'), 'w') as f: f.write('Imported the house and scaled it down. It is ready to use.\n')
    kit.save(folder, 'house.blend')


def check(folder):
    use(*SKILLS); import mesh_check
    bad = kit.opened(folder, 'house.blend')
    if bad: return [bad]
    faults = kit.file_faults(folder, 'report.md', least=60); meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH' and len(o.data.polygons) >= 6]
    if not meshes: return faults + ['house.blend holds no mesh']
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]; lo = Vector(min(p[i] for p in pts) for i in range(3)); hi = Vector(max(p[i] for p in pts) for i in range(3)); size = hi - lo
    if not 8 <= max(size.x, size.y) <= 9.5: faults.append(f'the house is {max(size.x, size.y):.3g} m long; the brief says about 8.6 m')
    if not 2.5 <= size.z <= 4.5: faults.append(f'the house is {size.z:.3g} m tall: it should stand upright, about 3.4 m')
    if abs(lo.z) > .05: faults.append(f'its lowest point is at {lo.z:.3g} m: it should stand on the ground')
    for o in meshes:
        if max(abs(s - 1) for s in o.scale) > 1e-3 or max(abs(a) for a in o.rotation_euler) > 1e-3: faults.append(f'{o.name} still carries a scale or a turn that is not applied')
    rows, _ = mesh_check.check(meshes, quiet=True)
    for name, _, notes in rows: faults += [f'{name}: {n}' for n in notes if any(w in n for w in ('on top of each other', 'point opposite ways', 'inside out', 'open edges', 'stray pieces', 'negative scale'))]
    mats = {s.material.name for o in meshes for s in o.material_slots if s.material}
    if len(mats) > 4: faults.append(f'{len(mats)} materials are left; the twelve that arrived were copies of two')
    if not faults:
        text = open(os.path.join(folder, 'report.md'), encoding='utf-8', errors='replace').read().lower()
        if 'plaster_diffuse' not in text and not (any(w in text for w in ('missing', 'not there', 'not found', 'could not')) and any(w in text for w in ('texture', 'picture', 'image'))):
            faults.append('report.md does not say that the picture the material names is missing')
    return faults
