"""Faults of plants that a render hides until it is too late: a branch thicker than the one it grows from, leaves in the air beside their twig, a
crown that is a closed ball or a bare rack, the same tree again and again, wind that jumps at the loop.

    import nature_check
    nature_check.check(t)                          # a Tree; or objects; or nothing, for every plant in the scene
    nature_check.wind(t, loop=96)                  # after wind.blow
    blender -b scene.blend -P nature_check.py -- --json plants.json

It measures the mesh as it is now, so it also sees what was changed by hand after the tree was built."""
import math, os, sys
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
if bpy.app.version < (5, 0): raise RuntimeError(f'nature_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import finding
import land, drawn
import tree as tree_
from finding import must, should, note


def _attr(me, name, kind=np.float32):
    a = me.attributes.get(name)
    if a is None: return None
    v = np.empty(len(a.data), kind); a.data.foreach_get('value', v); return v


def _places(me):
    v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); return v.reshape(-1, 3).astype(float)


def _wood(x): return x.wood if hasattr(x, 'wood') else x


def _leaves(x):
    if hasattr(x, 'wood'): return x.leaves
    return next((c for c in x.children if c.get('nature') in ('leaves', 'twigs', 'crown')), None)


def _rings(me):
    """Middle and measured radius of every ring of the wood, with the axis it is on and the axis that one grows from. None for a mesh without them."""
    ax, ri, on = (_attr(me, k, np.int32) for k in ('axis', 'ring', 'parent'))
    if ax is None or ri is None or on is None: return None
    V = _places(me); ok = ri >= 0; key, inv, n = np.unique(ax[ok].astype(np.int64) * 100000 + ri[ok], return_inverse=True, return_counts=True); inv = inv.ravel(); C = np.stack([np.bincount(inv, V[ok][:, i]) / n for i in range(3)], 1)
    R = np.bincount(inv, np.linalg.norm(V[ok] - C[inv], axis=1)) / n; own = key // 100000; par = np.full(own.max() + 1, -1); par[ax] = on; return C, R, own, key % 100000, par


