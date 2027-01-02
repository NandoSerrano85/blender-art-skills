"""What Blender's glTF exporter writes, asked of the file. python probe_gltf.py <empty folder>"""
import bpy, json, struct, math, os, sys
from mathutils import Vector
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def glb(path):
    d = open(path,'rb').read(); n = struct.unpack('<I', d[12:16])[0]; return json.loads(d[20:20+n]), d[28+n:]
def cube(name, size=1, at=(0,0,0), mat=None):
    bpy.ops.mesh.primitive_cube_add(size=size, location=at); o = bpy.context.object; o.name = name
    if mat: o.data.materials.append(mat)
    return o
def mat(name, **k):
    m = bpy.data.materials.new(name); b = m.node_tree.nodes['Principled BSDF'] if m.node_tree else None
    if b is None: m.use_nodes=True; b = m.node_tree.nodes['Principled BSDF']
    for key, v in k.items(): b.inputs[key].default_value = v
    return m
def export(name, **k):
    p = f'{OUT}/{name}.glb'; bpy.ops.export_scene.gltf(filepath=p, export_format='GLB', **k); return glb(p)
def bounds(doc, i=0):
    a = doc['accessors'][doc['meshes'][i]['primitives'][0]['attributes']['POSITION']]; return a['min'], a['max']
def say(k, v): print('##', k, json.dumps(v, default=str))

# axes and units
fresh(); o = cube('c'); o.data.vertices[0].co = (-.5,-.5,-.5)
o.scale=(1,2,3); o.location=(1,2,3)
doc,_ = export('axes'); say('scaled node', doc['nodes'][0]); say('mesh bounds with object scale', bounds(doc))
bpy.context.scene.unit_settings.scale_length = 0.01
doc,_ = export('unit'); say('scale_length .01 node', doc['nodes'][0]); say('scale_length bounds', bounds(doc))
fresh(); o = cube('c'); o.rotation_euler.z = math.radians(90); o.location = (0,5,0); doc,_=export('rot'); say('rot z 90 at y=5', doc['nodes'][0])
doc,_ = export('yup_off', export_yup=False); say('yup off', doc['nodes'][0])
# negative scale
fresh(); o = cube('c'); o.scale=(-1,1,1); doc,_=export('neg'); say('negative scale node', doc['nodes'][0])

# lights, camera, world
fresh(); cube('c')
def light(kind, **k):
    l = bpy.data.lights.new(kind, kind); o = bpy.data.objects.new(kind, l); bpy.context.scene.collection.objects.link(o)
    for key,v in k.items(): setattr(l,key,v)
    return o
light('SUN', energy=1.0); light('POINT', energy=100.0); light('SPOT', energy=100.0, spot_size=math.radians(60), spot_blend=.25); light('AREA', energy=100.0)
w = bpy.data.worlds.new('w'); bpy.context.scene.world = w
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); bpy.context.scene.collection.objects.link(cam); bpy.context.scene.camera=cam
doc,_ = export('lights_default'); say('default lights', doc.get('extensions')); say('default cameras', doc.get('cameras')); say('nodes', [n.get('name') for n in doc['nodes']])
for mode in ('SPEC','COMPAT','RAW'):
    doc,_ = export('lights_'+mode, export_lights=True, export_cameras=True, export_import_convert_lighting_mode=mode)
    say('lights '+mode, doc.get('extensions',{}).get('KHR_lights_punctual')); 
say('camera', doc.get('cameras')); say('used', doc.get('extensionsUsed')); say('required', doc.get('extensionsRequired'))

# materials
def one(name, m):
    fresh_m = m
    doc,_ = export(name); say(name, {k:doc.get(k) for k in ('materials','extensionsUsed','extensionsRequired','images','textures') if doc.get(k)})
for label, build in {
 'plain': lambda: mat('a', **{'Base Color':(.8,.1,.05,1), 'Roughness':.3, 'Metallic':0}),
 'emis': lambda: mat('a', **{'Emission Color':(1,.5,0,1), 'Emission Strength':5}),
 'coat': lambda: mat('a', **{'Coat Weight':1, 'Transmission Weight':1, 'IOR':1.33, 'Sheen Weight':1, 'Alpha':.5, 'Subsurface Weight':1, 'Anisotropic':.5}),
}.items():
    fresh(); cube('c', mat=build()); doc,_=export('m_'+label); say('material '+label, doc.get('materials')); say(label+' ext', [doc.get('extensionsUsed'), doc.get('extensionsRequired')])
