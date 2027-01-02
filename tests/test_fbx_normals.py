"""The normals of an FBX, from motion.export_fbx and from blender-export: what arrives shades as the scene does (set by hand, weighted, sharp
edges, mirrored, on a prop and on a skinned body with shape keys), the triangles are those Blender draws, a skinned character keeps its
points, weights, keys and takes, the scene is left as it was, and rig_check.normals_apart says where a file differs. Each file is read with
Blender's own importer, not with the check that is under test.
"""
SECONDS = 50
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
    def of(o):
        base = (o.name, o.data.name if o.data else None, o.select_get(), o.mode, o.parent_type, [(x.name, x.show_viewport) for x in o.modifiers])
        if o.type != 'MESH': return base
        return base + (o.active_material_index, o.active_shape_key_index, o.show_only_shape_key, [(x.link, x.material.name if x.material else None) for x in o.material_slots])
    return ([of(o) for o in bpy.context.view_layer.objects], sorted((x.name, len(x.polygons), x.users) for x in bpy.data.meshes),
            [(a.name, a.pose_position) for a in bpy.data.armatures], len(bpy.data.shape_keys), len(bpy.data.actions),
            bpy.context.view_layer.objects.active.name if bpy.context.view_layer.objects.active else None)


def file_meshes(path):
    """{object: (corners of each face, world points)} of a file, read with Blender's importer as it stands at rest."""
    reset(); bpy.ops.import_scene.fbx(filepath=path)
    for o in bpy.data.objects:
        if o.type == 'ARMATURE': o.data.pose_position = 'REST'
        o.animation_data_clear()
    bpy.context.view_layer.update()
    return {o.name: ([len(p.vertices) for p in o.data.polygons], np.array([o.matrix_world @ v.co for v in o.data.vertices])) for o in bpy.data.objects if o.type == 'MESH'}


def said(r, *words): return [n for n in r['notes'] if all(w in n for w in words)]


def silent(r, who=''):
    bad = [n for n in r['notes'] if n.check == 'rig_check.normals_apart']; expect(not bad, f'{who}: a sound file is spoken of: {bad}')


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


# ------------------------------------------------------------------ what stands in the file when the scene is in some state
def dressed():
    """A flat body and a shirt in front of it, both on one rig; the shirt follows the body (Shrinkwrap). The rig is bent."""
    def sheet(name, y):
        me = bpy.data.meshes.new(name); n = 8; V = [(-.3 + .6 * i / n, y, 1.2 * k / n) for k in range(n + 1) for i in range(n + 1)]
        me.from_pydata(V, [], [(k * (n + 1) + i, k * (n + 1) + i + 1, (k + 1) * (n + 1) + i + 1, (k + 1) * (n + 1) + i) for k in range(n) for i in range(n)])
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
    body, shirt = sheet('body', 0), sheet('shirt', -.1); rig = m.rig('rig', BONES)
    for o in (body, shirt):
        o.vertex_groups.new(name='root'); o.vertex_groups.new(name='upper')
        for v in o.data.vertices:
            w = min(1, max(0, (v.co.z - .3) / .4)); o.vertex_groups['upper'].add([v.index], w, 'REPLACE'); o.vertex_groups['root'].add([v.index], 1 - w, 'REPLACE')
        o.parent = rig; o.modifiers.new('rig', 'ARMATURE').object = rig
    wrap = shirt.modifiers.new('follow', 'SHRINKWRAP'); wrap.target = body; wrap.wrap_method = 'NEAREST_SURFACEPOINT'; wrap.wrap_mode = 'ABOVE_SURFACE'; wrap.offset = .02
    m.pose(rig, 'upper', {1: (60, 0, 0)}); bpy.context.scene.frame_set(1); bpy.context.view_layer.update(); return rig, body, shirt


def link_rig(rig):
    """The bones of the rig come from another file, as with a character that is brought in from one."""
    lib = out('rig_lib.blend'); bpy.data.libraries.write(lib, {rig.data})
    with bpy.data.libraries.load(lib, link=True) as (_src, dst): dst.armatures = [rig.data.name]
    rig.data = dst.armatures[0]; bpy.context.view_layer.update()


