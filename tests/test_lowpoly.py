"""lowpoly.py (modeling): the strip method, legs, limbs, shells, colours, reference planes, the triangle budget and the silhouette measure."""
SECONDS = 20
import contextlib, io, math, os, re, sys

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
        for name, at in joints.items():
            if '.' not in leg or name in ('shoulder', 'hip'): continue       # the spine, and the points inside the body
            expect(min(abs(at[2] - z) for z in heights) < 2e-4, f'{leg}: no loop at the {name}, {at[2]} m up')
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
    expect(f.hide_render and f.location.y > 0 and abs(f.matrix_world.to_3x3().col[0].x - 1) < 1e-5, 'the front picture does not face -Y')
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


def crossing(obj): return mesh_check.self_hits(obj, quiet=True)['inside']


def dog_of(points=POINTS, widths=WIDTHS, legs=None, **k):
    k.setdefault('quiet', True); return lp.from_side_outline('d', points, widths, legs=LEGS() if legs is None else legs, **k)


@case('no budget and no shape gets a skin that passes through itself: sound, or an error that says where and what to do')
def _():
    built = 0
    animals = {'dog': (POINTS, WIDTHS, LEGS()),
               'fox': ([(.25, .27, .34), (.18, .235, .40), (.04, .245, .385), (-.09, .19, .395), (-.17, .185, .42), ((-.215, .465), (-.265, .285)), ((-.27, .535), (-.295, .355)), ((-.355, .51), (-.36, .355)), (-.49, .385, .418)],
                       [.08, .17, .135, .185, .18, .125, .195, .17, .032], [lp.leg(-.135, .085, x=.07), lp.leg(.155, .11, end='hind', x=.08)]),
               'cat': ([(.22, .22, .30), (.14, .17, .34), (-.08, .16, .34), (-.16, .18, .38), ((-.20, .44), (-.25, .28)), (-.34, .30, .40)], [.07, .15, .16, .10, .13, .05], [lp.leg(-.1, .07), lp.leg(.14, .08, end='hind')]),
               'squirrel': ([((.10, .58), (.10, .62)), ((.30, .60), (.34, .66)), ((.36, .45), (.42, .45))] + POINTS, [.04] * 3 + WIDTHS, LEGS()),
               'grazing': (POINTS[:4] + [((-.22, .40), (-.24, .24)), ((-.34, .26), (-.28, .14)), (-.44, .06, .15)], [.08, .18, .16, .20, .11, .13, .05], LEGS())}
    for label, (points, widths, legs) in animals.items():
        for order in (1, -1):
            for budget in (None, 1500, 900, 700, 600, 500, 430, 420, 380, 300):
                bpy.ops.wm.read_factory_settings(use_empty=True)
                try: o = lp.from_side_outline(label, points[::order], widths[::order], legs=legs, budget=budget, sides=16, quiet=True)
                except ValueError as e:
                    expect('budget' in str(e) or 'cannot be built' in str(e), f'{label} {budget}: {e}'); continue
                built += 1; expect(crossing(o) == 0 and faults(o) == (0, 0, 0), f'{label}, order {order}, budget {budget}: {crossing(o)} triangles cross, {faults(o)}')
                expect(budget is None or lp.spent(o)['triangles'] <= budget, f'{label}: over the budget of {budget}')
                knee = o['joints']['hind.L']['knee']; expect(knee[2] < .3 and knee[1] > 0, f'{label}, order {order}: the hind leg grew from the wrong place, knee at {list(knee)}')
                elbow = o['joints']['front.L']['elbow']; expect(elbow[2] < .3 and elbow[1] < 0, f'{label}, order {order}: the front leg grew from the wrong place, elbow at {list(elbow)}')
    expect(built > 60, f'only {built} of the sweep were built at all')
    raises(lambda: lp.limb('hook', [(0, 0, 0, .2), (0, .3, 0, .2), (0, 0, .1, .2)], quiet=True), 'cannot be built', 'pass through', 'ease the bend')


@case('loops that would wring the body are refused by name')
def _():
    swapped = list(POINTS); swapped[2] = (.02, .43, .28)
    raises(lambda: dog_of(swapped), 'z_low is above z_high')
    order = list(POINTS); order[1], order[2] = order[2], order[1]
    raises(lambda: dog_of(order), 'doubles back', 'in order')
    leaning = list(POINTS); leaning[4] = ((-.30, .52), (-.22, .30)); leaning[5] = ((-.22, .56), (-.36, .40))
    raises(lambda: dog_of(leaning), 'cross')
    for k in (0, 4, 5):                                       # a leaning loop the wrong way round is named, also the first
        q = [((p[0], p[2]), (p[0], p[1])) if len(p) == 3 else p for p in POINTS]; q[k] = q[k][::-1]
        raises(lambda: dog_of(q), f'loop {k} of points', 'wrong way round')
    raises(lambda: dog_of([(y, b, a) for y, a, b in POINTS[:4]], WIDTHS[:4], legs=[]), 'change the two round')
    mirrored = [(-p[0], p[1], p[2]) if len(p) == 3 else tuple((-y, z) for y, z in p) for p in POINTS]
    raises(lambda: dog_of(mirrored, legs=[lp.leg(.12, .09), lp.leg(-.18, .11, end='hind')]), 'faces +Y', 'y -> -y')
    raises(lambda: dog_of(POINTS + [POINTS[0]], WIDTHS + [WIDTHS[0]]), 'same place')
    raises(lambda: lp.from_side_outline('x', [(0, .3), (1, .3), (1, .5), (0, .5)], [.1] * 4), 'polygon', '(y, z_low, z_high)')
    raises(lambda: lp.from_side_outline('x', POINTS, WIDTHS, legs=lp.leg(-.1, .09)), 'a list')
    raises(lambda: dog_of(legs=[lp.leg(.28, .11)]), 'y=0.28', 'fits from')
    raises(lambda: lp.leg(0, .1, x=-.07), '0 or more')
    raises(lambda: dog_of(legs=[lp.leg(-.12, .09, x=0)]), 'run into each other')
    raises(lambda: lp.from_side_outline('d', [(.3, .2, .4), (-.3, .2, .4)], [.3, .3], legs=[lp.leg(0, .16, stance='flat', x=.07)], quiet=True), 'run into each other')
    raises(lambda: lp.from_side_outline('d', [(.3, .2, .4), (-.3, .2, .4)], [.2, .2], legs=[lp.leg(0, .16, stance='flat', x=.04)], quiet=True), 'run into each other')
    raises(lambda: dog_of(legs=[lp.leg(-.12, .09, joints=[('a', -.12, .1, .02, .02), ('b', -.12, .15, .02, .02), ('sole', -.12, 0, .02, .02)])]), 'not below')


