"""What is wrong with a building that a render hides, measured on the finished meshes.

    import house_check as hc
    hc.check()                      # every check below, on every part house.build left in the scene; findings with a severity (finding.py)
    hc.scale(objs); hc.walls(objs); hc.sits(objs); hc.inside(objs); hc.openings(objs); hc.texture(objs); hc.stairs(objs); hc.joins(objs)

A part is a mesh with obj['house'] set to its kind: 'walls', 'frame', 'leaf', 'floor', 'ceiling', 'roof', 'stair' and the others house.py
makes. A model of your own is checked the same way once its parts are marked so. Lengths are read in world metres. No check changes the scene.
Run as a program: blender -b house.blend -P house_check.py -- --json out.json"""
import json, math, os, sys
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'house_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import finding
from finding import must, should, note

PERSON = 1.7
WAYS = [Vector(w).normalized() for w in ((.5411, .6127, .5763), (-.7063, .3181, .6322), (.2273, -.8389, -.4947))]     # three rays that run along no wall, floor or roof; two of them must agree


def _parts(objs=None, *kinds):
    if objs is None: objs = bpy.context.scene.objects
    elif isinstance(objs, dict): objs = [o for v in objs.values() for o in v]
    bpy.context.view_layer.update()
    return [o for o in objs if o.type == 'MESH' and o.get('house') and (not kinds or o['house'] in kinds)]


def _mesh(o):
    """The mesh as it renders: with the modifiers (a Solidify that was not applied is thickness all the same)."""
    return o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data if o.modifiers else o.data


def _world(o):
    me = _mesh(o); co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); M = np.array(o.matrix_world)
    return co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


def _solid(o):
    """(points, faces) with points in one place made one: an imported file splits them at every seam, and the house is no less solid for that."""
    co = _world(o); seen = {}; back = []; pts = []
    for p in co:
        key = tuple(np.round(p, 4))
        if key not in seen: seen[key] = len(pts); pts.append(p)
        back.append(seen[key])
    return np.array(pts), [[back[i] for i in f.vertices] for f in _mesh(o).polygons]


def _bvh(o, at):
    """A tree for rays, of Blender's own triangles: BVHTree cuts a face that turns in on itself (the end of a gutter) wrongly."""
    co = _world(o) - at; me = _mesh(o); me.calc_loop_triangles()
    return BVHTree.FromPolygons([Vector(p) for p in co], [list(t.vertices) for t in me.loop_triangles], all_triangles=True)


def _along(co):
    """The level direction in which a thing is widest: the way a frame or a door runs in its wall."""
    xy = co[:, :2] - co[:, :2].mean(0); _, vec = np.linalg.eigh(xy.T @ xy); return vec[:, -1]


def scale(objs=None):
    """A person of 1.7 m against the house: doors they can walk through, and rooms they can stand in."""
    out = []
    for o in _parts(objs, 'leaf'):
        co = _world(o); a = co[:, :2] @ _along(co); w, h = float(np.ptp(a)), float(np.ptp(co[:, 2]))
        if h < PERSON + .1 or w < .6:
            out.append(must(f'the door is {w:.2f} by {h:.2f} m and a person of 1.7 m does not get through', 'a leaf of about 0.8 by 2.0 m', object=o.name, check='house_check.scale'))
        elif h < 1.95 or w < .7: out.append(should(f'the door is {w:.2f} by {h:.2f} m: tight for a person of 1.7 m', 'a leaf of about 0.8 by 2.0 m', object=o.name, check='house_check.scale'))
        elif h > 2.5 or w > 1.25: out.append(should(f'the door is {w:.2f} by {h:.2f} m, made for a giant', 'one leaf is about 0.8 by 2.0 m', object=o.name, check='house_check.scale'))
    floors = []
    for o in _parts(objs, 'floor', 'ceiling'):
        co = _world(o); floors.append((float(co[:, 2].min()), float(co[:, 2].max()), co[:, :2].min(0), co[:, :2].max(0), o))
    floors.sort(key=lambda f: f[0])
    for i, low in enumerate(floors):                                  # the next one above it that lies over it: a house beside it is not that
        high = next((h for h in floors[i + 1:] if h[4].parent == low[4].parent and not (np.any(low[3] <= h[2]) or np.any(h[3] <= low[2]))), None)
        if high is None: continue
        clear = high[0] - low[1]
        if clear < 2.1: out.append(must(f'{clear:.2f} m between floor and ceiling above {low[4].name}: a person cannot stand well', 'rooms are 2.3 m and more', object=low[4].name, check='house_check.scale'))
        elif clear > 4.5: out.append(should(f'{clear:.2f} m between floor and ceiling above {low[4].name}', 'a house room is 2.3 to 3 m', object=low[4].name, check='house_check.scale'))
    return out


