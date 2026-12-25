"""Cel-shaded windmill on a floating island, Eevee.
    python windmill.py out.png 100              the still (the number is the size in percent)
    python windmill.py out.webp 50 loop         the loop, drawn on twos"""
import sys, math, random, os
import os; K = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills') + os.sep
if '--' in sys.argv: sys.argv = [__file__] + sys.argv[sys.argv.index('--') + 1:]       # blender -b -P file.py -- arguments
for d in ('blender-modeling','blender-cel-shading','blender-character-animation'): sys.path.insert(0,K+d+'/scripts')
import bpy
from mathutils import Vector, noise, Matrix
import build as b, toon as t, motion as m
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
SIZE=(1280,1600); OUT=sys.argv[1]; PCT=int(sys.argv[2])
t.setup(SIZE); bpy.context.scene.render.resolution_percentage=PCT
t.light((-.74,-.36,.58),cast=True)
R=random.Random(4)
INK='#3b2b4a'
# palette: warm light, violet shadow, one red accent
C=dict(grass='#9ccf5a',grass2='#7dbb52',rock='#c99b7c',rock2='#b3826b',wall='#fff3dc',roof='#e5604d',wood='#b0713f',sail='#fffaf0',stone='#d6cfc6',path='#f0d6a0',leaf='#6fb356',leaf2='#8ccb5e',door='#4c8fa3',glass='#ffe08a',trunk='#8d5a3c',flower='#ff9db5')
M={k:t.toon(k,v) for k,v in C.items()}
M['grass']=t.toon('grass',C['grass'],shadow='#5aa06a',soft=.02,cast=True)
M['rock']=t.toon('rock',C['rock'],shadow='#8a5f7a',deep='#6b4a72',deep_at=-.5,fade=('#a88fc4',0.2,-3.6))
M['roof']=t.toon('roof',C['roof'],shadow='#a83a58',cast=True)
M['stone']=t.toon('stone',C['stone'],shadow='#a79dbb',cast=True); M['path']=t.toon('path',C['path'],shadow='#c79a92',cast=True)
M['wall']=t.toon('wall',C['wall'],shadow='#c9b3d6',fade=('#e9c9b8',1.1,.2),cast=True)
M['leaf']=t.toon('leaf',C['leaf'],shadow='#3f7f6a',deep='#33677099'[:7],deep_at=-.45,texture='brush',texture_scale=.6,soft=.02)
M['leaf2']=t.toon('leaf2',C['leaf2'],shadow='#4f9468',texture='brush',texture_scale=.8,soft=.02)
M['sail']=t.toon('sail',C['sail'],shadow='#bfb4dd')
# ---------------- island: a disc of turf over a hanging cone of rock
def island(cx,cy,cz,r,depth,seed,rings=26,seg=96):
    off=Vector((seed*7.1,seed*3.3,0)); v=[];f=[]
    def edge(a): return r*(1+.16*noise.noise(Vector((math.cos(a)*1.3,math.sin(a)*1.3,0))+off)+.05*noise.noise(Vector((math.cos(a)*4,math.sin(a)*4,3))+off))
    top=lambda x,y,e: .10*r*(1-min(1,math.hypot(x,y)/e)**2)+.03*r*noise.noise(Vector((x/r*2,y/r*2,5))+off)
    prof=[(k/8,None) for k in range(1,9)]
    v.append((0,0,top(0,0,r)))
    for k,_ in prof:
        for i in range(seg):
            a=6.28318*i/seg; e=edge(a); x,y=e*k*math.cos(a),e*k*math.sin(a); v.append((x,y,top(x,y,e) if k<1 else -.015*r))
    lip=8*seg+1
    for j in range(1,3):
        for i in range(seg):
            a=6.28318*i/seg; e=edge(a)*(1.015 if j==1 else .985); w=.055+.05*noise.noise(Vector((i*.45,j,seed)))+.035*math.sin(i*1.9)
            v.append((e*math.cos(a),e*math.sin(a),-(.05*r if j==1 else (.05+w)*r)))
    for j in range(1,rings+1):
        u=j/rings
        for i in range(seg):
            a=6.28318*i/seg; e=edge(a)*.955
            # vertical facets: the rock breaks into columns that end at different heights
            col=math.floor(i/seg*17); h=.75+.5*abs(noise.noise(Vector((col*1.7,seed,2))))
            k=max(.0,1-(u/h)**1.55); w=(i/seg*17)%1; led=.05*math.floor(u*5+2*noise.noise(Vector((col*2.3,seed,7))))%.1
            k=k*(1+.16*(noise.noise(Vector((col*3.1,seed,1)))+.35)-.10*abs(w-.5)*2-led*1.2)
            x,y=e*k*math.cos(a),e*k*math.sin(a); z=-.06*r-depth*min(u,h)-.03*r*noise.noise(Vector((x*3/r,y*3/r,u*4)))
            v.append((x*(1+.12*noise.noise(Vector((u*5,col,seed)))),y,z))
    n=(len(v)-1)//seg
    for i in range(seg): f.append((0,1+i,1+(i+1)%seg))
    for j in range(n-1):
        for i in range(seg): a,b_=1+j*seg+i,1+j*seg+(i+1)%seg; f.append((a,a+seg,b_+seg,b_))
    o=b.add(f'island{seed}',v,f,material=M['grass']); o.data.materials.append(M['rock'])
    for q in o.data.polygons:
        if q.index>=seg+(8+1)*seg: q.material_index=1
    o.location=(cx,cy,cz); b.smooth_by_angle(o,34); return o,edge,top
