"""Models that arrive from outside: tests/fixtures/intake_* are deliberately broken files (tests/make_intake_fixtures.py writes them
and lists their faults). intake.report must name every seeded fault, intake.clean must repair the safe ones, list each change and
leave the rest reported.   python tests/test_intake.py   (with bpy)   or   blender -b --factory-startup -P tests/test_intake.py"""
SECONDS = 12
import math, os
from harness import case, expect, near, between, metric, flagged, main, use
use('blender-modeling')
import bpy, bmesh
from mathutils import Matrix, Vector
import build as b, intake, mesh_check

HERE = os.path.dirname(os.path.abspath(__file__))
def fixture(name): return os.path.join(HERE, 'fixtures', name)
def notes(rows, name): return dict(rows)[name]
def said(rows, name, *words): return any(all(w in n for w in words) for n in notes(rows, name))
def must(rows, name, *words): expect(said(rows, name, *words), f'{name} must be told about {" / ".join(words)}; it was told: {notes(rows, name)}')
def twice(rows, name, n):
    """n points lie on another: split with a reason (another place in the texture, another normal) or plain doubles, the two notes together."""
    got = sum(int(x.split()[0]) for x in notes(rows, name) if 'points are split' in x or 'points on top of each other' in x); expect(got == n, f'{name}: {n} points lie on another, told {got}: {notes(rows, name)}')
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
    for words in ('scaled by 0.01', 'house: applied its turn', 'roof: applied its turn', 'merged 268 points', 'turned its faces the same way', 'copies into 1', 'as they arrived'): expect(words in text, f'the change "{words}" was made and is not listed: {done}')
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
    expect(any('1 closed pieces were inside out' in d for d in done) and not said(left, 'inside', 'inside out'), f'{done}')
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


def outside(name): return fixture(os.path.join('outside', name))
def largest(objs): return max(spread(objs)[0])


@case('files written by other programs (Maya, the FBX SDK, 3ds Max, MilkShape 3D, LightWave, MeshLab): each loads, what is wrong with it is named, and the repairs hold')
def _():
    from harness import reset
    # Maya 2017, a binary FBX that counts in centimetres: a 1 cm cube arrives with scale 0.01 and a turn on the object
    reset(); objs = intake.load(outside('maya_phong_cube.fbx')); o = objs[0]; rows = intake.report(objs, quiet=True)
    expect([x.name for x in objs] == ['pCube1'] and len(o.data.polygons) == 6, f'{[(x.name, x.type) for x in objs]}')
    must(rows, 'pCube1', 'scale is 0.01, 0.01, 0.01'); must(rows, 'pCube1', 'turned 90, 0, 0 degrees'); must(rows, 'pCube1', 'its own normals')
    before = world(objs); done, left = intake.clean(objs, quiet=True); expect(world(objs) == before and tuple(round(s, 6) for s in o.scale) == (1, 1, 1) and not said(left, 'pCube1', 'scale is') and not said(left, 'pCube1', 'turned'), f'{done}')
    near(max(o.dimensions), .01, 1e-5, 'side of the Maya cube after clean, metres')
    # the FBX SDK's own box: every side is cut off from the others
    reset(); objs = intake.load(outside('fbxsdk_box.fbx')); o = objs[0]; rows = intake.report(objs, quiet=True); twice(rows, 'root', 16); expect(not said(rows, 'root', 'open edges'), f'it is a closed box: {notes(rows, "root")}')
    intake.clean(objs, quiet=True); bm = bmesh.new(); bm.from_mesh(o.data); expect(len(bm.verts) == 8 and all(e.is_manifold and e.is_contiguous for e in bm.edges) and bm.calc_volume(signed=True) > 0, 'the box must come out closed, with its faces outward'); bm.free()
    # 3ds Max, a text FBX (version 7.7): Blender 5 reads it, and the six pictures its material names were never sent along
    reset(); objs = intake.load(outside('max_pbr_text.fbx')); rows = intake.report(objs, quiet=True); expect([x.name for x in objs if x.type == 'MESH'] == ['Box001'], f'{[x.name for x in objs]}')
    for pic in ('albedo', 'roughness', 'metalness', 'emission', 'opacity', 'normal'): must(rows, 'Box001', f'"{pic}.png"', 'is not there')
    # MilkShape 3D: a spider in centimetres, with faces turned, slivers, and its pictures named the Windows way (.\\name.jpg)
    reset(); objs = intake.load(outside('spider.obj')); rows = intake.report(objs, size=(1, 2.5), quiet=True)
    for words in (('10 edges between faces that point opposite ways',), ('56 faces with no area',), ('"drkwood2.jpg"', 'is not there')): must(rows, 'spider', *words)
    twice(rows, 'spider', 40)
    must(rows, intake.THE_SET, 'drawn in centimetres'); expect(not any(said(rows, 'spider', f'"{p}"', 'is not there') for p in ('SpiderTex.jpg', 'engineflare1.jpg', 'wal67ar_small.jpg')), 'the pictures that are there are found through a path written with a backslash')
    done, left = intake.clean(objs, size=(1, 2.5), quiet=True); near(largest(objs), 1.934, .002, 'largest side of the MilkShape spider after clean, metres')
    for gone in ('point opposite ways', 'no area', 'on top of each other', 'scale is', 'turned'): expect(not said(left, 'spider', gone), f'"{gone}" must be repaired: {notes(left, "spider")}')
    expect(any('on 2 open pieces' in d for d in done), f'its open pieces follow their larger part: {done}')
    # Max2Obj: a house of many parts that touch, with walls drawn twice, back to back, and twelve materials
    reset(); objs = intake.load(outside('regr01.obj')); o = objs[0]; rows = intake.report(objs, size=(10, 25), quiet=True); twins = _cards(o)
    for words in (('faces lie on another face that points the other way',), ('points on top of each other', 'cards are not counted'), ('where separate parts touch',), ('12 materials on one object',), ('copies of one another (Base, Sill)',)): must(rows, 'regr01', *words)
    must(rows, intake.THE_SET, 'drawn in centimetres'); edges3 = lambda: _three(o)
    was3 = edges3(); done, left = intake.clean(objs, size=(10, 25), quiet=True); near(largest(objs), 16.363, .01, 'largest side of the Max2Obj house after clean, metres')
    expect(edges3() <= was3, f'merging must not join parts along an edge of three faces: {was3} such edges before, {edges3()} after'); expect(not said(left, 'regr01', 'shared by more than two faces') and not said(left, 'regr01', 'no area'), f'{notes(left, "regr01")}')
    expect(_cards(o) >= twins and len(o.material_slots) == 10, f'the walls drawn twice keep both sides ({twins} faces before, {_cards(o)} after) and the copied materials are merged: {len(o.material_slots)} slots')
    # LightWave: two concave polygons, of 33 and 35 corners
    reset(); objs = intake.load(outside('concave_polygon.obj')); expect(len(objs) == 1 and sorted(len(p.vertices) for p in objs[0].data.polygons) == [33, 35], f'{[len(p.vertices) for p in objs[0].data.polygons]}')
    # a point cloud: nothing to repair, and its points are not "loose points" to delete
    reset(); objs = intake.load(outside('points.ply')); rows = intake.report(objs, quiet=True); must(rows, 'points', '4 points and no faces', 'point cloud'); expect(not said(rows, 'points', 'delete loose'), f'{notes(rows, "points")}')
    intake.clean(objs, quiet=True); expect(len(objs[0].data.vertices) == 4, 'clean must leave a point cloud as it is')
    # MeshLab's library (VCGLIB): one triangle with colours as decimals
    reset(); objs = intake.load(outside('float-color.ply')); expect(len(objs[0].data.polygons) == 1 and len(objs[0].data.color_attributes) == 1, f'{len(objs[0].data.polygons)} faces, {len(objs[0].data.color_attributes)} colour layers')
    # 3ds Max, a binary STL: fins where three faces share an edge
    reset(); objs = intake.load(outside('3DSMaxExport.STL')); rows = intake.report(objs, quiet=True); expect(len(objs[0].data.polygons) == 2000, f'{len(objs[0].data.polygons)}'); must(rows, '3DSMaxExport', '16 edges shared by more than two faces')
    # a text file saved two bytes a letter: Blender reads it as six faces without area and says nothing
    try: intake.load(outside('box_UTF16BE.obj')); expect(False, 'a UTF-16 OBJ must be refused')
    except ValueError as e: expect('UTF-16' in str(e) and 'plain text' in str(e), f'{e}')


@case('USD from Pixar\'s own library, PLY from trimesh, Alembic: each seeded fault is named and repaired, and what a cache drives is left alone')
def _():
    from harness import reset
    # the shed: centimetres and y up arrive as a scale and a turn on the parent, not on the meshes
    reset(); objs = intake.load(outside('pixar_shed.usda')); by = {o.name: o for o in objs}; rows = intake.report(objs, size=(3, 6), quiet=True)
    expect(sorted(by) == ['roof', 'shed', 'walls'] and by['shed'].type == 'EMPTY' and by['walls'].parent == by['shed'], f'{[(o.name, o.type) for o in objs]}')
    must(rows, 'shed', 'scale is 0.01, 0.01, 0.01', 'an empty that other things hang from'); must(rows, 'shed', 'turned 90, 0, 0 degrees')
    twice(rows, 'walls', 16); must(rows, 'walls', 'once those points are merged', '4 edges'); must(rows, 'walls', 'copies of one another (wood, wood_1)')
    must(rows, 'walls', 'material "planks" has a picture node with no picture in it', 'Base Color'); expect(not said(rows, 'roof', 'point opposite ways') and not said(rows, 'roof', 'on top of each other'), f'the roof sheet is right as it is: {notes(rows, "roof")}')
    expect(not notes(rows, intake.THE_SET), f'at 4.4 m it is the size it should be: {notes(rows, intake.THE_SET)}')
    up = round((by['roof'].matrix_world.to_3x3() @ by['roof'].data.polygons[0].normal).normalized().z)
    before = set(world(objs)); done, left = intake.clean(objs, size=(3, 6), quiet=True); expect(set(world(objs)) == before, 'no corner may move (the merged points are the same places, held once)'); expect(all(tuple(round(s, 6) for s in o.scale) == (1, 1, 1) and not intake._turned(o) for o in objs), 'turn and scale are applied all the way down')
    bm = bmesh.new(); bm.from_mesh(by['walls'].data); expect(len(bm.verts) == 8 and all(e.is_manifold and e.is_contiguous for e in bm.edges) and bm.calc_volume(signed=True) > 0, 'the walls come out closed and outward'); bm.free()
    expect(up == 1 and round(by['roof'].data.polygons[0].normal.z) == 1, f'the roof faced up ({up}) and still does'); expect([s.material.name for s in by['walls'].material_slots] == ['wood', 'planks'], f'{[s.material.name for s in by["walls"].material_slots]}')
    must(left, 'walls', 'picture node with no picture')
    # the bracket: millimetres, every triangle on its own, one side wound the other way
    reset(); objs = intake.load(outside('trimesh_bracket.ply')); o = objs[0]; rows = intake.report(objs, size=(.05, .2), quiet=True)
    twice(rows, 'trimesh_bracket', 28); must(rows, 'trimesh_bracket', 'once those points are merged', '4 edges'); must(rows, intake.THE_SET, 'drawn in millimetres')
    done, left = intake.clean(objs, size=(.05, .2), quiet=True); near(largest(objs), .08, 1e-5, 'largest side of the trimesh bracket after clean, metres')
    bm = bmesh.new(); bm.from_mesh(o.data); expect(len(bm.verts) == 8 and all(e.is_manifold and e.is_contiguous for e in bm.edges) and bm.calc_volume(signed=True) > 0, 'the bracket comes out closed and outward'); bm.free()
    # the tank: a lid that moves and a flag that changes shape arrive with no keys, driven by the file; the set must not be torn apart
    reset(); objs = intake.load(fixture('intake_tank.abc')); by = {o.name: o for o in objs}; rows = intake.report(objs, size=(1.5, 4), quiet=True)
    expect(sorted(by) == ['flag', 'lid', 'tank'] and not any(o.animation_data for o in objs), f'{sorted(by)}'); must(rows, 'lid', 'its place is read from the file at every frame'); must(rows, 'flag', 'its shape is read from the file at every frame')
    twice(rows, 'tank', 16); must(rows, 'tank', 'once those points are merged'); must(rows, intake.THE_SET, 'drawn in centimetres'); must(rows, intake.THE_SET, 'the scene reads intake_tank.abc at every frame')
    before = set(world(objs)); points = len(by['flag'].data.vertices); done, left = intake.clean(objs, size=(1.5, 4), quiet=True)
    expect(not any('scaled by' in d for d in done) and set(world(objs)) == before, f'with a lid and a flag on a cache the set is not scaled, or the tank would shrink away from them: {done}')
    must(left, intake.THE_SET, 'lid', 'is animated or read from a cache'); expect(len(by['flag'].data.vertices) == points and not any(d.startswith(('flag:', 'lid:')) for d in done), f'what a cache drives is not edited: {done}')
    expect(any(d.startswith('tank: merged 16 points') and 'turned its faces the same way' in d for d in done), f'the tank itself, which nothing drives, is repaired: {done}')
    bpy.context.scene.frame_set(10); near(by['lid'].matrix_world.translation.z, 180, .01, 'height of the lid at frame 10, still in the file\'s centimetres'); bpy.context.scene.frame_set(1)


