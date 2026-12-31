"""blender-nature: every species grows to its real size and reads as itself in outline, leaves sit on twigs, flowers have the right parts, the wind
closes its loop, and nature_check names each fault that is put into a plant on purpose.
"""
import math
import numpy as np
from harness import case, expect, near, between, metric, flagged, main, use, out, pixels
use('blender-nature')
import bpy
import drawn, flora, green, nature_check as nc, parts, tree, wind


def musts(notes): return [n for n in notes if n.severity == 'must fix']


def attr(o, name, kind=np.float32): a = o.data.attributes[name]; v = np.empty(len(a.data), kind); a.data.foreach_get('value', v); return v


def places(o): v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', v); return v.reshape(-1, 3)


def put(o, P): o.data.vertices.foreach_set('co', np.asarray(P, np.float32).ravel()); o.data.update()


def islands(o, material):
    """The connected pieces of one material: lists of points."""
    me = o.data; to = list(range(len(me.vertices))); mine = [p for p in me.polygons if p.material_index == material]
    def root(i):
        while to[i] != i: to[i] = to[to[i]]; i = to[i]
        return i
    for p in mine:
        for v in p.vertices[1:]: to[root(v)] = root(p.vertices[0])
    got = {}
    for i in sorted({v for p in mine for v in p.vertices}): got.setdefault(root(i), []).append(me.vertices[i].co[:])
    return [np.array(v) for v in got.values()]


def ground(size=4.0, tilt=0.0):
    bpy.ops.mesh.primitive_plane_add(size=size, rotation=(math.radians(tilt), 0, 0)); bpy.context.view_layer.update(); return bpy.context.object


# ------------------------------------------------------------------ trees
READS = {'oak': dict(slim=(.85, 1.25), base=(0, .3)), 'beech': dict(slim=(.65, .95), base=(0, .3)), 'maple': dict(slim=(.62, .95), base=(0, .3)), 'cherry': dict(slim=(1.05, 1.45), widest=(.45, .9)), 'pine': dict(slim=(.3, .6), base=(.45, .7)),
         'birch': dict(slim=(.32, .6), sky=(.12, .4)), 'poplar': dict(slim=(.15, .36), base=(0, .2)), 'willow': dict(slim=(.85, 1.25), base=(0, .12)), 'spruce': dict(slim=(.25, .45), widest=(0, .35), base=(0, .12)), 'palm': dict(slim=(.4, .75), base=(.45, .8), sky=(.15, .45))}


@case('each of the ten species has its real height and trunk, an outline of its own, and nothing for the check to object to')
def _():
    for sp, want in READS.items():
        t = tree.grow(sp, seed=1, detail=.1); s = tree.SPECIES[sp]; c = nc.crown(t); near(t.facts['height'] / s['height'], 1, .04, f'{sp}: height against the table'); m = {'slim': c['width'] / c['height'], **c}
        for k, (lo, hi) in want.items(): between(m[k], lo, hi, f'{sp}: {k}')
        P, r = places(t.wood), attr(t.wood, 'axis', np.int32); ring = attr(t.wood, 'ring', np.int32); z = np.array([P[(r == 0) & (ring == i), 2].mean() for i in range(ring[r == 0].max() + 1)]); i = int(abs(z - 1.3).argmin()); q = P[(r == 0) & (ring == i)]; near(2 * np.linalg.norm(q - q.mean(0), axis=1).mean(), s['trunk'], s['trunk'] * (.35 if sp == 'palm' else .2), f'{sp}: trunk at 1.3 m')
        notes = nc.check(t, quiet=True); expect(not notes, f'{sp}: {notes}'); metric(f'{sp}: width against height', m['slim']); metric(f'{sp}: sky through the crown', c['sky'])
        for o in t.objects: bpy.data.objects.remove(o)


@case('the wood narrows from the foot to every end, at any height, and no branch leaves its parent')
def _():
    for sp, k in (('cherry', dict(height=4)), ('oak', dict(height=8)), ('beech', dict(form='wood', height=12)), ('spruce', dict(height=3)), ('willow', dict(height=6))):
        t = tree.grow(sp, seed=2, leaves=False, **k); N = nc.branches(t, quiet=True); expect(not N, f'{sp} {k}: {N}'); up, r = t.up, t.r; expect((r[1:] <= r[up[1:]] + 1e-9).all(), f'{sp}: a place is thicker than the one below it'); near(t.facts['height'], k['height'], k['height'] * .06, f'{sp}: height asked for')


