import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..')); OUTDIR = os.path.join(__import__('tempfile').gettempdir(), 'rig_probe_out'); os.makedirs(OUTDIR, exist_ok=True)
"""Exercise motion.py on Blender 5.3.1 and measure the things the research says go wrong."""
import bpy, bmesh, sys, os, json, struct, math, traceback
sys.path.insert(0, REPO + '/skills/blender-character-animation/scripts')
import motion as m
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
OUT = OUTDIR

def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
def T(name, fn):
    try: r = fn(); print('OK  ', name, '->', r if not hasattr(r, 'name') else r.name); return r
    except Exception as e: print('FAIL', name, '->', type(e).__name__, str(e)[:300]); return None

def tube(name, a=(0, 0, 0), b=(0, 0, 2), r=0.15, rings=24, seg=16):
    bm = bmesh.new(); a, b = Vector(a), Vector(b); ax = (b - a).normalized()
    u = ax.orthogonal().normalized(); v = ax.cross(u)
    loops = []
    for i in range(rings + 1):
        c = a.lerp(b, i / rings); loops.append([bm.verts.new(c + r * (math.cos(2 * math.pi * k / seg) * u + math.sin(2 * math.pi * k / seg) * v)) for k in range(seg)])
    for i in range(rings):
        for k in range(seg): bm.faces.new((loops[i][k], loops[i][(k + 1) % seg], loops[i + 1][(k + 1) % seg], loops[i + 1][k]))
    bm.faces.new(reversed(loops[0])); bm.faces.new(loops[-1]); bm.normal_update()
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob

def weights(ob):
    names = [g.name for g in ob.vertex_groups]; rows = []
    for v in ob.data.vertices: rows.append({names[g.group]: g.weight for g in v.groups})
    return rows
def weight_report(ob, rig):
    deform = {b.name for b in rig.data.bones if b.use_deform}; rows = weights(ob)
    sums = [sum(w for n, w in r.items() if n in deform) for r in rows]
    return dict(verts=len(rows), zero=sum(1 for s in sums if s < 1e-6), min_sum=round(min(sums), 4), max_sum=round(max(sums), 4), not_normalised=sum(1 for s in sums if abs(s - 1) > 1e-3),
                max_infl=max(sum(1 for n, w in r.items() if n in deform and w > 0) for r in rows), groups_without_bone=[g.name for g in ob.vertex_groups if g.name not in rig.data.bones])
def volume(ob):
    dg = bpy.context.evaluated_depsgraph_get(); e = ob.evaluated_get(dg); me = e.to_mesh(); bm = bmesh.new(); bm.from_mesh(me); v = bm.calc_volume(signed=True)
    bvh = BVHTree.FromBMesh(bm); inter = [p for p in bvh.overlap(bvh) if p[0] < p[1] and not (set(v.index for v in bm.faces[p[0]].verts) & set(v.index for v in bm.faces[p[1]].verts))] if True else []
    bm.faces.ensure_lookup_table(); bm.free(); e.to_mesh_clear(); return round(v, 5), len(inter)

print('=' * 20, '1. rig() and bind*()')
reset()
bones = {'root': ((0, 0, 0), (0, .2, 0), None), 'lower': ((0, 0, 0), (0, 0, 1), 'root'), 'upper': ((0, 0, 1), (0, 0, 2), 'lower')}
r = T('rig', lambda: m.rig('arm', bones)); t = tube('tube')
print('use_deform flags:', {b.name: b.use_deform for b in r.data.bones}, '| use_connect:', {b.name: b.use_connect for b in r.data.bones}, '| rolls zero:', True)
T('bind_auto', lambda: m.bind_auto(t, r)); print('bind_auto weights:', weight_report(t, r))
t2 = tube('tube2'); T('bind_chain', lambda: m.bind_chain(t2, r, ['lower', 'upper'])); print('bind_chain weights:', weight_report(t2, r))
T('bind_chain again (re-bind)', lambda: m.bind_chain(t2, r, ['lower', 'upper'])); print('groups after 2nd bind_chain:', [g.name for g in t2.vertex_groups], '| modifiers:', [md.type for md in t2.modifiers]); print('  ', weight_report(t2, r))
t3 = tube('tube3'); m.bind(t3, r, 'upper'); m.bind(t3, r, 'upper'); print('groups after bind() twice:', [g.name for g in t3.vertex_groups])
T('bind to a bone that does not exist', lambda: m.bind(tube('t4'), r, 'nope')); print('   t4 groups', [g.name for g in bpy.data.objects['t4'].vertex_groups], weight_report(bpy.data.objects['t4'], r))
T('key() on a pose bone', lambda: m.key(r.pose.bones['upper'], 'location', {1: (0, 0, 0), 5: (0, 0, .1)}))

