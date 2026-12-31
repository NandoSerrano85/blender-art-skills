"""Shared by the three trial models: plates from an outline, nail heads, joining, a quick preview."""
import os,sys,math; R=os.path.join(os.path.dirname(os.path.abspath(__file__)),*['..']*3,'skills','')
sys.path[:0]=[R+'blender-'+k+'/scripts' for k in ('modeling','character-modeling','textures','lighting-render','art-director')]
import bpy,build as b,procedural as p
from mathutils import Vector as V
def outline(name,pts,thick,at,face='-Y',mat=None,round=.004):
    """flat plate from a 2D outline (x,z) facing -Y or X"""
    vs=[(x,0,z) for x,z in pts] if face in('-Y','Y') else [(0,x,z) for x,z in pts]
    o=b.add(name,vs,[tuple(range(len(vs)))],smooth=False,material=mat)
    me=o.data; n=me.polygons[0].normal; want=V((0,-1,0)) if face=='-Y' else V((0,1,0)) if face=='Y' else V((1,0,0)) if face=='X' else V((-1,0,0))
    if n.dot(want)<0: me.flip_normals()
    b.solidify(o,thick,1); b.bevel(o,round,2); o.location=at; return o
def dome(name,r,at,face,mat):
    o=b.lathe(name,[(r,0),(r*.96,r*.25),(r*.75,r*.55),(r*.4,r*.74),(0,r*.8)],segments=16,material=mat); o.rotation_euler={'-Y':(math.pi/2,0,0),'Y':(-math.pi/2,0,0),'X':(0,math.pi/2,0),'-X':(0,-math.pi/2,0),'Z':(0,0,0)}[face]; o.location=at; return o
def join(name,objs):
    bpy.context.view_layer.update()
    for o in objs: b.bake(o); o.data.transform(o.matrix_world); o.matrix_world.identity()
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in objs]; bpy.context.view_layer.objects.active=objs[0]; bpy.ops.object.join(); objs[0].name=name; return objs[0]
def preview(path,az=(30,150)):
    import studio as s
    objs=[o for o in bpy.data.objects if o.type=='MESH']; sc=bpy.context.scene; s.three_point(objs); sc.render.engine='CYCLES'; sc.cycles.samples=24; sc.cycles.use_denoising=True
    from PIL import Image; ims=[]
    for a in az: s.camera(objs,azimuth=a,elevation=18,size=(560,560),margin=1.08); sc.render.filepath=path+f'_{a}.png'; bpy.ops.render.render(write_still=True); ims.append(Image.open(sc.render.filepath).convert('RGB'))
    w=Image.new('RGB',(560*len(ims),560)); [w.paste(i,(560*k,0)) for k,i in enumerate(ims)]; w.save(path+'.png')
bpy.ops.wm.read_factory_settings(use_empty=True)
