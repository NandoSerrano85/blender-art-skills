"""lowpoly.py (modeling): the strip method, legs, limbs, shells, colours, reference planes, the triangle budget and the silhouette measure."""
import math, os, re, sys

from harness import ROOT, case, expect, flagged, main, metric, near, out, use

use('blender-modeling')
import bpy, bmesh
from mathutils import Vector
import build as b, lowpoly as lp, mesh_check

# a dog-like body: (y, z_low, z_high) tail to nose, two leaning loops for the neck
POINTS = [(.30, .30, .38), (.20, .26, .44), (.02, .28, .43), (-.14, .22, .45), ((-.22, .52), (-.28, .30)), ((-.34, .56), (-.36, .40)), (-.46, .42, .48)]
WIDTHS = [.08, .18, .16, .20, .11, .14, .05]
LEGS = lambda: [lp.leg(-.12, .09), lp.leg(.18, .11, end='hind')]


def dog(**k):
    k.setdefault('quiet', True); return lp.from_side_outline('dog', POINTS, WIDTHS, legs=LEGS(), **k)


def faults(obj):
    """(edges not shared by two faces, faces that are not quads, points that belong to no face)."""
    bm = bmesh.new(); bm.from_mesh(obj.data)
    got = (sum(len(e.link_faces) != 2 for e in bm.edges), sum(len(f.verts) != 4 for f in bm.faces), sum(not v.link_faces for v in bm.verts)); bm.free(); return got


def twins(obj):
    """How many points have no twin at -x."""
    have = {(round(v.co.x, 5), round(v.co.y, 5), round(v.co.z, 5)) for v in obj.data.vertices}
    return sum((round(-x, 5) + 0.0, y, z) not in have for x, y, z in have)


def raises(call, *words):
    try: call()
    except ValueError as e:
        expect(all(w in str(e) for w in words), f'the error does not say {words}: {e}'); return str(e)
    raise AssertionError(f'no error, expected one saying {words}')


def world_points(obj): return [obj.matrix_world @ v.co for v in obj.data.vertices]


def inside(obj):
    bm = bmesh.new(); bm.from_mesh(obj.data); v = bm.calc_volume(signed=True); bm.free(); return v


@case('the strip body is one closed skin of quads, mirrored with the middle welded, soles flat on the floor, a loop at every joint')
def _():
    o = dog()
    expect(faults(o) == (0, 0, 0), f'open or non-manifold edges, faces that are not quads, loose points: {faults(o)}')
    expect(faults(dog(sides=16)) == (0, 0, 0), f'legs two faces wide leave something inside the hole: {faults(dog(sides=16))}')
    expect(twins(o) == 0, f'{twins(o)} points have no mirror twin')
    expect(inside(o) > 0, 'the faces point inward')
    expect(any(abs(v.co.x) < 1e-6 for v in o.data.vertices), 'nothing lies on the middle line')
    lowest = [v.co for v in o.data.vertices if v.co.z < .002]
    expect(lowest and all(abs(p.z) < 1e-6 for p in lowest), 'the soles are not flat on the floor')
    soles = {(p.x > 0, p.y > 0) for p in lowest}; expect(len(soles) == 4, f'four feet, found {len(soles)}')
    heights = [v.co.z for v in o.data.vertices]
    for leg, joints in o['joints'].to_dict().items():
        for name, at in joints.items(): expect(min(abs(at[2] - z) for z in heights) < 2e-4, f'{leg}: no loop at the {name}, {at[2]} m up')
    j = o['joints'].to_dict()
    expect(j['hind.L']['knee'][1] < j['hind.L']['hock'][1] - .05, 'the hind knee should sit forward of the hock')
    expect(j['front.L']['elbow'][2] > j['front.L']['wrist'][2], 'the front elbow is above the wrist')
    rows, _ = mesh_check.check([o], closed=True, quiet=True)
    expect(not [n for n in rows[0][2] if n.severity != 'note'], f'mesh_check complains of a sound body: {rows[0][2]}')
    expect(not any(p.use_smooth for p in o.data.polygons), 'a low-poly body is flat shaded')
    wide = lambda mass: max(p.x for p in world_points(lp.from_side_outline('h', POINTS, WIDTHS, legs=[lp.leg(-.12, .09, mass=mass)], quiet=True))
                            if -.16 < p.y < -.08 and p.z > .27)
    expect(wide(1.3) > wide(1.0) * 1.1, f'mass=1.3 did not swell the shoulder: {wide(1.3):.3f} m against {wide(1.0):.3f} m')


