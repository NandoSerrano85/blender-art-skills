"""Clean, controllable shapes for Blender, built from data (no operators, so it works headless, through an MCP server, or pasted
into Blender's Python console). Units are metres. Every function returns the new object.

    import sys; sys.path.insert(0, '<this folder>')
    import build as b
    mug = b.lathe('mug', [(0, 0), (.038, 0), (.041, .004), (.041, .09), (.038, .092), (.036, .088), (.036, .008), (0, .006)])
"""
import math, random
import bpy, bmesh
if bpy.app.version < (5, 0): raise RuntimeError(f'build.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Matrix, Quaternion, noise
from mathutils.bvhtree import BVHTree


def add(name, verts, faces, smooth=True, material=None, collection=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.update()
    if smooth:
        mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    (collection or bpy.context.scene.collection).objects.link(obj)
    if material:
        mesh.materials.append(material)
    return obj


def smooth_by_angle(obj, degrees=35):
    """Smooth shading that keeps edges sharper than this angle crisp."""
    mesh = obj.data
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    mesh.set_sharp_from_angle(angle=math.radians(degrees))
    return obj


# ------------------------------------------------------------------ modifiers, in the order they normally belong
def mirror(obj, axis='X', around=None):
    m = obj.modifiers.new('Mirror', 'MIRROR')
    m.use_axis = [a in axis for a in 'XYZ']
    m.use_clip, m.merge_threshold = True, 0.0005
    if around:
        m.mirror_object = around
    return obj


def solidify(obj, thickness, offset=-1):
    m = obj.modifiers.new('Solidify', 'SOLIDIFY')
    m.thickness, m.offset, m.use_even_offset = thickness, offset, True
    return obj


def bevel(obj, width, segments=3, angle=32):
    """Round every hard edge a little. Real objects have no perfectly sharp edges, and a rounded edge catches a line of light.
    Weighted normals keep the big faces flat."""
    m = obj.modifiers.new('Bevel', 'BEVEL')
    m.width, m.segments, m.limit_method, m.angle_limit = width, segments, 'ANGLE', math.radians(angle)
    m.use_clamp_overlap, m.harden_normals = True, False
    obj.data.polygons.foreach_set('use_smooth', [True] * len(obj.data.polygons))
    w = obj.modifiers.new('Weighted Normal', 'WEIGHTED_NORMAL')
    w.keep_sharp, w.weight = True, 60
    return obj


def subdivide(obj, view=1, render=2, crease_angle=None):
    if crease_angle is not None:                       # hold the hard edges through the subdivision
        bm = bmesh.new(); bm.from_mesh(obj.data)
        layer = bm.edges.layers.float.get('crease_edge') or bm.edges.layers.float.new('crease_edge')
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(crease_angle):
                e[layer] = 0.85
        bm.to_mesh(obj.data); bm.free()
    m = obj.modifiers.new('Subdivision', 'SUBSURF')
    m.levels, m.render_levels = view, render
    return obj


def cut(obj, cutter, operation='DIFFERENCE'):
    """Boolean. It is placed above any bevel already on the object, so the bevel rounds the cut edge. On an object without one, follow
    it with bevel(): the cut edge is razor sharp otherwise."""
    m = obj.modifiers.new('Boolean', 'BOOLEAN')
    m.object, m.operation, m.solver = cutter, operation, 'EXACT'
    first = next((i for i, x in enumerate(obj.modifiers) if x.type in {'BEVEL', 'WEIGHTED_NORMAL', 'SUBSURF'}), None)
    if first is not None and first < len(obj.modifiers) - 1:          # cut first, so that an existing bevel rounds the new edge too
        obj.modifiers.move(len(obj.modifiers) - 1, first)
    cutter.hide_render, cutter.display_type = True, 'WIRE'
    cutter.hide_set(True)
    return obj


def bake(obj):
    """Apply all modifiers, by replacing the mesh with the evaluated one."""
    dg = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    obj.modifiers.clear()
    obj.data = mesh
    return obj


# ------------------------------------------------------------------ primitives worth using
def box(name, size, at=(0, 0, 0), round=None, segments=3, material=None):
    """A box with rounded edges. round defaults to 4 % of the smallest side."""
    x, y, z = (s / 2 for s in size)
    v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    obj = add(name, v, f, material=material)
    obj.location = at
    r = min(size) * 0.04 if round is None else round
    return bevel(obj, r, segments) if r else obj


def lathe(name, profile, at=(0, 0, 0), segments=64, wobble=0.0, seed=0, material=None):
    """Spin a (radius, height) outline round the Z axis: cups, bottles, lamps, plates, wheels, columns. Start and end at radius 0 to
    close it. Two points close together make a tight edge; wobble (0.01 = 1 %) makes it look thrown by hand."""
    rnd = random.Random(seed)
    phase = [rnd.uniform(0, 6.28) for _ in range(3)]
    verts, rings = [], []
    for r, z in profile:
        if r <= 1e-6:
            rings.append([len(verts)]); verts.append((0, 0, z)); continue
        ring = []
        for k in range(segments):
            a = 2 * math.pi * k / segments
            m = 1 + wobble * (math.sin(2 * a + phase[0] + z * 9) + 0.5 * math.sin(3 * a + phase[1]) + 0.35 * math.sin(5 * a + phase[2]))
            ring.append(len(verts)); verts.append((r * m * math.cos(a), r * m * math.sin(a), z))
        rings.append(ring)
    faces = []
    for a, b in zip(rings, rings[1:]):
        for k in range(segments):
            k2 = (k + 1) % segments
            if len(a) == 1 and len(b) == 1: continue
            if len(a) == 1: faces.append((a[0], b[k2], b[k]))
            elif len(b) == 1: faces.append((a[k], a[k2], b[0]))
            else: faces.append((a[k], a[k2], b[k2], b[k]))
    obj = add(name, verts, faces, material=material)
    _outward(obj)
    obj.location = at
    return smooth_by_angle(obj, 50)


def spline(points, steps=6, closed=False):
    """A smooth line through the points (Catmull-Rom)."""
    p = [Vector(q) for q in points]
    n, out = len(p), []
    for i in range(n if closed else n - 1):
        a, b, c, d = (p[(i + j) % n] for j in (-1, 0, 1, 2)) if closed else (p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, n - 1)])
        for s in range(steps):
            t = s / steps
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out if closed else out + [p[-1]]