@case('every stance keeps its shape: where the joints stand, how thick the leg is at each, where the foot points')
def _():
    body = [(.6, .5, .8), (0, .5, .82), (-.6, .5, .8)]
    want = {  # a leg .1 wide, foot at x .12, under a belly .5 m up: {joint: (x, y, z, width, depth)}, the toe and the heel of the sole
    ('bird', 'front') : ({'feathers': (0.121, 0.01, 0.36, 0.06, 0.068), 'hock': (0.121, 0.045, 0.25, 0.026, 0.026), 'ankle': (0.12, -0.005, 0.045, 0.022, 0.022), 'sole': (0.12, -0.06, 0.0, 0.068, 0.16)}, -0.14, 0.02) ,
    ('bird', 'hind') : ({'feathers': (0.121, 0.01, 0.36, 0.06, 0.068), 'hock': (0.121, 0.045, 0.25, 0.026, 0.026), 'ankle': (0.12, -0.005, 0.045, 0.022, 0.022), 'sole': (0.12, -0.06, 0.0, 0.068, 0.16)}, -0.14, 0.02) ,
    ('column', 'front') : ({'knee': (0.121, 0.0, 0.275, 0.068, 0.094), 'ankle': (0.12, 0.0, 0.08, 0.092, 0.092), 'sole': (0.12, -0.01, 0.0, 0.108, 0.116)}, -0.068, 0.048) ,
    ('column', 'hind') : ({'knee': (0.121, 0.0, 0.275, 0.068, 0.094), 'ankle': (0.12, 0.0, 0.08, 0.092, 0.092), 'sole': (0.12, -0.01, 0.0, 0.108, 0.116)}, -0.068, 0.048) ,
    ('flat', 'front') : ({'knee': (0.121, 0.0, 0.275, 0.068, 0.088), 'ankle': (0.12, 0.0, 0.11, 0.076, 0.076), 'sole': (0.12, -0.1, 0.0, 0.1, 0.18)}, -0.19, -0.01) ,
    ('flat', 'hind') : ({'knee': (0.121, 0.0, 0.275, 0.068, 0.088), 'ankle': (0.12, 0.0, 0.11, 0.076, 0.076), 'sole': (0.12, -0.1, 0.0, 0.1, 0.18)}, -0.19, -0.01) ,
    ('hoof', 'front') : ({'elbow': (0.154, 0.0, 0.43, 0.018, 0.08), 'wrist': (0.141, -0.005, 0.25, 0.042, 0.05), 'cannon': (0.137, 0.0, 0.21, 0.03, 0.036), 'fetlock': (0.127, 0.0, 0.085, 0.034, 0.04), 'coronet': (0.123, -0.02, 0.035, 0.044, 0.048), 'sole': (0.12, -0.03, 0.0, 0.06, 0.068)}, -0.064, 0.004) ,
    ('hoof', 'hind') : ({'knee': (0.156, -0.035, 0.435, 0.014, 0.104), 'hock': (0.145, 0.065, 0.3, 0.042, 0.06), 'cannon': (0.141, 0.055, 0.25, 0.028, 0.036), 'fetlock': (0.127, 0.045, 0.09, 0.036, 0.042), 'coronet': (0.123, 0.025, 0.035, 0.042, 0.046), 'sole': (0.12, 0.015, 0.0, 0.058, 0.066)}, -0.018, 0.048) ,
    ('paw', 'front') : ({'elbow': (0.143, 0.0, 0.35, 0.039, 0.076), 'wrist': (0.129, -0.005, 0.14, 0.042, 0.048), 'paw': (0.123, -0.025, 0.045, 0.056, 0.06), 'sole': (0.12, -0.05, 0.0, 0.072, 0.104)}, -0.102, 0.002) ,
    ('paw', 'hind') : ({'knee': (0.144, -0.05, 0.37, 0.035, 0.1), 'hock': (0.133, 0.08, 0.2, 0.044, 0.06), 'paw': (0.123, 0.03, 0.045, 0.052, 0.06), 'sole': (0.12, -0.015, 0.0, 0.068, 0.1)}, -0.065, 0.035) ,
    }
    expect(set(want) == set(lp.STANCES), f'a stance without its numbers here: {set(lp.STANCES) ^ set(want)}')
    for (stance, end), (joints, front, back) in want.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        o = lp.from_side_outline('s', body, [.3, .34, .3], legs=[lp.leg(0, .1, end=end, stance=stance, x=.12)], quiet=True)
        name = f'{end} leg'; got = o['joints'][f'{end}.L']
        leg = {v for p in o.data.polygons if o['parts'][o.data.attributes['part'].data[p.index].value] == name for v in p.vertices}
        co = [o.data.vertices[i].co for i in leg if o.data.vertices[i].co.x > 0]
        for joint, (x, y, z, wide, deep) in joints.items():
            for k, (have, ask) in enumerate(zip(got[joint], (x, y, z))): near(have, ask, .003, f'{stance} {end}: {"xyz"[k]} of the {joint}')
            ring = [c for c in co if abs(c.z - got[joint][2]) < 2e-4]
            near(max(c.x for c in ring) - min(c.x for c in ring), wide, .003, f'{stance} {end}: width at the {joint}')
            near(max(c.y for c in ring) - min(c.y for c in ring), deep, .003, f'{stance} {end}: depth at the {joint}')
        sole = [c.y for c in co if abs(c.z) < 1e-6]
        near(min(sole), front, .003, f'{stance} {end}: toe'); near(max(sole), back, .003, f'{stance} {end}: heel')
    for stance in ('paw', 'hoof'):                            # seen from the front the legs lean in to the ground
        bpy.ops.wm.read_factory_settings(use_empty=True)
        j = lp.from_side_outline('l', body, [.3, .34, .3], legs=[lp.leg(0, .1, stance=stance, x=.12)], quiet=True)['joints']['front.L']
        expect(j['elbow'][0] > j['wrist'][0] + .005 > j['sole'][0] + .005, f'{stance}: the leg stands as a post: x of elbow, wrist, sole {j["elbow"][0]}, {j["wrist"][0]}, {j["sole"][0]}')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    heights = [j[2] for j in lp.from_side_outline('b', body, [.3] * 3, legs=[lp.leg(0, .1, end='hind', stance='bird', x=.12)], quiet=True)['joints']['hind.L'].values()]
    expect(heights == sorted(heights, reverse=True), f'joints go down from the top to the sole: {heights}')


