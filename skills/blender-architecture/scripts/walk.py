"""Can a person get there? Walkability of levels, stairs, doors and paths, measured on the meshes as they render.

    import walk
    r = walk.check(None, start=(1.5, -2, 0), goals={'kitchen': (2, 3, .3), 'bedroom': (2, 3, 2.9)}, person='adult')
    r.reached                    # {'kitchen': True, 'bedroom': False}
    r.goals['bedroom']           # .reached .close .why ('step') .by (the object in the way) .near (the nearest place reached)
    r.findings                   # a must fix for each goal not reached (finding.py); a note where it only just fails
    walk.picture(r, '/tmp/walk.png')

A place can be stood on when its floor is no steeper than `slope`, nothing is nearer to it than half of `width` between `step` and
`height` over it, and it is not inside something solid. Two places side by side connect when the floor rises no more than `step`, or
climbs no faster than `slope`. Places are 15 cm apart, and 5 cm where that decides the answer; the distance to every face is exact, so a
thin wall cannot slip between two places. objs: a list, a collection, what house.build returned, or None for all the scene renders;
children, instances and modifiers count. Nothing in the scene is changed. Lengths are world metres."""
import heapq, math, os
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'walk.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
import finding
from finding import must, note

# height: what must be free over the floor. width: what the body takes in motion (breadth with arms hanging, and the sway of walking).
# step: the rise walked up without hands (a wheelchair: a threshold rolled over). slope: degrees. Sources: references/walking.md.
PEOPLE = {'adult':      dict(height=1.80, width=.60, step=.30, slope=35.0),
          'child':      dict(height=1.35, width=.45, step=.22, slope=35.0),
          'chibi':      dict(height=1.05, width=.60, step=.16, slope=35.0),
          'wheelchair': dict(height=1.40, width=.75, step=.015, slope=4.8)}
NARROWEST = .22                  # no walker is narrower: two places on opposite sides of a thing must be farther apart than neighbours are (_joins)
# What "close to the limit" means: a goal that is reached with this much less body, or this much more step and slope, is no fault.
CLOSE = dict(height=-.03, width=-.04, step=.01, slope=.03)      # slope: this share of the limit; the others: metres
# One limit lifted at a time says what stopped a walker.
LIFT = dict(step=dict(step=1.2), slope=dict(slope=75.0), headroom=dict(overhead=False), width=dict(width=NARROWEST))
CELL, SUB = .15, 3               # the first look, and how many places a side of one of its cells has in the second
CONE = 1.0                       # a thing beside the walker is in the way when it is higher than step + its distance x this: treads going up are not
STEEPEST = 80.0                  # a face steeper than this is never a floor
OVERHEAD = .55                   # a thing that begins higher than this share of the walker is over its head, not in its way
NUDGE = .04                      # a place refused by less than this is moved straight away from the thing and judged again
FOOTING = .3                     # a floor narrower than this, both ways measured, is a ledge or a beam: the top of a wall is not walked
TOL = .002                       # two millimetres: a rise of exactly the limit is walked
SOFT = ('cover', 'tuft')          # obj['nature'] of what is walked through: grass and flowers of blender-nature
FOLIAGE = ('leaves', 'twigs', 'crown', 'wood')  # of a tree: in the way, never a floor
NOT_FLOOR = math.cos(math.radians(STEEPEST))
PAIRS = 1_500_000                # of a face and a place, in one go: this bounds the memory


def person(kind='adult', **changes):
    """The measures of a walker: a preset of PEOPLE, changed by name. person('adult', width=.7)"""
    if isinstance(kind, dict): out = {**PEOPLE['adult'], **kind, **changes}
    elif kind in PEOPLE: out = {**PEOPLE[kind], **changes}
    else: raise ValueError(f'person={kind!r} is not a preset. There are: {", ".join(PEOPLE)}; or give a dictionary of height, width, step, slope')
    bad = set(out) - set(PEOPLE['adult'])
    if bad: raise ValueError(f'a walker has height, width, step and slope, not {", ".join(sorted(bad))}')
    if not (out['height'] > 0 and out['width'] >= NARROWEST and out['step'] >= 0 and 0 <= out['slope'] < STEEPEST): raise ValueError(f'these are not the measures of a walker (width {NARROWEST} m and more): {out}')
    return out


_measures = person                # check() has an argument of that name


# ------------------------------------------------------------------ the triangles of the level
def _chosen(objs):
    if objs is None: return set(finding._rendered(bpy.context.scene)), False
    if isinstance(objs, bpy.types.Collection): objs = list(objs.all_objects)
    elif isinstance(objs, dict): objs = [o for v in objs.values() for o in v]
    elif isinstance(objs, bpy.types.Object): objs = [objs]
    out = set()
    for o in objs: out.add(o); out.update(o.children_recursive)
    return out, True


def _through(o, through):
    """Is this walked through: marked so, grass or flowers, a figure that stands for size, or named by the caller?"""
    return bool(o.get('walk through') or o.get('kit figure') or o.get('environment') == 'figure' or o.get('nature') in SOFT) or any(t is o or (isinstance(t, str) and t in o.name) for t in through)


def _mesh_of(ob):
    """(points, triangles) of an evaluated object, in its own space."""
    me = ob.to_mesh()
    if me is None: return None
    me.calc_loop_triangles()
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co)
    tri = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', tri)
    ob.to_mesh_clear()
    return co.reshape(-1, 3).astype(np.float64), tri.reshape(-1, 3)


def _shells(co, tri):
    """For each triangle, the number of the closed piece it belongs to, or -1 when its piece is open (a sheet encloses nothing)."""
    _, same = np.unique(np.round(co, 4), axis=0, return_inverse=True); f = same.ravel()[tri]
    edges = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    keys = edges[:, 0].astype(np.int64) * (int(f.max()) + 1) + edges[:, 1]
    label = _components(int(f.max()) + 1, edges[:, 0], edges[:, 1])
    _, which, count = np.unique(keys, return_inverse=True, return_counts=True)
    bare = np.zeros(int(f.max()) + 1, bool); bare[edges[(count[which.ravel()] % 2 == 1), 0]] = True
    torn = np.zeros(len(bare), bool); np.logical_or.at(torn, label, bare)
    return np.where(torn[label[f[:, 0]]], -1, label[f[:, 0]])


