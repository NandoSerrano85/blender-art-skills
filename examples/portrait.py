"""Cel-shaded character portrait, Eevee.   python portrait.py out.png 100 [camera angle in degrees]"""
import sys, math, os
import os; K = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills') + os.sep
if '--' in sys.argv: sys.argv = [__file__] + sys.argv[sys.argv.index('--') + 1:]       # blender -b -P file.py -- arguments
for d in ('blender-character-modeling','blender-cel-shading'): sys.path.insert(0,K+d+'/scripts')
import bpy, figure as f, build as b, toon as t
from mathutils import Vector
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
OUT,PCT=sys.argv[1],int(sys.argv[2]); view=float(sys.argv[3]) if len(sys.argv)>3 else -16
S=(1200,1500); t.setup(S); sc=bpy.context.scene; sc.render.resolution_percentage=PCT; sc.eevee.taa_render_samples=int(os.environ.get('SPP',16))
t.light((-.55,-.62,.62),cast=True)
skin=t.toon('skin','#ffe0cc',shadow='#f0a9a3',cast=True); hairm=t.toon('hair','#2f9c95',shadow='#1f5f7d',deep='#1d4468',deep_at=-.6,rim=.5,rim_color='#a6f0dc',rim_width=.22,band=(.735,.045,'#86dccb'))
m=dict(white=t.toon('eyewhite','#fffdf8',shadow='#d9d3ea',at=-1),iris=t.flat('iris','#d9822b'),iris_low=t.flat('irislow','#ffc65c'),pupil=t.flat('pupil','#5a2a2e'),glint=t.flat('glint','#ffffff'),lash=t.flat('lash','#3b2338'),brow=t.flat('brow','#22626f'),fold=t.flat('fold','#c4787c'),
       line=t.flat('mouthline','#8c3b46'),inside=t.flat('inside','#a8404e'),tongue=t.flat('tongue','#f2828a'))
R=1.0
h=f.Head(R,(0,0,0),nose=.35,material=skin)
face=f.eyes(h,m,look=(.12,0),width=.178,height=.20,z=.405)+f.mouth(h,m,open=.75,smile=.8)+f.nose(h,t.flat('nose','#d9828a'))
t.round_normals(h.mesh,(0,.05,.45),.45)
blush=[h.decal('blush',[(s*.235+.062*math.cos(a),.262+.026*math.sin(a)) for a in [6.283*i/30 for i in range(30)]],t.flat('blush','#ffb9ad'),.003) for s in (1,-1)]
ears=f.ears(h,skin,t.flat('earin','#f0a9a3'))
hr=f.hair(h,hairm,fringe=9,part=-.25,length=.10,fringe_z=.555,back=11,width=.21)
neck=b.tube('neck',[(0,.09,-.62),(0,.07,-.3),(0,.045,.10)],[.20,.135,.135],32,material=skin)
# bust: sections of a jacket with a collar, and a chunky scarf
coat=t.toon('coat','#f3e6c8',shadow='#c9a5a8',cast=True); lining=t.toon('scarf','#e4572e',shadow='#a2304a',cast=True); dark=t.toon('strap','#4b4f72',shadow='#33335a')
def bust(name,rows,mat,seg=72):
    v=[]
    for z,w,d,yc in rows:
        for j in range(seg):
            a=6.28318*j/seg; v.append((w*math.copysign(abs(math.sin(a))**.80,math.sin(a)),yc-d*math.copysign(abs(math.cos(a))**.9,math.cos(a)),z))
    n=len(rows); o=b.add(name,v,[(i*seg+j,i*seg+(j+1)%seg,(i+1)*seg+(j+1)%seg,(i+1)*seg+j) for i in range(n-1) for j in range(seg)],material=mat); b._outward(o); return o
