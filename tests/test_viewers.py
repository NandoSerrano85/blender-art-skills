"""What a web viewer and a game engine make of the files the skills export: three.js in a headless browser, and Godot 4 importing the file
as a game would. The other tests read the file; these open it.

    python tests/run.py viewers

Needs, beside Blender: node with three and Playwright (tests/view_gltf.js says how), and Godot 4 (named by GODOT, or on the path).
Without them the cases are skipped, which --strict counts as a failure: CI installs both."""
import json, math, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import case, expect, near, metric, main, use, out, pixels, Skip, gltf_json, godot

import bpy
from mathutils import Vector
use('blender-cel-shading', 'blender-modeling', 'blender-character-animation')
import toon as t, motion as m

HERE = os.path.dirname(os.path.abspath(__file__)); INK = (0x3a / 255, 0x2a / 255, 0x35 / 255)


def write(path, **how):
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    bpy.ops.export_scene.gltf(filepath=path, **how); return path


def ball_scene():
    """A toon ball with a shape key played by a clip and its outline in the mesh, a flat colour, and a colour meant as a light."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16); o = bpy.context.object; o.name = 'Ball'; bpy.ops.object.shade_smooth(); o.data.materials.append(t.toon('skin', '#ffe0cc'))
    o.shape_key_add(name='Basis'); k = o.shape_key_add(name='big')
    for v in o.data.vertices: k.data[v.index].co = Vector((v.co.x * 1.6, v.co.y, v.co.z * (1.4 if v.co.z > 0 else 1)))
    k.value = 0; k.keyframe_insert('value', frame=1); k.value = 1; k.keyframe_insert('value', frame=25); bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 25
    t.ink_mesh(o, .06)
    for name, x, mat in (('Flat', 3, t.flat('flat red', '#e2574c')), ('Lamp', -3, t.flat('lamp', '#e2574c', light=True))):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, location=(x, 0, 0)); f = bpy.context.object; f.name = name; bpy.ops.object.shade_smooth(); f.data.materials.append(mat)
    return o


def arm_scene():
    """An arm of two bones with its outline in the mesh, bent 80 degrees at the end of its clip."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=.25, depth=2, location=(0, 0, 1)); o = bpy.context.object; o.name = 'Arm'
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.subdivide(number_cuts=9); bpy.ops.object.mode_set(mode='OBJECT'); bpy.ops.object.shade_smooth(); bpy.ops.object.transform_apply(location=True)
    o.data.materials.append(t.toon('skin', '#ffe0cc')); ad = bpy.data.armatures.new('Rig'); rig = bpy.data.objects.new('Rig', ad); bpy.context.scene.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT'); lo = ad.edit_bones.new('lower'); lo.head = (0, 0, 0); lo.tail = (0, 0, 1); up = ad.edit_bones.new('upper'); up.head = (0, 0, 1); up.tail = (0, 0, 2); up.parent = lo; bpy.ops.object.mode_set(mode='OBJECT')
    gl, gu = o.vertex_groups.new(name='lower'), o.vertex_groups.new(name='upper')
    for v in o.data.vertices: w = min(1, max(0, (v.co.z - .8) / .4)); gl.add([v.index], 1 - w, 'REPLACE'); gu.add([v.index], w, 'REPLACE')
    o.parent = rig; o.modifiers.new('Armature', 'ARMATURE').object = rig; t.ink_mesh(o, .04)
    pb = rig.pose.bones['upper']; pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, 0, 0); pb.keyframe_insert('rotation_euler', frame=1); pb.rotation_euler = (math.radians(80), 0, 0); pb.keyframe_insert('rotation_euler', frame=25)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 25
    return o, rig


def compressed(path):
    """Write the scene with Draco compression. Returns the path when this Blender really compressed it, None when it has no Draco library
    (the bpy module for 5.3 has none, and writes the file uncompressed)."""
    write(path, export_draco_mesh_compression_enable=True)
    return path if 'KHR_draco_mesh_compression' in gltf_json(path).get('extensionsRequired', []) else None


def three(*args):
    r = subprocess.run(['node', os.path.join(HERE, 'view_gltf.js'), *args], capture_output=True, text=True, timeout=600)
    rows = [json.loads(l) for l in r.stdout.splitlines() if l.startswith('{')]
    expect(rows, f'three.js gave no answer: {r.stdout[-300:]} {r.stderr[-600:]}'); return rows


