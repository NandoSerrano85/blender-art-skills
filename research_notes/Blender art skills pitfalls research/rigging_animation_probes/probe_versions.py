import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..')); OUTDIR = os.path.join(__import__('tempfile').gettempdir(), 'rig_probe_out'); os.makedirs(OUTDIR, exist_ok=True)
"""Version-agnostic probe: run on bpy 4.2, 4.5 and 5.3 to see what differs for rig and animation scripts."""
import bpy, sys, math, inspect, os
sys.path.insert(0, REPO + '/skills/blender-character-animation/scripts')
V = bpy.app.version; print('#' * 8, 'VERSION', bpy.app.version_string)
bpy.ops.wm.read_factory_settings(use_empty=True)
has = lambda o, *n: {k: hasattr(o, k) for k in n}
ob = bpy.data.objects.new('Empty', None); bpy.context.scene.collection.objects.link(ob)
ob.keyframe_insert('location', frame=1); ob.location.x = 1; ob.keyframe_insert('location', frame=10)
ad = ob.animation_data; act = ad.action
print('Action:', has(act, 'fcurves', 'groups', 'id_root', 'slots', 'layers', 'is_action_legacy', 'is_action_layered', 'fcurve_ensure_for_datablock'))
print('AnimData:', has(ad, 'action_slot', 'action_suitable_slots', 'last_slot_identifier', 'action_slot_handle'))
if hasattr(act, 'slots'): print('  auto slot:', [(s.identifier, getattr(s, 'target_id_type', '?')) for s in act.slots], '| layers', len(act.layers))
if hasattr(act, 'layers') and len(act.layers):
    st = act.layers[0].strips[0]; print('  strip:', has(st, 'channelbag', 'channelbags', 'channels'))
    try: bag = st.channelbag(ad.action_slot); print('  strip.channelbag(slot) ->', len(bag.fcurves), 'fcurves | fcurves.new doc:', bag.fcurves.new.__doc__.strip().split('\n')[0], '| has ensure:', hasattr(bag.fcurves, 'ensure'))
    except Exception as e: print('  strip.channelbag ERR', e)
if hasattr(act, 'fcurves'): print('  legacy action.fcurves ->', len(act.fcurves), '| new doc:', act.fcurves.new.__doc__.strip().split('\n')[0])
try:
    from bpy_extras import anim_utils; print('anim_utils:', [n for n in ('action_get_channelbag_for_slot', 'action_ensure_channelbag_for_slot', 'action_get_first_suitable_slot', 'animdata_get_channelbag_for_assigned_slot') if hasattr(anim_utils, n)])
except Exception as e: print('anim_utils ERR', e)
ob2 = bpy.data.objects.new('Other', None); bpy.context.scene.collection.objects.link(ob2); ob2.animation_data_create(); ob2.animation_data.action = act
bpy.context.scene.frame_set(10); bpy.context.view_layer.update()
print('second object after `.action = act`: slot =', getattr(ob2.animation_data, 'action_slot', 'n/a'), '| x =', round(ob2.matrix_world.translation.x, 3), '(1.0 means it is animated)')
a3 = bpy.data.actions.new('fresh'); ob3 = bpy.data.objects.new('Third', None); bpy.context.scene.collection.objects.link(ob3); ob3.animation_data_create(); ob3.animation_data.action = a3
ob3.keyframe_insert('location', frame=1); print('keyframe_insert into a fresh assigned action: slot', getattr(ob3.animation_data, 'action_slot', 'n/a'), '| slots', [s.identifier for s in a3.slots] if hasattr(a3, 'slots') else 'n/a')
# armature
arm = bpy.data.armatures.new('A'); ao = bpy.data.objects.new('A', arm); bpy.context.scene.collection.objects.link(ao); bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode='EDIT')
e = arm.edit_bones.new('b'); e.head = (0, 0, 0); e.tail = (0, 0, 1); bpy.ops.object.mode_set(mode='OBJECT')
print('Bone:', has(arm.bones['b'], 'select', 'select_head', 'hide', 'layers', 'collections'), '| PoseBone:', has(ao.pose.bones['b'], 'select', 'hide', 'bone_group'), '| Armature:', has(arm, 'layers', 'collections', 'collections_all'), '| Pose:', has(ao.pose, 'bone_groups'))
print('constraints.new doc:', ao.pose.bones['b'].constraints.new.__doc__.strip().split('\n')[0], '| convert_rotation_mode:', hasattr(ao.pose.bones['b'], 'convert_rotation_mode'))
# exporters
try:
    rna = bpy.ops.export_scene.gltf.get_rna_type().properties
    print('glTF defaults:', {k: (rna[k].default if k in rna else 'MISSING') for k in ('export_animation_mode', 'export_anim_single_armature', 'export_def_bones', 'export_force_sampling', 'export_influence_nb', 'export_apply', 'export_rest_position_armature', 'export_anim_slide_to_zero', 'export_reset_pose_bones', 'export_optimize_animation_size', 'export_merge_animation', 'export_nla_strips', 'export_leaf_bone', 'export_hierarchy_flatten_bones', 'export_armature_object_remove', 'export_bake_animation', 'export_sampling_interpolation_fallback')})
    rna = bpy.ops.export_scene.fbx.get_rna_type().properties
    print('FBX defaults:', {k: (rna[k].default if k in rna else 'MISSING') for k in ('global_scale', 'apply_unit_scale', 'apply_scale_options', 'bake_space_transform', 'use_armature_deform_only', 'add_leaf_bones', 'primary_bone_axis', 'secondary_bone_axis', 'armature_nodetype', 'bake_anim', 'bake_anim_use_all_bones', 'bake_anim_use_nla_strips', 'bake_anim_use_all_actions', 'bake_anim_force_startend_keying', 'bake_anim_simplify_factor', 'use_mesh_modifiers', 'axis_forward', 'axis_up')})
