"""Unwrap, check, and bake: from a detailed or procedural model to a light one with ordinary texture files that any engine can read.

    import uv_bake as u
    u.unwrap(low);  u.checker(low)                         # look: the squares must be square and the same size everywhere
    u.bake_set(low, high, 'textures/crate', size=2048)      # colour, normal, roughness, ao; high=None bakes low's own procedural material
"""
import math, os
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'uv_bake.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import finding
from finding import must, note, should


def _only(obj, *more):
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
    r['collapsed'] = int((real & (A2 < 1e-12)).sum())
    r['outside'] = float(((T.min((1, 2)) < -1e-4) | (T.max((1, 2)) > 1 + 1e-4)).mean()) if n else 0.0
    hits = np.zeros((grid, grid), np.int32); c = (np.arange(grid) + 0.5) / grid
    for a, b, d in T[A2 > 1e-12]:                           # which pixel centres each face covers
        x0, x1 = int(max(0, np.floor(min(a[0], b[0], d[0]) * grid))), int(min(grid, np.ceil(max(a[0], b[0], d[0]) * grid)))
        y0, y1 = int(max(0, np.floor(min(a[1], b[1], d[1]) * grid))), int(min(grid, np.ceil(max(a[1], b[1], d[1]) * grid)))
        if x1 <= x0 or y1 <= y0: continue
        X, Y = np.meshgrid(c[x0:x1], c[y0:y1]); den = (b[1] - d[1]) * (a[0] - d[0]) + (d[0] - b[0]) * (a[1] - d[1])
        u = ((b[1] - d[1]) * (X - d[0]) + (d[0] - b[0]) * (Y - d[1])) / den; v = ((d[1] - a[1]) * (X - d[0]) + (a[0] - d[0]) * (Y - d[1])) / den
        hits[y0:y1, x0:x1] += (u > 1e-5) & (v > 1e-5) & (u + v < 1 - 1e-5)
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


def bake_set(low, high=None, out='baked', size=2048, maps=('color', 'normal', 'roughness', 'ao'), reach=None, margin=None, samples=16):
    """Bake to PNG files and give `low` a plain material made of them. reach: how far outside the low model to start looking for the high one
    (default 3.5 % of its size): too small leaves holes, too large picks up neighbours. Both models must sit in the same place. Colour is
    baked without light. A normal map changes the shading, never the outline: if the outline is wrong, the low model needs more shape.
    A metallic map is added by itself when the source has any metal in it (Blender has no pass for it, so it is baked through emission).
    The normal map is saved with 16 bits a channel: 8 bits show as steps on smooth, shiny surfaces."""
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
        metal = []                                          # a metal has no diffuse colour, so it would bake black
        if k == 'color':
            for m in {s.material for o in ([high] if high else [low]) for s in o.material_slots if s.material}:
                for n in m.node_tree.nodes:
                    if n.type == 'BSDF_PRINCIPLED':
                        s = n.inputs['Metallic']
                        for l in list(s.links): metal.append((m, l.from_socket, s, None)); m.node_tree.links.remove(l)
                        metal.append((m, None, s, s.default_value)); s.default_value = 0
        glow = []                                           # metallic has no bake pass: show it as light, bake the light, put the material back
        if k == 'metallic':
            for m, n in shaders:
                nt = m.node_tree; o_ = next(x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL' and x.inputs['Surface'].links)
                e = nt.nodes.new('ShaderNodeEmission'); ms = n.inputs['Metallic']; was = o_.inputs['Surface'].links[0].from_socket
                if ms.links: nt.links.new(ms.links[0].from_socket, e.inputs['Color'])
                else: e.inputs['Color'].default_value = (ms.default_value,) * 3 + (1,)
                nt.links.new(e.outputs[0], o_.inputs['Surface']); glow.append((nt, e, o_, was))
        sc.cycles.samples = samples if k == 'ao' else 4
        _only(low, *([high] if high else []))
        kw = dict(type=kind, margin=margin, use_clear=True)
        if kind == 'DIFFUSE': kw['pass_filter'] = {'COLOR'}
        if high: kw.update(use_selected_to_active=True, cage_extrusion=reach, max_ray_distance=reach * 3)
        bpy.ops.object.bake(**kw)
        for m, src, s, v in reversed(metal):
            if src is None: s.default_value = v
            else: m.node_tree.links.new(src, s)
        for nt, e, o_, was in glow: nt.links.new(was, o_.inputs['Surface']); nt.nodes.remove(e)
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
    return files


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
