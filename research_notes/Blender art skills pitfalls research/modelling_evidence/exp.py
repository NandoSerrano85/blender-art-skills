import sys, math, time; sys.path.insert(0, '' + __import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__), '..', '..', '..', 'skills')) + '/blender-modeling/scripts'); sys.path.insert(0, '' + __import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__), '..', '..', '..', 'skills')) + '/blender-character-modeling/scripts')
import bpy, bmesh, build as b
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from collections import Counter
def clear():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
def tryit(label, fn):
    try: r = fn(); print(f'  OK   {label} -> {r!r}'[:230])
    except Exception as e: print(f'  FAIL {label} -> {type(e).__name__}: {str(e)[:150]}')
clear()
print('== A. bevel modifier under unapplied non-uniform scale')
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); me = bpy.data.meshes.new('c'); bm.to_mesh(me); bm.free()
o = bpy.data.objects.new('c', me); bpy.context.scene.collection.objects.link(o); o.scale = (1, 4, 1)
m = o.modifiers.new('B', 'BEVEL'); m.width = 0.05; m.segments = 1
dg = bpy.context.evaluated_depsgraph_get(); ev = o.evaluated_get(dg); em = ev.to_mesh()
ws = [o.matrix_world @ v.co for v in em.vertices]
xs = sorted(set(round(abs(p.x), 4) for p in ws)); ys = sorted(set(round(abs(p.y), 4) for p in ws))
print('  world |x| values', xs, ' world |y| values', ys, '-> bevel is', round(0.5 - xs[0], 4), 'm across X and', round(2.0 - ys[0], 4), 'm along Y')
ev.to_mesh_clear()
s = o.modifiers.new('S', 'SOLIDIFY'); print('  (solidify/array/UV behave the same way: object-space distances are multiplied by the object scale)')
print('== B. calls from pre-4.x tutorials, run on', bpy.app.version_string)
me2 = bpy.data.meshes.new('t'); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bm.to_mesh(me2)
o2 = bpy.data.objects.new('t', me2); bpy.context.scene.collection.objects.link(o2)
tryit('mesh.use_auto_smooth = True', lambda: setattr(me2, 'use_auto_smooth', True))
tryit('mesh.calc_normals()', lambda: me2.calc_normals())
tryit('mesh.calc_normals_split()', lambda: me2.calc_normals_split())
tryit('mesh.edges[0].crease', lambda: me2.edges[0].crease)
tryit('mesh.edges[0].bevel_weight', lambda: me2.edges[0].bevel_weight)
tryit('bm.edges.layers.crease.verify()', lambda: bm.edges.layers.crease.verify())
tryit('bm.edges.layers.bevel_weight.verify()', lambda: bm.edges.layers.bevel_weight.verify())
tryit("bm.edges.layers.float.new('crease_edge')", lambda: bm.edges.layers.float.new('crease_edge').name)
tryit("mesh.attributes.new('bevel_weight_edge','FLOAT','EDGE')", lambda: me2.attributes.new('bevel_weight_edge', 'FLOAT', 'EDGE').name)
tryit('bm.verts[0] without ensure_lookup_table', lambda: bmesh.new().verts[0])
bo = o2.modifiers.new('bo', 'BOOLEAN')
tryit("boolean.solver = 'FAST'", lambda: setattr(bo, 'solver', 'FAST'))
tryit("boolean.solver = 'MANIFOLD'", lambda: setattr(bo, 'solver', 'MANIFOLD'))
tryit("render.engine = 'BLENDER_EEVEE_NEXT'", lambda: setattr(bpy.context.scene.render, 'engine', 'BLENDER_EEVEE_NEXT'))
tryit("bpy.ops.object.shade_smooth(use_auto_smooth=True)", lambda: bpy.ops.object.shade_smooth(use_auto_smooth=True))
tryit("ops with dict override: transform_apply({'object': o})", lambda: bpy.ops.object.transform_apply({'object': o2}, scale=True))
def ov():
    with bpy.context.temp_override(object=o2, active_object=o2, selected_objects=[o2], selected_editable_objects=[o2]):
        return bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
tryit('temp_override + transform_apply', ov)
def sas():
    with bpy.context.temp_override(object=o2, active_object=o2, selected_objects=[o2], selected_editable_objects=[o2]):
        r = bpy.ops.object.shade_auto_smooth(angle=math.radians(30))
    return r, [(m.name, m.type) for m in o2.modifiers]
tryit('ops.object.shade_auto_smooth (background)', sas)
def sba():
    with bpy.context.temp_override(object=o2, active_object=o2, selected_objects=[o2], selected_editable_objects=[o2]):
        r = bpy.ops.object.shade_smooth_by_angle(angle=math.radians(30))
    return r, [a.name for a in me2.attributes if not a.name.startswith('.')]
