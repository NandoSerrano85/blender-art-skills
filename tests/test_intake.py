"""Models that arrive from outside: tests/fixtures/intake_* are deliberately broken files (tests/make_intake_fixtures.py writes them
and lists their faults). intake.report must name every seeded fault, intake.clean must repair the safe ones, list each change and
leave the rest reported.   python tests/test_intake.py   (with bpy)   or   blender -b --factory-startup -P tests/test_intake.py"""
import math, os
from harness import case, expect, near, between, metric, flagged, main, use
use('blender-modeling')
import bpy, bmesh
from mathutils import Vector
import build as b, intake, mesh_check

HERE = os.path.dirname(os.path.abspath(__file__))
def fixture(name): return os.path.join(HERE, 'fixtures', name)
def notes(rows, name): return dict(rows)[name]
def said(rows, name, *words): return any(all(w in n for w in words) for n in notes(rows, name))
def must(rows, name, *words): expect(said(rows, name, *words), f'{name} must be told about {" / ".join(words)}; it was told: {notes(rows, name)}')
def world(objs): return sorted(tuple(round(c, 4) for c in o.matrix_world @ v.co) for o in objs if o.type == 'MESH' for v in o.data.vertices)
def spread(objs): lo, hi = intake._box(objs); return hi - lo, lo


@case('a Collada file is refused with the reason, and an unknown ending names what Blender 5 reads')
def _():
    for path, words in (('model.dae', ('Collada', 'removed in 5.0', 'glTF or FBX')), ('model.3ds', ('no importer', '.fbx', '.obj', '.glb'))):
        try: intake.load(path); expect(False, f'{path} must be refused')
        except ValueError as e: expect(all(w in str(e) for w in words), f'the refusal of {path} must say {words}: {e}')
    for gone in ('no_such_file.obj', 'no_such_file.blend'):
        try: intake.load(gone); expect(False, 'a file that is not there must be an error')
        except FileNotFoundError: pass
    objs = intake.load(fixture('intake_props.glb')); expect(sorted(o.name for o in objs) == ['crate', 'crate_again', 'crate_big'] and all(o.users_collection for o in objs), f'load returns the new objects, all in the scene: {[o.name for o in objs]}')


@case('the house from an OBJ in centimetres: every seeded fault is named, the safe ones are repaired, each change is listed')
def _():
    objs = intake.load(fixture('intake_house.obj')); rows = intake.report(objs, size=(6, 15), quiet=True)
    must(rows, intake.THE_SET, '860 m', 'centimetres', 'by 0.01')
    for name in ('house', 'roof'):
        must(rows, name, 'turned 90, 0, 0 degrees'); must(rows, name, 'points on top of each other'); must(rows, name, 'faces are triangles'); must(rows, name, 'copies of one another'); must(rows, name, 'its own normals')
    must(rows, 'house', 'once those points are merged', 'point opposite ways'); expect(not said(rows, 'roof', 'point opposite ways'), 'only the house has a wall turned inside out')
    must(rows, 'house', 'plaster_diffuse.jpg', 'is not there'); must(rows, 'house', 'no UV map')
    counts = {o.name: len(o.data.vertices) for o in objs}
    done, left = intake.clean(objs, size=(6, 15), quiet=True); text = ' | '.join(done)
    size, low = spread(objs); near(max(size), 8.6, 1e-3, 'largest side after the unit was put right'); near(size.z, 3.4, 1e-3, 'height: the house stands up after its turn was applied')
    for o in objs:
        expect(max(abs(x - 1) for x in o.scale) < 1e-6 and max(abs(a) for a in o.rotation_euler) < 1e-6, f'{o.name} must have no scale or turn left: {tuple(o.scale)}, {tuple(o.rotation_euler)}')
        bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update()
        expect(all(e.is_manifold for e in bm.edges) and all(e.is_contiguous for e in bm.edges) and bm.calc_volume(signed=True) > 0, f'{o.name} must be one closed skin with every face outward'); bm.free()
        want = 2 if o.name == 'house' else 1          # the house keeps "plaster", which names a picture, beside the one its five plain copies became
        expect(len(o.material_slots) == want, f'{o.name}: the copies must be merged, leaving {want}; it has {[s.material.name for s in o.material_slots]}')
        expect(bpy.data.meshes[o.data.name + '.as_imported'].use_fake_user and len(bpy.data.meshes[o.data.name + '.as_imported'].vertices) == counts[o.name], f'{o.name} must be kept as it arrived')
    for words in ('scaled by 0.01', 'house: applied its turn', 'roof: applied its turn', 'merged 268 points', 'outward', 'copies into 1', 'as they arrived'): expect(words in text, f'the change "{words}" was made and is not listed: {done}')
    for name in ('house', 'roof'):
        expect(not said(left, name, 'on top of each other') and not said(left, name, 'copies') and not said(left, name, 'turned'), f'{name}: what was repaired must not be reported again: {notes(left, name)}')
        must(left, name, 'faces are triangles'); must(left, name, 'its own normals')
    must(left, 'house', 'is not there'); expect(notes(left, intake.THE_SET) == [], f'the set is in order: {notes(left, intake.THE_SET)}')
    done2, _ = intake.clean(objs, size=(6, 15), keep=False, quiet=True); expect(done2 == [], f'a second clean has nothing to do, it did: {done2}')
    metric('intake: notes left on the house after clean', sum(len(n) for _, n in left), better='lower')


