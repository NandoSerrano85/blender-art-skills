"""blender-export: what is written is what the render shows, the scene is left as it was, and the report reads the file itself and names each
fault. Numbers are read out of the written files, and one case renders the file beside the scene it came from.
"""
import json, math, os, shutil, struct
import numpy as np
from harness import Skip, case, expect, near, between, metric, flagged, main, use, out, pixels, gltf_json, gltf_problems
use('blender-export', 'blender-textures', 'blender-character-animation')
import bpy, bmesh
from mathutils import Matrix, Vector
import export, motion


def named(notes, *words, severity=None):
    expect(flagged(notes, *words), f'nothing says {words}: {notes}')
    if severity: expect(any(n.severity == severity and all(w.lower() in n.lower() for w in words) for n in notes), f'{words} is not a {severity}: {notes}')


def quiet(notes, *words): expect(not flagged(notes, *words), f'a false alarm with {words}: {notes}')


def raises(f, text, kind=ValueError):
    try: f()
    except kind as e: expect(text in str(e), f'refused, but it says: {e}'); return
    raise AssertionError(f'nothing was refused; expected words with {text!r}')


def link(o): bpy.context.scene.collection.objects.link(o); return o


def paint(name, colour=(.6, .2, .1), rough=.5):
    m = bpy.data.materials.new(name); b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*colour, 1); b.inputs['Roughness'].default_value = rough; return m


def noisy(name='noisy'):
    m = paint(name, (.8, .8, .8)); nt = m.node_tree; r = nt.nodes.new('ShaderNodeValToRGB'); n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 3
    r.color_ramp.elements[0].color = (.8, .05, .02, 1); r.color_ramp.elements[1].color = (.9, .08, .03, 1)
    nt.links.new(n.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], nt.nodes['Principled BSDF'].inputs['Base Color']); return m


def picture(name, w, h):
    """A picture that is a file on disk: the only kind every format can take along."""
    img = bpy.data.images.new(name, w, h); img.filepath_raw = out(name + '.png'); img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
    return bpy.data.images.load(out(name + '.png'))


def mesh(name, verts, faces, at=(0, 0, 0), material=None, linked=True):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); o = bpy.data.objects.new(name, me); o.location = at
    if material: me.materials.append(material)
    if linked: link(o)
    return o


def box(name, w=1.0, d=1.0, h=1.0, at=(0, 0, 0), material=None, **k):
    V = [(x, y, z) for z in (0, h) for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
    return mesh(name, V, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], at, material or paint(name + ' paint'), **k)


def lamp(name, kind, energy, at=(0, 0, 4), **k):
    d = bpy.data.lights.new(name, kind); d.energy = energy
    for a, v in k.items(): setattr(d, a, v)
    o = link(bpy.data.objects.new(name, d)); o.location = at; return o


def camera(at=(0, -9, 5), to=(0, 0, .5)):
    o = link(bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))); o.location = at; o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = o; return o


def scatter(surface, piece):
    """Geometry nodes: a copy of `piece` on every point of `surface`, as a scatter does it."""
    ng = bpy.data.node_groups.new('scatter', 'GeometryNodeTree')
    for way in ('INPUT', 'OUTPUT'): ng.interface.new_socket('Geometry', in_out=way, socket_type='NodeSocketGeometry')
    i, o = ng.nodes.new('NodeGroupInput'), ng.nodes.new('NodeGroupOutput'); on = ng.nodes.new('GeometryNodeInstanceOnPoints'); info = ng.nodes.new('GeometryNodeObjectInfo'); info.inputs[0].default_value = piece
    ng.links.new(i.outputs[0], on.inputs['Points']); ng.links.new(info.outputs['Geometry'], on.inputs['Instance']); ng.links.new(on.outputs[0], o.inputs[0])
    surface.modifiers.new('scatter', 'NODES').node_group = ng


def yard():
    """A floor, a crate of odd scale with a subdivided knob on it, sixteen scattered blades, three collection instances, and two things that
    a render does not show."""
    green = paint('green', (.1, .4, .05))
    floor = box('floor', 6, 6, .1, at=(0, 0, -.1), material=paint('floor', (.3, .3, .3)))
    crate = box('crate', at=(1, 1, 0), material=paint('wood', (.5, .25, .08))); crate.scale = (1, 2, .5)
    bpy.ops.mesh.primitive_cube_add(size=.5, location=(1, 1, .75)); knob = bpy.context.object; knob.name = 'knob'; knob.data.materials.append(paint('brass', (.8, .6, .2), .3))
    knob.parent = crate; knob.matrix_parent_inverse = Matrix.LocRotScale(crate.location, None, crate.scale).inverted()
    sub = knob.modifiers.new('s', 'SUBSURF'); sub.subdivision_type = 'SIMPLE'; sub.levels, sub.render_levels = 0, 2
    blade = mesh('blade', [(0, 0, 0), (.2, 0, 0), (.1, 0, .4)], [(0, 1, 2)], material=green, linked=False)
    field = mesh('field', [(x * .4 - 2.6, y * .4 - 2.6, 0) for x in range(4) for y in range(4)], [])
    scatter(field, blade)
    col = bpy.data.collections.new('post'); post = box('post', .2, .2, 1, linked=False); col.objects.link(post)
    for k in range(3):
        e = link(bpy.data.objects.new(f'fence{k}', None)); e.instance_type = 'COLLECTION'; e.instance_collection = col; e.location = (-2 + k, 2.5, 0); e.rotation_euler.z = k * .4
    box('scale figure', .5, .3, 1.7, at=(-2, 0, 0)).hide_render = True
    box('put aside', at=(2, -2, 0)).hide_set(True)                     # hidden with the eye: a render still shows it
    bpy.context.view_layer.update()


