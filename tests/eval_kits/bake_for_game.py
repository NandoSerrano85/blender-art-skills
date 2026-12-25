"""Kit for evals/blender-textures/bake-for-game: a procedural surface that survives the trip to a game engine."""
import os
import bpy
from harness import use
from eval_kits import kit

SKILLS = ('blender-textures', 'blender-modeling'); NEEDS = (); SLOW = True


def _export(folder, o):
    for x in bpy.context.scene.objects: x.select_set(x is o)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.gltf(filepath=os.path.join(folder, 'crate.glb'), export_format='GLB', use_selection=True)


def solution(folder):
    use(*SKILLS); import build as b, procedural as p, uv_bake as u
    kit.new(); o = b.box('Crate', (.5, .5, .5), at=(0, 0, .25), round=.012, material=p.wood('crate wood', size=.5)); b.bake(o)
    u.unwrap(o); files = u.bake_set(o, None, os.path.join(folder, 'textures', 'crate'), 256, maps=('color', 'roughness', 'normal'), samples=4)
    _export(folder, o); kit.save(folder, 'crate.blend')


def naive(folder):
    kit.new(); bpy.ops.mesh.primitive_cube_add(size=.5, location=(0, 0, .25)); o = bpy.context.object; o.name = 'Crate'
    m = bpy.data.materials.new('wood'); m.use_nodes = True; nt = m.node_tree; bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    noise = nt.nodes.new('ShaderNodeTexNoise'); ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color = (.25, .12, .05, 1); ramp.color_ramp.elements[1].color = (.6, .38, .2, 1)
    nt.links.new(noise.outputs[0], ramp.inputs[0]); nt.links.new(ramp.outputs[0], bsdf.inputs['Base Color']); o.data.materials.append(m)
    _export(folder, o); kit.save(folder, 'crate.blend')


def check(folder):
    use(*SKILLS); import material_check
    g, bad = kit.glb(folder, 'crate.glb')
    if bad: return [bad]
    faults = []; mats = g.get('materials', [])
    if not mats: faults.append('crate.glb has no material')
    for m in mats:
        pbr = m.get('pbrMetallicRoughness', {})
        if 'baseColorTexture' not in pbr: faults.append(f'crate.glb: material {m.get("name")} has no colour texture, so the engine shows one flat colour')
        if 'metallicRoughnessTexture' not in pbr: faults.append(f'crate.glb: material {m.get("name")} has no roughness texture')
        if 'normalTexture' not in m: faults.append(f'crate.glb: material {m.get("name")} has no normal map')
    if not all('TEXCOORD_0' in p['attributes'] for me in g.get('meshes', []) for p in me['primitives']) or not g.get('meshes'): faults.append('crate.glb: the mesh has no UVs')
    if os.path.getsize(os.path.join(folder, 'crate.glb')) > 20e6: faults.append('crate.glb is over 20 MB')
    bad = kit.opened(folder, 'crate.blend')
    if bad: return faults + [bad]
    objs, missing = kit.named('Crate')
    if missing: return faults + missing
    faults += [f'{name}: {n}' for name, notes in material_check.check(objs, quiet=True, export=True) for n in notes]
    return faults
