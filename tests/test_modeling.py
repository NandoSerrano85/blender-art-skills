"""blender-modeling: the builders make clean geometry, and mesh_check catches each fault it claims to catch.

The second half is fault injection: every case builds one deliberately broken mesh - the mistakes beginners and generated scripts make -
and fails unless the checker names the fault. A checker that stays silent on a broken model is worse than no checker.
"""
SECONDS = 110
import contextlib, io, math
from harness import case, expect, near, between, metric, flagged, main, use
use('blender-modeling', 'blender-textures')
import bpy, bmesh
from types import SimpleNamespace
from mathutils import Matrix, Vector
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


def _shift_group(name='shift'):
    """A group that moves its geometry along X by Amount, with one input of every kind a modifier can hold."""
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    for n, t in (('Amount', 'Float'), ('Count', 'Int'), ('On', 'Bool'), ('Thing', 'Object'), ('Way', 'Vector'), ('Tint', 'Color'), ('Label', 'String'), ('Skin', 'Material'), ('Turn', 'Rotation')):
        g.interface.new_socket(n, in_out='INPUT', socket_type='NodeSocket' + t)
    gi, go, t, xyz = g.nodes.new('NodeGroupInput'), g.nodes.new('NodeGroupOutput'), g.nodes.new('GeometryNodeTransform'), g.nodes.new('ShaderNodeCombineXYZ')
    g.links.new(gi.outputs['Geometry'], t.inputs[0]); g.links.new(t.outputs[0], go.inputs[0]); g.links.new(gi.outputs['Amount'], xyz.inputs[0]); g.links.new(xyz.outputs[0], t.inputs['Translation'])
    return g

def _low_x(obj):
    bpy.context.view_layer.update(); return min(v.co.x for v in obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices)


@case('a modifier input refuses a doubled name, a wrong type and an unknown menu choice, on every Blender 5 alike')
def _():
    cube = b.box('cube', (1, 1, 1), round=0); g = _shift_group(); m = cube.modifiers.new('shift', 'NODES'); m.node_group = g
    skin = bpy.data.materials.new('skin')
    good = {'Amount': 2, 'Count': 3, 'On': True, 'Thing': cube, 'Way': (1, 2, 3), 'Tint': (1, .5, 0, 1), 'Label': 'hi', 'Skin': skin, 'Turn': (0, 0, 1)}
    for name, value in good.items():
        expect(b.set_input(m, value, name) == name, f'{name} must take {value!r}'); got = b.get_input(m, name)
        same = all(abs(a - c) < 1e-6 for a, c in zip(got, value)) and len(got) == len(value) if isinstance(value, tuple) else got == value
        expect(same, f'{name} was set to {value!r} and reads back as {got!r}')
    near(_low_x(cube), 1.5, 1e-5, 'cube moved by Amount 2')
    # Blender itself lets some of these through, and not the same ones on each release: 5.0 takes an object for a material,
    # 5.2 takes True for a number and 1 for a switch. The helper refuses them all, and leaves the value as it was.
    bad = [('Amount', 'two'), ('Amount', True), ('Amount', None), ('Count', 2.7), ('Count', True), ('On', 1), ('On', 'yes'), ('Thing', 'cube'), ('Thing', skin), ('Skin', cube),
           ('Way', 1.0), ('Way', (1, 2)), ('Way', 'abc'), ('Tint', (1, 0, 0)), ('Label', 3), ('Turn', (1, 2, 3, 4))]
    for name, value in bad:
        before = b.get_input(m, name)
        try: b.set_input(m, value, name); expect(False, f'{name} took {value!r}, which is not a value of its kind')
        except TypeError as e: expect(f'"{name}"' in str(e) and '"shift"' in str(e) and repr(value) in str(e), f'the error must name the input, the group and the value: {e}')
        expect(b.get_input(m, name) == before, f'{name} was refused {value!r} and yet changed from {before!r} to {b.get_input(m, name)!r}')
    expect(b.set_input(m, None, 'Thing') == 'Thing' and b.get_input(m, 'Thing') is None, 'None empties an object input')
    for call in (lambda: b.set_input(m, cube.data, 'Geometry'), lambda: b.get_input(m, 'Geometry')):
        try: call(); expect(False, 'geometry is not a value a modifier holds')
        except TypeError: pass
    # one name, two inputs: an error that names both, unless kind picks one
    two = bpy.data.node_groups.new('doubled', 'GeometryNodeTree'); two.interface.new_socket('Surface', in_out='INPUT', socket_type='NodeSocketGeometry'); two.interface.new_socket('Surface', in_out='INPUT', socket_type='NodeSocketObject')
    two.interface.new_socket('Size', in_out='INPUT', socket_type='NodeSocketFloat'); two.interface.new_socket('Size', in_out='INPUT', socket_type='NodeSocketFloat')
    try: b.group_input(two, 'Surface'); expect(False, 'two inputs are called Surface: choosing one silently is the fault')
    except LookupError as e: expect('2 inputs named "Surface"' in str(e) and 'Geometry' in str(e) and 'Object' in str(e) and 'kind=' in str(e), f'the error must name both and say how to choose: {e}')
    expect(b.group_input(two, 'Surface', kind='Object').socket_type == 'NodeSocketObject' and b.group_input(two, 'Surface', kind='geometry').socket_type == 'NodeSocketGeometry', 'kind picks one of two')
    try: b.group_input(two, 'Size', kind='Float'); expect(False, 'two inputs of one name and one kind cannot be told apart')
    except LookupError as e: expect('2 inputs named "Size"' in str(e), str(e))
    try: b.group_input(two, 'Old Name', 'Surface'); expect(False, 'a later name that fits two inputs is as doubtful as a first one')
    except LookupError: pass
    # a menu, on the hair group that ships with Blender: chosen by name on every release, and an unknown name is an error.
    # On 5.0 and 5.1 Blender stores the choice as a number and takes any number without complaint.
    fur = bpy.data.objects.new('fur', bpy.data.hair_curves.new('fur')); bpy.context.scene.collection.objects.link(fur); fm = fur.modifiers.new('hair', 'NODES'); fm.node_group = b.bundled('Generate Hair Curves')
    expect(b.get_input(fm, 'Distribution Method') == 'Random', f'the menu reads back as the name of its choice, got {b.get_input(fm, "Distribution Method")!r}')
    b.set_input(fm, 'Poisson Disk', 'Distribution Method'); expect(b.get_input(fm, 'Distribution Method') == 'Poisson Disk', 'a menu is set by the name of the choice')
    for wrong in ('Nope', 1, 7):
        try: b.set_input(fm, wrong, 'Distribution Method'); expect(False, f'{wrong!r} is not a choice of the menu')
        except LookupError as e: expect('Random' in str(e) and 'Poisson Disk' in str(e), f'the error must list the choices: {e}')
    expect(b.get_input(fm, 'Distribution Method') == 'Poisson Disk', 'a refused choice leaves the menu as it was')


@case('a modifier input set by name can be keyed, driven, copied and saved, and an ignored one is reported')
def _():
    import os, tempfile
    cube = b.box('cube', (1, 1, 1), round=0); g = _shift_group('carry'); m = cube.modifiers.new('carry "it"', 'NODES'); m.node_group = g; sc = bpy.context.scene
    path = b.input_path(m, 'Amount'); expect(path.startswith('modifiers["carry \\"it\\""]'), f'the path must quote the modifier name safely: {path}')
    # keyframes: 0 at frame 1, 4 at frame 11. The curve eases in and out, so the middle frame is exactly half way.
    for frame, value in ((1, 0.0), (11, 4.0)): b.set_input(m, value, 'Amount'); expect(cube.keyframe_insert(path, frame=frame), f'no key was set at frame {frame} through {path}')
    for frame, value in ((1, 0.0), (6, 2.0), (11, 4.0)):
        sc.frame_set(frame); near(b.get_input(m, 'Amount'), value, 1e-4, f'keyed Amount at frame {frame}'); near(_low_x(cube), value - .5, 1e-4, f'the cube at frame {frame}')
    # a driver on the same path
    cube.animation_data_clear(); b.set_input(m, 0.0, 'Amount'); d = cube.driver_add(path).driver; d.type = 'SCRIPTED'; d.expression = 'frame / 2'
    sc.frame_set(8); near(b.get_input(m, 'Amount'), 4.0, 1e-4, 'driven Amount at frame 8'); near(_low_x(cube), 3.5, 1e-4, 'the driven cube at frame 8')
    cube.animation_data_clear(); sc.frame_set(1)
    # a copy carries the value, and is then its own
    b.set_input(m, 3.0, 'Amount'); twin = cube.copy(); twin.data = cube.data.copy(); sc.collection.objects.link(twin); tm = twin.modifiers[m.name]
    near(b.get_input(tm, 'Amount'), 3.0, 1e-6, 'the copy'); b.set_input(tm, 1.0, 'Amount'); near(b.get_input(m, 'Amount'), 3.0, 1e-6, 'the original after its copy was changed'); near(_low_x(twin), .5, 1e-5, 'the copy moved by its own Amount')
    # the hair group through a save and a reload, with the report of ignored inputs
    ball = b.lathe('ball', [(0, -.5), (.35, -.35), (.5, 0), (.35, .35), (0, .5)], segments=24)
    fur = bpy.data.objects.new('fur', bpy.data.hair_curves.new('fur')); sc.collection.objects.link(fur); fm = fur.modifiers.new('hair', 'NODES'); fm.node_group = b.bundled('Generate Hair Curves')
    def hairs(o): bpy.context.view_layer.update(); return len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.curves)
    can_tell = bpy.app.version >= (5, 2)
    expect(b.ignored_inputs(fm) == ([] if can_tell else None), f'nothing is set yet; from 5.2 that is [], before it Blender cannot say: {b.ignored_inputs(fm)}')
    b.set_input(fm, ball, 'Surface', kind='Object'); b.set_input(fm, 150.0, 'Density')
    if can_tell:                                            # the trap: the surface is accepted and does nothing until Surface Source says Object
        expect(b.ignored_inputs(fm) == ['Surface'] and hairs(fur) == 0, f'from 5.2 a surface object is ignored while Surface Source is Attached: ignored {b.ignored_inputs(fm)}, {hairs(fur)} hairs')
        b.set_input(fm, 'Object', 'Surface Source')
    else: expect(b.set_input(fm, 'Object', 'Surface Source', optional=True) is None and b.ignored_inputs(fm) is None, 'before 5.2 there is no Surface Source, and no way to ask which inputs are read')
    grown = hairs(fur); expect(grown > 200 and b.ignored_inputs(fm) in ([], None), f'with everything set the hair must grow and nothing be ignored: {grown} hairs, ignored {b.ignored_inputs(fm)}')
    b.set_input(m, 2.5, 'Amount'); b.set_input(m, (1, 2, 3), 'Way'); b.set_input(m, 'kept', 'Label')
    file = os.path.join(tempfile.mkdtemp(), 'inputs.blend'); bpy.ops.wm.save_as_mainfile(filepath=file); bpy.ops.wm.open_mainfile(filepath=file)
    cube, fur, ball = (bpy.data.objects[n] for n in ('cube', 'fur', 'ball')); m, fm = cube.modifiers[0], fur.modifiers[0]
    near(b.get_input(m, 'Amount'), 2.5, 1e-6, 'Amount after the file was saved and opened again'); near(_low_x(cube), 2.0, 1e-5, 'the cube after reload')
    expect(b.get_input(m, 'Way') == (1.0, 2.0, 3.0) and b.get_input(m, 'Label') == 'kept' and b.get_input(m, 'Thing') is None, 'a vector, a text and an empty object input after reload')
    expect(b.get_input(fm, 'Surface', kind='Object') == ball and b.get_input(fm, 'Density') == 150.0, 'the hair inputs after reload')
    expect(hairs(fur) == grown, f'the same hair after reload: {grown} before, {hairs(fur)} after')


# ------------------------------------------------------------------ hero assets: parts, quads, a budget
def ball(name='ball', r=.02, at=(0, 0, 0), inward=False, detail=4):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=detail, radius=r, location=at); o = bpy.context.object; o.name = name
    if inward: o.data.flip_normals()
    return o


def joined(*objs):
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); return objs[0]


def volume(o):
    bm = bmesh.new(); bm.from_mesh(o.data); v = bm.calc_volume(signed=True); bm.free(); return v


def parts():
    """A chest as a hero has to be built: named parts, each with its material, bevelled, all quads, 5,000 to 25,000 faces."""
    out = []
    for name, size, at in (('body', (.6, .4, .3), (0, 0, .15)), ('lid', (.62, .42, .08), (0, 0, .35)), ('strap.L', (.05, .44, .42), (.2, 0, .2))):
        o = b.box(name, size, at=at, round=.012, material=bpy.data.materials.new(name)); b.bake(o); b.subdivide(o, 2 if name != 'body' else 3, 3); b.bake(o); out.append(o)
    return out


HERO = (100, 200_000)                                       # a budget that asks nothing, where the case is about something else


@case('a hero asset of named, bevelled parts with their own materials passes, and one fused blob does not')
def _():
    good = parts(); r = mesh_check.hero(good, HERO, quiet=True)
    expect(not r['notes'] and r['parts'] == 3 and len(r['materials']) == 3 and r['quads'] > .95, f'a sound chest was reported: {r}')
    blob = b.blob('blob', [((0, 0, 0), .3), ((.2, 0, .1), .2)]); blob.data.materials.append(mat())
    expect(flagged(mesh_check.hero([blob], HERO, quiet=True)['notes'], 'one single skin'), 'a fused blob passed as a hero')
    expect(not flagged(mesh_check.hero([blob], HERO, least=1, quiet=True)['notes'], 'one single skin'), 'a stone, which is one piece in life (least=1), was refused')


@case('fault: hero parts that share one material, have none, or keep the name of a primitive are reported')
def _():
    good = parts(); one = good[0].data.materials[0]
    for o in good: o.data.materials.clear(); o.data.materials.append(one)
    expect(flagged(mesh_check.hero(good, HERO, quiet=True)['notes'], 'share the one material'), 'three parts with one material went unnoticed')
    good[1].data.materials.clear(); expect(flagged(mesh_check.hero(good, HERO, quiet=True)['notes'], 'without a material', 'lid'), 'a part without a material went unnoticed')
    good[2].name = 'Cube.003'; expect(flagged(mesh_check.hero(good, HERO, quiet=True)['notes'], 'named after', 'Cube.003'), 'a part called Cube.003 went unnoticed')