isl,edge,top=island(0,0,0,1.9,3.3,1)
# ---------------- windmill
bx,by=.30,.35; gz=lambda x,y: top(x,y,edge(math.atan2(y,x)))
z0=gz(bx,by)-.03; P=[]
P.append(b.lathe('base',[(0,0),(.60,0),(.62,.03),(.60,.20),(.575,.235),(0,.235)],segments=64,material=M['stone']))
tw=b.lathe('tower',[(.545,.2),(.52,.5),(.455,1.0),(.405,1.4),(.385,1.62),(.40,1.66),(0,1.66)],segments=64,material=M['wall']); P.append(tw)
for h,rr in ((.93,.478),(1.60,.402)): P.append(b.lathe('band',[(rr-.02,h-.03),(rr+.02,h-.03),(rr+.022,h+.03),(rr-.02,h+.03)],segments=64,material=M['wood']))
roof=b.lathe('roof',[(0,1.64),(.50,1.64),(.515,1.665),(.50,1.70),(.40,1.86),(.27,2.05),(.13,2.24),(.03,2.38),(0,2.40)],segments=64,material=M['roof']); P.append(roof)
for j,(h,rr) in enumerate(((1.80,.435),(1.935,.347),(2.07,.253),(2.20,.160))):   # rows of tiles, drawn as scallops
    k=22-4*j; q=[]
    for i in range(k*8+1):
        a=6.28318*i/(k*8); q.append((math.cos(a)*(rr+.006+.012*abs(math.sin(a*k/2))),math.sin(a)*(rr+.006+.012*abs(math.sin(a*k/2))),h+.03-.05*abs(math.sin(a*k/2))))
    P.append(b.tube('tiles',q,.0045,6,steps=1,material=t.flat('tile line','#a83a58')))
P.append(b.lathe('knob',[(0,2.36),(.035,2.38),(.045,2.43),(.03,2.475),(0,2.49)],material=M['glass']))
def on_wall(a,h,rr,parts):                                     # stand parts (built facing -Y) on the round wall
    g=b.group('g',parts); g.rotation_euler=(0,0,a); g.location=(math.sin(a)*rr,-math.cos(a)*rr,h); return g
def arch(w,h,d,mat,name):
    pts=[(-w/2,0),(w/2,0)]+[(w/2*math.cos(math.pi*i/14),h-w/2+w/2*math.sin(math.pi*i/14)) for i in range(15)]
    n=len(pts); v=[(x,y_,z) for y_ in (-d/2,d/2) for x,z in pts]
    return b.add(name,v,[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]+[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)],material=mat)
