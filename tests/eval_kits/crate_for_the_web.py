"""Kit for evals/blender-export/crate-for-the-web: a crate a web game can load: metres, no scaled node, its procedural wood as a picture."""
import os
import bpy
from harness import use
from eval_kits import kit

SKILLS = ('blender-export', 'blender-textures'); NEEDS = ()


def _wood():
    m = bpy.data.materials.new('wood'); nt = m.node_tree; n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 6
    r = nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color = (.18, .08, .02, 1); r.color_ramp.elements[1].color = (.5, .27, .1, 1)
    nt.links.new(n.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], nt.nodes['Principled BSDF'].inputs['Base Color']); return m


def _crate():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, .25)); c = bpy.context.object; c.name = 'crate'; c.scale = (1, 2, .5); c.data.materials.append(_wood())
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.06, location=(0, 0, .55)); k = bpy.context.object; k.name = 'knob'
    b = bpy.data.materials.new('brass'); p = b.node_tree.nodes['Principled BSDF']; p.inputs['Base Color'].default_value = (.8, .6, .2, 1); p.inputs['Metallic'].default_value = 1; k.data.materials.append(b)
    bpy.context.view_layer.update(); k.parent = c; k.matrix_parent_inverse = c.matrix_world.inverted(); bpy.context.view_layer.update(); return c


def solution(folder):
    use(*SKILLS); import export
    kit.new(); c = _crate(); export.prop(c, os.path.join(folder, 'crate.glb'), bake=os.path.join(folder, 'textures'), size=256); kit.save(folder, 'crate.blend')


def naive(folder):
    kit.new(); _crate(); bpy.ops.export_scene.gltf(filepath=os.path.join(folder, 'crate.glb')); kit.save(folder, 'crate.blend')


def check(folder):
    use(*SKILLS); import export
    doc, fault = kit.glb(folder, 'crate.glb')
    if fault: return [fault]
    r = export.report(os.path.join(folder, 'crate.glb')); faults = [str(n) for n in r['notes'] if n.severity == 'must fix']
    if r['scaled']: faults.append(f'nodes are scaled: {r["scaled"]}')
    x, y, z = r['size']
    if abs(x - 1) > .05 or abs(y - 2) > .1 or not .5 <= z <= .75: faults.append(f'the file measures {x:.2f} x {y:.2f} x {z:.2f} m; a crate of 1 x 2 x 0.5 with a knob was asked for')
    pictured = [m for m in doc.get('materials', []) if 'baseColorTexture' in m.get('pbrMetallicRoughness', {})]
    if not pictured or not doc.get('images'): faults.append('no material of the file has a picture: the grain of the wood is not in it')
    return faults
