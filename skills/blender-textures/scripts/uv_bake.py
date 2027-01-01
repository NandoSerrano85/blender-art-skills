"""Unwrap, check, and bake: from a detailed or procedural model to a light one with ordinary texture files that any engine can read.

    import uv_bake as u
    u.unwrap(low);  u.checker(low)                         # look: the squares must be square and the same size everywhere
    u.bake_set(low, high, 'textures/crate', size=2048)      # colour, normal, roughness, ao; high=None bakes low's own procedural material
    u.flatness('textures/crate_normal.png', low)          # a good bake is mostly flat: much that leans means the light mesh does not follow
    u.unwrap_together([head, shirt], weight={head: 4})       # the head gets four times the pixels a square metre gets; u.pixels(...) says what each got
    a = u.bake_hero_asset(parts, 'textures/fox', faces=12000)      # a whole model, part by part: light quads, one unwrap, every map
"""
import contextlib, heapq, math, os, tempfile
import bpy
import numpy as np
if bpy.app.version < (5, 0): raise RuntimeError(f'uv_bake.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
import channels, finding, mesh_check, quads
from finding import must, note, should


_only = quads._only


MARGIN = .008                                               # the space round every island, as a share of the picture, while there is room for it
APART = 2                                                   # pixels: the least of that space at the size that will be baked, so two islands lie at least twice this apart
ENOUGH, CROWDED = .35, .15                                  # the share of the picture used: under the first it is packed again or noted, under the second it is a should fix
WIDEST = .1                                                 # the widest margin that can be asked for
DENSE = 200_000                                             # triangles: from here an unwrap takes long enough to be said before it starts
HALF, HEAP = .5, 100                                        # under this share used, with at least so many scraps, joining and packing again is tried too
CAP = .18                                                   # over the root of the number of islands: the widest margin that still leaves them room
RIM = 400                                                   # edges: no scrap joins an island with a longer rim, which keeps the joining quick
SCRAP = 10                                                  # an island with fewer faces than this is a scrap
LEAN = 40                                                   # degrees: how far a face may turn away from the island it joins, which stretches it 1.3 times at most


def unwrap(obj, angle=66, margin=None, seams=False, layer='UVMap', size=2048, weight=None):
    """seams=True follows the marked seams (characters, cloth, anything whose cuts must be hidden); otherwise hard objects are cut by angle.
    Scale is applied first, because an unapplied scale is the usual cause of stretched textures.

    margin: the space round every island as a share of the picture, so that two islands lie twice that apart. None works it out: .008, and when that leaves less
    than 35 % of the picture or brings islands too close, a smaller one by the number of islands, never under two pixels at `size`, the size that
    will be baked (unless there are so many islands that it would leave them no room). size: say it when you bake smaller than 2048.
    Where only the space is missing, the islands are packed again with two pixels each and nothing else changes. When less than 35 % is used (or half,
    with a hundred scraps), and not with seams=True, islands of under ten faces join a neighbour whose direction they nearly share and all are
    packed again. Of the two layouts the one that uses more is kept, among those that keep the space.
    weight: {material or its name: how many times the pixels a square metre of it gets}, for a face or an eye (4) and for what is hidden or fine (.25).
    What is not named weighs 1. Islands are cut where the weight changes. pixels() then says what each part got."""
    if margin is not None and not 0 <= margin <= WIDEST: raise ValueError(f'margin is a share of the picture from 0 to {WIDEST}, not {margin!r}')
    if not isinstance(size, (int, float, np.integer, np.floating)) or not size >= 8 or size != int(size): raise ValueError(f'size is the side of the picture that will be baked, in pixels, not {size!r}')
    size = int(size); factor = _factors([obj], _weighed(weight, [obj]))[0] if weight else None; _only(obj)
    if factor is not None and len(factor) and np.ptp(factor) == 0 and factor[0] != 1: finding.show([note(f'{obj.name}: every face weighs the same, so nothing changes: one object alone has nothing to weigh against', 'Weigh one of its materials, or unwrap it together with the others (unwrap_together)')])
    if obj.data.users > 1: obj.data = obj.data.copy()
    tris = len(obj.data.loops) - 2 * len(obj.data.polygons)
    if tris > DENSE: finding.show([note(f'{obj.name}: {tris:,} triangles take some time to unwrap (15 s for 500,000 on four cores, more on a rough shape or a slower machine)', 'A mesh this dense is usually the detailed model: make a light one (quads.remesh, or figure.retopo for a body) and bake the detail onto it')])
    s = obj.scale.copy()
    if any(abs(x - 1) > 1e-6 for x in s):
        from mathutils import Matrix
        obj.data.transform(Matrix.Diagonal((*s, 1))); obj.scale = (1, 1, 1)
        if s.x * s.y * s.z < 0: obj.data.flip_normals()
    uv = obj.data.uv_layers.get(layer) or obj.data.uv_layers.new(name=layer); obj.data.uv_layers.active = uv; _keep_weight(obj, None)
    with _square(obj): _lay(obj, angle, margin, seams, size, factor)
    _keep_weight(obj, factor)
    got = pixels([obj], size)
    if weight: _tell(got, size)
    finding.show(_starved(got, size))
    return stretch(obj)


@contextlib.contextmanager
def _square(*objs):
    """Blender's UV tools stretch islands to suit the shape of the picture in a material. What is baked here is square, so for the time of an
    unwrap they see no material: a 2 to 1 picture on the model squashed a crate 8 to 1."""
    was = [(s, s.material) for o in objs for s in o.material_slots]
    try:
        for s, _ in was: s.material = None
        yield
    finally:
        for s, m in was: s.material = m


def _lay(obj, angle, margin, seams, size, factor=None):
    """The work of unwrap, on an object that is ready for it."""
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    if seams:
        bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=MARGIN); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale()
        if factor is not None: bpy.ops.object.mode_set(mode='OBJECT'); _scale(obj, factor); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.pack_islands(margin=MARGIN)
    else: bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=MARGIN)
    bpy.ops.object.mode_set(mode='OBJECT')
    if factor is not None and not seams:                    # scaled islands lie over each other until they are packed again: as Smart UV Project packs them (boxes, turned)
        _scale(obj, factor); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.pack_islands(rotate=True, shape_method='AABB', margin=MARGIN); bpy.ops.object.mode_set(mode='OBJECT')
    got = None if margin is None else _pack(obj, margin)
    own, n, _ = _islands(obj); used = _uv_area(obj)
    crowded = used < ENOUGH or used < HALF and int((np.bincount(own) < SCRAP).sum()) >= HEAP
    if margin is not None:                                  # the margin was asked for: only the joining is left to do
        if crowded and not seams and _join(obj, factor): got = _pack(obj, margin)
        used = _uv_area(obj)
        if got < margin * .95 or used < .05:
            finding.show([should(f'margin={margin} round {_islands(obj)[1]:,} islands leaves {used:.0%} of the picture to them, and they lie {got:.4f} from its share of it', 'Leave margin= out, which fits it to their number, or ask for less')])
        return
    near = bool(_near([obj], size))
    if not crowded and not near: return
    was = _uvs(obj); used = _uv_area(obj)
    if crowded and not seams: _join(obj, factor)
    n = max(1, _islands(obj)[1])
    room = max(APART / size, min(MARGIN, .11 / math.sqrt(n))) if crowded else APART / size      # only the space is missing: give that and no more
    _pack(obj, min(room, CAP / math.sqrt(n)))               # a margin too wide for this many islands leaves them no size at all: _crowded says what is then too near
    if not near and _uv_area(obj) < used: _put(obj, was)    # never a worse layout than one that had its space already


def _uvs(obj):
    uv = np.empty(len(obj.data.loops) * 2, np.float32); obj.data.uv_layers.active.data.foreach_get('uv', uv); return uv


def _put(obj, uv):
    obj.data.uv_layers.active.data.foreach_set('uv', np.asarray(uv, np.float32).ravel()); obj.data.update()


def _pack(obj, margin):
    """Pack the islands with `margin` round each, as a share of the picture, and return the margin as it came out. The size of one island
    against another is kept. Blender packs the islands as boxes, which takes no time: packing their own shapes while it tries every turn of
    them took 30 s on a book of 24 islands. The margin is added before the islands are scaled to fit (ADD), so the scale they were given is
    measured and they are packed again until the margin is right. Once as they lie and once turned to suit: the fuller one is kept."""
    _only(obj); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.object.mode_set(mode='OBJECT'); start = _uvs(obj); before = max(_uv_area(obj), 1e-12); best = None
    for turn in (False, True):
        add = margin * math.sqrt(before / FILL); last = None
        for _ in range(8):
            _put(obj, start); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.pack_islands(rotate=turn, margin_method='ADD', margin=add, shape_method='AABB'); bpy.ops.object.mode_set(mode='OBJECT')
            scale = math.sqrt(_uv_area(obj) / before); got = add * scale       # got: the margin as it came out, once the islands were scaled to fit
            if margin * .98 <= got <= margin * 1.04 or not scale: break
            x, y = 1 / add, 1 / got                         # these two lie close to a straight line, so the third try usually has it
            if last and y != last[1]: to = x + (1 / margin - y) * (x - last[0]) / (y - last[1])
            else: to = scale / margin
            last = x, y; add = 1 / to if to > 0 else add * 2
        this = (got >= margin * .95, _uv_area(obj))
        if best is None or this > best[0]: best = this, got, _uvs(obj)
    _put(obj, best[2]); return best[1]


def _loops(me):
    """(UVs, the face of every loop, the loop after each one)."""
    n = len(me.loops); uv = np.empty(n * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv)
    total = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get('loop_total', total); start = np.cumsum(total) - total      # the loops of a face follow each other
    after = np.arange(1, n + 1); after[start + total - 1] = start
    return uv.reshape(-1, 2).astype(np.float64), np.repeat(np.arange(len(total)), total), after


def _islands(obj):
    """(the island of every face, how many islands, the loops whose edge is a border of an island). Two faces are in one island when they
    share an edge of the mesh and lie on the same spot of the picture along it."""
    me = obj.data; uv, face, after = _loops(me); n = len(face)
    vert = np.empty(n, np.int64); me.loops.foreach_get('vertex_index', vert); edge = np.empty(n, np.int64); me.loops.foreach_get('edge_index', edge)
    at = np.round(uv * 1e5).astype(np.int64); turned = (vert > vert[after])[:, None]
    key = np.column_stack([edge, np.where(turned, at[after], at), np.where(turned, at, at[after])])
    mixed = ((key[:, 1] * 100003 + key[:, 2]) * 100019 + key[:, 3]) * 100043 + key[:, 4]       # the two places in one number: np.unique(axis=0) took three times as long
    order = np.lexsort((mixed, edge)); new = np.r_[True, (key[order][1:] != key[order][:-1]).any(1)]
    same = np.empty(n, np.int64); same[order] = np.cumsum(new) - 1; count = np.bincount(same); mate = np.flatnonzero(~new[1:])
    up = list(range(len(me.polygons)))
    def root(a):
        while up[a] != a: up[a] = up[up[a]]; a = up[a]
        return a
    for a, b in zip(face[order[mate]].tolist(), face[order[mate + 1]].tolist()): up[root(a)] = root(b)
    own = np.array([root(a) for a in range(len(up))], np.int64); names, own = np.unique(own, return_inverse=True)
    return own.ravel(), len(names), np.flatnonzero(count[same] == 1)