def tube(name, points, radii, segments=16, flat=1.0, face=None, steps=6, closed=False, material=None):
    """A tube through points with a radius at each: stems, arms, tails, cables, handles, locks of hair, drips. `flat` below 1 squashes it
    into a ribbon, and `face` is the direction the flat side faces. End radii near 0 make a point; otherwise the ends are domed."""
    radii = list(radii) if hasattr(radii, '__len__') else [radii] * len(points)
    line = spline(points, steps, closed)
    m = len(line)
    def rad(i):
        t = i / (m if closed else m - 1) * (len(radii) - (0 if closed else 1))
        k = int(t)
        a, b = radii[k % len(radii)], radii[(k + 1) % len(radii)] if closed else radii[min(k + 1, len(radii) - 1)]
        u = t - k
        return a + (b - a) * u * u * (3 - 2 * u)
    rows = [(line[i], rad(i)) for i in range(m)]
    if not closed:                                    # round the ends off
        for end, sign in ((0, -1), (-1, 1)):
            p, r = rows[end]
            q = rows[1 if end == 0 else -2][0]
            d = (p - q).normalized() * r * min(1.0, flat + 0.3)
            dome = [(p + d * math.sin(t), r * math.cos(t)) for t in (0.5, 0.95, 1.3)]
            rows = [(c, s) for c, s in reversed(dome)] + rows if end == 0 else rows + dome
    verts, faces, n = [], [], len(rows)
    up = Vector(face).normalized() if face else None
    prev = None
    for i, (c, r) in enumerate(rows):
        tan = (rows[(i + 1) % n if closed else min(i + 1, n - 1)][0] - rows[(i - 1) % n if closed else max(i - 1, 0)][0]).normalized()
        if up is not None and abs(tan.dot(up)) < 0.995:
            normal = (up - tan * up.dot(tan)).normalized()
            if prev is not None and normal.dot(prev) < 0: normal = -normal      # where the path turns past `face` the frame would flip and wring the tube
        elif prev is None:
            normal = tan.orthogonal().normalized()
        else:
            normal = (prev - tan * prev.dot(tan)).normalized()
        prev = normal
        side = tan.cross(normal)
        for k in range(segments):
            a = 2 * math.pi * k / segments
            verts.append(c + side * math.cos(a) * r + normal * math.sin(a) * r * flat)
    for i in range(n if closed else n - 1):
        for k in range(segments):
            a, b = i * segments, ((i + 1) % n) * segments
            faces.append((a + k, a + (k + 1) % segments, b + (k + 1) % segments, b + k))
    if not closed:
        faces += [tuple(range(segments - 1, -1, -1)), tuple(range((n - 1) * segments, n * segments))]
    obj = add(name, verts, faces, material=material)
    _outward(obj)
    return obj


def blob(name, balls, voxel=None, smooth=8, material=None):
    """Organic volume from overlapping balls [(centre, radius or (rx, ry, rz)), ...] fused into one skin, like pressing clay together:
    bodies, heads with snouts, rocks, clouds, dough. Build the big masses here first, then add detail as separate parts."""
    U, V = 28, 16                                     # one ball, copied: far quicker than making each with an operator
    ball = [(0, 0, 1)] + [(math.sin(math.pi * i / V) * math.cos(2 * math.pi * j / U), math.sin(math.pi * i / V) * math.sin(2 * math.pi * j / U), math.cos(math.pi * i / V)) for i in range(1, V) for j in range(U)] + [(0, 0, -1)]
    at = lambda i, j: 1 + (i - 1) * U + j % U
    skin = [(0, at(1, j), at(1, j + 1)) for j in range(U)] + [(at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)) for i in range(1, V - 1) for j in range(U)] + [(at(V - 1, j), len(ball) - 1, at(V - 1, j + 1)) for j in range(U)]
    verts, faces = [], []
    for c, r in balls:
        r, k = (r, r, r) if isinstance(r, (int, float)) else r, len(verts)
        verts += [(c[0] + x * r[0], c[1] + y * r[1], c[2] + z * r[2]) for x, y, z in ball]
        faces += [tuple(k + q for q in f) for f in skin]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    m = obj.modifiers.new('Fuse', 'REMESH')
    m.mode, m.voxel_size, m.use_smooth_shade = 'VOXEL', voxel or max(obj.dimensions) / 60 or 0.02, True
    s = obj.modifiers.new('Smooth', 'SMOOTH')
    s.factor, s.iterations = 0.5, smooth
    bpy.context.view_layer.update()
    bake(obj)
    obj.data.polygons.foreach_set('use_smooth', [True] * len(obj.data.polygons))
    if material:
        obj.data.materials.clear(); obj.data.materials.append(material)
    return obj


def cloth_ring(name, rings, folds=9, depth=0.05, thickness=0.004, segments=96, material=None):
    """Hanging cloth from (height, radius) rings, top to bottom, with folds that deepen toward the hem: skirts, curtains, tablecloths."""
    verts, faces, n = [], [], len(rings)
    for i, (z, r) in enumerate(rings):
        u = i / (n - 1)
        for k in range(segments):
            a = 2 * math.pi * k / segments
            m = 1 + depth * u ** 1.5 * (math.cos(folds * a) + 0.35 * math.cos((folds * 2 + 1) * a + 1.3))
            verts.append((r * m * math.cos(a), r * m * math.sin(a), z))
    for i in range(n - 1):
        for k in range(segments):
            k2 = (k + 1) % segments
            faces.append((i * segments + k, (i + 1) * segments + k, (i + 1) * segments + k2, i * segments + k2))
    obj = add(name, verts, faces, material=material)
    return solidify(obj, thickness, 1)


def leaf(name, length, width, bend=0.25, cup=0.15, segments=10, material=None):
    """A leaf or petal lying along +Y from the origin, with a fold down the middle and a droop."""
    verts, faces = [], []
    for i in range(segments + 1):
        u = i / segments
        w = width / 2 * math.sin(math.pi * u ** 0.75) ** 0.8 if 0 < u < 1 else 0.0006
        z = -bend * length * u * u + bend * length * 0.5 * u
        for x in (-1, -0.5, 0, 0.5, 1):
            verts.append((x * w, u * length, z + cup * w * abs(x) * 1.2))
    for i in range(segments):
        for k in range(4):
            a = i * 5 + k
            faces.append((a, a + 1, a + 6, a + 5))
    obj = add(name, verts, faces, material=material)
    return solidify(obj, length * 0.006, 0)