@case('the side silhouette is the outline it was built from; another outline is told apart')
def _():
    plain = lp.from_side_outline('log', POINTS, WIDTHS, quiet=True)
    strip = [p[0] if len(p) == 2 else (p[0], p[2]) for p in POINTS] + [p[1] if len(p) == 2 else (p[0], p[1]) for p in POINTS[::-1]]
    got = lp.compare(plain, strip, quiet=True)
    metric('strip body against its outline', got['agree'], better='higher')
    expect(got['agree'] > .99 and not got['notes'], f'the body does not keep its outline: {got}')
    o = dog(); whole = lp.compare(o, quiet=True)
    metric('body with legs against its outline', whole['agree'], better='higher')
    expect(whole['agree'] > .975 and not whole['notes'], f'legs and all: {whole}')
    taller = [(y, z * 1.15) for y, z in strip]
    got = lp.compare(plain, taller, quiet=True)
    expect(flagged(got['notes'], 'not covered') and flagged(got['notes'], 'sticks out'), f'an outline 15 % higher went unnoticed: {got}')
    plain.scale = (1, 1, 1.15); bpy.context.view_layer.update()
    expect(flagged(lp.compare(plain, strip, quiet=True)['notes'], 'sticks out'), 'a body stretched after building went unnoticed')
    raises(lambda: lp.compare(b.box('box', (1, 1, 1)), quiet=True), 'give outline=')


@case('every builder stays inside its budget by taking fewer sides, and says the smallest budget that works')
def _():
    rich = lp.spent(dog())['triangles']
    for budget in (1500, 500, 420):
        o = dog(budget=budget); n = lp.spent(o)['triangles']
        expect(n <= budget, f'budget {budget}, spent {n}'); mesh_check.over_budget(n, budget)
    expect(lp.spent(dog(budget=420))['triangles'] < rich, 'a smaller budget bought nothing smaller')
    said = raises(lambda: dog(budget=100), 'raise budget=', 'fewer')
    least = int(re.search(r'raise budget= to ([\d,]+)', said)[1].replace(',', ''))
    expect(lp.spent(dog(budget=least))['triangles'] == least, 'the budget the error names does not work')
    where = lp.spent(dog())['where']
    expect(set(where) == {'body', 'first end', 'last end', 'front leg', 'hind leg'} and sum(where.values()) == rich, f'the report does not add up: {where}')
    t = lp.limb('tail', [(0, 0, .3, .05), (0, .2, .3, .02)], sides=12, budget=30, quiet=True)
    expect(lp.spent(t)['triangles'] <= 30, 'a limb went over its budget')
    raises(lambda: lp.limb('tail', [(0, 0, .3, .05), (0, .2, .3, .02)], budget=8), 'raise budget=')
    raises(lambda: dog(budget=0), 'above 0')
    raises(lambda: lp.shell('coat', dog(), lambda c, n, p: True, .01, budget=40, quiet=True), 'over the budget', 'fewer faces')
    metric('dog body triangles', rich, better='lower')


@case('fault: mesh_check names what costs most when the triangle budget is broken, modifiers, instances and curves counted')
def _():
    o = dog(); ball = b.blob('ball', [((0, 1, .3), .2)])
    n = lp.spent(o)['triangles']
    rows, total = mesh_check.check([o], budget=n, quiet=True)
    expect(not any(r[0] == 'budget' for r in rows) and total == n, f'exactly the budget was refused: {total}')
    rows, total = mesh_check.check([o, ball], budget=n, quiet=True)
    said = [f for r in rows if r[0] == 'budget' for f in r[2]]
    expect(said and said[0].severity == 'must fix' and flagged(said, 'over the budget', 'ball'), f'not named: {said}')
    rows, _ = mesh_check.check([o], budget=n - 1, quiet=True)
    expect(flagged([f for r in rows for f in r[2]], 'dog', 'body', 'leg'), 'the parts of a low-poly body are not named')
    o.modifiers.new('s', 'SUBSURF'); o.modifiers['s'].levels = 0; o.modifiers['s'].render_levels = 1
    _, total = mesh_check.check([o], budget=n, quiet=True)
    expect(total > 3 * n, f'a Subdivision of the render was not counted: {total}')
    o.modifiers.clear()
    group = bpy.data.collections.new('pair'); bpy.context.scene.collection.children.link(group)
    for c in list(o.users_collection): c.objects.unlink(o)
    group.objects.link(o); bpy.context.view_layer.layer_collection.children['pair'].exclude = True
    inst = bpy.data.objects.new('herd', None); bpy.context.scene.collection.objects.link(inst); inst.instance_type = 'COLLECTION'; inst.instance_collection = group
    got = dict((name, k) for name, k, _ in mesh_check.triangles([inst]))
    expect(got.get('herd') == n, f'an instance was not counted: {got}')
    curve = bpy.data.curves.new('wire', 'CURVE'); curve.dimensions = '3D'; curve.bevel_depth = .02
    s = curve.splines.new('POLY'); s.points.add(1); s.points[0].co = (0, 0, 0, 1); s.points[1].co = (0, 0, 1, 1)
    w = bpy.data.objects.new('wire', curve); bpy.context.scene.collection.objects.link(w)
    expect(dict((a, k) for a, k, _ in mesh_check.triangles([w])).get('wire', 0) > 0, 'a curve with thickness was not counted')