def _cards(o):
    """How many faces lie on another face that points the other way."""
    bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); n = len(mesh_check.merge_map(bm, (max(o.dimensions) or 1) * 1e-5)[1]); bm.free(); return n


def _three(o):
    """Edges that more than two faces share."""
    bm = bmesh.new(); bm.from_mesh(o.data); n = sum(1 for e in bm.edges if len(e.link_faces) > 2); bm.free(); return n


def _mesh(name, verts, faces):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def _from_bm(name, bm):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


@case('a repair must not spoil: a two-sided card keeps both its faces, a floor keeps facing up beside a box that needed turning, an open sheet follows its larger part')
def _():
    from harness import reset
    from mathutils import Matrix
    reset(); q = [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)]
    # a leaf as engines want it: two faces on the same four places, wound opposite ways, each with its own points
    card = _mesh('leaf', q + q, [(0, 1, 2, 3), (7, 6, 5, 4)]); rows = intake.report([card], quiet=True)
    must(rows, 'leaf', '2 faces lie on another face that points the other way', 'two-sided cards'); expect(not said(rows, 'leaf', 'merge by distance') or said(rows, 'leaf', 'would remove one side'), f'a card must not be sent to merge by distance: {notes(rows, "leaf")}')
    expect(not said(rows, 'leaf', 'points on top of each other') and not said(rows, 'leaf', 'stray pieces'), f'its doubled points and its two pieces are what it is made of: {notes(rows, "leaf")}')
    done, left = intake.clean([card], quiet=True); expect(len(card.data.polygons) == 2 and len(card.data.vertices) == 8 and sorted(round(p.normal.y) for p in card.data.polygons) == [-1, 1], f'both sides must survive: {len(card.data.polygons)} faces, {done}')
    # the same card twice, facing the same way, is a plain duplicate and is merged
    dup = _mesh('twice', q + q, [(0, 1, 2, 3), (4, 5, 6, 7)]); must(intake.report([dup], quiet=True), 'twice', 'points on top of each other'); intake.clean([dup], quiet=True); expect(len(dup.data.polygons) == 1, 'a face drawn twice the same way round is one face')
    # a card that shares its place with nothing else, among split faces that do need merging
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.split_edges(bm, edges=bm.edges)
    for k in range(2):
        vs = [bm.verts.new((x, 3, z)) for x, z in ((0, 0), (1, 0), (1, 1), (0, 1))]; bm.faces.new(vs if k == 0 else vs[::-1])
    both = _from_bm('both', bm); done, left = intake.clean([both], quiet=True); expect(len(both.data.polygons) == 8 and len(both.data.vertices) == 16 and any('merged 16 points' in d for d in done), f'the box is closed (8 points) and the card keeps its 8: {len(both.data.vertices)} points, {done}')
    # a floor of one layer facing up, in one mesh with a box that has a face turned: only the box is touched
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bm.faces.ensure_lookup_table(); bm.faces[0].normal_flip()
    g = bmesh.ops.create_grid(bm, x_segments=3, y_segments=3, size=4); bmesh.ops.translate(bm, verts=g['verts'], vec=(0, 0, -.5)); room = _from_bm('room', bm)
    floor = lambda: {round(p.normal.z) for p in room.data.polygons if abs(p.center.z + .5) < 1e-4 and abs(p.center.x) > .6}
    expect(floor() == {1}, 'the floor starts facing up'); done, left = intake.clean([room], quiet=True); expect(floor() == {1}, f'the floor must go on facing up: {floor()}, {done}')
    b2 = bmesh.new(); b2.from_mesh(room.data); box = [f for f in b2.faces if abs(f.calc_center_median().z + .5) > 1e-4 or abs(f.calc_center_median().x) < .6]; expect(all(f.normal.dot(f.calc_center_median()) > 0 for f in box if len(f.edges) == 4 and max(abs(c) for c in f.calc_center_median()) <= .5001 and f.calc_area() < 1.01), 'the box faces outward'); b2.free()
    expect(any('4 edges lay between faces that disagreed' in d for d in done) and not any('open pieces' in d for d in done), f'{done}')
    # a curtain with one face of sixteen turned: the fifteen decide, wherever it hangs (recalculating alone follows where the origin is)
    for off in ((0, 0, 0), (5, 3, 2), (-4, 7, 1)):
        bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=4, y_segments=4, size=1); bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, 'X')); bmesh.ops.translate(bm, verts=bm.verts, vec=off)
        bm.faces.ensure_lookup_table(); bm.normal_update(); front = bm.faces[1].normal.copy(); bm.faces[5].normal_flip(); c = _from_bm('curtain', bm)
        done, left = intake.clean([c], quiet=True); expect({round(p.normal.dot(front)) for p in c.data.polygons} == {1}, f'at {off} the curtain must face the way fifteen of its sixteen faces did')
        expect(any('on 1 open pieces, which have no outside, the larger part decided the side' in d for d in done), f'{done}'); bpy.data.objects.remove(c)
    # a curtain whose faces agree is not touched at all, whichever way it faces
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=4, y_segments=4, size=1); bmesh.ops.reverse_faces(bm, faces=bm.faces); c = _from_bm('agreed', bm); done, left = intake.clean([c], keep=False, quiet=True)
    expect(not done and {round(p.normal.z) for p in c.data.polygons} == {-1}, f'an open sheet that agrees with itself has no fault: {done}')


@case('the meshes kept as they arrived: listed with what they weigh, never exported, left alone by a merge, removed by discard')
def _():
    import json, struct
    from harness import reset, out
    use('blender-textures'); import material_check
    reset(); a = _mesh('a', [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [(0, 1, 2, 3)]); a.rotation_euler.x = 1
    m1 = bpy.data.materials.new('paint'); m2 = bpy.data.materials.new('paint.001'); a.data.materials.append(m1); a.data.materials.append(m2)
    done, left = intake.clean([a], quiet=True); expect(any('kept 1 meshes as they arrived (1 faces)' in d and 'discard()' in d and 'double' in d for d in done), f'{done}')
    kept = bpy.data.meshes['a.as_imported']; expect(kept.users == 1 and kept.use_fake_user and not any(o.data == kept for o in bpy.data.objects), 'the kept mesh is on no object')
    done2, _ = intake.clean([a], quiet=True); expect(len([m for m in bpy.data.meshes if m.name.startswith('a')]) == 2 and not any('kept' in d for d in done2), f'a second clean keeps the first copy and makes no other: {[m.name for m in bpy.data.meshes]}, {done2}')
    expect([s.name for s in kept.materials] == ['paint', 'paint.001'] and material_check.merge([a], quiet=True) == [] and [s.name for s in kept.materials] == ['paint', 'paint.001'], 'a merge reads objects: the kept mesh keeps what it came with')
    path = out('kept.glb'); bpy.ops.export_scene.gltf(filepath=path, export_format='GLB')
    with open(path, 'rb') as f: f.read(12); n, _ = struct.unpack('<II', f.read(8)); doc = json.loads(f.read(n))
    expect([m['name'] for m in doc['meshes']] == ['a'], f'only the mesh in use is exported: {[m["name"] for m in doc["meshes"]]}')
    long = _mesh('n' * 250, [(0, 0, 0), (1, 0, 0), (1, 1, 0)], [(0, 1, 2)]); long.rotation_euler.x = 1; intake.clean([long], quiet=True); long.rotation_euler.x = 1; intake.clean([long], quiet=True)
    expect(len([m for m in bpy.data.meshes if m.name.startswith('nnn')]) == 2, f'a name at the limit still gets one copy, not one for each clean: {len([m for m in bpy.data.meshes if m.name.startswith("nnn")])}')
    on = bpy.data.objects.new('user', bpy.data.meshes[intake._kept_name(long.data)]); bpy.context.scene.collection.objects.link(on)
    expect(intake.discard([a]) == 1 and 'a.as_imported' not in bpy.data.meshes, 'discard for one object removes its copy'); expect(intake.discard() == 0 and intake._kept_name(long.data) in bpy.data.meshes, 'a kept mesh that an object now uses is not removed')
    bpy.data.objects.remove(on); expect(intake.discard() == 1, 'and it goes once nothing uses it')
    b3 = _mesh('b', [(0, 0, 0), (1, 0, 0), (1, 1, 0)], [(0, 1, 2)]); b3.rotation_euler.x = 1; done, _ = intake.clean([b3], keep=False, quiet=True); expect('b.as_imported' not in bpy.data.meshes and not any('kept' in d for d in done), 'keep=False keeps nothing')


@case('pictures that are there are not called missing: generated, packed with its file gone, tiles; a tile whose file is gone is named')
def _():
    import tempfile
    from harness import reset
    reset(); tmp = tempfile.mkdtemp()
    def saved(name, px=64):
        im = bpy.data.images.new('tmp', px, px); im.filepath_raw = os.path.join(tmp, name); im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im); return os.path.join(tmp, name)
    def wearing(name, img):
        o = _mesh(name, [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [(0, 1, 2, 3)]); o.data.uv_layers.new(); m = bpy.data.materials.new(name); m.use_nodes = True
        t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img; o.data.materials.append(m); return o
    gen = wearing('generated', bpy.data.images.new('gen', 64, 64))
    p = saved('pic.png'); im = bpy.data.images.load(p); im.pack(); os.remove(p); packed = wearing('packed', im)
    fresh = wearing('unread', bpy.data.images.load(saved('late.png')))                      # loaded lazily: nothing has read its pixels yet
    for t in (1001, 1002): saved(f'tile.{t}.png')
    u = bpy.data.images.load(os.path.join(tmp, 'tile.1001.png')); u.source = 'TILED'; u.filepath = os.path.join(tmp, 'tile.<UDIM>.png'); u.tiles.new(tile_number=1002); tiles = wearing('tiles', u)
    rows = intake.report([gen, packed, fresh, tiles], quiet=True)
    for name in ('generated', 'packed', 'unread', 'tiles'): expect(not said(rows, name, 'not there'), f'{name} has its picture: {notes(rows, name)}')
    os.remove(os.path.join(tmp, 'tile.1002.png')); rows = intake.report([tiles], quiet=True); must(rows, 'tiles', 'made of tiles', '1002', 'not there'); expect(not said(rows, 'tiles', '1001,'), '1001 is still there')
    gone = bpy.data.images.load(saved('gone.png')); os.remove(os.path.join(tmp, 'gone.png')); must(intake.report([wearing('lost', gone)], quiet=True), 'lost', 'is not there')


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


@case('the inner wall of a hollow stays facing inward; a model that came inside out with a hollow in it looks like a room, and is left and told')
def _():
    def ball(r, inward): bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=r); o = bpy.context.object; inward and o.data.flip_normals(); return o
    def volume(o): bm = bmesh.new(); bm.from_mesh(o.data); v = bm.calc_volume(signed=True); bm.free(); return v
    for whole in (False, True):
        a, c = ball(.03, whole), ball(.025, not whole)
        for o in bpy.context.view_layer.objects: o.select_set(o in (a, c))
        bpy.context.view_layer.objects.active = a; bpy.ops.object.join(); want = abs(volume(a)); intake.clean([a], quiet=True)
        if whole: near(volume(a) / want, -1, 1e-3, 'left as it came'); expect(any('flip_normals' in n for n in dict(intake.report([a], quiet=True))[a.name]), 'the report says how to turn it'); a.data.flip_normals(); intake.clean([a], quiet=True)
        near(volume(a) / want, 1, 1e-3, f'share of the material kept{", from inside out" if whole else ""}')