def _near(objs, size, gap=2 * APART):
    """The islands, of all these objects together, that lie nearer than `gap` pixels to another one in a picture of `size`: their numbers, as a
    set. The gap is twice the margin. Measured between the borders of the islands, so it holds for any unwrap, whoever made it."""
    A, B, own_of, n = [], [], [], 0
    for obj in objs:
        own, count, rim = _islands(obj); uv, face, after = _loops(obj.data)
        A.append(uv[rim] * size); B.append(uv[after[rim]] * size); own_of.append(own[face[rim]] + n); n += count
    if n < 2: return set()
    a, b, whose = np.concatenate(A), np.concatenate(B), np.concatenate(own_of)
    steps = np.ceil(np.linalg.norm(b - a, axis=1) * 2).astype(np.int64) + 1; i = np.repeat(np.arange(len(whose)), steps)
    t = (np.arange(len(i)) - np.repeat(np.cumsum(steps) - steps, steps)) / np.maximum(steps[i] - 1, 1)
    P = a[i] + (b - a)[i] * t[:, None]; who = whose[i]
    limit = gap * .95                                       # a pack that leaves exactly that much is not under it
    cell = np.floor(P / limit).astype(np.int64); cell -= cell.min(0) - 1; wide = int(cell[:, 0].max()) + 2
    key = cell[:, 1] * wide + cell[:, 0]
    _, one = np.unique(np.column_stack([who, np.round(P * 4).astype(np.int64)]), axis=0, return_index=True); key, P, who = key[one], P[one], who[one]      # a point of an island once, to a quarter of a pixel
    order = np.argsort(key, kind='stable'); key, P, who = key[order], P[order], who[order]
    found = np.zeros(n, bool)
    for step in (0, 1, wide - 1, wide, wide + 1):           # each pair of neighbouring cells once
        lo, hi = np.searchsorted(key, key + step, 'left'), np.searchsorted(key, key + step, 'right')
        upto = np.cumsum(hi - lo); cuts = np.unique(np.searchsorted(upto, np.arange(0, upto[-1] if len(upto) else 0, 2_000_000)))
        for at, end in zip(cuts, np.append(cuts[1:], len(key))):      # some millions of pairs at a time
            many = (hi - lo)[at:end]; x = np.repeat(np.arange(at, end), many)
            y = np.repeat(lo[at:end], many) + np.arange(len(x)) - np.repeat(np.cumsum(many) - many, many)
            close = (who[x] != who[y]) & (((P[x] - P[y]) ** 2).sum(1) < limit ** 2)
            found[who[x[close]]] = True; found[who[y[close]]] = True
    return set(np.flatnonzero(found).tolist())


def _join(obj, factor=None):
    """Let every scrap of an island join the neighbour it shares the longest edges with, where both can be laid flat together: no face turned
    more than LEAN degrees from the direction they are seen from, one piece with one rim, and nothing over anything else. Marked seams and
    sharp edges stay cuts. Only the islands that changed are laid out anew. Returns how many scraps joined."""
    me = obj.data; own, n, _ = _islands(obj); uv, face, after = _loops(me)
    V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3).astype(np.float64)
    vert = np.empty(len(face), np.int64); me.loops.foreach_get('vertex_index', vert); edge = np.empty(len(face), np.int64); me.loops.foreach_get('edge_index', edge)
    me.calc_loop_triangles(); m = len(me.loop_triangles); T = np.empty(m * 3, np.int64); me.loop_triangles.foreach_get('vertices', T); T = T.reshape(-1, 3)
    of = np.empty(m, np.int64); me.loop_triangles.foreach_get('polygon_index', of)
    cross = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); twice = np.linalg.norm(cross, axis=1); ok = twice > 1e-12
    unit = cross / np.where(ok, twice, 1)[:, None]      # a face with no area has no direction, and so joins nothing
    factor = np.ones(len(me.polygons)) if factor is None else factor
    flat = abs(_uv_area(obj) / max((twice * factor[of]).sum() / 2, 1e-12)) ** .5      # pictures per metre: a joined island gets the density the others have
    keep = np.zeros(len(me.edges), bool)
    for name in ('uv_seam', 'sharp_edge'):
        at = me.attributes.get(name)
        if at: x = np.empty(len(me.edges), bool); at.data.foreach_get('value', x); keep |= x
    length = np.linalg.norm(V[vert[after]] - V[vert], axis=1)
    hidden = np.empty(len(me.polygons), bool); me.polygons.foreach_get('hide', hidden)      # what is hidden in edit mode is not unwrapped, and stays as it is
    faces = [[] for _ in range(n)]; tris = [[] for _ in range(n)]; loops = [[] for _ in range(n)]
    for f, i in enumerate(own.tolist()): faces[i].append(f)
    for t, f in enumerate(of.tolist()): tris[own[f]].append(t)
    for l, f in enumerate(face.tolist()): loops[own[f]].append(l)
    beside = [{} for _ in range(n)]; last = {}
    for l, e in enumerate(edge.tolist()): last.setdefault(e, []).append(l)
    for e, ls in last.items():
        if len(ls) != 2 or keep[e] or hidden[face[ls]].any() or factor[face[ls[0]]] != factor[face[ls[1]]]: continue
        i, j = own[face[ls[0]]], own[face[ls[1]]]
        if i != j: beside[i][j] = beside[i].get(j, 0) + length[ls[0]]; beside[j][i] = beside[j].get(i, 0) + length[ls[0]]
    def lay(j, i):                                          # the island j with the scrap i added, or None
        if rims[j] > RIM: return None                       # a long rim takes long to test, and an island with one is no scrap to be saved
        t = tris[i] + tris[j]; way = cross[t].sum(0); big = np.linalg.norm(way)
        if big < 1e-12: return None                           # two faces folded flat onto each other have no direction together
        way /= big
        if (unit[t] @ way).min() < math.cos(math.radians(LEAN)): return None
        ls = loops[i] + loops[j]; on = {}
        for l in ls: on[edge[l]] = on.get(edge[l], 0) + 1
        if max(on.values()) > 2 or len(set(vert[ls].tolist())) - len(on) + len(faces[i]) + len(faces[j]) != 1: return None      # one piece with one rim: no ring, no pinch
        rim = [l for l in ls if on[edge[l]] == 1]
        side = np.cross(way, (1.0, 0, 0) if abs(way[0]) < .9 else (0, 1.0, 0)); side /= np.linalg.norm(side); up_ = np.cross(way, side)
        spot = np.stack([V[vert[ls]] @ side, V[vert[ls]] @ up_], 1); where = dict(zip(ls, spot))
        a = np.array([where[l] for l in rim]); b = a + np.array([V[vert[after[l]]] - V[vert[l]] for l in rim]) @ np.stack([side, up_], 1)
        turn = lambda p, q, r: (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1]) - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])
        new = np.isin(rim, loops[i])                        # only the scrap's own edges can newly cross the rest
        A, B = a[new, None], b[new, None]
        if ((turn(A, B, a[None]) * turn(A, B, b[None]) < 0) & (turn(a[None], b[None], A) * turn(a[None], b[None], B) < 0)).any(): return None
        return ls, spot * flat * math.sqrt(factor[faces[j][0]])
    rims = [int((np.unique(edge[ls], return_counts=True)[1] == 1).sum()) for ls in loops]
    gone = [False] * n; laid = {}; joined = 0
    queue = [(len(faces[i]), i) for i in range(n) if len(faces[i]) < SCRAP]; heapq.heapify(queue)
    while queue:
        k, i = heapq.heappop(queue)
        if gone[i] or k != len(faces[i]): continue
        for j in sorted(beside[i], key=lambda j: (-beside[i][j], j)):
            new = lay(j, i)
            if new is None: continue
            faces[j] += faces[i]; tris[j] += tris[i]; loops[j] += loops[i]; gone[i] = True; laid.pop(i, None); laid[j] = new; joined += 1
            rims[j] = int((np.unique(edge[loops[j]], return_counts=True)[1] == 1).sum())
            for x, w in beside[i].items():
                del beside[x][i]
                if x != j: beside[j][x] = beside[j].get(x, 0) + w; beside[x][j] = beside[j][x]
            beside[i] = {}
            if len(faces[j]) < SCRAP: heapq.heappush(queue, (len(faces[j]), j))
            break
    cell = max((float(np.ptp(spot, axis=0).max()) for _, spot in laid.values()), default=0) * 1.1; wide = math.ceil(math.sqrt(len(laid)))
    for k, (ls, spot) in enumerate(laid.values()):          # each on a place of its own: laid flat as they are, two neighbours would meet along a seam and be one island again
        uv[ls] = spot - spot.min(0) + (2 + k % wide * cell, k // wide * cell)
    if joined: me.uv_layers.active.data.foreach_set('uv', uv.astype(np.float32).ravel()); me.update()
    return joined


def _crowded(objs, size=None, used=True, hits=None, shared=False):
    """What is wrong with the room these unwraps have in the pictures they share: too little of it used, or islands too close in a picture of
    `size`. Under 15 % used is a should fix, but a note when fewer than a hundred islands already reach across the picture. hits: _cover of them, when it is at hand. shared: they are the parts of a hero asset, which unwrap() cannot lay out one by one.
    Findings, [] when neither."""
    out = []; uvs = [_uvs(o).reshape(-1, 2) for o in objs]
    share = sum(_uv_area(o) for o in objs) if hits is None else float((hits > 0).sum()) / hits.size
    if not share or any(uv.min(initial=0) < -1e-4 or uv.max(initial=0) > 1 + 1e-4 for uv in uvs): return out      # no unwrap, or one that leaves the picture: that is said by itself
    def stacked():                                          # faces on top of each other are said by themselves. Drawing them takes seconds, so only when there is something to say
        nonlocal hits, share
        if hits is None: hits = _cover(objs, 512); share = float((hits > 0).sum()) / hits.size
        return (hits > 1).sum() > .02 * (hits > 0).sum()
    if share < 1.5 * CROWDED and stacked(): return out      # the area counts stacked faces twice, so near the line the picture itself is looked at
    got = [_islands(o) for o in objs]; n = sum(g[1] for g in got); small = sum(int((np.bincount(g[0]) < SCRAP).sum()) for g in got)
    fewer = 'bake a larger size=, or make the model of fewer parts'
    if used and share < CROWDED:
        all_ = np.concatenate(uvs); reach = float(np.ptp(all_, axis=0).max())
        what = f'only {share:.0%} of the picture is used, by {n:,} islands, {small:,} of them under ten faces: the texture is blurry for its size'
        if n < HEAP and reach > .9: out.append(note(what, 'These islands reach across the picture already: their shapes are what is left. Cut long pieces shorter, or bake a larger size='))
        else: out.append(should(what, fewer.capitalize() if shared else 'Unwrap it again with unwrap(obj, size=the size you bake), which joins scraps and fits the margin to their number, or join loose parts in the model'))
    if not size: return out
    fix = fewer if shared else 'bake a larger picture, or join loose parts: so many islands leave no room for more' if n > (CAP * size / APART) ** 2 else f'unwrap it with unwrap(obj, size={size}), or bake a larger picture'
    wide = _near(objs, size)                                # once: on a mesh of half a million triangles it takes seconds
    if not wide or stacked(): return out
    close = _near(objs, size, APART)
    if close: out.append(should(f'{len(close):,} of {n:,} islands lie under two pixels apart in a picture of {size}: their colours bleed into each other as soon as it is made half as large', fix[0].upper() + fix[1:]))
    else:
        close = wide
        out.append(note(f'{len(close):,} of {n:,} islands have a margin under two pixels in a picture of {size} (under four between them): colours may bleed when it is made a quarter as large', fix[0].upper() + fix[1:]))
    return out


def seams_by_angle(obj, degrees=28):
    me = obj.data; f = {}
    for p in me.polygons:
        for k in p.edge_keys: f.setdefault(k, []).append(p.normal)
    for e in me.edges:
        n = f.get(tuple(sorted(e.vertices)), []); e.use_seam = len(n) == 2 and n[0].length > 0 and n[1].length > 0 and n[0].angle(n[1]) > math.radians(degrees)


def stretch(obj):
    """How uneven the unwrap is, as one number: the larger of how much the texture density varies across the object and how far faces are
    squashed in one direction. 1 is perfect; above about 2 it shows."""
    r = _evenness(obj) if obj.data.uv_layers else {'stretch': 0.0, 'squash': 1.0}      # not report(): drawing the picture was 5 of 22 s on 500,000 triangles
    worst = max(r['stretch'], r['squash'])
    print(f'{obj.name}: texture density varies {r["stretch"]:.2f} times, squares are squashed {r["squash"]:.2f} to 1' + ('' if worst < 2 else ': add a seam or relax the islands'))
    return worst


def _wearing(obj, materials):
    """Which faces of obj have one of these materials (None: all), as a row of True and False."""
    slot = np.empty(len(obj.data.polygons), np.int32); obj.data.polygons.foreach_get('material_index', slot)
    return np.ones(len(slot), bool) if materials is None else np.isin(slot, [i for i, s in enumerate(obj.material_slots) if s.material in materials])


def _cover(objs, grid, materials=None):
    """How many faces lie over the middle of each pixel of a grid x grid picture, over all the objects together. materials: only faces that have one of these."""
    hits = np.zeros((grid, grid), np.int32); c = (np.arange(grid) + 0.5) / grid
    for obj in objs:
        me = obj.data
        if not me.uv_layers: continue
        uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2).astype(np.float64); me.calc_loop_triangles(); L = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('loops', L); T = uv[L.reshape(-1, 3)]
        if materials is not None: of = np.empty(len(me.loop_triangles), np.int32); me.loop_triangles.foreach_get('polygon_index', of); T = T[_wearing(obj, materials)[of]]
        area = np.abs((T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 1, 1] - T[:, 0, 1]) * (T[:, 2, 0] - T[:, 0, 0])) / 2
        for a, b, d in T[area > 1e-12]:
            x0, x1 = int(max(0, np.floor(min(a[0], b[0], d[0]) * grid))), int(min(grid, np.ceil(max(a[0], b[0], d[0]) * grid)))
            y0, y1 = int(max(0, np.floor(min(a[1], b[1], d[1]) * grid))), int(min(grid, np.ceil(max(a[1], b[1], d[1]) * grid)))
            if x1 <= x0 or y1 <= y0: continue
            X, Y = c[None, x0:x1], c[y0:y1, None]; den = (b[1] - d[1]) * (a[0] - d[0]) + (d[0] - b[0]) * (a[1] - d[1])
            u = ((b[1] - d[1]) * (X - d[0]) + (d[0] - b[0]) * (Y - d[1])) / den; v = ((d[1] - a[1]) * (X - d[0]) + (a[0] - d[0]) * (Y - d[1])) / den
            hits[y0:y1, x0:x1] += (u > 1e-5) & (v > 1e-5) & (u + v < 1 - 1e-5)
    return hits


