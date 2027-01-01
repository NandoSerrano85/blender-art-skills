"""Runs the main tools of every skill and renders two sheets into tests/out.
    python tests/smoke_test.py        (Python with bpy)
    blender -b -P tests/smoke_test.py"""
import sys, os, traceback
import os; K = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills') + os.sep
OUTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out'); os.makedirs(OUTDIR, exist_ok=True)
for d in sorted(d for d in os.listdir(K) if os.path.isdir(K + d)): sys.path.insert(0,K+d+'/scripts')
import bpy, importlib, inspect
from mathutils import Vector
ok=bad=0
def T(name,fn):
    global ok,bad
    try: r=fn(); ok+=1; return r
    except Exception as e: bad+=1; print('FAIL',name,type(e).__name__,e); traceback.print_exc(limit=-3)
def clear():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
import build as b, procedural as p, studio as s, toon as t, motion as m, figure as f, uv_bake as u, pbr, mesh_check, review
clear(); mats=[n for n,fn in inspect.getmembers(p,inspect.isfunction) if fn.__module__=='procedural' and not n.startswith('_') and n not in ('age', 'portable_sheen')]
sc=bpy.context.scene
for i,n in enumerate(mats):
    mt=T('mat '+n,getattr(p,n)); o=b.lathe('ball',[(0,-.05)]+[(.05*__import__('math').cos(a),.05*__import__('math').sin(a)) for a in [-1.57+3.14*k/20 for k in range(1,20)]]+[(0,.05)],material=mt); o.location=((i%6)*.12,0,(i//6)*.13)
OUT=f'{OUTDIR}/smoke_{bpy.app.version[0]}{bpy.app.version[1]}'
for rig in ('three_point','softbox','window','golden_hour','overcast','moonlight'): T('light '+rig,getattr(s,rig))
T('panes',s.panes); T('lamp',lambda:s.night_lamp((0,-.3,.2))); T('softbox',s.softbox); T('sweep',s.sweep)
balls=[o for o in bpy.data.objects if o.name.startswith('ball')]
T('camera',lambda:s.camera(balls,azimuth=10,elevation=10,size=(1200,800),fstop=8,thirds=(.05,0))); T('ortho',lambda:s.camera(balls,ortho=True)); T('camera',lambda:s.camera(balls,azimuth=0,elevation=8,size=(1200,800),margin=1.06))
T('render cycles',lambda:s.render(OUT+'_mats.png','draft',percent=60)); 
clear()
# modelling
x=T('box',lambda:b.box('a',(1,1,1))); T('cut',lambda:(b.cut(x,b.box('c',(.3,2,.3))),b.bake(x))); T('mirror',lambda:b.mirror(b.box('m',(.3,.3,.3),(1,0,0)))); g=b.box('ground',(4,4,.1),(0,0,-1)); lf=b.leaf('l',.2,.1); T('scatter',lambda:b.scatter('sc',[lf],g,50,.05)); T('cloth',lambda:b.cloth_ring('c',[(1,.2),(.5,.4),(0,.6)])); T('bend',lambda:b.bend(b.box('bb',(1,.1,.1)),40)); T('check',mesh_check.check)
# unwrap and bake
hi=b.box('hi',(1,1,1),round=.08,material=p.stone('st')); b.subdivide(hi,3,3); b.bake(hi); b.roughen(hi,.03,6); lo=b.box('lo',(1.02,1.02,1.02),round=.08); b.bake(lo); lo.scale=(1,1,1.0)
T('unwrap',lambda:u.unwrap(lo)); fl=T('bake',lambda:u.bake_set(lo,hi,OUT+'_bk/crate',256))
if fl:
    im=bpy.data.images.load(fl['normal']); px=list(im.pixels); n=len(px)//4; avg=[sum(px[c::4])/n for c in range(3)]; print('normal map average',[round(v,2) for v in avg]); im=bpy.data.images.load(fl['color']); px=list(im.pixels); print('colour map average',[round(sum(px[c::4])/n,2) for c in range(3)])
sb=b.box('seam',(1,.5,.2)); b.bake(sb); u.seams_by_angle(sb); T('seams',lambda:u.unwrap(sb,seams=True)); T('checker',lambda:u.checker(sb)); T('own bake',lambda:u.bake_set(b.lathe('own',[(0,0),(.1,0),(.1,.2),(0,.2)],material=p.metal('mm')),None,OUT+'_bk/own',128,maps=('color','roughness')))
T('box_uv',lambda:pbr.box_uv(x)); T('density',lambda:pbr.texel_density(x,1024))
T('pbr',lambda:pbr.material(OUT+'_bk',name='fromfiles',mapping='BOX'))
# body, clothes, rig, loop
clear(); bd=T('body',lambda:f.body(1.6,6,material=p.skin())); print('body',len(bd.mesh.data.polygons),'faces'); sh=T('garment',lambda:f.garment(bd.mesh,lambda q:.72<q.z<1.32 and abs(q.x)<.36,.014,name='shirt',material=p.fabric()))
r=T('rig',lambda:m.rig('r',bd.bones)); T('auto',lambda:m.bind_auto(bd.mesh,r)); T('copy',lambda:m.copy_weights(bd.mesh,sh,r))
T('pose',lambda:(m.pose(r,'upper arm.L',{1:(0,0,0),12:(0,-75,0),25:(0,0,0)}),m.pose(r,'forearm.L',{1:(0,0,0),12:(0,-50,0),25:(0,0,0)}),m.pose(r,'thigh.R',{1:(0,0,0),12:(-50,0,0),25:(0,0,0)}),m.pose(r,'shin.R',{1:(0,0,0),12:(60,0,0),25:(0,0,0)}),m.pose(r,'spine',{1:(0,0,0),12:(0,6,0),25:(0,0,0)})))
T('loop',lambda:m.check_loop(r,24)); T('ease',lambda:m.ease(r)); T('cycle',lambda:m.cycle(r)); T('twos',lambda:m.on_twos(r)); T('follow',lambda:m.follow(r,['hand.L'],24))
sc.frame_set(12); s.three_point([bd.mesh]); s.camera([bd.mesh],azimuth=25,elevation=6,size=(600,800),margin=1.2); 
for q in sc.world.node_tree.nodes:
    if q.type=='BACKGROUND': q.inputs[1].default_value=.6
T('render body',lambda:s.render(OUT+'_body.png','draft',percent=100))
for f_ in ('build.py', 'mesh_check.py'): T('copies match', lambda: None if open(K+'blender-modeling/scripts/'+f_).read()==open(K+'blender-character-modeling/scripts/'+f_).read() else 1/0)
T('copies match', lambda: None if open(K+'blender-cel-shading/scripts/finish.py').read()==open(K+'blender-lighting-render/scripts/finish.py').read() else 1/0)
print(bpy.app.version_string,ok,'passed',bad,'failed'); sys.exit(bad > 0)
