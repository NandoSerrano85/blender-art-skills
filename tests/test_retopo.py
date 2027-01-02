"""From a sculpt to a finished mesh: the staged quad skin (quads.skin, quads.compare), retopology set-up and finish (retopo), and the checks
of a light mesh (mesh_check.topology, corners, middle; figure_check.loops on any rig; uv_bake.flatness).

    python tests/test_retopo.py            (or)  blender -b -P tests/test_retopo.py
"""
import contextlib, io, math, os

SECONDS = 140

from harness import OUT, case, expect, flagged, main, metric, use

use('blender-textures', 'blender-modeling', 'blender-character-animation', 'blender-character-modeling')
import bpy, bmesh
from mathutils import Matrix, Vector
import figure as f, figure_check as fc, mesh_check, motion, quads, retopo, uv_bake as u


def obj(name, bm, smooth=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth: me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def bumped(name='sculpt', r=.1, sub=5, stalk=False):
    """A ball with a nose and two hollows; stalk: a thin ear standing up, fused on."""
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    for v in bm.verts:
        d = v.co.normalized(); h = sum(k * math.exp(-((d - Vector(a).normalized()).length * r / w) ** 2) for a, w, k in (((0, -1, 0), .02, .02), ((.4, -1, .3), .02, -.012), ((-.4, -1, .3), .02, -.012)))
        v.co += d * h
    if stalk:
        for s in (1, -1):
            made = bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1)['verts']
            for v in made: v.co = Vector((v.co.x * .012 + s * .045, v.co.y * .006, v.co.z * .07 + .14))
    return obj(name, bm)


def snapshot(o): return [tuple(v.co) for v in o.data.vertices], len(o.data.polygons), len(o.modifiers)


def ball(name='b', r=.1, segments=24, at=(0, 0, 0)):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=segments // 2, radius=r); bmesh.ops.translate(bm, verts=bm.verts, vec=at); return obj(name, bm)


def grid(name, nx=8, ny=8, size=.2, tube=False):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=nx, y_segments=ny, size=size / 2); return obj(name, bm)


# ------------------------------------------------------------------ the staged skin
@case('a sculpt becomes all quads within the budget, close to it both ways, and is not changed')
def _():
    o = bumped(); was = snapshot(o); r = quads.skin(o, 1500, quiet=True); low = r['low']
    expect(r['faces'] <= 1500 and r['faces'] > 1000, f'{r["faces"]} faces for a budget of 1500')
    expect(all(p.loop_total == 4 for p in low.data.polygons), 'not all quads')
    expect(r['missed']['max_percent'] < 2.5 and r['added']['max_percent'] < 2.5, f'strays: {r["missed"]}, {r["added"]}')
    expect(not r['lost'], f'parts of a plain bumpy ball counted as lost: {r["lost"]}')
    expect(snapshot(o) == was, 'the sculpt was changed')
    expect(not any(x.name.startswith('quads') for x in bpy.data.objects if x is not low), 'working objects were left behind')
    metric('skin of a bumpy ball: p99 missed', r['missed']['p99_mm'], better='lower', unit='mm')


@case('a skin with symmetric=True matches itself across X, is closed down the middle and stays all quads')
def _():
    o = bumped(); r = quads.skin(o, 1500, symmetric=True, quiet=True); low = r['low']; P = [v.co for v in low.data.vertices]
    gap = max(min((Vector((-p.x, p.y, p.z)) - q).length for q in P) for p in P)
    expect(gap < 1e-5, f'halves differ by {gap * 1000:.3f} mm')
    bm = bmesh.new(); bm.from_mesh(low.data); open_ = sum(e.is_boundary for e in bm.edges); quad = all(len(x.verts) == 4 for x in bm.faces); bm.free()
    expect(open_ == 0, f'{open_} open edges left where the halves meet'); expect(quad, 'not all quads')
    expect(not flagged(mesh_check.middle(low, mirrored=True, quiet=True), 'middle line'), 'the middle line check disagrees')


@case('fault: a sculpt that is not symmetric and is asked for symmetric is reported')
def _():
    o = bumped()
    for v in o.data.vertices:
        if v.co.x > .06: v.co.x *= 1.35
    r = quads.skin(o, 1200, symmetric=True, quiet=True)
    expect(flagged(r['notes'], 'not the same on both sides'), f'asymmetry passed: {r["notes"]}')


@case('fault: an ear the light mesh lost is named, with where it is and how far')
def _():
    o = bumped(stalk=True); low = bumped('low', stalk=False, sub=4)
    r = quads.compare(low, o, quiet=True)
    expect(len(r['lost']) >= 2, f'the two ears were not noticed: {r["lost"]}')
    top = r['lost'][0]; expect(top['far_mm'] > 30 and top['centre'][2] > .1, f'lost part in the wrong place: {top}')
    expect(flagged(r['notes'], 'not followed'), str(r['notes']))


@case('fault: a spike that the sculpt does not have is reported')
def _():
    o = ball('s', segments=48); low = ball('l', segments=16); v = max(low.data.vertices, key=lambda v: v.co.x); v.co.x += .05
    r = quads.compare(low, o, quiet=True)
    expect(r['added']['max_mm'] > 40, f'the spike is not in the distance: {r["added"]}'); expect(flagged(r['notes'], 'stands up to'), str(r['notes']))


@case('what lies inside another piece of the sculpt does not count as lost')
def _():
    o = ball('two', .1, 48); other = ball('eye', .04, 32, at=(0, -.09, 0))
    bm = bmesh.new(); bm.from_mesh(o.data); bm.from_mesh(other.data); bm.to_mesh(o.data); bm.free(); bpy.data.objects.remove(other)
    r = quads.skin(o, 2500, quiet=True)
    expect(not r['lost'] and r['missed']['max_percent'] < 2, f'buried surface counted: {r["missed"]}, {r["lost"]}')


def cut(o, above):
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[x for x in bm.faces if x.calc_center_median().z > above], context='FACES'); bm.to_mesh(o.data); bm.free(); return o


@case('a small hole is closed in a copy and named with its width; a sheet with no inside is refused')
def _():
    o = cut(bumped(), .099); was = snapshot(o); r = quads.skin(o, 1000, quiet=True)
    expect(r['holes'] == 1 and 10 < r['openings'][0]['across_mm'] < 35 and flagged(r['notes'], 'mm across at'), f'the hole is not named: {r["openings"]}, {r["notes"]}')
    expect(snapshot(o) == was, 'the sculpt was changed')
    try: quads.skin(grid('sheet'), 500, quiet=True)
    except ValueError as e: expect('no inside' in str(e) and 'Solidify' in str(e), str(e))
    else: raise AssertionError('a flat sheet was skinned')


@case('fault: a wide opening is not closed unasked; asked, it is named and the cap over it is not counted as sculpt')
def _():
    o = cut(bumped(), .05); was = snapshot(o)
    try: quads.skin(o, 1000, quiet=True)
    except ValueError as e: expect('mm across at' in str(e) and 'Solidify' in str(e) and 'close_openings=True' in str(e), str(e))
    else: raise AssertionError('a wide opening was closed unasked')
    r = quads.skin(o, 1500, close_openings=True, quiet=True); expect(r['holes'] == 1 and r['openings'][0]['across_mm'] > 150, str(r['openings']))
    expect(r['added']['max_percent'] > 20 and r['stray']['max_percent'] < 2.5 and r['missed']['max_percent'] < 2.5 and not r['lost'], f'measured against the sculpt as it is: {r["added"]}, {r["stray"]}, {r["missed"]}')
    expect(not flagged(r['notes'], 'stands up to'), str(r['notes']))
    c = quads.compare(r['low'], o, quiet=True); expect(c['added']['max_percent'] > 20 and c['stray']['max_percent'] < 2.5, f'compare: {c["added"]}, {c["stray"]}')
    expect(snapshot(o) == was, 'the sculpt was changed')


@case('fault: a skin that stays more than 1 % off is called the best try, with the place, in the world')
def _():
    o = bumped(stalk=True); o.location = (1, 2, 3); bpy.context.view_layer.update(); r = quads.skin(o, 150, quiet=True)
    expect(r['missed']['max_percent'] > 1 and flagged(r['notes'], 'is the best of'), f'{r["missed"]}, {r["notes"]}')
    w = r['worst']; expect(abs(w[0] - 1) < .2 and abs(w[1] - 2) < .2 and abs(w[2] - 3) < .3, f'the worst point is not where the sculpt stands: {w}')
    expect(all(abs(x['centre'][0] - 1) < .2 and abs(x['centre'][2] - 3) < .3 for x in r['lost']), f'{r["lost"]}')


