"""blender-export, the hard cases: trees of parents, normals, instances, movement, baking, what cannot be carried, and files that are cut off.
Positions and normals are measured on the file opened again, against Blender's evaluated scene.
"""
SECONDS = 250
import json, math, os, struct
import numpy as np
from harness import case, expect, near, main, out, gltf_json, gltf_problems
from export_kit import named, quiet, link, paint, noisy, picture, mesh, box, lamp, camera, scatter, snapshot, nodes_by_name
import bpy, bmesh
from mathutils import Matrix, Vector
import export, look


def corners():
    """{object name: (positions, normals) of every corner, in the world} of what the evaluated scene holds."""
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); found = {}
    for inst in dg.object_instances:
        o = inst.object
        if o.type != 'MESH' or not o.data.polygons: continue
        M = np.array(inst.matrix_world); me = o.data; T = np.linalg.inv(M[:3, :3]).T
        P = np.array([M[:3, :3] @ np.array(me.vertices[l.vertex_index].co) + M[:3, 3] for l in me.loops])
        N = np.array([T @ np.array(n.vector) for n in me.corner_normals]); N /= np.linalg.norm(N, axis=1)[:, None]
        found.setdefault(inst.object.original.name, []).append((P, N))
    return {k: (np.concatenate([p for p, _ in v]), np.concatenate([n for _, n in v])) for k, v in found.items()}


def opened(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if path.endswith('.fbx'): bpy.ops.import_scene.fbx(filepath=path)
    elif path.endswith('.usda'): bpy.ops.wm.usd_import(filepath=path)
    else: bpy.ops.import_scene.gltf(filepath=path)
    return corners()


def same(want, got, what, metres=1e-3, degrees=1.0):
    """Every corner of the scene has one in the file at the same place with the same normal. Objects are matched by their place, not their name."""
    P = np.concatenate([p for p, _ in got.values()]); N = np.concatenate([n for _, n in got.values()])
    for name, (p, n) in want.items():
        d = np.linalg.norm(p[:, None] - P[None], axis=2); far = d.min(1).max()
        expect(far < metres, f'{what}: {name} is {far:.3f} m from where the scene has it')
        worst = max(np.degrees(np.arccos(np.clip((N[d[i] < metres] @ n[i]).max(), -1, 1))) for i in range(len(p)))
        expect(worst < degrees, f'{what}: a normal of {name} is {worst:.1f} degrees off')


def pictures(path):
    """{material name: the pixels of its base colour picture} of a .glb."""
    with open(path, 'rb') as f: data = f.read()
    n = struct.unpack('<I', data[12:16])[0]; doc = json.loads(data[20:20 + n]); blob = data[28 + n:]; found = {}
    for m in doc.get('materials', []):
        t = m.get('pbrMetallicRoughness', {}).get('baseColorTexture')
        if t is None: continue
        im = doc['images'][doc['textures'][t['index']]['source']]; v = doc['bufferViews'][im['bufferView']]
        q = out('read_back.png')
        with open(q, 'wb') as f: f.write(blob[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])
        img = bpy.data.images.load(q); a = np.empty(len(img.pixels), np.float32); img.pixels.foreach_get(a)
        found[m['name']] = a.reshape(img.size[1], img.size[0], 4); bpy.data.images.remove(img)
    return found


def musts(notes): return [n for n in notes if n.severity == 'must fix']


def wedge(name, material=None, parent=None, at=(0, 0, 0), turn=(0, 0, 0), scale=(1, 1, 1)):
    """A lopsided solid, so that a wrong turn or mirroring cannot look right."""
    o = mesh(name, [(0, 0, 0), (1, 0, 0), (0, .6, 0), (0, 0, .3)], [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)], material=material or paint(name + ' paint'))
    o.parent = parent; o.location = at; o.rotation_euler = turn; o.scale = scale; return o


# ------------------------------------------------------------------ where things stand
@case('a tree four levels deep with turned, mirrored and uneven parents arrives in place, with its normals, in every format')
def _():
    def make():
        a = wedge('a', at=(1, 2, 0), turn=(.3, .2, .7), scale=(2, 1, 1)); b = wedge('b', parent=a, at=(.5, 1, 1), turn=(0, .5, 1), scale=(-1, 1, 1))
        c = wedge('c', parent=b, at=(0, 1.5, 1), turn=(.4, 0, 0), scale=(1, 3, .5)); wedge('d', parent=c, at=(1, 0, 1), turn=(0, 0, 1.2))
    for name, target in (('t.glb', 'web'), ('t.fbx', 'unity'), ('tu.fbx', 'unreal'), ('t.usda', 'usd')):
        bpy.ops.wm.read_factory_settings(use_empty=True); make(); want = corners()
        r = export.scene(out(name), target=target); expect(not musts(r['notes']), f'{name}: {musts(r["notes"])}')
        if name == 't.fbx': named(r['notes'], 'deeper than two levels')
        same(want, opened(out(name)), name)


@case('custom normals arrive as the render has them: bevelled and weighted, uneven and mirrored, and normals all turned up')
def _():
    def make():
        for k, scale in enumerate(((1, 1, 1), (3, 1, .5), (-1, 1, 1))):
            o = box(f'box{k}', at=(k * 5, 0, 0)); o.scale = scale; o.modifiers.new('b', 'BEVEL').width = .1; o.modifiers.new('n', 'WEIGHTED_NORMAL')
            for p in o.data.polygons: p.use_smooth = True
        ball = box('up', at=(0, 5, 0)); ball.scale = (-1, 1, 1)
        for p in ball.data.polygons: p.use_smooth = True
        ball.data.normals_split_custom_set([(0, 0, 1)] * len(ball.data.loops))
    for name, target in (('n.glb', 'web'), ('n.fbx', 'unity'), ('nu.fbx', 'unreal')):
        bpy.ops.wm.read_factory_settings(use_empty=True); make(); want = corners()
        export.scene(out(name), target=target); same(want, opened(out(name)), name, degrees=2)