Z=[(-1.75,.50,.34,.08),(-1.4,.50,.36,.08),(-1.1,.53,.36,.08),(-.86,.55,.33,.09),(-.70,.53,.29,.10),(-.58,.46,.26,.10),(-.48,.35,.23,.10),(-.38,.27,.20,.09)]
body=bust('coat',Z,coat)
arms=[b.tube('sleeve',[(s*.40,.09,-.64),(s*.56,.09,-.76),(s*.66,.07,-1.05),(s*.71,.03,-1.75)],[.13,.175,.165,.155],32,material=coat) for s in (1,-1)]
sc1=b.tube('scarf',[(.27*math.cos(a)*1.1,.08+.25*math.sin(a),-.335+.035*math.sin(a+.6)) for a in [6.28318*i/10 for i in range(10)]],[.105,.12,.11,.115,.12,.11,.10,.115,.12,.11],24,closed=True,steps=8,material=lining)
sc2=b.tube('scarf2',[(.23*math.cos(a)*1.1,.07+.21*math.sin(a),-.21+.03*math.cos(a)) for a in [6.28318*i/10+.3 for i in range(10)]],[.075,.085,.08,.09,.085,.075,.08,.085,.09,.08],24,closed=True,steps=8,material=lining)
tail=b.tube('scarf tail',[(-.13,-.20,-.33),(-.20,-.32,-.50),(-.19,-.355,-.78),(-.22,-.40,-1.45)],[.07,.115,.135,.150],24,flat=.30,face=(-.2,-1,0),steps=8,material=lining)
strap=[b.tube('strap',[(.36,-.10,-.50),(.35,-.215,-.70),(.34,-.265,-1.0),(.33,-.275,-1.75)],[.05]*4,16,flat=.3,face=(.2,-1,0),material=dark)]
zipl=b.tube('zip',[(0,-.175,-.52),(0,-.265,-.75),(0,-.285,-1.05),(0,-.30,-1.6)],.008,8,material=t.flat('z','#b08a8a'))
btn=[b.lathe('button',[(0,0),(.035,0),(.04,.01),(.03,.02),(0,.022)],material=t.toon('brass','#ffc65c',shadow='#c97a3a',shine=.8,shine_size=.5)) for _ in range(2)]
for o,z,y in zip(btn,(-.88,-1.18),(-.300,-.312)): o.location=(.10,y,z); o.rotation_euler=(math.pi/2,0,0)
# goggles pushed up on the hair
gog=[]
rimm=t.toon('goggle rim','#6b4a3a',shadow='#43304a',shine=.5); lens=t.toon('lens','#ffb84d',shadow='#e5743a',shine=1,shine_size=.35,fade=('#ffe7a0',.80,.92))
for s in (1,-1):
    p=h.point(math.radians(23*s),.805,.155); n=(p-Vector((0,.05,.45))).normalized()
    for o in (b.lathe('gog',[(.088,0),(.118,0),(.124,.02),(.120,.055),(.104,.066),(.092,.058)],material=rimm),b.lathe('lens',[(0,.052),(.06,.050),(.096,.040)],material=lens)): o.location=p; o.rotation_euler=n.to_track_quat('Z','Y').to_euler(); gog.append(o)
band=b.tube('band',[h.point(math.radians(a),.80-.16*abs(math.sin(math.radians(a/2)))**1.3,.092) for a in range(40,325,19)],.032,12,flat=.5,steps=5,material=dark)
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.lens=85
a=math.radians(view); D=6.2; aim=Vector((0,.02,.13)); cam.location=aim+Vector((math.sin(a)*D,-math.cos(a)*D,.35)); cam.rotation_euler=(aim-cam.location).to_track_quat('-Z','Y').to_euler(); bpy.context.view_layer.update()
W=lambda p:t.px(p,Vector((0,0,.3)))
for o in [h.mesh]+ears+hr+[neck,body,sc1,sc2,tail,band]+arms+strap+gog+btn: t.ink(o,W({'h':3.6}.get(o.name[0],3.2)),'#3b2338' if not o.name.startswith(('fringe','side','back','hair')) else '#143a52')
t.sky('#f7b267','#ffe9c9',low=.05,high=1.0)
disc=b.lathe('sun',[(0,0),(1.15,0)],segments=128,material=t.flat('disc','#fff3d6')); disc.rotation_euler=(math.pi/2,0,a); disc.location=Vector((-math.sin(a)*3+.25,math.cos(a)*3,.5))
sc.render.filepath=OUT; bpy.ops.render.render(write_still=True)
