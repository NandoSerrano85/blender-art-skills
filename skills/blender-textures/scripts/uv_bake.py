"""Unwrap, check, and bake: from a detailed or procedural model to a light one with ordinary texture files that any engine can read.

    import uv_bake as u
    u.unwrap(low);  u.checker(low)                         # look: the squares must be square and the same size everywhere
    u.bake_set(low, high, 'textures/crate', size=2048)      # colour, normal, roughness, ao; high=None bakes low's own procedural material
"""
import math, os
import bpy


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
    """How uneven the unwrap is: the biggest and smallest texture density over the median. 1 is perfect; above about 2 it shows."""
    me, uv = obj.data, obj.data.uv_layers.active.data; d = []
    me.calc_loop_triangles()
    for t in me.loop_triangles:
        a, b, c = (uv[l].uv for l in t.loops); area = abs((b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)) / 2
        if t.area > 1e-12: d.append((math.sqrt(area / t.area), t.area))
    d.sort(); tot = sum(a for _, a in d); acc = 0; q = {}
    for v, a in d:
        acc += a
        for k in (.02, .5, .98):
            if k not in q and acc >= k * tot: q[k] = v
    r = max(q[.98] / max(q[.5], 1e-9), q[.5] / max(q[.02], 1e-9)); print(f'{obj.name}: texture density varies {r:.2f} times' + ('' if r < 2 else ': add a seam or relax the islands')); return r


def checker(obj, squares=24):
    m = bpy.data.materials.new('uv checker')
    if hasattr(m, 'use_nodes') and not m.use_nodes: m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); c = nt.nodes.new('ShaderNodeTexChecker'); t = nt.nodes.new('ShaderNodeTexCoord'); c.inputs['Scale'].default_value = squares
    c.inputs['Color1'].default_value, c.inputs['Color2'].default_value = (.8, .25, .1, 1), (.9, .9, .85, 1)
    nt.links.new(t.outputs['UV'], c.inputs['Vector']); nt.links.new(c.outputs[0], b.inputs['Base Color']); obj.data.materials.clear(); obj.data.materials.append(m)
    return m


MAPS = {'color': ('DIFFUSE', 'sRGB'), 'normal': ('NORMAL', 'Non-Color'), 'roughness': ('ROUGHNESS', 'Non-Color'), 'ao': ('AO', 'Non-Color')}


def bake_set(low, high=None, out='baked', size=2048, maps=('color', 'normal', 'roughness', 'ao'), reach=None, margin=None, samples=16):
    """Bake to PNG files and give `low` a plain material made of them. reach: how far outside the low model to start looking for the high one
    (default 3.5 % of its size): too small leaves holes, too large picks up neighbours. Both models must sit in the same place. Colour is
    baked without light. A normal map changes the shading, never the outline: if the outline is wrong, the low model needs more shape."""
    sc = bpy.context.scene; old = (sc.render.engine, sc.cycles.samples); sc.render.engine = 'CYCLES'
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    reach = reach or max(low.dimensions) * .035; margin = margin or max(4, size // 64)
    if not low.data.uv_layers: unwrap(low)
    if high is not None or not low.data.materials: low.data.materials.clear(); low.data.materials.append(bpy.data.materials.new(low.name + ' target'))
    mats = [m for m in low.data.materials if m]; files = {}
    for k in maps:
        kind, space = MAPS[k]
        img = bpy.data.images.new(f'{os.path.basename(out)}_{k}', size, size, alpha=False); img.colorspace_settings.name = space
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
        sc.cycles.samples = samples if k == 'ao' else 4
        _only(low, *([high] if high else []))
        kw = dict(type=kind, margin=margin, use_clear=True)
        if kind == 'DIFFUSE': kw['pass_filter'] = {'COLOR'}
        if high: kw.update(use_selected_to_active=True, cage_extrusion=reach, max_ray_distance=reach * 3)
        bpy.ops.object.bake(**kw)
        for m, src, s, v in reversed(metal):
            if src is None: s.default_value = v
            else: m.node_tree.links.new(src, s)
        for m, n in tmp: m.node_tree.nodes.remove(n)
        files[k] = os.path.abspath(f'{out}_{k}.png'); img.filepath_raw, img.file_format = files[k], 'PNG'; img.save()
    m = bpy.data.materials.new(low.name + ' baked')
    if hasattr(m, 'use_nodes') and not m.use_nodes: m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    for k, f in files.items():
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(f, check_existing=True); t.image.colorspace_settings.name = MAPS[k][1]
        if k == 'color': nt.links.new(t.outputs[0], b.inputs['Base Color'])
        elif k == 'roughness': nt.links.new(t.outputs[0], b.inputs['Roughness'])
        elif k == 'normal': n = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(t.outputs[0], n.inputs['Color']); nt.links.new(n.outputs[0], b.inputs['Normal'])
    low.data.materials.clear(); low.data.materials.append(m)
    sc.render.engine, sc.cycles.samples = old
    return files