def _ball(r, inward=False, at=(0, 0, 0)):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=r); o = bpy.context.object; o.data.transform(Matrix.Translation(at))
    if inward: o.data.flip_normals()
    return o
def _one(*objs):
    bpy.context.view_layer.update()                        # an object linked by hand is not in the view layer before this, and the join would leave it out
    for o in bpy.context.view_layer.objects: o.select_set(o in objs)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); return objs[0]
def _faces_in(o):
    """'out' or 'in' for each connected piece, the largest first."""
    bm = bmesh.new(); bm.from_mesh(o.data); v = sorted((intake._volume(p) for p in mesh_check.face_islands(bm)), key=abs, reverse=True); bm.free(); return ['in' if x < 0 else 'out' for x in v]
def _told(o, *words): return [n for n in dict(intake.report([o], quiet=True))[o.name] if any(w in n for w in words or ('inside another',))]
def _cube(lo, hi, inward=False, drop=()):
    v = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]; f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new('cube'); me.from_pydata(v, [], [q for i, q in enumerate(f) if i not in drop]); o = bpy.data.objects.new('cube', me); bpy.context.collection.objects.link(o)
    if inward: me.flip_normals()
    return o
def _mug(wall):
    """A closed piece one metre wide and open at the top: a wall, a rim and a floor."""
    w = wall; v = [(x, y, z) for a, z in ((.5, 0), (.5, 1), (.5 - w, 1), (.5 - w, w)) for x, y in ((-a, -a), (a, -a), (a, a), (-a, a))]
    f = [(3, 2, 1, 0), (12, 13, 14, 15)] + [(4 * k + i, 4 * k + (i + 1) % 4, 4 * k + 4 + (i + 1) % 4, 4 * k + 4 + i) for k in range(3) for i in range(4)]
    me = bpy.data.meshes.new('mug'); me.from_pydata(v, [], f); o = bpy.data.objects.new('mug', me); bpy.context.collection.objects.link(o); return o


@case('a ball in a ball: a hollow is named and left, a lump is named, and inside="hollow" turns pieces by how many are around them')
def _():
    o = _one(_ball(.05), _ball(.03, True)); t = _told(o); expect(len(t) == 1 and '1 closed piece lies whole' in t[0] and 'faces inward: a hollow' in t[0] and '320 faces, 22 %' in t[0], f'a hollow is told with its size: {t}')
    done, _ = intake.clean([o], quiet=True); expect(_faces_in(o) == ['out', 'in'] and not any('turned' in d for d in done), f'a hollow is left alone: {done}')
    for word, want in (('keep', ['out', 'out']), ('hollow', ['out', 'in'])):
        o = _one(_ball(.05), _ball(.03)); t = _told(o); expect(len(t) == 1 and 'the way a solid does' in t[0], f'a lump is told: {t}')
        intake.clean([o], quiet=True, inside=word); expect(_faces_in(o) == want, f'inside={word}: {_faces_in(o)}')
    o = _one(_ball(.05), _ball(.04), _ball(.03)); t = _told(o); expect(len(t) == 1 and '1 closed piece lies' in t[0] and 'the way a solid does' in t[0], f'of three solids in each other only the middle one faces the wrong way: {t}')
    intake.clean([o], quiet=True, inside='hollow'); expect(_faces_in(o) == ['out', 'in', 'out'], f'outward and inward by turns: {_faces_in(o)}'); t = _told(o); expect(len(t) == 1 and 'something solid' in t[0], f'and now they are told as a hollow with a core in it: {t}')
    intake.clean([o], quiet=True, inside='hollow'); expect(_faces_in(o) == ['out', 'in', 'out'], 'a second call changes nothing')
    o = _one(_ball(.05), _ball(.03, True, (.2, 0, 0))); intake.clean([o], quiet=True); expect(_faces_in(o) == ['out', 'out'], 'beside each other, the one that is inside out is turned')


@case('a ball half out of another is not inside it, and one that breaks through the wall is told and left')
def _():
    for word in intake.INSIDE:
        o = _one(_ball(.05), _ball(.03, False, (.05, 0, 0))); expect(not _told(o), f'half out is not inside: {_told(o)}'); intake.clean([o], quiet=True, inside=word); expect(_faces_in(o) == ['out', 'out'], f'half out stays as it is with inside={word}')
        o = _one(_ball(.05), _ball(.03, True, (.0205, 0, 0))); t = _told(o); expect(len(t) == 1 and 'through its wall' in t[0], f'a piece through the wall is told, and not as a hollow: {t}')
        intake.clean([o], quiet=True, inside=word); expect(_faces_in(o) == ['out', 'in'], f'through the wall: left with inside={word}, got {_faces_in(o)}')
    for k in (.029, -.029): o = _one(_ball(.05), _ball(.014, at=(k, k, k))); expect(not _told(o), f'a small ball half out on the diagonal, where it is still inside the box of the large one, on whichever side its first face lies: {_told(o)}')
    for word in ('keep', 'hollow'):
        o = _one(_ball(.05), _ball(.03, False, (.0205, 0, 0))); intake.clean([o], quiet=True, inside=word); expect(_faces_in(o) == ['out', 'out'], f'a solid through the wall is not turned into a hollow by inside={word}')
    o = _one(_ball(.05), _ball(.03, True, (.05, 0, 0))); expect(not _told(o), 'half out and inside out'); intake.clean([o], quiet=True); expect(_faces_in(o) == ['out', 'out'], 'a button that is inside out and half in the coat is turned outward')


@case('texture seams and leaves of two faces: a hollow is found in a mesh cut open along its seams, and a leaf inside is no hollow')
def _():
    o = _one(_ball(.05), _ball(.03, True)); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if e.index % 3 == 0]); bm.to_mesh(o.data); bm.free()
    t = _told(o); expect(len(t) == 1 and 'a hollow' in t[0] and '320 faces' in t[0], f'found before anything is merged: {t}')
    bm = bmesh.new(); q = [bm.verts.new(p) for p in ((0, 0, 0), (.01, 0, 0), (.01, .01, 0), (0, .01, 0))]; bm.faces.new(q); bm.faces.new([bm.verts.new(v.co) for v in reversed(q)]); me = bpy.data.meshes.new('leaf'); bm.to_mesh(me); bm.free()
    leaf = bpy.data.objects.new('leaf', me); bpy.context.collection.objects.link(leaf); o = _one(_ball(.05), leaf); expect(not _told(o), f'a leaf holds no room: {_told(o)}')
    me = bpy.data.meshes.new('speck'); me.from_pydata([(0, 0, 0)] * 3, [], [(0, 1, 2)]); expect(intake._within(bpy.data.objects.new('speck', me)) == [], 'a mesh of one face without size is no error')
    o = _one(_ball(.6), _cube((-.5, 0, 0), (.5, .0001, .0001))); t = _told(o); expect(len(t) == 1 and '6 faces' in t[0], f'a hair a tenth of a millimetre thick is no leaf: {t}')


def _mat(kind):
    m = bpy.data.materials.new(kind); t = m.node_tree; p = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED'); end = t.get_output_node('ALL').inputs['Surface']
    def shader(name, tree=t): return tree.nodes.new(name)
    if kind == 'glass': p.inputs['Transmission Weight'].default_value = 1
    if kind == 'cut out': t.links.new(t.nodes.new('ShaderNodeTexImage').outputs['Alpha'], p.inputs['Alpha'])
    if kind == 'keyed': p.inputs['Alpha'].keyframe_insert('default_value', frame=1); p.inputs['Alpha'].default_value = 0; p.inputs['Alpha'].keyframe_insert('default_value', frame=20); bpy.context.scene.frame_set(1)
    if kind == 'driven': p.inputs['Alpha'].driver_add('default_value').driver.expression = '1'
    if kind == 'culled': m.use_backface_culling = True
    if kind == 'fog': t.links.remove(end.links[0]); t.links.new(shader('ShaderNodeVolumePrincipled').outputs[0], t.get_output_node('ALL').inputs['Volume'])
    plain = {'transparent': 'ShaderNodeBsdfTransparent', 'refraction': 'ShaderNodeBsdfRefraction', 'glass shader': 'ShaderNodeBsdfGlass', 'portal': 'ShaderNodeBsdfRayPortal', 'specular': 'ShaderNodeEeveeSpecular', 'translucent': 'ShaderNodeBsdfTranslucent',
             'matt': 'ShaderNodeBsdfDiffuse', 'glow': 'ShaderNodeEmission', 'metal': 'ShaderNodeBsdfMetallic'}
    if kind in plain: n = shader(plain[kind]); t.links.new(n.outputs[0], end); kind == 'specular' and setattr(n.inputs['Transparency'], 'default_value', .9)
    if kind.startswith('mix'): n = shader('ShaderNodeMixShader'); t.links.new(p.outputs[0], n.inputs[1]); t.links.new(shader('ShaderNodeBsdfTransparent' if 'clear' in kind else 'ShaderNodeBsdfDiffuse').outputs[0], n.inputs[2]); t.links.new(n.outputs[0], end)
    if kind.startswith('group'):
        g = bpy.data.node_groups.new('shade', 'ShaderNodeTree'); g.interface.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader'); g.links.new(shader('ShaderNodeBsdfTransparent' if 'clear' in kind else 'ShaderNodeBsdfDiffuse', g).outputs[0], shader('NodeGroupOutput', g).inputs[0])
        n = shader('ShaderNodeGroup'); n.node_tree = g; r = shader('NodeReroute'); t.links.new(n.outputs[0], r.inputs[0]); t.links.new(r.outputs[0], end)
    if kind == 'unplugged': shader('ShaderNodeBsdfGlass')
    if kind == 'waxy': p.inputs['Subsurface Weight'].default_value = 1
    if kind == 'wax': t.links.new(shader('ShaderNodeSubsurfaceScattering').outputs[0], end)
    if kind in ('pulled in', 'bumped'): t.links.new(shader('ShaderNodeDisplacement').outputs[0], t.get_output_node('ALL').inputs['Displacement']); m.displacement_method = 'BUMP' if kind == 'bumped' else 'DISPLACEMENT'
    if kind == 'feels': t.links.new(shader('ShaderNodeAmbientOcclusion').outputs[0], p.inputs['Base Color'])
    if kind == 'keyed group':
        g = bpy.data.node_groups.new('shade', 'ShaderNodeTree'); g.interface.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader'); q = shader('ShaderNodeBsdfPrincipled', g); g.links.new(q.outputs[0], shader('NodeGroupOutput', g).inputs[0])
        q.inputs['Alpha'].keyframe_insert('default_value', frame=1); n = shader('ShaderNodeGroup'); n.node_tree = g; t.links.new(n.outputs[0], end)
    if kind == 'keyed material': m.keyframe_insert('diffuse_color', frame=1)
    if kind == 'strip':
        p.inputs['Alpha'].keyframe_insert('default_value', frame=1); ad = t.animation_data; act = ad.action; ad.action = None; ad.nla_tracks.new().strips.new('fade', 1, act)
    if kind == 'one engine': two = shader('ShaderNodeOutputMaterial'); two.target = 'EEVEE'; t.links.new(shader('ShaderNodeBsdfTransparent').outputs[0], two.inputs['Surface']); t.get_output_node('CYCLES').target = 'CYCLES'
    if kind == 'muted': p.mute = True
    if kind == 'muted link': end.links[0].is_muted = True
    if kind == 'long mix':
        last = p.outputs[0]
        for _ in range(16): n = shader('ShaderNodeMixShader'); t.links.new(last, n.inputs[1]); t.links.new(last, n.inputs[2]); last = n.outputs[0]
        t.links.new(last, end)
    return m
