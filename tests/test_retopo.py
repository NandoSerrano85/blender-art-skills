"""From a sculpt to a finished mesh: the staged quad skin (quads.skin, quads.compare), retopology set-up and finish (retopo), and the checks
of a light mesh (mesh_check.topology, corners, middle; figure_check.loops on any rig; uv_bake.flatness).

    python tests/test_retopo.py            (or)  blender -b -P tests/test_retopo.py
"""
import math, os

SECONDS = 60                                                   # about what this file takes on CI, for run.py --share

from harness import OUT, case, expect, flagged, main, metric, use

use('blender-textures', 'blender-modeling', 'blender-character-animation', 'blender-character-modeling')
import bpy, bmesh
from mathutils import Vector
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
    expect(r['added']['max_percent'] < 2.5 and r['missed']['max_percent'] < 2.5 and not r['lost'], f'the cap was measured as sculpt: {r["added"]}, {r["missed"]}')
    c = quads.compare(r['low'], o, quiet=True); expect(c['added']['max_percent'] < 2.5, f'compare counts the skin over the opening: {c["added"]}')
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
    t = mesh_check.topology(o, motion.rig('r', bones), quiet=True); expect(t['on joint'] == 1 and flagged(t['notes'], 'elbow'), str(t))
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
    r = u.flatness(painted('flat', .1), quiet=True); expect(abs(r['share'] - 10 / 64) < .1 and not r['notes'], str(r))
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


main()
