"""blender-environments: the ground is one surface that is fine where the camera stands and rises behind, the patch lies on it, layers follow
slope and height, copies obey their rules and stand on the ground, and environment_check names each fault that is put into a scene on purpose.
"""
import math
import numpy as np
from harness import case, expect, near, between, metric, flagged, main, use, out
use('blender-environments')
import bpy, bmesh
from mathutils import Matrix, Vector
import environment_check as ec, scene


def raises(f, text):
    try: f()
    except ValueError as e: expect(text in str(e), f'refused, but it says: {e}'); return
    raise AssertionError(f'nothing was refused; expected words with {text!r}')


def named(notes, text): expect(flagged(notes, text), f'nothing says {text!r}: {notes}')


def quiet(notes, text): expect(not flagged(notes, text), f'a false alarm with {text!r}: {notes}')


def co(o):
    v = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get('co', v); M = np.array(o.matrix_world); return v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


def mesh(name, verts, faces=(), at=(0, 0, 0), collection=None, link=True):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); o = bpy.data.objects.new(name, me); o.location = at
    if collection: collection.objects.link(o)
    elif link: bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update(); return o


def block(name, w=1.0, h=1.0, z=0.0, **k):
    """A box w wide and h high with its foot at z above its origin, built by hand."""
    a = w / 2; V = [(x, y, q) for q in (z, z + h) for x, y in ((-a, -a), (a, -a), (a, a), (-a, a))]
    return mesh(name, V, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], **k)


def sources(*sizes):
    c = bpy.data.collections.new('src')
    for i, (w, h) in enumerate(sizes or ((1, 2), (1.4, 1), (.8, 3))): block(f'piece{i}', w, h, collection=c)
    return c


def sheet(size, tilt=0.0, n=20, at=(0, 0, 0), name='sheet'):
    """A flat square of n x n faces, climbing `tilt` degrees toward +Y."""
    s = size / 2; t = math.tan(math.radians(tilt)); X = np.linspace(-s, s, n + 1)
    V = [(float(x), float(y), float(y * t)) for y in X for x in X]
    return mesh(name, V, [(i * (n + 1) + j, i * (n + 1) + j + 1, (i + 1) * (n + 1) + j + 1, (i + 1) * (n + 1) + j) for i in range(n) for j in range(n)], at)


def camera(at, pitch=90, lens=35, size=(1600, 900), yaw=0):
    d = bpy.data.cameras.new('cam'); d.lens = lens; c = bpy.data.objects.new('cam', d); bpy.context.scene.collection.objects.link(c); c.location = at
    c.rotation_euler = (math.radians(pitch), 0, math.radians(yaw)); s = bpy.context.scene; s.camera = c; s.render.resolution_x, s.render.resolution_y = size; s.render.resolution_percentage = 100
    bpy.context.view_layer.update(); return c


def drawn():
    """(object name, world matrix) of every instance a render would draw."""
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    return [(i.object.name, i.matrix_world.copy()) for i in dg.object_instances if i.is_instance]


def places(s): return np.array([M.translation for _, M in scene.placements(s)])


def snapshot():
    return sorted((o.name, o.type, tuple(round(x, 6) for r in o.matrix_basis for x in r), tuple(sorted(c.name for c in o.users_collection if c in (bpy.context.scene.collection, *bpy.context.scene.collection.children_recursive))), o.hide_render) for o in bpy.data.objects)