@case('a part from an STL in millimetres, and a set no unit explains')
def _():
    objs = intake.load(fixture('intake_part.stl')); rows = intake.report(objs, size=(.01, .2), quiet=True)
    must(rows, intake.THE_SET, 'millimetres', 'by 0.001'); done, left = intake.clean(objs, size=(.01, .2), quiet=True)
    near(max(spread(objs)[0]), .04, 1e-6, 'the bracket after clean'); expect(any('scaled by 0.001' in d for d in done) and notes(left, intake.THE_SET) == [], f'{done} / {left}')
    for largest, size, want in ((860, (6, 15), (.01, 'centimetres')), (40, (.01, .2), (.001, 'millimetres')), (70, (1.5, 2), (.0254, 'inches')), (.0018, (1.5, 2), (1000, 'metres taken for millimetres')), (1.8, (1.5, 2), None), (33, (1.5, 2), None)):
        expect(intake.unit(largest, size) == want, f'{largest} m against {size} is {want}, the rule said {intake.unit(largest, size)}')
    expect(intake.units(300, (1, 10)) == [(.01, 'centimetres'), (.0254, 'inches')] and intake.unit(300, (1, 10)) is None, f'two units that fit are both named and neither is chosen: {intake.units(300, (1, 10))}')
    wide = b.box('wide', (300, 200, 100), round=0); rows = intake.report([wide], size=(1, 10), quiet=True); must(rows, intake.THE_SET, 'centimetres (3 m) or inches (7.62 m)', 'too wide to tell')
    done, left = intake.clean([wide], size=(1, 10), quiet=True); near(max(wide.dimensions), 300, 1e-3, 'a size two units explain is left alone'); expect(not any('scaled' in d for d in done) and said(left, intake.THE_SET, 'too wide to tell'), f'{done}')
    done, _ = intake.clean([wide], size=(2, 4), quiet=True); near(max(wide.dimensions), 3, 1e-4, 'and with a narrower size it is put right, metres')
    cube = b.box('odd', (33, 33, 33), round=0); rows = intake.report([cube], size=(1.5, 2), quiet=True); must(rows, intake.THE_SET, 'no common unit', 'by hand')
    done, _ = intake.clean([cube], size=(1.5, 2), quiet=True); near(max(cube.dimensions), 33, 1e-4, 'a size no unit explains is left alone'); expect(not any('scaled' in d for d in done), f'{done}')
    rows = intake.report([cube], quiet=True); expect(not said(rows, intake.THE_SET, 'largest side'), 'without a size only absurd sizes are reported, and 33 m is not absurd')
    cube.scale = (30, 30, 30); bpy.context.view_layer.update(); must(intake.report([cube], quiet=True), intake.THE_SET, 'another unit')


