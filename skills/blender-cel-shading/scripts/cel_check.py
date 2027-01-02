"""Find what turns a cel-shaded picture grey, jagged, faceted or unlit before it is rendered.

    import cel_check
    notes = cel_check.check()                 # [] when the scene is ready; each note names the fault and the cure
    cel_check.tones('picture.png')            # after rendering: how many flat tones the picture really has, and how much is in between
    cel_check.leaving()                       # before a .glb or .fbx: what of the look the file will not hold
    cel_check.gaps()                          # where outlines fill a gap with ink: between fingers, at a collar

What each fault looks like in the picture is in references/pitfalls.md.
"""
import math, os, sys
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'cel_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding
from finding import must, note, should


def _toon(mat):
    """Is this one of the kit's toon materials (lit by the light empty through drivers)?"""
    nt = mat.node_tree if mat else None
    return bool(nt and nt.animation_data and nt.animation_data.drivers)


def _curved_but_flat(me):
    if len(me.polygons) < 60 or sum(p.use_smooth for p in me.polygons) > 0.5 * len(me.polygons): return False
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me); a = sorted(e.calc_face_angle(0) for e in bm.edges if len(e.link_faces) == 2); bm.free()
    return bool(a) and math.radians(1) < a[len(a) // 2] < math.radians(30)


def shell_width(obj, stored=False):
    """How far the outline that ink_mesh put in a mesh really stands off the surface: the median distance, in the object's own units, from the
    points of the shell to the nearest face of the skin, once the modifiers have run, or (stored=True) in the mesh as stored, which is what
    a file written without Apply Modifiers holds. None when the mesh holds no such outline."""
    import toon
    return toon._gap(obj, stored)


SAMPLES = 200_000                                            # points a mesh that the gap search looks from; a denser one is looked at from every second, third ... point


def _look(o, depsgraph):
    """The mesh of an object as drawn, in the world: (points, their normals, skin faces, their normals, the material of each, shell faces). The shell is the faces in
    an ink material: the outline, from the modifier or from ink_mesh."""
    import leaving as lv
    ev = o.evaluated_get(depsgraph); me = ev.to_mesh()
    try:
        M = ev.matrix_world; N = M.to_3x3().inverted_safe().transposed()     # a normal under an uneven or mirrored scale
        inked = {i for i, m in enumerate(me.materials) if m and lv.drawn(m) == 'ink'}
        P = [M @ v.co for v in me.vertices]; n = [(N @ v.vector).normalized() for v in me.vertex_normals]
        skin, faces, worn, shell = [], [], [], []
        mats = list(me.materials)
        for p in me.polygons:
            if p.material_index in inked: shell.append(tuple(p.vertices))
            else:
                skin.append(tuple(p.vertices)); faces.append((N @ p.normal).normalized())
                worn.append(mats[p.material_index].name if p.material_index < len(mats) and mats[p.material_index] else None)
        return P, n, skin, faces, worn, shell
    finally: ev.to_mesh_clear()


FREE = 3                                                    # rays that must get out before a point counts as one that can be seen
LOW = -0.02                                                 # and none of them downward: up the inside of a hem is not where anything is looked at from, and a floor then changes nothing


def _open(tree, p, n, reach, need=FREE, low=LOW, box=None):
    """Can this point be seen? Rays fan out over the side the surface faces; `need` of them must meet nothing within `reach`, not
    counting those that go below `low` (so a floor under a figure changes nothing, and nothing is seen up a sleeve or a hem). A point
    under clothes, or a sole on a floor, has none: a line there shows to nobody. box: (low, high) corners; a ray is out once it leaves it."""
    a = n.orthogonal().normalized(); b = n.cross(a); free = 0
    for up in (8, 35, 65):
        c, s = math.cos(math.radians(up)), math.sin(math.radians(up))
        for k in range(12):
            d = (a * math.cos(k * math.pi / 6) + b * math.sin(k * math.pi / 6)) * c + n * s
            if d.z < low: continue
            far = reach
            if box: far = max(0.0, min(((box[d[i] > 0][i] - p[i]) / d[i] for i in range(3) if abs(d[i]) > 1e-9), default=reach))
            if tree.ray_cast(p, d, far)[0] is None:
                free += 1
                if free >= need: return True
    return False


def _pieces(faces):
    """The number of the connected piece that each face belongs to."""
    up = {}
    def root(i):
        while up.setdefault(i, i) != i: up[i] = up[up[i]]; i = up[i]
        return i
    for f in faces:
        for i in f[1:]: up[root(i)] = root(f[0])
    return [root(f[0]) for f in faces]


MEASURED = ('MESH', 'CURVE', 'SURFACE', 'FONT')             # what evaluates to faces; a metaball or an instance is named as not measured
JOIN = 3                                                    # line widths round the faces where two pieces cross that count as their join
POSE = '.ink pose '                                         # a text in the .blend for each clamped object: points of the shape that was measured. No exporter reads a text


def _seen():
    return [o for o in bpy.context.scene.objects if o.type in MEASURED and not o.hide_render and o.visible_get()]


def _unmeasured():
    """What is drawn and this cannot measure: {name: why}."""
    out = {}
    for o in bpy.context.view_layer.objects:
        if o.hide_render: continue
        if o.type == 'META' or o.instance_type != 'NONE': out[o.name] = 'a metaball or an instance'
        elif o.type in MEASURED and not o.visible_get(): out[o.name] = 'hidden in the view and still rendered'
    return dict(sorted(out.items()))


class _Drawn:
    """The skins of objects as drawn, in the world, in one tree, and where their connected pieces are joined."""

    def __init__(self, objs):
        from mathutils.bvhtree import BVHTree
        dg = bpy.context.evaluated_depsgraph_get()
        self.looks = {o: _look(o, dg) for o in dict.fromkeys(objs)}
        co, tris, self.facing, self.owner, self.piece, self.parts, self.wears, self.first = [], [], [], [], [], {}, {}, {}
        for o, (P, _, skin, faces, worn, _) in self.looks.items():
            base = len(co); co += P; self.first[o] = len(tris); tris += [tuple(base + i for i in f) for f in skin]; self.facing += faces; self.owner += [o] * len(skin)
            for f, k, w in zip(skin, _pieces(skin), worn): self.piece.append((o, k)); self.parts.setdefault((o, k), []).append(f); self.wears.setdefault((o, k), w)
        self.everything = BVHTree.FromPolygons(co, tris) if tris else None
        box = {o: tuple(Vector(map(f, zip(*look[0]))) for f in (min, max)) for o, look in self.looks.items() if look[0]}
        span = lambda boxes: (Vector(map(min, zip(*(b[0] for b in boxes)))), Vector(map(max, zip(*(b[1] for b in boxes)))))
        self.box = box
        low, high = span(list(box.values())) if box else (Vector(), Vector())
        self.size = (high - low).length or 1.0
        around = set()                                      # a sky ball or a room holds everything else: it stands in nothing's way of being seen
        for o, (lo, hi) in box.items():
            rest = [b for x, b in box.items() if x != o]
            if not rest: continue
            a, b = span(rest)
            if all(lo[i] <= a[i] and hi[i] >= b[i] for i in range(3)) and (hi - lo).length >= 2 * (b - a).length: around.add(o)
        solid = [f for f, o in zip(tris, self.owner) if o not in around]
        self.solid = BVHTree.FromPolygons(co, solid) if solid and around else self.everything
        self.trees, self.crossing, self.rooted, self.joins = {}, {}, {}, {}

    def cross(self, a, b):
        """The faces of two pieces that pass through each other: those of a and those of b, as lists of faces."""
        from mathutils.bvhtree import BVHTree
        if a == b: return [], []
        if (a, b) not in self.crossing:
            for k in (a, b):
                if k not in self.trees: self.trees[k] = BVHTree.FromPolygons(self.looks[k[0]][0], self.parts[k])
            pairs = self.trees[a].overlap(self.trees[b])
            x, y = sorted({i for i, _ in pairs}), sorted({j for _, j in pairs})
            self.crossing[a, b] = [self.parts[a][i] for i in x], [self.parts[b][j] for j in y]
            self.crossing[b, a] = self.crossing[a, b][::-1]
        return self.crossing[a, b]

    def cut(self, a, b): return bool(self.cross(a, b)[0])

    def _cluster(self, a):
        """The pieces of a's material that lead to each other by cutting: locks of hair rooted in one cap."""
        if a not in self.rooted:
            cluster, edge = {a}, [a]
            while edge:
                here = edge.pop()
                for k in self.parts:
                    if k not in cluster and self.wears[k] == self.wears[a] and self.cut(here, k): cluster.add(k); edge.append(k)
            for k in cluster: self.rooted[k] = cluster
        return self.rooted[a]

    def one_hairdo(self, a, b):
        """Two pieces of one material that cut each other, or that others of it lead between: locks of hair rooted in one cap, an ear of
        skin in a head. What lies between them is drawn as it is meant: they are not measured against each other at all."""
        return a != b and self.wears[a] is not None and self.wears[a] == self.wears[b] and (self.cut(a, b) or b in self._cluster(a))

    def joined_at(self, a, b, p, q, reach):
        """Of two materials that cross (a collar in a neck): is what lies between the point p of piece a and q of piece b the wedge beside
        the join, within `reach` of the faces that cross?"""
        from mathutils.bvhtree import BVHTree
        if not self.cut(a, b): return False
        if (a, b) not in self.joins:
            co, faces = [], []
            for k, its in zip((a, b), self.cross(a, b)):
                P = self.looks[k[0]][0]
                for f in its: faces.append(tuple(range(len(co), len(co) + len(f)))); co += [P[i] for i in f]
            self.joins[a, b] = BVHTree.FromPolygons(co, faces)
        return any(self.joins[a, b].find_nearest(x, reach)[0] is not None for x in (p, q))

    def visible(self, p, n): return _open(self.solid, p, n, self.size)

    def uncovered(self, p, n, a, b):
        """For the clamp: is this point between the objects a and b open to anything but what lies close round the two? A coat over them
        hides it; the walls of a room do not, however closed. A line thinned where nobody looks costs nothing and a missed one shows, so
        one ray that gets away is enough, in any direction."""
        low = Vector(map(min, self.box[a][0], self.box[b][0])); high = Vector(map(max, self.box[a][1], self.box[b][1]))
        near = max(min(high - low), 0.15 * (high - low).length); pad = Vector((near,) * 3)
        return _open(self.everything, p, n, self.size, 1, -1.0, (low - pad, high + pad))


def _skin_points(o, depsgraph):
    """The points of the skin as drawn, in the object's own axes at its size in the world: moving or turning the object changes nothing."""
    P, _, skin = _look(o, depsgraph)[:3]
    back = o.matrix_world.inverted_safe(); s = [abs(x) for x in o.matrix_world.to_scale()]
    return [Vector(a * b for a, b in zip(back @ P[i], s)) for i in sorted({i for f in skin for i in f})]


def _mark_pose(obj, points, width):
    """Remember the shape that the gaps were measured on. width: the line's, in the world."""
    step = max(1, len(points) // 200)
    text = bpy.data.texts.get(POSE + obj.name) or bpy.data.texts.new(POSE + obj.name)
    text.clear(); text.write(' '.join(f'{x:.7g}' for x in [len(points), width] + [c for p in points[::step] for c in p]))


def _forget_pose(obj):
    text = bpy.data.texts.get(POSE + obj.name)
    if text: bpy.data.texts.remove(text)


def _other_pose(o, depsgraph):
    """Was the stored gap measure (toon.ink clamp=) taken on another shape than the one drawn now: posed, shaped or scaled since."""
    text = bpy.data.texts.get(POSE + o.name)
    if text is None or 'ink gap' not in o.vertex_groups: return False
    kept = [float(x) for x in text.as_string().split()]; count, width = int(kept[0]), kept[1]
    points = _skin_points(o, depsgraph)
    if len(points) != count: return True
    step = max(1, count // 200)
    return any((p - Vector(kept[2 + 3 * k:5 + 3 * k])).length > width for k, p in enumerate(points[::step]))


def _another(o):
    return should(f'{o.name}: the gaps that thin its line (clamp=) were measured on another shape: it has been posed, shaped, scaled or rebuilt since, '
                  'so the line may be thin where there is room now and fill a gap that has closed', 'Call toon.ink or ink_mesh again in this pose', object=o.name)


REST = 'ink_rest'                                           # for a moment: where each point of the stored mesh is, carried through the modifiers
LEAST = 0.06                                                # a line is never thinned to nothing: that reads as torn


def _scene_for(objs):
    """What the clamp is measured against: everything visible, and `objs`."""
    bpy.context.view_layer.update(); seen = _seen()
    return _Drawn(seen + [o for o in objs if o not in seen])


def _room(obj, width, share, d=None):
    """For toon.ink(clamp=): at every point of the stored mesh, the share of `width` that the line may keep so as to take no more than
    `share` of the gap in front of it. The gap is measured from the points as drawn, along their normals and eight ways 30 degrees off
    them, to the nearest surface of anything visible that faces back, past the point's own neighbourhood (its faces and those that share a
    point with them), past the wedge beside a join and past joined pieces of one material, as gaps() does. Points that something close
    round them covers are left alone (d.uncovered: a room or a sky does not). A point of the stored mesh takes the least of the points drawn from it (both sides of a Mirror, both faces of a
    thickness), and all points at one place take the same (a mesh out of a file is split at its seams). d: _scene_for, when measuring
    several. Returns (the shares, {names of joined pieces that stand close enough to have mattered})."""
    from mathutils.kdtree import KDTree
    me = obj.data; old = me.attributes.get(REST)
    if old: me.attributes.remove(old)
    me.attributes.new(REST, 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', [c for v in me.vertices for c in v.co])
    try:
        bpy.context.view_layer.update()
        if d is None: d = _scene_for([obj])
        dg = bpy.context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(dg); drawn = ev.to_mesh()
        a = drawn.attributes.get(REST)
        from_ = [Vector(x.vector) for x in a.data] if a and a.domain == 'POINT' else [v.co.copy() for v in drawn.vertices]
        ev.to_mesh_clear()
    finally: me.attributes.remove(me.attributes[REST]); me.update()
    bpy.context.view_layer.update()
    size = max(abs(x) for x in obj.matrix_world.to_scale()) or 1.0
    _mark_pose(obj, _skin_points(obj, bpy.context.evaluated_depsgraph_get()), width * size)
    spared = set()
    left = [1.0] * len(me.vertices)
    P, normals, skin = d.looks[obj][:3]
    if not skin or not me.vertices: return left, spared
    stored = KDTree(len(me.vertices))
    for v in me.vertices: stored.insert(v.co, v.index)
    stored.balance()
    on = {}
    for k, f in enumerate(skin):
        for i in f: on.setdefault(i, []).append(k)
    line = width * size; far = line / share; eps = line * 1e-3; start = d.first[obj]
    for i, mine in on.items():
        f = skin[mine[0]]; p = P[i].lerp(sum((P[j] for j in f), Vector()) / len(f), 0.02); n = normals[i]
        ring = set(mine)
        ring |= {k for f_ in list(ring) for j in skin[f_] for k in on[j]}
        side = n.orthogonal().normalized(); other = n.cross(side)
        c30 = math.cos(math.pi / 6)
        ways = [n] + [(n * c30 + (side * math.cos(k * math.pi / 4) + other * math.sin(k * math.pi / 4)) * 0.5).normalized() for k in range(8)]
        for way in ways:                                    # straight out, and eight ways at 30 degrees: a point on the round of a finger is near the next one aslant
            at, gone = p + n * eps, eps
            for _ in range(8):
                hit = d.everything.ray_cast(at, way, far - gone)
                if hit[0] is None: break
                k = hit[2]
                a_, b_ = d.piece[start + mine[0]], d.piece[k]
                own = d.owner[k] == obj and k - start in ring
                if not own and d.one_hairdo(a_, b_):
                    if share * (gone + hit[3]) < line and d.facing[k].dot(way) <= -0.3: spared.add(tuple(sorted((obj.name, d.owner[k].name))))
                    gone += hit[3] + eps; at = hit[0] + way * eps; continue
                if own or d.joined_at(a_, b_, p, hit[0], JOIN * line):
                    gone += hit[3] + eps; at = hit[0] + way * eps; continue
                gap = gone + hit[3]
                held = max(LEAST, share * gap / line)
                if d.facing[k].dot(way) <= -0.3:
                    j = stored.find(from_[i])[1]
                    if held < left[j] and d.uncovered(p + n * min(eps, gap / 2), n, obj, d.owner[k]): left[j] = held
                break
    place = [min(j for _, j, _ in stored.find_range(v.co, 1e-7 / size)) for v in me.vertices]    # points at one place are one: a mesh out of a file is split there
    low, near = {}, {}
    for i, x in enumerate(left): low[place[i]] = min(low.get(place[i], 1.0), x)
    for e in me.edges:
        a_, b_ = (place[i] for i in e.vertices); near.setdefault(a_, []).append(b_); near.setdefault(b_, []).append(a_)
    eased = {k: min(x, sum(low[j] for j in near[k]) / len(near[k])) if k in near else x for k, x in low.items()}      # no step in the line: ease into a thin place
    eased = [eased[k] for k in place]
    return eased, spared


def gaps(objs=None, quiet=False):
    """Where outlines fill a gap with ink: between fingers, at a collar, in a fold. Two grades. 'through': a line is wider than the gap
    it sits in, so its shell passes through the surface across. 'closed': the line on this side and the line on the other meet, so no
    gap is left to see. Measured on what is drawn (meshes, curves, surfaces, text): from each point of an outlined object, along its
    normal, to the next surface that faces back (within 60 degrees of head on), and from the points of things without a line onto the
    outlined ones. Left alone: points that nothing can see (seeing up from steeply below does not count, and a
    sky ball or a room round everything stands in no one's way); where two materials cross (a collar in a
    neck), the wedge within 3 line widths of the crossing faces; and, altogether, pieces of one material that cross or are joined
    through others of it (locks of hair in one cap, an ear in a head, fingers made apart that go into one palm): those are named in
    'joined' and not measured. It looks from the corners and middles of faces, so two large faces that overlap only in part can be
    missed. It reads what the viewport shows, so a Subdivision set lower there than for the render is measured as the viewport has it.
    Metaballs and instances are not measured, and are named. It also says when the measure behind a clamp was taken on another shape.
    objs: the objects whose lines are asked about (all visible ones). Returns {'places': [{'object', 'other', 'grade', 'gap', 'width',
    'at'}], 'not_measured': [names], 'joined': [(name, name)], 'notes'}: one note for each object with a place, on its tightest. Lengths in metres, 'at' in the world."""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    seen = _seen(); wanted = list(objs) if objs else seen
    asked = [o for o in wanted if o.type in MEASURED and (o.modifiers.get('ink') or o.get('ink_mesh'))]
    left = _unmeasured(); places, notes, joined = [], [], []
    for why in sorted(set(left.values())):
        names = [x for x, w in left.items() if w == why]
        notes.append(note(f'not measured: {", ".join(names[:6])} ({why})', 'Look at them in the picture, or make them visible, real meshes'))
    left = list(left)
    dg = bpy.context.evaluated_depsgraph_get()
    notes += [_another(o) for o in asked if o.type == 'MESH' and _other_pose(o, dg)]
    d = _Drawn(seen + asked) if asked else None
    if d and d.everything:
        looks, everything, facing, owner, piece = d.looks, d.everything, d.facing, d.owner, d.piece
        shells, wide_of = {}, {}
        for o in d.looks:
            P, shell = looks[o][0], looks[o][5]
            if not shell or not (o.modifiers.get('ink') or o.get('ink_mesh')): continue
            ink = o.modifiers.get('ink'); s = [abs(x) for x in o.matrix_world.to_scale()]
            shells[o] = BVHTree.FromPolygons(P, shell)
            wide_of[o] = (abs(ink.thickness) if ink else float(o['ink_mesh']) * float(o.get('ink_mesh_scale', 1.0))) * max(s)
        widest = max(wide_of.values(), default=0.0)

        def line(o, p, n):
            """How far the outline of o reaches from the point p of its skin, along the normal n."""
            if o not in shells: return None
            eps = wide_of[o] * 1e-3; got = shells[o].ray_cast(p + n * eps, n, wide_of[o] * 3)[3]
            return None if got is None else got + eps

        def samples(o):
            """Points to look from: each point just inside one of its faces (a ray through the very corner of a shell can slip between
            faces), and the middle of each face."""
            P, normals, skin, faces = looks[o][:4]; kinds = _pieces(skin); corners = {}
            for f, k in zip(skin, kinds):
                mid = sum((P[i] for i in f), Vector()) / len(f)
                for i in f: corners.setdefault(i, (P[i].lerp(mid, 0.02), normals[i], (o, k)))
            out = list(corners.values()) + [(sum((P[i] for i in f), Vector()) / len(f), n, (o, k)) for f, n, k in zip(skin, faces, kinds)]
            return out[::max(1, len(out) // SAMPLES)]

        found, spared, unseen, looked = {}, set(), 0, 0
        for o in looks:
            if not looks[o][2]: continue
            here = o in asked and o in shells
            if not here and o in shells: continue           # another outlined object, not asked about
            if not widest: break
            for p, n, mine in samples(o):
                wide = line(o, p, n) if here else None
                if here and wide is None: continue
                looked += here
                reach = (wide or 0) + widest; eps = widest * 1e-3
                hit = everything.ray_cast(p + n * eps, n, reach)
                if hit[0] is None or facing[hit[2]].dot(n) > -0.5: continue
                gap = hit[3] + eps; other = owner[hit[2]]
                over = line(other, hit[0], -n)              # back along the same ray: what of the gap the line across takes
                if here:
                    if gap < wide * 0.98: grade, who, against, at, width, both = 'through', o, other, p, wide, wide
                    elif over and gap < (wide + over) * 0.98: grade, who, against, at, width, both = 'closed', o, other, p, wide, wide + over
                    else: continue
                else:                                       # seen from the side that has no line
                    if other not in asked or over is None or gap >= over * 0.98: continue
                    grade, who, against, at, width, both = 'through', other, o, hit[0], over, over
                if d.joined_at(mine, piece[hit[2]], p, hit[0], JOIN * width) and not d.one_hairdo(mine, piece[hit[2]]): continue
                if not d.visible(p + n * min(eps, gap / 2), n): unseen += 1; continue
                if d.one_hairdo(mine, piece[hit[2]]): spared.add(tuple(sorted((who.name, against.name)))); continue
                found.setdefault(who, []).append((grade != 'through', gap, width, at, against, grade, both))
        for o in asked:
            mine = []
            for _, gap, wide, p, other, grade, both in sorted(found.get(o, []), key=lambda f: f[:2]):
                if all((p - x['at']).length > 4 * wide_of[o] for x in mine):   # by the line that was asked: a thinner one is not more places
                    mine.append({'object': o.name, 'other': other.name, 'grade': grade, 'gap': gap, 'width': wide, 'at': p, 'both': both})
            if not mine: continue
            places += mine; w = mine[0]; more = f', and in {len(mine) - 1} more place{"s" if len(mine) > 2 else ""}' if len(mine) > 1 else ''
            to = 'itself' if w['other'] == o.name else w['other']; where = f'at ({", ".join(f"{x:.3f}" for x in w["at"])}){more}'
            said = (f'{o.name}: its outline is {w["width"] * 1000:.3g} mm wide where the gap to {to} is {w["gap"] * 1000:.2g} mm, {where}: the line goes through the surface across the gap and fills it with ink'
                    if w['grade'] == 'through' else
                    f'{o.name}: its line and the one across close the gap to {to}, {w["both"] * 1000:.3g} mm of line in {w["gap"] * 1000:.2g} mm, {where}: the gap is solid ink')
            notes.append(should(said, 'toon.ink(obj, width, clamp=0.45) on both sides, a vertex group that thins the line there, or a wider gap', object=o.name))
        for x in places: x['at'] = tuple(x['at']); del x['both']
        if unseen: notes.append(note(f'left out: {unseen} points where a line meets a surface that nothing outside can see, as under clothes, inside a closed thing or in a closed room', 'Under clothes there is nothing to do. In a closed room, hide its walls and ask again'))
        if not looked: notes.append(note('nothing was measured: no point of the lines asked about was found', 'Check that the outlined objects are visible and have faces'))
        if spared:
            names = sorted({x for pair in spared for x in pair}); joined = sorted(spared)
            notes.append(note(f'not measured against each other, being pieces of one material that are joined (locks in a cap, an ear in a head): {", ".join(names[:6])}{f" and {len(names) - 6} more" if len(names) > 6 else ""}',
                              'Look between them in the picture; give a piece its own material to have it measured'))
    finding.done(notes, '', 'cel_check.gaps', quiet, 'No outline is wider than the gap it sits in.')
    return {'places': places, 'not_measured': left, 'joined': joined, 'notes': notes}


def _normal_mapped(mat):
    import leaving as lv
    return any(n.type == 'NORMAL_MAP' for n in lv._graph(mat))


def _of_the_field(lit, shade):
    """Is the shade what blender-nature's land.tones makes beside this lit colour? Its two tints (land.SUN, land.SHADE) multiply the paint in
    linear light, so their ratio is the same for every paint."""
    import toon
    lin = lambda h: toon.lin(h)[:3]
    want = [a * s / u for a, u, s in zip(lin(toon._hex_of(lit)), lin('#fff3dc'), lin('#8a98bb'))]
    return all(abs(a - b) <= 3 / 255 for a, b in zip(toon._rgb(want), shade))


def _paints(mats, standard=True):
    """A shade that lost its colour, and white painted too bright. Read from what toon() recorded on the material, and only where there is a
    shade to see: a material that is never in shadow (at -1: the white of an eye, a glint) has neither. standard: the view is Standard, so
    a number of the paint is the number on the screen."""
    import colorsys, toon
    notes = []
    for m in sorted(mats, key=lambda m: m.name):
        cel = m.get('cel')
        if not cel or cel.get('at', 0) <= -0.99: continue
        try: base, shade = toon._rgb(cel['base']), toon._rgb(cel['shadow'])
        except (KeyError, ValueError, TypeError):
            notes.append(note(f'{m.name}: its paint or its shade is not recorded as a colour, so neither was judged', 'Make the material again with toon.toon', object=m.name)); continue
        (_, s0, _), (_, s1, v1) = colorsys.rgb_to_hsv(*base), colorsys.rgb_to_hsv(*shade)
        pictured = any(n.bl_idname == 'ShaderNodeTexImage' and n.image and n.image.colorspace_settings.name == 'sRGB' for n in m.node_tree.nodes)
        if cel['shadow'] != cel['base'] and v1 > 0.08 and (s1 < 0.06 or (s0 > 0.25 and s1 < 0.5 * s0)):
            said = f'{m.name}: its shade {cel["shadow"]} is grey, with less colour than the paint {cel["base"]} lit'
            made = toon.kind_shade(cel['base'], cel['kind']) if cel.get('kind') else toon.shadow_of(cel['base'])
            if s0 < 0.06 and cel['shadow'] != made:           # grey under a paint of hardly any colour, chosen by hand: manga, a neutral rock
                notes.append(note(said + ', as chosen by hand', 'Right for manga or a neutral thing; anywhere else it reads as dirt', object=m.name))
            elif _of_the_field(base, shade):                 # land.tones(paint): the meadow's own two tints
                notes.append(note(said + ', as the tints of a drawn field make it', 'Right for the ground and things of the field; on a figure give toon(kind=...) and leave shadow= out', object=m.name))
            else: notes.append(should(said + ': it reads as dirt', "Give toon(kind=...) and leave shadow= out, or choose a shade with colour in it", object=m.name))
        if standard and s0 < 0.12 and max(base) > toon.CEILING + 0.006 and not pictured and not m.get('cel_cloud'):       # one step of 8-bit colour over the ceiling is not over it
            notes.append(note(f'{m.name}: its white {cel["base"]} is above the cap for paint ({toon.CEILING} of white on the screen): it burns out, and blooms in an engine with bloom',
                              "toon(kind='cloth') caps it, or ceiling=; keep the brightest white for glints and lamps", object=m.name))
    return notes


def _stale_line(o):
    """A tinted line that no longer fits the paint under it: the paint was changed or added after ink(), or objects were joined. Read from the
    slot that each face really takes its line from: material_offset further on, or for a line in the mesh, the faces of the shell."""
    import toon
    slots = [s.material for s in o.material_slots]; me = o.data
    faces = getattr(me, 'polygons', None) or getattr(me, 'body_format', None) or getattr(me, 'splines', ())
    if not slots or not len(faces): return None
    shell = me.attributes.get('ink_shell') if o.type == 'MESH' else None
    index = [min(f.material_index, len(slots) - 1) for f in faces]
    inner = [i for k, i in enumerate(index) if not (shell and shell.data[k].value)]
    used = sorted({i for i in inner if not toon._is_ink(slots[i])})
    want = {i: toon.line_of(*toon._paint_of(slots[i])[:2]) for i in used}
    has = lambda m: m.get('cel_ink') if m else None
    mod = o.modifiers.get('ink')
    if mod: wrong = [(i, has(slots[min(i + mod.material_offset, len(slots) - 1)])) for i in used]
    else:
        there = {has(slots[i]) for k, i in enumerate(index) if shell and shell.data[k].value}
        wrong = [(i, None) for i in used if want[i] not in there] or [(used[0], x) for x in there - set(want.values()) if used]
    for i, got in wrong:
        if got != want[i]:
            return should(f'{o.name}: its tinted line no longer fits its paint {slots[i].name if slots[i] else "(empty slot)"} (the line there is {got or "missing"}, the paint now takes {want[i]}): the paint was changed or added after the line',
                          'Call toon.ink or toon.ink_mesh with tint=True again', object=o.name)


def check(objs=None, quiet=False, json=None, hero=None):
    """The scene and its materials, before the render. hero: True holds the objects to hero() as well; left alone it is every object that says so
    itself (obj['hero'] == 'stylized_toon'); False leaves it out."""
    sc = bpy.context.scene; notes = []; bpy.context.view_layer.update(); r, v = sc.render, sc.view_settings
    objs = list(objs) if objs else [o for o in sc.objects if o.type == 'MESH' and not o.hide_render]
    mats = {s.material for o in objs for s in o.material_slots if s.material}
    toon = [m for m in mats if _toon(m)]
    if v.view_transform != 'Standard': notes.append(must(f'the view transform is {v.view_transform}: it greys and shifts every flat colour, so #e2574c on the palette is not #e2574c in the picture', 'Use Standard (toon.setup does)'))
    if v.look not in ('None', ''): notes.append(should(f'the look "{v.look}" changes contrast after the colours were chosen', 'set it to None'))
    if abs(v.exposure) > 0.01 or abs(v.gamma - 1) > 0.01: notes.append(should(f'exposure {v.exposure:+.2f}, gamma {v.gamma:.2f}: flat colours only come out as chosen at exposure 0 and gamma 1'))
    notes += _paints(toon, v.view_transform == 'Standard')
    casting = [m.name for m in toon if any(n.bl_idname == 'ShaderNodeShaderToRGB' for n in m.node_tree.nodes)]
    if casting and r.engine == 'CYCLES': notes.append(must(f'{", ".join(casting[:4])} receive cast shadows, which only Eevee can do: in Cycles they render black', 'Render with Eevee, or make them without cast=True', object=", ".join(casting[:4])))
    suns = [o for o in sc.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render and o.data.energy > 0]
    if casting and not suns: notes.append(must(f'{", ".join(casting[:4])} wait for a cast shadow but there is no sun: they come out all in shadow', 'Call toon.light(direction, cast=True)', object=", ".join(casting[:4])))
    if casting and len(suns) > 1: notes.append(should(f'{len(suns)} suns light the cast-shadow materials: shadows double up', 'Keep the one that toon.light made'))
    for m in toon:
        bad = [d for d in m.node_tree.animation_data.drivers if not d.is_valid or any(t.id is None for var in d.driver.variables for t in var.targets)]
        if bad: notes.append(must(f'{m.name} has lost its light: the empty it reads was deleted or renamed, so the whole object is one tone', 'Call toon.light(...) again, then remake the material', object=m.name))
    if r.engine != 'CYCLES' and hasattr(sc, 'eevee') and sc.eevee.taa_render_samples < 8: notes.append(should(f'{sc.eevee.taa_render_samples} samples: lines and tone edges come out jagged', 'Use 16 or more, or supersample=2 in toon.setup'))
    if r.film_transparent and r.image_settings.color_mode != 'RGBA': notes.append(must('the background is transparent but the file keeps no alpha', 'set the colour mode to RGBA (toon.setup(transparent=True) does)'))
    if r.resolution_percentage < 100 and any(o.modifiers.get('ink') or o.get('ink_mesh') for o in objs): notes.append(should(f'the render is at {r.resolution_percentage} %: outlines were measured for the full size and come out {r.resolution_percentage} % as wide in pixels'))
    cam = sc.camera
    dg = bpy.context.evaluated_depsgraph_get()
    notes += [_another(o) for o in objs if o.type == 'MESH' and _other_pose(o, dg)]
    for o in objs:
        me = o.data
        mapped = [s.material.name for s in o.material_slots if _toon(s.material) and _normal_mapped(s.material)]
        if mapped:
            ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); got = ev.to_mesh(); bare = not got.uv_layers; ev.to_mesh_clear()
            maps = [u.name for u in me.uv_layers]
            if len(maps) > 1: notes.append(should(f'{o.name} has {len(maps)} UV maps and {mapped[0]} reads its normal map on "{next((u.name for u in me.uv_layers if u.active_render), maps[0])}", the one set for the render: a map baked on another lands in the wrong place', 'Make the baked map the render map (mesh.uv_layers[name].active_render = True), or remove the others', object=o.name))
            if bare: notes.append(must(f'{o.name} has no UV map and {mapped[0]} reads a normal map: the picture cannot be placed, and its bends point anywhere', 'Unwrap the mesh (uv_bake.unwrap), or take the normal map off the material', object=o.name))
        if o.type == 'MESH' and any(_toon(s.material) for s in o.material_slots) and _curved_but_flat(me): notes.append(should(f'{o.name} is flat shaded: every face takes its own tone and the shadow edge turns into steps', 'Shade it smooth (by angle), then round_normals for faces and hair', object=o.name))
        ink = o.modifiers.get('ink'); asked = abs(ink.thickness) if ink else float(o.get('ink_mesh', 0) or 0)
        if asked and o.get('ink_tint'): notes += [x for x in [_stale_line(o)] if x]
        if ink and ink.vertex_group and ink.vertex_group not in o.vertex_groups: notes.append(should(f'{o.name}: its outline names the vertex group "{ink.vertex_group}", which the mesh no longer has, so the line is at full width everywhere', 'Call toon.ink again', object=o.name))
        if not asked: continue
        s = o.matrix_world.to_scale(); big = max(abs(x) for x in s); small = min(abs(x) for x in s)
        if big / max(small, 1e-9) > 1.05: notes.append(should(f'{o.name} is scaled unevenly ({s.x:.2g}, {s.y:.2g}, {s.z:.2g}): its outline is thicker along one axis', 'Apply the scale, then add the line', object=o.name))
        if not ink:
            got, kept, scale = shell_width(o), shell_width(o, stored=True), float(o.get('ink_mesh_scale', 1.0)); mods = ", ".join(m.type.lower() for m in o.modifiers if m.type != "ARMATURE") or "a modifier"
            if got is not None and kept and not 0.8 <= got * scale / kept <= 1.25:
                if abs(scale - 1) < 0.02: notes.append(note(f'{o.name}: the outline in its mesh was asked {asked:.3g} wide and is {got * asked / kept:.3g} once the modifiers have run ({got / kept:.0%}): it was grown from the mesh as stored, and {mods} reshapes it afterwards. A file written without Apply Modifiers holds neither that modifier nor the thinner line: there the line is as asked. For Blender\'s own picture, or a file with the modifier applied, call ink_mesh(obj, width, modifiers=True); or use ink() while the piece stays in Blender', object=o.name))
                else: notes.append(should(f'{o.name}: the outline in its mesh was sized for its modifiers and is now {got * scale / kept:.0%} of the width asked once they have run: the modifiers changed since', 'Call ink_mesh(obj, width, modifiers=True) again', object=o.name))
        if cam:
            import toon as t
            one = t.px(1, o, cam) * 100 / max(r.resolution_percentage, 1); wide = asked * big / max(one, 1e-12)
            if wide > 9: notes.append(should(f'{o.name}: the outline is about {wide:.0f} pixels wide, a sticker edge. 2 to 4 pixels at 1080 lines reads as drawn', 'Take the width from toon.px(3, object)', object=o.name))
            elif wide < 0.6: notes.append(should(f'{o.name}: the outline is about {wide:.1f} pixels wide and will flicker or vanish', 'Take the width from toon.px(2.5, object)', object=o.name))
        if not ink: continue
        after = [m.type for m in list(o.modifiers)[list(o.modifiers).index(ink) + 1:]]
        # a thickness added after the line thickens the line too
        if any(k in after for k in ('ARMATURE', 'MIRROR', 'SOLIDIFY')): notes.append(should(f'{o.name}: the outline comes before {", ".join(a.lower() for a in after)} in the stack', 'Add the line last, so it is grown from the final shape', object=o.name))
    asset = [] if hero is False else objs if hero else [o for o in objs if o.get('hero') == 'stylized_toon']
    if asset: notes += _as_hero(asset, quiet=True)['notes']
    finding.done(notes, '', 'cel_check.check', quiet, 'The cel scene is ready to render.')
    if json: finding.write(json, notes)                     # with the stamp (finding.py)
    return notes


def shade_pieces(obj, lights=12, at=0.02):
    """Into how many patches light and shadow fall on an object, for lamps all round its front and a little above: 2 is one clean edge, as drawn.
    Counts patches of more than a hundredth of the points. Returns the middle value over the lamps."""
    import numpy as np
    me = obj.data; n = len(me.vertices); k = len(me.loops); N = np.empty(k * 3, np.float32); me.corner_normals.foreach_get('vector', N); v = np.empty(k, np.int32); me.loops.foreach_get('vertex_index', v)
    V = np.zeros((n, 3)); np.add.at(V, v, N.reshape(-1, 3)); V = V @ np.array(obj.matrix_world.to_quaternion().to_matrix()).T; V /= np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-9)
    E = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get('vertices', E); E = E.reshape(-1, 2); out = []
    for i in range(lights):
        a = math.radians(-150 + 120 * i / max(1, lights - 1)); L = np.array((math.cos(a), math.sin(a), .5)); lit = V @ (L / np.linalg.norm(L)) > at
        own = np.arange(n); e = E[lit[E[:, 0]] == lit[E[:, 1]]]
        while True:                                         # every point takes the lowest number among its neighbours of the same tone, until nothing changes
            new = own.copy(); low = np.minimum(own[e[:, 0]], own[e[:, 1]]); np.minimum.at(new, e[:, 0], low); np.minimum.at(new, e[:, 1], low); new = new[new]
            if (new == own).all(): break
            own = new
        out.append(int((np.unique(own, return_counts=True)[1] > n / 100).sum()))
    return sorted(out)[len(out) // 2]


def hero(objs, faces=None, quiet=False):
    """The hero mode stylized_toon: every surface in stepped tones, one clean shadow edge on the face, an outline round the parts. objs: all
    parts. faces: the parts that show a face (default: those with the word head or face in the name). That the colour holds no light is for
    material_check.hero(mode='stylized_toon') to say. Returns {'materials', 'lined', 'notes'}."""
    import leaving as lv
    objs = [o for o in objs if o.type == 'MESH']; notes = []; mats = {}
    for o in objs:
        for s in o.material_slots:
            if s.material: mats.setdefault(s.material, []).append(o)
    soft = sorted(m.name for m in mats if lv.drawn(m) not in ('toon', 'unlit', 'glow', 'ink'))
    if soft or not mats: notes.append(must(f'{", ".join(soft[:4]) or "no part"} {"are" if len(soft) > 1 else "is"} shaded softly by the renderer' if soft else 'no part has a material', 'Give it stepped tones: toon.toon(name, colour, picture=...) for a baked colour, toon.toon(name, colour) for a flat one'))
    air = sorted(m.name for m in mats if lv.drawn(m) == 'toon' and float((m.get('cel') or {}).get('soft', 0)) > .2)
    if air: notes.append(should(f'the tones of {", ".join(air[:4])} run into each other', 'soft=0.012 gives a clean step, 0.15 an airbrushed one'))
    lined = [o for o in objs if o.modifiers.get('ink') or o.get('ink_mesh')]
    size = {o: sum(p.area for p in o.data.polygons) * abs(o.matrix_world.determinant()) ** (2 / 3) for o in objs}; whole = sum(size.values()) or 1
    bare = sorted((o for o in objs if o not in lined and size[o] > .1 * whole), key=size.get, reverse=True)
    if not lined: notes.append(must('no part has an outline', 'toon.ink(obj, toon.px(3, obj)) on each part that has an edge to draw'))
    elif bare: notes.append(should(f'large parts without an outline beside parts that have one: {", ".join(o.name for o in bare[:4])}', 'Line them too, or the drawing falls apart into two styles'))
    if faces is None: faces = [o for o in objs if finding.named(o.name, 'head', 'face') and len(o.data.polygons) > 100]
    for o in faces:
        n = shade_pieces(o)
        if n > 3: notes.append(should(f'{o.name}: light and shadow break into {n} patches: nose, sockets and cheeks crumble the shadow edge', 'toon.round_normals(obj): the face is then shaded like an egg, with one edge', object=o.name))
    finding.done(notes, 'hero asset', 'cel_check.hero', quiet, f'hero asset, stylized_toon: {len(mats)} materials in steps, {len(lined)} of {len(objs)} parts outlined')
    return {'materials': sorted(m.name for m in mats), 'lined': [o.name for o in lined], 'notes': notes}


_as_hero = hero                                             # check() has an argument of that name


def leaving(objs=None, quiet=False):
    """What of a cel look an exported .glb or .fbx will not hold. The file carries the mesh, the skin, the shape keys and the clips; the look
    is worked out inside Blender. Returns notes, [] when everything on the objects arrives as it looks. Each note says what arrives instead
    and what to do: rebuild the look in the engine from the colours named, or show the piece as rendered frames. Never bake a toon material.
    The sentences on materials come from leaving.py, the detector material_check and rig_check.gltf_report use too."""
    import leaving as lv
    sc = bpy.context.scene; notes = []
    objs = list(objs) if objs else [o for o in sc.objects if o.type == 'MESH' and not o.hide_render]
    mats = sorted({s.material for o in objs for s in o.material_slots if s.material}, key=lambda m: m.name)
    for m in mats:
        if lv.drawn(m) == 'ink': continue                   # said once for each object that carries a line, below
        said = lv.note(m)
        if said: notes.append(said.of(m.name))
    for o in objs:
        keys = bool(o.data.shape_keys and len(o.data.shape_keys.key_blocks) > 1)
        if o.modifiers.get('ink'):
            notes.append(should(f'{o.name}: its outline is a modifier, so it is not in the file' + (', and applying modifiers on export to write it throws the shape keys away' if keys else ' unless modifiers are applied on export')
                         + '. toon.ink_mesh(obj, width) puts the line in the mesh itself' + (', shape keys and all' if keys else '') + '; there it is a one-sided dark shell, a line only where the engine hides back faces', object=o.name))
        reshaping = [m.type.lower() for m in o.modifiers if m.show_render and m.type not in ('ARMATURE', 'SOLIDIFY')]
        scale = float(o.get('ink_mesh_scale', 1.0))
        if abs(scale - 1) >= 0.02: notes.append(note(f'{o.name}: its outline was sized for its modifiers ({", ".join(reshaping) or "none now"}), so in the mesh as stored it is {scale:.0%} of the width asked ({float(o["ink_mesh"]) * scale:.3g} for {float(o["ink_mesh"]):.3g}). A file written without Apply Modifiers holds that wider line; one written with them holds the line asked, and no shape keys. For a file that keeps shape keys, call ink_mesh(obj, width) without modifiers=True', object=o.name))
        if reshaping and (keys or 'ink_mesh' in o): notes.append(should(f'{o.name}: {", ".join(reshaping)} is a modifier, so the file holds the mesh without it' + ('; applying modifiers on export throws the shape keys away' if keys else '') + '. Apply it in Blender first if the engine should get that shape', object=o.name))
    notes += lv.carried(objs)
    suns = [o for o in sc.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render]
    if suns: notes.append(lv.light_note(max(o.data.energy for o in suns) * lv.LUX_PER_WATT))
    if any(o.type == 'LIGHT' and o.data.type == 'AREA' and not o.hide_render for o in sc.objects): notes.append(note('area lights are not written to a .glb; a sun, a point or a spot light is, when lights are exported'))
    return finding.done(notes, '', 'cel_check.leaving', quiet, 'Everything on these objects arrives as it looks.')


def tones(path, mask=None, quiet=False):
    """Count the flat tones in a rendered picture. Returns {'tones': [(hex, share)], 'between': share of pixels that belong to no flat tone,
    'notes'}. A cel picture is a few flat tones with thin edges between them: when 'between' passes about a sixth, it has turned into soft 3D."""
    import numpy as np
    img = bpy.data.images.load(path); img.colorspace_settings.name = 'Non-Color'      # the numbers as saved, which are the colours as chosen
    w, h = img.size; a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img)
    a = a.reshape(h, w, 4); keep = a[..., 3] > 0.99 if mask is None else mask
    c = np.round(np.clip(a[..., :3][keep], 0, 1) * 255).astype(np.int32); n = max(len(c), 1); left = np.ones(len(c), bool); hexes = []
    for _ in range(40):                                     # take the commonest colour and everything within a dither step of it, again and again
        if not left.any(): break
        keys = (c[left, 0] << 16) | (c[left, 1] << 8) | c[left, 2]; vals, counts = np.unique(keys, return_counts=True); k = int(vals[counts.argmax()])
        centre = np.array([(k >> 16) & 255, (k >> 8) & 255, k & 255]); near = left & (np.abs(c - centre).max(1) <= 2)
        if near.sum() / n < 0.02: break
        hexes.append((centre, float(near.sum() / n))); left &= ~near
    # A flat tone stands alone. A soft gradient saved with 8 bits falls into bands a few levels apart, each of them common enough to pass for
    # a tone: so a colour with a neighbour of comparable size within 8 levels is a band in a gradient, and counts as in between.
    band = [any(j != i and np.abs(ci - cj).max() <= 8 and sj >= si / 2 for j, (cj, sj) in enumerate(hexes)) for i, (ci, si) in enumerate(hexes)]
    between = float(left.sum() / n) + sum(s for (c_, s), b in zip(hexes, band) if b)
    hexes = [('#%02x%02x%02x' % tuple(c_), s) for (c_, s), b in zip(hexes, band) if not b]; flat = hexes; notes = []
    if between > 0.15: notes.append(should(f'{between:.0%} of the picture lies between the flat tones: it reads as soft 3D, not as a drawing', 'Lower soft= in toon(), check the view transform is Standard, and remove ordinary lights and bloom'))
    if len(flat) > 12: notes.append(note(f'{len(flat)} separate flat tones: too many to read as designed', 'Two tones a material and a small palette look drawn'))
    if not quiet: print(f'{len(flat)} flat tones, {between:.0%} in between')
    finding.done(notes, os.path.basename(path), 'cel_check.tones', quiet)
    return {'tones': hexes, 'between': between, 'notes': notes}


if __name__ == '__main__':
    finding.command(check)
