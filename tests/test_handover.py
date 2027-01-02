"""What a game needs beside the mesh and the clips (issue 55): sockets, clip events and custom properties, through the export of a character
and of a prop or a scene, read back from the file and, for where a socket stands, in Godot 4.

    python tests/run.py handover"""
SECONDS = 40
import contextlib, io, json, math, os, re, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import case, expect, near, main, use, out, reset, godot, gltf_json

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector
use('blender-export', 'blender-character-animation')
import motion as m, gamedata, rig_check, export

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(HERE, '..', 'skills', 'blender-character-animation', 'references', 'game-data.md')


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
    r = m.export_fbx(out('range.fbx'), rig); near(r['events']['hero|walk'][0][1], 6 * 1.001 / 30, 1e-5, 'six frames after the start of the range, at 29.97 a second, in an .fbx')
    r = m.export_gltf(out('range.glb'), rig); rate = 30 / 1.001
    near(r['events']['walk'][0][1], r['animations']['walk'] / 2, 1e-5, 'six frames of twelve: half of the clip as the file has it'); near(r['animations']['walk'], 12 / rate, 1e-3, 'the clip in the file')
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


@case('a socket on a helper bone is reported and not written')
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
    for bad in (lambda: m.socket(rig, 'paw', 'x'), lambda: m.socket(rig, 'hand.R', 'hand.L'), lambda: m.socket(rig, 'hand.R', 'body'), lambda: m.socket(rig, 'hand.R', 'x', at=(1, 2)), lambda: m.event(walk, 'x', 2.5), lambda: m.event('none', 'x', 1)):
        try: bad()
        except ValueError: pass
        else: expect(False, 'a wrong call must say so')
    expect(bpy.data.objects.get('x') is None, 'a wrong call leaves no half-made socket')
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


def project(files, fps):
    """A Godot project with the files, imported with the two settings that references/game-data.md asks for."""
    proj = out('godot_project'); shutil.rmtree(proj, ignore_errors=True); os.makedirs(proj)
    with open(os.path.join(proj, 'project.godot'), 'w') as f: f.write('config_version=5\n')
    for f in files: shutil.copy(f, proj)
    run = lambda: subprocess.run([godot(), '--headless', '--import', '--path', proj], capture_output=True, text=True, timeout=600)
    run()
    for f in files:
        to = os.path.join(proj, os.path.basename(f) + '.import')
        if not f.endswith(('.glb', '.fbx')): continue
        with open(to) as fh: text = fh.read()
        expect('_subresources={}' in text and 'animation/fps=30' in text, f'{text}')
        text = text.replace('animation/fps=30', f'animation/fps={fps}').replace('_subresources={}', '_subresources={"nodes": {"PATH:AnimationPlayer": {"optimizer/enabled": false}}}')
        with open(to, 'w') as fh: fh.write(text)
    shutil.rmtree(os.path.join(proj, '.godot', 'imported')); run()
    return proj


def ran(proj, script, *a):
    r = subprocess.run([godot(), '--headless', '--path', proj, '--script', script, '--', *a], capture_output=True, text=True, timeout=300)
    return r.stdout, f'{r.stdout[-600:]} {r.stderr[-900:]}'


@case('read back in Godot, a socket stands and turns as in Blender on posed frames, to the millimetre, with a blade hung on it, from a .glb and from an .fbx', needs='godot', slow=True)
def _():
    reset(); rig, box, walk = character(move=(1, 2, 0), turn=.7); pair = sockets(rig); sc = bpy.context.scene; sc.frame_set(29)
    box['material_kind'] = 'wood'
    files = [out('engine.glb'), out('engine_fbx.fbx')]
    m.export_gltf(files[0], rig, props=('material_kind',)); m.export_fbx(files[1], rig, props=('material_kind',))
    proj = project([*files, os.path.join(HERE, 'socket_godot.gd')], 24)
    frames = (16, 18, 24, 29); want = []          # 5, 7, 13 and 18 twenty-fourths of a second: none but the last lies on a thirtieth
    for frame in frames:
        sc.frame_set(frame); bpy.context.view_layer.update()
        want.append({s.name: (UP @ s.matrix_world @ UP.inverted(), UP @ (s.matrix_world @ Vector((0, 0, 1)))) for s in pair})
    for f in files:
        said, all_of_it = ran(proj, 'socket_godot.gd', os.path.basename(f), *(str((frame - 11) / 24) for frame in frames))
        line = next((l for l in said.splitlines() if l.startswith('RESULT ')), None); expect(line, f'Godot gave no answer: {all_of_it}')
        got = json.loads(line[7:]); meta = got['meta']
        # Godot 4.6 makes metadata of glTF extras; of the user properties of an FBX it kept nothing here
        if f.endswith('.glb'): expect(any(v.get('material_kind') == 'wood' for v in meta.values()), f'{f}: the property arrives on a node: {meta}')
        for frame, nodes, wanted_here in zip(frames, got['at'], want):
            for name, (w, tip) in wanted_here.items():
                there = nodes.get(name.replace('.', '_'))          # Godot takes no dot in a name
                expect(there, f'{os.path.basename(f)}: no node {name}: {list(nodes)}')
                d = (Vector(there['origin']) - w.translation).length; expect(d < .001, f'{os.path.basename(f)}, {name}, frame {frame}: {d * 1000:.2f} mm from where it stood in Blender')
                d = (Vector(there['tip']) - tip).length; expect(d < .01, f'{os.path.basename(f)}, {name}, frame {frame}: the tip of the blade is {d:.3f} m from where Blender has it')
                _, a = apart(Matrix.Translation(w.translation) @ Matrix((there['x'], there['y'], there['z'])).transposed().to_4x4(), w)
                expect(a < .5, f'{os.path.basename(f)}, {name}: turned {a:.2f} degrees from where it was')