@case('an animal from an FBX: the rig is scaled, has leaf bones and stands below the ground; after clean the mesh still follows its bones')
def _():
    objs = intake.load(fixture('intake_animal.fbx')); body, rig = (next(o for o in objs if o.type == t) for t in ('MESH', 'ARMATURE'))
    rows = intake.report(objs, quiet=True); must(rows, rig.name, 'scale is 0.01', 'on the rig'); must(rows, rig.name, 'neck_end', 'deform nothing'); must(rows, intake.THE_SET, 'lowest point is at z = -0.3')
    before = world([body]); done, left = intake.clean(objs, quiet=True)
    expect(world([body]) == before, 'applying the scale must leave every point where it was'); expect(max(abs(x - 1) for x in rig.scale) < 1e-6 and max(abs(x - 1) for x in body.scale) < 1e-6, 'no scale left on rig or mesh')
    expect([bn.name for bn in rig.data.bones] == ['spine', 'neck'], f'the leaf bone must be gone and the others kept: {[bn.name for bn in rig.data.bones]}'); near(rig.data.bones['spine'].length, .4, 1e-4, 'the spine bone, now in metres')
    must(left, intake.THE_SET, 'lowest point'); expect(not said(left, rig.name, 'scale') and not said(left, rig.name, '_end'), f'{notes(left, rig.name)}')
    done, left = intake.clean(objs, ground=True, quiet=True); near(spread(objs)[1].z, 0, 1e-6, 'lowest point after ground=True'); expect(any('stands on z = 0' in d for d in done) and notes(left, intake.THE_SET) == [], f'{done} / {left}')
    rest = {v.index: (body.matrix_world @ v.co).copy() for v in body.data.vertices}
    rig.pose.bones['neck'].rotation_mode = 'XYZ'; rig.pose.bones['neck'].rotation_euler.x = math.radians(40); bpy.context.view_layer.update()
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get()); moved = {v.index: (ev.matrix_world @ v.co - rest[v.index]).length for v in ev.data.vertices}
    front = [i for i, p in rest.items() if p.y < 0]; back = [i for i, p in rest.items() if p.y > 0]
    expect(min(moved[i] for i in front) > .05 and max(moved[i] for i in back) < 1e-5, f'the neck must still move the front half and only it: front {min(moved[i] for i in front):.3f} m, back {max(moved[i] for i in back):.5f} m')
    between(max(moved.values()), .1, .5, 'how far a 40 degree neck bend moves a point, in metres: a rig left 100 times too big or small would be far off')


@case('props from a glTF: a copy in the same place and a 16 pixel picture are reported and left, copied materials are merged')
def _():
    objs = intake.load(fixture('intake_props.glb')); rows = intake.report(objs, quiet=True)
    must(rows, 'crate', 'same place as crate_again'); must(rows, 'crate_big', '16 x 16', '8 pixels a metre'); must(rows, 'crate_big', 'copies of one another', 'wood')
    expect(sum('16 x 16' in n for n in notes(rows, 'crate_big')) == 1, f'one picture, one note, however many materials use it: {notes(rows, "crate_big")}')
    done, left = intake.clean(objs, quiet=True); big = bpy.data.objects['crate_big']
    expect(len(big.material_slots) == 1 and {p.material_index for p in big.data.polygons} == {0}, 'the copy is merged and every face points at the one that is left')
    expect(len([o for o in objs if o.name in bpy.data.objects]) == 3, 'no object is deleted'); must(left, 'crate', 'same place'); must(left, 'crate_big', '16 x 16')
    sharp = bpy.data.images.new('sharp', 1024, 1024); sharp.pack(); big.material_slots[0].material.node_tree.nodes['Image Texture'].image = sharp
    expect(not said(intake.report(objs, quiet=True), 'crate_big', 'pixels a metre'), '1024 pixels on a 2 m crate is 512 a metre: enough')