@case('fault: a hero border that is only painted on, a raw box and triangles are reported')
def _():
    ball_ = b.lathe('ball', [(0, -.1)] + [(.1 * math.cos(a), .1 * math.sin(a)) for a in [-1.5 + 3 * k / 24 for k in range(25)]] + [(0, .1)], segments=48)
    ball_.data.materials.append(bpy.data.materials.new('upper')); ball_.data.materials.append(bpy.data.materials.new('lower'))
    for q in ball_.data.polygons: q.material_index = int(q.center.z < 0); q.use_smooth = True
    expect(flagged(mesh_check.hero([ball_], HERO, quiet=True)['notes'], 'painted on', 'upper'), 'two materials that meet in a smooth skin went unnoticed')
    bm = bmesh.new(); bm.from_mesh(ball_.data); k = bm.edges.layers.float.new('crease_edge')
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.link_faces[0].material_index != e.link_faces[1].material_index: e[k] = 1
    bm.to_mesh(ball_.data); bm.free(); expect(not flagged(mesh_check.hero([ball_], HERO, quiet=True)['notes'], 'painted on'), 'a creased border was reported')
    raw = b.add('crate', CUBE_V, CUBE_F); raw.data.materials.append(mat()); raw.data.polygons.foreach_set('use_smooth', [True] * 6)
    expect(flagged(mesh_check.hero([raw, *parts()], HERO, quiet=True)['notes'], 'razor-sharp', 'crate'), 'a raw box among the parts went unnoticed')
    tri = ball('stone', .1); tri.data.materials.append(mat()); expect(flagged(mesh_check.hero([tri], HERO, least=1, quiet=True)['notes'], 'are quads'), 'an all-triangle hero went unnoticed')


@case('the hero face budget holds, counts modifiers and leaves the outline out')
def _():
    good = parts(); n = mesh_check.hero(good, HERO, quiet=True)['faces']
    expect(flagged(mesh_check.hero(good, (10, n - 1), quiet=True)['notes'], 'over the hero budget'), 'one face too many went unnoticed'); expect(not flagged(mesh_check.hero(good, (10, n), quiet=True)['notes'], 'budget'), 'exactly the budget was refused')
    expect(flagged(mesh_check.hero(good, (n + 1, 10 * n), quiet=True)['notes'], 'under the'), 'too few faces were not mentioned')
    ink = bpy.data.materials.new('ink #000000'); good[0].data.materials.append(ink); m = good[0].modifiers.new('ink', 'SOLIDIFY'); m.use_flip_normals = True; m.material_offset = 1; m.use_rim = False
    expect(mesh_check.hero(good, HERO, quiet=True)['faces'] == n, 'the outline was counted as faces of the asset')


@case('mesh_check.check holds an object to the hero list only when it is marked or asked for')
def _():
    o = b.box('plain', (1, 1, 1), material=mat()); names = lambda **k: [r[0] for r in mesh_check.check([o], quiet=True, **k)[0]]
    expect('hero asset' not in names(), 'an ordinary box was held to the hero list'); expect('hero asset' in names(hero=True), 'hero=True was ignored')
    o['hero'] = 'pbr_ultra'; expect('hero asset' in names() and 'hero asset' not in names(hero=False), 'the mark on the object was not read, or hero=False was ignored')


@case('split takes a joined model apart by material and by loose piece, and loses no face')
def _():
    good = parts(); extra = b.box('strap.R', (.05, .44, .42), at=(-.2, 0, .2), material=good[2].data.materials[0]); n = sum(len(o.data.polygons) for o in (*good, extra)); one = joined(*good, extra); one.name = 'chest'
    out = b.split(one, {'strap.L': 'strap'}); expect(len(out) == 4 and sum(len(o.data.polygons) for o in out) == n, f'{len(out)} parts, {sum(len(o.data.polygons) for o in out)} of {n} faces')
    expect(sorted(o.name for o in out) == ['chest body', 'chest lid', 'chest strap.00', 'chest strap.01'], f'{[o.name for o in out]}'); expect(all(len(o.data.materials) == 1 for o in out), 'a part kept materials of the others')


# ------------------------------------------------------------------ quads over anything
@case('remesh lays clean quads over a stone within the number asked, close to it, and leaves the stone alone')
def _():
    import quads
    o = b.blob('stone', [((0, 0, 0), .4), ((.35, 0, .1), .28)]); n = len(o.data.polygons); low = quads.remesh(o, 2000, quiet=True); r = quads.fit(low, o, quiet=True); got = len(low.data.polygons)
    expect(1000 <= got <= 2000, f'{got} faces of 2000'); expect(quads.quad_share(low.data) == 1, 'not all quads'); expect(not r['notes'], f'{r["notes"]}'); expect(len(o.data.polygons) == n, 'the detailed model was changed')
    metric('hero.remesh_faces_of_2000', got, 'higher'); metric('hero.remesh_stray', r['stray'], 'lower')


@case('remesh works on a small model, a turned and scaled one, and one with a face turned the wrong way')
def _():
    import quads
    small = ball('bead', .0005); low = quads.remesh(small, 600, quiet=True); near(max(low.dimensions), .001, .00005, 'a bead of 1 mm after the remesh')
    x = b.blob('x', [((0, 0, 0), .4)]); x.scale = (2, 1, 1); x.rotation_euler = (.4, .3, .2); x.location = (3, 0, 1); bpy.context.view_layer.update(); low = quads.remesh(x, 1500, quiet=True); expect(not quads.fit(low, x, quiet=True)['wrong'] > .01, 'faces look the wrong way'); near((low.matrix_world.translation - x.matrix_world.translation).length, 0, 1e-4, 'it moved')
    y = b.blob('y', [((0, 0, 0), .4)]); y.data.polygons[5].flip(); r = quads.fit(quads.remesh(y, 1500, quiet=True), y, quiet=True); expect(r['wrong'] < .01, f'{r["wrong"]:.0%} faces the wrong way after one flipped face')


@case('fault: a light mesh that misses part of the model is reported by fit')
def _():
    import quads
    o = b.blob('two', [((0, 0, 0), .4), ((.5, 0, 0), .3)]); short = b.blob('one', [((0, 0, 0), .4)]); expect(flagged(quads.fit(short, o, quiet=True)['notes'], 'away from the light mesh'), 'a light mesh without half of the model went unnoticed')
    inward = quads.remesh(o, 1500, quiet=True); inward.data.flip_normals(); expect(flagged(quads.fit(inward, o, quiet=True)['notes'], 'wrong'), 'a light mesh turned inside out went unnoticed')


# ------------------------------------------------------------------ skins that cross themselves, and prints
@case('self_hits is silent on sound meshes, at any size, and names each way a skin can go wrong')
def _():
    for what, o in (('a mug', b.lathe('mug', MUG)), ('a bead of half a millimetre', ball(r=.0005)), ('a house', b.box('house', (10, 10, 3))), ('a hollow ball', joined(ball(), ball(r=.015, inward=True)))):
        r = mesh_check.self_hits(o, quiet=True); expect(not r['notes'], f'{what}: {r}')
    dent = ball('dent')
    for v in dent.data.vertices: v.co.z -= .045 * (v.co.z > .012)
    expect(flagged(mesh_check.self_hits(dent, quiet=True)['notes'], 'pass through the same skin'), 'a ball pushed through itself went unnoticed')
    tiny = ball('tiny', .0005)
    for v in tiny.data.vertices: v.co.z -= .001125 * (v.co.z > .0003)
    expect(mesh_check.self_hits(tiny, quiet=True)['inside'] > 50, 'the same fault at a fortieth of the size went unnoticed')
    r = mesh_check.self_hits(joined(ball('a'), ball('c', at=(.02, 0, 0))), quiet=True); expect(r['between'] and not r['inside'] and all(n.severity == 'note' for n in r['notes']), f'two shells that cross are normal building, a note at most: {r}')
    expect(flagged(mesh_check.self_hits(joined(ball('d'), ball('e')), quiet=True)['notes'], 'on top of others'), 'a shell that exists twice went unnoticed')
    expect(mesh_check.self_hits(joined(b.box('f', (.02, .02, .02)), b.box('g', (.01, .01, .02), at=(0, 0, .02))), quiet=True)['flat'], 'two faces in one plane went unnoticed')
    expect(mesh_check.self_hits(joined(ball('h'), ball('i', at=(.06, 0, 0), inward=True)), quiet=True)['inverted'] == 1, 'one of two balls inside out went unnoticed')


def _spike(name, swap=0, roll=0):
    """A box with a bent top, and a spike from its floor to between the two ways to cut that top. swap: the other two corners are the high ones; roll: the top starts at its next corner."""
    V = [(0, 0, -1), (1, 0, -1), (1, 1, -1), (0, 1, -1), (0, 0, 1), (1, 0, 0), (1, 1, 1), (0, 1, 0), (.45, .45, -1), (.55, .45, -1), (.55, .55, -1), (.45, .55, -1), (.5, .5, .5)]
    F = [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 8, 9, 1), (1, 9, 10, 2), (2, 10, 11, 3), (3, 11, 8, 0), (8, 12, 9), (9, 12, 10), (10, 12, 11), (11, 12, 8)]
    return b.add(name, [(x, y, 1 - z if swap and 3 < i < 8 else z) for i, (x, y, z) in enumerate(V)], [F[0][roll:] + F[0][:roll]] + F[1:])


def _there_and_back(o, kind='glb'):
    """What self_hits finds in the file that an export of this object writes."""
    import tempfile; path = f'{tempfile.mkdtemp()}/x.{kind}'; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); was = set(bpy.data.objects)
    if kind == 'glb': bpy.ops.export_scene.gltf(filepath=path, use_selection=True); bpy.ops.import_scene.gltf(filepath=path)
    elif kind == 'stl': bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True); bpy.ops.wm.stl_import(filepath=path)
    else: bpy.ops.export_scene.fbx(filepath=path, use_selection=True, use_triangles=True); bpy.ops.import_scene.fbx(filepath=path)
    new = [x for x in bpy.data.objects if x not in was]; n = sum(mesh_check.self_hits(x, quiet=True)['inside'] for x in new if x.type == 'MESH')
    for x in new: bpy.data.objects.remove(x)
    return n


@case('a bent quad is cut as the file will have it: what crosses in the .glb and .stl is a must, what crosses in the .fbx is told too, and as_drawn mends it')
def _():
    import random; R = random.Random(3); told = 0
    for swap in (0, 1):
        for roll in (0, 1):
            o = _spike(f'spike{swap}{roll}', swap, roll); r = mesh_check.self_hits(o, quiet=True); files = {k: _there_and_back(o, k) for k in ('glb', 'stl', 'fbx')}; only = files['fbx'] > 0 == r['inside']; told += only
            expect((r['inside'], r['other']) == ((6, 0) if swap == roll else (0, 6)) and files['glb'] == files['stl'] == r['inside'] and len(mesh_check.crossing(o.data)) == 5, f'top {swap}, first corner {roll}: {r["inside"]} triangles and {r["other"]} another way here, {files} in the files')
            expect(flagged(r['notes'], 'pass through the same skin') if r['inside'] else [n.severity for n in r['notes']] == ['should fix'] and 'cut as an .fbx' in r['notes'][0] and 'first at 0.' in r['notes'][0] and r['where'], f'{r["notes"]}')
            if only:
                keep = o.data.copy(); mesh_check.as_drawn(o); files = {k: _there_and_back(o, k) for k in ('glb', 'stl', 'fbx')}; r = mesh_check.self_hits(o, quiet=True); expect(not r['notes'] and not any(files.values()), f'after as_drawn: {r["notes"]}, {files}')
                o.data = keep; bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.quads_convert_to_tris(); bpy.ops.object.mode_set(mode='OBJECT'); expect(mesh_check.self_hits(o, quiet=True)['inside'] == 6, 'Ctrl+T does no harm any more: say so in the guide')
    expect(told == 2, 'the mesh has no case in which only the .fbx crosses itself')
    wild = fbx = 0
    for n in range(80):                                     # crumpled sheets of strongly bent and hollow quads
        o = b.add(f'sheet{n}', [(x + R.gauss(0, .45), y + R.gauss(0, .45), R.gauss(0, .45)) for y in range(5) for x in range(5)], [(5 * y + x, 5 * y + x + 1, 5 * y + x + 6, 5 * y + x + 5) for y in range(4) for x in range(4)])
        r = mesh_check.self_hits(o, quiet=True); there, other = _there_and_back(o), _there_and_back(o, 'fbx'); wild += there > 0; expect(r['inside'] == there and not (there and r['other']), f'sheet {n}: {r["inside"]} here and {r["other"]} another way, {there} in the .glb')
        if other and not there: fbx += 1; expect(r['other'] >= other, f'sheet {n}: {other} triangles cross in the .fbx, {r["other"]} are told')
        bpy.data.objects.remove(o)
    lids = 0
    for n in range(60):                                     # a crooked lid of many sides over a spike
        c = 5 + n % 4; V = [(math.cos(6.283 * i / c), math.sin(6.283 * i / c), z + (R.gauss(0, .5) if z else -1)) for z in (0, 1) for i in range(c)] + [(.1, 0, -.8), (0, .1, -.8), (-.1, 0, -.8), (0, 0, 1)]; k = 2 * c
        o = b.add(f'lid{n}', V, [tuple(range(c, 2 * c))] + [(i, (i + 1) % c, c + (i + 1) % c, c + i) for i in range(c)] + [(k, k + 1, k + 3), (k + 1, k + 2, k + 3), (k + 2, k, k + 3)] + [(0, i + 1, i) for i in range(1, c - 1)] + [(0, 1, k), (1, k, k + 1)])
        r = mesh_check.self_hits(o, quiet=True); there, other = _there_and_back(o), _there_and_back(o, 'fbx'); expect(r['inside'] == there, f'lid {n}: {r["inside"]} here, {there} in the .glb')
        if other and not there: lids += 1; expect(r['other'] >= other, f'lid {n} of {c} sides: {other} triangles cross in the .fbx, {r["other"]} are told')
        bpy.data.objects.remove(o)
    expect(wild > 20 and fbx and lids > 2, f'{wild} sheets cross in the .glb, {fbx} and {lids} lids only in the .fbx: too few to show anything')


@case('a thin wall of bent quads is sound: no cut of one side is held against another cut of the other side, and a repair leaves it alone')
def _():
    import quads
    o = b.cloth_ring('skirt', [(1, .2), (.5, .4), (0, .5)]); r = mesh_check.self_hits(o, quiet=True); expect(not r['notes'], f'{r["notes"]}'); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); was = [v.co.copy() for v in me.vertices]
    expect(not mesh_check.crossing(me) and mesh_check.untangle(me) == 0 and all((v.co - w).length == 0 for v, w in zip(me.vertices, was)), 'a sound skirt was moved'); big = o.dimensions.copy()
    low = quads.remesh(o, 400); expect(all(abs(a / c - 1) < .01 for a, c in zip(low.dimensions, big)) and not low.get('crossed') and not mesh_check.self_hits(low, quiet=True)['notes'], f'{tuple(big)} became {tuple(low.dimensions)}')
    # the light mesh as it comes from its lines of edges: each side is cut another way, so that they cross as drawn. Its quads are turned to agree, with what their corners carry, and no point moves
    keep, raw = mesh_check.untangle, []; mesh_check.untangle = lambda me: raw.append(me.copy()) or keep(me)
    try: quads.remesh(o, 400)
    finally: mesh_check.untangle = keep
    me = raw[0]; n = len(mesh_check.crossing(me)); me.uv_layers.new(name='map').data.foreach_set('uv', [x for i in range(len(me.loops)) for x in (i, 1)]); me.attributes.new('worn', 'BOOLEAN', 'CORNER').data.foreach_set('value', [i % 3 == 0 for i in range(len(me.loops))]); paint = me.color_attributes.new('paint', 'BYTE_COLOR', 'CORNER'); paint.data.foreach_set('color', [x for i in range(len(me.loops)) for x in (i % 2, 0, 0, 1)])
    sides = lambda: sorted((round(u.uv.x), l.vertex_index, l.edge_index, w.value, round(c.color[0])) for l, u, w, c in zip(me.loops, me.uv_layers['map'].data, me.attributes['worn'].data, me.color_attributes['paint'].data)); before, was = sides(), [v.co.copy() for v in me.vertices]; left = mesh_check.untangle(me)
    expect(n > 10 and left == 0 and all((v.co - w).length == 0 for v, w in zip(me.vertices, was)) and sides() == before and not me.validate(), f'{n} faces crossed, {left} still do; points moved or corners lost what they carry')
    bad = raw[1] if len(raw) > 1 else me.copy(); ins = [v for v in bad.vertices if v.index % 3 == 0]
    for v in ins: v.co += v.normal * -.03
    bad.update(); whole = sum(q.area for q in bad.polygons); n = len(mesh_check.crossing(bad)); left = mesh_check.untangle(bad); now = sum(q.area for q in bad.polygons); expect(n > 10 and now > .95 * whole and left == len(mesh_check.crossing(bad)), f'a wall folded into itself all over: {n} faces crossed, {left} still do, {now / whole:.0%} of its skin is left')
    plate = b.add('plate', [(x / 4 - 1, y / 4 - 1, (x / 4 - 1) * (y / 4 - 1) * .6) for y in range(9) for x in range(9)], [(9 * y + x, 9 * y + x + 1, 9 * y + x + 10, 9 * y + x + 9) for y in range(8) for x in range(8)]); m = plate.modifiers.new('s', 'SOLIDIFY'); m.thickness = .003; r = mesh_check.self_hits(plate, quiet=True); expect(not r['notes'], f'a saddle: {r["notes"]}')


