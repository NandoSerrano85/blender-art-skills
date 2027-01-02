"""Modifiers and hidden objects in FBX and USD. python probe_more.py <folder>"""
import bpy, json, struct, sys, os
OUT=sys.argv[1]
from io_scene_fbx import parse_fbx
def say(k,v): print('##',k,json.dumps(v,default=str))
def sc():
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.mesh.primitive_cube_add(); o=bpy.context.object
    m=o.modifiers.new('s','SUBSURF'); m.levels=1; m.render_levels=2; return o
sc(); p=f'{OUT}/mod.fbx'; bpy.ops.export_scene.fbx(filepath=p); root,_=parse_fbx.parse(p)
g=[e for c in root.elems if c.id==b'Objects' for e in c.elems if e.id==b'Geometry'][0]
say('fbx subsurf faces', sum(i<0 for c in g.elems if c.id==b'PolygonVertexIndex' for i in c.props[0]))
for mode in ('RENDER','VIEWPORT'):
    sc(); bpy.ops.wm.usd_export(filepath=f'{OUT}/mod_{mode}.usda', evaluation_mode=mode)
    from pxr import Usd, UsdGeom
    st=Usd.Stage.Open(f'{OUT}/mod_{mode}.usda'); say('usd subsurf '+mode, [(str(q.GetPath()), len(UsdGeom.Mesh(q).GetFaceVertexCountsAttr().Get()), str(UsdGeom.Mesh(q).GetSubdivisionSchemeAttr().Get())) for q in st.Traverse() if q.IsA(UsdGeom.Mesh)])
o=sc(); o.modifiers.clear(); o.scale=(1,2,3); bpy.ops.wm.usd_export(filepath=f'{OUT}/sc.usda'); print(open(f'{OUT}/sc.usda').read()[:1800])
o=sc(); o.hide_render=True; bpy.ops.mesh.primitive_cube_add(); b=bpy.context.object; b.name='eye'; b.hide_set(True); b=bpy.data.objects
bpy.ops.wm.usd_export(filepath=f'{OUT}/hid.usda'); st=Usd.Stage.Open(f'{OUT}/hid.usda'); say('usd hidden', [str(q.GetPath()) for q in st.Traverse() if q.IsA(UsdGeom.Mesh)])
p=f'{OUT}/hid.fbx'; bpy.ops.export_scene.fbx(filepath=p); root,_=parse_fbx.parse(p)
say('fbx hidden', [e.props[1].split(b'\0')[0].decode() for c in root.elems if c.id==b'Objects' for e in c.elems if e.id==b'Model'])