@case('a file saved by Blender 3.6: Auto Smooth, bone layers, an action from before slots and converted shader values are each named')
def _():
    objs = intake.load(fixture('intake_old_36.blend')); expect(sorted(o.name for o in objs) == ['old_rig', 'old_statue'] and all(tuple(o['intake_saved_by']) == (3, 6) for o in objs), f'{[(o.name, tuple(o.get("intake_saved_by", ()))) for o in objs]}')
    rows = intake.report(objs, quiet=True)
    must(rows, 'old_statue', 'Auto Smooth', 'older than Blender 4.1'); must(rows, 'old_statue', 'made in Blender 3.6', 'Subsurface Weight')
    must(rows, 'old_rig', 'Layer 1, Layer 4', 'older than Blender 4.0'); must(rows, 'old_rig', 'old_nod', 'Legacy Slot')
    p = bpy.data.materials['old_marble'].node_tree.nodes['Principled BSDF'].inputs      # the numbers the note quotes, measured here on this Blender
    near(p['Subsurface Weight'].default_value, 1.0, 1e-4, 'Subsurface 0.3 of Blender 3.6, as it arrives'); near(p['Coat Weight'].default_value, .125, 1e-4, 'Clearcoat 0.5, as it arrives'); near(p['Sheen Weight'].default_value, .08, 1e-4, 'Sheen 0.4, as it arrives')
    done, left = intake.clean(objs, quiet=True); rig = bpy.data.objects['old_rig']
    for name, word in (('old_statue', 'Auto Smooth'), ('old_statue', 'made in Blender 3.6'), ('old_rig', 'Layer 1'), ('old_rig', 'Legacy Slot')): must(left, name, word)
    expect(not any('old_' in d and ('Smooth' in d or 'Layer' in d or 'slot' in d) for d in done), f'none of the four is repaired by itself, each is a decision: {done}')
    bpy.context.scene.frame_set(24); near(rig.pose.bones['top'].rotation_euler.x, .5, 1e-4, 'the old action still plays after clean, radians at frame 24')
    new = _dented('made today'); new.data.materials.append(bpy.data.materials.new('today')); b.smooth_by_angle(new)
    expect(notes(intake.report([new], quiet=True), 'made today') == [], f'a thing made on this Blender has none of them: {notes(intake.report([new], quiet=True), "made today")}')


def _dented(name='thing'):
    """A closed, rounded box with one fault to be added by the case."""
    return b.box(name, (1, .8, .6), round=0)


@case('seeded faults, one rule each: scale, a parent empty, negative scale, loose points, faces without area, inside out')
def _():
    o = _dented(); o.scale = (2, 1, .5); bpy.context.view_layer.update(); before = world([o])
    must(intake.report([o], quiet=True), 'thing', 'scale is 2, 1, 0.5', 'not applied'); done, left = intake.clean([o], quiet=True)
    expect(world([o]) == before and tuple(o.scale) == (1, 1, 1) and any('thing: applied' in d for d in done) and not said(left, 'thing', 'scale'), f'scale applied in place and listed: {done}')
    # an empty with a scale, and children under it: the children take the scale over and stay where they are
    hub = bpy.data.objects.new('hub', None); bpy.context.scene.collection.objects.link(hub); hub.scale = (.01,) * 3; hub.rotation_euler.x = math.radians(90)
    kids = [_dented('kid_a'), _dented('kid_b')]; kids[1].location = (150, 0, 0)
    for k in kids: k.data.transform(__import__('mathutils').Matrix.Scale(100, 4)); k.parent = hub
    bpy.context.view_layer.update(); before = world(kids); rows = intake.report([hub] + kids, quiet=True); must(rows, 'hub', 'scale is 0.01', 'an empty that other things hang from'); must(rows, 'hub', 'turned 90')
    done, left = intake.clean([hub] + kids, quiet=True); after = world(kids)
    expect(all((Vector(p) - Vector(q)).length < 1e-4 for p, q in zip(before, after)), 'the children of a scaled, turned empty must stay exactly where they were')
    expect(all(max(abs(x - 1) for x in k.scale) < 1e-6 and max(abs(a) for a in k.rotation_euler) < 1e-6 for k in kids + [hub]), 'no scale or turn left on the empty or its children'); near(max(kids[0].dimensions), 1.0, 1e-4, 'a child, now truly one metre')
    # negative scale: applying it would turn the faces inside out unless they are flipped back
    m = _dented('mirrored'); m.scale = (-1, 1, 1); bpy.context.view_layer.update(); done, left = intake.clean([m], quiet=True)
    bm = bmesh.new(); bm.from_mesh(m.data); expect(bm.calc_volume(signed=True) > 0 and tuple(m.scale) == (1, 1, 1), 'a mirrored object must come out with its faces outward'); bm.free(); expect(not said(left, 'mirrored', 'inside out') and not said(left, 'mirrored', 'negative'), f'{notes(left, "mirrored")}')
    # loose points and a face without area
    l = _dented('litter'); bm = bmesh.new(); bm.from_mesh(l.data); bm.verts.new((3, 0, 0)); bm.verts.new((3, 1, 0)); v = bm.verts.new((4, 0, 0)); w = bm.verts.new((4, 1, 0)); x = bm.verts.new((4, .5, 0)); bm.faces.new((v, w, x)); bm.to_mesh(l.data); bm.free()
    rows = intake.report([l], quiet=True); must(rows, 'litter', 'loose points'); must(rows, 'litter', 'no area'); n = len(l.data.vertices); done, left = intake.clean([l], quiet=True)
    expect(len(l.data.vertices) == n - 5 and any('loose points' in d and 'without area' in d for d in done), f'the litter must go and be listed: {done}, {len(l.data.vertices)} points of {n}')
    expect(not said(left, 'litter', 'loose') and not said(left, 'litter', 'no area'), f'{notes(left, "litter")}')
    # inside out as a whole: no edge disagrees, so only the volume tells
    i = _dented('inside'); i.data.flip_normals(); must(intake.report([i], quiet=True), 'inside', 'inside out'); done, left = intake.clean([i], quiet=True)
    expect(any('it was inside out' in d for d in done) and not said(left, 'inside', 'inside out'), f'{done}')
    # and a clean thing beside them is not touched and not mentioned
    c = _dented('clean one'); c.data.materials.append(bpy.data.materials.new('paint')); was = [tuple(v.co) for v in c.data.vertices]; done, left = intake.clean([c], keep=False, quiet=True)
    expect(done == [] and [tuple(v.co) for v in c.data.vertices] == was and notes(left, 'clean one') == [], f'a clean object must come through untouched and unlisted: {done}, {notes(left, "clean one")}')