@case('the other cuts: split seams, an ink line, two shells, the place, and as_drawn keeps what the mesh carries')
def _():
    def only(o): r = mesh_check.self_hits(o, quiet=True); return r['inside'], r['other']
    o = _spike('split', 0, 1); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.split_edges(bm, edges=bm.edges[:]); bm.to_mesh(o.data); bm.free(); expect(only(o) == (0, 6), f'split at its seams: {only(o)}')
    o = _spike('inked', 0, 1); mark = o.data.attributes.new('ink_shell', 'INT', 'FACE'); mark.data.foreach_set('value', [1] * len(o.data.polygons)); ground = b.box('ground', (1, 1, 1), at=(5, 0, 0), round=0); two = joined(ground, o); expect(only(two) == (0, 0), f'an ink line was judged: {only(two)}')
    balls = []
    for k, x in enumerate((0, .06)): R = .05; balls.append(b.add(f'ball{k}', [(x + R * math.sin(a) * math.cos(t) * (1 + .1 * math.sin(5 * t)), R * math.sin(a) * math.sin(t), R * math.cos(a)) for a in (.3, .8, 1.3, 1.8, 2.3, 2.8) for t in [math.pi * i / 6 for i in range(12)]], [(12 * i + j, 12 * (i + 1) + j, 12 * (i + 1) + (j + 1) % 12, 12 * i + (j + 1) % 12) for i in range(5) for j in range(12)]))
    two = joined(*balls); r = mesh_check.self_hits(two, quiet=True); expect(r['between'] and not r['inside'] and not r['other'] and not mesh_check.crossing(two.data), f'two balls that cross: {r}')
    o = _spike('moved', 0, 1); o.location = (10, 20, 30); bpy.context.view_layer.update(); w = mesh_check.self_hits(o, quiet=True)['where']; expect(w and all(abs(a - c) <= 1.01 for a, c in zip(w, (10, 20, 30))), f'the place: {w}')
    o = _spike('rich', 0, 1); me = o.data; uv = me.uv_layers.new(name='map'); uv.data.foreach_set('uv', [x for l in me.loops for x in (l.index, 0)]); me.polygons[0].material_index = 1; o.shape_key_add(name='Basis'); o.shape_key_add(name='up').data[12].co.z += .2
    me.normals_split_custom_set([(Vector((l.index % 3 - 1, .3, 1)) + 2 * me.polygons[next(p.index for p in me.polygons if l.index in p.loop_indices)].normal).normalized() for l in me.loops])
    corner = lambda: {(l.vertex_index, tuple(round(x, 3) for x in uv_.uv)): me.corner_normals[l.index].vector.copy() for l, uv_ in zip(me.loops, me.uv_layers['map'].data)}
    before, n = corner(), len(me.polygons); cut = mesh_check.as_drawn(o); after = corner(); expect(cut == 9 and len(me.polygons) == n + 9 and all(len(p.vertices) == 3 for p in me.polygons), f'{cut} faces cut, {len(me.polygons)} now')
    expect(set(before) == set(after) and max((before[k] - after[k]).length for k in before) < .02, f'UVs {len(set(before) ^ set(after))} apart, normals {max((before[k] - after[k]).length for k in before if k in after):.3f}'); expect(sum(p.material_index for p in me.polygons) == 2 and abs(o.data.shape_keys.key_blocks['up'].data[12].co.z - .7) < 1e-5 and 'as drawn' not in me.attributes, 'a material, a shape key or a leftover'); expect(mesh_check.as_drawn(o) == 0, 'a second time')
    o.modifiers.new('s', 'SUBSURF')
    try: mesh_check.as_drawn(o)
    except ValueError as e: expect('modifiers (s)' in str(e), f'{e}')
    else: raise AssertionError('cut below a modifier that comes after it')


@case('the print check tells shells that cross from shells apart, finds a wedge that thins out, and keeps a hollow')
def _():
    cross = joined(ball('a'), ball('c', at=(.02, 0, 0))); apart = joined(ball('d'), ball('e', at=(.06, 0, 0)))
    expect(flagged(mesh_check.printable(cross, quiet=True), 'cross each other') and flagged(mesh_check.printable(apart, quiet=True), 'do not cross'), 'the two cases read the same')
    wedge = b.add('wedge', [(0, 0, 0), (.05, 0, 0), (.05, .03, 0), (0, .03, 0), (0, 0, .02), (0, .03, .02)], [(3, 2, 1, 0), (0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5)])
    expect(flagged(mesh_check.printable(wedge, quiet=True), 'thinner', 'place at ('), 'a wedge that thins to nothing went unnoticed, or without the place')
    slab = b.box('slab', (.05, .05, .002)); expect(not flagged(mesh_check.printable(slab, quiet=True), 'thinner'), 'a slab of 2 mm was called thin at its edges')
    expect(flagged(mesh_check.printable(slab, wall='binder jet', quiet=True), 'thinner'), 'the limit of a named process was not used')
    hollow = joined(ball('f'), ball('g', .015, inward=True)); expect(not flagged(mesh_check.printable(hollow, quiet=True), 'inside out'), 'the inner wall of a hollow was called inside out')


@case('fault: an even thickness on a sheet that folds back on itself throws a point far away; on a box and a smooth sheet it is silent')
def _():
    def sheet(h):
        o = b.add('cloth', [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (.5, .5, h)], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]); b.solidify(o, .01); return o
    bad = sheet(20); seen = notes(bad); expect(flagged(seen, 'a spike'), str(seen)); expect(not flagged(notes(sheet(.1)), 'a spike'), 'a gentle tent was called a spike')
    bad.modifiers[0].use_even_offset = False; expect(not flagged(notes(bad), 'a spike'), 'still there without even thickness')
    x = b.box('box', (1, 1, 1), round=0); b.solidify(x, .02); expect(not flagged(notes(x), 'a spike'), 'a box was called a spike')


