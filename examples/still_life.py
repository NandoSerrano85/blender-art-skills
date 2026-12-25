"""Realistic still life, Cycles.   python still_life.py final out.png
Smaller and faster while trying things: PCT=40 SPP=24 python still_life.py preview out.png"""
import sys, math, random, os
import os; K = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills') + os.sep
if '--' in sys.argv: sys.argv = [__file__] + sys.argv[sys.argv.index('--') + 1:]       # blender -b -P file.py -- arguments
for d in ('blender-modeling','blender-textures','blender-lighting-render','blender-art-director'): sys.path.insert(0,K+d+'/scripts')
import bpy
from mathutils import Vector
import build as b, procedural as p, studio as s, review, mesh_check
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
Q=sys.argv[1]; OUT=sys.argv[2]
# ---- materials
glaze=p.ceramic('glaze','#8fa7a0','#4f5b52'); cream_glaze=p.ceramic('cream glaze','#efe6d6','#8a6d52'); oak=p.wood('oak','#b07d4b','#6b4326',gloss=.42)
sponge=p.sponge('sponge','#f0cb86','#b9783c'); cream=p.cream('cream','#fff4e6'); berry=None
linen=p.fabric('linen','#d9cbb4',threads=700,fuzz=.4); brass=p.metal('brass','brass',rough=.22); green=p.leaf('green','#4f7a3a','#7fa24e')
from nodes import Nodes
n=Nodes('strawberry'); t=n.noise(60,3); z=n.add('SeparateXYZ',{'Vector':n.co}).outputs['Z']
red=n.bsdf(n.mix(n.ramp(z,.006,.017),n.mix(n.ramp(t,.3,.7),'#c4161c','#dd2f28'),'#e88a62'),rough=.26,bump=[(n.cells(330),.0012)],coat=.5,coat_rough=.12,sss=.25,sss_radius=(1,.25,.15),sss_scale=.006)
seed=p.plastic('seed','#d9a441',.4)
n=Nodes('tea'); tea=n.bsdf('#6b2a0c',rough=.03,transmission=.35,ior=1.33,coat=.4)
# ---- table: planks
planks=[]
for i in range(7):
    o=b.box(f'plank.{i}',(1.5,.118,.03),(0.02*((i*7)%3),-.42+i*.12,-.015),round=.0022,material=oak); planks.append(o)
# ---- teapot
pot=b.lathe('teapot',[(0,0),(.040,0),(.043,.003),(.045,.007),(.066,.022),(.080,.046),(.083,.066),(.076,.088),(.058,.104),(.043,.110),(.040,.113),(.0385,.110),(.052,.100),(.070,.084),(.076,.064),(.072,.044),(.058,.024),(.036,.010),(0,.009)],wobble=.004,material=glaze)
lid=b.lathe('lid',[(0,.108),(.036,.108),(.0405,.1125),(.041,.1145),(.036,.120),(.022,.127),(.010,.130),(.0075,.134),(.009,.139),(.0125,.144),(.0115,.150),(.006,.154),(0,.155)],material=glaze)
spout=b.tube('spout',[(.066,0,.040),(.092,0,.052),(.108,0,.078),(.124,0,.101),(.131,0,.107)],[.021,.0165,.0118,.0092,.0098],material=glaze)
handle=b.tube('handle',[(-.066,0,.092),(-.094,0,.104),(-.122,0,.088),(-.124,0,.058),(-.100,0,.034),(-.072,0,.030)],[.0085,.0078,.0075,.0075,.0075,.0085],flat=.7,face=(0,0,1),material=glaze)
teapot=b.group('teapot group',[pot,lid,spout,handle]); teapot.location=(-.075,.105,0); teapot.rotation_euler=(0,0,math.radians(197))
# ---- cup
def cup(at,rot):
    sc=b.lathe('saucer',[(0,.002),(.026,.002),(.028,0),(.031,0),(.033,.003),(.055,.008),(.071,.0145),(.0725,.0165),(.071,.0175),(.054,.0115),(.032,.0065),(0,.006)],wobble=.004,material=cream_glaze)
    c=b.lathe('cup',[(0,.0085),(.020,.0085),(.0215,.007),(.0235,.007),(.0245,.010),(.034,.020),(.041,.036),(.0435,.054),(.0440,.062),(.0432,.0632),(.0422,.062),(.0412,.052),(.0385,.036),(.031,.021),(.018,.0125),(0,.012)],wobble=.005,seed=3,material=cream_glaze)
    l=b.lathe('tea surface',[(0,.0535),(.0395,.0535),(.0413,.0545)],material=tea)
    h=b.tube('cup handle',[(.0405,0,.052),(.056,0,.056),(.067,0,.046),(.062,0,.031),(.0365,0,.024)],[.0048,.0042,.0040,.0042,.0050],flat=.75,face=(0,0,1),material=cream_glaze)
    g=b.group('cup group',[sc,c,l,h]); g.location=at; g.rotation_euler=(0,0,math.radians(rot)); return g
