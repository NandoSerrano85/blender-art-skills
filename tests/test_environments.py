"""blender-environments: the ground is one surface that is fine where the camera stands and rises behind, the patch lies on it, layers follow
slope and height, copies obey their rules and stand on the ground, and environment_check names each fault that is put into a scene on purpose.
"""
SECONDS = 580
import math, os, sys
import numpy as np
from harness import case, expect, near, between, metric, flagged, main, use, out
use('blender-environments', 'blender-lighting-render', 'blender-modeling', 'blender-nature', 'blender-textures', 'blender-cel-shading', 'blender-art-director')
import bpy, bmesh
from mathutils import Matrix, Vector
import environment_check as ec, scene
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'examples'))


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
    cam.rotation_euler.x = math.radians(85); raises(lambda: scene.foreground_patch(cam, g, reach=.5), 'ends before'); raises(lambda: scene.foreground_patch(cam, g, reach=30, limit=1), 'would take more than')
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
    bpy.data.objects.remove(s); s = scene.scatter(c, g, count=120, spacing=1.6, seed=2); expect(np.allclose(places(s), P), 'the same call placed them elsewhere')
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


# ------------------------------------------------------------------ what review found
@case('per_m2 is the density where the rules allow: the camera, patches and keep-clear lower the number, not crowd it')
def _():
    g = sheet(200, n=40); g['environment'] = 'ground'; cam = camera((0, -90, 1.7)); c = sources()
    every = scene.scatter(c, g, per_m2=.05, spacing=0, name='every'); seen = scene.scatter(c, g, per_m2=.05, spacing=0, seen_by=cam, name='seen')
    inside = lambda s: int(scene.in_view(cam, places(s) + (0, 0, 1), np.full(len(places(s)), 1.0)).sum())
    between(inside(seen) / inside(every), .85, 1.15, 'copies in the picture, with seen_by and without'); between(every['asked'] / (.05 * 200 * 200), .98, 1.02, 'asked on the whole sheet')
    half = scene.scatter(c, g, per_m2=.05, spacing=0, keep_clear_of=[(0, -100, 0, 100, 50)], name='half'); between(half['asked'] / every['asked'], .45, .55, 'half the sheet kept clear')
    part = scene.scatter(c, g, per_m2=.05, spacing=0, patches=(20, .4), name='part'); between(part['asked'] / every['asked'], .15, .42, 'patches over 40 %')


@case('a source hidden from the render is refused, and hidden later is a must fix; the eye and an unlinked collection are fine')
def _():
    g = sheet(30); g['environment'] = 'ground'; c = bpy.data.collections.new('src'); bpy.context.scene.collection.children.link(c)
    a, b = block('a', 1, 1, collection=c), block('b', 1, 2, collection=c)
    for key in ('hide_render', 'hide_viewport'):
        setattr(a, key, True); raises(lambda: scene.scatter(c, g, count=20), 'hidden from the render'); setattr(a, key, False)
    a.hide_set(True); b.hide_set(True); s = scene.scatter(c, g, count=20); quiet(ec.drawn(quiet=True), 'rendered'); b.hide_render = True
    notes = ec.drawn(quiet=True); named(notes, 'will not be rendered'); expect(notes[0].severity == 'must fix', f'{notes}'); named(ec.check(quiet=True), 'will not be rendered')


@case('a size that would never end is refused before anything is built')
def _():
    real = scene._axis
    def guarded(lo, hi, at, cell, grow, most):
        assert cell > 0, f'cell={cell} reached the loop that never ends'
        return real(lo, hi, at, cell, grow, most)
    scene._axis = guarded
    try:
        for k in (dict(cell=-1), dict(cell=0), dict(hill=-5), dict(hill=0)): raises(lambda: scene.ground(20, **k), 'more than 0')
    finally: scene._axis = real


@case('what is kept clear: an earlier scatter, a thing with its children; and a mesh with nothing to keep clear of is refused')
def _():
    g = sheet(60); g['environment'] = 'ground'; trees = scene.scatter(sources((3, 6)), g, count=30, name='trees'); T = places(trees)[:, :2]
    wide = [1.5 * math.sqrt(2) * M.to_scale().x for _, M in scene.placements(trees)]
    stones = scene.scatter([block('stone', .2, .2, link=False)], g, count=600, spacing=0, keep_clear_of=[trees], margin=2, name='stones'); S = places(stones)[:, :2]
    gap = (np.linalg.norm(S[:, None] - T[None], axis=2) - np.array(wide)[None]).min(); expect(gap >= 2 - 1e-3, f'a stone {gap:.2f} m from the edge of a tree, margin 2')
    house = block('house', 4, 3, at=(0, 0, 0)); wing = block('wing', 6, 2, at=(15, 0, 0)); wing.parent = house; bpy.context.view_layer.update()
    s = scene.scatter([bpy.data.objects['stone']], g, count=900, spacing=0, keep_clear_of=[house], name='round'); P = places(s)
    inwing = ((np.abs(P[:, 0] - 15) < 3) & (np.abs(P[:, 1]) < 3)).sum(); expect(not inwing, f'{inwing} stand inside the wing parented to the house')
    dust = mesh('dust', [(0, 0, 0), (1, 1, 0)]); raises(lambda: scene.scatter([bpy.data.objects['stone']], g, count=5, keep_clear_of=[dust]), 'neither faces nor edges')


@case('a level place is flat where the land rises too, and two that overlap stay flat')
def _():
    def span(g, x, y, r): P = co(g); inside = np.hypot(P[:, 0] - x, P[:, 1] - y) <= r; return float(np.ptp(P[inside, 2]))
    g = scene.ground(200, relief=6, backdrop_rise=16, level=[(0, 60, 10)]); expect(span(g, 0, 60, 10) < .01, f'{span(g, 0, 60, 10):.2f} m of height inside the level place')
    g = scene.ground(200, relief=6, backdrop_rise=16, level=[(0, 60, 10), (14, 60, 6), (-40, -20, 8)], name='two')
    for x, y, r in ((0, 60, 10), (14, 60, 6), (-40, -20, 8)): expect(span(g, x, y, r) < .01, f'({x}, {y}): {span(g, x, y, r):.3f} m inside a level place')
    raises(lambda: scene.ground(40, level=[(0, 0, 0)]), 'radius')


@case('copies are judged against the ground they were laid on, whatever else is in the scene')
def _():
    mine = sheet(40, 20, name='mine'); s = scene.scatter(sources(), mine, count=50, spacing=1); cam = camera((0, -15, 0)); cam.location.z = 10; bpy.context.view_layer.update()
    said = lambda: ec.footing(quiet=True)
    expect(not said(), f'only my own mesh: {said()}'); other = sheet(10, name='elsewhere', at=(200, 0, 0)); other['environment'] = 'ground'; expect(not said(), f'with another ground far off: {said()}')
    for z in (12, -12): other.location = (0, 0, z); other.scale = (6, 6, 1); bpy.context.view_layer.update(); expect(not said(), f'with a ground {z} m away above or below: {said()}')
    s.location.z += .3; bpy.context.view_layer.update(); named(said(), 'float above')
    bpy.data.objects.remove(other); named(ec.sizes(camera((0, 0, -8)), quiet=True), 'under the ground')


@case('a tall thing may not float: the leeway stops at 5 cm')
def _():
    g = sheet(40); g['environment'] = 'ground'
    tall = block('mast', 1, 20, at=(0, 0, .3)); named(ec.footing([tall], quiet=True), 'float above'); tall.location.z = .03; bpy.context.view_layer.update(); quiet(ec.footing([tall], quiet=True), 'float above')


@case('two scatters with one seed do not stand on each other')
def _():
    g = sheet(40); g['environment'] = 'ground'; c = sources(); A, B = (places(scene.scatter(c, g, count=100)) for _ in range(2))
    D = np.linalg.norm(A[:, None, :2] - B[None, :, :2], axis=2).min(1); expect((D < .05).sum() < 3, f'{(D < .05).sum()} of the second stand on one of the first')


@case('the patch fits itself to large pictures, and covers all the ground in the picture when the camera looks down')
def _():
    g = scene.ground(200, relief=1, seed=4); cam = camera((0, -40, scene.height_at(0, -40, on=g) + 1.7), size=(3840, 2160)); p = scene.foreground_patch(cam, g); expect(len(p.data.vertices) <= 500000, f'{len(p.data.vertices)} points')
    s = bpy.context.scene; s.render.resolution_x, s.render.resolution_y = 1280, 720
    for pitch in (0, 15, 30):
        cam.location.z = scene.height_at(0, -40, on=g) + 3; cam.rotation_euler.x = math.radians(pitch); bpy.context.view_layer.update(); p = scene.foreground_patch(cam, g, name=f'p{pitch}'); tree = scene.Surface(p).tree; bare = 0; where = []
        for u in np.linspace(.01, .99, 30):
            for v in np.linspace(.01, .99, 30):
                o, d = scene.ray(cam, u, v)
                if tree.ray_cast(o, d)[0] is None: bare += 1; h = scene.Surface(g).tree.ray_cast(o, d)[0]; where.append((round(float(u), 3), round(float(v), 3), h and (round(math.hypot(h.x, h.y + 40), 3), round(math.degrees(math.atan2(h.y + 40, h.x)), 1))))
        expect(not bare, f'pitch {pitch}: {bare} of 900 places in the picture have no patch: {where}')
        under = [tree.ray_cast(Vector((.03 * math.cos(t), -40 + .03 * math.sin(t), cam.location.z)), Vector((0, 0, -1)))[0] for t in (.5, 2.1, 3.7, 5.3)]
        if pitch == 0: expect(all(u is not None for u in under), 'a hole in the patch under the camera')


@case('layers read the ground as it renders, and say when a modifier makes that impossible')
def _():
    o = sheet(20, n=40); m = o.modifiers.new('twist', 'SIMPLE_DEFORM'); m.deform_method = 'TWIST'; m.angle = math.pi; m.deform_axis = 'X'
    layers = [dict(name='soil', color='#6b533a'), dict(name='rock', color='#777777')]; scene.layered_ground(o, layers, {'rock': dict(slope=(25, 90))})
    w = attr(o, 'mask.rock'); expect(w.max() > .99 and w.min() < .01, f'the twisted sheet wears rock from {w.min():.2f} to {w.max():.2f}')
    o2 = sheet(20, name='coarse'); o2.modifiers.new('more', 'SUBSURF').subdivision_type = 'SIMPLE'; raises(lambda: scene.layered_ground(o2, layers), 'apply them first'); expect(not o2.data.materials and 'mask.rock' not in o2.data.attributes, 'a refusal changed the object')


@case('a layer no point wears is named')
def _():
    g = sheet(20); g['environment'] = 'ground'; cam = camera((0, -5, 2)); layers = [dict(name='soil', color='#6b533a'), dict(name='rock', color='#777777')]
    scene.layered_ground(g, layers, {'rock': dict(slope=(40, 90))}); named(ec.sizes(cam, quiet=True), 'shows nowhere'); scene.layered_ground(g, layers); quiet(ec.sizes(cam, quiet=True), 'shows nowhere')


@case('layers take vertex paint and vertex groups, never write over an attribute of yours, and leave no material behind')
def _():
    o = sheet(10, n=10); layers = [dict(name='a', color='#888888'), dict(name='b', color='#444444')]; right = co(o)[:, 0] > 0
    col = o.data.color_attributes.new('dab', 'BYTE_COLOR', 'CORNER'); at = np.array([l.vertex_index for l in o.data.loops]); col.data.foreach_set('color', np.repeat(right[at].astype(np.float32), 4))
    scene.layered_ground(o, layers, {'b': dict(paint='dab')}); w = attr(o, 'mask.b'); expect(np.array_equal(w > .5, right), 'paint on face corners is not followed')
    o.vertex_groups.new(name='grp').add([int(i) for i in np.flatnonzero(right)], 1.0, 'REPLACE'); n = len(bpy.data.materials)
    for _ in range(3): scene.layered_ground(o, layers, {'b': dict(paint='grp')})
    expect(np.array_equal(attr(o, 'mask.b') > .5, right), 'a vertex group is not followed'); expect(len(bpy.data.materials) == n, f'{len(bpy.data.materials) - n} materials left over')
    o2 = sheet(10, name='two'); a = o2.data.attributes.new('mask.b', 'FLOAT', 'FACE'); a.data.foreach_set('value', np.full(len(a.data), .25, np.float32))
    raises(lambda: scene.layered_ground(o2, layers), 'did not write'); expect(attr(o2, 'mask.b').min() == .25 and o2.data.attributes['mask.b'].domain == 'FACE' and not o2.data.materials, 'the attribute was touched')


@case('two things for a hundred show, and a stray empty beside the sources is left out')
def _():
    g = sheet(60); g['environment'] = 'ground'; c = sources((1, 1), (1.4, 2)); e = bpy.data.objects.new('stray', None); c.objects.link(e)
    s = scene.scatter(c, g, count=200); expect(s['count'] == 200 and len(scene.pieces(s)) == 2, 'the empty was not left out'); named(ec.repeats(quiet=True), 'only two things')


@case('things on the patch stand on it, not in it')
def _():
    g = sheet(60, n=60); g['environment'] = 'ground'; cam = camera((0, -20, 1.7), pitch=75); patch = scene.foreground_patch(cam, g, reach=12, relief=.08)
    stone = block('stone', .1, .03, link=False); s = scene.scatter([stone], [g, patch], count=5000, spacing=0, size=(1, 1), seen_by=cam); S = scene.Surface(patch)
    sunk = [p for p in places(s) if (h := S.height(p[0], p[1])) is not None and p[2] + .03 < h]; on = [p for p in places(s) if S.height(p[0], p[1]) is not None]
    expect(len(on) > 100 and len(sunk) < .02 * len(on), f'{len(sunk)} of {len(on)} stones are under the patch'); quiet(ec.footing([s], quiet=True), 'under the ground')


