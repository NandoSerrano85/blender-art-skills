import sys, math; sys.path.insert(0, '' + __import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__), '..', '..', '..', 'skills')) + '/blender-modeling/scripts')
import bpy, bmesh, mesh_check, build as b
from mathutils import Vector
def clear():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
def obj(name, bm, smooth=False):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    me.materials.append(bpy.data.materials.new(name))
    return o
def cube(name, size=1.0, at=(0,0,0)):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=size); bmesh.ops.translate(bm, verts=bm.verts, vec=at); return bm
clear()
# 1 inside-out cube
bm = cube('inside_out'); bmesh.ops.reverse_faces(bm, faces=bm.faces); obj('inside_out', bm)
# 2 uniform unapplied scale, no modifiers
o = obj('scaled_uniform', cube('s')); o.scale = (7,7,7)
# 3 nonuniform scale no modifiers
o = obj('scaled_nonuniform_nomod', cube('s2')); o.scale = (1,4,1)
# 4 negative scale
o = obj('neg_scale', cube('n')); o.scale = (-1,1,1)
# 5 unapplied rotation + bevel
o = obj('rotated', cube('r')); o.rotation_euler = (0.3,0.2,0.1)
# 6 loose vertex
bm = cube('loosev'); bm.verts.new((3,3,3)); obj('loose_vert', bm)
# 7 bowtie vertex: two cubes sharing a single vertex
bm = cube('bow'); bmesh.ops.create_cube(bm, size=1, matrix=__import__('mathutils').Matrix.Translation((1,1,1))); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); obj('bowtie_vertex', bm)
# 8 interior face
bm = cube('int'); bm.verts.ensure_lookup_table()
vs = sorted(bm.verts, key=lambda v:(v.co.z, v.co.x, v.co.y)); 
import itertools
top = [v for v in bm.verts if v.co.z>0]; bot=[v for v in bm.verts if v.co.z<0]
a=[v for v in top if v.co.x<0 and v.co.y<0][0]; c=[v for v in top if v.co.x>0 and v.co.y>0][0]; d=[v for v in bot if v.co.x>0 and v.co.y>0][0]; e=[v for v in bot if v.co.x<0 and v.co.y<0][0]
bm.faces.new((a,c,d,e)); obj('interior_face', bm)
# 9 two intersecting shells in one mesh
bm = cube('x'); bmesh.ops.create_cube(bm, size=1, matrix=__import__('mathutils').Matrix.Translation((.5,.3,.2))); obj('intersecting_shells', bm)
# 10 coplanar overlapping faces (z-fight) two objects
obj('zf_a', cube('zfa')); o = obj('zf_b', cube('zfb', 1.0, (0.4,0,0)));
# 11 floating part: cube hovering 1cm above nothing, not touching
obj('floating', cube('fl', .2, (5,5,3)))
# 12 ngons + tris + 8-pole under subsurf: cylinder with ngon caps and triangle fan
bm = bmesh.new(); bmesh.ops.create_cone(bm, segments=32, radius1=.5, radius2=.5, depth=1, cap_ends=True, cap_tris=False); o = obj('ngon_caps_subsurf', bm); o.modifiers.new('s','SUBSURF')
bm = bmesh.new(); bmesh.ops.create_cone(bm, segments=32, radius1=.5, radius2=.5, depth=1, cap_ends=True, cap_tris=True); o = obj('fan_pole32_subsurf', bm); o.modifiers.new('s','SUBSURF')
# 13 wrong modifier order: subsurf before bevel before mirror
o = obj('bad_mod_order', cube('mo')); o.modifiers.new('s','SUBSURF'); o.modifiers.new('b','BEVEL'); o.modifiers.new('m','MIRROR')
# 14 absurd scale: a "mug" 90 m tall
o = obj('mug_giant', cube('mg', 90))
# 15 boolean result with flush cutter (coplanar) -> check evaluated
A = obj('bool_target', cube('bt')); C = obj('bool_cutter', cube('bc', 1.0, (0.5,0,0))); C.hide_render = True
m = A.modifiers.new('B','BOOLEAN'); m.object = C; m.solver = 'EXACT'
# 16 mirror without merge leaves seam: half-cube open at x=0 offset by 1mm
bm = cube('mh', 1, (0.501,0,0)); f=[f for f in bm.faces if f.normal.x < -0.9]; bmesh.ops.delete(bm, geom=f, context='FACES'); o = obj('mirror_gap', bm); mm = o.modifiers.new('m','MIRROR'); mm.use_mirror_merge=True; mm.merge_threshold=0.0005
# 17 thin sliver faces (aspect ratio) 
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=200, size=1); obj('slivers', bm)
# 18 big smooth-shaded cube without sharp edges/bevel (gradient shading artifact)
bm = cube('sm'); 
for f in bm.faces: f.smooth = True
obj('smooth_cube', bm)
rows, total = mesh_check.check()
print('---- summary of what was flagged')
for n, t, notes in rows: print(f'{n:28s} {t:6d} {notes}')
o = bpy.data.objects['neg_scale']; print('neg to_scale', tuple(o.matrix_world.to_scale()), 'det', o.matrix_world.determinant(), 'is_negative', o.matrix_world.is_negative)
