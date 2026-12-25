import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..')); OUTDIR = os.path.join(__import__('tempfile').gettempdir(), 'rig_probe_out'); os.makedirs(OUTDIR, exist_ok=True)
"""Check that the version-safe code patterns recommended in the notes run on 4.2 LTS, 4.5 LTS and 5.3."""
import bpy, sys, os, json, struct
sys.path.insert(0, HERE)
from probe_gltf import glb
print('#' * 6, bpy.app.version_string)
bpy.ops.wm.read_factory_settings(use_empty=True)

def fcurves_of(obj):
    """F-curves that animate THIS object (its own slot only)."""
    ad = obj.animation_data
    if not ad or not ad.action: return []
    act = ad.action
    if hasattr(ad, 'action_slot'):                         # 4.4 and later
        slot = ad.action_slot
        if slot is None: return []
        for layer in act.layers:
            for strip in layer.strips:
                bag = strip.channelbag(slot)
                if bag is not None: return list(bag.fcurves)
        return []
    return list(act.fcurves)                               # 4.2, 4.3

def assign_action(obj, act):
    """Assign an action AND a slot. On 4.4+ the first alone can leave the object unanimated."""
    ad = obj.animation_data or obj.animation_data_create()
    ad.action = act
    if hasattr(ad, 'action_slot') and ad.action_slot is None:
        suitable = ad.action_suitable_slots
        ad.action_slot = suitable[0] if len(suitable) else act.slots.new(id_type='OBJECT', name=obj.name)
    return ad

def stash(obj, act, name):
    """Keep a finished clip on its own muted NLA track so exporters see it as a separate, named animation."""
    ad = obj.animation_data; tr = ad.nla_tracks.new(); tr.name = name; st = tr.strips.new(name, int(act.frame_range[0]), act); tr.mute = True
    if hasattr(st, 'action_slot') and st.action_slot is None and len(act.slots): st.action_slot = act.slots[0]
    return tr

arm = bpy.data.armatures.new('A'); r = bpy.data.objects.new('hero', arm); bpy.context.scene.collection.objects.link(r); bpy.context.view_layer.objects.active = r; bpy.ops.object.mode_set(mode='EDIT')
e = arm.edit_bones.new('root'); e.head = (0, 0, 0); e.tail = (0, .2, 0); e2 = arm.edit_bones.new('spine'); e2.head = (0, 0, 1); e2.tail = (0, 0, 1.5); e2.parent = e; bpy.ops.object.mode_set(mode='OBJECT')
import bmesh
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=.3); bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 1.2)); me = bpy.data.meshes.new('b'); bm.to_mesh(me); o = bpy.data.objects.new('body', me); bpy.context.scene.collection.objects.link(o)
o.vertex_groups.new(name='spine').add(range(8), 1, 'REPLACE'); md = o.modifiers.new('Armature', 'ARMATURE'); md.object = r; o.parent = r
clips = {}
for name, ang in (('idle', .2), ('walk', .6)):
    act = bpy.data.actions.new(name); assign_action(r, act); pb = r.pose.bones['spine']
    for f, a in ((1, 0), (13, ang), (25, 0)): pb.rotation_quaternion = (1, a, 0, 0); pb.rotation_quaternion.normalize(); pb.keyframe_insert('rotation_quaternion', frame=f)
    clips[name] = act; print(name, '-> curves on this object:', len(fcurves_of(r)), '| slot:', getattr(r.animation_data, 'action_slot', 'n/a'))
for name, act in clips.items(): stash(r, act, name)
r.animation_data.action = None
other = bpy.data.objects.new('hero2', arm); bpy.context.scene.collection.objects.link(other); assign_action(other, clips['walk']); bpy.context.scene.frame_set(13); bpy.context.view_layer.update()
print('second rig animated through assign_action:', abs(other.pose.bones['spine'].rotation_quaternion.x) > 0.1)
bpy.data.objects.remove(other)
p = OUTDIR + '/patterns_%d_%d.glb' % bpy.app.version[:2]
bpy.ops.export_scene.gltf(filepath=p, export_format='GLB', export_anim_slide_to_zero=True, export_def_bones=True)
j, _ = glb(p); print('exported animations:', [a.get('name') for a in j.get('animations', [])])
try:
    fc = clips['idle'].fcurve_ensure_for_datablock(r, 'location', index=0); print('fcurve_ensure_for_datablock ok')
except Exception as ex: print('fcurve_ensure_for_datablock not available:', type(ex).__name__)
for opn in ('armature.calculate_roll', 'armature.symmetrize', 'object.vertex_group_clean', 'object.vertex_group_normalize_all', 'object.vertex_group_limit_total', 'object.vertex_group_mirror'):
    mod, nm = opn.split('.'); props = getattr(getattr(bpy.ops, mod), nm).get_rna_type().properties
    out = {}
    for pr in props:
        if pr.identifier == 'rna_type': continue
        try: out[pr.identifier] = pr.default if pr.type != 'ENUM' else pr.default
        except Exception: out[pr.identifier] = '?'
    print(opn, out)