# ------------------------------------------------------------------ the ground
@case('a ground of any size is one surface: fine where the camera stands, coarse far off, rising behind the subject')
def _():
    for size in (3.0, 60.0, 200.0, 3000.0):
        g = scene.ground(size, seed=2); P = co(g); near_ = (0, -size * .35)
        expect(len(g.data.polygons) and len(P) < 600000, f'{size} m: {len(P)} points'); near(np.ptp(P[:, 0]), size, size * 1e-3, f'{size} m: width')
        E = np.array([e.vertices[:] for e in g.data.edges]); mid = (P[E[:, 0]] + P[E[:, 1]]) / 2; L = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1); d = np.hypot(mid[:, 0] - near_[0], mid[:, 1] - near_[1])
        close, far = float(np.median(L[d < size * .02])), float(np.median(L[d > size * .6])); expect(far > 4 * close, f'{size} m: cells {close:.3f} m near and {far:.3f} m far')
        near(scene.height_at(*near_, on=g), 0, max(1e-4, size * 1e-3), f'{size} m: height where the camera stands')
        back = P[P[:, 1] > size * .49, 2]; front = P[P[:, 1] < -size * .49, 2]
        between(float(back.min()), size * .03, size * .2, f'{size} m: the lowest point of the far edge'); expect(abs(front).max() < size * .03, f'{size} m: the near edge rose to {front.max():.2f}')
        bpy.data.objects.remove(g)


@case('relief and rise are the metres asked for, a level place stays flat, and the same call gives the same ground')
def _():
    g = scene.ground(100, relief=6, backdrop_rise=0, seed=4); z = co(g)[:, 2]; near(np.ptp(z), 6, .01, 'relief'); metric('ground: points of a 100 m ground', len(z))
    h = scene.ground(100, relief=6, backdrop_rise=0, seed=4); expect(np.allclose(co(h), co(g)), 'the same seed gave another ground')
    flat = scene.ground(100, relief=6, backdrop_rise=0, seed=4, level=[(10, 10, 8)]); P = co(flat); inside = P[np.hypot(P[:, 0] - 10, P[:, 1] - 10) < 8, 2]; expect(np.ptp(inside) < 1e-5, f'the level place varies by {np.ptp(inside):.3f} m')
    r = scene.ground(100, relief=0, backdrop_rise=12, at=(500, -20, 7)); P = co(r); near(scene.height_at(500, -55, on=r), 7, 1e-4, 'height at the camera of a ground that was placed'); between(float(P[:, 2].max()) - 7, 9, 16, 'the rise')
    raises(lambda: scene.ground(100, near=(0, -80)), 'lies off a ground'); raises(lambda: scene.ground(-3), 'width'); raises(lambda: scene.ground(100, limit=100), 'limit'); raises(lambda: scene.height_at(900, 0, on=r), 'off the ground'); raises(lambda: scene.the_ground(), 'which ground')


# ------------------------------------------------------------------ the patch
@case('a foreground patch lies on the ground, never under it, as fine as the pixels ask, on a turned and scaled ground too')
def _():
    for turn, s in ((0, 1.0), (37, 1.0), (200, 2.5)):
        g = scene.ground(80, relief=2, seed=3); g.rotation_euler.z = math.radians(turn); g.scale = (s, s, s); bpy.context.view_layer.update()
        eye = g.matrix_world @ Vector((0, -28, 0)); cam = camera((eye.x, eye.y, scene.height_at(eye.x, eye.y, on=g) + 1.7), pitch=84, yaw=turn)
        p = scene.foreground_patch(cam, g, reach=12, relief=.03, lift=.005); S = scene.Surface(g); P = co(p)
        over = np.array([z - S.height(x, y) for x, y, z in P[::37].tolist()]); expect(over.min() > .0049 and over.max() < .0351, f'turn {turn} scale {s}: the patch runs from {over.min():.4f} to {over.max():.4f} m over the ground')
        ec_notes = ec.foreground(cam, quiet=True); expect(not ec_notes, f'turn {turn} scale {s}: {ec_notes}')
        d = np.hypot(P[:, 0] - eye.x, P[:, 1] - eye.y); between(float(d.max()), 11.9, 12.1, f'turn {turn}: how far the patch reaches')
        # its nearest part is below the frame: no ground shows bare of it at the foot of the picture
        for u in (.02, .5, .98):
            o, way = scene.ray(cam, u, .01); hit = S.tree.ray_cast(o, way)[0]; expect(hit is not None and scene.Surface(p).height(hit.x, hit.y) is not None, f'turn {turn} scale {s}: no patch at the foot of the picture, u={u}')
        for o in (p, g, cam): bpy.data.objects.remove(o)


