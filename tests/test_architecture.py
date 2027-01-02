"""blender-architecture: the walls are one closed mesh with the openings where the plan says, the roofs sit on them, the parts are the size
a person needs and of the size their bricks are, every builder refusal is in words, and house_check names each fault put into a house on
purpose and stays silent on sound ones. Everything is read from the finished meshes.
"""
SECONDS = 115
import math, os, re, sys
import numpy as np
from harness import case, expect, near, between, metric, flagged, main, use, out
use('blender-architecture', 'blender-export')
import bpy, bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import house, house_check as hc
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'examples'))

RECT = [(0, 0), (8, 0), (8, 6), (0, 6)]
ELL = [(0, 0), (10, 0), (10, 5), (5, 5), (5, 9), (0, 9)]


def moved(pts, angle=0.0, at=(0, 0), mirror=False, reverse=False):
    c, s = math.cos(angle), math.sin(angle)
    q = [(((-x if mirror else x) * c - y * s) + at[0], ((-x if mirror else x) * s + y * c) + at[1]) for x, y in pts]
    return [q[0]] + q[:0:-1] if reverse else q


def simple(pts=RECT, roof='gable', storeys=1, **k):
    p = house.Plan(pts, storeys=storeys, **k); p.door(0, at=1.5)
    for s in range(storeys): p.window(0, at=3.6, storey=s, width=1.0); p.window(1, at=2.2, storey=s)
    p.roof(roof); return p


def sound():
    """Ten sound houses."""
    import cottage
    yield 'cottage', cottage.cottage()
    p = simple(); p.chimney(); p.steps(); yield 'one storey', p
    p = simple(roof='hip', storeys=2); p.chimney(); p.steps(); yield 'hip', p
    p = simple(roof='shed', walls='render'); p.chimney(); yield 'shed', p
    p = simple(ELL, 'flat', 2); p.steps(); yield 'flat L', p
    p = simple(moved(ELL, .4), storeys=2); p.chimney(); p.steps(); p.porch(); yield 'turned L', p
    p = simple(moved(RECT, 2.2, (30, -12), mirror=True), storeys=3); p.chimney(); yield 'mirrored', p
    p = simple([(0, 0), (0, 6), (8, 6), (8, 0)]); yield 'clockwise', p
    p = house.Plan([(0, 0), (7, 0), (9, 4), (6, 7), (0, 6)], walls='render'); p.door(0, at=2); p.window(1, at=2.2); p.window(3, at=2.6); p.roof('flat'); yield 'five walls', p
    p = simple([(0, 0), (12, 0), (12, 8), (0, 8)], storeys=2); p.partition((6, 0), (6, 8)); p.partition((9, 0), (9, 8), storey=1); p.door('p0', at=4); p.window(2, at=3, width=2.4, sill=.1, height=2.0); p.steps(); yield 'wide', p


def built(plan, name='h'):
    bpy.ops.wm.read_factory_settings(use_empty=True); return house.build(plan, name)


def world(o): return hc._world(o)


def tree(o):
    return BVHTree.FromPolygons([Vector(p) for p in world(o)], [list(f.vertices) for f in o.data.polygons])


def hit(t, a, b):
    d = Vector(b) - Vector(a); return t.ray_cast(Vector(a), d.normalized(), d.length)[0] is not None


def sound_mesh(o):
    """(edges that do not have two faces, faces of no area, the longest side over the shortest height of any triangle)."""
    bm = bmesh.new(); bm.from_mesh(o.data)
    bad = sum(len(e.link_faces) != 2 for e in bm.edges); flat = sum(f.calc_area() < 1e-7 for f in bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces); worst = 0
    for f in bm.faces:
        longest = max(e.calc_length() for e in f.edges); area = f.calc_area()
        if area > 1e-9: worst = max(worst, longest * longest / (2 * area))
    bm.free(); return bad, flat, worst


def raises(fn, words):
    try: fn()
    except ValueError as e: expect(words in str(e), f'refused, but it says: {e}'); return
    raise AssertionError(f'nothing was refused; expected words with {words!r}')


def named(notes, words, severity=None):
    expect(any(words in n and severity in (None, n.severity) for n in notes), f'nothing says {words!r} ({severity}): {notes}')


@case('walls: one closed mesh, the openings where the plan says, no scraps and no T joins')
def _():
    p = house.Plan(RECT, storeys=2); p.door(0, at=4); p.window(0, at=1.6); p.window(0, at=1.6, storey=1); p.window(2, at=5.6, width=2.0)
    p.partition((5, 0), (5, 6)); p.door('p0', at=3)
    made = built(p); w = made['walls'][0]; bad, flat, worst = sound_mesh(w)
    expect(len(made['walls']) == 1 and bad == 0 and flat == 0, f'walls: {len(made["walls"])} meshes, {bad} edges without two faces, {flat} faces of no area')
    metric('walls: worst triangle, side over height', worst, better='lower')
    expect(worst < 150, f'a long thin triangle: side {worst:.0f} times its height')
    expect(not hc.joins(), f'{hc.joins()}')
    t = tree(w)
    expect(not hit(t, (1.6, -1, 1.8), (1.6, .35, 1.8)), 'the window is not open')
    expect(not hit(t, (1.6, -1, 4.5), (1.6, .35, 4.5)), 'the upper window is not open')
    expect(not hit(t, (4, -1, .5), (4, .35, .5)), 'the door is not open down to the floor')
    expect(hit(t, (2.4, -1, 1.8), (2.4, .35, 1.8)) and hit(t, (1.6, -1, .9), (1.6, .35, .9)) and hit(t, (1.6, -1, 2.6), (1.6, .35, 2.6)), 'wall is missing beside, below or above a window')
    expect(not hit(t, (4.5, 3, 1), (5.5, 3, 1)), 'the inner door is not open'); expect(hit(t, (4.5, 1.2, 1), (5.5, 1.2, 1)), 'the partition is not there')
    # thickness, measured: from outside, the second face along the ray
    first = t.ray_cast(Vector((2.6, -1, 1.5)), Vector((0, 1, 0))); second = t.ray_cast(first[0] + Vector((0, 1e-4, 0)), Vector((0, 1, 0)))
    near(first[0].y, 0, 1e-4, 'the outer face'); near(second[0].y - first[0].y, .3, 2e-3, 'the wall is this thick')
    first = t.ray_cast(Vector((4.5, 1.2, 1)), Vector((1, 0, 0))); second = t.ray_cast(first[0] + Vector((1e-4, 0, 0)), Vector((1, 0, 0))); near(second[0].x - first[0].x, .1, 2e-3, 'the partition is this thick')
    for o in bpy.context.scene.objects:
        if o.type == 'MESH': b, f, _ = sound_mesh(o); expect(b == 0 and f == 0, f'{o.name} is not closed: {b} edges, {f} flat faces')