@case('thickness adds up at a fork: two equal branches are each 0.71 of their parent at n = 2')
def _():
    P = np.array([[0, 0, 0], [0, 0, 1.3], [0, 0, 3], [1, 0, 6], [-1, 0, 6], [2, 0, 9], [-2, 0, 9]], float); up = np.array([-1, 0, 1, 2, 2, 3, 4]); r, _ = tree.thickness(P, up, 2.0, .4, .001, taper=.5); near(r[1], .2, 1e-6, 'trunk radius at 1.3 m'); near(r[3] / r[2], .7071, 1e-3, 'a child against its parent')


@case('one seed gives one tree, another seed another; a tree of the wood has its crown high up')
def _():
    a, b, c = (tree.grow('birch', seed=s, detail=.1) for s in (3, 3, 4)); expect(np.array_equal(places(a.wood), places(b.wood)) and np.array_equal(places(a.leaves), places(b.leaves)), 'the same seed gave two trees'); expect(len(a.wood.data.vertices) != len(c.wood.data.vertices), 'another seed gave the same tree')
    wood = nc.crown(tree.grow('beech', form='wood', detail=.05)); expect(wood['base'] > .35 and wood['width'] / wood['height'] < .5, f'a beech of the wood has a long trunk and a narrow crown: {wood}')


@case('maple leaves stand in pairs, oak leaves one by one; level twigs are flat, upright ones carry leaves all round')
def _():
    def paired(F): F = np.array(F); D = np.linalg.norm(F[:, None] - F[None], axis=2); np.fill_diagonal(D, 9); return (D.min(1) < .006).mean()
    for sp, pairs in (('maple', True), ('oak', False)):
        o, n = tree.spray(tree.SPECIES[sp]['leaf'], .3, seed=1, upright=True); I = islands(o, 1); stalk = [i[:2].mean(0) for i in I if len(i) == 4] if sp == 'maple' else [i[1] for i in I]      # the stalk of a lobed leaf is a piece of its own
        p = paired(stalk); expect(p > .6 if pairs else p < .3, f'{sp}: {p:.0%} of the leaves have a partner at their foot')
    flat, _ = tree.spray(tree.SPECIES['beech']['leaf'], .34, seed=2); up, _ = tree.spray(tree.SPECIES['beech']['leaf'], .34, seed=2, upright=True); deep = lambda o: np.ptp(places(o)[:, 2]) / np.ptp(places(o)[:, 0]); expect(deep(flat) < .75 * deep(up), f'a level twig is a flat spray: {deep(flat):.2f} against {deep(up):.2f}')


@case('fewer leaves are larger ones: a tenth of them covers the same ground')
def _():
    a, b = tree.grow('birch', detail=1), tree.grow('birch', detail=.1); near(b.facts['leaves'] / a.facts['leaves'], .1, .06, 'leaves at detail .1'); near(b.facts['leaf_size'], 3.16, .02, 'size of a leaf at detail .1'); expect(abs(nc.crown(a)['sky'] - nc.crown(b)['sky']) < .15, 'the crown thins out with fewer leaves')


@case('bare in winter, coloured in autumn, a cherry in blossom; what a species cannot do is refused')
def _():
    w = tree.grow('birch', season='winter'); expect(w.facts['leaves'] == 0 and w.facts['sprays'] > 500 and not nc.check(w, quiet=True), 'a birch in winter has twigs, no leaves, and that is no fault'); expect(tree.grow('spruce', height=3, season='winter').leaves is not None, 'a spruce keeps its needles')
    c = tree.grow('cherry', height=4, season='blossom', detail=.2); expect(c.leaves and not musts(nc.check(c, quiet=True)), 'the blossom is not on the twigs')
    for bad in (dict(species='elm'), dict(species='oak', season='blossom'), dict(species='oak', form='bonsai'), dict(species='oak', colour=3), dict(species='oak', season='spring')):
        try: tree.grow(**bad)
        except ValueError as e: expect(len(str(e)) > 20, 'the error does not say what there is')
        else: raise AssertionError(f'{bad} was accepted')


@case('copies share their mesh, and realize makes one plain mesh with every leaf')
def _():
    t = tree.grow('birch', height=6, detail=.05); q = tree.copy(t, (5, 0, 0), turn=80); expect(q.wood.data is t.wood.data and q.leaves.data is t.leaves.data, 'a copy has a mesh of its own'); want = t.facts['leaf_faces']; bpy.data.objects.remove(q.leaves); o = tree.realize(t); expect(not o.modifiers and len(o.data.polygons) > 1000, 'the leaves are not real'); near(len(o.data.polygons) / want, 1, .15, 'faces against the number in facts')