def walls(objs=None, least=.08):
    """Walls without thickness: open sheets, and stone thinner than `least` metres."""
    out = []
    for o in _parts(objs, 'walls'):
        co, F = _solid(o); edges = {}
        for f in F:
            for i, j in zip(f, f[1:] + f[:1]): edges[frozenset((i, j))] = edges.get(frozenset((i, j)), 0) + 1
        bare = sum(1 for n in edges.values() if n == 1)
        me = _mesh(o); me.calc_loop_triangles(); T = _world(o)[np.array([t.vertices[:] for t in me.loop_triangles])] - co.mean(0)
        volume = float(np.einsum('ij,ij->i', T[:, 0], np.cross(T[:, 1], T[:, 2])).sum()) * np.linalg.det(np.array(o.matrix_world)[:3, :3])
        if not bare and volume < 0: out.append(must(f'{o.name} is turned inside out: its faces look into the stone', 'recalculate the normals outward', object=o.name, check='house_check.walls'))
        if bare: out.append(must(f'{bare} edges of the walls have a face on one side only: a sheet with no thickness', 'build walls as closed solids', object=o.name, check='house_check.walls'))
        middle = co.mean(0); co = co - middle; tree = _bvh(o, middle); thin = []     # near zero: far from it the rays lose their millimetres
        for f in F:
            p = co[f]; c = Vector(p.mean(0)); n = Vector(np.cross(p, np.roll(p, -1, 0)).sum(0))
            if n.length < 1e-9: continue
            n.normalize()
            if abs(n.z) > .2: continue                               # a slope under a roof or a sill measures the slant, not the wall
            hit = tree.ray_cast(c - n * 1e-5, -n)
            if hit[0] is not None and hit[3] + 1e-5 < least - 1e-3 and abs(hit[1].dot(n)) > .9: thin.append(hit[3] + 1e-5)     # out through the back of the wall, not past a sloping head
        if thin: out.append(must(f'a wall is {min(thin) * 100:.1f} cm thick in places', f'no wall of a house is under {least * 100:.0f} cm', object=o.name, check='house_check.walls'))
    return out


def _touches(o, trees, middle, gap):
    """Does a corner of o lie within `gap` of one of the trees, or does a face of it cross one?"""
    if any(tr.find_nearest(Vector(p), gap)[0] is not None for p in _world(o) - middle for tr in trees): return True
    mine = _bvh(o, middle)
    return any(mine.overlap(tr) for tr in trees)