@case('ring_body spreads loops along two profiles, lying or upright')
def _():
    o = lp.ring_body('seal', [(-.4, .05, .15), (0, 0, .35), (.4, .05, .1)], [(-.4, .05), (-.1, .3), (.4, .04)], rings=5, quiet=True)
    expect(faults(o) == (0, 0, 0) and twins(o) == 0, f'not sound: {faults(o)}')
    loops = len({round(v.co.y, 4) for v in o.data.vertices})
    expect(6 <= loops <= 10, f'{loops} loops for rings=5 and the points of both profiles')
    near(max(v.co.x for v in o.data.vertices) * 2, .3, .02, 'width of the ribs')
    e = lp.ring_body('egg', [(0, -.05, .05), (.3, -.2, .2), (.6, -.04, .04)], [(0, .1), (.3, .36), (.6, .06)], upright=True, quiet=True)
    near(max(v.co.z for v in e.data.vertices), .6, 1e-6, 'height of the upright body'); expect(faults(e) == (0, 0, 0), 'the egg is not closed')
    raises(lambda: lp.ring_body('x', [(0, 0, 1)], [(0, 1), (1, 1)]), 'two points')
    raises(lambda: lp.ring_body('x', [(0, 0, .1), (1, 0, .1)], [(0, .1), (1, .1)], upright=True, legs=[lp.leg(.5, .1)]), 'lp.limb')


@case('a loop, a leg or a limb that cannot be built is refused with what to do')
def _():
    go = lambda legs: lambda: lp.from_side_outline('x', POINTS, WIDTHS, legs=legs, quiet=True)
    raises(go([lp.leg(2.0, .09)]), 'off the body', 'move the leg')
    raises(go([lp.leg(-.12, .12), lp.leg(-.08, .12)]), 'same faces', 'move them apart')
    raises(go([lp.leg(-.12, .09, joints=[('a', -.12, .1, .02, .02), ('sole', -.12, .05, .02, .02)])]), 'floor')
    raises(go([lp.leg(-.12, .09, x=.001, joints=[('sole', -.12, 0, .05, .05)])]), 'run into each other')
    raises(lambda: lp.leg(0, .1, end='middle'), "'front' or 'hind'"); raises(lambda: lp.leg(0, .1, stance='wheel'), 'paw'); raises(lambda: lp.leg(0, 0), 'above 0')
    raises(lambda: lp.from_side_outline('x', POINTS, WIDTHS[:-1]), 'one width for each')
    raises(lambda: lp.from_side_outline('x', POINTS, [0] * len(POINTS)), 'above 0')
    raises(lambda: lp.from_side_outline('x', POINTS, WIDTHS, sides=10), '8, 12 or 16')
    raises(lambda: lp.from_side_outline('x', [(0, 0, 0), (1, 0, 1)], [.1, .1]), 'no height')
    raises(lambda: lp.limb('x', [(0, 0, 0, .1)]), 'two points or more'); raises(lambda: lp.limb('x', [(0, 0, 0, .1), (0, 0, 1, .1)], sides=5), 'even')
    raises(lambda: lp.limb('x', [(0, 0, 0, .1), (0, 0, 1, .1)], mirror=True), 'mirror=False')


