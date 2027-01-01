import bpy, bmesh, math, os, random, sys
from mathutils import Vector, noise
sys.path[:0]=[os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','skills','blender-character-modeling','scripts')]
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
def obj(name, bm):
    me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o); return o
def recalc(bm): bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
def ico(sub=6, r=1.0):
    bm=bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r); return bm
def bump(v, at, rad, h):
    d=(v-at.normalized()*v.length).length
    return h*math.exp(-(d/rad)**2)
def ball(sub=7):
    """a head-sized sculpted ball: nose, two eye hollows, a mouth groove, fine bumps"""
    bm=ico(sub,.12)
    F=[(Vector((0,-1,0)),.022,.030),(Vector((.38,-1,.28)),.028,-.016),(Vector((-.38,-1,.28)),.028,-.016),(Vector((1,0,0)),.02,.025),(Vector((-1,0,0)),.02,.025)]
    for v in bm.verts:
        d=v.co.normalized(); h=sum(bump(v.co,a,r,k) for a,r,k in F)
        if d.y<-.5: h-=.006*math.exp(-((v.co.z+.045)/.006)**2)*math.exp(-(v.co.x/.04)**2)
        h+=.0012*noise.noise(v.co*90)
        v.co+=d*h
    return obj('ball',bm)
def rock(sub=7, seed=3):
    bm=ico(sub,.5)
    for v in bm.verts:
        d=v.co.normalized(); n=noise.fractal(d*1.7+Vector((seed,0,0)),.8,2,5)
        r=.5*(1+.28*n); p=d*r
        p.z*=.7; 
        # flat cuts give hard edges
        for nrm,k in ((Vector((.6,-.5,.62)).normalized(),.30),(Vector((-.8,.2,.1)).normalized(),.36)):
            s=p.dot(nrm)-k
            if s>0: p-=nrm*s
        v.co=p
    return obj('rock',bm)
def _tube(bm, a, b, ra, rb, n=24, m=16):
    d=(b-a).normalized(); u=d.orthogonal().normalized(); w=d.cross(u); rings=[]
    for i in range(m+1):
        t=i/m; c=a.lerp(b,t); r=ra+(rb-ra)*t
        rings.append([bm.verts.new(c+(u*math.cos(2*math.pi*k/n)+w*math.sin(2*math.pi*k/n))*r) for k in range(n)])
    for i in range(m):
        for k in range(n): bm.faces.new((rings[i][k],rings[i][(k+1)%n],rings[i+1][(k+1)%n],rings[i+1][k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
def fuse(o, voxel):
    bpy.context.view_layer.objects.active=o; o.select_set(True)
    o.data.remesh_voxel_size=voxel; bpy.ops.object.voxel_remesh(); o.select_set(False); return o
def creature():
    """body, head, two thin ears (6 mm thick on a 40 cm animal), four legs, a thin tail; one fused skin"""
    bm=bmesh.new()
    def ball_(c,s):
        r=bmesh.ops.create_icosphere(bm,subdivisions=5,radius=1)
        for v in r['verts']: v.co=Vector((v.co.x*s[0],v.co.y*s[1],v.co.z*s[2]))+Vector(c)
    ball_((0,0,.18),(.09,.14,.09)); ball_((0,-.14,.28),(.075,.07,.07))
    for s in (1,-1):
        r=bmesh.ops.create_icosphere(bm,subdivisions=5,radius=1)
        for v in r['verts']:
            p=Vector((v.co.x*.032,v.co.y*.004,v.co.z*.085)); p.rotate(__import__('mathutils').Euler((0,s*.4,0)))
            v.co=p+Vector((s*.065,-.13,.40))
        _tube(bm,Vector((s*.055,-.08,.16)),Vector((s*.06,-.09,.0)),.028,.02); _tube(bm,Vector((s*.055,.08,.16)),Vector((s*.06,.09,.0)),.032,.022)
    _tube(bm,Vector((0,.12,.2)),Vector((0,.3,.33)),.016,.004)
    recalc(bm); o=obj("creature",bm); return fuse(o,.0025)
def shells():
    """several closed shells: a box-like body, two loose eyeballs, a button that floats, a horn that sinks into the body"""
    bm=bmesh.new()
    def ball_(c,s,sub=5):
        r=bmesh.ops.create_icosphere(bm,subdivisions=sub,radius=1)
        for v in r['verts']: v.co=Vector((v.co.x*s[0],v.co.y*s[1],v.co.z*s[2]))+Vector(c)
    ball_((0,0,0),(.2,.16,.2),6); ball_((.07,-.18,.05),(.035,)*3); ball_((-.07,-.18,.05),(.035,)*3); ball_((0,-.19,-.08),(.012,)*3,4)
    _tube(bm,Vector((0,0,.15)),Vector((0,0,.36)),.05,.004)
    recalc(bm); return obj("shells",bm)
def head():
    import figure as f
    h=f.Head(size=.24, at=(0,0,1.36)); return h.mesh
MESHES={'ball':ball,'rock':rock,'creature':creature,'shells':shells,'head':head}