@case('the patch refuses what it cannot do, and says why')
def _():
    g = scene.ground(40); cam = camera((0, -12, 2)); cam.rotation_euler.x = math.radians(150); bpy.context.view_layer.update(); raises(lambda: scene.foreground_patch(cam, g), 'does not see')
    cam.rotation_euler.x = math.radians(85); raises(lambda: scene.foreground_patch(cam, g, reach=.5), 'ends before'); raises(lambda: scene.foreground_patch(cam, g, px=.2, reach=30), 'would take more than')
    cam.data.type = 'ORTHO'; bpy.context.view_layer.update(); raises(lambda: scene.foreground_patch(cam, g), 'orthographic')


# ------------------------------------------------------------------ layers
def attr(o, name): a = o.data.attributes[name]; v = np.empty(len(a.data), np.float32); a.data.foreach_get('value', v); return v


@case('layers follow slope, height, paint and noise, from the shape of the ground and on the patch too')
def _():
    flat, steep = sheet(20, 0, name='flat'), sheet(20, 50, name='steep', at=(40, 0, 0))
    layers = [dict(name='soil', color='#6b533a'), dict(name='grass', color='#4e6b2c'), dict(name='rock', color='#777777', grain=1.0, bump=.1)]
    rules = {'grass': dict(slope=(0, 30)), 'rock': dict(slope=(40, 90))}
    for o in (flat, steep): scene.layered_ground(o, layers, rules)
    near(attr(flat, 'mask.grass').min(), 1, 1e-6, 'grass on the flat'); near(attr(flat, 'mask.rock').max(), 0, 1e-6, 'rock on the flat'); near(attr(steep, 'mask.grass').max(), 0, 1e-6, 'grass at 50 degrees'); near(attr(steep, 'mask.rock').min(), 1, 1e-6, 'rock at 50 degrees')
    ramp = sheet(20, 45, name='ramp', at=(0, 40, 0)); scene.layered_ground(ramp, layers, {'grass': dict(height=(None, 0), fade=.5)}); z = co(ramp)[:, 2]; w = attr(ramp, 'mask.grass'); expect(w[z < -1].min() > .99 and w[z > 1].max() < .01, 'grass does not stop at the height asked')
    part = sheet(40, n=80, name='part', at=(100, 0, 0)); scene.layered_ground(part, layers, {'grass': dict(noise=(5, .3)), 'rock': dict(noise=(5, .8))}); a, b = attr(part, 'mask.grass').mean(), attr(part, 'mask.rock').mean(); between(a, .15, .45, 'share of noise=.3'); between(b, .65, .95, 'share of noise=.8')
    p = flat.data.attributes.new('path', 'FLOAT', 'POINT'); p.data.foreach_set('value', (co(flat)[:, 0] > 0).astype(np.float32)); scene.layered_ground(flat, layers, {'grass': dict(paint='path')}); w = attr(flat, 'mask.grass'); expect(np.array_equal(w > .5, co(flat)[:, 0] > 0), 'the painted attribute is not followed')
    g = scene.ground(60, relief=0, backdrop_rise=0); cam = camera((0, -21, 1.7), pitch=82); patch = scene.foreground_patch(cam, g, reach=10, relief=.08)
    m = scene.layered_ground([g, patch], layers, rules); expect(attr(patch, 'mask.grass').min() > .999, 'the bumps of the patch changed its layers: slope must be read from the ground under it')
    close = patch.data.materials[0]; expect(m.displacement_method == 'BUMP' and close != m and close.displacement_method == 'BOTH' and g.data.materials[0] == m, 'the ground is bumped and the patch displaced')
    links = m.node_tree.links; used = {l.from_node for l in links if l.to_node.type == 'DISPLACEMENT'}; expect(used, 'no layer drives the displacement')
    expect(all(n.attribute_name in ('mask.grass', 'mask.rock') for n in m.node_tree.nodes if n.type == 'ATTRIBUTE') and sum(n.type == 'ATTRIBUTE' for n in m.node_tree.nodes) == 2, 'the shader does not read the masks')


