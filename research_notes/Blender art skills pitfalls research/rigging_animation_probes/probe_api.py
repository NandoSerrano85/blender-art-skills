import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..')); OUTDIR = os.path.join(__import__('tempfile').gettempdir(), 'rig_probe_out'); os.makedirs(OUTDIR, exist_ok=True)
"""Probe the Blender 5.3.1 Python API for the rigging/animation changes that break older scripts."""
import bpy, sys, inspect
print('VERSION', bpy.app.version_string)
bpy.ops.wm.read_factory_settings(use_empty=True)

def has(o, *names): return {n: hasattr(o, n) for n in names}

# ---- actions
ob = bpy.data.objects.new('Empty', None); bpy.context.scene.collection.objects.link(ob)
ob.location = (0, 0, 0); ob.keyframe_insert('location', frame=1); ob.location = (1, 0, 0); ob.keyframe_insert('location', frame=10)
act = ob.animation_data.action
print('ACTION attrs', has(act, 'fcurves', 'groups', 'id_root', 'slots', 'layers', 'is_action_legacy', 'is_action_layered', 'fcurve_ensure_for_datablock', 'frame_range', 'use_frame_range', 'use_cyclic', 'curve_frame_range'))
print('auto action name:', act.name, '| slots:', [(s.name_display, s.identifier, s.target_id_type) for s in act.slots])
print('layers', len(act.layers), 'strips', [(s.type) for s in act.layers[0].strips])
strip = act.layers[0].strips[0]
print('STRIP attrs', has(strip, 'channelbag', 'channelbags', 'channels', 'key_insert'))
print('channelbag sig:', strip.channelbag.__doc__)
cb = strip.channelbag(ob.animation_data.action_slot)
print('CHANNELBAG attrs', has(cb, 'fcurves', 'groups', 'slot', 'slot_handle'))
print('fcurves coll attrs', has(cb.fcurves, 'new', 'find', 'ensure', 'remove', 'clear'))
print('fcurves:', [(f.data_path, f.array_index) for f in cb.fcurves])
print('ANIMDATA attrs', has(ob.animation_data, 'action', 'action_slot', 'action_slot_handle', 'action_suitable_slots', 'last_slot_identifier', 'action_extrapolation', 'action_blend_type', 'action_influence', 'nla_tracks', 'drivers'))
from bpy_extras import anim_utils
print('anim_utils public:', [n for n in dir(anim_utils) if not n.startswith('_')])
for n in ('action_get_channelbag_for_slot', 'action_ensure_channelbag_for_slot', 'action_get_first_suitable_slot'):
    f = getattr(anim_utils, n, None)
    print(' ', n, inspect.signature(f) if f else 'MISSING', '|', (f.__doc__ or '').strip().split('\n')[0] if f else '')
print('get_channelbag:', anim_utils.action_get_channelbag_for_slot(act, ob.animation_data.action_slot))

# assigning an existing action to a second object
ob2 = bpy.data.objects.new('Empty2', None); bpy.context.scene.collection.objects.link(ob2)
ob2.animation_data_create(); ob2.animation_data.action = act
print('2nd object after action assign: slot =', ob2.animation_data.action_slot, '| suitable:', [s.identifier for s in ob2.animation_data.action_suitable_slots])
# new empty action assigned to an object: is a slot chosen?
a2 = bpy.data.actions.new('Fresh'); ob2.animation_data.action = a2
print('fresh action: slots', len(a2.slots), 'layers', len(a2.layers), 'assigned slot', ob2.animation_data.action_slot)
slot = a2.slots.new(id_type='OBJECT', name='Empty2'); ob2.animation_data.action_slot = slot
layer = a2.layers.new('Layer'); st = layer.strips.new(type='KEYFRAME'); bag = st.channelbag(slot, ensure=True)
fc = bag.fcurves.new('location', index=2, group_name='Object Transforms'); fc.keyframe_points.insert(1, 0.0); fc.keyframe_points.insert(10, 2.0)
bpy.context.scene.frame_set(10); bpy.context.view_layer.update(); print('manual channelbag anim drives object z =', round(ob2.matrix_world.translation.z, 3))
try:
    fc2 = a2.fcurve_ensure_for_datablock(ob2, 'location', index=0); print('fcurve_ensure_for_datablock OK ->', fc2.data_path, fc2.array_index)