@case('a plan turned, moved, mirrored or drawn the other way gives the same house')
def _():
    def measure(pts, roof):
        made = built(simple(pts, roof, 2)); w = made['walls'][0]
        bm = bmesh.new(); bm.from_mesh(w.data); volume = bm.calc_volume(signed=True); bm.free()
        return house.triangles(made), volume, float(np.ptp(world(made['roof'][0])[:, 2])), sum(sound_mesh(o)[0] for v in made.values() for o in v if o.type == 'MESH'), hc.check(quiet=True)
    for pts, roof in ((RECT, 'gable'), (ELL, 'gable'), (RECT, 'hip')):
        base = measure(pts, roof)
        expect(base[3] == 0 and not base[4], f'{roof}: {base[3]} open edges, {base[4]}')
        for k in (dict(angle=.7), dict(at=(140, -60)), dict(reverse=True), dict(mirror=True), dict(mirror=True, angle=2.5)):
            got = measure(moved(pts, **k), roof)
            if not k.get('reverse'):                                 # drawn the other way, wall 0 is another wall: the openings move with it
                expect(abs(got[0] - base[0]) <= 8, f'{roof} {k}: {got[0]} triangles, {base[0]} before'); near(got[1], base[1], .01 * base[1], f'{roof} {k}: wall volume')
                near(got[2], base[2], .02, f'{roof} {k}: height of the roof')
            expect(got[1] > 0 and got[3] == 0 and not got[4], f'{roof} {k}: volume {got[1]:.1f}, {got[3]} open edges, {got[4]}')


@case('a house moved or turned stays sound; scaled by .01 or 100 it is no size for a person')
def _():
    p = simple(storeys=2); p.steps(); made = built(p); root = made['root'][0]
    root.location = (40, -7, 2); root.rotation_euler.z = 1.1; bpy.context.view_layer.update()
    expect(not hc.check(quiet=True), f'moved and turned: {hc.check(quiet=True)}')
    root.scale = (.01,) * 3; bpy.context.view_layer.update(); got = hc.check(quiet=True)
    named(got, 'does not get through', 'must fix'); named(got, 'cm thick', 'must fix')
    root.scale = (100,) * 3; bpy.context.view_layer.update(); got = hc.check(quiet=True)
    named(got, 'made for a giant'); named(got, 'between floor and ceiling')


@case('what cannot be built is refused in words')
def _():
    P = lambda **k: house.Plan(RECT, **k)
    raises(lambda: P().window(1, at=3, width=6.5), 'is 6.5 m wide and the wall has')
    raises(lambda: P().window(0, at=.5, width=1.0), 'runs into a corner')
    def two():
        p = P(); p.window(0, at=2); p.window(0, at=2.6)
    raises(two, 'overlaps')
    raises(lambda: P().window(0, at=2, height=2.0), 'lintel')
    raises(lambda: house.Plan([(0, 0), (6, 6), (6, 0), (0, 6)]), 'walls cross')
    raises(lambda: house.Plan([(0, 0), (6, 0), (6, 6), (3, -2), (0, 6)]), 'walls cross')
    raises(lambda: house.Plan([(0, 0), (8, 0), (8, .5), (0, .5)]), 'twice the wall thickness')
    def crossing():
        p = P(); p.partition((4, 0), (4, 6)); p.partition((0, 3), (8, 3))
    raises(crossing, 'walls cross')
    raises(lambda: P().partition((4, 1), (4, 6)), 'not on the outline')
    def into():
        p = P(); p.window(0, at=4); p.partition((4, 0), (4, 6))
    raises(into, 'runs into the window')
    raises(lambda: house.Plan(ELL).roof('hip'), 'goes over a rectangle')
    raises(lambda: house.Plan([(0, 0), (7, 0), (9, 4), (0, 6)]).roof('gable'), 'goes over a rectangle or an L')
    raises(lambda: P().door(7, at=1), 'no wall 7')
    def low():
        p = P(storey=2.55); p.door(0, at=4); p.porch(); built(p)
    raises(low, 'no room for a porch')
    def on_hip():
        p = P(); p.roof('hip'); p.chimney(at=(1.5, 1.5)); built(p)
    raises(on_hip, 'hip or a valley')


@case('each roof is a closed slab that sits on the walls, and no wall comes through it')
def _():
    for pts, kind in ((RECT, 'gable'), (ELL, 'gable'), (RECT, 'hip'), (RECT, 'shed'), ([(0, 0), (6, 0), (6, 6), (0, 6)], 'gable')):
        p = simple(pts, kind); p.chimney(); made = built(p); roof = made['roof'][0]; w = made['walls'][0]
        expect(sound_mesh(roof)[0] == 0, f'{kind}: the roof is not closed'); t = tree(roof); co = world(w)
        gaps = []; tops = {}
        for v in co[co[:, 2] > .3 + 2.7 - 1e-3]:
            key = (round(float(v[0]), 3), round(float(v[1]), 3)); tops[key] = v if key not in tops or v[2] > tops[key][2] else tops[key]
        for v in tops.values():                       # the head of the walls, at their outer face: the roof rests there
            under = t.ray_cast(Vector((v[0], v[1], v[2] - .004)), Vector((0, 0, 1)), 5)[0]
            expect(under is not None, f'{kind}: the wall head at {np.round(v, 2)} has no roof over it')
            above = t.ray_cast(Vector((v[0], v[1], v[2] + .004)), Vector((0, 0, -1)), .05)[0]
            if abs(v[0] - co[:, 0].min()) < 1e-3 or abs(v[1] - co[:, 1].min()) < 1e-3: gaps.append(under.z - v[2])
            expect(above is None or above.z > v[2] - .004, f'{kind}: a wall comes through the roof at {np.round(v, 2)}')
        expect(gaps and max(gaps) < .012, f'{kind}: a gap of {max(gaps or [9]) * 100:.1f} cm between wall and roof')
        low = world(roof)[:, 2].min(); expect(low < .3 + 2.7 - .1, f'{kind}: the eaves do not come down past the wall head ({low:.2f})')
    made = built(simple(ELL, 'flat'))
    co = world(made['walls'][0]); near(float(co[:, 2].max()), .3 + 2.7 + .4, 1e-3, 'the parapet stands this high')
    expect(made.get('coping') and float(world(made['roof'][0])[:, 2].max()) < co[:, 2].max(), 'the flat roof lies inside the parapet, under its coping')


@case('the door leaf turns on its hinge, and the parts a game wants are apart')
def _():
    p = simple(storeys=2); p.chimney(); p.steps(); made = built(p)
    for kind in ('walls', 'leaf', 'handle', 'frame', 'glass', 'sill', 'lintel', 'floor', 'ceiling', 'roof', 'ridge', 'fascia', 'gutter', 'downpipe', 'chimney', 'stair', 'plinth'):
        expect(made.get(kind), f'no part {kind}')
    leaf = made['leaf'][0]; co = np.array([v.co[:] for v in leaf.data.vertices])
    near(float(co[:, 0].min()), 0, .006, 'the leaf starts at its origin: the hinge'); between(float(co[:, 0].max()), .75, .9, 'the leaf is this wide')
    expect(made['handle'][0].parent == leaf, 'the handle goes with the leaf')
    before = world(made['handle'][0]).mean(0); leaf.rotation_euler.z = math.radians(90); bpy.context.view_layer.update()
    expect(np.linalg.norm(world(made['handle'][0]).mean(0) - before) > .5, 'the handle did not swing with the door')
    want = {'walls': {'house brick', 'house plaster'}, 'leaf': {'house door'}, 'glass': {'house glass'}, 'roof': {'house tile', 'house wood'}, 'gutter': {'house metal'}, 'sill': {'house stone'}}
    for kind, mats in want.items():
        got = {s.material.name for o in made[kind] for s in o.material_slots}; expect(got == mats, f'{kind}: materials {got}')
    metric('triangles of a two storey house', house.triangles(made), better='lower')


