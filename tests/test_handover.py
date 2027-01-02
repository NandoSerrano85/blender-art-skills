"""What a game needs beside the mesh and the clips (issue 55): sockets, clip events and custom properties, through the export of a character
and of a prop or a scene, read back from the file and, for where a socket stands, in Godot 4.

    python tests/run.py handover"""
SECONDS = 40
import json, math, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import case, expect, near, main, use, out, reset, godot, gltf_json

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector
use('blender-export', 'blender-character-animation')
import motion as m, gamedata, rig_check, export

HERE = os.path.dirname(os.path.abspath(__file__))


def character(scale=1.0, move=(0, 0, 0), turn=0.0, helper=True):
    """A trunk and two arms named as mirrored sides, a helper bone, a box on the trunk and a walk of 24 frames that starts on frame 11."""
    bones = {'root': ((0, 0, 0), (0, 0, .5), None), 'hand.R': ((0, 0, .5), (-.5, 0, .5), 'root'), 'hand.L': ((0, 0, .5), (.5, 0, .5), 'root')}
    if helper: bones['steer'] = ((0, 0, 0), (0, .2, 0), 'root')
    rig = m.rig('hero', bones, helpers=['steer'] if helper else [])
    bpy.ops.mesh.primitive_cube_add(size=.3, location=(0, 0, .3)); box = bpy.context.object; box.name = 'body'; m.bind(box, rig, 'root')
    rig.location, rig.scale, rig.rotation_euler.z = move, (scale,) * 3, turn
    walk = m.clip(rig, 'walk')
    for name, degrees in (('hand.R', 60), ('hand.L', -35), ('root', 20)): m.pose(rig, name, {11: (0, 0, 0), 23: (0, degrees, degrees), 35: (0, 0, 0)})
    bpy.context.view_layer.update()
    return rig, box, walk


def sockets(rig):
    """A mirrored pair in the hands, off the bone and turned."""
    return [m.socket(rig, f'hand.{s}', f'socket_hand.{s}', at=(x, .05, .6), turn=(90, 20 * sign, 0)) for s, x, sign in (('R', -.4, -1), ('L', .4, 1))]


def findings(r, severity='must fix'): return [n for n in r['notes'] if n.severity == severity]


def says(r, *words, severity='must fix'):
    return any(all(w in n for w in words) for n in findings(r, severity))


def rest_in_file(path, name):
    """Where a node stands in a .glb with the skeleton at rest, as the file's own matrix (glTF: Y up)."""
    doc = gltf_json(path); nodes = doc['nodes']; parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
    def local(n):
        q = n.get('rotation', (0, 0, 0, 1))
        return Matrix.LocRotScale(Vector(n.get('translation', (0, 0, 0))), Quaternion((q[3], q[0], q[1], q[2])), Vector(n.get('scale', (1, 1, 1))))
    i = next(i for i, n in enumerate(nodes) if n.get('name') == name); M = local(nodes[i])
    while i in parent: i = parent[i]; M = local(nodes[i]) @ M
    return M


UP = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))      # Blender's axes to glTF's


def apart(a, b):
    """(metres between two places, degrees between two turns)."""
    return (a.translation - b.translation).length, math.degrees(a.to_quaternion().rotation_difference(b.to_quaternion()).angle)


@case('sockets, events and chosen properties arrive in a .glb, and the report of the file lists them')
def _():
    reset(); rig, box, walk = character(); R, L = sockets(rig)
    m.event(walk, 'step', 17); m.event(walk, 'step', 29); m.event('walk', 'draw', 11)
    box['material_kind'] = 'wood'; box['secret'] = 7; R['kind'] = 'sword'; rig['team'] = [1, 2]
    path = out('hero.glb'); r = m.export_gltf(path, rig, props=('material_kind', 'kind', 'team'))
    expect(r['sockets'] == {'socket_hand.R': 'hand.R', 'socket_hand.L': 'hand.L'}, f'each socket hangs on its bone: {r["sockets"]}')
    expect(r['properties'] == {'body': {'material_kind': 'wood'}, 'socket_hand.R': {'kind': 'sword'}, 'hero': {'team': [1, 2]}}, f'the named properties and no others: {r["properties"]}')
    expect(r['events'] == {'walk': [('draw', 0.0), ('step', .25), ('step', .75)]}, f'seconds from the clip\'s start, frame 11 at 24 a second: {r["events"]}')
    d = json.load(open(r['events_file'])); expect(os.path.basename(r['events_file']) == 'hero.events.json' and d['clips']['walk']['length'] == 1.0, f'the file beside: {d}')
    expect(not findings(r) and says(r, 'secret', 'not in the file', severity='note'), f'nothing must be fixed, and the property left behind is named: {r["notes"]}')
    again = rig_check.gltf_report(path); expect(again['sockets'] == r['sockets'] and again['events'] == r['events'] and again['properties'] == r['properties'], 'the report of the file alone says the same')
    expect(m.export_gltf(path, rig, check=False) == path and 'extras' not in json.dumps(gltf_json(path)), 'without props= no property is written')