@case('size and sink are heard, and the tries are enough where the rules leave little room')
def _():
    g = sheet(100); g['environment'] = 'ground'; c = [block('b', 1, 2, link=False)]
    s = scene.scatter(c, g, count=30, size=(2, 2), sink=.3); M = [M for _, M in scene.placements(s)]; near(min(m.to_scale().x for m in M), 2, 1e-5, 'size'); near(max(m.to_scale().x for m in M), 2, 1e-5, 'size'); near(places(s)[:, 2].mean(), -.3, 1e-4, 'sink')
    lane = scene.scatter(c, g, count=1500, spacing=0, keep_clear_of=[(-5, -60, -5, 60, 45)], name='lane'); expect(lane['count'] == 1500, f'{lane["count"]} of 1500 found room on a tenth of the sheet')


@case('the ground rises at the sides too, the patch comes down to the ground at its border, and slope counts the scale of the ground')
def _():
    g = scene.ground(200, relief=0, backdrop_rise=20)
    for x in (-95, 95): expect(scene.height_at(x, 0, on=g) > 5, f'at x={x} the side stands {scene.height_at(x, 0, on=g):.1f} m')
    flat = sheet(100, name='flat'); cam = camera((0, -20, 1.7), pitch=80); p = scene.foreground_patch(cam, flat, reach=10, relief=.1); z = co(p)[:, 2]; r = np.hypot(co(p)[:, 0], co(p)[:, 1] + 20)
    expect(z[r > r.max() - .01].max() < .006 and z.max() > .03, f'the border stands {z[r > r.max() - .01].max():.3f} m up; the highest {z.max():.3f}')
    steep = sheet(20, 20, name='scaled', at=(300, 0, 0)); steep.scale = (1, 1, 3); bpy.context.view_layer.update()
    scene.layered_ground(steep, [dict(name='soil', color='#6b533a'), dict(name='rock', color='#777777')], {'rock': dict(slope=(40, 90))}); near(attr(steep, 'mask.rock').min(), 1, 1e-6, 'a 20 degree sheet scaled 3 up is 47 degrees')


@case('a ground that ends just under eye level, far off, is still seen to end')
def _():
    g = scene.ground(4000, relief=0, backdrop_rise=0, near=(0, -1400)); cam = camera((0, -1400, 1.7)); named(ec.horizon(cam, quiet=True), 'end of the ground')


@case('a pattern just past either limit is named')
def _():
    g = sheet(20); g['environment'] = 'ground'; cam = camera((0, -5, 2))
    for grain, text in ((6.0, 'larger than any'), (.004, 'finer than')): scene.layered_ground(g, [dict(name='a', color='#888888', grain=grain)]); named(ec.sizes(cam, quiet=True), text)


@case('each layer has its own colour where its mask says, and its own bump and roughness')
def _():
    o = sheet(10, n=20); p = o.data.attributes.new('right', 'FLOAT', 'POINT'); p.data.foreach_set('value', (co(o)[:, 0] > 0).astype(np.float32))
    m = scene.layered_ground(o, [dict(name='red', color='#c01010', rough=.31, bump=.013), dict(name='green', color='#10c010', rough=.57, bump=.037)], {'green': dict(paint='right')})
    said = {round(float(i.default_value), 3) for n in m.node_tree.nodes if n.type == 'MATH' for i in n.inputs if not i.is_linked}; expect({.31, .57, .013, .037} <= said, f'rough and bump in the shader: {sorted(said)}')
    d = next(n for n in m.node_tree.nodes if n.type == 'DISPLACEMENT'); near(d.inputs['Scale'].default_value, 1, 1e-6, 'displacement scale')
    sc = bpy.context.scene; cam = camera((0, 0, 10), pitch=0, size=(64, 32)); cam.data.type = 'ORTHO'; cam.data.ortho_scale = 10
    light = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(light); light.data.energy = 2; light.rotation_euler.x = math.radians(50)
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 8; sc.view_settings.view_transform = 'Standard'; sc.render.filepath = out('layers.png'); bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath); px = np.array(im.pixels[:]).reshape(32, 64, 4); left, right = px[8:24, 6:26, :3].mean((0, 1)), px[8:24, 38:58, :3].mean((0, 1))
    expect(left[0] > 2 * left[1] and right[1] > 2 * right[0], f'left renders {left.round(2)}, right {right.round(2)}')


@case('the code in SKILL.md runs, and shows every layer it names')
def _():
    import os, math as m
    text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills', 'blender-environments', 'SKILL.md')).read(); code = text.split('```python\n')[1].split('```')[0]
    mine = sources((6, 10), (5, 12), (4, 8)); mine.name = 'trees'; space = {}
    exec(code, space); s = bpy.data.objects['scatter']; between(s['count'] / s['asked'], .7, 1.0, 'trees that found room of those asked')
    g = bpy.data.objects['ground']; patch = bpy.data.objects['patch']
    for layer in ('grass', 'rock'): expect(max(attr(g, 'mask.' + layer).max(), attr(patch, 'mask.' + layer).max()) > .9, f'the example shows no {layer}')


@case('fog over the scene neither hides the end of the ground from the check nor upsets a sound scene')
def _():
    import air
    sc = bpy.context.scene; sc.world = bpy.data.worlds.new('w'); g = scene.ground(120, relief=0, backdrop_rise=0); cam = camera((0, -42, 1.7)); block('house', 2, 2)
    air.fog(visibility=1500); named(ec.horizon(cam, quiet=True), 'end of the ground'); air.clear()
    box = block('smoke', 300, 60, z=-10); m = bpy.data.materials.new('smoke'); nt = m.node_tree; nt.nodes.clear(); nt.links.new(nt.nodes.new('ShaderNodeVolumePrincipled').outputs[0], nt.nodes.new('ShaderNodeOutputMaterial').inputs['Volume']); box.data.materials.append(m); bpy.context.view_layer.update()
    named(ec.horizon(cam, quiet=True), 'end of the ground')
    bpy.data.objects.remove(box); bpy.data.objects.remove(g); g = scene.ground(120, relief=1, seed=3, backdrop_rise=16); cam.location.z = scene.height_at(0, -42, on=g) + 1.7; air.fog(visibility=1500); quiet(ec.horizon(cam, quiet=True), 'end of the ground')


@case('the boulders, grass rings and light in SKILL.md run: stones are closed with flat faces, and the grass thins with distance')
def _():
    import os, bmesh as bm_
    text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills', 'blender-environments', 'SKILL.md')).read(); first, second = [part.split('```')[0] for part in text.split('```python\n')[1:3]]
    mine = sources((6, 10), (5, 12), (4, 8)); mine.name = 'trees'; space = {}; exec(first, space); exec(second, space)
    for i in range(4):
        me = bpy.data.objects[f'rock{i}'].data; b = bm_.new(); b.from_mesh(me); open_ = sum(e.is_boundary for e in b.edges); b.free(); expect(not open_, f'rock{i} has {open_} open edges')
        at = me.attributes.get('sharp_edge'); flat = 0 if at is None else sum(x.value for x in at.data); expect(flat > 30, f'rock{i} has {flat} sharp edges: it is an egg')
    def per_m2(o, on): A = sum(p.area for p in bpy.data.objects[on].data.polygons); return bpy.data.objects[o]['count'] / A
    near_, mid, far = per_m2('grass near', 'patch'), per_m2('grass far 0', 'far0'), per_m2('grass far 1', 'far1'); expect(near_ > 2.5 * mid and mid > 2.5 * far, f'grass per m2: {near_:.1f}, {mid:.1f}, {far:.2f}')
    expect(all(bpy.data.objects[n].hide_render for n in ('far0', 'far1')), 'a ring the grass grows on is rendered'); expect(any(o.get('air') == 'fog' for o in bpy.data.objects), 'no fog')
    named_ = [n for n in ec.check(space['cam'], quiet=True) if n.severity != 'note']; expect(not named_, f'{named_}')


# ------------------------------------------------------------------ what the second review found
def lanes(half, width): return [(-half, -2 * half, -half, 2 * half, half - width / 2), (half, -2 * half, half, 2 * half, half - width / 2)]      # all but a strip along Y


def nearest(P, Q=None):
    D = np.linalg.norm(P[:, None, :2] - (P if Q is None else Q)[None, :, :2], axis=2)
    if Q is None: D += np.eye(len(P)) * 1e9
    return D.min(1)


@case('where the rules leave little room, everything asked for is still placed')
def _():
    g = sheet(200, n=100); g['environment'] = 'ground'; c = [block('b', .2, .2, link=False)]
    s = scene.scatter(c, g, per_m2=.5, spacing=0, keep_clear_of=lanes(100, 2)); between(s['asked'], 170, 230, 'asked on a strip of 2 by 200 m'); expect(s['count'] == s['asked'], f'{s["count"]} of {s["asked"]} placed')
    for seed in (2, 3, 4, 5): t = scene.scatter(c, g, per_m2=.5, spacing=0, keep_clear_of=lanes(100, 1), seed=seed, name=f'seed{seed}'); between(t['asked'], 78, 122, f'asked on a strip of 1 by 200 m, seed {seed}'); expect(t['count'] == t['asked'], f'seed {seed}: {t["count"]} of {t["asked"]}')
    s = scene.scatter(c, g, count=500, spacing=0, keep_clear_of=lanes(100, 2), name='counted'); expect(s['count'] == 500, f'{s["count"]} of 500 placed')


@case('an underside is no ground: a closed ground has the density asked, on top, and keeps to the heights asked')
def _():
    c = [block('b', .2, .2, link=False)]
    g = sheet(40, n=40); g.modifiers.new('thick', 'SOLIDIFY').thickness = 3; bpy.context.view_layer.update(); s = scene.scatter(c, g, per_m2=.5, spacing=0); between(s['count'] / (.5 * 1600), .95, 1.05, 'density on a solid sheet')
    top = places(s)[:, 2]; expect(np.abs(top).max() < .1, f'copies at {top.min():.2f} to {top.max():.2f} m')
    slab = block('slab', 20, 4, at=(100, 0, -4)); s = scene.scatter(c, slab, per_m2=1, spacing=0, name='on a box'); between(s['count'] / 400, .95, 1.05, 'density on a box')
    hill = scene.ground(60, relief=4, backdrop_rise=10); hill.modifiers.new('thick', 'SOLIDIFY').thickness = 6; bpy.context.view_layer.update(); s = scene.scatter(c, hill, count=600, spacing=0, height=(None, -1), fade=.2, name='low')
    z = places(s)[:, 2]; expect((z > -.7).sum() == 0, f'{(z > -.7).sum()} of {len(z)} stand above the height asked')


@case('a roof with plants over the camera is not the ground: no must fix')
def _():
    g = sheet(40); g['environment'] = 'ground'; roof = sheet(10, name='roof', at=(0, 0, 4)); scene.scatter([block('moss', .2, .05, link=False)], roof, count=20)
    cam = camera((0, 0, 1.7)); quiet(ec.sizes(cam, quiet=True), 'under the ground'); cam.location.z = -1; bpy.context.view_layer.update(); named(ec.sizes(cam, quiet=True), 'under the ground')


@case('a height rule fades on the patch as on the ground, so that no line shows where the patch begins')
def _():
    g = scene.ground(120, relief=8, backdrop_rise=0, seed=2); cam = camera((0, -42, scene.height_at(0, -42, on=g) + 1.7)); p = scene.foreground_patch(cam, g, reach=14)
    level = float(attr(p, 'ground_z').mean()); scene.layered_ground([g, p], [dict(name='a', color='#888888'), dict(name='b', color='#444444')], {'b': dict(height=(None, level))})
    z = attr(p, 'ground_z').astype(float); fade = max(.2, float(np.ptp(co(g)[:, 2])) * .08); want = scene._band(z, (None, level), fade)
    expect(np.abs(attr(p, 'mask.b') - want).max() < .01, f'the patch mask differs from the ground rule by {np.abs(attr(p, "mask.b") - want).max():.2f}')


def silhouette(path, o, width):
    """(lowest, highest) in metres of what a level camera sees of `o` in each of 64 columns."""
    sc = bpy.context.scene; cam = camera((0, -20, 0), size=(128, 128)); cam.data.type = 'ORTHO'; cam.data.ortho_scale = width
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 4; sc.cycles.use_denoising = False; sc.render.film_transparent = True; sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path); a = np.array(im.pixels[:]).reshape(128, 128, 4)[:, :, 3] > .5; rows = [np.flatnonzero(a[:, j]) for j in range(128)]
    m = width / 128; return np.array([((r.min() - 64) * m, (r.max() + 1 - 64) * m) if len(r) else (0.0, 0.0) for r in rows])