@case('read back in Godot, a blade on the socket of a crate that moves stands upright, from a .glb and from an .fbx', needs='godot', slow=True)
def _():
    c, e = crate(); c.keyframe_insert('location', frame=11); c.location.x = 2; c.keyframe_insert('location', frame=31); d = folder('crate_godot')
    files = [os.path.join(d, n) for n in ('crate.glb', 'crate.fbx')]
    for f in files: bpy.context.scene.frame_set(11); export.prop(c, f)
    proj = project([*files, os.path.join(HERE, 'socket_godot.gd')], 10)
    for f in files:
        said, all_of_it = ran(proj, 'socket_godot.gd', os.path.basename(f), '0')
        got = json.loads(said.partition('RESULT ')[2].splitlines()[0])['at'][0]['socket_lid']
        up = [t - o for t, o in zip(got['tip'], got['origin'])]
        expect(max(abs(u - w) for u, w in zip(up, (0, 1, 0))) < 1e-3, f'{os.path.basename(f)}: the blade points {up}: {all_of_it}')


@case('the script that the page gives for Godot hangs the sword and fires the events, also over the turn of a loop', needs='godot', slow=True)
def _():
    reset(); rig, box, walk = character(); sockets(rig); m.event(walk, 'start', 11); m.event(walk, 'step', 17)
    swing = m.clip(rig, 'swing'); m.pose(rig, 'hand.R', {1: (0, 0, 0), 11: (0, 70, 0)}); m.event(swing, 'draw', 1); m.event(swing, 'hit', 11)
    fox = out('fox.glb'); m.export_gltf(fox, rig)
    reset(); bpy.ops.mesh.primitive_cube_add(size=.1); blade = bpy.context.object; sword = out('sword.glb'); export.prop(blade, sword)
    with open(PAGE, encoding='utf-8') as f: code = re.search(r'```gdscript\n(.*?)```', f.read(), re.S).group(1)
    with open(out('hero.gd'), 'w') as f: f.write(code)
    proj = project([fox, sword, gamedata.beside(fox), out('hero.gd'), os.path.join(HERE, 'sword_godot.gd')], 24)
    said, all_of_it = ran(proj, 'sword_godot.gd')
    lines = [l for l in said.partition('BEGIN')[2].splitlines() if l.startswith(('EVENT ', 'THEN'))]; cut = lines.index('THEN') if 'THEN' in lines else len(lines)
    heard = [l.split()[1] for l in lines[:cut]]
    # 24 steps of 0.09 s through a clip of 1 s: start at 0, 1 and 2 s, step at 0.25 and 1.25 s
    expect(heard == ['start', 'step', 'start', 'step', 'start'], f'{heard}: {all_of_it}')
    expect([l.split()[1] for l in lines[cut + 1:]] == ['draw', 'hit'], f'a clip that ends sounds its last frame too: {lines}: {all_of_it}')
    expect('no current animation' not in all_of_it, all_of_it)
    expect('HUNG 1' in said, f'the sword hangs on the socket: {all_of_it}')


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


@case('a prop with three whole numbers or a dict as a property goes to .fbx, each with its value')
def _():
    c, e = crate(); c['colour'] = [255, 0, 0]; c['stats'] = {'hp': 3}; d = folder('numbers')
    r = export.prop(c, os.path.join(d, 'crate.fbx'))
    got = r['properties']['crate']; expect(got['colour'] == [255.0, 0.0, 0.0] and json.loads(got['stats']) == {'hp': 3} and got['material_kind'] == 'wood', f'{got}')
    expect(list(c['colour']) == [255, 0, 0], 'the scene keeps its property')


@case('a scene\'s events: by clip in a .glb, by the take of the scene\'s frames in an .fbx, and a second export writes over them')
def _():
    c, e = crate(); a = opens(c); m.event(a, 'never', 60); d = folder('scene'); glb, fbx = os.path.join(d, 's.glb'), os.path.join(d, 's.fbx')
    r = export.scene(glb); expect(r['events'] == {'open': [('creak', 0.0), ('bang', 1.0)]} and says(r, 'never on frame 60'), f'{r["events"]}: {r["notes"]}')
    r = export.scene(fbx); expect(r['events'] == {bpy.context.scene.name: [('creak', .6), ('bang', 1.6)]}, f'the take starts on frame 5: {r["events"]}')
    expect(r['sockets'] == {'socket_lid': 'crate'}, f'{r["sockets"]}')
    m.event(a, 'shut', 31); r = export.scene(glb); expect(('shut', 2.0) in r['events']['open'], f'written over by the export that wrote it: {r["events"]}')
    for k in [k for k in a.pose_markers]: a.pose_markers.remove(k)
    r = export.scene(glb); expect(says(r, 's.events.json', 'earlier export', severity='note') and r['events'] == {} and json.load(open(gamedata.beside(glb)))['clips'] == {}, f'the events of the earlier export are gone: {r["events"]}: {r["notes"]}')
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


# ------------------------------------------------------------------ nothing lost without a word, and the reason given is the true one
def loose_empty(rig, bone, name):
    """An empty as a script makes it: linked and parented, and the view layer not worked out since."""
    o = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(o); o.parent, o.parent_type, o.parent_bone = rig, 'BONE', bone
    return o