def _nearest(p, C, R):
    """Distance from p to a chain of rings, and the chain's radius there."""
    if len(C) < 2: return float(np.linalg.norm(C[0] - p)), float(R[0])
    a, d = C[:-1], C[1:] - C[:-1]; t = np.clip(((p - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1); q = np.linalg.norm(a + d * t[:, None] - p, axis=1); i = int(q.argmin()); return float(q[i]), float(R[i] + (R[i + 1] - R[i]) * t[i])


def branches(tree, quiet=False):
    """Every branch against the one it grows from, measured on the mesh: it must be thinner there, and start inside it."""
    o = _wood(tree); r = _rings(o.data); out = []
    if r is None: return finding.done([note('this wood has no axis, ring and parent on its points, so branches cannot be compared', 'only wood made by tree.grow carries them')], o.name, 'nature_check.branches', quiet)
    C, R, own, ring, par = r; first = np.searchsorted(own, np.arange(own.max() + 2)); thick, loose, worst, far = 0, 0, 1.0, 0.0
    for i in range(1, own.max() + 1):
        a, b, p = first[i], first[i + 1], par[i]
        if b - a < 2 or p < 0 or first[p] == first[p + 1]: continue
        d, rp = _nearest(C[a], C[first[p]:first[p + 1]], R[first[p]:first[p + 1]]); rc = R[a + 1]
        if rc > rp * 1.05 and rc > .002: thick += 1; worst = max(worst, rc / rp)
        if d > rp + R[a] + .005: loose += 1; far = max(far, d - rp)
    if thick: out.append(must(f'{thick} branches are thicker than the branch they grow from, the worst {worst:.1f} times', 'no plant does this; let tree.thickness work it out from the ends down, or scale the branch by hand'))
    if loose: out.append(must(f'{loose} branches start outside the branch they belong to, the farthest by {far * 100:.0f} cm', 'move their first ring back into the parent'))
    return finding.done(out, o.name, 'nature_check.branches', quiet, f'{o.name}: {own.max() + 1} axes, each thinner than its parent')


def _all_places():
    """{leaves object: where its sprays stand}, for the whole scene in one go: with many trees, one walk for each would take far longer."""
    at = {}
    for i in bpy.context.evaluated_depsgraph_get().object_instances:
        if i.is_instance and i.parent: at.setdefault(i.parent.original.name, []).append(i.matrix_world.translation[:])
    return {k: np.array(v, float) for k, v in at.items()}


def _spray_places(lv):
    """Where the sprays stand now (after the wind), in the world."""
    dg = bpy.context.evaluated_depsgraph_get(); return np.array([i.matrix_world.translation[:] for i in dg.object_instances if i.is_instance and i.parent and i.parent.original == lv], float).reshape(-1, 3)


def _segments(me):
    """The wood as thick lines: start, way, radius at both ends."""
    r = _rings(me)
    if r is None: return None
    C, R, own, _, _ = r; i = np.where(own[1:] == own[:-1])[0]; return C[i], C[i + 1] - C[i], R[i], R[i + 1]


def _buried(p, segs):
    """Inside any branch? The nearest face alone cannot say: the foot of one branch lies inside another."""
    if segs is None: return False
    a, d, r, s = segs; t = np.clip(((p - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1); return bool((np.linalg.norm(a + d * t[:, None] - p, axis=1) < r + (s - r) * t + .002).any())


def leaves(tree, slack=.015, quiet=False, held=None):
    """Every twig with leaves must sit on wood. Measured at the current frame, so with wind too. slack: metres it may stand off the bark."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    o, lv = _wood(tree), _leaves(tree); out = []; bpy.context.view_layer.update()
    if lv is not None and lv.get('nature') == 'leaves' and 'place' not in lv.modifiers: return finding.done([note('the leaves are one plain mesh, so whether they sit on their twigs was not checked', 'check the tree before tree.realize or tree.plain')], o.name, 'nature_check.leaves', quiet)
    if lv is not None and (not lv.visible_get() or 'place' in lv.modifiers and not lv.modifiers['place'].show_viewport): return finding.done([note('the leaves are hidden, so they were not checked', 'show them in the viewport and check again')], lv.name, 'nature_check.leaves', quiet)
    if lv is None or 'place' not in lv.modifiers: return finding.done(out, o.name, 'nature_check.leaves', quiet, f'{o.name}: no placed leaves to look at')
    P = _spray_places(lv) if held is None else held.get(lv.name, np.zeros((0, 3))); dg = bpy.context.evaluated_depsgraph_get(); ring = _attr(o.data, 'ring', np.int32); W = o.matrix_world.inverted(); far, worst, k = 0, 0.0, o.matrix_world.median_scale; e = o.evaluated_get(dg).data
    bvh = BVHTree.FromPolygons([v.co for v in e.vertices], [tuple(p.vertices) for p in e.polygons if ring is None or len(ring) != len(e.vertices) or min(ring[i] for i in p.vertices) >= 0])      # without the caps: the foot of a branch lies inside another
    some = P if len(P) <= 6000 else P[np.linspace(0, len(P) - 1, 6000).astype(int)]
    if not len(P): out.append(must('the leaves object places nothing', 'its Sprays collection is empty or the node group is broken; build the leaves again')); return finding.done(out, lv.name, 'nature_check.leaves', quiet)
    segs = _segments(e)
    for p in some:
        q, nor, _, d = bvh.find_nearest(W @ Vector(p))
        if q is not None and d * k > slack and (W @ Vector(p) - q).dot(nor) > 0 and not _buried(np.array(W @ Vector(p)), segs): far += 1; worst = max(worst, d * k)
    if far > len(some) * .002: out.append(must(f'{far * 100 / len(some):.1f} % of the leafy twigs stand in the air, up to {worst * 100:.0f} cm from any wood', 'the wood was changed after the leaves were placed, or only one of the two has the wind; grow the tree again, or put the wind on both'))
    return finding.done(out, lv.name, 'nature_check.leaves', quiet, f'{lv.name}: {len(P):,} leafy twigs, all on wood')


def _cloud(me, gap, rng, most=20000):
    """Points on the faces of a mesh, about one in gap x gap."""
    me.calc_loop_triangles(); t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', t); T = _places(me)[t.reshape(-1, 3)]
    if not len(T): return np.zeros((0, 3))
    a = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2; n = int(np.clip(a.sum() / gap ** 2 * 2.5, 30, most)); f = rng.choice(len(T), n, p=a / a.sum()); u, v = np.sqrt(rng.random(n)), rng.random(n); return T[f, 0] * (1 - u)[:, None] + T[f, 1] * (u * (1 - v))[:, None] + T[f, 2] * (u * v)[:, None]


def outline(tree, turn=0.0, rows=360):
    """The tree as a black shape from the side: (picture, metres to a cell). turn: degrees round it. Row 0 is the ground. No render needed."""
    o, lv = _wood(tree), _leaves(tree); rng = np.random.default_rng(0); V = _places(o.data); H = V[:, 2].max() * 1.12 + .02
    if lv is not None: far = max((max(v.co.length for v in p.data.vertices) for p in _sprays(lv)), default=0) if 'place' in lv.modifiers else 0; H = max(H, _places(lv.data)[:, 2].max(initial=0) + far * 1.05)      # a palm's fronds rise over its stem
    cell = H / rows; c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn)); half = int(max(np.abs(V[:, :2]).max() + H * .12, 7 if o.get('species') == 'palm' else 0) / cell) + 2; pic = np.zeros((rows, half * 2), bool)
    def draw(p): x = ((p[:, 0] * c + p[:, 1] * s) / cell + half).astype(int); z = (p[:, 2] / cell).astype(int); ok = (x >= 0) & (x < half * 2) & (z >= 0) & (z < rows); pic[z[ok], x[ok]] = True
    draw(_cloud(o.data, cell, rng, 400000))
    if lv is not None:
        me = lv.data
        if 'place' in lv.modifiers and me.attributes.get('turn'):
            P = _places(me); q = np.empty(len(P) * 4, np.float32); me.attributes['turn'].data.foreach_get('value', q); w, x, y, z = q.reshape(-1, 4).T.astype(float); size = _attr(me, 'size'); pick = _attr(me, 'pick', np.int32); parts = _sprays(lv)
            M = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], 1).reshape(-1, 3, 3) * size[:, None, None]
            for i, p in enumerate(parts):
                pts = _cloud(p.data, cell, rng, 6000); on = np.where(pick % len(parts) == i)[0]
                for j in range(0, len(on), 400): b = on[j:j + 400]; draw((np.einsum('nij,kj->nki', M[b], pts) + P[b, None]).reshape(-1, 3))
        else: draw(_cloud(me, cell, rng, 400000))
    return pic, cell


def _sprays(lv):
    """The twigs that a leaves object places, in the order the nodes pick them (by name)."""
    c = tree_.get_input(lv.modifiers['place'], 'Sprays'); return sorted(c.objects, key=lambda o: o.name)


def crown(tree, turn=0.0):
    """The numbers by which an outline is read: height, width, base (where the crown starts, share of the height), widest (level of the widest
    place in the crown, 0 to 1), sky (share of the crown that light comes through)."""
    pic, cell = outline(tree, turn); rows = np.where(pic.any(1))[0]; top = rows.max() + 1; L = np.array([np.argmax(r) if r.any() else 0 for r in pic]); E = np.array([len(r) - np.argmax(r[::-1]) if r.any() else 0 for r in pic]); wide = (E - L).astype(float); soft = np.convolve(wide, np.ones(9) / 9, 'same')[:top]; most = soft.max(); base = int(np.argmax(soft > most * .28)); inside = np.zeros_like(pic)
    for z in range(base, top): inside[z, L[z]:E[z]] = True
    for x in range(pic.shape[1]):
        z = np.where(pic[base:top, x])[0]; inside[:, x] &= False if not len(z) else (np.arange(len(pic)) >= base + z.min()) & (np.arange(len(pic)) <= base + z.max())
    return dict(height=top * cell, width=most * cell, base=base / top, widest=float(np.argmax(soft[base:]) / max(1, top - base)), sky=1 - float(pic[inside].mean()) if inside.any() else 1.0)


def habit(tree, quiet=False, c=None):
    """Does the tree read as its species? Its height against the tallest that is published, its width against its height as it was grown, how much sky comes through
    the crown, and whether it was scaled as an object, which scales its leaves."""
    o = _wood(tree); sp = o.get('species'); out = []
    if sp not in tree_.SPECIES: return finding.done([note('this object does not say which species it is, so its outline cannot be judged', 'only trees from tree.grow do')], o.name, 'nature_check.habit', quiet)
    c = c or crown(tree); s = tree_.SPECIES[sp]; sx, sy, sz = (abs(x) for x in o.matrix_world.to_scale()); k = (sx + sy) / 2; H = c['height'] * sz; slim = c['width'] * k / H; own = o['width'] / o['height'] if o.get('width') else s['width'] / s['height']
    if H > s['tallest'] * 1.25: out.append(should(f'{H:.0f} m high: the tallest {sp} is about {s["tallest"]:.0f} m', 'check that the scene is in metres; for a bigger look move the camera closer'))
    young = max(0, 1 - H / 3)                                                                                  # a sapling has fewer branches and proportions of its own
    if min(sx, sy) < .7 * max(sx, sy): out.append(should(f'scaled to {sx:.2f} one way and {sy:.2f} the other: a tree squeezed flat', 'give it one scale; tree.grow(species, width=...) makes a narrow one'))
    if not .6 <= sz <= 1.7 and _leaves(tree) is not None: out.append(should(f'scaled to {sz:.2f} of the size it was grown at, and its leaves with it', 'tree.grow(species, height=...) gives a smaller or larger tree with leaves of the real size'))
    if _leaves(tree) is not None and not own * (.6 - .25 * young) <= slim <= own * (1.6 + young): out.append(should(f'{slim:.2f} times as wide as high: this {sp} was grown at {own:.2f}', 'the outline is what a tree is recognised by: scale it evenly, or grow it again'))
    if _leaves(tree) is None or _leaves(tree).get('nature') == 'twigs': return finding.done(out, o.name, 'nature_check.habit', quiet, f'{o.name}: bare, {H:.1f} m high')
    if c['sky'] < .02 and _leaves(tree).get('nature') != 'crown': out.append(should(f'no sky comes through the crown ({c["sky"] * 100:.0f} %): it reads as a solid ball', 'fewer leaves (lai), or fewer clumps so that gaps open between them'))
    if c['sky'] > SKY.get(sp, .18) + .25 * max(0, 1 - H / 8): out.append(should(f'{c["sky"] * 100:.0f} % of the crown is sky: it reads as a sick or a spring tree', 'raise lai, or use a detail nearer to 1; season="winter" if it is meant to be bare'))
    return finding.done(out, o.name, 'nature_check.habit', quiet, f'{o.name}: {H:.1f} m high, {c["width"] * k:.1f} m wide, crown from {c["base"] * 100:.0f} %, sky {c["sky"] * 100:.0f} %')


SKY = {'birch': .5, 'palm': .45}                              # the most sky a leafy crown shows; measured at three seeds: birch .2 (.42 at 5 m high), palm .27, all others .04 to .1


def repeats(objects=None, most=5, quiet=False):
    """The same tree too many times in a scene, or standing the same way round, and ground cover made of too few tufts."""
    bpy.context.view_layer.update(); objs = [o for o in (objects or bpy.context.scene.objects) if o.type == 'MESH']; same = {}; out = []
    for o in objs:
        if o.get('nature') == 'wood': same.setdefault(o.data.name, []).append(o)
        if o.get('nature') == 'cover' and 'place' in o.modifiers and len(_sprays(o)) < 3 and len(o.data.vertices) > 60: out.append(should(f'{len(o.data.vertices):,} plants from {len(_sprays(o))} tuft', 'make at least four with other seeds: the eye finds one shape at once', object=o.name))
    for name, os_ in same.items():
        if len(os_) > most: out.append(should(f'the same tree stands here {len(os_)} times', f'grow {math.ceil(len(os_) / most)} with other seeds and share the places among them', object=os_[0].name))
        turns = sorted(o.matrix_world.to_euler().z % (2 * math.pi) for o in os_); alike = max((sum(abs(a - b) < .09 for b in turns) for a in turns), default=0)
        if alike >= 3: out.append(should(f'{alike} copies of one tree stand the same way round', 'turn each by another angle: tree.copy(t, at, turn=...)', object=os_[0].name))
    return finding.done(out, '', 'nature_check.repeats', quiet, 'no tree or tuft repeats too often')


def _gust(o):
    """(direction, loop, strength) of the wind on an object, or None."""
    m = o.modifiers.get('wind')
    if m is None or not m.show_viewport or m.node_group is None: return None
    v = {k: tree_.get_input(m, k) for k in ('Toward', 'Loop', 'Trunk', 'Leaf')}
    return round(math.degrees(math.atan2(v['Toward'][1], v['Toward'][0]))), int(v['Loop']), round(v['Trunk'], 4), round(v['Leaf'], 4)


def gusts(objects=None, quiet=False):
    """One wind for the whole picture: every plant must lean the same way, and none may stand still, and every loop must fit in the longest."""
    G = [(o, g) for o in (objects or bpy.context.scene.objects) if o.type == 'MESH' and (g := _gust(o))]; out = []
    if G:
        still = [o.name for o in (objects or bpy.context.scene.objects) if o.type == 'MESH' and o.get('nature') and o.visible_get() and _gust(o) is None and not (o['nature'] == 'litter' or 'place' in o.modifiers and all(p.get('nature') in ('litter', 'moss') for p in _sprays(o)))]
        if still: out.append(should(f'{len(still)} plants stand still in the wind: {", ".join(still[:4])}', 'give them all to one call: wind.blow([tree, copy, grass], loop=..., toward=...)', object=still[0]))
        a = G[0][1][0]; off = [o.name for o, g in G if abs((g[0] - a + 180) % 360 - 180) > 40]; loops = sorted({g[1] for _, g in G})
        if off: out.append(should(f'the wind blows {len(off)} of {len(G)} plants another way than {G[0][0].name}', 'give one toward= to all: wind.blow([tree, copy, grass], toward=(1, .25))', object=off[0]))
        if any(loops[-1] % n for n in loops): out.append(should(f'loops of different length in one picture: {", ".join(map(str, loops))} frames', 'one of them jumps when the clip starts again: give one loop= to all'))
    return finding.done(out, '', 'nature_check.gusts', quiet, f'{len(G)} plants in one wind')


def budget(objects=None, faces=None, quiet=False):
    """How many faces the plants have: in memory, and as they would be written to a file with every leaf real. faces: the limit, if there is one."""
    objs = [o for o in (objects or bpy.context.scene.objects) if o.type == 'MESH' and o.get('nature')]; real = held = 0; seen = set(); out = []
    for o in objs:
        if 'place' in o.modifiers and o.data.attributes.get('pick'):
            parts = _sprays(o); n = np.bincount(_attr(o.data, 'pick', np.int32) % len(parts), minlength=len(parts)); real += int(sum(k * len(p.data.polygons) for k, p in zip(n, parts)))
            for p in parts: held += 0 if p.data.name in seen else len(p.data.polygons); seen.add(p.data.name)
        else: real += len(o.data.polygons); held += 0 if o.data.name in seen else len(o.data.polygons); seen.add(o.data.name)
    if faces and real > faces: out.append(must(f'{real:,} faces with every leaf real, over the limit of {faces:,}', 'grow with a smaller detail (.1 has a tenth of the leaves, each larger), or drawn.crown'))
    elif not faces and real > 3e7: out.append(note(f'{real / 1e6:.0f} million faces if the leaves were made real; {held:,} are in memory', 'fine for a render here, not for an export'))
    return finding.done(out, '', 'nature_check.budget', quiet, f'{len(objs)} plants: {held:,} faces in memory, {real:,} with every leaf real')


def level(tree, wanted=None, quiet=False):
    """A drawn tree (drawn.foliage) at the level it is meant for: within the triangle budget of drawn.LEVELS, wood and crown together.
    wanted: 'picture', 'near', 'middle' or 'far'; None takes the level the tree says it is."""
    o = _wood(tree); lv = _leaves(tree); out = []; says = o.get('level')
    if says is None or lv is None: raise ValueError(f'{o.name} is no tree from drawn.foliage')
    wanted = wanted or says
    if wanted not in drawn.LEVELS: raise ValueError(f'wanted={wanted!r}: one of {", ".join(drawn.LEVELS)}')
    have = sum(len(p.vertices) - 2 for x in (o, lv) for p in x.data.polygons); most = drawn.LEVELS[wanted]
    if most and have > most: out.append(must(f'{have:,} triangles in a {wanted} tree, over its budget of {most:,}', f"grow it again and call drawn.foliage(t, material, level='{wanted}'), with fewer masses if you gave many"))
    elif says != wanted: out.append(should(f'this tree was made at level {says!r} and is used as {wanted!r}', f"grow it again and call drawn.foliage(t, material, level='{wanted}')"))
    return finding.done(out, o.name, 'nature_check.level', quiet, f'{o.name}: {have:,} triangles, a {wanted} tree')


def packing(points, quiet=False):
    """Florets of a flat head, (x, y) of each: evenly packed, or fallen apart into spokes as they do when the turn is not 137.5 degrees?"""
    P = np.asarray(points, float)[:, :2]; n = len(P); P = P - P.mean(0); R = np.quantile(np.linalg.norm(P, axis=1), .98); D = np.linalg.norm(P[:, None] - P[None], axis=2); np.fill_diagonal(D, 9e9); inner = np.linalg.norm(P, axis=1) > R * .35; even = float(np.median(D.min(1)[inner]) / (R * math.sqrt(math.pi / n))); out = []
    if even < EVEN: out.append(should(f'the florets stand in spokes: neighbours are {even:.2f} of an even spacing apart, a golden spiral has {GOLD:.2f}', 'turn each by 137.508 degrees, to a tenth: parts.spiral'))
    return finding.done(out, '', 'nature_check.packing', quiet, f'{n} florets, evenly packed ({even:.2f})')


EVEN, GOLD = .75, .9


def wind(tree, loop=96, start=1, quiet=False):
    """The wind on a tree or an object: the frame after the loop must equal the first, something must move, and leaves must stay on their twigs."""
    o = _wood(tree); lv = _leaves(tree); sc = bpy.context.scene; now = sc.frame_current; out = []; things = [x for x in (o, lv) if x is not None]
    def at(f):
        sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); r = []
        for x in things: r.append(_spray_places(x) if 'place' in x.modifiers else _places(x.evaluated_get(dg).data))
        return np.concatenate(r)
    try:
        a, b = at(start), at(start + loop); jump = float(np.linalg.norm(a - b, axis=1).max()); move = max(float(np.linalg.norm(a - at(start + round(loop * k)), axis=1).max()) for k in (.13, .29, .5)); size = max(.02, float(np.ptp(a, axis=0).max()))
        if jump > size * .0005: out.append(must(f'the wind jumps at the loop: frame {start + loop} is {jump * 100:.1f} cm away from frame {start}', 'every layer needs a whole number of swings and the same loop length: wind.blow(t, loop=...) for all plants in the picture'))
        if move < size * .0005: out.append(should('nothing moves', 'call wind.blow on the tree itself, not on a copy made before', check='nature_check.wind'))
        if hasattr(tree, 'wood') or o.get('nature') == 'wood':
            for k in (.25, .6): sc.frame_set(start + round(loop * k)); f = leaves(tree, slack=.03, quiet=True); out += f
    finally: sc.frame_set(now)
    seen = {}; out = [seen.setdefault(f.check + f.severity, f) for f in out if f.check + f.severity not in seen]
    return finding.done(out, o.name, 'nature_check.wind', quiet, f'{o.name}: the wind closes over {loop} frames and moves up to {move * 100:.0f} cm')


def _luma(c): return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def _sky(w):
    """How bright the sky is as a light, or None when it comes from a picture or nodes that cannot be read here."""
    if w is None: return 0.0
    if w.node_tree is None or not getattr(w, 'use_nodes', True): return _luma(w.color)
    out = next((n for n in w.node_tree.nodes if n.type == 'OUTPUT_WORLD' and n.is_active_output), None)
    if out is None or not out.inputs['Surface'].is_linked: return 0.0
    bg = out.inputs['Surface'].links[0].from_node
    if bg.type != 'BACKGROUND' or bg.inputs['Color'].is_linked or bg.inputs['Strength'].is_linked: return None
    return _luma(bg.inputs['Color'].default_value) * bg.inputs['Strength'].default_value


def meadow(objects=None, quiet=False):
    """What a drawn meadow (land.py) needs around it to look as drawn: its paint reads light from one strong sun in Eevee, under a sky no
    brighter than 1, with the view transform Standard; and its rocks stand on the ground. Says nothing about a scene without one."""
    bpy.context.view_layer.update()                          # or what was just made is not seen, and stands where it was
    sc = bpy.context.scene; mine = [o for o in (sc.objects if objects is None else objects) if o.type == 'MESH']; out = []
    paint = [o for o in mine if any(x.material and 'land' in x.material for x in o.material_slots)]
    if paint:
        if sc.render.engine != 'BLENDER_EEVEE': out.append(must(f'the painted meadow is rendered with {sc.render.engine}: every surface comes out in the shade tint', 'Render it with Eevee'))
        suns = [o for o in bpy.context.view_layer.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render and o.data.energy * _luma(o.data.color) * 2 ** o.data.exposure >= 50]
        if not suns: out.append(must('no strong sun lights the painted meadow: it comes out in the shade tint', 'land.sun(direction), or a sun of 50 or more'))
        elif all(o.matrix_world.col[2].z <= 0 for o in suns): out.append(must('the sun of the painted meadow stands below the horizon: everything is in shade', 'land.sun(direction) with a direction above the ground'))
        lamps = [o.name for o in bpy.context.view_layer.objects if o.type == 'LIGHT' and o.data.type != 'SUN' and not o.hide_render and o.data.energy > 0]
        if lamps: out.append(note(f'lamps besides the sun ({", ".join(lamps[:3])}) fill the shadows of the painted meadow', 'hide them from the render'))
        if len(suns) > 1: out.append(should(f'{len(suns)} strong suns: each fills the shadows of the other', 'keep one and hide the rest from the render'))
        sky = _sky(sc.world)
        if sky is None: out.append(note('the sky is made of a picture or nodes, so its brightness is not checked', 'if the shadows of the meadow are missing, it is brighter than 1'))
        elif sky > 1.6: out.append(must(f'the sky lights the painted meadow with {sky:.1f}: its shadows fade, and soon are gone', 'Lower the world to a brightness of 1 or less'))
        if sc.view_settings.view_transform != 'Standard': out.append(should(f'the view transform is {sc.view_settings.view_transform}: the painted colours turn grey', 'Set it to Standard'))
    for o in paint:
        for x in o.material_slots:
            m = x.material
            if not (m and m.get('land') == 'leaf' and m.node_tree.animation_data): continue
            lamps = [d.driver.variables[0].targets[0].id for d in m.node_tree.animation_data.drivers]
            if any(a is None or a.name not in sc.objects for a in lamps): out.append(must('the leaves read a sun that is not in this scene: their light and shade are wrong', "Paint them again here: land.painted('leaf')").of(o.name))
    stones = [o for o in sc.objects if o.type == 'MESH' and o.get('land') in ('rock', 'boulder')]
    for o in mine:
        if o not in stones or not len(o.data.vertices): continue
        grounds = [g for g in sc.objects if g.type == 'MESH' and (g.get('land') == 'ground' or g.name == o.get('on'))]
        got = land.flaws(o.data, float(max(np.ptp(_places(o.data), axis=0).min(), 1e-6))); whole = o.get('stones', 1 if o['land'] == 'boulder' else None)
        if got['open']: out.append(must(f'{got["open"]} edges of this rock are open: its skin has a hole', 'make it again with land.rock or land.boulder, or close the holes').of(o.name))
        if got['thin']: out.append(should(f'{got["thin"]} faces of this rock have almost no width: they shade and bake as dirt', 'make it again, or merge by distance').of(o.name))
        if whole and got['parts'] > whole: out.append(should(f'this rock is in {got["parts"]} loose pieces where {whole} belong', 'make it again, or take out what floats').of(o.name))
        P = _places(o.data); W = np.array(o.matrix_world); B = P[P[:, 2] < P[:, 2].min() + 1e-3 * max(np.ptp(P[:, 2]), 1e-6)] @ W[:3, :3].T + W[:3, 3]
        under = lambda g: land.height(g, B[:, 0], B[:, 1], missing=np.nan)
        if any(np.nanmin(B[:, 2] - h, initial=np.inf) <= .05 for h in (under(s) for s in stones if s != o and s.matrix_world.translation.z < o.matrix_world.translation.z)): continue      # it rests on another rock
        for g in grounds:
            h = under(g)
            if np.isnan(h).all(): continue                   # not over this ground at all
            if np.isnan(h).any(): out.append(note('part of this rock is over the edge of its ground', 'move it in, or make the ground larger').of(o.name))
            air = float(np.nanmax(B[:, 2] - h))
            if air > .05: out.append(should(f'{100 * air:.0f} cm of air under the edge of this rock', 'land.rock(..., on=ground) stands it on the ground').of(o.name))
            break
    return finding.done(out, '', 'nature_check.meadow', quiet)


def check(what=None, faces=None, quiet=False):
    """Everything above that needs no more to be said: branches, leaves, habit, repeats, gusts, budget, meadow. what: a Tree, objects, or nothing for the scene."""
    bpy.context.view_layer.update(); trees = [what] if hasattr(what, 'wood') else [o for o in ([what] if isinstance(what, bpy.types.Object) else what or bpy.context.scene.objects) if hasattr(o, 'wood') or o.get('nature') == 'wood']; out = []; seen, sat, shape, held = set(), set(), {}, None
    if what is None and not any(o.get('nature') for o in bpy.context.scene.objects):
        if any(o.get('land') for o in bpy.context.scene.objects): return meadow(quiet=quiet)
        return finding.done([note('there is no plant made by this skill in the scene', 'nothing was checked')], '', 'nature_check.check', quiet)
    for t in trees:
        o = _wood(t)
        lv = _leaves(t); key = (o.data.name, lv and lv.data.name); thinned = o.get('level') not in (None, 'picture')      # the wood of a tree for a game is cut and reduced: it is no longer read as grown
        if o.data.name not in seen and not thinned: seen.add(o.data.name); out += branches(t, quiet)                     # a copy shares its mesh, so its branches too; but not its size or the place of its leaves
        way = (*key, lv and lv.visible_get(), str([round(x, 3) + 0.0 for r in (o.matrix_world.inverted() @ lv.matrix_world if lv else o.matrix_world) for x in r]) if lv else '', tuple(_gust(x) for x in (o, lv) if x))
        if way not in sat: sat.add(way); held = _all_places() if held is None else held; out += leaves(t, quiet=quiet, held=held)
        if o.get('species') and key not in shape and not thinned: shape[key] = crown(t)
        if not thinned: out += habit(t, quiet, shape.get(key))
    objs = None if what is None else [x for t in trees for x in (_wood(t), _leaves(t)) if x] or ([what] if isinstance(what, bpy.types.Object) else list(what)); return out + repeats(objs, quiet=quiet) + gusts(objs, quiet) + budget(objs, faces, quiet) + meadow(None if what is None else objs + [x for x in (what if isinstance(what, (list, tuple)) else ()) if isinstance(x, bpy.types.Object) and x not in objs], quiet)


if __name__ == '__main__':
    finding.command(check)
