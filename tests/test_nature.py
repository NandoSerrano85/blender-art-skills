"""blender-nature: every species grows to its real size and reads as itself in outline, leaves sit on twigs, flowers have the right parts, the wind
closes its loop, and nature_check names each fault that is put into a plant on purpose.
"""
SECONDS = 600
import json, math, os, random, struct
import numpy as np
from harness import ROOT, case, expect, near, between, metric, flagged, main, use, out, pixels, reset
use('blender-nature')
import bpy
import re
from mathutils import Matrix
import drawn, flora, green, land, nature_check as nc, parts, tree, wind
from parts import unit


def musts(notes): return [n for n in notes if n.severity == 'must fix']


def raises(f, text):
    try: f()
    except ValueError as e: expect(text in str(e), f'refused, but it says: {e}'); return
    raise AssertionError(f'nothing was refused; expected words with {text!r}')


def named(notes, text): expect(flagged(notes, text), f'nothing says {text!r}: {notes}')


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
READS = {'oak': dict(slim=(.85, 1.25), base=(0, .3)), 'beech': dict(slim=(.65, .88), base=(0, .10)), 'maple': dict(slim=(.88, 1.05), base=(.12, .3)), 'cherry': dict(slim=(1.05, 1.45), widest=(.45, .9)), 'pine': dict(slim=(.3, .6), base=(.45, .7)),
         'birch': dict(slim=(.32, .6), sky=(.12, .4)), 'poplar': dict(slim=(.13, .21), base=(0, .2)), 'willow': dict(slim=(.85, 1.25), base=(0, .12)), 'spruce': dict(slim=(.25, .45), widest=(0, .35), base=(0, .12)), 'palm': dict(slim=(.4, .75), base=(.45, .8), sky=(.15, .45))}


@case('each of the ten species has its real height and trunk, an outline of its own, and nothing for the check to object to')
def _():
    for sp, want in READS.items():
        t = tree.grow(sp, seed=1, detail=.1); s = tree.SPECIES[sp]; c = nc.crown(t); near(t.facts['height'] / s['height'], 1, .04, f'{sp}: height against the table'); near(c['width'] / s['width'], 1, .3 if sp == 'pine' else .2, f'{sp}: width against the table'); m = {'slim': c['width'] / c['height'], **c}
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


@case('the width asked for is the width that grows, and trees of the wood at full leaf are no fault')
def _():
    for sp, w in (('poplar', 3.0), ('poplar', 6.0), ('birch', 6.0), ('willow', 11.0)): t = tree.grow(sp, seed=3, width=w, detail=.1); near(nc.crown(t)['width'] / w, 1, .25, f'{sp} asked to be {w} m wide')
    for sp, form in tree.FORMS:
        for seed in (1, 2): t = tree.grow(sp, form=form, seed=seed); notes = [n for n in nc.check(t, quiet=True) if n.severity != 'note']; expect(not notes, f'{sp} {form} {seed}: {notes}')


@case('a second tree does not repaint the first, and growing leaves the random numbers of Python alone')
def _():
    a = tree.grow('birch', height=4, detail=.1); random.seed(5); want = random.random(); random.seed(5); b = tree.grow('birch', height=4, detail=.1, season='autumn'); expect(random.random() == want, 'tree.grow reset the random numbers'); c, d = (t.sprays[0].data.materials[1] for t in (a, b)); expect(c != d and c['plain'][1] > c['plain'][0] and d['plain'][0] > d['plain'][1], 'an autumn birch turned the summer one yellow')


@case('odd numbers are refused in words: height, detail, seed, a mistyped setting, an empty list')
def _():
    g = ground(); tufts = [flora.clump('lawn')]
    for bad in (lambda: tree.grow('oak', height=0), lambda: tree.grow('oak', height=-3), lambda: tree.grow('oak', detail=0), lambda: tree.grow('oak', detail=-1), lambda: tree.grow('oak', seed=-1), lambda: flora.clump('lawn', blade=3), lambda: flora.clump('litter', species='pine'), lambda: flora.cover(g, []), lambda: flora.cover(g, tufts, patch=0)):
        try: bad()
        except ValueError as e: expect(len(str(e)) > 20, 'the error does not say what is wrong')
        else: raise AssertionError('an odd number was accepted')


@case('bark follows the branch and stays on it in the wind; the pine is orange only high up')
def _():
    t = tree.grow('pine', height=12, detail=.05, seed=2); m = t.wood.data.materials[0]; names = {n.attribute_name for n in m.node_tree.nodes if n.type == 'ATTRIBUTE'}; expect({'grain', 'level'} <= names and not any(n.type == 'TEX_COORD' for n in m.node_tree.nodes), f'the bark reads {names}')
    def grain(o): a = o.data.attributes['grain']; v = np.empty(len(a.data) * 3, np.float32); a.data.foreach_get('vector', v); return v.reshape(-1, 3)
    G, P, ax, ring = grain(t.wood), places(t.wood), attr(t.wood, 'axis', np.int32), attr(t.wood, 'ring', np.int32); side = [i for i in range(1, ax.max()) if ((ax == i) & (ring >= 3)).any()][:12]
    for i in side: a, b = (P[(ax == i) & (ring == k)].mean(0) for k in (1, 2)); near((G[(ax == i) & (ring == 2), 2].mean() - G[(ax == i) & (ring == 1), 2].mean()) / np.linalg.norm(b - a), 1, .05, 'the pattern goes along the branch, metre for metre')
    wind.blow(t, strength=1); bpy.context.scene.frame_set(30); e = t.wood.evaluated_get(bpy.context.evaluated_depsgraph_get()); expect(np.allclose(grain(e), G), 'the pattern moves over the bark'); bpy.context.scene.frame_set(1)


@case('plain makes a tree and a flower that keep their colours in a glTF file, with every leaf in it')
def _():
    t = tree.grow('birch', height=5, detail=.05); wind.blow(t); f = flora.flower('poppy'); want = t.facts['leaf_faces']; made = tree.plain(t, f); expect(len(made) == 3 and not any(o.modifiers for o in made), 'something is left to compute')
    for o in bpy.context.scene.objects: o.select_set(o in made)
    p = out('nature_plain.glb'); bpy.ops.export_scene.gltf(filepath=p, use_selection=True); raw = open(p, 'rb').read(); j = json.loads(raw[20:20 + struct.unpack('<I', raw[12:16])[0]])
    C = {m['name']: m.get('pbrMetallicRoughness', {}).get('baseColorFactor', [1, 1, 1, 1]) for m in j['materials']}; expect(len(C) >= 5 and all(min(c[:3]) < .7 for c in C.values()), f'white in the file: {C}'); leaf = next(c for n, c in C.items() if 'birch leaf' in n); expect(leaf[1] > leaf[0] > leaf[2], f'birch leaves are {leaf}')
    tri = sum(j['accessors'][q['indices']]['count'] // 3 for m in j['meshes'] for q in m['primitives']); expect(tri > want, f'{tri} triangles in the file, the leaves alone have {want} faces')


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
    t.leaves.location.x -= .3; c = tree.get_input(t.leaves.modifiers['place'], 'Sprays'); [c.objects.unlink(o) for o in list(c.objects)]; expect(flagged(musts(nc.leaves(t, quiet=True)), 'places nothing'), 'an empty leaves object was not reported')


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


# ------------------------------------------------------------------ what a review found
def lean(o, axis):
    """Where the plants of an object point on average in the wind, over one loop."""
    R = []
    for f in range(1, 97, 12):
        bpy.context.scene.frame_set(f); R.append(np.mean([np.array(i.matrix_world.to_3x3().normalized())[:, axis] for i in bpy.context.evaluated_depsgraph_get().object_instances if i.is_instance and i.parent and i.parent.original == o], axis=0))
    bpy.context.scene.frame_set(1); return np.mean(R, axis=0)


@case('grass, twigs and turned copies all lean the way the wind blows')
def _():
    c = flora.cover(ground(3), [flora.clump('meadow', seed=i) for i in range(4)], per_m2=40, upright=1); still = lean(c, 2)[0]; wind.blow(c, strength=1, toward=(1, 0)); expect(lean(c, 2)[0] > still + .05, f'the grass leans {lean(c, 2)[0] - still:+.2f} along the wind')
    t = tree.grow('oak', height=6, detail=.1); q = tree.copy(t, (20, 0, 0), turn=180); before = lean(t.leaves, 1)[0]; wind.blow([t, q], strength=1, toward=(1, 0)); expect(lean(t.leaves, 1)[0] > before + .03, 'twigs turn into the wind'); D = []
    for x in (t, q):
        z = places(x.wood)[:, 2]; k = z > z.max() * .9; W = np.array(x.wood.matrix_world); rest = places(x.wood)[k] @ W[:3, :3].T; G = []
        for f in range(1, 97, 12): bpy.context.scene.frame_set(f); G.append((places(x.wood.evaluated_get(bpy.context.evaluated_depsgraph_get()))[k] @ W[:3, :3].T - rest).mean(0))
        D.append(np.mean(G, axis=0)[0])
    bpy.context.scene.frame_set(1); expect(min(D) > .03 and abs(D[0] - D[1]) < .02, f'a tree and its copy, turned by 180 degrees, move {D[0]:+.2f} and {D[1]:+.2f} m along the wind')


@case('fault: plants of one picture in two winds, or in loops of two lengths')
def _():
    a, b = tree.grow('birch', height=5, detail=.05), tree.grow('birch', height=5, detail=.05, seed=2, at=(6, 0, 0)); wind.blow([a, b], loop=96); expect(not nc.gusts(quiet=True), 'one wind was reported')
    wind.blow(b, loop=96, toward=(-1, 0)); named(nc.gusts(quiet=True), 'another way'); wind.blow(b, loop=48); expect(not nc.gusts(quiet=True), 'a loop of 48 fits in one of 96'); wind.blow(b, loop=60); named(nc.check(quiet=True), 'different length')


@case('wind works on a list of trees, and on a file that was opened again')
def _():
    a, b = tree.grow('birch', height=5, detail=.1), tree.grow('cherry', height=4, detail=.1, at=(8, 0, 0)); n = wind.blow([a, b], strength=1); expect(len(n) == 2, f'swings of two trees: {n}'); want = [wind.blow(a, strength=1), nc._gust(a.wood)]; wind.blow([a.wood, a.leaves], strength=1); expect(nc._gust(a.wood) == want[1] == nc._gust(a.leaves), 'wood and leaves given as objects have another wind')
    p = out('nature_again.blend'); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p); w = [o for o in bpy.context.scene.objects if o.get('nature') == 'wood']; wind.blow(w, strength=.8); expect(not nc.wind(w[0], quiet=True), 'leaves come off after the file was opened again'); expect(tree.of(w[0]).leaves, 'tree.of finds no leaves')


@case('realize after the wind does not bend the leaves twice, and the check says what it did not look at')
def _():
    t = tree.grow('birch', height=6, detail=.05); q = tree.grow('birch', height=6, detail=.05); tree.realize(q); wind.blow(t, strength=1); bpy.context.scene.frame_set(13); tree.realize(t); d = np.abs(places(t.leaves) - places(q.leaves)).max(); expect(d < 1e-4, f'the wind of one frame is in the mesh: {d:.2f} m'); expect('wind' in t.leaves.modifiers and t.leaves.modifiers['wind'].show_viewport, 'the wind was taken off'); bpy.context.scene.frame_set(1); named(nc.leaves(t, quiet=True), 'not checked')
    h = tree.grow('birch', height=6, detail=.05); h.leaves.hide_viewport = True; notes = nc.leaves(h, quiet=True); expect(notes and not musts(notes), f'hidden leaves: {notes}')


@case('fault: a copy whose leaves were moved, a copy made too large, a tree squeezed out of its shape')
def _():
    t = tree.grow('birch', height=8, detail=.1); q = tree.copy(t, (9, 0, 0), turn=70); expect(not nc.check(quiet=True), 'a sound copy was reported'); q.leaves.location.x += 1.5; named(nc.check(quiet=True), 'stand in the air')
    for o in q.objects: bpy.data.objects.remove(o)
    o = tree.grow('oak', detail=.05); tree.copy(o, (40, 0, 0), turn=50, scale=5); named(nc.check(quiet=True), 'the tallest oak')
    small = tree.grow('oak', detail=.05); small.wood.scale = (.35,) * 3; bpy.context.view_layer.update(); named(nc.habit(small, quiet=True), 'its leaves with it'); small.wood.scale = (1, .3, 1); bpy.context.view_layer.update(); named(nc.habit(small, quiet=True), 'squeezed flat'); small.wood.scale = (.3, .3, 1); bpy.context.view_layer.update(); named(nc.habit(small, quiet=True), 'times as wide as high')
    for sp, h in (('spruce', 55), ('willow', 25)): expect(not nc.habit(tree.grow(sp, height=h, detail=.02), quiet=True), f'a {sp} of {h} m is real')
    p = tree.grow('palm'); near(nc.crown(p)['height'], max((i.matrix_world @ v.co).z for i in bpy.context.evaluated_depsgraph_get().object_instances if i.is_instance and i.parent.original == p.leaves for v in i.object.data.vertices), .25, 'height of a palm with its fronds')


@case('a drawn crown leaves the object that is being edited alone, and closes the branches it cuts')
def _():
    t = tree.grow('oak', height=6, detail=.1); bpy.ops.mesh.primitive_cube_add(); mine = bpy.context.object; mine.name = 'mine'; bpy.ops.object.mode_set(mode='EDIT'); drawn.crown(t, None); expect('mine' in bpy.data.objects, 'the object being edited is gone'); bpy.ops.object.mode_set(mode='OBJECT'); expect(len(mine.data.vertices) == 8, 'the object being edited has changed')
    n = {}
    for f in t.wood.data.polygons:
        for e in f.edge_keys: n[e] = n.get(e, 0) + 1
    expect(min(n.values()) == 2, f'{sum(v == 1 for v in n.values())} open edges on the wood')


def moved(o, frames=range(1, 97, 8)):
    """The points of an object at rest and over the loop, in the world: (rest, one array for each frame)."""
    w = o.modifiers['wind']; w.show_viewport = False; bpy.context.view_layer.update(); W = np.array(o.matrix_world); see = lambda: places(o.evaluated_get(bpy.context.evaluated_depsgraph_get())) @ W[:3, :3].T + W[:3, 3]; rest = see(); w.show_viewport = True; R = []
    for f in frames: bpy.context.scene.frame_set(f); R.append(see())
    bpy.context.scene.frame_set(1); return rest, np.array(R)


@case('hidden leaves are not lost when they are made real')
def _():
    def eye(t): t.leaves.hide_viewport = True
    def off(t): t.leaves.modifiers['place'].show_viewport = False
    def away(t):
        c = bpy.data.collections.new('away'); bpy.context.scene.collection.children.link(c)
        for o in t.objects: [x.objects.unlink(o) for x in o.users_collection]; c.objects.link(o)
        bpy.context.view_layer.layer_collection.children['away'].exclude = True
    for hide in (eye, off, away): t = tree.grow('birch', height=5, detail=.05); hide(t); tree.plain(t); n = len(t.leaves.data.polygons); expect(n == t.facts['leaf_faces'], f'{hide.__name__}: {n} of {t.facts["leaf_faces"]} faces are left')
    t = tree.grow('birch', height=5, detail=.05); c = tree.get_input(t.leaves.modifiers['place'], 'Sprays'); [c.objects.unlink(o) for o in list(c.objects)]; raises(lambda: tree.realize(t), 'no leaves'); expect('place' in t.leaves.modifiers, 'refused, and yet the modifier is gone')


@case('a second tree leaves the materials of the first, and those of the user, as they are')
def _():
    t = tree.grow('oak', height=6, detail=.05); bark = t.wood.data.materials[0]; bark.node_tree.nodes.new('ShaderNodeValue').name = 'mine'; name = bark.name
    q = tree.grow('oak', height=6, detail=.05, seed=2); expect('mine' in bark.node_tree.nodes, 'what was changed on the bark is gone'); expect(q.wood.data.materials[0] == bark, 'the same bark was made twice')
    bpy.ops.wm.read_factory_settings(use_empty=True); own = bpy.data.materials.new(name); own.use_nodes = True; own.node_tree.nodes.new('ShaderNodeValue').name = 'mine'; t = tree.grow('oak', height=6, detail=.05); expect('mine' in own.node_tree.nodes and t.wood.data.materials[0] != own, 'a material of the user was taken over')
    a, b = (tree.grow(s, height=6, detail=.05, name='hero').wood.data.materials[0] for s in ('oak', 'pine')); expect(a != b, 'one name, and a pine gives its bark to the oak')


@case('ivy stays on its wall in the wind')
def _():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, .5, 1.5)); w = bpy.context.object; w.scale = (4, 1, 3); bpy.ops.object.transform_apply(scale=True); i = flora.ivy(w, (0, 0, 0), reach=2)
    for toward in ((0, 1), (0, -1)): wind.blow(i, strength=1, toward=toward); rest, R = moved(i); d = np.linalg.norm(R - rest, axis=2); expect(.003 < d.max() < .08, f'a point of the ivy moves {d.max():.3f} m'); inside = (R[:, :, 1] > .002).mean(1).max(); expect(inside < (rest[:, 1] > .002).mean() + .01, f'{inside * 100:.0f} % of the ivy is in the wall')


@case('small trees grow, are as high as asked, and pass the check; sizes that make no sense are refused')
def _():
    for sp, h in (('birch', .5), ('willow', .5), ('birch', 1), ('maple', 1), ('poplar', 1), ('spruce', 3), ('willow', 3), ('birch', 1.5), ('poplar', 3), ('poplar', .5)):
        t = tree.grow(sp, height=h, detail=1 if h == 1.5 or sp == 'poplar' else .1); expect(nc.crown(t)['width'] > .7 * t.spec['width'], f'{sp} of {h} m is a pole'); expect(not nc.habit(t, quiet=True), f'{sp} of {h} m: {nc.habit(t, quiet=True)}'); near(t.facts['top'], nc.crown(t)['height'], .06, 'height with leaves')
        if h == 1 and sp != 'poplar': near(t.facts['top'], 1, .3, f'{sp} of 1 m')
    near(tree._twig({**tree.SPECIES['oak'], 'height': 4}, 'oak') / tree.SPECIES['oak']['spray'], .485, .02, 'twigs of an oak of 4 m')
    for k in ('width', 'lead', 'spray', 'lai'): raises(lambda: tree.grow('oak', height=5, detail=.05, **{k: 0}), k)
    for f in (lambda: flora.flower(height=0), lambda: flora.flower(height=-1), lambda: flora.clump(height=-1)): raises(f, 'more than 0')
    raises(lambda: flora.clump('lawn', species='oak'), 'litter'); g = ground(); raises(lambda: flora.cover(g, flora.flower(), per_m2=2, avoid=[(0, 0, 99)]), 'whole ground'); g.scale = (-1, 1, 1); bpy.context.view_layer.update(); expect(len(places(flora.cover(g, flora.flower(), per_m2=2))) > 0, 'nothing grows on a mirrored ground')