def tufts(obj, length, tip=0.6, lean=None, where=None, segments=2, jitter=0.25, seed=0, name=None, material=None, clear=False, trim=None, stray=0.0):
    """Wool, fur or feathers as real shape, so that the outline is woolly too: every face of `obj`, as its modifiers leave it, is drawn out into one tuft. The mesh it
    grows on is the budget: a face becomes 4 * segments + 1 quads, all in one closed skin without loose cards or hidden faces; the last of two or more segments
    rounds the end off, and 1 makes a square peg, for far away or for tips drawn to a point. length: in metres in the world, whatever
    the object's scale. tip: how wide the end is against its root (0.8 cut wool, 0.3 pointed fur). lean: a direction to lie toward, longer = flatter ((0, 0, -0.8) hangs a
    little), or a function of the middle of a face. where: a function of (middle, normal) of a face that gives 0 (stays bare) to 1 (full length). Directions, middles
    and normals are the world's. jitter: how unlike each other they are, from 0 to below 1. segments: a whole number.
    trim: a function of (end, root) of each edge along a strand's side that gives the point where that side is cut off, as scissors cut wool to one outline; a side
    that was cut runs straight from its root to that point, which lies in front of the face it grows on.
    stray: 0 to 1, how far the roots wander on the skin (up to a third of the way to a neighbour), so that a mesh of rings or a grid does not
    show as rows. A root stays on the faces round its point, so never on the far side of a thin wall. Rims of open sheets, sharp edges (folds over 30 degrees) and
    points with only bare faces round them stay; it says so when sharp edges hold a quarter of the points or more.
    clear: tufts that lean, stand close in a hollow or differ much (jitter over 0.3) pass through each other. True takes out one of each such pair until none
    does, in every way that a file may cut the bent quads, leaves slivers of faces bare too, and says how many are gone. It costs a search or more of the whole mesh.
    Material slots, UV maps, colour attributes and vertex groups come along (material= puts one material on everything), and so do an Armature modifier and the parent;
    shape keys and other attributes do not. Keep this as the light mesh and bake it from round_tufts(it): a normal map alone cannot change an outline. Returns a new object."""
    if not 0 < length < math.inf or not isinstance(segments, int) or segments < 1 or not 0 < tip < math.inf or not 0 <= jitter < 1 or not 0 <= stray <= 1: raise ValueError(f'tufts needs a length and a tip above 0, a whole number of segments from 1, a jitter from 0 to below 1 and a stray from 0 to 1 (got length {length}, tip {tip}, segments {segments}, jitter {jitter}, stray {stray})')
    rigs = [(m, m.show_viewport) for m in obj.modifiers if m.type == 'ARMATURE']; root_of = bpy.context.scene.collection.objects; guest = obj.name not in bpy.context.view_layer.objects and obj.name not in root_of; me = None
    try:
        if guest: root_of.link(obj)                                              # Blender works out place and shape only of what is in the scene
        for m, _ in rigs: m.show_viewport = False                                 # the pose is not part of the shape: the modifier goes along instead
        dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)      # this also tells Blender where a freshly moved object is
        M = obj.matrix_world.copy()
        if abs(M.determinant()) < 1e-18: raise ValueError(f'{obj.name} is scaled to nothing along one axis: no tuft can grow on it')
        turn = M.inverted().to_3x3().transposed()
        if stray:
            grows = None if where is None else {i for p in me.polygons if (where(sum((M @ me.vertices[i].co for i in p.vertices), Vector()) / p.loop_total, (turn @ p.normal).normalized()) or 0) > 0 for i in p.vertices}
            _stray(me, stray, seed, grows, name or obj.name)
        co = [M @ v.co for v in me.vertices]; plan = []
        for p in me.polygons:
            mid, n = sum((co[i] for i in p.vertices), Vector()) / p.loop_total, (turn @ p.normal).normalized(); k = 1.0 if where is None else where(mid, n)
            if k is None: raise ValueError(f'where= gave no number for the face at {tuple(round(x, 3) for x in mid)}: it returns 0 (bare) to 1 (full length)')
            if not math.isfinite(k): raise ValueError(f'where= gave {k} for the face at {tuple(round(x, 3) for x in mid)}: it returns 0 (bare) to 1 (full length)')
            k = max(0.0, min(1.0, k)); bend = Vector(lean(mid) if callable(lean) else lean or (0, 0, 0)) if k else None
            if k and not (len(bend) == 3 and all(math.isfinite(x) for x in bend)): raise ValueError(f'lean= is a direction of three numbers, not {tuple(bend)} at {tuple(round(x, 3) for x in mid)}')
            plan.append((mid, n, k, bend))
        bare = set()
        if clear:
            usual = sorted(p.area for p in me.polygons)[len(me.polygons) // 2]; bare = {p.index for p, (_, _, k, _) in zip(me.polygons, plan) if p.area < 0.15 * usual or k < 0.1}      # nothing grows on a sliver
            wanted = sum(k > 0 for _, _, k, _ in plan)
        while True:
            g = _grow(me, co, plan, bare, length, tip, segments, jitter, seed, trim)
            if not clear: break
            hits, near = set(), set()
            found = {g['of'][i] for i in _crossing(g['verts'], g['faces'])}
            for q in sorted(found - bare):      # one of two neighbours is enough
                if not near & set(me.polygons[q].vertices): hits.add(q); near |= set(me.polygons[q].vertices)
            if not hits:
                if found: print(f'{name or obj.name}: {len(found)} bare faces of the skin itself still pass through each other. Smooth it there first: no tuft is to blame')
                break
            bare |= hits
        return _dressed(obj, me, M, g, rigs, name or obj.name + ' tufts', material, segments)
    finally:
        for m, on in rigs: m.show_viewport = on
        if guest: root_of.unlink(obj)
        if me: bpy.data.meshes.remove(me)
        if clear and me and 'g' in locals() and (gone := wanted - g['count']): print(f'{name or obj.name}: {g["count"]} tufts; {gone} left out, because they would pass through a neighbour or stand on a sliver of a face')


def _stray(me, much, seed, grows=None, label='tufts'):
    """Moves the points of a mesh about on its own surface, by up to `much` of a third of their shortest edge. A point goes no further than the faces round it: the
    nearest place of the whole mesh can be the other side of a thin wall. Rims of open sheets, points on a sharp edge and points outside `grows` stay."""
    rnd = random.Random(seed); bm = bmesh.new(); bm.from_mesh(me); bm.normal_update(); moves, held = [], 0
    for v in bm.verts:
        draw = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))
        if v.is_boundary or not v.link_faces or (grows is not None and v.index not in grows): continue
        if any(len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(30) for e in v.link_edges): held += 1; continue
        most = much * min(e.calc_length() for e in v.link_edges) / 3; way = (draw - v.normal * draw.dot(v.normal)) * most      # by `most`, so that the units do not matter
        if way.length:
            ring = [[x.co.copy() for x in f.verts] for f in v.link_faces]; at = [c for f in ring for c in f]; start = [sum(map(len, ring[:i])) for i in range(len(ring))]
            near = BVHTree.FromPolygons(at, [list(range(i, i + len(f))) for i, f in zip(start, ring)])
            moves.append((v, near.find_nearest(v.co + way * min(1.0, most / way.length))[0]))
    import mesh_check
    bm.to_mesh(me); before = set(mesh_check.crossing(me)); home = {v.index: v.co.copy() for v, _ in moves}
    for v, to in moves: v.co = to
    bm.to_mesh(me)
    while bad := set(mesh_check.crossing(me)) - before:      # a wall thinner than its facets are deep: a point along a facet dips through the other side
        bm.faces.ensure_lookup_table(); back = [v for i in bad for v in bm.faces[i].verts if v.index in home]
        if not back: break
        for v in back:
            if v.index in home: v.co = home.pop(v.index)
        bm.to_mesh(me)
    if held and held * 3 >= len(home): print(f'{label}: {held} points sit on a sharp edge (a fold over 30 degrees) and stayed, {len(home)} strayed. A finer or rounder skin strays more')
    elif len(home) < len(moves): print(f'{label}: {len(moves) - len(home)} points stayed, because moved they took the skin through itself; {len(home)} strayed')
    bm.free(); me.update()


