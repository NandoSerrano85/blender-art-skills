import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..')); OUTDIR = os.path.join(__import__('tempfile').gettempdir(), 'rig_probe_out'); os.makedirs(OUTDIR, exist_ok=True)
"""Generate a Rigify human rig headless and measure what a game exporter would receive."""
import bpy, sys, os, addon_utils, json, struct
sys.path.insert(0, HERE)
from probe_gltf import glb
print('#' * 6, bpy.app.version_string)
bpy.ops.wm.read_factory_settings(use_empty=True)
try: addon_utils.enable('rigify', default_set=True);
except Exception as e: print('enable err', e)
try:
    import rigify; print('rigify module', getattr(rigify, 'bl_info', {}).get('version'))
except Exception as e: print('rigify import err', e)
print('metarig ops:', [o for o in dir(bpy.ops.object) if 'metarig' in o][:12])
bpy.ops.object.armature_human_metarig_add(); meta = bpy.context.object
print('metarig:', meta.name, 'bones', len(meta.data.bones), '| collections', [c.name for c in meta.data.collections_all][:30])
def summarise(rig, label):
    B = rig.data.bones; pre = {}
    for b in B: pre[b.name.split('-')[0] if '-' in b.name[:4] else 'ctrl'] = pre.get(b.name.split('-')[0] if '-' in b.name[:4] else 'ctrl', 0) + 1
    deform = [b for b in B if b.use_deform]; bb = [b for b in deform if b.bbone_segments > 1]
    nonDEF_deform = [b.name for b in deform if not b.name.startswith('DEF-')]
    def deform_parent(b):
        p = b.parent
        while p and not p.use_deform: p = p.parent
        return p
    direct_nondeform_parent = [b.name for b in deform if b.parent and not b.parent.use_deform]
    roots = [b.name for b in deform if deform_parent(b) is None]
    print(label, '| bones', len(B), '| by prefix', pre, '| deform', len(deform), '| deform with B-bone segments > 1:', len(bb), sorted({b.bbone_segments for b in bb}), '| deform bones whose direct parent is a non-deform bone:', len(direct_nondeform_parent), '| deform-only hierarchy roots:', roots[:8], len(roots))
    print('   collections:', [(c.name, c.is_visible) for c in rig.data.collections_all])
    print('   inherit_scale used on deform bones:', sorted({b.inherit_scale for b in deform}), '| rotation modes on pose bones:', sorted({p.rotation_mode for p in rig.pose.bones}), '| constraints on DEF bones:', sum(len(rig.pose.bones[b.name].constraints) for b in deform), '| drivers:', len(rig.animation_data.drivers) if rig.animation_data else 0)
    print('   rig object scale', tuple(round(s, 3) for s in rig.scale), '| height (max bone z, armature space):', round(max(max(b.head_local.z, b.tail_local.z) for b in B), 3), '| world height', round(max((rig.matrix_world @ b.tail_local).z for b in B), 3))
bpy.ops.pose.rigify_generate(); rig = bpy.context.object if bpy.context.object and bpy.context.object != meta else [o for o in bpy.data.objects if o.type == 'ARMATURE' and o != meta][0]
print('generated:', rig.name, '| target rig stored on metarig:', meta.data.rigify_target_rig.name if meta.data.rigify_target_rig else None)
summarise(rig, 'human rig')
n0 = len([o for o in bpy.data.objects if o.type == 'ARMATURE'])
bpy.context.view_layer.objects.active = meta; bpy.ops.pose.rigify_generate(); print('generate a second time: armature objects', n0, '->', len([o for o in bpy.data.objects if o.type == 'ARMATURE']), [o.name for o in bpy.data.objects if o.type == 'ARMATURE'])
# metarig with unapplied scale
meta.scale = (2, 2, 2); bpy.context.view_layer.update(); bpy.context.view_layer.objects.active = meta
try: bpy.ops.pose.rigify_generate(); rig = meta.data.rigify_target_rig; bpy.context.view_layer.update(); summarise(rig, 'after generating from a metarig with object scale 2 (not applied)')
except Exception as e: print('generate with scaled metarig FAILED:', str(e)[:300])
meta.scale = (1, 1, 1); bpy.context.view_layer.update(); bpy.context.view_layer.objects.active = meta; bpy.ops.pose.rigify_generate(); rig = meta.data.rigify_target_rig
# export
import bmesh
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=0.3); bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 1)); me = bpy.data.meshes.new('body'); bm.to_mesh(me); o = bpy.data.objects.new('body', me); bpy.context.scene.collection.objects.link(o)
o.vertex_groups.new(name='DEF-spine').add(range(8), 1, 'REPLACE'); md = o.modifiers.new('Armature', 'ARMATURE'); md.object = rig; o.parent = rig
meta.hide_set(True) if False else None
for ob in bpy.data.objects: ob.select_set(ob in (o, rig))
OUT = OUTDIR
for label, kw in (('all bones', {}), ('deform only', dict(export_def_bones=True))):
    p = f'{OUT}/rigify_{label.replace(" ", "_")}.glb'; bpy.ops.export_scene.gltf(filepath=p, export_format='GLB', use_selection=True, **kw); j, _ = glb(p); nodes = j['nodes']; J = j['skins'][0]['joints']; par = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
    roots = [nodes[i]['name'] for i in J if par.get(i) not in J]; print(f'glTF {label}: joints {len(J)} | joint roots {roots[:6]} ({len(roots)}) | file {os.path.getsize(p)} bytes')
for label, kw in (('fbx all', {}), ('fbx deform only, no leaf', dict(use_armature_deform_only=True, add_leaf_bones=False))):
    p = f'{OUT}/rigify_{label.split(",")[0].replace(" ", "_")}.fbx'
    try: bpy.ops.export_scene.fbx(filepath=p, use_selection=True, **kw); print(label, 'written', os.path.getsize(p), 'bytes')
    except Exception as e: print(label, 'FAILED', str(e)[:200])