def _nest(*kinds, inward=()):
    objs = [_ball(.05 - .01 * i, i in inward) for i in range(len(kinds))]
    for o, k in zip(objs, kinds): o.data.materials.append(_mat(k))
    return _one(*objs)


@case('inside="remove" deletes what is never seen, and leaves what glass, a modifier or a doubt may show')
def _():
    import time; m = _mat('long mix'); t = time.perf_counter(); intake._opaque(m); t = time.perf_counter() - t; expect(t < .5, f'{t:.1f} s for 16 mixes in a row: each node is asked once')
    nested = _nest
    for kinds, left in ((('plain', 'plain'), 1), (('glass', 'plain'), 2), (('cut out', 'plain'), 2), (('glass', 'plain', 'plain'), 2), (('plain', 'glass', 'plain'), 1)):
        o = nested(*kinds); done, _ = intake.clean([o], quiet=True, inside='remove'); n = len(_faces_in(o)); expect(n == left and len({v for p in o.data.polygons for v in p.vertices}) == len(o.data.vertices), f'{kinds}: {left} pieces are left, not {n}: {done}')
        expect(any('never seen' in d for d in done) == (left < len(kinds)) and any('see-through' in d for d in done) == (kinds[0] != 'plain'), f'{kinds}: what was deleted and what was left is said: {done}')
    for kind in ('transparent', 'refraction', 'glass shader', 'portal', 'specular', 'translucent', 'fog', 'keyed', 'driven', 'mix clear', 'group clear', 'waxy', 'wax', 'pulled in', 'feels', 'keyed group', 'keyed material', 'strip', 'one engine', 'muted', 'muted link'): o = nested(kind, 'plain'); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2, f'{kind}: one may see through it, so what is inside stays')
    for kind in ('matt', 'glow', 'metal', 'mix', 'group', 'unplugged', 'culled', 'bumped', 'long mix'): o = nested(kind, 'plain'); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 1, f'{kind}: nothing shows through it, so what is inside goes')
    for middle, left in (('plain', 2), ('culled', 3)): o = nested('glass', middle, 'plain', inward=(1, 2)); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == left, f'a {middle} wall that faces inward, in glass: {left} are left, not {len(_faces_in(o))}')
    o = nested('glass', 'plain'); o.data.materials.pop(); o.data.polygons.foreach_set('material_index', [5] * len(o.data.polygons)); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2, 'faces whose number is past the last slot are drawn with the last one, which is glass')
    o = nested('plain', 'plain'); o.data.materials.append(_mat('glass')); o.data.polygons[7].material_index = 2; intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2, 'one window is enough to look in')
    o = _one(_ball(.05), _ball(.03)); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 1, 'without a material it renders in plain grey')
    o = nested('plain', 'plain'); o.modifiers.new('mouth', 'ARMATURE'); done, _ = intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2 and any('mouth' in d for d in done), f'a modifier may open it: {done}')
    o = nested('plain', 'plain'); o.modifiers.new('shine', 'WEIGHTED_NORMAL'); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 1, 'a modifier that moves no point shows nothing')
    for kind in ('SUBSURF', 'DISPLACE', 'NODES', 'SOLIDIFY'): o = nested('plain', 'plain'); o.modifiers.new('m', kind); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2, f'{kind} moves points, so what is inside stays')
    o = nested('plain', 'plain'); rig = bpy.data.objects.new('rig', bpy.data.armatures.new('rig')); bpy.context.collection.objects.link(rig); o.parent, o.parent_type = rig, 'ARMATURE'; done, _ = intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2 and any('the rig rig' in d for d in done), f'bones may open it: {done}')
    try: intake.clean([o], quiet=True, inside='delete'); expect(False, 'an unknown word must be refused')
    except ValueError as e: expect('keep, hollow, remove' in str(e), str(e))