@case('a light mesh keeps the rings of a lock of hair: whole lines are taken out, the shape stays, and a pupil stays round')
def _():
    import quads
    lock = b.tube('lock', [(0, 0, 0), (.02, .01, -.05), (.03, 0, -.12), (.01, 0, -.2)], [.012, .02, .015, .0005], segments=16, flat=.4); n = len(lock.data.polygons)
    low = quads.remesh(lock, n // 2, quiet=True); r = quads.fit(low, lock, quiet=True); expect('lines' in low['quads'], low['quads']); expect(.4 * n / 2 <= len(low.data.polygons) <= n // 2 and quads.quad_share(low.data) > .9 and r['lost'] < .01 and r['wrong'] == 0, f'{len(low.data.polygons)} of {n}: {r}')
    k = 40; ring = lambda r: [(r * math.cos(6.28318 * i / k), 0, r * math.sin(6.28318 * i / k)) for i in range(k)]; P = [(0, 0, 0)] + ring(.3) + ring(.7) + ring(1)
    F = [(0, 1 + i, 1 + (i + 1) % k) for i in range(k)] + [(1 + j * k + i, 1 + (j + 1) * k + i, 1 + (j + 1) * k + (i + 1) % k, 1 + j * k + (i + 1) % k) for j in range(2) for i in range(k)]
    disc = b.add('pupil', P, F); body = b.blob('body', [((0, 0, 0), 1.5)]); each = quads.share([disc, body], 3000); between(each[disc], 60, 120, 'faces given to a pupil of 120')
    tiny = b.add('tiny pupil', [tuple(.02 * x for x in p) for p in P], F); between(quads.share([tiny, body], 3000)[tiny], 60, 120, 'faces given to a tiny pupil of 120')
    low = quads.remesh(disc, 60, quiet=True); near(min((p.co.length for p in low.data.vertices if p.co.length > .8), default=0), 1, .01, 'rim of the pupil'); expect(quads.fit(low, disc, quiet=True)['wrong'] == 0 and len(low.data.polygons) <= 60, 'the pupil was turned or is too heavy')


@case('remesh keeps a part made of loose pieces apart: a shield with eight nails keeps all eight')
def _():
    import quads
    bm = bmesh.new()
    for c, q in [((0, 0, 0), (.3, .3, .09))] + [((.24 * math.cos(math.tau * k / 8), .24 * math.sin(math.tau * k / 8), .075), (.02, .02, .02)) for k in range(8)]:
        s = b.blob('piece', [(c, q)], voxel=max(q) / 14); bm.from_mesh(s.data); bpy.data.objects.remove(s)
    me = bpy.data.meshes.new('shield'); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('shield', me); bpy.context.scene.collection.objects.link(o)
    low = quads.remesh(o, 600, quiet=True); r = quads.fit(low, o, quiet=True); expect(len(quads._pieces(low.data)) == 9 and not r['notes'], f'{len(quads._pieces(low.data))} pieces, {r["notes"]}'); expect(len(low.data.polygons) <= 600 and quads.quad_share(low.data) > .95, f'{len(low.data.polygons)} faces')
    expect(quads.share([o, b.box('lid', (1, 1, .1))], 800)[o] >= 9 * 24, 'nine pieces were given the faces of one')


@case('the hero quad rule looks past the tiny corners of rounded boxes, and still finds a mesh of triangles')
def _():
    def three(obj): bm = bmesh.new(); bm.from_mesh(obj.data); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(obj.data); bm.free(); return obj
    board = b.add('board', *grid(30, 1.0)); bead = three(ball('bead', .004)); [o.data.materials.append(mat()) for o in (board, bead)]; few = (bead.data, len(bead.data.polygons)); bm = bmesh.new(); bm.from_mesh(few[0]); bmesh.ops.delete(bm, geom=list(bm.faces)[100:], context='FACES'); bm.to_mesh(few[0]); bm.free()
    r = mesh_check.hero([board, bead], (100, 25000), quiet=True); expect(r['quads'] < .92 and not flagged(r['notes'], 'are quads'), f'{r["quads"]:.0%} quads: {r["notes"]}')
    big = three(b.add('big', *grid(8, 1.0))); big.data.materials.append(mat()); expect(flagged(mesh_check.hero([board, big], (100, 25000), quiet=True)['notes'], 'are quads'), 'a board of triangles went unnoticed')


@case('tufts grow real shape inside the budget: 4 quads a segment and an end, one closed skin, never back into what they grow on')
def _():
    from mathutils import Vector
    o = b.box('block', (1, 1, 1), round=0); n = len(o.data.polygons); t = b.tufts(o, .3, tip=.5, jitter=0, segments=1); top = lambda x: max((x.matrix_world @ v.co).z for v in x.data.vertices); up = lambda c, m: m.z > .5
    expect(len(t.data.polygons) == 5 * n and len(b.tufts(o, .3).data.polygons) == 9 * n, f'{len(t.data.polygons)} faces from {n}'); near(top(t), .8, 1e-5, 'the top of a tuft 0.3 long on a block 1 high')
    wide = lambda x: (lambda p: (max(p, key=lambda v: v.x) - min(p, key=lambda v: v.x)).x)([v.co for v in x.data.vertices if v.co.z > .799]); near(wide(t), .5, 1e-5, 'the end of a tuft with tip .5'); near(wide(b.tufts(o, .3, tip=.8, jitter=0, segments=1)), .8, 1e-5, 'the end of a tuft with tip .8')
    expect(wide(b.tufts(o, .3, tip=.8, jitter=0)) < .5, 'two segments do not round the end off')
    bare = b.tufts(o, .3, where=up, jitter=0, segments=1); expect(len(bare.data.polygons) == n + 4 and min(v.co.z for v in bare.data.vertices) > -.51, 'a face told to stay bare grew a tuft'); near(top(b.tufts(o, .3, where=lambda c, m: .5 * up(c, m), jitter=0)), .65, 1e-5, 'half a length by where=')
    near(top(b.tufts(o, .3, lean=(3, 0, -5), where=up, jitter=0, segments=1)), .5 + .3 * .25 / (9 + .0625) ** .5, 1e-4, 'a tuft pressed into the block has to lie flat on it'); near(top(b.tufts(o, .3, lean=(0, 0, -5), where=up, jitter=0)), .8, 1e-5, 'a tuft pressed straight down has no side to lie to: it stands')
    side = b.tufts(o, .3, lean=lambda c: (2, 0, 0), where=up, jitter=0, segments=1); end = [v.co for v in side.data.vertices if v.co.z > .55]; near(sum(v.x for v in end) / len(end), .3 * 2 / 5 ** .5, 1e-4, 'how far it leans over'); near(top(side), .5 + .3 / 5 ** .5, 1e-4, 'how high it then is')
    keep = lambda c, m: m.z < .5; one = {tuple(round(x, 5) for x in v.co) for v in b.tufts(o, .3, where=keep).data.vertices}; every = {tuple(round(x, 5) for x in v.co) for v in b.tufts(o, .3).data.vertices}; expect(one < every, 'one tuft less reshuffled the others')
    for bad in (dict(length=0), dict(length=-.1), dict(length=.1, segments=0), dict(length=.1, tip=0)):
        try: b.tufts(o, **bad); raise AssertionError(f'{bad} was accepted')
        except ValueError: pass


@case('tufts measure in the world, start from the shape the modifiers give, and carry slots, UVs, weights and rig along')
def _():
    import contextlib, math
    from mathutils import Vector
    o = b.box('slab', (1, 1, 1), round=0); o.scale = (10, 1, .1); o.rotation_euler = (0, 0, .5); o.location = (5, 0, 0); t = b.tufts(o, .3, jitter=0, segments=1); w = [t.matrix_world @ v.co for v in t.data.vertices]      # just moved, and Blender not told yet
    R = o.matrix_world.to_3x3().normalized().transposed(); q = [R @ (v - Vector((5, 0, 0))) for v in w]
    for axis, half in enumerate((5, .5, .05)): near(max(v[axis] for v in q), half + .3, 1e-4, f'the tuft along {"xyz"[axis]} of a scaled block')
    r = b.box('rounded', (1, 1, 1), round=.05); full = b.tufts(r, .1, jitter=0); plain = b.box('plain', (1, 1, 1), round=0); expect(len(full.data.polygons) > 3 * len(b.tufts(plain, .1).data.polygons), 'the bevel was left out'); expect(len(r.modifiers) > 0, 'the modifiers of the source were touched')
    o = b.box('two', (1, 1, 1), round=0); red, blue = bpy.data.materials.new('red'), bpy.data.materials.new('blue'); o.data.materials.clear(); o.data.materials.append(red); o.data.materials.append(None); o.material_slots[1].link = 'OBJECT'; o.material_slots[1].material = blue
    for f in o.data.polygons: f.material_index = int(f.normal.z > .5)
    g = o.vertex_groups.new(name='top'); g.add([v.index for v in o.data.vertices if v.co.z > 0], .7, 'REPLACE'); uv = o.data.uv_layers.new(name='map') if not o.data.uv_layers else o.data.uv_layers[0]
    for l in o.data.loops: v = o.data.vertices[l.vertex_index].co; uv.data[l.index].uv = (v.x + .5, v.y + .5)
    rig = bpy.data.objects.new('rig', bpy.data.armatures.new('rig')); bpy.context.scene.collection.objects.link(rig); o.modifiers.new('rig', 'ARMATURE').object = rig; o.parent = rig
    t = b.tufts(o, .3, jitter=0); expect([s.material for s in t.material_slots] == [red, blue], f'slots {[s.material and s.material.name for s in t.material_slots]}')
    expect(all((f.center.z > .5) == (f.material_index == 1) for f in t.data.polygons), 'faces changed their slot'); expect(all(abs(sum(g.weight for g in v.groups) - .7 * (v.co.z > 0)) < 1e-6 for v in t.data.vertices if abs(v.co.z) > .45), 'weights were lost')
    expect(any(m.type == 'ARMATURE' and m.object == rig for m in t.modifiers) and t.parent == rig, 'the rig was lost'); d = t.data.uv_layers[uv.name].data; cap = [f for f in t.data.polygons if f.center.z > .79]
    expect(len(cap) == 1 and all((d[l].uv - Vector((.5, .5))).length < .5 and abs(d[l].uv.x - .5 - t.data.vertices[t.data.loops[l].vertex_index].co.x) < 1e-5 for l in cap[0].loop_indices), 'the UVs do not follow the tuft')
    only = b.tufts(o, .3, material=blue); expect([s.material for s in only.material_slots] == [blue] and {f.material_index for f in only.data.polygons} == {0}, 'material= does not cover everything')
    o.scale = (1, 1, 0)
    try: b.tufts(o, .1); raise AssertionError('an object scaled to nothing was accepted')
    except ValueError: pass


@case('tufts: seed and jitter are heard, clear= leaves none that cross, a pose and a colour are treated as they should, and nothing stays behind')
def _():
    import math
    from mathutils import Vector
    o = b.box('block', (1, 1, 1), round=0); pts = lambda x: [tuple(round(c, 5) for c in v.co) for v in x.data.vertices]
    expect(pts(b.tufts(o, .3, seed=1)) != pts(b.tufts(o, .3, seed=2)) and pts(b.tufts(o, .3, seed=1)) == pts(b.tufts(o, .3, seed=1)), 'seed=')
    up = lambda c, m: m.z > .5; tops = [sum((v.co for v in x.data.vertices if v.co.z > .52), Vector()) / 4 for x in (b.tufts(o, .3, where=up, segments=1, jitter=.9, seed=s) for s in range(4))]; expect(max(math.hypot(t.x, t.y) for t in tops) > .01, 'jitter= turns no tuft')
    # leaning tufts on a plain ball cross; clear= takes some out, along both diagonals, and leaves the rest where they were
    import random; R = random.Random(2); V = [(0, 0, 1)] + [((r := R.uniform(.96, 1.04)) * math.sin(a) * math.cos(t), r * math.sin(a) * math.sin(t), r * math.cos(a)) for a in (math.pi * i / 16 for i in range(1, 16)) for t in (math.pi * j / 12 for j in range(24))] + [(0, 0, -1)]
    at = lambda i, j: 1 + 24 * i + j % 24; ball = b.add('ball', V, [(0, at(0, j), at(0, j + 1)) for j in range(24)] + [(at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)) for i in range(14) for j in range(24)] + [(at(14, j + 1), at(14, j), 361) for j in range(24)])
    # an uneven one: on a round ball the tufts only touch, and whether that is told hangs on the rounding; and the sphere operator numbers its points anew in every run
    X = lambda x: len(b._crossing([v.co for v in x.data.vertices], [tuple(q.vertices) for q in x.data.polygons])); wild, tidy = b.tufts(ball, .2, lean=(0, 0, -2)), b.tufts(ball, .2, lean=(0, 0, -2), clear=True)
    expect(X(wild) > 0 and X(tidy) == 0, f'{X(wild)} faces cross without clear=, {X(tidy)} with it'); expect(set(pts(tidy)) < set(pts(wild)) and len(tidy.data.polygons) > .8 * len(wild.data.polygons), 'clear= moved or lost the sound ones')
    ball.data.flip_normals(); k = dict(where=lambda c, m: float(abs(c.z) < .8), tip=.8, jitter=.4, segments=1); wild, tidy = b.tufts(ball, .2, **k), b.tufts(ball, .2, clear=True, **k)      # inside a hollow they all lean into each other
    expect(X(wild) > 500 and X(tidy) == 0, f'in a hollow {X(wild)} faces cross without clear=, {X(tidy)} with it'); expect(len(tidy.data.polygons) > .4 * len(wild.data.polygons), 'clear= took out more than one of two neighbours')
    r = mesh_check.self_hits(tidy, quiet=True); expect(not r['inside'] and not r['other'], f'seen without b._crossing: {r["inside"]} triangles cross as drawn and {r["other"]} cut another way after clear=')
    import contextlib, io
    prism = b.add('wrung', [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, .2, .5), (1, 0, -.5), (1, 1, .5), (0, 1, .5)], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    for o_, said in ((prism, True), (o, False)):
        with contextlib.redirect_stdout(io.StringIO()) as log: b.tufts(o_, .3, where=lambda c, m: 0, clear=True)
        expect(('skin itself' in log.getvalue()) == said, f'a skin that passes through itself: {log.getvalue()!r}')
    # a posed rig: tufts grow on the shape at rest, and its switch is as it was
    r = b.tube('limb', [(0, 0, 0), (0, 0, .5), (0, 0, 1)], [.1] * 3, segments=8, steps=1); arm = bpy.data.armatures.new('rig'); rig = bpy.data.objects.new('rig', arm); bpy.context.scene.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT'); e = arm.edit_bones.new('bone'); e.head, e.tail = (0, 0, 0), (0, 0, 1); bpy.ops.object.mode_set(mode='OBJECT'); g = r.vertex_groups.new(name='bone'); g.add(range(len(r.data.vertices)), 1, 'REPLACE')
    r.modifiers.new('rig', 'ARMATURE').object = rig; rig.pose.bones['bone'].location = (3, 0, 0); r.parent, r.parent_type, r.parent_bone = rig, 'BONE', 'bone'; bpy.context.view_layer.update()
    t = b.tufts(r, .05); expect(max(abs(v.co.x) for v in t.data.vertices) < .3, 'the pose went into the shape'); expect(all(m.show_viewport for x in (r, t) for m in x.modifiers if m.type == 'ARMATURE'), 'the switch of the rig was left off'); expect((t.parent, t.parent_type, t.parent_bone) == (rig, 'BONE', 'bone'), 'the parent bone was lost')
    # colour attributes, on points and on corners
    a, c = o.data.color_attributes.new('dots', 'FLOAT_COLOR', 'POINT'), o.data.color_attributes.new('sides', 'BYTE_COLOR', 'CORNER')
    for v in o.data.vertices: a.data[v.index].color = (float(v.co.z > 0), 0, 0, 1)
    for f in o.data.polygons:
        for l in f.loop_indices: c.data[l].color = (0, float(f.normal.z > .5), 0, 1)
    t = b.tufts(o, .3, jitter=0).data; expect({x.name: x.domain for x in t.color_attributes} == {'dots': 'POINT', 'sides': 'CORNER'}, 'colour attributes were lost')
    expect(all(abs(t.color_attributes['dots'].data[v.index].color[0] - (v.co.z > 0)) < .01 for v in t.vertices if abs(v.co.z) > .45) and all(abs(t.color_attributes['sides'].data[l].color[1] - (f.center.z > .5)) < .01 for f in t.polygons for l in f.loop_indices), 'colours landed elsewhere')
    # an object that is in no scene yet, and a where= that fails
    loose = bpy.data.objects.new('loose', o.data); loose.location = (3, 0, 0); t = b.tufts(loose, .3, jitter=0); near(max((t.matrix_world @ v.co).x for v in t.data.vertices), 3.8, 1e-4, 'the place of an object outside the scene'); expect(not loose.users_scene, 'it was put into the scene')
    n = len(bpy.data.meshes), len(bpy.data.objects)
    for bad in (dict(where=lambda c, m: 1 / 0), dict(where=lambda c, m: None), dict(jitter=1), dict(jitter=-.1)):
        try: b.tufts(o, .3, **bad); raise AssertionError(f'{bad} was accepted')
        except (ValueError, ZeroDivisionError): pass
    expect((len(bpy.data.meshes), len(bpy.data.objects)) == n, 'a failed call left something in the file')


@case('pompom: inside its radius, of even tufts that never cross however many; round_tufts rounds the strands and a bake still finds them')
def _():
    p = b.pompom('bobble', .5, count=600, at=(0, 0, 2), seed=1, segments=2); ps = p.data.polygons; r = [v.co.length for v in p.data.vertices]
    expect(len(ps) == 5400 and all(f.loop_total == 4 for f in ps), f'{len(ps)} faces'); near(p.location.z, 2, 1e-6, 'its place'); expect(.47 < max(r) < .502 and min(r) > .2, f'radius {min(r):.2f} to {max(r):.3f}'); expect(not flagged(mesh_check.check([p], quiet=True)[0][0][2], 'open'), 'it is not closed')
    for n in (600, 1500, 3000): hits = mesh_check.self_hits(b.pompom('many', .5, count=n, seed=1), quiet=True)['inside']; expect(not hits, f'{hits} faces of {n} tufts pass through each other')
    even = b.pompom('even', .5, count=600, jitter=0, segments=1); caps = [f.area for f in even.data.polygons if f.index % 5 == 4]; expect(max(caps) < 2 * min(caps), f'the largest tuft is {max(caps) / min(caps):.1f} times as wide as the smallest')
    expect(not [x.name for x in (*bpy.data.objects, *bpy.data.meshes) if 'core' in x.name], 'the ball it grew on is still in the file'); expect([v.co[:] for v in p.data.vertices] != [v.co[:] for v in b.pompom('other', .5, count=600, seed=2).data.vertices], 'seed=')
    root = lambda s: {tuple(round(c, 5) for c in v.co) for v, l in zip(s.data.vertices, s.data.attributes['tuft ring'].data) if l.value == 0}; expect(root(p) != root(b.pompom('other', .5, count=600, seed=2)), 'every seed stands on the same ball')
    # the same all round: a ball made from a cube has corners where fewer tufts meet, and rows that show as a cross
    ways = [f.center.normalized() for f in even.data.polygons if f.index % 5 == 4]; from mathutils import Vector; ends = [sum(w.dot(Vector(a)) > .9 for w in ways) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (.577, .577, .577), (-.577, .577, -.577), (.707, .707, 0))]; expect(max(ends) < 1.35 * min(ends), f'tufts in cones of one size: {ends}')
    wild = b.pompom('wild', .5, count=600, jitter=.9, tip=1.7, seed=1); hits = mesh_check.self_hits(wild, quiet=True)['inside']; expect(not hits, f'{hits} faces of very uneven tufts cross')
    flare = b.pompom('flare', .5, count=600, segments=2, tip=5.0, seed=1); hits = len(mesh_check.crossing(flare.data)); expect(not hits, f'{hits} faces of widely flaring tufts cross'); hits = len(mesh_check.crossing(b.round_tufts(flare).data)); expect(not hits, f'{hits} faces of their round copy cross')
    expect(not flagged(mesh_check.hero([p], least=1, quiet=True)['notes'], 'razor-sharp'), 'the hero check blames the light mesh for the edges of its tufts')
    fine = b.round_tufts(p); hits = mesh_check.self_hits(fine, quiet=True)['inside']; expect(not hits, f'{hits} faces of the round strands cross')
    def facts(o):                                           # metres of edge that turn by more than 50 degrees, and the volume
        import bmesh
        bm = bmesh.new(); bm.from_mesh(o.data); r_ = sum(e.calc_length() for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > .87), bm.calc_volume(); bm.free(); return r_
    (sharp, full), (left, kept) = facts(p), facts(fine); expect(left < .5 * sharp, f'{sharp:.1f} m of sharp edge in the light mesh, {left:.1f} m left on the round strands'); expect(.90 < kept / full < 1.1, f'the round strands fill {kept / full:.2f} of the light mesh: a bake misses thinner ones')
    expect(max(v.co.length for v in fine.data.vertices) > .97 * max(r), 'the round strands are shorter: a bake misses their ends')
    from mathutils import Matrix
    for move in (Matrix.Scale(.01, 4), Matrix.Scale(30, 4), Matrix.Rotation(3, 4, 'X')):                    # as applying a transform does: nothing that was measured before may be used after
        q = p.copy(); q.data = p.data.copy(); bpy.context.scene.collection.objects.link(q); q.data.transform(move); got = facts(b.round_tufts(q))[1] / facts(q)[1]; near(got, kept / full, .003, 'what the round strands fill after a transform was applied')
    for n in (1, 3, 5): hits = mesh_check.self_hits(b.round_tufts(b.pompom('deep', .5, count=300, segments=n)), quiet=True)['inside']; expect(not hits, f'{hits} faces cross in the round copy of {n} segments')
    wide = b.pompom('wide', .5, count=600, fill=.8, jitter=.9, seed=1); hits = mesh_check.self_hits(wide, quiet=True)['inside']; expect(not hits, f'{hits} faces of strands that fill everything cross')
    sheet = b.add('sheet', *grid(12, 1.0))
    hits = mesh_check.self_hits(b.tufts(sheet, .6, tip=.15, jitter=.5, segments=1, seed=1), quiet=True)['inside']; expect(hits < 120, f'{hits} faces of long thin tufts cross: narrow ones have to turn less')
    flared = b.round_tufts(b.tufts(b.add('small', *grid(8, 1.0)), .2, tip=.9, jitter=0, segments=2), swell=.6); hits = mesh_check.self_hits(flared, quiet=True)['inside']; expect(not hits, f'{hits} faces cross: a strand of two segments was swelled wider than its root')
    p.modifiers.new('left over', 'SUBSURF'); q = b.round_tufts(p); expect(not q.modifiers and len(q.data.polygons) == len(fine.data.polygons), 'modifiers of the light mesh went into the round copy')
    for bad in (dict(radius=.5, jitter=1), dict(radius=-1), dict(radius=.5, length=.6), dict(radius=.5, count=1)):
        try: b.pompom('bad', **bad); raise AssertionError(f'{bad} was accepted')
        except ValueError: pass
    try: b.round_tufts(b.box('no tufts', (1, 1, 1))); raise AssertionError('a box was rounded as if it had tufts')
    except ValueError: pass