def overlap(objs, grid=1024, materials=None):
    """The share of the covered picture that more than one face claims, over all the objects together: parts that share pictures must not
    share pixels either. materials: count only the faces that have one of these, for objects with more than one set of pictures."""
    hits = _cover(objs, grid, materials); on = int((hits > 0).sum()); return float((hits > 1).sum() / on) if on else 0.0


FLAT_ANGLE, FLAT_SHARE = 30, .25      # degrees a baked normal may lean before its pixel counts as far from flat, and the share of such pixels that is too many


def flatness(normal_map, low=None, angle=FLAT_ANGLE, quiet=False):
    """The share of a baked normal map (a path, or an image) that is far from flat, more than `angle` degrees off straight out. A good bake is
    nearly all flat colour, with marks at creases: much of it far off means the light mesh does not follow the detailed one. low: the light
    object or objects, so that only the pixels their UVs cover are counted. Pass it: without, every pixel that is not black counts, and the
    flat blue that a bake leaves round the islands makes the share read low, which is said. Returns {'share',
    'covered', 'notes'}."""
    path = normal_map if isinstance(normal_map, str) else bpy.path.abspath(normal_map.filepath)
    dirty = not isinstance(normal_map, str) and normal_map.is_dirty        # changed since it was saved: the file is not what it is now
    img = bpy.data.images.load(path, check_existing=False) if path and os.path.isfile(path) and not dirty else normal_map
    if isinstance(img, str): raise ValueError(f'there is no picture at {normal_map}')
    mine = img is not normal_map
    if mine: img.colorspace_settings.name = 'Non-Color'          # read as it is written: a 16-bit picture read as colour comes back bent
    w, h = img.size; px = _pixels(img).reshape(h, w, 4); name = os.path.basename(path or img.name)
    if mine: bpy.data.images.remove(img)
    v = px[..., :3] * 2 - 1; lean = np.degrees(np.arccos(np.clip(v[..., 2] / np.maximum(np.linalg.norm(v, axis=2), 1e-9), -1, 1)))
    if low is not None:
        if w != h: raise ValueError(f'{name} is {w} x {h}: coverage by UVs is worked out for a square picture')
        on = _cover(list(low) if isinstance(low, (list, tuple)) else [low], w) > 0
    else: on = px[..., :3].max(axis=2) > .02
    share = float((lean[on] > angle).mean()) if on.any() else 0.0; N = []
    if low is None: N.append(note(f'{name} was counted whole, the empty background too: the share may read low', 'Pass low=, the light object or objects'))
    if share > FLAT_SHARE: N.append(should(f'{share:.0%} of {name} leans more than {angle} degrees: the light mesh does not follow the detailed one', 'Lay the light mesh closer (quads.skin or more faces), and bevel or mark sharp its hard corners'))
    finding.done(N, name, 'uv_bake.flatness', quiet, f'{name}: {share:.1%} of it leans more than {angle} degrees')
    return {'share': share, 'covered': float(on.mean()), 'notes': N}


def _evenness(obj):
    """{'stretch', 'squash', 'collapsed', 'outside'} of report(), which is all that stretch() needs: no picture is drawn and no island looked for."""
    me = obj.data; r = {'stretch': 0.0, 'squash': 1.0, 'collapsed': 0, 'outside': 0.0}
    uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    me.calc_loop_triangles(); n = len(me.loop_triangles)
    L = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get('loops', L); T = uv[L.reshape(n, 3)]
    V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3) @ np.array(obj.matrix_world.to_3x3()).T
    I = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get('vertices', I); P = V[I.reshape(n, 3)]       # real size: the object's scale counts
    A3 = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2
    A2 = np.abs((T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 1, 1] - T[:, 0, 1]) * (T[:, 2, 0] - T[:, 0, 0])) / 2
    real = A3 > 1e-12
    r['collapsed'] = int((real & (A2 < 1e-12) & (A3 > 1e-3 * (np.median(A3) if n else 0))).sum())      # a sliver a thousandth the size of its neighbours is never seen
    r['outside'] = float(((T.min((1, 2)) < -1e-4) | (T.max((1, 2)) > 1 + 1e-4)).mean()) if n else 0.0
    if real.any() and (A2[real] > 1e-12).any():
        of = np.empty(n, np.int32); me.loop_triangles.foreach_get('polygon_index', of)
        d = np.sqrt(A2[real] / (A3 * _weight_of(me)[of])[real]); w = A3[real]; k = np.argsort(d); cw = np.cumsum(w[k]) / w.sum()
        lo, mid, hi = (d[k][min(len(d) - 1, np.searchsorted(cw, q))] for q in (.02, .5, .98))
        r['stretch'] = float(max(hi / max(mid, 1e-9), mid / max(lo, 1e-9)))
        ok = real & (A2 > 1e-12)                            # how a small square of the picture lies on the surface: its long side over its short one
        d1, d2 = T[ok, 1] - T[ok, 0], T[ok, 2] - T[ok, 0]; e1, e2 = P[ok, 1] - P[ok, 0], P[ok, 2] - P[ok, 0]; det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
        ju = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det[:, None]; jv = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det[:, None]
        a, b, c = (ju * ju).sum(1), (ju * jv).sum(1), (jv * jv).sum(1); h = np.sqrt(np.maximum((a - c) ** 2 / 4 + b * b, 0)); m = (a + c) / 2
        q = np.sqrt((m + h) / np.maximum(m - h, 1e-20)); k = np.argsort(q); cw = np.cumsum(A3[ok][k]) / A3[ok].sum()
        r['squash'] = float(q[k][min(len(q) - 1, np.searchsorted(cw, .95))])
    return r


def report(obj, grid=256, quiet=False, bake=False, size=None):
    """Measure an unwrap. bake=True: it will be baked or painted on, so faces that share a place or leave the square are a must fix. Without it
    they are notes, because a repeating texture and mirrored halves do both on purpose. size: the size that will be baked: islands under two
    pixels apart in it are a should fix, a margin under two pixels (under four apart) a note. Returns {'stretch', 'squash', 'overlap', 'outside', 'used', 'collapsed', 'islands', 'small', 'notes'}.
    islands: how many pieces the unwrap is in. small: how many of them have under ten faces.
    stretch: the biggest and smallest texture density over the median. squash: how far a checker square is pulled into a rectangle (the
    worst twentieth of the surface; an even 4 to 1 squeeze leaves the density alone and shows only here). overlap: the share of the covered area claimed by more than one face - a bake writes both faces to the same pixels.
    outside: the share of faces that leave the 0 to 1 square. used: how much of the square is covered (0.6 to 0.8 is a good pack, under 0.15
    a should fix, except on a part of a hero asset, which shares its pictures with the others).
    collapsed: faces with area on the model and none in the unwrap."""
    me = obj.data; r = {'stretch': 0.0, 'squash': 1.0, 'overlap': 0.0, 'outside': 0.0, 'used': 0.0, 'collapsed': 0, 'islands': 0, 'small': 0, 'notes': []}
    if not me.uv_layers:
        r['notes'].append(must('no UV layer: nothing can be baked or painted', 'Unwrap first (unwrap(obj))', object=obj.name, check='uv_bake.report')); return r
    r.update(_evenness(obj))
    hits = _cover([obj], grid)
    covered = int((hits > 0).sum())
    r['used'] = covered / grid ** 2; r['overlap'] = float((hits > 1).sum() / covered) if covered else 0.0
    own, r['islands'], _ = _islands(obj); r['small'] = int((np.bincount(own) < SCRAP).sum())
    N = r['notes']
    if r['squash'] > 1.6: N.append(should(f'squares are squashed {r["squash"]:.1f} to 1: the checker shows rectangles, and a texture is sharp one way and blurred the other', 'Apply the scale and unwrap again, or scale the island back'))
    if r['collapsed']: N.append(must(f'{r["collapsed"]} faces have no area in the unwrap: they get one smeared pixel', 'Unwrap them again'))
    grade = must if bake else note
    if r['overlap'] > 0.02: N.append(grade(f'{r["overlap"]:.0%} of the unwrap is claimed by more than one face: a bake or a painted texture writes them over each other', 'Pack the islands apart (mirrored halves may share on purpose, but not in a bake)'))
    if r['outside'] > 0.001: N.append(grade(f'{r["outside"]:.0%} of the faces leave the 0 to 1 square: they wrap round to the other side of the picture', 'Pack the islands (a repeating texture may leave it on purpose, but not in a bake)'))
    if r['stretch'] > 2: N.append(should(f'texture density varies {r["stretch"]:.1f} times: squares of the checker turn into strips', 'Apply the scale, add a seam or average the island scale'))
    if not r['outside'] > 0.001:
        crowd = _crowded([obj], size, used=not obj.get('hero files'), hits=hits, shared=bool(obj.get('hero files'))); N += crowd
        if 0 < r['used'] < ENOUGH and not r['overlap'] > 0.02 and not any('picture is used' in c for c in crowd): N.append(note(f'only {r["used"]:.0%} of the picture is used, so the texture is blurrier than its size', 'unwrap() with margin= left out fits the margin; what is left is their shapes: cut along seams that give squarer pieces, or bake larger'))
    finding.done(N, obj.name, 'uv_bake.report', quiet, f'{obj.name}: unwrap is sound (density varies {r["stretch"]:.2f} times, squares squashed {r["squash"]:.2f} to 1, {r["used"]:.0%} of the picture used by {r["islands"]:,} islands)')
    return r


def checker(obj, squares=24):
    m = bpy.data.materials.new('uv checker')
    if hasattr(m, 'use_nodes') and not m.use_nodes: m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); c = nt.nodes.new('ShaderNodeTexChecker'); t = nt.nodes.new('ShaderNodeTexCoord'); c.inputs['Scale'].default_value = squares
    c.inputs['Color1'].default_value, c.inputs['Color2'].default_value = (.8, .25, .1, 1), (.9, .9, .85, 1)
    nt.links.new(t.outputs['UV'], c.inputs['Vector']); nt.links.new(c.outputs[0], b.inputs['Base Color']); obj.data.materials.clear(); obj.data.materials.append(m)
    return m


