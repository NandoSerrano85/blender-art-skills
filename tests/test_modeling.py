"""blender-modeling: the builders make clean geometry, and mesh_check catches each fault it claims to catch.

The second half is fault injection: every case builds one deliberately broken mesh - the mistakes beginners and generated scripts make -
and fails unless the checker names the fault. A checker that stays silent on a broken model is worse than no checker.
"""
import math
from harness import case, expect, near, between, metric, flagged, main, use
use('blender-modeling', 'blender-textures')
import bpy, bmesh
import build as b, mesh_check

MUG = [(0, .004), (.030, .004), (.032, 0), (.036, 0), (.040, .006), (.041, .085), (.0405, .088), (.038, .086), (.0375, .012), (0, .010)]
CUBE_V = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
CUBE_F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def mat():
    m = bpy.data.materials.new('test'); return m


def notes(obj, **kw):
    rows, _ = mesh_check.check([obj], quiet=True, **kw)
    return rows[0][2]


def grid(n=10, size=1.0):
    """A flat sheet of n x n quads."""
    v = [(size * (i / n - .5), size * (j / n - .5), 0) for j in range(n + 1) for i in range(n + 1)]
    f = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
    return v, f


# ------------------------------------------------------------------ the builders
@case('every builder gives a mesh the checker accepts')
def _():
    m = mat()
    made = {
        'box': b.box('box', (1, .5, .3), material=m),
        'mug': b.lathe('mug', MUG, wobble=.004, material=m),
        'tube': b.tube('tube', [(.039, 0, .070), (.062, 0, .072), (.070, 0, .048), (.060, 0, .026), (.040, 0, .022)], [.006, .005, .005, .005, .006], flat=.7, face=(0, 0, 1), material=m),
        'blob': b.blob('blob', [((0, 0, 0), .3), ((.3, 0, .1), .2)], material=m),
        'cloth': b.cloth_ring('cloth', [(1, .2), (.5, .4), (0, .6)], material=m),
        'leaf': b.leaf('leaf', .2, .1, material=m),
    }
    for name, o in made.items():
        n = notes(o)
        expect(not n, f'{name} was reported: {n}')


@case('a closed lathe profile is watertight and faces outward')
def _():
    o = b.lathe('mug', MUG)
    bm = bmesh.new(); bm.from_mesh(o.data)
    expect(all(e.is_manifold for e in bm.edges), 'a mug profile that starts and ends on the axis left open or shared edges')
    expect(bm.calc_volume(signed=True) > 0, 'the faces point inward')
    bm.free()


@case('lathe keeps real size and position')
def _():
    o = b.lathe('mug', MUG, at=(1, 2, 3)); bpy.context.view_layer.update()
    near(o.dimensions.z, .088, .0005, 'height'); near(o.dimensions.x, .082, .001, 'width')
    expect(tuple(round(x, 6) for x in o.location) == (1, 2, 3), 'at= did not place it')


@case('the same seed rebuilds the same shape, another seed a different one')
def _():
    a = b.lathe('a', MUG, wobble=.01, seed=3); c = b.lathe('c', MUG, wobble=.01, seed=3); d = b.lathe('d', MUG, wobble=.01, seed=4)
    A, C, D = ([tuple(v.co) for v in o.data.vertices] for o in (a, c, d))
    expect(A == C, 'two builds from one seed differ'); expect(A != D, 'the seed changes nothing')


@case('a rounded box really has rounded edges after its modifiers')
def _():
    o = b.box('crate', (1, 1, 1), round=.05); dg = bpy.context.evaluated_depsgraph_get()
    me = o.evaluated_get(dg).to_mesh()
    expect(len(me.polygons) > 6, 'the bevel added no faces')
    bm = bmesh.new(); bm.from_mesh(me)
    worst = max(math.degrees(e.calc_face_angle(0)) for e in bm.edges if len(e.link_faces) == 2)
    bm.free(); o.evaluated_get(dg).to_mesh_clear()
    expect(worst < 60, f'an edge of {worst:.0f} degrees survived the bevel')
    metric('rounded box: sharpest edge', worst, better='lower', unit='degrees')


