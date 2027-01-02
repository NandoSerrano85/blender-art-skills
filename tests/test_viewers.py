"""What a web viewer and a game engine make of the files the skills export: three.js in a headless browser, and Godot 4 importing the file
as a game would. The other tests read the file; these open it.

    python tests/run.py viewers

Needs, beside Blender: node with three and Playwright (tests/view_gltf.js says how), and Godot 4 (named by GODOT, or on the path).
Without them the cases are skipped, which --strict counts as a failure: CI installs both."""
SECONDS = 45
import json, math, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import case, expect, near, metric, main, use, out, pixels, Skip, gltf_json, godot

import bpy, bmesh
import numpy as np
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


def look_scene(folder):
    """One object for each part of the formula, before a camera 16 m off: full toon with fade, a cast edge with a modifier's line, a picture
    with its line in the mesh, an open bowl seen from inside, a flat colour."""
    sc = bpy.context.scene; t.setup((900, 300)); t.light((-.6, -.6, .6), cast=True); sc.render.dither_intensity = 0; sc.world = None
    img = bpy.data.images.new('paint', 64, 64)                                   # unlike itself turned over or mirrored
    img.pixels = [c for y in range(64) for x in range(64) for c in ((.82, .55, .24, 1) if (x + y // 3) % 16 < 8 else (.35, .63, .78, 1) if y < 40 else (.55, .75, .35, 1))]; img.pack()
    def smooth(o, mat): o.data.materials.append(mat); bpy.context.view_layer.objects.active = o; bpy.ops.object.shade_smooth(); return o
    def sphere(x, mat): bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=.9, location=(x, 0, 0)); return smooth(bpy.context.object, mat)
    a = sphere(-4.2, t.toon('full', '#e2574c', soft=.35, deep=True, shine=.6, rim=.9, fade=('#aaccee', -1, 1)))
    b_ = sphere(-2.1, t.toon('skin', '#ffe0cc', shadow='#f0a9a3', cast=True, at=-.2)); t.ink(b_, .07)
    bpy.ops.mesh.primitive_monkey_add(size=1.9); c = smooth(bpy.context.object, t.toon('picture', '#c88c3c', picture=img, at=.15, soft=.05)); t.ink_mesh(c, .07, '#203050')
    d = sphere(2.1, t.toon('inside', '#70b060', rim=.6, shine=.5))
    bm = bmesh.new(); bm.from_mesh(d.data); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().y < -.1], context='FACES'); bm.to_mesh(d.data); bm.free()
    e = sphere(4.2, t.flat('flat', '#6040a0'))
    cam = bpy.data.cameras.new('cam'); cam.lens = 60; o = bpy.data.objects.new('cam', cam); sc.collection.objects.link(o); o.location = (0, -16, 0); o.rotation_euler = (math.pi / 2, 0, 0); sc.camera = o
    sc.render.film_transparent = True; sc.render.image_settings.color_mode = 'RGBA'
    return [a, b_, c, d, e]


def away_from_edges(a, reach=2):
    """Pixels inside the figure whose neighbourhood in this picture is one tone: anti-aliasing plays no part in them."""
    hi = lo = a
    for axis in (0, 1):
        hi = np.maximum.reduce([np.roll(hi, k, axis) for k in range(-reach, reach + 1)]); lo = np.minimum.reduce([np.roll(lo, k, axis) for k in range(-reach, reach + 1)])
    return (a[..., 3] > .99) & ((hi - lo).max(-1) < 8.5 / 255)