@case('a palm takes its width, and trees of the greatest height pass')
def _():
    for w in (6, 13): near(nc.crown(tree.grow('palm', width=w))['width'], w, w * .15, f'a palm {w} m wide')
    near(nc.crown(tree.grow('palm', height=30))['width'], nc.crown(tree.grow('palm'))['width'], 1.2, 'fronds are as long on a tall palm'); big = tree.grow('oak', height=20, detail=1, width=26, lai=11); expect(big.facts['sprays'] <= tree.MOST and big.facts['leaf_size'] > 1.05, f'a giant oak was cut off in silence: {big.facts}')
    for sp, h in (('palm', 30), ('pine', 35)): expect(not nc.habit(tree.grow(sp, height=h, detail=1 if sp == 'pine' else .1), quiet=True), f'a {sp} of {h} m was reported')


@case('a mirrored tree and a drawn crown go with the wind; a plant that stands still is reported')
def _():
    t = tree.grow('oak', height=6, detail=.05); q = tree.copy(t, (20, 0, 0)); q.wood.scale = (-1, 1, 1); bpy.context.view_layer.update(); wind.blow([t, q], strength=1, toward=(1, 0)); D = []
    for x in (t, q): rest, R = moved(x.wood); k = rest[:, 2] > rest[:, 2].max() * .9; D.append((R - rest)[:, k, 0].mean())
    near(D[1], D[0], .02, 'the mirrored tree moves along the wind'); expect(D[0] > .03, 'nothing moves')
    drawn.crown(t, None); rest, R = moved(t.leaves); k = rest[:, 2] > rest[:, 2].max() * .9; near((R - rest)[:, k, 0].mean(), D[0], .06, 'the drawn crown moves along the wind'); expect(not nc.gusts(quiet=True), 'one wind was reported')
    flora.cover(ground(), [flora.clump('lawn', seed=i) for i in range(4)], per_m2=5, name='grass'); named(nc.gusts(quiet=True), 'stand still in the wind'); raises(lambda: wind.blow(t, toward=(0, 0)), 'no direction'); raises(lambda: wind.blow(t, loop=95.5), 'whole number')


@case('export keeps a leaf painted by hand, and a tree of a species that is not in the table can go with the wind')
def _():
    t = tree.grow('maple', height=5, detail=.05); m = t.leaves.data.materials[0] if t.leaves.data.materials else tree.get_input(t.leaves.modifiers['place'], 'Sprays').objects[0].data.materials[1]; next(n for n in m.node_tree.nodes if n.type == 'HUE_SAT').inputs['Color'].default_value = (.8, .01, .01, 1); tree.plain(t)
    red = [m.diffuse_color[0] for m in t.leaves.data.materials]; expect(max(red) > .7, f'painted red, exported as {red}'); t.wood['species'] = 'lime'; expect(len(wind.blow([t.wood], strength=.5)) == 1, 'no wind')


@case('cover takes only plants that were never given a place out of the scene')
def _():
    hero, seed = flora.flower('poppy', at=(1, 1, 0)), flora.flower('poppy', seed=2); flora.cover(ground(), [hero, seed], per_m2=5); expect(hero.name in bpy.context.scene.objects, 'the poppy that was placed by hand is gone'); expect(seed.name not in bpy.context.scene.objects, 'the pattern lies about at the origin')


# ------------------------------------------------------------------ the drawn meadow
@case('a drawn rock is one closed stone of its size on a flat base, cut into a few flat faces with a tone each; another seed is another rock')
def _():
    import bmesh
    r = land.rock((1.6, 1.2, .9), seed=3, feet=0, soft=0); me = r.data; P = np.array([v.co[:] for v in me.vertices]); bm = bmesh.new(); bm.from_mesh(me)
    expect(all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True) > 0, 'the rock is open or inside out'); bm.free()
    near(P[:, 2].max(), .9, 1e-4, 'its height'); near(P[:, 2].min(), 0, 1e-4, 'its base'); expect(np.abs(P[:, 0]).max() <= .8 + 1e-4 and np.abs(P[:, 1]).max() <= .6 + 1e-4, 'it is wider than asked')
    flat = [p for p in me.polygons if len(p.vertices) > 4]; area = sum(p.area for p in me.polygons); tone = attr(r, 'tone')
    between(len(flat), 6, 40, 'cut faces'); between(sum(p.area for p in flat) / area, .5, 1, 'share of the skin that is flat faces')
    expect(max(p.area for p in flat if p.normal.z < -.99) > .3, 'no flat base to stand on'); between(len({round(float(tone[p.index]), 3) for p in flat}), 5, 40, 'tones on the cut faces')
    expect(sum(e.use_edge_sharp for e in me.edges) > 20, 'the cut faces have no crisp edges')
    bm = bmesh.new(); bm.from_mesh(me); bm.normal_update(); soft_ = [e for e in bm.edges if e.smooth and len(e.link_faces) == 2 and all(len(f.verts) > 4 for f in e.link_faces) and e.calc_face_angle(0) > .09]; bm.free(); expect(not soft_, f'{len(soft_)} edges between two cut faces are smooth')
    same, other = land.rock((1.6, 1.2, .9), seed=3, feet=0, soft=0), land.rock((1.6, 1.2, .9), seed=4, feet=0, soft=0)
    expect(len(same.data.vertices) == len(P) and np.allclose([v.co[:] for v in same.data.vertices], P), 'one seed gave two rocks'); expect(len(other.data.vertices) != len(P) or not np.allclose([v.co[:] for v in other.data.vertices], P), 'two seeds gave one rock')
    more = land.rock((1.6, 1.2, .9), seed=3, feet=2, soft=0); expect(len(more.data.vertices) > len(P), 'the stones at its foot are missing')
    worn = land.rock((1.6, 1.2, .9), seed=3, feet=0); W = np.array([v.co[:] for v in worn.data.vertices]); bm = bmesh.new(); bm.from_mesh(worn.data); expect(all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True) > 0, 'the worn rock is open or inside out'); bm.free()
    large = lambda o: sum(sorted((p.area for p in o.data.polygons), reverse=True)[:14]) / sum(p.area for p in o.data.polygons)
    crisp = land.rock((1.6, 1.2, .9), seed=3, feet=0, soft=0); bm = bmesh.new(); bm.from_mesh(worn.data); bm.normal_update(); marked = [e.calc_face_angle(0) for e in bm.edges if not e.smooth]; bm.free(); expect(len(marked) <= 4 and all(a > 1.04 for a in marked), f'edges of the worn rock are marked sharp: {marked}'); expect(large(worn) < large(crisp) - .08, f'the edges of the worn rock are not rounded: {large(worn):.2f} of the skin in its large faces, {large(crisp):.2f} when crisp'); near(W[:, 2].max(), .9, 1e-3, 'height of the worn rock'); near(W[:, 2].min(), 0, 1e-4, 'base of the worn rock')
    kids = [c for c in worn.children if c.get('land') == 'moss']; expect(len(kids) == 1 and len(kids[0].data.polygons) > 40, 'no blades of grass in the moss'); expect(not land.rock(seed=3, tufts=False).children and not land.rock(seed=3, moss=0).children, 'blades where none were asked for, or without moss')
    raises(lambda: land.rock((1, 0, 1)), 'metres above 0'); raises(lambda: land.rock(moss=2), 'from 0 to 1')


@case('moss lies on what looks up and nowhere else, and moss=0 leaves the stone bare')
def _():
    r = land.rock(seed=2, moss=.6, soft=0); m = attr(r, 'moss'); nz = np.array([v.normal.z for v in r.data.vertices])
    expect(m[nz > .98].mean() > .55, 'the flat top has no moss'); expect(m[nz < .2].max() < .01, 'moss hangs on the sides'); expect(attr(land.rock(seed=2, moss=0, soft=0), 'moss').max() == 0, 'moss=0 still left moss')
    less = attr(land.rock(seed=2, moss=.2, soft=0), 'moss'); expect(less.mean() < m.mean(), 'less moss was asked for and more came')


@case('the path of a drawn ground is earth with a torn border, lies lower and flatter than the field, and keep_off keeps the grass from it')
def _():
    line = [(-10, -2), (0, 1), (10, -1)]; g = land.ground((20, 20), path=line, width=2.4, relief=.5); me = g.data; s = attr(g, 'soil'); P = np.array([v.co[:] for v in me.vertices])
    d = land._to_line(P[:, :2], land._curve(np.array(line, float))); expect(s[d < .3].min() > .5, 'the middle of the path is not earth'); expect(s[d > 3.5].max() == 0, 'earth far from the path')
    edge = d[(s > .4) & (s < .6)]; between(edge.std(), .12, .9, 'how far the border wanders, in metres'); between(float((s > .5).mean()), .08, .2, 'share of the ground that is path')
    between(np.ptp(P[:, 2]), .2, .9, 'rise of the field'); near(np.ptp(P[:, 0]), 20, 1e-4, 'its size'); damp = attr(g, 'damp'); expect(damp[s == 0].max() == 0 and damp[s > .9].max() > .6, 'damp earth is not on the path alone')
    flat = land.ground((20, 20), path=line, width=2.4, relief=0); z = np.array([v.co.z for v in flat.data.vertices]); fs = attr(flat, 'soil'); between(float(z[fs == 0].mean() - z[fs > .95].mean()), .04, .12, 'how far the path is trodden in, in metres'); between(float(z[fs > .95].std()), .008, .04, 'ruts and lumps on the path')
    plain = land.ground((20, 20), relief=.5); expect(attr(plain, 'soil').max() == 0, 'a ground without a path has earth')
    sunk = (P[:, 2] - np.array([v.co.z for v in plain.data.vertices]))[s > .99]; expect(sunk.mean() < -.02, f'the path does not lie lower than the field: {sunk.mean():.3f} m'); expect(sunk.std() > .001, 'the path keeps every small rise of the field')
    level = [np.array([v.co.z for v in land.ground((20, 20), path=p, relief=r).data.vertices]) for p, r in ((line, .5), (line, 0), (None, .5))]; kept = (level[0] - level[1] - level[2])[s > .99]; expect(kept.std() > .005, f'the small rises of the field run through the path: {kept.std():.4f} m')
    circles = land.keep_off(g); tufts = [land.tuft(seed=i) for i in range(4)]; c = flora.cover(g, tufts, per_m2=30, contrast=.2, avoid=circles); Q = np.array([v.co[:] for v in c.data.vertices])
    expect(len(Q) > 5000, f'only {len(Q)} tufts grew'); between(float((land._to_line(Q[:, :2], land._curve(np.array(line, float))) < .6).mean()), 0, .002, 'share of the tufts that stand in the middle of the path')
    g.location = (5, 0, 0); moved = land.keep_off(g); near(moved[0][0] - circles[0][0], 5, 1e-4, 'the circles after the ground was moved')
    raises(lambda: land.keep_off(tufts[0]), 'not a ground'); raises(lambda: land.ground((20, 20), path=[(0, 0)]), 'two or more'); raises(lambda: land.ground((4000, 4000), cell=.1), 'raise cell')


@case('a drawn tuft is broad blades that end in a point, bend outward and are all shaded as if they looked up')
def _():
    t = land.tuft(height=.3, blades=9, seed=2); me = t.data; P = np.array([v.co[:] for v in me.vertices]); along = attr(t, 'along'); expect(len(me.polygons) == 9 * 4 and len(P) == 9 * 9, f'{len(me.polygons)} faces on {len(P)} points for 9 blades')
    tips = P[along > .99]; feet = P[along < .01]; expect(len(tips) == 9 and len(feet) == 18, 'a blade has one tip and two points at its foot'); near(feet[:, 2].max(), 0, 1e-6, 'the feet stand on the ground')
    between(tips[:, 2].max(), .2, .34, 'the highest tip'); expect(np.hypot(*tips[:, :2].T).mean() > 1.5 * np.hypot(*feet[:, :2].T).mean(), 'the blades do not bend outward')
    wide = [np.linalg.norm(P[i] - P[i + 1]) for i in range(0, 8, 2)]; expect(wide[1] > wide[0] and wide[3] < wide[1] * .7, f'a blade should be widest a third up and narrow to its tip: {np.round(wide, 4)}')
    N = np.array([c.vector[:] for c in me.corner_normals]); expect(N[:, 2].min() > .9, 'some blade is not shaded as looking up')
    expect(not np.allclose(P, [v.co[:] for v in land.tuft(height=.3, blades=9, seed=3).data.vertices]), 'two seeds gave one tuft'); raises(lambda: land.tuft(blades=0), 'one or more')


@case('a boulder is one solid of its exact size, and what is modelled is what is lit and painted: flat facets lit as flat, with the paint on their real edges')
def _():
    import bmesh
    for size in ((2.6, 1.9, 1.2), (1.2, 3.0, .8)):
        b = land.boulder(size, seed=3, tufts=False); P = places(b); expect(np.allclose(np.ptp(P, axis=0), size, rtol=1e-3), f'{size}: it is {np.ptp(P, axis=0)}'); near(P[:, 2].min(), 0, 1e-6, 'its base')
        bm = bmesh.new(); bm.from_mesh(b.data); vol = bm.calc_volume(signed=True); expect(all(e.is_manifold for e in bm.edges) and vol > 0, 'the boulder is open or inside out'); bm.free(); expect(len(islands(b, 0)) == 1, 'the blocks were not joined into one solid')
    me = b.data; tone, seam, worn = attr(b, 'tone'), attr(b, 'seam'), attr(b, 'worn'); area = np.array([p.area for p in me.polygons]); N = np.array([c.vector[:] for c in me.corner_normals]); facets = [p for p in me.polygons if not seam[p.index] and not worn[p.index] and abs(tone[p.index] - .6) > 1e-6]
    between(len(facets), 12, 200, 'cut facets'); between(len(set(np.round(tone[[p.index for p in facets]], 4))), 10, 200, 'tones on them'); expect(sum(p.area for p in facets) > .55 * sum(p.area for p in me.polygons if p.normal.z > -.99), 'the cut facets are not most of what one sees')
    flat = max(max(abs((P[i] - np.array(p.center)) @ np.array(p.normal)) for i in p.vertices) for p in facets if p.area > .003 * area.sum()); expect(flat < 4e-3, f'a cut facet is bent by {flat * 1000:.1f} mm')      # slivers left by the rounding are not looked at
    lit = max(np.degrees(np.arccos(np.clip(N[i] @ np.array(p.normal), -1, 1))) for p in facets for i in p.loop_indices); expect(lit < 2, f'a facet is lit as if it were turned {lit:.0f} degrees from where it is')
    strips = (seam + worn) > 0; between(float(area[strips].sum() / area.sum()), .03, .25, 'share of the skin that is strips along the edges'); expect(worn.sum() > 40 and seam.sum() >= 1, f'{int(worn.sum())} faces of worn edge and {int(seam.sum())} of crevice')
    edge = {k: i for i, k in enumerate(me.edge_keys)}; side = {}
    for p in me.polygons:
        for k in p.edge_keys: side.setdefault(k, []).append(p.index)
    turn = []
    for p in me.polygons:                                                                                    # a strip lies where the shape really turns: the faces across it look different ways
        if not strips[p.index] or p.area < 1e-4: continue
        near_ = {q for k in p.edge_keys for q in side[k] if not strips[q]}; n = [np.array(me.polygons[q].normal) for q in near_]
        if len(n) >= 2: turn.append(np.degrees(np.arccos(np.clip(min(a @ c for a in n for c in n), -1, 1))))
    expect(len(turn) > 10 and np.median(turn) > 15, f'strips lie where the shape does not turn: the faces beside them differ by {np.median(turn):.0f} degrees')
    same, other, sharp = places(land.boulder(size, seed=3, tufts=False)), places(land.boulder(size, seed=4, tufts=False)), land.boulder(size, seed=3, soft=0, tufts=False)
    expect(np.allclose(same, P), 'one seed gave two boulders'); expect(len(other) != len(P) or not np.allclose(other, P), 'two seeds gave one boulder'); expect(attr(sharp, 'worn').sum() == 0 and attr(sharp, 'seam').sum() == 0, 'soft=0 still made strips')
    g = land.ground((12, 12), relief=.6); stood = land.boulder((2, 1.5, 1), at=(2, 1, 9), on=g, moss=.8); z = land.height(g, 2, 1); between(stood.location.z - z, -.25, .02, 'a boulder on a ground, against the ground under its middle'); expect(any(c.get('land') == 'moss' for c in stood.children), 'no blades of grass in the moss of a boulder')
    one = land.boulder(size, seed=3, blocks=1, tufts=False); expect(attr(one, 'seam').sum() == 0, 'a boulder of one block has a crevice'); raises(lambda: land.boulder((1, 0, 1)), 'metres above 0'); raises(lambda: land.boulder(blocks=0), 'blocks')


@case('a verge is short grass that thins out from the turf onto the path, lower the farther it stands on the earth')
def _():
    line = [(-10, -2), (0, 1), (10, -1)]; g = land.ground((20, 20), path=line, relief=.3); v = land.verge(g, seed=2); Q = np.array([p.co[:] for p in v.data.vertices]); size = attr(v, 'size'); d = land._to_line(Q[:, :2], land._curve(np.array(line, float)))
    expect(v['count'] == len(Q) > 400 and v.get('nature') == 'cover', f'{len(Q)} tufts in the verge'); G0 = np.array([p.co[:] for p in g.data.vertices]); soil = attr(g, 'soil'); pick = slice(None, None, 8)
    at = soil[np.linalg.norm(Q[pick, None, :2] - G0[None, :, :2], axis=2).argmin(1)]; earth = G0[soil > .5]; off = np.array([np.hypot(*(earth[:, :2] - q[:2]).T).min() for q in Q[pick][at <= .5]]); expect(off.max() < 1.1 and at.max() < 1, 'tufts of the verge stand far from the border of the path'); between(float((at > .8).mean()), .005, .15, 'share of the verge far out on the earth')
    expect(np.corrcoef(size[pick], at)[0, 1] < -.5, 'tufts on the earth are not lower than those by the turf'); between(float(d.max()), 1.0, 3.0, 'how far from the middle of the path the verge reaches, in metres')
    G = np.array([p.co[:] for p in g.data.vertices]); k = [np.argmin(np.hypot(*(G[:, :2] - q[:2]).T)) for q in Q[::40]]; expect(np.abs(Q[::40, 2] - G[k, 2]).max() < .06, 'tufts of the verge are not on the ground')
    raises(lambda: land.verge(land.ground((6, 6))), 'no path'); raises(lambda: land.verge(g, per_m2=0), 'more than 0')