@case('pompom: cut yarn, every strand ending on one round outline and the ends filling it; tufts can be cut by trim= and stray= breaks up their rows')
def _():
    from mathutils import Vector
    def ends(o): d = o.data; return [v.co for v, l in zip(d.vertices, d.attributes['tuft ring'].data) if l.value == max(x.value for x in d.attributes['tuft ring'].data)]
    def filled(o, radius):                                  # the share of rays from the middle that end on a strand end near the outline
        from mathutils.bvhtree import BVHTree
        t = BVHTree.FromPolygons([v.co for v in o.data.vertices], [q.vertices for q in o.data.polygons]); hit = []
        for i in range(1500):
            z = 1 - (2 * i + 1) / 1500; a = i * 2.399963; d = Vector(((1 - z * z) ** .5 * math.cos(a), (1 - z * z) ** .5 * math.sin(a), z))
            c, n, _, dist = t.ray_cast(d * radius * 2, -d); hit.append(c is not None and c.length > .93 * radius)
        return sum(hit) / len(hit)
    for radius in (.09, .5, 40.0):                          # any size
        p = b.pompom('yarn', radius, count=600, seed=1); r = [v.length for v in ends(p)]; expect(.93 * radius < min(r) and max(r) < 1.001 * radius, f'ends at {min(r) / radius:.2f} to {max(r) / radius:.2f} of the radius'); near(filled(p, radius), .25, .08, 'how much of the outline the ends fill, with gaps between them'); expect(len(ends(p)) == 4 * 600, f'{len(ends(p)) // 4} of 600 strands')
        expect(max(r) - min(r) > .01 * radius, 'cut by a machine: no strand is shorter than another'); hits = mesh_check.self_hits(p, quiet=True)['inside']; expect(not hits, f'{hits} faces cross')
        q = b.round_tufts(p); far = max(v.co.length for v in q.data.vertices); expect(.97 * radius < far < 1.05 * radius, f'the round copy reaches {far / radius:.2f} of the radius')
        def volume(x):
            import bmesh
            bm = bmesh.new(); bm.from_mesh(x.data); v = bm.calc_volume(); bm.free(); return v
        kept = volume(q) / volume(p); expect(.92 < kept < 1.15, f'the round strands of cut yarn fill {kept:.2f} of the light mesh: a bake misses thinner ones')
    near(filled(b.pompom('full', .5, count=600, seed=1, fill=.8), .5), .64, .12, 'how much fill=.8 covers')
    def width(**k): o = b.pompom('w', .5, count=600, seed=1, **k); f = [q.area for q in o.data.polygons if q.index % 5 == 4]; return sum(f) / len(f)
    expect(width(tip=1.5) > 3 * width(tip=.5), 'tip= sets the end of a strand of one segment')
    def spread(**k): r = [v.length for v in ends(b.pompom('u', .5, count=600, seed=1, **k))]; return (max(r) - min(r)) / .5
    expect(spread(jitter=0) < 1e-4 < .02 < spread() and spread(jitter=.6) > 1.8 * spread(), f'unevenness: {spread(jitter=0):.3f}, {spread():.3f}, {spread(jitter=.6):.3f} of the radius at a jitter of 0, .2 and .6')
    def by_way(seed): return [(v.normalized(), v.length) for v in ends(b.pompom('s', .5, count=600, seed=seed))][::4]
    A, B = by_way(1), by_way(2); x = [r for _, r in A]; y = [max(B, key=lambda q: q[0].dot(d))[1] for d, _ in A]; mx, my = sum(x) / len(x), sum(y) / len(y)
    alike = sum((i - mx) * (j - my) for i, j in zip(x, y)) / (sum((i - mx) ** 2 for i in x) * sum((j - my) ** 2 for j in y)) ** .5; expect(abs(alike) < .4, f'two seeds are cut alike: {alike:.2f}')
    for L in (.05, .45):                                     # short and long strands: every one is there, and the light mesh does not cross itself
        q = b.pompom('len', .5, count=600, length=L, seed=1, fill=.8); expect(len(ends(q)) == 4 * 600, f'{len(ends(q)) // 4} of 600 strands at a length of {L}'); expect(not mesh_check.self_hits(q, quiet=True)['inside'], f'strands of {L} cross')
    for bad in (dict(fill=0), dict(fill=.9), dict(fill=1.0), dict(length=.04), dict(length=.005)):
        try: b.pompom('bad', .5, **bad); raise AssertionError(f'{bad} was accepted')
        except ValueError: pass
    # trim: handed the root of each side, and the side runs straight to the cut
    o = b.box('block', (1, 1, 1), round=0); corners = [v.co.copy() for v in o.data.vertices]; seen = []
    def flat(v, root): seen.append(min((root - c).length for c in corners)); return Vector((v.x, v.y, min(v.z, .6)))
    cut = b.tufts(o, .3, jitter=.4, segments=1, trim=flat); near(max(v.co.z for v in cut.data.vertices), .6, 1e-6, 'trim= cuts the ends off'); expect(min(v.co.z for v in cut.data.vertices) < -.75, 'an end that trim= does not reach was moved'); expect(max(seen) < 1e-5, 'trim= was not handed the root')
    two = b.tufts(o, .3, jitter=0, segments=3, trim=lambda v, root: root.lerp(v, .3)); d = two.data; lv = [x.value for x in d.attributes['tuft ring'].data]
    top = [q for q in d.polygons if all(abs(d.vertices[i].co.z - d.vertices[q.vertices[0]].co.z) < 1e-6 and lv[i] == 3 for i in q.vertices)]; expect(top, 'no ends')
    up = lambda n: sorted(v.co.z for v, l in zip(d.vertices, lv) if l == n and v.co.z > .5); expect(max(up(1)) < min(up(2)) + 1e-6 and max(up(2)) < min(up(3)) + 1e-6, f'a ring lies beyond the one after it: {max(up(1)):.3f}, {min(up(2)):.3f} to {max(up(2)):.3f}, {min(up(3)):.3f}')
    for got in (None, Vector((0, 0)), Vector((float('nan'), 0, 0)), 'root'):
        try: b.tufts(o, .3, trim=lambda v, root: root if got == 'root' else got); raise AssertionError(f'trim= giving {got} was accepted')
        except ValueError: pass
    for bad in (dict(stray=1.5), dict(stray=-.1)):
        try: b.tufts(o, .3, **bad); raise AssertionError(f'{bad} was accepted')
        except ValueError: pass
    # stray: on a sheet whose cells are twice as long as wide
    g = b.add('sheet', *grid(12, 1.0))
    for v in g.data.vertices: v.co.x *= 2
    roots = lambda t: [v.co.copy() for v, l in zip(t.data.vertices, t.data.attributes['tuft ring'].data) if l.value == 0]; edge = 1.0 / 12
    flat_ = roots(b.tufts(g, .05, segments=1))
    rim = [i for i, a in enumerate(flat_) if abs(abs(a.x) - 1) < 1e-6 or abs(abs(a.y) - .5) < 1e-6]
    for much in (.25, 1.0):
        moved = roots(b.tufts(g, .05, segments=1, stray=much, seed=3)); d = [(a - c).length for a, c in zip(flat_, moved)]
        expect(max(d) <= much * edge / 3 + 1e-6 and sum(d) / len(d) > much * edge / 12, f'stray={much}: roots moved by up to {max(d) / edge:.2f} of the shorter edge, {sum(d) / len(d) / edge:.2f} on average')
    expect(max(abs(v.z) for v in moved) < 1e-6, 'a root left the skin'); expect(rim and all((moved[i] - flat_[i]).length < 1e-6 for i in rim), 'a point of the rim of an open sheet moved'); expect(moved == roots(b.tufts(g, .05, segments=1, stray=1.0, seed=3)) and moved != roots(b.tufts(g, .05, segments=1, stray=1.0, seed=4)), 'seed=')
    expect(flat_ == roots(b.tufts(g, .05, segments=1, seed=3)) and [v.co.copy() for v in g.data.vertices] != moved, 'the object it grew on was moved')
    half = roots(b.tufts(g, .05, segments=1, stray=1.0, seed=3, where=lambda c, n: 1 if c.x > 0 else 0)); expect(all((a - c).length < 1e-6 for a, c in zip(flat_, half) if a.x < -1e-6) and any((a - c).length > .01 for a, c in zip(flat_, half) if a.x > .1), 'stray moved points that only bare faces touch, or none')
    cube = b.box('cube', (2, 2, 2), round=0); b.subdivide(cube, 3, 3); cube.modifiers[-1].subdivision_type = 'SIMPLE'; b.bake(cube)
    on = roots(b.tufts(cube, .05, segments=1, stray=1.0, seed=2)); off = max(abs(max(abs(v.x), abs(v.y), abs(v.z)) - 1) for v in on); expect(off < 1e-5, f'a root left the cube by {off:.3f}')
    edges_ = [v.co.copy() for v in cube.data.vertices if sum(abs(abs(c) - 1) < 1e-6 for c in v.co) >= 2]; expect(all(min((v - e).length for v in on) < 1e-6 for e in edges_), 'a point of a sharp edge moved')
    from mathutils.bvhtree import BVHTree
    bm_ = b.add('dome', [(x - .5, y - .5, .6 * (1 - ((x - .5) ** 2 + (y - .5) ** 2) * 2)) for y in [i / 10 for i in range(11)] for x in [j / 10 for j in range(11)]], [(i * 11 + j, i * 11 + j + 1, (i + 1) * 11 + j + 1, (i + 1) * 11 + j) for i in range(10) for j in range(10)])
    surface = BVHTree.FromPolygons([v.co.copy() for v in bm_.data.vertices], [q.vertices[:] for q in bm_.data.polygons]); off = max(surface.find_nearest(v)[3] for v in roots(b.tufts(bm_, .05, segments=1, stray=1.0, seed=2))); expect(off < 1e-5, f'a root left a curved skin by {off:.4f}')
    # a strand of two segments that widens is not swelled beyond its root's share
    tall = b.tufts(b.add('tiles', *grid(4, 1.0)), .3, tip=1.6, jitter=0, segments=2)
    def volume_of(x):
        import bmesh
        bm = bmesh.new(); bm.from_mesh(x.data); v = bm.calc_volume(); bm.free(); return v
    ratio = volume_of(b.round_tufts(tall, swell=.6)) / volume_of(b.round_tufts(tall, swell=0)); expect(ratio < 1.4, f'strands of two segments that widen were swelled {ratio:.2f} times')


@case('tufts: stray= keeps every root on its own side of a thin wall, whatever the units, and says when sharp edges hold the points; senseless values are refused')
def _():
    import contextlib, io, bmesh
    from mathutils import Vector
    def said(call):
        with contextlib.redirect_stdout(io.StringIO()) as log: got = call()
        return got, log.getvalue()
    def roots(t): return [t.matrix_world @ v.co for v, l in zip(t.data.vertices, t.data.attributes['tuft ring'].data) if l.value == 0]
    def moved(o, **k): a = roots(b.tufts(o, .05, segments=1, **k)); z = roots(b.tufts(o, .05, segments=1)); return [p - q for p, q in zip(a, z)]
    # a thin curved wall: the nearest place of the whole mesh is often the other side of it
    for n in (16, 24, 32):
        for wall in (.0005, .001, .002):
            o = b.add('cuff', [(.1 * math.cos(2 * math.pi * i / n), .1 * math.sin(2 * math.pi * i / n), .1 * j / 8) for j in range(9) for i in range(n)], [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(8) for i in range(n)])
            b.solidify(o, wall, 0); b.bake(o)
            for clear in (False, True):
                t, _ = said(lambda: b.tufts(o, .012, tip=.2, segments=1, stray=1, clear=clear)); hits = len(mesh_check.crossing(t.data)); expect(not hits, f'{hits} faces cross: a cuff of {n} segments with a wall of {wall * 1000} mm, clear={clear}')
            if n == 24 and wall == .001: many = sum((p_ - q).length > 1e-5 for p_, q in zip(roots(said(lambda: b.tufts(o, .012, tip=.2, segments=1, stray=1))[0]), roots(b.tufts(o, .012, tip=.2, segments=1)))); expect(many > 200, f'only {many} roots of a cuff with a wall of 1 mm strayed: they were sent to the other side and had to be put back')
            if n > 16 and wall == .001:                       # each root stays in the band of its own wall: no further in than its facets are deep, never further out
                t, _ = said(lambda: b.tufts(o, .012, tip=.2, segments=1, stray=1)); radius = lambda q: math.hypot(q.x, q.y)
                off = sum(not radius(q) * math.cos(math.pi / n) - 1e-5 <= radius(p_) <= radius(q) / math.cos(math.pi / n) + 1e-5 for p_, q in zip(roots(t), roots(b.tufts(o, .012, tip=.2, segments=1)))); expect(not off, f'{off} roots went through to the other side of a wall of 1 mm, {n} segments')
            if n == 32 and wall == .002: expect(sum((p - q).length > 1e-4 for p, q in zip(roots(t), roots(said(lambda: b.tufts(o, .012, tip=.2, segments=1, clear=True))[0]))) > 100, 'nothing strayed on a sound cuff')
    # the units of the object do not matter
    mm = b.add('millimetres', *grid(12, 1000.0)); mm.scale = (.001,) * 3
    less, more = (sum(v.length for v in moved(mm, stray=k, seed=3)) for k in (.25, 1.0)); expect(.18 < less / more < .34, f'stray=.25 moves a sheet in millimetres by {less / more:.2f} of what stray=1 does')
    sheet = b.add('sheet', *grid(12, 1.0)); d = moved(sheet, stray=1.0, seed=3); expect(max(abs(v.y) for v in d) > .01 and max(abs(v.x) for v in d) > .01, 'roots stray along one axis only')
    sheet.location.x = 10; d = moved(sheet, stray=1.0, seed=3, where=lambda c, n: 1 if c.x > 10 else 0); at = roots(b.tufts(sheet, .05, segments=1))
    expect(any(v.length > .01 for v, a in zip(d, at) if a.x > 10.1), 'stray handed where= a place in the object, not in the world')
    fold = b.add('fold', [(x, y, max(0, x)) for x, y, z in grid(12, 1.0)[0]], grid(12, 1.0)[1]); d = moved(fold, stray=1.0, seed=3); at = roots(b.tufts(fold, .05, segments=1))
    expect(all(v.length < 1e-6 for v, a in zip(d, at) if abs(a.x) < 1e-6) and any(v.length > .01 for v in d), 'a point of a fold of 45 degrees moved')
    me = bpy.data.meshes.new('wire'); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=1); bm.to_mesh(me); bm.free()
    ball = bpy.data.objects.new('coarse', me); bpy.context.scene.collection.objects.link(ball); _, log = said(lambda: b.tufts(ball, .1, segments=1, stray=1)); expect('stayed' in log, f'points held by sharp edges were not counted: {log!r}')
    wire = bpy.data.objects.new('wire only', bpy.data.meshes.new('wire only')); wire.data.from_pydata([(0, 0, 0), (1, 0, 0)], [(0, 1)], []); bpy.context.scene.collection.objects.link(wire); said(lambda: b.tufts(wire, .1, stray=1))
    o = b.box('block', (1, 1, 1), round=0); nan = float('nan')
    for bad in (dict(trim=lambda end, root: root - (end - root)), dict(length=float('inf')), dict(tip=float('inf')), dict(segments=1.5), dict(lean=(nan, 0, 0)), dict(where=lambda c, n: nan)):
        try: b.tufts(o, **{'length': .3, **bad}); raise AssertionError(f'{bad} was accepted')
        except ValueError: pass


