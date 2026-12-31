"""The penguin of the comparison, built from its input picture with the kit. python3 penguin.py draws a preview."""
from kit import *; import random
from mathutils import noise as N
from nodes import Nodes
def fuse(name,objs,voxel,smooth=10,mat=None):
    o=join(name,objs); m=o.modifiers.new('f','REMESH'); m.mode='VOXEL'; m.voxel_size=voxel; m.use_smooth_shade=True; s=o.modifiers.new('s','SMOOTH'); s.factor=.5; s.iterations=smooth; b.bake(o); o.data.materials.clear(); o.data.materials.append(mat); return o
def rings(name,R,n=128,rib=0,ribs=0,cap=True,mat=None,fold=None):
    """R: (z,rx,ry,cx,cy[,tilt]) rows"""
    vs=[]
    for k,(z,rx,ry,cy) in enumerate(R):
        for i in range(n):
            t=2*math.pi*i/n; g=1+rib*math.cos(ribs*t)+(fold(t,k/(len(R)-1)) if fold else 0); vs.append((rx*g*math.cos(t),cy+ry*g*math.sin(t),z))
    F=[(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(len(R)-1) for i in range(n)]
    if cap: F+=[tuple(range(n-1,-1,-1)),tuple((len(R)-1)*n+i for i in range(n))]
    return b.add(name,vs,F,material=mat)
def smoothrows(P,steps=6): return [tuple(x) for x in b.spline([V((a,c,d)) for a,c,d,_ in P],steps)]
def fur(name,color,tip,length=.012,size=1,grow=(0,0,1),mask=None,color2=None):
    """short lying hair: streaks along `grow`"""
    n=Nodes(name); s=n.scaled(*(26 if abs(g)>.5 else 190 for g in grow)); a=n.noise(1/size,4,.6,co=s); c=n.scaled(*(60 if abs(g)>.5 else 420 for g in grow)); f=n.noise(1/size,3,.6,co=c); tuft=n.noise(22/size,3)
    base=color
    if mask: base=n.mix(mask(n,a),color,color2)
    lo=n.mix(1.0,base,(.62,.62,.66,1),'MULTIPLY'); col=n.mix(n.ramp(a,.36,.60),lo,base); col=n.mix(n.ramp(f,.62,.78,0,.5),col,tip)
    return n.bsdf(col,rough=n.ramp(f,.3,.7,.62,.92),bump=[(a,length*.35),(f,length*.2),(tuft,length*.4)],sheen=.35,sheen_rough=.4)
def face_mask(n,a):
    sep=n.add('SeparateXYZ',{'Vector':n.add('TexCoord').outputs['Object']}); x=n.math('ABSOLUTE',sep.outputs[0]); z=sep.outputs[2]; y=sep.outputs[1]
    def ell(cx,cz,rx,rz):
        u=n.math('DIVIDE',n.math('SUBTRACT',x,cx),rx); w=n.math('DIVIDE',n.math('SUBTRACT',z,cz),rz); return n.math('ADD',n.math('MULTIPLY',u,u),n.math('MULTIPLY',w,w))
    d=n.math('MINIMUM',ell(.090,.700,.068,.085),ell(.075,.600,.135,.062)); d=n.math('ADD',d,n.math('MULTIPLY',n.math('SUBTRACT',a,.5),.35))
    return n.math('MULTIPLY',n.ramp(d,1.0,1.12,1,0),n.ramp(y,-.02,.03,1,0))
def model():
    random.seed(4); P=[]
    shirt=p.plastic('blue shirt','#1c93b8',rough=.26); red=p.plastic('red boots','#c81a12',rough=.24); green=p.fabric('green scarf','#3f9a2c',threads=700); knitB=p.knit('blue wool','#1f6fb4',rows=90); knitY=p.knit('yellow wool','#f0cf2a',rows=90); beakm=p.plastic('beak','#ef8a10',rough=.33); mouth=p.plastic('mouth','#8c1a14',rough=.4); wool=fur('pompom wool','#1c5fae','#3f8fe0',.004)
    black=fur('head feathers','#17171a','#3a3b42',.008,mask=face_mask,color2='#f1f0ee'); grey=fur('flipper feathers','#cfc3c4','#f4eeee',.010); yel=fur('yellow fluff','#f2cc12','#fff07a',.012)
    head=b.blob('head',[((0,.004,.668),(.170,.158,.150)),((0,-.026,.622),(.160,.130,.095))],voxel=.006,material=black); b.roughen(head,.002,40); P.append(head)
    # eyes: ball, iris, pupil, glint, set in the head
    for s,x in (('L',.078),('R',-.078)):
        d=V((x*1.0,-.150,.0)).normalized(); c=V((x,-.1245,.694)); eye=p.plastic('eye ink','#0c0c10',rough=.05) if s=='L' else bpy.data.materials['eye ink']; iris=p.plastic('iris','#6d8fa6',rough=.08) if s=='L' else bpy.data.materials['iris']; white=p.plastic('glint','#ffffff',rough=.1) if s=='L' else bpy.data.materials['glint']
        def disc(name,r,h,off,m,up=0,side=0):
            o=b.lathe(name+'.'+s,[(1.18*z,h*1.18 if z else h*1.18) for z in ()]+[(r,-.012),(r,0),(r*.92,h*.45),(r*.7,h*.75),(r*.38,h*.95),(0,h)],segments=48,material=m); q=d.to_track_quat('Z','Y'); o.scale=(1.22,1.32,1.2); o.rotation_mode='QUATERNION'; o.rotation_quaternion=q; o.location=c+d*off*1.2+V((side,0,up))*1.25+d*.007; return o
        P+= [disc('eye',.028,.012,0,eye),disc('iris',.019,.0072,.0062,iris,-.002),disc('pupil',.0125,.0050,.0100,eye,-.001),disc('glint',.0055,.0030,.0128,white,.009,.006),disc('low glint',.0030,.0020,.0128,white,-.010,-.007)]
    def beak(name,up):
        n=24; vs=[]; F=[]; rows=[(0,.060,.034),(.3,.052,.033),(.6,.034,.026),(.85,.016,.015),(1,.003,.004)] if up else [(0,.044,.022),(.35,.036,.019),(.7,.020,.013),(1,.004,.004)]
        for t,w,h in rows:
            y=-.128-t*(.060 if up else .046); z0=(.640-.016*t*t+.010*(1-t)) if up else .603-.004*t
            for i in range(n): a=2*math.pi*i/n; zz=math.sin(a); vs.append((w*math.cos(a),y,z0+h*(zz if zz>0 else zz*.35)*(1 if up else 1)+(.012*abs(math.cos(a))**3*(1-t) if not up else .010*abs(math.cos(a))**3*(1-t))))
        F=[(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(len(rows)-1) for i in range(n)]+[tuple(range(n-1,-1,-1)),tuple((len(rows)-1)*n+i for i in range(n))]
        o=b.add(name,vs,F,material=beakm); me=o.data
        import bmesh; bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me); bm.free(); b.subdivide(o,2,2); return o
    P+=[beak('beak upper',True),beak('beak lower',False)]
    P.append(b.blob('tongue',[((0,-.136,.622),(.044,.034,.011))],voxel=.003,material=mouth))
    # hat
    tilt=lambda o:(setattr(o,'rotation_euler',(math.radians(-7),0,0)),setattr(o,'location',V((0,.012,.735))-V((0,.012,.735))@__import__('mathutils').Matrix.Rotation(math.radians(7),3,'X').transposed()))[0]
    prof=[(.775,.170,.164),(.735,.180,.174),(.700,.183,.177),(.686,.188,.182),(.683,.195,.189),(.688,.203,.197),(.715,.206,.200),(.750,.203,.197),(.785,.193,.187),(.797,.186,.180),(.795,.176,.170)]
    brim=rings('hat brim',[(z,rx,ry,.008) for z,rx,ry in smoothrows([(*r,0) for r in prof],4)],n=440,rib=.012,ribs=55,cap=False,mat=knitY); P.append(brim)
    prof=[(.770,.182,.176),(.800,.181,.175),(.835,.160,.155),(.870,.122,.118),(.898,.078,.076),(.914,.040,.039),(.921,.010,.010)]
    crown=rings('hat crown',[(z,rx,ry,.008+.10*max(0,z-.8)) for z,rx,ry in smoothrows([(*r,0) for r in prof],5)],n=440,rib=.009,ribs=55,mat=knitB); b.roughen(crown,.004,9,3); P.append(crown)
    pom=b.blob('pompom',[((0,.022,.940),.066)],voxel=.0013,smooth=2,material=wool); cen=V((0,.022,.940)); dirs=[]
    for i in range(1100): z=1-2*(i+.5)/1100; r=math.sqrt(1-z*z); a=i*2.399963; dirs.append((V((r*math.cos(a),r*math.sin(a),z)),random.uniform(.8,1.2)))
    from mathutils.kdtree import KDTree
    kd=KDTree(1100); [kd.insert(d,i) for i,(d,_) in enumerate(dirs)]; kd.balance()
    for v in pom.data.vertices: d=(v.co-cen).normalized(); (_,i,dist)=kd.find(d); v.co=cen+d*(.066+.020*dirs[i][1]*max(0,1-dist/.058)**.7)
    P.append(pom)
    # shirt: body, two sleeves, fused; leather-like creases
    B=[(.176,.150,.132),(.180,.166,.147),(.200,.170,.151),(.30,.163,.148),(.40,.147,.136),(.47,.122,.115),(.515,.085,.085),(.53,.06,.06)]
    body=rings('b',[(z,rx,ry,0) for z,rx,ry in smoothrows([(*r,0) for r in B],5)],n=96,mat=shirt); sl=[]
    for s in (1,-1): sl.append(b.tube('s',[(.07*s,0,.455),(.13*s,0,.440),(.172*s,-.002,.402),(.200*s,-.004,.360)],[.060,.066,.062,.061],segments=40,material=shirt))
    sh=fuse('shirt',[body]+sl,.0042,14,shirt)
    for v in sh.data.vertices:
        c=v.co; pit=math.exp(-((abs(c.x)-.135)**2+(c.z-.375)**2)/.0035); hem=math.exp(-((c.z-.200)/.004)**2) if abs(c.x)<.18 else 0; w=N.fractal(V((c.x*16,c.y*16,c.z*7)),1,2,3)*.0032+N.fractal(V((c.x*60,c.y*60,c.z*42)),1,2,2)*.0007; dia=math.sin((c.z*1.0-abs(c.x)*.9)*95)*.0045*pit
        v.co+=v.normal*(w+dia-.0022*hem)
    P.append(sh)
    # scarf
    n=160; m=36; vs=[]
    for i in range(n):
        a=2*math.pi*i/n; c=V((.146*math.cos(a),.004+.128*math.sin(a),.532+.012*math.sin(a)+.004*math.sin(3*a+1))); out=V((math.cos(a),math.sin(a),0))
        for j in range(m):
            t=2*math.pi*j/m; fold=1+.10*math.sin(3*t+2.2*math.sin(a*2)+a)+.05*math.sin(5*t-a*3); pinch=1-.35*math.exp(-((a-math.pi*1.5)/.22)**2); vs.append(c+out*(.034*fold*math.cos(t))+V((0,0,.036*fold*pinch*math.sin(t))))
    P.append(b.add('scarf',vs,[(i*m+j,((i+1)%n)*m+j,((i+1)%n)*m+(j+1)%m,i*m+(j+1)%m) for i in range(n) for j in range(m)],material=green))
    kn=b.blob('scarf knot',[((0,-.160,.522),(.030,.024,.034)),((.020,-.156,.520),(.020,.020,.028)),((-.020,-.156,.520),(.020,.020,.028))],voxel=.0025,material=green)
    for v in kn.data.vertices: v.co+=v.normal*.0028*math.sin(v.co.x*330+v.co.z*40)
    P.append(kn)
    # flippers
    for s,k in ((1,'L'),(-1,'R')):
        f=b.blob('flipper.'+k,[((s*(.180+.080*t),.006+.012*t,.385-.185*t),(.040-.014*t,.026-.012*t,.050-.020*t)) for t in [i/12 for i in range(13)]],voxel=.004,material=grey); b.roughen(f,.0016,60,s+2); P.append(f)
        P.append(b.blob('boot.'+k,[((s*.090,0,.060),(.044,.044,.050)),((s*.092,-.01,.030),(.050,.060,.028))]+[((s*(.095+.030*q)+.0*q,-.062-.012*(1-abs(q)),.017),(.019,.040,.016)) for q in (-1.15,0,1.15)]+[((s*(.095+.038*q),-.098-.014*(1-abs(q)),.012),(.009,.016,.010)) for q in (-1.15,0,1.15)],voxel=.0032,smooth=5,material=red))
    tr=b.blob('trousers',[((0,0,.185),(.150,.132,.062)),((.082,0,.140),(.076,.080,.058)),((-.082,0,.140),(.076,.080,.058)),((.086,0,.105),(.066,.068,.030)),((-.086,0,.105),(.066,.068,.030))],voxel=.004,material=yel)
    for v in tr.data.vertices:
        low=max(0,1-(v.co.z-.078)/.03); v.co+=v.normal*(N.noise(V((v.co.x*70,v.co.y*70,v.co.z*24)))*.006); v.co.z-=low*.016*max(0,N.noise(V((v.co.x*110,v.co.y*110,1))))
    P.append(tr); bpy.context.view_layer.update()
    for o in (brim,crown): o.data.transform(__import__('mathutils').Matrix.Translation((0,.016,.762))@__import__('mathutils').Matrix.Rotation(math.radians(-17),4,'X')@__import__('mathutils').Matrix.Translation((0,-.012,-.735)))
    pom.data.transform(__import__('mathutils').Matrix.Translation((0,.016,.762))@__import__('mathutils').Matrix.Rotation(math.radians(-17),4,'X')@__import__('mathutils').Matrix.Translation((0,-.012,-.735)))
    import pbr
    for o in P: b.bake(o); (pbr.box_uv(o) if o.name.split('.')[0] in ('hat brim','hat crown','scarf','scarf knot') else None)
    return P
if __name__=='__main__': P=model(); print(len(P),'parts',sum(len(o.data.polygons) for o in P)); preview('penguin',(0,30,170))
