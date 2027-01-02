"""Do a light's exposure and colour temperature reach the file? python probe_light.py <folder>"""
import bpy, json, struct, sys, os
bpy.ops.wm.read_factory_settings(use_empty=True)
l=bpy.data.lights.new('p','POINT'); l.energy=100; l.exposure=2; l.use_temperature=True; l.temperature=2000; l.color=(1,1,1)
bpy.context.scene.collection.objects.link(bpy.data.objects.new('p',l))
p=os.path.join(sys.argv[1],'x.glb'); bpy.ops.export_scene.gltf(filepath=p, export_lights=True)
d=open(p,'rb').read(); n=struct.unpack('<I',d[12:16])[0]
print('## light exposure 2, 2000 K', json.loads(d[20:20+n])['extensions']['KHR_lights_punctual']['lights'], 'temperature_color', list(l.temperature_color))