@case('pompom: what it is cut to, strand by strand, its ends and roots; and the values that say nothing are refused')
def _():
    def ring(o, n): return [v.co for v, l in zip(o.data.vertices, o.data.attributes['tuft ring'].data) if l.value == n]
    def ends(o): return ring(o, max(x.value for x in o.data.attributes['tuft ring'].data))
    def pom(**k): return b.pompom('p', .5, count=600, seed=1, **k)
    p = pom(); near(max(v.length for v in ring(p, 0)) / .5, .45, .005, 'where the strands of the default length begin, as a share of the radius')
    r = [v.length for v in ends(pom(length=.05))]; expect((max(r) - min(r)) / .5 < .012, f'short strands are cut as unevenly as long ones: {(max(r) - min(r)) / .5:.3f} of the radius')
    def short(**k): r = [.5 - v.length for v in ends(pom(length=.45, **k))]; return sum(r) / len(r)
    ratio = short(jitter=.99) / short(jitter=.8); expect(.9 < ratio < 1.1, f'the unevenness of the cut has no cap: {ratio:.2f} times as much at a jitter of .99 as at .8')
    e = ends(p); strand = [(sum((v for v in e[i:i + 4]), start=e[i] * 0) / 4) for i in range(0, len(e), 4)]; mean = sum(v.length for v in strand) / len(strand)
    pairs = [(v.length - mean, min((w for w in strand if w is not v), key=lambda w: (w.normalized() - v.normalized()).length).length - mean) for v in strand]
    alike = sum(i * j for i, j in pairs) / sum(i * i for i, _ in pairs); expect(alike < .6, f'neighbouring strands are cut alike ({alike:.2f}): waves, not scissors')
    expect([v[:] for v in ring(pom(jitter=0), 0)] != [v[:] for v in ring(pom(jitter=.5), 0)], 'jitter= does not move the roots')
    red = bpy.data.materials.new('red wool'); expect([x.material for x in pom(material=red).material_slots] == [red], 'material= was lost')
    def caps(**k): o = pom(segments=2, **k); f = [q.area for q in o.data.polygons if q.index % 9 == 8]; return sum(f) / len(f)
    near(caps() / caps(tip=.75), 1, 1e-6, 'the ends of two segments, against tip=.75'); expect(caps() > 3 * caps(tip=.3), 'tip= says nothing with two segments')
    for bad in (dict(length=.5), dict(length=.6), dict(fill=.05), dict(fill=.5, tip=.5), dict(fill=.5, segments=2), dict(tip=1.9)):
        try: b.pompom('bad', .5, **bad); raise AssertionError(f'{bad} was accepted')
        except ValueError as e_: expect('pompom' in str(e_) or 'fill' in str(e_) or 'tip' in str(e_), f'{bad}: {e_}')
    for L, jitter in ((.15, .2), (.275, .6), (.45, .6)):       # as wide an end as is let through: the round copy is still sound
        q = b.round_tufts(pom(length=L, jitter=jitter, tip=.8 * .5 / (.5 - L) - 1e-6)); hits = len(mesh_check.crossing(q.data)); expect(not hits, f'{hits} faces of the round copy cross at the widest tip, length {L}')
    from mathutils import Vector
    d = b.tufts(b.box('block', (1, 1, 1), round=0), .3, jitter=0, segments=3, trim=lambda v, root: root.lerp(v, .6)).data; lv = [x.value for x in d.attributes['tuft ring'].data]
    below = {max(e.vertices, key=lambda i: lv[i]): min(e.vertices, key=lambda i: lv[i]) for e in d.edges if abs(lv[e.vertices[0]] - lv[e.vertices[1]]) == 1}
    for i, n in enumerate(lv):
        if n != 3: continue
        one = below[below[i]]; foot = below[one]; near((d.vertices[one].co - d.vertices[foot].co).length / (d.vertices[i].co - d.vertices[foot].co).length, .43, 1e-4, 'where the first ring of a cut strand of three segments lies')
    flared = b.tufts(b.add('tiles', *grid(4, 1.0)), .3, tip=1.6, jitter=0, segments=1)
    def volume(x): bm = __import__('bmesh').new(); bm.from_mesh(x.data); v = bm.calc_volume(); bm.free(); return v
    ratio = volume(b.round_tufts(flared, swell=.6)) / volume(b.round_tufts(flared, swell=0)); expect(1.5 < ratio < 2.6, f'widening strands of one segment were swelled {ratio:.2f} times')


@case('remesh of a thing with strands or ribs all over takes seconds, and lays its quads on the form under them')
def _():
    import quads, time
    from mathutils import Vector
    from mathutils.kdtree import KDTree
    o = ball('pompom', 1.0, detail=6); P = [Vector(v.co) for v in ball('ends', 1.0, detail=4).data.vertices]
    k = KDTree(len(P)); [k.insert(p, i) for i, p in enumerate(P)]; k.balance()
    for v in o.data.vertices: v.co = v.co.normalized() * (1 + .22 * max(0, 1 - k.find(v.co.normalized())[2] / .05))
    expect(quads._hard_lines(o.data, 600) > .5, 'the strands were not counted as hard lines'); smooth = ball('smooth', 1.0, detail=5); expect(not quads._calmed(smooth.data, 600) and quads._hard_lines(smooth.data, 600) == 0, 'a smooth ball was taken for a rough one')
    t = time.time(); low = quads.remesh(o, 600, quiet=True); t = time.time() - t; r = [v.co.length for v in low.data.vertices]; expect(quads.quad_share(low.data) == 1 and max(r) - min(r) < .12, f'the light mesh follows the strands: radius {min(r):.2f} to {max(r):.2f}'); expect(t < 40, f'it took {t:.0f} s')
    r = quads.fit(low, o, quiet=True); expect(r['reach'] > .1 and [n.severity for n in r['notes']] == ['note'] and flagged(r['notes'], 'finer than its quads'), f'{r}')


# ------------------------------------------------------------------ first review of the hero upgrades: what passed and should not have
@case('fault: a small fin on a large block is found by the print check whatever its share of the surface')
def _():
    def block(w, h):
        a = b.box('block', (.05, .05, .05), round=0); f = b.box('fin', (w, .0003, h), round=0, at=(0, 0, .025 + h / 2 - .0005)); m = a.modifiers.new('u', 'BOOLEAN'); m.operation, m.object, m.solver = 'UNION', f, 'EXACT'; b.bake(a); bpy.data.objects.remove(f); return a
    for w, h in ((.010, .012), (.004, .006), (.003, .003)): n = [x for x in mesh_check.printable(block(w, h), quiet=True) if 'thinner' in x]; expect(n and n[0].severity == 'must fix', f'a fin of {w * 1000:g} by {h * 1000:g} mm: {n}')
    n = [x for x in mesh_check.printable(block(.0015, .002), quiet=True) if 'thinner' in x]; expect(n, 'the smallest fin went unnoticed')
    r = b.box('soft', (.05, .05, .05), round=.004); b.bake(r); expect(not flagged(mesh_check.printable(r, quiet=True), 'thinner') and not flagged(mesh_check.printable(ball('b', .03), quiet=True), 'thinner'), 'a rounded box or a ball was called thin')


@case('fault: a raw box is raw however finely it is cut, and the budget counts what is rendered')
def _():
    for cuts in (0, 9, 30):
        c = b.box('crate', (1, 1, 1), round=0)
        if cuts: bm = bmesh.new(); bm.from_mesh(c.data); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True); bm.to_mesh(c.data); bm.free()
        c.data.materials.append(mat()); expect(flagged(mesh_check.hero([c, *parts()], HERO, quiet=True)['notes'], 'razor-sharp', 'crate'), f'a raw box with {cuts} cuts went unnoticed')
    o = b.box('stone', (1, 1, 1), round=.1); s = o.modifiers.new('s', 'SUBSURF'); s.levels, s.render_levels = 0, 2; o.data.materials.append(mat()); seen = len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)
    n = mesh_check.hero([o], HERO, least=1, quiet=True)['faces']; expect(n > 12 * seen, f'{seen} faces in the viewport, counted {n}'); expect(s.levels == 0, 'the viewport level was left changed')
    s.render_levels = 6; o.data.update(); n = mesh_check.hero([o], (1, 200), least=1, quiet=True)['faces']; expect(n > 4 ** 6 * seen / 2, f'too heavy to build, and counted as {n}')


@case('fault: a chest and its lid joined in one object are not two parts, whatever materials they have; split gives them back')
def _():
    good = parts(); one = joined(*good); r = mesh_check.hero([one], HERO, quiet=True); expect(flagged(r['notes'], 'loose pieces are joined in 1 object'), f'{r["notes"]}')
    r = mesh_check.hero([one, *parts()], HERO, quiet=True); expect(flagged(r['notes'], 'of different materials'), f'a part of several stuffs beside sound ones: {r["notes"]}')
    child = bpy.data.objects.new('hook', None); bpy.context.scene.collection.objects.link(child); one.location = (1, 0, 0); bpy.context.view_layer.update(); child.parent = one; child.location = (0, 0, 5); bpy.context.view_layer.update(); at = child.matrix_world.copy()
    out_ = b.split(one); bpy.context.view_layer.update(); expect(len(out_) >= 3 and child.parent in out_ and (child.matrix_world.translation - at.translation).length < 1e-5, f'what hung on the object: {child.parent}, {child.matrix_world.translation}')


@case('fault: a part slanted by its parent is laid where it stands; a grid that crosses itself is pulled apart')
def _():
    import quads
    p = bpy.data.objects.new('stretched', None); bpy.context.scene.collection.objects.link(p); p.scale = (2, 1, .5); o = b.box('x', (.3, .2, .2), round=.04); b.subdivide(o, 2, 2); o.parent = p; o.rotation_euler = (.3, .5, .7); bpy.context.view_layer.update()
    low = quads.remesh(o, 300, quiet=True); r = quads.fit(low, o, quiet=True); tree = quads._tree(low.data); ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; size = max(low.dimensions)
    far = max(tree.find_nearest(low.matrix_world.inverted() @ (o.matrix_world @ v.co))[3] for v in ev.vertices) / size; expect(far < .03, f'the light mesh is {far:.1%} of the size away'); expect(r['lost'] < .03, f'{r}')
    k = b.box('fold', (1, 1, 1), round=0); b.subdivide(k, 4, 4); b.bake(k)
    whole = max(abs(x) for v in k.data.vertices for x in v.co)
    side = max((k.data.vertices[e.vertices[0]].co - k.data.vertices[e.vertices[1]].co).length for e in k.data.edges); mid = min(k.data.vertices, key=lambda v: (v.co - Vector((0, 0, .5))).length); dip = min(k.data.vertices, key=lambda v: (v.co - Vector((2 * side, 0, .5))).length); mid.co += Vector((2.4 * side, .3 * side, -.3 * side)); dip.co.z -= .8 * side
    n = len(mesh_check.crossing(k.data)); left = mesh_check.untangle(k.data); expect(n > 0 and left == 0 and mesh_check.self_hits(k, quiet=True)['inside'] == 0, f'{n} faces crossed, {left} still do'); expect(max(abs(x) for v in k.data.vertices for x in v.co) > .99 * whole, 'the whole box shrank')
    clean = b.box('clean', (1, 1, 1), round=.1); was = [v.co.copy() for v in clean.data.vertices]; mesh_check.untangle(clean.data); expect(all((v.co - w).length == 0 for v, w in zip(clean.data.vertices, was)), 'a sound mesh was moved')


@case('clean says which closed pieces it left facing inward')
def _():
    import intake
    o = joined(ball('shell', .05), ball('core', .02, inward=True)); _, rows = intake.clean([o], keep=False, quiet=True); expect(any('inward: a hollow' in n and 'solid core' in n for n in dict(rows)['shell']), f'{rows}')


@case('two hero assets in one scene are counted apart, each with its own budget')
def _():
    a, c = parts(), parts()
    for name, group in (('left', a), ('right', c)):
        for o in group: o['hero'] = 'pbr_ultra'; o['hero asset'] = name
    names = [r[0] for r in mesh_check.check([*a, *c], quiet=True)[0] if r[0].startswith('hero asset')]; expect(names == ['hero asset left', 'hero asset right'], f'{names}')


@case('a word of a name is a whole word')
def _():
    import finding
    for name, word, want in (('eye.L', 'eye', 1), ('LeftEye', 'eye', 1), ('eyes', 'eye', 1), ('eyebrow.L', 'eye', 0), ('clock', 'lock', 0), ('work surface', 'face', 0), ('Head.001', 'head', 1), ('headlight', 'head', 0), ('laptop', 'top', 0)): expect(finding.named(name, word) == bool(want), f'{word} in {name}')