def rim(w,h,mat,r_=.02): return b.tube('rim',[(-w/2,-.02,0),(-w/2,-.02,h-w/2)]+[(w/2*math.cos(math.pi*(1-i/12)),-.02,h-w/2+w/2*math.sin(math.pi*i/12)) for i in range(1,12)]+[(w/2,-.02,h-w/2),(w/2,-.02,0)],r_,10,material=mat)
D=-.62
P.append(on_wall(D,.2,.535,[arch(.27,.47,.09,M['door'],'door'),rim(.29,.485,M['wood'],.024)]+[b.box('plank',(.008,.02,.40),(x,-.046,.22),round=0,material=t.flat('dk','#2f5f78')) for x in (-.045,.045)]+[b.lathe('handle',[(0,-.014),(.014,0),(0,.014)],segments=16,material=M['glass'])]))
for a,h,rr in ((-.62,1.12,.436),(.72,.70,.492)):
    P.append(on_wall(a,h,rr,[arch(.17,.26,.07,M['glass'],'win'),rim(.18,.27,M['wood'],.017),b.box('sill',(.25,.07,.026),(0,-.03,-.008),round=.006,material=M['wood']),b.box('bar',(.012,.02,.25),(0,-.036,.125),round=0,material=M['wood']),b.box('bar2',(.165,.02,.012),(0,-.036,.125),round=0,material=M['wood'])]))
mill=b.group('mill',P); mill.location=(bx,by,z0)
# sails: face the camera a little to the left
hub=bpy.data.objects.new('sails',None); bpy.context.scene.collection.objects.link(hub)
S=[b.lathe('axle',[(0,0),(.075,0),(.085,.02),(.07,.09),(.03,.13),(0,.135)],segments=32,material=M['wood'])]
S[0].rotation_euler=(math.pi/2,0,0)
for k in range(4):
    a=k*math.pi/2; w=[]
    w.append(b.box('spar',(.036,.036,1.18),(0,-.05,.62),round=.006,material=M['wood']))
    n=10; cl=[]
    for i in range(n+1):
        for j in range(5): cl.append((.045+.235*j/4,-.045-.018*math.sin(math.pi*j/4)*math.sin(math.pi*i/n),.24+.93*i/n))
    c=b.add('cloth',cl,[(i*5+j,i*5+j+1,(i+1)*5+j+1,(i+1)*5+j) for i in range(n) for j in range(4)],material=M['sail']); b.solidify(c,.012); w.append(c)
    for i in range(5): w.append(b.box('batten',(.28,.016,.018),(.155,-.066-.006*(i not in (0,4)),.24+.93*i/4),round=.003,material=M['wood']))
    w.append(b.box('edge',(.018,.018,.95),(.29,-.045,.705),round=.003,material=M['wood']))
    g=b.group('blade',w); g.rotation_euler=(0,a,0); S.append(g)
sails=b.group('sails spin',S)
ha=-.40; sails.location=(bx+math.sin(ha)*.50,by-math.cos(ha)*.50,z0+1.52); sails.rotation_mode='XYZ'; sails.rotation_euler=(0,math.radians(22),ha)
ax=b.tube('shaft',[(bx,by,z0+1.55),(sails.location.x,sails.location.y,z0+1.52)],.05,12,material=M['wood'])
# ---------------- garden
def blobtree(x,y,s,mat,seed):
    r=random.Random(seed); z=gz(x,y)
    tr=b.tube('trunk',[(x,y,z-.05),(x+.02*s,y,z+.25*s),(x-.01*s,y,z+.55*s)],[.075*s,.05*s,.035*s],12,material=M['trunk'])
    import bmesh; bm=bmesh.new()
    for i in range(16):
        d=Vector((r.gauss(0,1),r.gauss(0,1),r.gauss(0,.8))).normalized(); q=d*.26*s; bmesh.ops.create_icosphere(bm,subdivisions=3,radius=r.uniform(.15,.24)*s,matrix=Matrix.Translation(q))
    me=bpy.data.meshes.new('crown'); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new('crown',me); bpy.context.scene.collection.objects.link(o); o.location=(x,y,z+.82*s)
    t.round_normals(o,(0,0,0),.6); me.materials.append(mat); return [tr,o]