print('=' * 20, '2. candy wrapper: 170 degree twist, LBS vs dual quaternion')
reset(); r = m.rig('arm', bones); t = tube('tube'); m.bind_chain(t, r, ['lower', 'upper'])
v0 = volume(t)
for tw in (90, 170):
    m.pose(r, 'upper', {1: (0, 0, 0), 10: (0, 0, tw)}); bpy.context.scene.frame_set(10)
    t.modifiers[0].use_deform_preserve_volume = False; a = volume(t); t.modifiers[0].use_deform_preserve_volume = True; b = volume(t)
    print(f'twist {tw}: rest volume {v0[0]}, linear {a[0]} ({a[0] / v0[0]:.1%}), preserve volume {b[0]} ({b[0] / v0[0]:.1%})')
m.pose(r, 'upper', {1: (0, 0, 0), 10: (120, 0, 0)}); bpy.context.scene.frame_set(10)
t.modifiers[0].use_deform_preserve_volume = False; a = volume(t); t.modifiers[0].use_deform_preserve_volume = True; b = volume(t)
print(f'bend 120: linear {a[0] / v0[0]:.1%} self-intersecting face pairs {a[1]}; preserve volume {b[0] / v0[0]:.1%} pairs {b[1]}')

print('=' * 20, '3. _attach() puts Armature before Mirror')
reset(); bones2 = {'root': ((0, 0, 0), (0, .2, 0), None), 'arm.L': ((0.1, 0, 1), (1, 0, 1), 'root'), 'arm.R': ((-0.1, 0, 1), (-1, 0, 1), 'root')}
r = m.rig('r', bones2); half = tube('half', (0.1, 0, 1), (1, 0, 1), rings=6, seg=8); mir = half.modifiers.new('Mirror', 'MIRROR')
for n in ('arm.L', 'arm.R'): half.vertex_groups.new(name=n)
half.vertex_groups['arm.L'].add(range(len(half.data.vertices)), 1, 'REPLACE'); m._attach(half, r)
print('modifier order after _attach:', [md.type for md in half.modifiers])
m.pose(r, 'arm.L', {1: (0, 0, 0), 10: (0, -60, 0)}); bpy.context.scene.frame_set(10)
def side_tops(ob):
    dg = bpy.context.evaluated_depsgraph_get(); me = ob.evaluated_get(dg).to_mesh(); L = max(v.co.z for v in me.vertices if v.co.x > 0); R = max(v.co.z for v in me.vertices if v.co.x < 0); return round(L, 3), round(R, 3)
print('only arm.L is raised. highest z on +X side, -X side with Armature FIRST:', side_tops(half))
half.modifiers.move(0, 1); print('with Mirror first, Armature second:', [md.type for md in half.modifiers], side_tops(half))

print('=' * 20, '4. automatic weights (bone heat) from a script, clean and broken meshes')
def heat(label, make):
    reset(); r = m.rig('arm', bones); ob = make(); bpy.context.view_layer.objects.active = r; ob.select_set(True); r.select_set(True)
    try: res = bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    except Exception as e: res = 'EXC ' + str(e)[:200]
    print(label, '| operator returned', res, '|', weight_report(ob, r) if ob.vertex_groups else 'NO GROUPS')