@case('bricks are brick-sized on every face, and tiles and boards their own size')
def _():
    made = built(simple(moved(RECT, .6), storeys=2))
    for obj, mat, size in ((made['walls'][0], 'house brick', (.9, .9)), (made['roof'][0], 'house tile', (1.2, 1.035)), (made['floor'][0], 'house boards', (.6, 2.4))):
        me = obj.data; co = world(obj); uv = me.uv_layers.active.data; ratios = []
        for f in me.polygons:
            if me.materials[f.material_index].name != mat: continue
            L = list(f.loop_indices)
            for i, j in zip(L, L[1:] + L[:1]):
                d = np.linalg.norm(co[me.loops[i].vertex_index] - co[me.loops[j].vertex_index]); u = (np.array(uv[i].uv[:]) - np.array(uv[j].uv[:])) * size
                if d > .2: ratios.append(np.linalg.norm(u) / d)
        expect(ratios and .98 < min(ratios) and max(ratios) < 1.02, f'{mat}: a metre of wall is {min(ratios):.2f} to {max(ratios):.2f} m of texture')
    img = next(n.image for n in house.material('brick').node_tree.nodes if n.type == 'TEX_IMAGE'); px = np.array(img.pixels[:]).reshape(img.size[1], img.size[0], 4)
    joint = (px[:, :, 1] > .6).mean(1) > .9; courses = int(np.sum(joint & ~np.roll(joint, 1)))
    expect(courses == 12, f'the brick picture has {courses} courses in 0.9 m: a course is 75 mm, so 12')


@case('steps: climbable, from the ground to the floor')
def _():
    for plinth in (.3, .6):
        p = simple(plinth=plinth); p.steps(); made = built(p); o = made['stair'][0]; co = world(o)
        zs = sorted({round(float(z), 3) for z in co[:, 2]}); rises = np.diff(zs)
        expect(zs[0] == 0 and abs(zs[-1] - plinth) < 1e-3 and rises.max() <= .175 and rises.min() >= .12, f'plinth {plinth}: steps at {zs}')
        expect(not hc.stairs(), f'{hc.stairs()}')
        near(float(np.ptp(co[:, 1])), .3 * len(rises), .01, 'the goings add up to this')


@case('check: a person does not fit the door, walls without thickness, parts inside each other')
def _():
    made = built(simple()); leaf = made['leaf'][0]
    leaf.scale = (1, 1, .8); named(hc.check(quiet=True), 'does not get through', 'must fix')
    leaf.scale = (.6, 1, 1); named(hc.scale(), 'does not get through', 'must fix'); leaf.scale = (1, 1, .93); named(hc.scale(), 'tight', 'should fix')
    leaf.scale = (1, 1, 1); bpy.context.view_layer.update(); expect(not hc.scale(), f'{hc.scale()}')
    me = bpy.data.meshes.new('sheet'); me.from_pydata([(0, 0, 0), (3, 0, 0), (3, 0, 2), (0, 0, 2)], [], [(0, 1, 2, 3)])
    sheet = bpy.data.objects.new('sheet', me); bpy.context.scene.collection.objects.link(sheet); sheet['house'] = 'walls'
    named(hc.walls([sheet]), 'no thickness', 'must fix')
    p = house.Plan(RECT, wall=.08); p.window(0, at=3); w = built(p)['walls'][0]
    expect(not hc.walls(), f'an 8 cm wall is a wall: {hc.walls()}')
    w.scale = (1, 1, 1); named(hc.walls(least=.12), 'cm thick', 'must fix')
    made = built(simple()); made['lintel'][0].location.y += .1; named(hc.check(quiet=True), 'runs into', 'should fix')
    made = built(simple()); twin = made['sill'][0].copy(); bpy.context.scene.collection.objects.link(twin); named(hc.inside(), 'will flicker', 'must fix')


@case('check: windows that do not line up, bricks the size of doors, stairs nobody can climb, T joins')
def _():
    p = house.Plan(RECT, storeys=2); p.window(0, at=3, width=1.4); p.window(0, at=3.45, width=.9, storey=1); built(p)
    named(hc.openings(), 'does not line up', 'should fix')
    for at, width in ((3, .9), (3.25, .9)):                           # the middle shared, or a side shared
        p = house.Plan(RECT, storeys=2); p.window(0, at=3, width=1.4); p.window(0, at=at, width=width, storey=1); built(p); expect(not hc.openings(), f'{hc.openings()}')
    made = built(simple()); w = made['walls'][0]; uv = w.data.uv_layers.active
    for d in uv.data: d.uv = (d.uv[0] / 8, d.uv[1] / 8)
    named(hc.texture(), 'wrong size', 'should fix'); house.uv_true(w); expect(not hc.texture(), f'{hc.texture()}')
    p = simple(plinth=.6); p.steps(); made = built(p); s = made['stair'][0]
    s.scale = (1, 1, 2); bpy.context.view_layer.update(); named(hc.stairs(), 'more than a person climbs', 'must fix')
    s.scale = (1, .5, 1); bpy.context.view_layer.update(); named(hc.stairs(), 'does not hold a foot', 'must fix')
    s.scale = (1, .68, 1); bpy.context.view_layer.update(); named(hc.stairs(), 'is short', 'should fix')
    made = built(simple()); bm = bmesh.new(); bm.from_mesh(made['walls'][0].data)
    e = max(bm.edges, key=lambda e: e.calc_length()); a, b = e.verts; v = bm.verts.new((a.co + b.co) / 2); bm.faces.new((a, v, bm.verts.new((a.co + b.co) / 2 + Vector((0, 0, -.5)))))
    bm.to_mesh(made['walls'][0].data); bm.free(); named(hc.joins(), 'T join', 'should fix')


@case('ten sound houses: nothing is found')
def _():
    n = 0; found = []
    for name, p in sound():
        built(p); got = hc.check(quiet=True); n += 1; found += [f'{name}: {x}' for x in got]
        open_ = [o.name for o in bpy.context.scene.objects if o.type == 'MESH' and sound_mesh(o)[0]]
        expect(not open_, f'{name}: not closed: {open_}')
    expect(n == 10 and not found, f'false alarms on sound houses: {found}')
    metric('false alarms on ten sound houses', len(found), better='lower')