def both(rig, **kw):
    """(the report of a .glb, of an .fbx) of the character."""
    return m.export_gltf(out('both.glb'), rig, **kw), m.export_fbx(out('both.fbx'), rig, **kw)


@case('an empty a script made just before, a copied socket, a renamed one and an instancing empty: each goes out under the right name or is named')
def _():
    reset(); rig, box, walk = character(); R, L = sockets(rig); loose_empty(rig, 'root', 'belt')
    r = m.export_gltf(out('fresh.glb'), rig); expect(r['sockets'].get('belt') == 'root', f'made a moment before the export: {r["sockets"]}: {r["notes"]}')
    copy = R.copy(); bpy.context.scene.collection.objects.link(copy); copy.parent_bone = 'hand.L'
    group = bpy.data.collections.new('charm'); many = loose_empty(rig, 'root', 'charm'); many.instance_type, many.instance_collection = 'COLLECTION', group
    L.name = 'by_hand'
    for r in both(rig):
        expect(r['sockets'].get(R.name) == 'hand.R' and r['sockets'].get(copy.name) == 'hand.L', f'the first keeps the name, the copy goes out under its own: {r["sockets"]}')
        expect(says(r, copy.name, 'second socket', severity='should fix') and not findings(r), f'{r["notes"]}')
        expect('by_hand' in r['sockets'] and 'charm' not in r['sockets'], f'a renamed socket goes out under its new name, and what instances a collection is no socket: {r["sockets"]}')


@case('an empty under a mesh, one that follows a bone by a constraint, and names an engine takes for one are named, with and without a rig')
def _():
    reset(); rig, box, walk = character(); sockets(rig)
    muzzle = bpy.data.objects.new('muzzle', None); bpy.context.scene.collection.objects.link(muzzle); muzzle.parent = box
    follower = bpy.data.objects.new('follower', None); bpy.context.scene.collection.objects.link(follower); c = follower.constraints.new('COPY_LOCATION'); c.target, c.subtarget = rig, 'hand.R'
    m.socket(rig, 'root', 'Hand_R')
    for r in both(rig):
        expect(says(r, 'empty muzzle is not in the file', severity='should fix') and says(r, 'follower', 'constraint', severity='should fix'), f'{r["notes"]}')
        expect(says(r, 'take for one', 'Hand_R', 'hand.R', severity='should fix'), f'{r["notes"]}')
    box.animation_data_create(); own = bpy.data.actions.new('shake'); box.animation_data.action = own; box.keyframe_insert('location', frame=1); m.event(own, 'rattle', 1)
    r = m.export_fbx(out('prop.fbx'), None, [box])
    expect(says(r, 'empty muzzle is not in the file', severity='should fix') and says(r, 'events of shake are not written', severity='should fix'), f'without a rig: {r["notes"]}')
    r = m.export_fbx(out('prop.fbx'), rig, [box]); expect(says(r, 'events of shake are not written', severity='should fix'), f'{r["notes"]}')
    said = io.StringIO()
    for write, name in ((m.export_gltf, 'quiet.glb'), (m.export_fbx, 'quiet.fbx')):
        said.seek(0); said.truncate()
        with contextlib.redirect_stdout(said): write(out(name), rig, check=False)
        expect('muzzle' in said.getvalue(), f'with check=False the notes are still printed ({name}): {said.getvalue()[-400:]}')


@case('a socket on a helper root is in the .fbx, and the .glb says that it is a helper bone')
def _():
    reset(); rig = m.rig('hero', {'root': ((0, 0, 0), (0, 0, .5), None), 'arm': ((0, 0, .5), (.5, 0, .5), 'root')}, helpers=['root'])
    bpy.ops.mesh.primitive_cube_add(size=.3); box = bpy.context.object; m.bind(box, rig, 'arm'); m.socket(rig, 'root', 'ground')
    g, f = both(rig)
    expect(says(g, 'ground', 'helper bone') and 'ground' not in g['sockets'], f'{g["sockets"]}: {g["notes"]}')
    expect(f['sockets'] == {'ground': 'root'} and not findings(f), f'and the root is not counted as a bone too many: {f["sockets"]}: {f["notes"]}')


@case('a socket in a hidden collection: written where the format can, and else the hidden collection is the reason given')
def _():
    for how, lost in (('eye', ('both.fbx',)), ('monitor', ('both.glb', 'both.fbx'))):
        reset(); rig, box, walk = character(); R, L = sockets(rig)
        aside = bpy.data.collections.new('aside'); bpy.context.scene.collection.children.link(aside); aside.objects.link(R)
        for c in [c for c in R.users_collection if c != aside]: c.objects.unlink(R)
        if how == 'eye': bpy.context.view_layer.layer_collection.children['aside'].hide_viewport = True
        else: aside.hide_viewport = True
        for name, r in zip(('both.glb', 'both.fbx'), both(rig)):
            if name in lost: expect(says(r, 'socket_hand.R', 'hidden collection'), f'{how}, {name}: {r["notes"]}')
            else: expect(r['sockets'].get('socket_hand.R') == 'hand.R' and not findings(r), f'{how}, {name}: {r["sockets"]}: {r["notes"]}')


