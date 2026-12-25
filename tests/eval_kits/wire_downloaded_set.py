"""Kit for evals/blender-textures/wire-downloaded-set: a downloaded PBR set wired so that every map is read as what it is."""
import os, shutil
import bpy
from harness import use
from eval_kits import kit

SKILLS = ('blender-textures', 'blender-modeling'); NEEDS = ()
FILES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'evals', 'blender-textures', 'wire-downloaded-set', 'files')
MAPS = {'Color': 'sRGB', 'NormalDX': 'Non-Color', 'Roughness': 'Non-Color', 'AmbientOcclusion': 'Non-Color', 'Displacement': 'Non-Color'}


def make_files(dest=FILES, size=64):
    """Write the small stand-in for a downloaded set (ambientCG naming, DirectX normal map only). Run once; the files are kept in the repository."""
    import numpy as np
    d = os.path.join(dest, 'Planks012_1K-PNG'); os.makedirs(d, exist_ok=True); rng = np.random.default_rng(7)
    grain = np.repeat(rng.random((size, 1)), size, 1) * .25 + rng.random((size, size)) * .08
    pics = {'Color': np.stack([.45 + grain, .30 + grain * .8, .18 + grain * .5], -1), 'Roughness': np.stack([.55 + grain] * 3, -1), 'AmbientOcclusion': np.stack([.9 + grain * .3] * 3, -1),
            'Displacement': np.stack([.5 + grain] * 3, -1), 'NormalDX': np.stack([.5 + (grain - .15) * .4, .5 - (grain - .15) * .4, np.ones((size, size))], -1)}
    for k, a in pics.items():
        img = bpy.data.images.new(k, size, size, alpha=False); img.colorspace_settings.name = 'Non-Color'
        img.pixels.foreach_set(np.concatenate([np.clip(a, 0, 1), np.ones((size, size, 1))], -1).astype(np.float32).ravel())
        img.filepath_raw = os.path.join(d, f'Planks012_1K-PNG_{k}.png'); img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)


def _floor(folder):
    kit.new(); shutil.copytree(FILES, folder, dirs_exist_ok=True)
    bpy.ops.mesh.primitive_plane_add(size=2); o = bpy.context.object; o.name = 'Floor'; return o


def solution(folder):
    use(*SKILLS); import pbr
    o = _floor(folder); pbr.box_uv(o, metres=1.0)
    o.data.materials.append(pbr.material(os.path.join(folder, 'Planks012_1K-PNG'), size=1.0))
    kit.save(folder, 'floor.blend')


def naive(folder):
    o = _floor(folder); m = bpy.data.materials.new('planks'); m.use_nodes = True; nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    for k, sock in (('Color', 'Base Color'), ('Roughness', 'Roughness'), ('NormalDX', 'Normal')):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(folder, 'Planks012_1K-PNG', f'Planks012_1K-PNG_{k}.png')); nt.links.new(t.outputs[0], b.inputs[sock])
    o.data.materials.append(m); kit.save(folder, 'floor.blend')


def check(folder):
    use(*SKILLS); import material_check
    bad = kit.opened(folder, 'floor.blend')
    if bad: return [bad]
    (objs, faults) = kit.named('Floor')
    if faults: return faults
    o = objs[0]; mats = [m for m in o.data.materials if m and m.node_tree]
    if not mats: return ['Floor has no material with nodes']
    faults += [f'{name}: {n}' for name, notes in material_check.check([o], quiet=True) for n in notes]
    nodes = [n for m in mats for n in m.node_tree.nodes]; used = {}
    for n in nodes:
        if n.type == 'TEX_IMAGE' and n.image and any(s.links for s in n.outputs):
            for k in MAPS:
                if n.image.filepath.replace('\\', '/').endswith(f'_{k}.png'): used[k] = n.image.colorspace_settings.name
    for k in ('Color', 'Roughness', 'NormalDX'):
        if k not in used: faults.append(f'the {k} map of the set is not used')
        elif used[k] != MAPS[k]: faults.append(f'the {k} map is read as {used[k]}, it must be {MAPS[k]}')
    if not any(n.type == 'NORMAL_MAP' for n in nodes): faults.append('there is no Normal Map node')
    if not o.data.uv_layers: faults.append('Floor has no UVs')
    return faults