@case('clothes that follow a posed body are written at rest, by motion.export_fbx and by the export skill')
def _():
    for who, write in (('export_fbx', lambda rig, p: m.export_fbx(p, rig)), ('export.scene', lambda rig, p: export.scene(p, target='unity'))):
        reset(); rig, body, shirt = dressed(); path = out(f'dressed_{who}.fbx'); before = state(); r = write(rig, path); silent(r, who); expect(state() == before, f'{who}: {before} and {state()}')
        faces, P = file_meshes(path)['shirt']
        expect(set(faces) == {3}, f'{who}: faces of {set(faces)} corners'); near(float(np.ptp(P[:, 2])), 1.2, .002, f'{who}: height of the shirt at rest'); near(float(np.ptp(P[:, 1])), 0, .002, f'{who}: the shirt is flat at rest')


@case('clothes on a rig whose bones are linked from another file, and on the second of two rigs, are written at rest')
def _():
    for what in ('linked bones', 'second rig'):
        reset()
        if what == 'second rig': m.rig('first', BONES)
        rig, body, shirt = dressed()
        if what == 'linked bones': link_rig(rig)
        before = state(); path = out('rigs.fbx'); silent(m.export_fbx(path, rig), what); expect(state() == before, f'{what}: {before} and {state()}')
        _f, P = file_meshes(path)['shirt']; near(float(np.ptp(P[:, 2])), 1.2, .002, f'{what}: height of the shirt at rest')


def followed():
    """A smoothed body and a shirt that follows its smoothed surface, on one rig."""
    body = bumpy('body', around=16, up=8); body.modifiers.new('smooth', 'SUBSURF').levels = 2
    shirt = bumpy('shirt', around=20, up=6, radius=.35, seed=2); rig = m.rig('rig', BONES)
    for o in (body, shirt):
        o.vertex_groups.new(name='upper').add(range(len(o.data.vertices)), 1, 'REPLACE'); o.parent = rig; o.modifiers.new('rig', 'ARMATURE').object = rig
    wrap = shirt.modifiers.new('follow', 'SHRINKWRAP'); wrap.target = body; wrap.wrap_mode = 'ABOVE_SURFACE'; wrap.offset = .08
    hole = bumpy('hole', seed=3, radius=.3); cut = hole.modifiers.new('cut', 'BOOLEAN'); cut.object = body; bpy.context.view_layer.update(); return rig, body, shirt, hole


@case('what follows another exported object is worked out before that one is cut: the same file in either order, and a boolean is no false alarm')
def _():
    sizes = []
    for order in ((0, 1), (1, 0)):
        reset(); rig, body, shirt, _h = followed(); dg = bpy.context.evaluated_depsgraph_get()
        want = np.array([shirt.matrix_world @ v.co for v in shirt.evaluated_get(dg).data.vertices]); path = out('order.fbx')
        silent(m.export_fbx(path, rig, [(body, shirt)[i] for i in order]), f'order {order}')
        _f, P = file_meshes(path)['shirt']; sizes.append(float(np.abs(P - want).max())); expect(sizes[-1] < 1e-4, f'order {order}: the shirt is {sizes[-1]:.3f} off')
    reset(); rig, body, shirt, hole = followed(); r = m.export_fbx(out('hole.fbx'), rig, [body, hole])
    expect(not said(r, 'another shape') and not [n for n in r['notes'] if n.check == 'rig_check.normals_apart' and n.severity == 'must fix'], f'a boolean against the body: {r["notes"]}')


def file_meshes_keeping(path):
    """The corners of each face of a file, read without touching the scene."""
    from io_scene_fbx import parse_fbx
    root, _v = parse_fbx.parse(path); got = []
    for e in (e for x in root.elems if x.id == b'Objects' for e in x.elems if e.id == b'Geometry'):
        at = next((c.props[0] for c in e.elems if c.id == b'PolygonVertexIndex'), []); n = 0      # a shape key has no faces
        for i in at:
            n += 1
            if i < 0: got.append(n); n = 0
    return got


