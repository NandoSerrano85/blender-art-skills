"""Trees by species, in metres: a skeleton grown the way that species grows, wood as thick as the crown asks for, and leaves on real twigs.

    import tree
    t = tree.grow('oak', seed=3)                    # t.wood and t.leaves, two objects; t.facts says what was built
    t = tree.grow('birch', height=14, season='autumn'); tree.copy(t, (12, 4, 0), turn=70, scale=.9)
    tree.grow('beech', form='wood')                 # as it grows among others: narrow, on a long clean trunk
    drawn.crown(t, toon_material)                   # drawn.py: the crown as a few masses with a leafy edge, for cel shading

Leaves are not loose: a leaf sits on a twig, and one twig with its leaves (a "spray") is placed some thousands of times by Geometry Nodes.
So a crown can have as many leaves as the real one and still be small in memory. realize() makes plain mesh of it for a game."""
import math
import bpy
import numpy as np
if bpy.app.version < (5, 0): raise RuntimeError(f'tree.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import green, parts
from parts import Kit, frame, turned, unit

# height, trunk (thickness at 1.3 m), width: of the whole crown, all in metres for a grown tree. base: where the crown starts, share of the height.
# way: 'fill' (limbs fill a crown), 'leader' (one stem with side branches), 'palm'. widest: level of the widest place, share of the crown.
# tallest: the most that references/botany.md gives. n: how thickness adds up at a fork (2 = the cut areas). leaf: outline, length, width, arrangement. lai: leaf area over the ground it shades.
SPECIES = {
    'oak': dict(way='fill', height=17, tallest=20, trunk=1.2, width=17.5, base=.17, widest=.36, low=2.2, high=2.4, lead=.34, crook=.8, up=.02, clumps=17, clump=.20, n=2.25, bark='oak', green='#4a6120',
                leaf=dict(shape='oak', length=.11, width=.075, stalk=.003, lobes=4, sit='alternate'), lai=5.0, spray=.30),
    'beech': dict(way='fill', height=20, tallest=30, trunk=1.0, width=15, base=.06, widest=.36, low=2.4, high=2.3, lead=.58, crook=.25, up=.45, clumps=70, clump=.15, n=2.2, bark='beech', green='#4c6a22',
                  leaf=dict(shape='ovate', length=.08, width=.052, stalk=.01, sit='alternate'), lai=6.0, spray=.34),
    'maple': dict(way='fill', height=18, tallest=30, trunk=.75, width=16.5, base=.21, widest=.50, low=2.0, high=2.0, lead=.60, crook=.15, up=.32, clumps=70, clump=.15, n=2.2, bark='maple', green='#526f26',
                  leaf=dict(shape='palm', length=.12, width=.15, stalk=.11, sit='opposite'), lai=6.5, spray=.30),
    'cherry': dict(way='fill', height=8, tallest=12, trunk=.42, width=10, base=.22, widest=.62, low=1.25, high=2.6, lead=.20, crook=.35, up=.05, clumps=30, clump=.15, n=1.95, bark='cherry', green='#586f2a',
                   leaf=dict(shape='ovate', length=.09, width=.045, stalk=.015, sit='alternate'), lai=4.0, spray=.30),
    'pine': dict(way='fill', height=24, tallest=35, trunk=.70, width=13, base=.50, widest=.60, low=1.3, high=3.6, lead=.88, crook=.45, up=.0, clumps=12, clump=.25, flat=.36, kill=1.7, n=2.2, bark='pine', green='#35573f',
                 leaf=dict(shape='needles', length=.045, width=.0016, sit='bundles'), lai=4.2, spray=.34),
    'birch': dict(way='leader', height=18, tallest=25, trunk=.30, width=7.0, base=.20, widest=.28, low=1.5, high=1.5, angle=(62, 28), bend=-.15, every=.24, crook=.10, hang=(.5, 1.6), n=2.0, bark='birch', green='#5f8a2c',
                  leaf=dict(shape='triangle', length=.055, width=.042, stalk=.02, sit='alternate'), lai=6.5, spray=.28),
    'poplar': dict(way='leader', height=25, tallest=30, trunk=.75, width=4.2, base=.04, widest=.42, low=4.5, high=1.35, angle=(30, 14), bend=.75, every=.14, crook=.03, n=2.1, bark='poplar', green='#4a7327',
                   leaf=dict(shape='diamond', length=.065, width=.065, stalk=.045, sit='alternate'), lai=24, spray=.32),
    'willow': dict(way='fill', height=14, tallest=25, trunk=.85, width=13, base=.30, widest=.55, low=1.6, high=2.4, lead=.26, crook=.35, up=.10, clumps=34, clump=.20, hang=(2.5, 8.0), n=2.1, bark='willow', green='#7c9a35',
                   leaf=dict(shape='lance', length=.12, width=.014, stalk=.004, sit='alternate'), lai=4.0, spray=.45),
    'spruce': dict(way='leader', height=28, tallest=55, trunk=.60, width=10, base=.07, widest=.05, low=2, high=1.12, angle=(98, 50), bend=.75, sag=.55, every=.85, whorl=6, crook=.01, n=2.1, bark='spruce', green='#26482c',
                   leaf=dict(shape='needles', length=.022, width=.0015, sit='round'), lai=9.0, spray=.55),
    'palm': dict(way='palm', height=15, tallest=30, trunk=.32, width=9, base=.9, crook=.12, fronds=26, frond=5.0, n=2, bark='palm', green='#55812f', leaf=dict(shape='leaflet', length=.75, width=.045, sit='alternate'), lai=2, spray=5.0),
}
FORMS = {('beech', 'wood'): dict(height=30, trunk=.65, width=9, base=.50, lead=.72, up=.3, widest=.55, clumps=60, kill=1.35, lai=11), ('oak', 'wood'): dict(height=20, trunk=.5, width=8, base=.45, lead=.70, up=.2, crook=.3, clumps=34, lai=10),
         ('pine', 'open'): dict(height=17, base=.40, width=11, lead=.62, clumps=18), ('spruce', 'wood'): dict(base=.55, height=32, width=6)}
SEASONS = {'autumn': {'oak': '#a8702a', 'beech': '#b9692a', 'maple': '#d9961c', 'cherry': '#c4512a', 'birch': '#d9b02c', 'poplar': '#d6b22f', 'willow': '#c2b03c'}, 'blossom': {'cherry': '#f6c9d6'}}


class Tree:
    """What grow() gives back. wood, leaves: objects (in winter leaves holds the bare twigs; None with leaves=False). sprays: the twigs that are placed, hidden. facts: numbers for a report."""
    def __init__(self, **k): self.__dict__.update(k)
    @property
    def objects(self): return [o for o in (self.wood, self.leaves) if o]


# --- skeleton: P (places), up (number of the parent, -1 at the foot)
def _profile(u, s):
    """Half the crown's width at u (0 its foot, 1 its top), as a share of the widest place."""
    w = s['widest']; u = np.clip(u, 0, 1); a = np.where(u < w, (w - u) / max(w, 1e-6), (u - w) / (1 - w))
    return np.where(u < w, np.maximum(0, 1 - np.minimum(a, 1) ** s['low']) ** .5, np.maximum(0, 1 - a) if s['way'] == 'leader' and s['high'] < 1.2 else np.maximum(0, 1 - a ** s['high']) ** (.5 if s['high'] > 1.6 else .8))


def _targets(s, rng, count):
    """Points that pull the limbs: in clumps that sit on the crown's surface, with a thin filling behind them."""
    H, B, R = s['height'], s['base'] * s['height'], s['width'] / 2; C = H - B; n = s['clumps']; flat = s.get('flat', .8); size = s['clump'] * s['width']
    k = np.arange(n) + .5; z = (k / n) ** .8; az = np.radians(parts.GOLDEN) * k + rng.uniform(-.35, .35, n); rad = _profile(z, s) * R
    inset = rng.uniform(.55, 1.0, n) if s.get('flat') else rng.uniform(.80, 1.06, n); r = np.maximum(0, rad * inset - size * .55)
    top = np.stack([r * np.cos(az), r * np.sin(az), B + z * C - size * flat * .55 * np.clip((z - .5) * 2, 0, 1)], 1); own = rng.uniform(.75, 1.25, n) * size
    i = rng.integers(0, n, count); d = unit(rng.normal(size=(count, 3))) * (rng.uniform(.15, 1, count) ** (1 / 2.2))[:, None]; pts = top[i] + d * own[i, None] * np.array([1, 1, flat])
    m = count // 6 if not s.get('flat') else 0; zz = rng.uniform(0, 1, m); aa = rng.uniform(0, 2 * math.pi, m); rr = _profile(zz, s) * R * rng.uniform(.3, .95, m) ** .5
    pts = np.concatenate([pts, np.stack([rr * np.cos(aa), rr * np.sin(aa), B + zz * C], 1)]); h = np.hypot(pts[:, 0], pts[:, 1]); u = (pts[:, 2] - B) / C
    keep = (pts[:, 2] < H) & (pts[:, 2] > max(.9, B - size * .4)) & (h < np.maximum(_profile(np.clip(u, .04, .985), s) * R, size * .45) * 1.14); return pts[keep], top


def _stem(s, rng, top, step):
    """The trunk: straight if crook is 0, else it leans and corrects itself."""
    n = max(3, int(top / step)); k = np.arange(n + 1) / n; H = s['height']; a, b = rng.uniform(0, 2 * math.pi, 2); amp = s['crook'] * .045 * H
    x = amp * (np.sin(k * 2.3 * math.pi + a) - math.sin(a)) * .5 * k ** .5 + amp * .35 * np.sin(k * 6.1 * math.pi + b) * k; y = amp * (np.sin(k * 1.9 * math.pi + b) - math.sin(b)) * .5 * k ** .5 + amp * .35 * np.sin(k * 5.3 * math.pi + a) * k
    return np.stack([x, y, k * top], 1)


def _fill(s, rng):
    """Space colonisation: every target pulls the nearest branch end; a target that is reached is gone. Twice: a few far targets, the middles
    of the clumps, make the big limbs; then thousands of near ones make the branches on them. In one go all limbs would leave one point, a broom."""
    H = s['height']; step = H / 75; kill = step * s.get('kill', 2.3); size = s['clump'] * s['width']; vol = s['clumps'] * 4.2 * size ** 3 * s.get('flat', .8) * .55; A, top = _targets(s, rng, int(np.clip(3.0 * vol / kill ** 3, 1500, 9000)))
    P = _stem(s, rng, s['lead'] * H, step); up = list(np.arange(len(P)) - 1); low = int(len(P) * min(.92, s['base'] * .85 / s['lead'])); P = list(P); old = {}
    for A, kill, pull, wild in ((top, max(kill, size * .45), s['up'] * .5, .16 * s['crook'] + .03), (A, kill, s['up'], .10 * (1 + s['crook']))):
        start = np.array(P[low:]); D = np.linalg.norm(A[:, None] - start[None], axis=2); near = D.argmin(1) + low; dist = D.min(1)
        for _ in range(400):
            if not len(A): break
            X = np.array(P); d = unit(A - X[near]); S = np.zeros((len(P), 3)); np.add.at(S, near, d); w = np.unique(near); g = unit(S[w]) + (0, 0, pull) + rng.normal(size=(len(w), 3)) * wild
            heading = X[w] - X[np.maximum(0, np.array(up)[w])]; g = unit(unit(g) + .45 * unit(heading)); first = len(P); ok = []
            for i, q in zip(w, X[w] + g * step):
                c = old.setdefault(i, [])
                if len(c) > 3 or any(np.linalg.norm(q - P[j]) < step * .35 for j in c): continue     # the same place again: two targets pull it to and fro
                c.append(len(P)); P.append(q); up.append(int(i)); ok.append(q)
            if not ok:
                far = dist > dist.min() + 1e-9; A, near, dist = A[far], near[far], dist[far]; continue
            E = np.linalg.norm(A[:, None] - np.array(ok)[None], axis=2); j = E.argmin(1); e = E.min(1); closer = e < dist; near = np.where(closer, j + first, near); dist = np.minimum(dist, e)
            stay = dist > kill; A, near, dist = A[stay], near[stay], dist[stay]
    return np.array(P), np.array(up)


def _leader(s, rng):
    """A stem with side branches by rule. Each side branch carries twigs left and right, in one plane."""
    H, B, R = s['height'], s['base'] * s['height'], s['width'] / 2; step = .30; trunk = _stem(s, rng, H, step); P = list(trunk); up = list(np.arange(len(trunk)) - 1); zs = trunk[:, 2]; az = rng.uniform(0, 6.28); whorl = s.get('whorl', 1)
    def branch(at, d, length, bend, sag, seg):
        n = max(2, int(length / seg)); i = at; p = np.array(P[at]); d = unit(d); ids = []
        for k in range(n):
            u = (k + 1) / n; d = unit(d + np.array([0, 0, 1.0]) * (bend * u - sag * (1 - u)) / n * 2 + rng.normal(size=3) * .05); p = p + d * length / n; p[2] = max(p[2], .25)
            P.append(p); up.append(i); i = len(P) - 1; ids.append(i)
        return ids
    z = B + (0 if whorl > 1 else .2)
    while z < H * .985:
        u = (z - B) / (H - B); reach = float(_profile(np.array(max(u, .06)), s)) * R; az += math.radians(parts.GOLDEN if whorl == 1 else 31)
        for k in range(whorl):
            a = az + 2 * math.pi * k / whorl + rng.normal() * .16; el = math.radians(s['angle'][0] + (s['angle'][1] - s['angle'][0]) * u + rng.normal() * 5); L = max(.15, reach * rng.uniform(.78, 1.08))
            slant = max(.32, math.sin(el)) if whorl > 1 or s['bend'] < .5 else .30                             # an upright branch is longer than it reaches
            d = np.array([math.cos(a) * math.sin(el), math.sin(a) * math.sin(el), math.cos(el)]); L = min(L / slant, (H - z) * 1.02 + .1); at = int(np.argmin(abs(zs - z)))
            ids = branch(at, d, L, s['bend'], s.get('sag', 0), .30); m = len(ids); gap = .42 if whorl == 1 else .34; walked = 0; side = rng.choice([-1, 1])
            for q in range(1, m):
                walked += L / m
                if walked < gap: continue
                walked = 0; side = -side; f = q / m; l2 = L * (.42 if whorl == 1 else .34) * (1 - f) ** .8 * rng.uniform(.7, 1.1) + .12
                if l2 < .22: continue
                h = unit(P[ids[q]] - P[ids[q - 1]]); across = unit(np.cross(h, (0, 0, 1.0))) if whorl > 1 or s['bend'] < .5 else turned(unit(np.cross(h, (.3, .2, 1.0))), h, q * 137)
                for sd in ((-1, 1) if whorl > 1 else (side,)): branch(ids[q], h * .72 + across * sd * .75 + np.array([0, 0, .0 if whorl > 1 else .12]), l2, s['bend'] * .5, s.get('sag', 0) * .7, .30)
        z += s['every'] * (rng.uniform(.75, 1.25) if whorl > 1 else rng.uniform(.6, 1.4)) * (1 if whorl == 1 else 1 - .45 * u)
    return np.array(P), np.array(up)


def _fit(P, s, main, twig):
    """The rules say how branches leave the stem, not how wide it all gets: this brings the crown to the width asked for. Hanging twigs and sprays still come on top."""
    k = [0]
    while main[k[-1]] >= 0: k.append(int(main[k[-1]]))
    k = np.array(k); o = np.argsort(P[k, 2]); c = np.stack([np.interp(P[:, 2], P[k, 2][o], P[k, i][o]) for i in (0, 1)], 1) if s['way'] == 'leader' else np.zeros((len(P), 2)); out = P[:, :2] - c; R = s['width'] / 2
    now = np.quantile(np.hypot(*out.T)[np.setdiff1d(np.arange(len(P)), k)], .985); want = max(R - .55 * twig, .3 * R) * (.86 if 'hang' in s else 1); P = P.copy(); P[:, :2] = c + out * min(1.6, want / now); return P


def _smooth(P, up, main, times):
    """Rounds off the zigzag along each axis; forks stay forks."""
    n = len(P); has = main >= 0; inner = has & (up >= 0)
    for _ in range(times): Q = P.copy(); i = np.where(inner)[0]; Q[i] = P[i] * .5 + (P[up[i]] + P[main[i]]) * .25; P = Q
    return P


def _load(up):
    """For every place, the number of ends above it."""
    n = len(up); ends = np.zeros(n); kids = np.bincount(up[up >= 0], minlength=n); ends[kids == 0] = 1
    for i in range(n - 1, 0, -1): ends[up[i]] += ends[i]                   # a child always comes after its parent
    return ends


def thickness(P, up, n, trunk, twig, taper):
    """Radius at every place, from the ends down: parent^n = sum of child^n. Then the whole is scaled to the trunk's real thickness, and the
    last `taper` metres run out to a twig."""
    N = len(P); a = np.zeros(N); kids = np.bincount(up[up >= 0], minlength=N); a[kids == 0] = 1; way = np.zeros(N)
    for i in range(N - 1, 0, -1): a[up[i]] += a[i]; way[up[i]] = max(way[up[i]], way[i] + np.linalg.norm(P[i] - P[up[i]]))
    r = a ** (1 / n); foot = int(np.argmin(abs(P[:, 2] - 1.3) + 1e3 * (a < a[0] * .5))); r = r * trunk / 2 / r[foot]; f = np.clip(way / taper, 0, 1)
    return np.minimum(twig + (r - twig) * f ** .8, np.maximum(r, twig)), way


def _axes(up, r, load):
    """Splits the skeleton into axes. The thickest child goes on, the others start an axis of their own. -> main child of each place, list of chains"""
    n = len(up); main = np.full(n, -1); 
    for i in range(1, n):
        p = up[i]
        if main[p] < 0 or load[i] > load[main[p]]: main[p] = i
    chains = []
    for i in range(n):
        if i == 0 or main[up[i]] != i:
            c = [i] if i == 0 else [int(up[i]), i]
            while main[c[-1]] >= 0: c.append(int(main[c[-1]]))
            if len(c) > 1: chains.append(c)
    return main, chains


# --- one twig with its leaves
def _one_leaf(leaf, size, rng):
    s = leaf['shape']; far = size >= 2.4                                                      # such a leaf stands for many, for the distance or a game: no lobes, few faces
    if far: return parts.blade(leaf['length'] * size, leaf['width'] * size * (1.15 if s in ('palm', 'oak') else 1.34), {'palm': 'ovate', 'oak': 'ovate'}.get(s, s), stations=2, fold=rng.uniform(.05, .3), droop=rng.uniform(.05, .32), stalk=0)
    L, W = leaf['length'] * size, leaf['width'] * size; st = leaf.get('stalk', 0) * size; d = rng.uniform(.05, .32)
    if s == 'palm': return parts.palm_leaf(L, W, stalk=st, bay=.60, droop=d, teeth=.07)
    return parts.blade(L, W, s, stations=4 if s in ('triangle', 'diamond') else 5, fold=rng.uniform(.05, .3), droop=d, lobes=leaf.get('lobes', 0), stalk=st)


def spray(leaf, length, size=1.0, upright=False, hang=False, seed=0, name='spray', materials=(), bare=False):
    """One twig with its leaves, along +Y. Upright twigs carry leaves all round (137.5 degrees on, or crossed pairs), level ones left and right in
    one plane, hanging ones let them hang. -> (object, number of leaves). The object is not in the scene."""
    rng = np.random.default_rng(seed); k = Kit(); n = 7; y = np.linspace(0, 1, n); bow = rng.uniform(-.10, .10, 2) * length
    line = np.stack([bow[0] * np.sin(y * 3), y * length, bow[1] * y ** 2 - (0 if upright or hang else .10 * length * y ** 2)], 1); at = lambda t: np.array([np.interp(t, y, line[:, i]) for i in range(3)]); thin = max(.0011, length * .0055)
    shape = leaf['shape']; needles = shape == 'needles'; k.tube(line, np.linspace(thin * 1.6, thin * .5, n), 3, mat=int(needles)); count = 0      # among needles a young twig is as good as green
    twigs = [(line, 1.0)]
    if needles or not hang:                                              # side twigs, in the plane
        many = (6 if leaf['sit'] == 'round' else 3) if needles else 2
        for i in range(many):
            t = .18 + .62 * i / max(1, many - 1) if needles else .2 + .3 * i; sd = 1 if i % 2 else -1; L2 = length * (1 - t) * (.62 if needles else .60); d = unit((sd * .85, 1, .5 * rng.uniform(-1, 1) if leaf['sit'] == 'bundles' else -.12)); p = at(t)
            l2 = np.stack([p + d * L2 * q + np.array([0, .12 * L2 * q * q, -.06 * L2 * q * q]) for q in np.linspace(0, 1, 5)]); k.tube(l2, np.linspace(thin, thin * .45, 5), 3, mat=int(needles)); twigs.append((l2, L2 / length))
    if bare:                                                                                # winter: the twig and its side twigs, a little more of them
        for i in range(5): t = .15 + .17 * i; d = unit((1 if i % 2 else -1, 1.1, .3 * rng.uniform(-1, 1))); k.tube([at(t), at(t) + d * length * .28 * (1.1 - t)], [thin * .7, thin * .35], 3)
        return k.object(name, materials, link=False), 0
    for line2, share in twigs:
        m = len(line2); q = np.linspace(0, 1, m); pos = lambda t: np.array([np.interp(t, q, line2[:, i]) for i in range(3)]); way = lambda t: unit(pos(min(1, t + .05)) - pos(max(0, t - .05))); L2 = length * share
        if needles:
            L, W = leaf['length'] * size ** .5 * rng.uniform(.9, 1.1), leaf['width'] * size ** 1.5; gap = (.0030 if leaf['sit'] == 'round' else .0045) * size; c = max(6, int(L2 / gap)); first = 0 if leaf['sit'] == 'round' else .52       # a pine keeps its needles at the ends: a brush, not a bottle brush all along
            for i in range(c):
                t = first + (1 - first) * (i + .5) / c; h = way(t); side = unit(np.cross(h, (0, 0, 1.0))) if abs(h[2]) < .95 else np.array([1.0, 0, 0]); a = i * parts.GOLDEN; out = turned(side, h, a); lean = .55 if leaf['sit'] == 'round' else .62
                for w in ((0,) if leaf['sit'] == 'round' else (-9, 9)):
                    d = turned(unit(out * (1 - lean * .5) + h * lean), out, w); p = pos(t); e = unit(np.cross(d, h)) * W / 2 * 1.6; k.add([p - e, p + e, p + d * L], [(0, 1, 2)], mat=1); count += 1
            continue
        pairs = leaf['sit'] == 'opposite'; gap = leaf['length'] * size * (.55 if pairs else .30) if not hang else max(.026, leaf['length'] * .22) * size; c = max(2, int(L2 * .92 / gap)); start = .1 if share == 1 else .3
        for i in range(c + 1):
            t = start + (1 - start) * i / c; h = way(t); p = pos(t); flat = unit(np.cross(h, (0, 0, 1.0))) if abs(h[2]) < .95 else np.array([1.0, 0, 0]); last = i == c
            for sd in ((1, -1) if pairs and not last else (1 if i % 2 else -1,)):
                if last: d = h
                elif upright: out = turned(flat, h, (i % 2) * 90 + (0 if sd > 0 else 180) if pairs else i * parts.GOLDEN); d = out * .8 + h * .65
                elif hang: d = turned(flat * sd, h, rng.uniform(-50, 50)) * .45 + h * .9
                else: d = flat * sd * .85 + h * .55
                d = unit(d + rng.normal(size=3) * .13); face = np.array([0, 0, 1.0]) + rng.normal(size=3) * .28 if not (upright or hang) else -d * 0 + h * .6 + rng.normal(size=3) * .35 + np.array([0, 0, .6 if upright else 0])
                k.add(*_one_leaf(leaf, size * rng.uniform(.8, 1.12) * (.8 if i == 0 else 1), rng), mat=1, at=frame(p, d, face)); count += 1
    return k.object(name, materials, link=False), count


def _blossom(length, size, seed, name, materials):
    """A flowering twig: clusters of 2 to 5 flowers with five notched petals, on stalks, before the leaves are out."""
    rng = np.random.default_rng(seed); k = Kit(); n = 6; y = np.linspace(0, 1, n); line = np.stack([rng.uniform(-.06, .06) * length * np.sin(3 * y), y * length, .05 * length * y ** 2], 1); k.tube(line, np.linspace(.004, .0018, n), 3); count = 0; pet = .015 * size
    for i in range(9):
        t = .12 + .88 * i / 8; p = np.array([np.interp(t, y, line[:, j]) for j in range(3)])
        for q in range(rng.integers(3, 6)):
            d = unit(rng.normal(size=3) + (0, .15, .1)); e = p + d * .024 * size * rng.uniform(.8, 1.5); k.tube([p, (p + e) / 2 + (0, 0, .002), e], [.0006 * size] * 3, 3); side = unit(np.cross(d, (.3, .5, .8)))
            for j in range(5): o = turned(side, d, 72 * j + 20 * q); k.add(*parts.blade(pet, pet * .95, 'petal', stations=2, fold=.15, droop=-.12, notch=-.15), mat=1, at=frame(e, o + d * .35, d))
            count += 5
    return k.object(name, materials, link=False), count


def _frond(length, leaflet, size, seed, name, materials):
    """A palm frond: a bowed rib with leaflets left and right in one plane, hanging a little more toward the tip."""
    rng = np.random.default_rng(seed); k = Kit(); n = 14; u = np.linspace(0, 1, n); sweep = rng.uniform(-.06, .06); drop = rng.uniform(.34, .5); line = np.stack([sweep * length * u ** 2, length * (u - .10 * u ** 3), -drop * length * u ** 2.3], 1)
    k.tube(line, np.linspace(.035, .005, n), 5); c = 78; count = 0; at = lambda t: np.array([np.interp(t, u, line[:, i]) for i in range(3)])
    for i in range(c):
        t = .16 + .84 * i / (c - 1); h = unit(at(min(1, t + .02)) - at(t - .02)); p = at(t); side = unit(np.cross(h, (0, 0, 1.0))); lift = np.cross(side, h); L = leaflet['length'] * (min(1, .45 + 2.2 * (t - .16)) * min(1, (1.04 - t) / .35) ** .6) * rng.uniform(.9, 1.08)
        for sd in (-1, 1):
            if rng.random() < .03: continue                                                   # wind has torn a few out
            d = unit(side * sd * (.95 - .45 * t) + h * (.42 + .5 * t) + lift * .22 + rng.normal(size=3) * .05); k.add(*parts.blade(L, leaflet['width'] * size, 'grass', stations=5, fold=.35, droop=rng.uniform(.25, .55)), mat=1, at=frame(p, d, lift)); count += 1
    return k.object(name, materials, link=False), count


def _quat(M):
    """w, x, y, z of many 3 x 3 rotations."""
    from mathutils import Matrix
    return np.array([tuple(Matrix(m.tolist()).to_quaternion()) for m in M], dtype=np.float32).reshape(-1, 4)


def _placer():
    """The node group that puts a spray on every point. It reads turn, size, pick from the points."""
    ng = bpy.data.node_groups.get('nature_place')
    if ng: return ng
    ng = bpy.data.node_groups.new('nature_place', 'GeometryNodeTree'); ng.is_modifier = True; I = ng.interface
    I.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); I.new_socket('Sprays', in_out='INPUT', socket_type='NodeSocketCollection'); I.new_socket('Realize', in_out='INPUT', socket_type='NodeSocketBool'); I.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links; a, b = N.new('NodeGroupInput'), N.new('NodeGroupOutput'); ci = N.new('GeometryNodeCollectionInfo'); ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
    put = N.new('GeometryNodeInstanceOnPoints'); put.inputs['Pick Instance'].default_value = True; L.new(a.outputs['Geometry'], put.inputs['Points']); L.new(a.outputs['Sprays'], ci.inputs['Collection']); L.new(ci.outputs[0], put.inputs['Instance'])
    for sock, name, kind in (('Instance Index', 'pick', 'INT'), ('Rotation', 'turn', 'QUATERNION'), ('Scale', 'size', 'FLOAT')):
        r = N.new('GeometryNodeInputNamedAttribute'); r.data_type = kind; r.inputs['Name'].default_value = name; L.new(r.outputs['Attribute'], put.inputs[sock])
    real = N.new('GeometryNodeRealizeInstances'); sw = N.new('GeometryNodeSwitch'); sw.input_type = 'GEOMETRY'; L.new(put.outputs[0], real.inputs[0]); L.new(a.outputs['Realize'], sw.inputs['Switch']); L.new(put.outputs[0], sw.inputs['False']); L.new(real.outputs[0], sw.inputs['True']); L.new(sw.outputs[0], b.inputs[0]); return ng