@case('the house leaves as .glb and comes back with its size, parts and materials, and is still sound')
def _():
    import cottage, export
    made = built(cottage.cottage(), 'cottage')
    def state():
        bpy.context.view_layer.update(); meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
        co = np.vstack([world(o) for o in meshes])
        return {o.name: sum(len(f.vertices) - 2 for f in o.data.polygons) for o in meshes}, co.max(0) - co.min(0), {s.material.name for o in meshes for s in o.material_slots}
    parts, size, mats = state(); path = out('cottage.glb')
    for f in (path, os.path.join(os.path.dirname(path), '.cottage.glb.export.json')): os.path.exists(f) and os.remove(f)
    r = export.prop(bpy.data.objects['cottage'], path, target='godot')
    expect(not [n for n in r['notes'] if n.severity == 'must fix'], f'{r["notes"]}')
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=path)
    parts2, size2, mats2 = state()
    expect(parts2 == parts, f'parts or triangles changed: {set(parts.items()) ^ set(parts2.items())}')
    expect(np.abs(size - size2).max() < .002 and mats2 == mats, f'size {size} -> {size2}, materials {mats ^ mats2}')
    leaf = bpy.data.objects['cottage door 1 leaf']; co = np.array([v.co[:] for v in leaf.data.vertices]); near(float(co[:, 0].min()), 0, .006, 'the hinge is still the origin')
    got = hc.check(quiet=True); expect(not got, f'the imported house: {got}')
    metric('triangles of the cottage', sum(parts.values()), better='lower'); metric('cottage.glb', os.path.getsize(path) / 1e6, better='lower', unit='MB')


@case('a room with no openings is black inside under a bright sky and sun: no light comes through the joins')
def _():
    p = house.Plan(RECT, storeys=1); p.roof('gable'); p.partition((4, 0), (4, 6)); built(p)
    sc = bpy.context.scene; w = bpy.data.worlds.new('w'); sc.world = w; w.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 20
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 50; sun.rotation_euler = (.8, .6, 0); sc.collection.objects.link(sun)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 14
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = False; sc.render.resolution_x = sc.render.resolution_y = 128; sc.view_settings.view_transform = 'Standard'
    path = out('dark_room.png'); sc.render.filepath = path
    worst = 0
    for turn in (.8, 2.4, 4.0, 5.5):                                  # into four corners
        cam.location = (2.1, 3.0, 1.6); cam.rotation_euler = (math.radians(90), 0, turn); bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(path); px = np.array(img.pixels[:]).reshape(-1, 4)[:, :3]; bpy.data.images.remove(img); worst = max(worst, float(px.max()))
    expect(worst < .03, f'light inside a closed room: a pixel of {worst:.2f}')


@case('drawn brick and tile: one colour and a few joints, true size, and they arrive in a .glb')
def _():
    import export
    made = built(simple(storeys=2), 'h'); pictures = house.drawn(share=.15)
    px = np.array(pictures['brick'].pixels[:]).reshape(-1, 4)[:, :3]; base = np.array([0xc8, 0x69, 0x4a]) / 255
    plain = float((np.abs(px - base).max(1) < .01).mean())
    between(plain, .75, .97, 'the part of the brick picture that is the one wall colour')
    more = house.drawn(share=.4); other = np.array(more['brick'].pixels[:]).reshape(-1, 4)[:, :3]
    expect(float((np.abs(other - base).max(1) < .01).mean()) < plain - .1, 'share does not change how much is drawn')
    house.drawn(share=.15); expect(not hc.texture(), f'{hc.texture()}')
    raises(lambda: house.drawn(share=.9), 'full picture')
    path = out('drawn.glb')
    for f in (path, os.path.join(os.path.dirname(path), '.drawn.glb.export.json')): os.path.exists(f) and os.remove(f)
    export.prop(bpy.data.objects['h'], path, target='godot', check=False)                 # the look of it is the drawn material's business
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=path)
    m = bpy.data.materials['house brick']; img = next(n.image for n in m.node_tree.nodes if n.type == 'TEX_IMAGE')
    got = np.array(img.pixels[:]).reshape(-1, 4)[:, :3]
    expect(float((np.abs(got - base).max(1) < .02).mean()) > .7, f'the wall colour does not arrive: the middle pixel is {np.median(got, 0)}')


@case('a knee wall: one and a half storeys, a low window under the eaves, and the roof for a ceiling')
def _():
    p = house.Plan(RECT, storeys=1, storey=2.5, knee=1.35); p.door(0, at=4, height=2.05); p.window(0, at=1.6, sill=.2, height=.75, storey=1); p.roof('gable', pitch=50, overhang=.25)
    made = built(p); w = made['walls'][0]; t = tree(w)
    near(float(world(w)[:, 2][np.abs(world(w)[:, 1]) < 1e-3].max()), .3 + 2.5 + 1.35, 1e-3, 'the eaves wall stands this high')
    expect(not hit(t, (1.6, -1, 3.35), (1.6, .35, 3.35)) and hit(t, (2.6, -1, 3.35), (2.6, .35, 3.35)), 'the loft window is not where it was asked')
    expect(made.get('floor') and len(made['floor']) == 2 and not made.get('ceiling'), 'a loft has a floor and no flat ceiling')
    expect(all(sound_mesh(o)[0] == 0 for v in made.values() for o in v if o.type == 'MESH') and not hc.joins(), 'open or T-joined')
    named(hc.check(quiet=True), 'a guard', 'note')
    raises(lambda: house.Plan(RECT, storeys=1).window(0, at=2, storey=1), 'there is no storey 1')
    raises(lambda: house.Plan(RECT, knee=1.0).window(0, at=2, storey=1), 'lintel')
    raises(lambda: house.Plan(RECT, style='mars'), 'no sizes for the style')


@case('the roof is finished: ridge tiles on the ridges, lead in the valley and round the chimney, curtains in the windows')
def _():
    p = simple(ELL); p.chimney(); p.window(2, at=2.5); made = built(p); roof = made['roof'][0]; top = world(roof)[:, 2].max()
    expect(made.get('ridge') and max(world(o)[:, 2].max() for o in made['ridge']) > top + .05, 'no ridge tiles stand over the ridge')
    expect(made.get('valley') and {s.material.name for o in made['valley'] for s in o.material_slots} == {'house lead'}, 'no lead in the valley')
    expect(made.get('flashing') and sound_mesh(made['flashing'][0])[0] == 0, 'no lead round the chimney')
    lead = world(made['flashing'][0]); stack = world(made['chimney'][0])
    expect(np.ptp(lead[:, 0]) > np.ptp(stack[:, 0]) + .03 and lead[:, 2].min() < stack[:, 2].min() + .01, 'the lead does not stand round the foot of the stack')
    expect(made.get('curtain') and 0 < len(made['curtain']) <= len(made['glass']), 'no curtains')
    p = house.Plan(RECT); p.chimney(at=(4, 3)); made = built(p); lead = world(made['flashing'][0])
    ends = np.concatenate([world(o)[:, 0] for o in made['ridge']])
    for side, edge in ((ends[ends < 4].max(), lead[:, 0].min()), (ends[ends > 4].min(), lead[:, 0].max())):
        between(float(abs(side - edge)), 0, .02, 'bare ridge between the ridge tiles and the lead of the chimney, m')
    expect(not built(simple(RECT)).get('valley'), 'a valley on a plain rectangle')
    p = house.Plan(RECT, wall=.08); p.window(0, at=3); expect(not built(p).get('curtain'), 'curtains outside a thin wall')
    p = house.Plan(RECT, curtains=False); p.window(0, at=3); expect(not built(p).get('curtain'), 'curtains although none were asked')