@case('a limb is a closed tube of quads with a loop at each joint, mirrored on request, its end on the floor flat')
def _():
    o = lp.limb('toe', [(.1, 0, .05, .02), (.1, -.08, 0, .01)], sides=6, mirror=True, quiet=True)
    expect(faults(o) == (0, 0, 0) and twins(o) == 0 and inside(o) > 0, f'not sound: {faults(o)}, {twins(o)}')
    low = [w.z for w in world_points(o) if w.y < -.06]
    expect(low and all(abs(z) < 1e-6 for z in low), f'the end at z = 0 is not flat on the floor: {low}')
    bent = lp.limb('tail', [(0, 0, .3, .04), (0, .2, .3, .03), (0, .3, .45, .01)], sides=8, quiet=True)
    expect(lp.spent(bent)['triangles'] == 2 * (8 * 2 + 3 * 2), 'not one loop at each point')
    near((bent.matrix_world.translation - Vector((0, 0, .3))).length, 0, 1e-6, 'a limb turns about its first joint')
    far = lp.limb('ear', [(.05, -2, 1, .03), (.07, -2, 1.1, .002)], sides=4, mirror=True, quiet=True)
    rows, _ = mesh_check.check([far], closed=True, quiet=True)
    expect(not [n for n in rows[0][2] if n.severity != 'note'], f'mesh_check complains of a sound limb far from the world origin: {rows[0][2]}')


@case('a shell follows the body it grew from, closed, and refuses to be sunk into it')
def _():
    o = dog()
    saddle = lp.shell('saddle', o, lambda c, n, p: p == 'body' and n.z > .5 and -.05 < c.y < .15, .02, lift=.004, quiet=True)
    expect(faults(saddle) == (0, 0, 0) and twins(saddle) == 0 and inside(saddle) > 0, f'not sound: {faults(saddle)}')
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())
    gaps = [(w - tree.find_nearest(w)[0]).length for w in world_points(saddle)]
    expect(min(gaps) > .001 and max(gaps) < .03, f'it does not lie just over the body: {min(gaps):.4f} to {max(gaps):.4f} m')
    moved = lp.shell('peak', o, lambda c, n, p: p == 'body' and n.z > .5, .02, move=lambda co, outer: co + Vector((0, 0, .1)), quiet=True)
    expect(min(w.z for w in world_points(moved)) > min(w.z for w in world_points(saddle)) + .05, 'move= did nothing')
    raises(lambda: lp.shell('x', o, lambda c, n, p: True, .02, lift=-.002), 'stripes')
    raises(lambda: lp.shell('x', o, lambda c, n, p: False, .02), 'picked no face', 'hind leg')
    raises(lambda: lp.shell('x', o, lambda c, n, p: True, 0), 'thickness')


@case('face colours without textures, and one palette picture with each face on its swatch')
def _():
    o = dog()
    lp.colour(o, '#c06020', where=lambda c, n, p: p == 'body')
    mats = [m.name for m in o.data.materials]
    expect(mats == ['flat #b0b0b0', 'flat #c06020'], f'faces not picked should stay grey: {mats}')
    lp.colour(o, '#202020', where=lambda c, n, p: p.endswith('leg'))
    ears = lp.limb('ears', [(.05, 0, .5, .03), (.07, 0, .6, .002)], sides=4, mirror=True, quiet=True); lp.colour(ears, '#c06020')
    expect(ears.data.materials[0] == o.data.materials[1], 'the same colour made two materials')
    before = {p.index: o.data.materials[p.material_index]['hex'] for p in o.data.polygons}
    path = out('palette.png'); m = lp.palette([o, ears], path)
    expect(os.path.isfile(path) and [x for x in o.data.materials] == [m] and [x for x in ears.data.materials] == [m], 'not one shared material')
    img = bpy.data.images.load(path); w, h = img.size; px = list(img.pixels)
    uv = o.data.uv_layers['palette'].data
    for p in o.data.polygons:
        u = sum(uv[i].uv.x for i in p.loop_indices) / p.loop_total; v = sum(uv[i].uv.y for i in p.loop_indices) / p.loop_total
        k = 4 * (int(v * h) * w + int(u * w)); got = '#' + ''.join(f'{round(c * 255):02x}' for c in px[k:k + 3])
        expect(got == before[p.index], f'face {p.index} was {before[p.index]} and now shows {got}')
    expect(o.data.polygons[0].area > 0 and len({tuple(uv[i].uv) for i in o.data.polygons[0].loop_indices}) == 4, 'a face has no island in the picture')
    raises(lambda: lp.palette([b.box('box', (1, 1, 1))], path), 'colour()')
    raises(lambda: lp.colour(o, 'red'), '#rrggbb'); raises(lambda: lp.colour(o, '#000000', where=lambda c, n, p: False), 'picked no face')


