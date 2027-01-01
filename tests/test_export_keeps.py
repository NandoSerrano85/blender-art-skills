"""blender-export, what it must keep: a person's files, the scene, and the look of every material. Each case is a thing two reviews found lost.
A look is judged by rendering the scene beside the written file, and a note is checked against the file's own numbers.
"""
SECONDS = 150
import json, math, os, shutil, struct
import numpy as np
from harness import case, expect, near, main, out, gltf_json
from export_kit import named, quiet, raises, link, paint, noisy, picture, mesh, box, lamp, camera, snapshot, nodes_by_name
import bpy
from mathutils import Matrix, Vector
import export


def musts(notes): return [n for n in notes if n.severity == 'must fix']


def folder(name):
    d = out(name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d); return d


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f: f.write(text)


def read(path):
    with open(path) as f: return f.read()


def checks(name, w=16, h=16, alpha=None):
    """A checked picture on disk, with holes where alpha says."""
    img = bpy.data.images.new(name, w, h, alpha=True); y, x = np.mgrid[:h, :w]; dark = ((x // 4 + y // 4) % 2).astype(np.float32)
    a = np.ones((h, w, 4), np.float32); a[..., 0] = .8 - .7 * dark; a[..., 1] = .2 + .5 * dark; a[..., 2] = .1
    if alpha is not None: a[..., 3] = 1 - dark
    img.pixels.foreach_set(a.ravel()); img.filepath_raw = out(name + '.png'); img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
    return bpy.data.images.load(out(name + '.png'))


def card(name='leaf', material=None):
    o = mesh(name, [(-1, 0, 0), (1, 0, 0), (1, 0, 2), (-1, 0, 2)], [(0, 1, 2, 3)], material=material or paint(name + ' paint'))
    uv = o.data.uv_layers.new(name='UVMap')
    for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]): uv.data[i].uv = c
    return o


def surface(m):
    nt = m.node_tree; return nt, nt.nodes['Principled BSDF'], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')


def image_node(m, img):
    nt = m.node_tree; t = nt.nodes.new('ShaderNodeTexImage'); t.image = img; return t


def leaf(name='leafm', backwards=False, plain=None):
    m = paint(name, (.1, .4, .05)); nt, p, o = surface(m); mix = nt.nodes.new('ShaderNodeMixShader'); clear = nt.nodes.new('ShaderNodeBsdfTransparent')
    if plain is None:
        t = image_node(m, checks(name + ' cut', alpha=True)); nt.links.new(t.outputs['Color'], p.inputs['Base Color']); nt.links.new(t.outputs['Alpha'], mix.inputs[0])
    else: mix.inputs[0].default_value = plain
    nt.links.new((p if backwards else clear).outputs[0], mix.inputs[1]); nt.links.new((clear if backwards else p).outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], o.inputs['Surface'])
    return m


# ------------------------------------------------------------------ a person's files
@case('a target that is a folder or a link is refused, and nothing in it or behind it is touched')
def _():
    d = folder('k106'); box('chair'); put(os.path.join(d, 'chair.glb', 'work.txt'), 'mine')
    raises(lambda: export.scene(os.path.join(d, 'chair.glb')), 'is a folder'); expect(read(os.path.join(d, 'chair.glb', 'work.txt')) == 'mine', 'a file in the folder was lost')
    put(os.path.join(d, 'real.glb'), 'mine'); os.symlink(os.path.join(d, 'real.glb'), os.path.join(d, 'link.glb'))
    raises(lambda: export.scene(os.path.join(d, 'link.glb')), 'is a link'); expect(os.path.islink(os.path.join(d, 'link.glb')) and read(os.path.join(d, 'real.glb')) == 'mine', 'the link or its file was changed')


@case('a file that no export wrote is never written over, whatever its name: the target, a buffer, a picture; one an export wrote is')
def _():
    d = folder('k106b'); o = box('chair', material=paint('m', (.5, .2, .1))); surface(o.active_material)
    nt, p, _o = surface(o.active_material); nt.links.new(image_node(o.active_material, checks('bark')).outputs['Color'], p.inputs['Base Color']); o.data.uv_layers.new(name='UVMap')
    for ending, mine in (('.glb', 'chair.glb'), ('.gltf', 'chair.bin'), ('.usda', 'textures/bark.png'), ('.fbx', 'chair.fbx')):
        e = folder('k106b/' + ending[1:]); put(os.path.join(e, mine), 'mine')
        raises(lambda: export.scene(os.path.join(e, 'chair' + ending)), 'would write over'); expect(read(os.path.join(e, mine)) == 'mine', f'{mine} was written over')
        left = sorted(x for x in os.listdir(e)); expect(left == [mine.split('/')[0]], f'{ending}: a refused export left {left}')
    p_ = os.path.join(d, 'again.gltf'); export.scene(p_); o.location.x = 2; bpy.context.view_layer.update(); export.scene(p_)
    near(nodes_by_name(gltf_json(p_))['chair']['translation'][0], 2, 1e-4, 'the second export replaced the first')
    put(os.path.join(d, 'again.bin'), 'changed by hand')
    raises(lambda: export.scene(p_), 'would write over again.bin'); expect(read(os.path.join(d, 'again.bin')) == 'changed by hand', 'a file changed since the export was written over')