def _grow(me, co, plan, bare, length, tip, segments, jitter, seed, trim=None):
    """The points and faces of tufts(), and for each face, point and corner what it came from."""
    rnd = random.Random(seed); verts, faces, of, count = [c.copy() for c in co], [], [], 0
    root, level, corner, roots, ends = list(range(len(co))), [0] * len(co), [], set(), set(); uvs = [(l.name, [d.uv.copy() for d in l.data], []) for l in me.uv_layers]
    for p, (mid, n, k, bend) in zip(me.polygons, plan):
        ring = list(p.vertices); L = list(p.loop_indices); c = len(ring); roots.update(tuple(sorted((ring[i - 1], ring[i]))) for i in range(c))
        turned, longer = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))), rnd.uniform(-1, 1)      # drawn for bare faces too: one tuft less leaves the others as they are
        if p.index in bare or k * length <= 1e-9:
            faces.append(tuple(ring)); of.append(p.index); corner += L
            for _, was, now in uvs: now += [was[l] for l in L]
            continue
        wide = min((co[ring[i]] - co[ring[i - 1]]).length for i in range(c)); loose = jitter * 0.15 * min(1.0, 4.2 * wide / (length * k)); count += 1      # the narrower for its length, the less it may turn
        way = n + bend + turned * loose
        if way.dot(n) < 0.25: way += n * (0.25 - way.dot(n))                  # never back into the skin it grows from
        way = way.normalized() * length * k * (1 + jitter * longer); end = 1 + (tip - 1) * k; shares = [1.0]
        shares += [(1 + (end - 1) * (t := s / segments if segments == 1 else 1.0 if s == segments else 0.86 * s / (segments - 1))) * (1 - 0.45 * k * (s == segments > 1)) for s in range(1, segments + 1)]      # with two or more, the last one rounds the end off
        steps = [1.0 if s == segments else 0.86 * s / (segments - 1) if segments > 1 else s / segments for s in range(segments + 1)]
        tips, cuts = {}, {}
        for i in p.vertices:
            tips[i] = mid + (co[i] - mid) * shares[-1] + way
            if trim:
                got = trim(tips[i].copy(), co[i].copy())
                try: got = Vector(got); ok = len(got) == 3 and all(math.isfinite(x) for x in got) and (got - co[i]).length > 1e-9 * length
                except (TypeError, ValueError): ok = False
                if not ok: raise ValueError(f'trim= gave no point for the end at {tuple(round(x, 3) for x in tips[i])}: it returns where the strand is cut off, three numbers away from its root')
                if (got - tips[i]).length > 1e-9 * length:
                    if (got - co[i]).dot(n) <= 0: raise ValueError(f'trim= cut behind the face the strand grows on, at {tuple(round(x, 3) for x in got)}: the strand would grow inward')
                    cuts[i] = got
        for s in range(1, segments + 1):
            new = [len(verts) + i for i in range(c)]
            for i in p.vertices:
                q = co[i].lerp(cuts[i], steps[s]) if i in cuts else mid + (co[i] - mid) * shares[s] + way * steps[s]
                verts.append(q); root.append(i); level.append(s)
            for i in range(c): j = i - c + 1; faces.append((ring[i], ring[j], new[j], new[i])); corner += (L[i], L[j], L[j], L[i])
            ring = new
        faces.append(tuple(ring)); corner += L; of += [p.index] * (c * segments + 1); ends.update(tuple(sorted((ring[i - 1], ring[i]))) for i in range(c))
        for _, was, now in uvs:                                                # seen from above: rings round the middle of the face, so nothing overlaps
            here = [was[l] for l in L]; m_ = sum(here, Vector((0, 0))) / c; at = lambda i, w: m_ + (here[i] - m_) * w
            now += [x for a, z in zip(shares, shares[1:]) for i in range(c) for x in (at(i, a), at(i - c + 1, a), at(i - c + 1, z), at(i, z))] + [at(i, shares[-1]) for i in range(c)]
    return dict(verts=verts, faces=faces, of=of, root=root, level=level, corner=corner, roots=roots, ends=ends, uvs=uvs, count=count)


def _crossing(verts, faces):
    """The numbers of the faces that pass through another one, in one of the ways that a file may cut the bent quads."""
    import mesh_check
    me = bpy.data.meshes.new('crossing')
    try: me.from_pydata([v[:] for v in verts], [], faces); return mesh_check.crossing(me)
    finally: bpy.data.meshes.remove(me)