@case('layered_ground keeps your material unless told, and refuses rules it does not know and shared meshes')
def _():
    o = sheet(10); layers = [dict(name='a', color='#888888'), dict(name='b', color='#444444')]
    mine = bpy.data.materials.new('mine'); o.data.materials.append(mine); raises(lambda: scene.layered_ground(o, layers), 'material of its own'); expect(list(o.data.materials) == [mine] and not o.data.attributes.get('mask.b'), 'a refusal changed the object')
    scene.layered_ground(o, layers, replace=True); scene.layered_ground(o, layers, {'b': dict(slope=20)}); expect(len(o.data.materials) == 1, 'a second call adds to the slots')
    raises(lambda: scene.layered_ground(o, layers, {'c': {}}), 'no layer of that name'); raises(lambda: scene.layered_ground(o, layers, {'a': {}}), 'under all'); raises(lambda: scene.layered_ground(o, layers, {'b': dict(slop=3)}), 'not a rule'); raises(lambda: scene.layered_ground(o, layers, {'b': dict(paint='nothing')}), 'no painted attribute'); raises(lambda: scene.layered_ground(o, [layers[0], layers[0]]), 'share a name'); raises(lambda: scene.layered_ground(o, [dict(name='x')]), 'a layer is')
    twin = bpy.data.objects.new('twin', o.data); bpy.context.scene.collection.objects.link(twin); raises(lambda: scene.layered_ground(o, layers), 'shares its mesh')


# ------------------------------------------------------------------ a person for size
@case('the scale figure is as high as asked, stands on the ground and is not rendered')
def _():
    g = scene.ground(40, relief=3, seed=5); sel = [o.name for o in bpy.context.selected_objects]
    for h in (1.7, 1.2, .17):
        f = scene.scale_figure((3, 4), on=g, height=h); P = co(f); near(np.ptp(P[:, 2]), h, h * 1e-4, 'height'); near(P[:, 2].min(), scene.height_at(3, 4, on=g), h * 1e-4, 'feet'); expect(f.hide_render, 'it renders')
    expect(not scene.scale_figure(render=True).hide_render, 'render=True is ignored'); expect([o.name for o in bpy.context.selected_objects] == sel and bpy.context.mode == 'OBJECT', 'the selection or mode changed'); raises(lambda: scene.scale_figure(height=0), 'height')