@case('a move that fails half way puts the files of before back')
def _():
    d = folder('kmove'); o = box('crate'); p = os.path.join(d, 'a.gltf'); export.scene(p)
    before = {f: open(os.path.join(d, f), 'rb').read() for f in ('a.gltf', 'a.bin')}; o.scale = (2, 2, 2)
    real = os.replace; seen = []
    def failing(a, b):
        if os.path.basename(b) == 'a.gltf' and os.sep + 'new' + os.sep in a: raise OSError('the disk is full')
        if os.path.basename(b) in ('a.bin', 'a.gltf') and os.sep + 'new' + os.sep in a: seen.append(os.path.basename(b))
        return real(a, b)
    os.replace = failing
    try: raises(lambda: export.scene(p), 'disk is full', OSError)
    finally: os.replace = real
    expect(seen == ['a.bin'], f'the target is moved last, after what it names: {seen}')
    expect({f: open(os.path.join(d, f), 'rb').read() for f in before} == before, 'the files of before are not as they were')


@case('a bake writes over no picture that a person made or a material reads, and over its own from last time')
def _():
    d = folder('k107'); o = box('crate'); o.data.uv_layers.new(name='UVMap'); m = o.active_material; nt, p, _o = surface(m)
    for i, loop in enumerate(o.data.uv_layers[0].data): loop.uv = ((i % 4) in (1, 2), (i % 4) in (2, 3))
    os.makedirs(os.path.join(d, 'tex')); shutil.copyfile(checks('src').filepath_raw, os.path.join(d, 'tex', 'crate_color.png'))
    t = image_node(m, bpy.data.images.load(os.path.join(d, 'tex', 'crate_color.png'))); h = nt.nodes.new('ShaderNodeHueSaturation'); h.inputs['Hue'].default_value = .8
    nt.links.new(t.outputs['Color'], h.inputs['Color']); nt.links.new(h.outputs['Color'], p.inputs['Base Color'])
    was = open(os.path.join(d, 'tex', 'crate_color.png'), 'rb').read()
    r = export.scene(os.path.join(d, 'crate.glb'), bake=os.path.join(d, 'tex'), size=128)
    expect(open(os.path.join(d, 'tex', 'crate_color.png'), 'rb').read() == was, 'the picture the material reads was written over'); named(r['notes'], 'crate_2')
    expect(os.path.isfile(os.path.join(d, 'tex', 'crate_2_color.png')), 'the bake has no picture under the other name')
    again = export.scene(os.path.join(d, 'crate.glb'), bake=os.path.join(d, 'tex'), size=128)
    pngs = sorted(os.listdir(os.path.join(d, 'tex'))); expect(not any('crate_3' in x for x in pngs), f'its own pictures of last time are not used again: {pngs}')
    expect(not musts(again['notes']), f'{musts(again["notes"])}')


# ------------------------------------------------------------------ cut-outs and looks
@case('a leaf card made with a transparent shader arrives cut out, whichever way round the two are')
def _():
    for name, kw, mode in (('l.glb', {}, 'BLEND'), ('half.glb', dict(plain=.5), 'BLEND'), ('back.glb', dict(plain=.25, backwards=True), 'BLEND')):
        bpy.ops.wm.read_factory_settings(use_empty=True); card(material=leaf(**kw)); camera()
        before = snapshot(); r = export.scene(out(name)); expect(snapshot() == before, 'the scene was changed')
        m = gltf_json(out(name))['materials'][0]
        expect(m.get('alphaMode') == mode and m['name'] == 'leafm', f'{name}: {m}')
        if 'plain' in kw: near(m['pbrMetallicRoughness'].get('baseColorFactor', [1] * 4)[3], .5 if name == 'half.glb' else .75, 1e-3, f'{name}: how much of it is left')
        expect(not musts(r['notes']), f'{name}: {musts(r["notes"])}')


def _mult(nt, a, b):
    x = nt.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs[0].default_value = 1
    for i, v in ((6, a), (7, b)):
        if isinstance(v, tuple): x.inputs[i].default_value = v
        else: nt.links.new(v, x.inputs[i])
    return x.outputs[2]


