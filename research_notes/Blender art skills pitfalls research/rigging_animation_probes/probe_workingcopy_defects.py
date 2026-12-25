"""Re-test of the defects reported for the committed motion.py.
Runs against the skill as it is in the repository when you run it (the working copy), so results change as the skill changes.
Usage: python probe_workingcopy_defects.py   (needs the bpy module; no Blender window)"""
import sys, os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'skills', 'blender-character-animation', 'scripts')); sys.path.insert(0, os.path.join(REPO, 'skills', 'blender-character-modeling', 'scripts'))
OUT = os.path.join(tempfile.gettempdir(), 'rig_probe_out'); os.makedirs(OUT, exist_ok=True)
import math, json, struct
import bpy, bmesh
from mathutils import Vector
import motion as m
print('bpy', bpy.app.version_string)

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def tube(name='tube', h=1.0, x=0.0, segs=20):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.1, radius2=0.1, depth=h)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(x, 0, h / 2))
    for i in range(1, segs): bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, h * i / segs), plane_no=(0, 0, 1))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
def top_z(o, side):
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = e.to_mesh()
    z = max((e.matrix_world @ v.co).z for v in me.vertices if (v.co.x > 0) == (side > 0)); e.to_mesh_clear(); return round(z, 3)
def glb(path):
    d = open(path, 'rb').read(); n = struct.unpack('<I', d[12:16])[0]; return json.loads(d[20:20 + n])

# 1 mirror order
reset(); t = tube('half', 1.0, 0.4); t.modifiers.new('Mirror', 'MIRROR')
r = m.rig('r', {'root': ((0, 0, 0), (0, 0, .2), None), 'arm.L': ((.4, 0, .5), (.4, 0, 1), 'root'), 'arm.R': ((-.4, 0, .5), (-.4, 0, 1), 'root')})
m.bind_chain(t, r, ['root', 'arm.L']); print('1 modifiers:', [x.type for x in t.modifiers])
m.pose(r, 'arm.L', move={1: (0, 0, .5)}); bpy.context.scene.frame_set(1); bpy.context.view_layer.update(); print('1 top z left/right', top_z(t, 1), top_z(t, -1))

# 2 stale matrix
reset(); r = m.rig('r', {'lower': ((0, 0, 0), (0, 0, .5), None), 'upper': ((0, 0, .5), (0, 0, 1), 'lower')}); t = tube(); r.location = (3, 0, 0); t.location = (3, 0, 0)
m.bind_auto(t, r); bpy.context.view_layer.update()
me = t.data; up = t.vertex_groups['upper'].index
wtop = [g.weight for v in me.vertices if v.co.z > 0.9 for g in v.groups if g.group == up]
print('2 mesh world x', round(t.matrix_world.translation.x, 3), '| top verts weighted to upper:', len(wtop), 'mean', round(sum(wtop) / max(len(wtop), 1), 2))

# 3 / 4 rebinding and missing bone
m.bind_chain(t, r, ['lower', 'upper']); m.bind(t, r, 'upper'); print('3 groups after rebinding:', [g.name for g in t.vertex_groups])
try: m.bind(t, r, 'nope'); print('4 no error')
except Exception as e: print('4 raises', type(e).__name__)

# 7 key on pose bone
try: m.key(r.pose.bones['upper'], 'location', {1: (0, 0, 0), 10: (0, 0, .1)}, ease='LINEAR'); print('7 key on pose bone ok; curves', len(m.of(r)))
except Exception as e: print('7 FAILS', type(e).__name__, e)

# 9 stretch shear
reset(); r = m.rig('r', {'lower': ((0, 0, 0), (0, 0, .5), None), 'upper': ((0, 0, .5), (0, 0, 1), 'lower')})
m.pose(r, 'lower', stretch={1: 1.0, 10: 1.4}); m.pose(r, 'upper', {1: (0, 0, 0), 10: (45, 0, 0)}); bpy.context.scene.frame_set(10); bpy.context.view_layer.update()
M = r.pose.bones['upper'].matrix.to_3x3(); c = [M.col[i].normalized() for i in range(3)]
print('9 child axis dots', [round(c[a].dot(c[b]), 3) for a, b in ((0, 1), (0, 2), (1, 2))], '| inherit_scale', r.data.bones['upper'].inherit_scale)