@case('the same sculpt gives the same skin every time')
def _():
    o = bumped(stalk=True)
    a, b = (snapshot(quads.skin(o, 600, symmetric=True, quiet=True)['low']) for _ in range(2))
    expect(a == b, f'two runs differ: {len(a[0])} and {len(b[0])} points')


# ------------------------------------------------------------------ retopology by hand
@case('retopo.setup: a quad on the front, Mirror with clipping, preview, Shrinkwrap above the sculpt, snapping to faces; the sculpt is left alone')
def _():
    o = bumped(); was = snapshot(o); low = retopo.setup(o); bpy.context.view_layer.update()
    expect([m.type for m in low.modifiers] == ['MIRROR', 'SUBSURF', 'SHRINKWRAP'], str([m.type for m in low.modifiers]))
    m, w = low.modifiers[0], low.modifiers['Shrinkwrap']
    expect(m.use_clip and m.use_mirror_merge, 'Mirror without clipping or merge'); expect(w.target is o and w.offset > 0 and w.wrap_mode == 'ABOVE_SURFACE', 'Shrinkwrap')
    ts = bpy.context.scene.tool_settings
    expect(ts.use_snap and 'FACE_PROJECT' in ts.snap_elements_individual, 'snapping is not on')
    P = [low.matrix_world @ v.co for v in low.data.vertices]
    expect(len(low.data.polygons) == 1 and min(p.x for p in P) >= -1e-6 and max(p.y for p in P) < -.08, f'the start quad is not on the front, right of the middle: {P}')
    expect(low.data.polygons[0].normal.y < -.5, 'the start quad faces inward')
    expect(snapshot(o) == was, 'the sculpt was changed')


def drawn(o, gap=.0006):
    """What a person would have drawn: the half of a sphere on the +X side round the sculpt, its border a little off the middle line."""
    low = retopo.setup(o)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=7, use_grid_fill=True)
    for v in bm.verts: v.co = v.co.normalized() * .103
    bmesh.ops.delete(bm, geom=[x for x in bm.faces if x.calc_center_median().x < 0], context='FACES')
    for v in bm.verts:
        if v.is_boundary: v.co.x = gap
    bm.to_mesh(low.data); bm.free(); low.data.polygons.foreach_set('use_smooth', [True] * len(low.data.polygons)); return low


@case('retopo.finish welds a middle that was drawn a little open, lays the mesh on the sculpt and leaves no modifier; the sculpt is left alone')
def _():
    o = bumped(); was = snapshot(o); low = drawn(o); r = retopo.finish(low, quiet=True)
    expect(not low.modifiers, f'modifiers left: {[m.name for m in low.modifiers]}'); expect(r['welded'] > 5, f'only {r["welded"]} points welded')
    expect(not flagged(r['notes'], 'middle line'), str(r['notes']))
    bm = bmesh.new(); bm.from_mesh(low.data); open_ = sum(e.is_boundary for e in bm.edges); bm.free(); expect(open_ == 0, f'{open_} open edges')
    tree = quads._tree(o.data); far = max(tree.find_nearest(v.co)[3] for v in low.data.vertices)
    expect(far < .0005, f'a point is {far * 1000:.2f} mm off the sculpt'); expect(snapshot(o) == was, 'the sculpt was changed')


@case('fault: retopo.finish says when points were drawn beyond the mirror plane, and refuses a mesh with no Shrinkwrap')
def _():
    o = bumped(); low = drawn(o)
    for v in low.data.vertices:
        if .001 < v.co.x < .03: v.co.x = -v.co.x
    expect(flagged(retopo.finish(low, quiet=True)['notes'], 'far side of the mirror plane'), 'crossing points passed')
    try: retopo.finish(ball('loose'), quiet=True)
    except ValueError as e: expect('retopo.setup' in str(e), str(e))
    else: raise AssertionError('finished a mesh that was never set up')


# ------------------------------------------------------------------ checks of a light mesh
@case('fault: a triangle and a curved n-gon are reported, and a flat cap only said')
def _():
    o = ball('t', segments=16); bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
    t = mesh_check.topology(o, quiet=True); expect(t['triangles'] > 0 and flagged(t['notes'], 'not all quads'), f'the fans of a UV sphere passed: {t}')
    g = grid('g', 6, 6); expect(not mesh_check.topology(g, quiet=True)['notes'], 'a clean grid was reported')
    bm.free(); bm = bmesh.new(); bm.from_mesh(g.data); bm.faces.ensure_lookup_table(); bmesh.ops.dissolve_faces(bm, faces=[bm.faces[14], bm.faces[15], bm.faces[20], bm.faces[21]]); bm.to_mesh(g.data); bm.free()
    t = mesh_check.topology(g, quiet=True); expect(t['ngons'] == 1 and not flagged(t['notes'], 'not all quads') and flagged(t['notes'], 'flat faces'), f'flat n-gon: {t}')
    big = next(p for p in g.data.polygons if p.loop_total > 4); g.data.vertices[big.vertices[0]].co.z += .03; g.data.update()
    expect(flagged(mesh_check.topology(g, quiet=True)['notes'], 'curved faces'), 'a warped n-gon passed')


def star(n, name):
    """A disc of quads round one point with n edges."""
    bm = bmesh.new(); mid = bm.verts.new((0, 0, 0)); ring = [bm.verts.new((math.cos(a := math.pi * k / n) * (.1 if k % 2 else .08), math.sin(a) * (.1 if k % 2 else .08), 0)) for k in range(2 * n)]
    for k in range(n): bm.faces.new((mid, ring[2 * k], ring[2 * k + 1], ring[(2 * k + 2) % (2 * n)]))
    return obj(name, bm)


@case('fault: a pole with six edges, a pole on a crease and a pole at an elbow are reported; a cube corner is not')
def _():
    t = mesh_check.topology(star(6, 'six'), quiet=True); expect(t['poles'] == {6: 1} and flagged(t['notes'], 'six edges or more'), str(t))
    o = star(5, 'five'); expect(not mesh_check.topology(o, quiet=True)['notes'], 'a five-way point on a flat disc was reported')
    o.data.vertices[0].co.z = .15; o.data.update(); t = mesh_check.topology(o, quiet=True); expect(t['on crease'] == 1 and flagged(t['notes'], 'on a crease'), str(t))
    o = star(5, 'elbow'); bones = {'upper arm.L': ((-.3, 0, -.03), (0, 0, -.03), None), 'forearm.L': ((0, 0, -.03), (.3, 0, -.03), 'upper arm.L')}      # the joint under the skin
    t = mesh_check.topology(o, motion.rig('r', bones), quiet=True); expect(t['on joint'] == 1 and flagged(t['notes'], 'sit on an elbow'), str(t))
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=.1); cube = obj('cube', bm, smooth=False)
    expect(not mesh_check.topology(cube, quiet=True)['notes'], 'the corners of a cube are three-way points and belong there')


@case('fault: a smooth right angle is reported; marked sharp, bevelled or flat-shaded it is not')
def _():
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=.2); o = obj('cube', bm)
    expect(flagged(mesh_check.corners(o, quiet=True), 'normal map'), 'a smooth cube passed')
    o.data.set_sharp_from_angle(angle=math.radians(35)); expect(not mesh_check.corners(o, quiet=True), 'marked sharp and still reported')
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=.2); o = obj('flat', bm, smooth=False); expect(not mesh_check.corners(o, quiet=True), 'flat shading reported')
    import build as b
    expect(not mesh_check.corners(b.box('box', (.2, .2, .2), round=.02), quiet=True), 'a bevelled box reported')


