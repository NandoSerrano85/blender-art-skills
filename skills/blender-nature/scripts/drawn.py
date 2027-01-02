"""Trees for cel shading: the crown as a few big masses with a leafy edge, the way a background painter blocks it in. Thousands of small leaves
flicker under a two-tone material; here every leaf on the rim takes the shading of the mass behind it, so light and shadow stay two clean shapes.

    import tree, drawn                                                   # toon.py is in blender-cel-shading
    t = tree.grow('oak', detail=.2); drawn.crown(t, toon.toon('crown', '#6fa644', at=.05)); t.wood.data.materials[0] = toon.toon('bark', '#8a6248')
    toon.ink(t.wood, toon.px(2, t.wood.location))"""
import math
import bpy
import numpy as np
if bpy.app.version < (5, 0): raise RuntimeError(f'drawn.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, noise
import land, parts, tree
from parts import frame, unit


def _groups(P, k, rng, turns=12):
    """Splits places into k heaps by nearness (k-means from spread-out starts)."""
    C = [P[rng.integers(len(P))]]
    for _ in range(k - 1): C.append(P[np.argmax(np.min([np.linalg.norm(P - c, axis=1) for c in C], axis=0))])
    C = np.array(C)
    for _ in range(turns): w = np.linalg.norm(P[:, None] - C[None], axis=2).argmin(1); C = np.array([P[w == i].mean(0) if (w == i).any() else C[i] for i in range(k)])
    return w, C


def _tiers(P, k, rng):
    """A spruce as a stack of skirts: each a cone with a ragged, drooping hem, wide enough for the branches at its level. -> list of (verts, faces, middle)"""
    lo, hi = P[:, 2].min(), P[:, 2].max(); lo += (hi - lo) * .06; out = []; z = lo; gap = (hi - lo) / k * 1.5
    axis = np.median(P[:, :2], axis=0)
    for i in range(k):
        q = P[(P[:, 2] >= z - gap * .5) & (P[:, 2] < z + gap * .6)]; R = np.quantile(np.linalg.norm(q[:, :2] - axis, axis=1), .93) if len(q) > 5 else .1 * (hi - z); top = min(z + gap * 2.0, hi + gap * .35); n = 44; teeth = rng.integers(8, 12); ph = rng.uniform(0, 6.28); V = [(axis[0], axis[1], top)]
        for f in (.28, .62, 1.0, .72):
            for j in range(n):
                a = 2 * math.pi * j / n; tooth = abs(((j * teeth / n + ph) % 1) * 2 - 1); rr = R * f * (1 + (.22 * (tooth - .5) if f == 1.0 else 0)); V.append((axis[0] + rr * math.cos(a), axis[1] + rr * math.sin(a), top - (top - z) * (f ** .8 if f != .72 else .80) - (gap * .28 * tooth if f == 1.0 else 0)))
        F = [(0, 1 + j, 1 + (j + 1) % n) for j in range(n)] + [(1 + r * n + j, 1 + (r + 1) * n + j, 1 + (r + 1) * n + (j + 1) % n, 1 + r * n + (j + 1) % n) for r in range(3) for j in range(n)] + [tuple(1 + 3 * n + j for j in range(n - 1, -1, -1))]; out.append((np.array(V), F, np.array([axis[0], axis[1], z + (top - z) * .25]))); z += (hi - lo) / k * (1.25 - .5 * i / k); 
        if z > hi - gap * .3: break
    return out


def _bare(t, thinner):
    """Takes the twigs off the wood: what is thinner than this (radius, metres) at its foot would only stick out of a drawn crown."""
    me = t.wood.data; n = len(me.vertices); ax = np.empty(n, np.int32); r = np.empty(n, np.float32); me.attributes['axis'].data.foreach_get('value', ax); me.attributes['radius'].data.foreach_get('value', r); top = np.zeros(ax.max() + 1); np.maximum.at(top, ax, r)
    import bmesh
    new = me.copy(); bm = bmesh.new(); bm.from_mesh(new); bm.verts.ensure_lookup_table(); gone = (top[ax] < thinner) | (r < thinner * .45); bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.where(gone)[0]], context='VERTS'); bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0); bm.to_mesh(new); bm.free(); t.wood.data = new; t.facts['wood_faces'] = len(new.polygons)