# ------------------------------------------------------------------ flowers and ground
@case('flowers have their parts: six tepals in two rings, four petals, rays round a packed disc, at their real height')
def _():
    f = flora.flower('tulip', seed=1); P = islands(f, 2); expect(len(P) == 6, f'a tulip has {len(P)} tepals'); a = np.sort([math.degrees(math.atan2(*(p.mean(0)[:2] - np.mean([q.mean(0) for q in P], axis=0)[:2])[::-1])) % 360 for p in P]); between(np.diff(a).min(), 35, 85, 'degrees between two tepals')
    for open_ in (0, .5, 1):                                                            # the feet of the stamens stand in the cup and do not hang out under it
        f = flora.flower('tulip', seed=3, open=open_); cup, st = (np.concatenate(islands(f, m)) for m in (2, 3)); foot = cup[cup[:, 2] < cup[:, 2].min() + .001].mean(0); R, Q = (np.hypot(*(x[:, :2] - foot[:2]).T) for x in (cup, st))
        k = cup[:, 2] < foot[2] + .012; o = np.argsort(R[k]); under = np.interp(Q, R[k][o], cup[k][o, 2]) - st[:, 2]; expect(under.max() < 0, f'tulip open {open_}: a stamen hangs {under.max() * 1000:.1f} mm out under the cup')
    p = flora.flower('poppy', seed=1); expect(len(islands(p, 2)) == 4, f'a poppy has {len(islands(p, 2))} petals')
    d = flora.flower('oxeye', seed=1); n = len(islands(d, 2)); between(n, 15, 40, 'rays of an ox-eye daisy')
    for k, s in flora.FLOWERS.items(): o = flora.flower(k, seed=4); near(max(v.co.z for v in o.data.vertices) / s['height'], 1, .16, f'{k}: height'); metric(f'{k}: faces', len(o.data.polygons), 'lower')
    for wrong in (lambda: flora.flower('rose'), lambda: flora.clump('fern')):
        try: wrong()
        except ValueError: continue
        raise AssertionError('an unknown plant was accepted')


@case('florets a tenth of a degree off the golden angle fall into spokes, and the check says so')
def _():
    good = nc.packing(parts.spiral(480, .01), quiet=True); expect(not good, f'a sunflower at 137.508 degrees was reported: {good}')
    for a in (137.3, 137.6, 90, 140): expect(flagged(nc.packing(parts.spiral(480, .01, a), quiet=True), 'spokes'), f'{a} degrees was not reported')


@case('cover grows in patches, leaves paths and steep ground free, and refuses a number no scene can hold')
def _():
    g = ground(4); tufts = [flora.clump('lawn', seed=i) for i in range(4)]; even = flora.cover(g, tufts, per_m2=200, contrast=0, name='even'); near(even['count'], 3200, 40, 'plants on 16 m2'); o = flora.cover(g, tufts, per_m2=200, patch=1.2, contrast=1, avoid=[(0, 0, .8)]); P = places(o)
    expect(np.hypot(P[:, 0], P[:, 1]).min() >= .8, 'something grows inside the place to avoid'); cells = lambda Q: np.histogram2d(Q[:, 0], Q[:, 1], 8, [[-2, 2]] * 2)[0]; v = lambda Q: cells(Q).std() / cells(Q).mean(); expect(v(P) > 3 * v(places(even)), f'no patches: {v(P):.2f} against {v(places(even)):.2f}')
    expect(not any(t.name in bpy.context.scene.collection.all_objects for t in tufts), 'the tufts themselves are left lying in the scene')
    for wrong in (lambda: flora.cover(ground(4, tilt=70), tufts), lambda: flora.cover(g, tufts, per_m2=1e6)):
        try: wrong()
        except ValueError: continue
        raise AssertionError('steep ground, or a million plants on a square metre, was accepted')


@case('ivy stays on its wall and climbs; fallen leaves lie on the ground')
def _():
    bpy.ops.mesh.primitive_cube_add(size=1); w = bpy.context.object; w.scale = (3, .3, 2.4); w.location = (0, .15, 1.2); bpy.context.view_layer.update(); o = flora.ivy(w, (0, 0, 0), reach=1.6); P = places(o); expect(o['count'] > 100, f'only {o["count"]} leaves'); expect(P[:, 1].min() > -.12, f'a leaf stands {-P[:, 1].min():.2f} m off the wall'); expect(P[:, 2].max() > 1, 'it does not climb')
    for k in flora.CLUMPS: c = flora.clump(k, seed=2); z = places(c)[:, 2]; expect(z.min() > -.02 and z.max() < flora.CLUMPS[k]['height'] * 1.7 + .03, f'{k}: from {z.min():.3f} to {z.max():.3f} m')