@case('small sizes stay apart, and two things of one name from two files keep their own places')
def _():
    bpy.context.scene.unit_settings.scale_length = .001
    a = box('a', 1000, 1000, 1000); b = link(bpy.data.objects.new('b', a.data)); b.scale = (1.04, 1, 1); b.location = (3000, 0, 0)
    export.scene(out('small.glb')); got = opened(out('small.glb'))
    wide = sorted(float(p[:, 0].max() - p[:, 0].min()) for p, _ in got.values()); near(wide[0], 1.0, 1e-3, 'the plain one'); near(wide[1], 1.04, 1e-3, 'the one a little wider')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    crate = box('crate', at=(-4, 0, 0)); lib = out('lib.blend'); bpy.data.libraries.write(lib, {crate, crate.data}); bpy.data.objects.remove(crate)
    with bpy.data.libraries.load(lib, link=True) as (a_, b_): b_.objects = ['crate']
    link(b_.objects[0]); box('crate', at=(5, 0, 0)); want = [p for p, _ in corners().values()]
    r = export.scene(out('two.glb')); named(r['notes'], 'two things are named', 'crate')
    xs = sorted(round(float(p[:, 0].mean())) for p, _ in opened(out('two.glb')).values()); expect(xs == [-4, 5], f'they stand at {xs}')


@case('text, curves and metaballs are written once, also inside an instanced collection')
def _():
    def counted():
        bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); total = 0
        for o in bpy.context.scene.objects:
            if o.type in ('FONT', 'CURVE', 'META', 'SURFACE'):
                me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); total += sum(len(p.vertices) - 2 for p in me.polygons); bpy.data.meshes.remove(me)
        return total
    bpy.ops.object.text_add(); bpy.ops.curve.primitive_bezier_circle_add(location=(4, 0, 0)); bpy.context.object.data.bevel_depth = .1; bpy.ops.object.metaball_add(location=(8, 0, 0))
    ball = bpy.context.object.data; ball.resolution = ball.render_resolution = .2
    want = counted()
    for name in ('s.glb', 's.fbx', 's.usda'):
        r = export.scene(out(name)); expect(r['triangles'] == want, f'{name}: {r["triangles"]} triangles, the scene has {want}')
    col = bpy.data.collections.new('sign'); bpy.ops.object.text_add(); t = bpy.context.object; col.objects.link(t); bpy.context.scene.collection.objects.unlink(t)
    one = counted(); me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); letters = sum(len(p.vertices) - 2 for p in me.polygons); bpy.data.meshes.remove(me)
    e = link(bpy.data.objects.new('e', None)); e.instance_type = 'COLLECTION'; e.instance_collection = col
    r = export.scene(out('sign.glb')); expect(r['triangles'] == one + letters, f'{r["triangles"]} triangles, {one + letters} expected')


# ------------------------------------------------------------------ instances and collections
@case('a collection instance holds what the render draws, its lamps too, and a collection ticked again under an unticked one is written')
def _():
    col = bpy.data.collections.new('post')
    for name, attr in (('unrendered', 'hide_render'), ('drawn', 'hide_viewport')):
        o = box(name, linked=False); col.objects.link(o); setattr(o, attr, True)
        if name == 'unrendered': o.scale = (1, 1, 3)
    green = paint('lamp green', (0, 1, 0)); bulb = bpy.data.lights.new('bulb', 'POINT'); bulb.energy = 100; l = bpy.data.objects.new('bulb', bulb); col.objects.link(l); l.location = (0, 0, 2)
    for k in range(2):
        e = link(bpy.data.objects.new(f'street{k}', None)); e.instance_type = 'COLLECTION'; e.instance_collection = col; e.location = (k * 3, 0, 0)
    before = snapshot(), col.objects['drawn'].hide_viewport
    r = export.scene(out('street.glb')); expect(r['triangles'] == 24 and abs(r['size'][2] - 1) < 1e-3, f'{r["triangles"]} triangles, {r["size"]}')
    expect(r['light_count'] == 2, f'{r["light_count"]} lamps in the file, the scene has 2'); expect((snapshot(), col.objects['drawn'].hide_viewport) == before, 'the scene was changed')
    doc = gltf_json(out('street.glb')); N = nodes_by_name(doc)
    for k in range(2):
        hung = [doc['nodes'][c]['name'] for c in N[f'street{k}']['children']]; expect(any('bulb' in n for n in hung), f'street{k} holds {hung}')
    outer = bpy.data.collections.new('outer'); inner = bpy.data.collections.new('inner'); bpy.context.scene.collection.children.link(outer); outer.children.link(inner)
    o = box('ticked', at=(0, 5, 0), linked=False); inner.objects.link(o); away = box('unticked', at=(0, 8, 0), linked=False); outer.objects.link(away)
    layer = bpy.context.view_layer.layer_collection.children['outer']; layer.exclude = True; layer.children['inner'].exclude = False
    export.scene(out('ticked.glb')); N = nodes_by_name(gltf_json(out('ticked.glb'))); expect('ticked' in N and 'unticked' not in N, f'{sorted(N)}')