def triangles(objs=None, through=()):
    """The level as the walker meets it. -> (T (n, 3, 3) in world metres, owner (n,) an index into names, shell (n,), floor (n,): may it be
    stood on, names)."""
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); want, given = _chosen(objs)
    T, owner, shell, floor, names, meshes, shells = [], [], [], [], [], {}, 0
    for inst in dg.object_instances:
        ob = inst.object
        if ob.type not in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META'): continue
        real = ob.original
        if inst.is_instance:
            holder = inst.parent.original
            if holder not in want or holder.hide_render or _through(holder, through) or _through(real, through): continue
        elif real not in want or real.hide_render or not inst.show_self or _through(real, through): continue
        key = (ob.data.as_pointer(), 0 if inst.is_instance else real.as_pointer())
        if key not in meshes:
            got = _mesh_of(ob)
            meshes[key] = (got[0], got[1], _shells(*got)) if got is not None and len(got[1]) else None
        if meshes[key] is None: continue
        co, tri, own = meshes[key]; M = np.array(inst.matrix_world)
        world = co @ M[:3, :3].T + M[:3, 3]
        T.append(world[tri]); owner.append(np.full(len(tri), len(names), np.int32))
        shell.append(np.where(own < 0, -1, own + shells)); shells += int(own.max()) + 1 if own.max() >= 0 else 0
        floor.append(np.full(len(tri), real.get('nature') not in FOLIAGE and (not inst.is_instance or inst.parent.original.get('nature') not in FOLIAGE)))
        names.append(inst.parent.original.name if inst.is_instance and real.users_scene == () else real.name)
    if not T: raise ValueError('no mesh to walk on: ' + ('none of the given objects renders' if given else 'the scene renders none'))
    T = np.concatenate(T); owner = np.concatenate(owner); shell = np.concatenate(shell); floor = np.concatenate(floor)
    size = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    keep = (size > 1e-10) & np.isfinite(T).all((1, 2))
    return T[keep], owner[keep], shell[keep], floor[keep], names


# ------------------------------------------------------------------ faces over places
def _spread(counts):
    """For counts [2, 3]: ([0, 0, 1, 1, 1], [0, 1, 0, 1, 2])."""
    which = np.repeat(np.arange(len(counts)), counts)
    return which, np.arange(len(which)) - np.repeat(np.cumsum(counts) - counts, counts)