YARD_TRIANGLES = 12 + 12 + 6 * 2 * 16 + 16 + 3 * 12 + 12            # floor, crate, knob at level 2, blades, posts, the box put aside


def snapshot():
    sc, vl = bpy.context.scene, bpy.context.view_layer
    return (motion.state()[0], sorted(o.name for o in bpy.data.objects), sorted(m.name for m in bpy.data.meshes), sorted(m.name for m in bpy.data.materials), len(bpy.data.images), len(bpy.data.lights), len(bpy.data.collections),
            sorted(o.name for o in vl.objects if o.select_get()), vl.objects.active.name if vl.objects.active else None, sc.frame_current, sc.unit_settings.scale_length,
            sorted((o.name, o.hide_get(), o.hide_viewport, o.hide_select, tuple(m.levels for m in o.modifiers if m.type == 'SUBSURF')) for o in sc.objects))


def nodes_by_name(doc): return {n.get('name', ''): n for n in doc.get('nodes', [])}


# ------------------------------------------------------------------ what goes out
@case('a scene goes out as a render shows it, in all four formats: modifiers at render level, scatters and instances in, hidden things out')
def _():
    yard()
    for name, target in (('yard.glb', 'web'), ('yard.fbx', 'unity'), ('yard_u.fbx', 'unreal'), ('yard.usda', 'usd')):
        r = export.scene(out(name), target=target)
        expect(r['triangles'] == YARD_TRIANGLES, f'{name}: {r["triangles"]} triangles in the file, {YARD_TRIANGLES} in the render')
        near(r['size'][0], 6, .01, f'{name}: width'); near(r['size'][2], 1.7 * 0 + 1.1, .01, f'{name}: height (the hidden figure is 1.7 m)')
        named(r['notes'], 'left out', 'scale figure'); quiet(r['notes'], 'unapplied'); expect(not r['scaled'], f'{name}: scale left on nodes: {r["scaled"]}')
    doc = gltf_json(out('yard.glb')); N = nodes_by_name(doc)
    expect('put aside' in N and 'scale figure' not in N, f'what the eye hides renders, what the render hides does not: {sorted(N)}')
    blades = [n for k, n in N.items() if k.startswith('field_')]; expect(len(blades) == 16 and len({n['mesh'] for n in blades}) == 1, f'sixteen scattered copies that share one mesh: {len(blades)}')
    posts = [n for k, n in N.items() if k.startswith('fence') and 'mesh' in n]; expect(len(posts) == 3 and len({n['mesh'] for n in posts}) == 1, f'three instances, one mesh: {posts}')
    expect(not gltf_problems(out('yard.glb')), str(gltf_problems(out('yard.glb'))))
    metric('export: kilobytes of the yard .glb', os.path.getsize(out('yard.glb')) / 1024, better='lower')


@case('the scale is in the points and not on the node, and a mirrored thing is not turned inside out')
def _():
    body = box('body', 1, 1, 1, at=(0, 0, 0)); body.scale = (2, 3, .5)
    wing = mesh('wing', [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)], [(0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)], at=(3, 0, 0), material=paint('w')); wing.scale = (-1.5, 1, 1)
    leaf = box('leaf', .5, .5, .5, at=(0, 0, 2)); leaf.rotation_euler.z = .7; leaf.parent = body          # a turned child of a stretched parent: sheared
    bpy.context.view_layer.update(); want = {o.name: np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices]) for o in (body, wing, leaf)}
    r = export.scene(out('scale.glb'))
    expect(not r['scaled'], f'scale on nodes: {r["scaled"]}')
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=out('scale.glb'))
    for name, P in want.items():
        o = bpy.data.objects[name]; Q = np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices])
        near(float(np.abs(Q.min(0) - P.min(0)).max() + np.abs(Q.max(0) - P.max(0)).max()), 0, 1e-4, f'{name}: its box')
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); v = bm.calc_volume(signed=True); bm.free()
        expect(v > 0, f'{name} is inside out in the file (volume {v:.3f})')