@case('copies keep their materials and their parent, evenly scaled ones share a mesh, mirrored and uneven ones do not')
def _():
    slot = box('slot'); slot.material_slots[0].link = 'OBJECT'; slot.material_slots[0].material = paint('on the object', (0, 0, 1))
    leaf = mesh('leaf', [(0, 0, 0), (.2, 0, 0), (.1, 0, .4)], [(0, 1, 2)], material=paint('leaf green', (.1, .5, .1)), linked=False)
    field = mesh('field', [(x, 3, 0) for x in range(3)], []); scatter(field, leaf)
    base = box('base', at=(0, -3, 0))
    col = bpy.data.collections.new('peg'); peg = box('peg', .2, .2, 1, linked=False); col.objects.link(peg)
    for k, scale in enumerate(((1, 1, 1), (2, 2, 2), (-1, 1, 1))):
        e = link(bpy.data.objects.new(f'peg{k}', None)); e.instance_type = 'COLLECTION'; e.instance_collection = col; e.location = (k, -3, 0); e.scale = scale; e.parent = base; e.matrix_parent_inverse = base.matrix_basis.inverted()
    export.scene(out('copies.glb')); doc = gltf_json(out('copies.glb')); N = nodes_by_name(doc)
    used = {doc['materials'][p['material']]['name'] for n in N.values() if 'mesh' in n for p in doc['meshes'][n['mesh']]['primitives']}
    expect({'on the object', 'leaf green', 'peg paint'} <= used, f'materials in the file: {used}')
    pegs = [next(n for k, n in N.items() if k.startswith(f'peg{i}_')) for i in range(3)]
    expect(pegs[0]['mesh'] == pegs[1]['mesh'] != pegs[2]['mesh'], f'meshes of the copies: {[p["mesh"] for p in pegs]}')
    kids = {doc['nodes'][c]['name'] for c in N['peg1'].get('children', [])}; expect(any(k.startswith('peg1_') for k in kids), f'the copy does not hang on its instancer: {kids}')
    # uneven copies cannot share, and that is said
    many = mesh('many', [(x * .5, 6, 0) for x in range(12)], []); scatter(many, leaf)
    ng = many.modifiers['scatter'].node_group; on = next(n for n in ng.nodes if n.bl_idname == 'GeometryNodeInstanceOnPoints'); rand = ng.nodes.new('FunctionNodeRandomValue'); rand.data_type = 'FLOAT_VECTOR'
    rand.inputs[0].default_value = (.5, .5, .5); rand.inputs[1].default_value = (1.5, 1.5, 1.5); ng.links.new(rand.outputs[0], on.inputs['Scale'])
    named(export.scene(out('uneven.glb'))['notes'], '12 copies', 'uneven', '12 meshes')


@case('the selection, what can be selected, and hidden collections are after the export as they were, and a hidden collection is written')
def _():
    col = bpy.data.collections.new('shut'); bpy.context.scene.collection.children.link(col); o = box('in shut', linked=False); col.objects.link(o)
    col.hide_viewport = True; col.hide_select = True; other = box('locked', at=(3, 0, 0)); other.hide_select = True; away = bpy.data.collections.new('excluded'); bpy.context.scene.collection.children.link(away)
    a = box('excluded box', at=(6, 0, 0), linked=False); away.objects.link(a); bpy.context.view_layer.layer_collection.children['excluded'].exclude = True
    r = export.scene(out('shut.glb')); N = nodes_by_name(gltf_json(out('shut.glb')))
    expect('in shut' in N and 'locked' in N and 'excluded box' not in N, f'{sorted(N)}'); named(r['notes'], 'left out', 'excluded box')
    expect(col.hide_viewport and col.hide_select and other.hide_select, 'the visibility was not put back')


@case('the edit mode and a change not yet keyed are as they were after the export')
def _():
    o = box('door'); o.keyframe_insert('location', frame=1); o.location.x = 2; o.keyframe_insert('location', frame=25); bpy.context.scene.frame_set(1)
    o.location = (7, 7, 7); still = box('still', at=(0, 4, 0)); bpy.context.view_layer.objects.active = still; still.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
    export.scene(out('edit.glb')); expect(still.mode == 'EDIT', f'mode {still.mode}'); expect(tuple(o.location) == (7, 7, 7), f'the change was lost: {tuple(o.location)}')


# ------------------------------------------------------------------ what moves
@case('a keyed point of a mesh gets its value back where the mesh is now, not where it was before the export')
def _():
    o = box('warp'); p = o.data.vertices[4]; p.keyframe_insert('co', frame=1); p.co.z += 1; p.keyframe_insert('co', frame=25); o.data.vertices[4].co = (7, 8, 9)
    kept = export._keyed_values(); expect(len(kept) == 3 and all(isinstance(k[0], bpy.types.ID) and not any(isinstance(v, bpy.types.bpy_struct) for v in k[1:]) for k in kept), f'a pointer into the mesh is held over the export: {kept}')
    with export._untouched(): o.data.vertices.add(50); o.data.vertices[4].co = (0, 0, 0)          # the points move to another place in memory
    near(max(abs(a - b) for a, b in zip(o.data.vertices[4].co, (7, 8, 9))), 0, 1e-5, 'the point changed by hand')