@case('the same in an .fbx: sockets as nodes under their bones, events by take, chosen properties only')
def _():
    reset(); rig, box, walk = character(); R, L = sockets(rig); m.event(walk, 'step', 17)
    box['material_kind'] = 'wood'; box['secret'] = 7; R['kind'] = 'sword'; path = out('hero.fbx')
    r = m.export_fbx(path, rig, props=('material_kind', 'kind'))
    expect(r['sockets'] == {'socket_hand.R': 'hand.R', 'socket_hand.L': 'hand.L'}, f'sockets: {r["sockets"]}')
    expect(r['properties'] == {'body': {'material_kind': 'wood'}, 'socket_hand.R': {'kind': 'sword'}}, f'chosen properties: {r["properties"]}')
    expect(r['events'] == {'hero|walk': [('step', .25)]} and r['lengths'] == {'hero|walk': 1.0}, f'events under the take\'s name: {r["events"]}, {r["lengths"]}')
    expect(r['events_file'].endswith('hero.fbx.events.json') and not findings(r), f'{r["events_file"]}: {r["notes"]}')
    expect(box['secret'] == 7 and box['material_kind'] == 'wood', 'the scene keeps its properties')
    from io_scene_fbx import export_fbx_bin
    expect(export_fbx_bin.fbx_data_element_custom_properties.__module__ == export_fbx_bin.__name__, 'Blender\'s exporter is as it was')
    m.export_fbx(path, rig)
    expect(rig_check.fbx_report(path)['properties'] == {}, 'without props= none are written, as before')


@case('an .fbx of a rig with sockets keeps a key on every frame: thinned keys moved a socket 1.1 mm in an engine')
def _():
    reset(); rig, box, walk = character(); sockets(rig); path = out('keys.fbx'); m.export_fbx(path, rig)
    reset(); bpy.ops.import_scene.fbx(filepath=path)
    counts = [len(f.keyframe_points) for a in bpy.data.actions for layer in a.layers for strip in layer.strips for bag in strip.channelbags for f in bag.fcurves]
    expect(counts and set(counts) == {25}, f'the walk is 25 frames, and a curve has {min(counts, default=0)} keys')


@case('events keep their times at another frame rate, in a frame range set by hand, in a clip made into a loop and on a renamed clip')
def _():
    reset(); rig, box, walk = character(); sc = bpy.context.scene; sc.render.fps, sc.render.fps_base = 30, 1.001
    m.event(walk, 'step', 23); walk.use_frame_range = True; walk.frame_start, walk.frame_end = 17, 29
    r = m.export_gltf(out('range.glb'), rig); rate = 30 / 1.001
    near(r['events']['walk'][0][1], 6 / rate, 1e-5, 'six frames after the start of the range, at 29.97 a second'); near(r['animations']['walk'], 12 / rate, 1e-3, 'the clip in the file')
    walk.use_frame_range = False; walk.name = 'walk_loop'; m.cycle(rig); sc.render.fps, sc.render.fps_base = 60, 1
    r = m.export_gltf(out('range.glb'), rig); near(r['events']['walk_loop'][0][1], 12 / 60, 1e-5, 'twelve frames after the first key at 60 a second'); expect(not findings(r), f'{r["notes"]}')
    second = m.clip(rig, 'draw'); m.pose(rig, 'hand.R', {-6: (0, 0, 0), 6: (0, 90, 0)}); m.event(second, 'draw', 0)
    r = m.export_gltf(out('range.glb'), rig)
    expect(set(r['events']) == {'walk_loop', 'draw'} and r['events']['draw'] == [('draw', .1)], f'each clip counts from its own start, also a negative one, and a clip put away keeps its events: {r["events"]}')