@case('a reference picture stands at the right size, faded, locked and never rendered', needs='pillow')
def _():
    from PIL import Image
    path = out('side.png'); Image.new('RGB', (200, 100), (255, 255, 255)).save(path)
    e = lp.reference(path, 'side', height=.8, top=10, sole=90, middle=50)
    near(e.empty_display_size, 200 * .01, 1e-6, 'width of the picture in metres')
    bpy.context.view_layer.update()
    def world(col, row):                                      # a pixel of the picture in the scene, rows from the top
        w, h = 200, 100; big = e.empty_display_size / max(w, h)
        return e.matrix_world @ Vector(((col + e.empty_image_offset[0] * w) * big, (h - row + e.empty_image_offset[1] * h) * big, 0))
    at = world(50, 90); near(at.z, 0, 1e-5, 'the sole row is on the floor'); near(at.y, 0, 1e-5, 'the middle column is at y = 0')
    near(world(50, 10).z, .8, 1e-5, 'the top row is at the height')
    expect(world(150, 90).y > .5, 'the side picture has its nose to the left as seen from +X, so right of the middle is +Y')
    expect(e.hide_render and e.hide_select and all(e.lock_location) and e.color[3] < .5 and e.location.x < 0, 'not faded, locked and out of the way')
    f = lp.reference(path, 'front', height=1); bpy.context.view_layer.update()
    expect(f.location.y > 0 and abs(f.matrix_world.to_3x3().col[0].x - 1) < 1e-5, 'the front picture does not face -Y')
    raises(lambda: lp.reference(path, 'top', height=1), "'front' or 'side'"); raises(lambda: lp.reference(path + 'x', 'side', height=1), 'no picture')
    raises(lambda: lp.reference(path, 'side', height=1, top=80, sole=20), 'top above sole')


@case('one number of an animal changes and it stays whole: closed, mirrored, in budget, soles on the floor, nothing through itself')
def _():
    sys.path.insert(0, os.path.join(ROOT, 'research_notes', 'Low poly animals'))
    import animals                                              # the fox of the sheet, from the same call
    bodies = {}
    for label, numbers in (('as drawn', {}), ('longer legs', {'leg': .12}), ('shorter legs', {'leg': -.04}), ('short muzzle', {'muzzle': .4}),
                           ('long muzzle', {'muzzle': 1.3}), ('fat', {'fat': 1.5}), ('thin', {'fat': .75}), ('all three', {'leg': .12, 'muzzle': .6, 'fat': 1.3})):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        parts = animals.fox(**numbers); o = parts[0]
        expect(faults(o) == (0, 0, 0) and twins(o) == 0, f'{label}: open edges, not quads, loose points {faults(o)}; {twins(o)} without a twin')
        lowest = [p for p in world_points(o) if p.z < .002]
        expect(lowest and all(abs(p.z) < 1e-6 for p in lowest), f'{label}: the soles are not flat on the floor')
        hits = mesh_check.self_hits(o, quiet=True); expect(hits['inside'] + hits['other'] == 0, f'{label}: the body passes through itself: {hits["notes"]}')
        rows, total = mesh_check.check(parts, closed=True, budget=1500, quiet=True)
        bad = [(r[0], str(n)) for r in rows for n in r[2] if n.severity != 'note']
        expect(total <= 1500 and not bad, f'{label}: {total} triangles, {bad}')
        bodies[label] = (max(p.z for p in world_points(o)), min(p.y for p in world_points(o)), max(p.x for p in world_points(o)))
    drawn = bodies['as drawn']
    near(bodies['longer legs'][0] - drawn[0], .12, .002, 'longer legs raise the fox by what was asked')
    expect(bodies['short muzzle'][1] > drawn[1] + .06, f'the muzzle is no shorter: {bodies["short muzzle"][1]} against {drawn[1]}')
    expect(bodies['fat'][2] > drawn[2] * 1.3, f'fat did not widen the fox: {bodies["fat"][2]} against {drawn[2]}')


@case('the example on the low-poly page runs and keeps its budget')
def _():
    with open(os.path.join(ROOT, 'skills', 'blender-modeling', 'references', 'low-poly.md'), encoding='utf-8') as f: code = re.search(r'```python\n(.*?)```', f.read(), re.S)[1]
    here = {}; exec(code, here)
    parts = [here['body'], here['tail'], here['ears']]
    rows, total = mesh_check.check(parts, closed=True, budget=1500, quiet=True)
    expect(total <= 1500 and not [n for r in rows for n in r[2] if n.severity == 'must fix'], f'{total} triangles, {rows}')
    metric('page fox triangles', total, better='lower')


main()