@case('what changes over the frames and has no clip is named: a driver, a wave, a moving cutter, a moving source of instances, a still child of a hidden mover')
def _():
    def check(make, name):
        bpy.ops.wm.read_factory_settings(use_empty=True); make()
        r = export.scene(out('m.glb')); named(r['notes'], name, 'changes over the frames', severity='must fix')
    def driven():
        o = box('driven'); d = o.driver_add('location', 0).driver; d.expression = 'frame / 10'
    def wave():
        o = box('wavy'); o.modifiers.new('s', 'SUBSURF').render_levels = 2; o.modifiers.new('w', 'WAVE')
    def cutter():
        o = box('cut', 2, 2, 2); c = box('cutter'); c.hide_render = True; c.keyframe_insert('location', frame=1); c.location.x = 3; c.keyframe_insert('location', frame=100)
        m = o.modifiers.new('b', 'BOOLEAN'); m.object = c; m.operation = 'DIFFERENCE'
    def blades():
        col = bpy.data.collections.new('mill'); b = box('blade', linked=False); col.objects.link(b); b.keyframe_insert('rotation_euler', frame=1); b.rotation_euler.y = 3; b.keyframe_insert('rotation_euler', frame=100)
        e = link(bpy.data.objects.new('windmill', None)); e.instance_type = 'COLLECTION'; e.instance_collection = col
    def child():
        p = box('unseen'); p.hide_render = True; p.keyframe_insert('location', frame=1); p.location.x = 3; p.keyframe_insert('location', frame=100); box('rider', at=(0, 2, 0)).parent = p
    for make, name in ((driven, 'driven'), (wave, 'wavy'), (cutter, 'cut'), (blades, 'windmill'), (child, 'rider')): check(make, name)


@case('a simulation is named, a passive body and a camera that tracks a still thing are still')
def _():
    o = box('falling', at=(0, 0, 3)); o.scale = (2, 1, 1); bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.rigidbody.object_add()
    named(export.scene(out('p.glb'))['notes'], 'falling', 'simulated', severity='must fix')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    floor = box('floor', at=(0, 0, -1)); floor.scale = (4, 4, 1); bpy.context.view_layer.objects.active = floor; floor.select_set(True); bpy.ops.rigidbody.object_add(); floor.rigid_body.type = 'PASSIVE'
    thing = box('thing'); cam = camera(); t = cam.constraints.new('TRACK_TO'); t.target = thing; t.track_axis, t.up_axis = 'TRACK_NEGATIVE_Z', 'UP_Y'
    held = box('held', at=(0, 4, 0)); held.scale = (2, 2, 2); held.constraints.new('COPY_ROTATION').target = thing
    r = export.scene(out('still.glb')); expect(not musts(r['notes']), f'{musts(r["notes"])}'); expect(not r['scaled'], str(r['scaled']))


@case('clips that start at different times keep their order, one that starts late alone starts at 0, and an FBX holds one take of the scene')
def _():
    def door(name, x, a, b):
        o = box(name, at=(x, 0, 0)); o.keyframe_insert('rotation_euler', frame=a); o.rotation_euler.z = 1; o.keyframe_insert('rotation_euler', frame=b); o.animation_data.action.name = name; return o
    door('first', 0, 1, 25)
    def starts(path):
        doc = gltf_json(path); return {a['name']: min(doc['accessors'][s['input']]['min'][0] for s in a['samplers']) for a in doc['animations']}
    second = door('second', 3, 50, 75); r = export.scene(out('two.glb')); t = starts(out('two.glb')); named(r['notes'], 'keep their times')
    expect(t['second'] - t['first'] > 1.9, f'the order of the clips is lost: {t}')
    r = export.scene(out('two.fbx')); expect(r['clips'] == [bpy.context.scene.name], f'takes: {r["clips"]}'); named(r['notes'], 'one take')
    named(export.scene(out('two.usda'))['notes'], 'holds no movement', severity='must fix')
    bpy.data.objects.remove(bpy.data.objects['first']); export.scene(out('late.glb')); near(starts(out('late.glb'))['second'], 0, .05, 'a clip alone starts at')


@case('a clip on a track, a driver beside a clip, shape keys under a modifier, and a moving lamp with a temperature')
def _():
    o = box('door'); o.keyframe_insert('location', frame=1); o.location.x = 2; o.keyframe_insert('location', frame=25)
    ad = o.animation_data; act, slot = ad.action, ad.action_slot; act.name = 'on a track'; s = ad.nla_tracks.new().strips.new(act.name, 1, act); s.action_slot = slot; ad.action = None
    r = export.scene(out('track.glb')); expect('on a track' in r['clips'], f'{r["clips"]}'); quiet(r['notes'], 'changes over')
    d = o.driver_add('scale', 2).driver; d.expression = '1 + frame / 100'; named(export.scene(out('both.glb'))['notes'], 'door', 'changes over', severity='must fix')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    k = box('face'); k.shape_key_add(name='Basis'); up = k.shape_key_add(name='up'); up.data[4].co.z += 1; up.value = 0; up.keyframe_insert('value', frame=1); up.value = 1; up.keyframe_insert('value', frame=25)
    k.modifiers.new('s', 'SUBSURF').render_levels = 1
    r = export.scene(out('face.glb')); doc = gltf_json(out('face.glb')); expect(any(p.get('targets') for m in doc['meshes'] for p in m['primitives']), 'the shape keys are gone'); named(r['notes'], 'face', 'shape keys')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    w = box('warp'); w.scale = (2, 1, 1); p = w.data.vertices[4]; p.keyframe_insert('co', frame=1); p.co.z += 1; p.keyframe_insert('co', frame=25)
    named(export.scene(out('warp.glb'))['notes'], 'warp', 'goes out as it is', 'animated', severity='must fix')
    l = lamp('sun', 'SUN', 2); l.data.use_temperature = True; l.data.temperature = 3000; l.keyframe_insert('location', frame=1); l.location.x = 2; l.keyframe_insert('location', frame=25); data = l.data
    export.scene(out('lamp.glb')); c = gltf_json(out('lamp.glb'))['extensions']['KHR_lights_punctual']['lights'][0]['color']
    expect(max(c) <= 1.0001 and c[2] < .8, f'the colour of the moving lamp: {c}'); expect(l.data == data and data.use_temperature, 'the lamp was not given its data back')