def _points(name, places, turns, sizes, picks, extra, sources):
    """An object of bare points with a spray on each."""
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(places).tolist(), [], []); a = me.attributes.new('turn', 'QUATERNION', 'POINT'); a.data.foreach_set('value', _quat(turns).ravel())
    for k, v, kind in [('size', sizes, 'FLOAT'), ('pick', picks, 'INT')] + [(k, v, 'FLOAT') for k, v in extra.items()]: x = me.attributes.new(k, kind, 'POINT'); x.data.foreach_set('value', np.asarray(v, dtype=np.int32 if kind == 'INT' else np.float32))
    c = bpy.data.collections.new(f'{name} parts')                                             # not in the scene: only the nodes see it
    for o in sources: c.objects.link(o)
    o = bpy.data.objects.new(name, me); m = o.modifiers.new('place', 'NODES'); m.node_group = _placer(); set_input(m, 'Sprays', c); return o


def get_input(modifier, name):
    """The value of an input of a Geometry Nodes modifier, by its name."""
    ident = next(i.identifier for i in modifier.node_group.interface.items_tree if getattr(i, 'in_out', '') == 'INPUT' and i.name == name); p = getattr(getattr(modifier, 'properties', None), 'inputs', None)
    return getattr(p, ident).value if p is not None and hasattr(p, ident) else modifier[ident]