def _setups():
    """(name, a function that spoils a plain material in one way that no file holds)."""
    def two(m, nt, p): nt.links.new(_mult(nt, image_node(m, checks('a')).outputs['Color'], image_node(m, checks('b', 16, 8)).outputs['Color']), p.inputs['Base Color'])
    def channel(m, nt, p):
        s = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(image_node(m, checks('c')).outputs['Color'], s.inputs[0]); nt.links.new(s.outputs[0], p.inputs['Base Color'])
    def double(m, nt, p): nt.links.new(_mult(nt, image_node(m, checks('d')).outputs['Color'], (2, 2, 2, 1)), p.inputs['Base Color'])
    def mapped(m, nt, p):
        t = image_node(m, checks('e')); where = nt.nodes.new('ShaderNodeTexCoord').outputs['UV']
        for scale in (2, 3):
            mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale, scale, 1); nt.links.new(where, mp.inputs['Vector']); where = mp.outputs[0]
        nt.links.new(where, t.inputs['Vector']); nt.links.new(t.outputs['Color'], p.inputs['Base Color'])
    def clipped(m, nt, p):
        t = image_node(m, checks('f')); t.extension = 'CLIP'; mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (2.5, 2.5, 1)
        nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['UV'], mp.inputs['Vector']); nt.links.new(mp.outputs[0], t.inputs['Vector']); nt.links.new(t.outputs['Color'], p.inputs['Base Color'])
    def attribute(m, nt, p):
        a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'heat'; nt.links.new(a.outputs['Color'], p.inputs['Emission Color']); p.inputs['Emission Strength'].default_value = 1
    def normalmode(m, nt, p):
        t = image_node(m, checks('g')); t.image.colorspace_settings.name = 'Non-Color'; n = nt.nodes.new('ShaderNodeNormalMap'); n.space = 'OBJECT'
        nt.links.new(t.outputs['Color'], n.inputs['Color']); nt.links.new(n.outputs[0], p.inputs['Normal'])
    def mapping_normal(m, nt, p):
        t = image_node(m, checks('h')); mp = nt.nodes.new('ShaderNodeMapping'); mp.vector_type = 'NORMAL'
        nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['UV'], mp.inputs['Vector']); nt.links.new(mp.outputs[0], t.inputs['Vector']); nt.links.new(t.outputs['Color'], p.inputs['Base Color'])
    return dict(two=two, channel=channel, double=double, mapped=mapped, clipped=clipped, attribute=attribute, normalmode=normalmode, mapping_normal=mapping_normal)


@case('set-ups that only look like what a file holds are seen in the file and named: two pictures, a channel, times two, two mappings, and more', slow=True)
def _():
    for name, spoil in _setups().items():
        bpy.ops.wm.read_factory_settings(use_empty=True); m = paint('m ' + name); o = card(material=m)
        layer = o.data.color_attributes.new('heat', 'FLOAT_COLOR', 'POINT')
        for i, d in enumerate(layer.data): d.color = (i % 2, .2, 0, 1)
        nt, p, _o = surface(m); spoil(m, nt, p)
        r = export.scene(out(name + '.glb'))
        expect(any('m ' + name in n for n in musts(r['notes'])), f'{name}: nothing says the material arrives otherwise: {r["notes"]}')


@case('a node that is not followed and shows little side by side is still said, as a note')
def _():
    m = paint('m'); nt, p, _o = surface(m); x = nt.nodes.new('ShaderNodeMath'); x.operation = 'ROUND'
    nt.links.new(image_node(m, checks('r')).outputs['Color'], x.inputs[0]); nt.links.new(x.outputs[0], p.inputs['Metallic']); card(material=m)
    r = export.scene(out('rounded.glb')); named(r['notes'], 'm:', 'Math', 'no file')


@case('sound materials are not called lost: muted nodes, a mix that does nothing, noise behind a weight of nothing, plain pictures and colours', slow=True)
def _():
    def muted(m, nt, p):
        h = nt.nodes.new('ShaderNodeHueSaturation'); t = image_node(m, checks('i')); nt.links.new(t.outputs['Color'], h.inputs['Color']); nt.links.new(h.outputs[0], p.inputs['Base Color']); h.mute = True
    def neutral(m, nt, p):
        h = nt.nodes.new('ShaderNodeHueSaturation'); nt.links.new(image_node(m, checks('j')).outputs['Color'], h.inputs['Color']); nt.links.new(h.outputs[0], p.inputs['Base Color'])
    def unused(m, nt, p): nt.links.new(nt.nodes.new('ShaderNodeTexNoise').outputs[0], p.inputs['Coat Roughness'])
    def nothing(m, nt, p):
        x = nt.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.inputs[0].default_value = 0; nt.links.new(image_node(m, checks('k')).outputs['Color'], x.inputs[6]); nt.links.new(x.outputs[2], p.inputs['Base Color'])
    def sheen(m, nt, p): p.inputs['Sheen Weight'].default_value = .1
    def plain(m, nt, p): p.inputs['Metallic'].default_value = 1; p.inputs['Emission Strength'].default_value = 2; p.inputs['Emission Color'].default_value = (.1, .3, .9, 1)
    for spoil in (muted, neutral, unused, nothing, sheen, plain):
        name = spoil.__name__; bpy.ops.wm.read_factory_settings(use_empty=True); m = paint('m ' + name); card(material=m); box('crate', at=(3, 0, 0)); camera()
        nt, p, _o = surface(m); spoil(m, nt, p)
        r = export.scene(out(name + '.glb')); expect(not musts(r['notes']), f'{name}: {musts(r["notes"])}'); quiet(r['notes'], 'not compared')


@case('a pattern that modifiers stretch otherwise after a bake than in the render is named', slow=True)
def _():
    o = box('wall', 2, 2, .5); m = o.active_material; nt, p, _o = surface(m)
    c = nt.nodes.new('ShaderNodeTexChecker'); c.inputs['Scale'].default_value = 4; nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Generated'], c.inputs['Vector']); nt.links.new(c.outputs[0], p.inputs['Base Color'])
    a = o.modifiers.new('a', 'ARRAY'); a.count = 3
    r = export.scene(out('arr.glb'), bake=folder('k110'), size=256)
    expect(any('wall paint' in n and 'still does not look' in n for n in musts(r['notes'])), f'{r["notes"]}')