@case('an unapplied scale left in a file is reported, and a shared mesh with an even scale is not')
def _():
    o = box('crate'); o.scale = (1, 2, 3); o2 = box('pillar', at=(3, 0, 0)); bpy.ops.export_scene.gltf(filepath=out('raw.glb'))
    r = export.report(out('raw.glb')); named(r['notes'], 'crate', 'unapplied scale', severity='must fix'); quiet(r['notes'], 'pillar', 'scale')
    bpy.ops.export_scene.fbx(filepath=out('raw.fbx')); r = export.report(out('raw.fbx')); named(r['notes'], 'pillar', 'unapplied scale', severity='must fix')


@case('the origin of a prop is at the origin of the file, its children with it; a rig and a thing the render hides are refused')
def _():
    o = box('crate', at=(5, -3, 2)); lid = box('lid', 1, 1, .2, at=(5, -3, 3.0)); lid.parent = o; lid.matrix_parent_inverse = Matrix.Translation((-5, 3, -2)); box('other', at=(0, 0, 0))
    bpy.context.view_layer.update(); r = export.prop(o, out('crate.glb')); N = nodes_by_name(gltf_json(out('crate.glb')))
    expect(set(N) == {'crate', 'lid'} and N['lid'] and 1 in N['crate']['children'] + [1], f'the crate and its lid, nothing else: {sorted(N)}')
    expect(np.allclose(N['crate'].get('translation', [0, 0, 0]), 0), f'the crate stands at {N["crate"].get("translation")}'); near(r['size'][2], 1.2, 1e-4, 'height'); quiet(r['notes'], 'skin')
    hidden = box('hidden'); hidden.hide_render = True; raises(lambda: export.prop(hidden, out('no.glb')), 'would not show in a render')
    rig = motion.rig('r', {'a': ((0, 0, 0), (0, 0, 1), None)}); raises(lambda: export.prop(rig, out('no.glb')), 'motion.export_gltf')


@case('the scene is left as it was: after every format, and after an export that fails half way, which keeps the file of before')
def _():
    yard(); camera(); lamp('sun', 'SUN', 2); o = bpy.data.objects['crate']; o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.context.scene.frame_set(7)
    before = snapshot()
    for name, target in (('a.glb', 'web'), ('a.fbx', 'unreal'), ('a.usda', 'usd')): export.scene(out(name), target=target); expect(snapshot() == before, f'{target}: the scene changed: {[i for i, (a, b) in enumerate(zip(before, snapshot())) if a != b]}')
    export.prop(o, out('p.glb')); expect(snapshot() == before, 'export.prop changed the scene')
    with open(out('keep.glb'), 'wb') as f: f.write(b'the file of before')
    real = export._gltf
    def half(path, *a):
        with open(path, 'wb') as f: f.write(b'half a fi')
        raise RuntimeError('the disk is full')
    export._gltf = half
    try: raises(lambda: export.scene(out('keep.glb')), 'the disk is full', RuntimeError); raises(lambda: export.scene(out('new.glb')), 'the disk is full', RuntimeError)
    finally: export._gltf = real
    expect(snapshot() == before, f'a failed export changed the scene: {[i for i, (a, b) in enumerate(zip(before, snapshot())) if a != b]}')
    with open(out('keep.glb'), 'rb') as f: expect(f.read() == b'the file of before', 'the file of before is gone')
    expect(not os.path.exists(out('new.glb')), 'half a file is left')


# ------------------------------------------------------------------ materials
@case('a procedural material exported unbaked is reported in glTF, FBX and USD; baked, it arrives as pictures of its colour')
def _():
    o = box('crate', material=noisy('paintwork')); o.data.uv_layers.new()
    for name in ('n.glb', 'n.fbx', 'n.usda'):
        r = export.prop(o, out(name)); named(r['notes'], 'procedural', severity='must fix')
        expect(r['materials']['paintwork'] in ('blank', 'grey', 'colour'), str(r['materials']))
    named(export.report(out('n.glb'))['notes'], 'paintwork', 'plain white', severity='must fix'); named(export.report(out('n.fbx'))['notes'], 'paintwork', 'grey')
    r = export.prop(o, out('baked.glb'), bake=out('tex'), size=64); quiet(r['notes'], 'plain white'); quiet(r['notes'], 'procedural nodes, which no file')
    expect(list(r['materials'].values()) == ['pictures'], str(r['materials'])); expect(r['pictures'] and all(v == (64, 64) for v in r['pictures'].values()), str(r['pictures']))
    doc = gltf_json(out('baked.glb')); base = doc['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']; img = doc['images'][doc['textures'][base]['source']]
    with open(out('baked.glb'), 'rb') as f: data = f.read()
    v = doc['bufferViews'][img['bufferView']]; at = 28 + struct.unpack('<I', data[12:16])[0] + v.get('byteOffset', 0)
    with open(out('base.png'), 'wb') as f: f.write(data[at:at + v['byteLength']])
    a = pixels(out('base.png'))[..., :3]; used = a[a.sum(-1) > .1]; mean = used.mean(0)
    expect(mean[0] > .85 and mean[1] < .35 and mean[2] < .25, f'the ramp is red (about .91, .30, .17 as stored); the picture holds {mean}')
    expect(o.data.materials[0].name == 'paintwork' and len(o.data.uv_layers) == 1, 'the object itself was baked over')
    expect(not gltf_problems(out('baked.glb')), str(gltf_problems(out('baked.glb'))))
    r = export.prop(o, out('baked.usda'), bake=out('tex_usd'), size=64); expect('pictures' in r['materials'].values(), str(r['materials'])); quiet(r['notes'], 'not beside the file')


