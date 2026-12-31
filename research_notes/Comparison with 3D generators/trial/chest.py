"""The chest of the comparison, built from its input picture with the kit. python3 chest.py draws a preview."""
from kit import *
def model():
    red=p.wood('mahogany','#94461f','#3f160b',size=.6,gloss=.24,contrast=.65); redz=p.wood('mahogany up','#94461f','#3f160b',size=.6,gloss=.24,contrast=.5,along='Z'); redy=p.wood('mahogany across','#94461f','#3f160b',size=.6,gloss=.24,contrast=.5,along='Y'); gold=p.wood('golden panel','#c08a45','#7d4a1c',size=.4,gloss=.28,contrast=.45); iron=p.metal('old iron','steel',rough=.42,tarnish=.6)
    n=iron.node_tree.nodes; q=next(x for x in n if x.type=='BSDF_PRINCIPLED'); 
    for l in list(q.inputs['Base Color'].links): iron.node_tree.links.remove(l)
    q.inputs['Base Color'].default_value=(.085,.09,.075,1)
    q.inputs['Roughness'].default_value=.45
    for x,a in((red,.85),(redz,.85),(redy,.85),(gold,.7),(iron,.4)): p.age(x,a)
    W,D,Z0,Z1,ZL=.94,.56,.2,.70,.79; hx,hy=W/2,D/2; parts=[]
    # base: a moulding that runs round the box, its lower edge cut into feet and a scallop
    ox,oy=hx+.012,hy+.012; per=[]
    def side(a,c,k,L):
        m=int(L/.0125)
        for i in range(m): t=i/m; per.append((a[0]+(c[0]-a[0])*t,a[1]+(c[1]-a[1])*t,t*L,L))
    side((-ox,-oy),(ox,-oy),0,2*ox); side((ox,-oy),(ox,oy),1,2*oy); side((ox,oy),(-ox,oy),2,2*ox); side((-ox,oy),(-ox,-oy),3,2*oy)
    def low(s,L):
        e=min(s,L-s); foot=.13
        if e<foot-.02: return 0
        if e<foot+.03: k=(e-foot+.02)/.05; return .085*(3*k*k-2*k**3)
        k=(e-foot-.03)/(L/2-foot-.03); return .088-.048*k**1.6+.009*math.cos(k*math.pi*4)-.009
    prof=[(0,.026),(.10,.034),(.22,.024),(.42,.008),(.55,.022),(.68,.040),(.80,.046),(.90,.036),(1,.012)]
    vs=[];N=len(per)
    for t,d in prof:
        for x,y,s,L in per:
            zb=low(s,L); z=zb+(Z0-zb)*t; e=min(s,L-s); fd=d+.012*max(0,1-e/.13)*(1-t)
            nx=(1 if x>=ox-1e-6 else -1 if x<=-ox+1e-6 else 0); ny=(1 if y>=oy-1e-6 else -1 if y<=-oy+1e-6 else 0)
            vs.append((x+nx*fd,y+ny*fd,z))
    f=[(r*N+i,r*N+(i+1)%N,(r+1)*N+(i+1)%N,(r+1)*N+i) for r in range(len(prof)-1) for i in range(N)]
    base=b.add('base moulding',vs,f,material=red); so=b.solidify(base,.03,-1).modifiers[0]; b.bevel(base,.004,2); b.smooth_by_angle(base,40); parts.append(base)
    parts.append(b.box('base top',(W+.05,D+.05,.02),(0,0,Z0),round=.006,material=red))
    # box: back panels sunk in a frame of rails and stiles
    parts.append(b.box('front panel',(W-.06,.02,Z1-Z0-.02),(0,-hy+.026,(Z0+Z1)/2),material=gold)); parts.append(b.box('back panel',(W-.06,.02,Z1-Z0-.02),(0,hy-.026,(Z0+Z1)/2),material=gold))
    for s in(-1,1): parts.append(b.box(f'end board {s}',(.02,D-.06,Z1-Z0-.02),(s*(hx-.02),0,(Z0+Z1)/2),material=redy))
    parts.append(b.box('floor',(W-.05,D-.05,.02),(0,0,Z0+.02),material=red))
    fr=[]
    for sy in(-1,1):
        for sx in(-1,1): fr.append(b.box('st',(.06,.05,Z1-Z0),(sx*(hx-.03),sy*(hy-.025),(Z0+Z1)/2),round=.006,material=redz))
    parts.append(join('corner posts',fr)); fr=[]
    for sy in(-1,1):
        for z,h in((Z0+.028,.045),(Z1-.03,.055)): fr.append(b.box('r',(W-.12,.045,h),(0,sy*(hy-.0245),z),round=.006,material=red))
        for z in(Z0+.056,Z1-.062): fr.append(b.tube('bead',[(-hx+.06,sy*(hy-.013),z),(hx-.06,sy*(hy-.013),z)],[.006,.006],segments=10,material=red))
        for sx in(-1,1): fr.append(b.tube('bead',[(sx*(hx-.064),sy*(hy-.013),Z0+.05),(sx*(hx-.064),sy*(hy-.013),Z1-.055)],[.006,.006],segments=10,material=red))
    parts.append(join('rails and beads',fr))
    parts.append(b.box('end rails L',(.03,D-.1,.05),(-hx+.016,0,Z1-.03),round=.005,material=redy)); parts.append(b.box('end rails R',(.03,D-.1,.05),(hx-.016,0,Z1-.03),round=.005,material=redy))
    # lid
    parts.append(b.box('lid rim',(W+.004,D+.004,ZL-Z1-.012),(0,0,(Z1+ZL)/2+.002),round=.008,material=red))
    m=[(1,0),(1.045,.004),(1.05,.014),(1.02,.024),(.99,.032)]; vs=[];
    for k,z in m: 
        g=(k-1); vs+=[(sx*(hx+g*.6),sy*(hy+g*.6),ZL-.004+z) for sx,sy in((-1,-1),(1,-1),(1,1),(-1,1))]
    f=[(r*4+i,r*4+(i+1)%4,r*4+4+(i+1)%4,r*4+4+i) for r in range(4) for i in range(4)]+[(3,2,1,0),(16,17,18,19)]
    o=b.add('lid moulding',vs,f,material=red); b.bevel(o,.003,2); parts.append(o)
    zt=ZL+.022; H=.27; K=28
    def arc(a,g=0): 
        c,s=math.cos(a),math.sin(a); e=.80
        return ((hy-.022+g)*math.copysign(abs(c)**e,c),zt+(H+g)*abs(s)**e)
    A=[math.pi*i/K for i in range(K+1)]
    def vault(name,x0,x1,g,th,mat,nx=1):
        vs=[(x0+(x1-x0)*j/nx,*arc(a,g)) for j in range(nx+1) for a in A]; f=[(j*(K+1)+i,(j+1)*(K+1)+i,(j+1)*(K+1)+i+1,j*(K+1)+i+1) for j in range(nx) for i in range(K)]
        o=b.add(name,vs,f,material=mat); b._outward(o)
        if sum(q.normal.z for q in o.data.polygons)<0: o.data.flip_normals()
        b.solidify(o,th,-1); b.bevel(o,min(.004,th*.3),2); return o
    parts.append(vault('lid skin',-hx+.02,hx-.02,0,.014,gold))
    for s in(-1,1):
        parts.append(outline(f'lid end {s}',[(y,z) for y,z in(arc(a,-.012) for a in A)],.012,(s*(hx-.045),0,0),'X' if s>0 else '-X',redy))
        x=s*(hx-.03); parts.append(vault(f'lid arch {s}',x-.03,x+.03,.012,.034,red))
    st=[]
    for x in(-.24,.24): st.append(vault('s',x-.011,x+.011,.008,.012,iron))
    for x in(-hx+.064,hx-.064): st.append(vault('s',x-.006,x+.006,.018,.01,iron))
    parts.append(join('lid straps',st))
    # iron
    iro=[]; nail=[]
    def plate(cx,z,w,h,s,sy):
        k=.014; iro.append(outline('pl',[(-w+k,-h),(w-k,-h),(w,-h+k),(w,h-k),(w-k,h),(-w+k,h),(-w,h-k),(-w,-h+k)],.006,(cx,sy*(hy+.001),z),'-Y' if sy<0 else 'Y',iron))
    for sx in(-1,1):
        for sy in(-1,1):
            f1='-Y' if sy<0 else 'Y'; f2='X' if sx>0 else '-X'
            for z,h in((ZL-.045,.043),(Z1-.045,.043)):
                iro.append(b.box('c',(.075,.075,2*h),(sx*(hx-.0315),sy*(hy-.0315),z),round=.005,material=iron))
                nail.append(dome('n',.0095,(sx*(hx-.036),sy*(hy+.006),z),f1,iron)); nail.append(dome('n',.0095,(sx*(hx+.006),sy*(hy-.036),z),f2,iron))
            z=Z1-.03; iro.append(outline('tongue',[(0,-.02),(-sx*.05,-.012),(-sx*.062,-.02),(-sx*.075,0),(-sx*.062,.02),(-sx*.05,.012),(0,.02)],.005,(sx*(hx-.066),sy*(hy+.0005),z),f1,iron)); nail.append(dome('n',.005,(sx*(hx-.125),sy*(hy+.0055),z),f1,iron))
            iro.append(outline('foot',[(0,0),(-sx*.07,0),(-sx*.05,.018),(-sx*.022,.024),(-sx*.018,.05),(0,.07)],.005,(sx*(hx-.002),sy*(hy+.0005),Z0+.014),f1,iron)); iro.append(outline('foot',[(0,0),(-sy*.07,0),(-sy*.05,.018),(-sy*.022,.024),(-sy*.018,.05),(0,.07)],.005,(sx*(hx+.0005),sy*(hy-.002),Z0+.014),f2,iron)); nail.append(dome('n',.006,(sx*(hx-.012),sy*(hy+.006),Z0+.03),f1,iron))
    for x in(-.24,0,.24):
        for sy in(-1,1):
            f1='-Y' if sy<0 else 'Y'; nail.append(dome('n',.009,(x if x else 0,sy*(hy+.001),Z0+.03),f1,iron))
            nail.append(dome('n',.009,(x if x else .1,sy*(hy+.002),ZL+.0-.03),f1,iron))
    for x in(-hx+.064,-.24,.24,hx-.064):
        for sy in(-1,1):
            y,z=arc(.12,.012); nail.append(dome('n',.008,(x,sy*(y+.002),z),'-Y' if sy<0 else 'Y',iron))
            y,z=arc(.75,.016); o=dome('n',.007,(x,sy*(y-.003),z-.003),'Z',iron); o.rotation_euler=(sy*-.75,0,0); nail.append(o)
    parts.append(join('corner irons',iro)); parts.append(join('nails',nail))
    ha=[]; hz=(Z1+ZL)/2-.03; pts=[]
    for i in range(24):
        a=2*math.pi*i/24; c,s=math.cos(a),math.sin(a); pts.append((.040*c*(1 if s>-.6 else .75),.045*s+(.05 if s>0 else -.05)-(.022*max(0,-s-.75)/.25)))
    ha.append(outline('hasp plate',pts,.007,(0,-hy-.003,hz),'-Y',iron)); ha.append(outline('hasp tongue',[(x*.55,z*.72+.008) for x,z in pts],.008,(0,-hy-.0105,hz),'-Y',iron))
    ha.append(b.tube('staple',[(0,-hy-.014,hz+.03),(0,-hy-.034,hz+.018),(0,-hy-.036,hz-.004),(0,-hy-.014,hz-.018)],[.007]*4,segments=12,material=iron)); ha.append(b.tube('pin',[(-.02,-hy-.03,hz+.008),(.02,-hy-.03,hz+.008)],[.0055]*2,segments=12,material=iron)); ha.append(b.tube('drop',[(0,-hy-.03,hz+.004),(.003,-hy-.028,hz-.03),(0,-hy-.022,hz-.055)],[.005,.007,.009],segments=12,material=iron))
    for z in(.075,-.07): ha.append(dome('n',.006,(0,-hy-.0185 if z<0 else -hy-.0095,hz+z),'-Y',iron))
    parts.append(join('hasp',ha))
    for s in(-1,1):
        x=s*(hx-.009); fc='X' if s>0 else '-X'; g=[]
        g.append(outline('esc',[(0,.085),(.018,.07),(.012,.05),(.03,.035),(.05,.012),(.045,-.012),(.02,-.02),(0,-.03),(-.02,-.02),(-.045,-.012),(-.05,.012),(-.03,.035),(-.012,.05),(-.018,.07)],.006,(x,0,.555),fc,iron))
        for y in(-.055,.055): g.append(outline('ear',[(.02*math.cos(a),.02*math.sin(a)) for a in(2*math.pi*i/16 for i in range(16))],.006,(x,y,.51),fc,iron)); g.append(dome('n',.012,(x+s*.006,y,.51),fc,iron))
        g.append(b.tube('bail',[(x+s*.016,-.055,.51),(x+s*.026,-.075,.49),(x+s*.03,-.072,.455),(x+s*.03,-.04,.435),(x+s*.03,0,.43),(x+s*.03,.04,.435),(x+s*.03,.072,.455),(x+s*.026,.075,.49),(x+s*.016,.055,.51)],[.006,.0075,.008,.009,.012,.009,.008,.0075,.006],segments=14,material=iron)); g.append(dome('n',.007,(x+s*.006,0,.60),fc,iron)); g.append(dome('n',.01,(x+s*.006,0,.557),fc,iron))
        parts.append(join('handle '+('right' if s>0 else 'left'),g))
    return parts
if __name__=='__main__': P=model(); print(len(P),'parts'); preview('chest')