@case('a socket with keys of its own adds no clip, is named, and is left as it was')
def _():
    reset(); rig, box, walk = character(); R, L = sockets(rig)
    wig = bpy.data.actions.new('wig'); R.animation_data_create(); R.animation_data.action = wig; R.keyframe_insert('location', frame=1)
    track = R.animation_data.nla_tracks.new(); track.strips.new('wig', 1, wig)
    g, f = both(rig)
    expect(list(g['animations']) == ['walk'] and list(f['animations']) == ['hero|walk'], f'{g["animations"]}, {f["animations"]}')
    expect(says(g, 'keys of the empty socket_hand.R', severity='should fix') and says(f, 'keys of the empty socket_hand.R', severity='should fix'), f'{g["notes"]}')
    expect(R.animation_data.action == wig and not track.mute, 'the keys are as they were')


@case('in an .fbx a socket has the axes of the file, what hangs on it stays, and the scene is as it was')
def _():
    reset(); rig, box, walk = character(); R, L = sockets(rig); rig.animation_data.action = None
    for b in rig.pose.bones: b.matrix_basis = Matrix()
    bpy.ops.mesh.primitive_cube_add(size=.1, location=(0, 0, 1)); tip = bpy.context.object; tip.name = 'tip'
    bpy.context.view_layer.update(); at = tip.matrix_world.copy(); tip.parent = R; tip.matrix_parent_inverse = R.matrix_world.inverted(); bpy.context.view_layer.update()
    before = [o.matrix_world.copy() for o in (R, L, tip)]; want = R.matrix_world @ gamedata.TURN
    path = out('axes.fbx'); m.export_fbx(path, rig, meshes=[box, tip]); bpy.context.view_layer.update()
    for o, was in zip((R, L, tip), before): expect(max(abs(x) for row in o.matrix_world - was for x in row) < 1e-5, f'{o.name} moved')
    reset(); bpy.ops.import_scene.fbx(filepath=path); bpy.context.view_layer.update()
    got = bpy.data.objects['socket_hand.R'].matrix_world; d, a = apart(got, want); expect(d < 1e-4 and a < .1, f'{d} m, {a} degrees from a quarter turn about X')
    d, a = apart(bpy.data.objects['tip'].matrix_world, at); expect(d < 1e-4 and a < .1, f'the thing on the socket: {d} m, {a} degrees')


@case('properties arrive with their values in both formats: three whole numbers, a dict, lists, accents; and what does not arrive is named')
def _():
    reset(); rig, box, walk = character(); box.name = 'root'
    held = {'colour': [255, 0, 0], 'stats': {'hp': 3, 'tags': ['a']}, 'rows': [{'n': 1}, {'n': 2}], 'empty': [], 'label': 'r\u00e9sum\u00e9 \u00e9\u00e9\u00e9', 'share': .25, 'on': True, 'pair': [1, 2]}
    for k, v in held.items(): box[k] = v
    for i in range(7): box[f'mine{i}'] = i
    box['parts'] = 'mine'; box['kit figure'] = 'body'
    g, f = both(rig, props=tuple(held))
    expect(g['properties'] == {'root': held} and not findings(g), f'on the mesh and not on the joint of the same name: {g["properties"]}: {findings(g)}')
    written = [n for n in gltf_json(out('both.glb'))['nodes'] if n.get('extras')]; expect(len(written) == 1 and 'mesh' in written[0], f'on one node, the mesh\'s: {written}')
    got = f['properties']['root']; expect(not findings(f) and got['colour'] == [255.0, 0.0, 0.0] and json.loads(got['stats']) == held['stats'] and json.loads(got['rows']) == held['rows'] and got['empty'] == '[]' and got['label'] == held['label'], f'{got}: {findings(f)}')
    expect(says(g, 'and 2 more', severity='note') and says(g, 'names the kit uses', 'parts', severity='note'), f'{g["notes"]}')
    expect(not says(g, 'names the kit uses', 'kit figure', severity='note') and not says(g, 'names the kit uses', 'order', severity='note'), f'what every figure of the kit carries is not named: {g["notes"]}')
    with open(out('both.glb'), 'rb') as fh: head = fh.read(20)
    expect(int.from_bytes(head[12:16], 'little') % 4 == 0, 'the JSON of a .glb ends on a multiple of four bytes, accents and all')
    carried = gamedata.Carried(rig, [box], ('share', 'on'))
    told = carried.check(dict(g, properties={'root': {'share': .5}}), {})
    expect(any('property on of root is in the scene and not in the file' in n for n in told) and any('property share of root is 0.5 in the file' in n for n in told), f'{told}')


QUARTER = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))      # a quarter turn about X, written out