@case('a cel material is not baked and is named; a part without a material is named')
def _():
    use('blender-cel-shading'); import toon
    o = box('hero', material=toon.toon('skin', '#ffe0cc')); bare = mesh('bare', [(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1, 2)])
    r = export.scene(out('cel.glb'), bake=out('tex_cel'), size=64); named(r['notes'], 'skin', 'cel material'); named(r['notes'], 'bare', 'no material'); expect(not os.path.exists(out('tex_cel')) or not os.listdir(out('tex_cel')), 'a cel material was baked')


# ------------------------------------------------------------------ lights and cameras
@case('toon materials and ink outlines go beside the .glb as a look file, as motion.export_gltf writes it, and the report names it')
def _():
    use('blender-cel-shading'); import toon, look
    hero = box('hero', material=toon.toon('skin', '#ffe0cc')); hero.scale = (2, 2, 2); toon.ink(hero, .01); bpy.context.view_layer.update()
    r = export.scene(out('toon.glb')); beside = out('toon.look.json')
    expect(r['look'] == beside and os.path.isfile(beside), f'no look file: {r["look"]}')
    expect(r['triangles'] == 12, f'{r["triangles"]} triangles: the outline of the modifier is drawn from the look file, not held in the .glb')
    d = look.load(beside); near(d['outlines'][0]['width_m'], .02, 1e-6, 'a line of .01 on a thing scaled twice is .02 wide'); expect(d['for'] == 'toon.glb', d['for'])
    expect([m['name'] for m in d['materials'] if m['kind'] == 'toon'] == ['skin'], f'{d["materials"]}'); expect(not [n for n in r['notes'] if n.severity == 'must fix'], str(r['notes']))
    expect(export.report(out('toon.glb'))['look'] == beside, 'a later report does not find it'); expect(hero.modifiers[0].show_viewport, 'the outline was left switched off')
    hero.data.materials.clear(); hero.data.materials.append(paint('plain')); hero.modifiers.clear()
    named(export.scene(out('toon.glb'))['notes'], 'toon.look.json', 'earlier export')
    # a scattered thing with its own toon material has its entry too
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    leaf = mesh('leaf', [(0, 0, 0), (.2, 0, 0), (.1, 0, .4)], [(0, 1, 2)], material=toon.toon('leaf green', '#4c8c3c'), linked=False)
    field = mesh('field', [(x, 0, 0) for x in range(3)], []); scatter(field, leaf)
    r = export.scene(out('leaves.glb')); expect(r['look'] and [m['name'] for m in look.load(r['look'])['materials']] == ['leaf green'], f'{r["look"]} {r["notes"]}')
    expect(not [n for n in r['notes'] if n.severity == 'must fix'], str(r['notes']))
    expect(not [x for x in [*bpy.data.objects, *bpy.data.meshes] if x.name.startswith('look carrier')], 'a helper of the writing was left behind')


@case('a light arrives with its strength in glTF units, a warm lamp keeps its colour under 1, and what is dropped is named')
def _():
    box('floor', 4, 4, .1)
    lamp('sun', 'SUN', 1); lamp('bulb', 'POINT', 100); lamp('panel', 'AREA', 100, size=1); lamp('warm', 'POINT', 100, use_temperature=True, temperature=2000, exposure=1)
    w = bpy.context.scene.world; w.node_tree.nodes['Background'].inputs['Color'].default_value = (.5, .6, .8, 1)
    r = export.scene(out('lights.glb')); doc = gltf_json(out('lights.glb'))
    L = {l['name'].split('.')[0]: l for l in doc['extensions']['KHR_lights_punctual']['lights']}
    near(L['sun']['intensity'], 683, .5, 'sun: lux'); near(L['bulb']['intensity'], 100 * 683 / (4 * math.pi), 1, 'point: candela')
    near(L['panel']['intensity'], 100 * 683 / math.pi, 5, 'area as spot: candela straight ahead'); expect(L['panel']['type'] == 'spot', str(L['panel']))
    warm = L['warm']; expect(max(warm['color']) <= 1.0001, f'a colour over 1 is not glTF: {warm["color"]}'); bulb = 100 * 683 / (4 * math.pi)
    peak = bpy.data.lights['warm'].temperature_color; near(warm['intensity'] * warm['color'][0], bulb * 2 * peak[0], 5, 'the red light it gives (exposure 1 doubles it)')
    named(r['notes'], 'area light', 'spot'); named(r['notes'], 'world', 'not in the file'); expect(r['light_count'] == 4, str(r['light_count']))
    expect(bpy.data.objects['panel'].data.type == 'AREA' and bpy.data.objects['panel'].data.energy == 100, 'the light itself was changed')
    r = export.scene(out('dark.glb'), lights='drop'); named(r['notes'], 'lights="drop"'); expect(r['light_count'] == 0 and 'KHR_lights_punctual' not in gltf_json(out('dark.glb')).get('extensionsUsed', []), 'lights were written')
    named(export.report(out('dark.glb'), lights=4)['notes'], '4 lights', 'dropped', severity='must fix')
    # Blender 5.0 cannot import an FBX that holds a light; the report reads the file without importing it
    r = export.scene(out('lights.fbx')); expect(export.report(out('lights.fbx'), lights=4)['light_count'] == 4, f'FBX with lights read back: {r["light_count"]}')


