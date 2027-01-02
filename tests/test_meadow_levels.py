"""blender-nature, the levels of a drawn tree for a game: leaf cards that keep the picture tree's outline and colour, within their budgets.
Every case reads the finished mesh or a render, not the settings.
"""
SECONDS = 133
import math
import numpy as np
from harness import case, expect, near, between, metric, flagged, main, use, out, pixels, reset
use('blender-nature')
import bpy
from mathutils import Vector
import drawn, land, nature_check as nc, tree


def stage():
    """The scene a drawn meadow is rendered in."""
    sc = reset(); sc.render.engine = 'BLENDER_EEVEE'; sc.view_settings.view_transform = 'Standard'
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.25, .45, .7, 1); land.sun((-.6, -.4, .7)); return sc


def tris(o): return sum(len(p.vertices) - 2 for p in o.data.polygons)


# ------------------------------------------------------------------ levels of a tree
_trees = {}


def levels():
    if not _trees or bpy.data.objects.get('levels mark') is None:
        stage(); leaf = land.painted('leaf'); _trees.clear()
        for lv in drawn.LEVELS:
            t = tree.grow('oak', detail=.15, seed=3, name=lv); drawn.foliage(t, leaf, level=lv, seed=2); _trees[lv] = t
        bpy.context.scene.collection.objects.link(bpy.data.objects.new('levels mark', None))      # gone when another case empties the scene
    return _trees


def view(t, away, turn, trees, up=10.0, lines=1080, degrees=40.0):
    """The tree as a picture of `lines` lines and a camera of `degrees` shows it from `away` metres, in its paint: -> (height, width, 4)."""
    sc = bpy.context.scene; cam = sc.camera
    if cam is None: cam = bpy.data.objects.new('eye', bpy.data.cameras.new('eye')); sc.collection.objects.link(cam); sc.camera = cam
    for x in trees.values():
        for o in (x.wood, x.leaves): o.hide_render = x is not t
    d = Vector((math.cos(math.radians(up)) * math.cos(math.radians(turn)), math.cos(math.radians(up)) * math.sin(math.radians(turn)), math.sin(math.radians(up))))
    high = trees['picture'].facts['height']; pixel = away * 2 * math.tan(math.radians(degrees) / 2) / lines; side = high * 1.5; res = int(round(side / pixel))
    cam.location = Vector((0, 0, high * .55)) + d * away; cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = (-d).to_track_quat('-Z', 'Y'); cam.data.angle = 2 * math.atan(side / 2 / away)
    sc.render.resolution_x = sc.render.resolution_y = res; sc.render.engine = 'BLENDER_EEVEE'; sc.eevee.taa_render_samples = 2; sc.render.film_transparent = True
    sc.render.filepath = out('view.png'); bpy.ops.render.render(write_still=True); return pixels(sc.render.filepath).copy()