# ------------------------------------------------------------------ scatter
@case('copies are the sources standing on the ground, as the nodes draw them, with their own turn and scale kept and left where they were')
def _():
    g = scene.ground(60, relief=4, backdrop_rise=5, seed=6); g.rotation_euler.z = .4; bpy.context.view_layer.update()
    c = bpy.data.collections.new('src'); a = block('turned', 1, 2, collection=c); a.scale = (1.5, 1, 1.2); a.rotation_euler.z = .7; a.location = (3, -2, 5)
    sub = bpy.data.collections.new('pair'); c.children.link(sub); block('trunk', .4, 2, collection=sub); block('head', 1.2, .8, z=1.9, collection=sub)
    for i in range(11): block(f'n{i}', .5, .5 + .1 * i, collection=c)
    bpy.context.view_layer.update(); before = snapshot(); s = scene.scatter(c, g, count=120, spacing=1.6, seed=2); expect(s['count'] == 120, f'{s["count"]} found room')
    after = [x for x in snapshot() if x[0] != s.name]; expect(after == before, f'the sources were moved, hidden or unlinked: {[x for x in zip(before, after) if x[0] != x[1]][:2]}')
    parts = scene.pieces(s); want = []
    for k, M in scene.placements(s):
        _, objs, origin = parts[k]; want += [(o.name, M @ Matrix.Translation(-origin) @ o.matrix_world) for o in objs]
    got = drawn(); expect(len(got) == len(want), f'{len(got)} instances drawn, {len(want)} placed')
    key = lambda q: (q[0], round(q[1].translation.x, 2), round(q[1].translation.y, 2))
    for x, y in zip(sorted(got, key=key), sorted(want, key=key)): expect(x[0] == y[0] and max(abs(x[1][i][j] - y[1][i][j]) for i in range(4) for j in range(4)) < 1e-3, f'{x[0]} is drawn elsewhere than it was placed')
    expect(len({k for k, _ in scene.placements(s)}) >= 10, 'not every piece was picked'); notes = ec.footing(quiet=True); expect(not notes, f'{notes}')
    yaws = [M.to_euler().z for _, M in scene.placements(s)]; expect(np.std(yaws) > 1, 'all turned one way'); P = places(s); D = np.linalg.norm(P[:, None, :2] - P[None, :, :2], axis=2) + np.eye(len(P)) * 99; expect(D.min() >= 1.6 - 1e-4, f'two stand {D.min():.2f} m apart, spacing 1.6')
    t = scene.scatter(c, g, count=120, spacing=1.6, seed=2, name='again'); expect(np.allclose(places(t), P), 'the same seed placed them elsewhere')
    s.location.z += 5; bpy.context.view_layer.update(); named(ec.footing(quiet=True), 'float above')


@case('slope, height, patches, keep-clear and the camera decide where copies stand')
def _():
    g = scene.ground(80, relief=9, backdrop_rise=14, seed=8); S = scene.Surface(g); c = sources()
    def steep(s): return np.array([math.degrees(math.acos(min(1, S.hit(x, y)[1].z))) for x, y, _ in places(s)])
    a = scene.scatter(c, g, count=300, slope=(0, 10), spacing=.3, name='flat'); between(float(steep(a).max()), 0, 12.6, 'slope=(0, 10): the steepest place'); b = scene.scatter(c, g, count=100, slope=(15, 60), spacing=.3, name='steep'); between(float(steep(b).min()), 12.4, 60, 'slope=(15, 60): the gentlest')
    h = scene.scatter(c, g, count=200, height=(1, 4), fade=1, spacing=.3, name='band'); z = np.array([S.height(x, y) for x, y, _ in places(h)]); between(float(z.min()), .49, 4, 'height=(1, 4): lowest'); between(float(z.max()), 1, 4.51, 'highest')
    path = mesh('path', [(-1.5, -40, 9), (1.5, -40, 9), (1.5, 40, 9), (-1.5, 40, 9)], [(0, 1, 2, 3)]); line = mesh('wire', [(-40, 20, 0), (40, 20, 0)]); line.data.clear_geometry(); line.data.from_pydata([(-40, 20, 0), (40, 20, 0)], [(0, 1)], []); line.data.update()
    k = scene.scatter(c, g, count=500, spacing=.3, keep_clear_of=[path, line, (20, -20, 8), (-30, -30, -10, -10, 3)], margin=1, name='clear'); P = places(k)[:, :2]
    expect(np.abs(P[:, 0]).min() >= 2.5 - 1e-6, f'{np.abs(P[:, 0]).min():.2f} m from the middle of the path'); expect(np.abs(P[:, 1] - 20).min() >= 1 - 1e-6, 'on the line'); expect(np.linalg.norm(P - (20, -20), axis=1).min() >= 9 - 1e-6, 'in the circle')
    ab = np.array((20, 20.)); t = np.clip((P - (-30, -30)) @ ab / (ab @ ab), 0, 1); expect(np.linalg.norm(P - (-30, -30) - t[:, None] * ab, axis=1).min() >= 4 - 1e-6, 'in the lane')
    free = scene.scatter(c, g, per_m2=.1, spacing=.3, name='even'); patchy = scene.scatter(c, g, per_m2=.1, patches=(15, .35), spacing=.3, name='patchy')
    def lumps(s): H, _, _ = np.histogram2d(*places(s)[:, :2].T, bins=8, range=[[-40, 40]] * 2); return float(H.std() / H.mean())
    expect(lumps(patchy) > 2 * lumps(free), f'patches={lumps(patchy):.2f} no lumpier than even ({lumps(free):.2f})')
    cam = camera((0, -28, 4), pitch=85, lens=50); v = scene.scatter(c, g, count=200, seen_by=cam, spacing=.3, name='seen'); seen = scene.in_view(cam, places(v) + (0, 0, 1), np.full(200, 3.0)); expect(seen.all(), f'{(~seen).sum()} stand outside the picture'); expect(places(v)[:, 1].min() > -29, 'copies behind the camera')
    metric('scatter: share asked that found room under all rules', k['count'] / k['asked'], better='higher')