def _chain(root, parts, middle):
    """Each thing on the next: plinth and walls on the ground and on each other, chimney on roof, porch on wall, steps at a door, gutter on
    fascia, downpipe at gutter."""
    out = []; kinds = {}
    for o in parts: kinds.setdefault(o['house'], []).append(o)
    say = lambda o, what, fix: out.append(should(f'{o.name} {what}', fix, object=o.name, check='house_check.sits'))
    trees = lambda *k: [_bvh(o, middle) for n in k for o in kinds.get(n, [])]
    def must_touch(kind, on, gap, what, fix, pick=lambda o: True):
        under = trees(*on)
        for o in kinds.get(kind, []):
            if pick(o) and under and not _touches(o, under, middle, gap): say(o, what, fix)
    foot = kinds.get('plinth') or kinds.get('floor')
    if root is not None and root.get('house') == 'root' and foot:
        up = min(float(_world(o)[:, 2].min()) for o in foot) - root.matrix_world.translation.z
        if up > .05 * root.matrix_world.to_scale().z: say(foot[0], f'stands {up:.2f} m over the ground of its house', 'set it down')
    must_touch('walls', ('plinth', 'floor'), .04, 'does not stand on its plinth or floor', 'set it down on them')
    word = lambda o: o.name.split('.')[0].rsplit(' ', 1)[-1]
    chimney = kinds.get('chimney', []); stacks = [o for o in chimney if word(o) not in ('cap', 'pot')]
    roof = trees('roof')
    for o in stacks:
        if roof and not _touches(o, roof, middle, .04): say(o, 'does not stand on the roof', 'set the foot of the stack on the roof')
    for o in chimney:
        if o not in stacks and not _touches(o, [_bvh(q, middle) for q in chimney if q is not o] or roof, middle, .04): say(o, 'hangs in the air', 'set it on the stack')
    porch = kinds.get('porch', [])
    must_touch('porch', ('walls',), .06, 'stands off its wall', 'move it against the wall', lambda o: 'bracket' in o.name)
    for o in porch:
        if 'bracket' not in o.name and not _touches(o, [_bvh(q, middle) for q in porch if q is not o] + trees('walls'), middle, .06): say(o, 'hangs in the air', 'set it on its brackets')
    must_touch('gutter', ('fascia', 'roof'), .04, 'hangs off the eaves', 'fix it to the fascia')
    must_touch('downpipe', ('gutter',), .06, 'takes no water from a gutter', 'carry it up to the gutter')
    doors = [_world(o) for o in kinds.get('leaf', [])]
    for o in kinds.get('stair', []):
        co = _world(o); lo, hi = co.min(0), co.max(0)
        def at_door(d):
            c = (d.min(0) + d.max(0)) / 2; gaps = np.maximum(0, np.maximum(lo[:2] - d.max(0)[:2], d.min(0)[:2] - hi[:2]))
            return np.linalg.norm(gaps) < .35 and (lo[0] - .05 < c[0] < hi[0] + .05 or lo[1] - .05 < c[1] < hi[1] + .05)
        if doors and not any(at_door(d) for d in doors): say(o, 'leads to no door', 'set the steps before a door')
    return out


def sits(objs=None, gap=.08):
    """What floats: a roof that is not on the walls, a door that stands free of its wall, steps over the ground, tiles flatter than they may lie."""
    out = []; houses = {}
    for o in _parts(objs): houses.setdefault(o.parent, []).append(o)
    for root, parts in houses.items():
        walls_ = [o for o in parts if o['house'] == 'walls']
        if not walls_:
            if root is not None and root.get('house') == 'root': out.append(should(f'{root.name} has no walls', 'build them again', object=root.name, check='house_check.sits'))
            continue
        middle = np.mean([_world(o).mean(0) for o in walls_], axis=0)
        trees = [_bvh(o, middle) for o in parts if o['house'] not in ('walls', 'glass', 'curtain', 'handle', 'leaf')]      # a wall's own face is not what lies on it
        stone = [_bvh(o, middle) for o in walls_]; bare = total = 0.0
        for o in walls_:                                              # every face of a wall that looks up has something lying on it
            co = _world(o) - middle; me = _mesh(o); me.calc_loop_triangles()
            for t in me.loop_triangles:
                a, b, c = (Vector(co[i]) for i in t.vertices); n = (b - a).cross(c - a); area = n.length / 2
                if area < 1e-4 or n.z < .3 * n.length: continue
                p = (a + b + c) / 3
                if any(tr.ray_cast(p + Vector((0, 0, .004)), Vector((0, 0, 1)))[0] is not None for tr in stone): continue      # the foot of an opening: wall again over it
                total += area
                if not any((hit := tr.ray_cast(p - Vector((0, 0, .004)), Vector((0, 0, 1)), gap))[0] is not None and hit[3] >= 0 for tr in trees): bare += area
        if total and bare > .1 * total:
            out.append(should(f'{bare / total:.0%} of the tops of the walls have nothing on them: a roof that floats, or none', 'carry the roof down to the wall head',
                              object=walls_[0].name, check='house_check.sits'))
        solid = [_bvh(o, middle) for o in parts if o['house'] in ('walls', 'frame')]
        out += _chain(root, parts, middle)
        low = min(float(_world(o)[:, 2].min()) for o in parts)
        for o in parts:
            if o['house'] == 'leaf':
                if solid and not _touches(o, solid, middle, .1):
                    out.append(should(f'{o.name} stands free of its wall', 'put the leaf back in its frame', object=o.name, check='house_check.sits'))
            elif o['house'] == 'stair' and float(_world(o)[:, 2].min()) > low + .05:
                out.append(should(f'{o.name} does not reach the ground', 'run the lowest step down to it', object=o.name, check='house_check.sits'))
        pitch = root.get('house pitch', 0) if root else 0
        if 0 < pitch < 17.5: out.append(note(f'a pitch of {pitch:g} degrees: no tile lies so flat (plain 35, slate 20, interlocking 17.5)', 'make it steeper, or cover it with sheet', object=walls_[0].name, check='house_check.sits'))
    return out