MAPS = {'color': 'sRGB', 'normal': 'Non-Color', 'roughness': 'Non-Color', 'ao': 'Non-Color', 'metallic': 'Non-Color', 'emission': 'sRGB', 'alpha': 'Non-Color', 'transmission': 'Non-Color'}      # picture: colour space


KEPT = ('IOR', 'Specular IOR Level', 'Specular Tint', 'Coat Weight', 'Coat Roughness', 'Coat IOR', 'Coat Tint', 'Sheen Weight', 'Sheen Roughness', 'Sheen Tint', 'Subsurface Weight',
        'Subsurface Radius', 'Subsurface Scale', 'Anisotropic')      # no picture is made of these: a finished material gets the value of the one it stands for
MATTER = ('Coat Weight', 'Sheen Weight', 'Subsurface Weight', 'Anisotropic')      # and these are missed when they vary, because then there is no one value


@contextlib.contextmanager
def _workshop(parts=(), given=()):
    """A scene to bake in, and the user's own back afterwards: renderer, samples, world, what is selected, active, hidden. `parts` are shown for
    the time of it. When the work inside fails, everything it had made is thrown away too, and the objects in `given` get their own mesh back first:
    Blender deletes an object together with the mesh it uses."""
    sc, vl = bpy.context.scene, bpy.context.view_layer
    if vl.objects.active and vl.objects.active.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    owned = (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.worlds, bpy.data.node_groups)
    before = [{x.session_uid for x in kind} for kind in owned]
    was = (sc.render.engine, sc.cycles.samples, sc.world); chosen, active = [o for o in vl.objects if o.select_get()], vl.objects.active
    seen = {o: (o.hide_viewport, o.hide_render) for o in sc.objects}; eyes = {o: o.hide_get() for o in vl.objects}      # an excluded collection is in the scene and not in the view layer
    own = {o: (o.data, [(s.link, s.material) for s in o.material_slots]) for o in given}
    try:
        for o in parts: o.hide_viewport = False; o.hide_set(False)
        yield
    except BaseException:
        sc.world = was[2]
        for o, (me, slots) in own.items():
            o.data = me
            for s, (link, m) in zip(o.material_slots, slots): s.link = link; s.material = m
        for kind, old in zip(owned, before):
            for x in [x for x in kind if x.session_uid not in old]: kind.remove(x)
        raise
    finally:
        sc.render.engine, sc.cycles.samples, sc.world = was
        for o, (view, render) in seen.items(): o.hide_viewport, o.hide_render = view, render
        for o, eye in eyes.items(): o.hide_set(eye)
        vl.update()
        for o in vl.objects: o.select_set(o in chosen)
        vl.objects.active = active


@contextlib.contextmanager
def _new_pictures(out):
    """A folder beside `out` to write pictures to: yields ('<folder>/<name of out>', a function that puts {map: path} where they belong and returns the
    new paths). A bake that fails has then not touched the pictures of the one before."""
    folder = os.path.dirname(os.path.abspath(out)); os.makedirs(folder, exist_ok=True)
    def keep(files):
        kept = {k: os.path.join(folder, os.path.basename(f)) for k, f in files.items()}
        for k, f in files.items(): os.replace(f, kept[k])
        for i in bpy.data.images:                           # one that is open already still shows the old picture
            if i.source == 'FILE' and not i.packed_file and os.path.abspath(bpy.path.abspath(i.filepath)) in kept.values(): i.reload()
        return kept
    with tempfile.TemporaryDirectory(prefix='.bake ', dir=folder) as d: yield os.path.join(d, os.path.basename(out)), keep


@contextlib.contextmanager
def _worn(objs, plain):
    """The materials of these objects, ready to be swapped for stand-ins: yields a function that takes {material: stand-in}. A slot that is
    empty, and an object without slots, shows `plain`. Every slot is as it was afterwards."""
    none = [o for o in objs if not len(o.material_slots)]
    for o in none:
        if not len(o.material_slots): o.data.materials.append(None)
    was = [(s, s.material) for o in objs for s in o.material_slots]
    def wear(of):
        for s, m in was: s.material = of[m or plain]
    try: yield wear
    finally:
        for s, m in was: s.material = m
        for o in none: o.data.materials.clear()


def _sources(objs): return {s.material for o in objs for s in o.material_slots if s.material}


def _extra(materials):
    """What these materials have beyond colour, roughness, metal and bumps, and where: {'emission' | 'alpha' | 'transmission': {material: value or channels.VARIES}}."""
    out = {}
    for k in ('emission', 'alpha', 'transmission'):
        got = {m: channels.read(m, k) for m in materials}
        if any(v not in (None, channels.NEUTRAL[k]) for v in got.values()): out[k] = {m: channels.NEUTRAL[k] if v is None else v for m, v in got.items()}
    return out


def _shot(k, low, high, picture, reach, margin, clear=True, **more):
    """One bake of what `high` (or low itself) shows onto the picture that the materials of `low` point to."""
    kind = {'normal': 'NORMAL', 'way': 'NORMAL', 'ao': 'AO', 'place': 'POSITION'}.get(k, 'EMIT')
    if high: more.update(use_selected_to_active=True, use_cage=True, cage_extrusion=reach, max_ray_distance=reach * 3)
    _only(low, *([high] if high else [])); bpy.ops.object.bake(type=kind, margin=margin, use_clear=clear, **more)


def _aim(mat, img):
    """Make a picture the one that a bake onto this material writes to."""
    n = mat.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; mat.node_tree.nodes.active = n


def _saved(img, path):
    img.filepath_raw, img.file_format = path, 'PNG'; img.save(); return path


def bake_set(low, high=None, out='baked', size=2048, maps=('color', 'normal', 'roughness', 'ao'), reach=None, margin=None, samples=16):
    """Bake to PNG files and give `low` a plain material made of them. reach: how far outside the low model to start looking for the high one
    (default 3.5 % of its size): too small leaves holes, too large picks up neighbours. Both models must sit in the same place. Colour is
    baked without light. A normal map changes the shading, never the outline: if the outline is wrong, the low model needs more shape.
    Metal, glow, holes (alpha) and glass get a map of their own by themselves when the source has any. They are read from the shader graph,
    through node groups and mixes (channels.py), because Blender has no pass for them.
    The normal map is saved with 16 bits a channel: 8 bits show as steps on smooth, shiny surfaces.
    Where a ray finds nothing of the high model Blender writes a flat normal and black, and the picture looks clean: that is measured and said.
    margin: how far the colour is spread past the edge of every island, in pixels; between two islands each takes the side nearer to it.
    An unwrap that uses under 15 % of the picture, or has islands too close at `size`, is said before the bake starts."""
    _reachable([low] + [high] * bool(high))
    reach = reach or max(low.dimensions) * .035; margin = margin or max(4, size // 64); files, glow = {}, 1.0
    with _workshop([low] + [high] * bool(high)), _new_pictures(out) as (draft, keep):
        sc = bpy.context.scene; sc.render.engine = 'CYCLES'; plain = bpy.data.materials.new('bake plain'); shown = high or low
        if not low.data.uv_layers: unwrap(low, size=size)
        finding.done(_crowded([low], size), low.name, 'uv_bake.bake_set')
        source = _sources([shown]) | {plain}; maps = tuple(maps) + tuple(k for k in _extra(source) if k not in maps)
        if 'metallic' not in maps and any(channels.read(m, 'metallic') not in (None, 0.0) for m in source): maps += ('metallic',)
        target = bpy.data.materials.new('bake target'); own = _sources([low]) | {plain}
        with _worn([low], plain) as dress, _worn([high] if high else [], plain) as dress_high:
            for k in maps:
                img = bpy.data.images.new(f'{os.path.basename(out)}_{k}', size, size, alpha=False, float_buffer=k in ('normal', 'emission')); img.colorspace_settings.name = MAPS[k]
                sc.cycles.samples = samples if k == 'ao' else 4
                with channels.doubles(source, k) as of:
                    if high: _aim(target, img); dress(dict.fromkeys(own, target)); dress_high(of)
                    else:
                        for m in of.values(): _aim(m, img)
                        dress(of)
                    _shot(k, low, high, img, reach, margin)
                if k == 'emission': glow = _dimmed(img)
                files[k] = _saved(img, f'{draft}_{k}.png')
        for m in (plain, target): bpy.data.materials.remove(m)
        files = keep(files)
    m = _finish(low.name + ' baked', files, 0, {'emission': glow}); low.data.materials.clear(); low.data.materials.append(m)
    if high:
        miss = missed(low, high, reach)
        if miss > MISS: finding.done([(must if miss > .1 else should)(f'{miss:.1%} of the surface found nothing of {high.name} within reach: flat normals and black there, in a picture that looks clean', 'Close the holes in the high model, put both in the same place, or raise reach=')], low.name, 'uv_bake.bake_set')
    return files


def _shut(obj, layer, over=()):
    """Which collection keeps obj out of sight or out of the render, and by which switch; None when at least one way to it is open."""
    why = []
    def walk(at, over):
        if at.exclude: return False
        c = at.collection; over = over + [f'{c.name} ({w})' for on, w in ((at.hide_viewport, 'open its eye'), (c.hide_viewport, 'switch it on in viewports'), (c.hide_render, 'switch it on in renders')) if on]
        if obj.name in c.objects:
            if not over: return True
            why.append(over)
        return any(walk(x, over) for x in at.children)
    return None if walk(layer, list(over)) or not why else ', '.join(min(why, key=len))


def _reachable(objs):
    """Say it in one sentence, before anything is made, when an object cannot be baked."""
    vl = bpy.context.view_layer; vl.update()
    odd = [o.name for o in objs if o.type != 'MESH']
    if odd: raise ValueError(f'these are not meshes: {", ".join(odd)}')
    away = [o.name for o in objs if o.name not in vl.objects]
    if away: raise ValueError(f'not in this view layer, so they cannot be baked: {", ".join(away)}. Put them in the scene, or tick their collection (exclude) in the outliner')
    for o in objs:
        shut = _shut(o, vl.layer_collection)
        if shut: raise ValueError(f'{o.name} cannot be baked while its collection is hidden: {shut}')
    empty = [o.name for o in objs if not len(o.data.polygons) and not o.modifiers]
    if empty: raise ValueError(f'these have no faces: {", ".join(empty)}')


def _dimmed(img):
    """Bring a glow into the range a picture file can hold, and return the strength that brings it back."""
    a = _pixels(img); top = float(a[:, :3].max())
    if top > 1: a[:, :3] /= top; img.pixels.foreach_set(a.ravel())
    return max(top, 1.0)


def missed(low, high, reach, points=4000):
    """The share of the light surface from which a ray, as the bake sends it, finds nothing of the detailed one. No bake is needed to know."""
    import random
    a, b = quads._evaluated(low), quads._evaluated(high); tree = quads._tree(b); a.calc_loop_triangles(); tris = list(a.loop_triangles); r = random.Random(1); q = high.matrix_world.to_quaternion().inverted()
    M = q.to_matrix() @ low.matrix_world.to_quaternion().to_matrix(); t = q @ (low.matrix_world.translation - high.matrix_world.translation); lost = 0; pick = r.choices(tris, [x.area + 1e-12 for x in tris], k=points) if tris else []
    N = [n.vector.copy() for n in a.corner_normals]
    for x in pick:
        u, v = r.random(), r.random(); u, v = (1 - u, 1 - v) if u + v > 1 else (u, v); w = (1 - u - v, u, v); p = sum((a.vertices[i].co * k for i, k in zip(x.vertices, w)), Vector()); n = sum((N[i] * k for i, k in zip(x.loops, w)), Vector()).normalized()
        lost += tree.ray_cast(M @ (p + n * reach) + t, -(M @ n), reach * 3)[0] is None
    bpy.data.meshes.remove(a); bpy.data.meshes.remove(b); return lost / max(1, len(pick))


def pack_orm(files, out=None):
    """Join occlusion, roughness and metallic into one picture, in red, green and blue: the layout glTF, Unreal and Godot read. files: what
    bake_set returned. A missing map is filled with its neutral value (no occlusion, not metal). Returns the path of the new picture."""
    def read(k, fill):
        if k not in files: return None, fill
        img = bpy.data.images.load(files[k], check_existing=False); w, h = img.size
        a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img); return (w, h), a.reshape(-1, 4)[:, 0]
    got = [read('ao', 1.0), read('roughness', 0.5), read('metallic', 0.0)]; size = next(s for s, _ in got if s)
    px = np.ones((size[0] * size[1], 4), np.float32)
    for i, (s_, a) in enumerate(got): px[:, i] = a
    out = out or os.path.commonprefix([files[k] for k in files]).rstrip('_') + '_orm.png'
    img = bpy.data.images.new('orm', size[0], size[1], alpha=False); img.colorspace_settings.name = 'Non-Color'; img.pixels.foreach_set(px.ravel())
    img.filepath_raw, img.file_format = out, 'PNG'; img.save(); bpy.data.images.remove(img)
    return out