@case('what a scene or prop export writes to .fbx has the axes of the file, also on a thing that moves; one that moves by itself is named')
def _():
    for moves, target in ((False, None), (True, None), (False, 'unreal')):
        c, e = crate(); d = folder('axes_prop'); path = os.path.join(d, 'c.fbx')
        bpy.ops.mesh.primitive_cube_add(size=.1, location=(0, 0, 2)); tip = bpy.context.object; tip.name = 'tip'; bpy.context.view_layer.update()
        tip.parent = e; tip.matrix_parent_inverse = e.matrix_world.inverted()
        if moves: c.keyframe_insert('location', frame=11); c.location.x = 2; c.keyframe_insert('location', frame=31)
        bpy.context.scene.frame_set(11); before = [o.matrix_world.copy() for o in (e, tip)]
        export.prop(c, path, **({'target': target} if target else {})); bpy.context.view_layer.update()
        for o, was in zip((e, tip), before): expect(max(abs(x) for row in o.matrix_world - was for x in row) < 1e-5, f'{o.name} moved in the scene')
        reset(); bpy.ops.import_scene.fbx(filepath=path); bpy.context.scene.frame_set(11); bpy.context.view_layer.update()
        got = bpy.data.objects['socket_lid'].matrix_world
        want = before[0] @ QUARTER          # the file's axes, as Blender's importer reads them
        _, a = apart(got, want); expect(a < .1, f'moves={moves}, target={target}: {a:.1f} degrees')
    # an empty with nothing above it only groups: what hangs on it stays where it is
    c, e = crate(); group = bpy.data.objects.new('group', None); bpy.context.scene.collection.objects.link(group); group.location = (1, 0, 0)
    bpy.ops.mesh.primitive_cube_add(size=.5, location=(1, 0, 3)); top = bpy.context.object; top.name = 'top'; bpy.context.view_layer.update()
    top.parent = group; top.matrix_parent_inverse = group.matrix_world.inverted(); bpy.context.view_layer.update()
    path = os.path.join(folder('axes_group'), 'g.fbx'); export.scene(path, target='unreal'); reset(); bpy.ops.import_scene.fbx(filepath=path); bpy.context.view_layer.update()
    at = bpy.data.objects['top'].matrix_world.translation; near(at.z, 3, 1e-3, 'the height of what hangs on a root empty'); near(at.y, 0, 1e-3, 'and its place')
    c, e = crate(); e.keyframe_insert('location', frame=11); e.location.x = 1; e.keyframe_insert('location', frame=31); c.keyframe_insert('location', frame=11); c.keyframe_insert('location', frame=31)
    r = export.prop(c, os.path.join(folder('axes_prop'), 'k.fbx')); expect(says(r, 'socket_lid moves by itself', severity='should fix'), f'{r["notes"]}')


@case('a socket with like= stands where the thing it copies is held, in a pose')
def _():
    reset(); rig, box, walk = character(scale=.5, move=(2, -1, .25), turn=1.1); bpy.context.scene.frame_set(23)
    bpy.ops.mesh.primitive_cube_add(size=.1, location=(.4, .3, .9), rotation=(.3, .5, .7)); held = bpy.context.object; bpy.context.view_layer.update()
    s = m.socket(rig, 'hand.R', 'socket_hand.R', like=held); bpy.context.view_layer.update()
    d, a = apart(s.matrix_world, held.matrix_world.normalized()); expect(d < 1e-5 and a < .05, f'{d} m, {a} degrees')
    again = m.socket(rig, 'hand.L', 'socket_hand.R', at=(.4, 0, .6)); expect(again == s and s.parent_bone == 'hand.L', f'the same name moves it to another bone: {s.parent_bone}')
    for b in rig.pose.bones: b.matrix_basis = Matrix()
    rig.animation_data.action = None; bpy.context.view_layer.update()
    q = m.socket(rig, 'hand.L', 'socket_hand.R', turn=Euler((math.radians(90), 0, 0))); near((q.matrix_world.to_3x3() @ Vector((0, 0, 1))).angle(rig.matrix_world.to_3x3() @ Vector((0, -1, 0))), 0, 1e-4, 'an Euler turns it')
    for bad in (dict(like=held, at=(0, 0, 0)), dict(turn=5), dict(at=(float('nan'), 0, 0))):
        try: m.socket(rig, 'hand.R', 'y', **bad)
        except ValueError as x: expect('socket:' in str(x), str(x))
        else: expect(False, f'{bad} must say so')


@case('a socket that a driver or a constraint moves, a light or a camera on a bone, and the grip of a held prop are each named')
def _():
    reset(); rig, box, walk = character(); R, L = sockets(rig)
    R.driver_add('location', 0).driver.expression = '0.1'; L.constraints.new('TRACK_TO').target = box
    for name, data in (('torch', bpy.data.lights.new('torch', 'POINT')), ('eye', bpy.data.cameras.new('eye'))):
        o = bpy.data.objects.new(name, data); bpy.context.scene.collection.objects.link(o); o.parent, o.parent_type, o.parent_bone = rig, 'BONE', 'hand.R'
    grip = bpy.data.objects.new('grip', None); bpy.context.scene.collection.objects.link(grip); grip.parent = box
    r = m.export_gltf(out('driven.glb'), rig)
    for name in ('socket_hand.R', 'socket_hand.L'): expect(says(r, name, 'driver or a constraint', severity='should fix'), f'{name}: {r["notes"]}')
    expect(says(r, 'light torch', 'not in the file', severity='note') and says(r, 'camera eye', severity='note') and 'torch' not in r['sockets'], f'{r["notes"]}')
    expect(says(r, 'empty grip marks', severity='note') and not says(r, 'empty grip', 'motion.socket', severity='should fix'), f'{r["notes"]}')


@case('keys of a socket in a slot of the rig\'s own action are not a take of the .fbx')
def _():
    reset(); rig, box, walk = character(); R, L = sockets(rig)
    R.animation_data_create(); R.animation_data.action = walk; R.animation_data.action_slot = walk.slots.new('OBJECT', R.name)
    R.keyframe_insert('location', frame=11); R.location.x += .1; R.keyframe_insert('location', frame=35)
    g, f = both(rig); expect(list(f['animations']) == ['hero|walk'] and list(g['animations']) == ['walk'], f'{f["animations"]}, {g["animations"]}')
    expect(R.animation_data.action == walk and len([c for l in walk.layers for s in l.strips for bag in s.channelbags for c in bag.fcurves if c.data_path.startswith('no such')]) == 0, 'the action is as it was')