@case('an event outside its clip is reported and not written')
def _():
    reset(); rig, box, walk = character(); m.event(walk, 'early', 10); m.event(walk, 'late', 36); m.event(walk, 'last', 35)
    r = m.export_gltf(out('out.glb'), rig)
    expect(says(r, 'outside its clip', 'early on frame 10', 'late on frame 36'), f'both are named: {findings(r)}')
    expect(r['events'] == {'walk': [('last', 1.0)]}, f'the last frame of a clip is inside it: {r["events"]}')
    r = m.export_fbx(out('out.fbx'), rig); expect(says(r, 'outside its clip', 'late on frame 36') and r['events'] == {'hero|walk': [('last', 1.0)]}, f'{r["notes"]}')
    # a file beside that does not fit the clips of the export: the read-back says so
    path = out('out.glb'); d = json.load(open(gamedata.beside(path))); d['clips']['walk']['events'][0]['time'] = 4.0; d['clips']['run'] = {'length': 1, 'events': []}
    json.dump(d, open(gamedata.beside(path), 'w'))
    r = rig_check.gltf_report(path); expect(says(r, 'outside the clip walk') and says(r, 'clip run, which is not in the file'), f'{findings(r)}')


@case('a property asked for under a wrong name is reported, and one that holds no plain value')
def _():
    reset(); rig, box, walk = character(); box['owner'] = rig
    r = m.export_gltf(out('wrong.glb'), rig, props=('material_knd', 'owner'))
    expect(says(r, "'material_knd'", 'neither') and says(r, 'owner of body', 'not in the file'), f'{findings(r)}')


@case('a socket on a helper bone is reported, and the bone stays out of the file')
def _():
    reset(); rig, box, walk = character(); sockets(rig); m.socket(rig, 'steer', 'socket_belt')
    for r in (m.export_gltf(out('helper.glb'), rig), m.export_fbx(out('helper.fbx'), rig)):
        expect(says(r, 'socket_belt', 'steer', 'helper bone'), f'{findings(r)}')
        expect('socket_belt' not in r['sockets'] and set(r['sockets']) == {'socket_hand.R', 'socket_hand.L'}, f'the other sockets are written and this one is not: {r["sockets"]}')


@case('a socket in the scene and not in the file is reported')
def _():
    reset(); rig, box, walk = character(); R, L = sockets(rig); path = out('lost.glb'); m.export_gltf(path, rig)
    held = gamedata.Carried(rig, [box]); r = rig_check.gltf_report(path); r['sockets'].pop('socket_hand.L'); r['sockets']['socket_hand.R'] = 'root'
    found = held.check(r, {})
    expect(any('socket_hand.L is in the scene and not in the file' in n and n.severity == 'must fix' for n in found), f'{found}')
    expect(any('socket_hand.R sits on hand.R in Blender and under root' in n for n in found), f'a socket that hangs elsewhere is named: {found}')
    # through the export itself: a socket that cannot be shown to the exporter
    alone = bpy.data.collections.new('put aside'); bpy.context.scene.collection.children.link(alone); alone.objects.link(R)
    for c in [c for c in R.users_collection if c != alone]: c.objects.unlink(R)
    bpy.context.view_layer.layer_collection.children['put aside'].exclude = True
    r = m.export_gltf(path, rig); expect(says(r, 'socket_hand.R', 'not in the file'), f'{r["notes"]}')


@case('a hidden socket is written, and what hangs on the rig and stays behind is named')
def _():
    reset(); rig, box, walk = character(); R, L = sockets(rig); R.hide_set(True); L.hide_viewport = True; L.hide_select = True
    loose = bpy.data.objects.new('loose', None); bpy.context.scene.collection.objects.link(loose); loose.parent = rig
    bpy.ops.mesh.primitive_cube_add(size=.1); blade = bpy.context.object; blade.name = 'blade'; blade.parent, blade.parent_type, blade.parent_bone = rig, 'BONE', 'hand.R'
    r = m.export_gltf(out('hidden.glb'), rig)
    expect(set(r['sockets']) == {'socket_hand.R', 'socket_hand.L'}, f'{r["sockets"]}')
    expect(R.hide_get() and L.hide_viewport and L.hide_select, 'and they are hidden again')
    expect(says(r, 'empty loose is not in the file', severity='should fix') and says(r, 'mesh blade', 'not in the file', severity='note'), f'{r["notes"]}')