@case('the second output node that counts is the one the sheen is cured on, and plain values with no place in a file are named')
def _():
    m = paint('cloth'); nt, p, o = surface(m); q = nt.nodes.new('ShaderNodeBsdfPrincipled'); q.inputs['Sheen Weight'].default_value = .1; q.inputs['Sheen Tint'].default_value = (1, 1, 1, 1)
    other = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(q.outputs[0], other.inputs['Surface']); other.is_active_output = True
    box('crate', material=m)
    export.scene(out('cloth.glb')); tint = gltf_json(out('cloth.glb'))['materials'][0]['extensions']['KHR_materials_sheen']['sheenColorFactor']
    near(max(tint), .1, .01, 'the sheen in the file')
    q.inputs['Subsurface Weight'].default_value = 1; q.inputs['Thin Film Thickness'].default_value = 400
    r = export.scene(out('cloth.glb')); named(r['notes'], 'cloth', 'Subsurface Weight', 'Thin Film', severity='should fix')


@case('what is left out of the picture without an object to show for it is named: a background scene, a material override, a holdout collection')
def _():
    box('crate'); sc = bpy.context.scene; sc.background_set = bpy.data.scenes.new('far'); bpy.context.view_layer.material_override = paint('clay')
    c = bpy.data.collections.new('ghosts'); sc.collection.children.link(c); c.objects.link(box('ghost', linked=False)); bpy.context.view_layer.layer_collection.children['ghosts'].holdout = True
    r = export.scene(out('left.glb'))
    named(r['notes'], 'background scene far', severity='must fix'); named(r['notes'], 'clay', 'Override', severity='must fix'); named(r['notes'], 'ghosts', 'Holdout', severity='should fix')


# ------------------------------------------------------------------ shape keys
def lid(name='lid'):
    o = box(name); o.shape_key_add(name='Basis'); k = o.shape_key_add(name='open'); k.data[4].co.z += 1; return o


def shapes_in(path):
    """{shape key name: how far its points move, at most} of the file opened again."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    (bpy.ops.import_scene.fbx if path.endswith('.fbx') else bpy.ops.import_scene.gltf)(filepath=path)
    found = {}
    for o in bpy.context.scene.objects:
        keys = o.type == 'MESH' and o.data.shape_keys
        if not keys: continue
        base = keys.key_blocks[0]
        for k in keys.key_blocks[1:]:
            far = max((o.matrix_world.to_3x3() @ (a.co - b.co)).length for a, b in zip(k.data, base.data)); found[k.name] = round(max(far, found.get(k.name, 0)), 2)
    return found


@case('shape keys arrive in FBX and glTF, with their names and how far they move, beside modifiers, a rig, keys and custom normals')
def _():
    for name, target in (('lid.fbx', 'unreal'), ('lidu.fbx', 'unity'), ('lid.glb', 'web')):
        bpy.ops.wm.read_factory_settings(use_empty=True); o = lid(); before = snapshot()
        r = export.scene(out(name), target=target); expect(snapshot() == before, 'the scene was changed'); expect(not musts(r['notes']), f'{name}: {musts(r["notes"])}')
        expect(r['shape_keys'] == 1, f'{name}: {r["shape_keys"]} shape keys read'); got = shapes_in(out(name)); expect(got == {'open': 1.0}, f'{name}: {got}')
    bpy.ops.wm.read_factory_settings(use_empty=True); o = lid(); rig = link(bpy.data.objects.new('rig', bpy.data.armatures.new('rig'))); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT'); b = rig.data.edit_bones.new('b'); b.head, b.tail = (0, 0, 0), (0, 0, 1); bpy.ops.object.mode_set(mode='OBJECT')
    o.parent = rig; o.modifiers.new('a', 'ARMATURE').object = rig; o.vertex_groups.new(name='b').add(range(8), 1, 'REPLACE')
    o.data.normals_split_custom_set([(0, 0, 1)] * len(o.data.loops)); k = o.data.shape_keys.key_blocks['open']; k.value = 0; k.keyframe_insert('value', frame=1); k.value = 1; k.keyframe_insert('value', frame=10)
    mesh_name = o.data.name
    r = export.scene(out('rigged.fbx')); expect(o.data.name == mesh_name and len(o.data.polygons) == 6, 'the mesh of the scene was left cut or renamed')
    expect(r['triangles'] == 12 and shapes_in(out('rigged.fbx')) == {'open': 1.0}, f'{r["triangles"]} triangles, {r["notes"]}')
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=out('rigged.fbx'))
    got = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
    expect(all((got.matrix_world.to_3x3() @ n.vector).normalized().z > .999 for n in got.data.corner_normals), 'the custom normals are not kept through the cut into triangles')


@case('a shape key that is not in the file is a must fix')
def _():
    lid(); export.scene(out('lost.glb'))
    r = export.report(out('lost.glb'), shapes=2); named(r['notes'], '2 shape keys', '1 are in the file', severity='must fix')


# ------------------------------------------------------------------ lamps and cameras, in world terms
def lit(path):
    """[(type, position, direction it looks, strength at a point one metre off)] of the lamps of a .glb, and the cameras' (position, direction, size)."""
    doc = gltf_json(path); lamps, eyes = [], []
    def walk(i, M):
        n = doc['nodes'][i]; q = n.get('rotation', [0, 0, 0, 1])
        from mathutils import Quaternion
        M = M @ Matrix.LocRotScale(Vector(n.get('translation', [0, 0, 0])), Quaternion((q[3], q[0], q[1], q[2])), Vector(n.get('scale', [1, 1, 1])))
        at = M.translation; look = -M.to_3x3().col[2].normalized()
        here = (round(at.x, 3), round(-at.z, 3), round(at.y, 3)); way = (round(look.x, 3), round(-look.z, 3), round(look.y, 3))     # the file is Y up
        e = n.get('extensions', {}).get('KHR_lights_punctual')
        if e:
            l = doc['extensions']['KHR_lights_punctual']['lights'][e['light']]; v = l.get('intensity', 1)
            lamps.append((l['type'], here, way, v if l['type'] == 'directional' else v))
        if 'camera' in n: eyes.append((here, way, doc['cameras'][n['camera']]))
        for c in n.get('children', []): walk(c, M)
    for i in doc['scenes'][0]['nodes']: walk(i, Matrix())
    return lamps, eyes