@case('refused before anything is made: corners, lintels, eaves and porches before openings, and numbers out of range')
def _():
    def refused(f, words):
        bpy.ops.wm.read_factory_settings(use_empty=True); raises(f, words); expect(not bpy.data.objects and not bpy.data.meshes, f'{words!r}: something was left in the scene')
    P = lambda pts=RECT, **k: house.Plan(pts, **k)
    refused(lambda: P(ELL).window(2, at=5.5, width=.9), 'runs into a corner')
    refused(lambda: P(ELL).door(3, at=.35), 'runs into a corner')
    def inner_steps():
        p = P(ELL); p.door(3, at=.65); p.steps(); house.build(p)
    refused(inner_steps, 'the steps would run into')
    def near():
        p = P(); p.window(0, at=2); p.window(0, at=3.2)
    refused(near, 'lintel')
    def on_top():
        p = P(storeys=1); p.partition((4, 0), (4, 6)); p.partition((4.11, 0), (4.11, 6))
    refused(on_top, 'on top of each other')
    def eaves():
        p = P(); p.window(0, at=2); p.roof('hip', pitch=60, overhang=.6); house.build(p)
    refused(eaves, 'the eaves reach down')
    def porch():
        p = P(storeys=2); p.door(0, at=4); p.window(0, at=4, storey=1, sill=.2); p.porch(out=1.5); house.build(p)
    refused(porch, 'would hang before')
    def flat():
        p = P(); p.roof('flat'); p.chimney(); house.build(p)
    refused(flat, 'pitched roof')
    refused(lambda: P().chimney(at=(4, 0)), 'hang in the air'); refused(lambda: P().chimney(size=4), '0.3 to 1.2')
    refused(lambda: P().porch(out=0), '0.3 to 1.5'); refused(lambda: P().steps(width=20), '0.6 to 6'); refused(lambda: P().steps(going=.02), 'going 0.18')
    refused(lambda: P().roof(parapet=-.3), 'parapet'); refused(lambda: P(plinth=-.5), 'plinth')
    refused(lambda: P(storeys=2).door(0, at=4, storey=1), 'no balcony')
    refused(lambda: P().roof('hip', verge=.2), 'verge='); refused(lambda: P().roof('hip', along='x'), 'along='); refused(lambda: P().roof('gable', low=1), 'low=')
    expect(len(P([(0, 0), (4, 0), (8, 0), (8, 6), (8, 6), (0, 6)]).points) == 4, 'a point in the middle of a wall, or one given twice, is no corner')


@case('each option does what it says, and the parts reach where they belong')
def _():
    p = house.Plan(RECT, storeys=2, upper='render'); p.door(0, at=2); p.door(2, at=2); p.window(0, at=5.5, width=2.0); p.steps(0); p.steps(2); p.porch(0, out=.9); p.chimney(); made = built(p)
    expect(len(made['stair']) == 2 and len(made['porch']) == 3, f'two flights and one porch with two brackets: {len(made["stair"])}, {len(made["porch"])}')
    porch = np.vstack([world(o) for o in made['porch']]); near(float(np.ptp(porch[:, 1])), .9, .02, 'the porch is this deep')
    wall = made['walls'][0]
    up = {wall.data.materials[f.material_index].name for f in wall.data.polygons if f.center.z > 3.2 and abs(f.normal.y + 1) < .1 and f.center.y < .01}
    expect(up == {'house render'}, f'upstairs is {up}')
    glass = world(made['glass'][0]); expect(len(made['glass'][0].data.polygons) == 6 * 6, f'three panes across and two up: {len(made["glass"][0].data.polygons) // 6}')
    zs = [world(o) for o in made['gutter']]; head = .3 + 2.7 * 2
    expect(all(head - .45 < g[:, 2].min() and g[:, 2].max() < head for g in zs), 'the gutters do not hang at the eaves')
    expect(all(world(o)[:, 2].min() < .05 for o in made['downpipe']), 'a downpipe ends over the ground')
    top = world(made['roof'][0])[:, 2].max(); stack = world(made['chimney'][0])[:, 2].max(); near(float(stack - top), .6, .03, 'the chimney stands this far over the ridge')
    expect(any(o.name.endswith('pot') for o in made['chimney']), 'no pot')
    leaf = made['leaf'][0]; co = np.array([v.co[:] for v in leaf.data.vertices]); between(float(np.ptp(co[:, 1])), .035, .06, 'the leaf is this thick')
    knobs = world(made['handle'][0]); hinge = leaf.location.y; expect(knobs[:, 1].max() > hinge and knobs[:, 1].min() < hinge - .044, 'a handle on one side only')
    shut = [tree(o) for o in (made['walls'][0], next(o for o in made['frame'] if o['house opening'] == 'door'))]
    for angle in (20, 55, 85):
        leaf.rotation_euler.z = leaf['house opens'] * math.radians(angle); bpy.context.view_layer.update()
        expect(not any(tree(leaf).overlap(t) for t in shut), f'opened {angle} degrees the leaf runs through its frame or the wall')
    expect(world(leaf)[:, 1].max() > .6, 'the sign in "house opens" swings the door out, not in')
    ys = lambda o: (world(o)[:, 0].min(), world(o)[:, 0].max())
    a = built(house.Plan(RECT, storeys=1)); q = house.Plan(RECT); q.roof('gable', verge=.5); c = built(q); near(float(ys(c['roof'][0])[0]), -.5, .03, 'verge=')
    q = house.Plan(RECT); q.roof('gable', along='y'); c = built(q); near(float(np.ptp(world(c['ridge'][0])[:, 0])), .28, .05, 'along="y" turns the ridge')
    for low, axis in ((0, 1), (2, 1)):
        q = house.Plan(RECT); q.roof('shed', low=low); co = world(built(q)['roof'][0]); at = float(co[np.argmin(co[:, 2]), 1])
        expect((at < 3) == (low == 0), f'low={low}: the roof runs down at y={at:.1f}')
    q = house.Plan(RECT); q.roof('hip'); c = built(q); expect(len(c['ridge']) >= 5 + 2, f'a hip roof has a ridge, four hips and two joints: {[o.name for o in c["ridge"]]}')
    q = house.Plan(RECT); q.window(0, at=3); c = built(q); expect(float(world(c['sill'][0])[:, 1].min()) < -.03, 'the sill does not stand out')
    under = tree(c['ceiling'][0]); w = tree(c['walls'][0])
    for x, y in ((.305, 3), (7.695, 3), (4, .305), (4, 5.695)):
        expect(under.ray_cast(Vector((x, y, 2)), Vector((0, 0, 1)), 2)[0] is not None, f'the ceiling stops short of the wall at {x}, {y}')


