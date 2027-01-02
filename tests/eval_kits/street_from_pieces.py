"""Kit for evals/blender-architecture/street-from-pieces: a street of reused pieces on a grid, for a game on a phone."""
import os
import bpy
from harness import use
from eval_kits import kit

SKILLS = ('blender-architecture', 'blender-export'); NEEDS = ()


def solution(folder):
    use(*SKILLS); import export, kit as town
    kit.new(); plan = ''.join(f'house h{i} at {3 * i},0\nlevel 0\n  ###\n  ###\n  south WDW\nlevel 1\n  ###\n  ###\n  south WWW\n  roof 0..2 0..1 at 2 ridge x\n' for i in range(4))
    made = town.place(plan)
    export.prop(made.root, os.path.join(folder, 'street.glb'), target='godot'); kit.save(folder, 'street.blend')


def naive(folder):
    kit.new()
    for i in range(4):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(6.2 * i + 3, 2, 3)); o = bpy.context.object; o.scale = (6, 4, 6)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(folder, 'street.glb')); kit.save(folder, 'street.blend')


def check(folder):
    doc, fault = kit.glb(folder, 'street.glb')
    if fault: return [fault]
    fault = kit.opened(folder, 'street.blend')
    if fault: return [fault]
    faults = []; meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    shared = len(meshes) - len({o.data.name for o in meshes})
    if len(meshes) < 20 or shared < len(meshes) / 2: faults.append(f'{len(meshes)} objects of {len({o.data.name for o in meshes})} meshes: pieces are not reused')
    mats = len(doc.get('materials', []))
    if not 1 <= mats <= 4: faults.append(f'{mats} materials: a phone pays for each')
    if len(doc.get('meshes', [])) > len(meshes) / 2: faults.append('the file holds a mesh for each object, not one for each piece')
    return faults
