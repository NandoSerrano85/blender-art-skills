"""blender-export: what the export says after it has looked at what it wrote. A material that arrives otherwise is a must fix also where
it shows only from below, on one copy of many or on a skinned mesh; a sound file is not called faulty; a file with another claim on it is
not written over.
"""
SECONDS = 370
import json, math, os, re, shutil
import numpy as np
from harness import case, expect, near, main, out, gltf_json
from export_kit import named, quiet, raises, link, paint, picture, mesh, box, camera
import bpy
from mathutils import Matrix, Vector
import export, compare, rig_check, toon                                  # noqa: E402


def musts(notes): return [n for n in notes if n.severity == 'must fix']


def shoulds(notes): return [n for n in notes if n.severity == 'should fix']


def fresh(): bpy.ops.wm.read_factory_settings(use_empty=True)


def folder(name):
    d = out(name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d); return d


def checks(name, w=16, h=16):
    img = bpy.data.images.new(name, w, h)
    img.pixels = [c for y in range(h) for x in range(w) for c in (.9 if (x // 4 + y // 4) % 2 else .1, .2, .5, 1)]
    img.filepath_raw = out(name + '.png'); img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img); return bpy.data.images.load(out(name + '.png'))


def tree(m): nt = m.node_tree; return nt, nt.nodes['Principled BSDF']


def image_node(m, img):
    t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img; return t


def mult(m, a, b):
    x = m.node_tree.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs[0].default_value = 1
    m.node_tree.links.new(a, x.inputs[6]); m.node_tree.links.new(b, x.inputs[7]); return x.outputs[2]


def uvs(o):
    layer = o.data.uv_layers.new(name='UVMap')
    for p in o.data.polygons:
        for k, i in enumerate(p.loop_indices): layer.data[i].uv = ((k % 4) in (1, 2), (k % 4) in (2, 3))
    return o


def two_pictures(name='two'):
    m = paint(name); nt, p = tree(m)
    nt.links.new(mult(m, image_node(m, checks(name + 'a')).outputs['Color'], image_node(m, checks(name + 'b', 16, 8)).outputs['Color']), p.inputs['Base Color']); return m


def hue(name='hue'):
    m = paint(name); nt, p = tree(m); h = nt.nodes.new('ShaderNodeHueSaturation'); h.inputs['Hue'].default_value = 0
    nt.links.new(image_node(m, checks(name + 'p')).outputs['Color'], h.inputs['Color']); nt.links.new(h.outputs[0], p.inputs['Base Color']); return m


def under(m):
    """A cube of plain paint whose underside alone has the material."""
    o = uvs(box('crate', material=paint('top'))); o.data.materials.append(m); o.data.polygons[0].material_index = 1; return o


def says_lost(notes, name): expect(any(n.startswith(name) for n in musts(notes)), f'{name} is not a must fix: {notes}')


def skinned(o):
    rig = link(bpy.data.objects.new('rig', bpy.data.armatures.new('rig'))); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT'); b = rig.data.edit_bones.new('b'); b.head, b.tail = (0, 0, 0), (0, 0, 1); bpy.ops.object.mode_set(mode='OBJECT')
    o.parent = rig; o.modifiers.new('a', 'ARMATURE').object = rig; o.vertex_groups.new(name='b').add(range(len(o.data.vertices)), 1, 'REPLACE'); return rig


# ------------------------------------------------------------------ lost, wherever it shows
@case('a material that arrives otherwise is a must fix where it shows only from below, on one copy of many, inside a room or on a small label', slow=True)
def _():
    def linked():                                                # the colour of each copy comes from the object
        m = paint('tint'); nt, p = tree(m); info = nt.nodes.new('ShaderNodeObjectInfo')
        nt.links.new(mult(m, image_node(m, checks('t')).outputs['Color'], info.outputs['Color']), p.inputs['Base Color'])
        first = uvs(box('c0', material=m))
        for k in range(1, 4):
            o = link(bpy.data.objects.new(f'c{k}', first.data)); o.location.x = 2 * k; o.color = (1, 0, 0, 1)
        return 'tint'
    def height():
        m = paint('high'); nt, p = tree(m); where = nt.nodes.new('ShaderNodeNewGeometry'); split = nt.nodes.new('ShaderNodeSeparateXYZ'); over = nt.nodes.new('ShaderNodeMath')
        over.operation = 'GREATER_THAN'; over.inputs[1].default_value = 2; nt.links.new(where.outputs['Position'], split.inputs[0]); nt.links.new(split.outputs['Z'], over.inputs[0]); nt.links.new(over.outputs[0], p.inputs['Metallic'])
        box('low', material=m, at=(3, 0, 0)); box('up', material=m, at=(0, 0, 4)); return 'high'
    def below(): under(hue('floorside')); return 'floorside'
    def below_two(): under(two_pictures('pair')); return 'pair'
    def room():
        o = uvs(box('room', 3, 3, 2, material=paint('outside'))); o.data.materials.append(hue('wallpaper'))
        s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = .1; s.material_offset = 1; s.offset = -1; return 'wallpaper'
    def label():
        box('wardrobe', 1.2, .6, 2); m = two_pictures('label'); o = uvs(mesh('card', [(-.25, 0, -.12), (.25, 0, -.12), (.25, 0, .12), (-.25, 0, .12)], [(0, 1, 2, 3)], (0, -.31, 1), m)); return 'label'
    for build in (linked, height, below, below_two, room, label):
        fresh(); name = build(); r = export.scene(out(build.__name__ + '.glb'))
        says_lost(r['notes'], name)


@case('a skinned mesh is compared as it is bound: what it loses is a must fix, and a sound one is not')
def _():
    o = uvs(box('body', material=two_pictures('skin'))); skinned(o); r = export.scene(out('body.glb')); says_lost(r['notes'], 'skin'); expect(o.modifiers['a'].show_viewport, 'the armature was left off')
    fresh(); o = uvs(box('body', material=paint('plain'))); skinned(o); r = export.scene(out('sound_body.glb'))
    expect(not musts(r['notes']), f'{musts(r["notes"])}'); quiet(r['notes'], 'not compared')


@case('a baked material that does not look right is said, also when the bake gave it another name', slow=True)
def _():
    m = paint('a'); nt, p = tree(m); c = nt.nodes.new('ShaderNodeTexChecker'); c.inputs['Scale'].default_value = 4
    nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Generated'], c.inputs['Vector']); nt.links.new(c.outputs[0], p.inputs['Base Color'])
    for name, n, at in (('x', 2, 0), ('y', 4, 6)):
        o = box(name, 2, 2, .5, material=m, at=(0, at, 0)); o.modifiers.new('a', 'ARRAY').count = n
    r = export.scene(out('arrays.glb'), bake=folder('tex203'), size=128)
    expect(any('baked and still does not look' in n and re.search(r'\by\b', n.split('rendered from the file, ')[-1]) for n in musts(r['notes'])), f'the wall of four is not named: {r["notes"]}')


@case('a picture the other way round in a leaf card is named, and not written inverted without a word')
def _():
    m = paint('back'); nt, p = tree(m); mix, clear = nt.nodes.new('ShaderNodeMixShader'), nt.nodes.new('ShaderNodeBsdfTransparent')
    nt.links.new(image_node(m, checks('cutb')).outputs['Color'], mix.inputs[0]); nt.links.new(p.outputs[0], mix.inputs[1]); nt.links.new(clear.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes['Material Output'].inputs['Surface']); uvs(box('leaf', material=m))
    says_lost(export.scene(out('back.glb'))['notes'], 'back')


# ------------------------------------------------------------------ sound files
def sounds():
    def crates():
        for name, colour, x in (('crate 1', (.8, .1, .1), 0), ('crate_1', (.1, .8, .1), 2), ('crate.1', (.1, .1, .8), 4)): box(name, material=paint(name + ' paint', colour), at=(x, 0, 0))
    def can():
        bpy.ops.mesh.primitive_cylinder_add(vertices=16); o = bpy.context.object; o.name = 'can'; o.data.materials.append(paint('tin', (.5, .5, .6), .3))
        for p in o.data.polygons: p.use_smooth = len(p.vertices) == 4
    def stray():
        o = box('crate'); me = o.data; me.vertices.add(2); me.vertices[8].co, me.vertices[9].co = (.8, 0, 0), (1.1, 0, 0); me.edges.add(1); me.edges[-1].vertices = (8, 9)
    def renamed():
        o = box('Chair'); o.data.name = 'Cube.017'; o = box('Table', at=(2, 0, 0)); o.data.name = 'Mesh_3'
    def textured():
        m = paint('bark'); nt, p = tree(m); nt.links.new(image_node(m, checks('s1')).outputs['Color'], p.inputs['Base Color']); uvs(box('log', material=m))
    def bumpy():
        m = paint('rock'); nt, p = tree(m); t = image_node(m, checks('s2')); t.image.colorspace_settings.name = 'Non-Color'; n = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(t.outputs['Color'], n.inputs['Color']); nt.links.new(n.outputs[0], p.inputs['Normal']); uvs(box('stone', material=m))
    def shine():
        m = paint('lacquer'); _n, p = tree(m); p.inputs['Coat Weight'].default_value = 1; p.inputs['Emission Strength'].default_value = 0; box('jar', material=m)
    def tiny(): box('bead', .04, .04, .04)
    def huge(): box('hill', 2000, 3000, 400, material=paint('turf', (.1, .4, .1), .9))
    def thin(): box('rod', .02, .02, 3)
    def copies():
        first = box('post', .2, .2, 1)
        for k in range(1, 5): link(bpy.data.objects.new(f'post{k}', first.data)).location.x = k
    def mirrored():
        o = box('wing')
        for v in o.data.vertices: v.co.x += 1.5
        o.modifiers.new('m', 'MIRROR'); o.scale = (1, -1, 1)
    def two_maps():
        m = paint('dirt'); nt, p = tree(m); t = image_node(m, checks('s3')); where = nt.nodes.new('ShaderNodeUVMap'); where.uv_map = 'second'; nt.links.new(where.outputs[0], t.inputs['Vector']); nt.links.new(t.outputs['Color'], p.inputs['Base Color'])
        o = uvs(box('wall', material=m)); layer = o.data.uv_layers.new(name='second')
        for i, l in enumerate(layer.data): l.uv = (i % 2, (i // 2) % 2)
    def sharp():
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8); o = bpy.context.object; o.name = 'ball'; o.data.materials.append(paint('wax'))
    def seen_camera(): box('chest'); camera()
    return [crates, can, stray, renamed, textured, bumpy, shine, tiny, huge, thin, copies, mirrored, two_maps, sharp, seen_camera]


@case('sound scenes get no must fix and no should fix, in glTF, FBX and USD', slow=True)
def _():
    wrong = []
    for build in sounds():
        for ending in ('.glb', '.fbx', '.usda'):
            fresh(); build(); r = export.scene(out(build.__name__ + ending))
            if ending == '.usda' and build.__name__ == 'crates':      # true: Blender's USD writer makes one material of names that fold into one,
                expect(any(n.startswith('crate') for n in musts(r['notes'])), f'{r["notes"]}'); continue          # which of the three it keeps differs
            if ending == '.fbx' and build.__name__ in ('shine', 'two_maps'): continue       # an FBX holds no coat, and no choice of UV map: rightly said
            bad = [n for n in musts(r['notes']) + shoulds(r['notes']) if not (ending != '.glb' and ('UV map' in n or 'camera' in n.lower() or 'metal or glass' in n))]
            if bad: wrong.append(f'{build.__name__}{ending}: {bad}')
    expect(not wrong, '\n'.join(wrong))


@case('in USD a stray point is no part of the size, and a mesh is found again by the name of its data')
def _():
    for build in sounds():
        if build.__name__ not in ('stray', 'renamed'): continue
        fresh(); build(); r = export.scene(out(build.__name__ + '_alone.usda'))
        expect(not musts(r['notes']) + shoulds(r['notes']), f'{build.__name__}: {musts(r["notes"]) + shoulds(r["notes"])}')


# ------------------------------------------------------------------ what goes out
@case('a surface goes out with the render resolution in both directions, and keeps the one of the viewport')
def _():
    def surface_ball(u, v):
        fresh(); bpy.ops.surface.primitive_nurbs_surface_sphere_add(); o = bpy.context.object; o.name = 'dome'; o.data.materials.append(paint('m'))
        o.data.resolution_u, o.data.resolution_v = u, v; o.data.render_resolution_u = o.data.render_resolution_v = 8; return o
    surface_ball(8, 8); want = export.scene(out('fine.glb'))['triangles']
    o = surface_ball(2, 2); r = export.scene(out('coarse.glb'))
    expect(r['triangles'] == want, f'{r["triangles"]} triangles, {want} as rendered')
    expect((o.data.resolution_u, o.data.resolution_v) == (2, 2), f'the viewport resolution is left at {o.data.resolution_u}, {o.data.resolution_v}')


@case('a look file that a person changed is not written over, and one of the export is')
def _():
    d = folder('k205'); box('crate', material=toon.toon('cel', '#cc4422')); p = os.path.join(d, 'c.glb'); export.scene(p)
    look_file = os.path.join(d, 'c.look.json'); expect(os.path.isfile(look_file), 'no look file'); export.scene(p)
    with open(look_file, 'a') as f: f.write('\n')
    was = open(look_file, 'rb').read(), open(p, 'rb').read()
    raises(lambda: export.scene(p), 'c.look.json'); expect((open(look_file, 'rb').read(), open(p, 'rb').read()) == was, 'something was changed')


@case('a file of a person that happens to hold the same bytes, and a link, are never taken for the export\'s own')
def _():
    d = folder('k210a'); o = box('crate'); export.scene(os.path.join(d, 'a.gltf')); e = folder('k210b'); shutil.copyfile(os.path.join(d, 'a.bin'), os.path.join(e, 'a.bin'))
    export.scene(os.path.join(e, 'a.gltf')); o.data.vertices[6].co.z += 1
    raises(lambda: export.scene(os.path.join(e, 'a.gltf')), 'would write over a.bin')
    os.replace(os.path.join(d, 'a.bin'), os.path.join(d, 'kept.bin')); os.symlink(os.path.join(d, 'kept.bin'), os.path.join(d, 'a.bin'))
    raises(lambda: export.scene(os.path.join(d, 'a.gltf')), 'would write over a.bin'); expect(os.path.islink(os.path.join(d, 'a.bin')), 'the link is gone')


@case('a picture that two .gltf files show is not changed under the other one')
def _():
    d = folder('k209'); img = picture('shared', 8, 8); m = paint('m'); nt, p = tree(m); nt.links.new(image_node(m, img).outputs['Color'], p.inputs['Base Color']); uvs(box('crate', material=m))
    export.scene(os.path.join(d, 'a.gltf')); export.scene(os.path.join(d, 'b.gltf'))
    img.pixels = [1, 0, 0, 1] * 64; img.save()
    raises(lambda: export.scene(os.path.join(d, 'a.gltf')), 'b.gltf also shows')


@case('a bake does not write over its own picture once the scene reads it')
def _():
    d = folder('k210c'); o = box('crate', material=hue('wood')); uvs(o); export.scene(os.path.join(d, 'crate.glb'), bake=os.path.join(d, 'tex'), size=128)
    m = paint('sign'); nt, p = tree(m); nt.links.new(image_node(m, bpy.data.images.load(os.path.join(d, 'tex', 'crate_color.png'))).outputs['Color'], p.inputs['Base Color']); uvs(box('board', material=m, at=(3, 0, 0)))
    was = open(os.path.join(d, 'tex', 'crate_color.png'), 'rb').read(); r = export.scene(os.path.join(d, 'crate.glb'), bake=os.path.join(d, 'tex'), size=64)
    named(r['notes'], 'crate_2'); expect(open(os.path.join(d, 'tex', 'crate_color.png'), 'rb').read() == was, 'the picture of the sign was written over')


@case('a record that cannot be saved, a comparison that fails and check=False are said, not thrown')
def _():
    d = folder('k213'); box('crate'); os.makedirs(os.path.join(d, '.a.glb.export.json'))
    named(export.scene(os.path.join(d, 'a.glb'))['notes'], 'record', 'could not be saved', severity='should fix')
    real = compare.differing
    def broken(jobs): raise TypeError('enum "CYCLES" not found')
    compare.differing = broken
    try: named(export.scene(out('broken.glb'))['notes'], 'not compared', 'CYCLES', severity='should fix')
    finally: compare.differing = real
    named(export.scene(out('unchecked.glb'), check=False)['notes'], 'nothing of what was written was opened')
    compare.differing = lambda jobs: real(jobs, seconds=-1)
    try: named(export.scene(out('late.glb'))['notes'], 'no time', severity='should fix')
    finally: compare.differing = real


@case('each way of being made is looked at: two objects of one material, one with a modifier, are two pictures')
def _():
    m = paint('m'); box('plain', material=m); box('many', material=m, at=(4, 0, 0)).modifiers.new('a', 'ARRAY').count = 2
    real = compare.differing; seen = []
    def spy(jobs): seen.extend(jobs); return real(jobs)
    compare.differing = spy
    try: export.scene(out('ways.glb'))
    finally: compare.differing = real
    expect(len(seen) == 2, f'{len(seen)} rendered')


# ------------------------------------------------------------------ the comparison itself
def quad(name, material, w=1.0, h=1.0, tilt=False):
    me = bpy.data.meshes.new(name); P = [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)]
    if tilt: P = [(x + z * 1.0, y, z) for x, y, z in P]
    me.from_pydata(P, [], [(0, 1, 2, 3)]); me.materials.append(material); return me


def flat(name, value):
    m = bpy.data.materials.new(name); nt = m.node_tree; nt.nodes.clear(); e, o = nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeOutputMaterial')
    e.inputs['Color'].default_value = (value, value, value, 1); nt.links.new(e.outputs[0], o.inputs['Surface']); return m


def differ(a, b):
    I = Matrix.Identity(4); found, seen, left = compare.differing([('k', (a, I, 0, None), (b, I, 0, None))]); return found.get('k'), 'k' in seen


@case('the comparison finds a small even difference, a small patch, a difference on a thin thing and one that shows only from behind')
def _():
    a, b = flat('a', .2), flat('b', .235)                          # about .035 apart in the picture
    got, seen = differ(quad('a', a), quad('b', b)); expect(got and seen and got[0] < .05, f'a small even difference: {got}')
    got, seen = differ(quad('thin', a, .02, 2, tilt=True), quad('thin2', b, .02, 2, tilt=True)); expect(got and seen, f'a thin thing was not seen: {got}')
    behind = np.sqrt(np.array(compare.BEHIND)); one, two = np.tile(behind, (100, 1)), np.tile(behind, (100, 1)); one[:5], two[:5] = .4, .43
    near(compare.apart(one, two)[0], .03, 1e-6, 'what lies behind is counted in the mean')
    m = flat('patch', .2); nt = m.node_tree; uv, less, mix = nt.nodes.new('ShaderNodeTexCoord'), nt.nodes.new('ShaderNodeSeparateXYZ'), nt.nodes.new('ShaderNodeMath')
    mix.operation = 'COMPARE'; mix.inputs[1].default_value, mix.inputs[2].default_value = .5, .5
    mix2, mix3 = nt.nodes.new('ShaderNodeMath'), nt.nodes.new('ShaderNodeMath'); mix2.operation = mix3.operation = 'LESS_THAN'; mix2.inputs[1].default_value = mix3.inputs[1].default_value = .25
    times = nt.nodes.new('ShaderNodeMath'); times.operation = 'MULTIPLY_ADD'
    nt.links.new(uv.outputs['Generated'], less.inputs[0]); nt.links.new(less.outputs['X'], mix2.inputs[0]); nt.links.new(less.outputs['Z'], mix3.inputs[0])
    both = nt.nodes.new('ShaderNodeMath'); both.operation = 'MULTIPLY'; nt.links.new(mix2.outputs[0], both.inputs[0]); nt.links.new(mix3.outputs[0], both.inputs[1])
    nt.links.new(both.outputs[0], times.inputs[0]); times.inputs[1].default_value, times.inputs[2].default_value = .2, .2
    nt.links.new(times.outputs[0], nt.nodes['Emission'].inputs['Color'])
    got, _s = differ(quad('p', m), quad('q', a)); expect(got and got[0] < compare.APART and got[1] > compare.PATCH, f'a patch of a sixteenth: {got}')
    m = flat('rear', .2); nt = m.node_tree; g, t = nt.nodes.new('ShaderNodeNewGeometry'), nt.nodes.new('ShaderNodeMath'); t.operation = 'MULTIPLY_ADD'
    nt.links.new(g.outputs['Backfacing'], t.inputs[0]); t.inputs[1].default_value, t.inputs[2].default_value = .6, .2; nt.links.new(t.outputs[0], nt.nodes['Emission'].inputs['Color'])
    got, _s = differ(quad('r', m), quad('s', a)); expect(got, 'what shows only from behind was not seen')


@case('what lies behind a hole is a colour of its own, and what covers next to nothing was not seen')
def _():
    m = bpy.data.materials.new('see'); nt = m.node_tree; nt.nodes.clear(); t, o = nt.nodes.new('ShaderNodeBsdfTransparent'), nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(t.outputs[0], o.inputs['Surface'])
    sc = compare._stage(); hole = compare._hole(); import tempfile
    with tempfile.TemporaryDirectory() as d: a, covers = compare._pictures(sc, quad('h', m), Matrix.Identity(4), 0, None, hole, [Vector((0, -1, 0))], d)
    expect(covers == 0 and np.abs(a - np.sqrt(np.array(compare.BEHIND))).max() < .02, f'through a hole: {a.mean(0)}')
    got, seen = differ(quad('a', m), quad('b', m)); expect(not seen and not got, 'nothing was in view')


@case('the cut into triangles gives each corner the normal of its own face')
def _():
    o = box('c'); me = o.data; want = [tuple(Vector((k % 3 == 0, k % 3 == 1, k % 3 == 2)) * (1 if k < 3 else -1)) for k in range(6)]
    me.normals_split_custom_set([want[p.index] for p in me.polygons for _i in p.loop_indices])
    kept = [tuple(round(x, 2) for x in me.corner_normals[p.loop_start].vector) for p in me.polygons]
    cut = rig_check.triangles_kept(me)
    face = {tuple(round(x) for x in p.normal): kept[p.index] for p in me.polygons}
    wrong = [(p.index, i) for p in cut.polygons for i in p.loop_indices if tuple(round(x, 2) for x in cut.corner_normals[i].vector) != face[tuple(round(x) for x in p.normal)]]
    expect(len(cut.polygons) == 12 and not wrong, f'{len(wrong)} corners have the normal of another face')


main()