@case('paint and pose modes, the selection and the active object are given back, and the files hold triangles')
def _():
    o, rig = skinned(); vl = bpy.context.view_layer; spare = bumpy('spare', seed=9); vl.update()
    def enter(x, mode): vl.objects.active = x; bpy.ops.object.mode_set(mode=mode)
    for mode in ('SCULPT', 'WEIGHT_PAINT', 'VERTEX_PAINT'):
        for x in vl.objects: x.select_set(x == rig)
        enter(rig, 'POSE'); o.select_set(True); enter(o, mode); before = state(); path = out('paint.fbx'); silent(m.export_fbx(path, rig), mode)
        expect(state() == before and rig.mode == 'POSE' and o.mode == mode, f'{mode}: {before} and {state()}')
        expect(set(file_meshes_keeping(path)) == {3}, f'{mode}: the file holds faces of {set(file_meshes_keeping(path))} corners')
        enter(o, 'OBJECT'); enter(rig, 'OBJECT')
    for x in vl.objects: x.select_set(x == o)
    enter(o, 'EDIT'); spare.select_set(True); vl.objects.active = spare; before = state()
    with rc.out_of_edit([o]): pass
    expect(state() == before, f'after out_of_edit: {before} and {state()}')


@case('export.prop writes a prop that is being edited as it stands on the screen')
def _():
    o = bumpy('prop'); bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
    b = bmesh.from_edit_mesh(o.data); top = max(b.verts, key=lambda v: v.co.z); top.co.z += .5; z = top.co.z; bmesh.update_edit_mesh(o.data); path = out('live.fbx'); export.prop(o, path, target='unity')
    expect(o.mode == 'EDIT', 'edit mode is not given back'); _f, P = file_meshes(path)['prop']; near(float(P[:, 2].max()), z, .002, 'the point that was moved in edit mode')


@case('a mesh bent by its parent alone, or by a parent and a modifier, is written in the pose without its rig and keeps its own numbers; a skinned mesh with keys is written at rest and that is said')
def _():
    for wall in (False, True):
        reset(); rig, body, shirt = dressed(); body.modifiers.clear(); body.parent_type = 'ARMATURE'
        body.rotation_euler = (0, 0, 7.5); body.scale = (-1, 1, 1)
        if wall: body.modifiers.new('wall', 'SOLIDIFY').thickness = .02
        bpy.context.view_layer.update(); numbers = lambda: (body.parent_type, tuple(body.location), tuple(body.rotation_euler), tuple(body.scale), [tuple(r) for r in body.matrix_parent_inverse])
        before = numbers(); dg = bpy.context.evaluated_depsgraph_get(); height = float(np.ptp([(body.matrix_world @ v.co).z for v in body.evaluated_get(dg).data.vertices])); path = out('parent.fbx')
        m.export_fbx(path, None, [body]); expect(numbers() == before, f'wall {wall}: {before} and {numbers()}')
        _f, P = file_meshes(path)['body']; near(float(np.ptp(P[:, 2])), height, .005, f'wall {wall}: the file holds the pose')
    reset(); o, rig = skinned(); m.pose(rig, 'upper', {1: (40, 0, 0)}); bpy.context.scene.frame_set(1); bpy.context.view_layer.update()
    r = m.export_fbx(out('keyed_prop.fbx'), None, [o]); expect(said(r, 'written at rest'), f'{r["notes"]}')


