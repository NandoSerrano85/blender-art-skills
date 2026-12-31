"""Run by Blender 3.6, not by the suite: writes tests/fixtures/intake_old_36.blend, a small file that carries what old files
carry (Auto Smooth on the mesh, bone layers and a bone group, Principled inputs under their old names, two actions made before
slots). tests/test_intake.py appends it with Blender 5 and demands that intake.report names each leftover.

    blender-3.6/blender -b --factory-startup -P tests/make_intake_old.py -- tests/fixtures/intake_old_36.blend

The file in the repository was written by Blender 3.6.23 (blender.org, Linux) on 29 December 2026."""
import bpy, sys, math
out = sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=.4, depth=1.2, location=(0, 0, .6)); o = bpy.context.object; o.name = 'old_statue'
bpy.ops.object.shade_smooth(); o.data.use_auto_smooth = True; o.data.auto_smooth_angle = math.radians(35)
m = bpy.data.materials.new('old_marble'); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']
p.inputs['Subsurface'].default_value = .3; p.inputs['Specular'].default_value = .8; p.inputs['Transmission'].default_value = .2; p.inputs['Clearcoat'].default_value = .5; p.inputs['Sheen'].default_value = .4; p.inputs['Emission'].default_value = (.2, .1, 0, 1)
o.data.materials.append(m)
arm = bpy.data.armatures.new('old_rig'); rig = bpy.data.objects.new('old_rig', arm); bpy.context.scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
a = arm.edit_bones.new('base'); a.head = (0, 0, 0); a.tail = (0, 0, .6); c = arm.edit_bones.new('top'); c.head = (0, 0, .6); c.tail = (0, 0, 1.2); c.parent = a; c.use_connect = True
bpy.ops.object.mode_set(mode='OBJECT')
arm.bones['base'].layers = [i == 0 for i in range(32)]; arm.bones['top'].layers = [i == 3 for i in range(32)]; arm.layers = [i in (0, 3) for i in range(32)]
grp = rig.pose.bone_groups.new(name='controls'); rig.pose.bones['top'].bone_group = grp
o.parent = rig; o.modifiers.new('Armature', 'ARMATURE').object = rig
for b in ('base', 'top'): o.vertex_groups.new(name=b)
for v in o.data.vertices: o.vertex_groups['top' if v.co.z > 0 else 'base'].add([v.index], 1.0, 'REPLACE')
rig.pose.bones['top'].rotation_mode = 'XYZ'
rig.pose.bones['top'].keyframe_insert('rotation_euler', frame=1); rig.pose.bones['top'].rotation_euler.x = .5; rig.pose.bones['top'].keyframe_insert('rotation_euler', frame=24)
rig.animation_data.action.name = 'old_nod'
loose = bpy.data.actions.new('old_spare'); loose.use_fake_user = True; loose.fcurves.new('location', index=0).keyframe_points.insert(1, 0)
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print('RESULT wrote', out, bpy.app.version_string)