@case('pebbles are small separate stones that lie on the path, at its height, each with a tone')
def _():
    g = land.ground((20, 20), path=[(-10, -2), (0, 1), (10, -1)], relief=.4); p = land.pebbles(g, 40, size=(.05, .15), seed=2); me = p.data; P = np.array([v.co[:] for v in me.vertices]); G = np.array([v.co[:] for v in g.data.vertices]); s = attr(g, 'soil')
    stones = islands(p, 0); expect(len(stones) == 40 and p['count'] == 40, f'{len(stones)} stones for 40'); near(max(np.ptp(q[:, :2], axis=0).max() for q in stones), .15, .03, 'the largest pebble across')
    for q in stones[::4]:
        k = np.argmin(np.hypot(*(G[:, :2] - q[:, :2].mean(0)).T)); expect(s[k] > .5, 'a pebble lies in the grass'); between(q[:, 2].min() - G[k, 2], -.03, .03, 'a pebble against the ground under it')
    expect(len(set(np.round(attr(p, 'tone'), 3))) > 8, 'the pebbles are all of one tone'); raises(lambda: land.pebbles(land.ground((6, 6))), 'no path'); raises(lambda: land.pebbles(p), 'not a ground')


@case('drawn foliage covers a few balls with clusters of leaves, each cluster shaded as one and lit from above on its ball')
def _():
    t = tree.grow('oak', detail=.1, seed=3); wood = len(t.wood.data.polygons); o = drawn.foliage(t, land.painted('leaf'), cards=600, leaves=10, seed=2, full=False); me = o.data
    expect(t.leaves == o and o.parent == t.wood and o.get('nature') == 'crown', 'the foliage did not take the place of the leaves'); expect(len(t.wood.data.polygons) < wood, 'the twigs were left on')
    between(t.facts['leaves'], 2500, 6000, 'leaves'); between(len(me.polygons), 10000, 60000, 'faces'); op, tint = attr(o, 'open'), attr(o, 'tint'); P = np.array([v.co[:] for v in me.vertices]); N = np.array([c.vector[:] for c in me.corner_normals]); lv = np.array([l.vertex_index for l in me.loops])
    leafy = tint > 0; between(len(set(np.round(tint[leafy], 4))), 250, 600, 'clusters with a tint of their own')
    one = np.where(leafy)[0][-18:]; n1 = N[np.isin(lv, one)]; bend = np.degrees(np.arccos(np.clip((n1 @ n1.T).min(), -1, 1))); between(bend, 8, 50, 'degrees between the shading of the two halves of one folded leaf')
    flat = drawn.foliage(tree.grow('oak', detail=.1, seed=3), land.painted('leaf'), cards=600, leaves=10, seed=2, twigs=False, full=False); between(len(flat.data.polygons) / len(me.polygons), .2, .6, 'faces of flat leaves against sprigs')
    thick = drawn.foliage(tree.grow('oak', detail=.1, seed=3), land.painted('leaf'), cards=600, leaves=10, seed=2); T = places(thick); tt = attr(thick, 'tint') > 0; expect(len(thick.data.polygons) > 1.3 * len(me.polygons), 'a full crown has no more leaves than a thin one')
    balls = T[~tt].reshape(-1, 42, 3); Ct = balls.mean(1); Rt = np.linalg.norm(balls - Ct[:, None], axis=2).max(1); Q = T[tt][::7]; e = np.linalg.norm(Q[:, None] - Ct[None], axis=2) / (Rt[None] / .56); far = e.min(1); between(float((far < .9).mean()), .2, .9, 'share of the leaf points that lie inside the outer layer')
    expect(float(np.quantile(far, .995)) < 1.45, f'leaves hang in the air, {np.quantile(far, .995):.2f} ball radii from the middle of the nearest ball')
    C = P[~leafy].reshape(-1, 42, 3).mean(1); expect(len(C) >= 20, f'{len(C)} balls: the masses carry no smaller ones'); r = np.linalg.norm(P[leafy][:, None] - C[None], axis=2).min(1); between(r.std() / r.mean(), .2, .9, 'how unevenly the leaves stand off the middle of their ball')
    expect(np.corrcoef(op[leafy], P[leafy][:, 2])[0, 1] > .2, 'clusters on top of the crown are not the open ones')
    span = np.ptp(P, axis=0); between(span[2] / max(span[0], span[1]), .4, 1.4, 'height of the crown against its width'); expect(nc.check(t, quiet=True) is not None, 'the check could not read the tree')
    raises(lambda: drawn.foliage(tree.grow('palm', detail=.1), land.painted('leaf')), 'not a heap of round masses'); raises(lambda: drawn.foliage(t, land.painted('leaf'), cards=0), 'one or more')


@case('a modelled trunk has plates and furrows of real depth, broken at different heights, roots that spread, and paint that can follow them')
def _():
    t = tree.grow('oak', detail=.1, seed=3); before = len(t.wood.data.polygons); t0 = t.wood.copy(); t0.data = t.wood.data.copy(); B = places(t0); rb = attr(t0, 'radius'); w = drawn.trunk(t, seed=2); me = w.data; P = places(w); fur, bark, rad = attr(w, 'furrow'), attr(w, 'barked'), attr(w, 'radius'); g = np.array([d.vector[:] for d in me.attributes['grain'].data])
    expect(w == t.wood and len(me.polygons) > before + 20000 and t.facts['wood_faces'] == len(me.polygons), f'{before} faces became {len(me.polygons)}'); between(float((fur[bark > .9] > .5).mean()), .12, .45, 'share of the bark that is furrow')
    band = (bark > .99) & (P[:, 2] > 1.2) & (P[:, 2] < 2.2) & (rad > .8 * rad[(P[:, 2] > 1.2) & (P[:, 2] < 2.2)].max()); out = np.hypot(P[band, 0] - P[band, 0].mean(), P[band, 1] - P[band, 1].mean()); deep = out[fur[band] > .8].mean() - out[fur[band] < .1].mean()
    between(-deep, .008, .08, 'metres a furrow lies below the crown of a plate, on the trunk'); ax, axb = attr(w, 'axis', np.int32), attr(t0, 'axis', np.int32); stem = axb[rb.argmax()]; low = lambda Q, A: np.hypot(*(Q[(A == stem) & (Q[:, 2] > 0) & (Q[:, 2] < .25)][:, :2] - Q[A == stem][:, :2].mean(0)).T).max(); foot, was = low(P, ax), low(B, axb); expect(foot > 1.08 * was, f'the foot of the trunk does not spread: {foot:.2f} m against {was:.2f}')
    ring = band & (fur > .8) & (np.abs((g[:, 2] / .75) % 1 - .5) > .46); expect(ring.sum() < .5 * (band & (fur > .8)).sum(), 'the plates break at one height all round, like a hoop'); expect('plain' in land.painted('bark') and len(land.painted('bark').node_tree.nodes) > 8, 'no paint for bark')
    raises(lambda: drawn.trunk(t), 'modelled already'); raises(lambda: drawn.trunk(tree.grow('oak', detail=.1, seed=4), plates=2), 'three or more'); smooth = tree.grow('oak', detail=.1, seed=3); drawn.trunk(smooth, depth=0, roots=0); expect(np.abs(places(smooth.wood)[attr(smooth.wood, 'barked') < .01] - 0).size > 0, 'nothing left of the thin wood')


@case('moss on a boulder is cushions of real shape with grass in them, on the faces that look up; tufts=False paints it on and models none')
def _():
    b = land.boulder((2.6, 1.9, 1.2), seed=3, moss=.7); kids = [c for c in b.children if c.get('land') == 'moss']; expect(len(kids) == 1, 'no moss on the boulder'); m = kids[0]; P = places(m); R = places(b)
    expect([x.get('land') for x in m.data.materials] == ['moss', 'grass'] and len(m.data.polygons) > 800, f'{len(m.data.polygons)} faces of moss'); cushion = np.array([v.co[:] for p in m.data.polygons if p.material_index == 0 for v in [m.data.vertices[p.vertices[0]]]])
    between(float(np.ptp(cushion[:, 2])), .03, 1.0, 'how far the cushions reach in height'); expect(cushion[:, 2].min() > .2 and np.abs(cushion[:, 0]).max() < 1.4 and np.abs(cushion[:, 1]).max() < 1.05, 'moss beside the boulder or at its foot'); expect(attr(b, 'moss').max() == 0, 'moss is painted on under the cushions as well')
    along = attr(m, 'along'); expect(along.min() < .2 and along.max() > .8, 'the cushions have no dark rim and light crown for the paint')
    painted = land.boulder((2.6, 1.9, 1.2), seed=3, moss=.7, tufts=False); expect(not painted.children and attr(painted, 'moss').max() > .3, 'tufts=False should paint the moss and model none'); expect(not land.boulder((2.6, 1.9, 1.2), seed=3, moss=0).children, 'moss=0 still grew moss')


@case('one pair of tints colours the whole picture: tones() gives the two colours of a paint, and painted() is kept, not made twice')
def _():
    lit, dark = land.tones('#569e40'); v = lambda h: [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    expect(all(a >= b for a, b in zip(v(lit), v(dark))) and v(dark)[2] > v(dark)[0], f'shade should be darker and bluer than light: {lit} {dark}'); expect(land.tones('#ffffff', '#ffffff', '#ffffff') == ('#ffffff', '#ffffff'), 'white paint under white tints is not white')
    a, b = land.painted('rock'), land.painted('rock'); expect(a == b, 'the same paint was made twice'); expect(land.painted('rock', shade='#404040') != a, 'another tint gave the same material')
    expect(all(land.painted(k).node_tree.nodes for k in land.PAINT), 'a paint has no nodes'); raises(lambda: land.painted('snow'), 'no paint'); raises(lambda: land.painted('turf', colors=('#fff',)), 'takes 5')
    s = land.sun((-.6, -.4, .7)); d = s.rotation_quaternion @ __import__('mathutils').Vector((0, 0, 1)); expect(d.x < 0 and d.y < 0 and d.z > 0, 'the sun does not stand where it was put'); raises(lambda: land.sun((1, 0, -1)), 'above the ground')


def flat_share(r): return sum(p.area for p in r.data.polygons if len(p.vertices) > 4 and abs(p.normal.z) < .9) / sum(p.area for p in r.data.polygons)


@case('the boulder has exactly the width, depth and height asked for, also when it is long or flat; cuts and chips both shape it; turn and at place it')
def _():
    for size in ((6, 1, .5), (3, 1, .6), (1.5, 1.2, .9), (.2, .2, 2)):
        for seed in range(6):
            r = land.rock(size, seed=seed, feet=0, soft=seed % 2); P = places(r); got = np.ptp(P, axis=0)
            expect(np.allclose(got, size, rtol=1e-3), f'{size}, seed {seed}: {got}'); near(P[:, 0].max(), size[0] / 2, size[0] * .01, 'it is not in the middle of its place'); bpy.data.objects.remove(r)
    import bmesh
    bulk = []
    for seed in range(6):
        r = land.rock((6, 1, .5), seed=seed, feet=0, chips=0, tufts=False); bm = bmesh.new(); bm.from_mesh(r.data); bulk.append(bm.calc_volume() / 3.0); bm.free()
    expect(np.mean(bulk) > .58, f'a long boulder is cut to a thin shape and stretched back to its size: it fills {np.mean(bulk):.2f} of its box')
    plain, cut = [np.mean([flat_share(land.rock(cuts=c, chips=0, feet=0, seed=k)) for k in range(4)]) for c in (0, 10)]; expect(cut > plain + .2, f'ten cuts leave no more flat faces than none: {cut:.2f} and {plain:.2f}')
    few, many = [np.mean([len(set(np.round(attr(land.rock(cuts=c, chips=0, feet=0, seed=k, soft=0, tufts=False), 'tone'), 3))) for k in range(6)]) for c in (3, 30)]; expect(many > few + 5, f'thirty cuts leave {many:.0f} tones and three cuts {few:.0f}: the cuts are not made')
    whole, chipped = [np.mean([len([p for p in land.rock(cuts=0, chips=c, feet=0, seed=k).data.polygons if len(p.vertices) > 4]) for k in range(4)]) for c in (0, 1)]; expect(chipped > whole + 5, f'chips=1 breaks no flakes off: {chipped} faces and {whole}')
    r = land.rock((2, 1, 1), at=(5, -3, 2), turn=90, feet=0); bpy.context.view_layer.update(); W = np.array([r.matrix_world @ v.co for v in r.data.vertices])
    expect(np.allclose(np.ptp(W, axis=0), (1, 2, 1), rtol=1e-3) and np.allclose((W.max(0) + W.min(0)) / 2, (5, -3, 2.5), atol=.02), f'turned and placed, it is {np.ptp(W, axis=0)} at {(W.max(0) + W.min(0)) / 2}')


@case('a drawn rock has no doubled points and no face without area, and every tuft stands on feet of its own')
def _():
    for seed in range(40):
        r = land.rock(seed=seed, soft=seed % 2); P = places(r); E = np.array([e.vertices for e in r.data.edges]); short = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1).min(); area = min(p.area for p in r.data.polygons)
        expect(short > 3e-3 and area > 1e-8, f'seed {seed}: an edge of {short:.2g} m, a face of {area:.2g} m2'); bpy.data.objects.remove(r)
    for size in ((1.5, 1.2, .9), (6, 1, .5), (.2, .2, 2)):
        for seed in range(12):
            r = land.rock(size, seed=seed, tufts=False, soft=(1, .3)[seed % 2]); faces = np.zeros(len(r.data.edges), int); P = places(r); short = min(np.linalg.norm(P[e.vertices[0]] - P[e.vertices[1]]) for e in r.data.edges)
            expect(short > min(1e-3, min(size) * 2e-3), f'{size}, seed {seed}: an edge of {short:.2g} m')
            for l in r.data.loops: faces[l.edge_index] += 1
            expect((faces == 2).all(), f'{size}, seed {seed}: {(faces > 2).sum()} edges with three faces or more, {(faces < 2).sum()} open'); bpy.data.objects.remove(r)
    feet = [places(t)[attr(t, 'along') < .01][:, :2].reshape(-1, 2, 2).mean(1) for t in (land.tuft(seed=1), land.tuft(seed=2))]; expect(np.linalg.norm(feet[0] - feet[1], axis=1).max() > .01, 'two tufts stand on one pattern of feet')


@case('a rock given a ground stands on it: no edge of its base in the air, on a scaled, turned and moved ground too')
def _():
    g = land.ground((20, 20), relief=1.2); g.scale = (1.5, 1, 2); g.rotation_euler[2] = .7; g.location = (3, 0, 1); rng = np.random.default_rng(5)
    for k, (x, y) in enumerate(rng.uniform(-6, 6, (25, 2))):
        r = land.rock((1.6, 1.2, .9), at=(x + 3, y, 99), turn=k * 31, seed=k % 5, on=g); bpy.context.view_layer.update(); W = np.array([r.matrix_world @ v.co for v in r.data.vertices]); base = W[places(r)[:, 2] < 1e-3]
        air = base[:, 2] - land.height(g, base[:, 0], base[:, 1]); expect(air.max() <= 0, f'at {x:.1f}, {y:.1f} there is {air.max():.3f} m of air under the base'); expect(W[:, 2].max() > land.height(g, x + 3, y) + .2, 'it was sunk out of sight'); bpy.data.objects.remove(r)
    flat = land.ground((4, 4), relief=0, at=(0, 0, 2)); near(land.height(flat, 0, 0), 2.0, .05, 'the height of a flat ground')
    before = len(bpy.data.objects), len(bpy.data.meshes); raises(lambda: land.rock(on=flat, at=(9, 9, 0)), 'not over'); expect((len(bpy.data.objects), len(bpy.data.meshes)) == before, 'a refused rock stayed in the file')


@case('keep_off follows a ground that was turned and scaled: no grass stands on the earth')
def _():
    line = [(-10, -2), (0, 1), (10, -1)]
    for scale, turn in (((2, 2, 2), 0), ((1, 1, 1), 90), ((3, 1, 1), 30)):
        g = land.ground((20, 20), path=line); g.scale = scale; g.rotation_euler[2] = math.radians(turn); g.location = (4, 1, 0)
        c = flora.cover(g, [land.tuft(seed=i) for i in range(4)], per_m2=8, contrast=.2, avoid=land.keep_off(g)); bpy.context.view_layer.update()
        Q = np.array([c.matrix_world @ v.co for v in c.data.vertices]); W = np.array(g.matrix_world.inverted()); L = Q @ W[:3, :3].T + W[:3, 3]
        on = float((land._to_line(L[:, :2], land._curve(np.array(line, float))) < .6).mean()); expect(on < .002, f'scale {scale}, turned {turn}: {on:.1%} of the tufts stand in the middle of the path'); bpy.data.objects.remove(g); bpy.data.objects.remove(c)


@case('land.sun stands in the scene you are in, leaves an object of yours with its name alone, and points where you say under a turned parent')
def _():
    from mathutils import Vector
    first = reset(); other = bpy.data.objects.new('land sun', bpy.data.lights.new('land sun', 'POINT')); first.collection.objects.link(other)
    a = land.sun((-1, 0, 1)); expect(a != other and a.data.type == 'SUN' and other.data.type == 'POINT', 'a light of the user was taken for the sun'); expect(land.sun((-1, 0, 1)) == a, 'a second sun was made')
    way = lambda o: tuple(round(float(v), 2) + 0.0 for v in o.matrix_world.to_3x3().normalized() @ Vector((0, 0, 1)))
    b_scene = bpy.data.scenes.new('B'); bpy.context.window.scene = b_scene; b = land.sun((1, 0, 1)); bpy.context.view_layer.update()
    expect(b.name in b_scene.objects and b != a, 'the second scene got no sun'); bpy.context.window.scene = first; bpy.context.view_layer.update(); expect(way(a) == (-.71, 0, .71), f'the sun of the first scene was turned: {way(a)}')
    p = bpy.data.objects.new('turned', None); first.collection.objects.link(p); p.rotation_euler = (1, 0, 2); a.parent = p; land.sun((0, -1, 1)); bpy.context.view_layer.update(); expect(way(a) == (0, -.71, .71), f'under a turned parent it points {way(a)}')