@case('a layer is displaced half up and half down, only where its mask says, and not at all at the border of the patch')
def _():
    o = sheet(4, n=160); o['environment'] = 'patch'; xy = co(o)[:, :2]; edge = np.minimum(2 - np.abs(xy[:, 0]), 2 - np.abs(xy[:, 1]))
    o.data.attributes.new('patch_fade', 'FLOAT', 'POINT').data.foreach_set('value', np.clip(edge / .4, 0, 1).astype(np.float32))
    o.data.attributes.new('right', 'FLOAT', 'POINT').data.foreach_set('value', (xy[:, 0] > 0).astype(np.float32))
    scene.layered_ground(o, [dict(name='flat', color='#888888', bump=0), dict(name='rough', color='#444444', bump=.6, grain=.5)], {'rough': dict(paint='right')})
    S = silhouette(out('bump.png'), o, 4.0); left, right = S[12:52], S[76:116]; m = 4 / 128
    expect(left[:, 1].max() - left[:, 0].min() <= 2 * m, f'the flat layer stands from {left[:, 0].min():.2f} to {left[:, 1].max():.2f} m')
    expect(right[:, 1].max() > .06 and right[:, 0].min() < -.02, f'the rough layer stands from {right[:, 0].min():.2f} to {right[:, 1].max():.2f} m: half should be below')
    expect(right[:, 1].max() < .3 and right[:, 0].min() > -.3, f'farther than half a bump: {right[:, 0].min():.2f} to {right[:, 1].max():.2f}')
    border = S[[0, 127]]; expect(np.abs(border).max() <= 2 * m, f'the border stands {np.abs(border).max():.2f} m off')


@case('a level place is flat as a surface, also where the cells are wider than the place, and has no cliff round it')
def _():
    g = scene.ground(200, relief=6, backdrop_rise=16, near=(0, -70), level=[(60, 40, 3), (-60, 30, 6)]); S = scene.Surface(g)
    for x, y, r in ((60, 40, 3), (-60, 30, 6)):
        h = [S.height(x + a * r * math.cos(t), y + a * r * math.sin(t)) for a in (0, .3, .6, .85, .98) for t in np.linspace(0, 6.28, 40)]; expect(max(h) - min(h) < .02, f'r={r}: {max(h) - min(h):.2f} m of height inside the level place')
        ring = np.array([[S.height(x + d * math.cos(t), y + d * math.sin(t)) for d in np.arange(r, 3 * r, r / 6)] for t in np.linspace(0, 6.28, 24)]); steep = np.degrees(np.arctan(np.abs(np.diff(ring, axis=1)).max() / (r / 6))); expect(steep < 40, f'r={r}: {steep:.0f} degrees round the level place')
    raises(lambda: scene.ground(40, level=[(30, 0, 5)]), 'does not lie on'); raises(lambda: scene.ground(40, level=[(0, 0)]), 'radius'); n = len(bpy.data.objects); raises(lambda: scene.ground(40, at=(0, 0)), '(x, y, z)'); expect(len(bpy.data.objects) == n, 'a refused ground stayed in the scene')


@case('by default the middles stay half the sum of the half widths apart, upright leans as much as asked, and bury presses in a share')
def _():
    g = sheet(40); g['environment'] = 'ground'; box = [block('b', 2, 2, link=False)]
    s = scene.scatter(box, g, count=400, size=(1, 1)); near(nearest(places(s)).min(), math.sqrt(2), .06, 'default spacing of boxes 2 m wide, measured corner to middle')
    tilted = sheet(40, 30, name='tilted', at=(100, 0, 0)); s = scene.scatter(box, tilted, count=10, upright=.5, name='half')
    lean = [math.degrees(M.col[2].xyz.normalized().angle(Vector((0, 0, 1)))) for _, M in scene.placements(s)]; near(float(np.mean(lean)), 15, .5, 'lean with upright=.5 on 30 degrees')
    s = scene.scatter(box, g, count=10, bury=.25, size=(1, 1), name='stones'); near(places(s)[:, 2].mean(), -.52, 1e-3, 'bury=.25 of a 2 m piece'); quiet(ec.footing([s], quiet=True), 'under the ground')


@case('keeping clear of trees keeps off their feet; crowns=True keeps off the whole crown')
def _():
    g = sheet(60); g['environment'] = 'ground'; t = bpy.data.collections.new('tree'); block('trunk', .4, 3, collection=t); block('crown', 6, 2, z=3, collection=t)
    whole = bpy.data.collections.new('src'); whole.children.link(t); trees = scene.scatter(whole, g, count=20, size=(1, 1), name='trees'); T = places(trees)
    stone = [block('stone', .2, .2, link=False)]
    d = nearest(places(scene.scatter(stone, g, count=3000, spacing=0, keep_clear_of=[trees], name='under')), T).min(); between(d, .25, 1.0, 'nearest stone to a trunk')
    d = nearest(places(scene.scatter(stone, g, count=3000, spacing=0, keep_clear_of=[trees], crowns=True, name='outside')), T).min(); between(d, 3.9, 4.6, 'nearest stone with crowns=True')


@case('the places depend on the name and the earlier scatters, not on other objects in the file')
def _():
    g = sheet(40); g['environment'] = 'ground'; c = sources(); s = scene.scatter(c, g, count=50, name='w'); P = places(s); bpy.data.objects.remove(s)
    bpy.data.objects.new('w', None); s = scene.scatter(c, g, count=50, name='w'); expect(np.allclose(places(s), P), 'an unrelated object of that name moved every copy')


@case('paint is read from any channel, and wrong arguments are refused in words')
def _():
    o = sheet(10, n=10); right = co(o)[:, 0] > 0; col = o.data.color_attributes.new('dab', 'FLOAT_COLOR', 'POINT'); rgba = np.zeros((len(right), 4), np.float32); rgba[right, 1] = 1; col.data.foreach_set('color', rgba.ravel())
    scene.layered_ground(o, [dict(name='a', color='#888888'), dict(name='b', color='#444444')], {'b': dict(paint='dab')}); expect(np.array_equal(attr(o, 'mask.b') > .5, right), 'paint in pure green is not read')
    o.vertex_groups.new(name='other').add([int(i) for i in np.flatnonzero(~right)], 1.0, 'REPLACE'); o.vertex_groups.new(name='mine').add([int(i) for i in np.flatnonzero(right)], 1.0, 'REPLACE')
    scene.layered_ground(o, [dict(name='a', color='#888888'), dict(name='b', color='#444444')], {'b': dict(paint='mine')}); expect(np.array_equal(attr(o, 'mask.b') > .5, right), 'another vertex group was read')
    o['environment'] = 'ground'; c = sources()
    for k, text in ((dict(height=3), 'height='), (dict(height=(5, 1)), 'height='), (dict(size=1), 'size='), (dict(margin=-5), 'under 0'), (dict(spacing=-1), 'under 0'), (dict(sink=-3), 'under 0'), (dict(upright=7), 'upright='), (dict(bury=.9), 'bury=')):
        raises(lambda: scene.scatter(c, o, count=5, **k), text)
    raises(lambda: scene.scatter(c, [], count=5), 'no ground')


@case('a part of a source hidden from the render is named')
def _():
    g = sheet(30); g['environment'] = 'ground'; t = bpy.data.collections.new('tree'); block('trunk', .4, 3, collection=t); crown = block('crown', 2, 2, z=3, collection=t); whole = bpy.data.collections.new('src'); whole.children.link(t)
    scene.scatter(whole, g, count=5); quiet(ec.drawn(quiet=True), 'hidden'); crown.hide_render = True; notes = ec.drawn(quiet=True); named(notes, 'a part of the source'); expect(notes[0].severity == 'should fix', f'{notes}')


@case('a ground that has its layers hands them to the patch')
def _():
    g = scene.ground(60); m = scene.layered_ground(g, [dict(name='a', color='#888888')]); cam = camera((0, -21, scene.height_at(0, -21, on=g) + 1.7)); expect(list(scene.foreground_patch(cam, g, reach=8).data.materials) == [m], 'the patch has not the material of the ground')


@case('a border between layers is broken, and one layer alone is not one even colour over a field')
def _():
    o = sheet(12, n=120); x = co(o)[:, 0]; o.data.attributes.new('soft', 'FLOAT', 'POINT').data.foreach_set('value', np.clip(x / 8 + .5, 0, 1).astype(np.float32))
    scene.layered_ground(o, [dict(name='red', color='#c01010', grain=.05), dict(name='green', color='#10c010', grain=.05)], {'green': dict(paint='soft')})
    sc = bpy.context.scene; cam = camera((0, 0, 30), pitch=0, size=(128, 128)); cam.data.type = 'ORTHO'; cam.data.ortho_scale = 12
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun); sun.data.energy = 2; sun.rotation_euler.x = math.radians(45)
    def shot(name):
        sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.view_settings.view_transform = 'Standard'; sc.render.filepath = out(name); bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(sc.render.filepath); return np.array(im.pixels[:]).reshape(128, 128, 4)[:, :, :3]
    a = shot('border.png'); green = (a[:, :, 1] > a[:, :, 0]).astype(float); cross = np.array([row.size - row.sum() for row in green]); blocks = green.reshape(16, 8, 128).mean(1)
    mixed = ((green[:, 1:] != green[:, :-1]).sum(1)); expect(float(np.median(mixed)) >= 3, f'a row changes colour {np.median(mixed):.0f} times: the border is a clean line')
    big = sheet(120, n=20, name='field'); bpy.data.objects.remove(o); scene.layered_ground(big, [dict(name='grass', color='#4e6b2c', grain=.05)]); cam.data.ortho_scale = 120
    b = shot('field.png').mean(2).reshape(16, 8, 16, 8).mean((1, 3)); expect(b.std() / b.mean() > .007, f'squares of 7.5 m differ by {b.std() / b.mean() * 100:.1f} %: one flat colour')


@case('the pattern of a layer is as wide as its grain')
def _():
    o = sheet(4); m = scene.layered_ground(o, [dict(name='a', color='#888888', grain=.2)])
    scales = [round(float(n.inputs['Scale'].default_value), 2) for n in m.node_tree.nodes if n.type == 'TEX_NOISE']; expect(5.0 in scales, f'noise scales {scales}: a grain of .2 m is 5 to the metre')


@case('the numbers asked count the thinning of patches and the soft edges of slope and height')
def _():
    g = sheet(200, n=40); g['environment'] = 'ground'; c = [block('b', .2, 1, link=False)]
    s = scene.scatter(c, g, per_m2=.1, spacing=0, patches=(20, .5)); between(s['asked'] / (.1 * 40000 * .5), .45, .82, 'asked in patches over half, thinner toward their edges')
    edge = sheet(100, 30, name='at the limit', at=(300, 0, 0)); s = scene.scatter(c, edge, per_m2=.1, spacing=0, slope=(0, 30), name='soft'); between(s['asked'] / (.1 * 10000), .45, .55, 'asked where the slope is just at the limit')
    ramp = sheet(100, 30, name='ramp', at=(600, 0, 0)); s = scene.scatter(c, ramp, count=2000, spacing=0, height=(None, 0), fade=6, name='below'); z = places(s)[:, 2]; expect((z > 3.2).sum() == 0 and (z > .6).sum() > 20, f'{(z > 3.2).sum()} above 3.2 m, {(z > .6).sum()} in the soft edge')


@case('the checks measure: how much of the picture ends, how large a thing is, how coarse the ground is, and every object that wears a layer')
def _():
    g = sheet(400, n=2); g['environment'] = 'ground'; cam = camera((0, -100, 1.7)); wall = block('wall', 1, 40, z=-5, at=(-100, 0, 0)); wall.scale = (200, 1, 1); bpy.context.view_layer.update()
    n = ec.horizon(cam, quiet=True); named(n, 'end of the ground'); share = float(n[0].split('across ')[1].split(' %')[0]); between(share, 35, 65, 'share of the picture where the ground ends, the left half walled off'); bpy.data.objects.remove(wall)
    tall = bpy.data.collections.new('tall'); block('stem', .5, 8, collection=tall); block('head', 30, 2, z=8, collection=tall); src = bpy.data.collections.new('wide'); src.children.link(tall)
    big = scene.scatter(src, sheet(4, name='spot', at=(36, -40, 0)), count=60, spacing=0, size=(1, 1)); quiet(ec.unseen(cam, quiet=True), 'outside the picture'); bpy.data.objects.remove(big)
    coarse = sheet(200, n=400, name='coarse'); coarse['environment'] = 'ground'; bpy.data.objects.remove(g); cam.location = (0, -50, 1.7); bpy.context.view_layer.update(); named(ec.foreground(cam, quiet=True), 'pixels across')
    flat, steep = sheet(20, name='first'), sheet(20, 50, name='second', at=(40, 0, 0)); scene.layered_ground([flat, steep], [dict(name='soil', color='#888888'), dict(name='rock', color='#444444')], {'rock': dict(slope=(40, 90))}); quiet(ec.sizes(cam, quiet=True), 'shows nowhere')


@case('a ground not told otherwise has relief, rise and hills in proportion to its size')
def _():
    a = co(scene.ground(200, seed=7)); b = co(scene.ground(200, relief=3, backdrop_rise=16, hill=50, seed=7, name='told')); expect(a.shape == b.shape and np.allclose(a, b, atol=1e-4), 'the defaults are not 1.5 %, 8 % and a quarter of the size')


@case('deleted scatters leave no collections or node groups behind')
def _():
    g = sheet(30); g['environment'] = 'ground'; c = sources(); n = len(bpy.data.collections), len(bpy.data.node_groups)
    for k in range(3): bpy.data.objects.remove(scene.scatter(c, g, count=5))
    s = scene.scatter(c, g, count=5); bpy.data.objects.remove(s); s = scene.scatter(c, g, count=5)
    expect(len(bpy.data.node_groups) == n[1] + 1 and len(bpy.data.collections) == n[0] + 1 + len(s['wrapper'].children), f'{len(bpy.data.collections) - n[0]} collections and {len(bpy.data.node_groups) - n[1]} node groups after one scatter'); expect(len(places(s)) == 5, 'the sweep took the copies')