except Exception as e: print('fcurve_ensure_for_datablock ERR', e)
print('slot attrs', has(slot, 'name_display', 'identifier', 'target_id_type', 'handle', 'users', 'duplicate', 'active', 'select'))

# ---- armature / bones
arm = bpy.data.armatures.new('A'); ao = bpy.data.objects.new('A', arm); bpy.context.scene.collection.objects.link(ao)
bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode='EDIT')
e = arm.edit_bones.new('root'); e.head = (0, 0, 0); e.tail = (0, 0.3, 0)
e2 = arm.edit_bones.new('arm.L'); e2.head = (0.2, 0, 1); e2.tail = (0.6, 0, 1); e2.parent = e
z = arm.edit_bones.new('zero'); z.head = (1, 1, 1); z.tail = (1, 1, 1)
print('EDITBONE attrs', has(e, 'select', 'select_head', 'select_tail', 'hide', 'layers', 'collections', 'roll', 'align_roll', 'use_connect', 'use_deform', 'inherit_scale', 'use_inherit_scale', 'use_inherit_rotation', 'use_local_location', 'bbone_segments', 'color', 'length', 'envelope_distance'))
print('default roll', round(e2.roll, 4), 'x_axis', tuple(round(v, 3) for v in e2.x_axis), 'z_axis', tuple(round(v, 3) for v in e2.z_axis), '| inherit_scale default:', e2.inherit_scale, '| use_deform default:', e2.use_deform, '| use_connect default:', e2.use_connect)
bpy.ops.object.mode_set(mode='OBJECT')
print('bones after leaving edit mode (zero-length bone kept?):', list(arm.bones.keys()))
b = arm.bones['arm.L']; pb = ao.pose.bones['arm.L']
print('BONE attrs', has(b, 'select', 'select_head', 'select_tail', 'hide', 'hide_select', 'layers', 'collections', 'color', 'use_deform', 'inherit_scale', 'use_inherit_scale'))
print('POSEBONE attrs', has(pb, 'select', 'hide', 'bone_group', 'color', 'rotation_mode', 'custom_shape', 'constraints', 'ik_stretch', 'lock_ik_x', 'use_ik_limit_x'))
print('pose bone default rotation_mode:', pb.rotation_mode, '| object default rotation_mode:', ao.rotation_mode)
print('ARMATURE attrs', has(arm, 'layers', 'layers_protected', 'collections', 'collections_all', 'pose_position', 'display_type', 'use_mirror_x', 'relation_line_position'))
print('POSE attrs', has(ao.pose, 'bone_groups', 'ik_solver', 'use_mirror_x', 'use_auto_ik'))
c = arm.collections.new('Deform'); c.assign(b); print('bone collection:', [x.name for x in b.collections], has(c, 'is_visible', 'is_solo', 'assign', 'unassign', 'bones', 'bones_recursive', 'children', 'parent', 'is_visible_effectively', 'is_expanded'))
print('armature.collections.new sig:', arm.collections.new.__doc__.strip().split('\n')[0])