def engine(files, at=1):
    """Import the files into a new Godot project, as a game would, and return {file name: what tests/look_godot.gd reports}."""
    proj = out('godot_project'); shutil.rmtree(proj, ignore_errors=True); os.makedirs(proj)
    with open(os.path.join(proj, 'project.godot'), 'w') as fh: fh.write('config_version=5\n')
    for f in files: shutil.copy(f, proj)
    shutil.copy(os.path.join(HERE, 'look_godot.gd'), proj); exe = godot()
    subprocess.run([exe, '--headless', '--import', '--path', proj], capture_output=True, text=True, timeout=600)
    got = {}
    for f in files:
        r = subprocess.run([exe, '--headless', '--path', proj, '--script', 'look_godot.gd', '--', os.path.basename(f), str(at)], capture_output=True, text=True, timeout=300)
        line = next((l for l in r.stdout.splitlines() if l.startswith('RESULT ')), None)
        expect(line, f'Godot gave no answer for {os.path.basename(f)}: {r.stdout[-300:]} {r.stderr[-600:]}'); got[os.path.basename(f)] = json.loads(line[7:])
    return got


@case('three.js: the outline in the mesh is a line, one clip moves skin and outline, a flat colour is unlit and a light glows', needs='three.js', slow=True)
def _():
    ball_scene(); path = write(out('view_ball.glb')); r = three(path, '1')[0]; expect(r['loaded'], f'three.js could not load the file: {r}')
    by = {x['material']: x for x in r['meshes']}; skin, ink = by['skin'], by['ink #3a2a35']
    expect(ink['sides'] == 0 and ink['points'] == skin['points'], f'the outline must arrive one-sided (front faces only), with a point for every point of the skin: {ink}, {skin}')
    expect(skin['shape_keys'] == [1] and ink['shape_keys'] == [1], f'at the end of the clip the shape key is on in the skin and in the outline: {skin["shape_keys"]}, {ink["shape_keys"]}')
    tracks = [x for c in r['clips'] for x in c['tracks']]; expect(len(tracks) == 2 and all(x.endswith('.morphTargetInfluences') for x in tracks), f'one clip with a track for each part: {r["clips"]}')
    expect(r['set_by_hand_follows'] is False, f'a shape key set by hand on the skin does not reach the outline in three.js (two mesh objects, two lists of weights); if it now does, the pitfall row can go: {r["set_by_hand_follows"]}')
    expect(by['flat red']['type'] == 'MeshBasicMaterial' and by['flat red']['colour'] == '#e2574c', f'a flat colour is an unlit material with its colour: {by["flat red"]}')
    expect(by['lamp']['type'] == 'MeshStandardMaterial' and by['lamp']['glow'] == '#e2574c' and by['lamp']['colour'] == '#000000', f'a colour made as a light is a glow on black: {by["lamp"]}')
    a = pixels(r['picture'])[..., :3]; line = int((abs(a - INK).max(-1) < .12).sum()); metric('three.js: pixels of ink around the ball', line, better='higher')
    expect(line > 300, f'the outline should show as a line around the ball; {line} pixels of ink in {os.path.basename(r["picture"])}')
    rest = three(path, '0')[0]; expect([x['shape_keys'] for x in rest['meshes'] if x['material'] in ('skin', 'ink #3a2a35')] == [[0], [0]], 'at the start of the clip the shape key is off in both')
    from harness import reset
    reset(); arm_scene(); r = three(write(out('view_arm.glb')), '1')[0]
    expect(r['loaded'] and len(r['meshes']) == 2 and all(x['skinned'] for x in r['meshes']), f'skin and outline of a rigged mesh are both skinned: {r}')


@case('three.js: a Draco file is refused until a decoder is set, and then loads whole', needs='three.js', slow=True)
def _():
    ball_scene(); path = compressed(out('view_ball_draco.glb')); metric('three.js: a real Draco file from this Blender was opened', int(bool(path)), better='higher')
    if not path: return                                     # this Blender has no Draco library and wrote the file uncompressed: nothing to open
    r = three(path, '1')[0]; expect(not r['loaded'] and 'DRACOLoader' in r['error'], f'without a decoder three.js must refuse the file: {r}')
    r = three('--decoders', path, '1')[0]; by = {x['material']: x for x in r.get('meshes', [])}
    expect(r['loaded'] and by['ink #3a2a35']['sides'] == 0 and by['skin']['shape_keys'] == [1] and by['ink #3a2a35']['shape_keys'] == [1], f'with its decoder the file loads with outline and shape key: {r}')


FIXED = {(s, k): os.path.join(HERE, 'fixtures', f'blender531_{s}_{k}.glb') for s in ('ball', 'arm') for k in ('draco', 'meshopt')}
# Written once by the full Blender 5.3.1 build from ball_scene and arm_scene above: the bpy module for 5.3 has no compression library.


def fixed():
    """The four fixtures, copied to the output folder: the viewer saves its picture beside the file it opens."""
    return {k: shutil.copy(p, out(os.path.basename(p))) for k, p in FIXED.items()}


