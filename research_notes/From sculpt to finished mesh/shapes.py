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
def _box(bm, at, size):
    made = bmesh.ops.create_cube(bm, size=1)['verts']
    for v in made: v.co = Vector((v.co.x*size[0], v.co.y*size[1], v.co.z*size[2])) + Vector(at)
def chair():
    """seat, four legs, a back of three slats with gaps; fused"""
    bm=bmesh.new(); _box(bm,(0,0,.45),(.42,.42,.05))
    for x in (-.18,.18):
        for y in (-.18,.18): _box(bm,(x,y,.22),(.045,.045,.45))
        _box(bm,(x,.18,.70),(.045,.045,.50))
    for z in (.62,.76,.90): _box(bm,(0,.18,z),(.40,.025,.07))
    o=obj('chair',bm); return fuse(o,.004)
def horned():
    """a head with two curved horns that taper to 4 mm, and two small ears"""
    bm=ico(6,.12)
    for s in (1,-1):
        pts=[Vector((s*(.07+.10*t-.04*t*t),0,.08+.22*t*t+.03*t)) for t in (i/10 for i in range(11))]
        for i in range(10): _tube(bm,pts[i],pts[i+1],.030*(1-i/10)+.004,.030*(1-(i+1)/10)+.004)
        r=bmesh.ops.create_icosphere(bm,subdivisions=4,radius=1)
        for v in r['verts']: v.co=Vector((v.co.x*.008+s*.125,v.co.y*.02,v.co.z*.035))
    recalc(bm); o=obj('horned',bm); return fuse(o,.0025)
def hand():
    """a palm, four fingers with narrow gaps and a thumb"""
    bm=bmesh.new()
    def capsule(a,b,r):
        a,b=Vector(a),Vector(b); _tube(bm,a,b,r,r*.85)
        for c,k in ((a,r),(b,r*.85)):
            for v in bmesh.ops.create_icosphere(bm,subdivisions=3,radius=k)['verts']: v.co+=c
    _box(bm,(0,0,0),(.082,.028,.085))
    for i,l in enumerate((.065,.078,.072,.055)): x=-.031+i*.021; capsule((x,0,.035),(x,0,.045+l),.0095)
    capsule((-.035,0,-.02),(-.085,-.005,.04),.012)
    recalc(bm); o=obj('hand',bm); return fuse(o,.0015)
def dumbbell():
    """two balls and a thin bar across the middle"""
    bm=bmesh.new()
    for x in (-.12,.12):
        for v in bmesh.ops.create_icosphere(bm,subdivisions=5,radius=.06)['verts']: v.co+=Vector((x,0,0))
    _tube(bm,Vector((-.1,0,0)),Vector((.1,0,0)),.008,.008); recalc(bm); o=obj('dumbbell',bm); return fuse(o,.002)
def sleeve():
    """a single-walled tube given a thickness, as the skin asks"""
    bm=bmesh.new(); bmesh.ops.create_cone(bm,cap_ends=False,segments=96,radius1=.06,radius2=.04,depth=.3)
    bmesh.ops.subdivide_edges(bm,edges=[e for e in bm.edges if abs(e.verts[0].co.z-e.verts[1].co.z)>.1],cuts=40,use_grid_fill=True)
    o=obj('sleeve',bm); o.modifiers.new('s','SOLIDIFY').thickness=.008; return o
def sword():
    """a blade of 800 x 50 x 6 mm with a thin edge, a guard, a grip and a pommel"""
    bm=bmesh.new()
    # blade: a flat diamond section, 800 x 50 x 6 mm, with a point
    secs=[(0,.025),(.2,.025),(.4,.025),(.6,.025),(.74,.022),(.8,.001)]
    rings=[]
    for i in range(81):
        z=i*.01
        for (z0,w0),(z1,w1) in zip(secs,secs[1:]):
            if z0<=z<=z1: w=w0+(w1-w0)*(z-z0)/(z1-z0)
        t=.003 if z<.78 else .003*(.8-z)/.02+.0004
        rings.append([bm.verts.new((x,y,z)) for x,y in ((w,0),(w*.5,t),(0,t*1.05),(-w*.5,t),(-w,0),(-w*.5,-t),(0,-t*1.05),(w*.5,-t))])
    for a,b in zip(rings,rings[1:]):
        for k in range(8): bm.faces.new((a[k],a[(k+1)%8],b[(k+1)%8],b[k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    for size,at in (((.18,.03,.025),(0,0,-.0125)),((.03,.022,.17),(0,0,-.11)),((.045,.035,.035),(0,0,-.2))):
        made=bmesh.ops.create_cube(bm,size=1)['verts']
        for v in made: v.co=Vector((v.co.x*size[0],v.co.y*size[1],v.co.z*size[2]))+Vector(at)
    recalc(bm); return fuse(obj('sword',bm),.0015)
MESHES={'ball':ball,'rock':rock,'creature':creature,'shells':shells,'head':head,'chair':chair,'horned':horned,'hand':hand,'dumbbell':dumbbell,'sleeve':sleeve,'sword':sword}