@case('a cut on a rounded box goes above its bevel, so the cut edge is rounded too')
def _():
    o = b.box('wall', (1, .2, 1)); b.cut(o, b.box('hole', (.3, 1, .3), round=0))
    kinds = [m.type for m in o.modifiers]
    expect(kinds.index('BOOLEAN') < kinds.index('BEVEL') < kinds.index('WEIGHTED_NORMAL'), f'modifier order is {kinds}')
    expect(not flagged(notes(o), 'comes before'), f'the checker objects to the kit\'s own order: {notes(o)}')
    dg = bpy.context.evaluated_depsgraph_get(); me = o.evaluated_get(dg).to_mesh(); bm = bmesh.new(); bm.from_mesh(me)
    worst = max(math.degrees(e.calc_face_angle(0)) for e in bm.edges if len(e.link_faces) == 2); bm.free()
    expect(worst < 60, f'an edge of {worst:.0f} degrees is left at the cut')


@case('a boolean cut goes through and leaves a closed solid')
def _():
    o = b.box('wall', (1, .2, 1), round=0); b.cut(o, b.box('hole', (.3, 1, .3), round=0)); b.bake(o)
    bm = bmesh.new(); bm.from_mesh(o.data)
    expect(all(e.is_manifold for e in bm.edges), 'the cut left open or shared edges')
    near(bm.calc_volume(), 1 * .2 * 1 - .3 * .2 * .3, .002, 'volume after the cut')
    bm.free()


@case('scatter respects count, spacing and its seed')
def _():
    ground = b.box('ground', (4, 4, .1), round=0); leaf = b.leaf('leaf', .2, .1)
    s = b.scatter('patch', [leaf], ground, 40, spacing=.15, seed=5)
    kids = [o for o in bpy.data.objects if o.parent == s] or [o for o in bpy.data.objects if o.name.startswith('patch') and o != s]
    expect(len(kids) >= 20, f'only {len(kids)} of 40 instances were placed')
    P = [o.matrix_world.translation for o in kids]
    closest = min((p - q).length for i, p in enumerate(P) for q in P[i + 1:])
    expect(closest >= .15 * .98, f'two instances are {closest:.3f} apart, closer than the spacing')
    expect(len({o.data.name for o in kids}) == 1, 'instances do not share one mesh')
    metric('scatter: placed of 40', len(kids), better='higher')


@case('group keeps parts where they are')
def _():
    a = b.box('a', (1, 1, 1), at=(2, 0, 0)); c = b.box('c', (1, 1, 1), at=(0, 3, 0))
    bpy.context.view_layer.update(); before = [o.matrix_world.translation.copy() for o in (a, c)]
    b.group('set', [a, c]); bpy.context.view_layer.update()
    for o, p in zip((a, c), before): expect((o.matrix_world.translation - p).length < 1e-5, f'{o.name} moved when it was grouped')


# ------------------------------------------------------------------ fault injection: the checker must name each of these
@case('fault: a face turned inside out is reported')
def _():
    f = list(CUBE_F); f[0] = tuple(reversed(f[0]))
    expect(flagged(notes(b.add('bad', CUBE_V, f, material=mat())), 'opposite'), 'a flipped face went unnoticed')


@case('fault: the whole mesh inside out is reported')
def _():
    o = b.add('bad', CUBE_V, [tuple(reversed(f)) for f in CUBE_F], material=mat())
    expect(flagged(notes(o), 'inside out') or flagged(notes(o), 'inward'), 'a mesh with every face pointing inward went unnoticed')


@case('fault: points on top of each other are reported')
def _():
    v = CUBE_V + [CUBE_V[0]]; f = list(CUBE_F); f[0] = (8, 3, 2, 1)
    expect(flagged(notes(b.add('bad', v, f, material=mat())), 'merge'), 'doubled points went unnoticed')