# ------------------------------------------------------------------ a whole model, part by part
def _faces_by_edge(me):
    e = {}
    for p in me.polygons:
        for k in p.edge_keys: e.setdefault(k, []).append(p.index)
    return e


def patches(obj, count=None, rounds=4, turn=-.3):
    """Mark seams that cut a grown shape into about `count` rounded patches, each of which lies flat with little stretch (default: by the
    number of faces). For rocks, bodies, hair and anything a quad mesh was laid over: cutting such a shape by angle leaves dozens of slivers,
    and a quarter of the picture is used instead of a half. turn: how far a face may turn away from its patch (the cosine): .5 for things with
    corners, where one patch folded round a box is pulled out of shape. Returns the number of patches."""
    me = obj.data; F = me.polygons; n = len(F)
    if not n: return 0
    size = max(obj.dimensions) or 1; edges = _faces_by_edge(me); near = [[] for _ in range(n)]
    for fs in edges.values():
        if len(fs) == 2: near[fs[0]].append(fs[1]); near[fs[1]].append(fs[0])
    N, C, A = [p.normal.copy() for p in F], [p.center.copy() for p in F], [p.area for p in F]
    def grow(seeds, faces):
        own = {}; heap = [(0.0, i, s) for i, s in enumerate(seeds)]; axis = [N[s] for s in seeds]; heapq.heapify(heap)
        while heap:
            c, i, f = heapq.heappop(heap)
            if f in own: continue
            own[f] = i
            for g in near[f]:
                if g not in own and g in faces: heapq.heappush(heap, (c + (C[g] - C[f]).length / size * (1 + 8 * (1 - N[g].dot(axis[i])) ** 2), i, g))
        return own
    def split(faces, k):                                    # Lloyd: grow k patches, move each start to the middle of its patch, grow again
        faces = set(faces); first = next(iter(faces)); seeds = [first]; d = {f: (C[f] - C[first]).length + .3 * size * (1 - N[f].dot(N[first])) for f in faces}
        while len(seeds) < min(k, len(faces)):
            j = max(d, key=d.get); seeds.append(j)
            for f in faces: d[f] = min(d[f], (C[f] - C[j]).length + .3 * size * (1 - N[f].dot(N[j])))
        for r in range(rounds):
            own = grow(seeds, faces); parts = {}
            for f, i in own.items(): parts.setdefault(i, []).append(f)
            if r == rounds - 1: return list(parts.values())
            seeds = []
            for fs in parts.values():
                a = sum(A[f] for f in fs) or 1; mid = sum((C[f] * A[f] for f in fs), Vector()) / a; way = sum((N[f] * A[f] for f in fs), Vector()).normalized()
                seeds.append(min(fs, key=lambda f: (C[f] - mid).length / size + .05 * (1 - N[f].dot(way))))
    def flat(fs):                                           # one rim, no holes, and nothing turned away from the rest: it can be laid down without a cut
        fs_ = set(fs); es = {k for f in fs for k in F[f].edge_keys}; vs = {v for f in fs for v in F[f].vertices}
        if len(vs) - len(es) + len(fs) != 1: return False
        way = sum((N[f] * A[f] for f in fs), Vector()).normalized(); return min(N[f].dot(way) for f in fs) > turn
    islands, seen = [], set()
    for f in range(n):
        if f in seen: continue
        todo, one = [f], []; seen.add(f)
        while todo:
            g = todo.pop(); one.append(g)
            for h in near[g]:
                if h not in seen: seen.add(h); todo.append(h)
        islands.append(one)
    count = count or max(1, round(math.sqrt(n) / 2.3)); todo = []; done = []
    for one in islands: todo += split(one, max(1, round(count * len(one) / n)))
    while todo:
        fs = todo.pop()
        if len(fs) < 2 or flat(fs): done.append(fs)
        else: todo += split(fs, 2)
    own = {f: i for i, fs in enumerate(done) for f in fs}; mean = sum(A) / len(done)
    for i in sorted(range(len(done)), key=lambda i: sum(A[f] for f in done[i])):          # a sliver goes to the neighbour it shares the most edges with
        if sum(A[f] for f in done[i]) > .12 * mean: break
        beside = {}
        for f in done[i]:
            for g in near[f]:
                if own[g] != i: beside[own[g]] = beside.get(own[g], 0) + 1
        for j in sorted(beside, key=beside.get, reverse=True):
            if flat(done[j] + done[i]):
                for f in done[i]: own[f] = j
                done[j] += done[i]; done[i] = []; break
    done = [fs for fs in done if fs]
    for e in me.edges: fs = edges.get(tuple(sorted(e.vertices)), []); e.use_seam = len(fs) == 2 and own[fs[0]] != own[fs[1]]
    return len(done)


def unwrap_together(objs, gap=1 / 128, cut=True, weight=None, factors=None, size=2048):
    """One unwrap for several objects: every part has its own place in the same square, and the same number of pixels per metre. gap: the
    space between pieces, as a share of the picture (1/128 is 16 pixels at 2048). cut=False keeps the seams that are marked.
    weight: {object, material or a name: how many times the pixels a square metre of it gets}; what is not named weighs 1, and an object's weight and its
    material's multiply. What each part got of a picture of `size` is then printed (pixels(objs, size) has it as data)."""
    if weight: factors = _factors(objs, _weighed(weight, objs))         # factors: the weight of every face already worked out, as bake_hero_asset does
    for o in objs:
        if o.data.users > 1: o.data = o.data.copy()
    with _square(*objs): _together(objs, gap, cut, factors)
    got = pixels(objs, size)
    if weight: _tell(got, size)
    finding.show(_starved(got, size))


def _together(objs, gap, cut, factors=None):
    """The work of unwrap_together, on parts that are ready for it."""
    for o in objs:
        for at in [a.name for a in o.data.attributes if a.name.startswith(WEIGHED)]: o.data.attributes.remove(o.data.attributes[at])
        while len(o.data.uv_layers): o.data.uv_layers.remove(o.data.uv_layers[0])
        o.data.uv_layers.new(name='UVMap')
        if cut: patches(o)
    def lay(some, how):
        _only(some[0], *some); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.unwrap(method=how, margin=0); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode='OBJECT')
    lay(objs, 'MINIMUM_STRETCH'); left = list(objs)
    for turn in (.5, .8) if cut else ():                    # a patch that was folded round a corner is pulled out of shape: cut those parts again, nearer to their corners
        left = [o for o in left if (r := report(o, quiet=True))['squash'] > 1.6 or r['stretch'] > 2 or r['collapsed']]
        if not left: break
        for o in left: patches(o, turn=turn)
        lay(left, 'ANGLE_BASED')                            # on the long thin faces of a bevel the other method stays squashed 4 to 1; flat pieces come out exact with this one
    _only(objs[0], *objs); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    for o, f in zip(objs, factors or []): _scale(o, f); _keep_weight(o, f)
    area = sum(_uv_area(o) for o in objs); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.select_all(action='SELECT')
    # 'FRACTION' finds its scale by packing a dozen times over, which takes minutes on some shapes: work the scale out first and add the gap once (on both sides of every piece)
    bpy.ops.uv.pack_islands(rotate=True, margin_method='ADD', margin=gap / 2 * math.sqrt(area / FILL), shape_method='CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT')


FILL = .62                                                  # the share of the picture a pack usually covers


WEIGHTS = (1 / 64, 64)                                      # the least and the most a part can be weighed


def _weighed(weight, objs, materials=None):
    """weight= in one shape, {('object' or 'material' or 'name', name): factor}, or a refusal that says what there is. materials: those to be found on the
    objects, when they are not the ones they wear."""
    if not hasattr(weight, 'items'): raise ValueError(f'weight is a dict, {{part, material or its name: how many times the pixels}}, not {weight!r}')
    there = {('object', o.name) for o in objs} | {('material', m.name) for m in (_sources(objs) if materials is None else materials)}
    out = {}
    for key, w in weight.items():
        if not isinstance(key, (str, bpy.types.Material, bpy.types.Object)): raise ValueError(f'weight names parts by object, material or name, not by {key!r}')
        if isinstance(w, bool) or not isinstance(w, (int, float, np.integer, np.floating)) or not WEIGHTS[0] <= w <= WEIGHTS[1]: raise ValueError(f'a weight is a number from {WEIGHTS[0]:.3g} to {WEIGHTS[1]}, not {w!r}')
        kind = 'name' if isinstance(key, str) else 'material' if isinstance(key, bpy.types.Material) else 'object'
        name = key if isinstance(key, str) else key.name
        if not any(n == name and kind in ('name', k) for k, n in there): raise ValueError(f'weight names {name!r}, which is no part and no material here. There are: {", ".join(sorted({n for _, n in there}))}')
        out[kind, name] = float(w)
    for o, f in zip(objs, _factors(objs, out)):
        if len(f) and not WEIGHTS[0] <= f.min() <= f.max() <= WEIGHTS[1]: raise ValueError(f'{o.name}: the weights of the part and of its material multiply to {f.max() if f.max() > WEIGHTS[1] else f.min():.5g}, outside {WEIGHTS[0]:.3g} to {WEIGHTS[1]}')
    return out


def _factors(objs, weights, own=None):
    """The weight of every face of every object, one array each: the object's times the material's. A name that both carry counts once.
    own: {object: (name to weigh it by, [materials], [index of each face])} in place of its own (the light part of a hero goes by its detailed one)."""
    out = []
    for o in objs:
        called, mats, index = own[o] if own else (o.name, [s.material for s in o.material_slots], _of_faces(o, 'material_index', np.int32))
        at = weights.get(('object', called), weights.get(('name', called), 1.0))
        by = [at * (weights.get(('material', m.name)) or (m.name != called and weights.get(('name', m.name))) or 1.0) if m else at for m in mats or [None]]
        out.append(np.array(by)[np.clip(np.asarray(index, np.int64), 0, len(by) - 1)])
    return out


def _of_faces(obj, key, kind):
    a = np.empty(len(obj.data.polygons), kind); obj.data.polygons.foreach_get(key, a); return a


def _scale(obj, factor):
    """Make every island as many times larger in area as its faces weigh, each about its own middle, and cut an island where the weight changes.
    The islands then lie over each other: pack them."""
    if not len(obj.data.polygons): return
    own, n, _ = _islands(obj); uv, face, _ = _loops(obj.data); kinds, kind = np.unique(factor, return_inverse=True)
    group = own[face] * len(kinds) + kind.ravel()[face]; many = np.bincount(group, minlength=n * len(kinds))
    mid = np.stack([np.bincount(group, uv[:, i], n * len(kinds)) for i in (0, 1)], 1) / np.maximum(many, 1)[:, None]
    _put(obj, mid[group] + (uv - mid[group]) * np.sqrt(factor[face])[:, None])


WEIGHED = 'uv weight '                                      # and the name of the UV layer it belongs to