# 8 / 15 / 17 helpers, ik, clips, export with a second character in the file
reset()
def char(name, x):
    r = m.rig(name, {'root': ((x, 0, 0), (x, 0, .1), None), 'thigh': ((x, 0, 1), (x, -.02, .5), 'root'), 'shin': ((x, -.02, .5), (x, 0, 0), 'thigh')}, helpers=['root'])
    t = tube(name + '_mesh', 1.0, x); m.bind_auto(t, r); return r, t
a, ta = char('alice', 0); b, tb = char('bob', 2)
h = m.ik(a, 'shin'); print('8 roots after ik():', [x.name for x in a.data.bones if x.parent is None], '| chain_count', a.pose.bones['shin'].constraints[0].chain_count, '| deform', [x.name for x in a.data.bones if x.use_deform])
m.clip(a, 'idle'); m.pose(a, 'thigh', {1: (0, 0, 0), 13: (20, 0, 0), 25: (0, 0, 0)})
m.clip(a, 'walk-loop'); m.pose(a, 'thigh', {1: (0, 0, 0), 13: (-30, 0, 0), 25: (0, 0, 0)}); m.pose(a, 'shin.ik', move={1: (0, 0, 0), 13: (0, 0, .2), 25: (0, 0, 0)})
m.clip(b, 'bob_wave'); m.pose(b, 'thigh', {1: (0, 0, 0), 13: (40, 0, 0), 25: (0, 0, 0)})
sa = getattr(a.animation_data, 'action_slot', 'n/a'); print('17 alice action', a.animation_data.action.name, '| slot', getattr(sa, 'identifier', sa), '| tracks', [t.name for t in a.animation_data.nla_tracks])
out = os.path.join(OUT, 'alice_%s.glb' % bpy.app.version_string.replace(' ', '_'))
rep = m.export_gltf(out, a); print('15 report:', {k: rep[k] for k in rep if k != 'notes'}, '| notes', rep['notes'])
g = glb(out); print('15 glb animations', [x['name'] for x in g.get('animations', [])], '| joints', [g['nodes'][j]['name'] for j in g['skins'][0]['joints']], '| first/last t per clip',
      [(x['name'], g['accessors'][x['samplers'][0]['input']]['min'], g['accessors'][x['samplers'][0]['input']]['max']) for x in g.get('animations', [])])
# second rig gets alice's action
c2, tc = char('carol', 4); ad = c2.animation_data_create(); ad.action = bpy.data.actions['idle']; print('17 plain assignment to another rig: slot', getattr(ad, 'action_slot', 'n/a'))
m.clip(c2, 'idle'); bpy.context.scene.frame_set(13); bpy.context.view_layer.update()
print('17 after clip(carol, "idle"): slot', getattr(getattr(c2.animation_data, 'action_slot', None), 'identifier', 'n/a'), '| carol thigh angle', round(math.degrees(c2.pose.bones['thigh'].matrix_basis.to_quaternion().angle), 1), '| alice idle users', bpy.data.actions['idle'].users)

# rig_check on the skill's body
import rig_check, figure as f
reset(); bd = f.body(1.6, 6); r = m.rig('hero', bd.bones, helpers=['root']) if 'root' in bd.bones else m.rig('hero', bd.bones); m.bind_auto(bd.mesh, r)
try: res = rig_check.check(r, [bd.mesh], game=True); print('check ->', res if not isinstance(res, (list, tuple)) or len(res) < 12 else res[:12])
except Exception as e: print('check FAILS', type(e).__name__, e)
try: print('stress ->', rig_check.stress(r, bd.mesh, quiet=True))
except Exception as e: print('stress FAILS', type(e).__name__, e)