@case('lamps and cameras in a scene set to centimetres or feet arrive as strong, as far and as wide as the scene renders them')
def _():
    for unit in (.01, .3048, 1.0):
        bpy.ops.wm.read_factory_settings(use_empty=True); bpy.context.scene.unit_settings.scale_length = unit
        box('floor', 6 / unit, 6 / unit, .1 / unit); lamp('bulb', 'POINT', 100 / unit ** 2, (0, 0, 1 / unit), shadow_soft_size=.1 / unit); lamp('sun', 'SUN', 2, (1 / unit, 0, 2 / unit))
        cam = camera((0, -6 / unit, 2 / unit)); cam.data.type = 'ORTHO'; cam.data.ortho_scale = 3 / unit; cam.data.clip_start, cam.data.clip_end = .1 / unit, 100 / unit
        name = f'u{int(unit * 100)}.glb'; export.scene(out(name)); lamps, eyes = lit(out(name))
        by = {l[0]: l for l in lamps}
        near(by['point'][3], 100 * 683 / (4 * math.pi), 1, f'{unit}: the bulb, which 100 W a metre off makes'); near(by['directional'][3], 2 * 683, 1, f'{unit}: the sun')
        near(by['point'][1][2], 1, .001, f'{unit}: how high the bulb hangs')
        c = eyes[0][2]['orthographic']; near(c['xmag'] * 2, 3, .01, f'{unit}: how wide the camera sees'); near(c['znear'], .1, 1e-3, f'{unit}: near'); near(c['zfar'], 100, .1, f'{unit}: far')


@case('a mirrored, scaled or parented lamp and camera look where they look in the scene')
def _():
    def aimed(o): M = o.matrix_world.to_3x3(); return tuple(round(x, 3) for x in (M @ Vector((0, 0, -1))).normalized())
    holder = link(bpy.data.objects.new('holder', None)); holder.scale = (-2, 2, 2); holder.rotation_euler.z = .6
    a = lamp('spot', 'SPOT', 50, (0, 0, 3)); a.scale = (-1, 1, 1); a.rotation_euler = (.3, .2, 0)
    b = lamp('sun', 'SUN', 1, (1, 0, 3)); b.parent = holder; b.rotation_euler.x = .8
    cam = camera(); cam.scale = (1, -1, 1); box('crate'); col = bpy.data.collections.new('lit'); c = lamp('in', 'SPOT', 10, (0, 0, 2)); col.objects.link(c); bpy.context.scene.collection.objects.unlink(c)
    e = link(bpy.data.objects.new('e', None)); e.instance_type = 'COLLECTION'; e.instance_collection = col; e.scale = (1, 1, -1); e.location.x = 4
    bpy.context.view_layer.update()
    want = {'spot': aimed(a), 'sun': aimed(b), 'camera': aimed(cam)}
    dg = bpy.context.evaluated_depsgraph_get()
    want['in'] = next(tuple(round(x, 3) for x in (i.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()) for i in dg.object_instances if i.is_instance and i.object.type == 'LIGHT')
    r = export.scene(out('mirror.glb')); named(r['notes'], 'cam', 'mirrored', severity='should fix')
    lamps, eyes = lit(out('mirror.glb'))
    for key, way in want.items():
        got = [x[1] for x in eyes] if key == 'camera' else [x[2] for x in lamps]
        expect(any(max(abs(p - q) for p, q in zip(way, g)) < .003 for g in got), f'{key} looks along {way} in the scene; in the file: {got}')


@case('a point or spot lamp that does not normalise its power is written, as strong as it renders')
def _():
    for kind, radius in (('POINT', .25), ('SPOT', 0.0)):
        bpy.ops.wm.read_factory_settings(use_empty=True); box('crate'); l = lamp('l', kind, 100, shadow_soft_size=radius)
        if not hasattr(l.data, 'normalize'): return
        l.data.normalize = False; export.scene(out('nn.glb')); v = lit(out('nn.glb'))[0][0][3]
        near(v, 100 * (4 * math.pi * radius ** 2 if radius else 4) * 683 / (4 * math.pi), 2, f'{kind} of radius {radius}')


@case('a lamp that moves keeps its name in the file')
def _():
    box('crate'); l = lamp('L', 'POINT', 10); l.keyframe_insert('location', frame=1); l.location.x = 2; l.keyframe_insert('location', frame=20)
    export.scene(out('ml.glb')); names = [x['name'] for x in gltf_json(out('ml.glb'))['extensions']['KHR_lights_punctual']['lights']]
    expect(names == ['L'] and l.data.name == 'L', f'{names}, and the lamp of the scene is {l.data.name}')


# ------------------------------------------------------------------ what the render uses, and movement
@case('particles shown in part, curves and metaballs coarse in the viewport, and an instancer the render hides go out as the render has them')
def _():
    field = mesh('field', [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)], material=paint('soil'))
    blade = mesh('blade', [(0, 0, 0), (.1, 0, 0), (0, 0, .2)], [(0, 1, 2)], material=paint('green', (.1, .5, .1)), linked=False)
    ps = field.modifiers.new('p', 'PARTICLE_SYSTEM').particle_system.settings; ps.count, ps.render_type, ps.instance_object, ps.frame_start, ps.frame_end = 40, 'OBJECT', blade, 1, 1; ps.physics_type = 'NO'; ps.display_percentage = 10
    r = export.scene(out('p.glb')); expect(r['triangles'] == 2 + 40, f'{r["triangles"]} triangles, 40 blades and the field'); expect(ps.display_percentage == 10, 'the setting was not put back')
    field.show_instancer_for_render = False
    r = export.scene(out('p2.glb')); expect(r['triangles'] == 40, f'{r["triangles"]} triangles: the field itself is not rendered')
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.curve.primitive_bezier_circle_add(); c = bpy.context.object.data; c.bevel_depth = .1; c.resolution_u, c.render_resolution_u = 2, 24
    bpy.ops.object.metaball_add(location=(5, 0, 0)); b = bpy.context.object.data; b.resolution, b.render_resolution = .8, .1
    r = export.scene(out('c.glb')); expect(r['triangles'] > 4000, f'{r["triangles"]} triangles: the viewport\'s few'); expect((c.resolution_u, round(b.resolution, 2)) == (2, .8), 'the settings were not put back')