@case('fault: a hole in a solid is reported')
def _():
    expect(flagged(notes(b.add('bad', CUBE_V, CUBE_F[1:], material=mat())), 'open'), 'a missing face went unnoticed')


@case('fault: an edge shared by three faces is reported')
def _():
    v = CUBE_V + [(0, 0, 3), (0, 1, 3)]; f = CUBE_F + [(6, 7, 8)]
    expect(flagged(notes(b.add('bad', v, f, material=mat())), 'more than two'), 'a fin on an edge went unnoticed')


@case('fault: a face with no area is reported')
def _():
    v = CUBE_V + [(1, 1, 1)]; f = CUBE_F + [(6, 8, 5)]
    n = notes(b.add('bad', v, f, material=mat()))
    expect(flagged(n, 'no area') or flagged(n, 'merge'), 'a collapsed face went unnoticed')


@case('fault: a stray face floating inside the model is reported')
def _():
    v = CUBE_V + [(-.3, -.3, 0), (.3, -.3, 0), (.3, .3, 0), (-.3, .3, 0)]; f = CUBE_F + [(8, 9, 10, 11)]
    expect(flagged(notes(b.add('bad', v, f, material=mat())), 'stray'), 'a stray face floating inside went unnoticed')


@case('fault: loose points and edges are reported')
def _():
    o = b.add('bad', CUBE_V + [(3, 3, 3)], CUBE_F, material=mat())
    expect(flagged(notes(o), 'loose'), 'a point belonging to no face went unnoticed')


@case('fault: mirror halves that do not meet are reported')
def _():
    half = [(x * .5 + .501, y, z) for x, y, z in CUBE_V]                       # a half cube one millimetre off the mirror plane
    o = b.add('bad', half, CUBE_F[:5], material=mat()); b.mirror(o); o.modifiers[0].use_clip = False; o.modifiers[0].merge_threshold = 0
    expect(flagged(notes(o), 'mirror halves'), 'a gap down the middle of a mirrored model went unnoticed')
    good = b.add('good', [(x * .5 + .5, y, z) for x, y, z in CUBE_V], CUBE_F[:5], material=mat()); b.mirror(good); b.bevel(good, .02)
    expect(not flagged(notes(good), 'mirror halves'), f'halves that meet were reported: {notes(good)}')


@case('fault: modifiers in an order that spoils the result are reported')
def _():
    o = b.add('bad', CUBE_V, CUBE_F, material=mat()); b.bevel(o, .05); m = o.modifiers.new('Boolean', 'BOOLEAN'); m.object = b.box('cutter', (.5, 3, .5), round=0)
    expect(flagged(notes(o), 'bevel comes before boolean'), 'a bevel above a boolean went unnoticed')
    o2 = b.add('bad2', [(x * .5 + .5, y, z) for x, y, z in CUBE_V], CUBE_F[:5], material=mat()); b.subdivide(o2); b.mirror(o2)
    expect(flagged(notes(o2), 'subdivision comes before mirror'), 'subdivision above a mirror went unnoticed')


@case('fault: smooth shading across hard edges is reported')
def _():
    o = b.add('bad', CUBE_V, CUBE_F, smooth=True, material=mat())
    expect(flagged(notes(o), 'smooth shading runs across'), 'a cube shaded smooth over its corners went unnoticed')
    expect(not flagged(notes(b.smooth_by_angle(b.add('ok', CUBE_V, CUBE_F, material=mat()))), 'smooth shading runs across'), 'a cube smoothed by angle was reported')


@case('fault: two surfaces touching at a single point are reported')
def _():
    v = CUBE_V + [(x + 2, y + 2, z + 2) for x, y, z in CUBE_V]; f = CUBE_F + [tuple(i + 8 for i in q) for q in CUBE_F]
    f = [tuple(6 if i == 8 else i for i in q) for q in f]; v[8] = (9, 9, 9)       # the second cube's corner is the first one's
    o = b.add('bad', v, f, material=mat())
    expect(flagged(notes(o), 'single point'), 'two cubes joined at one corner went unnoticed')