@case('check: each thing that floats, is turned wrong or cannot be climbed is said, and a sound model by hand is not')
def _():
    def fresh():
        p = house.Plan(RECT); p.door(0, at=4); p.window(0, at=1.6); p.steps(); return built(p)
    def moved_(kind, axis, d, words, fn):
        made = fresh()
        for o in made[kind]: setattr(o.location, axis, getattr(o.location, axis) + d)
        bpy.context.view_layer.update(); named(fn(), words, 'should fix')
    moved_('roof', 'z', .6, 'nothing on them', hc.sits); moved_('leaf', 'y', -1.0, 'stands free', hc.sits); moved_('stair', 'z', 1.0, 'reach the ground', hc.sits)
    made = fresh(); made['walls'][0].data.flip_normals(); named(hc.walls(), 'inside out', 'must fix')
    made = fresh()
    for d in made['walls'][0].data.uv_layers.active.data: d.uv = (d.uv[1], d.uv[0])
    named(hc.texture(), 'do not run level', 'should fix')
    made = fresh(); me = made['walls'][0].data; me.uv_layers.remove(me.uv_layers.active); named(hc.texture(), 'no UVs', 'should fix')
    made = fresh()
    for m in bpy.data.materials:
        if 'metres' in m: m['metres'] = str(list(m['metres'])); m['units'] = str(list(m['units']))
    expect(not hc.texture(), 'the sizes as text, as an .fbx brings them back')
    s = made['stair'][0]
    s.scale = (1, 1, 1.55); bpy.context.view_layer.update(); named(hc.stairs(), 'steep', 'should fix')
    p = house.Plan(RECT, plinth=.6); p.door(0, at=4); p.steps(going=.36); made = built(p); made['stair'][0].scale = (1, 1, 1.3); bpy.context.view_layer.update(); named(hc.stairs(), 'twice the rise', 'should fix')
    p = house.Plan(RECT, plinth=.6); p.door(0, at=4); p.steps(going=.2); made = built(p); made['stair'][0].scale = (1, 1, 1.45); bpy.context.view_layer.update(); named(hc.stairs(), 'degrees', 'should fix')
    p = house.Plan(RECT); p.roof('gable', pitch=10); built(p); named(hc.sits(), 'no tile lies so flat', 'note')
    for k in (0, 1):                                                  # two houses side by side: each keeps its own low ceiling
        if not k: bpy.ops.wm.read_factory_settings(use_empty=True)
        made = house.build(house.Plan(RECT, storeys=2, storey=2.6), f'h{k}'); made['ceiling'][0].location.z -= .5; made['root'][0].location.x = 20 * k
    bpy.context.view_layer.update(); low = [x for x in hc.scale() if 'between floor and ceiling' in x]; expect(len(low) == 2 and all(x.severity == 'must fix' for x in low), f'{low}')
    me = bpy.data.meshes.new('sheet'); me.from_pydata([(40, 0, 0), (43, 0, 0), (43, 0, 2), (40, 0, 2)], [], [(0, 1, 2, 3)])
    sheet = bpy.data.objects.new('sheet', me); bpy.context.scene.collection.objects.link(sheet); sheet['house'] = 'walls'; sheet.modifiers.new('s', 'SOLIDIFY').thickness = .2
    expect(not hc.walls([sheet]), f'a sheet with a Solidify on it is a wall with thickness: {hc.walls([sheet])}')


@case('a street and a long hall: far from the middle is not a fault')
def _():
    import cottage
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k in range(6): house.build(cottage.cottage(), f'c{k}')['root'][0].location.x = 30 * k
    bpy.context.view_layer.update(); got = hc.inside(); expect(not got, f'{len(got)} findings in a street: {got[:3]}')
    p = house.Plan([(0, 0), (40, 0), (40, 25), (0, 25)]); p.window(0, at=5); p.chimney(); built(p); got = hc.check(quiet=True); expect(not got, f'a hall of 40 by 25 m: {got[:3]}')

@case('walls come back from a .glb with the same UVs and normals, whatever the export check says of their brick')
def _():
    def corners(o):
        me = o.data; me.calc_loop_triangles(); M = o.matrix_world; uv = me.uv_layers.active.data
        return sorted((tuple(round(float(x), 3) for x in M @ me.vertices[me.loops[l].vertex_index].co), tuple(round(float(x), 2) for x in uv[l].uv), tuple(round(float(x), 2) for x in me.corner_normals[l].vector))
                      for t in me.loop_triangles for l in t.loops)
    p = house.Plan([(0, 0), (9, 0), (9, 7), (0, 7)]); p.window(0, at=2); made = built(p, 'h'); w = made['walls'][0]; before = corners(w); path = out('walls.glb')
    bpy.ops.object.select_all(action='DESELECT'); w.select_set(True); bpy.ops.export_scene.gltf(filepath=path, use_selection=True)
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=path)
    after = corners(next(o for o in bpy.context.scene.objects if o.type == 'MESH'))
    off = max(max(abs(a - b) for x, y in zip(p_, q) for a, b in zip(x, y)) for p_, q in zip(before, after))
    expect(len(before) == len(after) and off < .021, f'{len(before)} corners, {len(after)} back, off by {off}')

@case('the small things a builder would see: frame set back, lintels that bear, clear glass, staggered bricks, gutters at the eaves, whole ridges')
def _():
    p = house.Plan(RECT); p.window(0, at=3, width=1.2); made = built(p); frame = world(made['frame'][0]); lintel = world(made['lintel'][0])
    near(float(frame[:, 1].min()), house.RECESS, .005, 'the frame stands this far back in its reveal')
    near(float(np.ptp(lintel[:, 0])), 1.2 + 2 * .15, .03, 'the lintel bears on both sides')
    glass = made['glass'][0].data.materials[0].node_tree.nodes['Principled BSDF']; expect(glass.inputs['Transmission Weight'].default_value > .9, 'the glass is not clear')
    img = next(n.image for n in house.material('brick').node_tree.nodes if n.type == 'TEX_IMAGE'); w, h = img.size; px = np.array(img.pixels[:]).reshape(h, w, 4)
    rows = [np.argwhere(px[int((k + .6) * h / 12), :, 1] > .6).ravel() for k in (0, 1)]
    expect(len(rows[0]) and len(rows[1]) and abs(int(rows[0][0]) - int(rows[1][0])) > w / 16, f'the head joints of two courses stand over each other: {rows[0][:1]}, {rows[1][:1]}')
    top = float(world(made['roof'][0])[:, 2].max()); ends = world(made['roof'][0])[:, 0]
    caps = np.vstack([world(o) for o in made['ridge']]); expect(caps[:, 0].min() < ends.min() + .4 and caps[:, 0].max() > ends.max() - .4, 'the ridge tiles stop short of the gables')
    eave = float(world(made['fascia'][0])[:, 2].min()) + .2
    for g in made['gutter']: between(float(world(g)[:, 2].max()), eave - .1, eave + .2, 'a gutter hangs at the eaves')
    co = world(made['roof'][0]); low = co[co[:, 2] < co[:, 2].min() + .3]
    expect(low[:, 1].min() < world(made['fascia'][0])[:, 1].min() - .04, 'the tiles do not hang over the fascia')
    sill = made['sill'][0]; sill.location.z += .012; bpy.context.view_layer.update(); named(hc.inside(), 'runs into', 'should fix')