@case('odd input to the drawn meadow is refused in words, and a width the faces cannot hold is not drawn in pieces')
def _():
    for f, text in ((lambda: land.rock(cuts=1.5), 'whole number'), (lambda: land.rock(size=(1, 1)), '3 numbers'), (lambda: land.ground(30), '2 numbers'), (lambda: land.ground((float('nan'), 3)), '2 numbers'),
                    (lambda: land.ground((10, 10), path=[(0, float('nan')), (1, 1)]), 'two or more'), (lambda: land.ground((10, 10), path=[(40, 40), (50, 50)]), 'does not cross'), (lambda: land.ground((10, 10), path=[(-5, 0), (5, 0)], width=.5), 'breaks into pieces'),
                    (lambda: land.tones('red'), 'not a colour'), (lambda: land.painted('turf', colors=('a', 'b', 'c', 'd', 'e')), 'not a colour'), (lambda: land.sun((1, 1)), '3 numbers'), (lambda: land.tuft(blades=2.5), 'whole number')): raises(f, text)
    land.rock(seed=-3); land.ground((4, 4), seed=-3); land.tuft(seed=-3); land.ground((10, 10), path=[(-5, 0), (5, 0)], width=.5, cell=.1)
    expect(land.tones('#fff') == land.tones('#ffffff'), "'#fff' is not white"); expect(land.tones('#ffffff', sun=(2, 2, 2))[0] == '#ffffff', 'a tint above 1 made no colour')


def _top(sc, path, side, px):
    """The scene seen straight from above, everything lit."""
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); cam.data.type = 'ORTHO'; cam.data.ortho_scale = side; cam.location = (0, 0, 10); sc.camera = cam
    sc.render.engine = 'BLENDER_EEVEE'; sc.render.resolution_x = sc.render.resolution_y = px; sc.view_settings.view_transform = 'Standard'; sc.render.filepath = out(path); bpy.ops.render.render(write_still=True); return pixels(sc.render.filepath)[:, :, :3]


@case('the paints show what they are told: earth on the path, moss where it grows, a tone to a face, a blade from dark foot to light tip, a few dry tufts', needs='eevee', slow=True)
def _():
    sc = reset(); sc.world.color = (1, 1, 1); land.sun((0, 0, 1))
    def card(kind, x, y, half, **values):
        me = bpy.data.meshes.new('card'); me.from_pydata([(x - half, y - half, 0), (x + half, y - half, 0), (x + half, y + half, 0), (x - half, y + half, 0)], [], [(0, 1, 2, 3)])
        for k, v in values.items(): land._value(me, k, [v] * 4)
        me.materials.append(land.painted(kind)); o = bpy.data.objects.new('card', me); sc.collection.objects.link(o); return o
    rows = [('turf', dict(soil=0)), ('turf', dict(soil=1)), ('rock', dict(tone=0, moss=0)), ('rock', dict(tone=1, moss=0)), ('rock', dict(tone=0, moss=1)), ('grass', dict(along=0)), ('grass', dict(along=1))]
    for i, (kind, values) in enumerate(rows): card(kind, i - 3, 3, .45, **values)
    dry = [card('grass', (i % 12) * .6 - 3.3, -(i // 12) * .45, .15, along=1) for i in range(72)]
    a = _top(sc, 'land_paint.png', 8, 320); at = lambda x, y: a[int(160 - y * 40) - 12:int(160 - y * 40) + 13, int(160 + x * 40) - 12:int(160 + x * 40) + 13].reshape(-1, 3).mean(0)
    field, earth, dark_stone, lit_stone, moss, foot, tip = [at(i - 3, 3) for i in range(7)]
    expect(field[1] > field[0] and earth[0] > earth[1] > earth[2], f'field {field}, path {earth}'); expect(lit_stone.sum() > dark_stone.sum() + .15, f'two tones of stone: {dark_stone} {lit_stone}')
    expect(moss[1] > moss[2] + .15 and dark_stone[1] < dark_stone[2] + .1, f'moss {moss} on stone {dark_stone}'); expect(tip.sum() > foot.sum() + .3, f'foot {foot}, tip {tip}')
    yellow = np.mean([at(o.data.vertices[0].co.x + .15, o.data.vertices[0].co.y + .15)[0] > at(o.data.vertices[0].co.x + .15, o.data.vertices[0].co.y + .15)[1] * .97 for o in dry]); between(float(yellow), .03, .35, 'share of the tufts that are dry')


@case('the brush strokes of the field are turned, not all stripes along Y', needs='eevee', slow=True)
def _():
    sc = reset(); sc.world.color = (1, 1, 1); land.sun((0, 0, 1)); land.ground((24, 24), relief=0)
    g = _top(sc, 'land_strokes.png', 20, 256)[:, :, 1]; dx, dy = g[1:-1, 2:] - g[1:-1, :-2], g[:-2, 1:-1] - g[2:, 1:-1]      # rows run downward, so up is the row before
    across = .5 * math.degrees(math.atan2(2 * (dx * dy).sum(), (dx * dx).sum() - (dy * dy).sum())); along = (across + 90) % 180
    metric('drawn turf: direction of the strokes, degrees from X', along); between(along, 30, 75, 'direction of the strokes, degrees from X')


@case('fault: a drawn meadow in the wrong surroundings is named, each fault on its own, and other scenes are left in silence')
def _():
    def build():
        sc = reset(); sc.render.engine = 'BLENDER_EEVEE'; sc.view_settings.view_transform = 'Standard'; land.sun(); g = land.ground((10, 10), relief=.8)
        return sc, g, land.rock(on=g, at=(1, 1, 0))
    def said(severity, word):
        notes = nc.check(quiet=True); expect(len(notes) == 1 and notes[0].severity == severity and word in notes[0], f'one "{severity}" about {word!r} was expected: {notes}')
    sc, g, r = build(); bpy.context.view_layer.update(); before = sorted(o.name for o in bpy.data.objects), len(bpy.data.meshes), r.matrix_world.copy()
    expect(nc.check(quiet=True) == [], f'a sound meadow was faulted: {nc.check(quiet=True)}'); expect((sorted(o.name for o in bpy.data.objects), len(bpy.data.meshes), r.matrix_world) == before, 'the check changed the scene')
    sc.render.engine = 'CYCLES'; said('must fix', 'CYCLES')
    sc, g, r = build(); sc.objects['land sun'].data.energy = 5; said('must fix', 'no strong sun')
    sc, g, r = build(); bpy.data.objects.remove(sc.objects['land sun']); said('must fix', 'no strong sun')
    sc, g, r = build(); land.sun((1, 0, 1), name='another'); said('should fix', '2 strong suns')
    lamp = bpy.data.objects.new('p', bpy.data.lights.new('p', 'POINT')); sc.collection.objects.link(lamp); lamp.data.energy = .01; notes = nc.check(quiet=True); expect(sorted(n.severity for n in notes) == ['note', 'should fix'] and any('2 strong suns' in n for n in notes), f'two suns and a lamp: {notes}')
    sc, g, r = build(); lamp = bpy.data.objects.new('p', bpy.data.lights.new('p', 'POINT')); sc.collection.objects.link(lamp); lamp.data.energy = 0; expect(nc.check(quiet=True) == [], f'a lamp of 0 W was reported: {nc.check(quiet=True)}')
    sc, g, r = build(); b = land.boulder((2, 1.5, 1), at=(-2, -2, 0), on=g, tufts=False); expect(nc.check(quiet=True) == [], f'a boulder on its ground was faulted: {nc.check(quiet=True)}'); b.location.z += .5; said('should fix', 'of air under')
    sc, g, r = build(); sc.world = bpy.data.worlds.new('bright'); sc.world.use_nodes = True; bg = sc.world.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (1, 1, 1, 1); bg.inputs['Strength'].default_value = 3; said('must fix', 'shadows fade')
    sc, g, r = build(); sc.view_settings.view_transform = 'AgX'; said('should fix', 'view transform')
    sc, g, r = build(); r.location.z += .5; said('should fix', 'of air under'); expect(nc.check(r, quiet=True), 'a rock given by itself is not looked at')
    sc = reset(); sc.render.engine = 'CYCLES'; tree.grow('birch', height=3, detail=.05); expect(not [n for n in nc.check(quiet=True) if 'meadow' in n], 'a scene without a meadow was told about one'); expect(nc.meadow(quiet=True) == [], 'meadow() spoke of a scene without one')


@case('pebbles keep their size and lie on the ground when it was scaled, turned and moved just before; odd input to them and to the foliage is refused')
def _():
    g = land.ground((20, 20), path=[(-10, 0), (10, 0)], relief=.8); g.scale = (3, 3, 2); g.rotation_euler[2] = math.radians(90); g.location = (0, 0, 5)
    p = land.pebbles(g, 40, size=(.05, .15), seed=2); bpy.context.view_layer.update(); Q = [np.array([p.matrix_world @ bpy.data.meshes[p.data.name].vertices[i].co for i in range(len(p.data.vertices))])]
    stones = islands(p, 0); across = max(np.ptp(q[:, :2], axis=0).max() for q in stones); between(float(across), .08, .19, 'the largest pebble across on a ground scaled by 3'); P = Q[0]
    between(float(np.ptp(P[:, 1])), 30, 61, 'how far they spread along the turned path'); d = P[:, 2] - land.height(g, P[:, 0], P[:, 1], missing=P[:, 2]); between(float(d.min()), -.05, .01, 'the lowest pebble point against the ground'); expect(d.max() < .15, f'a pebble floats {d.max():.2f} m up')
    land.pebbles(g, 5, seed=-1); raises(lambda: land.pebbles(g, 2.5), 'whole number'); raises(lambda: land.pebbles(g, size=.1), '2 numbers'); raises(lambda: land.pebbles(g, size=(.2, .1)), 'smallest and the largest')
    t = tree.grow('oak', detail=.1); wood = t.wood.data
    for f, text in ((lambda: drawn.foliage(t, land.painted('leaf'), cards=1.5), 'one or more'), (lambda: drawn.foliage(t, land.painted('leaf'), masses=101), 'at most 100')): raises(f, text); expect(t.wood.data == wood, 'a refused call cut the twigs off')
    drawn.foliage(t, land.painted('leaf'), cards=50, leaves=3); raises(lambda: drawn.foliage(t, land.painted('leaf')), 'drawn crown already')


@case('each sun has a leaf paint of its own, read from the scene in hand; other paints add no lamp; leaves left with no sun are reported')
def _():
    first = reset(); land.painted('rock'); land.painted('turf'); expect(not [o for o in first.objects if o.type == 'LIGHT'], 'painting stone or turf added a lamp')
    target = lambda m: m.node_tree.animation_data.drivers[0].driver.variables[0].targets[0].id
    sun = land.sun((-1, 0, 1)); a = land.painted('leaf'); expect(target(a) == sun, 'the leaves do not read the sun'); expect(land.painted('leaf') == a, 'the leaf paint was made twice')
    other = bpy.data.scenes.new('B'); bpy.context.window.scene = other; b = land.painted('leaf'); expect(a != b and target(b).name in other.objects and target(a) == sun, 'the leaves of a second scene read the sun of the first')
    sc = reset(); sc.render.engine = 'BLENDER_EEVEE'; sc.view_settings.view_transform = 'Standard'; sun = land.sun(); t = tree.grow('oak', detail=.1); drawn.foliage(t, land.painted('leaf'), cards=60, leaves=4); expect(nc.meadow(quiet=True) == [], f'{nc.meadow(quiet=True)}')
    bpy.data.objects.remove(sun); land.sun((1, 0, 1)); notes = nc.meadow(quiet=True); expect(len(notes) == 1 and notes[0].severity == 'must fix' and 'not in this scene' in notes[0], f'leaves without their sun: {notes}')
    land.painted('leaf'); expect(nc.meadow(quiet=True) == [], 'painting again did not give the leaves the new sun')


@case('the later paints show what they are told: damp earth is darker, leaves take three tones from the sun, bark stays on its branch', needs='eevee', slow=True)
def _():
    sc = reset(); sc.world.color = (1, 1, 1); sun = land.sun((0, 0, 1))
    def card(material, x, y, values):
        me = bpy.data.meshes.new('card'); me.from_pydata([(x - .9, y - .9, 0), (x + .9, y - .9, 0), (x + .9, y + .9, 0), (x - .9, y + .9, 0)], [], [(0, 1, 2, 3)])
        for k, v in values.items(): land._value(me, k, [v] * 4)
        me.materials.append(material); o = bpy.data.objects.new('card', me); sc.collection.objects.link(o); return o
    card(land.painted('turf'), -2, 2, dict(soil=1, damp=0)); card(land.painted('turf'), 2, 2, dict(soil=1, damp=1))
    open_, under = card(land.painted('leaf'), -2, -2, dict(open=.5, tint=0)), card(land.painted('leaf'), 2, -2, dict(open=0, tint=0))
    bark = card(land.painted('bark'), 0, 0, {}); parts.vectors(bark.data, 'grain', np.array([v.co[:] for v in bark.data.vertices]))
    shot = lambda: _top(sc, 'land_later.png', 8, 320); at = lambda a, x, y, h=20: a[int(160 - y * 40) - h:int(160 - y * 40) + h, int(160 + x * 40) - h:int(160 + x * 40) + h].reshape(-1, 3)
    one = shot(); full = at(one, -2, -2).mean(0); expect(at(one, -2, 2).mean(0).sum() > at(one, 2, 2).mean(0).sum() + .1, 'damp earth is no darker')
    strip = at(one, 0, 0); expect(np.ptp(strip.sum(1)) > .15, 'the bark has no furrows'); sun.rotation_quaternion = __import__('mathutils').Vector((0, 0, 1)).rotation_difference(__import__('mathutils').Vector((1, 0, .05)).normalized()); bpy.context.view_layer.update()
    two = shot(); half, deep = at(two, -2, -2).mean(0), at(two, 2, -2).mean(0); expect(full.sum() > half.sum() + .15 and half.sum() > deep.sum() + .1, f'three tones of leaf: {full} {half} {deep}')
    sun.rotation_quaternion = (1, 0, 0, 0); before = at(shot(), 0, 0)
    for v in bark.data.vertices: v.co.x += .4                                  # as the wind moves it; the grain stays with the points
    bark.data.update(); after = at(shot(), .4, 0); near(float(np.abs(after - before).mean()), 0, .02, 'how much the bark slid over its branch')


@case('a worn boulder has no spike on its edges, and shoulders: its top is no flat lid over the whole of it')
def _():
    lids = []
    for seed in range(20):
        r = land.rock(seed=seed, feet=0, tufts=False); V = places(r)
        worst = max(float(((V - np.array(p.center)) @ np.array(p.normal)).max()) for p in r.data.polygons if p.area > .014)      # one convex stone: nothing stands out beyond a large face
        expect(worst < .03, f'seed {seed}: a point stands {worst:.2f} m out beyond a face of the boulder'); lids.append(sum(p.area for p in r.data.polygons if p.normal.z > .97) / (1.5 * 1.2)); bpy.data.objects.remove(r)
    from mathutils.bvhtree import BVHTree
    for soft in (.25, .5, 1):
        for seed in range(20):
            r = land.rock(seed=seed, feet=0, soft=soft, tufts=False); me = r.data; me.calc_loop_triangles(); T = [tuple(t.vertices) for t in me.loop_triangles]; tr = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], T); big = lambda i: me.loop_triangles[i].area > 5e-4
            expect(not any(t.area > 1e-4 and t.normal.dot(me.polygons[t.polygon_index].normal) < 0 for t in me.loop_triangles), f'soft={soft}, seed {seed}: a part of the skin is folded back')
            expect(not any(big(a) and big(b) and not set(T[a]) & set(T[b]) for a, b in tr.overlap(tr)), f'soft={soft}, seed {seed}: the skin passes through itself'); bpy.data.objects.remove(r)
    expect(np.mean(lids) < .145, f'{np.mean(lids):.2f} of the width and depth is one flat top: a box with a lid')


@case('the verge leaves no bare band between the tall grass and the earth')
def _():
    from mathutils.kdtree import KDTree
    g = land.ground((20, 20), path=[(-10, 0), (10, 0)]); v = land.verge(g); P = places(g); s = attr(g, 'soil'); T = places(v)
    def near(points):
        tree_ = KDTree(len(points))
        for i, p in enumerate(points): tree_.insert((p[0], p[1], 0), i)
        tree_.balance(); return lambda p: tree_.find((p[0], p[1], 0))[2]
    earth, tuft_ = near(P[s > .5]), near(T); turf = [p for p, w in zip(P, s) if w <= .5 and earth(p) < .35 and abs(p[0]) < 9]
    held = np.mean([tuft_(p) < .2 for p in turf]); expect(held > .9, f'of the turf beside the earth only {held:.2f} has a tuft within 20 cm')


@case('a painted leaf adds no second sun beside a sun of the user, and colours given short are the colours given in full')
def _():
    sc = reset(); mine = bpy.data.objects.new('key', bpy.data.lights.new('key', 'SUN')); mine.data.energy = 80; sc.collection.objects.link(mine); m = land.painted('leaf')
    suns = [o for o in sc.objects if o.type == 'LIGHT']; expect(suns == [mine], f'painted leaf made another sun: {[o.name for o in suns]}'); expect(all(d.driver.variables[0].targets[0].id == mine for d in m.node_tree.animation_data.drivers), 'the leaves do not read the sun that is there')
    reset(); k = land.sun(name='key'); k.data.energy = 20; land.painted('leaf'); expect([o for o in bpy.context.scene.objects if o.type == 'LIGHT'] == [k], 'a land.sun of another name was not taken')
    short, full = land.painted('rock', colors=('#abc',) * 4), land.painted('rock', colors=('#aabbcc',) * 4); expect(short == full and len(short.node_tree.nodes) == len(land.painted('rock').node_tree.nodes), 'a short colour built another or half a material')


@case('the land of a drawn meadow refuses what it cannot do, in words, and leaves nothing behind')
def _():
    g = land.ground((12, 12), path=[(-6, 0), (6, 0)]); before = len(bpy.context.scene.objects); empty = bpy.data.objects.new('e', None); bpy.context.scene.collection.objects.link(empty)
    raises(lambda: land.rock(on=empty), 'no mesh'); raises(lambda: land.boulder(on=empty), 'no mesh'); expect(len(bpy.context.scene.objects) == before + 1, 'a refused rock was left in the scene')
    raises(lambda: land.keep_off(g, more=-1), '0 or more'); land.verge(g, seed=-5)
    t = tree.grow('oak', detail=.1); raises(lambda: drawn.foliage(t, land.painted('leaf'), cards='a'), 'one or more'); raises(lambda: drawn.foliage(t, land.painted('leaf'), cards=float('nan')), 'one or more'); drawn.foliage(t, land.painted('leaf'), cards=100, seed=-3)
    u = tree.grow('oak', detail=.1)
    for bad in (dict(depth=float('nan')), dict(depth='a'), dict(flare=float('inf')), dict(plates=float('nan')), dict(plates=10 ** 6), dict(seed='x')): raises(lambda: drawn.trunk(u, **bad), '0 or more')


@case('a drawn rock does what its settings say: wear, moss blades on its skin, shading from its large faces; a path its width and two ruts; keep_off its margin')
def _():
    def flat(soft): r = land.rock(seed=4, feet=0, soft=soft, tufts=False); a = sorted((p.area for p in r.data.polygons), reverse=True); return sum(a[:14]) / sum(a)
    expect(flat(.25) > flat(1) + .05, f'soft=.25 wears as much as soft=1: {flat(.25):.2f} and {flat(1):.2f} of the skin in the large faces')
    r = land.rock(seed=4, feet=0, tufts=False); me = r.data; big = max(me.polygons, key=lambda p: p.area); n = np.array(big.normal)
    off = [np.degrees(np.arccos(min(1, float(np.array(me.corner_normals[i].vector) @ n)))) for i in big.loop_indices]; expect(np.mean(off) < 15 and max(off) > .05, f'a large face is not lit by its own direction: {np.mean(off):.1f} degrees off')
    r = land.rock(seed=2, moss=.8, feet=0); blades = [c for c in r.children if c.get('land') == 'moss'][0]; P = places(r); B = places(blades); low = attr(blades, 'along') < .01 if 'along' in blades.data.attributes else None
    feet = B[np.argsort(B[:, 2])][:20]; from mathutils.bvhtree import BVHTree; skin = BVHTree.FromPolygons([v.co.copy() for v in r.data.vertices], [tuple(p.vertices) for p in r.data.polygons]); expect(max(skin.find_nearest(q.tolist())[3] for q in feet) < .08, 'the blades of the moss do not stand on the rock')
    def half(w): g = land.ground((20, 20), path=[(-10, 0), (10, 0)], width=w, relief=0); P = places(g); return float(np.abs(P[attr(g, 'soil') > .5, 1]).mean())
    expect(half(4) > 1.5 * half(2), f'a path twice as wide is not: {half(4):.2f} and {half(2):.2f}')
    g = land.ground((20, 20), path=[(-10, 0), (10, 0)], relief=0); P = places(g); inside = (np.abs(P[:, 0]) < 8) & (attr(g, 'soil') > .99); bed = [float(P[inside & (np.abs(np.abs(P[:, 1]) - y) < .08), 2].mean()) for y in (0, .45)]
    expect(bed[0] > bed[1] + .012 and all(float(P[inside & (np.abs(P[:, 1] - y) < .08), 2].mean()) < bed[0] - .012 for y in (.45, -.45)), f'no two ruts beside a middle that stands: {bed}')
    near(land.keep_off(g, more=.3)[0][2] - land.keep_off(g)[0][2], .3, 1e-6, 'the margin of keep_off')


@case('pebbles differ in size, and a verge takes its height and its seed')
def _():
    g = land.ground((20, 20), path=[(-10, 0), (10, 0)]); wide = [np.ptp(q[:, :2], axis=0).max() for q in islands(land.pebbles(g, 40, size=(.05, .17)), 0)]
    expect(min(wide) < .08 and max(wide) > .12, f'the pebbles are from {min(wide):.2f} to {max(wide):.2f} m wide')
    low, high, other = (land.verge(g, height=h, seed=s, name=f'v{h}{s}') for h, s in ((.15, 1), (.45, 1), (.15, 2)))
    tall = lambda v: max(max(p.co.z for p in o.data.vertices) for o in bpy.data.collections[f'{v.name} parts'].objects); between(tall(high) / tall(low), 2, 4, 'a verge three times as high')
    expect(low['count'] != other['count'] or not np.allclose(places(low)[:50], places(other)[:50]), 'another seed gave the same verge')


@case('the foliage takes its size and its seed')
def _():
    def made(**k): t = tree.grow('oak', detail=.1, seed=3); o = drawn.foliage(t, land.painted('leaf'), cards=200, leaves=8, **k); return places(o), attr(o, 'tint') > 0
    (a, la), (b, lb), (c, lc) = made(seed=1), made(seed=2), made(seed=1, size=.4)
    expect(len(a) != len(b) or not np.allclose(a, b), 'another seed gave the same crown')
    leaf = lambda P, L: float(np.linalg.norm(P[L][:12].max(0) - P[L][:12].min(0))); expect(leaf(c, lc) < .6 * leaf(a, la), f'size=.4 leaves leaves of {leaf(c, lc):.2f} m, the default {leaf(a, la):.2f}')


@case('the meadow check names other lamps, a sun below the horizon or hidden, a deleted sun through a tree, and rocks in the air wherever they stand')
def _():
    said = lambda what=None: ' | '.join(str(x) for x in (nc.check(what, quiet=True) if what is not None else nc.meadow(quiet=True)))
    sc = reset(); sc.render.engine = 'BLENDER_EEVEE'; sc.view_settings.view_transform = 'Standard'; sc.world = bpy.data.worlds.new('w'); sc.world.color = (.5, .6, .9)
    s = land.sun(); g = land.ground((12, 12), relief=0); a = land.rock(on=g, feet=0); expect(said() == '', f'a sound meadow: {said()}')
    lamp = bpy.data.objects.new('fill', bpy.data.lights.new('fill', 'AREA')); sc.collection.objects.link(lamp); expect('fill' in said(), 'an area lamp fills the shadows unreported'); bpy.data.objects.remove(lamp)
    s.rotation_quaternion = (0, 1, 0, 0); expect('below the horizon' in said(), 'a sun under the ground is not reported'); land.sun(); s.data.energy = 10; expect('no strong sun' in said(), 'a weak sun counts'); s.data.energy = 100; s.hide_render = True; expect('no strong sun' in said(), 'a sun hidden from the render counts'); s.hide_render = False
    b = land.rock((.5, .4, .3), feet=0, at=(0, 0, a.location.z + .7), name='top'); expect('air under' not in said(), f'a rock on a rock: {said()}'); bpy.data.objects.remove(b)
    b = land.rock(on=g, feet=0, at=(4.8, 0, 0), name='edge'); b.location.x = 6; expect('over the edge' in said(), 'a rock partly over the edge of its ground is not named'); bpy.data.objects.remove(b)
    other = bpy.data.objects.new('floor', bpy.data.meshes.new('floor')); other.data.from_pydata([(-20, -20, -3), (20, -20, -3), (20, 20, -3), (-20, 20, -3)], [], [(0, 1, 2, 3)]); sc.collection.objects.link(other)
    c = land.rock(on=other, feet=0, at=(30 - 20, 0, 0), name='far'); c.location.z += 1; expect('far' in said() and 'air under' in said(), 'a rock lifted off a ground of another kind is not named'); bpy.data.objects.remove(c)
    t = tree.grow('oak', detail=.1, at=(3, 3, 0)); drawn.foliage(t, land.painted('leaf'), cards=100); bpy.data.objects.remove(s); land.sun(name='other'); expect('read a sun' in said(t), f'check(t) passes leaves that read a deleted sun: {said(t)}')


@case('every python block of SKILL.md and drawn-meadow.md runs as written, in the order a reader meets them, and the oak stands clear of the path', slow=True)
def _():
    import re
    blocks = [b for f in ('SKILL.md', os.path.join('references', 'drawn-meadow.md')) for b in re.findall(r"```python\n(.*?)```", open(os.path.join(ROOT, 'skills', 'blender-nature', f), encoding='utf-8').read(), re.S)]
    example = re.search(r"\n\n(    import land.*?)\n" + '"' * 3, open(os.path.join(ROOT, 'skills', 'blender-nature', 'scripts', 'land.py'), encoding='utf-8').read(), re.S); expect(example, 'no example at the top of land.py')
    reset(); es = {}; exec('\n'.join(line[4:] for line in example[1].splitlines()), es); eg = es['g']; at = np.array(es['t'].wood.location)[:2]; expect(attr(eg, 'soil')[np.linalg.norm(places(eg)[:, :2] - at, axis=1) < 1.2].max() < .5, f'the oak of the example in land.py stands on the path, at {at}')
    expect(any(o.name.startswith('verge') for o in bpy.context.scene.objects) and 'furrow' in es['t'].wood.data.attributes, 'the example in land.py has no verge or no modelled trunk'); reset()
    reset(); floor = bpy.data.meshes.new('floor'); floor.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)]); ns = {'ground': bpy.data.objects.new('floor', floor)}; bpy.context.scene.collection.objects.link(ns['ground'])      # the one name the first block takes from the reader
    for n, code in enumerate(blocks):
        if n: reset()                                                                                  # each block shows a scene of its own; the names of the blocks before it stay imported
        exec(code, ns)
    expect(len(blocks) >= 2, f'{len(blocks)} blocks found'); g = ns['g']; P = places(g); trunk = np.array(ns['t'].wood.location)[:2]
    expect(attr(g, 'soil')[np.linalg.norm(P[:, :2] - trunk, axis=1) < 1.2].max() < .5, f'the oak of the recipe stands on the path, at {trunk}')