@case('fault: stretched scale under a bevel is reported')
def _():
    o = b.box('bad', (1, 1, 1), material=mat()); o.scale = (1, 3, 1); bpy.context.view_layer.update()
    expect(flagged(notes(o), 'scale'), 'non-uniform scale under a bevel went unnoticed')


@case('fault: unapplied scale is reported even without modifiers')
def _():
    o = b.add('bad', CUBE_V, CUBE_F, material=mat()); o.scale = (2, 2, 2); bpy.context.view_layer.update()
    expect(flagged(notes(o), 'scale'), 'an unapplied scale of 2 went unnoticed')


@case('fault: negative scale is reported')
def _():
    o = b.box('bad', (1, 1, 1), material=mat()); o.scale = (-1, 1, 1); bpy.context.view_layer.update()
    expect(flagged(notes(o), 'negative'), 'a mirrored-by-scale object went unnoticed')


@case('fault: razor-sharp edges with no bevel are reported')
def _():
    expect(flagged(notes(b.box('bad', (1, 1, 1), round=0, material=mat())), 'sharp'), 'a cube with no bevel went unnoticed')


@case('fault: flat shading on a round object is reported')
def _():
    o = b.lathe('bad', MUG, material=mat()); o.data.polygons.foreach_set('use_smooth', [False] * len(o.data.polygons))
    expect(flagged(notes(o), 'flat shaded'), 'a faceted mug went unnoticed')


@case('fault: a missing material is reported')
def _():
    expect(flagged(notes(b.box('bad', (1, 1, 1))), 'no material'), 'an object without a material went unnoticed')


@case('fault: n-gons under a subdivision modifier are reported')
def _():
    ring = [(math.cos(a), math.sin(a), 0) for a in [2 * math.pi * k / 12 for k in range(12)]]
    v = ring + [(x, y, 1) for x, y, z in ring]
    f = [tuple(range(11, -1, -1)), tuple(range(12, 24))] + [(k, (k + 1) % 12, 12 + (k + 1) % 12, 12 + k) for k in range(12)]
    o = b.add('bad', v, f, material=mat()); b.subdivide(o)
    expect(flagged(notes(o), 'n-gon') or flagged(notes(o), 'more than four'), 'a 12-sided cap under subdivision went unnoticed')


@case('fault: triangles and stars on a subdivided surface are reported')
def _():
    top, bottom = (0, 0, 1), (0, 0, -1); ring = [(math.cos(a), math.sin(a), 0) for a in [2 * math.pi * k / 12 for k in range(12)]]
    v = ring + [top, bottom]; f = [(k, (k + 1) % 12, 12) for k in range(12)] + [((k + 1) % 12, k, 13) for k in range(12)]
    o = b.add('bad', v, f, material=mat()); b.subdivide(o)
    expect(flagged(notes(o), 'meet at one point') or flagged(notes(o), 'triangles'), 'a 12-edge star under subdivision went unnoticed')


@case('fault: an origin far from the object is reported')
def _():
    o = b.add('bad', [(x + 40, y, z) for x, y, z in CUBE_V], CUBE_F, material=mat()); b.bevel(o, .05)
    expect(flagged(notes(o), 'origin'), 'an origin 40 m from its mesh went unnoticed')


@case('fault: an object the size of a building that should be a prop is reported')
def _():
    o = b.lathe('mug', [(0, 0), (40, 0), (40, 90), (0, 90)], material=mat()); b.bevel(o, 1)
    expect(flagged(notes(o, expect_size=(.02, 5)), 'metres'), 'a 90 m mug went unnoticed')
    tiny = b.lathe('mug2', [(0, 0), (.00004, 0), (.00004, .00009), (0, .00009)], material=mat()); b.bevel(tiny, .000001)
    expect(flagged(notes(tiny), 'metres'), 'a mug a tenth of a millimetre tall went unnoticed even without expect_size')


