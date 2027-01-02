"""The normals of an FBX, from motion.export_fbx and from blender-export: what arrives shades as the scene does (set by hand, weighted, sharp
edges, mirrored, on a prop and on a skinned body with shape keys), the triangles are those Blender draws, a skinned character keeps its
points, weights, keys and takes, the scene is left as it was, and rig_check.normals_apart says where a file differs. Each file is read with
Blender's own importer, not with the check that is under test.
"""
SECONDS = 40
import math, random, time
from harness import case, expect, near, metric, flagged, main, use, out, reset
use('blender-modeling', 'blender-character-modeling', 'blender-cel-shading', 'blender-export', 'blender-character-animation')
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
import motion as m, rig_check as rc, export, toon

BONES = {'root': ((0, 0, 0), (0, 0, .5), None), 'upper': ((0, 0, .5), (0, 0, 1.2), 'root')}


# ------------------------------------------------------------------ the models
def bumpy(name, around=24, up=10, radius=.25, height=1.0, half=False, seed=1):
    """A lumpy tube of quads, none of them flat, so that the diagonal of each matters. half: only x >= 0, for a Mirror modifier."""
    r = random.Random(seed); me = bpy.data.meshes.new(name); steps = around // 2 if half else around
    V = []
    for k in range(up + 1):
        for i in range(steps + (1 if half else 0)):
            a = math.pi * (i / steps - .5) if half else 2 * math.pi * i / around
            on_plane = half and i in (0, steps)
            d = radius * (1 + r.uniform(-.25, .25) * min(1, 24 / around))
            V.append((0 if on_plane else d * math.cos(a), d * math.sin(a), height * k / up + r.uniform(-.2, .2) * height / up))
    wide = steps + (1 if half else 0)
    F = [(k * wide + i, k * wide + (i + 1) % wide, (k + 1) * wide + (i + 1) % wide, (k + 1) * wide + i) for k in range(up) for i in range(steps)]
    me.from_pydata(V, [], F); me.polygons.foreach_set('use_smooth', [True] * len(F))
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def by_hand(o):
    """Normals tilted upwards, as for a face or foliage painted by hand."""
    me = o.data; me.normals_split_custom_set([(n.vector + Vector((0, 0, 1.5))).normalized() for n in me.corner_normals])


def weighted(o):
    o.modifiers.new('bevel', 'BEVEL').width = .02
    o.modifiers.new('weighted', 'WEIGHTED_NORMAL').weight = 100


def sharp(o):
    o.data.set_sharp_from_angle(angle=math.radians(12))


def mirrored(o):
    o.modifiers.new('mirror', 'MIRROR'); by_hand(o)


def negative(o):
    by_hand(o); o.scale = (-1, 1, 1)


PROPS = {'by hand': (by_hand, {}), 'weighted': (weighted, {}), 'sharp edges': (sharp, {}), 'mirrored': (mirrored, dict(half=True)), 'negative scale': (negative, {}), 'bent quads alone': (lambda o: None, {})}


def skinned(change=None, **shape):
    """A body on two bones with two shape keys and custom or sharp normals."""
    o = bumpy('body', **shape); rig = m.rig('rig', BONES)
    o.vertex_groups.new(name='root'); o.vertex_groups.new(name='upper')
    for v in o.data.vertices:
        w = min(1, max(0, (v.co.z - .3) / .4)); o.vertex_groups['upper'].add([v.index], w, 'REPLACE'); o.vertex_groups['root'].add([v.index], 1 - w, 'REPLACE')
    if change: change(o)
    o.shape_key_add(name='Basis'); o.shape_key_add(name='puff'); o.shape_key_add(name='lift')
    for i, p in enumerate(o.data.shape_keys.key_blocks['puff'].data): p.co = p.co * 1.1
    for i, p in enumerate(o.data.shape_keys.key_blocks['lift'].data): p.co.z += .05
    for k in o.data.shape_keys.key_blocks: k.value = 0
    o.parent = rig; o.modifiers.new('rig', 'ARMATURE').object = rig
    return o, rig