@case('with margin 0, everything inside a large flat or boxy object is kept clear, wherever it stands and however it is turned')
def _():
    rng = np.random.default_rng(3); inside = rng.uniform(-.49, .49, (2000, 2))
    for kind, side in (('plane', 5), ('plane', 20), ('plane', 100), ('box', 20), ('box', 100)):
        for k, (at, turn) in enumerate((((0, 0), 0), ((8, -8), .6), ((70, 70), 2.2))):
            o = sheet(side, n=1, name=f'{kind}{side}_{k}', at=(*at, 0)) if kind == 'plane' else block(f'{kind}{side}_{k}', side, 3, at=(*at, 0))
            o.rotation_euler.z = turn; bpy.context.view_layer.update(); taken = scene._clearance([o], 0.0)
            c, s_ = math.cos(turn), math.sin(turn); P = inside * side @ np.array([[c, s_], [-s_, c]]) + at
            missed = sum(not taken(p) for p in P); expect(not missed, f'{kind} of {side} m at {at}, turned {turn}: {missed} of 2000 points inside count as free')
            expect(not taken(np.array(at) + (side * .75, 0)), f'{kind} of {side} m: a point well outside is kept clear'); bpy.data.objects.remove(o)


@case('a strip left between two large objects is filled as asked, and nothing grows inside them')
def _():
    g = sheet(200, n=100); g['environment'] = 'ground'; c = [block('b', .2, .2, link=False)]
    for width in (1, 2):
        walls = [block(f'w{width}{i}', 100 - width / 2, 1, at=(i * (100 + width / 2) / 2, 0, -2)) for i in (-1, 1)]
        for w in walls: w.scale.y = 400 / (100 - width / 2)
        bpy.context.view_layer.update(); t = scene.scatter(c, g, per_m2=.5, spacing=0, keep_clear_of=walls, name=f'strip{width}'); P = places(t)
        expect(np.abs(P[:, 0]).max() <= width / 2 + .01, f'{(np.abs(P[:, 0]) > width / 2 + .01).sum()} grow inside the objects kept clear'); between(t['asked'], 78 * width, 122 * width, f'asked on a strip of {width} m'); expect(t['count'] == t['asked'], f'{t["count"]} of {t["asked"]}')
        for w in walls: bpy.data.objects.remove(w)


# ------------------------------------------------------------------ the backdrop
def open_land(yaw=0, rise=0, at=(0, 0, 0), size=200):
    """A ground whose end shows, and a camera at eye height on it, turned by yaw."""
    g = scene.ground(size, relief=2, backdrop_rise=rise, seed=3, at=at); c, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    x, y = at[0] + size * .35 * s_, at[1] - size * .35 * c
    return g, camera((x, y, scene.height_at(x, y, on=g) + 1.7), lens=32, size=(320, 180), yaw=yaw)


def shows(cam, columns=96, rows=240):
    """What the picture shows: {object name: pixels of a columns x rows grid}, None for the sky."""
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); corners = scene.frame_of(cam); n = {}
    for u in (np.arange(columns) + .5) / columns:
        for v in (np.arange(rows) + .5) / rows:
            eye, way = scene.ray(cam, u, v, corners); ok, where, _, _, o, _ = sc.ray_cast(dg, eye, way)
            while ok and o.get('air'): ok, where, _, _, o, _ = sc.ray_cast(dg, where + way * .01, way)
            n[o.name if ok else None] = n.get(o.name if ok else None, 0) + 1
    return n


def elevation(cam, o):
    """Degrees above eye level of the outline of an object against the sky: the mean over the middle of the view, direction by direction."""
    P = co(o) - np.array(cam.matrix_world.translation); f = np.array(cam.matrix_world.to_quaternion() @ Vector((0, 0, -1)))[:2]; f /= np.linalg.norm(f)
    d = np.hypot(P[:, 0], P[:, 1]); a = np.arctan2(P[:, 0] * f[1] - P[:, 1] * f[0], P[:, :2] @ f); keep = np.abs(a) < math.radians(25); up = np.degrees(np.arctan2(P[keep, 2], d[keep])); a = a[keep]
    k = ((a + math.radians(25)) / math.radians(50) * 20).astype(int).clip(0, 19)
    return float(np.mean([up[k == i].max() for i in range(20) if (k == i).any()]))


def render(path, samples=6):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = samples; sc.cycles.use_denoising = False; sc.view_settings.view_transform = 'Standard'; sc.render.filepath = out(path); bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath, check_existing=False); w, h = im.size; px = np.array(im.pixels[:]).reshape(h, w, 4)[..., :3]; bpy.data.images.remove(im); return px


def sunlight(azimuth=-60, elevation=30):
    import studio
    studio.daylight(elevation=elevation, azimuth=azimuth)


@case('ridges close an open horizon: three ranges beyond the ground, each standing higher than the one before, all of them seen')
def _():
    for yaw, rise, at, size in ((0, 0, (0, 0, 0), 200), (130, 0, (0, 0, 0), 200), (-75, 12, (300, -200, 40), 120)):
        bpy.ops.wm.read_factory_settings(use_empty=True); g, cam = open_land(yaw, rise, at, size)
        if not rise: named(ec.horizon(cam, quiet=True), 'end of the ground')
        made = scene.ridges(cam, g); bpy.context.view_layer.update(); quiet(ec.horizon(cam, quiet=True), 'end of the ground')
        el = [elevation(cam, r) for r in made]; expect(len(made) == 3 and el[0] + .5 < el[1] < el[2] - .5, f'yaw {yaw}: the crests stand {np.round(el, 1)} degrees up')
        expect(el[0] > elevation(cam, g) + .5, f'yaw {yaw}: the first ridge ({el[0]:.1f} degrees) does not stand over the ground ({elevation(cam, g):.1f})')
        seen = shows(cam); share = [seen.get(r.name, 0) / (96 * 240) for r in made]; expect(min(share) > .008, f'yaw {yaw}: shares of the picture {np.round(share, 3)}')
        d = [float(np.hypot(*(co(r)[:, :2] - np.array(cam.location)[:2]).T).max()) for r in made]; expect(d[0] < d[1] < d[2] < cam.data.clip_end, f'reach {np.round(d)} m, clip end {cam.data.clip_end:.0f}')
        P = co(made[0]) - np.array(cam.location); far = np.hypot(*(co(g)[:, :2] - np.array(cam.location)[:2]).T).max(); expect(np.hypot(P[:, 0], P[:, 1]).min() > min(far, 150), f'a ridge comes to {np.hypot(P[:, 0], P[:, 1]).min():.0f} m')
        metric(f'crest of the farthest ridge, yaw {yaw}', el[2], unit='deg')


@case('ridges close the view from a height too, and over a ground whose edge lies far below the camera')
def _():
    g, cam = open_land(); cam.location.z += 25; cam.rotation_euler.x = math.radians(80); bpy.context.view_layer.update(); named(ec.horizon(cam, quiet=True), 'end of the ground')
    scene.ridges(cam, g); quiet(ec.horizon(cam, quiet=True), 'end of the ground')


@case('ridges are refused where they cannot stand: inside the ground, under the camera, not one behind the other')
def _():
    g, cam = open_land(); n = len(bpy.data.objects)
    raises(lambda: scene.ridges(cam, g, distances=(80, 900, 2000)), 'beyond the ground')
    raises(lambda: scene.ridges(cam, g, distances=(900, 500, 2000)), 'farther than')
    raises(lambda: scene.ridges(cam, g, above=(1, 2)), 'one for each')
    cam.rotation_euler.x = 0; bpy.context.view_layer.update(); raises(lambda: scene.ridges(cam, g), 'straight down')
    expect(len(bpy.data.objects) == n, 'a refusal left something behind')


@case('a ridge changes nothing in the foreground: it throws no shadow and shuts out no sky')
def _():
    g, cam = open_land(); sunlight(azimuth=180, elevation=4); scene.layered_ground(g, [dict(name='soil', color='#808080', bump=0)]); low = render('ridge_off.png')[:40].mean()
    made = scene.ridges(cam, g, above=(6, 9, 12)); high = render('ridge_on.png')[:40].mean(); near(high / low, 1, .04, 'light on the ground before the lens, with the sun behind ridges 12 degrees high')
    for r in made: expect(not r.visible_shadow and not r.visible_diffuse, f'{r.name} takes part in the light')


@case('haze sets the ridges apart: the farther one is closer to the colour of the sky')
def _():
    import air
    g, cam = open_land(); sunlight(azimuth=-60, elevation=25); made = scene.ridges(cam, g, color=('#25301c',) * 3); air.fog(visibility=5000, height=0)
    px = render('ridge_haze.png', 12); sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); corners = scene.frame_of(cam); got = {r.name: [] for r in made}; sky = []
    for i in range(0, 320, 4):
        for j in range(60, 180):
            eye, way = scene.ray(cam, (i + .5) / 320, (j + .5) / 180, corners); at = eye; name = None
            for _ in range(3):
                ok, where, _, _, o, _ = sc.ray_cast(dg, at, way)
                if not ok: break
                if o.get('air'): at = where + way * .01; continue
                name = o.name; break
            if name in got: got[name].append(px[j, i])
            elif name is None and j < 130: sky.append(px[j, i])
    far = [float(np.linalg.norm(np.median(got[r.name], axis=0) - np.median(sky, axis=0))) for r in made]
    expect(far[0] > far[1] * 1.15 > far[2] * 1.32, f'distance from the sky in colour, near to far: {np.round(far, 3)}')