cup((.112,.005,0),-35)
# ---- cake slice
def wedge(name,r,z0,z1,mat,bulge=.0,ang=46,rnd=.0012,rough=0):
    N=26; a0=math.radians(-ang/2); R=[(0.004,0)]
    out=[(r*math.cos(a0+math.radians(ang)*i/N),r*math.sin(a0+math.radians(ang)*i/N)) for i in range(N+1)]
    side=lambda A,B,k:[(A[0]+(B[0]-A[0])*i/k,A[1]+(B[1]-A[1])*i/k) for i in range(1,k)]
    ring=[(.0,0)]+side((0,0),out[0],22)+out+side(out[-1],(0,0),22)
    m=len(ring); H=6; v=[(x,y,z0+(z1-z0)*h/H) for h in range(H+1) for x,y in ring]
    c0=(r*.55,0,z0); c1=(r*.55,0,z1)
    f=[(h*m+i,h*m+(i+1)%m,(h+1)*m+(i+1)%m,(h+1)*m+i) for h in range(H) for i in range(m)]
    v+= [c0,c1]; f+=[(len(v)-2,(i+1)%m,i) for i in range(m)]+[(len(v)-1,H*m+i,H*m+(i+1)%m) for i in range(m)]
    o=b.add(name,v,f,material=mat)
    if bulge:
        for q in o.data.vertices:
            u=(q.co.z-z0)/(z1-z0); k=1+bulge*math.sin(math.pi*u); d=Vector((q.co.x-r*.55,q.co.y,0)); q.co.x=r*.55+d.x*k; q.co.y=d.y*k
    if rough: b.subdivide(o,2,2,40); b.bake(o); b.roughen(o,rough,220,3)
    else: b.bevel(o,rnd,3)
    b.smooth_by_angle(o,50); return o
parts=[wedge('sponge 1',.104,.0,.021,sponge,rough=.0011),wedge('cream 1',.1035,.0205,.0265,cream,.012,46.8,rough=.0006),wedge('sponge 2',.104,.026,.046,sponge,rough=.0011),wedge('cream top',.107,.0455,.0545,cream,.012,48,rough=.0009)]
# berries in the filling
def berry_at(at,size,rot,cap=True):
    o=b.lathe('berry',[(0,-.0165),(.0035,-.0158),(.0085,-.0105),(.0125,-.0035),(.0142,.004),(.0135,.0095),(.0095,.0135),(.004,.0145),(0,.0142)],segments=40,wobble=.02,seed=int(at[0]*1e4)%97,material=red)
    b.subdivide(o,1,2); rnd=random.Random(5); P=[o]
    for row in range(7):
        zz=-.0125+row*.0036; rr=[ .0068,.0097,.0119,.0135,.0142,.0139,.0118][row]; k=[7,9,11,12,12,11,9][row]
        for i in range(k):
            a=6.283*(i+.5*(row%2))/k+rnd.uniform(-.06,.06); d=Vector((math.cos(a),math.sin(a),-.25+.13*row-.35*(row<2)))
            e=b.lathe('seed',[(0,-.0009),(.00055,-.0004),(.0007,.0002),(.0004,.0008),(0,.001)],segments=8,material=seed); e.location=(rr*math.cos(a),rr*math.sin(a),zz); e.rotation_euler=d.to_track_quat('Y','Z').to_euler(); P.append(e)
    if cap:
        for i in range(7):
            l=b.leaf('sepal',.0125,.0062,bend=.5,cup=.3,material=green); l.location=(0,0,.0142); l.rotation_euler=(math.radians(rnd.uniform(8,24)),0,6.283*i/7+rnd.uniform(-.15,.15)); P.append(l)
        P.append(b.tube('stalk',[(0,0,.013),(.001,0,.019),(.004,.001,.024)],[.0011,.0009,.0011],8,material=green))
    g=b.group('berry group',P); g.location=at; g.rotation_euler=rot; g.scale=(size,)*3; return g
swirl=[];N=70
for i in range(N+1):
    u=i/N; a=u*3.3*6.283; r=.0185*(1-u)**.8+.0006; swirl.append((.079+r*math.cos(a),r*math.sin(a),.058+.021*u))