@case('a porch fits under the eaves of a bungalow, and every number a refusal advises builds')
def _():
    p = house.Plan([(0, 0), (9, 0), (9, 7), (0, 7)]); p.door(0, at=4); p.window(0, at=2); p.porch(); p.steps(); made = built(p); got = hc.check(quiet=True)
    expect(made.get('porch') and not got, f'{got}')
    expect(world(made['porch'][0])[:, 2].min() > .3 + 2.1, 'the porch hangs into the doorway')
    def advised(make, pattern):
        try: make(None)
        except ValueError as e: words = re.findall(pattern, str(e))
        else: raise AssertionError('nothing was refused')
        values = [float(x) for x in (words[0] if isinstance(words[0], tuple) else words)]
        for v in values: bpy.ops.wm.read_factory_settings(use_empty=True); make(v)
    def corner(wall, at, width):
        def make(v): p = house.Plan(ELL); p.window(wall, at=at if v is None else v, width=width); built(p)
        advised(make, r'may be ([\d.]+) to ([\d.]+)')
    corner(2, 5.5, .9); corner(3, .35, .93)
    for pitch, over in ((60, .6), (50, .5)):
        def make(v):
            p = house.Plan(RECT); p.door(0, at=4); p.window(0, at=1.6); p.roof('hip', pitch=pitch, overhang=over if v is None else v); built(p)
        advised(make, r'overhang of ([\d.]+)')
    def storey(v): p = house.Plan(RECT, storey=2.4 if v is None else v); p.door(0, at=4); p.window(0, at=1.5); built(p)
    advised(storey, r'give ([\d.]+) or more')

@case('every door opens free of its frame and wall the way the page says, inner doors too, whichever way the plan is drawn')
def _():
    for pts in (RECT, [(0, 0), (0, 6), (8, 6), (8, 0)]):
        for a, b in (((4, 0), (4, 6)), ((4, 6), (4, 0))):
            p = house.Plan(pts); p.door(0, at=3); p.partition(a, b); p.door('p0', at=2); made = built(p)
            shut = [tree(o) for o in made['walls'] + made['frame']]
            for leaf in made['leaf']:
                for angle in (20, 55, 85):
                    leaf.rotation_euler.z = leaf['house opens'] * math.radians(angle); bpy.context.view_layer.update()
                    expect(not any(tree(leaf).overlap(t) for t in shut), f'{leaf.name}, {pts[1]}, partition from {a}: opened {angle} degrees it runs through')


@case('the ridge tiles reach every stack, a hip keeps its cap beside one, and the lead of a valley reaches the ridge')
def _():
    p = house.Plan(RECT); p.roof('hip'); p.chimney(at=(.6, 3)); made = built(p)
    caps = np.vstack([world(o) for o in made['ridge']])
    between(float(np.linalg.norm(caps[:, :2] - np.array((2.0, 2.0)), axis=1).min()), 0, 1.3, 'the hip has no cap over its middle: metres to the nearest')
    import cottage
    made = built(cottage.cottage()); end = world(made['valley'][0])[:, :2].max(0)
    near(float(end[0]), 6.85, .03, 'the valley lead stops short of the ridge'); near(float(end[1]), 3.45, .03, 'the valley lead stops short of the ridge')
    q = house.Plan(RECT); q.chimney(at=(4, 1.2)); made = built(q); stack = world(made['chimney'][0]); roof = tree(made['roof'][0])
    top = roof.ray_cast(Vector((4, 1.2, 20)), Vector((0, 0, -1)))[0].z
    expect(stack[:, 2].max() > top + .9, f'a stack down a slope stands {stack[:, 2].max() - top:.2f} m over the tiles')


@case('one porch and one flight to a door, two where there are two, and what does not fit is refused by name')
def _():
    p = house.Plan(RECT); p.door(0, at=3); p.door(2, at=3); p.steps(); p.steps(); p.porch(); p.porch(); made = built(p)
    ys = sorted(float(world(o)[:, 1].mean()) for o in made['stair']); expect(len(ys) == 2 and ys[0] < 0 < 6 < ys[1] and len(made['porch']) == 6, f'flights at y {ys}, {len(made["porch"])} porch parts')
    p = house.Plan(RECT); p.door(0, at=1.5); p.door(0, at=5.5); p.steps((0, 1.5)); p.steps((0, 5.5)); made = built(p)
    xs = sorted(float(world(o)[:, 0].mean()) for o in made['stair']); near(xs[0], 1.5, .1, 'the first flight'); near(xs[1], 5.5, .1, 'the second flight')
    def refused(make, words):
        bpy.ops.wm.read_factory_settings(use_empty=True); raises(lambda: house.build(make()), words); expect(not bpy.data.objects, f'{words!r}: something was left')
    def plan(pts=RECT, roof=None, storey=None, doors=((0, 4),), **k):
        p = house.Plan(pts, storey=storey, **k)
        for w, at in doors: p.door(w, at=at)
        if roof: p.roof(roof)
        return p
    def with_(p, *calls):
        for name, a, k in calls: getattr(p, name)(*a, **k)
        return p
    refused(lambda: with_(plan(), ('steps', (), {}), ('steps', (), {})), 'has its steps already')
    for roof, n in (('hip', 2), (None, 3)):
        refused(lambda: with_(plan(roof=roof), *[('chimney', (), {})] * n), 'stand in another one')
    refused(lambda: with_(plan(), ('chimney', (), dict(at=(2, 3))), ('chimney', (), dict(at=(2.2, 3)))), 'touches the one')
    refused(lambda: with_(plan(roof='flat'), ('roof', ('flat',), dict(parapet=.05))), 'lies in its coping')
    refused(lambda: with_(plan([(0, 0), (9, 0), (9, 6), (5.4, 6), (5.4, 2), (4, 2), (4, 6), (0, 6)], 'flat', 3.0, ((3, 2),)), ('porch', (), dict(out=1.5))), 'wall beside or opposite')
    refused(lambda: with_(plan(ELL, 'flat', 3.0, ((2, 4.1), (3, .9))), ('porch', (2,), {}), ('porch', (3,), {})), 'two porches')
    refused(lambda: with_(plan(ELL, 'flat', 3.0, ((2, 4.1), (3, .9))), ('steps', (2,), {}), ('steps', (3,), {})), 'two flights')
    refused(lambda: with_(plan(doors=((0, 1.0),)), ('steps', (), dict(width=4))), 'wider than wall')
    refused(lambda: with_(plan([(0, 0), (9, 0), (9, 7), (0, 7)]), ('window', (0,), dict(at=5.36)), ('porch', (), {})), 'before the window')
    refused(lambda: plan().door(2, at=3, height=.4), 'is no door'); refused(lambda: house.Plan(RECT, plinth=.02), 'plinth')
    p = house.Plan([(0, 0), (9, 0), (9, 7), (0, 7)]); p.door(0, at=4); p.porch(out=1.5); p.roof('flat'); built(p); expect(not hc.check(quiet=True), f'a porch under a coping: {hc.check(quiet=True)}')