def _skin(n=80, missing=()):
    """A closed box whose every side is a grid of its own with its own piece of the texture, as a .glb stores a model: points doubled along the seams."""
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); k = 0
    for axis in range(3):
        for side in (-1, 1):
            def at(i, j): p = [0, 0, 0]; p[axis] = side; p[(axis + 1) % 3] = -1 + 2 * i / n; p[(axis + 2) % 3] = (-1 + 2 * j / n) * side; return p
            grid = [[bm.verts.new(at(i, j)) for j in range(n + 1)] for i in range(n + 1)]
            for i in range(n):
                for j in range(n):
                    if (axis, side, i, j) in missing: continue
                    f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
                    for l, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))): l[uv].uv = ((k % 3 + .1 + .8 * a / n) / 3, (k // 3 + .1 + .8 * b / n) / 2)
            k += 1
    me = bpy.data.meshes.new('skin'); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('skin', me); bpy.context.collection.objects.link(o); return o
def _says(o, word, **k): return [n for r in mesh_check.check([o], quiet=True, **k)[0] if r[0] == o.name for n in r[2] if word in n]


@case('texture seams are not holes: a closed skin written to .glb and loaded has none, a face taken out leaves one, a real stray face is still found')
def _():
    def through(o, name):
        path = os.path.join(HERE, 'out', name); os.makedirs(os.path.dirname(path), exist_ok=True); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.export_scene.gltf(filepath=path, use_selection=True); return next(x for x in intake.load(path) if x.type == 'MESH')
    o = through(_skin(6), 'seams.glb'); split = len(o.data.vertices) - len({tuple(v.co) for v in o.data.vertices}); expect(split > 50, f'the file splits the seams: {split}')
    expect(not _says(o, 'open edges') and not _says(o, 'stray') and not _says(o, 'on top of each other'), f'a closed skin with seams: {_says(o, "")}'); t = _says(o, 'texture seam'); expect(len(t) == 1 and t[0].startswith(f'{split} points') and t[0].severity == 'note', f'the split points are told as what they are: {t}')
    expect(not _says(o, 'meant to be closed', closed=True), f'and it counts as closed: {_says(o, "", closed=True)}')
    o = through(_skin(6, missing={(0, 1, 0, 0)}), 'seams_hole.glb'); t = _says(o, 'open edges'); expect(len(t) == 1 and t[0].startswith('4 open edges'), f'one face missing beside a seam: {t}'); expect(_says(o, '4 open edges in a thing that is meant to be closed', closed=True), 'and with closed=True it is a must fix')
    a = _skin(6); bm = bmesh.new(); bm.from_mesh(a.data); bm.faces.new([bm.verts.new(p) for p in ((3, 0, 0), (3.1, 0, 0), (3, .1, 0))]); bm.to_mesh(a.data); bm.free(); t = _says(a, 'stray'); expect(len(t) == 1 and t[0].startswith('1 stray'), f'one stray face among the seams: {t}')
    o = _skin(6); o.data.uv_layers.remove(o.data.uv_layers[0]); expect(_says(o, 'on top of each other') and not _says(o, 'texture seam'), f'without a reason for the split they are plain doubles: {_says(o, "")}')
    o = _skin(6); o.modifiers.new('soft', 'SUBSURF'); expect(_says(o, 'open edges'), 'under a subdivision the seams do gape')


def _split(*boxes, uv=True):
    """Boxes of six loose sides in one mesh, each side with its own piece of the texture. A box: dict(at, flip (that many sides turned round), drop, shift (of the texture), split)."""
    bm = bmesh.new(); L = bm.loops.layers.uv.verify() if uv else None
    for b in boxes:
        vs = bmesh.ops.create_cube(bm, size=2, matrix=Matrix.Translation(b.get('at', (0, 0, 0))))['verts']; fs = sorted({f for v in vs for f in v.link_faces}, key=lambda f: tuple(f.calc_center_median()))
        if b.get('split', True): bmesh.ops.split_edges(bm, edges=list({e for f in fs for e in f.edges}))
        if uv:
            for k, f in enumerate(fs):
                for j, l in enumerate(f.loops): l[L].uv = (.15 * k + .1 * (j in (1, 2)) + b.get('shift', 0), .1 * (j in (2, 3)))
        bmesh.ops.reverse_faces(bm, faces=fs[:b.get('flip', 0)]); bmesh.ops.delete(bm, geom=fs[:b.get('drop', 0)], context='FACES')
    return _placed(bm)


def _loose(o): bm = bmesh.new(); bm.from_mesh(o.data); [bm.verts.new((.5, .5, .5)) for _ in range(5)]; bm.to_mesh(o.data); bm.free()


def _placed(bm):
    me = bpy.data.meshes.new('it'); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('it', me); bpy.context.collection.objects.link(o); bpy.context.view_layer.update(); return o


@case('a split skin with some sides turned round is told as that, and not as inside out')
def _():
    for n, edges in ((0, 0), (1, 4), (3, 6), (4, 6), (5, 4), (6, 0)):
        o = _split(dict(flip=n)); t = _says(o, 'once those points are merged'); expect(len(t) == bool(edges) and all(f'{edges} edges' in x for x in t), f'{n} sides turned: {t}'); expect(len(_says(o, 'inside out')) == (n == 6), f'{n} sides turned: {_says(o, "inside out")}')


@case('modifiers: a hole is told as a hole, a seam only where they pull it apart, and the sides of a skin are never told as stray')
def _():
    def with_(*kinds, **k):
        o = _split(dict(**k))
        for kind in kinds: o.modifiers.new(kind, kind)
        bpy.context.view_layer.update(); return o
    for kind in ('WEIGHTED_NORMAL', 'TRIANGULATE', 'WELD', 'EDGE_SPLIT', 'DECIMATE', 'NODES', 'ARMATURE', 'BEVEL', 'ARRAY'):
        o = with_(kind); expect(not _says(o, 'open edges') and not _says(o, 'open edges', closed=True) and not _says(o, 'stray') and not _says(o, 'pull'), f'{kind} on a closed skin: {_says(o, "")}')
        o = with_(kind, drop=1); expect(_says(o, '4 open edges: fine') and not _says(o, 'stray') and not _says(o, 'pull'), f'{kind} on a skin with a hole: {_says(o, "")}')
    for kind in ('SUBSURF', 'DISPLACE'):
        for drop in (0, 1): o = with_(kind, drop=drop); expect(_says(o, 'pull the texture seams apart') and len(_says(o, '4 open edges: fine')) == drop and not _says(o, 'stray'), f'{kind}, {drop} sides missing: {_says(o, "")}')
        t = _says(with_(kind), '', closed=True); expect(any('pull' in x and x.severity == 'must fix' for x in t) and not any('meant to be closed' in x for x in t), f'{kind}: the hole is a seam, so the advice is not to fill it: {t}')
        t = _says(with_(kind, drop=1), '', closed=True); hole = 8 if kind == 'SUBSURF' else 4; expect(any('pull' in x for x in t) and any(f'{hole} open edges in a thing' in x for x in t), f'{kind}: both the seams and the hole: {t}')
        expect(not _says(with_('WELD', kind), 'pull'), f'a Weld before {kind} closes the seams')
    o = with_('SUBSURF'); m = o.modifiers[0]; m.show_viewport = False; bpy.context.view_layer.update(); expect(_says(o, 'in renders the modifiers pull'), 'one that is on in renders only is told too'); m.show_render = False; bpy.context.view_layer.update(); expect(not _says(o, 'pull'), 'one that is off is not')
    o = _split(dict(drop=1, split=False)); o.data.transform(Matrix.Translation((1, 0, 0))); m = o.modifiers.new('half', 'MIRROR'); m.use_mirror_merge = False; bpy.context.view_layer.update(); expect(_says(o, 'meant to be closed', closed=True), 'the halves of a mirror lie on each other and are not merged'); m.use_mirror_merge = True; bpy.context.view_layer.update(); expect(not _says(o, 'meant to be closed', closed=True), f'merged they are closed: {_says(o, "", closed=True)}')
    t = _says(with_('BEVEL'), 'texture seam'); expect(len(t) == 1 and t[0].severity == 'should fix' and 'bevel passes over' in t[0], f'a bevel does nothing on a split edge: {t}')
    t = mesh_check.printable(_split({}), quiet=True); expect(any('texture seams' in n for n in t) and not any('Fill the holes' in n for n in t), f'a print of a split skin: merge first: {t}')


@case('modifiers: a hole under a subdivision is one hole at every level, and a Weld before a subdivision closes the seams also where it runs in renders only')
def _():
    for levels in (1, 2, 3):
        o = _split(dict(drop=1)); o.modifiers.new('weld', 'WELD'); m = o.modifiers.new('soft', 'SUBSURF'); m.levels = levels; expect(_says(o, '4 open edges: fine') and not _says(o, 'pull'), f'level {levels}, with the seams welded: {_says(o, "")}')
        o = _split(dict(drop=1, split=False)); _loose(o); m = o.modifiers.new('soft', 'SUBSURF'); m.levels = levels; expect(_says(o, '4 open edges: fine') and not _says(o, 'pull'), f'level {levels}, a skin without a seam and some doubled points: {_says(o, "")}')
    o = _split(dict(drop=1)); o.modifiers.new('weld', 'WELD'); m = o.modifiers.new('soft', 'SUBSURF'); m.show_viewport = False; expect(not _says(o, 'pull'), 'on in renders only, after a Weld')
    m.subdivision_type = 'SIMPLE'; o.modifiers.remove(o.modifiers[0]); expect(not _says(o, 'pull'), 'a simple subdivision moves no point')
    m.subdivision_type = 'CATMULL_CLARK'; m.render_levels = 0; expect(not _says(o, 'pull'), 'level 0 in renders'); m.show_viewport = True; m.levels = 0; m.render_levels = 2; expect(_says(o, 'in renders'), 'level 0 in the window, 2 in renders')
    bm = bmesh.new()
    for x, side in ((0, 1), (2.0004, -1)): vs = bmesh.ops.create_cube(bm, size=2, matrix=Matrix.Translation((x, 0, 0)))['verts']; bm.normal_update(); bmesh.ops.delete(bm, geom=[f for f in {f for v in vs for f in v.link_faces} if f.normal.x * side > .5], context='FACES_ONLY')
    apart = _placed(bm); _by(apart, 'TRIANGULATE'); t = _says(apart, 'open edges', closed=True); expect(len(t) == 1 and t[0].startswith('8 '), f'two open boxes 0.4 mm apart, mouth to mouth: {t}')
    m.show_viewport = True; m.subdivision_type = 'CATMULL_CLARK'; expect(_says(o, 'pull'), 'without the Weld it does pull')


def _solid(name, size, at): bm = bmesh.new(); bmesh.ops.create_cube(bm, size=size, matrix=Matrix.Translation(at)); o = _placed(bm); o.name = name; return o


def _by(o, kind, **k):
    m = o.modifiers.new(kind.lower(), kind)
    for key, v in k.items(): setattr(m, key, v)
    bpy.context.view_layer.update(); return m


@case('what the modifiers do to the seams is measured on a merged copy: mirror, boolean, solidify, mask, array, bevel, weld', slow=True)
def _():
    def half(): o = _split(dict(drop=1)); o.data.transform(Matrix.Translation((1, 0, 0))); return o
    o = half(); _by(o, 'MIRROR'); _by(o, 'SUBSURF'); t = _says(o, ''); expect(any('pull the texture seams' in x for x in t) and not any('ill it' in x or 'open edges are left' in x for x in t), f'a mirrored half: {t}')
    intake.clean([o], quiet=True); expect(not _says(o, 'open edges') and not _says(o, 'pull'), f'after clean: {_says(o, "")}')
    hole = _split({}); _by(hole, 'BOOLEAN', object=_solid('cutter', 1, (1, 0, 0)), solver='FLOAT'); expect(not _says(hole, 'boolean') and not _says(hole, 'pull'), f'a cut that works: {_says(hole, "")}'); _by(hole, 'SUBSURF'); t = _says(hole, ''); expect(any('pull' in x for x in t) and not any('ill it' in x for x in t), f'a cut and a subdivision: {t}')
    for solver in ('MANIFOLD', 'EXACT'):
        o = _split({}); _by(o, 'BOOLEAN', object=bpy.data.objects['cutter'], solver=solver); t = _says(o, 'the boolean fails'); expect(len(t) == (solver == 'MANIFOLD') and all(x.severity == 'must fix' and 'Merge' in x for x in t), f'{solver} on split points: {t}')
        intake.clean([o], quiet=True); expect(not _says(o, 'boolean') and not _says(o, 'nothing is left'), f'{solver} on the merged mesh: {_says(o, "")}')
    o = _solid('gone', .2, (1, 0, 0)); _by(o, 'BOOLEAN', object=bpy.data.objects['cutter']); expect(_says(o, 'nothing is left of it'), f'a box inside its cutter: {_says(o, "")}')
    for thick, offset in ((.2, 1), (.2, -1)): o = _split({}); _by(o, 'SOLIDIFY', thickness=thick, offset=offset); expect(_says(o, '6 pieces, where the merged mesh has 2'), f'six slabs: {_says(o, "")}')
    o = _split(dict(drop=1)); _by(o, 'WIREFRAME', thickness=.1); expect(_says(o, 'pull') and _says(o, '4 open edges: fine'), f'a wireframe of a box with a hole: {_says(o, "")}')
    o = _split({}); g = o.vertex_groups.new(name='g'); g.add(list(o.data.polygons[0].vertices), 1, 'REPLACE'); _by(o, 'MASK', vertex_group='g', invert_vertex_group=True); expect(not _says(o, 'pull') and _says(o, '4 open edges in a thing', closed=True), f'a mask that opens it: {_says(o, "", closed=True)}')
    def sheet(ink=False):
        bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=3, y_segments=3, size=1); [bm.verts.new((0, 0, .1)) for _ in range(2)]
        if ink: L = bm.faces.layers.int.new('ink_shell'); f = bm.faces.new([bm.verts.new(p) for p in ((3, 0, 0), (4, 0, 0), (3, 1, 0))]); f[L] = 1
        return _placed(bm)
    for ink in (False, True):
        o = sheet(ink); _by(o, 'ARRAY', count=3); _by(o, 'SUBSURF', levels=2); expect(not _says(o, 'pull'), f'a sheet without a seam, ink {ink}: {_says(o, "")}')
    o = _split({}); m = _by(o, 'DISPLACE', strength=0); m.show_viewport = False; expect(not _says(o, 'pull'), 'a displacement of nothing')
    for how, warned in (({}, True), (dict(limit_method='WEIGHT'), False)):
        o = _split({}); _by(o, 'BEVEL', width=.1, **how); expect(bool(_says(o, 'bevel passes')) == warned, f'a bevel {how}: {_says(o, "")}')
    o.modifiers[0].limit_method = 'NONE'; o.modifiers[0].show_viewport = False; expect(_says(o, 'bevel passes'), 'a bevel that is on in renders'); o.modifiers[0].show_render = False; expect(not _says(o, 'bevel passes'), 'a bevel that is off')
    o = _split({}); _by(o, 'WELD'); _by(o, 'BEVEL', width=.1); expect(not _says(o, 'bevel passes'), 'a bevel after a Weld'); o = _split(dict(drop=1)); _by(o, 'WELD', mode='CONNECTED'); _by(o, 'SUBSURF'); expect(_says(o, 'pull'), 'a Weld of connected points only joins no seam')
    o = _split(dict(drop=1)); _by(o, 'SUBSURF'); expect(_says(o, '32 open edges: the modifiers pull'), f'the hole is not counted with the seams: {_says(o, "")}')
    names = [len(x) for x in (bpy.data.objects, bpy.data.meshes, bpy.data.scenes)]; _says(o, ''); _says(half(), ''); expect([len(bpy.data.objects) - 1, len(bpy.data.meshes) - 1, len(bpy.data.scenes)] == names, 'something of the trial is left behind')


@case('a leaf on the rim of an opening does not close it, and no order of the faces changes what is told', slow=True)
def _():
    import random
    def card(bm, a, b, out, h=.4): pts = [Vector(a), Vector(b), Vector(b) + Vector(out) * h, Vector(a) + Vector(out) * h]; [bm.faces.new([bm.verts.new(p) for p in q]) for q in (pts, pts[::-1])]
    bm = bmesh.new(); ring = [[Vector((math.cos(k * math.pi / 6), math.sin(k * math.pi / 6), z)) for k in range(12)] for z in (0, 1)]; v = [[bm.verts.new(p) for p in x] for x in ring]
    for k in range(12):
        j = (k + 1) % 12; bm.faces.new((v[0][k], v[0][j], v[1][j], v[1][k]))
        for z in (0, 1): card(bm, ring[z][k], ring[z][j], (ring[z][k] + ring[z][j] - Vector((0, 0, 2 * z))).normalized() + Vector((0, 0, z - .5)))
    t = _says(_placed(bm), 'open edges: fine'); expect(len(t) == 1 and t[0].startswith('24 '), f'a trunk with a leaf on each edge of its rims: {t}')
    for n in (1, 4):
        bm = bmesh.new(); fs = {f for v in bmesh.ops.create_cube(bm, size=2)['verts'] for f in v.link_faces}; bmesh.ops.delete(bm, geom=[f for f in fs if f.normal.z > .5 or f.calc_center_median().z > .5], context='FACES_ONLY')
        for a, b, out_ in (((1, 1, 1), (1, -1, 1), (1, 0, .3)), ((-1, 1, 1), (1, 1, 1), (0, 1, .3)), ((-1, -1, 1), (-1, 1, 1), (-1, 0, .3)), ((1, -1, 1), (-1, -1, 1), (0, -1, .3)))[:n]: card(bm, a, b, out_)
        t = _says(_placed(bm), 'open edges: fine'); expect(len(t) == 1 and t[0].startswith('4 '), f'a box with {n} flaps: {t}')
    R = random.Random(7); bad = []
    for n in range(60):
        F = []
        for at in ((0, 0, 0), R.choice(((2, 0, 0), (2, 2, 0), (0, 0, 0))))[:R.randint(1, 2)]:
            sides = [[Vector(at) + Vector([s * (i == ax) + (u * (i == (ax + 1) % 3) + w * (i == (ax + 2) % 3)) for i in range(3)]) for u, w in ((-1, -1), (1, -1), (1, 1), (-1, 1))][::s] for ax in range(3) for s in (1, -1)]; F += R.sample(sides, R.randint(3, 6))
        for k in range(R.randint(0, 2)): F.append([Vector((1, 1, -1)), Vector((1, 1, 1)), Vector((1.5, 1.5 - k, 0))][::R.choice((1, -1))])
        told = set()
        for _ in range(4):
            R.shuffle(F); bm = bmesh.new(); [bm.faces.new([bm.verts.new(p) for p in f]) for f in F]; o = _placed(bm); told.add(tuple(sorted(str(x) for x in _says(o, '', closed=True))))
        if len(told) > 1: bad.append((n, told))
    expect(not bad, f'{len(bad)} of 60 scenes change with the order of their faces: {bad[:1]}')


@case('the cure that is named works: faces that a merge leaves, prints with doubled points, pieces that face inward')
def _():
    up = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]; o = _mesh('three', up * 3, [(0, 1, 2, 3), (4, 5, 6, 7), (11, 10, 9, 8)]); t = _says(o, 'that points the same way'); expect(len(t) == 1 and 'by hand' in t[0], f'two faces up and one down: {t}'); intake.clean([o], quiet=True); expect(_says(o, 'that points the same way'), 'if clean can do it, say so')
    o = _split(dict(split=False), dict(split=False)); t = _says(o, 'that points the same way'); expect(len(t) == 1 and 'intake.clean' in t[0], str(t)); intake.clean([o], quiet=True); expect(not _says(o, 'that points the same way'), f'clean leaves them: {_says(o, "")}')
    o = _split(dict(drop=1, split=False)); o.data.transform(Matrix.Translation((1, 0, 0))); _by(o, 'MIRROR', use_mirror_merge=False); t = [str(x) for x in mesh_check.printable(o, quiet=True) if 'closed skin' in x]; expect(len(t) == 1 and 'a modifier leaves them so' in t[0], f'halves that are not merged: {t}')
    o = _split(dict(drop=1, split=False)); _loose(o); t = [str(x) for x in mesh_check.printable(o, quiet=True) if 'closed skin' in x]; expect(len(t) == 1 and 'Fill the holes' in t[0] and 'lie on each other' not in t[0], f'a hole and loose points: {t}')
    o = _split(dict(drop=1)); t = [str(x) for x in mesh_check.printable(o, quiet=True) if 'closed skin' in x]; expect(len(t) == 1 and 'merge by distance first' in t[0] and '4 edges stay open' in t[0], f'seams and a hole: {t}')
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=3); bmesh.ops.reverse_faces(bm, faces=bm.faces[:]); bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((5, 0, 0))); bmesh.ops.split_edges(bm, edges=bm.edges[:]); o = _placed(bm); t = _says(o, 'inward'); expect(len(t) == 1 and t[0].startswith('1 of 2 pieces'), f'one of two boxes: {t}')