@case('fault: a light mesh does not inherit points that lie on each other, faces without area, or a crooked cap')
def _():
    import quads
    o = b.box('strap', (1, .4, .2), round=0); b.subdivide(o, 3, 3); b.bake(o); me = o.data; e = me.edges[len(me.edges) // 2]; me.vertices[e.vertices[0]].co = me.vertices[e.vertices[1]].co; me.update()
    bad = lambda x: [n for n in mesh_check.check([x], quiet=True, hero=False)[0][0][2] if 'on top of each other' in n or 'no area' in n]; expect(bad(o), 'the fault was not made')
    low = quads.remesh(o, len(me.polygons) + 10, quiet=True); expect(not bad(low), f'{bad(low)}'); expect(all(n == 2 for n in quads._edge_faces(low.data).values()), 'the merge opened the mesh')
    k, rows = 40, 5; at = lambda i, j: (math.cos(2 * math.pi * i / k) * (1 - .15 * j), math.sin(2 * math.pi * i / k) * (1 - .15 * j), .12 * j + .2 * math.cos(6 * math.pi * i / k) * (1 - j / (rows - 1)))
    hat = b.add('hat', [at(i, j) for j in range(rows) for i in range(k)], [(j * k + i, j * k + (i + 1) % k, (j + 1) * k + (i + 1) % k, (j + 1) * k + i) for j in range(rows - 1) for i in range(k)] + [tuple(reversed(range(k)))])
    n = len(mesh_check.crossing(hat.data)); quads._capped(hat.data); left = len(mesh_check.crossing(hat.data)); expect(n > 5 and left == 0, f'a cap over a wavy rim: {n} faces crossed, {left} still do')


@case('a baked light mesh is not blamed for smooth shading across its corners: its normal map was made for it')
def _():
    o = b.box('crate', (1, 1, 1), round=0); o.data.polygons.foreach_set('use_smooth', [True] * 6); m = mat(); o.data.materials.append(m); notes = lambda: mesh_check.check([o], quiet=True, hero=False)[0][0][2]
    expect(flagged(notes(), 'smooth shading runs across'), f'{notes()}'); m['source'] = 'wood'; expect(not flagged(notes(), 'smooth shading runs across'), f'{notes()}')


@case('a shell inside another is told from one beside it at every size and from every face, in the same order each time')
def _():
    import random
    from mathutils import Vector
    random.seed(2)
    for size in (.02, 1, 300):
        for small, aside, inside in ((.7, (.02, 0, 0), 1), (.05, (.5, 0, 0), 1), (.7, (3, 0, 0), 0), (.05, (.13, -.73, -.79), 0)):          # the last lies in a corner of the other's box, outside the ball
            bm = bmesh.new(); [bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r) for r in (1, small)]; bm.verts.ensure_lookup_table(); half = len(bm.verts) // 2
            for v in bm.verts[half:]: v.co += Vector(aside)
            for v in bm.verts: v.co *= size
            bm.faces.ensure_lookup_table(); bm.faces.index_update(); shells = mesh_check.face_islands(bm)
            expect([fs[0].index for fs in shells] == [0, len(bm.faces) // 2], 'the pieces do not come in the order of the faces'); wrong = 0
            for _ in range(25): fs = shells[1][:]; random.shuffle(fs); wrong += mesh_check._around(mesh_check._solid([shells[0], fs]), 1) != ({0} if inside else set())
            expect(not wrong and not mesh_check._around(mesh_check._solid(shells), 0), f'size {size}, a shell of {small} at {aside}: wrong {wrong} times in 25')
@case('sound models with sharp edges print: a roof, prisms and cones get a note at most, a blade as thin as paper does not')
def _():
    def prism(name, points, long): n = len(points); return b.add(name, [(x, y, z) for y in (0, long) for x, z in points], [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [((i + 1) % n, i, i + n, (i + 1) % n + n) for i in range(n)])
    T = lambda deg: math.tan(math.radians(deg)); models = [prism('house', [(-.02, .02), (-.015, .02), (-.015, 0), (.015, 0), (.015, .02), (.02, .02), (0, .04)], .04)]
    models += [prism(f'prism {a}', [(0, 0), (.03, 0), (.03, .03 * T(a))], .03) for a in (30, 45, 60)]
    for i, (r_, h) in enumerate(((.02, .02), (.02, .08))): bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=r_, depth=h); models.append(bpy.context.object)
    for o in models: n = mesh_check.printable(o, quiet=True); expect(not [x for x in n if x.severity == 'must fix'] and not [x for x in n if x.severity != 'note' and 'thinner' in x], f'{o.name}: {n}')
    blade = prism('blade', [(0, 0), (.03, 0), (.03, .03 * T(3))], .03); n = [x for x in mesh_check.printable(blade, quiet=True) if 'thinner' in x]; expect(n and n[0].severity == 'must fix', f'a blade of 3 degrees: {n}')


@case('fault: taking a hidden object apart works, and what hung on it goes to the nearest part')
def _():
    o = b.box('chest', (.2, .2, .2), at=(0, 0, 0)); k = b.box('strap', (.05, .05, .4), at=(1, 0, 0)); one = joined(o, k); bell = bpy.data.objects.new('bell', None); bpy.context.scene.collection.objects.link(bell); bell.location = (1, 0, .3); bell.parent = one; bpy.context.view_layer.update(); one.hide_viewport = True
    parts = b.split(one); bpy.context.view_layer.update(); expect(len(parts) == 2 and 'chest' not in [x.name for x in bpy.data.objects if x not in parts], f'{list(bpy.data.objects)}'); at = lambda p: sum(v.co.x for v in p.data.vertices) / len(p.data.vertices); expect(at(bell.parent) > .5, 'the bell went to the far part')
@case('the same model gives the same mesh every time, point by point, wherever it lies in memory')
def _():
    import quads
    n = 24; v = [(math.cos(math.tau * i / n), math.sin(math.tau * i / n), j * .2 + k) for j in range(5) for k in (0, 1e-7) for i in range(n)]      # a tube with every ring twice: the doubles are merged
    o = b.add('tube', v, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(9) for i in range(n)]); seen = set(); kept = []
    for turn in range(6):
        kept.append(bmesh.new()); bmesh.ops.create_grid(kept[-1], x_segments=37 * turn + 5, y_segments=53, size=1)      # so that the next mesh does not get the same places
        me = o.data.copy(); expect(quads._welded(me) == n * 5, 'the doubles were not merged'); seen.add((tuple(round(x, 9) for p in me.vertices for x in p.co), tuple(i for p in me.polygons for i in p.vertices)))
    for x in kept: x.free()
    expect(len(seen) == 1, f'{len(seen)} different meshes in six turns')



def tube(name, radius, z0, z1, around=64, up=60, wall=None, ends=False, push=None):
    """An open tube along z, faces outward. radius: a number or radius(z). wall: a thickness given outward by a modifier, as clothes have.
    push(angle, z): added to the radius. ends: closed with a lid and a floor, a solid."""
    V = []
    for i in range(up + 1):
        z = z0 + (z1 - z0) * i / up
        for k in range(around):
            a = 2 * math.pi * k / around; r = (radius(z) if callable(radius) else radius) + (push(a, z) if push else 0); V.append((r * math.cos(a), r * math.sin(a), z))
    F = [(i * around + k, i * around + (k + 1) % around, (i + 1) * around + (k + 1) % around, (i + 1) * around + k) for i in range(up) for k in range(around)]
    if ends: F += [tuple(range(around))[::-1], tuple(up * around + k for k in range(around))]
    o = b.add(name, V, F)
    if wall: b.solidify(o, wall, 1).modifiers['Solidify'].use_even_offset = False
    return o


def fold(a, z): return .018 * math.exp(-((a - 1) ** 2 / .05 + (z - .2) ** 2 / .001))         # 8 mm through a layer 10 mm out


def flat(name, z, x0, x1, n=20, lift=None, down=False):
    V = [(x0 + (x1 - x0) * i / n, j / n - .5, z + (lift(x0 + (x1 - x0) * i / n, j / n - .5) if lift else 0)) for i in range(n + 1) for j in range(n + 1)]
    F = [(i * (n + 1) + j, (i + 1) * (n + 1) + j, (i + 1) * (n + 1) + j + 1, i * (n + 1) + j + 1) for i in range(n) for j in range(n)]
    return b.add(name, V, [f[::-1] for f in F] if down else F)


def through(*stack, **kw): return mesh_check.layers(list(stack), quiet=True, **kw)


def rod(name, radius, z0, z1, x=0, bump=0, side=0, closed=True):
    """A round rod along z at x, with a bulge `bump` high half way up, on the side at angle `side`."""
    def push(a, z): return bump * math.exp(-((math.remainder(a - side, 2 * math.pi) * radius) ** 2 + (z - (z0 + z1) / 2) ** 2) / .02 ** 2)
    o = tube(name, radius, z0, z1, around=96, up=100, ends=closed, push=push if bump else None)
    o.data.transform(Matrix.Translation((x, 0, 0))); return o


def dented(name, z, dent, m=80): return flat(name, z, -.5, .5, n=m, lift=lambda x, y: -dent * math.exp(-(x * x + y * y) / .03 ** 2))


def gone():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)


@case('fault: a limb squarely through a layer, a bulge facing the other leg and a dent between the inner points are all reported')
def _():
    r = through(rod('arm', .05, -.3, .2), flat('cloak', 0, -.5, .5, n=80))
    expect(len(r['pairs']) == 1 and r['pairs'][0]['points'] > 500 and r['pairs'][0]['beyond'], f'an arm 200 mm through a cloak: {r}'); between(r['pairs'][0]['depth'], .03, .051, 'measured near the cloth only')
    expect(flagged(r['notes'], 'goes right through') and not any('200' in n for n in r['notes']), f'a number that measures to the far end: {r["notes"]}')
    gone()
    for facing in (True, False):                            # the bulges look at the other leg, or away from it
        legs = [rod('leg', .05, 0, .5, x, .009, math.pi if (x > 0) == facing else 0) for x in (.07, -.07)]
        r = through(legs, [rod('trousers', .056, .03, .47, x, closed=False) for x in (.07, -.07)])
        expect(len(r['pairs']) == 1, f'bulges 3 mm through trousers, facing each other {facing}: {r}'); between(r['pairs'][0]['points'], 40, 70, 'points of the two bulges'); near(r['pairs'][0]['depth'], .003, .0004, 'how far they stand out')
        gone()
    r = through(b.box('body', (1, 1, .2), at=(0, 0, -.1)), dented('cloth', .01, .02))
    expect(len(r['pairs']) == 1 and r['pairs'][0]['points'] == 0 and r['pairs'][0]['under'] > 4 and flagged(r['notes'], 'gone under'), f'cloth dips 10 mm into a box between its corners: {r}')
    near(r['pairs'][0]['depth'], .01, .0005, 'how far the cloth has gone under')


@case('layers: moved, turned, scaled and mirrored objects, tol=, three layers, thickness as Solidify gives it')
def _():
    skin, shirt = tube('skin', .1, 0, .4, ends=True, push=fold), tube('shirt', .11, .05, .35)
    plain = through(skin, shirt)['pairs'][0]
    for M, k in ((Matrix.Translation((2, -1, 3)), 1), (Matrix.Rotation(1.1, 4, 'Y'), 1), (Matrix.Scale(2, 4), 2), (Matrix.Diagonal((-1, 1, 1, 1)), 1)):
        for o in (skin, shirt): o.matrix_world = M
        bpy.context.view_layer.update(); r = through(skin, shirt)
        expect(len(r['pairs']) == 1, f'{M}: {r}'); p = r['pairs'][0]; near(p['depth'], .008 * k, .0004 * k, 'depth of the fold after the move'); near(p['points'], plain['points'], 3, 'points')
        near((Vector(p['at']) - M @ Vector(plain['at'])).length, 0, .008 * k, 'where it is reported, in the world')
    for o in (skin, shirt): o.matrix_world = Matrix()
    skin.matrix_world = Matrix.Translation((.005, 0, 0)); bpy.context.view_layer.update()      # one object moved against the other
    expect(through(skin, shirt)['pairs'][0]['depth'] > .009, 'moving the skin alone changed nothing'); skin.matrix_world = Matrix(); bpy.context.view_layer.update()
    expect(not through(skin, shirt, tol=.02)['pairs'], 'tol=.02 and an 8 mm fold is still reported'); expect(through(skin, shirt, tol=0)['pairs'], 'tol=0')
    coat = tube('coat', .13, .1, .3)
    r = through(skin, shirt, coat); expect(not r['pairs'] and [n.severity for n in r['notes']] == ['note'] and flagged(r['notes'], 'hidden crossings', 'skin through shirt'), f'the fold under the coat is seen by nobody: {r}')
    said = io.StringIO()
    with contextlib.redirect_stdout(said): mesh_check.layers([skin, shirt, coat])
    expect('nothing found over' in said.getvalue(), f'only notes, and no line that says what was not looked for: {said.getvalue()}')
    coat.data.transform(Matrix.Diagonal((.82, .82, 1, 1))); r = through(skin, shirt, coat)              # now the coat is inside the shirt, and the fold is through both: nothing hides it
    expect([(p['inner'], p['outer']) for p in r['pairs']] == [('skin', 'shirt'), ('skin', 'coat')], f'each layer is held against every one after it: {r}')
    bpy.data.objects.remove(coat); turned = tube('turned', .105, .05, .35); turned.data.flip_normals(); r = through(turned, skin, shirt)
    expect(any(n.severity == 'must fix' for n in r['notes']) and any((p['inner'], p['outer']) == ('skin', 'shirt') for p in r['pairs']), f'a bad pair before it stops the later ones: {r}')
    gone()
    for thickness, offset, out in ((-.004, -1, .004), (.004, -1, 0), (.004, 0, .002)):
        skin, shirt = tube('skin', .1, 0, .4, ends=True, push=fold), tube('shirt', .11, .05, .35); m = shirt.modifiers.new('wall', 'SOLIDIFY'); m.thickness, m.offset = thickness, offset
        r = through(skin, shirt); near(r['pairs'][0]['depth'], .008 - out, .0004, f'through cloth with thickness {thickness} and offset {offset}'); gone()
    skin, shirt = tube('skin', .1, 0, .4, ends=True, push=fold), tube('shirt', .11, .05, .35); g = shirt.vertex_groups.new(name='thin'); g.add(list(range(len(shirt.data.vertices))), 0, 'REPLACE')
    m = shirt.modifiers.new('wall', 'SOLIDIFY'); m.thickness, m.offset, m.vertex_group = .012, 1, 'thin'
    near(through(skin, shirt)['pairs'][0]['depth'], .008, .0004, 'a vertex group takes the thickness away')
    m.thickness = .004; m.invert_vertex_group = True; near(through(skin, shirt)['pairs'][0]['depth'], .004, .0004, 'an inverted group gives it back')
    m.invert_vertex_group = False; m.thickness_vertex_group = .5; near(through(skin, shirt)['pairs'][0]['depth'], .006, .0004, 'the factor for weight 0')


@case('layers: split faces, an ink outline and a finer tol= change nothing they should not')
def _():
    skin, shirt = tube('skin', .1, 0, .4, ends=True, push=fold), tube('shirt', .11, .05, .35)
    plain = through(skin, shirt)['pairs'][0]
    for o in (skin, shirt):                                 # every face by itself, as many files come in
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.split_edges(bm, edges=bm.edges[:]); bm.to_mesh(o.data); bm.free()
    r = through(skin, shirt); expect(r['pairs'] and r['pairs'][0]['points'] == plain['points'], f'with split faces: {r}'); gone()
    skin, shirt = tube('skin', .1, 0, .4, ends=True, push=fold), tube('shirt', .11, .05, .35)
    ink = shirt.modifiers.new('ink', 'SOLIDIFY'); ink.thickness, ink.offset, ink.use_flip_normals = .004, 1, True
    r = through(skin, shirt); near(r['pairs'][0]['depth'], .008, .0003, 'an outline is counted as thickness'); expect(ink.show_viewport, 'the outline was left switched off'); gone()
    skin, shirt = tube('skin', .1, 0, .4, ends=True, push=lambda a, z: fold(a, z) * 10.15 / 18), tube('shirt', .11, .05, .35)
    expect(not through(skin, shirt)['pairs'] and through(skin, shirt, tol=0)['pairs'], 'a fold 0.15 mm out: under the usual tolerance, over tol=0')


