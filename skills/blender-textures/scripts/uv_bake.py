"""Unwrap, check, and bake: from a detailed or procedural model to a light one with ordinary texture files that any engine can read.

    import uv_bake as u
    u.unwrap(low);  u.checker(low)                         # look: the squares must be square and the same size everywhere
    u.bake_set(low, high, 'textures/crate', size=2048)      # colour, normal, roughness, ao; high=None bakes low's own procedural material
    a = u.bake_hero_asset(parts, 'textures/fox', faces=12000)      # a whole model, part by part: light quads, one unwrap, every map
"""
import contextlib, heapq, math, os
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'uv_bake.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
import finding, quads
from finding import must, note, should


def _only(obj, *more):
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in more: o.hide_set(False); o.select_set(True)
    obj.hide_set(False); obj.select_set(True); bpy.context.view_layer.objects.active = obj


def unwrap(obj, angle=66, margin=0.008, seams=False, layer='UVMap'):
    """seams=True follows the marked seams (characters, cloth, anything whose cuts must be hidden); otherwise hard objects are cut by angle.
    Scale is applied first, because an unapplied scale is the usual cause of stretched textures."""
    _only(obj)
    if obj.data.users > 1: obj.data = obj.data.copy()
    s = obj.scale.copy()
    if any(abs(x - 1) > 1e-6 for x in s):
        from mathutils import Matrix
        obj.data.transform(Matrix.Diagonal((*s, 1))); obj.scale = (1, 1, 1)
        if s.x * s.y * s.z < 0: obj.data.flip_normals()
    uv = obj.data.uv_layers.get(layer) or obj.data.uv_layers.new(name=layer); obj.data.uv_layers.active = uv
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    if seams:
        bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=margin); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin=margin)
    else: bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')
    return stretch(obj)


def seams_by_angle(obj, degrees=28):
    me = obj.data; f = {}
    for p in me.polygons:
        for k in p.edge_keys: f.setdefault(k, []).append(p.normal)
    for e in me.edges:
        n = f.get(tuple(sorted(e.vertices)), []); e.use_seam = len(n) == 2 and n[0].length > 0 and n[1].length > 0 and n[0].angle(n[1]) > math.radians(degrees)


def stretch(obj):
    """How uneven the unwrap is, as one number: the larger of how much the texture density varies across the object and how far faces are
    squashed in one direction. 1 is perfect; above about 2 it shows."""
    r = report(obj, quiet=True); worst = max(r['stretch'], r['squash'])
    print(f'{obj.name}: texture density varies {r["stretch"]:.2f} times, squares are squashed {r["squash"]:.2f} to 1' + ('' if worst < 2 else ': add a seam or relax the islands'))
    return worst


def _cover(objs, grid):
    """How many faces lie over the middle of each pixel of a grid x grid picture, over all the objects together."""
    import numpy as np
    hits = np.zeros((grid, grid), np.int32); c = (np.arange(grid) + 0.5) / grid
    for obj in objs:
        me = obj.data
        if not me.uv_layers: continue
        uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2).astype(np.float64); me.calc_loop_triangles(); L = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('loops', L); T = uv[L.reshape(-1, 3)]
        area = np.abs((T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 1, 1] - T[:, 0, 1]) * (T[:, 2, 0] - T[:, 0, 0])) / 2
        for a, b, d in T[area > 1e-12]:
            x0, x1 = int(max(0, np.floor(min(a[0], b[0], d[0]) * grid))), int(min(grid, np.ceil(max(a[0], b[0], d[0]) * grid)))
            y0, y1 = int(max(0, np.floor(min(a[1], b[1], d[1]) * grid))), int(min(grid, np.ceil(max(a[1], b[1], d[1]) * grid)))
            if x1 <= x0 or y1 <= y0: continue
            X, Y = c[None, x0:x1], c[y0:y1, None]; den = (b[1] - d[1]) * (a[0] - d[0]) + (d[0] - b[0]) * (a[1] - d[1])
            u = ((b[1] - d[1]) * (X - d[0]) + (d[0] - b[0]) * (Y - d[1])) / den; v = ((d[1] - a[1]) * (X - d[0]) + (a[0] - d[0]) * (Y - d[1])) / den
            hits[y0:y1, x0:x1] += (u > 1e-5) & (v > 1e-5) & (u + v < 1 - 1e-5)
    return hits