def _dressed(obj, me, M, g, rigs, name, material, segments):
    """The object of tufts(), with everything that the one it grew on had."""
    back = M.inverted(); out = add(name, [back @ v for v in g['verts']], g['faces']); data = out.data
    for m in [material] if material else [s.material for s in obj.material_slots] or list(me.materials): data.materials.append(m)
    if not material: data.polygons.foreach_set('material_index', [me.polygons[i].material_index for i in g['of']])
    for nm, _, now in g['uvs']: data.uv_layers.new(name=nm).data.foreach_set('uv', [x for uv in now for x in uv])
    for a in me.color_attributes:
        was = [tuple(x.color) for x in a.data]; b_ = data.color_attributes.new(a.name, a.data_type, a.domain); b_.data.foreach_set('color', [x for i in (g['root'] if a.domain == 'POINT' else g['corner']) for x in was[i]])
    if me.color_attributes: data.color_attributes.active_color_index, data.color_attributes.render_color_index = me.color_attributes.active_color_index, me.color_attributes.render_color_index
    for v in obj.vertex_groups: out.vertex_groups.new(name=v.name)
    if len(obj.vertex_groups):
        for i, r in enumerate(g['root']):
            for w in me.vertices[r].groups: out.vertex_groups[w.group].add([i], w.weight, 'REPLACE')
    out.parent, out.parent_type, out.parent_bone = obj.parent, obj.parent_type, obj.parent_bone; out.matrix_world = M
    for m, on in rigs: c = out.modifiers.new(m.name, 'ARMATURE'); c.object, c.use_vertex_groups, c.use_bone_envelopes, c.use_deform_preserve_volume, c.show_viewport = m.object, m.use_vertex_groups, m.use_bone_envelopes, m.use_deform_preserve_volume, on
    data.attributes.new('tuft ring', 'INT', 'POINT').data.foreach_set('value', g['level'])      # how many rings above the skin: round_tufts finds the rings by it, and no transform makes it stale
    data.attributes.new('crease_edge', 'FLOAT', 'EDGE').data.foreach_set('value', [1.0] * len(data.edges))      # the light mesh has these edges on purpose; a round copy lets go of all but the roots
    held = data.attributes.new('tuft edge', 'FLOAT', 'EDGE'); held.data.foreach_set('value', [1.0 if (key := tuple(sorted(e.vertices))) in g['roots'] else 0.6 if segments == 1 and key in g['ends'] else 0.0 for e in data.edges])
    data.update(); return out


def round_tufts(obj, levels=2, swell=0.3, name=None):
    """The detailed copy of what tufts() or pompom() made: every tuft a round strand with a soft end, for bake_hero_asset(parts, out, low={this: obj}). The light mesh
    has four sides to a tuft; rounding alone would shrink the strand inside them and the bake would miss it, so it is swelled first: swell is how much, and never
    wider than the root, or neighbours touch (tried on bobbles of 1 to 5 segments: none do up to a jitter of 0.3, a few from 0.45 on). Square pegs of one segment with wide ends, a pompom()'s among them, still miss up to 2 rays of 100
    in the bake; a plain copy misses none and looks square."""
    import numpy as np
    if any(obj.data.attributes.get(k) is None for k in ('tuft ring', 'tuft edge')): raise ValueError(f'{obj.name} was not made by tufts() or pompom(), or its tufts were lost on the way')
    out = obj.copy(); out.data = obj.data.copy(); out.name = name or obj.name + ' round'; out.modifiers.clear(); bpy.context.scene.collection.objects.link(out); me = out.data; n = len(me.vertices)
    def read(data, what, size, kind): a = np.empty(len(data) * size, kind); data.foreach_get(what, a); return a.reshape(-1, size) if size > 1 else a
    co, E, ring = read(me.vertices, 'co', 3, 'f4').astype('f8'), read(me.edges, 'vertices', 2, 'i4'), read(me.attributes['tuft ring'].data, 'value', 1, 'i4'); a, z = ring[E].T
    E = np.where((a > z)[:, None], E[:, ::-1], E); a, z = ring[E].T; round_, up = E[(a == z) & (a > 0)], E[z == a + 1]      # edges round a strand, and edges along it from below to above
    of = np.arange(n)
    while True:                                                                  # every ring gets the number of its first point
        was = of.copy(); np.minimum.at(of, round_[:, 0], was[round_[:, 1]]); np.minimum.at(of, round_[:, 1], was[round_[:, 0]])
        if (of == was).all(): break
    size = np.bincount(of, minlength=n)[:, None]; middle = lambda q: (np.stack([np.bincount(of, q[:, i], n) for i in range(3)], 1) / np.maximum(size, 1))[of]
    below = np.arange(n); below[up[:, 1]] = up[:, 0]; foot = below.copy()
    for _ in range(int(ring.max(initial=0))): foot = below[foot]
    mid = middle(co); arm = co - mid; far = lambda q: np.linalg.norm(q, axis=1, keepdims=True); wide = far(co[foot] - middle(co[foot])); share = far(arm) / np.maximum(wide, 1e-30)
    way = mid - middle(co[below]); last = np.ones(n, bool); last[up[:, 0]] = False; way *= last[:, None] / np.maximum(far(way), 1e-30)
    more = np.maximum(share, np.minimum(share * (1 + swell), np.where((share > 1) & (ring.max(initial=0) == 1), share * (1 + swell), 0.95))) / np.maximum(share, 1e-30) - 1      # a strand that widens has room at its end
    new = co + (ring > 0)[:, None] * (arm * more + way * far(arm) * 0.5 * swell); me.vertices.foreach_set('co', new.astype('f4').ravel())
    me.attributes['crease_edge'].data.foreach_set('value', read(me.attributes['tuft edge'].data, 'value', 1, 'f4')); me.update(); subdivide(out, levels, levels); return bake(out)