@case('a rig linked from another file: the .fbx report knows the names the exporter gives')
def _():
    reset(); rig, box, walk = character(); sockets(rig); lib = os.path.join(folder('linked'), 'lib.blend')
    group = bpy.data.collections.new('hero'); bpy.context.scene.collection.children.link(group)
    for o in bpy.context.scene.objects: group.objects.link(o)
    bpy.data.libraries.write(lib, {group})
    reset()
    with bpy.data.libraries.load(lib, link=True) as (there, here): here.collections = ['hero']
    for o in here.collections[0].objects: bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update(); linked = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE'); meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    r = m.export_fbx(out('linked.fbx'), linked, meshes); expect(not says(r, 'is in the scene and not in the file') and len(r['sockets']) == 2, f'{r["sockets"]}: {findings(r)}')


@case('what is cut out of a written .glb leaves it whole: other clips keep their curves, and no empty list stays')
def _():
    reset(); rig, box, walk = character(); R, L = sockets(rig)
    wig = bpy.data.actions.new('wig'); R.animation_data_create(); t = R.animation_data.nla_tracks.new(); R.animation_data.action = wig
    R.keyframe_insert('location', frame=1); R.location.x += .1; R.keyframe_insert('location', frame=20); R.animation_data.action = None; t.strips.new('wig', 1, wig)
    plain_path, path = out('whole.glb'), out('cut.glb'); m.export_gltf(path, rig); doc = gltf_json(path)
    expect([a['name'] for a in doc['animations']] == ['walk'], f'{[a["name"] for a in doc["animations"]]}')
    for a in doc['animations']:
        expect(sorted({c['sampler'] for c in a['channels']}) == list(range(len(a['samplers']))), 'each sampler has its channel')
        for c in a['channels']:
            kind = doc['accessors'][a['samplers'][c['sampler']]['output']]['type']
            expect(kind == ('VEC4' if c['target']['path'] == 'rotation' else 'VEC3'), f'{c["target"]["path"]} is tied to {kind}')
    # whatever order the writer chose: here the empty's channel comes first, so every sampler after it moves up one
    doc = {'nodes': [{'name': 'socket_x'}, {'name': 'door'}], 'animations': [{'name': 'a', 'samplers': [{'input': 0, 'output': 1}, {'input': 0, 'output': 2}],
           'channels': [{'sampler': 0, 'target': {'node': 0, 'path': 'translation'}}, {'sampler': 1, 'target': {'node': 1, 'path': 'rotation'}}]}]}
    hand = out('hand.gltf'); json.dump(doc, open(hand, 'w')); gamedata.patch_gltf(hand, {}, {'socket_x'}); left = json.load(open(hand))['animations'][0]
    expect(left['samplers'] == [{'input': 0, 'output': 2}] and left['channels'][0]['sampler'] == 0, f'{left}')
    # lights and cameras of a file are nodes without a mesh, and no sockets
    seen = {'animations': {}, 'notes': []}; gamedata.found_gltf(seen, {'nodes': [{'name': 'eye', 'camera': 0}, {'name': 'lamp', 'extensions': {'KHR_lights_punctual': {'light': 0}}}, {'name': 'socket_x'}]}, hand)
    expect(list(seen['sockets']) == ['socket_x'], f'{seen["sockets"]}')
    # a file whose only clip was the empty's has no animations at all
    rig.animation_data.action = None; bpy.data.actions.remove(walk); m.export_gltf(plain_path, rig); expect('animations' not in gltf_json(plain_path), 'an empty list is not valid glTF')


@case('a value that is no number is not written, a name of one property is not read letter by letter, and a value a tenth off is seen')
def _():
    reset(); rig, box, walk = character(); box['kind'] = float('nan')
    r = m.export_gltf(out('nan.glb'), rig, props='kind'); expect(says(r, 'kind of body', 'not in the file') and len(findings(r)) == 1, f'{findings(r)}')
    with open(out('nan.glb'), 'rb') as fh: expect(b'NaN' not in fh.read(), 'the file stays valid JSON')
    box['kind'] = 10.0; held = gamedata.Carried(rig, [box], 'kind')
    told = held.check({'sockets': {}, 'properties': {'body': {'kind': 10.5}}}, {}); expect(any('10.5' in n for n in told), f'{told}')


@case('a clip that does not close is not said to sound twice, one that does says it in an .fbx too, and events that cannot be read are named')
def _():
    reset(); rig, box, walk = character(); m.event(walk, 'step', 11); m.event(walk, 'step', 35)
    swing = m.clip(rig, 'swing'); m.pose(rig, 'hand.R', {1: (0, 0, 0), 11: (0, 70, 0)}); m.event(swing, 'x', 1); m.event(swing, 'x', 11)
    g, f = both(rig)
    for r, name in ((g, ''), (f, 'hero|')): expect(says(r, f'of {name}walk', 'heard twice', severity='note') and not says(r, f'of {name}swing', 'heard twice', severity='note'), f'{r["notes"]}')
    path = out('both.glb'); d = json.load(open(gamedata.beside(path))); del d['clips']['walk']['events'][0]['time']; json.dump(d, open(gamedata.beside(path), 'w'))
    expect(says(rig_check.gltf_report(path), 'events of walk', 'cannot be read'), 'a damaged events file is named')
    box.animation_data_create(); own = bpy.data.actions.new('shake'); box.animation_data.action = own; box.keyframe_insert('location', frame=1); box.location.x = .1; box.keyframe_insert('location', frame=13); m.event(own, 'rattle', 13)
    box.location.x = 0; r = m.export_gltf(out('mesh_clip.glb'), rig); expect('rattle' in str(r['events']), f'events of a mesh\'s own clip go into a .glb: {r["events"]}: {r["notes"]}')