class _Grid:
    def __init__(self, T, cell):
        lo, hi = T[:, :, :2].min((0, 1)), T[:, :, :2].max((0, 1))
        self.cell, self.fine = cell, cell / SUB
        self.at = lo - cell
        self.nx, self.ny = (int(math.ceil((hi[i] - lo[i]) / cell)) + 2 for i in (0, 1))
        if self.nx * self.ny > 16_000_000: raise ValueError(f'the level is {hi[0] - lo[0]:.0f} by {hi[1] - lo[1]:.0f} m: too large at cells of {cell} m. Give cell= larger, or fewer objects')

    def xy(self, ix, iy, sub):
        """The places: the middles of the cells, or of their parts (sub = SUB). A hair off, so that no ray runs along an edge."""
        c = self.cell / sub
        return self.at[0] + (ix + .5) * c + 1.7e-5, self.at[1] + (iy + .5) * c + 2.3e-5

    def pairs(self, T, grow, mask, sub, between=None):
        """Yield (face, ix, iy) for every place within `grow` of the box of a face, in the cells of mask. ix, iy count places (cells x sub).
        between: (low, high) maps of the cells: a face is kept where it reaches into low..high."""
        c = self.cell
        lo, hi = T[:, :, :2].min(1) - grow - self.at, T[:, :, :2].max(1) + grow - self.at
        x0, y0 = (np.clip(np.floor(lo[:, i] / c), 0, n - 1).astype(np.int64) for i, n in ((0, self.nx), (1, self.ny)))
        x1, y1 = (np.clip(np.floor(hi[:, i] / c), 0, n - 1).astype(np.int64) for i, n in ((0, self.nx), (1, self.ny)))
        face, row = _spread(y1 - y0 + 1); y = y0[face] + row; wide = x1[face] - x0[face] + 1
        ends = np.cumsum(wide); start = 0
        while start < len(face):
            stop = max(start + 1, int(np.searchsorted(ends, (ends[start] - wide[start]) + PAIRS // (sub * sub), 'right')))
            which, col = _spread(wide[start:stop])
            f, ix, iy = face[start:stop][which], x0[face[start:stop]][which] + col, y[start:stop][which]
            start = stop
            if mask is not None:
                keep = mask[iy, ix]; f, ix, iy = f[keep], ix[keep], iy[keep]
            if between is not None:
                keep = (T[f, :, 2].max(1) > between[0][iy, ix]) & (T[f, :, 2].min(1) < between[1][iy, ix]); f, ix, iy = f[keep], ix[keep], iy[keep]
            if sub > 1:
                f = np.repeat(f, sub * sub); k = np.tile(np.arange(sub * sub), len(ix))
                ix = np.repeat(ix, sub * sub) * sub + k % sub; iy = np.repeat(iy, sub * sub) * sub + k // sub
            if len(f): yield f, ix, iy


def _columns(grid, T, normal, floor, mask, sub):
    """Where the faces cross the upright lines through the places: (place, height, face), sorted by place and height."""
    flat = np.flatnonzero((np.abs(normal[:, 2]) > NOT_FLOOR) & floor)
    place, z, face = [], [], []
    A, B, C = T[flat, 0], T[flat, 1], T[flat, 2]
    for f, ix, iy in grid.pairs(T[flat], 0.0, mask, sub):
        x, y = grid.xy(ix, iy, sub); a, b, c = A[f], B[f], C[f]
        d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
        u = ((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (y - a[:, 1])) / d
        v = ((b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (x - a[:, 0]) * (b[:, 1] - a[:, 1])) / d
        hit = (u >= 0) & (v >= 0) & (u + v <= 1)
        place.append((iy * (grid.nx * sub) + ix)[hit]); face.append(flat[f[hit]])
        z.append((a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2]))[hit])
    if not place: return np.empty(0, np.int64), np.empty(0), np.empty(0, np.int64)
    place, z, face = map(np.concatenate, (place, z, face))
    order = np.lexsort((z, place)); return place[order], z[order], face[order]


def _inside(place, z, face, shell):
    """Is each crossing inside a solid: an odd number of the faces of some closed piece straight above it?"""
    n = len(place); out = np.zeros(n, bool)
    closed = np.flatnonzero(shell[face] >= 0)
    if not len(closed): return out
    cp, cz, cs = place[closed], z[closed], shell[face[closed]]
    first, last = np.searchsorted(cp, place, 'left'), np.searchsorted(cp, place, 'right')
    i, k = _spread(last - first); j = first[i] + k
    above = cz[j] > z[i] + 1e-4; i, j = i[above], j[above]
    keys, count = np.unique(i.astype(np.int64) * (int(shell.max()) + 1) + cs[j], return_counts=True)
    out[keys[count % 2 == 1] // (int(shell.max()) + 1)] = True
    return out


def _segment(px, py, a, b, there):
    """The level distance from points to the segments a-b; infinite where there is none."""
    dx, dy = b[:, 0] - a[:, 0], b[:, 1] - a[:, 1]
    t = np.clip(((px - a[:, 0]) * dx + (py - a[:, 1]) * dy) / np.maximum(dx * dx + dy * dy, 1e-18), 0, 1)
    return np.where(there, np.hypot(a[:, 0] + t * dx - px, a[:, 1] + t * dy - py), np.inf)


def _reach(px, py, P, lo, hi):
    """For pairs of a place and a triangle P (n, 3, 3): the level distance to the part of the triangle between the heights lo and hi,
    infinite where no part lies between them."""
    d = np.full(len(px), np.inf)
    ends = []                                                   # where the edges cross the two heights
    for i, j in ((0, 1), (1, 2), (2, 0)):
        a, b = P[:, i], P[:, j]; rise = b[:, 2] - a[:, 2]; safe = np.where(np.abs(rise) < 1e-9, 1e-9, rise)
        t0, t1 = (lo - a[:, 2]) / safe, (hi - a[:, 2]) / safe
        first, last = np.maximum(np.minimum(t0, t1), 0), np.minimum(np.maximum(t0, t1), 1)
        level = np.abs(rise) < 1e-9
        between = (a[:, 2] > lo) & (a[:, 2] < hi)
        first = np.where(level, np.where(between, 0, 1), first); last = np.where(level, np.where(between, 1, 0), last)
        there = first <= last
        u = a + (b - a) * first[:, None]; v = a + (b - a) * last[:, None]
        d = np.minimum(d, _segment(px, py, u, v, there))
        for at in (lo, hi):
            t = (at - a[:, 2]) / safe; cross = ~level & (t >= 0) & (t <= 1)
            ends.append((a + (b - a) * t[:, None], cross, at is lo))
    for isLow in (True, False):                                 # the cut of the triangle at each of the two heights
        pts = [(q, c) for q, c, low in ends if low == isLow]
        for (q, c), (r, e) in ((pts[0], pts[1]), (pts[1], pts[2]), (pts[2], pts[0])): d = np.minimum(d, _segment(px, py, q, r, c & e))
    a, b, c = P[:, 0], P[:, 1], P[:, 2]                         # and straight over or under the place
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    safe = np.where(np.abs(area) < 1e-12, 1.0, area)
    u = ((px - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (py - a[:, 1])) / safe
    v = ((b[:, 0] - a[:, 0]) * (py - a[:, 1]) - (px - a[:, 0]) * (b[:, 1] - a[:, 1])) / safe
    z = a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2])
    over = (np.abs(area) >= 1e-12) & (u >= 0) & (v >= 0) & (u + v <= 1) & (z > lo) & (z < hi)
    return np.where(over, 0.0, d)


# ------------------------------------------------------------------ places to stand, and how they join
class _Nodes:
    """Places with a floor. ix, iy in the finest places; z; nx, ny the rise of the floor per metre; state: 0 stands, else why not."""
    FREE, STEEP, SOLID, NARROW, LOW, LEDGE = range(6)
    FIELDS = ('ix', 'iy', 'x', 'y', 'z', 'gx', 'gy', 'state', 'gap', 'by', 'coarse')

    def __init__(self, **k): self.__dict__.update(k)

    def __len__(self): return len(self.z)


def _clearance(grid, level, who, mask, sub, place, x, y, z, open_):
    """For places (their cell keys, sorted, and where exactly they are): (how near the nearest thing in the way is, its owner or -1,
    is it only over the head)."""
    T, owner = level[0], level[1]
    wide = grid.nx * sub; radius = who['width'] / 2
    gap, by = np.full((2, len(place)), radius), np.full((2, len(place)), -1, np.int64)     # [0] what is in the way of the body, [1] what is over the head
    keys = place                                             # sorted: the floors of one place stand together
    zlo, zhi = T[:, :, 2].min(1), T[:, :, 2].max(1)
    lo2, hi2 = T[:, :, :2].min(1), T[:, :, :2].max(1)
    if open_.any(): near = np.flatnonzero((zhi > z[open_].min() + who['step'] + TOL) & (zlo < z[open_].max() + who['height']))
    else: near = np.empty(0, np.int64)
    if len(near):
        low_, high_ = np.full((grid.ny, grid.nx), np.inf), np.full((grid.ny, grid.nx), -np.inf)        # the floors in each cell: what is in the way of none of them is not looked at
        cell_ = (place[open_] // wide // sub, place[open_] % wide // sub)
        np.minimum.at(low_, cell_, z[open_] + who['step']); np.maximum.at(high_, cell_, z[open_] + who['height'])
        for f, ix, iy in grid.pairs(T[near], radius, mask, sub, (low_, high_)):
            f = near[f]; key = iy * wide + ix
            first, last = np.searchsorted(keys, key, 'left'), np.searchsorted(keys, key, 'right')
            i, k = _spread(last - first); i_node = first[i] + k; f = f[i]
            h = z[i_node]
            maybe = open_[i_node] & (zhi[f] > h + who['step'] + TOL) & (zlo[f] < h + who['height'] - TOL)
            if not who.get('overhead', True): maybe &= zlo[f] < h + who['height'] * OVERHEAD      # lintels, beams and ceilings taken away
            i_node, f, h = i_node[maybe], f[maybe], h[maybe]
            px, py = x[i_node], y[i_node]
            box = np.hypot(np.maximum(0, np.maximum(lo2[f, 0] - px, px - hi2[f, 0])), np.maximum(0, np.maximum(lo2[f, 1] - py, py - hi2[f, 1]))) < radius
            i_node, f, h, px, py = i_node[box], f[box], h[box], px[box], py[box]
            if not len(f): continue
            P, top = T[f], h + who['height'] - TOL
            d = _reach(px, py, P, h + who['step'] + TOL, top)
            for _ in range(4):                     # the part in the way begins higher the farther off it is (CONE): look again from there
                k = np.flatnonzero(d < radius - 1e-3)
                d[k] = _reach(px[k], py[k], P[k], h[k] + who['step'] + d[k] * CONE + TOL, top[k])
            hit = d < radius - 1e-3
            i_node, f, d = i_node[hit], f[hit], d[hit]
            over = (zlo[f] > h[hit] + who['height'] * OVERHEAD).astype(int)
            order = np.lexsort((-d, i_node, over)); i_node, f, d, over = i_node[order], f[order], d[order], over[order]
            if not len(d): continue
            last_ = np.flatnonzero(np.r_[(i_node[1:] != i_node[:-1]) | (over[1:] != over[:-1]), True])
            i_node, f, d, over = i_node[last_], f[last_], d[last_], over[last_]
            closer = d < gap[over, i_node]
            i_node, f, d, over = i_node[closer], f[closer], d[closer], over[closer]
            gap[over, i_node] = d; by[over, i_node] = owner[f]
    low = by[0] < 0                                               # nothing but what is over the head
    return gap.min(0), np.where(low, by[1], by[0]), low


def _stand(grid, level, who, mask, sub, samples=None):
    """The places with a floor in the cells of mask, each judged for this walker."""
    T, owner, shell, normal, floor_ = level
    place, z, face = samples if samples is not None else _columns(grid, T, normal, floor_, mask, sub)
    n = normal[face]; floor = np.abs(n[:, 2]) > NOT_FLOOR
    solid = _inside(place, z, face, shell)[floor]; place, z, n = place[floor], z[floor], n[floor]
    wide = grid.nx * sub
    state = np.where(np.abs(n[:, 2]) < math.cos(math.radians(who['slope'])) - 1e-6, _Nodes.STEEP, _Nodes.FREE)
    state = np.where(solid, _Nodes.SOLID, state)
    radius = who['width'] / 2
    open_ = state != _Nodes.SOLID
    x, y = grid.xy(place % wide, place // wide, sub)
    gap, by, low = _clearance(grid, level, who, mask, sub, place, x, y, z, open_)
    if sub > 1:                                                  # refused by a few centimetres: step straight away from the thing, and look there
        k = np.flatnonzero((state == _Nodes.FREE) & (by >= 0) & (gap > radius - NUDGE) & (gap < radius))
        if len(k):
            away = np.zeros((len(k), 2))
            for axis, (dx, dy) in enumerate(((.005, 0), (0, .005))):
                one = np.zeros(len(k), bool); two = []
                for sign in (1, -1):
                    is_ = np.zeros(len(z), bool); is_[k] = True
                    two.append(_clearance(grid, level, who, mask, sub, place[is_], x[is_] + sign * dx, y[is_] + sign * dy, z[is_], open_[is_])[0])
                away[:, axis] = two[0] - two[1]
            size = np.hypot(*away.T); move = away / np.maximum(size, 1e-9)[:, None] * (radius - gap[k] + .001)[:, None]
            nx, ny = x[k] + move[:, 0], y[k] + move[:, 1]
            there = _clearance(grid, level, who, mask, sub, place[k], nx, ny, z[k], open_[k])
            good = (size > 1e-9) & (there[1] < 0)
            x[k[good]], y[k[good]], gap[k[good]], by[k[good]] = nx[good], ny[good], there[0][good], -1
    hit = (by >= 0) & (state != _Nodes.SOLID)
    state = np.where(hit & (state == _Nodes.FREE), np.where(low, _Nodes.LOW, _Nodes.NARROW), state)
    ix, iy = place % wide, place // wide
    if sub == 1: ix, iy = ix * SUB + 1, iy * SUB + 1
    nz = np.where(n[:, 2] == 0, 1.0, n[:, 2])
    ix, iy, by = ix.astype(np.int32), iy.astype(np.int32), by.astype(np.int32)
    return _Nodes(ix=ix, iy=iy, x=x, y=y, z=z, gx=(-n[:, 0] / nz).astype(np.float32), gy=(-n[:, 1] / nz).astype(np.float32), state=state.astype(np.int8), gap=np.where(state == _Nodes.SOLID, 0.0, gap),
                  by=by, coarse=np.full(len(z), sub == 1))


def _refine(grid, nodes, who):
    """The cells to look at again: where floors stand beside places that are refused, beside none, or above a step; and where a refusal is
    near enough that a place a few centimetres on may do."""
    ok = nodes.state == _Nodes.FREE
    bx, by = nodes.ix // SUB, nodes.iy // SUB
    mask = np.zeros((grid.ny, grid.nx), bool)
    marginal = (nodes.state != _Nodes.FREE) & (nodes.state != _Nodes.SOLID) & (nodes.gap > who['width'] / 2 - grid.cell * .75)
    marginal |= nodes.state == _Nodes.STEEP
    mask[by[marginal], bx[marginal]] = True
    keys = by[ok] * grid.nx + bx[ok]; z = nodes.z[ok]; order = np.lexsort((z, keys)); keys, z = keys[order], z[order]
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        x, y = np.clip(bx[ok] + dx, 0, grid.nx - 1), np.clip(by[ok] + dy, 0, grid.ny - 1); to = y * grid.nx + x
        first, last = np.searchsorted(keys, to, 'left'), np.searchsorted(keys, to, 'right')
        i, k = _spread(last - first)
        met = np.zeros(len(to), bool); met[i[np.abs(z[first[i] + k] - nodes.z[ok][i]) <= who['step'] + TOL]] = True
        mask[y[~met], x[~met]] = True; mask[by[ok][~met], bx[ok][~met]] = True
    return mask


def _ledges(grid, nodes, who):
    """Which places have less than FOOTING of floor under them, along x or along y. A crack of one place is passed over."""
    wide = grid.nx * SUB
    refined = np.zeros((grid.ny, grid.nx), bool); refined[nodes.iy[~nodes.coarse] // SUB, nodes.ix[~nodes.coarse] // SUB] = True
    keys = nodes.iy.astype(np.int64) * wide + nodes.ix; order = np.argsort(keys, kind='stable'); keys = keys[order]; z = nodes.z[order]
    out = np.zeros(len(nodes), bool); mine = np.flatnonzero(~nodes.coarse & (nodes.state == _Nodes.FREE))        # a cell not looked at again has floor all round
    need = int(round(FOOTING / grid.fine)); rise = max(who['step'], grid.fine * math.tan(math.radians(who['slope']))) + TOL
    for dx, dy in ((1, 0), (0, 1)):
        run = np.ones(len(mine), int)
        for sign in (1, -1):
            h = nodes.z[mine].copy(); going = np.ones(len(mine), bool); missed = np.zeros(len(mine), int)
            for k in range(1, need):
                tx, ty = nodes.ix[mine] + sign * k * dx, nodes.iy[mine] + sign * k * dy
                tx, ty = np.clip(tx, 0, wide - 1), np.clip(ty, 0, grid.ny * SUB - 1)
                plain = ~refined[ty // SUB, tx // SUB]
                to = np.where(plain, ty // SUB * SUB + 1, ty).astype(np.int64) * wide + np.where(plain, tx // SUB * SUB + 1, tx)
                first, last = np.searchsorted(keys, to, 'left'), np.searchsorted(keys, to, 'right')
                i, j = _spread(last - first); at = first[i] + j
                near = np.abs(z[at] - h[i]) <= rise
                found = np.zeros(len(mine), bool); found[i[near]] = True; h[i[near]] = z[at][near]
                run += going & found
                missed = np.where(found, 0, missed + 1); going &= missed < 2
        out[mine[run < need]] = True
    return out


def _components(n, a, b):
    """The piece each of n points belongs to, when a[i] and b[i] are joined."""
    label = np.arange(n)
    while len(a):
        low = np.minimum(label[a], label[b])
        before = label.copy()
        np.minimum.at(label, label[a], low); np.minimum.at(label, label[b], low)
        while True:
            jumped = label[label]
            if np.array_equal(jumped, label): break
            label = jumped
        if np.array_equal(before, label): break
    return label


def _joins(grid, nodes, who, allow=None):
    """(a, b): the pairs of places a walker goes between. allow: a mask of the places to count, those that stand unless said."""
    free = np.flatnonzero(nodes.state == _Nodes.FREE if allow is None else allow)
    wide = grid.nx * SUB
    refined = np.zeros((grid.ny, grid.nx), bool)
    fine = free[~nodes.coarse[free]]; coarse = free[nodes.coarse[free]]
    refined[nodes.iy[~nodes.coarse] // SUB, nodes.ix[~nodes.coarse] // SUB] = True
    keys = nodes.iy[free].astype(np.int64) * wide + nodes.ix[free]; order = np.argsort(keys, kind='stable'); keys, ids = keys[order], free[order].astype(np.int32)
    fine, coarse = fine.astype(np.int32), coarse.astype(np.int32)
    tan = math.tan(math.radians(who['slope']))
    A, B = [], []

    def link(src, tx, ty):
        inside = (tx >= 0) & (ty >= 0) & (tx < wide) & (ty < grid.ny * SUB)
        src, tx, ty = src[inside], tx[inside], ty[inside]
        plain = ~refined[ty // SUB, tx // SUB]                    # a cell not looked at again is one place, at its middle
        tx = np.where(plain, tx // SUB * SUB + 1, tx); ty = np.where(plain, ty // SUB * SUB + 1, ty)
        to = ty.astype(np.int64) * wide + tx
        first, last = np.searchsorted(keys, to, 'left'), np.searchsorted(keys, to, 'right')
        i, k = _spread(last - first); a, b = src[i], ids[first[i] + k]
        dx, dy = nodes.x[b] - nodes.x[a], nodes.y[b] - nodes.y[a]
        dz = nodes.z[b] - nodes.z[a]; far = np.hypot(dx, dy)
        slack = max(who['step'], .004) + TOL
        climbs = (np.abs(dz) <= far * tan * 1.01 + TOL) & ((np.abs(dz - (nodes.gx[a] * dx + nodes.gy[a] * dy)) <= slack) | (np.abs(dz - (nodes.gx[b] * dx + nodes.gy[b] * dy)) <= slack))
        ok = (a != b) & ((np.abs(dz) <= who['step'] + TOL) | climbs)
        A.append(a[ok]); B.append(b[ok])

    for dx in range(-2, 3):                                       # up to 10 cm on: a walker strides over a crack
        for dy in range(-2, 3):
            if (dx, dy) > (0, 0) or (len(coarse) and (dx, dy) != (0, 0)): link(fine, nodes.ix[fine] + dx, nodes.iy[fine] + dy)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if (dx, dy) != (0, 0): link(coarse, nodes.ix[coarse] + dx * SUB, nodes.iy[coarse] + dy * SUB)
    return (np.concatenate(A), np.concatenate(B)) if A else (np.empty(0, int), np.empty(0, int))


class _Look:
    """The level judged for one walker: its places, and which of them hang together."""
    def __init__(self, grid, level, who, first):
        self.grid, self.who = grid, who
        coarse = _stand(grid, level, who, None, 1, first)
        mask = _refine(grid, coarse, who)
        if mask.any():
            fine = _stand(grid, level, who, mask, SUB)
            keep = ~mask[coarse.iy // SUB, coarse.ix // SUB]
            self.nodes = _Nodes(**{k: np.concatenate([getattr(coarse, k)[keep], getattr(fine, k)]) for k in _Nodes.FIELDS})
        else: self.nodes = coarse
        n = self.nodes
        n.state[_ledges(grid, n, who)] = _Nodes.LEDGE
        self.x, self.y = n.x, n.y
        self.piece = _components(len(n), *_joins(grid, n, who))

    def keep(self, mask):
        """Forget every place outside the mask."""
        self.nodes = _Nodes(**{k: getattr(self.nodes, k)[mask] for k in _Nodes.FIELDS}); self.x, self.y = self.nodes.x, self.nodes.y; self.piece = self.piece[mask]

    def near(self, p, radius, down, up):
        """The places to stand within radius of the point and between p.z - down and p.z + up, the nearest first."""
        n = self.nodes; d = np.hypot(self.x - p[0], self.y - p[1])
        ok = (n.state == _Nodes.FREE) & (d <= radius)
        if p[2] is not None: ok &= (n.z >= p[2] - down) & (n.z <= p[2] + up)
        i = np.flatnonzero(ok)
        return i[np.argsort(d[i] + (np.abs(n.z[i] - p[2]) if p[2] is not None else 0))]

    def reached(self, start):
        """The places joined to the start, as a mask; None when there is no place to stand at the start."""
        i = self.near(start, .35, 1.5, self.who['step'] + .05)
        return None if not len(i) else self.piece == self.piece[i[0]]


class Goal:
    """One goal: .name, .point, .reached, .close (only just not), .why, .by (the object in the way), .near (the nearest place reached), .away (m)."""
    def __init__(self, name, point): self.name, self.point, self.reached, self.close, self.why, self.by, self.near, self.away = name, point, False, False, '', '', None, None

    def __repr__(self): return f'Goal({self.name!r}, reached={self.reached}' + (f', close={self.close}, why={self.why!r}, by={self.by!r}, away={self.away}' if not self.reached else '') + ')'


class Result:
    """What check() found: .goals {name: Goal}, .reached {name: bool}, .findings, .start, .who, .area (m2 reached)."""
    def __init__(self, **k): self.__dict__.update(k)

    @property
    def reached(self): return {g.name: g.reached for g in self.goals.values()}

    @property
    def area(self):
        n = self._look.nodes
        if self._got is None: return 0.0
        return float(np.where(n.coarse[self._got], self._look.grid.cell ** 2, self._look.grid.fine ** 2).sum())

    def lifted(self, limit):
        """The level judged with one limit out of the way ('step', 'slope', 'headroom', 'width'), or nearly met ('close')."""
        if limit not in self._lifted:
            changes = {k: self.who[k] * (1 + v) if k == 'slope' else self.who[k] + v for k, v in CLOSE.items()} if limit == 'close' else LIFT[limit]
            who = {**self.who, **{k: (max(v, self.who[k]) if k in ('step', 'slope') else min(v, self.who.get(k, v))) for k, v in changes.items()}}
            look = _Look(self._grid, self._level, who, self._first)
            got = look.reached(self.start)
            if got is not None: look.keep(got); got = np.ones(len(look.nodes), bool)      # a large level judged five ways would not fit in memory
            self._lifted[limit] = look, got
        return self._lifted[limit]


def _point(p, what):
    if hasattr(p, 'matrix_world'): p = p.matrix_world.translation
    p = tuple(None if v is None else float(v) for v in p)
    if len(p) == 2: p += (None,)
    if len(p) != 3 or None in p[:2] or not all(v is None or math.isfinite(v) for v in p): raise ValueError(f'{what} is a point (x, y) or (x, y, z) in metres, or an object; not {p}')
    return p


def _there(look, got, goal, radius):
    i = look.near(goal, radius, .5, look.who['step'] + .3)
    return got is not None and bool(got[i].any())


def _nearest(look, got, p):
    i = np.flatnonzero(got)
    d = np.hypot(look.x[i] - p[0], look.y[i] - p[1]); d = np.hypot(d, look.nodes.z[i] - p[2]) if p[2] is not None else d
    k = int(np.argmin(d)); j = i[k]
    return (round(float(look.x[j]), 3), round(float(look.y[j]), 3), round(float(look.nodes.z[j]), 3)), round(float(d[k]), 2)


def _blocking(look, got, p, names):
    """(why, object) when no one limit opens the way: the way to the goal that brushes least against things, and the thing that stands in
    the most of it. Round the walls if a way leads through what is merely near, else through them. ('gap', '') when there is no way."""
    n = look.nodes; half = look.who['width'] / 2
    ends = np.hypot(look.x - p[0], look.y - p[1]) <= .4
    if p[2] is not None: ends &= (n.z >= p[2] - .5) & (n.z <= p[2] + look.who['step'] + .3)
    refused = n.state != _Nodes.FREE
    cost = 1 + np.where(refused, 20 + 80 * ((half - n.gap) / half) ** 2, 0)          # the middle of a way costs less than its sides
    for allow in (n.state != _Nodes.SOLID, np.ones(len(n), bool)):
        a, b = _joins(look.grid, n, look.who, allow)
        src, dst = np.r_[a, b], np.r_[b, a]; order = np.argsort(src, kind='stable'); src, dst = src[order], dst[order]
        first = np.searchsorted(src, np.arange(len(n) + 1))
        edge = got[src] & ~got[dst]                                                   # out from what was reached
        best, came, queue = {}, {}, []
        for i, j in zip(src[edge].tolist(), dst[edge].tolist()):
            if cost[j] < best.get(j, math.inf): best[j], came[j] = float(cost[j]), i; queue.append((best[j], j))
        heapq.heapify(queue); wanted = ends & allow; hit = None
        while queue:
            so_far, i = heapq.heappop(queue)
            if so_far > best[i]: continue
            if wanted[i]: hit = i; break
            for j in dst[first[i]:first[i + 1]].tolist():
                if not got[j] and so_far + cost[j] < best.get(j, math.inf): best[j], came[j] = so_far + float(cost[j]), i; heapq.heappush(queue, (best[j], j))
        if hit is None: continue
        way = [hit]
        while way[-1] in came: way.append(came[way[-1]])
        shut = [j for j in way[::-1] if refused[j] and n.by[j] >= 0]
        if not shut:
            if any(n.state[j] == _Nodes.SOLID for j in way): return 'width', ''
            continue
        most = int(np.bincount(n.by[shut], weights=(half - n.gap[shut]) ** 2 + 1e-6).argmax())     # the thing that stands deepest in the way, not a jamb brushed
        j = next(j for j in shut if n.by[j] == most)
        return {_Nodes.STEEP: 'slope', _Nodes.SOLID: 'width', _Nodes.NARROW: 'width', _Nodes.LOW: 'headroom', _Nodes.LEDGE: 'gap'}[int(n.state[j])], names[most]
    return 'gap', ''


def _stoppers(look, strict_got, lifted_got, grid, names, limit):
    """The objects that refused the places a walker gets to once `limit` is lifted: the commonest one beside where it could go before."""
    n = look.nodes; want = _Nodes.LOW if limit == 'headroom' else _Nodes.NARROW
    open_, got = lifted_got
    if limit not in ('width', 'headroom'): return ''
    gained = np.zeros((grid.ny * SUB, grid.nx * SUB), bool); gained[open_.nodes.iy[got], open_.nodes.ix[got]] = True
    i = np.flatnonzero((n.state == want) & (n.by >= 0))
    i = i[gained[n.iy[i], n.ix[i]]]
    if strict_got is not None and len(i):
        seen = np.zeros((grid.ny, grid.nx), bool); seen[n.iy[strict_got] // SUB, n.ix[strict_got] // SUB] = True
        grown = seen.copy()
        for axis in (0, 1):
            for s in (-2, -1, 1, 2): grown |= np.roll(seen, s, axis)
        near = i[grown[n.iy[i] // SUB, n.ix[i] // SUB]]; i = near if len(near) else i
    if not len(i): return ''
    return names[int(np.bincount(n.by[i]).argmax())]


def check(objs=None, start=(0, 0, 0), goals=(), person='adult', cell=CELL, through=(), radius=.4, quiet=False):
    """Walk from start toward each goal. start, goals: (x, y, z) with z at about floor level ((x, y) takes any floor), or an object.
    goals: a list, or {name: point}. person: a preset of PEOPLE or a dictionary (see person()). through: names or objects walked through
    (tall grass). radius: how near a goal a walker must stand. -> Result, with .findings (finding.py)."""
    who = _measures(person)
    if not isinstance(goals, dict):
        goals = list(goals)
        if goals and isinstance(goals[0], (int, float)): goals = [goals]
        goals = {getattr(g, 'name', f'goal {i + 1}'): g for i, g in enumerate(goals)}
    if not goals: raise ValueError('no goal: where should the walker get to?')
    if not .03 <= cell <= .3: raise ValueError(f'cell={cell}: between 0.03 and 0.3 m; a walker strides over 0.1 m')
    start = _point(start, 'start'); goals = {name: Goal(name, _point(p, f'goal {name!r}')) for name, p in goals.items()}
    T, owner, shell, floor, names = triangles(objs, through)
    normal = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); normal /= np.linalg.norm(normal, axis=1)[:, None]
    grid = _Grid(T, cell); level = (T, owner, shell, normal, floor); first = _columns(grid, T, normal, floor, None, 1)
    look = _Look(grid, level, who, first); got = look.reached(start)
    result = Result(goals=goals, who=who, start=start, names=names, findings=[], _look=look, _got=got, _grid=grid, _level=level, _first=first, _lifted={})
    if got is None:
        n = look.nodes; i = np.flatnonzero(np.hypot(look.x - start[0], look.y - start[1]) <= .2)
        if start[2] is not None: i = i[(n.z[i] <= start[2] + who['step'] + .05) & (n.z[i] >= start[2] - 1.5)]
        if not len(i): said = f'the start {_said(start)} is in the air or off the level: no floor within 1.5 m under it'
        else:
            j = i[int(np.lexsort((np.hypot(look.x[i] - start[0], look.y[i] - start[1]), -np.round(n.z[i], 2)))[0])]
            what = {_Nodes.SOLID: 'inside something solid', _Nodes.STEEP: 'on a slope too steep to stand on', _Nodes.LOW: 'under something too low'}.get(int(n.state[j]), 'too close to something')
            said = f'the start {_said(start)} is {what}' + (f' ({names[n.by[j]]})' if n.by[j] >= 0 else '')
        result.findings.append(must(said, 'Start on open floor', check='walk.check'))
        for g in goals.values(): g.why = 'start'
    for g in goals.values():
        if got is None: break
        if _there(look, got, g.point, radius): g.reached = True; continue
        g.near, g.away = _nearest(look, got, g.point)
        n = look.nodes; beside = np.hypot(look.x - g.point[0], look.y - g.point[1]) <= radius
        if g.point[2] is not None: beside &= (n.z >= g.point[2] - .5) & (n.z <= g.point[2] + who['step'] + .3)
        if not beside.any():                                     # no floor there at all: lifting a limit cannot make one
            g.why = 'gap'; _say(result, g); continue
        eased, eased_got = result.lifted('close')
        g.close = _there(eased, eased_got, g.point, radius)
        for limit in LIFT:
            open_, open_got = result.lifted(limit)
            if _there(open_, open_got, g.point, radius): g.why = limit; g.by = _stoppers(look, got, (open_, open_got), grid, names, limit); break
        else: g.why, g.by = _blocking(look, got, g.point, names)
        _say(result, g)
    if not quiet:
        print('walk:', ', '.join(f'{g.name} reached' if g.reached else f'{g.name} NOT reached ({g.why})' for g in goals.values()))
        for f in finding.first(result.findings): print(f'  {f.severity:10} {f}')
    return result


def _say(result, g):
    who = result.who
    words = {'step': f'a step higher than {who["step"] * 100:g} cm', 'slope': f'a slope steeper than {who["slope"]:g} degrees', 'headroom': f'less than {who["height"]:g} m of headroom',
             'width': f'no room for a body {who["width"]:g} m wide', 'gap': 'no floor to go on'}[g.why]
    said = f'{g.name} {_said(g.point)} is not reached: {words}' + (f' at {g.by}' if g.by else '') + f'; the nearest place reached is {_said(g.near)}, {g.away:g} m away'
    if g.close: result.findings.append(note(f'{said}. It is close to the limit', 'Widen or ease it if it should be sure', object=g.by, check='walk.check'))
    else: result.findings.append(must(said, {'step': 'Lower the step or add one between', 'slope': 'Make the ramp longer', 'headroom': 'Raise it', 'width': 'Widen the way or open the door', 'gap': 'Join the floors'}[g.why], object=g.by, check='walk.check'))


def _said(p): return '(' + ', '.join('any' if v is None else f'{v:.2f}' for v in p) + ')'


# ------------------------------------------------------------------ the picture
COLOURS = {'reached': (.30, .72, .35), 'step': (.92, .38, .14), 'slope': (.62, .30, .75), 'headroom': (.20, .50, .90), 'width': (.96, .76, .10),
           'cut off': (.55, .55, .58), 'margin': (.72, .72, .70), 'solid': (.20, .20, .22), 'nothing': (.93, .92, .89)}
KEY = (('reached', 'reached'), ('step', 'past a step too high'), ('slope', 'too steep, or past it'), ('headroom', 'under or past too low'),
       ('width', 'past too narrow a way'), ('cut off', 'cut off otherwise'), ('margin', 'no room to stand: beside a thing'), ('solid', 'a thing'))


def _levels(result, z, got):
    """The floors to draw beside each other: the heights of the start, the goals and the large pieces reached, a body's height apart."""
    marks = [p[2] for p in [result.start] + [g.point for g in result.goals.values()] if p[2] is not None]
    if got is not None:
        hist, edges = np.histogram(z[got], bins=np.arange(z.min() - .05, z.max() + .15, .1))
        marks += [float(edges[i] + .05) for i in np.flatnonzero(hist > max(40, got.sum() * .12))]
    if not marks: marks = [float(np.median(z))]
    marks.sort(); apart = max(1.8, result.who['height'])
    out = [marks[0]]
    for m in marks[1:]:
        if m - out[-1] >= apart: out.append(m)
    return out


def _disc(img, x, y, r, colour):
    h, w = img.shape[:2]; yy, xx = np.ogrid[max(y - r, 0):min(y + r + 1, h), max(x - r, 0):min(x + r + 1, w)]
    part = img[max(y - r, 0):min(y + r + 1, h), max(x - r, 0):min(x + r + 1, w)]
    part[(xx - x) ** 2 + (yy - y) ** 2 <= r * r] = colour


def _mark(img, x, y, word, fill, size=15):
    """A disc with a number or a letter in it."""
    _disc(img, x, y, 13, (0, 0, 0)); _disc(img, x, y, 11, fill)
    text = finding.caption([word], 24, size); bright = text.mean(2) > .5
    ys, xs = np.nonzero(bright)
    if not len(ys): return
    oy, ox = y - int(round((ys.min() + ys.max()) / 2)), x - int(round((xs.min() + xs.max()) / 2))
    keep = (ys + oy >= 0) & (ys + oy < img.shape[0]) & (xs + ox >= 0) & (xs + ox < img.shape[1])
    img[ys[keep] + oy, xs[keep] + ox] = (0, 0, 0)


def picture(result, path, width=1600, title=None, lines=()):
    """A view from above, a panel for each floor: green is reached, the other colours say why not. S is the start, the numbers are the
    goals (green reached, red not; a line runs to the nearest place reached). lines: [[(x, y), ...], ...] drawn in white dashes, such as the
    middle of a path. Returns the path of the PNG."""
    look, got = result._look, result._got; n = look.nodes; grid = look.grid
    if got is None: got = np.zeros(len(n), bool)
    colour = np.full(len(n), 'cut off', dtype='U8')
    colour[(n.state == _Nodes.NARROW) | (n.state == _Nodes.LEDGE)] = 'margin'; colour[n.state == _Nodes.LOW] = 'headroom'; colour[n.state == _Nodes.SOLID] = 'solid'
    colour[n.state == _Nodes.STEEP] = 'slope'; colour[got] = 'reached'
    wanting = ~got & (n.state == _Nodes.FREE)
    if wanting.any() and got.any():                              # ground that would be reached, were one limit out of the way
        for limit in LIFT:
            open_, open_got = result.lifted(limit)
            if open_got is None: continue
            seen = np.zeros((grid.ny * SUB, grid.nx * SUB), bool); zz = np.full(seen.shape, -1e9)
            for coarse in (True, False):
                i = np.flatnonzero(open_got & (open_.nodes.coarse == coarse))
                for dx in ((-1, 0, 1) if coarse else (0,)):
                    for dy in ((-1, 0, 1) if coarse else (0,)): seen[open_.nodes.iy[i] + dy, open_.nodes.ix[i] + dx] = True; zz[open_.nodes.iy[i] + dy, open_.nodes.ix[i] + dx] = open_.nodes.z[i]
            hit = wanting & (colour == 'cut off') & seen[n.iy, n.ix] & (np.abs(zz[n.iy, n.ix] - n.z) < .3)
            colour[hit] = limit
    for g in result.goals.values():                              # the ground round a goal that no one limit opens takes the colour of what stops it
        if g.reached or g.why not in ('step', 'slope', 'headroom', 'width'): continue
        i = look.near(g.point, .4, .5, look.who['step'] + .3)
        if len(i): colour[(look.piece == look.piece[i[0]]) & (colour == 'cut off')] = g.why
    standing = (n.state == _Nodes.FREE) | (n.state == _Nodes.STEEP)
    levels = _levels(result, n.z, got if got.any() else None)
    shown = standing | got
    if not shown.any(): shown = np.ones(len(n), bool)
    pts = np.array([[result.start[0], result.start[1]]] + [g.point[:2] for g in result.goals.values()])
    focus = np.vstack([np.c_[look.x[got], look.y[got]], pts]) if got.any() else np.vstack([np.c_[look.x[shown], look.y[shown]], pts])
    lo, hi = focus.min(0) - 1.5, focus.max(0) + 1.5
    columns = min(len(levels), 3); rows = math.ceil(len(levels) / columns)
    scale = min((width - 12 * (columns + 1)) / columns / (hi[0] - lo[0]), 1000 / (hi[1] - lo[1]) / rows, 140)
    pw, ph = max(int((hi[0] - lo[0]) * scale), 40), max(int((hi[1] - lo[1]) * scale), 40)
    sheet_w = max(columns * pw + 12 * (columns + 1), 900)
    panels = []
    order = np.argsort(n.z, kind='stable')
    for k, z0 in enumerate(levels):
        low = -1e9 if k == 0 else (levels[k - 1] + z0) / 2; high = 1e9 if k == len(levels) - 1 else (z0 + levels[k + 1]) / 2
        img = np.empty((ph, pw, 3)); img[:] = COLOURS['nothing']
        i = order[(n.z[order] >= max(low, z0 - 1.2)) & (n.z[order] < min(high, z0 + 1.4))]
        i = i[np.argsort(n.state[i] == _Nodes.FREE, kind='stable')]               # a floor to stand on is drawn over what lies under a thing
        for coarse in (True, False):
            j = i[n.coarse[i] == coarse]
            side = grid.cell if coarse else grid.fine
            px = np.floor((look.x[j] - side / 2 - lo[0]) * scale).astype(int); py = np.floor((hi[1] - look.y[j] - side / 2) * scale).astype(int)
            s = max(int(math.ceil(side * scale)), 1)
            rgb = np.array([COLOURS[c] for c in colour[j]]) if len(j) else np.empty((0, 3))
            for dx in range(s):
                for dy in range(s):
                    inside = (px + dx >= 0) & (px + dx < pw) & (py + dy >= 0) & (py + dy < ph)
                    img[py[inside] + dy, px[inside] + dx] = rgb[inside]
        _edges(img, result, z0, lo, hi, scale)
        for line in lines:
            done = 0.0
            for a, b in zip(line, line[1:]):
                far = math.hypot(b[0] - a[0], b[1] - a[1])
                for t in np.arange(0, far, 2 / scale):
                    if (done + t) % .5 < .3: _disc(img, int((a[0] + (b[0] - a[0]) * t / far - lo[0]) * scale), int((hi[1] - a[1] - (b[1] - a[1]) * t / far) * scale), 1, (1, 1, 1))
                done += far

        def at(p): return int((p[0] - lo[0]) * scale), int((hi[1] - p[1]) * scale)
        def here(z): return z is None or low <= z < high
        for num, g in enumerate(result.goals.values(), 1):
            if not here(g.point[2]): continue
            if not g.reached and g.near is not None:
                a, b = at(g.point), at(g.near)
                for t in np.linspace(0, 1, max(int(math.hypot(b[0] - a[0], b[1] - a[1]) / 9), 2)):
                    _disc(img, int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t), 2, (.75, .05, .05))
                _disc(img, *b, 6, (.75, .05, .05))
            _mark(img, *at(g.point), str(num), (.65, .95, .65) if g.reached else (1.0, .45, .40))
        if here(result.start[2]): _mark(img, *at(result.start), 'S', (1, 1, 1))
        bar = int(scale)
        if bar < pw - 20: img[ph - 14:ph - 10, 10:10 + bar] = (0, 0, 0)
        head = finding.caption([f'floor at about {round(z0, 1) + 0.0:.1f} m' if len(levels) > 1 else 'from above', 'the bar is 1 m'], pw, 13)
        panels.append(np.vstack([head[:, :pw], img]))
    row_h = max(p.shape[0] for p in panels)
    body = np.full((rows * (row_h + 12) + 12, sheet_w, 3), .5)
    for k, p in enumerate(panels):
        y, x = 12 + (k // columns) * (row_h + 12), 12 + (k % columns) * (pw + 12)
        body[y:y + p.shape[0], x:x + p.shape[1]] = p
    who = result.who
    words = [title] if title else []
    words += [f'walker {who["width"]:g} m wide, {who["height"]:g} m high, step {who["step"] * 100:g} cm, slope {who["slope"]:g} degrees']
    text_ = [finding.caption(words, sheet_w, 18)]
    for num, g in enumerate(result.goals.values(), 1):
        if g.reached: text = f'{num}  {g.name}: reached'
        elif g.why == 'start': text = f'{num}  {g.name}: NOT reached, there is nowhere to stand at the start'
        else: text = f'{num}  {g.name}: NOT reached: {g.why}' + (f' ({g.by})' if g.by else '') + (', close to the limit' if g.close else '') + f', {g.away:g} m short'
        text_.append(finding.caption([text], sheet_w, 16))
    text_.append(body)
    key = np.full((30 * math.ceil(len(KEY) / 4), sheet_w, 3), .12)
    for k, (c, text) in enumerate(KEY):
        y, x = 30 * (k // 4), (sheet_w // 4) * (k % 4)
        key[y + 7:y + 23, x + 8:x + 24] = COLOURS[c]
        word = finding.caption([text], sheet_w // 4 - 30, 14); key[y + 4:y + 4 + min(word.shape[0], 26), x + 28:x + 28 + word.shape[1]] = word[:26]
    text_.append(key)
    sheet = np.vstack(text_)
    path = os.path.abspath(path); os.makedirs(os.path.dirname(path), exist_ok=True)
    h, w = sheet.shape[:2]
    im = bpy.data.images.new('walk', w, h, alpha=True)
    rgba = np.ones((h, w, 4), np.float32); rgba[:, :, :3] = sheet[::-1]
    im.pixels.foreach_set(rgba.ravel()); im.filepath_raw = path; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)
    return path


def _edges(img, result, z0, lo, hi, scale):
    """The outlines of what stands on this floor, cut at knee height: walls and doors as dark lines."""
    T = result._level[0]
    for cut in (z0 + .6,):
        below = T[:, :, 2] < cut
        k = np.flatnonzero(below.any(1) & ~below.all(1))
        if not len(k): return
        P, b = T[k], below[k]
        lone = np.where(b.sum(1) == 1, np.argmax(b, 1), np.argmax(~b, 1))
        r = np.arange(len(k)); a = P[r, lone]
        ends = []
        for o in (1, 2):
            c = P[r, (lone + o) % 3]; t = (cut - a[:, 2]) / (c[:, 2] - a[:, 2])
            ends.append(a[:, :2] + (c[:, :2] - a[:, :2]) * t[:, None])
        u, v = ends
        steps = np.maximum((np.hypot(*(v - u).T) * scale).astype(int) + 2, 2)
        which, i = _spread(steps)
        q = u[which] + (v - u)[which] * (i / (steps[which] - 1))[:, None]
        px = ((q[:, 0] - lo[0]) * scale).astype(int); py = ((hi[1] - q[:, 1]) * scale).astype(int)
        for dx in (0, 1):
            for dy in (0, 1):
                ok = (px + dx >= 0) & (px + dx < img.shape[1]) & (py + dy >= 0) & (py + dy < img.shape[0])
                img[py[ok] + dy, px[ok] + dx] = COLOURS['solid']