for label, node in {'noise':'ShaderNodeTexNoise','checker':'ShaderNodeTexChecker','ramp_on_rough':'ramp', 'huesat':'huesat'}.items():
    fresh(); m = mat('p'); nt=m.node_tree; b=nt.nodes['Principled BSDF']
    if node=='ramp':
        n=nt.nodes.new('ShaderNodeTexNoise'); r=nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(n.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], b.inputs['Roughness'])
    elif node=='huesat':
        img = bpy.data.images.new('pic', 8,8); img.pack(); t=nt.nodes.new('ShaderNodeTexImage'); t.image=img; h=nt.nodes.new('ShaderNodeHueSaturation'); h.inputs['Saturation'].default_value=.2
        nt.links.new(t.outputs[0], h.inputs['Color']); nt.links.new(h.outputs[0], b.inputs['Base Color'])
    else:
        n=nt.nodes.new(node); nt.links.new(n.outputs[0], b.inputs['Base Color'])
    cube('c', mat=m); doc,_=export('m_'+label); say('material '+label, [doc.get('materials'), doc.get('images')])

# modifiers, shape keys
fresh(); o = cube('c'); md = o.modifiers.new('s','SUBSURF'); md.levels=1; md.render_levels=2
def tris(doc): return sum(doc['accessors'][p['indices']]['count']//3 for m in doc['meshes'] for p in m['primitives'])
doc,_=export('mod_off'); say('subsurf apply off tris', tris(doc))
doc,_=export('mod_on', export_apply=True); say('subsurf apply on tris (view 1, render 2)', tris(doc))
o.shape_key_add(name='Basis'); k=o.shape_key_add(name='k'); k.data[0].co.x += .3
doc,_=export('sk_on', export_apply=True); say('shape keys apply on', [tris(doc), len(doc['meshes'][0]['primitives'][0].get('targets',[]))])
doc,_=export('sk_off'); say('shape keys apply off', [tris(doc), len(doc['meshes'][0]['primitives'][0].get('targets',[]))])

# hidden objects
fresh(); a=cube('shown'); b=cube('hidden_eye', at=(2,0,0)); b.hide_set(True); c=cube('hidden_render', at=(4,0,0)); c.hide_render=True; d=cube('hidden_view', at=(6,0,0)); d.hide_viewport=True
doc,_=export('hidden'); say('hidden default', [n['name'] for n in doc['nodes']])
doc,_=export('hidden_vis', use_visible=True); say('use_visible', [n['name'] for n in doc['nodes']])
doc,_=export('hidden_ren', use_renderable=True); say('use_renderable', [n['name'] for n in doc['nodes']])

# instances
fresh()
col = bpy.data.collections.new('tree'); bpy.context.scene.collection.children.link(col)
src = cube('leafcube'); bpy.context.scene.collection.objects.unlink(src); col.objects.link(src)
bpy.context.view_layer.layer_collection.children['tree'].exclude=True
for i in range(5):
    e = bpy.data.objects.new(f'inst{i}', None); e.instance_type='COLLECTION'; e.instance_collection=col; e.location=(i*3,0,0); bpy.context.scene.collection.objects.link(e)
for label,kw in {'default':{}, 'gn':{'export_gn_mesh':True}, 'gpu':{'export_gpu_instances':True}, 'apply':{'export_apply':True}}.items():
    doc,_=export('inst_'+label, **kw); say('collection instances '+label, {'nodes':len(doc.get('nodes',[])), 'meshes':len(doc.get('meshes',[])), 'with_mesh':sum('mesh' in n for n in doc.get('nodes',[])), 'ext':doc.get('extensionsUsed')})
# linked duplicates
fresh(); a=cube('a'); b=a.copy(); bpy.context.scene.collection.objects.link(b); b.location.x=3
for label,kw in {'default':{}, 'gpu':{'export_gpu_instances':True}, 'apply':{'export_apply':True}}.items():
    doc,_=export('linked_'+label, **kw); say('linked dup '+label, {'nodes':[n for n in doc['nodes']], 'meshes':len(doc['meshes']), 'used':doc.get('extensionsUsed'),'req':doc.get('extensionsRequired')})
md=a.modifiers.new('s','SUBSURF'); b.modifiers.new('s','SUBSURF')
doc,_=export('linked_mod_apply', export_apply=True); say('linked dup with modifiers, apply: meshes', len(doc['meshes']))
# geometry nodes instances
fresh(); bpy.ops.mesh.primitive_grid_add(x_subdivisions=3, y_subdivisions=3, size=4); g=bpy.context.object
leaf = cube('src', .2, at=(0,0,5))
ng = bpy.data.node_groups.new('n','GeometryNodeTree'); ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
i=ng.nodes.new('NodeGroupInput'); o_=ng.nodes.new('NodeGroupOutput'); ip=ng.nodes.new('GeometryNodeInstanceOnPoints'); oi=ng.nodes.new('GeometryNodeObjectInfo'); oi.inputs[0].default_value=leaf
ng.links.new(i.outputs[0], ip.inputs['Points']); ng.links.new(oi.outputs['Geometry'], ip.inputs['Instance']); ng.links.new(ip.outputs[0], o_.inputs[0])
md=g.modifiers.new('n','NODES'); md.node_group=ng
for label,kw in {'default':{}, 'gn':{'export_gn_mesh':True}, 'gn_apply':{'export_gn_mesh':True,'export_apply':True}, 'apply':{'export_apply':True}, 'gn_gpu':{'export_gn_mesh':True,'export_gpu_instances':True}}.items():
    doc,_=export('gn_'+label, **kw); say('gn instances '+label, {'nodes':len(doc.get('nodes',[])), 'with_mesh':sum('mesh' in n for n in doc.get('nodes',[])), 'meshes':len(doc.get('meshes',[])), 'ext':doc.get('extensionsUsed'), 'inst':sum('EXT_mesh_gpu_instancing' in n.get('extensions',{}) for n in doc.get('nodes',[]))})

# compression and image formats
fresh(); m=mat('p'); img=bpy.data.images.new('pic',64,64); img.pack(); t=m.node_tree.nodes.new('ShaderNodeTexImage'); t.image=img; m.node_tree.links.new(t.outputs[0], m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
bpy.ops.mesh.primitive_uv_sphere_add(); bpy.context.object.data.materials.append(m)
cases={'draco':{'export_draco_mesh_compression_enable':True}, 'webp':{'export_image_format':'WEBP'}}
props=bpy.ops.export_scene.gltf.get_rna_type().properties
if 'export_meshopt_compression_enable' in props: cases['meshopt']={'export_meshopt_compression_enable':True}; cases['ktx']={'export_use_ktx_compression':True}
if 'export_image_add_webp' in props: cases['webp_add']={'export_image_add_webp':True}
for label,kw in cases.items():
    try: doc,_=export('c_'+label, **kw); say('compress '+label, {'used':doc.get('extensionsUsed'),'required':doc.get('extensionsRequired'), 'images':[i.get('mimeType') for i in doc.get('images',[])], 'size':os.path.getsize(f'{OUT}/c_{label}.glb')})
    except Exception as e: say('compress '+label, str(e)[:300])

# animation of object, light, material, and other object types
fresh(); o=cube('c'); o.location=(0,0,0); o.keyframe_insert('location', frame=1); o.location=(0,0,2); o.keyframe_insert('location', frame=25)
l=light('POINT', energy=10.0); l.data.keyframe_insert('energy', frame=1); l.data.energy=100; l.data.keyframe_insert('energy', frame=25)
m=mat('a'); o.data.materials.append(m); b=m.node_tree.nodes['Principled BSDF']; b.inputs['Roughness'].keyframe_insert('default_value', frame=1); b.inputs['Roughness'].default_value=1; b.inputs['Roughness'].keyframe_insert('default_value', frame=25)
doc,_=export('anim', export_lights=True); say('anim', [(a.get('name'), [c['target']['path'] for c in a['channels']]) for a in doc.get('animations',[])])
doc,_=export('anim_ptr', export_lights=True, export_animation_mode='ACTIONS', export_pointer_animation=True); say('anim pointer', [(a.get('name'), [c['target'].get('extensions',{}).get('KHR_animation_pointer',{}).get('pointer',c['target']['path']) for c in a['channels']]) for a in doc.get('animations',[])]); say('ptr ext', [doc.get('extensionsUsed'), doc.get('extensionsRequired')])
# rigid body, constraint animation
fresh(); a=cube('driver'); a.keyframe_insert('location',frame=1); a.location.x=3; a.keyframe_insert('location',frame=10)
f=cube('follower'); c=f.constraints.new('COPY_LOCATION'); c.target=a
doc,_=export('constraint'); say('constraint anim', [(x.get('name'), [doc['nodes'][c['target']['node']]['name'] for c in x['channels']]) for x in doc.get('animations',[])])
# curves, text, metaball, empty, vertex colour, custom props
fresh()
cu=bpy.data.curves.new('cu','CURVE'); cu.dimensions='3D'; s=cu.splines.new('POLY'); s.points.add(1); s.points[1].co=(1,0,0,1); cu.bevel_depth=.1; bpy.context.scene.collection.objects.link(bpy.data.objects.new('curve',cu))
t=bpy.data.curves.new('t','FONT'); t.body='Hi'; bpy.context.scene.collection.objects.link(bpy.data.objects.new('text',t))
mb=bpy.data.metaballs.new('mb'); mb.elements.new(); bpy.context.scene.collection.objects.link(bpy.data.objects.new('meta',mb))
e=bpy.data.objects.new('socket',None); e['kind']='grip'; bpy.context.scene.collection.objects.link(e)
doc,_=export('types'); say('types', [(n['name'], 'mesh' in n, n.get('extras')) for n in doc['nodes']])
doc,_=export('types_x', export_extras=True, export_apply=True); say('types extras+apply', [(n['name'], 'mesh' in n, n.get('extras')) for n in doc['nodes']])
fresh(); o=cube('c'); a=o.data.color_attributes.new('Col','FLOAT_COLOR','POINT')
for d_ in a.data: d_.color=(1,0,0,1)
doc,_=export('vc'); say('vcol no material', list(doc['meshes'][0]['primitives'][0]['attributes']))
o.data.materials.append(mat('a'))
doc,_=export('vc_mat'); say('vcol unused by material', list(doc['meshes'][0]['primitives'][0]['attributes']))