@case('a piece stands on its lowest point whatever its origin, on a slope too, and half-buried places are refused')
def _():
    g = sheet(40, 20); g['environment'] = 'ground'; c = bpy.data.collections.new('src'); block('high', 1, 1, z=3, collection=c); block('mid', 1.5, 2, z=-1, collection=c)
    for up in (1.0, 0.0):
        s = scene.scatter(c, g, count=80, upright=up, spacing=1.8, name=f'up{up}'); notes = ec.footing([s], quiet=True); expect(not notes, f'upright={up}: {notes}')
        tilt = max(M.col[2].xyz.normalized().angle(Vector((0, 0, 1))) for _, M in scene.placements(s)); near(math.degrees(tilt), (1 - up) * 20, .5, f'upright={up}: lean')
    steep = sheet(60, 35, name='steep', at=(100, 0, 0)); lean = scene.scatter([bpy.data.objects['high']], steep, count=800, upright=0.0, spacing=.5, keep_clear_of=[(100, 0, 8)], name='lean')
    foot_z = min(v.co.z for v in bpy.data.objects['high'].data.vertices); closest = min(math.hypot(*(M @ Vector((0, 0, foot_z))).xy - Vector((100, 0))) for _, M in scene.placements(lean))
    expect(closest > 7.7, f'a leaning piece slid {8 - closest:.2f} m off the place chosen for it, into the ground kept clear')
    wide = sources((12, 1)); raises(lambda: scene.scatter(wide, sheet(40, 45, name='hill'), count=5), 'nothing found room')


@case('scatter says what it cannot use')
def _():
    g = sheet(30); g['environment'] = 'ground'; c = sources()
    raises(lambda: scene.scatter(c, g), 'how many'); raises(lambda: scene.scatter(c, g, count=5, per_m2=1), 'how many'); raises(lambda: scene.scatter(bpy.data.collections.new('void'), g, count=5), 'at least one thing'); raises(lambda: scene.scatter([bpy.data.collections.new('bare')], g, count=5), 'empty')
    off = mesh('aside', [(5, 0, 0), (6, 0, 0), (6, 1, 1)], [(0, 1, 2)], link=False); raises(lambda: scene.scatter([off], g, count=5), 'to the side of its own origin'); empty = bpy.data.objects.new('empty', None); bpy.context.scene.collection.objects.link(empty); raises(lambda: scene.scatter([empty], g, count=5), 'no real geometry')
    raises(lambda: scene.scatter(c, g, count=5, slope=(50, 70)), 'no part of'); raises(lambda: scene.scatter(c, g, count=5, keep_clear_of=[(0, 0, 100)]), 'nothing found room'); raises(lambda: scene.scatter(c, g, count=5, keep_clear_of=[empty]), 'is a point'); raises(lambda: scene.scatter(c, g, count=5, keep_clear_of=[(1, 2)]), 'takes objects'); raises(lambda: scene.scatter(c, g, count=10 ** 7), 'limit'); raises(lambda: scene.scatter(c, g, count=5, size=(0, 1)), 'size'); raises(lambda: scene.scatter(c, g, count=5, patches=(5, 2)), 'patches')
    s = scene.scatter(c, g, count=5000, spacing=1); expect(s['asked'] == 5000 and s['count'] < 900, f'{s["count"]} of {s["asked"]}')