@case('the user\'s own muted driver stays muted; a failed put back is not swallowed; an object that keeps its mesh is an error')
def _():
    import contextlib
    o = bumpy('wall'); wall = o.modifiers.new('wall', 'SOLIDIFY'); wall.thickness = .02; curve = wall.driver_add('show_viewport'); curve.driver.expression = '1'; curve.mute = True; wall.show_viewport = False
    bpy.context.view_layer.update(); m.export_fbx(out('muted.fbx'), None, [o]); expect(o.animation_data.drivers[0].mute, 'the mute the user set is gone')
    real, outer = rc._show_modifiers, rc.out_of_edit
    def broken(x, names, on):
        if on and x.name == 'one' and len(x.data.polygons) and 'wall' in names: raise KeyError('broken')
        real(x, names, on)
    reset(); o = bumpy('one'); o.modifiers.new('wall', 'SOLIDIFY'); bpy.context.view_layer.update()
    try:
        rc._show_modifiers = broken
        try:
            with rc.cut_for_fbx([o], posed=True): pass
            expect(False, 'an error while the scene is put back is swallowed')
        except KeyError: pass
    finally: rc._show_modifiers = real
    reset(); o = bumpy('one'); bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode='EDIT')
    try:
        rc.out_of_edit = lambda objects: contextlib.nullcontext()
        try:
            with rc.cut_for_fbx([o]): pass
            expect(False, 'an edited object keeps its quads without an error')
        except RuntimeError as e: expect('did not take' in str(e), str(e))
    finally: rc.out_of_edit = outer


@case('an object that is edited, or linked from another file, is written as triangles like any other')
def _():
    o, rig = skinned(); other = bumpy('other', seed=3); bpy.context.view_layer.update()
    for x in bpy.context.view_layer.objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode='EDIT'); before = state(); path = out('edited.fbx'); r = m.export_fbx(path, rig)
    silent(r); expect(o.mode == 'EDIT' and state() == before, f'edit mode and the rest of the scene: {before} and {state()}')
    export.prop(other, out('edited_other.fbx'), target='unity'); expect(o.mode == 'EDIT', 'the export skill did not give the edit mode back')
    expect(set(file_meshes(path)['body'][0]) == {3}, f'an edited body is written as {set(file_meshes(path)["body"][0])}-cornered faces')
    reset(); a = bumpy('a'); b_ = bumpy('b', seed=4)
    for x in (a, b_): x.select_set(True)
    bpy.context.view_layer.objects.active = a; bpy.ops.object.mode_set(mode='EDIT'); before = state(); path = out('two_edited.fbx'); m.export_fbx(path, None, [a, b_])
    expect(a.mode == b_.mode == 'EDIT' and state() == before, f'{before} and {state()}')
    expect(all(set(f) == {3} for f, _ in file_meshes(path).values()), 'an edited prop is written with quads')
    reset(); a = bumpy('a'); b_ = bumpy('b', seed=4)
    for x in (a, b_): x.select_set(True)
    bpy.context.view_layer.objects.active = a; bpy.ops.object.mode_set(mode='EDIT'); m.export_fbx(out('one_of_two.fbx'), None, [a])
    expect(a.mode == b_.mode == 'EDIT', f'the other mesh of the two that are edited is left in {b_.mode} mode')
    reset(); x = bumpy('asset'); lib = out('lib.blend'); bpy.data.libraries.write(lib, {x}); reset()
    with bpy.data.libraries.load(lib, link=True) as (_src, dst): dst.objects = ['asset']
    linked = dst.objects[0]; bpy.context.scene.collection.objects.link(linked); bpy.context.view_layer.update(); before = state(); path = out('linked.fbx'); r = m.export_fbx(path, None, [linked])
    silent(r); expect(state() == before and linked.data.library and linked.data.name == 'asset', f'{before} and {state()}')
    expect([set(f) for f, _ in file_meshes(path).values()] == [{3}], 'a linked object is written with quads')


@case('a modifier shown by a driver or a key is applied once')
def _():
    o = bumpy('wall'); wall = o.modifiers.new('wall', 'SOLIDIFY'); wall.thickness = .02
    d = wall.driver_add('show_viewport').driver; d.expression = '1'; lid = bumpy('keyed', seed=5); thick = lid.modifiers.new('wall', 'SOLIDIFY'); thick.thickness = .02
    thick.keyframe_insert('show_viewport', frame=1); bpy.context.scene.frame_set(1); n = len(o.data.vertices); before = state(); path = out('driven.fbx'); r = m.export_fbx(path, None, [o, lid])
    silent(r); expect(state() == before and not o.animation_data.drivers[0].mute, f'{before} and {state()}')
    got = file_meshes(path)
    for name in ('wall', 'keyed'): expect(len(got[name][1]) == 2 * n, f'{name}: {len(got[name][1])} points in the file, {2 * n} in the scene')