@case('the animation of a lamp and of a material, and node groups that ask about the viewport or the time, are each said')
def _():
    o = box('crate'); l = lamp('key', 'POINT', 10); l.data.keyframe_insert('energy', frame=1); box('mover', at=(3, 0, 0)).keyframe_insert('location', frame=1)
    m = o.data.materials[0]; v = m.node_tree.nodes['Principled BSDF'].inputs['Roughness']; v.keyframe_insert('default_value', frame=1)
    r = export.scene(out('a.glb')); named(r['notes'], 'animation of the light', 'key'); named(r['notes'], 'animation of the material', m.name)
    for kind, word in (('GeometryNodeIsViewport', 'Is Viewport'), ('GeometryNodeInputSceneTime', 'scene time')):
        ng = bpy.data.node_groups.new(word, 'GeometryNodeTree')
        for way in ('INPUT', 'OUTPUT'): ng.interface.new_socket('Geometry', in_out=way, socket_type='NodeSocketGeometry')
        i, e = ng.nodes.new('NodeGroupInput'), ng.nodes.new('NodeGroupOutput'); ng.nodes.new(kind); ng.links.new(i.outputs[0], e.inputs[0]); o.modifiers.new(word, 'NODES').node_group = ng
        named(export.scene(out('g.glb'))['notes'], word)


# ------------------------------------------------------------------ what cannot be carried
@case('what no file holds is named: hair, volumes, grease pencil, point clouds, particle hair, camera shift, holdouts')
def _():
    box('crate'); bpy.ops.object.curves_random_add(); bpy.ops.object.volume_add(); bpy.ops.object.grease_pencil_add(type='STROKE'); bpy.ops.object.pointcloud_random_add()
    furry = box('furry', at=(3, 0, 0)); furry.modifiers.new('fur', 'PARTICLE_SYSTEM'); furry.particle_systems[0].settings.type = 'HAIR'
    cam = camera(); cam.data.shift_x = .2; ghost = box('ghost', at=(6, 0, 0)); ghost.is_holdout = True
    r = export.scene(out('no.glb'))
    for words in (('curves object',), ('volume object',), ('greasepencil object',), ('pointcloud object',), ('hair', 'furry'), ('shift', 'camera')): named(r['notes'], *words, severity='must fix')
    named(r['notes'], 'ghost', 'holdout')


@case('a picture changed on its way, and other nodes no file holds, are a must fix; baked, the picture arrives changed')
def _():
    img = picture('red', 8, 8); img.pixels.foreach_set([1, 0, 0, 1] * 64); img.save()
    def textured(name):
        o = box(name); m = o.data.materials[0]; nt = m.node_tree; t = nt.nodes.new('ShaderNodeTexImage'); t.image = img
        return o, m, nt, t, nt.nodes['Principled BSDF']
    o, m, nt, t, p = textured('hue'); h = nt.nodes.new('ShaderNodeHueSaturation'); h.inputs['Hue'].default_value = .83; nt.links.new(t.outputs[0], h.inputs['Color']); nt.links.new(h.outputs[0], p.inputs['Base Color'])
    o2, m2, nt2, t2, p2 = textured('mixed'); mix = nt2.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.inputs[0].default_value = .5; mix.inputs[7].default_value = (0, 0, 1, 1)
    nt2.links.new(t2.outputs[0], mix.inputs[6]); nt2.links.new(mix.outputs[2], p2.inputs['Base Color'])
    o3, m3, nt3, t3, p3 = textured('half diffuse'); sh = nt3.nodes.new('ShaderNodeMixShader'); d = nt3.nodes.new('ShaderNodeBsdfDiffuse'); out3 = next(n for n in nt3.nodes if n.type == 'OUTPUT_MATERIAL')
    nt3.links.new(t3.outputs[0], p3.inputs['Base Color']); nt3.links.new(p3.outputs[0], sh.inputs[1]); nt3.links.new(d.outputs[0], sh.inputs[2]); nt3.links.new(sh.outputs[0], out3.inputs['Surface'])
    o4 = box('grouped'); g = bpy.data.node_groups.new('rough', 'ShaderNodeTree'); g.interface.new_socket('value', in_out='OUTPUT', socket_type='NodeSocketFloat')
    noise = g.nodes.new('ShaderNodeTexNoise'); end = g.nodes.new('NodeGroupOutput'); g.links.new(noise.outputs[0], end.inputs[0])
    n4 = o4.data.materials[0].node_tree; use = n4.nodes.new('ShaderNodeGroup'); use.node_tree = g; n4.links.new(use.outputs[0], n4.nodes['Principled BSDF'].inputs['Roughness'])
    o5 = box('chalk'); n5 = o5.data.materials[0].node_tree; d5 = n5.nodes.new('ShaderNodeBsdfDiffuse'); n5.links.new(d5.outputs[0], next(n for n in n5.nodes if n.type == 'OUTPUT_MATERIAL').inputs['Surface'])
    for k, x in enumerate((o, o2, o3, o4, o5)): x.location.x = k * 2
    r = export.scene(out('changed.glb'))
    for name, word in (('hue', 'Hue'), ('mixed', 'Mix'), ('half diffuse', 'Mix Shader'), ('grouped', 'procedural'), ('chalk', 'Diffuse')): named(r['notes'], name + ' paint', word, severity='must fix')
    bpy.data.objects.remove(o3); r = export.scene(out('baked.glb'), bake=out('changed_tex'), size=32)
    got = pictures(out('baked.glb'))
    expect(got['hue paint'][..., 1].mean() > .5, f'the hue shift is not in the baked picture: {got["hue paint"].mean((0, 1))}')
    expect(got['mixed paint'][..., 2].mean() > .4, f'the mix is not in the baked picture: {got["mixed paint"].mean((0, 1))}')