@case('no rock folds over itself: closed, no triangle faces against its face, and next to none cross, from little wear to much; no rock hovers on a spike')
def _():
    import bmesh
    from mathutils.bvhtree import BVHTree
    def measure(o):
        bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); tris = bm.calc_loop_triangles(); area = back = 0
        for t in tris:
            a, b, c = (x.vert.co for x in t); n = (b - a).cross(c - a); area += n.length; back += n.length if n.dot(t[0].face.normal) < -1e-9 else 0
        F = [[x.vert.index for x in t] for t in tris]; tree = BVHTree.FromPolygons([v.co.copy() for v in bm.verts], F, all_triangles=True, epsilon=0.0); cross = sum(1 for i, j in tree.overlap(tree) if i < j and not set(F[i]) & set(F[j]))
        opened = sum(not e.is_manifold for e in bm.edges); under = min((f.calc_center_median().z for f in bm.faces if f.normal.z < -.99), default=0) - min(v.co.z for v in bm.verts); bm.free()
        return back / area, cross, opened, under
    for what, make in (('rock', lambda soft, s: land.rock((1.6, 1.2, .9), feet=0, soft=soft, seed=s, tufts=False)), ('boulder', lambda soft, s: land.boulder((1.6, 1.2, .9), soft=soft, seed=s, tufts=False))):
        for soft in (.25, 1):
            W = []
            for s in range(1, 13): o = make(soft, s); W.append(measure(o)); bpy.data.objects.remove(o)
            back, cross, opened, under = (max(w[i] for w in W) for i in range(4))
            expect(opened == 0 and back < .001 and sum(w[1] for w in W) <= 20 and under < .005, f'{what} at soft={soft}: {opened} open edges, {back:.4f} of the skin backward, {sum(w[1] for w in W)} crossing pairs, underside {under * 100:.1f} cm up')


@case('a hard sun, pebbles on the surface under them, foliage with a dark inside, darker folds and nothing hidden inside a ball')
def _():
    reset(); s = land.sun(); expect(s.data.angle == 0, f'the sun of a drawn picture is hard: its angle is {s.data.angle}')
    g = land.ground((16, 16), path=[(-8, 0), (8, 0)], relief=1.6, cell=.4); o = land.pebbles(g, 60, size=(.08, .12))
    off = [float(q[:, 2].min() - land.height(g, np.array([q[:, 0].mean()]), np.array([q[:, 1].mean()]))[0]) for q in islands(o, 0) if abs(q[:, 0].mean()) < 7.8]
    expect(max(abs(x) for x in off) < .03, f'a pebble stands {max(off, key=abs) * 100:.1f} cm off the ground under it')
    t = tree.grow('oak', detail=.1, seed=3); o = drawn.foliage(t, land.painted('leaf'), cards=600, leaves=8, seed=2, twigs=False, full=False); op, leaf = attr(o, 'open'), attr(o, 'tint') > 0
    expect((~leaf).sum() > 500 and np.allclose(op[~leaf], -.5), 'there is no dark inside behind the leaves'); between(float(op[leaf].mean()), .2, .44, 'mean of open over the leaves, which the folds between balls lower')
    between(t.facts['leaves'] / (600 * 8), .3, .75, 'share of the clusters that are not hidden inside another ball')


@case('the later paint of rock and leaf is all there: cracks, a darker foot, pale strokes, a tone to a cluster, dark turf under the verge', needs='eevee', slow=True)
def _():
    sc = reset(); sc.world.color = (1, 1, 1); land.sun((0, 0, 1))
    def card(material, x, z=0.0, half=1.9, **values):
        me = bpy.data.meshes.new('card'); me.from_pydata([(x - half, -half, z), (x + half, -half, z), (x + half, half, z), (x - half, half, z)], [], [(0, 1, 2, 3)])
        for k, v in values.items(): land._value(me, k, [v] * 4)
        me.materials.append(material); o = bpy.data.objects.new('card', me); sc.collection.objects.link(o); return o
    shot = lambda: _top(sc, 'land_features.png', 8, 320); mid = lambda a, x: a[100:220, int(160 + x * 40) - 60:int(160 + x * 40) + 60].reshape(-1, 3)
    rock = land.painted('rock'); card(rock, -2, z=.6, tone=1, moss=0); card(rock, 2, z=0, tone=1, moss=0); one = shot()
    expect(mid(one, -2).mean() > mid(one, 2).mean() + .02, 'the stone is no darker at its foot')
    for what, colour in (('cracks', '#463d37'), ('pale strokes', '#e2d9c2')):
        want = np.array(land.lin(colour)[:3]); mix = [x for x in rock.node_tree.nodes if x.bl_idname == 'ShaderNodeMix' and len(x.inputs) > 7 and np.allclose(x.inputs[7].default_value[:3], want, atol=2e-3)]
        expect(len(mix) == 1 and mix[0].inputs[0].is_linked, f'{what} are not in the paint'); source = mix[0].inputs[0].links[0].from_socket; rock.node_tree.links.remove(mix[0].inputs[0].links[0]); mix[0].inputs[0].default_value = 0
        without = shot(); rock.node_tree.links.new(source, mix[0].inputs[0]); changed = int((np.abs(one - without).sum(2) > .03).sum()); expect(changed > 40, f'{what}: {changed} pixels differ without them')
    for o in [o for o in sc.objects if o.type == 'MESH']: bpy.data.objects.remove(o)
    leaf = land.painted('leaf'); card(leaf, -2, open=-.3, tint=0); card(leaf, 2, open=-.3, tint=1); two = shot()      # low on its ball, where the light top colour does not cover the two tints
    expect(np.abs(mid(two, -2).mean(0) - mid(two, 2).mean(0)).sum() > .04, 'every cluster of leaves has one tint')
    for o in [o for o in sc.objects if o.type == 'MESH']: bpy.data.objects.remove(o)
    turf = land.painted('turf'); card(turf, -2, soil=0, damp=0); card(turf, 2, soil=.44, damp=0); three = shot()
    expect(mid(three, -2)[:, 1].mean() > mid(three, 2)[:, 1].mean() + .03, 'the turf under the verge is no darker than the field')


@case('no moss hangs in the air: not a blade or cushion on a rock, not a cushion on a boulder')
def _():
    from mathutils.bvhtree import BVHTree
    for size, seeds in (((1.6, 1.2, .9), (0, 1)), ((8, 6, 4), (4, 5, 8))):      # on these large ones a patch runs past the edge of its face
        for seed in seeds:
            reset(); o = land.boulder(size, seed=seed, moss=.8); rock = BVHTree.FromPolygons([v.co.copy() for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]); moss = o.children[0]
            def gap(p): hit = rock.find_nearest(p); return hit[3] if (p - hit[0]).dot(hit[1]) > 0 else -hit[3]      # how far off the rock, less than nothing inside it
            worst = max(min(gap(moss.data.vertices[i].co) for i in {i for p in q for i in p.vertices}) for q in [[moss.data.polygons[j] for j in part] for part in _pieces(moss.data, 0)])
            expect(worst < .01, f'{size}, seed {seed}: a cushion of moss hangs {worst * 100:.0f} cm over the rock')
    for seed in range(4):
        reset(); o = land.rock(seed=seed, moss=.9, feet=0); rock = BVHTree.FromPolygons([v.co.copy() for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]); moss = o.children[0]
        def gap(p): hit = rock.find_nearest(p); return hit[3] if (p - hit[0]).dot(hit[1]) > 0 else -hit[3]
        worst = max(min(gap(moss.data.vertices[i].co) for i in {i for j in q for i in moss.data.polygons[j].vertices}) for m in (0, 1) for q in _pieces(moss.data, m))
        expect(worst < .05, f'seed {seed}: a piece of the moss on a rock hangs {worst * 100:.0f} cm over it')


def _pieces(me, material):
    """The connected pieces of one material, each as the numbers of its faces."""
    of = {}
    for p in me.polygons:
        if p.material_index == material:
            for i in p.vertices: of.setdefault(i, []).append(p.index)
    seen, out = set(), []
    for start in (j for faces in of.values() for j in faces):
        if start in seen: continue
        seen.add(start); part = [start]
        for j in part:
            for i in me.polygons[j].vertices:
                for other in of[i]:
                    if other not in seen: seen.add(other); part.append(other)
        out.append(part)
    return out


@case('a verge keeps the size of its tufts and lies on a ground that was scaled, turned and moved just before; odd input is refused')
def _():
    g = land.ground((20, 20), path=[(-10, 0), (10, 0)], relief=.6); g.scale = (3, 3, 2); g.rotation_euler[2] = math.radians(90); g.location = (0, 0, 5)
    v = land.verge(g, per_m2=20, height=.2, seed=2); bpy.context.view_layer.update(); W = np.array(v.matrix_world); Q = np.array([p.co[:] for p in v.data.vertices]) @ W[:3, :3].T + W[:3, 3]
    src = [o for o in v.modifiers['place'].node_group and bpy.data.collections[f'{v.name} parts'].objects]; tall = max(max(p.co.z for p in o.data.vertices) for o in src) * max(attr(v, 'size')) * max(v.matrix_world.to_scale())
    between(float(tall), .1, .35, 'how tall the tallest tuft of the verge is on a ground scaled by 3'); between(float(np.ptp(Q[:, 1])), 45, 61, 'how far the verge runs along the turned path')
    d = Q[:, 2] - land.height(g, Q[:, 0], Q[:, 1], missing=Q[:, 2]); expect(np.abs(d).max() < .08, f'a tuft is {np.abs(d).max():.2f} m off the ground')
    raises(lambda: land.verge(g, per_m2=float('nan')), 'a number'); raises(lambda: land.verge(g, per_m2=6000), 'limit'); raises(lambda: land.verge(g, seed=1.5), 'whole number'); raises(lambda: land.rock(soft=-1), 'from 0 to 5')