@case('three.js draws the look from the .glb and the look file alone, and away from edges it is Blender\'s render', needs=('three.js', 'eevee'), slow=True)
def _():
    objs = look_scene(out('')); bpy.context.scene.render.filter_size = .01; glb = write(out('look.glb'))      # each pixel sampled once, at its centre, here and in three.js
    sc = bpy.context.scene; sc.render.filepath = out('look_blender.png'); bpy.ops.render.render(write_still=True); a = pixels(sc.render.filepath); inside = away_from_edges(a)
    camera = json.dumps({'position': [0, 0, 16], 'fov': math.degrees(2 * math.atan(18 / 60 * 300 / 900)), 'antialias': False})
    file = out('look.look.json'); t.look(objs, file, glb=glb)
    sc = bpy.context.scene; sc.render.filepath = out('look_blender.png'); bpy.ops.render.render(write_still=True); a = pixels(sc.render.filepath); inside = away_from_edges(a)
    camera = json.dumps({'position': [0, 0, 16], 'fov': math.degrees(2 * math.atan(18 / 60 * 300 / 900)), 'antialias': False})
    def measure(change=None, name='look_three'):
        """The picture three.js draws from the .glb and the look file (changed, if asked), held against Blender's part by part: the share
        that differ of the pixels away from edges and of the whole figure, and for each ink colour its number of pixels over Blender's."""
        with open(file, encoding='utf-8') as f: d = json.load(f)
        if change: change(d)
        with open(out(name + '.json'), 'w', encoding='utf-8') as f: json.dump(d, f)
        png = out(name + '.png'); os.path.exists(png) and os.remove(png)
        r = subprocess.run(['node', os.path.join(HERE, 'look_three.js'), glb, out(name + '.json'), png, camera], capture_output=True, text=True, timeout=600)
        expect(os.path.isfile(png), f'three.js drew nothing: {r.stdout[-600:]} {r.stderr[-600:]}')
        b = pixels(png)
        def count(p, colour): return int(((np.abs(p[..., :3] - colour).max(-1) < 14 / 255) & (p[..., 3] > .5)).sum())
        lines = []
        for hexa in ('#3a2a35', '#203050'):
            colour = np.array([int(hexa[k:k + 2], 16) / 255 for k in (1, 3, 5)]); seen = count(a, colour)
            expect(seen > 150, f'only {seen} pixels of the line {hexa} in the Blender render'); lines.append(count(b, colour) / seen)
        off = np.abs(a - b).max(-1) > 8.5 / 255
        return float(off[inside].mean()), float(off[(a[..., 3] > .99) & (b[..., 3] > .99)].mean()), lines
    def faults(share, whole, lines): return (['a tone or a picture'] if share > .0005 else []) + (['an edge or a rim'] if whole > .003 else []) + [f'line {i}' for i, x in enumerate(lines) if abs(x - 1) > .08]
    share, whole, lines = measure()
    metric('three.js: look rebuilt from the file, pixels away from edges that differ', share, better='lower')
    expect(inside.sum() > 40000, f'only {inside.sum()} pixels to compare')
    metric('three.js: look rebuilt from the file, pixels of the whole figure that differ', whole, better='lower')
    expect(not faults(share, whole, lines), f'{faults(share, whole, lines)}: {share:.3%} of the pixels away from edges and {whole:.3%} of the figure differ by more than 8 of 255, ink pixels {lines} of Blender\'s')
    def drop(*path):
        def f(d):
            for e in d['materials']:
                if path[0] in e: e.pop(path[0])
        return f
    def each(key, change):
        def f(d):
            for e in d['materials']:
                if key in e: e[key] = change(e[key])
        return f
    def lines_(change):
        def f(d): change(d['outlines'])
        return f
    def turned(d):
        x, y, z = d['lights']['toon light']['towards']; c, s_ = math.cos(math.radians(4)), math.sin(math.radians(4)); d['lights']['toon light']['towards'] = [x * c + z * s_, y, -x * s_ + z * c]
    def recoloured(d):
        for e in d['materials']:
            if e['kind'] == 'ink': e['colour'] = '#ff0000'
        for line in d['outlines']: line['colour'] = '#ff0000'
    left_out = {'no cast': drop('cast'), 'no rim': drop('rim'), 'no highlight': drop('highlight'), 'no deep': drop('deep'), 'no fade': drop('fade'),
                'soft three times': each('soft', lambda v: min(2, v * 3)), 'at moved': each('at', lambda v: v + .08), 'light turned 4 degrees': turned,
                'no modifier outline': lines_(lambda o: o.clear()), 'outline five times': lines_(lambda o: [l.update(width_m=l['width_m'] * 5) for l in o]), 'outline red': recoloured,
                'picture shade plain': each('shade_multiply', lambda v: [1, 1, 1])}
    passed = [what for i, (what, change) in enumerate(left_out.items()) if not faults(*measure(change, f'blunt{i}'))]
    expect(not passed, f'the comparison does not notice: {passed}')