@case('fault: a mirrored mesh with an open middle is reported, by geometry and with a Mirror modifier; closed ones and openings across the middle are not')
def _():
    o = ball('whole', segments=32); expect(not mesh_check.middle(o, quiet=True), 'a whole ball was reported')
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if all(abs(v.co.x) < 1e-6 for v in e.verts)])
    for v in bm.verts:
        if abs(v.co.x) < 1e-6: v.co.x = .0002 if sum(x.co.x for x in (e.other_vert(v) for e in v.link_edges)) > 0 else -.0002
    bm.to_mesh(o.data); bm.free()
    expect(flagged(mesh_check.middle(o, quiet=True), 'middle line'), 'a slit along the middle passed')
    half = ball('half', segments=32); bm = bmesh.new(); bm.from_mesh(half.data); bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_inner=True)
    for v in bm.verts:
        if v.is_boundary: v.co.x = .0005
    bm.to_mesh(half.data); bm.free(); m = half.modifiers.new('m', 'MIRROR'); m.use_mirror_merge = False
    expect(flagged(mesh_check.middle(half, quiet=True), 'middle line'), 'a mirror without merge passed')
    neck = ball('neck', segments=32); bm = bmesh.new(); bm.from_mesh(neck.data); bmesh.ops.delete(bm, geom=[x for x in bm.faces if x.calc_center_median().z > .07], context='FACES'); bm.to_mesh(neck.data); bm.free()
    expect(not mesh_check.middle(neck, quiet=True), 'a neck hole, which crosses the middle, was reported')


@case('no false alarm: the kit head, the light bodies and a garment have a closed middle and no hard corner')
def _():
    h = f.Head(size=.24); b = f.body(height=1.6, heads=6); light = f.retopo(b)
    coat = f.garment(b.mesh, lambda p: .74 < p.z < 1.33 and abs(p.x) < .36, .012, name='coat')
    for o in (h.mesh, light.mesh, coat):
        expect(not mesh_check.middle(o, quiet=True), f'{o.name}: {mesh_check.middle(o, quiet=True)}')
    expect(not mesh_check.corners(light.mesh, quiet=True), str(mesh_check.corners(light.mesh, quiet=True)))
    for o in (h.mesh, light.mesh):
        t = mesh_check.topology(o, motion.rig('r' + o.name, b.bones), quiet=True)
        expect(not [n for n in t['notes'] if n.severity != 'note'], f'{o.name}: {t["notes"]}')


@case('loops are counted at the joints of an armature, also with the names of other rigs; a rig with no limb says so')
def _():
    b = f.body(height=1.6, heads=6); light = f.retopo(b)
    rig = motion.rig('rig', b.bones); r = fc.loops(light.mesh, rig, quiet=True)
    expect(len(r['rings']) == 8 and min(r['rings'].values()) >= 3 and not r['notes'], f'{r}')
    names = {'upper arm': 'Arm', 'forearm': 'ForeArm', 'thigh': 'UpLeg', 'shin': 'Leg'}
    mix = motion.rig('mix', {('mixamorig:' + ('Left' if n[-1] == 'L' else 'Right') + names[n.split('.')[0]]): (h, t, None) for n, (h, t, p) in b.bones.items() if n.split('.')[0] in names})
    r = fc.loops(light.mesh, mix, quiet=True); expect(len(r['rings']) == 8 and min(r['rings'].values()) >= 3, f'Mixamo names: {r}')
    prop = motion.rig('prop', {'lid': ((0, 0, 0), (0, .1, 0), None)}); r = fc.loops(light.mesh, prop, quiet=True)
    expect(not r['rings'] and flagged(r['notes'], 'named as a limb'), f'{r}')


@case('fault: a joint of a rigged mesh with its rings taken out is reported')
def _():
    b = f.body(height=1.6, heads=6); light = f.retopo(b, subdivide=0); o = light.mesh; elbow = Vector(b.joints['elbow.L']); D = (Vector(b.joints['wrist.L']) - elbow).normalized()
    bm = bmesh.new(); bm.from_mesh(o.data)
    loop = [e for e in bm.edges if all((v.co - elbow).length < .12 and abs((v.co - elbow).dot(D)) < .05 for v in e.verts) and abs((e.verts[0].co - e.verts[1].co).normalized().dot(D)) < .5]
    bmesh.ops.dissolve_edges(bm, edges=loop, use_verts=True); bm.to_mesh(o.data); bm.free()
    r = fc.loops(o, motion.rig('rig', b.bones), quiet=True)
    expect(r['rings']['forearm.L'] < 3 and flagged(r['notes'], 'forearm.L'), f'{len(loop)} edges dissolved, {r}')


def painted(name, share):
    img = bpy.data.images.new(name, 64, 64, alpha=True, float_buffer=True, is_data=True); n = int(share * 64)
    px = []
    for y in range(64):
        for x in range(64): px += (.9, .5, .7, 1) if y < n else (.5, .5, 1, 1)
    img.pixels.foreach_set(px); return img


@case('fault: a normal map that leans over much of itself is reported, and a mostly flat one is not')
def _():
    r = u.flatness(painted('flat', .1), quiet=True); expect(abs(r['share'] - 10 / 64) < .1 and not [n for n in r['notes'] if n.severity != 'note'] and flagged(r['notes'], 'pass low='), str(r))
    r = u.flatness(painted('bent', .6), quiet=True); expect(r['share'] > .5 and flagged(r['notes'], 'leans'), str(r))


@case('a bake onto the skin is mostly flat, and one onto a cube round a ball is reported', slow=True)
def _():
    o = bumped(); low = quads.skin(o, 1200, quiet=True)['low']
    r = u.bake_hero_asset(o, os.path.join(OUT, 'retopo', 'good'), faces=1200, low={o: low}, size=256, ao_samples=1, quiet=True)
    good = u.flatness(r['files']['normal'], r['parts'], quiet=True); expect(not good['notes'], str(good))
    metric('skin bake: share of the normal map far from flat', good['share'], better='lower')
    o2 = ball('s2', .1, 48); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=.19); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True); cube = obj('cube', bm, smooth=False)      # flat faces for a round thing
    r = u.bake_hero_asset(o2, os.path.join(OUT, 'retopo', 'cube'), faces=1200, low={o2: cube}, size=256, ao_samples=1, quiet=True)
    bad = u.flatness(r['files']['normal'], r['parts'], quiet=True); expect(flagged(bad['notes'], 'leans'), str(bad))


# ------------------------------------------------------------------ the choice between tries, with a stand-in for remesh
def copy_of(o, name):
    n = o.copy(); n.data = o.data.copy(); n.name = name; bpy.context.scene.collection.objects.link(n); return n