heat('clean tube', lambda: tube('t'))
def tiny():
    o = tube('t', (0, 0, 0), (0, 0, 2), r=0.15); return o
def doubled():
    o = tube('t'); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:]); bm.to_mesh(o.data); bm.free(); return o
heat('two coincident shells (duplicated geometry)', doubled)
def nested():
    o = tube('t'); i = tube('i', r=0.05); bm = bmesh.new(); bm.from_mesh(o.data); bm.from_mesh(i.data); bm.to_mesh(o.data); bm.free(); bpy.data.objects.remove(i); return o
heat('shell nested inside a shell', nested)
def far():
    o = tube('t', (5, 0, 0), (5, 0, 2)); return o
heat('mesh far from the bones', far)
def flipped():
    o = tube('t'); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.reverse_faces(bm, faces=bm.faces[:]); bm.to_mesh(o.data); bm.free(); return o
heat('normals flipped inside out', flipped)
def small():
    reset_scale = 0.001; o = tube('t', (0, 0, 0), (0, 0, 2 * reset_scale), r=0.15 * reset_scale); return o
def heat_small():
    reset(); sb = {k: (tuple(c * 0.001 for c in h), tuple(c * 0.001 for c in t), p) for k, (h, t, p) in bones.items()}
    r = m.rig('arm', sb); ob = small(); bpy.context.view_layer.objects.active = r; ob.select_set(True); r.select_set(True)
    res = bpy.ops.object.parent_set(type='ARMATURE_AUTO'); print('2 mm tall mesh and rig | operator returned', res, '|', weight_report(ob, r) if ob.vertex_groups else 'NO GROUPS')
heat_small()

print('=' * 20, '5. stretch with a rotated child: shear')
reset(); r = m.rig('arm', bones); t = tube('tube'); m.bind_chain(t, r, ['lower', 'upper'])
m.pose(r, 'lower', stretch={1: 1.0, 10: 1.4}); m.pose(r, 'upper', {1: (0, 0, 0), 10: (45, 0, 0)}); bpy.context.scene.frame_set(10)
M = r.pose.bones['upper'].matrix.to_3x3(); c = [M.col[i].normalized() for i in range(3)]
print('child bone axes dot products (0 = no shear):', [round(c[0].dot(c[1]), 3), round(c[1].dot(c[2]), 3), round(c[0].dot(c[2]), 3)], '| inherit_scale =', r.data.bones['upper'].inherit_scale)

print('=' * 20, '6. glTF export of what the skill builds')
def glb(path):
    d = open(path, 'rb').read(); n = struct.unpack('<I', d[12:16])[0]; return json.loads(d[20:20 + n]), d[20 + n + 8:]
def acc(j, bin_, i):
    a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]; comp = {5120: 'b', 5121: 'B', 5122: 'h', 5123: 'H', 5125: 'I', 5126: 'f'}[a['componentType']]; n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0); vals = struct.unpack_from('<' + comp * (n * a['count']), bin_, off); return [vals[k:k + n] for k in range(0, len(vals), n)], a
def summary(path):
    j, b = glb(path); out = {'animations': [(a.get('name'), len(a['channels'])) for a in j.get('animations', [])], 'skins': [(s.get('name'), len(s['joints'])) for s in j.get('skins', [])], 'nodes': [n.get('name') for n in j['nodes']]}
    for me in j.get('meshes', []):
        for p in me['primitives']:
            at = p['attributes']; out.setdefault('attrs', []).append(sorted(k for k in at if k.startswith(('JOINTS', 'WEIGHTS'))))
            if 'WEIGHTS_0' in at:
                w, a = acc(j, b, at['WEIGHTS_0']); s = [sum(x) for x in w]; out['weights'] = dict(type=a['componentType'], normalized=a.get('normalized'), min_sum=round(min(s), 5), max_sum=round(max(s), 5))
            out['targets'] = len(p.get('targets', []))
    for a in j.get('animations', []):
        for s in a['samplers']:
            out.setdefault('interp', set()).add(s.get('interpolation', 'LINEAR'))
        t, _ = acc(j, b, a['samplers'][0]['input']); out.setdefault('times', []).append((a.get('name'), round(t[0][0], 4), round(t[-1][0], 4), len(t)))
    return out