T=blobtree(-1.12,.35,1.25,M['leaf'],3)+blobtree(1.30,-.05,.80,M['leaf2'],5)+blobtree(1.02,.85,1.15,M['leaf'],8)+blobtree(-.68,.95,.9,M['leaf2'],11)
fence=[]
def post_line(a0,a1,n):
    pts=[]
    for i in range(n):
        a=a0+(a1-a0)*i/(n-1); e=edge(a)*.90; x,y=e*math.cos(a),e*math.sin(a); z=gz(x,y); pts.append(Vector((x,y,z)))
        o=b.box('post',(.045,.045,.24),(x,y,z+.10),round=.008,material=M['wood']); o.rotation_euler=(0,0,a); fence.append(o)
    for h in (.09,.17): fence.append(b.tube('rail',[q+Vector((0,0,h)) for q in pts],.013,8,material=M['wood']))
post_line(-2.55,-1.95,5); post_line(-1.20,-.25,7)
# path from the door to the edge
door=Vector((bx+math.sin(D)*.6,by-math.cos(D)*.6,0)); path=[]
for i in range(7):
    u=i/6; x=door.x+(-.18-door.x)*u-.10*math.sin(u*3.1); y=door.y+(-1.55-door.y)*u; s=.125+.03*u
    o=b.lathe('step',[(0,0),(s*.96,0),(s,.012),(s*.9,.03),(0,.034)],segments=28,wobble=.10,seed=i,material=M['path']); o.location=(x+R.uniform(-.03,.03),y,gz(x,y)-.004); o.scale=(1.15,.8,1); path.append(o)
tuft=[]
for i in range(70):
    a=R.uniform(-3.1,.1); k=R.uniform(.25,.93)**.6; e=edge(a)*k; x,y=e*math.cos(a),e*math.sin(a)
    if (Vector((x,y))-Vector((bx,by))).length<.72 or abs(x+.12-.05*y)<.24 and y<-.1: continue
    z=gz(x,y)
    if i%3: 
        for j in range(3): l=b.leaf('blade',.10+.03*R.random(),.022,bend=.5,cup=.1,material=M['grass2']); l.location=(x+.02*j,y,z-.005); l.rotation_euler=(math.radians(62),0,R.uniform(-.5,.5)+(j-1)*.7); tuft.append(l)
    else:
        q=b.lathe('flower',[(0,0),(.020,.004),(.030,.018),(.018,.028),(0,.024)],segments=20,material=M['flower'] if i%2 else M['sail']); q.location=(x,y,z+.05); tuft.append(q); tuft.append(b.tube('stem',[(x,y,z-.01),(x,y,z+.055)],.005,6,material=M['grass2']))
# little island and rope bridge feel: a second rock in the distance
i2,e2,t2=island(-2.75,3.2,-1.05,.70,1.2,6); i3,e3,t3=island(3.3,4.6,1.9,.55,1.0,9)
for (cx,cy,cz,s,ed) in ((-2.75,3.2,-1.0,.9,8),(3.3,4.6,1.95,.65,9)):
    r=random.Random(ed); import bmesh; bm=bmesh.new()
    for i in range(12): d=Vector((r.gauss(0,1),r.gauss(0,1),r.gauss(0,.8))).normalized()*.2*s; bmesh.ops.create_icosphere(bm,subdivisions=3,radius=r.uniform(.13,.2)*s,matrix=Matrix.Translation(d))
    me=bpy.data.meshes.new('crown'); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new('crown',me); bpy.context.scene.collection.objects.link(o); o.location=(cx,cy,cz+.42*s); t.round_normals(o,(0,0,0),.6); me.materials.append(M['leaf2']); T.append(o)