def set_input(modifier, name, value):
    """Sets an input of a Geometry Nodes modifier by its name."""
    ident = next(i.identifier for i in modifier.node_group.interface.items_tree if getattr(i, 'in_out', '') == 'INPUT' and i.name == name)
    if hasattr(modifier, 'properties') and hasattr(getattr(modifier.properties, 'inputs', None), ident): setattr(getattr(modifier.properties.inputs, ident), 'value', value)
    else: modifier[ident] = value
    modifier.id_data.update_tag()


# --- the wood as one mesh
THIN = .02                                                  # an axis thinner than this (radius, metres) is drawn with every second ring


def _kept(n): return list(range(n)) if n < 5 else sorted({0, 1, *range(1, n, 2), n - 1})


def _straighten(P, r, chains):
    """Where a thin axis leaves out a ring, its place moves onto the straight line that is drawn: else the leaves there would float beside it."""
    for c in chains[1:]:
        if r[c[1:]].max() >= THIN: continue
        k = _kept(len(c))
        for a, b in zip(k, k[1:]):
            if b - a == 2: P[c[a + 1]] = (P[c[a]] + P[c[b]]) / 2; r[c[a + 1]] = min(r[c[a]], (r[c[a]] + r[c[b]]) / 2)


def _wood(name, P, r, chains, limb, reach, flare, rng, mat):
    V, F, rad, lm, rc, ax, on, ring, grain, base = [], [], [], [], [], [], [], [], [], 0; whose = {}; lobes = rng.integers(4, 7); ph = rng.uniform(0, 6.28)
    for ci, c in enumerate(chains):
        pts = P[c]; rr = r[c].copy(); own = c[1] if ci else c[0]
        if ci: rr[0] = min(r[c[0]] * .92, rr[1] * 1.18)
        big = rr[1:].max(); sides = 20 if ci == 0 else 10 if big > .10 else 6 if big > .03 else 4 if big > .012 else 3
        if ci and big < THIN: keep = _kept(len(c)); pts, rr, c = pts[keep], rr[keep], [c[i] for i in keep]
        if ci == 0:                                                                       # finer rings at the foot, for the flare
            h = pts[:, 2]; d = 2 * r[0]; k = max(2, min(int(np.argmax(np.append(h > 1.6 * d, True))), int(np.argmax(np.append(np.diff(h) <= 0, True))) + 1, len(c) - 1)); z = np.concatenate([[-.12 * d], np.linspace(0, h[k - 1], 9)]); idx = np.interp(z, h[:k], np.arange(k)); low = np.stack([np.interp(idx, np.arange(k), pts[:k, i]) for i in range(3)], 1); low[:, 2] = z   # only the foot: higher up the axis may lean over and dip
            pts = np.concatenate([low, pts[k:]]); rr = np.concatenate([np.interp(idx, np.arange(k), rr[:k]), rr[k:]]); c = [c[int(round(i))] for i in idx] + c[k:]
        v, f = parts.tube(pts, rr, sides); m = len(pts)
        if ci == 0 and flare:
            a = np.tile(np.arange(sides) * 2 * math.pi / sides, m); lift = np.repeat(np.exp(-np.maximum(pts[:, 2], 0) / (.55 * d)), sides); k = 1 + flare * lift * (.55 + .45 * np.cos(lobes * a + ph + .5 * np.sin(2 * a))); cen = np.repeat(pts, sides, 0); v[:m * sides] = cen + (v[:m * sides] - cen) * np.stack([k, k, np.ones_like(k)], 1)
        cen = np.concatenate([np.repeat(pts, sides, 0), pts[:1], pts[-1:]]); far = np.linalg.norm(v - cen, axis=1) * np.concatenate([np.ones(m * sides), [0, 0]]); a = np.concatenate([np.tile(np.arange(sides) * 2 * math.pi / sides, m), [0, 0]]); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]) + (pts[0, 2] if ci == 0 else 20 + 7.3 * ci % 40)
        grain.append(np.stack([far * np.cos(a), far * np.sin(a), np.concatenate([np.repeat(s, sides), [s[0], s[-1]]])], 1))      # bark is drawn along the branch, and stays on it in the wind; side branches start above any foot
        V.append(v); F += [tuple(i + base for i in q) for q in f]; base += len(v); node = np.concatenate([np.repeat(c, sides), [c[0], c[-1]]]); rad.append(np.concatenate([np.repeat(rr, sides), [rr[0], rr[-1]]])); lm.append(limb[node] if ci == 0 else np.where(node == c[0], limb[c[0]], limb[node])); rc.append(reach[node]); ax.append(np.full(len(v), ci)); on.append(np.full(len(v), whose.get(c[0], -1) if ci else -1)); ring.append(np.concatenate([np.repeat(np.arange(m), sides), [-1, -1]]))
        for i in chains[ci][1 if ci else 0:]: whose[i] = ci
    me = bpy.data.meshes.new(name); me.from_pydata(np.concatenate(V).tolist(), [], F); me.polygons.foreach_set('use_smooth', [True] * len(F))
    for k, v, kind in (('radius', rad, 'FLOAT'), ('limb', lm, 'FLOAT'), ('reach', rc, 'FLOAT'), ('axis', ax, 'INT'), ('parent', on, 'INT'), ('ring', ring, 'INT')): a = me.attributes.new(k, kind, 'POINT'); a.data.foreach_set('value', np.concatenate(v).astype(np.int32 if kind == 'INT' else np.float32))
    V = np.concatenate(V); parts.vectors(me, 'grain', np.concatenate(grain)); a = me.attributes.new('level', 'FLOAT', 'POINT'); a.data.foreach_set('value', (V[:, 2] / V[:, 2].max()).astype(np.float32))
    if mat: me.materials.append(mat)
    return bpy.data.objects.new(name, me)