@case('motion.socket: at a point of the rig at rest, whatever pose, place and scale the rig has; each character keeps its own name')
def _():
    reset(); rig, box, walk = character(scale=.5, move=(2, -1, .25), turn=1.1); bpy.context.scene.frame_set(23)
    s = m.socket(rig, 'hand.R', 'grip', at=(-.4, .05, .6), turn=(90, -20, 0))
    for b in rig.pose.bones: b.matrix_basis = Matrix()
    bpy.context.view_layer.update()
    want = Matrix.LocRotScale(rig.matrix_world @ Vector((-.4, .05, .6)), rig.matrix_world.to_quaternion() @ Euler((math.radians(90), math.radians(-20), 0)).to_quaternion(), (1, 1, 1))
    d, a = apart(s.matrix_world, want); expect(d < 1e-5 and a < .05 and max(abs(x - 1) for x in s.matrix_world.to_scale()) < 1e-5, f'{d} m, {a} degrees, scale {s.matrix_world.to_scale()}')
    again = m.socket(rig, 'hand.R', 'grip'); expect(again == s and (s.matrix_world.translation - rig.matrix_world @ rig.data.bones['hand.R'].head_local).length < 1e-5, 'the same name moves it; without at= it sits at the bone\'s head')
    q = m.socket(rig, 'hand.R', 'grip', turn=Vector((-1, 0, 0)).to_track_quat('Z', 'Y')); near((q.matrix_world.to_3x3() @ Vector((0, 0, 1))).angle(rig.matrix_world.to_3x3() @ Vector((-1, 0, 0))), 0, 1e-4, 'a Quaternion turns it too')
    for bad in (lambda: m.socket(rig, 'paw', 'x'), lambda: m.socket(rig, 'hand.R', 'hand.L'), lambda: m.socket(rig, 'hand.R', 'body'), lambda: m.event(walk, 'x', 2.5), lambda: m.event('none', 'x', 1)):
        try: bad()
        except ValueError: pass
        else: expect(False, 'a wrong call must say so')
    other = m.rig('villain', {'root': ((0, 0, 0), (0, 0, .5), None)}); bpy.ops.mesh.primitive_cube_add(size=.2); cube = bpy.context.object; m.bind(cube, other, 'root')
    second = m.socket(other, 'root', 'grip'); expect(second != s and second.name == 'grip.001', second.name)
    r = m.export_gltf(out('second.glb'), other, meshes=[cube]); expect(r['sockets'] == {'grip': 'root'} and second.name == 'grip.001' and s.name == 'grip', f'in its own file the second is called grip: {r["sockets"]}')


@case('in the file each socket rests where it rests in Blender, on a scaled, turned and moved rig exported from a posed frame')
def _():
    reset(); rig, box, walk = character(scale=.5, move=(2, -1, .25), turn=1.1); pair = sockets(rig)
    bpy.context.scene.frame_set(23); path = out('rest.glb'); m.export_gltf(path, rig)
    for b in rig.pose.bones: b.matrix_basis = Matrix()
    rig.animation_data.action = None; bpy.context.view_layer.update()
    for s in pair:
        got = rest_in_file(path, s.name); want = UP @ s.matrix_world @ UP.inverted()
        d, a = apart(got, want); expect(d < .001 and a < .2, f'{s.name}: {d * 1000:.2f} mm, {a:.2f} degrees')