tryit('ops.object.shade_smooth_by_angle', sba)
tryit('mesh.set_sharp_from_angle(angle=0.52)', lambda: (me2.set_sharp_from_angle(angle=0.52), [a.name for a in me2.attributes if not a.name.startswith('.')])[1])
tryit('mesh.vertex_colors.new()', lambda: me2.vertex_colors.new().name)
tryit('mesh.polygons[0].use_freestyle_mark', lambda: me2.polygons[0].use_freestyle_mark)
tryit("modifier_apply(apply_as='DATA')", lambda: bpy.ops.object.modifier_apply(apply_as='DATA', modifier='bo'))
tryit('mesh.validate(verbose=False)', lambda: me2.validate())
tryit('from_pydata bad face then validate', lambda: (lambda mm: (mm.from_pydata([(0,0,0),(1,0,0),(0,1,0)], [], [(0,1,2),(0,1,2),(0,0,1)]), mm.validate())[1])(bpy.data.meshes.new('bad')))
print('== C. what the skill builders actually produce')
def stats(o, evaluated=True):
    dg = bpy.context.evaluated_depsgraph_get(); bm = bmesh.new()
    if evaluated: bm.from_object(o, dg)
    else: bm.from_mesh(o.data)
    bm.normal_update()
    nf = len(bm.faces); sides = Counter(min(len(f.verts), 5) for f in bm.faces)
    val = Counter(len(v.link_edges) for v in bm.verts if not v.is_boundary)
    maxngon = max((len(f.verts) for f in bm.faces), default=0)
    asp = []
    for f in bm.faces:
        ls = [e.calc_length() for e in f.edges]; 
        if min(ls) > 0: asp.append(max(ls) / min(ls))
    asp.sort()
    lens = sorted(e.calc_length() for e in bm.edges)
    nm = sum(1 for e in bm.edges if not e.is_manifold); bd = sum(1 for e in bm.edges if e.is_boundary)
    vol = bm.calc_volume(signed=True) if nm == 0 else None
    r = dict(faces=nf, tri=sides[3], quad=sides[4], ngon=sides[5], quad_pct=round(100 * sides[4] / max(1, nf), 1), max_ngon=maxngon, valence={k: val[k] for k in sorted(val)}, pole6plus=sum(c for k, c in val.items() if k >= 6), aspect_p95=round(asp[int(.95 * len(asp))], 1) if asp else None, aspect_max=round(asp[-1], 1) if asp else None, edge_len_ratio_p95_p5=round(lens[int(.95 * len(lens))] / max(1e-12, lens[int(.05 * len(lens))]), 1), nonmanifold=nm, boundary=bd, signed_volume=None if vol is None else round(vol, 6), zero_edges=sum(1 for l in lens if l < 1e-7))
    bm.free(); return r
mug = b.lathe('mug', [(0,.004),(.030,.004),(.032,0),(.036,0),(.040,.006),(.041,.085),(.0405,.088),(.038,.086),(.0375,.012),(0,.010)], wobble=.004)
print('  lathe mug   ', stats(mug))
grip = b.tube('grip', [(.039,0,.070),(.062,0,.072),(.070,0,.048),(.060,0,.026),(.040,0,.022)], [.006,.005,.005,.005,.006], flat=.7, face=(0,0,1))
print('  tube grip   ', stats(grip))
bx = b.box('bx', (1, .5, .2), round=.01); print('  box round   ', stats(bx), [m.type for m in bx.modifiers])
bx2 = b.box('bx2', (1, 1, 1)); cu = b.box('cut', (.3, 2, .3)); b.cut(bx2, cu); b.bevel(bx2, .01); print('  box cut bev ', stats(bx2), [m.type for m in bx2.modifiers])
t = time.time(); bl = b.blob('bl', [((0,0,0), .1), ((.12,0,0), .08)]); print('  blob        ', stats(bl), round(time.time() - t, 2), 's')
import figure as f
t = time.time(); bd = f.body(1.6, 6); print('  figure.body ', stats(bd.mesh), round(time.time() - t, 2), 's', 'pose arms deg=38; joints', sorted(bd.joints)[:6])
h = f.Head(size=.24, at=(0, 0, 1.36)); print('  figure.Head ', stats(h.mesh if hasattr(h, 'mesh') else h.obj))
# mug + grip: do the shells intersect / are they one closed skin?
def bvh(o):
    dg = bpy.context.evaluated_depsgraph_get(); bm = bmesh.new(); bm.from_object(o, dg); bm.transform(o.matrix_world); t = BVHTree.FromBMesh(bm); return t, bm
t1, b1 = bvh(mug); t2, b2 = bvh(grip); print('  mug x grip overlapping face pairs (parts interpenetrate, not fused):', len(t1.overlap(t2)))
print('== D. voxel remesh drops UVs')
pl = bpy.data.objects.new('uvcube', bpy.data.meshes.new('uvcube')); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1, calc_uvs=True); bm.to_mesh(pl.data); bpy.context.scene.collection.objects.link(pl)
pl.data.remesh_voxel_size = 0.1; before = len(pl.data.uv_layers)
with bpy.context.temp_override(object=pl, active_object=pl, selected_objects=[pl]):
    tryit('voxel_remesh', lambda: bpy.ops.object.voxel_remesh())
print('  uv layers before', before, 'after', len(pl.data.uv_layers), 'faces', len(pl.data.polygons))