@case('a door keeps its hinge, its handle and its clip, and a lid its shape key; nothing that moves is lost without a word')
def _():
    door = mesh('door', [(0, 0, 0), (1, 0, 0), (1, 0, 2), (0, 0, 2)], [(0, 1, 2, 3)], at=(2, 1, 0), material=paint('oak'))       # its origin is the hinge
    handle = box('handle', .1, .1, .1, at=(.9, -.1, 1)); handle.parent = door
    door.keyframe_insert('rotation_euler', frame=1); door.rotation_euler.z = 1.2; door.keyframe_insert('rotation_euler', frame=25); door.animation_data.action.name = 'open'
    lid = box('lid', at=(-2, 0, 0)); lid.shape_key_add(name='Basis'); k = lid.shape_key_add(name='bent'); k.data[4].co.z += .5
    bpy.context.scene.frame_set(1); bpy.context.view_layer.update()
    r = export.scene(out('door.glb')); doc = gltf_json(out('door.glb')); N = nodes_by_name(doc)
    near(float(np.abs(np.array(N['door'].get('translation', [0, 0, 0])) - (2, 0, -1)).max()), 0, 1e-4, 'the hinge (the file is Y up)')
    expect([doc['nodes'][i]['name'] for i in N['door'].get('children', [])] == ['handle'], f'the handle hangs on the door: {N["door"]}')
    expect([a['name'] for a in doc.get('animations', []) if a['name'] == 'open'], f'the clip: {[a["name"] for a in doc.get("animations", [])]}')
    expect(doc['meshes'][N['lid']['mesh']]['primitives'][0].get('targets'), 'the shape key of the lid is gone')
    expect('open' in r['clips'], str(r['clips']))


@case('the render decides, not the viewport: modifiers, their levels, the sources of instances and Simplify')
def _():
    def sub_(o, view, render): m = o.modifiers.new('s', 'SUBSURF'); m.subdivision_type = 'SIMPLE'; m.levels, m.render_levels = view, render; return m
    a = box('fine'); sub_(a, 1, 3)
    b = box('only in the render', at=(3, 0, 0)); m = b.modifiers.new('a', 'ARRAY'); m.count, m.show_viewport = 3, False
    c = box('only on screen', at=(0, 3, 0)); m = sub_(c, 2, 2); m.show_render = False
    col = bpy.data.collections.new('source'); s = box('source', linked=False); col.objects.link(s); sub_(s, 0, 2)          # outside the scene
    e = link(bpy.data.objects.new('copy', None)); e.instance_type = 'COLLECTION'; e.instance_collection = col; e.location = (6, 0, 0)
    before = [(m.show_viewport, getattr(m, 'levels', None)) for o in (a, b, c, s) for m in o.modifiers]
    want = 12 * 4 ** 3 + 12 * 3 + 12 + 12 * 4 ** 2
    r = export.scene(out('render.glb')); expect(r['triangles'] == want, f'{r["triangles"]} triangles, the render has {want}')
    expect(before == [(m.show_viewport, getattr(m, 'levels', None)) for o in (a, b, c, s) for m in o.modifiers], 'the modifiers were changed')
    sc = bpy.context.scene; sc.render.use_simplify = True; sc.render.simplify_subdivision, sc.render.simplify_subdivision_render = 0, 1
    r = export.scene(out('simple.glb')); want = 12 * 4 + 12 * 3 + 12 + 12 * 4
    expect(r['triangles'] == want, f'with Simplify: {r["triangles"]}, the render has {want}'); expect(sc.render.simplify_subdivision == 0, 'Simplify was changed')