def quad_ball(name, r=.1, cuts=11, move=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    for v in bm.verts: v.co = v.co.normalized() * r
    if move: move(bm)
    return obj(name, bm)


@contextlib.contextmanager
def stand_in(*makers):
    """quads.skin with its QuadriFlow step replaced: each try gets the next of these meshes (the last one again), as it is."""
    real = quads._remesh, quads._halves; asked = []

    def fake(high, faces, method, sharp, name, quiet, mirror=False, calm=True):
        asked.append(mirror); return makers[min(len(asked), len(makers)) - 1](name)
    quads._remesh, quads._halves = fake, lambda *a: None
    try: yield asked
    finally: quads._remesh, quads._halves = real


def good(name): return quad_ball(name)


def short(name, by=.03):                                   # a cap of the ball is missing: a part not followed, deeper with `by`
    def flatten(bm):
        for v in bm.verts:
            if v.co.z > .1 - by: v.co.z = .1 - by
    return quad_ball(name, move=flatten)


def spiked(name):
    def pull(bm): max(bm.verts, key=lambda v: v.co.x).co.x += .05
    return quad_ball(name, move=pull)


@case('fault: the choice between tries: a mesh that holds together first, then least lost and least standing off, then least crossing')
def _():
    base = dict(missed=(1.0, 2.0), added=1.0, lost=0.0, crossing=0, loose=0, open_=0)
    s = lambda **k: quads._score(**{**base, **k})
    expect(s(loose=1) > s(lost=.5, added=30), 'a cut mesh beat a poor whole one'); expect(s(open_=4) > s(lost=.5), 'an open one beat a closed one')
    expect(s(added=21, lost=.001) > s(added=4.6, lost=.03), 'a spike of a fifth of the size was kept for a few points less lost')
    expect(s(lost=.06) > s(lost=.01), 'more lost won'); expect(s(crossing=9) > s(), 'crossing won'); expect(s(missed=(3.0, 2.0)) > s(), 'the larger p99 won')
    expect(s(added=1.9) == s(added=.1), 'what stands off under the line should not count')
    e = lambda **k: quads._enough(**{**dict(lost_parts=[], added=1.0, crossing=0, loose=0, open_=0), **k})
    expect(e() and not e(lost_parts=[1]) and not e(added=3) and not e(crossing=2) and not e(loose=1) and not e(open_=1), 'what ends the trying')


@case('fault: tries go on while something is lost or stands off, and the best is kept, not the first, the worst or the last')
def _():
    o = quad_ball('sculpt', cuts=31)
    with stand_in(good) as asked: r = quads.skin(o, 2000, quiet=True)
    expect(r['tries'] == 1 and len(asked) == 1, f'{r["tries"]} tries for a sound first one')
    for makers in ((short, good, spiked), (spiked, good, short)):
        with stand_in(*makers): r = quads.skin(o, 2000, quiet=True)
        expect(r['tries'] == 2 and r['missed']['max_mm'] < 2 and r['stray']['max_mm'] < 2, f'{r["tries"]} tries, kept {r["missed"]}')
    with stand_in(lambda n: short(n, .05), lambda n: short(n, .02), lambda n: short(n, .04)) as asked: r = quads.skin(o, 2000, quiet=True)
    expect(r['tries'] == 5 and 15 < r['missed']['max_mm'] < 25, f'{r["tries"]} tries, kept the one {r["missed"]["max_mm"]:.0f} mm short')
    expect(flagged(r['notes'], 'is the best of 5 tries') and any(n.severity == 'must fix' and 'not followed' in n for n in r['notes']), str(r['notes']))


@case('fault: tries= limits the work, a line is printed for each, and faces or tries that make no sense are refused')
def _():
    o = quad_ball('sculpt', cuts=31); said = io.StringIO()
    with stand_in(short) as asked, contextlib.redirect_stdout(said): r = quads.skin(o, 2000, tries=3)
    expect(r['tries'] == 3 and len(asked) == 3 and said.getvalue().count('  try ') == 3, f'{r["tries"]} tries: {said.getvalue()}')
    for faces, tries in ((0, 5), (-5, 5), (100, 0)):
        try: quads.skin(o, faces, tries=tries, quiet=True)
        except ValueError as e: expect('at least' in str(e), str(e))
        else: raise AssertionError(f'faces={faces}, tries={tries} was taken')


def pieces(o): return len(quads._loose(o.data))


@case('fault: a bar across the middle is never cut in two by symmetric=True, and a skin that could not be sewn is said to be lopsided')
def _():
    import build as b
    o = b.blob('dumbbell', [((-.12, 0, 0), .06), ((.12, 0, 0), .06)] + [((x / 200, 0, 0), .008) for x in range(-20, 21)], voxel=.002)
    r = quads.skin(o, 1500, symmetric=True, quiet=True)
    expect(pieces(r['low']) == 1 and r['pieces'] == 0 and quads._open_edges(r['low'].data) == 0, f'{pieces(r["low"])} pieces: {r["notes"]}')
    expect(r['symmetric'] or flagged(r['notes'], 'not symmetric'), str(r['notes']))
    expect(not [p for p in r['low'].data.polygons if all(abs(r['low'].data.vertices[i].co.x) < 1e-6 for i in p.vertices)], 'faces lie in the mirror plane')
    real = quads._sew; quads._sew = lambda me: False                # as when no try can be sewn
    try: r = quads.skin(quad_ball('unsewn'), 300, symmetric=True, quiet=True, tries=1)
    finally: quads._sew = real
    expect(not r['symmetric'] and flagged(r['notes'], 'not symmetric'), f'{r["symmetric"]} {r["notes"]}')


def halves(name, gap):
    """A quad ball cut at the middle, the halves `gap` apart and left unsewn, as QuadriFlow leaves them."""
    def part(bm):
        bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if all(abs(v.co.x) < 1e-6 for v in e.verts)])
        for v in bm.verts:
            if abs(v.co.x) < 1e-6: v.co.x = gap if sum(x.calc_center_median().x for x in v.link_faces) > 0 else -gap
    return quad_ball(name, cuts=11, move=part)


@case('what is thinner than three quads is thickened before QuadriFlow, and what is thick is left')
def _():
    def wide(o, amount):
        me = o.data.copy(); quads._thicken(me, amount, .01, .004); z = max(v.co.z for v in me.vertices) - min(v.co.z for v in me.vertices); bpy.data.meshes.remove(me); return z
    thin = quad_ball('thin', cuts=31)
    for v in thin.data.vertices: v.co.z *= .04
    thin.data.update(); expect(wide(thin, .3) > .0105, f'a plate of 8 mm stayed {wide(thin, .3) * 1000:.1f} mm')
    near = quad_ball('near', cuts=31)
    for v in near.data.vertices: v.co.z *= .14                                          # 28 mm, just under three quads: hardly at all
    near.data.update(); expect(wide(near, .3) < .030, f'a plate of 28 mm became {wide(near, .3) * 1000:.1f} mm')
    thick = quad_ball('thick', cuts=31); expect(abs(wide(thick, .3) - .2) < .0005, f'a ball of 20 cm became {wide(thick, .3) * 1000:.1f} mm')


@case('halves that meet are welded and halves that are apart are bridged with quads; a half with no twin is not sewn')
def _():
    for gap in (0, .006):
        o = halves(f'h{gap}', gap); n = len(o.data.polygons); ok = quads._sew(o.data)
        expect((len(o.data.polygons) > n) == (gap > 0), f'gap {gap}: {n} faces, then {len(o.data.polygons)}; a gap is bridged, not dragged shut')
        bm = bmesh.new(); bm.from_mesh(o.data); wrong = sum(len(e.link_faces) == 2 and not e.is_contiguous for e in bm.edges); bm.free()
        expect(not wrong, f'gap {gap}: {wrong} edges between faces turned opposite ways')
        expect(ok and pieces(o) == 1 and quads._open_edges(o.data) == 0 and all(len(p.vertices) == 4 for p in o.data.polygons), f'gap {gap}: {ok}, {pieces(o)} pieces')
    o = halves('odd', 0); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[x for x in bm.faces if x.calc_center_median().x > 0 and x.calc_center_median().z > .05], context='FACES'); bm.to_mesh(o.data); bm.free()
    expect(not quads._sew(o.data), 'a half that is cut short was called sewn')


def holed(name):
    def open_(bm): bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.faces[0]], context='FACES_ONLY')
    return quad_ball(name, move=open_)


def poked(name):
    def poke(bm): bm.faces.ensure_lookup_table(); bmesh.ops.poke(bm, faces=[bm.faces[0]])
    return quad_ball(name, move=poke)


def folded(name):
    def fold(bm): v = max(bm.verts, key=lambda v: v.co.z); v.co.z = -.13
    return quad_ball(name, move=fold)


def doubled(name):
    def two(bm): bmesh.ops.duplicate(bm, geom=bm.faces[:1] + [])
    def second(bm):
        made = bmesh.ops.create_cube(bm, size=.01)['verts']
        for v in made: v.co.x += .1
    return quad_ball(name, move=second)


@case('fault: open edges, faces that are not quads, faces that cross and pieces too many are each said of the result')
def _():
    o = quad_ball('sculpt', cuts=31)
    for maker, words in ((holed, 'are open'), (poked, 'are not quads'), (folded, 'pass through others'), (doubled, 'more pieces')):
        with stand_in(maker): r = quads.skin(o, 2000, quiet=True)
        expect(flagged(r['notes'], words), f'{maker.__name__}: {r["notes"]}')
    with stand_in(good): r = quads.skin(o, 2000, quiet=True)
    expect(not r['notes'], f'a sound one: {r["notes"]}')


@case('a skin stands where the sculpt stands; the selection, the active object and the meshes of the file are as before, also when it raises')
def _():
    o = quad_ball('sculpt', cuts=31); o.location = (1, -2, .5); other = quad_ball('other'); bpy.context.view_layer.update()
    for x in bpy.context.view_layer.objects: x.select_set(False)
    other.select_set(True); bpy.context.view_layer.objects.active = other; before = len(bpy.data.meshes)
    r = quads.skin(o, 600, quiet=True); low = r['low']
    expect((low.matrix_world.translation - o.matrix_world.translation).length < 1e-5, f'the skin stands at {tuple(low.matrix_world.translation)}')
    expect(bpy.context.view_layer.objects.active == other and list(bpy.context.selected_objects) == [other], 'the selection was changed')
    expect(len(bpy.data.meshes) == before + 1, f'{len(bpy.data.meshes) - before - 1} working meshes left in the file')
    real = quads._sound
    def fails(*a, **k): raise ValueError('planted')
    quads._sound = fails
    try:
        before = len(bpy.data.meshes)
        try: quads.skin(o, 600, quiet=True)
        except RuntimeError as e: expect('planted' in str(e), str(e))
        else: raise AssertionError('it did not raise')
    finally: quads._sound = real
    expect(len(bpy.data.meshes) == before, f'{len(bpy.data.meshes) - before} meshes left after a failure')
    expect(bpy.context.view_layer.objects.active == other and list(bpy.context.selected_objects) == [other], 'the selection was changed by a failure')