def crown(t, material, masses=None, leaf=None, edge=1.0, seed=1, name=None):
    """Replaces the leaves of a Tree by one mesh of masses with leaves on it, and takes off the twigs that would stick out. masses: how many (else from the crown's size and habit). leaf: length
    of a drawn leaf in metres (else a 26th of the crown). edge: how many leaves, 1 is a closed ragged edge, 0 bare masses. -> object"""
    if not t.leaves or t.leaves.get('nature') == 'twigs': raise ValueError('this tree has no leaves: grow it in summer or autumn')
    if t.species in ('palm', 'willow', 'birch'): raise ValueError(f'the crown of a {t.species} is fronds or hanging twigs, not masses: give its own leaves a toon material instead')
    rng = np.random.default_rng(seed * 31); me = t.leaves.data; P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3); P = P[rng.permutation(len(P))[:4000]]; s = t.spec; size = max(np.ptp(P[:, 0]), np.ptp(P[:, 2])); name = name or f'{t.wood.name} crown'
    k = masses or {'spruce': 9, 'poplar': 12, 'pine': 9}.get(t.species, 15); bm_parts = parts.Kit(); _bare(t, s['trunk'] * .09)
    if t.species == 'spruce':
        kit, normals = parts.Kit(), []
        L = leaf or size / 30; many = 0
        for V, F, c in _tiers(P, k, rng):
            kit.add(V, F); soft = unit(V - c); normals.append(soft); n = (len(V) - 1) // 4; top = V[0]
            for _ in range(int(edge * 260)):                                                                        # twigs that lie down the skirt and hang over its hem
                j = int(rng.integers(n)); u = rng.random() ** .45; p = V[1 + n + j] * (1 - u) + V[1 + 2 * n + j] * u; d = unit(V[1 + 2 * n + j] - V[1 + n + j]); side = unit(np.cross(d, soft[1 + 2 * n + j])); nrm = np.cross(side, d); nrm = nrm if nrm @ soft[1 + 2 * n + j] > 0 else -nrm
                l = L * rng.uniform(.6, 1.35); v, f = parts.blade(l, l * .36, 'lance', stations=3, fold=.1, droop=.2); kit.add(v, f, at=frame(p + nrm * l * .03, unit(d + side * rng.normal(0, .45) + nrm * rng.uniform(-.05, .3)), nrm)); normals.append(np.repeat(soft[1 + 2 * n + j][None], len(v), 0)); many += 1
        return _finish(t, kit, normals, name, material, many)
    if t.species != 'poplar': k = round(k * 1.5)
    w, C = _groups(P, k, rng); V0, F0 = parts.ball()
    if t.species == 'poplar':                                                                                   # one flame, as wide at each height as the tree is there
        z = np.linspace(P[:, 2].min(), P[:, 2].max(), 26); gap = z[1] - z[0]; mid = np.median(P[:, :2], axis=0); R = np.array([np.quantile(np.linalg.norm(q - mid, axis=1), .9) if len(q) > 3 else gap * .3 for q in (P[abs(P[:, 2] - h) < gap * 1.6][:, :2] for h in z)]); R = np.convolve(np.pad(R, 2, 'edge'), np.ones(5) / 5, 'valid')
        for h, r in zip(z, R): bm_parts.add(V0 * (r, r, gap * 1.5) + (*(mid + rng.normal(0, r * .07, 2)), h), F0)
        C = np.array([(*mid, h) for h in z]); k = 0
    for i in range(k):
        q = P[w == i]
        if len(q) < 4: continue
        r = np.maximum(np.std(q, axis=0) * 1.62 * rng.uniform(.86, 1.16), size * .035); flat = {'pine': .5}.get(t.species, .92); bm_parts.add(V0 * r * (1, 1, flat) + C[i], F0)
    o = bm_parts.object(name, [material]); m = o.modifiers.new('one', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = size / 70; sm = o.modifiers.new('soft', 'SMOOTH'); sm.factor = .5; sm.iterations = 3 if t.species != 'poplar' else 9; dg = bpy.context.evaluated_depsgraph_get(); new = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = new
    V = np.array([v.co[:] for v in new.vertices]); N = np.array([n.vector[:] for n in new.vertex_normals]); mid = V.mean(0); near = np.concatenate([np.linalg.norm(V[a:a + 4000, None] - C[None], axis=2).argmin(1) for a in range(0, len(V), 4000)])
    soft = unit(unit(V - C[near]) * .55 + unit(V - mid) * .45 + N * .35)                                       # shaded as big balls, whatever the small bumps say
    lump = np.array([noise.noise(Vector(v / size * 9)) + .5 * noise.noise(Vector(v / size * 21)) for v in V]); V = V + N * (lump * size * .022)[:, None]        # the masses are not round
    kit = parts.Kit(); kit.add(V, [tuple(p.vertices) for p in new.polygons]); normals = [soft]; L = leaf or size / 26; area = sum(p.area for p in new.polygons); n = int(edge * area / (L * L) * 2.6); shape = 'lance' if t.species == 'pine' else 'ovate'; pick = rng.integers(0, len(V), min(n, 40000))
    for i in pick:                                                                                            # leaves lie like shingles, their tips a little off the mass: seen from the side they make the ragged edge, from the front they vanish in the flat tone
        nrm = N[i]; a = unit(np.cross(nrm, rng.normal(size=3))); d = unit(a + nrm * rng.uniform(.18, .85)); l = L * rng.uniform(.55, 1.25); v, f = parts.blade(l, l * (.66 if shape == 'ovate' else .34), shape, stations=3, fold=.1, droop=.25); kit.add(v, f, at=frame(V[i] - nrm * l * .10, d, nrm)); normals.append(np.repeat(soft[i][None], len(v), 0))
    bpy.data.meshes.remove(o.data); return _finish(t, kit, normals, name, material, len(pick))


LEVELS = {'picture': None, 'near': 60_000, 'middle': 10_000, 'far': 2_500}      # triangles a whole tree (wood and crown) may have. 'picture' is for a render in Blender, every leaf real; the others are for a game
SWAP = {('near', 'middle'): 40.0, ('middle', 'far'): 120.0}  # metres from the camera at which an engine should change the level, for 1080 lines and a 40 degree view
WOOD = {'near': (.09, 6_000), 'middle': (.13, 1_500), 'far': (.30, 160)}      # what is kept of the wood: what is thicker than this share of the trunk, brought down to this many triangles
# leaf cards of the game levels: how many, a card's side as a share of a cluster of the picture tree, bent down its middle or flat, and the dark
# core inside each mass as a share of it ('big' = only inside the large masses)
CARDS = {'near': dict(count=4500, side=.85, bent=True, core=.66, big=False, out=(.9, 1.06), top=1.0), 'middle': dict(count=3900, side=.98, bent=False, core=.64, big=False, out=(.86, 1.0), top=.8), 'far': dict(count=1100, side=1.4, bent=False, core=.6, big=True, out=(.84, .97), top=.8, dim=0.0, lift=.12, lean=.3)}
DEEP = (.12, .8, .38)                      # of the cards: this share stands this far in on its mass and is this much less open, so that a gap between leaves shows darker leaves


def foliage(t, material, masses=None, cards=3000, leaves=12, size=None, seed=1, name=None, twigs=True, full=True, level='picture'):
    """Replaces the leaves of a Tree by clusters of drawn leaves over a few big balls, the way a painted tree in a game is made: every
    leaf is shaded as its place on the ball it sits on, so each mass turns softly from a lit top to a dark underside, with leaves along
    every border. The masses carry smaller ones and the clusters stand in and out of them, so the outline is lumpy, not round. masses:
    how many large balls (about 11). cards: how many clusters; leaves: leaves in each; size: a cluster across, in metres (else most of
    a ball's radius). twigs: every cluster is a sprig, a twig with folded, stalked leaves along it; False is flat leaves in a rosette,
    a third of the faces, for the distance. full: two more layers of leaves inside the outer one, so that a gap shows darker crown
    and no leaf hangs before nothing. The attributes 'open' (0 under a ball, 1 on top) and 'tint' (one value to a cluster) are for the
    material: land.painted('leaf'). level: 'picture' is all of that, for renders in Blender. 'near', 'middle' and 'far' are for a game:
    the same masses, each covered evenly by leaf cards that show a picture of a dozen leaves cut out (land.card_picture), with the normals
    of the mass, a dark core inside and the wood reduced (LEVELS: at most 60,000, 10,000 and 2,500 triangles for the whole tree). A leaf
    paint of land.painted is changed for its card kind here. The same seed gives the same masses at every level, so the crown's outline,
    colours and trunk agree; grow the tree again for each level. cards, leaves, size, twigs and full are of the picture tree. -> object"""
    if level not in LEVELS: raise ValueError(f'level={level!r}: one of {", ".join(LEVELS)}')
    if level != 'picture' and (cards, leaves, size, twigs, full) != (3000, 12, None, True, True): raise ValueError(f"cards, leaves, size, twigs and full are of level='picture'; level={level!r} has its own")
    if not t.leaves or t.leaves.get('nature') == 'twigs': raise ValueError('this tree has no leaves: grow it in summer or autumn')
    if t.species in ('palm', 'willow', 'birch', 'spruce', 'poplar'): raise ValueError(f'the crown of a {t.species} is not a heap of round masses: use drawn.crown, or give its own leaves a flat material')
    def real(x): return isinstance(x, (int, float, np.integer, np.floating))
    if not (real(seed) and math.isfinite(seed) and seed == int(seed)): raise ValueError(f'seed={seed!r}: a whole number is wanted')
    seed = int(seed)
    def whole(x):
        try: return float(x) == int(x) >= 1
        except (TypeError, ValueError, OverflowError): return False
    if not all(whole(x) for x in (cards, leaves, *(() if masses is None else (masses,)))) or (size is not None and not (real(size) and 0 < size < math.inf)): raise ValueError(f'cards={cards}, leaves={leaves} and masses={masses} one or more, size={size} in metres above 0')
    if t.leaves.get('nature') == 'crown': raise ValueError('this tree has a drawn crown already, which would be read as its leaves: grow it again')
    if masses is not None and masses > 100: raise ValueError(f'masses={masses} is more balls than a crown is made of: about 11, at most 100')
    rng = np.random.default_rng((seed * 37 + 1) % 2**63); me = t.leaves.data; P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3); P = P[rng.permutation(len(P))[:4000]]; span = max(np.ptp(P[:, 0]), np.ptp(P[:, 2])); mid = P.mean(0)
    w, C = _groups(P, int(masses or 11), rng); keep = [i for i in range(len(C)) if (w == i).sum() >= 4]
    if not keep: raise ValueError(f'masses={masses} is more balls than the leaves can fill: about 11 makes a crown')
    _bare(t, t.spec['trunk'] * (.09 if level == 'picture' else WOOD[level][0])); leaves = int(leaves)
    if level != 'picture': _lighter(t, WOOD[level][1])
    R = np.array([np.maximum(np.std(P[w == i], axis=0) * 2.0 * rng.uniform(.85, 1.2), span * .09) * (1, 1, .8) for i in keep]); C = C[keep]; lumps = []
    for c, r in zip(C, R):                                                                                       # no mass is a ball: each carries two smaller ones, up and outward
        for _ in range(2): d = unit(rng.normal(size=3) + unit(c - mid) * 1.2 + (0, 0, .5)); lumps.append((c + r * d * .75, r * rng.uniform(.45, .65)))
    big = len(C); C = np.vstack([C, [c for c, _ in lumps]]); R = np.vstack([R, [r for _, r in lumps]]); S = size or .8 * float(np.median(R[:, 0]))
    if level != 'picture': return _carded(t, material, level, C, R, big, mid, S, seed, name or f'{t.wood.name} foliage')
    kit = parts.Kit(); normals, opens, tints, of = [], [], [], []; V0, F0 = parts.ball(2)
    for i, (c, r) in enumerate(zip(C, R)): v = V0 * r * (.56 if full else .74) + c; kit.add(v, F0); normals.append(unit(unit(v - c) * .6 + unit(v - mid) * .4)); opens.append(np.full(len(v), -.5)); tints.append(np.zeros(len(v))); of.append(np.full(len(v), i))      # a dark inside, so that no sky shows through a gap
    share = R[:, 0] * R[:, 1] + R[:, 0] * R[:, 2] + R[:, 1] * R[:, 2]; share = share / share.sum(); made = 0
    shade = _shader(C, R, mid)
    onto = lambda at, i, far: C[i] + R[i] * unit((at - C[i]) / R[i]) * far      # back onto the ball: a sprig laid straight would leave its curve, and its ends would hang in the air
    for _ in range(int(cards)):
        i = rng.choice(len(C), p=share); d = unit(rng.normal(size=3)); p = C[i] + R[i] * d; inside = (((p - C) / R) ** 2).sum(1) < .9; inside[i] = False
        if inside.any(): continue                                                                               # hidden in another ball
        before = kit.n; nrm = unit(d / R[i]); a = unit(np.cross(nrm, rng.normal(size=3))); b = np.cross(nrm, a); tint = rng.random(); made += 1; j = np.arange(leaves); q = 2.39996 * j + rng.uniform(0, .6, leaves); far = rng.uniform(.93, 1.06)
        if twigs:                                                                                               # a sprig: a twig that lies along the ball, with its leaves left and right of it
            at = onto(p + np.outer(np.linspace(-1, 1, leaves), a * S * .5), i, far + rng.uniform(-.015, .025, leaves)[:, None]); side = np.where(j % 2, 1.0, -1.0); out = unit(a[None] * rng.uniform(.35, .9, leaves)[:, None] + b[None] * (side * rng.uniform(.6, 1.0, leaves))[:, None])
        else: out = a[None] * np.cos(q)[:, None] + b[None] * np.sin(q)[:, None]; at = onto(p + out * (S * .5 * np.sqrt((j + .5) / leaves))[:, None], i, far + rng.uniform(-.02, .03, leaves)[:, None])
        soft, op = shade(at, i)
        if twigs:
            had = kit.n; kit.tube(np.vstack([onto(at[:1], i, far - .10), onto(at[[0, leaves // 2, -1]], i, far - .012)]), [S * .022, S * .016, S * .011, S * .004], 4); more = kit.n - had      # the twig comes out of the crown: nothing hangs from nothing
            normals.append(np.repeat(soft[leaves // 2][None], more, 0)); opens.append(np.full(more, op.min() - .25)); tints.append(np.full(more, tint))
        for x in range(leaves):                                                                                # tips a little off the ball: from the side they are the leafy edge
            l = S * rng.uniform(.20, .32); here = unit((at[x] - C[i]) / R[i] ** 2)
            v, f = parts.blade(l, l * rng.uniform(.5, .68), 'ovate', stations=4, fold=rng.uniform(.22, .42), droop=rng.uniform(.05, .5), stalk=l * .14) if twigs else parts.blade(l, l * .62, 'ovate', stations=3, fold=.12, droop=.2)      # a leaf with a stalk, folded along its rib and bent down toward the tip
            M = frame(at[x], unit(out[x] + here * rng.uniform(.05, .45)), here); kit.add(v, f, at=M); opens.append(np.full(len(v), op[x])); tints.append(np.full(len(v), tint))
            normals.append(unit(soft[x][None] + np.sign(v[:, :1]) * M[:3, 0][None] * (.28 if twigs else 0)))      # the two halves of a folded leaf catch the light differently: that is what shows the rib
        for deep in ((.84, 7), (.70, 5)) if full else ():                                                       # and leaves behind the leaves: what shows through a gap is more crown, darker, not a smooth ball and not the sky
            k2 = deep[1]; q2 = rng.uniform(0, 6.28, k2); o2 = a[None] * np.cos(q2)[:, None] + b[None] * np.sin(q2)[:, None]; at2 = onto(p + o2 * (S * .55 * np.sqrt(rng.random(k2)))[:, None], i, deep[0] + rng.uniform(-.03, .03, k2)[:, None]); s2, op2 = shade(at2, i)
            for x in range(k2):
                l = S * rng.uniform(.26, .38); here = unit((at2[x] - C[i]) / R[i] ** 2); v, f = parts.blade(l, l * .66, 'ovate', stations=3, fold=.15, droop=.2); kit.add(v, f, at=frame(at2[x], unit(o2[x] + here * rng.uniform(0, .3)), here))
                normals.append(np.repeat(s2[x][None], len(v), 0)); opens.append(np.full(len(v), op2[x] - .18 - .5 * (1 - deep[0]))); tints.append(np.full(len(v), tint))
        of.append(np.full(kit.n - before, i))
    return _marked(_finish(t, kit, normals, name or f'{t.wood.name} foliage', material, made * leaves), opens, tints, of, 'picture')


def _shader(C, R, mid):
    """-> shade(points, mass) of a crown of balls (centres C, radii R): every leaf is shaded as its place on its ball, and darker in the
    folds between two balls. -> the normals and 'open'"""
    others = np.ones(len(C), bool)
    def shade(at, i):
        own = unit((at - C[i]) / R[i] ** 2); others[:] = True; others[i] = False; gap = np.sqrt((((at[:, None] - C[None, others]) / R[None, others]) ** 2).sum(2)).min(1) if others.any() else np.full(len(at), 9.0)
        return unit(own * .55 + unit(at - mid) * .45), np.clip(.5 + .5 * own[:, 2], 0, 1) * (.3 + .7 * np.clip((gap - .8) / .55, 0, 1))
    return shade


def _marked(o, opens, tints, of, level):
    """The attributes of a drawn crown: 'open' and 'tint' for the paint, 'mass' for an engine (which ball a leaf belongs to)."""
    for key, val in (('open', opens), ('tint', tints)): o.data.attributes.new(key, 'FLOAT', 'POINT').data.foreach_set('value', np.concatenate(val).astype(np.float32))
    o.data.attributes.new('mass', 'INT', 'POINT').data.foreach_set('value', np.concatenate(of).astype(np.int32)); o['level'] = level; o.parent['level'] = level; return o


def _lighter(t, most):
    """The wood of a tree brought down to about `most` triangles: the same trunk and limbs, in fewer faces."""
    have = sum(len(p.vertices) - 2 for p in t.wood.data.polygons)
    if have <= most: return
    o = bpy.data.objects.new('lighter', t.wood.data); bpy.context.scene.collection.objects.link(o)
    try:
        m = o.modifiers.new('less', 'DECIMATE'); m.ratio = most / have; bpy.context.view_layer.update(); new = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    finally: bpy.data.objects.remove(o)
    old = t.wood.data; name = old.name; t.wood.data = new; t.facts['wood_faces'] = len(new.polygons)
    if not old.users: bpy.data.meshes.remove(old); new.name = name


def _trim(t, C, R):
    """Cuts the ends of limbs that would stick out between the few cards of a tree seen from far: wood above the under side of the
    crown that is not deep inside a mass. The trunk below stays."""
    import bmesh
    new = t.wood.data.copy(); bm = bmesh.new(); bm.from_mesh(new); P = np.array([v.co for v in bm.verts]); q = (((P[:, None] - C[None]) / R[None]) ** 2).sum(2).min(1); under = (C[:, 2] - R[:, 2]).min(); gone = (P[:, 2] > under + .5 * R[:, 2].min()) & (q > .1)
    bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.nonzero(gone)[0]], context='VERTS'); bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if len(e.link_faces) == 1], sides=0); bm.to_mesh(new); bm.free()
    old = t.wood.data; name = old.name; t.wood.data = new; t.facts['wood_faces'] = len(new.polygons)
    if not old.users: bpy.data.meshes.remove(old); new.name = name


def _carded(t, material, level, C, R, big, mid, S, seed, name):
    """The crown of a game level on the masses of the picture tree, shaded by the same rule: leaf cards spread evenly over what can be seen of
    each mass and a little past it, each with a random lean so that the outline stays leafy, and a low ball inside so that none shows through."""
    how = CARDS[level]; level == 'near' or _trim(t, C, R); rng = np.random.default_rng((seed * 1009 + 17 + len(level)) % 2**63); kit = parts.Kit(); normals, opens, tints, of, uvs = [], [], [], [], []; shade = _shader(C, R, mid)
    if material is not None and material.get('land') == 'leaf' and not material.get('card'): material = land.card_of(material)
    def add(v, f, i, n, op, tint, uv): kit.add(v, f); normals.append(n); opens.append(op); tints.append(np.full(len(v), tint)); of.append(np.full(len(v), i)); uvs.append(uv)
    V0, F0 = parts.ball(1); ball = sum(len(f) - 2 for f in F0); each = 4 if how['bent'] else 2
    inner = sorted(range(big if how['big'] else len(C)), key=lambda i: -float(np.prod(R[i])))[:max(LEVELS[level] // 3 // ball, 1)]      # many masses: only the largest get a dark ball
    count = min(how['count'], (LEVELS[level] - sum(len(p.vertices) - 2 for p in t.wood.data.polygons) - ball * len(inner)) // each)
    for i in inner:
        v = V0 * R[i] * how['core'] + C[i]; n, op = shade(v, i); add(v, F0, i, n, op - how.get('dim', .45), .2, np.tile(land.CARD_SOLID, (len(v), 1)))      # the inside of a crown is darker than its leaves
    def around(n): z = 1 - (2 * np.arange(n) + 1) / n; a = 2.39996 * np.arange(n); w = np.sqrt(1 - z * z); return np.column_stack([w * np.cos(a), w * np.sin(a), z])
    def open_to_see(i, d): p = C[i] + R[i] * d; q = (((p[:, None] - C[None]) / R[None]) ** 2).sum(2); q[:, i] = 9.0; return (q >= .8).all(1)
    seen = np.array([open_to_see(i, around(200)).mean() for i in range(len(C))]); weight = (R[:, 0] * R[:, 1] + R[:, 0] * R[:, 2] + R[:, 1] * R[:, 2]) * seen; share = weight / weight.sum()
    for i in range(len(C)):
        want = int(max(count, 0) * share[i])
        if not want: continue
        m = max(want, int(math.ceil(want / max(seen[i], .05)))); turn = np.linalg.qr(rng.normal(size=(3, 3)))[0]; d = around(m) @ turn.T + rng.normal(0, .6 / math.sqrt(m), (m, 3)); d /= np.linalg.norm(d, axis=1)[:, None]; d = d[open_to_see(i, d)]; d = d[rng.permutation(len(d))[:want]]
        for x in d:
            deep = rng.random() < DEEP[0]; p = C[i] + R[i] * x * (DEEP[1] if deep else rng.uniform(*how['out'])); nc = unit(unit(x / R[i]) + rng.normal(0, how.get('lean', .42), 3)); top = how['top'] if x[2] > .45 else 1.0; a = unit(np.cross(nc, rng.normal(size=3))); b = np.cross(nc, a); s = S * how['side'] * top * rng.uniform(.82, 1.18); k = int(rng.integers(4))
            if how['bent']: grid = np.array([(-.5, -.5), (0, -.5), (.5, -.5), (-.5, .5), (0, .5), (.5, .5)]); F = [(0, 1, 4, 3), (1, 2, 5, 4)]; lift = (.25 - np.abs(grid[:, 0])) * .3
            else: grid = np.array([(-.5, -.5), (.5, -.5), (-.5, .5), (.5, .5)]); F = [(0, 1, 3, 2)]; lift = np.zeros(4)
            v = p + s * (grid[:, :1] * a + grid[:, 1:] * b + lift[:, None] * nc); n, op = shade(v, i)
            add(v, F, i, unit(n + rng.normal(0, .22, 3)), op + rng.normal(0, .1) + how.get('lift', 0) - (DEEP[2] if deep else 0), rng.random(), (grid + .5) * .5 + (k % 2 * .5, k // 2 * .5))
    o = _finish(t, kit, normals, name, material, len(kit.f))
    uv = np.concatenate(uvs).astype(np.float32); lv = np.empty(len(o.data.loops), np.int32); o.data.loops.foreach_get('vertex_index', lv); o.data.uv_layers.new(name='picture').data.foreach_set('uv', uv[lv].ravel())
    return _marked(o, opens, tints, of, level)


def trunk(t, depth=.6, plates=None, roots=5, flare=.45, seed=1):
    """Models the bark of the trunk and the thick limbs of a Tree, where a drawn tree is seen from near by: plates that run along the
    wood with furrows between them, broken across every so often, and roots that spread at the foot. The wood gets four times the
    points where it is thick. depth: how deep the furrows are cut, 0 none. plates: how many go round the trunk (else one about every
    11 cm). roots: how many ridges run out at the foot, 0 none; flare: how far they spread. The attribute 'furrow' (0 on the crown of
    a plate, 1 in a furrow) and 'barked' are for land.painted('bark'), which then paints exactly what is modelled. -> the wood"""
    import bmesh
    if t.wood.get('level', 'picture') != 'picture': raise ValueError(f"this tree is at level {t.wood['level']!r}: bark is modelled on the picture tree only, whose faces a game does not pay for")
    def real(x): return isinstance(x, (int, float, np.integer, np.floating)) and math.isfinite(x)
    if not (all(real(x) for x in (depth, flare, roots, seed)) and 0 <= depth <= 3 and 0 <= flare <= 3 and roots == int(roots) >= 0 and seed == int(seed) and (plates is None or (real(plates) and plates == int(plates) and 3 <= plates <= 400))):
        raise ValueError(f'depth={depth} and flare={flare} 0 or more and at most 3, roots={roots} a whole number from 0, plates={plates} None, or three or more (at most 400), seed={seed} a whole number')
    if 'furrow' in t.wood.data.attributes: raise ValueError('the bark of this tree is modelled already')
    me = t.wood.data.copy(); bm = bmesh.new(); bm.from_mesh(me); rad = bm.verts.layers.float['radius']; grain = bm.verts.layers.float_vector['grain']; axis = bm.verts.layers.int['axis']; top = max(v[rad] for v in bm.verts); thick = top * .28
    stem = max(bm.verts, key=lambda v: v[rad])[axis]; faces = [f for f in bm.faces if all(v[rad] > thick for v in f.verts)]; bmesh.ops.subdivide_edges(bm, edges=list(dict.fromkeys(e for f in faces for e in f.edges)), cuts=3, use_grid_fill=True)
    furrow, barked = bm.verts.layers.float.new('furrow'), bm.verts.layers.float.new('barked'); n = int(plates or max(7, round(2 * math.pi * top / .11))); high = max(v.co.z for v in bm.verts); foot = .10 * high; turn = seed * 1.7
    for v in bm.verts:                                       # the roots first: the foot of the trunk spreads, more along a few ridges
        if roots and v[axis] == stem and v.co.z < foot and v[rad] > thick:
            g = v[grain]; r = math.hypot(g.x, g.y) or 1e-9; w = (1 - max(v.co.z, 0) / foot) ** 2; ridge = max(0.0, math.cos(roots * math.atan2(g.y, g.x) + turn)) ** 2; v.co.x += g.x / r * v[rad] * flare * w * (.3 + 1.1 * ridge); v.co.y += g.y / r * v[rad] * flare * w * (.3 + 1.1 * ridge)
    bm.normal_update(); step = lambda x, a, b: min(1.0, max(0.0, (x - a) / (b - a))) ** 2 * (3 - 2 * min(1.0, max(0.0, (x - a) / (b - a))))
    for v in bm.verts:
        r = v[rad]
        if r <= thick: continue
        g = v[grain]; along = g.z + 31.7 * v[axis]; x = math.atan2(g.y, g.x) / (2 * math.pi) * n + 1.5 * noise.noise(Vector((along * .55, seed, 5.0 + v[axis]))) + .35 * noise.noise(Vector((along * 2.3, seed + 9.0, v[axis])))      # the ridges wander as they climb
        plate = math.floor(x); rnd = lambda k: .5 + .5 * noise.noise(Vector((plate * 12.9898 + k * 3.7, k * 78.233 + v[axis], seed + .5))); c = abs((x % 1) - .5) * 2; run = along / (.5 + 1.3 * rnd(1)) + 7 * rnd(2) + .3 * (x % 1 - .5)      # every plate has a length of its own, from half a metre to nearly two, and ends on a slant
        gone = rnd(3 + math.floor(run)) < .55; across = abs((run % 1) - .5) * 2 if gone else 0.0; edge = .50 + .16 * noise.noise(Vector((along * 2.9, plate, seed)))      # not every plate breaks, and a furrow is wide in one place and narrow in another
        fur = max(step(c, edge, edge + .34), .8 * step(across, .88, .99)); v.co += v.normal * (depth * .09 * r * (.45 * (1 - c) - fur) * step(r, thick, thick * 1.5)); v[furrow] = fur; v[barked] = step(r, thick, thick * 1.5)
    bm.to_mesh(me); bm.free(); me.update(); old = t.wood.data; t.wood.data = me; t.facts['wood_faces'] = len(me.polygons)
    if not old.users: bpy.data.meshes.remove(old)
    return t.wood


def _finish(t, kit, normals, name, material, count):
    done = kit.object(name, [material], link=False); done.data.normals_split_custom_set_from_vertices(np.concatenate(normals).tolist()); o = done
    for c in t.leaves.users_collection: c.objects.link(o)
    me = o.data                                                                                                  # so that the wind can move it: one limb to a mass
    for key, val in (('limb', np.zeros(len(me.vertices))), ('reach', np.zeros(len(me.vertices)))): a = me.attributes.new(key, 'FLOAT', 'POINT'); a.data.foreach_set('value', val)
    o.parent = t.wood; o['nature'] = 'crown'; leaves = t.leaves; w = t.wood.modifiers.get('wind')
    if w:
        n = o.modifiers.new('wind', 'NODES'); n.node_group = w.node_group
        for i in w.node_group.interface.items_tree:
            if getattr(i, 'in_out', '') == 'INPUT' and i.name != 'Geometry': tree.set_input(n, i.name, tree.get_input(w, i.name))
    t.leaves = o; bpy.data.objects.remove(leaves); t.facts.update(leaf_faces=len(me.polygons), leaves=count, sprays=0); return o