def applied_weighted(o):
    """Weighted normals put into the mesh: beside shape keys a modifier is not written."""
    weighted(o); dg = bpy.context.evaluated_depsgraph_get(); new = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o.modifiers.clear(); name = o.data.name; o.data = new; new.name = name


# ------------------------------------------------------------------ reading back
def corners(objects):
    """{(middle of the triangle, corner): world normal} of the objects as Blender draws them at rest, basis shape."""
    got = {}
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    for o in objects:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles(); M = o.matrix_world; N = M.to_3x3().inverted().transposed()
        for t in me.loop_triangles:
            P = [M @ me.vertices[v].co for v in t.vertices]; mid = sum(P, Vector()) / 3
            for p, i in zip(P, t.loops): got[tuple(round(x, 3) for x in (*mid, *p))] = (N @ me.corner_normals[i].vector).normalized()
        ev.to_mesh_clear()
    return got


def read_back(path, want):
    """(largest, mean) angle in degrees between the file's normals and `want`, and how many of the scene's corners have no like one."""
    reset(); bpy.ops.import_scene.fbx(filepath=path)
    for o in bpy.data.objects:
        if o.type == 'ARMATURE': o.data.pose_position = 'REST'
        if o.type == 'MESH' and o.data.shape_keys:
            for k in o.data.shape_keys.key_blocks: k.value = 0
            o.data.shape_keys.animation_data_clear()
        o.animation_data_clear()
    got = corners([o for o in bpy.data.objects if o.type == 'MESH'])
    angles = [math.degrees(want[k].angle(got[k])) for k in want if k in got]
    return max(angles, default=180), sum(angles) / max(len(angles), 1), sum(k not in got for k in want)


def at_rest(rig, o):
    rig.data.pose_position = 'REST'; want = corners([o]); rig.data.pose_position = 'POSE'; return want


def judge(name, path, want):
    worst, mean, missing = read_back(path, want)
    metric(f'{name}: largest normal error (degrees)', worst, better='lower'); metric(f'{name}: mean normal error (degrees)', mean, better='lower')
    expect(missing == 0, f'{name}: {missing} of {len(want)} corners of the scene are not in the file: it is cut otherwise than Blender draws')
    expect(worst < 2, f'{name}: normals off by up to {worst:.1f} degrees (mean {mean:.2f})')


def state():
    return ([(o.name, o.data.name if o.data else None, o.select_get(), [(x.name, x.show_viewport) for x in o.modifiers]) for o in bpy.context.view_layer.objects],
            sorted((x.name, len(x.polygons), x.users) for x in bpy.data.meshes), len(bpy.data.shape_keys), len(bpy.data.actions), bpy.context.view_layer.objects.active.name if bpy.context.view_layer.objects.active else None)


# ------------------------------------------------------------------ the normals
for _what, (_change, _shape) in PROPS.items():
    @case(f'a prop, {_what}: the normals arrive, from motion.export_fbx and from export.prop, and neither has anything to say about them')
    def _(what=_what, change=_change, shape=_shape):
        for who, write in (('export_fbx', lambda o, p: m.export_fbx(p, None, [o])), ('export.prop', lambda o, p: export.prop(o, p, target='unity'))):
            reset(); o = bumpy('prop', **shape); change(o); bpy.context.view_layer.update(); want = corners([o]); before = state(); path = out(f'{who}.fbx')
            r = write(o, path)
            expect(not flagged(r['notes'], 'another normal') and not flagged(r['notes'], 'shades wrong') and not flagged(r['notes'], 'compared'), f'{who}: a sound file is spoken of: {r["notes"]}')
            if who == 'export_fbx': expect(state() == before, f'the scene is not as it was: {before} and {state()}')
            judge(f'{what}, {who}', path, want)