@case('a scene: a muted strip, a switched off NLA and a thing that goes out still give no events')
def _():
    c, e = crate(); a = opens(c); ad = c.animation_data; t = ad.nla_tracks.new(); s = t.strips.new('open', 15, a); s.action_slot = a.slots[0]; ad.action = None; d = folder('quiet')
    s.mute = True; r = export.scene(os.path.join(d, 'a.fbx')); expect(r['events'] == {}, f'a muted strip: {r["events"]}')
    s.mute = False; ad.use_nla = False; r = export.scene(os.path.join(d, 'b.fbx')); expect(r['events'] == {}, f'the NLA is off: {r["events"]}')
    c, e = crate(); a = opens(c); out_still = export._events([c], set(), '.glb', notes := [])
    expect(out_still == {} and any('goes out without movement' in n for n in notes), f'{out_still}: {notes}')


@case('an FBX add-on that has changed is said, and a report that cannot be read back still names the events file')
def _():
    reset(); rig, box, walk = character(); sockets(rig); m.event(walk, 'step', 11)
    from io_scene_fbx import export_fbx_bin as exporter
    real = exporter.fbx_data_element_custom_properties
    try:
        del exporter.fbx_data_element_custom_properties
        try:
            with gamedata.only_properties(None): pass
        except RuntimeError as x: expect('add-on' in str(x) and 'has changed' in str(x), str(x))
        else: expect(False, 'a changed add-on must be noticed')
    finally: exporter.fbx_data_element_custom_properties = real
    read = rig_check.fbx_report
    def broken(*a, **k): raise RuntimeError('cannot be read')
    rig_check.fbx_report = broken
    try: r = m.export_fbx(out('unread.fbx'), rig)
    finally: rig_check.fbx_report = read
    expect(r.get('events_file') and os.path.exists(r['events_file']) and says(r, 'could not be read back', severity='should fix'), f'{r.get("events_file")}: {r["notes"]}')


# ------------------------------------------------------------------ events
@case('at 29.97 a second the times of a long clip follow the length the file gives it')
def _():
    reset(); rig, box, walk = character(); sc = bpy.context.scene; sc.render.fps, sc.render.fps_base = 30, 1.001
    long = m.clip(rig, 'long'); m.pose(rig, 'hand.R', {0: (0, 0, 0), 360: (0, 40, 0)}); m.event(long, 'end', 360); m.event(long, 'middle', 180)
    r = m.export_gltf(out('long.glb'), rig); length = r['animations']['long']
    expect(not findings(r) and not says(r, 'long in the file', severity='should fix'), f'{r["notes"]}')
    near(dict(r['events']['long'])['end'], length, 1e-4, 'the last frame is the end of the clip in the file'); near(dict(r['events']['long'])['middle'], length / 2, 1e-4, 'and the middle the middle')
    near(json.load(open(r['events_file']))['clips']['long']['length'], length, 1e-4, 'the length beside the file is the one the file gives the clip')
    held = gamedata.Carried(rig, [box]); told = held.check(r, {'gone': (1.0, [('y', 0.0, 0)])})
    expect(any('clip gone has events and is not in the file' in n for n in told), f'{told}')
    told = held.check({'sockets': {}, 'properties': {}, 'animations': ['hero|long'], 'lengths': {'hero|long': 6.0}}, {'hero|long': (12.0, [('x', 0.0, 0)])}, gltf=False)
    expect(any('6 s long in the file and 12 s in Blender' in n for n in told), f'an .fbx take of another length: {told}')


@case('with a frame rate base that the glTF writer gets wrong, the events are still on the clock of the file, and one note says why')
def _():
    reset(); rig, box, walk = character(); sc = bpy.context.scene; sc.render.fps, sc.render.fps_base = 60, 2.002
    long = m.clip(rig, 'long'); m.pose(rig, 'hand.R', {0: (0, 0, 0), 300: (0, 40, 0)}); m.event(long, 'end', 300); m.event(long, 'middle', 150)
    r = m.export_gltf(out('base.glb'), rig); first, last = gamedata.spans_gltf(out('base.glb'))['long']
    near(dict(r['events']['long'])['end'], last, 1e-4, 'the last frame is the end of the clip in the file'); near(dict(r['events']['long'])['middle'], (first + last) / 2, 1e-4, 'and the middle the middle')
    expect(not findings(r) and says(r, 'clip long', 'base 2.002', severity='should fix'), f'{r["notes"]}')


@case('events: asked twice is one, two markers on one frame are written once, and one on both ends of a loop is named')
def _():
    reset(); rig, box, walk = character(); a = m.event(walk, 'step', 11); m.event(walk, 'step', 11); expect(len(walk.pose_markers) == 1, f'{len(walk.pose_markers)} markers')
    walk.pose_markers.new('step').frame = 11; m.event(walk, 'step', 35)
    r = m.export_gltf(out('twice.glb'), rig); expect(r['events'] == {'walk': [('step', 0.0), ('step', 1.0)]}, f'{r["events"]}')
    expect(says(r, 'step', 'first and the last frame', severity='note'), f'{r["notes"]}')


