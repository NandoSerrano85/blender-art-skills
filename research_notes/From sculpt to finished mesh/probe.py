"""The measurements of note.md:  python probe.py   (the bpy module, about five minutes). shapes.py makes the five meshes."""
import os, sys, bisect; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shapes import *
import time
from mathutils.bvhtree import BVHTree
def tree(o):
    me=o.data; return BVHTree.FromPolygons([v.co for v in me.vertices],[tuple(p.vertices) for p in me.polygons])
def pts(o, n=20000):
    me=o.data; me.calc_loop_triangles(); T=me.loop_triangles
    rng=random.Random(1); acc=0; cum=[]
    for t in T: acc+=t.area; cum.append(acc)
    import bisect
    out=[v.co.copy() for v in me.vertices][::max(1,len(me.vertices)//5000)]
    for i in range(n):
        t=T[min(len(T)-1,bisect.bisect(cum,rng.random()*acc))]
        a,b,c=(me.vertices[j].co for j in t.vertices); r1=math.sqrt(rng.random()); r2=rng.random()
        out.append(a*(1-r1)+b*(r1*(1-r2))+c*(r1*r2))
    return out
def dist(a,b):
    size=max(max(v.co[i] for v in a.data.vertices)-min(v.co[i] for v in a.data.vertices) for i in range(3))
    res=[]
    for x,y in ((a,b),(b,a)):
        t=tree(y); d=sorted(t.find_nearest(p)[3] for p in pts(x)); res+= [d[-1]*1000, d[int(.99*len(d))]*1000]
    return 'sculpt->res max %.2f p99 %.2f | res->sculpt max %.2f p99 %.2f mm (size %.0f mm)'%(*res,size*1000)
def quad(o):
    me=o.data; bm=bmesh.new(); bm.from_mesh(me)
    n=len(bm.faces); q=sum(len(f.verts)==4 for f in bm.faces)
    ang=[]; 
    for f in bm.faces:
        if len(f.verts)==4: ang+= [abs(math.degrees(l.calc_angle())-90) for l in f.loops]
    asp=[]
    for f in bm.faces:
        l=sorted(e.calc_length() for e in f.edges); asp.append(l[-1]/max(l[0],1e-9))
    asp.sort(); ang.sort()
    poles=sum(len(v.link_edges)!=4 and not v.is_boundary for v in bm.verts); val6=sum(len(v.link_edges)>=6 for v in bm.verts)
    nm=sum(not e.is_manifold for e in bm.edges); bnd=sum(e.is_boundary for e in bm.edges)
    seen=set(); shells=0
    for v in bm.verts:
        if v in seen: continue
        shells+=1; st=[v]; seen.add(v)
        while st:
            a=st.pop()
            for e in a.link_edges:
                b=e.other_vert(a)
                if b not in seen: seen.add(b); st.append(b)
    bm.free()
    return f'faces {n} quad {q/n:.3f} angle-off-90 med {ang[len(ang)//2] if ang else -1:.0f} p95 {ang[int(.95*len(ang))] if ang else -1:.0f} aspect med {asp[n//2]:.2f} p95 {asp[int(.95*n)]:.2f} poles {poles/len(me.vertices):.3f} v6+ {val6} nonmanifold {nm} shells {shells}'
def copy(o):
    c=o.copy(); c.data=o.data.copy(); bpy.context.scene.collection.objects.link(c); return c
def act(o):
    for x in bpy.context.view_layer.objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active=o
def voxel(o,s):
    c=copy(o); act(c); c.data.remesh_voxel_size=s; t=time.time(); r=bpy.ops.object.voxel_remesh(); return c,r,time.time()-t
def quadri(o,faces,seed=0,**kw):
    c=copy(o); act(c); t=time.time()
    try: r=bpy.ops.object.quadriflow_remesh(mode='FACES',target_faces=faces,seed=seed,**kw)
    except Exception as e: r='ERR '+str(e).strip()
    return c,r,time.time()-t
def area(o): return sum(p.area for p in o.data.polygons)


def scaled_qf(src, faces, sculpt, seed=0, mirror=False):
    c = copy(src); k = 100 / max(sculpt.dimensions)
    for v in c.data.vertices: v.co *= k
    c.data.use_mirror_x = mirror
    q, r, t = quadri(c, faces, seed=seed, use_mesh_symmetry=mirror)
    if r == {'FINISHED'}:
        for v in q.data.vertices: v.co /= k
    return q, r, t


print(bpy.app.version_string)
for name, make in MESHES.items():
    reset(); o = make(); A = area(o); print(f'== {name}: {quad(o)}')
    for F in (2000, 6000):
        for times in (4, 8, 16, 32):
            v, _, tv = voxel(o, (A / (F * times)) ** .5); q, r, t = scaled_qf(v, F, o)
            print(f' {F} faces, input {times}x: voxel {tv:.2f}s, QuadriFlow {r} {t:.1f}s', dist(o, q) if r == {'FINISHED'} else '')
    v, _, _ = voxel(o, (A / 12000) ** .5); _, r, _ = quadri(v, 2000); print(' QuadriFlow unscaled:', r)
    d = copy(o); m = d.modifiers.new('d', 'DECIMATE'); d.data.calc_loop_triangles(); m.ratio = 4000 / len(d.data.loop_triangles); act(d); bpy.ops.object.modifier_apply(modifier='d')
    print(' decimate to 4,000 triangles:', dist(o, d))
    q, r, _ = scaled_qf(v, 2000, o)
    for method in ('NEAREST_SURFACEPOINT', 'PROJECT', 'TARGET_PROJECT', 'NEAREST_VERTEX'):
        c = copy(q); act(c); m = c.modifiers.new('w', 'SHRINKWRAP'); m.target = o; m.wrap_method = method
        if method == 'PROJECT': m.use_negative_direction = True
        bpy.ops.object.modifier_apply(modifier='w'); print(' shrinkwrap', method, dist(o, c))