for _what, (_change, _shape) in {'by hand': (by_hand, {}), 'weighted': (applied_weighted, {}), 'sharp edges': (sharp, {}), 'negative scale': (negative, {}), 'bent quads alone': (None, {})}.items():
    @case(f'a skinned body with shape keys, {_what}: the normals arrive and the scene is left as it was')
    def _(what=_what, change=_change, shape=_shape):
        reset(); o, rig = skinned(change, **shape); m.clip(rig, 'idle'); m.pose(rig, 'upper', {1: (0, 0, 0), 10: (40, 0, 0)}); bpy.context.scene.frame_set(1); bpy.context.view_layer.update()
        want = at_rest(rig, o); before = state(); path = out('body.fbx'); r = m.export_fbx(path, rig)
        expect(not flagged(r['notes'], 'another normal') and not flagged(r['notes'], 'shades wrong') and not flagged(r['notes'], 'compared'), f'a sound file is spoken of: {r["notes"]}')
        expect(state() == before, f'the scene is not as it was: {before} and {state()}')
        judge(f'skinned {what}', path, want)


@case('fault: a file written with the exporter\'s own triangles is named, with the corners, the angle and the place; a quad file is told apart')
def _():
    o = bumpy('prop'); by_hand(o); o.name = 'painted'; path = out('lost.fbx'); o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, use_triangles=True, mesh_smooth_type='FACE')
    notes = rc.normals_apart(path, [o])
    bad = [n for n in notes if 'another normal' in n]; expect(len(bad) == 1 and bad[0].severity == 'must fix' and 'painted' in bad[0] and 'degrees' in bad[0] and 'worst at' in bad[0], f'{notes}')
    expect(flagged(notes, 'shades wrong'), f'the other diagonals are not named: {notes}')
    metric('a ball painted by hand, exporter triangles: largest error the check finds (degrees)', float(str(bad[0]).split('up to ')[1].split()[0]))
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, use_triangles=False, mesh_smooth_type='FACE')
    expect(not flagged(rc.normals_apart(path, [o]), 'another normal'), f'quads as they are keep their normals: {rc.normals_apart(path, [o])}')
    by_hand(o); o.data.normals_split_custom_set([(0, -1, 0)] * len(o.data.loops))
    expect(flagged(rc.normals_apart(path, [o]), 'another normal'), 'a file of before the normals were changed passes')


# ------------------------------------------------------------------ the character as before
def contents(path):
    """What an engine takes from the file besides the faces: points, weights, keys, takes."""
    reset(); bpy.ops.import_scene.fbx(filepath=path); got = {}
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        if o.type != 'MESH': continue
        names = [g.name for g in o.vertex_groups]; keys = o.data.shape_keys
        got[o.name] = (o.data.name, [tuple(round(c, 5) for c in v.co) for v in o.data.vertices], [sorted((names[g.group], round(g.weight, 4)) for g in v.groups) for v in o.data.vertices],
                       {k.name: [tuple(round(c, 5) for c in p.co) for p in k.data] for k in keys.key_blocks} if keys else {})
    takes = {}
    for a in bpy.data.actions:
        takes[a.name] = (tuple(a.frame_range), sorted((c.data_path, c.array_index, tuple(round(k.co.y, 4) for k in c.keyframe_points)) for c in m.curves(a)))
    return got, takes


def character():
    o, rig = skinned(by_hand)
    for name, angle in (('idle', 20), ('wave', 60)):
        m.clip(rig, name); m.pose(rig, 'upper', {1: (0, 0, 0), 10: (angle, 0, 0), 20: (0, 0, 0)})
    keys = o.data.shape_keys
    for f, v in ((1, 0), (10, 1), (20, 0)): keys.key_blocks['puff'].value = v; keys.key_blocks['puff'].keyframe_insert('value', frame=f)
    bpy.context.scene.frame_set(1); return o, rig


def old_way(path, rig, o, modifiers):
    for x in bpy.context.view_layer.objects: x.select_set(x in (o, rig))
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'ARMATURE', 'MESH'}, apply_scale_options='FBX_SCALE_UNITS', use_triangles=True, mesh_smooth_type='FACE',
                             use_mesh_modifiers=modifiers, add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False)


