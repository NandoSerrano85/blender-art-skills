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


def tufts(obj, length, tip=0.6, lean=None, where=None, segments=1, jitter=0.25, seed=0, name=None, material=None):
    """Wool, fur or feathers as real shape, so that the outline is woolly too: every face of `obj` is drawn out into one blunt tuft. The mesh it grows on is
    the budget: a face becomes 4 * segments + 1 quads, all in one closed skin without loose cards or hidden faces. length: in metres. tip: how
    wide the end is against its root (0.8 cut wool, 0.3 pointed fur). lean: a direction to lie toward, longer = flatter ((0, 0, -0.8) hangs a little), or a function of the
    middle of a face. where: a function of (middle, normal) of a face that gives 0 (stays bare) to 1 (full length). jitter: how unlike each other they are; over 0.25 neighbours begin to pass through each other.
    Subdivide a copy for the detailed model and keep this as its light one: a normal map alone cannot change an outline. Returns a new object."""
    me, rnd = obj.data, random.Random(seed); verts, faces = [v.co.copy() for v in me.vertices], []
    for p in me.polygons:
        mid, n = p.center.copy(), p.normal.copy(); k = 1.0 if where is None else max(0.0, min(1.0, where(mid, n))); ring = list(p.vertices)
        if k * length <= 1e-9: faces.append(tuple(ring)); continue
        way = n + Vector(lean(mid) if callable(lean) else lean or (0, 0, 0)) + Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))) * jitter * 0.15
        if way.dot(n) < 0.25: way += n * (0.25 - way.dot(n))                  # never back into the skin it grows from
        way = way.normalized() * length * k * (1 + jitter * rnd.uniform(-1, 1)); end = 1 + (tip - 1) * k
        for s in range(1, segments + 1):
            t = s / segments; wide = 1 + (end - 1) * t; new = [len(verts) + i for i in range(len(ring))]
            verts += [mid + (me.vertices[i].co - mid) * wide + way * t for i in p.vertices]
            faces += [(ring[i], ring[i - len(ring) + 1], new[i - len(ring) + 1], new[i]) for i in range(len(ring))]; ring = new
        faces.append(tuple(ring))
    out = add(name or obj.name + ' tufts', verts, faces, material=material or (me.materials[0] if len(me.materials) else None)); out.matrix_world = obj.matrix_world.copy()
    crease = out.data.attributes.new('crease_edge', 'FLOAT', 'EDGE'); crease.data.foreach_set('value', [1.0] * len(crease.data)); return out      # a subdivided copy then lies exactly on this one: shrunk by a hair, a bake misses it in 8 pixels of 100


def pompom(name, radius, count=500, length=None, at=(0, 0, 0), tip=0.75, jitter=0.2, segments=1, seed=0, material=None):
    """A bobble of cut wool: about `count` tufts on a ball, 4 * segments + 1 quads each. radius: to the ends of the tufts. length: of the tufts
    (default: two fifths of the radius). For the detailed model subdivide a copy (see tufts)."""
    k = max(2, round(math.sqrt(count / 6))); length = length or radius * 0.4; r = radius - length; rnd = random.Random(seed); of, verts, faces = {}, [], []
    for axis in range(3):
        for side in (-1, 1):
            def point(i, j):
                p = [0, 0, 0]; p[axis] = side * k; p[(axis + 1) % 3], p[(axis + 2) % 3] = 2 * i - k, 2 * j - k; key = tuple(p)
                if key not in of:                             # equal steps of angle, not of the cube, or the tufts at its corners come out half as wide
                    of[key] = len(verts); q = Vector([math.tan(x / k * math.pi / 4) for x in p]).normalized()
                    verts.append((q + Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))) * jitter * 0.4 / k).normalized() * r)
                return of[key]
            for i in range(k):
                for j in range(k): f = (point(i, j), point(i + 1, j), point(i + 1, j + 1), point(i, j + 1)); faces.append(f if side > 0 else f[::-1])
    ball = add(name + ' core', verts, faces); out = tufts(ball, length, tip, segments=segments, jitter=jitter, seed=seed, name=name, material=material); out.location = at
    me = ball.data; bpy.data.objects.remove(ball); bpy.data.meshes.remove(me); return out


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