@case('what lies on an open edge closes it only if it goes on from there: a second skin, a fin, a leaf do not')
def _():
    def twice():
        bm = bmesh.new()
        for k in (0, 1):
            fs = {f for v in bmesh.ops.create_cube(bm, size=2)['verts'] for f in v.link_faces}; bmesh.ops.delete(bm, geom=[f for f in fs if f.normal.z > .5 or f.calc_center_median().z > .5], context='FACES_ONLY')
            if k: bmesh.ops.triangulate(bm, faces=[f for f in fs if f.is_valid])
        return _placed(bm)
    expect(_says(twice(), '8 open edges in a thing', closed=True), f'an open box and its triangulated copy in one place: {_says(twice(), "", closed=True)}')
    for n in (1, 4):
        for first, turn, side in ((True, 1, 1), (False, 1, 1), (True, -1, 1), (True, 1, -1), (False, -1, -1)):
            bm = bmesh.new()
            def fins(): return [bm.faces.new([bm.verts.new((x * side, y, z)) for x, y, z in ((1, 1, -1), (1, 1, 1), (1.5 + .1 * k, 1.5 - .2 * k, 0))][::turn]) for k in range(n)]
            if first: fins()
            vs = bmesh.ops.create_cube(bm, size=2)['verts']; bmesh.ops.split_edges(bm, edges=list({e for v in vs for e in v.link_edges}))
            if not first: fins()
            o = _placed(bm); expect(_says(o, f'{n} stray') and _says(o, f'{3 * n} open edges'), f'{n} fins on an edge, {"first" if first else "last"} in the mesh: {_says(o, "")}')
    bm = bmesh.new()                                        # one side of a second box, held by one of its four edges: the rest of it hangs free
    for f in (((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)), ((-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)), ((-1, 1, -1), (1, 1, -1), (1, -1, -1), (-1, -1, -1)), ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)), ((1, 1, -1), (3, 1, -1), (3, -1, -1), (1, -1, -1))): bm.faces.new([bm.verts.new(p) for p in f])
    o = _placed(bm); expect(_says(o, '1 stray'), f'a side that touches the skin with one edge: {_says(o, "")}')
    speck = _mesh('speck', [(0, 0, 0), (1, 0, 0), (0, 1, 0)] * 2 + [(5, 0, 0), (6, 0, 0), (5, 1, 0)], [(0, 1, 2), (5, 4, 3), (6, 7, 8)]); expect(_says(speck, '1 stray'), f'a leaf and a loose face: {_says(speck, "")}')
    import random; R = random.Random(1)
    for name, at in (('an edge', (2, 2, 0)), ('a wall', (2, 0, 0))):
        for noise in (0, 1e-7):
            o = _split({}, dict(at=at), uv=False)
            for v in o.data.vertices: v.co += Vector([R.uniform(-noise, noise) for _ in range(3)])
            expect(not _says(o, 'open edges', closed=True) and not _says(o, 'stray'), f'two closed boxes that share {name}, points {noise} apart: {_says(o, "", closed=True)}')
    o = _split({}, *(dict(at=at) for at in ((2, 0, 2), (-2, 0, 2), (0, 2, 2), (0, -2, 2))), uv=False); expect(not _says(o, 'stray') and not _says(o, 'open edges', closed=True), f'a lid whose four edges touch four other boxes: {_says(o, "", closed=True)}')
    leaves = _mesh('leaves', [(x, y, 0) for k in range(4) for x, y in ((k % 2, 0), (k % 2 + 1, 0), (k % 2 + 1, 1), (k % 2, 1))], [(0, 1, 2, 3), (4, 5, 6, 7), (11, 10, 9, 8), (15, 14, 13, 12)]); expect(_says(leaves, '16 open edges', closed=True), f'two leaves in a row stay open: {_says(leaves, "", closed=True)}')


@case('points on each other are judged by the size of the mesh itself, and a second skin or loose points are no texture seam')
def _():
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=120, v_segments=60, radius=1); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[min(bm.faces, key=lambda f: f.calc_center_median().y ** 2 + f.calc_center_median().z ** 2)], context='FACES'); o = _placed(bm); o.scale = (1000,) * 3; bpy.context.view_layer.update(); expect(_says(o, '4 open edges in a thing', closed=True) and not _says(o, 'on top of each other'), f'a hole in a ball at scale 1000: {_says(o, "", closed=True)}')
    import random; R = random.Random(1); o = _split({}); o.scale = (.01,) * 3
    for v in o.data.vertices: v.co += Vector([R.uniform(-1e-6, 1e-6) for _ in range(3)])
    bpy.context.view_layer.update(); expect(not _says(o, 'open edges') and not _says(o, 'stray'), f'a split box at scale 0.01: {_says(o, "")}')
    o = _split(dict(split=False), dict(split=False, shift=.05)); expect(not _says(o, 'texture seam') and _says(o, '6 faces lie on another face') and _says(o, '8 points on top'), f'a second skin with another texture: {_says(o, "")}')
    o = _split(dict(split=False)); _loose(o); expect(not _says(o, 'texture seam') and _says(o, '4 points on top'), f'loose points: {_says(o, "")}')
    fine = _split(dict(split=False)); fine.data.transform(Matrix.Scale(.001, 4)); fine.scale = (1e6,) * 3; bpy.context.view_layer.update(); expect(not _says(fine, 'no area'), f'a small mesh at a large scale: {_says(fine, "")}')
    shut = _split({}, uv=False); shut.scale = (.001,) * 3; bpy.context.view_layer.update()
    for v in shut.data.vertices: v.co += Vector([R.uniform(-1e-6, 1e-6) for _ in range(3)])
    intake.clean([shut], quiet=True); expect(len(shut.data.vertices) == 8, f'clean leaves {len(shut.data.vertices)} points of a box at scale 0.001')
    close = _split(dict(split=False), dict(split=False, at=(2.0004, 0, 0))); expect(not _says(close, 'on top') and not _says(close, 'texture seam'), f'two boxes 0.4 mm apart: {_says(close, "")}')
    thin = _split(dict(split=False)); thin.data.transform(Matrix.Diagonal((1, 1, .0001, 1))); _by(thin, 'ARRAY', count=200); intake.clean([thin], quiet=True); expect(len(thin.data.vertices) == 8, f'clean joins the two sides of a sheet of 0.2 mm, because an array makes the object long: {len(thin.data.vertices)} points')
    near_ = _split({}); L = near_.data.uv_layers[0]
    for i, l in enumerate(L.data): l.uv = (.003 * (i // 4), .001 * (i % 2))
    expect(_says(near_, 'texture seam'), f'sides that lie close together in the texture: {_says(near_, "")}')
    for third in range(15):                                 # three points in one place: one agrees with both others, which do not agree with each other. Repeated: find_doubles gives them in no fixed order
        bm = bmesh.new(); L = bm.loops.layers.uv.new('map'); v = [bm.verts.new((0, 0, 0)) for _ in range(3)]; c = v.pop(third % 3)
        for w, k, at in ((v[0], 0, .1), (v[1], 1, .5), (c, 2, .1), (c, 3, .5)):
            f = bm.faces.new([w] + [bm.verts.new((math.cos(t), math.sin(t), 0)) for t in (k * 1.5, k * 1.5 + 1)])
            for l in f.loops: l[L].uv = (at, at) if l.vert is w else l.vert.co.xy * (k + 1)
        o = _placed(bm); t = _says(o, ''); expect(any('2 points on top' in x for x in t) and not any('texture seam' in x for x in t), f'points that agree through a third: {t}')
    o = _split({}); two = o.data.uv_layers.new(name='second'); first = o.data.uv_layers[0]
    for i, l in enumerate(first.data): two.data[i].uv = l.uv; l.uv = (0, 0)
    expect(_says(o, 'texture seam') and not _says(o, 'on top of each other'), f'seams in the second texture layout only: {_says(o, "")}')


@case('a skin that touches itself is not open there, and a two-sided card is not counted as a hole')
def _():
    bm = bmesh.new()
    for x in (0, 1): bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((x, x, 0)))
    bmesh.ops.split_edges(bm, edges=bm.edges[:]); me = bpy.data.meshes.new('two'); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('two', me); bpy.context.collection.objects.link(o)
    expect(not _says(o, 'open edges') and not _says(o, 'stray'), f'two closed boxes that share an edge have no hole and no stray piece: {_says(o, "")}')
    leaf = _mesh('leaf', [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)] * 2, [(0, 1, 2, 3), (7, 6, 5, 4)]); expect(_says(leaf, 'two-sided cards') and not _says(leaf, 'open edges'), f'a leaf: {_says(leaf, "")}')
    expect(_says(leaf, 'open edges in a thing', closed=True), 'but a leaf is not a closed thing')
    for x in bpy.context.view_layer.objects: x.select_set(x in (o, leaf))
    bpy.context.view_layer.objects.active = o; bpy.ops.object.join(); expect(_says(o, '8 open edges in a thing', closed=True) and not _says(o, 'open edges: fine'), f'nor when it hangs on two boxes that touch: {_says(o, "", closed=True)}')