@case('the scene is given back as it was: the active material, the active shape key and the shown one, object-linked materials')
def _():
    o = bumpy('prop'); mats = [bpy.data.materials.new(n) for n in ('one', 'two', 'three')]
    for x in mats: o.data.materials.append(x)
    slot = o.material_slots[1]; slot.link = 'OBJECT'; slot.material = bpy.data.materials.new('own'); o.active_material_index = 2
    tree = bpy.data.node_groups.new('new mesh', 'GeometryNodeTree'); tree.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); tree.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    grid = tree.nodes.new('GeometryNodeMeshGrid'); end = tree.nodes.new('NodeGroupOutput'); tree.links.new(grid.outputs['Mesh'], end.inputs['Geometry']); o.modifiers.new('grid', 'NODES').node_group = tree
    k = bumpy('keyed', seed=6); k.shape_key_add(name='Basis'); k.shape_key_add(name='puff').value = .5
    for p in k.data.shape_keys.key_blocks['puff'].data: p.co.z += .3 * p.co.z ** 2                 # another shape, not only another size
    k.active_shape_key_index = 1; bpy.context.view_layer.update(); before = state(); size = tuple(k.dimensions); r = m.export_fbx(out('back.fbx'), None, [o, k])
    silent(r); expect(state() == before, f'{before} and {state()}')
    expect(max(abs(a - b) for a, b in zip(size, k.dimensions)) < 1e-5, f'the keyed object reads as its basis shape afterwards: {size} and {tuple(k.dimensions)}')


@case('modifiers are decided for each object: a hat without keys keeps its wall beside a face that has shape keys')
def _():
    o, rig = skinned(); hat = bumpy('hat', seed=7); hat.modifiers.new('wall', 'SOLIDIFY').thickness = .02; hat.parent = rig; hat.modifiers.new('rig', 'ARMATURE').object = rig
    hat.vertex_groups.new(name='upper').add(range(len(hat.data.vertices)), 1, 'REPLACE'); n = len(hat.data.vertices); bpy.context.view_layer.update(); path = out('hat.fbx'); r = m.export_fbx(path, rig); silent(r)
    expect(len(file_meshes(path)['hat'][1]) == 2 * n, f'the hat has {len(file_meshes(path)["hat"][1])} points, {2 * n} with its wall')


@case('a prop that a rig bends, written without its rig, holds the pose, and the check knows it')
def _():
    rig, body, shirt = dressed(); path = out('posed.fbx'); before = state(); r = m.export_fbx(path, None, [body]); silent(r); expect(state() == before, f'{before} and {state()}')
    expect(float(np.ptp(file_meshes(path)['body'][1][:, 2])) < 1.0, 'the file does not hold the pose')


# ------------------------------------------------------------------ what the check says
def plain(o, path, **how):
    for x in bpy.context.view_layer.objects: x.select_set(x == o)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, use_triangles=False, mesh_smooth_type='FACE', **how)


@case('fault: the check finds a turn of 6 degrees and passes one of 3, and names the worst place')
def _():
    o = bumpy('prop'); path = out('turn.fbx'); by_hand(o); o.data.calc_loop_triangles(); m.export_fbx(path, None, [o])
    base = [n.vector.copy() for n in o.data.corner_normals]
    def turned(degrees, corner=0):
        N = list(base); v = o.data.loops[corner].vertex_index
        for i, l in enumerate(o.data.loops):
            if l.vertex_index == v: N[i] = Matrix.Rotation(math.radians(degrees), 3, N[i].orthogonal()) @ N[i]
        o.data.normals_split_custom_set(N); return rc.normals_apart(path, [o]), o.matrix_world @ o.data.vertices[v].co
    notes, _p = turned(3); expect(not notes, f'3 degrees: {notes}')
    notes, p = turned(6, 40); expect(flagged(notes, 'another normal') and notes[0].severity == 'must fix', f'6 degrees: {notes}')
    expect(f'worst at {p.x:.3g}, {p.y:.3g}, {p.z:.3g}' in notes[0], f'the worst place is {tuple(p)}: {notes}')
    notes = rc.normals_apart(path, [o], ours=True); expect([n.severity for n in notes] == ['should fix'], f'a few corners of our own export: {notes}'); expect(str(notes[0]).count(notes[0].fix) == 1, f'the advice is said twice: {notes}')
    o = bumpy('folded'); o.data.vertices[30].co = o.data.vertices[31].co; bpy.context.view_layer.update(); o.data.calc_loop_triangles(); m.export_fbx(path, None, [o]); base = [n.vector.copy() for n in o.data.corner_normals]
    v = 31; N = [Matrix.Rotation(math.radians(30), 3, n.orthogonal()) @ n if n.length and l.vertex_index == v else n for n, l in zip(base, o.data.loops)]; o.data.normals_split_custom_set(N)
    notes = rc.normals_apart(path, [o]); expect(notes and 'Merge by Distance' in notes[0].fix, f'collapsed faces are not named: {[(str(n), n.fix) for n in notes]}')