def _hang(P, up, r, s, rng, count, ground=.5):
    """Hanging twigs, a pass of their own: long thin strands from the outer branches down, never into the ground."""
    lo, hi = s['hang']; H = s['height']; R = s['width'] / 2; out = np.hypot(P[:, 0], P[:, 1]) / R; able = np.where((r < np.quantile(r, .75)) & (P[:, 2] > s['base'] * H))[0]; w = (.12 + out[able] ** 2.0); pick = rng.choice(able, min(count, len(able) * 3), p=w / w.sum()); Q, U = [], []; n0 = len(P)
    for i in pick:
        p = P[i]; L = min(rng.uniform(lo, hi) * (.45 + .55 * min(1, out[i])), p[2] - ground * rng.uniform(.6, 3.2))
        if L < lo * .6: continue
        o = unit((p[0], p[1], 0)) + rng.normal(size=3) * (.4, .4, 0); d = unit(o * .8 + (0, 0, .25)); m = max(4, int(L / .30)); last = int(i); q = p.copy()
        for k in range(m): d = unit(d * (.62 if lo > 1 else .72) + np.array([0, 0, -1]) * .42 + rng.normal(size=3) * .035); q = q + d * L / m; Q.append(q); U.append(last); last = n0 + len(Q) - 1
    return np.concatenate([P, np.array(Q, float).reshape(-1, 3)]), np.concatenate([up, np.array(U, int)]), n0


