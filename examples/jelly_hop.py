"""A hopping jelly: squash and stretch, ears that arrive late, a clean loop.   python jelly_hop.py out.webp 60"""
import sys, math
import os; K = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills') + os.sep
if '--' in sys.argv: sys.argv = [__file__] + sys.argv[sys.argv.index('--') + 1:]       # blender -b -P file.py -- arguments
for d in ('blender-modeling','blender-cel-shading','blender-character-animation'): sys.path.insert(0,K+d+'/scripts')
import bpy, build as b, toon as t, motion as m
from mathutils import Vector
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
t.setup((720,720)); sc=bpy.context.scene; sc.render.fps=24; sc.render.resolution_percentage=int(sys.argv[2])
t.light((-.6,-.6,.7),cast=True)
body=t.toon('jelly','#8fd3c8',shadow='#5b9fb8',shine=.9,shine_size=.20,fade=('#c9f0dc',.42,.0)); ear=t.toon('ear','#8fd3c8',shadow='#5b9fb8'); inn=t.flat('inner','#ffb3c1'); eye=t.flat('eye','#3a2a48'); wh=t.flat('white','#ffffff'); fl=t.toon('floor','#ffe3b8',shadow='#e8a9a0',cast=True,at=-1)
B=b.lathe('body',[(max(0,q.x),q.y) for q in b.spline([(0,0,0),(.26,.0,0),(.36,.04,0),(.40,.13,0),(.385,.26,0),(.30,.40,0),(.17,.485,0),(0,.51,0)],8)],segments=96,material=body); b.bake(B); t.round_normals(B,(0,0,.2),.5)
face=[]
def on(x,z,off=.0):                                        # a point on the front of the body
    dg=bpy.context.evaluated_depsgraph_get(); ok,p,n,_=B.ray_cast(Vector((x,-2,z)),Vector((0,1,0))); return p+n*off,n
def dot(name,x,z,w,h,mat,off):
    p,n=on(x,z,off); o=b.lathe(name,[(0,0),(1,0),(.92,.35),(0,.55)],segments=40,material=mat); o.scale=(w,h,.008); o.rotation_euler=n.to_track_quat('Z','Y').to_euler(); o.location=p; b.bake(o,True) if False else None; face.append(o); return o
for sx in (-1,1):
    dot('eye',.135*sx,.235,.034,.046,eye,.002); dot('glint',.135*sx-.010,.252,.011,.013,wh,.007); dot('cheek',.215*sx,.165,.034,.020,inn,.002)
pts=[on(x,.185-.018*abs(math.sin(x*70)),.004)[0] for x in [i*.0045-.045 for i in range(21)]]; face.append(b.tube('mouth',pts,.006,8,material=eye))
ears=[]
for sx,n in ((-1,'L'),(1,'R')):
    P=[(.13*sx,0,.42),(.19*sx,0,.58),(.25*sx,0,.74),(.29*sx,0,.90)]
    e=b.tube('ear'+n,P,[.055,.085,.080,.030],20,flat=.45,face=(0,-1,0),steps=8,material=ear); i=b.tube('inner'+n,[(p[0]*1.0,p[1]-.034,p[2]+.02) for p in P],[.018,.045,.042,.008],16,flat=.25,face=(0,-1,0),steps=8,material=inn); ears.append((n,e,i))
bones={'root':((0,0,0),(0,0,.12),None),'body':((0,0,0),(0,0,.5),'root')}
for sx,n in ((-1,'L'),(1,'R')):
    q=[Vector((.13*sx,0,.42)),Vector((.19*sx,0,.58)),Vector((.25*sx,0,.74)),Vector((.30*sx,0,.92))]
    for k in range(3): bones[f'ear.{n}.{k+1}']=(q[k],q[k+1],'body' if k==0 else f'ear.{n}.{k}')
rig=m.rig('jelly rig',bones)
for o in [B]+face: b.bake(o); m.bind(o,rig,'body')
for n,e,i in ears:
    for o in (e,i): b.bake(o); m.bind_chain(o,rig,[f'ear.{n}.{k}' for k in (1,2,3)])
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.lens=70; cam.location=(0,-5.6,1.15); cam.rotation_euler=(Vector((0,0,.60))-cam.location).to_track_quat('-Z','Y').to_euler(); bpy.context.view_layer.update()
for o,w in [(B,5)]+[(e,5) for _,e,_ in ears]: t.ink(o,t.px(w*720/1080,Vector((0,0,.3))),'#33506e')
F=b.lathe('floor',[(0,-.02),(1.15,-.02),(1.18,-.01),(1.15,0),(0,0)],segments=96,material=fl); t.ink(F,t.px(3,Vector((0,0,0))),'#c98a86'); t.sky('#ffc9c2','#fff1d6',low=.1,high=.95); sc.eevee.taa_render_samples=12
N=32                                                        # settle, gather, up, hang, land, recover
m.pose(rig,'root',move={1:(0,0,0),9:(0,0,0),12:(0,0,.06),17:(0,0,.42),19:(0,0,.42),24:(0,0,0),33:(0,0,0)})
m.pose(rig,'body',stretch={1:1,8:.70,12:1.28,17:1.03,19:1.0,23:1.20,25:.66,28:1.12,31:.97,33:1},rotate={1:(0,0,0),17:(0,8,0),33:(0,0,0)})
m.follow(rig,['ear.L.1','ear.L.2','ear.L.3','ear.R.1','ear.R.2','ear.R.3'],N,stiff=2.6,damp=.22,hang=.15)
m.check_loop(rig,N); m.on_twos(rig)
fr=m.frames(os.path.splitext(sys.argv[1])[0]+'_frames',1,N,2); m.join(fr,sys.argv[1],12); m.strip(fr,sys.argv[1].rsplit('.',1)[0]+'_strip.png',8,200)