@case('the shoulder and haunch are masses, the leg loops stand at the leg, round= shapes the section, and more pairs keep their joints')
def _():
    body = [(.6, .5, .8), (-.6, .5, .8)]
    def top(mass):
        o = lp.from_side_outline('m', body, [.3, .3], legs=[lp.leg(0, .08, x=.04, mass=mass)], quiet=True)
        z = o['joints']['front.L']['elbow'][2]
        return max(v.co.x for v in o.data.vertices if abs(v.co.z - z) < 2e-4), o
    plain, _ = top(1.0); heavy, o = top(1.2)
    expect(heavy > plain + .02 and heavy > .14, f'mass did not bring the top of the leg out to the flank: {plain:.3f} and {heavy:.3f} m of a half width of .15')
    expect(lp.leg(0, .1)['mass'] > 1 and lp.leg(0, .1, stance='hoof')['mass'] > 1 and lp.leg(0, .1, stance='bird')['mass'] == 1, 'paws and hoofs have shoulders unasked')
    ys = {round(v.co.y, 3) for v in o.data.vertices if v.co.z > .49}
    expect({-.04, .04} <= ys, f'no loops where the leg of width .08 leaves the belly: {sorted(ys)}')
    for round_, x in ((1.0, .106), (.5, .126)):
        o = lp.from_side_outline('r', body, [.3, .3], round=round_, sides=16, quiet=True)
        got = [v.co.x for v in o.data.vertices if v.co.x > 0 and abs(v.co.y - .6) < 1e-6 and v.co.z > .75]
        near(sorted(got)[len(got) // 2], x, .004, f'round={round_}: half width at 45 degrees')
    o = lp.from_side_outline('six', [(.6, .3, .45), (.2, .3, .45), (-.2, .3, .45), (-.6, .3, .45)], [.2] * 4,
                             legs=[lp.leg(y, .1, end=e) for y, e in ((.4, 'hind'), (0, 'front'), (-.4, 'front'))], quiet=True)
    keys = set(o['joints'].keys())
    expect({'front.L', 'front2.L', 'hind.L', 'neck', 'spine', 'tail'} <= keys, f'joints lost: {keys}')
    expect({'front leg', 'front2 leg', 'hind leg'} <= set(o['parts']), f'the pairs share a name: {list(o["parts"])}')
    near(o['joints']['front.L']['elbow'][1], -.4, .02, 'the first front pair is the one nearest the nose')
    for leg, y in (('front.L', -.4), ('front2.L', 0), ('hind.L', .4)):
        near(o['joints'][leg]['shoulder' if leg[0] == 'f' else 'hip'][1], y, 1e-4, f'{leg}: the root joint')


@case('a limb keeps its thickness along a path that turns, wide and deep stay where they are, and a bend is mitred')
def _():
    def rings(o, n): c = world_points(o); return [c[i:i + n] for i in range(0, len(c), n)]
    o = lp.limb('arm', [(0, 0, 0, .05), (.2, 0, 0, .05), (.3, 0, -.18, .05), (.3, 0, -.4, .05)], sides=8, quiet=True)
    r = rings(o, 8)
    for a, b in zip(r, r[1:]):
        ca, cb = sum(a, Vector()) / 8, sum(b, Vector()) / 8; along = (cb - ca).normalized()
        mid = [(p + q) / 2 - (ca + cb) / 2 for p, q in zip(a, b)]
        thin = min((m - along * m.dot(along)).length for m in mid)
        expect(thin > .04, f'the tube is pinched to {thin:.3f} m half way, for a radius of .05')
    o = lp.limb('fin', [(0, 0, 0, .1, .02), (0, .3, 0, .1, .02)], sides=4, quiet=True)
    c = world_points(o)
    near(max(p.x for p in c) - min(p.x for p in c), .2, .002, 'wide lies along X'); near(max(p.z for p in c) - min(p.z for p in c), .04, .002, 'deep lies across it')
    o = lp.limb('elbow', [(0, 0, 0, .05), (0, .3, 0, .05), (0, .3, .3, .05)], sides=4, quiet=True)
    corner = rings(o, 4)[1]; centre = Vector((0, .3, 0))
    near(max((p - centre).dot(Vector((0, 1, -1)).normalized()) for p in corner), .05, .003, 'the ring at the bend lies in the mitre plane')
    expect(max(abs((p - centre).dot(Vector((0, 1, 1)).normalized())) for p in corner) < 1e-5, 'the ring at the bend is not mitred')
    snake = lp.limb('snake', [(0, .3, 0, .03), (0, .1, 0, .04), (0, 0, .05, .02)], quiet=True)
    rows, _ = mesh_check.check([snake], closed=True, quiet=True)
    expect(not [n for n in rows[0][2] if n.severity != 'note'], f'a tail that lies on the floor was flattened: {rows[0][2]}')


@case('a shell is as thick as asked in the world, however the body is scaled, moved or folded')
def _():
    def gaps(body, **k):
        s = lp.shell('s', body, lambda c, n, p: n.z > .9, .02, quiet=True, **k)
        bpy.context.view_layer.update()
        zs = [p.z for p in world_points(s)]; return max(zs) - min(zs), min(zs)
    plate = b.box('plate', (1, 1, .1))
    thick, base = gaps(plate); near(thick, .02, 1e-4, 'thickness on a box'); near(base, .05, 1e-4, 'on its top')
    plate.scale = (.1, .1, .1); plate.location = (0, 0, 2)
    thick, base = gaps(plate); near(thick, .02, 1e-4, 'thickness on a scaled body'); near(base, 2.005, 1e-4, 'where the moved body is')
    me = bpy.data.meshes.new('roof'); me.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (-.1, 1, -.1), (-.1, 0, -.1)], [], [(0, 1, 2, 3), (0, 3, 4, 5)])
    roof = bpy.data.objects.new('roof', me); bpy.context.scene.collection.objects.link(roof)
    s = lp.shell('s', roof, lambda c, n, p: True, .02, quiet=True)
    ridge = max((p for p in world_points(s) if abs(p.y) < .02 and abs(p.x) < .02), key=lambda p: p.z)
    expect(ridge.x > -.005, f'where a large face meets a small one the shell leaves along the large one: x={ridge.x:.4f}')