def tube(name, cuts=20):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=False, segments=64, radius1=.06, radius2=.04, depth=.3)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > .1], cuts=cuts, use_grid_fill=True); return obj(name, bm)


@case('fault: a single-walled sleeve is refused with the way to go and its size; with a thickness it is skinned')
def _():
    o = tube('sleeve')
    try: quads.skin(o, 1500, quiet=True)
    except ValueError as e: expect('Solidify' in str(e) and '120 mm across' in str(e), str(e))
    else: raise AssertionError('a sleeve was plugged')
    o.modifiers.new('s', 'SOLIDIFY').thickness = .008; r = quads.skin(o, 2500, quiet=True); expect(r['holes'] == 0, str(r['openings']))


@case('fault: compare measures in millimetres whatever the unit of the scene, where the objects stand, and leaves nothing behind')
def _():
    a, b_ = quad_ball('a', .1), quad_ball('b', .11); n = len(bpy.data.meshes)
    r = quads.compare(a, b_, quiet=True); expect(8 < r['missed']['max_mm'] < 12 and len(bpy.data.meshes) == n, f'{r["missed"]}, {len(bpy.data.meshes) - n} meshes left')
    unit = bpy.context.scene.unit_settings; unit.scale_length = .01
    try: r = quads.compare(a, b_, quiet=True); expect(.08 < r['missed']['max_mm'] < .12, f'units: {r["missed"]}')
    finally: unit.scale_length = 1.0
    c = quad_ball('c', .1); c.location.x = .02; bpy.context.view_layer.update(); r = quads.compare(c, a, quiet=True)
    expect(15 < r['missed']['max_mm'] < 25, f'where it stands was not counted: {r["missed"]}')


@case('fault: p99 is not the median, and a part 2 % of the size out of reach is a lost one, a must fix only from 3 %')
def _():
    def tip(h):
        o = quad_ball('s', cuts=63)
        for v in o.data.vertices:
            d = math.hypot(v.co.x, v.co.y)
            if v.co.z > 0 and d < .03: v.co.z += h * (1 - d / .03)
        o.data.update(); return o
    low = quad_ball('l', cuts=63); r = quads.compare(low, tip(.005), quiet=True); expect(r['lost'] and any(n.severity == 'should fix' and 'not followed' in n for n in r['notes']), f'{r["lost"]}, {r["notes"]}')
    r = quads.compare(low, tip(.02), quiet=True); expect(any(n.severity == 'must fix' and 'not followed' in n for n in r['notes']), str(r['notes']))
    expect(r['missed']['p99_mm'] > 3 and r['missed']['max_mm'] > r['missed']['p99_mm'], f'{r["missed"]}')


@case('many small patches are counted together, not one part each')
def _():
    x = lambda far, points: {'centre': (0, 0, 0), 'size_mm': 5, 'far_mm': far, 'far_percent': 2.5, 'points': points}
    n = quads._told({'lost': [x(9, 400)] + [x(3, 4)] * 22, 'stray': {'max_percent': 0, 'max_mm': 0}}, 'low', 'high')
    expect(len(n) == 1 and '1 part of high' in n[0] and '22 small patches' in n[0], str(n))


# ------------------------------------------------------------------ retopology by hand: where the plane is, and what is put back
@case('fault: setup mirrors through the sculpt\'s own origin, turned as it is, takes middle=, and says when the sides do not match')
def _():
    o = bumped()
    for v in o.data.vertices:
        if v.co.x > .06: v.co.x *= 1.6
    o.location = (.5, .2, 0); o.rotation_euler = (0, 0, math.radians(40)); bpy.context.view_layer.update()
    said = io.StringIO()
    with contextlib.redirect_stdout(said): low = retopo.setup(o)
    expect((low.matrix_world.translation - o.matrix_world.translation).length < 1e-5, f'the plane is at {tuple(low.matrix_world.translation)}')
    expect(low.matrix_world.to_quaternion().rotation_difference(o.matrix_world.to_quaternion()).angle < 1e-4, 'the plane is not turned with the sculpt')
    expect('not the same on both sides' in said.getvalue(), said.getvalue())
    off = retopo.setup(o, middle=.02, quiet=True)
    expect(abs((o.matrix_world.inverted() @ off.matrix_world.translation).x - .02) < 1e-5, 'middle= was not taken')
    said = io.StringIO()
    with contextlib.redirect_stdout(said): retopo.setup(bumped('even'))
    expect('not the same' not in said.getvalue(), said.getvalue())


@case('fault: finish puts the snap settings and the colour back, a second finish says it is done, and a sculpt left out of the view is refused')
def _():
    ts = bpy.context.scene.tool_settings; ts.use_snap = False; ts.snap_elements_base = {'VERTEX'}; ts.snap_elements_individual = set()
    o = bumped(); low = drawn(o); retopo.finish(low, quiet=True)
    expect(not ts.use_snap and ts.snap_elements_base == {'VERTEX'} and tuple(low.color) == (1, 1, 1, 1), f'{ts.use_snap}, {ts.snap_elements_base}, {tuple(low.color)}')
    try: retopo.finish(low, quiet=True)
    except ValueError as e: expect('finished already' in str(e), str(e))
    else: raise AssertionError('finished twice')
    col = bpy.data.collections.new('off'); bpy.context.scene.collection.children.link(col); s = bumped('hidden'); bpy.context.scene.collection.objects.unlink(s); col.objects.link(s)
    bpy.context.view_layer.layer_collection.children['off'].exclude = True; bpy.context.view_layer.update(); n = len(bpy.data.objects)
    try: retopo.setup(s)
    except ValueError as e: expect('left out of the view layer' in str(e), str(e))
    else: raise AssertionError('set up on a sculpt that is left out')
    expect(len(bpy.data.objects) == n, 'a half-made object stayed')