@case('a model with tens of thousands of seam points is checked in seconds')
def _():
    import time
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=200, y_segments=200, size=1); far = [f for k in range(4) for f in bmesh.ops.create_grid(bm, x_segments=60, y_segments=60, size=1, matrix=Matrix.Translation((3 * k + 3, 0, 0)))['verts']]
    bmesh.ops.split_edges(bm, edges=list({e for v in far for e in v.link_edges})); bm.normal_update(); t = time.time(); merge, _, _ = mesh_check.merge_map(bm, 1e-5); took = time.time() - t; bm.free()
    metric('points merged', len(merge)); metric('seconds', round(took, 2)); expect(len(merge) > 35_000, f'{len(merge)} points to merge'); between(took, 0, 10, 'seconds, beside forty thousand faces that need no merge')
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); bmesh.ops.create_grid(bm, x_segments=170, y_segments=170, size=1); bmesh.ops.split_edges(bm, edges=bm.edges[:])
    for k, f in enumerate(bm.faces):
        for j, l in enumerate(f.loops): l[uv].uv = (k * .001, j)
    o = _placed(bm); n = len(o.data.vertices); t = time.time(); told = _says(o, 'texture seam'); took = time.time() - t; metric('seconds for 115,600 seam points', round(took, 2)); expect(n > 100_000 and len(told) == 1 and not _says(o, 'stray'), f'{n} points: {told}'); between(took, 0, 20, 'seconds for the whole check')
    calls = [0, 0]; real = bmesh.ops.reverse_faces, bmesh.ops.recalc_face_normals; bm = bmesh.new()
    for k in range(30): fs = list({f for v in bmesh.ops.create_grid(bm, x_segments=3, y_segments=3, size=.4, matrix=Matrix.Translation((k, 0, 0)))['verts'] for f in v.link_faces}); bmesh.ops.reverse_faces(bm, faces=fs[:3] if k % 2 else fs[:6])
    o = _placed(bm)
    def count(i):
        def f(*a, **k): calls[i] += 1; return real[i](*a, **k)
        return f
    class Ops:
        reverse_faces, recalc_face_normals = staticmethod(count(0)), staticmethod(count(1))
        def __getattr__(self, name): return getattr(bmesh.ops, name)
    class Mesh:
        ops = Ops()
        def __getattr__(self, name): return getattr(bmesh, name)
    intake.bmesh = Mesh()
    try: intake.clean([o], quiet=True)
    finally: intake.bmesh = bmesh
    expect(calls[1] == 1 and calls[0] <= 1, f'thirty sheets that disagree take one call each, not one for every sheet: {calls}')

@case('hard edges are splits with a reason too: a box without a texture, written to .glb with a normal for each side, also with an outline in the mesh')
def _():
    bpy.ops.mesh.primitive_cube_add(); o = bpy.context.object; o.data.uv_layers.remove(o.data.uv_layers[0]); path = os.path.join(HERE, 'out', 'hard_edges.glb'); os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True); o = next(x for x in intake.load(path) if x.type == 'MESH'); expect(len(o.data.vertices) == 24 and not o.data.uv_layers, 'the file holds each corner three times')
    expect(_says(o, 'hard edge') and not _says(o, 'open edges') and not _says(o, 'on top of each other'), f'{_says(o, "")}')
    bm = bmesh.new(); bm.from_mesh(o.data); L = bm.faces.layers.int.new('ink_shell'); f = bm.faces.new([bm.verts.new(p) for p in ((3, 0, 0), (4, 0, 0), (3, 1, 0))]); f[L] = 1; bm.to_mesh(o.data); bm.free(); normals = [(0, 0, 0)] * len(o.data.loops)
    for p in o.data.polygons:
        for i in p.loop_indices: normals[i] = tuple(p.normal)
    o.data.normals_split_custom_set(normals); expect(_says(o, 'hard edge') and not _says(o, 'on top of each other'), f'with one face of an outline: {_says(o, "")}')
    bm = bmesh.new(); at = lambda k, z: (math.cos(k * math.pi / 4), math.sin(k * math.pi / 4), z)
    for k in range(8): bm.faces.new([bm.verts.new(p) for p in (at(k, 0), at(k + 1, 0), at(k + 1, 1), at(k, 1))])
    o = _placed(bm); o.data.normals_split_custom_set([tuple(p.normal) for p in o.data.polygons for _ in p.loop_indices]); expect(_says(o, '16 points are split'), f'sides at 45 degrees: {_says(o, "")}')


@case('a room keeps its furniture and a sky dome its scene: what faces inward or has a camera in it hides nothing')
def _():
    def room(inward, at=(1, 1, .1), to=(2, 2, 1)): return _one(_cube((0, 0, 0), (5, 4, 3), inward), _cube(at, to))
    def camera(at): c = bpy.data.objects.new('eye', bpy.data.cameras.new('eye')); bpy.context.collection.objects.link(c); c.location = at; bpy.context.view_layer.update(); return c
    o = room(True); t = _told(o); expect(len(t) == 1 and 'a room or a dome with things in it' in t[0] and 'No picture' not in t[0] and 'a hollow' not in t[0], f'a room is told as a room: {t}')
    done, _ = intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2 and any('may be a room' in d for d in done), f'the chair stays: {done}')
    o = _one(_ball(500, True), _cube((0, 0, 0), (1, 1, 1))); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2, 'the scene in a dome stays')
    o = _one(room(True), _cube((1.4, 1.4, .4), (1.6, 1.6, .6))); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2, 'but what lies whole inside the chair goes')
    o = room(False); c = camera((4, 3, 2)); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2, 'a camera stands in it: the chair stays')
    for word in intake.INSIDE:
        o = room(False); t = _told(o); expect(len(t) == 1 and 'camera beside it' in t[0] and 'hollow' not in t[0], f'the report knows the camera: {t}'); intake.clean([o], quiet=True, inside=word); expect(_faces_in(o) == ['out', 'out'], f'nothing is turned beside a camera, inside={word}: {_faces_in(o)}')
        o = _cube((0, 0, 0), (5, 4, 3), True); intake.clean([o], quiet=True, inside=word); expect(_faces_in(o) == ['in'], 'an empty room with a camera in it is not turned round')
    bpy.context.scene.camera = camera((-9, 0, 0)); o = room(False); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2, 'every camera counts, not only the active one')
    o = room(False); o.location = (100, 0, 0); c.location = (104, 3, 2); bpy.context.view_layer.update(); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2, 'the camera is looked for where the object stands')
    o = room(False); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 1, 'a camera elsewhere is no reason')
    bpy.context.scene.collection.objects.unlink(c); far = bpy.data.scenes.new('far'); far.collection.objects.link(c); c.location = (4, 3, 2); o = room(False); far.collection.objects.link(o); far.view_layers[0].update(); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2, 'a camera in another scene that shows the room counts too'); bpy.data.scenes.remove(far)
    o = _one(_cube((0, 0, 0), (5000, 4000, 3000)), _cube((1000, 1000, 100), (2000, 2000, 1000))); camera((4000, 3000, 2000)); intake.clean([o], size=(4, 6), quiet=True, inside='remove'); expect(len(_faces_in(o)) == 2 and max(o.dimensions) < 6, 'the camera is asked before the room is scaled away from it')


@case('what clean leaves as a room it leaves at every call, in every order, with walls round it or a dome')
def _():
    chair = lambda: _cube((1, 1, .1), (2, 2, 1)); room = lambda: _cube((0, 0, 0), (5, 4, 3), True); wall = lambda: _cube((-.2, -.2, -.2), (5.2, 4.2, 3.2)); dome = lambda: _ball(50, True)
    for name, parts, want in (('a room', (room, chair), ['in', 'out']), ('a room in a dome', (dome, room, chair), ['in', 'in', 'out']), ('a room with real walls', (wall, room, chair), ['out', 'in', 'out'])):
        for order in (parts, parts[::-1]):
            for words in (('remove', 'remove'), ('keep', 'remove'), ('hollow', 'remove'), ('remove', 'hollow')):
                o = _one(*(f() for f in order))
                for word in words: done, _ = intake.clean([o], quiet=True, inside=word); expect(_faces_in(o) == want, f'{name}, {words}: {_faces_in(o)} after {word}: {done}')
                t = _told(o); expect(t and not any('No picture shows' in n or 'deletes' in n for n in t), f'{name}: nothing promises that it is hidden: {t}')
    o = _one(wall(), room(), chair(), _cube((-.15, 0, 0), (-.05, 1, 1), True)); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 3, 'a pocket in the wall beside the room goes')
    o = _one(wall(), room(), chair(), _cube((-.15, 0, 0), (-.05, 1, 1), True)); cam = bpy.data.objects.new('eye', bpy.data.cameras.new('eye')); cam.location = (4, 3, 2); bpy.context.collection.objects.link(cam); bpy.context.view_layer.update(); intake.clean([o], quiet=True, inside='remove'); expect(len(_faces_in(o)) == 3, 'also with a camera in the room'); bpy.data.objects.remove(cam)
    through = lambda: (_ball(.05, True), _ball(.03, False, (.0205, 0, 0)))
    for a, b in ((0, 1), (1, 0)): two = through(); o = _one(two[a], two[b]); intake.clean([o], quiet=True); expect(_faces_in(o) == ['in', 'out'], f'whichever comes first, a hollow through the wall is not filled: {_faces_in(o)}')
    for word in ('keep', 'hollow'):
        o = _one(_ball(.05, True), _ball(.04, True), _ball(.01, True)); t = _told(o); expect(len(t) == 1 and 'all of it faces inward' in t[0], f'{t}'); intake.clean([o], quiet=True, inside=word); expect(_faces_in(o) == (['out', 'out', 'out'] if word == 'keep' else ['out', 'in', 'out']), f'inside out with all that is in it, inside={word}: {_faces_in(o)}')
    for word in ('hollow', 'remove'):
        o = _one(_ball(.05, True, (.02, 0, 0)), _ball(.045), _ball(.01, True, (.02, 0, 0)), _ball(.008, at=(.0, 0, 0))); want = _faces_in(o); intake.clean([o], quiet=True, inside=word); expect(_faces_in(o) == want, f'in a room and in a part that crosses its wall: left with inside={word}, {want} became {_faces_in(o)}')
    o = _one(_ball(.05, True), _ball(.04, at=(.004, 0, 0)), _ball(.03, at=(.004, 0, 0)), _ball(.045, True, (.02, 0, 0))); intake.clean([o], quiet=True, inside='remove'); a = _faces_in(o); intake.clean([o], quiet=True, inside='remove'); expect(_faces_in(o) == a, f'a second call finds nothing new: {a} became {_faces_in(o)}')
    def sorted_by(o, key): f = [tuple(p.vertices) for p in sorted(o.data.polygons, key=lambda p: key(p.center))]; v = [tuple(q.co) for q in o.data.vertices]; me = bpy.data.meshes.new('sorted'); me.from_pydata(v, [], f); return me
    for off in (.021, .0212, .0214, .0216, .0218, .022, .0222, .0224):
        told = [sum(map(bool, intake._enclosed(*intake._closed(sorted_by(_one(_ball(.05), _ball(.03, True, (off, 0, 0))), key))[::2])[1])) for key in (lambda c: c.x, lambda c: -c.x, lambda c: c.y, lambda c: c.z, lambda c: (c.x * 7919 + c.y * 104729) % .001)]
        expect(len(set(told)) == 1, f'moved by {off}: the order of the faces decides nothing: {told}')
    for turned in (False, True): o = _one(_ball(.05), _ball(.049, turned, (.04, 0, 0)), _ball(.01, True, (.02, 0, 0))); intake.clean([o], quiet=True); expect(_faces_in(o) == ['out', 'out', 'in'], f'a pocket where two parts cross stays a pocket{", also when one of them is inside out" if turned else ""}: {_faces_in(o)}')