@case('fault: two objects in exactly the same place are reported')
def _():
    a = b.box('a', (1, 1, 1), material=mat()); c = b.box('c', (1, 1, 1), material=mat())
    rows, _ = mesh_check.check([a, c], quiet=True)
    expect(any(flagged(r[2], 'same place') for r in rows), 'a duplicate left on top of its original went unnoticed')


@case('crossed cards in one place are not mistaken for a duplicate')
def _():
    v, f = grid(2); a = b.add('card a', v, f, material=mat()); c = b.add('card c', v, f, material=mat()); c.rotation_euler = (0, 0, math.radians(90))
    a.rotation_euler = (math.radians(90), 0, 0); c.rotation_euler = (math.radians(90), 0, math.radians(90)); bpy.context.view_layer.update()
    rows, _ = mesh_check.check([a, c], quiet=True)
    expect(not any(flagged(r[2], 'same place') for r in rows), 'two crossed foliage cards were called duplicates')


@case('fault: a part floating above everything is reported')
def _():
    table = b.box('table', (1, 1, .05), at=(0, 0, .7), material=mat()); cup = b.lathe('cup', MUG, at=(0, 0, .95), material=mat())
    ground = b.box('floor', (3, 3, .02), at=(0, 0, -.01), material=mat())
    leg = b.box('leg', (.05, .05, .7), at=(0, 0, .35), material=mat())
    found = mesh_check.contact([table, cup, ground, leg], quiet=True)
    expect(any(n.startswith('cup floats') for n in found), f'a cup hanging 20 cm above the table went unnoticed: {found}')
    expect(not any(n.startswith(('table', 'leg', 'floor')) for n in found), f'parts that do touch were reported: {found}')


@case('a solid mug is ready to print, and thin walls, holes and overhangs are reported')
def _():
    solid = b.lathe('solid', [(0, 0), (.04, 0), (.04, .09), (0, .09)])
    expect(not mesh_check.printable(solid, quiet=True), f'a solid cylinder was refused: {mesh_check.printable(solid, quiet=True)}')
    paper = b.lathe('paper', [(0, 0), (.04, 0), (.04, .09), (.0397, .09), (.0397, .0003), (0, .0003)])
    expect(flagged(mesh_check.printable(paper, quiet=True), 'thinner'), 'a wall of 0.3 mm went unnoticed')
    hole = b.add('hole', CUBE_V, CUBE_F[1:])
    expect(flagged(mesh_check.printable(hole, quiet=True), 'closed skin'), 'an open mesh went unnoticed')
    table = b.lathe('mushroom', [(0, 0), (.01, 0), (.01, .05), (.05, .05), (.05, .06), (0, .06)])
    expect(flagged(mesh_check.printable(table, quiet=True), 'overhang'), 'a flat underside in mid-air went unnoticed')
    two = b.add('two', CUBE_V + [(x * .1, y * .1, z * .1) for x, y, z in CUBE_V], CUBE_F + [tuple(i + 8 for i in q) for q in CUBE_F])
    expect(flagged(mesh_check.printable(two, quiet=True), 'separate shells'), 'a shell inside a shell went unnoticed')


@case('the triangle budget is enforced')
def _():
    o = b.blob('heavy', [((0, 0, 0), .3)], material=mat())
    rows, total = mesh_check.check([o], quiet=True)
    expect(total > 1000, 'the count is implausibly low')
    expect(mesh_check.over_budget(total, 500), 'a count over the budget was accepted')
    metric('blob: triangles for one ball', total, better='lower')