@case('no alarm for a picture moved by a Mapping node, vertex colours, a leftover node or white paint; a missing picture is called missing')
def _():
    img = picture('tile', 8, 8)
    o = box('mapped'); nt = o.data.materials[0].node_tree; t = nt.nodes.new('ShaderNodeTexImage'); t.image = img; mp = nt.nodes.new('ShaderNodeMapping'); tc = nt.nodes.new('ShaderNodeTexCoord')
    mp.inputs['Scale'].default_value = (3, 3, 3); nt.links.new(tc.outputs['UV'], mp.inputs['Vector']); nt.links.new(mp.outputs[0], t.inputs['Vector']); nt.links.new(t.outputs[0], nt.nodes['Principled BSDF'].inputs['Base Color'])
    o.data.uv_layers.new(name='UVMap')
    v = box('vertex', at=(2, 0, 0), material=paint('vc', (1, 1, 1))); col = v.data.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER')
    for c in col.data: c.color = (1, 0, 0, 1)
    nt2 = v.data.materials[0].node_tree; a = nt2.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'Col'; nt2.links.new(a.outputs[0], nt2.nodes['Principled BSDF'].inputs['Base Color'])
    w = box('white', at=(4, 0, 0), material=paint('white', (1, 1, 1))); w.data.materials[0].node_tree.nodes.new('ShaderNodeTexNoise')
    r = export.scene(out('fine.glb')); expect(not musts(r['notes']), f'{musts(r["notes"])}')
    os.remove(bpy.path.abspath(img.filepath)); img.reload()
    r = export.scene(out('gone.glb')); named(r['notes'], 'tile', 'missing', severity='must fix'); quiet(r['notes'], 'procedural')


@case('an FBX names the metal and glass it cannot carry, and a faint sheen stays faint in a .glb')
def _():
    o = box('pot'); p = o.data.materials[0].node_tree.nodes['Principled BSDF']; p.inputs['Metallic'].default_value = 1
    named(export.scene(out('m.fbx'))['notes'], 'pot paint', 'metal', severity='should fix'); quiet(export.scene(out('m.glb'))['notes'], 'metal or glass')
    p.inputs['Metallic'].default_value = 0; p.inputs['Sheen Weight'].default_value = .1; tint = tuple(p.inputs['Sheen Tint'].default_value)
    r = export.scene(out('sheen.glb')); c = gltf_json(out('sheen.glb'))['materials'][0]['extensions']['KHR_materials_sheen']['sheenColorFactor']
    expect(max(c) < .2, f'sheen colour in the file: {c}'); expect(tuple(p.inputs['Sheen Tint'].default_value) == tint, 'the material was not put back')
    named(export.report(out('sheen.glb'), target='bevy')['notes'], 'KHR_materials_sheen', 'does not read')


@case('lamps keep their colour through their nodes, an area lamp that is not normalised its strength, and only lamps and cameras can be written under their own names')
def _():
    l = lamp('red', 'POINT', 100); l.data.use_nodes = True; l.data.color = (.5, 1, 1); e = next(n for n in l.data.node_tree.nodes if n.type == 'EMISSION'); e.inputs['Color'].default_value = (1, .5, 0, 1)
    c = camera(); c.data.name = 'lens'; l.data.name = 'filament'
    r = export.scene(out('only.glb')); doc = gltf_json(out('only.glb')); got = doc['extensions']['KHR_lights_punctual']['lights'][0]
    near(got['color'][0], .5, .02, 'red of the lamp, its colour times that of its nodes'); near(got['color'][1], .5, .02, 'green of the lamp'); expect(got['name'] == 'filament' and doc['cameras'][0]['name'] == 'lens', f'{got["name"]}, {doc["cameras"][0]["name"]}')
    for t in ('three', 'godot', 'bevy'): quiet(export.report(out('only.glb'), target=t)['notes'], 'requires KHR_lights_punctual')
    a = lamp('flat', 'AREA', 10, size=2); a.data.normalize = False; d, _ = export._light(a.data, False)
    near(d.energy, 10 * (a.data.area_shape_area if hasattr(a.data, 'area_shape_area') else 4), .01, 'strength of an area lamp that is not normalised'); bpy.data.lights.remove(d)


@case('a sun keeps its strength after the scene has been rendered')
def _():
    box('crate'); camera(); s = lamp('sun', 'SUN', 2); sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; sc.render.resolution_x = sc.render.resolution_y = 8; bpy.ops.render.render()
    export.scene(out('sun.glb')); near(gltf_json(out('sun.glb'))['extensions']['KHR_lights_punctual']['lights'][0]['intensity'], 2 * 683, 1, 'the sun in the file, in lux')
    d, _ = export._light(s.data, True); expect(not (d.node_tree and len(d.node_tree.nodes)), 'the copy that is written still has lamp nodes'); bpy.data.lights.remove(d)