@case('fault: finish removes the preview and does not apply it, takes subdivide= and offset=, and leaves a sharer of the mesh alone')
def _():
    o = bumped(); low = drawn(o); n = len(low.data.polygons); r = retopo.finish(low, quiet=True); expect(r['faces'] == 2 * n, f'{n} faces drawn, {r["faces"]} after')
    r = retopo.finish(drawn(o), subdivide=2, quiet=True); expect(r['faces'] == 32 * n, f'subdivide=2: {r["faces"]}')
    low = drawn(o); retopo.finish(low, offset=.004, quiet=True); tree = quads._tree(o.data)
    far = sorted(tree.find_nearest(v.co)[3] for v in low.data.vertices); expect(.0035 < far[len(far) // 2] < .0045, f'offset: {far[len(far) // 2] * 1000:.2f} mm')
    low = drawn(o); twin = bpy.data.objects.new('twin', low.data); bpy.context.scene.collection.objects.link(twin); was = [tuple(v.co) for v in twin.data.vertices]
    retopo.finish(low, quiet=True); expect([tuple(v.co) for v in twin.data.vertices] == was, 'the other object of the mesh was changed')


@case('setup puts its quad on a sculpt that stands away from the origin')
def _():
    o = bumped(); o.location = (2, 3, 1)
    for v in o.data.vertices: v.co.y += .5; v.co.z += .4                  # and its mesh does not sit round its origin
    o.data.update(); bpy.context.view_layer.update(); low = retopo.setup(o, quiet=True); bpy.context.view_layer.update()
    P = [low.matrix_world @ v.co for v in low.data.vertices]
    expect(all(abs(p.x - 2) < .03 and p.y < 3.42 and abs(p.z - 1.4) < .03 for p in P), f'{P}')


# ------------------------------------------------------------------ the checks: what is sound is left, what is not is named
@case('no finding above a note on the kit\'s coat, shirt, trousers and an open jacket, or on a posed rig')
def _():
    b = f.body(height=1.6, heads=6); light = f.retopo(b)
    coat = lambda p: .74 < p.z < 1.33 and abs(p.x) < .36
    for name, where in (('coat', coat), ('shirt', lambda p: .9 < p.z < 1.3 and abs(p.x) < .28), ('trousers', lambda p: p.z < .85), ('jacket', lambda p: coat(p) and not (abs(p.x) < .06 and p.y < 0))):
        g = f.garment(light.mesh, where, .012, name=name); n = [x for x in mesh_check.retopology(g, quiet=True) if x.severity != 'note']
        expect(not n, f'{name}: {n}')
    rig = motion.rig('rig', b.bones); m = light.mesh; m.modifiers.new('a', 'ARMATURE').object = rig; motion.bind_auto(m, rig)
    bone = rig.pose.bones['upper arm.L']; bone.rotation_mode = 'XYZ'; bone.rotation_euler = (1.2, 0, 0)
    n = [x for x in mesh_check.retopology(m, rig, quiet=True) if x.severity != 'note']; expect(not n, f'posed: {n}')


@case('fault: a joint is held where the rig is posed, and a rig with no joint known by name is said')
def _():
    o = star(5, 'posed'); rig = motion.rig('r', {'upper arm.L': ((-.3, 0, -.01), (.08, 0, -.01), None), 'forearm.L': ((.08, 0, -.01), (.3, 0, -.01), 'upper arm.L')})
    bpy.context.view_layer.update()
    expect(mesh_check.topology(o, rig, quiet=True)['on joint'] == 0, 'a joint under the rim held the pole in the middle')
    b = rig.pose.bones['upper arm.L']; b.location = b.bone.matrix_local.to_3x3().inverted() @ Vector((-.08, 0, -.02))
    expect(mesh_check.topology(o, rig, quiet=True)['on joint'] == 1, 'the posed joint was not found')
    odd = motion.rig('odd', {'lid': ((0, 0, 0), (0, .1, 0), None)}); t = mesh_check.topology(o, odd, quiet=True); expect(flagged(t['notes'], 'no joints known by name'), str(t['notes']))


@case('the limbs of common rigs are known by name')
def _():
    for name, word in (('J_Bip_L_UpperArm', 'upperarm'), ('J_Bip_R_LowerLeg', 'lowerleg'), ('L_UpperArm', 'upperarm'), ('upperarm_l', 'upperarm'), ('lowerarm_r', 'lowerarm'), ('mixamorig:LeftForeArm', 'forearm'),
                       ('DEF-shin.R', 'shin'), ('Bip01_L_UpperArm', 'upperarm'), ('upperarm01.L', 'upperarm'), ('LeftLeg', 'leg')):
        expect(mesh_check._bone_word(name) == word, f'{name} -> {mesh_check._bone_word(name)}')


@case('loops are counted on a rig of Unreal or VRoid names that stands elsewhere, with its mesh')
def _():
    b = f.body(height=1.6, heads=6); light = f.retopo(b)
    names = {'upper arm': 'UpperArm', 'forearm': 'LowerArm', 'thigh': 'UpperLeg', 'shin': 'LowerLeg'}
    rig = motion.rig('vrm', {f'J_Bip_{n[-1]}_{names[n.split(".")[0]]}': (h, t, None) for n, (h, t, p) in b.bones.items() if n.split('.')[0] in names})
    rig.location = light.mesh.location = (2, 1, 0); bpy.context.view_layer.update()
    r = fc.loops(light.mesh, rig, quiet=True); expect(len(r['rings']) == 8 and min(r['rings'].values()) >= 3, f'{r}')


def fold(name, angle, long=1.0, scale=(1, 1, 1)):
    """Two smooth strips that meet along one edge, turned by `angle` there: `long` is the length of the edge against the size."""
    a = math.radians(angle); bm = bmesh.new(); L = .2 * long
    V = [bm.verts.new(p) for p in ((-.2, 0, 0), (0, 0, 0), (.2 * math.cos(a), 0, .2 * math.sin(a)), (-.2, L, 0), (0, L, 0), (.2 * math.cos(a), L, .2 * math.sin(a)))]
    bm.faces.new((V[0], V[1], V[4], V[3])); bm.faces.new((V[1], V[2], V[5], V[4])); o = obj(name, bm); o.scale = scale; bpy.context.view_layer.update(); return o


@case('fault: a hard turn is judged at the object\'s scale, from 80 degrees, and from 0.3 times the size in length')
def _():
    expect(mesh_check.corners(fold('right', 85), quiet=True), 'an 85 degree turn passed')
    expect(not mesh_check.corners(fold('gentle', 60), quiet=True), 'a 60 degree turn was reported')
    expect(mesh_check.corners(fold('steep', 60, long=2.0, scale=(1, 1, 4)), quiet=True), 'stretched to a steep turn and passed')
    expect(not mesh_check.corners(fold('short', 90, long=.08), quiet=True), 'a short corner was reported')


@case('fault: a pole on an edge creased by hand is said, and a mesh that is only centred is not taken as mirrored')
def _():
    o = star(5, 'creased'); a = o.data.attributes.new('crease_edge', 'FLOAT', 'EDGE'); a.data[next(e.index for e in o.data.edges if 0 in e.vertices)].value = 1
    expect(mesh_check.topology(o, quiet=True)['on crease'] == 1, 'a creased edge was not seen')
    o = ball('lopsided', segments=32); bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if all(abs(v.co.x) < 1e-6 for v in e.verts)])
    for v in bm.verts:
        if abs(v.co.x) < 1e-6: v.co.x = .0002 if sum(x.co.x for x in (e.other_vert(v) for e in v.link_edges)) > 0 else -.0002
        elif v.co.x > 0: v.co.y *= 1.3
    bm.to_mesh(o.data); bm.free()
    expect(not mesh_check.middle(o, quiet=True), 'a lopsided mesh was taken as mirrored')
    n = mesh_check.middle(o, mirrored=True, quiet=True); expect(flagged(n, 'up to 0.40 mm'), f'the gap in mm: {n}')


@case('fault: retopology holds the middle line and the corners too, and an open middle is a must fix only for what is said to be mirrored')
def _():
    o = fold('f', 90); expect(flagged(mesh_check.retopology(o, quiet=True), 'normal map'), 'corners are not asked')
    o = ball('slit', segments=32); bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if all(abs(v.co.x) < 1e-6 for v in e.verts)])
    for v in bm.verts:
        if abs(v.co.x) < 1e-6: v.co.x = .0002 if sum(x.co.x for x in (e.other_vert(v) for e in v.link_edges)) > 0 else -.0002
    bm.to_mesh(o.data); bm.free()
    expect(flagged(mesh_check.retopology(o, quiet=True), 'middle line'), 'the middle line is not asked')
    expect([n.severity for n in mesh_check.middle(o, quiet=True)] == ['note'], 'unasked it may be a front opening')
    expect([n.severity for n in mesh_check.middle(o, mirrored=True, quiet=True)] == ['must fix'], 'said to be mirrored')


@case('fault: flatness reads a picture as it is now, counts only what the UVs cover, and draws its line at a quarter')
def _():
    img = painted('later', .05); path = os.path.join(OUT, 'retopo', 'later.png'); os.makedirs(os.path.dirname(path), exist_ok=True)
    img.filepath_raw = path; img.file_format = 'PNG'; img.save()
    img.pixels.foreach_set([.9, .5, .7, 1] * (64 * 64)); img.update()
    expect(u.flatness(img, quiet=True)['share'] > .9, 'the old file was read')
    share = [u.flatness(painted('angle', 1.0), angle=a, quiet=True)['share'] for a in (20, 80)]; expect(share[0] > .9 and share[1] < .1, f'{share}')
    r = u.flatness(painted('third', .35), quiet=True); expect(flagged(r['notes'], 'leans'), str(r))
    low = grid('half', 1, 1); uv = low.data.uv_layers.active or low.data.uv_layers.new()
    for d, p in zip(uv.uv, ((0, .5), (1, .5), (1, 1), (0, 1))): d.vector = p
    r = u.flatness(painted('under', .5), low, quiet=True); expect(r['share'] < .05, f'pixels outside the UVs were counted: {r}')



# ------------------------------------------------------------------ the second review round
def sphere_(name, sub=5, r=.1):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r); return obj(name, bm)


def signed(me):
    bm = bmesh.new(); bm.from_mesh(me); v = bm.calc_volume(signed=True); bm.free(); return v


def texts(notes, *words): return [n for n in notes if all(w in str(n) for w in words)]