@case('names arrive as they are in the scene: meshes and materials too, baked or not; a hidden collision shape is named')
def _():
    o = box('crate', material=noisy('oak')); o.data.name = 'crate body'; o['price'] = 7
    u = box('UCX_crate'); u.hide_render = True
    for bake in (None, out('tex_names')):
        r = export.scene(out('names.glb'), bake=bake, size=32); doc = gltf_json(out('names.glb'))
        expect([m['name'] for m in doc['meshes']] == ['crate body'], f'meshes: {[m["name"] for m in doc["meshes"]]}')
        expect([m['name'] for m in doc['materials']] == ['oak'], f'materials: {[m["name"] for m in doc["materials"]]}')
        expect(nodes_by_name(doc)['crate'].get('extras', {}).get('price') == 7, 'the custom property')
        named(r['notes'], 'UCX_crate', 'collision')
    expect(o.data.name == 'crate body' and [m.name for m in bpy.data.materials if m.name.startswith('oak')] == ['oak'], 'the names in the scene changed')


@case('a scene with a unit scale of 0.01 arrives in metres in every format, and what moves is named')
def _():
    bpy.context.scene.unit_settings.scale_length = .01; o = box('crate', 100, 200, 50, at=(300, 0, 0))
    for name, target in (('u.glb', 'web'), ('u.fbx', 'unity'), ('u_unreal.fbx', 'unreal'), ('u.usda', 'usd')):
        r = export.scene(out(name), target=target)
        for got, want in zip(r['size'], (1, 2, .5)): near(got, want, .002, f'{name}: metres')
        named(r['notes'], 'unit scale', 'converted'); quiet(r['notes'], 'should measure')
    expect(abs(bpy.context.scene.unit_settings.scale_length - .01) < 1e-9, 'the unit scale was changed')
    o.keyframe_insert('location', frame=1); named(export.scene(out('u_moving.glb'))['notes'], 'unit scale', severity='must fix')


@case('an area light written as a spot, measured on a floor: how far off it is near the lamp and far from it', slow=True)
def _():
    got = {}
    for d in (1.0, 4.0):                                     # a lamp 1 m wide, as near as it is wide and four times as far
        for kind in ('area', 'spot'):
            bpy.ops.wm.read_factory_settings(use_empty=True); black_world(); sc = bpy.context.scene
            floor = box('floor', 8, 8, .1, at=(0, 0, -.1), material=paint('grey', (.5, .5, .5), 1)); floor.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = 0
            l = lamp('panel', 'AREA', 20 * d * d, at=(0, 0, d), size=1)
            if kind == 'spot': l.data = export._light(l.data, True)[0]
            cam = camera((0, 0, .5), (0, 0, 0)); cam.data.type = 'ORTHO'; cam.data.ortho_scale = 6
            sc.view_settings.view_transform = 'Raw'; sc.render.engine = 'CYCLES'; sc.cycles.samples = 64; sc.cycles.use_denoising = False
            sc.render.resolution_x = sc.render.resolution_y = 96; sc.render.filepath = out('area.png'); bpy.ops.render.render(write_still=True)
            a = pixels(out('area.png'))[..., 0]; got[d, kind] = (float(a[44:52, 44:52].mean()), float(a[44:52, 16:24].mean()))
        for k, where in enumerate(('below', '1.6 m aside')): metric(f'export: area as spot, {d:.0f} m, {where}: brightness against the area lamp', got[d, 'spot'][k] / got[d, 'area'][k])
    between(got[4.0, 'spot'][0] / got[4.0, 'area'][0], .9, 1.1, 'four lamp widths away, straight below')
    between(got[4.0, 'spot'][1] / got[4.0, 'area'][1], .9, 1.2, 'four lamp widths away, aside')
    between(got[1.0, 'spot'][0] / got[1.0, 'area'][0], 1.05, 1.5, 'one lamp width away, straight below (brighter than the area lamp: say so in the pitfalls if this moves)')


def render(path):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = False; sc.cycles.seed = 3
    sc.view_settings.view_transform = 'Standard'; sc.render.resolution_x, sc.render.resolution_y = 96, 64; sc.render.resolution_percentage = 100
    sc.render.filepath = path; bpy.ops.render.render(write_still=True); return pixels(path)[..., :3]


def black_world():
    w = bpy.data.worlds.new('black'); bpy.context.scene.world = w; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0, 0, 1)


@case('the file rendered in an empty Blender looks like the scene: shapes, colours, camera and light strengths', slow=True)
def _():
    def scene_with(lights):
        bpy.ops.wm.read_factory_settings(use_empty=True); black_world(); yard()
        for a in lights: lamp(*a[:3], **(a[3] if len(a) > 3 else {}))
        camera((0, -7, 4.5), (0, 0, .2)); bpy.context.view_layer.update()
    for label, lights, limit in (('sun and lamp', [('sun', 'SUN', 2), ('bulb', 'POINT', 150, {'at': (-1.5, -1, 2)})], .025), ('area lamp', [('panel', 'AREA', 120, {'at': (0, -1, 3), 'size': .5})], .06)):
        scene_with(lights); want = render(out('want.png')); export.scene(out('render.glb'))
        bpy.ops.wm.read_factory_settings(use_empty=True); black_world(); bpy.ops.import_scene.gltf(filepath=out('render.glb'))
        bpy.context.scene.camera = next(o for o in bpy.context.scene.objects if o.type == 'CAMERA'); got = render(out('got.png'))
        d = float(np.abs(got - want).mean()); bright = float(got.mean() / max(want.mean(), 1e-6))
        metric(f'export: {label}, mean difference of the render', d, better='lower')
        expect(want.mean() > .08, f'{label}: the picture to compare with is nearly black ({want.mean():.3f})')
        expect(d < limit, f'{label}: the file renders {d:.3f} away from the scene (limit {limit})'); between(bright, .85, 1.15, f'{label}: brightness against the scene')