@case('movement with no clip is named: falling particles, a curve grown by a driver, a driver on anything, and a camera zoom')
def _():
    field = mesh('field', [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)])
    blade = mesh('blade', [(0, 0, 0), (.1, 0, 0), (0, 0, .2)], [(0, 1, 2)], linked=False)
    ps = field.modifiers.new('p', 'PARTICLE_SYSTEM').particle_system.settings; ps.count, ps.render_type, ps.instance_object, ps.frame_start, ps.frame_end, ps.lifetime = 12, 'OBJECT', blade, 1, 1, 200
    bpy.context.scene.frame_set(40)
    r = export.scene(out('fall.glb')); named(r['notes'], 'field', 'changes over the frames', severity='must fix')
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.curve.primitive_bezier_curve_add(); o = bpy.context.object; o.name = 'vine'; o.data.bevel_depth = .1
    d = o.data.driver_add('bevel_factor_end').driver; d.expression = 'frame / 250'
    r = export.scene(out('vine.glb')); named(r['notes'], 'vine', 'changes over the frames', severity='must fix'); named(r['notes'], 'vine', 'driver', severity='should fix')
    bpy.ops.wm.read_factory_settings(use_empty=True); box('crate'); cam = camera(); cam.data.lens = 35; cam.data.keyframe_insert('lens', frame=1); cam.data.lens = 85; cam.data.keyframe_insert('lens', frame=20)
    r = export.scene(out('zoom.glb')); named(r['notes'], 'camera', 'lens', severity='should fix')


@case('changes that are not keyed yet are still there after an export: a lamp, a colour, a lens, a property, and the frame and its part')
def _():
    o = box('crate'); l = lamp('l', 'POINT', 100); cam = camera(); m = o.active_material; rough = m.node_tree.nodes['Principled BSDF'].inputs['Roughness']
    o['tag'] = 1.0
    for f, v in ((1, .2), (20, .4)):
        l.data.energy = 100 * f; l.data.keyframe_insert('energy', frame=f); rough.default_value = v; rough.keyframe_insert('default_value', frame=f)
        cam.data.lens = 30 + f; cam.data.keyframe_insert('lens', frame=f); o['tag'] = float(f); o.keyframe_insert('["tag"]', frame=f); o.location.x = f; o.keyframe_insert('location', frame=f)
    bpy.context.scene.frame_set(7, subframe=.25)
    l.data.energy = 777; rough.default_value = .9; cam.data.lens = 55; o['tag'] = 42.0; o.location.x = 5
    export.scene(out('unkeyed.glb'))
    got = (l.data.energy, round(rough.default_value, 3), cam.data.lens, o['tag'], o.location.x, bpy.context.scene.frame_current, round(bpy.context.scene.frame_subframe, 3))
    expect(got == (777, .9, 55, 42.0, 5, 7, .25), f'{got}')


@case('an object keyed once, on one frame, is not a fault')
def _():
    o = box('crate'); o.keyframe_insert('location', frame=1)
    for name in ('one.glb', 'one.fbx'):
        r = export.scene(out(name)); expect(not musts(r['notes']), f'{name}: {musts(r["notes"])}')