@case('light comes through a leaf: lit from behind it is far brighter than one that lets nothing through')
def _():
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.device = 'CPU'; sc.cycles.use_denoising = False; sc.render.resolution_x = sc.render.resolution_y = 48; sc.view_settings.view_transform = 'Standard'; sc.world.node_tree.nodes['Background'].inputs[1].default_value = 0
    bpy.ops.mesh.primitive_plane_add(size=1); o = bpy.context.object; cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); cam.location = (0, 0, 1); sc.collection.objects.link(cam); sc.camera = cam; sun = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); sun.data.energy = 6; sun.rotation_euler = (math.pi, 0, 0); sc.collection.objects.link(sun); got = []
    for t in (.38, 0): o.data.materials.clear(); o.data.materials.append(green.leaf(f'leaf {t}', '#4a6120', through=t)); sc.render.filepath = out(f'leaf_{t}.png'); bpy.ops.render.render(write_still=True); got.append(float(pixels(sc.render.filepath)[..., 1].mean()))
    expect(got[0] > .15 and got[1] < .02, f'green behind the light: {got}'); metric('leaf lit from behind: green', got[0], 'higher')


# ------------------------------------------------------------------ wind and drawn crowns
@case('the wind closes its loop, moves tree and leaves together, and a tall tree is slower than a small one')
def _():
    t = tree.grow('birch', height=9, detail=.1); n = wind.blow(t, strength=1, loop=48); N = nc.wind(t, loop=48, quiet=True); expect(not N, f'{N}'); expect(all(isinstance(x, int) and x > 0 for x in n), f'swings {n}')
    def turns(f): bpy.context.scene.frame_set(f); return np.array([i.matrix_world.to_quaternion()[:] for i in bpy.context.evaluated_depsgraph_get().object_instances if i.is_instance and i.parent and i.parent.original == t.leaves])
    a, b = turns(1), turns(9); expect(np.degrees(2 * np.arccos(np.clip(abs((a * b).sum(1)), 0, 1))).mean() > 3, 'the leaves ride along but do not flutter')
    expect(wind.rhythm(8, .42) > 2 * wind.rhythm(24, .62), 'a small tree is not quicker'); near(wind.rhythm(20, .8, bare=True) / wind.rhythm(20, .8), 1.18, 1e-6, 'a bare tree against one in leaf')
    f = flora.flower('poppy'); wind.blow(f, loop=48); g = flora.cover(ground(2), [flora.clump('meadow', seed=i) for i in range(4)], per_m2=20); wind.blow([g], loop=48)
    for o in (f, g): expect(not musts(nc.wind(o, loop=48, quiet=True)), f'{o.name}: the loop does not close')


@case('a drawn crown is a few masses with a leafy edge and calm shading; a palm is refused')
def _():
    t = tree.grow('oak', height=9, detail=.1); wood = len(t.wood.data.polygons); m = bpy.data.materials.new('toon'); o = drawn.crown(t, m); expect(t.leaves is o and o.parent is t.wood, 'the crown did not take the place of the leaves'); expect(len(t.wood.data.polygons) < wood * .5, 'the twigs still stick out'); expect(len(o.data.polygons) < 80000, f'{len(o.data.polygons)} faces'); c = nc.crown(t); near(c['width'] / c['height'], 1.05, .3, 'width against height of the drawn oak')
    s = tree.grow('spruce', height=6, detail=.1); expect(nc.crown((drawn.crown(s, m), s)[1])['widest'] < .35, 'a drawn spruce is not a cone')
    try: drawn.crown(tree.grow('palm', height=6), m)
    except ValueError: return
    raise AssertionError('a palm was turned into a ball')


# ------------------------------------------------------------------ fault injection: nature_check must name each of these
def birch(**k): return tree.grow('birch', height=8, detail=.1, seed=5, **k)