def _in(tree, p, deep):
    """Is p inside the closed mesh, more than `deep` from its skin?"""
    if tree.find_nearest(p)[3] <= deep: return False
    votes = 0
    for way in WAYS:
        at, n, last = p, 0, None
        for _ in range(64):
            hit = tree.ray_cast(at, way)
            if hit[0] is None: break
            n += not (hit[2] == last and hit[3] < 1e-3); last = hit[2]; at = hit[0] + way * 1e-5      # a face met at a slant is found twice: count it once
        votes += n % 2
    return votes >= 2


def _skin(T, p):
    """The exact distance from p to the nearest of the triangles T (n, 3, 3). The tree's own figure is centimetres out on a sliver 40 m long."""
    a, b, c = T[:, 0], T[:, 1], T[:, 2]; n = np.cross(b - a, c - a); size = np.einsum('ij,ij->i', n, n)
    best = np.full(len(T), np.inf)
    for u, v in ((a, b), (b, c), (c, a)):
        d = v - u; k = np.clip(np.einsum('ij,ij->i', p - u, d) / np.maximum(np.einsum('ij,ij->i', d, d), 1e-18), 0, 1)
        best = np.minimum(best, np.linalg.norm(u + d * k[:, None] - p, axis=1))
    over = size > 1e-18
    for u, v in ((a, b), (b, c), (c, a)): over &= np.einsum('ij,ij->i', np.cross(v - u, p - u), n) >= 0
    flat = np.abs(np.einsum('ij,ij->i', p - a, n)) / np.sqrt(np.maximum(size, 1e-18))
    return float(np.where(over, np.minimum(best, flat), best).min())


def _through(a, b, data, mid, tris, box, trees, deep):
    """How many points of a's edges lie in b where their faces cross: a beam through a wall has no corner and no middle of a side inside it."""
    for o in (a, b):                                                  # one tree for each part and each house it is held against: building them is the cost
        if (o, b.parent) not in trees: trees[o, b.parent] = _bvh(o, mid.setdefault(b.parent, mid[b]))
    pairs = trees[a, b.parent].overlap(trees[b, b.parent])
    if not pairs: return 0
    tree = data[b][1]; n = 0; seen = set()
    for i in sorted({i for i, _ in pairs}):
        for u, v in ((0, 1), (1, 2), (2, 0)):
            p, q = Vector(tris[a][i][u] - mid[b]), Vector(tris[a][i][v] - mid[b]); key = frozenset((p.to_tuple(4), q.to_tuple(4)))
            if key in seen: continue
            seen.add(key); d = q - p; size = d.length
            if size < 2 * deep: continue
            way = d / size; cuts = [0.0]
            while len(cuts) < 24:                                     # where this edge goes through the skin of b; between two such places it may be inside
                hit = tree.ray_cast(p + way * (cuts[-1] + 1e-4), way, size - cuts[-1] - 1e-4)
                if hit[0] is None: break
                cuts.append((hit[0] - p).length)
            if len(cuts) == 1: continue
            for x, y in zip(cuts, cuts[1:] + [size]):
                w = p + way * ((x + y) / 2)
                if y - x > 2 * deep and _in(tree, w, deep) and _skin(tris[b], np.array(w) + mid[b]) > deep:
                    n += 1
                    if n >= 3: return n
    return n