def _face_areas(me):
    """The area of every face in the active unwrap."""
    uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2).astype(np.float64)
    start = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get('loop_start', start); many = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get('loop_total', many)
    face = np.repeat(np.arange(len(many)), many); loop = start[face] + np.arange(len(face)) - np.repeat(np.cumsum(many) - many, many)
    after = np.where(loop + 1 < start[face] + many[face], loop + 1, start[face]); a, b = uv[loop] - uv[start[face]], uv[after] - uv[start[face]]
    return np.abs(np.bincount(face, a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], len(many))) / 2


def _face_surfaces(me):
    a = np.empty(len(me.polygons), np.float32); me.polygons.foreach_get('area', a); return a.astype(np.float64)


def _keep_weight(obj, factor):
    """Write the weights of the active UV layer on the mesh, so that report() does not take the difference they make for an uneven unwrap; None takes
    them off."""
    me = obj.data; name = WEIGHED + me.uv_layers.active.name; at = me.attributes.get(name)
    if at: me.attributes.remove(at)
    if factor is not None and len(factor) and np.ptp(factor) > 0: me.attributes.new(name, 'FLOAT', 'FACE').data.foreach_set('value', np.asarray(factor, np.float32))


def _weight_of(me):
    """The weight of every face in the active unwrap: 1 where none is kept (a face joined in from elsewhere reads 0 and counts as 1), and everywhere
    when the densities are more even without the weights than with them, so the unwrap is no longer the weighted one. Nothing else is asked of it, so
    it holds after faces are cut, joined or thinned out. The weights of a layer that has since been renamed are found by trying them."""
    ones = np.ones(len(me.polygons), np.float32); layers = {l.name for l in me.uv_layers}; own = WEIGHED + me.uv_layers.active.name
    for name in [own] + [a.name for a in me.attributes if a.name.startswith(WEIGHED) and a.name[len(WEIGHED):] not in layers]:
        at = me.attributes.get(name)
        if not at or at.domain != 'FACE' or at.data_type != 'FLOAT' or len(at.data) != len(ones): continue
        w = ones.copy(); at.data.foreach_get('value', w); w[w <= 0] = 1
        surface = np.empty(len(ones), np.float32); me.polygons.foreach_get('area', surface); flat = _face_areas(me); real = (flat > 1e-12) & (surface > 1e-12)
        if not real.any(): continue
        def spread(weight):
            d = np.log(flat[real] / surface[real] / weight[real]); return float((np.abs(d - np.median(d)) * surface[real]).sum())
        if spread(w) <= spread(ones): return w
    return ones


def pixels(objs, size=2048):
    """What each part really got of a picture of `size`: {name: {'pixels', 'per metre' (pixels along a metre), 'm2' (its surface)}}. An object with faces
    of more than one material has a row for each, 'object / material'; a baked material is named after the one it stands for."""
    out, area_of = {}, {}
    for o in objs:
        me = o.data
        if not me.uv_layers: raise ValueError(f'{o.name} has no UV layer: unwrap it first')
        uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2).astype(np.float64)
        me.calc_loop_triangles(); n = len(me.loop_triangles); L = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get('loops', L); T = uv[L.reshape(-1, 3)]
        I = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get('vertices', I); V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', V)
        P = (V.reshape(-1, 3) @ np.array(o.matrix_world.to_3x3()).T)[I.reshape(-1, 3)]; of = np.empty(n, np.int32); me.loop_triangles.foreach_get('polygon_index', of)
        flat = np.abs((T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 1, 1] - T[:, 0, 1]) * (T[:, 2, 0] - T[:, 0, 0])) / 2 * size ** 2
        real = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2
        slot = _of_faces(o, 'material_index', np.int32)[of]; used = np.unique(slot)
        for i in used:
            m = o.material_slots[i].material if i < len(o.material_slots) else None; pick = slot == i; got, area = float(flat[pick].sum()), float(real[pick].sum())
            name = o.name if len(used) < 2 else f'{o.name} / {m.get("source", m.name) if m else "no material"}'
            before = area_of.get(name, (0.0, 0.0)); area_of[name] = got, area = before[0] + got, before[1] + area          # two slots may hold one material
            out[name] = {'pixels': int(round(got)), 'per metre': math.sqrt(got / area) if area else 0.0, 'm2': area}
    return out


def _tell(got, size):
    whole = sum(r['pixels'] for r in got.values()) or 1
    print(f'what each part got of the {size} x {size} picture:')
    for name, r in sorted(got.items(), key=lambda x: -x[1]['pixels']): print(f'  {name}: {r["pixels"]:,} pixels ({r["pixels"] / size ** 2:.1%}), {r["per metre"]:,.0f} to a metre')


STARVED = 256                                               # pixels: a part with fewer than a square of 16 has no picture to speak of


def _starved(got, size):
    return [should(f'{name}: only {r["pixels"]:,} pixels of the {size} x {size} picture', 'Weigh it more, or the others less, or bake larger') for name, r in got.items() if r['m2'] and r['pixels'] < STARVED]


def _uv_area(obj):
    """The area of the unwrap, in squares of the picture."""
    me = obj.data; uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2).astype(np.float64)
    me.calc_loop_triangles(); L = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('loops', L); T = uv[L.reshape(-1, 3)]
    return float(np.abs((T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 1, 1] - T[:, 0, 1]) * (T[:, 2, 0] - T[:, 0, 0])).sum() / 2)


def _ids(low, high):
    """Give every face of low the material of the nearest face of high, and return the materials of high that are used."""
    slots = [s.material for s in high.material_slots]; a, b = quads._evaluated(low), quads._evaluated(high); tree = quads._tree(b)
    q = high.matrix_world.to_quaternion().inverted(); M = q.to_matrix() @ low.matrix_world.to_quaternion().to_matrix(); t = q @ (low.matrix_world.translation - high.matrix_world.translation)
    want = [b.polygons[tree.find_nearest(M @ p.center + t)[2]].material_index if len(slots) > 1 else 0 for p in a.polygons]
    used = sorted(set(want)); bpy.data.meshes.remove(a); bpy.data.meshes.remove(b)
    return [slots[i] if i < len(slots) else None for i in used], [used.index(i) for i in want]


def _painted(mat):
    """Does the base colour come from a picture or from painted points? Only those can have light in them; a plain or procedural colour cannot."""
    if not mat or not mat.node_tree: return False
    def up(sock, seen):
        for l in sock.links:
            n = l.from_node
            if n.type in ('TEX_IMAGE', 'VERTEX_COLOR', 'ATTRIBUTE'): return True
            if n not in seen:
                seen.add(n)
                if any(up(s, seen) for s in n.inputs if s.name != 'Vector'): return True
        return False
    return any(n.type == 'BSDF_PRINCIPLED' and up(n.inputs['Base Color'], set()) for n in mat.node_tree.nodes)


def _pixels(img):
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32); img.pixels.foreach_get(a); return a.reshape(-1, 4)