def pompom(name, radius, count=500, length=None, at=(0, 0, 0), tip=None, jitter=0.2, segments=1, seed=0, material=None, fill=None):
    """A bobble of cut wool: about `count` strands (in steps of 6, from 24) from a ball without rows or corners, 4 * segments + 1 quads each, every one cut off on
    one round outline, a little unevenly as scissors leave it. radius: to that outline. length: of the strands, a tenth of the radius or more (default: 0.55 of it).
    With one segment the ends widen so that together they cover `fill` squared of the outline (0.5 unless said, 0.1 to 0.8), and the gaps between them make it read
    as yarn; beyond 0.8 neighbours collide. tip= sets the end against the root by hand instead, with one segment up to where it would fill 0.8; fill= is refused
    beside it, and with two segments or more, where it says nothing. jitter: how unlike the strands are, in where they stand and in how
    unevenly they are cut; from about 0.5 on a strand or a few may be left out, as they would pass through a neighbour. The detailed model is round_tufts(it),
    and a bake of it may leave 2 pixels in 100 empty. segments=2 and more round the ends: fur more than cut yarn."""
    if length is None: length = radius * 0.55
    if not 0.1 * radius <= length < radius: raise ValueError(f'a pompom needs a radius above 0 and tufts from a tenth of it to less than it (got radius {radius}, length {length})')
    if count < 24: raise ValueError(f'a pompom has 24 tufts or more, not {count}: fewer do not make a ball')
    if not 0 <= jitter < 1: raise ValueError(f'a jitter goes from 0 to below 1, not {jitter}')
    if fill is not None and (tip is not None or segments != 1): raise ValueError(f'fill= sets the ends of strands of one segment that have no tip= of their own (got fill {fill}, tip {tip}, segments {segments})')
    if fill is None: fill = 0.5
    if not 0.1 <= fill <= 0.8: raise ValueError(f'fill goes from 0.1 to 0.8, not {fill}')
    if tip is not None and segments == 1 and not tip * (radius - length) / radius <= 0.8 + 1e-9: raise ValueError(f'tip={tip} makes the ends wider than their places: up to {0.8 * radius / (radius - length):.2f} at this length, or neighbours pass through each other')
    k = round(count / 6) + 2; r = radius - length; rnd = random.Random(seed); bm = bmesh.new()      # k points make 2 * k - 4 triangles, and each triangle three quads
    for i in range(k):
        z = 1 - (2 * i + 1) / k; a = i * math.pi * (3 - math.sqrt(5)); q = Vector((math.cos(a) * math.sqrt(1 - z * z), math.sin(a) * math.sqrt(1 - z * z), z))      # an even spiral, as in a sunflower
        bm.verts.new((q + Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))) * jitter / math.sqrt(k)).normalized())
    bmesh.ops.convex_hull(bm, input=bm.verts[:]); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.verts.ensure_lookup_table(); bm.verts.index_update()
    verts, faces, half = [v.co.normalized() * r for v in bm.verts], [], {}
    def put(q): verts.append(q.normalized() * r); return len(verts) - 1
    for f in bm.faces:
        v = [x.index for x in f.verts]; c = [x.co for x in f.verts]
        if (c[1] - c[0]).cross(c[2] - c[0]).dot(c[0]) < 0: v.reverse()
        m = put(sum(c, Vector())); e = [half[key] if (key := tuple(sorted((v[i], v[i - 2])))) in half else half.setdefault(key, put(verts[v[i]] + verts[v[i - 2]])) for i in range(3)]
        faces += [(v[i], e[i], m, e[i - 1]) for i in range(3)]
    bm.free(); ball = add(name + ' core', verts, faces)
    uneven = min(jitter * 0.5, 0.4) * length / radius          # never down to the root
    def cut(q, root):                                     # where the side of the strand, from its root through q, leaves the outline
        far = radius * (1 - uneven * abs(noise.noise(q / radius * 9 + Vector((seed, 0, 0))))); way = q - root; a = way.length_squared; h = root.dot(way)
        return root + way * ((math.sqrt(h * h + a * (far * far - root.length_squared)) - h) / a)
    # straight out (lean): the faces of the ball are skewed, and strands along their normals run into each other. No jitter here: the cut makes the strands unlike
    try: out = tufts(ball, length, tip if tip is not None else fill * radius / r if segments == 1 else 0.75, segments=segments, jitter=0.0, seed=seed, name=name, material=material, clear=True, trim=cut, lean=lambda mid: mid.normalized() * 40)

    finally: me = ball.data; bpy.data.objects.remove(ball); bpy.data.meshes.remove(me)
    out.location = at; return out


# ------------------------------------------------------------------ life
def roughen(obj, amount, scale=1.0, seed=0, octaves=3):
    """Push the surface in and out with smooth noise. Tiny amounts (0.5 to 2 % of the size) take the computer-perfect look off."""
    off = Vector((seed * 13.7, seed * 7.1, seed * 3.3))
    mesh = obj.data
    normals = [v.normal.copy() for v in mesh.vertices]
    for v, n in zip(mesh.vertices, normals):
        v.co += n * amount * noise.fractal(v.co * scale + off, 1.0, 2.0, octaves)
    mesh.update()
    return obj


def bend(obj, degrees, axis='Z', along='X'):
    m = obj.modifiers.new('Bend', 'SIMPLE_DEFORM')
    m.deform_method, m.angle, m.deform_axis = 'BEND', math.radians(degrees), axis
    return obj


def scatter(name, sources, surface, count, spacing=0.0, scale=(0.8, 1.2), up=0.0, tilt=8, seed=1, where=None, sink=0.0):
    """Instances of `sources` over a mesh, evenly spread with no two closer than `spacing`. `up` 0 follows the surface, 1 stands straight.
    `where(point, normal)` returns a chance from 0 to 1, for bare patches and clusters. Instances share mesh data, so thousands are cheap."""
    rnd = random.Random(seed)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = surface.evaluated_get(dg)
    mesh = ev.to_mesh(); mesh.calc_loop_triangles()
    M = surface.matrix_world
    tris = [[M @ mesh.vertices[i].co for i in t.vertices] for t in mesh.loop_triangles]
    ev.to_mesh_clear()
    areas = [((b - a).cross(c - a)).length / 2 for a, b, c in tris]
    total, acc, cum = sum(areas), 0, []
    for x in areas:
        acc += x; cum.append(acc)
    import bisect
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    placed, tries = [], 0
    while len(placed) < count and tries < count * 40:
        tries += 1
        a, b, c = tris[min(bisect.bisect(cum, rnd.uniform(0, total)), len(tris) - 1)]
        r1, r2 = math.sqrt(rnd.random()), rnd.random()
        p = a * (1 - r1) + b * r1 * (1 - r2) + c * r1 * r2
        n = (b - a).cross(c - a).normalized()
        if where and rnd.random() > where(p, n): continue
        if spacing and any((p - q).length_squared < spacing * spacing for q in placed): continue
        placed.append(p)
        src = rnd.choice(sources)
        o = bpy.data.objects.new(f'{name}.{len(placed):04d}', src.data)
        for m in src.modifiers:                         # carry simple modifiers over
            if m.type in {'SUBSURF', 'SOLIDIFY', 'BEVEL'}:
                k = o.modifiers.new(m.name, m.type)
                for prop in ('levels', 'render_levels', 'thickness', 'offset', 'width', 'segments'):
                    if hasattr(m, prop): setattr(k, prop, getattr(m, prop))
        col.objects.link(o)
        axis = n.lerp(Vector((0, 0, 1)), up).normalized()
        q = Vector((0, 0, 1)).rotation_difference(axis) @ Quaternion((0, 0, 1), rnd.uniform(0, 6.283))
        q = q @ Quaternion((1, 0, 0), math.radians(rnd.gauss(0, tilt)))
        s = rnd.uniform(*scale)
        o.matrix_world = Matrix.Translation(p - n * sink) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((s, s, s, 1)) @ Matrix.Diagonal((*src.scale, 1))
    return col