@case('fault: a branch thicker than its parent, and one that hangs beside it')
def _():
    t = birch(); expect(not nc.branches(t, quiet=True), 'a sound tree was reported'); P0 = places(t.wood); ax, ri = attr(t.wood, 'axis', np.int32), attr(t.wood, 'ring', np.int32); i = next(k for k in range(1, 99) if (ax == k).sum() > 20); P = P0.copy()
    for k in range(ri[ax == i].max() + 1): w = (ax == i) & (ri == k); P[w] = P[w].mean(0) + (P[w] - P[w].mean(0)) * 12
    put(t.wood, P); expect(flagged(musts(nc.branches(t, quiet=True)), 'thicker than the branch'), 'a branch twelve times too thick was not reported')
    P = P0.copy(); P[ax == i] += (.6, .6, .3); put(t.wood, P); expect(flagged(musts(nc.branches(t, quiet=True)), 'outside the branch'), 'a branch in the air was not reported')


@case('fault: leaves that do not sit on wood')
def _():
    t = birch(); expect(not nc.leaves(t, quiet=True), 'sound leaves were reported'); t.leaves.location.x += .3; expect(flagged(musts(nc.leaves(t, quiet=True)), 'stand in the air'), 'leaves moved by 30 cm were not reported')
    t.leaves.location.x -= .3; c = nc._input(t.leaves.modifiers['place'], next(i.identifier for i in t.leaves.modifiers['place'].node_group.interface.items_tree if i.name == 'Sprays')); [c.objects.unlink(o) for o in list(c.objects)]; expect(flagged(musts(nc.leaves(t, quiet=True)), 'places nothing'), 'an empty leaves object was not reported')


@case('fault: a crown like a rack, a crown like a ball, and an oak of forty metres')
def _():
    thin = tree.grow('cherry', height=5, detail=.2, lai=.4); expect(flagged(nc.habit(thin, quiet=True), 'is sky'), f'a thin crown was not reported: {nc.crown(thin)}'); ball = tree.grow('cherry', height=5, detail=.2, lai=30); expect(flagged(nc.habit(ball, quiet=True), 'solid ball'), f'a closed crown was not reported: {nc.crown(ball)}')
    t = birch(); t.wood.scale = (5, 5, 5); bpy.context.view_layer.update(); expect(flagged(nc.habit(t, quiet=True), 'm high'), 'a birch of 40 m was not reported'); t.wood['species'] = 'bush'; expect(flagged(nc.habit(t, quiet=True), 'which species'), 'an unknown species was judged')


@case('fault: the same tree seven times, copies that stand the same way round, ground cover from one tuft')
def _():
    t = birch(); [tree.copy(t, (i * 4, 0, 0), turn=i * 50) for i in range(1, 4)]; expect(not nc.repeats(quiet=True), 'four turned copies were reported'); [tree.copy(t, (i * 4, 0, 0), turn=i * 50) for i in range(4, 7)]; expect(flagged(nc.repeats(quiet=True), '7 times'), 'seven copies were not reported')
    for i in range(3): tree.copy(t, (i, 9, 0), turn=33)
    expect(flagged(nc.repeats(quiet=True), 'same way round'), 'three copies with one turn were not reported'); flora.cover(ground(3), [flora.clump('moss')], per_m2=30, name='one'); expect(flagged(nc.repeats(quiet=True), 'from 1 tuft'), 'one tuft repeated was not reported')


@case('fault: more faces than the budget; the number counts every leaf')
def _():
    t = birch(); expect(not nc.budget(t.objects, quiet=True), 'no limit was given'); expect(flagged(musts(nc.budget(t.objects, faces=5000, quiet=True)), 'over the limit'), 'a budget of 5000 faces was not enforced'); expect(not nc.budget(t.objects, faces=10 ** 7, quiet=True), 'a wide budget was called full')


@case('fault: wind that jumps at the loop, wind on the wood alone, no wind at all')
def _():
    t = birch(); expect(flagged(nc.wind(t, quiet=True), 'nothing moves'), 'a still tree was not reported'); wind.blow(t, strength=1, loop=48); expect(flagged(musts(nc.wind(t, loop=40, quiet=True)), 'jumps at the loop'), 'a loop of the wrong length was not reported'); t.leaves.modifiers.remove(t.leaves.modifiers['wind']); expect(flagged(musts(nc.wind(t, loop=48, quiet=True)), 'stand in the air'), 'leaves without the wind were not reported')


@case('an empty scene and wood from elsewhere are said to be unchecked, not sound')
def _():
    expect(flagged(nc.check(quiet=True), 'no plant'), 'an empty scene passed in silence'); bpy.ops.mesh.primitive_cylinder_add(); o = bpy.context.object; o['nature'] = 'wood'; expect(flagged(nc.check(quiet=True), 'cannot be compared'), 'wood without its attributes passed in silence')


main()