# ------------------------------------------------------------------ files
@case('empty bytes in the middle of an FBX or USD are a finding, not a crash or silence')
def _():
    box('crate')
    for name in ('z.fbx', 'z.usda'):
        export.scene(out(name)); data = open(out(name), 'rb').read(); at = len(data) // 2
        with open(out(name), 'wb') as f: f.write(data[:at] + bytes(64) + data[at + 64:])
        named(export.report(out(name))['notes'], name, severity='must fix')


@case('a folder that an interrupted export left beside the target is named')
def _():
    d = folder('k118'); box('crate'); os.makedirs(os.path.join(d, '.export-abc', 'old'))
    r = export.scene(os.path.join(d, 'a.glb')); named(r['notes'], '.export-abc', 'interrupted', severity='should fix')


# ------------------------------------------------------------------ what the node list says, where nothing is compared by looking
@case('without the comparison the node list names what it does not follow, and follows what it should')
def _():
    def build(wire):
        bpy.ops.wm.read_factory_settings(use_empty=True); m = paint('m'); nt, p, o = surface(m); wire(m, nt, p, o); card(material=m)
        return export._lost_nodes(m)
    def tex(m, nt, **k):
        t = image_node(m, checks('n'))
        for a, v in k.items(): setattr(t, a, v)
        return t.outputs['Color']
    def mapped(m, nt, p, o):
        t = image_node(m, checks('n')); mp = nt.nodes.new('ShaderNodeMapping'); nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['UV'], mp.inputs['Vector'])
        nt.links.new(nt.nodes.new('ShaderNodeValue').outputs[0], mp.inputs['Scale']); nt.links.new(mp.outputs[0], t.inputs['Vector']); nt.links.new(t.outputs['Color'], p.inputs['Base Color'])
    def strength(m, nt, p, o):
        n = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tex(m, nt), n.inputs['Color']); nt.links.new(nt.nodes.new('ShaderNodeValue').outputs[0], n.inputs['Strength']); nt.links.new(n.outputs[0], p.inputs['Normal'])
    def factor(m, nt, p, o):
        x = _mult(nt, tex(m, nt), (1, 0, 0, 1)); nt.links.new(nt.nodes.new('ShaderNodeValue').outputs[0], x.node.inputs[0]); nt.links.new(x, p.inputs['Base Color'])
    def displaced(m, nt, p, o): d = nt.nodes.new('ShaderNodeDisplacement'); nt.links.new(d.outputs[0], o.inputs['Displacement'])
    def instance(m, nt, p, o): a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_type = 'INSTANCER'; nt.links.new(a.outputs['Color'], p.inputs['Base Color'])
    def power(m, nt, p, o): x = nt.nodes.new('ShaderNodeMath'); x.operation = 'POWER'; nt.links.new(x.outputs[0], p.inputs['Roughness'])
    def box_projected(m, nt, p, o): nt.links.new(tex(m, nt, projection='BOX'), p.inputs['Base Color'])
    def grouped(m, nt, p, o):
        g = bpy.data.node_groups.new('g', 'ShaderNodeTree'); g.interface.new_socket('c', in_out='INPUT', socket_type='NodeSocketColor'); g.interface.new_socket('c', in_out='OUTPUT', socket_type='NodeSocketColor')
        a, b = g.nodes.new('NodeGroupInput'), g.nodes.new('NodeGroupOutput'); g.links.new(a.outputs[0], b.inputs[0]); n = nt.nodes.new('ShaderNodeGroup'); n.node_tree = g
        nt.links.new(nt.nodes.new('ShaderNodeTexNoise').outputs['Color'], n.inputs[0]); nt.links.new(n.outputs[0], p.inputs['Base Color'])
    def second(m, nt, p, o):
        q = nt.nodes.new('ShaderNodeBsdfPrincipled'); other = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(q.outputs[0], other.inputs['Surface'])
        nt.links.new(nt.nodes.new('ShaderNodeTexNoise').outputs[0], q.inputs['Roughness']); other.is_active_output = True
    for wire, word in ((mapped, 'Mapping'), (strength, 'Normal Map'), (factor, 'Mix'), (displaced, 'Displacement'), (instance, 'Attribute'), (power, 'Math'), (box_projected, 'box projection'), (grouped, 'Noise'), (second, 'Noise')):
        got = build(wire); expect(any(word in x for x in got), f'{word}: {got}')
    def muted(m, nt, p, o):
        nt.links.new(nt.nodes.new('ShaderNodeTexNoise').outputs[0], p.inputs['Roughness']); p.inputs['Roughness'].links[0].is_muted = True
    expect(build(muted) == [], 'a muted wire is not a node on the way')
    def moved(m, nt, p, o):
        t = image_node(m, checks('n')); mp = nt.nodes.new('ShaderNodeMapping'); nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['UV'], mp.inputs['Vector'])
        nt.links.new(mp.outputs[0], t.inputs['Vector']); nt.links.new(t.outputs['Color'], p.inputs['Base Color'])
    expect(build(moved) == [], f'a picture moved by a Mapping node is carried: {build(moved)}')