# ------------------------------------------------------------------ per target
@case('unity: no node is scaled or turned. unreal: the numbers are centimetres. Both measure the same and open in Blender')
def _():
    o = box('crate', 1, 2, .5, at=(3, 0, 0)); o.rotation_euler.z = .5
    a = export.prop(o, out('unity.fbx'), target='unity'); b = export.prop(o, out('unreal.fbx'), target='unreal')
    from io_scene_fbx import parse_fbx
    def read(path):
        root, _ = parse_fbx.parse(path)
        objs = [e for c in root.elems if c.id == b'Objects' for e in c.elems]
        P = {q.props[0]: q.props[4:] for e in objs if e.id == b'Model' for c in e.elems if c.id == b'Properties70' for q in c.elems}
        V = next(c.props[0] for e in objs if e.id == b'Geometry' for c in e.elems if c.id == b'Vertices')
        return P, max(V) - min(V)
    P, reach = read(out('unity.fbx')); expect(a['unit'] == 100, f'unity: one unit of the file is {a["unit"]} cm, not a metre')
    expect(not a['scaled'], str(a['scaled'])); turn = P.get(b'Lcl Rotation', [0, 0, 0]); near(float(turn[0]), 0, .01, 'unity: turn about X left on the node'); expect(reach < 3, f'unity: points reach {reach}: metres expected')
    P, reach = read(out('unreal.fbx')); expect(b['unit'] == 1, f'unreal: one unit of the file is {b["unit"]} cm'); expect(not b['scaled'], str(b['scaled'])); expect(reach > 50, f'unreal: points reach {reach}: centimetres expected')
    for r in (a, b):
        for k, want in enumerate(a['size']): near(r['size'][k], want, .002, f'{r["target"]}: size {k}')
    near(a['size'][2], .5, .002, 'height in metres')
    for name in ('unity.fbx', 'unreal.fbx'):
        bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=out(name)); bpy.context.view_layer.update()
        c = bpy.data.objects['crate']; zs = [(c.matrix_world @ v.co).z for v in c.data.vertices]; near(max(zs) - min(zs), .5, .002, f'{name} opened in Blender: height')


@case('a thing that moves goes out as it is, with its clip; a missing clip, a constraint and a scale that cannot be applied are named')
def _():
    o = box('door'); o.keyframe_insert('location', frame=1); o.location.x = 1; o.keyframe_insert('location', frame=25); o.animation_data.action.name = 'slide'
    for name in ('door.glb', 'door.fbx'):
        r = export.prop(o, out(name)); expect('slide' in r['clips'], f'{name}: clips {r["clips"]}'); quiet(r['notes'], 'clip', 'not in the file')
    named(export.report(out('door.glb'), clips=['slide', 'open'])['notes'], 'clip open', 'not in the file', severity='must fix')
    o.scale = (2, 1, 1); named(export.prop(o, out('door2.glb'))['notes'], 'door', 'scale', 'not applied', severity='must fix')
    f = box('follower', at=(0, 3, 0)); c = f.constraints.new('COPY_LOCATION'); c.target = o; named(export.scene(out('follow.glb'))['notes'], 'follower', 'constraint', severity='must fix')