@case('fault: holes, faces turned over, another shape and a missing mesh are each named')
def _():
    o = bumpy('prop'); path = out('wrong.fbx'); m.export_fbx(path, None, [o]); keep = o.data.copy()
    def against(change):
        o.data = keep.copy(); b = bmesh.new(); b.from_mesh(o.data); change(b); b.to_mesh(o.data); b.free(); return rc.normals_apart(path, [o])
    def more(b): b.faces.new([b.verts.ensure_lookup_table() or b.verts[i] for i in (0, 50, 120)])
    notes = against(more); expect(said(dict(notes=notes), 'not in the file', 'holes'), f'a face the file does not have: {notes}')
    notes = against(lambda b: bmesh.ops.reverse_faces(b, faces=b.faces[:])); expect(said(dict(notes=notes), 'turned over'), f'faces turned over: {notes}')
    notes = against(lambda b: [setattr(v, 'co', v.co * 1.3 + Vector((0, 0, v.co.z ** 2))) for v in b.verts]); expect(said(dict(notes=notes), 'another shape') and notes[0].severity == 'must fix', f'other points: {notes}')
    def mirror(b):
        for v in b.verts: v.co.x = -v.co.x
        bmesh.ops.reverse_faces(b, faces=b.faces[:])
    def taller(b):
        for v in b.verts: v.co.z *= 1.01
    for what, change in (('mirrored', mirror), ('1 percent taller', taller)): notes = against(change); expect(said(dict(notes=notes), 'another shape'), f'{what}: {notes}')
    o.data = keep.copy()
    empty = bumpy('empty', seed=2); tree = bpy.data.node_groups.new('nothing', 'GeometryNodeTree'); tree.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    end = tree.nodes.new('NodeGroupOutput'); empty.modifiers.new('nothing', 'NODES').node_group = tree; bpy.context.view_layer.update(); o.name = 'prop'
    m.export_fbx(out('two.fbx'), None, [o, bumpy('empty_too', seed=2)]); bpy.data.objects['empty_too'].name = 'spent'; empty.name = 'empty_too'
    o.data.normals_split_custom_set([(0, -1, 0)] * len(o.data.loops)); notes = rc.normals_apart(out('two.fbx'), [empty, o])
    expect(flagged(notes, 'prop', 'another normal') and not flagged(notes, 'empty_too'), f'an object that is nothing: {notes}')
    real = rc._shown
    def failing(x, *a):
        if x is empty: raise KeyError('broken')
        return real(x, *a)
    try:
        rc._shown = failing; notes = rc.normals_apart(out('two.fbx'), [empty, o])
    finally: rc._shown = real
    expect(flagged(notes, 'empty_too', 'could not be compared') and flagged(notes, 'prop', 'another normal'), f'one that fails hides the next: {notes}')
    notes = rc.normals_apart(out('two.fbx'), [o], ours=True); expect([n.severity for n in notes] == ['must fix'], f'many corners of our own export: {notes}')
    o.data = keep; quads = out('quads.fbx'); plain(o, quads); o.data = keep.copy(); b = bmesh.new(); b.from_mesh(o.data); b.verts.ensure_lookup_table(); b.faces.new([b.verts[i] for i in (0, 50, 120)]); b.to_mesh(o.data); b.free()
    notes = rc.normals_apart(quads, [o]); expect(said(dict(notes=notes), 'holes'), f'a hole in a file of quads: {notes}')
    o.data = keep; gone = bumpy('gone'); notes = rc.normals_apart(path, [gone]); expect(flagged(notes, 'gone', 'not in the file'), f'a mesh that is not there: {notes}')
    open(out('text.fbx'), 'w').write('; FBX 7.4.0 project file\n'); notes = rc.normals_apart(out('text.fbx'), [o]); expect(flagged(notes, 'binary FBX'), f'a text file: {notes}')
    weld = o.modifiers.new('weld', 'WELD'); weld.merge_threshold = .001; silent(dict(notes=rc.normals_apart(path, [o])))