@case('fault: layers shows what is hidden in the viewport while it looks, leaves out what no camera gets, and says what it did not look at')
def _():
    def leg(): return tube('leg', .1, 0, .4, ends=True)
    def dented(name='sheet shirt', dent=.02, closed=False):
        o = tube(name, .11, .05, .35); g = o.vertex_groups.new(name='g'); g.add([v.index for v in o.data.vertices if v.co.x > .08 and abs(v.co.z - .2) < .03], 1, 'REPLACE')
        d = o.modifiers.new('d', 'DISPLACE'); d.strength, d.mid_level, d.vertex_group = -dent, 0, 'g'; return o
    skin, shirt = leg(), dented(); shirt.hide_viewport = True; skin.hide_set(True)
    r = through(skin, shirt); expect(r['pairs'], f'a shirt hidden in the viewport is looked at without its modifiers: {r}')
    expect(shirt.hide_viewport and skin.hide_get() and len(bpy.data.collections) == 0, 'what was hidden is not hidden again')
    real = mesh_check._layer
    mesh_check._layer = lambda objects: 1 / 0
    try: through(skin, shirt)
    except ZeroDivisionError: pass
    finally: mesh_check._layer = real
    expect(shirt.hide_viewport and len(bpy.data.collections) == 0, 'an error left the shirt shown'); gone()
    skin, shirt = leg(), dented(); c = bpy.data.collections.new('not in the render'); bpy.context.scene.collection.children.link(c); c.objects.link(shirt); bpy.context.scene.collection.objects.unlink(shirt); c.hide_render = True
    r = through(skin, shirt); expect(not r['pairs'] and flagged(r['notes'], 'hidden from the render'), f'a layer in a collection that the render leaves out: {r}'); bpy.data.collections.remove(c); gone()
    def said(*stack):
        out = io.StringIO()
        with contextlib.redirect_stdout(out): mesh_check.layers(list(stack))
        return out.getvalue()
    skin = tube('skin', .1, 0, .4, ends=True); line = said(skin, tube('closed coat', .11, -.05, .45, ends=True))
    expect('dents in the closed shells of closed coat' in line, line); gone()
    skin, shirt = leg(), tube('shirt', .11, .05, .35); shirt.modifiers.new('off', 'SUBSURF').show_render = False
    line = said(skin, shirt); expect('modifiers that are off in the render' in line, line); gone()
    button = b.box('button', (.02, .02, .02), at=(0, -.1, .2)); r = through(leg(), button)
    expect(not r['pairs'] and all(n.severity == 'note' for n in r['notes']) and not any(' mm' in n for n in r['notes']), f'a button sunk in the skin, with a number that measures to its far end: {r["notes"]}'); gone()
    for bad, words in ((lambda: mesh_check.layers(leg()), 'give a list of layers'), (lambda: mesh_check.layers([leg(), leg()], tol='a'), 'tol is a distance'), (lambda: mesh_check.layers([leg(), leg()], tol=-1), 'tol is a distance')):
        try: bad(); expect(False, words)
        except ValueError as e: expect(words in str(e), str(e))


@case('layers: only what is out of the layer counts, a closed belt is no fault, and the tolerance named is the widest used')
def _():
    belt = tube('belt', .104, .18, .22, up=8); belt.modifiers.new('w', 'SOLIDIFY').thickness = .006; belt.modifiers['w'].offset = 1
    bpy.context.view_layer.objects.active = belt; bpy.ops.object.modifier_apply(modifier='w'); skin = tube('skin', .1, 0, .4, ends=True, push=fold)
    r = through(skin, belt); expect(r['pairs'] and not any(n.severity == 'must fix' for n in r['notes']), f'a belt with its thickness applied: {r["notes"]}'); gone()
    turns = [math.pi * k / 20 - math.pi / 2 for k in range(20)] + [math.pi / 2 + math.pi * k / 4 for k in range(4)]      # a round belt, cut finer on its outer half than on its inner
    turns = [t + math.pi for t in turns]; m, n = len(turns), 64
    ring = b.add('ring', [((.112 + .008 * math.cos(t)) * math.cos(a), (.112 + .008 * math.cos(t)) * math.sin(a), .2 + .008 * math.sin(t)) for a in (2 * math.pi * k / n for k in range(n)) for t in turns],
                 [(i * m + k, ((i + 1) % n) * m + k, ((i + 1) % n) * m + (k + 1) % m, i * m + (k + 1) % m) for i in range(n) for k in range(m)])
    r = through(tube('skin', .1, 0, .4, ends=True), ring); expect(not any(n.severity != 'note' for n in r['notes']), f'a closed ring cut finer on the side that looks at the skin: {r["notes"]}'); gone()
    skin, shirt, coat = tube('skin', .1, 0, .4, ends=True), tube('shirt', .11, .05, .35), tube('coat', .6, .05, .35)
    out = io.StringIO()
    with contextlib.redirect_stdout(out): mesh_check.layers([skin, coat, shirt])
    expect('over 1.2 mm' in out.getvalue(), out.getvalue())


@case('fault: layers keeps to its limits: an outline built as mesh, the floor of a closed shell, a flaring layer and a layer partly inside out')
def _():
    skin, shirt = tube('skin', .1, 0, .4, ends=True, push=fold), tube('shirt', .104, .05, .35)
    bm = bmesh.new(); bm.from_mesh(shirt.data); bm.normal_update(); ink = bm.faces.layers.int.new('ink_shell')
    got = bmesh.ops.duplicate(bm, geom=bm.faces[:])['geom']; bm.normal_update()
    for v in [g for g in got if isinstance(g, bmesh.types.BMVert)]: v.co.xy *= 1.2
    for f in [g for g in got if isinstance(g, bmesh.types.BMFace)]: f[ink] = 1; f.normal_flip()
    bm.to_mesh(shirt.data); bm.free(); r = through(skin, shirt); expect(r['pairs'], f'an outline put into the mesh hides what is under it: {r}'); gone()
    coat = tube('closed coat', .11, -.05, .45, ends=True)
    for v in coat.data.vertices:
        if v.co.x > .09 and abs(v.co.z - .2) < .04: v.co.xy *= .85
    r = through(tube('skin', .1, 0, .4, ends=True), coat); expect(all(p['under'] == 0 for p in r['pairs']), f'dents of a closed shell, which the line says are not looked for: {r}'); gone()
    r = through(tube('skin', .1, 0, .4, ends=True), tube('flare', lambda z: .1 + (z - .2) * 1.3, .16, .24)); expect(r['pairs'], f'a layer that leans 52 degrees from the one it crosses: {r}'); gone()
    for part, must in ((.65, True), (.35, False)):
        shirt = tube('shirt', .11, .05, .35); bm = bmesh.new(); bm.from_mesh(shirt.data); bm.faces.ensure_lookup_table()
        bmesh.ops.reverse_faces(bm, faces=[f for f in bm.faces if (math.atan2(f.calc_center_median().y, f.calc_center_median().x) / (2 * math.pi)) % 1 < part]); bm.to_mesh(shirt.data); bm.free()
        r = through(tube('skin', .1, 0, .4, ends=True), shirt); expect(any(n.severity == 'must fix' for n in r['notes']) == must, f'{part:.0%} of the faces turned inward: {r["notes"]}'); gone()


@case('fault: layers never gives the all-clear to faces turned inward, a layer without faces or one that stands outside all round')
def _():
    for turned in ('shirt', 'skin', 'both'):
        skin, shirt = tube('skin', .1, 0, .4, ends=True, push=fold), tube('shirt', .11, .05, .35)
        for o in (skin, shirt):
            if turned in (o.name, 'both'): o.data.flip_normals()
        r = through(skin, shirt); expect(any(n.severity == 'must fix' and 'inward' in n for n in r['notes']), f'{turned} turned inside out: {r["notes"]}'); gone()
    r = through(tube('trousers', .115, 0, .3), tube('shirt', .11, .2, .5))
    expect(not r['pairs'] and [n.severity for n in r['notes']] == ['note'] and flagged(r['notes'], 'nowhere goes under') and 1200 < int(r['notes'][0].split(' points')[0].split()[-1].replace(',', '')) < 1300, f'trousers 5 mm wider than the shirt all round: {r}'); gone()
    r = through(tube('skin', .1, 0, .4, ends=True), tube('inside', .095, .05, .35)); expect(not r['pairs'], f'a layer wholly under, that nowhere comes through: {r}'); gone()
    collar = lambda z: .11 - max(0, z - .3) * .3
    r = through(tube('skin', .1, 0, .4, ends=True), tube('collar', collar, .05, .35)); expect(all(p['under'] == 0 for p in r['pairs']), f'the edge of a collar that ends inside the skin is taken for a dent: {r}'); gone()
    r = through(tube('skin', .1, 0, .4, ends=True), b.add('bare', [], [])); expect(any(n.severity == 'must fix' and 'no faces' in n for n in r['notes']), f'an outer layer without faces: {r["notes"]}'); gone()
    skin, shirt = tube('skin', .1, 0, .4, ends=True, push=fold), tube('shirt', .11, .05, .35); shirt.hide_render = True
    r = through(skin, shirt); expect(not r['pairs'] and flagged(r['notes'], 'hidden from the render'), f'a hidden shirt: {r}'); shirt.hide_render = False
    try: through('skin', shirt); expect(False, 'a name in place of an object was taken')
    except ValueError as e: expect('not mesh objects: skin' in str(e), str(e))
    expect(through(SimpleNamespace(mesh=skin), shirt)['pairs'], 'what figure.body returns is not taken for its mesh')
    said = io.StringIO()
    with contextlib.redirect_stdout(said): mesh_check.layers([tube('under', .1, 0, .4, ends=True), tube('over', .11, .05, .35)])
    expect('nothing found over 0.3 mm' in said.getvalue() and 'not looked for' in said.getvalue(), said.getvalue())


@case('fault: a layer that pokes through the one over it is reported, with how many points and how far')
def _():
    skin, shirt = tube('skin', .1, 0, .4, ends=True, push=fold), tube('shirt', .11, .05, .35)
    r = through(skin, shirt)
    expect(len(r['pairs']) == 1 and flagged(r['notes'], 'skin', 'shirt', 'stand through'), f'an 8 mm fold through a shirt: {r}')
    p = r['pairs'][0]; near(p['depth'], .008, .0003, 'how far the fold stands out'); between(p['points'], 10, 30, 'points that stand out')
    near((Vector(p['at']) - Vector((.118 * math.cos(1), .118 * math.sin(1), .2))).length, 0, .006, 'how far the reported place is from the fold')
    shirt.modifiers.new('Solidify', 'SOLIDIFY').thickness = .004; shirt.modifiers['Solidify'].offset = 1
    near(through(skin, shirt)['pairs'][0]['depth'], .004, .0004, 'how far it stands out of a shirt 4 mm thick')
    for o in (skin, shirt): bpy.data.objects.remove(o)
    under, over = tube('trousers', .105, 0, .3, wall=.002, push=fold), tube('shirt', .115, .1, .5, wall=.004)
    r = through(under, over); expect(len(r['pairs']) == 1, f'trousers through a shirt: {r}')
    near(r['pairs'][0]['depth'], .105 + .018 + .002 - .119, .0004, 'how far cloth 2 mm thick stands out of cloth 4 mm thick')
    between(r['pairs'][0]['points'], 5, 60, 'points of the trousers (their lining is no side of its own)')
    expect([m.show_viewport for o in (under, over) for m in o.modifiers] == [True, True], 'a modifier was left switched off')
    for o in (under, over): bpy.data.objects.remove(o)
    r = through(flat('under', 0, -1, 1, n=60, lift=lambda x, y: .02 * math.exp(-(x * x + y * y) / .005)), flat('over', .01, -.5, .5))
    expect(len(r['pairs']) == 1 and abs(r['pairs'][0]['depth'] - .01) < 5e-4, f'a sheet pushed up through another: {r}')


@case('fault: a fold at a hem is measured where it stands out of the side, not down the leg below the hem')
def _():
    legs = tube('trousers', lambda z: .12 - max(0, .2 - z) * .45 - max(0, z - .26) * .45, .05, .35, ends=True)
    r = through(legs, tube('shirt', .11, .2, .5, ends=True))
    expect(len(r['pairs']) == 1, f'hips 10 mm wider than the shirt: {r}'); near(r['pairs'][0]['depth'], .01, .001, 'how far the hips stand out, legs below the hem left out')
    r = through(legs, tube('open shirt', .11, .2, .5))
    expect(len(r['pairs']) == 1, f'the same out of an open hem: {r}'); near(r['pairs'][0]['depth'], .01, .001, 'how far the hips stand out of the open shirt')


@case('layers that end, touch or sink, and sheets, are not taken for a layer poking through')
def _():
    def clean(what, *stack, noted=''):
        r = through(*stack); expect(not r['pairs'] and (flagged(r['notes'], noted) and len(r['notes']) == 1 and r['notes'][0].severity == 'note' if noted else not r['notes']), f'{what}: {r["pairs"]} {r["notes"]}')
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    leg = lambda: tube('skin', .1, 0, .4, ends=True)
    for wall in (None, .004):
        clean('a body under a shirt, going on past its hem and collar', leg(), tube('shirt', .11, .05, .35, wall=wall))
        clean('a shirt that only touches', leg(), tube('shirt', .1, .05, .35, wall=wall))
        clean('a shirt 0.2 mm off, cut into other facets', leg(), tube('shirt', .1002, .05, .35, around=47, up=31, wall=wall))
        clean('legs wider than the shirt beyond where it ends', tube('skin', lambda z: .1 + max(0, .05 - z) + max(0, z - .35), 0, .4, ends=True), tube('shirt', .11, .05, .35, wall=wall))
    clean('tapered legs going up into a closed top', tube('trousers', lambda z: .06 + z * .15, 0, .3, ends=True), tube('shirt', .11, .2, .5, ends=True), noted='passes squarely through the closed')
    clean('thighs that narrow steeply out of a closed top', tube('trousers', lambda z: .02 + z * .35, 0, .25, ends=True), tube('shirt', .11, .2, .5, ends=True), noted='passes squarely through the closed')
    hand = b.box('hand', (.06, .02, .08), at=(0, -.135, .2), round=.008)
    clean('a hand held in front of a shirt', [leg(), hand], tube('shirt', .11, .05, .35, wall=.003))
    patch = flat('patch', 0, -.04, .04); patch.data.transform(Matrix.Rotation(math.radians(90), 4, 'Y')); patch.data.transform(Matrix.Diagonal((1, .08, 1, 1))); patch.data.transform(Matrix.Translation((.13, 0, 0))); patch.data.transform(Matrix.Translation((0, 0, .2))); patch.data.transform(Matrix.Rotation(1, 4, 'Z'))
    clean('a fold that another part of the same layer covers', tube('skin', .1, 0, .4, ends=True, push=fold), [tube('shirt', .11, .05, .35), patch])
    strands = b.add('fringe', [(x + dx, dy, .23) for x in (-.06, 0, .06) for dx, dy in ((-.004, -.004), (.004, -.004), (.004, .004), (-.004, .004))] + [(x, 0, .19) for x in (-.06, 0, .06)],
                    [(4 * k + i, 12 + k, 4 * k + (i + 1) % 4) for k in range(3) for i in range(4)] + [(4 * k, 4 * k + 1, 4 * k + 2, 4 * k + 3) for k in range(3)])
    clean('a fringe that hangs out below a closed hem', strands, tube('shirt', .11, .2, .5, ends=True), noted='passes squarely through the closed')
    clean('a sheet that goes on past the edge of the one over it', flat('under', 0, -1, 1), flat('over', .01, -.5, .5))
    clean('two sheets whose faces point down', flat('under', 0, -1, 1, down=True), flat('over', -.01, -.5, .5, down=True))
    eye = b.box('eye', (.05, .05, .05), at=(0, -.1, .2), round=.02)
    skin, shirt = leg(), tube('shirt', .11, .05, .35)
    clean('a part sunk into the body that is not named', skin, shirt)
    for stack in ([leg()], [leg(), bpy.data.objects.new('empty', None)]):
        try: through(*stack)
        except ValueError: continue
        raise AssertionError(f'layers() accepted {stack}')


main()