def grow(species='oak', height=None, seed=1, form=None, season='summer', detail=1.0, leaves=True, moss=0.0, name=None, collection=None, at=(0, 0, 0), materials=None, **more):
    """A tree. height: metres (everything scales with it, thickness a little more than length). form: 'wood' for one that grew among others.
    season: summer, autumn, winter (bare), blossom (cherry). detail: 1 is the real number of leaves; .1 a tenth, each larger, for the distance.
    materials: (bark, leaf) to use your own. more: any entry of SPECIES, such as width=9 or clumps=20. -> Tree"""
    if species not in SPECIES: raise ValueError(f'no species {species!r}; there are {", ".join(sorted(SPECIES))}')
    if season not in ('summer', 'autumn', 'winter', 'blossom'): raise ValueError(f'no season {season!r}: summer, autumn, winter or blossom')
    if season == 'blossom' and species != 'cherry': raise ValueError('only the cherry has a blossom season')
    if form and (species, form) not in FORMS: raise ValueError(f'no form {form!r} for {species}; there are {", ".join(f"{a} {b}" for a, b in FORMS)}')
    if height is not None and not height >= .5: raise ValueError(f'height={height}: a tree is at least half a metre high')
    if not .001 <= detail <= 4: raise ValueError(f'detail={detail}: 1 is the real number of leaves, .1 a tenth of it; from .001 to 4')
    if int(seed) != seed or seed < 0: raise ValueError(f'seed={seed}: a whole number from 0 up')
    s = {**SPECIES[species], **FORMS.get((species, form), {})}; bad = set(more) - set(s) - {'flat', 'hang', 'sag', 'whorl', 'kill'}
    if bad: raise ValueError(f'{species} has no setting {", ".join(sorted(bad))}; it has {", ".join(sorted(s))}')
    if height: g = height / s['height']; s = {**s, 'height': height, 'width': s['width'] * g, 'trunk': s['trunk'] * g ** 1.25, **({'every': s['every'] * max(.45, g ** .5)} if 'every' in s else {}), **({'hang': tuple(h * g for h in s['hang'])} if 'hang' in s else {})}
    odd = [k for k in ('width', 'trunk', 'spray', 'lead', 'lai', 'clumps', 'clump', 'every', 'n', 'frond', 'fronds') if k in more and not more[k] > 0]
    if odd: raise ValueError(f'{odd[0]}={more[odd[0]]}: it must be more than 0')
    if species == 'palm': s['width'] = SPECIES['palm']['width'] * (more['frond'] / s['frond'] if 'frond' in more else min(1, s['height'] / 10))        # fronds are of one length on a tall palm and a low one
    s.update(more); rng = np.random.default_rng(seed * 7919 + sum(map(ord, species))); name = name or species; leaf = s['leaf']; H = s['height']; evergreen = species in ('pine', 'spruce', 'palm')
    bare = season == 'winter' and not evergreen
    thick = round(max(.35, min(1, s['trunk'] / .6)), 2); wood_mat, leaf_mat = materials or (green.bark(s['bark'], f"{name} {s['bark']} bark {thick:.2f}{f' moss {moss:g}' if moss else ''}", size=thick, moss=moss), None)      # the name says what it is: a second tree must not repaint the first
    if leaves and leaf_mat is None:
        col = SEASONS.get(season, {}).get(species, s['green']); leaf_mat = green.leaf(f'{name} {species} leaf {season} {col}', col, back='#fdf0f4' if season == 'blossom' else None, vary=.35 if season == 'blossom' else .55 if evergreen else 1.0 if season == 'autumn' else .6, through=.12 if species in ('pine', 'spruce') else .38)
    if s['way'] == 'palm': P = _stem(s, rng, H, .35); lean = rng.uniform(0, 6.28); k = P[:, 2] / H; bow = .15 * H * rng.uniform(.5, 1.3) * (1 - (1 - k) ** 2) * .9; P[:, 0] += bow * math.cos(lean); P[:, 1] += bow * math.sin(lean); up = np.arange(len(P)) - 1; r = s['trunk'] / 2 * (1 - .32 * k) * (1 + .35 * np.exp(-P[:, 2] / .5)); way = H - P[:, 2]
    else:
        P, up = (_fill if s['way'] == 'fill' else _leader)(s, rng); load = _load(up); main, _ = _axes(up, None, load); P = _smooth(P, up, main, 3 if s['crook'] > .3 else 5 if s['way'] == 'fill' else 1); P[0, 2] = 0; P[:, 2] *= 1 - max(0, .7 * _twig(s, species) / H - .03)      # room for the twigs on top
        if 'hang' in s or 'flat' in s or s['way'] == 'leader' and s.get('whorl', 1) == 1: P = _fit(P, s, main, _twig(s, species))
        twig = .0035; r, way = thickness(P, up, s['n'], s['trunk'], twig, taper=1.6 if H > 8 else .2 * H)
    hung = len(P)
    if 'hang' in s:
        P, up, hung = _hang(P, up, r, s, rng, int(1.5 * s['width'] ** 2 * (4.2 if s['hang'][0] * 18 / H > 1.5 else 15) * (.5 + .5 * detail ** .5))); m = len(P) - hung; r = np.concatenate([r, np.full(m, twig * .9)]); way = np.concatenate([way, np.zeros(m)])
    load = _load(up) if s['way'] != 'palm' else np.ones(len(P))
    if hung < len(P): load = np.where(np.arange(len(P)) >= hung, load * 1e-6, load)              # a hanging twig never takes over the axis of a branch
    main, chains = _axes(up, r, load); _straighten(P, r, chains); trunk = set(chains[0]); n = len(P)
    for i in range(1, n): r[i] = min(r[i], r[up[i]] * (1 if main[up[i]] == i else .95))         # thin ends all sit on the same least thickness: keep the order
    limb = np.zeros(n); reach = np.zeros(n); lab = np.zeros(n)
    for i in range(1, n):
        p = up[i]
        if i in trunk: continue
        lab[i] = rng.random() if p in trunk else lab[p]; reach[i] = reach[p] + np.linalg.norm(P[i] - P[p]); limb[i] = lab[i]
    wood = _wood(name, P, r, chains, limb, reach, {'palm': .25}.get(s['way'], .55), rng, wood_mat); (collection or bpy.context.scene.collection).objects.link(wood); wood.location = at
    facts = dict(species=species, height=round(float(P[:, 2].max()), 2), trunk=round(s['trunk'], 3), branches=len(chains), wood_faces=len(wood.data.polygons), seed=seed); t = Tree(wood=wood, leaves=None, sprays=[], facts=facts, species=species, spec=s, P=P, up=up, r=r)
    wood['species'], wood['nature'], wood['seed'], wood['height'], wood['trunk'], wood['width'] = species, 'wood', seed, float(H), float(s['trunk']), float(s['width'])
    if leaves: _leaf(t, rng, leaf_mat, wood_mat, detail, 'bare' if bare else season, hung, limb, reach, main, collection, chains)
    return t