@case('a sculpt with a beak comes out symmetric and the right way out')
def _():
    o = sphere_('beak')
    for v in o.data.vertices: v.co.y -= .05 * max(0, 1 - (v.co - Vector((0, -.1, 0))).length / .04)
    r = quads.skin(o, 1200, symmetric=True, quiet=True)
    expect(r['symmetric'] and signed(r['low'].data) > 0, f'symmetric {r["symmetric"]}, volume {signed(r["low"].data)}')


@case('a bar across the middle is sewn: the lids over the halves are taken out')
def _():
    bm = bmesh.new()
    for x in (-.12, .12):
        for v in bmesh.ops.create_icosphere(bm, subdivisions=5, radius=.06)['verts']: v.co.x += x
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=.008, radius2=.008, depth=.2, matrix=Matrix.Rotation(math.pi / 2, 4, 'Y'))
    o = obj('dumbbell', bm); m = o.modifiers.new('r', 'REMESH'); m.mode, m.voxel_size = 'VOXEL', .002
    r = quads.skin(o, 1500, symmetric=True, quiet=True)
    expect(r['symmetric'] and not r['pieces'] and signed(r['low'].data) > 0, f'{r["symmetric"]} {r["pieces"]}')


@case('a hole far from the middle is not bridged into a tube')
def _():
    o = halves('far', 0.0); bm = bmesh.new(); bm.from_mesh(o.data)
    one = max(bm.faces, key=lambda f: f.calc_center_median().x); c = one.calc_center_median()
    two = min(bm.faces, key=lambda f: (f.calc_center_median() - Vector((-c.x, c.y, c.z))).length)        # its mirror image: a hole in each half, alike
    bmesh.ops.delete(bm, geom=[one, two], context='FACES_ONLY'); bm.to_mesh(o.data); bm.free()
    n = len(o.data.polygons); ok = quads._sew(o.data)
    expect(not ok and len(o.data.polygons) <= n, f'sewn {ok}, {n} faces then {len(o.data.polygons)}')


@case('a turned skin is thrown away')
def _():
    o = sphere_('turned'); real = quads._volume
    quads._volume = lambda me: -1.0
    try: said = ''; quads.skin(o, 500, quiet=True, tries=1)
    except RuntimeError as e: said = str(e)
    finally: quads._volume = real
    expect('inside out' in said, f'{said!r}')


@case('beads that stand apart are counted as the sculpt has them, and melting them is said')
def _():
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=.1)
    for v in bmesh.ops.create_icosphere(bm, subdivisions=3, radius=.012)['verts']: v.co.x += .1135
    o = obj('bead', bm); me = quads._evaluated(o); expect(quads._wanted(me, .2) == 2, f'{quads._wanted(me, .2)}')
    bm = bmesh.new(); bm.from_mesh(me)
    for v in bmesh.ops.create_icosphere(bm, subdivisions=3, radius=.03)['verts']: v.co.x -= .1
    bm.to_mesh(me); bm.free(); expect(quads._wanted(me, .2) == 2, 'a piece that runs into the ball is part of it')
    bpy.data.meshes.remove(me)
    r = quads.skin(o, 150, quiet=True, tries=1)
    expect(r['melted'] == 1 and texts(r['notes'], 'melted together'), f'{r["melted"]} {r["notes"]}')
    expect(quads._score((0, 0), 0, 0, 0, 0, 0, melted=0) < quads._score((0, 0), 0, 0, 0, 0, 0, melted=1), 'the right number of pieces wins')
    expect(not quads._enough([], 0, 0, 0, 0, melted=1), 'melted is not enough')
    expect(quads._score((0, 0), 0, 0, 0, 0, 0) < quads._score((0, 0), 0, .1, 0, -2, 0), 'fewer pieces than the rough skin is no merit')
    expect(quads._score((0, 0), 0, 0, 0, 0, 0, narrow=.9) < quads._score((0, 0), 0, .01, 0, 0, 0), 'a lost part is worse than a narrow one')


@case('compare says an opening that the light mesh closes, and a spike over it')
def _():
    def tube(name, caps):
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=caps, segments=64, radius1=.06, radius2=.06, depth=.3)
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > .1], cuts=20, use_grid_fill=True); return obj(name, bm)
    high = tube('high', False)
    said = quads.compare(tube('same', False), high, quiet=True)['notes']; expect(not said, f'{said}')
    said = quads.compare(tube('plugged', True), high, quiet=True)['notes']; expect(texts(said, 'closes 2 openings'), f'{said}')
    o = tube('spiked', True); bm = bmesh.new(); bm.from_mesh(o.data)
    top = max((f for f in bm.faces if len(f.verts) > 4), key=lambda f: f.calc_center_median().z)
    tip = bmesh.ops.poke(bm, faces=[top])['verts'][0]; tip.co.z += .1; bm.to_mesh(o.data); bm.free()
    r = quads.compare(o, high, quiet=True); expect(r['stray']['max_mm'] > 50, f'{r["stray"]}')


@case('a blade that came back narrow is named with its widths')
def _():
    def blade(name, w):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=40, use_grid_fill=True)
        for v in bm.verts: v.co.x *= w; v.co.y *= .006; v.co.z *= .8
        return obj(name, bm)
    high = blade('sharp', .05)
    r = quads.compare(blade('fine', .049), high, quiet=True); expect(not r['narrow'], f'{r["narrow"]}')
    r = quads.compare(blade('tip', .002), blade('fine tip', .008), quiet=True); expect(not r['narrow'], f'6 mm of 800 is no narrowed part: {r["narrow"]}')
    r = quads.compare(blade('worn', .03), high, quiet=True); w = r['narrow'][0] if r['narrow'] else None
    expect(w and abs(w['was_mm'] - 50) < 5 and abs(w['is_mm'] - 30) < 5 and texts(r['notes'], 'mm wide')[0].severity == 'should fix', f'{r["narrow"]} {r["notes"]}')
    r = quads.compare(blade('thin', .018), high, quiet=True); expect(texts(r['notes'], 'mm wide') and texts(r['notes'], 'mm wide')[0].severity == 'must fix', f'{r["notes"]}')


@case('a small opening is closed only while it is small beside the thing')
def _():
    o = quad_ball('lid', move=lambda bm: bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z > .08], context='FACES'))
    me = quads._evaluated(o)
    try: quads._solid(me, 'lid', False, Matrix(), 1000, 12); said = ''
    except ValueError as e: said = str(e)
    bpy.data.meshes.remove(me); expect('wide opening' in said, f'{said!r}')


@case('a thing of two millimetres gets its skin')
def _():
    bpy.ops.mesh.primitive_torus_add(major_radius=.001, minor_radius=.00025, major_segments=64, minor_segments=24); o = bpy.context.object
    r = quads.skin(o, 6000, quiet=True, tries=1)
    expect(r['faces'] > 200 and r['missed']['max_percent'] < 3, f'{r["faces"]} {r["missed"]}')


@case('never more faces than asked, and the mode is put back')
def _():
    o = sphere_('over', 5); 
    for n in (400, 500, 1200):
        low = quads.remesh(o, n, method='quadriflow', quiet=True); expect(len(low.data.polygons) <= n, f'{len(low.data.polygons)} of {n}')
    o = sphere_('budget'); bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
    r = quads.skin(o, 700, quiet=True, tries=1); mode = bpy.context.object.mode; bpy.ops.object.mode_set(mode='OBJECT')
    expect(r['faces'] <= 700 and len(r['low'].data.polygons) <= 700 and mode == 'EDIT', f'{r["faces"]} {mode}')


@case('a try with thin parts thickened is among them')
def _(): expect(any(thick for _, thick in quads.TRIES) and any(not thick for _, thick in quads.TRIES), f'{quads.TRIES}')


@case('stopped by hand, skin leaves no working meshes behind')
def _():
    o = sphere_('stop'); before = (set(bpy.data.objects), set(bpy.data.meshes)); real = quads._halves
    def stop(*a): raise KeyboardInterrupt
    quads._halves = stop
    try: quads.skin(o, 300, quiet=True, tries=1)
    except KeyboardInterrupt: pass
    finally: quads._halves = real
    expect((set(bpy.data.objects), set(bpy.data.meshes)) == before, f'{set(bpy.data.objects) - before[0]} {set(bpy.data.meshes) - before[1]}')