@case('fault: both exports run the check, and a keyed mesh is told which modifier it loses')
def _():
    real = rc.normals_apart; asked = []; how = []
    o, rig = skinned(sharp); o.modifiers.new('weighted', 'WEIGHTED_NORMAL').weight = 100; bpy.context.view_layer.update(); r = m.export_fbx(out('keyed.fbx'), rig)
    bad = said(r, 'another normal'); expect(len(bad) == 1 and bad[0].severity == 'must fix' and 'before you add the shape keys' in str(bad[0].fix), f'{r["notes"]} {[n.fix for n in bad]}')
    try:
        rc.normals_apart = lambda *a, **k: asked.append(a[0]) or how.append(k) or []
        o = bumpy('prop', seed=8); export.prop(o, out('asked.fbx'), target='unity'); m.export_fbx(out('asked_too.fbx'), None, [o])
    finally: rc.normals_apart = real
    expect(len(asked) == 2 and all(k.get('ours') for k in how), f'the check was asked {len(asked)} times, with {how}')


@case('a gently bent sheet of quads shades in the file as it does in the scene')
def _():
    o = bumpy('prop'); r_ = random.Random(3)
    for v in o.data.vertices:
        d = .25 * (1 + r_.uniform(-.06, .06)) / (v.co.xy.length or 1); v.co.xy *= d
    bpy.context.view_layer.update(); want = corners([o]); path = out('gentle.fbx'); silent(m.export_fbx(path, None, [o])); judge('gently bent quads', path, want)


@case('an object hidden from the render is cut like the others, and the file has smoothing groups and tangents')
def _():
    o = bumpy('prop'); o.hide_render = True; o.data.uv_layers.new(); sharp(o); path = out('hidden.fbx'); m.export_fbx(path, None, [o])
    from io_scene_fbx import parse_fbx
    root, _v = parse_fbx.parse(path); g = next(e for x in root.elems if x.id == b'Objects' for e in x.elems if e.id == b'Geometry')
    have = {c.id for c in g.elems}
    for layer in (b'LayerElementSmoothing', b'LayerElementTangent'): expect(layer in have, f'{layer.decode()} is not in the file')
    expect(set(file_meshes(path)['prop'][0]) == {3}, 'a mesh hidden from the render is written with quads')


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


@case('a figure of 190,000 faces with shape keys: how long export_fbx takes beside the exporter with its own triangles', slow=True)
def _():
    o, rig = skinned(by_hand, around=620, up=310); m.clip(rig, 'idle'); m.pose(rig, 'upper', {1: (0, 0, 0), 10: (40, 0, 0)}); bpy.context.scene.frame_set(1)
    t = time.time(); old_way(out('old.fbx'), rig, o, False); before = time.time() - t
    t = time.time(); r = m.export_fbx(out('big.fbx'), rig); after = time.time() - t
    silent(r)
    print(f'    {len(o.data.polygons):,} faces: exporter alone {before:.1f} s, export_fbx with cut and check {after:.1f} s')
    metric('190,000 faces: export_fbx beside the exporter alone (times)', after / before, unit='x'); expect(after < 40 and after < 8 * before, f'{after:.1f} s against {before:.1f} s')


main()