@case('seeded faults, one rule each: materials and pictures')
def _():
    o = _dented('walls'); paint = [bpy.data.materials.new(f'paint {k}') for k in range(10)]
    for k, m in enumerate(paint): m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (k / 10, .5, .5, 1); o.data.materials.append(m)
    for k, p in enumerate(o.data.polygons): p.material_index = k % 10
    rows = intake.report([o], quiet=True); must(rows, 'walls', '10 materials on one object', 'material_check.merge'); expect(not said(rows, 'walls', 'copies of one another'), 'ten different colours are not copies of each other')
    done, left = intake.clean([o], quiet=True); expect(len(o.material_slots) == 10 and said(left, 'walls', '10 materials'), 'different materials are never merged by clean, only reported')
    # copies under other names, and an empty slot in the middle: faces keep the look they had
    s = _dented('shed'); red, blue = bpy.data.materials.new('red'), bpy.data.materials.new('blue')
    red.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (1, 0, 0, 1); blue.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0, 0, 1, 1); red2 = red.copy(); red2.name = 'red.001'
    for m in (blue, None, red, red2): s.data.materials.append(m)          # the copy and the one it becomes are not in the first slot: a face sent to slot 0 would turn blue
    for k, p in enumerate(s.data.polygons): p.material_index = (0, 2, 3)[k % 3]
    look = [s.material_slots[p.material_index].material.name[:3] for p in s.data.polygons]
    rows = intake.report([s], quiet=True); must(rows, 'shed', '2 materials are copies', 'red'); must(rows, 'shed', '1 empty material slots'); done, left = intake.clean([s], quiet=True)
    expect([sl.material.name for sl in s.material_slots] == ['blue', 'red'], f'slots after clean: {[sl.material and sl.material.name for sl in s.material_slots]}')
    expect([s.material_slots[p.material_index].material.name[:3] for p in s.data.polygons] == look, 'every face must keep the colour it had'); expect(any('copies into 1' in d and 'empty material slots' in d for d in done), f'{done}')
    # pictures: one that was only painted in memory, one without a UV map to place it
    t = _dented('painted'); img = bpy.data.images.new('hand painted', 64, 64); img.pixels = [.5] * (64 * 64 * 4); m = bpy.data.materials.new('pic'); n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; t.data.materials.append(m)
    while t.data.uv_layers: t.data.uv_layers.remove(t.data.uv_layers[0])
    rows = intake.report([t], quiet=True); must(rows, 'painted', 'hand painted', 'only in memory'); must(rows, 'painted', 'no UV map')
    img.pack(); t.data.uv_layers.new(name='UVMap'); rows = intake.report([t], quiet=True); expect(not said(rows, 'painted', 'only in memory') and not said(rows, 'painted', 'no UV map'), f'packed and unwrapped, nothing to say: {notes(rows, "painted")}')