@case('three.js draws a tinted line in the colour of each paint, from the look file', needs=('three.js', 'eevee'), slow=True)
def _():
    sc = bpy.context.scene; t.setup((300, 300)); t.light((0, -1, 0)); sc.render.dither_intensity = 0; sc.world = None; sc.render.film_transparent = True; sc.render.image_settings.color_mode = 'RGBA'
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24); o = bpy.context.object; bpy.ops.object.shade_smooth(); o.data.materials.clear()
    o.data.materials.append(t.toon('skin', '#ffdcc6', kind='skin')); o.data.materials.append(t.toon('coat', '#3060c0', kind='cloth'))
    for p in o.data.polygons: p.material_index = int(p.center.x > 0)
    t.ink(o, .12, tint=True)
    cam = bpy.data.cameras.new('cam'); cam.lens = 60; c = bpy.data.objects.new('cam', cam); sc.collection.objects.link(c); c.location = (0, -8, 0); c.rotation_euler = (math.pi / 2, 0, 0); sc.camera = c
    glb = write(out('tinted.glb')); file = out('tinted.look.json'); t.look([o], file, glb=glb)
    camera = json.dumps({'position': [0, 0, 8], 'fov': math.degrees(2 * math.atan(18 / 60))})
    lines = [t.line_of('#ffdcc6', 'skin'), t.line_of('#3060c0', 'cloth')]
    def seen(name):
        png = out(name + '.png')
        r = subprocess.run(['node', os.path.join(HERE, 'look_three.js'), glb, out(name + '.json'), png, camera], capture_output=True, text=True, timeout=600)
        expect(os.path.isfile(png), f'three.js drew nothing: {r.stdout[-600:]} {r.stderr[-600:]}')
        a = pixels(png)
        return [int(((np.abs(a[..., :3] - [int(h[k:k + 2], 16) / 255 for k in (1, 3, 5)]).max(-1) < 6 / 255) & (a[..., 3] > .5)).sum()) for h in lines]
    with open(file, encoding='utf-8') as f: d = json.load(f)
    with open(out('tinted_by.json'), 'w', encoding='utf-8') as f: json.dump(d, f)
    both = seen('tinted_by'); d['outlines'][0].pop('by_material')
    with open(out('tinted_one.json'), 'w', encoding='utf-8') as f: json.dump(d, f)
    one = seen('tinted_one')
    expect(min(both) > 100, f'three.js drew {both} pixels of the lines {lines}')
    expect(min(one) < 20, f'without by_material both colours are still there: {one}')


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