@case('the palette shows each colour: on any mesh, in a render, in the .glb, called twice and after recolouring')
def _():
    def red(o, path, face=0):
        """The colour the render layer's UVs find in the picture of the material, for the first face."""
        mat = o.data.materials[0]; tex = next(n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE')
        expect(mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].is_linked and tex.interpolation == 'Closest', 'the picture is not what colours the material, or it is blurred')
        uv = next(u for u in o.data.uv_layers if u.active_render).data
        w, h = tex.image.size; px = list(tex.image.pixels); loops = o.data.polygons[face].loop_indices
        seen = set()
        for i in loops:
            k = 4 * (int(uv[i].uv.y * h) * w + int(uv[i].uv.x * w)); seen.add('#' + ''.join(f'{round(c * 255):02x}' for c in px[k:k + 3]))
        cell = 16
        spread = max((uv[i].uv - uv[j].uv).length for i in loops for j in loops)
        expect(len(seen) == 1 and spread * max(w, h) < cell * .6, f'an island reaches out of its swatch: {seen}, {spread * max(w, h):.1f} pixels')
        return seen.pop()
    bpy.ops.mesh.primitive_uv_sphere_add(); ball = bpy.context.object
    lp.colour(ball, 'FF0000'); expect(ball.data.materials[0]['hex'] == '#ff0000' and abs(ball.data.materials[0].diffuse_color[0] - 1) < 1e-6, 'a colour without # became another')
    lp.colour(ball, '#d4651f', where=lambda c, n, p: c.z < -.5)
    near(bpy.data.materials['flat #d4651f'].diffuse_color[1], .1301, .002, 'colours are stored linear')
    copy = ball.copy(); bpy.context.scene.collection.objects.link(copy)
    plate = b.box('plate', (1, 1, 1))
    for k, hexed in enumerate(('#00ff00', '#0000ff', '#ffff00', '#00ffff', '#ff00ff')): lp.colour(plate, hexed, where=None if k == 0 else lambda c, n, p, k=k: True)
    path = out('p.png'); ball.data.polygons[0].material_index = 0
    lp.palette([ball, copy, plate], path)
    expect(len(ball.data.uv_layers) == 1 and red(ball, path) == '#ff0000', f'the first face of the red ball shows {red(ball, path)}')
    lp.palette([ball, plate], path); expect(red(ball, path) == '#ff0000', 'a second call changed the colour')
    kept = next(p.index for p in ball.data.polygons if p.center.x < -.5 and abs(p.center.z) < .3)
    lp.colour(ball, '#123456', where=lambda c, n, p: c.x > .5); lp.palette([ball, plate], path)
    expect(red(ball, path, kept) == '#ff0000', 'recolouring part of it after the palette changed the rest')
    for o in (copy, plate): bpy.data.objects.remove(o)
    glb = out('ball.glb'); bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB')
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb)
    back = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
    mat = back.data.materials[0]; tex = next(n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE'); w, h = tex.image.size; px = list(tex.image.pixels)
    uv = back.data.uv_layers[0].data; found = set()
    for p in back.data.polygons:
        i = p.loop_indices[0]; k = 4 * (min(h - 1, int(uv[i].uv.y * h)) * w + min(w - 1, int(uv[i].uv.x * w))); found.add('#' + ''.join(f'{round(c * 255):02x}' for c in px[k:k + 3]))
    expect('#ff0000' in found and found <= {'#ff0000', '#d4651f', '#123456'}, f'read back from the .glb the ball shows {found}')
    raises(lambda: lp.palette([], path), 'needs an object')


@case('the triangle count is what renders: hidden in the viewport counts, switched off for renders does not, every instanced mesh, text')
def _():
    o = dog(); n = lp.spent(o)['triangles']
    for hide in (lambda: o.hide_set(True), lambda: setattr(o, 'hide_viewport', True)):
        hide(); rows, total = mesh_check.check([o], budget=10, quiet=True)
        expect(total == n and any(r[0] == 'budget' for r in rows), f'a body hidden in the viewport counts {total} of {n}')
    expect(o.hide_viewport and o.hide_get(), 'what was hidden is hidden again')
    o.hide_viewport = False; o.hide_set(False); o.hide_render = True; expect(mesh_check.triangles([o]) == [], 'what does not render was counted')
    group = bpy.data.collections.new('g'); bpy.context.scene.collection.children.link(group)
    a, c = b.box('a', (1, 1, 1)), b.box('c', (1, 1, 1))
    for x in (a, c):
        for col in list(x.users_collection): col.objects.unlink(x)
        group.objects.link(x)
    c.hide_render = True
    herd = bpy.data.objects.new('herd', None); bpy.context.scene.collection.objects.link(herd); herd.instance_type = 'COLLECTION'; herd.instance_collection = group
    got = dict((a_, k) for a_, k, _ in mesh_check.triangles([herd]))
    alone = mesh_check.triangles([a])[0][1]
    expect(got.get('herd') == alone, f'the source switched off for renders was counted: {got}')
    tree = bpy.data.node_groups.new('two', 'GeometryNodeTree'); tree.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    nodes, link = tree.nodes, tree.links.new
    ball, cube = nodes.new('GeometryNodeMeshIcoSphere'), nodes.new('GeometryNodeMeshCube'); ball.inputs['Subdivisions'].default_value = 4
    join = nodes.new('GeometryNodeJoinGeometry'); end = nodes.new('NodeGroupOutput')
    for src in (ball, cube):
        inst = nodes.new('GeometryNodeInstanceOnPoints'); pt = nodes.new('GeometryNodeMeshLine'); pt.inputs['Count'].default_value = 1
        link(pt.outputs[0], inst.inputs['Points']); link(src.outputs[0], inst.inputs['Instance']); link(inst.outputs[0], join.inputs[0])
    link(join.outputs[0], end.inputs[0])
    me = bpy.data.meshes.new('gn'); gn = bpy.data.objects.new('gn', me); bpy.context.scene.collection.objects.link(gn); gn.modifiers.new('n', 'NODES').node_group = tree
    got = dict((a_, k) for a_, k, _ in mesh_check.triangles([gn]))
    expect(got.get('gn') == 1280 + 12, f'two meshes instanced by one object: {got}, not {1280 + 12}')
    font = bpy.data.curves.new('t', 'FONT'); font.body = 'budget'; t = bpy.data.objects.new('t', font); bpy.context.scene.collection.objects.link(t)
    expect(dict((a_, k) for a_, k, _ in mesh_check.triangles([t])).get('t', 0) > 20, 'text was not counted')
    big = b.box('big', (1, 1, 1)); small = b.box('small', (1, 1, 1)); small.modifiers.new('s', 'SUBSURF').render_levels = 2; third = b.box('third', (1, 1, 1)); third.modifiers.new('s', 'SUBSURF').render_levels = 1
    rows, _ = mesh_check.check([big, small, third], budget=20, quiet=True)
    said = str(next(r for r in rows if r[0] == 'budget')[2][0])
    expect(0 < said.find('small') < said.find('third') < said.find('big'), f'the costliest three are not named, most first: {said}')
    rows, total = mesh_check.check([big], quiet=True); expect(not any(r[0] == 'budget' for r in rows), 'the default limit speaks for twelve triangles')
    real = mesh_check.over_budget
    mesh_check.over_budget = lambda n, limit: n > limit / 1_000_000          # the default limit, two million, brought down to two
    try: rows, _ = mesh_check.check([big], quiet=True)
    finally: mesh_check.over_budget = real
    said = [f for r in rows if r[0] == 'budget' for f in r[2]]
    expect(said and said[0].severity == 'should fix', f'without budget= a heavy scene is a should fix: {said}')


@case('compare measures a body in its own space, takes a drawn outline in the world, and leaves out what remembers none')
def _():
    o = dog(); tail = lp.limb('tail', [(0, .3, .35, .03), (0, .5, .3, .01)], quiet=True)
    was = lp.compare(o, quiet=True)['agree']
    o.location = (1, 1, 0); o.rotation_euler.z = math.pi / 2; o.scale = (2, 2, 2)
    got = lp.compare(o, quiet=True); near(got['agree'], was, 1e-6, 'agreement after moving, turning and scaling'); expect(not got['notes'], f'{got}')
    expect(not lp.compare([o, tail], quiet=True)['notes'], 'a tail that remembers no outline was measured against the body')
    drawn = [(-.5, 0), (-.5, 1), (.5, 1), (.5, 0)]
    expect(lp.compare(o, drawn, quiet=True)['notes'], 'a drawn outline is held to the body where it stands')


@case('a second reference takes the place of the first, and a file that is no picture leaves nothing behind', needs='pillow')
def _():
    from PIL import Image
    path = out('r.png'); Image.new('RGB', (10, 20)).save(path)
    lp.reference(path, 'side', height=1); lp.reference(path, 'side', height=2, fade=.4)
    got = [x for x in bpy.context.scene.objects if x.type == 'EMPTY']
    expect(len(got) == 1 and abs(got[0].color[3] - .4) < 1e-6, f'{len(got)} reference planes, faded to {got[-1].color[3]}')
    bad = out('bad.png')
    with open(bad, 'w') as f: f.write('not a picture')
    images = len(bpy.data.images)
    raises(lambda: lp.reference(bad, 'front', height=1), 'PNG or JPEG'); expect(len(bpy.data.images) == images, 'an empty image stayed behind')


def joints_of(obj, part): return [tuple(v) for _, v in sorted(obj['joints'][part].to_dict().items())]


@case('the spine, neck and tail follow the loops from the tail to the head, whatever curls over what; hip and shoulder lie in the body')
def _():
    o = dog()
    mids = [tuple(round((a + b) / 2, 4) for a, b in zip((0, p[0], p[1]) if len(p) == 3 else (0, *p[0]), (0, p[0], p[2]) if len(p) == 3 else (0, *p[1]))) for p in POINTS]
    chain = joints_of(o, 'tail') + joints_of(o, 'spine') + joints_of(o, 'neck')
    expect(all(math.dist(a, b) < 1e-3 for a, b in zip(chain, mids)) and len(chain) == len(mids), f'not the middles of the loops, tail to head: {chain}')
    expect(max(p[1] for p in joints_of(o, 'neck')) < -.12 and min(p[1] for p in joints_of(o, 'tail')) > .18, 'the chain is not cut where the legs stand')
    for leg, y, name in (('front.L', -.12, 'shoulder'), ('hind.R', .18, 'hip')):
        x, at, z = o['joints'][leg][name]; below = min(z_ for n, (_, _, z_) in o['joints'][leg].to_dict().items() if n != name)
        expect(abs(at - y) < 1e-4 and (x > 0) == leg.endswith('L') and abs(x) < .1 and .27 < z < .42 and z > below, f'{leg}: the {name} at ({x}, {at}, {z}) is not inside the body over the leg')
    turned = dog_of(POINTS[::-1], WIDTHS[::-1])
    expect(joints_of(turned, 'neck') == joints_of(o, 'neck') and joints_of(turned, 'tail') == joints_of(o, 'tail'), 'the order of the loops changed the chain')
    curl = [((-.10, .66), (-.10, .70)), ((.15, .70), (.16, .75)), ((.34, .62), (.39, .66)), ((.38, .48), (.44, .46)), (.28, .28, .42), (0, .26, .42), (-.18, .26, .44), ((-.28, .56), (-.34, .36)), (-.45, .40, .50)]
    o = dog_of(curl, [.03, .035, .04, .05, .16, .15, .17, .13, .07], legs=[lp.leg(-.15, .08), lp.leg(.2, .1, end='hind')])
    tail = joints_of(o, 'tail'); expect(tail[0][2] > .65 and tail[0][1] < 0 and len(tail) == 5, f'a tail over the back does not run from its tip: {tail}')
    expect(all(p[2] < .4 for p in joints_of(o, 'spine')), f'the tail is in the spine: {joints_of(o, "spine")}')
    neck = [(.3, .3, .45), (.1, .25, .5), (-.1, .3, .5), ((-.14, .56), (-.24, .44)), ((-.08, .72), (-.18, .72)), ((-.1, .84), (-.16, .8)), (-.3, .78, .9)]   # folded back over the body
    o = dog_of(neck, [.1, .25, .2, .1, .08, .08, .04], legs=[lp.leg(0, .07, end='hind', stance='bird', x=.07)])
    got = joints_of(o, 'neck'); expect(got[-1][2] > .8 and got[-1][1] < -.25 and joints_of(o, 'tail')[0][1] > .2 and joints_of(o, 'spine'), f'a bird without front legs: neck {got}, tail {joints_of(o, "tail")}')
    up = lp.from_side_outline('penguin', [((.12, .05), (-.12, .05)), ((.18, .3), (-.18, .3)), ((.12, .55), (-.12, .55)), ((.08, .7), (-.1, .7)), ((.04, .8), (-.05, .8))], [.3, .42, .3, .2, .1], quiet=True)
    zs = [p[2] for p in joints_of(up, 'spine')]; expect(zs == sorted(zs) or zs == sorted(zs, reverse=True), f'an upright body: the spine jumps: {zs}')


@case('a second palette() on the same picture repaints everything that is on it, and the saved .blend and the .glb keep the colours')
def _():
    def shows(o):
        mat = o.data.materials[0]; tex = next(n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE'); w, h = tex.image.size; px = list(tex.image.pixels)
        uv = next(u for u in o.data.uv_layers if u.active_render).data; got = set()
        for p in o.data.polygons:
            i = p.loop_indices[0]; k = 4 * (min(h - 1, int(uv[i].uv.y * h)) * w + min(w - 1, int(uv[i].uv.x * w))); got.add('#' + ''.join(f'{round(c * 255):02x}' for c in px[k:k + 3]))
        return got
    def ball(name, hexed, x=0):
        bpy.ops.mesh.primitive_uv_sphere_add(location=(x, 0, 0)); o = bpy.context.object; o.name = name; lp.colour(o, hexed); return o
    a, t, e = ball('fox', '#d4651f'), ball('tail', '#ffffff', 3), ball('ears', '#3a2418', 6)
    path = out('shared.png'); lp.palette([a, t, e], path)
    lp.colour(a, '#111111', where=lambda c, n, p: c.z < -.5); lp.palette(a, path)
    other = ball('red', '#ff0000', 9); lp.palette(other, path)
    want = {'fox': {'#d4651f', '#111111'}, 'tail': {'#ffffff'}, 'ears': {'#3a2418'}, 'red': {'#ff0000'}}
    blend = out('shared.blend'); bpy.ops.wm.save_as_mainfile(filepath=blend); bpy.ops.wm.open_mainfile(filepath=blend)
    got = {n: shows(bpy.data.objects[n]) for n in want}
    expect(got == want and len({o.data.materials[0].name for o in bpy.data.objects if o.type == 'MESH'}) == 1, f'after saving and opening: {got}')
    glb = out('shared.glb'); bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB'); bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb)
    got = {o.name: shows(o) for o in bpy.context.scene.objects if o.type == 'MESH'}
    expect(got == want, f'read back from the .glb: {got}')
    mine = out('mine.png'); img = bpy.data.images.new('mine', 4, 4); img.filepath_raw = mine; img.file_format = 'PNG'; img.save()
    m = bpy.data.materials.new('own'); m.use_nodes = True; tex = m.node_tree.nodes.new('ShaderNodeTexImage'); tex.image = img
    o = b.box('box', (1, 1, 1)); o.data.materials.clear(); o.data.materials.append(m)
    raises(lambda: lp.palette(ball('c', '#00ff00'), mine), 'did not make', 'another path')
    r, g = ball('r', '#ff0000'), ball('g', '#00ff00', 3); lp.palette(r, out('one.png')); lp.palette(g, out('two.png'))
    bpy.ops.object.select_all(action='DESELECT'); r.select_set(True); g.select_set(True); bpy.context.view_layer.objects.active = r; bpy.ops.object.join()
    lp.palette(r, out('joined.png')); expect(shows(r) == {'#ff0000', '#00ff00'}, f'joined from two palettes: {shows(r)}')


@case('a limb that leaves sideways has wide along Y whatever it rises, and face= turns it')
def _():
    for rise in (0, 20, 45, 70):
        a = math.radians(rise)
        o = lp.limb('wing', [(.05, 0, .4, .10, .008), (.05 + .3 * math.cos(a), 0, .4 + .3 * math.sin(a), .12, .008)], sides=4, quiet=True)
        near(o.dimensions.y, .24, .002, f'rising {rise} degrees: the wing is this wide along Y')
    o = lp.limb('ear', [(0, 0, 0, .05, .01), (.05, 0, .2, .04, .01)], sides=4, face=(1, 0, 0), quiet=True)
    expect(o.dimensions.y < .025 and o.dimensions.x > .12, f'face= did not turn it: {tuple(o.dimensions)}')
    o = lp.limb('tail', [(0, 0, .3, .06, .02), (0, .3, .3, .06, .02)], sides=4, quiet=True); near(o.dimensions.x, .12, .002, 'a tail is wide along X')
    raises(lambda: lp.limb('x', [(0, 0, 0, .1), (1, 0, 0, .1)], face=(1, 0, 0)), 'across')
    o = lp.limb('round', [(0, 0, 0, .05), (0, 0, .3, .05)], quiet=True); expect(len(o.data.vertices) == 24, f'12 sides unasked: {len(o.data.vertices)} points')


@case('a shell takes patches that touch at a corner, says what to do where it folds, and picks its faces where they are in the world')
def _():
    o = dog()
    s = lp.shell('spots', o, lambda c, n, p: p == 'body' and c.z > .3 and ((c.y > .02) == (c.x > 0)), .008, lift=.002, quiet=True)
    expect(faults(s) == (0, 0, 0), f'patches corner to corner: {faults(s)}')
    raises(lambda: lp.shell('sock', o, lambda c, n, p: p == 'front leg' and c.z < .12, .01, quiet=True), 'rim', 'n.z > -.9')
    sock = lp.shell('sock', o, lambda c, n, p: p == 'front leg' and c.z < .12 and n.z > -.9, .005, quiet=True)
    expect(crossing(sock) == 0, 'the sock without its sole crosses itself')
    plate = b.box('plate', (1, 1, .1)); plate.location = (0, 0, 2)
    s = lp.shell('top', plate, lambda c, n, p: c.z > 2.04, .01, quiet=True)
    near(min(p.z for p in world_points(s)), 2.05, .002, 'where= is asked with places in the world')


@case('a build leaves nothing behind, refuses what is open or flat, names the part, and says when the numbers look like centimetres')
def _():
    before = (len(bpy.data.objects), len(bpy.data.meshes))
    dog(); expect((len(bpy.data.objects), len(bpy.data.meshes)) == (before[0] + 1, before[1] + 1), 'the trial skins stayed in the file')
    def skin(points, faces):
        m = lp._Mesh(); [m.point(p) for p in points]; m.faces(faces, 'x'); return m
    cube = [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]
    sides = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    thin = lp._unsound(skin([(0, 0, 0), (1, 0, 0), (0, 1, 0), (.5, 0, 0)], [(0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)]))
    expect(thin and 'no area' in thin[0], f'a face without area passed: {thin}')
    two = skin(cube + [(x + 5, y, z) for x, y, z in cube], [])
    two.faces(sides, 'sound'); two.faces([tuple(k + 8 for k in f) for f in sides], 'hook'); two.v[15] = Vector((4.5, .5, .5))
    raises(lambda: lp._fit('thing', None, [0], lambda c: (two, None), 'advice'), 'pass through', 'in the hook')
    expect(lp._unsound(skin(cube, sides)) is None, f'a cube is sound: {lp._unsound(skin(cube, sides))}')
    expect('open' in lp._unsound(skin(cube, sides[:5]))[0], 'open edges passed')
    raises(lambda: lp.limb('hook', [(0, 0, 0, .2), (0, .3, 0, .2), (0, 0, .1, .2)], quiet=True), 'in the hook')
    raises(lambda: lp.from_side_outline('u', [((.5, .9), (.5, .6)), ((0, .9), (0, .6)), ((-.2, .75), (-.2, .45)), ((0, .5), (0, .2)), ((.5, .5), (.5, .2))], [.2] * 5, legs=[lp.leg(.25, .1)]), 'passes there twice', 'thinner')
    said = io.StringIO()
    with contextlib.redirect_stdout(said): lp.from_side_outline('cm', [(30, 20, 40), (-30, 20, 40)], [15, 15])
    expect('centimetres' in said.getvalue(), f'76 m of dog without a word: {said.getvalue()}')
    tiny = lambda p: tuple(tiny(q) for q in p) if isinstance(p, tuple) else p * .02
    o = lp.from_side_outline('flea', [tiny(p) for p in POINTS], [w * .02 for w in WIDTHS], legs=[lp.leg(-.0024, .0018), lp.leg(.0036, .0022, end='hind')], quiet=True)
    expect(crossing(o) == 0, 'a dog of 1.5 cm')
    big = dog(); off = max((v.co - w.co * .02).length for v, w in zip(o.data.vertices, big.data.vertices))
    expect(len(o.data.vertices) == len(big.data.vertices) and off < 2e-5, f'a dog of 1.5 cm is not the dog made small: a point is {off * 1000:.2f} mm off')


@case('ring_body holds its budget and its roundness, mass stays in range, own joints get no shoulder, spent keeps objects apart, materials are matt')
def _():
    side, top = [(-.4, .05, .15), (0, 0, .35), (.4, .05, .1)], [(-.4, .05), (-.1, .3), (.4, .04)]
    o = lp.ring_body('seal', side, top, sides=16, budget=300, quiet=True); expect(lp.spent(o)['triangles'] <= 300, 'ring_body dropped the budget')
    wide = lambda r: sum(abs(v.co.x) for v in lp.ring_body('r', side, top, round=r, quiet=True).data.vertices)
    expect(wide(.5) > wide(1.0) * 1.05, 'ring_body dropped round=')
    raises(lambda: lp.leg(0, .1, mass=2.0), '0.5 to 1.5')
    own = [('knee', 0, .2, .03, .03), ('sole', 0, 0, .04, .04)]
    expect(lp.leg(0, .1, joints=own)['mass'] == 1 and lp.leg(0, .1, joints=own, mass=1.2)['mass'] == 1.2, 'own joints= got a shoulder unasked')
    where = lp.spent([dog(), lp.limb('tail', [(0, 0, .3, .05), (0, .2, .3, .02)], quiet=True)])['where']
    expect('d body' not in where and 'dog body' in where and 'tail' in where, f'parts of several objects merged: {where}')
    o = dog(); lp.colour(o, '#c06020'); near(o.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value, .85, 1e-6, 'matt')
    near(lp.compare(o, [(y, z * 1.06) for y, z in [(.30, .30), (.02, .28), (-.46, .42), (-.46, .48), (.02, .43), (.30, .38)]], quiet=True)['missing'], 1, 1, 'measured')
    strip = [(-.5, 0), (-.5, 1), (.5, 1), (.5, 0)]
    plain = b.box('slab', (.1, 1, .95), at=(0, 0, .475))
    expect(lp.compare(plain, strip, quiet=True)['notes'], 'five per cent of the outline missing went unsaid')


@case('the count is what renders also for sources, curves and collections, and the check says it')
def _():
    def col(name, *objects, parent=None):
        c = bpy.data.collections.new(name); (parent or bpy.context.scene.collection).children.link(c)
        for o in objects:
            for old in list(o.users_collection): old.objects.unlink(o)
            c.objects.link(o)
        return c
    def herd(c):
        e = bpy.data.objects.new('herd', None); bpy.context.scene.collection.objects.link(e); e.instance_type = 'COLLECTION'; e.instance_collection = c; return e
    of = lambda o, **k: sum(n for _, n, _ in mesh_check.triangles([o], **k))
    cube = b.box('cube', (1, 1, 1)); cube.modifiers.clear(); m = cube.modifiers.new('s', 'SUBSURF'); m.levels = 1; m.render_levels = 2
    src = col('src', cube); e = herd(src); bpy.context.view_layer.layer_collection.children['src'].exclude = True
    expect(of(e) == 192, f'an instanced source at its viewport level: {of(e)}, not 192'); expect(m.levels == 1, 'its level was not put back')
    src.hide_viewport = True; expect(of(e) == 192, 'a source collection hidden in the viewport'); expect(src.hide_viewport, 'and hidden again')
    part = col('part', b.box('spare', (1, 1, 1)), parent=src); part.hide_render = True
    expect(of(e) == 192, f'a child collection off for renders was counted with its parent: {of(e)}')
    src.hide_render = True; expect(of(e) == 0, f'a source collection off for renders was counted: {of(e)}')
    plain = b.box('plain', (1, 1, 1)); n = of(plain)
    kept = col('parent'); col('spare', plain, parent=kept); kept.hide_render = True
    expect(of(plain) == 0, 'a parent collection off for renders still counts')
    expect(of(plain, hidden=True) == n, 'hidden=True does not count what it was asked for')
    kept.hide_render = False; plain.hide_render = True
    rows, total = mesh_check.check([plain], budget=5, hidden=True, quiet=True); expect(total == n and any(r[0] == 'budget' for r in rows), f'check(hidden=True) counts {total}')
    plain.hide_render = False; col2 = col('closed', plain); col2.hide_viewport = True; expect(of(plain) == n, 'a hidden collection was not counted')
    col2.hide_viewport = False; plain.hide_set(True); expect(of(plain) == n and plain.hide_get(), 'a closed eye was not counted')
    curve = bpy.data.curves.new('w', 'CURVE'); curve.dimensions = '3D'; curve.bevel_depth = .02; curve.resolution_u = 2; curve.render_resolution_u = 16
    sp = curve.splines.new('BEZIER'); sp.bezier_points.add(1); sp.bezier_points[1].co = (1, 1, 0)
    for p in sp.bezier_points: p.handle_left_type = p.handle_right_type = 'AUTO'
    w = bpy.data.objects.new('w', curve); bpy.context.scene.collection.objects.link(w); fine = of(w); curve.render_resolution_u = 2
    expect(fine > of(w) * 4 and curve.resolution_u == 2, f'the render resolution of a curve: {fine} against {of(w)}')
    ball = bpy.data.metaballs.new('mb'); ball.elements.new(); mb = bpy.data.objects.new('mb', ball); bpy.context.scene.collection.objects.link(mb)
    surf = (bpy.ops.surface.primitive_nurbs_surface_sphere_add(), bpy.context.object)[1]
    def once(o):
        ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); me.calc_loop_triangles(); n = len(me.loop_triangles); ev.to_mesh_clear(); return n
    bpy.context.view_layer.update()
    for o in (mb, surf, w): expect(of(o) == once(o) > 20, f'{o.type} counted {of(o)}, and it has {once(o)}')
    seen = col('curves', w); k = of(herd(seen)); expect(k == of(w), f'an instanced curve counted {k}, itself {of(w)}')
    plain.hide_set(False); extra = b.box('extra', (1, 1, 1))
    said = io.StringIO()
    with contextlib.redirect_stdout(said): rows, total = mesh_check.check([plain, extra], budget=n)
    expect('over the' in said.getvalue().splitlines()[-1], f'the summary line is silent: {said.getvalue()}')
    expect(f'plain {n:,} (50%)' in str(next(r for r in rows if r[0] == 'budget')[2][0]), 'the shares are not of the total')
    rows, _ = mesh_check.check([plain], budget=0, quiet=True); expect(any(r[0] == 'budget' for r in rows), 'budget=0 was taken as none')


@case('a fault entry whose case cannot import something in the copy is called hollow; one whose fault is the lost import is caught')
def _():
    import mutations
    root = out('hollow'); os.makedirs(os.path.join(root, 'tests'), exist_ok=True)
    def run(always):                                          # a stand-in test: it loses an import always, or only with the fault in f.py
        lines = ['import os', f'lost = {always} or "a = 2" in open(os.path.join(os.path.dirname(__file__), "..", "f.py")).read()',
                 'if lost: print("ModuleNotFoundError: No module named animals")', 'print(f"[test] x: {int(not lost)} passed, {int(lost)} failed, 0 skipped on Blender 5.3.1")', 'raise SystemExit(int(lost))']
        with open(os.path.join(root, 'tests', 'x.py'), 'w') as f: f.write(chr(10).join(lines))
        with open(os.path.join(root, 'f.py'), 'w') as f: f.write('a = 1')
        return mutations.one(('w', ['f.py'], 'a = 1', 'a = 2', 'x', 'y'), root, dict(os.environ))
    caught, said = run(True); expect(not caught and said.startswith('HOLLOW'), f'a case that cannot run in the copy: {said}')
    caught, said = run(False); expect(caught and said.startswith('caught'), f'a fault that is the lost import: {said}')


@case('the example on the low-poly page runs and keeps its budget')
def _():
    with open(os.path.join(ROOT, 'skills', 'blender-modeling', 'references', 'low-poly.md'), encoding='utf-8') as f: code = re.search(r'```python\n(.*?)```', f.read(), re.S)[1]
    here = {}; exec(code, here)
    parts = [here['body'], here['tail'], here['ears']]
    rows, total = mesh_check.check(parts, closed=True, budget=1500, quiet=True)
    expect(total <= 1500 and not [n for r in rows for n in r[2] if n.severity == 'must fix'], f'{total} triangles, {rows}')
    metric('page fox triangles', total, better='lower')


main()