@case('read back in Godot, a socket stands where it stood in Blender on a posed frame, to the millimetre, from a .glb and from an .fbx', needs='godot', slow=True)
def _():
    reset(); rig, box, walk = character(move=(1, 2, 0), turn=.7); pair = sockets(rig); sc = bpy.context.scene; sc.frame_set(29)
    box['material_kind'] = 'wood'
    files = [out('engine.glb'), out('engine_fbx.fbx')]
    m.export_gltf(files[0], rig, props=('material_kind',)); m.export_fbx(files[1], rig, props=('material_kind',))
    proj = out('godot_project'); shutil.rmtree(proj, ignore_errors=True); os.makedirs(proj)
    with open(os.path.join(proj, 'project.godot'), 'w') as f: f.write('config_version=5\n')
    for f in [*files, os.path.join(HERE, 'socket_godot.gd')]: shutil.copy(f, proj)
    run = lambda *a: subprocess.run([godot(), '--headless', *a], capture_output=True, text=True, timeout=600)
    run('--import', '--path', proj)
    # Godot's import drops keys that it takes to be near enough ("optimizer", on by default): measured here, 12 mm at a socket on the peak
    # of a swing. It is a setting of the project and moves bones and sockets alike, so what the file holds is read with it off
    for f in files:
        with open(os.path.join(proj, os.path.basename(f) + '.import')) as fh: text = fh.read()
        expect('_subresources={}' in text, f'{text}')
        with open(os.path.join(proj, os.path.basename(f) + '.import'), 'w') as fh: fh.write(text.replace('_subresources={}', '_subresources={"nodes": {"PATH:AnimationPlayer": {"optimizer/enabled": false}}}'))
    shutil.rmtree(os.path.join(proj, '.godot', 'imported')); run('--import', '--path', proj)
    sc.frame_set(23); want = {s.name: UP @ s.matrix_world @ UP.inverted() for s in pair}          # frame 23 is half a second into the clip
    for f in files:
        r = subprocess.run([godot(), '--headless', '--path', proj, '--script', 'socket_godot.gd', '--', os.path.basename(f), '0.5'], capture_output=True, text=True, timeout=300)
        line = next((l for l in r.stdout.splitlines() if l.startswith('RESULT ')), None); expect(line, f'Godot gave no answer: {r.stdout[-300:]} {r.stderr[-600:]}')
        got = json.loads(line[7:]); meta = got['meta']
        # Godot 4.6 makes metadata of glTF extras; of the user properties of an FBX it kept nothing here
        if f.endswith('.glb'): expect(any(v.get('material_kind') == 'wood' for v in meta.values()), f'{f}: the property arrives on a node: {meta}')
        for name, w in want.items():
            there = got['nodes'].get(name.replace('.', '_'))          # Godot takes no dot in a name
            expect(there, f'{os.path.basename(f)}: no node {name}: {list(got["nodes"])}')
            d = (Vector(there['origin']) - w.translation).length; expect(d < .001, f'{os.path.basename(f)}, {name}: {d * 1000:.2f} mm from where it stood in Blender')
            if f.endswith('.glb'):                              # the FBX importer turns a node's own axes its own way; its place is what is promised
                _, a = apart(Matrix.Translation(w.translation) @ Matrix((there['x'], there['y'], there['z'])).transposed().to_4x4(), w)
                expect(a < .5, f'{name}: turned {a:.2f} degrees from where it was')


# ------------------------------------------------------------------ a prop and a scene (blender-export)
def crate():
    sc = reset(); sc.render.fps = 10; sc.frame_start, sc.frame_end = 5, 45
    bpy.ops.mesh.primitive_cube_add(); c = bpy.context.object; c.name = 'crate'; c['material_kind'] = 'wood'
    e = bpy.data.objects.new('socket_lid', None); sc.collection.objects.link(e); e.parent = c; e.location = (0, 0, 1); e['kind'] = 'lid'
    return c, e


def opens(c):
    c.keyframe_insert('location', frame=11); c.location.x = 2; c.keyframe_insert('location', frame=31)
    a = c.animation_data.action; a.name = 'open'
    for name, frame in (('creak', 11), ('bang', 21)): m.event(a, name, frame)
    return a


def folder(name):
    d = out(name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d); return d


@case('a prop with an empty and properties: .glb and .fbx hold them and the report lists them')
def _():
    c, e = crate(); d = folder('prop')
    for name in ('crate.glb', 'crate.fbx'):
        r = export.prop(c, os.path.join(d, name))
        expect(r['sockets'] == {'socket_lid': 'crate'} and r['properties'] == {'crate': {'material_kind': 'wood'}, 'socket_lid': {'kind': 'lid'}}, f'{name}: {r["sockets"]}, {r["properties"]}')
        expect(not any('in the scene and not in the file' in n for n in r['notes']), f'{r["notes"]}')
    r = export.prop(c, os.path.join(d, 'crate.usda'))
    expect(r['sockets'] == {} and r['events'] == {}, 'the report of a .usda has the same keys')