@case('check: what goes right through, and what touches nothing, is named')
def _():
    def fresh():
        p = house.Plan(RECT); p.door(0, at=4); p.window(0, at=1.6); p.chimney(); p.steps(); p.porch(); return built(p)
    def beam(made, lo, hi):
        m = house._Mesh(); m.cell([(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])], lo[2], hi[2], ('m',) * 6)
        house._object('beam', m, bpy.context.scene.collection, made['root'][0], 'beam', {'m': house.material('metal')}); bpy.context.view_layer.update()
    made = fresh(); beam(made, (3, -1, 1.2), (3.1, 8, 1.3)); named(hc.inside(), 'beam runs into h walls', 'should fix')
    def moved_(kind, axis, d, words):
        made = fresh()
        for o in made[kind]: setattr(o.location, axis, getattr(o.location, axis) + d)
        bpy.context.view_layer.update(); named(hc.sits(), words, 'should fix')
    moved_('chimney', 'z', 2, 'does not stand on the roof'); moved_('porch', 'y', -1, 'stands off its wall'); moved_('gutter', 'z', -.5, 'hangs off the eaves')
    moved_('downpipe', 'y', -1, 'no water from a gutter'); moved_('stair', 'y', -.5, 'leads to no door'); moved_('stair', 'x', 3, 'leads to no door')
    made = fresh()
    for o in made['root'][0].children: o.location.z += 2
    bpy.context.view_layer.update(); named(hc.sits(), 'over the ground of its house', 'should fix')
    made = fresh(); bpy.data.objects.remove(made['walls'][0]); named(hc.sits(), 'has no walls', 'should fix')
    p = house.Plan(RECT, storey=3.6); p.door(0, at=4, height=3.0); built(p); expect(not hc.sits(), f'a high door is in its frame: {hc.sits()}')


@case('handles, plinth, downpipes, courses, bevels, the collection and the seed are as the page says')
def _():
    p = house.Plan(RECT); p.door(0, at=4); p.window(0, at=1.6); made = built(p)
    knob = world(made['handle'][0]); between(float(knob[:, 2].mean()) - .3, .9, 1.15, 'the handle over the floor')
    near(float(world(made['plinth'][0])[:, 1].min()), -house.PLINTH_OUT, .012, 'the plinth stands out from the wall')
    expect(len(made['downpipe']) == 2, f'{len(made["downpipe"])} downpipes')
    me = made['roof'][0].data; uv = me.uv_layers.active.data
    v = [uv[i].uv[1] for f in me.polygons if me.materials[f.material_index].name == 'house tile' and .05 < f.normal.z < .999 for i in f.loop_indices]
    near(float(min(v)), 0, .02, 'the courses start at the eave')
    sharp = house.triangles(built(simple())); bpy.ops.wm.read_factory_settings(use_empty=True); plain = house.triangles(house.build(simple(), 'h', bevel=False))
    expect(plain < sharp - 100, f'bevel=False: {plain} triangles, {sharp} with')
    bpy.ops.wm.read_factory_settings(use_empty=True); c = bpy.data.collections.new('street'); bpy.context.scene.collection.children.link(c); made = house.build(simple(), 'h', collection=c)
    expect(made['walls'][0].name in c.objects, 'collection= is not used')
    hung = set()
    for seed in range(1, 6):
        q = house.Plan(RECT, storeys=2, seed=seed)
        for s_ in (0, 1):
            for at in (1.6, 4, 6.4): q.window(0, at=at, storey=s_)
        hung.add(tuple(sorted(o.name for o in built(q)['curtain'])))
    expect(len(hung) > 1, 'every seed hangs the same curtains')
    built(simple()); house.drawn(); m = house.material('brick'); house.fade(m)
    into = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].links[0].from_node
    expect(into.type == 'MIX', 'fade() does not stand between the picture and the surface')
    house.drawn(); expect(len([i for i in bpy.data.images if 'picture' in i.name]) <= 3, f'old pictures stay: {[i.name for i in bpy.data.images]}')

@case('a short ridge takes its chimney down a slope, and wings of nearly one width meet under one sound joint')
def _():
    for dy in (.78, .1, .3):
        p = house.Plan([(0, 0), (7.76, 0), (7.76, 7.76 + dy), (0, 7.76 + dy)], storeys=2); p.roof('hip', pitch=30); p.chimney(); made = built(p)
        got = hc.check(quiet=True); expect(not got, f'a ridge of {dy} m: {got}')
    stack = world(made['chimney'][0]); expect(len(made['chimney']) >= 2 and stack[:, 2].max() > 0, 'no chimney was built')
    c, n = math.cos(math.radians(-145)), math.sin(math.radians(-145))
    p = house.Plan([(20 + c * x - n * y, n * x + c * y) for x, y in ((0, 0), (11.46, 0), (11.46, 6.55), (6.66, 6.55), (6.66, 10.61), (0, 10.61))], storeys=3, storey=3.0)
    p.roof('gable', pitch=40); made = built(p); got = hc.check(quiet=True); expect(not got, f'wings of 6.55 and 6.66 m: {got}')
    to, _ = house._local(p)
    for o in made['ridge']:
        if 'joint' not in o.name: continue
        caps = [tree(q) for q in made['ridge']]; roof = tree(made['roof'][0]); mid = world(o).mean(0)
        for dx, dy in ((0, 0), (.06, 0), (-.06, 0), (0, .06), (0, -.06)):
            from_ = Vector((float(mid[0]) + dx, float(mid[1]) + dy, 60)); down = Vector((0, 0, -1))
            top = max(h[0].z for h in (t.ray_cast(from_, down) for t in caps) if h[0]); tiles = roof.ray_cast(from_, down)[0].z
            expect(top > tiles - .001, f'the tiles show through {o.name} by {tiles - top:.3f} m')

@case('a turned plan typed in whole millimetres is square, with its roof and partitions; two degrees off is not')
def _():
    c, n = math.cos(math.radians(-145)), math.sin(math.radians(-145))
    local = ((0, 0), (11.46, 0), (11.46, 6.55), (6.66, 6.55), (6.66, 10.61), (0, 10.61))
    pts = [(round(20 + c * x - n * y, 3), round(n * x + c * y, 3)) for x, y in local]
    p = house.Plan(pts, storeys=2)
    for i, w in enumerate(p.walls): expect(abs(w.d.dot(p.walls[i - 1].d)) < 1e-5, f'wall {i} is not square to the one before')
    for q, typed in zip(p.points, pts): between((q - Vector(typed)).length, 0, .005, 'a corner moved, metres')
    def turned(x, y): return (round(20 + c * x - n * y, 3), round(n * x + c * y, 3))
    p.door(0, at=3); p.partition(turned(5, 0), turned(5, 10.61)); p.roof('gable', pitch=40); made = built(p)
    got = hc.check(quiet=True); expect(not got, f'{got}')
    mid = turned(6, 0); expect(len(house.Plan(pts[:1] + [mid] + pts[1:]).points) == 6, 'a point typed in the middle of a wall stayed a corner')
    off = [list(q) for q in local]; off[1][1] -= 11.46 * math.tan(math.radians(2))
    bpy.ops.wm.read_factory_settings(use_empty=True); q = house.Plan(off)
    near(float(q.points[1].y), -.4002, .001, 'a wall two degrees off was straightened'); raises(lambda: q.roof('gable'), 'square corners')

main()