@case('a rock throws a clean shadow on the painted ground, bluer and darker than the light', needs='eevee', slow=True)
def _():
    sc = reset(); sc.world.color = (1, 1, 1); land.sun((-.7, 0, .7)); land.ground((8, 8), relief=0); land.rock((1.2, 1.2, 1.0), moss=0, feet=0, soft=0)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); cam.data.type = 'ORTHO'; cam.data.ortho_scale = 6; cam.location = (0, 0, 10); sc.camera = cam
    sc.render.engine = 'BLENDER_EEVEE'; sc.render.resolution_x = sc.render.resolution_y = 96; sc.view_settings.view_transform = 'Standard'; sc.render.filepath = out('land_shadow.png'); bpy.ops.render.render(write_still=True)
    a = pixels(sc.render.filepath); px = lambda a, x, y: a[int(48 - y * 16), int(48 + x * 16), :3]; dark = px(a, 1.0, 0)
    bpy.data.objects.remove(bpy.data.objects['rock']); sc.render.filepath = out('land_open.png'); bpy.ops.render.render(write_still=True); lit = px(pixels(sc.render.filepath), 1.0, 0)      # the same place without the rock: the same paint, in the sun
    expect(dark.sum() < .75 * lit.sum(), f'no shadow beside the rock: {dark} against {lit}'); expect(dark[2] / dark[1] > 1.3 * lit[2] / lit[1], 'the shadow is not bluer than the light')
    row = a[48, 56:90, 1]; steps = np.abs(np.diff(row)); between(int((steps > .02).sum()), 1, 6, 'pixels on which the shadow ends')




@case('a cushion of moss on a boulder is wider than it is high, on a large boulder as on a small one')
def _():
    def shape(size, seed):
        b = land.boulder(size, seed=seed, moss=.5); kids = [c for c in b.children if c.get('land') == 'moss']; out = []
        for q in islands(kids[0], 0):
            _, _, axes = np.linalg.svd(q - q.mean(0), full_matrices=False); e = np.sort(np.ptp((q - q.mean(0)) @ axes.T, axis=0)); out.append((e[2] / e[1], e[0] / e[1]))
        bpy.data.objects.remove(b); return np.array(out)
    for size in ((8, 6, 4), (2.6, 1.9, 1.2)):
        got = np.concatenate([shape(size, seed) for seed in (1, 4, 7)]); long_, flat = np.median(got[:, 0]), np.median(got[:, 1]); expect(long_ < 1.45 and flat < .95 and got[:, 0].max() < 2, f'{size}: a cushion is a cone, {long_:.2f} times as long as it is wide (most {got[:, 0].max():.1f}), {flat:.2f} as thick')


@case('moss on a rock lies on its faces as its share of the stone asks, as large as the stone under it, and hangs over no edge')
def _():
    from mathutils.bvhtree import BVHTree
    on_feet, on_main, hang, lit = [], [], [], []
    for seed in range(12):
        r = land.rock((1.6, 1.2, .9), seed=seed, moss=.5); kid = [c for c in r.children if c.get('land') == 'moss']; expect(kid, f'seed {seed}: no moss object'); m = kid[0]; me = r.data
        stones = islands(r, 0); main = max(range(len(stones)), key=lambda i: np.ptp(stones[i], axis=0).prod()); owner = {tuple(q): i for i, st in enumerate(stones) for q in st}; tree_ = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        for q in islands(m, 1):
            mid = q.mean(0); near_ = tree_.find_nearest(mid.tolist()); which = owner[tuple(np.array(me.vertices[me.polygons[near_[2]].vertices[0]].co[:]))]; wide = np.ptp(q[:, :2], axis=0).max(); (on_main if which == main else on_feet).append(wide)
            under = [tree_.ray_cast((v[0], v[1], v[2] + .5), (0, 0, -1))[0] for v in q]; hang.append(np.mean([h is None or v[2] - h.z > .22 * wide for v, h in zip(q, under)]))      # points over nothing: past the edge of the face
        cn = m.data.corner_normals; mine = [p for p in m.data.polygons if p.material_index == 1]
        for part in _pieces(m.data, 1):
            loops = [i for j in part for i in m.data.polygons[j].loop_indices]; at = np.array([m.data.vertices[m.data.loops[i].vertex_index].co[:] for i in loops]); lit.append(float(np.mean(np.sum(unit(at - at.mean(0)) * np.array([cn[i].vector[:] for i in loops]), axis=1))))
        bpy.data.objects.remove(r)
    expect(len(on_main) > 60, f'{len(on_main)} cushions on 12 rocks'); share = len(on_feet) / (len(on_feet) + len(on_main)); expect(share < .43, f'{share:.2f} of the cushions are on the small stones at the foot, which have under a third of the top')
    expect(max(hang) < .08, f'a cushion sticks out past its face: {max(hang):.2f} of its points are over nothing'); expect(np.mean(on_feet) < .85 * np.mean(on_main), f'the cushions of the small stones are as large as those of the rock: {np.mean(on_feet):.2f} and {np.mean(on_main):.2f} m'); expect(np.mean(lit) > .25, f'the cushions are lit from the wrong side: their normals point {np.mean(lit):.2f} outward')