@case('a saved and reopened file keeps its copies and can still be checked')
def _():
    g = scene.ground(30, seed=2); s = scene.scatter(sources(), g, count=40, spacing=1); n = len(drawn()); P = places(s); path = out('saved.blend'); name = s.name; bpy.ops.wm.save_as_mainfile(filepath=path); bpy.ops.wm.open_mainfile(filepath=path)
    s = bpy.data.objects[name]; expect(len(drawn()) == n and np.allclose(places(s), P), 'the copies changed'); notes = ec.footing(quiet=True); expect(not notes, f'{notes}')


# ------------------------------------------------------------------ checks, each with its fault
def valley(**k):
    g = scene.ground(120, relief=1, seed=3, **k); cam = camera((0, -42, scene.height_at(0, -42, on=g) + 1.7), pitch=90); return g, cam


@case('the end of the ground is named when it shows, and not when the land rises behind')
def _():
    g, cam = valley(backdrop_rise=16); quiet(ec.horizon(cam, quiet=True), 'end of the ground')
    bpy.data.objects.remove(g); g = scene.ground(120, relief=0, backdrop_rise=0); named(ec.horizon(cam, quiet=True), 'end of the ground')
    wall = block('wall', 1, 40, z=-5); wall.scale = (400, 1, 1); wall.location = (0, 50, 0); bpy.context.view_layer.update(); quiet(ec.horizon(cam, quiet=True), 'end of the ground'); wall.hide_render = True; bpy.context.view_layer.update(); named(ec.horizon(cam, quiet=True), 'end of the ground')
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = 20; cam.location.z = 20; cam.rotation_euler.x = math.radians(70); bpy.context.view_layer.update(); quiet(ec.horizon(cam, quiet=True), 'end of the ground')


@case('things that float, are buried or stand off the ground are named, copies and single objects alike')
def _():
    g = sheet(40, 10); g['environment'] = 'ground'; z = lambda y: y * math.tan(math.radians(10))
    ok, up, down, off = (block(n, 1, 1, at=a) for n, a in (('ok', (0, 0, -.1)), ('up', (5, 0, .5)), ('down', (-5, 0, -.9)), ('off', (60, 0, 0))))
    quiet(ec.footing([ok], quiet=True), 'ok'); named(ec.footing([up], quiet=True), 'float above'); named(ec.footing([down], quiet=True), 'under the ground'); named(ec.footing([off], quiet=True), 'off the edge')
    slopey = block('rim', 4, 1, at=(0, 10, z(10))); named(ec.footing([slopey], quiet=True), 'float above')                # its middle touches, one rim hangs
    ok.parent = None; tree = block('crown', 3, 1, z=2, at=(0, -5, z(-5) - .15)); stem = block('stem', .3, 2, at=(0, -5, z(-5) - .15)); tree.parent = stem; tree.matrix_parent_inverse = stem.matrix_world.inverted(); bpy.context.view_layer.update(); quiet(ec.footing([stem], quiet=True), 'float above')
    notes = ec.footing([], quiet=True); named(notes, 'nothing to check')