@case('a hole is told from a missing side, parts that touch are closed for report and clean alike')
def _():
    house = lambda: _cube((-1, -1, 0), (1, 1, 2), drop=(4,)); lamp = lambda: _cube((-1, -1, 0), (1, 1, 2), drop=(4, 5))
    for name, f in (('a house without a floor', house), ('a lampshade', lamp)):
        o = _one(f(), _ball(.3, True, (0, 0, 1))); expect(not _told(o, 'a hole or a fin'), f'{name} has no hole: {_told(o, "a hole or a fin")}'); intake.clean([o], quiet=True); bm = bmesh.new(); bm.from_mesh(o.data); v = [intake._volume(p) for p in mesh_check.face_islands(bm) if len(p) == 1280 or len(p) == 320]; bm.free(); expect(v and v[0] > 0, f'{name}: the ball that is inside out in it is turned')
    def hole(o): bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.faces[9]], context='FACES'); bm.to_mesh(o.data); bm.free(); return o
    for word in ('hollow', 'remove'):
        o = _one(hole(_ball(.05)), _ball(.03)); t = _told(o, 'a hole or a fin'); expect(len(t) == 1, f'a solid in a skin with a hole is told: {t}'); done, _ = intake.clean([o], quiet=True, inside=word); expect(any('close the skin first' in d for d in done), f'inside={word} says that it did nothing: {done}')
        bm = bmesh.new(); bm.from_mesh(o.data); v = [intake._volume(p) for p in mesh_check.face_islands(bm) if len(p) == 320]; bm.free(); expect(len(v) == 1 and v[0] > 0, f'inside={word} leaves the solid as it was')
    bricks = lambda inward: _one(_cube((0, 0, 0), (1, 1, 1)), _cube((1, 0, 0), (2, 1, 1)), _cube((.2, .2, .2), (.8, .8, .8), inward))
    for inward, word in ((False, 'the way a solid does'), (True, 'a hollow')): o = bricks(inward); t = _told(o); expect(len(t) == 1 and word in t[0], f'two bricks that touch are both closed: {t}'); expect(not _told(o, 'a hole or a fin'), 'and have no hole')


@case('a hollow is not filled because the skin round it has a hole, a fin or a face turned the wrong way')
def _():
    def edit(o, work): bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); work(bm); bm.to_mesh(o.data); bm.free(); return o
    hole = lambda bm: bmesh.ops.delete(bm, geom=[bm.faces[9]], context='FACES')
    def fin(bm): e = bm.faces[9].edges[0]; bm.faces.new((*e.verts, bm.verts.new(e.verts[0].co * 1.2)))
    for name, work in (('a hole', hole), ('a fin', fin)):
        for word in intake.INSIDE:
            o = _one(edit(_ball(.05), work), _ball(.03, True)); t = _told(o, 'a hole or a fin'); expect(len(t) == 1 and '1 of them faces inward' in t[0], f'{name}: the doubt is told: {t}')
            intake.clean([o], quiet=True, inside=word); bm = bmesh.new(); bm.from_mesh(o.data); inner = [p for p in mesh_check.face_islands(bm) if len(p) == 320 and all(len(e.link_faces) == 2 for f in p for e in f.edges)]; expect(len(inner) == 1 and intake._volume(inner[0]) < 0, f'{name}, inside={word}: the hollow stays'); bm.free()
    o = _one(edit(_ball(.05), hole), _ball(.03, True, (.2, 0, 0))); expect(not _told(o, 'a hole or a fin'), 'beside it is not in it')
    turned = lambda bm: bm.faces[3].normal_flip()
    for inner in (None, turned):
        a, c = edit(_ball(.05, True), turned), _ball(.03); inner and edit(c, inner); o = _one(a, c); intake.clean([o], quiet=True); expect(_faces_in(o) == ['in', 'out'], f'inside out as a whole and with a hollow, with a bad face{" in both" if inner else ""}: {_faces_in(o)}')
    def every(bm): [f.normal_flip() for f in bm.faces if f.index % 2]
    o = _one(_ball(.05), edit(_ball(.03), every)); t = _told(o); expect(len(t) == 1 and 'disagree' in t[0], f'a piece whose faces disagree is told, and nothing is guessed: {t}')


@case('how deep a piece lies is counted along pieces that hold each other, and one that faces the wrong way for it is told as that')
def _():
    o = _one(_ball(.05), _ball(.04, True), _ball(.03, True)); t = _told(o); expect(len(t) == 2 and 'a hollow already' in t[1] and not any('the way a solid does' in n for n in t), f'the solid in the hollow faces inward: {t}')
    intake.clean([o], quiet=True, inside='hollow'); expect(_faces_in(o) == ['out', 'in', 'out'], f'and is turned outward: {_faces_in(o)}')
    arm = lambda: _one(_ball(.05), _ball(.049, at=(.04, 0, 0)), _ball(.01, True, (.02, 0, 0))); t = _told(arm()); expect(len(t) == 1 and 'cross each other' in t[0], f'a pocket where two parts cross: {t}')
    for word in ('keep', 'hollow'): o = arm(); intake.clean([o], quiet=True, inside=word); expect(_faces_in(o) == ['out', 'out', 'in'], f'inside={word} leaves the pocket: {_faces_in(o)}')
    t = _told(_one(_ball(.05), _ball(.0499999, True))); expect('100 % of the volume' in t[0], f'a share in plain digits: {t}')
    t = _told(_nest('glass', 'plain', inward=(1,))); expect('No picture shows it' not in t[0] and 'glass round it' in t[0], f'the inner wall of a bottle is seen: {t}')


@case('a marble in a mug is not inside it, however thin the wall and however far off the next thing stands')
def _():
    for wall in (.01, 5e-4): o = _one(_mug(wall), _ball(.1, at=(0, 0, .5))); expect(not _told(o), f'a wall of {wall} m: {_told(o)}')
    o = _one(_mug(.001), _ball(.1, at=(0, 0, .5)), _cube((3000, 0, 0), (3001, 1, 1))); expect(not [n for n in map(str, intake._within(o)) if 'inside another' in n], 'a cube three kilometres off changes nothing')
    import numpy as np
    def sheets(*z): return intake._tree(np.array([[(-1e4, -1e4, h), (1e4, -1e4, h), (0, 2e4, h)] for h in z], np.float64))
    expect(not intake._odd(sheets(*range(1, 25), 25, 25.001), Vector((0, 0, 0)), 100), 'two walls close together after many others are both counted')
    expect(not intake._odd(sheets(-1), Vector((0, 0, 0)), 100) and intake._odd(sheets(1), Vector((0, 0, 0)), 100), 'one ray of three is not enough, two are')


@case('what clean will not do for a shared mesh or shape keys is said, and not advised; a heap of stones takes no minutes')
def _():
    for why, bar in (('objects share it', lambda o: bpy.context.collection.objects.link(o.copy())), ('shape keys', lambda o: o.shape_key_add(name='Basis'))):
        for word in ('hollow', 'remove'):
            o = _one(_ball(.05), _ball(.03)); bar(o); done, rows = intake.clean([o], quiet=True, inside=word, keep=False); expect(any(why in d and word in d for d in done), f'inside={word} did nothing, and says why: {done}')
            t = [n for n in dict(rows)[o.name] if 'inside another' in n]; expect(len(t) == 1 and 'clean leaves this mesh as it is' in t[0], f'the advice says what comes first: {t}')
    plain = [_ball(.05)]; bpy.context.collection.objects.link(plain[0].copy()); done, _ = intake.clean([o for o in bpy.context.scene.objects if o.data == plain[0].data], quiet=True, inside='remove', keep=False); expect(done == [], f'a shared mesh with nothing inside is no news: {done}')
    import time; import numpy as np
    n = 22; g = np.stack(np.meshgrid(*[np.arange(n)] * 3), -1).reshape(-1, 3) * 1.5; c = np.array([(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]); q = np.array([(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    me = bpy.data.meshes.new('stones'); me.from_pydata((g[:, None] + c).reshape(-1, 3).tolist(), [], (np.arange(len(g))[:, None, None] * 8 + q).reshape(-1, 4).tolist()); o = bpy.data.objects.new('stones', me); solid, _, _ = intake._closed(me); expect(len(solid) == n ** 3, f'{len(solid)} stones')
    expect(not any(map(any, intake._enclosed(solid))), 'and none is inside another')
    lo = np.stack(np.meshgrid(*[np.arange(36)] * 3), -1).reshape(-1, 3) * 1.5; t = time.perf_counter(); pairs = intake._box_pairs(lo + .2, lo + .8, lo, lo + 1); t = time.perf_counter() - t
    expect(pairs == [(i, i) for i in range(len(lo))], 'each stone is in its own box alone'); metric('46,656 separate stones compared, s', t, better='lower'); expect(t < 3, f'{t:.1f} s for {len(lo)} stones')
    q = {i: {-1} for i in range(20000)}; t = time.perf_counter(); order = intake._Order({-1: set(), **q}, {i: set() for i in (-1, *q)}, {-1}, []); expect(all(order.seen(i) and order.apart(i) for i in q) and order.rooms == {-1}, 'gravel in a dome'); t = time.perf_counter() - t; expect(t < 3, f'{t:.1f} s for 20,000 stones in a dome')
    r = np.random.default_rng(4); lo = r.random((3000, 3)); hi = lo + r.random((3000, 3)) ** 4; low = r.random((3000, 3)); high = low + .01 * r.random((3000, 3)); want = sorted(zip(*(x.tolist() for x in np.nonzero(((lo <= low[:, None]) & (hi >= high[:, None])).all(2))))); expect(len(want) > 1000 and intake._box_pairs(low, high, lo, hi) == want, 'and no pair is missed among boxes of all sizes')


main()
