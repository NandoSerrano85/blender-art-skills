"""Can a person get there? Walkability of levels, stairs, doors and paths, measured on the meshes as they render.

    import walk
    r = walk.check(None, start=(1.5, -2, 0), goals={'kitchen': (2, 3, .3), 'bedroom': (2, 3, 2.9)}, person='adult')
    r.reached                    # {'kitchen': True, 'bedroom': False}
    r.goals['bedroom']           # .reached .close .why ('step') .by (the object in the way) .blocked (where) .near .away
    r.findings                   # a must fix for each goal not reached (finding.py); a note where it only just fails
    walk.picture(r, '/tmp/walk.png')

A place can be stood on when its floor is no steeper than `slope`, nothing is nearer to it than half of `width` between `step` and
`height` over it, and it is not inside something solid. Two places side by side connect when the floor rises no more than `step`, or
climbs no faster than `slope`. Places are 15 cm apart, and 5 cm where that decides the answer; the distance to every face is exact, so a
thin wall cannot slip between two places. objs: a list, a collection, what house.build returned, or None for all the scene renders;
children, instances and modifiers count. Nothing in the scene is changed. Lengths are world metres.

doors='open' leaves the door leaves out, as a game that opens its doors. A level may have LIMIT cells (about 210 by 210 m at the usual
cell); on one larger than AREA m2, why a goal is not reached is looked for only round the place that is blocked."""
import copy, heapq, math, os
import bpy, mathutils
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
LIFT = dict(headroom=dict(overhead=False), width=dict(width=NARROWEST), slope=dict(slope=50.0), step=dict(step=1.2))   # in this order: a step lifted also takes every low thing away, and climbs beside a ramp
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
LIMIT = 2_000_000                # cells of a level, about 210 by 210 m at 0.15 m: above it the memory passes 2 GB
TOGETHER = .5                    # m: the step taken when all limits are lifted at once; a window sill is higher, so no way leads through one
HANGS = 1.5                      # m: how far under a start or a goal its floor may be
AREA, AROUND = 2500.0, 6.0       # m2 a level may have and still be judged again whole; else this many metres round the blocked place


def person(kind='adult', **changes):
    """The measures of a walker: a preset of PEOPLE, changed by name. person('adult', width=.7)"""
    if isinstance(kind, dict): out = {**PEOPLE['adult'], **kind, **changes}
    elif isinstance(kind, str) and kind in PEOPLE: out = {**PEOPLE[kind], **changes}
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
    elif isinstance(objs, (bpy.types.Object, str)): objs = [objs]
    out = set()
    for o in objs:
        if isinstance(o, str):
            if o not in bpy.data.objects: raise ValueError(f'objs names {o!r}, and there is no such object')
            o = bpy.data.objects[o]
        if not isinstance(o, bpy.types.Object): raise ValueError(f'objs is a list of objects or their names, a collection, or what house.build returned; not {o!r}')
        out.add(o); out.update(o.children_recursive)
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
    p = co[tri] - co.mean(0); volume = np.zeros(len(bare))
    np.add.at(volume, label[f[:, 0]], np.einsum('ij,ij->i', p[:, 0], np.cross(p[:, 1], p[:, 2])))
    return np.where(torn[label[f[:, 0]]] | (volume[label[f[:, 0]]] < 0), -1, label[f[:, 0]])      # a room of inward faces is no solid


def _leaf(o):
    """The door leaf this object is or hangs on (house.py and the kit mark theirs), else None."""
    while o is not None:
        if o.get('house') == 'leaf' or o.get('kit layer') == 'doors': return o
        o = o.parent
    return None


SHAPES = ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META')


def _world(o):
    """Where an object stands, also one the viewport does not evaluate."""
    return (_world(o.parent) @ o.matrix_parent_inverse if o.parent else mathutils.Matrix()) @ o.matrix_basis


def _box(o):
    """(low, high) of what an object puts in the scene, roughly: its own box, or those of the collection it is an instance of."""
    if o.instance_type == 'COLLECTION' and o.instance_collection:
        M = _world(o); pts = [M @ _world(x) @ mathutils.Vector(c) for x in o.instance_collection.all_objects if x.type in SHAPES for c in x.bound_box]
    else: pts = [_world(o) @ mathutils.Vector(c) for c in o.bound_box] if o.type in SHAPES else []
    return (np.min(pts, 0), np.max(pts, 0)) if pts else None


def _unlooked(want, met, through, lo, hi):
    """[(names, what)] of the things within the level that the answer may be wrong about: they render and the viewport hides them, or a
    modifier is on for one and off for the other."""
    hidden, differing = [], []
    for o in sorted(want, key=lambda o: o.name):
        if o.hide_render or _through(o, through) or not (o.type in SHAPES or o.instance_type == 'COLLECTION'): continue
        gone = o not in met and not (o.instance_type in ('VERTS', 'FACES') and not o.show_instancer_for_render)
        differs = any(m.show_viewport != m.show_render for m in o.modifiers)
        if not (gone or differs): continue
        box = _box(o)
        if box is None or not (np.all(box[1] >= lo - 1) and np.all(box[0] <= hi + 1)): continue
        (hidden if gone else differing).append(o.name)
    return [(names, what) for names, what in ((hidden, 'render but are hidden in the viewport, and were not looked at'),
                                             (differing, 'have a modifier on in the viewport and off in the render, or the other way round; the viewport was looked at')) if names]