@case('a tree at every level: the game ones within their budgets, as wide and as high as the picture tree, on the same masses, in cards that cut out')
def _():
    got = levels(); count = {lv: tris(t.wood) + tris(t.leaves) for lv, t in got.items()}
    expect(count['picture'] > 500_000, f'the picture tree has every leaf: {count}')
    between(count['near'], 20_000, 60_000, 'triangles of a near tree'); between(count['middle'], 5_000, 10_000, 'triangles of a middle tree'); between(count['far'], 1_000, 2_500, 'triangles of a far tree')
    def box(o): P = np.array([o.matrix_world @ v.co for v in o.data.vertices]); return P.min(0), P.max(0)
    lo, hi = box(got['picture'].leaves); span = hi - lo
    def foot(o):
        P = np.array([v.co for v in o.data.vertices]); q = P[P[:, 2] < .4]; return max(np.ptp(q[:, 0]), np.ptp(q[:, 1]))
    def masses(o): a = np.empty(len(o.data.vertices), np.int32); o.data.attributes['mass'].data.foreach_get('value', a); return set(a.tolist())
    for lv in ('near', 'middle', 'far'):
        t = got[lv]; a, b = box(t.leaves)
        expect(np.abs((b - a) / span - 1).max() < .18 and np.abs((a + b) / 2 - (lo + hi) / 2).max() < .08 * span.max(), f'{lv}: the crown is {b - a} at {(a + b) / 2}, the picture tree is {span} at {(lo + hi) / 2}')
        near(foot(t.wood) / foot(got['picture'].wood), 1, .25, f'{lv}: width of the trunk foot')
        between(tris(t.wood), 20, 1.1 * drawn.WOOD[lv][1], f'{lv}: triangles of the wood, reduced')
        expect(masses(t.leaves) <= masses(got['picture'].leaves) and len(masses(t.leaves)) > .8 * len(masses(got['picture'].leaves)), f'{lv}: other masses than the picture tree')
        m = t.leaves.data.materials[0]; expect(m.get('card') and m.get('made') == got['picture'].leaves.data.materials[0].get('made'), f'{lv}: the cards need the same paint in its card kind, not {m.name}')
        metric(f'triangles of a {lv} tree', count[lv], better='lower')
    img = land.card_picture(); w = img.size[0]; a = np.empty(w * w * 4, np.float32); img.pixels.foreach_get(a); a = a.reshape(w, w, 4)[..., 3]
    seen = a > .5; alone = []
    for y0, x0 in zip(*np.nonzero(seen)):                    # a few pixels on their own would be specks round a crown
        if not seen[y0, x0]: continue
        seen[y0, x0] = False; todo = [(y0, x0)]; n = 0
        while todo:
            y, x = todo.pop(); n += 1
            for q in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= q[0] < w and 0 <= q[1] < w and seen[q]: seen[q] = False; todo.append(q)
        if n < 40: alone.append(n)
    expect(not alone, f'{len(alone)} specks in the cards picture, of {alone[:6]} pixels')
    tall = lambda t: max(v.co.z for v in t.wood.data.vertices)
    for lv in ('middle', 'far'): between(tall(got[lv]) / tall(got['near']), 0, .9, f'{lv}: the top of its wood against near: limbs are cut back to inside the masses')
    between(float((a > .5).mean()), .25, .75, 'share of the cards picture that is leaf'); u, v = land.CARD_SOLID; expect(a[int(v * w), int(u * w)] == 1, 'the solid patch of the cards picture is cut out')


@case('where two levels swap, outline and mean colour of the crown agree at true size, from four sides', needs='eevee')
def _():
    got = levels()
    for a, b, away in (('near', 'middle', drawn.SWAP[('near', 'middle')]), ('middle', 'far', drawn.SWAP[('middle', 'far')]), ('picture', 'near', 40.0)):
        worst = 0; areas = []; colour = []
        for turn in (0, 90, 180, 270):
            A = view(got[a], away, turn, got); B = view(got[b], away, turn, got); ma, mb = A[..., 3] > .5, B[..., 3] > .5
            expect(ma.sum() > 400 * (40 / away) ** 2, f'no outline at {away} m: {ma.sum()} pixels')
            worst = max(worst, (ma ^ mb).sum() / (ma | mb).sum()); areas.append(mb.sum() / ma.sum()); colour.append((B[mb][:, :3].mean(0) - A[ma][:, :3].mean(0)) * 255)
        off = float(np.abs(colour).max())                  # the worst side: a dark side and a light one do not cancel
        expect(worst < .12, f'{a} and {b} at {away} m differ in {worst:.1%} of their outline')
        expect(.9 < np.mean(areas) < 1.1, f'{b} covers {np.mean(areas):.2f} of what {a} covers at {away} m')
        expect(off < 8, f'{a} and {b} at {away} m differ in mean colour by {off:.1f} of 255')
        metric(f'outline that differs, {a} against {b}', round(float(worst), 3), better='lower'); metric(f'mean colour that differs, {a} against {b}', round(off, 1), better='lower')
    for t in got.values():
        for o in (t.wood, t.leaves): o.hide_render = False


@case('a tree given at the wrong level is reported, and what a level cannot have is refused')
def _():
    got = levels()
    for lv, t in got.items(): expect(not nc.level(t, quiet=True), f'a {lv} tree at its own level is reported')
    over = nc.level(got['picture'], 'near', quiet=True); expect(flagged(over, 'over its budget') and over[0].severity == 'must fix', f'a picture tree used as near: {over}')
    under = nc.level(got['far'], 'near', quiet=True); expect(flagged(under, "made at level 'far'"), f'a far tree used as near: {under}')
    def refused(f, word):
        try: f()
        except ValueError as e: expect(word in str(e), f'refused, but it says: {e}'); return
        raise AssertionError(f'nothing was refused; expected {word!r}')
    refused(lambda: drawn.foliage(got['near'], None, level='mid'), 'one of')
    refused(lambda: drawn.foliage(got['near'], None, level='far', cards=100), "level='picture'")
    refused(lambda: drawn.trunk(got['near']), 'picture tree only')


if __name__ == '__main__': main()