# ------------------------------------------------------------------ baking
@case('a bake puts each picture on its own object, also when the names differ only in a mark, and shared meshes all get it')
def _():
    for k, (name, colour) in enumerate((('crate 1', (1, 0, 0, 1)), ('crate_1', (0, 1, 0, 1)), ('Crate.1', (0, 0, 1, 1)))):
        m = noisy(f'paint{k}'); r = next(n for n in m.node_tree.nodes if n.type == 'VALTORGB').color_ramp; r.elements[0].color = r.elements[1].color = colour
        box(name, at=(k * 3, 0, 0), material=m)
    first = bpy.data.objects['crate 1']
    for k in range(2): link(bpy.data.objects.new(f'twin{k}', first.data)).location = (0, 3 + k * 2, 0)
    export.scene(out('names.glb'), bake=out('names_tex'), size=32); got = pictures(out('names.glb'))
    for k in range(3): expect(got[f'paint{k}'].reshape(-1, 4)[:, :3].max(0).argmax() == k, f'paint{k} is {got[f"paint{k}"].mean((0, 1))}')
    doc = gltf_json(out('names.glb')); N = nodes_by_name(doc)
    for n in ('crate 1', 'twin0', 'twin1'): expect(doc['materials'][doc['meshes'][N[n]['mesh']]['primitives'][0]['material']]['name'] == 'paint0', f'{n} did not get the baked material')
    quiet(export.scene(out('names.glb'), bake=out('names_tex'), size=32)['notes'], 'kept aside')