def _outward(obj):
    bm = bmesh.new(); bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()


def group(name, objects, at=None):
    """Parent parts to one empty so they move together, keeping them where they are."""
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    if at: e.location = at
    bpy.context.view_layer.update()
    for o in objects:
        if o.parent is None:
            o.parent = e; o.matrix_parent_inverse = e.matrix_world.inverted()
    return e


def split(obj, names=None):
    """Take a model that was joined, or arrived as one object, apart: every material, and inside it every loose piece, becomes an object of its
    own, called after the object, its material and a number. names: {material name: part name} for better ones. The object is replaced; its
    modifiers go with every part, and what was parented to it goes to the nearest one. Returns the parts, the largest first. A skin that is one piece with one material stays whole: where an
    eye or a sleeve ends in it is a thing to see, not to compute, so give those faces their material first."""
    import mesh_check
    bm = bmesh.new(); bm.from_mesh(obj.data); out = []; groups = {}; bpy.context.view_layer.update()
    for piece in mesh_check.face_islands(bm, same=lambda f, g: f.material_index == g.material_index): groups.setdefault(piece[0].material_index, []).append([f.index for f in piece])
    bm.free()
    if sum(map(len, groups.values())) < 2: return [obj]
    for i, pieces in groups.items():
        m = obj.material_slots[i].material if i < len(obj.material_slots) else None; kind = (names or {}).get(m.name if m else '') or (m.name if m else 'plain')
        for k, piece in enumerate(sorted(pieces, key=len, reverse=True)):
            keep = set(piece); c = obj.copy(); c.data = obj.data.copy(); c.name = f'{obj.name} {kind}' + (f'.{k:02}' if len(pieces) > 1 else '')
            for col in obj.users_collection or [bpy.context.scene.collection]: col.objects.link(c)
            b = bmesh.new(); b.from_mesh(c.data); bmesh.ops.delete(b, geom=[f for f in b.faces if f.index not in keep], context='FACES'); b.to_mesh(c.data); b.free()
            c.data.materials.clear(); c.data.materials.append(m); c.data.polygons.foreach_set('material_index', [0] * len(c.data.polygons)); out.append(c)
    out.sort(key=lambda o: -len(o.data.polygons)); bpy.context.view_layer.update()
    trees = [BVHTree.FromPolygons([v.co for v in o.data.vertices], [p.vertices for p in o.data.polygons]) for o in out] if obj.children else []       # of the mesh itself: a hidden object has no evaluated one
    for child in list(obj.children):                        # what hangs on it goes to the part that is nearest, and stays where it is
        place = child.matrix_world.copy(); at = obj.matrix_world.inverted() @ place.translation; near = min(range(len(out)), key=lambda i: trees[i].find_nearest(at)[3])
        child.parent, child.parent_type = out[near], 'OBJECT'; child.matrix_world = place
    bpy.data.objects.remove(obj); return out


# ------------------------------------------------------------------ node groups that ship with Blender
# Blender 5 releases differ here. The node groups that come with Blender (hair, scatter, curve to tube) change the names of their
# inputs from one release to the next, and from 5.2 a modifier's inputs are no longer kept at modifier[identifier]. These functions are
# the one place that knows; anything that drives a node group through a modifier goes through them. They never guess: a name that
# fits two inputs, a value of the wrong type and a menu choice that does not exist are errors on every release, although Blender
# itself lets some of them through (5.0 takes an object for a material and any number for a menu; 5.2 takes True for a number).

def bundled(name):
    """A node group that ships with Blender, such as 'Scatter on Surface', 'Generate Hair Curves' or 'Curve to Tube', loaded from
    Blender's own asset files. No extension and no download: it is in every stock Blender. Raises LookupError with the files it
    searched when this release has no group of that name."""
    import glob, os
    if name in bpy.data.node_groups: return bpy.data.node_groups[name]
    files = sorted(glob.glob(os.path.join(bpy.utils.system_resource('DATAFILES'), 'assets', 'nodes', '*.blend')))
    for f in files:
        with bpy.data.libraries.load(f) as (src, dst):
            if name in src.node_groups: dst.node_groups = [name]
        if dst.node_groups: return dst.node_groups[0]
    raise LookupError(f'Blender {bpy.app.version_string} ships no node group named "{name}" (looked in {", ".join(os.path.basename(f) for f in files) or "no asset files"})')


def _kind(item): return item.socket_type.replace('NodeSocket', '')


def group_input(group, *names, kind=None):
    """The input of a node group that carries one of these names: give every name it has had, in the order to try them, and the first
    one this release knows is used. kind ('Object', 'Geometry', 'Float', 'Bool', 'Menu' ...) is the socket type, for a group with
    two inputs of one name (Generate Hair Curves has a Surface that is geometry and a Surface that is an object).
    Raises LookupError when no input fits, naming the inputs this release does have, and when more than one fits, naming them: a
    renamed or doubled input is a clear error and never a silent choice."""
    inputs = [i for i in group.interface.items_tree if i.item_type == 'SOCKET' and i.in_out == 'INPUT']
    for n in names:
        fit = [i for i in inputs if i.name == n and (kind is None or kind.lower() == _kind(i).lower())]
        if len(fit) == 1: return fit[0]
        if fit: raise LookupError(f'the node group "{group.name}" has {len(fit)} inputs named "{n}" on Blender {bpy.app.version_string} (' + ', '.join(f'{_kind(i)}, {i.identifier}' for i in fit) + '): say which with kind=')
    asked = ' or '.join(f'"{n}"' for n in names) + (f' of kind {kind}' if kind else '')
    raise LookupError(f'the node group "{group.name}" has no input named {asked} on Blender {bpy.app.version_string}. It has: ' + ', '.join(f'{i.name} ({_kind(i)})' for i in inputs))