except Exception as ex: print('exporter probe ERR', ex)
print('ops:', {p: hasattr(getattr(bpy.ops, p.split('.')[0]), p.split('.')[1]) and bool(getattr(getattr(bpy.ops, p.split('.')[0]), p.split('.')[1]).idname()) for p in ('wm.fbx_import', 'anim.rotation_mode_convert', 'anim.separate_slots', 'anim.merge_animation', 'anim.convert_legacy_action', 'poselib.create_pose_asset', 'poselib.apply_pose_asset')} if False else '')
for p in ('wm.fbx_import', 'anim.rotation_mode_convert', 'anim.separate_slots', 'anim.merge_animation', 'anim.convert_legacy_action', 'poselib.create_pose_asset', 'pose.convert_rotation', 'anim.slot_channels_move_to_new_action'):
    mod, name = p.split('.')
    try: getattr(getattr(bpy.ops, mod), name).get_rna_type(); ok = True
    except Exception: ok = False
    print('  op', p, ok)
# the skill itself
try:
    import motion as m, bmesh
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bones = {'root': ((0, 0, 0), (0, .2, 0), None), 'lower': ((0, 0, 0), (0, 0, 1), 'root'), 'upper': ((0, 0, 1), (0, 0, 2), 'lower'), 'tip': ((0, 0, 2), (0, 0, 2.5), 'upper')}
    r = m.rig('arm', bones); bm = bmesh.new(); bmesh.ops.create_cone(bm, segments=12, radius1=.2, radius2=.2, depth=2, cap_ends=True); bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 1)); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3)
    me = bpy.data.meshes.new('t'); bm.to_mesh(me); bm.free(); t = bpy.data.objects.new('t', me); bpy.context.scene.collection.objects.link(t)
    m.bind_auto(t, r); m.pose(r, 'upper', {1: (0, 0, 0), 12: (40, 0, 0), 25: (0, 0, 0)}); m.follow(r, ['tip'], 24); ok = m.check_loop(r, 24); m.ease(r); m.cycle(r); m.on_twos(r)
    print('motion.py on this version: rig/bind_auto/pose/follow/check_loop/ease/cycle/on_twos all ran; curves =', len(m.of(r)), '| action', r.animation_data.action.name)
    p = OUTDIR + '/ver_%d_%d.glb' % V[:2]; bpy.ops.export_scene.gltf(filepath=p, export_format='GLB'); print('glTF export ok', os.path.getsize(p), 'bytes ->', p)
except Exception as ex:
    import traceback; traceback.print_exc(); print('motion.py FAILED on this version:', type(ex).__name__, ex)