MOST = 60000                                                # twigs on one tree


def _twig(s, species):
    """Length of a twig with leaves: shorter on a small tree."""
    return s['spray'] * min(1.0, max(.2, (s['height'] / SPECIES[species]['height']) ** .5), .22 * s['height'] / s['spray'])


def _leaf(t, rng, leaf_mat, wood_mat, detail, season, hung, limb, reach, main, collection, chains):
    """Puts sprays along the thin wood, as many as the crown's shadow asks for."""
    s, P, up, r = t.spec, t.P, t.up, t.r; leaf = s['leaf']; H = s['height']; name = t.wood.name; L = _twig(s, t.species); small = L / s['spray']; mats = [wood_mat, leaf_mat]; size = 1 / math.sqrt(detail)
    if leaf['shape'] != 'needles': size = min(size, max(1.0, .10 * H / leaf['length']))                         # on a small tree a leaf that stands for many would be larger than its branch
    if s['way'] == 'palm':
        F = SPECIES['palm']['frond'] * s['width'] / SPECIES['palm']['width']; made = [_frond(F, leaf, 1.0, i, f'{name} frond {i}', mats) for i in range(3)]; n = s['fronds']; top = P[-1]; T, S = [], []; places = []
        for i in range(n):
            a = math.radians(parts.GOLDEN) * i; age = (i + .5) / n; el = math.radians(82 - 118 * age ** .9 + rng.normal() * 4); d = np.array([math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el)]); T.append(frame((0, 0, 0), d)[:3, :3]); S.append(.7 + .3 * min(1, age * 4)); places.append(top - np.array([0, 0, 1.1 * s['trunk'] * age]) + d * s['trunk'] * .19)
        lv = _points(f'{name} leaves', places, T, S, (pick := rng.integers(0, 3, n)), {'limb': rng.random(n), 'reach': np.zeros(n)}, [m[0] for m in made])
    else:
        hang = 'hang' in s; blossom = season == 'blossom'; kinds = [dict(upright=False), dict(upright=False), dict(upright=False), dict(upright=True), dict(hang=True), dict(hang=True)] if hang else [dict(upright=False)] * 3 + [dict(upright=True)] * 2
        made = [_blossom(L, 1.35 * size, i, f'{name} spray {i}', mats) if blossom else spray(leaf, L, size, seed=i + 10 * t.facts['seed'], name=f'{name} spray {i}', materials=mats, **k) for i, k in enumerate(kinds)]
        me = made[0][0].data; leafy = sum(p.area for p in me.polygons if p.material_index == 1 and (leaf['shape'] != 'needles' or p.loop_total == 3)) or 1; shade = math.pi * s['width'] ** 2 / 4; want = int(max(40, s['lai'] * shade * (.55 if blossom else 1) / leafy))
        if want > MOST: return _leaf(t, rng, leaf_mat, wood_mat, detail * MOST / want * .98, season, hung, limb, reach, main, collection, chains)      # a giant: fewer twigs, each with larger leaves, so that the crown stays as full
        if season == 'bare': [bpy.data.meshes.remove(m[0].data) for m in made]; made = [spray(leaf, L, size, seed=i, name=f'{name} twig {i}', materials=mats[:1], bare=True, **k) for i, k in enumerate(kinds)]
        i = np.arange(1, len(P)); seg = np.linalg.norm(P[i] - P[up[i]], axis=1); thin = (r[i] < max(.012, .035 * small)) | (i >= hung); hangs = i >= hung
        if hang: thin &= hangs | (rng.random(len(i)) < .5)
        i = i[thin]; seg = seg[thin]; w = seg * (1.0 + 1.5 * (main[i] < 0)); c = np.cumsum(w) / w.sum(); u = (np.arange(want) + rng.random(want)) / want; k = np.minimum(np.searchsorted(c, u), len(i) - 1); node = i[k]; f = rng.random(want); a, b = P[up[node]], P[node]
        tip = (main[node] < 0) & (rng.random(want) < .35); f = np.where(tip, 1.0, f); place = a + (b - a) * f[:, None]; h = unit(b - a); strand = node >= hung; M, pick = [], []; side = rng.uniform(0, 360, want); level = np.abs(h[:, 2]) < .8; out = unit(place - np.array([0, 0, s['height'] * (s['base'] + .25 * (1 - s['base']))]))
        for q in range(want):
            if strand[q]: d = unit(h[q] + rng.normal(size=3) * .10); M.append(frame((0, 0, 0), d, rng.normal(size=3))[:3, :3]); pick.append(4 + int(rng.integers(0, 2))); continue
            if tip[q]: d = h[q]
            elif t.species == 'spruce': d = unit(h[q] * .8 + unit(np.cross(h[q], (0, 0, 1.0))) * (1 if q % 2 else -1) * rng.uniform(.3, .8) + (0, 0, -.35))
            else: d = unit(turned(unit(np.cross(h[q], (.1, .2, 1.0))), h[q], (0 if q % 2 else 180) + rng.normal() * 28 if level[q] else side[q]) * .85 + h[q] * .6 + out[q] * .35 + np.array([0, 0, .10]))
            stand = d[2] > .72 or t.species == 'pine'; face = np.array([0, 0, 1.0]) * (1 if t.species == 'spruce' else .75) + out[q] * .45 + rng.normal(size=3) * (.15 if t.species == 'spruce' else .38); M.append(frame((0, 0, 0), d, face)[:3, :3]); pick.append(3 + int(rng.integers(0, len(kinds) - 3)) if stand and not hang else 3 if stand else int(rng.integers(0, 3)))
        lv = _points(f'{name} leaves', place, M, rng.uniform(.78, 1.15, want) * np.clip((H * 1.01 - place[:, 2]) / (L * 5), .35, 1) if t.species == 'spruce' else rng.uniform(.78, 1.15, want), pick, {'limb': limb[node], 'reach': reach[up[node]] + (reach[node] - reach[up[node]]) * f}, [m[0] for m in made])
    (collection or bpy.context.scene.collection).objects.link(lv); lv.parent = t.wood; t.leaves = lv; t.sprays = [m[0] for m in made]; lv['nature'] = 'twigs' if season == 'bare' else 'leaves'
    V = [np.array([v.co[:] for v in m[0].data.vertices]) for m in made]; at = np.array([v.co.z for v in lv.data.vertices]); up_ = np.array([m[2] for m in (T if s['way'] == 'palm' else M)]); big = np.empty(len(at), np.float32); lv.data.attributes['size'].data.foreach_get('value', big); pick = np.asarray(pick)
    t.facts['top'] = round(max(float(((up_[b] @ V[q].T).max(1) * big[b] + at[b]).max()) for q in range(len(V)) for b in np.array_split(np.where(pick == q)[0], len(at) // 4000 + 1) if len(b)), 2)      # with the leaves; 'height' is the wood
    used = np.bincount(pick, minlength=len(made)); t.facts.update(sprays=len(pick), leaves=int(sum(k * m[1] for k, m in zip(used, made))), leaf_size=round(size, 2), leaf_faces=int(sum(k * len(m[0].data.polygons) for k, m in zip(used, made))))


def copy(t, at, turn=0, scale=1.0):
    """The same tree again at another place, turned: it shares its meshes, so it costs nothing. Do not repeat one tree more than about five
    times in a picture without another seed. -> Tree"""
    w = t.wood.copy(); w.location = at; w.rotation_euler = (0, 0, math.radians(turn)); w.scale = (scale,) * 3; lv = None
    for c in t.wood.users_collection: c.objects.link(w)
    if t.leaves:
        lv = t.leaves.copy(); lv.parent = w
        for c in t.leaves.users_collection: c.objects.link(lv)
    return Tree(**{**t.__dict__, 'wood': w, 'leaves': lv})


def of(wood):
    """The Tree again from its wood object, after a file was opened or when only the objects are at hand. -> Tree (its skeleton P, up, r is gone)"""
    if wood.get('nature') != 'wood': raise ValueError(f'{wood.name} is not the wood of a tree from tree.grow')
    sp = wood['species']; lv = next((c for c in wood.children if c.get('nature') in ('leaves', 'twigs', 'crown')), None)
    return Tree(wood=wood, leaves=lv, sprays=[], facts=dict(species=sp, height=wood['height'], trunk=wood['trunk'], seed=wood['seed'], wood_faces=len(wood.data.polygons)), species=sp, spec={**SPECIES.get(sp, {}), 'height': wood['height'], 'trunk': wood['trunk'], 'width': wood['width']}, P=None, up=None, r=None)


def realize(what):
    """The leaves of a Tree, or the plants of a cover, as one plain mesh. Build with a small detail first: an oak at detail 1 has over a million
    faces. It is made at rest: wind that is on goes on bending it afterwards. For a file that leaves Blender use plain(). -> object"""
    o = what.leaves if hasattr(what, 'wood') else what
    if o is None or 'place' not in o.modifiers: return o
    x = o.copy(); x.parent = None; x.hide_viewport = False; bpy.context.scene.collection.objects.link(x)              # a stand-in: the leaves themselves may be hidden or lie in a collection that is switched off
    if 'wind' in x.modifiers: x.modifiers.remove(x.modifiers['wind'])                               # else the wind of this frame is in the mesh, and acts a second time on it
    try:
        m = x.modifiers['place']; m.show_viewport = True; set_input(m, 'Realize', True); bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(x.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    finally: bpy.data.objects.remove(x)
    if len(o.data.vertices) and not me.polygons: bpy.data.meshes.remove(me); raise ValueError(f'{o.name}: the nodes give no leaves, so nothing was changed; are its twigs still there?')
    o.modifiers.remove(o.modifiers['place']); o.data = me; return o


def plain(*what):
    """Ready for a game or an export: leaves made real, wind off, and every material one flat colour. A file cannot hold materials built from nodes: it
    would come out white. The pattern of the bark is lost; for that, unwrap and bake. Materials of your own stay as they are; it prints the names of
    those that a file cannot hold. what: Trees or objects from flora.py. -> list of objects"""
    out, left = [], set()
    for x in what:
        for o in x.objects if hasattr(x, 'wood') else [x]:
            realize(o); out.append(o)
            if 'wind' in o.modifiers: o.modifiers.remove(o.modifiers['wind'])
            if o.data.users > 1: o.data = o.data.copy()                                             # a copy that stays here keeps its own look
            for i, m in enumerate(o.data.materials):
                if m and m.get('plain') is not None: o.data.materials[i] = green.flat(m)
                elif m and any(n.type == 'BSDF_PRINCIPLED' and n.inputs['Base Color'].is_linked and n.inputs['Base Color'].links[0].from_node.type != 'TEX_IMAGE' for n in m.node_tree.nodes) and not m.get('nature recipe'): left.add(m.name)
    if left: print('tree.plain: built from nodes and not made here, a file will show them white: ' + ', '.join(sorted(left)))
    return out
