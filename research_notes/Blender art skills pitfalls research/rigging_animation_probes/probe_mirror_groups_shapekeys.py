"""Mirror needs the opposite-side vertex group; shape keys are lost by Apply Modifiers only when another modifier is applied.
Runs against the skill as it is in the repository when you run it (the working copy), so results change as the skill changes.
Usage: python probe_mirror_groups_shapekeys.py   (needs the bpy module; no Blender window)"""
import sys, os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'skills', 'blender-character-animation', 'scripts')); sys.path.insert(0, os.path.join(REPO, 'skills', 'blender-character-modeling', 'scripts'))
OUT = os.path.join(tempfile.gettempdir(), 'rig_probe_out'); os.makedirs(OUT, exist_ok=True)
import math, json, struct
import bpy, bmesh
import motion as m, rig_check
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
def tube(name='tube', h=1.0, x=0.0, segs=20):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.1, radius2=0.1, depth=h)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(x, 0, h / 2))
    for i in range(1, segs): bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, h * i / segs), plane_no=(0, 0, 1))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
def tops(o):
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); e = o.evaluated_get(dg); me = e.to_mesh()
    r = tuple(round(max(v.co.z for v in me.vertices if (v.co.x > 0) == s), 3) for s in (True, False)); e.to_mesh_clear(); return r
print('bpy', bpy.app.version_string)
for pre in (False, True):
    reset(); t = tube('half', 1.0, 0.4); t.modifiers.new('Mirror', 'MIRROR')
    r = m.rig('r', {'root': ((0, 0, 0), (0, 0, .2), None), 'arm.L': ((.4, 0, .5), (.4, 0, 1), 'root'), 'arm.R': ((-.4, 0, .5), (-.4, 0, 1), 'root')})
    if pre: t.vertex_groups.new(name='arm.R')
    m.bind_chain(t, r, ['root', 'arm.L']); m.pose(r, 'arm.L', move={1: (0, 0, .5)}); bpy.context.scene.frame_set(1)
    print('opposite group exists before binding:', pre, '| modifiers', [x.type for x in t.modifiers], '| groups', [g.name for g in t.vertex_groups], '| top z on +X, -X:', tops(t), '| rig_check notes:', rig_check.check(r, [t], quiet=True))
    if not pre:
        t.vertex_groups.new(name='arm.R'); t.data.update(); t.update_tag(); bpy.context.view_layer.update(); print('   after adding an empty arm.R group and tagging the mesh:', tops(t))
# shape keys and Apply Modifiers, with and without a non-armature modifier
import json, struct
def targets(p):
    d = open(p, 'rb').read(); n = struct.unpack('<I', d[12:16])[0]; return len(json.loads(d[20:20 + n])['meshes'][0]['primitives'][0].get('targets', []))
for sub in (False, True):
    reset(); t = tube(); r = m.rig('r', {'lower': ((0, 0, 0), (0, 0, .5), None), 'upper': ((0, 0, .5), (0, 0, 1), 'lower')}); m.bind_auto(t, r)
    t.shape_key_add(name='Basis'); t.shape_key_add(name='puff')
    if sub: t.modifiers.new('Sub', 'SUBSURF')
    res = []
    for ap in (False, True):
        p = os.path.join(OUT, 'sk.glb'); bpy.ops.export_scene.gltf(filepath=p, export_format='GLB', export_apply=ap); res.append(targets(p))
    print('shape key | subdivision modifier present:', sub, '| morph targets with Apply Modifiers off, on:', res)