@case('three.js: files compressed by Blender 5.3 itself (Draco, meshopt) are refused without a decoder and load whole with one', needs='three.js', slow=True)
def _():
    files = fixed()
    for (scene, kind), r in zip(files, three(*files.values(), '1')):
        expect(not r['loaded'] and ('DRACOLoader' if kind == 'draco' else 'MeshoptDecoder') in r['error'], f'{scene}, {kind}: without a decoder three.js must refuse the file: {r}')
    for (scene, kind), r in zip(files, three('--decoders', *files.values(), '1')):
        by = {x['material']: x for x in r.get('meshes', [])}; expect(r['loaded'] and 'skin' in by and 'ink #3a2a35' in by, f'{scene}, {kind}: with its decoder the file must load with skin and outline: {r}'); skin, ink = by['skin'], by['ink #3a2a35']
        expect(ink['sides'] == 0 and ink['points'] == skin['points'], f'{scene}, {kind}: the outline is one-sided and has a point for every point of the skin: {ink}, {skin}')
        if scene == 'ball': expect(skin['shape_keys'] == [1] and ink['shape_keys'] == [1] and by['flat red']['type'] == 'MeshBasicMaterial', f'{kind}: the shape key is on in both parts at the end of the clip, and the flat colour is unlit: {r}')
        else: expect(skin['skinned'] and ink['skinned'], f'{kind}: skin and outline are both skinned: {r}')


@case('Godot: files compressed by Blender 5.3 itself (Draco, meshopt) are refused at import', needs='godot', slow=True)
def _():
    got = engine(list(FIXED.values()))
    for (scene, kind), path in FIXED.items(): expect(not got[os.path.basename(path)]['loaded'], f'{scene}, {kind}: Godot 4 has no decoder and must refuse the file; if it now reads it, the pitfalls need a new line: {got[os.path.basename(path)]}')


@case('Godot: one mesh holds skin and outline, the outline hides its back faces, one shape-key value moves both, the outline follows a bone', needs='godot', slow=True)
def _():
    from harness import reset
    ball_scene(); ball = write(out('look_ball.glb')); reset(); o, rig = arm_scene(); arm = m.export_gltf(out('look_arm.glb'), rig) and out('look_arm.glb')
    got = engine([ball, arm]); r = got['look_ball.glb']; expect(r['loaded'], f'Godot could not import the file: {r}')
    by = {x['name']: x for x in r['meshes']}; parts = by['Ball']['parts']
    expect([p['material'] for p in parts] == ['skin', 'ink #3a2a35'] and parts[1]['cull'] == 'back' and parts[0]['points'] == parts[1]['points'], f'one mesh, two surfaces, the outline with its back faces culled: {parts}')
    expect(by['Ball']['shape_keys'] == {'big': 1.0}, f'one value for the shape key of the whole mesh, on at the end of the clip: {by["Ball"]["shape_keys"]}')
    flat, lamp = by['Flat']['parts'][0], by['Lamp']['parts'][0]
    expect(flat['unshaded'] and flat['colour'] == '#e2574c' and flat['glow'] == 'none', f'a flat colour is unshaded, with its colour: {flat}')
    expect(not lamp['unshaded'] and lamp['glow'].startswith('#e2574c') and lamp['colour'] == '#000000', f'a colour made as a light is a glow on black: {lamp}')
    expect(not parts[0]['unshaded'] and parts[0]['glow'].startswith('#ffffff') and parts[0]['colour'] == '#000000', f'a toon material is a white glow on black, as the notes say: {parts[0]}')
    r = got['look_arm.glb']; a = r['meshes'][0]; expect(r['loaded'] and a['skinned'] and a['bones'] == 2 and len(a['parts']) == 2 and a['parts'][1]['cull'] == 'back', f'the rigged mesh: {a}')
    near(r['bone_turn_degrees']['upper'], 80, 1.5, 'turn of the upper bone at the end of its clip in Godot, degrees')
    start = engine([ball], at=0)['look_ball.glb']; expect({x['name']: x for x in start['meshes']}['Ball']['shape_keys'] == {'big': 0.0}, 'at the start of the clip the shape key is off')


