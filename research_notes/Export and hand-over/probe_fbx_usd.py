"""FBX and USD, asked of the files. The USD part needs the pxr module (pip install usd-core). python probe_fbx_usd.py <folder>"""
import bpy, json, math, os, sys
from mathutils import Vector
OUT=sys.argv[1]; REPO=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
sys.path.insert(0, REPO+'/skills/blender-character-animation/scripts'); import rig_check
def say(k,v): print('##',k,json.dumps(v, default=str))
def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=2, location=(1,2,3)); o=bpy.context.object; o.name='box'
    m=bpy.data.materials.new('paint'); b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(.8,.1,.05,1); b.inputs['Roughness'].default_value=.3
    img=bpy.data.images.new('pic',8,8); img.pack(); t=m.node_tree.nodes.new('ShaderNodeTexImage'); t.image=img
    m2=m.copy(); m2.name='printed'; m2.node_tree.links.new(m2.node_tree.nodes['Image Texture'].outputs[0], m2.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    p=bpy.data.materials.new('noise'); n=p.node_tree.nodes.new('ShaderNodeTexNoise'); p.node_tree.links.new(n.outputs[0], p.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    for x in (m,m2,p): o.data.materials.append(x)
    for k,e,extra in (('SUN',2.0,{}),('POINT',100.0,{}),('SPOT',100.0,{}),('AREA',100.0,{})):
        l=bpy.data.lights.new(k,k); l.energy=e; q=bpy.data.objects.new(k,l); bpy.context.scene.collection.objects.link(q)
    cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); bpy.context.scene.collection.objects.link(cam); bpy.context.scene.camera=cam
    col=bpy.data.collections.new('src'); bpy.context.scene.collection.children.link(col)
    bpy.ops.mesh.primitive_cube_add(size=.5); s=bpy.context.object; s.name='piece'; bpy.context.scene.collection.objects.unlink(s); col.objects.link(s); bpy.context.view_layer.layer_collection.children['src'].exclude=True
    e=bpy.data.objects.new('inst',None); e.instance_type='COLLECTION'; e.instance_collection=col; e.location=(5,0,0); bpy.context.scene.collection.objects.link(e)
    w=bpy.data.worlds.new('w'); bpy.context.scene.world=w
    return o
# FBX
scene()
from io_scene_fbx import parse_fbx
def fbx(name, **k):
    p=f'{OUT}/{name}.fbx'; bpy.ops.export_scene.fbx(filepath=p, **k); root,ver=parse_fbx.parse(p); return p,root
def tree(root):
    gs=[c for c in root.elems if c.id==b'GlobalSettings'][0]
    P={q.props[0].decode():list(q.props[4:]) for c in gs.elems if c.id==b'Properties70' for q in c.elems}
    objs=[e for c in root.elems if c.id==b'Objects' for e in c.elems]
    models={}
    for e in objs:
        if e.id in (b'Model',b'NodeAttribute'):
            props={q.props[0].decode():list(q.props[4:]) for c in e.elems if c.id==b'Properties70' for q in c.elems}
            models[(e.id.decode(), e.props[1].split(b'\0')[0].decode(), e.props[2].decode())]={k:props[k] for k in props if k in ('Lcl Scaling','Lcl Rotation','Lcl Translation','PreRotation','Intensity','LightType','UnitScaleFactor','AreaLightShape','FieldOfView','Size')}
    mats={}
    for e in objs:
        if e.id==b'Material':
            props={q.props[0].decode():list(q.props[4:]) for c in e.elems if c.id==b'Properties70' for q in c.elems}
            mats[e.props[1].split(b'\0')[0].decode()]=props
    return {k:P[k] for k in ('UpAxis','UpAxisSign','FrontAxis','FrontAxisSign','CoordAxis','CoordAxisSign','UnitScaleFactor')}, models, mats, sorted({e.id.decode() for e in objs})
for label,kw in {'default':{}, 'units':{'apply_scale_options':'FBX_SCALE_UNITS'}, 'unreal':{'apply_scale_options':'FBX_SCALE_NONE','axis_forward':'X','axis_up':'Z'}, 'unity_bake':{'apply_scale_options':'FBX_SCALE_UNITS','bake_space_transform':True}}.items():
    p,root=fbx('f_'+label, path_mode='COPY', embed_textures=True, **kw); gs,models,mats,kinds=tree(root); say('fbx '+label+' settings', gs)
    for k,v in models.items(): say('fbx '+label+' '+'/'.join(k), v)
    if label=='default': say('fbx materials', mats); say('fbx kinds', kinds)
r=rig_check.fbx_report(f'{OUT}/f_units.fbx'); say('fbx_report', {k:r[k] for k in ('meshes','materials','pictures','unit','scaled','corners')})
try:
  bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=f'{OUT}/f_units.fbx')
  say("fbx reimport", [(o.name,o.type, [round(x,3) for x in o.matrix_world.translation], [round(x,3) for x in o.dimensions], [round(x,3) for x in o.scale]) for o in bpy.data.objects])
  say('fbx reimport lights', [(l.name,l.type,l.energy) for l in bpy.data.lights])
  for m in bpy.data.materials:
      b=m.node_tree.nodes.get('Principled BSDF'); say('fbx reimport mat '+m.name, [[round(x,3) for x in b.inputs['Base Color'].default_value], round(b.inputs['Roughness'].default_value,3), b.inputs['Base Color'].is_linked])