@case('seeded faults, one rule each: rigs, actions, empties, names, and what clean must leave alone')
def _():
    arm = bpy.data.armatures.new('lattice'); rig = bpy.data.objects.new('face rig', arm); bpy.context.scene.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
    for k in range(160): e = arm.edit_bones.new(f'face.{k:03d}'); e.head = (k * .01, 0, 0); e.tail = (k * .01, 0, .01)
    bpy.ops.object.mode_set(mode='OBJECT'); must(intake.report([rig], quiet=True), 'face rig', '160 bones', 'face bones')
    # an action and no slot: nothing plays. With exactly one slot that fits, clean chooses it
    o = _dented('mover'); o.keyframe_insert('location', frame=1); o.location.x = 2; o.keyframe_insert('location', frame=20); act = o.animation_data.action; o.animation_data.action_slot = None
    must(intake.report([o], quiet=True), 'mover', 'no slot', 'nothing will play'); done, left = intake.clean([o], quiet=True)
    expect(o.animation_data.action_slot is not None and any('chose the only slot' in d for d in done) and not said(left, 'mover', 'no slot'), f'{done}')
    # animated things keep their turn and scale: applying them under keys would move the animation
    o.scale = (2, 2, 2); bpy.context.view_layer.update(); done, left = intake.clean([o], quiet=True); expect(tuple(o.scale) == (2, 2, 2) and not any('applied' in d for d in done) and said(left, 'mover', 'scale is 2'), f'an animated object is reported, not changed: {done}')
    must(left, intake.THE_SET, 'mover is animated', 'export again'); done, left = intake.clean([o], size=(.01, .1), ground=True, quiet=True); expect(not any('scaled by' in d or 'stands on' in d for d in done) and tuple(o.scale) == (2, 2, 2), f'nor is an animated set scaled by a unit or moved to the ground: {done}')
    # shape keys and shared mesh data are left too
    k = _dented('keyed'); k.shape_key_add(name='Basis'); k.shape_key_add(name='smile'); k.scale = (3, 3, 3); twin_a = _dented('twin a'); twin_b = bpy.data.objects.new('twin b', twin_a.data); bpy.context.scene.collection.objects.link(twin_b); twin_a.scale = twin_b.scale = (2, 2, 2)
    bpy.context.view_layer.update(); done, left = intake.clean([k, twin_a, twin_b], keep=False, quiet=True)
    expect(tuple(k.scale) == (3, 3, 3) and tuple(twin_a.scale) == (2, 2, 2) and not any('applied' in d for d in done), f'shape keys and shared meshes are left: {done}'); must(left, 'keyed', 'scale is 3'); must(left, 'twin a', 'scale is 2')
    # an empty with nothing under it, and names that end in numbers
    e = bpy.data.objects.new('leftover', None); bpy.context.scene.collection.objects.link(e); things = [_dented(f'part.{n:03d}') for n in (1, 2, 3)]
    rows = intake.report([e] + things, quiet=True); must(rows, 'leftover', 'nothing under it'); must(rows, intake.THE_SET, '3 names end in a number', 'part.001')
    expect('leftover' in bpy.data.objects and intake.clean([e], quiet=True)[0] == [], 'an empty is reported and never deleted')
    # triangles to quads only when asked
    g = _dented('tris'); bm = bmesh.new(); bm.from_mesh(g.data); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(g.data); bm.free(); n = len(g.data.polygons)
    must(intake.report([g], quiet=True), 'tris', f'all {n} faces are triangles'); intake.clean([g], quiet=True); expect(len(g.data.polygons) == n, 'triangles are left as they are unless quads=True')
    done, left = intake.clean([g], quads=True, quiet=True); expect(len(g.data.polygons) == n // 2 and all(len(p.vertices) == 4 for p in g.data.polygons) and any('joined triangles' in d for d in done), f'quads=True must join the flat pairs: {len(g.data.polygons)} faces of {n}, {done}')
    expect('tris.as_imported' in bpy.data.meshes and len(bpy.data.meshes['tris.as_imported'].polygons) == n, 'the mesh as it arrived is still there')


@case('a leaf bone that carries weights is kept, and a mirrored sheet keeps facing the way it did')
def _():
    arm = bpy.data.armatures.new('tail'); rig = bpy.data.objects.new('tail rig', arm); bpy.context.scene.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
    a = arm.edit_bones.new('tail'); a.head = (0, 0, 0); a.tail = (0, 0, .5); e = arm.edit_bones.new('tail_end'); e.head = (0, 0, .5); e.tail = (0, 0, 1); e.parent = a
    f = arm.edit_bones.new('spare_end'); f.head = (0, .2, .5); f.tail = (0, .2, 1); f.parent = a; bpy.ops.object.mode_set(mode='OBJECT')
    o = _dented('fur'); o.data.materials.append(bpy.data.materials.new('fur')); o.modifiers.new('Armature', 'ARMATURE').object = rig; o.parent = rig
    for name in ('tail', 'tail_end'): o.vertex_groups.new(name=name).add([v.index for v in o.data.vertices], .5, 'REPLACE')
    rows = intake.report([rig, o], quiet=True); must(rows, 'tail rig', '1 bones named *_end', 'spare_end'); done, _ = intake.clean([rig, o], quiet=True)
    expect(sorted(bn.name for bn in rig.data.bones) == ['tail', 'tail_end'], f'a bone named *_end that carries weights is a real bone and stays; the one that deforms nothing goes: {[bn.name for bn in rig.data.bones]}')
    # an open sheet under a mirror: only applying the scale with the faces turned back keeps it facing up (there is no volume to tell by)
    me = bpy.data.meshes.new('sheet'); me.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (2, 0, 0), (2, 1, 0)], [], [(0, 1, 2, 3), (1, 4, 5, 2)]); me.update()
    s = bpy.data.objects.new('sheet', me); bpy.context.scene.collection.objects.link(s); s.scale = (-1, 1, 1); bpy.context.view_layer.update()
    ev = s.evaluated_get(bpy.context.evaluated_depsgraph_get()); up = [(ev.matrix_world.to_3x3().inverted().transposed() @ p.normal).normalized().z for p in ev.data.polygons]
    expect(all(z > .99 for z in up), f'as it arrives the sheet faces up: Blender carries the normal through the mirror and reads the winding of a mirrored object the other way round. {up}')
    intake.clean([s], quiet=True); expect(tuple(s.scale) == (1, 1, 1) and all(p.normal.z > .99 for p in s.data.polygons), f'after the scale is applied it must still face up: {[tuple(p.normal) for p in s.data.polygons]}')
    near(min(v.co.x for v in s.data.vertices), -2, 1e-6, 'the sheet stays on the side the mirror put it, x of its far edge')


@case('mesh_check sees a wall turned inside out even when every face is split from its neighbours')
def _():
    o = _dented('split'); bm = bmesh.new(); bm.from_mesh(o.data)
    for f in bm.faces:
        if f.normal.x > .9: f.normal_flip()
    bmesh.ops.split_edges(bm, edges=bm.edges[:]); bm.to_mesh(o.data); bm.free(); o.data.materials.append(bpy.data.materials.new('m'))
    rows, _ = mesh_check.check([o], quiet=True); got = {r[0]: r[2] for r in rows}['split']
    expect(flagged(got, 'once those points are merged', 'point opposite ways') and flagged(got, 'on top of each other'), f'a flipped wall behind split edges must be named: {got}')
    whole = _dented('whole'); bm = bmesh.new(); bm.from_mesh(whole.data); bmesh.ops.split_edges(bm, edges=bm.edges[:]); bm.to_mesh(whole.data); bm.free()
    rows, _ = mesh_check.check([whole], quiet=True); expect(not flagged({r[0]: r[2] for r in rows}['whole'], 'once those points'), 'split faces that all point outward hide no flip')

main()