# ---- operators that the checks would call
for path in ('armature.calculate_roll', 'armature.symmetrize', 'armature.autoside_names', 'pose.autoside_names', 'object.vertex_group_normalize_all', 'object.vertex_group_limit_total', 'object.vertex_group_clean', 'object.vertex_group_mirror', 'object.vertex_group_quantize', 'object.vertex_group_smooth', 'object.parent_set', 'object.transform_apply', 'nla.bake', 'anim.keyframe_insert_by_name', 'poselib.create_pose_asset', 'poselib.apply_pose_asset', 'poselib.blend_pose_asset', 'poselib.new', 'pose.rotation_mode_convert', 'anim.rotation_mode_convert', 'export_scene.gltf', 'export_scene.fbx', 'wm.fbx_import', 'wm.fbx_export', 'import_scene.fbx', 'pose.paste', 'pose.armature_apply', 'action.push_down', 'action.stash', 'anim.slot_channels_move_to_new_action', 'anim.separate_slots', 'anim.merge_animation', 'object.data_transfer', 'paint.weight_from_bones', 'anim.euler_filter', 'graph.euler_filter'):
    mod, name = path.split('.'); op = getattr(getattr(bpy.ops, mod), name)
    try: rna = op.get_rna_type(); print('OP', path, 'OK |', rna.description[:110])
    except Exception as ex: print('OP', path, 'MISSING')
rna = bpy.ops.armature.calculate_roll.get_rna_type(); print('calculate_roll types:', [i.identifier for i in rna.properties['type'].enum_items])
rna = bpy.ops.object.parent_set.get_rna_type(); print('parent_set types:', [i.identifier for i in rna.properties['type'].enum_items])
rna = bpy.ops.object.vertex_group_limit_total.get_rna_type(); print('limit_total default limit:', rna.properties['limit'].default, '| group_select_mode default:', rna.properties['group_select_mode'].default)
rna = bpy.ops.nla.bake.get_rna_type(); print('nla.bake props:', [(p.identifier, getattr(p, 'default', None)) for p in rna.properties if p.identifier != 'rna_type'])

# ---- defaults that matter for animation feel
ed = bpy.context.preferences.edit
print('PREFS keyframe_new_interpolation_type =', ed.keyframe_new_interpolation_type, '| keyframe_new_handle_type =', ed.keyframe_new_handle_type, '| fcurve_new_auto_smoothing =', getattr(ed, 'fcurve_new_auto_smoothing', None))
print('scene fps', bpy.context.scene.render.fps, 'frame range', bpy.context.scene.frame_start, bpy.context.scene.frame_end)
me = bpy.data.meshes.new('m'); mo = bpy.data.objects.new('m', me); md = mo.modifiers.new('Arm', 'ARMATURE')
print('ARMATURE MODIFIER attrs', has(md, 'use_deform_preserve_volume', 'use_vertex_groups', 'use_bone_envelopes', 'use_multi_modifier', 'vertex_group', 'invert_vertex_group'), '| defaults: preserve_volume', md.use_deform_preserve_volume, 'vertex_groups', md.use_vertex_groups, 'envelopes', md.use_bone_envelopes)
mm = mo.modifiers.new('Mir', 'MIRROR'); print('MIRROR modifier use_mirror_vertex_groups default:', mm.use_mirror_vertex_groups)
k = bpy.data.objects.new('c', None).constraints; ik = ao.pose.bones['arm.L'].constraints.new('IK')
print('IK attrs', has(ik, 'chain_count', 'pole_target', 'pole_subtarget', 'pole_angle', 'use_tail', 'use_stretch', 'iterations', 'target', 'subtarget'), '| chain_count default', ik.chain_count, '| iterations', ik.iterations, '| use_stretch', ik.use_stretch)
print('inherit_scale enum:', [i.identifier for i in bpy.types.Bone.bl_rna.properties['inherit_scale'].enum_items])
print('rotation_mode enum:', [i.identifier for i in bpy.types.PoseBone.bl_rna.properties['rotation_mode'].enum_items])
# NLA
tr = ob.animation_data.nla_tracks.new(); s = tr.strips.new('walk', 1, act)
print('NLASTRIP attrs', has(s, 'action', 'action_slot', 'action_slot_handle', 'action_suitable_slots', 'last_slot_identifier', 'use_sync_length', 'extrapolation', 'blend_type'), '| strip slot:', s.action_slot)