@case('a boulder on a ground shows no air under any corner of its base; turn, detail, chisel, cuts, moss and its lower blocks do what they say')
def _():
    from mathutils.bvhtree import BVHTree
    g = land.ground((20, 20), relief=1.2)
    for seed in range(8):
        x, y = (seed % 4) * 4 - 6, (seed // 4) * 5 - 2; b = land.boulder((2.4, 1.8, 1.2), seed=seed, at=(x, y, 9), turn=seed * 37, on=g, tufts=False); bpy.context.view_layer.update(); W = np.array([b.matrix_world @ v.co for v in b.data.vertices]); base = W[places(b)[:, 2] < 1e-3]
        air = base[:, 2] - land.height(g, base[:, 0], base[:, 1]); expect(air.max() <= 0, f'seed {seed}: {air.max():.3f} m of air under the base'); bpy.data.objects.remove(b)
    b = land.boulder((3, 1, 1), turn=90, tufts=False); bpy.context.view_layer.update(); W = np.array([b.matrix_world @ v.co for v in b.data.vertices]); near(float(np.ptp(W[:, 1])), 3.0, .02, 'how far a boulder turned by 90 degrees reaches along Y'); reset()
    def faces(**kw): got = [len(land.boulder(seed=s, tufts=False, **kw).data.polygons) for s in range(4)]; return float(np.mean(got))
    coarse, fine = faces(detail=.5, cuts=0, chisel=0), faces(detail=2, cuts=0, chisel=0); expect(fine > 2 * coarse, f'detail=2 has {fine:.0f} faces, detail=.5 has {coarse:.0f}')
    def broken(chisel): return float(np.mean([len(set(np.round(attr(land.boulder(seed=s, cuts=4, chisel=chisel, tufts=False), 'tone'), 3))) for s in range(4)]))
    plain, chipped = broken(0), broken(1); expect(chipped > plain * 2, f'chisel breaks nothing off: {plain:.0f} and {chipped:.0f} tones of facet')
    def flat(cuts): out = [sum(p.area for p, w in zip(m.polygons, attr(o, 'tone')) if abs(w - .6) > 1e-6) / sum(p.area for p in m.polygons) for o in (land.boulder(seed=s, cuts=cuts, chisel=0, tufts=False) for s in range(4)) for m in (o.data,)]; return float(np.mean(out))
    none, many = flat(0), flat(11); expect(many > none + .15, f'the cuts leave no facets: {none:.2f} of the skin without cuts, {many:.2f} with eleven')
    def high():
        out = []
        for s in range(6):
            o = land.boulder((3, 2.4, 1.5), seed=s, tufts=False, lean=0); me = o.data; tr = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
            hits = [tr.ray_cast((x, y, 9), (0, 0, -1))[0] for x in np.linspace(-1.5, 1.5, 31) for y in np.linspace(-1.2, 1.2, 25)]; z = np.array([h.z for h in hits if h is not None]); out.append((z > .8 * 1.5).mean())
        return float(np.mean(out))
    between(high(), .05, .45, 'share of the footprint of a boulder that is near its full height')
    def moss(m):
        got = 0
        for s in range(4):
            o = land.boulder(seed=s, moss=m); got += sum(len(c.data.polygons) for c in o.children); grass = sum(p.material_index == 1 for c in o.children for p in c.data.polygons)
        return got, grass
    (little, _), (much, grass) = moss(.15), moss(1.0); expect(much > 1.5 * little, f'moss=1 has {much} faces of moss, moss=.15 has {little}'); expect(grass > 20, f'{grass} faces of grass in the moss of a boulder')


@case('each setting of a modelled trunk changes what it names')
def _():
    def made(**kw):
        t = tree.grow('oak', detail=.1, seed=3); B = places(t.wood); w = drawn.trunk(t, **kw); return w, places(w), B
    def foot(**kw):                                          # how far the foot reaches, around it
        w, P, _ = made(**kw); ax = attr(w, 'axis', np.int32); stem = ax[attr(w, 'radius').argmax()]; low = P[(ax == stem) & (P[:, 2] > 0) & (P[:, 2] < .2)]; low = low[:, :2] - P[(ax == stem) & (P[:, 2] > .8) & (P[:, 2] < 1.1)][:, :2].mean(0); r = np.hypot(*low.T); a = np.arctan2(low[:, 1], low[:, 0]); bins = np.array([r[(a >= q) & (a < q + np.pi / 12)].max() for q in np.arange(-np.pi, np.pi - .01, np.pi / 12) if ((a >= q) & (a < q + np.pi / 12)).any()]); return float(r.max()), bins
    narrow, wide = foot(flare=0, depth=0)[0], foot(flare=1.2, depth=0)[0]; expect(wide > 1.2 * narrow, f'flare does not spread the foot: {narrow:.2f} and {wide:.2f} m')
    round_, ridged = foot(roots=0, flare=1.0, depth=0)[1], foot(roots=5, flare=1.0, depth=0)[1]
    def ridges(got, k): q = got / round_; return float(np.abs(np.fft.rfft(q - q.mean()))[k] / len(q) / q.mean())
    three = foot(roots=3, flare=1.0, depth=0)[1]; expect(ridges(ridged, 5) > .02, f'five roots make no five ridges: {ridges(ridged, 5):.3f}'); expect(ridges(three, 3) > 1.5 * ridges(ridged, 3) and ridges(three, 3) > .02, f'three roots make no three ridges: {ridges(three, 3):.3f}, five give {ridges(ridged, 3):.3f}')
    def bark(**kw):
        w, P, B = made(roots=0, flare=0, **kw); return w, P, attr(w, 'furrow'), attr(w, 'barked')
    def turns(**kw):                                         # how often the skin goes from plate to furrow round the trunk
        w, P, fur, barked = bark(**kw); rad = attr(w, 'radius'); g = np.array([d.vector[:] for d in w.data.attributes['grain'].data]); ring = (barked > .99) & (P[:, 2] > 1.4) & (P[:, 2] < 1.6) & (rad > .8 * rad[(P[:, 2] > 1.4) & (P[:, 2] < 1.6)].max()); a = np.arctan2(g[ring, 1], g[ring, 0]); f = (fur[ring] > .5)[np.argsort(a)]; return int((f != np.roll(f, 1)).sum())
    few, many = turns(plates=5), turns(plates=40); expect(many > 2 * few, f'40 plates give {many} changes round the trunk, 5 give {few}')
    flat, cut = bark(depth=.4)[1], bark(depth=1.5)[1]; expect(np.abs(flat - cut).max() > .01, 'depth cuts nothing'); a, b = bark(seed=1)[2], bark(seed=2)[2]; expect(np.abs(a - b).mean() > .05, 'two seeds give one bark')


@case('a drawn crown is darker inward and its leaves point out; the numbers of the documents are those of the code; odd settings are refused in words')
def _():
    def grown(**kw): t = tree.grow('oak', detail=.1, seed=3); return drawn.foliage(t, land.painted('leaf'), cards=600, leaves=10, seed=2, twigs=False, **kw)
    one, three = grown(full=False), grown(full=True); dim = lambda o: float(attr(o, 'open')[attr(o, 'tint') > 0].mean()); expect(dim(three) < dim(one) - .08, f'the inner layers are as light as the outer one: {dim(one):.2f} and {dim(three):.2f}')
    P = places(one); mid = P[attr(one, 'tint') > 0].mean(0); me = one.data; tint = attr(one, 'tint'); out = []
    for q in islands(one, 0):
        if len(q) == 12: d = q[-2] - q[1]; out.append(float(d @ (q[1] - mid) / (np.linalg.norm(d) * np.linalg.norm(q[1] - mid))))      # a leaf of four rows of three: foot and tip are the middle of the first and the last
    expect(len(out) > 1000 and np.mean(out) > 0, f'{len(out)} leaves point {np.mean(out):.2f} outward: into the crown')
    t = tree.grow('oak'); far = drawn.foliage(t, land.painted('leaf'), twigs=False, full=False); said = re.search(r'`twigs=False, full=False` is about ([\d,]+), for', open(os.path.join(ROOT, 'skills', 'blender-nature', 'SKILL.md'), encoding='utf-8').read()); expect(said, 'SKILL.md gives no number for a distant crown'); near(len(far.data.polygons) / int(said[1].replace(',', '')), 1, .1, 'faces of a distant crown, to what SKILL.md says')
    code = open(os.path.join(ROOT, 'skills', 'blender-nature', 'scripts', 'land.py'), encoding='utf-8').read(); page = open(os.path.join(ROOT, 'skills', 'blender-nature', 'references', 'drawn-meadow.md'), encoding='utf-8').read()
    outer = round(math.degrees(float(re.search(r'calc_face_angle\(0\) > (\.\d+) and any\(g\[layers', code)[1]))); inner = re.search(r'\(False, 1, \.\d+, 1, (\d+)\)', code)[1]; expect(f'more than {outer} degrees' in page and f'more than {inner} degrees' in page, f'drawn-meadow.md does not give {outer} and {inner} degrees')
    u = tree.grow('oak', detail=.1); empty = len(bpy.data.meshes)
    for f, word in ((lambda: land.boulder(soft=20), 'from 0 to 5'), (lambda: land.rock(soft=20), 'from 0 to 5'), (lambda: drawn.trunk(u, depth=100), 'at most 3'), (lambda: drawn.foliage(u, land.painted('leaf'), seed='a'), 'whole number'), (lambda: drawn.foliage(u, land.painted('leaf'), seed=1.5), 'whole number'),
                    (lambda: land.boulder(material='x'), 'not a material'), (lambda: land.rock(material='x'), 'not a material'), (lambda: land.ground((4, 4), material='x'), 'not a material'), (lambda: land.tuft(material='x'), 'not a material')):
        raises(f, word)
    expect(len(bpy.data.meshes) <= empty + 1, f'a refused call left {len(bpy.data.meshes) - empty} meshes'); drawn.foliage(u, land.painted('leaf'), cards=20, leaves=3, size=np.float32(.5), seed=np.int64(2))


def _stone_card(sc, x, y, normal, across=0.0, worn=1, weather=None, half=.9):
    """A square of stone at (x, y), 1.8 m wide, its face turned to `normal`; across: the values at its two long edges, or one for all of it."""
    from mathutils import Vector
    q = Vector((0, 0, 1)).rotation_difference(Vector(normal).normalized()); corners = [(-half, -half), (half, -half), (half, half), (-half, half)]
    me = bpy.data.meshes.new('stone card'); me.from_pydata([q @ Vector((a, b, 0)) for a, b in corners], [], [(0, 1, 2, 3)])
    for k, v in (('tone', .5), ('moss', 0), ('worn', worn), ('seam', 0)): land._value(me, k, [v] * 4)
    ends = across if isinstance(across, tuple) else (across, across)
    me.attributes.new('across', 'FLOAT', 'CORNER').data.foreach_set('value', np.array([ends[0], ends[0], ends[1], ends[1]], np.float32))
    me.materials.append(land.painted('rock', weather=weather)); o = bpy.data.objects.new('stone card', me); sc.collection.objects.link(o); o.location = (x, y, 0); return o


PLAIN = {'patches': 0, 'tear': 0, 'blots': 0, 'lichen': 0}
HARD_EDGES = .25     # a patch has soft edges in places: measured .16, and .35 with hard edges only


@case('the worn line of a drawn stone is wide here and thin there, is rubbed out in places, and is faint or gone where the stone is in shade', needs='eevee', slow=True)
def _():
    def lines(sun, normal, *weathers):                      # each card with its line, less the same card without one; all in one picture
        got = _cards(sun, [{'normal': normal, 'worn': worn, 'across': (-20, 20), 'weather': dict(PLAIN, **weather)} for weather in weathers for worn in (1, 0)])
        return [np.maximum(a - b, 0) * 3 for a, b in zip(got[::2], got[1::2])]
    even, odd, unbroken = [a > .04 for a in lines((0, 0, 1), (0, 0, 1), {'line_vary': 0, 'line_break': 0}, {}, {'line_break': 0})]
    cols = lambda a: a.sum(0)[a.shape[0] // 12: -a.shape[0] // 12].astype(float)
    w0, w1 = cols(even), cols(odd); expect(w0.mean() > 6, f'no line on a lit stone: {w0.mean():.0f} pixels wide')
    expect(w0.std() / w0.mean() < .08, f'line_vary=0 and line_break=0 still give an uneven line: {w0.std() / w0.mean():.2f}'); expect(w1.std() / max(w1.mean(), 1) > .35, f'the line is of one width all along: {w1.std() / max(w1.mean(), 1):.2f}')
    w2 = cols(unbroken); metric('drawn stone: how unevenly wide the worn line is, unbroken', w2.std() / w2.mean()); expect(w2.std() / w2.mean() > .2 and w2.mean() < .85 * w0.mean(), f'line_vary does nothing: {w2.std() / w2.mean():.2f} uneven and {w2.mean():.0f} pixels against {w0.mean():.0f}')
    gone = float((w1 < .15 * w0.mean()).mean()); between(gone, .05, .6, 'share of the line that is rubbed out')
    lit = lines((.6, 0, .8), (.3, 0, 1), {'line_break': 0})[0].mean(); shade, kept = [a.mean() for a in lines((1, 0, .12), (-.5, 0, 1), {'line_break': 0}, {'line_break': 0, 'line_shade': 1})]
    metric('drawn stone: the worn line in shade against in sun', shade / lit); expect(shade < .35 * lit, f'the line is as strong in shade as in sun: {shade:.3f} and {lit:.3f}'); expect(kept > 1.8 * shade, f'line_shade does nothing: {kept:.3f} and {shade:.3f}')


def _cards(sun, specs, below=False):
    """Several squares of stone in one picture, so that the paint is prepared once: specs are dicts of normal, worn, across, weather and
    attributes of the face ('hub', 'wash', 'grain_k'). -> one brightness picture to a card, its rim cut off."""
    sc = reset(); sc.world.color = (1, 1, 1); land.sun(sun); n = len(specs)
    for i, spec in enumerate(specs):
        o = _stone_card(sc, (i - (n - 1) / 2) * 2.0, 0, spec.get('normal', (0, 0, -1 if below else 1)), spec.get('across', 0.0), spec.get('worn', 0), spec.get('weather', PLAIN))
        for key in ('hub', 'wash', 'grain_k', 'lot'): land._value(o.data, key, [spec.get(key, 0.0)], 'FACE')
        o.data.attributes.new('mid', 'FLOAT_VECTOR', 'FACE')
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); cam.data.type = 'ORTHO'; cam.data.ortho_scale = 2.0 * n
    cam.location = (0, 0, -10 if below else 10); cam.rotation_euler = (3.14159265 if below else 0, 0, 0); sc.camera = cam
    sc.render.engine = 'BLENDER_EEVEE'; sc.render.resolution_x, sc.render.resolution_y = 240 * n, 240; sc.eevee.taa_render_samples = 16; sc.view_settings.view_transform = 'Standard'; sc.render.filepath = out('stone_cards.png'); bpy.ops.render.render(write_still=True)
    a = pixels(sc.render.filepath)[:, :, :3] @ (.2126, .7152, .0722)
    return [a[20:-20, i * 240 + 20: (i + 1) * 240 - 20] for i in range(n)]


@case('the weather of a drawn stone, each on its own: patches soft here and hard there, blots elsewhere on every seed, lichen, and tear that breaks the edge of its shade', needs='eevee', slow=True)
def _():
    w = lambda **kw: dict(PLAIN, **kw)
    plain, patched, blot, other, lichen = _cards((0, 0, 1), [{}, {'weather': w(patches=1)}, {'weather': w(blots=1), 'wash': .1}, {'weather': w(blots=1), 'wash': .6}, {'weather': w(lichen=1)}])
    for name, shot, least in (('patches', patched, .05), ('blots', blot, .05), ('lichen', lichen, .004)):
        changed = float((np.abs(shot - plain) > .012).mean()); expect(changed > least, f'{name}=1 changes {changed:.4f} of the paint')
    expect(float(np.abs(blot - other).mean()) > .004, 'the blots are in the same place on every stone')
    d = np.abs(patched - plain); strong = float(np.percentile(d, 98)); slope = np.hypot(*np.gradient(d)); hard = float((slope > .3 * strong).sum() / max((slope > .1 * strong).sum(), 1))
    metric('drawn stone: hard steps among the steps at the edges of patches', hard); expect(hard < HARD_EDGES, f'every patch has a hard edge: {hard:.2f} of its steps are sharp')
    still, torn = _cards((1, 0, .02), [{}, {'weather': w(tear=1)}])
    bright = lambda a: float((a > np.median(still) + .08).mean()); expect(bright(still) < .02 < bright(torn), f'tear=1 carries no light over the edge of the shade: {bright(still):.3f} and {bright(torn):.3f} of the face')
    bare, under, lined, unlined = _cards((0, 0, 1), [{}, {'weather': w(lichen=1)}, {'worn': 1, 'weather': w(line_break=0)}, {'weather': w(line_break=0)}], below=True)
    seen = lambda x, y: float((np.abs(x - y) > .012).mean())      # the noise of a picture is under a hundredth
    expect(seen(under, bare) < .001, f'lichen grows on the underside of a stone: {seen(under, bare):.3f} of it'); expect(seen(lined, unlined) < .005, f'the worn line is drawn where the stone looks down: {seen(lined, unlined):.3f} of it')
    raises(lambda: land.painted('rock', weather={'blots': 2}), 'from 0 to 1')


@case('weather that is not known is refused, and other weather is another paint')
def _():
    reset(); raises(lambda: land.painted('rock', weather={'moss': 1}), 'any of'); raises(lambda: land.painted('turf', weather={'tear': 1}), "for 'rock'")
    expect(land.painted('rock', weather={'lichen': .9}) != land.painted('rock'), 'other weather gave the same material')


@case('the paint of a drawn stone keeps to its planes: a patch takes under a third of the step between two tones and ends with its plane, lichen leaves the middle of the broadest plane, and a large rock has finer marks', needs='eevee', slow=True)
def _():
    w = lambda **kw: dict(PLAIN, **kw); usual = w(patches=land.WEATHER['patches']); sun = (.6, 0, .8)
    lit, half, patched = _cards(sun, [{}, {'normal': (-.7, 0, .7)}, {'weather': usual}]); step = float(np.median(lit) - np.median(half)); expect(step > .03, f'no step between two tones: {step:.3f}')
    deep = float(np.percentile(np.abs(patched - lit), 98)); metric('drawn stone: a patch as a share of the step between two tones', deep / step); between(deep / step, .04, .34, 'a patch, as a share of the step between two tones')
    full = {'weather': w(patches=1)}      # two facets in one place
    a, b, c = _cards((0, 0, 1), [{'lot': .2}, dict(full, lot=.2), dict(full, lot=.7)])
    alike = float(np.corrcoef((b - a).ravel(), (c - a).ravel())[0, 1]); expect(alike < .5, f'a patch runs on from one plane into the next: {alike:.2f} alike')
    paint = land.painted('rock').node_tree.nodes      # every pattern on the stone follows its size (grain_k); the wash is laid over the whole stone, and the rest is moss
    def behind(node, seen):
        for socket in node.inputs:
            for link in socket.links:
                if link.from_node not in seen: seen.append(link.from_node); behind(link.from_node, seen)
        return seen
    own = sorted(round(x.inputs['Scale'].default_value, 1) for x in paint if x.type in ('TEX_NOISE', 'TEX_VORONOI') and not any(y.type == 'ATTRIBUTE' and y.attribute_name == 'grain_k' for y in behind(x, [])))
    expect(own == [1.0, 1.0, 2.1, 2.4, 55.0], f'patterns that do not follow the size of the stone, by their scales: {own}')
    grazed, torn, flat = _cards((1, 0, .02), [{}, {'weather': w(tear=land.WEATHER['tear'])}, {'weather': w(tear=1), 'lot': .4}])
    level = np.median(grazed) + .08; part = float((torn > level).mean()); between(part, .002, .4, 'share of a round face that the usual tear carries over the edge of the shade')
    expect(float((np.abs(flat - grazed) > .03).mean()) < .001, f'tear punches holes into a flat face: {(np.abs(flat - grazed) > .03).mean():.3f} of it')
    bare, spread, kept = _cards((0, 0, 1), [{}, {'weather': w(lichen=1)}, {'weather': w(lichen=1), 'hub': .9}]); spread, kept = np.abs(spread - bare) > .01, np.abs(kept - bare) > .01
    middle = lambda x: float(x[50:-50, 50:-50].mean()); expect(middle(spread) > .01 and middle(kept) < .2 * middle(spread), f'lichen in the middle of the broadest plane: {middle(kept):.3f} of it, {middle(spread):.3f} of any other')
    expect(kept.mean() > .004, 'no lichen is left by the edges of the broadest plane'); expect(land.WEATHER['blots'] == 0, 'blots are drawn unasked')
    expect(land.WEATHER['lichen'] > 0, 'no lichen is drawn unasked')
    o = land.boulder((2.6, 1.9, 1.2), seed=3, tufts=False); hubs, area = attr(o, 'hub'), np.array([p.area for p in o.data.polygons]); flat = attr(o, 'lot') > 0; bare = float(area[flat & (hubs > 0)].sum() / area[flat].sum()); between(bare, .05, .7, 'share of the flat faces whose middle lichen leaves'); expect(hubs[(area * [p.normal.z > -.9 for p in o.data.polygons]).argmax()] > .2 and (hubs == 0).sum() > .7 * len(hubs), f'the broadest plane of a boulder is not marked: {int((hubs > 0).sum())} faces of {len(hubs)}')


@case('one seed gives one boulder under any sun and turned any way, and lean_to says which way it leans')
def _():
    def made(sun, **kw):
        reset(); land.sun(sun); o = land.boulder(tufts=False, **kw); tone = attr(o, 'tone')
        return np.array(sorted((*np.round(p.center, 4), round(float(tone[p.index]), 4)) for p in o.data.polygons))
    for seed in (4, 11, 17):
        a = made((-.6, -.4, .7), seed=seed); b = made((.6, .4, .7), seed=seed, turn=90)
        expect(a.shape == b.shape and np.abs(a - b).max() < 2e-4, f'seed {seed}: another sun and turn= give another stone')
    def high(**kw):
        reset(); o = land.boulder((2.2, 1.6, 2.2), seed=3, blocks=1, flakes=0, moss=0, tufts=False, **kw); bpy.context.view_layer.update()
        P = places(o) @ np.array(o.matrix_world.to_3x3()).T; top = P[P[:, 2] > 1.4]; return top[:, :2].mean(0) - P[P[:, 2] < .6][:, :2].mean(0)
    for turn in (0, 130):
        level = high(turn=turn, lean=0)
        for way in ((1, 0), (0, -1)):
            moved = high(turn=turn, lean=12, lean_to=way) - level; expect(float(moved @ way) > max(.1, 1.5 * abs(float(moved @ (-way[1], way[0])))), f'turn={turn}, lean_to={way}: the top went {np.round(moved, 2)}')
    raises(lambda: land.boulder(lean_to=(0, 0)), 'a direction')
    def tones(lean): reset(); o = land.boulder(seed=11, tufts=False, lean=lean); t, lot = attr(o, 'tone'), attr(o, 'lot'); return {round(float(a), 4): float(b) for a, b in zip(lot, t) if a > 0}      # by the number of each facet
    level, leant = tones(0), tones(9); kept = sum(k in level and abs(level[k] - v) < .065 for k, v in leant.items()) / len(leant)
    expect(kept > .8, f'the lean deals out new tones: {kept:.0%} of the facets keep theirs')


@case('a boulder in the sun keeps its three tones, the dark one at its foot, and as much moss on its top as ever', needs='eevee', slow=True)
def _():
    from mathutils import Vector
    sc = reset(); sc.world.color = (.35, .55, .85); land.sun((-.6, -.4, .7)); o = land.boulder((2.6, 1.9, 1.2), seed=3, turn=20)
    moss = next(c for c in o.children if c.get('land') == 'moss'); cushions = sum(p.material_index == 0 for p in moss.data.polygons) // len(parts.ball(2)[1]); expect(cushions >= 55, f'{cushions} cushions of moss, and 61 grew on this boulder before it was flaked')
    bpy.data.objects.remove(moss)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.ortho_scale = 3.2; cam.location = (0, -7.5, 3.0); cam.rotation_euler = (Vector((0, 0, .6)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.engine = 'BLENDER_EEVEE'; sc.render.resolution_x, sc.render.resolution_y = 192, 128; sc.render.film_transparent = True; sc.view_settings.view_transform = 'Standard'; sc.render.filepath = out('stone_tones.png'); bpy.ops.render.render(write_still=True)
    a = pixels(sc.render.filepath); P = a[a[..., 3] > .98][:, :3] * 255; L = P @ (.2126, .7152, .0722); dark = np.argsort(L)[:len(L) // 10]
    low, high, warm = float(np.percentile(L, 10)), float(np.percentile(L, 90)), float((P[dark, 0] - P[dark, 2]).mean()); metric('drawn boulder: darkest tenth', low); metric('drawn boulder: lightest tenth', high)
    expect(low < 109 and high > 168 and warm < -23, f'three tones were wanted: the darkest tenth at {low:.0f} (under 109), the lightest at {high:.0f} (over 168), the dark {warm:.0f} warm (blue: under -23)')


@case('a stone of land.rock is made up as a boulder is: one paint, worn strips that say how far across them a point is, and flat faces lit as flat')
def _():
    r = land.rock((1.2, .95, .75), seed=5, tufts=False); b = land.boulder((2.2, 1.6, 1.1), seed=5, tufts=False); expect(r.data.materials[0] == b.data.materials[0], 'stones and boulders have two paints')
    for o in (r, b):
        me = o.data; worn, seam, tone = attr(o, 'worn'), attr(o, 'seam'), attr(o, 'tone'); across = attr(o, 'across'); expect(worn.sum() > 30 and len(across) == len(me.loops), f'{o.name}: {int(worn.sum())} faces of worn edge')
        on = np.zeros(len(me.loops), bool)
        for p in me.polygons:
            if worn[p.index]: on[list(p.loop_indices)] = True
        expect(np.abs(across[~on]).max() == 0, f'{o.name}: a face that is no strip has a place across one'); two = np.abs(across[on]); two = two[two < 98]; between(float(np.percentile(two, 95)) if len(two) else 0.0, .5, 8, f'{o.name}: how far across, in half widths of a worn strip')
        N = np.array([c.vector[:] for c in me.corner_normals]); big = [p for p in me.polygons if not worn[p.index] and not seam[p.index] and p.area > .03 and p.normal.z > -.9 and abs(tone[p.index] - .6) > 1e-6]
        lit = float(np.average([np.mean([np.degrees(np.arccos(np.clip(N[i] @ np.array(p.normal), -1, 1))) for i in p.loop_indices]) for p in big], weights=[p.area for p in big])); expect(len(big) > 5 and lit < 3, f'{o.name}: the large flat faces are lit as if turned {lit:.1f} degrees, by area')


@case('a boulder is flaked at two depths and its whole stack leans, and with neither asked for it is not')
def _():
    import bmesh
    def block(flakes):
        bm = bmesh.new(); layers = bm.faces.layers.int.new('cut'), bm.faces.layers.int.new('stone')
        land._stone(bm, layers, np.random.default_rng(4), np.array([1.0, .8, .6]), 9, 0, 4, square=2.8, flakes=flakes, second=np.random.default_rng(9)); bm.normal_update()
        return np.array([v.co[:] for v in bm.verts]) - (0, 0, .33), {tuple(np.round(f.normal, 3)) for f in bm.faces if f[bm.faces.layers.int['cut']]}
    (P, plain), (Q, flaked) = block(0), block(1); new = [np.array(n) for n in flaked - plain]; expect(len(new) >= 4, f'flakes=1 leaves {len(new)} new faces')
    depth = np.array([((P @ n).max() - (Q @ n).max()) / 1.2 for n in new]); shallow, deep = int(((depth > .02) & (depth < .07)).sum()), int(((depth > .08) & (depth < .22)).sum())
    expect(shallow >= 2 and deep >= 2 and depth.max() < .25, f'second cuts at two depths were wanted, not shares of the block of {np.round(np.sort(depth), 3)}')
    def facets(**kw):
        out = []
        for seed in range(6):
            o = land.boulder((2.2, 1.6, 1.1), seed=seed, tufts=False, **kw); tone = attr(o, 'tone'); area = np.array([p.area for p in o.data.polygons]); N = np.array([p.normal[:] for p in o.data.polygons]); big = (area > .004) & (np.abs(tone - .6) > 1e-6) & (N[:, 2] > -.9); out.append(N[big]); bpy.data.objects.remove(o)
        return out
    level, leant, flat = facets(lean=0, flakes=0), facets(lean=10, flakes=0), facets(lean=0, flakes=1)
    expect(sum(map(len, flat)) > 1.15 * sum(map(len, level)), f'flakes=1 makes no more facets: {sum(map(len, flat))} and {sum(map(len, level))}')
    turned = float(np.median([np.degrees(np.arccos(np.clip((b @ a.T).max(1), -1, 1))).mean() for a, b in zip(level, leant)])); between(turned, 3.0, 12.0, 'degrees that the faces of a boulder turn when it leans by 10')
    land.boulder((1.2, 3.0, .8), seed=11, soft=0, tufts=False)      # the first build of this one is torn by its flakes
    raises(lambda: land.boulder(lean=40), 'from 0 to 20'); raises(lambda: land.boulder(flakes=2), 'from 0 to 1')


@case('on a slope of 25 degrees a stone leans with the ground, and under a quarter of its points are below it')
def _():
    import math as m
    from mathutils import Vector
    for build in (land.rock, land.boulder):
        for seed in range(6):
            sc = reset(); g = land.ground((20, 20), relief=0); rise = m.tan(m.radians(25))
            for v in g.data.vertices: v.co.z += v.co.x * rise * .8 + v.co.y * rise * .6      # downhill to neither axis of the stone
            g.data.update(); o = build(seed=seed, on=g, at=(1, 1, 0), turn=seed * 47, tufts=False); bpy.context.view_layer.update()
            up = o.matrix_world.to_quaternion() @ Vector((0, 0, 1)); true = Vector((-rise * .8, -rise * .6, 1)).normalized(); off = m.degrees(up.angle(true)); expect(off < 3, f'{build.__name__} {seed}: it leans {off:.0f} degrees off the slope')
            W = np.array([o.matrix_world @ v.co for v in o.data.vertices]); below = W[:, 2] - land.height(g, W[:, 0], W[:, 1]); base = places(o)[:, 2] < 1e-3
            expect((below < 0).mean() < .25, f'{build.__name__} {seed}: {(below < 0).mean():.0%} of its points are below the ground'); expect(((below < 0) & ~base).mean() < .11, f'{build.__name__} {seed}: {((below < 0) & ~base).mean():.0%} of it above the base is buried'); expect(below[base].max() <= 0, f'{build.__name__} {seed}: {below[base].max():.3f} m of air under the base')
    upright = build(seed=1, on=g, at=(1, 1, 0), tilt=0, tufts=False); bpy.context.view_layer.update(); expect((upright.matrix_world.to_quaternion() @ Vector((0, 0, 1))).z > .9999, 'tilt=0 still leans')
    raises(lambda: land.rock(on=g, tilt=2), 'from 0 to 1')
    def slope(deg):
        reset(); g = land.ground((30, 30), relief=0)
        for v in g.data.vertices: v.co.z += v.co.x * m.tan(m.radians(deg))
        g.data.update(); return g
    def leans(o): bpy.context.view_layer.update(); return m.degrees((o.matrix_world.to_quaternion() @ Vector((0, 0, 1))).angle(Vector((0, 0, 1))))
    level = lambda o: (o.matrix_world.to_quaternion() @ Vector((1, 0, 0)))
    g = slope(25)
    for turn in (0, 90, 215):
        x = level(land.rock(seed=2, on=g, turn=turn, tufts=False)); bpy.context.view_layer.update(); way = m.degrees(m.atan2(x.y, x.x)) % 360; expect(abs((way - turn + 180) % 360 - 180) < 12, f'turn={turn} on a slope: its own x axis points {way:.0f} degrees')
    expect(leans(land.boulder(seed=1, on=g, tilt=0, tufts=False)) < .1, 'a boulder with tilt=0 still leans')
    g = slope(60); between(leans(land.rock(seed=1, on=g, tufts=False)), 44, 45.1, 'degrees a stone leans on ground of 60')
    g = slope(40)
    import contextlib, io
    held = 0
    for seed in range(12):                                   # a tall stone leans less: its own weight, not the stones at its foot, stays over its own base
        said = io.StringIO()
        with contextlib.redirect_stdout(said): o = land.rock((1, .9, 3), seed=seed, turn=seed * 47, on=g, tufts=False, moss=0)
        alone = land.rock((1, .9, 3), seed=seed, turn=seed * 47, feet=0, tufts=False, moss=0)      # the same boulder with no stones at its foot
        bpy.context.view_layer.update(); me = alone.data; me.calc_loop_triangles(); V = places(alone).astype(float); T = V[np.array([t.vertices[:] for t in me.loop_triangles])]
        vol = np.einsum('ij,ij->i', T[:, 0], np.cross(T[:, 1], T[:, 2])); mid = (T.sum(1) * vol[:, None]).sum(0) / (4 * vol.sum()); foot = V[V[:, 2] < 3e-3]
        down = np.array((Matrix.Rotation(-m.radians(seed * 47), 3, 'Z') @ Vector((-1, 0, 0)))[:2]); most = m.degrees(m.atan(.8 * float(((foot[:, :2] - mid[:2]) @ down).max()) / mid[2]))
        near(leans(o), min(40.0, most), 1.0, f'seed {seed}: degrees a pillar of 3 m leans on ground of 40'); held += most < 39
        if most < 39: expect('would tip over' in said.getvalue(), f'seed {seed}: nothing says that the stone leans less than the ground')
    expect(held > 6, f'only {held} pillars were held back')
    g = slope(60); said = io.StringIO()
    with contextlib.redirect_stdout(said): land.rock(seed=1, on=g, tufts=False)
    expect('leans 45 at most' in said.getvalue(), 'ground of 60 degrees is taken without a word')
    g = slope(40)
    for build in (land.rock, land.boulder):                  # moss that is painted on, too, is judged as the stone stands
        level, steep = 0, 0
        for seed in range(8):
            o = build(seed=seed, on=g, turn=seed * 47, tufts=False, **({} if build == land.boulder else {'moss': .6})); bpy.context.view_layer.update()
            painted_ = attr(o, 'moss') > .3;  vn = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('normal', vn); up = (vn.reshape(-1, 3) @ np.array(o.matrix_world.to_3x3()).T)[:, 2]
            level += int(painted_.sum()); steep += int((up[painted_] < .45).sum())
        expect(level > 60 and steep < .02 * level, f'{build.__name__}: {steep} of {level} points with painted moss lie on steep rock')


@case('on a slope the moss lies on what looks up as the stone now stands')
def _():
    import math as m
    from mathutils.bvhtree import BVHTree
    reset(); g = land.ground((30, 30), relief=0)
    for v in g.data.vertices: v.co.z += v.co.x * m.tan(m.radians(40))
    g.data.update()
    for build, flat, most in ((land.boulder, .5, .07), (land.rock, .75, .1)):      # a stone's moss grows on its flattest faces alone
        steep, total = 0, 0
        for seed in range(8):
            o = build(seed=seed, on=g, at=(0, seed * 3 - 12, 0), turn=seed * 47); bpy.context.view_layer.update(); W = o.matrix_world
            skin = BVHTree.FromPolygons([tuple(v.co) for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]); up = W.to_3x3()
            for c in o.children:
                slot = [k for k, mat in enumerate(c.data.materials) if mat.name.startswith('painted moss')][0]
                for p in c.data.polygons:
                    if p.material_index == slot: total += 1; steep += (up @ o.data.polygons[skin.find_nearest(p.center)[2]].normal).z < flat
        metric(f'drawn {build.__name__}: moss faces on steep rock, on a slope of 40', steep / max(total, 1)); expect(total > 500 and steep < most * total, f'{build.__name__}: {steep} of {total} faces of moss lie on rock steeper than it grows on')


@case('the worn strip of a real stone is one strip: its triangles agree how far across it a point is, and the marks are the size of the stone')
def _():
    facets = lambda o: [p for p, t in zip(o.data.polygons, attr(o, 'tone')) if abs(t - .6) > 1e-6 and p.area > .004]
    for build in (land.rock, land.boulder):
        joints = bad = 0
        for seed in range(8):
            o = build(seed=seed, tufts=False, moss=0); me = o.data; across, worn = attr(o, 'across'), attr(o, 'worn'); seen = {}
            for p in me.polygons:
                if not worn[p.index]: continue
                for i in p.loop_indices:
                    if abs(across[i]) > 98: continue                      # where three strips meet there is no line
                    for was, normal in seen.setdefault(me.loops[i].vertex_index, []): 
                        if normal.dot(p.normal) > .99: joints += 1; bad += abs(was - across[i]) > .3
                    seen[me.loops[i].vertex_index].append((across[i], p.normal.copy()))
        metric(f'drawn {build.__name__}: joints of a worn strip that disagree', bad / max(joints, 1)); expect(joints > 300 and bad < .06 * joints, f'{build.__name__}: {bad} of {joints} joints within one plane of a strip disagree how far across it they are')
    def marks(size, seed=3, name='boulder'):
        o = land.boulder(size, seed=seed, name=name, tufts=False); return float(attr(o, 'grain_k')[0]), float(attr(o, 'wash')[0])
    for build, low, high in ((land.rock, 1.7, 2.9), (land.boulder, .75, 1.35)):
        wide, chips, runs, gone, area = [], 0, 0, 0.0, 0.0
        for seed in range(8):
            o = build(seed=seed, tufts=False, moss=0); me = o.data; across, worn = attr(o, 'across'), attr(o, 'worn'); V = places(o); small = float(min(o.dimensions)); of = {}; group = {}
            def root(i):
                while group[i] != i: group[i] = group[group[i]]; i = group[i]
                return i
            for p in me.polygons:
                if not worn[p.index]: continue
                area += p.area; v = np.abs(across[list(p.loop_indices)])
                if v.min() > 98: gone += p.area; continue
                wide += list(v[v < 98]); group[p.index] = p.index
                for k in p.edge_keys:
                    if k in of: group[root(p.index)] = root(of[k])
                    of[k] = p.index
            for g in {root(i) for i in group}:
                pts = V[[v for i in group if root(i) == g for v in me.polygons[i].vertices]]; runs += 1; chips += float(np.linalg.norm(np.ptp(pts, axis=0))) < .12 * small
        between(float(np.median(wide)), low, high, f'{build.__name__}: half widths from the middle of a strip to its edge'); metric(f'drawn {build.__name__}: share of the worn strips without a line', gone / area)
        expect(gone < .55 * area, f'{build.__name__}: {gone / area:.0%} of the worn strips have no line'); expect(runs > 60 and chips < .04 * runs, f'{build.__name__}: {chips} of {runs} pieces of line are chips')
    stone = land.rock(seed=5, tufts=False); lot, worn = attr(stone, 'lot'), attr(stone, 'worn'); expect(len(set(np.round(lot[lot > 0], 4))) > 6 and (lot[worn > 0] == 0).all(), 'a stone has one number to a facet and none to its strips')
    expect(attr(stone, 'wash')[0] != attr(land.rock(seed=6, tufts=False), 'wash')[0], 'every stone of land.rock has its washes in one place')
    (small, w0), (plain, w1), (large, _) = marks((.3, .22, .16)), marks((2.6, 1.9, 1.2)), marks((20, 15, 10)); near(plain, 1.0, 1e-6, 'marks of a rock of 2.6 m'); near(large, (2.6 / 20) ** .5, 1e-6, 'marks of a rock of 20 m'); between(small, 2.5, 3.0, 'marks of a stone of 30 cm')
    expect(marks((2.6, 1.9, 1.2), name='another')[1] == w1, 'another name moved the washes'); expect(marks((2.6, 1.9, 1.2), seed=4)[1] != w1, 'every seed has its washes in one place')
    expect(len(facets(land.boulder((2.2, 1.6, 1.1), seed=5, tufts=False))) > 1.05 * len(facets(land.boulder((2.2, 1.6, 1.1), seed=5, tufts=False, flakes=0))), 'a boulder is not flaked unasked')


@case('a boulder and its moss are painted as they are shaped: a dark crevice, pale worn edges, cracks on some facets only, modelled furrows, cushions of more than one colour', needs='eevee', slow=True)
def _():
    sc = reset(); sc.world.color = (1, 1, 1); land.sun((0, 0, 1))
    def card(material, x, y, half=.9, **values):
        me = bpy.data.meshes.new('card'); me.from_pydata([(x - half, y - half, 0), (x + half, y - half, 0), (x + half, y + half, 0), (x - half, y + half, 0)], [], [(0, 1, 2, 3)])
        for k, v in values.items(): land._value(me, k, [v] * 4)
        me.materials.append(material); o = bpy.data.objects.new('card', me); sc.collection.objects.link(o); return o
    shot = lambda: _top(sc, 'land_shaped.png', 8, 320); at = lambda a, x, y, h=30: a[int(160 - y * 40) - h:int(160 - y * 40) + h, int(160 + x * 40) - h:int(160 + x * 40) + h].reshape(-1, 3)
    rock = land.painted('rock'); card(rock, -2, 2, tone=1, moss=0, seam=0, worn=0); card(rock, 0, 2, tone=1, moss=0, seam=1, worn=0); card(rock, 2, 2, tone=1, moss=0, seam=0, worn=1)
    moss = land.painted('moss'); card(moss, -2, 0, along=0); card(moss, 0, 0, along=1)
    bark = land.painted('bark')
    for x, fur in ((-2, 0), (0, 1)): o = card(bark, x, -2, barked=1, furrow=fur); parts.vectors(o.data, 'grain', np.array([v.co[:] for v in o.data.vertices]))
    a = shot(); plain, seam, worn = (at(a, x, 2).mean() for x in (-2, 0, 2)); expect(seam < plain - .08, f'no dark line in the crevice: {plain:.2f} and {seam:.2f}'); expect(worn > plain + .01, f'the worn edges are not pale: {plain:.2f} and {worn:.2f}')
    expect(np.abs(at(a, -2, 0).mean(0) - at(a, 0, 0).mean(0)).sum() > .07, 'a cushion of moss is one flat colour'); expect(at(a, -2, -2).mean() > at(a, 0, -2).mean() + .1, 'the bark paint does not follow the modelled furrows')
    for o in [o for o in sc.objects if o.type == 'MESH']: bpy.data.objects.remove(o)
    card(rock, 0, 0, half=3.9, tone=0, moss=0, seam=0, worn=0); mix = [x for x in rock.node_tree.nodes if x.bl_idname == 'ShaderNodeMix' and len(x.inputs) > 7 and np.allclose(x.inputs[7].default_value[:3], land.lin('#463d37')[:3], atol=2e-3)]; whole = shot()
    rock.node_tree.links.remove(mix[0].inputs[0].links[0]); mix[0].inputs[0].default_value = 0; changed = int((np.abs(whole - shot()).sum(2) > .03).sum()); expect(changed < 10, f'a facet that should be whole has cracks: {changed} pixels')


def _hurt_boulder(how):
    import bmesh, finding
    reset(); o = land.boulder(seed=3, tufts=False); bm = bmesh.new(); bm.from_mesh(o.data); how(bm); bm.to_mesh(o.data); bm.free()
    return ' / '.join(str(f) for f in finding.every(nc.check(quiet=True)))


def _flaws(me, small):
    """What is wrong with a stone's skin, counted by place and with code of the test's own: (open edges, loose pieces included; parts;
    faces of almost no width; the share of triangles that face against their face)"""
    V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3); at = np.unique(np.round(V / (small * 2e-5)).astype(np.int64), axis=0, return_inverse=True)[1].ravel().tolist()
    uses = {}; head = list(range(len(V)))
    def root(i):
        while head[i] != i: head[i] = head[head[i]]; i = head[i]
        return i
    for e in me.edges:
        a, b = sorted((at[e.vertices[0]], at[e.vertices[1]]))
        if a != b: uses.setdefault((a, b), 0); head[root(a)] = root(b)
    thin = 0
    for f in me.polygons:
        w = [at[i] for i in f.vertices]
        for a, b in zip(w, w[1:] + w[:1]):
            if a != b: uses[tuple(sorted((a, b)))] += 1
        q = V[list(f.vertices)]; thin += 2 * f.area / max(float(np.linalg.norm(q - np.roll(q, 1, 0), axis=1).max()), 1e-12) < small * 5e-4
    me.calc_loop_triangles(); back = sum(t.area for t in me.loop_triangles if t.normal.dot(me.polygons[t.polygon_index].normal) < 0) / sum(f.area for f in me.polygons)
    return sum(n != 2 for n in uses.values()), len({root(k[0]) for k in uses}), int(thin), float(back)


@case('a drawn stone is one closed solid without slivers: the seeds that came out torn or split, and a sweep over sizes and soft', slow=True)
def _():
    torn = [((1.6, 1.2, .9), 23, .5), ((1.6, 1.2, .9), 27, .5), ((20, 15, 10), 5, .5), ((1.6, 1.2, .9), 23, 1), ((1.6, 1.2, .9), 4, 1), ((1.6, 1.2, .9), 25, 1), ((6, .6, .8), 6, 0)]
    split = [((3, 2.5, .15), seed, .5) for seed in (5, 9, 26, 36)]
    sweep = [(size, seed, soft) for size in ((1.6, 1.2, .9), (3, 2.5, .15), (6, .6, .8), (20, 15, 10)) for soft in (.25, .5, 1) for seed in range(5)]
    for size, seed, soft in torn + split + sweep:
        reset(); o = land.boulder(size, seed=seed, soft=soft, tufts=False); what = f'boulder {size} seed {seed} soft {soft}'
        open_, parts, thin, back = _flaws(o.data, min(size)); expect(open_ == 0 and parts == 1 and thin == 0 and back < .006, f'{what}: {open_} open edges, {parts} parts, {thin} slivers, {back:.4f} backward')
        expect(np.allclose(np.ptp(places(o), axis=0), size, rtol=2e-2), f'{what}: it is {np.ptp(places(o), axis=0)}')
    for size, seed, soft in [(size, seed, soft) for size in ((1.6, 1.2, .9), (3, 2.5, .15), (6, .6, .8)) for soft in (0, .5, 1) for seed in range(6)]:
        reset(); o = land.rock(size, seed=seed, soft=soft, tufts=False); open_, parts, thin, back = _flaws(o.data, min(size))
        expect(open_ == 0 and parts == 3 and thin == 0 and back < .006, f'rock {size} seed {seed} soft {soft}: {open_} open edges, {parts} parts, {thin} slivers, {back:.4f} backward')


@case('an ordinary boulder is sound at the first build, and a stone that stays torn is refused by its name, never handed out')
def _():
    built = land._blocks; calls = []
    land._blocks = lambda *a: (calls.append(1), built(*a))[1]
    try:
        seeds = [((1.6, 1.2, .9), s, .5) for s in (0, 7, 9, 14, 21, 23)] + [((1.6, 1.2, .9), 4, 1), ((1.6, 1.2, .9), 13, 1), ((2.6, 1.9, 1.2), 4, .5), ((2.6, 1.9, 1.2), 7, .5), ((20, 15, 10), 0, .5), ((20, 15, 10), 5, 1), ((20, 15, 10), 6, .5), ((20, 15, 10), 12, 1)]
        for (size, seed, soft), lean in ((k, lean) for k in seeds for lean in (0, 3)): reset(); calls.clear(); land.boulder(size, seed=seed, soft=soft, tufts=False, lean=lean); expect(len(calls) == 1, f'{size}, seed {seed}, soft {soft}, lean {lean}: {len(calls)} builds')
    finally: land._blocks = built
    mend = land._clean; land._clean = lambda bm, tol: None
    try:
        reset(); raises(lambda: land.boulder((3, 2.5, .15), seed=1, soft=.5, tufts=False, lean=0), 'seed=1, soft=0.5) did not close'); raises(lambda: land.rock((3, 2.5, .15), seed=1, soft=.5, tufts=False), 'seed=1, soft=0.5) did not close')
        expect(len(bpy.context.scene.objects) == 0, 'a refused stone was left in the scene')
    finally: land._clean = mend


@case('mesh_check has nothing to say about a drawn stone, and nature_check reports a hole, a sliver and a loose piece in one')
def _():
    import finding; use('blender-modeling'); import mesh_check
    for what, make in (('boulder', lambda: land.boulder(seed=3, tufts=False)), ('rock', lambda: land.rock(tufts=False))):
        reset(); o = make(); got = mesh_check.check([o], quiet=True); expect(not [str(f) for f in finding.every(got)], f'{what}: {[str(f) for f in finding.every(got)]}')
    import bmesh
    def hole(bm): bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[max(bm.faces, key=lambda f: f.calc_area())], context='FACES_ONLY')
    def sliver(bm): bm.faces.new([bm.verts.new(p) for p in ((0, 0, 3), (1, 0, 3), (.5, 1e-5, 3))])
    def scrap(bm): bmesh.ops.create_cube(bm, size=.1, matrix=Matrix.Translation((0, 0, 3)))
    said = _hurt_boulder(hole); expect('are open: its skin has a hole' in said, f'a hole was not reported: {said}')
    said = _hurt_boulder(sliver); expect('have almost no width' in said, f'a sliver was not reported: {said}')
    said = _hurt_boulder(scrap); expect('loose pieces where 1 belong' in said, f'a loose piece was not reported: {said}')


main()
