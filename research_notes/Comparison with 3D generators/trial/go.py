"""python3 go.py chest out.glb 20000 [1024]: build, bake to one hero asset at 2048 (or the size given, for a quick trial), check, export."""
import sys,time,importlib; from kit import *; import hero
n,dst,faces=sys.argv[1],sys.argv[2],int(sys.argv[3]); size=int(sys.argv[4]) if len(sys.argv)>4 else 2048; M=importlib.import_module(n); P=M.model(); t=time.time(); L=getattr(M,'LOW',{})      # LOW: light meshes that the model made itself, tufts above all
r=hero.build(P,f'{n}_maps/a','pbr_ultra',size=size,faces=faces,low={p:L[p.name] for p in P if p.name in L} or None,ao_samples=16,quiet=True); print(n,'BUILD',round(time.time()-t),r['faces'],len(r['parts'])); print(*[f'  {x.severity}: {x}'[:260] for x in r['notes']],sep='\n')
print(*[f'  {o.name}: {len(o.data.polygons)} faces, {sum(p.loop_total==4 for p in o.data.polygons)/len(o.data.polygons):.0%} quads' for o in r['parts']],sep='\n')
c=hero.check(r['parts'],'pbr_ultra',quiet=True); print(n,'CHECK',*[f'  {x.severity} [{x.object}|{x.check}]: {x}'[:300] for x in (c['notes'] if isinstance(c,dict) else c)],sep='\n')
for o in P: o.name+=' detailed'; o.data.name=o.name
for o in r['parts']: o.name=o.name.removesuffix(' low').removesuffix(' light'); o.data.name=o.name      # the file holds the names of the things, not of the work
whole=[]
for g,(at,begin) in getattr(M,'GROUPS',{}).items():                                                                  # a lid that opens, a hat that comes off: one handle for all their parts
    e=bpy.data.objects.new(g,None); bpy.context.scene.collection.objects.link(e); e.location=at; bpy.context.view_layer.update(); whole.append(e)
    for o in r['parts']:
        if o.name.startswith(begin): w=o.matrix_world.copy(); o.parent=e; o.matrix_world=w
bpy.ops.object.select_all(action='DESELECT'); [(o.hide_set(False),o.select_set(True)) for o in [*r['parts'],*whole]]; bpy.ops.export_scene.gltf(filepath=dst,use_selection=True); bpy.ops.wm.save_as_mainfile(filepath=f'{n}.blend')