@case('repeats that show are named: twins side by side, and many copies of one thing')
def _():
    g = sheet(60); g['environment'] = 'ground'; good = scene.scatter(sources(), g, count=60, spacing=3); quiet(ec.repeats(quiet=True), 'twin'); quiet(ec.repeats(quiet=True), 'one thing'); bpy.data.objects.remove(good)
    one = scene.scatter(sources((1, 1)), g, count=30, spacing=3, name='one'); named(ec.repeats(quiet=True), 'one thing')
    me = one.data; n = len(me.vertices); me.attributes['turn'].data.foreach_set('vector', np.zeros(n * 3, np.float32)); me.attributes['size'].data.foreach_set('vector', np.ones(n * 3, np.float32)); me.update(); bpy.context.view_layer.update(); named(ec.repeats(quiet=True), 'twin')


@case('copies the camera never sees are counted, and faces and instances are held to a limit')
def _():
    g, cam = valley(); c = sources(); s = scene.scatter(c, g, count=300, spacing=1); named(ec.unseen(cam, quiet=True), 'outside the picture'); bpy.data.objects.remove(s)
    scene.scatter(c, g, count=100, spacing=1, seen_by=cam); quiet(ec.unseen(cam, quiet=True), 'outside the picture')
    n, faces, held = ec._counts(); expect(n == 100, f'{n} instances'); ground_faces = len(g.data.polygons); expect(faces == ground_faces + 600 and held == ground_faces + 18, f'{faces} drawn, {held} held (the three sources stand in the scene only through their copies)')
    for x in (ec.budget(faces=100, quiet=True), ec.budget(instances=10, quiet=True)): expect(x and x[0].severity == 'must fix', f'{x}')
    expect(not ec.budget(faces=10 ** 9, instances=10 ** 6, quiet=True), 'within the limit and still reported')


@case('coarse ground under the lens, a camera in the ground, a wrong-sized figure and an absurd pattern are named')
def _():
    g = sheet(400, n=8); g['environment'] = 'ground'; cam = camera((0, 0, 1.7), pitch=75); named(ec.foreground(cam, quiet=True), 'pixels across')
    named(ec.sizes(cam, quiet=True), 'no figure'); f = scene.scale_figure((0, 5), on=g); quiet(ec.sizes(cam, quiet=True), 'figure'); f.scale = (3, 3, 3); bpy.context.view_layer.update(); named(ec.sizes(cam, quiet=True), 'not a person'); f.scale = (1, 1, 1)
    cam.location.z = -2; bpy.context.view_layer.update(); notes = ec.sizes(cam, quiet=True); named(notes, 'under the ground'); expect([n.severity for n in notes if 'under the ground' in n] == ['must fix'], f'{notes}'); cam.location.z = 1.7
    scene.layered_ground(g, [dict(name='a', color='#888888', grain=40), dict(name='b', color='#555555', grain=.001)]); notes = ec.sizes(cam, quiet=True); named(notes, 'larger than any'); named(notes, 'finer than')


@case('the whole check is quiet on a sound scene, names every finding, and changes nothing')
def _():
    g, cam = valley(backdrop_rise=16); p = scene.foreground_patch(cam, g, reach=12); scene.scale_figure((2, -30), on=g); scene.layered_ground([g, p], [dict(name='soil', color='#6b533a'), dict(name='grass', color='#4e6b2c')])
    scene.scatter(sources(), g, count=80, spacing=2, seen_by=cam); before = snapshot(); frame = bpy.context.scene.frame_current; cols = len(bpy.data.collections); meshes = len(bpy.data.meshes)
    notes = ec.check(cam, faces=10 ** 8, quiet=True); expect(not notes, f'{notes}'); expect(snapshot() == before and bpy.context.scene.frame_current == frame and len(bpy.data.collections) == cols and len(bpy.data.meshes) == meshes, 'the check changed the file')
    bpy.context.scene.camera = None; bare = ec.check(quiet=True); named(bare, 'no camera'); expect(all(n.check for n in bare), f'{bare}')


if __name__ == '__main__':
    main()