except Exception as e: say("fbx reimport FAILED", str(e).strip().splitlines()[-1][:300])
# USD
from pxr import Usd, UsdGeom, UsdShade, UsdLux
def usd(name, **k):
    p=f'{OUT}/{name}.usdc'; bpy.ops.wm.usd_export(filepath=p, **k); return Usd.Stage.Open(p)
def facts(st):
    out={'up':UsdGeom.GetStageUpAxis(st), 'mpu':UsdGeom.GetStageMetersPerUnit(st), 'default':str(st.GetDefaultPrim().GetPath()), 'prims':[]}
    for pr in st.Traverse():
        d=[str(pr.GetPath()), pr.GetTypeName()]
        if pr.IsA(UsdLux.BoundableLightBase) or pr.IsA(UsdLux.NonboundableLightBase):
            api=UsdLux.LightAPI(pr); d.append({'intensity':api.GetIntensityAttr().Get(), 'exposure':api.GetExposureAttr().Get(), 'normalize':api.GetNormalizeAttr().Get()})
        if pr.IsA(UsdShade.Shader):
            sh=UsdShade.Shader(pr); d.append({'id':sh.GetIdAttr().Get(), **{i.GetBaseName(): str(i.Get()) if not i.HasConnectedSource() else '<linked>' for i in sh.GetInputs() if i.GetBaseName() in ('diffuseColor','roughness','metallic','file','sourceColorSpace')}})
        if pr.IsA(UsdGeom.Gprim):
            b=UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default','render']).ComputeWorldBound(pr).ComputeAlignedRange(); d.append({'min':[round(x,3) for x in b.GetMin()], 'max':[round(x,3) for x in b.GetMax()]})
        if pr.IsInstance(): d.append('instance')
        out['prims'].append(d)
    return out
for label,kw in {'default':{}, 'yup_cm':{'convert_orientation':True,'convert_scene_units':'CENTIMETERS'}, 'inst':{'use_instancing':True}}.items():
    scene(); st=usd('u_'+label, **kw); f=facts(st); say('usd '+label+' stage', {k:f[k] for k in ('up','mpu','default')})
    for d in f['prims']:
        if label=='default' or 'inst' in d[0] or 'box' in d[0]: say('usd '+label, d)
    if label=='default': say('usd files', sorted(os.listdir(OUT+'/textures')) if os.path.isdir(OUT+'/textures') else [])
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.wm.usd_import(filepath=f'{OUT}/u_default.usdc')
say('usd reimport', [(o.name,o.type, [round(x,3) for x in o.matrix_world.translation], [round(x,3) for x in o.dimensions]) for o in bpy.data.objects])
say('usd reimport lights', [(l.name,l.type,round(l.energy,4)) for l in bpy.data.lights])