_DATA = {'Object': 'Object', 'Material': 'Material', 'Collection': 'Collection', 'Image': 'Image', 'Texture': 'Texture'}

def _choices(modifier, item):
    """The choices of a menu input as {name: what this Blender stores for it}."""
    if hasattr(modifier, 'properties'): return {e.identifier: e.identifier for e in getattr(modifier.properties.inputs, item.identifier).bl_rna.properties['value'].enum_items}
    return {x[0]: x[4] for x in modifier.id_properties_ui(item.identifier).as_dict().get('items', [])}


def _fit(modifier, item, value):
    """value as this input stores it, or TypeError / LookupError saying what the input takes. The same rule on every release."""
    k = _kind(item); number = isinstance(value, (int, float)) and not isinstance(value, bool)
    def no(takes): return TypeError(f'the input "{item.name}" of the node group "{modifier.node_group.name}" is of kind {k} and takes {takes}; it was given {value!r}')
    if k == 'Float':
        if not number: raise no('a number')
        return float(value)
    if k == 'Int':
        if not number or int(value) != value: raise no('a whole number')
        return int(value)
    if k == 'Bool':
        if not isinstance(value, bool): raise no('True or False')
        return value
    if k == 'String':
        if not isinstance(value, str): raise no('text')
        return value
    if k in ('Vector', 'Rotation', 'Color'):
        try: seq = [float(x) for x in value]
        except (TypeError, ValueError): raise no('a sequence of numbers') from None
        size = 4 if k == 'Color' else getattr(item, 'dimensions', 3) if k == 'Vector' else 3
        if len(seq) != size or any(isinstance(x, bool) for x in value): raise no(f'{size} numbers')
        return seq
    if k == 'Menu':
        choices = _choices(modifier, item)
        if not isinstance(value, str) or value not in choices: raise LookupError(f'the menu "{item.name}" of the node group "{modifier.node_group.name}" has no choice {value!r} on Blender {bpy.app.version_string}. It has: ' + ', '.join(choices))
        return choices[value]
    if k in _DATA:
        if value is not None and not isinstance(value, getattr(bpy.types, _DATA[k])): raise no(f'a {_DATA[k].lower()} or None')
        return value
    raise TypeError(f'the input "{item.name}" of the node group "{modifier.node_group.name}" is of kind {k}, which a modifier cannot be given as a value')


def set_input(modifier, value, *names, kind=None, optional=False):
    """Set an input of a Geometry Nodes modifier by any of the names it has had (see group_input). Returns the name that was used.
    The value must be of the input's kind: a number for Float, a whole number for Int, True or False for Bool, the name of a choice
    for a Menu, 3 numbers for a Vector or Rotation, 4 for a Color, an object for Object, and so on; anything else is a TypeError
    (LookupError for a menu choice that does not exist, naming those that do), and nothing is changed.
    optional=True: for an input only newer releases have (the hair groups' "Surface Source" from 5.2). Where it does not exist,
    nothing is set and None is returned.
    Setting an input the group does not read with the other choices as they are changes nothing and is not an error here: ask
    ignored_inputs(modifier) once everything is set."""
    try: i = group_input(modifier.node_group, *names, kind=kind)
    except LookupError:
        if optional: return None
        raise
    value = _fit(modifier, i, value)
    if hasattr(modifier, 'properties'): getattr(modifier.properties.inputs, i.identifier).value = value
    else: modifier[i.identifier] = value
    modifier.id_data.update_tag()
    return i.name


def get_input(modifier, *names, kind=None):
    """The value an input of a Geometry Nodes modifier holds now: a menu as the name of its choice, a vector or colour as a tuple."""
    i = group_input(modifier.node_group, *names, kind=kind)
    if _kind(i) == 'Geometry': raise TypeError(f'the input "{i.name}" of the node group "{modifier.node_group.name}" is geometry, which a modifier does not hold as a value')
    v = getattr(modifier.properties.inputs, i.identifier).value if hasattr(modifier, 'properties') else modifier[i.identifier]
    if _kind(i) == 'Menu' and not isinstance(v, str): v = next((name for name, stored in _choices(modifier, i).items() if stored == v), v)
    if _kind(i) in ('Vector', 'Rotation', 'Color'): v = tuple(v)
    return v


def input_path(modifier, *names, kind=None):
    """The data path of a modifier input, from its object, for keyframes and drivers:
        obj.keyframe_insert(input_path(mod, 'Density'), frame=1);  obj.driver_add(input_path(mod, 'Density'))
    The path is spelled differently from Blender 5.2 on, so an action keyed by path is not carried by hand between releases."""
    i = group_input(modifier.node_group, *names, kind=kind); at = f'modifiers["{bpy.utils.escape_identifier(modifier.name)}"]'
    return f'{at}.properties.inputs.{i.identifier}.value' if hasattr(modifier, 'properties') else f'{at}["{i.identifier}"]'


def ignored_inputs(modifier):
    """Names of the inputs that hold a value of their own and that the group does not read with the other choices as they are: the
    way a setting can be made, accepted and do nothing (from 5.2, a surface object given to Generate Hair Curves while its
    Surface Source is still Attached). [] when every such input is read.
    Blender can say this from 5.2. On 5.0 and 5.1 it cannot, and the answer is None: unknown, not "all is well"."""
    if not hasattr(modifier, 'is_input_used'): return None
    out = []
    for i in modifier.node_group.interface.items_tree:
        if i.item_type != 'SOCKET' or i.in_out != 'INPUT' or _kind(i) in ('Geometry', 'Matrix', 'Bundle', 'Closure') or modifier.is_input_used(i.identifier): continue
        try: now, first = get_input(modifier, i.name, kind=_kind(i)), getattr(i, 'default_value', None)
        except (LookupError, TypeError, AttributeError): continue
        first = tuple(first) if isinstance(now, tuple) and first is not None else first
        if now != first: out.append(i.name)
    return out