def painted(w=640, h=360, top=(.1, .2, .8), low=(.5, .3, .1), name='view'):
    """A picture of two flat colours, sky above the middle and land below."""
    im = bpy.data.images.new(name, w, h, alpha=True); a = np.ones((h, w, 4), np.float32); a[h // 2:, :, :3] = top; a[:h // 2, :, :3] = low; im.pixels.foreach_set(a.ravel()); im.pack(); return im


@case('a picture backdrop fills the view behind the ground with its own colours, its horizon at eye level, lit by nothing')
def _():
    g, cam = open_land(yaw=40); sunlight(); im = painted(); p = scene.picture(im, cam, distance=600, on=g); quiet(ec.horizon(cam, quiet=True), 'end of the ground')
    px = render('picture.png'); near(float(np.abs(px[170, 40:280] - (.1, .2, .8)).max()), 0, .03, 'the sky of the picture at the top of the frame')
    eye = cam.matrix_world.translation; edge = [float(np.linalg.norm(co(p)[i][:2] - np.array(eye)[:2])) for i in range(4)]; expect(min(edge) >= 599, f'the plane stands {min(edge):.0f} m off')
    seen = shows(cam); expect(seen.get(None, 0) == 0, f'{seen.get(None)} pixels of sky beside the picture'); expect(not p.visible_shadow and not p.visible_diffuse, 'the picture takes part in the light')
    mid = render('picture_mid.png')[:, 160]; change = int(np.flatnonzero(np.abs(mid - (.1, .2, .8)).max(1) > .1).max()); near(change / 180, .5, .04, 'the row where the land of the picture ends, for a level camera')
    bpy.data.objects.remove(p); cam.location.z += 25; bpy.context.view_layer.update(); p = scene.picture(im, cam, distance=600, on=g, horizon=.02); quiet(ec.horizon(cam, quiet=True), 'end of the ground'); expect(shows(cam).get(None, 0) == 0, f'{shows(cam).get(None)} pixels of sky under a picture with its horizon at its foot')
    cam.location.z -= 25; bpy.context.view_layer.update()
    for other in (painted(200, 400, name='tall'), painted(900, 200, name='wide')):
        bpy.data.objects.remove(p); p = scene.picture(other, cam, distance=600, on=g); expect(shows(cam).get(None, 0) == 0, f'{other.name}: sky beside the picture'); v = co(p); aspect = p['pixel'] and float(np.linalg.norm(v[1] - v[0])) / other.size[0]; near(aspect, p['pixel'], p['pixel'] * .01, 'metres to a pixel')


@case('a backdrop that cannot be seen as meant is named: beyond the clip end, never in the picture, lost in haze')
def _():
    import air
    g, cam = open_land(); sunlight(); made = scene.ridges(cam, g); quiet(ec.backdrop(cam, quiet=True), 'clip end'); quiet(ec.backdrop(cam, quiet=True), 'never in the picture'); expect(not ec.backdrop(cam, quiet=True), f'a sound backdrop: {ec.backdrop(cam, quiet=True)}')
    cam.data.clip_end = 1000; named(ec.backdrop(cam, quiet=True), 'clip end'); cam.data.clip_end = 5000
    air.fog(visibility=700, height=0); named(ec.backdrop(cam, quiet=True), 'lost in the haze'); air.fog(visibility=8000, height=0); quiet(ec.backdrop(cam, quiet=True), 'lost in the haze')
    air.clear(); wall = block('wall', 300, 120, at=(0, cam.location.y + 250, -10)); named(ec.backdrop(cam, quiet=True), 'never in the picture'); named(ec.check(cam, quiet=True), 'never in the picture')


@case('a picture that does not suit the scene is named: its light from another side, too coarse, cutting into the land')
def _():
    g, cam = open_land(); sunlight(azimuth=-60); p = scene.picture(painted(1280, 720), cam, distance=600, on=g, light=-120); quiet(ec.backdrop(cam, quiet=True), 'light'); quiet(ec.backdrop(cam, quiet=True), 'coarse')
    import studio
    sun = next(o for o in bpy.context.scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN'); f = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1)); right = cam.matrix_world.to_quaternion() @ Vector((1, 0, 0))
    to = sun.matrix_world.to_3x3() @ Vector((0, 0, 1)); bearing = math.degrees(math.atan2(to.dot(right), to.dot(f)))
    p['light'] = bearing + 30; quiet(ec.backdrop(cam, quiet=True), 'light'); p['light'] = bearing + 100; named(ec.backdrop(cam, quiet=True), 'light'); p['light'] = bearing + 360; quiet(ec.backdrop(cam, quiet=True), 'light')
    bpy.data.objects.remove(p); p = scene.picture(painted(100, 56, name='small'), cam, distance=600, on=g); named(ec.backdrop(cam, quiet=True), 'coarse')
    bpy.data.objects.remove(p); raises(lambda: scene.picture(painted(), cam, distance=60, on=g), 'beyond the ground')
    p = scene.picture(painted(1280, 720), cam, distance=600, on=g); g.scale = (10, 10, 1); bpy.context.view_layer.update(); named(ec.backdrop(cam, quiet=True), 'cuts into the land')


# ------------------------------------------------------------------ the backdrop beside the other tools (review of pull request 128)
def daylit(): sunlight(); return open_land()


def crest(cam, o):
    """(bearing from straight ahead, degrees up) of the outline of a ridge, in 60 steps across the picture."""
    P = co(o) - np.array(cam.matrix_world.translation); f = np.array(cam.matrix_world.to_quaternion() @ Vector((0, 0, -1)))[:2]; f /= np.linalg.norm(f)
    a = np.arctan2(P[:, 0] * f[1] - P[:, 1] * f[0], P[:, :2] @ f); up = np.degrees(np.arctan2(P[:, 2], np.hypot(P[:, 0], P[:, 1]))); edges = np.linspace(-.5, .5, 61)
    return np.array([up[(a >= lo) & (a < hi)].max() for lo, hi in zip(edges, edges[1:])])


@case('a backdrop changes neither the haze nor what the lighting tools take for the subject')
def _():
    import air, studio, shot_check
    g, cam = daylit(); cube = block('cube', 2, 2, at=(0, cam.location.y + 20, scene.height_at(0, cam.location.y + 20, on=g)))
    def taken():
        box = air.fog(visibility=2000); kept = (box['low'], box['height'], min((box.matrix_world @ Vector(c)).z for c in box.bound_box)); air.clear()
        own = studio.camera(None, size=(320, 180)); at = own.location.copy(); end = own.data.clip_end; bpy.data.objects.remove(own); bpy.context.scene.camera = cam
        subject = sorted(o.name for o in shot_check._subject(None)); mid, r = studio.bounds(); return np.array(kept), np.array(at), subject, r, end, len(studio.surface())
    before = taken(); made = scene.ridges(cam, g); scene.picture(painted(), cam, distance=600, on=g); after = taken()
    near(float(np.abs(after[0] - before[0]).max()), 0, .01, 'floor, height and foot of the haze, with and without the backdrop')
    near(float(np.abs(after[1] - before[1]).max()), 0, .01, 'where studio.camera() stands'); expect(after[2] == before[2], f'the subject became {after[2]}'); near(after[3], before[3], .01, 'the radius of the scene'); near(after[5], before[5], 0, 'points of the surface')
    far = max((v - Vector(after[1])).length for o in made for v in [o.matrix_world @ Vector(c) for c in o.bound_box]); expect(after[4] > far, f'the clip end of a new camera is {after[4]:.0f} m and a ridge lies {far:.0f} m off')
    small = studio.camera([cube], size=(320, 180)); reach = max((o.matrix_world @ Vector(c) - small.location).length for o in made for c in o.bound_box); expect(small.data.clip_end > reach, f'a new camera on a small subject clips at {small.data.clip_end:.0f} m, short of a ridge at {reach:.0f} m'); bpy.data.objects.remove(small); bpy.context.scene.camera = cam
    box = air.fog([cube], visibility=7000); wide = max((box.matrix_world @ Vector(c)).y for c in box.bound_box) - cam.location.y; expect(wide > 2000, f'the haze reaches {wide:.0f} m, short of the far ridge')
    air.clear(); cam.data.clip_end = 100; air.fog(visibility=7000); air.clear(); expect(cam.data.clip_end > 2000, f'air.clear() left a clip end of {cam.data.clip_end:.0f} m')


@case('the review takes what stands round the subject, backdrop too, for set')
def _():
    import review
    g, cam = daylit(); hero = block('hero', 2, 3, at=(0, cam.location.y + 12, scene.height_at(0, cam.location.y + 12, on=g))); made = scene.ridges(cam, g)
    patch = scene.foreground_patch(cam, g, reach=14)
    taken = {o.name for o in review._set_pieces(bpy.context.scene)}; expect({g.name, patch.name, *[r.name for r in made]} <= taken and 'hero' not in taken, f'taken as set: {sorted(taken)}')
    mark = block('marked', .4, .4, at=(2, cam.location.y + 9, 3)); mark['environment'] = 'patch'; expect('marked' in {o.name for o in review._set_pieces(bpy.context.scene)}, 'what is marked as a patch is not taken for set, small as it is')
    taken = {o.name for o in review._set_pieces(bpy.context.scene, [made[2]])}; expect(made[2].name not in taken, 'a backdrop that is the subject is taken for set')


@case('the backdrop check measures the plane where it stands, from where the camera is now')
def _():
    g = scene.ground(200, relief=3, backdrop_rise=0, near=(0, -70), seed=3); cam = camera((0, -70, scene.height_at(0, -70, on=g) + 1.7), lens=32, size=(320, 180)); sunlight()
    p = scene.picture(painted(1280, 720), cam, distance=190, on=g); quiet(ec.backdrop(cam, quiet=True), 'cuts into')
    cam.location.y = -95; bpy.context.view_layer.update(); quiet(ec.backdrop(cam, quiet=True), 'cuts into'); cam.location.y = -70; p.location.y = -80; bpy.context.view_layer.update(); named(ec.backdrop(cam, quiet=True), 'cuts into')
    p.location.y = 0; cam.data.clip_end = 400; bpy.context.view_layer.update(); quiet(ec.backdrop(cam, quiet=True), 'clip end'); cam.location.y = -370; bpy.context.view_layer.update(); named(ec.backdrop(cam, quiet=True), 'clip end'); cam.location.y = -70; cam.data.clip_end = 5000; bpy.context.view_layer.update()
    far = scene.ground(40, relief=1, seed=4, at=(900, cam.location.y + 190, 0), name='elsewhere'); quiet(ec.backdrop(cam, quiet=True), 'cuts into'); bpy.data.objects.remove(far)
    bpy.data.objects.remove(p); made = scene.ridges(cam, g); quiet(ec.backdrop(cam, quiet=True), 'cuts into'); g.scale = (6, 6, 1); bpy.context.view_layer.update(); named(ec.backdrop(cam, quiet=True), 'cuts into')


@case('a backdrop that is broken is named: no material, no file, not seen by the camera, no longer filling the frame, colours changed')
def _():
    g, cam = daylit(); sc = bpy.context.scene; sc.view_settings.view_transform = 'Standard'
    made = painted(1280, 720); made.filepath_raw = out('view.png'); made.file_format = 'PNG'; made.save(); import shutil
    shutil.copy(out('view.png'), out('moved.png')); p = scene.picture(out('moved.png'), cam, distance=600, on=g); expect(not ec.backdrop(cam, quiet=True), f'a sound picture: {ec.backdrop(cam, quiet=True)}')
    sc.view_settings.view_transform = 'AgX'; named(ec.backdrop(cam, quiet=True), 'view transform'); sc.view_settings.view_transform = 'Standard'
    cam.rotation_euler.z = math.radians(34); bpy.context.view_layer.update(); named(ec.backdrop(cam, quiet=True), 'fills the frame'); cam.rotation_euler.z = 0; cam.data.lens = 16; bpy.context.view_layer.update(); named(ec.backdrop(cam, quiet=True), 'fills the frame'); cam.data.lens = 32; bpy.context.view_layer.update()
    p.visible_camera = False; named(ec.backdrop(cam, quiet=True), 'never in the picture'); p.visible_camera = True
    os.remove(out('moved.png')); named(ec.backdrop(cam, quiet=True), 'missing'); p.data.materials.clear(); named(ec.backdrop(cam, quiet=True), 'no picture')


@case('where a picture is see-through the sky of the world shows, not black')
def _():
    g, cam = daylit(); w = bpy.context.scene.world = bpy.data.worlds.new('red'); w.node_tree.nodes['Background'].inputs['Color'].default_value = (1, 0, 0, 1)
    im = painted(); a = np.empty(640 * 360 * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(360, 640, 4); a[250:, :, 3] = 0; im.pixels.foreach_set(a.ravel()); im.pack()
    scene.picture(im, cam, distance=600, on=g); px = render('alpha.png'); near(float(np.abs(px[170, 40:280] - (1, 0, 0)).max()), 0, .05, 'the red sky of the world through the clear part of the picture')
    near(float(np.abs(px[108, 40:280] - (.1, .2, .8)).max()), 0, .05, 'the opaque sky of the picture')


@case('a picture keeps its sides, its shape and its horizon, and draws its lowest row down to the ground')
def _():
    g, cam = daylit(); sc = bpy.context.scene; W, H = 1280, 720; a = np.ones((H, W, 4), np.float32); a[..., :3] = (.5, .3, .1); a[216:, :, :3] = (.1, .2, .8)          # its horizon at .3
    a[300:480, 240:420, :3] = (1, 1, 1); a[:3, :, :3] = (0, 1, 0); im = bpy.data.images.new('marked', W, H, alpha=True); im.pixels.foreach_set(a.ravel()); im.pack()
    p = scene.picture(im, cam, distance=600, on=g, horizon=.3); px = render('marked.png')
    white = np.argwhere((px[96:] > .9).all(2)); expect(len(white) > 20, f'the mark is not seen ({len(white)} pixels)'); rows, cols = white[:, 0], white[:, 1]
    expect(cols.mean() < 150, f'the mark, painted left of the middle, is seen at column {cols.mean():.0f} of 320'); near((cols.max() - cols.min() + 1) / (rows.max() - rows.min() + 1), 1.0, .1, 'width over height of a square mark')
    middle = px[:, 160]; land = int(np.flatnonzero(np.abs(middle - (.1, .2, .8)).max(1) > .1).max()); near(land / 180, .5, .04, 'the row of the horizon of the picture, for a level camera')
    bpy.data.objects.remove(p); cam.location.z += 40; cam.rotation_euler.x = math.radians(72); bpy.context.view_layer.update(); p = scene.picture(im, cam, distance=600, on=g, horizon=.02)
    uv = [d.uv.copy() for d in p.data.uv_layers[0].data]; low = co(p)[0][2]; bottom = cam.location.z - (co(p)[2][2] - cam.location.z) * .02 / .98
    expect(low < bottom - 1 and uv[0].y < 0, f'the skirt ends {bottom - low:.0f} m under the picture with v = {uv[0].y:.2f}')
    at = Vector((0, float(co(p)[0][1]), (low + bottom) / 2)); from bpy_extras.object_utils import world_to_camera_view
    q = world_to_camera_view(sc, cam, at)
    if 0 < q.y < 1: px = render('skirt.png'); seen = px[int(q.y * 180), 160]; expect(seen[1] > .5 and seen[0] < .3, f'under the picture shows {np.round(seen, 2)}, not its lowest row')


@case('a second call replaces a backdrop, and wrong arguments are refused before anything is made')
def _():
    g, cam = daylit()
    for _i in range(2): made = scene.ridges(cam, g); p = scene.picture(painted(), cam, distance=600, on=g)
    have_ = [o.name for o in bpy.context.scene.objects if o.get('environment') == 'backdrop']; expect(sorted(have_) == ['picture', 'ridge 1', 'ridge 2', 'ridge 3'], f'after two calls: {have_}')
    text = out('not_a_picture.png'); open(text, 'w').write('no picture')
    good = painted(name='spare'); count = lambda: (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.materials), len(bpy.data.images)); n = count()
    for bad, say in ((lambda: scene.picture(good, cam, on=g, light='left'), 'light'), (lambda: scene.picture(good, cam, on=g, light=math.nan), 'light'), (lambda: scene.picture(good, cam, on=g, distance=math.nan), 'distance'), (lambda: scene.picture(good, cam, on=g, distance=math.inf), 'distance'),
                     (lambda: scene.picture(good, cam, on=g, horizon=0), 'horizon'), (lambda: scene.picture(good, cam, on=g, horizon=1.5), 'horizon'), (lambda: scene.picture(text, cam, on=g), 'no pixels'), (lambda: scene.picture(7, cam, on=g), 'no pixels'),
                     (lambda: scene.ridges(cam, g, color='green'), 'colour'), (lambda: scene.ridges(cam, g, color=('#333333', '#444444', 'nope')), 'colour'), (lambda: scene.ridges(cam, g, distances=(450, math.nan, 2000)), 'distances'), (lambda: scene.ridges(cam, g, above=(1, 2, 95)), 'above'),
                     (lambda: scene.ridges(cam, g, above=(-1, 2, 3)), 'above'), (lambda: scene.ridges(cam, g, above=(5, 2, 1)), 'higher'), (lambda: scene.ridges(cam, g, columns=1), 'columns'), (lambda: scene.ridges(cam, g, peak=(2, 2)), 'peak'), (lambda: scene.paint_path(g, [(0, 0)]), 'two points')):
        raises(bad, say); expect(count() == n, f'refused for {say}, and {n} became {count()}')
    raises(lambda: scene.ridges(cam, g, distances=(50, 900, 2000)), 'e.g. distances=('); raises(lambda: scene.picture(good, cam, on=g, distance=50), 'e.g. distance=')
    import pathlib
    good.filepath_raw = out('spare.png'); good.file_format = 'PNG'; good.save(); scene.picture(pathlib.Path(out('spare.png')), cam, on=g)
    scene.ridges(cam, g, color=(.2, .3, .1))
    cam.data.type = 'ORTHO'; bpy.context.view_layer.update(); raises(lambda: scene.ridges(cam, g), 'orthographic')


@case('ridges that stand close together stay one behind the other')
def _():
    g = scene.ground(10, relief=.2, seed=3); cam = camera((0, -3.5, 1.7), lens=32, size=(320, 180)); made = scene.ridges(cam, g, distances=(30, 34, 38)); eye = np.array(cam.location)[:2]
    d = [np.hypot(*(co(r)[:, :2] - eye).T) for r in made]
    for a, b in zip(d, d[1:]): expect(b.min() > np.percentile(a, 80) and a.max() < b.max(), f'one reaches from {b.min():.1f} m, the one before it stands at {np.percentile(a, 80):.1f} to {a.max():.1f} m')


@case('ridges take their colour, outline, height, seed and summit from the call, and their faces have gullies')
def _():
    g, cam = daylit(); made = scene.ridges(cam, g, above=(2, 4, 6), color=('#803020', '#208030', '#203080'))
    low = [crest(cam, r) for r in made]; expect(abs(np.corrcoef(low[0], low[1])[0, 1]) < .9 and abs(np.corrcoef(low[1], low[2])[0, 1]) < .9, 'the ridges have one outline'); expect(min(c.std() for c in low) > .15, f'a crest is ruled: {[round(float(c.std()), 2) for c in low]} degrees')
    V = co(made[2]); rows = V.reshape(-1, 240, 3)[:17, :, 2]; bumps = float(np.abs(np.diff(rows[8], 2)).mean() / np.ptp(rows[:, 120])); expect(bumps > .017, f'the face of a ridge is smooth: {bumps:.4f}')
    sunlight(azimuth=180, elevation=40); px = render('ridge_colours.png', 8); sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); corners = scene.frame_of(cam)
    for k, r in enumerate(made):
        got = []
        for i in range(0, 320, 4):
            for j in range(80, 170):
                eye, way = scene.ray(cam, (i + .5) / 320, (j + .5) / 180, corners); ok, _w, _n, _f, o, _m = sc.ray_cast(dg, eye, way)
                if ok and o.name == r.name: got.append(px[j, i])
        c = np.median(got, axis=0); expect(c.argmax() == (0, 1, 2)[k], f'{r.name} of colour {k} renders {np.round(c, 2)}')
    up = [elevation(cam, r) for r in scene.ridges(cam, g, above=(2, 4, 6))]; twice = [elevation(cam, r) for r in scene.ridges(cam, g, above=(4, 8, 12))]
    for a, b, want in zip(up, twice, (2, 4, 6)): between(b - a, want * .7, want * 1.4, 'how much higher a crest stands when above= grows by so many degrees')
    one = crest(cam, scene.ridges(cam, g, seed=1)[2]); other = crest(cam, scene.ridges(cam, g, seed=2)[2]); expect(np.abs(one - other).max() > .3, 'two seeds give one outline')
    summit = crest(cam, scene.ridges(cam, g, seed=1, peak=(.75, 2.0))[2]); gain = summit - one; between(int(gain.argmax()), 36, 52, 'where of 60 steps the summit rose (.75 across)'); expect(gain.max() > 2 and gain[:15].max() < .2, f'the summit rose {gain.max():.1f} degrees, the far side {gain[:15].max():.1f}')


@case('each limit of the backdrop check holds from both sides')
def _():
    import air, studio
    g, cam = daylit(); made = scene.ridges(cam, g, distances=(1000,), above=(3,), color='#3a4630')
    def haze(v, **k): air.clear(); air.fog(visibility=v, **k); return flagged(ec.backdrop(cam, quiet=True), 'lost in the haze')
    expect(not haze(1900, height=0), '13 % of the contrast left, and called lost'); expect(haze(1300, height=0), '5 % of the contrast left, and not called lost')
    expect(not haze(1300, height=8), 'haze that lies 8 m deep does not hide a ridge 50 m high'); box = next(o for o in bpy.context.scene.objects if o.get('air') == 'fog'); air.clear(); box = air.fog(visibility=700, height=0); box.hide_render = True; quiet(ec.backdrop(cam, quiet=True), 'lost in the haze'); air.clear()
    cam.data.clip_end = 500; made[0].hide_render = True; expect(not ec.backdrop(cam, quiet=True), 'a hidden ridge was judged'); made[0].hide_render = False; cam.data.clip_end = 5000; bpy.data.objects.remove(made[0])
    p = scene.picture(painted(1280, 720), cam, distance=600, on=g, light=0); sun = next(o for o in bpy.context.scene.objects if o.type == 'LIGHT'); bpy.context.view_layer.update()
    to = sun.matrix_world.to_3x3() @ Vector((0, 0, 1)); bearing = math.degrees(math.atan2(to.x, to.y))
    for off, wrong in ((45, False), (-45, False), (56, True), (-56, True)):
        p['light'] = bearing + off; expect(flagged(ec.backdrop(cam, quiet=True), 'its light') == wrong, f'{off} degrees apart: {ec.backdrop(cam, quiet=True)}')
    p['light'] = bearing; weak = bpy.data.objects.new('fill', bpy.data.lights.new('fill', 'SUN')); weak.data.energy = .05; bpy.context.scene.collection.objects.link(weak); weak.rotation_euler = (math.radians(80), 0, math.radians(bearing + 180)); quiet(ec.backdrop(cam, quiet=True), 'its light')
    bpy.data.objects.remove(weak); p['light'] = bearing + 150; sun.rotation_mode = 'XYZ'; sun.rotation_euler = (math.radians(3), 0, 0); bpy.context.view_layer.update(); quiet(ec.backdrop(cam, quiet=True), 'its light')
    per = (2 * 600 * math.tan(cam.data.angle_x / 2)) / 320; wide = float(np.linalg.norm(co(p)[1] - co(p)[0]))
    for big, coarse in ((1.6, False), (2.6, True)):
        bpy.data.objects.remove(p); n = int(round(wide / (big * per))); p = scene.picture(painted(n, n * 9 // 16, name=f'n{n}'), cam, distance=600, on=g)
        expect(flagged(ec.backdrop(cam, quiet=True), 'coarse') == coarse, f'one pixel of the picture over {big} of the render: {ec.backdrop(cam, quiet=True)}')


@case('the path is painted as wide as asked, with an edge that wanders a little')
def _():
    g = scene.ground(40, relief=0, near=(0, 0), seed=2); scene.paint_path(g, [(0, -15), (0, 15)], width=2.0); V = co(g); m = np.array([a.value for a in g.data.attributes['path'].data])
    edge = []
    for y in np.arange(-12, 12, .6):
        row = (np.abs(V[:, 1] - y) < .15) & (V[:, 0] > 0) & (V[:, 0] < 4); x = V[row, 0][m[row] > .5]; edge.append(float(x.max()) if len(x) else 0.0)
    near(float(np.mean(edge)), 1.0, .25, 'half the width of the path'); between(float(np.std(edge)), .03, .25, 'how far the edge wanders')
    bent = scene.smooth_line([(0, 0), (10, 0), (10, 10)]); expect(bent[0] == (0, 0) and bent[-1] == (10, 10) and max(math.dist(p, (10, 0)) < 1.0 for p in bent) is False, f'the corner is not cut: {min(math.dist(p, (10, 0)) for p in bent):.2f} m')


@case('the drawn ground code in references/assembly.md runs: every colour it names reaches the picture')
def _():
    import toon
    text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills', 'blender-environments', 'references', 'assembly.md'), encoding='utf-8').read(); code = text.split('```python\n')[2].split('```')[0]
    g = scene.ground(200, relief=2, near=(0, -70), seed=3); cam = camera((0, -70, scene.height_at(0, -70, on=g) + 1.7), pitch=84, lens=32, size=(320, 180)); space = {'g': g, 'cam': cam}; exec(code, space)
    sc = bpy.context.scene; sc.view_settings.view_transform = 'Standard'; sc.render.engine = 'CYCLES'; sc.cycles.samples = 2; sc.cycles.use_denoising = False; sc.render.filepath = out('drawn_code.png'); bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath, check_existing=False); px = np.array(im.pixels[:]).reshape(180, 320, 4)[:80, :, :3].reshape(-1, 3)
    for name in ('#7fae45', '#71a23e', '#e2c98c'):                          # Cycles has no shadow test for a drawn material: each shows its shadow tone
        tone = toon.shadow_of(name); share = float((np.abs(px - np.array([int(tone[i:i + 2], 16) / 255 for i in (1, 3, 5)])).max(1) < .02).mean()); expect(share > .01, f'{share * 100:.1f} % of the near ground is the shadow tone of {name}')


def musts(findings, but=()):
    return [n for n in findings if n.severity == 'must' and not any(b in n for b in but)]


def said(f):
    import contextlib, io
    text = io.StringIO()
    with contextlib.redirect_stdout(text): f()
    return text.getvalue()


def page_blocks():
    text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills', 'blender-environments', 'references', 'assembly.md'), encoding='utf-8').read()
    return [b.split('```')[0] for b in text.split('```python\n')[1:]]


@case('every scene block of references/assembly.md, and a desert, goes through the lighting tools and both checks with no must fix')
def _():
    import air, studio, shot_check, toon
    blocks = page_blocks(); expect(len(blocks) == 3, f'{len(blocks)} blocks in assembly.md: add the new one here')
    desert = "made = scene.ridges(cam, g, color=('#8a5a3c', '#a2735a', '#b89080'), peak=(.6, 1.8))\nscene.layered_ground([g], [dict(name='sand', color='#c9a46a'), dict(name='gravel', color='#8f7a60')], {'gravel': dict(noise=(8, .4))})"
    for name, code, drawn_ in (('backdrop', blocks[0], False), ('drawn ground', blocks[1], True), ('shore', blocks[2], False), ('desert', desert, False)):
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        bpy.context.scene.world = bpy.data.worlds.new('w'); g, cam = open_land(); here = {'bpy': bpy, 'scene': scene, 'ec': ec, 'g': g, 'cam': cam}
        if not drawn_: sunlight()
        exec(code, here)
        if drawn_: toon.light((-.5, -.6, .6), cast=True); toon.setup((320, 180))
        bpy.context.view_layer.update()
        for what, found in (('shot_check', shot_check.check(quiet=True)), ('environment_check', ec.check(cam, quiet=True))):
            bad = musts(found, but=('toon light sun',) if drawn_ else ()); expect(not bad, f'{name}, {what}: {bad}')          # the cel kit's own lamp: the subject of a follow-up issue
        new_ = studio.camera(None, size=(320, 180)); bpy.data.objects.remove(new_); bpy.context.scene.camera = cam


@case('shot_check copes with a scene of backdrops only, and of copies only')
def _():
    import shot_check
    g, cam = daylit(); scene.ridges(cam, g); bad = musts(shot_check.check(quiet=True)); expect(not bad, f'ground and ridges: {bad}')
    bpy.data.objects.remove(g); bad = musts(shot_check.check(quiet=True)); expect(not bad, f'ridges alone: {bad}')
    expect(shot_check.frame() is not None, 'nothing is taken for the subject where a backdrop is all there is')
    for o in list(bpy.context.scene.objects):
        if o.get('environment') == 'backdrop': bpy.data.objects.remove(o)
    empty = bpy.data.objects.new('empty mesh', bpy.data.meshes.new('empty mesh')); bpy.context.scene.collection.objects.link(empty)
    found = shot_check.check(quiet=True); named(found, 'cannot be told')


@case('land wholly beyond a backdrop does not count as cutting into it, and land that reaches into one does')
def _():
    g, cam = open_land(); sunlight(); made = scene.ridges(cam, g)
    far = scene.ground(60, relief=1, seed=4, at=(0, 2600, 8), name='plateau'); quiet(ec.backdrop(cam, quiet=True), 'cuts into'); bpy.data.objects.remove(far)
    V = co(made[0]); off = np.hypot(*(V[:, :2] - np.array(cam.location)[:2]).T); mid = cam.location.y + (off.min() + np.percentile(off, 95)) / 2
    inside = scene.ground(12, relief=0, backdrop_rise=0, at=(0, mid, 0), name='inside'); named(ec.backdrop(cam, quiet=True), 'cuts into'); bpy.data.objects.remove(inside)
    for o in made: bpy.data.objects.remove(o)
    p = scene.picture(painted(), cam, distance=600, on=g); far = scene.ground(60, relief=1, seed=4, at=(0, cam.location.y + 800, 8), name='plateau'); quiet(ec.backdrop(cam, quiet=True), 'cuts into')


@case('the direction of a ridge is taken from the camera, wherever in the world it stands')
def _():
    # ridge 1 curves round the camera, and the ground lies under the chord of that curve: from the middle of the world, far off to one side, it would look to lie inside the range
    g = scene.ground(700, relief=0, backdrop_rise=0, seed=3, at=(3000, -300, 0)); cam = camera((3000, -300, 1.7), lens=32, size=(320, 180)); sunlight()
    scene.ridges(cam, g, distances=(600, 1300, 2800)); quiet(ec.backdrop(cam, quiet=True), 'cuts into')
    inside = scene.ground(900, relief=0, backdrop_rise=0, at=(3000, -300, -3), name='wide'); named(ec.backdrop(cam, quiet=True), 'cuts into')


@case('a call in one scene leaves the backdrops of the other scenes of the file alone')
def _():
    g, cam = open_land(); first = bpy.context.scene; scene.ridges(cam, g); scene.picture(painted(), cam, distance=600, on=g); had = sorted(o.name for o in first.objects)
    two = bpy.data.scenes.new('two'); bpy.context.window.scene = two
    g2, cam2 = open_land(); scene.ridges(cam2, g2); scene.picture(painted(name='other'), cam2, distance=600, on=g2); scene.ridges(cam2, g2); scene.picture(painted(name='other2'), cam2, distance=600, on=g2)
    expect(sorted(o.name for o in first.objects) == had, f'the first scene now holds {sorted(o.name for o in first.objects)}')
    mine = [o for o in two.objects if o.get('environment') == 'backdrop']; expect(len(mine) == 4, f'after two calls the second scene holds {[o.name for o in mine]}')
    bpy.context.window.scene = first


@case('a second call gives the same objects a new shape, says what stood on them, and deletes nothing of yours')
def _():
    g, cam = open_land(); made = scene.ridges(cam, g)
    col = bpy.data.collections.new('kinds'); col.objects.link(block('kind', 2, 4, at=(0, 0, -50)))
    woods = scene.scatter(col, made[0], count=30, spacing=3, name='woods'); n = len(bpy.data.materials), len(bpy.data.meshes)
    expect('woods' not in said(lambda: scene.ridges(cam, g)), 'told to scatter again though nothing moved'); expect((len(bpy.data.materials), len(bpy.data.meshes)) <= n, f'materials and meshes went from {n} to {len(bpy.data.materials), len(bpy.data.meshes)}')
    text = said(lambda: scene.ridges(cam, g, above=(3, 4, 5))); expect('woods' in text and 'new shape' in text, f'nothing says the woods are left behind: {text!r}'); expect(woods['ground'] == made[0] and made[0].name == 'ridge 1', 'the woods lost their ground')
    mine = bpy.data.materials.new('mine'); made[0].data.materials.clear(); made[0].data.materials.append(mine)
    text = said(lambda: scene.ridges(cam, g)); expect('mine' in bpy.data.materials and made[0].data.materials[0] == mine and 'keeps your material' in text, f'your material: {text!r}')
    made[2].data.materials.clear(); made[2].data.materials.append(mine); bpy.data.objects.remove(made[0]); woods['ground'] = made[1]
    text = said(lambda: scene.ridges(cam, g, distances=(450, 1000), above=(1.2, 2.4), color=('#333333', '#444444'))); expect('mine' in bpy.data.materials, 'a material of yours was deleted'); expect(len([o for o in bpy.context.scene.objects if o.get('backdrop') == 'ridge']) == 2, 'ridges doubled')
    text = said(lambda: scene.ridges(cam, g, distances=(450,), above=(1.2,), color='#333333')); expect('woods' in text and 'is gone' in text, f'nothing says the woods lost their ridge: {text!r}')


@case('an object of your own called picture stays, and two calls still leave one picture')
def _():
    g, cam = open_land(); own = block('picture', 1, 1, at=(0, cam.location.y + 9, 0))
    scene.picture(painted(), cam, distance=600, on=g); scene.picture(painted(name='b'), cam, distance=600, on=g)
    got = [o for o in bpy.context.scene.objects if o.get('backdrop') == 'picture']; expect(len(got) == 1 and own.name == 'picture', f'{[o.name for o in got]}')


@case('woods on a ridge are backdrop too: they change neither the haze nor the camera')
def _():
    import air, studio, shot_check
    g, cam = daylit(); block('cube', 2, 2, at=(0, cam.location.y + 20, scene.height_at(0, cam.location.y + 20, on=g))); made = scene.ridges(cam, g)
    def taken():
        box = air.fog(visibility=2000); kept = box['low'], box['height']; air.clear(); own = studio.camera(None, size=(320, 180)); at = np.array(own.location); bpy.data.objects.remove(own); bpy.context.scene.camera = cam
        return np.array(kept), at, sorted(o.name for o in shot_check._subject(None))
    before = taken(); col = bpy.data.collections.new('kinds'); col.objects.link(block('kind', 4, 9, at=(0, 0, -50))); col.hide_render = False
    for o in col.objects: o.hide_set(True)
    scene.scatter(col, made[0], count=60, spacing=5, name='woods'); bpy.context.scene.collection.objects.unlink(bpy.data.objects['kind']) if 'kind' in bpy.context.scene.collection.objects else None
    after = taken(); near(float(np.abs(after[0] - before[0]).max()), 0, .01, 'floor and height of the haze'); near(float(np.abs(after[1] - before[1]).max()), 0, .01, 'where studio.camera() stands'); expect(after[2] == before[2], f'the subject became {after[2]}')
    expect(scene.is_backdrop(bpy.data.objects['woods']), 'scene does not know the woods on a ridge as backdrop')


@case('ridges that end inside the frame are named')
def _():
    g, cam = open_land(); sunlight(); scene.ridges(cam, g); quiet(ec.backdrop(cam, quiet=True), 'ends inside')
    for turn in (35, -35):
        cam.rotation_euler.z = math.radians(turn); bpy.context.view_layer.update(); named(ec.backdrop(cam, quiet=True), 'ends inside')
    cam.rotation_euler.z = 0; cam.data.lens = 14; bpy.context.view_layer.update(); named(ec.backdrop(cam, quiet=True), 'ends inside')


@case('the limits of the clip end, the sun overhead, the frame, the land in a ridge and the coarseness hold from both sides')
def _():
    g, cam = open_land(); sun_ = None; sunlight(azimuth=-60); made = scene.ridges(cam, g); cam.data.clip_end = 5000
    far = made[2]; V = co(far); P = V - np.array(cam.location); depth = P[:, 1]
    from bpy_extras.object_utils import world_to_camera_view
    seen_ = np.array([d for v, d in zip(V, depth) for q in (world_to_camera_view(bpy.context.scene, cam, Vector(v)),) if 0 <= q.x <= 1 and 0 <= q.y <= 1])
    cam.data.clip_end = float(np.percentile(seen_, 70)); named(ec.backdrop(cam, quiet=True), 'clip end'); cam.data.clip_end = float(seen_.max()) + 5; quiet(ec.backdrop(cam, quiet=True), 'clip end'); cam.data.clip_end = 5000
    for o in made: bpy.data.objects.remove(o)
    p = scene.picture(painted(1280, 720), cam, distance=600, on=g); bpy.context.view_layer.update()
    sun = next(o for o in bpy.context.scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN'); way = sun.matrix_world.to_3x3() @ Vector((0, 0, 1)); bearing = math.degrees(math.atan2(way.x, way.y)); p['light'] = bearing + 150
    sun.rotation_mode = 'XYZ'; sun.rotation_euler = (math.radians(20), 0, math.radians(180 - bearing)); bpy.context.view_layer.update(); way = sun.matrix_world.to_3x3() @ Vector((0, 0, 1)); p['light'] = math.degrees(math.atan2(way.x, way.y)) + 150; named(ec.backdrop(cam, quiet=True), 'its light')
    p['light'] = math.degrees(math.atan2(way.x, way.y))
    p.data.materials[0].node_tree.nodes; sc = bpy.context.scene
    bpy.data.objects.remove(p); p = scene.picture(painted(100, 56, name='small'), cam, distance=600, on=g); sc.render.resolution_percentage = 100; named(ec.backdrop(cam, quiet=True), 'coarse'); sc.render.resolution_percentage = 25; quiet(ec.backdrop(cam, quiet=True), 'coarse'); sc.render.resolution_percentage = 100
    bpy.data.objects.remove(p); p = scene.picture(painted(1280, 720), cam, distance=600, on=g); quiet(ec.backdrop(cam, quiet=True), 'fills the frame')
    def hit(u, v):
        eye, w = scene.ray(cam, u, v, scene.frame_of(cam)); t_ = (p.matrix_world @ p.data.vertices[0].co - eye).y / w.y; return eye + w * t_
    top = max((p.matrix_world @ v.co).z for v in p.data.vertices); p.location.z = hit(.5, 1.0).z - top - 2; bpy.context.view_layer.update(); named(ec.backdrop(cam, quiet=True), 'fills the frame')          # short at the top only
    p.location.z = 0; cam.rotation_euler.x = math.radians(72); bpy.context.view_layer.update()
    wide = max((p.matrix_world @ v.co).x for v in p.data.vertices); mid, high = hit(1.0, .5).x, hit(1.0, 1.0).x; expect(mid > high, f'{mid:.0f} and {high:.0f}')
    p.scale.x = (mid + high) / 2 / wide; p.scale.z = 3; p.location.z = 0; bpy.context.view_layer.update(); named(ec.backdrop(cam, quiet=True), 'fills the frame')          # short at the middle only


@case('the light of assembly.md, worked out for the sun of the scene, is the one that suits it')
def _():
    import re
    text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills', 'blender-environments', 'references', 'assembly.md'), encoding='utf-8').read()
    formula = re.search(r'`light = ([^`]+)`', text)[1]
    g, cam = open_land()
    for azimuth in (-60, 40):
        sunlight(azimuth=azimuth); scene.picture(painted(), cam, distance=600, on=g, light=eval(formula, {'azimuth': azimuth})); quiet(ec.backdrop(cam, quiet=True), 'its light')


@case('a picture whose image no longer reaches it, or lifted off its horizon, is named')
def _():
    g, cam = open_land(); sunlight(); p = scene.picture(painted(), cam, distance=600, on=g); quiet(ec.backdrop(cam, quiet=True), 'horizon')
    p.location.z = 100; bpy.context.view_layer.update(); named(ec.backdrop(cam, quiet=True), 'horizon stands'); p.location.z = 0
    nt = p.data.materials[0].node_tree; nt.links.remove(next(l for l in nt.links if l.from_node.type == 'TEX_IMAGE')); named(ec.backdrop(cam, quiet=True), 'not linked')


@case('what the backdrop tools leave alone, make and say: materials, the collection, the clip end, the seed of the path')
def _():
    g, cam = open_land(); cam.data.clip_end = 1000; col = bpy.data.collections.new('behind'); bpy.context.scene.collection.children.link(col)
    text = said(lambda: scene.ridges(cam, g, collection=col)); expect('clip end' in text, f'the clip end was raised without a word: {text!r}'); expect(len(col.objects) == 3, f'{len(col.objects)} ridges in the collection')
    scene.picture(painted(), cam, distance=600, on=g, collection=col); n = len(bpy.data.materials), len(bpy.data.meshes)
    scene.ridges(cam, g, collection=col); scene.picture(painted(name='b'), cam, distance=600, on=g, collection=col); expect((len(bpy.data.materials), len(bpy.data.meshes)) == n, f'materials and meshes went from {n} to {len(bpy.data.materials), len(bpy.data.meshes)}'); expect(len(col.objects) == 4, f'{len(col.objects)} in the collection')
    line = [(0, -60), (0, -20)]
    def mask(seed): scene.paint_path(g, line, seed=seed); return np.array([a.value for a in g.data.attributes['path'].data])
    expect(np.abs(mask(1) - mask(2)).max() > .1, 'the seed of the path changes nothing')


@case('a small ground takes near backdrops, and odd arguments are refused by name')
def _():
    g = scene.ground(10, relief=0, backdrop_rise=0); cam = camera((0, -3, 1.7), lens=32, size=(320, 180))
    expect(len(scene.ridges(cam, g, distances=(25, 40, 70))) == 3, 'no ridges'); n = len(bpy.data.objects)
    for k, say in ((dict(distances=500), 'distances'), (dict(above=2), 'above'), (dict(color=None), 'color'), (dict(peak=.5), 'peak'), (dict(columns=True), 'columns')):
        raises(lambda: scene.ridges(cam, g, **k), say)
    raises(lambda: scene.ridges(None, g), 'camera'); raises(lambda: scene.picture(painted(), cam, distance=80, on=g, light=True), 'light'); expect(len(bpy.data.objects) == n, 'something was made')


@case('the lighting tools with a backdrop: a scene of nothing else, hidden ridges, the disc of a sunset, the clip end after the air')
def _():
    import air, studio
    g, cam = daylit(); made = scene.ridges(cam, g)
    for o in made: o.hide_render = True
    block('cube', 1, 1); own = studio.camera([bpy.data.objects['cube']], size=(320, 180)); expect(own.data.clip_end < 1000, f'a camera reaches {own.data.clip_end:.0f} m for hidden ridges'); bpy.data.objects.remove(own); bpy.context.scene.camera = cam
    for o in made: o.hide_render = False
    cam.data.clip_end = 900; air.fog(visibility=7000); text = said(air.clear); expect('was 900' in text and cam.data.clip_end > 2000, f'{cam.data.clip_end:.0f}: {text!r}')
    cam.data.clip_end = 1000; bpy.context.view_layer.update(); text = said(lambda: studio.sunset([bpy.data.objects['cube']])); disc = bpy.data.objects['sun disc']; bpy.context.view_layer.update()
    far = (disc.matrix_world.translation - cam.matrix_world.translation).length; ridge = max((o.matrix_world @ Vector(c) - bpy.data.objects['cube'].location).length for o in made for c in o.bound_box)
    expect(far > ridge * .9 and cam.data.clip_end > far and 'clip end' in text, f'disc {far:.0f} m off, ridges to {ridge:.0f} m, clip end {cam.data.clip_end:.0f}: {text!r}')
    for o in list(bpy.context.scene.objects):
        if o.get('environment') != 'backdrop': bpy.data.objects.remove(o)
    own = studio.camera(None, size=(320, 180)); expect(own is not None and studio.bounds()[1] > 100, 'nothing is taken where a backdrop is all there is')


@case('the cel eval counts clouds, and a smooth sky is none')
def _():
    from eval_kits import valley_cel
    cam = camera((0, 0, 1.7), lens=32, size=(320, 180)); ramp = np.repeat(np.linspace(.4, .9, 180)[:, None], 320, 1)[..., None] * np.ones(3); expect(valley_cel.clouds(ramp) == 0, 'a gradient counted as clouds')
    ramp[140:160, 60:140] = 1.0; between(valley_cel.clouds(ramp), .03, .2, 'the share of a sky with one cloud')


# ------------------------------------------------------------------ the whole valley, from one script
SMALL = dict(size=(320, 180), detail=.02, grass=4.0, flowers=.2, trees=6)


def surface_seen(v, columns=80, rows=90):
    """Share of the picture where the first thing is a ground or patch with the path on it, and rows of the picture in which the path is seen."""
    cam = v['camera']; sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); corners = scene.frame_of(cam); n = 0; rows_ = set()
    paint = {o.name: np.array([a.value for a in o.data.attributes['path'].data]) for o in (v['ground'], v['patch'])}
    for i in range(columns):
        for j in range(rows):
            eye, way = scene.ray(cam, (i + .5) / columns, (j + .5) / rows, corners); ok, where, _, face, o, _ = sc.ray_cast(dg, eye, way)
            while ok and o.get('air'): ok, where, _, face, o, _ = sc.ray_cast(dg, where + way * .01, way)
            if ok and o.name in paint and paint[o.name][list(o.original.data.polygons[face].vertices)].mean() > .6: n += 1; rows_.add(j)
    return n / (columns * rows), rows_


def _valley(look):
    import valley
    bpy.context.scene.world = bpy.data.worlds.new('w'); return valley.build(look, **SMALL)


def _stands(v):
    sc = bpy.context.scene; cam = v['camera']; g = v['ground']
    notes = [n for n in ec.check(cam, quiet=True) if n.severity != 'note']; expect(not notes, f'{v["look"]}: {notes}')
    near(cam.location.z - scene.height_at(cam.location.x, cam.location.y, on=g), 1.7, .05, 'the camera above the ground')
    share, rows = surface_seen(v); expect(share > .04 and min(rows) < 10 and max(rows) - min(rows) > 30, f'the path: {share:.3f} of the picture, rows {min(rows, default=0)} to {max(rows, default=0)} of 90')
    for r in v['ridges']: expect(shows(cam).get(r.name, 0) > 20, f'{r.name} is not seen')
    stones = [o for o in sc.objects if o.name.startswith('boulder ')]; expect(len(stones) == 4, f'{len(stones)} boulders'); quiet(ec.footing(stones, on=[g, v['patch']], quiet=True), 'float'); quiet(ec.footing(stones, on=[g, v['patch']], quiet=True), 'buried')
    big = [o for o in sc.objects if o.type == 'MESH' and not o.hide_render and max((o.matrix_world @ Vector(c)).z for c in o.bound_box) - min((o.matrix_world @ Vector(c)).z for c in o.bound_box) > 5 and o.get('environment') not in ('ground', 'backdrop') and not o.get('air')]
    middle = [np.mean([o.matrix_world @ Vector(c) for c in o.bound_box], axis=0) for o in big]; framing = [m for m in middle if math.dist(m[:2], (-12.5, -46)) < 4]; expect(framing, 'no oak frames the left side')
    from bpy_extras.object_utils import world_to_camera_view
    outside = [m for m in middle if math.dist(m[:2], cam.location[:2]) < 25 and min(math.dist(m[:2], (-12.5, -46)), math.dist(m[:2], (-8, -41))) > 6 and not 0 < world_to_camera_view(sc, cam, Vector((m[0], m[1], cam.location.z))).x < 1]; expect(outside, 'no tree outside the frame to throw its shadow in')
    for name, least in (('grass near', 0), ('flowers', 10)):
        dg = bpy.context.evaluated_depsgraph_get(); P = np.array([tuple(i.matrix_world.translation) for i in dg.object_instances if i.is_instance and i.parent.original.name == name]); expect(len(P) > least, f'{len(P)} of {name}')
        way = np.array(scene.smooth_line(__import__('valley').PATH)); a_, b_ = way[:-1], way[1:]; e = b_ - a_; t = np.clip(((P[:, None, :2] - a_) * e).sum(2) / (e * e).sum(1), 0, 1); off = np.linalg.norm(P[:, None, :2] - (a_ + t[..., None] * e), axis=2).min(1)
        expect(float((off < .6).mean()) < .01, f'{(off < .6).mean() * 100:.0f} % of {name} stands on the path')
    if v['look'] == 'cel':
        expect(len([o for o in sc.objects if o.name.startswith('cloud ')]) >= 4, 'clouds are missing'); trunks = [o for o in sc.objects if o.type == 'MESH' and o.modifiers.get('ink') and not o.name.startswith('boulder')]; expect(len(trunks) == 2, f'{len(trunks)} framing trunks with a line')
    expect(bpy.data.objects['grass near']['count'] > 150, f'{bpy.data.objects["grass near"]["count"]} tufts at the feet')
    expect(bpy.data.objects['far woods']['count'] > 100, f'{bpy.data.objects["far woods"]["count"]} trees on the first ridge')
    P = places(bpy.data.objects['far woods']); expect(np.hypot(*(P[:, :2] - np.array(cam.location)[:2]).T).min() > 300, 'the far woods are not far')
    _table(v)


#: What has to stand in the finished picture: (copies of it inside the frame at least, share of the picture's pixels at least) for the real and the drawn one.
IN_PICTURE = {'grove': ((600, .015), (6, .005)), 'far woods': ((300, .004), (300, .004)), 'crest wood': ((50, .01), (50, .01)), 'grass near': ((100, .01), (100, .008)),
              'grass far 0': ((200, .004), (200, .003)), 'grass far 1': ((150, .003), (150, .002)), 'grass far 2': ((100, 0), (100, 0)), 'stones': ((30, 0), (30, 0))}


def _table(v):
    import studio
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene; cam = v['camera']; dg = bpy.context.evaluated_depsgraph_get(); where, n = {}, {}; cel = v['look'] == 'cel'
    for i in dg.object_instances:
        if i.is_instance:
            p = i.matrix_world.translation.copy(); name = i.parent.original.name; where[tuple(round(x, 2) for x in p)] = name; q = world_to_camera_view(sc, cam, p)
            if q.z > 0 and 0 < q.x < 1 and 0 < q.y < 1: n[name] = n.get(name, 0) + 1
    share, corners = {}, scene.frame_of(cam)
    for u in (np.arange(96) + .5) / 96:
        for w in (np.arange(54) + .5) / 54:
            eye, way = scene.ray(cam, u, w, corners); ok, at, _, _, o, M = sc.ray_cast(dg, eye, way)
            while ok and (o.get('air') or o.original.hide_render): ok, at, _, _, o, M = sc.ray_cast(dg, at + way * .01, way)
            if ok: k = where.get(tuple(round(x, 2) for x in M.translation), o.name); share[k] = share.get(k, 0) + 1 / 5184
    for name, both in IN_PICTURE.items():
        count, part = both[cel]; expect(n.get(name, 0) >= count and share.get(name, 0) >= part, f'{v["look"]}, {name}: {n.get(name, 0)} in the frame and {share.get(name, 0) * 100:.2f} % of the picture; at least {count} and {part * 100:.2f} %')
    sun = [o for o in sc.objects if o.type == 'LIGHT' and o.data.type == 'SUN']; expect(len(sun) == 1 and sun[0].data.use_shadow, 'one sun that casts shadows')
    elevation, azimuth = v['settings']['sun']; way = sun[0].matrix_world.to_3x3() @ Vector((0, 0, 1)); near((way - studio.direction(azimuth, elevation)).length, 0, .01, 'the sun against the sun asked for')
    quiet_ = [o.name for o in sc.objects if o.type == 'MESH' and not o.hide_render and not o.visible_shadow and not o.get('air') and not scene.is_backdrop(o) and not o.name.startswith('cloud')]; expect(not quiet_, f'no shadow from {quiet_}')


@case('the valley builds from one script with real materials: nothing to fix, a path that leads in, ridges with woods behind')
def _():
    v = _valley('real'); _stands(v); sc = bpy.context.scene; expect(sc.render.engine == 'CYCLES', sc.render.engine)
    expect(any(o.get('air') == 'fog' for o in sc.objects), 'no haze'); expect('sky override' in sc.world.node_tree.nodes, 'the camera sees a sky with no cloud'); expect(any(o.type == 'LIGHT' for o in sc.objects), 'no sun')
    raises(lambda: __import__('valley').build('real', **SMALL), 'already')


@case('the same script with the drawn settings: flat materials, lines round the boulders, Standard view, nothing to fix')
def _():
    import cel_check
    v = _valley('cel'); _stands(v); sc = bpy.context.scene; expect(sc.view_settings.view_transform == 'Standard', sc.view_settings.view_transform)
    lined = [o for o in sc.objects if o.name.startswith('boulder') and o.modifiers.get('ink')]; expect(len(lined) == 4, f'{len(lined)} boulders with a line')
    import toon
    for o in lined:
        wide = o.modifiers['ink'].thickness * o.scale.x / toon.px(1, o); between(wide, 1.5, 3.5, f'{o.name}: the line in pixels at 320 x 180')
    bad = [n for n in cel_check.check(quiet=True) if n.severity != 'note']; expect(not bad, f'{bad}')
    for o in (v['ground'], v['patch']): expect(cel_check._toon(o.data.materials[0]), f'{o.name} is not drawn')
    nt = v['ground'].data.materials[0].node_tree; out_ = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); reached, todo = set(), [out_]
    while todo:                                                                                   # the colours that the picture can actually get
        n = todo.pop()
        for i in n.inputs:
            for l in i.links: todo.append(l.from_node)
            if not i.is_linked and i.type == 'RGBA': reached.add(tuple(round(x, 3) for x in i.default_value[:3]))
    for name in ('soil', 'grass', 'rock', 'path', 'patches'): expect(tuple(round(x, 3) for x in toon.lin(v['settings']['colors'][name])[:3]) in reached, f'the {name} colour never reaches the picture')


@case('a setting that the valley does not know is refused before anything is built')
def _():
    import valley
    n = len(bpy.data.objects)
    for changes, say in (({'grasss': 3}, 'no setting grasss'), ({'colors': {'gras': '#123456'}}, 'gras'), ({'colors': {'grass': 'green'}}, 'colour'), ({'trees': 0}, 'trees'), ({'ridges': ('#123456', '#123456')}, 'three of each'), ({'sun': 16}, 'sun'), ({'above': (3, 2, 1)}, 'above'), ({'grass': -1}, 'grass'), ({'meadow': 2}, 'meadow')):
        raises(lambda: valley.build('real', **changes), say); expect(len(bpy.data.objects) == n, f'{changes}: something was built')
    raises(lambda: valley.build('cel', size=(0, 0)), 'size'); expect(len(bpy.data.objects) == n, 'size=(0, 0): something was built')
    raises(lambda: valley.build('oil'), "look='oil'"); expect(valley._settings('cel', {'ridges': '#123456'})['ridges'] == ('#123456',) * 3, 'one colour for all ridges')


@case('the valley with no grass leaves no tufts lying about')
def _():
    import valley
    bpy.context.scene.world = bpy.data.worlds.new('w'); valley.build('cel', **{**SMALL, 'grass': 0, 'flowers': 0}); left = [o.name for o in bpy.context.scene.objects if o.type == 'MESH' and 'meadow' in o.name and not o.hide_render]; expect(not left, f'left in the scene: {left}')


@case('the drawn ground renders the colours of its settings: path, grass and ridges', needs='eevee')
def _():
    v = _valley('cel'); sc = bpy.context.scene; sc.render.engine = 'BLENDER_EEVEE'; sc.eevee.taa_render_samples = 4; sc.render.filepath = out('drawn_valley.png'); bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath, check_existing=False); px = np.array(im.pixels[:]).reshape(180, 320, 4)[..., :3]
    rgb = lambda c: np.array([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]); C = v['settings']['colors']; flat = px.reshape(-1, 3)
    for name in ('path', 'grass'):
        share = float((np.abs(flat - rgb(C[name])).max(1) < .025).mean()); expect(share > (.03 if name == 'path' else .12), f'{share * 100:.1f} % of the picture is the {name} colour {C[name]}')
    share = float((np.abs(flat - rgb(v['settings']['ridges'][0])).max(1) < .05).mean()); expect(share > .002, f'{share * 100:.2f} % of the picture is the colour of the first ridge')


@case('the backdrop code in references/assembly.md runs: ridges, and woods of three kinds on the first of them that are seen and not one cone in a row')
def _():
    text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills', 'blender-environments', 'references', 'assembly.md'), encoding='utf-8').read(); code = text.split('```python\n')[1].split('```')[0]
    g, cam = open_land(); sunlight(); space = {'g': g, 'cam': cam}; exec(code, space); woods = bpy.data.objects['far woods']
    expect(woods['count'] > 100, f'{woods["count"]} trees'); faces = sum(len(o.data.polygons) for c, objs, _ in scene.pieces(woods) for o in objs if o.type == 'MESH' and o.get('nature') != 'wood'); between(faces / 3, 300, 40000, 'faces of one far crown')
    seen = shows(cam); expect(any(n and n.startswith('ridge') for n in seen), f'no ridge in the picture: {seen}'); quiet(ec.repeats(quiet=True), 'only two things'); quiet(ec.horizon(cam, quiet=True), 'end of the ground')


if __name__ == '__main__':
    main()
