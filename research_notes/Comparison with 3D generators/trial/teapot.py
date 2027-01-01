"""The teapot of the comparison, built from its input picture with the kit. python3 teapot.py draws a preview."""
from kit import *; from mathutils import Matrix
LOW={}                                  # {part: its light mesh}
def model():
    LOW.clear()
    white=p.plastic('white glaze','#ececea',rough=.10); black=p.plastic('black enamel','#0b0b0c',rough=.13); P=[]
    P.append(b.lathe('body',[(0,.045),(.33,.045),(.362,.047),(.374,.056),(.383,.10),(.385,.2),(.382,.28),(.368,.36),(.34,.43),(.30,.485),(.262,.52),(.245,.535),(.238,.548),(.238,.562),(.228,.566),(.222,.556),(.222,.53),(.21,.52),(0,.52)],segments=96,material=white))
    P.append(b.lathe('foot',[(0,0),(.33,0),(.345,.004),(.366,.018),(.386,.026),(.391,.038),(.388,.050),(.378,.056),(.36,.057),(0,.057)],segments=96,material=black))
    P.append(b.lathe('rim',[(.2235,.535),(.2235,.566),(.213,.572),(.200,.570),(.198,.535)],segments=96,material=black))
    P.append(b.lathe('lid',[(0,.55),(.19,.55),(.197,.558),(.196,.568),(.18,.582),(.14,.602),(.09,.617),(.04,.624),(0,.626)],segments=96,material=white))
    turned=[tuple(q[:2]) for q in b.spline([V((r,z,0)) for r,z in [(.006,.620),(.027,.6215),(.031,.627),(.020,.636),(.016,.645),(.026,.655),(.040,.668),(.047,.687),(.044,.708),(.031,.726),(.014,.7345),(.004,.736)]],3)]
    def knob(name,n): return b.lathe(name,[(0,turned[0][1])]+turned+[(0,turned[-1][1])],segments=n,material=black)
    P.append(knob('knob',64)); LOW['knob']=knob('knob light',24)          # turned, not remeshed: the automatic grid creased its narrow neck
    sp=b.tube('spout',[(-.33,0,.19),(-.42,0,.235),(-.485,0,.34),(-.53,0,.44),(-.60,0,.515),(-.66,0,.545)],[.095,.088,.068,.050,.042,.045],segments=32,steps=8,material=black)
    hole=b.tube('hole',[(-.585,0,.515),(-.66,0,.546),(-.72,0,.572)],[.030,.034,.040],segments=32); b.cut(sp,hole); hole.hide_render=True; b.bevel(sp,.004,3); P.append(sp)
    P.append(b.tube('handle',[(.26,0,.485),(.33,0,.545),(.42,0,.60),(.52,0,.605),(.60,0,.54),(.625,0,.43),(.60,0,.31),(.53,0,.225),(.44,0,.19),(.375,0,.185)],[.030,.027,.028,.030,.032,.033,.032,.030,.029,.032],segments=28,steps=8,material=black))
    P.append(b.tube('ferrule',[(.285,0,.505),(.325,0,.54)],[.037,.036],segments=28,material=black)); P.append(b.lathe('thumb rest',[(0,.595),(.018,.6),(.013,.622),(.014,.634),(.024,.645),(.028,.66),(.024,.675),(.012,.685),(0,.687)],at=(.52,0,.01),segments=32,material=black))
    bpy.context.view_layer.update()
    for o in P+list(LOW.values()): b.bake(o)
    for o in P+list(LOW.values()):                          # each part turns about its own middle, as the checks ask
        mid=sum((V(c) for c in o.bound_box),V())/8; o.data.transform(Matrix.Translation(-mid)); o.matrix_world=o.matrix_world@Matrix.Translation(mid)
    bpy.data.objects.remove(hole)
    for o in LOW.values(): o.hide_render=True; o.hide_set(True)
    return P
if __name__=='__main__': P=model(); print(len(P),'parts'); preview('teapot',(15,200))