def overlap(objs, grid=1024):
    """The share of the covered picture that more than one face claims, over all the objects together: parts that share pictures must not
    share pixels either."""
    hits = _cover(objs, grid); on = int((hits > 0).sum()); return float((hits > 1).sum() / on) if on else 0.0


def report(obj, grid=256, quiet=False, bake=False):
    """Measure an unwrap. bake=True: it will be baked or painted on, so faces that share a place or leave the square are a must fix. Without it
    they are notes, because a repeating texture and mirrored halves do both on purpose. Returns {'stretch', 'squash', 'overlap', 'outside', 'used', 'collapsed', 'notes'}.
    stretch: the biggest and smallest texture density over the median. squash: how far a checker square is pulled into a rectangle (the
    worst twentieth of the surface; an even 4 to 1 squeeze leaves the density alone and shows only here). overlap: the share of the covered area claimed by more than one face - a bake writes both faces to the same pixels.
    outside: the share of faces that leave the 0 to 1 square. used: how much of the square is covered (0.6 to 0.8 is a good pack).
    collapsed: faces with area on the model and none in the unwrap."""
    import numpy as np
    me = obj.data; r = {'stretch': 0.0, 'squash': 1.0, 'overlap': 0.0, 'outside': 0.0, 'used': 0.0, 'collapsed': 0, 'notes': []}
    if not me.uv_layers:
        r['notes'].append(must('no UV layer: nothing can be baked or painted', 'Unwrap first (unwrap(obj))', object=obj.name, check='uv_bake.report')); return r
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
    hits = _cover([obj], grid)
    covered = int((hits > 0).sum())
    r['used'] = covered / grid ** 2; r['overlap'] = float((hits > 1).sum() / covered) if covered else 0.0
    if real.any() and (A2[real] > 1e-12).any():
        d = np.sqrt(A2[real] / A3[real]); w = A3[real]; k = np.argsort(d); cw = np.cumsum(w[k]) / w.sum()
        lo, mid, hi = (d[k][min(len(d) - 1, np.searchsorted(cw, q))] for q in (.02, .5, .98))
        r['stretch'] = float(max(hi / max(mid, 1e-9), mid / max(lo, 1e-9)))
        ok = real & (A2 > 1e-12)                            # how a small square of the picture lies on the surface: its long side over its short one
        d1, d2 = T[ok, 1] - T[ok, 0], T[ok, 2] - T[ok, 0]; e1, e2 = P[ok, 1] - P[ok, 0], P[ok, 2] - P[ok, 0]; det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
        ju = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det[:, None]; jv = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det[:, None]
        a, b, c = (ju * ju).sum(1), (ju * jv).sum(1), (jv * jv).sum(1); h = np.sqrt(np.maximum((a - c) ** 2 / 4 + b * b, 0)); m = (a + c) / 2
        q = np.sqrt((m + h) / np.maximum(m - h, 1e-20)); k = np.argsort(q); cw = np.cumsum(A3[ok][k]) / A3[ok].sum()
        r['squash'] = float(q[k][min(len(q) - 1, np.searchsorted(cw, .95))])
    N = r['notes']
    if r['squash'] > 1.6: N.append(should(f'squares are squashed {r["squash"]:.1f} to 1: the checker shows rectangles, and a texture is sharp one way and blurred the other', 'Apply the scale and unwrap again, or scale the island back'))
    if r['collapsed']: N.append(must(f'{r["collapsed"]} faces have no area in the unwrap: they get one smeared pixel', 'Unwrap them again'))
    grade = must if bake else note
    if r['overlap'] > 0.02: N.append(grade(f'{r["overlap"]:.0%} of the unwrap is claimed by more than one face: a bake or a painted texture writes them over each other', 'Pack the islands apart (mirrored halves may share on purpose, but not in a bake)'))
    if r['outside'] > 0.001: N.append(grade(f'{r["outside"]:.0%} of the faces leave the 0 to 1 square: they wrap round to the other side of the picture', 'Pack the islands (a repeating texture may leave it on purpose, but not in a bake)'))
    if r['stretch'] > 2: N.append(should(f'texture density varies {r["stretch"]:.1f} times: squares of the checker turn into strips', 'Apply the scale, add a seam or average the island scale'))
    if 0 < r['used'] < 0.35 and not r['overlap'] > 0.02 and not r['outside'] > 0.001: N.append(note(f'only {r["used"]:.0%} of the picture is used', 'pack again with a smaller margin, or the texture is blurrier than its size'))
    finding.done(N, obj.name, 'uv_bake.report', quiet, f'{obj.name}: unwrap is sound (density varies {r["stretch"]:.2f} times, squares squashed {r["squash"]:.2f} to 1, {r["used"]:.0%} of the picture used)')
    return r