@case('movement between the first and the last frame, and at the frame that is set, is found')
def _():
    for at in (127, 77):
        bpy.ops.wm.read_factory_settings(use_empty=True); box('crate'); o = box('blink', at=(3, 0, 0))
        d = o.driver_add('location', 2).driver; d.expression = f'2 if abs(frame - {at}) < 4 else 0'
        bpy.context.scene.frame_set(77 if at == 77 else 1)
        r = export.scene(out(f'blink{at}.glb')); named(r['notes'], 'blink', 'changes over the frames', severity='must fix')


@case('the pose and the shape keys that were set by hand are as they were, though the frames were looked through')
def _():
    o = lid(); rig = link(bpy.data.objects.new('rig', bpy.data.armatures.new('rig'))); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT'); b = rig.data.edit_bones.new('b'); b.head, b.tail = (0, 0, 0), (0, 0, 1); bpy.ops.object.mode_set(mode='OBJECT')
    bone = rig.pose.bones['b']; bone.rotation_mode = 'XYZ'
    for f, v in ((1, 0), (20, 1)):
        bone.location.x = v; bone.keyframe_insert('location', frame=f); k = o.data.shape_keys.key_blocks['open']; k.value = v; k.keyframe_insert('value', frame=f)
    bpy.context.scene.frame_set(5); bone.location.x = 7; k.value = .33
    export.scene(out('posed.glb')); got = (round(bone.location.x, 3), round(k.value, 3)); expect(got == (7, .33), f'{got}')


@case('what is hidden from the render inside nested instances stays out, and copies of two sizes do not share a mesh')
def _():
    inner = bpy.data.collections.new('inner'); a = box('shown', linked=False); b = box('unshown', linked=False); b.hide_render = True; inner.objects.link(a); inner.objects.link(b)
    outer = bpy.data.collections.new('outer'); e = bpy.data.objects.new('within', None); e.instance_type, e.instance_collection = 'COLLECTION', inner; outer.objects.link(e)
    top = link(bpy.data.objects.new('top', None)); top.instance_type, top.instance_collection = 'COLLECTION', outer
    r = export.scene(out('nest.glb')); expect(r['triangles'] == 12, f'{r["triangles"]} triangles, 12 are rendered')
    top.scale = (1, 1, 2)
    two = link(bpy.data.objects.new('two', None)); two.instance_type, two.instance_collection = 'COLLECTION', outer; two.location.x = 8; two.scale = (3, 3, 6)
    r = export.scene(out('nest2.glb')); expect(not musts(r['notes']), f'{musts(r["notes"])}'); near(r['size'][2], 6, 1e-3, 'the larger copy')


@case('a baked mesh shows its bake through the UV map a render uses, and a shared one that reads its place is named')
def _():
    o = box('a', material=paint('m', (.8, .8, .8))); m = o.active_material; nt, p, _o = surface(m)
    info = nt.nodes.new('ShaderNodeObjectInfo'); ramp = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(info.outputs['Random'], ramp.inputs[0]); nt.links.new(ramp.outputs[0], p.inputs['Base Color'])
    b = link(bpy.data.objects.new('b', o.data)); b.location.x = 2
    r = export.scene(out('shared.glb'), bake=folder('kshare'), size=32); named(r['notes'], 'share one mesh', severity='should fix')
    doc = gltf_json(out('shared.glb')); used = doc['materials'][0]['pbrMetallicRoughness']['baseColorTexture']
    expect(used.get('texCoord', 0) == 0, f'the bake is on the second UV map: {used}')


@case('faults of a file and a scene that have a note: a view past its buffer, wired lamp nodes, a camera shift upwards, glass in FBX')
def _():
    box('crate'); export.scene(out('v.gltf'), check=False); doc = gltf_json(out('v.gltf')); doc['bufferViews'][-1]['byteLength'] += 4096
    with open(out('v.gltf'), 'w') as f: json.dump(doc, f)
    named(export.report(out('v.gltf'))['notes'], 'past the end', severity='must fix')
    l = lamp('l', 'POINT', 10); l.data.use_nodes = True; nt = l.data.node_tree; e = nt.nodes.get('Emission') or nt.nodes.new('ShaderNodeEmission')
    out_ = nt.nodes.get('Light Output') or nt.nodes.new('ShaderNodeOutputLight'); nt.links.new(e.outputs[0], out_.inputs['Surface']); nt.links.new(nt.nodes.new('ShaderNodeValue').outputs[0], e.inputs['Strength'])
    cam = camera(); cam.data.shift_y = .2; g = paint('glass'); surface(g)[1].inputs['Transmission Weight'].default_value = 1; box('pane', at=(3, 0, 0), material=g)
    r = export.scene(out('g.fbx')); named(r['notes'], 'lamp l', 'nodes', severity='must fix'); named(r['notes'], 'shift', severity='must fix'); named(r['notes'], 'glass', 'FBX', severity='should fix')


@case('a thing that moves and scatters others is named: its copies are not written')
def _():
    o = box('cart'); o.keyframe_insert('location', frame=1); o.location.x = 3; o.keyframe_insert('location', frame=20)
    box('load', .2, .2, .2).parent = o; o.instance_type = 'VERTS'
    r = export.scene(out('cart.glb')); named(r['notes'], 'cart', 'those copies are not written', severity='must fix')


main()