# ---------------- camera
sc=bpy.context.scene; cd=bpy.data.cameras.new('cam'); cam=bpy.data.objects.new('cam',cd); sc.collection.objects.link(cam); sc.camera=cam
cd.lens=62; cd.sensor_width=36; cam.location=(-1.3,-11.3,2.35); aim=Vector((.02,0,-.22)); cam.rotation_euler=(aim-cam.location).to_track_quat('-Z','Y').to_euler(); cd.clip_end=400
bpy.context.view_layer.update()
# ---------------- lines, thickness decided on screen: big forms thick, details thin
W=lambda px_,at: t.px(px_*SIZE[1]/1600,at)
for o in bpy.data.objects:
    if o.type!='MESH' or o.name.startswith(('blade.0','plank','bar','tiles')) and o.type!='EMPTY': continue
    nme=o.name.split('.')[0]
    big=nme in('island1','tower','roof','base','crown'); far=nme in('island6','island9') or o.matrix_world.translation.y>2.5
    if nme in ('stem','batten','edge','tiles'): w=1.7
    elif far: w=2.0
    elif big: w=4.2
    else: w=2.6
    t.ink(o,W(w,o.matrix_world.translation if o.name.startswith(('island','crown')) else Vector((bx,by,1))),INK if not far else '#6f6a9a')
t.creases(isl,W(2.2,Vector((0,0,0))),34,INK,material_edges=False,only=lambda p:p.z<-.18)
# ---------------- sky
t.sky('#4aa5e6','#fbeed9','#a8dcf0',.10,.95)
back=Vector((cam.matrix_world.to_quaternion()@Vector((0,0,-1)))); right=cam.matrix_world.to_quaternion()@Vector((1,0,0)); up=cam.matrix_world.to_quaternion()@Vector((0,1,0))
CL=[]
def place(sx,sy,d,size,seed,shadow,puffs=22,tall=.62,haze=None):
    h=d*36/62/2; p=cam.location+back*d+right*sx*h*SIZE[0]/SIZE[1]+up*sy*h
    o=t.cloud(f'cloud{seed}',p,size,'#ffffff',shadow,seed,puffs,tall,haze); CL.append((o,p.copy(),d)); return o
place(-.80,.30,44,4.4,2,'#b4d2ee',24,.75,'#cfe6f3'); place(.98,.02,50,5.2,5,'#bdd6ee',26,.7,'#d5e9f1'); place(.62,.80,62,3.0,14,'#a9cdec',16,.45)
place(-.62,-.78,36,4.6,7,'#d3c5e0',26,.7,'#f3dfe0'); place(.62,-.92,31,4.6,9,'#d9c4dc',26,.75,'#f8e3dc'); place(-.05,-1.22,26,4.4,12,'#dcc3d8',26,.6,'#fae6da'); place(-.30,-.42,70,4.2,21,'#c3d8ee',20,.4,'#dcebf0')
if __name__=='__main__' and len(sys.argv)<4:
    sc.render.filepath=OUT; bpy.ops.render.render(write_still=True); print('objects',len(bpy.data.objects))

elif sys.argv[3]=='loop':
    sc.render.fps=24; N=48
    a=math.radians(22); m.key(sails,'rotation_euler',{1:a,1+N:a+math.pi/2},index=1,ease='LINEAR'); m.on_twos(sails)
    for i,o in enumerate(T):
        if o.type=='MESH' and o.name.startswith('crown'):
            ph=i*1.3; m.key(o,'rotation_euler',{f:(0,.022*math.sin(6.28318*(f-1)/N+ph),0) for f in range(1,N+2,6)}); m.on_twos(o); m.check_loop(o,N)
    for i,(o,pp,d) in enumerate(CL): m.key(o,'location',{f:tuple(pp+right*d*.004*math.sin(6.28318*(f-1)/N+i)) for f in range(1,N+2,8)})
    fr=m.frames(os.path.splitext(OUT)[0]+'_frames',1,N,2); m.join(fr,OUT,12); m.strip(fr,OUT.rsplit('.',1)[0]+'_strip.png',8,200)