@case('events of shape key clips go into a .glb, an .fbx says that it cannot hold them')
def _():
    reset(); rig, box, walk = character(); box.shape_key_add(name='Basis'); k = box.shape_key_add(name='puff'); k.value = 0; k.keyframe_insert('value', frame=1); k.value = 1; k.keyframe_insert('value', frame=25)
    keys = box.data.shape_keys.animation_data.action; keys.name = 'breathe'; m.event(keys, 'puffed', 25)
    g, f = both(rig)
    expect(g['events'].get('breathe') == [('puffed', 1.0)], f'{g["events"]}: {g["notes"]}'); expect(says(f, 'events of breathe are not written'), f'{f["notes"]}')
    # keys of the shapes in a slot of the rig's own action are inside the rig's take: nothing to say
    reset(); rig, box, walk = character(); box.shape_key_add(name='Basis'); k = box.shape_key_add(name='puff'); keys = box.data.shape_keys
    keys.animation_data_create(); keys.animation_data.action = walk; keys.animation_data.action_slot = walk.slots.new('KEY', keys.name); k.value = 0; k.keyframe_insert('value', frame=11); k.value = 1; k.keyframe_insert('value', frame=35)
    r = m.export_fbx(out('shared.fbx'), rig); expect(not any('of the shape keys' in n for n in r['notes']), f'{r["notes"]}')


@case('a .gltf has events of its own, and an events file that belongs to another model is not applied and says so')
def _():
    reset(); rig, box, walk = character(); m.event(walk, 'step', 17); glb, gltf = out('twin.glb'), out('twin.gltf')
    m.export_gltf(glb, rig); walk.pose_markers['step'].frame = 23; m.export_gltf(gltf, rig)
    expect(rig_check.gltf_report(glb)['events'] == {'walk': [('step', .25)]} and rig_check.gltf_report(gltf)['events'] == {'walk': [('step', .5)]}, 'each has its own')
    other = out('renamed.glb'); shutil.copy(glb, other); shutil.copy(gamedata.beside(glb), gamedata.beside(other))
    r = rig_check.gltf_report(other); expect(r['events'] == {} and says(r, 'belongs to twin.glb', severity='should fix'), f'{r["events"]}: {r["notes"]}')
    r = m.export_gltf(other, rig); expect(r['events'] == {'walk': [('step', .5)]}, f'an export writes over it: {r["events"]}')
    walk.pose_markers.remove(walk.pose_markers['step']); shutil.copy(gamedata.beside(glb), gamedata.beside(other))
    r = m.export_gltf(other, rig); expect(says(r, 'left alone', severity='should fix') and json.load(open(gamedata.beside(other)))['file'] == 'twin.glb', f'without events another model\'s file is left alone: {r["notes"]}')


@case('a scene with clips that start at different frames, one before 0, and strips that are scaled, repeated and trimmed')
def _():
    sc = reset(); sc.render.fps = 10; sc.frame_start, sc.frame_end = 0, 80; things = []
    for name, first, last in (('early', -10, 10), ('late', 20, 40)):
        bpy.ops.mesh.primitive_cube_add(location=(len(things) * 3, 0, 0)); c = bpy.context.object; c.name = name
        c.keyframe_insert('location', frame=first); c.location.z = 2; c.keyframe_insert('location', frame=last)
        a = c.animation_data.action; a.name = name; m.event(a, 'first', first); m.event(a, 'last', last); things.append((c, a))
    m.event(things[0][1], 'zero', 0); d = folder('starts'); glb = os.path.join(d, 's.glb'); r = export.scene(glb)
    spans = gamedata.spans_gltf(glb)
    expect(not findings(r), f'{r["notes"]}')
    for name, marks in (('early', {'first': 0, 'zero': .5, 'last': 1}), ('late', {'first': 0, 'last': 1})):
        first, last = spans[name]
        for mark, part in marks.items(): near(dict(r['events'][name])[mark], first + part * (last - first), 1e-4, f'{mark} of {name}, as the file has the clip ({first} to {last} s)')
    c, a = things[1]; ad = c.animation_data; track = ad.nla_tracks.new(); strip = track.strips.new('late', 10, a); strip.action_slot = a.slots[0]; ad.action = None
    strip.scale = 2; strip.repeat = 2          # plays 20 frames as 80, from frame 10
    m.event(a, 'half', 30)
    r = export.scene(os.path.join(d, 's.fbx')); took = r['events'][sc.name]
    expect([t for n, t in took if n == 'half'] == [3.0, 7.0], f'scaled and repeated, frames 30 and 70: {took}')
    strip.repeat = 1; strip.scale = 1; strip.action_frame_end = 25
    r = export.scene(os.path.join(d, 't.fbx')); names = [n for n, t in r['events'][sc.name]]
    expect('half' not in names and [t for n, t in r['events'][sc.name] if n == 'last'] == [1.0] and says(r, 'outside its clip', 'half on frame'), f'what the strip trims off is not heard: {r["events"]}: {r["notes"]}')


@case('without sockets an .fbx keeps its keys thinned, as before')
def _():
    reset(); rig, box, walk = character(); path = out('thin.fbx'); m.export_fbx(path, rig)
    reset(); bpy.ops.import_scene.fbx(filepath=path)
    counts = [len(f.keyframe_points) for a in bpy.data.actions for layer in a.layers for strip in layer.strips for bag in strip.channelbags for f in bag.fcurves]
    expect(counts and min(counts) < 25, f'{min(counts, default=0)} keys on the barest curve')


if __name__ == '__main__': sys.exit(main())