def inside(objs=None, deep=.005):
    """Faces inside each other: a part that runs more than `deep` into another, and two faces in one place that will flicker."""
    parts = _parts(objs); out = []; seen = {}
    if not parts: return out
    data, box, mid, solid = {}, {}, {}, {}
    for o in parts:                                                   # every mesh round its own middle: rays keep their millimetres there, however far the street runs
        co, F = solid[o] = _solid(o); mid[o] = co.mean(0); data[o] = (F, _bvh(o, mid[o])); box[o] = (co.min(0), co.max(0))
    tris = {}
    for o in parts: me = _mesh(o); me.calc_loop_triangles(); tris[o] = _world(o)[np.array([t.vertices[:] for t in me.loop_triangles])]
    for o, (co, F) in solid.items():                                  # two faces in one place, looking the same way
        pts_ = co.tolist()
        for f in F:
            p = [pts_[i] for i in f]; x = y = z = 0.0
            for a, b in zip(p, p[1:] + p[:1]): x += a[1] * b[2] - a[2] * b[1]; y += a[2] * b[0] - a[0] * b[2]; z += a[0] * b[1] - a[1] * b[0]
            size = math.sqrt(x * x + y * y + z * z)
            if size < 1e-8: continue
            key = (tuple(round(sum(c) / len(p), 3) for c in zip(*p)), (round(x / size, 2), round(y / size, 2), round(z / size, 2)))
            if key in seen: out.append(must(f'two faces of {seen[key]} and {o.name} lie in one place and will flicker', 'delete one', object=o.name, check='house_check.inside'))
            seen[key] = o.name
    through = {}
    lows, highs = np.array([box[o][0] for o in parts]), np.array([box[o][1] for o in parts])
    for a in parts:
        me = _mesh(a); me.calc_loop_triangles()
        T = _world(a)[np.array([t.vertices[:] for t in me.loop_triangles])]; c = T.mean(1, keepdims=True)
        pts = np.vstack([c[:, 0], (T * .97 + c * .03).reshape(-1, 3), ((T + np.roll(T, -1, 1)) / 2 * .97 + c * .03).reshape(-1, 3)])
        for b in (parts[i] for i in np.nonzero(np.all((lows < box[a][1] - deep) & (highs > box[a][0] + deep), axis=1))[0]):   # only what its box reaches
            if a is b or (a['house'] == b['house'] == 'ridge') or {a['house'], b['house']} == {'ridge', 'valley'}: continue      # the cap lies over the end of the lead
            if {a['house'], b['house']} == {'ridge', 'roof'} and 'ridge joint' in a.name + b.name: continue   # the joint lies over the creases: tiles run up into its underside, out of sight
            lo, hi = box[b]
            near = pts[np.all((pts > lo) & (pts < hi), axis=1)]
            n = sum(_in(data[b][1], Vector(p - mid[b]), deep) and _skin(tris[b], p) > deep for p in near)
            if not n: n = _through(a, b, data, mid, tris, box, through, deep)
            if n: out.append(should(f'{a.name} runs into {b.name} ({n} points of it are inside)', 'move it or end it at the face', object=a.name, check='house_check.inside'))
    return out


def openings(objs=None, slack=.05):
    """Openings that do not line up over the storeys: on one wall, a window over another whose middle and both sides miss it."""
    rows = {}; out = []
    for o in _parts(objs, 'frame'):
        if o.get('house opening') == 'window' and o.get('house storey', 0) >= 1 and o.get('house sill', 1) < .8 - 1e-3:
            out.append(note(f'{o.name} has its sill {o["house sill"] * 100:.0f} cm over an upper floor: a child falls from there if it opens',
                            'a guard, a fixed light, or a sill of 80 cm and more', object=o.name, check='house_check.openings'))
        co = _world(o); axis = _along(co)
        if axis[0] < -1e-6 or (abs(axis[0]) <= 1e-6 and axis[1] < 0): axis = -axis
        a = co[:, :2] @ axis; face = co[:, :2] @ np.array((-axis[1], axis[0]))
        rows.setdefault((o.parent, tuple(np.round(axis, 2)), round(float(face.mean()), 1)), []).append((float(co[:, 2].min()), float(co[:, 2].max()), float(a.min()), float(a.max()), o.name))
    for row in rows.values():
        row.sort()
        for i, (z0, z1, a0, a1, name) in enumerate(row):
            below = [r for r in row[:i] if r[1] < z0 and min(a1, r[3]) - max(a0, r[2]) > .1]
            if not below: continue
            top = max(below, key=lambda r: r[1])
            under = [r for r in below if r[1] > top[1] - .5]
            if not any(abs(a0 - r[2]) < slack or abs(a1 - r[3]) < slack or abs((a0 + a1) - (r[2] + r[3])) / 2 < slack for r in under):
                out.append(should(f'{name} does not line up with {top[4]} below it: middles {abs((a0 + a1) - (top[2] + top[3])) / 2:.2f} m apart, no side shared',
                                  'stand it over the middle or a side of the one below', object=name, check='house_check.openings'))
    return out