@case('a scene\'s events: by clip in a .glb, by the take of the scene\'s frames in an .fbx, and a second export writes over them')
def _():
    c, e = crate(); a = opens(c); m.event(a, 'never', 60); d = folder('scene'); glb, fbx = os.path.join(d, 's.glb'), os.path.join(d, 's.fbx')
    r = export.scene(glb); expect(r['events'] == {'open': [('creak', 0.0), ('bang', 1.0)]} and says(r, 'never on frame 60'), f'{r["events"]}: {r["notes"]}')
    r = export.scene(fbx); expect(r['events'] == {bpy.context.scene.name: [('creak', .6), ('bang', 1.6)]}, f'the take starts on frame 5: {r["events"]}')
    expect(r['sockets'] == {'socket_lid': 'crate'}, f'{r["sockets"]}')
    m.event(a, 'shut', 31); r = export.scene(glb); expect(('shut', 2.0) in r['events']['open'], f'written over by the export that wrote it: {r["events"]}')
    for k in [k for k in a.pose_markers]: a.pose_markers.remove(k)
    r = export.scene(glb); expect(says(r, 's.events.json', 'earlier export', severity='should fix'), f'{r["notes"]}')
    with open(gamedata.beside(glb), 'w') as f: f.write('{"mine": 1}')
    m.event(a, 'creak', 11)
    try: export.scene(glb)
    except ValueError as x: expect('s.events.json' in str(x), str(x))
    else: expect(False, 'a file that no export wrote is not written over')
    r = m.gamedata.write_events(glb, {'open': (1.0, [('x', .5, 16)])}); expect(r[0] is None and 'not an events file' in r[1][0], f'{r}')


@case('an NLA strip moves its events in the FBX take, and what cannot be carried is named')
def _():
    c, e = crate(); a = opens(c); ad = c.animation_data; t = ad.nla_tracks.new(); s = t.strips.new('open', 15, a); s.action_slot = a.slots[0]; ad.action = None; d = folder('strip')
    r = export.scene(os.path.join(d, 's.fbx')); expect(r['events'] == {bpy.context.scene.name: [('creak', 1.0), ('bang', 2.0)]}, f'the strip plays from frame 15: {r["events"]}')
    t.mute = True; r = export.scene(os.path.join(d, 't.fbx')); expect(r['events'] == {} and says(r, 'events of open are not written', severity='note'), f'{r["events"]}: {r["notes"]}')
    r = export.scene(os.path.join(d, 's.usda')); expect(says(r, 'events of open are not written', severity='should fix'), f'{r["notes"]}')


@case('a socket with something under it is still found, and the events of a shape key clip of a scene are written')
def _():
    reset(); rig, box, walk = character(); R, L = sockets(rig)
    bpy.ops.mesh.primitive_cube_add(size=.1); tip = bpy.context.object; tip.name = 'tip'; tip.parent = R             # a rigid part hung on the socket, named in meshes=
    for path, write in ((out('under.glb'), m.export_gltf), (out('under.fbx'), m.export_fbx)):
        r = write(path, rig, meshes=[box, tip]); expect(r['sockets'].get('socket_hand.R') == 'hand.R' and not says(r, 'socket_hand.R'), f'{path}: {r["sockets"]}: {findings(r)}')
        expect('hero' not in r['sockets'], f'the rig itself is no socket: {r["sockets"]}')
    c, e = crate(); c.shape_key_add(name='Basis'); k = c.shape_key_add(name='open'); k.value = 0; k.keyframe_insert('value', frame=11); k.value = 1; k.keyframe_insert('value', frame=31)
    a = c.data.shape_keys.animation_data.action; a.name = 'lid'; m.event(a, 'creak', 21)
    r = export.scene(os.path.join(folder('keys'), 's.glb')); expect(r['events'] == {'lid': [('creak', 1.0)]}, f'{r["events"]}: {r["notes"]}')


@case('a scene names an empty and a property that are not in the file')
def _():
    c, e = crate(); d = folder('lost'); r = export.scene(os.path.join(d, 's.glb'))
    r['sockets'], r['properties'] = {}, {'crate': {'material_kind': 'wood'}}; notes = []
    export._carried([c, e], r, notes)
    expect(any('the empty socket_lid is in the scene and not in the file' in n for n in notes) and any('kind of socket_lid' in n for n in notes), f'{notes}')
    group = bpy.data.collections.new('lamp post'); inner = bpy.data.objects.new('socket_lamp', None); group.objects.link(inner); bpy.ops.mesh.primitive_cube_add(); mesh = bpy.context.object
    for x in list(mesh.users_collection): x.objects.unlink(mesh)
    group.objects.link(mesh)
    at = bpy.data.objects.new('post', None); at.instance_type, at.instance_collection = 'COLLECTION', group; bpy.context.scene.collection.objects.link(at)
    r = export.scene(os.path.join(d, 't.glb')); expect(says(r, 'socket_lamp', 'instanced collection', severity='should fix'), f'{r["notes"]}')


if __name__ == '__main__': sys.exit(main())