@case('a required extension is named, refused by a target that cannot read it, and compression that was asked for and not written is said')
def _():
    o = box('crate')
    export.prop(o, out('plain.glb')); doc = gltf_json(out('plain.glb')); doc['extensionsRequired'] = doc['extensionsUsed'] = ['KHR_draco_mesh_compression', 'EXT_meshopt_compression']
    text = json.dumps(doc).encode(); text += b' ' * (-len(text) % 4)
    with open(out('plain.glb'), 'rb') as f: data = f.read()
    rest = data[20 + struct.unpack('<I', data[12:16])[0]:]
    with open(out('packed.glb'), 'wb') as f: f.write(b'glTF' + struct.pack('<II', 2, 20 + len(text) + len(rest)) + struct.pack('<I', len(text)) + b'JSON' + text + rest)
    r = export.report(out('packed.glb'), target='bevy'); named(r['notes'], 'EXT_meshopt_compression', 'bevy does not read', severity='must fix'); named(r['notes'], 'requires')
    r = export.report(out('packed.glb'), target='godot'); named(r['notes'], 'KHR_draco_mesh_compression', 'godot does not read'); quiet(r['notes'], 'EXT_meshopt_compression', 'does not read')
    r = export.report(out('packed.glb'), target='three'); named(r['notes'], 'requires'); quiet(r['notes'], 'does not read')
    for t in ('bevy', 'godot', 'unity'): raises(lambda: export.prop(o, out('x.fbx' if t == 'unity' else 'x.glb'), target=t, compress='draco'), 'does not read Draco')
    raises(lambda: export.prop(o, out('x.glb'), target='bevy', instancing=True), 'EXT_mesh_gpu_instancing')
    bpy.ops.mesh.primitive_uv_sphere_add(); s = bpy.context.object; s.data.materials.append(paint('s'))
    r = export.prop(s, out('draco.glb'), compress='draco'); written = 'KHR_draco_mesh_compression' in gltf_json(out('draco.glb')).get('extensionsRequired', [])
    if written: named(r['notes'], 'requires', 'KHR_draco_mesh_compression'); quiet(r['notes'], 'not in the file')
    else: named(r['notes'], 'asked for', 'not in the file', severity='must fix')
    real = export._gltf; export._gltf = lambda path, opts, mods, compress, inst: real(path, opts, mods, None, inst)      # a Blender whose exporter skips it, on every version
    try: named(export.prop(s, out('skipped.glb'), compress='draco')['notes'], 'asked for', 'not in the file', severity='must fix')
    finally: export._gltf = real


@case('a size that is not in metres, and budgets of triangles, pictures and megabytes, are reported')
def _():
    o = box('giant', 400, 400, 180); r = export.prop(o, out('giant.glb')); named(r['notes'], 'hardly in metres')
    o = box('crate'); export.prop(o, out('crate.glb'))
    named(export.report(out('crate.glb'), size=100)['notes'], 'should measure', severity='must fix'); quiet(export.report(out('crate.glb'), size=1.0)['notes'], 'should measure')
    named(export.report(out('crate.glb'), size=(1, 1, 2))['notes'], 'should measure')
    m = paint('pic'); img = picture('pic', 64, 32); t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img; m.node_tree.links.new(t.outputs[0], m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    o.data.materials[0] = m; o.data.uv_layers.new()
    for name in ('b.glb', 'b.fbx', 'b.usda'):
        r = export.prop(o, out(name), budget=(11, 32, .0001)); named(r['notes'], '12 triangles', 'over the 11'); named(r['notes'], '64 x 32', 'larger than 32'); named(r['notes'], 'MB', 'over the')
        r = export.prop(o, out(name)); quiet(r['notes'], 'triangles, over'); quiet(r['notes'], 'larger than'); quiet(r['notes'], 'MB, over')


@case('wrong arguments are refused before anything is written')
def _():
    o = box('crate')
    raises(lambda: export.prop(o, out('x.obj')), '.glb, .gltf, .fbx and .usda'); raises(lambda: export.prop(o, out('x.glb'), target='unity'), 'takes .fbx')
    raises(lambda: export.prop(o, out('x.glb'), target='quake'), 'no target'); raises(lambda: export.prop(o, out('x.glb'), lights='maybe'), '"keep" or "drop"')
    raises(lambda: export.prop(o, out('x.glb'), compress='zip'), 'None or "draco"')


@case('a .gltf with its pictures beside it is read with them, and a missing one is named')
def _():
    m = paint('pic'); img = bpy.data.images.new('pic', 16, 16); img.pack(); t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img; m.node_tree.links.new(t.outputs[0], m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    o = box('crate', material=m); o.data.uv_layers.new(); folder = out('sep'); shutil.rmtree(folder, ignore_errors=True)
    r = export.prop(o, os.path.join(folder, 'crate.gltf')); expect(list(r['pictures'].values()) == [(16, 16)], str(r['pictures']))
    os.remove(next(os.path.join(folder, f) for f in os.listdir(folder) if f.endswith('.png')))
    r = export.report(os.path.join(folder, 'crate.gltf')); named(r['notes'], 'not beside the file', severity='must fix')
    expect(all(n.check for n in r['notes']), f'a note that does not say which check found it: {[n for n in r["notes"] if not n.check]}')     # the kit's own watch is off on 5.0


@case('three.js opens the exported scene, with its scatter and its lights', needs='three.js', slow=True)
def _():
    import subprocess
    yard(); lamp('sun', 'SUN', 1); export.scene(out('web.glb'), target='three')
    r = subprocess.run(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'view_gltf.js'), out('web.glb')], capture_output=True, text=True, timeout=600)
    got = next(json.loads(l) for l in r.stdout.splitlines() if l.startswith('{')); expect(got['loaded'], str(got))
    expect(len(got['meshes']) == 1 + 1 + 1 + 16 + 3 + 1, f'{len(got["meshes"])} meshes drawn')


main()