@case('a slit down the middle is said however wide, and a front opening is not')
def _():
    for gap in (.0015, .005):
        r = retopo.finish(drawn(bumped(), gap=gap), quiet=True)
        expect(texts(r['notes'], 'middle line') and texts(r['notes'], 'middle line')[0].severity == 'must fix' and texts(r['notes'], 'open'), f'gap {gap}: {r["notes"]}')
    o = halves('apart', .004)
    got = mesh_check.retopology(o, quiet=True, mirrored=True); expect(texts(got, 'middle line') and texts(got, 'middle line')[0].severity == 'must fix', f'{got}')
    expect(texts(mesh_check.middle(o, quiet=True), 'middle line')[0].severity == 'note', 'unasked it is a note')
    cuffs = quad_ball('cuffs', move=lambda bm: bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.calc_center_median().x) > .085], context='FACES'))
    expect(not mesh_check.middle(cuffs, mirrored=True, quiet=True), f'{mesh_check.middle(cuffs, mirrored=True, quiet=True)}')


@case('retopology says a turned face, a hole, a doubled face and an inward skin')
def _():
    def broken(name, what):
        o = quad_ball(name); bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
        if what == 'turned': bm.faces[0].normal_flip()
        if what == 'hole': bmesh.ops.delete(bm, geom=[bm.faces[0]], context='FACES_ONLY')
        if what == 'doubled': bmesh.ops.duplicate(bm, geom=[bm.faces[0]])
        if what == 'inward': bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.to_mesh(o.data); bm.free(); return o
    expect(not mesh_check.retopology(broken('clean', ''), quiet=True), f'{mesh_check.retopology(broken("clean2", ""), quiet=True)}')
    for what, word in (('turned', 'opposite'), ('hole', 'open edges'), ('doubled', 'another face'), ('inward', 'inward')):
        got = mesh_check.retopology(broken(what, what), quiet=True); expect(got, f'{what}: sound')


@case('a thin board has its corners said as a note, a crate as a should fix')
def _():
    def box(name, x, y, z):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
        for v in bm.verts: v.co.x *= x; v.co.y *= y; v.co.z *= z
        return obj(name, bm)
    got = mesh_check.corners(box('top', 1.2, .7, .03), quiet=True); expect(got and any(n.severity == 'note' for n in got), f'{got}')
    got = mesh_check.corners(box('crate', 1, 1, 1), quiet=True); expect([n.severity for n in got] == ['should fix'], f'{got}')
    slab = box('slab', 1, 1, .1); bm = bmesh.new(); bm.from_mesh(slab.data); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .5], cuts=60, use_grid_fill=True); bm.to_mesh(slab.data); bm.free()
    got = mesh_check.corners(slab, quiet=True); expect([n.severity for n in got] == ['should fix'], f'a slab a tenth thick is no rim: {got}')


@case('the second half of a Rigify limb is no joint, and limbs not found are named')
def _():
    def rig(name, bones):
        a = bpy.data.armatures.new(name); o = bpy.data.objects.new(name, a); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode='EDIT'); made = {}
        for n, parent, h, t in bones:
            b = a.edit_bones.new(n); b.head, b.tail = h, t; b.parent = made.get(parent); made[n] = b
        bpy.ops.object.mode_set(mode='OBJECT'); return o
    o = rig('rigify', [('DEF-upper_arm.L', None, (0, 0, 1), (.1, 0, 1)), ('DEF-forearm.L', 'DEF-upper_arm.L', (.1, 0, 1), (.2, 0, 1)), ('DEF-forearm.L.001', 'DEF-forearm.L', (.2, 0, 1), (.3, 0, 1))])
    joints = mesh_check._joint_points(o); expect(len(joints) == 1, f'{joints}')
    missing = mesh_check._unfound(joints); expect(missing == ['one elbow', 'knees', 'wrists', 'ankles'], f'{missing}')
    limbs = fc._limbs(o, ('forearm',)); arm = [v for k, v in limbs.items() if k.startswith('forearm')]
    expect(len(arm) == 1 and abs(arm[0][1].x - .3) < 1e-5, f'{arm}')
    got = mesh_check.topology(quad_ball('any'), o, quiet=True)['notes']; expect(texts(got, 'not known by name', 'knees'), f'{got}')
    got = fc.loops(sphere_('hidden', 3, 2.0), o, parts=('upper arm',), quiet=True); expect(got['rings'] and all(k.startswith('upper arm') for k in got['rings']), f'{got}')
    cyl = sphere_('arm', 3, .5); got = fc.loops(cyl, o, quiet=True)['notes']; expect(texts(got, 'not known by name') or texts(got, 'does not lie inside'), f'{got}')


@case('snap settings of before the first set-up come back after the last finish')
def _():
    ts = bpy.context.scene.tool_settings; ts.use_snap = False; ts.snap_elements_individual = {'FACE_NEAREST'}
    if 'retopo tools' in bpy.context.scene: del bpy.context.scene['retopo tools']
    o = bumped(); first = drawn(o); second = retopo.setup(o, quiet=True)
    retopo.finish(first, quiet=True); expect(ts.use_snap, 'another is still being drawn')
    bpy.data.objects.remove(second); retopo.finish(drawn(o), quiet=True)
    expect(not ts.use_snap and set(ts.snap_elements_individual) == {'FACE_NEAREST'}, f'{ts.use_snap} {set(ts.snap_elements_individual)}')


@case('setup refuses what cannot be drawn on, and finds a collection that is on')
def _():
    def said(f):
        try: f(); return ''
        except ValueError as e: return str(e)
    e = bpy.data.objects.new('nothing', None); bpy.context.scene.collection.objects.link(e); expect('no surface' in said(lambda: retopo.setup(e)), 'an empty')
    o = bumped(); o.hide_set(True); expect('hidden' in said(lambda: retopo.setup(o)), 'hidden'); o.hide_set(False)
    off, on = bpy.data.collections.new('off'), bpy.data.collections.new('on')
    for c in (off, on): bpy.context.scene.collection.children.link(c)
    for c in list(o.users_collection): c.objects.unlink(o)
    off.objects.link(o); on.objects.link(o); bpy.context.view_layer.layer_collection.children['off'].exclude = True
    low = retopo.setup(o, quiet=True); expect(low.users_collection[0] == on, f'{low.users_collection[0].name}')
    low.shape_key_add(name='Basis'); n = [tuple(v.co) for v in low.data.vertices]
    expect('shape keys' in said(lambda: retopo.finish(low)) and n == [tuple(v.co) for v in low.data.vertices], 'shape keys, before anything moved')


@case('the distance is said as a share of the size first')
def _():
    said = quads._say_compare({k: {'max_mm': 67448.9, 'p99_mm': 1, 'max_percent': 1.3, 'p99_percent': .1} for k in ('missed', 'added')}, 'a', 'b')
    expect(said.index('1.30 %') < said.index('mm'), said)

@case('finish says what is off the sculpt and what is not sound')
def _():
    o = bumped(); low = drawn(o); bm = bmesh.new(); bm.from_mesh(low.data); bm.verts.ensure_lookup_table()
    far = [f for f in bm.faces if f.calc_center_median().z > .04]; bmesh.ops.delete(bm, geom=far, context='FACES')
    bmesh.ops.poke(bm, faces=[max(bm.faces, key=lambda f: f.calc_center_median().x)]); bm.to_mesh(low.data); bm.free()
    got = retopo.finish(low, quiet=True)['notes']
    expect(texts(got, 'not followed') and texts(got, 'not all quads'), f'{got}')


@case('a skin takes its name, and says where it is farthest off')
def _():
    o = bumped(stalk=True); r = quads.skin(o, 300, name='mine', quiet=True, tries=1)
    expect(r['low'].name == 'mine', r['low'].name)
    low = quad_ball('short'); c = quads.compare(low, o, quiet=True); expect(Vector(c['worst']).z > .11, f'{c["worst"]}')


@case('setup takes preview and offset, and finish takes the wire off')
def _():
    o = bumped(); low = retopo.setup(o, preview=2, offset=.01, quiet=True)
    m = low.modifiers; expect(m['Preview'].levels == 2 and abs(m['Shrinkwrap'].offset - .01) < 1e-6, f'{m["Preview"].levels} {m["Shrinkwrap"].offset}')
    expect(m['Mirror'].merge_threshold < .001, f'{m["Mirror"].merge_threshold}')
    low = drawn(o); retopo.finish(low, quiet=True); expect(not low.show_wire and not low.show_in_front, 'wire left on')


@case('wrists and ankles are among the joints')
def _(): expect({'hand', 'foot', 'forearm', 'shin'} <= set(mesh_check.JOINTS), f'{mesh_check.JOINTS}')


main()