parts.append(b.tube('piped cream',swirl,[.0072*(1-.55*i/N) for i in range(N+1)],14,steps=2,material=cream))
sb=berry_at((.079,0,.0905),.95,(math.radians(172),math.radians(8),0),cap=False)
plate=b.lathe('plate',[(0,.003),(.045,.003),(.047,0),(.051,0),(.053,.0035),(.080,.008),(.098,.0155),(.0995,.0175),(.098,.0185),(.079,.0115),(.052,.0072),(0,.0068)],wobble=.003,seed=9,material=glaze)
cake=b.group('cake',parts+[sb]); cake.location=(-.052,-.012,.0072); cake.rotation_euler=(0,0,math.radians(24))
dish=b.group('dish',[plate,cake]); dish.location=(-.02,-.125,0); dish.rotation_euler=(0,0,math.radians(-52))
b1=berry_at((.145,-.115,.0128),.92,(math.radians(78),0,math.radians(35))); b2=berry_at((.182,-.088,.0125),.84,(math.radians(96),0,math.radians(-60)))
# ---- fork
fk=[b.tube('fork handle',[(0,-.095,.0035),(0,-.05,.0055),(0,0,.006),(0,.035,.0032),(0,.05,.003)],[.0042,.0032,.0022,.0028,.0062],12,flat=.35,face=(0,0,1),material=brass)]
for i in range(3): fk.append(b.tube(f'tine{i}',[((i-1)*.0042,.047,.003),((i-1)*.0046,.062,.0042),((i-1)*.0044,.082,.0095)],[.0018,.0015,.0009],10,flat=.6,face=(0,0,1),material=brass))
F=b.group('fork',fk); F.location=(-.165,-.15,.0045); F.rotation_euler=(0,0,math.radians(14))
# ---- napkin
W=60;v=[];f=[]
rnd=random.Random(2)
for j in range(W+1):
    for i in range(W+1):
        x,y=(i/W-.5)*.20,(j/W-.5)*.25
        zz=.0022+.0035*max(0,math.sin(x*62+y*21))**2+.0022*max(0,math.sin(y*47-x*33+1))**3
        v.append((x+.004*math.sin(y*40),y+.004*math.sin(x*33),zz))
for j in range(W):
    for i in range(W): a=j*(W+1)+i; f.append((a,a+1,a+W+2,a+W+1))
nap=b.add('napkin',v,f,material=linen); uv=nap.data.uv_layers.new(name='UVMap')
for l in nap.data.loops: uv.data[l.index].uv=(nap.data.vertices[l.vertex_index].co.x,nap.data.vertices[l.vertex_index].co.y)
b.solidify(nap,.0012,1); nap.location=(-.165,-.135,0); nap.rotation_euler=(0,0,math.radians(18))
# ---- vase with leaves
vase=b.lathe('vase',[(0,0),(.022,0),(.024,.002),(.032,.022),(.034,.042),(.027,.066),(.0135,.086),(.0125,.098),(.0155,.106),(.0145,.107),(.0112,.098),(.012,.086),(.025,.065),(.031,.042),(.028,.02),(0,.006)],wobble=.006,seed=6,material=cream_glaze)
stems=[vase]
for i,(dx,dy,h) in enumerate(((.075,.02,.20),(-.045,.05,.23),(.02,-.03,.19),(-.09,-.01,.16))):
    pts=[Vector((0,0,.05)),Vector((dx*.12,dy*.12,.11)),Vector((dx*.5,dy*.5,h*.8)),Vector((dx,dy,h))]
    stems.append(b.tube(f'stem{i}',pts,[.0014,.0013,.0011,.0006],8,material=green)); L=b.spline(pts,6)
    for k in range(6,len(L),2):
        for sd in (1,-1):
            l=b.leaf('leaf',.034*(1.15-.35*k/len(L)),.017,bend=.35,material=green); l.location=L[k]; a=math.atan2(dy,dx)-math.pi/2+sd*(1.05+rnd.uniform(-.2,.2)); l.rotation_euler=(math.radians(rnd.uniform(5,38)),math.radians(rnd.uniform(-20,20)),a); stems.append(l)
V=b.group('vase group',stems); V.location=(.095,.19,0)
props=[o for o in bpy.data.objects if o.type=='MESH' and o not in planks]
wall=b.box('wall',(3,.05,2),(0,.62,.5),round=0,material=p.plaster('wall','#c9b8a2'))
if len(sys.argv)>3 and sys.argv[3]=='check': mesh_check.check()
s.window(props,side=-62,warm=.45,contrast=.75); s.panes(props,-52,24,4.2,opening=.62,bar=.09,softness=.9)
cam=s.camera(props,azimuth=5,elevation=21,lens=80,margin=1.10,size=(1600,1200),fstop=4.0,focus=(-.03,-.13,.05))
s.settings(Q,exposure=float(os.environ.get('EXP',0)))
bpy.context.scene.cycles.samples=int(os.environ.get('SPP',48)); bpy.context.scene.render.resolution_percentage=int(os.environ.get('PCT',50))
bpy.context.scene.render.filepath=OUT; bpy.ops.render.render(write_still=True)
if 'REVIEW' in os.environ: review.sheet(os.environ['REVIEW'],props,picture=OUT)