def _pair(v):
    """(width, height) of a picture's tile: an .fbx brings the list back as its text."""
    return tuple(json.loads(v)) if isinstance(v, str) else tuple(v)


def texture(objs=None, off=.25):
    """The size of bricks, tiles and boards on the faces, read from the UVs: a material says in obj.data what its picture covers (m['metres'],
    m['units']). Bricks the size of doors, and stretched ones, are named."""
    out = []
    for o in _parts(objs):
        me = _mesh(o); uvl = me.uv_layers.active
        co = _world(o); bad = {}; total = {}; tipped = 0.0
        for f in me.polygons:
            m = me.materials[f.material_index] if f.material_index < len(me.materials) else None
            if m is None or 'metres' not in m or not _pair(m.get('units', (0, 0)))[0]: continue
            if uvl is None: out.append(should(f'{o.name} has {m.name} and no UVs', 'unwrap in true size: house.uv_true', object=o.name, check='house_check.texture')); break
            L = list(f.loop_indices); p = co[list(f.vertices)]; uv = np.array([uvl.data[i].uv[:] for i in L])
            E, U = p[1:] - p[0], uv[1:] - uv[0]
            J, *_ = np.linalg.lstsq(U, E, rcond=None)                    # metres per unit of u and of v
            size = np.linalg.norm(J, axis=1); w, h = _pair(m['metres']); area = np.linalg.norm(np.cross(p, np.roll(p, -1, 0)).sum(0)) / 2
            total[m.name] = total.get(m.name, 0) + area
            nz = np.cross(p, np.roll(p, -1, 0)).sum(0); nz = abs(nz[2]) / max(np.linalg.norm(nz), 1e-12)
            if nz < .2 and 'brick' in m.name and abs(J[1][2]) < .9 * size[1]: tipped += area      # up the picture is not up the wall
            if np.linalg.matrix_rank(U, tol=1e-6) < 2 or not (1 - off < size[0] / w < 1 + off and 1 - off < size[1] / h < 1 + off):
                a, worst, wr = bad.get(m.name, (0, None, -1)); r = float(max(abs(math.log(max(size[0] / w, 1e-6))), abs(math.log(max(size[1] / h, 1e-6)))))
                bad[m.name] = (a + area, size if r > wr else worst, max(r, wr))
        if tipped > .05 * max(sum(total.values()), 1e-9): out.append(should(f'the courses of brick on {o.name} do not run level', 'lay the UVs again: house.uv_true', object=o.name, check='house_check.texture'))
        for name, (area, size, _) in bad.items():
            if area < .03 * total[name]: continue
            m = bpy.data.materials[name]; (w, h), (nx, ny) = _pair(m['metres']), _pair(m['units'])
            out.append(should(f'on {o.name}, {area / total[name]:.0%} of {name} is the wrong size: a unit comes out {size[0] / nx * 100:.0f} by {size[1] / ny * 100:.0f} cm, made {w / nx * 100:.0f} by {h / ny * 100:.0f}',
                              'lay the UVs again in metres: house.uv_true', object=o.name, check='house_check.texture'))
    return out