@case('node groups that ship with Blender are driven by input name on every Blender 5: found, renamed inputs followed, a missing one named')
def _():
    # our own group first: the way a modifier input is set changed in Blender 5.2, and set_input must work before and after
    cube = b.box('cube', (1, 1, 1), round=0); g = bpy.data.node_groups.new('shift', 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    g.interface.new_socket('Amount', in_out='INPUT', socket_type='NodeSocketFloat'); g.interface.new_socket('Thing', in_out='INPUT', socket_type='NodeSocketObject')
    gi, go, t, xyz = g.nodes.new('NodeGroupInput'), g.nodes.new('NodeGroupOutput'), g.nodes.new('GeometryNodeTransform'), g.nodes.new('ShaderNodeCombineXYZ')
    g.links.new(gi.outputs['Geometry'], t.inputs[0]); g.links.new(t.outputs[0], go.inputs[0]); g.links.new(gi.outputs['Amount'], xyz.inputs[0]); g.links.new(xyz.outputs[0], t.inputs['Translation'])
    m = cube.modifiers.new('shift', 'NODES'); m.node_group = g
    def low_x():
        bpy.context.view_layer.update(); ev = cube.evaluated_get(bpy.context.evaluated_depsgraph_get()); return min(v.co.x for v in ev.data.vertices)
    near(low_x(), -.5, 1e-5, 'cube before the input is set')
    expect(b.set_input(m, 2.0, 'Distance', 'Amount') == 'Amount', 'set_input must use the first name this group knows and say which'); near(low_x(), 1.5, 1e-5, 'cube after Amount was set to 2 through the modifier')
    expect(b.set_input(m, cube, 'Thing', kind='Object') == 'Thing', 'an object input is set the same way')
    expect(b.set_input(m, 1.0, 'Not There', optional=True) is None and abs(low_x() - 1.5) < 1e-5, 'an optional input this group lacks sets nothing')
    try: b.set_input(m, 1.0, 'Not There'); expect(False, 'an input that does not exist must be an error')
    except LookupError as e: expect(all(w in str(e) for w in ('"shift"', '"Not There"', 'Amount (Float)', 'Thing (Object)', bpy.app.version_string)), f'the error must name the group, the name asked, what the group has, and the Blender: {e}')
    try: b.group_input(g, 'Thing', kind='Float'); expect(False, 'a name of the wrong kind is not a match')
    except LookupError: pass
    # the bundled hair group: its inputs were renamed in 5.2, and from 5.2 it also asks where the surface comes from
    hair = b.bundled('Generate Hair Curves'); expect(b.bundled('Generate Hair Curves') == hair, 'asked twice, the group is loaded once')
    rest = b.group_input(hair, 'Resting Surface', 'Surface Rest Position'); expect(rest.name == ('Surface Rest Position' if bpy.app.version < (5, 2) else 'Resting Surface'), f'on {bpy.app.version_string} the rest-position input is called {rest.name}')
    expect(b.group_input(hair, 'Surface', kind='Object').socket_type == 'NodeSocketObject', 'two inputs are called Surface on 5.0: kind tells them apart')
    ball = b.lathe('ball', [(0, -.5), (.35, -.35), (.5, 0), (.35, .35), (0, .5)], segments=24)
    def fur(density):
        o = bpy.data.objects.new('fur', bpy.data.hair_curves.new('fur')); bpy.context.scene.collection.objects.link(o); fm = o.modifiers.new('hair', 'NODES'); fm.node_group = hair
        b.set_input(fm, ball, 'Surface', kind='Object'); b.set_input(fm, 'Object', 'Surface Source', optional=True); b.set_input(fm, float(density), 'Density'); b.set_input(fm, .1, 'Hair Length')
        bpy.context.view_layer.update(); return len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.curves)
    few, many = fur(50), fur(200); metric('hairs grown by the bundled group at density 200', many, better='higher')
    expect(few > 20 and 3 < many / few < 5, f'the bundled hair group must grow hair on this Blender, about four times as much at four times the density: {few} and {many}')
    expect(len([i for i in b.bundled('Scatter on Surface').interface.items_tree if i.item_type == 'SOCKET' and i.in_out == 'INPUT' and i.name in ('Density', 'Distribution Mask', 'Minimum Distance')]) == 3, 'Scatter on Surface ships with every Blender 5 and has the inputs the pitfalls name')
    try: b.bundled('No Such Group'); expect(False, 'a group that does not ship must be an error')
    except LookupError as e: expect('No Such Group' in str(e) and 'geometry_nodes_essentials.blend' in str(e), f'the error must name the group and the files searched: {e}')


main()