@case('Godot: an FBX from export_fbx arrives at its size with its clip and no scale on any node; one written with Blender\'s defaults carries scale 100 on its rig', needs='godot', slow=True)
def _():
    from harness import reset
    if not hasattr(bpy.ops.export_scene, 'fbx'): raise Skip('needs the FBX exporter (the add-on io_scene_fbx)')
    reset(); o, rig = arm_scene(); m.clip(rig, 'bend', new=False); rig.location = (.3, -.2, .1); bpy.context.view_layer.update()      # off the origin, so that a wrong scale on a node would move the bones
    where = {b.name: [round(p.x, 3), round(p.z, 3), round(-p.y, 3)] for b in rig.data.bones for p in [rig.matrix_world @ b.head_local]}     # Blender's z is Godot's y, and its y runs the other way
    good = out('look_arm.fbx'); r = m.export_fbx(good, rig); rest = [n for n in r['notes'] if 'cel material' not in n and 'ink line material' not in n]
    expect(len(r['notes']) == 2 and not rest, f'the two cel materials are named and nothing else is: an outline kept in the mesh is not a mesh turned inside out. {rest}')
    for x in bpy.context.view_layer.objects: x.select_set(x in (o, rig))
    bpy.context.view_layer.objects.active = rig; plain = out('look_arm_defaults.fbx'); bpy.ops.export_scene.fbx(filepath=plain, use_selection=True)
    got = engine([good, plain]); g, p = got['look_arm.fbx'], got['look_arm_defaults.fbx']; expect(g['loaded'] and p['loaded'], f'Godot could not import: {g} {p}')
    a = g['meshes'][0]; expect(a['skinned'] and a['bones'] == 2 and not g['scaled_nodes'], f'skinned to two bones, nothing scaled: {a}, {g["scaled_nodes"]}')
    near(max(a['size']), 2.0, .12, 'height of the 2 m arm in Godot, metres'); expect([c['name'] for c in g['clips']] == ['Rig|bend'], f'the clip under <rig>|<action>: {[c["name"] for c in g["clips"]]}')
    near(g['bone_turn_degrees']['upper'], 80, 1.5, 'turn of the upper bone at the end of its clip in Godot, degrees')
    off = lambda got: max(abs(a - b) for n in where for a, b in zip(got[n], where[n]))
    expect(set(g['bone_rest_metres']) == set(where) and off(g['bone_rest_metres']) <= .001, f'every bone rests in Godot where it stood in Blender, to the millimetre: {g["bone_rest_metres"]} against {where}')
    expect(p['scaled_nodes'] == {'Rig': 100.0}, f'Blender\'s default export: the rig node carries scale 100 in Godot 4. If it no longer does, the note in rig_check.fbx_report and the pitfalls row need a new line: {p["scaled_nodes"]}')
    expect(off(p['bone_rest_metres']) <= .001 and 'upper_end' in p['bone_rest_metres'], f'under that scale the bones still stand where they should, which is why the fault is not seen until something is attached; and the default adds a leaf bone: {p["bone_rest_metres"]}')
    metric('Godot: scale on the rig node of a default FBX export', p['scaled_nodes'].get('Rig', 1))


@case('Godot: a Draco file is refused at import', needs='godot', slow=True)
def _():
    ball_scene(); path = compressed(out('look_ball_draco.glb')); metric('Godot: a real Draco file from this Blender was imported', int(bool(path)), better='higher')
    if not path: return
    r = engine([path])['look_ball_draco.glb']; expect(not r['loaded'], f'Godot 4 has no Draco decoder and must refuse the file; if it now reads it, the pitfalls need a new line: {r}')


@case('Godot: what blender-export writes arrives at its size with no scale on any node, as .glb and as .fbx, with its scattered copies', needs='godot', slow=True)
def _():
    from harness import reset
    use('blender-export'); import export
    reset()
    def thing(name, size, at):
        bpy.ops.mesh.primitive_cube_add(size=1, location=at); o = bpy.context.object; o.name = name; o.scale = size; o.data.materials.append(bpy.data.materials.new(name)); return o
    thing('crate', (1, 2, .5), (0, 0, .25)); post = thing('post', (.2, .2, 1), (0, 0, 0)); col = bpy.data.collections.new('post'); col.objects.link(post)
    for c in list(post.users_collection):
        if c != col: c.objects.unlink(post)
    for k in range(3):
        e = bpy.data.objects.new(f'fence{k}', None); bpy.context.scene.collection.objects.link(e); e.instance_type = 'COLLECTION'; e.instance_collection = col; e.location = (k, 3, 0)
    files = [out('export_yard.glb'), out('export_yard.fbx')]
    export.scene(files[0], target='godot'); export.scene(files[1], target='unity')
    got = engine(files)
    for name, r in got.items():
        expect(r['loaded'], f'{name}: {r}'); expect(not r['scaled_nodes'], f'{name}: scale on a node: {r["scaled_nodes"]}')
        expect(len(r['meshes']) == 4, f'{name}: the crate and three posts: {[x["name"] for x in r["meshes"]]}')
        crate = next(x for x in r['meshes'] if x['name'].startswith('crate'))
        for k, want in enumerate((1, .5, 2)): near(crate['size'][k], want, .002, f'{name}: size {k} of the crate in Godot (Y is up there)')


if __name__ == '__main__': main()