@case('Godot: a face sheet shows in the engine what is keyed, at every frame and between, by face_sheets.gd and the side file', needs='godot', slow=True)
def _():
    use('blender-character-animation', 'blender-character-modeling', 'blender-cel-shading', 'blender-modeling')
    import contextlib, io
    import numpy as np, figure as f, motion as m, sheet, toon as t
    from harness import reset, SKILLS
    reset(); h = f.Head(1.0, (0, 0, 0), material=t.flat('skin', '#ffe0cc'))
    r = m.rig('rig', {'root': ((0, 0, -.3), (0, 0, 0), None), 'head': ((0, 0, 0), (0, 0, 1), 'root')})
    h.mesh.vertex_groups.new(name='head').add(range(len(h.mesh.data.vertices)), 1.0, 'REPLACE'); h.mesh.modifiers.new('rig', 'ARMATURE').object = r
    def block(name, colour):
        a = np.zeros((32, 64, 4), np.float32); a[4:28, 8:56] = (*colour, 1); img = bpy.data.images.new(name, 64, 32, alpha=True); img.pixels.foreach_set(a.ravel()); return img
    for name, box, n in (('eye:R', (-.2, .4, .2, .55), 5), ('mouth', (-.1, .12, .1, .24), 3)):            # Godot cleans ':' out of a bone's name
        s = sheet.strip([block(f'{name}{i}', (i / n, .5, 1 - i / n)) for i in range(n)], out(f'face_{len(name)}.png'))
        sheet.face_control(r, sheet.patch(h.mesh, s, name=name, box=box))
    clips = {'talk': ({1: 0, 9: 4, 11: 0, 15: 3, 19: 1}, {1: 0, 5: 1, 13: 2, 19: 0}), 'look-loop': ({1: 2, 7: 1, 21: 2}, {1: 2, 13: 0})}
    for clip, (eye, mouth) in clips.items():
        m.clip(r, clip); sheet.key(r, 'eye:R', eye, loop=24); sheet.key(r, 'mouth', mouth, loop=24)
    odd = {'a_loop': 'a', 'b$loop': 'b', 'C-Loop': 'C', 'd.001': 'd_001', 'e@f': 'e_f', 'g "h"': 'g _h_', 'i%j': 'i_j', 'k_cycle': 'k', 'n-cycle': 'n', 'my_cycle_3': 'my_3'}      # what Godot makes of each
    for clip in odd: m.clip(r, clip); sheet.key(r, 'eye:R', {1: 3, 9: 4, 13: 4}); sheet.key(r, 'mouth', {1: 0, 9: 2, 13: 2})
    m.clip(r, 'late'); sheet.key(r, 'eye:R', {9: 1, 15: 3}); sheet.key(r, 'mouth', {9: 2, 15: 1}); act = r.animation_data.action; act.use_frame_range = True; act.frame_start, act.frame_end = 7, 25
    m.clip(r, 'walk'); m.pose(r, 'head', {1: (0, 0, 0), 25: (0, 0, 10)})
    m.clip(r, 'new'); sheet.key(r, 'eye:R', {1: 2, 9: 0}); sheet.key(r, 'mouth', {1: 1, 9: 0})
    proj = out('face_project'); shutil.rmtree(proj, ignore_errors=True); os.makedirs(proj)
    with open(os.path.join(proj, 'project.godot'), 'w') as fh: fh.write('config_version=5\n')
    with contextlib.redirect_stdout(io.StringIO()): m.export_gltf(os.path.join(proj, 'face.glb'), r)
    side = sheet.write(os.path.join(proj, 'face.glb'), r); said = json.load(open(side))
    for one in said['sheets']: del one['clips']['new']                      # as a clip added after the side file was written
    json.dump(said, open(side, 'w'))
    held = lambda keys, f_: keys[max(k for k in keys if k <= f_ + 1e-6)]
    frames = [*range(1, 25), 1.5, 8.5, 8.98, 10.5, 14.5, 20.25]
    steps, want = [], []
    for clip, godot_name in (('talk', 'talk'), ('look-loop', 'look')):                              # Godot reads "-loop" as "this one loops"
        steps.append(['play', godot_name])
        for f_ in frames:
            steps += [['at', (f_ - 1) / 24], ['shown']]; want.append((held(clips[clip][0], f_), held(clips[clip][1], f_)))
    steps += [['play', 'talk'], ['at', 8 / 24], ['fade', 'look', 6 / 24], ['shown']]; want.append((1, 2))     # the clip faded to: look at its frame 7
    steps += [['stop'], ['shown']]; want.append((2, 2))                                              # stopped: the bone, which stands at the clip's first key
    steps += [['bone', 'eye_R frame', 2.6 * .1], ['bone', 'mouth frame', 1.4 * .1], ['shown'], ['bone', 'eye_R frame', 9 * .1], ['bone', 'mouth frame', -3 * .1], ['shown']]
    want += [(3, 1), (4, 0)]                                                                        # posed by hand: the nearest frame, and no further than the strip
    for godot_name in odd.values():
        steps += [['play', godot_name], ['at', 4 / 24], ['shown'], ['at', 9 / 24], ['shown']]; want += [(3, 0), (4, 2)]
    # the manual range starts at frame 7: before the first key its drawing shows, and the keys fall where the .glb has them
    steps.append(['play', 'late'])
    for f_, w in ((7, (1, 2)), (8, (1, 2)), (14, (1, 2)), (15, (3, 1)), (20, (3, 1))): steps += [['at', (f_ - 7) / 24], ['shown']]; want.append(w)
    steps += [['play', 'talk'], ['at', 8 / 24], ['shown'], ['fade', 'walk', .3], ['shown'], ['at', .9], ['shown']]; want += [(4, 1)] * 3      # no face keys: held
    steps += [['play', 'new'], ['at', 0], ['shown'], ['shown'], ['shown']]; want += [(2, 1)] * 3                                          # not in the side file: the bone, and one warning
    lacking = json.loads(json.dumps(said)); del lacking['sheets'][0]['step']; gone = json.loads(json.dumps(said)); gone['sheets'][0]['node'] = 'nobody'
    for name, what in (('lacks.json', lacking), ('gone.json', gone), ('old.json', {**said, 'version': '0.1'}), ('other.json', {'sheets': []})):
        json.dump(what, open(os.path.join(proj, name), 'w')); steps.append(['setup', name])
    json.dump(steps, open(os.path.join(proj, 'steps.json'), 'w'))
    shutil.copy(os.path.join(HERE, 'face_godot.gd'), proj); shutil.copy(os.path.join(SKILLS, 'blender-character-animation', 'scripts', 'face_sheets.gd'), proj)
    exe = godot(); subprocess.run([exe, '--headless', '--import', '--path', proj], capture_output=True, text=True, timeout=600)
    done = subprocess.run([exe, '--headless', '--path', proj, '--script', 'face_godot.gd', '--', 'face.glb', 'steps.json'], capture_output=True, text=True, timeout=300)
    line = next((l for l in done.stdout.splitlines() if l.startswith('RESULT ')), None)
    expect(line, f'Godot gave no answer: {done.stdout[-400:]} {done.stderr[-1500:]}'); got = json.loads(line[7:]); err = done.stderr
    order = got['shown'][0][0]; expect(got['sheets'] == 2 and len(order) == 2, f'{got["sheets"]} sheets, {err[-600:]}')
    seen = [(round(a * 5), round(b * 3)) for (a, b), _ in got['shown']]
    wrong = [(i, w, s_) for i, (w, s_) in enumerate(zip(want, seen)) if w != s_]
    expect(len(seen) == len(want) and not wrong, f'(step, keyed, shown) of {len(wrong)} of {len(want)}: {wrong[:8]}')
    other = {tuple(b) for _, b in got['shown']}; expect(len(other) == 1, f'the second character\'s face moves with the first\'s: {other}')
    expect(got['setups'] == [1, 1, 0, 0], f'sheets found with a lacking, a bone-less, an old and a foreign side file: {got["setups"]}')
    expect(err.count('no clip "new"') == 1 and err.count('the side file has no clip') == 1, f'a clip not in the side file is said {err.count("the side file has no clip")} times: {err[-900:]}')
    for words in ('has no step', 'no bone "nobody"', 'export again with sheet.write()'): expect(words in err, f'Godot does not say {words!r}: {err[-900:]}')
    expect('SCRIPT ERROR' not in err and 'AnimationPlayer has no current' not in err, f'{err[-900:]}')
    expect(all(got['mipmaps']), f'mipmaps: {got["mipmaps"]}')


if __name__ == '__main__': main()