def stairs(objs=None):
    """Steps nobody can climb: rise, going, and the rule that ties them (England, private stair: 2 rises and a going make 55 to 70 cm)."""
    out = []
    for o in _parts(objs, 'stair'):
        co = _world(o); levels = {}
        for f in _mesh(o).polygons:
            p = co[list(f.vertices)]; n = np.cross(p, np.roll(p, -1, 0)).sum(0)
            if n[2] > .97 * np.linalg.norm(n): levels.setdefault(round(float(p[:, 2].mean()), 3), []).append(p)
        if not levels: continue
        zs = sorted(levels); rises = np.diff([float(co[:, 2].min())] + zs)
        mids = [np.vstack(levels[z]).mean(0)[:2] for z in zs]; run = mids[0] - mids[-1]
        if np.linalg.norm(run) < 1e-6:
            pts = np.vstack(levels[zs[0]])[:, :2]; run = np.array((-_along(co)[1], _along(co)[0]))
        run = run / np.linalg.norm(run)
        goings = [float(np.ptp(np.vstack(levels[z])[:, :2] @ run)) for z in zs]
        rise, going = float(rises.max()), float(min(goings))
        rec = dict(object=o.name, check='house_check.stairs')
        if rise > .25: out.append(must(f'a step of {rise * 100:.0f} cm is more than a person climbs on a stair', 'rise 15 to 22 cm', **rec))
        elif rise > .222: out.append(should(f'a rise of {rise * 100:.0f} cm is steep', 'rise 15 to 22 cm', **rec))
        if going < .18: out.append(must(f'a going of {going * 100:.0f} cm does not hold a foot', 'going 22 to 30 cm', **rec))
        elif going < .218: out.append(should(f'a going of {going * 100:.0f} cm is short', 'going 22 to 30 cm', **rec))
        if len(zs) > 2 and rise <= .25 and going >= .18:
            g, r = float(np.median(goings)), float(np.median(rises))
            if not .545 <= 2 * r + g <= .705 and g <= .4: out.append(should(f'twice the rise and the going make {(2 * r + g) * 100:.0f} cm', 'keep it between 55 and 70 cm', **rec))
            if math.degrees(math.atan2(r, g)) > 42.5: out.append(should(f'the stair climbs at {math.degrees(math.atan2(r, g)):.0f} degrees', '42 at most in a house', **rec))
    return out


def joins(objs=None):
    """T joins between walls: a point of one face in the middle of another's edge. A game body trips on them, and they sparkle."""
    rest = _parts(objs, 'walls'); found = 0; first = rest[0].name if rest else None
    box = {o: (co.min(0) - .01, co.max(0) + .01) for o in rest for co in (_world(o),)}
    while rest:                                                       # walls that touch are taken together: a street is many small questions, not one
        group = [rest.pop()]
        for a in group:
            near_ = [b for b in rest if np.all(box[a][0] <= box[b][1]) and np.all(box[b][0] <= box[a][1])]
            group += near_; rest = [b for b in rest if b not in near_]
        found += _joined(group)
    return [should(f'{found} T joins in the walls', 'make the faces on both sides share their points', object=first, check='house_check.joins')] if found else []


def _joined(parts):
    P, E = [], set()
    for o in parts:
        co, F = _solid(o); base = len(P); P += list(co)
        for f in F:
            for i, j in zip(f, f[1:] + f[:1]): E.add(frozenset((base + i, base + j)))
    P = np.array(P); found = 0
    for e in E:
        i, j = tuple(e); a, d = P[i], P[j] - P[i]; L2 = d @ d
        if L2 < 1e-12: continue
        t = (P - a) @ d / L2
        near = (t > 1e-3) & (t < 1 - 1e-3)
        found += int(np.any(np.linalg.norm(P[near] - a - t[near, None] * d, axis=1) < 1e-3))
    return found


def check(objs=None, quiet=False):
    """Every check above. -> the findings, the worst first."""
    if not _parts(objs): raise ValueError('no part of a house here: build one with house.py, or set obj["house"] to its kind')
    found = [f for fn in (scale, walls, sits, inside, openings, texture, stairs, joins) for f in fn(objs)]
    found = finding.first(found) if found else []
    if not quiet:
        print('house_check:', 'nothing found' if not found else f'{len(found)} findings')
        for f in found: print(f'  {f.severity:10} {f}')
    return found


if __name__ == '__main__': finding.command(check)