def light_in(colour, normals, ao=None, place=None, kinds=8):
    """How much of a colour map is light and not surface. colour: linear RGB, normals: the way the surface faces there, ao: how open it is
    (1 open), one row each. Brightness that follows the direction a surface faces, or its hollows, is light: paint does not know them. It is
    looked for inside each of a few families of hue, so that a pale belly under a dark back does not count. Returns {'share': of the
    differences in brightness, how much the light explains (0 to 1), 'ratio': the bright side over the dark side, 'light': the factor at each row}.
    place: where each row lies on the model. With it comes 'by place': how much is explained as well by where a point is as by the way it faces. Paint that
    runs from top to bottom is explained by place; on a plain ball the two are the same and nobody can tell."""
    c = np.maximum(np.asarray(colour, np.float64), 1e-4); y = np.log(c @ np.array([.2126, .7152, .0722])); N = np.asarray(normals, np.float64); x_, y_, z_ = N.T
    B = np.stack([x_, y_, z_, x_ * y_, y_ * z_, x_ * z_, x_ * x_ - y_ * y_, 3 * z_ * z_ - 1] + ([np.log(np.clip(ao, .05, 1))] if ao is not None else []), 1)
    hue = c / c.sum(1, keepdims=True); pick = np.random.default_rng(0).choice(len(c), min(len(c), 40000), replace=False); mid = hue[pick[:: max(1, len(pick) // kinds)]][:kinds].copy()
    for _ in range(12):
        g = ((hue[pick][:, None] - mid[None]) ** 2).sum(-1).argmin(1)
        for i in range(len(mid)):
            if (g == i).any(): mid[i] = hue[pick][g == i].mean(0)
    keep = [0]                                              # families nearer than the eye can tell are one
    for i in range(1, len(mid)):
        if min(np.abs(mid[i] - mid[k]).max() for k in keep) > .02: keep.append(i)
    mid = mid[keep]; g = np.concatenate([((h[:, None] - mid[None]) ** 2).sum(-1).argmin(1) for h in np.array_split(hue, max(1, len(hue) // 200000))])
    Y = y[pick]; G = np.eye(len(mid))[g[pick]]; share, s = _explained(G, B[pick], Y); lit = B[pick] @ s; lo, hi = np.percentile(lit, (5, 95))
    r = {'share': share, 'ratio': float(np.exp(hi - lo)), 'light': np.exp(B @ s - np.median(lit)), 'by place': 0.0}
    if place is not None:
        P = np.asarray(place, np.float64)[pick]; P = (P - P.mean(0)) / max(1e-9, P.std(0).max()); a, b, c_ = P.T
        r['by place'] = _explained(G, np.stack([a, b, c_, a * b, b * c_, a * c_, a * a, b * b, c_ * c_], 1), Y)[0]
    return r


def _explained(G, B, Y):
    """(the share of the differences in Y inside each group of G that the columns of B explain, their weights)."""
    w = np.ones(len(Y)); X = np.concatenate([G, B], 1); k = G.shape[1]; inside = lambda v: v - G @ np.linalg.lstsq(G, v, rcond=None)[0]
    for _ in range(6):                                      # a dark button or a pale scratch is not light: what fits badly counts less
        W = X * w[:, None]; s = np.linalg.solve(W.T @ X + 1e-3 * len(Y) * np.diag([0] * k + [1] * B.shape[1]) + 1e-9 * np.eye(X.shape[1]), W.T @ Y)
        d = np.median(np.abs(Y - X @ s)) * 3 + 1e-6; w = np.minimum(1, d / np.maximum(np.abs(Y - X @ s), 1e-12))
    own = inside(Y); total = float((own ** 2).sum())
    return max(0.0, 1 - float((inside(own - B @ s[k:]) ** 2).sum()) / total) if total > 1e-6 * len(own) else 0.0, s[k:]


SURE = .15                                                  # light explains this much more than place does before it is taken out unasked
LIT_SHARE, LIT_RATIO = .35, 1.25                            # above both, a colour map has light in it: set by tests on clean and lit surfaces, tests/test_textures.py


def baked_light(obj, image, materials=None):
    """light_in() for a picture on an object, read at the middle of its faces: {'share', 'ratio', 'lit'}. lit: True when both say so. None
    when the object has too few faces or all face one way, where light and paint cannot be told apart. materials: only the faces that have one of these.
    A list of objects is measured as one thing, by area: the ratio of a small part alone is mostly chance."""
    whole = isinstance(obj, (list, tuple)); objs = list(obj) if whole else [obj]
    if not image.size[0]: return None
    w, h = image.size; px = _pixels(image)[:, :3]; got = [x for o in objs if (x := _face_colours(o, px, w, h, materials))]
    if not got: return None
    c, N, area = (np.concatenate(x) for x in zip(*got))
    if len(c) < 60 or np.abs(N.mean(0)).max() > .8: return None
    if whole: k = np.random.default_rng(0).choice(len(c), 40000, p=area / area.sum()); c, N = c[k], N[k]
    if not image.colorspace_settings.is_data and not image.is_float: c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    r = light_in(c, N); return {'share': r['share'], 'ratio': r['ratio'], 'lit': r['share'] > LIT_SHARE and r['ratio'] > LIT_RATIO}


def _face_colours(obj, px, w, h, materials):
    """(the colour at the middle of every face, the way it faces in the room, its area), or None for an object without UVs or faces of these materials."""
    me = obj.data; n = len(me.polygons); own = _wearing(obj, materials)
    if not me.uv_layers or not own.any(): return None
    uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2); area = np.empty(n, np.float32); me.polygons.foreach_get('area', area)
    total = np.empty(n, np.int32); me.polygons.foreach_get('loop_total', total); start = np.empty(n, np.int32); me.polygons.foreach_get('loop_start', start); mid = np.add.reduceat(uv, start) / total[:, None]
    N = np.empty(n * 3, np.float32); me.polygons.foreach_get('normal', N); N = N.reshape(-1, 3) @ np.array(obj.matrix_world.to_quaternion().to_matrix()).T
    at = np.clip((mid[:, 1] % 1 * h).astype(int), 0, h - 1) * w + np.clip((mid[:, 0] % 1 * w).astype(int), 0, w - 1)
    return px[at][own], N[own], area[own] * abs(obj.matrix_world.determinant()) ** (2 / 3) + 1e-12


INPUTS = {'roughness': 'Roughness', 'metallic': 'Metallic', 'alpha': 'Alpha', 'transmission': 'Transmission Weight', 'emission': 'Emission Color'}


def _finish(name, files, cavity=0.0, values=None):
    """A material made of baked pictures. The occlusion darkens the hollows in the shader and leaves the colour picture without shadow; it also
    goes to the glTF output group, where Blender's exporter looks for it. values: {input of the Principled shader, or 'emission' for the strength
    of the glow: number}, for what is the same all over."""
    m = bpy.data.materials.new(name); nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); t = {}
    for i, (k, f) in enumerate(files.items()):
        x = nt.nodes.new('ShaderNodeTexImage'); x.location = (-700, 300 - 280 * i); t[k] = x.outputs[0]
        x.image = bpy.data.images.load(f, check_existing=True); x.image.colorspace_settings.name = MAPS[k]
    base = t.get('color')
    if 'ao' in t:
        g = bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
        if not any(x.name == 'Occlusion' for x in g.interface.items_tree): g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
        x = nt.nodes.new('ShaderNodeGroup'); x.node_tree = g; x.location = (300, -300); nt.links.new(t['ao'], x.inputs['Occlusion'])
        if base and cavity:
            x = nt.nodes.new('ShaderNodeMix'); x.data_type, x.blend_type, x.label, x.location = 'RGBA', 'MULTIPLY', 'cavity', (-300, 300)
            x.inputs[0].default_value = cavity; nt.links.new(base, x.inputs[6]); nt.links.new(t['ao'], x.inputs[7]); base = x.outputs[2]
    if base: nt.links.new(base, b.inputs['Base Color'])
    for k, name_ in INPUTS.items():
        if k in t: nt.links.new(t[k], b.inputs[name_])
    if 'normal' in t:
        x = nt.nodes.new('ShaderNodeNormalMap'); x.location = (-300, -300)
        nt.links.new(t['normal'], x.inputs['Color']); nt.links.new(x.outputs[0], b.inputs['Normal'])
    if 'emission' in t: b.inputs['Emission Strength'].default_value = 1.0
    for k, v in (values or {}).items():
        s = b.inputs['Emission Strength' if k == 'emission' else k]
        if k == 'emission' and 'emission' not in t: continue
        s.default_value = v if isinstance(s.default_value, float) or not isinstance(v, tuple) else v + (1.0,) * (len(s.default_value) - 3)
    return m


EMPTY = 0.12345                                             # marks the pixels of the colour picture that nothing was baked to
HERO_MAPS = ('color', 'normal', 'roughness', 'metallic', 'ao')      # always made; emission, alpha and transmission come with them where a part has any


def bake_hero_asset(high, out, faces=12000, low=None, size=2048, mode='pbr_ultra', delight='auto', cavity=.5, micro=.06, ao_samples=64, sharp=True, quiet=False, weight=None):
    """From a detailed model to one that is ready to hand over: light quads, one unwrap without overlaps, and five pictures of `size` pixels
    (color, normal, roughness, metallic, ao), and one more each for glow, holes and glass where a part has any that varies. high: one mesh object, or the list of
    parts the model is made of; each part keeps its own object and its own material, and all share the pictures. faces: the most faces for all
    parts together (5,000 to 25,000 for a hero).

    low: a light mesh made before, or {part: light mesh} for some of them: use figure.retopo for a body that bends, because the quads made here know
    nothing of joints. The mesh given is the one that comes back: it gets the shared unwrap and the baked materials in place of its own. sharp: keep
    hard edges. delight: True takes baked light out of the colour, False leaves it; 'auto' looks where the colour comes from a picture or painted
    points, takes out what follows the way the surface faces better than it follows the place on the model, and only says so where the two cannot be told
    apart. cavity: how much the occlusion darkens the hollows in the material (the colour picture stays without shadow). micro: how much an even
    roughness is varied. mode: 'pbr_ultra' or 'stylized_toon', written on the objects, so that every check knows what to hold them to; for a toon
    asset give color to toon.toon(picture=).

    weight: {detailed part, material or a name: how many times the pixels a square metre of it gets}: {head: 4, 'fur': .25}. What is not named weighs 1,
    a part's weight and its material's multiply. 'pixels' in what is returned says what each part got (pixels() has the form).

    A light part hangs on what its detailed one hung on, or on the light part of that; its own keyframes, constraints and bone weights are not carried over.
    Built again to the same files, the light parts of the time before are hidden and lose their mark, because their pictures are gone.
    The detailed parts are hidden, not changed. If anything fails, the scene and the pictures are left as they were. Returns {'parts': [light objects], 'files': {map: path},
    'faces', 'notes': findings, 'light'}."""
    parts, given, budget = _asked(high, low, faces, mode); out = os.path.abspath(out); notes = []
    weights = _weighed(weight, parts) if weight else None               # before anything is made, so that a slip of the pen costs nothing
    with _workshop(parts + list(given.values()), given.values()), _new_pictures(out) as (draft, keep):
        lows = _light_meshes(parts, given, budget, sharp, notes); reach = _reaches_far(parts, lows, notes); factors = _factors(lows, weights, {l: (p.name, *_ids(l, p)) for p, l in zip(parts, lows)}) if weights else None; unwrap_together(lows, gap=max(1 / 128, APART / size), factors=factors)
        crowd = _crowded(lows, size, shared=True); notes += finding.about(crowd, lows[0].name, 'uv_bake.bake_hero_asset')
        if not quiet: finding.show(crowd)                   # before the bake, which takes minutes
        files, light, looks = _pictures(parts, lows, reach, draft, size, mode, delight, micro, ao_samples, notes); files = keep(files)
        _dress(parts, lows, files, looks, cavity)
    _hang(parts, lows, given, notes); name = _retire(parts, lows, out, notes)
    for l in lows: l['hero'] = mode; l['hero asset'] = name; l['hero files'] = out
    for p, l in zip(parts, lows):                           # the light part is the hero now, and the detailed one says which it became
        p.hide_render = True; p.hide_set(True); p['hero light'] = l
        for k in ('hero', 'hero asset'): p.pop(k, None)
    for l in lows: l.hide_render = False; l.hide_set(False)
    got = {p.name if k == l.name else k.replace(l.name, p.name, 1): v for p, l in zip(parts, lows) for k, v in pixels([l], size).items()}
    if weight and not quiet: _tell(got, size)
    notes += finding.about(_starved(got, size), lows[0].name, 'uv_bake.bake_hero_asset')
    _judge(lows, size, notes); total = sum(len(l.data.polygons) for l in lows); finding.about(notes, lows[0].name, 'uv_bake.bake_hero_asset')
    if not quiet:
        print(f'{len(lows)} parts, {total:,} faces, {len({s.material for l in lows for s in l.material_slots})} materials, {len(files)} pictures of {size}: {out}_*.png'); finding.show([n for n in notes if n not in crowd])      # those were shown before the bake
    return {'parts': lows, 'files': files, 'faces': total, 'notes': notes, 'light': light, 'pixels': got}


def _hang(parts, lows, given, notes):
    """Hang the new light parts where the detailed ones hang, without moving them: a lid stays on its box, a door on its hinge."""
    light = dict(zip(parts, lows)); vl = bpy.context.view_layer; vl.update()
    for p, l in light.items():
        if p in given or not p.parent: continue
        l.parent = light.get(p.parent, p.parent); l.matrix_parent_inverse.identity()
        l.parent_type = p.parent_type if p.parent_type == 'BONE' and p.parent not in light else 'OBJECT'; l.parent_bone = p.parent_bone if l.parent_type == 'BONE' else ''
        vl.update(); above = l.matrix_world @ l.matrix_basis.inverted()
        if abs(above.determinant()) > 1e-12: l.matrix_parent_inverse = above.inverted()
        over = p.parent.parent if p.parent not in light else None
        while over and over not in light: over = over.parent
        if over: notes.append(note(f'{p.parent.name} still hangs on the detailed {over.name}', f'Parent it to {light[over].name}, so that both move together', object=l.name))
    vl.update()


def _retire(parts, lows, out, notes):
    """Take the light parts that an earlier build made with the same files out of the asset, and return the name of the asset: the one the parts were
    marked with (hero.mark), else the one it had, else that of the files, with the folder before it where another asset has it already."""
    marked = [o for o in bpy.data.objects if o.get('hero files') and o not in lows]; old = [o for o in marked if o['hero files'] == out]
    given = {p.get('hero asset') for p in parts if p.get('hero')}; had = {o.get('hero asset') for o in old}; taken = {o.get('hero asset') for o in marked if o not in old}
    names = [*(given if len(given) == 1 else ()), *(had if len(had) == 1 else ()), os.path.basename(out), os.path.join(os.path.basename(os.path.dirname(out)), os.path.basename(out)), out]
    for o in old:
        o.hide_render = True; o.hide_viewport = True
        for k in ('hero', 'hero asset', 'hero files'): o.pop(k, None)
    if old: notes.append(note(f'{len(old)} light part{"s" * (len(old) > 1)} of the last build with these files {"are" if len(old) > 1 else "is"} hidden now and no longer part of the asset: {", ".join(o.name for o in old[:4])}{" ..." * (len(old) > 4)}', 'Move what you hung on them to the new ones, then delete them'))
    return next(n for n in names if n and n not in taken or n == out)


def _asked(high, low, faces, mode):
    """What was asked for, in one shape, or a clear refusal before anything is made: (parts, {part: light mesh given}, {part: faces for the rest})."""
    if mode not in ('pbr_ultra', 'stylized_toon'): raise ValueError(f'mode is "pbr_ultra" or "stylized_toon", not {mode!r}')
    parts = list(high) if isinstance(high, (list, tuple, set)) else [high]
    if not parts: raise ValueError('no parts were given')
    if low and not isinstance(low, dict) and len(parts) > 1: raise ValueError('with several parts give low as {part: its light mesh}')
    given = dict(low) if isinstance(low, dict) else {parts[0]: low} if low else {}
    _reachable(parts + list(given.values()))
    with _workshop(parts):
        rest = [p for p in parts if p not in given]; left = faces - sum(quads.count(o) for o in given.values())
        bare = [p.name for p in rest if not quads.count(p)]
        if bare: raise ValueError(f'these have no faces: {", ".join(bare)}')
        if left < 0 or rest and left < 24 * len(rest): raise ValueError(f'the light meshes given have {faces - left:,} faces and the budget is {faces:,}' + (f', which leaves too little for the other {len(rest)} parts' if rest else '') + ': raise faces=, or give lighter ones')
        return parts, given, quads.share(rest, left) if rest else {}


def _light_meshes(parts, given, budget, sharp, notes):
    lows = [given.get(p) or quads.remesh(p, budget[p], sharp=sharp, name=p.name + ' low', quiet=True) for p in parts]
    for p, l in zip(parts, lows):
        if p in given: l.data = l.data.copy()               # so that a failure can give it back
    return lows


def _reaches_far(parts, lows, notes):
    """{light mesh: how far a bake has to look from it}, with a note where it strays from the detailed one."""
    reach = {}
    for p, l in zip(parts, lows): f = quads.fit(l, p, quiet=True); notes += [n.of(l.name) for n in f['notes']]; reach[l] = max(f['reach'] * 1.2, max(l.dimensions) * .004)
    return reach


def _pictures(parts, lows, reach, out, size, mode, delight, micro, ao_samples, notes):
    """Bake every map of all parts into shared pictures. Returns ({map: path}, what was found of light in the colour, {part: ([materials], [index of
    each face], {material: {property: value}})})."""
    sc = bpy.context.scene; plain = bpy.data.materials.new('bake plain'); target = bpy.data.materials.new('bake target'); files, light = {}, None
    kinds = {p: _ids(l, p) for p, l in zip(parts, lows)}; source = {m for ms, _ in kinds.values() for m in ms if m} | {plain}; extra = _extra(source); alike = {}
    for m in source: alike[m] = {k: v[m] for k, v in extra.items()}
    maps = HERO_MAPS + tuple(k for k, v in extra.items() if channels.VARIES in v.values()); _left_out(source, notes)
    corner = [[f((p.matrix_world @ Vector(c))[i] for p in parts for c in p.bound_box) for i in range(3)] for f in (min, max)]; whole = max(b - a for a, b in zip(*corner))
    sc.render.engine = 'CYCLES'; sc.world = world = bpy.data.worlds.new('bake'); world.light_settings.distance = whole / 2         # how far the occlusion looks: half the model, not Blender's ten metres
    for o in sc.objects: o.hide_render = o not in parts                           # the floor and the lamps throw no occlusion on it, its own parts do
    for l in lows: l.hide_render = False; l.data.materials.clear(); l.data.materials.append(target)
    _aim(target, None); node = target.node_tree.nodes.active; made = []
    with _worn(parts, plain) as dress:
        def shoot(k, px, fill, **more):
            exact = k in ('normal', 'way', 'place', 'color', 'emission'); img = bpy.data.images.new('bake ' + k, px, px, alpha=False, float_buffer=exact); made.append(img)
            img.colorspace_settings.name = 'Non-Color' if k in ('way', 'place', 'color', 'emission') else MAPS.get(k, 'Non-Color')
            img.generated_color = (*fill, 1); node.image = img; sc.cycles.samples = ao_samples if k == 'ao' else 4
            with channels.doubles(source, {'way': 'ao', 'place': 'ao'}.get(k, k), vary=micro if mode == 'pbr_ultra' else 0) as of:
                dress(of)
                for p, l in zip(parts, lows): _shot(k, l, p, img, reach[l], 0 if k in ('hit', 'way', 'place') else max(2, size // 256) * px // size, clear=False, **more)
            return img
        def settled(k, v):                                  # worked out by nodes, and the same everywhere all the same: a value says it, and a solid thing is not drawn as see-through
            for has in alike.values(): has[k] = v if has.get(k) == channels.VARIES else has.get(k, channels.NEUTRAL[k])
        _missed(lows, _pixels(shoot('hit', min(size, 1024), (0, 0, 0)))[:, 0], min(size, 1024), notes)
        for k in maps:
            img = shoot(k, size, {'normal': (.5, .5, 1), 'ao': (1, 1, 1), 'alpha': (1, 1, 1), 'roughness': (.5, .5, .5), 'color': (EMPTY,) * 3}.get(k, (0, 0, 0)))
            if k == 'emission' and (same := _even(img, lows, size)): settled(k, same); continue
            if k in ('color', 'emission'): files[k] = img; continue
            if k == 'normal': _leaned([l for l in lows if l.get('smoothed')], img)
            if k in ('alpha', 'transmission') and (same := _even(img, lows, size)): settled(k, same[0]); continue
            files[k] = _saved(img, f'{out}_{k}.png')
            if k == 'ao': ao = _pixels(img)[:, 0]
        on = np.concatenate([_where(l, size) for l in lows]); c = _pixels(files['color'])
        if delight and len(on) > 100 and (delight is True or any(_painted(m) for m in source)):
            way = _pixels(shoot('way', size, (.5, .5, .5), normal_space='OBJECT'))[:, :3] * 2 - 1; place = _pixels(shoot('place', size, (0, 0, 0)))[:, :3]
            for l in lows: j = _where(l, size); way[j] = way[j] @ np.array(l.matrix_world.to_quaternion().to_matrix()).T
            light = _delighted(c, on, way, place, ao, delight, notes, lows[0].name)
        files['color'] = _saved(_srgb_picture(c, on, size, made), f'{out}_color.png')
        if 'emission' in files:
            e = _pixels(files['emission']); top = max(1.0, float(e[on, :3].max(initial=0))); e[:, :3] /= top; files['emission'] = _saved(_srgb_picture(e, on, size, made), f'{out}_emission.png')
            for v in alike.values(): v['strength'] = top
    for img in made: bpy.data.images.remove(img)
    for m in (plain, target): bpy.data.materials.remove(m)
    sc.world = None; bpy.data.worlds.remove(world); alike.pop(plain, None)
    return {k: files[k] for k in maps if k in files}, light, {p: (*kinds[p], alike) for p in parts}


def _even(img, lows, size):
    """The one colour that a picture has all over the parts, or None when it varies."""
    c = _pixels(img)[np.concatenate([_where(l, size) for l in lows]), :3]
    return tuple(float(x) for x in np.median(c, axis=0)) if len(c) and np.ptp(c, axis=0).max() < .005 else None


def _leaned(lows, img, most=45):
    """Hold the normals of parts whose strands were smoothed away under `most` degrees. The side of a real tuft is in the shade of the next one; on the
    smooth mesh nothing shades it, and a normal that lies almost flat catches the light as a pale speck."""
    if not lows: return
    c = _pixels(img).copy(); T = math.tan(math.radians(most))
    for l in lows:
        i = _where(l, img.size[0]); n = c[i, :3] * 2 - 1; t = np.hypot(n[:, 0], n[:, 1]) / np.maximum(n[:, 2], 1e-3); k = T / np.sqrt(t * t + T * T) / np.maximum(n[:, 2], 1e-3)
        n = np.c_[n[:, 0] * k, n[:, 1] * k, np.ones(len(i))]; c[i, :3] = n / np.linalg.norm(n, axis=1)[:, None] * .5 + .5
    img.pixels.foreach_set(c.astype(np.float32).ravel()); img.update()


def _left_out(source, notes):
    """Say what of these materials no picture and no value of a finished material can hold."""
    for m in sorted(source, key=lambda m: m.name):
        odd = channels.unread(m); lost = [k for k in MATTER if channels.read(m, k) == channels.VARIES]; inside = channels.filled(m)
        if odd: notes.append(must(f'{m.name} is made with {", ".join(odd)}, which cannot be read into pictures: that part of its look is gone', 'Build it from a Principled shader, or give the part its own finished material', object=m.name))
        if inside: notes.append(should(f'{m.name} is filled with {inside}, and no picture holds what is inside a thing: smoke is gone, and tinted glass comes out clear', 'Give tinted glass its tint as Base Color, or keep the original material for a render in Blender', object=m.name))
        if lost: notes.append(should(f'{m.name}: its {", ".join(k.lower() for k in lost)} varies over the surface and no picture is made of it: it is left out', 'Set it to one value, or bake that one by hand', object=m.name))


MISS = .005                                                 # of 58 sound parts (a teapot, a chest, a dressed penguin) the worst misses 0.18 % of its rays


def _missed(lows, hit, px, notes):
    """A ray that finds nothing is painted as a flat normal: the picture looks clean and is wrong."""
    for l in lows:
        seen = _where(l, px); miss = float((hit[seen] < .5).mean()) if len(seen) else 0
        if miss > MISS: notes.append((must if miss > .1 else should)(f'{miss:.1%} of {l.name} found nothing of the detailed model: those pixels hold a flat normal and a black colour', 'Give the part more faces, or close the holes in the detailed part', object=l.name))


def _delighted(c, on, way, place, ao, delight, notes, name):
    """Look for light in the colour, and divide it out of `c` when asked to, or when it is light beyond doubt. Returns {'share', 'ratio', 'removed'}, or None."""
    length = np.linalg.norm(way[on], axis=1); on = on[length > .5]
    if len(on) < 100: return None
    r = light_in(c[on, :3], way[on] / np.linalg.norm(way[on], axis=1, keepdims=True), ao[on], place[on]); found = r['share'] > LIT_SHARE and r['ratio'] > LIT_RATIO
    sure = delight is True or found and r['share'] > r['by place'] + SURE
    if sure:
        c[on, :3] = np.clip(c[on, :3] / r['light'][:, None], 0, 1)
        notes.append(note(f'light was found in the colour (the bright side {r["ratio"]:.1f} times the dark side) and divided out', 'Look at the colour picture: a shadow with a hard edge or a highlight is not removed by this (delight=False keeps the colour as it is)', object=name))
    elif found: notes.append(should(f'the colour is brighter on one side ({r["ratio"]:.1f} times): baked light, or paint that runs from one end to the other. The two look the same here, so it was left', 'If it is light, bake again with delight=True', object=name))
    return {'share': r['share'], 'ratio': r['ratio'], 'by place': r['by place'], 'removed': sure}


def _srgb_picture(c, on, size, made):
    """Linear pixels as an 8 bit sRGB picture. What nothing was baked to gets the mean colour: a small mip level mixes it in."""
    blank = np.abs(c[:, :3] - EMPTY).max(1) < 1e-6
    if len(on): c[blank, :3] = c[on, :3].mean(0)
    s = c.copy(); s[:, :3] = np.where(c[:, :3] <= .0031308, c[:, :3] * 12.92, 1.055 * np.maximum(c[:, :3], 1e-9) ** (1 / 2.4) - .055); s[:, 3] = 1
    img = bpy.data.images.new('bake picture', size, size, alpha=False); made.append(img); img.colorspace_settings.name = 'sRGB'; img.pixels.foreach_set(s.ravel()); return img


def _dress(parts, lows, files, looks, cavity):
    """Give every light part finished materials, one for each material of its detailed one."""
    done = {}
    for p, l in zip(parts, lows):
        mats, index, alike = looks[p]; l.data.materials.clear()
        for m in mats:
            if (m or p) not in done:
                has = dict(alike.get(m, {})); own = {k: f for k, f in files.items() if k in HERO_MAPS or has.get(k) == channels.VARIES}; top = has.pop('strength', 1.0)
                values = {INPUTS[k]: v for k, v in has.items() if v != channels.VARIES}
                if 'emission' in own: values['emission'] = top
                elif has.get('emission') and max(has['emission']) > 0: high_ = max(has['emission']); values['Emission Color'] = tuple(x / high_ for x in has['emission']); values['Emission Strength'] = high_
                if m: values |= {k: v for k in KEPT if (v := channels.read(m, k)) not in (None, channels.VARIES)}
                x = done[m or p] = _finish((m or p).name + ' baked', own, cavity, values); x['source'] = (m or p).name
            l.data.materials.append(done[m or p])
        l.data.polygons.foreach_set('material_index', index); l.data.update()


def _judge(lows, size, notes):
    """Measure the finished unwrap."""
    for l in lows:
        notes += [n.of(l.name) for n in report(l, grid=512, quiet=True, bake=True)['notes'] if n.severity != 'note']
        notes += [n.of(l.name) for n in mesh_check.self_hits(l, quiet=True)['notes'] if n.severity != 'note']
    shared, used = overlap(lows, 1024), sum(len(_where(l, 1024)) for l in lows) / 1024 ** 2
    if shared > .01: notes.append(must(f'{shared:.1%} of the pictures is claimed by more than one face: the bake wrote them over each other', 'Pack the parts again (unwrap_together)', object=lows[0].name))
    if used < ENOUGH and not any('picture is used' in n for n in notes): notes.append(note(f'only {used:.0%} of the pictures is used', 'Thin and long parts pack badly: join what is made of the same stuff, or bake a larger size', object=lows[0].name))


def _where(obj, px):
    """The pixels of a px by px picture whose middle a face of obj covers."""
    return np.flatnonzero(_cover([obj], px))