reset(); bones3 = {'root': ((0, 0, 0), (0, .2, 0), None), 'lower': ((0, 0, 0), (0, 0, 1), 'root'), 'upper': ((0, 0, 1), (0, 0, 2), 'lower'), 'ctrl': ((0.5, 0, 2), (0.5, 0, 2.3), 'root')}
r = m.rig('hero', bones3); t = tube('body'); m.bind_auto(t, r)
m.pose(r, 'upper', {1: (0, 0, 0), 12: (40, 0, 0), 25: (0, 0, 0)}); idle = r.animation_data.action; print('first action name given by Blender:', idle.name)
walk = bpy.data.actions.new('walk'); r.animation_data.action = walk; print('new action assigned; slot is', r.animation_data.action_slot)
m.pose(r, 'lower', {1: (0, 0, 0), 12: (0, 30, 0), 25: (0, 0, 0)}); m.pose(r, 'lower', stretch={1: 1, 12: 1.3, 25: 1}); m.cycle(r)
print('after pose(): slot', r.animation_data.action_slot.identifier, '| actions in file:', [(a.name, [s.identifier for s in a.slots], a.users) for a in bpy.data.actions])
for label, kw in (('defaults', {}), ('deform bones only', dict(export_def_bones=True)), ('anim_single_armature off', dict(export_anim_single_armature=False)), ('NLA_TRACKS mode', dict(export_animation_mode='NLA_TRACKS'))):
    p = f'{OUT}/hero_{label.replace(" ", "_")}.glb'
    try: bpy.ops.export_scene.gltf(filepath=p, export_format='GLB', **kw); print(label, '->', summary(p))
    except Exception as e: print(label, 'EXPORT FAILED', str(e)[:300])
# unapplied scale and a sheared stretch
r.scale = (2, 2, 2); p = f'{OUT}/hero_scaled.glb'; bpy.ops.export_scene.gltf(filepath=p, export_format='GLB'); j, _ = glb(p); print('armature object scale 2 exported as node:', [(n['name'], n.get('scale')) for n in j['nodes'] if n.get('name') in ('hero', 'body')])
# shape key + modifier
r.scale = (1, 1, 1); t.shape_key_add(name='Basis'); k = t.shape_key_add(name='Fat'); t.modifiers.new('Sub', 'SUBSURF')
for label, kw in (('shape key, apply modifiers OFF', dict(export_apply=False)), ('shape key, apply modifiers ON', dict(export_apply=True))):
    p = f'{OUT}/sk.glb'; bpy.ops.export_scene.gltf(filepath=p, export_format='GLB', **kw); s = summary(p); print(label, '-> morph targets:', s.get('targets'), '| verts-with-weights attrs', s.get('attrs'))

print('=' * 20, '7. check_loop only reads curves')
reset(); r = m.rig('arm', bones)
m.pose(r, 'upper', {1: (0, 0, 0), 13: (0, 0, 170), 25: (0, 0, 360)}); print('a 360 degree spin, key values differ but the pose is identical:'); m.check_loop(r, 24)
reset(); r = m.rig('arm', bones); m.pose(r, 'upper', move={1: (0, 0, 0), 13: (0, .2, 0), 25: (0, 0, 0)})
for c in m.of(r):
    for k in c.keyframe_points: k.interpolation = 'LINEAR'
print('linear triangle wave (velocity reverses at the seam exactly as it does mid-clip):'); m.check_loop(r, 24)