def triangles(objs=None, through=(), doors='as they stand', leaves=None, unlooked=None):
    """The level as the walker meets it. -> (T (n, 3, 3) in world metres, owner (n,) an index into names, shell (n,), floor (n,): may it be
    stood on, names). leaves: a dictionary to fill, {index into names: (the leaf's name, is it shut)}. unlooked: a list to fill with what
    the render shows and this did not see (_unlooked)."""
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); want, given = _chosen(objs)
    T, owner, shell, floor, names, meshes, shells, met = [], [], [], [], [], {}, 0, set()
    for inst in dg.object_instances:
        ob = inst.object
        if ob.type not in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META'): continue
        real = ob.original
        met.add(inst.parent.original if inst.is_instance else real)
        if inst.is_instance and not real.users_scene: met.add(real)          # a part that is only ever placed was looked at there
        if inst.is_instance:
            holder = inst.parent.original
            if holder not in want or holder.hide_render or _through(holder, through) or _through(real, through): continue
        elif real not in want or real.hide_render or not inst.show_self or _through(real, through): continue
        leaf = _leaf(real) or (_leaf(inst.parent.original) if inst.is_instance else None)
        if leaf is not None:
            if doors == 'open': continue
            if leaves is not None: leaves[len(names)] = (leaf.name, abs(math.remainder(leaf.rotation_euler.z - math.radians(leaf.get('kit turn', 0)), math.tau)) < .17)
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
    if unlooked is not None: unlooked += _unlooked(want, met, through, T[keep].min((0, 1)), T[keep].max((0, 1)))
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
        self.size = (float(hi[0] - lo[0]), float(hi[1] - lo[1]))
        if self.nx * self.ny > LIMIT: raise ValueError(f'the level is {self.size[0]:.0f} by {self.size[1]:.0f} m: too large at cells of {cell} m, the limit is {LIMIT} cells. ' + ('Give cell= larger (up to 0.3), or fewer objects' if self.size[0] * self.size[1] < LIMIT * .09 else 'Is the scene in centimetres? Lengths are metres.'))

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
            upright = np.abs(level[3][f, 2]) < NOT_FLOOR
            k = np.flatnonzero((d < radius - 1e-3) & ~(upright & (d < grid.fine * 1.5)))    # an upright face right beside gets no allowance: a sill is not jumped
            for _ in range(4):                     # the part in the way begins higher the farther off it is (CONE): look again from there
                k = k[zlo[f[k]] < h[k] + who['step'] + d[k] * CONE + TOL]          # a face wholly above that is as near as it was
                if not len(k): break
                was = d[k]
                d[k] = _reach(px[k], py[k], P[k], h[k] + who['step'] + d[k] * CONE + TOL, top[k])
                k = k[(d[k] != was) & (d[k] < radius - 1e-3)]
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
            size = np.hypot(*away.T); move = away / np.maximum(size, 1e-9)[:, None] * (radius - gap[k])[:, None]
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


def _seen(level, x, y, z, goal, step):
    """For places: may the goal be reached for from there, no wall between? The level line from the place to the goal, just over a step, is
    cut with the faces near it. Two faces crossed are a wall; one is the goal standing in the thing itself, unless that thing is a flat sheet."""
    T, owner = level[0], level[1]; out = np.ones(len(x), bool)
    if not len(x): return out
    h = np.maximum(z, z if goal[2] is None else goal[2]) + step + .05
    far = float(np.hypot(x - goal[0], y - goal[1]).max()) + .02
    near = np.flatnonzero((T[:, :, 0].min(1) <= goal[0] + far) & (T[:, :, 0].max(1) >= goal[0] - far) & (T[:, :, 1].min(1) <= goal[1] + far)
                          & (T[:, :, 1].max(1) >= goal[1] - far) & (T[:, :, 2].min(1) <= h.max()) & (T[:, :, 2].max(1) >= h.min()))
    if not len(near): return out
    flat = {}
    for o in np.unique(owner[near]):
        p = T[owner == o].reshape(-1, 3); flat[o] = len(p) < 3000 and np.linalg.svd(p - p.mean(0), compute_uv=False)[-1] / math.sqrt(len(p)) < .004
    sheet = np.array([flat[o] for o in owner[near]]) | (level[2][near] < 0)      # an open surface has no inside to stand in: one face of it is a wall
    A = T[near, 0]; e1, e2 = T[near, 1] - A, T[near, 2] - A
    for k in range(len(x)):
        o = np.array((x[k], y[k], h[k])); d = np.array((goal[0] - x[k], goal[1] - y[k], 0.0)); length = math.hypot(d[0], d[1])
        if length < 1e-6: continue
        d *= (length + .01) / length                                         # a hair past the goal: one that sits on the far face of a wall is behind it
        p = np.cross(d, e2); det = np.einsum('ij,ij->i', e1, p); ok = np.abs(det) > 1e-12; det = np.where(ok, det, 1.0)
        t_ = o - A; u = np.einsum('ij,ij->i', t_, p) / det; q = np.cross(t_, e1); v = (q @ d) / det; t = np.einsum('ij,ij->i', e2, q) / det
        hit = ok & (u >= -1e-7) & (v >= -1e-7) & (u + v <= 1 + 1e-7) & (t >= 0) & (t <= 1)
        if hit.any(): out[k] = not (len(np.unique(np.round(t[hit] * (length + .01), 3))) >= 2 or (sheet[hit] & ((1 - t[hit]) * (length + .01) > .011)).any())
    return out


def _floor_at(level, goal, radius):
    """Is there a floor at the goal's own height, within radius of it?"""
    T, normal = level[0], level[3]; x, y, z = goal
    i = np.flatnonzero((np.abs(normal[:, 2]) > NOT_FLOOR) & level[4] & (T[:, :, 2].min(1) <= z + .1) & (T[:, :, 2].max(1) >= z - .1))
    if not len(i): return False
    px, py = np.clip(x, T[i, :, 0].min(1), T[i, :, 0].max(1)), np.clip(y, T[i, :, 1].min(1), T[i, :, 1].max(1))
    at = T[i, 0, 2] - (normal[i, 0] * (px - T[i, 0, 0]) + normal[i, 1] * (py - T[i, 0, 1])) / normal[i, 2]
    return bool(((np.hypot(px - x, py - y) <= radius) & (np.abs(at - z) <= .1)).any())


def _floor_of(level, names, x, y, z):
    """The object whose floor is at this spot, or ''."""
    T, owner, normal = level[0], level[1], level[3]
    i = np.flatnonzero((np.abs(normal[:, 2]) > NOT_FLOOR) & (T[:, :, 0].min(1) <= x + .01) & (T[:, :, 0].max(1) >= x - .01) & (T[:, :, 1].min(1) <= y + .01) & (T[:, :, 1].max(1) >= y - .01))
    if not len(i): return ''
    at = T[i, 0, 2] - (normal[i, 0] * (x - T[i, 0, 0]) + normal[i, 1] * (y - T[i, 0, 1])) / normal[i, 2]
    at = np.clip(at, T[i, :, 2].min(1), T[i, :, 2].max(1)); off = np.abs(at - z); k = int(np.argmin(off))
    return names[owner[i[k]]] if off[k] < .06 else ''