@case('a bake sees the coordinates the render does: object coordinates on a scaled thing, and old UV maps go')
def _():
    def changes(scale, target, ending):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        m = paint('chequer', (1, 1, 1)); nt = m.node_tree; c = nt.nodes.new('ShaderNodeTexChecker'); c.inputs['Scale'].default_value = 4; t = nt.nodes.new('ShaderNodeTexCoord')
        nt.links.new(t.outputs['Object'], c.inputs['Vector']); nt.links.new(c.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
        o = mesh('floor', [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [(0, 1, 2, 3)], material=m); o.scale = (scale, scale, scale); o.data.uv_layers.new(name='old')
        export.scene(out('c' + ending), target=target, bake=out(f'chequer_{scale}_{target}'), size=64)
        folder = out(f'chequer_{scale}_{target}'); img = bpy.data.images.load(os.path.join(folder, next(f for f in os.listdir(folder) if f.endswith('color.png'))))
        a = np.empty(len(img.pixels), np.float32); img.pixels.foreach_get(a); row = a.reshape(64, 64, 4)[37, 2:62, 0]
        return int((np.abs(np.diff(row > .5)) > 0).sum())
    plain = changes(1, 'web', '.glb'); expect(2 <= plain <= 4, f'{plain} colour changes on the plain floor')
    for scale, target, ending in ((4, 'web', '.glb'), (1, 'unreal', '.fbx')):
        n = changes(scale, target, ending); expect(n == plain, f'scale {scale}, {target}: {n} colour changes, the render has {plain}')
    changes(1, 'web', '.glb'); prim = gltf_json(out('c.glb'))['meshes'][0]['primitives'][0]; expect('TEXCOORD_1' not in prim['attributes'], f'an old UV map stayed: {prim["attributes"]}')


@case('what a set of pictures cannot hold is not baked')
def _():
    o = box('fog'); nt = o.data.materials[0].node_tree; v = nt.nodes.new('ShaderNodeVolumePrincipled'); end = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); nt.links.new(v.outputs[0], end.inputs['Volume'])
    r = export.scene(out('fog.glb'), bake=out('fog_tex'), size=32); named(r['notes'], 'fog', 'not baked', severity='must fix'); expect(not pictures(out('fog.glb')), 'it was baked')


# ------------------------------------------------------------------ files
@case('a failed export leaves all the files of before, and a file no export wrote is never touched')
def _():
    folder = out('safe'); os.makedirs(folder, exist_ok=True)
    for f in os.listdir(folder):
        if os.path.isfile(os.path.join(folder, f)): os.remove(os.path.join(folder, f))
    def read(): return {f: open(os.path.join(folder, f), 'rb').read() for f in os.listdir(folder)}
    o = box('crate'); x = os.path.join(folder, 'x.gltf'); export.scene(x); before = read()
    o.modifiers.new('s', 'SUBSURF').render_levels = 2
    real = export._gltf
    def dies(*a): real(*a); raise RuntimeError('died after writing')
    export._gltf = dies
    try: export.scene(x)
    except RuntimeError: pass
    finally: export._gltf = real
    expect(read() == before, f'the files changed: {sorted(read())}')
    with open(os.path.join(folder, 'y.glb.before'), 'w') as f: f.write('mine')
    export.scene(os.path.join(folder, 'y.glb')); export.scene(os.path.join(folder, 'y.glb')); expect(open(os.path.join(folder, 'y.glb.before')).read() == 'mine', "a person's file was touched")
    export.scene(x); expect(read()['x.bin'] != before['x.bin'], 'a second export did not replace its own files')
    with open(os.path.join(folder, 'z.bin'), 'w') as f: f.write('mine')
    try: export.scene(os.path.join(folder, 'z.gltf'))
    except ValueError as e: expect('z.bin' in str(e), str(e))
    else: raise AssertionError('a file no export wrote was written over')
    expect(open(os.path.join(folder, 'z.bin')).read() == 'mine' and 'z.gltf' not in os.listdir(folder), 'something was changed')
    expect(not [f for f in os.listdir(folder) if f.startswith('.export-')], 'a working folder was left')


@case('a file that is cut off, empty or without its parts is a must fix, by its own name')
def _():
    box('crate'); camera()
    def cut(path, name, keep):
        with open(path, 'rb') as f: data = f.read()
        q = out(name)
        with open(q, 'wb') as f: f.write(data[:keep(len(data))])
        return q
    for name in ('w.glb', 'w.fbx', 'w.usda', 'w.gltf'): export.scene(out(name))
    for name, short in (('w.glb', 'cut.glb'), ('w.fbx', 'cut.fbx'), ('w.usda', 'cut.usda')):
        named(export.report(cut(out(name), short, lambda n: n - 20 if name != 'w.usda' else n // 2))['notes'], short, severity='must fix')
    with open(out('w.glb'), 'rb') as f: data = f.read()
    with open(out('long.glb'), 'wb') as f: f.write(data + bytes(8))
    named(export.report(out('long.glb'))['notes'], 'long.glb', 'added to', severity='must fix')
    named(export.report(cut(out('w.glb'), 'empty.glb', lambda n: 0))['notes'], 'empty', severity='must fix')
    for name in ('w.glb', 'w.fbx', 'w.usda', 'w.gltf'): quiet(export.report(out(name))['notes'], 'cut off')
    with open(out('w.bin'), 'r+b') as f: f.truncate(10)
    named(export.report(out('w.gltf'))['notes'], 'w.bin', severity='must fix')
    os.remove(out('w.bin')); named(export.report(out('w.gltf'))['notes'], 'w.bin', 'not beside', severity='must fix')


@case('the size is that of the points, also of a round thing that is turned, and USD, instances, strips and pictures are counted rightly')
def _():
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=32, ring_count=16); o = bpy.context.object; o.rotation_euler = (.78, .6, 0); o.data.materials.append(paint('ball'))
    for name in ('ball.glb', 'ball.usda', 'ball.fbx'):
        r = export.scene(out(name)); expect(max(r['size']) < 2.03, f'{name}: {r["size"]}'); quiet(r['notes'], 'should measure')
    with open(out('ball.usda'), encoding='utf-8') as f: text = f.read()
    with open(out('cm.usda'), 'w', encoding='utf-8') as f: f.write(text.replace('metersPerUnit = 1', 'metersPerUnit = 0.5') + '\ndef Cube "c"\n{\n}\n')
    r = export.report(out('cm.usda')); near(max(r['size']), 1.0, .02, 'with half-metre units'); named(r['notes'], 'Cube', 'not measured')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    leaf = mesh('leaf', [(0, 0, 0), (.2, 0, 0), (.1, 0, .4)], [(0, 1, 2)], material=paint('g'), linked=False)
    field = mesh('field', [(x, 0, 0) for x in range(5)], []); scatter(field, leaf)
    r = export.scene(out('gpu.glb'), instancing=True); expect('EXT_mesh_gpu_instancing' in r['used'], f'{r["used"]}'); expect(r['triangles'] == 5, f'{r["triangles"]} triangles, five copies of one')
    wide = bpy.data.images.new('wide', 16, 8); wide.filepath_raw = out('wide.jpg'); wide.file_format = 'JPEG'; wide.save()
    with open(out('wide.jpg'), 'rb') as f: expect(export._picture_size(f.read()) == (16, 8), 'JPEG size read wrongly')


@case('FBX is triangles with custom properties and smoothing, and USD says Y up')
def _():
    o = box('crate'); o['weight'] = 12
    export.scene(out('f.fbx')); from io_scene_fbx import parse_fbx
    root, _ = parse_fbx.parse(out('f.fbx')); els = [e for c in root.elems if c.id == b'Objects' for e in c.elems]
    geo = next(e for e in els if e.id == b'Geometry'); index = next(c.props[0] for c in geo.elems if c.id == b'PolygonVertexIndex')
    expect(len(index) == 36 and all((x < 0) == (k % 3 == 2) for k, x in enumerate(index)), 'not triangles')
    expect(any(c.id == b'LayerElementSmoothing' for c in geo.elems), 'no smoothing')
    model = next(e for e in els if e.id == b'Model'); expect(any(q.props[0] == b'weight' for c in model.elems if c.id == b'Properties70' for q in c.elems), 'the custom property is gone')
    expect(not o.modifiers, 'the triangles were left as a modifier on the scene')
    export.scene(out('y.usda'))
    with open(out('y.usda'), encoding='utf-8') as f: expect('upAxis = "Y"' in f.read(), 'not Y up')


@case('a toon material has no alarm about its animation, and the look file gives widths in metres')
def _():
    from harness import use
    use('blender-cel-shading'); import toon
    bpy.context.scene.unit_settings.scale_length = .01
    o = box('hero', 100, 100, 100, material=toon.toon('skin', '#ffe0cc')); toon.ink(o, 2.0); lamp('sun', 'SUN', 2)
    r = export.scene(out('units.glb')); quiet(r['notes'], 'animation of the material')
    near(look.load(r['look'])['outlines'][0]['width_m'], .02, 1e-6, 'width of the line in metres')


if __name__ == '__main__':
    main()