@case('a skinned character with shape keys and several actions: the same points, weights, keys and takes as the exporter wrote before')
def _():
    o, rig = character(); old = out('old.fbx'); new = out('new.fbx'); old_way(old, rig, o, False); m.export_fbx(new, rig)
    a, b = contents(old), contents(new)
    expect(len(b[1]) >= 2 and len(b[0]['body'][3]) == 3, f'takes {sorted(b[1])}, keys {sorted(b[0]["body"][3])}')
    expect(b[0]['body'][0] == 'body', f'the mesh is not under its own name: {b[0]["body"][0]}')      # the old export named its own cut copy body.001
    for i, what in enumerate(('points', 'weights', 'shape keys'), 1): expect(a[0]['body'][i] == b[0]['body'][i], f'{what} differ')
    expect(sorted(a[1]) == sorted(b[1]) and all(a[1][k][0] == b[1][k][0] for k in a[1]), f'takes differ: {sorted(a[1])} and {sorted(b[1])}')
    bones = [k for k in a[1] if not k.startswith('Key|')]; expect(len(bones) == 2 and all(a[1][k] == b[1][k] for k in bones), 'the movement of the bones differs')
    for k in set(a[1]) - set(bones):                  # with its own triangles the exporter wrote the clips of the shape keys flat
        puff = next(values for path, _, values in b[1][k][1] if 'puff' in path); expect(max(puff) > .99 and min(puff) < .01, f'the shape key does not move in {k}: {puff}')


@case('modifiers are applied as before (outline, mirror), objects that share a mesh go on sharing one, and a failed export leaves the scene as it was')
def _():
    o = bumpy('prop'); o.data.materials.append(bpy.data.materials.new('skin')); toon.ink(o, .01); second = bpy.data.objects.new('second', o.data); third = bpy.data.objects.new('third', o.data)
    for x in (second, third): bpy.context.scene.collection.objects.link(x); x.location.x = 1 if x is second else 2
    plain = bumpy('plain', seed=2); copies = [bpy.data.objects.new(f'copy{i}', plain.data) for i in range(2)]
    for x in copies: bpy.context.scene.collection.objects.link(x)
    bpy.context.view_layer.update(); before = state(); path = out('shared.fbx'); r = m.export_fbx(path, None, [o, second, third, plain, *copies])
    expect(state() == before, f'the scene is not as it was: {before} and {state()}')
    expect(not flagged(r['notes'], 'another normal') and not flagged(r['notes'], 'shades wrong'), f'{r["notes"]}')
    try: m.export_fbx(out('no such folder/x.fbx'), None, [o, second, plain]); expect(False, 'a folder that is not there')
    except (RuntimeError, OSError): pass
    expect(state() == before, f'after a failed export the scene is not as it was: {before} and {state()}')
    reset(); bpy.ops.import_scene.fbx(filepath=path); got = bpy.data.objects
    expect(len(got['plain'].data.vertices) == len(got['copy0'].data.vertices) and got['plain'].data == got['copy0'].data == got['copy1'].data, 'three objects of one mesh came back with more than one')
    expect(len(got['prop'].data.vertices) == 2 * len(got['plain'].data.vertices), f'the outline is written as before: {len(got["prop"].data.vertices)} points')


@case('a figure of 20,000 faces: exported and checked in about the time it took before', slow=True)
def _():
    o, rig = skinned(by_hand, around=200, up=100); m.clip(rig, 'idle'); m.pose(rig, 'upper', {1: (0, 0, 0), 10: (40, 0, 0)}); bpy.context.scene.frame_set(1)
    expect(len(o.data.polygons) == 20000, f'{len(o.data.polygons)} faces')
    t = time.time(); old_way(out('old.fbx'), rig, o, False); before = time.time() - t
    t = time.time(); r = m.export_fbx(out('big.fbx'), rig); after = time.time() - t
    expect(not flagged(r['notes'], 'another normal'), f'{r["notes"]}')
    print(f'    20,000 faces: exporter alone {before:.1f} s, export_fbx with cut and check {after:.1f} s'); metric('20,000 faces: export_fbx (s)', after, unit='s')
    expect(after < 30, f'{after:.0f} s')


main()