def _enclosing(level, names, x, y, z):
    """The closed thing this spot is inside of, or ''."""
    T, owner, shell = level[0], level[1], level[2]
    i = np.flatnonzero((shell >= 0) & (T[:, :, 0].min(1) <= x) & (T[:, :, 0].max(1) >= x) & (T[:, :, 1].min(1) <= y) & (T[:, :, 1].max(1) >= y) & (T[:, :, 2].max(1) > z))
    if not len(i): return ''
    a, b, c = T[i, 0], T[i, 1], T[i, 2]
    d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1]); ok = np.abs(d) > 1e-12; d = np.where(ok, d, 1.0)
    u = ((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (y - a[:, 1])) / d; v = ((b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (x - a[:, 0]) * (b[:, 1] - a[:, 1])) / d
    i = i[ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2]) > z + 1e-4)]
    ids, count = np.unique(shell[i], return_counts=True); odd = ids[count % 2 == 1]
    return names[owner[i[shell[i] == odd[0]][0]]] if len(odd) else ''


class _Look:
    """The level judged for one walker: its places, and which of them hang together."""
    def __init__(self, grid, level, who, first, cells=None):
        self.grid, self.who, self.level = grid, who, level
        coarse = _stand(grid, level, who, cells, 1, first)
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

    def patched(self, level, cells, inside=None):
        """This look with the places of `cells` judged again against `level`, all of them finely; the rest stands as it was. inside: a
        mask of cells, outside which every place is forgotten."""
        grid, n = self.grid, self.nodes; cx, cy = n.ix // SUB, n.iy // SUB
        stay = ~cells[cy, cx]
        if inside is not None: stay &= inside[cy, cx]; cells = cells & inside
        fresh = _stand(grid, level, self.who, cells, SUB)
        out = copy.copy(self); out.level = level
        out.nodes = _Nodes(**{k: np.concatenate([getattr(n, k)[stay], getattr(fresh, k)]) for k in _Nodes.FIELDS})
        out.nodes.state[_ledges(grid, out.nodes, self.who)] = _Nodes.LEDGE
        out.x, out.y = out.nodes.x, out.nodes.y
        out.piece = _components(len(out.nodes), *_joins(grid, out.nodes, self.who))
        return out

    def about(self, goal, radius, any_state=False, step=None):
        """The places that count as being at the goal: within radius, on its floor, and with no wall between. Where a floor lies at the
        goal's own height only places within a step of it count: the foot of a stage is not the stage."""
        n = self.nodes; z = goal[2]
        i = np.flatnonzero((np.hypot(self.x - goal[0], self.y - goal[1]) <= radius) & ((n.state != _Nodes.SOLID) if not any_state else True))
        if z is not None:
            down, up = .5, self.who['step'] + .3
            i = i[(n.z[i] >= z - down) & (n.z[i] <= z + up)]
            if _floor_at(self.level, goal, radius): i = i[np.abs(n.z[i] - z) <= (self.who['step'] if step is None else step) + TOL]     # asked of the faces: a lifted look forgets places
        if not any_state: i = i[n.state[i] == _Nodes.FREE]
        return i[_seen(self.level, self.x[i], self.y[i], n.z[i], goal, self.who['step'])] if len(i) else i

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
    """One goal: .name, .point, .reached, .close (only just not), .why, .by (the object in the way), .blocked (the place on the
    way where it stops the walker, or None), .near (the nearest place reached), .away (m from it to the goal)."""
    def __init__(self, name, point): self.name, self.point, self.reached, self.close, self.why, self.by, self.near, self.away = name, point, False, False, '', '', None, None; self.blocked = self.window = self.aim = self.hangs = None; self.ajar = self.several = self.no_opening = False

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

    def lifted(self, limit, window=None):
        """The level judged with one limit out of the way ('step', 'slope', 'headroom', 'width'), nearly met ('close') or with its door
        leaves gone ('doors'), in the window (x0, x1, y0, y1 in cells; None: all of it) -> (look, the mask of what is reached)."""
        if (limit, window) not in self._lifted:
            if limit == 'doors': who = self.who
            else:
                if limit == 'close': changes = {k: self.who[k] * (1 + v) if k == 'slope' else self.who[k] + v for k, v in CLOSE.items()}
                elif limit in ('all', 'all high'): changes = {**{k: v for d in LIFT.values() for k, v in d.items()}, 'step': TOGETHER if limit == 'all' else LIFT['step']['step']}
                else: changes = LIFT[limit]
                who = {**self.who, **{k: (max(v, self.who[k]) if k in ('step', 'slope') else min(v, self.who.get(k, v))) for k, v in changes.items()}}
                level = self._without_doors() if limit.startswith('all') and self._leaves else self._level
            cells = None
            if window is not None:
                cells = np.zeros((self._grid.ny, self._grid.nx), bool); cells[window[2]:window[3], window[0]:window[1]] = True
            if limit == 'doors': look = self._look.patched(self._without_doors(), self._by_leaves(), cells)      # only what is by a leaf can differ
            else: look = _Look(self._grid, level, who, self._first if window is None and level is self._level else None, cells)
            got = None
            if self._got is not None:                              # from wherever the walker can already be, not only from the start
                touched = _at(self._look, self._got, look)
                if touched.any():
                    got = np.isin(look.piece, np.unique(look.piece[touched]))
                    look.keep(got); got = np.ones(len(look.nodes), bool)      # a large level judged five ways would not fit in memory
            self._lifted[limit, window] = look, got
        return self._lifted[limit, window]

    def _by_leaves(self):
        """The cells where a door leaf can matter to a walker."""
        grid, (T, owner) = self._grid, self._level[:2]
        cells = np.zeros((grid.ny, grid.nx), bool); grow = self.who['width'] / 2 + NUDGE + grid.cell
        for i in self._leaves:
            part = T[owner == i, :, :2]
            if not len(part): continue
            x0, y0 = np.maximum(((part.min((0, 1)) - grow - grid.at) // grid.cell).astype(int), 0)
            x1, y1 = ((part.max((0, 1)) + grow - grid.at) // grid.cell).astype(int) + 1
            cells[y0:y1, x0:x1] = True
        return cells

    def _without_doors(self):
        T, owner, shell, normal, floor = self._level
        keep = ~np.isin(owner, list(self._leaves))
        return T[keep], owner[keep], shell[keep], normal[keep], floor[keep]


def _at(a, mask, b):
    """The places of look b that are places of look a under the mask: the same spot, the same height."""
    wide = a.grid.nx * SUB; i = np.flatnonzero(mask)
    if not len(i) or not len(b.nodes): return np.zeros(len(b.nodes), bool)
    keys = a.nodes.iy[i].astype(np.int64) * wide + a.nodes.ix[i]; order = np.argsort(keys, kind='stable'); keys, z = keys[order], a.nodes.z[i][order]
    want = b.nodes.iy.astype(np.int64) * wide + b.nodes.ix
    first = np.searchsorted(keys, want, 'left'); n = np.searchsorted(keys, want, 'right') - first
    j, k = _spread(n); out = np.zeros(len(b.nodes), bool)
    out[j[np.abs(z[first[j] + k] - b.nodes.z[j]) < .005]] = True
    return out


def _stands(look, got, other):
    """For the places of `other`: (can the walker of `look` stand there, does it get there). A cell looked at once speaks for all of it."""
    n, m = look.nodes, other.nodes; wide = look.grid.nx * SUB
    out = []
    for mask in (n.state == _Nodes.FREE, got):
        i = np.flatnonzero(mask); keys = n.iy[i].astype(np.int64) * wide + n.ix[i]; order = np.argsort(keys, kind='stable'); keys, i = keys[order], i[order]
        found = np.zeros(len(m), bool)
        for ix, iy, plain in ((m.ix, m.iy, False), (m.ix // SUB * SUB + 1, m.iy // SUB * SUB + 1, True)):
            want = iy.astype(np.int64) * wide + ix
            first = np.searchsorted(keys, want, 'left'); count = np.searchsorted(keys, want, 'right') - first
            j, k = _spread(count); there = i[first[j] + k]
            ok = np.abs(n.z[there] - m.z[j]) < .1
            if plain: ok &= n.coarse[there]
            found[j[ok]] = True
        out.append(found)
    return out


def _route(grid, n, who, allow, sources, ends, cost):
    """The cheapest way through the places of allow from any of sources to one of ends, as a list of places; [] when there is none."""
    a, b = _joins(grid, n, who, allow)
    src, dst = np.r_[a, b], np.r_[b, a]; order = np.argsort(src, kind='stable'); src, dst = src[order], dst[order]
    first = np.searchsorted(src, np.arange(len(n) + 1))
    edge = sources[src] & ~sources[dst]                                           # out from what was reached
    best, came, queue = {}, {}, []
    for i, j in zip(src[edge].tolist(), dst[edge].tolist()):
        if cost[j] < best.get(j, math.inf): best[j], came[j] = float(cost[j]), i; queue.append((best[j], j))
    heapq.heapify(queue)
    while queue:
        so_far, i = heapq.heappop(queue)
        if so_far > best[i]: continue
        if ends[i]:
            way = [i]
            while way[-1] in came: way.append(came[way[-1]])
            return way[::-1]
        for j in dst[first[i]:first[i + 1]].tolist():
            if not sources[j] and so_far + cost[j] < best.get(j, math.inf): best[j], came[j] = so_far + float(cost[j]), i; heapq.heappush(queue, (best[j], j))
    return []


def _spot(n, i): return (round(float(n.x[i]), 3), round(float(n.y[i]), 3), round(float(n.z[i]), 3))


def _toward(n, goal):
    """A small price on every place for its distance to the goal: of ways that cost the same, the one a person would take."""
    return .02 * np.hypot(n.x - goal[0], n.y - goal[1])


def _blocked(strict, strict_got, open_, open_got, ends, goal):
    """The way that opens with the limit lifted, and where on it the walker is stopped as things are: -> (the places of the way, the
    stretch of it the walker cannot stand on, as places of `open_`)."""
    n = open_.nodes; standing, got = _stands(strict, strict_got, open_)
    way = _route(open_.grid, n, open_.who, n.state == _Nodes.FREE, got & open_got, ends, np.where(standing, 1.0, 3.0) + _toward(n, goal))
    shut = [k for k, j in enumerate(way) if not got[j]]
    if not shut: return way, way[-1:]
    stop = shut[0]
    while stop < len(way) and not standing[way[stop]]: stop += 1
    return way, way[shut[0]:stop] or way[shut[0]:shut[0] + 1]


def _window(look, got, goal, beside, pieces):
    """Where on a large level to ask why: a box of cells round the smaller of what is reached and what the goal is joined to, or round
    where the two come near each other. None: the whole level."""
    grid, n = look.grid, look.nodes
    if grid.size[0] * grid.size[1] <= AREA: return None
    cx, cy = n.ix // SUB, n.iy // SUB
    here = np.array([[(goal[i] - grid.at[i]) / grid.cell for i in (0, 1)]])
    small, big = (got, pieces) if got.sum() <= pieces.sum() else (pieces, got)

    def box(points, pad):
        pad /= grid.cell
        lo, hi = points.min(0) - pad, points.max(0) + pad + 1
        return (max(int(lo[0]), 0), min(int(hi[0]), grid.nx), max(int(lo[1]), 0), min(int(hi[1]), grid.ny))

    def fits(b): return (b[1] - b[0]) * (b[3] - b[2]) * grid.cell ** 2 <= AREA

    points = np.c_[cx[small], cy[small]]
    if len(points) and fits(box(points, AROUND)): return box(points, AROUND)
    there = np.zeros((grid.ny + 1, grid.nx + 1), np.int32); there[cy[big] + 1, cx[big] + 1] = 1
    there = there.cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32)                  # how many of the other side stand in any box
    i = np.flatnonzero(small)
    for reach in (1.0, 4.0, 12.0):
        r = int(reach / grid.cell)
        x0, x1 = np.maximum(cx[i] - r, 0), np.minimum(cx[i] + r + 1, grid.nx); y0, y1 = np.maximum(cy[i] - r, 0), np.minimum(cy[i] + r + 1, grid.ny)
        near = i[there[y1, x1] - there[y0, x1] - there[y1, x0] + there[y0, x0] > 0]
        if len(near):
            points = np.c_[cx[near], cy[near]]
            if fits(box(points, AROUND)): return box(points, AROUND)
            closest = points[int(np.argmin(np.hypot(*(points - here).T)))]
            return box(closest[None], math.sqrt(AREA) / 2)
    return box(here, math.sqrt(AREA) / 2)


def _point(p, what):
    if isinstance(p, str):
        if p not in bpy.data.objects: raise ValueError(f'{what} names {p!r}, and there is no such object')
        p = bpy.data.objects[p]
    if hasattr(p, 'matrix_world'): p = p.matrix_world.translation
    if not hasattr(p, '__len__') and not hasattr(p, '__iter__'): raise ValueError(f'{what} is a point (x, y) or (x, y, z) in metres, or an object; not {p!r}')
    p = tuple(None if v is None else float(v) for v in p)
    if len(p) == 2: p += (None,)
    if len(p) != 3 or None in p[:2] or not all(v is None or math.isfinite(v) for v in p): raise ValueError(f'{what} is a point (x, y) or (x, y, z) in metres, or an object; not {p}')
    return p


def _there(look, got, goal, radius):
    return got is not None and bool(got[look.about(goal, radius)].any())


def _ends(look, strict, pieces, goal, radius):
    """The places of `look` that count as the goal: beside it, or joined to it as things are."""
    out = _at(strict, pieces, look)
    out[look.about(goal, radius, step=strict.who['step'])] = True
    return out


def _nearest(look, got, p):
    i = np.flatnonzero(got)
    d = np.hypot(look.x[i] - p[0], look.y[i] - p[1]); d = np.hypot(d, look.nodes.z[i] - p[2]) if p[2] is not None else d
    k = int(np.argmin(d)); j = i[k]
    return (round(float(look.x[j]), 3), round(float(look.y[j]), 3), round(float(look.nodes.z[j]), 3)), round(float(d[k]), 2)


def _states(strict, other):
    """For the places of `other`: the place of `strict` on the same spot, or -1."""
    n, m = strict.nodes, other.nodes; wide = strict.grid.nx * SUB
    keys = n.iy.astype(np.int64) * wide + n.ix; order = np.argsort(keys, kind='stable'); keys = keys[order]
    out = np.full(len(m), -1)
    for ix, iy, plain in ((m.ix // SUB * SUB + 1, m.iy // SUB * SUB + 1, True), (m.ix, m.iy, False)):
        want = iy.astype(np.int64) * wide + ix
        first = np.searchsorted(keys, want, 'left'); count = np.searchsorted(keys, want, 'right') - first
        j, k = _spread(count); there = order[first[j] + k]
        ok = np.abs(n.z[there] - m.z[j]) < .1
        if plain: ok &= n.coarse[there]
        out[j[ok]] = there[ok]
    return out


def _first_fault(level, names, shut, strict, strict_got, open_, way):
    """(why, object, place, leaf) of the first thing on a way that more than one limit closes: -> None when the way is open. The place is
    the last one the walker gets to before it."""
    n = open_.nodes; who = strict.who; got = _stands(strict, strict_got, open_)[1]; same = _states(strict, open_)
    start = next((k for k, j in enumerate(way) if not got[j]), None)
    if not start: return None
    before = _spot(n, way[start - 1]); narrow, gone = '', 0.0
    tan = math.tan(math.radians(who['slope']))
    for i, j in zip(way[start - 1:], way[start:]):
        flat = math.hypot(n.x[j] - n.x[i], n.y[j] - n.y[i]); gone += flat
        if narrow and gone > who['width']: break
        if abs(n.z[j] - n.z[i]) > max(who['step'], flat * tan) + TOL: return 'step', _floor_of(open_.level, names, n.x[j], n.y[j], n.z[j]), before, None
        door = _door(level, shut, n, [j])
        if door is not None: return 'door', '', before, door[0]
        k = same[j]
        if k < 0: continue
        state, by = int(strict.nodes.state[k]), int(strict.nodes.by[k])
        if state == _Nodes.STEEP: return 'slope', _floor_of(open_.level, names, n.x[j], n.y[j], n.z[j]), before, None
        if state == _Nodes.LOW: return 'headroom', names[by] if by >= 0 else '', before, None
        if state == _Nodes.NARROW and not narrow: narrow, gone = names[by] if by >= 0 else ' ', 0.0     # the margin before a step is narrow too
    return ('width', narrow.strip(), before, None) if narrow else None


def _blocking(look, got, ends, names, goal):
    """(why, object, place) when no one limit opens the way: the way to the goal that brushes least against things, and the thing that
    stands in the most of it. Round the walls if a way leads through what is merely near, else through them. ('gap', '', None) when there is
    no way."""
    n = look.nodes; half = look.who['width'] / 2
    refused = n.state != _Nodes.FREE
    cost = 1 + np.where(refused, 20 + 80 * ((half - n.gap) / half) ** 2, 0) + _toward(n, goal)      # the middle of a way costs less than its sides
    for through_, allow in enumerate((n.state != _Nodes.SOLID, np.ones(len(n), bool))):
        way = _route(look.grid, n, look.who, allow, got, ends & allow, cost)
        if not way: continue
        shut = [j for j in way if refused[j] and n.by[j] >= 0]
        if not shut:
            solid = [j for j in way if n.state[j] == _Nodes.SOLID]
            if solid:
                j = solid[len(solid) // 2]
                return 'width', _enclosing(look.level, names, n.x[j], n.y[j], n.z[j]), _spot(n, j), True
            continue
        most = int(np.bincount(n.by[shut], weights=(half - n.gap[shut]) ** 2 + 1e-6).argmax())     # the thing that stands deepest in the way, not a jamb brushed
        j = min((j for j in shut if n.by[j] == most), key=lambda j: n.gap[j])
        return {_Nodes.STEEP: 'slope', _Nodes.SOLID: 'width', _Nodes.NARROW: 'width', _Nodes.LOW: 'headroom', _Nodes.LEDGE: 'gap'}[int(n.state[j])], names[most], _spot(n, j), bool(through_)
    return 'gap', '', None, False


def _stopper(strict, open_, stretch, names, limit):
    """The object that stands deepest in the way along the stretch where the walker is stopped: '' for a limit that no object is behind."""
    if limit not in ('width', 'headroom', 'step') or not stretch: return ''          # step: a sill stepped over with no rise of the floor
    n, m = strict.nodes, open_.nodes; wide = strict.grid.nx * SUB; half = strict.who['width'] / 2
    want = _Nodes.LOW if limit == 'headroom' else _Nodes.NARROW
    i = np.flatnonzero((n.state == want) & (n.by >= 0)); keys = n.iy[i].astype(np.int64) * wide + n.ix[i]; order = np.argsort(keys, kind='stable'); keys, i = keys[order], i[order]
    weight = np.zeros(len(names))
    for k in stretch:
        for ix, iy in ((m.ix[k], m.iy[k]), (m.ix[k] // SUB * SUB + 1, m.iy[k] // SUB * SUB + 1)):
            key = int(iy) * wide + int(ix)
            there = [j for j in i[np.searchsorted(keys, key, 'left'):np.searchsorted(keys, key, 'right')] if abs(n.z[j] - m.z[k]) < .1]
            for j in there: weight[n.by[j]] += (half - n.gap[j]) ** 2 + 1e-6
            if there: break
    return names[int(weight.argmax())] if weight.any() else ''


def check(objs=None, start=(0, 0, 0), goals=(), person='adult', cell=CELL, through=(), radius=.4, quiet=False, doors='as they stand'):
    """Walk from start toward each goal. start, goals: (x, y, z) with z at about floor level ((x, y) takes any floor), or an object.
    goals: a list, or {name: point}. person: a preset of PEOPLE or a dictionary (see person()). through: names or objects walked through
    (tall grass). radius: how near a goal a walker must stand. doors: 'as they stand', or 'open' to leave the door leaves out.
    -> Result, with .findings (finding.py)."""
    who = _measures(person)
    if isinstance(through, (str, bpy.types.Object)): through = (through,)
    if goals is None: raise ValueError('no goal: where should the walker get to?')
    if isinstance(goals, (str, bpy.types.Object)): goals = [goals]
    bpy.context.view_layer.update()                              # a start or goal given as an object is read where it is now
    if doors not in ('as they stand', 'open'): raise ValueError(f"doors={doors!r}: 'as they stand' or 'open'")
    if not isinstance(goals, dict):
        goals = list(goals)
        if goals and isinstance(goals[0], (int, float)): goals = [goals]
        goals = {g if isinstance(g, str) else getattr(g, 'name', f'goal {i + 1}'): g for i, g in enumerate(goals)}
    if not goals: raise ValueError('no goal: where should the walker get to?')
    if not .03 <= cell <= .3: raise ValueError(f'cell={cell}: between 0.03 and 0.3 m; a walker strides over 0.1 m')
    start = _point(start, 'start'); goals = {name: Goal(name, _point(p, f'goal {name!r}')) for name, p in goals.items()}
    leaves, unlooked = {}, []
    T, owner, shell, floor, names = triangles(objs, through, doors, leaves, unlooked)
    normal = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); normal /= np.linalg.norm(normal, axis=1)[:, None]
    grid = _Grid(T, cell)
    if grid.size[0] * grid.size[1] > AREA and not quiet:
        print(f'walk: a level of {grid.size[0]:.0f} by {grid.size[1]:.0f} m, {grid.nx * grid.ny} cells of the limit of {LIMIT} (about 210 by 210 m at 0.15 m)', flush=True)
    level = (T, owner, shell, normal, floor); first = _columns(grid, T, normal, floor, None, 1)
    look = _Look(grid, level, who, first); got = look.reached(start)
    result = Result(goals=goals, who=who, start=start, names=names, findings=[], _look=look, _got=got, _grid=grid, _level=level, _first=first, _lifted={}, _leaves=leaves)
    for which, what in unlooked:
        some = ', '.join(which[:6]) + (f' and {len(which) - 6} more' if len(which) > 6 else '')
        if len(which) == 1: what = what.replace('render but are', 'renders but is').replace('were not', 'was not').replace('have a', 'has a')
        result.findings.append(must(f'{len(which)} {"thing" if len(which) == 1 else "things"} within the level {what}: {some}. The answer may be wrong', 'Set viewport and render alike, then check again', object=which[0], check='walk.check'))
    if got is None:
        n = look.nodes; i = np.flatnonzero(np.hypot(look.x - start[0], look.y - start[1]) <= .2)
        if start[2] is not None: i = i[(n.z[i] <= start[2] + who['step'] + .05) & (n.z[i] >= start[2] - HANGS)]
        if not len(i): said = f'the start {_said(start)} is in the air or off the level: no floor within 1.5 m under it'
        else:
            j = i[int(np.lexsort((np.hypot(look.x[i] - start[0], look.y[i] - start[1]), -np.round(n.z[i], 2)))[0])]
            what = {_Nodes.SOLID: 'inside something solid', _Nodes.STEEP: 'on a slope too steep to stand on', _Nodes.LOW: 'under something too low'}.get(int(n.state[j]), 'too close to something')
            round_ = _enclosing(level, names, n.x[j], n.y[j], n.z[j]) if n.state[j] == _Nodes.SOLID else ''
            said = f'the start {_said(start)} is {what}' + (f' ({round_ or names[n.by[j]]})' if round_ or n.by[j] >= 0 else '')
            if round_: said += f'. If {round_} is a sky, fog or water volume, pass through=[{round_!r}]'
        result.findings.append(must(said, 'Start on open floor', check='walk.check'))
        for g in goals.values(): g.why = 'start'
    wanted = []
    for g in goals.values():
        if got is None: break
        n = look.nodes; aim = g.point
        if aim[2] is not None:                                   # a goal held over its floor is meant for that floor, as a start is
            i = np.flatnonzero((np.hypot(look.x - aim[0], look.y - aim[1]) <= radius) & (n.state != _Nodes.SOLID) & (n.z <= aim[2] + who['step'] + .3))
            if len(i) and n.z[i].max() < aim[2] - .5:
                under = float(n.z[i].max())
                if under >= aim[2] - HANGS: aim = (aim[0], aim[1], under)
                else:
                    g.why = 'air'; g.hangs = round(aim[2] - under, 2); g.near, g.away = _nearest(look, got, aim); _say(result, g); continue
        g.aim = aim
        if _there(look, got, aim, radius): g.reached = True; continue
        g.near, g.away = _nearest(look, got, g.point)
        beside = np.zeros(len(n), bool); beside[look.about(aim, radius, any_state=True)] = True
        if not beside.any():                                     # no floor there at all: lifting a limit cannot make one
            g.why = 'gap'; _say(result, g); continue
        pieces = np.isin(look.piece, np.unique(look.piece[beside & (n.state == _Nodes.FREE)])) & (n.state == _Nodes.FREE) & ~got
        if not pieces.any(): pieces = beside
        g.window = _window(look, got, aim, beside, pieces)
        wanted.append((g, beside, pieces))
    _share(grid, [g for g, _, _ in wanted])
    for g, beside, pieces in wanted:
        n = look.nodes; aim = g.aim
        for limit in (['doors'] if leaves else []) + list(LIFT):
            open_, open_got = result.lifted(limit, g.window)
            if open_got is None: continue
            ends = _ends(open_, look, pieces, aim, radius) & open_got
            if not ends.any(): continue
            way, stretch = _blocked(look, got, open_, open_got, ends, aim)
            m = open_.nodes
            rise = [(i, k) for i, k in zip(way, way[1:]) if abs(m.z[k] - m.z[i]) > who['step'] + TOL] if limit == 'step' else []
            if rise or stretch: g.blocked = _spot(m, rise[0][0] if rise else stretch[len(stretch) // 2])
            if limit != 'doors':
                g.why = limit
                if limit == 'step' and rise: g.by = _floor_of(level, names, m.x[rise[0][1]], m.y[rise[0][1]], m.z[rise[0][1]])
                elif limit == 'slope' and stretch: j = stretch[len(stretch) // 2]; g.by = _floor_of(level, names, m.x[j], m.y[j], m.z[j])
                else: g.by = _stopper(look, open_, stretch, names, limit)
                break
            door = _door(level, set(leaves), m, way)
            if door is not None: g.why, (g.by, closed), g.blocked = 'door', leaves[door[0]], door[1]; g.ajar = not closed; break
        else:
            def together(limit):                                     # more than one limit closes the way: walk it, and name the first thing on it
                open_, open_got = result.lifted(limit, g.window)
                ends = None if open_got is None else _ends(open_, look, pieces, aim, radius) & open_got
                if ends is None or not ends.any(): return False
                fault = _first_fault(level, names, set(leaves), look, got, open_, _blocked(look, got, open_, open_got, ends, aim)[0])
                if fault is None: return False
                g.why, g.by, g.blocked, leaf = fault; g.several, g.no_opening = True, False
                if leaf is not None: g.by, closed = leaves[leaf]; g.ajar = not closed
                return True

            if not together('all'):
                part, part_got = look, got
                if g.window is not None:
                    x0, x1, y0, y1 = g.window
                    inside = (n.ix // SUB >= x0) & (n.ix // SUB < x1) & (n.iy // SUB >= y0) & (n.iy // SUB < y1)
                    part = copy.copy(look); part.keep(inside); part_got = got[inside]
                g.why, g.by, g.blocked, g.no_opening = _blocking(part, part_got, _ends(part, look, pieces, aim, radius), names, aim)
                for i, (leaf, closed) in leaves.items():
                    if g.by in (leaf, names[i]): g.why, g.by, g.ajar = 'door', leaf, not closed; break
                if g.why == 'gap': together('all high')              # a higher step, only now: at first it would lead through a window
        if g.why != 'door' and not g.several:                                        # a shut door is never only just shut
            eased, eased_got = result.lifted('close', g.window)
            g.close = eased_got is not None and bool(eased_got[_ends(eased, look, pieces, aim, radius)].any())
        _say(result, g)
    if not quiet:
        print('walk:', ', '.join(f'{g.name} reached' if g.reached else f'{g.name} NOT reached ({g.why})' for g in goals.values()))
        for f in finding.first(result.findings): print(f'  {f.severity:10} {f}')
    return result


def _door(level, shut, n, way):
    """(the owner, the place) of the first shut leaf the way goes through: where a step of it passes the middle plane of the leaf."""
    T, owner = level[0], level[1]
    boxes = {i: (T[owner == i].min((0, 1)), T[owner == i].max((0, 1))) for i in shut}
    for k in way:
        p = np.array([n.x[k], n.y[k], n.z[k]])
        for i, (lo, hi) in boxes.items():
            if np.all(p[:2] >= lo[:2] - .08) and np.all(p[:2] <= hi[:2] + .08) and lo[2] - .5 < p[2] < hi[2]: return i, _spot(n, k)
    return None


def _share(grid, goals):
    """Goals asking round places that lie together are answered in one window: each judged place is judged once."""
    def area(w): return (w[1] - w[0]) * (w[3] - w[2])
    done = []                                                    # (window, the goals that use it)
    for g in goals:
        if g.window is None: continue
        w, users = g.window, [g]
        for other in list(done):
            o = other[0]; both = (min(w[0], o[0]), max(w[1], o[1]), min(w[2], o[2]), max(w[3], o[3]))
            if area(both) <= area(w) + area(o) and area(both) * grid.cell ** 2 <= 2 * AREA: done.remove(other); w, users = both, users + other[1]
        done.append((w, users))
    for w, users in done:
        for g in users: g.window = w


def _say(result, g):
    who = result.who
    words = {'step': f'a step higher than {who["step"] * 100:g} cm', 'slope': f'a slope steeper than {who["slope"]:g} degrees', 'headroom': f'less than {who["height"]:g} m of headroom',
             'width': f'no room for a body {who["width"]:g} m wide', 'gap': 'no way found, and the reason is not certain', 'door': f'door half open ({g.by})' if g.ajar else f'shut door ({g.by})',
             'air': f'it hangs {g.hangs} m over the floor'}[g.why]
    if g.no_opening and g.why == 'width': words = 'no opening to go through'
    if g.several: words = f'more than one thing is in the way; the first is {words}'
    said = (f'{g.name} {_said(g.point)} is not reached: {words}' + (f' at {g.by}' if g.by and g.why != 'door' else '') + (f'; the way is blocked at {_said(g.blocked)}' if g.blocked else '')
            + f'; the nearest place reached is {_said(g.near)}, {g.away:g} m short')
    if g.close: result.findings.append(note(f'{said}. It is close to the limit', 'Widen or ease it if it should be sure', object=g.by, check='walk.check'))
    else: result.findings.append(must(said, 'Make an opening' if g.no_opening and g.why == 'width' else {'step': 'Lower the step or add one between', 'slope': 'Make the ramp longer', 'headroom': 'Raise it', 'width': 'Widen the way', 'gap': 'Look at the picture: join the floors if they are apart', 'air': 'Put the goal on the floor',
                                   'door': "Open it further, or pass doors='open'" if g.ajar else "Open it, or pass doors='open'"}[g.why], object=g.by, check='walk.check'))


def _said(p): return '(' + ', '.join('any' if v is None else f'{v:.2f}' for v in p) + ')'


# ------------------------------------------------------------------ the picture
COLOURS = {'reached': (.30, .72, .35), 'step': (.92, .38, .14), 'slope': (.62, .30, .75), 'headroom': (.20, .50, .90), 'width': (.96, .76, .10),
           'door': (.55, .33, .16), 'cut off': (.55, .55, .58), 'margin': (.72, .72, .70), 'solid': (.20, .20, .22), 'nothing': (.93, .92, .89)}
KEY = (('reached', 'reached'), ('step', 'past a step too high'), ('slope', 'too steep, or past it'), ('headroom', 'under or past too low'),
       ('width', 'past too narrow a way'),
       ('door', 'past a shut door'), ('cut off', 'cut off otherwise'), ('margin', 'no room to stand: beside a thing'), ('solid', 'a thing'))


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


def _line(num, g):
    """What the head of the picture says of a goal."""
    if g.reached: return f'{num}  {g.name}: reached'
    if g.why == 'start': return f'{num}  {g.name}: NOT reached, there is nowhere to stand at the start'
    why = ('door half open' if g.ajar else 'shut door') if g.why == 'door' else 'goal in the air' if g.why == 'air' else 'no opening' if g.no_opening and g.why == 'width' else g.why
    return f'{num}  {g.name}: NOT reached: ' + ('first of several: ' if g.several else '') + why + (f' ({g.by})' if g.by else '') + (', close to the limit' if g.close else '') + f', {g.away:g} m short'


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
    limits = (['doors'] if result._leaves else []) + list(LIFT)
    if grid.size[0] * grid.size[1] <= AREA: asked = [(limit, None) for limit in limits]
    else: asked = [key for key in list(result._lifted) if key[0] in limits]          # a large level: what check() judged, and no more
    if wanting.any() and got.any():                              # ground that would be reached, were one limit out of the way
        for limit, window in sorted(asked, key=lambda k: limits.index(k[0])):
            open_, open_got = result.lifted(limit, window)
            if open_got is None: continue
            seen = np.zeros((grid.ny * SUB, grid.nx * SUB), bool); zz = np.full(seen.shape, -1e9)
            for coarse in (True, False):
                i = np.flatnonzero(open_got & (open_.nodes.coarse == coarse))
                for dx in ((-1, 0, 1) if coarse else (0,)):
                    for dy in ((-1, 0, 1) if coarse else (0,)): seen[open_.nodes.iy[i] + dy, open_.nodes.ix[i] + dx] = True; zz[open_.nodes.iy[i] + dy, open_.nodes.ix[i] + dx] = open_.nodes.z[i]
            hit = wanting & (colour == 'cut off') & seen[n.iy, n.ix] & (np.abs(zz[n.iy, n.ix] - n.z) < .3)
            colour[hit] = 'door' if limit == 'doors' else limit
    for g in result.goals.values():                              # the ground round a goal that no one limit opens takes the colour of what stops it
        if g.reached or g.why not in ('step', 'slope', 'headroom', 'width', 'door'): continue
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
            mine = here(g.point[2])
            stopped = g.blocked is not None and not g.reached and here(g.blocked[2])     # the cross is on the floor where the walker stands
            if not g.reached and g.near is not None and (stopped or (mine and g.blocked is None)):
                a, b = at(g.point), at(g.blocked or g.near)                      # a line to where the way is blocked, and a cross there
                for t in np.linspace(0, 1, max(int(math.hypot(b[0] - a[0], b[1] - a[1]) / 9), 2)) if mine else ():     # no line to another floor
                    _disc(img, int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t), 2, (.75, .05, .05))
                if g.blocked:
                    for d in range(-11, 12):
                        for side in (1, -1): _disc(img, b[0] + d, b[1] + d * side, 4, (1, 1, 1))
                    for d in range(-10, 11):
                        for side in (1, -1): _disc(img, b[0] + d, b[1] + d * side, 2, (.85, 0, 0))
                else: _disc(img, *b, 6, (.75, .05, .05))
                if not mine: _mark(img, b[0] + 22, b[1] - 18, str(num), (1.0, .45, .40))         # its number goes with it to another floor
            if mine: _mark(img, *at(g.point), str(num), (.65, .95, .65) if g.reached else (1.0, .45, .40))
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
        text = _line(num, g)
        text_.append(finding.caption([text], sheet_w, 16))
    text_.append(body)
    key = np.full((30 * math.ceil(len(KEY) / 4), sheet_w, 3), .12)
    for k, (c, text) in enumerate(KEY):
        y, x = 30 * (k // 4), (sheet_w // 4) * (k % 4)
        key[y + 7:y + 23, x + 8:x + 24] = COLOURS[c]
        word = finding.caption([text], sheet_w // 4 - 30, 14); key[y + 4:y + 4 + min(word.shape[0], 26), x + 28:x + 28 + word.shape[1]] = word[:26]
    text_.append(key)
    sheet = np.vstack(text_)
    if not str(path).lower().endswith('.png'): raise ValueError(f'the picture is a PNG: give a path that ends in .png, not {path}')
    path = os.path.abspath(bpy.path.abspath(str(path))); os.makedirs(os.path.dirname(path), exist_ok=True)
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