def checker(obj, squares=24):
    m = bpy.data.materials.new('uv checker')
    if hasattr(m, 'use_nodes') and not m.use_nodes: m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); c = nt.nodes.new('ShaderNodeTexChecker'); t = nt.nodes.new('ShaderNodeTexCoord'); c.inputs['Scale'].default_value = squares
    c.inputs['Color1'].default_value, c.inputs['Color2'].default_value = (.8, .25, .1, 1), (.9, .9, .85, 1)
    nt.links.new(t.outputs['UV'], c.inputs['Vector']); nt.links.new(c.outputs[0], b.inputs['Base Color']); obj.data.materials.clear(); obj.data.materials.append(m)
    return m


MAPS = {'color': ('DIFFUSE', 'sRGB'), 'normal': ('NORMAL', 'Non-Color'), 'roughness': ('ROUGHNESS', 'Non-Color'), 'ao': ('AO', 'Non-Color'), 'metallic': ('EMIT', 'Non-Color')}


COVERS = ('Metallic', 'Specular IOR Level', 'Coat Weight', 'Sheen Weight', 'Transmission Weight')      # what lies over the base colour of a Principled shader


@contextlib.contextmanager
def _shown(materials, k):
    """Make these materials bake their `k`, and put them back after. A metal has no diffuse colour, so its colour would bake black, and glass
    likewise; gloss, coat and sheen each take their part of the light and bake the colour some percent too dark: all are off for that moment. Metallic has no bake pass: it is shown as light. 'hit' turns everything white, to see where rays arrive."""
    back = []
    for m in materials:
        nt = m.node_tree
        for n in [x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED'] if k == 'color' else []:
            for s in [n.inputs[i] for i in COVERS]:
                for l in list(s.links): back.append(lambda nt=nt, a=l.from_socket, s=s: nt.links.new(a, s)); nt.links.remove(l)
                back.append(lambda s=s, v=s.default_value: setattr(s, 'default_value', v)); s.default_value = 0
        if k in ('metallic', 'hit'):
            o_ = next((x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL' and x.inputs['Surface'].links), None)
            n = next((x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED'), None)
            if not o_: continue
            e = nt.nodes.new('ShaderNodeEmission'); was = o_.inputs['Surface'].links[0].from_socket; ms = n.inputs['Metallic'] if n else None
            if k == 'hit' or not ms: e.inputs['Color'].default_value = (1, 1, 1, 1) if k == 'hit' else (0, 0, 0, 1)
            elif ms.links: nt.links.new(ms.links[0].from_socket, e.inputs['Color'])
            else: e.inputs['Color'].default_value = (ms.default_value,) * 3 + (1,)
            nt.links.new(e.outputs[0], o_.inputs['Surface'])
            def undo(nt=nt, e=e, o_=o_, was=was): nt.links.new(was, o_.inputs['Surface']); nt.nodes.remove(e)
            back.append(undo)
    try: yield
    finally:
        for f in reversed(back): f()


def bake_set(low, high=None, out='baked', size=2048, maps=('color', 'normal', 'roughness', 'ao'), reach=None, margin=None, samples=16):
    """Bake to PNG files and give `low` a plain material made of them. reach: how far outside the low model to start looking for the high one
    (default 3.5 % of its size): too small leaves holes, too large picks up neighbours. Both models must sit in the same place. Colour is
    baked without light. A normal map changes the shading, never the outline: if the outline is wrong, the low model needs more shape.
    A metallic map is added by itself when the source has any metal in it (Blender has no pass for it, so it is baked through emission).
    The normal map is saved with 16 bits a channel: 8 bits show as steps on smooth, shiny surfaces.
    Where a ray finds nothing of the high model Blender writes a flat normal and black, and the picture looks clean: that is measured and said."""
    sc = bpy.context.scene; old = (sc.render.engine, sc.cycles.samples); sc.render.engine = 'CYCLES'
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    reach = reach or max(low.dimensions) * .035; margin = margin or max(4, size // 64)
    if not low.data.uv_layers: unwrap(low)
    if high is not None or not low.data.materials: low.data.materials.clear(); low.data.materials.append(bpy.data.materials.new(low.name + ' target'))
    mats = [m for m in low.data.materials if m]; files = {}
    source = {s.material for o in ([high] if high else [low]) for s in o.material_slots if s.material and s.material.node_tree}
    shaders = [(m, n) for m in source for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']
    if 'metallic' not in maps and any(n.inputs['Metallic'].links or n.inputs['Metallic'].default_value > 0 for _, n in shaders): maps = tuple(maps) + ('metallic',)
    for k in maps:
        kind, space = MAPS[k]
        img = bpy.data.images.new(f'{os.path.basename(out)}_{k}', size, size, alpha=False, float_buffer=(k == 'normal')); img.colorspace_settings.name = space
        tmp = []
        for m in mats:
            if hasattr(m, 'use_nodes') and not m.use_nodes: m.use_nodes = True
            n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; m.node_tree.nodes.active = n; tmp.append((m, n))
        sc.cycles.samples = samples if k == 'ao' else 4
        _only(low, *([high] if high else []))
        kw = dict(type=kind, margin=margin, use_clear=True)
        if kind == 'DIFFUSE': kw['pass_filter'] = {'COLOR'}
        if high: kw.update(use_selected_to_active=True, use_cage=True, cage_extrusion=reach, max_ray_distance=reach * 3)
        with _shown(source, k): bpy.ops.object.bake(**kw)
        for m, n in tmp: m.node_tree.nodes.remove(n)
        files[k] = os.path.abspath(f'{out}_{k}.png'); img.filepath_raw, img.file_format = files[k], 'PNG'; img.save()
    m = bpy.data.materials.new(low.name + ' baked')
    if hasattr(m, 'use_nodes') and not m.use_nodes: m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    for k, f in files.items():
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(f, check_existing=True); t.image.colorspace_settings.name = MAPS[k][1]
        if k == 'color': nt.links.new(t.outputs[0], b.inputs['Base Color'])
        elif k == 'roughness': nt.links.new(t.outputs[0], b.inputs['Roughness'])
        elif k == 'metallic': nt.links.new(t.outputs[0], b.inputs['Metallic'])
        elif k == 'normal': n = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(t.outputs[0], n.inputs['Color']); nt.links.new(n.outputs[0], b.inputs['Normal'])
    low.data.materials.clear(); low.data.materials.append(m)
    sc.render.engine, sc.cycles.samples = old
    if high:
        miss = missed(low, high, reach)
        if miss > .02: finding.done([(must if miss > .1 else should)(f'{miss:.0%} of the surface found nothing of {high.name} within reach: flat normals and black there, in a picture that looks clean', 'Close the holes in the high model, put both in the same place, or raise reach=')], low.name, 'uv_bake.bake_set')
    return files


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
    import numpy as np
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


def unwrap_together(objs, gap=1 / 128, cut=True):
    """One unwrap for several objects: every part has its own place in the same square, and the same number of pixels per metre. gap: the
    space between pieces, as a share of the picture (1/128 is 16 pixels at 2048). cut=False keeps the seams that are marked."""
    for o in objs:
        if o.data.users > 1: o.data = o.data.copy()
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
    bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=gap, shape_method='CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT')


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


@contextlib.contextmanager
def _varied(materials, amount):
    """A surface whose roughness is one number gets a fine, uneven one while it is baked: hands, dust and wear leave no surface even."""
    back = []
    for m in materials:
        for n in [x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED']:
            s = n.inputs['Roughness']
            if s.links or not amount: continue
            nt = m.node_tree; made = []; v = s.default_value; co = nt.nodes.new('ShaderNodeTexCoord'); made.append(co); total = None
            for scale, part in ((14, .6), (160, .4)):       # patches of some centimetres, and grain of some millimetres
                x = nt.nodes.new('ShaderNodeTexNoise'); x.inputs['Scale'].default_value = scale; x.inputs['Detail'].default_value = 3; nt.links.new(co.outputs['Object'], x.inputs['Vector'])
                y = nt.nodes.new('ShaderNodeMath'); y.operation = 'MULTIPLY_ADD'; nt.links.new(x.outputs[0], y.inputs[0]); y.inputs[1].default_value = amount * 4 * part; y.inputs[2].default_value = -amount * 2 * part
                made += [x, y]
                if total: z = nt.nodes.new('ShaderNodeMath'); nt.links.new(total, z.inputs[0]); nt.links.new(y.outputs[0], z.inputs[1]); made.append(z); total = z.outputs[0]
                else: total = y.outputs[0]
            z = nt.nodes.new('ShaderNodeMath'); z.use_clamp = True; nt.links.new(total, z.inputs[0]); z.inputs[1].default_value = v; made.append(z); nt.links.new(z.outputs[0], s)
            def undo(nt=nt, made=made): [nt.nodes.remove(x) for x in made]
            back.append(undo)
    try: yield
    finally:
        for f in back: f()


def _pixels(img):
    import numpy as np
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32); img.pixels.foreach_get(a); return a.reshape(-1, 4)


def light_in(colour, normals, ao=None, kinds=8):
    """How much of a colour map is light and not surface. colour: linear RGB, normals: the way the surface faces there, ao: how open it is
    (1 open), one row each. Brightness that follows the direction a surface faces, or its hollows, is light: paint does not know them. It is
    looked for inside each of a few families of hue, so that a pale belly under a dark back does not count. Returns {'share': of the
    differences in brightness, how much the light explains (0 to 1), 'ratio': the bright side over the dark side, 'light': the factor at each row}."""
    import numpy as np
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
    G = np.eye(len(mid))[g[pick]]; w = np.ones(len(pick)); X = np.concatenate([G, B[pick]], 1); Y = y[pick]; k = len(mid)
    for _ in range(6):                                      # a dark button or a pale scratch is not light: what fits badly counts less
        W = X * w[:, None]; s = np.linalg.solve(W.T @ X + 1e-3 * len(pick) * np.diag([0] * k + [1] * (X.shape[1] - k)) + 1e-9 * np.eye(X.shape[1]), W.T @ Y); r = Y - X @ s; d = np.median(np.abs(r)) * 3 + 1e-6; w = np.minimum(1, d / np.maximum(np.abs(r), 1e-12))
    lit = B[pick] @ s[k:]; own = Y - G @ np.linalg.lstsq(G, Y, rcond=None)[0]; lo, hi = np.percentile(lit, (5, 95)); total = float((own ** 2).sum())
    share = max(0.0, 1 - float((((own - lit) - (G @ np.linalg.lstsq(G, own - lit, rcond=None)[0])) ** 2).sum()) / total) if total > 1e-6 * len(own) else 0.0
    light = np.exp(B @ s[k:] - np.median(lit)); return {'share': share, 'ratio': float(np.exp(hi - lo)), 'light': light}


LIT_SHARE, LIT_RATIO = .35, 1.25                            # above both, a colour map has light in it: set by tests on clean and lit surfaces, tests/test_textures.py


def baked_light(obj, image, samples=6000):
    """light_in() for a picture on an object, read at the middle of its faces: {'share', 'ratio', 'lit'}. lit: True when both say so. None
    when the object has too few faces or all face one way, where light and paint cannot be told apart."""
    import numpy as np
    me = obj.data; n = len(me.polygons)
    if not me.uv_layers or n < 60 or not image.size[0]: return None
    w, h = image.size; px = _pixels(image)[:, :3]; uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    total = np.empty(n, np.int32); me.polygons.foreach_get('loop_total', total); start = np.empty(n, np.int32); me.polygons.foreach_get('loop_start', start); mid = np.add.reduceat(uv, start) / total[:, None]
    N = np.empty(n * 3, np.float32); me.polygons.foreach_get('normal', N); N = N.reshape(-1, 3) @ np.array(obj.matrix_world.to_quaternion().to_matrix()).T
    if np.abs(N.mean(0)).max() > .8: return None
    at = (np.clip((mid[:, 1] % 1 * h).astype(int), 0, h - 1) * w + np.clip((mid[:, 0] % 1 * w).astype(int), 0, w - 1)); c = px[at]
    if not image.colorspace_settings.is_data and not image.is_float: c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    r = light_in(c, N); return {'share': r['share'], 'ratio': r['ratio'], 'lit': r['share'] > LIT_SHARE and r['ratio'] > LIT_RATIO}


def _finish(name, files, cavity):
    """A material made of baked pictures. The occlusion darkens the hollows in the shader and leaves the colour picture without shadow; it also
    goes to the glTF output group, where Blender's exporter looks for it."""
    m = bpy.data.materials.new(name); nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); t = {}
    for i, (k, f) in enumerate(files.items()): x = nt.nodes.new('ShaderNodeTexImage'); x.image = bpy.data.images.load(f, check_existing=True); x.image.colorspace_settings.name = MAPS[k][1]; x.location = (-700, 300 - 280 * i); t[k] = x.outputs[0]
    base = t.get('color')
    if 'ao' in t:
        g = bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
        if not any(x.name == 'Occlusion' for x in g.interface.items_tree): g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
        x = nt.nodes.new('ShaderNodeGroup'); x.node_tree = g; x.location = (300, -300); nt.links.new(t['ao'], x.inputs['Occlusion'])
        if base and cavity:
            x = nt.nodes.new('ShaderNodeMix'); x.data_type, x.blend_type, x.label, x.location = 'RGBA', 'MULTIPLY', 'cavity', (-300, 300); x.inputs[0].default_value = cavity
            nt.links.new(base, x.inputs[6]); nt.links.new(t['ao'], x.inputs[7]); base = x.outputs[2]
    if base: nt.links.new(base, b.inputs['Base Color'])
    if 'roughness' in t: nt.links.new(t['roughness'], b.inputs['Roughness'])
    if 'metallic' in t: nt.links.new(t['metallic'], b.inputs['Metallic'])
    if 'normal' in t: x = nt.nodes.new('ShaderNodeNormalMap'); x.location = (-300, -300); nt.links.new(t['normal'], x.inputs['Color']); nt.links.new(x.outputs[0], b.inputs['Normal'])
    return m


EMPTY = 0.12345                                             # marks the pixels of the colour picture that nothing was baked to
HERO_MAPS = ('color', 'normal', 'roughness', 'metallic', 'ao')


def bake_hero_asset(high, out, faces=12000, low=None, size=2048, mode='pbr_ultra', delight='auto', cavity=.5, micro=.06, ao_samples=64, sharp=True, quiet=False):
    """From a detailed model to one that is ready to hand over: light quads, one unwrap without overlaps, and five pictures of `size` pixels
    (color, normal, roughness, metallic, ao). high: one mesh object, or the list of parts the model is made of; each part keeps its own object
    and its own material, and all share the pictures. faces: the most faces for all parts together (5,000 to 25,000 for a hero).

    low: a light mesh made before, or {part: light mesh} for some of them: use figure.retopo for a body that bends, because the quads made here know
    nothing of joints. sharp: keep hard edges. delight: True takes baked light out of the colour, False leaves it, 'auto' does it only where
    the colour comes from a picture or painted points and light is found in it. cavity: how much the occlusion darkens the hollows in the
    material (the colour picture stays without shadow). micro: how much an even roughness is varied. mode: 'pbr_ultra' or 'stylized_toon',
    written on the objects, so that every check knows what to hold them to; for a toon asset give color to toon.toon(picture=).

    The detailed parts are hidden, not changed. Returns {'parts': [light objects], 'files': {map: path}, 'faces', 'notes': findings, 'light'}."""
    import numpy as np
    if mode not in ('pbr_ultra', 'stylized_toon'): raise ValueError(f'mode is "pbr_ultra" or "stylized_toon", not {mode!r}')
    parts = list(high) if isinstance(high, (list, tuple, set)) else [high]
    odd = [o.name for o in parts if o.type != 'MESH']
    if odd or not parts: raise ValueError(f'these are not meshes: {", ".join(odd)}' if odd else 'no parts were given')
    given = dict(low) if isinstance(low, dict) else {parts[0]: low} if low else {}
    if low and not isinstance(low, dict) and len(parts) > 1: raise ValueError('with several parts give low as {part: its light mesh}')
    left = faces - sum(len(o.data.polygons) for o in given.values()); rest = [p for p in parts if p not in given]; notes = []
    if left < 0 or rest and left < 24 * len(rest): raise ValueError(f'the light meshes given have {faces - left:,} faces and the budget is {faces:,}' + (f', which leaves too little for the other {len(rest)} parts' if rest else '') + ': raise faces=, or give lighter ones')
    each = quads.share(rest, left) if rest else {}
    lows = [given.get(p) or quads.remesh(p, each[p], sharp=sharp, name=p.name + ' low', quiet=True) for p in parts]
    reach = {}
    for p, l in zip(parts, lows): f = quads.fit(l, p, quiet=True); notes += [n.of(l.name) for n in f['notes']]; reach[l] = max(f['reach'] * 1.2, max(l.dimensions) * .004)
    unwrap_together(lows)
    sc, world = bpy.context.scene, bpy.context.scene.world; old = (sc.render.engine, sc.cycles.samples, sc.world); out = os.path.abspath(out); os.makedirs(os.path.dirname(out), exist_ok=True)
    kept = {o: (o.hide_render, o.hide_get()) for o in sc.objects}; own = {p: _ids(l, p) for p, l in zip(parts, lows)}; source = {m for ms, _ in own.values() for m in ms if m and m.node_tree}
    grey = bpy.data.materials.new('bake target'); node = grey.node_tree.nodes.new('ShaderNodeTexImage'); grey.node_tree.nodes.active = node
    bare = [p for p in parts if not any(s.material for s in p.material_slots)]
    for p in bare: p.data.materials.append(grey)
    margin = max(2, size // 256); files, light = {}, None
    whole = max(max((p.matrix_world @ Vector(c))[i] for p in parts for c in p.bound_box) - min((p.matrix_world @ Vector(c))[i] for p in parts for c in p.bound_box) for i in range(3))
    try:
        sc.render.engine = 'CYCLES'; sc.world = bpy.data.worlds.new('bake'); sc.world.light_settings.distance = whole / 2         # how far the occlusion looks: half the model, not Blender's ten metres
        for o in sc.objects: o.hide_render = o not in parts                       # the floor and the lamps throw no occlusion on it, its own parts do
        for l in lows: l.hide_render = False; l.data.materials.clear(); l.data.materials.append(grey)
        def shoot(k, px, fill, **more):
            img = bpy.data.images.new('bake ' + k, px, px, alpha=False, float_buffer=k in ('normal', 'way', 'color')); img.colorspace_settings.name = 'Non-Color' if k in ('way', 'color') else MAPS.get(k, ('', 'Non-Color'))[1]
            img.generated_color = (*fill, 1); node.image = img; sc.cycles.samples = ao_samples if k == 'ao' else 4
            kind = {'way': 'NORMAL', 'hit': 'EMIT'}.get(k) or MAPS[k][0]
            with _shown(source | ({grey} if bare else set()), k), _varied(source if k == 'roughness' and mode == 'pbr_ultra' else (), micro):
                for p, l in zip(parts, lows):
                    p.hide_render = False; _only(l, p)
                    kw = dict(type=kind, use_clear=False, use_selected_to_active=True, use_cage=True, cage_extrusion=reach[l], max_ray_distance=reach[l] * 2.5, margin=0 if k == 'hit' else margin * px // size, **more)
                    if kind == 'DIFFUSE': kw['pass_filter'] = {'COLOR'}
                    bpy.ops.object.bake(**kw)
            return img
        img = shoot('hit', min(size, 1024), (0, 0, 0)); a = _pixels(img)[:, 0]; bpy.data.images.remove(img)
        for l in lows:                                      # a ray that finds nothing is painted as a flat normal: the picture looks clean and is wrong
            seen = _where(l, min(size, 1024)); miss = float((a[seen] < .5).mean()) if len(seen) else 0
            if miss > .02: notes.append((must if miss > .1 else should)(f'{miss:.0%} of {l.name} found nothing of the detailed model: those pixels hold a flat normal and a black colour', 'Give the part more faces, or close the holes in the detailed part', object=l.name))
        for k in HERO_MAPS:
            img = shoot(k, size, {'normal': (.5, .5, 1), 'ao': (1, 1, 1), 'roughness': (.5, .5, .5), 'color': (EMPTY,) * 3}.get(k, (0, 0, 0)))
            if k == 'color': files[k] = img; continue
            files[k] = f'{out}_{k}.png'; img.filepath_raw, img.file_format = files[k], 'PNG'; img.save(); files[k + ' image'] = img
        c = _pixels(files['color']); on = np.concatenate([_where(l, size) for l in lows]) if lows else np.array([], int)
        if delight and len(on) > 100 and (delight is True or any(_painted(m) for m in source)):
            way = shoot('way', size, (.5, .5, .5), normal_space='OBJECT'); N = _pixels(way)[:, :3] * 2 - 1; bpy.data.images.remove(way); ao = _pixels(files['ao image'])[:, 0]
            for l in lows: j = _where(l, size); N[j] = N[j] @ np.array(l.matrix_world.to_quaternion().to_matrix()).T
            length = np.linalg.norm(N[on], axis=1); on = on[length > .5]; r = light_in(c[on, :3], N[on] / np.linalg.norm(N[on], axis=1, keepdims=True), ao[on]); light = {'share': r['share'], 'ratio': r['ratio'], 'removed': False}
            if delight is True or r['share'] > LIT_SHARE and r['ratio'] > LIT_RATIO:
                c[on, :3] /= r['light'][:, None]; light['removed'] = True; c[:, :3] = np.clip(c[:, :3], 0, 1)
                notes.append(note(f'light was found in the colour (the bright side {r["ratio"]:.1f} times the dark side) and divided out', 'Look at the colour picture: a shadow with a hard edge or a highlight is not removed by this, and a change of colour from top to bottom that was painted on purpose is weakened (delight=False keeps it)', object=lows[0].name))
        blank = np.abs(c[:, :3] - EMPTY).max(1) < 1e-6                              # they get the mean colour: a small mip level mixes them in
        if len(on): c[blank, :3] = c[on, :3].mean(0)
        s = c.copy(); s[:, :3] = np.where(c[:, :3] <= .0031308, c[:, :3] * 12.92, 1.055 * np.maximum(c[:, :3], 1e-9) ** (1 / 2.4) - .055); img = bpy.data.images.new('colour', size, size, alpha=False); img.colorspace_settings.name = 'sRGB'; img.pixels.foreach_set(s.ravel())
        bpy.data.images.remove(files['color']); files['color'] = f'{out}_color.png'; img.filepath_raw, img.file_format = files['color'], 'PNG'; img.save(); bpy.data.images.remove(img)
    finally:
        for p in bare: p.data.materials.clear()
        made = sc.world; sc.render.engine, sc.cycles.samples, sc.world = old
        if made is not old[2]: bpy.data.worlds.remove(made)
        for o, (r_, v) in kept.items(): o.hide_render = r_; o.hide_set(v)
        for k in [k for k in files if k.endswith(' image')]: bpy.data.images.remove(files.pop(k))
        bpy.data.materials.remove(grey)
        for p in parts: p.hide_render = True; p.hide_set(True)
    files = {k: files[k] for k in HERO_MAPS}; done = {}
    for p, l in zip(parts, lows):
        mats, index = own[p]; l.data.materials.clear()
        for m in mats:
            name = (m.name if m else p.name) + ' baked'
            if name not in done: done[name] = _finish(name, files, cavity)
            l.data.materials.append(done[name])
        l.data.polygons.foreach_set('material_index', index); l.data.update(); l['hero'] = mode; l.hide_render = False
        notes += [n.of(l.name) for n in report(l, grid=512, quiet=True, bake=True)['notes'] if n.severity != 'note']
    shared, used = overlap(lows, 1024), len(on) / size ** 2
    if shared > .01: notes.append(must(f'{shared:.1%} of the pictures is claimed by more than one face: the bake wrote them over each other', 'Pack the parts again (unwrap_together)', object=lows[0].name))
    if used < .35: notes.append(note(f'only {used:.0%} of the pictures is used', 'Thin and long parts pack badly: join what is made of the same stuff, or bake a larger size', object=lows[0].name))
    total = sum(len(l.data.polygons) for l in lows); finding.about(notes, lows[0].name, 'uv_bake.bake_hero_asset')
    if not quiet: print(f'{len(lows)} parts, {total:,} faces, {len(done)} materials, {len(files)} pictures of {size}: {out}_*.png'); finding.show(notes)
    return {'parts': lows, 'files': files, 'faces': total, 'notes': notes, 'light': light}


def _where(obj, px):
    """The pixels of a px by px picture whose middle a face of obj covers."""
    import numpy as np
    return np.flatnonzero(_cover([obj], px))
